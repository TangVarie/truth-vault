# 四库交接 · 2026-12-09（现在的入口，先读这份）

> 快照时间：**2026-12-09 约 05:00 UTC**；约 06:00 UTC 更新了 §2（第三个会话）、§6.1、§7、§8、§9；约 09:25 UTC 补记（D-208 / W-76 4 项口径拍板、TV#371 已合、linkcheck#123/#125 已合、#124 进行中、aw#201 自查核对）；约 16:00 UTC 补记（**W-76 / D-208 PR 1 `TangVarie/autowriter#202` `5a4cfe3` 已合入上线，生产迁移 027、存量调校笔记备份与清理迁移、`DESKCORE_KEYS` 多写手拆分与 `DESKCORE_WRITER_NOTICE` 全员通知全部生效核验，备份表已按 S-02 登记**）。owner 12-09：「各个库里面写一下项目进度和交接，要让后面的人能完整跟上，正在进行中的也写一下，这样就不会冲突了」。
> 这份取代 [11-22 那份](handoff-2026-11-22-four-repos.md) 当入口。11-22 那份的 §1（怎么接上四个库）、§2（每个库先读什么）、§3（owner 定的规矩）、§5（本地命令）大部分还对，下面 §3、§4、§5 只写**变了的和新加的**；两份冲突时以这份为准。

## 0. 按这个顺序读

1. **这份**：四个库各干什么、两个会话怎么分工、现在每件事做到哪、等 owner 的、排了日子的、已知的坑。
2. **各库根目录的 `HANDOFF.md`**：那个库现在线上跑着什么、怎么测、怎么部署、手上做到一半的事。四个库都有（linkcheck 12-09 第一次有）。
3. **TV 的 `OPEN-ITEMS.md`**：唯一的待办清单（四个库共用）。条目号 I- / W- / J- / G- / L- / F- / S- / AU- 都在里面。12-09 起顶上只留一段「现在在哪」，以前一层层叠上去的横幅挪到了 [docs/history/open-items-banners-2026-10-to-12-09.md](history/open-items-banners-2026-10-to-12-09.md)，原文没删。
4. **TV 的 `DECISIONS.md`**：唯一的决定日志，只追加。最新是 **D-208**（12-09 补记：D-206 linkcheck 留痕留 200 天，D-207 闸三红，D-208 写作台多写手团队层与个人层隔离需求 / W-76）；下一个新号从 **D-209** 起。
5. 旧的交接（10-15、10-22、11-22、各库旧的 HANDOFF.md）都在 `docs/` 或 `docs/history/` 里，只当历史看。

## 1. 四个库、一条主链

四个都是 `TangVarie` 名下的**公开**仓库（不写什么见 §3）。

| 库 | 管什么 | 默认分支 | 跑在哪 |
|---|---|---|---|
| truth-vault（TV） | 数据库房：飞书投放表每晚同步进 Supabase；评论、essence、内容特征、首图；闸一 / 二 / 三；经验卡书架（librarian）；工作台和策略版本表；四库共用的待办、决定、合并闸门 | `main` | GitHub Actions 夜跑（daily-sync、features-sync、首图）+ Railway（librarian、worker、onboarder） |
| autowriter（aw） | 写手用的写作台 deskcore（FastAPI + MCP）：发牌、借卡、存稿查重、拼交付稿、查规则、导出飞书；12-08 起有项目背景卡（暗着）、读 TV 当前策略版本；规定页（#201 已合）；多写手团队层 / 个人层隔离与全员更新通知（W-76 / D-208 PR 1 `#202` 已合上线，PR 2 规则 / 笔记编辑整理接续） | `claude/xhs-content-workstation-BSEuH` | Railway（`/health` 看 `build.commit`） |
| JevforCoentent（Jev） | 判定服务：规则编译和查稿（`/compile_rules`、`/judge_draft`）、评论题、外部语料（TikHub 搜索）；12-08 起跑 jev-1.14.0 | `main` | Railway（`/health` 要带 `-601c` 的那个） |
| linkcheck | 已发帖巡查（链接还在不在、限流、评论、置顶、负面词），写回飞书；监控面板 + **策略面板**（爆了没置顶、72 小时新帖、评论区要动的、掉了的帖）；**搜索可见**（试跑 + 每日检查，月上限 owner 定）；流量看板、数据湖、人设帖子列表 | `main` | Railway：面板服务 + cron 服务（巡查、每日搜索检查） |

**主链**：飞书投放表 → TV 夜跑入库 → 经验卡书架 → 借给写作台 → 写手写稿、查规则（Jev）→ 导出回飞书 → 发帖后 linkcheck 巡查、搜索可见、策略面板 → 数回到 TV。

四个库共用、要一起改的东西，见 11-22 那份 §0（同一个 Supabase 项目、三份逐字相同的 `relay_failover.py`、正则闸对拍、Jev vendor 的题库、TikHub 账户 Jev 和 linkcheck 共用、合并闸门在 TV）。

## 2. 两个会话怎么分工（避免冲突）

12-09 有**两个** Claude 会话同时在做这个项目，都向 owner 汇报；另有 owner 自己开的第三个会话（见本节末）：

- **本会话**（提交 trailer 里的 Claude-Session 链接是 `session_01XUu7oe…`）：aw 规定页（#201）；linkcheck 的全部（面板、策略面板、搜索可见、试跑）；TV 12-09 闸三红那件（重发帖当新帖 + essence 自动重标，D-207）；这一轮四个库的交接整理。
- **另一个会话**：TV 的台账 PR（OPEN-ITEMS / DECISIONS 日常追加）；aw#197（tv-sync 复查 TV 改指向之前生成的写作台链接，默认 dry）；D-193 背景卡试做；sanshengliubu；它那份排了日子的检查（§7）。

**规矩**：
1. 改对方在做的文件之前，先用 `send_message` 说一声；TV 的 `HANDOFF.md` / `OPEN-ITEMS.md` 结构只由本会话这一轮整理时动，平时两边都只追加条目。
2. 同一个库，一个会话同时只开一个 PR。两个会话的 PR 碰到同一个文件时，后合的那个先把默认分支合进来再跑一遍测试。
3. D 号：D-206 / D-207（闸三红与留痕）、**D-208**（12-09 补记：写作台多写手团队层与个人层隔离，W-76）已占；后续任意会话开新号从 **D-209** 起，开号前先核 `origin/main` 与未合 PR。
4. 接手的人如果只有一个会话：把 §6 里两边的事都当成自己的，按 §6 写的「下一步」接着做。

**第三个会话**（owner 自己开的，提交 trailer 里的会话链接带 `…ofuKAUYH…`）：做 linkcheck 搜索可见的删帖 / 隐藏帖测试。12-09 04:26 UTC 合了 TangVarie/linkcheck#121（每轮查详情、隐藏帖记「风控中」，`VISIBILITY_CHECK` 默认关）；07:07 UTC 合了 TangVarie/linkcheck#123（`96d2cc0`，查不到的帖先疑似受限、1 小时后判已失效，机器不碰风控中）。它只做测试、不建不合别的；改 linkcheck 搜索可见那几处之前先看它有没有开着的 PR。

## 3. 规矩：11-22 §3 之后变了的和新加的

- **公开库不写的东西**（11-22 §3 那张单子照旧）再加：客户品牌名、团队成员的名字和昵称（12-08 起 TV#363、linkcheck#106、Jev#55 清过一遍，aw 还在清；提到人只写角色：监控投流 / 策略 / 执行 / 评论）、钱的绝对数和余额、飞书的 app_token / table_id / 链接、record_id / note_id、完整 UUID。处方药项目在库里只写 `LKN_phase1` / LKN，不跑 onboarder。项目只写代号（ANSHEN_phase1、BJS_phase2 这种），词只写 K01 这种编号。
- **写生产库**：会话里的 Supabase 工具默认只 SELECT。owner 点过头的写，走「本地重放两遍 → 复核 + Codex → 生产只跑一次 → 只读核」，每一步记台账。12-08 owner 说过「SQL 你去跑」的只限那几份（规则留痕表、策略版本表、迁移 025 / 026），**不是**以后都可以；12-09 的还原 SQL 要 owner 再点头（§7）。
- **要 owner 点头的**（D-119 / D-199 第 9 条）：花钱、对外、不可逆、改写手用的模型。
- **不加必填的环境变量**（D-153）。
- **合并时间**：TV 在 **12:47–16:47 UTC 不合**，features-sync 在排队或在跑也不合（怎么查见 §4 第 7 步之后那条）；linkcheck、aw、Jev 避开 00 / 08 / 16 UTC 整点前后（cron 在跑）。
- **开发分支**：每个库都推到 `claude/loving-mccarthy-v6g9uk`（本会话）。上一个 PR squash 合进去之后，远端这条分支还留着合并前的历史：先 `git fetch origin <分支> && git merge -s ours FETCH_HEAD` 再推，不要 force-push；远端分支被删了就直接推。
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

## 5. 本地测试（12-09 实跑的数）

- **aw**：`pip install -r requirements.lock -r requirements-dev.txt -r deskcore/requirements.txt httpx` 装进一个 venv（系统 python 没有 supabase，跑不起来）；`python -m pytest -q` → **6482 passed、7 xfailed**（#201 的 head）。CI 里的 smoke 是 `.github/workflows/ci.yml` 里十几段 `python - <<'PY'`，有几段是**读源码字符串**的（例如「soft 规则过了相关性过滤」）：把函数挪到别处会红，要跟着改那段检查。
- **linkcheck**：只用标准库；`python3 -m unittest discover -s tests -t .` → **3539 OK**（#125 的 head `cee1e3b`；#120 合并后为 3449）。
- **TV**：`python scripts/ci_local.py <TV 的 git 克隆>`（见 11-22 §5）。
- **Jev**：`pip install -r requirements.txt pytest && sha256sum -c banks/vendor/SHA256SUMS && python -m pytest -q`。

## 6. 现在在哪（2026-12-09 约 16:00 UTC）

### 6.1 正在做、还没合的

| 库 | 事 | 做到哪 | 下一步 |
|---|---|---|---|
| linkcheck | **品牌对外视图的小保护**（TangVarie/linkcheck#124，分支 `claude/loving-mccarthy-v6g9uk`） | draft PR 已开（补列自动藏新列 + 每天查露出的列）。 | 照 §4 过 CI / Codex 后合并。 |

12-09 已合（原来在这张表里的几件）：
- **aw 多写手团队层 / 个人层隔离与全员更新通知（W-76 PR 1 / D-208）**（TangVarie/autowriter#202）：14:31 UTC squash 合并，`5a4cfe3`（`/health` `build.commit` `5a4cfe38275b`；Railway `autowriter` 与 cron 服务 `victorious-delight` 均已部署）。生产已按序完成全链路切换：① 迁移 `migrations/027_writer_layers.sql`（`20261209150431 aw_027_writer_layers` + `NOTIFY pgrst, 'reload schema'`；`memories.layer` 595 行归 `'team'`、`memories_layer_ck`、2 条部分索引、6/10/8 参 RPC、Doctor 027 两项探测均为 `applied`）；② 建整表备份 `autowriter.user_calibration_notes_backup_w76`（8 行，RLS 开、anon/authenticated 无权限、表注释附回滚 SQL，已按 S-02 登记），清理迁入 7 个活跃项目到 `projects.calibration_notes`（`calibration_note_audit` 7 行，`source='w76_migrate_from_user_notes'`）、跳过 1 个过季项目；③ 15:43 UTC 切换 Railway `DESKCORE_KEYS` 部署 `SUCCESS`（6 把钥匙原样保留、各自独立 `user_id != team_id`、统一团队 `team_id`，3 把管理钥匙 `team_rule_admin: true`、3 把非管理 / 评论 / 试点钥匙 `false`，`/health` 与 `/ready` 200、`auth_rejections` 全 0）；④ 15:57 UTC 开启全员通知 `DESKCORE_WRITER_NOTICE`（`id: "w76-layers-2026-12-09"`、`audience: "all"`、`expires_at: "2026-12-23T23:59:59+08:00"`，`/health` 核验 `writer_notice.status = "active"`）。**下一步**：12-14 周检观察多写手分层实际使用、12-23 确认通知自动停播；规则与调校笔记交互式查看 / 编辑 / 整理接续进 W-76 PR 2 / W-73。
- **linkcheck 列顺序第二步：监控面板拖动编辑默认列顺序 UI**（TangVarie/linkcheck#125）：08:33 UTC squash 合并，`22a3199`（CI 3539 OK、Codex 转 ready 二审 PASS，与 #124 无冲突；`main` CI 绿，面板、cron 两个 Railway 部署均 SUCCESS）。下一步：看一次面板 `/healthz` 与合并后第一趟 cron `run_end`；列顺序第三步待排。
- **TV 12-09 夜跑闸三红**（TangVarie/truth-vault#371，D-207 / I-48）：07:20 UTC 合，`ac65ebd`（重发帖当新帖 + essence 自动重标冻结后标注器对不上的篇 + 公开日志只打个数）。**下一步**：12-10 约 02:17 UTC 夜跑后读 `GATE3` 绿（OPEN-ITEMS §0；12-09 07:53 UTC Sync watchdog 红是对 02:17 故障趟的预期告警）。
- **aw 规定页**（TangVarie/autowriter#201，task #54）：04:53 UTC 合，`017ba0d`；05:10 UTC `/health` 是 `017ba0d`。还没做的：量一次规定页的耗时（要写手钥匙）；aw `HANDOFF.md` 里留下的 5 条自查疑点 12-09 已全部只读代码复核（5 条均成立，定位在 `deskcore/core.py:10055–10216` 与 `11607–11644`），等 aw#197 合并后再集中修，避免在 `core.py` 上撞冲突。
- **linkcheck 搜索试跑的三个问题 + linkcheck 第一份交接**（TangVarie/linkcheck#122，task #62）：04:50 UTC 合，`cf5d332`；面板、cron 两个部署都 SUCCESS。还没做的：读合并后 cron 第一趟的 `run_end`。owner 现在可以点「接着跑」（K06 / K07 第一页会再付两次请求的钱）和「重新出报告」（不花钱）。
- **linkcheck 查不到的帖先疑似受限、1 小时后判已失效**（TangVarie/linkcheck#123，第三个会话）：07:07 UTC 合，`96d2cc0`。

### 6.1b 排着、还没开工或没做完的（细节在 OPEN-ITEMS 对应条目）

- linkcheck **列顺序**第三步（第一步 #118、第二步 #125 均已合）。
- aw **W-76 PR 2 / W-73 规则与调校笔记查看 / 编辑 / 整理**（W-76 PR 1 `#202` 已合入上线并完成全链路切换）：后续补齐规则与调校笔记（`projects.calibration_notes` / `user_calibration_notes`）的交互式编辑整理页面，并顺手修 aw#201 已核实成立的 5 条自查疑点。
- aw **清旧名字**：当前文件里的客户名、人名清理还没做完；已经进了提交历史的（例如 linkcheck#119 的合并说明里有一个客户品牌名）改不了，只记下不再扩散。
- **S-27**：Railway「Config as Code」2027-01-01 起不读了。12-08 第一步五个服务（librarian、tv-worker、onboarder、写作台、judge）的设置都写进了 Railway、逐个读回核过；librarian 已经只按设置部署（TV#365）。下一步：TV 的 tv-worker、onboarder 两份配置文件（约 12-10），再写作台，judge 最后，每次核部署和健康检查；目标约 12-18。linkcheck 没有配置文件，不涉及。
- **S-26**：令牌 12-07 owner 配上了，夜跑由 tv-worker 准时派，GitHub 的定时只兜底。还欠一件：合并前查 features-sync 的说明要认 nightly 那趟（本文 §4 已改；11-22 那份没改，以本文为准）。令牌 2027-03-07 到期（§8）。
- **W-69 ②**（两张新表接进 TV）、**G-26**（投流列：TV 已声明，linkcheck 新建表模板那半边）、**I-45**、**F3** 后续：状态以 OPEN-ITEMS 为准。

### 6.2 另一个会话手上的（12-09 04:19 UTC 它发来的清单）

- **开着的 PR**：aw#197（tv-sync 复查 TV 改指向之前生成的写作台链接，默认 dry；Pillow 13.0.0），15:00 UTC 以后合，合之前看 aw#201 有没有碰同样的文件。
- **等 owner**：D-193 背景卡试做（代码三样都合了；等 owner 往两个试做项目贴资料，现在 0 条，再看一眼两家模型的余额；之后改 ssll worker 的 3 个变量，owner 看完卡再把月上限放回 40）；S-14（问题文件等 owner 转出去）。
- **排了日子的**：见 §8。
- **排着、没定日子的**：awreads ③；fisurface；W-66（等 I-45 之后）；新项目成熟度（分品类卡片，只动结构，做了一半）。
- 12-09 已合：TV#369（04:18 UTC）。sanshengliubu#57 已合，那边没开着的 PR。

### 6.3 这一轮（12-02 到 12-09）已经合的

- **TV**：工作台（每日清单、名字和链接、帖子状态块 F3）、策略版本表（只追加，一个写函数）、G-26 投流 11 列声明、新飞书表 id 不进库（D-204）、夜跑和 preflight 公开日志只打代号和个数、librarian 只从 Railway 设置部署（S-27 PR-a）、撤掉「结尾问读者」（D-199）、夜跑计时器（S-26，12-07 令牌配上，准时派）、闸三红自动重标（#371，D-207）。
- **aw**：导出写「撰稿人」一格（缺列就建）、迁移 025（规则留痕 + 原子改动 / 撤销）、迁移 026（读 TV 当前策略版本）、W-62 ②③、项目背景卡（暗着，等试做）、规定页「用没用上」（#201）、多写手团队层 / 个人层隔离 + 迁移 027 + 全员更新通知（#202，W-76 / D-208，已完成全链路切换）。
- **Jev**：换到 jev-1.14.0（#52）、S-18 搜索探针（#53，12-10 读）、题库重新 vendor（#47）、清名字（#55）、LKN 未发稿清掉（#54）。
- **linkcheck**：策略面板 1a–1d、面板拆分、流量看板 / 数据湖 / 人设列表、每日搜索检查（月上限 owner 定）、老帖继续查、空壳帖一轮定罪、日报计数和执行交接列、列顺序存默认（#118）与面板拖动编辑 UI（#125）、隐藏帖多查一次详情（#119）、TikHub 不扣费的 400 不记账 + 整轮 400 等一小时再试（#120）、搜索试跑修复与首份交接（#122）、查不到先疑似受限（#123）。

## 7. 等 owner 的（一次看完）

1. ~~**写作台多写手分层隔离（W-76 / D-208）**~~（**12-09 已完成**：PR 1 `#202` 上线、迁移 027、存量调校笔记备份与清理迁移、`DESKCORE_KEYS` 多写手拆分与 `DESKCORE_WRITER_NOTICE` 全员通知均已生效核验，现无需操作）。
2. **TV 闸三红那件**：三件 12-09 都回了（#371 已合）；只剩一件不急的（10-19、10-30、10-31、11-01 四趟旧日志里各一行帖子 ID，删不删），在 OPEN-ITEMS §8「12-09」那段。
3. **linkcheck 试跑**：TangVarie/linkcheck#122 已合，现在可以点「接着跑」和「重新出报告」。
4. **D-193 背景卡**：往两个试做项目贴资料（另一个会话跟）。
5. **S-14**：问题文件转出去（另一个会话跟）。
6. 其余见 OPEN-ITEMS §8「你要做的」。

## 8. 排了日子的检查

| 日子 | 事 | 谁 |
|---|---|---|
| 12-10 约 02:17 UTC 后 | 夜跑：ANSHEN_phase1 7 篇重标、打上分，GATE3 绿（OPEN-ITEMS §0） | 本会话 |
| 12-10 | S-18：读 Jev#53 探针那一趟（TikHub 第一页为什么常没有翻页用的 session） | 另一个会话 |
| 12-14 前 | W-67 ①② 拆开；12-14 周检（含 W-76 多写手分层上线首周观察） | 另一个会话 / 谁做周检 |
| 12-21 前后 | F-14；I-41 | 另一个会话 |
| 12-23 15:59 UTC（北京 23:59） | W-76：`DESKCORE_WRITER_NOTICE`（`w76-layers-2026-12-09`）自动停播，确认 `/health` 状态切回非激活并择机清理变量 | 谁在就谁核 |
| 12-28 | S-21 ②：读按角色计数 | 另一个会话 |
| 约 12-10 → 12-18 | S-27：tv-worker、onboarder 的配置文件 → 写作台 → judge（2027-01-01 硬截止） | 本会话排着 |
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
