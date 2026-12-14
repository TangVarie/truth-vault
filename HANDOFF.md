# truth-vault 交接（2026-12-09 起）

> **先读 [docs/handoff-2026-12-09-four-repos.md](docs/handoff-2026-12-09-four-repos.md)**：四个库、两个会话的分工、每件事做到哪、等 owner 的、排了日子的都在那份里。这一页只写 TV 自己的。
> 以前这里一层层叠的交接（10-15 到 12-08）原样挪到了 [docs/history/HANDOFF-tv-2026-10-15-to-12-08.md](docs/history/HANDOFF-tv-2026-10-15-to-12-08.md)，只当历史看。

## 12-14 分支进度（尚未发布）

- D-217 只停旧提示词工具的参考表同步。定时和手动 daily-sync 都不再触发通道 1，不再提供首推放行选项，不清空历史数据。原脚本保留离线测试。夜跑仍检查视图和字段，旧样本的资格变化只报数量。
- 通道 2 策展、借阅流量检查、三省六部背景卡 worker 保持原样。发布后核对首次夜跑的任务列表、策展与失败汇总。继续按 [OPEN-ITEMS](OPEN-ITEMS.md) 跟踪验收。

## TV 线上跑着什么

- **GitHub Actions 夜跑**：daily-sync（飞书投放表 → Supabase，评论、essence；闸一 / 二 / 三）、features-sync（特征层，最长约 240 分钟，用 Railway worker）、First image sync（首图）。12-07 起由 tv-worker 准时派（S-26，`workflow_dispatch`，标题带「 (nightly)」）；GitHub 自己的定时还在，晚 20–26 小时才来，来了被闸判「不跑」。令牌 2027-03-07 到期。
- **Railway**：librarian（12-08，S-27 PR-a）、tv-worker 与 onboarder（12-10，S-27 PR-c，TV#374 `1629a3b`）三服务已全部切换为仅从 Railway 服务设置部署，仓内 `railway.json` 已全部清理并由 `scripts/check_system_map.py` G8 + `docs/railway-service-settings.json` 守卫。改部署设置：先改 Railway 服务设置，再改抄本，再读回核对。
- **数据库**：Supabase 的 `truth_vault` schema（aw 用 `autowriter`，共用一个项目）。12-08 起有策略版本表（只追加，一个写函数）。
- **公开日志只打项目代号和个数**（#362、#368）。要看细节在 Supabase 只读查，结果不进库。

## 近期进展与当前状态（2026-12-11 ～ 12-13）

- **12-14 一起上线（D-213）**：节点、指标归运营；方向文件由运营在新的运营面板（linkcheck `/ops`）上传，写作台交给三省六部 worker 整理成「项目背景卡」；三个面板（监控 / 运营 / 策略）一个入口（工作台首页）。12-14 之前 owner 先自测（交付材料 29）。
- **数据通道整片报错时不开备用通道（D-214）**：面板只把情况说清楚，不让监控投流误判。
- **两张新表（LUMI、LKN）接进 TV、方向拆法定下、每晚同步（D-216）**：第一趟夜跑 12-14 02:17 UTC，工程核。
- **三省六部只剩背景卡这一条线（D-217）**；HATHERINE 背景卡两版没整理成，原因是输出被截断，已修（D-218，sanshengliubu#58，每月上限 100 版）；sanshengliubu 加了交接页（sanshengliubu#59）。12-14 起背景卡四步都走 owner 给的中转端口、两个模型互为备用，不再调 Kimi、DeepSeek（D-220，sanshengliubu#60）。
- **交接前一晚（D-219）**：会议和 owner 提过的界面、文字问题按批修完（见 D-219），团队按岗位的上手说明是交付材料 35（不进仓）。`TEAM-UPDATES.md` 等 owner 说发了才改「已同步」。

## 近期进展与当前状态（2026-12-09 ～ 12-10）

- **I-48 / D-207（12-09 闸三红）已于 12-10 验绿**：12-09 合并 `TV#371`（`ac65ebd`）后，12-10 `Daily TV sync (nightly)`（run `48455525849`，02:19–03:04 UTC）整趟 `success`：`essence` 第二趟重标 `ANSHEN_phase1` `gate3_relabel=11`、`HATHERINE_phase1` `content_changed=1, gate3_relabel=8`、`BJS_phase2` `content_changed=1`；`GATE3_SCORE_CHECK_DONE rc=0` 与其余各灯全部 `rc=0`。剩下那四趟旧日志 owner 12-10 说删，当天删了（I-48 关）。
- **W-76 / D-208（写作台多写手团队层 / 个人层隔离与全员通知）已上线核验**：`autowriter#202`（`5a4cfe3`）、生产迁移 `027_writer_layers.sql`、存量调校笔记备份表 `autowriter.user_calibration_notes_backup_w76`（已按 S-02 登记）与清理迁移、Railway `DESKCORE_KEYS` 多写手拆分与 `DESKCORE_WRITER_NOTICE` 全员通知均于 12-09 生效（`TV#373` `c197edf`）。后续推进 W-76 PR 2 / W-73 及 12-14 首周观察、12-23 通知自动停播核验。
- **S-27（TV 三服务脱离 `railway.json`）已完成**：`TV#374`（`1629a3b`）于 12-10 完成 `tv-worker` 与 `onboarder` 切流、删除两份 `railway.json`、扩展 G8 守卫并验证无配置文件首次部署与 `/health` 均正常。12-10 写作台（TangVarie/autowriter#203，`8553c54`）和 judge（TangVarie/JevforCoentent#57，`856d3dd`）也迁完，S-27 五个服务全部完成、已关（OPEN-ITEMS「已关」）。
- **G-26 投流列精简已完成**：`linkcheck#126`（`cee9d3e`）与 `TV#375`（`7ab6f58`）于 12-10 同步精简为 8 投流列 + `封面文案`（加 `撰稿人` 共 10 列），`_template.yaml` 与 `check_system_map.py` G5 已更新并全绿。
- **其余仓 12-10 进展**：见 [docs/handoff-2026-12-09-four-repos.md](docs/handoff-2026-12-09-four-repos.md) §6（含 `linkcheck#124`、`#127` 与 `dsh-bywood` `2.0.3`）。

## 怎么测、怎么合

- 本地照 CI 跑：`python scripts/ci_local.py <TV 的 git 克隆>`；sql job 要临时 Postgres 16、库名 `tv_ci`（见 [11-22 交接 §5](docs/handoff-2026-11-22-four-repos.md)）。
- 合并流程见四库交接 §4；合并闸门 `scripts/codex_gate.py` 在这个库，四个库都用它。**审查只交给 Codex**，Codex 两趟都没意见就合，工程不再自己多路审（owner 12-10，D-210）。
- **合之前**：今天（UTC）带「 (nightly)」的 features-sync 那一趟已经 completed，且没有任何一趟在排队或在跑（查法见四库交接 §4；11-22 那份只看 `event=schedule`，已经不对）；12:47–16:47 UTC 不合。

## 先读什么

1. `OPEN-ITEMS.md`（四个库唯一的待办）：顶上那一段 + §0「按时间」+ §8「你要做的」。
2. `DECISIONS.md`（唯一的决定日志，只追加；最新 **D-221**（12-14 记入），下一个新号从 **D-222** 起）。
3. `docs/00-START-HERE.md`、`docs/29-lights-registry.md`（每盏灯谁看、红了谁管）、`docs/12-daily-sync-troubleshooting.md`。
4. owner 定的长期规矩：四库交接 §3 + [11-22 交接 §3](docs/handoff-2026-11-22-four-repos.md)。
5. [`TEAM-UPDATES.md`](TEAM-UPDATES.md)（12-10 起）：12-07 会议以后每个改到团队用法的改动、影响哪个岗位、要他们做什么、跟团队说了没有。**以后每合一个改了某个岗位看到的东西或要做的事的 PR，就在同一个 PR 或下一个台账 PR 里给它加一行**，「同步了没有」先写「待同步」，owner 说告诉团队了才改。
