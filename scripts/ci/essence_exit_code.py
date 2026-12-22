# 回归: NUC_1 首跑 45 条 essence 里 1 条 LLM 抽风(failed_after_retry=1)就让
# worker 返回 ok=false → 整条 daily-sync 红 + 发邮件。失败行幂等(下轮续标), 不该
# 拖红。对齐 curate #56「仅全军覆没才判失败」。但 hygiene_failed(label-leakage
# 卫生断言漂移, D-017/D-028)是系统性 → 任意一条都红。
import annotate_essence_pass as a
f = a._exit_code_for_stats

# 零星单条抽风(NUC_1 批3 实况 ok=14/failed=1)→ 容忍, 返回 0
assert f({"ok": 14, "failed_after_retry": 1, "hygiene_failed": 0}) == 0
print("  ✓ 零星 failed_after_retry(ok>0)容忍 → 0")
# 纯校验抽风(坏 JSON/越界词表, 无 systemic_failed)即便 ok==0 也容忍 → 0(幂等续标)。
# 修 #55 误判红:近乎标完的项目只剩 1 条卡壳笔记 → 批 ok=0, 但只是单条内容抽风、非系统性。
assert f({"ok": 0, "failed_after_retry": 1, "hygiene_failed": 0}) == 0
assert f({"ok": 0, "failed_after_retry": 5, "hygiene_failed": 0}) == 0
print("  ✓ 纯校验失败(ok==0, 无 systemic_failed)容忍 → 0(修 #55 误判红)")
# 系统性失败(api_error 或 write_rejected)且无任何成功 → 红(保留 #56 本意)
assert f({"ok": 0, "failed_after_retry": 5, "systemic_failed": 5, "hygiene_failed": 0}) == 1
# 所有笔记都被 write_essence_back 拒绝(payload/schema 回归)→ systemic_failed>0 且 ok==0 → 红
# (codex PR#100 review: 写入端持续回归不能静默绿过、一条不标)
assert f({"ok": 0, "failed_after_retry": 3, "systemic_failed": 3, "hygiene_failed": 0}) == 1
print("  ✓ systemic_failed 全军覆没(api/write_rejected, ok==0)→ 1")
# 有成功(ok>0)则即便夹带 systemic_failed 也不红(基础设施基本健康 / 瞬时单条)
assert f({"ok": 14, "failed_after_retry": 1, "systemic_failed": 1, "hygiene_failed": 0}) == 0
print("  ✓ ok>0 时 systemic_failed 不拖红 → 0")
# hygiene 任意一条 → 红(label-leakage 优先级最高, 即便有 ok)
assert f({"ok": 40, "failed_after_retry": 0, "hygiene_failed": 1}) == 1
assert f({"ok": 40, "failed_after_retry": 2, "hygiene_failed": 1}) == 1
print("  ✓ hygiene_failed 任意一条 → 1(label-leakage 系统性)")
# 干净成功 / no-op 空跑 → 0
assert f({"ok": 15, "failed_after_retry": 0, "hygiene_failed": 0}) == 0
assert f({"ok": 0, "failed_after_retry": 0, "hygiene_failed": 0}) == 0
print("  ✓ 干净成功 + no-op 空跑 → 0")
print("\nessence exit-code tolerance: all checks passed")
