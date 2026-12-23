import glob, pathlib, re, sys, yaml
# 不把那三个字符原样写进本文件 —— 否则本守卫自己就会把 ci.yml 弄成被拒的那种
# (第一版就栽在这儿: 把它写进了自己的步骤名里, 步骤名同样是会被求值的)。
OPEN = "$" + "{{"
EXPR = re.compile(re.escape(OPEN) + r"(.*?)\}\}", re.S)
# GitHub 的上下文根名(表达式必须从其中之一起头, 或是字面量 / 函数调用)
ROOTS = {"github", "env", "vars", "job", "jobs", "steps", "runner", "secrets",
         "strategy", "matrix", "needs", "inputs", "hashFiles", "always", "success",
         "failure", "cancelled", "contains", "startsWith", "endsWith", "format",
         "join", "toJSON", "fromJSON", "true", "false", "null"}
# 合法表达式里能出现的字符。% & 反引号之类都不在 —— 它们只会从 python/shell 串漏进来。
# ⚠️ 花括号【不放行】。上一版为了让 format('{0}', …) 过, 把 {} 加进了白名单 ——
#    结果「美元+两花括号 steps.{0}.outcome」也跟着合法了(这句不敢原样写出来, 见下),
#    那正是 run #832 那个形态换个占位
#    写法而已, 守卫等于自废(代班 review on #145)。而全仓 grep 下来【没有一处】真的
#    用 format('{0}', …), 那次放宽是拿真防护换一个假想的便利。
#    哪天真要写 format('{0}', …): 在这里【专门】放行它, 别整类放开花括号。
LEGAL = re.compile(r"^[A-Za-z0-9_.\[\]'\"(),:!=<>&|*\-+/ \t\n]*$")
# ⚠️ 走【解析后的结构】, 不扫原始文本: YAML 注释(行首 #)GitHub 根本看不到, 扫文本会
#    把它们当成真表达式误报(第一版就在 onboard-table / preflight 的注释上各冒一条)。
#    而 run: 块【内部】的 # 是字符串的一部分, GitHub 照样求值 —— 解析后它还在, 正好被查到。
def walk(node, path):
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from walk(k, path); yield from walk(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}[{i}]")
bad = []
for f in sorted(glob.glob(".github/workflows/*.yml") + glob.glob(".github/workflows/*.yaml")):
    doc = yaml.safe_load(pathlib.Path(f).read_text(encoding="utf-8"))
    for where, text in walk(doc, ""):
        for m in EXPR.finditer(text):
            raw = m.group(1)
            expr = raw.strip()
            if not expr:
                bad.append(f"{f} {where}: 空表达式"); continue
            if not LEGAL.match(raw):
                illegal = sorted({c for c in raw if not LEGAL.match(c)})
                bad.append(f"{f} {where}: 表达式里有非法字符 {illegal}: {expr[:60]!r}")
                continue
            root = re.match(r"[A-Za-z_][A-Za-z0-9_]*", expr.lstrip("!( "))
            if root and root.group(0) not in ROOTS:
                bad.append(f"{f} {where}: 上下文根名 {root.group(0)!r} 不认识: {expr[:60]!r}")
if bad:
    sys.exit("workflow 表达式不合法(GitHub 会拒掉整份 workflow, 一个 job 都不跑):\n  - "
             + "\n  - ".join(bad))
print("  ✓ 所有 workflow 的表达式: 非空 / 无非法字符 / 上下文根名都认识")
