"""check_eval_provenance.py —— 原 ci.yml python job「评价来源不得伪造成人工 (TV-01)」的内联块, 逐字搬出 (ci.yml 体积闸 G6)。

    cd scripts && python check_eval_provenance.py

只搬不改: 标记行以下与 2ba9c5b 的 heredoc 正文逐字相同; ci.yml 那一步的 name / working-directory 不变。
"""
# ── 以下逐字搬自 ci.yml「评价来源不得伪造成人工 (TV-01)」的内联块 (2ba9c5b), 一字未改 (D-075 / G6) ──
# 2026-09-17 外部评测 TV-01 (P1): 旧实现把【所有】AW 决策一律写成
# evaluator_type='human', evaluator_id=item.user_id(稿件作者)。
# AW 的 autowriter.items 早有 decision_source/reviewer_id/decided_at, 一个没读。
# 生产核过: 598 条评价全是 human, 而对应 item 的 decision_source 全为 NULL ——
# "机器判定被洗成人工"还没真发生, 但 AW 一开始写那列就会静默发生。
import sys as _sys
import sync_autowriter_decisions_to_prepublish as m

# ① 来源 → 身份映射。'不认识就不猜', 绝不默认成人工。
cases = [
    ({"decision_source": "human", "reviewer_id": "rev-1", "user_id": "author-1"}, ("human", "rev-1")),
    ({"decision_source": "human", "reviewer_id": None, "user_id": "author-1"}, ("human", None)),
    ({"decision_source": "auto_dedup", "user_id": "author-1"}, ("rule_based", "auto_dedup")),
    ({"decision_source": "auto_hard_rule", "user_id": "a"}, ("rule_based", "auto_hard_rule")),
    ({"decision_source": "system", "user_id": "a"}, ("rule_based", "system")),
    ({"decision_source": None, "user_id": "author-1"}, ("unverified", None)),
    ({"decision_source": "", "user_id": "author-1"}, ("unverified", None)),
    ({"decision_source": "   ", "user_id": "author-1"}, ("unverified", None)),
    ({"decision_source": "brand_new_source_2027", "user_id": "a"}, ("unverified", "brand_new_source_2027")),
    ({"user_id": "author-1"}, ("unverified", None)),
    # D-102 (审计 A-01): 模型替用户记的决定 —— 不是 human, 也不是机器; evaluator_id 记 reviewer (= 作者本人, 该类型的语义)
    ({"decision_source": "human_via_agent", "reviewer_id": "author-1", "user_id": "author-1"}, ("human_via_agent", "author-1")),
    ({"decision_source": "human_via_agent", "reviewer_id": None, "user_id": "author-1"}, ("human_via_agent", None)),
]
for item, want in cases:
    got = m._provenance(item)
    assert got == want, f"{item.get('decision_source')!r} → {got}, 期望 {want}"
# ② 'human' 行里作者【永远】不能出现在 evaluator_id 里 —— 作者不是审稿人。
#    human_via_agent 例外: 它的语义就是"作者的话由模型代记", evaluator_id 记作者是对的 (D-102)。
for item, _ in cases:
    got = m._provenance(item)
    if got[0] == "human":
        assert got[1] != item.get("user_id"), f"作者被当成评价人: {item}"
assert "human_via_agent" in m._SYNC_EVALUATOR_TYPES, "human_via_agent 必须算本同步拥有的类型, 否则已归档判断会漏掉它 (D-102)"

# ③ 降级判据必须窄: 只认"缺那三列", 不能把别的错一起吞成降级。
class E(Exception): pass
assert m._is_missing_provenance(E("column items.decision_source does not exist (42703)"))
assert m._is_missing_provenance(E("42703: column reviewer_id does not exist"))
assert not m._is_missing_provenance(E("connection timeout"))
assert not m._is_missing_provenance(E("permission denied for table items"))
assert not m._is_missing_provenance(E("column updated_at does not exist")), \
    "updated_at 的错该走它自己的降级路径, 不能被这条吞掉"
# 判据里不能有光秃秃的 "column" —— 本机 PG16 实测这条是 42702 而不是缺列,
# 旧写法会把它吞成"缺列"并静默降级。updated_at 那条同款, 一起钉住。
assert not m._is_missing_provenance(E('column reference "decision_source" is ambiguous')), \
    "42702 列名歧义不是缺列, 不能吞成降级 (codex review P2)"
assert not m._is_missing_updated_at(E('column reference "updated_at" is ambiguous'))
assert m._is_missing_updated_at(E("column items.updated_at does not exist")), \
    "真正的缺列必须仍然判得出来"

# ④ 真正写出去的行
rows = []
class T:
    def insert(self, r): rows.append(("insert", r)); return self
    def update(self, r): rows.append(("update", r)); return self
    def eq(self, *a, **k): return self
    def execute(self): return type("R", (), {"data": []})()
class SB:
    def schema(self, _): return self
    def table(self, _): return T()

m.insert_evaluation(SB(), {"id": "i1", "status": "needs_revision", "user_id": "author-1",
                           "decision_source": "auto_dedup", "decided_at": "2026-09-01T00:00:00Z"})
kind, r = rows[-1]
assert kind == "insert" and r["evaluator_type"] == "rule_based", r
assert r["evaluator_id"] == "auto_dedup" != "author-1"
assert r["created_at"] == "2026-09-01T00:00:00Z", f"应记决策时刻而非同步时刻: {r}"

m.insert_evaluation(SB(), {"id": "i2", "status": "approved", "user_id": "author-2"})
_, r = rows[-1]
assert r["evaluator_type"] == "unverified" and r["evaluator_id"] is None, r

# ⑤ 来源补上之后【就地升级】此前的 unverified 行, 不另插 —— 另插会在校准表里数两次。
m.insert_evaluation(SB(), {"id": "i3", "status": "approved", "user_id": "a",
                           "decision_source": "human", "reviewer_id": "rev-9",
                           "_upgrade_evaluation_id": "ev-77"})
kind, r = rows[-1]
assert kind == "update", f"应 UPDATE 升级而不是 INSERT: {kind}"
# 升级要把整行对齐: decision 也可能过期(approved→needs_revision),
# 只换身份会在校准表里留着旧判决, 比"没这行"更糟 —— 看着像已核对过。
assert r.get("decision") == "pass", f"升级必须同时刷新 decision: {r}"
assert r["evaluator_type"] == "human" and r["evaluator_id"] == "rev-9", r
assert "created_at" not in r, f"decided_at 缺席时不该拿同步时刻去覆盖旧时间: {r}"
m.insert_evaluation(SB(), {"id": "i4", "status": "needs_revision", "user_id": "a",
                           "decision_source": "auto_dedup",
                           "decided_at": "2026-08-08T00:00:00Z",
                           "_upgrade_evaluation_id": "ev-78"})
_, r = rows[-1]
assert r.get("decision") == "revise", f"升级必须同时刷新 decision: {r}"
assert r["created_at"] == "2026-08-08T00:00:00Z", \
    f"拿到 decided_at 就该把当初退而求其次的同步时刻纠正过来: {r}"

# ⑥ 别家链路的评价(persona/critic/model)【不得】把决策同步顶掉。
#    放宽 existing 查询的类型时引入过这个回归: have 非空 → elif have: continue
#    → 有 persona 评价的 item 永远进不了校准表。
class PQ:
    def __init__(self, rows): self.rows, self.f = rows, []
    def select(self, _): return self
    def in_(self, col, vals): self.f.append((col, list(vals))); return self
    def or_(self, *a, **k): return self
    def gte(self, *a, **k): return self
    def order(self, _): return self
    def range(self, a, b):
        rs = self.rows
        for col, vals in self.f:
            rs = [r for r in rs if r.get(col) in vals]
        self.page = rs[a:b + 1]; return self
    def execute(self): return type("R", (), {"data": self.page})()
ITEMS = [
    {"id": "i-persona", "status": "approved", "user_id": "u", "created_at": "2026-09-01",
     "decision_source": "human", "reviewer_id": "rev-1"},
    {"id": "i-done",    "status": "approved", "user_id": "u", "created_at": "2026-09-01",
     "decision_source": "human", "reviewer_id": "rev-1"},
    {"id": "i-stale",   "status": "approved", "user_id": "u", "created_at": "2026-09-01",
     "decision_source": "auto_dedup"},
    # AW 改口径: 已归档成 rule_based/auto_dedup, 现在 AW 说是人审
    {"id": "i-flip",    "status": "approved", "user_id": "u", "created_at": "2026-09-01",
     "decision_source": "human", "reviewer_id": "rev-2"},
    # 换 reviewer: 已归档 human/rev-1, 现在 AW 记的是 rev-2
    {"id": "i-rev",     "status": "approved", "user_id": "u", "created_at": "2026-09-01",
     "decision_source": "human", "reviewer_id": "rev-2"},
]
EVALS = [
    {"evaluation_id": "e1", "autowriter_item_id": "i-persona",
     "evaluator_type": "persona", "evaluator_id": "p1"},
    {"evaluation_id": "e2", "autowriter_item_id": "i-persona",
     "evaluator_type": "model", "evaluator_id": None},
    {"evaluation_id": "e3", "autowriter_item_id": "i-done",
     "evaluator_type": "human", "evaluator_id": "rev-1"},
    {"evaluation_id": "e4", "autowriter_item_id": "i-stale",
     "evaluator_type": "unverified", "evaluator_id": None},
    {"evaluation_id": "e5", "autowriter_item_id": "i-flip",
     "evaluator_type": "rule_based", "evaluator_id": "auto_dedup"},
    {"evaluation_id": "e6", "autowriter_item_id": "i-rev",
     "evaluator_type": "human", "evaluator_id": "rev-1"},
]
class SB2:
    def schema(self, name): self._s = name; return self
    def table(self, _): return PQ(ITEMS if self._s == "autowriter" else EVALS)
got = {r["id"]: r for r in m.fetch_pending_decisions(SB2(), None)}
assert "i-persona" in got, \
    "只有 persona/model 评价的 item 必须照常归档 —— 那是别的链路, 与本同步正交"
assert "_upgrade_evaluation_id" not in got["i-persona"], \
    "persona 行不是本同步的 unverified, 不能被就地改写"
assert "i-done" not in got, "同类型已归档的 item 必须幂等跳过"
assert got["i-stale"]["_upgrade_evaluation_id"] == "e4", \
    "已有 unverified 且来源补上了 → 就地升级, 不另插"
# 其余漂移也要收敛(codex review on #130, P2): 只收敛 unverified 的话, AW 改口径
# (auto_dedup → human)或换 reviewer 的行会被 `have` 非空永久跳过, 复核每晚 WARN
# 一次却永远修不好, 夜跑照样绿。
assert got["i-flip"]["_upgrade_evaluation_id"] == "e5", \
    "已有 rule_based 行、AW 改口径成 human → 就地收敛那一行, 不能跳过"
assert got["i-rev"]["_upgrade_evaluation_id"] == "e6", \
    "已有 human 行但 reviewer 换了 → 就地收敛, 不能跳过"
assert got["i-flip"]["_upgrade_from"] == ("rule_based", "auto_dedup")

# ⑦ 已归档的行要每晚自查 —— TV-01 的本体是"写错了几个月没人发现"。
#    不变量只有一条: 每条行都应等于 _provenance() 现在会给的结果。
#    刻意不另写"human 必须带 evaluator_id"那种行内规则, 见函数 docstring。
AUDIT_ITEMS = [
    # a 合法: 人审且记了 reviewer
    {"id": "a", "status": "approved", "user_id": "author-a", "created_at": "2026-09-01",
     "decision_source": "human", "reviewer_id": "rev-1"},
    # b 合法【且是关键用例】: AW 说是人审但没记 reviewer → _provenance 给 (human, None)。
    #   "human 必须带 evaluator_id" 那条判据会在这里误报 —— 它不是回归。
    {"id": "b", "status": "approved", "user_id": "author-b", "created_at": "2026-09-01",
     "decision_source": "human", "reviewer_id": None},
    # c TV-01 本体: 机器判定顶着人工身份
    {"id": "c", "status": "approved", "user_id": "author-c", "created_at": "2026-09-01",
     "decision_source": "auto_dedup"},
    # d TV-01 本体: 来源不明顶着人工身份(生产上 598 条的原始形态)
    {"id": "d", "status": "approved", "user_id": "author-d", "created_at": "2026-09-01",
     "decision_source": None},
    # e 作者冒充审稿人 —— 只有这一条能把第二条 FAIL 判据单独测出来
    #   (类型对得上, 光比 type 抓不到)
    {"id": "e", "status": "approved", "user_id": "author-e", "created_at": "2026-09-01",
     "decision_source": "human", "reviewer_id": None},
    # f 会自愈的漂移: 行还是 unverified, AW 后来补了来源 → WARN 不是 FAIL
    {"id": "f", "status": "approved", "user_id": "author-f", "created_at": "2026-09-01",
     "decision_source": "auto_dedup"},
    # g 机器判定顶着人工身份, 但 evaluator_id 【不是】作者 —— 只有第一条
    #   FAIL 判据能抓到它。没有这条的话 c/d 会被"作者"那条顺手兜住,
    #   拿掉第一条判据测试仍然全绿(反证时真的发生了)。
    {"id": "g", "status": "approved", "user_id": "author-g", "created_at": "2026-09-01",
     "decision_source": "auto_dedup"},
    # h AW 上游自己把作者填成了 reviewer(自己审自己): 归档行与 _provenance() 相等。
    #   "相等即通过"的短路会把它悄悄放过(codex review on #130, P2) —— 要报, 但它不是
    #   同步造假、不是 TV-01: WARN 不红。第一次真人自审不能变成半夜事故。
    {"id": "h", "status": "approved", "user_id": "author-h", "created_at": "2026-09-01",
     "decision_source": "human", "reviewer_id": "author-h"},
    # j 同一 item 两条同步行(human 已一致 + 一条陈旧 unverified): 校准表数两次, 同步只会
    #   收敛其中一条、收敛不了另一条 —— 唯一一种"永远修不好"的漂移, 要红。
    {"id": "j", "status": "approved", "user_id": "author-j", "created_at": "2026-09-01",
     "decision_source": "human", "reviewer_id": "rev-1"},
]
AUDIT_EVALS = [
    {"evaluation_id": "1", "autowriter_item_id": "a", "evaluator_type": "human",      "evaluator_id": "rev-1"},
    {"evaluation_id": "2", "autowriter_item_id": "b", "evaluator_type": "human",      "evaluator_id": None},
    {"evaluation_id": "3", "autowriter_item_id": "c", "evaluator_type": "human",      "evaluator_id": "author-c"},
    {"evaluation_id": "4", "autowriter_item_id": "d", "evaluator_type": "human",      "evaluator_id": "author-d"},
    {"evaluation_id": "5", "autowriter_item_id": "e", "evaluator_type": "human",      "evaluator_id": "author-e"},
    {"evaluation_id": "6", "autowriter_item_id": "f", "evaluator_type": "unverified", "evaluator_id": None},
    {"evaluation_id": "7", "autowriter_item_id": "g", "evaluator_type": "human",      "evaluator_id": "rev-9"},
    {"evaluation_id": "8", "autowriter_item_id": "h", "evaluator_type": "human",      "evaluator_id": "author-h"},
    {"evaluation_id": "9", "autowriter_item_id": "j", "evaluator_type": "human",      "evaluator_id": "rev-1"},
    {"evaluation_id": "10", "autowriter_item_id": "j", "evaluator_type": "unverified", "evaluator_id": None},
]
class SB3:
    def schema(self, name): self._s = name; return self
    def table(self, _): return PQ(AUDIT_ITEMS if self._s == "autowriter" else AUDIT_EVALS)
fail_n, warn_n = m.audit_archived_provenance(SB3(), None)
assert fail_n == 5, f"c/d/e/g 四条身份造假 + j 一条重复同步行, 必须判 FAIL, 实得 {fail_n}"
assert warn_n == 2, f"f 自愈漂移 + h 上游自审, 只该 WARN, 实得 warn={warn_n}"
# 每个用例单独跑一遍, 免得一条判据顺手兜住另一条(这一串抓过两次空断言)。
def audit_only(*ids):
    class SBx:
        def schema(self, name): self._s = name; return self
        def table(self, _):
            return PQ([i for i in AUDIT_ITEMS if i["id"] in ids] if self._s == "autowriter"
                      else [e for e in AUDIT_EVALS if e["autowriter_item_id"] in ids])
    return m.audit_archived_provenance(SBx(), None)
assert audit_only("h") == (0, 1), "上游自审: 相等短路不能把它吞掉, 也不能判成造假"
assert audit_only("j") == (1, 0), "同一 item 两条同步行: 唯一一种修不好的漂移, 要红"
assert audit_only("e") == (1, 0), "作者被填成 reviewer 而 AW 没这么说: 造假"
assert audit_only("g") == (1, 0), "机器判定顶着人工身份(evaluator_id 不是作者): 造假"
assert audit_only("f") == (0, 1), "unverified 后来补了来源: 只 WARN"

# 合法的两条【绝不能】被判成问题 —— 尤其 b: 运营用 review_drafts 之后,
# 真人审稿会合法地产生 human 行, 判据不能把第一次真人审稿当事故。
class SBOK:
    def schema(self, name): self._s = name; return self
    def table(self, _):
        return PQ([i for i in AUDIT_ITEMS if i["id"] in ("a", "b")]
                  if self._s == "autowriter"
                  else [e for e in AUDIT_EVALS if e["autowriter_item_id"] in ("a", "b")])
assert m.audit_archived_provenance(SBOK(), None) == (0, 0), \
    "带 reviewer 的人审 + AW 没记 reviewer 的人审, 都是合法的, 不许报"

# ⑦-b 复核在"没有 updated_at 列"的库上也要真的跑(codex review on #130, P2):
#    README 那份 fresh-install 建库脚本里 items 没有这一列; 同步主流程会降级,
#    复核第一版却把这个 42703 吞成 (0, 0) —— 每晚报"复核干净", 其实一行没查。
class PQNoUpd(PQ):
    def select(self, cols):
        if "updated_at" in cols:
            raise Exception("column items.updated_at does not exist (42703)")
        return self
class SB5:
    def schema(self, name): self._s = name; return self
    def table(self, _):
        return PQNoUpd(AUDIT_ITEMS) if self._s == "autowriter" else PQ(AUDIT_EVALS)
assert m.audit_archived_provenance(SB5(), None) == (5, 2), \
    "缺 updated_at 列时复核必须降级后照常复核, 不能吞成 (0, 0)"
# 别的错不许吞 —— 吞成 (0, 0) 就是"没查却报干净"。判据只认那一种缺列。
class PQBoom(PQ):
    def select(self, cols): raise Exception("connection timeout")
class SB6:
    def schema(self, name): self._s = name; return self
    def table(self, _):
        return PQBoom(AUDIT_ITEMS) if self._s == "autowriter" else PQ(AUDIT_EVALS)
try:
    m.audit_archived_provenance(SB6(), None)
except Exception as exc:
    assert "timeout" in str(exc), exc
else:
    raise AssertionError("复核把无关错误吞成了'干净' —— 降级判据必须窄")
# 缺来源三列 → 没有可比的口径, 跳过但要喊(主流程已按 unverified 归档)
class PQNoProv(PQ):
    def select(self, cols):
        if "decision_source" in cols:
            raise Exception("column items.decision_source does not exist (42703)")
        return self
class SB7:
    def schema(self, name): self._s = name; return self
    def table(self, _):
        return PQNoProv(AUDIT_ITEMS) if self._s == "autowriter" else PQ(AUDIT_EVALS)
assert m.audit_archived_provenance(SB7(), None) == (0, 0), \
    "缺来源列时没有可比口径, 只能跳过(主流程那边已经告警)"

# ⑧ 复核判 FAIL 必须真的能把这一步打红(它在夜跑的聚合失败闸里)。
import unittest.mock as _mock
with _mock.patch.object(m, "get_supabase_client", lambda: SB3()), \
     _mock.patch.object(m, "fetch_pending_decisions", lambda sb, since: []), \
     _mock.patch.object(_sys, "argv", ["x", "--dry-run"]):
    assert m.main() == 1, "复核发现身份造假时, main 必须返回非 0 让夜跑变红"
with _mock.patch.object(m, "get_supabase_client", lambda: SBOK()), \
     _mock.patch.object(m, "fetch_pending_decisions", lambda sb, since: []), \
     _mock.patch.object(_sys, "argv", ["x", "--dry-run"]):
    assert m.main() == 0, "干净库不许红"

# ⑨ in_() 列表走 URL, 边缘按整个请求头 ≈26 KB 回 400 (daily-sync #179: 623 条撞线)。
#    假 builder 照那条线撞: 700 条 item 一次塞进 in_() 就炸, 分批必须一条不少地拿回。
class PQCap(PQ):
    def in_(self, col, vals):
        vals = list(vals)
        if col == "autowriter_item_id" and sum(len(v) + 3 for v in vals) > 24_000:
            raise Exception("{'message': 'JSON could not be generated', 'code': 400, "
                            "'details': \"b'Bad Request'\"}")
        return super().in_(col, vals)
BIG = [{"id": f"{i:08x}-0000-4000-8000-{i:012x}", "status": "approved", "user_id": "u",
        "created_at": "2026-09-01", "decision_source": "human", "reviewer_id": "rev-1"}
       for i in range(700)]
BIG_EVALS = [{"evaluation_id": f"e{i}", "autowriter_item_id": BIG[i]["id"],
              "evaluator_type": "human", "evaluator_id": "rev-1"} for i in range(0, 700, 2)]
class SB9:
    def schema(self, name): self._s = name; return self
    def table(self, _): return PQCap(BIG if self._s == "autowriter" else BIG_EVALS)
got9 = m.fetch_pending_decisions(SB9(), None)
assert len(got9) == 350, f"700 条里 350 条已归档, 该剩 350 条待同步, 实得 {len(got9)}"
assert m.audit_archived_provenance(SB9(), None) == (0, 0), "复核那条查询也要分批"

print("TV-01 评价来源: all checks passed")
