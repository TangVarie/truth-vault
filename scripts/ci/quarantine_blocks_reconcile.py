import inspect
import sync_feishu_notes_to_truth_vault as M

src = inspect.getsource(M.main)

# 2026-09-04(D-053): 三处计数点收敛到 _count_quarantined() —— 它按「人认领过没有」
# 分流进 known_backlog 或 errors, 两边都算"这次没处理成"。所以本 guard 从
# 「断 errors += 1 这个字符串」改成断【真正要守的那件事】: 每个隔离分支都得走计数,
# 且 records_all_ok 必须把两个计数器【都】算上。只断字符串的话, 分流一重构就成空跑守卫。

# ── 2026-09-11(D-055): undeclared 不再隔离整行 ──
# owner 定: 未声明列按定义都是非核心列(核心 = field_mapping 的键, 都已声明),
# 值收进 raw_extra["_undeclared"], 行照常入库。所以这里原本那条
# 「undeclared 隔离分支必须走计数」已经没有对应的分支了。
# 但不能就这么删掉 —— 换成守【后继属性】: 这条路上的值一个都不许丢。
# (对账那一侧没被削弱: 行既然 upsert 了, 就盖上了 last_seen 戳, 本来就不会被报成消失。)
import _common as c
note, _, und_cols = M.transform_row(
    c.load_mapping("OKMAN_phase1"),
    "rD055",
    {"文案": "正文", "反馈链接": {"link": "https://x", "text": "x"},
     "运营刚加的列": "15"},
)
assert und_cols == ["运营刚加的列"], und_cols
assert note["raw_extra"]["_undeclared"] == {"运营刚加的列": "15"}, \
    "未声明列的值必须收进 raw_extra['_undeclared'] —— 不然就是静默丢数据"
assert note["raw_content"] == "正文" and note["publish_url"], \
    "同一行的核心数据必须照常进来(这正是 D-055 要换掉整行隔离的理由)"
assert "continue  # Don't upsert" not in src, \
    "undeclared 又变回整行隔离了 —— 一个非核心列会重新打死整表(D-055)"

# ── 缺必填隔离分支: 非占位行计失败, 占位行不计 ──
# 空占位(父记录占位/评论碎片)是正常噪音, 不计失败; 有 note-like 信号
# 却缺正文的行才是真丢数, 必须计失败。
missing = src[src.index("REQUIRED_NOTE_FIELDS ="):src.index("# Collect for the batched write")]
assert 'stats["empty_placeholder"] += 1' in missing, "空占位分支的计数锚点丢了"
assert "_count_quarantined(" in missing, \
    "缺必填(非占位)隔离分支没走计数"

# ── 计数本体: 没认领过的必须进 errors ──
cq = src[src.index("def _count_quarantined"):src.index("inherit_spec = mapping.get")]
assert 'stats["errors"] += 1' in cq and 'stats["known_backlog"] += 1' in cq, \
    "_count_quarantined 不再分流 errors / known_backlog"

# ── 对账闸: 断【行为】, 不断源码字符串 ────────────────────────────────
# 原来这里断的是 `records_all_ok = (errors + known_backlog) == 0` 这个字面量。
# 那正是本守卫开头自己警告过的写法 —— 判据一重构就成空跑。D-058 把判据收窄成
# 「没处理成的行里有没有【库里已经有 note】的」之后，它就失效了。
# 换成驱动真的 main() 验后继属性: 会造成误报的那种失败照旧挡死, 造不成的才放行。
import io, json, logging, os, sys
os.environ.setdefault("FEISHU_APP_ID", "x"); os.environ.setdefault("FEISHU_APP_SECRET", "y")

XHS = {"record_id": "rXHS", "fields": {"素人编号": "1", "笔记内容": "原文案", "方向": "提问贴",
                                       "笔记链接": {"link": "https://xhs/1", "text": "t"},
                                       "发布时间": 1788710400000, "流量状态": ["爆贴"],
                                       "曝光量": 100, "阅读量": 80, "互动量": 12}}
DY1 = {"record_id": "rDY1", "fields": {"素人编号": "2", "方向": "抖音",
                                       "笔记链接": {"link": "https://v.douyin.com/a", "text": "t"}}}
DY2 = {"record_id": "rDY2", "fields": {"素人编号": "3", "方向": "抖音",
                                       "笔记链接": {"link": "https://v.douyin.com/b", "text": "t"}}}

def run_gate(in_db):
    """in_db = 库里已经有 note 的 note_id 集合(喂给对账前置检查那次查询)。"""
    cap = {}
    class _Q:
        def schema(q, *a): return q
        def table(q, *a): return q
        def select(q, *a, **k): return q
        def eq(q, *a, **k): return q
        def in_(q, col, vals): q.asked = list(vals); return q
        def or_(q, *a, **k): return q
    qb = _Q()
    class F:
        def __init__(f, *a, **k): pass
        def list_records(f, *a, **k): return iter([XHS, DY1, DY2])
    M.FeishuClient = F
    M.get_supabase_client = lambda *a, **k: qb
    M.assert_db_schema_ready = lambda *a, **k: None
    M.begin_sync_run = lambda *a, **k: None
    M.complete_sync_run = lambda *a, **k: None
    M.ensure_project_exists = lambda *a, **k: None
    M.quarantine_record = lambda *a, **k: None
    M.fetch_acknowledged_quarantine = lambda sb, pid: {("rDY2", "inherit_prev_row_is_same_kind")}
    M.ensure_accounts_batch = lambda *a, **k: []
    M.upsert_metrics_batch = lambda *a, **k: (0, [])
    M.update_project_date_range = lambda *a, **k: None
    def pages(b, order_by=None):
        asked = getattr(b, "asked", None)
        if asked is not None:                 # 对账前置检查那次 in_() 查询
            b.asked = None
            return [{"note_id": i} for i in asked if i in in_db]
        return []                             # 对账本身
    M.fetch_all_pages = pages
    def up(sb, notes, dry_run=False, **_):
        cap["notes"] = notes; return [n["note_id"] for n in notes]
    M.upsert_notes_batch = up
    buf = io.StringIO(); h = logging.StreamHandler(buf); M.logger.addHandler(h)
    sys.argv = ["x", "SPX_phase1"]; rc = M.main(); M.logger.removeHandler(h)
    log = buf.getvalue()
    return rc, json.loads(log.split("Done: ")[1].split("\n")[0]), cap.get("notes", []), log

# ① 没处理成的那行【库里已经有 note】→ 不盖戳也不对账。
#    这是 COR-002/COR-011 真正要守的: 那条 note 这轮没盖戳, 放进对账会被报成"消失了"。
rc, st, notes, log = run_gate({"SPX_phase1_rDY2"})
assert st["known_backlog"] == 1, st
assert not [n for n in notes if n.get("last_seen_at")], \
    "没处理成的行在库里已经有 note, 却照样盖戳推进对账 —— 那条 note 会被报成假消失"
assert "不盖 last_seen 戳、也不做对账" in log, "对账闸没挡住"

# ② 同一条失败, 但【库里根本没有对应 note】→ 放行。
#    它对对账一个字都贡献不了, 挡着只会让真的孤儿行没人盘(SPX 因此停了 11 天)。
rc, st, notes, log = run_gate(set())
assert st["known_backlog"] == 1, st
assert [n for n in notes if n.get("last_seen_at")], \
    "失败行在库里没有 note, 对账被白挡了 —— SPX 就是这么停了 11 天的(D-058)"
assert "照常盖戳并对账" in log, log[-400:]

print("  ✓ 隔离走计数; 失败行在库里有 note 时禁止推进对账, 没有 note 时放行 (COR-002 + D-053 + D-058)")
