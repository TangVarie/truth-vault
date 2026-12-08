#!/usr/bin/env python3
"""CI 守卫: 新表的飞书坐标不进仓库 (W-69)。

四个库都是公开的; 11-23 交接定的规矩是表的 app_token 不进代码和日志。老的 19 份 mapping 把坐标写在 yaml 里
(已经在公开历史里, 不搬), 名单写死在下面 GRANDFATHERED (12-07 origin/main 上带字面坐标的那 19 份, 只记文件名)。

  §1 名单外的 mappings/*.yaml (含 _template.yaml) 不许写字面的 feishu_app_token / feishu_table_id
     (sync_config 顶层或 sync_config.tables 里)。新表写 sync_config.coords: db, 坐标放 truth_vault.feishu_sources。
  §2 coords: db 和字面坐标 (feishu_app_token / feishu_table_id / feishu_view_id / tables) 不能同时写, 名单里的也一样。
  §3 coords 只能写 db 或不写。
反证在 scripts/check_feishu_sources.py §7。

挡不住的: 名单里的老 mapping 再加一张字面坐标的表 (#304 那样); 坐标写进 mapping 以外的文件 (文档、PR 正文、注释);
onboard-table.yml 起草的 mapping 在 CI 之前就推到公开分支、链接打进日志 (docs/16 写了新表别用它);
飞书「关联记录」格自己带着 table_id, 原样进 notes.raw_extra (只有同步 / preflight 两个 job 打了 mask; 12-08 查过
没有 job 把整格或整个 raw_extra 打进日志, 以后谁要打印它得先想到这个)。
用法: python check_mapping_coords.py    退出码: 0 = 全过; 1 = 不过。只要 pyyaml。
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
GRANDFATHERED = frozenset({
    "ANSHEN_phase1.yaml", "BJS_phase1.yaml", "BJS_phase2.yaml", "HATHERINE_phase1.yaml", "HXZ_FB.yaml",
    "HXZ_QD.yaml", "LNKT_phase1.yaml", "NRT_phase2.yaml", "NRT_phase3.yaml", "NUC_phase1.yaml",
    "OKMAN_phase1.yaml", "RIO_phase1.yaml", "SPX_phase1.yaml", "TGV_phase1.yaml", "TUGE_phase1.yaml",
    "TXQ_phase1.yaml", "WTG_phase1.yaml", "XIWU_phase1.yaml", "XIWU_phase2.yaml",
})
ID_KEYS = ("feishu_app_token", "feishu_table_id")
COORD_KEYS = (*ID_KEYS, "feishu_view_id")


def check_one(name: str, data) -> list[str]:
    """一份 mapping (已解析) 的问题; 只报键名, 不报值。"""
    sc = (data or {}).get("sync_config") if isinstance(data, dict) else None
    if not isinstance(sc, dict):
        return []
    out: list[str] = []
    tables = sc.get("tables") or []
    rows = [sc, *(t for t in tables if isinstance(t, dict))]
    ids = sorted({k for r in rows for k in ID_KEYS if r.get(k)})
    coords = sc.get("coords")
    if coords is not None and coords != "db":
        out.append(f"{name}: §3 sync_config.coords={coords!r}, 只能写 db 或不写")
    if coords == "db":
        lit = [k for k in COORD_KEYS if sc.get(k)] + (["tables"] if tables else [])
        if lit:
            out.append(f"{name}: §2 写了 coords: db 又写了 {lit}, 二选一 (坐标只放 truth_vault.feishu_sources)")
    if ids and name not in GRANDFATHERED:
        out.append(f"{name}: §1 新表不许把 {ids} 写进仓库: 改写 sync_config.coords: db, "
                   f"坐标由 owner 填进 truth_vault.feishu_sources (docs/04 Step 2)")
    return out


def check_dir(mappings: Path) -> list[str]:
    out: list[str] = []
    for f in sorted(mappings.glob("*.yaml")):
        try:
            data = yaml.safe_load(f.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            out.append(f"{f.name}: yaml 解析不了 ({type(exc).__name__})")
            continue
        out.extend(check_one(f.name, data))
    return out


def main() -> int:
    bad = check_dir(ROOT / "mappings")
    if bad:
        print("❌ 新表的飞书坐标不进仓库 (W-69):\n  " + "\n  ".join(bad))
        return 1
    n = len(list((ROOT / "mappings").glob("*.yaml")))
    print(f"✅ {n} 份 mapping: 名单外没有字面坐标, coords 写法都对 (名单 {len(GRANDFATHERED)} 份)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
