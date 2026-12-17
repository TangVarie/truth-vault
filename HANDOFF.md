# truth-vault 交接（2026-12-09 起）

> **先读 [docs/handoff-2026-12-09-four-repos.md](docs/handoff-2026-12-09-four-repos.md)**：四个库、两个会话的分工、每件事做到哪、等 owner 的、排了日子的都在那份里。这一页只写 TV 自己的。
> 以前这里一层层叠的交接（10-15 到 12-08）原样挪到了 [docs/history/HANDOFF-tv-2026-10-15-to-12-08.md](docs/history/HANDOFF-tv-2026-10-15-to-12-08.md)，只当历史看。

## 12-17 ROC1.0 审查修复（D-234，最新）

- 扶摇ROC系统 v1.0 发版前的多代理审查，本仓的修复在分支 `roc10-fixes`（基线 `446d032`）。**逐条理由、代价和回退写在 `DECISIONS.md` D-234**，这里只列改了已写进文档的五项：
  - `FLYWHEEL_WARM_ON_CURATE` 默认关（推翻 D-232 的默认开）；要策展收尾预热设 `=1`。定时预热只走 daily-sync 那一步（D-233）。
  - `POST /librarian/warm` 撤了；手动预热用 `PYTHONPATH=.. python -m librarian.cli warm-active --days 30`。
  - 预热碰到新卡还没答完、结果进不了缓存的项目回 `skipped_unanswered`，不调模型、不写缓存（新卡多的晚上大多会跳过，等卡答完的下一趟再预热）；daily-sync 预热那一步多打 `skipped` / `cached` / `statuses`。
  - mapping 的 `sync_interval` 只认 `daily` / `on_demand`，别的值加载就红；不写照旧每晚跑。
  - 通道 1 推送脚本真跑要加 `--i-know-channel1-is-retired`，否则退出码 2、不连库；`--dry-run` 照旧。
- 其余（夜跑 workflow 只读权限与 502 / 409 处理、公开日志回显过滤、同步引擎重试、看板修复与删死代码、CI 整目录编译与 dashboard job、守卫不再按行首核台账）见 D-234 第 3 条。0 数据库迁移、0 新依赖、0 新的必配环境变量；W-62 仍冻结至 2027-02-08。
- 合并后要看：下一趟合格夜跑 daily-sync 预热那一步的 `skipped` / `cached` 计数；essence / 策展失败时公开日志只剩认得的行和异常类名，逐篇原因本地重跑或查库。

## 12-16 D-233 工作台第三轮与 D-232 巡检工作流

- **A3 工作流补齐（本仓）**：`.github/workflows/daily-sync.yml` 在 `id: curate_sync` 完整步骤之后、内容层补填之前插入单个 D-233 预热步骤（仅 `TV_SCHEDULED_RUN=true`、前置策展成功、密钥就绪且非 dry_run / skip_essence / 单项目时执行 `PYTHONPATH=.. python -m librarian.cli warm-active --days 30`，`continue-on-error`，失败只打固定 warning，日志只含四个计数）；`.github/workflows/ci.yml` 在 `jobs.python.steps` 的 `check_title_match_readiness.py --selftest` 之后插入 `python recompute_first_image_title_match.py --selftest`（失败会使 CI 失败，不跑 `--apply`）。包内 `qa/check_workflows.py`（位置 / 唯一性 / bash -n / 五种替身输出）通过，`scripts/check_system_map.py` 8/8 通过。
- **其余两仓**：`linkcheck` D-233 U1～U7（监控计数与付费边界、运营日程/上传续传、数据/素人筛选、策略矩阵、全站平面视觉与字体）；`autowriter` D-233 U8（规定页治理摘要全量计数与暂无法核验、个人卡主题变量）；详见 DECISIONS D-233。`JevforCoentent` 无改动。
- **生产 A1/A2**：本机没有受控生产环境凭据 / 服务访问，未执行 autowriter 三项只读查询与 librarian 预热前后核对（不推断授权、不触发付费预热）；需运维在已授权环境按执行单第 08 节补跑并记录。
- **合并与上线核对**：`truth-vault#433` → 合并 `2e1cc2d`（Codex clean；PR CI 与合并后 CI / First image sync 成功；`/health ok=true`）；`autowriter#225` → 合并 `03b6ec9`（Codex clean；PR 与合并后 CI 成功；`/health` 核对 `build.commit=03b6ec939b01`、`protocol_version=00ff79b30fcc`、`ops_context.in_brief=true`）；`linkcheck#189` → 合并 `8206ec1`（Codex 三轮 10 条 P2 全部修复并 resolved，最终 clean；Linux CI success；Railway 部署与下一次定时任务待核验）。详见 `DECISIONS.md` D-233 第 6 条。
- 0 数据库迁移、0 新依赖、协议 `00ff79b30fcc` 不变；W-62 仍冻结至 2027-02-08。

## 12-15 馆员基线缓存预热与首图口径对齐（D-232）

- **D-232 W1（truth-vault 侧）**：`librarian/core.py` 新增 `build_warm_brief` / `active_mapped_projects` / `warm_active_projects`：读取近 30 天有真实成稿批（排除 `params.source == "ingest"`）的已映射项目，按空 delta、规律臂 `explore=False` 串行跑一遍馆员选卡并写入 `truth_vault.flywheel_librarian_cache`；命中热缓存直接返回。新增内部鉴权端点 `POST /librarian/warm`（可选 body `{"days": 30, "model": "..."}`，只回计数与固定状态词）（**12-17 撤，D-234**：没有调用方，却能拿写作台那把钥匙同步触发 N 次付费选卡、还能自选模型；预热以 D-233 的夜跑为唯一定时入口，同一条 CLI 手动可跑）及 `python -m librarian.cli warm-active --days 30`（**12-17 补，D-234**：新卡还没答完、结果进不了缓存的项目不再调模型，记 `skipped`；命中已有缓存记 `cached`；预热写缓存不再带 `last_hit_at` 和 `select_ms`，同一个键上真实借阅的时间戳留着；测试在 `check_librarian_shortlist.py` §14）；`scripts/curate_flywheel_lessons.py` 整库手动真跑收尾带一次预热（`FLYWHEEL_WARM_ON_CURATE=0` 可关）（**12-17 改成默认关，D-234**：不带 `--project` 的重策展（recurate-lessons 的循环、worker `/curate`）每一轮都换掉整架的缓存键，收尾预热付的钱下一轮就作废；要预热设 `FLYWHEEL_WARM_ON_CURATE=1`，定时预热只走 daily-sync 那一步）。夜跑 `daily-sync.yml` 在策展循环收尾的非 dry-run 步骤待有 `workflow` 权限的提交补入（当前 token 无 workflow scope，本批未改 workflow 文件，补入命令为 `PYTHONPATH=.. python -m librarian.cli warm-active --days 30`，失败只 warning）。本批 0 SQL 迁移、0 新依赖、不改 `surfaced_questions`，严守 W-62 冻结至 2027-02-08。
- **首图标题重算口径更正**：合并 `truth-vault#428` 后已在线上执行 `scripts/recompute_first_image_title_match.py --apply`（修复 `101 / 103` 行，有效带字样本 `72 / 150`）；下方 D-229 条目里的「未执行 `--apply`」是本机 dry-run 当时的历史记录，线上已按上述结果生效。

## 12-15 面板第四批与首图标题修复（D-229）

- **U6 首图标题漏取修复**：`scripts/first_image_pass.py` 新增 `resolve_note_title(project_id, title_col, raw_content, mode_cache=...)`，按 mapping 的 `title_extraction` 走 `feature_bank.split_title_body`（21/22 个项目为 `markers`，`notes.title` 恒为 NULL）；`SupabaseStore.candidates()` 对 `title` 为空的候选帖按 `<=100` 个 note_id 分批只读查询 `truth_vault.notes` 原地补标题；`schemas/notes_v1_28_first_image.sql` 函数签名不改；`check_first_image_pass.py` 守卫改为只允许这一处只读 `notes` 查询并新增 §12 测试。
- **0 元历史重算脚本**：新增 `scripts/recompute_first_image_title_match.py`（`--selftest` / `--dry-run` / `--apply`），只用已落库的 `img_main_text` + `notes.raw_content` 重算 `fi-v0.3` `img_text_matches_title` 的 `no_title` 行；`--apply` 仅按主键更新 `answer` 并清空 `invalid_reason`，仍缺标题保持不动，其余题不碰，`surfaced_questions` 一字不动（严守 W-62 冻结至 2027-02-08）；终端只打印汇总计数，不打印标题 / 封面文字 / raw_content。（CI 工作流步骤待有 workflow 权限的提交补入）。
- 其余 U1～U5（`linkcheck` 全宽层级 + 触感动效 + View Transitions）与 U7（`autowriter` `export-audit` 只读分诊增强）见 `DECISIONS.md` D-229；本批 0 SQL 迁移、0 模型调用、0 飞书下载、0 新依赖；`JevforCoentent` 未改；新号从 **D-230** 起。
- 验证：`python scripts/check_title_match_readiness.py --selftest` PASS、`python scripts/recompute_first_image_title_match.py --selftest` PASS、`python scripts/check_first_image_pass.py` 12 节全过（本机 venv）。生产库合并 `truth-vault#428` 后已执行 `recompute_first_image_title_match.py --apply`：扫描 `no_title=103`、修复 `101 / 103` 行，有效带字样本 `72 / 150`（本机 dry-run 记录为合并前历史留档）。

## 12-15 前端质感升级第三批（D-228）

- **T1 公首页 `/`**：新增 `dashboard/components/PublicHomeInteractive.tsx`（客户端）：`PublicNavBusy` 对 `a[data-pub-navlink]` 主点击满 300ms 才锁宽 + 呼吸，4s / `pageshow` 复原；`BookSolveGrid` 4 张 WE SOLVE 大卡按现有动作标题 / 步骤生成 3 层书页微翻（点击 / 键盘 / `Escape`，reduced-motion 只动封面）；`RocScrollStack` 保留 R-O-C 字段与文案，3 卡 `sticky` + rAF 被动滚动驱动 `--roc-k` 缩放 / 遮罩（不劫持滚动），`max-height:559px` 或 reduced-motion 回退静态等距卡。`app/page.tsx` 与 `globals.css`：`!o.ok` 战绩置 `—` 并注「公开战绩快照同步中」；LINK 卡 `.pub-rise` 错峰 40ms；挂载 `PublicNavBusy` 与 `HoverTip`。
- **T2 对外看板 `/board`**：新增 `dashboard/components/BoardFrontScope.tsx`（客户端）：保持 12 列网格顺序 / SSR 视觉；Hero 默认 `totalImp`；战线 Pill / 分段条 / `s3` 卡可点击筛选，共享指示层滑移 240ms；选中战线 Hero 换 `cnNum(dImp)` 与备注 / 爆款副标题 +「返回全部战线」；Top hits 按 `project_id` 过滤最多 8 条并 25ms 错峰；空态用双色搜索图标砖 + 引导文案 + 幽灵复位按钮；`!o.ok` 显示静态「快照同步暂缓」、Top hits 空态写「公开样本同步中 · 稍后刷新查看」。`app/board/page.tsx` 数据驱动 props、周活跃 `data-tip`、`data-pub-navlink` 与 `PublicNavBusy`。
- **T3 `autowriter`**：新增纯模块 `ui_feedback.py`（toast 队列封顶 2 / 持久 notice 脱敏 / 30s 静默过期 undo），`app.py` 接入 `.aw-inline-note` / `.aw-undo-bar` 硬直角样式与认证后 / 片段 drain；自动学习回执（失败 warning + 重试 / 知道了）、迭代沉淀路由 / 失败告警、手动精修 `calib_ok` 标记、卡片可关闭提示、rerun 前 `st.success` 改排队 toast；`db.restore_negative_proposal` + 示例池撤销条 + 规则删除二次确认 + 记忆表更新失败持久提示；`memory.py` / `projects.py` 全部异常展示脱敏；新增 `tests/test_ui_feedback_triage.py`（状态机 / 假客户端 / AST 守卫）。
- 验证：`dashboard` `npm run typecheck`、`npm run build`、`npm run test:check`、`npm run test:routes`、`node scripts/check-public-wording.mjs --rendered` 过；`check_workbench.py`、`check_console_pulse.py`、`check_system_map.py`、`check_public_log.py` 过；`autowriter` `compileall`、`sync-skill --check`、`skillcheck` 过，新用例 + 生成 / 同步 / 交付页定向 184 项通过（`test_rules_page_edit.py` 2 项日志断言为未改 HEAD 可复现的本机 httpx2 日志名差异，交 CI 为准）。本批 0 数据库迁移、0 新增付费请求、0 新依赖；`protocol_version` 仍 `00ff79b30fcc`；`linkcheck` / `JevforCoentent` 未改；新号从 **D-229** 起。详见 DECISIONS D-228。

## 12-15 前端质感升级第二批（D-227）

- **S1 `truth-vault/dashboard/app/console`**：新增 `components/ConsoleNav.tsx`（仅 `/console`，不进工作台、不建 `loading.tsx`）：态势 / 挖掘 / 战线章节锚点共享胶囊指示层按 `translate3d + scaleX`（`260ms var(--ease-out-strong)`）滑移，`rAF` 节流 `scroll` / `resize` 按 120px 基准线判定当前章节；跨页链接（数据看板 / 工作台）点击满 300ms 仍未卸载才加 `.cn-busy` 呼吸并锁宽，4s / `pageshow` 复原。`/console` 在 `!o.ok` 时显示紧凑失败提示卡；`HitList` 与共振 / 效价矩阵空数组保留卡片骨架与 40×40 双色图标砖「当前窗口暂无足够标注样本」（12 列网格不塌陷）；共振矩阵加 `data-row` / `data-col` 与 `.mrow`，纯 CSS `:has()` 140ms 同步提亮对应行首 / 列首标签。端口脉搏锚点与工作台零客户端脚本未动。
- **S2 `linkcheck` 双色图标与五类语义空态**：`_ICON_PATHS` 19 枚（含新增 `lock` / `sync`）重写为 16 网格无 `<defs>` 纯 `<path>` 双色图标；`--icon-b` Token 补入浅 / 深色主题块，`#todoEmpty` 单独设青面填充、普通空态低透明中性填充；侧栏与主题按钮补克制的 `transform` 微动效。空态：`#todoEmpty` 保留青面与原文案，策略页清零改紧凑 `.empty.compact`；`/monitor` `#scopeEmpty` 改为 DOM 构造 `search` 图标 + 动态点名筛选 + 「清空筛选」按钮（`aria-live=polite`），`/data` 与 `/people` 带条件空结果用 `search` 图标 + 同面板「重置筛选条件」链接，列顺序筛选无匹配追加「清空筛选」按钮（`data-co=clear-filter`，不改 `#colOrderMatch` 文案）；`period_view` 未建表用 `table`、`search_daily_view` 未开日检用 `search`、`_first_read_empty(error)` 追加带 `sync` 图标的「刷新再试」按钮（`history.go(0)`），无权限 / 未接登记表用 `lock`。
- **S3 `linkcheck` 高频交互手感**：列顺序编辑器 `drag-ripple`（被拖行 `translateX(6px) scale(.95)`、`.col-order-line` 落点细线、两侧行按 `8*0.7^n` px 波纹避让与错峰延迟、松手 / 上下移 / `Alt+ArrowUp/Down` FLIP 落位并保持焦点、`Escape` 取消）；共享 `bwAgentLoader` 超椭圆五态 Canvas 加载器（`thinking n=4` / `working n=2/3` / `waiting n=2` / `done` / `error`，240 点 520ms 形变，纯不透明混色，无 Canvas / reduced-motion 安静退化）接入 `/ops` AI 草稿、`/ops` 上传提交、`/monitor` 每日汇报 AI 归纳；`makeDelayedFlag(300,500)` + 待办 `.seg` 乐观更新（失败 `row-shake` 回滚 + 原位重试，409 刷新工作台）+ 刷新 / 重试按钮 `sync` 图标 640ms/圈旋转（`window.bwSpin`）；`.seg` 共享滑移底衬、`showTab` 面板方向入场、`#rowDrawer` 切行方向承接。
- 新增 `tests/__init__.py` 的 `run_node_program`（临时 `.js` 文件执行 Node 脚本，避免长脚本命令行参数上限），并把现有长脚本单测切过去；`tests/test_site_nav.py` 主题图标断言改钉 16 网格 `viewBox`。本批 0 数据库迁移、0 新增付费请求、0 新依赖；`autowriter` / `JevforCoentent` 无改动；新号从 **D-228** 起。详见 DECISIONS D-227。

## 12-15 前端质感底座第一批（D-226）

- **F1 `truth-vault/dashboard`**：`globals.css` 统一动效曲线与时长 Token、`scrollbar-gutter:stable`、`:lang(zh)` 中西文自动留白 / 标点修剪、标题均衡换行与段落孤字抑制、`@supports (corner-shape:superellipse(1.25))` 渐进连续曲率，组件内散落硬编码曲线与裸 `transition` 全部换 Token；首页 / 看板 / 登录 / 座舱 / 工作台圆角归入 4px 网格（30→32、3→4、5/6→8、14→12、12→8），登录外卡 `rounded-[28px] p-6` 并预留固定提示槽；新增 `components/HoverTip.tsx`（仅挂 `/console` 与 `/board`，指针停驻 500ms / 相邻 400ms 内 0ms 换字 / 60ms 退场 / 16px 安全区与顶栏避让 / 24px 迟滞换侧，不改服务端 HTML）；工作台保持零客户端脚本，仅纯 CSS 同心圆角、纯 CSS 横向滚动阴影与数字等宽，端口脉搏四行锚点未动。
- **F2 `autowriter/deskcore/viewpage.py`**：交付页 `_CSS` 与规定页 `_RULES_CSS` / `_RULES_EDIT_CSS` 补动效 Token、排版开关、等宽数字、4px 网格同心圆角（徽标 6→4、按钮 / 输入 / `.say` 6→8）与 `prefers-reduced-motion` 降级；交付页复制按钮点击锁 `minWidth` 防抖（成功后不缩宽、失败长文案临时放开、1.8s 还原）；规定页 v4 结果横幅按语义加 `.result.ok` / `.result.err` 类（文案与 `<p>` 标签不变），对应更新渲染断言与 v3 快照哈希；规定页仍 0 脚本 / 0 内联 `style`，`protocol_version` 仍 `00ff79b30fcc`。
- **F3 `linkcheck`**：`panel_view.py` / `ops_view.py` 补 `scrollbar-gutter`、标题均衡换行、计数最小宽度（侧栏计数 / `#dueCost` / 分段按钮计数）、Tab 名称同字重防粗体挤动、成功状态条悬停 / 聚焦暂停淡出、`@supports` 连续曲率；`.tablewrap` 横滚边缘 24px 透明遮罩（`mask-image`，`test_design.py` 仅豁免遮罩渐变）+ `ResizeObserver` / 被动 `scroll` 更新 `data-fade`；忙碌按钮锁宽；`sayKeep` / `sayStandby` 缺局部容器时回退 `.top-status`；共享单实例 `#bwTip` 悬停提示（500ms 停驻 / 90ms 速度阈值 / 相邻 0ms / 60ms 退场 / 16px 安全区 + 56px 顶栏避让 / `Escape`、排除 `.todoPick`、不改服务端 `title`）；渐进确认层（高影响操作用限高吸顶底栏 `<dialog>`、单行删除用锚定 Popconfirm，主按钮直写动作动词，无 `HTMLDialogElement` 沙箱同步回退 `confirm()`）；抽屉关闭还焦点；`#opsToast` 错误态点击跳到出错槽位、再点一次收起。
- 本批 0 数据库迁移、0 新增付费请求、0 新增依赖；`JevforCoentent` 无改动；后续新号从 **D-227** 起。详见 DECISIONS D-226。

## 12-15 工作流缺口补齐（D-225）

- **P4 封面大字与标题差异题只读核验**：新增 `scripts/check_title_match_readiness.py`（`--selftest` 接入 `.github/workflows/ci.yml` python 作业与 py_compile 清单；`--db` 只读生产库、只输出项目代号与汇总计数、不打印 note_id / 标题原文），统计 `fi-v0.3` 下 `img_text_matches_title` 有效样本、三取值分布、`source_invalid` 占比与各项目 2×2；判据 `READY_AFTER_W62`（有效带字样本 ≥ 150、少数类 ≥ 15%、`source_invalid` < 15%）。**W-62 留出期至 2027-02-08，到期前不改 `surfaced_questions`。**
- **其余三仓同批落地**：`linkcheck` P1 数据大库曝光排序筛选 + 策略面板高曝光低评论卡片与页首提示；`linkcheck` P2 监控面板负面待办同屏项目背景；`autowriter` P3 本周方向并轨背景卡 + 个人层评论规则提醒 + 已配导出项目 next_step 提示 + 只读 `export-audit` CLI。详见 DECISIONS D-225。

## 12-15 四仓收口与待办落地（D-223）

- **可靠性分支与五项收口修补已全部落地并验绿**：
  - 合入 `#426`（`fffd7d6`）：`features-sync` 调用 `tv-worker` 遇 HTTP 5xx/502/503/504 或连接中断自动指数退避重试，4xx 配置错误仍快速失败。
  - **首图小修补（I-36 / I-37 / I-38）+ S-23**：`fi-v0.3` 题库将配对过线的 `img_text_has_number`、`img_text_kind` 放回 `surfaced_questions`（恢复 7 道，`trial: paired_pass`），`cover_confirmed_projects` 设为 `BJS_phase1`、`BJS_phase2`、`SPX_phase1`、`TUGE_phase1`、`XIWU_phase2`，`excluded_projects` 移除 `RIO_phase1`、`TXQ_phase1`（仅留 `WTG_phase1`）；`scripts/requirements-first-image.txt` 钉死 `Pillow==13.0.0`。无需跑 SQL、不重问已答完的 `fi-v0.3` 帖，下一晚首图步骤同步镜像后自动生效。
  - **F-14 外部参考卡零成本二次补遮**：`librarian/external.py` 在借出前对同品类 `>= 2` 篇有效遮挡行出现的品牌 / 产品词做确定性二次补遮（配母婴俗称 / 平台 / 赛事 / 套装通用词停用表），`MASK_RULES` 升至 `m2`；`scripts/mask_external_names.py` 提示词补入「产品系列名和昵称也要遮」（只管新帖，0 元）。
  - **G-26 投流视图补列幂等 SQL**：新增 `schemas/notes_v1_42_paid_boost_g26_columns.sql`（附 `scripts/check_paid_boost_v1_42.sql`），在 `v_paid_boost_events` 与 `v_paid_boost_evidence` 末尾追加 `开投时间`、`开投时评论`，严守 G5 金额两列不进任何 `.sql`。**部署后请 owner 在 Supabase SQL Editor 整份执行一次该文件**（0 元、可重跑）。
  - **W-66 读者评论拆分列映射声明**：`_template.yaml` 与 13 份含 `评论区明细` 的项目映射已声明 `读者评论拆分`、`本轮可见评论数`、`素人评论数`、`路人评论数`、`贴主评论数` 进 `raw_extra` 顶层，避免 `linkcheck` 回写新列后落 `_undeclared` 告警。
- **跨仓同步完成**：`autowriter`（合入 `#222` + 放开 12-09 前本团队存量老稿同团队替换与单查）、`linkcheck`（合入 `#185` + `W-66` 0 元首页拆分与默认关闭的多翻页预算闸）、`JevforCoentent`（合入 `#61` + vendor 校验与交接更新）均已完成收口。详见 [docs/handoff-2026-12-09-four-repos.md](docs/handoff-2026-12-09-four-repos.md)。

## 12-14 分支进度（已随 #422 / #425 合入）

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
2. `DECISIONS.md`（唯一的决定日志，只追加；最新 **D-229**（12-15 记入），下一个新号从 **D-230** 起）。
3. `docs/00-START-HERE.md`、`docs/29-lights-registry.md`（每盏灯谁看、红了谁管）、`docs/12-daily-sync-troubleshooting.md`。
4. owner 定的长期规矩：四库交接 §3 + [11-22 交接 §3](docs/handoff-2026-11-22-four-repos.md)。
5. [`TEAM-UPDATES.md`](TEAM-UPDATES.md)（12-10 起）：12-07 会议以后每个改到团队用法的改动、影响哪个岗位、要他们做什么、跟团队说了没有。**以后每合一个改了某个岗位看到的东西或要做的事的 PR，就在同一个 PR 或下一个台账 PR 里给它加一行**，「同步了没有」先写「待同步」，owner 说告诉团队了才改。
