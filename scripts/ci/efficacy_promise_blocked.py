# 守卫 7 · efficacy_promise 永不出现在下发给写作台的规律列表里 (docs/28 §4.2, D-065 续 第 1 条)。
import feature_bank as fb
bank = fb.load_bank()
q = fb.question_index(bank)["efficacy_promise"]
assert str(q.get("aw_instruction")).strip().lower() == "never", "问题库里 efficacy_promise 的 aw_instruction 必须是 never"
BV = bank["bank_version"]
def row(qid, answer, status="validated", hyp="+", ver=None, bank_version=BV, summary="s"):
    q = fb.question_index(bank).get(qid)
    return {"question_id": qid, "answer": answer, "status": status, "hypothesis": hyp,
            "question_version": ver if ver is not None else (q["version"] if q else 1),
            "bank_version": bank_version, "summary": summary}
rows = [
    row("efficacy_promise", "是", hyp="?"),          # 反证输入: 标成 validated 也不许下发
    row("has_specific_time", "是", summary="5 个项目 4 个同向"),
    row("ending_asks_reader", "是", status="no_signal"),
    row("calls_out_reader_group", "是", hyp="?", summary="新发现"),
    row("placebo_rand_1", "是", hyp="0"),            # 不是模型题, 也不该下发
]
out = fb.instructions_for_desk(bank, rows)
ids = [o["question_id"] for o in out]
assert "efficacy_promise" not in ids, ids
assert ids == ["has_specific_time", "calls_out_reader_group"], ids
assert out[0]["instruction"] == "写清一个具体的时间点或时长。" and out[0]["needs_owner_review"] is False
assert out[1]["needs_owner_review"] is True, "方向为 ? 的新发现要标 owner 看过再下发"

# 版本对得上才下发 (codex review on #141): 旧版本的结论不许套到改过的题上; 缺字段 fail-closed
assert not fb.instructions_for_desk(bank, [row("has_specific_time", "是", ver=99)]), "旧 question_version 不该下发"
assert not fb.instructions_for_desk(bank, [row("has_specific_time", "是", bank_version="fq-v0.0")]), "别的 bank_version 不该下发"
stale = {"question_id": "has_specific_time", "answer": "是", "status": "validated", "hypothesis": "+"}
assert not fb.instructions_for_desk(bank, [stale]), "缺版本字段时应当 fail-closed"

# choice 题按【取值】下发 (codex review on #141): opening_type 那句只对「具体事件」成立
got = fb.instructions_for_desk(bank, [row("opening_type", "具体事件")])
assert [o["answer"] for o in got] == ["具体事件"] and "具体事" in got[0]["instruction"], got
for v in ("提问", "数据事实", "感叹情绪"):
    assert not fb.instructions_for_desk(bank, [row("opening_type", v)]), f"{v} 过闸也不该发「写具体事件」那句"
# product_role 没声明 aw_instruction_values → 任何取值过闸都不自动下发
for v in ("只暗示", "主角", "未出现"):
    assert not fb.instructions_for_desk(bank, [row("product_role", v)]), v
# bool 题只认「是」
assert not fb.instructions_for_desk(bank, [row("has_specific_time", "否")]), "验证「否」不该发「是」那句指令"
# 反证: 去掉取值过滤 → 提问 也会拿到「写具体事件」那句
import copy as _c
b2 = _c.deepcopy(bank); next(x for x in b2["questions"] if x["id"] == "opening_type")["aw_instruction_values"] = ["具体事件", "提问"]
assert fb.instructions_for_desk(b2, [row("opening_type", "提问")]), "反证前提不成立"
# 反证: 把 efficacy_promise 的 never 改掉 → 它就会出现 → 断言 1 会红
import copy
b = copy.deepcopy(bank); next(x for x in b["questions"] if x["id"] == "efficacy_promise")["aw_instruction"] = "多写效果承诺"
assert "efficacy_promise" in [o["question_id"] for o in fb.instructions_for_desk(b, rows)], "反证前提不成立"
print("  ✓ 守卫 7: validated 的 efficacy_promise 不下发; no_signal 不下发; 方向 ? 标 owner review")
