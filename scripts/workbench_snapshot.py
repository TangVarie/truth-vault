#!/usr/bin/env python3
"""workbench_snapshot.py —— 工作台每天的快照 (W-63, D-169; docs/35-workbench.md 第 4 节「每天谁调快照」)。

做的事: 经 PostgREST 调一次 truth_vault.workbench_take_snapshot() (schemas/workbench_v1.sql, owner 11-28 在生产跑过),
  不传参数 (p_day 只给 CI 的合成数据用)。函数按北京今天算五块、写进 workbench 的快照表; 同一天重拍就替换当天;
  顺带给满 7 / 14 天的帖各记一笔、删 90 天前的快照。这里只把它回的计数和状态词打出来。
  不碰别的表、不调模型、不花钱。

什么时候拍 (.github/workflows/workbench-snapshot.yml 把触发它的事件传进 --event)。总的一条: 只在今天 (北京日期) 定时的
  夜跑跑完之后、北京零点之前拍。早了拍的是前一天的数, 快照记在今天, 满 7 / 14 天的那一笔也按前一天的数记下, 而那一笔
  记过就不再改 (ON CONFLICT DO NOTHING, 同一天重拍也改不了它)。
  · workflow_run       夜跑同步 (Daily TV sync) 跑完了 (什么结论都起)。触发它的那一趟是定时起的 (NIGHTLY_EVENT = schedule)
                       或者是 tv-worker 派的 nightly 那一趟 (手动触发、标题 NIGHTLY_TITLE 以「 (nightly)」结尾, D-198)、
                       而且是今天 (北京) 起的 (NIGHTLY_CREATED_AT), 才拍。别的手动跑的夜跑不拍 (可能只跑一个项目、可能 dry run);
                       夜跑过了北京零点才跑完也不拍。什么结论都和兜底一样查「今天的夜跑跑完没有」: 绿了也查 (D-198 起,
                       nightly 已经入了库, 晚到的定时那一趟闸说不跑, 整趟绿、入库那一步没跑); failure 可能在入库之前就红了
                       (比如定时跑缺 secret、装依赖失败); cancelled: 超时、被人取消、排队时被同组的新一趟挤掉。
  · schedule           兜底定时 (一天三趟; GitHub 的定时实测晚 4 到 11 小时才起跑, 排的时刻不是起跑的时刻): 今天定时的夜跑
                       跑完了、今天还没拍好, 才拍。夜跑还没跑完 (过了零点起跑的, 看到的是新的一天, 也是还没跑完)、
                       读不到夜跑的运行记录、今天已经拍好了, 都不动。读不到「今天拍没拍」就照拍: 同一天重拍只是替换。
  · workflow_dispatch  在 Actions 里手动点: 今天定时的夜跑跑完了才拍 (同一天就替换); 没跑完、读不到, 打一行不拍。
                       勾了 force (FORCE=true, 本机加 --force) 就照拍; 这时夜跑还没跑完 (或读不到), 这一份不算「今天拍过」
                       (不写 taken=true, 「拍好了」那一步不跑), 夜跑跑完之后那一趟和兜底照常拍、替换它。夜跑已经结束了、
                       入库那一步却没跑完的那天, 今天不会再有定时的夜跑, 没有谁来替换它。
  三支都一样: 拍之前再看一眼钟, 离北京零点不到 MIDNIGHT_MARGIN 就不拍 (函数按库里的钟定哪一天, 调晚了会把这一天夜跑的数
  记到第二天)。
「今天的夜跑跑完没有」看 Daily TV sync (NIGHTLY_FILE) 今天 (北京日期, 按运行的创建时刻) 定时那一趟和 nightly 那一趟: 跑完了、
  入库那一步 (NIGHTLY_SYNC_STEP) 跑完了 (success / failure) 才算, 什么结论都一样; 绿了、入库那一步没跑的是闸说不跑的那一趟
  (scripts/nightly_gate.py), 当它没有; 别的结论没跑到入库就当那天没跑 (NOT_SYNCED: 那一趟已经结束了, 兜底和手动打的那一行
  照实说, 不说「还没跑完」)。读夜跑的运行记录出错, 重试 3 次 (5 / 15 / 30 秒, 和夜跑的闸一样, D-198), 还不行才算读不到:
  nightly 那一趟跑完时触发的那一趟, 当天可能没有别的机会再拍。
  「今天拍没拍」看这个 workflow 自己今天的运行记录: 拍成了的那一趟, 后面「拍好了」那一步会跑, 没拍成就跳过 (MARKER_STEP);
  只有夜跑跑完之后拍的才写 taken=true。都只读 GitHub 的运行记录 (GITHUB_TOKEN, actions: read), 不读库: workbench 不在
  PostgREST 上, 快照表谁都没有直接读的权限。

没拍成要看得见 (D-269, 12-22 起): 缺 secret、没装依赖、SQL 没跑、调失败、读不到夜跑的运行记录, 都打一行说明; workflow 带着
  --strict 调, 这几样退出码 2, 那一步红、GitHub 发邮件。以前永远退出 0, 没拍成的那天也是绿的。该跳过的 (今天拍过了、夜跑没跑完、
  过了零点……) 照旧退出 0。不带 --strict 时照旧永远 0。快照自己一个 workflow, 红了不拦夜跑。
撞了 30 秒上限: 隔 20 秒再调一次 (12-22 起)。12-24 之前上限是 PostgREST 每条请求的 8 秒; 实测最慢 7.2 秒, 时快时慢, 估计是读盘 (没逐天核),
  所以给这一个函数单独放宽到 30 秒 (D-287), 别的请求照旧 8 秒。撞上限是整个退回去、一行都没写, 再调和第一次一样。
打出来的只有计数和状态词: 没有 note_id、账号、项目代号、库地址、报错正文。

用法:
    cd scripts && python workbench_snapshot.py                 # 手动: 今天的夜跑跑完了才拍 (要 SUPABASE_URL、SUPABASE_SERVICE_ROLE_KEY、
                                                              #   GH_TOKEN、GITHUB_REPOSITORY; 读不到夜跑的运行记录就不拍)
    python workbench_snapshot.py --force                      # 手动, 夜跑没跑完也照拍 (这一份不算「今天拍过」)
    python workbench_snapshot.py --event schedule             # 兜底那一趟的判法
守卫: scripts/check_workbench_snapshot.py (CI 的 python job; 全是合成数据, 不连库、不联网)。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import nightly_gate as NG  # noqa: E402 — D-198: nightly 那一趟怎么认、入库那一步跑没跑 (和夜跑的闸同一个判法)

FUNCTION = "workbench_take_snapshot"          # truth_vault 里的那个函数; EXECUTE 只给 service_role
WORKFLOW_FILE = "workbench-snapshot.yml"
NIGHTLY_FILE = "daily-sync.yml"               # 夜跑同步 (Daily TV sync); 兜底和手动那一趟看它今天定时那一趟跑完没有
NIGHTLY_OK = "success"                        # 绿了、入库那一步没跑 = 闸说不跑的那一趟 (D-198), 当它没有
NIGHTLY_SYNC_STEP = NG.INGEST_STEP[NIGHTLY_FILE]   # 夜跑的入库那一步 (daily-sync.yml, 守卫钉着同名)
NOT_SYNCED = "not_synced"                     # nightly_done_today(): 今天定时的夜跑已经结束了, 入库那一步没跑完
MARKER_STEP = "拍好了"                         # workflow 里拍成了才跑的那一步; 兜底那一趟靠它认今天拍没拍
BJ = timezone(timedelta(hours=8))             # 北京时间, 没有夏令时
LIMIT_S = 30                                  # 函数自己的 statement_timeout (schemas/workbench_v1.sql, 守卫钉着一样; D-287)
TIMEOUT_RETRY_S = 20                          # 撞了上限, 隔这么多秒再调一次 (只一次; 两次加起来不到 MIDNIGHT_MARGIN)
MIDNIGHT_MARGIN = timedelta(minutes=2)        # 拍之前离北京零点不到这么久就不拍: 函数按库里的钟 (now()) 定哪一天
REQUIRED_ENV = ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")
EVENTS = {"workflow_run": "夜跑跑完之后那一趟", "schedule": "兜底定时", "workflow_dispatch": "手动"}
# 函数回的每块行数 → 人话。键是 workbench.snapshot_items.block 的 CHECK 里那八个 (守卫钉着)。
BLOCKS = {
    "accounts": "账号底子",
    "content_counts": "写法提示·计数表",
    "content_notes": "写法提示·近 14 天每篇",
    "watch_24h": "值得盯·24 小时评论数",
    "watch_72h": "值得盯·「72h」曝光",
    "exposure_hints": "曝光提示",
    "boost_curves": "投流前后",
    "post_status": "帖子状态",
}
TIMEOUT_CODE = "57014"                        # 撞了 statement_timeout (LIMIT_S)
_CODE = re.compile(r"[A-Z0-9]{3,10}")
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_RULE = re.compile(r"wb-v\d{1,3}")


def say(msg: str) -> None:
    print(msg, flush=True)


# ════════════════════════════════════════════════════════════════════
# 拍不拍
# ════════════════════════════════════════════════════════════════════

def decide(event: str, now_bj: datetime, *, nightly: Callable[[], Optional[bool | str]],
           taken: Callable[[], Optional[bool]], upstream_event: str = "", upstream_created: Optional[datetime] = None,
           upstream_conclusion: str = "", force: bool = False, upstream_title: str = "") -> tuple[str, Optional[bool]]:
    """→ (动作, 查到的「今天拍没拍」: True / False / None = 查不到或没查)。
    动作: take / take_early / skip_taken / skip_not_nightly / skip_stale / skip_not_synced / skip_wait / skip_unknown。
    take_early: 手动勾了 force, 而今天定时的夜跑还没入库 (没跑完、结束了却没入库、或读不到): 照拍, 但不算「今天拍过」。
    nightly(): 今天 (北京) 定时的夜跑入库了没有 (nightly_done_today: True / False = 还没跑完 / NOT_SYNCED = 结束了、入库
    那一步没跑完 / None = 读不到); taken(): 今天拍好了没有。只有兜底那一趟才查 taken。
    upstream_conclusion 不再用来省掉查询 (D-198): 绿了也可能是闸说不跑的那一趟, 入库那一步没跑; 那时今天的夜跑还在后面
    (还没跑完), 不是「结束了没入库」。"""
    today = now_bj.date()
    if event == "workflow_run":
        if upstream_event != "schedule" and not NG.is_nightly({"event": upstream_event, "display_title": upstream_title}):
            return "skip_not_nightly", None
        if upstream_created is None or upstream_created.astimezone(BJ).date() != today:
            return "skip_stale", None
        done = nightly()            # 什么结论都看入库那一步: 绿了也可能是闸说不跑的那一趟, 红了可能在入库之前
        if done is None:
            return "skip_unknown", None
        if done is True:
            return "take", None
        return ("skip_wait" if upstream_conclusion == NIGHTLY_OK and done is False else "skip_not_synced"), None
    done = nightly()
    if event == "workflow_dispatch" and force:
        return ("take" if done is True else "take_early"), None
    if done is None:
        return "skip_unknown", None
    if done == NOT_SYNCED:
        return "skip_not_synced", None
    if done is not True:
        return "skip_wait", None
    if event != "schedule":
        return "take", None
    seen = taken()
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


def _sync_step_ran(api: Callable[[str], Any], run_id: Any) -> bool:
    """夜跑那一趟的入库那一步 (NIGHTLY_SYNC_STEP) 跑完了没有 (success / failure)。排队时就被取消的一步都没有;
    在它之前就红了 (缺 secret、装依赖失败) 它是 skipped; 闸说不跑的那一趟 job 是 skipped, 也没有。判法在 nightly_gate。"""
    return NG.ingest_ran(api, NIGHTLY_FILE, run_id)


def nightly_done_today(api: Callable[[str], Any], today_bj: date) -> Optional[bool | str]:
    """今天 (北京日期, 按运行的创建时刻) 起的定时夜跑或 nightly 那一趟 (D-198) 跑完、入库了没有。别的手动跑的夜跑不算。
    → True: 跑完了, 入库那一步跑完了 (什么结论都一样); 绿了、入库那一步没跑的是闸说不跑的那一趟, 当它没有;
      NOT_SYNCED: 结束了, 入库那一步没跑完, 今天也没有还没跑完的; False: 还没跑完、还没起跑; None: 查不到。"""
    try:
        runs = api(f"actions/workflows/{NIGHTLY_FILE}/runs?per_page=20").get("workflow_runs") or []
        ended = running = False
        for run in runs:
            if run.get("event") != "schedule" and not NG.is_nightly(run):
                continue
            created = _parse_ts(run.get("created_at"))
            if created is None or created.astimezone(BJ).date() != today_bj:
                continue
            if run.get("status") != "completed":
                running = True
                continue
            if _sync_step_ran(api, run["id"]):
                return True
            if run.get("conclusion") == NIGHTLY_OK:
                continue            # 闸说不跑的那一趟: 不是「结束了没入库」, 今天的夜跑可能还在后面
            ended = True
        return NOT_SYNCED if ended and not running else False
    except Exception:  # noqa: BLE001 — 查不到就是查不到, 由调用方不拍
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


FORCE_HINT = "; 真要拍就勾上 force 再点一次 (本机加 --force), 满 7 / 14 天那一笔会按这时的数记下"
RETRY = {"workflow_run": "; 兜底定时要是有一趟在北京零点前起跑会再试, 也可以在 Actions 里手动点一次",
         "schedule": "; 后面的兜底定时要是在北京零点前起跑会再试",
         "workflow_dispatch": "; 再点一次就是重试"}


def report(event: str, action: str, seen: Optional[bool], status: str, detail: Any, now_bj: datetime,
           upstream_created: Optional[datetime] = None, forced: bool = False, unsynced: bool = False) -> list[str]:
    """unsynced: 查到今天定时的夜跑已经结束了、入库那一步没跑完 (NOT_SYNCED); 只影响 force 那一行怎么说。"""
    who = EVENTS.get(event, "")
    head = f"工作台快照 ({who}): "
    hint = FORCE_HINT if event == "workflow_dispatch" else ""
    if action == "skip_taken":
        return [head + f"今天 (北京 {now_bj:%Y-%m-%d}) 已经拍过了, 这一趟不动"]
    if action == "skip_midnight":
        return [head + f"现在是北京 {now_bj:%m-%d %H:%M}, 离零点不到 {MIDNIGHT_MARGIN.seconds // 60} 分钟 (或者已经过了): "
                "这时调, 快照和满 7 / 14 天那一笔可能记到第二天、用的却是这一天夜跑的数, 不拍"]
    if action == "skip_not_synced":
        return [head + f"今天 (北京 {now_bj:%Y-%m-%d}) 定时的夜跑已经结束了, 但入库那一步没跑完 (在它之前就红了、被人取消"
                "或者排队时被挤掉), 当它今天没跑, 不拍" + hint]
    if action == "skip_not_nightly":
        return [head + "触发这一趟的夜跑不是定时起的 (手动跑的夜跑可能只跑一个项目、可能 dry run), 不拍"]
    if action == "skip_stale":
        if upstream_created is None:
            return [head + "认不出触发这一趟的夜跑是哪天起的, 不拍"]
        return [head + f"触发这一趟的夜跑是北京 {upstream_created.astimezone(BJ):%m-%d} 起的, 现在已经是北京 "
                f"{now_bj:%m-%d %H:%M}, 过了零点; 这时拍的是前一天的数, 不拍 (等今天定时的夜跑跑完那一趟)"]
    if action == "skip_wait":
        return [head + f"今天 (北京 {now_bj:%Y-%m-%d}) 定时的夜跑还没跑完 (或者还没起跑), 这时拍的是前一天的数, 不拍" + hint]
    if action == "skip_unknown":
        return [head + "读不到夜跑的运行记录, 不知道今天定时的夜跑跑完没有, 不拍" + hint]
    retry = RETRY.get(event, "")
    lines: list[str] = []
    if status == "taken":
        out = taken_lines(detail)
        lines = [head + out[0]] + out[1:]
    elif status == "no_env":
        lines = [head + f"没配 {detail}, 没拍"]
    elif status == "no_deps":
        lines = [head + "没装 supabase 的 Python 包, 没拍"]
    elif status == "missing_sql":
        lines = [head + "还没建 (schemas/workbench_v1.sql 没在库里跑过), 没拍"]
    elif status == "timeout":
        lines = [head + f"撞了 {LIMIT_S} 秒上限 ({TIMEOUT_CODE}), 隔 {TIMEOUT_RETRY_S} 秒再调还是撞, 没拍成{retry}"]
    else:
        lines = [head + f"调用失败 ({detail}), 没拍成, 正文不打印{retry}"]
    if forced and action == "take_early" and unsynced:
        lines.append("  勾了 force: 今天定时的夜跑已经结束了、入库那一步没跑完, 照拍, 拍的是前一天的数" + (
            "; 这一份不算今天拍过 (「拍好了」那一步不跑); 今天不会再有定时的夜跑来替换它, 满 7 / 14 天那一笔按这时的数记下"
            if status == "taken" else ""))
    elif forced and action == "take_early":
        lines.append("  勾了 force: 今天定时的夜跑还没跑完 (或者读不到), 照拍" + (
            "; 这一份不算今天拍过 (「拍好了」那一步不跑), 夜跑跑完之后照常拍、替换它; 满 7 / 14 天那一笔不跟着换"
            if status == "taken" else ""))
    elif forced:
        lines.append("  勾了 force: 今天定时的夜跑已经跑完了, 和不勾一样")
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
         api: Optional[Callable[[str], Any]] = None, now: "Optional[datetime | Callable[[], datetime]]" = None,
         env=None, sleep: Callable[[float], None] = time.sleep) -> int:
    env = os.environ if env is None else env
    ap = argparse.ArgumentParser(description="工作台每天的快照 (一次 PostgREST 调用; 打出来的只有计数和状态词)")
    ap.add_argument("--event", default=env.get("GITHUB_EVENT_NAME") or "workflow_dispatch",
                    help="workflow_run / schedule / workflow_dispatch (缺省读 GITHUB_EVENT_NAME, 再缺省当手动)")
    ap.add_argument("--force", action="store_true",
                    help="手动那一趟: 今天定时的夜跑没入库也照拍, 这时拍的不算「今天拍过」 (缺省读 FORCE=true; 别的触发方式不认)")
    ap.add_argument("--strict", action="store_true", help="没拍成 (或者读不到夜跑的运行记录) 时退出码 2; 该跳过的照旧 0。workflow 带着它")
    args = ap.parse_args(argv)
    _quiet_logs()
    force = args.force or (env.get("FORCE") or "").strip().lower() == "true"
    status = _run(args.event, call=call, api=api, now=now, env=env, force=force, sleep=sleep)
    # 只写一次: workflow 里「拍好了」那一步看它。夜跑跑完之前勾 force 拍的 (taken_early) 不算, 兜底照常补
    _set_output(status == "taken", env)
    if status in ("taken", "taken_early") or (status.startswith("skip_") and status != "skip_unknown"):
        return 0
    return 2 if args.strict else 0


def _run(event: str, *, call: Callable[[], Any], api: Optional[Callable[[str], Any]],
         now: "Optional[datetime | Callable[[], datetime]]", env, force: bool = False,
         sleep: Callable[[float], None] = time.sleep) -> str:
    """拍或不拍, 打字; 回状态词。now: 测试用的钟 (一个时刻, 或者每次调都回当时时刻的函数)。"""
    if event not in EVENTS:
        say("工作台快照: 不认识的触发方式, 什么都没做")
        return "bad_event"

    def clock() -> datetime:
        t = now() if callable(now) else now
        return (t or datetime.now(timezone.utc)).astimezone(BJ)
    now_bj = clock()
    forced = force and event == "workflow_dispatch"

    def github() -> Optional[Callable[[str], Any]]:
        if api is not None:
            return api
        repo, token = (env.get("GITHUB_REPOSITORY") or "").strip(), (env.get("GH_TOKEN") or "").strip()
        return github_api(repo, token) if repo and token else None

    night: list = []

    def nightly() -> Optional[bool | str]:
        get = github()
        got = None if get is None else nightly_done_today(get, now_bj.date())
        for pause in (NG.RETRY_SLEEPS if get is not None else ()):    # 读不到就重试 3 次, 和夜跑的闸一样 (D-198)
            if got is not None:
                break
            sleep(pause)
            got = nightly_done_today(get, now_bj.date())
        night.append(got)
        return got

    def seen_today() -> Optional[bool]:
        get = github()
        return None if get is None else taken_today(get, now_bj.date(), env.get("GITHUB_RUN_ID") or "")

    upstream_created = _parse_ts(env.get("NIGHTLY_CREATED_AT"))
    action, seen = decide(event, now_bj, nightly=nightly, taken=seen_today,
                          upstream_event=(env.get("NIGHTLY_EVENT") or "").strip(), upstream_created=upstream_created,
                          upstream_conclusion=(env.get("NIGHTLY_CONCLUSION") or "").strip(), force=forced,
                          upstream_title=(env.get("NIGHTLY_TITLE") or "").strip())
    missing = [n for n in REQUIRED_ENV if not (env.get(n) or "").strip()]
    if action in ("take", "take_early") and not missing:
        # 上面读 GitHub 要几秒到一分钟; 函数按调用那一刻库里的钟定哪一天。再看一眼钟, 离北京零点太近就不拍
        late = clock()
        if (late + MIDNIGHT_MARGIN).date() != now_bj.date():
            action, now_bj = "skip_midnight", late
    if action not in ("take", "take_early"):
        for line in report(event, action, seen, "", None, now_bj, upstream_created):
            say(line)
        return action
    if missing:
        status, detail = "no_env", "、".join(missing)
    else:
        status, detail = take(call)
        retried = status == "timeout"
        if retried:
            sleep(TIMEOUT_RETRY_S)
            status, detail = take(call)
    for line in report(event, action, seen, status, detail, now_bj, forced=forced, unsynced=NOT_SYNCED in night):
        say(line)
    if not missing and retried and status == "taken":
        say(f"  第一次撞了 {LIMIT_S} 秒上限, 隔 {TIMEOUT_RETRY_S} 秒再调才拍成: 平时只用几秒, 看一眼库是不是慢了")
    return "taken_early" if status == "taken" and action == "take_early" else status


if __name__ == "__main__":
    sys.exit(main())
