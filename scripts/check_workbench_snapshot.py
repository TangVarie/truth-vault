#!/usr/bin/env python3
"""工作台每天快照那一步的守卫 (W-63, D-169; docs/35-workbench.md 第 4 节「每天谁调快照」)。
全是合成数据: 不连库、不联网 (GitHub 的接口和 PostgREST 都换成假的)。库那一半 (函数算得对不对) 在 ci.yml 的 sql job:
scripts/check_workbench_pg.sql。

  §1 拍不拍: 只在今天 (北京日期) 定时的夜跑跑完之后、北京零点之前拍。夜跑跑完之后那一趟: 定时起的、今天起的才拍 (不查
     GitHub); 兜底定时: 今天定时的夜跑跑完了、今天还没拍好才拍, 读不到夜跑的运行记录不拍, 读不到「拍没拍」照拍; 手动: 今天
     定时的夜跑跑完了才拍, 勾了 force 照拍。按本仓实测的起跑时刻 (晚 4 到 11 小时, 夜跑跑 1 到 4 小时) 走一遍
  §2 「今天拍没拍」: 只认本 workflow 今天 (北京日期) 别的那几趟里「拍好了」那一步跑成了; 自己这一趟、昨天的、跳过的不算;
     「今天的夜跑跑完没有」: 只认 Daily TV sync 今天 (北京日期) 定时起的那一趟 status = completed (不管成没成);
     GitHub 的接口出错 → 查不到
  §3 不会变红、只打计数和状态词: 缺 secret / 没装依赖 / SQL 没跑 / 8 秒上限 / 别的错, 都是一行、退出码 0 (--strict 才非 0);
     地址、钥匙、报错正文、回包里多出来的键一个字都不出; 拍成了才往 GITHUB_OUTPUT 写 taken=true, 而且只写一次;
     没拍成时不许许诺「兜底会再试一次」
  §4 调用的样子: 走 truth_vault 的 rpc, 不传参数 (p_day 只给 CI); 回包的键、块名和 schemas/workbench_v1.sql 对得上
  §5 workflow 接线: 名字、三种触发 (夜跑按 name 认、任何结论; 兜底几趟、非整点、都排在夜跑的定时之后、北京零点之前; 手动带
     force)、把触发它的夜跑怎么起的 / 什么时候起的、force 传给脚本、自己的 concurrency、只读权限、只用两把已有的
     secret + GITHUB_TOKEN、每个 run 步骤不让 job 变红、「拍好了」那一步和脚本同名; 把 run 步骤原样丢进 bash 跑一遍
     (缺 secret 时 Summary 有那一行、退出 0、「拍好了」不跑; 手动跑的夜跑那一行、不调); 夜跑的 workflow 不碰它;
     看门狗盯它、认得它被停用
  §6 文档: docs/35 第 4、9 节写的是这份 workflow 和这套判法, 不再说「下一个 PR」、不再说北京 22:53 那一趟

反证 (改坏之后必须变红):
  ① decide() 里夜跑那一趟不看 NIGHTLY_EVENT / 不看夜跑是哪天起的 / 兜底不看夜跑跑完没有 / 读不到夜跑时照拍 /
     手动不看夜跑 / force 管到了兜底                                          → §1
  ② taken_today() 不排除自己这一趟 / 不看 conclusion / 按 UTC 日期算「今天」;
     nightly_done_today() 认了手动跑的夜跑 / 认了还在跑的 / 按 UTC 日期算     → §2
  ③ take() 把报错正文拼进短代码 / taken_lines() 原样打印回包 / 没拍成又写「会再试一次」 → §3
  ④ rpc 传了 p_day / 换了函数名                                              → §4
  ⑤ workflow 的 workflows 写成文件名 / 加 conclusion 过滤 / 兜底排到北京零点之后 / 去掉 continue-on-error /
     「拍好了」改名只改一边 / 不传 NIGHTLY_EVENT、NIGHTLY_CREATED_AT、FORCE / 看门狗 MAY_BE_OFF 去掉它 → §5
跑法: cd scripts && python check_workbench_snapshot.py
"""
from __future__ import annotations

import ast
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import types
from datetime import date, datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import workbench_snapshot as W  # noqa: E402

WF = ROOT / ".github" / "workflows" / "workbench-snapshot.yml"
SQL = ROOT / "schemas" / "workbench_v1.sql"
DOC = ROOT / "docs" / "35-workbench.md"
UTC = timezone.utc

# 合成的金丝雀: 哪一个出现在输出里都算漏
URL_CANARY = "https://canary-ref.supabase.example"
KEY_CANARY = "sb_secret_CANARYKEYVALUE0123456789"
ERR_CANARY = "CANARY_ERROR_BODY 0123456789abcdef01234567"
REPLY_CANARIES = ("CANARYNOTE01", "CANARYPROJ_phase9", "CANARYBLOCK", "CANARYACCT")
DB_ENV = {"SUPABASE_URL": URL_CANARY, "SUPABASE_SERVICE_ROLE_KEY": KEY_CANARY}


def bj(y: int, mo: int, d: int, h: int, mi: int = 0) -> datetime:
    return datetime(y, mo, d, h, mi, tzinfo=W.BJ)


def _no_leak(what: str, text: str) -> None:
    for c in (URL_CANARY, KEY_CANARY, ERR_CANARY, "CANARY_ERROR", *REPLY_CANARIES):
        assert c not in text, f"{what}: 输出里出现了 {c!r}:\n{text}"


class FakeAPIError(Exception):
    """长得像 postgrest 的 APIError: 带 code, 正文里有不该打出来的东西。"""

    def __init__(self, code: str):
        super().__init__(f"{ERR_CANARY} {URL_CANARY} {KEY_CANARY}")
        self.code = code
        self.message = ERR_CANARY


REPLY = {"day": "2026-11-28", "rule_version": "wb-v1", "projects": 5, "took_ms": 2034, "outcomes_new": 12,
         "items": {"accounts": 1234, "content_counts": 40, "content_notes": 61, "watch_24h": 9, "watch_72h": 7,
                   "exposure_hints": 61, "CANARYBLOCK": 3},
         "note_id": "CANARYNOTE01", "project_id": "CANARYPROJ_phase9", "account_id": "CANARYACCT"}


def run_main(argv, *, env, call=None, api=None, now=None):
    """跑一次 main, 回 (退出码, 打出来的字, GITHUB_OUTPUT 里写的行)。"""
    with tempfile.TemporaryDirectory() as tmp:
        out_path = Path(tmp) / "out"
        out_path.write_text("", encoding="utf-8")
        e = dict(env, GITHUB_OUTPUT=str(out_path))
        calls: list = []

        def counted():
            calls.append(1)
            return (call or (lambda: REPLY))()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = W.main(argv, call=counted, api=api, now=now, env=e)
        return rc, buf.getvalue(), out_path.read_text(encoding="utf-8").splitlines(), len(calls)


# ── 假的 GitHub (只读) ─────────────────────────────────────────────────────────
def iso(t: datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc(mo: int, d: int, h: int, mi: int = 0) -> datetime:
    return datetime(2026, mo, d, h, mi, tzinfo=UTC)


def nrun(created: datetime, status: str = "completed", event: str = "schedule", conclusion="success", rid: int = 7):
    """Daily TV sync 的一趟 (只有判法看的那几个键)。"""
    return {"id": rid, "event": event, "created_at": iso(created), "status": status,
            "conclusion": conclusion if status == "completed" else None}


def nightly_as_of(now_utc: datetime, runs) -> list:
    """runs = [(起跑 UTC, 跑完 UTC 或 None, event)] → 到 now_utc 为止 GitHub 回的样子 (新的在前)。"""
    out = []
    for i, (created, done, ev) in enumerate(runs):
        if created > now_utc:
            continue
        status = "completed" if done is not None and done <= now_utc else "in_progress"
        out.append(nrun(created, status, ev, rid=100 + i))
    return sorted(out, key=lambda r: r["created_at"], reverse=True)


def _run(rid, created_utc: str, steps):
    return rid, {"id": rid, "created_at": created_utc}, [{"steps": steps}]


def fake_api(runs=(), fail_on: str = "", nightly=None):
    """runs: 本 workflow 的几趟 (_run 的样子); nightly: Daily TV sync 回的 workflow_runs。"""
    seen: list = []

    def api(path: str):
        seen.append(path)
        if fail_on and fail_on in path:
            raise OSError("HTTP Error 502")
        if path.startswith(f"actions/workflows/{W.NIGHTLY_FILE}/"):
            assert path == f"actions/workflows/{W.NIGHTLY_FILE}/runs?event=schedule&per_page=10", path
            return {"workflow_runs": list(nightly or [])}
        if path.startswith(f"actions/workflows/{W.WORKFLOW_FILE}/runs"):
            return {"workflow_runs": [r for _i, r, _j in runs]}
        m = re.fullmatch(r"actions/runs/(\d+)/jobs\?per_page=10", path)
        assert m, f"只许读夜跑、本 workflow 的运行列表和某一趟的 job: {path}"
        return {"jobs": next(j for i, _r, j in runs if str(i) == m.group(1))}
    return api, seen


MARK_OK = [{"name": "Set up job", "conclusion": "success"},
           {"name": "拍快照 (一次 PostgREST 调用 · 不会让 job 变红)", "conclusion": "success"},
           {"name": W.MARKER_STEP, "conclusion": "success"}]
MARK_SKIPPED = MARK_OK[:2] + [{"name": W.MARKER_STEP, "conclusion": "skipped"}]
NIGHTLY_ENV = {"NIGHTLY_EVENT": "schedule", "NIGHTLY_CREATED_AT": "2026-11-28T10:50:00Z"}   # 北京 11-28 18:50 起的


# ── §1 ────────────────────────────────────────────────────────────────────────
def check_decide() -> None:
    asked: list = []

    def ans(v):
        def f():
            asked.append(1)
            return v
        return f
    up = utc(11, 28, 10, 50)
    # 夜跑跑完之后那一趟: 不查 GitHub; 定时起的、今天 (北京) 起的才拍
    for h in (19, 21, 23):
        assert W.decide("workflow_run", bj(2026, 11, 28, h), nightly=ans(False), taken=ans(True),
                        upstream_event="schedule", upstream_created=up) == ("take", None), h
    for ev in ("workflow_dispatch", "push", ""):
        assert W.decide("workflow_run", bj(2026, 11, 28, 21), nightly=ans(True), taken=ans(False),
                        upstream_event=ev, upstream_created=up) == ("skip_not_nightly", None), ev
    assert W.decide("workflow_run", bj(2026, 11, 29, 0, 18), nightly=ans(True), taken=ans(False),
                    upstream_event="schedule", upstream_created=utc(11, 28, 12, 26)) == ("skip_stale", None), "过了零点才跑完"
    assert W.decide("workflow_run", bj(2026, 11, 28, 21), nightly=ans(True), taken=ans(False),
                    upstream_event="schedule", upstream_created=None) == ("skip_stale", None), "认不出哪天起的"
    assert W.decide("workflow_run", bj(2026, 11, 28, 21), nightly=ans(True), taken=ans(False), force=True,
                    upstream_event="workflow_dispatch", upstream_created=up) == ("skip_not_nightly", None), "force 只管手动"
    assert asked == [], "夜跑跑完之后那一趟不查 GitHub"
    # 兜底: 先看夜跑, 再看拍没拍
    for done, seen, want in ((True, True, ("skip_taken", True)), (True, False, ("take", False)), (True, None, ("take", None)),
                             (False, False, ("skip_wait", None)), (None, False, ("skip_unknown", None))):
        asked.clear()
        got = W.decide("schedule", bj(2026, 11, 28, 21), nightly=ans(done), taken=ans(seen), force=True)
        assert got == want, (done, seen, got, want)
        assert len(asked) == (2 if done is True else 1), "夜跑没跑完 / 读不到就不用查拍没拍"
    # 手动: 夜跑跑完了才拍, 不查拍没拍; force 照拍、什么都不查
    for done, want in ((True, "take"), (False, "skip_wait"), (None, "skip_unknown")):
        asked.clear()
        assert W.decide("workflow_dispatch", bj(2026, 11, 29, 1), nightly=ans(done), taken=ans(True))[0] == want, done
        assert len(asked) == 1
        asked.clear()
        assert W.decide("workflow_dispatch", bj(2026, 11, 29, 1), nightly=ans(done), taken=ans(True), force=True) == ("take", None)
        assert asked == []
    assert not hasattr(W, "FALLBACK_FROM_HOUR"), "拍不拍不看钟点, 看夜跑的运行记录"

    # 按本仓实测的起跑时刻走一遍 (11-28 北京日期):
    #   夜跑 02:17 的排程 11 月 08:56–12:26 UTC 才起跑, 跑 1 到 4 小时; 兜底 03:53 / 05:53 / 07:53 晚 4 到 11 小时起跑。
    quick = [(utc(11, 28, 10, 50), utc(11, 28, 11, 48), "schedule")]          # 11-26 那样: 10:50 起跑, 58 分钟
    slow = [(utc(11, 28, 12, 26), utc(11, 28, 15, 54), "schedule")]           # 12:26 起跑, 208 分钟, 零点前 6 分钟跑完
    late = [(utc(11, 28, 12, 26), utc(11, 28, 16, 16), "schedule")]           # 过了北京零点才跑完
    took = [_run(41, "2026-11-28T11:52:00Z", MARK_OK)]                         # 夜跑跑完之后那一趟拍好了
    failed = [_run(42, "2026-11-28T11:52:00Z", MARK_SKIPPED)]                  # 夜跑跑完之后那一趟没拍成
    cases = [
        # (说明, 触发, 起跑 UTC, 夜跑, 本 workflow 今天那几趟, 额外 env, 要的动作)
        ("兜底 03:53 晚 6.6h, 夜跑还没起", "schedule", utc(11, 28, 10, 29), quick, [], {}, "skip_wait"),
        ("兜底 07:53 晚 3h, 夜跑在跑", "schedule", utc(11, 28, 10, 53), quick, [], {}, "skip_wait"),
        ("兜底 05:53 晚 6h, 夜跑那一趟没拍成", "schedule", utc(11, 28, 11, 53), quick, failed, {}, "take"),
        ("兜底 05:53 晚 6h, 已经拍好了", "schedule", utc(11, 28, 11, 53), quick, took, {}, "skip_taken"),
        ("兜底 07:53 晚 8h, 夜跑那一趟没起来", "schedule", utc(11, 28, 15, 53), quick, [], {}, "take"),
        ("兜底 05:53 晚 10.2h, 过了零点", "schedule", utc(11, 28, 16, 5), quick, [], {}, "skip_wait"),
        ("兜底 07:53 晚 11h", "schedule", utc(11, 28, 18, 53), quick, [], {}, "skip_wait"),
        ("兜底 03:53 第二天 02:33 才起", "schedule", utc(11, 29, 2, 33), quick, [], {}, "skip_wait"),
        ("兜底 07:53 晚 7.5h, 慢夜跑还在跑", "schedule", utc(11, 28, 15, 23), slow, [], {}, "skip_wait"),
        ("兜底 07:53 晚 8h, 慢夜跑刚跑完", "schedule", utc(11, 28, 15, 55), slow, [], {}, "take"),
        ("兜底 07:53 晚 8.2h, 夜跑过了零点才跑完", "schedule", utc(11, 28, 16, 5), late, [], {}, "skip_wait"),
        ("夜跑跑完之后那一趟", "workflow_run", utc(11, 28, 11, 50), quick, [],
         {"NIGHTLY_EVENT": "schedule", "NIGHTLY_CREATED_AT": "2026-11-28T10:50:00Z"}, "take"),
        ("夜跑过了零点才跑完", "workflow_run", utc(11, 28, 16, 18), late, [],
         {"NIGHTLY_EVENT": "schedule", "NIGHTLY_CREATED_AT": "2026-11-28T12:26:00Z"}, "skip_stale"),
        ("手动跑的夜跑 (北京上午, 定时那一趟之前)", "workflow_run", utc(11, 28, 1, 40), [], [],
         {"NIGHTLY_EVENT": "workflow_dispatch", "NIGHTLY_CREATED_AT": "2026-11-28T01:00:00Z"}, "skip_not_nightly"),
        ("手动跑的夜跑 (晚上)", "workflow_run", utc(11, 28, 13, 40), quick, [],
         {"NIGHTLY_EVENT": "workflow_dispatch", "NIGHTLY_CREATED_AT": "2026-11-28T13:00:00Z"}, "skip_not_nightly"),
        ("手动, 北京上午 (夜跑之前)", "workflow_dispatch", utc(11, 28, 1, 0), quick, [], {}, "skip_wait"),
        ("手动, 夜跑跑完之后", "workflow_dispatch", utc(11, 28, 13, 0), quick, took, {}, "take"),
        ("手动, 过了零点", "workflow_dispatch", utc(11, 28, 17, 0), quick, [], {}, "skip_wait"),
        ("手动, 过了零点, 勾了 force", "workflow_dispatch", utc(11, 28, 17, 0), quick, [], {"FORCE": "true"}, "take"),
        ("手动, 勾了 force 是 false", "workflow_dispatch", utc(11, 28, 17, 0), quick, [], {"FORCE": "false"}, "skip_wait"),
    ]
    words = {"skip_wait": "还没跑完", "skip_taken": "已经拍过了", "skip_stale": "过了零点", "skip_not_nightly": "不是定时起的",
             "take": "拍好了"}
    for what, ev, now_utc, night, snaps, extra, want in cases:
        api, seen = fake_api(snaps, nightly=nightly_as_of(now_utc, night))
        rc, out, outs, n = run_main(["--event", ev], env=dict(DB_ENV, **extra), api=api, now=now_utc)
        assert rc == 0 and words[want] in out and n == (1 if want == "take" else 0), (what, want, rc, out, n)
        assert outs == [f"taken={'true' if want == 'take' else 'false'}"], (what, outs)
        forced = ev == "workflow_dispatch" and extra.get("FORCE") == "true"
        assert len(out.strip().splitlines()) == ((4 if forced else 3) if want == "take" else 1), (what, out)
        assert ("勾了 force" in out) == forced, (what, out)
        if ev == "workflow_run":
            assert seen == [], f"{what}: 夜跑跑完之后那一趟不查 GitHub"
        if want == "skip_wait" and ev == "workflow_dispatch":
            assert "force" in out, f"{what}: 手动不拍时要说怎么照拍"
        _no_leak(what, out)
    print(f"  §1 只在今天定时的夜跑跑完之后、北京零点之前拍; 按实测的起跑时刻走了 {len(cases)} 种 ✓")


# ── §2 ────────────────────────────────────────────────────────────────────────
def check_taken_today() -> None:
    today = date(2026, 11, 28)
    ok, skipped = MARK_OK, MARK_SKIPPED
    # 北京今天 00:30 = UTC 昨天 16:30: 算今天
    api, _ = fake_api([_run(11, "2026-11-27T16:30:00Z", ok)])
    assert W.taken_today(api, today, "99") is True
    # UTC 今天 15:59 = 北京今天 23:59: 算今天; UTC 今天 16:01 = 北京明天: 不算
    api, _ = fake_api([_run(12, "2026-11-28T15:59:00Z", ok)])
    assert W.taken_today(api, today, "99") is True
    api, _ = fake_api([_run(13, "2026-11-28T16:01:00Z", ok)])
    assert W.taken_today(api, today, "99") is False, "按北京日期算「今天」"
    # 北京昨天 23:00 = UTC 昨天 15:00: 不算
    api, seen = fake_api([_run(14, "2026-11-27T15:00:00Z", ok)])
    assert W.taken_today(api, today, "99") is False and not any("/jobs" in p for p in seen), "昨天的不用看 job"
    # 「拍好了」被跳过 (没拍成) 不算; 自己这一趟不算
    api, _ = fake_api([_run(15, "2026-11-28T10:00:00Z", skipped)])
    assert W.taken_today(api, today, "99") is False
    api, _ = fake_api([_run(16, "2026-11-28T10:00:00Z", ok)])
    assert W.taken_today(api, today, "16") is False, "自己这一趟不算"
    # 同名但没跑成 (cancelled / None) 不算; 前一趟没拍成、后一趟拍成了 → 拍过了
    api, _ = fake_api([_run(17, "2026-11-28T10:00:00Z", ok[:2] + [{"name": W.MARKER_STEP, "conclusion": None}]),
                       _run(18, "2026-11-28T09:00:00Z", skipped)])
    assert W.taken_today(api, today, "99") is False
    api, _ = fake_api([_run(19, "2026-11-28T12:00:00Z", skipped), _run(20, "2026-11-28T11:00:00Z", ok)])
    assert W.taken_today(api, today, "99") is True
    # 接口出错 / 回包坏了 → 查不到
    api, _ = fake_api([_run(21, "2026-11-28T10:00:00Z", ok)], fail_on="/jobs")
    assert W.taken_today(api, today, "99") is None
    api, _ = fake_api([], fail_on="/runs")
    assert W.taken_today(api, today, "99") is None
    assert W.taken_today(lambda p: {"workflow_runs": "坏"}, today, "99") is None
    assert W.taken_today(lambda p: {"workflow_runs": []}, today, "99") is False

    # 今天的夜跑跑完没有: 只认今天 (北京日期) 定时起的那一趟, 跑完了就算 (不管成没成)
    def done(*runs, fail=""):
        api, _ = fake_api(nightly=list(runs), fail_on=fail)
        return W.nightly_done_today(api, today)
    assert done(nrun(utc(11, 28, 10, 50))) is True
    assert done(nrun(utc(11, 28, 10, 50), conclusion="failure")) is True, "夜跑红了也算跑完"
    assert done(nrun(utc(11, 28, 10, 50), conclusion="cancelled")) is True
    assert done(nrun(utc(11, 28, 10, 50), status="in_progress")) is False
    assert done(nrun(utc(11, 28, 10, 50), status="queued")) is False
    assert done(nrun(utc(11, 28, 10, 50), event="workflow_dispatch")) is False, "手动跑的夜跑不算"
    assert done(nrun(utc(11, 27, 15, 30))) is False, "北京昨天 23:30 起的不算"
    assert done(nrun(utc(11, 27, 16, 30))) is True, "北京今天 00:30 起的算今天"
    assert done(nrun(utc(11, 28, 16, 30))) is False, "UTC 今天 16:30 = 北京明天, 不算"
    assert done(nrun(utc(11, 28, 12, 0), status="in_progress", rid=2), nrun(utc(11, 28, 9, 0), rid=1)) is True
    assert done() is False
    assert done(nrun(utc(11, 28, 10, 50)), fail="/runs") is None
    assert W.nightly_done_today(lambda p: {"workflow_runs": "坏"}, today) is None
    assert W.nightly_done_today(lambda p: {"workflow_runs": [{"event": "schedule", "created_at": "坏", "status": "completed"}]},
                                today) is False
    # 没有 token / 仓名就不连 GitHub: 兜底和手动都读不到夜跑 → 不拍, 不调
    for ev in ("schedule", "workflow_dispatch"):
        rc, out, outs, n = run_main(["--event", ev], env=dict(DB_ENV), now=bj(2026, 11, 28, 22, 53))
        assert rc == 0 and n == 0 and "读不到夜跑的运行记录" in out and outs == ["taken=false"], (ev, rc, out, outs)
    # 读得到夜跑、读不到本 workflow 的运行记录 → 照拍, 多一行「查不到」
    api, _ = fake_api(fail_on=W.WORKFLOW_FILE, nightly=[nrun(utc(11, 28, 10, 50))])
    rc, out, outs, n = run_main(["--event", "schedule"], env=dict(DB_ENV), api=api, now=bj(2026, 11, 28, 22, 53))
    assert rc == 0 and n == 1 and "查不到今天拍没拍" in out and outs == ["taken=true"], (rc, out, outs)
    print("  §2 今天拍没拍: 北京日期、别的几趟、「拍好了」跑成了才算; 夜跑: 今天定时起的、跑完了才算; 接口出错是查不到 ✓")


# ── §3 ────────────────────────────────────────────────────────────────────────
def check_never_red() -> None:
    now = bj(2026, 11, 28, 19, 40)
    night_done = [nrun(utc(11, 28, 10, 50))]
    # 拍好了: 只有计数和状态词; 回包里多的键、认不出的块名都不出; GITHUB_OUTPUT 只写一行 taken=true
    rc, out, outs, n = run_main(["--event", "workflow_run"], env=dict(DB_ENV, **NIGHTLY_ENV), now=now)
    assert rc == 0 and n == 1 and outs == ["taken=true"], (rc, out, outs)
    assert "拍好了" in out and "北京 2026-11-28" in out and "规则 wb-v1" in out and "5 个活跃项目" in out and "2,034 毫秒" in out
    assert "账号底子 1,234" in out and "投流前后 0" in out and "认不出的块 3" in out and "12 笔" in out, out
    assert "夜跑跑完之后那一趟" in out
    _no_leak("拍好了", out)
    # 回包不是 dict / 值不是数 → 不打印
    rc, out, outs, _ = run_main(["--force"], env=dict(DB_ENV), now=now, call=lambda: [ERR_CANARY])
    assert rc == 0 and "回包认不出" in out and outs == ["taken=true"] and "勾了 force" in out, out
    _no_leak("回包认不出", out)
    weird = {"day": ERR_CANARY, "rule_version": URL_CANARY, "projects": "5", "took_ms": True, "items": {"accounts": KEY_CANARY}}
    rc, out, _, _ = run_main(["--force"], env=dict(DB_ENV), now=now, call=lambda: weird)
    assert rc == 0 and "账号底子 0" in out and "个活跃项目" not in out
    _no_leak("回包的值不对", out)

    cases = [
        ("缺 secret", {"SUPABASE_URL": URL_CANARY}, None, "没配 SUPABASE_SERVICE_ROLE_KEY", 0),
        ("没装依赖", DB_ENV, W.NoDeps(), "没装 supabase", 1),
        ("SQL 没跑 (PGRST202)", DB_ENV, FakeAPIError("PGRST202"), "还没建", 1),
        ("SQL 没跑 (42883)", DB_ENV, FakeAPIError("42883"), "还没建", 1),
        ("8 秒上限", DB_ENV, FakeAPIError("57014"), "8 秒上限 (57014)", 1),
        ("别的库错", DB_ENV, FakeAPIError("XX000"), "调用失败 (FakeAPIError:XX000)", 1),
        ("连不上", DB_ENV, ConnectionError(f"{URL_CANARY} {ERR_CANARY}"), "调用失败 (ConnectionError)", 1),
        ("钥匙格式不对", DB_ENV, RuntimeError(f"{KEY_CANARY} 不是 service_role"), "调用失败 (RuntimeError)", 1),
    ]
    retry = {"workflow_run": "兜底定时要是有一趟在北京零点前起跑会再试", "workflow_dispatch": "再点一次就是重试",
             "schedule": "后面的兜底定时要是在北京零点前起跑会再试"}
    for what, env, exc, want, ncall in cases:
        def boom(exc=exc):
            raise exc
        for ev in ("workflow_run", "workflow_dispatch", "schedule"):
            api, _ = fake_api(nightly=night_done)
            e = dict(env, **NIGHTLY_ENV)
            rc, out, outs, n = run_main(["--event", ev], env=e, api=api, now=now, call=boom)
            assert rc == 0 and want in out and outs == ["taken=false"] and n == ncall, (what, ev, rc, out, outs, n)
            assert len(out.strip().splitlines()) == 1, f"{what}: 只打一行: {out}"
            _no_leak(what, out)
            assert "会再试一次" not in out and "北京约 23 点" not in out, f"{what}: 兜底不一定赶得上, 不许许诺: {out}"
            if what in ("8 秒上限", "别的库错", "连不上", "钥匙格式不对"):
                assert retry[ev] in out, f"{what} ({ev}): 要说怎么再试: {out}"
            rc, _o, _x, _n = run_main(["--event", ev, "--strict"], env=e, api=api, now=now, call=boom)
            assert rc == 2, f"{what}: --strict 才非 0"
    # 不拍的几种: 退出 0 (--strict 也是), 不调用, taken=false, 只打一行
    api, _ = fake_api([_run(31, "2026-11-28T10:00:00Z", [{"name": W.MARKER_STEP, "conclusion": "success"}])],
                      nightly=night_done)
    skips = [("schedule", {}, api, bj(2026, 11, 28, 22, 53), "已经拍过了"),
             ("schedule", {}, api, bj(2026, 11, 29, 0, 40), "还没跑完"),
             ("schedule", {}, fake_api(fail_on="daily-sync")[0], bj(2026, 11, 28, 22, 53), "读不到夜跑的运行记录"),
             ("workflow_run", {"NIGHTLY_EVENT": "workflow_dispatch"}, None, now, "不是定时起的"),
             ("workflow_run", {"NIGHTLY_EVENT": "schedule", "NIGHTLY_CREATED_AT": "2026-11-27T12:26:00Z"}, None,
              bj(2026, 11, 28, 0, 18), "过了零点"),
             ("workflow_run", {"NIGHTLY_EVENT": "schedule", "NIGHTLY_CREATED_AT": "坏"}, None, now, "认不出"),
             ("workflow_dispatch", {}, fake_api(nightly=[])[0], now, "勾上 force")]
    for ev, extra, a, t, want in skips:
        rc, out, outs, n = run_main(["--event", ev, "--strict"], env=dict(DB_ENV, **extra), api=a, now=t)
        assert rc == 0 and n == 0 and want in out and outs == ["taken=false"], (ev, extra, rc, out, outs, n)
        assert len(out.strip().splitlines()) == 1, out
        _no_leak(want, out)
    # 兜底: 查过了今天没拍 → 拍, 不多那一行「查不到」
    api, _ = fake_api([], nightly=night_done)
    rc, out, outs, n = run_main(["--event", "schedule"], env=dict(DB_ENV), api=api, now=bj(2026, 11, 28, 22, 53))
    assert rc == 0 and n == 1 and "兜底定时" in out and "查不到" not in out and outs == ["taken=true"], (out, outs)
    # force 只认手动: 兜底勾了也照样看夜跑
    api, _ = fake_api([], nightly=[])
    rc, out, _, n = run_main(["--event", "schedule", "--force"], env=dict(DB_ENV, FORCE="true"), api=api, now=now)
    assert n == 0 and "还没跑完" in out and "force" not in out, out
    # 不认识的触发方式: 什么都不做
    rc, out, outs, n = run_main(["--event", "push"], env=dict(DB_ENV), now=now)
    assert rc == 0 and n == 0 and "不认识" in out and outs == ["taken=false"]
    # 没给 --event: 读 GITHUB_EVENT_NAME; 再没有就当手动
    rc, out, _, n = run_main([], env=dict(DB_ENV, GITHUB_EVENT_NAME="workflow_run", **NIGHTLY_ENV), now=now)
    assert n == 1 and "夜跑跑完之后" in out
    rc, out, _, n = run_main([], env=dict(DB_ENV), api=fake_api(nightly=night_done)[0], now=now)
    assert n == 1 and "(手动)" in out and "勾了 force" not in out
    # 短代码只要类名和像样的错误码
    assert W._status_of(FakeAPIError("PGRST301")) == "FakeAPIError:PGRST301"
    assert W._status_of(FakeAPIError(f"{ERR_CANARY}")) == "FakeAPIError"
    assert W._status_of(ValueError(KEY_CANARY)) == "ValueError"
    print("  §3 缺 secret / 没装依赖 / 没建 / 超时 / 别的错 / 不拍: 一行、退出 0、不漏地址钥匙正文、不许诺再试; 拍成了才写 taken=true ✓")


# ── §4 ────────────────────────────────────────────────────────────────────────
def check_call_shape() -> None:
    class Sb:
        def __init__(self):
            self.calls: list = []

        def schema(self, name):
            self._schema = name
            return self

        def rpc(self, fn, args):
            self.calls.append((self._schema, fn, args))
            return self

        def execute(self):
            return types.SimpleNamespace(data=dict(REPLY))
    import _common
    sb = Sb()
    old = _common.get_supabase_client
    try:
        _common.get_supabase_client = lambda: sb
        assert W.default_call()["projects"] == 5
    finally:
        _common.get_supabase_client = old
    assert sb.calls == [("truth_vault", "workbench_take_snapshot", {})], f"只调一次、走 truth_vault、不传 p_day: {sb.calls}"

    src = (HERE / "workbench_snapshot.py").read_text(encoding="utf-8")
    code = re.sub(r'(?s)""".*?"""', "", src)
    assert code.count(".rpc(") == 1 and "rpc(FUNCTION, {})" in code and W.FUNCTION == "workbench_take_snapshot"
    for verb in (".table(", ".upsert(", ".insert(", ".delete(", ".update(", ".storage", "execute_sql", "p_day",
                 "method=", "data=", "tempfile", ".write_text(", ".write_bytes("):
        assert verb not in code.replace("sys.path.insert(", ""), f"workbench_snapshot.py 里出现了 {verb}"
    assert len(re.findall(r"(?<![\w.])open\(", code)) == 1 and 'open(path, "a"' in code, "只往 GITHUB_OUTPUT 追加一行"
    assert code.count("https://") == 1 and "https://api.github.com/repos/" in code, "只连 GitHub 的只读接口 (库走 _common 的客户端)"

    sql = SQL.read_text(encoding="utf-8")
    assert "CREATE OR REPLACE FUNCTION truth_vault.workbench_take_snapshot(p_day DATE DEFAULT NULL)" in sql, "p_day 有缺省, 不传才行"
    assert "GRANT EXECUTE ON FUNCTION truth_vault.workbench_take_snapshot(DATE) TO service_role;" in sql
    m = re.search(r"RETURN jsonb_build_object\((.*?)\);\s*END", sql, re.S)
    assert m, "找不到快照函数的 RETURN"
    keys = set(re.findall(r"'(\w+)',", m.group(1)))
    assert keys == {"day", "rule_version", "projects", "items", "outcomes_new", "took_ms"}, f"回包的键变了: {sorted(keys)}"
    m = re.search(r"block\s+TEXT NOT NULL CHECK \(block IN \((.*?)\)\)", sql, re.S)
    assert m and set(re.findall(r"'(\w+)'", m.group(1))) == set(W.BLOCKS), "块名和 snapshot_items 的 CHECK 对不上"
    assert re.search(r"c_rule_version\s+CONSTANT TEXT\s+:= '(wb-v\d+)'", sql).group(1) and W._RULE.fullmatch("wb-v1")
    print("  §4 一次 rpc、truth_vault、不传参数; 回包的键和块名和 SQL 对得上; 不碰别的表、不写文件 (除了 GITHUB_OUTPUT) ✓")


# ── §5 ────────────────────────────────────────────────────────────────────────
def check_workflow() -> None:
    import yaml
    wf_dir = WF.parent
    raw = WF.read_text(encoding="utf-8")
    wf = yaml.safe_load(raw)
    assert wf["name"] == "Workbench snapshot"
    on = wf[True]
    assert set(on) == {"workflow_run", "schedule", "workflow_dispatch"}, set(on)
    daily_name = yaml.safe_load((wf_dir / "daily-sync.yml").read_text(encoding="utf-8"))["name"]
    assert W.NIGHTLY_FILE == "daily-sync.yml", "兜底和手动看的夜跑, 和夜跑跑完之后那一趟认的是同一个 workflow"
    assert on["workflow_run"] == {"workflows": [daily_name], "types": ["completed"]}, \
        f"夜跑跑完 (任何结论、任何分支) 都起一趟; workflows 写的是 workflow 的 name ({daily_name!r}), 不是文件名: {on['workflow_run']}"
    assert on["workflow_dispatch"] == {"inputs": {"force": {
        "description": on["workflow_dispatch"]["inputs"]["force"]["description"], "type": "boolean", "default": False}}}, \
        f"手动触发只有一个 force, 缺省不勾: {on['workflow_dispatch']}"
    crons = [c["cron"] for c in on["schedule"]]
    assert 2 <= len(crons) <= 4 and len(set(crons)) == len(crons), f"兜底一天几趟: {crons}"
    ds_cron = yaml.safe_load((wf_dir / "daily-sync.yml").read_text(encoding="utf-8"))[True]["schedule"][0]["cron"]
    ds_mi, ds_hr = (int(x) for x in ds_cron.split()[:2])
    head = raw.split("\nname:", 1)[0]
    for c in crons:
        mi, hr, *rest = c.split()
        assert rest == ["*", "*", "*"] and mi.isdigit() and hr.isdigit(), f"兜底每天一趟, 固定的分和时: {c}"
        mi, hr = int(mi), int(hr)
        assert mi % 5 != 0, f"非整点分钟 (D-064): {c}"
        assert ds_hr * 60 + ds_mi < hr * 60 + mi < 16 * 60, \
            f"兜底排在夜跑的定时 ({ds_cron}) 之后、北京零点 (16:00 UTC) 之前: 起跑只会晚不会早, 排在零点之后的永远赶不上: {c}"
        assert f"{hr:02d}:{mi:02d}" in head, f"文件头注释里的时刻和 cron 一致: {c}"
    assert "22:53" not in raw and "14:53" not in raw, "不再说北京 22:53 那一趟"
    n_slots = {2: "两", 3: "三", 4: "四"}[len(crons)]
    assert f"一天{n_slots}趟" in head, f"文件头注释说一天{n_slots}趟"

    groups = {}
    for p in sorted(wf_dir.glob("*.yml")):
        g = (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("concurrency")
        if isinstance(g, dict):
            groups.setdefault(str(g.get("group")), []).append(p.name)
    assert wf["concurrency"] == {"group": "workbench-snapshot", "cancel-in-progress": False}
    assert groups["workbench-snapshot"] == [WF.name], "concurrency 组是它自己的, 不和夜跑共用"

    assert list(wf["jobs"]) == ["snapshot"], "一个 job"
    job = wf["jobs"]["snapshot"]
    assert "if" not in job, "不按夜跑的结论过滤: 夜跑红了也拍"
    assert job["permissions"] == {"actions": "read", "contents": "read"}, "读夜跑和本 workflow 的运行记录, 只读"
    secrets = set(re.findall(r"secrets\.([A-Z_]+)", raw))
    assert secrets == {"SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "GITHUB_TOKEN"}, f"只用两把已有的 secret 和 GITHUB_TOKEN: {secrets}"
    known = set(re.findall(r"secrets\.([A-Z_]+)", (wf_dir / "daily-sync.yml").read_text(encoding="utf-8")))
    assert secrets - {"GITHUB_TOKEN"} <= known, "不加新 secret"
    assert "vars." not in raw and not any("upload-artifact" in str(s.get("uses")) for s in job["steps"])

    steps = job["steps"]
    run_steps = [s for s in steps if s.get("run")]
    snap = next(s for s in steps if s.get("id") == "snap")
    marker = steps[-1]
    assert marker["name"] == W.MARKER_STEP, f"「拍好了」那一步和 workbench_snapshot.py 的 MARKER_STEP 同名: {marker['name']!r}"
    assert sum(1 for s in steps if s.get("name") == W.MARKER_STEP) == 1
    assert re.sub(r"\s+", "", marker["if"]) == "steps.snap.outputs.taken=='true'", marker["if"]
    assert "continue-on-error" not in marker and marker["run"].startswith("echo ") and "$" not in marker["run"]
    for s in run_steps:
        if s is marker:
            continue
        assert s.get("continue-on-error") is True, f"{s.get('name')}: run 步骤不许让 job 变红"
    assert all(isinstance(s.get("timeout-minutes"), int) for s in run_steps)
    assert sum(s["timeout-minutes"] for s in run_steps) + 5 <= job["timeout-minutes"], \
        "每个 run 步骤自己的时限加起来比 job 的短 (撞 job 的时限是 cancelled, continue-on-error 管不了)"
    runs = "\n".join(s["run"] for s in run_steps)
    assert "python workbench_snapshot.py --event \"$GITHUB_EVENT_NAME\"" in snap["run"] and snap["working-directory"] == "scripts"
    assert snap["env"] == {"NIGHTLY_EVENT": "${{ github.event.workflow_run.event }}",
                           "NIGHTLY_CREATED_AT": "${{ github.event.workflow_run.created_at }}",
                           "FORCE": "${{ inputs.force }}"}, f"触发它的夜跑怎么起的、什么时候起的、force 原样传给脚本: {snap.get('env')}"
    assert "${{" not in snap["run"], "表达式只进 env, 不拼进 shell"
    assert "GITHUB_STEP_SUMMARY" in snap["run"] and "|| echo" in snap["run"]
    for bad in ("--strict", "exit 1", "2>&1", "<<", "set -x", "curl "):
        assert bad not in runs, f"workflow 里出现了 {bad}"
    assert "first_image" not in raw, "check_first_image.py 钉着: 别的 workflow 不提首图的脚本"

    # 把「拍快照」那一步原样丢进 bash: 缺 secret 时 Summary 里是那一行, 退出 0, taken=false (「拍好了」不跑)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "bin").mkdir()
        os.symlink(sys.executable, t / "bin" / "python")
        for name in ("summary", "output"):
            (t / name).write_text("", encoding="utf-8")
        env = {k: v for k, v in os.environ.items()
               if k not in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "GH_TOKEN", "GITHUB_REPOSITORY", "PYTHONPATH")}
        env = {k: v for k, v in env.items() if k not in ("NIGHTLY_EVENT", "NIGHTLY_CREATED_AT", "FORCE")}
        env.update(PATH=f"{t / 'bin'}{os.pathsep}{env.get('PATH', '')}", RUNNER_TEMP=tmp, GITHUB_EVENT_NAME="workflow_run",
                   GITHUB_STEP_SUMMARY=str(t / "summary"), GITHUB_OUTPUT=str(t / "output"),
                   NIGHTLY_EVENT="schedule", NIGHTLY_CREATED_AT=iso(datetime.now(UTC)), FORCE="")
        p = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", snap["run"]], cwd=HERE, env=env,
                           capture_output=True, text=True, timeout=120)
        summ = (t / "summary").read_text(encoding="utf-8")
        assert p.returncode == 0, (p.returncode, p.stdout, p.stderr)
        assert "没配 SUPABASE_URL、SUPABASE_SERVICE_ROLE_KEY, 没拍" in summ and summ.strip() == p.stdout.strip(), (summ, p.stdout)
        assert (t / "output").read_text(encoding="utf-8").splitlines() == ["taken=false"]
        assert "::warning::" not in p.stdout
        # 手动跑的夜跑跑完那一趟: Summary 里一行「不是定时起的」, 退出 0, 「拍好了」不跑
        for name in ("summary", "output"):
            (t / name).write_text("", encoding="utf-8")
        p = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", snap["run"]], cwd=HERE,
                           env=dict(env, NIGHTLY_EVENT="workflow_dispatch", SUPABASE_URL=URL_CANARY,
                                    SUPABASE_SERVICE_ROLE_KEY=KEY_CANARY),
                           capture_output=True, text=True, timeout=120)
        summ = (t / "summary").read_text(encoding="utf-8")
        assert p.returncode == 0 and "不是定时起的" in summ and len(summ.strip().splitlines()) == 1, (p.returncode, summ, p.stderr)
        assert (t / "output").read_text(encoding="utf-8").splitlines() == ["taken=false"]
        _no_leak("bash 里手动跑的夜跑", summ + p.stdout + p.stderr)
        # 脚本自己崩了 (这里垫一个直接退 1 的 python): 只打一行 warning, 照样退 0
        shutil.rmtree(t / "bin")
        (t / "bin").mkdir()
        (t / "bin" / "python").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        (t / "bin" / "python").chmod(0o755)
        p = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", snap["run"]], cwd=HERE, env=env,
                           capture_output=True, text=True, timeout=60)
        assert p.returncode == 0 and "::warning::工作台快照这一步没有正常结束" in p.stdout, (p.returncode, p.stdout, p.stderr)

    # 夜跑那几个 workflow 不碰它 (不共用 job、锁和行)
    for other in ("daily-sync.yml", "features-sync.yml", "first-image-sync.yml"):
        text = (wf_dir / other).read_text(encoding="utf-8")
        assert "workbench" not in text.lower(), f"{other} 不该提工作台快照"
    # 看门狗: 盯它的兜底定时; 文档写的停法是停用 workflow, 看门狗要认得 (check_sync_watchdog.py ⑭)
    wd = yaml.safe_load((wf_dir / "sync-watchdog.yml").read_text(encoding="utf-8"))
    body = next(s["run"] for s in wd["jobs"]["watch"]["steps"] if s.get("run") and "WATCHED" in s["run"])
    tree = ast.parse(textwrap.dedent(re.search(r"python - <<'PY'\n(.*?)\n\s*PY\s*$", body, re.S).group(1)))
    lit = {t.id: n.value for n in ast.walk(tree) if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    watched = {e[0]: e for e in ast.literal_eval(lit["WATCHED"])}
    assert WF.name in watched and len(watched[WF.name]) == 2, "看门狗按默认 26 小时窗口盯它"
    off = ast.literal_eval(lit["MAY_BE_OFF"])
    assert WF.name in off and not off & {"daily-sync.yml", "features-sync.yml"}, off
    print(f"  §5 workflow: 夜跑按 name 认、兜底 {len(crons)} 趟 (都在夜跑的定时之后、北京零点之前)、手动带 force; 夜跑怎么起的原样"
          "传给脚本; 自己的组、只读权限、不加 secret; 原样跑一遍不红; 看门狗盯它 ✓")


# ── §6 ────────────────────────────────────────────────────────────────────────
def check_docs() -> None:
    import yaml
    doc = DOC.read_text(encoding="utf-8")
    sec4 = doc[doc.index("**每天谁调快照**"):doc.index("**这份 SQL 就是开关。**")]
    for needle in ("`.github/workflows/workbench-snapshot.yml`", "**Workbench snapshot**", "`scripts/workbench_snapshot.py`",
                   "`SUPABASE_URL`", "`SUPABASE_SERVICE_ROLE_KEY`", "「拍好了」", "过了北京零点", "看门狗", "`force`",
                   "定时那一趟跑完之后", "手动跑的夜跑跑完不拍", "晚 4 到 11 小时", "不保证", "ON CONFLICT DO NOTHING"):
        assert needle in sec4, f"docs/35 第 4 节「每天谁调快照」里没写 {needle}"
    wf_raw = WF.read_text(encoding="utf-8")
    for c in yaml.safe_load(wf_raw)[True]["schedule"]:
        mi, hr = (int(x) for x in c["cron"].split()[:2])
        assert f"{hr:02d}:{mi:02d}" in sec4, f"docs/35 第 4 节写的兜底时刻和 cron 对不上: {c['cron']}"
    for stale in ("暂名", "22:53", "靠它补", "会再试一次"):
        assert stale not in sec4, f"docs/35 第 4 节还写着「{stale}」"
    sec9 = doc[doc.index("**和上面写的不一样的地方**"):doc.index("**11-25 本机核过的**")]
    assert "Run workflow：只在当天定时的夜跑跑完之后、北京零点之前拍得了" in sec9 and "`force`" in sec9, \
        "docs/35 第 9 节的补拍那句要说只在当天夜跑跑完之后、北京零点之前拍得了"
    assert "当天定时的夜跑跑完之后，在 SQL editor 手动跑" in sec9, "docs/35 第 9 节手动跑 SQL 那句也要说在夜跑跑完之后"
    assert "下一个 PR" not in doc, "docs/35 还在说快照的 workflow 是下一个 PR"
    sql_head = SQL.read_text(encoding="utf-8").split("BEGIN;", 1)[0]
    assert "下一个 PR" not in sql_head and "workbench-snapshot.yml" in sql_head, "SQL 文件头说的每天谁调快照要跟上"
    for text in ((HERE / "workbench_snapshot.py").read_text(encoding="utf-8").split('"""')[1], __doc__ or ""):
        for rel in set(re.findall(r"(?:scripts|schemas|docs)/[\w./-]+\.(?:py|sql|md)", text)):
            assert (ROOT / rel).is_file(), f"点名的 {rel} 不存在"
    print("  §6 docs/35 第 4、9 节和 SQL 文件头写的是这份 workflow 和这套判法 ✓")


def main() -> int:
    check_decide()
    check_taken_today()
    check_never_red()
    check_call_shape()
    check_workflow()
    check_docs()
    print("\ncheck_workbench_snapshot: 6 节全过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
