# onboard-table.yml 手里有 contents:write, 且它的输入是网页表单里的自由
# 文本(project_id / 飞书链接 / 批量清单)。`${{ inputs.x }}` 直接写进 run:
# 时, 这些文本是被**当成 shell 源码拼进脚本**的 —— 一条带反引号或分号的
# "表名"就能在 runner 上执行任意命令并 push。走 env: 之后它只是个变量值。
#
# 判据是**被禁止的形态**: 任何 run: 块里不许出现 ${{ inputs.* }} /
# ${{ github.event.inputs.* }}。secrets 同理(还会顺带泄进日志)。
import re, sys
import yaml

BAD = re.compile(r"\$\{\{\s*(inputs\.|github\.event\.inputs\.|secrets\.)")
bad = []
for path in (".github/workflows/onboard-table.yml",):
    wf = yaml.safe_load(open(path, encoding="utf-8"))
    for job_name, job in (wf.get("jobs") or {}).items():
        for idx, step in enumerate(job.get("steps") or []):
            script = step.get("run")
            if script and BAD.search(script):
                where = step.get("name") or f"step #{idx}"
                bad.append(f"{path} / {job_name} / {where}: "
                           f"{BAD.search(script).group(0)}…")
if bad:
    print("以下 run: 块把不可信输入直接插进了 shell —— 改走 step 的 env::")
    for b in bad:
        print("  ✗ " + b)
    sys.exit(1)
print("  ✓ 接表 workflow 的 dispatch 输入 / secrets 都走 env, 没插进 shell")
