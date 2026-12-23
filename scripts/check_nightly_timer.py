#!/usr/bin/env python3
"""夜跑定时器和夜跑闸的守卫 (S-26, D-198)。全是假的 GitHub: 不联网, 不等 5 分钟。

  §1 闸 (scripts/nightly_gate.py): 手动点的照跑, 不读 GitHub; nightly 带了别的输入判红 (退出 1), 也不读 GitHub;
     按格子认 (一格 = cron 时刻起的 24 小时, 早 2 分钟以内也算; 一趟算哪一格看它自己的创建时刻):
     定时那一趟: 同一格的 nightly 入了库或还没跑完就不跑, 上一格的 nightly 不算 (定时准点、这一格没 nightly 时照跑兜底),
     nightly 被挤掉、入库之前就红了、闸说不跑的, 照跑;
     nightly 那一趟: 同一格的定时或 nightly 入了库、或者比它早起还没跑完就不跑, 上一格晚到的定时不算,
     排在它后面的那一趟和它自己不算;
     读 GitHub 出错重试 3 次 (5 / 15 / 30 秒) 后照跑、打 ::warning, 不打报错正文; GITHUB_OUTPUT 只写一行 run=;
     首图 (12-22 加) 的输入缺省值不是空的 (mode / dry_run / max_images): GitHub 原样填上的不算「带了别的输入」, 改了的算
  §2 定时器 (worker/nightly_timer.py): 没配令牌不起线程、env 不动、/health 是 off; 配了读一次就从 env 删掉,
     child_env 也去掉它, 日志只有状态词; 格子外一个请求都不发; 格子里没有就派一趟 (ref main、只带 nightly=true);
     这一格有一趟在跑或入了库就不派 (和闸同一个口径, 不转圈); 入了库的分两样说: 整趟绿 = done, 红 = failed;
     上一格晚到的定时不算; 有一趟排着 (手动点的也算) 就等,
     不把它挤掉; 刚派过 30 分钟内等; 被挤掉 / 入库之前红了再派, 一格最多 3 趟 (重启之后按运行记录数);
     别的错下一个 5 分钟再试; 401 / 403 一小时内不再试; 请求头里是令牌、报错里没有;
     定时器 + 闸 + GitHub 的定时连着走 6 天: 定时晚 22 / 25 小时, 每一格都是 nightly 跑、晚到的定时不跑 (不会锁成
     「定时器说 done、定时照旧晚」); 定时准点、哪天定时器没派, 那天定时照跑兜底;
     首图那一格 (15:37 起) 和特征层那一格重叠: 两趟各判各的, 状态两个都报; 首图连着走 6 天, 定时晚 4 / 16 / 20 小时,
     一格只真跑一趟
  §3 workflow 接线 (daily-sync.yml / features-sync.yml / first-image-sync.yml): nightly 输入、run-name 以 NIGHTLY_SUFFIX 结尾、最前面的
     gate job (5 分钟、只读、只 checkout 那一个文件、只用标准库)、干活的 job 跟着 gate、TV_SCHEDULED_RUN 带 nightly、
     每处按触发方式分支的 shell 都留着原来那句又 OR 上 TV_SCHEDULED_RUN; 入库那一步同名; 定时器的时刻和 cron 一致;
     第一步还是记开跑时刻, 用时灯还在聚合前一步; 把检查 secret、周一那两步的开头、聚合原样丢进 bash:
     nightly (手动触发 + TV_SCHEDULED_RUN=true) 和定时一样红、一样跳过、一样把 skipped 算失败, 别的手动点照旧;
     首图没有按触发方式分支的 shell, 不带 TV_SCHEDULED_RUN; nightly 真做、手动缺省干跑在 check_first_image_pass.py §7
  §4 worker: /health 有 nightly_timer (没起是 off); 真的 start() 走一遍 lifespan: 服务开着的时候定时器已经起了
     (/health 是 on)、令牌已经不在进程环境里; _run 的子进程不继承令牌

反证 (改坏之后必须变红):
  ① 闸: 定时那一趟不看 nightly / 看了手动点的 / 被挤掉的 nightly 也当入了库 / nightly 不排除自己 / 排在后面的也算 /
     不按格子、按往回看几小时认 / 按现在而不是按创建时刻定哪一格 / 没有 2 分钟的钟差 /
     nightly 带别的输入照跑 / 读不到 GitHub 就不跑 / 不重试 / 首图的缺省输入当成「带了别的输入」  → §1
  ② 定时器: 没令牌也起 / 不删 env / 格子外也读 / 派的不是 main 或多带了输入 / 在跑的也派 / 看不到这一格入库的定时 /
     上一格晚到的定时也当这一格的 / 有一趟排着也派 / 不封顶 / 401 照样每 5 分钟试 / 日志打令牌 /
     首图不派 / 两格重叠时后一个的状态盖掉前一个 / 整趟红了也写 done                        → §2
  ③ workflow: 去掉 gate 或 needs / 哪一处只认 schedule 不认 TV_SCHEDULED_RUN / run-name 改了后缀 / 入库那一步改名 /
     定时器和 cron 时刻对不上 / 开跑时刻不是第一步                                          → §3
  ④ /health 少了 nightly_timer / _run 不去掉令牌 / lifespan 不调 start / start 挪到 yield 后面 /
     start 传进去的是 env 的拷贝                                                            → §4
跑法 (在仓根或 scripts/ 下都行): python scripts/check_nightly_timer.py
"""
from __future__ import annotations

import ast
import contextlib
import io
import itertools
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import nightly_gate as ng  # noqa: E402
from worker import nightly_timer as NT  # noqa: E402

UTC = timezone.utc
WFS = ROOT / ".github" / "workflows"
TOKEN = "test-token"
NAMES = {"daily-sync.yml": "Daily TV sync", "features-sync.yml": "Features sync", "first-image-sync.yml": "First image sync"}
_ids = itertools.count(500)


def iso(t: datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def ingested(wf):
    return [{"steps": [{"name": "Set up job", "conclusion": "success"}, {"name": ng.INGEST_STEP[wf], "conclusion": "success"}]}]


NEVER_RAN = [{"steps": []}]                                     # 排队时就被挤掉: 一步都没有
NO_OP = [{"name": "gate", "steps": [{"name": "这一趟要不要真跑 (S-26 / D-198)", "conclusion": "success"}]},
         {"name": "sync", "conclusion": "skipped", "steps": []}]  # 闸说不跑: 整趟绿, 入库那一步没有


def red_early(wf):
    return [{"steps": [{"name": "Install deps (from lockfile for reproducibility)", "conclusion": "failure"},
                       {"name": ng.INGEST_STEP[wf], "conclusion": "skipped"}]}]


def mk(wf, created, kind="nightly", status="completed", conclusion="success", jobs=None, rid=None):
    """一趟运行记录。kind: nightly (tv-worker 派的) / schedule / manual (手动点的)。jobs 不给 = 入库那一步跑了。"""
    event = "schedule" if kind == "schedule" else "workflow_dispatch"
    title = NAMES[wf] + (ng.NIGHTLY_SUFFIX if kind == "nightly" else "")
    return {"id": rid if rid is not None else next(_ids), "event": event, "display_title": title,
            "created_at": iso(created), "status": status, "conclusion": conclusion if status == "completed" else None,
            "_jobs": ingested(wf) if jobs is None else jobs}


class FakeGH:
    """假的 GitHub: (method, path, body) → (状态码, JSON)。记下每一次调用。"""

    def __init__(self):
        self.runs = {wf: [] for wf in ng.INGEST_STEP}
        self.calls: list = []
        self.post = (204, None)
        self.get_error = None

    def __call__(self, method, path, body=None):
        self.calls.append((method, path, body))
        if method == "POST":
            if isinstance(self.post, Exception):
                raise self.post
            return self.post
        assert method == "GET", method
        if self.get_error is not None:
            raise self.get_error
        m = re.fullmatch(r"actions/workflows/([\w.-]+)/runs\?per_page=30", path)
        if m:
            return 200, {"workflow_runs": sorted(self.runs[m.group(1)], key=lambda r: -r["id"])}
        m = re.fullmatch(r"actions/runs/(\d+)/jobs\?per_page=10", path)
        assert m, f"只许读运行列表和某一趟的 job: {path}"
        return 200, {"jobs": next(r["_jobs"] for rs in self.runs.values() for r in rs if str(r["id"]) == m.group(1))}

    def api(self, path):
        return self("GET", path)[1]

    def posts(self):
        return [c for c in self.calls if c[0] == "POST"]


# ── §1 闸 ─────────────────────────────────────────────────────────────────────
NOW = datetime(2026, 12, 5, 2, 20, tzinfo=UTC)
DS, FS, FI = "daily-sync.yml", "features-sync.yml", "first-image-sync.yml"
NIGHTLY_IN = {"project": "", "dry_run": False, "skip_essence": False, "allow_mass_tier_flip": False,
              "nightly": True}
FI_IN = {"mode": "nightly", "dry_run": "true", "max_images": "0", "nightly": True}   # GitHub 按 workflow 的缺省值填好的样子


def decide(event, runs, *, wf=DS, inputs=None, own=None):
    gh = FakeGH()
    gh.runs[wf] = list(runs)
    got = ng.decide(event, inputs if inputs is not None else ({} if event == "schedule" else NIGHTLY_IN), wf,
                    "" if own is None else own, NOW, gh.api)
    return got[0], gh


def gate_main(argv, env, api=None):
    sleeps: list = []
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out"
        out.write_text("", encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = ng.main(argv, api=api, now=NOW, env=dict(env, GITHUB_OUTPUT=str(out)), sleep=sleeps.append)
        return rc, buf.getvalue(), out.read_text(encoding="utf-8").splitlines(), sleeps


def T(d, hh, mm):
    return datetime(2026, 12, d, hh, mm, tzinfo=UTC)


def check_gate() -> None:
    # 手动点的: 照跑, 不读 GitHub
    for inputs in ({"project": "WTG", "nightly": False}, {}, {"nightly": "false"}):
        verdict, gh = decide("workflow_dispatch", [], inputs=inputs)
        assert verdict == "run" and gh.calls == [], inputs
    # nightly 带了别的输入: 判红, 不读 GitHub
    for odd in ({"project": "WTG"}, {"dry_run": True}, {"skip_essence": "true"}, {"allow_mass_tier_flip": True},
                {"limit": "50"}):
        verdict, gh = decide("workflow_dispatch", [], inputs=dict(NIGHTLY_IN, **odd))
        assert verdict == "fail" and gh.calls == [], odd
    assert decide("workflow_dispatch", [], inputs=dict(NIGHTLY_IN, nightly="true", limit=""))[0] == "run", "缺省值照跑"
    # 首图: 缺省值不是空的, GitHub 派的时候原样填上 —— 这不算带了别的输入; 真改了的照样判红。别的 workflow 不沾它的缺省值
    assert decide("workflow_dispatch", [], wf=FI, inputs=FI_IN)[0] == "run", "首图的缺省输入不算带了别的输入"
    for odd in ({"mode": "cards"}, {"max_images": "5"}, {"dry_run": "TRUE"}):
        verdict, gh = decide("workflow_dispatch", [], wf=FI, inputs=dict(FI_IN, **odd))
        assert verdict == "fail" and gh.calls == [], odd
    assert decide("workflow_dispatch", [], inputs=dict(NIGHTLY_IN, dry_run="true"))[0] == "fail", "缺省值按 workflow 认"
    # 格子: 一格 = cron 时刻 (UTC) 起的 24 小时, 起点之前 2 分钟以内的也算; 按创建时刻认
    assert ng.slot_start(DS, T(5, 2, 17)) == T(5, 2, 17) == ng.slot_start(DS, T(5, 23, 59)) == ng.slot_start(DS, T(6, 2, 14))
    assert ng.slot_start(DS, T(5, 2, 15)) == T(5, 2, 17) and ng.slot_start(DS, T(5, 2, 14)) == T(4, 2, 17)
    assert ng.slot_start(FS, T(5, 12, 0)) == T(4, 12, 47) and ng.slot_start(FS, T(5, 12, 47)) == T(5, 12, 47)
    assert ng.slot_start(DS, T(5, 2, 20).astimezone(timezone(timedelta(hours=8)))) == T(5, 2, 17), "北京时间的时刻也按 UTC 认"
    # 定时那一趟: 只认同一格里的 nightly (按它自己的创建时刻定哪一格)
    n4, n5 = T(4, 2, 20), T(5, 2, 20)                             # 12-04、12-05 那一格的 nightly
    cases = [
        ("晚 22 小时 (落在下一格之前): 这一格的 nightly 入了库", T(5, 0, 17), [mk(DS, n4)], "skip"),
        ("晚 22 小时: nightly 排着队", T(5, 0, 17), [mk(DS, n4, status="queued")], "skip"),
        ("晚 22 小时: nightly 被挤掉", T(5, 0, 17), [mk(DS, n4, conclusion="cancelled", jobs=NEVER_RAN)], "run"),
        ("晚 22 小时: nightly 入库之前就红了", T(5, 0, 17), [mk(DS, n4, conclusion="failure", jobs=red_early(DS))], "run"),
        ("晚 22 小时: nightly 自己闸说不跑", T(5, 0, 17), [mk(DS, n4, jobs=NO_OP)], "run"),
        ("晚 22 小时: nightly 红了但入库跑了", T(5, 0, 17), [mk(DS, n4, conclusion="failure")], "skip"),
        ("晚 25 小时 (过了下一格): 新一格的 nightly 入了库", T(5, 3, 17), [mk(DS, n5)], "skip"),
        ("晚 25 小时: 只有上一格的 nightly", T(5, 3, 17), [mk(DS, n4)], "run"),
        ("准点: 只有上一格的 nightly (这一格令牌过期 / worker 停了)", T(5, 2, 57), [mk(DS, n4)], "run"),
        ("准点: 这一格的 nightly 入了库", T(5, 2, 57), [mk(DS, n5)], "skip"),
        ("准点: nightly 早 1 分钟 (钟差)", T(5, 2, 57), [mk(DS, T(5, 2, 16))], "skip"),
        ("手动点的入了库 (不算)", T(5, 2, 57), [mk(DS, T(5, 2, 30), kind="manual")], "run"),
        ("别的定时入了库 (不归闸管)", T(5, 2, 57), [mk(DS, T(5, 2, 30), kind="schedule")], "run"),
        ("什么都没有", T(5, 2, 57), [], "run"),
    ]
    for what, born, runs, want in cases:
        verdict, _ = decide("schedule", runs + [mk(DS, born, kind="schedule", status="in_progress", rid=999)], own=999)
        assert verdict == want, ("定时", what, verdict)
    assert decide("schedule", [mk(DS, T(5, 2, 18))], own=999)[0] == "skip", "列表里没有自己: 按现在定哪一格"
    assert decide("schedule", [mk(DS, n4)], own=999)[0] == "run"
    own = mk(DS, n5, status="in_progress", rid=900)
    assert decide("schedule", [mk(DS, NOW, kind="schedule", status="in_progress", rid=900)], own=900)[0] == "run"
    # nightly 那一趟: 只认同一格里的定时和 nightly, 排除自己; 还没跑完的只认比它早起的
    cases = [
        ("上一格晚到的定时 (02:17 之前起) 入了库", [mk(DS, T(5, 0, 17), kind="schedule")], "run"),
        ("这一格晚到的定时 (02:17 之后起) 入了库", [mk(DS, T(5, 2, 18), kind="schedule")], "skip"),
        ("这一格的定时早 1 分钟起 (钟差)", [mk(DS, T(5, 2, 16), kind="schedule")], "skip"),
        ("这一格早一趟 nightly 入了库", [mk(DS, T(5, 2, 18))], "skip"),
        ("上一格的 nightly 入了库", [mk(DS, n4)], "run"),
        ("定时闸说不跑", [mk(DS, T(5, 2, 18), kind="schedule", jobs=NO_OP)], "run"),
        ("早起的定时还在跑", [mk(DS, T(5, 2, 18), kind="schedule", status="in_progress", rid=800)], "skip"),
        ("早起的 nightly 排着队", [mk(DS, T(5, 2, 19), status="queued", rid=899)], "skip"),
        ("后起的定时排在它后面", [mk(DS, NOW, kind="schedule", status="pending", rid=901)], "run"),
        ("手动点的入了库", [mk(DS, T(5, 2, 19), kind="manual")], "run"),
        ("nightly 被挤掉", [mk(DS, T(5, 2, 18), conclusion="cancelled", jobs=NEVER_RAN)], "run"),
    ]
    for what, runs, want in cases:
        verdict, _ = decide("workflow_dispatch", runs + [own], own=900)
        assert verdict == want, ("nightly", what, verdict)
    verdict, gh = decide("workflow_dispatch", [dict(own, status="completed", conclusion="success")], own=900)
    assert verdict == "run" and not any("/jobs" in c[1] for c in gh.calls), "自己那一趟不算"
    # features-sync 认它自己的格子 (12:47) 和入库那一步
    fs_own = mk(FS, T(5, 13, 30), kind="schedule", status="in_progress", rid=999)
    assert decide("schedule", [mk(FS, T(5, 12, 50)), fs_own], wf=FS, own=999)[0] == "skip"
    assert decide("schedule", [mk(FS, T(5, 12, 40)), fs_own], wf=FS, own=999)[0] == "run", "按 features-sync 的格子认"
    assert decide("schedule", [mk(FS, T(5, 12, 50), jobs=ingested(DS)), fs_own], wf=FS, own=999)[0] == "run", \
        "入库那一步按 workflow 认"

    # main(): 写 GITHUB_OUTPUT、退出码、重试、fail-open
    env = {"GITHUB_EVENT_NAME": "schedule", "GATE_INPUTS": "{}", "GITHUB_RUN_ID": "999"}
    gh = FakeGH()
    gh.runs[DS] = [mk(DS, T(5, 2, 18))]
    rc, out, outs, sleeps = gate_main([DS], env, api=gh.api)
    assert rc == 0 and outs == ["run=false"] and "::notice" in out and sleeps == [], out
    gh.runs[DS] = []
    rc, out, outs, _ = gate_main([DS], env, api=gh.api)
    assert rc == 0 and outs == ["run=true"] and "::" not in out, out
    rc, out, outs, _ = gate_main([DS], dict(env, GITHUB_EVENT_NAME="workflow_dispatch",
                                            GATE_INPUTS=json.dumps(dict(NIGHTLY_IN, dry_run=True))), api=gh.api)
    assert rc == 1 and outs == ["run=false"] and "::error" in out and "dry_run" in out, out
    calls: list = []

    def broken(path):
        calls.append(path)
        raise RuntimeError(f"HTTP Error 502 {TOKEN} body")
    rc, out, outs, sleeps = gate_main([DS], env, api=broken)
    assert rc == 0 and outs == ["run=true"] and sleeps == list(ng.RETRY_SLEEPS) == [5, 15, 30] and len(calls) == 4, out
    assert "::warning" in out and "RuntimeError" in out and TOKEN not in out and "502" not in out, out
    flaky = iter([RuntimeError("x")])

    def once(path):
        e = next(flaky, None)
        if e:
            raise e
        return gh.api(path)
    gh.runs[DS] = [mk(DS, T(5, 2, 18))]
    rc, out, outs, sleeps = gate_main([DS], env, api=once)
    assert rc == 0 and outs == ["run=false"] and sleeps == [5] and "::warning" not in out, out
    # 没有令牌: 不等, 照跑; 手动点的照跑不打 warning; nightly 带了别的输入照样判红
    rc, out, outs, sleeps = gate_main([DS], env)
    assert rc == 0 and outs == ["run=true"] and sleeps == [] and "::warning" in out, out
    rc, out, outs, _ = gate_main([FS], dict(env, GITHUB_EVENT_NAME="workflow_dispatch", GATE_INPUTS="null"))
    assert rc == 0 and outs == ["run=true"] and "::warning" not in out, out
    rc, out, outs, _ = gate_main([FS], dict(env, GITHUB_EVENT_NAME="workflow_dispatch",
                                            GATE_INPUTS='{"nightly": true, "limit": "9"}'))
    assert rc == 1 and outs == ["run=false"], out
    with contextlib.redirect_stderr(io.StringIO()):
        try:
            ng.main(["workbench-snapshot.yml"], api=gh.api, env={})
            raise AssertionError("认不出的 workflow 该退出")
        except SystemExit as e:
            assert e.code == 2
    # 只用标准库 (gate 那个 job 不装依赖)
    tree = ast.parse((HERE / "nightly_gate.py").read_text(encoding="utf-8"))
    mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    mods |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert mods <= set(sys.stdlib_module_names), f"nightly_gate.py 只许用标准库: {sorted(mods - set(sys.stdlib_module_names))}"
    print("  §1 闸: 手动照跑; nightly 带别的输入判红; 按格子认 (cron 时刻起 24 小时、按创建时刻): 定时只看同一格的 nightly,"
          " nightly 只看同一格的定时和 nightly、排除自己和后起的; 读不到重试 3 次后照跑 ✓")


# ── §2 定时器 ─────────────────────────────────────────────────────────────────
class Logs(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines: list = []

    def emit(self, record):
        self.lines.append(record.getMessage())


def timer(gh, clock):
    return NT.NightlyTimer(gh, gate=ng, now=lambda: clock[0])


def check_timer() -> None:
    logs = Logs()
    log = logging.getLogger("tv-worker.nightly")
    log.addHandler(logs)
    log.setLevel(logging.DEBUG)
    try:
        _check_timer(logs)
    finally:
        log.removeHandler(logs)
        NT._timer = None
    for line in logs.lines:
        assert TOKEN not in line and "Bearer" not in line, line
        assert re.fullmatch(r"nightly timer: (on|could not start|[\w-]+\.yml \w+)", line), f"日志只有状态词: {line}"
    print("  §2 定时器: 没令牌不起; 令牌读一次就删; 格子外不发请求; 没有就派 (main、只带 nightly); 在跑 / 入库不派 (跑成 done、跑红 failed);"
          " 被挤掉再派、一格最多 3 趟; 401 一小时不试; 日志只有状态词 ✓")


def _check_timer(logs) -> None:
    day = datetime(2026, 12, 5, tzinfo=UTC)
    at = lambda hh, mm=0: day.replace(hour=hh, minute=mm)  # noqa: E731
    # 没配令牌: 不起, env 一个字都不动, 没有线程
    NT._timer = None
    for env in ({"A": "1"}, {"A": "1", NT.TOKEN_ENV: ""}, {"A": "1", NT.TOKEN_ENV: "   "}):
        before = dict(env)
        assert NT.start(env, http_factory=lambda t: (_ for _ in ()).throw(AssertionError("不该建客户端"))) is False
        assert env == before and NT.status() == "off"
    assert not any(t.name == "nightly-timer" for t in threading.enumerate())
    # 配了: 读一次就删; 再起不起第二个
    got: list = []
    env = {"A": "1", NT.TOKEN_ENV: TOKEN}
    assert NT.start(env, http_factory=lambda t: got.append(t) or FakeGH(), run_thread=False) is True
    assert env == {"A": "1"} and got == [TOKEN] and NT.status() == "on"
    again = {NT.TOKEN_ENV: TOKEN}
    assert NT.start(again, http_factory=lambda t: FakeGH(), run_thread=False) is False and again == {NT.TOKEN_ENV: TOKEN}
    NT._timer = None
    env = {NT.TOKEN_ENV: TOKEN}
    assert NT.start(env, http_factory=lambda t: (_ for _ in ()).throw(RuntimeError(t))) is False and env == {}
    assert NT.status() == "off" and logs.lines[-1] == "nightly timer: could not start"
    # 起线程: 守护线程, 名字 nightly-timer
    NT._timer = None
    quiet = FakeGH()
    assert NT.start({NT.TOKEN_ENV: TOKEN}, http_factory=lambda t: quiet) is True
    th = [t for t in threading.enumerate() if t.name == "nightly-timer"]
    assert len(th) == 1 and th[0].daemon
    NT._timer = None
    assert NT.child_env({"A": "1", NT.TOKEN_ENV: TOKEN}) == {"A": "1"}
    os.environ[NT.TOKEN_ENV] = TOKEN
    try:
        assert NT.TOKEN_ENV not in NT.child_env() and "PATH" in NT.child_env()
    finally:
        os.environ.pop(NT.TOKEN_ENV, None)

    # 格子外: 一个请求都不发
    gh, clock = FakeGH(), [at(1)]
    t = timer(gh, clock)
    for hh, mm in ((0, 0), (1, 0), (2, 16), (10, 17), (12, 46), (23, 37), (23, 59)):
        clock[0] = at(hh, mm)
        t.tick()
    assert gh.calls == [] and t.status == "on", gh.calls
    # 格子里没有就派一趟: ref main, 只带 nightly=true
    clock[0] = at(2, 20)
    t.tick()
    assert gh.posts() == [("POST", f"actions/workflows/{DS}/dispatches", {"ref": "main", "inputs": {"nightly": "true"}})]
    assert t.status == f"{DS} dispatched" and NT.status() == "off"
    # 刚派过、列表里还没看到: 等
    clock[0] = at(2, 25)
    t.tick()
    assert len(gh.posts()) == 1 and t.status == f"{DS} waiting"
    # 看到了, 在跑: 不派
    first = mk(DS, at(2, 21), status="in_progress")
    gh.runs[DS].append(first)
    clock[0] = at(2, 30)
    t.tick()
    assert len(gh.posts()) == 1 and t.status == f"{DS} running"
    # 被挤掉 (一步没跑): 再派; 再被挤掉: 再派; 第三趟也没成: 不再派
    first.update(status="completed", conclusion="cancelled", _jobs=NEVER_RAN)
    for k, (hh, mm) in enumerate(((2, 45), (3, 30), (4, 30))):
        clock[0] = at(hh, mm)
        t.tick()
        if k < 2:
            assert len(gh.posts()) == k + 2 and t.status == f"{DS} dispatched", (k, t.status)
            gh.runs[DS].append(mk(DS, at(hh, mm + 1), conclusion="failure", jobs=red_early(DS)))
    assert len(gh.posts()) == 3 and t.status == f"{DS} gave_up", t.status
    # 重启之后: 照运行记录数, 不多派
    t2 = timer(gh, clock)
    t2.tick()
    assert len(gh.posts()) == 3 and t2.status == f"{DS} gave_up"
    # 入了库: done, 这一格不再读
    gh.runs[DS].append(mk(DS, at(4, 0)))
    t2.tick()
    n = len(gh.calls)
    clock[0] = at(5, 0)
    t2.tick()
    assert t2.status == f"{DS} done" and len(gh.calls) == n, "入了库这一格不再读"

    # 12-22: 入库那一步跑了、整趟是红的 → failed, 不是 done; 照旧不再派, 这一格也不再读; 下一格从头判
    for concl in ("failure", "cancelled", "timed_out"):
        gh, clock = FakeGH(), [at(4, 10)]
        gh.runs[DS].append(mk(DS, at(2, 21), conclusion=concl, jobs=ingested(DS)))
        t = timer(gh, clock)
        t.tick()
        assert t.status == f"{DS} failed" and gh.posts() == [], (concl, t.status)
        assert logs.lines[-1] == f"nightly timer: {DS} failed", logs.lines[-1]
        n = len(gh.calls)
        clock[0] = at(4, 15)
        t.tick()
        assert t.status == f"{DS} failed" and len(gh.calls) == n, "跑红的那一格也不再读"
        gh.runs[DS].append(mk(DS, at(2, 18) + timedelta(days=1)))
        clock[0] = at(2, 30) + timedelta(days=1)
        t.tick()
        assert t.status == f"{DS} done", ("第二天跑成了", t.status)

    # 和闸同一个口径 (同一格): 这一格里有定时入了库 / 还在跑 → 不派; 上一格晚到的定时、闸说不跑的、手动点的、
    # 昨天那一格的 nightly 不算; 有一趟排着 (什么触发的都算) → 等, 这时派会把它挤掉
    for what, runs, want in (
            ("上一格晚到的定时 (02:17 之前起) 入了库", [mk(DS, at(0, 17), kind="schedule")], "dispatched"),
            ("上一格晚到的定时 (02:17 之前起) 还在跑", [mk(DS, at(1), kind="schedule", status="in_progress")],
             "dispatched"),
            ("这一格晚到的定时 (02:17 之后起) 入了库", [mk(DS, at(2, 18), kind="schedule")], "done"),
            ("这一格的定时早 1 分钟起 (钟差)", [mk(DS, at(2, 16), kind="schedule")], "done"),
            ("这一格晚到的定时入了库、整趟红", [mk(DS, at(2, 18), kind="schedule", conclusion="failure")], "failed"),
            ("昨天那一格红了, 不算今天的", [mk(DS, at(2, 18) - timedelta(days=1), conclusion="failure")], "dispatched"),
            ("这一格的定时还在跑", [mk(DS, at(2, 18), kind="schedule", status="in_progress")], "running"),
            ("定时闸说不跑", [mk(DS, at(2, 18), kind="schedule", jobs=NO_OP)], "dispatched"),
            ("手动点的在跑, 没有排着的", [mk(DS, at(2), kind="manual", status="in_progress")], "dispatched"),
            ("手动点的在跑, 后面又排着一趟手动的", [mk(DS, at(2), kind="manual", status="in_progress"),
                                              mk(DS, at(2, 10), kind="manual", status="pending")], "waiting"),
            ("手动点的排着队等机器", [mk(DS, at(2, 10), kind="manual", status="queued")], "waiting"),
            ("上一格晚到的定时排着", [mk(DS, at(1), kind="schedule", status="pending")], "waiting"),
            ("手动点的入了库", [mk(DS, at(1), kind="manual")], "dispatched"),
            ("昨天那一格的 nightly", [mk(DS, at(2, 18) - timedelta(days=1))], "dispatched"),
            ("这一格被挤掉了 3 趟 (重启之前派的)", [mk(DS, at(2, 18 + i), conclusion="cancelled", jobs=NEVER_RAN)
                                              for i in range(3)], "gave_up"),
            ("这一格被挤掉了 1 趟", [mk(DS, at(2, 18), conclusion="cancelled", jobs=NEVER_RAN)], "dispatched")):
        gh, clock = FakeGH(), [at(2, 20)]
        gh.runs[DS] = runs
        t = timer(gh, clock)
        t.tick()
        assert t.status == f"{DS} {want}", (what, t.status)
        assert len(gh.posts()) == (want == "dispatched"), (what, gh.posts())
    # features-sync 那一格
    gh, clock = FakeGH(), [at(12, 50)]
    timer(gh, clock).tick()
    assert [c[1] for c in gh.posts()] == [f"actions/workflows/{FS}/dispatches"]
    assert all(FS in c[1] or "/jobs" in c[1] for c in gh.calls)
    # 首图那一格 (15:37 起): 12:47 那一格还没过 (到 20:47), 两趟各判各的, 状态两个都报
    gh, clock = FakeGH(), [at(15, 36)]
    gh.runs[FS].append(mk(FS, at(12, 50)))
    t = timer(gh, clock)
    t.tick()
    assert t.status == f"{FS} done" and gh.posts() == [], "15:37 之前不派首图"
    clock[0] = at(15, 37)
    t.tick()
    assert gh.posts() == [("POST", f"actions/workflows/{FI}/dispatches", {"ref": "main", "inputs": {"nightly": "true"}})]
    assert t.status == f"{FS} done · {FI} dispatched", t.status
    gh.runs[FI].append(mk(FI, at(15, 38)))
    clock[0] = at(16, 10)
    t.tick()
    assert len(gh.posts()) == 1 and t.status == f"{FS} done · {FI} done", ("首图跑过了, 这一格不再派", t.status)
    clock[0] = at(20, 47)
    t.tick()
    assert len(gh.posts()) == 1 and t.status == f"{FI} done", ("特征层那一格过了", t.status)
    # 特征层派不出去 (gave_up) 的时候, 首图正常不许把它盖掉
    gh, clock = FakeGH(), [at(15, 40)]
    gh.runs[FS] = [mk(FS, at(12, 50 + i), conclusion="cancelled", jobs=NEVER_RAN) for i in range(3)]
    gh.runs[FI] = [mk(FI, at(15, 38))]
    t = timer(gh, clock)
    t.tick()
    assert t.status == f"{FS} gave_up · {FI} done", t.status
    # 首图被停用了 (文档写的停法): 派不出去, 只记 error, 不碍着别的那一趟
    gh, clock = FakeGH(), [at(15, 40)]
    gh.runs[FS] = [mk(FS, at(12, 50))]
    gh.post = NT.HttpError(422)
    t = timer(gh, clock)
    t.tick()
    assert t.status == f"{FS} done · {FI} error" and t._rejected_until is None, t.status

    # 出错: 别的错下一个 5 分钟再试; 401 / 403 一小时内不再试
    gh, clock = FakeGH(), [at(2, 20)]
    t = timer(gh, clock)
    gh.post = NT.HttpError(500)
    t.tick()
    assert t.status == f"{DS} error"
    gh.post = (204, None)
    clock[0] = at(2, 25)
    t.tick()
    assert t.status == f"{DS} dispatched" and len(gh.posts()) == 2
    for err in (OSError("down"), ValueError("bad json")):
        gh, clock = FakeGH(), [at(2, 20)]
        gh.get_error = err
        t = timer(gh, clock)
        t.tick()
        assert t.status == f"{DS} error" and gh.posts() == []
        gh.get_error = None
        clock[0] = at(2, 25)
        t.tick()
        assert t.status == f"{DS} dispatched"
    gh, clock = FakeGH(), [at(2, 20)]
    t = timer(gh, clock)
    gh.post = (200, None)
    t.tick()
    assert t.status == f"{DS} dispatched"
    for where, status in (("GET", 401), ("POST", 403)):
        gh, clock = FakeGH(), [at(2, 20)]
        t = timer(gh, clock)
        if where == "GET":
            gh.get_error = NT.HttpError(status)
        else:
            gh.post = NT.HttpError(status)
        t.tick()
        assert t.status == f"{DS} token_rejected", (where, t.status)
        gh.get_error, gh.post = None, (204, None)
        n = len(gh.calls)
        clock[0] = at(3, 15)
        t.tick()
        assert len(gh.calls) == n and t.status == f"{DS} token_rejected", "一小时内不再试"
        clock[0] = at(3, 25)
        t.tick()
        assert t.status == f"{DS} dispatched", (where, t.status)
    gh, clock = FakeGH(), [at(2, 20)]
    t = timer(gh, clock)
    gh.post = (422, None)
    t.tick()
    assert t.status == f"{DS} error"

    # 连着走几天 (定时器 + 闸 + GitHub 的定时一起): 定时晚 22 小时 (落在下一格之前) 或 25 小时 (过了下一格), 每一格都是
    # nightly 跑, 晚到的定时不跑; 第一天上一格晚到的定时已经跑过, 这一格照样派 (多一趟, 只这一天)。定时准点、哪天定时器
    # 没派 (令牌过期 / worker 停了), 那天定时照跑兜底, 别的天定时不跑。
    one_each = [(d, "nightly") for d in range(1, 7)]
    assert simulate(22) == [(30, "schedule")] + one_each, simulate(22)
    assert simulate(25) == one_each, simulate(25)
    assert simulate(0.5, off=(3,)) == [(1, "nightly"), (2, "nightly"), (3, "schedule")] + one_each[3:], \
        simulate(0.5, off=(3,))
    # 首图: 12 月实测晚 4–20 小时, 都是一格只真跑一趟 (钱的上限按一趟算); 第一天多出来的是上一格晚到的那一趟
    for late in (4, 16, 20):
        first = [(30, "schedule")] if 15.62 + late >= 24 else []
        assert simulate(late, wf=FI) == first + one_each, (late, simulate(late, wf=FI))

    # 真的那个客户端: 请求头带令牌, 报错只带状态码 (不带正文、不带令牌)
    seen: list = []

    class Resp:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b""
    real = NT.urllib.request.urlopen
    try:
        NT.urllib.request.urlopen = lambda req, timeout=None: seen.append(req) or Resp()
        call = NT.github_http(TOKEN)
        assert call("POST", f"actions/workflows/{DS}/dispatches", {"ref": "main"}) == (204, None)
        req = seen[0]
        assert req.full_url == f"https://api.github.com/repos/{NT.REPO}/actions/workflows/{DS}/dispatches"
        assert req.get_method() == "POST" and req.get_header("Authorization") == f"Bearer {TOKEN}"
        assert json.loads(req.data) == {"ref": "main"}

        def deny(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(f"{TOKEN} body".encode()))
        NT.urllib.request.urlopen = deny
        try:
            call("GET", f"actions/workflows/{DS}/runs?per_page=30")
            raise AssertionError("401 该抛 HttpError")
        except NT.HttpError as e:
            assert e.status == 401 and str(e) == "HTTP 401" and e.__suppress_context__, e
    finally:
        NT.urllib.request.urlopen = real
    src = (ROOT / "worker" / "nightly_timer.py").read_text(encoding="utf-8")
    for args in re.findall(r"logger\.\w+\((.*)\)", src):
        assert "token" not in args.lower() and "exc" not in args, f"日志只打状态词: {args}"
    assert NT.REPO == "TangVarie/truth-vault" and NT.TICK_S == 300 and NT.WINDOW == timedelta(hours=8)


def simulate(late_h, days=6, off=(), wf=DS):
    """12-01 起连着走 days 天: 定时器每 5 分钟 tick 一次 (off 里那几号不 tick), GitHub 的定时每天晚 late_h 小时才起
    (12-01 那一格之前那一趟也算上: 令牌刚配上时上一格晚到的定时已经跑过)。派出去的 nightly 和定时那一趟都过闸,
    闸说跑就当它马上跑完、入了库。→ 真跑了的 [(哪一格的日子, schedule / nightly)]。"""
    gh, t0 = FakeGH(), datetime(2026, 12, 1, tzinfo=UTC)
    clock = [t0]
    tm = timer(gh, clock)
    hh, mm = ng.SLOT[wf]
    events = [(t0 + timedelta(days=d, hours=hh + late_h, minutes=mm), "schedule") for d in range(-1, days)]
    events += [(t0 + timedelta(minutes=5 * i + 3), "tick") for i in range(days * 288)]
    ran: list = []
    for when, what in sorted(events):
        if not t0 <= when < t0 + timedelta(days=days):
            continue
        clock[0] = when
        if what == "tick":
            if when.day in off:
                continue
            n = sum(wf in c[1] for c in gh.posts())
            tm.tick()
            if sum(wf in c[1] for c in gh.posts()) == n:
                continue
        kind = "nightly" if what == "tick" else "schedule"
        run = mk(wf, when, kind=kind, status="in_progress")
        gh.runs[wf].append(run)
        verdict, _ = ng.decide("workflow_dispatch" if kind == "nightly" else "schedule",
                               (FI_IN if wf == FI else NIGHTLY_IN) if kind == "nightly" else {}, wf, run["id"], when, gh.api)
        run.update(status="completed", conclusion="success", _jobs=ingested(wf) if verdict == "run" else NO_OP)
        if verdict == "run":
            ran.append((ng.slot_start(wf, when).day, kind))
    return ran


# ── §3 workflow 接线 ──────────────────────────────────────────────────────────
def render(script: str, event: str, outcome: str = "success") -> str:
    s = script.replace("${{ github.event_name }}", event)
    s = re.sub(r"\$\{\{ steps\.\w+\.outcome \}\}", outcome, s)
    assert "${{" not in re.sub(r"\$\{\{ github\.(repository|run_id) \}\}", "", s), "还有没替掉的表达式"
    return re.sub(r"\$\{\{ github\.(repository|run_id) \}\}", "x", s)


def bash(script: str, env: dict, path_dir: str = "") -> tuple[int, str]:
    e = {k: v for k, v in os.environ.items() if not k.startswith(("SUPABASE", "ANTHROPIC", "FEISHU", "WORKER"))}
    e.update(env)
    if path_dir:
        e["PATH"] = f"{path_dir}{os.pathsep}{e.get('PATH', '')}"
    p = subprocess.run(["bash", "-e", "-c", script], env=e, capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout + p.stderr


def check_workflows() -> None:
    import yaml
    assert set(ng.SLOT) == set(ng.INGEST_STEP) and not hasattr(NT, "SLOTS"), "格子的时刻只在闸那边一份"
    assert set(ng.SLOT) == {DS, FS, FI} and set(ng.INPUT_DEFAULTS) <= set(ng.SLOT)
    groups: set[str] = set()
    for wf, job_name in ((DS, "sync"), (FS, "features"), (FI, "first-image")):
        raw = (WFS / wf).read_text(encoding="utf-8")
        y = yaml.safe_load(raw)
        nightly = y[True]["workflow_dispatch"]["inputs"]["nightly"]
        assert nightly["type"] == "boolean" and nightly["default"] is False and "tv-worker" in nightly["description"]
        # 定时器只带 nightly=true, 别的输入 GitHub 按 workflow 的缺省值填: 填出来的样子闸要放行
        declared = {k: v.get("default") for k, v in y[True]["workflow_dispatch"]["inputs"].items() if k != "nightly"}
        assert ng.INPUT_DEFAULTS.get(wf, {}) == {k: v for k, v in declared.items() if v not in ng.DEFAULTS}, \
            f"{wf}: 输入的缺省值和 nightly_gate.INPUT_DEFAULTS 对不上 (nightly 会被闸判红): {declared}"
        assert decide("workflow_dispatch", [], wf=wf, inputs=dict(declared, nightly=True))[0] == "run", wf
        m = re.fullmatch(r"\$\{\{ inputs\.nightly && '([^']+)' \|\| github\.workflow \}\}", y.get("run-name", ""))
        assert m and m.group(1).endswith(ng.NIGHTLY_SUFFIX) and not y["name"].endswith(ng.NIGHTLY_SUFFIX), \
            f"{wf}: run-name 在 nightly 时以「{ng.NIGHTLY_SUFFIX}」结尾, 别的照旧: {y.get('run-name')}"
        hh, mm = ng.SLOT[wf]
        assert y[True]["schedule"] == [{"cron": f"{mm} {hh} * * *"}], f"{wf}: 格子 (定时器和闸) 的时刻和 cron 对不上"
        # 准点那趟在跑的时候晚到的定时来了, 只许排队: 取消掉它的话, 闸看到它没跑完又会放行自己, 一晚付两份钱
        c = y["concurrency"]
        assert c["group"] and c["cancel-in-progress"] is False, f"{wf}: 晚到的定时不许取消正在跑的那一趟: {c}"
        groups.add(c["group"])
        jobs = y["jobs"]
        assert list(jobs)[0] == "gate" and len(jobs) == 2, f"{wf}: 最前面是 gate: {list(jobs)}"
        g = jobs["gate"]
        assert g["runs-on"] == "ubuntu-latest" and g["timeout-minutes"] == 5, g
        assert g["permissions"] == {"actions": "read", "contents": "read"}, g["permissions"]
        assert g["outputs"] == {"run": "${{ steps.gate.outputs.run }}"}
        co, st = g["steps"]
        assert co["uses"] == "actions/checkout@v4" and co["with"] == {"sparse-checkout": "scripts/nightly_gate.py",
                                                                      "sparse-checkout-cone-mode": False}, co
        assert st["id"] == "gate" and st["run"].strip() == f"python3 scripts/nightly_gate.py {wf}", st
        assert st["env"] == {"GH_TOKEN": "${{ secrets.GITHUB_TOKEN }}", "GATE_INPUTS": "${{ toJSON(inputs) }}"}, st["env"]
        assert set(st) == {"name", "id", "env", "run"}, sorted(st)
        job = jobs[job_name]
        assert job["needs"] == "gate" and job["if"] == "needs.gate.outputs.run == 'true'", (wf, job.get("needs"), job.get("if"))
        if wf != FI:                                # 首图没有按触发方式分支的 shell (下面数过是 0 处), 用不上它
            assert job["env"]["TV_SCHEDULED_RUN"] == "${{ github.event_name == 'schedule' || inputs.nightly == true }}"
        names = [s.get("name") for s in job["steps"]]
        assert names.count(ng.INGEST_STEP[wf]) == 1, f"{wf}: 入库那一步 ({ng.INGEST_STEP[wf]!r}) 改名要一起改"
        # 每处按触发方式分支的 shell: 原来那句留着, 又 OR 上 TV_SCHEDULED_RUN
        branches = 0
        for s in job["steps"]:
            assert "event_name" not in str(s.get("if", "")), f"{wf}: {s.get('name')} 的 if 按触发方式分支"
            for line in (s.get("run") or "").splitlines():
                code = line.split(" #")[0].strip()
                if code.startswith("#") or ("github.event_name" not in code and '"$sched"' not in code):
                    continue
                if code == 'sched="${{ github.event_name }}"':
                    continue
                branches += 1
                assert ('[ "${{ github.event_name }}" = "schedule" ]' in code
                        or '[ "${{ github.event_name }}" != "workflow_dispatch" ]' in code
                        or '[ "$sched" = "schedule" ]' in code), f"{wf}: 原来那句不见了: {code}"
                assert '[ "${TV_SCHEDULED_RUN:-}" = "true" ]' in code, f"{wf}: 只认触发方式, 没认 nightly: {code}"
        assert branches == {DS: 6, FS: 1, FI: 0}[wf], f"{wf}: 按触发方式分支的地方 {branches} 处 (多了一处就要认 nightly)"
        assert "workbench" not in raw.lower()
    assert len(groups) == 3, f"三个 workflow 各排各的队, 不许共用一个 group: {groups}"
    # 第一步还是记开跑时刻, 用时灯还在聚合前一步
    steps = yaml.safe_load((WFS / DS).read_text(encoding="utf-8"))["jobs"]["sync"]["steps"]
    assert "TV_JOB_STARTED_AT" in steps[0]["run"], "开跑时刻那一步必须是第一步"
    assert steps[-1]["name"] == "Fail job on any sync failure (so GitHub notifies)" and "用时" in steps[-2]["name"]

    # 原样丢进 bash: nightly 和定时一样
    check = next(s["run"] for s in steps if s.get("id") == "check")
    full = {"SUPABASE_URL": "u", "SUPABASE_SERVICE_ROLE_KEY": "k", "ANTHROPIC_API_KEY": "a", "ANTHROPIC_BASE_URL": "b",
            "FEISHU_APP_ID": "i", "FEISHU_APP_SECRET": "s"}
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out"
        for drop, word in (("SUPABASE_URL", "SUPABASE_URL/KEY"), ("ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY"),
                           ("FEISHU_APP_ID", "FEISHU_APP_ID")):
            env = {k: v for k, v in full.items() if k != drop}
            for event, sched, red in (("workflow_dispatch", "true", True), ("schedule", "true", True),
                                      ("workflow_dispatch", "false", False)):
                out.write_text("", encoding="utf-8")
                rc, text = bash(render(check, event), dict(env, TV_SCHEDULED_RUN=sched, GITHUB_OUTPUT=str(out)))
                assert (rc == 1) == red and (f"::error::{word}" in text) == red, (drop, event, sched, rc, text)
        rc, text = bash(render(check, "workflow_dispatch"), dict(full, TV_SCHEDULED_RUN="true", GITHUB_OUTPUT=str(out)))
        assert rc == 0, text
        fcheck = next(s["run"] for s in yaml.safe_load((WFS / FS).read_text(encoding="utf-8"))["jobs"]["features"]["steps"]
                      if s.get("id") == "check")
        for event, sched, red in (("workflow_dispatch", "true", True), ("schedule", "true", True),
                                  ("workflow_dispatch", "false", False)):
            out.write_text("", encoding="utf-8")
            rc, text = bash(render(fcheck, event), {"TV_SCHEDULED_RUN": sched, "GITHUB_OUTPUT": str(out)})
            assert (rc == 1) == red and ("skip=true" in out.read_text(encoding="utf-8")) != red, (event, sched, text)
        # 周一那两步的开头: nightly 和定时一样只在周一跑, 别的手动点照跑
        (Path(tmp) / "date").write_text('#!/bin/sh\necho "$FAKE_DOW"\n', encoding="utf-8")
        (Path(tmp) / "date").chmod(0o755)
        heads = [m.group(0) for s in steps for m in re.finditer(
            r'if \[ "\$\(TZ=Asia/Shanghai date \+%u\)" != "1" \][^\n]*\n[^\n]*\n\s*fi', s.get("run") or "")]
        assert len(heads) == 2, heads
        for head in heads:
            for dow, event, sched, runs in (("2", "workflow_dispatch", "true", False), ("2", "schedule", "true", False),
                                            ("2", "workflow_dispatch", "false", True), ("1", "workflow_dispatch", "true", True),
                                            ("1", "schedule", "true", True)):
                rc, text = bash(render(head, event) + "\necho RAN", {"FAKE_DOW": dow, "TV_SCHEDULED_RUN": sched}, tmp)
                assert rc == 0 and ("RAN" in text) == runs and ("跳过" in text) != runs, (dow, event, sched, text)
    # 收尾的聚合: nightly 时 skipped 也算失败
    agg = steps[-1]["run"]
    for event, sched, outcome, red in (("workflow_dispatch", "true", "skipped", True), ("schedule", "true", "skipped", True),
                                       ("workflow_dispatch", "false", "skipped", False),
                                       ("workflow_dispatch", "true", "success", False)):
        rc, text = bash(render(agg, event, outcome), {"TV_SCHEDULED_RUN": sched})
        assert (rc == 1) == red and ("skipped-on-schedule" in text) == red, (event, sched, outcome, text)
    print("  §3 三个 workflow: nightly 输入 (缺省值闸放行)、run-name、gate 在前、干活的 job 跟着它; 7 处按触发方式分支都认 nightly;"
          " 丢进 bash: nightly 和定时一样红、一样只在周一跑、一样把 skipped 算失败 ✓")


# ── §4 worker ─────────────────────────────────────────────────────────────────
def check_worker() -> None:
    from fastapi.testclient import TestClient
    import worker.app as w
    os.environ.pop(NT.TOKEN_ENV, None)
    NT._timer = None
    h = TestClient(w.app).get("/health").json()
    assert h["ok"] is True and h["nightly_timer"] == "off", h.get("nightly_timer")
    NT._timer = timer(FakeGH(), [datetime(2026, 12, 5, 1, tzinfo=UTC)])
    assert TestClient(w.app).get("/health").json()["nightly_timer"] == "on"
    NT._timer = None
    called: list = []
    real_start = NT.start
    try:
        NT.start = lambda *a, **k: called.append(1) or False
        with TestClient(w.app) as c:
            c.get("/health")
    finally:
        NT.start = real_start
    assert called == [1], "lifespan 要调 nightly_timer.start()"
    # 真的 start() 走一遍 lifespan (只换掉客户端、不起线程): 服务开着的时候定时器已经起了、令牌已经不在进程环境里
    # (start 挪到 yield 后面、传一份 env 的拷贝进去, 都在这里变红)
    os.environ[NT.TOKEN_ENV] = TOKEN
    try:
        NT.start = lambda *a, **k: real_start(*a, **dict(k, http_factory=lambda t: FakeGH(), run_thread=False))
        with TestClient(w.app) as c:
            assert NT.TOKEN_ENV not in os.environ, "服务开着的时候令牌还在进程环境里"
            assert c.get("/health").json()["nightly_timer"] == "on", "配了令牌, 服务开着的时候定时器要起来"
    finally:
        NT.start = real_start
        os.environ.pop(NT.TOKEN_ENV, None)
        NT._timer = None
    seen: list = []
    real_run = w.subprocess.run
    os.environ[NT.TOKEN_ENV] = TOKEN
    try:
        w.subprocess.run = lambda cmd, **kw: seen.append(kw) or subprocess.CompletedProcess(cmd, 0, "", "")
        assert w._run("nightly_gate.py", [])["ok"] is True
    finally:
        w.subprocess.run = real_run
        os.environ.pop(NT.TOKEN_ENV, None)
    assert seen and NT.TOKEN_ENV not in seen[0]["env"] and "PATH" in seen[0]["env"], "_run 的子进程不继承令牌"
    print("  §4 worker: /health 有 nightly_timer (没起是 off); lifespan 里起定时器、服务开着时令牌已不在进程环境里;"
          " _run 不带令牌 ✓")


def main() -> int:
    check_gate()
    check_timer()
    check_workflows()
    check_worker()
    print("\ncheck_nightly_timer: 4 节全过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
