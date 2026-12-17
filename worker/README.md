# worker · Railway 批量 LLM worker(essence 标注 + flywheel 策展)

> D-038 收尾 / docs/17 §7-D。把 essence/curate 从 GitHub Actions 搬到 Railway —— 因为
> GitHub 海外 runner 连不上中转站(网络层 `connect=0`),而 Railway 连得上(同 librarian/onboarder)。

## 它是什么

一个 FastAPI 服务,**subprocess 跑现有的、已验证的** `scripts/annotate_essence_pass.py` 和
`scripts/curate_flywheel_lessons.py` —— 不重写标注/策展逻辑,只换运行环境(Railway 连得上网关)。
GitHub 的 `daily-sync.yml` 仍是调度器,只是这两步改成 **curl 调本服务**(保留 GitHub 的"失败→邮件"告警)。

```
GitHub daily-sync(cron)
  ├─ 飞书→TV / comments / ssll(通道1)/ prepublish   ← 仍在 GitHub 直跑(不需要网关)
  └─ essence / curate                                  ← curl → Railway worker(连得上网关)跑 LLM
```

## 端点

| 方法 | 路径 | body | 说明 |
|---|---|---|---|
| GET | `/health` | — | Railway healthcheck → `{"ok":true,"service":"tv-worker"}` |
| POST | `/annotate-essence` | `{project, limit?=50, dry_run?, reannotate?}` | 跑 essence Mode A 标注(per project) |
| POST | `/curate` | `{project?, limit?=50, dry_run?}` | 把合格爆款策展成经验卡(喂馆员书架) |
| POST | `/annotate-features` | `{project, limit?=50, dry_run?, reannotate?, run_tag?, single?, code_only?, model?, note_ids?, done_by?}` | 内容特征层抽取 pass(docs/28 §5, D-070): 20 道模型题按组问 + 8 个代码特征 + 3 道占位题, 落 `note_feature_answers`。`run_tag`/`single`/`model` 给闸一用(`model` 不许是 `jev:…`/`llm:…` 这种 extractor 标签, D-085); `note_ids`(≤200 个, 必须属于 `project`)只跑这几篇, 响应多一个 `note_ids_count` —— 调用方靠它确认 worker 已认识这个字段(旧版本会吞掉它按 project+limit 跑别的笔记); `done_by`(D-085, 如 `["jev:1.13.0","llm:%"]`)是续跑判据「谁答过就算答过」, 不给就是 `llm:%`, 响应回显 `done_by`(用法同 `note_ids_count`), 要和 `count_unannotated_features.py --done-by` 给同一个值 |

返回 `200 + {ok, returncode, stdout_tail, stderr_tail, action, project}`。`returncode!=0` → `ok=false`,
由 daily-sync 判该步失败。

**鉴权(2026-08-26 起 fail-closed,跨库审计 SUP-001):**

| 配置 | 行为 |
|---|---|
| 设了 `WORKER_API_KEY` | 请求须带 header `X-Worker-Key`,不匹配 → 401 |
| 什么都没设 | **所有业务请求一律 401**(`/health` 仍 200,`auth.mode` 写明 `locked`) |
| 没设 key + `WORKER_ALLOW_ANONYMOUS=1` | 放行,且 `/health` 报 `auth.ok=false` |

⚠️ 以前这里写的是"没设则放行(dev)"。改掉的理由:这个 worker 拿 service-role
凭据**subprocess 跑仓库里的脚本**,而漏配一个 secret(改名、迁 service、新建
staging)**没有任何症状** —— 服务照常 200、日志照常干净。现在漏配会当场 401,
`/health` 的 `auth.mode` 说得清为什么。

## 部署(Railway · 新建第三个 service,与 librarian/onboarder 并存)

> **2026-10-09 D-100**: essence (`/annotate-essence`) 与策展 (`/curate`) 的调用方已经搬回 GitHub Actions 直跑脚本
> (daily-sync / backfill-essence / recurate-lessons 直连中转站, 新站 GitHub runner 连得上)。worker 现在**只剩特征层**
> (`/annotate-features`, features-sync / backfill-features 在用); 两个 essence / curate 端点保留可用但没有调用方。
> **GitHub 仍然需要 `ANTHROPIC_*`**(repo secret, gateway-probe 共用那两把), 见第 4 步下面那段。

1. New service → 连本 repo（root = repo 根，让 subprocess 找得到 `scripts/`）。构建、启动、健康检查、重启策略、路径过滤都在 **Railway 服务设置**里，值照 [`docs/railway-service-settings.json`](../docs/railway-service-settings.json) 填（改设置先改 Railway，再改抄本，用 `get-service-config` 读回核对；`worker/railway.json` 已按 S-27 删除，不许加回）。
2. 配 env:
   - `SUPABASE_URL` / `SUPABASE_SERVICE_ROLE_KEY`(service_role,绕 RLS 读写 truth_vault)
   - `ANTHROPIC_API_KEY` + `ANTHROPIC_BASE_URL` ← **能跑通的那条通道**(同 librarian/onboarder,别用挂掉的组)
   - `ESSENCE_MODEL`(可选,默认 `claude-sonnet-5-5`)
   - `FEATURE_MODEL`(可选, 特征层用的模型, 默认跟 `ESSENCE_MODEL`)
   - `FLYWHEEL_CURATOR_MODEL`(可选, `/curate` 策展用的模型, 默认 `claude-sonnet-5-5`; **不**跟 `ESSENCE_MODEL`, `/health` 的 `config.curator_model` 回显它)
   - `WORKER_API_KEY`(自定口令,建议设 = GitHub `WORKER_API_KEY` secret)
   - `WORKER_RUN_TIMEOUT_S`(可选,单次 subprocess 硬超时,默认 900)
   - `ANTHROPIC_BASE_URL_BACKUP` + `ANTHROPIC_API_KEY_BACKUP`(可选,**备用中转站**, D-148; 两个都配才启用, 缺一个 = 行为不变)、
     `RELAY_FORCE`(可选: `backup` 只走备用 / `primary` 只走主站 / 空 = 自动)。子进程 (特征层脚本) 继承这些变量;
     `/health` 的 `relay` 块回显模式与熔断状态 (`relay_mode` / `relay_backup_configured` / `relay_force` / `relay_breaker`),
     调用计数在各脚本的 `Done:` 行。运行手册: `docs/12-daily-sync-troubleshooting.md`「备用中转站 (D-148)」
3. GitHub repo secrets 加:`WORKER_URL`(Railway 域名)、`WORKER_API_KEY`(= Railway 那个)。
4. (D-100 前) daily-sync 的 essence/curate 步骤 gate 在 `WORKER_URL != ''`; **现在** daily-sync 不读 `WORKER_URL`, 只有 features-sync / backfill-features 读。

> ⚠️ **别删 GitHub 上的 `ANTHROPIC_API_KEY` / `ANTHROPIC_BASE_URL`**(D-100 之后的现状): 夜跑 daily-sync 的 essence、
> 策展、D-233 的馆员预热, 还有 recurate-lessons 的重策展, 都在 GitHub 上直连中转站, 缺这把 key 会直接报错。
> worker 现在只剩特征层 (`/annotate-features`) 有调用方; Railway 上配的那一份只给 worker 自己的子进程用。
> (D-100 之前这里写的是「配完 worker 后 GitHub 上的 key 就不再需要、可以删」, 那时 essence / 策展在 worker 上跑。)

## 已知坑 / 运维(2026-06-04 首次上线实测)

1. **中转站余额不足 → 403 `insufficient balance`**:essence/curate 是真花钱的 LLM 调用。
   余额用光时,脚本会收到 `PermissionDeniedError 403 insufficient balance`,该步报 `ok=false`,
   daily-sync 标红。**处置:给中转站账号/token 充值,或换一条有余额的通道**。跟代码无关。

2. **长任务必须在线程池跑(已修)**:`_run` 是阻塞的 `subprocess.run`。它**必须经
   `run_in_threadpool`**(app.py 已这么做),否则一次几分钟的 essence 会**堵死 asyncio
   事件循环 → `/health` 失联 → Railway 健康检查超时把容器重启 → 杀掉本次 run**
   (首版 bug:50 条/轮在 ~301s 被重启,只标了 23 条)。

3. **WORKER_LIMIT 与节奏**:worker 同步跑、跑完才回。默认 `WORKER_LIMIT=15`(实测 ~13s/条,
   约 200s/轮),跑不完下轮 cron 续(脚本按 `essence_annotated_at IS NULL` 续、幂等)。
   backfill 想快:在 GitHub repo **Variables** 把 `WORKER_LIMIT` 调大(单次受 daily-sync 的
   `curl --max-time 900s` 约束,≈ 60 条上限);或手动多跑几轮 `Run workflow`。

## 本地自测

⚠️ **先过鉴权那一关**,否则下面每条都是 401(fail-closed,见上)。二选一:

```bash
# (a) 带 key —— 和生产一个口径, 推荐
export WORKER_API_KEY=local-dev-key
AUTH=(-H "X-Worker-Key: $WORKER_API_KEY")

# (b) 显式开匿名 —— 只在本地用, 别设进 Railway
# export WORKER_ALLOW_ANONYMOUS=1
# AUTH=()
```

`curl -s localhost:8000/health | jq .auth` 能看到当前是哪一态(`mode` 会写明)。

```bash
# dry-run 不调 LLM、不写库(脚本 --dry-run)
curl -s -X POST localhost:8000/annotate-essence "${AUTH[@]}" -H 'content-type: application/json' \
  -d '{"project":"WTG_phase1","limit":5,"dry_run":true}' | jq
curl -s -X POST localhost:8000/curate "${AUTH[@]}" -H 'content-type: application/json' \
  -d '{"project":"WTG_phase1","limit":5,"dry_run":true}' | jq
```

## 互斥锁是进程内的；连崩三次服务会停着（审计 C-19，记在案）

- `_script_lock` 是**本进程**的 `threading.Lock`：同一个脚本同一时刻只跑一个，抢不到锁 → 409。它挡不住"两个 worker 实例"——Railway 这个服务只配一个实例，别手滑开副本。
- Railway 服务设置里的 `restartPolicyType: ON_FAILURE` + `restartPolicyMaxRetries: 3`（抄本见 [`docs/railway-service-settings.json`](../docs/railway-service-settings.json)）：进程连崩 3 次（OOM / 中转站把它拖死 / 启动即炸）之后 Railway **不再拉起**，服务就停在那里。那时 daily-sync / features-sync 的 curl 是连接级失败（curl_rc 6/7），退避三次仍失败 → 判 **systemic 红**。这是对的：它确实不是瞬时。
- 修法：Railway → 这个服务 → Deployments → Redeploy（或推一次改到被监视路径的 commit：Railway 服务设置里有 `watchPatterns`，只改文档的提交不触发部署，别靠纯文档提交拉起服务）。先看最后一次崩溃日志，别只是拉起来等它再崩三次。`/health` 回不来 ≠ 脚本在跑：`running[]` 空 + 连不上 = 服务停了。

## 按点派夜跑（S-26，D-198）

`TV_NIGHTLY_DISPATCH_TOKEN`（可选）。配了，worker 起一个后台线程（`worker/nightly_timer.py`），每 5 分钟看一眼，到点（daily-sync 02:17、features-sync 12:47 UTC，到点之后 8 小时内）经 GitHub 的接口派一趟 `workflow_dispatch`，只带 `nightly=true`；这一格（cron 时刻起的 24 小时，按创建时刻认，和闸 `scripts/nightly_gate.py` 同一个格子）已经有一趟在跑或入了库就不派，有一趟排着队就等（不把它挤掉），一格最多 3 趟。没配：不起线程，什么都不变。令牌是 fine-grained 的，只对 truth-vault、只给 Actions 读写；启动时读一次就从进程环境里删掉，`_run` 起的脚本不继承它；进程启动时的原始环境块删不掉，同一个用户的进程读 `/proc/<pid>/environ` 还读得到（RISKS R-032）。`/health` 的 `nightly_timer`：`off` 是没配，`on` 是刚起，别的是「<workflow> <状态词>」（`dispatched` / `waiting` / `running` / `done` / `gave_up` / `error` / `token_rejected`），不出令牌。加这个变量会重新部署 worker，正在跑的 features-sync 会被切断，挑一趟刚跑完的时候加。判法和守卫见 D-198、`scripts/check_nightly_timer.py`。
