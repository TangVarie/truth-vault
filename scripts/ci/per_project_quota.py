# Per-project quota: each aw_project should get its own diversity
# pass + cap; high-volume projects must not starve low-volume ones.
# The selection logic lives in main(), but the pure-Python grouping
# + per-project filter is what matters; we replicate the bucket
# step here to verify.
import sync_truth_vault_baokuan_to_autowriter_items as s

# 3 projects, very uneven volumes; project A has all top scores
candidates = []
for i in range(20):  # A: 20 candidates, scores 2.0..0.1
    candidates.append({
        "note_id": f"a{i}", "aw_project_id": "A",
        "emotional_lever": ["焦虑", "造梦", "共鸣"][i % 3],
        "injection_score": 2.0 - i*0.1,
    })
for i in range(3):   # B: 3 candidates, lower scores
    candidates.append({
        "note_id": f"b{i}", "aw_project_id": "B",
        "emotional_lever": ["焦虑", "造梦"][i % 2],
        "injection_score": 0.9 - i*0.1,
    })
for i in range(1):   # C: 1 candidate
    candidates.append({
        "note_id": f"c{i}", "aw_project_id": "C",
        "emotional_lever": "焦虑",
        "injection_score": 0.85,
    })

# Simulate main()'s per-project bucketing + per-project diversity
by_project = {}
for c in candidates:
    by_project.setdefault(c["aw_project_id"], []).append(c)
selected = []
for proj, pool in by_project.items():
    pool.sort(key=lambda r: r["injection_score"], reverse=True)
    picks = s.apply_diversity_filter(pool, max_n=5)
    selected.extend(picks)

# Old global-cap would have given: 5 from A only (since A has all
# the top scores). New per-project gives: 5 from A + 3 from B + 1 from C = 9
picked_per_project = {}
for c in selected:
    picked_per_project[c["aw_project_id"]] = picked_per_project.get(c["aw_project_id"], 0) + 1
assert picked_per_project == {"A": 5, "B": 3, "C": 1}, picked_per_project
print(f"  ✓ per-project picks: {picked_per_project} (no starvation)")

# Each project's picks must respect diversity (when possible)
a_picks = [c for c in selected if c["aw_project_id"] == "A"]
a_levers = {c["emotional_lever"] for c in a_picks}
assert a_levers == {"焦虑", "造梦", "共鸣"}, a_levers
print(f"  ✓ project A's 5 picks cover all 3 levers ({a_levers})")

# Global cap round-robin: cap=4 should bring it down fairly
# (e.g., 2 from A, 1 from B, 1 from C, NOT 4 from A and 0 elsewhere)
# Replicating the round-robin logic from main()
GLOBAL_CAP = 4
selected_ids = {c["note_id"] for c in selected}
per_proj_queues = [
    [c for c in sorted(by_project[p], key=lambda r: r["injection_score"], reverse=True)
     if c["note_id"] in selected_ids]
    for p in by_project
]
rr = []
idx = 0
while len(rr) < GLOBAL_CAP:
    advanced = False
    for q in per_proj_queues:
        if idx < len(q) and len(rr) < GLOBAL_CAP:
            rr.append(q[idx])
            advanced = True
    if not advanced:
        break
    idx += 1
rr_per_proj = {}
for c in rr:
    rr_per_proj[c["aw_project_id"]] = rr_per_proj.get(c["aw_project_id"], 0) + 1
# Round-robin order: A0, B0, C0, A1 → {A:2, B:1, C:1}
assert rr_per_proj == {"A": 2, "B": 1, "C": 1}, rr_per_proj
print(f"  ✓ global cap round-robin: {rr_per_proj} (fair across projects)")
print("\nper-project quota: 3/3 cases passed")
