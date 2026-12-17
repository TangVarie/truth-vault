#!/usr/bin/env python3
"""夜跑三个脚本 (入库 / 评论 / 通道 1) 的公开日志只打项目代号和个数 (W-69 接新表前, 12-08)。

TV 仓库和它的 Actions 日志都是公开的。mask_secrets 只盖密钥, 盖不住 note_id / record_id、客户表里没声明的列名、
格子里的字, 也盖不住 PostgREST 的报错正文 (23514 / 23502 的 details 是「Failing row contains (…)」= 整行)。
GITHUB_ACTIONS=true 时这三个脚本只打代号、个数、异常类名 + code; 名单在库里私下查, 或本地跑 (本地照旧全打)。
接新表第一步的 preflight_mapping (公开的 preflight.yml) 用的是同一个 FeishuClient, 它读飞书出错那一行也在这里钉 (§7);
preflight 别的公开日志 (个数、不打原值) 在 check_tier_vocab §4。

断行为不断源码 (D-051): 假飞书 + 假 PostgREST 链跑真的 main() / 写库函数。夹具全是编的:
rec_fake_* / smp_fake_* / FAKECOL_zz91 / FAKECELL_text_7731 / example.invalid。每一段跑两遍 ——
GITHUB_ACTIONS=true 断言这些字一个都不出现、个数出现; 不在 Actions 里断言它们照旧打出来 (守卫不是空转),
两边的退出码 / 返回值 / Done 行一样 (只换打印, 行为不变)。

  §1 入库 main() 真跑: 未声明列 (末尾汇总 · 核心列消失那条改名提示 · 风控来源列那条)、隔离按 reason 一行个数、
     逐行异常只打类名、补正文四条不补的路的逐行告警 (父行同链接 / 父行没链接又读不到库 / 父行换了链接 / 自己换了链接)、
     稿件 ID 格不是 UUID、爆贴门槛对不上、content_format 恢复没读到库、绊线、正文留库里、对账消失的名单 (经验卡那一查失败)。
  §1b 入库 main() 出错的几条路: 抓表失败 (别的异常 / FeishuAPIError 的飞书 msg 和 log_id / 鉴权失败) 只打类名 + code
     (FeishuAPIError 再加接口、第几页、HTTP 状态码); 账本提交、对账查询 (有账本 / 没账本两条)、项目日期范围失败只打类名 + code。
  §1c 入库 main() 抖音行沿用以前继承成功的那份 (D-052): 逐行那句带 record_id 和父行 id, 公开日志不打, Done 行照数 inherit_reused。
  §2 入库 --dry-run: [dry-run] upsert 只出一行总数; 整批 tier 翻转被挡不打名单; 稿件 ID 格不是 UUID、绊线这两条
     dry-run 也会走到, 而 dry-run 一行不写, 公开日志不指去库里查、只指本地跑 (12-08 复审); 风控来源列那条另给 preflight。
  §3 写库失败: 23514 (details 带整行) 打进 accounts / notes (含留列的新篇) / metric_snapshots 三条批写和读库一篇、
     探内容层, 公开日志只有 APIError code=23514 和个数。
  §3b 读失败: main 里换成假的那几个读库 / 读飞书表结构的函数 (含 _common 读已认领隔离行那个) 拿真的直接调, 公开日志只有类名 + code。
  §4 没接住的异常: install_public_excepthook 只打类名 + code, 退出码照旧 1; 三个脚本入口都装了 (子进程真跑);
     闸三打分 gate3_score.py 的入口也装了 (12-09: 它的报错正文可能是整行带 note_id; 别的公开日志行在 check_gate3 §8 / §8b);
     essence 标注 annotate_essence_pass.py 的入口也装了 (D-235: daily-sync 直连跑它, 失败时 tail 它的输出)。
  §5 评论 main() --dry-run: 找不到了的评论、整条清空、巡查评论格认不出只打个数; 「源被清空」对账读库失败只打类名 + code
     (退出码照旧 1, Done 行 notes_source_cleared=-1); comment_order 写失败的异常文字不带 note_id。
  §6 通道 1: 大批首推闸 (日志 + step summary) 不打名单, 查旧样本失败只打类名 + code; 放行后插入失败只打类名 + code;
     --dry-run 不逐篇打; 补标记 / 照推 / 并发插入不逐篇打; 回收和没轮到的不打 note_id / 样本 id; 预检失败的异常文字只有类名 + code。
     这里只比两遍的退出码和 Done 行; 两遍写的一样 (推送循环的 insert / 补标记、回收的删和清标记) 由 check_ssll_retract 的
     run_main 钉: 那里 main() 每次公开 / 本地各跑一遍, 比假客户端收到的写, 调用方核的是公开那遍。
  §7 preflight main() 读飞书出错: FeishuAPIError 只打类名 + 飞书 code、接口、第几页、HTTP 状态码, 别的异常只打类名;
     不打飞书回的 msg、log_id 和 traceback (traceback 里有报错正文); 退出码照旧 1, 本地照旧整段 traceback。
  §8 标注三个 workflow (features-sync / backfill-features / backfill-essence) 回显 worker 和 pass 输出的那几行 (行尾
     「# 公开回显」): 抠出来真跑, 喂带假 note_id 和假整行报错的日志 + traceback —— 回显里不许有假 id 和假正文, systemic /
     gateway_filtered 那行 id 换成 <id>, stderr 只剩异常类名 (worker 超时那句照打)。这三份里读 stdout_tail / stderr_tail /
     /tmp/b.log 往日志打的行都得带这个记号, 没带的直接红 (worker 在 Railway 上判不出公开日志, 只能在回显这头过滤)。
     daily-sync 直连跑 essence / 策展, 读 /tmp/ess.log、/tmp/cur.log 往日志打的行同样要带记号、同样真跑 (D-235 复审:
     失败分支原来整段 tail, 逐篇失败那几行带 note_id; 汇总那行吃进逐篇的 gateway_filtered, 也换成 <id>)。
     recurate-lessons 直连跑重策展, 读 /tmp/r.log 往日志打的行同样 (D-235 复审: 两步的失败分支原来整段 tail -n 8;
     汇总那行光秃秃的 Found / 跳过 会吃进 Not Found、本篇跳过 这类带 id 和正文的行)。点名那步按 D-123 照打 [dry-run] /
     不在候选视图 / 预算截断 / note_ids 失败 那几行, 里面的 id 只来自跑的人自己填的 note_ids (step 的 env 本来就显示),
     夹具不放这几种行, 那一步的回显在 check_curate_note_ids §5 原样真跑。grep -c (只数个数) 和 grep -q 一样不算回显。
  §9 essence 写回被拒 (D-235): 真的 main(), 写回抛 23514 (details 带整行) —— 公开日志只有 write_essence_back failed: APIError
     code=23514, 不带 note_id 和整行; 本地照旧打 note_id 和报错正文; 两遍退出码 / Done 行一样。特征那条链 (写库被拒那行一律
     只打类名 + code, worker 判不出公开日志) 钉在 check_feature_failure_recovery 的 RejectingStore 那段。

反证 (改坏之后必须变红, 12-08 实跑):
  ① 末尾「运营新加了 N 个未声明列」改回打列名               → §1 红
  ② upsert_notes_batch 的 dry-run 改回逐篇打                → §2 红
  ③ notes 批写失败那行 warning 改回 %s exc                  → §3 红
  ④ 拿掉入库脚本入口的 install_public_excepthook            → §4 红 (gate3_score.py 入口同样, 12-09 实跑)
  ⑤ report_bulk_first_push 的名单改回 " ".join(new)          → §6 红
  ⑥ 抓表失败 / 读飞书表结构失败那两行, FeishuAPIError 改回照打 str(exc) (带飞书 msg 和 log_id) → §1b / §3b 红
  ⑦ recover_missing_body 父行换了链接那条改回打 record_id      → §1 红
  ⑧ fetch_previous_inheritance 的 exc_for_log(exc) 改回 exc   → §3b 红
  ⑨ 通道 1 的 Recovered orphan / race recovery 改回公开也打   → §6 红
  ⑩ 沿用以前继承那句 INFO 拿掉 if not public_log()          → §1c 红
  ⑪ 评论「源被清空」对账失败改回只写 logger.exception          → §5 红
  ⑫ preflight 读飞书出错改回公开也打 traceback.format_exc()   → §7 红
  ⑬ 稿件 ID 格 / 绊线那两行 dry-run 时改回「名单在库里 … 私下查」 → §2 红
  ⑭ _common.fetch_acknowledged_quarantine 的 exc_for_log(exc) 改回 exc → §3b 红
  ⑮ 标注 workflow 的回显改回 `jq -r '.stderr_tail' … | tail -8` / `tail -n 8 /tmp/b.log`, 或拿掉 ↳ 那行的 <id> 替换 → §8 红;
     daily-sync 失败分支改回 `tail -n 12 /tmp/ess.log` / `tail -n 8 /tmp/cur.log`, 或 essence 汇总那行拿掉 <id> 替换 → §8 红;
     recurate-lessons 两步的失败分支改回 `tail -n 8 /tmp/r.log`, 或汇总那行改回光秃秃的 Found / 跳过 → §8 红 (12-17 实跑)
  ⑯ essence 写回失败那行改回公开也打 note_id 和 mask_secrets(str(exc))[:300] → §9 红 (12-17 实跑)
  ⑰ 拿掉 annotate_essence_pass.py 入口的 install_public_excepthook → §4 红 (12-17 实跑)
本守卫单独跑、把改动 (_common + 三个脚本 + preflight, 12-08 复审后共 109 段) 逐段反向打回去, 除了只动注释 / 文档的段,
仍是绿的只剩两处, 都另有钉: begin_sync_run 出错那行 (check_sync_runs, GITHUB_ACTIONS=true 那遍才红, CI 上就是这样跑的)、
接父行正文那行 INFO (check_ingest_guards; check_sync_runs 钉不住)。_common.fetch_acknowledged_quarantine 那行以前也是绿的
(读库失败先撞 NameError, 走不到打印), 12-08 修了 NameError 之后 §3b 补上 (⑭)。
沿用以前继承那句 INFO 以前也在这里漏着 (§1 把继承名单换成了空的), §1c 补上。

跑法: cd scripts && python check_public_log.py
"""
from __future__ import annotations

import contextlib
import io
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from postgrest.exceptions import APIError

import _common as c
import annotate_essence_pass as ess
import preflight_mapping as pf
import sync_comments_from_raw_extra as cm
import sync_feishu_notes_to_truth_vault as engine
import sync_truth_vault_baokuan_to_sanshengliubu as ssll

HERE = Path(__file__).resolve().parent
PID = "SPX_phase1"                 # 真 mapping (规则、声明列都是真的); 表里的行全是编的
TBL = "tbl_fake_0001"
CELL = "FAKECELL_text_7731"
FAKE = ("rec_fake_", "smp_fake_", "FAKECOL_zz91", "FAKECELL_", "example.invalid", "Failing row", "Traceback")


def _api_error() -> APIError:
    """PostgREST 拒一行时的样子: details 是整行 (正文、id、链接)。"""
    return APIError({"message": 'new row for relation "notes" violates check constraint "fake_check"', "code": "23514",
                     "details": f"Failing row contains ({PID}_rec_fake_001, {CELL}, https://example.invalid/p/1).",
                     "hint": None})


class _Q:
    """假 PostgREST 链: 什么方法都回自己; execute 照 fail 回空或抛 23514。table_ 给假 fetch_all_pages 分派用。"""

    def __init__(self, fail: bool = False):
        self.fail, self.table_ = fail, None

    def schema(self, _name):
        return _Q(self.fail)

    def table(self, name):
        self.table_ = name
        return self

    def execute(self):
        if self.fail:
            raise _api_error()
        return SimpleNamespace(data=[], count=0)

    @property
    def not_(self):                # postgrest 的 .not_ 是属性不是方法 (.not_.is_(...))
        return self

    def __getattr__(self, _name):
        return lambda *a, **k: self


def _run(fn, *, public: bool, env: dict | None = None):
    """跑 fn, 收下三个脚本的日志 + stdout + stderr。回 (返回值或抛出的异常, 全部文字)。
    public=True 照 Actions 里跑; 否则按本地跑 —— 真 CI 上 GITHUB_ACTIONS=true 是继承来的, 这里显式摘掉。"""
    buf, out, err = io.StringIO(), io.StringIO(), io.StringIO()
    h = logging.StreamHandler(buf)
    saved_log = [(lg, lg.handlers[:], lg.level) for lg in (engine.logger, cm.logger, ssll.logger, ess.logger)]
    for lg, _, _ in saved_log:
        lg.handlers = [h]
        lg.setLevel(logging.INFO)
    saved_env = dict(os.environ)
    for k in ("GITHUB_ACTIONS", "TV_SCHEDULED_RUN", "GITHUB_STEP_SUMMARY"):
        os.environ.pop(k, None)
    os.environ.update({"FEISHU_APP_ID": "synthetic", "FEISHU_APP_SECRET": "synthetic", **(env or {}),
                       **({"GITHUB_ACTIONS": "true"} if public else {})})
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                ret = fn()
            except Exception as exc:      # noqa: BLE001 —— 抛出来的异常文字也算打出去的
                ret = exc
    finally:
        for lg, hs, lv in saved_log:
            lg.handlers, lg.level = hs, lv
        os.environ.clear()
        os.environ.update(saved_env)
    text = buf.getvalue() + out.getvalue() + err.getvalue() + (str(ret) if isinstance(ret, Exception) else "")
    return ret, text


def _both(where: str, fn, public_must: tuple, local_must: tuple, env: dict | None = None):
    """公开跑一遍、本地跑一遍; 公开那遍一个假字都不许有、个数要有; 本地那遍假字要照旧打出来。回 (公开, 本地) 的返回值。"""
    rp, tp = _run(fn, public=True, env=env)
    rl, tl = _run(fn, public=False, env=env)
    brand = str(c.load_mapping(PID).get("brand") or "")
    leaked = [t for t in FAKE if t in tp] + (["品牌"] if brand and brand in tp else [])
    assert not leaked, f"{where}: 公开日志里出现了 {leaked}"          # 只打是哪一样, 不打上下文
    missing = [m for m in public_must if m not in tp]
    assert not missing, f"{where}: 公开日志里少了 {missing}"
    missing = [m for m in local_must if m not in tl]
    assert not missing, f"{where}: 本地跑该照旧打出来的没打: {missing} (守卫空转了?)"
    return rp, rl, tp, tl


def _done(text: str) -> str:
    return next((ln for ln in text.splitlines() if ln.startswith("Done: ")), "")


# ── §1 §2 入库 main() ─────────────────────────────────────────────────────────────────────────────
def _link(i):
    return {"link": f"https://example.invalid/p/{i}", "text": CELL}


def _parent(rid):
    return [{"type": "text", "table_id": TBL, "text_arr": ["7"], "record_ids": [rid], "text": "7"}]


ROWS = [
    # 抖音行排第一: 上一行没有可继承的文案 → 隔离 (公开日志按 reason 计数)
    {"record_id": "rec_fake_005", "fields": {"方向": "抖音", "素人编号": "FAKECELL_acct_5", "反馈链接": _link(5)}},
    # 正例: 没声明的列、稿件 ID 格不是 UUID、爆 但评论数 16、没声明的「维护评论」20 行 (绊线)
    {"record_id": "rec_fake_001", "fields": {
        "笔记内容": CELL, "反馈链接": _link(1), "流量状态": ["爆贴"], "实时数据.评论数": 16, "素人编号": "FAKECELL_acct_1",
        "FAKECOL_zz91": CELL, "_source_autowriter_item_id": CELL, "维护评论": "\n".join(f"{CELL} {i}" for i in range(20))}},
    {"record_id": "rec_fake_002", "fields": {"反馈链接": _link(2), "素人编号": "FAKECELL_acct_2"}},   # 有链接没正文、库里也没有 → 隔离
    {"record_id": "rec_fake_003", "fields": {"笔记内容": CELL, "反馈链接": _link(3)}},               # transform 抛错, 文字带格子里的字
    {"record_id": "rec_fake_004", "fields": {"反馈链接": _link(4), "素人编号": "FAKECELL_acct_4"}},   # 飞书里正文空了、库里有 → 留库里那份
    {"record_id": "rec_fake_006", "fields": {"反馈链接": _link(7), "父记录": _parent("rec_fake_007")}},  # 父行同一个链接 → 不补, 隔离
    {"record_id": "rec_fake_007", "fields": {"笔记内容": CELL, "反馈链接": _link(7), "素人编号": "FAKECELL_acct_7"}},
    # 补正文另外三条不补的路 (逐行告警带 record_id), 都隔离: 父行这一轮不在、库里父那篇读不到 / 父行换了链接 (库里那篇是旧帖) /
    # 自己那篇库里的链接对不上 (rec_fake_013 自己就是这一条)
    {"record_id": "rec_fake_010", "fields": {"反馈链接": _link(10), "素人编号": "FAKECELL_acct_10", "父记录": _parent("rec_fake_011")}},
    {"record_id": "rec_fake_012", "fields": {"反馈链接": _link(12), "素人编号": "FAKECELL_acct_12", "父记录": _parent("rec_fake_013")}},
    {"record_id": "rec_fake_013", "fields": {"反馈链接": _link(13), "素人编号": "FAKECELL_acct_13"}},
]
STORED = {f"{PID}_rec_fake_004": {"note_id": f"{PID}_rec_fake_004", "raw_content": CELL, "title": None,
                                  "publish_url": "https://example.invalid/p/4", "data_quality_flags": {}},
          f"{PID}_rec_fake_011": engine.READ_FAILED,
          f"{PID}_rec_fake_013": {"note_id": f"{PID}_rec_fake_013", "raw_content": CELL, "title": None,
                                  "publish_url": "https://example.invalid/p/99", "data_quality_flags": {}}}
VANISHED = [{"note_id": f"{PID}_rec_fake_901", "tier": "爆", "last_seen_at": "2026-01-01T00:00:00+00:00",
             "last_seen_run_id": "run_fake", "synced_to_ssll_at": "2026-01-01T00:00:00+00:00"}]


class _Feishu:
    def __init__(self, *_a, **_k):
        pass

    def list_records(self, *_a, **_k):
        yield from ROWS


def _raise(*_a, **_k):
    raise _api_error()


def _pages(q, **_k):
    """假 fetch_all_pages: 对账名单回 VANISHED; 经验卡影响面那一查失败 (只少一个数, 照报)。"""
    if q.table_ == "flywheel_lesson_annotations":
        raise _api_error()
    return VANISHED if q.table_ == "v_notes_vanished" else []


def _sync(*argv: str, **extra):
    real_transform = engine.transform_row

    def transform(mapping, rid, fields):
        if rid == "rec_fake_003":
            raise ValueError(f"格子认不出: {CELL} ({rid})")
        return real_transform(mapping, rid, fields)

    mocks = dict(
        FeishuClient=_Feishu, get_supabase_client=lambda: _Q(),
        resolve_feishu_tables=lambda *a: [{"app_token": "app_fake", "table_id": TBL, "view_id": None}],
        assert_db_schema_ready=lambda _sb: None, ensure_project_exists=lambda *a: None,
        begin_sync_run=lambda *a: engine.LEDGER_READY, complete_sync_run=lambda *a: None,
        fetch_acknowledged_quarantine=lambda *a: set(), fetch_previous_inheritance=lambda *a: {},
        read_stored_note=lambda _sb, nid: STORED.get(nid), quarantine_record=lambda *a, **k: True,
        _failed_rows_already_in_db=lambda *a: set(), transform_row=transform,
        _detect_missing_core_columns=lambda *a: ["发布时间"], _current_tiers=lambda *a: {},
        table_field_names=lambda *a: set(), stored_flags_batch=lambda *a: {},
        carry_risk_flags=lambda notes, *a, **k: {"维护情况": [n["note_id"] for n in notes[:1]]},
        restore_content_format=lambda _sb, _m, notes, _c, *, dry_run: {
            "restored": 0, "not_restored": 0, "held": [] if dry_run else [n["note_id"] for n in notes[:1]]},
        prepare_content_layer=lambda *a: True, _detect_missing_capabilities=lambda *a: [],
        update_project_date_range=lambda *a: None,
        fetch_all_pages=_pages)
    mocks.update(extra)

    def go():
        with patch.multiple(engine, **mocks), patch.object(sys, "argv", ["sync", PID, *argv]):
            return engine.main()
    return go


def check_sync_main() -> None:
    go = _sync(ensure_accounts_batch=lambda *a, **k: [],
               upsert_notes_batch=lambda _sb, notes, **k: {n["note_id"] for n in notes},
               upsert_metrics_batch=lambda _sb, ms, **k: (len(ms), []))
    rp, rl, tp, tl = _both(
        "§1 入库", go,
        public_must=("运营新加了 2 个未声明列", "raw_extra._undeclared", "同一轮里【新冒出来】2 个没声明的列",
                     "很可能就是上面那几列被【改名】了", "核心列消失", "发布时间",
                     "隔离 6 行", "undeclared_fields_quarantine", "一行没处理成: ValueError",
                     "这一轮没填链接、库里那篇又读不到", "换了链接(库里那篇不是它现在这篇)", "库里那篇的链接和现在的对不上",
                     "【稿件 ID 格不是 UUID】SPX_phase1: 1 行", "raw_extra ? '_lineage_id_invalid'",
                     "【爆贴门槛对不上】SPX_phase1: 这一晚新升成 爆 / 大爆 的篇里有 1 篇", "爆 1 篇 · 大爆 0 篇",
                     "【风控来源列不见了】", "新冒出来的未声明列 2 个", "::error title=content_format 恢复没读到库",
                     "【未声明的铺评列落在爆款上】", "SPX_phase1: 1 篇已入库的笔记在飞书里正文空了",
                     "raw_extra ? '_content_kept_from_db'", "对账: 1 条 note", "v_notes_vanished (project_id=SPX_phase1)",
                     "经验卡影响面查询失败, 下面的下游计数不含经验卡: APIError code=23514"),
        local_must=("FAKECOL_zz91", "record_id=rec_fake_002 missing required", f"格子认不出: {CELL}",
                    "SPX_phase1_rec_fake_001(爆 16<50)", "['rec_fake_001']", "['rec_fake_004']",
                    "SPX_phase1_rec_fake_901(tier=爆)", "record_id=rec_fake_006 的父记录 rec_fake_007",
                    "record_id=rec_fake_010 的父记录 rec_fake_011 这一轮没填链接", "record_id=rec_fake_012 的父记录 rec_fake_013 换了链接",
                    "record_id=rec_fake_013 正文空了", "Failing row contains"))
    assert rp == rl == 1, f"§1 退出码: 公开 {rp} · 本地 {rl}, 应都是 1"
    assert _done(tp) and _done(tp) == _done(tl), "§1 公开 / 本地两遍的 Done 行不一样 (只该换打印)"
    print("  §1 入库 main(): 未声明列 / 隔离 / 逐行异常 / 补正文四条不补的路 / 稿件 ID / 爆贴门槛 / 风控来源列 / content_format / "
          "绊线 / 正文留库 / 对账 (经验卡那一查失败) 公开日志只打个数和去哪查, 本地照旧打名单; 退出码和 Done 行两边一样 ✓")


# ── §1b 入库 main() 抓表 / 账本 / 对账 / 收尾出错 ────────────────────────────────────────────────────
_RealFeishu = engine.FeishuClient


class _AuthReply:
    """鉴权失败的回包: 除了 code / msg 还带别的字段, 异常文字只该有 code / msg。"""
    status_code = 200        # HTTP 200 + code != 0: 凭证错 (D-235 起 _ensure_token 先看 HTTP 状态再读回包)

    def raise_for_status(self):
        pass

    def json(self):
        return {"code": 10014, "msg": "app secret invalid", "echo": "AUTHREPLY_fake_77"}


class _FeishuFails:
    """三张表各抓不动一种: 别的异常 (文字带格子里的字) / FeishuAPIError (飞书回的 msg 点到列名、带 log_id) / 鉴权失败。"""

    def __init__(self, *_a, **_k):
        pass

    def list_records(self, _app, table_id, _view=None):
        if table_id.endswith("1"):
            raise ValueError(f"格子认不出: {CELL}")
        if table_id.endswith("2"):
            raise engine.FeishuAPIError("list_records", status=400, code=1254045, page=3, log_id="FAKECELL_logid_01",
                                        msg=f"FieldNameNotFound: FAKECOL_zz91 / {CELL}")
        with patch.object(engine.requests, "post", lambda *a, **k: _AuthReply()):
            _RealFeishu("synthetic", "synthetic")._ensure_token()


def check_sync_side_failures() -> None:
    tables = [{"app_token": "app_fake", "table_id": f"tbl_fake_000{i}", "view_id": None} for i in (1, 2, 3)]
    writes = dict(ensure_accounts_batch=lambda *a, **k: [],
                  upsert_notes_batch=lambda _sb, notes, **k: {n["note_id"] for n in notes},
                  upsert_metrics_batch=lambda _sb, ms, **k: (len(ms), []))
    cases = (
        # 三张表都抓不动 (整轮不完整、不对账); 收尾写项目日期范围也失败
        ("§1b 抓表失败", dict(FeishuClient=_FeishuFails, resolve_feishu_tables=lambda *a: tables,
                             update_project_date_range=_raise),
         ("飞书表抓取失败 table_id=…0001: ValueError",
          "飞书表抓取失败 table_id=…0002: FeishuAPIError code=1254045 · 飞书 list_records 第 3 页 · HTTP 400",
          "飞书表抓取失败 table_id=…0003: RuntimeError", "update_project_date_range failed for SPX_phase1: APIError code=23514"),
         (f"格子认不出: {CELL}", "msg=FieldNameNotFound: FAKECOL_zz91", "log_id=FAKECELL_logid_01",
          "Feishu auth failed: code=10014 msg=app secret invalid", "Failing row contains")),
        ("§1b 账本提交失败", dict(complete_sync_run=_raise),          # 这一次调用带着整份 note_id 名单
         ("整轮账本提交失败 (快照没有前进, 本轮不对账): APIError code=23514",), ("Failing row contains", "Traceback")),
        ("§1b 对账查询失败", dict(fetch_all_pages=lambda q, **k: _raise() if q.table_ == "v_notes_vanished" else []),
         ("对账查询失败 (账本已提交, 只是这一轮没报出名单): APIError code=23514",), ("Failing row contains",)),
        ("§1b 老对账查询失败", dict(begin_sync_run=lambda *a: engine.LEDGER_MISSING,    # 账本还没建: v1.25 之前的对账
                                  fetch_all_pages=lambda q, **k: _raise() if q.table_ == "notes" else []),
         ("对账查询失败(不影响本次同步): APIError code=23514",), ("Failing row contains",)),
    )
    for where, extra, public_must, local_must in cases:
        rp, rl, tp, tl = _both(where, _sync(**writes, **extra), public_must=public_must, local_must=local_must)
        assert rp == rl == 1 and _done(tp) and _done(tp) == _done(tl), f"{where}: 两遍的退出码 / Done 行不一样"
        assert "AUTHREPLY_fake_" not in tp + tl, f"{where}: 鉴权失败的异常文字带上了整个回包"
    print("  §1b 入库 main(): 抓表失败 (别的异常 / FeishuAPIError 的 msg 和 log_id / 鉴权失败) / 账本提交 / 对账查询 (新旧两条) / "
          "项目日期范围 公开日志只打类名 + code; 本地照旧全打 ✓")


# ── §1c 抖音行沿用以前继承成功的那份 (D-052) ──────────────────────────────────────────────────────────
def check_sync_inherit_reused() -> None:
    """§1 把 fetch_previous_inheritance 换成了空 dict, 沿用这条路一次都不走; 这里给排第一的抖音行 (rec_fake_005,
    上一行判不了) 一份库里以前继承成功的: 正文和 also_inherit 的「方向」复原键都在, 出处是编的父行 id。
    逐行那句 INFO 带 record_id 和父行 id, 公开日志不打, 只在 Done 行里数 inherit_reused。"""
    reuse = {"rec_fake_005": {"raw_content": CELL, "from": "rec_fake_parent_77",
                              "raw_extra": {"_content_inherited_from": "rec_fake_parent_77", "_direction_raw": "提问贴"}}}
    go = _sync(fetch_previous_inheritance=lambda *a: reuse, ensure_accounts_batch=lambda *a, **k: [],
               upsert_notes_batch=lambda _sb, notes, **k: {n["note_id"] for n in notes},
               upsert_metrics_batch=lambda _sb, ms, **k: (len(ms), []))
    rp, rl, tp, tl = _both("§1c 沿用以前的继承", go, public_must=('"inherit_reused": 1',),
                           local_must=("record_id=rec_fake_005 上一行判不了(rec_fake_parent_77)", '"inherit_reused": 1'))
    assert rp == rl == 1 and _done(tp) and _done(tp) == _done(tl), "§1c 两遍的退出码 / Done 行不一样"
    print("  §1c 入库 main(): 抖音行沿用以前继承成功的那份, 公开日志不逐行打 record_id 和父行 id, Done 行照数; 本地照旧逐行 ✓")


def check_sync_dry_run() -> None:
    def flip(notes, current, *, allow=False):     # 整批翻转被挡 (阈值 0): 正例全算翻转
        ids = [n["note_id"] for n in notes if n.get("tier")]
        return {"upgrades": ids, "downgrades": [], "flips": ids, "existing": len(ids), "threshold": 0,
                "blocked": bool(ids) and not allow, "current": {i: None for i in ids}}
    rp, rl, tp, tl = _both(
        "§2 入库 dry-run", _sync("--dry-run", plan_tier_flip=flip),
        public_must=("[dry-run] would upsert 2 notes", "[dry-run] would upsert 1 metric_snapshots",
                     "【整批 tier 翻转被挡】", "data_quality_flags ? 'tier_flip_blocked'"),
        local_must=("[dry-run] would upsert note_id=SPX_phase1_rec_fake_001",
                    "would upsert metric_snapshot note_id=SPX_phase1_rec_fake_001", "升: ['SPX_phase1_rec_fake_001']"))
    assert rp == rl == 1 and _done(tp) == _done(tl), "§2 dry-run 两遍的退出码 / Done 行不一样"
    # 不垫翻转闸的 dry-run (上面那遍挡了翻转, tier 不写, 绊线走不到): 稿件 ID 格、绊线、风控来源列这几条 dry-run 也会走到,
    # 可 dry-run 一行不写, 「名单在库里」那条路不存在 (新表头一回多半先跑 dry_run) —— 公开日志只能指本地跑
    rp, rl, tp, tl = _both(
        "§2 入库 dry-run (不垫翻转闸)", _sync("--dry-run"),
        public_must=("或清空: 名单公开日志不打; dry-run 没写库, 本地跑 --dry-run 看",
                     "L2 正例: 名单公开日志不打; dry-run 没写库, 本地跑 --dry-run 看",
                     "在库里 raw_extra._undeclared 的键, 私下查; 或本地跑 preflight_mapping.py"),
        local_must=("或清空: ['rec_fake_001']", "L2 正例: ['SPX_phase1_rec_fake_001(爆, 评论数 16"))
    assert rp == rl == 1 and _done(tp) == _done(tl), "§2 dry-run (不垫翻转闸) 两遍的退出码 / Done 行不一样"
    stale = [m for m in (f"raw_extra ? '{engine._LINEAGE_INVALID_KEY}' 的行, 私下查", "有值的篇私下查") if m in tp]
    assert not stale, f"§2 dry-run 没写库, 公开日志却指去库里查: {stale}"
    print("  §2 入库 --dry-run: upsert 只出一行总数, 整批翻转被挡不打名单; 稿件 ID 格 / 绊线不指去库里查 (dry-run 没写库); "
          "本地照旧逐篇 ✓")


# ── §3 写库失败 ──────────────────────────────────────────────────────────────────────────────────
def check_write_failures() -> None:
    mapping = c.load_mapping(PID)
    pairs = [engine.transform_row(mapping, r["record_id"], r["fields"]) for r in ROWS if r["record_id"] in ("rec_fake_001", "rec_fake_007")]
    notes = [p[0] for p in pairs]
    metrics = [pairs[0][1], dict(pairs[0][1], note_id=notes[1]["note_id"])]     # 第二条的 note 没写成 → FK 跳过

    def go():
        sb = _Q(fail=True)
        acc = engine.ensure_accounts_batch(sb, {"FAKECELL_acct_1": "xiaohongshu"})
        wrote = engine.upsert_notes_batch(sb, [dict(n) for n in notes], hold={notes[0]["note_id"]: frozenset({"raw_extra"})})
        mw, mf = engine.upsert_metrics_batch(sb, metrics, written_note_ids={notes[0]["note_id"]})
        stored = engine.read_stored_note(sb, notes[0]["note_id"])
        layer = engine.prepare_content_layer(sb, [dict(n) for n in notes])
        return len(acc), len(wrote), mw, len(mf), stored is engine.READ_FAILED, layer
    rp, rl, _, _ = _both(
        "§3 写库失败", go,
        public_must=("APIError code=23514", "accounts 有 1 个最终没建起来", "留列的篇先插新篇: 一篇没插成 (APIError code=23514)",
                     "per-row note upsert failed: APIError code=23514", "skipping 1 metric(s)",
                     "metric_snapshots 有 1 条最终没写进去", "读库里一篇失败(APIError code=23514)",
                     "探 notes.content_layer 失败 (APIError code=23514)"),
        local_must=("Failing row contains", "per-row account upsert failed: FAKECELL_acct_1",
                    "per-row note upsert failed note_id=SPX_phase1_rec_fake_001", "['SPX_phase1_rec_fake_007']",
                    "SPX_phase1_rec_fake_001@"))
    assert rp == rl and rp[:5] == (1, 0, 0, 1, True), f"§3 两遍的结果不一样或不对: 公开 {rp} · 本地 {rl}"
    print("  §3 写库失败 (23514, details 带整行): accounts / notes (含留列新篇) / metric_snapshots / 读库 / 内容层 "
          "公开日志只有 APIError code=23514 和个数 ✓")


# ── §3b 读库 / 读飞书失败 ────────────────────────────────────────────────────────────────────────
def check_read_failures() -> None:
    """main 里这几个读的函数都换成了假的 (§1), 这里拿真的直接调, 库和飞书都报错。
    _common.fetch_acknowledged_quarantine 的那行不走三个脚本的 logger: _common 的 logger 没挂 handler, 走 logging.lastResort
    打到 stderr (_run 收着)。"""
    mapping = c.load_mapping(PID)
    nid = f"{PID}_rec_fake_001"

    class _FieldsFail:
        def list_field_names(self, *_a):
            raise engine.FeishuAPIError("list_fields", status=400, code=1254045, page=1, log_id="FAKECELL_logid_02",
                                        msg=f"FieldNameNotFound: FAKECOL_zz91 / {CELL}")

    def bad_mapping(_pid):
        raise ValueError(f"yaml 读不出: {CELL}")

    def go():
        sb = _Q(fail=True)
        with patch.object(ssll, "load_mapping", bad_mapping):
            kept, gated = ssll.drop_on_demand_projects([{"note_id": nid, "project_id": PID}], False)
        return (engine.fetch_previous_inheritance(sb, PID), engine._detect_missing_core_columns(sb, mapping, set()),
                engine._stored_direction_rows(sb, PID, [nid]), engine._essence_content_format(sb, [nid]),
                engine._current_tiers(sb, PID, [nid]), engine.stored_flags_batch(sb, PID, [nid]),
                sorted(engine._failed_rows_already_in_db(sb, PID, {"rec_fake_001"})),
                engine.table_field_names(_FieldsFail(), [{"app_token": "app_fake", "table_id": TBL, "view_id": None}]),
                len(kept), gated, c.fetch_acknowledged_quarantine(sb, PID))
    rp, rl, _, tl = _both(
        "§3b 读失败", go,
        public_must=("读取 SPX_phase1 以前继承过的抖音行失败(APIError code=23514)", "核心列消失检测: 读 notes 失败(APIError code=23514)",
                     "读库里的方向失败 (APIError code=23514)", "读 audit_log 失败 (APIError code=23514)",
                     "整批翻转闸: 读 notes.tier 失败(APIError code=23514)",
                     "风控来源列闸: 读 notes.data_quality_flags 失败(APIError code=23514)",
                     "对账前置检查: 读 notes 失败(APIError code=23514)",
                     "风控来源列闸: 读飞书表结构失败(FeishuAPIError code=1254045 · 飞书 list_fields 第 1 页 · HTTP 400)",
                     "读不出 SPX_phase1 的 mapping(ValueError)", "读取 SPX_phase1 的已认领隔离行失败(APIError code=23514)"),
        local_must=("Failing row contains", f"yaml 读不出: {CELL}", "msg=FieldNameNotFound: FAKECOL_zz91", "log_id=FAKECELL_logid_02"))
    assert rp == rl and rp == ({}, [], None, None, None, None, [nid], None, 1, {}, set()), \
        f"§3b 两遍的结果不一样或不对: 公开 {rp} · 本地 {rl}"
    ack = [ln for ln in tl.splitlines() if "的已认领隔离行失败" in ln]
    assert ack and "Failing row contains" in ack[0], "§3b 本地跑: 读已认领隔离行失败那行该照旧带报错正文 (守卫空转了?)"
    print("  §3b 读失败: 继承 / 核心列 / 方向 / audit_log / tier / 风控旗子 / 对账前置 / 飞书表结构 / 通道 1 读 mapping / 已认领隔离行 "
          "公开日志只有类名 + code ✓")


# ── §4 没接住的异常 ──────────────────────────────────────────────────────────────────────────────
def _sub(args: list[str], public: bool) -> tuple[int, str]:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("SUPABASE_") and k not in ("GITHUB_ACTIONS", "TV_SCHEDULED_RUN")}   # 不连任何库
    if public:
        env["GITHUB_ACTIONS"] = "true"
    p = subprocess.run([sys.executable, *args], cwd=HERE, env=env, capture_output=True, text=True, timeout=300)
    return p.returncode, p.stdout + p.stderr


def check_excepthook() -> None:
    code = ("import _common as c\nfrom postgrest.exceptions import APIError\nc.install_public_excepthook()\n"
            f"raise APIError({{'message': 'm', 'code': '23514', 'details': 'Failing row contains ({CELL})', 'hint': None}})\n")
    rc, out = _sub(["-c", code], public=True)
    assert rc == 1 and "没接住的异常: APIError code=23514" in out, f"§4 公开: rc={rc}"
    assert not [t for t in FAKE if t in out], "§4 公开日志里出现了报错正文 / traceback"
    rc2, out2 = _sub(["-c", code], public=False)
    assert rc2 == 1 and "Traceback" in out2 and "Failing row contains" in out2, "§4 本地该照旧打 traceback"
    for args, cls in ((["sync_feishu_notes_to_truth_vault.py", "NO_SUCH_fake_project"], "FileNotFoundError"),
                      (["sync_comments_from_raw_extra.py", "NO_SUCH_fake_project"], "FileNotFoundError"),
                      (["sync_truth_vault_baokuan_to_sanshengliubu.py", "--dry-run"], "RuntimeError"),
                      (["gate3_score.py"], "RuntimeError"),
                      (["annotate_essence_pass.py", "NO_SUCH_fake_project", "--dry-run"], "FileNotFoundError")):
        rc, out = _sub(args, public=True)
        assert rc == 1 and f"没接住的异常: {cls}" in out and "Traceback" not in out, f"§4 {args[0]} 入口没装 excepthook: rc={rc}"
    print("  §4 没接住的异常: 公开日志只打类名 + code, 退出码照旧 1; 三个脚本、闸三打分和 essence 标注的入口都装了; 本地照旧 traceback ✓")


# ── §5 评论 ────────────────────────────────────────────────────────────────────────────────────
def check_comments() -> None:
    n1, n2, n3 = (f"{PID}_rec_fake_00{i}" for i in (1, 2, 3))
    notes = [{"note_id": n1, "project_id": PID, "raw_extra": {"_comment_text": f"{CELL} 第一条\n{CELL} 第二条"}},
             {"note_id": n2, "project_id": PID, "raw_extra": {"评论区快照": f"{CELL} 认不出的快照"}}]
    by_note = {n1: [{"comment_id": f"{n1}_c_fake_old", "comment_role": "素人", "content": f"{CELL} 删掉的一条", "comment_order": 3}],
               n3: [{"comment_id": f"{n3}_c_fake_1", "comment_role": "素人", "content": f"{CELL} 整条清空", "comment_order": 1}]}

    def go(existing=lambda _sb, nid: by_note.get(nid, [])):
        with patch.multiple(cm, load_mapping=lambda _p: {"sync_config": {"sync_interval": "daily"}},
                            get_supabase_client=lambda: _Q(), fetch_project_notes=lambda *a: notes,
                            fetch_project_comments_by_source=lambda *a: (by_note, {}, True),
                            existing_comments=existing, apply_linkcheck_plans=lambda *a: (0, 0)), \
             patch.object(sys, "argv", ["sync_comments", PID, "--dry-run"]):
            return cm.main()
    rp, rl, tp, tl = _both(
        "§5 评论 dry-run", go,
        public_must=("1 篇有已入库的评论在本次源文本里找不到了, 共 1 条", "--vanished-out",
                     "[dry-run] would insert 2 comments", "1 条 note 库里有评论、但本次源文本里一条都解析不出来",
                     "1 篇巡查评论格认不出"),
        local_must=(f"note={n1} 有 1 条", f"content='{CELL}", f"['{n3}']", f"note={n2} 「评论区快照」认不出"))
    assert rp == rl == 0 and _done(tp) == _done(tl), "§5 两遍的退出码 / Done 行不一样"

    # 「源被清空」对账 (n3: 库里有评论、这一轮没解析出来) 出错, 报错正文是整行 (note_id、评论原文)。D-235 起它用开头那次
    # 项目级读、不再逐篇读库, 所以直接让它抛; main 里那道 except 还在, 公开日志的写法照旧要钉
    def cleared_fails(*_a, **_k):
        raise _api_error()

    def go_cleared_fails():
        with patch.object(cm, "collect_cleared_vanished", cleared_fails):
            return go()

    rp, rl, tp, tl = _both(
        "§5 「源被清空」对账失败", go_cleared_fails,
        public_must=("「源被清空」对账查询失败: APIError code=23514",), local_must=("Failing row contains", "Traceback"))
    assert rp == rl == 1 and _done(tp) == _done(tl) and '"notes_source_cleared": -1' in _done(tp), \
        "§5 对账失败: 两遍的退出码 / Done 行不一样, 或没记成 -1"

    parsed = cm.parse_operator_comments(notes[0]["raw_extra"])
    swapped = [{"comment_id": f"{n1}_c_fake_{i}", "comment_role": r, "content": t, "comment_order": 2 - i}
               for i, (r, t) in enumerate(parsed)]                   # 顺序对调 → 两条要改 comment_order, 都写失败
    rp, rl, _, _ = _both(
        "§5 comment_order 写失败", lambda: cm.write_comments(_Q(fail=True), n1, PID, parsed, False, existing=swapped),
        public_must=("comment_order 更新失败: APIError code=23514", "2/2 条 comment_order 没更新成功"),
        local_must=(f"note={n1}: 2/2", "Failing row contains"))
    assert isinstance(rp, RuntimeError) and isinstance(rl, RuntimeError), "§5 写失败该照旧抛 RuntimeError"
    print("  §5 评论: 找不到了 / 整条清空 / 巡查格认不出 / dry-run 插入 只打个数; 「源被清空」对账失败只打类名 + code; "
          "comment_order 写失败照旧抛, 文字不带 note_id ✓")


# ── §6 通道 1 ────────────────────────────────────────────────────────────────────────────────────
def check_ssll() -> None:
    todo = [{"note_id": f"{PID}_rec_fake_{100 + i}", "project_id": PID, "tier": "爆", "title": CELL} for i in range(31)]
    summary = Path(tempfile.mkdtemp()) / "step_summary.md"

    def main_with(*argv, fail=False, existing=lambda *a: None):
        if "--dry-run" not in argv:                # D-217 退役护栏: 真写那条路要显式放行 (护栏本身由 check_ssll_retract.py §7l 钉)
            argv = (*argv, ssll.RETIRED_OVERRIDE_FLAG)

        def go():
            summary.write_text("", encoding="utf-8")
            with patch.multiple(ssll, get_supabase_client=lambda: _Q(fail), preflight_check=lambda _sb: None,
                                retract_stale_synthetic_from_ssll=lambda *a, **k: 0,
                                fetch_pending_baokuan=lambda *a, **k: [dict(n) for n in todo],
                                drop_on_demand_projects=lambda pending, _inc: (pending, {}),
                                existing_ssll_sample_id=existing, fetch_top_comments=lambda *a, **k: [],
                                build_reference_sample=lambda n, _c: {"id": n["note_id"].replace("rec_fake_", "smp_fake_"),
                                                                      "source_truth_vault_note_id": n["note_id"], "content_text": CELL}), \
                 patch.object(sys, "argv", ["ssll", *argv]):
                return ssll.main(), summary.read_text(encoding="utf-8")
        return go
    env = {"GITHUB_STEP_SUMMARY": str(summary)}
    # 大批首推闸挡住: 日志和 step summary (run 页上谁都看得见) 都只有按项目的个数
    rp, rl, tp, tl = _both("§6 大批首推被挡", main_with(), env=env,
                           public_must=("【大批首推被挡】本轮要往三生六部新插 31 篇", '{"SPX_phase1": 31}', "名单公开日志不打"),
                           local_must=(f"{PID}_rec_fake_100 ",))
    assert rp[0] == rl[0] == 1, "§6 被挡时退出码该是 1"
    assert "名单公开日志不打" in rp[1] and not [t for t in FAKE if t in rp[1]], "§6 公开的 step summary 里出现了名单"
    assert "<details><summary>新插名单" in rl[1] and f"{PID}_rec_fake_130" in rl[1], "§6 本地的 step summary 该照旧有名单"
    # --dry-run: 逐篇的 would insert / would mark 公开日志不打
    rp, rl, tp, tl = _both("§6 dry-run", main_with("--dry-run"), env=env,
                           public_must=("大批首推闸 [dry-run]: 本轮新插 31 篇", '"synced": 31'),
                           local_must=("would insert reference_sample id=SPX_phase1_smp_fake_100",
                                       "would mark note SPX_phase1_rec_fake_100"))
    assert rp[0] == rl[0] == 0 and _done(tp) == _done(tl), "§6 dry-run 两遍不一样"
    # 放行后每篇插入都被拒: 只打类名 + code, 照旧计错
    rp, rl, tp, tl = _both("§6 插入失败", main_with("--allow-bulk-push", fail=True), env=env,
                           public_must=("已放行 (--allow-bulk-push)", "一篇没推成: APIError code=23514", '"errors": 31'),
                           local_must=("note_id=SPX_phase1_rec_fake_100 failed", "Failing row contains"))
    assert rp[0] == rl[0] == 1 and _done(tp) == _done(tl), "§6 插入失败两遍不一样"

    # 真跑、不超线: 一篇三省六部里已有样本 (只补标记), 一篇查旧样本报错 (闸里按新插算, 循环里算一篇没推成), 其余照推
    def probe(_sb, nid):
        if nid.endswith("_100"):
            return f"{PID}_smp_fake_orphan"
        if nid.endswith("_101"):
            raise _api_error()
        return None
    rp, rl, tp, tl = _both("§6 补标记 / 查旧样本失败", main_with(existing=probe), env=env,
                           public_must=("大批首推闸: 查一篇有没有旧样本失败(APIError code=23514)", "新插 30 + 旧样本只补标记 1",
                                        "一篇没推成: APIError code=23514", '"synced": 29, "recovered": 1'),
                           local_must=(f"大批首推闸: 查 {PID}_rec_fake_101 有没有旧样本失败(",
                                       f"Recovered orphan: ssll sample {PID}_smp_fake_orphan already existed for TV note {PID}_rec_fake_100",
                                       f"Synced {PID}_rec_fake_102 (tier=爆, project={PID}) → ssll {PID}_smp_fake_102"))
    assert rp[0] == rl[0] == 1 and _done(tp) == _done(tl), "§6 补标记 / 查旧样本失败两遍不一样"

    # 并发的另一轮先插了这篇: insert 撞 23505, 回查拿到赢家那行, 当成功
    class _Race(_Q):
        op = None

        def schema(self, _name):
            return self

        def insert(self, *_a, **_k):
            self.op = "insert"
            return self

        def execute(self):
            if self.op == "insert":
                self.op = None
                raise APIError({"message": "duplicate key value violates unique constraint", "code": "23505",
                                "details": f"Key (source_truth_vault_note_id)=({PID}_rec_fake_100) already exists.", "hint": None})
            return SimpleNamespace(data=[{"id": f"{PID}_smp_fake_winner"}])
    rp, rl, _, _ = _both("§6 并发插入", lambda: ssll.insert_reference_sample(
                             _Race(), {"id": f"{PID}_smp_fake_100", "source_truth_vault_note_id": f"{PID}_rec_fake_100"}),
                         public_must=("race recovery: concurrent run inserted the reference_sample first",),
                         local_must=(f"inserted reference_sample {PID}_smp_fake_winner for note {PID}_rec_fake_100",))
    assert rp == rl == f"{PID}_smp_fake_winner", f"§6 并发插入该回赢家那行: 公开 {rp} · 本地 {rl}"

    # 回收: 飞书里删了满 36 小时的 7 篇, 一轮撤 5 篇、2 篇没轮到
    gone = {f"{PID}_rec_fake_2{i:02d}" for i in range(7)}
    samples = [{"id": nid.replace("rec_fake_", "smp_fake_"), "source_truth_vault_note_id": nid} for nid in sorted(gone)]

    def retract(dry):
        def go():
            with patch.multiple(ssll, vanished_retract_enabled=lambda: True, fetch_long_vanished=lambda *a: (set(gone), set()),
                                fetch_all_pages=lambda q, **k: samples if q.table_ == "reference_samples" else []):
                return ssll._retract_vanished_from_ssll(_Q(), project_filter=None, dry_run=dry, done=set())
        return go
    for dry in (False, True):
        rp, rl, _, _ = _both(f"§6 回收 dry_run={dry}", retract(dry),
                             public_must=("这一轮没轮到 2 篇", "v_notes_vanished",
                                          "would retract from ssll: 一篇 (vanished, 1 个样本" if dry
                                          else "Retracted from ssll (vanished 不污染飞轮): 一篇 (1 个样本; note_id 公开日志不打"),
                             local_must=(f"{PID}_rec_fake_205", f"{PID}_smp_fake_200"))
        assert rp == rl == 5, f"§6 回收篇数: 公开 {rp} · 本地 {rl}"
    # 预检失败: 异常文字 (没接住, 公开日志只打类名) 和日志都不带报错正文
    rp, rl, _, _ = _both("§6 预检", lambda: ssll.preflight_check(_Q(fail=True)),
                         public_must=("public.reference_samples preflight failed (APIError code=23514)",),
                         local_must=("Failing row contains",))
    assert isinstance(rp, RuntimeError) and isinstance(rl, RuntimeError), "§6 预检失败该照旧抛 RuntimeError"
    print("  §6 通道 1: 大批首推闸 (日志 + step summary · 查旧样本失败) / dry-run / 插入失败 / 补标记 / 照推 / 并发插入 / "
          "回收和没轮到的 / 预检 公开日志不打 id 和正文 ✓")


# ── §7 preflight 读飞书出错 ───────────────────────────────────────────────────────────────────────
class _PreflightFeishuFails:
    """preflight 用的是同一个 FeishuClient: 读表抛 FeishuAPIError (飞书回的 msg 点到列名、带 log_id) 或别的异常 (文字带格子里的字)。"""
    exc: Exception = RuntimeError()

    def __init__(self, *_a, **_k):
        pass

    def list_records(self, *_a, **_k):
        raise self.exc
        yield   # 走不到; 有它才是生成器, 和真的 list_records 一样迭代时才抛


def check_preflight_read_failure() -> None:
    def go(exc):
        def run():
            _PreflightFeishuFails.exc = exc
            with patch.object(pf, "FeishuClient", _PreflightFeishuFails), patch.object(sys, "argv", ["preflight_mapping.py", PID]):
                return pf.main()
        return run
    fe = engine.FeishuAPIError("list_records", status=400, code=1254045, page=3, log_id="FAKECELL_logid_03",
                               msg=f"FieldNameNotFound: FAKECOL_zz91 / {CELL}")
    cases = (("§7 preflight 读飞书出错 (FeishuAPIError)", fe,
              ("读飞书或投影出错: FeishuAPIError code=1254045 · 飞书 list_records 第 3 页 · HTTP 400", "本地跑看全"),
              ("Traceback", "msg=FieldNameNotFound: FAKECOL_zz91", "log_id=FAKECELL_logid_03")),
             ("§7 preflight 读飞书出错 (别的异常)", ValueError(f"格子认不出: {CELL}"),
              ("读飞书或投影出错: ValueError (公开日志不打报错正文",), ("Traceback", f"格子认不出: {CELL}")))
    for where, exc, public_must, local_must in cases:
        rp, rl, _, _ = _both(where, go(exc), public_must=public_must, local_must=local_must,
                             env={"SUPABASE_URL": "", "SUPABASE_SERVICE_ROLE_KEY": ""})   # SPX 坐标在 mapping 里, 不连任何库
        assert rp == rl == 1, f"{where}: 退出码 公开 {rp} · 本地 {rl}, 应都是 1"
    print("  §7 preflight 读飞书出错: 公开日志只打类名 + code (FeishuAPIError 再加接口、第几页、HTTP 状态码), 不打 msg / log_id / "
          "traceback; 本地照旧 traceback ✓")


# ── §8 标注 workflow 的公开回显 ───────────────────────────────────────────────────────────────────
_ECHO_MARK = "# 公开回显"
_ECHO_WFS = ("features-sync.yml", "backfill-features.yml", "backfill-essence.yml")
_ECHO_SRC = r"\.std(out|err)_tail|/tmp/b\.log"
# 直连跑 essence / 策展 / 重策展、不经 worker 的: 读哪几样日志, 每样日志该有几行回显 (少一行 = 有一处没走过滤)
_DIRECT_WFS = {
    "daily-sync.yml": (r"/tmp/(ess|cur)\.log", {"/tmp/ess.log": 4, "/tmp/cur.log": 2}),  # essence 两趟 / 策展: 汇总 + 失败分支
    "recurate-lessons.yml": (r"/tmp/r\.log", {"/tmp/r.log": 4}),                          # 点名步 / 循环步: 汇总 + 失败分支
}
_NID, _NID2 = f"{PID}_rec_fake_e01", f"{PID}_rec_fake_e02"


def _echo_log(level: str, name: str, msg: str) -> str:
    """_common.setup_logger 的格式。"""
    return f"2026-12-17 01:00:00,000 [{level}] {name} · {msg}"


_ECHO_OUT = "\n".join([
    _echo_log("INFO", "annotate_features", f"Found 2 notes to annotate for project {PID}"),
    _echo_log("INFO", "annotate_features", f"[0/2] {_NID} ok=1 failed=0 answered=3 invalid=0"),
    _echo_log("ERROR", "annotate_features", f"Hygiene assertion failed on {_NID}: {CELL}"),
    _echo_log("WARNING", "annotate_features", f"write rejected {_NID}: {{'code': '23514', 'details': "
                                              f"'Failing row contains ({_NID}, {CELL})'}} Not Found failed ok="),
    _echo_log("ERROR", "annotate_features", f"模型题零有效 note_id={_NID}: 不写完成标记"),
    _echo_log("WARNING", "annotate_essence", f"gateway_filtered {_NID2}: 中转站敏感词拦截, 本篇跳过, 下轮再试 (D-125)"),
    _echo_log("WARNING", "annotate_features", f"systemic {_NID}: api_error: InternalServerError('boom')"),
    _echo_log("WARNING", "annotate_features", "single_gateway_filtered q=opening_type: InternalServerError('x')"),
    _echo_log("WARNING", "annotate_features", f"gateway_filtered {_NID2}: 2 组被中转站敏感词拦截"),
    _echo_log("WARNING", "annotate_essence", f"Failed after retry for {_NID}: ['json_parse_failed']"),
    _echo_log("WARNING", "annotate_essence", f"sub_direction classification failed for {_NID}: ['{CELL}'] (continuing with essence-only)"),
    _echo_log("WARNING", "curate_flywheel_lessons", f"curate API failed for {_NID} (try 2): APIError('Failing row contains ({CELL})')"),
    _echo_log("WARNING", "relay_failover", "relay: primary failed (HTTP 503); failing over to backup"),
    _echo_log("WARNING", "annotate_essence_pass", "call_claude attempt 1/3 failed (APIConnectionError); retrying after 2s"),
    _echo_log("INFO", "curate_flywheel_lessons", f"[1/2] {_NID} ok=1 failed=1"),
    _echo_log("INFO", "curate_flywheel_lessons", "跳过 1 张飞书里已删 (v_notes_vanished) 的卡"),
    _echo_log("INFO", "curate_flywheel_lessons", "Found 2 card(s) to curate (model=claude-x, recurate=True, stale_only=True, "
                                                 "note_ids=-, daily_stale=0, dry_run=false)"),
    _echo_log("WARNING", "curate_flywheel_lessons", f"curate validation failed for {_NID} (try 1): ['{CELL}']"),
    _echo_log("WARNING", "annotate_essence", f"write_essence_back failed {_NID} (APIError): Failing row contains ({_NID}, {CELL})"),
    _echo_log("INFO", "annotate_features", 'Done: {"ok": 1, "failed": 1, "systemic_failed": 1, "gateway_filtered": 1}'),
    _echo_log("ERROR", "annotate_features", "feature pass 判红: hygiene_failed=1 systemic_failed=1 model_no_valid=0 ok=1"),
    _echo_log("ERROR", "annotate_essence", "essence 全部失败 (2 条) —— 多半系统性(模型 env / 余额 / 限流), 需排查。"),
    _echo_log("ERROR", "annotate_essence", "ANTHROPIC_API_KEY must be set (or use --dry-run)"),
]) + "\n"
_ECHO_ERR = ("Traceback (most recent call last):\n"
             '  File "annotate_feature_pass.py", line 1, in <module>\n'
             f"    write_answers(sb, rows)  # {_NID}\n"
             f"postgrest.exceptions.APIError: {{'details': 'Failing row contains ({_NID}, {CELL})'}}\n"
             "没接住的异常: APIError code=23514 (公开日志不打正文和 traceback; 本地重跑看全)\n")
_ECHO_TIMEOUT = "timeout after 900s (调小 daily-sync 的 limit 或调大 WORKER_RUN_TIMEOUT_S)"


def _echo_lines(wf: str, src: str = _ECHO_SRC) -> list[str]:
    """这份 workflow 里往日志回显 worker / pass 输出的行 (src: 读的是哪几样输出)。没带「# 公开回显」的直接红。"""
    marked, bare = [], []
    for ln in wf.splitlines():
        s = ln.strip()
        if s.startswith("#") or not re.search(src, s):
            continue
        if re.match(r"[A-Za-z_][A-Za-z0-9_]*=\$\(", s) or re.search(r">\s*/tmp/[a-z0-9_]+\.log", s):
            continue                                   # 赋值 (gf= / bank_line= / n_new= …) 和往 /tmp/*.log 里写的那行不打日志
        if re.search(r"\bgrep -[qc]\b", s):
            continue                                   # grep -q 只看有没有、grep -c 只数个数, 不往日志打原文
        if s.startswith("echo ") and "grep -o 'Done:" in s:
            continue                                   # 只取 Done 行 (计数)
        (marked if s.endswith(_ECHO_MARK) else bare).append(s)
    assert not bare, f"这几行往公开日志回显 worker / pass 输出、没走过滤 (行尾没有「{_ECHO_MARK}」): {bare}"
    return marked


def check_annotate_echo() -> None:
    root = HERE.parent / ".github" / "workflows"
    n = 0
    with tempfile.TemporaryDirectory() as td:
        js, log = Path(td) / "r.json", Path(td) / "b.log"
        for name, src in [(w, _ECHO_SRC) for w in _ECHO_WFS] + [(w, v[0]) for w, v in _DIRECT_WFS.items()]:
            direct = name in _DIRECT_WFS
            daily, recur = name == "daily-sync.yml", name == "recurate-lessons.yml"
            lines = _echo_lines((root / name).read_text(encoding="utf-8"), src)
            assert lines, f"{name}: 一行「{_ECHO_MARK}」都没找到"
            if direct:     # 每处汇总 + 失败分支一行都不能少 (少了 = 有一处没走过滤)
                for lg, want in _DIRECT_WFS[name][1].items():
                    assert sum(lg in ln for ln in lines) == want, (name, lg, want, lines)
            for line in lines:
                cmd = re.sub(r"/tmp/[a-z0-9_]+\.log", str(log), re.sub(r"/tmp/[a-z0-9_]+\.json", str(js), line))
                exc_only = "(Error|Exception|" in line         # stderr / traceback 那头: 只留异常类名
                # worker 超时那句只有经 worker 的三份会有; 直连的换成公开 excepthook 那一行 (essence 入口装了)
                tail_must = ("没接住的异常: APIError code=23514",) if direct and "没接住的异常" in line else ()
                for out, err, must in (
                        (_ECHO_OUT, _ECHO_ERR, (("postgrest.exceptions.APIError",) + tail_must) if exc_only else ()),
                        ("", _ECHO_TIMEOUT, (_ECHO_TIMEOUT,) if exc_only and not direct else ()),
                        (None, None, ())):
                    data = {} if out is None else {"stdout_tail": out, "stderr_tail": err, "detail": "x"}
                    js.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                    log.write_text((out or "") + (err or ""), encoding="utf-8")
                    r = subprocess.run(["bash", "-eo", "pipefail", "-c", cmd], capture_output=True, text=True)
                    assert r.returncode == 0, f"{name}: 回显那行在 pipefail 下退出码 {r.returncode} (少了 || true?): {line}"
                    leaked = [t for t in (_NID, _NID2, CELL, "Failing row", "Traceback") if t in r.stdout]
                    assert not leaked, f"{name}: 回显里出现了 {leaked}: {line}"
                    missing = [m for m in must if m not in r.stdout]
                    assert not missing, f"{name}: 回显里少了 {missing} (过滤得太狠?): {line}"
                    if out and "stdout_tail" in line:
                        assert "systemic <id>:" in r.stdout and "gateway_filtered <id>:" in r.stdout, (name, line, r.stdout)
                        assert "q=" not in r.stdout, (name, line, r.stdout)      # 单问那行不吃
                    if out and daily and "gateway_filtered" in line:
                        assert "gateway_filtered <id>:" in r.stdout and "Found 2 notes" in r.stdout, (name, line, r.stdout)
                    if out and recur and "Found [0-9]+ card" in line:
                        assert "Found 2 card(s)" in r.stdout, (name, line, r.stdout)
                    if out and recur and "跳过 [0-9]+ 张" in line:
                        assert "跳过 1 张" in r.stdout, (name, line, r.stdout)
                    if out and "Done:" in line:
                        assert "Done:" in r.stdout, (name, line, r.stdout)
                    if out and "ANTHROPIC_API_KEY" in line:
                        assert "ANTHROPIC_API_KEY must be set" in r.stdout, (name, line, r.stdout)
                    if out and exc_only and (recur or "/tmp/cur.log" in line):
                        # 策展 / 重策展全部失败时 API 异常都被 logger.warning 接住, traceback 末行可能一行都没有:
                        # 失败分支要放出不带 id 的 relay 单行、call_claude 重试行, 和「curate API failed」只剩异常类名
                        for want in ("relay: primary failed (HTTP 503)", "call_claude attempt 1/3 failed (APIConnectionError)",
                                     "curate API failed: APIError"):
                            assert want in r.stdout, (name, want, line, r.stdout)
                n += 1
    # 夹具有效: 原样 tail (改动前的写法) 会把假 id 和假正文打出来
    raw = subprocess.run(["bash", "-c", "printf '%s' \"$0\" | tail -n 8", _ECHO_OUT + _ECHO_ERR], capture_output=True, text=True).stdout
    assert _NID in raw and CELL in raw, "夹具没带上假 id / 假正文, 守卫空转了"
    print(f"  §8 标注 workflow + daily-sync essence / 策展 + recurate-lessons 公开回显 ({n} 行): 不打 note_id / 报错正文 / traceback,"
          " systemic · gateway_filtered 的 id 换成 <id>, stderr 只剩异常类名; 读 worker / pass 输出的回显行都带记号 ✓")


# ── §9 essence 写回被拒 ──────────────────────────────────────────────────────────────────────────
def check_essence_write_rejected() -> None:
    nid = f"{PID}_rec_fake_w01"
    parsed = {"essence": {}, "audience": {}}

    def reject(*_a, **_k):
        raise _api_error()

    with tempfile.TemporaryDirectory() as td:
        argv = ["annotate_essence_pass.py", PID, "--qps", "0", "--failed-queue", str(Path(td) / "fq.jsonl")]

        def run():
            with patch.object(sys, "argv", argv), \
                 patch.multiple(ess, load_mapping=lambda _p: {}, get_supabase_client=lambda: None,
                                fetch_unannotated_notes=lambda *_a, **_k: [{"note_id": nid, "projects": {}}],
                                build_mode_a_prompt=lambda _info, _note: ("sys", "user"),
                                get_sub_directions_for_note=lambda _m, _n: None,
                                _annotate_with_retry=lambda *_a, **_k: (parsed, [], "raw", False),
                                write_essence_back=reject):
                return ess.main()

        rp, rl, tp, tl = _both("§9 essence 写回被拒", run, ("write_essence_back failed: APIError code=23514",),
                               (nid, "Failing row contains", "write_essence_back failed"),
                               env={"ANTHROPIC_API_KEY": "synthetic"})
    assert rp == rl == 1, f"§9 整批写回都被拒 = systemic、一篇没成, 两遍都该退 1: 公开 {rp!r} / 本地 {rl!r}"
    assert _done(tp) and _done(tp) == _done(tl), "§9 两遍的 Done 行要一样 (只换打印)"
    print("  §9 essence 写回被拒: 公开日志只有 APIError code=23514, 不带 note_id 和整行; 本地照旧; 退出码 / Done 行一样 ✓")


def main() -> int:
    check_sync_main()
    check_sync_side_failures()
    check_sync_inherit_reused()
    check_sync_dry_run()
    check_write_failures()
    check_read_failures()
    check_excepthook()
    check_comments()
    check_ssll()
    check_preflight_read_failure()
    check_annotate_echo()
    check_essence_write_rejected()
    print("\ncheck_public_log: 12 节全过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
