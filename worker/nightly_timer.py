"""worker/nightly_timer.py —— tv-worker 里按点派夜跑的小定时器 (S-26, D-198)。

GitHub 的定时 12 月起晚 20–26 小时才起跑, 还在越来越晚。tv-worker 本来就一直开着 (1 个副本), 这里加一个后台线程:
每 5 分钟看一眼, 到点 (UTC) 就经 GitHub 的接口派一趟 workflow_dispatch, 只带 nightly=true (别的输入全用缺省):
  daily-sync.yml 02:17, features-sync.yml 12:47, first-image-sync.yml 15:37 (2026-12-22 加; 都和 workflow 的 cron 同一个
  时刻); 到点之后 8 小时内都算这一格。
nightly 那一趟和定时那一趟跑的一模一样。GitHub 自己的定时留着兜底: 晚到时它的闸 (scripts/nightly_gate.py) 看到 nightly
入了库就不跑。不花钱: 公开仓的 Actions 不计费, 这个服务本来就在跑。

开关: Railway 变量 TV_NIGHTLY_DISPATCH_TOKEN (fine-grained 令牌, 只对 truth-vault、只给 Actions 读写)。
  没配: 不起线程, 什么都不变 (/health 的 nightly_timer 是 off)。
  配了: 启动时读一次, 立刻从进程环境里删掉 (_run 起的脚本不继承它, _run 自己也再删一遍); 日志和 /health 只有状态词,
  不出令牌、不出请求头、不出报错正文。删不掉的一份: 进程启动时的原始环境块 (/proc/<pid>/environ) 里还有它,
  同一个用户的进程 (_run 起的脚本也是) 去读 /proc/<worker 的 pid>/environ 还读得到。这是留着的风险 (RISKS R-032)。
/health 的状态词 (每个 workflow 一个; 只说最近一格): dispatched 派出去了 / running 在跑 / done 跑成了 (整趟绿) /
  failed 跑完了但是红的 (12-22 加: 以前跑红也写 done, 12-22 02:20 那趟 5 个项目没入库, 这里照样是 done) / waiting 等着 /
  gave_up 这一格不再派了 / error、token_rejected 派不出去。failed 之后不自动重派 (入库那一步已经跑过了), 要人看那一趟的日志、
  手动补跑; 补跑成了它也不改口, 到下一格才变。
每一格怎么判 (只在格子里, 每 5 分钟一次; 格子和闸同一个口径, scripts/nightly_gate.py 的 SLOT / slot_start):
  · 读这个 workflow 最近 30 趟。这一格里 (创建在这一格的起点之后) 有一趟定时或 nightly 还没跑完, 或者跑完了、
    入库那一步跑了 → 不派。和 nightly 那一趟自己的闸同一个口径: 不会派出去一趟、被闸挡掉、再派一趟地转圈。
    上一格晚到的定时那一趟 (创建在这一格的起点之前) 不算: 它是昨天那一格的。
  · 刚派过、30 分钟内还没在列表里看到那一趟 → 等。
  · 这一格已经有 3 趟 nightly (被同组新来的挤掉、在入库之前就红了) → 不再派 (gave_up), 等人看。
  · 有一趟 (什么触发的都算) 排着队还没开跑 → 等 (waiting): 这时派, 同组新来的会把排着的那一趟挤掉 (比如人手动点的)。
  · 不然就派。派成了记在内存里; 重启之后照样靠读运行记录判, 不会因为重启多派。
  · 401 / 403 → token_rejected, 一小时内不再试; 别的错 → 下一个 5 分钟再试。
守卫: scripts/check_nightly_timer.py (假的 GitHub, 不联网)。
"""

from __future__ import annotations

import importlib.util
import json
import logging
import os
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Optional

TOKEN_ENV = "TV_NIGHTLY_DISPATCH_TOKEN"
REPO = "TangVarie/truth-vault"
WINDOW = timedelta(hours=8)
TICK_S = 300
REJECTED_BACKOFF = timedelta(hours=1)
SEEN_WAIT = timedelta(minutes=30)          # 派成之后等这么久还没在列表里看到那一趟, 才当它丢了
MAX_PER_SLOT = 3                           # 一格最多几趟 nightly (含重启之前派的, 按运行记录数)

logger = logging.getLogger("tv-worker.nightly")


class HttpError(Exception):
    """GitHub 回了非 2xx。只带状态码。"""

    def __init__(self, status: int):
        super().__init__(f"HTTP {status}")
        self.status = status


def _gate_module():
    """scripts/nightly_gate.py (只用标准库; gate 那个 job 跑的就是它)。worker 的 root 是仓根, scripts/ 在下面。"""
    path = Path(__file__).resolve().parent.parent / "scripts" / "nightly_gate.py"
    spec = importlib.util.spec_from_file_location("nightly_gate", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def github_http(token: str) -> Callable[..., tuple[int, Any]]:
    """(method, path, body=None) → (状态码, JSON 或 None)。非 2xx 抛 HttpError (只带状态码)。"""
    def call(method: str, path: str, body: Any = None) -> tuple[int, Any]:
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                   "X-GitHub-Api-Version": "2022-11-28"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{path}", data=data, headers=headers,
                                     method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read()
                return resp.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as exc:
            raise HttpError(exc.code) from None
    return call


class NightlyTimer:
    def __init__(self, http: Callable[..., tuple[int, Any]], *, gate=None,
                 now: Optional[Callable[[], datetime]] = None):
        self._http = http
        self._ng = gate or _gate_module()
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._done: dict = {}                 # (workflow, 格子起点) → done / failed: 看到入库了, 这一格不用再读
        self._posted: dict = {}               # (workflow, 格子起点) → 这个进程派成的时刻
        self._rejected_until: Optional[datetime] = None
        self._last: dict = {}
        self.status = "on"

    def _api(self, path: str) -> Any:
        return self._http("GET", path)[1] or {}

    def tick(self) -> None:
        now = self._now()
        self._done = {k: v for k, v in self._done.items() if now - k[1] < timedelta(days=2)}
        words = []
        for wf, (hh, mm) in self._ng.SLOT.items():           # 时刻在闸那边 (守卫核过和 cron 一致)
            start = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if not start <= now < start + WINDOW:
                continue
            word = self._slot(wf, start, now)
            words.append(f"{wf} {word}")
            if self._last.get(wf) != word:              # 只在变了的时候打一行; 只有状态词
                logger.info("nightly timer: %s %s", wf, word)
                self._last[wf] = word
        if words:                                        # 两格会重叠 (特征层到 20:47, 首图从 15:37 起): 都报, 不许后一个盖掉前一个
            self.status = " · ".join(words)

    def _slot(self, wf: str, start: datetime, now: datetime) -> str:
        ng, key = self._ng, (wf, start)
        if key in self._done:
            return self._done[key]
        if self._rejected_until is not None and now < self._rejected_until:
            return "token_rejected"
        try:
            runs = ng.list_runs(self._api, wf)
            since = start - ng.SLOT_MARGIN                   # 这一格: 和闸的 slot_start 同一个起点
            hit, run = ng.cover_run(self._api, wf, runs, since=since, kinds=("schedule", "nightly"))
            if hit == "ingested":                            # 入库那一步跑过了, 不再派; 整趟是绿是红分开说
                self._done[key] = "done" if run.get("conclusion") == "success" else "failed"
                return self._done[key]
            if hit == "active":
                return "running"
            mine = [c for c in (ng.parse_ts(r.get("created_at")) for r in runs if ng.is_nightly(r))
                    if c is not None and c >= since]
            posted = self._posted.get(key, [])
            if posted and now - posted[-1] < SEEN_WAIT and not any(c >= posted[-1] - timedelta(minutes=2) for c in mine):
                return "waiting"
            if max(len(mine), len(posted)) >= MAX_PER_SLOT:
                return "gave_up"
            if any(r.get("status") not in ("completed", "in_progress") for r in runs):
                return "waiting"                             # 有一趟排着: 这时派会把它挤掉, 下一个 5 分钟再看
            status, _ = self._http("POST", f"actions/workflows/{wf}/dispatches",
                                   {"ref": "main", "inputs": {"nightly": "true"}})
            if status not in (200, 204):
                return "error"
            self._posted.setdefault(key, []).append(now)
            return "dispatched"
        except HttpError as exc:
            if exc.status in (401, 403):
                self._rejected_until = now + REJECTED_BACKOFF
                return "token_rejected"
            return "error"
        except Exception:  # noqa: BLE001 — 下一个 5 分钟再试; 不打报错正文
            return "error"


_timer: Optional[NightlyTimer] = None


def status() -> str:
    """/health 用: off (没配令牌) / on (刚起, 还没进过格子) / 「<workflow> <状态词>」(最近一次的结果; 两格重叠时用 · 隔开)。"""
    return "off" if _timer is None else _timer.status


def child_env(env=None) -> dict:
    """给 _run 起的脚本用的环境: 去掉令牌 (start() 已经删过, 这里再兜一次)。"""
    return {k: v for k, v in (os.environ if env is None else env).items() if k != TOKEN_ENV}


def start(env=None, *, http_factory: Callable[[str], Callable[..., tuple[int, Any]]] = github_http,
          run_thread: bool = True) -> bool:
    """配了令牌才起 (后台守护线程, 每 TICK_S 秒 tick 一次)。令牌读一次就从 env 里删掉。没配: 什么都不碰, 回 False。"""
    global _timer
    env = os.environ if env is None else env
    token = (env.get(TOKEN_ENV) or "").strip()
    if not token or _timer is not None:
        return False
    env.pop(TOKEN_ENV, None)
    try:
        timer = NightlyTimer(http_factory(token))
    except Exception:  # noqa: BLE001 — 起不来也不能拖垮 worker
        logger.warning("nightly timer: could not start")
        return False
    _timer = timer
    if run_thread:
        stop = threading.Event()

        def loop() -> None:
            while not stop.is_set():
                try:
                    timer.tick()
                except Exception:  # noqa: BLE001
                    timer.status = "error"
                stop.wait(TICK_S)
        threading.Thread(target=loop, name="nightly-timer", daemon=True).start()
    logger.info("nightly timer: on")
    return True
