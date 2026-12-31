> **1.0 起这份不再是入口，留作历史（2026-12-17，D-235）。** 现在的入口是 [系统总览](system-overview.md)；§3 的规矩和 §4 的合并步骤收进了 [working-rules](working-rules.md)，冲突时以那两份为准（12-31 改）。TV 日常看 [HANDOFF.md](../HANDOFF.md)，待办照旧只看 [OPEN-ITEMS.md](../OPEN-ITEMS.md)。下面的标题和正文是到 12-16 为止的原样，没改。

# 四库交接 · 2026-12-09（现在的入口，先读这份）

> 快照时间：**2026-12-09 约 05:00 UTC**；约 06:00 UTC 更新了 §2（第三个会话）、§6.1、§7、§8、§9；约 09:25 UTC 补记（D-208 / W-76 4 项口径拍板、TV#371 已合、linkcheck#123/#125 已合、#124 进行中、aw#201 自查核对）；约 16:00 UTC 补记（**W-76 / D-208 PR 1 `TangVarie/autowriter#202` `5a4cfe3` 已合入上线，生产迁移 027、存量调校笔记备份与清理迁移、`DESKCORE_KEYS` 多写手拆分与 `DESKCORE_WRITER_NOTICE` 全员通知全部生效核验，备份表已按 S-02 登记**）；**2026-12-10 约 04:25 UTC 补记**（**`linkcheck#124` 品牌对外视图保护已合上线；12-10 `Daily TV sync (nightly)` `48455525849` 全绿验毕 I-48/D-207；`TV#374` 完成 S-27 PR-c `tv-worker`/`onboarder` 脱离 `railway.json`；`linkcheck#126` + `TV#375` 完成 G-26 投流列精简；`linkcheck#127` 将「疑似受限」从巡查状态移入流量状态；另附并行会话 `0fac442b…` 在 GitHub 侧可见的 `dsh-bywood` `2.0.3` 落地记录**）；**2026-12-10 约 06:40 UTC 补记**（主会话接手核对 12-09～12-10 另一个代理做的 8 个 PR，见 §6.1 第一条；`linkcheck#128`；**S-27 五个服务全部完成**：`JevforCoentent#57`、`autowriter#203`）；**约 07:10 UTC 补记**（`autowriter#204` 清旧名字合了，S-28 四个库都清完；owner 定公司英文名留着、四趟旧日志删掉，已删，I-48 关；写作台规定页那 5 条自查疑点开始修）；**约 08:40 UTC 补记**（`autowriter#205` 规定页 5 条自查疑点修完上线，`23d455a`）。owner 12-09：「各个库里面写一下项目进度和交接，要让后面的人能完整跟上，正在进行中的也写一下，这样就不会冲突了」。
> 这份取代 [11-22 那份](handoff-2026-11-22-four-repos.md) 当入口。11-22 那份的 §1（怎么接上四个库）、§2（每个库先读什么）、§3（owner 定的规矩）、§5（本地命令）大部分还对，下面 §3、§4、§5 只写**变了的和新加的**；两份冲突时以这份为准。

## 0. 按这个顺序读

1. **这份**：四个库各干什么、两个会话怎么分工、现在每件事做到哪、等 owner 的、排了日子的、已知的坑。
2. **各库根目录的 `HANDOFF.md`**：那个库现在线上跑着什么、怎么测、怎么部署、手上做到一半的事。四个库都有（linkcheck 12-09 第一次有）。
3. **TV 的 `OPEN-ITEMS.md`**：唯一的待办清单（四个库共用）。条目号 I- / W- / J- / G- / L- / F- / S- / AU- 都在里面。12-09 起顶上只留一段「现在在哪」，以前一层层叠上去的横幅挪到了 [docs/history/open-items-banners-2026-10-to-12-09.md](history/open-items-banners-2026-10-to-12-09.md)，原文没删。
4. **TV 的 `DECISIONS.md`**：唯一的决定日志，只追加。最新是 **D-233**（12-16 工作台第三轮：`linkcheck` U1 监控计数/批量/付费边界 + U2 运营日程与幂等刷新 + U3 上传续传 + U4/U7 筛选与策略矩阵 + U5/U6 全站平面视觉与字体；`autowriter` U8 规定页治理摘要与个人卡主题变量；`truth-vault` A3 夜跑预热与首图自检 workflow；0 迁移 / 0 新依赖 / 协议 `00ff79b30fcc` 不变；此前 D-232 为首屏提速 / 规则降噪 / 飞轮闭环，D-231 为工作台首屏效率与跨项目视图，D-230 为策略/运营工作台对齐监控，D-229 为第四批面板、首图标题修复与 export-audit，D-228 为公首页/看板互动与写作台反馈分流；12-09 时最新是 D-208）；下一个新号从 **D-234** 起。
5. 旧的交接（10-15、10-22、11-22、各库旧的 HANDOFF.md）都在 `docs/` 或 `docs/history/` 里，只当历史看。

## 1. 四个库、一条主链

四个都是 `TangVarie` 名下的**公开**仓库（不写什么见 §3）。

| 库 | 管什么 | 默认分支 | 跑在哪 |
|---|---|---|---|
| truth-vault（TV） | 数据库房：飞书投放表每晚同步进 Supabase；评论、essence、内容特征、首图；闸一 / 二 / 三；经验卡书架（librarian）；工作台和策略版本表；四库共用的待办、决定、合并闸门 | `main` | GitHub Actions 夜跑（daily-sync、features-sync、首图）+ Railway（librarian、tv-worker、onboarder 三服务已全部脱离 `railway.json`，由 Railway 设置部署） |
| autowriter（aw） | 写手用的写作台 deskcore（FastAPI + MCP）：发牌、借卡、存稿查重、拼交付稿、查规则、导出飞书；12-08 起有项目背景卡（暗着）、读 TV 当前策略版本；规定页（#201 已合）；多写手团队层 / 个人层隔离与全员更新通知（W-76 / D-208 PR 1 `#202` 已合上线，PR 2 规则 / 笔记编辑整理接续） | `claude/xhs-content-workstation-BSEuH` | Railway（`/health` 看 `build.commit`） |
| JevforCoentent（Jev） | 判定服务：规则编译和查稿（`/compile_rules`、`/judge_draft`）、评论题、外部语料（TikHub 搜索）；12-08 起跑 jev-1.14.0 | `main` | Railway（`/health` 要带 `-601c` 的那个） |
| linkcheck | 已发帖巡查（链接还在不在、限流、评论、置顶、负面词），写回飞书；监控面板 + **策略面板**（爆了没置顶、72 小时新帖、评论区要动的、掉了的帖）；**搜索可见**（试跑 + 每日检查，月上限 owner 定）；流量看板、数据湖、人设帖子列表；品牌对外视图保护（#124）；两击定罪第 1 击「疑似受限」与第 2 击「待确认」统一落入 `流量状态`（#123、#127） | `main` | Railway：面板服务 + cron 服务（巡查、每日搜索检查） |

**主链**：飞书投放表 → TV 夜跑入库 → 经验卡书架 → 借给写作台 → 写手写稿、查规则（Jev）→ 导出回飞书 → 发帖后 linkcheck 巡查、搜索可见、策略面板 → 数回到 TV。

四个库共用、要一起改的东西，见 11-22 那份 §0（同一个 Supabase 项目、三份逐字相同的 `relay_failover.py`、正则闸对拍、Jev vendor 的题库、TikHub 账户 Jev 和 linkcheck 共用、合并闸门在 TV）。

## 2. 两个会话怎么分工（避免冲突）

12-09 有**两个** Claude 会话同时在做这个项目，都向 owner 汇报；另有 owner 自己开的第三个会话（见本节末）：

- **本会话**（提交 trailer 里的 Claude-Session 链接是 `session_01XUu7oe…`）：aw 规定页（#201）；linkcheck 的全部（面板、策略面板、搜索可见、试跑）；TV 12-09 闸三红那件（重发帖当新帖 + essence 自动重标，D-207）；这一轮四个库的交接整理。
- **另一个会话**：TV 的台账 PR（OPEN-ITEMS / DECISIONS 日常追加）；aw#197（tv-sync 复查 TV 改指向之前生成的写作台链接，默认 dry）；D-193 背景卡试做；sanshengliubu；它那份排了日子的检查（§7）。

**规矩**：
1. 改对方在做的文件之前，先用 `send_message` 说一声；TV 的 `HANDOFF.md` / `OPEN-ITEMS.md` 结构只由本会话这一轮整理时动，平时两边都只追加条目。
2. 同一个库，一个会话同时只开一个 PR。两个会话的 PR 碰到同一个文件时，后合的那个先把默认分支合进来再跑一遍测试。
3. D 号：D-206 / D-207（闸三红与留痕）、**D-208**（12-09 补记：写作台多写手团队层与个人层隔离，W-76）已占；后续任意会话开新号从 **D-209** 起（**12-13 补**：现在已用到 D-219，新号从 **D-220** 起；**12-16 补**：现已记入 D-233，新号从 **D-234** 起），开号前先核 `origin/main` 与未合 PR。
4. 接手的人如果只有一个会话：把 §6 里两边的事都当成自己的，按 §6 写的「下一步」接着做。

**第三个会话**（owner 自己开的，提交 trailer 里的会话链接带 `…ofuKAUYH…`）：做 linkcheck 搜索可见的删帖 / 隐藏帖测试。12-09 04:26 UTC 合了 TangVarie/linkcheck#121（每轮查详情、隐藏帖记「风控中」，`VISIBILITY_CHECK` 默认关）；07:07 UTC 合了 TangVarie/linkcheck#123（`96d2cc0`，查不到的帖先疑似受限、1 小时后判已失效，机器不碰风控中）。它只做测试、不建不合别的；改 linkcheck 搜索可见那几处之前先看它有没有开着的 PR。

## 3. 规矩：11-22 §3 之后变了的和新加的

- **公开库不写的东西**（11-22 §3 那张单子照旧）再加：客户品牌名、团队成员的名字和昵称（12-08 起 TV#363、linkcheck#106、Jev#55 清过一遍，aw 还在清；提到人只写角色：监控投流 / 策略 / 执行 / 评论）、钱的绝对数和余额、飞书的 app_token / table_id / 链接、record_id / note_id、完整 UUID。处方药项目在库里只写 `LKN_phase1` / LKN，不跑 onboarder。项目只写代号（ANSHEN_phase1、BJS_phase2 这种），词只写 K01 这种编号。
- **写生产库**：会话里的 Supabase 工具默认只 SELECT。owner 点过头的写，走「本地重放两遍 → 复核 + Codex → 生产只跑一次 → 只读核」，每一步记台账。12-08 owner 说过「SQL 你去跑」的只限那几份（规则留痕表、策略版本表、迁移 025 / 026），**不是**以后都可以；12-09 的还原 SQL 要 owner 再点头（§7）。
- **要 owner 点头的**（D-119 / D-199 第 9 条）：花钱、对外、不可逆、改写手用的模型。
- **不加必填的环境变量**（D-153）。
- **合并时间**：TV 在 **12:47–16:47 UTC 不合**，features-sync 在排队或在跑也不合（怎么查见 §4 第 7 步之后那条）；linkcheck、aw、Jev 避开 00 / 08 / 16 UTC 整点前后（cron 在跑）。
- **开发分支**：每个库都推到 `claude/loving-mccarthy-v6g9uk`（本会话）。上一个 PR squash 合进去之后，远端这条分支还留着合并前的历史：先 `git fetch origin <分支> && git merge -s ours FETCH_HEAD` 再推，不要 force-push；远端分支被删了就直接推。
- **审查只交给 Codex**（owner 12-10，D-210）：「后面不要自己审了，交给codex审就好」「Codex 审完没问题就合并吧」。改动写完跑本地测试和脱敏扫描就开 PR 请 Codex；不再另跑多路自审、反核；写的过程中已经确认的毛病照修。
- **Codex 一次只报一两条**：同一类问题自己先在整个 PR 里扫一遍，一起修，省来回。
- **工作记录要进库**：会话的草稿目录（scratchpad）会被清，容器也会被回收；台账、交接、做到一半的规格，都要写进库里（脱敏后）。本会话 12-02 到 12-09 的草稿台账已经按这份整理进来了。

## 4. 合并流程（12-09 实际用的命令）

本环境里 `gh` 只有 REST（`gh api repos/...`）能用，GraphQL 和 `gh pr` 都被拦。

1. 推到开发分支，开 **draft** PR，评论 `@codex review`（结尾带 Claude Code 的署名尾巴），订阅 PR 动态（`subscribe_pr_activity`）。
2. 有意见就修、推，在那条 thread 上回：`gh api repos/<O>/<R>/pulls/<N>/comments/<评论id>/replies -F body=@回复.md`；修完 resolve：`gh api -X POST repos/<O>/<R>/pulls/<N>/ccr/comments/<评论id>/resolve`；再 `@codex review`。
3. Codex 干净、CI 绿：`gh api -X POST repos/<O>/<R>/pulls/<N>/ccr/ready_for_review`。转 ready 会让 Codex 再审一次，**等它审完**。
4. 在 TV 的克隆里：`python3 scripts/codex_gate.py TangVarie/<repo> <N>`，要 `PASS`（`WAIT` 不算过）。
5. 再核：没有未解决的 thread（`gh api repos/<O>/<R>/pulls/<N>/ccr/review_threads`）、没有 Actions 在排队或在跑、默认分支没在这期间变。
6. squash：`gh api -X PUT repos/<O>/<R>/pulls/<N>/merge -f merge_method=squash -f sha=<head> -f commit_title='… (#N)' -F commit_message=@说明.txt`（一定要给 commit_message）。
7. 核部署：Railway 的 deployment 是 SUCCESS；aw 看 `/health` 的 `build.commit`；linkcheck 看面板 `/healthz` 和合并后第一趟 cron 的 `run_end`（`exit_code 0`）。然后记台账、取消订阅。

**TV 合并前查 features-sync（改过了，11-22 §3 那两条只看 `event=schedule`，已经不对）**：12-07 起夜跑由 tv-worker 准时派（S-26），是 `workflow_dispatch`、标题带「 (nightly)」；GitHub 自己的定时还在，但晚 20–26 小时才来，来了会被闸判「不跑」。所以查：`gh api "repos/TangVarie/truth-vault/actions/workflows/features-sync.yml/runs?per_page=5" --jq '.workflow_runs[]|[.event,.display_title,.status,.created_at]|@tsv'`，今天（UTC）带「 (nightly)」的那一趟已经 `completed`，并且任何一趟都没有 `queued` / `in_progress`，就可以合；不用等晚到的定时那趟。

## 5. 本地测试（12-09 ～ 12-10 实跑的数）

- **aw**：`pip install -r requirements.lock -r requirements-dev.txt -r deskcore/requirements.txt httpx` 装进一个 venv（系统 python 没有 supabase，跑不起来）；`python -m pytest -q` → **6528 passed、7 xfailed**（12-10 #203 的 head；#201 时是 6482）。CI 里的 smoke 是 `.github/workflows/ci.yml` 里十几段 `python - <<'PY'`，有几段是**读源码字符串**的（例如「soft 规则过了相关性过滤」）：把函数挪到别处会红，要跟着改那段检查。
- **linkcheck**：只用标准库；`python3 -m unittest discover -s tests -t .` → **3593 OK**（12-10 `#128`；`#127` 后为 3591，`#126` 后为 3586，`#124` 后为 3579）。
- **TV**：`python scripts/ci_local.py <TV 的 git 克隆>`（见 11-22 §5）；系统 `/usr/bin/python3 scripts/check_system_map.py` 8/8 PASS。
- **Jev**：`pip install -r requirements.txt pytest && sha256sum -c banks/vendor/SHA256SUMS && python -m pytest -q` → **1192 passed、1 skipped**（12-10 #57）。

## 6.0 2026-12-15 四仓收口完成快照（D-221 §6 / D-223，接手先看这里）

- **D-233 三仓已合并（12-16）**：`truth-vault#433` → `2e1cc2d`（CI / First image sync 成功，`/health` ok），`autowriter#225` → `03b6ec9`（CI 成功，`/health` `build.commit=03b6ec939b01`、协议 `00ff79b30fcc`），`linkcheck#189` → `8206ec1`（Codex 三轮 10 条 P2 全部修复并 resolved，最终 clean，Linux CI success；Railway 部署/下一次 cron 待核验）；0 迁移 / 0 新依赖；A1/A2 生产巡检待有权限运维补跑，A3 待下一趟合格夜跑。详见 D-233 第 6 条。
- **D-233 工作台第三轮与 D-232 巡检执行（12-16 追加）**：`linkcheck`（U1 监控统一行视图与口径、批量边界、日报仅显式付费、401 熔断；U2 运营双周/月历日程、结构化采集、applyRegions 整包校验与单次幂等刷新；U3 上传清除/互斥/就地校验/两段回执与断网只读核实；U4 `/data` `/people` 分档 pick-tools、未提交「尚未应用」与双提交；U7 策略空专题隐藏、详情行邻接、按钮/ARIA 与 hash/历史恢复；U5/U6 全站平面视觉、字体子集与设计守卫）；`autowriter`（U8 规定页治理摘要全量计数、暂无法核验不补零、个人卡主题变量）；`truth-vault`（A3 `daily-sync.yml` 策展后单次 `warm-active` 步骤与 `ci.yml` 首图重算自检；包内 `check_workflows.py` 与 `check_system_map.py` 过）；0 迁移 / 0 新依赖 / 协议 `00ff79b30fcc` 不变；`JevforCoentent` 无改动；新号从 **D-234** 起。详见 D-233。
- **D-232 写作台首屏提速、规则降噪与飞轮闭环（12-15 追加）**：`autowriter` W1 异步借卡 + 四路并行简报、W2 `rule-audit` 与 `check_rules` 三级降噪、W3/W4 `desk-readiness` 与运营提醒、W5 存稿内联规则检查、W6 `flywheel-outcomes`；`truth-vault` 馆员空 delta 基线预热（`warm_active_projects` / `/librarian/warm` / `warm-active` CLI）与首图 `--apply` 口径更正（修复 101/103，有效带字样本 72/150）；0 迁移 / 0 新依赖 / 协议不变；新号从 **D-233** 起。详见 D-232。
- **D-231 工作台首屏效率与跨项目视图（12-15 追加）**：`linkcheck` M1 监控跨项目同表与首屏压缩、M2 401 熔断与日报按需合并、S1 策略项目总表与邻接详情、O1 运营双周日程与三列状态表；`truth-vault` 仅台账；0 迁移 / 0 新依赖；新号从 **D-232** 起。详见 D-231。
- **D-230 策略/运营工作台对齐监控（12-15 追加）**：`linkcheck` W1 App Shell、W2/W3 四格 KPI 与结构化决断台、W4 正则修复、W5 静默项目收拢、W6 计算口径折叠；`truth-vault` 仅台账；0 迁移 / 0 新依赖；新号从 **D-231** 起。详见 D-230。
- **D-229 第四批（12-15 追加）**：`linkcheck`（U1 `tests/test_design.py` 受控白名单：阴影 Token / `tactile-btn` 微渐变 / `translateY(1px)` 按压；U2 `.content` 1680px 全宽、策略页三栏决断驾驶舱与 `.stat-pill` 语义胶囊、口径小字收进 `计算口径` / `.inline-caveat`、`.pc` 白卡与宽屏指标卡/图并排、`/ops` `.ops-cols` 双栏；U3 五级触感按钮与卡片微抬升；U4 全站 `<details>` 平滑展开、首屏错峰入场、`.bw-pop` / `dialog` / 抽屉退让、`?motion=tune` 调参台；U5 `@view-transition` 跨页共享元素）；`truth-vault`（U6 `first_image_pass.py` 新增 `resolve_note_title` + `candidates()` 只读查询 `notes` 补标题；新增 `scripts/recompute_first_image_title_match.py` `--selftest/--dry-run/--apply` 0 元重算历史 `no_title` 带字样本，不改 `surfaced_questions` / W-62 冻结；CI 纳入编译与自检）；`autowriter`（U7 `export-audit` 增 `project_id_short` / `ingest_target` / `batch_count` / `last_batch_date` / `triage_hint` / `by_code` 跨期汇总，线上命令 `railway run -s autowriter python -m deskcore.cli export-audit`）；`JevforCoentent` 无改动；0 迁移 / 0 新增付费请求 / 0 新依赖；协议 `00ff79b30fcc` 不变；新号从 **D-230** 起。详见 D-229。
- **D-228 前端质感升级第三批（12-15 追加）**：`truth-vault/dashboard`（T1：`PublicHomeInteractive` 的 `BookSolveGrid` 3 层书页微翻 / 触摸与键盘可开合 / reduced-motion 仅封面位移、`RocScrollStack` 3 卡 sticky + rAF 被动滚动缩放遮罩 / `max-height:559px` 静态回退、`PublicNavBusy` 300ms 延迟忙碌呼吸与 4s/`pageshow` 复原；`!o.ok` 公开战绩置 `—` 并提示同步中、`data-pub-navlink`、LINK `.pub-rise` 40ms 错峰；T2：`BoardFrontScope` 保持 12 列 SSR 版面、战线 Pill / 分段 / 卡片点击筛选与共享指示层 240ms 滑移、Hero 与 Top hits（≤8 条 25ms 错峰）联动、双色空态砖与复位按钮、`!o.ok` 静态「快照同步暂缓」与空态文案；周活跃 `data-tip`）；`autowriter`（T3：新增纯 `ui_feedback.py` toast/notice/undo 分流与 30s 撤销，`app.py` `.aw-inline-note` / `.aw-undo-bar` 硬直角样式、自动学习失败持久提示与「重试提炼」、迭代 / 手动精修沉淀失败告警、rerun 前成功提示改排队 toast，`db.restore_negative_proposal` + 示例池撤销条 + 规则二次确认删除 + 记忆表更新失败持久提示，`memory.py` / `projects.py` 异常展示全脱敏，新增 `tests/test_ui_feedback_triage.py` AST 守卫与假客户端用例）；`linkcheck` / `JevforCoentent` 无改动；0 迁移 / 0 新增付费请求 / 0 新依赖；协议 `00ff79b30fcc` 不变；新号从 **D-229** 起。详见 D-228。
- **D-227 前端质感升级第二批（12-15 追加）**：`truth-vault/dashboard`（S1：`ConsoleNav` 章节滚动游标与跨页链接 300ms 延迟忙碌态、`/console` `!o.ok` 失败提示、`HitList` / 共振矩阵 / 效价矩阵空态保型、矩阵十字纯 CSS 高亮）；`linkcheck`（S2：19 枚无 `<defs>` 双色面性图标、`--icon-b` Token、五类语义空态与重试图标；S3：列顺序 `drag-ripple`、超椭圆五态 AI 加载器、待办 `.seg` 乐观更新与 300/500ms 延迟、刷新旋转、`.seg` / 标签页 / 抽屉 / 折叠连续性过渡）；新增 `tests/__init__.py` `run_node_program` 临时文件执行器；`autowriter` / `JevforCoentent` 无改动；新号从 **D-228** 起。详见 D-227。
- **D-226 前端质感升级第一批（12-15 追加）**：`truth-vault/dashboard`（F1：动效 / 排版 Token、`scrollbar-gutter`、`:lang(zh)` 中西文留白、`@supports` 连续曲率、4px 网格圆角、共享 `HoverTip` 仅 `/console` 与 `/board`、工作台零脚本纯 CSS 渐隐与同心圆角）；`autowriter/deskcore/viewpage.py`（F2：交付页 / 规定页样式底座、复制按钮锁宽、规定页结果横幅 `.result.ok` / `.result.err` 语义色、规定页仍 0 脚本）；`linkcheck` `panel_view.py` / `ops_view.py`（F3：排版与计数宽度、Tab 同字重、横滚遮罩、忙碌锁宽、共享悬停提示、渐进 `<dialog>` / Popconfirm 与沙箱同步 `confirm()` 回退、错误 toast 点击回到出错槽位、抽屉还焦点）；`JevforCoentent` 无改动；新号从 **D-227** 起。详见 D-226。
- **四仓 12-14～12-15 已合入与收口落地**：
  1. **truth-vault（`main`）**：`#422`（通道 1 夜跑停推，三省六部仅留背景卡 worker）、`#425`（台账同步）、`#426`（`features-sync` 5xx/断连退避重试），外加 12-15 收口补丁：首图 `fi-v0.3` 放回 `img_text_has_number` 与 `img_text_kind` + `I-36` 5 个确认封面项目 + `I-37` 放开 `RIO_phase1`/`TXQ_phase1` + `S-23` `Pillow==13.0.0`；`F-14` 外部卡借出前跨 `>=2` 帖品牌/产品词确定性二次补遮（`MASK_RULES="m2"` + 通用词停用表 + 遮罩提示词补「产品系列名和昵称也要遮」）；`G-26` 幂等迁移 `schemas/notes_v1_42_paid_boost_g26_columns.sql`（补 `开投时间`、`开投时评论`）；`W-66` `_template.yaml` 与 13 份项目映射声明读者评论拆分 5 列。
  2. **autowriter（`claude/xhs-content-workstation-BSEuH`）**：`#216`～`#221`（规定页个人背景卡覆盖层、红线禁停用只改替换半句、数字闸防编造、`DESKCORE_CONTEXT_CARD` 默认开）、`#222`（`tv-sync` 瞬断退避重试 + 管理员个人背景卡覆盖层权限修复），外加 12-15 收口补丁：放开 `2026-12-09T15:43:00Z` 之前本团队（同 `team_id`）存量老稿的 `replaces_version_id` 替换与 `check_rules` 单查，之后新稿维持个人 `user_id` 严格隔离，MCP 协议哈希保持 `00ff79b30fcc`（写手免重导 skill）。
  3. **linkcheck（`main`）**：`#179`、`#183`、`#184`、`#185`（巡查连续失败提示、可选 `SEARCH_DAILY_PROVIDER` 默认 `tikhub`、飞书写入锁心跳续期），外加 12-15 收口补丁：落地 `W-66` 读者评论 0 元首页拆分（回写 `读者评论拆分`、`本轮可见评论数`、`素人评论数`、`路人评论数`、`贴主评论数` 5 列，标准模板 `65 → 70` 列，未填评论关键词标「分不出」）与默认关闭的多翻页定点预算开关（`COMMENT_MAX_PAGES=1`、`COMMENT_EXTRA_MONTHLY_CAP_YUAN=0.0`，绑定首页同一供应商）。
  4. **JevforCoentent（`main`）**：`#60`、`#61`（搜索首页缺 `search_id` 时安全回退单页不白烧翻页预算），题库 `SHA256SUMS` 对齐核验通过，`HANDOFF.md` 已同步至 12-15 收口态。
- **交接后待办**：① owner 在 Supabase SQL Editor 跑一次 `schemas/notes_v1_42_paid_boost_g26_columns.sql` 并 `NOTIFY pgrst, 'reload schema';`；② 各已有飞书表按需在监控面板点一次「补齐缺的列」补齐投流列与读者评论拆分 5 列；③ `W-62` 单双号留组实验跑到 `2027-02-08` 前不改写手可见的借卡实验口径，Gate 3 冻结模型 `claude-sonnet-5-5` 不动。

## 6. 历史快照（2026-12-10 ～ 12-11）

**12-11 加（D-213）**：owner 定 12-14 收口：12-14 之前结束这一阶段所有工作、12-14 一起更新，之后只修补。节点、指标归运营；单开运营面板；监控、运营、策略三个面板分开，挂在一个工作台首页下面（监控面板挪到 `/monitor`）。在做的三个 PR：linkcheck 运营面板 + 工作台首页、autowriter 写作台收文件（`/ops/context`）、linkcheck 第 8、9 步，12-12 走 Codex、合并。12-13 要做的：运营在运营面板建「项目要事」表、录 6 个在跑项目的节点和指标、挑两个项目各传一份方向文件；owner 看首批背景卡（`context-show`），看过就开 `DESKCORE_CONTEXT_CARD=1`。日子见 §8。

### 6.1 正在做、还没合的

截至 2026-12-10 约 06:40 UTC，TV、linkcheck、Jev 三个仓 **0 个未合 PR**；四仓仅剩另一个会话名下的 `TangVarie/autowriter#197`（draft，见 §6.2）。

**12-10 已合 / 已核验**：
- **W-69 ② 两张新表的映射 + 试读（TangVarie/truth-vault#394）**：`mappings/LUMI_phase1.yaml`、`mappings/LKN_phase1.yaml` 手写（只写代号、`coords: db`、`on_demand`），Preflight 跑了 4 遍（第 4 遍是最终版）、两张都读得到、无阻断。空跑之前等策略给方向拆解（两张表实际的方向写法都不在起草的两个键里），细节在 OPEN-ITEMS W-69。
- **linkcheck 策略面板改版（D-209、L-11；12-10 起按 D-210 只交 Codex 审）**：PR-1 减负 TangVarie/linkcheck#130（`d5a3aa7`）；PR-3a 搜索指数表 TangVarie/linkcheck#131（`28834fd`）；PR-3b「这一期做出来没有」TangVarie/linkcheck#132（`0850f9e`）；PR-2a 读「方向」+ 数据大库按方向筛 + 「自己查」TangVarie/linkcheck#134（`57b65db`，16:04 UTC）；PR-2b「各方向这一期怎么样？」TangVarie/linkcheck#135（`f84e86b`，16:33 UTC）；PR-2c「近 3 天有没有冒头的帖？」TangVarie/linkcheck#136（`b7123b0`，17:02 UTC）；重发占行小修第一步（D-207，旧帖留下的起量时间、评估基线读成空着）TangVarie/linkcheck#137（`fcf4bdf`，17:30 UTC）。都是两个服务部署 SUCCESS、`/healthz` 200。重发占行小修第二步（重发后第一次检查当新帖）TangVarie/linkcheck#138（`5cecf07`，18:42 UTC）。第三步（读侧的巡查状态）TangVarie/linkcheck#144（`3fa9671`，20:17 UTC）。「投流平台」加「聚光-信息流」「聚光-搜索」两个选项 TangVarie/linkcheck#145（`54d9f26`，20:28 UTC）。文档对齐（补发写法、补选项、风控中、客户名换代号）TangVarie/linkcheck#146（`643574d`，20:49 UTC）。PR-4a 读投流记录 TangVarie/linkcheck#139（`468e87c`，18:52 UTC）。PR-4b 块③「爆帖之后搜索动没动？」TangVarie/linkcheck#140（`8089a53`，19:18 UTC）。PR-4c 块②图上画投流记录竖线和起量点 TangVarie/linkcheck#141（`7086a69`，19:28 UTC）。PR-5a 只调版面 TangVarie/linkcheck#142（`767d2f7`，19:45 UTC）。PR-5b 页头「复制小结」TangVarie/linkcheck#143（`e03141c`，19:58 UTC）。改版计划排的几步到这里做完；多项目总览条先不做，12-24 回看。顺带：linkcheck 有一个测试北京时间 12-11 起会红（日检数是 12-08 的、用的是真时钟），#134 里钉住了时钟。
- **主会话接手核对（约 05:40–06:40 UTC）**：12-09～12-10 主会话额度用完期间，另一个代理以 owner 账号做了 8 个 PR（linkcheck #124～#127，TV #374～#376，aw #202）。逐个核：Codex 闸门都 PASS、没有未关的讨论、CI 绿；新增内容扫过敏感词，没有硬违规（TV 文档里有 4 处公司英文名，等 owner 定留不留，§7 第 7 条）；生产：linkcheck 面板和巡查 SUCCESS、品牌对外视图日检 11 张表 0 露出 0 失败，写作台 `/health` `/ready` 正常、全员通知在播，TV 两个服务 `/health` ok；Supabase 只读：迁移 027 在、`memories` 分层 595 / 5、备份表 8 行（RLS 开、anon / authenticated 无权限）、`calibration_note_audit` 7 行、三个函数 anon 不能执行；闸三重标收敛（ANSHEN、HATHERINE、BJS 还对不上的都是 0）。补的漏：
  - **TangVarie/linkcheck#128**（`f24babe`，06:16 UTC 合）：补列时对外视图没藏成，原来只打一行 ⚠、整趟还算成功；现在计数、总结写出来、整趟算失败；读回时把原来藏着的列弄丢了也判失败。3593 OK，Codex 两轮 0 意见；只改 `tools/` 和 `tests/`，路径过滤把两个服务的部署都跳过了（SKIPPED，对）。
  - **S-27 收尾**：TangVarie/JevforCoentent#57（`856d3dd`，06:24 UTC 合，judge 部署 SUCCESS、`/health` 200）、TangVarie/autowriter#203（`8553c54`，06:29 UTC 合，写作台部署 06:32 UTC SUCCESS、`/health` 是 `8553c54`、`/ready` 200）；五个服务全部只按 Railway 服务设置部署，OPEN-ITEMS 的 S-27 关了。
- **linkcheck「疑似受限」移入「流量状态」（TangVarie/linkcheck#127）**：`7fd3b2e`。按运营需求调整两击定罪第 1 击落表位置：第 1 次查不到 / 详情不可见改写 `流量状态 = 疑似受限`、`巡查状态` 保持 `正常`（第 2 次仍查不到判 `巡查状态 = 已失效` 并将 `流量状态` 换为 `待确认`），一次与两次均可在 `流量状态` 同列筛选；恢复可见自动摘除；过渡兼容旧版 `巡查状态 = 疑似受限`；老表尚未在 `流量状态` 建「疑似受限」选项前自动退回 `巡查状态 = 疑似受限` 防丢持久记号；`summary._report_row` 仅在 `评论数观测时间 == 最近检查时间` 时将疑似受限行算作 `successfully_checked`（3591 OK，Codex PASS，Railway 面板与 cron 部署均 `SUCCESS`）。**上线后提醒**：已有飞书表需在监控面板点一次「补齐缺的列」为 `流量状态` 补建「疑似受限」「待确认」选项。
- **G-26 投流列精简（TangVarie/linkcheck#126 + TangVarie/truth-vault#375）**：`linkcheck#126`（`cee9d3e`，3586 OK，Railway `linkcheck` / `courageous-harmony` `SUCCESS`、`/healthz` `ok`）与 `TV#375`（`7ab6f58`，`main` CI 全绿、`check_system_map.py` 8/8 PASS、Railway 6/6 服务健康）同步将投流列精简为 8 投流列 + `封面文案`（`linkcheck` `BOOST_COLUMNS` 共 9 列、总模板 65 列；`TV` `_template.yaml` + G5 守卫含 `撰稿人` 共 10 列）。
- **S-27 PR-c：TV 剩余两服务（`tv-worker`、`onboarder`）脱离 `railway.json`（TangVarie/truth-vault#374）**：`1629a3b`。先通过 Railway 生产服务配置清空两服务的 `railwayConfigFile`（保留全部 18 条 `watchPatterns` 及构建 / 启动 / 健康检查设置），再删除 `worker/railway.json` 与 `onboarder/railway.json`，记入 `docs/railway-service-settings.json` 并扩展 `check_system_map.py` G8 守卫全部 3 个 TV 服务（禁止根 / `worker/` / `onboarder/` 6 处 `railway.json/toml`，51 条反证 PASS）。合并后验证无配置文件首次部署 `tv-worker`、`onboarder`、`librarian` 全部 `SUCCESS`，`/health` 均 `ok: true`。
- **12-10 `Daily TV sync (nightly)` 验绿（I-48 / D-207）**：run `48455525849`（02:19–03:04 UTC）整趟 `success`；`essence` `pass=stale` 重标 `ANSHEN_phase1` `gate3_relabel=11`、`HATHERINE_phase1` `content_changed=1, gate3_relabel=8`、`BJS_phase2` `content_changed=1`；`GATE3_SCORE_CHECK_DONE rc=0` 与其余各灯（`CONTENT_LAYER_BACKFILL`、`LIBRARIAN_TRAFFIC`、`EXTERNAL_CORPUS`、`EXTERNAL_MASK`、`ANGLE_LEDGER`）全部 `rc=0`。
- **linkcheck 品牌对外视图的小保护（TangVarie/linkcheck#124）**：`87316cc`（修复 3 条 Codex P2：按 `(app_token, table_id, view_id)` 串行化并重读属性后重试 PATCH、未解析新列 ID 显式上报、`_fetch_fields` 分页缺少 `page_token` 时 fail-closed；3579 OK，Codex PASS，Railway 面板与 cron 部署均 `SUCCESS`，`/healthz` `ok`）。下一步：首次打开品牌对外视图时按 `docs/待验证清单.md` P16 核验一次。
- **并行会话 `0fac442b…`（GitHub 侧可见落地：`TangVarie/dsh-bywood`）**：12-09 推送 BYWOOD 主题 `2.0.0` / `2.0.1` / `2.0.2`（`eb6e7e2` → `a0bb1b4`，适配 `DSH >=0.2.1-rc.1`）；12-10 03:08–03:13 UTC 推送 **`2.0.3`**（`40dbd79` Antigravity-style shell / lighter type scale / consistency pass、`8dfe0da` 注册至插件索引、`6996d42` 更新索引描述）。（注：跨会话私有对话记录彼此隔离不可读；若该会话另有未推仓的约定或待办，由 owner 或后续会话补记。）

**12-09 已合（此前记录）**：
- **aw 多写手团队层 / 个人层隔离与全员更新通知（W-76 PR 1 / D-208）**（TangVarie/autowriter#202，台账留痕 TangVarie/truth-vault#373 `c197edf`）：14:31 UTC squash 合并，`5a4cfe3`（`/health` `build.commit` `5a4cfe38275b`；Railway `autowriter` 与 cron 服务 `victorious-delight` 均已部署）。生产已按序完成全链路切换：① 迁移 `migrations/027_writer_layers.sql`（`20261209150431 aw_027_writer_layers` + `NOTIFY pgrst, 'reload schema'`；`memories.layer` 595 行归 `'team'`、`memories_layer_ck`、2 条部分索引、6/10/8 参 RPC、Doctor 027 两项探测均为 `applied`）；② 建整表备份 `autowriter.user_calibration_notes_backup_w76`（8 行，RLS 开、anon/authenticated 无权限、表注释附回滚 SQL，已按 S-02 登记），清理迁入 7 个活跃项目到 `projects.calibration_notes`（`calibration_note_audit` 7 行，`source='w76_migrate_from_user_notes'`）、跳过 1 个过季项目；③ 15:43 UTC 切换 Railway `DESKCORE_KEYS` 部署 `SUCCESS`（6 把钥匙原样保留、各自独立 `user_id != team_id`、统一团队 `team_id`，3 把管理钥匙 `team_rule_admin: true`、3 把非管理 / 评论 / 试点钥匙 `false`，`/health` 与 `/ready` 200、`auth_rejections` 全 0）；④ 15:57 UTC 开启全员通知 `DESKCORE_WRITER_NOTICE`（`id: "w76-layers-2026-12-09"`、`audience: "all"`、`expires_at: "2026-12-23T23:59:59+08:00"`，`/health` 核验 `writer_notice.status = "active"`）。**下一步**：12-14 周检观察多写手分层实际使用、12-23 确认通知自动停播；规则与调校笔记交互式查看 / 编辑 / 整理接续进 W-76 PR 2 / W-73。
- **linkcheck 列顺序第二步：监控面板拖动编辑默认列顺序 UI**（TangVarie/linkcheck#125）：08:33 UTC squash 合并，`22a3199`（CI 3539 OK、Codex PASS；面板、cron 两个 Railway 部署均 SUCCESS）。列顺序第三步待排。
- **TV 12-09 夜跑闸三红**（TangVarie/truth-vault#371，D-207 / I-48）：07:20 UTC 合，`ac65ebd`（已于 12-10 run `48455525849` 验绿）。
- **aw 规定页**（TangVarie/autowriter#201，task #54）：04:53 UTC 合，`017ba0d`；05:10 UTC `/health` 是 `017ba0d`。还没做的：量一次规定页的耗时（要写手钥匙）；aw `HANDOFF.md` 里留下的 5 条自查疑点 12-09 已全部只读代码复核（5 条均成立，定位在 `deskcore/core.py:10055–10216` 与 `11607–11644`），~~等 aw#197 合并后再集中修~~：12-10 owner 让本会话直接修，TangVarie/autowriter#205（`23d455a`）合了；合之前和 aw#197 的头试合过，不冲突。第 2 条工程定成照账本数（同后台补查），其余四条修了。
- **linkcheck 搜索试跑的三个问题 + linkcheck 第一份交接**（TangVarie/linkcheck#122，task #62）：04:50 UTC 合，`cf5d332`；面板、cron 两个部署都 SUCCESS。owner 可点「接着跑」（K06 / K07 第一页会再付两次请求的钱）和「重新出报告」（不花钱）。
- **linkcheck 查不到的帖先疑似受限、1 小时后判已失效**（TangVarie/linkcheck#123，第三个会话）：07:07 UTC 合，`96d2cc0`（12-10 `#127` 已将「疑似受限」移入 `流量状态`）。

### 6.1b 排着、还没开工或没做完的（细节在 OPEN-ITEMS 对应条目）

- ~~linkcheck **列顺序**第三步~~（第一步 #118、第二步 #125 均已合；**12-11 第三步已合**：linkcheck#147，「体检一下」按存好的默认顺序列出缺的列，就是补列的先后）。
- aw **W-76 PR 2 / W-73 规则与调校笔记查看 / 编辑 / 整理**（W-76 PR 1 `#202` 已合入上线并完成全链路切换）：后续补齐规则与调校笔记（`projects.calibration_notes` / `user_calibration_notes`）的交互式编辑整理页面，（aw#201 那 5 条自查疑点 12-10 已在 aw#205 修完）。**12-11 第一～四步已合**：规定页上停用 / 恢复（aw#206）、「最近改过的」清单 +「撤销」（aw#207）、对话里改档位也留痕（aw#208，`_via='chat'`）、对话里新记 / 合并也留痕（aw#209）；改字 / 删除等 owner 三问。
- **L-12 飞轮更新**（D-212、D-213）：**12-11 第 1～5 步、第 7 步都已合、已部署**（linkcheck#150 建表按钮和读表、linkcheck#151 ⑤下面别人排在前面的帖、autowriter#210 规定页「多久没更新」、linkcheck#152 策略页读节点和指标、linkcheck#153 策略页读方向、知识和发现、linkcheck#154 块②标搜索指数异动；第 7 步原定 12-17，owner 定 12-14 一起上就提前合了）；~~建表按钮等 owner（问题 1～5）~~ owner 12-11 答了（D-213），建表按钮挪到运营面板，运营 12-13 点。第 8、9 步 12-14 一起上；第 10 步、第 13～16 步这一阶段不做。
- ~~aw **清旧名字**~~（**12-10 做完**：TangVarie/autowriter#204，`86aabb0`，S-28 关）。已经进了提交历史的（例如 linkcheck#119 的合并说明里有一个客户品牌名）改不了，只记下不再扩散。
- ~~**S-27**~~（**12-10 五个服务全部完成、已关**，见 §6.1）：Railway「Config as Code」2027-01-01 起不读了。TV 侧三服务（`librarian` TV#365、`tv-worker` 与 `onboarder` TV#374）已全部切换完成并清掉仓内配置文件、由 G8 守卫。剩余两服务：`autowriter`（`deskcore/railway.json`，Railway 侧设置已同步，需先清空 `railwayConfigFile` 再删文件）→ `judge`（`JevforCoentent/railway.json`，Railway 侧已未指向配置文件，确认后删文件并加守卫），每次核部署与 `/health`；目标约 12-18。linkcheck 没有配置文件，不涉及。
- **S-26**：令牌 12-07 owner 配上了，夜跑由 tv-worker 准时派，GitHub 的定时只兜底。令牌 2027-03-07 到期（§8）。
- **W-69 ②**（两张新表接进 TV；12-10 映射和试读做完，等策略给方向拆解再空跑）、**G-26**（已于 12-10 精简为 8 投流列 + `封面文案` + `撰稿人`，待按需推进各项目表补列与 mapping 声明）、**I-45**、**F3** 后续：状态以 OPEN-ITEMS 为准。

### 6.2 另一个会话手上的（12-09 04:19 UTC 它发来的清单）

- ~~**开着的 PR**：aw#197（tv-sync 复查 TV 改指向之前生成的写作台链接，默认 dry；Pillow 13.0.0），15:00 UTC 以后合，合之前看 aw#201 有没有碰同样的文件。~~（**12-10 16:43 UTC 合了**，`0263826`，16:46 UTC `/health` 核过。合之前又并了两次 aw 默认分支；顺手修了 #202 一条 12-10 09:00 UTC 起会红的、日子写死的测试，先跟本会话说过。）
- **等 owner**：D-193 背景卡试做（代码三样都合了；等 owner 往两个试做项目贴资料，现在 0 条，再看一眼两家模型的余额；之后改 ssll worker 的 3 个变量，owner 看完卡再把月上限放回 40）；S-14（问题文件等 owner 转出去）。
- **排了日子的**：见 §8。
- **排着、没定日子的**：awreads ③；fisurface；W-66（等 I-45 之后）；新项目成熟度（分品类卡片，只动结构，做了一半）。
- 12-09 已合：TV#369（04:18 UTC）。sanshengliubu#57 已合，那边没开着的 PR。12-10 已合：aw#197（16:43 UTC）。

### 6.3 这一轮（12-02 到 12-10）已经合的

- **TV**：工作台（每日清单、名字和链接、帖子状态块 F3）、策略版本表（只追加，一个写函数）、G-26 投流列声明与精简（#375）、新飞书表 id 不进库（D-204）、夜跑和 preflight 公开日志只打代号和个数、TV 三服务全部脱离 `railway.json` 只从 Railway 设置部署（S-27 PR-a #365 + PR-c #374）、撤掉「结尾问读者」（D-199）、夜跑计时器（S-26，12-07 令牌配上，准时派）、闸三红自动重标（#371，D-207，12-10 夜跑验绿）、W-76 上线台账与备份登记（#373）。
- **aw**：导出写「撰稿人」一格（缺列就建）、迁移 025（规则留痕 + 原子改动 / 撤销）、迁移 026（读 TV 当前策略版本）、W-62 ②③、项目背景卡（暗着，等试做）、规定页「用没用上」（#201）、多写手团队层 / 个人层隔离 + 迁移 027 + 全员更新通知（#202，W-76 / D-208，已完成全链路切换）、删两份部署配置文件只按服务设置部署（#203，S-27）、清旧名字（#204，S-28）、规定页 5 条自查疑点（#205）、tv-sync 复查改指之前配上的写作台链接（默认 dry）和 Pillow 13.0.0（#197，批 4 ⑫ ⑭）。
- **Jev**：换到 jev-1.14.0（#52）、S-18 搜索探针（#53，12-10 读）、题库重新 vendor（#47）、清名字（#55）、LKN 未发稿清掉（#54）、删 `railway.json` 只按服务设置部署（#57，S-27）。
- **linkcheck**：策略面板 1a–1d、面板拆分、流量看板 / 数据湖 / 人设列表、每日搜索检查（月上限 owner 定）、老帖继续查、空壳帖一轮定罪、日报计数和执行交接列、列顺序存默认（#118）与面板拖动编辑 UI（#125）、隐藏帖多查一次详情（#119）、TikHub 不扣费的 400 不记账 + 整轮 400 等一小时再试（#120）、搜索试跑修复与首份交接（#122）、两击定罪与待确认（#123）、品牌对外视图保护（#124）、G-26 投流列精简（#126）、「疑似受限」移入流量状态（#127）、对外视图没藏成算失败（#128）、策略面板改版：减负（#130）、搜索指数表（#131）、这一期做出来没有（#132）、方向读取与数据大库按方向筛（#134）、各方向这一期怎么样（#135）、近 3 天有没有冒头的帖（#136）、重发占行小修第一步（#137）、第二步（#138）、第三步（#144）、「投流平台」分聚光信息流 / 搜索（#145）、文档对齐（#146）、策略面板读投流记录（#139）、爆帖之后搜索动没动（#140）、图上画投流记录竖线和起量点（#141）、策略页版面调整（#142）、页头「复制小结」（#143）。
- **dsh-bywood**：BYWOOD 主题 `2.0.0` ～ `2.0.3`（`40dbd79` / `8dfe0da` / `6996d42`，Antigravity-style 壳层与插件索引刷新）。

## 7. 等 owner 的（一次看完）

1. ~~**写作台多写手分层隔离（W-76 / D-208）**~~（**12-09 已完成**：PR 1 `#202` 上线、迁移 027、存量调校笔记备份与清理迁移、`DESKCORE_KEYS` 多写手拆分与 `DESKCORE_WRITER_NOTICE` 全员通知均已生效核验，现无需操作）。
2. **linkcheck 已有飞书表补选项与 P16 核验**：`#127` 上线后，在监控面板对已有在管项目点一次「补齐缺的列」，为 `流量状态` 补建「疑似受限」「待确认」选项（未补前自动安全回退不写坏表）；首次打开品牌对外视图时顺手按 `docs/待验证清单.md` P16 核验一次（`#124`）。
3. ~~**TV 闸三红那件**~~（**12-10 做完**：夜跑已绿；四趟旧日志 owner 说删，当天删了，I-48 关）。
4. **linkcheck 试跑**：TangVarie/linkcheck#122 已合，现在可以点「接着跑」和「重新出报告」。
5. **D-193 背景卡**：往两个试做项目贴资料（另一个会话跟）。**12-11 改（D-213）**：资料改由运营在运营面板上传，12-13 owner 用 `context-show` 看首批卡，看过就开 `DESKCORE_CONTEXT_CARD=1`。**12-11 再改（D-213「12-11 补」）**：12-14 之前 owner 自测时看，最晚 12-14 定开不开。
6. **S-14**：问题文件转出去（另一个会话跟）。
7. ~~**公司英文名留不留**~~（**owner 12-10：留着**，不改）。
8. 其余见 OPEN-ITEMS §8「你要做的」。

## 8. 排了日子的检查

| 日子 | 事 | 谁 |
|---|---|---|
| ~~12-10 约 02:17 UTC 后~~（**12-10 03:04 UTC 已验绿**） | 夜跑 run `48455525849` `success`，`ANSHEN_phase1` `gate3_relabel=11`，`GATE3_SCORE_CHECK_DONE rc=0`（OPEN-ITEMS §0） | 本会话（已完成） |
| ~~12-10~~ ~~12-11 06:12 UTC~~ **12-14 那趟跑完之后**（12-10 那趟 17:57 UTC 起跑，首页搜索全回 400，探针没数；不补跑） | S-18：读 Jev#53 探针那一趟（TikHub 第一页为什么常没有翻页用的 session） | 本会话（12-11 接过来） |
| 12-11 14:00 UTC 那趟 tv-sync 之后 | 批 4 ⑫（aw#197）第一晚 dry：读改指之前配上的写作台链接复查报出来的数，再定开不开一晚 apply（OPEN-ITEMS AU-F02b） | 本会话（12-11 接过来） |
| 12-12（D-213） | 运营面板 + 工作台首页（linkcheck）、写作台收文件（autowriter `/ops/context`）、第 8、9 步（linkcheck）三个 PR 走 Codex、合并；配服务之间的钥匙；W-69 请策略给 LUMI / LKN「方向」的流量 / 产品分法 | 本会话 |
| 12-13 前（**12-11 改，D-213**） | **12-11 再改（D-213「12-11 补」）：owner 先自测，进度 owner 定；团队从 12-14 起。** **12-12（D-213「12-12 补」）**：owner 批的 12-14 前界面 10 条小改都上线了（TangVarie/linkcheck#166 运营面板、#167 全站）；12-14 以后的界面几件排在 TEAM-UPDATES「排着」；没设执行期的项目按哪段时间数先不定（工程原建议和运营 12-11 要的规则相反，linkcheck#149），放进 TEAM-UPDATES「等 owner 定的」；**12-13 owner 定了**：流量看板不动，策略面板页头点名没设执行期的项目、说清两边为什么不一样（TangVarie/linkcheck#168，已上线）。**12-11 下午（D-213「12-11 三补」）**：owner 自测第 4 步卡在运营面板和写作台的代号对不上，已修（TangVarie/autowriter#212、TangVarie/linkcheck#159）；「AI 找节点和指标」也上了（TangVarie/linkcheck#161）；界面意见先出交付材料 30（不进仓）给 owner 定。 ~~「项目要事」表首填（D-212 第 6 步，待 owner 答问题 1～5）：工程点按钮建表，owner 和策略对着合同填 6 个在跑项目的节点和指标~~ → **运营**在运营面板建表、给 6 个在跑项目（ANSHEN、BJS、HATHERINE、SPX、TUGE、XIWU）录节点和指标、挑两个项目各传一份方向文件；**owner 看首批背景卡**（`context-show`），看过就开 `DESKCORE_CONTEXT_CARD=1`；LUMI / LKN 接 TV + `tv-map add`（等策略的分法，W-69）；交付材料 28（不进仓，按岗位的「这一阶段更新了什么」）（OPEN-ITEMS §0、L-12） | 运营、owner；本会话（接表、材料 28） |
| 12-14（D-213） | 这一阶段收口：owner 告诉团队；之后只修补、没有大迭代。**12-13 补（D-214、D-215）**：owner 要的 12-07 会议以来汇总是交付材料 31，图文进度同步是交付材料 32（都不进仓）；汇总里查出四个 linkcheck PR（#158、#160、#163、#165，另一个会话做的）没进台账，已补；小红书评论接口 12-12 20:58 起整片报错，12-13 下午还没恢复，owner 定了不开备用通道、不定时复查，只要面板实时显示（D-214），12-14 同步里要说小红书的数是旧的；三件两边对不上的（T1、W-66、首图 PR）放进 TEAM-UPDATES「等 owner 定的」 | owner；本会话（材料 31、32） |
| 12-14 | 12-14 周检（含 W-76 多写手分层上线首周观察）；~~W-67 ①② 拆开~~（12-11 定：`via = record_edit` 的批到 10 个再拆，现在只有 1 个，周检看个数） | 谁做周检 |
| 12-16 | 第二期读数会上顺带 15 分钟，~~跟各岗位对一遍策略页新多的两行（D-212 第 6 步、问题 5，待 owner）~~ **12-11 改（D-213）**：内容改成「这一阶段上线了什么」（团队同步） | owner |
| ~~12-17~~（**12-11 已合**） | ~~L-12 第 7 步合：块②标搜索指数异动（12-16 读数之后才合）；问题 8 选 A 的话第 10 步开工~~ **12-11 05:49 UTC 合了**（TangVarie/linkcheck#154，owner 定 12-14 一起上就提前合了）；第 10 步这一阶段不做（D-213） | 本会话（已完成） |
| 12-21 前后 | F-14；I-41 | 另一个会话 |
| 12-23 15:59 UTC（北京 23:59） | W-76：`DESKCORE_WRITER_NOTICE`（`w76-layers-2026-12-09`）自动停播，确认 `/health` 状态切回非激活并择机清理变量 | 谁在就谁核 |
| 12-24 | 飞轮更新回看（D-212 第 12 步）：工程只读数「项目要事」表每个项目每周几行、方向行连着写了几周；owner 定接着做、改还是撤，第 13～16 步做不做（L-12～L-19）。**12-11 改（D-213）**：12-24 只看不改；第 13～16 步 12-14 以后再说，这一阶段不做 | owner（工程出数） |
| 12-28 | S-21 ②：读按角色计数 | 另一个会话 |
| ~~约 12-10 → 12-18~~（**12-10 已完**） | S-27：TV 三服务（#365 / #374）、judge（Jev#57）、写作台（aw#203）五个服务全部只按服务设置部署 | 已完成 |
| 约 2027-02-28 | S-26 夜跑令牌 2027-03-07 到期，提醒 owner 换一把（只开 Actions 读写） | 谁在就谁提醒 |

## 9. 已知的坑（新的）

- **TikHub 搜索第一页常常不带翻页用的 session**（12-07 Jev 读到 33 次里 32 次没有）：没有它就翻不了第 2 页。linkcheck 试跑原来把这种第一页整页扔掉、下次重付，12-09 的修法是留下第一页、不再重付。TikHub 回 400 且说明里写了「不扣费」的不记账（#120）。
- **Railway 日志里有内部 IP 和飞书表名**：看可以，不要复制进库、PR、对话。
- **aw 的 smoke CI 读源码字符串**（§5）。
- **一个 squash 合并之后，开发分支要 `merge -s ours`**（§3）。
- **TV 的 daily-sync 公开日志只打代号和个数**（#362、#368）；要看细节去 Supabase 只读查，结果不进库。
- **运营在老行里换上重发的帖**，同步照飞书改发布时间：owner 12-09 定了换了时间就当新帖，同步不加闸（12-09 闸三红的起因）。挪到闸三冻结日之后、essence 是别的标注器标的，夜跑 essence 第二趟自动用冻结的标注器重标，通常当晚闸三就绿（D-207）。

## 10. 历史在哪

- `docs/history/`：12-09 从各处挪出来的旧内容（TV 旧 `HANDOFF.md`、OPEN-ITEMS 顶上的旧横幅）。aw、Jev 的旧 `HANDOFF.md` 也各自挪进了自己库的 `docs/history/`。
- `docs/handoff-2026-11-22-four-repos.md`、`docs/handoff-2026-10-22-next-owner.md`、`docs/comment-handoff-online-2026-10-15.md`：更早的交接。
- `DECISIONS.md`：所有决定（只追加）。
