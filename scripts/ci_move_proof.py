"""
ci_move_proof.py —— 把 ci.yml 的内联 heredoc 块【逐字】搬进 scripts/check_*.py 时, 开 PR 前跑的等价证明(D-075 / G6)。

    python scripts/ci_move_proof.py origin/main      # 比的是 origin/main 的 ci.yml 和工作区; 在仓库里哪个目录跑都行

它要证明的是「CI 还在查同样的东西」, 逐条:
  (a) ci.yml 的顶层键、每个 job 除 steps 以外的键都没动; 每个 job 的步骤数没变。
  (b) 除了下面两类, 每一步都和基线一模一样:
      · Compile all scripts: 只许【加】py_compile 条目(scripts/ 下真有的 .py), 一条都不许少, 别的键不许动;
      · 被搬的步骤, 见 (c)。
  (c) 被搬的步骤只有 run 变了: 旧 run 恰好是一整块 python - <<'PY' … PY, 新 run 恰好是 python check_x.py
      (可带行尾注释), working-directory 必须是 scripts —— 这样 cwd 和 import 目录都不变
      (sys.path[0] 从 '' 变成 scripts 的绝对路径, 指的是同一个目录)。
  (d) scripts/check_x.py 标记行以下的文本和旧 heredoc 正文逐字节相同; 标记行以上只许有一个模块 docstring(ast 查),
      前两行不许有 coding 声明(# -*- coding: … -*-: 它改的是整个文件的解码, 正文逐字相同也会读成别的字, ast 看不见注释)。
  (e) 标记行里写的 sha 是真的: 那个提交里同名步骤的 run 和基线逐字相同。
另外把正文里【读】__file__ / sys.argv / sys.path、调 chdir、import subprocess 的地方列出来要人看一眼(不判红):
  这几样在「stdin 喂 heredoc」和「跑文件」两种跑法下不一样。

挡【不】住: 合并以后脚本照样会被改 —— 这只是 PR 时的证明。基线换了(别人先合了改这两块的 PR)就对新基线重跑,
  漏搬的改动会在 (d) 红。

退出码: 0 = 证明成立; 1 = 至少一条不成立(逐条打印); 2 = 没给基线 ref, 或者读不到 <ref>:ci.yml。只读, 不碰库, 不联网。
"""
from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CI = ".github/workflows/ci.yml"
COMPILE = "Compile all scripts"
HEREDOC = re.compile(r"python - <<'PY'\n(.*)\nPY\n", re.S)
OPENER = "<<'PY'"   # 和 check_system_map.py 的 G2 数的是同一个串
CALL = re.compile(r"python (check_[a-z0-9_]+\.py)(?:\s+#.*)?")
CODING = re.compile(r"[ \t\f]*#.*?coding[:=]")   # PEP 263 的 coding 声明, 只在前两行起作用
MARKER = re.compile(r"^# ── 以下逐字搬自 ci\.yml「(.+)」的内联块 \(([0-9a-f]{7,40})\), 一字未改 .*──\n", re.M)


def _ci_at(ref: str) -> tuple[str, dict]:
    text = subprocess.check_output(["git", "show", f"{ref}:{CI}"], cwd=ROOT).decode("utf-8")
    return text, yaml.safe_load(text)


def _without(d: dict, key: str) -> dict:
    return {k: v for k, v in d.items() if k != key}


def _needs_a_look(body: str) -> list[str]:
    tree = ast.parse(body)
    sys_names = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.Import)
                 for a in n.names if a.name == "sys"}
    hits = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and n.id == "__file__":
            hits.add("__file__")
        elif (isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and n.attr in ("argv", "path")
              and isinstance(n.value, ast.Name) and n.value.id in sys_names):
            hits.add(f"sys.{n.attr}")
        elif isinstance(n, ast.Attribute) and n.attr == "chdir":
            hits.add("chdir")
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            if any(m.split(".")[0] == "subprocess" for m in mods):
                hits.add("subprocess")
    return sorted(hits)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    base = sys.argv[1]
    try:
        old_text, old = _ci_at(base)
    except subprocess.CalledProcessError:
        print(f"读不到 {base}:{CI} —— 基线 ref 写对了吗? (先 git fetch origin)")
        return 2
    new_text = (ROOT / CI).read_text(encoding="utf-8")
    new = yaml.safe_load(new_text)
    fails: list[str] = []
    moved: list[str] = []

    if _without(old, "jobs") != _without(new, "jobs"):
        fails.append("(a) 顶层键变了")
    if list(old.get("jobs") or {}) != list(new.get("jobs") or {}):
        fails.append("(a) job 列表变了")
    for j in old.get("jobs") or {}:
        if j not in (new.get("jobs") or {}):
            continue
        oj, nj = old["jobs"][j], new["jobs"][j]
        if _without(oj, "steps") != _without(nj, "steps"):
            fails.append(f"(a) job {j}: steps 以外的键变了")
        os_, ns = oj.get("steps") or [], nj.get("steps") or []
        if len(os_) != len(ns):
            fails.append(f"(a) job {j}: 步骤数 {len(os_)} → {len(ns)}")
            continue
        for i, (a, b) in enumerate(zip(os_, ns)):
            if a == b:
                continue
            where = f"{j}#{i}「{a.get('name')}」"
            if a.get("name") == COMPILE:
                oa, nb = set(a.get("run", "").split()), set(b.get("run", "").split())
                if _without(a, "run") != _without(b, "run"):
                    fails.append(f"(b) {where}: run 以外的键变了")
                if oa - nb:
                    fails.append(f"(b) {where}: py_compile 清单少了 {sorted(oa - nb)}")
                odd = sorted(x for x in nb - oa
                             if not (x.startswith("scripts/") and x.endswith(".py") and (ROOT / x).is_file()))
                if odd:
                    fails.append(f"(b) {where}: py_compile 清单只许加 scripts/ 下真有的 .py, 多了 {odd}")
                continue
            if _without(a, "run") != _without(b, "run"):
                fails.append(f"(c) {where}: run 以外的键变了")
                continue
            m = HEREDOC.fullmatch(a.get("run") or "")
            c = CALL.fullmatch((b.get("run") or "").strip())
            if not (m and c):
                fails.append(f"(c) {where}: 不是「一整块 heredoc → 一行 python check_x.py」的改动")
                continue
            if a.get("working-directory") != "scripts":
                fails.append(f"(c) {where}: working-directory 不是 scripts, 搬出去以后 cwd / import 目录会变")
                continue
            body = m.group(1) + "\n"
            f = ROOT / "scripts" / c.group(1)
            if not f.is_file():
                fails.append(f"(d) {where}: scripts/{c.group(1)} 不存在")
                continue
            src = f.read_text(encoding="utf-8")
            mk = MARKER.search(src)
            if not mk:
                fails.append(f"(d) scripts/{c.group(1)}: 找不到标记行「# ── 以下逐字搬自 ci.yml「…」的内联块 (<sha>), 一字未改 … ──」")
                continue
            if src[mk.end():] != body:
                fails.append(f"(d) scripts/{c.group(1)}: 标记行以下 != 基线里「{a.get('name')}」的 heredoc 正文")
                continue
            pre = ast.parse(src[:mk.start()]).body
            if not (len(pre) <= 1 and all(isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)
                                          and isinstance(n.value.value, str) for n in pre)):
                fails.append(f"(d) scripts/{c.group(1)}: 标记行以上有代码(只许一个模块 docstring)")
                continue
            if any(CODING.match(ln) for ln in src.splitlines()[:2]):
                fails.append(f"(d) scripts/{c.group(1)}: 前两行有 coding 声明, 它会改整个文件的解码方式, 去掉")
                continue
            if mk.group(1) != a.get("name"):
                fails.append(f"(e) scripts/{c.group(1)}: 标记行写的步骤名「{mk.group(1)}」和 ci.yml 里的不一样")
                continue
            try:
                _, at = _ci_at(mk.group(2))
            except subprocess.CalledProcessError:
                fails.append(f"(e) scripts/{c.group(1)}: 标记行写的 {mk.group(2)} 不是本仓里的提交")
                continue
            then = [s for s in (at.get("jobs", {}).get(j, {}).get("steps") or []) if s.get("name") == a.get("name")]
            if [s.get("run") for s in then] != [a.get("run")]:
                fails.append(f"(e) scripts/{c.group(1)}: {mk.group(2)} 里「{a.get('name')}」的 run 和基线不一样")
                continue
            look = _needs_a_look(body)
            moved.append(f"{j}「{a.get('name')}」→ scripts/{c.group(1)} "
                         f"(正文 {len(body.encode('utf-8')):,} 字节, 标记行 sha {mk.group(2)}"
                         + (f"; 要人看一眼: {', '.join(look)}" if look else "") + ")")

    for line in moved:
        print("逐字搬出:", line)
    ob, nb_ = len(old_text.encode("utf-8")), len(new_text.encode("utf-8"))
    print(f"ci.yml {ob:,} → {nb_:,} 字节 ({nb_ - ob:+,}); heredoc 块 {old_text.count(OPENER)}"
          f" → {new_text.count(OPENER)}; 对比基线 {base}")
    if not moved and not fails:
        fails.append("一个被搬的步骤都没找到 —— 基线 ref 对吗?")
    if fails:
        print("❌ 证明不成立:")
        for x in fails:
            print("  " + x)
        return 1
    print(f"✅ 证明成立: {len(moved)} 块逐字搬出, 其余步骤原样")
    return 0


if __name__ == "__main__":
    sys.exit(main())
