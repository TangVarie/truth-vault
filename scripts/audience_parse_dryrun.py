#!/usr/bin/env python3
"""B 族 5 个按需项目的「观众分析」原文, 拿夜跑同一个解析函数空跑一遍, 只数数 (批 4 ⑩b, D-169 ⑦ / W-65 第 1 行)。

为什么要它: HXZ_FB / HXZ_QD / NRT_phase2 / NRT_phase3 / NUC_phase1 的飞书表连不上 (TableIdNotFound, D-050 起), 原文只在库里的
raw_extra['观众分析'] (12-01 只读: 149 / 155 / 302 / 596 / 652 格有字, 81 / 83 / 115 / 265 / 293 格带 %)。12-21 要定 B 族回不回填、
校准表怎么做, 得先知道同一个解析函数 (_common.parse_audience_analysis, 和夜跑同步是同一个函数对象) 在这批原文上能解出多少。
SQL 正则估的是 845 格左右 (836 格带 % + 9 格只有数字没有 %), 那只是估计, 这里出的数才算数。

只读: 客户端包一层 _ReadOnly, 只放行取数要用的那几个方法 (schema / table / select / eq / order / range / execute ……),
insert / update / upsert / delete / rpc 一调就抛; 守卫另外扫源码, 不许出现这几个方法的调用。
只出计数: 标准输出是一行全 ASCII 的 JSON, 只有各项目的整数、合计和生成时间; 不打任何格子里的字、不打 note_id。
读库失败: 退出码 3, 输出里只有异常的类名。参数不对: 退出码 2。

跑法: 只从 .github/workflows/audience-dryrun.yml 手动点 (开发会话里没有生产库的钥匙)。本地: cd scripts && python audience_parse_dryrun.py
守卫: scripts/check_audience_actual.py §4。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any

from _common import _audience_text, _iso_now, fetch_all_pages, get_supabase_client, parse_audience_analysis

TOOL = "audience-parse-dryrun"
B5 = ("HXZ_FB", "HXZ_QD", "NRT_phase2", "NRT_phase3", "NUC_phase1")
COUNTERS = ("rows_raw", "rows_pct", "rows_fullwidth_pct", "parsed", "parsed_gender", "parsed_age", "parsed_city",
            "parsed_read_only", "parsed_no_pct", "pct_not_parsed", "template_only", "gender_sum_off", "frac_gt_1",
            "parse_raised")
_DIGIT = re.compile(r"\d")
_PROJECT = re.compile(r"^[A-Za-z0-9_]{1,40}$")
_DISTS = ("gender_distribution", "age_distribution", "city_distribution")


class _ReadOnly:
    """包一层 Supabase 客户端 / 查询: 只放行取数用的方法, 写库的一调就抛。返回的东西接着包 (execute 的结果除外)。"""

    ALLOWED = frozenset({"schema", "table", "select", "eq", "in_", "not_", "is_", "order", "range", "limit", "execute"})

    def __init__(self, inner: Any) -> None:
        object.__setattr__(self, "_inner", inner)

    def __getattr__(self, name: str) -> Any:
        if name not in _ReadOnly.ALLOWED:
            raise PermissionError(f"audience_parse_dryrun is read-only: {name} is not allowed")
        attr = getattr(object.__getattribute__(self, "_inner"), name)
        if not callable(attr):
            return _ReadOnly(attr)          # postgrest 的 .not_ 是属性

        def call(*args: Any, **kwargs: Any) -> Any:
            out = attr(*args, **kwargs)
            return out if name == "execute" else _ReadOnly(out)
        return call

    def __setattr__(self, name: str, value: Any) -> None:
        raise PermissionError("audience_parse_dryrun is read-only")


def classify(cell: Any) -> dict[str, int]:
    """一格 → 这一格算进哪几个计数 (0 / 1)。空格子 (归一之后是空串) 全是 0。"""
    out = dict.fromkeys(COUNTERS, 0)
    text = _audience_text(cell).strip()
    if not text:
        return out
    out["rows_raw"] = 1
    has_pct = "%" in text
    out["rows_pct"] = int(has_pct)
    out["rows_fullwidth_pct"] = int("％" in text)
    out["template_only"] = int(not _DIGIT.search(text))
    try:
        parsed = parse_audience_analysis(cell)
    except Exception:   # noqa: BLE001 — 解析函数不该抛; 抛了也只数一下, 不让一格拖垮整份计数
        out["parse_raised"] = 1
        return out
    if not parsed:
        out["pct_not_parsed"] = int(has_pct)
        return out
    out["parsed"] = 1
    out["parsed_gender"] = int("gender_distribution" in parsed)
    out["parsed_age"] = int("age_distribution" in parsed)
    out["parsed_city"] = int("city_distribution" in parsed)
    out["parsed_read_only"] = int(not any(k in parsed for k in _DISTS))
    out["parsed_no_pct"] = int(not has_pct)
    g = parsed.get("gender_distribution") or {}
    out["gender_sum_off"] = int(bool(g) and abs(sum(g.values()) - 1.0) > 0.05)
    out["frac_gt_1"] = int(any(v > 1 for k in _DISTS for v in (parsed.get(k) or {}).values()))
    return out


def count_project(rows: list[dict]) -> dict[str, int]:
    tally = dict.fromkeys(COUNTERS, 0)
    for r in rows:
        for k, v in classify(r.get("aud")).items():
            tally[k] += v
    return tally


def run(sb: Any, projects: tuple[str, ...]) -> dict[str, Any]:
    ro = _ReadOnly(sb)
    per: dict[str, dict[str, int]] = {}
    for pid in projects:
        q = ro.schema("truth_vault").table("notes").select("note_id, aud:raw_extra->观众分析").eq("project_id", pid)
        per[pid] = count_project(fetch_all_pages(q, order_by="note_id"))
    totals = {k: sum(p[k] for p in per.values()) for k in COUNTERS}
    return {"tool": TOOL, "generated_at": _iso_now(), "projects": per, "totals": totals}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="B 族「观众分析」原文空跑解析, 只出计数 (只读)")
    ap.add_argument("--projects", default=",".join(B5), help="逗号隔开的项目代号 (缺省 = B 族 5 个)")
    try:
        args = ap.parse_args(argv)
    except SystemExit:
        return 2
    projects = tuple(p for p in args.projects.split(",") if p)
    if not projects or not all(_PROJECT.fullmatch(p) for p in projects):
        print(json.dumps({"tool": TOOL, "status": "bad_args"}))
        return 2
    try:
        sb = get_supabase_client()
        report = run(sb, projects)
    except Exception as exc:   # noqa: BLE001 — 只报类名: 异常的说明里可能带着库里的字, 公开仓的日志谁都看得到
        print(json.dumps({"tool": TOOL, "status": "read_failed", "exc_type": type(exc).__name__}))
        return 3
    print(json.dumps(report, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
