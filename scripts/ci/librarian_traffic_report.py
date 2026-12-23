# 2026-09-17 (D-063): 通道 2(pull/馆员)暗了三个月没人知道 —— 30 天 82 个 batch 只 8 个 brief,
# 最重的三天 0 次。aw 侧 fail-open 静默返 []、TV 侧只印 →ssll, 两边都不红。
# 本脚本在 daily-sync.yml 里是 set +e 调的, 崩了靠哨兵行判定 —— 所以 report() 必须离线
# 可测, main() 的哨兵/退出码必须钉死(同登记册里其它哨兵灯)。
import io, os, sys, contextlib, types
import check_librarian_traffic as c

def run(stats, hours=24, gha=False):
    buf = io.StringIO()
    old = os.environ.get("GITHUB_ACTIONS")
    if gha: os.environ["GITHUB_ACTIONS"] = "true"
    else: os.environ.pop("GITHUB_ACTIONS", None)
    try:
        with contextlib.redirect_stdout(buf):
            rc = c.report(stats, hours)
    finally:
        if old is None: os.environ.pop("GITHUB_ACTIONS", None)
        else: os.environ["GITHUB_ACTIONS"] = old
    return rc, buf.getvalue()

S = lambda **kw: {"aw_batches": 0, "aw_versions": 0, "lib_hits": 0, "lib_new_briefs": 0,
                  "lib_by_consumer": {}, "aw_batches_7d": 0, "lib_hits_7d": 0, **kw}
# ① 复核里看到的形状: 一天 12 个 batch、0 次借阅 → 暗, rc=1, 且在 GHA 里打 ::warning
rc, out = run(S(aw_batches=12, aw_versions=196), gha=True)
assert rc == 1 and "暗着" in out and "::warning" in out and "docs/27" in out, (rc, out)
# ② 生成了也借了 → 通
rc, out = run(S(aw_batches=12, lib_hits=3, lib_new_briefs=2, lib_by_consumer={"deskcore": 3}))
assert rc == 0 and "通着" in out and "deskcore=3" in out, (rc, out)
# ③ 没生成 → 无从判, 不许当健康报, 也不许红
rc, out = run(S())
assert rc == 0 and "无从判定" in out and "通着" not in out, (rc, out)
# ④ 没生成但有人测馆员 → 也不红
rc, out = run(S(lib_hits=2, lib_new_briefs=2, lib_by_consumer={"autowriter": 2}))
assert rc == 0, (rc, out)
# ⑤ 判据是"零 vs 非零", 不是比例: 15 个 batch 只 1 次借阅也算通(缓存按 brief 去重, 比例天然偏低)
rc, out = run(S(aw_batches=15, lib_hits=1))
assert rc == 0, "比例启发式会天天红(D-053) —— 判据只能是零 vs 非零"
# ⑤-b 别的消费方(ssll / 诊断 curl)的流量不能替写作台证明通着(codex review on #133 P2):
#     写作台 0 次、ssll 2 次 → 仍然暗, 且要把"另有 2 次来自别的消费方"说出来
rc, out = run(S(aw_batches=12, lib_hits=0, lib_by_consumer={"sanshengliubu": 2}))
assert rc == 1 and "别的消费方" in out, (rc, out)

# ⑧ gather() 真的只数写作台的 consumer(hits 与 7 天参考都是), 别的照印不计。
#    用假客户端喂三种 consumer: autowriter(窗内) / sanshengliubu(窗内) / deskcore(窗外、7 天内)。
from datetime import datetime, timedelta, timezone
_now = datetime.now(timezone.utc)
def _iso(h): return (_now - timedelta(hours=h)).replace(tzinfo=None).isoformat(timespec="seconds")
CACHE = [{"consumer": "autowriter",   "created_at": _iso(2),   "last_hit_at": _iso(2)},
         {"consumer": "sanshengliubu", "created_at": _iso(1),   "last_hit_at": _iso(1)},
         {"consumer": "deskcore",     "created_at": _iso(120), "last_hit_at": _iso(120)}]
BATCHES = [{"created_at": _iso(3)}, {"created_at": _iso(30)}, {"created_at": _iso(100)},
           {"created_at": _iso(4), "params": {"source": "ingest"}}]   # D-126: tv-sync 补录批不算写作台生成
class _Q:
    def __init__(q, rows): q.rows, q.f = rows, {}
    def schema(q, *a): return q
    def select(q, *a, **k): return q
    def gte(q, col, v): q.f["gte"] = (col, v); return q
    def in_(q, col, vals): q.f["in"] = (col, list(vals)); return q
    def eq(q, col, v): q.f["eq"] = (col, v); return q
    def execute(q):
        rows = q.rows
        if "in" in q.f: col, vals = q.f["in"]; rows = [r for r in rows if r.get(col) in vals]
        if "eq" in q.f:
            col, v = q.f["eq"]; a, b = col.split("->>")
            rows = [r for r in rows if (r.get(a) or {}).get(b) == v]
        if "gte" in q.f: col, v = q.f["gte"]; rows = [r for r in rows if (r.get(col) or "") >= v]
        return types.SimpleNamespace(data=rows, count=len(rows))
class SBF:
    def schema(s, name): s._s = name; return s
    def table(s, name):
        return _Q({"batches": BATCHES, "versions": []}.get(name, []) if s._s == "autowriter" else CACHE)
st = c.gather(SBF(), _iso(48), _iso(24 * 7))
assert st["aw_batches"] == 2 and st["aw_batches_7d"] == 3, st
assert st["lib_hits"] == 1, f"窗内只有 autowriter 那 1 次算写作台, ssll 不算: {st}"
assert st["lib_hits_7d"] == 2, f"7 天参考也只数写作台(autowriter + deskcore), ssll 不算: {st}"
assert st["lib_by_consumer"] == {"autowriter": 1, "sanshengliubu": 1}, f"别的消费方要照印: {st}"
# D-126: 两次计数之间来了补录批 (补录数 > 总数) → 兜底 0, 不报负数、不误报暗着
class _QRace(_Q):
    def execute(q):
        r = _Q.execute(q)
        return types.SimpleNamespace(data=r.data, count=r.count + 5) if "eq" in q.f else r
class SBRace(SBF):
    def table(s, name):
        return _QRace({"batches": BATCHES, "versions": []}.get(name, []) if s._s == "autowriter" else CACHE)
assert c.gather(SBRace(), _iso(48), _iso(24 * 7))["aw_batches"] == 0

# ⑨ 窗口必须比每日 cron 长(重叠), 不然夜跑晚点/漏跑一天就留空档(codex review on #133 P2)
assert c.DEFAULT_WINDOW_HOURS > 24, f"默认窗口 {c.DEFAULT_WINDOW_HOURS}h 没和每日 cron 重叠"

# ⑥ main(): 哨兵行 + 退出码 = report 的 rc; gather 崩了 → 没有哨兵(让 daily-sync 的 grep 报"崩了")
import unittest.mock as m, types
fake_common = types.SimpleNamespace(get_supabase_client=lambda: object())
with m.patch.dict(sys.modules, {"_common": fake_common}), \
     m.patch.object(c, "gather", lambda sb, s, s7: S(aw_batches=3)), \
     m.patch.object(sys, "argv", ["x"]):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = c.main()
    assert rc == 1 and "LIBRARIAN_TRAFFIC_CHECK_DONE rc=1" in buf.getvalue(), buf.getvalue()[-200:]
def boom(sb, s, s7): raise RuntimeError("PostgREST down")
with m.patch.dict(sys.modules, {"_common": fake_common}), \
     m.patch.object(c, "gather", boom), m.patch.object(sys, "argv", ["x"]):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            c.main()
    except RuntimeError:
        pass
    else:
        raise AssertionError("gather 崩了不该被吞")
    assert "LIBRARIAN_TRAFFIC_CHECK_DONE" not in buf.getvalue(), "崩了还打哨兵 → daily-sync 会以为跑完了"
# ⑦ daily-sync.yml 真的在调它, 且 grep 的哨兵前缀一致
wf = open("../.github/workflows/daily-sync.yml", encoding="utf-8").read()
assert "python check_librarian_traffic.py" in wf, "夜跑没接这道检查"
assert "LIBRARIAN_TRAFFIC_CHECK_DONE rc=" in wf, "daily-sync 的哨兵 grep 和脚本不一致"
assert "--window-hours" not in wf, "夜跑不该自己传窗口 —— 默认值由脚本钉着(> 24h 重叠)"
print("check_librarian_traffic: 10/10 cases passed")
