import os, threading, time
os.environ.pop("WORKER_API_KEY", None)
from fastapi.testclient import TestClient
import worker.app as w

c = TestClient(w.app)

# ── 没配 key = **锁死**, 不是"谁都能调" (跨库审计 SUP-001) ──
#
# ⚠️ 这几条断言以前是反的, 而反的那一版是错的。原文是:
#        assert h["auth"]["required"] is False
#        assert "dev" in h["auth"]["mode"]
#    也就是把"secret 漏配 → 端点对全世界敞开"当成了正确行为, 理由是
#    "/health 会把它说出来"。那个自曝是对的、保留了, 但它不是防线 ——
#    没有人会在事故之前去读 /health。
#
#    这个 worker 拿 service-role 凭据 subprocess 跑仓库里的脚本。默认
#    敞开不可接受。现在: 没配 key 且没显式开匿名 → 业务请求一律 401。
h = c.get("/health").json()
assert h["ok"] is True, "healthcheck 不能因为没配 key 就红(Railway 靠它起容器)"
assert h["auth"]["ok"] is False, h["auth"]
assert h["auth"]["required"] is False, h["auth"]
assert h["auth"]["anonymous_allowed"] is False, h["auth"]
assert "locked" in h["auth"]["mode"], h["auth"]["mode"]
# 而且真的要拒 —— 光在 /health 里说"锁了"不算
r = c.post("/annotate-features", json={"project_id": "p"})
assert r.status_code == 401, f"没配 key 却放行了: {r.status_code}"
print("  ✓ 未配 key: 业务请求 401(不是静默放行)")

# 显式开匿名才放行 —— 本地开发的逃生口, 必须是**写出来**的意图
os.environ["WORKER_ALLOW_ANONYMOUS"] = "1"
h = c.get("/health").json()
assert h["auth"]["anonymous_allowed"] is True and h["auth"]["ok"] is False, h["auth"]
assert "anonymous" in h["auth"]["mode"], h["auth"]["mode"]
# 半开的值不算开: 只有 1/true/yes/on
for half in ("0", "false", "no", ""):
    os.environ["WORKER_ALLOW_ANONYMOUS"] = half
    assert c.get("/health").json()["auth"]["anonymous_allowed"] is False, half
os.environ.pop("WORKER_ALLOW_ANONYMOUS", None)
print("  ✓ 匿名必须显式开, 且 0/false/no/空 都不算开")

# 没人调的两个端点删干净了 (S-08): 业务入口只有特征层这一个。多一个入口就多一处能拿 service-role 跑脚本的地方,
# 要加新端点先改这张单子。
_posts = sorted(r.path for r in w.app.routes if "POST" in (getattr(r, "methods", None) or ()))
assert _posts == ["/annotate-features"], f"tv-worker 的业务端点应只有 /annotate-features, 实际 {_posts}"
print("  ✓ 业务端点只有 /annotate-features")

assert h["config"]["run_timeout_s"] == w._RUN_TIMEOUT_S
# config 只报"有没有配"的布尔, 不报值(model 除外, 那个不是密钥)
for k in ("supabase_service_role_key", "anthropic_api_key", "supabase_url"):
    assert isinstance(h["config"][k], bool), f"{k} 回显了值而不是布尔: {h['config'][k]!r}"
print(f"  ✓ 未配 key: ok=True 但 auth.ok=False · mode={h['auth']['mode']!r}")

os.environ["WORKER_API_KEY"] = "s3cret"
h = c.get("/health").json()
assert h["auth"]["ok"] is True and h["auth"]["required"] is True, h["auth"]
assert "s3cret" not in str(h), "key 泄进了 /health 响应体"
assert c.post("/annotate-features", json={"project_id": "p"},
              headers={"X-Worker-Key": "wrong"}).status_code == 401, "错 key 放行了"
print("  ✓ 配了 key: auth.ok=True · key 不回显 · 错 key 401")
del os.environ["WORKER_API_KEY"]

# /health 无鉴权, 中转站的地址一个字都不出 (D-269): 域名、端口、租户路径、query 凭据、user:pass@ 都不行, 解析不了的原值也不行。
# 只说配没配、现在走哪条。
for k in ("ANTHROPIC_BASE_URL", "ANTHROPIC_BASE_URL_BACKUP", "ANTHROPIC_API_KEY_BACKUP", "RELAY_FORCE"):
    os.environ.pop(k, None)                    # 跑这份的机器自己可能配着
h = c.get("/health").json()
assert h["config"]["anthropic_base_url"] is False and h["config"]["model_line"] == "主线路", h["config"]
for url in ("https://u:p@gw.example.com:8443/tenant-42/v1?key=SEKRIT", "https://[2001:db8::1]:8443/v1", "::not a url::"):
    os.environ["ANTHROPIC_BASE_URL"] = url
    h = c.get("/health").json()
    assert h["config"]["anthropic_base_url"] is True and h["config"]["model_line"] == "主线路", h["config"]
    for leak in ("gw.example", "8443", "SEKRIT", "tenant-42", "u:p", "?key=", "2001:db8", "not a url", "://"):
        assert leak not in str(h), f"{leak!r} 从 /health 漏出去了: {h['config']}"
os.environ.update(ANTHROPIC_BASE_URL_BACKUP="https://bk.example.net", ANTHROPIC_API_KEY_BACKUP="k", RELAY_FORCE="backup")
h = c.get("/health").json()
assert h["config"]["model_line"] == "备用" and "bk.example" not in str(h), h["config"]
for k in ("ANTHROPIC_BASE_URL", "ANTHROPIC_BASE_URL_BACKUP", "ANTHROPIC_API_KEY_BACKUP", "RELAY_FORCE"):
    del os.environ[k]
print("  ✓ 中转站的地址不出现在 /health: 只说配没配、现在走主线路还是备用")

# ── 互斥锁: 同一脚本第二个并发请求必须 409, 不能一起跑 ──
# 换掉 subprocess.run, 让"跑脚本"变成一个可控的慢操作。
started = threading.Event()
release = threading.Event()
class _P:  returncode = 0; stdout = "ok"; stderr = ""
def fake_run(cmd, **kw):
    # 只有 essence 那次挂住(用来占住锁); 别的脚本立刻返回 ——
    # 否则它也会在 release 上阻塞, 把 essence 的锁窗口耗光, 后面
    # 对 /health.running 的断言就成了假阴性。
    if "annotate_essence_pass.py" in " ".join(map(str, cmd)):
        started.set()
        assert release.wait(30), "release 超时 —— 测试自身卡住了"
    return _P()
w.subprocess.run = fake_run
w._SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)

out = {}
def first():
    out["a"] = w._run("annotate_essence_pass.py", ["X", "--limit", "1"])
t = threading.Thread(target=first); t.start()
assert started.wait(5), "第一个请求没进到 subprocess"

from fastapi import HTTPException
try:
    w._run("annotate_essence_pass.py", ["X", "--limit", "1"])
    raise AssertionError("并发第二个请求没被挡 —— 会重复烧 LLM 并互相覆盖 essence")
except HTTPException as e:
    assert e.status_code == 409, e.status_code
    print(f"  ✓ 同脚本并发第二个 → {e.status_code}")

# 不同脚本互不阻塞(锁是 per-script, 不是全局)
w._run("curate_flywheel_lessons.py", ["--limit", "1"])
print("  ✓ 不同脚本各自一把锁, 不互相阻塞")

# essence 还占着锁时, /health 必须看得见它在跑
running = c.get("/health").json()["running"]
assert "annotate_essence_pass.py" in running, running
assert "curate_flywheel_lessons.py" not in running, running
print(f"  ✓ /health.running 暴露在跑的脚本: {running}")


release.set(); t.join(5)
assert out["a"]["ok"] is True, out["a"]
# 锁必须释放, 否则下一轮 cron 永远 409
w._run("annotate_essence_pass.py", ["X", "--limit", "1"])
print("  ✓ 跑完锁已释放(下一轮不会被自己挡住)")
# 边插锁边枚举: _script_lock() 的 setdefault 是【插入】, 边插边遍历同一个
# dict, CPython 抛 RuntimeError → /health 500 → Railway 重启容器
# (codex PR#104 review)。
# 预填一个大锁表把竞态窗口拉宽 —— 小表时每次枚举太快, 8 轮都撞不上,
# 撞不上不等于安全。本机实测: 裸遍历在 4 万项时稳定复现
# RuntimeError('dictionary changed size during iteration')。
saved = dict(w._SCRIPT_LOCKS)
def _race(fn, preload=40000, rounds=150):
    w._SCRIPT_LOCKS.clear()
    for i in range(preload):
        w._SCRIPT_LOCKS[f"pre{i}.py"] = threading.Lock()
    err = {}; done = threading.Event()
    def writer():
        i = 0
        while not done.is_set() and i < 200000:
            with w._LOCKS_GUARD:
                w._SCRIPT_LOCKS.setdefault(f"new{i}.py", threading.Lock())
            i += 1
    def reader():
        try:
            for _ in range(rounds): fn()
        except Exception as e: err["e"] = repr(e)
        finally: done.set()
    tw = threading.Thread(target=writer, daemon=True)
    tr = threading.Thread(target=reader)
    tw.start(); tr.start(); tr.join(60); done.set(); tw.join(3)
    return err.get("e")

# 反证: 裸遍历必须炸 —— 否则这条断言测了个寂寞
bare = lambda: sorted(n for n, lk in w._SCRIPT_LOCKS.items() if lk.locked())
assert "changed size" in (_race(bare) or ""), (
    "裸遍历没复现 dict 竞态 —— 本用例失去意义, 别让它假绿"
)
print("  ✓ 反证: 裸遍历确实抛 dictionary changed size during iteration")
assert _race(w._running_scripts) is None, "_running_scripts() 仍然会炸"
print("  ✓ _running_scripts() 在同样竞态下零异常")
w._SCRIPT_LOCKS.clear(); w._SCRIPT_LOCKS.update(saved)
print("\nworker 互斥锁 + health: 全部通过")
