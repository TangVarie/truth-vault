# 守卫 3 · 证据硬闸 + 闭集 + 截断 (docs/28 §5.3): 断 validate_answers 的行为。
import feature_bank as fb
bank = fb.load_bank()
sp = fb.build_spans("【标题】戒烟第几天最难熬？\n【正文】上周三凌晨两点在公司茶水间饿醒。我妈：你身上什么味儿？", mode="markers")
qids = ["has_specific_time", "has_specific_place", "has_direct_quote", "has_body_sensation"]
def ans(**kv):
    return {"answers": [{"id": k, "answer": v[0], "evidence": v[1]} for k, v in kv.items()]}
r = fb.validate_answers(bank, qids, ans(
    has_specific_time=("是", "凌晨 两点"),            # 去空白后是原文子串 → 合法
    has_specific_place=("是", "在楼下便利店"),        # 不是原文 → evidence_not_found
    has_direct_quote=("也许", ""),                     # 闭集外 → out_of_vocab
    has_body_sensation=("是", ""),                     # 答是没证据 → evidence_not_found
), sp)
assert r["has_specific_time"]["answer"] == "是" and r["has_specific_time"]["invalid_reason"] is None
assert r["has_specific_place"]["answer"] is None and r["has_specific_place"]["invalid_reason"] == fb.INVALID_EVIDENCE_NOT_FOUND
assert r["has_direct_quote"]["answer"] is None and r["has_direct_quote"]["invalid_reason"] == fb.INVALID_OUT_OF_VOCAB
assert r["has_body_sensation"]["invalid_reason"] == fb.INVALID_EVIDENCE_NOT_FOUND
# 缺题 → missing; 「否」不用证据
r = fb.validate_answers(bank, qids, ans(has_specific_time=("否", "")), sp)
assert r["has_specific_time"]["answer"] == "否" and r["has_specific_place"]["invalid_reason"] == fb.INVALID_MISSING
# 证据超 30 字 → evidence_too_long
long_ev = "上周三凌晨两点在公司茶水间饿醒。我妈：你身上什么味儿？"
assert len(long_ev.replace("。", "").replace("：", "").replace("？", "")) > 20
sp2 = fb.build_spans("【标题】t\n【正文】" + long_ev + "还有很长的一段话补足三十个字以上再补足再补足再补足。", mode="markers")
r = fb.validate_answers(bank, ["has_specific_time"], ans(has_specific_time=("是", long_ev + "还有很长的一段话补足三十个字")), sp2)
assert r["has_specific_time"]["invalid_reason"] == fb.INVALID_EVIDENCE_TOO_LONG, r
# choice 题: product_role 选 未出现 免证据; 选 主角 要证据
r = fb.validate_answers(bank, ["product_role"], ans(product_role=("未出现", "")), sp)
assert r["product_role"]["answer"] == "未出现"
r = fb.validate_answers(bank, ["product_role"], ans(product_role=("主角", "")), sp)
assert r["product_role"]["invalid_reason"] == fb.INVALID_EVIDENCE_NOT_FOUND
# opening_type 不需要证据
r = fb.validate_answers(bank, ["opening_type"], ans(opening_type=("具体事件", "")), sp)
assert r["opening_type"]["answer"] == "具体事件"
# 截断: body/full 的「否」记 span_truncated, 「是」照常; last_para 的否不受影响
sp3 = fb.build_spans("【标题】t\n【正文】" + "凌晨两点。" * 400, mode="markers")
assert sp3["_truncated"]
r = fb.validate_answers(bank, ["has_specific_place", "has_specific_time", "ending_asks_reader"], ans(
    has_specific_place=("否", ""), has_specific_time=("是", "凌晨两点"), ending_asks_reader=("否", "")), sp3)
assert r["has_specific_place"]["invalid_reason"] == fb.INVALID_SPAN_TRUNCATED and r["has_specific_place"]["answer"] is None
assert r["has_specific_time"]["answer"] == "是" and r["ending_asks_reader"]["answer"] == "否"
# 反证: 去掉子串校验 (把 _norm 变成永远匹配) → 假证据被放行 → 这条断言必须能抓住
orig = fb._norm
fb._norm = lambda s: "x"     # 常量: 任何证据都"是"任何原文的子串 = 没有子串校验
try:
    r = fb.validate_answers(bank, ["has_specific_place"], ans(has_specific_place=("是", "在楼下便利店")), sp)
    assert r["has_specific_place"]["answer"] == "是", "反证前提: 去掉子串校验后假证据会被放行"
finally:
    fb._norm = orig
r = fb.validate_answers(bank, ["has_specific_place"], ans(has_specific_place=("是", "在楼下便利店")), sp)
assert r["has_specific_place"]["answer"] is None, "恢复后必须重新拦住"
# 结尾那一段必须来自【没截断】的正文 (codex review on #141): 否则模型对着中段答 ending_asks_reader,
# 而 last_para 不在 TRUNCATABLE_SPANS 里, 这种答案还会被判成有效。
tail = "结尾问一句：你们呢？"
sp4 = fb.build_spans("【标题】t\n【正文】开头。\n\n" + "中段很长。" * 400 + "\n\n" + tail, mode="markers")
assert sp4["_truncated"] and tail in sp4["last_para"], sp4["last_para"][:40]
r = fb.validate_answers(bank, ["ending_asks_reader"], ans(ending_asks_reader=("是", "你们呢？")), sp4)
assert r["ending_asks_reader"]["answer"] == "是", r
# 反证: 从截断后的正文取 → 真结尾不在里面, 证据校验会把它判成 evidence_not_found
sp_bad = dict(sp4, last_para=fb.last_paragraph(sp4["body"]))
assert tail not in sp_bad["last_para"]
r = fb.validate_answers(bank, ["ending_asks_reader"], ans(ending_asks_reader=("是", "你们呢？")), sp_bad)
assert r["ending_asks_reader"]["invalid_reason"] == fb.INVALID_EVIDENCE_NOT_FOUND
print("  ✓ 守卫 3: 证据子串 / 超长 / 闭集 / 缺题 / 免证据选项 / 截断的否; 反证(去掉子串校验)会放行假证据")
