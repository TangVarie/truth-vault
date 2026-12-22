import pathlib
import _common as c
import sync_feishu_notes_to_truth_vault as s

# ① 占位判据只看 反馈链接(owner 2026-09-02): 名册行(素人编号+主页链接)= 空占位, 不计错;
#    有链接没正文的行 = 真笔记丢正文, 计错。
assert tuple(s._NOTE_DATA_SIGNALS) == ("publish_url",), s._NOTE_DATA_SIGNALS
mp = c.load_mapping("TUGE_phase1")
roster = {"素人编号": "LH100", "主页链接": {"link": "https://www.xiaohongshu.com/user/profile/x", "text": "x"},
          "父记录": [{"type": "text", "table_id": "t", "text_arr": []}]}
n, _, und = s.transform_row(mp, "r1", roster); assert und == [], und
assert not n.get("raw_content") and not any(n.get(k) for k in s._NOTE_DATA_SIGNALS), "名册行该判空占位"
posted = dict(roster, **{"反馈链接": "https://xhslink.cn/o/abc"})
n, _, _ = s.transform_row(mp, "r2", posted)
assert any(n.get(k) for k in s._NOTE_DATA_SIGNALS), "有反馈链接没正文 → 是真笔记丢正文, 该计错"
print("  ✓ 名册行=空占位 / 有链接没正文=计错")

# ② 继承: 只有 when 行 + 自己没正文 + 上一行有正文 + require_same 一致 才继承; 其余点名。
mp = c.load_mapping("SPX_phase1"); spec = mp["content_inherit_from_previous_row"]
assert spec["when"] == {"方向": "抖音"} and not spec.get("require_same"), "owner: 与素人编号无关, 只看挨不挨着"
col = next(k for k, v in mp["field_mapping"].items() if v == "raw_content")
xhs = {"素人编号": "1002", "方向": "运动补给-产品贴", col: "【标题】t【正文】v", "笔记链接": {"link": "https://xhslink.cn/o/1"}}
dy  = {"素人编号": "9999", "方向": "抖音", "笔记链接": {"link": "https://v.douyin.com/a/"}, "曝光量": 14}
# 紧挨着的上一条是小红书 → 沿用, 素人编号不同也沿用
out, meta, why = s.inherit_content_from_previous_row(dy, xhs, "recXHS", spec, col)
assert why is None and out[col] == xhs[col] and out["方向"] == xhs["方向"], (why, out)
assert meta == {"from": "recXHS", "overrides": {"方向": "抖音"}}, meta
assert dy["方向"] == "抖音" and col not in dy, "不许改入参"
# 上一条还是抖音(哪怕它已经继承到了正文) → 判不了, 点名
dy_prev = dict(dy, **{col: "上一条抖音继承来的正文"})
_, meta, why = s.inherit_content_from_previous_row(dy, dy_prev, "recDY", spec, col)
assert meta is None and why == "inherit_prev_row_is_same_kind", why
# 没有上一条 / 上一条没正文(空行、名册行) → 点名
assert s.inherit_content_from_previous_row(dy, None, None, spec, col)[2] == "inherit_parent_not_found"
assert s.inherit_content_from_previous_row(dy, {"素人编号": "1002"}, "x", spec, col)[2] == "inherit_parent_not_found"
# 非 when 行 / 自己有正文 → 原样, 不碰
assert s.inherit_content_from_previous_row(xhs, None, None, spec, col) == (xhs, None, None)
assert s.inherit_content_from_previous_row(dict(dy, **{col: "自己有"}), xhs, "r", spec, col)[1] is None
# 没配 spec 的项目 → 完全不动
assert s.inherit_content_from_previous_row(dy, xhs, "r", None, col) == (dy, None, None)
# 主循环里 prev 【每一条】都更新 —— 判的是紧挨着的上一条, 抖音接抖音必须能被看见
src = pathlib.Path("sync_feishu_notes_to_truth_vault.py").read_text(encoding="utf-8")
loop = src.split("for item in all_items:", 1)[1]
assert "prev_raw, prev_id = item.get(\"fields\", {}), feishu_record_id" in loop, "prev 更新没了"
assert "is_when_row" not in loop, "prev 又变成只在非抖音行更新了 —— 抖音接抖音就看不见了"
# 2026-09-04(D-053): 计数收敛到 _count_quarantined(认领过→known_backlog, 否则→errors),
# 两边都算"没处理成"。没认领的照样红 —— 行为由 D-053 那个驱动 main() 的 guard 兜底。
assert 'reason=inh_reason' in src and '_count_quarantined(' in src.split("reason=inh_reason", 1)[1][:400], "判不了必须隔离且走计数"
# 继承后的行: platform 覆写 + 双留痕
assert 'note["platform"] = inherit_spec["platform_override"]' in src
# 只看 D-052 那一段(D-144 的 mark_recovered_body 也写 "content_inherited", 整文件搜会空跑)
d052 = src.split('["_content_inherited_from"] = inherited_meta["from"]', 1)[1][:600]
assert 'flags["content_inherited"] = True' in d052 and 'note["data_quality_flags"] = flags' in d052
print("  ✓ 只看挨不挨着: 上一条小红书→沿用(素人编号无关); 上一条抖音→判不了点名; 空行→点名; 留痕+platform")

print("\n名册行/抖音行继承: all checks passed")
