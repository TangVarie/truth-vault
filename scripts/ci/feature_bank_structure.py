# 守卫 1 · 问题库结构 (docs/28 附录 E #1)。断的是 validate_bank 的行为, 反证靠改坏一份副本。
import copy, sys
import feature_bank as fb
bank = fb.load_bank()
errs = fb.validate_bank(bank)
assert not errs, f"问题库不合法: {errs}"
assert len(fb.llm_questions(bank)) == 20 and len(bank["code_features"]) == 8 and len(bank["placebo"]) == 3
assert all(len(m) <= fb.MAX_GROUP_SIZE for m in bank["call_groups"].values())
# 反证 ①: 删掉一题的组归属 → 必须红
b = copy.deepcopy(bank); b["call_groups"]["G2_specificity"].remove("has_specific_time")
assert any("has_specific_time" in e and "只在一个 call_group" in e for e in fb.validate_bank(b)), "删掉组归属没被抓住"
# 反证 ②: 改一个选项名 → choice 题 hypothesis 键对不上 → 红
b = copy.deepcopy(bank); q = next(x for x in b["questions"] if x["id"] == "product_role"); q["options"][0]["value"] = "主角儿"
assert any("product_role" in e and "hypothesis" in e for e in fb.validate_bank(b)), "改选项名没被抓住"
# 反证 ③: 组超 4 题 → 红
b = copy.deepcopy(bank); b["call_groups"]["G2_specificity"].append("turning_point")
assert any("超过" in e for e in fb.validate_bank(b))
# 反证 ④: 冻结后 sha 不符 → 红; 冻结没记 sha → 红
b = copy.deepcopy(bank); b["status"] = "frozen"; b["frozen_sha256"] = "0" * 64
assert any("frozen_sha256 不符" in e for e in fb.validate_bank(b))
b = copy.deepcopy(bank); b["status"] = "frozen"; b.pop("frozen_sha256", None)   # 题库 D-105 起真冻结了, 先摘掉记的 sha 再造这个反证
assert any("没记 frozen_sha256" in e for e in fb.validate_bank(b))
# ④b 冻结这一步必须【算得出来】(codex review on #141 P1): digest 剔掉 frozen_sha256 那一行再算,
# 所以把算出来的值写回文件之后, 校验仍然通过。直接 hash 整个文件是自指的, 这段会红。
import pathlib, tempfile
raw = pathlib.Path(fb.BANK_PATH).read_bytes()
digest = fb.bank_digest(raw)
# 冻结要求每题都有闸一裁决 (D-103): 把 pending 全换成 pass; 这些行不进 digest, 所以 ④c 照样成立。
# 先剔掉文件里已有的 status / frozen_sha256 两行再补 (题库 D-105 起本来就是 frozen, 不剔会出重复键)
frozen = (fb._META_LINES.sub(b"", raw).replace(b"gate1_status: pending", b"gate1_status: pass")
          + b"status: frozen\n" + f"frozen_sha256: {digest}\n".encode())
with tempfile.NamedTemporaryFile("wb", suffix=".yaml", delete=False) as f:
    f.write(frozen); tmp = f.name
fb2 = fb.load_bank(tmp)
assert fb2["status"] == "frozen" and fb2["_sha256"] == digest, (fb2["status"], fb2["_sha256"][:8], digest[:8])
assert not fb.validate_bank(fb2), f"冻结之后问题库应当仍然合法, 实得 {fb.validate_bank(fb2)}"
# 反证: 用整文件 hash 当 frozen_sha256 → 必须红 (那正是算不出来的那种写法)
import hashlib
bad = dict(fb2, frozen_sha256=hashlib.sha256(frozen).hexdigest())
assert any("frozen_sha256 不符" in e for e in fb.validate_bank(bad))
# ④c 冻结前后落库的 bank_sha256 不变 —— 否则「冻结」这个动作本身会把答案分成两批
assert fb.load_bank()["_sha256"] == fb2["_sha256"]
# 反证 ⑦ (审计 B-17, D-103): 冻结的题库带着没裁的题 → 红; 取值不在闭集 → 红; 裁决本身不动 digest (④c 同一条理由)
b = copy.deepcopy(fb2); b["questions"][0]["gate1_status"] = "pending"
assert any("gate1_status 还是 pending" in e for e in fb.validate_bank(b)), "冻结带 pending 没被抓住"
b = copy.deepcopy(bank); b["questions"][0]["gate1_status"] = "maybe"
assert any("gate1_status=" in e for e in fb.validate_bank(b)), "gate1_status 不在闭集没被抓住"
assert fb.bank_digest(raw.replace(b"gate1_status: pending", b"gate1_status: fail").replace(b"gate1_status: pass", b"gate1_status: fail")) == digest, "裁一道题不该换 digest"
# 反证 ⑥: choice 题的 aw_instruction_values 必须在选项里; bool 题不许有
b = copy.deepcopy(bank); next(x for x in b["questions"] if x["id"] == "opening_type")["aw_instruction_values"] = ["不存在的选项"]
assert any("不在选项里" in e for e in fb.validate_bank(b))
b = copy.deepcopy(bank); next(x for x in b["questions"] if x["id"] == "has_specific_time")["aw_instruction_values"] = ["是"]
assert any("只用于 choice 题" in e for e in fb.validate_bank(b))
# 反证 ⑤: 占位题 hypothesis 不是 0 → 红
b = copy.deepcopy(bank); b["placebo"][0]["hypothesis"] = "+"
assert any("占位题" in e for e in fb.validate_bank(b))
print("  ✓ 守卫 1: 问题库 20/8/3, 组 ≤ 4; 冻结算得出来; 每条反证都变红")
