import tempfile, json
from pathlib import Path
import annotate_essence_pass as a

# 1. build_retry_prompt embeds errors and the prior raw response
orig = "Original prompt"
raw = '{"bad": "json"}'
retry = a.build_retry_prompt(orig, raw, ["err_a", "err_b"])
assert "err_a" in retry and "err_b" in retry and raw in retry
print("  ✓ build_retry_prompt embeds context")

# 2. _annotate_with_retry: validation fails first, succeeds second
calls = []
good_payload = ('{"essence":{"emotional_lever":"焦虑撬动",'
                '"emotional_valence":"negative","emotional_intensity":"high",'
                '"human_truth_archetype":["健康焦虑"],'
                '"trend_dependencies":["平台话术"],"content_format":"情感叙事"},'
                '"audience":{}}')
bad_valence = ('{"essence":{"emotional_lever":"焦虑撬动",'
               '"emotional_valence":"positive","emotional_intensity":"high",'
               '"human_truth_archetype":["健康焦虑"],'
               '"trend_dependencies":["平台话术"],"content_format":"情感叙事"},'
               '"audience":{}}')

a.call_claude = lambda p, m: (calls.append(p), bad_valence if len(calls) == 1 else good_payload)[1]
parsed, errs, _, used_retry = a._annotate_with_retry("test", "fake")
assert parsed is not None and parsed["essence"]["emotional_valence"] == "negative"
assert len(calls) == 2
assert used_retry is True, "used_retry should be True after a retry"
print("  ✓ retry recovers after first-attempt validation failure")

# 3. Both attempts fail → None
calls.clear()
a.call_claude = lambda p, m: (calls.append(p), bad_valence)[1]
parsed, errs, _, used_retry = a._annotate_with_retry("test", "fake")
assert parsed is None
assert used_retry is True
assert any("emotional_lever" in e or "valence" in e for e in errs), errs
print("  ✓ returns None when both attempts fail")

# 4. First attempt returns non-JSON → JSON parse failure → retry succeeds
calls.clear()
a.call_claude = lambda p, m: (calls.append(p), "not json" if len(calls) == 1 else good_payload)[1]
parsed, errs, _, used_retry = a._annotate_with_retry("test", "fake")
assert parsed is not None
assert used_retry is True
print("  ✓ retry recovers from initial JSON parse failure")

# 4b. First attempt succeeds → used_retry False
calls.clear()
a.call_claude = lambda p, m: (calls.append(p), good_payload)[1]
parsed, errs, _, used_retry = a._annotate_with_retry("test", "fake")
assert parsed is not None
assert used_retry is False, "used_retry should be False on a first-shot win"
assert len(calls) == 1
print("  ✓ first-shot success records used_retry=False")

# 5. failed_queue writes valid JSONL
with tempfile.NamedTemporaryFile(delete=False, suffix=".jsonl", mode="w") as f:
    p = Path(f.name)
try:
    a._append_failed_queue(p, {"note_id": "N1"}, "P1", ["e1"], "raw")
    a._append_failed_queue(p, {"note_id": "N2"}, "P1", ["e2"], "raw2")
    lines = p.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 2
    r = json.loads(lines[0])
    assert r["note_id"] == "N1" and "attempted_at" in r
finally:
    p.unlink(missing_ok=True)
print("  ✓ failed_queue writes valid JSONL")
print("\nannotate_essence retry + failed_queue: all 5 checks passed")
