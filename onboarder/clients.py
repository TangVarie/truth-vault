"""onboarder/clients.py — 自包含的飞书(REST)+ Supabase 客户端。

飞书客户端和 scripts/sync_feishu_notes_to_truth_vault.py 的 FeishuClient 走同一套 open.feishu.cn
Bitable REST + tenant_access_token 缓存; 出错怎么报、重不重试是从 sync 的 FeishuAPIError 那一层抄过来的
(TV#313, D-150「11-26 补」, OPEN-ITEMS I-42 ④): 先读飞书回包的 code / msg 再定重不重试, 报错只写
「飞书 <op> 第 N 页失败: HTTP … · code=… · msg=… · 共试 N 次 · log_id=…」, 不带 URL / app_token /
page_token / view_id / 知识库节点 token。scripts/check_sync_runs.py 的 check_onboarder_feishu_client 把这份的
码表、报错格式和重试行为钉在 sync 那份上 —— 改 sync 的重试规矩要在这里照抄一遍, 不然那一步红。
比 sync 多掩两样(sync 那份没有, 见 _feishu_scrub): 读知识库节点时请求里的节点 token、飞书 msg 里夹带的网址;
换 token 失败也报 FeishuAPIError(auth), 不再带 AUTH_URL, msg 里的 app_secret 和 app_id 掩掉。

刻意不 import 同步脚本 —— 与 librarian/ 同样的 deploy 独立性取舍(便于在 CI / Railway 单独跑);
只按文件路径载入 scripts/secret_mask.py(只用标准库, 同 batch.py)。只读。
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Iterator

try:
    import relay_failover  # repo root, stdlib only (same home and reason as service_auth.py)
except ImportError:        # run as a script: sys.path[0] is the script's dir, the repo root is not on sys.path
    sys.path.append(str(Path(__file__).resolve().parents[1]))
    import relay_failover  # noqa: E402


def _load_mask_secrets():
    """取 scripts/secret_mask.py 的 mask_secrets(同 batch.py 的载入法: 按文件路径, 不往 sys.path 里塞 scripts/)。
    文件不在就在 import 时抛: Railway 上起不来、healthcheck 不过、留着上一版, 不会带着不打码的报错上线。"""
    path = Path(__file__).resolve().parent.parent / "scripts" / "secret_mask.py"
    spec = importlib.util.spec_from_file_location("tv_secret_mask", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.mask_secrets


mask_secrets = _load_mask_secrets()


# ── 飞书接口出错怎么报、重不重试(抄自 sync :100-208, TV#313) ─────────────────────────────────────────
# 码表、等待上限、msg 长度、log_id 形状和 sync 逐字相同(check_sync_runs.py O0 钉着)。来历见 sync 那段注释:
#   · 1254607 / 1254036(HTTP 400)、1255040(HTTP 504)、1254002(HTTP 200, 笼统的 Fail, 12-22 加): 飞书文档说等一会儿重试;
#   · 频控: HTTP 429 + 99991400(老接口回 HTTP 400), 回包头 x-ogw-ratelimit-reset 是还要等几秒; 1254290(HTTP 200 + code);
#   · 99991663 / 99991664 token 失效: 同 401, 刷一次 token;
#   · _FEISHU_NEVER_RETRY_CODES 重试也一样错, 立刻报; 别的 HTTP 400 同一个 page_token 只再试一次, 等 3 秒。
_FEISHU_TOKEN_CODES = frozenset({99991663, 99991664})
_FEISHU_RATE_CODES = frozenset({99991400, 1254290})
_FEISHU_TRANSIENT_CODES = frozenset({1254607, 1254036, 1255040, 1254002})
_FEISHU_NEVER_RETRY_CODES = frozenset({
    1254003, 1254004, 1254005, 1254011, 1254016, 1254018, 1254024, 1254030, 1254040, 1254041, 1254042,
    1254045, 1254301, 1254302, 1254303, 91402, 99991401, 99991661, 99991672, 99992402,
})
_RETRY_WAIT_CAP_S = 10
_HTTP400_MIN_WAIT_S = 3
_FEISHU_MSG_MAX = 200
_FEISHU_LOGID_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")
_FEISHU_APP_SEG_RE = re.compile(r"/apps/([^/?#]+)")
# onboarder 多掩的: 飞书 msg 里夹带的网址(权限类报错会附一条带 app_id 的申请权限链接), 有没有 scheme 都算, 只剩
# /open-apis/… 路径的也算; 不分大小写。没写 scheme 的只认飞书 / Lark 的域名(同 links.py 的 _FEISHU_HOSTS / _LARK_HOSTS)。
_FEISHU_URL_RE = re.compile(
    r"(?i)(?:https?://|(?:[a-z0-9-]+\.)*(?:feishu\.cn|feishu\.net|larksuite\.com|larkoffice\.com)\b|/open-apis/)\S*")


class FeishuAPIError(RuntimeError):
    """飞书接口一次请求失败了(重试过的也算在里面)。和 sync 的 FeishuAPIError 同一个报错格式(O0 钉着)。

    str() 只有 状态码 · code · msg · 第几页 · 共试几次 · log_id, 不带 URL / app_token / page_token / view_id;
    网络错只写异常类名(requests 的异常文本里有整条 URL)。继承 RuntimeError: core / app 原来的
    except Exception 照常接得住, app 照旧回 500。"""

    def __init__(self, op: str, *, status: int | None = None, code: int | None = None, msg: str = "",
                 page: int | None = None, attempts: int | None = 1, log_id: str | None = None, net: str | None = None):
        self.op, self.status, self.code, self.msg = op, status, code, msg
        self.page, self.attempts, self.log_id, self.net = page, attempts, log_id, net
        where = f"飞书 {op}" + (f" 第 {page} 页" if page else "")
        what = f"网络 {net}" if net else f"HTTP {status} · code={code if code is not None else '?'} · msg={msg}"
        tail = (f" · 共试 {attempts} 次" if attempts else "") + (f" · log_id={log_id}" if log_id and not net else "")
        super().__init__(f"{where}失败: {what}{tail}")


def _feishu_page(data: dict, op: str, page: int) -> tuple[list, bool, str | None]:
    """code == 0 的回包拆成 (items, has_more, 下一页的 page_token)。形状不对就抛 FeishuAPIError(HTTP 200 · code=0), 不当空页。
    items 是 null 或没有: 只在 has_more 为假时当空页; has_more 为真却没有 items 或 page_token → 报。(同 sync)"""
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
    """飞书回的 msg 里可能带着请求里的标识: 先 mask_secrets, 再把 URL 里 /apps/<app_token> 那一段、page_token、
    view_id 换成 <redacted>。截断要在这之后(先截再掩, 截了一半的密钥就认不出来了)。(同 sync)

    比 sync 多两样: params 里的 token / app_id(读知识库节点 get_node 时 token 就是节点 token, sync 不读知识库;
    换 token 时 _ensure_token 拿 token 传 app_secret、app_id 传应用 id, 这两个只在那一次的 params 里), 和 msg 里
    夹带的网址(换成 <url>)。"""
    text = mask_secrets(text)
    m = _FEISHU_APP_SEG_RE.search(url or "")
    for tok in ((m.group(1) if m else None), params.get("page_token"), params.get("view_id"), params.get("token"),
                params.get("app_id")):
        if isinstance(tok, str) and tok:
            text = text.replace(tok, "<redacted>")
    return _FEISHU_URL_RE.sub("<url>", text)


def _feishu_reply(r, url: str, params: dict) -> tuple[int | None, str, dict | None, str | None]:
    """(code, msg, 回包 dict, log_id)。回包不是 JSON 对象 → (None, '(非 JSON 回包)', None, …), 原文不往外回。(同 sync)"""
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
    """频控回包头 x-ogw-ratelimit-reset(还要等几秒); 没有 / 不是整数 → None。(同 sync)"""
    v = (getattr(r, "headers", None) or {}).get("x-ogw-ratelimit-reset")
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None


class FeishuClient:
    """Minimal Feishu Bitable read-only client。出错和重试同 sync 的 FeishuClient(TV#313), 见模块头。"""

    AUTH_URL = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    RECORDS_URL = (
        "https://open.feishu.cn/open-apis/bitable/v1/apps/"
        "{app_token}/tables/{table_id}/records"
    )
    FIELDS_URL = (
        "https://open.feishu.cn/open-apis/bitable/v1/apps/"
        "{app_token}/tables/{table_id}/fields"
    )
    TABLES_URL = "https://open.feishu.cn/open-apis/bitable/v1/apps/{app_token}/tables"
    WIKI_NODE_URL = "https://open.feishu.cn/open-apis/wiki/v2/spaces/get_node"

    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self._token: str | None = None
        self._expires_at: float = 0.0

    def _ensure_token(self) -> str:
        """拿 tenant_access_token(缓存到过期前 60 秒)。只试一次。

        和 sync 不同: sync 那份 D-235 起对超时 / 断线 / HTTP 5xx / 429 重试 3 次 (夜跑没人盯), 这里是接表时人点的一次请求,
        失败当场报; code 不是 0 时 sync 报 RuntimeError(code · msg), 这里报 FeishuAPIError("auth", HTTP · code · msg),
        不带网址, msg 里的 app_secret 和 app_id 也掩掉。"""
        import requests  # lazy

        if self._token and time.time() < self._expires_at - 60:
            return self._token
        try:
            r = requests.post(
                self.AUTH_URL,
                json={"app_id": self.app_id, "app_secret": self.app_secret},
                timeout=10,
            )
        except (requests.Timeout, requests.ConnectionError) as exc:
            raise FeishuAPIError("auth", attempts=None, net=type(exc).__name__) from None
        code, msg, data, log_id = _feishu_reply(r, self.AUTH_URL, {"token": self.app_secret, "app_id": self.app_id})
        token = (data or {}).get("tenant_access_token")
        if not (200 <= r.status_code < 300 and code == 0 and isinstance(token, str) and token):
            raise FeishuAPIError("auth", status=r.status_code, code=code, msg=msg, attempts=None,
                                 log_id=log_id) from None
        self._token = token
        exp = data.get("expire", 7200)
        self._expires_at = time.time() + (exp if isinstance(exp, (int, float)) and not isinstance(exp, bool) else 7200)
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

        抄自 sync 的 _get_with_retry(TV#313), 规矩一字不差:
          - 401 或 token 失效的 code → 刷一次 token 再试, 不占次数
          - 重试也一样错的 code(_FEISHU_NEVER_RETRY_CODES) → 立刻报
          - 429 或频控的 code → 等 x-ogw-ratelimit-reset 秒(没有这个头就 1 / 2 秒)
          - 5xx 或「等一会儿重试」的 code → 等 1 / 2 秒
          - 别的 HTTP 400(code 没见过 / 不是 JSON) → 同一个 page_token 只再试一次
          - 其余(403 / 404、HTTP 200 但 code 不认得) → 立刻报
          - 超时 / 断线 → 等 1 / 2 秒
          HTTP 400 的重试至少等 _HTTP400_MIN_WAIT_S 秒; 每次等的秒数夹在 1 ~ _RETRY_WAIT_CAP_S。最多 max_attempts 次。

        NOTE: 刷 token 时原地改 `headers`, 同一个 dict 跨页共用, 后面几页跟着用新 token。
        """
        import requests  # lazy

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

    def _paged(self, url: str, params: dict, op: str, *, pause: float = 0.0) -> Iterator[dict[str, Any]]:
        """按页 yield items。失败抛 FeishuAPIError(「飞书 <op> 第 N 页失败: …」); 同一个 page_token 重试这一页,
        不从第 1 页重来(前面几页已经 yield 出去了)。"""
        headers = {"Authorization": f"Bearer {self._ensure_token()}"}
        page = 0
        while True:
            page += 1
            data = self._get_with_retry(url, headers, params, op=op, page=page)
            items, more, next_token = _feishu_page(data, op, page)
            yield from items
            if not more:
                break
            params["page_token"] = next_token
            if pause:
                time.sleep(pause)

    def list_records(
        self, app_token: str, table_id: str, view_id: str | None = None, page_size: int = 100
    ) -> Iterator[dict[str, Any]]:
        """分页 yield 记录;每条至少含 record_id + fields(列名 → 值)。页与页之间歇 0.1 秒(同 sync)。"""
        url = self.RECORDS_URL.format(app_token=app_token, table_id=table_id)
        params: dict[str, Any] = {"page_size": page_size}
        if view_id:
            params["view_id"] = view_id
        yield from self._paged(url, params, "list_records", pause=0.1)

    def list_fields(self, app_token: str, table_id: str, page_size: int = 100) -> list[dict[str, Any]]:
        """列出表的所有字段(名称 + type + property,含单选/多选的 options)。"""
        url = self.FIELDS_URL.format(app_token=app_token, table_id=table_id)
        return list(self._paged(url, {"page_size": page_size}, "list_fields"))

    def list_tables(self, app_token: str, page_size: int = 100) -> list[dict[str, Any]]:
        """列出一个 base 下的所有数据表 [{table_id, name}]。

        用途只有一个:链接里省了 ``?table=`` 时把候选报出来让人选(见 core.resolve_table_ref)。
        """
        url = self.TABLES_URL.format(app_token=app_token)
        return list(self._paged(url, {"page_size": page_size}, "list_tables"))

    def resolve_wiki_node(self, node_token: str) -> str:
        """知识库节点 token → 它承载的 bitable 的 app_token(obj_token)。

        ⚠️ 这一步不能省。``/wiki/<token>`` 里的 token 是**节点** id, 不是 app_token;
        直接拿它当 app_token 调 bitable API 会得到一个跟"链接粘错了"长得一模一样的
        404/权限错。而运营从知识库里复制链接是常态 —— 挂在知识库下的多维表, 地址栏
        给的就是 /wiki/ 形态。

        失败抛 FeishuAPIError(「飞书 wiki get_node 失败: …」, 节点 token 掩成 <redacted>)。读不到节点多半是
        飞书 bot 没有该知识库节点的读权限: 应用权限里要有 wiki:wiki:readonly, 且要把 bot 加进这个知识库。
        这个报错一般不会被人看到: core._with_wiki_fallback 只在第一次取数失败后才来这里, 这里再失败就
        抛第一次取数那个错(那才是要看的), 所以权限提示写在这里、不写进报错。
        """
        headers = {"Authorization": f"Bearer {self._ensure_token()}"}
        data = self._get_with_retry(
            self.WIKI_NODE_URL, headers, {"token": node_token, "obj_type": "wiki"}, op="wiki get_node"
        )
        body = data.get("data")
        node = body.get("node") if isinstance(body, dict) else None
        if not isinstance(node, dict):
            # code=0 可回包形状不对: 同 _feishu_page, 报、不猜
            raise FeishuAPIError("wiki get_node", status=200, code=0, msg="回包没有 data.node", attempts=None) from None
        obj_type = node.get("obj_type")
        obj_token = node.get("obj_token")
        if obj_type != "bitable":
            # 不写节点 token(它就是链接里那一段); obj_type 是飞书回的, 同 msg 先掩再截
            shown = _feishu_scrub(str(obj_type), self.WIKI_NODE_URL, {"token": node_token})[:32]
            raise RuntimeError(
                f"这条 /wiki/ 链接指向的是 {shown!r}, 不是多维表(bitable)"
                " —— 链接指向的不是一张表。"
            )
        if not (isinstance(obj_token, str) and obj_token):
            raise FeishuAPIError("wiki get_node", status=200, code=0, msg="回包的 node 没有 obj_token",
                                 attempts=None) from None
        return obj_token


def feishu_from_env() -> FeishuClient:
    app_id = os.environ.get("FEISHU_APP_ID")
    app_secret = os.environ.get("FEISHU_APP_SECRET")
    if not app_id or not app_secret:
        raise RuntimeError("FEISHU_APP_ID and FEISHU_APP_SECRET must be set")
    return FeishuClient(app_id, app_secret)


def pull_columns_and_samples(
    app_token: str, table_id: str, sample_n: int = 30, view_id: str | None = None
) -> dict[str, Any]:
    """拉前 sample_n 行 → 返回 {columns: [...], rows: [{...}], n: int}。

    columns = 样本行里出现过的所有列名的并集(空列可能漏 —— scaffold 取舍;
    需要 100% 列可加 app_table_field.list 端点,见 docs/16 待办)。
    """
    fs = feishu_from_env()
    rows: list[dict] = []
    columns: list[str] = []
    seen: set[str] = set()
    for item in fs.list_records(app_token, table_id, view_id=view_id, page_size=min(sample_n, 100)):
        fields = item.get("fields", {}) or {}
        for col in fields:
            if col not in seen:
                seen.add(col)
                columns.append(col)
        rows.append({"record_id": item.get("record_id"), "fields": fields})
        if len(rows) >= sample_n:
            break
    return {"columns": columns, "rows": rows, "n": len(rows)}


def _cell_to_str(v: Any):
    """飞书单元格 → 稳定字符串(单选=str;多选=list;有的字段是 dict / list[dict])。"""
    if v is None:
        return None
    if isinstance(v, list):
        parts = [str(x.get("text") or x.get("name") or x) if isinstance(x, dict) else str(x) for x in v]
        return " / ".join(p for p in parts if p) or None
    if isinstance(v, dict):
        return str(v.get("text") or v.get("name") or v)
    s = str(v).strip()
    return s or None


def list_fields(app_token: str, table_id: str) -> list[dict[str, Any]]:
    """字段元数据 [{field_name, type, options}]。单选/多选字段的 options = 枚举列的【完整】取值。"""
    out: list[dict[str, Any]] = []
    for f in feishu_from_env().list_fields(app_token, table_id):
        opts = ((f.get("property") or {}).get("options")) or []
        out.append({
            "field_name": f.get("field_name"),
            "type": f.get("type"),
            "options": [o.get("name") for o in opts if isinstance(o, dict)],
        })
    return out


def list_tables(app_token: str) -> list[dict[str, Any]]:
    """一个 base 下的数据表清单 [{table_id, name}](模块级 helper,与 list_fields 对称)。"""
    return [
        {"table_id": t.get("table_id"), "name": t.get("name")}
        for t in feishu_from_env().list_tables(app_token)
    ]


def resolve_wiki_node(node_token: str) -> str:
    """知识库节点 token → bitable app_token(模块级 helper)。"""
    return feishu_from_env().resolve_wiki_node(node_token)


def distinct_values(app_token: str, table_id: str, columns: list[str], max_scan: int = 50000) -> dict[str, Any]:
    """对 columns 做【全表】扫描,返回每列完整 distinct 取值 + 计数(枚举型列取全集,别靠样本)。"""
    from collections import Counter

    fs = feishu_from_env()
    counters: dict[str, Counter] = {c: Counter() for c in columns}
    n = 0
    for item in fs.list_records(app_token, table_id, page_size=100):
        fields = item.get("fields", {}) or {}
        for c in columns:
            if c in fields:
                s = _cell_to_str(fields[c])
                if s is not None:
                    counters[c][s] += 1
        n += 1
        if n >= max_scan:
            break
    return {"scanned": n, "distinct": {c: counters[c].most_common() for c in columns}}


def get_supabase():
    """service_role Supabase client(镜像 librarian/clients.py;dry-run 导入 / agent_runs 记录用,可选)。"""
    from supabase import create_client  # lazy

    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set")
    return create_client(url, key)


# ── Anthropic(中转站)单次调用 —— 镜像 librarian/clients.call_anthropic ──────
# 走中转站(base_url)。默认**流式** —— 非流式会撞网关的 120s 读超时, 见 call_anthropic。
def parse_json(text: str):
    """剥掉 ``` 围栏再 json.loads;失败返回 None。"""
    t = (text or "").strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        if t.endswith("```"):
            t = t.rsplit("```", 1)[0]
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        return None


# 判成"值得重试"的 HTTP 状态。520/522/524 是 **Cloudflare 边缘**的错误(中转站挂在
# CF 后面), 不是 Anthropic 的:
#   524 = 源站在 CF 的**读**等待窗口内没回话(本仓实测这个中转站是 120s,
#         报错原文:"did not return a complete response within the 120-second
#         Proxy Read Timeout window")
#   522 = 连不上源站   ·   520 = 源站回了 CF 看不懂的东西
# 原来这三个都**不在**表里, 只是碰巧因为 CF 错误页里有 "timeout" 字样才被判成可重试
# —— 靠错误页文案兜底的判据, 换个网关就失效。显式列出来。
_TRANSIENT_STATUS = (429, 500, 502, 503, 504, 520, 522, 524, 529)

# 网关等不及的那几个 —— 重试**很少**有用:它不是抖动, 是"这次生成本来就超过了上限"。
_GATEWAY_TIMEOUT_STATUS = (504, 524)


def _consume(client, create_kwargs: dict, stream: bool) -> str:
    """一次传输: 流式 = 开流并读完 text_stream; 非流式 = create 再拼 text 块。备用中转站 (D-148) 下这就是一次
    "尝试单元" —— 主站中途断流时整段在备用站上重来, 不拼接半截。"""
    if stream:
        with client.messages.stream(**create_kwargs) as s:
            return "".join(s.text_stream)
    msg = client.messages.create(**create_kwargs)
    return "".join(b.text for b in msg.content if getattr(b, "type", None) == "text")


def _consume_primary_stream(client, create_kwargs: dict) -> str:
    """备用中转站 (D-148) 自动模式下【主站】的流式那一路。

    流开了之后读到一半卡住 / 断开, anthropic SDK 不包装 httpx 的异常 (实测 0.103.1: httpx.ReadTimeout /
    httpx.RemoteProtocolError 原样抛出), 共享核心 relay_failover 按类名认不出该切 (核心三仓逐字节相同, 不在这里改)
    —— 主站流卡住就既不切备用站、也不算熔断失败。所以只在这一路把 httpx 的传输层异常 (MRO 里有 TransportError) 换成
    内置 TimeoutError / ConnectionError: 核心见了一定切到备用站, 换出来的这个异常不会抛给调用方, 只以类名进日志。
    没配备用站 / 只走备用站 / 备用站那一路 / 非流式 (SDK 自己包装成 APITimeoutError 等): 一字不动, 不走这里。"""
    try:
        return _consume(client, create_kwargs, True)
    except Exception as exc:  # noqa: BLE001
        names = {c.__name__ for c in type(exc).__mro__}
        if "TransportError" not in names or relay_failover.is_gateway_filtered(exc):
            raise
        timed_out = "TimeoutException" in names
    if timed_out:
        raise TimeoutError("primary stream: timed out")
    raise ConnectionError("primary stream: connection broken")


def call_anthropic(prompt: str, model: str, *, system=None, max_tokens: int = 8000,
                   max_attempts: int = 4) -> str:
    """一次 Anthropic 调用 + 瞬时错误退避重试。lazy-import anthropic。

    走中转站:设了 ANTHROPIC_BASE_URL 就作为 base_url(api_key 用 ANTHROPIC_API_KEY),
    与 librarian / autowriter 同一约定;不设则走官方 endpoint。

    ⚠️ **只保留一层重试。** SDK 自己默认还会重试 2 次, 叠上这里的 max_attempts=4,
    一次网关超时就会被放大成 4×3=12 次、每次卡满网关的等待上限。2026-08-28 实测:
    LNKT 那张表因此在 524 上空转, 单张最坏能烧掉 20 分钟, 而六张表的批量跑了 28.5
    分钟 —— 时间全花在超时上, 不是花在干活上。故 ``max_retries=0``, 退避只由这里管。

    ⚠️ **默认走流式**(``ONBOARDER_STREAM=0`` 可退回非流式)。这**反转了** docs/16 /
    onboarder README 里"单次非流式(已验证能透传中转站)"那条早期结论 —— 因为实测证明
    非流式对宽表**结构上就跑不完**:

        表      列数  结果
        LNKT    52   ❌ 524
        XIWU    31   ❌ 524
        SPX     20   ✅        ← 294 行, 比 XIWU 还多, 照样过
        BJS     15   ✅

    决定成败的是**列数**(列多 → field_mapping / raw_extra / 方向都更长 → 输出更长),
    不是行数。而 524 是**读**超时:CF 在 120s 内没收到任何字节才触发。流式下 token
    持续往外吐, 这个计时器就永远不会走到头 —— 这是 524 的标准解, 也是 SDK 对
    max_tokens 这么大的输出一直建议的做法。

    非流式那条结论当时是对的(它验证的是"中转站能不能透传"), 只是没覆盖到"输出长到
    120s 都出不完"这种情况。换更快的模型只是把线往后挪, 挪不过宽表。

    备用中转站 (D-148, relay_failover.py): ANTHROPIC_BASE_URL_BACKUP + ANTHROPIC_API_KEY_BACKUP 都配了才生效; 没配
    (或 RELAY_FORCE=primary) → 客户端构造 / 重试一字不变。配了 → 每次尝试先打主站 (流式 90 秒没有新字节就算超时;
    非流式 600 秒), 超时 / 连不上 / 429 / 5xx (含 524) / 401-404 → 这一次整段改打备用站 (同样 max_retries=0);
    连续失败 → 熔断直接走备用站。下面的重试 / 524 诊断照旧套在外面。
    """
    import anthropic  # lazy

    kwargs: dict = {"max_retries": 0}     # 见上:重试只留一层
    if os.environ.get("ANTHROPIC_API_KEY"):
        kwargs["api_key"] = os.environ["ANTHROPIC_API_KEY"]
    if os.environ.get("ANTHROPIC_BASE_URL"):
        kwargs["base_url"] = os.environ["ANTHROPIC_BASE_URL"]
    stream = os.environ.get("ONBOARDER_STREAM", "1").strip().lower() not in ("0", "false", "no")
    relay_mode = relay_failover.mode()
    if relay_mode == relay_failover.MODE_PRIMARY_ONLY:
        client = anthropic.Anthropic(**kwargs)                    # unchanged {max_retries:0, api_key?, base_url?}

        def _once(ck):
            return _consume(client, ck, stream)
    else:
        primary_timeout = relay_failover.primary_timeout_s(90.0 if stream else 600.0)
        slow = 0.0 if stream else relay_failover.slow_s(0.0)
        built: dict = {}

        def _client(target):
            if target not in built:
                built[target] = (anthropic.Anthropic(**kwargs, timeout=primary_timeout) if target == "primary"
                                 else relay_failover.sdk_backup_client(anthropic, max_retries=0))
            return built[target]

        def _unit(target, ck):
            if stream and target == "primary":
                return _consume_primary_stream(_client(target), ck)   # 主站中途卡住 / 断流也切 (见上)
            return _consume(_client(target), ck, stream)

        def _once(ck):
            return relay_failover.call(lambda target: _unit(target, ck), relay_mode=relay_mode,
                                       primary_url=os.environ.get("ANTHROPIC_BASE_URL") or "", slow_after_s=slow)
    for attempt in range(max_attempts):
        try:
            create_kwargs: dict = {
                "model": model,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            }
            if system is not None:
                create_kwargs["system"] = system
            return _once(create_kwargs)
        except Exception as exc:  # noqa: BLE001
            status = getattr(exc, "status_code", None)
            transient = (
                status in _TRANSIENT_STATUS
                or any(s in str(exc).lower() for s in (
                    [str(s) for s in _TRANSIENT_STATUS]
                    + ["timeout", "connection", "overloaded"]))
            )
            last = attempt == max_attempts - 1
            if status in _GATEWAY_TIMEOUT_STATUS or (
                    not status and "524" in str(exc)):
                # 把这一类的诊断说清楚, 否则下一个人要重走一遍"到底是谁超时了"。
                #
                # ⚠️ 建议要**看当前状态给**, 不能写死。第一版无条件写着"换成
                #    claude-sonnet-4-6", 而实测那次日志里 model 就是 sonnet-4-6 ——
                #    一条让人去做他已经做过的事的建议, 比不给建议更浪费时间。
                if stream:
                    fix = ("已经是流式了却还超时 —— 说明**中转站没有真的透传 SSE**"
                           "(把流缓冲成整包再转发), 那样流式就失去意义。"
                           "解法:① 找中转站确认是否透传流式;② 调小 max_tokens;"
                           "③ 砍 corpus(onboarder/corpus.py 每次把全部历史 mapping 塞进 prompt);"
                           "④ 宽表分次起草。")
                else:
                    fix = ("当前是**非流式**(ONBOARDER_STREAM=0)。524 是**读**超时, "
                           "流式能让 token 持续外吐、计时器不触发 —— 先去掉 "
                           "ONBOARDER_STREAM=0 再试。")
                raise RuntimeError(
                    f"网关超时(HTTP {status or 524}) —— 是**中转站前面的 Cloudflare** 等不及了, "
                    f"不是飞书、也不是 Railway。本次:模型 {model!r}, max_tokens={max_tokens}, "
                    f"流式={'开' if stream else '关'}。"
                    f"重试极少有用(它不是抖动, 是这次生成本来就超过了网关的读窗口)。{fix}"
                ) from exc
            if not transient or last:
                raise
            time.sleep(2 ** (attempt + 1))
    raise RuntimeError("call_anthropic exhausted retries")
