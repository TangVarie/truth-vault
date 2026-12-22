# 守卫 6 · library_version() 随 gate2_run 变化 (docs/28 §7.1 第 2 条)。
import sys, logging; sys.path.insert(0, ".."); logging.disable(logging.WARNING)
from librarian.core import library_version, latest_gate2_run
cards = [{"source_note_id": "a", "curated_at": "2026-09-01"}, {"source_note_id": "b", "curated_at": "2026-09-02"}]
v0 = library_version(cards)
assert library_version(cards, gate2_run=None) == v0, "没有闸二结论时版本串必须和以前完全一样 (不动现有缓存键)"
v1 = library_version(cards, gate2_run="gate2-2026-10-01")
v2 = library_version(cards, gate2_run="gate2-2026-11-01")
assert v0 != v1 != v2 and v1.endswith(":gate2-2026-10-01"), (v0, v1, v2)
# latest_gate2_run: 按 decided_at 取最新一轮、**不筛 status**; 表不存在 / 查询炸 → None (fail-open)。
# 只看 validated 的话, 新一轮把规律全判成 no_signal(= 撤回)时版本会停在旧的 —— 那正是必须失效的时刻。
# gate2_run 是自由文本标签, 按它排序也不等于按时间排序 (codex review on #141)。
class _Q:
    def __init__(self, rows, boom=False):
        self.rows, self.boom, self.calls = rows, boom, []
    def select(self, *a, **k): self.calls.append(("select",) + a); return self
    def eq(self, *a, **k): self.calls.append(("eq",) + a); return self
    def order(self, *a, **k): self.calls.append(("order",) + a + tuple(sorted(k.items()))); return self
    def limit(self, *a, **k): return self
    def execute(self):
        if self.boom: raise RuntimeError("relation does not exist")
        class R: data = self.rows
        return R()
class _SB:
    def __init__(self, q): self.q = q
    def schema(self, *_): return self
    def table(self, *_): return self.q
q = _Q([{"gate2_run": "gate2-2026-11-01", "decided_at": "2026-11-01T00:00:00Z"}])
assert latest_gate2_run(_SB(q)) == "gate2-2026-11-01"
assert any(c[0] == "order" and c[1] == "decided_at" for c in q.calls), q.calls
assert not any(c[0] == "eq" and c[1] == "status" for c in q.calls), "不该只筛 validated"
# 规律全被撤回的那一轮 (没有 validated 行) 也要换版本
q2 = _Q([{"gate2_run": "gate2-2026-12-01", "decided_at": "2026-12-01T00:00:00Z"}])
assert library_version(cards, gate2_run=latest_gate2_run(_SB(q2))) != library_version(cards, gate2_run="gate2-2026-11-01")
assert latest_gate2_run(_SB(_Q([]))) is None
assert latest_gate2_run(_SB(_Q([], boom=True))) is None
# 反证: 版本串里去掉 gate2_run → v1 == v0 → 上面第三条断言会红 (源码上 librarian_select 必须真的把它传进去)
import inspect
from librarian import core
src = inspect.getsource(core.librarian_select)
assert "g2 = latest_gate2_run(sb)" in src and "gate2_run=g2" in src, "librarian_select 没把 gate2_run 并进缓存版本"
print("  ✓ 守卫 6: gate2_run 并进 library_version, 无结论时版本串不变, 查询失败 fail-open")
