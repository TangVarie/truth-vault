#!/usr/bin/env python3
"""nightly_gate.py —— 夜跑这一趟要不要真跑 (S-26, D-198)。

GitHub 的定时 12 月起晚 20–26 小时才起跑, 还在越来越晚。tv-worker 里有个小定时器 (worker/nightly_timer.py)
按点派 daily-sync / features-sync / first-image-sync (首图, 2026-12-22 加), 带输入 nightly=true; GitHub 自己的定时
留着兜底。两路都会起一趟, 这三个 workflow 最前面那个轻 job (gate) 跑本脚本, 定这一趟要不要真跑:
  · 手动点的 (nightly 没勾): 照跑, 和以前一样。
  · nightly=true 又改了别的输入 (项目、dry run、跳过 essence、放行开关、上限……): 判红, 什么都不跑。
    nightly 那一趟要和定时那一趟一模一样 (D-179「12-01 补」: 夜跑各步的上限按趟算)。
  · 按「格」算: 一格 = 这个 workflow 的 cron 时刻 (UTC, SLOT) 起的 24 小时; 一趟算哪一格, 看它的创建时刻。
    晚到的定时那一趟落在下一格的 cron 时刻之前, 算它自己那一格; 过了, 就算新的一格。
  · 定时那一趟: 同一格里有一趟 nightly 还没跑完 (排着队、在跑), 或者跑完了而且入库那一步跑了, 就不跑。
    上一格的 nightly 不算: GitHub 的定时准点的时候, 这一格的 nightly 没派成、没入库, 它照跑兜底。
  · nightly 那一趟: 同一格里有一趟定时或 nightly 入库那一步跑了, 或者比它早起、还没跑完, 就不跑。
    上一格晚到的定时不算 (不然它每天落在 cron 时刻之前一点, nightly 就永远不派, 定时照旧晚)。
    排在它后面的那一趟不算: 同一个 concurrency 组里那一趟在等它, 轮到时会看到它入了库, 自己不跑。
  · 读 GitHub 出错: 重试 3 次, 还不行就照跑 (fail-open), 打一行 ::warning。没配令牌的时候根本没有 nightly,
    fail-closed 会把一整天丢掉; 多跑一趟有每趟的上限兜着。
「入库那一步跑了」= 那一步的结论是 success 或 failure (和 workbench_snapshot 原来的 _sync_step_ran 同一个判法);
不跑的那一趟 job 是 skipped, 整趟是绿的, 入库那一步没有。
nightly 那一趟靠标题认: workflow 的 run-name 在 nightly=true 时是「<名字> (nightly)」。
只用标准库: gate 那个 job 只 checkout 这一个文件, 用 runner 自带的 python3, 不装依赖。
worker/nightly_timer.py、scripts/workbench_snapshot.py 和 sync-watchdog.yml 也用这里的判据。
守卫: scripts/check_nightly_timer.py (假的 GitHub, 不联网)。

用法 (在仓根): python3 scripts/nightly_gate.py daily-sync.yml
  读 GITHUB_EVENT_NAME、GATE_INPUTS (toJSON(inputs))、GITHUB_RUN_ID、GITHUB_REPOSITORY、GH_TOKEN;
  往 GITHUB_OUTPUT 写 run=true / run=false; 只有「nightly 带了别的输入」退出 1。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Optional

NIGHTLY_SUFFIX = " (nightly)"                  # run-name 在 nightly=true 时的结尾 (几个 workflow 守卫都钉着)
# 每个 workflow 的入库那一步 (步骤名, 守卫核过和 workflow 里同名): 它跑了, 这一趟才算真跑过
INGEST_STEP = {
    "daily-sync.yml": "feishu → TV (per project from mappings/)",
    "features-sync.yml": "内容特征层增量抽取 (docs/28 §5, D-070) via Railway worker",
    # 首图那一步自己带 continue-on-error: 跑过了就是 success, 做没做成看它的 Summary; 没做成的帖第二晚再做, 这一格不重派
    "first-image-sync.yml": "首图步骤 (只用便宜档 · 有上限 · 不会让 job 变红)",
}
STEP_DONE = ("success", "failure")             # 入库那一步这两种结论算跑了
# 每一格的起点 (UTC 时, 分) = cron 时刻; 定时器也用它
SLOT = {"daily-sync.yml": (2, 17), "features-sync.yml": (12, 47), "first-image-sync.yml": (15, 37)}
SLOT_MARGIN = timedelta(minutes=2)             # 两边的钟差: 格子起点之前这么久以内起的, 也算这一格
RETRY_SLEEPS = (5, 15, 30)                     # 读 GitHub 出错时重试 3 次, 每次等这么多秒
DEFAULTS = ("", None, False, "false")          # 输入的缺省值: nightly=true 时别的输入只许是这些
# 缺省值不在上面那几样里的, 按 workflow 单列 (守卫核过和 workflow 里声明的一样): GitHub 派的时候会把它们原样填上
INPUT_DEFAULTS = {"first-image-sync.yml": {"mode": "nightly", "dry_run": "true", "max_images": "0"}}


def parse_ts(raw: Any) -> Optional[datetime]:
    if not isinstance(raw, str):
        return None
    try:
        ts = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return ts if ts.tzinfo else None


def is_nightly(run: dict) -> bool:
    """定时器派的那一趟: 手动触发、标题以「 (nightly)」结尾。"""
    return run.get("event") == "workflow_dispatch" and str(run.get("display_title") or "").endswith(NIGHTLY_SUFFIX)


def ingest_ran(api: Callable[[str], Any], wf: str, run_id: Any) -> bool:
    """那一趟的入库那一步跑了没有 (success / failure)。排队时就被取消的一步都没有; 闸说不跑的, job 是 skipped。"""
    step = INGEST_STEP[wf]
    jobs = api(f"actions/runs/{int(run_id)}/jobs?per_page=10").get("jobs") or []
    return any(st.get("name") == step and st.get("conclusion") in STEP_DONE
               for job in jobs for st in (job.get("steps") or []))


def list_runs(api: Callable[[str], Any], wf: str) -> list:
    runs = api(f"actions/workflows/{wf}/runs?per_page=30").get("workflow_runs")
    if not isinstance(runs, list):
        raise ValueError("workflow_runs 不是列表")
    return runs


def cover(api: Callable[[str], Any], wf: str, runs: list, *, since: datetime, kinds: tuple,
          exclude_id: Any = None, active_before: Any = None) -> str:
    """runs 里有没有一趟盖住了这一格 → "active" / "ingested" / "" (见 cover_run)。"""
    return cover_run(api, wf, runs, since=since, kinds=kinds, exclude_id=exclude_id, active_before=active_before)[0]


def cover_run(api: Callable[[str], Any], wf: str, runs: list, *, since: datetime, kinds: tuple,
              exclude_id: Any = None, active_before: Any = None) -> tuple[str, Optional[dict]]:
    """盖住这一格的是哪一趟。只看 kinds 里的那几种 ("schedule" / "nightly")、创建在 since 之后的、不是 exclude_id 的。
    → ("active", 那一趟): 还没跑完 (active_before 给了就只认 id 比它小、也就是比它早起的);
      ("ingested", 那一趟): 跑完了、入库那一步跑了 —— 整趟是绿是红都算, 要分的看它的 conclusion; ("", None): 没有。
    先看还没跑完的 (不用读 job), 再一趟一趟读跑完了的那几趟的 job。"""
    done = []
    for run in runs:
        if exclude_id is not None and str(run.get("id")) == str(exclude_id):
            continue
        kind = "schedule" if run.get("event") == "schedule" else ("nightly" if is_nightly(run) else "")
        created = parse_ts(run.get("created_at"))
        if kind not in kinds or created is None or created < since:
            continue
        if run.get("status") != "completed":        # queued / in_progress / waiting / pending 都算还没跑完
            if active_before is None or int(run["id"]) < int(active_before):
                return "active", run
            continue
        done.append(run)
    for run in done:
        if ingest_ran(api, wf, run["id"]):
            return "ingested", run
    return "", None


def slot_start(wf: str, when: datetime) -> datetime:
    """when 落在哪一格: 那一格的起点 (UTC)。起点之前 SLOT_MARGIN 以内的也算这一格。"""
    hh, mm = SLOT[wf]
    when = when.astimezone(timezone.utc)
    start = when.replace(hour=hh, minute=mm, second=0, microsecond=0)
    return start if when >= start - SLOT_MARGIN else start - timedelta(days=1)


def odd_inputs(inputs: dict, wf: str) -> list:
    """nightly=true 时改了的别的输入 (不是缺省值的)。"""
    own = INPUT_DEFAULTS.get(wf, {})
    return sorted(k for k, v in inputs.items() if k != "nightly" and v not in DEFAULTS and v != own.get(k))


def _own_slot(wf: str, runs: list, own_id: Any, now: datetime) -> datetime:
    """这一趟算哪一格: 按它自己的创建时刻 (在列表里找自己; 找不到就按现在)。排了很久才轮到的, 也还算它创建时那一格。"""
    own = next((r for r in runs if str(r.get("id")) == str(own_id)), None)
    return slot_start(wf, parse_ts((own or {}).get("created_at")) or now)


def decide(event: str, inputs: dict, wf: str, own_id: Any, now: datetime,
           api: Callable[[str], Any]) -> tuple[str, str]:
    """→ ("run" | "skip" | "fail", 一句话)。读 GitHub 出错就抛, 由 main() 重试、照跑。"""
    nightly = event == "workflow_dispatch" and str(inputs.get("nightly")).lower() == "true"
    if event == "workflow_dispatch" and not nightly:
        return "run", "手动点的, 照跑 (和以前一样)"
    if nightly:
        odd = odd_inputs(inputs, wf)
        if odd:
            return "fail", ("nightly=true 只给 tv-worker 的定时器用, 要和定时那一趟一模一样, 不能同时改别的输入: "
                            + ", ".join(odd) + "。手动跑别勾 nightly")
        runs = list_runs(api, wf)
        start = _own_slot(wf, runs, own_id, now)
        hit = cover(api, wf, runs, since=start - SLOT_MARGIN, kinds=("schedule", "nightly"),
                    exclude_id=own_id, active_before=own_id)
        if hit:
            return "skip", (f"这一格 ({start:%m-%d %H:%M} UTC 起) 已经有一趟定时或 nightly "
                            + ("比这一趟早起、还没跑完" if hit == "active" else "入库那一步跑了") + ", 这一趟不跑")
        return "run", f"nightly: 这一格 ({start:%m-%d %H:%M} UTC 起) 没有别的一趟入库, 照跑"
    if event == "schedule":
        runs = list_runs(api, wf)
        start = _own_slot(wf, runs, own_id, now)
        hit = cover(api, wf, runs, since=start - SLOT_MARGIN, kinds=("nightly",), exclude_id=own_id)
        if hit:
            return "skip", (f"这一格 ({start:%m-%d %H:%M} UTC 起) tv-worker 派的 nightly "
                            + ("还没跑完 (排着队或在跑)" if hit == "active" else "入库那一步跑了")
                            + ", 定时这一趟不跑 (兜底用不上)")
        return "run", f"定时: 这一格 ({start:%m-%d %H:%M} UTC 起) 没有 nightly 入库, 照跑 (兜底)"
    return "run", f"{event or '认不出的'} 触发, 照跑"


def github_api(repo: str, token: str) -> Callable[[str], Any]:
    """只读: GET api.github.com/repos/<本仓>/...。"""
    def get(path: str) -> Any:
        req = urllib.request.Request(
            f"https://api.github.com/repos/{repo}/{path}",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.load(resp)
    return get


def main(argv: Optional[list] = None, *, api: Optional[Callable[[str], Any]] = None, now: Optional[datetime] = None,
         env=None, sleep: Callable[[float], None] = time.sleep) -> int:
    env = os.environ if env is None else env
    ap = argparse.ArgumentParser(description="夜跑这一趟要不要真跑 (S-26, D-198)")
    ap.add_argument("workflow", choices=sorted(INGEST_STEP))
    args = ap.parse_args(argv)
    event = (env.get("GITHUB_EVENT_NAME") or "").strip()
    try:
        inputs = json.loads(env.get("GATE_INPUTS") or "{}")
    except ValueError:
        inputs = {}
    inputs = inputs if isinstance(inputs, dict) else {}
    when = now or datetime.now(timezone.utc)
    if api is None:
        repo, token = (env.get("GITHUB_REPOSITORY") or "").strip(), (env.get("GH_TOKEN") or "").strip()
        api = github_api(repo, token) if repo and token else None
    retry = api is not None                     # 没有令牌就不用等: 重试也读不到

    def no_api(path: str) -> Any:
        raise RuntimeError("没有 GH_TOKEN / GITHUB_REPOSITORY")
    verdict, why = "run", ""
    for attempt in range(len(RETRY_SLEEPS) + 1):
        try:
            verdict, why = decide(event, inputs, args.workflow, env.get("GITHUB_RUN_ID") or "", when, api or no_api)
            break
        except Exception as exc:  # noqa: BLE001 — 读不到就照跑 (fail-open, 见文件头), 只留类名
            if retry and attempt < len(RETRY_SLEEPS):
                sleep(RETRY_SLEEPS[attempt])
                continue
            verdict, why = "run", (f"读不到 GitHub 的运行记录 ({type(exc).__name__})"
                                   + (", 重试 3 次还不行" if retry else "") + ", 照跑")
            print(f"::warning title=夜跑闸读不到运行记录 (S-26)::{why}")
            break
    print(f"夜跑闸 ({args.workflow} · {event or '?'}): "
          + {"run": "照跑", "skip": "不跑", "fail": "判红"}[verdict] + f" —— {why}")
    if verdict == "skip":
        print(f"::notice title=这一趟不跑 (S-26 / D-198)::{why}")
    if verdict == "fail":
        print(f"::error title=nightly 带了别的输入 (D-198)::{why}")
    path = env.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"run={'true' if verdict == 'run' else 'false'}\n")
    return 1 if verdict == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
