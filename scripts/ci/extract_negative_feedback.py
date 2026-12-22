# Regression: query_source_b's feedback filter called (fb or "").strip()
# which crashes when fb is a list/dict (autowriter historical schema
# quirk). Now uses isinstance(fb, str) — non-string feedback is skipped.
import extract_negative_examples_from_autowriter as e

class FakeBuilder:
    def __init__(self, rows): self.rows = rows
    def select(self, *a, **kw): return self
    def eq(self, *a, **kw): return self
    # order(): COR-001 之后 fetch_all_pages 必调它(唯一稳定排序键)。
    # 假行也因此必须带 id —— 否则 fetch_all_pages 会明确报
    # "order_by 不在返回列里", 那正是它该做的。
    def order(self, *a, **kw): return self
    def range(self, lo, hi): self._lo, self._hi = lo, hi; return self
    def execute(self):
        class R: pass
        r = R(); r.data = self.rows[self._lo:self._hi + 1]; return r

class FakeSB:
    def __init__(self, rows): self.rows = rows
    def schema(self, *a, **kw): return self
    def table(self, *a, **kw): return FakeBuilder(self.rows)

# Mixed feedback shapes: str ok, list/dict/int filtered without crash
rows = [
    {"id": "v1", "item_id": "i1", "version_num": 1, "ai_engine": "gpt", "feedback": None},
    {"id": "v2", "item_id": "i1", "version_num": 2, "ai_engine": "gpt", "feedback": "需要更口语"},
    {"id": "v3", "item_id": "i2", "version_num": 1, "ai_engine": "gpt", "feedback": None},
    {"id": "v4", "item_id": "i2", "version_num": 2, "ai_engine": "gpt", "feedback": ["legacy", "list"]},
    {"id": "v5", "item_id": "i3", "version_num": 1, "ai_engine": "gpt", "feedback": None},
    {"id": "v6", "item_id": "i3", "version_num": 2, "ai_engine": "gpt", "feedback": 42},
    {"id": "v7", "item_id": "i4", "version_num": 1, "ai_engine": "gpt", "feedback": "手动精修"},
    {"id": "v8", "item_id": "i4", "version_num": 2, "ai_engine": "gpt", "feedback": "  "},
]
result = e.query_source_b(FakeSB(rows))
assert result == {"i1"}, f"expected only i1, got {result}"
print("  ✓ str feedback matched; list/int feedback skipped without crash")
print("  ✓ blank + '手动精修' feedback correctly filtered out")
print("\nfeedback isinstance guard: passed")
