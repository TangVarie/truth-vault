# 守卫 2 · Mode A 防泄漏 (docs/28 §5.2, D-028): 渲染出的提示词没有表现类占位符 / 关键词。
import copy
import feature_bank as fb
bank = fb.load_bank()
spans = fb.build_spans("【标题】戒烟第几天最难熬？\n【正文】上周三凌晨两点在公司茶水间饿醒。我妈：你身上什么味儿？\n你们戒烟第几天了？", mode="markers")
for qids in fb.plan_calls(bank):
    call = fb.render_call(bank, qids, spans)     # 内部 hygiene_check
    assert call["question_ids"], qids
    for kw in fb.PERFORMANCE_KEYWORDS:
        assert kw not in call["system"], (qids, kw)
    for ph in fb.TEMPLATE_LEAK_PLACEHOLDERS:
        assert ph not in call["system"] and ph not in call["user"], (qids, ph)
    # 只放本组用得到的段 (docs/28 §5.4): 没用到的段不该出现在 user 里
    for s, label in fb.SPAN_LABELS.items():
        assert (f"【{label}】" in call["user"]) == (s in call["spans_used"]), (qids, s)
# 反证: 往题目文本里塞「互动数」→ 渲染必须 AssertionError
b = copy.deepcopy(bank); q = next(x for x in b["questions"] if x["id"] == "has_specific_time"); q["ask"] += "（互动数高的那种）"
try:
    fb.render_call(b, ["has_specific_time", "has_specific_place"], spans); raise SystemExit("塞了 互动数 没被抓住")
except AssertionError as e:
    assert "互动数" in str(e)
# 反证: 模板出现 {tier} 占位符 → 红
orig = fb.SYSTEM_TEMPLATE
try:
    fb.SYSTEM_TEMPLATE = orig + "\n{tier}"
    try:
        fb.render_call(bank, ["has_specific_time"], spans); raise SystemExit("{tier} 占位符没被抓住")
    except (AssertionError, KeyError):
        pass
finally:
    fb.SYSTEM_TEMPLATE = orig
print("  ✓ 守卫 2: 六组提示词无表现类关键词/占位符, 只带本组用到的段; 两条反证都红")
