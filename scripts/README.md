# truth-vault/scripts/

Truth Vault 飞轮的 6 个真实可跑 Python 脚本（+ `_common.py` 共享工具）。

## 概览

```
scripts/
├── _common.py                                          共享工具（client / mapping loader / pagination）
├── sync_feishu_notes_to_truth_vault.py                 飞书 → TV (periodic)
├── sync_comments_from_raw_extra.py                     comment 文本块 → truth_vault.comments (post-sync)
├── annotate_essence_pass.py                            Mode A essence/audience LLM 标注 (independent pass)
├── feature_bank.py                                     内容特征层纯逻辑 (问题库/切片/代码特征/提示词/校验; 不连库, docs/28)
├── annotate_feature_pass.py                            内容特征层抽取 pass (20 道模型题按组 + 8 代码特征 + 3 占位题 → note_feature_answers; D-070)
├── count_unannotated_features.py                       backfill-features / daily-sync 用: 项目还剩几篇没抽
├── sync_truth_vault_baokuan_to_autowriter_items.py     TV 爆款 → autowriter (已退役 D-038, 留着备查; 真跑会被拒绝, 见下)
├── extract_negative_examples_from_autowriter.py        autowriter 历史挖 negative (one-shot)
├── requirements.txt                                    依赖
├── .env.example                                        环境变量模板
└── README.md                                           本文件
```

## 数据流图

```
飞书多维表格 ──[1]──► truth_vault.notes ──[2]──► public.reference_samples
                            │     ▲              (sanshengliubu / vibe_rewriter)
                            │     │
                            │   [5,6] enrichment
                            │     │
                            │     └─ truth_vault.comments / essence/audience fields
                            │
                            └──[3]──► autowriter.items
                                      (example_label='positive')

[1] sync_feishu_notes_to_truth_vault.py          每日 cron
[2] 通道 1 (往三生六部推爆帖) 已退役: D-217 停推, D-276 删了脚本; 图上 [2] 这条线现在是空的, 表里已有的不删
[3] sync_truth_vault_baokuan_to_autowriter_items.py 已退役 (D-038): 通道 2 改成馆员 pull (docs/14 / docs/15), 夜跑里没有这一步;
    图上 [3] 这条线现在是空的。脚本留着备查, 不带 --dry-run 直接跑会被拒绝 (D-154)
[5] sync_comments_from_raw_extra.py               [1] 跑完后跑 (落 comments 表)
[6] annotate_essence_pass.py                      独立 LLM pass, D-028 不在 [1] 内

(单独的反向通道)
autowriter 历史 items ──[4]──► autowriter.items.example_label_proposal
                              (待人工 review → example_label='negative')

[4] extract_negative_examples_from_autowriter.py  一次性, NUC pilot 期间跑
```

注意 [5] 和 [6] 的顺序很重要：
- [6] 必须在 [1] 之后单独跑（D-028 要求 LLM 标注绝不和 tier 抽取共进程）。
- [5] 可以在 [1] 之后随时跑，但晚于 [6] 会让 ssll 拿到带 essence 标注但
  无 comments 的 reference pack（vibe_rewriter 的评论证据缺失但 essence
  分析正确）；如果 [5] 先跑则反过来。两者交错并不冲突。

## 安装

```bash
cd truth-vault/scripts
python3 -m venv venv && source venv/bin/activate
# 用 .lock 装 (生产 / CI 标准)
pip install -r requirements.lock
# 或 .txt 装 (本地快速尝试; 会拿到最新 minor 版本可能有意外)
# pip install -r requirements.txt
cp .env.example .env
# 编辑 .env 填入真实凭证
```

### 更新依赖锁文件

加新 dep 或 bump 版本时:
```bash
# 在 scripts/ 目录:
pip install pip-tools
pip-compile requirements.txt -o requirements.lock --quiet
# 检查 diff 后 commit
```
CI 和 daily-sync workflow 都优先读 `.lock`; `.txt` 仅作为 "high-level intent"
和 lockfile 缺失时的回退.

## 运行（按顺序）

### 第一次部署（Sprint 0 工程实施）

```bash
# Step 0 · 必做前置 migrations (跑 sync 之前必须应用，否则 preflight 会 400):
#   - schemas/notes_v1_2.sql                          → 建 truth_vault schema
#   - schemas/notes_v1_3_reference_tier.sql           → tier 加「参考」+ supersede 注入/飞轮视图
#   - schemas/notes_v1_2_tier_discrepancy_view.sql    → tier 矛盾复核视图 (v1.12 会把它重定义成评论数口径)
#   - schemas/notes_v1_4_flywheel_lesson_cards.sql    → 飞轮策展库 (经验卡表 + v_flywheel_lesson_cards 视图)
#   - schemas/notes_v1_5_librarian_cache.sql          → 馆员结果缓存表 (pull / D-038)
#   - schemas/notes_v1_6_sync_status_pending_fix.sql  → v_flywheel_sync_status 的 pending_* 对齐 (视图)
#   - schemas/notes_v1_7_surface_three_tier_decay.sql → 注入视图 surface 三级时间衰减 (视图, D-009)
#   - schemas/notes_v1_9_last_seen_reconcile.sql      → notes 加 last_seen_at / last_seen_run_id
#         ⚠️ **这一条是硬前置, 不是可选**: sync 脚本每次完整同步都会在 note
#            upsert 里带上这两列。没跑它的库上, **每一条 note 的 upsert 都会
#            失败**(column does not exist), 而不是降级。空库上实测:
#              跑到 v1_5 为止 → INSERT ... last_seen_at → column 不存在
#              补上 v1_9      → 通过
#            v1_6 / v1_7 / v1_8 是**只改视图**的, 漏了只是视图旧, 不挡写入;
#            v1_9 是唯一动 notes 表结构的。(codex review COR-011)
#   - schemas/notes_v1_10_era_clear_and_decay_clamp.sql → era 清空 + 未来日期衰减夹取 (审计 COR-024, CREATE OR REPLACE)
#   - schemas/notes_v1_11_evaluator_provenance.sql    → prepublish_evaluations 加 unverified 类型 + 唯一索引覆盖同步三类 + 回填评价身份 (TV-01 / D-061)
#   - schemas/notes_v1_12_comment_tier.sql            → notes 加 comments_count(判爆依据, preflight 必查) + tier CHECK 加「评估中」
#         + 首次升级时把旧的互动量推断退回未推断 + 清空 projects.tier_thresholds + v_tier_discrepancy 改评论数口径 (D-062)
#   - schemas/notes_v1_14_shelf_ticket_gate.sql       → 书架 v_flywheel_lesson_cards 挡「铺评工单」爆/大爆 (D-060 route → 书架; 视图, 必须在 v1_10 之后)
#   - schemas/notes_v1_15_l2_labels.sql               → L2 正负例口径的唯一住处 v_l2_labels (+ v_l2_labels_v1 对照; 视图, D-067)
#   - schemas/notes_v1_16_librarian_select_ms.sql     → 馆员缓存行记「这次选卡跑了多久」(定借阅超时用, 别再拍脑袋; D-074)
#   - schemas/notes_v1_13_content_features.sql       → 内容特征层三表 (note_feature_answers / feature_validation / content_scores) + v_feature_contrast (读 v_l2_labels, 必须在 v1_15 之后; D-065 / D-070)
#   - schemas/notes_v1_17_judge_subjects.sql         → 判定账本 subject_type 加 comment / ssll_sample / external_note + prob 统一为「所选答案的概率」
#         (改的是 v1_13 建的表, 必须在 v1_13 之后 —— 不是 v1_16 之后; judge 仓提供; D-085)
#   - schemas/notes_v1_18_external_notes.sql         → 外部笔记表 external_notes (TikHub) + 参考分布视图 v_external_reference (必须在 v1_17 之后; D-085)
#   - schemas/notes_v1_19_sync_status_stale_gated.sql → v_flywheel_sync_status: pending 排铺评工单 + 新列 gated_ssll_sync / stale_in_ssll (视图, 链尾; D-087)
#   - schemas/notes_v1_20_human_via_agent.sql        → prepublish_evaluations.evaluator_type 加 human_via_agent (模型替用户记的决定, 不当人审真值) + 唯一索引谓词扩到四类 (D-102)
#   - schemas/notes_v1_21_vanished_notes.sql         → 视图 v_notes_vanished: 盖过 last_seen 戳、但本项目最近一次完整同步没见到的篇 (飞书已删); 新策展 / 通道 1 / 闸二取数按它排除 (在 v1_9 之后; D-103)
#   - schemas/notes_v1_22_paid_boost_evidence.sql    → 投流证据链: 6 个函数 + 5 个视图 (v_paid_marker_elements / v_paid_boost_events / _quarantine / _readings / _evidence),
#         只读 notes.raw_extra 白名单列和 audit_log, 不建表、不写库、sync 不依赖它 (漏了只是看不到证据链) (在 v1_9 / v1_12 / v1_21 之后; D-133)
#   - schemas/notes_v1_23_content_sha.sql            → 正文指纹: 函数 tv_content_sha + 生成列 notes.content_sha + notes.essence_content_sha, 从 audit_log 回填
#         essence 标注那一刻的指纹 (只有 essence 之后正文真改过的篇过期, 11-02 预演 508 篇); 夜跑 essence 先标没标过的再重标过期的,
#         夜跑策展分两遍: 先每个项目策展新卡, 再拿剩下的预算重策展 essence 比卡新的 (--daily-pass new / stale)。
#         代码宽容: 没跑之前照旧 (essence 只标没标过的、策展只策展新卡), 打一行 warning (D-137, 外部审计 11-02 F02)
#   - schemas/notes_v1_24_external_masks_content_layer.sql → 外部帖遮挡词表 external_note_masks (外键到 external_notes, 级联删) +
#         notes.content_layer (P 产品贴 / T 流量贴 / Q 提问贴 / J 精品贴, CHECK)。daily 项目由 feishu 同步每晚整行重写时填,
#         on_demand 项目由 backfill_content_layer.py 只往空里填; 遮挡词由 mask_external_names.py 夜跑列。
#         代码宽容: 没跑之前外部卡只给结构、sync 不写内容层, 别的照旧 (在 v1_18 之后; D-140)
#   - schemas/notes_v1_25_sync_runs.sql → 整轮扫描账本 (note_sync_runs / note_sync_presence) + 两个函数, 并把 v_notes_vanished
#         换成按「本项目最近一次已完成的整轮扫描」算: 飞书回 0 行也算一轮, 没写全 / 带 --limit 的不算, 并发按开跑先后排。
#         老篇保留原来的 last_seen 时间。代码宽容: 没跑之前 sync 喊一次 warning、照老办法按 last_seen 戳对账,
#         Done 行 scan_completed=0 (在 v1_21 之后; 跑过它就别再跑 v1_21; D-153)
#   - schemas/notes_v1_26_feature_failure_recovery.sql → 特征恢复队列 feature_annotation_failures + 三个函数: 模型题整篇零有效
#         不落完成标记、最多自动重抽 3 次 (约 20 / 44 小时后), 新的 NULL 不盖旧的有效答案; 会把历史上整篇全 NULL 的篇排进队列
#         (之后几晚各重抽一次, 要花模型钱)。代码宽容: 没跑之前 worker 喊一次 warning、照老办法抽 (在 v1_13 / v1_17 之后; D-153)。
#         两份都可重跑。先合并代码, 之后什么时候跑都行; v1_26 在合并之前跑也可以, v1_25 不要在合并之前跑
#         (不报错也不红, 但合并之前的代码不记新的一轮, 删帖名单从跑的那一刻起不再更新, 直到合并后跑完一趟完整同步)。
#         详见 docs/audit-fixes-2026-11-14.md。
#   - schemas/notes_v1_27_reader_comments_observations.sql → comments 加三列可空的 source / is_truncated / observed_at (读者评论和运营贴的
#         评论分得开: source 为空 = 运营贴的, linkcheck_digest / linkcheck_records = 巡查工具看到的评论区第一页) + 视图
#         v_note_observations (每篇每个北京日、指标变了的那些天, 从 audit_log 读; 评论数带量到的时刻) + metric_snapshots 的注释
#         (collected_at / window_label 不是观测时刻)。代码宽容: 没跑之前 sync_comments_from_raw_extra.py 只解析随贴评论、
#         带快照的项目喊一次 warning。可重跑 (D-155; 夹具 check_reader_comments_observations.sql /
#         check_reader_comments.py)。owner 11-16 跑了; 写作台的评论工具 aw#162 起只读 source 为空的行 (W-59 11-23 关)。
#   - schemas/notes_v1_28_first_image.sql → 首图特征 (I-29, D-158): 表 note_first_image (每篇做过的帖一行: 哪一列、第一个附件的指纹、
#         结果、重试) + 表 first_image_bank_state (题库三张名单的镜像, 一行) + 三个函数 (该做哪些帖 / 一张图的结果一次写完 /
#         同步名单) + 视图 v_note_first_image_source (取列规则) 和 v_first_image_features (给下游读的那一面)。全是加法。
#         不是同步的前置: 没跑之前每晚的首图步骤 (first-image-sync.yml) 打一行说明就结束、不花钱, 别的夜跑不受影响;
#         跑了之后下一晚开始做 (每晚最多 40 张图、约 1 元)。可重跑, 先合代码还是先跑都行 (在 v1_4 / v1_13 / v1_25 之后;
#         docs/34-first-image-pass.md; 夹具 check_first_image_pg.py)。
#   - schemas/notes_v1_29_content_scores_input_sha.sql → content_scores 加可空的 input_sha: 闸三每打一条分记下那篇当时的
#         essence_content_sha (打分用的标签来自哪份正文; AU-F02b ②, D-137)。全是加法, 已有的分不回填、不重打。
#         不是同步的前置: 没跑之前 gate3_score.py 写库报没有这一列时喊一次 warning、去掉这一列重写, 照旧打分。
#         可重跑, 先合代码还是先跑都行; 跑完对照 verify #108。
#   - schemas/notes_v1_32_paid_boost_effect_increment.sql → 视图 v_paid_boost_events 的 ops_effect_metric_flag 改成 increment
#         (「维护效果」= 投流后的曝光增量, 11-02 口径; G-15)。只重建这一个视图, 在 v1_22 之后; 重跑 v1_22 之后要再跑它。
#         不是同步的前置 (夹具 check_paid_boost_v1_32.sql)。
#   - schemas/notes_v1_34_shelf_account_prior.sql → 书架排序的账号项换成收缩后的账号先验 (G-06): 只重建 v_flywheel_lesson_cards,
#         v1_14 的列不变, 末尾加 account_prior / account_prior_n。不是同步的前置 (没跑之前书架照旧排)。要在 v1_14、v1_15 之后;
#         可重跑; 跑完看文件最后一个 SELECT (夹具 check_shelf_account_prior.sql)。生产上的视图列不是 v1_14 的样子就报错停下。
#         什么时候跑 (D-180): 写手收工后; 避开北京 20:47–00:47; 和 G-24 的批准层 v4 (PR-2 合并) 至少错开 3 天。
#   - schemas/notes_v1_35_l2_outcomes.sql → 新视图 v_l2_outcomes (W-64 ①): 不含我方铺评的学习结果 (阅读过本项目中位数) 和
#         y_hit 并排。只加视图, 不动表, 不改任何默认。不是同步的前置。要在 v1_15、v1_22、v1_27 之后; 可重跑 (夹具 check_l2_outcomes.sql)。
#   - schemas/notes_v1_37_blue_word_hits.sql → 新视图 v_blue_word_hits / v_blue_word_hits_weekly (D-169 ⑤): 从「蓝词来源」拆出每个蓝词
#         第一次被巡查找到的时刻 (北京时间)、那时发了几天、那时的档, 和每个项目每周新找到的篇数。只加视图, 不动表, 不是同步的前置,
#         只给 service_role (蓝词里可能有竞品名)。只依赖 notes; 可重跑 (夹具 check_blue_word_hits.sql); 跑完对照 verify #114 / #115。
#   - schemas/notes_v1_38_commenter_network.sql → 新视图 v_commenter_network (I-41): 素人编号 → 本项目发帖号, 只在同一项目里对;
#         只加视图, 不动表, 不是同步的前置, 只给 service_role (带账号编号)。要在 v1_36 之后; 可重跑 (夹具 check_commenter_network.sql);
#         跑完对照 verify #116。
#   - schemas/notes_v1_41_feishu_sources.sql → 新表的飞书坐标存库 (W-69): 表 truth_vault.feishu_sources, 一个项目一张飞书表一行;
#         mapping 写 sync_config.coords: db 的项目从这里取, 老的 19 份不读它。RLS 开、service_role 只读、anon / authenticated 没有,
#         文件末尾自己核。不是同步的前置 (没跑时 coords: db 的项目打一行、按没接入跳过)。可重跑。坐标由 owner 用本地 SQL 填, 不进仓库。
#   - schemas/notes_v1_42_paid_boost_g26_columns.sql → 投流视图补入 G-26「开投时间」「开投时评论」(D-223): 原有列顺序和类型不变,
#         末尾追加两列并把填了有效开投时间 (排除投流结果=没投上) 的新单纳入事件; 金额两列不进视图。不是同步的前置; 在 v1_22 / v1_32 之后跑, 可重跑 (夹具 check_paid_boost_v1_42.sql)。
#   - schemas/notes_v1_43_paid_boost_multi_select.sql → 投流视图读多选的投流列, 一篇投几次算几次 (D-247): 「开投时间」每个日子一次,
#         「开投时评论」按日子 / 先后配对、配不上就 NULL, 「投流结果」只有「没投上」才不算; 两张视图列不变, 金额两列不进。
#         在 v1_22 / v1_32 / v1_42 之后跑, 取代 v1_42 的视图定义 (之后别单独重跑 v1_42); 可重跑 (夹具 check_paid_boost_v1_43.sql)。
#   - schemas/notes_v1_44_paid_boost_date_span.sql → 「开投时间」里的一段日子 (「12/10-12/12」) 算一次投流, 日子 = 开投那天 (D-252):
#         只换 tv_parse_boost_start_elem 的函数体、加一个辅助函数, 两张视图的定义不动, 规则和 linkcheck 的 boosts.date_span 一样。
#         在 v1_43 之后跑 (之后别单独重跑 v1_43); 可重跑 (夹具 check_paid_boost_v1_44.sql)。
#   - schemas/notes_v1_45_note_seen_days.sql → schemas/notes_v1_46_note_seen_days_backfill.sql →
#     schemas/notes_v1_47_paid_boost_readings_seen_days.sql → schemas/notes_v1_48_audit_skip_pure_stamp.sql
#         让 audit_log 涨慢 (D-261), 四份按这个顺序跑, 前一步没好后一步自己停下: ① 建小表 note_seen_days (一篇一个月一行, 记哪天读到过),
#         触发器每次盖戳都记它一笔 ② 从 audit_log 补历史 ③ v_paid_boost_readings 改从小表读「哪天读到过」 ④ 只盖了戳的更新不再写 audit_log。
#         不是同步的前置, 代码不用改; 不删 audit_log 的旧行。在 v1_44 之后跑, 避开上午的同步 (北京 10:15–12:00) 和有人手动跑同步的时候; 都可重跑, 退回办法在各自文件头。
#         之后别再整份重跑 notes_v1_2 (触发器函数会换回老的) 和 notes_v1_22 (视图会换回老的)。跑完对照 verify #118 / #119
#         (夹具 check_note_seen_days_pg.py)。
#   - autowriter-migrations/001_create_autowriter_schema.sql → 把 autowriter 表从 public 迁到 autowriter schema
#   - autowriter-migrations/002_add_external_source.sql     → items 加 (external_source, external_source_id) 列
#         + per-user partial UNIQUE (user_id, external_source, external_source_id) WHERE external_source IS NOT NULL.
#         注意: autowriter 本体代码不知道这两列, 只有 TV sync 写入它们.
#         (2026-05-22 audit P2-5 修正: 实际 unique 是 3-tuple, 不是 2-tuple, 让 per-user 副本不冲突.)
#   - autowriter-migrations/003_add_example_label_proposal.sql → items 加 example_label_proposal 列 (extract_negative 用)
#   - autowriter-migrations/009_fix_batch_item_counts_and_version_uniq.sql → batch_item_counts 表名限定 + versions 唯一索引 (审计 COR-005/010)
#   - sanshengliubu-patches/001_add_source_tv_note_id.sql   → reference_samples 加 source_truth_vault_note_id 列 + 索引
#         前提: ssll 已经跑过自己的 db/migrations/005_reference_samples_v2.sql (v2 "证据包" 列).
# Step 0b · 看板视图、工作台和安全补丁 (不是同步的前置; 按下面的先后顺序跑, 和 ci.yml sql job 的顺序一样; S-09 / 审计 C-16):
#   - schemas/dashboard_views_v1.sql                 → 看板视图第一批 (public.v_dash_*, SECURITY DEFINER, anon 只读)
#   - schemas/dashboard_views_v2.sql                 → 看板视图第二批
#   - schemas/dashboard_views_v3.sql                 → 看板视图第三批
#   - schemas/dashboard_views_v4_mining.sql          → 看板「挖掘」页视图
#   - schemas/dashboard_views_v5_pulse.sql           → 看板「系统脉搏」视图
#   - schemas/security_revoke_anon_write_public_tables.sql → 收 anon / authenticated 对 5 张 public 表的写权限
#   - schemas/dashboard_views_v6_timeseries.sql      → 看板月度时间序列和发帖热力
#   - schemas/security_revoke_anon_write_dash_views.sql → 收 anon / authenticated 对 v_dash_* 的写权限 (读保留)
#   - schemas/dashboard_views_v7_pulse_desk.sql      → 看板「系统脉搏」第 7 版: 写作台那盏灯 + 端口在线按三个夜跑心跳判 (D-170 工程第 8 条 / AU-S7b);
#                                                     要先有 notes_v1_25 和 aw 迁移 009 / 020; CREATE OR REPLACE, 不多一个视图 (还是 18 个)
#   - schemas/dashboard_views_v8_platforms.sql       → 总览视图加一列 platforms (对外页「全域阵地」照它列); CREATE OR REPLACE, 还是 18 个视图。跑过之后别单独重跑 v1 / v2
#   - schemas/security_console_readonly_role.sql     → /console 的只读角色 tv_console_ro (L-21 第 ① 份)
#   - schemas/security_revoke_anon_read_internal_dash_views.sql → 收 anon / authenticated 对 11 个内部视图的读权限 (L-21 第 ② 份);
#                                                     /console 换到 tv_console_ro、页面核过之后才能跑, 次序反了 /console 会变空; 重跑 v2 / v3 / v4 之后要接着重跑它
#   - schemas/workbench_v1.sql                       → 工作台私有 schema (W-63, docs/35 §9; 影子期只给 owner 看)
#   - schemas/security_rls_public_ssll_tables.sql    → 5 张 public 三省六部表开 RLS、收 anon 读 (2026-10-09 已跑, D-101)
#   - schemas/security_drop_ssll_authenticated_read.sql → 删登录用户的只读策略并收授权 (2026-11-16 已跑, S-16 / D-154)
#   - schemas/strategy_v1.sql                       → 策略版本 (owner 12-08): strategy.versions 只能新增、append_version 写、v_current / v_history 读、角色 tv_strategy_rw (NOLOGIN); 先于 aw 迁移 026
#   生产上现在应有: v_dash_* 视图 18 个; anon 在 public 下没有写权限; 5 张三省六部表 RLS 都开着。
#   跑完对照 verify_supabase_state.sql #105 / #106 / #107 / #113。
# Step 0c · 已在生产执行过的一次性数据修正 (新库跳过): 每份都是对着生产数据写的, 有的写死了期望行数, 空库上对不上就停
#   (v1_36 / v1_39 直接 RAISE)。以前混在 Step 0 里, 照顺序跑会停在 v1_36, 后面的迁移和 Step 0b 都不会被应用。
#   灾备重建、新开 Supabase 项目、搭测试环境时整段跳过; 生产上都已跑过, 不用再跑。CI 的 sql job 先灌各自的夹具再跑。
#   - schemas/notes_v1_31_commenter_codes_cleanup.sql → 数据清理 (owner 跑一次): 「随贴评论素人」(素人编号) 被当成评论灌进来的
#         29 行假评论和 judge 给它们打的 270 行分, 先整行备份再删 (列体检 2026-11-25 §3a #1)。不是同步的前置; 代码合并之后跑。可重跑
#         (夹具 check_owner_sql_b2.sql)。
#   - schemas/notes_v1_33_direction_switch_restore.sql → 数据修正 (owner 跑一次, I-17 Step 2): 方向改成抬不了的值之后, 备份
#         人群 / 痛点 / 产品焦点 / content_format, 把 33 篇的 content_format 换回 essence 最后一次写的值。在 I-17 的代码合并【之前】跑
#         (合并后第一次夜跑清三列, 要先有备份)。不是同步的前置。可重跑 (夹具 check_owner_sql_b2.sql)。
#   - schemas/notes_v1_36_on_demand_posthoc_backfill.sql → 数据补写 (owner 跑一次, I-40): 按需 B 族 5 个项目 (飞书表 TableIdNotFound,
#         补跑不了) 在库里补上补跑会写的 (D-175): 置顶 / 控评格子里有做过的标签、或「评论状态」含 改评发布 / 二次评论 / 改评显示
#         → 起量后干预 (129 篇 = 格子 109 + 只靠评论状态的 20; reason 和补跑一字不差), 旧键 _comment_text_persona → _commenter_codes
#         (2,003 篇)。synthetic / paid_promoted 要的格子不在库里, 写不了 (文件头写了)。先整份备份 data_quality_flags / raw_extra
#         (2,005 篇); 期望数写死, 库里对不上就停、什么都不改。
#         不是同步的前置。可重跑 (第二遍 0 行变化; 夹具 check_on_demand_backfill_pg.py / check_on_demand_backfill.py)。
#   - schemas/notes_v1_39_quarantine_close_i42.sql → 数据清理 (owner 跑一次, I-42 ②): 隔离表里 D-055 (09-11) 之前因为没声明的列
#         「下次巡查时间」整行隔离、一直 pending 的 139 行 (ANSHEN_phase1 69、TUGE_phase1 70), 先备份 4 个审阅列再标 resolved +
#         'owner (via I-42)' (同 I-03)。同一记录的 missing_required 行不碰。期望数写死, 库里对不上就停、什么都不改。
#         不是同步的前置 (没有代码读 pending 的隔离行)。备份表 backup_quarantine_i42_20261208 先登记 (docs/backup-registry.md、
#         verify #92), 登记的 PR 合了再跑。可重跑 (第二遍 0 行变化; 回滚在备份表注释里; 夹具 check_quarantine_close_i42.sql)。
#   - schemas/notes_v1_40_audience_inferred_at_backfill.sql → 数据回填 (owner 跑一次, 批 4 ⑩c, D-169 ⑦): 人群画像非空、
#         audience_inferred_at 还空着的篇填成 essence_annotated_at (12-01 约 7.5k 篇; 之后 essence 写人群时自己盖戳)。先备份
#         note_id 和原值; 回填那一段同一个事务里关掉审计 / updated_at 触发器 (同 v1_23), 期间别的会话写 notes 要等 (读不受影响)。
#         在代码合并、过了一晚 essence 之后跑; 避开 daily-sync、features-sync 和 14:00 UTC 写作台 tv-sync。不是同步的前置。
#         可重跑 (第二遍 0 行变化; 夹具 check_audience_inferred_at_backfill_setup.sql / check_audience_inferred_at_backfill.sql); 跑完看 verify #117。
#
# 文件命名 (只记录, 不改名; 改名会让已经跑过的记录对不上):
#   - 三种写法并存: notes_v1_<N>_<主题>.sql (truth_vault 的迁移, N 递增)、dashboard_views_v<N>[_<主题>].sql (看板视图)、
#     security_<动作>_<对象>.sql (权限补丁)。另有 workbench_v1.sql (工作台自己的 schema)、strategy_v1.sql (策略版本自己的 schema)。新迁移取下一个空的 notes_v1_<N>。
#   - 生产的 supabase_migrations 表**不是**部署记录: 11-25 只读查是 69 行, 最新一行 2026-10-26;
#     之后在 SQL editor 跑的 v1_20–v1_28 都没登记进去。v1_3 在那张表里登记的名字是 add_reference_tier。
#     哪份跑过, 以本节 Step 0 / Step 0b 清单和 verify_supabase_state.sql 的读数为准
#     (D-066 续: v1_10 在清单里放了几个月却没跑过, 就是只看清单、没对读数的结果)。
#   - schemas/ 下每一份 .sql 都要在 Step 0、Step 0b 或 Step 0c 里, 或在 scripts/check_schema_deploy_list.py 的 NOT_LISTED 里写明理由;
#     还要在 ci.yml 的 sql job 里真跑过 (CI 跑这个守卫)。
# Step 1: 共享 Supabase 已就绪（autowriter schema 已迁移，truth_vault schema 已建表）
# Step 2: sanshengliubu 已部署，include import_truth_vault_baokuan 方法

# Step 3: 拉飞书数据进 TV（按项目逐个跑）
python sync_feishu_notes_to_truth_vault.py NUC_phase1 --dry-run    # 先 dry-run 看是否报错
python sync_feishu_notes_to_truth_vault.py NUC_phase1              # 实跑

# Step 4: (没有这一步了) 以前是把 TV 爆款喂给 sanshengliubu (通道 1): D-217 停推, D-276 删了脚本。

# Step 5: (已退役 D-038, 不要跑) 把 TV 爆款喂给 autowriter —— 通道 2 现在是馆员 pull, 写作台自己来借卡 (docs/15)。
#   真跑会往写作台的正例池里写行, 脚本现在默认拒绝 (退出码 2); 只看候选可以跑 dry-run, 一行不写:
python sync_truth_vault_baokuan_to_autowriter_items.py --dry-run

# Step 6: 一次性从 autowriter 历史挖 negative 候选
python extract_negative_examples_from_autowriter.py --dry-run
python extract_negative_examples_from_autowriter.py
```

### 日常运维（每日）

把 step 3-5 放进 cron / GitHub Actions：

```bash
#!/bin/bash
# /etc/cron.daily/truth-vault-sync
set -e
cd /opt/truth-vault/scripts
source venv/bin/activate

# Source .env safely (handles comments and blank lines, unlike
# `export $(cut -d= -f1 .env)` which would try to export comment lines).
set -a              # auto-export every variable that gets defined
source .env
set +a

# Step 1: feishu → TV (主链路)
for project in NUC_phase1 NRT_phase2 NRT_phase3; do
    python sync_feishu_notes_to_truth_vault.py "$project"
done

# Step 2: comments 解析（独立，不阻塞主链路）
for project in NUC_phase1 NRT_phase2 NRT_phase3; do
    python sync_comments_from_raw_extra.py "$project"
done

# Step 3: essence/audience LLM 标注（独立 D-028 pass，按预算调 --limit）
for project in NUC_phase1 NRT_phase2 NRT_phase3; do
    python annotate_essence_pass.py "$project" --limit 50

# Step 3b: 内容特征层抽取（docs/28 §5, D-070; 生产走 Railway worker /annotate-features, 夜跑增量 + backfill-features.yml 回填）
#   --dry-run 只渲染提示词; --code-only 不调模型; --run-tag gate1-x --single 给闸一「每题单问」对比用
#   --done-by jev:1.13.0,llm:% = 续跑时 judge 答过的也算答过 (D-085; 不给是 llm:%, 计数脚本要给同一个值)
    python annotate_feature_pass.py "$project" --limit 30
done

# Step 4: (没有这一步了) 通道 1 停推、脚本已删 (D-217 / D-276); 通道 2 的 push 也已退役 (D-038, sync_truth_vault_baokuan_to_autowriter_items.py 不在循环里)
```

## 幂等性保证

所有脚本都设计为可重复运行，重跑不会重复插入：

| 脚本 | 幂等机制 |
|---|---|
| sync_feishu_notes_to_truth_vault.py | `notes.note_id` PRIMARY KEY = `{project_id}_{feishu_record_id}`，UPSERT |
| sync_truth_vault_baokuan_to_autowriter_items.py（已退役 D-038） | `items.external_source_id` partial UNIQUE INDEX，INSERT 重复返回 23505 → skip |
| extract_negative_examples_from_autowriter.py | 只覆盖 `example_label_proposal IS NULL AND example_label IS NULL` 的 item |

## 安全

- 所有脚本必须用 `SUPABASE_SERVICE_ROLE_KEY`（RLS bypass）。`_common.py` 的 `get_supabase_client()` 启动时会做一个非严格的 anon key 检测，发现可疑值会立即抛错。
- `.env` 不要 commit；CI/CD 用 secrets manager 注入。
- service_role 不能进任何前端 / 用户浏览器 / Streamlit 公开页。只在后台 worker / cron / GitHub Actions 用。
- 飞书 app_id/app_secret 同上。

## 调试 / 故障排查

| 报错 | 原因 | 修复 |
|---|---|---|
| `relation "items" does not exist` | TV sync 写 autowriter 时没用 `.schema('autowriter')` | 检查代码是否漏了 `.schema()` 调用 |
| `permission denied for table xxx` | 用了 ANON_KEY 而不是 SERVICE_ROLE_KEY | 检查 .env |
| `duplicate key value violates unique constraint` | 不是 bug，是幂等机制在工作 | log 应该是 INFO 级"Already synced，skipping" |
| Feishu `code: 99991663` | tenant_access_token 失效 | 脚本会自动重试一次；如果连续失败，检查 app_id/app_secret 是否正确 |
| `mapping_to_autowriter_project_id IS NULL` | TV 项目没建立 autowriter 映射 | 手动在 truth_vault.projects 表里 UPDATE 该列 |
| Excel lineage 没出现在飞书 → TV recovery 拿不到 | 运营走的是复制粘贴而不是整表导入 | 见 docs/09-system-integration.md 的 Excel 工作流规则 |
| Supabase SQL editor 整份 Run 完，最后报 `relation "<临时表名>" does not exist` | 事务其实已经提交：editor 在提交之后又单独执行了一次，那次里没有这张临时表（10-27 D-129、I-25 两次都是这样） | 以 editor 里最后那句「已提交」或脚本自己的回读为准，再跑一遍只读复核；给 owner 跑的脚本不用 `ON COMMIT DROP` 临时表 |

## 测试

每个脚本都支持 `--dry-run` 模式，不会写任何数据。配合 `--limit N` 在小数据集上验证。

部署到生产前的标准流程：
1. 在 staging Supabase 上跑 `--dry-run --limit 5`
2. 看 stdout 的 stats 是否合理
3. 实跑 `--limit 5`，去数据库验证写入正确

## 注入策略预览（preview_injection_candidates.py）

通道 2 sync 的注入策略由 `truth_vault.v_autowriter_injection_candidates`
view 控制（D-036：recency + tier + tier_source + account_bao_rate 复合
score + Python 端 diversity 软约束）。**调权重前后建议先用 preview
工具看一眼"会选哪 5 条变化"，确保新策略选的更顺眼再切。**

```bash
# 看 NUC_phase1 现在 vs 新策略各选哪 5 条
python preview_injection_candidates.py --project NUC_phase1

# 多看几条 / 全部项目
python preview_injection_candidates.py --limit 10
python preview_injection_candidates.py
```

输出会显示三块：
1. 当前策略（publish_time DESC）会选的 5 条
2. 新策略（injection_score DESC + diversity）会选的 5 条
3. 差异 + 候选池统计（score 分布、lever 覆盖）

**用时机**：
- 第一次切到新 sync 之前
- 调 `AUTOWRITER_INJECTION_MIN_SCORE` / `AUTOWRITER_INJECTION_MIN_LEVERS` 环境变量后
- 改 view 的权重表达式后（schemas/notes_v1_2.sql 里的 score 公式）
- 怀疑"最近 autowriter 写的怎么调子不对"时

无写入、无副作用，是个纯查询工具。
4. 全量跑

## 飞轮健康自查（check_flywheel_health.py）

固化 R-022 / 通道1 下游验证清单：sync 都绿了之后，确认飞轮在 ssll 侧**真闭环**
——① TV 把爆款上架到 `reference_samples`，② ssll 写稿时真检索并用了它们。

```bash
python check_flywheel_health.py            # 人读报告
python check_flywheel_health.py --json      # 机器可读（cron / 监控）
```

四个只读检查（reference_samples 上架数 / `r022_flywheel_audit` 命中率 / 24h 告警 /
样本 platform·category 完整性），退出码 0=健康、1=有可处理问题；"0 审计行"是提示
（ssll 还没写过稿）不算失败。完整说明、通过标准、与 cron 集成见
[docs/12 §7 飞轮健康自查](../docs/12-daily-sync-troubleshooting.md)。无写入、纯查询。

## 已知限制

- **`sync_feishu_notes_to_truth_vault.py` 不调用 LLM**：sync 脚本只做映射 + 落 `notes` / `metric_snapshots`。对于带 `sub_directions` 的多分支方向（NUC_phase1 的 营养保健代餐 / 术后恢复），sync 仅把 `_direction_raw` 放进 `raw_extra`，由 `annotate_essence_pass.py` 同 pass 内用 LLM 选 sub_direction 并写回 `direction_subtype` + `content_format` / `target_audience` / `user_pain_point` / `product_focus`。单方向配置（糖尿病 / 抗癌放化疗）的 `content_format` 等字段在 sync 时已确定性写入，不依赖 LLM。
- **comments 评论楼层重建不在这里**：`sync_comments_from_raw_extra.py` 只解析为扁平评论；`parent_comment_id` 层级重建（D-022）是 Sprint 2 LLM 任务。
- **飞书 API 限速**：本脚本是单进程顺序读取，rate limit 友好但全量首次拉 6000+ 行可能花 5-10 分钟。
