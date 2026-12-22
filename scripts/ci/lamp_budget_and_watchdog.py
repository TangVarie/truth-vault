# 两件事, 共一个毛病: 【同一个事实写在两个地方】, 改一个忘一个就悄悄失效。
#   ① 用时灯里的 BUDGET_MIN 和 job 的 timeout-minutes —— 分母错了, 灯会按错的
#      比例报一个让人安心的假数字(把 240 改成 360 而灯还按 240 算, 它会提前喊;
#      反过来 timeout 降了而灯没降, 它到死都不喊)。
#   ② 看门狗的 WATCHED 名单和"仓里所有带 schedule 的 workflow" —— 漏一个, 那一趟
#      cron 停了没人知道, 而看门狗本身照样报绿。这正是它要防的那种安静。
# 反证: 改掉任一处 timeout-minutes 或 BUDGET_MIN → ①红; 给任一 workflow 加 schedule
#      但不进 WATCHED → ②红。
import glob, pathlib, re, sys, yaml
wfs = {f: yaml.safe_load(pathlib.Path(f).read_text(encoding="utf-8"))
       for f in sorted(glob.glob(".github/workflows/*.yml")
                       + glob.glob(".github/workflows/*.yaml"))}

# ① 分母 == timeout-minutes
lamp = [st for st in wfs[".github/workflows/daily-sync.yml"]["jobs"]["sync"]["steps"]
        if "BUDGET_MIN=" in (st.get("run") or "")]
assert len(lamp) == 1, f"用时灯应当只有一处 BUDGET_MIN, 找到 {len(lamp)}"
budget = int(re.search(r"BUDGET_MIN=(\d+)", lamp[0]["run"]).group(1))
timeout = wfs[".github/workflows/daily-sync.yml"]["jobs"]["sync"]["timeout-minutes"]
assert budget == timeout, (
    f"用时灯的分母 BUDGET_MIN={budget} 和 job 的 timeout-minutes={timeout} 不一致 —— "
    "灯会按错的分母报一个假比例。改 timeout 时把灯里那个数一起改。"
)
# 灯必须是 advisory: 用时长不是故障, 天天红等于没有灯(D-053)
assert "exit 1" not in lamp[0]["run"], "用时灯不许判红 —— 它是预告不是故障"
# 分母对了还不够, 分子也得对(代班 review on #145: 上一版只钉了分母, 这个修法能
# 悄悄退回去)。记时刻必须是【第一步】, 灯必须【紧挨着失败聚合步】——
# 中间或后面多塞几步, 报出来的用时就系统性地偏小, 灯就晚喊甚至不喊。
ds_steps = wfs[".github/workflows/daily-sync.yml"]["jobs"]["sync"]["steps"]
assert "TV_JOB_STARTED_AT" in (ds_steps[0].get("run") or ""), (
    "记开跑时刻必须是第一步 —— 排在 checkout/pip 之后, 分子就少算了装环境那一段")
names = [st.get("name", "") for st in ds_steps]
li = next(i for i, st in enumerate(ds_steps) if "BUDGET_MIN=" in (st.get("run") or ""))
ai = next(i for i, n in enumerate(names) if n.startswith("Fail job on any sync failure"))
assert li == ai - 1, (
    f"用时灯要紧挨在失败聚合步前面(现在灯在第 {li+1} 步, 聚合在第 {ai+1} 步) —— "
    "中间再插步骤, 它们的用时就不算进分子了")
print(f"  ✓ 用时灯分母 {budget}min == daily-sync 的 timeout-minutes")

# ② 看门狗盯全每个带 schedule 的 workflow
wd_path = ".github/workflows/sync-watchdog.yml"
assert wd_path in wfs, "看门狗 workflow 不见了 —— cancelled / cron 没触发就又没人知道了"
# ⚠️ 判据【不能】是"文件里有没有这个字符串" —— 注释掉的一行仍在文件里, 那正是本 PR
#    在 skip_on_cron 那几处修掉的"被注释喂饱"(代班 review on #144 指出这里犯了同一个)。
#    用 ast 把 WATCHED 那个字面量真解析出来, 注释掉一项会立刻少一项。
import ast, textwrap
wd_py = next(st["run"] for st in wfs[wd_path]["jobs"]["watch"]["steps"]
             if st.get("run") and "WATCHED" in st["run"])
tree = ast.parse(textwrap.dedent(
    re.search(r"python - <<'PY'\n(.*?)\n\s*PY\s*$", wd_py, re.S).group(1)))
watched_node = next(n.value for n in ast.walk(tree)
                    if isinstance(n, ast.Assign)
                    and any(getattr(t, "id", None) == "WATCHED" for t in n.targets))
watched = {entry[0] for entry in ast.literal_eval(watched_node)}   # (文件名, 人话名字[, 窗口小时数])
scheduled = set()
for f, doc in wfs.items():
    # PyYAML 会把裸 on: 解析成 True(YAML 1.1 的 y/n/on/off), 两种键都认
    trig = (doc or {}).get("on", (doc or {}).get(True)) or {}
    if isinstance(trig, dict) and "schedule" in trig:
        scheduled.add(pathlib.Path(f).name)
scheduled.discard(pathlib.Path(wd_path).name)   # 看门狗不盯自己
assert scheduled, "一个带 schedule 的 workflow 都没找到 —— 解析姿势变了?"
missing = sorted(n for n in scheduled if n not in watched)
assert not missing, (
    f"这些带 schedule 的 workflow 不在看门狗的 WATCHED 名单里: {missing} —— "
    "它们的 cron 哪天停了不会有人知道, 而看门狗照样报绿。"
)
print(f"  ✓ 看门狗盯全了 {len(scheduled)} 个定时 workflow: {' '.join(sorted(scheduled))}")
