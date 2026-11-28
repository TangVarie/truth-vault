#!/usr/bin/env python3
"""workbench_snapshot.py —— 工作台每天的快照 (W-63, D-169; docs/35-workbench.md 第 4 节「每天谁调快照」)。

做的事: 经 PostgREST 调一次 truth_vault.workbench_take_snapshot() (schemas/workbench_v1.sql, owner 11-28 在生产跑过),
  不传参数 (p_day 只给 CI 的合成数据用)。函数按北京今天算五块、写进 workbench 的快照表; 同一天重拍就替换当天;
  顺带给满 7 / 14 天的帖各记一笔、删 90 天前的快照。这里只把它回的计数和状态词打出来。
  不碰别的表、不调模型、不花钱。

什么时候拍 (.github/workflows/workbench-snapshot.yml 把触发它的事件传进 --event):
  · workflow_run       夜跑同步 (Daily TV sync) 跑完了, 不管成没成: 拍。
  · schedule           兜底定时 (北京约 23 点): 今天 (北京日期) 已经拍过就不动。
                       起跑漂到北京 20 点以前 (也就是过了零点) 也不动: 新的一天夜跑还没跑, 这时拍的是旧数, 而满 7 / 14 天的
                       那一笔记过就不再改。查不到今天拍没拍就照拍: 同一天重拍只是替换, 数和夜跑之后那一份一样。
  · workflow_dispatch  在 Actions 里手动点: 拍 (同一天就替换)。
「今天拍没拍」看这个 workflow 自己今天的运行记录: 拍成了的那一趟, 后面「拍好了」那一步会跑, 没拍成就跳过 (MARKER_STEP)。
  只读 GitHub 的运行记录 (GITHUB_TOKEN, actions: read), 不读库: workbench 不在 PostgREST 上, 快照表谁都没有直接读的权限。

不让任何 job 变红: 缺 secret、没装依赖、SQL 没跑、调失败, 都只打一行说明, 退出码 0 (--strict 才给非 0, 人手动排查时用)。
打出来的只有计数和状态词: 没有 note_id、账号、项目代号、库地址、报错正文。

用法:
    cd scripts && python workbench_snapshot.py                 # 手动拍一次 (要 SUPABASE_URL、SUPABASE_SERVICE_ROLE_KEY)
    python workbench_snapshot.py --event schedule             # 兜底那一趟的判法 (另要 GH_TOKEN、GITHUB_REPOSITORY)
守卫: scripts/check_workbench_snapshot.py (CI 的 python job; 全是合成数据, 不连库、不联网)。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

FUNCTION = "workbench_take_snapshot"          # truth_vault 里的那个函数; EXECUTE 只给 service_role
WORKFLOW_FILE = "workbench-snapshot.yml"
MARKER_STEP = "拍好了"                         # workflow 里拍成了才跑的那一步; 兜底那一趟靠它认今天拍没拍
BJ = timezone(timedelta(hours=8))             # 北京时间, 没有夏令时
FALLBACK_FROM_HOUR = 20                       # 兜底定时排在北京 22:53; 起跑时北京还不到 20 点 = 漂过了零点
REQUIRED_ENV = ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")
EVENTS = {"workflow_run": "夜跑跑完之后那一趟", "schedule": "兜底定时", "workflow_dispatch": "手动"}
# 函数回的每块行数 → 人话。键是 workbench.snapshot_items.block 的 CHECK 里那七个 (守卫钉着)。
BLOCKS = {
    "accounts": "账号底子",
    "content_counts": "写法提示·计数表",
    "content_notes": "写法提示·近 14 天每篇",
    "watch_24h": "值得盯·24 小时评论数",
    "watch_72h": "值得盯·「72h」曝光",
    "exposure_hints": "曝光提示",
    "boost_curves": "投流前后",
}
TIMEOUT_CODE = "57014"                        # PostgREST 每条请求 8 秒的上限 (authenticator 的 statement_timeout)
_CODE = re.compile(r"[A-Z0-9]{3,10}")
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_RULE = re.compile(r"wb-v\d{1,3}")


def say(msg: str) -> None:
    print(msg, flush=True)


# ════════════════════════════════════════════════════════════════════
# 拍不拍
# ════════════════════════════════════════════════════════════════════

def decide(event: str, now_bj: datetime, taken_today: Callable[[], Optional[bool]]) -> tuple[str, Optional[bool]]:
    """→ (take / skip_taken / skip_late, 查到的「今天拍没拍」: True / False / None = 查不到)。只有兜底那一趟才查。"""
    if event != "schedule":
        return "take", None
    if now_bj.hour < FALLBACK_FROM_HOUR:
        return "skip_late", None
    seen = taken_today()
    return ("skip_taken" if seen is True else "take"), seen


def _parse_ts(raw: Any) -> Optional[datetime]:
    if not isinstance(raw, str):
        return None
    try:
        ts = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return ts if ts.tzinfo else None


def taken_today(api: Callable[[str], Any], today_bj: date, own_run_id: str) -> Optional[bool]:
    """这个 workflow 今天 (北京日期, 按运行的创建时刻) 有没有一趟跑过「拍好了」那一步。查不到 → None。"""
    try:
        runs = api(f"actions/workflows/{WORKFLOW_FILE}/runs?per_page=30").get("workflow_runs") or []
        for run in runs:
            if str(run.get("id")) == str(own_run_id):
                continue
            created = _parse_ts(run.get("created_at"))
            if created is None or created.astimezone(BJ).date() != today_bj:
                continue
            jobs = api(f"actions/runs/{int(run['id'])}/jobs?per_page=10").get("jobs") or []
            for job in jobs:
                for step in job.get("steps") or []:
                    if step.get("name") == MARKER_STEP and step.get("conclusion") == "success":
                        return True
        return False
    except Exception:  # noqa: BLE001 — 查不到就是查不到, 由调用方照拍
        return None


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


# ════════════════════════════════════════════════════════════════════
# 拍
# ════════════════════════════════════════════════════════════════════

class NoDeps(Exception):
    """没装 supabase 的 Python 包。"""


def default_call() -> Any:
    """生产用: 走 PostgREST 调一次快照函数, 不传参数。"""
    try:
        from _common import get_supabase_client
    except ImportError as exc:
        raise NoDeps() from exc
    sb = get_supabase_client()
    return sb.schema("truth_vault").rpc(FUNCTION, {}).execute().data


def _code_of(exc: BaseException) -> str:
    code = getattr(exc, "code", None)
    code = str(code) if isinstance(code, (str, int)) else ""
    return code if _CODE.fullmatch(code) else ""


def _status_of(exc: BaseException) -> str:
    """异常 → 短代码: 只有类名和错误码, 报错正文一个字都不带。"""
    code = _code_of(exc)
    return type(exc).__name__ + (f":{code}" if code else "")


def _is_missing(exc: BaseException) -> bool:
    try:
        from _common import is_missing_db_object
    except ImportError:
        return _code_of(exc) in {"PGRST202", "PGRST205", "42883", "42P01"}
    return is_missing_db_object(exc)


def take(call: Callable[[], Any]) -> tuple[str, Any]:
    """→ (taken / no_deps / missing_sql / timeout / failed, 回包或短代码)。"""
    try:
        return "taken", call()
    except NoDeps:
        return "no_deps", None
    except Exception as exc:  # noqa: BLE001 — 报错正文可能带地址 / 钥匙, 只留类名和错误码
        if _is_missing(exc):
            return "missing_sql", None
        if _code_of(exc) == TIMEOUT_CODE:
            return "timeout", TIMEOUT_CODE
        return "failed", _status_of(exc)


# ════════════════════════════════════════════════════════════════════
# 打出来的字: 只有计数和状态词
# ════════════════════════════════════════════════════════════════════

def _n(v: Any) -> Optional[int]:
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def taken_lines(data: Any) -> list[str]:
    if not isinstance(data, dict):
        return ["拍好了 (回包认不出, 不打印)"]
    head = ["拍好了"]
    day = data.get("day")
    if isinstance(day, str) and _DAY.fullmatch(day):
        head.append(f"北京 {day}")
    rule = data.get("rule_version")
    if isinstance(rule, str) and _RULE.fullmatch(rule):
        head.append(f"规则 {rule}")
    if _n(data.get("projects")) is not None:
        head.append(f"{data['projects']} 个活跃项目")
    if _n(data.get("took_ms")) is not None:
        head.append(f"用时 {data['took_ms']:,} 毫秒")
    lines = [" · ".join(head)]
    items = data.get("items") if isinstance(data.get("items"), dict) else {}
    parts, other = [], 0
    for key, label in BLOCKS.items():
        n = _n(items.get(key))
        parts.append(f"{label} {n:,}" if n is not None else f"{label} 0")
    for key, v in items.items():
        if key not in BLOCKS and _n(v) is not None:
            other += v
    if other:
        parts.append(f"认不出的块 {other:,}")
    lines.append("  每块几行: " + " · ".join(parts))
    if _n(data.get("outcomes_new")) is not None:
        lines.append(f"  这一次新记的满 7 / 14 天: {data['outcomes_new']:,} 笔")
    return lines


def report(event: str, action: str, seen: Optional[bool], status: str, detail: Any, now_bj: datetime) -> list[str]:
    who = EVENTS.get(event, "")
    retry = "; 兜底定时 (北京约 23 点) 会再试一次" if event != "schedule" else "; 明天夜跑之后再拍"
    if action == "skip_taken":
        return [f"工作台快照 ({who}): 今天 (北京 {now_bj:%Y-%m-%d}) 已经拍过了, 这一趟不动"]
    if action == "skip_late":
        return [f"工作台快照 ({who}): 起跑时已经是北京 {now_bj:%H} 点, 过了零点; 新的一天夜跑还没跑, 不拍 (等夜跑跑完那一趟)"]
    lines: list[str] = []
    if status == "taken":
        out = taken_lines(detail)
        lines = [f"工作台快照 ({who}): {out[0]}"] + out[1:]
    elif status == "no_env":
        lines = [f"工作台快照 ({who}): 没配 {detail}, 没拍"]
    elif status == "no_deps":
        lines = [f"工作台快照 ({who}): 没装 supabase 的 Python 包, 没拍"]
    elif status == "missing_sql":
        lines = [f"工作台快照 ({who}): 还没建 (schemas/workbench_v1.sql 没在库里跑过), 没拍"]
    elif status == "timeout":
        lines = [f"工作台快照 ({who}): 撞了 PostgREST 的 8 秒上限 ({TIMEOUT_CODE}), 没拍成{retry}"]
    else:
        lines = [f"工作台快照 ({who}): 调用失败 ({detail}), 没拍成, 正文不打印{retry}"]
    if event == "schedule" and seen is None:
        lines.append("  查不到今天拍没拍 (读不到这个 workflow 的运行记录), 照拍; 同一天重拍只是替换")
    return lines


def _set_output(taken: bool, env=os.environ) -> None:
    path = env.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"taken={'true' if taken else 'false'}\n")


def _quiet_logs() -> None:
    import logging
    for noisy in ("httpx", "httpcore", "urllib3", "postgrest", "supabase"):
        logging.getLogger(noisy).setLevel(logging.WARNING)      # 这几个库在 INFO 级会把请求地址打出来


def main(argv: Optional[list[str]] = None, *, call: Callable[[], Any] = default_call,
         api: Optional[Callable[[str], Any]] = None, now: Optional[datetime] = None, env=None) -> int:
    env = os.environ if env is None else env
    ap = argparse.ArgumentParser(description="工作台每天的快照 (一次 PostgREST 调用; 打出来的只有计数和状态词)")
    ap.add_argument("--event", default=env.get("GITHUB_EVENT_NAME") or "workflow_dispatch",
                    help="workflow_run / schedule / workflow_dispatch (缺省读 GITHUB_EVENT_NAME, 再缺省当手动)")
    ap.add_argument("--strict", action="store_true", help="没拍成时给非 0 的退出码 (默认永远 0: 不让 job 变红)")
    args = ap.parse_args(argv)
    _quiet_logs()
    status = _run(args.event, call=call, api=api, now=now, env=env)
    _set_output(status == "taken", env)        # 只写一次: workflow 里「拍好了」那一步看它
    if status in ("taken", "skip_taken", "skip_late"):
        return 0
    return 2 if args.strict else 0


def _run(event: str, *, call: Callable[[], Any], api: Optional[Callable[[str], Any]], now: Optional[datetime],
         env) -> str:
    """拍或不拍, 打字; 回状态词。"""
    if event not in EVENTS:
        say("工作台快照: 不认识的触发方式, 什么都没做")
        return "bad_event"
    now_bj = (now or datetime.now(timezone.utc)).astimezone(BJ)

    def seen_today() -> Optional[bool]:
        get = api
        if get is None:
            repo, token = (env.get("GITHUB_REPOSITORY") or "").strip(), (env.get("GH_TOKEN") or "").strip()
            if not repo or not token:
                return None
            get = github_api(repo, token)
        return taken_today(get, now_bj.date(), env.get("GITHUB_RUN_ID") or "")

    action, seen = decide(event, now_bj, seen_today)
    if action != "take":
        for line in report(event, action, seen, "", None, now_bj):
            say(line)
        return action
    missing = [n for n in REQUIRED_ENV if not (env.get(n) or "").strip()]
    if missing:
        status, detail = "no_env", "、".join(missing)
    else:
        status, detail = take(call)
    for line in report(event, action, seen, status, detail, now_bj):
        say(line)
    return status


if __name__ == "__main__":
    sys.exit(main())
