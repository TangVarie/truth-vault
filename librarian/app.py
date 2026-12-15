"""librarian/app.py — FastAPI 端点, aw/ssll 写稿时调它借阅经验卡 (D-038 / docs/14)。

  POST /librarian   body = brief(JSON)  → {"selected": [ {source_note_id, why_relevant,
                                            borrow_what, hook_type, structure, ...}, ... ]}
                    选中的卡都带 paid_boost (D-151 第 13 条): true = 出处帖投过流 (paid_promoted 标记或投流事件), 这时
                    why_it_worked 最前面有一句: 起量时间在投流窗口里的是「注意: 这篇是投流起量的, 数据不全是内容带来的,
                    借不借由你判断」(core.PAID_BOOST_LINE), 其余是「注意: 这篇投过流, …」(core.PAID_BOOSTED_LINE);
                    false = 没有标记、也不在投流事件里 (两路 1 小时内都读成了); null = 不知道 (没读成 / 手上那份太旧)。
                    带 explore 的请求 (写作台) 另有 external_shelf (D-189): registered / unregistered / off —— 品牌在不在外部
                    参考书架上 (external.shelf_state); 写作台照它跟模型说清没有外部卡是因为没登记品类, 不是库里没有。
  GET  /health      → {"ok": true}      (Railway healthcheck)

鉴权: 若设了环境变量 LIBRARIAN_API_KEY, 请求须带 header `X-Librarian-Key: <key>`;
      没设则放行(本地/dev)。service_role 只在服务端, 绝不下发给调用方 —— 调用方只发
      brief、收 selected。

降级: 任何内部错误都返回 {"selected": []}(消费方据此回退到自有正例), 不抛 500 阻塞写稿。
      2026-09-17(TV-06) 起同时返回 `status`: ok / no_match / degraded / error ——
      降级照旧不抛 500, 但调用方能分出"没有相关卡"和"服务出问题了"。
      鉴权失败 → 401; body 不是 JSON object → 400。

部署 (Railway): root = repo 根 (让 `librarian` 包可导入),
  build:  pip install -r librarian/requirements.txt
  start:  uvicorn librarian.app:app --host 0.0.0.0 --port $PORT
  env:    SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY / ANTHROPIC_API_KEY /
          ANTHROPIC_BASE_URL(中转站/第三方网关, 可选; 不设走官方) /
          FLYWHEEL_LIBRARIAN_MODEL(可选, 默认 claude-sonnet-5-5) /
          LIBRARIAN_API_KEY(鉴权, 生产建议设) /
          ANTHROPIC_BASE_URL_BACKUP + ANTHROPIC_API_KEY_BACKUP(备用中转站, 可选, 两个都配才启用, D-148) /
          RELAY_FORCE(可选, backup / primary / 空=自动) /
          RELAY_PRIMARY_TIMEOUT_S(可选, 配了备用站时主站等几秒就切; 不设 = 22, 见 clients.py 的 AU-F09 时限) /
          LIBRARIAN_THINKING(可选, 不设 = 请求里没有 thinking 字段; adaptive / between_tools / disabled 之一才发, 被 400 一次就本进程不再发,
          见 core 的「降级分类」。默认模型不收 disabled (回 400、那一次降级), 关思考用 between_tools) /
          LIBRARIAN_RETURN_GATE(可选, 不需要设: 回流闸筛书架的开关在代码里 core.RETURN_GATE_DEFAULT, 2026-11-16 起默认开, D-151 / D-156; 应急关设 0;
          设了非空值才盖过代码默认) /
          LIBRARIAN_CATEGORY_TIERS(可选, 不需要设: 品类分层默认开, D-191; 回滚设 0 —— 只关分层, 别的客户的卡只借结构照常)
  构建、启动、健康检查这些设置在 Railway 服务设置里 (仓库根不再有 railway.json, S-27);
  Railway 不读的抄本见 docs/railway-service-settings.json。
"""

from __future__ import annotations

import json
import logging
import os

from fastapi import FastAPI, Header, HTTPException, Request

from starlette.concurrency import run_in_threadpool

from . import external as X
from .tiers import tiers_health
from .core import (MERGE_STATS, STATUS_DEGRADED, degraded_health, gate_health, librarian_select_full, merge_health,
                   paid_health, vanished_health, warm_active_projects)

STATUS_ERROR = "error"   # 应用层崩溃(core 之外), 与 core 的 degraded 区分开

# 仓库根的共享鉴权闸(跨库审计 SUP-001)。三个服务的 Railway root 都是 repo
# 根(各自 Railway 服务设置里的启动命令都是 `uvicorn <svc>.app:app`), 所以顶层
# 模块对三边都可导入; 它只用标准库, 不给任何一个服务加依赖。
import service_auth
# 仓库根的备用中转站 (D-148) 共享核心, 同 service_auth 只用标准库。
import relay_failover

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("librarian")

app = FastAPI(title="Flywheel Librarian", version="1")


def _check_auth(provided: str | None) -> None:
    """没配 key 就**一律 401**, 不再静默放行(跨库审计 SUP-001)。

    判据统一在仓库根的 ``service_auth`` 里 —— 三个服务原来各存一份
    一模一样的实现, 而它们守的是同一条安全不变量: 漂了就意味着某个
    服务悄悄还开着, 且没有任何症状。
    """
    try:
        service_auth.resolve("LIBRARIAN", provided, header="X-Librarian-Key")
    except service_auth.AuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


def _relay_health(include_counts: bool) -> dict:
    """备用中转站 (D-148) 的模式 / 熔断 / 计数: 只有布尔、枚举字符串和整数, 绝不回显地址或 key。出错也不让 /health 500。"""
    try:
        return relay_failover.health(include_counts=include_counts)
    except Exception as exc:  # noqa: BLE001
        return {"relay_error": type(exc).__name__}


@app.get("/health")
def health() -> dict:
    """健康检查 + 鉴权状态自曝(跨库审计 SUP-001 / ROB-004)。

    原来只回 ``{"ok": True}`` —— 也就是说"key 漏配了"这件事在外面完全看不见。
    worker 早就在回显了, 这两个补齐, 三个服务口径一致。

    ⚠️ 自曝**不是防线**: 防线是 _check_auth 的 fail-closed(没配 key 且没显式开
       匿名就一律 401)。自曝的价值是让运维知道"为什么全在 401"。
    ⚠️ ``ok`` 保持恒 True —— Railway 的 healthcheckPath 指着它, 配置不全不该让
       容器起不来(重启治不好配置, 只会变成重启风暴)。要看的是 ``auth.ok``。
    """
    from . import clients as _clients   # 延迟 import: /health 不该因 SDK 缺失起不来
    with _clients._PROMPT_CACHE_LOCK:
        pc_fallbacks = dict(_clients.PROMPT_CACHE_FALLBACKS)
        pc_usage = dict(_clients.PROMPT_CACHE_USAGE)
    return {
        "ok": True,
        "service": "flywheel-librarian",
        "auth": service_auth.auth_health("LIBRARIAN", header="X-Librarian-Key"),
        # 审计 C-02: prompt caching 降级以前只在 stdout 里一行 warning。count > 0 且持续涨 =
        # 这个中转站不支持 cache_control, 每次借阅都在多付 input token; select_ms 里也掺着这次重试。
        # last_error 只是异常类型名 (这个端点没鉴权, 异常文本可能带 URL / 凭据; codex review on #169)。
        "config": {"prompt_cache_enabled": _clients.prompt_cache_enabled(),   # D-113: 默认 false
                   "prompt_cache_fallbacks": pc_fallbacks,
                   # 2026-10-12: 实际缓存读写 (cache_write / cache_read 都是 0 = 缓存标记没到上游)
                   "prompt_cache_usage": pc_usage},
        # D-148 备用中转站: 模式 / 是否配了 / RELAY_FORCE / 熔断 + 本进程计数。只有布尔、枚举和整数, 从不回显地址或 key。
        "relay": _relay_health(True),
        # AU-F09: 在飞合并的本进程计数 (merged = 后到的同一个请求并到了在飞的那次, 没再选一遍; wait_timeouts = 等满了
        # 自己选的) + 现在生效的三个时限 (主站那个认 RELAY_PRIMARY_TIMEOUT_S, 设了就不是代码里的 22; 超过 40 按 40)。只有数。
        # D-151 回流闸 (return_gate): 开没开 (2026-11-16 起默认开)、上次读 tv_note_links 成没成、最近一次筛书架会拿掉几张卡、
        # 保底留了几个品牌。只有布尔、整数和 None, 不带 note_id、品牌名。
        # D-151 第 13 条 投流标注 (paid_boost): 出处帖投过流的那两路上次读成没成 (read_ok)、累计读失败 / 回包前没等到
        # 几次 (read_errors, 涨 = 卡在不带那一句地借出去, 或者用的是旧的那批帖)、各读到几篇 (flagged / events; window =
        # 事件里起量在投流窗口内的)、累计回了几张内部卡 (lent)、其中标了几张 (labelled)。同样只有数、布尔和 None。
        # D-154 出处帖已经删了的卡 (vanished): 开没开 (默认开)、上次读 v_notes_vanished 成没成 (read_ok)、视图里缺席满
        # 36 小时 / 还在宽限里各几篇 (long_gone / in_grace)、最近一次筛书架拿掉几张卡 (dropped)、保底留了几个品牌
        # (brands_kept)、累计读失败 / 没等到几次 (read_errors)。同样只有数、布尔和 None, 不带 note_id、品牌名。
        # D-191 品类分层 + 只借结构 (tiers): 开没开、规则版本、TV 项目 / 映射那两张表读成没成、读到几个、词表几个词和摘要 (整数)、
        # alias 表和数据对不上几行 (alias_mismatch, 上线第二天看它是 0)、各来源认出几次、回包按关系各几张、拿掉原文几张、
        # 丢掉的批注几句。只有布尔、整数和 None, 不带品牌、品类词、项目 id。
        # 12-01 降级分类 (degraded): 本进程模型选卡降级了几次 (total) 和按分类各几次 (parse_empty / parse_prose / max_tokens /
        # refusal / other, 见 core 的「降级分类」), thinking_dropped = LIBRARIAN_THINKING 被 400 闩掉过几次 (0 或 1)。只有整数。
        "select": {**merge_health(),
                   "primary_timeout_s": _clients.primary_limit_s(),
                   "call_timeout_s": _clients.CALL_TIMEOUT_S, "request_budget_s": _clients.REQUEST_BUDGET_S,
                   "return_gate": gate_health(), "paid_boost": paid_health(), "vanished": vanished_health(),
                   "tiers": tiers_health(), "degraded": degraded_health()},
    }


@app.post("/librarian")
async def librarian(
    request: Request,
    x_librarian_key: str | None = Header(default=None),
) -> dict:
    _check_auth(x_librarian_key)

    try:
        brief = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="body must be a JSON brief")
    if not isinstance(brief, dict):
        raise HTTPException(status_code=400, detail="brief must be a JSON object")

    # TV-06: ① 同步的选卡流程(同步 DB + 同步模型请求)不能直接在 async 路由里跑 ——
    #   它会占住事件循环, 一次慢调用把同进程的其它请求一起拖住。挪进线程池。
    #   ② status 字段让调用方分得出"没有相关卡"和"服务出问题了" —— 之前两者都是
    #   HTTP 200 + 空 selected, 完全一样。selected 的形状不变, 老消费方不受影响。
    # P4 (D-116): patterns = 这次下发的已验证规律 (探索臂 / 没有闸二结论 → [])。老消费方不认这个键也不受影响。
    patterns: list = []
    try:
        res = await run_in_threadpool(librarian_select_full, brief)
        selected, status, patterns = res["selected"], res["status"], res.get("patterns") or []
        if not isinstance(selected, list):
            selected, status, patterns = [], STATUS_DEGRADED, []
    except Exception:
        logger.exception("librarian_select crashed; returning [] for graceful fallback")
        selected, status = [], STATUS_ERROR

    out = {"selected": selected, "status": status, "patterns": patterns}
    # D-189: 这个品牌在不在外部参考书架上 (registered / unregistered / off)。和选卡无关, 选卡崩了也照算 (只读配置, 绝不抛);
    # 不带 explore 的老消费方是 None, 不加这个键。写作台照它给模型补一句, 免得把「没登记品类」说成「库里没有外部卡」。
    shelf = X.shelf_state(brief)
    if shelf is not None:
        out["external_shelf"] = shelf
    return out


@app.post("/librarian/warm")
async def librarian_warm(
    request: Request,
    x_librarian_key: str | None = Header(default=None),
) -> dict:
    """D-232 W1: 活跃项目空 delta 基线缓存预热(内部鉴权端点, 只读库 + 只写 flywheel_librarian_cache)。

    body 可选 JSON: {"days": 30, "model": "..."}。返回只有计数 / 固定状态词, 不带项目名、品牌或原文。
    单个项目失败只记 failed; 读活跃项目列表失败回 ok=false(仍 200, 不抛 500)。"""
    _check_auth(x_librarian_key)
    body = {}
    try:
        raw = await request.body()
        if raw and raw.strip():
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise HTTPException(status_code=400, detail="body must be a JSON object")
            body = parsed
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="body must be a JSON object")
    days = body.get("days", 30)
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 365:
        raise HTTPException(status_code=400, detail="days must be an integer between 1 and 365")
    model = body.get("model")
    if model is not None and (not isinstance(model, str) or not model.strip()):
        raise HTTPException(status_code=400, detail="model must be a non-empty string")
    try:
        # run_in_threadpool: core 里是同步 DB / 模型调用, 不占事件循环
        result = await run_in_threadpool(lambda: warm_active_projects(None, days=days, model=model))
    except Exception:
        logger.exception("librarian warm crashed")
        return {"ok": False, "service": "flywheel-librarian", "error": "warm_failed"}
    return {"ok": not result.get("error"), "service": "flywheel-librarian", **result}
