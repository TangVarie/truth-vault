"""
sync_feishu_notes_to_truth_vault.py
═══════════════════════════════════════════════════════════════════════════

把指定项目的飞书多维表格数据 sync 到 truth_vault.notes。

用法:
    python sync_feishu_notes_to_truth_vault.py NUC_phase1
    python sync_feishu_notes_to_truth_vault.py NRT_phase3 --dry-run
    python sync_feishu_notes_to_truth_vault.py NUC_phase1 --limit 10

环境变量:
    SUPABASE_URL                    （共享 Supabase 实例 URL）
    SUPABASE_SERVICE_ROLE_KEY       （service_role，绕过 RLS）
    FEISHU_APP_ID                   （飞书应用 ID）
    FEISHU_APP_SECRET               （飞书应用 Secret）

mapping yaml 必须包含 sync_config 段提供飞书表定位:
    sync_config:
      coords: db        # 新表: 坐标从 truth_vault.feishu_sources 读 (docs/04 Step 2), 不进仓库
    老的 19 份 mapping 照旧写 feishu_app_token / feishu_table_id / feishu_view_id 字面值。

幂等性:
    note_id 是 PRIMARY KEY (= f"{project_id}_{feishu_record_id}")，
    使用 UPSERT (insert ... on_conflict='note_id') 重跑安全。
    指标每次同步写一行 metric_snapshot: window_label 是按「发布时间到这次同步」隔了多久算出来的档
    (_derive_metric_window; 没有发布时间才是 'ad_hoc'), UNIQUE(note_id, window_label, source='feishu_import'),
    同一档后写的盖掉先写的 —— 一档只留一个数。
    ⚠️ collected_at 是这次同步的时刻、window_label 是同步时刻算出来的档, 都【不是】这些数被量到的时刻:
    评论数是巡查工具更早量的 (时刻在 raw_extra 的「评论数观测时间」/「最近检查时间」), 曝光 / 阅读 / 互动是运营
    更早截的图 (截图时刻没有任何地方记)。逐次的变化在 audit_log, 按天看用视图 truth_vault.v_note_observations
    (schemas/notes_v1_27_reader_comments_observations.sql, D-078 / D-155)。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import traceback
import uuid
import time
from collections import Counter
from typing import Any, Iterator, Optional

import requests
from supabase import Client

from _common import (
    PAID_COLS,
    PAID_HIT_CLASSES,
    PAID_TIER_KEY,
    assert_db_schema_ready,
    brief_exc,
    classify_paid_element,
    derive_layer,
    ensure_account_exists,
    ensure_project_exists,
    exc_for_log,
    extract_tier,
    FeishuCoordsNotReady,
    FeishuCoordsReadError,
    feishu_tail,
    fetch_all_pages,
    get_supabase_client,
    infer_direction_from_content,
    install_public_excepthook,
    is_missing_db_object,
    load_mapping,
    make_note_id,
    map_intent,
    mask_secrets,
    notes_content_layer_supported,
    paid_cell_elements,
    parse_array,
    parse_numeric,
    parse_feishu_date,
    parse_audience_analysis,
    parse_kv_metrics,
    posthoc_done_labels,
    public_log,
    fetch_acknowledged_quarantine,
    quarantine_record,
    resolve_feishu_tables,
    scrub_feishu_coords,
    setup_logger,
    skip_on_demand_on_cron,
    update_project_date_range,
    warn_missing_migration_once,
    _audience_text,
    _direction_key,
    effective_direction_key,
    _iso_now,
    _iso_now_tz,
)
# 「1. … 2. …」写在同一行的切法 (D-085), 数铺评工单列有几条时复用 (D-150)
from sync_comments_from_raw_extra import _split_inline_items


logger = setup_logger("sync_feishu_notes")


# ═════════════════════════════════════════════════════════════════════════
# Feishu Bitable client
# ═════════════════════════════════════════════════════════════════════════

# ── 飞书接口出错怎么报、重不重试 (11-26 补) ─────────────────────────────────────────────────────────
# 11-26 夜跑 WTG_phase1 第 5 页回 HTTP 400, 日志里只有 requests 的「400 Client Error: Bad Request for url: …」:
# 飞书回包里的 code / msg 被 raise_for_status 扔了, 看不出是哪种错; 打出来的 URL 里带着 base 的 app_token、page_token,
# 进了公开的 Actions 日志(mask_secrets 认不出飞书的 token, 只能在源头不写)。现在先读回包的 code / msg 再决定重不重试,
# 报错只写 状态码 · code · msg · 第几页 · 共试几次 · log_id, 不写 URL / app_token / page_token / view_id。
# code 出自飞书文档「列出记录」的错误码表、「通用错误码」页和「频控策略」页(11-26 查):
#   · 1254607 Data not ready、1254036 Base is copying(都是 HTTP 400)、1255040(HTTP 504): 文档说等一会儿重试;
#   · 频控: HTTP 429 + 99991400(有些老接口回 HTTP 400), 回包头 x-ogw-ratelimit-reset 是还要等几秒; 1254290 TooManyRequest
#     (HTTP 200 + code);
#   · 99991663 / 99991664 token 失效: 同 401, 刷一次 token;
#   · _FEISHU_NEVER_RETRY_CODES 是重试也一样错的(token / id 不对、没权限、page_size 不对、回包太大、参数校验), 立刻报;
#   · 别的 HTTP 400(code 没见过 / 回包不是 JSON): 用同一个 page_token 只再试一次, 等 3 秒。GET 不改东西, 这一页还没
#     yield 出去, 不会重行。
# 不从第 1 页重来: 前面几页已经 yield 出去了。一次请求最多等 2 次(每次 ≤ 10 秒), 加上原有的 3 × 30 秒超时。
_FEISHU_TOKEN_CODES = frozenset({99991663, 99991664})
_FEISHU_RATE_CODES = frozenset({99991400, 1254290})
_FEISHU_TRANSIENT_CODES = frozenset({1254607, 1254036, 1255040})
_FEISHU_NEVER_RETRY_CODES = frozenset({
    1254003, 1254004, 1254005, 1254011, 1254016, 1254018, 1254024, 1254030, 1254040, 1254041, 1254042,
    1254045, 1254301, 1254302, 1254303, 91402, 99991401, 99991661, 99991672, 99992402,
})
_RETRY_WAIT_CAP_S = 10
_HTTP400_MIN_WAIT_S = 3
_FEISHU_MSG_MAX = 200
_FEISHU_LOGID_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")
_FEISHU_APP_SEG_RE = re.compile(r"/apps/([^/?#]+)")
_FEISHU_TABLE_SEG_RE = re.compile(r"/tables/([^/?#]+)")


class FeishuAPIError(RuntimeError):
    """飞书接口一次请求失败了(重试过的也算在里面)。

    str() 只有 状态码 · code · msg · 第几页 · 共试几次 · log_id, 不带 URL / app_token / page_token / view_id;
    网络错只写异常类名(requests 的异常文本里有整条 URL)。继承 RuntimeError: 原来的 except RuntimeError /
    except Exception 照常接得住。"""

    def __init__(self, op: str, *, status: int | None = None, code: int | None = None, msg: str = "",
                 page: int | None = None, attempts: int | None = 1, log_id: str | None = None, net: str | None = None):
        self.op, self.status, self.code, self.msg = op, status, code, msg
        self.page, self.attempts, self.log_id, self.net = page, attempts, log_id, net
        where = f"飞书 {op}" + (f" 第 {page} 页" if page else "")
        what = f"网络 {net}" if net else f"HTTP {status} · code={code if code is not None else '?'} · msg={msg}"
        tail = (f" · 共试 {attempts} 次" if attempts else "") + (f" · log_id={log_id}" if log_id and not net else "")
        super().__init__(f"{where}失败: {what}{tail}")


def _feishu_exc_public(exc: BaseException) -> str:
    """公开日志里飞书报错的写法 (W-69 复审, 12-08): 类名 + 飞书 code、哪个接口第几页、HTTP 状态码 (网络错是异常类名)。
    不打 msg 和 log_id: msg 是飞书回的原话, 会点到列名、回显请求里的内容 (scrub_feishu_coords 只换表标识);
    log_id 拿去飞书能查到这一次请求。本地照旧 str(exc) 全打。不是 FeishuAPIError 的只打类名 + code。"""
    if not isinstance(exc, FeishuAPIError):
        return brief_exc(exc)
    where = f"飞书 {exc.op}" + (f" 第 {exc.page} 页" if exc.page else "")
    return f"{brief_exc(exc)} · {where} · " + (f"网络 {exc.net}" if exc.net else f"HTTP {exc.status}")


def _feishu_page(data: dict, op: str, page: int) -> tuple[list, bool, str | None]:
    """code == 0 的回包拆成 (items, has_more, 下一页的 page_token)。形状不对就抛 FeishuAPIError(HTTP 200 · code=0), 不当空页。

    11-26 复审补: 老代码 data["data"].get("items", []) 在回包缺 data / data 是 null 时会抛 → 这张表算没抓到、整轮红、不盖戳
    不对账。当空页放过去的话这一晚「扫完了」, 这张表的帖全被对账报成从飞书消失了(往下是 ssll 撤回、书架、闸三)。
    items 是 null 或没有: 只在 has_more 为假时当空页(空表的最后一页, 和以前一样); has_more 为真却没有 items 或 page_token → 报。
    """
    def bad(why: str) -> FeishuAPIError:
        return FeishuAPIError(op, status=200, code=0, msg=why, page=page, attempts=None)

    body = data.get("data")
    if not isinstance(body, dict):
        raise bad("回包没有 data") from None
    items, more, token = body.get("items"), bool(body.get("has_more")), body.get("page_token")
    if items is None:
        if more:
            raise bad("回包说还有下一页, 这一页却没有 items") from None
        items = []
    elif not isinstance(items, list):
        raise bad("回包的 items 不是列表") from None
    if more and not (isinstance(token, str) and token):
        raise bad("回包说还有下一页, 却没有 page_token") from None
    return items, more, (token if more else None)


def _feishu_scrub(text: str, url: str, params: dict) -> str:
    """飞书回的 msg 里可能带着请求里的标识: 先 mask_secrets, 再把 URL 里 /apps/<app_token>、/tables/<table_id> 那两段、
    page_token、view_id 换成 <redacted>。截断要在这之后(先截再掩, 截了一半的密钥就认不出来了)。"""
    text = mask_secrets(text)
    m = _FEISHU_APP_SEG_RE.search(url or "")
    t = _FEISHU_TABLE_SEG_RE.search(url or "")
    for tok in ((m.group(1) if m else None), (t.group(1) if t else None),
                params.get("page_token"), params.get("view_id")):
        if isinstance(tok, str) and tok:
            text = text.replace(tok, "<redacted>")
    return text


def _feishu_reply(r, url: str, params: dict) -> tuple[int | None, str, dict | None, str | None]:
    """(code, msg, 回包 dict, log_id)。回包不是 JSON 对象 → (None, '(非 JSON 回包)', None, …), 原文不往外回。"""
    try:
        data = r.json()
    except Exception:  # noqa: BLE001
        data = None
    if isinstance(data, dict):
        c = data.get("code")
        code = c if isinstance(c, int) and not isinstance(c, bool) else None
        msg = _feishu_scrub(str(data.get("msg") or ""), url, params)[:_FEISHU_MSG_MAX] or "(空)"
        err = data.get("error")
        log_id = err.get("log_id") if isinstance(err, dict) else None
    else:
        data, code, msg, log_id = None, None, "(非 JSON 回包)", None
    if not log_id:
        log_id = (getattr(r, "headers", None) or {}).get("X-Tt-Logid")
    if not (isinstance(log_id, str) and _FEISHU_LOGID_RE.fullmatch(log_id)):
        log_id = None
    return code, msg, data, log_id


def _ratelimit_reset_s(r) -> int | None:
    """频控回包头 x-ogw-ratelimit-reset(还要等几秒); 没有 / 不是整数 → None。"""
    v = (getattr(r, "headers", None) or {}).get("x-ogw-ratelimit-reset")
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None


class FeishuClient:
    """Minimal Feishu Bitable read-only client.

    Caches tenant_access_token until it expires.  Not thread-safe, single
    process only.  For higher throughput see Feishu Open API rate limits
    (default 50 QPS per app for Bitable read).
    """

    AUTH_URL = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    BITABLE_RECORDS_URL = (
        "https://open.feishu.cn/open-apis/bitable/v1/apps/"
        "{app_token}/tables/{table_id}/records"
    )
    BITABLE_FIELDS_URL = (
        "https://open.feishu.cn/open-apis/bitable/v1/apps/"
        "{app_token}/tables/{table_id}/fields"
    )

    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self._token: str | None = None
        self._token_expires_at: float = 0

    def _ensure_token(self) -> str:
        if self._token and time.time() < self._token_expires_at - 60:
            return self._token
        r = requests.post(
            self.AUTH_URL,
            json={"app_id": self.app_id, "app_secret": self.app_secret},
            timeout=10,
        )
        r.raise_for_status()
        data = r.json()
        if data.get("code") != 0:
            # 只写 code / msg (同 FeishuAPIError): 整个回包进异常文字, 抓表失败那一行会把它带进公开日志
            raise RuntimeError(f"Feishu auth failed: code={data.get('code')} msg={data.get('msg')}")
        self._token = data["tenant_access_token"]
        self._token_expires_at = time.time() + data.get("expire", 7200)
        return self._token

    def _get_with_retry(
        self,
        url: str,
        headers: dict,
        params: dict,
        *,
        max_attempts: int = 3,
        op: str = "GET",
        page: int | None = None,
    ) -> dict:
        """GET 一次(带重试), 回 code == 0 的回包 dict; 失败抛 FeishuAPIError(from None, 不带 requests 的异常链)。

        11-26 补, 重试规矩(之前: 401 刷一次 token, 5xx / 超时 / 断线退避, 别的 4xx 原样回给调用方 raise_for_status,
        URL 进日志、code / msg 丢了):
          - 401 或 token 失效的 code → 刷一次 token 再试, 不占次数
          - 重试也一样错的 code(_FEISHU_NEVER_RETRY_CODES) → 立刻报
          - 429 或频控的 code → 等 x-ogw-ratelimit-reset 秒(没有这个头就 1 / 2 秒)
          - 5xx 或「等一会儿重试」的 code → 等 1 / 2 秒
          - 别的 HTTP 400(code 没见过 / 不是 JSON) → 同一个 page_token 只再试一次
          - 其余(403 / 404、HTTP 200 但 code 不认得) → 立刻报
          - 超时 / 断线 → 等 1 / 2 秒
          HTTP 400 的重试至少等 _HTTP400_MIN_WAIT_S 秒; 每次等的秒数夹在 1 ~ _RETRY_WAIT_CAP_S。最多 max_attempts 次。

        NOTE: mutates `headers` in place when refreshing the bearer token
        on 401. The caller (list_records) shares ONE headers dict across all
        pagination requests; updating in place ensures every subsequent page
        uses the fresh token instead of hitting 401 → reauth on each page.
        Don't pass a dict you need preserved as-is.
        """
        refreshed = unknown_400_retried = False
        attempt = gets = 0
        while True:
            attempt += 1
            gets += 1
            try:
                r = requests.get(url, headers=headers, params=params, timeout=30)
            except (requests.Timeout, requests.ConnectionError) as exc:
                # requests 的异常文本里是整条 URL(带 app_token): 只留类名, 也不挂异常链
                if attempt >= max_attempts:
                    raise FeishuAPIError(op, page=page, attempts=gets, net=type(exc).__name__) from None
                time.sleep(2 ** (attempt - 1))
                continue
            status = r.status_code
            code, msg, data, log_id = _feishu_reply(r, url, params)
            if 200 <= status < 300 and code == 0 and data is not None:
                return data
            if (status == 401 or code in _FEISHU_TOKEN_CODES) and not refreshed:
                # token expired mid-pagination; refresh and retry once.
                # Mutate caller's headers dict in place so subsequent
                # pages also pick up the new token (codex review
                # discussion_r3286292885 PR #12).
                refreshed = True
                self._token = None
                headers["Authorization"] = f"Bearer {self._ensure_token()}"
                attempt -= 1
                continue
            err = FeishuAPIError(op, status=status, code=code, msg=msg, page=page, attempts=gets, log_id=log_id)
            wait: int | None = None
            if code in _FEISHU_NEVER_RETRY_CODES:
                raise err from None
            if status == 429 or code in _FEISHU_RATE_CODES:
                wait = _ratelimit_reset_s(r)
                if wait is None:
                    wait = 2 ** (attempt - 1)
            elif status >= 500 or code in _FEISHU_TRANSIENT_CODES:
                wait = 2 ** (attempt - 1)
            elif status == 400 and not unknown_400_retried:
                unknown_400_retried = True
                wait = _HTTP400_MIN_WAIT_S
            if wait is None or attempt >= max_attempts:
                raise err from None
            if status == 400:
                wait = max(wait, _HTTP400_MIN_WAIT_S)
            time.sleep(max(1, min(wait, _RETRY_WAIT_CAP_S)))

    def list_records(
        self,
        app_token: str,
        table_id: str,
        view_id: str | None = None,
        page_size: int = 100,
    ) -> Iterator[dict[str, Any]]:
        """Yield records from a Feishu Bitable, paginating through all pages.

        Each yielded dict has at least:
            record_id: str         (飞书自动 ID, used as feishu_record_id)
            fields: dict           (列名 → 单元格值; 飞书 API 原生格式)

        2026-05-22 audit P1: GET 在 5xx / 网络异常时, 老代码直接 raise_for_status,
        飞书侧瞬时抖动会中断整个 sync. 加 _get_with_retry: 401 刷 token (一次),
        5xx / Timeout / ConnectionError 指数退避, 最多 3 次.
        11-26 补: 不再 raise_for_status —— 它把飞书回包的 code / msg 扔了, 报错文本里是带 app_token 的整条 URL
        (11-26 WTG 第 5 页 HTTP 400 就是这样进的公开日志)。现在 _get_with_retry 先读 code 再定重不重试
        (频控按回包头等、「等一会儿重试」的 code 退避、没见过的 HTTP 400 同一页再试一次、重试也一样错的 code 立刻报),
        失败抛 FeishuAPIError, 文本是「飞书 list_records 第 N 页失败: HTTP … · code=… · msg=… · 共试 N 次」。
        code 是 0 可回包形状不对(没有 data、说有下一页却没有 page_token)也抛, 不当空页(_feishu_page)。
        """
        token = self._ensure_token()
        url = self.BITABLE_RECORDS_URL.format(app_token=app_token, table_id=table_id)
        headers = {"Authorization": f"Bearer {token}"}
        params: dict[str, Any] = {"page_size": page_size}
        if view_id:
            params["view_id"] = view_id

        page = 0
        while True:
            page += 1
            data = self._get_with_retry(url, headers, params, op="list_records", page=page)
            items, more, next_token = _feishu_page(data, "list_records", page)
            for item in items:
                yield item

            if not more:
                break
            params["page_token"] = next_token
            # gentle rate limit
            time.sleep(0.1)

    def list_field_names(self, app_token: str, table_id: str, view_id: str | None = None,
                         page_size: int = 100) -> set[str]:
        """这张表(给了视图就按视图)现在有哪些列名。只读, 只在风控来源列闸那条路上调(外部评审 11-04 F01 复核)。

        list_records 不返回空格子, 所以「这一轮一行都没返回这一列」分不出「列改名了」和「列还在、格子全空了」;
        表结构分得出。出错同 list_records(11-26 补): 抛 FeishuAPIError, 文本里没有 URL。"""
        token = self._ensure_token()
        url = self.BITABLE_FIELDS_URL.format(app_token=app_token, table_id=table_id)
        headers = {"Authorization": f"Bearer {token}"}
        params: dict[str, Any] = {"page_size": page_size}
        if view_id:
            params["view_id"] = view_id
        names: set[str] = set()
        page = 0
        while True:
            page += 1
            data = self._get_with_retry(url, headers, params, op="list_fields", page=page)
            items, more, next_token = _feishu_page(data, "list_fields", page)
            names.update(f["field_name"] for f in items if f.get("field_name"))
            if not more:
                break
            params["page_token"] = next_token
        return names


# ═════════════════════════════════════════════════════════════════════════
# Mapping-driven row transformation
# ═════════════════════════════════════════════════════════════════════════

# R-031: autowriter 回灌 lineage 列 (docs/11 「lineage 元数据列」). autowriter "AI 写 →
# 人工审 → 发布 → 飞书回收" 闭环里, 飞书表带 6 个 _source_autowriter_* / _ai_engine /
# _exported_at 列。这些列必须:
#   (a) 被【声明】, 否则 D-021 把每条带它们的行整行 quarantine (拖垮 ingestion);
#   (b) 其中两个 UUID → 提升进 notes 的跨 schema FK 列 source_autowriter_item_id /
#       source_autowriter_version_id (schema 已有, UUID), 这样 v_model_comparison /
#       v_prompt_performance 才 JOIN 得到 autowriter.versions 出模型对比;
#   (c) 其余 4 列 (project/batch id · ai_engine · exported_at) 留 raw_extra 留痕。
# 列名固定 (不进 field_mapping, 按名特殊处理), 故对【所有】项目预声明、与具体 mapping 无关。
_LINEAGE_FK_COLS = {
    "_source_autowriter_item_id":    "source_autowriter_item_id",
    "_source_autowriter_version_id": "source_autowriter_version_id",
}
_LINEAGE_RAW_EXTRA_COLS = (
    "_source_autowriter_project_id",
    "_source_autowriter_batch_id",
    "_ai_engine",
    "_exported_at",
)
_LINEAGE_COLS = tuple(_LINEAGE_FK_COLS) + _LINEAGE_RAW_EXTRA_COLS
# 这两格的值写进 UUID 列之前先认一下 (2026-12-02): 写作台开始把稿件 ID 直接写进飞书表, 这一格谁都改得到。
# 认法和库的 UUID 输入一致 (32 位十六进制, 每 4 位后可带一个连字符, 可整体套一层花括号): 今天进得了库的
# 写法一个都不新挡, 进不了的不再往库里送。认不出的原值收在 raw_extra 的这个键下 (按飞书列名)。
_UUID_HEX = r"(?:[0-9a-fA-F]{4}-?){7}[0-9a-fA-F]{4}"
_UUID_RE = re.compile(rf"(?:{_UUID_HEX}|\{{{_UUID_HEX}\}})")
_LINEAGE_INVALID_KEY = "_lineage_id_invalid"

# 判"空占位行"用: 一条缺 raw_content 的行, 若【没有任何 note-like 实质信号】(账号/链接/曝光/
# 阅读/互动/tier), 就不是真笔记, 而是飞书多维表格的占位行或评论碎片行(只有 父记录链接 / 随贴评论 /
# 发布时间 / 蓝词 等)。NUC_1 实测这类 445 行(纯父记录占位 + 评论碎片), 每轮逐条 WARNING 刷屏无意义
# → 静默计数、收尾出一行汇总。反之: 有这些信号却缺 raw_content = 真数据异常(本该是笔记却丢了正文)
# → 仍逐条 WARNING。注: 发布时间/蓝词记录【不】算 note-like 信号(评论碎片也常带), 故不在此列。
_NOTE_DATA_SIGNALS = (
    # 2026-09-02 owner 定的口径(D-052): 一条缺正文的行算不算「本该是笔记」, 只看【反馈链接非空】。
    # 之前把 账号/曝光/阅读/互动/tier 也算信号, 结果 TUGE 的素人名册行(只有 素人编号+主页链接,
    # 64 行)被当成"丢了正文的笔记"逐条计错、把 feishu_sync 拖红。名册行不是笔记。
    "publish_url",
)

# 「运营在 tier 源里手写的假数据标记」—— 命中 → data_quality_flags.synthetic=true。
# 这是假爆款进不了飞轮的【最后一道网】(见 transform_row 的 synthetic 段: 它【独立】于
# tier 取值判定, 正因为 tier 规则的 match_contains「爆贴/爆帖」会把「伪爆帖500」误命中成 爆)。
# 为什么是正则而不是 `"伪爆贴" in s`(2026-08-28 修): 运营 帖/贴 混写 —— 库里既有的
# mapping 早就两个都收(XIWU/BJS 的 tier 规则写 ["爆贴", "爆帖"]), 但这道网只认「伪爆贴」。
# 实测 BJS_phase1 / SPX_phase1 两张表的「流量状态」写的是【帖】:
#   「伪爆帖500」→ 旧逻辑 `"伪爆贴" in "伪爆帖500"` = False → synthetic 漏标;
#   叠加 BJS 规则列序(爆帖 在 伪爆帖 之前)→ tier=爆 且 synthetic=false
#   = 人工假爆款【以真爆款身份】进飞轮 + 进看板爆款率, 正是本段注释承诺不会发生的事。
# 「伪20评」(人工补的假评论数)同属"指标不可信", 一并收 —— 这两张表的状态列就是这么写的。
_SYNTHETIC_TIER_SRC_RE = re.compile(r"伪爆[贴帖]|伪\d+评")

# ── 「评论区被人工干预」标记(2026-09-16, owner 提的信号治理)──────────────────
# owner: "一篇帖子可能标记为爆贴, 但其背后的原因是评论数过了50, 但这有可能是我们刷的,
#          所以其真实的流量一般般"。
#
# 实测这不是假设: TUGE 挂了「维护评论50条」列的爆贴, 互动量中位数是【个位数】(1/2/3/6/13);
# 同项目没挂这列的爆贴中位数 156。那一列里存的就是 50 条水军评论的完整文案。
# 同期 TUGE 的「实时数据.评论数」中位 48(卡在 50 门槛下沿), 而互动量中位 6 —— 评论和
# 互动完全脱节, 因为评论是铺的、互动是真的。
#
# 【为什么不并进 synthetic】—— 这两件事不是一回事, 合并会误伤:
#   · synthetic = 运营判定"这条是假爆款", 剔出飞轮是对的;
#   · 控评/铺评 = 运营对评论区做了运营动作, 【真爆贴也会控评】。RIO 9 条控评里 8 条同时
#     是伪爆贴500, 但 SPX 的「控评&置顶✅」挂在互动量 136 的真大爆上。
#   把控评一律判成 synthetic, 等于把真赢家从飞轮里删掉。所以【正交、另开一个 flag】。
#   synthetic 被 20 多处读(看板 v_dash_* / 飞轮通道1 ssll / 馆员 / ssll 回灌), 语义不动。
#
# 【这个 flag 是干什么用的】: 给 L2 和人看的"这条的互动量含人工成分"。训练时应当降权或
# 单列, 不应当和自然量的爆贴混在一个正例池里。
# 【两条来路语义相反, 必须分开记】(2026-09-16 codex PR#128 P1 逼出来的修正)
# 第一版只写一个布尔 comment_maintained, 把下面两类混成一个值。实测它们的互动量分布
# 正好相反(爆款内, 按来路分):
#     ① 铺评工单   n=28  p25=3    中位=13    p75=105
#     ② 起量后干预 n=39  p25=41+  中位=856~1225
#     ④ 无干预信号 n=306 p25=135  中位=303
# ② 比【完全没有干预信号】的爆款还高 3~4 倍 —— 它们是真赢家, 运营对已经爆了的帖子
# 做二次运营。把 comment_maintained=true 整体剔出训练集会删掉 39 条最真的爆款。
# 所以写 routes 数组, 让下游按来路各自决定, 而不是给一个它无法拆开的布尔。
# (comment_maintained 这个布尔保留, 语义 = "任一来路命中", 向后兼容。)
_CM_ROUTE_TICKET = "铺评工单"      # 指标可能是刷出来的 → L2 训练应剔除
_CM_ROUTE_POSTHOC = "起量后干预"   # 指标是真的, 但含人工成分 → 保留为正例, 别当特征
_CM_ROUTE_SEEDED_OK = "铺评未跨线"  # 铺了评论、但扣掉之后仍过爆线 → 真赢家, 下游一律放行 (D-084 B1)

_COMMENT_MAINTAINED_TIER_RE = re.compile(r"控评")
# 「评论状态」里的后验干预取值 —— 只有帖子已经起量了运营才会去改评/二次铺评。
# 实测: 改评发布 24 条里 20 条是爆(互动中位 512); 二次评论 5 条全是爆(中位 362)。
# ⚠️ 正因为它几乎 100% 命中爆贴, 它是【果不是因】—— 当【特征】喂给 L2 会让 AUC 虚高。
# 但它【不是】假爆款: 标了它的帖子互动量比没有任何干预信号的爆款还高。
_COMMENT_MAINTAINED_STATUS = ("改评发布", "二次评论", "改评显示")
# ① 铺评工单列: 列存在且非空即算 —— 这类列本身就是"给这条铺了多少评论"的工单。
#   2026-09-22 摘掉「评论铺设情况」(A1): 它是 RIO 的列, 22 行的取值是
#   「回收数据通过✅」17 /「已回收」3 /「已完成」2 —— 是【数据回收状态】不是评论文案
#   (对比TUGE同类列值长度中位 1253 字符 = 50 条评论正文)。运营 2026-09-17 也确认
#   "只有TUGE的表单涉及维护评论50条, 其他不会如此大量做评论"。
#   误判代价实测: 它把 RIO_phase1_recvgbrQYP7KEh(tier=爆、互动量 408、已有经验卡标注)
#   同时踢出了 L2 正例和书架。
#   ⚠️ 挡不住什么(D-051): 如果以后真有别的项目开一列叫「评论铺设情况」并往里填评论
#   文案, 这条判据认不出来 —— 新列要进 _CM_TICKET_COLS 得先看值。
#   2026-11-26 加「维护评论」: TUGE 11-25 把「维护评论50条」改名成「维护评论」(那一晚被风控来源列闸挡红, 旗子没丢)。
#   加之前先看了值(同 RIO 那次的教训): 新列 184 篇有值, 库里 168 篇旗子来自旧列的全都在新列有值, 129 篇旧 reason
#   写的行数里 128 篇和新列的行数一样; 每格中位约 20 行、一行一条、平均每行约 30 字, 和旧列一个样 → 纯改名, 同样封顶 50。
#   但「维护评论」这个名字太泛, 别的项目同名列不一定是铺的评论正文: 它只在 mapping 把它声明进 raw_extra 时才认
#   (_CM_TICKET_DECLARED_ONLY, 见 cm_ticket_cols)。SPX 11-24 起也冒出一列未声明的「维护评论」(4 篇有值, 形态一样,
#   但只有 4 篇、其中 1 篇的「维护情况」是运营没定义过的取值), 先不认; 要认就在 SPX 的 mapping 里声明这一列。
#   不认的代价今天是零(3 篇趴, 那篇大爆扣掉行数仍过线), 但没人会回头看: 所以有一道绊线(undeclared_ticket_on_positive,
#   main() 里风控来源列闸后面) —— 不认「维护评论」的表里, 未声明的「维护评论」有值、tier 是 爆/大爆、又没被别的路挡、
#   评论数扣掉它的行数不过爆线 → 整轮红、点名这几篇。红了就由工程在那张表的 mapping 里声明这一列(运营不用做什么),
#   再在 check_comment_maintained.py ⑯ 开头给那张表加一条钉(同TUGE / BJS)。
#   11-26 补: 当晚绊线照设计在 BJS_phase2 红了一次 —— 运营新开了一列「维护评论」, 一篇 11-19 发布的爆评论 67、这一格
#   20 行, 67−20=47 不过线。先看了值: 6 篇有格子(1 爆 5 趴)、每格 13-20 行、一行约 30-46 字、一行一条, 和TUGE同形 →
#   在 BJS_phase2 的 mapping 里声明了这一列(引擎当铺评工单列认, 那篇爆按 铺评工单 挡); ⑯ 开头钉了 BJS。
#   SPX_phase1 照旧不声明(那篇大爆 152−19 仍过线, 认不认都放), 由绊线看着。
#   旧名照旧全局认(含未声明), 行为不变。
#   ⚠️ 再改名: 新名字先进这里(看过值)和 _CM_TICKET_SEEDED, 再在 mapping 里声明; 旧名字别从 mapping 摘。只改 mapping
#   (两个名字都换成代码不认的第三个名字)或只从这里摘名字, 跑的时候闸是哑的(它只看 mapping 声明了、这里也认的列),
#   拦这两种改法的是 CI: check_comment_maintained.py ⑯ 开头钉住了TUGE / BJS 的 mapping 和这里的名字。
_CM_TICKET_COLS = ("维护评论50条", "维护评论")
_CM_TICKET_DECLARED_ONLY = ("维护评论",)
# 已铺条数 = 这一格里的评论行数, 封顶这个数; 数不出行数时也按这个数 (D-150, owner 2026-11-10「贴几条就是发了几条」)。
# 运营 2026-09-22 确认铺的评论计入评论数, 所以 ⑦ 减法拿它减。D-150 之前不看格子, 一律算 50。
_CM_TICKET_SEEDED = {"维护评论50条": 50, "维护评论": 50}


def cm_ticket_cols(mapping: dict) -> tuple[str, ...]:
    """这张表认哪几个名字当铺评工单列: _CM_TICKET_DECLARED_ONLY 里的只在 mapping 声明进 raw_extra 时才认, 其余全局认。
    transform_row 判 route ① 和风控来源列闸「这一轮按哪个名字读到了格子」用的是同一份, 两边不会一个认一个不认。"""
    extra = set(mapping.get("project_specific_fields_to_raw_extra") or [])
    return tuple(c for c in _CM_TICKET_COLS if c not in _CM_TICKET_DECLARED_ONLY or c in extra)


# 一行按空白切出这么多段 → 这一行不是一条评论, 是好几条用空格接成的一长串, 数不出条数 (D-150)。
# 11-10 生产: TUGE这一列 4,629 个非空行, 正常的行最多 7 段; 一长串的 35 行每行 29–65 段
# (601–1,249 字, 一格约 50 条); 8–28 段的行一行都没有。按换行硬数, 整格就这一行的算 1 条,
# 会放出 6 篇其实铺了约 50 条的 (爆 5、风控 1)。
_CM_LINE_MAX_PIECES = 10
_CM_LABEL_LINE_RE = re.compile(r"(?:【[^】]*】\s*)+")     # 整行只有【…】标签 (配图说明之类), 不是评论
# 整行只有编号 (「3.」「12、」「(4)」)。光秃秃的数字不算编号: 「666」是一条评论。
_CM_NUM_ONLY_RE = re.compile(r"[(（]?\d{1,3}(?:[)）][.、．]?|[.、．])|[(（]\d{1,3}[)）]")
# 编号: 「3.」「3、」「3．」「(3)」「（3）」「3)」, 数字前面不能是数字 (「12、」里的「2、」不算); 点号后面跟数字的是小数 (「2.5 万」「11.10」),
# 不是编号; 顿号后面跟数字照样算编号 (「2、3 天就到了」是第 2 条)。
_CM_NUM_MARK_RE = re.compile(r"(?<!\d)[(（]?\d{1,2}(?:[)）][.、．]?|[、．]|\.(?!\d))")
_CM_LEAD_LABEL_RE = re.compile(r"(?:【[^】]*】\s*)+")    # 行首的【…】标签 (「【素人评论】1、…」), 跳过再看编号


def _cm_split_numbered(line: str) -> list[str]:
    """一行 → 一条或多条。行首 (跳过【…】标签) 是编号的, 后面每碰到一个编号就切一刀, 不管连不连号、编号前是空白
    还是紧贴前文: 跳号、重新从 1 数、两种写法混在一行、某一条正文以数字开头都数得全 (Codex TV#276 和之后的对抗测试:
    以前要求 n+1 连号, 断一次后面就全粘成一条, 20 条能数成 1、2 条)。代价是正文里的「面了 3、4 家」也会切成两条 ——
    只会多算 (更挡), 不会放出去。行首没编号的走 D-085 的切法 (「… 1. … 2. …」编号前有空白、连号)。"""
    lab = _CM_LEAD_LABEL_RE.match(line)
    lead = _CM_NUM_MARK_RE.match(line, lab.end() if lab else 0)
    if not lead:
        return _split_inline_items(line)
    cuts = [m.start() for m in _CM_NUM_MARK_RE.finditer(line, lead.end())]
    if not cuts:
        return [line]
    bounds = [0, *cuts, len(line)]
    return [line[a:b].strip() for a, b in zip(bounds, bounds[1:]) if line[a:b].strip()]


def count_ticket_lines(cell: Any) -> tuple[int | None, str]:
    """铺评工单列这一格有几条评论 (D-150): (条数, 说明); 数不出 → (None, 为什么)。

    按换行切, 同一行写了好几条带编号的 (「1. … 2. …」「1、…2、…」) 再切开; 空行、只有编号的行、
    只有【…】标签的行不算。数不出: 不是文本; 有一行按空白切出 ≥ _CM_LINE_MAX_PIECES 段 (好几条用空格接成一行);
    一条都没剩下。"""
    if not isinstance(cell, str):
        return None, f"不是文本({type(cell).__name__})"
    n = 0
    for raw in cell.splitlines():
        line = raw.strip()
        if not line:
            continue
        for item in _cm_split_numbered(line):
            if _CM_NUM_ONLY_RE.fullmatch(item) or _CM_LABEL_LINE_RE.fullmatch(item):
                continue
            pieces = len(item.split())
            if pieces >= _CM_LINE_MAX_PIECES:
                return None, f"有一行是 {pieces} 段用空白接成的一长串"
            n += 1
    if not n:
        return None, "没有一行像评论"
    return n, f"数到 {n} 行"


def ticket_seeded(col: str, cell: Any) -> tuple[int, str]:
    """这一格算已铺几条 + 写进 reason 的说明 (D-150): 行数, 封顶 _CM_TICKET_SEEDED[col]; 数不出就按封顶的数。"""
    cap = _CM_TICKET_SEEDED.get(col, 0)
    n, why = count_ticket_lines(cell)
    if n is None:
        return cap, f"{why}, 数不出条数, 按 {cap} 条算"
    if n > cap:
        return cap, f"{why}, 封顶 {cap} 条"
    return n, f"{why} = 已铺 {n} 条"


# ── I-17 (2026-11-25): 方向抬不了时清掉的三列; 抬得了 = mapping 里这个方向写了至少一个要抬的列 ─────────────────
_PROFILE_LIFT_COLS = ("content_format", "target_audience", "user_pain_point", "product_focus")
_PROFILE_CLEAR_COLS = ("target_audience", "user_pain_point", "product_focus")


def direction_lifts_profile(entry: Any) -> bool:
    """direction_decomposition 里的一个方向能不能「直接抬」: 是 dict、没有 sub_directions、至少写了一个要抬的列。
    只写了 layer 的方向 (BJS_phase2 的 精品贴、HATHERINE 9 月下旬起的新方向名) 抬不了。"""
    return (isinstance(entry, dict) and "sub_directions" not in entry
            and any(entry.get(c) is not None for c in _PROFILE_LIFT_COLS))


def direction_entry(mapping: dict, raw_dir: Any) -> Optional[dict]:
    """方向原值 → direction_decomposition 里的那一条 (去掉 direction_ignore_tokens 再查); 没有 → None。"""
    if raw_dir in (None, "", []):
        return None
    e = (mapping.get("direction_decomposition") or {}).get(effective_direction_key(raw_dir, mapping))
    return e if isinstance(e, dict) else None


_COMMENTER_CODE_SPLIT_RE = re.compile(r"[\s、,，;；/]+")


def commenter_codes(cell: Any) -> list[str]:
    """「随贴评论素人」一格 → 素人编号列表 (列体检 2026-11-25 §3a #1: 这一列是发这条随贴评论的素人编号, 不是评论)。

    飞书回字符串、数字或富文本分段都认; 按空白 / 顿号 / 逗号 / 分号 / 斜杠切开, 去空, 保持原顺序、去重。
    生产 11-25: 2,003 格, 每格一个编号, 97–100% 是 1–3 位数字, 最长 7 个字。"""
    if cell in (None, "", []):
        return []
    if isinstance(cell, bool):
        return []
    if isinstance(cell, (int, float)):
        text = str(int(cell)) if float(cell).is_integer() else str(cell)
    else:
        text = _direction_key(cell)
    out: list[str] = []
    for part in _COMMENTER_CODE_SPLIT_RE.split(text):
        part = part.strip()
        if part and part not in out:
            out.append(part)
    return out

# ③ 「维护情况」多选列 —— 按【取值】判, 不是"非空即算"(运营 2026-09-22 逐值语义)。
#   运营原文: 关注=做了20条维护评论 · 重点关注⭐️=做了50条 · ✅=此帖【需要】做50条 ·
#            控评&置顶✅=已完成控评和置顶2个动作 · 已评待置顶=已控评未置顶成功。
#   2026-09-22 运营二次确认: 这些铺的评论【都算进】表里看到的评论数。
#   于是可以直接做减法, 不用再靠"互动量远低于评论数"去推:
#     带「关注」且 tier∈爆/大爆 的 14 行, 扣掉 20 条之后 12 行掉到 29~36(全部 <50 的爆贴线),
#     只有 2 行还在线上 —— 而那 2 行正是互动量 178 / 282 的真赢家。
#     算术分组与按互动量形态分的组【逐行一致】。
#   ⚠️ 这里【只记条数、不改 tier】。要不要按减法重判 tier 是 owner 的决定(见 PR #152),
#   因为同一行可能同时带「控评&置顶✅」(route ②, 按 D-060 应保留为正例)。
#   ⚠️ 只对「维护情况」生效。「关注情况」里也有「关注」「重点关注」, 但运营没给过它的
#   逐值语义(mappings 里记的是"运营手记"), 不猜 —— 它只参与下面的投流判据(🍟 是明确的)。
_CM_MULTISELECT_COL = "维护情况"
_CM_MV_TICKET = {"关注": 20, "重点关注⭐️": 50}   # 取值 → 已铺的条数
_CM_MV_POSTHOC = ("控评&置顶✅", "已评待置顶")
_CM_MV_TODO = ("✅",)        # "需要做50条" = 待办, 【不算已铺】, 一条都不减
# ② 起量后干预列: 列名里就写着【爆帖】+ 控评/置顶, 是对已起量帖子的二次运营。
#   2026-09-16 codex PR#128 P2 补: 这两列此前完全在检测视野之外 ——
#   爆帖控评置顶(HXZ_QD 3 行)全部漏网, 爆帖置顶评论(HXZ_FB 9 行)漏 5 行。
#   typed 列 pinned_comment (模板把「爆帖置顶评论」映到这里) 也算: 运营 2026-09-17 确认这列记的是
#   「第一屏有没有置顶显示」, owner 拍板并入 route ② (D-062)。判据在 transform_row 的 ④。
#   (这里以前写着「没有把 pinned_comment 收进来, 确认前不猜」—— D-062 之后就过时了, 2026-11-25 改正。)
_CM_POSTHOC_COLS = ("爆帖控评置顶", "爆帖置顶评论")
# 这两列 (和 typed 的 pinned_comment) 填的是控评 / 置顶动作的【状态标签】, 不是评论原文 (列体检 2026-11-25 §2d)。
# 生产 11-25 的取值: 成功、补控成功、交付前补控成功、控住后掉了 = 做过; 待置顶、待做评论、待安排贴主自评(回复)、
# 等解封后控评 / 待解封后控评 = 还没做; 素人退出无法回收 = 做不成。
# 只有做过的才算「起量后干预」。还没做和做不成的不算, 同「维护情况」的「✅」(需要做) 不算已铺 (D-060 / D-062 后续)。
# 以前非空即算: 按需项目补跑一次会把 28 行待办当成做过 (NUC 11、NRT3 10、HXZ_FB 4、HXZ_QD 3; 列体检数的 29 里有 1 行同时带「控住后掉了」, 算做过)。
# 判据按标签的样子 (以「待」「等」开头, 或带「无法」), 不按名单: 运营新加一个「待xx」也认得出。
# ⚠️ 挡不住什么: 一个做过的标签恰好以「待」「等」开头, 会被当成待办漏掉; 正文写成一整段的置顶评论原文照旧算做过。
# 判据本体 (posthoc_done_labels 和它的两个正则 _CM_POSTHOC_PENDING_RE / _CM_POSTHOC_SPLIT_RE) 11-25 原样挪进 _common:
# 闸二副题库的敏感性重跑判「置顶」也用同一个函数 (G-25, D-128 11-25 补), 两边口径不会漂开。

# ⑧ linkcheck 的「置顶状态」单选列 (批 4 ⑤, D-170 工程第 7 条): 我们自己的置顶评论还在不在, 机器写的。
#   置顶成功 = 这一轮评论第一页有我们的置顶; 置顶掉了 = 成功过、现在没了 (掉了之后一直是「置顶掉了」, 不退回「无置顶」);
#   无置顶 = 从来没成功过。抖音行和没看到评论页的空壳轮 linkcheck 不写这一列。
#   置顶成功 / 置顶掉了 = 做过置顶 → 起量后干预, 同「爆帖置顶评论」(D-062)。这两个值就是 linkcheck 的
#   PinStatus.ever_pinned (linkcheck xhsearch/config.py 的 PinStatus)。
#   ⚠️ 按值精确认, 不用 posthoc_done_labels: 那个函数只去掉「待…」「等…」「…无法…」, 「无置顶」会被它当成做过。
#   ⚠️ reason 是固定的一句, 不带取值 (两个取值的原字也都不出现): 同一篇会在 成功 ↔ 掉了 之间来回 (audit_log 里两个方向
#   都有几十次), 带取值的话每翻一次库里的 JSON 就变一次。这一句里也不能出现别的风控来源列的「列名」(来源列消失那道闸
#   按「列名」子串认 reason; check_comment_maintained.py ⑰j 钉住)。
#   这一列不进 risk_source_columns: 它只影响闸二敏感性那一栏 (只报告), 列没了就是这一路不判了, 不值得整轮红。
#   认不出的取值 (linkcheck 加了新值) 每晚打一行 ::warning, 只报篇数, 不挡 (见 plan_pin_status_unrecognized)。
_CM_PIN_STATUS_COL = "置顶状态"
_CM_PIN_STATUS_DONE = ("置顶成功", "置顶掉了")
_CM_PIN_STATUS_NONE = ("无置顶",)
_CM_PIN_STATUS_REASON = "linkcheck「置顶状态」记过置顶 (这一轮还在或已经掉了) = 起量后做的置顶"


def pin_status_value(cell: Any) -> Optional[str]:
    """「置顶状态」一格 → 取值 (去掉首尾空白)。单选回字符串; 也认只有一个元素的 list (元素是字符串或 {text})。
    别的形状 (多个元素、数字、字典…) → None。"""
    if isinstance(cell, list):
        if len(cell) != 1:
            return None
        cell = cell[0]
        if isinstance(cell, dict):
            cell = cell.get("text")
    return cell.strip() if isinstance(cell, str) else None

# ── 投流标记(2026-09-22 运营回填件确认「关注后续流量」是投流标记)─────────────
# 运营 2026-09-22: 🍟 = 做了小红书的薯条投流, 前面的日期是投流日期;
#                  「维护情况」留空 = 没有做维护 → 有这一列的表, 无值可判 false。
# 实测投流标记散在【三处】且互不重叠(共 20 行): 维护情况 8 · 关注情况 3 · TUGE的
# tier 源含「关注后续流量」9。只读「维护情况」漏 12/20 = 60%。
# ⚠️ 判据按【数组元素】匹配, 不扫整个 raw_extra —— 全 blob 扫 🍟 会误收 RIO 的账号昵称
# 带 🍟 的账号昵称、ANSHEN / XIWU_phase2 的评论区快照、NUC 的正文。
# 2026-10-29 (D-133) 从「元素里含 🍟 / 投流」收紧成【元素精确匹配】: 「M/D🍟」「已投流，等回收数据」、
# tier 源元素「关注后续流量」才算; 「准备投流」「不投流」、整串「关注后续流量 爆贴」这种认不出的
# 不算投流, 记 paid_marker_unrecognized, 进 SQL 的隔离视图。判据本体和常量在 _common
# (PAID_* / paid_cell_elements / classify_paid_element), SQL 那份在 notes_v1_22, 两边由
# check_paid_boost.py 逐字比对。10-29 生产 20 篇 true 全是精确值, 收紧后 0 行变化。
# 【为什么是三态不是布尔】: 无值只在【声明了这一列】的表里等于"没投流"; 没有这一列的
# 表(今天 13 张)无值只是"不知道"。写 false 会是假阴性冒充已核实 —— 同 comment_maintained。
# ⚠️ 挡不住什么(D-051): 挡不住运营投了流但一个标记都没打; 也挡不住把投流后的曝光数
# 填回「曝光量」列 —— 后者靠 audit_log 的逐夜读数对账(D-078 / D-133: 投流日期写在 🍟 里,
# 前后读数见 truth_vault.v_paid_boost_readings; metric_snapshots 每个窗口只留最后一次, 当不了基线)。
# 「维护时间」配纯数字「维护效果」(来源 B) 在 SQL 里算投流事件, 但【不】写 paid_promoted (owner Q1,
# 闸二敏感性 D-128 的数字不变)。


# 判据本体已移到 _common.skip_on_demand_on_cron —— daily-sync 里【每一步】自动处理都要用
# 同一份(D-047: 2026-08-30 之前它只挡住入库这一步, essence 标注那步没挡)。
# 这里保留同名薄别名: 既有 CI 守卫按这个名字取, 且本模块内部调用点不必改。
_skip_on_demand_on_cron = skip_on_demand_on_cron



def inherit_content_from_previous_row(
    raw_fields: dict[str, Any],
    prev_raw: dict[str, Any] | None,
    prev_id: str | None,
    spec: dict | None,
    content_col: str,
) -> tuple[dict[str, Any], dict[str, Any] | None, str | None]:
    """SPX 的录入约定(owner 2026-09-02, D-052): 一条小红书文案拿去发抖音时, 运营在那行【下面】
    加一条抖音记录, 不重复写文案 —— 正文在上一行。飞书 list_records 按视图顺序返回, 所以
    "上一行"在 sync 时是可见的, 只是没人接住。

    返回 (raw_fields', meta, reason):
      · 不是 when 指定的行 / 自己有正文       → 原样返回, meta=None, reason=None
      · 紧挨着的上一条是非 when 行且有正文    → 复制正文(+also_inherit 的列), meta 记来源与被覆盖的原值
      · 上一条还是 when 行(抖音接抖音)        → reason=inherit_prev_row_is_same_kind, 判不了, 调用方隔离
      · 没有上一条 / 上一条没正文            → reason=inherit_parent_not_found
        owner 2026-09-02: 只看挨不挨着, 与素人编号无关。"中间乱了一次"= 抖音接抖音那段, 按名字能捞出来。
    """
    if not spec:
        return raw_fields, None, None
    when = spec.get("when") or {}
    if not when or not all(_direction_key(raw_fields.get(k)) == str(v) for k, v in when.items()):
        return raw_fields, None, None
    if raw_fields.get(content_col):
        return raw_fields, None, None
    if not prev_raw:
        return raw_fields, None, "inherit_parent_not_found"
    # owner 2026-09-02: 只看【挨不挨着】。紧挨着的上一条是小红书 → 沿用; 上一条还是抖音 → 这条判不了
    # (运营说"中间乱了一次"就是这种: 两条抖音连着, 谁的文案是谁的已经说不清), 隔离并点名。
    if all(_direction_key(prev_raw.get(k)) == str(v) for k, v in when.items()):
        return raw_fields, None, "inherit_prev_row_is_same_kind"
    if not prev_raw.get(content_col):
        return raw_fields, None, "inherit_parent_not_found"
    for k in spec.get("require_same") or []:      # 可选的额外闸; SPX 不配(owner: 与素人编号无关)
        if _direction_key(raw_fields.get(k)) != _direction_key(prev_raw.get(k)):
            return raw_fields, None, f"inherit_parent_mismatch:{k}"
    out = dict(raw_fields)
    overrides: dict[str, Any] = {}
    out[content_col] = prev_raw[content_col]
    for k in spec.get("also_inherit") or []:
        if k in prev_raw:
            overrides[k] = raw_fields.get(k)
            out[k] = prev_raw[k]
    return out, {"from": prev_id, "overrides": overrides}, None


# 上一行乱了但这条以前已经继承成功过 → 沿用库里那份(2026-10-16, D-052 续)。
# 只对这两种「上一行判不了」的情况放行; 其它理由照旧隔离。
_REUSABLE_INHERIT_REASONS = ("inherit_prev_row_is_same_kind", "inherit_parent_not_found")


def fetch_previous_inheritance(client, project_id: str) -> dict[str, dict]:
    """本项目里【以前已经按 D-052 成功继承过正文】的行 → {feishu_record_id: 库里那份}。

    10-16 SPX 实况: 运营给表加了 5 列「数据整理 / 整理状态 …」, 顺手动了行序, 18 条抖音行的
    上一行不再是自己那条小红书 —— 按 owner 09-02 的口径(只看挨不挨着, 与素人编号无关)判不了,
    全被隔离; 可这 18 条前一天刚按同一口径继承成功、note 在库里好好的。这里不重新推断谁的文案
    是谁的(那正是 owner 不让做的), 只是**沿用当初已经判定过、入了库的那份**, 指标照常刷新。

    读不到库 → 返回空(退回旧行为: 照常隔离)。这道闸是放宽, 放宽的前提查不到就不放宽。
    """
    try:
        rows = fetch_all_pages(
            client.schema("truth_vault").table("notes")
            .select("note_id, raw_content, raw_extra")
            .eq("project_id", project_id)
            .not_.is_("raw_extra->>_content_inherited_from", "null"),
            order_by="note_id",
        )
    except Exception as exc:
        logger.warning("读取 %s 以前继承过的抖音行失败(%s) —— 本轮不沿用, 判不了的照常隔离。", project_id, exc_for_log(exc))
        return {}
    prefix = f"{project_id}_"
    out: dict[str, dict] = {}
    for r in rows:
        extra = r.get("raw_extra") or {}
        nid = r.get("note_id") or ""
        if not (r.get("raw_content") and extra.get("_content_inherited_from") and nid.startswith(prefix)):
            continue
        out[nid[len(prefix):]] = {"raw_content": r["raw_content"], "raw_extra": extra,
                                  "from": extra["_content_inherited_from"]}
    return out


def inherit_restore_keys(spec: dict | None, field_mapping: dict) -> dict[str, str | None]:
    """also_inherit 的每一列 → 它当初抄过来后落在 raw_extra 里的键(中间量, 如 方向 → _direction_raw)。
    落成普通列的给 None —— 沿用时复原不了, 那条就不沿用(照常隔离)。"""
    out: dict[str, str | None] = {}
    for col in (spec or {}).get("also_inherit") or []:
        tgt = field_mapping.get(col)
        out[col] = tgt if isinstance(tgt, str) and tgt.startswith("_") else None
    return out


def reuse_previous_inheritance(
    raw_fields: dict[str, Any], stored: dict | None, content_col: str,
    restore: dict[str, str | None] | None = None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """库里有这条以前继承成功的那份 → 正文和 also_inherit 的列都复原成当初继承到的, meta 带原出处并标
    reused; 没有 → (原样, None)。

    also_inherit 的列要一并复原(codex review on #193): SPX 当初连「方向」一起从上一行抄过来,
    content_format / target_audience / user_pain_point 都是从那个方向拆出来的。只复原正文的话, transform
    拿这行自己的「抖音」去拆, 拆不出东西, 批量 upsert 会把库里那几列冲成 null。
    复原后照常走 transform, 产出的就跟当初那次成功继承一模一样。任何一列复原不了 → 不沿用:
    半套继承比隔离更糟。"""
    if not stored or not stored.get("raw_content"):
        return raw_fields, None
    extra = stored.get("raw_extra") or {}
    out = dict(raw_fields)
    overrides: dict[str, Any] = {}
    for col, key in (restore or {}).items():
        if key is None or extra.get(key) in (None, "", []):
            return raw_fields, None
        overrides[col] = raw_fields.get(col)
        out[col] = extra[key]
    out[content_col] = stored["raw_content"]
    return out, {"from": stored.get("from"), "overrides": overrides, "reused": True}


# ── 有链接、缺正文的笔记行: 父记录子行接父行正文 / 正文被清空的老笔记留库里那份 (2026-11-03, D-144) ──
# 11-02、11-03 两晚 feishu_sync 红在两类行上, 都是【有反馈链接、本该是笔记】却缺正文:
#   ① BJS_phase2 的「精品贴」: 同一篇文案几个素人各发一次, 运营把后发的几次挂成第一篇的【子记录】(飞书「父记录」
#      列 = 同表自关联)。子行有自己的链接 / 素人 / 发布时间 / 评论数, 正文只在父行。11-03 共 10 行, 挂在 3 篇父行下,
#      3 篇父行都已入库。
#   ② XIWU_phase2 一篇 10-29 入库(正文 259 字、标过 essence)的笔记, 飞书那格正文 11-02 起空了。
# 处理(owner 11-03 定):
#   ① 子行接父行正文(先看这一轮飞书里的父行, 父行这一轮没正文就看库里父行那篇), 留痕 raw_extra._content_from_parent
#      + data_quality_flags.content_inherited。不用 D-052 的 _content_inherited_from: 那个键 D-052 的「沿用」要读。
#   ② 库里已有正文的老笔记: 正文留库里那份, 打 content_cleared_in_feishu 旗子、逐条 WARNING; 不算错、照常盖戳,
#      指标照常刷新。
# 两条都只对【有反馈链接】的行(D-052: 判「本该是笔记」只看反馈链接非空), 空占位 / 评论碎片行照旧静默计数;
# 两条都接不上 → 照旧隔离、计错、红。dry-run 不读库(只接得上这一轮飞书里的父行)。
# 挡不住什么 (D-051): 子行链接和父行一样(同一篇登记了两次)→ 不接父行, 照旧隔离让人看; 父记录指到这个项目
# 以外的表 → 不接; 父行自己也是子行 → 只看一层。正文被清空是运营有意的(比如帖子下架)→ 这里看不出来,
# 正文照样留着, 只靠旗子和 WARNING 让人看见。
_PARENT_LINK_COL = "父记录"


def _has_body(fields: dict[str, Any] | None, content_col: str) -> bool:
    """和入库闸同一把尺子: 正文那格过一遍 _coerce_value 之后非空才算有正文。"""
    return bool(_coerce_value("raw_content", (fields or {}).get(content_col)))


def parent_record_id(raw_fields: dict[str, Any], allowed_tables: set[str] | frozenset[str] = frozenset()) -> str | None:
    """飞书「父记录」格 → 父行 record_id。没填 / 指了不止一条 / 指到 allowed_tables 以外的表 → None。

    格的样子(11-03 BJS_phase2 实测): [{"type": "text", "table_id": "tbl…", "text_arr": ["1036"],
    "record_ids": ["rec…"], "text": "1036"}]; 空占位行是 text_arr 空、没有 record_ids。"""
    v = raw_fields.get(_PARENT_LINK_COL)
    if not isinstance(v, list) or len(v) != 1 or not isinstance(v[0], dict):
        return None
    ids = v[0].get("record_ids") or []
    if len(ids) != 1 or not isinstance(ids[0], str) or not ids[0]:
        return None
    tid = v[0].get("table_id")
    if allowed_tables and tid and tid not in allowed_tables:
        return None
    return ids[0]


def fill_missing_body(
    raw_fields: dict[str, Any], src: dict[str, Any] | None, content_col: str, title_col: str | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """src 有正文、这一行没有 → 补上正文(这一行标题也空、src 有标题就一并补); 返回 (行', 补了哪些列)。"""
    if _has_body(raw_fields, content_col) or not _has_body(src, content_col):
        return raw_fields, []
    out = dict(raw_fields)
    out[content_col] = src[content_col]
    filled = [content_col]
    if title_col and not raw_fields.get(title_col) and (src or {}).get(title_col):
        out[title_col] = src[title_col]
        filled.append(title_col)
    return out, filled


READ_FAILED = object()   # read_stored_note 读库失败的哨兵: 和「库里没有这篇」分开, 调用方据此决定放不放宽


def _rid(record_id: Any) -> Any:
    """逐行日志里的 record_id: 本地照旧; 公开日志换成占位, 只留原因。补不上正文的行后面会进隔离表,
    名单在 truth_vault.undeclared_fields_quarantine (reason=missing_required:raw_content) 私下查。"""
    return "(公开日志不打)" if public_log() else record_id


def read_stored_note(client, note_id: str):
    """库里这篇 note 的 正文 / 标题 / 链接 / data_quality_flags。没有这篇 → None; 读不到 → READ_FAILED。"""
    try:
        res = (client.schema("truth_vault").table("notes")
               .select("raw_content, title, publish_url, data_quality_flags")
               .eq("note_id", note_id).limit(1).execute())
    except Exception as exc:
        if public_log():    # 公开日志不打 note_id 和报错正文
            logger.warning("读库里一篇失败(%s) —— 这一行不放宽。", brief_exc(exc))
        else:
            logger.warning("读库里 %s 失败(%s) —— 这一行不放宽。", note_id, exc)
        return READ_FAILED
    rows = getattr(res, "data", None) or []
    return rows[0] if rows else None


def fetch_stored_body(client, note_id: str) -> dict | None:
    """库里这篇 note(有正文才算)。没有这篇 / 正文空 / 读不到 → None(放宽的前提查不到就不放宽)。"""
    row = read_stored_note(client, note_id)
    if row is READ_FAILED or not row or not row.get("raw_content"):
        return None
    return row


def _link(v: Any) -> str:
    """链接比较用: 过一遍 publish_url 的取值规则(认 link、去首尾空白), 空 → ""。
    比的就是 transform 会写进 publish_url 的那个值(库里存的也是它)。"""
    return str(_coerce_value("publish_url", v) or "").strip()


def _row_link(fields: dict[str, Any] | None, url_cols: list[str]) -> str:
    """这一行【会写进 publish_url 的】链接。和 transform_row 同一个取法: 映到 publish_url 的列按声明序、
    在场的后者覆盖前者(D-059「新名优先」: TGV_phase1 笔记链接→反馈链接、TXQ_phase1 链接→反馈链接)。
    只看第一列的话, 旧名列没清的行会拿旧链接去比(自审 #267 穷举找到的)。"""
    fields = fields or {}
    present = [c for c in url_cols if c in fields]
    return _link(fields[present[-1]]) if present else ""


def recover_missing_body(
    raw_fields: dict[str, Any], *, record_id: str, project_id: str, content_col: str,
    title_col: str | None, url_cols: list[str] | str | None, pulled: dict[str, dict[str, Any]],
    stored, allowed_tables: set[str] | frozenset[str] = frozenset(),
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """有反馈链接、缺正文的一行 → (补好的行, meta); 不是这种行 / 补不上 → (原样, None)。

    pulled: 这一轮飞书拉到的 {record_id: 原始格}; stored: note_id → read_stored_note 的结果(库里那篇的行 / None = 没有 /
    READ_FAILED = 读不到; dry-run 传恒 READ_FAILED)。读不到一律按「查不到就不放宽」: 要靠它核链接时整行不补。
    规则(「链接对不上」一律整行不补、照旧隔离让人看, 不往下一条兜; codex / 自审 #267 逐条逼出来的):
      A. 父行现在的链接(这一轮飞书里父行的; 父行这一轮不在或没填链接就用库里父行那篇的)和这一行一样
         → 同一篇登记了两次, 不补。
      B. 父行这一轮在飞书里有正文 → 接它。
      C. 父行这一轮没正文 / 不在 → 库里父行那篇; 父行这一轮还在、填了链接时, 库里那篇的链接得和它现在的一样
         (不一样 = 父行被拿去登记了另一篇, 库里那份是旧帖的正文, 不给)。
      D. 接不上父行 → 自己库里那篇, 库里的链接得和这一行现在的一样(不一样 = 这一行被拿去登记了另一篇)。
    meta: {"route": "parent", "from": 父行 record_id, "source": "feishu"|"db", "filled": [...]}
       或 {"route": "kept", "filled": [...]}。"""
    url_cols = [url_cols] if isinstance(url_cols, str) else list(url_cols or [])
    if not content_col or not url_cols or _has_body(raw_fields, content_col):
        return raw_fields, None
    own_url = _row_link(raw_fields, url_cols)
    if not own_url:
        return raw_fields, None
    pid = parent_record_id(raw_fields, allowed_tables)
    if pid and pid != record_id:
        pf = pulled.get(pid)
        pf_url = _row_link(pf, url_cols) if pf is not None else ""
        # 库里父行那篇: 要拿它的正文(父行这一轮没正文)或拿它的链接(父行这一轮没填链接)时才读; 两件事各自判, 不互相带
        need_pdb = not _has_body(pf, content_col) or not pf_url
        pdb = stored(make_note_id(project_id, pid)) if need_pdb else None
        if pdb is READ_FAILED:
            if not pf_url:      # 规则 A 要靠库里父行的链接核, 读不到就核不了 → 不补
                logger.warning("record_id=%s 的父记录 %s 这一轮没填链接、库里那篇又读不到 → 核不了是不是同一篇, 不补",
                               _rid(record_id), _rid(pid))
                return raw_fields, None
            pdb = None
        parent_now = pf_url or _link((pdb or {}).get("publish_url"))
        if parent_now and parent_now == own_url:                                        # A
            logger.warning("record_id=%s 的父记录 %s 和它是同一个链接(同一篇登记了两次?)→ 不补正文, 照旧隔离",
                           _rid(record_id), _rid(pid))
            return raw_fields, None
        if _has_body(pf, content_col):                                                  # B
            out, filled = fill_missing_body(raw_fields, pf, content_col, title_col)
            if filled:
                return out, {"route": "parent", "from": pid, "source": "feishu", "filled": filled}
        elif pdb and pdb.get("raw_content"):                                             # C
            if pf_url and _link(pdb.get("publish_url")) != pf_url:
                logger.warning("record_id=%s 的父记录 %s 换了链接(库里那篇不是它现在这篇)→ 不接库里的旧正文",
                               _rid(record_id), _rid(pid))
            else:
                src = {content_col: pdb["raw_content"]}
                if title_col:
                    src[title_col] = pdb.get("title")
                out, filled = fill_missing_body(raw_fields, src, content_col, title_col)
                if filled:
                    return out, {"route": "parent", "from": pid, "source": "db", "filled": filled}
    db = stored(make_note_id(project_id, record_id))                                     # D
    if db is READ_FAILED or not db or not db.get("raw_content"):
        return raw_fields, None
    if _link(db.get("publish_url")) != own_url:
        logger.warning("record_id=%s 正文空了, 但库里那篇的链接和现在的对不上(这一行换了一篇?)→ 不留旧正文, 照旧隔离",
                       _rid(record_id))
        return raw_fields, None
    src = {content_col: db["raw_content"]}
    if title_col:
        src[title_col] = db.get("title")
    out, filled = fill_missing_body(raw_fields, src, content_col, title_col)
    return (out, {"route": "kept", "filled": filled}) if filled else (raw_fields, None)


# data_quality_flags 里【每一轮现判】的检出键(这一轮没触发就不该在): 以库里旗子为底时要剥掉。
# 其余键(synthetic / comment_maintained* / paid_*)是「判不出来就保留库里那份」的 tier 限定词, 留着。
_PER_RUN_FLAG_KEYS = frozenset({
    "publish_time_future", "tier_unmapped", "tier_cleared", "tier_flip_blocked", "direction_unmapped",
    "metrics_snapshot_regressed", "content_cleared_in_feishu", "content_inherited",
    "risk_flags_carried_from_db", "content_format_not_restored",
})


def mark_recovered_body(note: dict[str, Any], meta: dict[str, Any], stored_flags=None) -> None:
    """recover_missing_body 补上的正文在 note 上留痕(raw_extra + data_quality_flags)。

    data_quality_flags 在 UPSERT_PROTECTED_COLS 里: transform_row 这一轮一个旗子都判不出来时故意不写这一列,
    upsert 就留库里旧值(synthetic / 控评来路这些 tier 的限定词)。这时要加补正文的旗子, 必须以库里那份为底,
    不然整份 JSON 被冲成只剩这一个键(codex #267)。stored_flags = 这篇在库里的那份:
      · transform 写了这一列 → 不用它(这一轮判出来的就是全量);
      · 没写、库里有这篇(或库里没有 = 新篇, 传 {}) → 以它为底再加;
      · 没写、读库失败(READ_FAILED / None)→ 这一轮不写这一列(留库里旧值), 只在 raw_extra 留痕。"""
    extra = note.get("raw_extra")
    if not isinstance(extra, dict):
        extra = note["raw_extra"] = {}
    if meta["route"] == "parent":
        extra["_content_from_parent"] = {"record_id": meta["from"], "source": meta["source"],
                                         "filled": meta["filled"]}
    else:
        extra["_content_kept_from_db"] = {"filled": meta["filled"]}
    if "data_quality_flags" in note:
        flags = dict(note.get("data_quality_flags") or {})
    elif isinstance(stored_flags, dict):
        # 只留「判不出来就保留」的那几族(synthetic / 控评 / 投流): 这一轮 transform 一个旗子都没写, 说明每一轮现判的
        # 检出旗子这一轮都没触发, 库里留着的那些是旧的 —— 带回来会被当成这一轮的检出计数、告警(自审 #267)
        flags = {k: v for k, v in stored_flags.items() if k not in _PER_RUN_FLAG_KEYS}
    else:
        return
    if meta["route"] == "parent":
        flags["content_inherited"] = True
    else:
        flags["content_cleared_in_feishu"] = True
    note["data_quality_flags"] = flags

# field_mapping 的值里, `_` 开头的是【中间量】(不是 notes 的列), 要换成它真正影响的列
# 才查得到"以前填过没有"。查不到对应列的(评论走另一张表、笔记状态只用于检测)→ 不监控,
# 宁可漏报也不误报: 这道闸的价值全在"红了就一定是真出事", 掺了噪音就没人看了。
_CORE_TARGET_PROBE: dict[str, str | None] = {
    "_status_raw": "tier",
    "_tier_source_raw": "tier",
    "_direction_raw": "content_format",
    "_audience_raw": "actual_audience_data",
    "_intent_raw": "intent",
    "_note_status_raw": None,      # 只用于检测伪爆贴, 不落任何列
    "_comment_text": None,         # 落 comments 表, 不在 notes 上
}


# ── 数值推断的尺子 (2026-09-17 运营对齐 Q1, D-062) ─────────────────────────
# 运营: 爆贴【只看评论数】, 全项目统一 —— 爆 ≥ 50 / 大爆 ≥ 100 (评估中 20~50 / 趴 < 20)。
# 有评论数的 5 个项目逐行验过, 手标与这两个门槛几乎全对上。所以数值推断只认 comments_count、
# 只用这两个常数; 此前按【互动量】过项目级 tier_thresholds 的那套已删 —— 那是另一把尺子,
# 43 条推断里 12 条从「评估中」(按口径就不是爆)升上来, WTG 互动量 33 就成了爆。
# 【只向上推】: 没有状态、评论数够线 → 爆/大爆; 评论数不够线不推 趴/评估中 —— 刚发的帖
# 评论数天然少, 推 趴 等于替运营判死。评估中 有自己的正式档位, 不再算"未知"。
_COMMENT_TIER_BAO = 50
_COMMENT_TIER_DABAO = 100

# 「目标列有值」不等于「这个源列填过」—— tier 可以**不靠任何源列**产生: 评论数过线时
# transform_row 直接推断出 爆/大爆 并把 tier_source 写成 '数值推断'。实测 TGV 的 14 条 tier
# **全部**是这么来的(它的 `笔记阶段` 列在飞书里是空的, mapping 里自己注了「导出里空」)。
# 拿「tier 有值」当「笔记阶段填过」的证据 → 那列一消失就误报, 而误报会连带停掉对账。
# 形如 probe → (佐证列, 要排除的值)。(codex PR#125 review P2)
_PROBE_EVIDENCE_EXCLUDE: dict[str, tuple[str, str]] = {
    "tier": ("tier_source", "数值推断"),
}


def _detect_missing_core_columns(
    client, mapping: dict, seen_cols: set[str],
) -> list[str]:
    """core 列(= field_mapping 的键)这一轮飞书一行都没返回, 【且它以前填过】→ 消失了。

    "以前填过"查的是这个项目存量 note 里对应列有没有非空值。这一条把
    "本来就一直是空的"(LNKT 的 reads / ANSHEN 的曝光阅读互动)排除掉 ——
    没有它, 十几个项目会天天误报。

    ⚠️ 一个目标列可能有【好几个源列】。RIO 同期两张飞书表列名不一样, `曝光量` 和 `曝光数`
       都映 impressions, `流量状态` 和 `状态` 都映 _status_raw。实测库里存的原始行:
       `曝光数` 186 行 / `曝光量` **0 行** —— 旧名早就没人用了。按单列判的话 RIO 每晚都会报
       「曝光量消失了」(impressions 明明有值), 红 + 停对账。所以判据是**它的源列一个都没返回**
       才算断源。(codex PR#125 review P2)

    ⚠️ `_` 开头的中间量若不在 _CORE_TARGET_PROBE 里 → **不监控**。回退成拿中间量名去 select
       的话(`_commenter_codes` / `_published_status` / `_account_name` / `_comment_count`,
       HXZ/NUC/NRT/LNKT 都有), PostgREST 会因为没这列直接报错, 被下面的兜底吞掉返回 [] ——
       于是**整道闸静默失效**, 同一轮真有核心列被改名也不会报。(codex PR#125 review P1)

    读不到库就返回空(降级成不监控): 这道闸是加一层保险, 它自己不该把同步打死。
    """
    by_target: dict[str, set[str]] = {}
    for col, tgt in mapping["field_mapping"].items():
        probe = _CORE_TARGET_PROBE.get(tgt) if str(tgt).startswith("_") else tgt
        if probe:
            by_target.setdefault(probe, set()).add(col)
    lost = {t: cols for t, cols in by_target.items() if not (cols & seen_cols)}
    probes = sorted(lost)
    if not probes:
        return []
    # dry-run 也查: 这是只读探针, 而部署流程要求先手动 dry-run 一遍再真跑 ——
    # 在那一步放过"核心列被改名", 等于把这道闸从最该拦的时刻挪开。(codex PR#125 review P2)
    witness = {_PROBE_EVIDENCE_EXCLUDE[p][0] for p in probes if p in _PROBE_EVIDENCE_EXCLUDE}
    try:
        rows = fetch_all_pages(
            client.schema("truth_vault").table("notes")
            .select(",".join(["note_id", *probes, *sorted(witness - set(probes))]))
            .eq("project_id", mapping["project_id"]),
            order_by="note_id",
        )
    except Exception as exc:
        # 审计 C-18: 这道闸读库失败以前只有一行 warning 日志, 整轮照绿 —— "守卫静默关"。
        # 它仍然不该把同步打死 (降级成不监控是对的), 但得让看 run 的人看见: Actions 的 annotation
        # 会挂在 run 顶上, 日志里的一行 warning 不会。
        logger.warning("核心列消失检测: 读 notes 失败(%s) —— 本轮跳过该检测。", exc_for_log(exc))
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=核心列消失检测没跑 ({mapping['project_id']})::读 notes 失败 "
                  f"({type(exc).__name__}), 本轮这道闸是关着的 —— 同一轮真有核心列被改名也不会报。", flush=True)
        return []
    ever_filled = set()
    for p in probes:
        exc_col, exc_val = _PROBE_EVIDENCE_EXCLUDE.get(p, (None, None))
        if any(r.get(p) not in (None, "", [], {})
               and not (exc_col and r.get(exc_col) == exc_val) for r in rows):
            ever_filled.add(p)
    return sorted(c for t in ever_filled for c in lost[t])


# ── 兜底: 这张表【根本产不出】某个要害字段(D-056, owner 2026-09-11 定)────────────
#
# 上面那道 _detect_missing_core_columns 有个天生的盲区, 而且是**故意**的: 它只报
# 「以前填过、现在不见了」。于是 ANSHEN 这种【从来就没映过曝光/阅读/互动】的表,
# 它永远不会报 —— 一列都没有和一列都没变, 在那套判据里长得一样。
# owner 2026-09-11: "有表连我们常规要看的列都没有?比如数据什么的?这种肯定就没意义了啊"。
#
# 所以这里换一个问法, 不问"变没变", 直接问**这一轮到底产出了什么**: 整轮 N 行里,
# 这个字段一条都没值 → 这张表在库里就是产不出它。库里这些字段是拿来【算】的
# (dashboard_views_v1-v6 里 tier 41 处 / impressions 23 处 / interactions 14 处 /
# publish_time 6 处 / content_format 4 处 / reads 3 处 / account_id 1 处), 整列空
# 意味着这个项目在看板上**等于不存在** —— 同步跑绿了, 但同步了个寂寞。
#
# 名单是怎么定的(2026-09-11 按全库 16 个项目的实测非空数定, 请 owner 过目):
#   · 三个指标**全要**, 不是"有一个就算数"(owner 原话: "不能只是单一指标是全部指标");
#   · tier —— 飞轮和爆款率整个建在它上面, 空了等于没有正负样本;
#   · publish_time —— 没有它就没有时序、没有 window_label、projects 的起止日期也是错的;
#   · content_format / account_id —— 看板按形态和账号切片, 空了那两个维度整片是空白。
#   · **intent 没进名单**: 实测 16 个项目里 10 个是 0(BJS/LNKT/OKMAN/RIO/SPX/TGV/TUGE/
#     TXQ/WTG/XIWU), 而且 BJS_phase1.yaml:143 和 LNKT_phase1.yaml:110 白纸黑字写着
#     "本表无 intent 列(同 WTG 金标准, intent=null)" —— 它本来就是可选的富化字段,
#     放进必备名单等于天天对 10 个项目误报, 这道闸就没人看了。要改口径请直接加在这里。
#   · **raw_content 没进名单**: 它已经被 missing_required 那道行级闸管着, 而且管得更死
#     (缺正文的行直接隔离不入库)。放这儿是重复计错, 不放不漏。
#
# ⚠️ 「全部指标」得按**平台**算, 不是一张名单套所有表。抖音的创作者面板只有【播放量】,
#    根本没有曝光/阅读之分。实测 LNKT(platform: douyin, 全库唯一一张抖音表)的「数据汇总」
#    文本是这 20 项: 播放量/点赞量/评论量/分享量/收藏量/划走率/文案展开率/平均浏览图片数/
#    封面点击率/文案完读率/评论进入率/点赞率/评论率/收藏率/分享率/主页访问率/不感兴趣率/
#    下载量/涨粉量/脱粉量 —— 里面**没有阅读量**, 而且不可能有。
#    对抖音表要求 reads = 要求运营去填一个平台不产出的数字, 只会红到天荒地老也改不好,
#    而「天天红的 CI 等于没有 CI」正是这套东西一直在治的病(D-053 开篇)。
#    所以按平台减项; 小红书那 15 张表一项不减。
#    注: 判据是**项目**的 platform。SPX 是小红书项目、里面夹着 23 条抖音行, 它的表有
#    「阅读量」列且运营真填了(23/23 非空)—— 所以 SPX 照旧要 reads, 不受这条影响。
_CAPABILITY_NOT_ON_PLATFORM: dict[str, frozenset[str]] = {
    "douyin": frozenset({"reads"}),
}

_REQUIRED_CAPABILITIES: tuple[tuple[str, str], ...] = (
    ("impressions",    "曝光量"),
    ("reads",          "阅读量"),
    ("interactions",   "互动量"),
    ("tier",           "爆款分级"),
    ("publish_time",   "发布时间"),
    ("content_format", "内容形态"),
    ("account_id",     "账号"),
)

# tier 的"空"不是 NULL —— 转换器对判不出档的行写的是 '未知'(见 transform_row 的 tier 段)。
# 按 NULL 数的话, 一张**全是未知**的表会被判成"有 tier", 而那正是要抓的情形。
_CAPABILITY_EMPTY: dict[str, tuple] = {"tier": (None, "", "未知")}
_CAPABILITY_EMPTY_DEFAULT: tuple = (None, "", [], {})


def _detect_missing_capabilities(
    notes: list[dict], platform: str | None = None,
) -> list[tuple[str, str]]:
    """整轮 notes 里**一条都没值**的要害字段 → [(列名, 中文名), ...]。

    `platform` 为该平台不存在的指标减项(见 _CAPABILITY_NOT_ON_PLATFORM): 抖音没有
    阅读量这个概念, 要求它等于永久红在一个谁也改不好的地方。不传就按全量要求。

    注意判据是 `not in empty` 而不是布尔真值: 曝光量 **0 是数据**(这条笔记真的没人看),
    `if n.get(col)` 会把它当成空, 于是一张全是 0 的表被报成"产不出曝光" —— 那是误报。
    """
    skip = _CAPABILITY_NOT_ON_PLATFORM.get(platform or "", frozenset())
    missing: list[tuple[str, str]] = []
    for col, label in _REQUIRED_CAPABILITIES:
        if col in skip:
            continue
        empty = _CAPABILITY_EMPTY.get(col, _CAPABILITY_EMPTY_DEFAULT)
        if not any(n.get(col) not in empty for n in notes):
            missing.append((col, label))
    return missing


def _capabilities_absent(mapping: dict) -> dict[str, str]:
    """mapping.capabilities_absent → {要害字段: 理由}。形状不对就抛 —— 接表时就红, 不带病上线。

    D-056 续(owner 2026-09-17, 按「2」): 表【结构上】产不出的要害字段可以带理由声明豁免,
    怎么用见 main() 里自检那段。三条硬规矩:
      · 只能是 _REQUIRED_CAPABILITIES 里的字段名(别的字段本来就不盯, 声明了也是误会);
      · 理由非空 —— 它是给审 PR 的人看的, 豁免必须被人看见;
      · 不能同时在 field_mapping 里映了列到它 —— "声明产不出"却又映了列, 自相矛盾, 二选一。
    """
    raw = mapping.get("capabilities_absent") or {}
    pid = mapping.get("project_id")
    if not isinstance(raw, dict):
        raise ValueError(
            f"{pid}: capabilities_absent 必须是 {{要害字段: 理由}} 的映射, 不是 {type(raw).__name__}")
    valid = {c for c, _ in _REQUIRED_CAPABILITIES}
    mapped = set((mapping.get("field_mapping") or {}).values())
    out: dict[str, str] = {}
    for col, reason in raw.items():
        if col not in valid:
            raise ValueError(
                f"{pid}: capabilities_absent 里的 {col!r} 不是要害字段(可选: {sorted(valid)})")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError(
                f"{pid}: capabilities_absent.{col} 必须写理由(非空字符串, 给审 PR 的人看)")
        if col in mapped:
            raise ValueError(
                f"{pid}: capabilities_absent 声明 {col} 产不出, field_mapping 却映了一列到它 —— 二选一")
        out[col] = reason.strip()
    return out


# ── 整批 tier 翻转闸 (审计 A-06, D-091) ────────────────────────────────────────
MASS_TIER_FLIP_MIN = 15          # 一晚翻转篇数的绝对下限: 小项目 10% 只有两三篇, 正常改标也会撞
MASS_TIER_FLIP_RATIO = 0.10      # 相对存量(本轮 payload 里库里已有 note 的篇数)
_FLIP_POSITIVE = frozenset({"爆", "大爆", "参考"})   # 通道 1 / 书架认的"正例"; 翻进翻出这个集合才算翻转


def _is_future_publish_time(value: Any, now=None, grace_hours: int = 24) -> bool:
    """publish_time 在 now + grace 之后。认不出的格式不算未来(交给 Postgres 去拒)。"""
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz
    try:
        pt = _dt.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return False
    if pt.tzinfo is None:
        pt = pt.replace(tzinfo=_tz.utc)
    now = now or _dt.now(_tz.utc)
    return pt > now + _td(hours=grace_hours)


def apply_cleared_status(mapping: dict, pending_notes: list[dict], seen_cols: set[str]) -> int:
    """状态格被清空的篇 → 显式写 tier=默认档(规则无 default 则 NULL)、tier_source 置空、打旗子。回改了几篇。

    只在「状态源列本轮至少出现过一次」时动(列被改名 / 整列空时一行都不会出现 → 不动, 交给核心列消失闸);
    已经有 tier 的篇(规则命中、数值推断、excluded_directions 的 数据异常)不动。
    """
    rules = (mapping.get("tier_extraction") or {}).get("rules")
    if not rules:
        return 0
    key = "_note_for_tier" if (mapping.get("tier_extraction") or {}).get("source") == "备注字段" else "_status_raw"
    src_cols = {c for c, t in mapping["field_mapping"].items() if t == key}
    if not (src_cols & set(seen_cols)):
        return 0
    n = 0
    for note in pending_notes:
        if "tier" in note:
            continue
        note["tier"] = extract_tier(None, rules)
        note["tier_source"] = None
        flags = dict(note.get("data_quality_flags") or {})
        flags["tier_cleared"] = True
        note["data_quality_flags"] = flags
        n += 1
    return n


# ── I-17 Step 1: 方向格清空 / 方向从抬得了变成抬不了 (2026-11-25) ─────────────────────────────────────────
# transform_row 管「方向格有值、抬不了」那一路 (送 None 清人群 / 痛点 / 产品焦点)。这里管另外两件:
#   ① 方向格被清空: 飞书不返回空格子, transform_row 看不到方向。方向列这一轮还在 (seen_cols) 时, 同样送 None
#      (同 apply_cleared_status 的口径: 列改名 / 整列没返回 → 不动)。
#   ② content_format: essence 每篇都写自己的判断, 可方向抬得了的那段时间, 夜跑每晚拿旧方向抬的值盖掉它。方向变成
#      抬不了之后, 库里留着的还是旧方向抬的值。读库里这几篇上一次的方向和 content_format: 上一次的方向抬得了、库里的值
#      正好等于它抬的值 → 去 audit_log 取 essence 最后一次写的 content_format 写回去; 取不到 → 不动, 打一个本轮旗子。
#      读库 / 读 audit_log 失败 → content_format 一篇都不动, 而且这几篇这一轮【不写 raw_extra】(_CF_HOLD_COLS):
#      能认出方向变了, 靠的就是库里 raw_extra._direction_raw 还是上一次的方向。照常写的话新方向落库, 下一轮库里的
#      「上一次」已经是新方向、抬不了, 这一篇就再也换不回来 (Codex #312 P2)。留着 raw_extra, 下一轮读得到就照常换。
#      读库失败分不出哪几篇换过方向 → 全部候选都留; 读 audit_log 失败 → 只留要换的那几篇。别的列 (三列送 None、
#      内容层、指标、盖戳) 照写。留着的篇里的新篇 (库里还没有) 照常整行插进去、raw_extra 也在 (upsert_notes_batch 先
#      INSERT ... ON CONFLICT DO NOTHING, 见 _insert_new_held_notes): 新篇没有「上一次」可留, 去掉 raw_extra 插进去就是
#      NULL, 同一晚的 essence 会拿它进 prompt。main 把留了几篇记进 Done 行 content_format_restore_held、计一个 error (红)。
#      dry-run 不读库。
#      留了之后靠的是下一轮这一篇还是候选: 下一轮之前从飞书删了、或改成有子方向的方向 (不是候选), 就换不回来 (D-178)。
#   11-21 已经发生的那一批 (BJS_phase2 33 篇) 库里的方向已经是新的了, 这里认不出, 由 owner 跑
#   schemas/notes_v1_33_direction_switch_restore.sql 一次补上 (Step 2)。
_CF_NOT_RESTORED_FLAG = "content_format_not_restored"
_CF_HOLD_COLS = frozenset({"raw_extra"})


def _direction_cols(mapping: dict) -> set[str]:
    return {c for c, t in (mapping.get("field_mapping") or {}).items() if t == "_direction_raw"}


def apply_cleared_direction(mapping: dict, pending_notes: list[dict], seen_cols: set[str]) -> int:
    """① 方向格被清空 (这一轮没返回方向、但方向列还在) → 三列送 None。回改了几篇 (这一轮原本没带这几列的)。"""
    if not (_direction_cols(mapping) & set(seen_cols)):
        return 0
    n = 0
    for note in pending_notes:
        if "_direction_raw" in (note.get("raw_extra") or {}):
            continue
        if any(c not in note for c in _PROFILE_CLEAR_COLS):
            for c in _PROFILE_CLEAR_COLS:
                note.setdefault(c, None)
            n += 1
    return n


def plan_content_format_restore(mapping: dict, pending_notes: list[dict], seen_cols: set[str]) -> list[str]:
    """② 的候选: 这一轮没写 content_format、方向抬不了 (或方向格清空了且方向列还在)、不是正文推断、不是子方向的篇。"""
    dir_present = bool(_direction_cols(mapping) & set(seen_cols))
    out: list[str] = []
    for n in pending_notes:
        if "content_format" in n:
            continue
        rx = n.get("raw_extra") or {}
        if "_direction_inferred" in rx:
            continue
        if "_direction_raw" in rx:
            e = direction_entry(mapping, rx["_direction_raw"])
            if direction_lifts_profile(e) or (e is not None and "sub_directions" in e):
                continue
        elif not dir_present:
            continue
        out.append(n["note_id"])
    return out


def _stored_direction_rows(client, project_id: str, note_ids: list[str]) -> dict[str, dict] | None:
    """库里这些篇上一次的方向和 content_format: {note_id: {content_format, _direction_raw}}。读不到 → None。"""
    out: dict[str, dict] = {}
    ids = sorted(set(note_ids))
    try:
        for i in range(0, len(ids), 100):
            rows = fetch_all_pages(
                client.schema("truth_vault").table("notes")
                .select("note_id, content_format, raw_extra->_direction_raw")
                .eq("project_id", project_id).in_("note_id", ids[i:i + 100]),
                order_by="note_id",
            )
            out.update({r["note_id"]: r for r in rows})
    except Exception as exc:
        logger.warning("方向变了、恢复 content_format: 读库里的方向失败 (%s), 这一轮一篇都不动", exc_for_log(exc))
        return None
    return out


def _essence_content_format(client, note_ids: list[str]) -> dict[str, tuple[bool, Any]] | None:
    """audit_log 里 essence 最后一次写这些篇 (UPDATE 带 essence_annotated_at 的那一行): {note_id: (这一行改没改
    content_format, 改成了什么)}。没改 = essence 的值和当时库里的一样, 推不出是什么。读不到 → None。"""
    latest: dict[str, dict] = {}
    ids = sorted(set(note_ids))
    try:
        for i in range(0, len(ids), 100):
            rows = fetch_all_pages(
                client.schema("truth_vault").table("audit_log")
                .select("audit_id, row_id, changed_cols->content_format, changed_cols->essence_annotated_at")
                .eq("schema_name", "truth_vault").eq("table_name", "notes").eq("operation", "UPDATE")
                .in_("row_id", ids[i:i + 100]).not_.is_("changed_cols->essence_annotated_at", "null"),
                order_by="audit_id",
            )
            for r in rows:
                cur = latest.get(r["row_id"])
                if cur is None or r["audit_id"] > cur["audit_id"]:
                    latest[r["row_id"]] = r
    except Exception as exc:
        logger.warning("方向变了、恢复 content_format: 读 audit_log 失败 (%s), 这一轮一篇都不动", exc_for_log(exc))
        return None
    out: dict[str, tuple[bool, Any]] = {}
    for nid, r in latest.items():
        v = r.get("content_format")
        out[nid] = (True, v[1]) if isinstance(v, list) and len(v) == 2 else (False, None)
    return out


def restore_content_format(client, mapping: dict, pending_notes: list[dict], seen_cols: set[str],
                           *, dry_run: bool) -> dict[str, Any]:
    """② 见上。回 {candidates, restored, not_restored, held}; 只改 pending_notes 里的 content_format 和本轮旗子。
    held = 读失败、这一轮判不了的篇 (note_id 列表): main 让 upsert 这一轮不写它们的 _CF_HOLD_COLS。"""
    st: dict[str, Any] = {"candidates": 0, "restored": 0, "not_restored": 0, "held": []}
    cands = plan_content_format_restore(mapping, pending_notes, seen_cols)
    st["candidates"] = len(cands)
    if not cands or dry_run:
        return st
    stored = _stored_direction_rows(client, mapping["project_id"], cands)
    if stored is None:
        st["held"] = list(cands)                        # 分不出哪几篇换过方向: 全留
        return st
    need: list[str] = []
    for nid in cands:
        row = stored.get(nid)
        if not row:
            continue                                    # 新篇: 没有「上一次」
        old = direction_entry(mapping, row.get("_direction_raw"))
        if not direction_lifts_profile(old) or old.get("content_format") is None:
            continue                                    # 上一次也抬不了: 库里的就是 essence 的
        if row.get("content_format") != old["content_format"]:
            continue                                    # 库里的不是旧方向抬的值
        need.append(nid)
    if not need:
        return st
    ess = _essence_content_format(client, need)
    if ess is None:
        st["held"] = list(need)                         # 只有这几篇的方向变了、还没换
        return st
    by_id = {n["note_id"]: n for n in pending_notes}
    for nid in need:
        note = by_id[nid]
        has_cf, val = ess.get(nid, (False, None))
        if has_cf:
            note["content_format"] = val
            st["restored"] += 1
            continue
        st["not_restored"] += 1
        if "data_quality_flags" in note:            # 这一轮没写这一列就不加 (加了会把库里整份旗子冲掉)
            flags = dict(note.get("data_quality_flags") or {})
            flags[_CF_NOT_RESTORED_FLAG] = True
            note["data_quality_flags"] = flags
    return st


# ── 老帖的发布时间被往后挪 → 这一轮留库里的值 (12-09) ─────────────────────────────────────────────
# 12-09 夜跑: 三个项目 12 篇九到十一月的帖, 飞书里的「发布时间」被改成了 12-08 / 12-09 (北京), 链接也都换了, 同步照写:
# 当晚指标按 24h 档写进 metric_snapshots (同一档后写的盖掉先写的), era_tag、projects.end_date 跟着挪, 冻结日之前标过的篇
# 落到闸三冻结日之后, GATE3 红。事后只读核, 12 篇都按同一行换上的重发帖看: 5 篇巡查已写进的新帖 ID 是 12-08 建的; 另 7 篇
# 老帖巡查判了「已失效」, 其中 2 篇连素人编号都换了。可同步当晚只看飞书分不出「换了一条新帖」和「同一条帖改了日期」,
# 能分的只有帖子 ID。
# 闸: 库里已有、库里 publish_time 不空的篇, 飞书这一轮的发布时间比库里的晚 ≥ PUBLISH_TIME_HOLD_MIN_DAYS 天, 库里在飞书这个
# 新发布时间之前就有一行指标不全是 0 的快照 (这一行那时已经有数), 并且这一行现在挂的小红书帖 (帖子 ID 24 位十六进制前 8 位 =
# 创建时刻, 同 workbench_v1 块 4 的取法) 不是在新发布时间前一天之内或之后建的 (认不出帖子 ID 也算) → 这一篇这一轮
# publish_time 不写 (upsert_notes_batch 的 hold)。链接换没换不作数: 短链接里没有帖子 ID, 重贴一条分享链接是常事 (换了链接
# 还是同一条帖的也有); 换了链接、帖子 ID 又不是新的 = 拿不准, 拿不准不挪, 单独计 publish_time_held_link_changed。
# 照常写的: 往前挪、挪不到 3 天、库里没有的新篇、库里发布时间是空的、新发布时间之前没有快照或快照全是 0 的 (排期稿、还没上线)、
# 帖子 ID 是新发布时间前一天之内或之后建的 (重发的新帖, 计 publish_time_newer_post: 巡查把新帖的「作品ID」写进来那一晚就放行)。
# 飞书改成 24 小时以后的日期 (transform_row 按 D-091 把 publish_time 置空): 库里不空就留库里的值, 不拿 NULL 盖掉 (盖掉的话
# 下一晚「库里是空的」就照写了), 计 publish_time_held_future。
# 同一轮从发布时间算出来的都按库里的值: 指标快照的档和 hours_since_publish 重算; era_tag (库里触发器, 只在写了 publish_time
# 时重算) 和 projects 的起止日期 (update_project_date_range 读库) 本来就跟着库里的值。飞书现在写的值记在
# raw_extra._publish_time_held (名单私下查用; 哪一晚不留了, 这个键当晚就没了)。别的列照写。
# 飞书的新日期已经过去 ≥ _HELD_LONG_DAYS 天还在留的 (publish_time_held_long) 单列一行告警: 真是重发的、链接里又没有帖子 ID、
# 巡查也没写「作品ID」, 每晚都会留下去 —— 要运营把带笔记 ID 的长链接贴进链接列 (或等巡查写进作品ID), 不是重发就把日期改回去。
# dry-run 不读库、不留。
# 查不成不放行 (fail closed): 读库里的发布时间 / 链接失败 → 那一批 (≤100 篇) 全留库里的值, 新篇照常整行插进去
# (_insert_new_held_notes); 库里的值读不到的篇的指标快照先放一边 (不知道该算哪一档), 写完 notes 再看: 这一轮真插进去的新篇
# 照写 (插的就是飞书的日期, 档是对的), 别的这一晚不写, 计 metrics_dropped_pt_unknown。读快照失败 → 那一批候选全留库里的值。
# 这两种单独计 publish_time_hold_unverified, 告警不红 (同对账前置检查读库失败: 查不成就按最保守处理, 不拿它把夜跑拖红;
# D-053 / D-055 那两道 owner 闸就是拿读不动的库跑 main() 要绿的)。
# 留着靠的是每晚重判: 飞书里的日期改回去、或帖子 ID 是新的那一晚就照常写。
PUBLISH_TIME_HOLD_MIN_DAYS = 3
_NEWER_POST_SLACK_DAYS = 1       # 帖子 ID 建于新发布时间前 1 天之内或之后 = 新日期那天前后发的帖 (北京日期 = UTC 前一天 16:00 起)
_HELD_LONG_DAYS = 3
_PT_HOLD_COLS = frozenset({"publish_time"})
_PT_HELD_KEY = "_publish_time_held"
# 快照里算「不全是 0」的指标列 (排名、蓝词不算)
_SNAPSHOT_VALUE_COLS = ("impressions", "reads", "interactions", "comments_count", "likes", "saves", "shares")


def _utc_dt(value: Any):
    """publish_time / collected_at → 带时区的 UTC datetime。库里这两列都不带时区、存的是 UTC; 飞书来的带 +00:00。认不出 → None。"""
    from datetime import datetime as _dt, timezone as _tz
    if value is None or isinstance(value, bool) or str(value).strip() == "":
        return None
    try:
        d = _dt.fromisoformat(str(value).strip().replace("Z", "+00:00").replace(" ", "T", 1))
    except (TypeError, ValueError):
        return None
    return d.astimezone(_tz.utc) if d.tzinfo else d.replace(tzinfo=_tz.utc)


def publish_time_moved_later(stored_pt: Any, incoming_pt: Any) -> bool:
    """纯函数: 飞书这一轮的发布时间比库里的晚 ≥ PUBLISH_TIME_HOLD_MIN_DAYS 天。哪一边是空的 / 认不出 → False。
    链接不看 (12-09 那 12 篇链接都换了; 换没换链接分不出是不是同一条帖, 见上)。"""
    from datetime import timedelta as _td
    old, new = _utc_dt(stored_pt), _utc_dt(incoming_pt)
    return old is not None and new is not None and new - old >= _td(days=PUBLISH_TIME_HOLD_MIN_DAYS)


def is_newer_post(created: Any, incoming_pt: Any) -> bool:
    """纯函数: 现在挂的帖 (帖子 ID 的创建时刻 created) 建于飞书新发布时间前 _NEWER_POST_SLACK_DAYS 天之内或之后
    = 新日期前后发的那条 (重发), 新日期可信。拿的是飞书的新日期比, 不是库里的旧日期: 九月建的帖晚于九月的旧日期, 也不会是
    十二月发的。没有帖子 ID / 日期认不出 → False。"""
    from datetime import timedelta as _td
    new = _utc_dt(incoming_pt)
    return created is not None and new is not None and created >= new - _td(days=_NEWER_POST_SLACK_DAYS)


_POST_ID_RE = re.compile(r"[0-9a-f]{24}")
_POST_ID_KEYS = ("笔记ID", "作品ID", "笔记链接", "链接文本")      # 同 workbench_v1 块 4: 顶层、再 _undeclared 下同样四个


def post_created_at(note: dict):
    """这一行现在挂的小红书帖的创建时刻 (带时区的 UTC): publish_url → raw_extra 顶层 笔记ID / 作品ID / 笔记链接 / 链接文本 →
    raw_extra._undeclared 下同样四个, 取第一个 24 位十六进制, 前 8 位 = unix 秒 (同 workbench_v1 块 4)。抖音帖不认
    (仓里没有解抖音作品 ID 的口径)。没有 / 认出来的时刻不像真的 (2014 年之前、比现在晚一天以上) → None。
    「作品ID」是巡查解析链接时写的: 链接刚换、巡查还没查新链接时, 它还是旧帖的 ID (旧帖的 ID 是旧的, 只会让闸留, 不会放)。"""
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz
    if (note.get("platform") or "xiaohongshu") == "douyin":
        return None
    extra = note.get("raw_extra") if isinstance(note.get("raw_extra"), dict) else {}
    und = extra.get("_undeclared") if isinstance(extra.get("_undeclared"), dict) else {}
    for v in [note.get("publish_url")] + [extra.get(k) for k in _POST_ID_KEYS] + [und.get(k) for k in _POST_ID_KEYS]:
        m = _POST_ID_RE.search(str(v)) if v is not None and not isinstance(v, bool) else None
        if not m:
            continue
        at = _dt.fromtimestamp(int(m.group(0)[:8], 16), tz=_tz.utc)
        now = _dt.now(_tz.utc)
        return at if _dt(2014, 1, 1, tzinfo=_tz.utc) <= at <= now + _td(days=1) else None
    return None


def _future_raw(note: dict) -> Optional[str]:
    """transform_row 按 D-091 夹掉的未来发布时间 (publish_time 置空、原值在 data_quality_flags.publish_time_future); 不是 → None。"""
    if note.get("publish_time") is not None:
        return None
    flags = note.get("data_quality_flags")
    v = flags.get("publish_time_future") if isinstance(flags, dict) else None
    return str(v) if v else None


def _positive(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0


def _stored_publish_rows(client, project_id: str, note_ids: list[str]) -> tuple[dict[str, dict], set[str]]:
    """库里这些篇的 publish_time / publish_url: ({note_id: 行}, 读失败那几批的 note_id)。in_ 走 URL, ≤100 一批;
    一批失败只算那一批 (调用方让那一批留库里的值)。"""
    out: dict[str, dict] = {}
    failed: set[str] = set()
    ids = sorted(set(note_ids))
    for i in range(0, len(ids), 100):
        chunk = ids[i:i + 100]
        try:
            rows = fetch_all_pages(
                client.schema("truth_vault").table("notes").select("note_id, publish_time, publish_url")
                .eq("project_id", project_id).in_("note_id", chunk),
                order_by="note_id",
            )
        except Exception as exc:
            logger.warning("发布时间往后挪的闸: 读库里 %d 篇的发布时间 / 链接失败 (%s), 这一批先都留库里的值",
                           len(chunk), exc_for_log(exc))
            failed.update(chunk)
            continue
        want = set(chunk)
        out.update({r["note_id"]: r for r in rows if r.get("note_id") in want})
    return out, failed


def _live_before(client, cands: dict[str, Any]) -> tuple[set[str], set[str]]:
    """cands = {note_id: 飞书这一轮的发布时间 (UTC datetime)}。回 (库里有一行指标不全是 0、collected_at 早于它的快照的篇,
    读失败那几批的 note_id)。≤100 一批, 按 snapshot_id 翻页。"""
    from datetime import timezone as _tz
    live: set[str] = set()
    failed: set[str] = set()
    ids = sorted(cands)
    for i in range(0, len(ids), 100):
        chunk = ids[i:i + 100]
        bound = max(cands[n] for n in chunk).astimezone(_tz.utc).replace(tzinfo=None).isoformat()
        try:
            rows = fetch_all_pages(
                client.schema("truth_vault").table("metric_snapshots")
                .select("snapshot_id, note_id, collected_at, " + ", ".join(_SNAPSHOT_VALUE_COLS))
                .in_("note_id", chunk).lt("collected_at", bound),
                order_by="snapshot_id",
            )
        except Exception as exc:
            logger.warning("发布时间往后挪的闸: 读 %d 篇的指标快照失败 (%s), 这一批先都留库里的值",
                           len(chunk), exc_for_log(exc))
            failed.update(chunk)
            continue
        for r in rows:
            nid = r.get("note_id")
            at = _utc_dt(r.get("collected_at"))
            if nid not in cands or at is None or at >= cands[nid]:
                continue
            if any(_positive(r.get(c)) for c in _SNAPSHOT_VALUE_COLS):
                live.add(nid)
    return live, failed


def plan_publish_time_hold(client, project_id: str, pending_notes: list[dict], *, dry_run: bool) -> dict[str, Any]:
    """见上。回 {held: {note_id: 库里的值}, unverified: {note_id: 库里的值 / None (读不到)}, incoming: {note_id: 飞书的值},
    newer_post / link_changed / future / long: note_id 集合 (后三个是 held 的子集), unknown_metrics: [] (apply 填)}。
    只读库, 不改 pending_notes (改的是 apply_publish_time_hold)。dry-run 不读库、什么都不留。"""
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz
    st: dict[str, Any] = {"held": {}, "unverified": {}, "incoming": {}, "newer_post": set(), "link_changed": set(),
                          "future": set(), "long": set(), "unknown_metrics": []}
    with_pt = [n for n in pending_notes if n.get("publish_time") or _future_raw(n)]
    if dry_run or not with_pt:
        return st
    stored, failed = _stored_publish_rows(client, project_id, [n["note_id"] for n in with_pt])
    cands: dict[str, Any] = {}
    for n in with_pt:
        nid = n["note_id"]
        incoming = n.get("publish_time") or _future_raw(n)
        if nid in failed:
            st["unverified"][nid] = None
            st["incoming"][nid] = incoming
            continue
        row = stored.get(nid)
        if not row or _utc_dt(row.get("publish_time")) is None:
            continue                            # 新篇 / 库里是空的: 照常写
        if not n.get("publish_time"):           # 飞书改成了未来 (D-091 置空): 不拿 NULL 盖掉库里的值
            st["held"][nid] = row["publish_time"]
            st["incoming"][nid] = incoming
            st["future"].add(nid)
            continue
        if not publish_time_moved_later(row["publish_time"], incoming):
            continue
        if is_newer_post(post_created_at(n), incoming):
            st["newer_post"].add(nid)           # 现在挂的帖是新日期前后建的: 重发, 照常写
            continue
        cands[nid] = _utc_dt(incoming)
        st["incoming"][nid] = incoming
        if _link(row.get("publish_url")) != _link(n.get("publish_url")):
            st["link_changed"].add(nid)
    if cands:
        live, snap_failed = _live_before(client, cands)
        long_ago = _dt.now(_tz.utc) - _td(days=_HELD_LONG_DAYS)
        for nid in sorted(cands):
            if nid in snap_failed:
                st["unverified"][nid] = stored[nid]["publish_time"]
            elif nid in live:
                st["held"][nid] = stored[nid]["publish_time"]
                if cands[nid] <= long_ago:
                    st["long"].add(nid)
            else:
                st["incoming"].pop(nid, None)   # 之前没上线过 (没有快照 / 全是 0): 照常写
    st["link_changed"] &= set(st["held"])
    return st


def apply_publish_time_hold(pending_notes: list[dict], pending_metrics: list[dict], plan: dict[str, Any]) -> dict[str, frozenset]:
    """按 plan 改这一轮要写的: 留下的篇 publish_time 换回库里的值 (留得有证据的另在 raw_extra 记飞书现在的值),
    指标快照的档和 hours_since_publish 按库里的值重算; 库里的值读不到的篇的指标快照挪进 plan["unknown_metrics"]
    (写完 notes 再看是不是这一轮新插进去的篇, 见 main)。
    回 upsert_notes_batch 的 hold ({note_id: _PT_HOLD_COLS}): 这几篇这一轮 publish_time 一列都不发。"""
    kept = {**plan["unverified"], **plan["held"]}
    if not kept:
        return {}
    for n in pending_notes:
        nid = n.get("note_id")
        if kept.get(nid) is None:
            continue
        n["publish_time"] = kept[nid]
        if nid in plan["held"]:
            extra = n.get("raw_extra")
            if not isinstance(extra, dict):
                extra = n["raw_extra"] = {}
            extra[_PT_HELD_KEY] = plan["incoming"].get(nid)
    keep_metrics: list[dict] = []
    for m in pending_metrics:
        nid = m.get("note_id")
        if nid in kept and kept[nid] is None:
            plan.setdefault("unknown_metrics", []).append(m)    # 库里的值读不到: 不知道该算哪一档, 先放一边
            continue
        if kept.get(nid) is not None:
            hrs, win = _derive_metric_window(kept[nid])
            m["window_label"] = win
            if hrs is None:
                m.pop("hours_since_publish", None)
            else:
                m["hours_since_publish"] = hrs
        keep_metrics.append(m)
    pending_metrics[:] = keep_metrics
    return {nid: _PT_HOLD_COLS for nid in kept}


def _current_tiers(client, project_id: str, note_ids: list[str]) -> dict[str, Optional[str]] | None:
    """库里这些 note 现在的 tier({note_id: tier}, 不在库里的不出现)。读不到 → None(调用方记错、不挡)。"""
    out: dict[str, Optional[str]] = {}
    ids = sorted(set(note_ids))
    try:
        for i in range(0, len(ids), 100):          # in_() 走 URL, 分批免得撑爆(同 _failed_rows_already_in_db)
            rows = fetch_all_pages(
                client.schema("truth_vault").table("notes").select("note_id, tier")
                .eq("project_id", project_id).in_("note_id", ids[i:i + 100]),
                order_by="note_id",
            )
            out.update({r["note_id"]: r.get("tier") for r in rows})
    except Exception as exc:
        logger.warning("整批翻转闸: 读 notes.tier 失败(%s)", exc_for_log(exc))
        return None
    return out


def plan_tier_flip(pending_notes: list[dict], current: dict[str, Optional[str]], *, allow: bool = False) -> dict:
    """算这一轮有多少篇在 正例/非正例 之间翻转, 过线且没放行 → blocked。纯函数, 不碰库。

    翻转 = 库里已有这篇, 且 payload 带 tier, 且 (旧∈正例) ≠ (新∈正例)。正例内部换档(爆→大爆)、
    非正例内部换档(趴→评估中)、库里没有的新篇、payload 不带 tier 的篇都不算。
    """
    ups: list[str] = []
    downs: list[str] = []
    existing = 0
    for n in pending_notes:
        nid = n.get("note_id")
        if nid not in current:
            continue
        existing += 1
        if "tier" not in n:
            continue
        was = current[nid] in _FLIP_POSITIVE
        now = n["tier"] in _FLIP_POSITIVE
        if was == now:
            continue
        (ups if now else downs).append(nid)
    threshold = max(MASS_TIER_FLIP_MIN, int(MASS_TIER_FLIP_RATIO * existing + 0.999999))
    flips = ups + downs
    return {"upgrades": ups, "downgrades": downs, "flips": flips, "existing": existing,
            "threshold": threshold, "blocked": (len(flips) > threshold) and not allow,
            "current": {nid: current.get(nid) for nid in flips}}


# ── 爆贴门槛对不上 (I-01 第 1 部分, B4 的替代, 2026-11-25) ─────────────────────────────
# TV 全项目按评论数 50 / 100 判 爆 / 大爆 (D-062)。linkcheck 允许每张表在登记表里改「爆贴门槛」(registry COL_TIER_HOT),
# 一旦哪张表改了, 机器写的「爆贴」「大爆」就和 TV 的尺子不是一把。10-23 起生产 0 行这样 (20 行评论数不够的全带
# 「保留高档位」, 那是 linkcheck 故意留的高档, 不算)。这里只告警不挡: 这一晚【新】升成 爆 / 大爆、档来自状态格里的
# 爆贴 / 大爆 标、评论数不到 50 / 100 的篇, 数出来打一行 ::warning。伪爆 (运营手写的假数据, 另有 synthetic 管)、
# 诊断信息带「保留高档位」的不算。库里已经是这一档或更高的不算 (不是这一晚升的; 爆 → 大爆 算升)。读不到库里的档 / dry-run 不查。
_THRESHOLD_KEEP_HIGH = "保留高档位"
_THRESHOLD_TOKEN_RE = re.compile(r"爆贴|爆帖|大爆")


def plan_threshold_mismatch(pending_notes: list[dict], current: dict[str, Optional[str]]) -> list[dict]:
    """这一晚新升成 爆 / 大爆、但评论数不到 TV 门槛的篇 (纯函数)。每篇一个 {note_id, tier, comments_count, need}。"""
    need_of = {"爆": _COMMENT_TIER_BAO, "大爆": _COMMENT_TIER_DABAO}
    out: list[dict] = []
    for n in pending_notes:
        tier = n.get("tier")
        if tier not in need_of or n.get("tier_source") != "状态字段":
            continue
        prev = current.get(n.get("note_id"))
        if prev == tier or prev == "大爆":
            continue                                # 不是这一晚升上来的 (爆 → 大爆 算升)
        rx = n.get("raw_extra") or {}
        src = str(rx.get("_tier_source_raw") or "")
        if not _THRESHOLD_TOKEN_RE.search(src) or "伪爆" in src:
            continue
        diag = rx.get("诊断信息")
        if diag in (None, "", []):
            diag = (rx.get("_undeclared") or {}).get("诊断信息")
        if _THRESHOLD_KEEP_HIGH in _direction_key(diag or ""):
            continue
        cc = n.get("comments_count")
        if not isinstance(cc, (int, float)) or isinstance(cc, bool) or cc >= need_of[tier]:
            continue
        out.append({"note_id": n.get("note_id"), "tier": tier, "comments_count": cc, "need": need_of[tier]})
    return out


# ── 「置顶状态」取值认不出 (批 4 ⑤): 只告警, 不挡、不计 errors ─────────────────────────────────────
# transform_row 的判据点 ⑧ 只认 置顶成功 / 置顶掉了。linkcheck 哪天加了新值或改了写法, 这一路会静默不判 (只影响闸二
# 敏感性那一栏)。所以这一晚格子有值、又不是 置顶成功 / 置顶掉了 / 无置顶 的篇, 数出来打一行 ::warning。
# 日志是公开的 (TV 仓库公开): 只报项目和篇数, 不报 note_id、不报格子里的字; 要看是哪几篇用 MCP 只读查库。
def plan_pin_status_unrecognized(pending_notes: list[dict]) -> list[str]:
    """「置顶状态」有值、但认不出的篇的 note_id (纯函数)。格子和判据点 ⑧ 一样读: 先 raw_extra 顶层, 再 _undeclared。
    只有空白的不算有值。"""
    known = (*_CM_PIN_STATUS_DONE, *_CM_PIN_STATUS_NONE)
    out: list[str] = []
    for n in pending_notes:
        rx = n.get("raw_extra") or {}
        if not isinstance(rx, dict):
            continue
        cell = rx.get(_CM_PIN_STATUS_COL)
        if cell in (None, "", []):
            und = rx.get("_undeclared")
            cell = und.get(_CM_PIN_STATUS_COL) if isinstance(und, dict) else None
        if cell in (None, "", []):
            continue
        v = pin_status_value(cell)
        if v == "" or v in known:
            continue
        out.append(n.get("note_id"))
    return out


def apply_tier_flip_block(pending_notes: list[dict], plan: dict) -> int:
    """被挡的篇: 从 payload 里拿掉 tier / tier_source(upsert 保留库值), 打旗子记下本想写成什么。回改了几篇。"""
    blocked = set(plan["flips"])
    n = 0
    for note in pending_notes:
        nid = note.get("note_id")
        if nid not in blocked or "tier" not in note:
            continue
        flags = dict(note.get("data_quality_flags") or {})
        flags["tier_flip_blocked"] = {"from": plan["current"].get(nid), "to": note.get("tier")}
        note["data_quality_flags"] = flags
        note.pop("tier", None)
        note.pop("tier_source", None)
        n += 1
    return n


# ── 风控旗子的来源列整轮不见了 (外部评审 11-04 F01, D-146 前置) ──────────────────────
# synthetic / comment_maintained / paid_promoted 这三个旗子决定一篇 爆 能不能进通道 1、书架、L2 正例。
# 它们的来源列(笔记状态, 和 raw_extra 里声明的 维护情况 / 维护评论50条 或 维护评论 / 爆帖控评置顶 / 爆帖置顶评论 /
# 关注情况)不在 _detect_missing_core_columns 的视野里。运营把其中一列改名 → transform_row 判不出那一路,
# 而 data_quality_flags 照样整份写(synthetic 显式 false、维护情况 声明了就写 paid_promoted false),
# 于是库里的 true 被静默冲掉, 被挡的帖子第二天就回到爆款池。
# 判据: 声明了的来源列这一轮一行都没返回, 表结构里也没有它了, 且这一轮要写的篇里有库里旗子的 reason 点名这一列
# → 那几篇这一族的键沿用库里的值、整轮红。列还在(哪怕这一格空了, 哪怕整列的格子都空了)照常重算, 运营清标记照样
# 清得掉。飞书 list_records 不返回空格子: 运营清掉一列里最后一个标记之后, 这一列一行都不会返回, 和改名长得一样,
# 所以「一行都没返回」之后再拿表结构核一次(table_field_names, 只在这条路上调); 表结构读不到 → 按不见了处理。
# 铺评工单列有过两个名字(维护评论50条 → 维护评论, TUGE 11-25 改名): 「还在不在」照旧【逐列】核(这一轮返回过 / 表结构里
# 有), 不按组 —— 组里另一个名字还在, 不等于数据还在: 它可能是空的、或者只有别的篇有格子(改成代码不认的名字、又有人按
# 旧配置再建了一列空的, 都会这样)。按组核会把闸哑掉, 旗子按一列空格子重算、被静默清掉。改为在沿用那一步按【篇】看:
# 工单列不见了, 而这一篇这一轮已经按这张表认的另一个名字读到了格子(现判的 reason 里有 铺评工单列「…」, 且那个名字这一轮
# 返回过) → 这篇是按同一批格子现判的, 不沿用; 库里旗子点名不见了那一列、这一轮又没按认得的名字读到格子的篇 → 照旧沿用 + 红。
# 代价: 声明了的两个名字有一个不在表里的那几晚, 每晚多读一次飞书表结构和一次库里旗子(TUGE改名之后就是这样)。
# 闸只看 mapping 声明了、代码也认的列: 只改 mapping(两个名字都换成代码不认的)或只从 _CM_TICKET_COLS 摘名字, 跑的时候
# 闸是哑的; 拦这两种改法的是 CI(check_comment_maintained.py ⑯ 开头钉住TUGE / BJS 的 mapping 和 _CM_TICKET_COLS)。只换掉一个名字
# (另一个还声明着)闸照样红。
_SYN_NOTE_STATUS_REASON = "笔记状态含「关注」"
_RISK_FLAG_FAMILIES = ("synthetic", "comment_maintained", "paid_promoted")


def risk_source_columns(mapping: dict) -> dict[str, list[tuple[str, str]]]:
    """{声明了的飞书来源列: [(旗子族, 库里 <族>_reason 里认这一列的子串), ...]}。

    铺评工单列: 认自己的名字, 再加上同组里【这张表没声明】的名字 —— 只声明了新名的表, 库里旧名写的 reason 也认得出来;
    两个都声明了就各认各的, 红的时候点名准(哪几篇的旗子来自哪一列)。"""
    out: dict[str, list[tuple[str, str]]] = {}
    for col, tgt in (mapping.get("field_mapping") or {}).items():
        if tgt == "_note_status_raw":
            out.setdefault(col, []).append(("synthetic", _SYN_NOTE_STATUS_REASON))
    extra = set(mapping.get("project_specific_fields_to_raw_extra") or [])
    for col in (*_CM_TICKET_COLS, _CM_MULTISELECT_COL, *_CM_POSTHOC_COLS):
        if col in extra:
            names = [col, *(c for c in _CM_TICKET_COLS if c != col and c not in extra)] \
                if col in _CM_TICKET_COLS else [col]
            for nm in names:
                out.setdefault(col, []).append(("comment_maintained", f"「{nm}」"))
    for col in PAID_COLS:
        if col in extra:
            out.setdefault(col, []).append(("paid_promoted", f"「{col}」"))
    return out


def table_field_names(fs, specs: list[dict]) -> set[str] | None:
    """这几张飞书表(按同步用的视图)现在的列名并集。读不到 → None(调用方按「列不见了」处理, 即核之前的行为)。"""
    names: set[str] = set()
    try:
        for sp in specs:
            names |= set(fs.list_field_names(sp["app_token"], sp["table_id"], sp.get("view_id")))
    except Exception as exc:  # noqa: BLE001
        # 公开日志只打类名 + code (FeishuAPIError 再加接口、第几页、HTTP 状态码, 不打飞书回的 msg 和 log_id); 本地照旧全打
        detail = _feishu_exc_public(exc) if public_log() else str(exc)
        logger.warning("风控来源列闸: 读飞书表结构失败(%s), 按列不见了处理", scrub_feishu_coords(detail, specs))
        return None
    return names


def stored_flags_batch(client, project_id: str, note_ids: list[str]) -> dict[str, dict] | None:
    """库里这些 note 的 data_quality_flags({note_id: flags}, 不在库里的不出现)。读不到 → None。"""
    out: dict[str, dict] = {}
    ids = sorted(set(note_ids))
    try:
        for i in range(0, len(ids), 100):          # 同 _current_tiers: in_() 走 URL, 分批
            rows = fetch_all_pages(
                client.schema("truth_vault").table("notes").select("note_id, data_quality_flags")
                .eq("project_id", project_id).in_("note_id", ids[i:i + 100]),
                order_by="note_id",
            )
            out.update({r["note_id"]: dict(r.get("data_quality_flags") or {}) for r in rows})
    except Exception as exc:
        logger.warning("风控来源列闸: 读 notes.data_quality_flags 失败(%s)", exc_for_log(exc))
        return None
    return out


def _merge_risk_family(cur: dict, stored: dict, fam: str) -> dict:
    """库里这一族的证据 和 这一轮还在的列现判出来的证据 合起来, 只往「更挡」的方向合(codex #269)。

    不能拿库里的整族替换这一轮的: 别的来源列这一轮新判出来的证据(比如 维护情况 不见了、维护评论50条 这一轮
    新填了 → 铺评工单 + 已铺 N 条)会被换掉, 下游反而放行。合法: 布尔取「任一为 true」; reason 去重拼接(这一轮的在前);
    routes 取并集; seeded 取大; 其余键这一轮有就用这一轮的。并集偏保守(库里旧的 铺评工单 和这一轮的 铺评未跨线
    同时在时照旧挡) —— 这一轮本来就红着等人修列名, 修好之后下一轮整族重算。
    D-150 之后工单列的 seeded 按行数可以 < 50, 这两条仍只往「更挡」合: 库里的 铺评工单 留在 routes 里照挡, seeded 记
    两边大的那个(库里 D-150 之前写的 50、或另一列的档), 不会因为这一轮按行数减得少而放; 那一轮本来就红, 列修好之后
    下一轮按行数重算。"""
    out = {k: v for k, v in cur.items() if k.startswith(fam)}
    old = {k: v for k, v in stored.items() if k.startswith(fam)}
    if cur.get(fam) is True or old.get(fam) is True:
        out[fam] = True
    reasons: list[str] = []
    for src in (cur.get(f"{fam}_reason"), old.get(f"{fam}_reason")):
        for part in str(src or "").split("; "):
            if part and part not in reasons:
                reasons.append(part)
    if reasons:
        out[f"{fam}_reason"] = "; ".join(reasons)
    for k, v in old.items():
        if k in (fam, f"{fam}_reason"):
            continue
        if k == "comment_maintained_routes":
            out[k] = sorted(set(out.get(k) or []) | set(v or []))
        elif k == "comment_maintained_seeded":
            nums = [x for x in (out.get(k), v)
                    if isinstance(x, (int, float)) and not isinstance(x, bool)]
            if nums:
                out[k] = max(nums)
        else:
            out.setdefault(k, v)
    return out


def carry_risk_flags(pending_notes: list[dict], missing: dict[str, list[tuple[str, str]]],
                     stored: dict[str, dict], ticket_cols_read: tuple[str, ...] | set[str] = (),
                     recomputed: dict[str, list[str]] | None = None) -> dict[str, list[str]]:
    """来源列不见了的那一族, 库里 reason 点名这一列且旗子为 true 的篇 → 这一族的键换成库里的。

    只动 payload 里本来就带 data_quality_flags 的篇(不带的 upsert 本来就留库里旧 JSON)。
    铺评工单列(_CM_TICKET_COLS)不见了时, 这一篇这一轮已经按 ticket_cols_read 里的名字(这张表认、这一轮返回过)现判出
    铺评工单列「…」的 → 不沿用(同一批格子换了列名, 照这一轮的), 记进 recomputed {列: [note_id]}(调用方传了才记)。
    回 {列: [沿用了的 note_id, ...]}(只列真有沿用的列)。"""
    hits: dict[str, list[str]] = {}
    for note in pending_notes:
        nid = note.get("note_id")
        sf = stored.get(nid) or {}
        if "data_quality_flags" not in note or not sf:
            continue
        fams: set[str] = set()
        cols: set[str] = set()
        cur_cm = str((note.get("data_quality_flags") or {}).get("comment_maintained_reason") or "")
        ticket_read_here = any(f"铺评工单列「{c}」" in cur_cm for c in ticket_cols_read)
        for col, specs in missing.items():
            if col in _CM_TICKET_COLS and ticket_read_here:
                if recomputed is not None and any(
                        sf.get(fam) is True and needle in str(sf.get(f"{fam}_reason") or "") for fam, needle in specs):
                    recomputed.setdefault(col, []).append(nid)
                continue
            for fam, needle in specs:
                if sf.get(fam) is True and needle in str(sf.get(f"{fam}_reason") or ""):
                    fams.add(fam)
                    cols.add(col)
        if not fams:
            continue
        flags = dict(note.get("data_quality_flags") or {})
        for fam in fams:
            merged = _merge_risk_family(flags, sf, fam)
            for k in [k for k in flags if k.startswith(fam)]:
                del flags[k]
            flags.update(merged)
        flags["risk_flags_carried_from_db"] = sorted(cols)
        note["data_quality_flags"] = flags
        for col in cols:
            hits.setdefault(col, []).append(nid)
    return hits


# ── 绊线: 没认的「维护评论」落在指标型爆款上 (11-26, SPX 11-24 起有一列未声明的「维护评论」) ──────────────
# _CM_TICKET_DECLARED_ONLY 里的名字只在声明了的表里当铺评工单列认。没声明的表里它有值, 今天不挡任何帖; 可哪天这样一篇
# 被标成 爆 / 大爆、评论数扣掉这一格的行数又不过爆线, 认了就该挡, 不认它就进了书架、通道 1、L2 正例, 没人知道。
# 只看 爆 / 大爆: 铺评工单只挡指标型 tier(参考、趴认不认都一样)。已经被别的路挡住的(synthetic / 铺评工单)不算。
# 评论数缺失也算(证明不了过线, 同 ⑦ 减法)。红了 → 工程先看值, 在那张表的 mapping 里声明这一列(运营不用做什么), 在 ⑯ 开头
# 给那张表加一条钉。11-26 补: 加上的当晚就在 BJS_phase2 红了一次(一篇爆 67−20=47), 照设计 —— 看过值之后声明了 BJS 的这一列;
# SPX_phase1 照旧不声明, 还归这道绊线看。声明了的表这里回 [](names 是空的; ⑯q 把旗子摘掉再问一次, 钉着这一条)。
def undeclared_ticket_on_positive(mapping: dict, pending_notes: list[dict]) -> list[str]:
    """回这一轮踩线的篇(「note_id(tier, 评论数, 列 N 行)」), 没有回 []。"""
    names = [c for c in _CM_TICKET_DECLARED_ONLY if c not in cm_ticket_cols(mapping)]
    out: list[str] = []
    if not names:
        return out
    for note in pending_notes:
        if note.get("tier") not in ("爆", "大爆"):
            continue
        flags = note.get("data_quality_flags") or {}
        if flags.get("synthetic") is True or _CM_ROUTE_TICKET in (flags.get("comment_maintained_routes") or []):
            continue
        extra = note.get("raw_extra") or {}
        und = extra.get("_undeclared") or {}
        for c in names:
            cell = und.get(c)
            if cell in (None, "", []):
                cell = extra.get(c)
            if cell in (None, "", []):
                continue
            n, _how = ticket_seeded(c, cell)
            cc = note.get("comments_count")
            if isinstance(cc, (int, float)) and not isinstance(cc, bool) and cc - n >= _COMMENT_TIER_BAO:
                continue
            out.append(f"{note.get('note_id')}({note.get('tier')}, 评论数 {cc}, 「{c}」{n} 行)")
    return out


def _failed_rows_already_in_db(
    client, project_id: str, record_ids: set[str],
) -> set[str]:
    """这一轮没处理成的行里, 【库里已经有 note】的那些 → note_id 集合。

    对账的判据是「库里这条 note 这轮没盖上戳 → 它可能从飞书消失了」。一条行没处理成
    就不会盖戳, 所以:
      · 它在库里**已经有 note** → 这条 note 会被误报成「消失了」。必须挡住对账。
      · 它在库里**根本没有 note** → 它对对账一个字都贡献不了, 挡也没用。

    SPX 就是后一种: 那 27 行「抖音接抖音」从来没进过库(实测 27/27 无对应 note),
    却把整个项目的对账挡了 11 天, 期间攒下 209 条从没盖过戳的 note、其中 160 条
    已经有下游产物。挡一件不可能发生的事, 代价是真的孤儿行没人盘。

    ⚠️ 读不到库 → 返回**全部** id(退回旧行为: 全挡)。这道闸是放宽, 放宽的前提查不到
       就不该放宽。
    """
    if not record_ids:
        return set()
    ids = sorted(f"{project_id}_{r}" for r in record_ids)
    found: set[str] = set()
    try:
        for i in range(0, len(ids), 100):     # in_() 走 URL, 分批免得撑爆
            chunk = ids[i:i + 100]
            rows = fetch_all_pages(
                client.schema("truth_vault").table("notes").select("note_id")
                .eq("project_id", project_id).in_("note_id", chunk),
                order_by="note_id",
            )
            found.update(r["note_id"] for r in rows)
    except Exception as exc:
        logger.warning(
            "对账前置检查: 读 notes 失败(%s) —— 按最保守处理, 当成这些行在库里都有 note,"
            "本轮照旧不盖戳不对账。", exc_for_log(exc))
        return set(ids)
    return found


def transform_row(
    mapping: dict,
    feishu_record_id: str,
    raw_fields: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    """Transform a Feishu row into:
        - note_dict: row ready for truth_vault.notes UPSERT
        - metric_dict: row ready for truth_vault.metric_snapshots INSERT (or None)
        - undeclared_fields: column names not in field_mapping AND not in
          project_specific_fields_to_raw_extra; trigger quarantine if non-empty.
    """
    field_mapping = mapping["field_mapping"]
    fields_to_raw_extra = set(mapping.get("project_specific_fields_to_raw_extra", []))
    # _LINEAGE_COLS (R-031) 全局预声明 → 飞书表加 autowriter 回灌列时不再整行 quarantine。
    declared = set(field_mapping.keys()) | fields_to_raw_extra | set(_LINEAGE_COLS)

    # Allow control fields that are always present in Feishu API responses
    # but not user-defined columns
    ignored_meta_keys = {"_record_id", "_created_time", "_last_modified_time"}

    undeclared: list[str] = [
        col for col in raw_fields.keys()
        if col not in declared and col not in ignored_meta_keys
    ]

    note: dict[str, Any] = {
        "note_id": make_note_id(mapping["project_id"], feishu_record_id),
        "project_id": mapping["project_id"],
        "platform": mapping.get("platform", "xiaohongshu"),
        "feishu_record_id": feishu_record_id,
        # ingested_at intentionally NOT set here. The schema sets
        # DEFAULT NOW() on insert, and a BEFORE UPDATE trigger
        # (preserve_ingested_at) reverts it on every UPSERT-as-update.
        # Setting it client-side would let the trigger silently overwrite
        # what we send, which is wasteful and confusing.
    }
    intermediates: dict[str, Any] = {}
    raw_extra: dict[str, Any] = {}

    for feishu_col, schema_target in field_mapping.items():
        if feishu_col not in raw_fields:
            continue
        value = raw_fields[feishu_col]
        if schema_target.startswith("_"):
            intermediates[schema_target] = value
        else:
            note[schema_target] = _coerce_value(schema_target, value)

    # ── 未来的 publish_time 不入库 (2026-10-08 审计 B-14, D-091) ──────────────────────
    # 运营手滑 / 预排期的日期以前原样进库: 10-08 实查 10 行 publish_time 在未来(最远 10-11)。
    # 它漏到 6 个消费者: hours_since_publish 负数、projects.end_date 跑到未来、era_tag 成未来
    # 季度、通道 1 的 12 个月窗放行、v_flywheel_sync_status 同、写作台 tvlink 的 lag_days。
    # 原值留在 raw_extra 里可追, 列置空, 旗子可查。只在超过 24 小时才算未来: 时区 / 当天凌晨
    # 填的"今天"不该被夹掉。
    pt = note.get("publish_time")
    if pt is not None and _is_future_publish_time(pt):
        raw_extra["_publish_time_raw"] = pt
        note["publish_time"] = None
        flags = dict(note.get("data_quality_flags") or {})
        flags["publish_time_future"] = str(pt)[:40]
        note["data_quality_flags"] = flags

    # ── metrics_from_kv_text: 指标藏在「键：值；」文本 cell 里的表 ────────────────
    #   yaml: metrics_from_kv_text:
    #           sources: [数据汇总-第1次, 数据汇总-第2次, 数据汇总-第3次]   # 【从旧到新】
    #           anchor: 播放量
    #           extract: { impressions: [播放量], interactions: [点赞量,评论量,分享量,收藏量] }
    #
    # 背景(LNKT_phase1 / 抖音): 这张表没有独立的曝光/互动列, 一次数据回收的所有指标被塞进
    # 一个文本 cell。实测 214/299 行有值, 20 个核心键在每个快照里都出现, 格式完全规整。
    #
    # 【取最后一个有值的快照, 不取各键的最大值】—— 两条理由:
    #   ① 一行的各项指标必须来自【同一次回收】, 否则播放量取第2次、点赞量取第3次, 拼出来的
    #      互动率是假的;
    #   ② 实测 154 行三次都有的里面, 12 行出现"晚的快照反而更小"(累计值不该降)。成因至少三种:
    #      第1次之后塌掉(像换了条帖, 1202→96)、第3次原样等于第1次(把旧值又粘了一遍)、
    #      小幅回落(评论被删)。没有一条规则对三种都对, 而取最大值会在第一种上把 104 放大成
    #      1202 —— 凭空造爆款正是本仓今天一整天在防的事。取最后一次永远不会大于运营最近一次读数。
    # 但【不静默】: 遇到"更早的快照 anchor 更大"就在 data_quality_flags 里标出来, 可查。
    kv_spec = mapping.get("metrics_from_kv_text") or {}
    if kv_spec.get("sources") and kv_spec.get("extract"):
        anchor_key = kv_spec.get("anchor")
        snapshots = [
            (col, parse_kv_metrics(raw_fields.get(col)))
            for col in kv_spec["sources"]
        ]
        non_empty = [(col, m) for col, m in snapshots if m]
        if non_empty:
            picked_col, picked = non_empty[-1]          # sources 按从旧到新排, 取最后一个
            for target_col, src_keys in kv_spec["extract"].items():
                if note.get(target_col) is not None:    # 不覆盖 field_mapping 的真值
                    continue
                vals = [picked[k] for k in src_keys if k in picked]
                if vals:
                    total = sum(vals)
                    note[target_col] = int(total) if target_col in _NUMERIC_COLS else total
            if anchor_key:
                seen = [m[anchor_key] for _, m in non_empty if anchor_key in m]
                if seen and picked.get(anchor_key) is not None and max(seen) > picked[anchor_key]:
                    flags = dict(note.get("data_quality_flags") or {})
                    flags["metrics_snapshot_regressed"] = {
                        "picked": picked_col,
                        "picked_value": picked[anchor_key],
                        "max_seen": max(seen),
                    }
                    note["data_quality_flags"] = flags

    # ── computed_fields: 合成数值列(早期表无单一「互动量」, 只有 点赞/收藏/分享/评论 分列)──
    #   yaml:  computed_fields: { interactions: { sum: [点赞数, 收藏数, 分享数, 评论数] } }
    # 把多列 parse_numeric 后求和写进目标数值列 —— 支持 TGV 这类无聚合互动量的表做 数值推断
    # tier + 看板互动展示。注意:① 源列仍须在 field_mapping/raw_extra 声明(否则 D-021 整行
    # quarantine), 求和只读不消费, 源分项照常进 raw_extra 留痕;② 仅当目标列【还没被 field_mapping
    # 显式赋值】时才写, 不覆盖直接映射的真值;③ 全空 → 不写(保持 None, 不写 0 冒充有数据)。
    for target_col, spec in (mapping.get("computed_fields") or {}).items():
        if not isinstance(spec, dict) or not spec.get("sum"):
            continue
        if note.get(target_col) is not None:
            continue
        total, seen = 0.0, False
        for src_col in spec["sum"]:
            v = parse_numeric(raw_fields.get(src_col))
            if v is not None:
                total += v
                seen = True
        if seen:
            note[target_col] = int(total) if target_col in _NUMERIC_COLS else total

    # Project-specific allowlist → raw_extra
    for feishu_col in fields_to_raw_extra:
        if feishu_col in raw_fields:
            raw_extra[feishu_col] = raw_fields[feishu_col]

    # ── 未声明列 → raw_extra["_undeclared"], 行照常入库 (D-055, owner 2026-09-11) ──
    # owner: 运营在飞书加的非核心列, 他不说就是不需要进库的; 先收着, 等大更新再一起处理。
    #
    # 关键的一点(它让这件事比看上去干净): **未声明的列按定义不可能是核心列** ——
    # 核心 = field_mapping 的键, 而那些都在 declared 里。所以这里吸收的一定是非核心列,
    # 不存在"把核心数据静默吞掉"的风险。真正危险的是反方向: 已声明的核心列从飞书消失
    # (改名/删除), 那一路在主循环收尾处单独判、单独红 —— 见 _missing_core_columns。
    #
    # 单独放在 "_undeclared" 下而不是摊平进 raw_extra: 摊平了就和【运营 review 过、
    # 特意声明进 raw_extra】的列长得一模一样, 那份"待处理清单"就没了。
    if undeclared:
        raw_extra["_undeclared"] = {c: raw_fields[c] for c in undeclared}
    if raw_extra:
        note["raw_extra"] = raw_extra

    # ── R-031: autowriter 回灌 lineage 列 → FK 列 + raw_extra ──
    # 两个 UUID 列提升进 notes 的跨 schema FK 列 (UUID 字符串直接写; 用 _direction_key 把飞书
    # 富文本 list[dict{text}] / 单选 dict 展平成纯串, 同其它 cell 的处理)。其余 4 列留 raw_extra。
    # 格有值但不是 UUID (被人改坏了): 和空格一样【不带这个键】—— 库里的值留着; 写 None 会把写作台回填的
    # 冲掉。原值收进 raw_extra._lineage_id_invalid, main 按项目出一行告警, 这一行其余内容照常入库。
    # 以前是原样送进 UUID 列, 库把整行拒掉, 正文和指标跟着进不来。
    for feishu_col, fk_col in _LINEAGE_FK_COLS.items():
        if feishu_col in raw_fields:
            uuid_val = _direction_key(raw_fields[feishu_col]).strip()
            if uuid_val and _UUID_RE.fullmatch(uuid_val):
                note[fk_col] = uuid_val
            elif uuid_val:
                note.setdefault("raw_extra", {}).setdefault(_LINEAGE_INVALID_KEY, {})[feishu_col] = raw_fields[feishu_col]
    for feishu_col in _LINEAGE_RAW_EXTRA_COLS:
        if feishu_col in raw_fields and raw_fields[feishu_col] not in (None, "", []):
            note.setdefault("raw_extra", {})[feishu_col] = raw_fields[feishu_col]

    # ── Secondary processing per mapping ──
    consumed_intermediates: set[str] = set()

    # tier_extraction: A/B families map 「状态」→ _status_raw; C family (TGV/QSHG)
    # maps 「备注」→ _note_for_tier. Pick the intermediate based on the yaml's
    # `tier_extraction.source` ("状态字段" or "备注字段"). Bug fix: previously
    # only _status_raw was checked, which silently dropped tier for C-family
    # projects (TGV_1's 47 「新爆」 records would end up tier=NULL).
    tier_extraction = mapping.get("tier_extraction") or {}
    tier_source = tier_extraction.get("source", "状态字段")
    tier_intermediate_key = (
        "_note_for_tier" if tier_source == "备注字段" else "_status_raw"
    )
    if tier_intermediate_key in intermediates and tier_extraction.get("rules"):
        raw_status = intermediates[tier_intermediate_key]
        note["tier"] = extract_tier(raw_status, tier_extraction["rules"])
        # Track tier_source so downstream views can distinguish 状态字段 vs 备注字段
        # vs 数值推断 (the latter still TODO — see numeric fallback).
        note["tier_source"] = tier_source
        consumed_intermediates.add(tier_intermediate_key)
        # 状态格有值、规则一个都没命中 → tier NULL 但 tier_source='状态字段': 以前静默。
        # 10-08 实查 106 行(XIWU 当年「已发布」填进方向列的同款事故, 这次在状态列)。打旗子, 主循环计数告警
        # (审计 B-13 后半, D-091)。不改 tier 的取值: tier 是钱字段, 这里只让它可见。
        if note["tier"] is None and raw_status not in (None, "", []):
            flags = dict(note.get("data_quality_flags") or {})
            flags["tier_unmapped"] = str(_direction_key(raw_status))[:80]
            note["data_quality_flags"] = flags
    if "_intent_raw" in intermediates and "intent_mapping" in mapping:
        note["intent"] = map_intent(
            intermediates["_intent_raw"],
            mapping["intent_mapping"],
        )
        consumed_intermediates.add("_intent_raw")
    if "_direction_raw" in intermediates:
        raw_dir = intermediates["_direction_raw"]
        # Always keep the raw value in raw_extra for traceability/annotation
        note.setdefault("raw_extra", {})["_direction_raw"] = raw_dir
        consumed_intermediates.add("_direction_raw")
        # Feishu may return 方向 as a list (multi-select / rich-text segments);
        # flatten to a hashable string for the dict-key lookups below.
        # dir_key = 运营填的原值 (excluded_directions / direction_unmapped 按它); lookup_key = 去掉
        # direction_ignore_tokens 之后查 direction_decomposition 的键 (I-17; 没配的 mapping 两个一样)。
        dir_key = _direction_key(raw_dir)
        lookup_key = effective_direction_key(raw_dir, mapping)

        # Apply the deterministic portion of direction_decomposition. For
        # single-direction configs (no sub_directions), we can lift
        # content_format / target_audience / user_pain_point / product_focus
        # and intent_override straight from the yaml — no LLM needed. Configs
        # with sub_directions (NUC_phase1's nutritional / surgery branches)
        # still require LLM sub-classification and are skipped here; the
        # raw direction stays in raw_extra so an annotation pass can resolve
        # it. excluded_directions is honored as 'quarantine via tier_source'.
        decomposition = (mapping.get("direction_decomposition") or {}).get(lookup_key)

        # ── 方向列被写坏时的正文兜底(D-049) ──────────────────────────────
        # 只在【查不到】时进来: 运营填对了的方向永远压过正文推断, 一行都不覆盖。
        # 触发场景是 XIWU —— 2026-08-24 起整批新行的「方向」被填成了「已发布」,
        # 那是「发布状态」的取值。方向列拿不到 → 这些行 content_format /
        # target_audience / user_pain_point 全空, 等于白入库。
        #
        # ⚠️ 推断出来的方向【只用来 lift content_format 那几列】, 不参与下面的
        # excluded_directions —— 那个按【运营填的原值】判。理由同 D-048: tier 是钱字段,
        # 不让任何推断去动它。
        lifted = decomposition
        if decomposition is None:
            inferred = infer_direction_from_content(
                note.get("raw_content"), mapping.get("direction_from_content"))
            cand = ((mapping.get("direction_decomposition") or {})
                    .get((inferred or {}).get("direction")))
            if inferred is not None and cand is not None:
                lifted = cand
                note.setdefault("raw_extra", {})["_direction_inferred"] = inferred
                # 同时把【源头问题】记下来: 方向列里躺着 mapping 不认识的值。
                # 不进 synthetic(那把闸是挡伪爆贴的), 只是可查、可在看板上摊开。
                flags = dict(note.get("data_quality_flags") or {})
                flags["direction_unmapped"] = {
                    "raw": dir_key, "inferred": inferred["direction"]}
                note["data_quality_flags"] = flags

        if lifted is not None and "sub_directions" not in lifted:
            for col in ("content_format", "target_audience",
                        "user_pain_point", "product_focus"):
                val = lifted.get(col)
                if val is not None and col not in note:
                    note[col] = val
            if lifted.get("intent_override") is not None:
                note["intent"] = lifted["intent_override"]

        # ── 方向抬不了 → 显式清掉旧方向抬上来的人群 / 痛点 / 产品焦点 (I-17, D-122「定了什么」第 5 条) ──────
        # 这三列只有两条来路: 这里的「直接抬」和 essence 的子方向。方向格有值、却什么都抬不了 (mapping 里没有这个方向,
        # 或只登记了 layer; 也没有正文推断) 时, 库里的值只能是以前那个方向抬的, 已经不对了。它们在 UPSERT_PROTECTED_COLS 里,
        # 不送就留着旧值 —— 所以送 None。无状态、每晚自愈: 方向哪天又抬得了, 下一晚照常写回去。
        # 不碰: 有 sub_directions 的方向 (essence 管); content_format (essence 每篇都写, 恢复在 main 里, 见 restore_content_format)。
        if not direction_lifts_profile(lifted) and not (lifted is not None and "sub_directions" in lifted):
            for col in _PROFILE_CLEAR_COLS:
                note.setdefault(col, None)

        # Honor excluded_directions (NRT_phase3's "女性自发, 男性自发" anomaly):
        # mark as data-anomalous so downstream training queries filter it out
        # without losing the row.
        for excluded in (mapping.get("excluded_directions") or []):
            if excluded.get("direction") == dir_key:
                note["tier"] = "数据异常"
                note["tier_source"] = "数据异常"
                break

    # ── 内容层 (D-140): 方向原值 → mapping 写明的 layer / 严格词规则 → intent → NULL (_common.derive_layer)。
    # 每行都带这个键 (值可以是 None): 方向改了 / 清空了, 库里的内容层跟着变, 批量 upsert 也不会混出「有的行没带」。
    # 库里还没有这一列 (v1_24 没跑) 时 main 在写库之前整列拿掉, 不在这里判 (transform_row 不连库)。
    note["content_layer"] = derive_layer(intermediates.get("_direction_raw"), mapping, note.get("intent"))

    # ── Numeric tier fallback —— 只认评论数 (D-062) ──
    # 没有文本规则命中(tier None)或映成占位的「未知」时, 若评论数已经过线就推 爆/大爆,
    # 免得一条数据上已经达标的帖永远停在 未知、进不了飞轮。尺子见 _COMMENT_TIER_*。
    #   · 只看 comments_count。没有评论数的项目【不推断】—— 互动量不是判爆依据, 拿它猜
    #     就是 2026-09-17 前的错(运营口径见 ops-answers Q1)。
    #   · 「评估中」不在这里: 它现在是正式档位(mapping 映成 评估中 而非 未知), 运营明说
    #     20~50 条评论的帖不用动。若哪张表还把它映成 未知, CI 的 mapping 守卫会红。
    #   · 只向上推, 不推 趴/评估中 (新帖评论数天然少)。tier_source 只在真推了时才改写。
    existing_tier = note.get("tier")
    if existing_tier in (None, "未知") and note.get("comments_count") is not None:
        n_comments = note["comments_count"]
        if n_comments >= _COMMENT_TIER_DABAO:
            note["tier"] = "大爆"
            note["tier_source"] = "数值推断"
        elif n_comments >= _COMMENT_TIER_BAO:
            note["tier"] = "爆"
            note["tier_source"] = "数值推断"

    # ── 观众分析 → actual_audience_data (确定性解析, 不用 LLM) ──
    # 飞书「观众分析」列映射成 _audience_raw 时, 解析半结构化文本
    # ("性别分布：男4%女96%；年龄分布：...；阅读时长：12.5秒") 进 JSONB.
    # 解析不出 (None) 而格子不是空的 → 归一后的原文留在 raw_extra._audience_raw (批 4 ⑩a, D-169 ⑦)。以前这一路什么都不存,
    # 原文就丢了 (列体检 11-25 §3b #1)。只剩模板没填数的格子 (「性别分布：；年龄分布：」) 也留: 规则就是「解析不出、又不是空的」。
    # 解析成功的不另存: actual_audience_data._raw 里已经有原文 (截到 500 字; 12-01 生产最长的格子 250 字)。
    # 不管解没解出来都算消费掉, 免得收尾的 leftover 把没归一的富文本 list 原样塞进 raw_extra。
    # raw_extra 每轮整份重写: 哪天这一格解析得出来了, 旧的 _audience_raw 就没了, 不会两边都有。
    # 守卫: scripts/check_audience_actual.py §2 §3。
    if "_audience_raw" in intermediates:
        # parse_audience_analysis 内部已把 list/dict(富文本多段)归一成【；分段文本】再解析
        # (见 _common._audience_text: 段空串拼接、保住 ；分段, 不像 _direction_key 用逗号连)——
        # 飞书把「观众分析」返回成富文本 list 时也不再静默丢数据(codex PR#59)。留原文走同一个归一。
        parsed_audience = parse_audience_analysis(intermediates["_audience_raw"])
        if parsed_audience:
            note["actual_audience_data"] = parsed_audience
            note["audience_actual_synced_at"] = _iso_now()
        else:
            aud_text = _audience_text(intermediates["_audience_raw"]).strip()
            if aud_text:
                note.setdefault("raw_extra", {})["_audience_raw"] = aud_text
        consumed_intermediates.add("_audience_raw")

    # ── 伪爆贴标记(synthetic)= 运营人工判定的"假爆款", 指标不可信 → 【最高优先级】不算爆款 ──
    #   两个【真实信号】(任一成立 → synthetic=true, 写同一个 data_quality_flags.synthetic):
    #   A) 笔记状态(_note_status_raw)含「关注」—— WTG 式人工伪爆贴标记。
    #   C) tier 源(流量状态/状态/备注)值命中 _SYNTHETIC_TIER_SRC_RE —— RIO 式:运营直接在状态列
    #      写「伪爆贴500」「伪爆帖500」「伪20评」等。
    #      ⚠️ tier 规则 match_contains「爆贴」会把「伪爆贴」误读成 爆;synthetic 在此【独立】按原始
    #      tier 源字串判定、与最终 tier 取值无关 —— 确保假爆款【不论 tier 怎么定】都被剔出爆款/飞轮。
    #   synthetic=true → ① 排除出种草飞轮(通道1 ssll + 通道2 书架, 含 ssll 自愈回收);
    #     ② 看板 v_dash_* 把 synthetic 爆/大爆剔出爆款数/命中率(全局, 不分 tier_source)。
    #   清除路径(关键): 只要本次能判定(笔记状态在场 或 tier 源在场)就【显式写】true/false —— 否则
    #     upsert 漏列保留 DB 旧值, 运营事后改状态后旧 synthetic 会永久残留(codex PR #19 / PR #91 review)。
    #   〔历史:曾用"无曝光 opt-in"(unmeasured_status_baokuan_is_synthetic)判 RIO 伪爆贴 —— 标准错误
    #     (与曝光有无无关, 2026-06-10 用户纠正), 改为读 tier 源的「伪爆贴」字样, opt-in 已废。〕
    syn_reasons: list[str] = []
    note_status_seen = "_note_status_raw" in intermediates
    if note_status_seen:
        nsr = str(intermediates["_note_status_raw"] or "")
        note.setdefault("raw_extra", {})["_note_status_raw"] = nsr
        consumed_intermediates.add("_note_status_raw")
        if "关注" in nsr:
            syn_reasons.append(f"{_SYN_NOTE_STATUS_REASON}= 人工伪爆贴; 指标不可信")
    # tier 源原始字串(流量状态/状态/备注): 留痕进 raw_extra(此前被 tier 消费掉、库里不可见,
    # 排查伪爆贴困难)+ 用于「伪爆贴」检测。tier_intermediate_key 见上方 tier_extraction 段。
    tier_src_seen = tier_intermediate_key in intermediates
    tier_src_str = str(intermediates.get(tier_intermediate_key) or "") if tier_src_seen else ""
    if tier_src_seen:
        note.setdefault("raw_extra", {})["_tier_source_raw"] = tier_src_str
        syn_hit = _SYNTHETIC_TIER_SRC_RE.search(tier_src_str)
        if syn_hit:
            syn_reasons.append(
                f"流量状态/状态标注「{syn_hit.group(0)}」= 运营人工判定的假数据; 指标不可信"
            )
    if note_status_seen or tier_src_seen:
        flags = dict(note.get("data_quality_flags") or {})
        if syn_reasons:
            flags["synthetic"] = True
            flags["synthetic_reason"] = "; ".join(syn_reasons)
        else:
            flags["synthetic"] = False
            flags.pop("synthetic_reason", None)
        note["data_quality_flags"] = flags

    # ── 评论区人工干预标记(见文件头 _COMMENT_MAINTAINED_* 三个常量的判据)──────────
    # 【七处判据点 / 两条 route】任一成立即为 true(2026-09-22 更正: 此前写"三路信号",
    # 与代码对不上, 照它数来路会漏掉 pinned_comment 和 _CM_POSTHOC_COLS)。判据点是:
    #   ① tier 源含「控评」          → route ②
    #   ② _CM_TICKET_COLS 列非空      → route ①
    #   ③ _CM_POSTHOC_COLS 列非空     → route ②
    #   ④ typed 列 pinned_comment 非空 → route ②
    #   ⑤ 「评论状态」含后验干预取值   → route ②
    #   ⑥ 「维护情况」按取值分路       → route ① 或 ②(2026-09-22 新增)
    #   ⑧ linkcheck「置顶状态」= 置顶成功 / 置顶掉了 → route ②(批 4 ⑤ 新增; ⑦ 是下面的减法, 不是判据点)
    # ⚠️ 挡不住什么(D-051): 挡不住只在别的列里记铺评的表。判据点 ⑥ 上线前,
    # BJS/ANSHEN 有 14 行 爆/大爆 运营自己标了「关注」(=已铺20条)而 TV 一行都没标,
    # 14 行已推 ssll、14 行在书架、11 行在 L2 正例。
    # 全部判据都【不在场】时不写这个键 —— 与 synthetic 的处理不同:
    #   synthetic 只要"能判定"就显式写 true/false(否则运营改了状态旧值会残留);
    #   这里没有"能判定"的对称概念 —— 一张表压根没有控评列, 不等于它的帖子没被控评,
    #   写 false 会是【假阴性冒充已核实】。宁可缺键, 让下游区分"没被控评"和"不知道"。
    cm_reasons: list[str] = []
    cm_routes: set[str] = set()

    def _cm_hit(route: str, why: str) -> None:
        cm_routes.add(route)
        cm_reasons.append(f"[{route}] {why}")

    if tier_src_seen and _COMMENT_MAINTAINED_TIER_RE.search(tier_src_str):
        _cm_hit(_CM_ROUTE_POSTHOC, "tier 源标注「控评」")
    _re_all = note.get("raw_extra") or {}
    # 未声明列被 D-055 收在 raw_extra._undeclared 下, 声明了的在 raw_extra 顶层。「评论状态」以前在
    # BJS/SPX 没声明、走 _undeclared; 现在两张表都声明了 (SPX 早先, BJS 批 4 ⑦①), 但新接的表、运营新加的
    # 同类列照样会先落 _undeclared。两处都要看, 否则同一个运营动作会因为"这张表声明没声明"而时有时无。
    _re_und = _re_all.get("_undeclared") or {}

    def _cm_cell(col: str):
        v = _re_all.get(col)
        return v if v not in (None, "", []) else _re_und.get(col)

    cm_seeded = 0          # 运营自己铺进去、且【计入评论数】的条数(2026-09-22 确认)
    for _col in cm_ticket_cols(mapping):   # 「维护评论」只在声明了的表里认 (TUGE 11-25 改名, 见 _CM_TICKET_COLS)
        _cell = _cm_cell(_col)
        if _cell not in (None, "", []):
            # 已铺 = 这一格里的行数, 封顶 50; 数不出按 50 (D-150)。说明写进 reason, 人能对着格子核。
            _n, _how = ticket_seeded(_col, _cell)
            _cm_hit(_CM_ROUTE_TICKET, f"挂了铺评工单列「{_col}」({_how})")
            cm_seeded = max(cm_seeded, _n)
    # ⑥ 「维护情况」多选 —— 按取值分路(A2)。同一行可以同时命中两条 route:
    #   实测 BJS 6 行「控评&置顶✅」100% 同时带「关注+✅」, 按行拆不开;
    #   SPX 23 行「控评&置顶✅」里只有 1 行与铺评类共现。所以不做二选一。
    _mv = _cm_cell(_CM_MULTISELECT_COL)
    if _mv not in (None, "", []):
        _mv_items = _mv if isinstance(_mv, list) else [_mv]
        _mv_items = [str(v).strip() for v in _mv_items if str(v).strip()]
        for _v in _mv_items:
            if _v in _CM_MV_TICKET:
                _n = _CM_MV_TICKET[_v]
                _cm_hit(_CM_ROUTE_TICKET,
                        f"「{_CM_MULTISELECT_COL}」取值「{_v}」= 已铺 {_n} 条评论")
                cm_seeded = max(cm_seeded, _n)
            elif _v in _CM_MV_POSTHOC:
                _cm_hit(_CM_ROUTE_POSTHOC,
                        f"「{_CM_MULTISELECT_COL}」取值「{_v}」= 对已起量帖做的二次运营")
            # _CM_MV_TODO(「✅」= 需要做50条)是【待办】, 既不算已铺也不算干预, 故意不判。
            # 投流取值(🍟 / 已投流)由 paid_promoted 那一路处理, 这里不碰。
    # ③ 只认【做过】的标签: 待置顶 / 待做评论 / 等解封后控评 / 素人退出无法回收 这类待办和做不成的不算 (列体检 2026-11-25)。
    #   reason 文字不变, 已经标过的行每晚写出同一份 JSON。
    for _col in _CM_POSTHOC_COLS:
        if posthoc_done_labels(_cm_cell(_col)):
            _cm_hit(_CM_ROUTE_POSTHOC, f"挂了爆帖控评/置顶列「{_col}」")
    # ④ typed 列 pinned_comment(模板把「爆帖置顶评论」映到这里)—— 映成 typed 列的表在
    # raw_extra 里查不到那一列, 上面那个循环会漏掉它(生产 127 行, 126 行是爆款)。
    # 运营 2026-09-17 确认: 这列填的是「第一屏有没有置顶显示」; 置顶只有作者能做、
    # 列名就叫爆帖置顶评论 → 属起量后干预。owner 拍板并入 route ② (D-062)。同 ③ 只认做过的标签。
    if posthoc_done_labels(note.get("pinned_comment")):
        _cm_hit(_CM_ROUTE_POSTHOC, "typed 列 pinned_comment 非空 = 做了置顶")
    _cstat = _cm_cell("评论状态")
    if _cstat not in (None, "", []):
        _cstat_s = str(_cstat)
        for _hit in _COMMENT_MAINTAINED_STATUS:
            if _hit in _cstat_s:
                _cm_hit(_CM_ROUTE_POSTHOC, f"评论状态「{_hit}」= 起量后的二次干预")
                break
    # ⑧ linkcheck「置顶状态」(批 4 ⑤): 只认 置顶成功 / 置顶掉了 这两个值, 「无置顶」、空、认不出的都不算 (常量旁边有说明)。
    #    格子经 _cm_cell 读, 先顶层、再 _undeclared。放在 ③④⑤ 之后: 这一句接在 reason 最后, 已经标过的篇前面几句不动。
    if pin_status_value(_cm_cell(_CM_PIN_STATUS_COL)) in _CM_PIN_STATUS_DONE:
        _cm_hit(_CM_ROUTE_POSTHOC, _CM_PIN_STATUS_REASON)
    # ⑦ 减法重判 (owner 2026-09-23, D-084 B1): 运营确认铺进去的评论【计入】评论数, 那就直接减 ——
    #    评论数 − 已铺条数 仍 ≥ 爆线(_COMMENT_TIER_BAO) 的, 是扣掉铺评也过线的真赢家, 不按铺评工单剔,
    #    改记 route「铺评未跨线」(信息性: 书架 / L2 / 通道 1 只认「铺评工单」, 所以一律放行; seeded
    #    照记, 别当特征)。不够线的照旧 铺评工单。评论数缺失时【不减】(证明不了过线, 照旧剔)。
    #    tier 本身不改: 减法只决定挡不挡, 不重判档位。反证见 check_comment_maintained.py ⑬。
    #    D-150 (owner 2026-11-10): 工单列减的是格子里的行数(封顶 50, 数不出按 50), 不再一律 50; 反证见 ⑮。
    if _CM_ROUTE_TICKET in cm_routes and cm_seeded:
        _cc = note.get("comments_count")
        if isinstance(_cc, (int, float)) and not isinstance(_cc, bool) and _cc - cm_seeded >= _COMMENT_TIER_BAO:
            cm_routes.discard(_CM_ROUTE_TICKET)
            cm_routes.add(_CM_ROUTE_SEEDED_OK)
            cm_reasons.append(f"[{_CM_ROUTE_SEEDED_OK}] 评论数 {int(_cc)} − 已铺 {cm_seeded} = {int(_cc) - cm_seeded}"
                              f" ≥ {_COMMENT_TIER_BAO}, 扣掉铺评仍过线, 不按铺评工单剔")
    if cm_reasons:
        flags = dict(note.get("data_quality_flags") or {})
        flags["comment_maintained"] = True
        # 下游按 routes 决定去留: 铺评工单 → 剔出 L2 正例; 起量后干预 → 留作正例但别当特征。
        # sorted 是为了 upsert 幂等 —— set 的迭代序不稳定, 不排序会让同一行每晚写出不同的
        # JSON, 看上去像数据在变。
        flags["comment_maintained_routes"] = sorted(cm_routes)
        flags["comment_maintained_reason"] = "; ".join(cm_reasons)
        # 运营 2026-09-22 确认铺的评论【计入】表里看到的评论数 → 上面 ⑦ 已按减法决定挡不挡
        # (owner 2026-09-23 拍板, D-084 B1); tier 本身仍不动。
        # 取 max 而不是求和: 同一行的多个标记描述的是同一批评论(「关注」+「重点关注⭐️」
        # 是 20 和 50 两档, 不是 70 条), 求和会重复计数。
        if cm_seeded:
            flags["comment_maintained_seeded"] = cm_seeded
        note["data_quality_flags"] = flags

    # ── 投流三态(A4 → D-133 元素精确匹配)。写 data_quality_flags.paid_promoted: True/False/缺键 ──
    #   命中 (M/D🍟 / 已投流，等回收数据 / tier 源元素「关注后续流量」) → True, reason 文本与 A4 一字不差
    #   (同一行每晚写出同一份 JSON, 不制造 audit 噪音);
    #   只有认不出的 (准备投流 / 不投流 / 整串「关注后续流量 爆贴」…) → 不写 paid_promoted (= 不知道),
    #   记 paid_marker_unrecognized。⚠️ 这一键同时保证 data_quality_flags 这一晚【一定带上】—— 它在
    #   UPSERT_PROTECTED_COLS 里, 不带就保留库里旧 JSON, 以前子串判据写的 True 会永远留着。
    _paid_hits: list[str] = []
    _paid_odd: list[str] = []
    for _col in PAID_COLS:
        for _v in paid_cell_elements(_cm_cell(_col)):
            _cls = classify_paid_element(_col, _v)
            if _cls in PAID_HIT_CLASSES:
                _paid_hits.append(f"「{_col}」取值「{_v}」")
            elif _cls == "marker_like_unrecognized":
                _paid_odd.append(f"「{_col}」取值「{_v}」")
    if tier_src_seen:
        # 拿 intermediates 里的原值拆 (多选是 list), 不拿 str() 之后的 tier_src_str 去搜子串。
        _tier_hit = False
        for _v in paid_cell_elements(intermediates.get(tier_intermediate_key)):
            _cls = classify_paid_element(PAID_TIER_KEY, _v)
            if _cls in PAID_HIT_CLASSES:
                _tier_hit = True
            elif _cls == "marker_like_unrecognized":
                _paid_odd.append(f"tier 源取值「{_v}」")
        if _tier_hit:
            _paid_hits.append("tier 源含「关注后续流量」(运营 2026-09-22: 投流会给的标记)")
    if _paid_hits or _paid_odd:
        flags = dict(note.get("data_quality_flags") or {})
        if _paid_hits:
            flags["paid_promoted"] = True
            flags["paid_promoted_reason"] = "; ".join(_paid_hits)
        if _paid_odd:
            flags["paid_marker_unrecognized"] = _paid_odd
        note["data_quality_flags"] = flags
    elif _CM_MULTISELECT_COL in fields_to_raw_extra:
        # 这张表有「维护情况」这一列, 而运营 2026-09-22 明确"留空 = 没有做维护" →
        # 可以判 false。没有这一列的表走 else: 不写键 = 不知道。
        flags = dict(note.get("data_quality_flags") or {})
        flags["paid_promoted"] = False
        flags.pop("paid_promoted_reason", None)
        note["data_quality_flags"] = flags

    # 「随贴评论素人」= 发这条随贴评论的素人编号 (列体检 2026-11-25 §3a #1), 存成编号列表, 不进 comments。
    # 格子空 → 不写这个键 (raw_extra 整列重写, 旧值不会残留)。
    if "_commenter_codes" in intermediates:
        consumed_intermediates.add("_commenter_codes")
        codes = commenter_codes(intermediates["_commenter_codes"])
        if codes:
            note.setdefault("raw_extra", {})["_commenter_codes"] = codes

    # Any intermediate that wasn't consumed above (e.g. _account_name,
    # _account_followers, _comment_text) goes to
    # raw_extra so it doesn't get silently dropped.  Future code can
    # process them out of intermediates and write to dedicated tables
    # (e.g. accounts / account_snapshots / comments).
    leftover = {k: v for k, v in intermediates.items() if k not in consumed_intermediates}
    if leftover:
        note.setdefault("raw_extra", {}).update(leftover)

    # ── metric_snapshot from impressions/reads/interactions ──
    # Two-tier split: NOTES_AND_METRIC cols are valid on truth_vault.notes AND
    # also fan out to metric_snapshots. METRIC_ONLY cols (likes/saves/shares/
    # comments_count/search_rank/keyword_rank) don't exist on truth_vault.notes
    # — if they ever sneak into the note payload (because a mapping yaml
    # eventually targets them directly), the notes UPSERT would fail with
    # "column does not exist". Strip them out of `note` before returning so
    # the structural boundary is enforced at the transformer, not by hope.
    metric: dict[str, Any] = {}
    # comments_count 2026-09-17 起是 notes 的 typed 列(notes_v1_12, D-062): 它是判爆的唯一
    # 依据, 不能只活在 metric_snapshots 里。仍同时扇出到 metric_snapshots(和 interactions 一样)。
    notes_and_metric_cols = ("impressions", "reads", "interactions", "comments_count",
                             "hit_blue_keywords")
    metric_only_cols = ("likes", "saves", "shares", "search_rank", "keyword_rank")
    all_metric_cols = notes_and_metric_cols + metric_only_cols
    if any(c in note for c in all_metric_cols):
        # Compute hours_since_publish + best-fit window_label from publish_time
        # if it's available. Doing this here means even runs that only stamp
        # 'ad_hoc' get a usable bucket label for time-series aggregation later
        # (e.g. group by COALESCE(window_label,'ad_hoc') for a histogram-style
        # view of "interactions at +24h vs +7d"). Note: this is best-effort —
        # the canonical time-series flow requires multiple sync passes per
        # note at the actual windows, which the operator doesn't yet do.
        # 详见 CURRENT_STATE.md 延后清单 § metric_snapshots 时序回收.
        publish_time = note.get("publish_time")
        hours_since_publish, window_label = _derive_metric_window(publish_time)
        metric = {
            "note_id": note["note_id"],
            # 同步的钟, 不是观测时刻 (见模块头「幂等性」那一段; 观测时刻看 v_note_observations)
            "collected_at": _iso_now(),
            "window_label": window_label,    # heuristic from hours_since_publish or 'ad_hoc'
            "source": "feishu_import",
            **{c: note[c] for c in all_metric_cols if c in note},
        }
        if hours_since_publish is not None:
            metric["hours_since_publish"] = hours_since_publish
    for c in metric_only_cols:
        note.pop(c, None)

    return note, metric, undeclared


# Mapping of (lower, upper) hours-since-publish bounds → canonical
# window_label per schemas/notes_v1_2.sql CHECK constraint. Bounds are
# inclusive at the lower edge, exclusive at the upper. Any value outside
# all bounds falls back to 'ad_hoc'.
_WINDOW_BOUNDS = (
    (0,    3,   "2h"),       # 0-3h → 2h window
    (3,    36,  "24h"),      # 3-36h → 24h window
    (36,   120, "72h"),      # 36-120h → 72h window
    (120,  240, "7d"),       # 120-240h ≈ 5-10d → 7d window
    (240,  504, "14d"),      # 240-504h ≈ 10-21d → 14d window
    (504,  1080,"30d"),      # 504-1080h ≈ 21-45d → 30d window
    (1080, 365*24, "final"), # 45d-1y → final
)


def _derive_metric_window(publish_time_iso: str | None) -> tuple[int | None, str]:
    """Return (hours_since_publish, window_label) for a metric snapshot.

    publish_time is a naive UTC ISO string (per project convention). When
    it's missing or unparseable, returns (None, 'ad_hoc') — the historical
    backward-compatible behavior. Bucketing is purely heuristic; see
    _WINDOW_BOUNDS for the cutoffs.
    """
    if not publish_time_iso:
        return None, "ad_hoc"
    try:
        from datetime import datetime as _dt, timezone as _tz
        pt = _dt.fromisoformat(str(publish_time_iso).replace("Z", "+00:00"))
        if pt.tzinfo is not None:
            # COR-017: 转换成 UTC 再剥时区, 而不是 .replace(tzinfo=None) 直接丢弃时区。
            # 原来把 "+08:00" 的墙钟当成 UTC 来减, 同一时刻会被算成偏了 8 小时,
            # 导致 window_label 落错桶(指标快照的时间窗跟着错)。
            pt = pt.astimezone(_tz.utc).replace(tzinfo=None)
        delta = _dt.utcnow() - pt
    except (ValueError, TypeError):
        return None, "ad_hoc"
    hrs = int(delta.total_seconds() // 3600)
    if hrs < 0:
        # Future publish_time — operator typo or pre-scheduled note. Don't
        # claim a window, just record the (impossible) hour count so it's
        # visible in queries.
        return hrs, "ad_hoc"
    for lo, hi, label in _WINDOW_BOUNDS:
        if lo <= hrs < hi:
            return hrs, label
    return hrs, "ad_hoc"


_NUMERIC_COLS = {
    "impressions", "reads", "interactions",
    "likes", "saves", "shares", "comments_count",
    "search_rank", "keyword_rank",
}

# Columns whose schema type is TEXT[] — must be parsed as arrays even if
# Feishu returned a comma-separated string (some Bitable columns are plain
# text, not multi-select).  parse_array() handles both shapes uniformly.
# This set should mirror every TEXT[] column in truth_vault.notes so we
# don't ship a string into a TEXT[] column even if a project's mapping
# yaml maps directly there (audit round 5 issue #2).
_ARRAY_COLS = {
    "hit_blue_keywords", "target_blue_keywords",
    "hashtags", "tags",
    "target_audience",
    "human_truth_archetype",
    "trend_dependencies",
}


def _coerce_value(target_col: str, value: Any) -> Any:
    """Cast Feishu cell values to types friendly to Postgres.

    Feishu returns:
      - Text/Number cells: str/int/float/None
      - Multi-select / link cells: list of dicts with 'text' key
      - Date cells: int (milliseconds since epoch)
    We collapse the obvious cases.  Extend per project as needed.

    For numeric columns we apply parse_numeric (handles Chinese commas,
    full-width digits, '/' / '-' / '无' sentinel tokens).  For array
    columns we apply parse_array (handles both list[dict{text}] and
    delimiter-separated text strings).  For publish_time we apply
    parse_feishu_date (accepts ms epoch or ISO string).
    """
    if value is None:
        return None

    # Numeric columns — parse robustly, may return None for sentinel values
    if target_col in _NUMERIC_COLS:
        n = parse_numeric(value)
        if n is None:
            return None
        # If the column is INT-shaped, cast.  Postgres will round/error
        # on non-integer values anyway; cast here for clarity.
        return int(n) if n == int(n) else n

    # Array columns — must be list[str] for TEXT[] target.
    # Handle both list[dict{text:...}] AND "a, b, c" / "a\nb\nc" strings
    # (some Bitable columns are plain text, not multi-select).
    if target_col in _ARRAY_COLS:
        return parse_array(value)

    # Date column — handle 飞书 ms epoch
    if target_col == "publish_time":
        return parse_feishu_date(value)

    # Multi-select / link / attachment cells: list of dicts with 'text'
    # (for non-array target columns we collapse to a comma-separated string)
    if isinstance(value, list):
        if all(isinstance(x, dict) and "text" in x for x in value):
            return ", ".join(x["text"] for x in value)
        return value

    # URL 列(飞书 type=15)返回 {"link": ..., "text": ...} —— text 是【显示文字】,
    # link 才是真地址。目前全库这两者恰好一致(运营直接粘 URL, 显示文字就是 URL 本身,
    # 实测 SPX 453 / ANSHEN 188 / OKMAN 346 条 publish_url 全是真链接), 所以取 text
    # 一直没出事。但只要有人给链接起个名字(「看笔记」), 存进去的就是那个名字 ——
    # 一个用不了的 label, 而且没有任何症状。对 publish_url 这种【本身就是地址】的列,
    # 认 link 才对; 没有 link 的(纯文本列)再回退 text。(codex PR#127 review P1)
    # 顺带去掉首尾空白: 实测全库 5661 条 publish_url 里 **738 条前后带空白**
    # (WTG 159 / NRT_3 21 / ANSHEN 8 …), 形如 " http://xhslink.com/o/xxx "。
    # 带空格的 URL 对下游是坏的(点不开、比对不上), 而这一列本身就是地址, 没有哪种
    # 情形下首尾空白是有意义的。
    if target_col == "publish_url":
        if isinstance(value, dict) and value.get("link"):
            value = value["link"]
        elif isinstance(value, dict) and "text" in value:
            value = value["text"]
        return value.strip() if isinstance(value, str) else value

    # Single-select / user cell: dict with 'text'
    if isinstance(value, dict) and "text" in value:
        return value["text"]

    return value


# ═════════════════════════════════════════════════════════════════════════
# Upsert into truth_vault
# ═════════════════════════════════════════════════════════════════════════

def upsert_note(client: Client, note: dict[str, Any], dry_run: bool = False) -> None:
    if dry_run:
        logger.info("[dry-run] would upsert note_id=%s", note["note_id"])
        return
    (
        client.schema("truth_vault")
        .table("notes")
        .upsert(note, on_conflict="note_id")
        .execute()
    )


def upsert_metric(client: Client, metric: dict[str, Any], dry_run: bool = False) -> None:
    if not metric:
        return
    if dry_run:
        logger.info(
            "[dry-run] would upsert metric_snapshot note_id=%s window=%s",
            metric["note_id"], metric["window_label"],
        )
        return
    # UNIQUE(note_id, window_label, source) lets us upsert on the composite key
    (
        client.schema("truth_vault")
        .table("metric_snapshots")
        .upsert(metric, on_conflict="note_id,window_label,source")
        .execute()
    )


_BATCH_CHUNK = 500


# ── 批量 upsert 里「没带 = 保留库值」的列 (D-122, 2026-10-20 事故) ─────────────────────────
#
# postgrest-py(2.30.0)批量 upsert 时把 columns= 设成【这一批所有行的键的并集】, 某行没带的键按
# default_to_null 补 NULL; 再配上 Prefer: resolution=merge-duplicates, 落到库里就是
# ON CONFLICT DO UPDATE SET col = EXCLUDED.col = NULL。也就是说: 一批 500 行里只要有一行带了
# content_format, 同批没带的行库里的 content_format 就被写成 NULL。逐行写(upsert_note, 单个 dict,
# 不带 columns=)没有这个问题 —— 没带的键根本不进 SET。本文件好几处是按「没带 = 保留库值」写的,
# 批量路径把它悄悄改成了「没带 = 冲成 NULL」。
# 修法: upsert_notes_batch 先按「带了下面哪几列」分组, 再分块。同一个请求里, 名单里的每一列要么
# 每行都带、要么每行都不带。换成 missing=default 也不够: 补的是列默认值, 这几列没有默认值, 照样是 NULL,
# 而且冲突更新时照样 SET —— 不是「留库值」。
#
# 名单(每一列都要有证据; 加列先在这里写理由):
#   · content_format / target_audience / user_pain_point / product_focus —— transform_row 只在方向
#     能「直接抬」(单方向配置)时写; 抬不了的行(有子方向 / 方向没映上 / 没填方向)这四列归 essence:
#     annotate_essence_pass.write_essence_back 每篇都写 content_format, 判出子方向时另写三列。
#     10-20 生产: 744 篇 emotional_lever 有值、content_format 被夜跑冲成 NULL(WTG 195 / NUC 179 /
#     RIO 90 / NRT_phase2 86 / HATHERINE 83 / LNKT 74 / SPX 29 / TUGE 6 / BJS 2), NUC 179 篇连
#     target_audience / user_pain_point 一起没了。
#   · tier / tier_source —— apply_tier_flip_block 故意 pop 掉(整批翻转被挡 → 留库里的 tier);
#     apply_cleared_status 在「状态源列整轮一行都没返回」(改名 / 删列, 交给核心列消失闸)时故意不写。
#     这两种时候同一轮总有别的行带着 tier(没被挡的篇、数值推断、excluded_directions), 混批就把
#     没带的刷成 NULL —— 正好是这两道闸想挡的事。
#   · data_quality_flags —— 只有本脚本写(10-20 生产里 12 种键全是 transform_row / main 产的), 但它是
#     tier 的限定词: synthetic、comment_maintained_routes 决定一篇爆款进不进飞轮。「这一轮一个旗子都
#     判不出来」恰好就是状态列整轮消失那条路 —— tier 按上一条留着, 旗子却被冲成 NULL, 一条运营判过的
#     伪爆贴就以真爆款的身份留在库里。synthetic 段的注释(「upsert 漏列保留 DB 旧值」)就是按这条
#     口径写的; 两路都判不出时不清 synthetic 见 OPEN-ITEMS I-05。
#   · source_autowriter_item_id / source_autowriter_version_id —— 飞书带 lineage 列的行才写; 写作台的
#     deskcore_tv_backfill_lineage(aw:migrations/009_tv_links.sql)只往 NULL 里填。10-20 生产 472 篇
#     有值、0 篇来自飞书 —— 哪天哪张表开始带这一列, 混批就会把写作台回填的对照冲掉。
#   · last_seen_at / last_seen_run_id —— 只有完整同步才盖戳, 部分同步一个都不盖、保留上次的(COR-011)。
#     现在整轮要么全带要么全不带, 放进来不会多拆请求, 防的是以后有人改成逐行盖。
#
# 【不在名单里的列照旧「镜像飞书」, 不按完整键集分组】: 飞书不返回空格子, 指标 / 蓝词 / 置顶评论 /
# 发布时间 / 观众分析这些格子被运营清空时, 这一轮有别的行带着这一列 → 这一行写成 NULL, 跟飞书一致。
# 这是有意保留的。分组会把它悄悄削弱(格子被清空的行恰好分进一个没人带这一列的组 → columns= 里没有
# 它 → 库里的旧值留着; 稀疏列 置顶评论 / 蓝词 尤其如此), 所以 upsert_notes_batch 在分组【之前】
# 先算「这一轮所有行带过的、名单外的列」, 发出去的每一行没带的都显式补 None(_mirror_fill), 跟分不分组、
# 落在哪一块都无关。范围是整轮(一次 upsert_notes_batch = 一个项目一轮), 比改动前的「同一个 500 行块」
# 宽: 以前格子清空的行要和带这一列的行落在同一块才清, 现在只要这一轮有人带就清。
# 代价照旧(改动前就是这样): 一整轮没有任何一行带这一列时它不进 columns=, 库里的旧值留着。
# 逐行兜底(upsert_note)用的是没补 None 的原行, 和改动前一样: 一行坏键不会因为补齐而拖垮整组逐行写。
# 判据: 名单里的列只能由「本脚本故意不写」或「别的写入方」决定库值, 所以飞书格子直接映进来的列
# 不许进名单(check_batch_upsert_columns.py 查所有 mapping 的 field_mapping, 映了就红)。
UPSERT_PROTECTED_COLS: tuple[str, ...] = (
    "content_format", "target_audience", "user_pain_point", "product_focus",
    "tier", "tier_source",
    "data_quality_flags",
    "source_autowriter_item_id", "source_autowriter_version_id",
    "last_seen_at", "last_seen_run_id",
)


def _group_by_protected_cols(notes: list[dict[str, Any]],
                             hold: dict[str, frozenset[str]] | None = None) -> list[list[dict[str, Any]]]:
    """按「带了 UPSERT_PROTECTED_COLS 里的哪几列」+「这一篇留着哪几列不写」(hold) 分组。组内保持原顺序, 组按第一次
    出现的先后排。

    带了、值是 None 也算带(apply_cleared_status 就是故意写 NULL 清档)。"""
    hold = hold or {}
    groups: dict[tuple[frozenset[str], frozenset[str]], list[dict[str, Any]]] = {}
    for n in notes:
        key = (frozenset(c for c in UPSERT_PROTECTED_COLS if c in n), hold.get(n["note_id"], frozenset()))
        groups.setdefault(key, []).append(n)
    return list(groups.values())


def _mirror_cols(notes: list[dict[str, Any]]) -> frozenset[str]:
    """这一轮所有行带过的、不在 UPSERT_PROTECTED_COLS 里的列 —— 没带的行要显式写 NULL(镜像飞书)。"""
    return frozenset().union(*notes) - frozenset(UPSERT_PROTECTED_COLS)


def _mirror_fill(note: dict[str, Any], mirror: frozenset[str]) -> dict[str, Any]:
    """发出去的那一份: 名单外、这一轮有人带、这一行没带的列补 None。不改调用方的 dict(main 之后还要用)。"""
    missing = mirror - note.keys()
    return {**note, **dict.fromkeys(missing)} if missing else note


def ensure_accounts_batch(
    client: Client, account_platforms: dict[str, str], *,
    dry_run: bool = False, chunk_size: int = _BATCH_CHUNK,
) -> list[dict[str, Any]]:
    """Batch version of ensure_account_exists: upsert unique accounts in chunks
    instead of one call per note. ignore_duplicates preserves first_seen_at.
    Falls back to per-row (ensure_account_exists) if a chunk fails.

    Returns the accounts that ultimately failed to write.

    ⚠️ 与 metrics 那条(COR-008)同一形状: 原来返回 None、逐行失败只写日志。
    严重度低一些 —— account 没建起来, 它下面的 note 会撞 FK 而失败, 那个是
    计数的。但"低一些"不等于该看不见: 会出现"note 全挂但没人说得清为什么"的
    排查现场, 而根因就在这几行日志里。"""
    if dry_run or not account_platforms:
        return []
    failed: list[dict[str, Any]] = []
    rows = [
        {"account_id": aid, "platform": plat, "owner_type": "素人",
         "first_seen_at": _iso_now()}
        for aid, plat in account_platforms.items()
    ]
    for i in range(0, len(rows), chunk_size):
        chunk = rows[i:i + chunk_size]
        try:
            (
                client.schema("truth_vault").table("accounts")
                .upsert(chunk, on_conflict="account_id", ignore_duplicates=True)
                .execute()
            )
        except Exception as exc:
            # 公开日志: 报错只打类名 + code (Failing row 里是 account_id = 素人编号, 有的表是账号昵称), 不打 account_id
            logger.warning("accounts batch [%d:%d] failed (%s); per-row fallback",
                           i, i + len(chunk), exc_for_log(exc))
            for row in chunk:
                try:
                    ensure_account_exists(client, row["account_id"], platform=row["platform"])
                except Exception as exc1:
                    if public_log():
                        logger.error("per-row account upsert failed: %s", brief_exc(exc1))
                    else:
                        logger.exception("per-row account upsert failed: %s", row.get("account_id"))
                    failed.append(row)
    if failed:
        if public_log():    # 名单哪儿都没存, 要看是哪几个就本地跑
            logger.error("accounts 有 %d 个最终没建起来, 它们下面的 note 会全部撞 FK (名单公开日志不打, 本地跑看)",
                         len(failed))
        else:
            logger.error("accounts 有 %d 个最终没建起来, 它们下面的 note 会全部撞 FK: %s",
                         len(failed), [r.get("account_id") for r in failed[:10]])
    return failed


def _insert_new_held_notes(client: Client, rows: list[dict[str, Any]], mirror: frozenset[str],
                           chunk_size: int) -> set[str]:
    """upsert_notes_batch 里留列 (hold) 的篇的前一步: 整行 (留着的列也带上) INSERT ... ON CONFLICT DO NOTHING
    (ignore_duplicates)。库里没有的新篇照常整行落库, 库里已有的一行不动。分组、补 None 和正常那一路一样 (D-122),
    插进去的新篇和不留列时插的一字不差。回真插进去的 note_id: ignore_duplicates 下 PostgREST 只回插入的行
    (同 quarantine_record)。批被拒 → 逐行再插一遍 (发原行, 同 upsert_note 的兜底)。还是失败 / 没回 data → 不算插进去,
    这几篇照样走后面去掉留列的那一份: 库里已有的照常写, 新篇 raw_extra 这一晚先空着 (warning; essence 读得了 NULL)。"""
    inserted: set[str] = set()

    def _ids(res: Any, sent_ids: set[str]) -> set[str]:
        data = getattr(res, "data", None)
        return {r["note_id"] for r in data if isinstance(r, dict) and r.get("note_id") in sent_ids} \
            if isinstance(data, list) else set()

    for group in _group_by_protected_cols(rows):
        for k in range(0, len(group), chunk_size):
            chunk = group[k:k + chunk_size]
            ids = {n["note_id"] for n in chunk}
            try:
                inserted |= _ids(client.schema("truth_vault").table("notes")
                                 .upsert([_mirror_fill(n, mirror) for n in chunk], on_conflict="note_id",
                                         ignore_duplicates=True).execute(), ids)
            except Exception as exc:
                logger.warning("留列的篇先插新篇: 批 (%d 篇) 失败 (%s), 逐行再插", len(chunk), exc_for_log(exc))
                for n in chunk:
                    try:
                        inserted |= _ids(client.schema("truth_vault").table("notes")
                                         .upsert(n, on_conflict="note_id", ignore_duplicates=True).execute(), ids)
                    except Exception as exc1:
                        if public_log():    # Failing row 是整篇 (正文、账号、链接), 公开日志只打类名 + code
                            logger.warning("留列的篇先插新篇: 一篇没插成 (%s); 是新篇的话 raw_extra 这一晚先空着",
                                           brief_exc(exc1))
                        else:
                            logger.warning("留列的篇先插新篇: %s 没插成 (%s); 是新篇的话 raw_extra 这一晚先空着",
                                           n["note_id"], exc1)
    return inserted


def upsert_notes_batch(
    client: Client, notes: list[dict[str, Any]], *,
    dry_run: bool = False, chunk_size: int = _BATCH_CHUNK,
    hold: dict[str, frozenset[str]] | None = None,
    inserted: set[str] | None = None,
) -> set[str]:
    """Batch-upsert notes (one call per chunk); returns the SET of note_ids
    successfully written. On a chunk failure, falls back to per-row
    (upsert_note) so one bad row can't drop the whole chunk.

    Returning the written ids (not just a count) lets the caller skip metric
    rows whose note failed to land. Otherwise an orphan metric hits the
    metric_snapshots.note_id FK, fails the whole metrics chunk, degrades it to
    a per-row retry, and every orphan re-fails — pure log noise + slowdown.

    ⚠️ 先按 UPSERT_PROTECTED_COLS 分组再分块(D-122): 同一个请求里, 名单里的列要么每行都带、要么
    每行都不带。不分组的话 postgrest-py 把没带的键补成 NULL 写进库, 冲掉 essence 写的 content_format、
    翻转闸故意留下的 tier。名单外的列分组前按整轮补 None(_mirror_fill), 飞书里清空的格子照旧写成
    NULL、不因分组漏掉。日志里的 [i:j] 是分组后顺序里的位置。

    hold = {note_id: 列}: 这几篇的这几列这一轮不写、留库里的值(I-17: content_format 恢复的读失败时留 raw_extra,
    见 restore_content_format)。和名单里的列同一个做法: 发出去的那一份去掉这几列、不补 None, 按「留了哪几列」分组 ——
    同一个请求里没有一行带着它们, columns= 里就没有, 库里的值不动。逐行兜底发的也是去掉之后的那一份。
    留列只该管库里已有的篇: 新篇没有「库里的值」, 去掉 raw_extra 插进去就是 NULL (生产从没有过, essence 的
    prompt 读它)。所以留列的篇先整行走一遍 INSERT ... ON CONFLICT DO NOTHING (_insert_new_held_notes): 新篇整行落库、
    后面不再发; 库里已有的一行不动, 照常发去掉留列的那一份。
    inserted (给了的话): 补上这一步真插进去的新篇 note_id (发布时间的闸读不到库里的值时, 靠它认出哪几篇是新篇、指标快照照写)。"""
    if dry_run:
        if public_log():    # 公开日志不逐篇打 note_id, 一行总数
            logger.info("[dry-run] would upsert %d notes", len(notes))
        else:
            for n in notes:
                logger.info("[dry-run] would upsert note_id=%s", n["note_id"])
        return {n["note_id"] for n in notes}
    hold = {nid: frozenset(cols) for nid, cols in (hold or {}).items() if cols}
    written: set[str] = set()
    mirror = _mirror_cols(notes)
    if hold:
        written = _insert_new_held_notes(client, [n for n in notes if n["note_id"] in hold], mirror, chunk_size)
        if inserted is not None:
            inserted.update(written)
    sent = [{k: v for k, v in n.items() if k not in hold[n["note_id"]]} if n["note_id"] in hold else n
            for n in notes if n["note_id"] not in written]
    i = 0
    for group in _group_by_protected_cols(sent, hold):
        for k in range(0, len(group), chunk_size):
            chunk = group[k:k + chunk_size]
            try:
                (
                    client.schema("truth_vault").table("notes")
                    .upsert([_mirror_fill(n, mirror - hold.get(n["note_id"], frozenset())) for n in chunk],
                            on_conflict="note_id").execute()
                )
                written.update(n["note_id"] for n in chunk)
            except Exception as exc:
                # PostgREST 23514 / 23502 的 details 是「Failing row contains (…)」= 整篇; 公开日志只打类名 + code
                logger.warning("notes batch [%d:%d] failed (%s); per-row fallback",
                               i, i + len(chunk), exc_for_log(exc))
                for n in chunk:
                    try:
                        upsert_note(client, n)
                        written.add(n["note_id"])
                    except Exception as exc1:
                        if public_log():    # 没写成的篇数照旧进 errors (main 里 pending - written)
                            logger.error("per-row note upsert failed: %s", brief_exc(exc1))
                        else:
                            logger.exception("per-row note upsert failed note_id=%s", n.get("note_id"))
            i += len(chunk)
    return written


def upsert_metrics_batch(
    client: Client, metrics: list[dict[str, Any]], *,
    written_note_ids: set[str] | None = None,
    dry_run: bool = False, chunk_size: int = _BATCH_CHUNK,
) -> tuple[int, list[dict[str, Any]]]:
    """Batch-upsert metric_snapshots; per-row fallback (upsert_metric) on a
    chunk failure.

    Returns ``(written_count, failed_metrics)``.

    ⚠️ **必须把失败集合还给调用方**(跨库审计 2026-08-24 COR-008)。原来这个
    函数返回 None, 逐行失败只 ``logger.exception``, 而 main 的 exit code 是
    ``0 if stats["errors"] == 0``, 且 ``stats["errors"]`` 只累加 **note** 的
    失败数 —— 也就是说**指标可以一条都没写进去, 任务照样 exit 0**, Done 那行
    还写着 errors: 0。daily-sync 的聚合失败闸看到的是绿的, 没有人会发现。

    而指标丢了是**不可恢复**的: 快照的时间窗过去就过去了, 下一次同步补不回
    24h 那一格。note 丢了至少还会在下次重跑时补上。

    If `written_note_ids` is given, drop any metric whose note_id isn't in it —
    that note failed to upsert, so its metric would violate the
    metric_snapshots.note_id FK and sink the whole chunk into a per-row retry.
    这些被主动跳过的**不算**进 failed: 它们的 note 已经计过一次错了, 再算一次
    就成了双重计数。

    同批混着带 / 不带某个指标的行, 没带的会被写成 NULL(postgrest-py 的 columns= 并集, 见
    UPSERT_PROTECTED_COLS 的说明)。这里【不】分组, 是核过的(D-122): metric_snapshots 只有本脚本写,
    同一 (note_id, window_label, source='feishu_import') 的指标格子被清空就该跟着清; 带默认值的
    source / window_label 每行都带, snapshot_id 从不带。"""
    if written_note_ids is not None:
        orphaned = [m for m in metrics if m["note_id"] not in written_note_ids]
        if orphaned:
            if public_log():
                logger.warning("skipping %d metric(s) whose note failed to upsert (FK safety)", len(orphaned))
            else:
                logger.warning(
                    "skipping %d metric(s) whose note failed to upsert (FK safety): %s",
                    len(orphaned), [m["note_id"] for m in orphaned[:10]],
                )
        metrics = [m for m in metrics if m["note_id"] in written_note_ids]
    if dry_run:
        if public_log():    # 公开日志不逐条打 note_id, 一行总数
            logger.info("[dry-run] would upsert %d metric_snapshots", len(metrics))
        else:
            for m in metrics:
                logger.info("[dry-run] would upsert metric_snapshot note_id=%s window=%s",
                            m["note_id"], m["window_label"])
        return len(metrics), []
    written = 0
    failed: list[dict[str, Any]] = []
    for i in range(0, len(metrics), chunk_size):
        chunk = metrics[i:i + chunk_size]
        try:
            (
                client.schema("truth_vault").table("metric_snapshots")
                .upsert(chunk, on_conflict="note_id,window_label,source").execute()
            )
            written += len(chunk)
        except Exception as exc:
            logger.warning("metrics batch [%d:%d] failed (%s); per-row fallback",
                           i, i + len(chunk), exc_for_log(exc))
            for m in chunk:
                try:
                    upsert_metric(client, m)
                    written += 1
                except Exception as exc1:
                    if public_log():
                        logger.error("per-row metric upsert failed: %s", brief_exc(exc1))
                    else:
                        logger.exception("per-row metric upsert failed note_id=%s", m.get("note_id"))
                    failed.append(m)
    if failed:
        # 单独喊一声。上面那些 logger.exception 混在一大片日志里, 而这一行是
        # "这次同步丢了多少指标"的**汇总**, 也是下面 stats/exit code 的依据。
        if public_log():    # 名单哪儿都没存, 要看是哪几条就本地跑
            logger.error("metric_snapshots 有 %d 条最终没写进去(已逐条重试过; 名单公开日志不打, 本地跑看)", len(failed))
        else:
            logger.error(
                "metric_snapshots 有 %d 条最终没写进去(已逐条重试过): %s",
                len(failed),
                [f"{m.get('note_id')}@{m.get('window_label')}" for m in failed[:10]],
            )
    return written, failed


# ═════════════════════════════════════════════════════════════════════════
# Main
# ═════════════════════════════════════════════════════════════════════════

def prepare_content_layer(sb, pending_notes: list[dict[str, Any]]) -> bool:
    """写库之前定 content_layer 这一列写不写 (D-140)。库里有这一列 → 原样留着 (transform_row 每行都带, 值可以是 None),
    打一行各层篇数; 没有 (v1_24 还没跑) / 探不到 → 每行拿掉这个键, 这一轮不写内容层, 别的照旧 (一行 warning)。
    有这一列时每晚整表重写一遍 —— owner 跑完 v1_24 的下一晚 daily 项目就自己填满了; 夜跑不同步的 on_demand 项目
    由 backfill_content_layer.py 只往空里填。回: 这一轮写不写。"""
    try:
        ok = bool(pending_notes) and notes_content_layer_supported(sb)
    except Exception as exc:  # noqa: BLE001 —— 探不到就当没有这一列: 内容层这一轮不写, 入库照旧
        if public_log():    # 公开日志不打 traceback 和报错正文
            logger.warning("探 notes.content_layer 失败 (%s), 这一轮不写内容层 (D-140)", brief_exc(exc))
        else:
            logger.warning("探 notes.content_layer 失败, 这一轮不写内容层 (D-140)", exc_info=True)
        ok = False
    if ok:
        layers = Counter(n.get("content_layer") or "空" for n in pending_notes)
        logger.info("内容层 (D-140): %s", " · ".join(f"{k} {layers[k]}" for k in ("P", "T", "Q", "J", "空") if layers[k]))
        return True
    for n in pending_notes:
        n.pop("content_layer", None)
    return False


LEDGER_MIGRATION = "schemas/notes_v1_25_sync_runs.sql"
# begin_sync_run 的三种结果。只有 READY 才会去提交整轮账本; MISSING = 迁移还没跑, 整条同步照 v1.25 之前的老路走。
LEDGER_READY, LEDGER_MISSING, LEDGER_ERROR = "ready", "missing", "error"


def begin_sync_run(sb, project_id: str, run_id: str) -> str:
    """抓飞书【之前】先在整轮账本 (v1.25) 里占一个顺序号, 晚到的老一轮就盖不掉新一轮。

    回 LEDGER_READY / LEDGER_MISSING / LEDGER_ERROR, 从不抛、从不拦同步 (owner 11-02: 代码要先能在没迁移的库上跑):
      · 库里没有这个函数 / 这张表 (PGRST202 / PGRST205 / 42883 / 42P01) → MISSING: 喊一次, 本轮照老办法盖戳、对账,
        Done 行 scan_completed=0;
      · 别的错 (连不上 / 超时 / 权限) → ERROR: 照实报错, 不说成「去跑迁移」; 笔记和指标照常入库, 本轮不提交账本、
        不对账, 由调用方计一个 error。
    """
    try:
        sb.schema("truth_vault").rpc("begin_note_sync", {
            "p_project_id": project_id, "p_run_id": run_id,
        }).execute()
    except Exception as exc:  # noqa: BLE001 —— 分两类, 见 docstring
        if is_missing_db_object(exc):
            warn_missing_migration_once(
                "notes_v1_25",
                f"整轮扫描账本还没建 (owner 在 SQL editor 跑 {LEDGER_MIGRATION} 之前都是这样): 本轮照老办法"
                "按 last_seen 戳对账, scan_completed=0; 笔记和指标照常入库。",
                log=logger)
            return LEDGER_MISSING
        logger.error("整轮扫描账本这一轮没登记上 (不是缺迁移, 是这次调用出错): %s —— 笔记和指标照常入库, "
                     "本轮不提交账本、不对账, scan_completed=0。", exc_for_log(exc))
        return LEDGER_ERROR
    return LEDGER_READY


def complete_sync_run(sb, run_id: str, note_ids: set[str],
                      seen_failed_note_ids: set[str] | None = None) -> None:
    """Atomically commit a full successful membership, including an empty set."""
    sb.schema("truth_vault").rpc("complete_note_sync", {
        "p_run_id": run_id, "p_note_ids": sorted(note_ids),
        "p_seen_failed_note_ids": sorted(seen_failed_note_ids or ()),
    }).execute()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("project_id", help="e.g. NUC_phase1")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print actions without writing to Supabase")
    parser.add_argument("--limit", type=int, default=0,
                        help="Stop after N records (debug)")
    parser.add_argument("--allow-mass-tier-flip", action="store_true",
                        default=os.environ.get("ALLOW_MASS_TIER_FLIP", "") in ("1", "true", "True"),
                        help="放行整批 tier 翻转闸(D-091)。默认一晚超过 max(%d, %d%% 存量) 篇在 爆/大爆/参考 与"
                             "非正例之间翻转就只写内容不写 tier 并红; 运营确认是真的批量改标时用本开关"
                             "(workflow_dispatch 的 allow_mass_tier_flip)。" % (
                                 MASS_TIER_FLIP_MIN, int(MASS_TIER_FLIP_RATIO * 100)))
    args = parser.parse_args()

    mapping = load_mapping(args.project_id)
    # D-056 续: 结构性产不出的要害字段的声明, 在动任何数据之前先把形状核了(错了就在这里红)。
    capabilities_absent = _capabilities_absent(mapping)
    sync_config = mapping.get("sync_config") or {}

    # 夜间 cron 跳过未启用项目(sync_interval=on_demand): 防新接的表(填了坐标但还没 preflight
    # 验证)被 02:00 cron 自动灌(codex PR#67 review)。daily-sync.yml 在 schedule 触发时置
    # TV_SCHEDULED_RUN=true; 显式 Run workflow / 本地手跑不置 → 照常跑。验证 OK 后把
    # sync_interval 改 daily 即进夜间 cron。
    scheduled = os.environ.get("TV_SCHEDULED_RUN") == "true"
    if _skip_on_demand_on_cron(sync_config.get("sync_interval"), scheduled):
        logger.info(
            "project %s: sync_interval=on_demand → 夜间 cron 跳过(未启用)。显式 Run workflow"
            "(填 project)可手动跑; preflight 验证 OK 后把 sync_interval 改成 daily 入夜间 cron。",
            args.project_id,
        )
        return 0

    # source_type discriminator: this script only handles feishu_api.
    # manual_xlsx ingest is not in scope — would require a different
    # ingest path (read .xlsx → coerce → upsert).  Fail fast and loud
    # so the operator doesn't run this script against a manual project.
    source_type = sync_config.get("source_type", "feishu_api")
    if source_type != "feishu_api":
        logger.error(
            "Mapping yaml has sync_config.source_type=%r. This script only "
            "handles 'feishu_api'.  For 'manual_xlsx' projects you need a "
            "separate ingest path (not included in this package).",
            source_type,
        )
        return 2

    # ── 解析要同步的飞书表(支持单表 legacy + 多表 sync_config.tables → 同一 project 合并)──
    # 多表: 同一期多张飞书表都写进 mapping['project_id'](如 RIO 同期两表); 共用 field_mapping。
    # coords: db (W-69) 的项目从 truth_vault.feishu_sources 取坐标。表没建 / 0 行 = 还没接入 (D-153): 一行, 跳过, exit 0;
    # 读库出错 (连不上 / 超时 / 没权限 …) 或值格式不对 = 出错: 一行, exit 2 (和老项目撞上库的毛病一样红, 别悄悄漏一晚)。
    try:
        specs = resolve_feishu_tables(sync_config, args.project_id, get_supabase_client)
    except FeishuCoordsNotReady as exc:
        logger.warning("%s", exc)
        return 0
    except FeishuCoordsReadError as exc:
        logger.error("%s", exc)
        return 2
    except ValueError as exc:
        logger.error("project %s 的 sync_config 写错了: %s", args.project_id, exc)
        return 2
    half       = [sp for sp in specs if bool(sp["app_token"]) != bool(sp["table_id"])]
    configured = [sp for sp in specs if sp["app_token"] and sp["table_id"]]
    if half:
        # 某张表只配了【一半】定位符(漏填/拼错)= 配置写错, 不是"未 onboard" → 报错暴露,
        # 别假装成功却漏同步 (PR#32 review r3339895103)。
        logger.error(
            "project %s 的 feishu sync_config 有表只配了一半 (app_token/table_id 一个空一个有) "
            "— 配置错误。请检查 mappings/%s.yaml 的 sync_config 是否漏填或拼错。",
            args.project_id, args.project_id,
        )
        return 2
    if not configured:
        # 所有表定位符【都】空 = 占位、该项目【还没 onboard】→ 优雅跳过(非错误, exit 0)。
        # 否则 daily-sync 跑全量时, 任何尚未 onboard 的占位项目都会拖垮整个 cron
        # (2026-06-02 实测: NUC/NRT 占位 → cron 全红)。接入: 在 mappings/<project>.yaml
        # 的 sync_config 填 feishu_app_token + feishu_table_id(或 tables: 列表)。
        logger.warning(
            "project %s 未配 feishu sync_config (无任何表定位符) "
            "→ 尚未 onboard, 跳过(非错误)。接入请在 mappings/%s.yaml 填 sync_config。",
            args.project_id, args.project_id,
        )
        return 0
    if len(specs) > len(configured):
        # 多表列表里混着【空表项】(列了表却没填坐标)= 写错了 → 报错, 别漏同步那张表。
        logger.error(
            "project %s 的 sync_config.tables 有空表项 (列了但没填 app_token/table_id)。",
            args.project_id,
        )
        return 2

    app_id = os.environ.get("FEISHU_APP_ID")
    app_secret = os.environ.get("FEISHU_APP_SECRET")
    if not app_id or not app_secret:
        logger.error("FEISHU_APP_ID and FEISHU_APP_SECRET env vars must be set.")
        return 2

    fs = FeishuClient(app_id, app_secret)
    sb = get_supabase_client()

    # ── 库结构前置闸 (D-046) ──
    # 本脚本是 daily-sync 的【第一步】, 所以在这里核【整条链路】会写的列(不只 notes):
    # 后面的 comments / essence / curate 若撞上缺列, 也在这里就一次性报出来, 而不是
    # 让夜里那一轮跑到一半才炸。只读探测, 亚秒级。
    # 2026-08-27 的教训: 缺列不会降级, 是【每一条 upsert 各失败一次】, 几百条一样的
    # traceback 把唯一有用的那行淹了, 连红 4 天才有人看见。
    # dry_run 也照跑 —— 恰恰是 dry_run 最该提前发现这个。
    try:
        assert_db_schema_ready(sb)
    except RuntimeError as exc:
        logger.error("%s", exc)
        return 2

    # Make sure truth_vault.projects has the row before any notes go in —
    # `notes.project_id` has a FK to it and would reject every insert
    # without this (audit issue 2 from session #8 round 4).
    if not args.dry_run:
        ensure_project_exists(sb, mapping)

    # metrics_* / accounts_failed 是 COR-008 补的: 让"这次同步到底丢没丢东西"
    # 出现在 Done 那一行里, 而不是只散落在几十条 logger.exception 之间。
    # known_backlog (D-053): 隔离行里【人已经认领过】的那些。它们仍然是"这次没处理成",
    # 所以照样挡住盖戳和对账(见下方 records_all_ok), 只是不进 errors、不把退出码变红。
    stats = {"total": 0, "upserted": 0, "quarantined": 0,
             "empty_placeholder": 0, "errors": 0, "known_backlog": 0, "inherit_reused": 0,
             # D-144: 父记录子行接了父行正文 / 正文在飞书里空了、留库里那份
             "body_from_parent": 0, "body_kept_from_db": 0,
             # 审计 B-15: 隔离里多少是今晚新冒的、多少是老的又冒了 (只计需要人看的那两类, 空占位不计)
             "quarantine_new": 0, "quarantine_seen_again": 0,
             "undeclared_absorbed": 0, "missing_core_columns": 0,
             # D-091: 未来发布时间夹掉 / 状态格清空写回默认 / 状态值没映上 / 整批翻转被挡
             "publish_time_future": 0, "tier_cleared": 0, "tier_unmapped": 0,
             "tier_flip_blocked": 0, "tier_flip_guard_skipped": 0,
             # 12-02: 稿件 ID 格有值但不是 UUID、没写进那两列的行数 (只告警)
             "lineage_id_invalid": 0,
             # I-01 第 1 部分: 这一晚新升 爆 / 大爆 但评论数不到 50 / 100 的篇 (只告警)
             "tier_threshold_mismatch": 0,
             # 批 4 ⑤: 「置顶状态」有值、但不是 置顶成功 / 置顶掉了 / 无置顶 的篇 (只告警)
             "pin_status_unrecognized": 0,
             # I-17: 方向格清空送 None 的篇 / content_format 换回 essence 的 / 推不出 essence 的 /
             # 读库或 audit_log 失败、这一轮不写 raw_extra 留到下一轮再判的 (红)
             "profile_cleared_direction_cell": 0, "content_format_restored": 0, "content_format_not_restored": 0,
             "content_format_restore_held": 0,
             # 12-09: 老帖的发布时间被往后挪 ≥3 天、挪之前就有数据、帖子 ID 不是新日期前后建的 → 留库里的值 (只告警;
             # 其中换了链接的 / 改成未来日期的 / 新日期过去 ≥3 天还在留的另计) / 查不成先留着 (只告警) / 帖子 ID 是新的照常写;
             # 库里的值读不到、又不是这一轮新插进去的篇, 这一晚不写的指标快照条数
             "publish_time_held": 0, "publish_time_held_link_changed": 0, "publish_time_held_future": 0,
             "publish_time_held_long": 0, "publish_time_hold_unverified": 0, "publish_time_newer_post": 0,
             "metrics_dropped_pt_unknown": 0,
             # 外部评审 11-04 F01: 风控旗子的来源列整轮不见了 → 沿用库里旗子的篇数 + 红
             "risk_source_columns_missing": [], "risk_flags_carried": 0,
             # 11-26: 没声明的「维护评论」落在 爆/大爆 上、扣掉行数不过线的篇数(绊线, 红)
             "undeclared_ticket_on_positive": 0,
             "missing_capabilities": [],
             "missing_capabilities_exempt": [], "stale_capability_exemptions": [],
             "metrics_written": 0, "metrics_failed": 0,
             "metrics_skipped_fk": 0, "accounts_failed": 0,
             # v1.25 (D-153): 这一轮有没有在整轮账本里提交成一次完整扫描。Done 行里【永远有】这个键 ——
             # 0 = 没提交 (不是完整扫描 / 没写全 / 账本还没建 / 提交失败), 1 = 提交了。
             "scan_completed": 0}
    # D-055: 未声明列收进 raw_extra["_undeclared"] 之后, 这里攒一份【待处理清单】;
    # seen_cols 是这一轮飞书真的返回过的所有列名 —— 用来反查【已声明的核心列消失了】。
    undeclared_seen: set[str] = set()
    seen_cols: set[str] = set()
    # 这一轮【没处理成】的飞书 record_id。用来判对账能不能放行: 只有当其中某条
    # 在库里已经有 note 时, 不盖戳才会导致误报(见 _failed_rows_already_in_db)。
    failed_record_ids: set[str] = set()
    # Collect transformed rows, then write in batches after the loop (one
    # upsert per chunk instead of ~3 REST calls per record — see *_batch above).
    pending_notes: list[dict[str, Any]] = []
    pending_metrics: list[dict[str, Any]] = []
    account_platforms: dict[str, str] = {}

    # 多表合并: 把所有已配置飞书表的记录串成一个迭代器喂给下方逐行循环 —— 循环体一行不改,
    # note_id 仍 = {project_id}_{record}, 全部落到同一个 project(--limit 跨所有表合计)。
    if len(configured) > 1:
        logger.info("多表合并: project=%s 同步 %d 张飞书表", mapping["project_id"], len(configured))

    # ── 对账用的"这次跑得完不完整"(审计 COR-011)────────────────────────
    #
    # 「这次没看见它」和「它被删了」不是一回事, 而且区别是致命的:
    #   · --limit 会让循环中途 break, 后面的记录一条都不会被看见;
    #   · 多表合并时任何一张表抓失败, 那张表里的记录也全都没看见。
    # 所以只有**完整**同步才有资格给 note 盖 last_seen 戳; 部分同步一个都
    # 不盖 —— 半新半旧的 last_seen 比没有这个字段更坏。
    run_id = uuid.uuid4().hex
    # 本次开跑的时刻。账本还没建时 (老办法对账) 用它排除掉**并发的另一次完整同步**盖的戳 ——
    # 见下面对账那一段的说明。
    run_started_at = _iso_now_tz()
    # 整轮账本 (v1.25): 没建就照老路走, 出错也不拦入库 —— 见 begin_sync_run。dry-run 不登记。
    ledger = begin_sync_run(sb, mapping["project_id"], run_id) if not args.dry_run else LEDGER_MISSING
    if ledger == LEDGER_ERROR:
        stats["errors"] += 1
    fetch_failed: list[str] = []
    truncated_by_limit = False

    def _iter_all_records():
        for _sp in configured:
            try:
                yield from fs.list_records(_sp["app_token"], _sp["table_id"], _sp["view_id"])
            except Exception as exc:
                # 一张表抓不动**不该**让整条同步崩掉(其它表的数据仍然值得写),
                # 但必须记下来 —— 它直接决定这次能不能对账。
                #
                # ⚠️ 记下来还**不够**: 必须计进 stats["errors"], 否则退出码是 0。
                #    daily-sync 的「feishu → TV」那步只看退出码, 于是"整张表一条
                #    都没抓到"和"抓得好好的"在工作流里长得一模一样 —— 源数据静默
                #    变陈旧, 聚合告警不会响。这是本轮 COR-008(指标写失败不计进
                #    exit code)的同一个形状, 第三次出现了。(codex review)
                # 11-26 补: FeishuAPIError 的文本已经是干净的「HTTP … · code=… · msg=…」(没有 URL), 不再带 traceback;
                # 别的异常照旧带 traceback。下面两行计数一个字没改(check_sync_runs.py 钉着 full_scan 的判据)。
                # W-69: 表标识只打后 4 位; 别的异常的 traceback 里要是带着 URL, 坐标也换成后 4 位。
                # 公开日志: 别的异常只打类名 + code (traceback 的最后一行是报错正文, 不知道里面带着什么);
                # FeishuAPIError 也不打飞书回的 msg 和 log_id (见 _feishu_exc_public), 本地照旧全打。
                detail = (_feishu_exc_public(exc) if public_log()
                          else str(exc) if isinstance(exc, FeishuAPIError) else traceback.format_exc())
                logger.error("飞书表抓取失败 table_id=%s: %s", feishu_tail(_sp["table_id"]),
                             scrub_feishu_coords(detail, configured))
                fetch_failed.append(feishu_tail(_sp["table_id"]))
                stats["errors"] += 1

    # ── 「已知待办」名单(D-053, owner 2026-09-04)────────────────────────
    # 隔离表里人已经认领过的行(status=reviewed/rejected)。命中的隔离不计进 errors,
    # 于是"只剩已知待办"的一轮退出码是 0(红转黄); 名单外的新隔离照常红。
    # 一次性拉一遍, 循环里只查内存 —— 每行一次查询会把这一步拖成几百次往返。
    # dry-run 不拉: 它本来就不写隔离表, 也不该依赖库里的状态。
    acked_quarantine: set[tuple[str, str]] = (
        set() if args.dry_run
        else fetch_acknowledged_quarantine(sb, mapping["project_id"])
    )
    if acked_quarantine:
        logger.info("已知待办名单: %d 条隔离行人已认领(status=reviewed/rejected), 命中的不计错",
                    len(acked_quarantine))

    def _count_quarantined(record_id: str, reason: str, fresh: bool | None = None) -> None:
        """隔离一条: 认领过的进 known_backlog, 没认领过的进 errors。

        两边都算"这次没处理成" —— records_all_ok 用的是两者之和, 所以【盖戳和对账
        的严格程度一格没松】。这一点是本改动的要害: 隔离行没被 upsert, 也就没盖上
        本次 last_seen 戳; 要是让它进了对账, 会被报成"消失了"(COR-002/COR-011
        堵的就是这个洞)。红转黄只动退出码, 不动对账。

        fresh (审计 B-15): quarantine_record 回的"是不是新行"。False = 这条隔离早就在表里、今晚
        又冒了一次 —— 它要么是没人认领的老问题, 要么是人标了 resolved 又回来了。以前首见冻结之后
        没人分得清 5,013 条 pending 里哪些还活着。只计数, 不改隔离表 (名单只能由人改, D-053)。
        """
        stats["quarantined"] += 1
        failed_record_ids.add(record_id)
        if fresh is True:
            stats["quarantine_new"] += 1
        elif fresh is False:
            stats["quarantine_seen_again"] += 1
        if (record_id, reason) in acked_quarantine:
            stats["known_backlog"] += 1
        else:
            stats["errors"] += 1

    inherit_spec = mapping.get("content_inherit_from_previous_row") or None
    content_col = next((k for k, v in mapping["field_mapping"].items() if v == "raw_content"), None)
    # dry-run 不读库(同 acked_quarantine): 判不了的照常算隔离
    prev_inherited: dict[str, dict] = (
        fetch_previous_inheritance(sb, mapping["project_id"])
        if (inherit_spec and content_col and not args.dry_run) else {}
    )
    inherit_restore = inherit_restore_keys(inherit_spec, mapping["field_mapping"])
    prev_raw: dict[str, Any] | None = None      # 【紧挨着】的上一条(不管是什么行)
    prev_id: str | None = None
    # D-144: 有链接、缺正文的行 —— 父记录子行接父行正文, 正文被清空的老笔记留库里那份(见 recover_missing_body)。
    # 子行可能排在父行前面, 所以这一轮先把记录拉全再逐行处理(--limit 也照样拉全, 只是处理到 N 条就停)。
    title_col = next((k for k, v in mapping["field_mapping"].items() if v == "title"), None)
    url_cols = [k for k, v in mapping["field_mapping"].items() if v == "publish_url"]   # 多列时后者优先, 见 _row_link
    project_tables = frozenset(sp["table_id"] for sp in configured)
    all_items = list(_iter_all_records())
    pulled_fields: dict[str, dict[str, Any]] = {it.get("record_id", ""): it.get("fields", {}) for it in all_items}
    stored_notes: dict[str, Any] = {}      # note_id → read_stored_note 的结果(None / READ_FAILED / 行), 同一篇只读一次

    def _stored_note(note_id: str):
        if args.dry_run:      # dry-run 不读库(同 acked_quarantine)
            return READ_FAILED
        if note_id not in stored_notes:
            stored_notes[note_id] = read_stored_note(sb, note_id)
        return stored_notes[note_id]

    def _stored_flags(note_id: str):
        """mark_recovered_body 的 stored_flags: 库里有 → 它的旗子({} 也算); 库里没有 → {}; 读不到 → None。"""
        row = _stored_note(note_id)
        if row is READ_FAILED:
            return None
        return dict((row or {}).get("data_quality_flags") or {})

    body_kept_ids: list[str] = []
    lineage_invalid_ids: list[str] = []
    quarantine_reasons_public: Counter = Counter()   # 只在公开日志里用: 逐行的隔离告警换成循环后一行个数
    for item in all_items:
        if args.limit and stats["total"] >= args.limit:
            truncated_by_limit = True
            break
        stats["total"] += 1
        feishu_record_id = item.get("record_id", "")
        raw_fields = item.get("fields", {})
        seen_cols.update(raw_fields.keys())   # D-055: 反查核心列消失用
        inherited_meta = None
        if inherit_spec and content_col:
            raw_fields, inherited_meta, inh_reason = inherit_content_from_previous_row(
                raw_fields, prev_raw, prev_id, inherit_spec, content_col)
            # prev 每一条都更新 —— 判据是【紧挨着】的上一条是什么, 抖音接抖音要能被看见(helper 里判)。
            prev_raw, prev_id = item.get("fields", {}), feishu_record_id
            if inh_reason and inh_reason in _REUSABLE_INHERIT_REASONS:
                reused_raw, reused_meta = reuse_previous_inheritance(
                    raw_fields, prev_inherited.get(feishu_record_id), content_col, inherit_restore)
                if reused_meta:
                    raw_fields, inherited_meta, inh_reason = reused_raw, reused_meta, None
                    stats["inherit_reused"] += 1
                    if not public_log():    # 公开日志不逐行打 (Done 行里有 inherit_reused; 库里 raw_extra._content_inherit_reused)
                        logger.info("record_id=%s 上一行判不了(%s), 但以前已按 D-052 继承成功 → 沿用库里那份正文",
                                    feishu_record_id, reused_meta["from"])
            if inh_reason:
                if public_log():    # 不逐行打 record_id 和「素人编号」格, 循环后按 reason 出一行个数
                    quarantine_reasons_public[inh_reason] += 1
                else:
                    logger.warning("record_id=%s 抖音行找不到可继承的上一行小红书文案(%s, 素人=%s) → quarantine",
                                   feishu_record_id, inh_reason, raw_fields.get("素人编号"))
                fresh = None
                if not args.dry_run:
                    fresh = quarantine_record(sb, mapping["project_id"], feishu_record_id,
                                              raw_fields, [content_col], reason=inh_reason)
                _count_quarantined(feishu_record_id, inh_reason, fresh)
                continue
        try:
            body_meta = None
            if content_col and not inherited_meta:
                raw_fields, body_meta = recover_missing_body(
                    raw_fields, record_id=feishu_record_id, project_id=mapping["project_id"],
                    content_col=content_col, title_col=title_col, url_cols=url_cols,
                    pulled=pulled_fields, stored=_stored_note, allowed_tables=project_tables)
            note, metric, undeclared = transform_row(mapping, feishu_record_id, raw_fields)
            if body_meta:
                mark_recovered_body(note, body_meta, None if "data_quality_flags" in note
                                    else _stored_flags(note["note_id"]))
                # 公开日志不逐行打这两种: Done 行里有 body_from_parent / body_kept_from_db, 后者循环后另有一行汇总;
                # 是哪几篇在库里 raw_extra._content_from_parent / _content_kept_from_db, 私下查
                if body_meta["route"] == "parent":
                    stats["body_from_parent"] += 1
                    if not public_log():
                        logger.info("record_id=%s 是父记录 %s 的子行(同一篇文案换素人再发), 正文接父行(%s)",
                                    feishu_record_id, body_meta["from"],
                                    "这一轮飞书" if body_meta["source"] == "feishu" else "库里那篇")
                else:
                    stats["body_kept_from_db"] += 1
                    body_kept_ids.append(feishu_record_id)
                    if not public_log():
                        logger.warning("record_id=%s 飞书里正文空了, 库里这篇有正文 → 正文留库里那份、指标照常刷新"
                                       "(打 content_cleared_in_feishu 旗子, 不算错)", feishu_record_id)
            if inherited_meta:
                # 继承来的正文必须自带出处(同 D-048/D-049 的口径): 谁的正文、盖掉了哪些原值。
                note.setdefault("raw_extra", {})["_content_inherited_from"] = inherited_meta["from"]
                note["raw_extra"]["_inherited_overrides"] = inherited_meta["overrides"]
                flags = dict(note.get("data_quality_flags") or {})
                flags["content_inherited"] = True
                note["data_quality_flags"] = flags
                if inherit_spec.get("platform_override"):
                    note["platform"] = inherit_spec["platform_override"]
                if inherited_meta.get("reused"):
                    # 沿用的是库里那份; 方向已在 reuse 里复原, 形态/人群/痛点由 transform 照常拆出
                    note["raw_extra"]["_content_inherit_reused"] = True
            if undeclared:
                # D-055(owner 2026-09-11): 未声明列【不再隔离整行】。它们按定义都是非核心列
                # (核心 = field_mapping 的键, 都已声明), transform_row 已经把值收进
                # raw_extra["_undeclared"] —— 行照常入库, 只记一笔账。
                #
                # 为什么翻: 之前一个非核心列没声明就把【整行】挡在外面, 而运营加列往往是
                # 整表加 —— OKMAN 一列丢 346 行、ANSHEN 一族列丢 268 行。那些列 owner 本来
                # 就不需要, 代价却是同一批行的正文/链接/指标一起进不来。攒着等大更新处理,
                # 前提是行得先进来。
                undeclared_seen.update(undeclared)
                stats["undeclared_absorbed"] += 1

            # Required-field check: truth_vault.notes has NOT NULL constraints
            # on raw_content (the actual note text), and INSERT would crash
            # mid-batch if a row from Feishu is blank or malformed.  Quarantine
            # instead so the operator sees the problematic row alongside the
            # undeclared-fields cases, rather than the whole sync failing.
            REQUIRED_NOTE_FIELDS = ("raw_content",)
            missing = [c for c in REQUIRED_NOTE_FIELDS if not note.get(c)]
            if missing:
                # 空占位/碎片行(只缺 raw_content 且无任何 note-like 实质信号)= 父记录占位 / 评论碎片,
                # 大量且每轮重复 → 静默计数, 收尾出一行汇总, 不逐条刷 WARNING。
                # 有 note-like 信号却缺 raw_content 的异常行 → 仍逐条 WARNING(本该是笔记却丢正文, 值得查)。
                is_empty_placeholder = missing == ["raw_content"] and not any(
                    note.get(k) for k in _NOTE_DATA_SIGNALS
                )
                miss_reason = f"missing_required:{','.join(missing)}"
                fresh = None
                if not args.dry_run:
                    fresh = quarantine_record(
                        sb, mapping["project_id"], feishu_record_id,
                        raw_fields, missing, reason=miss_reason,
                    )
                if is_empty_placeholder:
                    stats["empty_placeholder"] += 1
                    stats["quarantined"] += 1
                else:
                    if public_log():    # 不逐行打 record_id, 循环后按 reason 出一行个数
                        quarantine_reasons_public[miss_reason] += 1
                    else:
                        logger.warning(
                            "record_id=%s missing required fields: %s → quarantine",
                            feishu_record_id, missing,
                        )
                    # COR-002: 这是一条本该是笔记、却缺正文的行 —— 它在飞书里还在,
                    # 只是这次没处理成。算进"没处理成"让 records_all_ok=False, 阻止对账
                    # 把它报成"消失了"。空占位行(父记录占位/评论碎片)是正常噪音, 不计。
                    _count_quarantined(feishu_record_id, miss_reason, fresh)
                continue

            # Collect for the batched write after the loop. Dedupe the account
            # here (notes.account_id FK → accounts) so each account upserts once.
            acct = note.get("account_id")
            if acct:
                account_platforms.setdefault(acct, note.get("platform", "xiaohongshu"))
            dq = note.get("data_quality_flags") or {}
            if dq.get("publish_time_future"):
                stats["publish_time_future"] += 1
            if dq.get("tier_unmapped"):
                stats["tier_unmapped"] += 1
            if (note.get("raw_extra") or {}).get(_LINEAGE_INVALID_KEY):
                stats["lineage_id_invalid"] += 1
                lineage_invalid_ids.append(feishu_record_id)
            pending_notes.append(note)
            if metric:
                pending_metrics.append(metric)
        except Exception as exc:
            if public_log():    # 异常文字可能带格子里的值 / 整行 (隔离表的 Failing row); 只打类名 + code, 不打 traceback
                logger.error("一行没处理成: %s", brief_exc(exc))
            else:
                logger.exception("record_id=%s failed: %s", feishu_record_id, exc)
            failed_record_ids.add(feishu_record_id)
            stats["errors"] += 1
    if quarantine_reasons_public:
        logger.warning("隔离 %d 行 (按 reason: %s); record_id 公开日志不打, 名单在 truth_vault.undeclared_fields_quarantine "
                       "(project_id=%s, 同一个 reason) 私下查 —— dry-run 不写隔离表, 本地跑看",
                       sum(quarantine_reasons_public.values()), dict(quarantine_reasons_public), mapping["project_id"])

    # ── Batch write (FK order: project → accounts → notes → metrics) ──
    # 只有完整同步才盖 last_seen 戳(审计 COR-011)。判据在这里算一次, 下面
    # 报告和盖戳共用 —— 两处各判一次迟早写岔。
    #
    # ⚠️ "完整"必须包含**每一条记录都处理成功**, 不能只看 limit 和抓取。
    #    一条记录被 quarantine(未声明列)、transform_row 抛错、或缺必填字段时,
    #    它就没被盖戳 —— 而它在飞书里**明明还在**。上一轮同步给它盖过戳的话,
    #    这次对账会把它报成"消失了/被移走了/换了 record_id", 而真相只是这一条
    #    这次没处理成。对账的全部价值就是可信, 报错一条就不如不报。(codex review)
    #
    #    stats["errors"] 到这里已经累计了: 抓取失败、quarantine、缺必填、
    #    transform_row 异常。任何一项非零 → 这次不算完整扫描。
    #
    # ⚠️ D-053 的「已知待办」(known_backlog)必须**加回来**再判。认领只是说"这行
    #    我知道、先这么放着", 不是说"这行处理成了" —— 它照样没被 upsert、照样没盖
    #    上本次 last_seen 戳。漏掉它 records_all_ok 就会在还有隔离行时变真, 对账把
    #    那些行报成"消失了", 正是 COR-002/COR-011 堵掉的洞。红转黄【只动退出码】。
    # ── D-055 的反方向闸: 【已声明的核心列从飞书消失】(owner 2026-09-11) ──
    #
    # 未声明列现在一律吸收、不再拖红。危险因此整个挪到了另一侧: 核心列没了。
    # ANSHEN 9/10 就是这个 —— 运营把「发布日期」改名成「发布时间」。要是新列被自动
    # 吸收、旧列消失又没人管, 夜跑当晚就绿了, 而 publish_time / publish_url / tier
    # 全部变 NULL【且没有任何症状】。所以这一侧必须红。
    #
    # 判据不能只看"这一轮有没有出现"。飞书 list_records 不返回空字段, 所以一列
    # 【一直是空的】和【被删/改名了】在 API 层长得一模一样 —— 而常空的核心列是常态:
    # 实测 ANSHEN 的 曝光/阅读/互动/观众分析/蓝词 全 0 (9 月; 批 4 起 ANSHEN 的观众分析也映 _audience_raw), LNKT 的 reads 全 0, TGV 的
    # 曝光阅读全 0 …… 只看"没出现"就报, 十几个项目天天误报, 正是这套东西一直在治的病。
    #
    # 所以再加一个条件: 【它以前填过吗】。库里就有答案, 不用新 API 也不用维护白名单 ——
    # 目标字段在这个项目的存量 note 里有过非空值, 说明这列本来是有数据的, 现在整轮不见
    # 才叫消失; 从来就是空的(LNKT 的 reads)那种, 不见也不叫消失。
    # 这条自己会跟着数据走: 运营哪天开始填了, 它自动纳入监控。
    missing_core = _detect_missing_core_columns(
        sb, mapping, seen_cols,
    ) if (stats["total"] > 0 and not fetch_failed and not truncated_by_limit) else []
    if missing_core:
        stats["missing_core_columns"] = len(missing_core)
        stats["errors"] += len(missing_core)
        logger.error(
            "【核心列消失】field_mapping 里这些列这一轮飞书一行都没返回: %s。"
            "它们映到 %s —— 不处理的话这些字段会静默变 NULL。",
            missing_core,
            [mapping["field_mapping"][k] for k in missing_core],
        )
        if undeclared_seen and public_log():
            # 没声明的列名来自客户的表 (不在仓库的 mapping 里), 公开日志只打个数; 上一行的核心列是 mapping 里的键, 照打
            logger.error(
                "同一轮里【新冒出来】%d 个没声明的列 —— 很可能就是上面那几列被【改名】了。"
                "对上号就改 field_mapping 的键(不是塞 raw_extra, 见 D-054); "
                "确实是删列就从 field_mapping 摘掉; 确实一直是空的就写进 known_empty_core_columns。"
                "列名在库里: truth_vault.notes.raw_extra->'_undeclared' 的键, 私下查 (或本地跑 preflight_mapping.py)",
                len(undeclared_seen),
            )
        elif undeclared_seen:
            logger.error(
                "同一轮里【新冒出来】这些没声明的列: %s —— 很可能就是上面那几列被【改名】了。"
                "对上号就改 field_mapping 的键(不是塞 raw_extra, 见 D-054); "
                "确实是删列就从 field_mapping 摘掉; 确实一直是空的就写进 known_empty_core_columns。",
                sorted(undeclared_seen),
            )
        else:
            logger.error(
                "这一轮没有新的未声明列 —— 那就不是改名, 是【删列】或者运营不再填了。",
            )

    # ── 对账能不能放行(D-058, 2026-09-11 收窄)────────────────────────────────
    # 原判据是「这一轮有任何一条没处理成 → 不盖戳、不对账」。方向对, 但过宽:
    # 对账真正怕的是【库里已有的 note 这轮没盖上戳, 被报成消失了】。一条没处理成的行
    # 要造成这个后果, 前提是**它在库里已经有 note**。从来没进过库的行, 挡也挡不出什么。
    #
    # SPX 就卡在这个过宽上: 27 行「抖音接抖音」owner 定了维持隔离(改不了), 实测
    # 27/27 在库里没有对应 note —— 却把整个项目的对账挡了 11 天(8/31 至今),
    # 期间攒下 209 条从没盖过戳的 note, 其中 160 条已经有下游产物(ssll/精华)。
    # 挡一件不可能发生的事, 代价是真的孤儿行没人盘。
    #
    # ⚠️ 收窄的只有【每行】那一类。整张表抓取失败(fetch_failed)和 --limit 截断照旧
    #    无条件挡: 那两种情况下**没被返回的行根本没进过这一轮**, 库里的 note 会成片
    #    地没盖戳, 正是对账会漏报/误报的样子。
    blocking_failures = _failed_rows_already_in_db(
        sb, mapping["project_id"], failed_record_ids,
    ) if (failed_record_ids and not args.dry_run) else set()
    records_all_ok = not blocking_failures
    full_scan = (not truncated_by_limit) and (not fetch_failed) \
        and records_all_ok and (not args.dry_run)
    if not full_scan and not args.dry_run:
        logger.warning(
            "本次不是完整同步(--limit 截断=%s · 抓取失败的表=%s · 没处理成 %d 条"
            "(其中已知待办 %d), 其中 %d 条在库里已有 note、不盖戳会被对账误报成消失), "
            "**不盖 last_seen 戳、也不做对账** —— 半新半旧的 last_seen 比没有更坏。",
            truncated_by_limit, fetch_failed or "无",
            stats["errors"] + stats["known_backlog"], stats["known_backlog"],
            len(blocking_failures),
        )
    elif failed_record_ids and not args.dry_run:
        logger.info(
            "有 %d 条没处理成, 但它们在库里都没有对应 note(挡对账也挡不出什么) → "
            "**照常盖戳并对账**(D-058)。退出码仍按 errors 算, 该红还红。",
            len(failed_record_ids),
        )
    if full_scan:
        for n in pending_notes:
            n["last_seen_at"] = _iso_now_tz()
            n["last_seen_run_id"] = run_id

    # ── 状态格被清空 → 显式写回默认档 (审计 B-13, D-091) ──────────────────────────
    # 飞书不返回空字段, transform_row 只在格有值时写 tier → payload 没这个键 → upsert 保留库值。
    # 于是「运营把状态清空」(而不是改成 无水花)在 TV 看不见、D-087 的回收也看不见, 旧 爆 永久留着。
    # 判据「列还在」= 本轮至少一行返回过这个源列(seen_cols): 列被改名时一行都不会返回, 那是
    # _detect_missing_core_columns 的事, 这里不动 —— 否则一次改名会把整个项目的 tier 全刷成默认。
    stats["tier_cleared"] = apply_cleared_status(mapping, pending_notes, seen_cols)
    if stats["tier_cleared"]:
        logger.warning("状态格清空 → 写回默认档: %d 篇(tier_source 置空, data_quality_flags.tier_cleared)。",
                       stats["tier_cleared"])
    if stats["tier_unmapped"]:
        logger.warning("【状态值没映上】%d 篇状态格有值但规则一个都没命中, tier 落成 NULL(data_quality_flags."
                       "tier_unmapped 里是原值)。多半是运营用了 mapping 不认识的新选项, 对上号就补 tier_extraction.rules。",
                       stats["tier_unmapped"])
    if stats["publish_time_future"]:
        logger.warning("【未来发布时间】%d 篇 publish_time 在 24 小时之后, 已置空(原值在 raw_extra._publish_time_raw)。",
                       stats["publish_time_future"])
    if lineage_invalid_ids:
        # 行照常入库、退出码不变, 所以打成注解才看得见(同下面「飞书正文被清空」); 本地跑带 record_id 好去飞书找行, 不带格里的原值。
        # 公开日志连 record_id 也不打, 只给去哪查。dry-run 一行不写 (新表头一回多半先跑 dry_run), 库里没有这几行, 只能本地跑。
        where = (("名单公开日志不打; dry-run 没写库, 本地跑 --dry-run 看" if args.dry_run
                  else f"名单在库里: truth_vault.notes 里 raw_extra ? '{_LINEAGE_INVALID_KEY}' 的行, 私下查")
                 if public_log() else str(lineage_invalid_ids[:10]))
        msg = (f"{mapping['project_id']}: {len(lineage_invalid_ids)} 行的 {' / '.join(_LINEAGE_FK_COLS)} 格有值但不是 UUID, "
               f"没写进 notes 的稿件 ID 列(当作空, 库里的值不动), 原值在 raw_extra.{_LINEAGE_INVALID_KEY}; 这些行其余内容"
               f"照常入库。去飞书把这一格改回写作台写的值, 或清空: {where}")
        logger.warning("【稿件 ID 格不是 UUID】%s", msg)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=稿件 ID 格不是 UUID ({mapping['project_id']})::{msg}", flush=True)

    # ── 整批 tier 翻转闸 (审计 A-06, D-091) ──────────────────────────────────────
    # 08-18 OKMAN 一晚 285 篇升爆(82.4%), 第二天改回, 285 条处方药参照在三省六部躺了 50 天(D-086)。
    # 事后网(audit_log / D-087 隔晚回收)都在"推出去之后"; 这道闸在 upsert 之前比一下库里的 tier:
    # 一晚在 正例(爆/大爆/参考) 与 非正例 之间翻转超过 max(15, 10% 存量) 篇 → 这些篇只写内容和
    # 指标、不写 tier/tier_source, 红; 运营确认是真批量改标就带 --allow-mass-tier-flip 再跑一次。
    current_tiers = _current_tiers(sb, mapping["project_id"], [n["note_id"] for n in pending_notes]) \
        if (pending_notes and not args.dry_run) else {}
    if current_tiers is None:
        # 读不到库 → 降级成不监控、Done 行里记一笔(同 _detect_missing_core_columns 的约定)。不计 errors:
        # 库真读不到时下面的 upsert 多半也写不进, 那一侧会红; 这里再红一次只会把假客户端 / 只读探针都打红。
        logger.error("整批翻转闸: 读不到库里的 tier, 本轮闸没起作用(照常写 tier) —— tier_flip_guard_skipped=1。")
        stats["tier_flip_guard_skipped"] = 1
        current_tiers = {}
    flip = plan_tier_flip(pending_notes, current_tiers, allow=args.allow_mass_tier_flip)
    if flip["flips"]:
        logger.info("tier 翻转: 升 %d 篇 / 降 %d 篇 (存量 %d, 阈值 %d%s)",
                    len(flip["upgrades"]), len(flip["downgrades"]), flip["existing"], flip["threshold"],
                    ", 已放行" if args.allow_mass_tier_flip else "")
    if flip["blocked"]:
        apply_tier_flip_block(pending_notes, flip)
        stats["tier_flip_blocked"] = len(flip["flips"])
        stats["errors"] += 1
        logger.error(
            "【整批 tier 翻转被挡】%s 一晚有 %d 篇要在 正例/非正例 之间翻转(升 %d · 降 %d), 超过阈值 %d"
            "(= max(%d, %d%% × 存量 %d))。这 %d 篇本轮只写内容和指标、不写 tier(旗子在 data_quality_flags."
            "tier_flip_blocked)。去飞书确认是不是误标(08-18 OKMAN 那种); 确认是真的批量改标 → "
            "Run workflow 勾 allow_mass_tier_flip 再跑一次。升: %s",
            mapping["project_id"], len(flip["flips"]), len(flip["upgrades"]), len(flip["downgrades"]),
            flip["threshold"], MASS_TIER_FLIP_MIN, int(MASS_TIER_FLIP_RATIO * 100), flip["existing"],
            len(flip["flips"]),
            # 公开日志不打 note_id: 被挡的篇在库里 data_quality_flags 带 tier_flip_blocked
            ("名单公开日志不打, 被挡的篇在库里: data_quality_flags ? 'tier_flip_blocked', 私下查" if public_log()
             else flip["upgrades"][:10]),
        )

    # ── 爆贴门槛对不上 (I-01 第 1 部分): 只告警, 不挡、不计 errors ─────────────────────────
    if pending_notes and not args.dry_run and stats.get("tier_flip_guard_skipped") != 1:
        mismatch = plan_threshold_mismatch(pending_notes, current_tiers)
        stats["tier_threshold_mismatch"] = len(mismatch)
        if mismatch:
            # 公开日志不打 note_id。这一晚的名单没存旗子: 库里只能按条件查 (会连前几晚的一起查出来)
            names = ((f"爆 {sum(m['tier'] == '爆' for m in mismatch)} 篇 · 大爆 {sum(m['tier'] == '大爆' for m in mismatch)} 篇; "
                      f"名单公开日志不打 —— 库里 tier 是 爆 / 大爆、tier_source='状态字段'、comments_count 不到门槛的篇私下查 "
                      f"(会连前几晚的一起查出来)") if public_log()
                     else "、".join(f"{m['note_id']}({m['tier']} {int(m['comments_count'])}<{m['need']})" for m in mismatch[:10]))
            msg = (f"{mapping['project_id']}: 这一晚新升成 爆 / 大爆 的篇里有 {len(mismatch)} 篇评论数不到 TV 的门槛 "
                   f"(爆 50 / 大爆 100, D-062): "
                   + names
                   + "。多半是 linkcheck 登记表改了这张表的「爆贴门槛」。只告警, tier 照写。")
            logger.warning("【爆贴门槛对不上】%s", msg)
            if os.environ.get("GITHUB_ACTIONS") == "true":
                print(f"::warning title=爆贴门槛对不上 ({mapping['project_id']})::{msg}", flush=True)

    # ── 「置顶状态」取值认不出 (批 4 ⑤): 只告警, 不挡、不计 errors; 不读库, dry-run 也查。只报项目和篇数 ──────────
    pin_odd = plan_pin_status_unrecognized(pending_notes)
    stats["pin_status_unrecognized"] = len(pin_odd)
    if pin_odd:
        msg = (f"{mapping['project_id']}: 这一轮有 {len(pin_odd)} 篇的「{_CM_PIN_STATUS_COL}」不是 "
               f"{' / '.join((*_CM_PIN_STATUS_DONE, *_CM_PIN_STATUS_NONE))}, 起量后干预那一路 (判据点 ⑧) 不认它们。"
               f"多半是 linkcheck 加了新取值或改了写法: 用 MCP 只读查是哪几个值, 再决定认不认。只告警, 别的照写。")
        logger.warning("【置顶状态取值认不出】%s", msg)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=置顶状态取值认不出 ({mapping['project_id']})::{msg}", flush=True)

    # ── 风控旗子的来源列整轮不见了 (外部评审 11-04 F01) ─────────────────────────────
    # 放在所有写旗子的步骤(清空 / 翻转挡)之后、upsert 之前: 只换这一族的键, 别的键照这一轮。
    # 列都在 → 什么都不读、什么都不改(正常路径不变)。
    # 「还在」逐列核(不按组): 铺评工单列的另一个名字还在, 不等于这一列的数据还在。改名的那几篇在沿用那一步按篇放过
    # (这一轮已经按这张表认的另一个名字读到了格子, 见 carry_risk_flags 的 ticket_cols_read)。
    risk_missing = {c: v for c, v in risk_source_columns(mapping).items()
                    if c not in seen_cols} if pending_notes else {}
    if risk_missing:
        # 一行都没返回 ≠ 列没了: 飞书不返回空格子, 整列格子都空了也是这样。拿表结构核一次, 还在的照常重算。
        present = table_field_names(fs, configured)
        if present is not None:
            still_there = sorted(c for c in risk_missing if c in present)
            if still_there:
                logger.info("风控来源列 %s 这一轮没有一行有值, 但表结构里还在 → 是格子都空了, 不是改名: 照常重算",
                            still_there)
            risk_missing = {c: v for c, v in risk_missing.items() if c not in present}
    if risk_missing:
        stored_risk = stored_flags_batch(sb, mapping["project_id"], [n["note_id"] for n in pending_notes])
        complete = not truncated_by_limit and not fetch_failed
        if stored_risk is None:
            # 读不到库里的旗子 → 分不出哪几篇会被冲掉, 这一轮整列不写(upsert 留库里旧 JSON)
            for n in pending_notes:
                n.pop("data_quality_flags", None)
            if complete:            # 同下面沿用那一支: --limit / 有表没抓到时少返回一列不算证据
                stats["errors"] += 1
            stats["risk_source_columns_missing"] = sorted(risk_missing)
            logger.error("【风控来源列不见了】%s 这一轮飞书一行都没返回 %s, 又读不到库里的旗子 —— "
                         "本轮 data_quality_flags 整列不写(留库里旧值)。", mapping["project_id"], sorted(risk_missing))
        else:
            ticket_read = tuple(c for c in cm_ticket_cols(mapping) if c in seen_cols)
            recomputed: dict[str, list[str]] = {}
            carried = carry_risk_flags(pending_notes, risk_missing, stored_risk, ticket_read, recomputed)
            if recomputed:
                logger.info("风控来源列: 铺评工单列 %s 这一轮没返回、表结构里也没有; 库里旗子点名它的 %s 篇这一轮已经按 %s "
                            "读到了格子, 照这一轮现判的写(不沿用、不红)",
                            sorted(recomputed), sum(len(v) for v in recomputed.values()), list(ticket_read))
            if carried:
                stats["risk_source_columns_missing"] = sorted(carried)
                stats["risk_flags_carried"] = sum(len(v) for v in carried.values())
                if complete:
                    stats["errors"] += len(carried)
                msg = (f"{mapping['project_id']}: 这些风控来源列这一轮飞书一行都没返回: "
                       f"{'、'.join(f'{c}({len(v)} 篇库里的旗子来自它)' for c, v in sorted(carried.items()))}。"
                       f"这几篇的伪爆 / 铺评 / 投流旗子本轮沿用库里的值(data_quality_flags.risk_flags_carried_from_db), "
                       f"不然会被静默清掉、帖子回到爆款池。改名了 → 改 mapping 的列名; 真删了 → 从 mapping 摘掉"
                       f"(之后这一路不再判)。"
                       + (f"铺评工单列({'、'.join(sorted(set(carried) & set(_CM_TICKET_COLS)))})改名了 → 新名字先加进 sync 的 "
                          f"_CM_TICKET_COLS 和 _CM_TICKET_SEEDED(先看值), 再在 mapping 里声明, 旧名字留着别摘"
                          f"(只改 mapping 的话闸会哑掉、旗子被清)。" if set(carried) & set(_CM_TICKET_COLS) else "")
                       # 这一支 dry-run 也会走到 (读库里的旗子不看 dry-run), 而 dry-run 一行不写、库里查不到这几个列名:
                       # 同核心列消失那行和末尾「运营新加了未声明列」那行, 另给本地跑 preflight_mapping.py 这条路
                       + (f"新冒出来的未声明列 {len(undeclared_seen)} 个 (列名公开日志不打, 在库里 raw_extra._undeclared 的键, 私下查; "
                          f"或本地跑 preflight_mapping.py)"
                          if public_log() else f"新冒出来的未声明列: {sorted(undeclared_seen)[:10]}"))
                logger.error("【风控来源列不见了】%s", msg)
                if complete and os.environ.get("GITHUB_ACTIONS") == "true":
                    print(f"::error title=风控来源列不见了 ({mapping['project_id']})::{msg}", flush=True)

    # ── 方向格清空 / 方向从抬得了变成抬不了 (I-17 Step 1): 清三列、content_format 回到 essence 的判断 ─────────────
    stats["profile_cleared_direction_cell"] = apply_cleared_direction(mapping, pending_notes, seen_cols)
    cf = restore_content_format(sb, mapping, pending_notes, seen_cols, dry_run=args.dry_run)
    stats["content_format_restored"] = cf["restored"]
    stats["content_format_not_restored"] = cf["not_restored"]
    if cf["restored"] or cf["not_restored"]:
        logger.warning("方向变得抬不了: %d 篇 content_format 换回 essence 最后一次写的值; %d 篇 audit_log 里推不出 essence 的值,"
                       " 留着库里的 (data_quality_flags.%s)。", cf["restored"], cf["not_restored"], _CF_NOT_RESTORED_FLAG)
    cf_hold = {nid: _CF_HOLD_COLS for nid in cf["held"]}
    if cf_hold:
        # 读失败这一轮判不了: 这几篇不写 raw_extra, 库里留着上一次的方向, 下一轮还认得出、再换 (Codex #312 P2)。
        # 红: 读一直失败的话这几篇的 raw_extra 一直不更新、content_format 一直换不回来, 得有人看见。
        stats["content_format_restore_held"] = len(cf_hold)
        stats["errors"] += 1
        msg = (f"{mapping['project_id']}: 方向变得抬不了时换回 essence 的 content_format (I-17), 这一轮读库里的方向或 "
               f"audit_log 失败 (上面一行 warning 是原因)。{len(cf_hold)} 篇这一轮不写 raw_extra (留着库里上一次的方向, "
               f"别的列照写; 库里还没有的新篇照常整行插入), 下一轮读得到就照常换回; 下一轮之前从飞书删了或改成有子方向的方向的篇"
               f"换不回来, 留着旧方向抬的 content_format (D-178, 要紧就单独跑 SQL)。一直红 = 一直读不到, 去查库。"
               # 公开日志不打 note_id; 这份名单哪儿都没存 (下一轮重判), 不给指路
               f"{'' if public_log() else sorted(cf_hold)[:10]}")
        logger.error("【content_format 恢复没读到库】%s", msg)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::error title=content_format 恢复没读到库 ({mapping['project_id']})::{msg}", flush=True)

    # ── 绊线: 没认的「维护评论」落在指标型爆款上、扣掉行数又不过线 (11-26, 见 undeclared_ticket_on_positive) ──
    tripped = undeclared_ticket_on_positive(mapping, pending_notes)
    if tripped:
        stats["undeclared_ticket_on_positive"] = len(tripped)
        stats["errors"] += len(tripped)
        msg = (f"{mapping['project_id']}: 这张表没声明「{'、'.join(_CM_TICKET_DECLARED_ONLY)}」(引擎不当铺评工单列认), "
               f"可它在 {len(tripped)} 篇 爆/大爆 上有值, 扣掉这一格的行数评论数不过爆线 —— 认了就该挡, 现在没挡、会进书架 / "
               f"通道 1 / L2 正例: "
               # 公开日志不打 note_id; dry-run 一行不写, 库里查不到这几篇 (同上面「稿件 ID 格不是 UUID」), 只能本地跑
               + (("名单公开日志不打; dry-run 没写库, 本地跑 --dry-run 看" if args.dry_run
                   else f"名单公开日志不打 —— 库里 tier 是 爆 / 大爆、raw_extra (或 raw_extra._undeclared) 里"
                        f"「{'、'.join(_CM_TICKET_DECLARED_ONLY)}」有值的篇私下查")
                  if public_log() else f"{tripped[:10]}")
               + f"。工程在这张表的 mapping 里声明这一列(运营不用做什么), "
               f"先看值, 再在 check_comment_maintained.py ⑯ 开头给这张表加一条钉(同TUGE / BJS)")
        logger.error("【未声明的铺评列落在爆款上】%s", msg)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::error title=未声明的铺评列落在爆款上 ({mapping['project_id']})::{msg}", flush=True)

    # ── 老帖的发布时间被往后挪 (12-09): 留库里的值, 同一轮的指标快照按库里的值算档。只在 upsert 之前改这一轮要写的 ──
    pt = plan_publish_time_hold(sb, mapping["project_id"], pending_notes, dry_run=args.dry_run)
    pt_hold = apply_publish_time_hold(pending_notes, pending_metrics, pt)
    if pt["held"]:
        # 只告警, 不红: 运营那边可能一直要这个日期 (每晚都会再挡一次); 公开日志只打项目代号和篇数, 名单在库里
        stats["publish_time_held"] = len(pt["held"])
        stats["publish_time_held_link_changed"] = len(pt["link_changed"])
        stats["publish_time_held_future"] = len(pt["future"])
        stats["publish_time_held_long"] = len(pt["long"])
        msg = (f"发布时间往后挪，留库里的值：{mapping['project_id']} {len(pt['held'])}"
               f"（其中换了链接 {len(pt['link_changed'])}、改成未来日期 {len(pt['future'])}）。"
               f"飞书把这几篇的发布时间往后挪了 {PUBLISH_TIME_HOLD_MIN_DAYS} 天以上 (或挪到了未来), 库里在新的发布时间之前就有"
               f"指标不全是 0 的快照, 现在挂的帖子 ID 又不是新日期前后建的 (认不出也算: 拿不准不挪)。这一轮不写它们的 publish_time, "
               f"指标快照按库里的发布时间算档, 别的列照写。真是重发的新帖: 帖子 ID 写进来那一晚 (带笔记 ID 的长链接贴进链接列, "
               f"或巡查把新帖的「作品ID」写进来) 照常写; 同一条帖就把飞书的发布时间改回去。"
               + (f"名单公开日志不打 —— 库里 raw_extra ? '{_PT_HELD_KEY}' 的篇私下查 (值是飞书现在写的发布时间)" if public_log()
                  else "、".join(f"{nid}(库里 {str(pt['held'][nid])[:16]} · 飞书 {str(pt['incoming'].get(nid))[:16]})"
                                for nid in sorted(pt["held"])[:10])))
        logger.warning("【发布时间往后挪】%s", msg)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=发布时间往后挪、留库里的值 ({mapping['project_id']})::{msg}", flush=True)
    if pt["long"]:
        # 每晚重判、每晚都留, 天天一样的那一行没人看: 新日期过去 ≥3 天还在留的单列一行 (只告警)
        msg = (f"发布时间留了 {_HELD_LONG_DAYS} 天以上：{mapping['project_id']} {len(pt['long'])}。"
               f"飞书的新发布时间已经过去 {_HELD_LONG_DAYS} 天以上, 帖子 ID 还是认不出是新帖, 每晚都在留库里的值。"
               f"真是重发的: 让运营把带笔记 ID 的长链接贴进链接列 (或等巡查写进「作品ID」); 不是重发: 把飞书的发布时间改回去。"
               + ("" if public_log() else f" {sorted(pt['long'])[:10]}"))
        logger.warning("【发布时间留了很久】%s", msg)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=发布时间留了 {_HELD_LONG_DAYS} 天以上 ({mapping['project_id']})::{msg}", flush=True)
    if pt["unverified"]:
        # 读库 / 读快照失败: 那几批先留库里的值 (不在不确定的时候挪发布时间)。只告警不红, 同上面对账前置检查读库失败;
        # 篇数单独记在 Done 行 publish_time_hold_unverified, 天天有就得有人去查库
        stats["publish_time_hold_unverified"] = len(pt["unverified"])
        no_stored = sum(1 for v in pt["unverified"].values() if v is None)
        msg = (f"{mapping['project_id']}: 发布时间往后挪的闸这一轮没查成 (上面一行 warning 是原因), "
               f"{len(pt['unverified'])} 篇先留库里的发布时间 (库里的值也没读到的 {no_stored} 篇: 这一轮新插进去的新篇照写指标快照, "
               f"别的这一晚不写, 条数见 Done 行 metrics_dropped_pt_unknown), 别的列照写; 下一轮读得到就照常判。"
               f"{'' if public_log() else sorted(pt['unverified'])[:10]}")
        logger.warning("【发布时间往后挪的闸没查成】%s", msg)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=发布时间往后挪的闸没查成 ({mapping['project_id']})::{msg}", flush=True)
    if pt["newer_post"]:
        # 日期往后挪, 可现在挂的帖 ID 是新日期前后才建的 (重发): 照常写, 只记个数
        stats["publish_time_newer_post"] = len(pt["newer_post"])
        logger.info("发布时间往后挪、帖子 ID 是新的 (重发), 照常写：%s %d%s", mapping["project_id"], len(pt["newer_post"]),
                    "" if public_log() else f" {sorted(pt['newer_post'])[:10]}")
    note_hold = dict(cf_hold)
    for nid, cols in pt_hold.items():
        note_hold[nid] = note_hold.get(nid, frozenset()) | cols

    # ── 内容层 (D-140): 库里有 notes.content_layer 才写; 没有 (v1_24 还没跑) 整列拿掉, 别的照旧 (prepare_content_layer)。
    prepare_content_layer(sb, pending_notes)

    failed_accounts = ensure_accounts_batch(sb, account_platforms, dry_run=args.dry_run)
    inserted_new: set[str] = set()
    written_ids = upsert_notes_batch(sb, pending_notes, dry_run=args.dry_run, hold=note_hold, inserted=inserted_new)
    # 发布时间的闸读不到库里的值的篇: 这一轮真插进去的新篇 (插的就是飞书的日期, 档是对的) 指标快照照写; 别的这一晚不写, 计数
    pt_back = [m for m in pt["unknown_metrics"] if m.get("note_id") in inserted_new]
    pending_metrics.extend(pt_back)
    stats["metrics_dropped_pt_unknown"] = len(pt["unknown_metrics"]) - len(pt_back)
    if stats["metrics_dropped_pt_unknown"]:
        logger.warning("【发布时间往后挪的闸没查成】%s: %d 条指标快照这一晚不写 (库里的发布时间读不到, 不知道该算哪一档; "
                       "新篇照写了 %d 条)", mapping["project_id"], stats["metrics_dropped_pt_unknown"], len(pt_back))
    # Only write metrics for notes that actually landed — a metric whose note
    # failed to upsert would violate the metric_snapshots.note_id FK (see
    # upsert_metrics_batch). In dry-run written_ids holds all ids, so nothing
    # is filtered.
    metrics_written, failed_metrics = upsert_metrics_batch(
        sb, pending_metrics, written_note_ids=written_ids, dry_run=args.dry_run)
    stats["upserted"] = len(written_ids)
    stats["errors"] += len(pending_notes) - len(written_ids)

    # ⚠️ 指标和账号的失败**必须计进 errors**(跨库审计 COR-008)。
    # 原来 errors 只累加 note 的失败数, 于是"指标一条都没写进去"这件事既不
    # 影响 exit code、也不出现在 Done 那行里 —— daily-sync 的聚合闸看到的是
    # 绿的。而指标丢了是**不可恢复**的: 快照的时间窗过去就过去了。
    stats["metrics_written"] = metrics_written
    stats["metrics_failed"] = len(failed_metrics)
    stats["accounts_failed"] = len(failed_accounts)
    stats["errors"] += len(failed_metrics) + len(failed_accounts)
    # 因为 note 没落库而被主动跳过的那些指标**单独记**, 不计进 errors ——
    # 它们的 note 已经计过一次了, 再算一次就是双重计数。
    stats["metrics_skipped_fk"] = (
        len(pending_metrics) - metrics_written - len(failed_metrics)
    )

    # ── 兜底能力自检: 这张表产不出要害字段(D-056)──────────────────────────
    #
    # ⚠️ 位置是有讲究的: 这段**必须在 `records_all_ok` / `full_scan` 算完之后**。
    #    它计错(红), 但**不**拦 last_seen 盖戳、**不**拦对账 —— 因为"这张表没有阅读量"
    #    跟"这一轮扫得完不完整"是两件无关的事。放到前面去的话, LNKT 会从此永久停对账
    #    (SPX 已经因为别的原因 11 天没对过账了, 再添一个只会让孤儿行更早失控)。
    # ⚠️ 且**不走 _count_quarantined / known_backlog**(owner 2026-09-11: "直接红, 不给认领")。
    #    D-053 那条"认领转黄"是给【个别行有问题】用的; 整列产不出不是待办, 是这张表白同步了,
    #    认领它等于把"这个项目在看板上不存在"这件事按成黄的然后没人再看。
    # 前提三条(缺一就跳过, 不然是误报): 这一轮真有行落下来 / 没被 --limit 截断 / 没有抓取失败的表。
    guard_ran = bool(pending_notes) and not truncated_by_limit and not fetch_failed
    missing_caps = _detect_missing_capabilities(
        pending_notes, mapping.get("platform")) if guard_ran else []
    # D-056 续(owner 2026-09-17, 按「2」): 表【结构上】产不出的要害字段, 可以在 mapping 的
    # capabilities_absent 里【带理由】声明 —— 声明过的只降为醒目告警(每轮都喊), 没声明的照旧红。
    # 这不是认领: 认领是"这批行有问题、先记着"(逐行, D-053); 豁免是"这张表没有这一列, 理由写在
    # mapping 里供人审"(逐列, 进 PR)。TGV 这种 6 月接的早期表没有曝光/阅读/方向列, 6/8 之后
    # 第一次手动同步(run #171, 2026-09-17)就被判红 —— 数据全对, 红的是一件谁也改不好的事。
    # 豁免会自动过期: 声明为产不出的字段这一轮真有值了 → 红, 让人把声明删掉; 声明留着 = 它以后
    # 再整列消失也没人知道, 那等于把 D-056 又关掉了。
    checked = {c for c, _ in _REQUIRED_CAPABILITIES} - _CAPABILITY_NOT_ON_PLATFORM.get(
        mapping.get("platform") or "", frozenset())
    exempt_hits = [(c, lab) for c, lab in missing_caps if c in capabilities_absent]
    missing_caps = [(c, lab) for c, lab in missing_caps if c not in capabilities_absent]
    stale = [c for c in capabilities_absent
             if guard_ran and c in checked and c not in {m for m, _ in exempt_hits}]
    if exempt_hits:
        stats["missing_capabilities_exempt"] = [c for c, _ in exempt_hits]
        for c, lab in exempt_hits:
            logger.warning(
                "【要害字段缺失·已声明豁免】%s: %s(%s) 这一轮整列空 —— 理由: %s。"
                "豁免不等于修好; 表里一旦有了这列, 删掉 capabilities_absent 里的声明。",
                mapping["project_id"], lab, c, capabilities_absent[c])
    if stale:
        stats["stale_capability_exemptions"] = stale
        stats["errors"] += len(stale)
        logger.error(
            "【豁免已过期】%s: capabilities_absent 声明为产不出的 %s 这一轮有值了 —— "
            "删掉声明, 让 D-056 重新盯它(声明留着 = 它以后再整列消失也没人知道)。",
            mapping["project_id"], "、".join(stale))
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::error title=要害字段豁免已过期 ({mapping['project_id']})::"
                  f"{'、'.join(stale)} 有值了, 删掉 capabilities_absent 里的声明", flush=True)
    if missing_caps:
        stats["missing_capabilities"] = [c for c, _ in missing_caps]
        stats["errors"] += len(missing_caps)
        msg = (
            f"{mapping['project_id']}: 这一轮 {len(pending_notes)} 行, "
            f"下面这些字段【一条都没有值】—— "
            f"{'、'.join(f'{lab}({col})' for col, lab in missing_caps)}。"
            f"这些字段是库里拿来**算**的(爆款率/曝光/互动看板全靠它们), 整列空 = 这个项目"
            f"在看板上等于不存在, 同步跑绿了也没意义。"
            f"去飞书查表: ①表里根本没这列 → 让运营加列并回填历史; "
            f"②表里有列但 mapping 没纳入/名字对不上 → 改 field_mapping 的键。"
            f"此项**不提供「已知待办」认领**(D-056), 改好之前每晚都红。"
        )
        logger.error("【这张表产不出要害字段】%s", msg)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::error title=要害字段整列为空 ({mapping['project_id']})::{msg}",
                  flush=True)

    # Roll up project-level date range from the freshly synced notes. The yaml
    # placeholders (auto_from_publish_time_min/max) aren't DATE-castable, so
    # this is the only path that keeps projects.start_date/end_date honest.
    if not args.dry_run:
        try:
            update_project_date_range(sb, mapping["project_id"])
        except Exception as exc:
            logger.warning("update_project_date_range failed for %s: %s",
                           mapping["project_id"], exc_for_log(exc))

    # ── 对账: 这次完整扫描没见到的 note(审计 COR-011)────────────────────
    #
    # **只报告, 不删除, 不改状态。** 理由见 schemas/notes_v1_9 的文件头 ——
    # 简单说: notes 有六张表 ON DELETE CASCADE, 另有 synced_to_ssll_at 标着
    # 已经推到三生六部(**另一个数据库**, 没有外键)的行。删错的方向不可逆,
    # 而"没看见"本身有好几种无害的原因。所以这里只把它从"完全看不见"变成
    # "看得见", 删不删是产品判断。
    # ⚠️ 写入侧也得全须全尾才配对账。上面 `stats["errors"] += len(pending_notes)
    #    - len(written_ids)` 刚把 note upsert 的失败计进去 —— 那些 note 在飞书里
    #    还在, 只是这次没写成, 于是没盖上本次的戳。拿它们去对账会被报成"消失了",
    #    而真相是"这次没写进去"。stamping 那一步算不到这个(戳是写入 payload 的
    #    一部分, 必须先盖后写), 所以在这里再挡一次。(codex review)
    writes_all_ok = len(written_ids) == len(pending_notes)
    if full_scan and not writes_all_ok:
        logger.warning(
            "本次是完整扫描, 但 %d/%d 条 note 没写成功 —— **跳过对账**。"
            "没写成的那几条不会带本次 run_id, 拿它们比会被报成「消失了」。",
            len(pending_notes) - len(written_ids), len(pending_notes),
        )

    # ⚠️ 指标 / 账号没写成【不】挡这里 (D-153): 「这一轮在飞书里见到了哪些篇」只要 note 写全了就成立,
    #    指标丢了是另一件事 —— 它已经计进 errors (COR-008)、这一轮照样红, 这里只把数字再报一遍。
    if failed_metrics or failed_accounts:
        logger.warning(
            "指标 %d 条 / 账号 %d 个没写成 (已计进 errors, 本轮会红) —— 不影响「这一轮见到了哪些篇」的判断, "
            "盖戳、账本、对账照常。", len(failed_metrics), len(failed_accounts))

    # 整轮账本 (v1.25) 多一条: 带 --limit 的一轮哪怕没截断也不提交 (手动小范围跑不该刷新全项目的快照)。
    vanished: list[dict[str, Any]] = []
    if full_scan and writes_all_ok:
        if ledger == LEDGER_READY and not args.limit:
            completed = False
            try:
                # Preserve observations of failed NEW rows too. A concurrent older
                # scan may create one after the D-058 existence probe; omitting it
                # would falsely declare a row we actually saw absent.
                complete_sync_run(sb, run_id, set(written_ids),
                                  {make_note_id(mapping["project_id"], rid) for rid in failed_record_ids})
                completed = True
                stats["scan_completed"] = 1
            except Exception as exc:
                if public_log():    # 这次调用带着整份 note_id 名单; 公开日志只打类名 + code, 不打 traceback
                    logger.error("整轮账本提交失败 (快照没有前进, 本轮不对账): %s", brief_exc(exc))
                else:
                    logger.exception("整轮账本提交失败 (快照没有前进, 本轮不对账): %s", exc)
                stats["errors"] += 1
            if completed:
                try:
                    # 账本提交之后, 日志里的对账和下游三条路读的是同一张视图 (v1.25 版 v_notes_vanished)。
                    # 从没被整轮扫描见过的篇不在视图里 —— 它们是「还不知道」, 不是「消失了」。
                    vanished = fetch_all_pages(
                        sb.schema("truth_vault").table("v_notes_vanished")
                        .select("note_id, tier, last_seen_at, last_seen_run_id, "
                                "synced_to_ssll_at, synced_to_aw_at, essence_annotated_at")
                        .eq("project_id", mapping["project_id"]),
                        order_by="note_id",
                    )
                except Exception as exc:
                    if public_log():
                        logger.error("对账查询失败 (账本已提交, 只是这一轮没报出名单): %s", brief_exc(exc))
                    else:
                        logger.exception("对账查询失败 (账本已提交, 只是这一轮没报出名单): %s", exc)
                    stats["errors"] += 1
                    vanished = []
                stats["reconcile_vanished"] = len(vanished)
        elif ledger == LEDGER_READY:
            logger.info("这一轮带了 --limit: 不提交整轮账本、不对账 (scan_completed=0)。")
        elif ledger == LEDGER_ERROR:
            logger.warning("整轮账本这一轮没登记上 (见上面的报错): 不提交、不对账, scan_completed=0。")
        else:
            # ── 账本还没建 (v1_25 没跑): 以下是 v1.25 之前的对账, 一字不改 ──────────
            try:
                # ⚠️ 判据是 `IS DISTINCT FROM`, 不是 `<>`。
                #
                #    PostgREST 的 .neq() 直译成 SQL 的 `<>`, 而 `NULL <> 'x'` 的结果
                #    是 **unknown**, WHERE 会把它滤掉。于是 last_seen_run_id 为 NULL
                #    的老行(本列上线前就在库里的)**永远进不了 missing**, never_seen
                #    恒为空 —— 而"还没经历过完整同步"和"消失了"必须分开, 正是
                #    schemas/notes_v1_9 文件头写的这个功能的一半。真库上实测:
                #        WHERE last_seen_run_id <> 'run-1'            → 只有 stale
                #        WHERE last_seen_run_id IS DISTINCT FROM 'run-1' → legacy + stale
                #    (codex review)
                #
                #    PostgREST 没有 IS DISTINCT FROM 的直接算子, 用 or() 展开成
                #    「不等于它」或「是 NULL」—— 语义等价。
                missing = fetch_all_pages(
                    sb.schema("truth_vault").table("notes")
                    .select("note_id, title, tier, last_seen_at, last_seen_run_id, "
                            "synced_to_ssll_at, synced_to_aw_at, essence_annotated_at")
                    .eq("project_id", mapping["project_id"])
                    .or_(f"last_seen_run_id.neq.{run_id},last_seen_run_id.is.null"),
                    order_by="note_id",
                )
            except Exception as exc:
                logger.warning("对账查询失败(不影响本次同步): %s", exc_for_log(exc))
                missing = []

            # ── 排掉**并发的另一次完整同步**盖的戳 ────────────────────────────
            #
            # 运维在同项目上手动再起一次同步(或 cron 撞上手动跑)时: B 在 A 的
            # 「写完 → 查对账」这个窗口里, 把每一行的 run_id 都覆盖成自己的。A 随后
            # 一查, 全库都 `!= A.run_id` —— **整个项目被报成消失了**, 而两次扫描其实
            # 都是完整的。(codex review)
            #
            # 判据仍以 run_id 为主(精确相等, 不依赖时钟), 时间只用来做这一件事:
            # 一行的 last_seen_at 不早于**我开跑的时刻**, 说明有另一次同步在我这轮
            # 期间见过它 —— 那它就不是"没见到"。别人见过和我见过, 对"这条还在不在
            # 源里"这个问题是等价证据。
            #
            # ⚠️ 残留: 两个容器的时钟偏差大到超过一次同步的时长时, 这层排除会失效
            #    (退化回原来的误报)。真要根治得给项目加一把互斥锁 —— 那是独立一件事
            #    (要新表 + 抢锁/释放/超时回收), 而这里先把已知会发生的那个窗口关掉。
            concurrent = [r for r in missing
                          if r.get("last_seen_at") and r["last_seen_at"] >= run_started_at]
            if concurrent:
                logger.warning(
                    "对账: %d 条带着**比本次开跑更新**的 last_seen —— 多半是同项目上"
                    "有另一次同步在并行跑。这些不算「没见到」, 已从对账里排除。",
                    len(concurrent))
                _conc = {r["note_id"] for r in concurrent}
                missing = [r for r in missing if r["note_id"] not in _conc]

            # 从来没经历过完整同步的行(本列上线前就在库里)**不是**候选 ——
            # 把这两者混在一起, 迁移当天的报告会把全库都列出来, 然后没人再看它。
            never_seen = [r for r in missing if not r.get("last_seen_run_id")]
            vanished = [r for r in missing if r.get("last_seen_run_id")]

            stats["reconcile_never_seen"] = len(never_seen)
            stats["reconcile_vanished"] = len(vanished)
            if never_seen:
                logger.info(
                    "对账: %d 条还没经历过完整同步(last_seen_run_id 为空) —— "
                    "**不是**消失, 下次完整同步就会盖上戳。",
                    len(never_seen),
                )

        if vanished:
            # 下游影响面一起报出来: 一条只躺在 TV 里的孤儿, 和一条已经被推去
            # 三生六部当参考样本、或者已经生成过 lesson 的孤儿, 处理起来完全
            # 是两件事。
            #
            # ⚠️ note 上那三个时间戳**数不全**下游。经验卡
            #    (flywheel_lesson_annotations)是 curate_flywheel_lessons.py 独立
            #    建的, 不回写 note 上的任何一列, 而它的 note_id 是 ON DELETE
            #    CASCADE(schemas/notes_v1_4:29-30) —— 删掉这条 note 就会连带删掉
            #    一张**馆员正在借阅**的卡, 而影响面报告会说"这条没有下游产物"。
            #    (codex review)
            card_owners: set[str] = set()
            try:
                card_owners = {
                    r["note_id"] for r in fetch_all_pages(
                        sb.schema("truth_vault").table("flywheel_lesson_annotations")
                        .select("note_id")
                        .in_("note_id", [r["note_id"] for r in vanished][:200]),
                        order_by="note_id",
                    )
                }
            except Exception as exc:
                # 查不到就**说出来**, 不要让影响面数字看起来是完整的。
                logger.warning("经验卡影响面查询失败, 下面的下游计数不含经验卡: %s", exc_for_log(exc))
                card_owners = set()

            downstream = [
                r for r in vanished
                if r.get("synced_to_ssll_at") or r.get("synced_to_aw_at")
                or r.get("essence_annotated_at") or r["note_id"] in card_owners
            ]
            logger.warning(
                "对账: %d 条 note 在本次**完整**同步里没出现(飞书那边删了/移走了/"
                "改了 record_id)。**未删除**, 仅报告。其中 %d 条已有下游产物"
                "(ssll 参考样本 / autowriter 正例 / 精华标注 / 飞轮经验卡 %d 条),"
                "清理时要先撤下游。样例: %s",
                len(vanished), len(downstream), len(card_owners),
                # 公开日志不打 note_id: 名单就是 v_notes_vanished 这个项目的行
                (f"名单在库里: truth_vault.v_notes_vanished (project_id={mapping['project_id']}), 私下查" if public_log()
                 else [f"{r['note_id']}(tier={r.get('tier')})" for r in vanished[:10]]),
            )

    if body_kept_ids:
        # D-144: 正文留了库里那份 = 飞书那格被清空了。不算错, 但得看得见: 运营是手滑还是帖子下架, 这里分不出来。
        # 公开日志不打 record_id; 这几篇在库里 raw_extra 带 _content_kept_from_db (旗子读不到库时不写, 这个键每篇都写)
        msg = (f"{mapping['project_id']}: {len(body_kept_ids)} 篇已入库的笔记在飞书里正文空了, 正文留库里那份、"
               f"指标照常刷新(data_quality_flags.content_cleared_in_feishu)。是误删就让运营补回去, 是下架就改状态: "
               + ("名单在库里: truth_vault.notes 里 raw_extra ? '_content_kept_from_db' 的篇, 私下查" if public_log()
                  else f"{body_kept_ids[:10]}"))
        logger.warning(msg)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=飞书正文被清空 ({mapping['project_id']})::{msg}", flush=True)
    if stats["empty_placeholder"]:
        logger.info(
            "跳过 %d 行空占位/评论碎片行(无正文、无账号/指标/链接等实质信号; 已 quarantine 留档, 未逐条告警)",
            stats["empty_placeholder"],
        )
    if undeclared_seen:
        # 待处理清单: 行都进来了, 只是这些列的值先躺在 raw_extra["_undeclared"] 里。
        # 打成注解是为了它【看得见】—— 不然"攒着等大更新"就变成"攒着没人记得"。
        # 没声明的列名来自客户的表, 公开日志不打: 列名在库里 raw_extra._undeclared 的键, 或本地跑 preflight_mapping.py
        names = ("列名公开日志不打: 库里 truth_vault.notes.raw_extra->'_undeclared' 的键私下查, 或本地跑 preflight_mapping.py"
                 if public_log() else f"{sorted(undeclared_seen)}")
        msg = (f"{mapping['project_id']}: 运营新加了 {len(undeclared_seen)} 个未声明列, "
               f"值已收进 raw_extra._undeclared, 行照常入库({stats['undeclared_absorbed']} 行受影响): "
               f"{names}。"
               f"要用哪几列就写进 mapping, 不用就一直放着 —— 但别让它一直没人看(D-055)。")
        logger.warning(msg)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=新增未声明列 ({mapping['project_id']})::{msg}", flush=True)
    if stats["known_backlog"]:
        # 「黄」得看得见, 否则就是把红压回去了(D-051 拒绝过那条路)。GitHub Actions
        # 的 job 只有红/绿, 所以用 ::warning 注解 —— 它出现在 run 摘要顶部, 点得进来。
        _still_blocking = "且其中有行在库里已有 note, 仍挡着 last_seen/对账" \
            if blocking_failures else "它们在库里没有对应 note, 已不再挡对账(D-058)"
        msg = (f"{mapping['project_id']}: {stats['known_backlog']} 条隔离行是【已知待办】"
               f"(人已在隔离表认领), 本轮不计错。它们**仍未入库**, {_still_blocking} —— "
               f"要么补数据要么改口径, 别让它一直挂着。")
        logger.warning(msg)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=已知待办隔离 ({mapping['project_id']})::{msg}", flush=True)
    # 审计 B-15: 隔离表只写不读、首见冻结 —— "今晚又冒了一次"的老隔离以前和新隔离分不开。
    # 这里只报数 (::notice, 不红): 老的又冒 = 没人认领也没修; 认领过的 (known_backlog) 另有上面那条。
    seen_again = stats["quarantine_seen_again"] - min(stats["quarantine_seen_again"], stats["known_backlog"])
    if seen_again > 0 and os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::notice title=老隔离又冒了 ({mapping['project_id']})::{seen_again} 条隔离行不是今晚新出现的, "
              f"也没人在隔离表认领 (status 还是 pending) —— 它们每晚都在, 去 undeclared_fields_quarantine 看 reason: "
              f"要么补数据, 要么把 status 改成 reviewed/rejected 让它进已知待办。本轮新隔离 {stats['quarantine_new']} 条。",
              flush=True)
    logger.info("Done: %s", json.dumps(stats, ensure_ascii=False))
    return 0 if stats["errors"] == 0 else 1


if __name__ == "__main__":
    install_public_excepthook()   # 没接住的异常 (隔离表 / 建项目那一行写失败) 公开日志只打类名 + code, 退出码照旧 1
    sys.exit(main())
