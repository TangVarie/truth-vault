# `_first_matching_tier` 取首个命中 → 短针排在长针前面 = 长针整条不可达。
# BJS_phase1 起草稿实测踩到: 「爆帖」(→爆) 排在 「伪爆帖」(→数据异常) 前面,
# 于是运营手标的假数据「伪爆帖500」被判成【爆】。纯静态可查, 故做成 load_mapping 的 lint。
import glob, pathlib, _common
# ① 全部既有 mapping 必须仍 load 得过(零误报, 否则这 lint 会挡住所有 sync)
ok = 0
for f in sorted(glob.glob('../mappings/*.yaml')):
    pid = pathlib.Path(f).stem
    if pid.startswith('_'):
        continue
    _common.load_mapping(pid)
    ok += 1
assert ok >= 10, f"只扫到 {ok} 个 mapping, 路径不对?"
print(f"  ✓ {ok} 个既有 mapping 零误报")
# ② 非空转证明: 出问题的那个列序必须被拒
bad = [{"match_contains": ["爆贴", "爆帖"], "tier": "爆"},
       {"match_contains": ["伪爆帖", "伪20评"], "tier": "数据异常"}]
try:
    _common._reject_shadowed_tier_rules("x.yaml", bad)
    raise SystemExit("✗ 空转: 被遮死的列序没被拒")
except ValueError as e:
    assert "伪爆帖" in str(e) and "上移" in str(e), f"报错没说清怎么修: {e}"
print("  ✓ 遮死的列序被拒, 且报错直接给出修法")
# ③ 修好的列序(长针上移)必须放行 —— 别把 lint 写成"永远拒"
_common._reject_shadowed_tier_rules("x.yaml", [
    {"match_contains": ["伪爆帖", "伪20评"], "tier": "数据异常"},
    {"match_contains": ["爆贴", "爆帖"], "tier": "爆"}])
# ④ 同针重复出现在多条规则里不算遮死(prev == needle 时跳过)
_common._reject_shadowed_tier_rules("x.yaml", [
    {"match_contains": ["爆贴"], "tier": "爆"},
    {"match_contains": ["爆贴"], "tier": "爆"}])
print("  ✓ 列序修好后放行 / 同针重复不误报")
print("\ntier 规则列序 lint: all checks passed")
