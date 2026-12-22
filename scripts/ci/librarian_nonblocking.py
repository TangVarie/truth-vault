# TV-06: ① async 路由里直接调同步选卡(同步 DB + 同步模型请求)会占住事件循环;
#        ② 内部错误被吞成 HTTP 200 + 空 selected, 与"没有相关卡"完全一样。
import os, sys, time, asyncio
os.environ["LIBRARIAN_API_KEY"] = "test-key"
sys.path.insert(0, ".")
from librarian import core
import librarian.app as app_mod
import httpx

def fake(brief, *, model=None, _status_out=None, **kw):
    mode = brief.get("_mode")
    st = {"degraded": core.STATUS_DEGRADED, "empty": core.STATUS_NO_MATCH}.get(mode, core.STATUS_OK)
    if _status_out is not None:
        _status_out["status"] = st
    return [] if mode in ("degraded", "empty") else [{"source_note_id": "n1"}]
# ①b 模型挑了卡但【一条都不在候选里】= 契约失败, 不是"库里没货"。
#     旧实现静默丢掉全部 → 返回 [] → 报成 no_match 【并进缓存】,
#     同一个 brief 之后再也不调模型, 契约失败被固化成"这个库对你没货"。
CARDS = [{"source_note_id": "real-1", "curated_at": "2026-09-01", "tier": "爆"}]
core.fetch_candidates = lambda sb, **kw: list(CARDS)
core.get_supabase = lambda *a, **k: object()
core.get_cache = lambda sb, key: None
cached_writes = []
# 假件要跟着真签名走: put_cache 加了 select_ms(v1.16/D-074) 之后, 旧的
# 5 参数 lambda 会 TypeError, 而它被 try 吞掉 → 断言"no_match 仍应进缓存"失败。
# 本仓踩过同一类事(round-5 那条守卫的假件), 所以这里【收 **kw】而不是补一个位置参数:
# 下次真签名再加字段, 假件不必跟着改, 也就不会再假红一次。
core.put_cache = lambda sb, key, brief, lib_v, sel, **kw: cached_writes.append(key)

core.call_anthropic = lambda *a, **k: '{"selected": [{"source_note_id": "made-up-1"}]}'
st = {}
assert core.librarian_select({"consumer": "t"}, _status_out=st) == []
assert st["status"] == "degraded", \
    f"全是编造 id 必须报 degraded 而不是 no_match: {st}"
assert not cached_writes, "契约失败的空结果【不得】进缓存 (codex review P2)"

# 真的没货(模型规规矩矩返回空) 仍然是 no_match, 且照常缓存 —— 不能矫枉过正。
core.call_anthropic = lambda *a, **k: '{"selected": []}'
st = {}
assert core.librarian_select({"consumer": "t"}, _status_out=st) == []
assert st["status"] == "no_match", st
assert cached_writes, "真正的 no_match 仍应进缓存"

# 部分编造: 留下真的那条, 不整单作废。
core.call_anthropic = lambda *a, **k: (
    '{"selected": [{"source_note_id": "made-up-1"}, {"source_note_id": "real-1"}]}')
st = {}
out = core.librarian_select({"consumer": "t"}, _status_out=st)
assert [c["source_note_id"] for c in out] == ["real-1"] and st["status"] == "ok", (out, st)

core.librarian_select = fake
assert core.librarian_select_detailed({"_mode": "ok"})[1] == "ok"
assert core.librarian_select_detailed({"_mode": "empty"})[1] == "no_match"
assert core.librarian_select_detailed({"_mode": "degraded"})[1] == "degraded"

def det(brief):                       # P4 起 app 走 librarian_select_full (多带 patterns)
    if brief.get("_mode") == "crash":
        raise RuntimeError("boom")
    sel, st = core.librarian_select_detailed(brief)
    return {"selected": sel, "status": st, "patterns": []}
app_mod.librarian_select_full = det

async def _run():
    tr = httpx.ASGITransport(app=app_mod.app)
    async with httpx.AsyncClient(transport=tr, base_url="http://t",
                                 headers={"X-Librarian-Key": "test-key"}) as ac:
        out = {}
        for mode in ("ok", "empty", "degraded", "crash"):
            out[mode] = (await ac.post("/librarian", json={"_mode": mode})).json()
        return out
r = asyncio.run(_run())
assert r["ok"]["status"] == "ok" and r["ok"]["selected"]
assert r["empty"]["status"] == "no_match"
assert r["degraded"]["status"] == "degraded"
assert r["crash"]["status"] == "error"
for m in ("empty", "degraded", "crash"):
    assert r[m]["selected"] == [], "selected 形状必须不变(老消费方不受影响)"
assert len({r[m]["status"] for m in ("empty", "degraded", "crash")}) == 3, \
    "没匹配 / 降级 / 崩溃 必须分得开 —— 之前三者都是 200 + 空 selected (TV-06)"

# 慢调用不得堵住同事件循环上的其它请求。
# ⚠️ 这条第一版用 TestClient + 两个线程写, 反证时【没变红】—— TestClient 每次调用
#    自带 portal, 两线程根本不在同一个事件循环上。而且计时起点必须在 gather
#    【之外】: 写在协程里, 循环被堵时快请求还没开始计时, 只会量到自己的 0.00s。
def slow(brief):
    if brief.get("_mode") == "slow":
        time.sleep(1.2)
    return {"selected": [], "status": "no_match", "patterns": []}
app_mod.librarian_select_full = slow

async def _conc():
    tr = httpx.ASGITransport(app=app_mod.app)
    async with httpx.AsyncClient(transport=tr, base_url="http://t",
                                 headers={"X-Librarian-Key": "test-key"}) as ac:
        t0 = time.monotonic()
        async def hit(mode):
            await ac.post("/librarian", json={"_mode": mode})
            return time.monotonic() - t0
        return await asyncio.gather(hit("slow"), hit("fast"))
slow_t, fast_t = asyncio.run(_conc())
assert slow_t > 1.0, f"前提不成立: 慢请求只用了 {slow_t:.2f}s"
assert fast_t < 0.5, \
    f"快请求被慢请求堵了 {fast_t:.2f}s —— 同步调用还在事件循环里, 线程池没生效 (TV-06)"
print(f"TV-06: 状态四分 + 慢 {slow_t:.2f}s 期间快请求 {fast_t:.2f}s —— all checks passed")
