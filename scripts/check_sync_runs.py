#!/usr/bin/env python3
"""Completed-scan regressions using the real ingestion main and in-memory I/O.

SQL transaction/concurrent completion behavior is separately exercised by
check_sync_runs.sql against PostgreSQL in CI. No external clients are used.

D-153 additions:
  · v1.25 not applied (missing RPC) → the sync ingests exactly as before v1.25 (old stamp-based
    reconciliation), warns once, scan_completed=0; a transient begin error is NOT "apply the migration";
  · metric / account write failures do not block scan completion (they still turn the run red);
  · the source-level guards of the removed COR-011 CI block that had no behavioural replacement
    (report-only reconciliation, downstream impact list, first-deploy list in scripts/README.md).

11-26 补 (check_feishu_client): 真的 FeishuClient 对着假的 requests.get / post 跑 —— 11-26 夜跑 WTG 第 5 页 HTTP 400,
日志里只有 requests 的「400 Client Error … for url: …」, 飞书的 code / msg 丢了, URL 里的 app_token 进了公开日志。
钉住: 先读 code 再定重不重试 (没见过的 400 同一页只再试一次、429 按回包头等、5xx 退避、401 刷一次 token、
重试也一样错的 code 立刻报), 报错文本里有 状态码 · code · msg · 第几页, 没有 URL / app_token / page_token。
F12 走真的 main() 和不打码的 StreamHandler: 文本在源头就干净, 不是靠 formatter 打码。
F13 (复审补): code=0 可回包没有 data 等形状不对 → 报、整轮红、不对账, 不当空页 (老代码在这上面也是抛的)。
F14 (复审补): 读超时、刷 token 不占次数、view_id 掩掉、log_id 不像 id 不写、5xx 带 code=0 不算成功。
F15 (D-235): 换 token 的 POST 也按瞬时错误 (超时 / 断线 / 5xx / 429) 重试 3 次; 别的 HTTP 错、code 不是 0 一次就报, 报错不带 URL。

12-0x 补 (I-42 ④, check_onboarder_feishu_client): 接表用的 onboarder/clients.py 另有一份飞书客户端, 照 sync 这一套抄了
(它在 Railway 上跑、刻意不 import 同步脚本, 所以是抄、不是共用)。O0 把它钉在 sync 上: 码表 / 等待上限 / 报错格式逐个相等,
上面 F 的剧本两边各跑一遍、读到的行 / 报错 / page_token / 等的秒数逐项相等 —— 改了 sync 的重试规矩没抄过去就红。
O1-O8 / O10 是 onboarder 自己那几个方法 (list_records / list_fields / list_tables / resolve_wiki_node) 上的断言, O11 换 token,
O12 拿一眼假的 app_token / 节点 token / view_id / app_secret / app_id / 网址把每条报错路径扫一遍。它比 sync 多掩两样:
知识库节点 token、飞书 msg 里夹带的网址; 换 token 失败也不带 AUTH_URL、掩掉 app_id。O13 (复审补): 镜像里没有
scripts/secret_mask.py 时 onboarder/clients.py import 就失败, 不悄悄退回不打码。走 /onboard 那条公开路的端到端 (O9)
要 fastapi, 在 check_onboarder_jobs.py。
"""
from __future__ import annotations

import contextlib
import inspect
import io
import json
import logging
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import traceback
from unittest.mock import patch

import requests

import sync_feishu_notes_to_truth_vault as sync


class Query:
    def __init__(self, db, table):
        self.db, self.table = db, table
    def __getattr__(self, name):
        return lambda *a, **k: self
    def execute(self):
        if self.table in self.db.fail_reads:
            raise RuntimeError('synthetic statement timeout')
        return self


class Database:
    def __init__(self):
        self.runs, self.notes, self.presence = {}, {}, {}
        self.fail_writes, self.fail_reads = set(), set()
        self.fail_begin = self.fail_complete = False   # fail_begin: False | 'missing' | 'transient'
        self.legacy_reads = 0
    def schema(self, name):
        return self
    def table(self, name):
        return Query(self, name)
    def rpc(self, name, payload):
        def execute():
            run_id = payload['p_run_id']
            if name == 'begin_note_sync':
                if self.fail_begin == 'missing':
                    raise RuntimeError("{'code': 'PGRST202', 'message': 'Could not find the function "
                                       "truth_vault.begin_note_sync(p_project_id, p_run_id) in the schema cache'}")
                if self.fail_begin:
                    raise RuntimeError('synthetic connection reset by peer')
                self.runs[run_id] = dict(seq=len(self.runs)+1, completed=False)
            elif name == 'complete_note_sync':
                if self.fail_complete:
                    raise RuntimeError('injected completion rollback')
                run = self.runs[run_id]
                for note_id in set(payload['p_note_ids']) | set(payload.get('p_seen_failed_note_ids', [])):
                    self.presence[note_id] = max(run['seq'], self.presence.get(note_id, 0))
                run['completed'] = True
            else:
                raise AssertionError(name)
            return type('Response', (), {'data': 1})()
        return type('RPC', (), {'execute': staticmethod(execute)})()
    def write(self, _, notes, **kwargs):
        written = set()
        for note in notes:
            if note['note_id'] not in self.fail_writes:
                self.notes[note['note_id']] = dict(note)
                written.add(note['note_id'])
        return written
    def vanished(self):
        latest = max((r['seq'] for r in self.runs.values() if r['completed']), default=0)
        return {n for n, seq in self.presence.items() if seq < latest}
    def pages(self, query, **kwargs):
        if query.table == 'v_notes_vanished':
            return [dict(note_id=n, last_seen_run_id='completed', tier='趴') for n in sorted(self.vanished())]
        if query.table == 'notes' and self.fail_begin == 'missing':
            # The pre-v1.25 reconciliation reads the per-note stamps straight from notes.
            self.legacy_reads += 1
            return [dict(note_id='AUDIT_gone', tier='趴', last_seen_run_id='an-older-run', last_seen_at='2000-01-01T00:00:00+00:00'),
                    dict(note_id='AUDIT_never', tier='趴', last_seen_run_id=None, last_seen_at=None)]
        return []
    def completed(self):
        return sum(r['completed'] for r in self.runs.values())


LAST_LOG = ['']


def run(db, ids, *args, fetch_fail=False, fail_records=(), metrics=(0, []), accounts=(), feishu=None,
        app_token='synthetic', ack=lambda *a: set(), interval=None, tables=1):
    """feishu / app_token (11-26 补): 传真的 sync.FeishuClient 和一个假 app_token, 看报错进日志时带不带它。
    ack (12-08 补): 换掉 fetch_acknowledged_quarantine 的那个; 传真的进去, 它就读 db。
    interval / tables (12-22 补): mapping 的 sync_interval; tables > 1 = 一个项目几张表。fetch_fail 传一个异常就抛它。"""
    class Feishu:
        def __init__(self, *a): pass
        def list_records(self, *a):
            for note_id in ids:
                yield dict(record_id=note_id, fields={'body': 'synthetic'})
            if isinstance(fetch_fail, Exception):
                raise fetch_fail
            if fetch_fail:
                raise RuntimeError('injected later-page failure')
    mapping = dict(project_id='AUDIT', platform='xiaohongshu', field_mapping={'body': 'raw_content'},
                   sync_config={'feishu_app_token': app_token, 'feishu_table_id': 'synthetic'})
    if tables > 1:
        mapping['sync_config'] = {'tables': [{'feishu_app_token': app_token, 'feishu_table_id': f'synthetic{i}'}
                                             for i in range(tables)]}
    if interval:
        mapping['sync_config']['sync_interval'] = interval
    def transform(_, record_id, fields):
        if record_id in fail_records:
            raise ValueError('synthetic malformed observed row')
        return dict(note_id='AUDIT_'+record_id, project_id='AUDIT', raw_content='synthetic'), None, []
    mocks = dict(FeishuClient=feishu or Feishu, get_supabase_client=lambda: db,
                 load_mapping=lambda _: mapping, assert_db_schema_ready=lambda _: None,
                 ensure_project_exists=lambda *a: None, fetch_acknowledged_quarantine=ack,
                 ensure_accounts_batch=lambda *a, **k: list(accounts), upsert_notes_batch=db.write,
                 upsert_metrics_batch=lambda *a, **k: metrics, update_project_date_range=lambda *a: None,
                 _detect_missing_core_columns=lambda *a: [], _detect_missing_capabilities=lambda *a: [],
                 _current_tiers=lambda *a: {}, risk_source_columns=lambda *a: {},
                 prepare_content_layer=lambda *a: True, transform_row=transform, fetch_all_pages=db.pages)
    log = io.StringIO()
    handler = logging.StreamHandler(log)
    old_handlers = list(sync.logger.handlers)
    sync.logger.handlers = [handler]
    try:
        with patch.multiple(sync, **mocks), patch.object(sys, 'argv', ['sync', 'AUDIT', *args]), \
             patch.dict(os.environ, {'FEISHU_APP_ID': 'synthetic', 'FEISHU_APP_SECRET': 'synthetic'}), \
             contextlib.redirect_stdout(io.StringIO()):
            rc = sync.main()
    finally:
        sync.logger.handlers = old_handlers
    LAST_LOG[0] = log.getvalue()
    done = [line.split('Done: ', 1)[1] for line in log.getvalue().splitlines() if 'Done: ' in line]
    return rc, json.loads(done[-1]) if done else {}


# ── 11-26 补: FeishuClient 出错怎么报、重不重试 ──────────────────────────────────────────────────────────
APP, TBL = 'bascnSYNTHAPPTOKEN00000001', 'tblSYNTH0001'      # 一眼假的标识, 不是哪张真表的
JWT = 'eyJ' + 'a' * 30 + '.' + 'b' * 30 + '.' + 'c' * 30


class FakeResp:
    def __init__(self, status, body=None, headers=None):
        self.status_code, self._body, self.headers = status, body, dict(headers or {})
    def json(self):
        if self._body is None:
            raise ValueError('synthetic non-JSON body')
        return self._body
    def raise_for_status(self):              # sync 的 _ensure_token D-235 起不再用; 留着, 谁又调了也和 requests 一样抛
        if self.status_code >= 400:
            raise requests.HTTPError(f'{self.status_code} synthetic')


def _ok(n, more, pt=None):
    data = dict(items=[dict(record_id=f'p{n}r{i}', fields={'body': 'synthetic'}) for i in range(2)], has_more=more)
    if more:
        data['page_token'] = pt
    return FakeResp(200, dict(code=0, msg='success', data=data))


def _err(status, code, msg='synthetic', headers=None):
    return FakeResp(status, dict(code=code, msg=msg, error=dict(log_id='LOGID123')), headers)


def _pages(n_ok, *tail):
    """前 n_ok 页好的 (第 i 页回 page_token PTi), 后面接 tail。"""
    return [_ok(i, True, f'PT{i}') for i in range(1, n_ok + 1)] + list(tail)


class FakeFeishu:
    """requests.get / requests.post / time.sleep 换成按脚本回的假货。每次 GET 记下 params / headers (当场拷贝: params 会被原地改)。
    posts (I-42 ④ 加): 换 token 的 POST 按这个脚本回; 不给 (或用完了) 就回一个好的 token。"""
    def __init__(self, script, posts=()):
        self.script, self.calls, self.sleeps, self.posts = list(script), [], [], 0
        self.post_script = list(posts)
    def get(self, url, headers=None, params=None, timeout=None):
        self.calls.append((url, dict(params or {}), dict(headers or {})))
        nxt = self.script.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt
    def post(self, url, json=None, timeout=None):
        self.posts += 1
        if self.post_script:
            nxt = self.post_script.pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            return nxt
        return FakeResp(200, dict(code=0, tenant_access_token='t-new', expire=7200))
    def big_sleeps(self):
        return [x for x in self.sleeps if x >= 1]        # 翻页之间那 0.1 秒不算
    def __enter__(self):
        self._patches = [patch.object(sync.requests, 'get', self.get), patch.object(sync.requests, 'post', self.post),
                         patch.object(sync.time, 'sleep', self.sleeps.append)]
        for p in self._patches:
            p.start()
        return self
    def __exit__(self, *exc):
        for p in self._patches:
            p.stop()


def _client():
    c = sync.FeishuClient('synthetic', 'synthetic')
    c._token, c._token_expires_at = 't-old', 10 ** 12
    return c


def _records():
    return list(_client().list_records(APP, TBL))


def _fails(script, call=_records, exc_type=sync.FeishuAPIError, posts=(), also=()):
    """跑到抛 FeishuAPIError 为止 → (异常, str, FakeFeishu)。整段 traceback 里不许有 URL / app_token / page_token,
    也不许挂着异常链 (requests 的异常文本里就是整条 URL)。
    exc_type / posts / also (I-42 ④ 加): onboarder 那份的 FeishuAPIError、换 token 的脚本、另外不许出现的字样。"""
    with FakeFeishu(script, posts) as h:
        try:
            call()
        except exc_type as e:
            exc = e
        else:
            raise AssertionError('该抛 FeishuAPIError, 没抛')
    text = ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    for bad in (APP, 'open.feishu.cn', 'page_token=', 'http', *also,
                *({c[1].get('page_token') for c in h.calls} - {None})):
        assert bad not in text, f'报错里漏了 {bad!r}: {text[-400:]}'
    assert exc.__cause__ is None and exc.__suppress_context__, '异常链里会带着 requests 的原文 (URL)'
    return exc, str(exc), h


def check_feishu_client():
    # F0 反证: 老路子 (raise_for_status) 的报错文本里真有 app_token —— 下面那些「不许有」不是空跑
    resp = requests.Response()
    resp.status_code, resp.url = 400, f'https://open.feishu.cn/open-apis/bitable/v1/apps/{APP}/tables/{TBL}/records?page_token=PT4'
    try:
        resp.raise_for_status()
    except requests.HTTPError as e:
        assert APP in str(e), 'F0'
    else:
        raise AssertionError('F0 raise_for_status 没抛')

    # F1 WTG 的样子: 前 4 页好的, 第 5 页 400 / 1254607 (Data not ready), 同一个 page_token 再试就好了 → 10 行, 不重行
    with FakeFeishu(_pages(4, _err(400, 1254607, 'Data not ready, please try again later'), _ok(5, False))) as h:
        items = _records()
    assert len(items) == 10 and len({i['record_id'] for i in items}) == 10, f'F1 第 5 页重试之后要接着读完、不重行: {len(items)}'
    assert [c[1].get('page_token') for c in h.calls[-2:]] == ['PT4', 'PT4'] and len(h.calls) == 6, 'F1 同一个 page_token 重试这一页'
    assert h.big_sleeps() == [3], f'F1 HTTP 400 的重试至少等 3 秒: {h.sleeps}'
    # F1b 没见过的 code 的 400 (或回包不是 JSON) 只再试一次, 第二次好了照常读完
    for bad in (_err(400, 1254999), FakeResp(400, None)):
        with FakeFeishu(_pages(4, bad, _ok(5, False))) as h:
            assert len(_records()) == 10 and len(h.calls) == 6 and h.big_sleeps() == [3], f'F1b 400 之后 200 要读完: {h.sleeps}'

    # F2 没见过的 400 连着两次 → 不再试第三次, 报错里有 状态码 / code / msg / 第几页 / 共试几次 / log_id
    exc, s, h = _fails(_pages(4, _err(400, 1254999), _err(400, 1254999)))
    for want in ('飞书 list_records 第 5 页失败', 'HTTP 400', 'code=1254999', 'msg=synthetic', '共试 2 次', 'log_id=LOGID123'):
        assert want in s, f'F2 报错里要有 {want}: {s}'
    assert len(h.calls) == 6 and h.big_sleeps() == [3] and (exc.status, exc.code, exc.page) == (400, 1254999, 5), (len(h.calls), h.sleeps)
    # F2b 文档说「等一会儿重试」的 code 一直不好 → 试满 3 次, 每次至少等 3 秒
    exc, s, h = _fails([_err(400, 1254607)] * 3)
    assert len(h.calls) == 3 and h.big_sleeps() == [3, 3] and '共试 3 次' in s, (len(h.calls), h.sleeps, s)

    # F3 重试也一样错的 code (id 不对 / 没权限 / 回包太大 / 参数校验) 和别的 4xx → 一次就报, 不等
    for status, code in ((400, 1254302), (400, 1254040), (200, 1254030), (400, 99991672), (403, 91402), (404, 1254999),
                         (200, 1254999)):
        exc, s, h = _fails([_err(status, code)])
        assert len(h.calls) == 1 and not h.big_sleeps() and f'HTTP {status}' in s and f'code={code}' in s, \
            f'F3 HTTP {status} / {code} 不该重试: {len(h.calls)} {s}'

    # F4 429: 按回包头 x-ogw-ratelimit-reset 等 (封顶 10 秒); 没有这个头就 1 / 2 秒; 试满 3 次报 HTTP 429
    with FakeFeishu([_err(429, 99991400, headers={'x-ogw-ratelimit-reset': '2'}), _ok(1, False)]) as h:
        assert len(_records()) == 2
    assert h.big_sleeps() == [2], f'F4 按 x-ogw-ratelimit-reset 等: {h.sleeps}'
    with FakeFeishu([_err(429, 99991400, headers={'x-ogw-ratelimit-reset': '999'}), _ok(1, False)]) as h:
        _records()
    assert h.big_sleeps() == [10], f'F4 等的秒数封顶 10: {h.sleeps}'
    exc, s, h = _fails([_err(429, 99991400)] * 3)
    assert len(h.calls) == 3 and 'HTTP 429' in s and 'code=99991400' in s and h.big_sleeps() == [1, 2], (len(h.calls), h.sleeps, s)
    # F5 老接口的频控回 HTTP 400 + 99991400 → 同样重试 (400 至少等 3 秒); F6 HTTP 200 + 1254290 TooManyRequest → 重试
    with FakeFeishu([_err(400, 99991400), _ok(1, False)]) as h:
        _records()
    assert len(h.calls) == 2 and h.big_sleeps() == [3], f'F5: {h.sleeps}'
    with FakeFeishu([_err(200, 1254290), _ok(1, False)]) as h:
        _records()
    assert len(h.calls) == 2 and h.big_sleeps() == [1], f'F6: {h.sleeps}'
    # F6b HTTP 200 + 1254002 Fail (12-22 夜跑 5 张表都死在第 1 页) → 同一页再试, 等 1 / 2 秒; 一直不好 → 试满 3 次照样报
    with FakeFeishu([_err(200, 1254002, 'Fail'), _err(200, 1254002, 'Fail'), _ok(1, True, 'PT1'), _ok(2, False)]) as h:
        assert len(_records()) == 4
    assert [c[1].get('page_token') for c in h.calls] == [None, None, None, 'PT1'] and h.big_sleeps() == [1, 2], \
        f'F6b: {[c[1] for c in h.calls]} {h.sleeps}'
    exc, s, h = _fails([_err(200, 1254002, 'Fail')] * 3)
    assert len(h.calls) == 3 and h.big_sleeps() == [1, 2] and (exc.status, exc.code) == (200, 1254002) and '共试 3 次' in s, \
        (len(h.calls), h.sleeps, s)

    # F7 5xx 照旧退避 1 / 2 秒、最多 3 次; 试满了报 FeishuAPIError (不是 requests.HTTPError), 回包不是 JSON 也说得清
    with FakeFeishu([FakeResp(503), FakeResp(503), _ok(1, False)]) as h:
        assert len(_records()) == 2
    assert h.big_sleeps() == [1, 2], f'F7: {h.sleeps}'
    exc, s, h = _fails([FakeResp(503)] * 3)
    assert 'HTTP 503' in s and '非 JSON' in s and len(h.calls) == 3, s

    # F8 401 或 token 失效的 code → 刷一次 token (不占次数), 原地改 headers, 后面几页也用新 token; 刷过还 401 → 报, 不死循环
    for first in (FakeResp(401, dict(code=99991663, msg='synthetic')), _err(400, 99991663)):
        with FakeFeishu([first, _ok(1, True, 'PT1'), _ok(2, False)]) as h:
            assert len(_records()) == 4
        assert h.posts == 1 and [c[2]['Authorization'] for c in h.calls] == ['Bearer t-old', 'Bearer t-new', 'Bearer t-new'], \
            f'F8 刷一次 token、后面几页跟着用: {h.posts} {[c[2] for c in h.calls]}'
    exc, s, h = _fails([FakeResp(401, dict(code=99991663, msg='synthetic'))] * 2)
    assert h.posts == 1 and len(h.calls) == 2 and 'HTTP 401' in s, (h.posts, len(h.calls), s)

    # F9 断线: requests 的异常文本里是整条 URL (带 app_token) → 只留类名
    leak = requests.ConnectionError(f'Max retries exceeded with url: /open-apis/bitable/v1/apps/{APP}/tables/{TBL}/records?page_size=100')
    exc, s, h = _fails([leak, leak, leak])
    assert 'ConnectionError' in s and h.big_sleeps() == [1, 2] and '共试 3 次' in s, (h.sleeps, s)

    # F10 飞书回的 msg 里带着 app_token / page_token / 密钥 → 掩掉, 截到 200 字; F10b 先掩再截 (先截会漏半截 JWT)
    exc, s, h = _fails(_pages(1, _err(400, 1254003, f'app_token {APP} wrong {JWT} page PT1 ' + 'z' * 500)))
    assert '***REDACTED***' in s and '<redacted>' in s and len(exc.msg) <= 200, (len(exc.msg), s)
    exc, s, h = _fails([_err(400, 1254003, 'z' * 150 + JWT)])
    assert 'eyJ' not in s, f'F10b 先截再掩: {s}'
    # F11 回包不是 JSON 的 400 连着两次 → 报「非 JSON」, 原文不往外回
    exc, s, h = _fails([FakeResp(400), FakeResp(400)])
    assert '非 JSON' in s and len(h.calls) == 2, s
    # F11b 读表结构 (风控来源列闸) 走同一套
    fields_ok = FakeResp(200, dict(code=0, msg='success', data=dict(items=[dict(field_name='body'), dict(field_name='x')], has_more=False)))
    with FakeFeishu([_err(400, 1254999), fields_ok]) as h:
        assert _client().list_field_names(APP, TBL) == {'body', 'x'} and len(h.calls) == 2
    exc, s, h = _fails([_err(400, 1254999)] * 2, lambda: _client().list_field_names(APP, TBL))
    assert '飞书 list_fields 第 1 页失败' in s and 'code=1254999' in s, s

    # F12 真的 main(), 不打码的 StreamHandler: 第 2 页 400 连着两次 → 这一步红、不算完整同步、第 1 页照写;
    #     日志里有 状态码 / code, 没有 app_token 和 URL。换成「等一会儿重试」的 code、第二次好了 → 绿、完整同步。
    db = Database()
    with FakeFeishu(_pages(1, _err(400, 1254999), _err(400, 1254999))):
        rc, stats = run(db, [], feishu=sync.FeishuClient, app_token=APP)
    log = LAST_LOG[0]
    assert rc == 1 and stats['errors'] == 1 and stats['scan_completed'] == 0 and stats['upserted'] == 2, (rc, stats)
    for want in ('飞书表抓取失败', 'HTTP 400', 'code=1254999', '第 2 页'):
        assert want in log, f'F12 日志里要有 {want}: {log[-600:]}'
    assert APP not in log and 'open.feishu.cn' not in log, f'F12 日志里漏了 app_token / URL: {log[-600:]}'
    assert 'Traceback' not in log, f'F12 FeishuAPIError 的文本已经说清了, 不再带 traceback: {log[-600:]}'
    db = Database()
    with FakeFeishu(_pages(1, _err(400, 1254607), _ok(2, False))):
        rc, stats = run(db, [], feishu=sync.FeishuClient, app_token=APP)
    assert rc == 0 and stats['errors'] == 0 and stats['upserted'] == 4 and stats['scan_completed'] == 1, (rc, stats)

    # F13 (11-26 复审补) 回包 code=0 可形状不对 → 报 (HTTP 200 · code=0), 不当空页: 没有 data / data 是 null /
    #     说有下一页却没有 items 或 page_token / items 不是列表。老代码在前两种上是抛的 (data["data"]), 当空页放过去这一晚就
    #     「扫完了」, 这张表的帖全被对账报成消失。
    for body in (dict(code=0, msg='success'), dict(code=0, msg='success', data=None),
                 dict(code=0, msg='success', data=dict(items=None, has_more=True, page_token='PT1')),
                 dict(code=0, msg='success', data=dict(items=[], has_more=True)),
                 dict(code=0, msg='success', data=dict(items='x', has_more=False))):
        exc, s, h = _fails([FakeResp(200, body)])
        assert len(h.calls) == 1 and 'HTTP 200' in s and 'code=0' in s and '共试' not in s, f'F13 {body}: {s}'
    # 空表的最后一页 (items 是 null / 没有、has_more 假) 照旧是空页
    for data in (dict(items=None, has_more=False), dict(has_more=False), {}):
        with FakeFeishu([FakeResp(200, dict(code=0, msg='success', data=data))]):
            assert _records() == [], f'F13 空表 {data}'
    exc, s, h = _fails([FakeResp(200, dict(code=0, msg='success'))], lambda: _client().list_field_names(APP, TBL))
    assert '飞书 list_fields 第 1 页失败' in s and '回包没有 data' in s, s
    # 走真的 main(): 库里有 a、b, 这一晚回包没有 data → 红、不算扫完、不对账 (a、b 不报消失)
    db = Database()
    assert run(db, ['a', 'b'])[0] == 0
    with FakeFeishu([FakeResp(200, dict(code=0, msg='success'))]):
        rc, stats = run(db, [], feishu=sync.FeishuClient, app_token=APP)
    assert rc == 1 and stats['errors'] == 1 and stats['scan_completed'] == 0 and not db.vanished(), (rc, stats, db.vanished())
    if sync.public_log():   # Actions 里 FeishuAPIError 只打类名 + code · 接口第几页 · HTTP 状态码, 不打 msg (12-08 复审)
        assert 'FeishuAPIError code=0 · 飞书 list_records 第 1 页 · HTTP 200' in LAST_LOG[0], LAST_LOG[0][-600:]
    else:
        assert '回包没有 data' in LAST_LOG[0], LAST_LOG[0][-600:]

    # F14 (11-26 复审补) 上面没钉到的几处:
    # a) 读超时 (ReadTimeout 不是 ConnectionError) 一样退避重试; 试满只留类名 (它的异常文本里也是整条 URL)
    tmo = requests.ReadTimeout(f"HTTPSConnectionPool(host='open.feishu.cn'): Read timed out. "
                               f"url: /open-apis/bitable/v1/apps/{APP}/tables/{TBL}/records?page_size=100")
    with FakeFeishu([tmo, _ok(1, False)]) as h:
        assert len(_records()) == 2
    assert len(h.calls) == 2 and h.big_sleeps() == [1], f'F14a 读超时要重试: {h.sleeps}'
    exc, s, h = _fails([tmo] * 3)
    assert 'ReadTimeout' in s and h.big_sleeps() == [1, 2] and '共试 3 次' in s, (h.sleeps, s)
    # b) 刷 token 不占次数: 503、401、503、好 → 4 次 GET、换 1 次 token、等 1 / 2 秒, 读完
    with FakeFeishu([FakeResp(503), FakeResp(401, dict(code=99991663, msg='synthetic')), FakeResp(503), _ok(1, False)]) as h:
        assert len(_records()) == 2
    assert len(h.calls) == 4 and h.posts == 1 and h.big_sleeps() == [1, 2], f'F14b: {len(h.calls)} {h.posts} {h.sleeps}'
    # c) 飞书 msg 里带着 view_id → 掩掉
    exc, s, h = _fails([_err(400, 1254003, 'view vewSYNTH0001 not found')],
                       lambda: list(_client().list_records(APP, TBL, view_id='vewSYNTH0001')))
    assert '<redacted>' in s and 'vewSYNTH0001' not in s, f'F14c: {s}'
    # d) 回包里的 log_id 不像个 id (带空格 / 换行 / 太长) → 不往日志里写
    for lid in ('LOG ID', 'LOGID\nforged line', 'x' * 65):
        exc, s, h = _fails([FakeResp(400, dict(code=1254003, msg='synthetic', error=dict(log_id=lid)))])
        assert 'log_id=' not in s and exc.log_id is None, f'F14d {lid!r}: {s}'
    # e) HTTP 5xx 的回包里 code 是 0 也不算成功: 照 5xx 重试、试满报
    exc, s, h = _fails([FakeResp(503, dict(code=0, msg='success', data=dict(items=[], has_more=False)))] * 3)
    assert len(h.calls) == 3 and 'HTTP 503' in s and 'code=0' in s, f'F14e: {s}'

    # F15 (D-235) 换 token 的 POST 也按瞬时错误重试: 超时 / 断线 / 5xx / 429 最多 3 次、等 1 / 2 秒; 别的 HTTP 错和
    #     code 不是 0 (凭证错) 一次就报。以前一次抖动这个项目当晚就红。报错同 F9: 不带 URL、不挂 requests 的异常链。
    good = lambda: FakeResp(200, dict(code=0, tenant_access_token='t-new', expire=7200))
    fresh = lambda: sync.FeishuClient('synthetic', 'synthetic')._ensure_token()
    auth_tmo = requests.ReadTimeout("HTTPSConnectionPool(host='open.feishu.cn'): Read timed out. "
                                    "url: /open-apis/auth/v3/tenant_access_token/internal")
    for first, wait in ((auth_tmo, [1]), (FakeResp(503), [1]), (FakeResp(429), [1])):
        with FakeFeishu([], posts=[first, good()]) as h:
            assert fresh() == 't-new'
        assert h.posts == 2 and h.big_sleeps() == wait and not h.calls, f'F15 {first!r} 之后要重试拿到 token: {h.posts} {h.sleeps}'
    exc, s, h = _fails([], fresh, posts=[FakeResp(503)] * 3)
    assert s.startswith('飞书 auth失败: HTTP 503') and '共试 3 次' in s and h.posts == 3 and h.big_sleeps() == [1, 2], (h.posts, h.sleeps, s)
    exc, s, h = _fails([], fresh, posts=[auth_tmo] * 3)
    assert 'ReadTimeout' in s and h.posts == 3 and h.big_sleeps() == [1, 2], (h.posts, h.sleeps, s)
    exc, s, h = _fails([], fresh, posts=[FakeResp(400, dict(code=10003, msg='app_id cli_synthAPPID00000001 not found'))],
                       also=('cli_synthAPPID00000001',))
    assert 'HTTP 400' in s and 'code=10003' in s and h.posts == 1 and not h.big_sleeps(), f'F15 别的 HTTP 错不重试: {h.posts} {s}'
    with FakeFeishu([], posts=[FakeResp(200, dict(code=10014, msg='app secret invalid'))] * 3) as h:
        try:
            fresh()
        except RuntimeError as e:
            assert not isinstance(e, sync.FeishuAPIError) and 'code=10014' in str(e), e
        else:
            raise AssertionError('F15 凭证错该报')
    assert h.posts == 1 and not h.big_sleeps(), f'F15 code 不是 0 (凭证错) 重试也一样错, 不重试: {h.posts}'
    # 列表中途 401 → 刷 token 时 POST 抖了一下 → 重试拿到 token, 这一页接着读完
    with FakeFeishu([FakeResp(401, dict(code=99991663, msg='synthetic')), _ok(1, False)], posts=[FakeResp(503), good()]) as h:
        assert len(_records()) == 2
    assert h.posts == 2 and len(h.calls) == 2 and h.big_sleeps() == [1], (h.posts, len(h.calls), h.sleeps)

    # 源码: 拿到回包不再交给 requests 的状态检查 (它的报错文本就是整条 URL)
    for fn in (sync.FeishuClient.list_records, sync.FeishuClient.list_field_names, sync.FeishuClient._get_with_retry,
               sync.FeishuClient._ensure_token):
        assert '.raise_for_status(' not in inspect.getsource(fn), f'{fn.__name__} 又用回了 raise_for_status()'
    print('  Feishu client: 400 同一页只再试一次 · 1254607 / 1254002 / 5xx 退避 · 429 按回包头等 · 401 刷一次 token · '
          '重试也一样错的 code 立刻报 · 报错带 code / msg、不带 URL / app_token / view_id · 读超时也重试 · 刷 token 不占次数 · '
          'code=0 可回包没有 data 也报、不当空页 · 换 token 也按瞬时错误重试 (F0-F15) ✓')


# ── 12-0x 补 (I-42 ④): onboarder 那份飞书客户端照 sync 的 FeishuAPIError 抄了一份 ─────────────────────────────────
# onboarder/clients.py 在 Railway 上跑, 刻意不 import 同步脚本, 所以是抄的一份。这里把它钉在 sync 上: O0 码表、报错格式、
# 小函数逐个比, 再把上面 F 那一套剧本在两边各跑一遍、结果逐项比 (改了一边的重试规矩、没改另一边 → 红);
# O1-O10 是 onboarder 自己那几个方法上的断言; O11 换 token; O12 拿一眼假的 app_token / 节点 token / view_id / app_secret /
# 网址把每条报错路径扫一遍, 证明报错文本 (进 Railway 日志、进 /onboard 的 500 detail、进公开的 Actions 汇总) 里一个都没有。
# 走 /onboard 那条公开路的端到端 (O9) 要 fastapi, 在 check_onboarder_jobs.py 里 (这一步跑在装 fastapi 之前)。
NODE, VIEW, SECRET = 'wikcnSYNTHNODETOKEN0000001', 'vewSYNTH0001', 'synthAPPSECRET00000000000001'
APPID = 'cli_synthAPPID00000001'
HELP_URL = 'https://open.feishu.cn/app/cli_synthetic/auth?q=bitable:app&op_from=openapi'
FeishuAuthURL = 'https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal'
LEAK = (NODE, VIEW, SECRET, APPID, JWT, 'feishu.cn', 'open-apis', 'cli_synthetic')


_ROOT = str(pathlib.Path(__file__).resolve().parents[1])


def _oc():
    if _ROOT not in sys.path:
        sys.path.append(_ROOT)       # 仓库根 (onboarder 包、relay_failover), 放在 scripts/ 后面, 不盖住 scripts/ 里的模块
    import onboarder.clients as oc
    return oc


def _oclient(cached=True):
    c = _oc().FeishuClient(APPID, SECRET)
    if cached:
        c._token, c._expires_at = 't-old', 10 ** 12      # onboarder 用的是 _expires_at (sync 是 _token_expires_at)
    return c


def _orecords(**kw):
    return list(_oclient().list_records(APP, TBL, **kw))


def _ofails(script, call=_orecords, posts=()):
    return _fails(script, call, exc_type=_oc().FeishuAPIError, posts=posts, also=LEAK)


def _parity_scripts():
    """上面 F1-F14 的剧本 (每次现做一份: FakeFeishu 会把它吃掉)。"""
    tmo = requests.ReadTimeout(f'Read timed out. url: /open-apis/bitable/v1/apps/{APP}/tables/{TBL}/records')
    leak = requests.ConnectionError(f'Max retries exceeded with url: /open-apis/bitable/v1/apps/{APP}/tables/{TBL}/records')
    out = [
        lambda: _pages(4, _err(400, 1254607, 'Data not ready, please try again later'), _ok(5, False)),
        lambda: _pages(4, _err(400, 1254999), _ok(5, False)),
        lambda: _pages(4, FakeResp(400, None), _ok(5, False)),
        lambda: _pages(4, _err(400, 1254999), _err(400, 1254999)),
        lambda: [_err(400, 1254607)] * 3,
        lambda: [_err(429, 99991400, headers={'x-ogw-ratelimit-reset': '2'}), _ok(1, False)],
        lambda: [_err(429, 99991400, headers={'x-ogw-ratelimit-reset': '999'}), _ok(1, False)],
        lambda: [_err(429, 99991400, headers={'x-ogw-ratelimit-reset': '0'}), _ok(1, False)],
        lambda: [_err(429, 99991400, headers={'x-ogw-ratelimit-reset': '-3'}), _ok(1, False)],
        lambda: [_err(429, 99991400)] * 3,
        lambda: [_err(400, 99991400), _ok(1, False)],
        lambda: [_err(200, 1254290), _ok(1, False)],
        lambda: [_err(200, 1254002, 'Fail'), _ok(1, False)],
        lambda: [_err(200, 1254002, 'Fail')] * 3,
        lambda: [FakeResp(503), FakeResp(503), _ok(1, False)],
        lambda: [FakeResp(503)] * 3,
        lambda: [FakeResp(401, dict(code=99991663, msg='synthetic')), _ok(1, True, 'PT1'), _ok(2, False)],
        lambda: [_err(400, 99991663), _ok(1, True, 'PT1'), _ok(2, False)],
        lambda: [FakeResp(401, dict(code=99991663, msg='synthetic'))] * 2,
        lambda: [leak, leak, leak],
        lambda: [tmo, _ok(1, False)],
        lambda: [tmo] * 3,
        lambda: _pages(1, _err(400, 1254003, f'app_token {APP} wrong {JWT} page PT1 ' + 'z' * 500)),
        lambda: [_err(400, 1254003, 'z' * 150 + JWT)],
        lambda: [FakeResp(400), FakeResp(400)],
        lambda: [FakeResp(503), FakeResp(401, dict(code=99991663, msg='synthetic')), FakeResp(503), _ok(1, False)],
        lambda: [FakeResp(503, dict(code=0, msg='success', data=dict(items=[], has_more=False)))] * 3,
    ]
    for status, code in ((400, 1254302), (400, 1254040), (200, 1254030), (400, 99991672), (403, 91402), (404, 1254999),
                         (200, 1254999)):
        out.append(lambda status=status, code=code: [_err(status, code)])
    for body in (dict(code=0, msg='success'), dict(code=0, msg='success', data=None),
                 dict(code=0, msg='success', data=dict(items=None, has_more=True, page_token='PT1')),
                 dict(code=0, msg='success', data=dict(items=[], has_more=True)),
                 dict(code=0, msg='success', data=dict(items='x', has_more=False)),
                 dict(code=0, msg='success', data=dict(items=None, has_more=False)), dict(code=0, msg='success', data={})):
        out.append(lambda body=body: [FakeResp(200, body)])
    for lid in ('LOG ID', 'LOGID\nforged line', 'x' * 65):
        out.append(lambda lid=lid: [FakeResp(400, dict(code=1254003, msg='synthetic', error=dict(log_id=lid)))])
    return out


def _outcome(make_client, call, script):
    """一个客户端跑一份剧本 → 可以拿来逐项比的结果: 读到几行 / 抛了什么 (类名、文本、属性), 每次 GET 带的 page_token 和
    Authorization, 等了哪几秒, 换了几次 token。"""
    with FakeFeishu(script) as h:
        try:
            got = ('ok', [i.get('record_id') or i.get('field_name') for i in call(make_client())])
        except RuntimeError as e:          # 两份的 FeishuAPIError 都是 RuntimeError
            got = ('err', type(e).__name__, str(e), e.status, e.code, e.msg, e.page, e.attempts, e.log_id, e.net)
    return got, [(c[1].get('page_token'), c[1].get('view_id'), c[2].get('Authorization')) for c in h.calls], h.sleeps, h.posts


def check_onboarder_feishu_client():
    oc = _oc()
    # O0 码表 / 等待上限 / msg 长度 / log_id 和 app 段的正则: 和 sync 逐个相等
    for name in ('_FEISHU_TOKEN_CODES', '_FEISHU_RATE_CODES', '_FEISHU_TRANSIENT_CODES', '_FEISHU_NEVER_RETRY_CODES',
                 '_RETRY_WAIT_CAP_S', '_HTTP400_MIN_WAIT_S', '_FEISHU_MSG_MAX'):
        assert getattr(oc, name) == getattr(sync, name), f'O0 onboarder 的 {name} 和 sync 的不一样: 改一边要两边一起改'
    for name in ('_FEISHU_LOGID_RE', '_FEISHU_APP_SEG_RE'):
        a, b = getattr(oc, name), getattr(sync, name)
        assert (a.pattern, a.flags) == (b.pattern, b.flags), f'O0 {name}'
    # 同样的参数 → 同样的报错文本 (带页 / 不带页 / 网络错 / attempts=None / code 不知道)
    for kw in (dict(status=400, code=1254999, msg='m', page=5, attempts=2, log_id='LOGID123'),
               dict(status=200, code=0, msg='回包没有 data', page=1, attempts=None),
               dict(page=3, attempts=3, net='ReadTimeout', log_id='LOGID123'),
               dict(status=503, msg='(非 JSON 回包)', attempts=3), dict(status=401, msg='x', attempts=None)):
        a, b = oc.FeishuAPIError('list_records', **kw), sync.FeishuAPIError('list_records', **kw)
        assert str(a) == str(b) and isinstance(a, RuntimeError), f'O0 报错格式漂了:\n  {a}\n  {b}'
    # 小函数: 同样的回包 → 同样的结果 (scrub 只比两边都该一样的输入; onboarder 多掩的两样见 O5 / O8)
    url = f'https://open.feishu.cn/open-apis/bitable/v1/apps/{APP}/tables/{TBL}/records'
    for body in (dict(code=0, data=dict(items=[1], has_more=True, page_token='PT9')), dict(code=0, data=dict(has_more=False)),
                 dict(code=0), dict(code=0, data=dict(items=[], has_more=True))):
        res = []
        for mod in (sync, oc):
            try:
                res.append(mod._feishu_page(body, 'list_records', 2))
            except RuntimeError as e:
                res.append(str(e))
        assert res[0] == res[1], f'O0 _feishu_page {body}: {res}'
    for r in (_err(400, 1254003, f'{APP} {JWT} PT1 {VIEW} ' + 'z' * 300), FakeResp(400), FakeResp(200, dict(code=True, msg='')),
              FakeResp(400, dict(code=1, msg='m'), {'X-Tt-Logid': 'HDRLOG1'}), FakeResp(400, [1, 2])):
        params = dict(page_size=100, page_token='PT1', view_id=VIEW)
        assert oc._feishu_reply(r, url, params) == sync._feishu_reply(r, url, params), f'O0 _feishu_reply {r._body}'
    for hdr in ({}, {'x-ogw-ratelimit-reset': '7'}, {'x-ogw-ratelimit-reset': 'soon'}):
        assert oc._ratelimit_reset_s(FakeResp(429, None, hdr)) == sync._ratelimit_reset_s(FakeResp(429, None, hdr))
    # 行为: 上面 F1-F14 的剧本在两边各跑一遍, 读到的行 / 报错 / 每次 GET 的 page_token 和 token / 等的秒数 / 换 token 次数逐项相等
    scripts = _parity_scripts()
    for i, make in enumerate(scripts):
        s_out = _outcome(_client, lambda c: c.list_records(APP, TBL), make())
        o_out = _outcome(_oclient, lambda c: c.list_records(APP, TBL), make())
        assert s_out == o_out, f'O0 剧本 #{i} 两边不一样 (sync 改了重试规矩、onboarder 没跟?):\n  sync {s_out}\n  onb  {o_out}'
    # 读表结构那条路也比 (sync 的 list_field_names ↔ onboarder 的 list_fields), 带 view_id 的 list_records 也比
    fields = lambda more, pt=None: FakeResp(200, dict(code=0, msg='success', data=dict(
        items=[dict(field_name=f'f{pt}')], has_more=more, **({'page_token': pt} if more else {}))))
    for make in (lambda: [fields(True, 'PT1'), fields(False)], lambda: [_err(400, 1254999)] * 2,
                 lambda: [_err(400, 1254999), fields(False)], lambda: [FakeResp(200, dict(code=0, msg='success'))]):
        s_out = _outcome(_client, lambda c: [dict(field_name=n) for n in sorted(c.list_field_names(APP, TBL))], make())
        o_out = _outcome(_oclient, lambda c: sorted(c.list_fields(APP, TBL), key=lambda f: f['field_name']), make())
        assert s_out == o_out, f'O0 list_fields 两边不一样:\n  sync {s_out}\n  onb  {o_out}'
    for make in (lambda: [_err(400, 1254003, f'view {VIEW} not found')], lambda: [_ok(1, True, 'PT1'), _ok(2, False)]):
        s_out = _outcome(_client, lambda c: c.list_records(APP, TBL, view_id=VIEW), make())
        o_out = _outcome(_oclient, lambda c: c.list_records(APP, TBL, view_id=VIEW), make())
        assert s_out == o_out, f'O0 view_id 两边不一样:\n  sync {s_out}\n  onb  {o_out}'

    # O1 (同 F1): 前 4 页好的, 第 5 页 400 / 1254607, 同一个 page_token 再试就好了 → 10 行, 不重行, 等 3 秒
    with FakeFeishu(_pages(4, _err(400, 1254607, 'Data not ready'), _ok(5, False))) as h:
        items = _orecords()
    assert len(items) == 10 and len({i['record_id'] for i in items}) == 10, f'O1 {len(items)}'
    assert [c[1].get('page_token') for c in h.calls[-2:]] == ['PT4', 'PT4'] and len(h.calls) == 6, 'O1 同一个 page_token 重试'
    assert h.big_sleeps() == [3], f'O1 HTTP 400 的重试至少等 3 秒: {h.sleeps}'
    # O2 (同 F2 / F3): 没见过的 400 连着两次 → 报 (只试 2 次); 重试也一样错的 code → 一次就报; traceback 里没有 URL / token
    exc, s, h = _ofails(_pages(4, _err(400, 1254999), _err(400, 1254999)))
    for want in ('飞书 list_records 第 5 页失败', 'HTTP 400', 'code=1254999', 'msg=synthetic', '共试 2 次', 'log_id=LOGID123'):
        assert want in s, f'O2 报错里要有 {want}: {s}'
    assert len(h.calls) == 6 and isinstance(exc, oc.FeishuAPIError), (len(h.calls), type(exc))
    for status, code in ((400, 1254302), (403, 91402), (200, 1254999), (400, 1254040)):
        exc, s, h = _ofails([_err(status, code)])
        assert len(h.calls) == 1 and not h.big_sleeps() and f'HTTP {status}' in s and f'code={code}' in s, f'O2 {status}/{code}: {s}'
    # O3 HTTP 200、code 不是 0, 回包里别的字段带着 app_token → 报错有 code / msg, 没有那些字段 (不再把整个回包写进去)
    exc, s, h = _ofails([FakeResp(200, dict(code=1254999, msg='synthetic', data=dict(app_token=APP, url=url), echo=APP))])
    assert 'code=1254999' in s and 'msg=synthetic' in s and "'data'" not in s, f'O3: {s}'
    # O4 (同 F4 / F7 / F8 / F9 / F14a,b): 429 按回包头等 (封顶 10); 5xx 退避 1 / 2; 401 刷一次 token、后面几页跟着用新 token;
    #    刷过还 401 → 报, 不死循环; 断线 / 读超时只留类名
    with FakeFeishu([_err(429, 99991400, headers={'x-ogw-ratelimit-reset': '999'}), _ok(1, False)]) as h:
        _orecords()
    assert h.big_sleeps() == [10], f'O4 429 封顶 10 秒: {h.sleeps}'
    for reset in ('0', '-3'):        # 回包头说不用等 / 是负数 → 也至少等 1 秒, 不连着打 (复审补; O0 剧本里两边也比了)
        with FakeFeishu([_err(429, 99991400, headers={'x-ogw-ratelimit-reset': reset}), _ok(1, False)]) as h:
            _orecords()
        assert h.sleeps == [1], f'O4 x-ogw-ratelimit-reset={reset} 也要至少等 1 秒: {h.sleeps}'
    with FakeFeishu([FakeResp(503), FakeResp(503), _ok(1, False)]) as h:
        assert len(_orecords()) == 2 and h.big_sleeps() == [1, 2], f'O4 5xx: {h.sleeps}'
    with FakeFeishu([FakeResp(401, dict(code=99991663, msg='synthetic')), _ok(1, True, 'PT1'), _ok(2, False)]) as h:
        assert len(_orecords()) == 4
    assert h.posts == 1 and [c[2]['Authorization'] for c in h.calls] == ['Bearer t-old', 'Bearer t-new', 'Bearer t-new'], \
        f'O4 刷一次 token、后面几页跟着用: {h.posts} {[c[2] for c in h.calls]}'
    exc, s, h = _ofails([FakeResp(401, dict(code=99991663, msg='synthetic'))] * 2)
    assert h.posts == 1 and len(h.calls) == 2 and 'HTTP 401' in s, (h.posts, len(h.calls), s)
    for e in (requests.ConnectionError(f'Max retries exceeded with url: /open-apis/bitable/v1/apps/{APP}/tables/{TBL}/records'),
              requests.ReadTimeout(f"HTTPSConnectionPool(host='open.feishu.cn'): Read timed out. url: {url}")):
        exc, s, h = _ofails([e] * 3)
        assert type(e).__name__ in s and h.big_sleeps() == [1, 2] and '共试 3 次' in s, (h.sleeps, s)
    # O5 (同 F10 / F10b / F14c, 加 onboarder 多掩的网址): msg 里带着 app_token / page_token / view_id / JWT / 网址 →
    #    <redacted> / ***REDACTED*** / <url>, 截到 200 字; 先掩再截
    exc, s, h = _ofails(_pages(1, _err(400, 1254003, f'app_token {APP} wrong {JWT} page PT1 view {VIEW} see {HELP_URL} '
                                                     f'and open.feishu.cn/document/x /open-apis/bitable/v1/apps/x ' + 'z' * 500)),
                        lambda: _orecords(view_id=VIEW))
    assert '***REDACTED***' in s and '<redacted>' in s and '<url>' in s and len(exc.msg) <= 200, (len(exc.msg), s)
    exc, s, h = _ofails([_err(400, 1254003, 'z' * 150 + JWT)])
    assert 'eyJ' not in s, f'O5 先截再掩: {s}'
    exc, s, h = _ofails([_err(400, 1254003, 'z' * 170 + HELP_URL)])
    assert '<url>' in s and 'http' not in s, f'O5 网址也要先掩再截: {s}'
    # 网址不分大小写; 没写 scheme 的 Lark 域名 (larksuite.com / larkoffice.com) 也算 (复审补)
    exc, s, h = _ofails([_err(400, 1254003, 'see HTTPS://OPEN.FEISHU.CN/app/CLI_SYNTH/auth, OPEN.FEISHU.CN/app/x, '
                                             'open.larkoffice.com/app/cli_synth/auth and www.LarkSuite.com/x')])
    assert s.count('<url>') == 4 and not any(w in s.lower() for w in ('feishu', 'lark', 'cli_synth')), f'O5 大小写 / Lark 域名: {s}'
    # O6 (同 F13): code=0 可回包形状不对 → 报 (HTTP 200 · code=0), 不抛 KeyError、不当空页; 空表的最后一页照旧是空页
    for body in (dict(code=0, msg='success'), dict(code=0, msg='success', data=None),
                 dict(code=0, msg='success', data=dict(items=[], has_more=True)),
                 dict(code=0, msg='success', data=dict(items='x', has_more=False))):
        for call in (_orecords, lambda: _oclient().list_fields(APP, TBL), lambda: _oclient().list_tables(APP)):
            exc, s, h = _ofails([FakeResp(200, body)], call)
            assert len(h.calls) == 1 and 'HTTP 200' in s and 'code=0' in s and '共试' not in s, f'O6 {body}: {s}'
    for data in (dict(items=None, has_more=False), dict(has_more=False), {}):
        for call in (_orecords, lambda: _oclient().list_fields(APP, TBL), lambda: _oclient().list_tables(APP)):
            with FakeFeishu([FakeResp(200, dict(code=0, msg='success', data=data))]):
                assert call() == [], f'O6 空表 {data}'
    # O7 list_fields / list_tables 翻页, 报错点名是哪个接口第几页
    two = lambda key: [FakeResp(200, dict(code=0, msg='success', data=dict(items=[{key: 'a'}], has_more=True, page_token='PT1'))),
                       FakeResp(200, dict(code=0, msg='success', data=dict(items=[{key: 'b'}], has_more=False)))]
    with FakeFeishu(two('field_name')) as h:
        assert [f['field_name'] for f in _oclient().list_fields(APP, TBL)] == ['a', 'b']
    assert [c[1].get('page_token') for c in h.calls] == [None, 'PT1'] and '/fields' in h.calls[0][0], h.calls
    with FakeFeishu(two('table_id')) as h:
        assert [t['table_id'] for t in _oclient().list_tables(APP)] == ['a', 'b'] and h.calls[0][0].endswith('/tables')
    for op, call in (('list_fields', lambda: _oclient().list_fields(APP, TBL)), ('list_tables', lambda: _oclient().list_tables(APP))):
        exc, s, h = _ofails([_err(400, 1254999)] * 2, call)
        assert f'飞书 {op} 第 1 页失败' in s and 'code=1254999' in s, s
    # O8 读知识库节点: 好的回 obj_token; 飞书 msg 里带着节点 token → 掩掉; 不是多维表 → 报错里不写节点 token
    node_ok = lambda t, tok: FakeResp(200, dict(code=0, msg='success', data=dict(node=dict(obj_type=t, obj_token=tok))))
    with FakeFeishu([node_ok('bitable', 'bascnOBJ')]) as h:
        assert _oclient().resolve_wiki_node(NODE) == 'bascnOBJ'
    assert h.calls[0][1] == dict(token=NODE, obj_type='wiki'), h.calls
    exc, s, h = _ofails([_err(400, 131005, f'node {NODE} not found, see {HELP_URL}')] * 2, lambda: _oclient().resolve_wiki_node(NODE))
    assert '飞书 wiki get_node失败' in s and 'code=131005' in s and '<redacted>' in s, s
    for t in ('docx', None, f'sheet {NODE}' + 'x' * 40):
        with FakeFeishu([node_ok(t, 'doxcnOBJ')]):
            try:
                _oclient().resolve_wiki_node(NODE)
            except RuntimeError as e:
                assert NODE not in str(e) and '不是多维表' in str(e), f'O8 不是多维表的报错里带着节点 token: {e}'
            else:
                raise AssertionError('O8 不是多维表却没报')
    # code=0 可回包没有 node / bitable 却没有 obj_token → FeishuAPIError (同 _feishu_page), 不当「不是多维表」
    for body in (node_ok('bitable', None), FakeResp(200, dict(code=0, msg='ok', data=dict(node=[1]))),
                 FakeResp(200, dict(code=0, msg='ok', data=[1])), FakeResp(200, dict(code=0, msg='ok'))):
        exc, s, h = _ofails([body], lambda: _oclient().resolve_wiki_node(NODE))
        assert 'HTTP 200 · code=0' in s and len(h.calls) == 1, f'O8 {body._body}: {s}'

    # O10 源码: 拿到回包不再交给 requests 的状态检查, 也不再把整个回包写进报错
    for fn in (oc.FeishuClient._ensure_token, oc.FeishuClient._get_with_retry, oc.FeishuClient._paged,
               oc.FeishuClient.list_records, oc.FeishuClient.list_fields, oc.FeishuClient.list_tables,
               oc.FeishuClient.resolve_wiki_node):
        src = inspect.getsource(fn)
        assert '.raise_for_status(' not in src and '{data}' not in src, f'O10 {fn.__name__} 又用回了 raise_for_status() / {{data}}'

    # O11 换 token 失败 (sync 那份见 F15: 瞬时错误重试 3 次, code 不是 0 报 RuntimeError): HTTP 错 / code 不是 0 / 没给 token / 断线 →
    #     FeishuAPIError(auth), 没有网址, 也没有 app_secret; 列表中途 401 再去换 token 失败也一样
    fresh = lambda: _oclient(cached=False).list_fields(APP, TBL)
    for post in (FakeResp(500), FakeResp(200, dict(code=10014, msg=f'app secret {SECRET} invalid, see {HELP_URL}')),
                 FakeResp(200, dict(code=10003, msg=f'app_id {APPID} not found')),       # 不在网址里的 app_id 也掩 (复审补)
                 FakeResp(200, dict(code=0, msg='ok')), FakeResp(400, dict(code=99991663, msg='x', tenant_access_token='t')),
                 requests.ConnectionError(f"HTTPSConnectionPool(host='open.feishu.cn'): Max retries exceeded with url: "
                                          f"/open-apis/auth/v3/tenant_access_token/internal")):
        exc, s, h = _ofails([], fresh, posts=[post])
        assert s.startswith('飞书 auth失败: ') and not h.calls, f'O11 {s}'
    exc, s, h = _ofails([FakeResp(401, dict(code=99991663, msg='synthetic'))], posts=[FakeResp(503)])
    assert s.startswith('飞书 auth失败: HTTP 503') and h.posts == 1 and len(h.calls) == 1, s
    with FakeFeishu([fields(False)]) as h:
        assert len(_oclient(cached=False).list_fields(APP, TBL)) == 1 and h.posts == 1 and h.calls[0][2]['Authorization'] == 'Bearer t-new'

    # O12 拿一眼假的标识扫一遍每条报错路径: 每个对外的方法 × 一组不怀好意的回包 —— 飞书把这次请求里的标识 (app_token /
    #     page_token / view_id / 节点 token / app_secret) 原样回显在 msg 里, 外加 JWT 和网址; 别的字段、非 JSON 的原文、
    #     requests 的异常文本里也塞着 → 整段 traceback 里一个都没有 (_fails 里查 APP / NODE / VIEW / SECRET / JWT / 网址)。
    #     飞书只能回显请求里有的东西, 所以每个方法回显的是它自己那次请求的标识。
    echo = {'list_records': f'{APP} {TBL} {VIEW} PT1', 'list_fields': f'{APP} {TBL} PT1', 'list_tables': f'{APP} PT1',
            'wiki get_node': NODE, 'auth': f'{SECRET} {APPID}'}
    def hostile(op):
        m = f'{echo[op]} {JWT} {HELP_URL} {url} open.feishu.cn/document/x /open-apis/wiki/v2/spaces/get_node?token=x'
        return [
            lambda: [_err(400, 1254003, m)],
            lambda: [FakeResp(403, dict(code=91402, msg=m, data=dict(echo=m), error=dict(log_id='LOGID9')))],
            lambda: [FakeResp(404, None)] * 2,
            lambda: [FakeResp(200, dict(code=1254999, msg=m, extra=m))],
            lambda: [FakeResp(502, dict(code=1255040, msg=m))] * 3,
            lambda: [requests.ConnectionError(m)] * 3,
            lambda: [requests.ReadTimeout(m)] * 3,
            lambda: [FakeResp(200, dict(code=0, msg=m, data=m))],
        ]
    calls = (('list_records', lambda: _orecords(view_id=VIEW)), ('list_fields', lambda: _oclient().list_fields(APP, TBL)),
             ('list_tables', lambda: _oclient().list_tables(APP)), ('wiki get_node', lambda: _oclient().resolve_wiki_node(NODE)))
    n = 0
    for op, call in calls:
        for make in hostile(op):
            # 前面垫一页好的 (wiki 不翻页), 让 page_token 也进请求
            exc, s, h = _ofails(make() if op == 'wiki get_node' else _pages(1, *make()), call)
            assert s.startswith(f'飞书 {op}') and APP not in s and 'http' not in s, f'O12 {op}: {s}'
            n += 1
    m = f'{echo["auth"]} {JWT} {HELP_URL} {FeishuAuthURL}'
    for post in (FakeResp(200, dict(code=10003, msg=m)), FakeResp(500, dict(code=1, msg=m, echo=m)), FakeResp(502, None),
                 requests.ConnectionError(m)):
        _ofails([], fresh, posts=[post])
        n += 1

    # O13 (复审补) 模块头那条规矩: 镜像里没有 scripts/secret_mask.py 时 onboarder/clients.py 在 import 时就失败 —— Railway 上
    #     起不来、healthcheck 不过、留着上一版, 不会带着不打码的报错上线。拷一份 onboarder/ + relay_failover.py 到临时目录,
    #     在另一个进程里 import (从那个目录起, 不带 PYTHONPATH, 碰不到这里的 scripts/): 不带 secret_mask.py → import 抛、原因点名
    #     secret_mask; 带上 → import 成功、mask_secrets 真在打码 (对照组: 证明临时目录本身是能 import 的)。
    #     防的是有人把载入器包进 try/except、载不到就退回原样返回的函数 —— 那样上面 O1-O12 照样全绿。
    probe = 'import sys, onboarder.clients as c; print(c.mask_secrets(sys.argv[1]))'
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'PYTHONSTARTUP', 'PYTHONHOME')}
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        shutil.copytree(pathlib.Path(_ROOT) / 'onboarder', root / 'onboarder', ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copy2(pathlib.Path(_ROOT) / 'relay_failover.py', root)
        run = lambda: subprocess.run([sys.executable, '-B', '-c', probe, f'x {JWT} y'], cwd=root, env=env,
                                     capture_output=True, text=True, timeout=60)
        r = run()
        assert r.returncode != 0 and 'secret_mask' in r.stderr, \
            f'O13 没有 scripts/secret_mask.py, onboarder.clients 却 import 成功了 (会带着不打码的报错上线): rc={r.returncode} {r.stdout[-200:]}'
        (root / 'scripts').mkdir()
        shutil.copy2(pathlib.Path(__file__).resolve().parent / 'secret_mask.py', root / 'scripts')
        r = run()
        assert r.returncode == 0 and r.stdout.startswith('x ') and JWT not in r.stdout, \
            f'O13 对照组: 带上 secret_mask.py 应能 import、mask_secrets 应在打码: rc={r.returncode} {r.stderr[-300:]}'
    print(f'  onboarder Feishu client: 码表 / 报错格式 / {len(scripts)} 份剧本和 sync 逐项相同 (O0) · 400 同一页再试 · 429 / 5xx / '
          f'401 · 报错不带 URL / app_token / 节点 token / view_id / app_secret / app_id (O1-O8, O10-O11) · '
          f'{n} 条报错路径假标识全扫过 (O12) · 没有 secret_mask.py 就 import 失败 (O13) ✓')


def check_tables_gone():
    """12-22: 手动全量补跑, 5 个停更 (按需) 项目的表在飞书里已经删了 (1254041), 每补一次整趟就红一次 (D-269)。
    G1 脚本: 只有按需项目、只因为 1254041 才回 3; 每晚该读的项目、别的错、混着别的错一律照旧回 1。
    G2 daily-sync 那一步原样放进 bash 跑: 全部项目一起跑见到 3 只说一声; 点名跑一个项目时、别的退出码, 照旧红。"""
    gone = sync.FeishuAPIError('list_records', status=200, code=1254041, msg='TableIdNotFound', page=1)
    denied = sync.FeishuAPIError('list_records', status=403, code=1254302, msg='no permission', page=1)
    for interval, exc, want in (('on_demand', gone, (sync.RC_TABLES_GONE, 1, 1)), ('daily', gone, (1, 1, 0)), (None, gone, (1, 1, 0)),
                                ('on_demand', denied, (1, 1, 0)), ('on_demand', RuntimeError('1254041'), (1, 1, 0))):
        db = Database()
        rc, stats = run(db, [], fetch_fail=exc, interval=interval)
        got = (rc, stats['errors'], stats['tables_gone'])
        assert got == want, f'G1 {interval} {exc}: {got} != {want}'
        assert stats['scan_completed'] == 0 and db.completed() == 0, 'G1 没读到表的一轮不许算扫完 (不然那个项目的旧帖全成了「消失」)'
        assert ('已经不在了' in LAST_LOG[0]) == (rc == 3), LAST_LOG[0]

    class TwoTables:
        broken = {}
        def __init__(self, *a): pass
        def list_records(self, app, table, view):
            if table in self.broken:
                raise self.broken[table]
            yield dict(record_id='a', fields={'body': 'synthetic'})
    for broken, want in (({'synthetic1': gone}, 3), ({'synthetic0': gone, 'synthetic1': denied}, 1),
                         ({'synthetic0': gone, 'synthetic1': gone}, 3)):
        TwoTables.broken, db = broken, Database()
        rc, stats = run(db, [], feishu=TwoTables, interval='on_demand', tables=2)
        assert rc == want and len(broken) == stats['errors'], f'G1 两张表 {sorted(broken)}: {rc} {stats}'
        assert ('AUDIT_a' in db.notes) == (len(broken) == 1), 'G1 还在的那张表照样入库'
    db = Database()
    TwoTables.broken = {'synthetic1': gone}
    assert run(db, [], feishu=TwoTables, interval='on_demand', tables=2, metrics=(0, ['AUDIT_a']))[0] == 1, \
        'G1 表不在了又有指标没写成: 照旧红'

    import yaml
    wf = yaml.safe_load((pathlib.Path(__file__).resolve().parents[1] / '.github' / 'workflows' / 'daily-sync.yml')
                        .read_text(encoding='utf-8'))
    body = next(st['run'] for job in wf['jobs'].values() for st in job['steps'] if st.get('id') == 'feishu_sync')
    for expr in ('dry_run', 'allow_mass_tier_flip'):
        body = body.replace('${{ github.event.inputs.%s }}' % expr, '')
    assert '${{' not in body, body
    fake = 'python() { local n="rc_$2"; echo "ran $2"; return "${!n:-0}"; }\n'
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / 'scripts').mkdir()
        (root / 'mappings').mkdir()
        for name in ('A_ok', 'B_gone', 'C_gone', 'D_last', '_template'):
            (root / 'mappings' / f'{name}.yaml').write_text('x: 1\n', encoding='utf-8')
        def step(only='', **rcs):
            env = dict(os.environ, PROJECT_FILTER=only, **{f'rc_{k}': str(v) for k, v in rcs.items()})
            p = subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', fake + body], cwd=root / 'scripts', env=env,
                               capture_output=True, text=True, timeout=30)
            return p.returncode, p.stdout
        rc, out = step(B_gone=3, C_gone=3)
        assert rc == 0 and out.count('ran ') == 4 and '::error' not in out, f'G2 只有按需项目的表不在了: 不红、后面的项目照跑\n{out}'
        assert [ln.split('):')[-1].split() for ln in out.splitlines() if '这几张表已经不在了' in ln] == [['B_gone', 'C_gone']], out
        rc, out = step(B_gone=3, D_last=1)
        assert rc == 1 and '::error::feishu sync failed for D_last' in out and 'failed for 1 project(s)' in out \
            and '这几张表已经不在了' in out, f'G2 混着真失败: 照旧红, 只数真的那个\n{out}'
        rc, out = step(only='B_gone', B_gone=3)
        assert rc == 1 and out.count('ran ') == 1 and '::error::feishu sync failed for B_gone' in out, \
            f'G2 点名跑这一个: 表不在了照旧红 (新接的表填错 table_id 也是这样)\n{out}'
        for bad in (1, 2):
            assert step(A_ok=bad)[0] == 1, f'G2 退出码 {bad} 照旧红'
        rc, out = step()
        assert rc == 0 and '::' not in out, f'G2 都好: 一句注解都没有\n{out}'


def check_source_guards():
    """The parts of the removed COR-011 CI block that the behavioural test above cannot see."""
    src = inspect.getsource(sync.main)
    # One criterion, computed once, shared by stamping and reconciliation.
    assert src.count("full_scan = ") == 1, "full_scan 被算了不止一次"
    assert "full_scan = (not truncated_by_limit) and (not fetch_failed)" in src and "records_all_ok" in src
    assert "writes_all_ok = len(written_ids) == len(pending_notes)\n" in src, \
        "对账 / 账本只看 note 写全没有; 指标和账号的失败不许挡 (D-153)"
    # Report-only: notes has six ON DELETE CASCADE children and rows already pushed to another database.
    recon = src[src.index("对账: 这次完整扫描没见到的"):]
    for forbidden in (".delete(", '"is_deleted"', '"deleted_at"', "tombstone", '.update({"tier"'):
        assert forbidden not in recon, f"对账里出现了 {forbidden!r} —— 这次刻意只报不删"
    # Downstream impact is reported with the vanished list, lesson cards included (CASCADE on note).
    for col in ("synced_to_ssll_at", "synced_to_aw_at", "essence_annotated_at", "flywheel_lesson_annotations"):
        assert col in recon, f"对账没报 {col} —— 清理时不知道要先撤什么"
    # Pre-v1.25 path kept whole: NULL counts as "not this run", concurrent stamps excluded, never-seen apart.
    for needle in ("last_seen_run_id.is.null", "last_seen_run_id.neq.", 'last_seen_at"] >= run_started_at',
                   "missing = [r for r in missing", 'not r.get("last_seen_run_id")'):
        assert needle in recon, f"账本没建时的老对账缺了: {needle}"
    stamp = src[src.index("if full_scan:"):]
    assert "_iso_now_tz()" in stamp, "last_seen_at(TIMESTAMPTZ)用了 naive 的 _iso_now()"
    # Deployment contract: every column / object the sync writes has a migration in the first-deploy list.
    readme = (pathlib.Path(__file__).resolve().parent / "README.md").read_text(encoding="utf-8")
    step0 = readme[readme.index("第一次部署"):readme.index("Step 1")]
    for col in ("last_seen_at", "last_seen_run_id"):
        assert col in src, f"脚本不再写 {col}? 那这条断言该改了"
    for name in ("notes_v1_9", "notes_v1_25_sync_runs.sql", "notes_v1_26_feature_failure_recovery.sql"):
        assert name in step0, f"{name} 不在 scripts/README.md 的首次部署清单里"
    # The ledger is optional until the owner runs v1.25: it must never be a hard schema requirement again.
    for table in ("note_sync_runs", "note_sync_presence"):
        assert table not in _required_columns(), f"{table} 进了 _REQUIRED_COLUMNS —— 没跑迁移的库上整条同步会被挡 (owner 11-02)"


def _required_columns():
    import _common
    return _common._REQUIRED_COLUMNS


def main():
    db = Database()
    assert run(db, ['a', 'b'])[0] == 0 and db.completed() == 1
    rc, stats = run(db, [])
    assert rc == 0 and stats['scan_completed'] == 1 and stats['reconcile_vanished'] == 2
    assert db.vanished() == {'AUDIT_a', 'AUDIT_b'}, 'empty successful scan must advance'

    db = Database()
    assert run(db, ['a', 'b'])[0] == 0
    db.fail_writes = {'AUDIT_b'}
    assert run(db, ['a', 'b'])[0] == 1 and db.completed() == 1
    assert not db.vanished(), 'partial note write must not publish a false deletion'
    db.fail_writes.clear()
    assert run(db, ['a', 'b'], '--limit', '10')[0] == 0 and db.completed() == 1
    assert run(db, ['a'], fetch_fail=True)[0] == 1 and db.completed() == 1
    assert run(db, ['a'], '--dry-run')[0] == 0 and db.completed() == 1
    db.fail_complete = True
    assert run(db, ['a'])[0] == 1 and db.completed() == 1
    db.fail_complete = False
    assert run(db, ['a'])[0] == 0 and db.vanished() == {'AUDIT_b'}
    # Every Done line carries scan_completed, also when nothing was completed (T7).
    for extra in (['--limit', '10'], ['--dry-run']):
        assert run(db, ['a'], *extra)[1]['scan_completed'] == 0

    # ── v1.25 not applied yet (owner rule 11-02): ingest exactly as before, warn once, scan_completed=0 ──
    import _common
    _common._MISSING_DB_OBJECT_WARNED.discard('notes_v1_25')
    db.fail_begin = 'missing'
    completed_before, presence_before = db.completed(), dict(db.presence)
    warnings = 0
    for ids in (['a', 'c'], ['a', 'c', 'd']):
        rc, stats = run(db, ids)
        assert rc == 0 and stats['scan_completed'] == 0, (rc, stats)
        assert stats['upserted'] == len(ids) and 'AUDIT_c' in db.notes, 'notes must still be ingested without the migration'
        assert db.notes['AUDIT_c'].get('last_seen_run_id'), 'the pre-v1.25 path still stamps a full scan'
        # the old stamp-based reconciliation ran: vanished vs never-seen kept apart, as on origin/main
        assert stats['reconcile_vanished'] == 1 and stats['reconcile_never_seen'] == 1, stats
        warnings += LAST_LOG[0].count(sync.LEDGER_MIGRATION)
    assert db.legacy_reads == 2 and warnings == 1, (db.legacy_reads, warnings)
    assert db.completed() == completed_before and db.presence == presence_before, 'no ledger write without the ledger'
    # ── a transient begin error is not "apply the migration": red, notes still ingested, no reconciliation ──
    db.fail_begin = 'transient'
    reads = db.legacy_reads
    rc, stats = run(db, ['a', 'e'])
    assert rc == 1 and stats['scan_completed'] == 0 and stats['errors'] == 1 and 'AUDIT_e' in db.notes, (rc, stats)
    assert sync.LEDGER_MIGRATION not in LAST_LOG[0]
    if sync.public_log():   # Actions 里 (CI 也继承 GITHUB_ACTIONS=true) 只打异常类名 + code, 报错正文本地才打 (12-08)
        assert 'RuntimeError' in LAST_LOG[0] and 'connection reset' not in LAST_LOG[0]
    else:
        assert 'connection reset' in LAST_LOG[0]
    assert db.legacy_reads == reads and 'reconcile_vanished' not in stats
    db.fail_begin = False

    # ── the acknowledged-quarantine read fails (12-08): nothing counts as acknowledged this run, the scan still completes ──
    #    It used to stop main() with a NameError (it called a `logger` that _common never defined): run opened, never completed,
    #    nothing written.
    db = Database()
    db.fail_reads = {'undeclared_fields_quarantine'}
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        rc, stats = run(db, ['a'], ack=_common.fetch_acknowledged_quarantine)
    assert rc == 0 and stats['scan_completed'] == 1 and 'AUDIT_a' in db.notes, (rc, stats)
    assert '的已认领隔离行失败' in err.getvalue(), 'the failed read should be logged, not swallowed'

    # ── metric / account write failures: red, counted, but the scan still completes (T7) ──
    db = Database()
    assert run(db, ['a', 'b'])[0] == 0
    rc, stats = run(db, ['a'], metrics=(0, ['AUDIT_a']), accounts=['acct'])
    assert rc == 1 and stats['metrics_failed'] == 1 and stats['accounts_failed'] == 1, stats
    assert stats['scan_completed'] == 1 and db.vanished() == {'AUDIT_b'}, 'membership evidence needs the notes only'
    assert '指标 1 条 / 账号 1 个没写成' in LAST_LOG[0]
    # D-058 probe saw no existing failed note. An older concurrent scan may
    # create it before or after this run completes; both orderings retain the
    # newer observation rather than incorrectly declaring it absent.
    class InterleavingDatabase(Database):
        inject_before = False
        def write(self, _, notes, **kwargs):
            if self.inject_before:
                self.inject_before = False
                self.notes['AUDIT_bad'] = dict(note_id='AUDIT_bad', project_id='AUDIT')
                self.rpc('complete_note_sync', dict(p_run_id='older', p_note_ids=['AUDIT_a','AUDIT_bad'])).execute()
            return super().write(_, notes, **kwargs)
    for earlier_insert in (True, False):
        db = InterleavingDatabase()
        assert run(db, ['a'])[0] == 0
        db.runs['older'] = dict(seq=2, completed=False)
        db.inject_before = earlier_insert
        rc, stats = run(db, ['a','bad'], fail_records={'bad'})
        assert rc == 1 and stats['scan_completed'] == 1
        if not earlier_insert:
            assert 'AUDIT_bad' not in db.notes and 'AUDIT_bad' in db.presence
            db.notes['AUDIT_bad'] = dict(note_id='AUDIT_bad',project_id='AUDIT')
            db.rpc('complete_note_sync',dict(p_run_id='older',p_note_ids=['AUDIT_a','AUDIT_bad'])).execute()
        assert 'AUDIT_bad' not in db.vanished(), 'a row observed by newer scan became falsely absent'
    check_feishu_client()
    check_onboarder_feishu_client()
    check_source_guards()
    check_tables_gone()
    print('completed scan main: empty / partial / limit / later page / dry-run / rollback / recovery / '
          'missing migration = old path + one warning / transient begin error / acknowledged-quarantine read failure / '
          'metric failure / '
          'Feishu client (400 once / 429 / 5xx / 401 / never-retry codes / no URL or app_token in errors / '
          'malformed code-0 page is an error, F0-F14) / '
          'on-demand tables gone from Feishu: rc 3, only the all-projects run stays green (G1-G2) / '
          'COR-011 source guards passed')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
