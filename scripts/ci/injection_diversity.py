# Diversity filter must:
#   1. Prefer first-occurrence of each lever (top-score wins per lever)
#   2. Fill remaining slots by score order if max_n not yet reached
#   3. Degrade gracefully to plain top-N when essence unannotated
#   4. Handle fewer-than-cap candidates without error
import sync_truth_vault_baokuan_to_autowriter_items as s

# Case A: 7 candidates, 3 distinct levers (焦虑/造梦/共鸣), max 5
# Expected: n1(焦虑) n3(造梦) n5(共鸣) n2(焦虑) n4(焦虑)
# n6/n7 don't make it (lever already saturated and quota full)
A = [
    {"note_id": "n1", "emotional_lever": "焦虑撬动", "injection_score": 1.9},
    {"note_id": "n2", "emotional_lever": "焦虑撬动", "injection_score": 1.8},
    {"note_id": "n3", "emotional_lever": "造梦投射", "injection_score": 1.7},
    {"note_id": "n4", "emotional_lever": "焦虑撬动", "injection_score": 1.6},
    {"note_id": "n5", "emotional_lever": "共鸣释放", "injection_score": 1.5},
    {"note_id": "n6", "emotional_lever": "焦虑撬动", "injection_score": 1.4},
    {"note_id": "n7", "emotional_lever": "造梦投射", "injection_score": 1.3},
]
got = [c["note_id"] for c in s.apply_diversity_filter(A, max_n=5, min_levers=3)]
assert got == ["n1", "n3", "n5", "n2", "n4"], got
print("  ✓ diverse pool: 3 distinct levers picked first, then fill by score")

# Case B: essence unannotated everywhere → plain top-N by score
B = [{"note_id": f"u{i}", "emotional_lever": None,
      "injection_score": 2.0 - i*0.1} for i in range(8)]
got = [c["note_id"] for c in s.apply_diversity_filter(B, max_n=5)]
assert got == ["u0", "u1", "u2", "u3", "u4"], got
print("  ✓ unannotated essence: clean degrade to score-DESC top N")

# Case C: dominant single lever — should still pick all from same lever
# rather than refuse to sync. Diversity is advisory, not blocking.
C = [{"note_id": f"d{i}", "emotional_lever": "焦虑撬动",
      "injection_score": 2.0 - i*0.1} for i in range(6)]
got = [c["note_id"] for c in s.apply_diversity_filter(C, max_n=5, min_levers=3)]
assert got == ["d0", "d1", "d2", "d3", "d4"], got
print("  ✓ saturated lever pool: doesn't refuse to sync (advisory only)")

# Case D: fewer candidates than cap
D = [{"note_id": "x1", "emotional_lever": "焦虑撬动", "injection_score": 1.5},
     {"note_id": "x2", "emotional_lever": "造梦投射", "injection_score": 1.0}]
got = s.apply_diversity_filter(D, max_n=5)
assert len(got) == 2 and {c["note_id"] for c in got} == {"x1", "x2"}
print("  ✓ handles fewer candidates than cap (no padding, no error)")

# Case E: empty
assert s.apply_diversity_filter([], max_n=5) == []
print("  ✓ empty input → empty output")
print("\napply_diversity_filter: 5/5 cases passed")
