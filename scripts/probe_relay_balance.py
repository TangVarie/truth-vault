#!/usr/bin/env python3
"""问一次中转站: 用手上这把钥匙, 能不能免费读到还剩多少额度 (L-24)。gateway-probe 勾了 balance 时跑。

只发 GET, 不调模型, 不花钱。本仓的 Actions 日志谁都能看, 所以只打: 哪个接口、http 码、是不是 JSON、认得的字段在不在
和是哪一类 (数字 / 真假 / 空), 从不打数字本身、地址、域名、钥匙、报错原文和不认得的字段名。

用法: python scripts/probe_relay_balance.py primary|backup|both
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request

TIMEOUT_S = 15
MAX_BYTES = 200_000
UNLIMITED_USD = 100_000_000        # new-api: 不限额的令牌, 账单接口回这个占位数
TARGETS = {"primary": ("ANTHROPIC_BASE_URL", "ANTHROPIC_API_KEY"),
           "backup": ("ANTHROPIC_BASE_URL_BACKUP", "ANTHROPIC_API_KEY_BACKUP")}
# new-api / one-api 用 sk- 钥匙能问的三个 + 要账户令牌的一个 (没有就回 success=否) + 别家常见的两个
FIELDS = {
    "/api/usage/token/": ("total_available", "total_granted", "total_used", "unlimited_quota", "expires_at",
                          "user_quota", "user_quota.total_available", "user_quota.total_used"),
    "/v1/dashboard/billing/subscription": ("hard_limit_usd", "soft_limit_usd", "system_hard_limit_usd", "access_until"),
    "/v1/dashboard/billing/usage": ("total_usage",),
    "/api/user/self": ("success", "quota", "used_quota"),
    "/api/status": ("success", "version", "quota_per_unit", "display_in_currency", "quota_display_type"),
    "/v1/usage": ("balance", "remaining", "unit"),
    "/user/balance": ("is_available", "balance_infos"),
}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """不跟跳转: 钥匙只交给配好的那个地址。"""

    def redirect_request(self, *_a, **_k):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def root_of(base: str) -> str:
    base = base.strip().rstrip("/")
    return base[:-3].rstrip("/") if base.endswith("/v1") else base


def kind(value) -> str:
    """一个值是哪一类。只有类别, 没有值。"""
    if value is None:
        return "空"
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, (int, float)):
        return "不限额的占位数" if value >= UNLIMITED_USD and value % UNLIMITED_USD == 0 else "数字"
    return {str: "字", list: "列表", dict: "一段"}.get(type(value), "别的")


def describe(path: str, body) -> str:
    """认得的字段各是哪一类; new-api 把它们包在 data 里, 拆一层。"""
    if not isinstance(body, dict):
        return "JSON, 不是一段"
    inner = {**body, **body["data"]} if isinstance(body.get("data"), dict) else body
    if isinstance(inner.get("user_quota"), dict):          # 新版 new-api: 钥匙允许查账户额度时, 账户余额在这一段里
        inner = {**inner, **{f"user_quota.{k}": v for k, v in inner["user_quota"].items()}}
    seen = [f"{name}={kind(inner[name])}" for name in FIELDS[path] if name in inner]
    return "、".join(seen) or "JSON, 没有认得的字段"


def ask(root: str, key: str, path: str) -> str:
    url = root + path
    if path.endswith("/billing/usage"):
        today = dt.datetime.now(dt.timezone.utc).date()
        url += f"?start_date={today - dt.timedelta(days=90)}&end_date={today + dt.timedelta(days=1)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}", "Accept": "application/json",
                                               "User-Agent": "balance-probe/1"})
    try:
        with _OPENER.open(req, timeout=TIMEOUT_S) as resp:
            code, raw = resp.status, resp.read(MAX_BYTES)
    except urllib.error.HTTPError as exc:
        return f"http={exc.code}"
    except Exception as exc:  # noqa: BLE001 — 报错原文里有地址, 只留类名
        return f"没连上 ({type(exc).__name__})"
    try:
        return f"http={code} · {describe(path, json.loads(raw))}"
    except ValueError:
        return f"http={code} · 不是 JSON"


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
        for path in FIELDS:
            print(f"[{label}] {path} · {ask(root_of(base), key, path)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
