# TV-04: 合成展示数据本身是【有意的产品决策】(团队知情), 不删。
# 但它的边界必须守住: /console 是内部验收口径, 一旦它引了合成层,
# 用来判断"做得怎么样"的数字就假了。
# 顺带钉住模块注释说实话 —— 上一版写"only imported by app/board/page.tsx",
# 而首页 app/page.tsx 同样引了它, 外部评测就是被这句注释误导的。
import pathlib, re
app_dir = pathlib.Path("dashboard/app")
importers = sorted(
    str(p.relative_to("dashboard")) for p in app_dir.rglob("*.tsx")
    if "applyPublicBoardAdjustments" in p.read_text(encoding="utf-8")
)
assert importers, "前提不成立: 没找到任何引用方"
leaked = [f for f in importers if "/console/" in f]
assert not leaked, f"/console 引了对外合成层, 内部验收口径被污染: {leaked}"

doc = pathlib.Path("dashboard/lib/public-board-adjustments.ts").read_text(encoding="utf-8")
assert "imported only by" not in doc, \
    "注释又写回了'only imported by …' —— 它是假的, 首页也引了 (TV-04)"
for f in importers:
    stem = f.split("/")[-2] if f.endswith("page.tsx") else f
    assert stem in doc or f in doc, \
        f"引用方 {f} 没有写进模块注释 —— 注释与实际引用方必须一致 (TV-04)"
print(f"TV-04: 引用方 {importers}; /console 干净; 注释与实际一致")
