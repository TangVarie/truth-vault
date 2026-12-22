# 那道闸的本意是"没经 preflight 验证的表不许被夜间 cron 自动处理"。
# 2026-08-30 之前它只挡住了【入库】: essence 那步是裸 `for f in mappings/*.yaml`
# 全遍历, sync_interval 在整个 essence 路径里一次都没出现。后果不是多跑一点 ——
# 笔记一落库, 当晚就被 LLM 按【还没拍板】的方向拆解标注, 而标注按
# essence_annotated_at IS NULL 取, 标完即固化, 再顺着经验卡 → 三生六部 →
# autowriter 传下去。判断权那道人工闸(README 原则 1)就这么被绕过了。
import os, subprocess, sys, yaml, pathlib
import _common as c

# ① 判据必须只有【一份】—— 入库那步用的和 essence 那步用的是同一个函数
import sync_feishu_notes_to_truth_vault as s
assert s._skip_on_demand_on_cron is c.skip_on_demand_on_cron, \
    "入库那步没用 _common 里那份判据 —— 两份判据迟早漂开, 而漂开没有症状"

# ② 真值表
f = c.skip_on_demand_on_cron
assert f("on_demand", True)  is True,  "cron + on_demand → 必须跳过"
assert f("on_demand", False) is False, "显式 dispatch → 不许挡人工"
assert f("daily", True)      is False, "daily 项目照跑"
assert f(None, True)         is False, "没写 sync_interval → 保守照跑"
print("  ✓ 判据单一来源 + 真值表")

# ③ CLI shim 的退出码语义(bash 循环按它分支)
env = dict(os.environ, PYTHONPATH=os.getcwd())
def rc(project, scheduled):
    e = dict(env); e["TV_SCHEDULED_RUN"] = "true" if scheduled else ""
    return subprocess.run([sys.executable, "skip_on_cron.py", project],
                          capture_output=True, env=e).returncode
on_demand = next(p.stem for p in pathlib.Path("../mappings").glob("*.yaml")
                 if not p.stem.startswith("_")
                 and ((yaml.safe_load(p.read_text()).get("sync_config") or {})
                      .get("sync_interval") == "on_demand"))
daily = next(p.stem for p in pathlib.Path("../mappings").glob("*.yaml")
             if not p.stem.startswith("_")
             and ((yaml.safe_load(p.read_text()).get("sync_config") or {})
                  .get("sync_interval") == "daily"))
assert rc(on_demand, True)  == 0, "on_demand + cron 应 exit 0(跳过)"
assert rc(on_demand, False) == 1, "on_demand + 显式 应 exit 1(照跑)"
assert rc(daily, True)      == 1, "daily + cron 应 exit 1(照跑)"
# 判不了时【照跑】而不是【跳过】: 静默少干活查不出来, 多干一次是幂等的
assert rc("NO_SUCH_PROJECT_xyz", True) == 2, "读不出 mapping 应 exit 2"
print("  ✓ CLI 退出码: 0=跳过 / 1=照跑 / 2=判不了(调用方照跑)")

# ④ essence 那一步真的接上了这道闸 —— 只写工具不接线是这类护栏最常见的死法
wf = yaml.safe_load(pathlib.Path("../.github/workflows/daily-sync.yml").read_text())
steps = [s for s in wf["jobs"]["sync"]["steps"] if s.get("run")]
# D-100: essence 直跑 (python annotate_essence_pass.py), 不再 curl worker; 按脚本名找那一步
ess = [s for s in steps if "python annotate_essence_pass.py" in s["run"]]
assert ess, "找不到 essence 那一步"
body = ess[0]["run"]
# 同 ⑦ 的教训: 这一步的注释里也写着 skip_on_cron.py(D-051 那句反例), 用 `in body` /
# `body.index(...)` 判会被注释喂饱 —— 闸行整行删掉或挪到 curl 之后, 守卫都照样绿。
gate = [l for l in body.splitlines()
        if "skip_on_cron.py" in l and not l.strip().startswith("#")]
assert gate, "essence 步骤没接 on_demand 闸(D-047 回归) —— 只有注释提到它不算接上"
assert body.index(gate[0]) < body.index('python annotate_essence_pass.py "$p"'), \
    "闸必须在真正发起标注请求之前"
print("  ✓ daily-sync 的 essence 步骤已接闸, 且在发请求之前")

# ⑤ curate 是同一泄漏口的【第二张嘴】—— 它的候选视图 v_flywheel_lesson_cards
#    不要求 essence(WHERE 只有 tier/tier_source/publish_time), 所以 essence
#    那道闸挡不住它。只挡一张嘴比不挡更危险: 会让人以为已经挡住了。
cur = [s for s in steps if "python curate_flywheel_lessons.py" in s["run"]]
assert cur, "找不到 curate 那一步"
cbody = cur[0]["run"]
cgate = [l for l in cbody.splitlines()
         if "skip_on_cron.py" in l and not l.strip().startswith("#")]
assert cgate, "curate 步骤没接 on_demand 闸(D-047 回归) —— 只有注释提到它不算接上"
# 判据钉在【真正发请求那一行】上, 不是任何出现 "/curate" 的地方 ——
# 注释里也会提到 /curate, 拿它比位置会把守卫变成在考注释怎么写。
POST = 'python curate_flywheel_lessons.py --project "$p"'
assert POST in cbody, "找不到 curate 的调用行(D-100 起直跑脚本, 不再 curl worker; 改了写法就同步改这条守卫)"
assert cbody.index(cgate[0]) < cbody.index(POST), \
    "闸必须在真正发起 curate 请求之前"
# 必须是【按项目循环】: 全局单次调用没法排除某些项目(/curate 只收单个 project)
assert 'for f in ../mappings/*.yaml' in cbody, "curate 必须按项目循环, 否则闸无处可插"
assert '--project "$p"' in cbody, "循环里必须把当前项目传给 curate_flywheel_lessons.py"
# 预算必须【共享】而不是每项目各给一份 —— 加闸门不该顺手把账单乘以项目数
assert "remaining=$CUR_LIMIT" in cbody, "curate 预算要全局共享(remaining), 不是每项目各 CUR_LIMIT"
assert "remaining - n" in cbody or "remaining-n" in cbody, "预算没有随实际策展数递减"
# 预算截断不许静默 —— 必须说清谁被推迟到下轮
assert "deferred" in cbody and "留到下轮" in cbody, "预算用完要点名哪些项目被推迟, 不许静默截断"
# 一个项目挂了不该带走其余项目, 但收尾仍要判红
assert "fail_count" in cbody and "exit 1" in cbody, "curate 失败要计数并在收尾判红"
print("  ✓ curate 步骤: 已接闸 / 按项目循环 / 预算共享递减 / 截断不静默 / 逐项目隔离")

# 通道 1 (往三生六部推爆帖) D-217 停推、D-253 删了脚本: 夜跑里不许再有这一步, 手动入口也不许再有。
assert not any("baokuan_to_sanshengliubu" in s["run"] or "steps.ssll_sync." in s["run"] for s in steps)
assert all(s.get("id") != "ssll_sync" for s in wf["jobs"]["sync"]["steps"])
assert "allow_bulk_ssll_push" not in (wf.get("on") or wf.get(True))["workflow_dispatch"]["inputs"]
print("  ✓ 通道1 不在夜跑和手动入口里")

# ⑦ 特征层是【第四张嘴】, 而且 D-073 把它从 daily-sync 拆去了 features-sync.yml ——
#    这类"搬家"最容易掉的就是搬走之后闸没跟着搬: 上面④⑤只看 daily-sync, 搬完照样全绿,
#    而 on_demand 的未启用项目会被新 workflow 每天灌一遍 LLM。这条钉在新文件上。
fwf = yaml.safe_load(pathlib.Path("../.github/workflows/features-sync.yml").read_text())
fsteps = [s for s in fwf["jobs"]["features"]["steps"] if s.get("run")]
feat = [s for s in fsteps if "annotate-features" in s["run"]]
assert feat, "features-sync.yml 里找不到抽取那一步"
fbody = feat[0]["run"]
# 判据钉在【真正调闸那一行】上, 不是任何出现 "skip_on_cron.py" 的地方 —— 这一步的注释里
# 就写着 D-051 那句反例(`python skip_on_cron.py "$p"; rc=$?`), 拿 `in fbody` 判会被注释喂饱:
# 实测把闸行整行删掉, 守卫照样绿。同 curate 那条(⑤)的教训, 这里犯第二遍了。
fgate = [l for l in fbody.splitlines()
         if "skip_on_cron.py" in l and not l.strip().startswith("#")]
assert fgate, "features-sync 没接 on_demand 闸(D-047 回归) —— 只有注释提到它不算接上"
FPOST = '-X POST "${WORKER_URL%/}/annotate-features"'
assert FPOST in fbody, "找不到 /annotate-features 的 curl 请求行(改了写法就同步改这条守卫)"
assert fbody.index(fgate[0]) < fbody.index(FPOST), \
    "闸必须在真正发起特征抽取请求之前"
assert 'for f in ../mappings/*.yaml' in fbody, "特征抽取必须按项目循环, 否则闸无处可插"
# 搬走了就不许还留在原地: 两份同时跑 = 同一批笔记重复烧 LLM(两个 workflow 各自的
# concurrency group 互相不挡, 只剩 worker 那把互斥锁在硬扛)。
dsync = pathlib.Path("../.github/workflows/daily-sync.yml").read_text(encoding="utf-8")
assert "annotate-features" not in dsync, \
    "特征抽取又回到 daily-sync 了 —— D-073 是把它拆出去的, 两边都有会重复烧 LLM"
print("  ✓ 特征层(features-sync.yml): 已接闸 / 闸在发请求之前 / 按项目循环 / 没在 daily-sync 留副本")
print("\non_demand 闸覆盖: all checks passed")
