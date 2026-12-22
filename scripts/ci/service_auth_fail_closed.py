import os
from fastapi.testclient import TestClient

# librarian / onboarder 原来**一条鉴权用例都没有**, worker 那条又把
# fail-open 钉成了正确行为。这一步逐个服务跑同一组断言 —— 三个服务守
# 的是同一条安全不变量, 就该用同一把尺子量。
#
# 它们手里分别有: service-role 读 + LLM(librarian)、未信任输入进模型
# 且改写 mappings/*.yaml(onboarder)、service-role 凭据 subprocess 跑
# 仓库脚本(worker)。任何一个默认敞开都不可接受。
import librarian.app as L
import onboarder.app as O
import worker.app as W

CASES = [
    ("librarian", L, "LIBRARIAN", "X-Librarian-Key", "/librarian"),
    ("onboarder", O, "ONBOARDER", "X-Onboarder-Key", "/onboard"),
    ("worker",    W, "WORKER",    "X-Worker-Key",    "/annotate-features"),
]

for name, mod, prefix, header, endpoint in CASES:
    for v in (f"{prefix}_API_KEY", f"{prefix}_ALLOW_ANONYMOUS"):
        os.environ.pop(v, None)
    c = TestClient(mod.app)

    # ① 没配 key、没开匿名 → 业务请求一律 401
    r = c.post(endpoint, json={})
    assert r.status_code == 401, f"{name}: 未配 key 却回 {r.status_code}"
    h = c.get("/health").json()
    assert h["ok"] is True, f"{name}: healthcheck 不该因为没配 key 就红"
    assert h["auth"]["ok"] is False and "locked" in h["auth"]["mode"], h["auth"]

    # ② 配了 key: 对的放行(不再是 401)、错的 401、key 不回显
    os.environ[f"{prefix}_API_KEY"] = "s3cret-" + name
    assert c.post(endpoint, json={},
                  headers={header: "wrong"}).status_code == 401, f"{name}: 错 key 放行"
    assert c.post(endpoint, json={},
                  headers={header: "s3cret-" + name}).status_code != 401, \
        f"{name}: 对的 key 被拒了 —— 这不是修好, 是拒绝一切"
    h = c.get("/health").json()
    assert h["auth"]["ok"] is True, h["auth"]
    assert "s3cret" not in str(h), f"{name}: key 泄进了 /health"
    del os.environ[f"{prefix}_API_KEY"]

    # ③ 显式开匿名才放行 —— 逃生口必须是写出来的意图
    os.environ[f"{prefix}_ALLOW_ANONYMOUS"] = "1"
    assert c.post(endpoint, json={}).status_code != 401, f"{name}: 开了匿名仍拒"
    h = c.get("/health").json()
    assert h["auth"]["anonymous_allowed"] is True, h["auth"]
    # 匿名能跑, 但**不安全** —— /health 不该把这两件事混为一谈
    assert h["auth"]["ok"] is False, f"{name}: 匿名模式不该报 auth.ok=True"
    del os.environ[f"{prefix}_ALLOW_ANONYMOUS"]

    print(f"  ✓ {name}: 未配→401 · 配了→校验 · 显式匿名→放行且自报不安全")

print("三个服务的鉴权闸口径一致")

# onboarder 的后台作业端点 (I-21) 守同一道闸: 提交要钥匙, 查结果也要 ——
# 结果里是整份 mapping 草稿和飞书样本摘要。
for v in ("ONBOARDER_API_KEY", "ONBOARDER_ALLOW_ANONYMOUS"):
    os.environ.pop(v, None)
_oc = TestClient(O.app)
assert _oc.post("/onboard/jobs", json={}).status_code == 401
assert _oc.get("/onboard/jobs/anything").status_code == 401
os.environ["ONBOARDER_API_KEY"] = "s3cret-o"
assert _oc.get("/onboard/jobs/anything", headers={"X-Onboarder-Key": "wrong"}).status_code == 401
assert _oc.get("/onboard/jobs/anything", headers={"X-Onboarder-Key": "s3cret-o"}).status_code == 404
del os.environ["ONBOARDER_API_KEY"]
print("  ✓ onboarder /onboard/jobs 提交和查询都过鉴权闸")

# ── 比对必须是恒定时间的 ──────────────────────────────────────
#
# 裸 `provided != expected` 在**第一个不同的字节**处短路, 耗时因此泄露
# 「猜对了前几个字符」—— 攻击者可以按字节把 key 试出来, 而不必穷举。
# 三份旧实现都是裸 !=; 判据收敛成一处之后, 这里把正确写法钉死。
#
# 判据是**被禁止的形态**(源码里不许出现对 provided 的裸比较), 不是
# "现在用的是哪个函数" —— 换等价实现不会假警报, 改回裸 != 会红。
import ast, inspect, service_auth

src = inspect.getsource(service_auth)
bad = []
for node in ast.walk(ast.parse(src)):
    if not isinstance(node, ast.Compare):
        continue
    names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
    if {"provided", "expected"} <= names and any(
            isinstance(op, (ast.Eq, ast.NotEq)) for op in node.ops):
        bad.append(ast.unparse(node))
assert not bad, f"密钥用了短路比较(时序侧信道): {bad}"
assert "compare_digest" in src, "没有任何恒定时间比较 —— 判据是不是被绕过了?"
print("  ✓ 密钥比对是恒定时间的(源码里没有对 provided 的裸 ==/!=)")

# 环境里配了**非 ASCII** 的 key 时, 必须照常 401, 不能变成 500。
#
# ⚠️ 这条最初写成"把非 ASCII key 当请求头发进来", 跑一遍就红了 ——
#    HTTP 头值本来就装不下非 ASCII, httpx 在客户端就拒了。所以那个
#    场景根本不存在, **危险的是另一侧**: expected 来自环境变量, 那里
#    完全可以是非 ASCII。compare_digest 对 str 参数要求全 ASCII, 裸传
#    str 会抛 TypeError —— 于是"运维把 key 设成了带中文的字符串"会让
#    每个请求 500 而不是 401。_key_matches 统一 encode 成 bytes 就是
#    为了这个。
os.environ["WORKER_API_KEY"] = "钥匙-¥€"
cw = TestClient(W.app)
r = cw.post("/annotate-features", json={}, headers={"X-Worker-Key": "wrong"})
assert r.status_code == 401, f"非 ASCII key 把拒绝变成了 {r.status_code}"
# 完全不带头(provided=None)也要 401, 不能是 AttributeError → 500
assert cw.post("/annotate-features", json={}).status_code == 401
del os.environ["WORKER_API_KEY"]
print("  ✓ 环境里的 key 是非 ASCII 时照常 401(不是 500)")

# ── __all__ 里的名字必须真的存在 ──────────────────────────────
# 这里曾经列着 AuthDecision(早期设计留下的类名, 后来没实现)。
# `from service_auth import *` 会直接 AttributeError, 而这个模块是三个
# 服务共用的鉴权闸 —— 导入炸掉就是三个服务一起起不来。(codex review)
import service_auth as SA
missing = [n for n in SA.__all__ if not hasattr(SA, n)]
assert not missing, f"__all__ 里有不存在的名字: {missing}"
exec("from service_auth import *", {})   # 真的 import 一次
print(f"  ✓ __all__ 每个名字都取得到: {SA.__all__}")

# ── key 和 ALLOW_ANONYMOUS 同时在时, /health 不许自相矛盾 ────
#
# resolve() 先看 key, 所以匿名**并不生效**; 而 /health 以前照实回
# anonymous_allowed=True —— 它说"任何人可调", 实际每个不带 key 的请求
# 都 401。运维照着它排查会往完全错的方向走。(codex review)
#
# 但也不能光算成 False 了事: 生产上留着一个失效的 ALLOW_ANONYMOUS,
# 等哪天有人拿掉 key(轮换/迁移/清环境变量)它就**静默生效**。所以
# "生效与否"和"设没设"分成两个字段, 别挤在一个布尔里。
os.environ["WORKER_API_KEY"] = "k"
os.environ["WORKER_ALLOW_ANONYMOUS"] = "1"
h = SA.auth_health("WORKER", header="X-Worker-Key")
assert h["anonymous_allowed"] is False, \
    f"key 压着匿名, /health 却说匿名可用: {h}"
assert h["anonymous_flag_set"] is True, "失效的匿名开关被完全藏起来了"
assert "ALLOW_ANONYMOUS" in h["mode"], f"mode 没提醒这个开关还留着: {h['mode']}"
# 行为要和它说的一致: 不带 key 照样 401
assert TestClient(W.app).post("/annotate-features", json={}).status_code == 401
for _v in ("WORKER_API_KEY", "WORKER_ALLOW_ANONYMOUS"):
    os.environ.pop(_v, None)
print("  ✓ key+匿名开关同时在: anonymous_allowed=False, 但 mode 点名提醒")
