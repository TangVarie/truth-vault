import sys
from pathlib import Path
import yaml

REQUIRED = {"project_id", "field_mapping"}
rc = 0
for f in Path("mappings").glob("*.yaml"):
    if f.name == "_template.yaml":
        continue
    try:
        data = yaml.safe_load(f.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        print(f"{f}: YAML parse error: {exc}")
        rc = 1
        continue
    missing = REQUIRED - set(data.keys())
    if missing:
        print(f"{f}: missing required keys: {missing}")
        rc = 1
    if data.get("project_id") != f.stem:
        print(f"{f}: project_id={data.get('project_id')!r} doesn't match filename")
        rc = 1
    # D-062 (2026-09-17): 判爆只看评论数, 全项目统一 —— 项目级互动量阈值整个作废。
    for bad in ("tier_thresholds", "tier_threshold_override"):
        if bad in data:
            print(f"{f}: 含已废键 {bad} (D-062: 判爆只看评论数, 项目级互动量阈值作废)"); rc = 1
    for dname, d in ((data.get("direction_decomposition") or {}).items()):
        if isinstance(d, dict) and "tier_threshold_override" in d:
            print(f"{f}: 方向「{dname}」还有 tier_threshold_override (已废, D-062)"); rc = 1
    # 评估中 是 20~50 条评论的正式档位, 不是 未知 —— 映成 未知 会让它被数值推断越权。
    for r in ((data.get("tier_extraction") or {}).get("rules") or []):
        if "评估中" in (r.get("match_contains") or []) and r.get("tier") != "评估中":
            print(f"{f}: 评估中 映成了 {r.get('tier')!r}, 必须是 评估中 (D-062)"); rc = 1
    # D-056 续(2026-09-17): 结构性产不出的要害字段可带理由声明豁免。这里只把关形状和
    # "声明产不出却映了列"的矛盾; 字段名是否是要害字段由 python job 的 D-056 步骤对着引擎的
    # _REQUIRED_CAPABILITIES 核(名单只住引擎一份)。
    ca = data.get("capabilities_absent")
    if ca is not None:
        if not isinstance(ca, dict) or not ca or not all(
                isinstance(k, str) and isinstance(v, str) and v.strip() for k, v in ca.items()):
            print(f"{f}: capabilities_absent 必须是 {{要害字段: 理由}} 且理由非空 (D-056 续)"); rc = 1
        else:
            clash = sorted(set(ca) & set((data.get("field_mapping") or {}).values()))
            if clash:
                print(f"{f}: capabilities_absent 声明 {clash} 产不出, field_mapping 却映了列到它 —— 二选一"); rc = 1
    print(f"{f}: OK")
sys.exit(rc)
