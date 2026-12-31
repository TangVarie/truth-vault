# Truth Vault · 帆谷种草决策飞轮

> **第一次来，从这里读**
> 1. [docs/system-overview.md](docs/system-overview.md)：整个系统的总览。做什么、六个仓库各管什么、每天什么时候跑什么、出问题先看哪里。
> 2. [docs/working-rules.md](docs/working-rules.md)：要改代码、合并、动数据库的人看。
> 3. [HANDOFF.md](HANDOFF.md)：现在算数的规矩，和这个仓自己跑着什么。
> 4. [OPEN-ITEMS.md](OPEN-ITEMS.md)：全系统唯一的待办清单。[DECISIONS.md](DECISIONS.md)：全系统唯一的决定日志，只追加。

本仓是扶摇ROC 系统的**数据库房**：把飞书表里每篇帖子的内容和结果存进数据库、标特征、拆成经验卡，写稿时借给写作台用；看板也在这里。「帆谷」就是我们自己（BYWOOD 芭梧），是老叫法。

> 这个文档分两半。**上半是项目宪法**（定位 / 边界 / 三个原则）—— 一旦定稿不轻易修改。
> **下半是当前事实**（跑了多少数据、有哪些闸、目录长什么样）—— 每次大变动后更新。
> 读的时候注意区分：宪法是"不能违反的"，事实是"现在是这样的"。

---

# 上半 · 项目宪法

## 一句话定位

Truth Vault 是帆谷的私有数据基础设施 —— 把每一次小红书种草投放的真实结果沉淀下来，让"什么内容会爆、为什么"成为有数据支撑的事实判断，而不是经验直觉。

## 项目目标

让发的越多 → 数据库越准 → 判断越精 → 后续投放命中率越高 —— 形成数据飞轮。

具体来说，爆过的帖拆成「经验卡」，放进图书馆视图 `truth_vault.v_flywheel_lesson_cards`。写作台写稿时带着需求来问 **LLM 馆员服务**（`librarian/`，在 Railway 上），馆员按相关性挑几张借出去（D-038）。这是现在唯一一条回流的路。

以后的打算：去中心化写手网络的写手提交稿子时，由 Truth Vault 给一份「和历史爆款差在哪」的诊断。还没启动，怎么接也没设计。

以前还有两条，都停了，老文档和代码注释里还会提到：

- **通道 1**：把爆帖推进三省六部的参考表。D-217 停推，脚本已删（D-276）。
- **通道 2 的老做法**：把爆帖直接写进写作台的 `autowriter.items`。D-038 改成上面说的馆员借卡，脚本留着备查，CI 守着不让误跑。
- 更早的「三个系统调用 Truth Vault 的 HTTP API」（D-023）从没上线，看到这种说法就是过时的。

## 不解决什么（边界）

Truth Vault **不是**：

- ❌ 内容生产工具（写稿在 autowriter）
- ❌ 客户面向的 BI 仪表板（虽然底层数据可以服务这个，但不是首要目标）
- ❌ MMM（媒介组合模型，那是 Robyn / LightweightMMM 的领域）
- ❌ 实时归因系统（不是 Adjust / AppsFlyer）
- ❌ 通用 KOL 数据库（不存储非帆谷投放过的笔记）

Truth Vault **永远不会**：

- ❌ 自动替人类做最终判断（"管家不做判断"是核心原则）
- ❌ 用单一字段编码多维信息（"方向"字段拆解为多维是核心教训）
- ❌ 只学表层模式而不学内核（三层架构是核心架构）

## 三个绝对不能违反的设计原则

### 原则 1：管家做查询，不做判断（Layer 1）

智能管家的"智能"只能用在元层 —— 用什么数据、怎么查、怎么对比。**Truth Vault Core (Layer 1) 不允许做内容质量判断**。

注意"管家不做判断"严格指 Layer 1。整个系统四层架构中（[docs/09-system-integration.md](docs/09-system-integration.md)）：

- **Layer 1 · Truth Vault Core**: 只存数据 / 出 anchor（管家在这里）
- **Layer 2 · Predictor**: 基于模型输出 P(爆) / 风险分（D-012 按 intent 分轨）
- **Layer 3 · Persona / Critic / Human**: 最终内容判断
- **Layer 4 · Optimization**: prompt 方向反推

判断权由 Layer 3 持有，Layer 2 提供结构化预测，Layer 1 提供事实。

参见: [docs/01-architecture.md](docs/01-architecture.md) · [docs/09-system-integration.md](docs/09-system-integration.md) · DECISIONS D-004, D-019

### 原则 2：三层架构（Surface / Essence / Audience）

每条数据必须在三层独立标注：

- **Surface（表层）** —— 字面词汇、当代语言、平台话术（衰减半衰期 6-12 个月）
- **Essence（内核）** —— 情绪杠杆、人性原型（几乎不衰减）
- **Audience（受众）** —— 推断的目标受众画像（变化慢但确实在变）

不允许把这三层混在一个字段里。混了之后跨时间、跨产品的迁移性就被锁死。

参见: [docs/01-architecture.md](docs/01-architecture.md)

### 原则 3：取上得中

Schema 起点决定上限。在 v1 第一版就要包含 essence 层和 audience 层字段，**即使一开始填不满**。后期补不进去 —— 因为历史数据需要回标，标注的人换了一拨，质量一致性出问题。

参见: [docs/02-schema-v1.md](docs/02-schema-v1.md)

## 工程栈

跟现有帆谷工具链对齐，不开新栈：

- **数据库**: Supabase Postgres（和 autowriter、JevforCoentent、sanshengliubu 共用一个项目）
- **导入器**: 飞书 OpenAPI（lark-oapi）
- **调度**: GitHub Actions；三趟每日任务由 `worker/` 准时派，GitHub 自带的定时兜底
- **常驻服务**: Railway（`librarian/` 馆员 · `worker/` 标特征、准时派每日任务 · `onboarder/` 接表；essence 和策展在 GitHub runner 上直连中转站，D-100）
- **看板**: Vercel（`dashboard/`）
- **模型调用**: 经中转站，主备切换在 `relay_failover.py`
- **向量索引**: pgvector（阶段 3 启用，尚未启用）

## 进化路径

四阶段，每阶段都有独立 ROI，不强依赖后续阶段：

| 阶段 | 数据门槛 | 方法 | 状态 |
|---|---|---|---|
| 1·描述性 anchor | 几百条 | SQL + LLM 标签 | ✅ 在跑 |
| 2·判别式分类 | 1k+ | LightGBM tabular | 数据量已过线，没上线；内容特征那一层在跑（docs/28） |
| 3·语义融合 | 5k+ | BERT + LightGBM stacking | 数据量刚过线，未启动 |
| 4·因果评估 | 20k+ | CATE / Causal Forest | 远未到 |

参见: [docs/08-evolution-roadmap.md](docs/08-evolution-roadmap.md)

---

# 下半 · 当前事实（2026-12-31 核过）

## 数据现状

| | 2026-12-31 生产库只读查 |
|---|---|
| 笔记总数 | 7,696 |
| 项目数 | 21（14 个每天同步，7 个 `on_demand`） |
| 标着爆、大爆的 | 326 + 149（没剔掉铺评和推算的，不能直接当爆率用） |
| 已标 essence | 7,696（全部） |
| 书架上的经验卡 | 342 |

- 这些数每天在变，要最新的看内部看板 `/console`（要登录）。
- **算爆没爆只用视图 `truth_vault.v_l2_labels`**（D-296）：`notes.tier` 里混着我们自己铺评论堆出来的爆帖。口径怎么来的见 [signal-definitions.md](data-analysis/signal-definitions.md)。
- `on_demand` = 每天那趟跳过（D-047），要手动触发 `daily-sync` 才同步。

## 入库闸 —— 读代码前先读这一段

**这个仓库最要紧的代码不是功能，是闸**。原因：飞书表是运营在手改的，
列会被加、被改名、被清空，而每一种都能静默污染库。这些闸决定了「什么数据进得来、
什么时候算这一轮跑完整了」，改同步脚本之前必须先理解它们。

| 闸 | 管什么 | 出事时的表现 |
|---|---|---|
| **未声明列吸收**（D-055） | 运营新加的列 → 值收进 `raw_extra._undeclared`，**行照常入库** | 收尾一条 `::warning` 列出新列名 |
| **核心列消失**（D-055 反向闸） | `field_mapping` 的键整轮没返回，**且它以前填过** | 红，并点名"像不像改名" |
| **要害字段自检**（D-056） | 整轮产不出某个必备字段（三个指标 / tier / 发布时间 / 内容形态 / 账号） | 红，**不给认领**，红到运营改表为止 |
| **行级隔离**（D-021 / D-052） | 缺正文、抖音行找不到可继承的文案 | 进隔离表；人认领过的转黄（D-053） |
| **对账闸**（D-058） | 没处理成的行里**有没有库里已存在的 note** | 有 → 不盖戳不对账；没有 → 照常对账 |

三条口径值得单独记住：

- **非核心列加了就收着**（owner 定）—— 一个没声明的列不该把整行挡在外面。翻这道闸之前，OKMAN 一列丢过 346 行、ANSHEN 一族列丢过 268 行。
- **要害字段整列空 = 直接红，不给认领** —— 同步跑绿但项目在看板上等于不存在，这种绿比红更坏。
- **「反馈链接」是全库标准列名**（owner 2026-09-16）—— 落后的表把新名**并列声明**成别名，运营改名时同步无感。

⚠️ **改这些闸之前先读 [DECISIONS.md](DECISIONS.md) 的 D-046 ~ D-059**。每一条都是某天同步连红换来的，
并且每一条都有 CI 守卫钉着 —— 守卫断的是**行为**不是源码字符串，改错了会立刻红。

## CI 与守卫

`.github/workflows/ci.yml` 里只写「跑哪个文件」，守卫本身在 `scripts/check_*.py` 和 `scripts/ci/`（跑法见那里的 README），多数直接驱动真的 `main()` 循环。

本仓的守卫纪律（来自 D-051 的教训）：

1. **断行为，不断源码字符串**。断 `assert "xxx" in src` 那种，判据一重构就变空跑。
2. **每条守卫都要反证**：把修复回退掉，确认它**真的会红**，而且红在对应那条断言上。
3. **写了分支就得有用例真的走进去**，否则那段代码是没人验过的。

> 这三条不是形式主义。9 月里有两次是反证才发现守卫是空跑的：一次是 truthy 断言在值退化时照样过，
> 一次是 fixture 根本没走到新写的分支。

## 自动任务（`.github/workflows/`，18 个）

时间是北京时间。前三个由 `tv-worker` 准时派，GitHub 自带的定时晚很多小时才来，发现跑过了就自己退出。

| 文件 | 什么时候 | 干什么 |
|---|---|---|
| `daily-sync.yml` | 每天 10:17 | 飞书到数据库、评论、essence、策展经验卡、各种检查灯 |
| `features-sync.yml` | 每天 20:47 | 给新帖标内容特征 |
| `first-image-sync.yml` | 每天 23:37 | 给新帖的首图标特征 |
| `sync-watchdog.yml` | 每天，上午到中午 | 站在外面查「昨天那几趟成了没有」，再打开一次工作台（D-073、D-274） |
| `workbench-snapshot.yml` | 每日入库跑完之后 | 给 `/console/workbench` 拍当天的快照 |
| `feature-discovery.yml` | 每季第一个月 2 日 11:23 | 找新特征的候选题，只出报告 |
| `ci.yml` | 推送和 PR | Python 守卫、SQL、yaml、看板四组检查 |
| `gate2-run.yml` | 手动，每季 | 季度检验（闸二），默认只出报告 |
| `preflight.yml` | 手动 | 接新表前的只读体检 |
| `onboard-table.yml` | 手动 | 让 `onboarder` 起草新表的对照。**新表别用**，填的坐标会进公开日志（W-69），照 [04-onboarding-sop](docs/04-onboarding-sop.md) 走 |
| `backfill-essence.yml`、`backfill-features.yml` | 手动，花钱 | 把一个项目没标的补完 |
| `recurate-lessons.yml` | 手动，花钱 | 重做经验卡 |
| `first-image-trial.yml` | 手动，花钱 | 首图识别的试跑 |
| `gateway-probe.yml` | 手动 | 看中转站连不连得上 |
| `cover-match.yml`、`audience-dryrun.yml`、`phrase-dryrun.yml` | 手动，只出计数 | 一次性的分析 |

没有守卫钉这张表，改了 workflow 顺手改这里。

## 目录结构

```
truth-vault/
├── README.md              ← 本文件：宪法 + 当前事实
├── HANDOFF.md             ← 现在算数的规矩，本仓跑着什么
├── OPEN-ITEMS.md          ← 全系统唯一的待办
├── DECISIONS.md           ← 全系统唯一的决定日志，只追加；改任何闸之前先查
├── TEAM-UPDATES.md        ← 改到团队用法的更新，说没说过
├── RISKS.md               ← 只有 R-032（密钥清单）还在更新，别的停在 5 月
├── CURRENT_STATE.md、ONBOARDING.md、IMPLEMENTATION_GUIDE.md、MIGRATION_PLAN.md  ← 历史
│
├── docs/                  ← system-overview 是系统入口，working-rules 是动手规矩，其余见下面的导航
├── schemas/               ← 建表和视图的 SQL，每份都能重复执行；哪些要跑、按什么顺序见 scripts/README.md
├── mappings/              ← 每个项目一份字段对照 yaml，加 _template.yaml
├── prompts/               ← 题库和提示词
├── scripts/               ← 同步、标注、策展、检验的脚本；check_*.py 是守卫。说明见 scripts/README.md
│   ├── sync_feishu_notes_to_truth_vault.py   ← 主入口：飞书到数据库，所有入库闸都在这
│   ├── preflight_mapping.py                  ← 接表前的只读体检
│   ├── annotate_essence_pass.py              ← 标 essence
│   ├── curate_flywheel_lessons.py            ← 做经验卡
│   └── codex_gate.py                         ← 合并闸，六个仓都用它
│
├── librarian/             ← Railway：馆员，写稿时挑经验卡
├── worker/                ← Railway：标特征，准时派每日任务
├── onboarder/             ← Railway：起草新表对照
├── dashboard/             ← Vercel：对外看板、内部座舱、工作台
│
├── data-analysis/         ← 历次数据分析和检验报告，带日期，只当当时的结论看
├── sanshengliubu-patches/ ← 通道 1 的旧集成包，停用，别再部署（001 还是 CI 的夹具）
└── autowriter-migrations/ ← 通道 2 的旧集成包，停用；写作台的表以 aw 仓 migrations/ 为准（001–003 还是 CI 的夹具）
```

## 文档导航

系统级的现行文档列在 [system-overview](docs/system-overview.md) 第 12 节。下面只列这个仓自己的。

**弄懂数据**

| 文件 | 用途 |
|---|---|
| [docs/01-architecture.md](docs/01-architecture.md) | 为什么分表层、内核、受众三层 |
| [docs/02-schema-v1.md](docs/02-schema-v1.md) | 每个字段什么意思 |
| [docs/00-START-HERE.md](docs/00-START-HERE.md) | 第 3 节那张图：每张表谁写谁读，有守卫盯着 |
| [docs/05-controlled-vocab.md](docs/05-controlled-vocab.md) | 受控词表 |
| [docs/28-content-feature-layer.md](docs/28-content-feature-layer.md) | 内容特征层和三道闸 |
| [data-analysis/signal-definitions.md](data-analysis/signal-definitions.md) | 爆没爆怎么算，标签哪里不干净。做分析之前先读 |

**接一张新的飞书表**

| 文件 | 用途 |
|---|---|
| [docs/11-feishu-table-setup.md](docs/11-feishu-table-setup.md) | 建哪些列、怎么拿凭证、常见的坑 |
| [docs/04-onboarding-sop.md](docs/04-onboarding-sop.md) | 接入步骤 |
| [docs/03-mapping-protocol.md](docs/03-mapping-protocol.md)、[mappings/_template.yaml](mappings/_template.yaml) | 对照文件怎么写 |

**日常运行**

| 文件 | 用途 |
|---|---|
| [docs/12-daily-sync-troubleshooting.md](docs/12-daily-sync-troubleshooting.md) | 每日入库红了怎么查；§8 是中转站切换 |
| [docs/29-lights-registry.md](docs/29-lights-registry.md) | 每盏检查灯查什么、谁看、修在哪 |
| [scripts/README.md](scripts/README.md) | 脚本怎么跑、SQL 按什么顺序上 |
| [docs/35-workbench.md](docs/35-workbench.md)、[docs/34-first-image-pass.md](docs/34-first-image-pass.md)、[dashboard/README.md](dashboard/README.md) | 工作台快照、首图、看板 |
| [docs/backup-registry.md](docs/backup-registry.md) | 备份表登记 |

**以前的想法和弯路**：[docs/08-evolution-roadmap.md](docs/08-evolution-roadmap.md)（四阶段路径）、[docs/99-rejected-ideas.md](docs/99-rejected-ideas.md)、[docs/archive/](docs/archive/)、[docs/history/](docs/history/)。

## 知道、但还没解决的

待办和日期都在 [OPEN-ITEMS.md](OPEN-ITEMS.md)。这里只列看数的人必须知道的：

- **发布前预测会不会爆（L2）没启动。** 9 月实测过，能挑出最差的一批，挑不准最好的一批，见 [l2-feasibility.md](data-analysis/l2-feasibility.md)。
- **投流和铺评只知道有人标过的。** 投了没标的帖库里看不出来，所以「内容不行」和「没拿到曝光」常常分不开。
- **受众层大多是推断的**，只有一小部分帖有平台给的真实受众数据。
- 有一个老项目的一批「抖音接抖音」笔记进不来，负责人定了不修。
- pgvector 没启用。

---

> 📌 **给下一个接手的人**：这个仓库最贵的东西不是代码，是 [DECISIONS.md](DECISIONS.md) 里一条条「为什么当初那么做」。
> 每一条 Rejected 都是真的试过或者真的算过。改任何闸之前先翻它，你想到的方案很可能已经被试过，并且记了为什么不行。
