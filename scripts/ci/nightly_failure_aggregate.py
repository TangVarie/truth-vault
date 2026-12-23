# 2026-09-20 run #177: job 撞 timeout-minutes, 特征那步 outcome=cancelled, 它后面的
# 策展 / 通道1 / 人工审稿同步 三步 conclusion=skipped 一步没跑 —— 而聚合步只查
# "= failure", 照样打印 "✅ All sync steps succeeded"。丢了三步, 日志里写着全绿。
#
# 这条守卫钉两件事:
#   ① 覆盖面: 每一个 continue-on-error 的步骤(靠它自己 exit 1 报错的那种)都必须出现在
#      聚合里。漏一个 = 那一步静默瘫痪没人知道(codex review on #141 就漏过 features_sync)。
#      判据从 workflow 自己推, 不是我手抄一份名单 —— 手抄的名单下次加步骤又会忘。
#   ② 语义: 把聚合那段 shell 真的跑一遍, cancelled 必须让它 exit 1。
# 反证: 从聚合的 for 列表里删掉任一 id → ①红; 把 cancelled 那个 case 去掉 → ②红。
import pathlib, re, subprocess, yaml
path = pathlib.Path(".github/workflows/daily-sync.yml")
wf = yaml.safe_load(path.read_text(encoding="utf-8"))
steps = wf["jobs"]["sync"]["steps"]
agg = [st for st in steps if st.get("name", "").startswith("Fail job on any sync failure")]
assert len(agg) == 1, f"找不到(或找到多个)失败聚合步: {[s.get('name') for s in steps]}"
body = agg[0]["run"]
ids = [st["id"] for st in steps if st.get("id") and st.get("continue-on-error") is True]
assert ids, "一个 continue-on-error 的步骤都没有 —— 那这条守卫的前提变了, 去看 workflow"
missing = [i for i in ids if i not in body]
assert not missing, (
    f"这些 continue-on-error 的步骤没进失败聚合: {missing} —— "
    "它们自己那句 exit 1 会被整轮的绿盖掉, 静默瘫痪没人知道。"
)
# ② 真跑: 把聚合那段 shell 里的表达式换成假 outcome, 看它判不判红。
# ⚠️ 下面这两个模板【不能】把美元加两个花括号那三个字符原样写进本文件 —— 连注释里也不行。
#    GitHub 在【加载 workflow 时】就会解析 run: 里每一处表达式(shell 注释对它不存在),
#    而 "steps.%s.outcome" 里的 % 不是合法表达式 → 整份 ci.yml 被拒、一个 job 都不跑
#    (实测 run #832: 0 个 job、0 秒, run 名字显示成文件路径而不是 "CI")。
#    本地 yaml.safe_load 对它完全无感。所以拼出来, 别写出来。
OPEN = "$" + "{{"
MARK = OPEN + " steps.%s.outcome }}"
EVENT = OPEN + " github.event_name }}"
def run(outcomes, event=None):
    sh = body
    for i in ids:
        sh = sh.replace(MARK % i, outcomes.get(i, "success"))
    if event is not None:
        assert EVENT in sh, "聚合步不再按 github.event_name 区分定时跑了 —— skipped-on-schedule 那条 (F01) 被删了?"
        sh = sh.replace(EVENT, event)
    # 剩下的 github.repository / run_id 之类一并抹掉
    sh = re.sub(re.escape(OPEN) + r"[^}]*\}\}", "x", sh)
    r = subprocess.run(["bash", "-e", "-c", sh], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr
rc, out = run({})
assert rc == 0 and "All sync steps succeeded" in out, f"全 success 该绿: rc={rc} {out}"
for i in ids:
    rc, out = run({i: "failure"})
    assert rc == 1 and i in out, f"{i}=failure 该判红并点名: rc={rc} {out}"
    rc, out = run({i: "cancelled"})
    assert rc == 1 and i in out, (
        f"{i}=cancelled 该判红并点名(run #177 就是这么丢了三步还报绿): rc={rc} {out}"
    )
    rc, out = run({i: "skipped"})
    assert rc == 0, f"{i}=skipped 是合法跳过(没配 WORKER_URL / skip_essence), 不该判红: {out}"
    # ③ 外部审计 11-02 F01: 定时跑里这几步没有合法的跳过, skipped = 某个 if 条件悄悄不成立(FEISHU_APP_ID 没了,
    #    入库那步被判 skipped, 以前整轮照绿)。定时跑 skipped 必须判红并点名; 手动 / dispatch 的 skipped 照旧放行。
    # 反证: 删掉聚合里 skipped 那个 case → 这里红; 去掉 sched = schedule 那个判断 → 下面 dispatch 那条红。
    rc, out = run({i: "skipped"}, event="schedule")
    assert rc == 1 and i in out and "skipped-on-schedule" in out, (
        f"{i}=skipped 在定时跑里该判红并点名(F01: 缺 FEISHU_APP_ID 时入库被跳过还报绿): rc={rc} {out}")
    for ev in ("workflow_dispatch", "push"):
        rc, out = run({i: "skipped"}, event=ev)
        assert rc == 0, f"{i}=skipped 在 {ev} 触发里是合法跳过(skip_essence / 没配 secret), 不该判红: {out}"
rc, out = run({}, event="schedule")
assert rc == 0 and "All sync steps succeeded" in out, f"定时跑全 success 该绿: rc={rc} {out}"
rc, out = run({ids[0]: "failure", ids[-1]: "skipped"}, event="schedule")
assert rc == 1 and ids[0] in out and f"{ids[-1]}(skipped-on-schedule)" in out, out

# ④ 检查 secret 那一步: 定时跑缺 FEISHU_APP_ID / FEISHU_APP_SECRET 必须红(F01), 手动触发照旧优雅跳过。
#    同 ② 的做法: 把那段 shell 真的跑一遍, 只换 event_name。
import os, tempfile
chk = [st for st in steps if st.get("id") == "check"]
assert len(chk) == 1, "找不到 id=check 的检查 secret 那一步"
full = {"SUPABASE_URL": "u", "SUPABASE_SERVICE_ROLE_KEY": "k", "ANTHROPIC_API_KEY": "a",
        "ANTHROPIC_BASE_URL": "b", "FEISHU_APP_ID": "fid", "FEISHU_APP_SECRET": "fs"}
def check(event, **over):
    sh = chk[0]["run"].replace(EVENT, event)
    assert OPEN not in sh, "检查那一步里还有别的表达式, 这条守卫要跟着换"
    with tempfile.NamedTemporaryFile("r", suffix=".out") as gh_out:
        env = dict(os.environ, **full, GITHUB_OUTPUT=gh_out.name)
        env.update({k: v for k, v in over.items()})
        r = subprocess.run(["bash", "-e", "-c", sh], capture_output=True, text=True, env=env)
        return r.returncode, r.stdout + r.stderr + gh_out.read()
assert check("schedule")[0] == 0, check("schedule")
for missing in ("FEISHU_APP_ID", "FEISHU_APP_SECRET"):
    rc, out = check("schedule", **{missing: ""})
    assert rc == 1 and "FEISHU_APP_ID/FEISHU_APP_SECRET" in out, (missing, rc, out)
    rc, out = check("workflow_dispatch", **{missing: ""})
    assert rc == 0 and "skip=true" not in out, f"手动触发缺 {missing} 该优雅跳过(只跳入库那步), 不该红: {out}"
rc, out = check("schedule", SUPABASE_URL="")
assert rc == 1, "D-090 那条(定时跑缺 SUPABASE 红)不能被这次改动带掉"
rc, out = check("workflow_dispatch", SUPABASE_URL="")
assert rc == 0 and "skip=true" in out, out
print(f"  ✓ 失败聚合覆盖 {len(ids)} 个 continue-on-error 步骤: {' '.join(ids)}")
print("  ✓ failure / cancelled 都判红且点名, skipped 不误伤; 定时跑 skipped 判红点名 (F01)")
print("  ✓ 检查 secret 那步: 定时跑缺 FEISHU_APP_ID / SECRET 红, 手动触发照旧优雅跳过 (F01)")
