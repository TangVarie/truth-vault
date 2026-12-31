# truth-vault 交接（2026-12-09 起）

> **先读 [docs/roc-1.0-release.md](docs/roc-1.0-release.md)**（扶摇ROC 1.0 版本说明，D-235）：五个仓库谁管哪一步、1.0 修了什么、带着走的限制、等 owner 拍板的、1.0 之后的顺序都在那份里。这一页只写 TV 自己的：线上跑着什么、怎么测怎么合、先读什么。
> 12-09 的四库交接 [docs/handoff-2026-12-09-four-repos.md](docs/handoff-2026-12-09-four-repos.md) 降为历史。以前这里一层层叠的交接（10-15 到 12-08）原样挪到了 [docs/history/HANDOFF-tv-2026-10-15-to-12-08.md](docs/history/HANDOFF-tv-2026-10-15-to-12-08.md)，只当历史看。
> 12-09 到 12-16 带日期的进展段落（D-207 到 D-233）原样挪到了 [docs/history/HANDOFF-tv-2026-12-09-to-12-16.md](docs/history/HANDOFF-tv-2026-12-09-to-12-16.md)；以后每批进展只写进 DECISIONS，这里最多留最近一批。

## 现行裁定（12-30 整理，W-62 ⑥）

只列现在算数、又最容易被旧文档带偏的。原文和理由照 D 号在 `DECISIONS.md` 搜。哪一条被新的决定改了，就在同一个 PR 里改这里。

**冻结，到 2027-02-08（W-62）**
- 不能动的：给卡规则、判稿口径（题库、提示词、阈值、分数）、闸三打分模型、W-62 分组和曝光写入、TV 分层参数、`LIBRARIAN_THINKING`。别的可以改；会让写手看到的东西变样的，记下部署日期，读数时分段（D-260 第 2 条）。
- 没有真卡点的不往后排：要么现在做，要么写清为什么不做（D-260 第 1、3 条）。

**谁点头**
- 合并、改线上设置、改数据库、会花钱的，要 owner 点头（D-260 第 4 条）；对外、不可逆、换写手用的模型也是（D-119）。
- 审查只交给 Codex，不另跑多路自审（D-210）。Codex 额度用完没审成，先问 owner；owner 说「自行审查」只对当次那几个 PR 有效（D-289、D-291、D-304 都是这样）。

**数怎么算**
- 标签只读 `v_l2_labels`，`v_l2_labels_v1` 作废、不许拿来出数（D-296）。
- 飞书标「趴」的不能当负面例子，负面只认人工标的（D-040）。
- 投流：「开投时间」有日子的算我们投的，状态里含「已投流」「品牌投流ing」的算品牌投的，「建议投流」不算；都没有就写「没有投流记录」，不写「没投过」（D-292）。linkcheck 照这个；TV 的投流认定要等 W-62 读完再跟上，之前不改。
- 产品贴的效果：没做量的看评论、收藏、曝光（收藏没有单独的数，用互动量），做了量的只看曝光，只和同项目的产品贴比（D-309）。
- 写不写精品贴看运营面板上有没有「精品贴」这条指标，有就由写作台自动排；贴型不另加列，就放在「方向」里由运营维护（D-311）。
- 每月的爆贴名单：投过流只看「维护时间」（「起量时间」是巡查自动填的，不算），做过评论看「维护评论」或「已维护」；减掉做的评论还过 50 条的是自然爆（D-312）。只管名单，同步和标签没跟着改。

**已经停了的，别接回来**
- 往三省六部推爆帖（通道 1）停了，脚本删了（D-217、D-276）。往 `autowriter.items` 推（通道 2 老做法）也停了，现在是写作台向馆员借卡（D-038）。
- 馆员夜间预热停了（D-295）。
- 写作台仓的老网页工作台和后台 worker 删了，新功能只做在 `deskcore/`（D-262）。
- essence 标注、整理经验卡在 GitHub runner 上直接调中转站，只有特征层走 tv-worker（D-100、D-256）。

**写手和面板**
- 写手自己的规则和风格由写手自己定，不拿来请 owner 逐条定；动不了的只有客户红线和法规底线（D-297）。分享给同事的只作建议；团队的硬约束和所有项目通用的，还是只有团队规则管理员能动（D-299）。
- 所有文案都从写作台开始（D-194）。唯一的例外是 D-308 那个对照里抽到「不用」的流量帖，最早 2027-02-15 才有。
- 行业知识：机器逐句核过官方原文的直接给写手，人只看对不上的；小红书上的用户说法照旧人看（D-298）。
- 给人看的网页：能靠排版看懂的，不写小标签和说明字（D-277）。对外看板只说「公开展示口径」「公开战绩」，不说「真实战绩」「可查证」（D-236 第 2 条）。
- 飞书群提醒不开（D-291）。

**花钱的数据通道**
- linkcheck 自动巡查：一家整片报错时不自动切备用，面板上说清楚就行（D-214）。搜索可见的每日检查固定走 SocialDataX（D-306）。Jev 外部语料会自动切（D-248）。

**仓库**
- 本仓、autowriter、dsh-bywood 公开；linkcheck、JevforCoentent、sanshengliubu 12-25 转了私有。前两个先不转，准备好的两个 PR（TangVarie/truth-vault#481、TangVarie/autowriter#238）有意留着草稿，别当成漏合的去合。公开仓里不写客户名、人名、表标识。

## 12-28 夜间预热停了（D-295）

- daily-sync 里预热那一步摘了：12-19～12-28 十晚付费选卡 44 次，写手借卡一次都没用上，owner 定停。`librarian/` 里的代码留着，手动还能跑。下面 D-237、D-235 两段里讲夜间预热的话都是当时的情况。

## 12-18 夜间预热修好（D-237）

- 馆员夜间预热（daily-sync 预热那一步，D-233）从加上起一晚都没跑成：`librarian/core.py` 的 `_warm_paged` 一律按 `id` 排，`autowriter.tv_project_map` 没有 `id` 列，库回 400，每晚打一串 0 加一行 warning。没花过钱，也没写进过一行缓存。owner 12-18 定「修好预热」：映射表改按主键 `(tv_project_id, project_id)` 排；`check_librarian_shortlist.py` §14 的假库按生产真实列认排序、整条预热接起来跑；预热那一步读库失败时多打 `error=<异常类名>`。
- 修之前只读核过：修好后每晚最多约 9 次付费选卡，可写手借卡几乎都带 delta，过去 30 天能被预热行命中的借卡只有约 2 次（D-237 ④），所以量命中提前到 12-28。工程建议现在就停，owner 12-18 回「跑到12-28再定」：预热照跑，12-28 量完报 owner 再定。
- 12-19 核过（只读）：修好后第一趟夜跑预热那一步 `active_projects=9 attempted=9 succeeded=9 skipped=0 cached=0 failed=0`、没有 warning，缓存表当晚新写 9 行预热行，映射表那条请求回 200；ROC-01 关（D-237「12-19 补」）。量命中从这晚起算（ROC-05，12-28）；同一天预热行和真实借卡行的书架版本串逐字比对要等工作日的真实借卡，12-28 那次一起看。

## 12-17 1.0 合并后（D-236）

- 五个 1.0 PR 12-17 10:52–11:00 UTC 合完，本仓是 TangVarie/truth-vault#435（`4b851aa`），合后 librarian、tv-worker、onboarder 部署 SUCCESS；各仓 SHA 和核对见 D-235 第 9a 条。tag `roc-v1.0.0` 没打成（GitHub 403），版本锚点用合并 SHA。
- 版本说明 §6 的八件 owner 授权工程代定（D-236）。和 TV 有关的：对外看板 `/board` 和首页不再说「真实战绩」「可查证」，`dashboard/scripts/check-public-wording.mjs` 禁用这两个词（合成展示层的口径和逻辑没动，剩下的在 ROC-02）；三个 Railway 服务的 watchPatterns 加了 `!/TEAM-UPDATES.md`，抄本同步；夜间预热保留，约 2027-01-15 只读量一次命中（OPEN-ITEMS §0、ROC-05）。
- 合并后第一趟合格夜跑 daily-sync 预热那一步的 `skipped` / `cached`（ROC-01）：12-18 那趟读到 0，是预热本来就没跑成（D-237）；修好后 12-19 那趟对上了，ROC-01 12-19 关。

## 12-17 ROC1.0 审查修复（D-235）

- 扶摇ROC系统 v1.0 发版前的多代理审查。D-235 是扶摇ROC 1.0 的系统级条目（五个仓一条，系统入口是 [docs/roc-1.0-release.md](docs/roc-1.0-release.md)），这一节只写 TV 这一仓。本仓的修复在分支 `claude/sharp-davinci-a2hv3m`（基线 `446d032`；TangVarie/truth-vault#435，12-17 10:52 UTC 合并，`4b851aa`）。**逐条理由、代价和回退写在 `DECISIONS.md` D-235 第 2 条**，这里只列 TV 改了已写进文档的五项：
  - `FLYWHEEL_WARM_ON_CURATE` 默认关（推翻 D-232 的默认开）；要策展收尾预热设 `=1`。定时预热只走 daily-sync 那一步（D-233）。
  - `POST /librarian/warm` 撤了；手动预热用 `PYTHONPATH=.. python -m librarian.cli warm-active --days 30`。
  - 预热碰到新卡还没答完、结果进不了缓存的项目回 `skipped_unanswered`，不调模型、不写缓存（新卡多的晚上大多会跳过，等卡答完的下一趟再预热；以前这种结果本来就进不了缓存，写手体验不变）；daily-sync 预热那一步多打 `skipped` / `cached` / `statuses`。
  - mapping 的 `sync_interval` 只认 `daily` / `on_demand`，别的值加载就红；不写照旧每晚跑。
  - 通道 1 推送脚本真跑要加 `--i-know-channel1-is-retired`，否则退出码 2、不连库；`--dry-run` 照旧。（这个脚本和它的守卫 12-22 已删，D-276。）
- 其余（backfill-features / backfill-essence / feature-discovery / gateway-probe / recurate-lessons 和 `ci.yml` 顶层只给 `contents: read`、backfill-features 的 502 / 409 处理、公开日志回显过滤、同步引擎重试、看板修复与删死代码、CI 整目录编译与 dashboard job、守卫不再按行首核台账）见 D-235 第 3 条。0 数据库迁移、0 新依赖、0 新的必配环境变量；W-62 仍冻结至 2027-02-08。
- 合并后要看：下一趟合格夜跑 daily-sync 预热那一步的 `skipped` / `cached` 计数；essence / 策展失败时公开日志只剩认得的行和异常类名，逐篇原因本地重跑或查库。

## TV 线上跑着什么

- **GitHub Actions 夜跑**：daily-sync（飞书投放表 → Supabase，评论、essence；闸一 / 二 / 三）、features-sync（特征层，最长约 240 分钟，用 Railway worker）、First image sync（首图）。12-07 起由 tv-worker 准时派（S-26，`workflow_dispatch`，标题带「 (nightly)」）；GitHub 自己的定时还在，晚 20–26 小时才来，来了被闸判「不跑」。首图 12-22 起也由它派（D-257，TangVarie/truth-vault#457 合并后生效；合之前还靠 GitHub 定时）。令牌 2027-03-07 到期。
- **Railway**：librarian（12-08，S-27 PR-a）、tv-worker 与 onboarder（12-10，S-27 PR-c，TV#374 `1629a3b`）三服务已全部切换为仅从 Railway 服务设置部署，仓内 `railway.json` 已全部清理并由 `scripts/check_system_map.py` G8 + `docs/railway-service-settings.json` 守卫。改部署设置：先改 Railway 服务设置，再改抄本，再读回核对。
- **数据库**：Supabase 的 `truth_vault` schema（aw 用 `autowriter`，共用一个项目）。12-08 起有策略版本表（只追加，一个写函数）。
- **公开日志只打项目代号和个数**（#362、#368）。要看细节在 Supabase 只读查，结果不进库。

## 怎么测、怎么合

- 本地照 CI 跑：`python scripts/ci_local.py <TV 的 git 克隆>`；sql job 要临时 Postgres 16、库名 `tv_ci`（见 [11-22 交接 §5](docs/handoff-2026-11-22-four-repos.md)）。
- 合并流程见四库交接 §4，1.0 这五个 PR 的合并顺序和窗口见 [1.0 版本说明 §6](docs/roc-1.0-release.md) 第 1 条；合并闸门 `scripts/codex_gate.py` 在这个库，四个库都用它。**审查只交给 Codex**，Codex 两趟都没意见就合，工程不再自己多路审（owner 12-10，D-210）。
- **合之前**：今天（UTC）带「 (nightly)」的 features-sync 那一趟已经 completed，且没有任何一趟在排队或在跑（查法见四库交接 §4；11-22 那份只看 `event=schedule`，已经不对）；12:47–16:47 UTC 不合。

## 先读什么

1. `OPEN-ITEMS.md`（五个库唯一的待办）：顶上那一段 + §0「按时间」+ §8「你要做的」。
2. `DECISIONS.md`（唯一的决定日志，只追加；最新一条以 DECISIONS.md 最后一个 `## D-` 标题为准，新号接着往下编）。
3. `docs/00-START-HERE.md`、`docs/29-lights-registry.md`（每盏灯谁看、红了谁管）、`docs/12-daily-sync-troubleshooting.md`。
4. owner 定的长期规矩：[12-09 四库交接](docs/handoff-2026-12-09-four-repos.md) §3 + [11-22 交接 §3](docs/handoff-2026-11-22-four-repos.md)（两份都已是历史，规矩照旧算数；和 1.0 版本说明冲突时以版本说明为准）。
5. [`TEAM-UPDATES.md`](TEAM-UPDATES.md)（12-10 起）：12-07 会议以后每个改到团队用法的改动、影响哪个岗位、要他们做什么、跟团队说了没有。**以后每合一个改了某个岗位看到的东西或要做的事的 PR，就在同一个 PR 或下一个台账 PR 里给它加一行**，「同步了没有」先写「待同步」，owner 说告诉团队了才改。
