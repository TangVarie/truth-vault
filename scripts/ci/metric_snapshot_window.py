# _derive_metric_window 把 publish_time → (hours_since_publish,
# window_label) 的转换是后续做 Layer 4 时序分析的基础. 边界 case
# 必须严丝合缝, 否则 metric_snapshots.window_label 会跟 CHECK
# constraint 冲突或者落到 'ad_hoc' 兜底 (失去时序意义).
from datetime import datetime, timedelta
import sync_feishu_notes_to_truth_vault as s

def at(delta):
    return (datetime.utcnow() - delta).isoformat(timespec="seconds")

cases = [
    (at(timedelta(hours=1)),    "2h"),
    (at(timedelta(hours=12)),   "24h"),
    (at(timedelta(hours=48)),   "72h"),
    (at(timedelta(days=6)),     "7d"),
    (at(timedelta(days=13)),    "14d"),
    (at(timedelta(days=25)),    "30d"),
    (at(timedelta(days=60)),    "final"),
    (at(timedelta(days=400)),   "ad_hoc"),  # past 1y → ad_hoc
    (at(timedelta(hours=-1)),   "ad_hoc"),  # future → ad_hoc
    (None,                      "ad_hoc"),
    ("not a date",              "ad_hoc"),
]
for pt, expected in cases:
    hrs, win = s._derive_metric_window(pt)
    assert win == expected, f"pt={pt!r} expected {expected}, got {win}"
print(f"  ✓ all {len(cases)} hours-since-publish window cases pass")

# COR-017: 同一时刻带 +08:00 与带 Z 的串必须落到同一个窗口。
# 旧实现 .replace(tzinfo=None) 把 +08:00 的墙钟直接当 UTC 减, 同一瞬间
# 会偏 8 小时。取 2 小时前: Z 串落在 "2h"(0-3h), 旧代码对 +08 串会算成
# 负小时 → "ad_hoc"(未来), 新代码两者都是 "2h"。
from datetime import timezone as _tz
base = datetime.now(_tz.utc) - timedelta(hours=2)
z_str = base.isoformat(timespec="seconds").replace("+00:00", "Z")
plus8_str = base.astimezone(_tz(timedelta(hours=8))).isoformat(timespec="seconds")
hz, wz = s._derive_metric_window(z_str)
hp, wp = s._derive_metric_window(plus8_str)
assert (wz, wp) == ("2h", "2h"), f"Z={wz} +08={wp}"
assert hz == hp, f"同一时刻 Z={hz}h +08={hp}h 小时数不同"
print("  ✓ 同一时刻 Z / +08:00 落在同一窗口 (COR-017)")
