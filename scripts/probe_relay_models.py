#!/usr/bin/env python3
"""问一次中转站: 用手上这把钥匙能用哪些模型、价目表上各是什么价。gateway-probe 勾了 list_models 时跑。

只发 GET, 不调模型, 不花钱。本仓的 Actions 日志谁都能看, 所以只打模型名和价目表上的折算价,
从不打地址、域名、钥匙、报错原文和分组的名字。

折算价的算法和 sanshengliubu context_card/settings.py 里 PRICE_PER_M 上面写的一样 (美元 / 百万 token):
输入 = 2 × 模型倍率 × 分组倍率 (这个模型能走的分组里最贵的那个), 输出 = 输入 × 补全倍率。

用法: python scripts/probe_relay_models.py primary|backup|both
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

from probe_relay_balance import _OPENER, TARGETS, TIMEOUT_S, root_of

MAX_BYTES = 5_000_000
# 只打像模型名的: 别的字样 (中转站自己起的说明、网址) 一律不进公开日志
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/\[\]-]{0,63}")


def get_json(root: str, path: str, key: str) -> tuple[str, object]:
    """(一句结果, 内容或 None)。报错只留类名和 http 码。"""
    req = urllib.request.Request(root + path, headers={
        "Authorization": f"Bearer {key}", "Accept": "application/json", "User-Agent": "models-probe/1"})
    try:
        with _OPENER.open(req, timeout=TIMEOUT_S) as resp:
            code, raw = resp.status, resp.read(MAX_BYTES)
    except urllib.error.HTTPError as exc:
        return f"http={exc.code}", None
    except Exception as exc:  # noqa: BLE001 — 报错原文里有地址, 只留类名
        return f"没连上 ({type(exc).__name__})", None
    try:
        return f"http={code}", json.loads(raw)
    except ValueError:
        return f"http={code} · 不是 JSON", None


def printable(name: str, root: str) -> bool:
    """能不能打进公开日志: 要像模型名, 不是网址, 也不带中转站自己的域名。"""
    site = ".".join((urllib.parse.urlsplit(root).hostname or "").split(".")[-2:])
    return bool(MODEL_NAME.fullmatch(name)) and "://" not in name and not (site and site in name.lower())


def model_names(body, root: str = "") -> list[str]:
    rows = body.get("data") if isinstance(body, dict) else None
    names = {str(r.get("id") or "") for r in rows if isinstance(r, dict)} if isinstance(rows, list) else set()
    return sorted(n for n in names if printable(n, root))


def _num(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def prices(body, root: str = "") -> dict[str, str]:
    """new-api 的 /api/pricing → {模型: 一句价}。认不出的形状回空表。"""
    rows = body.get("data") if isinstance(body, dict) else None
    if not isinstance(rows, list):
        return {}
    ratios = body.get("group_ratio") if isinstance(body.get("group_ratio"), dict) else {}
    out: dict[str, str] = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        name = str(r.get("model_name") or "")
        if not printable(name, root):
            continue
        groups = [g for g in (r.get("enable_groups") or []) if isinstance(g, str)]
        mine = [v for v in ((_num(ratios.get(g))) for g in (ratios if "all" in groups else groups)) if v is not None]
        top = max(mine) if mine else 1.0
        if r.get("quota_type") == 1:
            per_call = _num(r.get("model_price"))
            out[name] = "按次计价" if per_call is None else f"按次 ${per_call * top:.4g}"
            continue
        ratio, completion = _num(r.get("model_ratio")), _num(r.get("completion_ratio"))
        if ratio is None:
            continue
        price_in = 2 * ratio * top
        out[name] = f"${price_in:.4g} / ${price_in * (completion if completion is not None else 1):.4g}"
    return out


def main(argv: list[str]) -> int:
    which = argv[0] if argv else "primary"
    if which not in (*TARGETS, "both"):
        print("target 只认 primary / backup / both")
        return 2
    for label, (url_env, key_env) in TARGETS.items():
        if which not in (label, "both"):
            continue
        base, key = os.environ.get(url_env, "").strip(), os.environ.get(key_env, "").strip()
        if not base.startswith("https://") or not key:
            print(f"[{label}] 没配 (地址或钥匙缺一个, 或者不是 https) → 跳过")
            continue
        root = root_of(base)
        said, body = get_json(root, "/v1/models", key)
        mine = model_names(body, root)
        print(f"[{label}] 这把钥匙能用的模型 · {said} · {len(mine)} 个", flush=True)
        priced_said, priced_body = get_json(root, "/api/pricing", key)
        table = prices(priced_body, root)
        print(f"[{label}] 价目表 · {priced_said} · {len(table)} 个 (美元 / 百万 token: 输入 / 输出)", flush=True)
        for name in mine:
            print(f"[{label}]   {name} · {table.get(name, '价目表里没有')}")
        others = sorted(set(table) - set(mine))
        if others:
            print(f"[{label}] 价目表上有、这把钥匙用不了的 {len(others)} 个:")
            for name in others:
                print(f"[{label}]   {name} · {table[name]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
