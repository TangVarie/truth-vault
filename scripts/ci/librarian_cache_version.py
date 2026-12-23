# TV-03: library_version 原来只有 (候选数, max curated_at, 月份)。50 张换 1 张、
#   且被换掉的不是最新那张时, 三项全不变 → 缓存键不变 → 已退出候选的旧卡
#   继续被返回且不重新选。评测方隔离复现确认过。
# TV-05: 策展 select 没取 synthetic, 策展模型看不见"指标是不是假的"
#   (馆员的 fetch_candidates 一直取了 —— 同一个证据边界两头不一致)。
import sys, inspect
sys.path.insert(0, "scripts")
from librarian.core import library_version
import curate_flywheel_lessons as cur

base = [{"source_note_id": f"n{i}", "curated_at": "2026-09-01"} for i in range(50)]
swap = base[:-1] + [{"source_note_id": "n999", "curated_at": "2026-09-01"}]
assert len(base) == len(swap), "前提: 候选数不变"
assert max(c["curated_at"] for c in base) == max(c["curated_at"] for c in swap), "前提: 最大 curated_at 不变"
assert library_version(base) != library_version(swap), \
    "候选数与最大时间都不变时换 1 张卡, 版本必须变 —— 否则旧缓存继续供不合格结果 (TV-03)"
assert library_version(base) == library_version(list(reversed(base))), \
    "候选顺序抖动不该换版本, 否则 rank_score 连续重排会把缓存命中率打光"

assert '"synthetic"' in inspect.getsource(cur.fetch_uncurated_cards), \
    "策展 select 必须含 synthetic (TV-05)"
real = cur.build_curator_prompt({"tier": "爆", "raw_excerpt": "x", "synthetic": False})
fake = cur.build_curator_prompt({"tier": "爆", "raw_excerpt": "x", "synthetic": True})
assert "不可信" in fake, "synthetic 卡必须明确告诉策展模型指标不可信 (TV-05)"
assert "不可信" not in real, real[:200]
# ⚠️ false 那一侧【不能】断言"指标为真实回收数据"(codex review P2):
#    synthetic 是三态压成两态 —— true / 显式 false / 压根没判过, 而视图的
#    COALESCE(...,'false') 把第三种也变成 false。生产实测 332 张卡里 189 张
#    (57%) data_quality_flags 整个为 NULL, 旧文案等于对一多半的卡断言了
#    一件我们根本没核过的事。
for txt in (real, cur.build_curator_prompt({"tier": "爆", "raw_excerpt": "x"})):
    assert "真实回收数据" not in txt, \
        f"没被标假 ≠ 已核验为真, 不得对策展模型这么说: {txt[:200]}"
    assert "未经逐条核验" in txt, txt[:200]
ref = cur.build_curator_prompt({"tier": "参考", "raw_excerpt": "x", "synthetic": False})
assert "人工挑" in ref, "参考是人工挑的, 不是数据达标进来的, 得说清楚"
print("TV-03 / TV-05: all checks passed")
