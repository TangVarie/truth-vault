# 00 · START HERE — Truth Vault 从零到现在的完整对齐

> **系统入口（扶摇ROC 1.0 起，2026-12-17）：[roc-1.0-release.md](roc-1.0-release.md)**，和本文冲突时以它为准；TV 日常看 [HANDOFF.md](../HANDOFF.md)，待办只看 [OPEN-ITEMS.md](../OPEN-ITEMS.md)（五个库统一的清单）。11-22、12-09 两份四库交接都已降为历史。本文是 TV 的阅读路线和演进脉络，演进路线中的早期状态与数字保留为历史；§3.4、§7 第 1 条原来写的「模型调用都在 Railway」12-17 已改正（D-100 起 essence 和书架策展从 GitHub runner 直接调中转站，只有特征层还走 Railway worker）。

> **想弄懂 TV 为什么这样设计,从这里读。** 读完这一篇,你能把"项目为什么存在 → 核心设计内核 → 每一轮迭代
> → 当前状态"整条线串起来,并且**不会被仓库里的过时描述带偏**(§6 专门列了哪些说法已作废)。
>
> 这份文档是**地图**;详细内容在它指向的各篇 docs(§9 索引)。`README.md` 是**项目宪法**
> (定义 TV 是什么 / 不是什么 / 不可违反的原则),本文是**阅读路线 + 演进脉络**,二者互补。
>
> **还没做完的事只看根目录 `OPEN-ITEMS.md`**(五个库统一的清单, 2026-10-12 起):定了「后做 / 等 X / owner 待定」的事,
> 同一个 PR 里在那里加一行;每周一有定时检查对线上逐条核状态。
>
> **推荐阅读顺序**:本文 §1-§2 → `README.md`(宪法) → `docs/01`(三层架构的 why) →
> 本文 §4(演进时间线)→ **`HANDOFF.md`(本轮接手状态)**→ 按需深入。

---

## 1. 一分钟理解 Truth Vault

- **帆谷** = 做小红书**种草投放**的公司。一次次投放,有的笔记"爆"(高互动)、有的"趴"。
- **Truth Vault(TV)** = 帆谷的**私有数据基础设施**:把每次投放的**真实结果沉淀**下来,让
  "什么内容会爆、为什么"成为**有数据支撑的事实判断**,而不是个人经验直觉。
- **目标 = 数据飞轮**:发得越多 → 库越准 → 判断越精 → 后续命中率越高。
- **TV 不生产内容**。它把"真实爆款经验"**回流**给两个现存的生产系统(见 §2.4),让它们写得更准。
- **不是什么**(边界,详见 README):不是内容生产工具 / 不是 BI 仪表板 / 不是 MMM / 不是实时归因 /
  不是通用 KOL 库(只存帆谷投过的笔记)。

---

## 2. 核心设计内核(先把这 4 个心智模型建对,后面才不会乱)

### 2.1 三层数据:Surface / Essence / Audience(D-001,最深的设计洞察)

单层数据库(只存文案 + 互动 + embedding)**注定 6-12 个月后失效** —— 因为不同层信息的**时间衰减速度不同**:

| 层 | 是什么 | 例子 | 时间衰减 |
|---|---|---|---|
| **Surface 表层** | 字面表达:词汇、句式、平台话术、热点/明星引用 | "刷到某明星新综艺…" | **快**(半衰期 6 个月) |
| **Essence 内核** | 触发反应的根本机制:情绪杠杆、人性原型 | "35+ 女性'不要被写成可怜样子'的自我形象焦虑" | **几乎不衰减**(半衰期 5 年)= **穿越周期** |
| **Audience 受众** | 谁会共鸣:人群画像 | 30-45 中年女性 / 形象焦虑 | 中(半衰期 2.5 年) |

**为什么分层**:两个 surface 完全不同的项目(NRT戒烟 ↔ HXZ_FB),essence 可以高度对称
("自我形象焦虑 + 被他人评价"),从而**跨产品策略迁移**。这是飞轮复利的真正来源。详见 `docs/01`。

### 2.2 穿越周期:按层不同半衰期衰减(这条最容易被实现写错,见 §6)

检索/排序时,每条历史样本的权重**按层独立衰减**(`docs/01` + `docs/05:371`):
```
surface_weight  = 0.5 ** (age_months / 6)    # 半衰期 6 个月
essence_weight  = 0.5 ** (age_months / 60)   # 半衰期 5 年 —— 几乎不衰减
audience_weight = 0.5 ** (age_months / 30)   # 半衰期 2.5 年
```
**老数据 surface 几乎归零,但 essence 几乎全部保留 —— 这就是"穿越周期"的算法机制。**
→ 书架(经验卡 = essence)用 essence 慢衰减、**不硬切**;ssll/注入(消费 surface/审美)用快衰减 + 12 个月窗。

### 2.3 四层系统(D-019,把"数据"和"用数据"分清)

- **L1 · Core**:标注 + 存储(三层数据进库)。← **当前主力**
- **L2 · Predictor**:发布前预测(会不会爆)。← 未启用(`prepublish_evaluations` 有 598 行**但从没被读过**:`pred_tier_class` / `actual_tier` 一条都没填, `was_correct` 全 NULL)。**2026-09-20 起这张表明确是 legacy-only**(D-072):不再要求写作台那边攒人工判断,等特征层过闸三、打分器开始往这张表写 `evaluator_type='model'` 的行时再一起点亮。
- **L3 · Persona-Critic-Human**:受众推断 + 校准。← **从没运行**(`audience_inferred = 0`)
- **L4 · Optimization**:优化回路。← 未来

### 2.4 双通道回流(通道1 push / 通道2 pull)+ ⚠️ 通道2 push 已退役

TV 把合格爆款回流到两个现存系统:
- **通道 1 · 三生六部(ssll)· push**:TV 直接 INSERT 进 `public.reference_samples`(证据包),
  ssll 的 `vibe_rewriter` 按 `platform+category` 检索注入。**喂的是仿写"审美"= surface。**
  **⚠️ 已退役(D-217,12-14 起停推)**:夜跑不再推,表里已有的不删;那张表只有停着的老提示词工具读,写作台不读。
  推送脚本已删(D-276)。
- **通道 2 · autowriter · pull(D-038)**:TV **不再** push 写 `autowriter.items`;改为把爆款策展成
  **经验卡**放进图书馆视图 `v_flywheel_lesson_cards`,autowriter 写稿时带 brief 调 **LLM 馆员服务**
  (`librarian/`,Railway)按相关性借阅,注入 prompt。**喂的是可迁移的钩子/结构/手法 = essence。**

> ⚠️ **通道2 的"push 写 autowriter.items"已退役(D-038)**;遗留脚本保留备查、未接进任何 workflow。
> 看到"TV push 进 autowriter.items"的描述 = 过时(见 §6)。

---

## 3. 数据流向图（**这张图有守卫盯着**）

> 下面两张图里所有 `tv:` 表名、`script:` 脚本名、`wf:` workflow 名，CI 会逐个核对它们
> 在盘上是否存在（`scripts/check_system_map.py` · G1）。改名删文件而没改图 → CI 红。
>
> ⚠️ **守卫挡不住语义漂移。** 图说「A 喂 B」而代码改成了「A 喂 C」，名字都还在，守卫
> 看不出来。它只保证图里没有**已经不存在的东西**，不保证图是对的。
> `aw:` 开头的是 autowriter schema 的表，**本仓核不了**，只能靠人。

### 3.1 采集侧：一条笔记怎么变成一张经验卡

<!-- map-guard -->
```mermaid
flowchart TD
    FS[飞书投放表<br/>数据源]
    FS -->|wf:daily-sync.yml 每日 02:17 UTC| SY[script:sync_feishu_notes_to_truth_vault.py]
    SY --> N[(tv:notes<br/>笔记正文 + 指标)]
    SY --> A[(tv:accounts)]
    SY --> MS[(tv:metric_snapshots)]
    SY -.raw_extra 里认不出的字段.-> Q[(tv:undeclared_fields_quarantine)]

    N --> CM[script:sync_comments_from_raw_extra.py] --> C[(tv:comments)]

    N -->|wf:daily-sync.yml runner 直跑 · D-100| ES[script:annotate_essence_pass.py]
    ES -->|essence + sub_direction 回填| N

    N -->|wf:features-sync.yml 每日 12:47 UTC<br/>Railway worker /annotate-features| FP[script:annotate_feature_pass.py]
    FP --> NFA[(tv:note_feature_answers<br/>闭集问答 · 每篇 31 行)]
    FP --> NF[(tv:note_features<br/>码化特征)]
    NFA --> VFC[/tv:v_feature_contrast/]
    NFA -->|wf:gate2-run.yml 手动 · 闸二 §6.2| G2[script:gate2_run.py] --> FV[(tv:feature_validation)]
    NFA -->|wf:gate2-run.yml 同一跑 · 组合进不进 L2| G2C[script:gate2_combo.py]

    N -->|wf:first-image-sync.yml 每日 15:37 UTC<br/>只做经验卡的帖和新帖 · 跑过 v1.28 才做事 · D-158| FIP[script:first_image_pass.py]
    FIP -->|首图答案 · run_tag = img-primary| NFA
    FIP --> NFI[(tv:note_first_image<br/>首图: 每篇一行的状态)]
    NFI --> VFI[/tv:v_first_image_features<br/>首图答案给下游读的那一面 · 还没有人读/]

    N -->|wf:daily-sync.yml runner 直跑 · D-100| CU[script:curate_flywheel_lessons.py]
    CU --> FLA[(tv:flywheel_lesson_annotations<br/>书架)]
    FLA --> CARDS[/tv:v_flywheel_lesson_cards<br/>经验卡/]

    N -.通道 1 · D-217 停推 · D-276 删脚本 · 历史.-> RS[(public.reference_samples<br/>三生六部)]

    N -->|只读 raw_extra 白名单五列 · D-133| PM[/tv:v_paid_marker_elements<br/>投流标记逐元素/]
    PM --> PE[/tv:v_paid_boost_events<br/>投流事件/]
    PM --> PQ[/tv:v_paid_boost_quarantine<br/>定不了日子 · 认不出/]
    PE -->|tv:audit_log 逐夜读数 + tv:note_seen_days 哪天读到过| PR[/tv:v_paid_boost_readings<br/>基线 · 当天 · D+1 · D+3 · D+7/]
    PR --> PV[/tv:v_paid_boost_evidence<br/>一个事件一行/]
    PB[script:check_paid_boost.py] -.CI 守 Python 与 SQL 判据逐字一致.-> PM
```

**入口只有一个**：飞书表。TV 不产内容，只把别处产出的东西**结构化**。
经验卡（`v_flywheel_lesson_cards`）是采集侧的**唯一出口**，通道 2 从这里取。

### 3.2 写稿侧：写一篇稿碰哪些表、哪一步销哪笔账

<!-- map-guard -->
```mermaid
flowchart TD
    subgraph desk["写作台 deskcore（autowriter 仓 · Railway）"]
        OP["open_project<br/>（必经）"]
        DA["draw_angles"]
        CD["check_drafts"]
        CM2["commit_drafts"]
    end

    subgraph tv["Truth Vault（librarian/ · Railway）"]
        LIB["LLM 馆员 librarian_select"]
        CACHE[("tv:flywheel_librarian_cache<br/>select_ms 只在冷路径写")]
        CARDS2[/"tv:v_flywheel_lesson_cards"/]
    end

    OP -->|brief| LIB
    CARDS2 --> LIB
    LIB -->|命中则不调 LLM| CACHE
    LIB -->|经验卡注入 prompt| OP

    OP -->|回显欠账| LEDGER[("aw:angle_ledger<br/>drawn_by / consumed_version_id")]
    DA -->|发牌：写入未消耗行| LEDGER

    CD -->|只读历史基线| FPR[("aw:draft_fingerprints")]

    CM2 -->|建身份| BIV[("aw:batches / items / versions")]
    CM2 -->|写指纹，带 angle_key| FPR
    CM2 -->|consume_angle 销账| LEDGER

    TVS["script:sync_truth_vault_baokuan_to_autowriter_items.py<br/>（通道 2 push · D-038 已退役）"]
    TVS -.未接进任何 workflow.-> BIV

    SYNC["tv-sync：把 TV 笔记按内容对到写作台版本"]
    SYNC -->|match_kind='ingested'<br/>**没有 angle_key**| FPR
    SYNC --> TNL[("aw:tv_note_links")]

    AL["script:check_angle_ledger_leak.py<br/>发帖对账灯 · 夜跑 advisory"]
    LEDGER --> AL
    FPR --> AL
    TNL -->|排除导入副本，否则读出来是假的| AL
```

### 3.3 这张图要回答的三个问题（今天各踩了一次）

| 问题 | 答案 | 踩过的坑 |
|---|---|---|
| 查重比的是什么？ | `aw:draft_fingerprints` **同项目**的历史行 | 项目没回填时这张表是空的，`check_drafts` 照样报 pass —— 那不是"没查出重复"，是"没有东西可查" |
| 坐标在哪一步销账？ | `commit_drafts` 里的 `consume_angle` | **不带 `angle_key` 就什么都不发生**。抽牌的会话和写稿的会话不是同一场时，手里根本没坐标可带 |
| 借卡为什么每次都重算？ | `cache_key` 含 `brief_digest`，而它含 per-call 的 `draft_topic` | 换个选题**必然** miss，这是设计如此，不是缓存坏了 |

⚠️ **`tv-sync` 导入的副本和真稿在同一张 `draft_fingerprints` 里**，靠
`aw:tv_note_links.match_kind='ingested'` 区分。算漏账率时不排除它们，读出来的数是假的
（SPX 有 438 行是导入副本、真稿 0 篇）。

## 3.4 技术栈

- **Supabase**(共享 prod, schema `truth_vault`/`autowriter`/`public`, PG17) · **Railway** 3 服务
  (librarian / onboarder / worker) · **GitHub Actions**(cron + 手动) · **中转站/NewAPI**(LLM 网关,
  `ANTHROPIC_BASE_URL`) · **飞书 OpenAPI**(数据源)。这里只数了 TV 自己的;**外部语料和判定服务(judge)
  在 Jev 仓**,写作台、linkcheck、三省六部各有自己的服务,全系统谁跑在哪见 [版本说明 §2](roc-1.0-release.md)。
- ⚠️ **D-100 起 essence 和策展由 runner 直连中转站,只有特征层走 Railway worker**(原来这里写「LLM 调用必须在 Railway、GitHub runner 连不上中转站」,已过时)。
- ⚠️ **cron 漂移实测：daily-sync 4.8–5.4h / features-sync 3.7h / watchdog 1.9h**，每个 workflow
  漂得不一样。**「到点了没跑」在这个仓里不构成故障证据**，要等够一个漂移周期再判。

---

## 4. 演进时间线(从最开始到现在 —— 看懂这条才不会拿旧设计当现状)

### 阶段 A · 设计期(D-001 ~ D-022)
三层 schema(D-001)、拒 RAG 当主检索(D-002)、"方向"字段拆解为多维(D-003)、按 intent 分轨训练
(D-012 ⭐)、受控词表(D-009)、audience 层(D-008)、四层系统(D-019)、raw_extra quarantine(D-021)…
确立了"数据资产"的全部结构。

### 阶段 B · 集成方案**三次转向**(最容易踩的历史包袱)
1. **D-023**:原设计 = TV 暴露 HTTP REST API,三系统主动调 `/v1/anchor/query`。→ **已废**。
2. **D-024**:改为**双通道直插**(push),最小化改造现存系统。
3. **D-038**:**通道2 再从 push 改为 pull / 图书馆 + LLM 馆员**(通道1 仍 push)。
→ **任何"三系统调用 TV 的 HTTP API""TV push 进 autowriter.items"的说法都过时。**

### 阶段 C · 建设期(Session #9 ~ #16,2026-05 ~ 06-02)
管道建成 + 三仓集成审计 + 共享 Supabase 迁移;**WTG_phase1 第一个项目 onboard**(Session #13);
**通道1 首次端到端打通**(Session #15,第一条「参考」进 ssll;落地 synthetic 分级);
**通道2 改 pull + LLM 馆员服务建成并上线 Railway**(Session #16,v1.4 书架 + v1.5 缓存 + `librarian/` +
策展 pass + cron 已开)。详见 `CURRENT_STATE.md`。

### 阶段 D · 上线 + 加固期(NRT_2,2026-06-04/05)
- **NRT_phase2(NRT,第 2 个项目)上线** —— 飞轮**第一次有真实燃料**:27 篇真爆款进库 + 全同步 ssll +
  全策展上架(书架 1→28 卡)。
- NRT_2 上线**一口气炸出 9 个潜伏 bug,全部根治**(品类未决议 / sync 假绿 / intent list 崩 / quarantine 索引 /
  漏声明列 / curate 抽风 / 观众分析静默丢 / vocab 闭集 / tier_threshold_override)。详见 `docs/21` §4。
- **最重要的设计回归**:书架 recency 之前误用 surface 的线性快衰减 + 1 年硬切,**违背 D-001 穿越周期**;
  已改回 **essence 半衰期 5 年、不硬切**(§2.2)。
- **全库审计**(4 路并行 agent):确认没有别处"代码做了和设计相反的事";高风险区全 honored;收尾文档/日志卫生。
- 产出本系列交接(`docs/20` → `docs/21`)。

### 阶段 E · 接表加固 + 飞轮拉通期(Session #18,2026-06-05 晚)⭐ 最新
- **NUC_phase1(保健品)+ NRT_phase3(OTC药)上线** —— 飞轮 2→**4 个项目**(2478 篇 / 96 真爆款 / 87 经验卡)。
- **接表 SOP 升级**:`preflight_mapping.py` 接表前只读体检 + `sync_interval` cron 安全闸(`on_demand` 新表 cron 不碰、验证后改 `daily`)。NRT_3 走新 SOP、**零 prod 试错**(preflight 拦下 596 行真内容丢失)。
- **通道2(autowriter 飞轮)production 拉通** ⭐:autowriter 真在调 TV 馆员、借爆款经验卡注入 prompt(实测借 5 张)。
- NUC(首个大规模 sub_direction 表)逼出并根治一串 essence/curate **健壮性 bug**(单条抽风 / Railway 超时 / bash 崩 / 瞬时-系统性区分),全是通用修复。
- **负面机制澄清(D-040)**:TV 只送正面;负例 AW 本地人工标;**`趴` 不能当负面源**(正负不对称)。
- 产出 **`docs/22`(当前状态最新权威,取代 docs/21)**。

---

## 5. 当前状态

> ⚠️ **下面这份是 2026-06-09 的快照,已经过期三个多月。** 留着是为了"当时长什么样",
> 不是"现在长什么样"。
>
> **今天的状态去这三处看,它们是活的:**
> · 系统怎么串 → 本文 §3 的数据流向图(有守卫)
> · 每个决定为什么这么做 → `DECISIONS.md`(只追加,最新以最后一个 `## D-` 标题为准)
> · 每盏灯谁在看 → `docs/29-lights-registry.md`
>
> 2026-06 之后发生的大事(不在下面那份快照里):内容特征层 D-070 / 角度台账 D-071 /
> 夜跑拆分 + 看门狗 D-073 / 馆员耗时仪表 D-074。

- **8 个项目**:WTG(个护)· NRT_2/NRT_3(OTC药)· NUC(保健品)· HXZ_QD/HXZ_FB(美妆)· TGV(保健品)· RIO(酒类)。**3,407 篇笔记**。
- **验证级爆款 200**(全量 224,剔除数值推断 + 伪爆贴 24;全部 →ssll)。
- **书架 118 张经验卡**(可借 201);馆员(D-038 拉取)通道**已 production 拉通**(autowriter 真在调、借经验卡注入 P2,见 `docs/22` §2)。
- essence 标了 1,816/3,407(各项目在 daily-sync 增量 drain)。
- **⚠️ 只有 WTG 在 daily 夜间 cron**;其余 7 项目源数据已停更(末贴 >3mo)→ `on_demand`,essence 仍增量补标。飞轮"日常新燃料"现实上只剩 WTG。
- **L3 受众层从没运行**(`audience_tracked=0`);L2/L4 未启用。
- **对外看板已上线 Vercel**(`truth-vault-ten.vercel.app`):`/console` 全真、`/board` 真实底座 + 合成展示战线(口径见 `docs/26` §3)。
- _新表(HXZ/TGV/RIO)均走 **preflight 体检 SOP**(docs/04)接入,`sync_interval` 留 `on_demand`(源已停更不进 cron)。_

---

## 6. ⚠️ 过时描述 / 易踩的错误心智(读到旧文档、旧注释、旧 PR 时别被带偏)

| 你可能看到的旧说法 | 真相 |
|---|---|
| "三系统调用 TV 的 HTTP REST API"(D-023) | **废**。改为双通道直插(D-024)+ 通道2 pull(D-038)。 |
| "通道2 push 写 `autowriter.items`"(D-024) | **退役**(D-038)。通道1(ssll)的 push 也停了(D-217 / D-276);通道2 是 pull/馆员。 |
| "书架按 `publish_time > now()-1年` 硬切 / 线性衰减" | **已改**。书架 = essence 半衰期 5 年指数衰减、**无硬切**(本轮回归 D-001)。 |
| "sub_directions LLM 子分类未实施"(R-006 旧文) | **已实施**(`annotate_essence_pass`)。 |
| "essence_annotation_mode 必填"(D-017) | 实际 schema **nullable**(sync 先插入、后标注;合理放宽)。 |
| daily-sync 的 `project` 填简称(如 `NRT_2`) | **必须填全名**(`NRT_phase2`)—— 填错会**静默空跑还报绿**。 |
| "essence 也按时间快衰减" | **不**。essence 穿越周期、几乎不衰减;只有 surface/审美快衰减。 |
| "通道2 馆员只是自测可用 / 没真流量" | **已 production 拉通**(2026-06-05):autowriter `librarian_client` 真在调 `/librarian`、把借回的爆款经验卡注入 P2 层(实测一单借 5 张)。见 `docs/22` §2。 |
| "TV 会给 AW 注入负面例子 / 用 `趴` 做负面飞轮" | **不**。TV **只送正面**爆款经验;负例是 **autowriter 自己人工标**(`example_label='negative'`),TV 不推负面。`趴` **不能**当负面源(撞流量墙/账号 → 污染),负例只人工标(正负不对称,**D-040**)。 |
| "接新表填了坐标就会被 cron 自动灌" | **已加闸**。新表 `sync_interval` 留 `on_demand` 时夜间 cron **不碰**;先 `preflight` 体检 + 显式验证,再改 `daily` 才入 cron(`docs/22` §4)。 |

---

## 7. 不可违反的不变量(违反 = 中途出错)

1. **D-100 起 essence 和策展由 runner 直连中转站,只有特征层走 Railway worker**(原来这条是「LLM 调用必须在 Railway」,已过时)。
2. **essence(书架)慢衰减不硬切 / surface(ssll·注入)快衰减切老的** —— 别混。半衰期是 `0.5^(age/H)` 不是 `exp`。
3. **飞书 cell 可能是 list/dict**(多选/富文本):任何拿 cell 做 dict-key / 解析的地方都要先展平
   (`_direction_key`;观众分析用 `_audience_text` 空串拼接)。**写新字段解析时务必记住。**
4. **Railway 边缘单请求 ~5min 超时**:走边缘的长 LLM 调用每请求 ≤15 条;大表靠循环多轮。
5. **`数值推断` / synthetic 不进下游**:有意设计;真爆款入库要有权威「状态字段」tier。
6. **新表第一次 sync 后查 quarantine 的 `undeclared_field_names`**,把漏声明的列补进 raw_extra 白名单。
7. **不往已合并分支推**;先合 PR 再从 main 跑;改 worker/librarian 上跑的代码要从 main 重新部署才生效。

---

## 8. 运行手册 / 文件地图

详见 `docs/21` §8(文件地图)+ §9(运行手册速查)。最常用:
- **接新表(已有 mapping)**:`sync_config` 写 `coords: db`、坐标进库(docs/04 Step 2) → **`python scripts/preflight_mapping.py <项目全名>`(只读体检)** → 按报告改 mapping → PR → 合 → `Daily TV sync`(填**全名**,先 dry_run)→ 实跑 → `Backfill essence`(batch=12)。
- **查飞轮状态**:`SELECT * FROM truth_vault.v_flywheel_sync_status;` · 书架厚度 `count(*) FROM flywheel_lesson_annotations`。

---

## 9. 全部文档索引(各篇一句话)

| 文档 | 一句话 |
|---|---|
| `roc-1.0-release` | **系统入口**(扶摇ROC 1.0 版本说明, D-235):五个仓库谁管哪一步、1.0 修了什么、带着走的限制、等 owner 拍板的 |
| `README.md` | **项目宪法**:TV 是什么/不是什么/不可违反原则 |
| `DECISIONS.md` | **决策考古层**(只追加,最新以最后一个 `## D-` 标题为准):每个决定的 What/Why/Rejected/Implications |
| `RISKS.md` | 风险登记(R-001~R-031;开着的 = 已知缺口) |
| `CURRENT_STATE.md` | 会话/迭代时间线(Session #9~#16) |
| **本文 `00`** | **TV 的阅读路线**:从零到现在的完整对齐 + 过时描述清单(系统入口是 `roc-1.0-release`) |
| `01-architecture` | 三层架构的 **why**(最该先读的设计文档) |
| `02-schema-v1` | schema 字段落地 |
| `03-mapping-protocol` | A/B/C 家族字段映射协议 |
| `04-onboarding-sop` | 接新项目的 7 步 SOP(方向拆解 = 策略 lead 拍板) |
| `05-controlled-vocab` | 受控词表(情绪杠杆/人性原型/tier/category/**衰减谱**) |
| `06-essence-annotation` | essence 标注协议(Mode A/B label-leakage 隔离) |
| `07-audience-data` | 受众层设计(蒲公英接入 + 校准闭环) |
| **`23-L3-audience-layer-plan`** | ⭐ **L3 落地方案**(现状 vs 07 设计的差距 + 分阶段;Phase 1 不符检测现在可跑) |
| **`24-dashboard-plan`** | ⭐ **飞轮总看板**(在线网站:对外展示 + 对内自监测;Vercel+Next.js+共享 Supabase;§9 接力) |
| `08-evolution-roadmap` | 演进路线图 |
| `09-system-integration` | 与 ssll/autowriter 的集成 |
| `10-sister-repo-followups` | 跨仓待办(R-031 等) |
| `11-feishu-table-setup` | 飞书建表指南 + 怎么拿 app_token/table_id + 授权机器人 |
| `12-daily-sync-troubleshooting` | daily-sync 排错(连库失败 5 步全挂的根因) |
| `13-flywheel-activation-runbook` / `13-integration-status` | 飞轮激活手册 / 集成状态 |
| `14-channel2-pull-librarian` | 通道2 pull + 馆员设计(D-038) |
| `15-autowriter-librarian-integration` | autowriter 接馆员的详细说明 |
| `16-onboarding-agent` | 接表 agent 设计 |
| **`29-lights-registry`** | ⭐ 每盏灯谁看、多久看、红了谁负责(加灯前必读) |
| `19-autowriter-librarian-quickstart` | autowriter 接馆员快速接入 + 自测 |
| `27-autowriter-librarian-relink-2026-09-17` | ⚠️ 通道 2 在生产没在调(复核证据)+ 写作台重新接线说明 + 验收(D-063); §6 查完(D-069): 根因是协议把借阅设成可选, 修在 autowriter PR #85 |
| **`28-content-feature-layer`** | 内容特征层(D-065 拍板 D-065 续, **P1 已实现 D-070**): 20 道闭集原子题进事实层, 过三道闸(测得准/有区分度/对新笔记成立)才进 L2/经验卡/写作台; 问题库 `prompts/feature_questions_v0_1.yaml`; 迁移 `notes_v1_13`, 抽取 `annotate_feature_pass.py`, worker `/annotate-features`; 下一步闸一 |
| `32-desk-quality` | 写作台出稿质量(第二批设计, 10-20): 版式由代码拼 / 能数能比的规则由代码查 / 简报带最近稿子的结构分布 / 每周一的用上率灯 `check_desk_use_rate.py`; 规则编成 Jev 题等 owner 拍板数据政策, 分段判不做 |
| `33-first-image-trial` | 首图试跑(I-29, D-157, 11-16): 手动点的 workflow、默认干跑、token 硬上限、不写库、报告只有计数; 怎么跑、花多少、报告怎么读; 第 7 节: 爆帖的封面现在付的钱里拿不到(只读查清) |
| `34-first-image-pass` | 每晚的首图步骤(I-29, D-158, 11-16): 试跑的结果、owner 同意的四条(只用便宜档 / RIO·TXQ·WTG 先不做 / 不是封面的跳过 / 多图的等人确认)、题库 fi-v0.2(11-25 晚起每晚换成 fi-v0.3, 见第 13 节)、每晚约 4 元的硬上限(12-23 起, D-280)、要跑的一份 SQL(v1.28, 它就是开关)、给写作台那一步的读法契约(`v_first_image_features`); 答得对不对没有人对着图核过 |
| `35-workbench` | 工作台(W-63, D-169, 11-25 设计; v0 在分支上: `schemas/workbench_v1.sql` + 页面 `/console/workbench`, 第 9 节): 运营每天一页, 影子期只给 owner 看; 五块按 W-64 定的先后(账号底子 / 写法提示 / 值得盯的帖 / 曝光提示 / 投流前后), 每块的规则、依据、数从哪来、不能说什么、影子期满 7 / 14 天怎么核; 取数走新 schema `workbench` + 只读角色, 不走 anon、Vercel 不放 service_role; 要 owner 跑的一份 SQL(`workbench_v1`)和三件后台操作; 「爆」是一条含铺评的评论数线, 页头写明 |
| `36-cover-match` | 多图帖的封面、RIO / TXQ / WTG 哪一列(I-36, I-37, D-187, 11-30 记): 拿截图和帖子图片那一列的每个附件比像素(带通的归一化互相关, 兜底 ORB), 不调模型、0 元、不写库, 按项目判; 门槛用单图帖和别的帖两组定, 不靠人看图; 只能手动点的 `cover-match.yml`, 先校准、再判定(「校准结果」一行带校验码); LNKT(抖音)这次不判; 11-30 只读查到的数、合成图原型、查数的 SQL、评审改了什么; 代码 12-07 那一周写 |
| `archive/17` `archive/18` `archive/20` `archive/21` `archive/22` `archive/25` `archive/26` | **已归档**:带日期的交接快照与一次全库审计。**只作历史,不要照着做决定** —— 见 `docs/archive/README.md` |
| `99-rejected-ideas` | 否决过的想法(别重复提) |

---

_本入口写于 2026-06-05。当前里程碑:**4 项目入库(2478 篇 / 96 真爆款 / 87 经验卡)** —— NUC + NRT_3 当日晚些用
新 **preflight 体检 SOP** 顺利接入(接表前体检拦下 NRT_3 596 行真内容丢失);穿越周期衰减回归 D-001、全库审计完成。
下一步重心(见 `docs/21` §5):L3 受众层 → L2 预测。_
