# owner 2026-09-11: 运营在飞书加的非核心列, 他不说就是不需要进库的 —— 先收着,
# 等大更新再一起处理。翻这道闸的理由: 之前一个非核心列没声明就把【整行】挡在外面,
# 而运营加列往往是整表加(OKMAN 一列丢 346 行 / ANSHEN 一族列丢 268 行)。
#
# 翻完之后危险整个挪到另一侧, 所以这块守卫的重点是【那一侧真的看得住】:
#   核心列(= field_mapping 的键)从飞书消失 → 必须红, 且点名像不像改名。
# 判据里"它以前填过吗"那一条不是优化, 是必需的: 实测 ANSHEN 的曝光/阅读/互动/
# 观众分析/蓝词全 0、LNKT 的 reads 全 0、TGV 的曝光阅读全 0 —— 只看"这轮没出现"
# 就报, 十几个项目天天误报, 正是这套东西一直在治的病。
import io, json, logging, os, sys
os.environ.setdefault("FEISHU_APP_ID", "x"); os.environ.setdefault("FEISHU_APP_SECRET", "y")
import sync_feishu_notes_to_truth_vault as s

FULL = {"素人编号": "1", "文案": "正文", "发布时间": 1788710400000,
        "反馈链接": {"link": "https://x", "text": "x"}, "方向": "D10-产品贴",
        "流量状态": ["爆贴"], "曝光量": 100, "阅读量": 80, "互动量": 12,
        "数据回收情况": "已回收", "观众分析": "性别分布：男性居多",
        "随贴评论": "评论", "蓝词字段": ["OKMAN口溶膜"], "笔记状态": "已发布"}
FILLED = ["raw_content", "publish_url", "publish_time", "account_id", "impressions",
          "reads", "interactions", "tier", "content_format", "actual_audience_data",
          "hit_blue_keywords", "data_quality_status", "intent"]

def run(fields, ever_filled, *, project="OKMAN_phase1", argv=(), rows=None):
    cap = {}
    class _Q:
        cols = ""
        def schema(q, *a): return q
        def table(q, *a): return q
        def select(q, c="", **k): q.cols = c; return q
        def eq(q, *a, **k): return q
    def fake_pages(qb, order_by=None):
        # PostgREST 会因为 notes 上没这列直接报错 —— 必须照着炸, 否则
        # 「拿中间量名去 select」这个 bug 在守卫里是看不出来的(它被下面的
        # 兜底 except 吞掉返回 [], 表现成"没有核心列消失")。
        bad = [c for c in str(getattr(qb, "cols", "")).split(",") if c.startswith("_")]
        if bad:
            raise RuntimeError(f'column notes.{bad[0]} does not exist')
        return rows if rows is not None else [
            {"note_id": "n1", **{col: "v" for col in ever_filled}}]
    class F:
        def __init__(f, *a, **k): pass
        def list_records(f, *a, **k): return iter([{"record_id": "r", "fields": fields}])
    s.FeishuClient = F
    s.get_supabase_client = lambda *a, **k: _Q()
    s.assert_db_schema_ready = lambda *a, **k: None
    s.begin_sync_run = lambda *a, **k: None
    s.complete_sync_run = lambda *a, **k: None
    s.ensure_project_exists = lambda *a, **k: None
    s.quarantine_record = lambda *a, **k: None
    s.fetch_acknowledged_quarantine = lambda sb, pid: set()
    s.ensure_accounts_batch = lambda *a, **k: []
    s.upsert_metrics_batch = lambda *a, **k: (0, [])
    s.update_project_date_range = lambda *a, **k: None
    s.fetch_all_pages = fake_pages
    def up(sb, notes, dry_run=False, **_):
        cap["notes"] = notes; return [n["note_id"] for n in notes]
    s.upsert_notes_batch = up
    buf = io.StringIO(); h = logging.StreamHandler(buf); s.logger.addHandler(h)
    sys.argv = ["x", project, *argv]; rc = s.main(); s.logger.removeHandler(h)
    log = buf.getvalue()
    return rc, json.loads(log.split("Done: ")[1].split("\n")[0]), cap.get("notes", []), log

# ① 新增非核心列 → 吸收, 行照常入库, 不红, 且有黄色待办清单
rc, st, notes, log = run(dict(FULL, **{"运营新加的列": "15"}), FILLED)
assert rc == 0 and st["errors"] == 0 and st["upserted"] == 1, st
assert notes[0]["raw_extra"]["_undeclared"] == {"运营新加的列": "15"}, notes[0].get("raw_extra")
assert notes[0]["raw_content"] == "正文" and notes[0]["publish_url"], \
    "同一行的核心数据必须照常进来 —— 这正是要换掉整行隔离的理由"
assert "运营新加了 1 个未声明列" in log and "raw_extra._undeclared" in log, \
    "待处理清单没打出来, '攒着等大更新'就会变成'攒着没人记得'"

# ② 核心列被改名 + 该列以前填过 → 红, 并点名像改名
renamed = {k: v for k, v in FULL.items() if k != "发布时间"}
renamed["发布日期"] = 1788710400000
rc, st, _, log = run(renamed, FILLED)
assert rc == 1 and st["missing_core_columns"] == 1, st
assert "核心列消失" in log and "发布时间" in log, log[-400:]
assert "很可能就是上面那几列被【改名】了" in log, "没点名改名嫌疑(owner 2026-09-11 明确要这个)"

# ③ 【防误报】常空的核心列不见了 → 不报。没有这条, 十几个项目天天红。
#    用「观众分析」而不是「阅读量」举例: 阅读量同属这一类(LNKT 的 reads 就是全空),
#    但它另外还被 D-056 的要害字段名单管着, 拿它做例子会把两道闸搅在一起。
rc, st, _, _ = run({k: v for k, v in FULL.items() if k != "观众分析"},
                   [col for col in FILLED if col != "actual_audience_data"])
assert rc == 0 and st["missing_core_columns"] == 0, \
    f"从来没填过的核心列不见了也报 → 会天天误报(LNKT reads / ANSHEN 曝光 就是这种): {st}"

# ④ 核心列消失但这轮没有新列 → 红, 且说清是删列不是改名
rc, st, _, log = run({k: v for k, v in FULL.items() if k != "反馈链接"}, FILLED)
assert rc == 1 and st["missing_core_columns"] == 1, st
assert "是【删列】或者运营不再填了" in log, log[-400:]

# ── 下面四条是 codex PR#125 review 逐条验证后改的, 都直接调探针本体 ──
# 用【真的 mapping】而不是造一份, 因为这三个 bug 全是真表的形状触发的。
from _common import load_mapping as _lm
def probe(project, seen, rows):
    class _Q:
        cols = ""
        def schema(q, *a): return q
        def table(q, *a): return q
        def select(q, c="", **k): q.cols = c; return q
        def eq(q, *a, **k): return q
    def pages(qb, order_by=None):
        bad = [c for c in str(qb.cols).split(",") if c.startswith("_")]
        if bad: raise RuntimeError(f"column notes.{bad[0]} does not exist")
        return rows
    s.fetch_all_pages = pages
    return s._detect_missing_core_columns(_Q(), _lm(project), set(seen))

# ⑤ 一个目标有多个源列时, 只要还有一个源列在, 就不算断源。
#    RIO 同期两张表列名不一样(表1「曝光量」/表2「曝光数」, mapping 自己注了
#    「表1 无这些列、表2 无上面的量列」)。实测库里存的原始行: 曝光数 186 行、
#    曝光量 0 行 —— 按单列判的话 RIO 每晚都报「曝光量消失了」, 红 + 停对账。
rio_t2 = ["素人编号", "文案", "发布时间", "反馈链接", "方向",
          "状态", "曝光数", "阅读数", "互动数", "数据回收情况"]
got = probe("RIO_phase1", rio_t2, [{"note_id": "n1", "impressions": 1, "reads": 1,
                                    "interactions": 1, "tier": "爆", "tier_source": "状态字段",
                                    "data_quality_status": "已回收"}])
assert got == [], f"表2 的列名在场却报表1 的旧列名消失 → RIO 每晚红且停对账: {got}"

# ⑥ tier 可以【不靠源列】产生: 互动量过阈值 → tier_source='数值推断'。
#    TGV 的 14 条 tier 全部是这么来的(它的「笔记阶段」列在飞书里是空的),
#    拿"tier 有值"当"那列填过"的证据 → 那列一消失就误报。
okman_no_status = [c for c in _lm("OKMAN_phase1")["field_mapping"] if c != "流量状态"]
got = probe("OKMAN_phase1", okman_no_status,
            [{"note_id": "n1", "tier": "爆", "tier_source": "数值推断"}])
assert got == [], f"把数值推断出来的 tier 当成源列填过的证据(TGV 就会这样误报): {got}"
got = probe("OKMAN_phase1", okman_no_status,
            [{"note_id": "n1", "tier": "爆", "tier_source": "状态字段"}])
assert got == ["流量状态"], f"tier 真是那列产的, 它消失了却不报: {got}"

# ⑦ field_mapping 里 _ 开头的中间量不在白名单时【不监控】。回退成拿中间量名去
#    select 的话 PostgREST 直接报错 → 被兜底 except 吞掉返回 [] → 整道闸静默失效,
#    同一轮真有核心列被改名也不会报。HXZ/NUC/NRT/LNKT 都有这种中间量。
hxz = [c for c in _lm("HXZ_FB")["field_mapping"]
       if c not in ("随贴评论素人", "发布时间")]
got = probe("HXZ_FB", hxz, [{"note_id": "n1", "publish_time": "2026-01-01"}])
assert got == ["发布时间"], \
    f"未知中间量把 select 毒化了 → 探针整个静默失效, 真的改名也报不出来: {got}"

# ⑧ dry-run 也要查。部署流程要求先手动 dry-run 一遍再真跑, 在那一步放过
#    「核心列被改名」, 等于把这道闸从最该拦的时刻挪开。
rc, st, _, _ = run(renamed, FILLED, argv=("--dry-run",))
assert st["missing_core_columns"] == 1, f"dry-run 把核心列改名检测整个跳过了: {st}"

# ⑨ _undeclared 是【当前这一行的镜像】, 不跨轮累积 —— 这是选定的口径, 钉住它。
#    (codex PR#125 review 提议跨轮 merge, 没采纳: 飞书按行省略空字段, 所以"这轮
#     没返回 A"多数时候意味着运营把 A 删了或清空了 —— merge 会让库里留着一个源头
#     已经没有的值, 而且没有任何一条路径会再把它清掉。待处理清单靠每轮的
#     ::warning 维持, 不依赖累积。要存档另起一张观察日志表, 不该挂在 note 上。)
_, _, n1, _ = run(dict(FULL, **{"新列A": "a1"}), FILLED)
_, _, n2, _ = run(dict(FULL, **{"新列B": "b1"}), FILLED)
assert n1[0]["raw_extra"]["_undeclared"] == {"新列A": "a1"}, n1[0]["raw_extra"]
assert n2[0]["raw_extra"]["_undeclared"] == {"新列B": "b1"}, \
    f"_undeclared 跨轮累积了 —— 运营删掉的列会永远留在库里且没人清: {n2[0]['raw_extra']}"

print("  ✓ 非核心列吸收不拖红(值留 _undeclared) · 核心列消失才红 · 常空列不误报 · "
      "改名/删列分得开 · 多源列不误报 · 数值推断 tier 不算证据 · 未知中间量不毒化探针 · dry-run 也查")
