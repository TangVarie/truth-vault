import glob, os, pathlib, re, subprocess, sys, yaml
# 扫【所有】workflow, 不只 daily-sync: D-073 把特征层拆去 features-sync.yml 之后,
# 只盯 daily-sync 会让新文件那一行的写法完全不受这条纪律约束(daily-sync 剩 2 行仍够下限)。
gate_lines = []
for f in sorted(glob.glob("../.github/workflows/*.yml") + glob.glob("../.github/workflows/*.yaml")):
    # ci.yml 自己也提到 skip_on_cron.py(就在本守卫的 python 里), 那些不是 shell 闸行 ——
    # 不排掉的话这条守卫会去考自己的源码, 第一次跑就红在一行 `return subprocess.run(...)` 上。
    if pathlib.Path(f).name == "ci.yml":
        continue
    for l in pathlib.Path(f).read_text(encoding="utf-8").splitlines():
        if "skip_on_cron.py" in l and not l.strip().startswith("#"):
            gate_lines.append(l.strip())
assert len(gate_lines) >= 3, f"essence/curate/features 三步都该接闸, 只找到 {gate_lines}"
# ① 形态: 裸调 `cmd; rc=$?` 在 bash -e 下, 退出码 1(=照跑)会先把整步掐死。
#    D-047 的守卫只查了 "skip_on_cron.py" 这个字符串在不在, 没查退出码怎么被消费 —— 空跑了。
for l in gate_lines:
    assert not re.search(r'skip_on_cron\.py\s+"\$p"\s*;\s*rc=\$\?', l), \
        f"又写成裸调了(bash -e 会在 rc=\\$? 之前退出): {l}"
    assert ("|| rc=$?" in l) or l.startswith("if "), f"退出码没被 || / if 接住: {l}"
# ② 【真的跑】: 把 workflow 里那一行原样丢进 bash -e, 后面跟一个哨兵。
#    daily+cron → 闸说 1(照跑), 哨兵必须打印; on_demand+cron → 0; 读不出 → 2。
def sub(m): return m.get("sync_config", {}).get("sync_interval")
maps = {p.stem: yaml.safe_load(p.read_text()) or {} for p in pathlib.Path("../mappings").glob("*.yaml")
        if not p.stem.startswith("_")}
daily = next(k for k, m in maps.items() if sub(m) == "daily")
on_demand = next(k for k, m in maps.items() if sub(m) == "on_demand")
def run(line, project, scheduled):
    env = dict(os.environ, TV_SCHEDULED_RUN="true" if scheduled else "", p=project)
    r = subprocess.run(["bash", "-e", "-c", line + '; echo "SENTINEL rc=$rc"'],
                       capture_output=True, text=True, env=env)
    m = re.search(r"SENTINEL rc=(\d)", r.stdout)
    return (int(m.group(1)) if m else None), r.returncode
# 每一行都真跑一遍 —— 上一版只跑 gate_lines[0], 后面几行写坏了也照样绿。
for line in dict.fromkeys(gate_lines):
    assert run(line, daily, True)     == (1, 0), f"daily+cron 该走到哨兵且 rc=1: {line}"
    assert run(line, on_demand, True) == (0, 0), f"on_demand+cron 该 rc=0: {line}"
    assert run(line, "NO_SUCH_PROJECT_xyz", True) == (2, 0), f"读不出 mapping 该 rc=2 且不掐步: {line}"
    assert run(line, daily, False)    == (1, 0), f"显式 dispatch 也是照跑(1), 同样不能掐步: {line}"
print(f"  ✓ {len(set(gate_lines))} 种闸行原样在 bash -e 下跑通: "
      f"daily/cron→1, on_demand/cron→0, 读不出→2 ({daily}/{on_demand})")
print("\non_demand 闸 bash -e: all checks passed")
