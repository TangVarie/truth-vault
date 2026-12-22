"""worker/app.py — FastAPI 端点(部署在 Railway)。

为什么在 Railway:当初(D-038 收尾)GitHub Actions 海外 runner 连不上旧中转站(connect=0),essence / 策展搬到这里跑。
D-100(10-09)起换了新中转站, GitHub 直连得上: daily-sync 的 essence、策展, recurate-lessons, D-233 的馆员预热都回到
GitHub 直跑(GitHub 仍要 ANTHROPIC_API_KEY / ANTHROPIC_BASE_URL)。本服务现在只剩特征层 /annotate-features 有调用方
(features-sync / backfill-features, 保留 GitHub 的失败→邮件告警); /annotate-essence、/curate 保留可用但没有调用方 (S-08)。

  POST /annotate-essence  body={project, limit?, dry_run?, reannotate?}
  POST /annotate-features body={project, limit?, dry_run?, reannotate?, run_tag?, single?, code_only?, model?, note_ids?, done_by?, bank?, code_extractor?}
                          bank (D-128) 只收 feature_bank.BANKS 的键 (primary / reader); 响应永远回显 bank
  POST /curate            body={project?, limit?, dry_run?, recurate?: "stale"|"all"}
  GET  /health            → {ok, service, auth{ok,required,mode}, config{...}, running[], relay{...}, nightly_timer}

并发: 每个脚本同一时刻只跑一个(_script_lock)。抢不到锁 → **409** + detail 说明,
     调用方当【幂等瞬时失败】处理、下轮再来(见 _script_lock docstring)。

实现:subprocess 跑【现有的、已验证的】scripts/annotate_essence_pass.py /
     curate_flywheel_lessons.py —— 不重写标注逻辑,只换运行环境(Railway 连得上网关)。
     脚本本就读 ANTHROPIC_BASE_URL/KEY + ESSENCE_MODEL,按 essence_annotated_at IS NULL
     续作、幂等;跑不完下一轮 cron 接着跑。
返回 200 + {ok, returncode, stdout_tail, stderr_tail};returncode!=0 时 ok=false,
由 daily-sync 判该步失败(聚合 → 整 workflow 红 → GitHub 发邮件)。

鉴权:请求须带 header `X-Worker-Key: <key>`,和环境变量 WORKER_API_KEY 比;没配 WORKER_API_KEY 一律 401
     (仓库根 service_auth, SUP-001),不再静默放行;本地开发要免钥匙,显式设 WORKER_ALLOW_ANONYMOUS=1。

部署(Railway · 新建一个 service,与 librarian/onboarder 并存):
  root = repo 根(让 subprocess 能找到 scripts/)
  build: pip install -r worker/requirements.txt
  start: uvicorn worker.app:app --host 0.0.0.0 --port $PORT
  healthcheck: /health
  env:  SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY /
        ANTHROPIC_API_KEY / ANTHROPIC_BASE_URL(用【能跑通的那条通道】)/
        ESSENCE_MODEL(可选,默认 claude-sonnet-5-5)/ WORKER_API_KEY(鉴权,必配:没配一律 401)/
        WORKER_RUN_TIMEOUT_S(可选,单次 subprocess 硬超时,默认 900)/
        ANTHROPIC_BASE_URL_BACKUP + ANTHROPIC_API_KEY_BACKUP(可选,备用中转站,两个都配才启用, D-148)/
        RELAY_FORCE(可选,backup / primary / 空=自动)。子进程继承这些 env; 运行手册见
        docs/12-daily-sync-troubleshooting.md「备用中转站 (D-148)」。
        TV_NIGHTLY_DISPATCH_TOKEN(可选, S-26 / D-198: 配了才起按点派夜跑的定时器, 见 worker/nightly_timer.py;
        读一次就从环境里删掉, 子进程不继承)。
"""

from __future__ import annotations

import logging
import os
import re
import subprocess
import sys
import threading
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

# 仓库根的共享鉴权闸(跨库审计 SUP-001)。三个服务的 Railway root 都是 repo
# 根(各自 Railway 服务设置里的启动命令都是 `uvicorn <svc>.app:app`), 所以顶层
# 模块对三边都可导入; 它只用标准库, 不给任何一个服务加依赖。
import service_auth
# 仓库根的备用中转站 (D-148) 共享核心, 同 service_auth 只用标准库。worker 自己不调模型 (子进程调), 这里只为 /health 回显模式。
import relay_failover
# S-26 / D-198: 按点派夜跑的小定时器。只有配了 TV_NIGHTLY_DISPATCH_TOKEN 才起, 没配什么都不变。
from worker import nightly_timer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("tv-worker")


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    # 令牌读一次就从环境里删掉, 下面 _run 起的脚本不继承它 (D-198)。
    nightly_timer.start()
    yield


app = FastAPI(title="Truth Vault Worker", version="1", lifespan=_lifespan)

# repo 根 = worker/ 的上一级;scripts/ 在它下面。
_REPO_ROOT = Path(__file__).resolve().parent.parent
_SCRIPTS_DIR = _REPO_ROOT / "scripts"

# 单次 subprocess 的硬超时(秒)。essence 默认 --limit 50,约几分钟内完成;
# 跑不完下一轮 cron 接着跑(脚本按 essence_annotated_at IS NULL 续作,幂等)。
# 若 Railway HTTP 边缘超时(部分套餐 ~5min),把 daily-sync 的 limit 调小即可。
_RUN_TIMEOUT_S = int(os.environ.get("WORKER_RUN_TIMEOUT_S", "900"))
_TAIL = 4000  # 回传给调用方的 stdout/stderr 末尾字节数(控响应体)

# 每脚本互斥锁 —— 同一个脚本同一时刻只准跑一个进程。
#
# 为什么需要: daily-sync.yml:181 和 backfill-essence.yml:118 打的是【同一个】
# /annotate-essence。annotate_essence_pass.py 开工时 SELECT `essence_annotated_at
# IS NULL` 拿一批, 两个 run 同时跑就会各自快照【同一批】笔记 → 重复烧 LLM、且
# 非确定性地互相覆盖 essence。backfill-essence.yml:30 的 concurrency group 只挡
# backfill 自己(而且是 per-project), 挡不住跨 workflow 相撞 —— 那道闸只在 GitHub
# 侧, 而真正被共享的资源是 worker 这一个进程, 所以锁必须落在这里。
#
# 语义: 非阻塞。抢不到 → 409 + busy=true, 调用方按【幂等瞬时失败】处理下轮再来
# (daily-sync.yml worker_fail_kind() 已把 409 归入 transient; backfill 本就对
# 非 200 退避重试)。绝不阻塞等待 —— 一等就撞 Railway 边缘 ~5min 超时, 白占连接。
#
# ⚠️ 边界: 这是【进程内】锁, 只在 Railway 单实例下成立(当前部署即单实例)。
#    真要多副本, 得换成 Postgres advisory lock —— 那时把本函数换掉即可, 调用方
#    契约(409 busy)不用动。
_SCRIPT_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


@contextmanager
def _script_lock(script: str):
    """非阻塞地独占 <script>;已有人在跑就抛 409。"""
    with _LOCKS_GUARD:
        lock = _SCRIPT_LOCKS.setdefault(script, threading.Lock())
    if not lock.acquire(blocking=False):
        logger.warning("busy: %s already running, rejecting with 409", script)
        raise HTTPException(
            status_code=409,
            detail=f"{script} is already running; retry later (work is idempotent)",
        )
    try:
        yield
    finally:
        lock.release()


def _check_auth(provided: str | None) -> None:
    """没配 key 就**一律 401**, 不再静默放行(跨库审计 SUP-001)。

    判据统一在仓库根的 ``service_auth`` 里 —— 三个服务原来各存一份
    一模一样的实现, 而它们守的是同一条安全不变量: 漂了就意味着某个
    服务悄悄还开着, 且没有任何症状。
    """
    try:
        service_auth.resolve("WORKER", provided, header="X-Worker-Key")
    except service_auth.AuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


def _run(script: str, args: list[str]) -> dict:
    """跑 scripts/<script> <args>,捕获输出。

    env 继承本进程(Railway 上配了 SUPABASE_* / ANTHROPIC_*)。脚本用
    `from _common import ...`,靠 sys.path[0]=脚本所在目录解析;mappings/ 由
    _common 的 `Path(__file__)...` 定位,与 cwd 无关。

    ⚠️ 这是【阻塞】函数(subprocess.run 同步等子进程)。**必须经 run_in_threadpool
    在线程里跑**,绝不能在 async 端点里直接调用 —— 否则一次几分钟的 essence 会把
    事件循环堵死,/health 失联 → Railway 健康检查超时把容器重启 → 杀掉本次 run
    (实测:50 条/轮在 ~301s 被重启,只标了 23 条)。
    """
    path = _SCRIPTS_DIR / script
    if not path.exists():
        raise HTTPException(status_code=500, detail=f"script not found: {path}")
    cmd = [sys.executable, str(path), *args]
    logger.info("run: %s", " ".join(cmd))
    try:
        with _script_lock(script):
            proc = subprocess.run(
                cmd, cwd=str(_REPO_ROOT), capture_output=True, text=True,
                timeout=_RUN_TIMEOUT_S, env=nightly_timer.child_env(),   # 不带派夜跑的令牌 (D-198)
            )
    except subprocess.TimeoutExpired as exc:
        logger.warning("timeout after %ss: %s %s", _RUN_TIMEOUT_S, script, args)
        partial = exc.stdout if isinstance(exc.stdout, str) else ""
        return {
            "ok": False, "returncode": 124, "timed_out": True,
            "stdout_tail": partial[-_TAIL:],
            "stderr_tail": f"timeout after {_RUN_TIMEOUT_S}s "
                           f"(调小 daily-sync 的 limit 或调大 WORKER_RUN_TIMEOUT_S)",
        }
    if proc.returncode != 0:
        logger.warning("non-zero exit %s: %s %s", proc.returncode, script, args)
    return {
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "stdout_tail": proc.stdout[-_TAIL:],
        "stderr_tail": proc.stderr[-_TAIL:],
    }


async def _json_body(request: Request) -> dict:
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="body must be JSON")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="body must be a JSON object")
    return body


def _limit_arg(body: dict, default: int = 50) -> str:
    try:
        n = int(body.get("limit", default) or default)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="limit must be an integer")
    if n <= 0:
        raise HTTPException(status_code=400, detail="limit must be positive")
    return str(n)


def _running_scripts() -> list[str]:
    """当前持锁(=正在跑)的脚本名。

    ⚠️ 必须在 _LOCKS_GUARD 下先【快照】再判 locked(): _script_lock() 会对
    _SCRIPT_LOCKS 做 setdefault, 那是**插入**。边插边遍历同一个 dict, CPython
    会抛 RuntimeError: dictionary changed size during iteration —— 于是
    /health 变 500, Railway 健康检查失败把容器重启。最容易撞上的正是冷启动:
    Railway 在探活, 第一个 job 同时进来 (codex PR#104 review)。
    """
    with _LOCKS_GUARD:
        snapshot = list(_SCRIPT_LOCKS.items())
    return sorted(name for name, lk in snapshot if lk.locked())


def _safe_origin(url: str | None) -> str | None:
    """把 URL 削成 scheme://host[:port], 丢掉 userinfo / path / query。

    为什么: /health **没有鉴权**(它得让 Railway 探活), 而 ANTHROPIC_BASE_URL
    指向中转站, 可能带租户路径、query 里的凭据、甚至 user:pass@ 形式的
    URI userinfo。原样回显等于把它们发给任何一个匿名调用方 —— 这和本端点
    自己承诺的"只报有没有配、不报值"直接矛盾 (codex PR#104 review)。
    保留 host 是因为诊断价值全在这: 一眼看出指的是中转站还是 api.anthropic.com。
    解析失败不猜, 返回 "(unparseable)" —— 绝不 fallback 回原值。
    """
    if not url:
        return None
    try:
        from urllib.parse import urlsplit
        parts = urlsplit(url)
        if not parts.hostname:
            return "(unparseable)"
        host = parts.hostname
        # urlsplit().hostname 会把 IPv6 字面量的方括号剥掉, 直接拼端口就成了
        # https://2001:db8::1:8443 —— 既不合法也分不清哪段是端口。补回括号。
        # (codex PR#104 review)
        if ":" in host:
            host = f"[{host}]"
        origin = f"{parts.scheme}://{host}" if parts.scheme else host
        if parts.port:
            origin = f"{origin}:{parts.port}"
        return origin
    except Exception:
        return "(unparseable)"


def _relay_health(include_counts: bool) -> dict:
    """备用中转站 (D-148) 的模式 / 熔断状态: 只有布尔和枚举字符串, 绝不回显地址或 key。出错也不让 /health 500。"""
    try:
        return relay_failover.health(include_counts=include_counts)
    except Exception as exc:  # noqa: BLE001
        return {"relay_error": type(exc).__name__}


@app.get("/health")
def health() -> dict:
    """健康检查 + 【配置自曝】。

    为什么要曝鉴权状态: 让"key 配漏了"当场可见。docs/19:180-200 记过同型事故
    (配置错被 except 吞掉, 外面永远 200)。

    ⚠️ 这个自曝**不是防线** —— 没人会在事故之前来读 /health。防线是
       _check_auth 现在的 fail-closed(跨库审计 SUP-001): 没配 key 且没显式开
       匿名, 所有业务请求一律 401。自曝的价值是告诉运维"为什么全在 401"。

    ⚠️ 只回显【有没有配】, 绝不回显 key 本身。
    ⚠️ 保持 ok=True 不变 —— Railway healthcheck 靠它, 配置不全不该让容器起不来
       (那只会变成重启风暴, 而且重启治不好配置)。要看的是 auth.ok。
    """
    return {
        "ok": True,
        "service": "tv-worker",
        # ok=False = 这个 worker 现在不安全(锁死或显式匿名)。生产上应为 True。
        "auth": service_auth.auth_health("WORKER", header="X-Worker-Key"),
        "config": {
            "run_timeout_s": _RUN_TIMEOUT_S,
            "scripts_dir_ok": _SCRIPTS_DIR.is_dir(),
            "supabase_url": bool(os.environ.get("SUPABASE_URL")),
            "supabase_service_role_key": bool(os.environ.get("SUPABASE_SERVICE_ROLE_KEY")),
            "anthropic_api_key": bool(os.environ.get("ANTHROPIC_API_KEY")),
            # 只回显 scheme://host[:port] —— 见 _safe_origin()。
            "anthropic_base_url_origin": _safe_origin(os.environ.get("ANTHROPIC_BASE_URL")),
            "essence_model": os.environ.get("ESSENCE_MODEL") or "claude-sonnet-5-5 (default)",
            # 特征层 (docs/28, D-070): 没设就跟 essence 同一个模型。
            "feature_model": (os.environ.get("FEATURE_MODEL") or os.environ.get("ESSENCE_MODEL")
                              or "claude-sonnet-5-5 (default)"),
            # /curate 的子进程读 FLYWHEEL_CURATOR_MODEL (curate_flywheel_lessons.py), 与上面两个
            # 不是同一个变量; 之前 /health 不报它, 中转站不服务默认模型时 curate 整晚 systemic 红、
            # 看 /health 却一切正常 (D-090)。
            "curator_model": os.environ.get("FLYWHEEL_CURATOR_MODEL") or "claude-sonnet-5-5 (default)",
        },
        "running": _running_scripts(),
        # D-148: 模式 / 是否配了备用站 / RELAY_FORCE / 熔断。调用都在子进程里, 计数见各脚本的 Done 行, 这里不带。
        "relay": _relay_health(False),
        # S-26 / D-198: off = 没配令牌 / on = 刚起 / 「<workflow> <状态词>」= 最近一次的结果。只有状态词。
        "nightly_timer": nightly_timer.status(),
    }


_PROJECT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")


def _validate_project(raw, *, required: bool = True) -> str | None:
    if raw is None or raw == "":
        if required:
            raise HTTPException(status_code=400, detail="missing required field: project")
        return None
    if not isinstance(raw, str) or not _PROJECT_RE.match(raw):
        raise HTTPException(status_code=400, detail="project must match [A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
    return raw


@app.post("/annotate-essence")
async def annotate_essence(
    request: Request,
    x_worker_key: str | None = Header(default=None),
) -> dict:
    _check_auth(x_worker_key)
    body = await _json_body(request)
    project = _validate_project(body.get("project"), required=True)
    args = [project, "--limit", _limit_arg(body)]
    if body.get("dry_run"):
        args.append("--dry-run")
    if body.get("reannotate"):
        args.append("--reannotate")
    if body.get("only_missing_subtype"):      # 审计 C-03: 只补 direction_subtype 空的篇 (收敛, 可多轮)
        args.append("--only-missing-subtype")
    # 线程池跑阻塞 subprocess,别堵事件循环(见 _run docstring)。
    res = await run_in_threadpool(_run, "annotate_essence_pass.py", args)
    res["action"] = "annotate-essence"
    res["project"] = project
    return res


_RUN_TAG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,39}$")
# 冒号要放行 (有的模型名带 :0 之类的尾巴), 但开头是「字母:」的是 extractor 标签 (jev:1.13.0 / llm:x),
# 不是模型名: pass 会把它拼成 llm:jev:1.13.0, 与 judge 写的 jev:1.13.0 永远对不上 (D-085)。
# pass 自己也拒 (退出 2); 这里在门口先拦, 给调用方一个 400 而不是一次白跑的子进程。
_MODEL_RE = re.compile(r"^(?![A-Za-z]+:)[A-Za-z0-9][A-Za-z0-9_.:/-]{0,79}$")
# done_by 的每一项 —— 与 scripts/annotate_feature_pass.py 的 _DONE_BY_RE 逐字相同 (CI 比对)。
_DONE_BY_RE = re.compile(r"^[a-z]+:(?:[A-Za-z0-9.:/-][A-Za-z0-9_.:/-]{0,78}|[A-Za-z0-9.:/-]{0,79}%)$")
_DONE_BY_MAX = 8
_NOTE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")       # 形如 NUC_phase1_recXXXX; 它会拼进 argv
_NOTE_IDS_MAX = 200                                       # Railway 边缘 ~5min: 一次其实只跑得完 2–4 篇
# 题库键 (D-128) —— 与 scripts/feature_bank.py 的 BANKS 的键逐字相同 (CI 比对)。只收键, 不收路径:
# 走 HTTP 的永远是闭集里的一个名字, worker 自己部署里的 yaml 才是题面。
_BANKS = ("primary", "reader")
# 代码抽取器 (G-24) —— 与 scripts/feature_bank.py 的 CODE_EXTRACTORS 逐字相同 (CI 比对)。只配 code_only。
_CODE_EXTRACTORS = ("code:v1", "code:v2")


@app.post("/annotate-features")
async def annotate_features(
    request: Request,
    x_worker_key: str | None = Header(default=None),
) -> dict:
    """内容特征层抽取 pass (docs/28 §5, D-070)。与 /annotate-essence 同一套鉴权、同一个
    每脚本互斥锁 (锁按脚本名分, 所以 essence 和 features 可以同时跑, 各自不重入)。

    run_tag / single / model 是闸一用的旋钮 (每题单问 vs 分组、换模型对比); 默认
    primary + 分组 + FEATURE_MODEL。done_by 是续跑判据 (D-085, 默认 llm:%)。这些值都只在
    闭集/正则内放行 —— 它们会拼进 subprocess 参数。

    bank (D-128): 题库键, 闭集 _BANKS; 不带 = primary, 参数与 D-128 之前一样 (不加 --bank)。非 primary 的
    在起子进程之前就 400: run_tag 没给或是 primary (主键不含 bank_sha256, 会盖掉主题库的行)、code_only、
    没给 note_ids、没给 model、带 done_by。fqr- 前缀由 pass 按题库的 run_tag_prefix 再查一次 (退出 2)。
    响应永远带 bank (没带就是 "primary"): 调用方看不到这个字段 = 旧版 worker, 它会吞掉 bank 按主题库跑。
    """
    _check_auth(x_worker_key)
    body = await _json_body(request)
    project = _validate_project(body.get("project"), required=True)
    args = [project, "--limit", _limit_arg(body)]
    for flag in ("dry_run", "reannotate", "single", "code_only"):
        if body.get(flag):
            args.append("--" + flag.replace("_", "-"))
    if not body.get("code_only"):
        # 模型接口全挂时少打白打的请求: 一篇里有一组问到底 (重试 / 换备用站之后) 还是 api_error, 就不再问这一篇其余的组。
        # 结果和不带它一样 —— 有一组 api_error 的篇本来就整篇不落行、不带完成标记、不吃重试次数 (_is_systemic), 下一趟照常重抽。
        # 单篇的内容问题 (敏感词拦截 D-125、回复解析不出、答案不合格) 不算系统性故障, 照旧把每一组都问完。
        args.append("--early-stop-systemic")
    run_tag = body.get("run_tag")
    if run_tag is not None:
        if not isinstance(run_tag, str) or not _RUN_TAG_RE.match(run_tag):
            raise HTTPException(status_code=400, detail="run_tag must match [A-Za-z0-9][A-Za-z0-9_.-]{0,39}")
        args += ["--run-tag", run_tag]
    model = body.get("model")
    if model is not None:
        if not isinstance(model, str) or not _MODEL_RE.match(model):
            raise HTTPException(
                status_code=400,
                detail="model must match [A-Za-z0-9][A-Za-z0-9_.:/-]{0,79} and must not be an extractor tag "
                       "like jev:1.13.0 / llm:x (the pass writes llm:<model>; to skip notes judge already "
                       "answered, send done_by instead)")
        args += ["--model", model]
    # D-085: 「谁答过就算答过」。judge 做 primary 之后夜跑要带 done_by (如 ["jev:1.13.0", "llm:%"]),
    # 否则 judge 答过的笔记会被 Opus 再抽一遍; 与 count_unannotated_features.py --done-by 给同一个值。
    done_by = body.get("done_by")
    if done_by is not None:
        if (not isinstance(done_by, list) or not done_by or len(done_by) > _DONE_BY_MAX
                or not all(isinstance(x, str) and _DONE_BY_RE.match(x) for x in done_by)):
            raise HTTPException(
                status_code=400,
                detail=f"done_by must be a non-empty list (≤{_DONE_BY_MAX}) of extractor values or "
                       'prefixes ending in %, e.g. ["jev:1.13.0", "llm:%"]')
        if body.get("code_only"):
            raise HTTPException(status_code=400, detail="done_by only applies to model runs, not code_only")
        args += ["--done-by", ",".join(done_by)]
    # 闸一 (D-079/D-081): 指定 note_id 只跑这几篇 —— 100 篇样本散在 5 个项目里, 其中 3 个是
    # on_demand, 灌整个项目要烧 2,600 篇。列表原样交给 pass 的 --note-ids (逗号分隔),
    # pass 再按项目取交集, 别的项目的 id 会被静默丢掉, 所以调用方要按项目分组。
    note_ids = body.get("note_ids")
    if note_ids is not None:
        if (not isinstance(note_ids, list) or not note_ids or len(note_ids) > _NOTE_IDS_MAX
                or not all(isinstance(x, str) and _NOTE_ID_RE.match(x) for x in note_ids)):
            raise HTTPException(
                status_code=400,
                detail=f"note_ids must be a non-empty list (≤{_NOTE_IDS_MAX}) of ids matching "
                       "[A-Za-z0-9_-]{1,80}")
        args += ["--note-ids", ",".join(note_ids)]
    bank = body.get("bank")
    if bank is not None:
        if not isinstance(bank, str) or bank not in _BANKS:
            raise HTTPException(status_code=400, detail=f"bank must be one of {list(_BANKS)}")
        if bank != "primary":
            why = _secondary_bank_refusal(body, run_tag, model, note_ids, done_by)
            if why:
                raise HTTPException(status_code=400, detail=f"bank={bank}: {why}")
        args += ["--bank", bank]
    # G-24: code_extractor 只在显式给了时才拼 (不给 = 参数与以前一样); 只配 code_only (模型跑也写代码题, 混进 v2 = 两套)。
    code_extractor = body.get("code_extractor")
    if code_extractor is not None:
        if not isinstance(code_extractor, str) or code_extractor not in _CODE_EXTRACTORS:
            raise HTTPException(status_code=400, detail=f"code_extractor must be one of {list(_CODE_EXTRACTORS)}")
        if not body.get("code_only") or (bank is not None and bank != "primary"):
            raise HTTPException(status_code=400, detail="code_extractor only applies to code_only runs of the primary bank")
        args += ["--code-extractor", code_extractor]
    res = await run_in_threadpool(_run, "annotate_feature_pass.py", args)
    res["action"] = "annotate-features"
    res["project"] = project
    if code_extractor is not None:
        # 同 bank 的回显: 旧版 worker 会吞掉这个键、按 code:v1 跑 (v1 都跑过 → 0 篇, 计数永远不降)。调用方看不到就停。
        res["code_extractor"] = code_extractor
    # 永远回显 (D-128): 旧版 worker 没有这个字段 —— 它会把 bank 当没见过的键吞掉、按主题库跑 (≈3× 钱、落错题)。
    res["bank"] = bank if bank is not None else "primary"
    if note_ids is not None:
        # 调用方靠这个字段确认 worker 已经是认识 note_ids 的版本 —— 旧版本会把这个字段
        # 当没见过的键吞掉、按 project+limit 去跑别的笔记, 悄悄烧钱。
        res["note_ids_count"] = len(note_ids)
    if done_by is not None:
        # 同 note_ids_count: 旧版本 worker 会把 done_by 当没见过的键吞掉、按默认 llm:% 续跑 ——
        # 调用方先带 dry_run 探一次, 响应里没有这个字段就别切。
        res["done_by"] = list(done_by)
    return res


def _secondary_bank_refusal(body: dict, run_tag, model, note_ids, done_by) -> str | None:
    """副题库请求在起子进程之前要拒的组合 (与 annotate_feature_pass._secondary_refusal 同一套); None = 可以。"""
    if not run_tag or run_tag == "primary":
        return "run_tag is required and must not be primary (note_feature_answers' key has no bank_sha256)"
    if body.get("code_only"):
        return "code_only belongs to the primary bank"
    if not note_ids:
        return "note_ids is required"
    if not model:
        return "model is required (resume matches the exact llm:<model> extractor)"
    if done_by is not None:
        return "done_by is a primary-bank resume rule"
    return None


@app.post("/curate")
async def curate(
    request: Request,
    x_worker_key: str | None = Header(default=None),
) -> dict:
    _check_auth(x_worker_key)
    body = await _json_body(request)
    project = _validate_project(body.get("project"), required=False)
    args = ["--limit", _limit_arg(body)]
    if project:
        args += ["--project", project]
    if body.get("dry_run"):
        args.append("--dry-run")
    # recurate: "stale" = 只重策展 essence 比卡新的已有卡 (D-096, 审计 B-02); "all" / true = 全部重策展
    # (注意 all 不收敛: 每次都从 rank 最高的 limit 张开始, 只给手工 / 测试用)。其它值 400。
    rec = body.get("recurate")
    if rec in (True, "all"):
        args.append("--recurate")
    elif rec == "stale":
        args.append("--recurate-stale")
    elif rec not in (None, False, ""):
        raise HTTPException(status_code=400, detail='recurate must be "stale", "all" or omitted')
    # 线程池跑阻塞 subprocess,别堵事件循环(见 _run docstring)。
    res = await run_in_threadpool(_run, "curate_flywheel_lessons.py", args)
    res["action"] = "curate"
    res["project"] = body.get("project")
    res["recurate"] = "all" if rec in (True, "all") else (rec or None)
    return res
