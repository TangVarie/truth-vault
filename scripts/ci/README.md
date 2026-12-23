# scripts/ci/

这里的 `.py` / `.sql` 是 2026-12-22 从 `.github/workflows/ci.yml` 逐字搬出来的内联检查（ROC-11）。搬是因为 GitHub 单个 workflow 文件上限 500 KB，超了整份 CI 不跑，`ci.yml` 当时已经 469 KB。

- **跑法**：`ci.yml` 里一行，把文件喂给标准输入，和原来内联时是同一种跑法：
  - `python - < ci/<名字>.py`（那一步的目录是 `scripts/`），或 `python - < scripts/ci/<名字>.py`（仓库根）
  - `psql -v ON_ERROR_STOP=1 < scripts/ci/<名字>.sql`（库里要先有前面各步的表和夹具，不能单独跑）
- **别写成 `python ci/<名字>.py`**：那样 `import _common`、`from onboarder import …` 会找不到（Python 改从 `scripts/ci/` 找模块）。
- 每份查什么、反证怎么做，看 `ci.yml` 里同一步的名字和注释。本地跑：python job 用 `python scripts/ci_local.py <仓目录>`，yaml job 加 `--job yaml`；`.sql` 它不跑，要一次性 Postgres 16（见 `docs/handoff-2026-11-22-four-repos.md` 第 5 节），或者推上去看 GitHub 的 sql job。
- **改这里的文件，合并会让 librarian、tv-worker、onboarder 各重新部署一次**（以前写在 `.github/` 里不会）：避开 daily-sync、features-sync 正在跑的时候合。
- 这里的每一份都得有一步在跑，漏接了 `scripts/check_system_map.py` 的 G7 会红。
- 新守卫不放这里，写成 `scripts/check_*.py`。
