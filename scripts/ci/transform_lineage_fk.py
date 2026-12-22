# R-031: autowriter "AI 写→人审→发布→飞书回收" 闭环的 6 个 lineage 列必须:
#   (a) 不触发 D-021 整行 quarantine (列已全局声明);
#   (b) 两个 UUID 列提升进 notes 的 FK 列 source_autowriter_item_id/_version_id
#       (这俩填了 v_model_comparison 才 JOIN 得到 autowriter.versions);
#   (c) 其余 4 列留 raw_extra 留痕。
# 没有这条, 飞书表加 lineage 列会让【每一行】被 quarantine、拖垮 ingestion。
import sync_feishu_notes_to_truth_vault as s

mapping = {
    "project_id": "TEST_LIN", "platform": "xiaohongshu",
    "field_mapping": {"文案": "raw_content"},
    "project_specific_fields_to_raw_extra": [],
}

# Case A: 全 6 列在 (item/version 是飞书富文本 list[dict], 其余 str/日期 epoch)
raw_a = {
    "文案": "内容",
    "_source_autowriter_item_id": [{"text": "11111111-1111-1111-1111-111111111111"}],
    "_source_autowriter_version_id": "22222222-2222-2222-2222-222222222222",
    "_source_autowriter_project_id": "proj-uuid",
    "_source_autowriter_batch_id": "batch-uuid",
    "_ai_engine": "claude-sonnet-4-6",
    "_exported_at": 1733300000000,
}
note_a, _, undeclared_a = s.transform_row(mapping, "recA", raw_a)
assert note_a["source_autowriter_item_id"] == "11111111-1111-1111-1111-111111111111", note_a.get("source_autowriter_item_id")
assert note_a["source_autowriter_version_id"] == "22222222-2222-2222-2222-222222222222", note_a.get("source_autowriter_version_id")
assert note_a["raw_extra"]["_ai_engine"] == "claude-sonnet-4-6"
assert note_a["raw_extra"]["_source_autowriter_project_id"] == "proj-uuid"
assert undeclared_a == [], ("lineage 列不应进 quarantine", undeclared_a)
print("  ✓ 6 lineage 列: 2 UUID 提升进 FK 列, 4 列进 raw_extra, 0 quarantine")

# Case B: 无 lineage 列 → 不写 FK、不崩 (老项目不受影响)
note_b, _, undeclared_b = s.transform_row(mapping, "recB", {"文案": "内容"})
assert "source_autowriter_item_id" not in note_b
assert undeclared_b == []
print("  ✓ 无 lineage 列时不写 FK、老项目零影响")

# Case C: lineage 列在但空 (None/空串) → 不写 FK 列 (避免空 UUID 撞列类型)
note_c, _, _ = s.transform_row(
    mapping, "recC",
    {"文案": "内容", "_source_autowriter_item_id": "", "_source_autowriter_version_id": None},
)
assert "source_autowriter_item_id" not in note_c, note_c.get("source_autowriter_item_id")
assert "source_autowriter_version_id" not in note_c
print("  ✓ 空 lineage 值不写 FK 列")

# Case D: 真正未声明的列仍照常 quarantine (没把声明闸门开太大)
_, _, undeclared_d = s.transform_row(mapping, "recD", {"文案": "内容", "某个没声明的列": "x"})
assert undeclared_d == ["某个没声明的列"], undeclared_d
print("  ✓ 真正未声明列仍照常 quarantine")

print("\ntransform_row lineage FK (R-031): all 4 checks passed")
