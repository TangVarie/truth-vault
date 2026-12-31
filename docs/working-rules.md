# 动手规矩：改代码、合并、动数据库

给接手维护的人和 AI 会话。整个系统是什么样，先看 [system-overview.md](system-overview.md)；哪些业务规矩现在算数，看 [HANDOFF.md](../HANDOFF.md)「现行裁定」。这份只讲**怎么动手**，六个仓库通用。

2026-12-31 整理。以前这些散在几份带日期的交接里（[11-22](handoff-2026-11-22-four-repos.md) §3–§5、[12-09](handoff-2026-12-09-four-repos.md) §3–§4、[1.0 版本说明](roc-1.0-release.md) §6–§7），那几份现在只当历史看，冲突时以这份为准。规矩变了就在同一个 PR 里改这里。

---

## 1. 谁来决定

| 事情 | 谁定 |
|---|---|
| 合并、改线上设置、改数据库、任何花钱的（几毛钱也算）、对外发消息、删东西停服务、换写手用的模型 | 负责人点头（D-119、D-260）。问一次，把建议、花多少、不做会怎样一起说清 |
| 其余工程上的选择 | 工程自己判断，判完在 `DECISIONS.md` 记一条，写明是工程定的、负责人可以改 |
| 代码审查 | 只交给 Codex，不另跑多路自审（D-210）。它额度用完没审成，先问负责人；说了「自行审查」也只管当次那几个 PR |

- 已经拍过板的不再问，先在 `DECISIONS.md` 按关键词搜。
- 跟负责人汇报用中文、说人话：先说结论，再说要对方做什么；没有就写明不用做什么。
- 给写手、运营加活的方案，先想有没有不加活的做法。

## 2. 公开的仓里不写什么

truth-vault、autowriter、dsh-bywood 是公开的，**代码、测试、文档、提交信息、PR、评论、Actions 日志都算**。另外三个仓是私有的，也照这份单子写。

- 客户品牌名、竞品名、团队成员的名字和昵称、写手编号。提到人只写岗位，提到项目只写代号，处方药项目只写 `LKN_phase1`。
- 客户的帖子和评论原文、稿子正文、客户规则原文。测试用编出来的例子。
- 飞书表的 `app_token`、`table_id`、链接、`record_id`、笔记编号、完整的 UUID。
- 钱的绝对数和账户余额。
- 任何密钥的值。只能提名字；也不要在对话里向人要密钥，请对方自己填到平台的变量里。
- 看板的查看链接、Vercel 的分享令牌。

提交和 PR 的标题、正文、代码注释里不写模型名，署名那几行除外。

## 3. 从改到上线

命令里 `<O>/<R>` 是仓库，`<N>` 是 PR 号。云端会话里只有 `gh api` 能用，`gh pr` 会被拦。

1. **改。** 从默认分支拉新分支。只跑受影响的测试；最后一次改完再跑一遍全量（第 5 节）。推之前扫一遍第 2 节那张单子。
2. **开草稿 PR**，等 CI 绿。评论 `@codex review`。
3. **处理意见。** 修完推上去，在那条对话里回一句怎么修的，再关掉：
   - 回：`gh api repos/<O>/<R>/pulls/<N>/comments/<评论id>/replies -F body=@回复.md`
   - 关：`gh api -X POST repos/<O>/<R>/pulls/<N>/ccr/comments/<评论id>/resolve`
   - Codex 一次常常只报一两条。同一类问题自己先在整个 PR 里扫一遍，一起修。
4. **转成可审**：`gh api -X POST repos/<O>/<R>/pulls/<N>/ccr/ready_for_review`。Codex 会再审一次，等它审完。
5. **过闸**：在 truth-vault 的克隆里 `python3 scripts/codex_gate.py <O>/<R> <N>`，要看到 `PASS`，`WAIT` 不算过。
6. **合之前再看一眼**：没有没关的对话、没有在跑的 Actions、默认分支没变、现在不在第 4 节的避开时间里。
7. **合并**，一定要给提交说明：
   `gh api -X PUT repos/<O>/<R>/pulls/<N>/merge -f merge_method=squash -f sha=<head> -f commit_title='… (#N)' -F commit_message=@说明.txt`
   dsh-bywood 例外，用普通合并，因为插件索引指着具体的提交。
8. **核上线。** Railway 那次部署是 `SUCCESS`；写作台看 `/health` 的 `build.commit`；linkcheck 看面板的 `/healthz` 和合并后第一趟巡查的 `run_end`，`exit_code` 是 0。
9. **记台账**（都在 truth-vault）：
   - 拍了板的进 `DECISIONS.md`，只追加，号接着最后一条往下编。
   - 没做完的进 `OPEN-ITEMS.md`，做完的挪到「已关」。
   - 改到哪个岗位看到的东西或要做的事，在 `TEAM-UPDATES.md` 加一行，先写「待同步」。
   - 改了现在算数的规矩，改 `HANDOFF.md`「现行裁定」。
   - 加减了服务、仓库、定时任务，改 `docs/system-overview.md`。

不 force-push，不改写别人分支的历史，不跳过或停用测试来换绿。做到一半的记录要进库，会话的草稿目录会被清掉。

## 4. 合并会不会重启线上，什么时候别合

合进默认分支，Railway 就自动部署。**整个 PR 只动了「不会重启」那一列时例外。**

| 仓库 | 只动这些不会重启 | 容易看漏的 | 别在这时候合（北京时间） |
|---|---|---|---|
| truth-vault | `docs/`、`data-analysis/`、`dashboard/`、`.github/`，和根目录现有的 10 份 `.md` | 根目录新加文件会部署；`scripts/`、`librarian/`、`worker/` 里的 README 也会 | 20:47 到次日 00:47；特征标注在排队或在跑时 |
| autowriter | `docs/`、`tests/`、`.github/`、`scripts/`、`migrations/`、`README.md`、`HANDOFF.md` | `AGENTS.md`、`CLAUDE.md`、`skills/`、`clients/`、`deskcore/` 里的任何文件都会重启写作台，**打断正在写稿的人** | 0、8、16 点前后；尽量挑没人写稿的空当，但不用专门等到晚上（D-202） |
| JevforCoentent | `docs/`、`tests/`、`.github/`、`scripts/`、`fixtures/`、`migrations/`、`README.md`、`HANDOFF.md` | 重启那一会儿判稿出不了分 | 0、8、16 点前后 |
| linkcheck | `docs/`、`tests/`、`tools/`、`.github/`、`.claude/`、`README.md`、`.env.example` | **`HANDOFF.md` 会重启**面板和巡查 | 0、8、16 点前后 |
| sanshengliubu | `docs/`、`tests/`、`.github/`、`scripts/`、`README.md`、`HANDOFF.md` | 重启会让正在整理的背景卡从头再来，合之前看一眼日志 | 有卡在整理时 |
| dsh-bywood | 没有服务，不重启 | 写手要自己更新插件才会变 | 随时 |

- 纯文档的改动，不值得为它重启服务。会触发部署的那种，攒到下次有代码的 PR 一起上。
- 上表是 Railway 服务设置的抄本，2026-12-31 对过线上。设置只在 Railway 上改；改完跟着改各仓的 `docs/railway-service-settings.json`，测试会对。`autowriter` 的晚间对账服务没有设排除，每次合并都会重新部署，不影响写手。
- truth-vault 的看板在 Vercel 上，改 `dashboard/` 会部署看板。
- 查特征标注在不在跑：
  `gh api "repos/TangVarie/truth-vault/actions/workflows/features-sync.yml/runs?per_page=5" --jq '.workflow_runs[]|[.event,.display_title,.status,.created_at]|@tsv'`
  今天带「(nightly)」的那一趟 `completed`，而且没有一趟是 `queued` 或 `in_progress`，就可以合。

## 5. 怎么跑测试

都离线跑，不需要密钥，不花钱。各仓 CI 用的 Python 版本不一样，用错了会假红一片。

| 仓库 | Python | 装 | 跑 |
|---|---|---|---|
| truth-vault | 3.11 | `pip install -r scripts/requirements.lock pyyaml fastapi starlette uvicorn` | `python scripts/ci_local.py <克隆路径>`；单项直接跑 `scripts/check_*.py`。碰了 `schemas/` 还要一个临时的 Postgres 16，库名必须是 `tv_ci`，照 `ci.yml` 的 `sql` 任务跑 |
| truth-vault 看板 | Node 22 | 在 `dashboard/` 里 `npm ci` | `npm run typecheck && npm run test:check && npm run test:routes` |
| autowriter | 3.12 | `pip install -r requirements.lock -r requirements-dev.txt -r deskcore/requirements.txt httpx` | `python -m pytest -q`；动了写手协议再跑 `python -m deskcore.cli sync-skill --check` |
| JevforCoentent | 3.11 | `pip install -r requirements.txt pytest` | `sha256sum -c banks/vendor/SHA256SUMS && python -m pytest -q` |
| linkcheck | 3.11 | 不用装 | `python3 -m unittest discover -s tests -t .` |
| sanshengliubu | 3.13 | `pip install -r requirements.txt "pytest>=8,<10"` | `python -m pytest -q` |
| dsh-bywood | Node | 不用装 | `npm run check && npm test` |

**会花钱的命令**，跑之前要负责人点头：linkcheck 的 `sweep`、`queue`、`row`、`search-trial`（带 `--dry-run` 的不花）；Jev 不带 `--dry-run` 的 `scripts/external_corpus.py` 和几个评测任务；truth-vault 里会调模型的手动任务；任何让 sanshengliubu 重新整理背景卡或知识的操作。

## 6. 动数据库

- 默认只读。会话里的 Supabase 工具只用来 SELECT。
- 要写就写成一份 SQL 文件进库：能重复执行，尽量只加不删。先在本地重放两遍，过 Codex，负责人点头，生产只跑一次，再只读核对，每一步记台账。
- 改数据之前先建备份表，备份表不删（D-136），登记在 [backup-registry.md](backup-registry.md)。
- 代码要在「SQL 还没跑」的库上也能跑：缺表缺列就跳过、报一行。不加必填的环境变量（D-153）。
- 不伪造人工标注；机器给的参考答案不能标成人工的。
- 表结构的文件：truth-vault 在 `schemas/`，autowriter 在 `migrations/`，哪份跑没跑看各自目录的说明。Jev 往 `truth_vault` 里建的几张表，SQL 在它自己的 `migrations/`。

## 7. 接手要拿到的权限

找负责人开通。没有的那项，对应的事就做不了，别绕。

| 权限 | 用来 |
|---|---|
| GitHub：`TangVarie` 名下六个仓库 | 改代码、看自动任务的日志 |
| Railway：三个项目（第 4 节那几个服务） | 看部署和日志、改服务设置 |
| Supabase：数据飞轮那个项目 | 只读查数，跑迁移 |
| Vercel：看板 | 看部署 |
| 飞书：各项目的表，和应用后台 | 看原始数据，给应用加权限 |
| 工作台网页的口令、写作台的个人钥匙 | 自己走一遍流程 |

密钥一共有哪些、放在哪几处，见 [RISKS.md](../RISKS.md) R-032；开服务和配变量的步骤，看 linkcheck `docs/Railway上线手册.md` 和 autowriter `docs/deskcore-runbook.md`。
