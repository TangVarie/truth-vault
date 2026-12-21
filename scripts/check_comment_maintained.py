#!/usr/bin/env python3
"""comment_maintained 分来路记录, 与 synthetic 正交 (D-060) + 「维护情况」取值分路 (A2)
   + 投流三态 (A4)。

从 ci.yml 抽出来的 (2026-09-22)。抽的原因是硬的, 不是洁癖:
ci.yml 涨到 516,314 字节时 GitHub 直接 startup_failure —— 0 个 job、瞬间红、
日志里什么都没有, 只在运行名上把 workflow 名换成了文件路径。上一版 511,110 字节
还能跑。所以这个文件的体积是【真闸】, 不是风格问题。新守卫一律写成 scripts/ 里的
脚本, ci.yml 只留一行调用 (D-075 已经定过这个方向, 这次是被撞出来的实证)。
体积棘轮见 scripts/check_system_map.py 的 G6。

跑法: cd scripts && python check_comment_maintained.py
"""

# owner 2026-09-16: "评论数过了50, 但这有可能是我们刷的, 所以其真实的流量一般般"
#
# 第一版只写一个布尔, 被 codex PR#128 P1 指出内部矛盾。查实测(爆款内按来路分):
#     ① 铺评工单   n=28  中位互动 13
#     ② 起量后干预 n=39  中位互动 856~1225
#     ④ 无干预信号 n=306 中位互动 303
# ② 比【完全没有干预信号】的爆款还高 3~4 倍 —— 是真赢家(对已爆的帖做二次运营)。
# 所以 codex 建议的"把 comment_maintained=true 整体剔出训练集"是【错的】,
# 那会删掉 39 条最真的爆款。真正的问题是一个布尔拆不开两种相反语义 → 改记 routes。
#
# 本守卫钉住四件事, 全部断行为不断源码字符串(D-051):
#   (1) 两条来路必须【分开】记, 不许合并;
#   (2) 爆帖控评置顶 / 爆帖置顶评论 两列必须认(codex P2: 此前完全漏网);
#   (3) routes 顺序必须【跨进程】确定, 否则 upsert 每晚写出不同 JSON;
#   (4) 不许并进 synthetic —— 真爆贴也会控评。
# 后来加的判据和闸各有一节, 钉什么写在各节开头 (⑪ 起)。最新一节是 ⑰ (批 4 ⑤): linkcheck「置顶状态」只认
# 置顶成功 / 置顶掉了, 走起量后干预; 认不出的取值只告警、只报项目和篇数。
import os, sys, json, subprocess
import sync_feishu_notes_to_truth_vault as s
TICKET, POSTHOC = s._CM_ROUTE_TICKET, s._CM_ROUTE_POSTHOC

BASE = {
    "project_id": "TEST_CM", "platform": "xiaohongshu",
    "field_mapping": {"文案": "raw_content", "互动量": "interactions", "状态": "_status_raw"},
    "tier_extraction": {"source": "状态字段", "rules": [
        {"match_contains": ["伪爆贴"], "tier": "爆"},
        {"match_contains": ["爆贴"], "tier": "爆"},
        {"match_contains": ["无水花"], "tier": "趴"}]},
    "project_specific_fields_to_raw_extra": [
        "维护评论50条", "评论铺设情况", "爆帖控评置顶", "爆帖置顶评论", "评论状态"],
}
def f(n): return n.get("data_quality_flags") or {}
def rt(n): return f(n).get("comment_maintained_routes")

# ① tier 源含「控评」→ 起量后干预; synthetic 仍 false; tier 不变
n1, _, _ = s.transform_row(BASE, "r1", {"文案": "c", "状态": "爆贴 控评✅", "互动量": 500})
assert rt(n1) == [POSTHOC], rt(n1)
assert f(n1).get("synthetic") is False, f"控评被误判成假爆款, 真赢家会被删出飞轮: {f(n1)}"
assert n1["tier"] == "爆", f"这个标记不该动 tier: {n1.get('tier')!r}"

# ② 铺评工单列 → 铺评工单(必须与 ① 分开)。「维护评论」只在声明了的表里认 (见 ⑯), 这里两个名字都声明上
M2 = dict(BASE, project_specific_fields_to_raw_extra=[
    *BASE["project_specific_fields_to_raw_extra"], *(c for c in s._CM_TICKET_COLS if c not in BASE["project_specific_fields_to_raw_extra"])])
for col in s._CM_TICKET_COLS:
    n, _, _ = s.transform_row(M2, "r2", {"文案": "c", "状态": "爆贴", col: "评论1 评论2"})
    assert rt(n) == [TICKET], f"{col} 该走铺评工单而非起量后干预: {rt(n)}"
    n0, _, _ = s.transform_row(M2, "r2b", {"文案": "c", "状态": "爆贴", col: ""})
    assert "comment_maintained" not in f(n0), f"{col} 为空不该命中: {f(n0)}"

# ③ 爆帖控评/置顶列 → 起量后干预 (codex P2: HXZ_QD 3 行全漏, HXZ_FB 9 行漏 5)
for col in s._CM_POSTHOC_COLS:
    n, _, _ = s.transform_row(BASE, "r3", {"文案": "c", "状态": "爆贴", col: "x"})
    assert rt(n) == [POSTHOC], f"{col} 该走起量后干预: {rt(n)}"

# ④ 评论状态: 只认后验干预值, 常规值放行
for v in s._COMMENT_MAINTAINED_STATUS:
    n, _, _ = s.transform_row(BASE, "r4", {"文案": "c", "状态": "爆贴", "评论状态": v})
    assert rt(n) == [POSTHOC], f"{v}: {rt(n)}"
for v in ("没有显示", "显示评论", "正常发布", "待评论", "无需控评"):
    n, _, _ = s.transform_row(BASE, "r4b", {"文案": "c", "状态": "爆贴", "评论状态": v})
    assert "comment_maintained" not in f(n), f"{v} 是常规状态, 不该命中: {f(n)}"

# ⑤ 两条来路同时在场 → 都记, 且顺序【跨进程】确定。
#    set 的迭代序随 PYTHONHASHSEED 变, 单进程内测不出来 —— 第一版这条断言写成
#    `rt == sorted(rt)`, 反证(把 sorted 换成 list)时【没有变红】, 因为单次运行里
#    set 序恰好等于排序序。必须起子进程换种子才测得到。
n5, _, _ = s.transform_row(BASE, "r5", {"文案": "c", "状态": "爆贴 控评✅", "维护评论50条": "x"})
assert set(rt(n5)) == {TICKET, POSTHOC}, rt(n5)
probe = (
    "import sys;sys.path.insert(0,%r);import sync_feishu_notes_to_truth_vault as s,json;"
    "n,_,_=s.transform_row(%r,'p',{'文案':'c','状态':'爆贴 控评✅','维护评论50条':'x'});"
    "print(json.dumps(n['data_quality_flags']['comment_maintained_routes'],ensure_ascii=False))"
) % (os.getcwd(), BASE)
outs = set()
for seed in ("0", "1", "42", "12345"):
    env = {**os.environ, "PYTHONHASHSEED": seed}
    outs.add(subprocess.run([sys.executable, "-c", probe], capture_output=True,
                  text=True, env=env, check=True).stdout.strip())
assert len(outs) == 1, f"routes 顺序随 PYTHONHASHSEED 变, upsert 每晚会写出不同 JSON: {outs}"
assert json.loads(outs.pop()) == sorted([TICKET, POSTHOC]), "routes 必须排序后写"

# ⑥ 飞书多选回的是 list —— 库里「评论状态」实际存成 '["二次评论"]'
n6, _, _ = s.transform_row(BASE, "r6", {"文案": "c", "状态": "爆贴", "评论状态": ["二次评论"]})
assert rt(n6) == [POSTHOC], f"list 形态漏判(库里就是这个形态): {rt(n6)}"

# ⑦ 未声明列路径(D-055 _undeclared) —— 以前 BJS/SPX 的「评论状态」就走这条路 (现在两张表都声明了:
#    SPX 早先, BJS 批 4 ⑦①); 新接的表、运营新加的同类列照样会先落 _undeclared
M7 = dict(BASE); M7["project_specific_fields_to_raw_extra"] = []
n7, _, und7 = s.transform_row(M7, "r7", {"文案": "c", "状态": "爆贴", "爆帖置顶评论": "x"})
assert "爆帖置顶评论" in und7, f"前提不成立(该列应落入 undeclared): {und7}"
assert rt(n7) == [POSTHOC], f"_undeclared 路径漏判: {rt(n7)}"

# ⑧ 三路都不在场 → 缺键, 不是 false。
#    写 false = 用"这张表没有控评列"冒充"这条没被控评", 是假阴性。
n8, _, _ = s.transform_row(BASE, "r8", {"文案": "c", "状态": "无水花", "互动量": 2})
assert "comment_maintained" not in f(n8) and "comment_maintained_routes" not in f(n8), \
    f"缺信号时必须缺键, 不许写 false: {f(n8)}"
assert f(n8).get("synthetic") is False, f"synthetic 的显式 false 不受影响: {f(n8)}"

# ⑨ 两个 flag 同时在场时互不干扰
n9, _, _ = s.transform_row(BASE, "r9", {"文案": "c", "状态": "伪爆贴500 控评✅", "互动量": 500})
assert f(n9).get("synthetic") is True and f(n9).get("comment_maintained") is True, f(n9)
assert rt(n9) == [POSTHOC], rt(n9)
assert "伪爆贴" in f(n9).get("synthetic_reason", ""), f(n9)

# ⑩ typed 列 pinned_comment 非空 → 起量后干预 (D-062, owner 拍板并入 route ②)。
#    模板把「爆帖置顶评论」映成 typed 列, raw_extra 里查不到那一列 —— 上面按列名找的
#    循环会漏掉它(生产 127 行, 126 行是爆款)。运营确认这列记的是"第一屏有没有置顶显示",
#    置顶只有作者能做 → 属起量后动作。
#    ⚠️ 夹具要把这列【从 allowlist 里拿掉】: BASE 为了测 HXZ 那种未映射的表把它列在
#    raw_extra allowlist 里, 留着的话值会同时落进 raw_extra, 上面按列名找的循环就把它
#    兜住了 —— 反证时去掉 typed 分支 flag 照样 True, 断言变成空跑(第一版就是这样)。
MP10 = dict(BASE, field_mapping={**BASE["field_mapping"], "爆帖置顶评论": "pinned_comment"},
  project_specific_fields_to_raw_extra=[c for c in BASE.get("project_specific_fields_to_raw_extra", [])
                                        if c != "爆帖置顶评论"])
n10, _, _ = s.transform_row(MP10, "r10", {"文案": "c", "状态": "爆贴", "互动量": 300, "爆帖置顶评论": "第一条置顶"})
assert f(n10).get("comment_maintained") is True and rt(n10) == [POSTHOC], f(n10)
assert "pinned_comment" in f(n10).get("comment_maintained_reason", ""), f(n10)
n10b, _, _ = s.transform_row(MP10, "r10b", {"文案": "c", "状态": "爆贴", "互动量": 300, "爆帖置顶评论": ""})
assert "comment_maintained" not in f(n10b), f"置顶列为空不该算干预: {f(n10b)}"

# ⑪ 「维护情况」按【取值】分路 (A2, 2026-09-22 运营逐值语义)。
#    反证: 若判据退回"列非空即算", 下面 ⑪c 的「✅」会命中 —— 而它是待办不是已铺。
M11 = dict(BASE, project_specific_fields_to_raw_extra=[
    *BASE["project_specific_fields_to_raw_extra"], "维护情况"])
for v, want, n_seed in (("关注", TICKET, 20), ("重点关注⭐️", TICKET, 50),
              # owner 12-21: 新模板的两个默认标签, 按意思对上老标签 (关注（评论）= 重点关注⭐️ = 50)
              ("关注（评论）", TICKET, 50), ("重点关注（大爆）", TICKET, 150),
              ("控评&置顶✅", POSTHOC, 0), ("已评待置顶", POSTHOC, 0)):
    n, _, _ = s.transform_row(M11, "r11", {"文案": "c", "状态": "爆贴", "维护情况": [v]})
    assert rt(n) == [want], f"维护情况「{v}」该走 {want}: {rt(n)}"
    assert f(n).get("comment_maintained_seeded", 0) == n_seed, \
        f"维护情况「{v}」该记 {n_seed} 条已铺: {f(n)}"
# ⑪c 「✅」= 此帖【需要】做50条 = 待办, 一条都不算 —— 列非空即算会在这里红。
n11c, _, _ = s.transform_row(M11, "r11c", {"文案": "c", "状态": "爆贴", "维护情况": ["✅"]})
assert "comment_maintained" not in f(n11c), f"「✅」是待办, 不该命中任何来路: {f(n11c)}"
# ⑪d 同一行两条 route 都在场 —— BJS 6 行「控评&置顶✅」100% 同时带「关注+✅」
n11d, _, _ = s.transform_row(M11, "r11d",
    {"文案": "c", "状态": "爆贴", "维护情况": ["关注", "✅", "控评&置顶✅"]})
assert set(rt(n11d)) == {TICKET, POSTHOC}, f"同行两路都要记: {rt(n11d)}"
assert f(n11d).get("comment_maintained_seeded") == 20, f(n11d)
# ⑪e 多档共存取 max 不求和(20 和 50 描述的是同一批评论, 不是 70 条)
n11e, _, _ = s.transform_row(M11, "r11e",
    {"文案": "c", "状态": "爆贴", "维护情况": ["关注", "重点关注⭐️"]})
assert f(n11e).get("comment_maintained_seeded") == 50, f"该取 max 不求和: {f(n11e)}"
# ⑪f 「关注情况」不参与铺评判据 —— 运营没给过它的逐值语义, 不猜
M11f = dict(BASE, project_specific_fields_to_raw_extra=[
    *BASE["project_specific_fields_to_raw_extra"], "关注情况"])
n11f, _, _ = s.transform_row(M11f, "r11f", {"文案": "c", "状态": "爆贴", "关注情况": ["关注"]})
assert "comment_maintained" not in f(n11f), \
    f"「关注情况」里的「关注」运营没定义过语义, 不许当铺评: {f(n11f)}"

# ⑫ 投流三态 (A4)。false 只在【声明了「维护情况」】的表里给, 否则缺键。
for v in ("9/15🍟", "08/27🍟", "已投流，等回收数据"):
    n, _, _ = s.transform_row(M11, "r12", {"文案": "c", "状态": "爆贴", "维护情况": [v]})
    assert f(n).get("paid_promoted") is True, f"投流取值「{v}」漏判: {f(n)}"
# ⑫b 🍟 也可能记在「关注情况」里(ANSHEN 2 行 + SPX 1 行, 占三列合计的 15%)
n12b, _, _ = s.transform_row(M11f, "r12b", {"文案": "c", "状态": "爆贴", "关注情况": ["9/16🍟"]})
assert f(n12b).get("paid_promoted") is True, f"关注情况里的 🍟 漏判: {f(n12b)}"
# ⑫c TUGE把投流记在 tier 源里(「关注后续流量」9 行, 7 行已进书架)。
#     夹具用生产的形状: 「流量状态」是多选, 原值是 list —— 2026-10-29 生产 9 行的 _tier_source_raw
#     全是 "['关注后续流量', '爆贴' …]" 这种 str(list)。D-133 起按元素精确匹配。
n12c, _, _ = s.transform_row(BASE, "r12c", {"文案": "c", "状态": ["关注后续流量", "爆贴"]})
assert f(n12c).get("paid_promoted") is True, f"tier 源里的投流标记漏判: {f(n12c)}"
assert f(n12c).get("paid_promoted_reason") == "tier 源含「关注后续流量」(运营 2026-09-22: 投流会给的标记)", \
    f"reason 文本要和 A4 一字不差, 否则每晚多一条 audit: {f(n12c)}"
assert "paid_marker_unrecognized" not in f(n12c), f(n12c)
# ⑫g 整串「关注后续流量 爆贴」(一个元素) 认不出日期也认不出是哪个选项 → 不写 paid_promoted (不知道),
#     记 paid_marker_unrecognized; data_quality_flags 一定带上 (受保护列, 不带就留着库里旧的 true)。
#     反证: 退回 A4 的子串判据, 这里会是 True。
n12g, _, _ = s.transform_row(BASE, "r12g", {"文案": "c", "状态": "关注后续流量 爆贴"})
assert "paid_promoted" not in f(n12g), f"认不出的标记不许判投流: {f(n12g)}"
assert f(n12g).get("paid_marker_unrecognized") == ["tier 源取值「关注后续流量 爆贴」"], f(n12g)
# ⑫h 「准备投流」「不投流」含「投流」两个字但不是投流 → 不是 True; 有「维护情况」这一列也不判 false (不知道)
for v in ("准备投流", "不投流"):
    n12h, _, _ = s.transform_row(M11, "r12h", {"文案": "c", "状态": "爆贴", "维护情况": ["关注", v]})
    assert "paid_promoted" not in f(n12h), f"「{v}」不是投流, 也不能说没投: {f(n12h)}"
    assert f(n12h).get("paid_marker_unrecognized") == [f"「维护情况」取值「{v}」"], f(n12h)
# ⑫i 认得出的和认不出的同在一格 → True (认得出的那个算数), 认不出的照记
n12i, _, _ = s.transform_row(M11, "r12i", {"文案": "c", "状态": "爆贴", "维护情况": ["9/15🍟", "准备投流"]})
assert f(n12i).get("paid_promoted") is True and f(n12i).get("paid_promoted_reason") == "「维护情况」取值「9/15🍟」", f(n12i)
assert f(n12i).get("paid_marker_unrecognized") == ["「维护情况」取值「准备投流」"], f(n12i)
# ⑫d 有这一列但没投流取值 → false(运营 2026-09-22:「维护情况」留空=没做维护)
n12d, _, _ = s.transform_row(M11, "r12d", {"文案": "c", "状态": "爆贴", "维护情况": ["关注"]})
assert f(n12d).get("paid_promoted") is False, f"有列无投流值该判 false: {f(n12d)}"
# ⑫e 【没有】这一列 → 缺键, 不是 false。写 false = 拿"这张表没这列"冒充"没投流"。
n12e, _, _ = s.transform_row(BASE, "r12e", {"文案": "c", "状态": "爆贴"})
assert "paid_promoted" not in f(n12e), f"没有这一列时必须缺键: {f(n12e)}"
# ⑫f 只看 _common.PAID_COLS 这两列, 不许扫整个 raw_extra —— 生产里别的列也带 🍟:
#    RIO 有个账号昵称带 🍟, ANSHEN 有两条评论区快照带 🍟。
#    夹具用一个【已声明进 raw_extra 且不在 PAID_COLS 里】的列, 才够得着这个场景
#    (账号名走 _account_name 中间量, 判据跑完之后才倒进 raw_extra, 测不到)。
M12f = dict(BASE, project_specific_fields_to_raw_extra=[
    *BASE["project_specific_fields_to_raw_extra"], "评论区快照"])
n12f, _, _ = s.transform_row(M12f, "r12f",
    {"文案": "c", "状态": "爆贴", "评论区快照": "楼主是🍟的合成小号 求链接"})
assert "paid_promoted" not in f(n12f), \
    f"别的列里的 🍟 不是投流标记, 判据不许扫整个 raw_extra: {f(n12f)}"

# ⑬ 减法重判 (D-084 B1, owner 2026-09-23): 评论数 − 已铺 ≥ 50 → 「铺评未跨线」(放行), 否则仍 铺评工单。
#    夹具要把「评论数」映成 typed 列 comments_count, 否则减法没数可减。
SEEDED_OK = s._CM_ROUTE_SEEDED_OK
M13 = dict(M11, field_mapping={**BASE["field_mapping"], "评论数": "comments_count"})
def _cm(rid, row):
    n, _, _ = s.transform_row(M13, rid, {"文案": "c", "状态": "爆贴", **row})
    return n
n13a = _cm("r13a", {"维护情况": ["关注"], "评论数": 49})
assert rt(n13a) == [TICKET] and f(n13a)["comment_maintained_seeded"] == 20, f"49−20=29 < 50 该剔: {f(n13a)}"
n13b = _cm("r13b", {"维护情况": ["关注"], "评论数": 73})
assert rt(n13b) == [SEEDED_OK] and f(n13b)["comment_maintained_seeded"] == 20, f"73−20=53 ≥ 50 是真赢家: {f(n13b)}"
assert "53" in f(n13b)["comment_maintained_reason"], f(n13b)
assert n13b["tier"] == "爆", "减法只决定挡不挡, 不动 tier"
n13c = _cm("r13c", {"维护情况": ["关注"], "评论数": 70});  assert rt(n13c) == [SEEDED_OK], f"边界 70−20=50 含等号: {rt(n13c)}"
n13d = _cm("r13d", {"维护情况": ["关注"], "评论数": 69});  assert rt(n13d) == [TICKET], f"69−20=49 不够: {rt(n13d)}"
n13e = _cm("r13e", {"维护情况": ["关注"]});                 assert rt(n13e) == [TICKET], f"没评论数不减、照旧剔: {rt(n13e)}"
# 工单列: D-150 起减格子里的行数, 封顶 50 (逐条见 ⑮); 这里用 60 行的格子钉住封顶那一头
_CELL60 = "\n".join(f"示例评论{i}" for i in range(60))
n13f = _cm("r13f", {"维护评论50条": _CELL60, "评论数": 100}); assert rt(n13f) == [SEEDED_OK], f"工单列封顶 50 条: 100−50=50 过线: {rt(n13f)}"
n13g = _cm("r13g", {"维护评论50条": _CELL60, "评论数": 99});  assert rt(n13g) == [TICKET], f"99−50=49 不够: {rt(n13g)}"
n13h = _cm("r13h", {"维护情况": ["关注", "控评&置顶✅"], "评论数": 205})
assert set(rt(n13h)) == {SEEDED_OK, POSTHOC}, f"真赢家 + 起量后干预 两路都在: {rt(n13h)}"
# 下游只认「铺评工单」: 通道 1 的共用判据对 铺评未跨线 放行、对 铺评工单 仍挡 (书架 v1.14 / L2 v1.15 的 SQL 同样只 ? '铺评工单')
import sync_truth_vault_baokuan_to_sanshengliubu as ssll
assert ssll.metric_tier_untrustworthy_reason({"tier": "爆", "data_quality_flags": f(n13b)}) is None, "铺评未跨线 该进通道 1"
assert ssll.metric_tier_untrustworthy_reason({"tier": "爆", "data_quality_flags": f(n13a)}) == TICKET, "铺评工单 仍该挡"
# 反证: 把爆线抬到天上 → 73 那条退回 铺评工单 (规则真的在减法上)
_saved = s._COMMENT_TIER_BAO; s._COMMENT_TIER_BAO = 10**9
try:
    assert rt(_cm("r13x", {"维护情况": ["关注"], "评论数": 73})) == [TICKET], "反证失败: 减法规则没生效"
finally:
    s._COMMENT_TIER_BAO = _saved

# ⑭ 风控旗子的来源列整轮不见了 (外部评审 11-04 F01)。驱动真的 main(), 库和飞书打桩。
#    改名 维护情况 → 库里的 铺评工单 routes 沿用 + 红; 改名 笔记状态 → 库里的 synthetic:true 沿用 + 红;
#    列还在、只是这一格清空了 → 照常清掉(运营清标记的路不能被这道闸堵死), 也不读库。
#    反证: 把 main() 里的 carry_risk_flags 换成恒 {} → A / B 两条红(旗子被冲掉、不计错)。
#    rc 另受「要害字段整列空」(D-056, 合成行没填指标)影响, 所以按扣掉那一项之后的 errors 判红绿。
import io, logging
s14 = s
M14 = {
    "project_id": "T_CM14", "platform": "xiaohongshu",
    "field_mapping": {"文案": "raw_content", "标题": "title", "流量状态": "_status_raw",
                      "笔记状态": "_note_status_raw", "评论数": "comments_count"},
    "tier_extraction": {"source": "状态字段", "rules": [
        {"match_contains": ["大爆"], "tier": "大爆"}, {"match_contains": ["爆贴"], "tier": "爆"},
        {"match_contains": ["无水花"], "tier": "趴"}]},
    "project_specific_fields_to_raw_extra": ["维护情况"],
    "sync_config": {"feishu_app_token": "app", "feishu_table_id": "tbl"},
}
def _stored(row):     # 库里这篇的旗子 = 改名之前那一晚 transform_row 写进去的
    n, _, _ = s.transform_row(M14, "r1", {"文案": "c", "标题": "t", **row})
    return n["data_quality_flags"]

def _run14(rows, stored, read_ok=True, schema=None, argv_extra=()):
    """schema = 飞书表结构里的列名(None = 读表结构失败)。"""
    cap = {"read": 0, "schema": 0}
    saved = {k: getattr(s14, k) for k in (
        "begin_sync_run", "complete_sync_run", "FeishuClient", "get_supabase_client", "assert_db_schema_ready", "ensure_project_exists",
        "quarantine_record", "fetch_acknowledged_quarantine", "ensure_accounts_batch", "upsert_metrics_batch",
        "update_project_date_range", "fetch_all_pages", "upsert_notes_batch", "load_mapping",
        "_detect_missing_core_columns", "_current_tiers", "prepare_content_layer", "stored_flags_batch")}
    saved_argv = sys.argv
    class F:
        def __init__(self, *a, **k): pass
        def list_records(self, *a, **k):
            return iter([{"record_id": rid, "fields": {"文案": "正文正文", "标题": "t", **fl}} for rid, fl in rows])
        def list_field_names(self, *a, **k):
            cap["schema"] += 1
            if schema is None:
                raise RuntimeError("读表结构失败")
            return set(schema)
    class Query:
        def __getattr__(self, name):
            return lambda *a, **k: self
    def read(sb, pid, ids):
        cap["read"] += 1
        return {f"T_CM14_{k}": v for k, v in stored.items()} if read_ok else None
    def up(sb, notes, dry_run=False, **_):
        cap["notes"] = {n["note_id"]: n for n in notes}
        return {n["note_id"] for n in notes}
    try:
        s14.FeishuClient = F
        s14.get_supabase_client = lambda *a, **k: Query()
        s14.assert_db_schema_ready = lambda *a, **k: None
        s14.begin_sync_run = lambda *a, **k: None
        s14.complete_sync_run = lambda *a, **k: None
        s14.ensure_project_exists = lambda *a, **k: None
        s14.quarantine_record = lambda *a, **k: None
        s14.fetch_acknowledged_quarantine = lambda *a, **k: set()
        s14.ensure_accounts_batch = lambda *a, **k: []
        s14.upsert_metrics_batch = lambda *a, **k: (0, [])
        s14.update_project_date_range = lambda *a, **k: None
        s14.fetch_all_pages = lambda *a, **k: []
        s14.load_mapping = lambda _p: M14
        s14._detect_missing_core_columns = lambda *a, **k: []
        s14._current_tiers = lambda *a, **k: {}
        s14.prepare_content_layer = lambda *a, **k: False
        s14.stored_flags_batch = read
        s14.upsert_notes_batch = up
        os.environ.setdefault("FEISHU_APP_ID", "x"); os.environ.setdefault("FEISHU_APP_SECRET", "y")
        buf = io.StringIO(); h = logging.StreamHandler(buf)
        handlers, s14.logger.handlers = s14.logger.handlers, [h]     # 日志只进 buf, 不刷 CI
        sys.argv = ["x", "T_CM14", *argv_extra]
        try:
            rc = s14.main()
        finally:
            s14.logger.handlers = handlers
    finally:
        for k, v in saved.items():
            setattr(s14, k, v)
        sys.argv = saved_argv
    st = json.loads(buf.getvalue().split("Done: ")[1].split("\n")[0])
    cap["log"] = buf.getvalue()          # ⑰k 看告警里写了什么
    # 合成行没填曝光 / 互动等, 「要害字段整列空」那道闸每列各计一次错(D-056), 与本节无关, 扣掉再看
    return rc, st["errors"] - len(st["missing_capabilities"]), st, cap

# A) 维护情况 改名(新名落进 _undeclared): 库里 铺评工单 routes 沿用, 红, 点名这一列
st_a = _stored({"流量状态": "爆贴", "评论数": 55, "维护情况": ["关注"]})
assert st_a["comment_maintained_routes"] == [TICKET], f"前提: 改名前库里是 铺评工单: {st_a}"
SCHEMA14 = {"文案", "标题", "流量状态", "笔记状态", "评论数", "维护情况"}
rc, err, st, cap = _run14([("r1", {"流量状态": "爆贴", "评论数": 55, "维护情况（新）": ["关注"]}),
                           ("r2", {"流量状态": "无水花"})], {"r1": st_a},
                          schema=SCHEMA14 - {"维护情况"} | {"维护情况（新）"})
fa = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert fa.get("comment_maintained") is True and fa.get("comment_maintained_routes") == [TICKET] \
    and fa.get("comment_maintained_seeded") == 20, f"⑭A 维护情况改名后库里的 铺评工单 被冲掉了: {fa}"
assert fa.get("risk_flags_carried_from_db") == ["维护情况"], fa
assert rc == 1 and err == 1 and st["risk_source_columns_missing"] == ["维护情况"] and st["risk_flags_carried"] == 1, \
    f"⑭A 要红并点名列: rc={rc} {st}"
assert "comment_maintained" not in cap["notes"]["T_CM14_r2"]["data_quality_flags"], "⑭A 库里没旗子的篇照常"
import sync_truth_vault_baokuan_to_sanshengliubu as ssll14
assert ssll14.metric_tier_untrustworthy_reason({"tier": "爆", "data_quality_flags": fa}) == TICKET, "⑭A 下游仍挡"

# B) 笔记状态 改名: 库里 synthetic:true 沿用(不是被显式写 false), 红
st_b = _stored({"流量状态": "大爆", "笔记状态": "关注"})
assert st_b["synthetic"] is True, f"前提: 改名前库里是伪爆: {st_b}"
rc, err, st, cap = _run14([("r1", {"流量状态": "大爆", "笔记状态（新）": "关注"}),
                           ("r2", {"流量状态": "爆贴"})], {"r1": st_b},
                          schema=SCHEMA14 - {"笔记状态"} | {"笔记状态（新）"})
fb = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert fb.get("synthetic") is True and s._SYN_NOTE_STATUS_REASON in fb.get("synthetic_reason", ""), \
    f"⑭B 笔记状态改名后 synthetic 被写成 false: {fb}"
assert rc == 1 and err == 1 and st["risk_source_columns_missing"] == ["笔记状态"], f"⑭B 要红: rc={rc} {st}"
assert cap["notes"]["T_CM14_r2"]["data_quality_flags"].get("synthetic") is False, "⑭B 库里没伪爆的篇照常写 false"

# C) 两列都还在(别的行返回了), 只是这一篇的格子清空了 → 照常清掉、绿、不读库
rc, err, st, cap = _run14([("r1", {"流量状态": "大爆"}),
                           ("r2", {"流量状态": "爆贴", "笔记状态": "正常", "维护情况": ["✅"]})],
                          {"r1": {**st_a, **st_b}})
fc = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert "comment_maintained" not in fc and fc.get("synthetic") is False and fc.get("paid_promoted") is False, \
    f"⑭C 列还在时运营清空格子要清得掉: {fc}"
assert err == 0 and cap["read"] == 0 and cap["schema"] == 0 and st["risk_source_columns_missing"] == [], \
    f"⑭C 正常路径: 不红、不读库、不读表结构: rc={rc} read={cap['read']} schema={cap['schema']} {st}"

# D) 列不见了又读不到库 → 这一轮 data_quality_flags 整列不写(留库里旧 JSON), 红
rc, err, st, cap = _run14([("r1", {"流量状态": "大爆"})], {}, read_ok=False)
assert "data_quality_flags" not in cap["notes"]["T_CM14_r1"] and rc == 1 and err == 1, \
    f"⑭D 读不到库: 不写这一列 + 红: rc={rc} {cap['notes']}"

# E) 声明了但从来没值、库里也没有它判出来的旗子 → 不红(不会每晚误报)
rc, err, st, cap = _run14([("r1", {"流量状态": "爆贴"})], {"r1": {"synthetic": False, "paid_promoted": False}})
assert err == 0 and cap["read"] == 1, f"⑭E 没有证据就不红: rc={rc} {st}"

# G) 列还在表结构里, 只是这一轮整列格子都空了(飞书不返回空格子, 一行都没返回这一列): 运营清掉了最后一个标记
#    → 照常清掉、不红、不读库(复核 11-04: SPX 关注情况 整列只有 1 格有值, 清掉它不能每晚红、清不掉)
rc, err, st, cap = _run14([("r1", {"流量状态": "大爆"}), ("r2", {"流量状态": "爆贴"})],
                          {"r1": {**st_a, **st_b}}, schema=SCHEMA14)
fg = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert "comment_maintained" not in fg and fg.get("synthetic") is False and "risk_flags_carried_from_db" not in fg, \
    f"⑭G 整列格子清空(列还在)要清得掉: {fg}"
assert err == 0 and cap["schema"] == 1 and cap["read"] == 0 and st["risk_source_columns_missing"] == [], \
    f"⑭G 列还在: 不红、不读库: rc={rc} {st} {cap['schema']} {cap['read']}"
# G2) 表结构读不到 → 按不见了处理(核之前的行为): 沿用 + 红
rc, err, st, cap = _run14([("r1", {"流量状态": "大爆"}), ("r2", {"流量状态": "爆贴"})],
                          {"r1": {**st_a, **st_b}}, schema=None)
assert cap["notes"]["T_CM14_r1"]["data_quality_flags"].get("synthetic") is True and err == 2, \
    f"⑭G2 表结构读不到: 沿用 + 红: {err} {st}"

# H) --limit 跑(不完整)又读不到库: 整列不写照旧, 但不红(同沿用那一支: 不完整的一轮少返回一列不算证据)
rc, err, st, cap = _run14([("r1", {"流量状态": "大爆"}), ("r2", {"流量状态": "爆贴"})], {}, read_ok=False,
                          argv_extra=("--limit", "1"))
assert "data_quality_flags" not in cap["notes"]["T_CM14_r1"] and err == 0, \
    f"⑭H --limit + 读不到库: 不写这一列、不红: {err} {st} {cap['notes']}"

# J) 沿用是「合」不是「换」(codex #269): 维护情况 不见了(库里只判出 起量后干预), 维护评论50条 这一轮新填了 20 行
#    → 这一轮判出的 铺评工单 + 已铺 20 (D-150: 按行数, 55−20=35 不够线) 要留着, 库里的 起量后干预 也要留着; 下游照挡。
#    反证: carry_risk_flags 退回整族替换 → 铺评工单 和 seeded 被换掉, metric_tier_untrustworthy_reason 回 None。
st_j = _stored({"流量状态": "爆贴", "评论数": 55, "维护情况": ["控评&置顶✅"]})
assert st_j["comment_maintained_routes"] == [POSTHOC], f"前提: 库里只有 起量后干预: {st_j}"
_saved_extra = list(M14["project_specific_fields_to_raw_extra"])
M14["project_specific_fields_to_raw_extra"] = _saved_extra + ["维护评论50条"]
try:
    rc, err, st, cap = _run14([("r1", {"流量状态": "爆贴", "评论数": 55,
                                       "维护评论50条": "\n".join(f"示例评论{i}" for i in range(20))})], {"r1": st_j},
                              schema=SCHEMA14 - {"维护情况"} | {"维护评论50条"})
finally:
    M14["project_specific_fields_to_raw_extra"] = _saved_extra
fj = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert set(fj.get("comment_maintained_routes") or []) == {TICKET, POSTHOC} and fj.get("comment_maintained_seeded") == 20, \
    f"⑭J 这一轮新判出的 铺评工单 / 已铺 20 (按行数) 没留住 (被库里旧的整族换掉, 或没按行数减): {fj}"
assert "维护评论50条" in fj.get("comment_maintained_reason", "") and "控评&置顶✅" in fj.get("comment_maintained_reason", ""), fj
assert fj.get("risk_flags_carried_from_db") == ["维护情况"] and rc == 1 and err == 1, f"⑭J 照旧红: rc={rc} {st}"
assert ssll14.metric_tier_untrustworthy_reason({"tier": "爆", "data_quality_flags": fj}) == TICKET, "⑭J 下游要挡"
# J2) 纯函数: 布尔任一为 true; 库里有、这一轮没有的键补上; 这一轮有的键不被库里的覆盖
_m = s._merge_risk_family({"synthetic": False, "paid_promoted": False}, {"synthetic": True, "synthetic_reason": "x"},
                          "synthetic")
assert _m == {"synthetic": True, "synthetic_reason": "x"}, _m
_m = s._merge_risk_family({"paid_promoted": True, "paid_promoted_reason": "new"},
                          {"paid_promoted": True, "paid_promoted_reason": "old; new"}, "paid_promoted")
assert _m == {"paid_promoted": True, "paid_promoted_reason": "new; old"}, _m

# I) 沿用标记是每一轮现判的键: 以库里旗子为底补正文时剥掉, 不会在列修好之后还挂着
_n14 = {"note_id": "T_CM14_r9", "raw_extra": {}}
s.mark_recovered_body(_n14, {"route": "kept", "filled": ["raw_content"]},
                      stored_flags={**st_b, "risk_flags_carried_from_db": ["笔记状态"]})
assert "risk_flags_carried_from_db" not in _n14["data_quality_flags"] and _n14["data_quality_flags"]["synthetic"] is True, \
    f"⑭I 补正文以库里旗子为底时, 旧的沿用标记要剥掉: {_n14['data_quality_flags']}"

# F) 读库分批(in_ 走 URL, 每批 ≤ 100), 读不到回 None
class _Q14:
    def __init__(self): self.batches = []
    def __getattr__(self, name):
        def step(*a, **k):
            if name == "in_": self.batches.append(list(a[1]))
            return self
        return step
_q14 = _Q14(); _saved_fap = s.fetch_all_pages
s.fetch_all_pages = lambda q, order_by=None: [{"note_id": i, "data_quality_flags": {"synthetic": True}} for i in q.batches[-1]]
try:
    got = s.stored_flags_batch(_q14, "T", [f"n{i}" for i in range(230)])
    assert len(got) == 230 and [len(b) for b in _q14.batches] == [100, 100, 30], _q14.batches
    s.fetch_all_pages = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("库挂了"))
    assert s.stored_flags_batch(_Q14(), "T", ["n1"]) is None, "⑭F 读不到 → None"
finally:
    s.fetch_all_pages = _saved_fap

print("  ⑭ 风控来源列整轮不见: 维护情况改名留 routes + 红 · 笔记状态改名留 synthetic + 红 · 格子清空照常清 · "
      "整列清空但表结构还在照常清 · 读不到不写 · 无证据不红 · 不完整的一轮不红 ✓")

# ⑮ 工单列减的是格子里的行数 (D-150, owner 2026-11-10「贴几条就是发了几条」): 已铺 = 行数, 封顶 50; 数不出行数
#    (不是文本 / 有一行是好几条用空格接成的一长串 / 一条都不剩) 照旧按 50。「维护情况」那几档不变。夹具里的评论都是编的。
#    ⚠️ 先走 transform_row 断行为, 纯函数放后面: 拿 D-150 之前的引擎跑, 第一条 (⑮a) 就红在断言上, 不是红在缺函数上。
#    反证: 退回一律 50 → ⑮a 红 (80−50=30 不够线, 照旧剔); 拿掉封顶 → ⑮c 红; 不切同一行的编号 → ⑮d 红;
#    拿掉「一长串」那条 → ⑮e 红 (12 段算 1 条, 80−1 过线放出去); 空行 / 编号行 / 【…】行也算 → ⑮f 红。
def _lines(k, fmt="示例评论{}"):
    return "\n".join(fmt.format(i) for i in range(1, k + 1))
def _cm15(cell, cc, rid="r15"):
    n = _cm(rid, {"维护评论50条": cell, "评论数": cc})
    return rt(n), f(n).get("comment_maintained_seeded"), f(n).get("comment_maintained_reason", "")
# a) 20 行 + 评论数 80 → 80−20=60 过线 → 铺评未跨线, 记已铺 20; reason 写数到几行
r15, sd15, why15 = _cm15(_lines(20), 80)
assert r15 == [SEEDED_OK] and sd15 == 20, f"⑮a 20 行该减 20, 80−20=60 ≥ 50 放行: {r15} {sd15} {why15}"
assert "数到 20 行" in why15 and "80 − 已铺 20 = 60" in why15, f"⑮a reason 要写数到几行、减完多少: {why15}"
assert ssll.metric_tier_untrustworthy_reason({"tier": "爆", "data_quality_flags": {"comment_maintained_routes": r15}}) is None
# b) 20 行 + 评论数 60 → 60−20=40 不够 → 铺评工单; 边界 70 含等号
r15, sd15, _w = _cm15(_lines(20), 60)
assert r15 == [TICKET] and sd15 == 20, f"⑮b 60−20=40 < 50 照剔: {r15} {sd15}"
assert ssll.metric_tier_untrustworthy_reason({"tier": "爆", "data_quality_flags": {"comment_maintained_routes": r15}}) == TICKET
assert _cm15(_lines(20), 70)[0] == [SEEDED_OK] and _cm15(_lines(20), 69)[0] == [TICKET], "⑮b 边界 70−20=50 放 / 69 剔"
# c) 50 行以上封顶 50
for k15 in (50, 51, 87):
    r15, sd15, why15 = _cm15(_lines(k15), 99)
    assert r15 == [TICKET] and sd15 == 50, f"⑮c {k15} 行封顶 50, 99−50=49 不够: {r15} {sd15}"
    assert ("封顶 50 条" in why15) == (k15 > 50) and f"数到 {k15} 行" in why15, why15
assert _cm15(_lines(87), 100)[0] == [SEEDED_OK], "⑮c 封顶之后 100−50=50 过线"
# d) 一行写了好几条带编号的要切开数: 「1. … 2. …」(编号前有空白, D-085 那套) 和「1、…。2、…」(紧贴前文)
sp15 = " ".join(f"{i}. 示例评论{i}" for i in range(1, 21))
gl15 = "".join(f"{i}、示例评论{i}。" for i in range(1, 21))
for cell15, want15 in ((sp15, 20), (gl15, 20), (sp15 + "\n" + _lines(5, "示例补充{}"), 25)):
    r15, sd15, _w = _cm15(cell15, 60)
    assert sd15 == want15 and r15 == [TICKET], f"⑮d 编号写在同一行要切开数: {cell15[:24]}… → {sd15} {r15}"
assert _cm15(gl15, 70)[0] == [SEEDED_OK], "⑮d 切开数成 20 条, 70−20=50 放"
assert s.count_ticket_lines("1. 示例评论花了2.5万\n2. 示例评论约在11.10\n3. 示例评论3.0版本")[0] == 3, "小数、日期、版本号不是编号, 不切"
# 两种写法混在同一行 (Codex TV#276): 先紧贴后空白、先空白后紧贴, 都要一遍数全; 少数一条就会把 52 条的帖放出去
mx15 = "1、示例评论一。2、示例评论二。 3、示例评论三"
assert s.count_ticket_lines(mx15)[0] == 3 and s.count_ticket_lines("1. 示例评论一 2. 示例评论二。3、示例评论三")[0] == 3, "⑮d 混写也切开"
assert _cm15(mx15, 52)[:2] == ([TICKET], 3), "⑮d 混写数成 3 条: 52−3=49 不够线, 照剔"
assert s.count_ticket_lines("12、示例评论十二 13、示例评论十三")[0] == 2 and s.count_ticket_lines("1、示例评论涨了123、456个")[0] == 1, \
    "⑮d 数字中间的「2、」「23、」不是编号"
# 行首是编号的一行, 后面每个编号都切 (不要求连号): 跳号、重新从 1 数、某一条正文以数字开头、行首有【…】标签、
# 括号编号都数得全。以前要求 n+1 连号, 断一次后面就粘成一条 (20 条数成 1–2 条, 还会绕过「一长串按 50」那条)。
# 反证: 退回连号 → 跳号 / 重数 / 「2、666」这几条红; 不跳过行首标签 → 【素人评论】那条红。
for txt15, want15 in (
        ("1. 示例评论一 2. 示例评论二 4. 示例评论四 5. 示例评论五 6. 示例评论六", 5),        # 跳号
        ("1. 示例评论一 2. 示例评论二 3. 示例评论三 1. 示例评论四 2. 示例评论五", 5),        # 两批接在一行, 重新从 1 数
        ("1、示例评论一。2、666。3、示例评论三。4、示例评论四", 4),                          # 正文是数字
        ("1、示例评论一。2、3天就到了。3、示例评论三", 3),                                   # 正文以数字开头
        ("【示例角色】1、示例评论一。2、示例评论二。3、示例评论三", 3),                      # 行首标签
        ("(1)示例评论一 (2)示例评论二 （3）示例评论三 4)示例评论四", 4),                     # 括号编号
):
    assert s.count_ticket_lines(txt15)[0] == want15, f"⑮d {txt15[:20]}… → {s.count_ticket_lines(txt15)} ≠ {want15}"
gap15 = "。".join(f"{i}、示例评论{i}" for i in range(1, 21) if i != 3)       # 20 条紧贴着写、跳了 3
assert _cm15(gap15, 68)[:2] == ([TICKET], 19), "⑮d 跳号之后照样往下数: 19 条, 68−19=49 照剔"
# 代价: 正文里的「3、4 家」「12、13 家」也切 —— 只会多算 (更挡)
assert s.count_ticket_lines("1、示例评论面了3、4家")[0] == 2 and s.count_ticket_lines("1、示例评论面了12、13家")[0] == 2
# 切开之后哪一段还是 ≥ 10 段空白接成的一长串, 照旧数不出、按 50
assert s.count_ticket_lines("1. " + " ".join(f"示例{i}" for i in range(12)) + " 2. 示例评论二")[0] is None
assert s.count_ticket_lines("1.\n2)\n(3)\n示例评论")[0] == 1, "只有编号的行 (含「2)」) 不算"
# e) 数不出 → 照旧按 50: 不是文本 / 一行是 ≥ 10 段空白接成的一长串 (哪怕前面有正常的行) / 只有【…】标签 / 只有空白
blob15 = " ".join(f"示例评论{i}" for i in range(1, 13))          # 12 条用空格接成一行
for cell15 in (["示例评论1", "示例评论2"], blob15, _lines(19) + "\n" + blob15, "【示例配图说明】", "   \n  "):
    r15, sd15, why15 = _cm15(cell15, 80)
    assert r15 == [TICKET] and sd15 == 50, f"⑮e 数不出该按 50 (80−50=30 照剔): {cell15!r:.40} → {r15} {sd15} {why15}"
    assert "数不出条数, 按 50 条算" in why15, why15
assert s.count_ticket_lines("示例 评论 夹了 几个 空格 one two three four")[0] == 1, "9 段以内照常算 1 条"
# f) 空行、只有编号的行、只有【…】的行不算; 「666」这种光数字是一条评论, 算
cell15 = "\n\n" + "\n\n  \n".join(f"示例评论{i}" for i in range(1, 21)) + "\n\n"
assert _cm15(cell15, 70)[1] == 20, "⑮f 空行不算"
cell15 = "\n".join(f"{i}.\n示例评论{i}" for i in range(1, 21)) + "\n【示例配图】\n(21)\n666"
assert s.count_ticket_lines(cell15)[0] == 21, f"⑮f 编号行 / 标签行不算, 666 算: {s.count_ticket_lines(cell15)}"
# g) 列没声明 (落进 _undeclared) 同样按行数
M15 = dict(M13, project_specific_fields_to_raw_extra=[
    c for c in M13["project_specific_fields_to_raw_extra"] if c != "维护评论50条"])
n15g, _, und15 = s.transform_row(M15, "r15g", {"文案": "c", "状态": "爆贴", "维护评论50条": _lines(20), "评论数": 80})
assert "维护评论50条" in und15 and rt(n15g) == [SEEDED_OK] and f(n15g)["comment_maintained_seeded"] == 20, f(n15g)
# h) 和「维护情况」的档同在 → 取大 (同一批评论, 不求和)
n15h = _cm("r15h", {"维护评论50条": _lines(20), "维护情况": ["重点关注⭐️"], "评论数": 80})
assert rt(n15h) == [TICKET] and f(n15h)["comment_maintained_seeded"] == 50, f(n15h)
n15h = _cm("r15h2", {"维护评论50条": _lines(30), "维护情况": ["关注"], "评论数": 79})
assert rt(n15h) == [TICKET] and f(n15h)["comment_maintained_seeded"] == 30, f(n15h)
# i) 来源列不见了那一轮 (F01) 沿用库里旗子: seeded 现在能 < 50, 合并仍只往更挡的方向 ——
#    库里 D-150 之前的 铺评工单 / 50, 这一轮按行数判成 铺评未跨线 / 20 → routes 两个都在 (照挡), seeded 记 50
_m = s._merge_risk_family(
    {"comment_maintained": True, "comment_maintained_routes": [SEEDED_OK], "comment_maintained_seeded": 20},
    {"comment_maintained": True, "comment_maintained_routes": [TICKET], "comment_maintained_seeded": 50},
    "comment_maintained")
assert _m["comment_maintained_routes"] == sorted([SEEDED_OK, TICKET]) and _m["comment_maintained_seeded"] == 50, _m
assert ssll.metric_tier_untrustworthy_reason({"tier": "爆", "data_quality_flags": _m}) == TICKET, "⑮i 合并后照挡"
_m = s._merge_risk_family({"comment_maintained": True, "comment_maintained_seeded": 30},
                          {"comment_maintained": True, "comment_maintained_seeded": 20}, "comment_maintained")
assert _m["comment_maintained_seeded"] == 30, f"⑮i 这一轮多也记大的: {_m}"
print("  ⑮ 工单列按行数减 (D-150): 20 行 80 放 / 60 剔 · 封顶 50 · 同一行的编号切开 · 数不出按 50 · "
      "空行 / 编号行 / 标签行不算 · 和维护情况取大 · 沿用时只往更挡合 ✓")

# ⑯ 铺评工单列改名 (TUGE 11-25: 维护评论50条 → 维护评论, 那一晚被 ⑭ 这道闸挡红, 168 篇旗子沿用、没丢)。
#    新名字照旧名一样认 (同样按行数、封顶 50), 但「维护评论」太泛, 只在 mapping 声明了的表里认 (SPX 11-24 起也有一列
#    未声明的「维护评论」, 先不认; 那张表有一道绊线, 见 ⑯p)。闸照旧逐列核「还在不在」(不按组: 另一个名字还在不等于数据
#    还在); 改名那一晚在沿用那一步按篇放过 —— 这一篇这一轮已经按这张表认的另一个名字读到了格子 → 照这一轮现判的, 不沿用、
#    不红; 库里旗子点名不见了那一列、这一轮又没按认得的名字读到格子的篇 → 沿用 + 红照旧。
#    闸只看 mapping 声明了、代码也认的列: 只改 mapping (两个名字都换掉) 或只从 _CM_TICKET_COLS 摘名字, 跑的时候闸是哑的,
#    拦这两种改法的是 ⑯ 开头钉 mapping 和名字的那两条断言 (CI)。
#    反证 (每条实跑过, 结果记在 PR 说明里):
#      Ⅰ 拿掉 _CM_TICKET_COLS 里的「维护评论」          → ⑯ 开头TUGE mapping 那条红 (新名字认不出)
#      Ⅱ _CM_TICKET_SEEDED 不给「维护评论」封顶 50      → ⑯b 红 (已铺记不上, 不减)
#      Ⅲ cm_ticket_cols 不看声明、全局认                → ⑯ 开头 SPX 那条红 (SPX 那 4 篇会被判成铺评工单)
#      Ⅳ 这一轮返回过没有那一步按组核 (组里另一个名字返回过就算在) → ⑯e 红 (不读表结构和库); 放过 ⑯e 也在 ⑯l 红
#                                                        (数据列改成认不出的名字, 另一个名字只有别的篇有格子, 旗子被清)
#      Ⅴ 表结构那一步按组核                             → ⑯e 红; 放过 ⑯e 也在 ⑯k 红 (另一个名字的列是空的, 旗子被清)
#      Ⅵ risk_source_columns 只认自己的名字             → ⑯h 红 (只声明新名时, 库里旧名写的旗子认不出、被清)
#      Ⅶ 沿用那一步不按篇放过 (拿掉 ticket_read_here)   → ⑯e 红 (改名那一晚照样红、沿用库里的)
#      Ⅷ 按篇放过时不看那个名字这一轮返回过没有         → ⑯m 红 (reason 是库里旧的, 不是这一轮读到的)
#      Ⅸ transform_row 不看声明、整组都判               → ⑯d 红
#      Ⅹ TUGE的 mapping 摘掉「维护评论」                → ⑯ 开头TUGE mapping 那条红
#      Ⅺ 按篇放过时不分列 (别的来源列也跟着放)          → ⑭J 红 (维护情况 改名、工单列这一轮读到了; ⑯n 是同一情形换成新名字)
#      Ⅻ 绊线不看评论数扣掉行数过没过线                 → ⑯p 红 (SPX 那篇大爆会被报)
#      ⅩⅢ 绊线拿掉                                      → ⑯p 红
#      ⅩⅣ 绊线不管已经被挡住的                          → ⑯i 红 (沿用回来的 铺评工单 已经挡住了, 还报)
#      ⅩⅤ BJS 的 mapping 摘掉「维护评论」(11-26 补)      → ⑯ 开头 BJS 那条红 (那篇 67−20 的爆不挡了; 放过开头也在 ⑯q 红)
#      ⅩⅥ 绊线不看声明 (names 不按 mapping 筛, 11-26 补) → ⑯q 红 (旗子摘掉的那条: 声明了的 BJS 也被点名)
OLD16, NEW16 = "维护评论50条", "维护评论"
import _common
_tuge16, _spx16 = _common.load_mapping("TUGE_phase1"), _common.load_mapping("SPX_phase1")
assert s.cm_ticket_cols(_tuge16) == (OLD16, NEW16), f"⑯ TUGE的 mapping 两个名字都要声明: {s.cm_ticket_cols(_tuge16)}"
assert {OLD16, NEW16} <= set(s.risk_source_columns(_tuge16)), f"⑯ TUGE两个名字都在闸的视野里: {s.risk_source_columns(_tuge16)}"
assert s.cm_ticket_cols(_spx16) == (OLD16,) and not (set(s._CM_TICKET_COLS) & set(s.risk_source_columns(_spx16))), \
    "⑯ SPX 的「维护评论」还没定认不认 (只有 4 篇): 要认就在 SPX 的 mapping 里声明这一列, 并改这条断言"
# 11-26 补: BJS_phase2 当晚绊线红了 (运营新开「维护评论」, 一篇 11-19 发布的爆评论 67、这一格 20 行, 67−20=47 不过线)。
#   看过值 (6 篇、每格 13-20 行、一行约 30-46 字, 和TUGE同形) 之后在 BJS 的 mapping 里声明了 → 钉住, 别哪次改 mapping 摘掉
#   (摘了闸和 route ① 都不认它, 那篇爆回书架 / 通道 1 / L2 正例; 绊线只在 评论数 − 行数 < 50 时才兜得住)。用例见 ⑯q。
_bjs16 = _common.load_mapping("BJS_phase2")
assert s.cm_ticket_cols(_bjs16) == (OLD16, NEW16), f"⑯ BJS 的 mapping 要声明「维护评论」(11-26 看过值): {s.cm_ticket_cols(_bjs16)}"
assert NEW16 in s.risk_source_columns(_bjs16), f"⑯ BJS 的「维护评论」要在闸的视野里: {s.risk_source_columns(_bjs16)}"
M16 = dict(M13, project_specific_fields_to_raw_extra=[*M13["project_specific_fields_to_raw_extra"], OLD16, NEW16])
def _cm16(m, rid, row):
    n, _, und = s.transform_row(m, rid, {"文案": "c", "状态": "爆贴", **row})
    return n, und
# a) 旧名 → 铺评工单, reason 点旧名
n16, _u = _cm16(M16, "r16a", {OLD16: _lines(20), "评论数": 60})
assert rt(n16) == [TICKET] and f(n16)["comment_maintained_seeded"] == 20 and f"「{OLD16}」" in f(n16)["comment_maintained_reason"], f(n16)
# b) 新名 (声明了) → 一样的铺评工单 / 已铺 20, reason 点新名; 过线的照样放 (80−20=60)
n16b, _u = _cm16(M16, "r16b", {NEW16: _lines(20), "评论数": 60})
assert rt(n16b) == [TICKET] and f(n16b)["comment_maintained_seeded"] == 20, f"⑯b 新名字要和旧名字一样认: {f(n16b)}"
assert f"「{NEW16}」" in f(n16b)["comment_maintained_reason"] and f"「{OLD16}」" not in f(n16b)["comment_maintained_reason"], f(n16b)
assert {k: v for k, v in f(n16b).items() if k != "comment_maintained_reason"} == \
       {k: v for k, v in f(n16).items() if k != "comment_maintained_reason"}, "⑯b 同一格换个列名, 除了 reason 点的列名别的都一样"
assert rt(_cm16(M16, "r16b2", {NEW16: _lines(87), "评论数": 99})[0]) == [TICKET] and \
       rt(_cm16(M16, "r16b3", {NEW16: _lines(87), "评论数": 100})[0]) == [SEEDED_OK], "⑯b 新名字同样封顶 50"
assert rt(_cm16(M16, "r16b4", {NEW16: _lines(20), "评论数": 80})[0]) == [SEEDED_OK], "⑯b 80−20=60 过线照样放"
# c) 两个名字同在一行 → 两条 reason, 已铺取大 (同一批评论, 不求和): 30 和 20 → 30, 79−30=49 照剔
n16c, _u = _cm16(M16, "r16c", {OLD16: _lines(30), NEW16: _lines(20), "评论数": 79})
assert rt(n16c) == [TICKET] and f(n16c)["comment_maintained_seeded"] == 30, f"⑯c 两列同在取大: {f(n16c)}"
assert f"「{OLD16}」" in f(n16c)["comment_maintained_reason"] and f"「{NEW16}」" in f(n16c)["comment_maintained_reason"], f(n16c)
# d) 没声明「维护评论」的表 (SPX 今天的样子: 用它真的 raw_extra 声明) → 新名字落进 _undeclared, 不判铺评; 旧名照旧全局认
M16d = dict(M13, project_specific_fields_to_raw_extra=list(_spx16["project_specific_fields_to_raw_extra"]))
n16d, und16d = _cm16(M16d, "r16d", {NEW16: _lines(20), "评论数": 16})
assert NEW16 in und16d and "comment_maintained" not in f(n16d), f"⑯d 没声明「维护评论」的表不认这一列: {und16d} {f(n16d)}"
n16d2, und16d2 = _cm16(M16d, "r16d2", {OLD16: _lines(20), "评论数": 16})
assert OLD16 in und16d2 and rt(n16d2) == [TICKET], f"⑯d 旧名没声明也照旧认 (⑮g): {f(n16d2)}"

# 闸: 驱动真的 main() (同 ⑭)。M14 的 raw_extra 声明按用例换。
def _with16(extra, fn):
    saved = list(M14["project_specific_fields_to_raw_extra"])
    M14["project_specific_fields_to_raw_extra"] = list(extra)
    try:
        return fn()
    finally:
        M14["project_specific_fields_to_raw_extra"] = saved
BOTH16 = ["维护情况", OLD16, NEW16]
st16_old = _with16(BOTH16, lambda: _stored({"流量状态": "爆贴", "评论数": 55, OLD16: _lines(20)}))
st16_new = _with16(BOTH16, lambda: _stored({"流量状态": "爆贴", "评论数": 55, NEW16: _lines(20)}))
assert st16_old["comment_maintained_routes"] == [TICKET] and st16_old["comment_maintained_seeded"] == 20, st16_old
_r2_16 = ("r2", {"流量状态": "无水花", "维护情况": ["✅"]})       # 让「维护情况」这一轮有返回, 只看工单列这一组
# e) 改名那一晚 (旧 → 新, 两个名字都声明了): 新名字有值、表结构里也只有新名字 → 旧名逐列核是不见了 (读一次表结构、一次库),
#    但这一篇这一轮已经按新名字读到了格子 → 不沿用、不红, 按新名字重算, 旗子还是那些
rc, err, st, cap = _with16(BOTH16, lambda: _run14([("r1", {"流量状态": "爆贴", "评论数": 55, NEW16: _lines(20)}), _r2_16],
                                                   {"r1": st16_old}, schema=SCHEMA14 | {NEW16}))
fe16 = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert err == 0 and cap["schema"] == 1 and cap["read"] == 1 and st["risk_source_columns_missing"] == [] \
    and st["risk_flags_carried"] == 0 and "risk_flags_carried_from_db" not in fe16, \
    f"⑯e 两个名字之间改名不该红 (按新名字重算): err={err} read={cap['read']} {st} {fe16}"
assert fe16.get("comment_maintained") is True and fe16.get("comment_maintained_routes") == [TICKET] \
    and fe16.get("comment_maintained_seeded") == 20 and f"「{NEW16}」" in fe16.get("comment_maintained_reason", ""), \
    f"⑯e 旗子要保住 (按新名字重算出同一批): {fe16}"
assert ssll14.metric_tier_untrustworthy_reason({"tier": "爆", "data_quality_flags": fe16}) == TICKET, "⑯e 下游照挡"
# e2) 同一晚表结构读不到 (飞书接口抖了): 新名字这一轮返回过行, 已经证明这一组还在, 不靠表结构 → 照样不红、照常重算
rc, err, st, cap = _with16(BOTH16, lambda: _run14([("r1", {"流量状态": "爆贴", "评论数": 55, NEW16: _lines(20)}), _r2_16],
                                                   {"r1": st16_old}, schema=None))
fe16b = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert err == 0 and "risk_flags_carried_from_db" not in fe16b and fe16b.get("comment_maintained_seeded") == 20, \
    f"⑯e2 新名字返回过行就算还在, 表结构读不到也不红: err={err} {st} {fe16b}"
# f) 改回去 (新 → 旧) 一样
rc, err, st, cap = _with16(BOTH16, lambda: _run14([("r1", {"流量状态": "爆贴", "评论数": 55, OLD16: _lines(20)}), _r2_16],
                                                   {"r1": st16_new}, schema=SCHEMA14 | {OLD16}))
ff16 = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert err == 0 and ff16.get("comment_maintained_routes") == [TICKET] and ff16.get("comment_maintained_seeded") == 20 \
    and "risk_flags_carried_from_db" not in ff16, f"⑯f 改回旧名也不红、照常重算: err={err} {ff16}"
# g) 声明了两个名字, 表里两个都没了 → 沿用 + 红, 点名库里 reason 写的那一列 (旧名写的点旧名, 新名写的点新名)
for st16, want16 in ((st16_old, OLD16), (st16_new, NEW16)):
    rc, err, st, cap = _with16(BOTH16, lambda: _run14([("r1", {"流量状态": "爆贴", "评论数": 55}), _r2_16],
                                                       {"r1": st16}, schema=SCHEMA14))
    fg16 = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
    assert fg16.get("comment_maintained_routes") == [TICKET] and fg16.get("comment_maintained_seeded") == 20 \
        and fg16.get("risk_flags_carried_from_db") == [want16], f"⑯g 两个名字都没了要沿用: {fg16}"
    assert rc == 1 and err == 1 and st["risk_source_columns_missing"] == [want16], f"⑯g 要红并点名 {want16}: rc={rc} {st}"
# h) 只声明了新名字, 库里的旗子是旧名字写的, 两个都没了 → 照样认得出、沿用 + 红
rc, err, st, cap = _with16(["维护情况", NEW16], lambda: _run14([("r1", {"流量状态": "爆贴", "评论数": 55}), _r2_16],
                                                                 {"r1": st16_old}, schema=SCHEMA14))
fh16 = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert fh16.get("comment_maintained_routes") == [TICKET] and fh16.get("risk_flags_carried_from_db") == [NEW16] and err == 1, \
    f"⑯h 只声明新名时, 库里旧名写的旗子也要沿用: err={err} {fh16}"
# i) 只声明了旧名字 (代码认新名、mapping 没跟上), 表里换成了新名字 → 新名字在这张表不认, 不能算「还在」: 沿用 + 红
rc, err, st, cap = _with16(["维护情况", OLD16], lambda: _run14([("r1", {"流量状态": "爆贴", "评论数": 55, NEW16: _lines(20)}), _r2_16],
                                                                 {"r1": st16_old}, schema=SCHEMA14 | {NEW16}))
fi16 = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert fi16.get("comment_maintained_routes") == [TICKET] and fi16.get("risk_flags_carried_from_db") == [OLD16] \
    and rc == 1 and err == 1, f"⑯i 只声明旧名、表里是新名: 要红、旗子沿用, 不许静默清掉: rc={rc} err={err} {fi16}"
# j) 不声明任何工单列的表 (SPX) → 闸不看这一组; 新名字的格子在 _undeclared 里, 不判铺评, 趴的不红 (爆 / 大爆 见 ⑯p 绊线)
rc, err, st, cap = _with16(["维护情况"], lambda: _run14([("r1", {"流量状态": "无水花", "评论数": 16, NEW16: _lines(20)}), _r2_16],
                                                          {}, schema=SCHEMA14 | {NEW16}))
fj16 = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert err == 0 and "comment_maintained" not in fj16 and st["undeclared_ticket_on_positive"] == 0, \
    f"⑯j 没声明的表不认新名字、也不红: err={err} {fj16}"
# k) 两个都声明了, 库里旗子是旧名写的; 旧名不见了, 表结构里有新名字但它一格都没有 (数据列改成了认不出的名字, 或者有人
#    按旧配置又建了一列空的) → 另一个名字还在不等于数据还在: 沿用 + 红 (11-26 复审, 按组核会在这里把旗子静默清掉)
rc, err, st, cap = _with16(BOTH16, lambda: _run14([("r1", {"流量状态": "爆贴", "评论数": 55}), _r2_16],
                                                   {"r1": st16_old}, schema=SCHEMA14 | {NEW16}))
fk16 = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert rc == 1 and err == 1 and fk16.get("comment_maintained_routes") == [TICKET] \
    and fk16.get("risk_flags_carried_from_db") == [OLD16] and st["risk_source_columns_missing"] == [OLD16], \
    f"⑯k 另一个名字的列是空的, 旗子不能被静默清掉: rc={rc} err={err} {st} {fk16}"
assert ssll14.metric_tier_untrustworthy_reason({"tier": "爆", "data_quality_flags": fk16}) == TICKET, "⑯k 下游照挡"
# k2) 反过来 (库里是新名写的, 新名不见了, 又冒出一列空的旧名) 一样
rc, err, st, cap = _with16(BOTH16, lambda: _run14([("r1", {"流量状态": "爆贴", "评论数": 55}), _r2_16],
                                                   {"r1": st16_new}, schema=SCHEMA14 | {OLD16}))
fk16 = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert rc == 1 and err == 1 and fk16.get("risk_flags_carried_from_db") == [NEW16], f"⑯k2 反过来一样沿用 + 红: {fk16}"
# k3) 库里旗子是哪个名字写的, 那一列还在表结构里、只是格子都清空了 → 是清空不是改名: 照常清、不红 (同 ⑭G)
for st16, keep16 in ((st16_new, NEW16), (st16_old, OLD16)):
    rc, err, st, cap = _with16(BOTH16, lambda: _run14([("r1", {"流量状态": "爆贴", "评论数": 55}), _r2_16],
                                                       {"r1": st16}, schema=SCHEMA14 | {keep16}))
    fk16 = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
    assert err == 0 and "comment_maintained" not in fk16, f"⑯k3 「{keep16}」还在、格子清空了, 照常清: err={err} {fk16}"
# l) 数据列改成了认不出的名字, 另一个名字只有别的篇有格子 → 别的篇照常按它判; 库里旗子点名旧名、这一轮没读到格子的篇沿用 + 红
X16 = "维护评论（示例改名）"
rc, err, st, cap = _with16(BOTH16, lambda: _run14([("r1", {"流量状态": "爆贴", "评论数": 55, X16: _lines(20)}),
                                                    ("r3", {"流量状态": "无水花", "评论数": 3, NEW16: _lines(10)}), _r2_16],
                                                   {"r1": st16_old}, schema=SCHEMA14 | {X16, NEW16}))
fl16, fl16r3 = cap["notes"]["T_CM14_r1"]["data_quality_flags"], cap["notes"]["T_CM14_r3"]["data_quality_flags"]
assert rc == 1 and err == 1 and fl16.get("risk_flags_carried_from_db") == [OLD16] and fl16.get("comment_maintained_routes") == [TICKET], \
    f"⑯l 另一个名字只有别的篇有格子, 这一篇的旗子要沿用 + 红: rc={rc} err={err} {fl16}"
assert fl16r3.get("comment_maintained_routes") == [TICKET] and "risk_flags_carried_from_db" not in fl16r3 \
    and f"「{NEW16}」" in fl16r3.get("comment_maintained_reason", ""), f"⑯l 别的篇照常按新名字判: {fl16r3}"
# m) 按篇放过只认【这一轮返回过】的名字: reason 里的 铺评工单列「…」 是库里旧的 (补正文那条路以库里旗子为底) 不算
_cur16 = {"comment_maintained": True, "comment_maintained_routes": [TICKET],
          "comment_maintained_reason": f"[{TICKET}] 挂了铺评工单列「{OLD16}」(示例)"}
_miss16 = {OLD16: [("comment_maintained", f"「{OLD16}」")]}
_n16m = [{"note_id": "m1", "data_quality_flags": dict(_cur16)}]
assert s.carry_risk_flags(_n16m, _miss16, {"m1": st16_old}, (NEW16,)) == {OLD16: ["m1"]}, "⑯m 旧 reason 不算这一轮读到了"
_rec16: dict = {}
_n16m2 = [{"note_id": "m2", "data_quality_flags": dict(_cur16, comment_maintained_reason=f"[{TICKET}] 挂了铺评工单列「{NEW16}」(示例)")}]
assert s.carry_risk_flags(_n16m2, _miss16, {"m2": st16_old}, (NEW16,), _rec16) == {} and _rec16 == {OLD16: ["m2"]}, \
    f"⑯m 这一轮按新名字读到了 → 不沿用, 记进 recomputed: {_rec16}"
assert s.carry_risk_flags(_n16m2, _miss16, {"m2": st16_old}) == {OLD16: ["m2"]}, "⑯m 不传读到了哪几个名字 = 照旧沿用"
# n) 同一晚「维护情况」也改了名: 工单列按篇放过, 「维护情况」那一路照旧沿用 + 红 (放过只管工单列, 不管别的来源列)
st16n = _with16(BOTH16, lambda: _stored({"流量状态": "爆贴", "评论数": 55, "维护情况": ["重点关注⭐️"], OLD16: _lines(20)}))
assert st16n["comment_maintained_seeded"] == 50 and f"「维护情况」" in st16n["comment_maintained_reason"], st16n
rc, err, st, cap = _with16(BOTH16, lambda: _run14(
    [("r1", {"流量状态": "爆贴", "评论数": 55, "维护情况（新）": ["重点关注⭐️"], NEW16: _lines(20)}), ("r2", {"流量状态": "无水花"})],
    {"r1": st16n}, schema=(SCHEMA14 - {"维护情况"}) | {"维护情况（新）", NEW16}))
fn16 = cap["notes"]["T_CM14_r1"]["data_quality_flags"]
assert rc == 1 and err == 1 and fn16.get("risk_flags_carried_from_db") == ["维护情况"] and fn16.get("comment_maintained_seeded") == 50 \
    and st["risk_source_columns_missing"] == ["维护情况"], f"⑯n 别的来源列照旧沿用 + 红: rc={rc} err={err} {st} {fn16}"
# p) 绊线: 不认「维护评论」的表 (SPX 的样子), 它在 爆 / 大爆 上有值、没被别的路挡、评论数扣掉行数不过线 → 红、点名这一篇
#    (认了就该挡, 现在不挡)。趴 / 扣掉仍过线 (SPX 那篇大爆 146−19) / 已经被 维护情况 挡了 / 声明了的表 → 都不报。
def _tw16(m, row, tier_txt="爆贴"):
    n, _ = _cm16(m, "rp", {**row, "状态": tier_txt})
    return s.undeclared_ticket_on_positive(m, [n])
assert len(_tw16(M16d, {NEW16: _lines(20), "评论数": 16})) == 1, "⑯p 爆 16−20 不过线要报"
assert len(_tw16(M16d, {NEW16: _lines(20)})) == 1, "⑯p 评论数缺失也报 (证明不了过线)"
assert _tw16(M16d, {NEW16: _lines(19), "评论数": 146}) == [], "⑯p 146−19=127 过线不报 (SPX 那篇大爆)"
assert _tw16(M16d, {NEW16: _lines(19), "评论数": 69}) == [] and len(_tw16(M16d, {NEW16: _lines(20), "评论数": 69})) == 1, \
    "⑯p 边界 69−19=50 不报 / 69−20=49 报"
assert _tw16(M16d, {NEW16: _lines(20), "评论数": 16}, "无水花") == [], "⑯p 趴不报"
assert _tw16(M16d, {NEW16: _lines(20), "维护情况": ["关注"], "评论数": 16}) == [], "⑯p 已经被 维护情况 挡了不报"
assert _tw16(M16, {NEW16: _lines(20), "评论数": 16}) == [], "⑯p 声明了的表认它 (判成铺评工单), 不报"
rc, err, st, cap = _with16(["维护情况"], lambda: _run14([("r1", {"流量状态": "爆贴", "评论数": 16, NEW16: _lines(20)}),
                                                          ("r4", {"流量状态": "大爆", "评论数": 146, NEW16: _lines(19)}), _r2_16],
                                                         {}, schema=SCHEMA14 | {NEW16}))
assert rc == 1 and err == 1 and st["undeclared_ticket_on_positive"] == 1 \
    and "comment_maintained" not in cap["notes"]["T_CM14_r1"]["data_quality_flags"], f"⑯p main() 红、只报那一篇: rc={rc} {st}"
# q) 11-26 补, 用 BJS_phase2 真的 mapping: 那篇爆的形状 (评论 67、「维护评论」20 行) → 铺评工单、已铺 20 (67−20=47 不过线),
#    tier 不动; 绊线在 BJS 的 mapping 下回 [] (声明了 = 认了), 同一行换成摘掉声明的 mapping 才会被绊线点名。70 条起放 (70−20=50)。
_bjs16_und = dict(_bjs16, project_specific_fields_to_raw_extra=[
    c for c in _bjs16["project_specific_fields_to_raw_extra"] if c != NEW16])
def _bjs16_row(m, cc, rid="rq"):
    n, _, und = s.transform_row(m, rid, {"笔记内容": "c", "流量状态": "爆帖", "实时数据.评论数": cc, NEW16: _lines(20)})
    return n, und
nq16, uq16 = _bjs16_row(_bjs16, 67)
assert nq16.get("tier") == "爆" and nq16.get("comments_count") == 67 and NEW16 not in uq16, f"⑯q BJS 这一行的底子不对: {nq16.get('tier')} {uq16}"
assert rt(nq16) == [TICKET] and f(nq16)["comment_maintained_seeded"] == 20 and f"「{NEW16}」" in f(nq16)["comment_maintained_reason"], \
    f"⑯q BJS 爆 67 条、「维护评论」20 行要判成 铺评工单 / 已铺 20: {f(nq16)}"
assert ssll14.metric_tier_untrustworthy_reason({"tier": "爆", "data_quality_flags": f(nq16)}) == TICKET, "⑯q 下游 (通道 1) 照挡"
assert s.undeclared_ticket_on_positive(_bjs16, [nq16]) == [], "⑯q BJS 声明了「维护评论」, 绊线不该再响"
nq16u, uq16u = _bjs16_row(_bjs16_und, 67)
assert NEW16 in uq16u and "comment_maintained" not in f(nq16u) and len(s.undeclared_ticket_on_positive(_bjs16_und, [nq16u])) == 1, \
    f"⑯q 反过来: 摘掉声明的 BJS mapping 不认这一列, 绊线要点名这一篇 (11-26 当晚就是这样红的): {uq16u} {f(nq16u)}"
# 上面那条「不响」只靠这篇已经是 铺评工单 (绊线先跳过被挡住的), 证明不了「声明了就不看」。把旗子摘掉再问一次 —— main() 里
# 读不到库里旗子那一晚 (stored_flags_batch 回 None) 就是这样摘的: 声明了的表照样 [], 没声明的照样点名 (反证 ⅩⅥ)。
_noflags16 = lambda n: {k: v for k, v in n.items() if k != "data_quality_flags"}
assert s.undeclared_ticket_on_positive(_bjs16, [_noflags16(nq16)]) == [], \
    "⑯q 旗子摘掉了, 声明了「维护评论」的 BJS 绊线也不该响 (names 要按 mapping 筛)"
assert len(s.undeclared_ticket_on_positive(_bjs16_und, [_noflags16(nq16u)])) == 1, "⑯q 旗子摘掉了, 没声明的照样点名"
assert rt(_bjs16_row(_bjs16, 69)[0]) == [TICKET] and rt(_bjs16_row(_bjs16, 70)[0]) == [SEEDED_OK], "⑯q 边界 69−20=49 挡 / 70−20=50 放"
print("  ⑯ 工单列改名 (维护评论50条 ↔ 维护评论): 两个名字一样认 · 同在取大 · 没声明的表不认新名 · 改名那一晚按篇放过、旗子按新名重算 · "
      "两个都没了沿用 + 红 · 另一个名字空着 / 只有别的篇有格子照样沿用 + 红 · 只声明旧名时新名不算 · 别的来源列照旧 · "
      "没认的新名落在爆款上不过线就红 · BJS 声明了 (11-26): 67−20 的爆判铺评工单、绊线不响 (旗子摘掉也不响) ✓")

# ⑰ linkcheck「置顶状态」→ 起量后干预 (批 4 ⑤, D-170 工程第 7 条; transform_row 的判据点 ⑧)。机器写的单选列, 取值
#    置顶成功 / 置顶掉了 / 无置顶。只认 置顶成功 / 置顶掉了 (= linkcheck 的 PinStatus.ever_pinned); reason 是固定一句、不带取值;
#    格子经 _cm_cell 读 (先顶层、再 _undeclared); 这一句接在 ③④⑤ 后面; tier / synthetic / 投流 / 下游挡不挡都不变;
#    不进 risk_source_columns; 认不出的取值只告警 (只报项目和篇数), 不红。夹具全是编的。
#    反证 (每条实跑过, 结果记在 PR 说明里):
#      Ⅰ 只认 置顶成功                                   → ⑰a 红
#      Ⅱ 改用 posthoc_done_labels / 非空即算              → ⑰b 红 (无置顶 被当成做过)
#      Ⅲ 认不出时写 comment_maintained=false              → ⑰b 红
#      Ⅳ 不拆单元素 list / 不去首尾空白                   → ⑰c 红
#      Ⅴ 只读顶层                                         → ⑰d 红
#      Ⅵ reason 带取值                                    → ⑰a 红 (reason 要一字不差; 拿掉那一半也在 ⑰e 红)
#      Ⅶ 放到 ③④⑤ 前面                                   → ⑰g 红
#      Ⅷ route 写成 铺评工单                              → ⑰a 红 (单看下游, ⑰i 两条也红); 常量改名 → ⑰i 红
#      Ⅸ plan_pin_status_unrecognized 把 无置顶 / 空白也报 → ⑰j 红
#      Ⅹ 「置顶状态」加进 risk_source_columns              → ⑰j 红
#      Ⅺ 告警带 note_id 或格子里的字 / 计进 errors / dry-run 不查 → ⑰k 红
#      Ⅻ reason 那一句里写进别的风控来源列的「列名」 (如「爆帖置顶评论」「维护情况」) → ⑰j 红
#      ⅩⅢ 置顶顺手写 comment_maintained_seeded (或别的 comment_maintained* 键) → ⑰a 红
import gate2_run
PIN17, DONE17, NONE17 = s._CM_PIN_STATUS_COL, s._CM_PIN_STATUS_DONE, s._CM_PIN_STATUS_NONE
assert PIN17 == "置顶状态" and set(DONE17) == {"置顶成功", "置顶掉了"} and NONE17 == ("无置顶",), (PIN17, DONE17, NONE17)
WHY17 = f"[{POSTHOC}] {s._CM_PIN_STATUS_REASON}"
M17 = dict(M13, project_specific_fields_to_raw_extra=[*M13["project_specific_fields_to_raw_extra"], PIN17])
def _cm17(m, rid, row, tier_txt="爆贴"):
    n, _, und = s.transform_row(m, rid, {"文案": "c", "状态": tier_txt, **row})
    return n, und
def _dump17(n):
    return json.dumps(f(n), ensure_ascii=False, sort_keys=True)
CMKEYS17 = {"comment_maintained", "comment_maintained_routes", "comment_maintained_reason"}
def _cmkeys17(n):
    return {k for k in f(n) if k.startswith("comment_maintained")}
_hath17 = _common.load_mapping("HATHERINE_phase1")
assert PIN17 in _hath17["project_specific_fields_to_raw_extra"], "⑰ 前提: HATHERINE 在 raw_extra 顶层声明了「置顶状态」"
def _hath17_row(rid, **cells):
    n, _, und = s.transform_row(_hath17, rid, {"笔记内容": "c", "流量状态": ["爆贴"], "实时数据.评论数": 80, **cells})
    return n, und
# a) 声明了的合成 mapping 和真的 HATHERINE_phase1: 成功、掉了 各自 → 只有 起量后干预, reason 就这一句;
#    comment_maintained 这一族只写这三个键 (不写 comment_maintained_seeded: v1_22 / v1_32 拿它进投流视图)
for v in DONE17:
    n17, und17 = _cm17(M17, "r17a", {PIN17: v})
    assert und17 == [] and (n17.get("raw_extra") or {}).get(PIN17) == v, f"⑰a 前提: 格子在顶层: {und17}"
    assert f(n17).get("comment_maintained") is True and rt(n17) == [POSTHOC] and f(n17)["comment_maintained_reason"] == WHY17, \
        f"⑰a 「{v}」该走起量后干预: {f(n17)}"
    assert _cmkeys17(n17) == CMKEYS17, f"⑰a 「{v}」只该写这三个键: {sorted(_cmkeys17(n17))}"
    n17h, und17h = _hath17_row("r17ah", **{PIN17: v})
    assert und17h == [] and rt(n17h) == [POSTHOC] and f(n17h)["comment_maintained_reason"] == WHY17, f"⑰a HATHERINE「{v}」: {f(n17h)}"
    assert _cmkeys17(n17h) == CMKEYS17, f"⑰a HATHERINE「{v}」只该写这三个键: {sorted(_cmkeys17(n17h))}"
# b) 无置顶、空、只有空白、认不出的值、多个元素 → 不写 comment_maintained 这一族的键 (不是写 false)
for v in ("无置顶", " 无置顶 ", ["无置顶"], "", " ", None, [], "置顶中", "置顶成功了", "置顶掉了吗", "成功", "控住后掉了",
          ["置顶成功", "置顶掉了"], 1, True):
    n17, _u = _cm17(M17, "r17b", {} if v is None else {PIN17: v})
    assert not any(k.startswith("comment_maintained") for k in f(n17)), f"⑰b「置顶状态」= {v!r} 不该算干预: {f(n17)}"
    n17h, _u = _hath17_row("r17bh", **({} if v is None else {PIN17: v}))
    assert not any(k.startswith("comment_maintained") for k in f(n17h)), f"⑰b HATHERINE {v!r}: {f(n17h)}"
# c) 单元素 list (字符串或 {text})、首尾空白 → 照认, 写出来的旗子和纯字符串的一字不差
for v, base in ((["置顶成功"], "置顶成功"), ([{"text": "置顶成功"}], "置顶成功"), (" 置顶成功 ", "置顶成功"),
                ([" 置顶掉了\n"], "置顶掉了"), ([{"text": "\t置顶掉了 ", "type": "text"}], "置顶掉了")):
    n17, _u = _cm17(M17, "r17c", {PIN17: v})
    assert rt(n17) == [POSTHOC] and _dump17(n17) == _dump17(_cm17(M17, "r17c", {PIN17: base})[0]), f"⑰c {v!r} 该照认: {f(n17)}"
# d) 只在 _undeclared 里有这个键 (合成 mapping 不声明这一列) → 照认。真的 BJS_phase1 单独一条: 不管这张表把它声明在顶层
#    还是留在 _undeclared, 都照认 (I-42 ① 会把 BJS1 的 linkcheck 列声明进顶层, 这一条两种都过)
n17, und17 = _cm17(M13, "r17d", {PIN17: "置顶掉了"})
rx17 = n17.get("raw_extra") or {}
assert PIN17 in und17 and PIN17 not in rx17 and (rx17.get("_undeclared") or {}).get(PIN17) == "置顶掉了", \
    f"⑰d 前提: 这一格只在 _undeclared 里: {und17} {rx17}"
assert rt(n17) == [POSTHOC] and f(n17)["comment_maintained_reason"] == WHY17 and _cmkeys17(n17) == CMKEYS17, \
    f"⑰d _undeclared 里的也要认: {f(n17)}"
assert "comment_maintained" not in f(_cm17(M13, "r17d2", {PIN17: "无置顶"})[0]), "⑰d _undeclared 里的 无置顶 不算"
_bjs1_17 = _common.load_mapping("BJS_phase1")
for v, want in (("置顶成功", [POSTHOC]), ("置顶掉了", [POSTHOC]), ("无置顶", None)):
    n17, _, und17 = s.transform_row(_bjs1_17, "r17db", {"笔记内容": "c", "流量状态": "爆帖", "实时数据.评论数": 80, PIN17: v})
    rx17 = n17.get("raw_extra") or {}
    assert (rx17.get(PIN17) or (rx17.get("_undeclared") or {}).get(PIN17)) == v, f"⑰d BJS1 的格子没落进 raw_extra: {rx17}"
    assert rt(n17) == want, f"⑰d BJS1「{v}」该是 {want}: {f(n17)}"
# e) 成功和掉了写出来的旗子逐字节一样 (同一篇在两个值之间来回, 库里 JSON 不跟着变); reason 里两个取值的原字都不出现
for mk17 in (lambda v: _cm17(M17, "r17e", {PIN17: v, "评论状态": "二次评论"})[0],     # 顶层, 前面还有一句
             lambda v: _cm17(M13, "r17e", {PIN17: v})[0],                         # _undeclared
             lambda v: _hath17_row("r17e", **{PIN17: v})[0]):                     # 真的 HATHERINE
    a17, b17 = mk17("置顶成功"), mk17("置顶掉了")
    assert _dump17(a17) == _dump17(b17), f"⑰e 成功 / 掉了 的旗子要一字不差: {_dump17(a17)} / {_dump17(b17)}"
    assert not any(v in f(a17)["comment_maintained_reason"] for v in (*DONE17, *NONE17)), f(a17)
# f) 和「维护情况」关注 同在: routes 排好序, 已铺 20, 减法照旧 (75−20=55 → 铺评未跨线; 60−20=40 → 铺评工单, 下游照挡)
n17, _u = _cm17(M17, "r17f", {"维护情况": ["关注"], "评论数": 75, PIN17: "置顶成功"})
n17x, _u = _cm17(M17, "r17f", {"维护情况": ["关注"], "评论数": 75})
assert rt(n17) == sorted([SEEDED_OK, POSTHOC]) and f(n17)["comment_maintained_seeded"] == 20, f"⑰f: {f(n17)}"
assert rt(n17x) == [SEEDED_OK] and f(n17)["comment_maintained_reason"].endswith(f(n17x)["comment_maintained_reason"].split("; ")[-1]) \
    and "75 − 已铺 20 = 55" in f(n17)["comment_maintained_reason"], f"⑰f 减法那一句不变: {f(n17)}"
n17, _u = _cm17(M17, "r17f2", {"维护情况": ["关注"], "评论数": 60, PIN17: "置顶掉了"})
assert rt(n17) == sorted([TICKET, POSTHOC]) and f(n17)["comment_maintained_seeded"] == 20, f"⑰f 60−20 照剔: {f(n17)}"
assert ssll14.metric_tier_untrustworthy_reason({"tier": "爆", "data_quality_flags": f(n17)}) == TICKET, "⑰f 铺评工单 照挡"
# g) 和 ③④⑤ 同在: 这一句接在最后, 前面几句和没有置顶时一字不差 (已经标过的篇前面几句不动)
row17g = {"爆帖控评置顶": "成功", "评论状态": "二次评论"}
w17, _u = _cm17(M17, "r17g", {**row17g, PIN17: "置顶成功"}, tier_txt="爆贴 控评✅")
wo17, _u = _cm17(M17, "r17g", row17g, tier_txt="爆贴 控评✅")
assert f(w17)["comment_maintained_reason"] == f(wo17)["comment_maintained_reason"] + "; " + WHY17 and rt(w17) == rt(wo17) == [POSTHOC], \
    f"⑰g 置顶那一句该接在 ③④⑤ 后面: {f(w17)['comment_maintained_reason']}"
assert f(wo17)["comment_maintained_reason"].count("; ") == 2, f"⑰g 前提: 没置顶时有三句: {f(wo17)}"
MP17g = dict(MP10, project_specific_fields_to_raw_extra=[*MP10["project_specific_fields_to_raw_extra"], PIN17])
w17, _u = _cm17(MP17g, "r17g2", {"爆帖置顶评论": "第一条置顶", "评论状态": "改评发布", PIN17: "置顶掉了"})
wo17, _u = _cm17(MP17g, "r17g2", {"爆帖置顶评论": "第一条置顶", "评论状态": "改评发布"})
assert f(w17)["comment_maintained_reason"] == f(wo17)["comment_maintained_reason"] + "; " + WHY17, \
    f"⑰g 置顶那一句也接在 ④ pinned_comment 后面: {f(w17)['comment_maintained_reason']}"
# h) 有没有置顶, 整篇除了 comment_maintained 这一族和 raw_extra 里这一格, 别的一字不差 (tier / synthetic / 投流 …)
def _strip17(n):
    n = json.loads(json.dumps(n, ensure_ascii=False, default=str))
    n["data_quality_flags"] = {k: v for k, v in (n.get("data_quality_flags") or {}).items() if not k.startswith("comment_maintained")}
    rx = n.get("raw_extra") or {}
    rx.pop(PIN17, None)
    if isinstance(rx.get("_undeclared"), dict):
        rx["_undeclared"].pop(PIN17, None)
        if not rx["_undeclared"]:
            rx.pop("_undeclared")           # 只有这一格的话, 没有它就不会有 _undeclared 这个键
    return n
for m17, tier17, row17 in ((M17, "爆贴", {}), (M17, "伪爆贴500", {}), (M17, "无水花", {"评论数": 3}), (M17, "关注后续流量", {}),
                           (M17, "大爆", {"维护情况": ["9/15🍟"], "评论数": 120}), (M17, "爆贴", {"维护情况": ["准备投流"]}),
                           (M13, "爆贴", {"维护情况": ["关注"], "评论数": 60})):
    w17, _u = _cm17(m17, "r17h", {**row17, PIN17: "置顶成功"}, tier_txt=tier17)
    wo17, _u = _cm17(m17, "r17h", row17, tier_txt=tier17)
    assert _strip17(w17) == _strip17(wo17), f"⑰h 置顶只该加 起量后干预 这一路: {tier17} {row17}\n{_strip17(w17)}\n{_strip17(wo17)}"
    assert w17.get("tier") == wo17.get("tier") and f(w17).get("synthetic") == f(wo17).get("synthetic") \
        and f(w17).get("paid_promoted") == f(wo17).get("paid_promoted"), f"⑰h tier / synthetic / 投流 变了: {tier17}"
# i) 下游: 通道 1 只认 铺评工单 → 照放; 闸二敏感性那一栏剔它 (维护:起量后干预)。route 写成 铺评工单 或改名都在这里红
n17, _u = _hath17_row("r17i", **{PIN17: "置顶成功"})
assert ssll14.metric_tier_untrustworthy_reason({"tier": "爆", "data_quality_flags": f(n17)}) is None, "⑰i 置顶不该把爆款挡出通道 1"
assert gate2_run.sensitivity_flags(f(n17)) == ["维护:起量后干预"], f"⑰i 闸二敏感性要剔它: {gate2_run.sensitivity_flags(f(n17))}"
assert gate2_run.sensitivity_flags(f(_hath17_row("r17i2", **{PIN17: "无置顶"})[0])) == [], "⑰i 无置顶 不剔"
# j) 认不出的取值: 只报有值、又不是 置顶成功 / 置顶掉了 / 无置顶 的篇 (顶层和 _undeclared 都看); 「置顶状态」不进来源列闸
pend17 = []
for i, v in enumerate(("置顶成功", "置顶掉了", "无置顶", " 无置顶 ", ["无置顶"], [{"text": "置顶掉了"}], "", " ", None,
                       "置顶恢复中", ["置顶成功", "置顶掉了"], 5, {"text": "置顶成功"})):
    pend17.append(_cm17(M17, f"j{i}", {} if v is None else {PIN17: v})[0])
pend17.append(_cm17(M13, "ju1", {PIN17: "置顶恢复中"})[0])          # 只在 _undeclared 里
pend17.append(_cm17(M13, "ju2", {PIN17: "无置顶"})[0])
pend17 += [{"note_id": "TEST_CM_jx1"}, {"note_id": "TEST_CM_jx2", "raw_extra": None},
           {"note_id": "TEST_CM_jx3", "raw_extra": {"_undeclared": "不是对象"}},
           {"note_id": "TEST_CM_jx4", "raw_extra": {PIN17: "", "_undeclared": {PIN17: "置顶恢复中"}}}]
got17 = s.plan_pin_status_unrecognized(pend17)
assert got17 == ["TEST_CM_j9", "TEST_CM_j10", "TEST_CM_j11", "TEST_CM_j12", "TEST_CM_ju1", "TEST_CM_jx4"], f"⑰j 认不出的篇: {got17}"
#    reason 那一句里也不能有任何风控来源列的「列名」: carry_risk_flags 按 risk_source_columns 给的子串认库里的 reason,
#    写进去的话, 那一列哪天不见了, 只有置顶的篇也会被沿用旗子、红的时候还点错来源。子串取所有真 mapping 和本文件合成
#    mapping 的 risk_source_columns, 再加上代码认的全部来源列 (还没有哪张表声明的也算)
import glob as _glob17
_files17 = [p for p in sorted(_glob17.glob("../mappings/*.yaml")) if not os.path.basename(p).startswith("_")]
assert len(_files17) >= 10, f"⑰j 前提: 要在 scripts/ 下跑, 读到真的 mapping (现在 {len(_files17)} 张)"
_needles17 = {f"「{c}」" for c in (*s._CM_TICKET_COLS, s._CM_MULTISELECT_COL, *s._CM_POSTHOC_COLS, *s.PAID_COLS)}
_needles17.add(s._SYN_NOTE_STATUS_REASON)
for _f17, _m17 in [*((p, _common.load_mapping(os.path.basename(p)[:-5])) for p in _files17),
                   ("M13", M13), ("M17", M17), ("MP10", MP10), ("MP17g", MP17g)]:
    _src17 = s.risk_source_columns(_m17)
    assert PIN17 not in _src17, f"⑰j「置顶状态」不进来源列闸 (只影响闸二敏感性, 列没了不值得整轮红): {_f17}"
    _needles17 |= {nd for _specs17 in _src17.values() for _fam17, nd in _specs17}
assert {"「维护情况」", "「爆帖置顶评论」", "「维护评论」"} <= _needles17, f"⑰j 前提: 子串表要有这几个: {sorted(_needles17)}"
_bad17 = sorted(nd for nd in _needles17 if nd in WHY17)
assert not _bad17, f"⑰j reason 那一句里不许有风控来源列的「列名」(来源列消失那道闸按子串认 reason): {_bad17}"
# k) main() 里: 认不出的只告警 —— 不计 errors、只报项目和篇数 (日志公开: 不写 note_id、不写格子里的字); dry-run 也查
import contextlib
rows17 = [("r1", {"流量状态": "爆贴", PIN17: "置顶恢复中"}), ("r2", {"流量状态": "无水花", PIN17: "无置顶"}),
          ("r3", {"流量状态": "爆贴", PIN17: "置顶成功"}), ("r4", {"流量状态": "爆贴", "维护情况": ["✅"]})]
for argv17 in ((), ("--dry-run",)):
    _gha17 = os.environ.get("GITHUB_ACTIONS")
    os.environ["GITHUB_ACTIONS"] = "true"
    out17 = io.StringIO()
    try:
        with contextlib.redirect_stdout(out17):
            rc, err, st, cap = _with16(["维护情况", PIN17], lambda: _run14(rows17, {}, schema=SCHEMA14 | {PIN17},
                                                                            argv_extra=argv17))
    finally:
        if _gha17 is None:
            os.environ.pop("GITHUB_ACTIONS", None)
        else:
            os.environ["GITHUB_ACTIONS"] = _gha17
    assert st["pin_status_unrecognized"] == 1 and err == 0, f"⑰k 认不出的只告警、不红 {argv17}: err={err} {st}"
    warn17 = [ln for ln in out17.getvalue().splitlines() if ln.startswith("::warning title=置顶状态取值认不出")]
    log17 = [ln for ln in cap["log"].splitlines() if "置顶状态取值认不出" in ln]
    assert len(warn17) == 1 and warn17[0].startswith("::warning title=置顶状态取值认不出 (T_CM14)::T_CM14: ") and " 1 篇" in warn17[0], \
        f"⑰k 要一行 ::warning, 带项目和篇数 {argv17}: {out17.getvalue()!r}"
    assert len(log17) == 1, f"⑰k 日志里一行: {cap['log']!r}"
    for ln in (*warn17, *log17):
        assert "T_CM14_r" not in ln and "r1" not in ln and "置顶恢复中" not in ln, f"⑰k 告警里不许有 note_id / 格子里的字: {ln}"
    if not argv17:
        assert cap["notes"]["T_CM14_r3"]["data_quality_flags"].get("comment_maintained_routes") == [POSTHOC] \
            and "comment_maintained" not in cap["notes"]["T_CM14_r1"]["data_quality_flags"] \
            and "comment_maintained" not in cap["notes"]["T_CM14_r2"]["data_quality_flags"], f"⑰k 只有 r3 是起量后干预: {cap['notes']}"
print("  ⑰ linkcheck「置顶状态」(批 4 ⑤): 置顶成功 / 置顶掉了 → 起量后干预 · 无置顶 / 空 / 认不出的不算、不写 false · "
      "单元素 list / 空白照认 · 顶层和 _undeclared 都认 (BJS1 两种都过) · 成功 / 掉了 旗子一字不差 · 减法照旧 · 接在 ③④⑤ 后面 · "
      "只写三个键 · 别的旗子不变 · 通道 1 照放、闸二敏感性剔 · 不进来源列闸、reason 不带来源列名 · 认不出的只告警、只报篇数 ✓")

print("comment_maintained 分来路 × synthetic 正交 × 维护情况取值 × 投流三态 × 减法重判 × 来源列消失 × 按行数减 × 工单列改名 × 置顶状态: all checks passed")
