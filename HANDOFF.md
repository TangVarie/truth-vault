# truth-vault 交接（2026-12-09 起）

> **先读 [docs/handoff-2026-12-09-four-repos.md](docs/handoff-2026-12-09-four-repos.md)**：四个库、两个会话的分工、每件事做到哪、等 owner 的、排了日子的都在那份里。这一页只写 TV 自己的。
> 以前这里一层层叠的交接（10-15 到 12-08）原样挪到了 [docs/history/HANDOFF-tv-2026-10-15-to-12-08.md](docs/history/HANDOFF-tv-2026-10-15-to-12-08.md)，只当历史看。

## TV 线上跑着什么

- **GitHub Actions 夜跑**：daily-sync（飞书投放表 → Supabase，评论、essence；闸一 / 二 / 三）、features-sync（特征层，最长约 240 分钟，用 Railway worker）、First image sync（首图）。12-07 起由 tv-worker 准时派（S-26，`workflow_dispatch`，标题带「 (nightly)」）；GitHub 自己的定时还在，晚 20–26 小时才来，来了被闸判「不跑」。令牌 2027-03-07 到期。
- **Railway**：librarian（经验卡书架，12-08 起只从 Railway 设置部署，S-27 PR-a）、worker、onboarder。
- **数据库**：Supabase 的 `truth_vault` schema（aw 用 `autowriter`，共用一个项目）。12-08 起有策略版本表（只追加，一个写函数）。
- **公开日志只打项目代号和个数**（#362、#368）。要看细节在 Supabase 只读查，结果不进库。

## 手上做到一半的（本会话，2026-12-09）

**12-09 夜跑闸三红：同步把老帖的发布时间往后挪了**（D-207，后续在 I-48；同一天另补记的 D-206 是 linkcheck 留痕，和这件无关）。

- 查清了：12 篇（ANSHEN_phase1 7、BJS_phase2 4、TUGE_phase1 1）都是运营在同一行换上的**重发帖**，新日期是真的；还原 SQL 撤回，不跑、0 元。
- owner 12-09 定：重发 = 原行换链接、换时间，换了时间就当新帖（同步不加闸）；这 7 篇用冻结的标注器重标；12-09 那趟公开日志删了（已删）。
- PR TangVarie/truth-vault#371 **已于 12-09 07:20 UTC 合并**（`ac65ebd`）：essence 夜跑自动重标冻结后标注器对不上的篇 + 闸三公开日志只打个数。
- 下一步：12-10 夜跑之后读 GATE3 绿（OPEN-ITEMS §0 第一行）。还等 owner 一件不急的：OPEN-ITEMS §8「12-09」那段（四趟旧日志删不删）。
- 12-09 另补记：写作台多写手团队层与个人层隔离（**D-208 / W-76**）PR 1（`TangVarie/autowriter#202`，`5a4cfe3`）及生产迁移 `027_writer_layers.sql`、存量调校笔记清理迁移、Railway `DESKCORE_KEYS` 多写手拆分与 `DESKCORE_WRITER_NOTICE` 全员通知均已于 12-09 上线核验完成；快照备份表 `autowriter.user_calibration_notes_backup_w76` 已按 S-02 登记。后续推进 W-76 PR 2 / W-73 规则与笔记查看编辑整理及上线首周观察。

## 怎么测、怎么合

- 本地照 CI 跑：`python scripts/ci_local.py <TV 的 git 克隆>`；sql job 要临时 Postgres 16、库名 `tv_ci`（见 [11-22 交接 §5](docs/handoff-2026-11-22-four-repos.md)）。
- 合并流程见四库交接 §4；合并闸门 `scripts/codex_gate.py` 在这个库，四个库都用它。
- **合之前**：今天（UTC）带「 (nightly)」的 features-sync 那一趟已经 completed，且没有任何一趟在排队或在跑（查法见四库交接 §4；11-22 那份只看 `event=schedule`，已经不对）；12:47–16:47 UTC 不合。

## 先读什么

1. `OPEN-ITEMS.md`（四个库唯一的待办）：顶上那一段 + §0「按时间」+ §8「你要做的」。
2. `DECISIONS.md`（唯一的决定日志，只追加；最新 **D-208**（D-206 / D-207 / D-208 均于 12-09 记入），下一个新号从 **D-209** 起）。
3. `docs/00-START-HERE.md`、`docs/29-lights-registry.md`（每盏灯谁看、红了谁管）、`docs/12-daily-sync-troubleshooting.md`。
4. owner 定的长期规矩：四库交接 §3 + [11-22 交接 §3](docs/handoff-2026-11-22-four-repos.md)。
