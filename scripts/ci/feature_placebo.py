# 守卫 5 · 占位题: 答案由 note_id 确定地生成; 闸二正式对比的 SQL 里 placebo 过滤还在。
import feature_bank as fb, re, pathlib
bank = fb.load_bank()
a = fb.placebo_answers(bank, "NUC_phase1_rec123")
b = fb.placebo_answers(bank, "NUC_phase1_rec123")
assert a == b and set(a) == {"placebo_rand_1", "placebo_rand_2", "placebo_rand_3"} and set(a.values()) <= {"是", "否"}
# 三道题用不同的盐: 1000 个 id 上不该完全一致
ids = [f"P_{i}" for i in range(1000)]
cols = [[fb.placebo_answer(i, k) for i in ids] for k in (1, 2, 3)]
assert cols[0] != cols[1] != cols[2], "三道占位题用了同一个盐"
share = sum(c == "是" for c in cols[0]) / 1000
assert 0.4 < share < 0.6, f"占位题「是」的比例应约 50%, 实得 {share}"
# 反证: 换成随机数 → 同一 id 两次不同 → 这条断言会红
import random
def bad(note_id, k): return "是" if random.random() < 0.5 else "否"
assert any(bad("x", 1) != bad("x", 1) for _ in range(50)), "反证前提不成立"
# 闸二正式对比 SQL (docs/28 附录 B.3) 必须过滤 placebo
doc = pathlib.Path("../docs/28-content-feature-layer.md").read_text(encoding="utf-8")
b3 = doc[doc.index("### B.3"):doc.index("### B.4")]
assert re.search(r"question_id NOT LIKE 'placebo%'", b3), "附录 B.3 的正式对比 SQL 丢了 placebo 过滤"
# 表情按【可见的一个】算 (codex review on #141): 变体选择符不单独计, ZWJ 串 / 肤色修饰算一个。
# 两颗心原来记 4 个 → emoji_bucket 从 1-3 跳到 >=4, 直接污染闸二的分档。
assert fb.count_emoji("❤️") == 1 and fb.count_emoji("☀️") == 1
assert fb.count_emoji("👨\u200d👩\u200d👧") == 1 and fb.count_emoji("👍🏽") == 1
assert fb.count_emoji("❤️❤️") == 2 and fb.count_emoji("[哭惹R]") == 1
sp_e = fb.build_spans("【标题】t\n【正文】今天好开心❤️❤️ 一家人👨\u200d👩\u200d👧 出门。", mode="markers")
assert fb.code_features(sp_e, [])["emoji_bucket"][0] == "1-3", fb.code_features(sp_e, [])["emoji_bucket"]
# 反证: 把变体选择符也当成独立表情 → 同一段落会被分到 >=4
import re as _re
naive = _re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")
assert len(naive.findall("今天好开心❤️❤️ 一家人👨\u200d👩\u200d👧 出门。")) >= 4
print("  ✓ 守卫 5: 占位题按 note_id 确定生成、三道盐不同、约半数「是」; B.3 仍过滤 placebo")
