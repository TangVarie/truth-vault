# 2026-09-10: 运营把 ANSHEN 飞书表里三列【就地改名】(同一张表 tblEXAMPLE000001):
#   发布日期→发布时间 · 笔记链接→反馈链接 · 流量状况→流量状态
# 旧名在飞书返回里一行都不剩, mapping 还指着旧名 → 268 行整表隔离。
#
# 这道守卫盯的是【修法】而不只是"别隔离": 把改名后的列塞进 raw_extra 也能让
# undeclared 变空、夜跑转绿, 但 publish_time / publish_url / tier 源会全部变 NULL,
# 而且没有任何症状 —— 正是 D-053 E 段记的 LNKT 教训(预声明关掉报警器)。
# 所以断的是【值真的落到了目标字段】, 不是断 mapping 里有没有那个 key。
import _common as c, sync_feishu_notes_to_truth_vault as s
mp = c.load_mapping("ANSHEN_phase1")

# 9/10 隔离行的真实三种形状(143 行全套 20 列 / 69 行只带下次巡查时间 / 56 行只带发布时间)
full20 = ["下次巡查时间","反馈链接","发布时间","实时数据.评论数","巡查状态","已确认存活",
          "平台","排队刷新","是否巡查","最近检查时间","流量状态","置顶状态","评论关键词",
          "评论区快照","评论状态","诊断信息","负面状态","负面评论快照","负面词","连续失败次数"]
base = ["素人编号","笔记内容","方向","笔记状态","随贴评论","主页链接","账号名",
        "笔记配图","品牌反馈","随贴评论配图","相关截图"]

def mk(extra):
    r = {k: "v" for k in base + extra}
    r["笔记内容"] = "正文"
    if "反馈链接" in r: r["反馈链接"] = {"link": "https://xhs/1", "text": "x"}
    if "发布时间" in r: r["发布时间"] = 1788710400000
    if "流量状态" in r: r["流量状态"] = ["爆贴"]
    return r

for name, extra in [("143行全套", full20), ("69行", ["下次巡查时间"]), ("56行", ["发布时间"])]:
    note, _, und = s.transform_row(mp, "r", mk(extra))
    assert und == [], (name, und)

# ① 改名的三列必须【落到目标字段】, 不是躺在 raw_extra 里
note, _, _ = s.transform_row(mp, "r", mk(full20))
assert note.get("publish_time"), "发布时间 没接上 publish_time"
assert note.get("publish_url"), "反馈链接 没接上 publish_url"
assert note.get("tier") == "爆", f"流量状态 没接上 tier 源: tier={note.get('tier')}"
for col, field in (("发布时间", "publish_time"), ("反馈链接", "publish_url"), ("流量状态", "tier")):
    assert col not in (note.get("raw_extra") or {}), \
        f"{col} 被塞进了 raw_extra —— {field} 会变 NULL 且没有任何症状(D-053 E 段 LNKT 教训)"

# ② 旧名已经不存在了, 不许再留在 mapping 里假装还能用
fm = mp["field_mapping"]
for dead in ("发布日期", "笔记链接", "流量状况"):
    assert dead not in fm, f"mapping 还指着已经不存在的旧列名 {dead}"
for live, tgt in (("发布时间", "publish_time"), ("反馈链接", "publish_url"), ("流量状态", "_status_raw")):
    assert fm.get(live) == tgt, f"{live} 应该映到 {tgt}, 实际 {fm.get(live)!r}"

# ③ 2026-09-11: owner 按 D-056 的报错去飞书建了「数据整理」键值文本列
#    (曝光量：X；阅读量：Y；互动量：Z, 与 BJS 同名列同格式, 实测 123 行有值)。
#    这里断的同样是【值真的落到了三个指标字段】—— 只把它声明进 raw_extra 的话,
#    undeclared 会变空、夜跑转绿, 而 impressions/reads/interactions 仍旧全 NULL,
#    D-056 那道闸也就白设了。
row = mk(full20); row["数据整理"] = "曝光量：107；阅读量：7；互动量：1"
note, metric, und = s.transform_row(mp, "r", row)
assert und == [], f"数据整理 没声明: {und}"
assert (note.get("impressions"), note.get("reads"), note.get("interactions")) == (107, 7, 1),               ("数据整理 没接上三个指标字段, 只是躺在 raw_extra 里 —— "
     f"impressions={note.get('impressions')} reads={note.get('reads')} "
     f"interactions={note.get('interactions')}")
assert metric.get("impressions") == 107, "指标没同时进 metric_snapshots"
#    接上指标【不会】触发数值推断: D-062 起数值推断只看 comments_count, 与互动量无关。
#    下面这条断的是"人工标了无水花, 数字再好也不能翻案"。
note2, _, _ = s.transform_row(mp, "r", dict(
    row, 流量状态=["无水花"], 数据整理="曝光量：2417；阅读量：300；互动量：12"))
assert note2["tier"] == "趴", (
    f"运营标了无水花, 却被数字推成 {note2['tier']} —— 数值推断不该覆盖人工判定")

# ── ④ 2026-09-15/16(D-059): SPX 重演同一幕 ──────────────────────────
# 运营把 SPX 的「笔记链接」就地改名成「反馈链接」(与 ANSHEN 9/10 同一套全库通用
# 命名), 同期加了一族巡查列。9/16 夜跑实测 488 行里已有 35 行 publish_url 变 NULL。
# 断的还是那件事: 值真的落到 publish_url, 不是躺在 raw_extra。
spx = c.load_mapping("SPX_phase1")
patrol = ["巡查状态", "是否巡查", "是否截图", "已确认存活", "最近检查时间", "下次检查时间",
          "连续失败次数", "排队刷新", "诊断信息", "置顶状态", "评论状态", "评论关键词",
          "评论区快照", "负面状态", "负面词", "负面评论快照", "实时数据.评论数",
          "上次评论数", "关注情况"]
spx_row = {"素人编号": "1", "笔记内容": "正文", "发布时间": 1788710400000,
           "方向": "提问贴", "流量状态": ["爆贴"], "曝光量": 100, "阅读量": 80,
           "互动量": 12,
           # text 故意写成一个【不是链接】的显示文字 —— 取错字段当场露馅
           "反馈链接": {"link": "http://xhslink.cn/o/2FfDKWygsav", "text": "看笔记"},
           **{k: "v" for k in patrol}}
note3, _, und3 = s.transform_row(spx, "rSPX", spx_row)
assert und3 == [], f"SPX 巡查列族没声明全: {und3}"
# ⚠️ 断【等于那个 URL】而不是断真值。飞书 URL 列返回 {"link":…, "text":…},
#    取 text 的话这里会存成显示文字("看笔记")—— 一个用不了的 label, 而 truthy
#    断言照样过。fixture 故意让 text ≠ link 把这条钉死。(codex PR#127 review P1)
assert note3.get("publish_url") == "http://xhslink.cn/o/2FfDKWygsav", (
    f"反馈链接 没接上 publish_url 的真地址, 实际 {note3.get('publish_url')!r} —— "
    "要么被塞进 raw_extra(链接静默变 NULL, D-054 教训), 要么取成了显示文字")
#    纯文本 URL 列(没有 link 键)照样收, 并且首尾空白要去掉 ——
#    实测全库 5661 条 publish_url 里 738 条前后带空白, 带空格的 URL 下游用不了。
note4, _, _ = s.transform_row(spx, "rSPX2", dict(
    spx_row, 反馈链接=" http://xhslink.com/o/ExAmPlE4Abc "))
assert note4["publish_url"] == "http://xhslink.com/o/ExAmPlE4Abc", (
    f"纯文本 URL 列没收好或首尾空白没去掉: {note4['publish_url']!r}")
#    只有 text 没有 link 的字典(非 URL 类型的单元格映到了这一列)也得收住 ——
#    只认 link 的话这类行会静默变 NULL。
note5, _, _ = s.transform_row(spx, "rSPX3", dict(
    spx_row, 反馈链接={"text": " http://xhslink.com/o/onlytext "}))
assert note5["publish_url"] == "http://xhslink.com/o/onlytext", (
    f"没有 link 键的字典没回退到 text: {note5.get('publish_url')!r}")
assert "反馈链接" not in (note3.get("raw_extra") or {}), "反馈链接 被塞进了 raw_extra"
assert "笔记链接" not in spx["field_mapping"], "mapping 还指着已经不存在的旧列名 笔记链接"
assert spx["field_mapping"].get("反馈链接") == "publish_url", spx["field_mapping"].get("反馈链接")

print("  ✓ ANSHEN 三种真实行形状 undeclared=[] · 改名三列真的落到 publish_time/publish_url/tier · 旧名已摘")
print("  ✓ SPX 同一幕(笔记链接→反馈链接)也接上了 publish_url, 巡查列族已声明")

# ── ⑤ 2026-09-16 owner 定: 「反馈链接」是全库标准列名 ─────────────────
# 运营在按这套命名逐张改表(ANSHEN 9/10 → SPX 9/15)。每张表被改到时都红一晚,
# 这道守卫把口径钉住, 并且要求落后的表把新名【并列声明】成别名 —— 两个源列
# 映同一个目标是既有用法(RIO 曝光量/曝光数), 而 D-058 的核心列消失检测按目标
# 分组, 只有两个名字都不见了才报。所以改名对已经并列声明的表是无感的。
import glob, yaml as _y
legacy = []
for _f in sorted(glob.glob("../mappings/*.yaml")):
    _m = _y.safe_load(open(_f, encoding="utf-8")) or {}
    _fm = _m.get("field_mapping") or {}
    _srcs = [k for k, v in _fm.items() if v == "publish_url"]
    if not _srcs:
        continue                      # 本表不映 publish_url, 不管
    _name = _m.get("project_id") or _f
    assert "反馈链接" in _srcs, (
        f"{_name} 的 publish_url 源列是 {_srcs}, 没有「反馈链接」。"
        "owner 2026-09-16 定它是全库标准列名 —— 旧名可以保留成别名并列声明, "
        "但新名必须在, 否则运营改到这张表时会红一晚(ANSHEN/SPX 各踩过一次)。")
    if len(_srcs) > 1:
        legacy.append((_name, _srcs))
        assert _srcs[-1] == "反馈链接", (
            f"{_name} 把「反馈链接」声明在旧名之前 —— transform 按声明序覆盖, "
            f"两名同时在场时会取到旧名: {_srcs}")
print(f"  ✓ 全库 publish_url 都认「反馈链接」; 仍带旧名别名的 {len(legacy)} 张: "
      f"{[n for n, _ in legacy]}")
