import glob, sys, yaml
OK = {"name", "run", "uses", "with", "env", "id", "if", "shell",
      "working-directory", "continue-on-error", "timeout-minutes"}
bad = []
for f in sorted(glob.glob(".github/workflows/*.yml") + glob.glob(".github/workflows/*.yaml")):
    wf = yaml.safe_load(open(f, encoding="utf-8"))
    for jname, job in (wf.get("jobs") or {}).items():
        for i, st in enumerate(job.get("steps") or []):
            if not isinstance(st, dict):
                bad.append(f"{f} · {jname} · 第 {i+1} 步不是 mapping: {st!r:.60}"); continue
            for k in st:
                if k not in OK:
                    bad.append(f"{f} · {jname} · 第 {i+1} 步有非法 key {k!r} —— 名字里的冒号没加引号?")
            if ("run" in st or "uses" in st) and "name" not in st and "uses" not in st:
                bad.append(f"{f} · {jname} · 第 {i+1} 步没有 name")
if bad:
    sys.exit("workflow step 的 key 不合法(GitHub 会拒掉整份 workflow, 一个 job 都不跑):\n  - "
             + "\n  - ".join(bad))
print("  ✓ 所有 workflow 的 step key 合法, 带冒号的步骤名都加了引号")
