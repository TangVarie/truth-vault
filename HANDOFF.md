# truth-vault 交接（2026-12-09 起）

> **先读 [docs/handoff-2026-12-09-four-repos.md](docs/handoff-2026-12-09-four-repos.md)**：四个库、两个会话的分工、每件事做到哪、等 owner 的、排了日子的都在那份里。这一页只写 TV 自己的。
> 以前这里一层层叠的交接（10-15 到 12-08）原样挪到了 [docs/history/HANDOFF-tv-2026-10-15-to-12-08.md](docs/history/HANDOFF-tv-2026-10-15-to-12-08.md)，只当历史看。

## TV 线上跑着什么

- **GitHub Actions 夜跑**：daily-sync（飞书投放表 → Supabase，评论、essence；闸一 / 二 / 三）、features-sync（特征层，最长约 240 分钟，用 Railway worker）、First image sync（首图）。12-07 起由 tv-worker 准时派（S-26，`workflow_dispatch`，标题带「 (nightly)」）；GitHub 自己的定时还在，晚 20–26 小时才来，来了被闸判「不跑」。令牌 2027-03-07 到期。
- **Railway**：librarian（经验卡书架，12-08 起只从 Railway 设置部署，S-27 PR-a）、worker、onboarder。
- **数据库**：Supabase 的 `truth_vault` schema（aw 用 `autowriter`，共用一个项目）。12-08 起有策略版本表（只追加，一个写函数）。
- **公开日志只打项目代号和个数**（#362、#368）。要看细节在 Supabase 只读查，结果不进库。

## 手上做到一半的（本会话，2026-12-09）

**12-09 夜跑闸三红：同步把老帖的发布时间往后挪了**（D-206 / D-207 留给它）。

- 起因：运营在老行里把链接换成了新发的帖，同步把那一行的发布时间改成新帖的时间；12 篇往后挪了 3 天以上，又按新时间写了 12 行 24 小时快照。
- 在做：同步里加挡板——同一行的发布时间要往后挪超过一个门槛时不挪、在公开日志里报个数，新加一项检查。代码在本会话的工作目录（分支 `pubtime-hold`），还没推；推了开 PR，**12:47 UTC 前合**（12:47–16:47 UTC 不合）。
- 还原：只还原核实是老帖的那几篇（新帖的 5 篇不还原），0 元，SQL 给 owner 看，**owner 点头才跑**，在 12-10 约 02:17 UTC 夜跑之前。
- 要是本会话没做完就断了：照上面三条重做；数和项目代号在四库交接 §6.1。

## 怎么测、怎么合

- 本地照 CI 跑：`python scripts/ci_local.py <TV 的 git 克隆>`；sql job 要临时 Postgres 16、库名 `tv_ci`（见 [11-22 交接 §5](docs/handoff-2026-11-22-four-repos.md)）。
- 合并流程见四库交接 §4；合并闸门 `scripts/codex_gate.py` 在这个库，四个库都用它。
- **合之前**：今天（UTC）带「 (nightly)」的 features-sync 那一趟已经 completed，且没有任何一趟在排队或在跑（查法见四库交接 §4；11-22 那份只看 `event=schedule`，已经不对）；12:47–16:47 UTC 不合。

## 先读什么

1. `OPEN-ITEMS.md`（四个库唯一的待办）：顶上那一段 + §0「按时间」+ §8「你要做的」。
2. `DECISIONS.md`（唯一的决定日志，只追加；最新 D-205，本会话 D-206 / D-207，另一个会话 D-208 起）。
3. `docs/00-START-HERE.md`、`docs/29-lights-registry.md`（每盏灯谁看、红了谁管）、`docs/12-daily-sync-troubleshooting.md`。
4. owner 定的长期规矩：四库交接 §3 + [11-22 交接 §3](docs/handoff-2026-11-22-four-repos.md)。
