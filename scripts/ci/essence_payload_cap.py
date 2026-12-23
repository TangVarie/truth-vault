# Regression: validate_essence only checks closed-set vocab membership;
# inferred_audience_profile is free-form JSONB. A runaway LLM response
# (esp. under output-truncation edge cases) could yield a multi-MB
# payload that index-bloats every later SELECT. Hard cap pre-write.
import annotate_essence_pass as a

good_essence = {
    "emotional_lever": "焦虑撬动",
    "emotional_valence": "negative",
    "emotional_intensity": "high",
    "human_truth_archetype": ["健康焦虑"],
    "trend_dependencies": ["平台话术"],
    "content_format": "情感叙事",
}

# 1. Oversized audience profile → RuntimeError
parsed_huge = {
    "essence": good_essence,
    "audience": {"runaway": "x" * 200_000},
}
try:
    a.write_essence_back(None, "N1", "fake", parsed_huge, None, dry_run=True)
    raise AssertionError("oversized payload should have been rejected")
except RuntimeError as exc:
    assert "100000 cap" in str(exc) or "100000 bytes" in str(exc), exc
    print("  ✓ 200KB audience profile rejected with byte count")

# 2. Normal-size payload passes the cap (dry_run avoids DB call)
parsed_normal = {
    "essence": good_essence,
    "audience": {"primary_pain": "短句", "primary_aspiration": "更短"},
}
a.write_essence_back(None, "N2", "fake", parsed_normal, None, dry_run=True)
print("  ✓ normal payload accepted under cap")

print("\npayload size cap: 2/2 checks passed")
