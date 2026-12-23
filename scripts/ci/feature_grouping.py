# 守卫 4 · 分组: 一次调用只出现一个组的题, 且 ≤ 4 (docs/28 §5.3 防晕轮)。
import feature_bank as fb
bank = fb.load_bank()
sp = fb.build_spans("【标题】戒烟第几天最难熬？\n【正文】上周三凌晨两点在公司茶水间饿醒。我妈：你身上什么味儿？", mode="markers")
groups = fb.plan_calls(bank)
assert len(groups) == 6 and sum(len(g) for g in groups) == 20
for g in groups:
    call = fb.render_call(bank, g, sp)
    assert set(call["question_ids"]) <= set(g)
# 反证: 把两个组合并成一次调用 → ValueError
try:
    fb.render_call(bank, bank["call_groups"]["G1_opening"] + bank["call_groups"]["G3_engagement"], sp)
    raise SystemExit("两组合并成一次调用没被拒")
except ValueError as e:
    assert "只能问一个组" in str(e)
# 反证: 同组塞第 5 题 (先改组归属让它同组, 再超 4) → ValueError
import copy
b = copy.deepcopy(bank); b["call_groups"]["G2_specificity"].append("turning_point")
next(q for q in b["questions"] if q["id"] == "turning_point")["group"] = "G2_specificity"
try:
    fb.render_call(b, b["call_groups"]["G2_specificity"], sp); raise SystemExit("5 题一组没被拒")
except ValueError as e:
    assert "最多" in str(e)
# 单问模式: 20 次调用, 每次 1 题
assert [len(g) for g in fb.plan_calls(bank, single=True)] == [1] * 20
# 真实编排也不许混组: annotate_note 走 plan_calls, 每次 render_call 都会断言
print("  ✓ 守卫 4: 6 组 / 20 题, 混组与超 4 题都被拒; 单问模式 20 次")
