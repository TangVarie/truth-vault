"""check_core_fields_absent.py —— 原 ci.yml python job「要害字段整列产不出来 → 直接红, 不给认领 (D-056, owner 2026-09-11)」的内联块, 逐字搬出 (ci.yml 体积闸 G6)。

    cd scripts && python check_core_fields_absent.py

只搬不改: 标记行以下与 2ba9c5b 的 heredoc 正文逐字相同; ci.yml 那一步的 name / working-directory 不变。
12-09 起假库 _Q 多认 in_ / lt 两个方法 (发布时间往后挪的闸读库用; 读不成会红, 对照组 ① 就过不去), 别的没动。
"""
# ── 以下逐字搬自 ci.yml「要害字段整列产不出来 → 直接红, 不给认领 (D-056, owner 2026-09-11)」的内联块 (2ba9c5b), 一字未改 (D-075 / G6) ──
# owner 2026-09-11: "我发现有表连我们常规要看的列都没有?比如数据什么的?这种肯定就
# 没意义了啊, 这种最关键的如果 mapping 的时候没有纳入, 应该需要有兜底的报错,
# 然后让运营去查表改表" + "全部需要在库里面算的都要盯上, 而且不能只是单一指标是
# 全部指标" + "直接红, 不给认领"。
#
# 为什么 D-055 那道闸兜不住: 它只报【以前填过、现在不见了】。ANSHEN 的曝光/阅读/
# 互动**从来就没映过**, 在那套判据里"一列都没有"和"一列都没变"长得一模一样 ——
# 这道闸就是专门补那个盲区的, 所以下面每一条都得真的驱动 main() 来证。
import io, json, logging, os, sys
os.environ.setdefault("FEISHU_APP_ID", "x"); os.environ.setdefault("FEISHU_APP_SECRET", "y")
import sync_feishu_notes_to_truth_vault as s

FULL = {"素人编号": "1", "文案": "正文", "发布时间": 1788710400000,
        "反馈链接": {"link": "https://x", "text": "x"}, "方向": "D10-产品贴",
        "流量状态": ["爆贴"], "曝光量": 100, "阅读量": 80, "互动量": 12,
        "数据回收情况": "已回收", "观众分析": "性别分布：男性居多",
        "随贴评论": "评论", "蓝词字段": ["OKMAN口溶膜"], "笔记状态": "已发布"}
# 存量库里填过哪些列 —— 只用来喂 D-055 那道闸, 让它在本守卫里全程闭嘴,
# 免得两道闸的红搅在一起分不清是谁报的。
NEVER_FILLED: list[str] = []
_LM0 = s.load_mapping

def run(rows, *, argv=("OKMAN_phase1",), acked=frozenset(), platform=None):
    cap = {}
    if platform:
        # 换掉 mapping 的 platform, 其余照旧 —— 专门验【main() 真把 platform
        # 传下去了】。上面那几条单元断言只证明函数本身对, 调用点漏传照样绿。
        _real_lm = s.load_mapping
        s.load_mapping = lambda pid: {**_real_lm(pid), "platform": platform}
    else:
        s.load_mapping = _LM0
    class _Q:
        def schema(q, *a): return q
        def table(q, *a): return q
        def select(q, *a, **k): return q
        def eq(q, *a, **k): return q
        # 12-09: 发布时间往后挪的闸按 in_ / lt 读库; 读不成算「没查成」(红), 假库得认这两个方法, 不然 ① 对照组就红了
        def in_(q, *a, **k): return q
        def lt(q, *a, **k): return q
    class F:
        def __init__(f, *a, **k): pass
        def list_records(f, *a, **k):
            return iter([{"record_id": f"r{i}", "fields": r}
                         for i, r in enumerate(rows)])
    s.FeishuClient = F
    s.get_supabase_client = lambda *a, **k: _Q()
    s.assert_db_schema_ready = lambda *a, **k: None
    s.begin_sync_run = lambda *a, **k: None
    s.complete_sync_run = lambda *a, **k: None
    s.ensure_project_exists = lambda *a, **k: None
    s.quarantine_record = lambda *a, **k: None
    # 「认领过」的极端情形: 隔离表里什么都认领了。要害字段照样得红。
    s.fetch_acknowledged_quarantine = lambda sb, pid: set(acked)
    s.ensure_accounts_batch = lambda *a, **k: []
    s.upsert_metrics_batch = lambda *a, **k: (0, [])
    s.update_project_date_range = lambda *a, **k: None
    s.fetch_all_pages = lambda qb, order_by=None: [
        {"note_id": "n1", **{c: "v" for c in NEVER_FILLED}}]
    def up(sb, notes, dry_run=False, **_):
        cap["notes"] = notes; return [n["note_id"] for n in notes]
    s.upsert_notes_batch = up
    buf = io.StringIO(); h = logging.StreamHandler(buf); s.logger.addHandler(h)
    sys.argv = ["x", *argv]; rc = s.main(); s.logger.removeHandler(h)
    log = buf.getvalue()
    return rc, json.loads(log.split("Done: ")[1].split("\n")[0]), cap.get("notes", []), log

drop = lambda *cols: {k: v for k, v in FULL.items() if k not in cols}

# ① 一切正常 → 不报。这条是其余各条的对照组。
rc, st, notes, _ = run([FULL])
assert rc == 0 and st["missing_capabilities"] == [], st

# ② ANSHEN 形: 三个指标一列都没有 → 红, 且**三个都点名**
#    (owner: "不能只是单一指标是全部指标")
rc, st, _, log = run([drop("曝光量", "阅读量", "互动量")])
assert rc == 1, f"整表没有任何指标却跑绿了: {st}"
assert set(st["missing_capabilities"]) == {"impressions", "reads", "interactions"}, st
for zh in ("曝光量", "阅读量", "互动量"):
    assert zh in log, f"只点名了一部分指标, {zh} 没点到 —— owner 要的是全部: {log[-500:]}"
assert "去飞书查表" in log, "没告诉运营该去干什么, 报了也落不了地"

# ③ LNKT 形: 只缺一个指标(阅读量) → 照样红。
#    "有曝光有互动就算有数据"那种写法会在这里绿掉。
rc, st, _, _ = run([drop("阅读量")])
assert rc == 1 and st["missing_capabilities"] == ["reads"], \
    f"三个指标只缺一个就放过 → 等于承认可以只看单一指标: {st}"

# ④ 【防误报】整表曝光都是 0 → 不报。0 是数据(这条笔记真的没人看),
#    写成 `if n.get(col)` 的话这里会绿转红。
rc, st, _, _ = run([dict(FULL, 曝光量=0, 阅读量=0, 互动量=0)])
assert rc == 0 and st["missing_capabilities"] == [], \
    f"把 0 当成空 → 一张全是 0 的表会被报成产不出指标, 这是误报: {st}"

# ⑤ tier 的"空"是 '未知' 不是 NULL —— 全表判不出档必须报。按 NULL 数的话这里会绿。
#    2026-09-17 (D-062) 之前这条用 OKMAN 真实的「评估中 → 未知」规则造 '未知'; 现在
#    评估中 是正式档位(评论数 20~50), 全库没有哪条规则再产 '未知' 了。但这个性质仍要守
#    (库里还有 115 行历史 '未知', 而且哪张表若把待定状态映成 未知, 不能算它有 tier),
#    所以临时给 mapping 注入一条「观察中 → 未知」规则来造它。OKMAN 没有评论数列,
#    数值推断(只看 comments_count)不会把它推上去, 落地就是一张全 '未知' 的表。
_LM_real = _LM0
_LM0 = lambda pid: (lambda m: {**m, "tier_extraction": {**m["tier_extraction"],
           "rules": [{"match_contains": ["观察中"], "tier": "未知"}, *m["tier_extraction"]["rules"]]}})(_LM_real(pid))
rc, st, notes, _ = run([dict(FULL, 流量状态=["观察中"])])
_LM0 = _LM_real
assert notes and notes[0].get("tier") == "未知", \
    f"这条用例没造出 '未知' tier, 下面那句断言就是空跑: {notes[0].get('tier') if notes else None}"
assert rc == 1 and "tier" in st["missing_capabilities"], \
    f"全表 tier 都是 '未知' 却算有 tier —— 飞轮就没有正负样本了: {st}"
#    评估中 是真档位: 一张全 评估中 的表【算有 tier】, 不得误报成产不出要害字段。
rc, st, notes, _ = run([dict(FULL, 流量状态=["评估中"])])
assert notes and notes[0].get("tier") == "评估中", notes[0].get("tier") if notes else None
assert "tier" not in st["missing_capabilities"], f"评估中 被当成空 tier 误报了 (D-062): {st}"
#    tier 整个没映(NULL)当然也得报。
rc, st, _, _ = run([drop("流量状态")])
assert rc == 1 and "tier" in st["missing_capabilities"], st

# ⑥ 不给认领(owner 原话): 隔离表里全认领了, 要害字段照样计 errors,
#    一条也不许挪进 known_backlog 变成黄的。
rc, st, _, _ = run([drop("曝光量", "阅读量", "互动量")],
                   acked={("r0", "x"), ("r0", "undeclared_fields")})
assert rc == 1 and st["known_backlog"] == 0 and st["errors"] >= 3, \
    f"要害字段被路由进「已知待办」→ 红转黄, 然后就没人看了(D-056 明确不给认领): {st}"

# ⑦ 【防误报】--limit 截断时不报: 只扫了一页, "整列没值"根本没依据。
rc, st, _, _ = run([drop("曝光量", "阅读量", "互动量"), FULL],
                   argv=("OKMAN_phase1", "--limit", "1"))
assert st["missing_capabilities"] == [], \
    f"--limit 截断也报 → 每次抽样调试都红: {st}"

# ⑧ 「全部指标」按**平台**算。抖音创作者面板只有播放量, 没有曝光/阅读之分 ——
#    实测 LNKT(全库唯一 platform: douyin)的「数据汇总」20 项里没有阅读量, 也不可能有。
#    要求它 = 让运营去填一个平台不产出的数字, 永久红在谁也改不好的地方。
#    小红书一项不减: 同一份缺阅读量的数据换成小红书项目照样红。
from _common import load_mapping as _lm8
assert _lm8("LNKT_phase1")["platform"] == "douyin", "LNKT 不再是抖音表, 这条用例的前提没了"
dy = [{"impressions": 1, "interactions": 1, "tier": "爆", "publish_time": "2026-01-01",
       "content_format": "情感叙事", "account_id": "a1"}]          # 无 reads
assert s._detect_missing_capabilities(dy, "douyin") == [], \
    f"对抖音表要阅读量 —— 运营改不好, 夜跑会永久红: {s._detect_missing_capabilities(dy, 'douyin')}"
assert [c for c, _ in s._detect_missing_capabilities(dy, "xiaohongshu")] == ["reads"], \
    "小红书也不要阅读量了 —— 减项减过头, 15 张小红书表全失守"
assert [c for c, _ in s._detect_missing_capabilities(dy)] == ["reads"], \
    "不传平台时默认放过 —— 新平台接进来会静默失守, 默认必须是全量要求"
# 抖音也**只**减阅读量这一项, 别顺手把曝光互动也放了
assert set(c for c, _ in s._detect_missing_capabilities(
    [{"tier": "爆", "publish_time": "x", "content_format": "y", "account_id": "z"}],
    "douyin")) == {"impressions", "interactions"}, "抖音减项减多了"
#    ——— 上面三条只验函数; 下面这两条驱动真的 main(), 验【调用点真把 platform 传了】。
rc, st, _, _ = run([drop("阅读量")], platform="douyin")
assert rc == 0 and st["missing_capabilities"] == [], \
    f"main() 没把 platform 传给自检 —— 抖音表照样被要阅读量: {st}"
rc, st, _, _ = run([drop("阅读量")])          # 同一批数据, 小红书 → 照样红
assert rc == 1 and st["missing_capabilities"] == ["reads"], st

# ⑨ 报了错**不许**顺手把对账也停掉。这条是位置的守卫:
#    "这张表没有阅读量"和"这一轮扫得完不完整"无关, 把自检塞到 full_scan
#    前面去的话, LNKT 会从此永久停对账(SPX 已经 11 天没对过账了)。
rc, st, notes, _ = run([drop("曝光量", "阅读量", "互动量")])
assert rc == 1 and notes and notes[0].get("last_seen_at"), \
    "要害字段报错把 last_seen/对账 一起拦了 —— 孤儿行会攒到没人收得动"

# ⑩ D-056 续(owner 2026-09-17, 按「2」): 表【结构上】产不出的要害字段, 在 mapping 的
#    capabilities_absent 里带理由声明 → 只降为醒目告警, 不红; 没声明的照旧红。
#    TGV 形: 6 月接的早期表没有曝光/阅读/方向列, 6/8 之后第一次手动同步(run #171)就被判红。
_LM_real = _LM0
def _with_absent(decl, unmap=()):
    def _lm(pid):
        m = _LM_real(pid)
        fm = {k: v for k, v in m["field_mapping"].items() if k not in unmap}
        return {**m, "field_mapping": fm, "capabilities_absent": decl}
    return _lm
_LM0 = _with_absent({"impressions": "早期表未回收曝光", "reads": "同上"}, unmap=("曝光量", "阅读量"))
rc, st, _, log = run([drop("曝光量", "阅读量")])
_LM0 = _LM_real
assert rc == 0 and st["missing_capabilities"] == [], f"声明过的字段还红: {st}"
assert st.get("missing_capabilities_exempt") == ["impressions", "reads"], st
assert "已声明豁免" in log and "早期表未回收曝光" in log, "豁免要喊出来并带理由, 不许静默"
#    只豁免声明过的: 声明了曝光/阅读, 互动量也缺 → 互动量照旧红
_LM0 = _with_absent({"impressions": "x", "reads": "y"}, unmap=("曝光量", "阅读量"))
rc, st, _, _ = run([drop("曝光量", "阅读量", "互动量")])
_LM0 = _LM_real
assert rc == 1 and st["missing_capabilities"] == ["interactions"], f"豁免放宽到了没声明的字段: {st}"

# ⑪ 豁免自动过期: 声明为产不出的字段这一轮有值了 → 红, 让人删声明。
#    不然它以后再整列消失也没人知道 —— 那就把 D-056 又关掉了。
#    (用 content_format: 它由方向拆解产出, 不经 field_mapping, 所以不会先撞"二选一"。)
_LM0 = _with_absent({"content_format": "本表无方向列"})
rc, st, _, log = run([FULL])
_LM0 = _LM_real
assert rc == 1 and st.get("stale_capability_exemptions") == ["content_format"], f"豁免过期没红: {st}"
assert "豁免已过期" in log
#    --limit 截断时判不了"整列", 过期判定也不许乱报
_LM0 = _with_absent({"content_format": "x"})
rc, st, _, _ = run([FULL, FULL], argv=("OKMAN_phase1", "--limit", "1"))
_LM0 = _LM_real
assert st.get("stale_capability_exemptions", []) == [], f"截断也报过期 → 抽样调试就红: {st}"

# ⑫ 声明本身要合法, 而且在动任何数据之前就红: 不是要害字段 / 没写理由 / 和 field_mapping 冲突。
for bad in ({"likes": "x"}, {"content_format": ""}, {"content_format": None}, ["impressions"]):
    _LM0 = _with_absent(bad)
    try:
        run([FULL])
    except ValueError as exc:
        assert "capabilities_absent" in str(exc), exc
    else:
        raise AssertionError(f"非法的 capabilities_absent 没被拒: {bad!r}")
    finally:
        _LM0 = _LM_real
_LM0 = _with_absent({"impressions": "x"})          # OKMAN 自己就映了 曝光量 → impressions
try:
    run([FULL])
except ValueError as exc:
    assert "二选一" in str(exc), exc
else:
    raise AssertionError("声明产不出却又映了列 → 必须拒")
finally:
    _LM0 = _LM_real
#    全库 mapping 的声明都得是要害字段名; TGV 的三条结构性缺失必须声明着(不然每次手动同步都红)。
import glob as _g, yaml as _y
_valid = {c for c, _ in s._REQUIRED_CAPABILITIES}
for _f in sorted(_g.glob("../mappings/*.yaml")):
    _decl = _y.safe_load(open(_f, encoding="utf-8")).get("capabilities_absent") or {}
    assert set(_decl) <= _valid, f"{_f}: capabilities_absent 里有不认识的字段 {set(_decl) - _valid}"
_tgv = _y.safe_load(open("../mappings/TGV_phase1.yaml", encoding="utf-8")).get("capabilities_absent") or {}
assert {"impressions", "reads", "content_format"} <= set(_tgv), \
    f"TGV 的结构性缺失(曝光/阅读/方向)必须声明豁免, 不然每次手动同步都红(run #171): {_tgv}"

print("  ✓ 三指标全要 · 0 不算空 · tier 未知算空 · 不给认领 · 截断不误报 · 按平台减项 · 不拦对账 · 结构性缺失可声明豁免(会过期)")
