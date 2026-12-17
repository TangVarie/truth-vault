"""夜跑 essence 两趟 + 时限的自检 (D-143, 2026-11-03)。CI 里一行调用 (ci.yml 不再加内联块, D-075)。

D-137 之后 OKMAN 268 篇真改过正文的旧篇要几晚才消完, 中转站慢的那一小时 (约 96 秒一篇) 一来, 按字母序排在后面的项目
当晚的新篇会被时限挤掉。夜跑改成两趟 (先所有项目的新篇, 再正文改过的) + 时限。这里钉住脚本那一半和 workflow 接线。
末尾一节钉 on_demand 闸认的那个值 (D-047 / D-234): sync_config.sync_interval 只认 daily / on_demand, 拼错或写 weekly 在
load_mapping 就红 (以前静默当 daily, 没验证过的表当晚就进 essence / 策展); 不写照旧 = 每晚跑。
反证: 去掉 _common.load_mapping 里的闭集校验 → weekly / ondemand 那两条红。
在 scripts/ 下跑: python check_essence_passes.py
"""
import sys, time, pathlib, yaml
import annotate_essence_pass as a
seen = {}
built = []
new_note = {"note_id": "N1", "projects": {}}
stale_note = {"note_id": "S1", "projects": {}, "_essence_stale": "content"}
def fake_fetch(sb, pid, reannotate, only_missing_subtype=False, mapping=None, include_stale=True):
    seen["include_stale"] = include_stale
    return [dict(new_note)] + ([dict(stale_note)] if include_stale else [])
a.fetch_unannotated_notes = fake_fetch
a.load_mapping = lambda pid: {}
a.get_supabase_client = lambda: None
a.build_mode_a_prompt = lambda info, note: (built.append(note["note_id"]) or ("sys", "user"))
def run(*extra):
    built.clear(); seen.clear()
    sys.argv = ["annotate_essence_pass.py", "P", "--dry-run", "--failed-queue", "/tmp/fq.jsonl", *extra]
    return a.main()
assert run("--pass", "new") == 0 and seen["include_stale"] is False and built == ["N1"]
print("  ✓ --pass new: 只取没标过的 (include_stale=False)")
assert run("--pass", "stale") == 0 and seen["include_stale"] is True and built == ["S1"]
print("  ✓ --pass stale: 只重标正文改过的")
assert run() == 0 and built == ["N1", "S1"]
print("  ✓ 默认 all: 没标过的在前、过期的在后 (和以前一样)")
assert run("--deadline-epoch", str(time.time() - 1)) == 0 and built == []
print("  ✓ 过了时限: 一篇都不开标, 退 0 (下一晚幂等续标)")
assert run("--deadline-epoch", str(time.time() + 3600)) == 0 and built == ["N1", "S1"]
print("  ✓ 没到时限照常标")
for bad in (["--pass", "new", "--reannotate"], ["--pass", "stale", "--only-missing-subtype"]):
    try:
        run(*bad)
        raise AssertionError(f"{bad} 应该被拒")
    except SystemExit as e:
        assert e.code == 2, e.code
print("  ✓ --pass new / stale 不能和 --reannotate / --only-missing-subtype 一起用")

wf = yaml.safe_load(pathlib.Path("../.github/workflows/daily-sync.yml").read_text())
ess = [s for s in wf["jobs"]["sync"]["steps"] if s.get("id") == "essence_sync"][0]
code = "\n".join(l for l in ess["run"].splitlines() if not l.strip().startswith("#"))
assert "for pass in new stale; do" in code, "essence 要先跑新篇这一趟, 再跑正文改过的那一趟"
assert code.count("--deadline-epoch \"$ESS_DEADLINE\"") == 2, "两趟都要带时限"
assert "TV_JOB_STARTED_AT" in code and "180 * 60" in code, "时限按开工时间算 (job 上限 240 分钟, 后面几步还要时间)"
assert "--pass new" in code and "--pass stale" in code
assert code.index("--pass new") > code.index("skip_on_cron.py"), "新篇那一趟也要过 on_demand 闸"
assert "WORKER_LIMIT - ${ESS_NEW_FOUND[$p]:-0}" in code, "两趟加起来不超过每项目的日上限"
assert code.index("ESS_REM[$p]:-") < code.rindex("ESS_DEADLINE\" ]"), "第二趟先看有没有活, 再看时限 (没活的不记成留到下一晚)"
assert "ESS_FAILED[$p]=1" in code and "${#ESS_FAILED[@]}" in code, "按项目记失败, 第一趟失败的第二趟不再跑"
print("  ✓ daily-sync 的 essence 两趟 + 时限已接上, 每项目上限两趟合计")

# sync_interval 闭集 (D-047): 真的走 _common.load_mapping, 临时目录里的合成 mapping
import tempfile
import _common
saved_dir = _common._MAPPINGS_DIR
with tempfile.TemporaryDirectory() as td:
    _common._MAPPINGS_DIR = pathlib.Path(td)
    try:
        def write(pid, sc):
            body = {"project_id": pid, "field_mapping": {"a": "raw_content"}}
            if sc is not None:
                body["sync_config"] = sc
            (pathlib.Path(td) / f"{pid}.yaml").write_text(yaml.safe_dump(body, allow_unicode=True), encoding="utf-8")
        for pid, sc in (("si_daily", {"sync_interval": "daily"}), ("si_od", {"sync_interval": "on_demand"}),
                        ("si_absent", {"coords": "db"}), ("si_no_sc", None)):
            write(pid, sc)
            got = (_common.load_mapping(pid).get("sync_config") or {}).get("sync_interval")
            assert _common.skip_on_demand_on_cron(got, True) is (got == "on_demand"), pid
        for bad in ("weekly", "ondemand", "on-demand", "On_demand"):
            write("si_bad", {"sync_interval": bad})
            try:
                _common.load_mapping("si_bad")
                raise AssertionError(f"sync_interval={bad!r} 应该在 load_mapping 被拒 (以前静默当 daily)")
            except ValueError as e:
                assert "sync_interval" in str(e) and repr(bad) in str(e), f"报错要点名键和值: {e}"
    finally:
        _common._MAPPINGS_DIR = saved_dir
print("  ✓ sync_interval: daily / on_demand / 不写 照常 load (不写 = 每晚跑); weekly / ondemand / on-demand / On_demand 在 load_mapping 就红")
print("\nessence passes + deadline: all checks passed")
