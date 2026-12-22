import annotate_essence_pass as a
# Sanity: vocab sets are non-empty + match expected sizes from
# docs/05-controlled-vocab.md v0.2.
assert len(a.EMOTIONAL_LEVERS) == 12, f"levers: {len(a.EMOTIONAL_LEVERS)}"
assert len(a.HUMAN_TRUTH_ARCHETYPES) == 19, f"archetypes: {len(a.HUMAN_TRUTH_ARCHETYPES)}"
assert len(a.TREND_DEPENDENCIES) == 10, f"deps: {len(a.TREND_DEPENDENCIES)}"
assert len(a.CONTENT_FORMATS) == 8, f"formats: {len(a.CONTENT_FORMATS)}"

# Negative case: lever / valence mismatch
bad = {"essence": {
    "emotional_lever": "焦虑撬动", "emotional_valence": "positive",
    "emotional_intensity": "high",
    "human_truth_archetype": ["健康焦虑"],
    "trend_dependencies": ["通用"],
    "content_format": "情感叙事",
}}
errs = a.validate_essence(bad)
assert any("negative but valence=positive" in e for e in errs), errs

# Negative case: 通用 must be exclusive
bad2 = {"essence": {
    "emotional_lever": "焦虑撬动", "emotional_valence": "negative",
    "emotional_intensity": "high",
    "human_truth_archetype": ["健康焦虑"],
    "trend_dependencies": ["通用", "当代流行词"],
    "content_format": "情感叙事",
}}
errs = a.validate_essence(bad2)
assert any("通用" in e for e in errs), errs

# Positive case: clean valid record
good = {"essence": {
    "emotional_lever": "焦虑撬动", "emotional_valence": "negative",
    "emotional_intensity": "high",
    "human_truth_archetype": ["健康焦虑", "育儿焦虑"],
    "trend_dependencies": ["平台话术"],
    "content_format": "情感叙事",
}}
assert a.validate_essence(good) == [], a.validate_essence(good)
print("vocab validator self-check OK")
