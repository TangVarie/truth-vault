# 用 AST 而不是 grep: grep 会被注释/字符串里的 "order_by=" 骗过去,
# 也读不出跨行的调用。这条是 COR-001 的防回归闸 —— 新写的调用点漏传
# order_by 会被 TypeError 挡住(运行时), 但 CI 要在合并前就拦下来。
import ast, pathlib, sys

bad = []
n = 0
for f in sorted(pathlib.Path("scripts").glob("*.py")):
    tree = ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", None)
        if name != "fetch_all_pages":
            continue
        n += 1
        kws = {k.arg for k in node.keywords if k.arg}
        has_splat = any(k.arg is None for k in node.keywords)   # **kwargs 转发
        if "order_by" not in kws and not has_splat:
            bad.append(f"{f}:{node.lineno}")
assert n >= 20, f"只扫到 {n} 个调用点 —— AST 扫描八成瞎了, 别让它假绿"
if bad:
    print("::error::以下 fetch_all_pages 调用点没传 order_by:")
    for b in bad:
        print(f"  {b}")
    sys.exit(1)
print(f"  ✓ {n} 个 fetch_all_pages 调用点全部显式传了 order_by")
