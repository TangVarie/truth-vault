# 运营在「流量状态」里手写的假数据标记 —— 命中就必须 synthetic=true, 否则人工假爆款
# 【以真爆款身份】进飞轮 + 进看板爆款率。这道网【独立】于 tier 取值, 正因为 tier 规则的
# match_contains「爆帖」会把「伪爆帖500」先命中成 爆(BJS_phase1 实测)。
# 本 guard 的非空转证明: 旧实现是 `"伪爆贴" in s`, 对下面标 ← 的两个用例返回 False,
# 断言会红 —— 帖/贴 是两个字, 运营两种都写(库里 mapping 的 tier 规则早就两个都收)。
import re, sync_feishu_notes_to_truth_vault as s
RE = s._SYNTHETIC_TIER_SRC_RE
hit = [
    "伪爆贴500",   # RIO 式(旧实现也认)
    "伪爆帖500",   # ← BJS/SPX 实测写法, 旧实现漏
    "伪20评",      # ← 人工补的假评论数, 旧实现漏
    "伪50评",
    "无水花 / 伪爆帖500",   # 多选串里也要认
]
miss = ["无水花", "爆贴", "爆帖", "蓝词", "评估中", "大爆", "无水花 / 爆贴", ""]
bad = [v for v in hit if not RE.search(v)] + [v for v in miss if RE.search(v)]
assert not bad, f"synthetic 标记判定错: {bad}"
# 旧实现确实漏 —— 证明本 guard 不是空转
legacy_missed = [v for v in hit if "伪爆贴" not in v]
assert legacy_missed, "旧实现 `'伪爆贴' in s` 应至少漏一个用例, 否则本 guard 无意义"
print(f"  ✓ 命中 {len(hit)} / 放行 {len(miss)}; 旧实现会漏 {legacy_missed}")

# synthetic_reason 要点名命中的原串(排查时不用回飞书翻)
import inspect
src = inspect.getsource(s.transform_row)
assert "_SYNTHETIC_TIER_SRC_RE" in src, "transform_row 必须走这个正则, 不许再写死字符串"
assert '"伪爆贴" in tier_src_str' not in src, "旧的写死判定没删干净"
print("  ✓ transform_row 走 _SYNTHETIC_TIER_SRC_RE, 无写死字符串残留")
print("\nsynthetic 伪爆帖/伪爆贴: all checks passed")
