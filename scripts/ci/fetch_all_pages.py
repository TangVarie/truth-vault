# OFFSET 分页跨页时若无【唯一+稳定】ORDER BY, 行会被跳过/重取, 且不报错。
# 这里用一个假 builder 精确复现 postgrest-py 的两个语义:
#   · .order() 追加(不是替换)
#   · .range() 用 params.add() 累积
# 然后断言 fetch_all_pages 只在循环外 order 一次, 且能抓出"没前进"。
import _common

class FakeExec:
    def __init__(self, data): self.data = data

class FakeQ:
    """记录 .order()/.range() 调用序列; 按 offset 切片吐数据。

    server_cap 模拟 PostgREST 的 max-rows: 服务端把请求钳短, 于是
    每一页都是"短页"但后面还有行 —— 假件不具备这个能力的话,
    "按短页收工"这个 bug 根本测不出来。
    """
    def __init__(self, rows, *, repeat_first_page=False, server_cap=None):
        self.rows = rows
        self.order_calls = []
        self.range_calls = []
        self.repeat_first_page = repeat_first_page
        self.server_cap = server_cap
    def order(self, col, **kw):
        self.order_calls.append(col); return self
    def range(self, lo, hi):
        self.range_calls.append((lo, hi)); self._lo, self._hi = lo, hi; return self
    def execute(self):
        if self.repeat_first_page:      # 模拟 PostgREST 改成取第一个 offset
            return FakeExec(self.rows[0:self._hi - self._lo + 1])
        page = self.rows[self._lo:self._hi + 1]
        if self.server_cap is not None:
            page = page[:self.server_cap]
        return FakeExec(page)

rows = [{"id": i, "v": f"r{i}"} for i in range(250)]

# 1) order_by 必填 —— 漏了必须当场 TypeError, 不能默默按无序翻页
try:
    _common.fetch_all_pages(FakeQ(rows), page_size=100)
    raise AssertionError("order_by 缺失竟然没报错 —— 关键字必填被改掉了")
except TypeError:
    print("  ✓ order_by 是必填关键字参数")

# 2) 正常翻页: 全量、无重复、顺序保持; 且 .order() 只调一次(在循环外)
q = FakeQ(rows)
got = _common.fetch_all_pages(q, page_size=100, order_by="id")
assert [r["id"] for r in got] == list(range(250)), "翻页结果不是全量有序"
assert q.order_calls == ["id"], f".order() 调了 {q.order_calls} —— 必须循环外只调一次"
# 250 行 / 每页 100: 100 + 100 + 50 + 空页 = 4 次请求。
# offset 按实收前进 → 0 → 100 → 200 → 250(最后一次拿到空页收工)。
assert [lo for lo, _ in q.range_calls] == [0, 100, 200, 250], q.range_calls
print(f"  ✓ 250 行取全 · order 调用={q.order_calls} · offset 轨迹={[lo for lo,_ in q.range_calls]}")

# 3) order_by 不在 select 里 → 明确报错(而不是靠 .get() 拿 None 静默去重成 1 行)
try:
    _common.fetch_all_pages(FakeQ(rows), page_size=100, order_by="note_id")
    raise AssertionError("order_by 不在返回列里竟然没报错")
except RuntimeError as e:
    assert "不在返回列里" in str(e), e
    print("  ✓ order_by 不在 .select() 里 → RuntimeError")

# 4) 分页没前进(每页都吐同一批)→ 报错, 绝不死循环
try:
    _common.fetch_all_pages(FakeQ(rows, repeat_first_page=True),
                            page_size=100, order_by="id")
    raise AssertionError("每页返回同一批竟然没报错 —— 会死循环")
except RuntimeError as e:
    assert "分页没有前进" in str(e), e
    print("  ✓ 页面不前进 → RuntimeError(不死循环)")

# 5) 最后一页不满 → 再拿一次空页才收工(多一次请求, 换与服务端上限无关)
q = FakeQ(rows[:150])
got = _common.fetch_all_pages(q, page_size=100, order_by="id")
assert len(got) == 150, len(got)
assert len(q.range_calls) == 3, q.range_calls          # 100 + 50 + 空
# 每页的起点必须正好接上一页的终点(按实收行数前进): 0 → 100 → 150。
# 断言这条关系而不是写死三元组 —— 写死的话换个 page_size 就得改测试,
# 而真正要钉死的是"不跳行、不重取"。
starts = [lo for lo, _ in q.range_calls]
assert starts == [0, 100, 150], starts
print(f"  ✓ 末页不满 → 补一次空页收工 · offset 轨迹 {starts}")

# 6) 【服务端把每页钳短】—— PostgREST max-rows 低于 page_size 时的真实行为。
#    本库实测 max-rows=1000 而 _DEFAULT_PAGE_SIZE 也是 1000, 零余量;
#    上限一旦调低, 按"短页收工"就会第一页返回 = 24 个调用点集体静默截断。
q = FakeQ(rows, server_cap=37)          # 请求 100, 服务端只给 37
got = _common.fetch_all_pages(q, page_size=100, order_by="id")
assert [r["id"] for r in got] == list(range(250)), (
    f"服务端钳短时只拿回 {len(got)} 行(应 250) —— 又按短页收工了"
)
print(f"  ✓ 服务端每页钳到 37 行时仍取全 250 行({len(q.range_calls)} 次请求)")

# 7) offset 必须按【实拿到的行数】前进, 不是按 page_size —— 否则钳短时跳行
assert q.range_calls[1][0] == 37, (
    f"第二页从 offset={q.range_calls[1][0]} 起(应 37) —— 按 page_size 跳会漏行"
)
print("  ✓ offset 按实收行数前进, 不按 page_size 跳")
print("\nfetch_all_pages: 7/7 组通过")
