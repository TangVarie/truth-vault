import pathlib
import _common as c
import sync_feishu_notes_to_truth_vault as s

# ① 9/3 起运营在 OKMAN 表加了「评论关键词」→ D-021 整行隔离, 346 行一条没进。
#    同 TUGE 先例(运营定义的评论区蓝词)→ raw_extra。
mp = c.load_mapping("OKMAN_phase1")
row = {"文案": "正文", "反馈链接": {"link": "https://x", "text": "x"},
       "评论关键词": ["OKMAN口溶膜", "口溶膜"]}
note, _, und = s.transform_row(mp, "rOK", row)
assert und == [], f"OKMAN「评论关键词」还没声明, 整表照样隔离: {und}"
assert note["raw_extra"]["评论关键词"] == ["OKMAN口溶膜", "口溶膜"], note.get("raw_extra")
# 同一列在 TUGE 早有先例, 两张表口径必须一致
assert "评论关键词" in c.load_mapping("TUGE_phase1")["project_specific_fields_to_raw_extra"]

# ② 隔离表按 (project, record, reason) 去重且 ignore_duplicates(保 reviewer 状态)。
#    reason 恒为 "undeclared_fields" 时, 同一条记录第二次因【另一批新列】被隔离
#    会被整条丢掉 —— 表里留着的还是上一批列的 raw_row。OKMAN 实测: 9/3~9/4 因
#    「评论关键词」隔离 346 行, 隔离表里最新一条却停在 8/21「链接文本」(D-051 早已
#    声明掉的旧列), 于是 D-051 定的动作「按隔离表里的真实值判该怎么声明」拿到过期的错。
#    ⚠️ 2026-09-11(D-055)起这一段【已被取代】: 未声明列根本不再进隔离表了
#    (值收进 raw_extra["_undeclared"], 行照常入库), 所以 undeclared_fields:<列名>
#    这个 reason 不再产生。上面那个失败模式就此不存在。
#    但"待处理清单不许被吞掉"这件事本身还在, 只是搬了家 —— 后继属性在这里守:
#    清单从【隔离表的 reason】变成了【raw_extra._undeclared 的键】, 一样不许丢、
#    一样要能按列名捞出来。
src = pathlib.Path("sync_feishu_notes_to_truth_vault.py").read_text(encoding="utf-8")
assert 'reason="undeclared_fields"' not in src, "未声明列又走回隔离表了(D-055 已取消这条路)"

mp_ok = c.load_mapping("OKMAN_phase1")
two, _, cols2 = s.transform_row(mp_ok, "rA", dict(row, **{"另一个新列": "x"}))
assert sorted(cols2) == ["另一个新列", "评论关键词"] or "另一个新列" in two["raw_extra"]["_undeclared"]
assert two["raw_extra"]["_undeclared"]["另一个新列"] == "x", \
    "第二批新列必须【并存】在清单里, 不能被上一批顶掉(这正是当初 reason 去重吞掉 OKMAN 那 346 行的形状)"
# 值必须原样留着 —— 清单的意义是"以后能捡回来", 只记列名不记值就白搭
one, _, _ = s.transform_row(mp_ok, "rB", {"文案": "正文", "某新列": {"link": "https://x"}})
assert one["raw_extra"]["_undeclared"]["某新列"] == {"link": "https://x"}, "值没原样留着"

print("  ✓ OKMAN 评论关键词进 raw_extra(同 TUGE) · 未声明列的待处理清单搬到 raw_extra._undeclared, 多批并存且值原样保留")
