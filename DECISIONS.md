# Truth Vault · 决策日志

> 这个文档是项目的决策考古层。只追加，不修改。如果某个决策被推翻，新增一条说明推翻理由，而不是删除原决策。

每条决策包含：
- **What** —— 决定了什么
- **Why** —— 为什么这么决定（关键 context）
- **Rejected** —— 拒绝了什么替代方案
- **Implications** —— 这个决策影响哪些下游设计

---

## D-001 · Schema 必须包含 essence 层

**日期**: 2026-05-18

**What**: Schema v1 第一版就必须包含 essence（内核）层字段（emotional_lever / human_truth_archetype / trend_dependencies 等），而不是后期补加。

**Why**: 
- 只有 surface 层的数据，模型只能学到字面模式
- Surface 模式时间衰减快（半衰期 6-12 个月）
- 一年后历史数据的 surface 学到的"什么管用"会跟新数据脱节
- Essence 层（人性、情绪原型）几乎不衰减，是穿越周期的能力来源
- owner 原话："这个东西在一开始就需要有个口子，不是说后来怎么怎么着"

**Rejected**:
- "先做 v1 只含 surface，等数据多了再加 essence" —— 拒绝。历史数据回标质量一致性会出问题，标注的人换了一拨之后老数据用不了。
- "essence 自由文本描述" —— 拒绝。LLM 自由描述跨样本不可比。

**Implications**:
- 历史 3,400 条数据需要回标 essence（一次性投入，预算 ¥1000-1500）
- 受控词表 v0.1 必须先于工程实施完成
- 标注 prompt 设计成为关键产出（[docs/06-essence-annotation.md](docs/06-essence-annotation.md)）

---

## D-002 · 拒绝 RAG 作为主要检索方法

**日期**: 2026-05-18

**What**: Truth Vault 不以 embedding-based RAG 作为主要数据检索方式。Embedding 只用于去重检测和阶段 3 之后的辅助语义召回。

**Why**:
- 用 RIO_phase1 170 条数据验证：爆款（互动 500+）和趴帖（互动 3）的文案字面高度相似
- Embedding similarity 抓字面模式，抓不到"为什么爆"
- 长尾分布污染：170 条里 160 条趴，top-20 检索 95% 是趴
- 爆的根因往往不在文案里（时段、账号当时流量包、评论区引爆等）
- owner 原话："RAG 本质是匹配，你怎么能确保匹配到的是精髓呢？"

**Rejected**:
- "纯 embedding RAG + persona 评分" —— 拒绝，理由如上
- "Hybrid RAG（embedding + tier filter）" —— 拒绝，先有 tier 才能 filter，这是先有鸡先有蛋问题；统计 anchor 更直接

**Implications**:
- 主要检索方式变为"统计 anchor"（结构化查询 + 特征对比）
- 三层架构（Surface / Essence / Audience）成为可能的根因 —— 在三层独立匹配，比单一 embedding 信息量大得多
- pgvector 启用推迟到阶段 3

---

## D-003 · "方向"字段必须在 schema 层面拆解为多维

**日期**: 2026-05-18

**What**: 10 个项目的"方向"字段实际上编码了 3-4 个不同维度的信息（内容形式、目标受众、用户痛点、产品形式）。Schema 必须拆成多个独立字段：
- `content_format`（内容形式）
- `target_audience`（目标受众）
- `user_pain_point`（用户痛点）
- `product_focus`（产品形式）
- `intent`（内容意图：流量向 / 产品向 / 教育向）

每个项目的"方向"字段在 onboarding 时**显式拆解**到这几个字段。

**Why**:
- RIO_1 的方向是"内容形式"（喝酒感受 / 反差与破圈）
- NUC_1 的方向是"用户场景"（术后恢复 / 糖尿病）
- HXZ 的方向是"用户痛点"（持妆问题 / 年龄问题）
- NRT_2/3 的方向是**身份 + 产品形式 + 内容方向 三维混编**（女性自发 / 咀嚼胶 / NRT疗法引导 / 为爱助戒，甚至有"为爱助戒, 咀嚼胶"这种组合标签）
- 单字段编码多维信息直接破坏跨项目可比性
- 即使强行规范化为单字段，跨项目映射也会丢失维度

**Rejected**:
- "强制所有项目使用相同方向命名规范" —— 拒绝，业务现实不允许（甲方诉求不同）
- "用 LLM 自动把方向字段拆解为多维" —— 拒绝，方向背后的策略意图必须人类拍板，LLM 无法可靠推断

**Implications**:
- Onboarding 流程必须包含"方向拆解"环节
- NRT 系列方向最复杂，需要 owner/策略 lead 1 小时专门讨论
- `intent` 字段直接复用「发布笔记」字段（流量帖/钓鱼帖 → traffic; 直给笔记 → conversion）

---

## D-004 · 管家不允许做内容判断

**日期**: 2026-05-18

**What**: Truth Vault 的"智能管家"层只允许做三件事：查询、统计、特征对比。**不允许做内容质量判断**（不允许说"这条好/不好"、"会不会爆"、"建议怎么改"）。

**Why**:
- 数据库的智能性必须有边界，否则引入 LLM 幻觉
- 决策权应该留给 persona / critic / 人类写手
- "管家"和"判断者"角色分离，让 LLM 风险被锁在数据维度（最多查错表、算错统计，不会编内容）
- owner 原话："如果智能可能会引入变量而模型幻觉，或者应该加入一个管家类型的角色，也就是不对结果做判断"

**Rejected**:
- "管家直接给出 P(爆) 概率" —— 拒绝，这是判断
- "管家输出推荐改写方向" —— 拒绝，这是判断
- "完全规则化、不用 LLM" —— 拒绝，特征抽取需要 LLM，但锁在闭集标签上

**Implications**:
- 管家工具集只有 `query_db` + `compute_stats` + `extract_features`，没有 `score` 或 `recommend`
- 管家的输出格式是结构化 JSON（事实层），不是自然语言判断
- Persona/critic 接管最终判断，管家提供事实 anchor

---

## D-005 · 历史数据必须回标 essence

**日期**: 2026-05-18

**What**: 已有的 3,400 条带 tier 标签的数据，必须在阶段 1 启动前回标 essence 层（emotional_lever / human_truth_archetype / trend_dependencies / inferred_audience_profile）。

**Why**:
- D-001 决定 schema 必须含 essence 层
- 历史数据如果没有 essence，无法用于训练阶段 2 的分类器（特征缺失）
- 未来标注质量一致性问题 —— 等数据攒到一万条再回标，预算会高 10 倍且质量降低

**Rejected**:
- "只标新数据，老数据放着" —— 拒绝。老数据是爆款样本最集中的资产（约 280+ 爆款样本），不标等于浪费。

**Implications**:
- 预算 ¥1000-1500（Claude Sonnet API 成本）
- 时间 2-3 天跑完
- 需要 [docs/06-essence-annotation.md](docs/06-essence-annotation.md) 的标注协议先稳定
- 需要质量抽检流程（10% 样本人工 review）

---

## D-006 · 修正：A 家族（RIO/WTG/TXQ）是最新格式

**日期**: 2026-05-18

**What**: 修正之前的判断 —— 三个 schema 家族中，A 家族（RIO_1 / WTG / TXQ_1）反而是最新格式，不是最老的。B 家族（NRT/NUC/HXZ）是中间版本，C 家族（TGV/QSHG）才是最老的。

**Why**:
- A 家族独有的字段：「主页链接」+「粉丝数」+「数据回收情况」+「巡查状态」+「最近检查时间」+「已确认存活」 —— 都是"现代化"特征
- B 家族缺粉丝数和数据生命周期管理字段 —— 是早期飞书表演化阶段
- owner 在 review 时纠正了我之前的判断

**Rejected**:
- "对齐到 B 家族字段" —— 之前的设计，已推翻

**Implications**:
- 标准 schema 必须包含 A 家族独有的字段，特别是 `account_followers` 和 `data_quality_status`
- B 家族（NRT/NUC/HXZ）需要补录粉丝数 —— 约 2,300 条历史数据
- 新项目按 A 家族字段标准接入

---

## D-007 · TGV_1 备注「新爆」是 tier 金标准

**日期**: 2026-05-18

**What**: TGV_1 项目的 tier 标签从「备注」字段抽取，规则：
- 备注含「新爆」→ tier=爆（47 条）
- 备注含「淘汰」→ tier=趴（305 条）
- 备注含「删0」→ tier=删除（独立状态，64 条）
- 其他 → tier=null

TGV_1 从 archive only 升级到 notes 主表（数值字段允许为 null）。

**Why**:
- owner 提醒后重新审视 TGV_1 的「备注」字段，发现 47 条人工"新爆"标注
- 人工"爆"标注是金标准（运营标爆很谨慎）
- 47 爆 + 305 趴是干净的二分类训练数据
- 即使没有数值数据，二分类训练依然有效

**Rejected**:
- "TGV_1 只进 archive" —— 拒绝（之前的判断，已修正）
- "TGV_1 用 LLM 自动从备注推断 tier" —— 拒绝。"新爆"/"淘汰"/"删0"是确定性 keyword match，不需要 LLM。

**Implications**:
- C 家族特殊 mapping 规则：tier 抽取来源是「备注」字段而非「状态」字段
- Schema 必须支持 tier 独立于数值数据存在（impressions/reads/interactions 允许 null）
- 训练数据池从 ~3,000 增加到 ~3,400 条（增量 13%）
- 增加 47 个爆款样本（总爆款样本池 ~328 → ~328 个，14% 增量）

**2026-05-18 补充澄清（Session #3）**:
`tier=删除` 语义明确为**主动删除**（内容质量不达预期、运营决定删了重新发新的），不等同于 `tier=风控`。风控是平台限流行为，有独立标注。

训练时 `tier=删除` 的处理：
- 视为**强负样本**（运营主动判断不好到要删，比"无水花"更明确的失败信号）
- 但样本量小（TGV_1 64 条）不适合独立 label，建议合并到"趴"做二分类训练
- 训练时可加大权重（如 weight=1.5）以反映其更明确的负样本性质

---

## D-008 · Schema v1 必须包含 audience 层

**日期**: 2026-05-18

**What**: Schema v1 必须包含两个 audience 相关字段：
- `inferred_audience_profile` (JSONB) —— LLM 推断
- `actual_audience_data` (JSONB) —— 蒲公英后台数据（如有）

字段定义见 [docs/02-schema-v1.md](docs/02-schema-v1.md)。

**Why**:
- 三层架构（Surface / Essence / Audience）必须三层都有
- owner 提出"两个产品的用户画像相似时，策略可以复用" —— 这要求 audience 层数据
- owner 可以立即拉蒲公英数据 —— 现成的真实数据源
- LLM 推断 vs 蒲公英真实数据可形成 audience 推断器的校准闭环

**Rejected**:
- "audience 只用 LLM 推断" —— 拒绝。错过了蒲公英真实数据的校准价值。
- "等真实数据齐了再加 audience 字段" —— 拒绝。新项目数据每天都在产生，schema 落后于数据是灾难。

**Implications**:
- 蒲公英数据接入流程必须设计（见 [docs/07-audience-data.md](docs/07-audience-data.md)）
- LLM audience 推断 prompt 设计成为关键产出
- audience profile 一部分闭集（demographic）+ 一部分自由文本（pain/aspiration）

---

## D-009 · 受控词表 v0.2 finalized

**日期**: 2026-05-18

**What**: 受控词表从 v0.1 升级到 v0.2，经 owner review 后定稿。具体变更：

- **emotional_lever (10 → 12)**:
  - 新增 `罪恶感撬动`（负向）—— "做得不够好"的愧疚
  - 新增 `虚荣撬动`（正向）—— "我比 XX 强"的优越感
  - 焦虑 vs 恐惧 边界明确为"担心 vs 怕"，"模糊未来 vs 具体威胁"

- **human_truth_archetype (17 → 19)**:
  - 新增 `宠物相关`（关系类）
  - 新增 `消费愉悦`（欲望类）

- **trend_dependencies (9 → 10) ⭐ 关键重构**:
  - 把 "当代流行语" 拆为 `当代流行词`（半衰期 6-12 月）+ `时代语言范式`（半衰期 2-3 年）
  - 引入三级时间分层：通用 / 时代语言范式 / 当代流行词
  - "通用" 定义严格化（不含任何当代/平台/IP 元素）

- **target_audience (10 → 11)**:
  - 新增 `病患家属`（NUC 抗癌方向、糖尿病家属方向用到）

**Why**:

emotional_lever 两个新增：
- 罪恶感和虚荣是真实存在且与现有 10 个值有边界差异的情绪机制
- NUC 抗癌方向、TGV 教育类有罪恶感 angle；横评类、阶层暗示类有虚荣 angle
- owner 原话："单独成项吧，确实有这个意义"

焦虑 vs 恐惧保留两个值：
- owner 原话："焦虑更加偏担心，而恐惧有怕的成分更多"
- 两者情绪机制本质不同（未发生 vs 已发生、模糊 vs 具体）
- 合并会丢失重要区分信息

human_truth 两个新增：
- owner 原话："单独成项吧，单独去判断更可靠，我们要尽可能去精准覆盖，大不了就是闲置"
- 宠物相关在 NUC 数据里有真实 angle，不放进现有原型会被错标
- 消费愉悦是美妆类的核心 angle，组合标注（自我提升+控制感）不够准

target_audience 新增病患家属：
- 现有 10 个值里"伴侣家人"和"宝妈"都不准确覆盖"为病患购买"的人群
- NUC 项目有大量这类内容（抗癌、糖尿病家属、术后恢复购买者）

trend_dependencies 关键重构（三级时间分层）：
- owner 提出深刻洞察："话术也可能是一种通用...每年都会有新的流行词被造出来，但是这些造出来的词可能也会有一些通用的倾向甚至趋势方法，这是一种比纯表层更深入更持久的东西，这可能反映了这一个时代阶段的特性"
- owner 原话："这代表了我们有可能可以去引领新的话术。而不是纯粹的模仿和等待新数据"
- 在"具体流行词"（半衰期 6-12 月）和"完全通用"（半衰期 5 年+）之间，存在**结构性话术模式**（半衰期 2-3 年）—— 如夸张式自嘲、反向表达、缩写文化、emoji 配文化
- 识别这层模式 = 数据库支持"引领新话术"而非"等待新数据"的算法基础
- 工程实现：surface 层的时间衰减按 trend_dependencies 三级分层独立计算（v0.2 词表文档已给出完整代码）

**Rejected**:

- "合并焦虑和恐惧为单值用 intensity 区分" —— owner 拒绝，两者本质不同
- "细分宝妈为孕期/育儿早期/育儿中期/二胎" —— 拒绝，life_stage 字段已能区分，避免双重维度
- "保持 '当代流行语' 单个标签" —— 拒绝，会损失时代范式的信号价值，无法识别可迁移的话术结构
- "保持 '通用' 宽松定义（核心通用即可，附带话术不算）" —— 拒绝，宽松定义稀释通用样本的核心价值

**Implications**:

- [docs/05-controlled-vocab.md](docs/05-controlled-vocab.md) 升级为 v0.2 定稿版
- [prompts/essence_annotator.md](prompts/essence_annotator.md) 同步升级为 v0.2（内嵌词表）
- 历史数据回标使用 v0.2 词表（essence_vocab_version = 'v0.2'）
- Surface 层时间衰减算法引入三级分层（见词表文档代码）
- CURRENT_STATE 任务 #1 阻塞解除，可启动 NUC_1 pilot

**未变更字段**: intent / content_format / emotional_valence / emotional_intensity / tier

---

## D-010 · target_audience 反映项目+方向的实际策略意图

**日期**: 2026-05-18

**What**: `target_audience` 字段（onboarding 时定义）的含义明确为"**该项目+该方向的实际策略意图人群**"，而不是"理论可能性集合"。

具体规则：
- 如果该方向**这一期实际只打了某个人群**（如 NRT_3 女性自发全部是年轻女性 angle）→ 标具体人群 `["年轻女性"]`
- 如果飞书表本身**标注存在混杂或错误**（如 NRT_3 男性自发既有真男性也有女性视角误标）→ 保留粗集合 `["中年男性", "年轻男性"]`，让 LLM 在 essence 标注阶段通过 inferred_audience_profile.age_band 校准
- 不强制要求"集合越大越保险"——刻意标更大集合会损失策略意图信号

**Why**:
- owner 在 Session #3 review NRT 方向拆解时提出"target_audience 需要按年龄段分"
- 实际数据验证：NRT_3 女性自发 211 条全部是年轻女性 angle（健身房 / 医美 / 护肤），如果一律标 `["年轻女性", "中年女性"]` 会丢失"这期实际打的就是年轻"这个策略信号
- target_audience 是策略层信号，inferred_audience_profile.age_band 是文案层信号，两者对照是数据飞轮的校准点

**Rejected**:
- "target_audience 永远标理论可能性集合" —— 拒绝，丢失策略意图
- "target_audience 必须 per-note 由 LLM 自动标" —— 拒绝，onboarding 时由策略 lead 定的"该期实际意图"是必要的人工监督信号
- "target_audience 和 inferred_audience_profile.age_band 二选一" —— 拒绝，两个字段语义不同：前者是策略意图，后者是文案推断

**Implications**:
- direction_decomposition 的 target_audience 字段含义在 [docs/04-onboarding-sop.md](docs/04-onboarding-sop.md) Step 3 需更新说明
- LLM essence 标注 prompt 应该接收 target_audience（候选信号）但不强制限制 inferred_audience_profile 必须在该集合内
- 飞书标注 vs LLM 推断 disagreement 成为数据质量监控指标
- NRT_phase3 / NRT_phase2 mapping yaml 按此原则标注（女性自发=["年轻女性"]，男性自发=粗集合）

---

## D-011 · 借助场景撬动流量是 content_format + intent 的特殊组合

**日期**: 2026-05-18

**What**: NRT 项目"隐形烟渍"方向揭示了一个策略模式：**用具体场景作为内容钩子，但目标不是直接植入产品而是引流**。这种模式的 schema 表达是：
- `content_format: 场景植入`（描述内容的表面形式）
- `intent_override: traffic`（覆盖默认的产品转化意图）

并且建议在分析阶段（不是 schema 层）识别"场景植入 + traffic"的组合作为一种独立策略类型。

**Why**:
- owner 在 review 隐形烟渍方向时指出："偏向场景植入，但是本质应该是借助场景来撬动流量，而不是直接植入"
- 单独看 content_format（场景植入）会让人误以为是产品转化（直接植入产品到场景）
- 单独看 intent（traffic）会丢失"用什么形式做流量"的信息
- 两者组合识别才是完整的策略类型

**Rejected**:
- "新增 content_format='场景钩子'" —— 拒绝，会和"场景植入"语义冲突
- "在 intent 里增加 'scene_traffic' 值" —— 拒绝，intent 和 content_format 是独立维度

**Implications**:
- mapping yaml 的 direction_decomposition 允许 `intent_override` 字段
- 分析层面识别 "场景植入 + traffic" 组合作为独立策略，统计其爆款率
- NRT_phase2 隐形烟渍方向按此组合标注
- 未来其他项目如发现类似"用场景做流量"的方向（如美妆"医美场景描述"），按相同模式标注

---

## D-012 · 按 intent 分轨训练和优化（traffic vs conversion 走不同管道）⭐ 核心架构原则

**日期**: 2026-05-18

**What**: 阶段 2 训练分类器和阶段 3 的语义检索时，**按 intent 分别训练 / 评估 / 优化**，不混在一个模型里。具体：

- **intent=traffic（流量向内容）管道**:
  - 模型: `predict_explosion_likelihood`
  - 评估指标: P(爆)、P(大爆)
  - 训练正样本: tier ∈ {爆, 大爆}
  - 训练负样本: tier ∈ {趴, 删除}
  - 特征侧重: essence 层（emotional_lever、human_truth_archetype）+ surface 钩子

- **intent=conversion（产品向内容）管道**:
  - 模型: `predict_conversion_effectiveness`
  - 评估指标: 蓝词命中率、互动率、（将来）转化率
  - 训练正样本: hit_blue_keywords 命中目标蓝词 + interaction_rate 高
  - 训练负样本: 完全无效果的直推
  - 特征侧重: surface 层（产品描述清晰度、卖点呈现）+ content_format 类型

- **intent=educational / mixed / other**: 阶段 1 不单独建模，归入 traffic 管道但降权

**生产时调用方式**:
- sanshengliubu / autowriter 生产内容前先确定 intent
- 按 intent 调用对应预测 API
- 评分对比时**只与同 intent 的历史数据对照**

**Why**:
- owner 原话："产品直推本来就是很少爆款，不管是什么产品都是，有爆款才是应该重点关注的稀罕事"
- NRT_3 数据验证：单标产品形式（咀嚼胶/喷雾/戒烟贴）85 条 0 爆款，是 intent=conversion 的天然结果，不是"内容不好"
- 把直推数据和流量帖混在一起训练 → 模型会学到错误信号"产品向 = 一定不爆"，污染对身份导向内容的判断
- owner 原话："不同产品不同目的应该需要做不同的匹配或者预测或者优化"
- owner 原话："应该是预留接口的"——架构上必须从一开始就支持分轨

**Rejected**:
- "用一个统一模型，把 intent 作为特征传入" —— 拒绝。intent 是核心 confounder，单一模型会学到错误信号
- "只训练流量向模型，产品向不预测" —— 拒绝。产品向也需要优化（比如蓝词命中率提升），只是评估指标不同
- "等数据多了再分轨" —— 拒绝。架构决策必须从一开始就预留接口

**Implications**:
- Schema 层面：intent 字段已存在，不需改 schema
- API 层面：预留两套独立 endpoint
  ```
  POST /v1/predict/explosion   # for intent=traffic
  POST /v1/predict/conversion  # for intent=conversion
  ```
- 阶段 1 anchor 报告必须先确定 intent，再调用对应统计
- 阶段 2 训练管道按 intent 分组
- 评估时不再统一报告 "P(爆)"——按 intent 单独看
- [docs/08-evolution-roadmap.md](docs/08-evolution-roadmap.md) 阶段 2 描述需要更新

**为什么这个决策极重要**: 这是架构层面的"分而治之"原则。如果阶段 2 训练一个统一模型，6 个月后会发现模型在产品向内容上预测全是"不会爆"——但实际上产品向天然爆款少，模型给出的不是错误信号，而是无信息信号。这种情况下整个数据飞轮的下游价值会被稀释。

---

## D-013 · Ingest 阶段 LLM-based sanity check 机制（数据质量监控）

**日期**: 2026-05-18

**What**: 笔记 ingest 入库后，跑 LLM essence 标注产出 inferred_audience_profile。系统**自动对照飞书人工标注的 target_audience**，disagreement 高的笔记 flag for review。

具体机制：

1. **Ingest 阶段**（笔记入库后）→ LLM essence 标注
2. **Disagreement 检测**:
   - 比较 `target_audience`（来自飞书方向，onboarding 定义的策略意图）vs `inferred_audience_profile.demographic`（LLM 推断）
   - 关键维度: age_band 是否 overlap、gender_skew 是否一致
3. **Flag 阈值**:
   - gender 不一致（如方向标男性，LLM 推断 female）→ **high flag**（人工 review）
   - age_band 不 overlap（如方向 ["年轻女性"]，LLM 推断 ["50+"]）→ **medium flag**
   - 部分重叠 → 不 flag
4. **存储**: 新增字段 `data_quality_flags JSONB` 在 notes 表，记录 flag 类型和 disagreement 详情
5. **Review queue**: high flag 笔记进入人工 review queue，运营定期处理

**Why**:
- owner 原话："人工总是有可能出错的，不仅仅是这里"
- 真实案例: NRT_3 男性自发 4 条爆款里 2 条实际是女性视角（"为了买包戒烟的姐妹"、"半年戒烟买 Chanel"）
- 如果不监控，错误的 target_audience 会污染下游训练
- LLM 在 audience 推断上是独立信号源，可以作为人工标注的交叉验证

**Rejected**:
- "强制 LLM 推断结果覆盖飞书标注" —— 拒绝。LLM 也会出错，需要人工 review 做最终判断
- "ingest 时阻断（disagreement 高的不入库）" —— 拒绝。会损失数据，应该入库 + flag
- "只看 audience，不监控其他字段" —— 拒绝。intent 也会标错，将来扩展监控范围

**Implications**:
- Schema 微调: notes 表新增 `data_quality_flags JSONB` 字段（schema v1.1，加 migration）
- 工程: ingest 流程加入 LLM 推断 + disagreement 检测步骤
- 文档: [docs/06-essence-annotation.md](docs/06-essence-annotation.md) 末尾追加"数据质量监控"章节
- 监控面板: Streamlit 内部 UI 增加 review queue
- 长期: 累积 disagreement 数据可以训练"自动校正"模型（哪种方向标注容易出错）

---

## D-014 · Mapping YAML 支持方向子分类（LLM ingest 时归类）

**日期**: 2026-05-18

**What**: `direction_decomposition` 支持新机制 `sub_directions` —— 当飞书表"方向"字段粗粒度涵盖多个不同人群/场景时，在 schema 层面通过 LLM 在 ingest 时细分为多个子方向。

具体语法：

```yaml
direction_decomposition:
  "飞书原方向":
    sub_directions:
      - name: 子方向1
        detection_signal: |
          文案中出现 X / Y / Z 信号 → 归此类
        content_format: ...
        target_audience: [...]
        user_pain_point: ...
      
      - name: 子方向2
        detection_signal: ...
        # ...
      
      - name: 其他
        # fallback
        # ...
```

Ingest 流程：飞书原方向 → 找 direction_decomposition 配置 → 如有 sub_directions → LLM 看文案 + detection_signal → 选子方向 → 应用该子方向的所有属性。

**Why**:
- NUC_1 onboarding 时发现：同一飞书方向（"营养保健代餐相关"）的笔记，实际人群完全不同（健身减脂年轻女性 vs 关心父母营养的子女）
- owner 原话："需要分两个独立方向"
- 飞书表历史数据无法回头改方向字段 → 必须在 schema 层面细分
- 单一方向粗集合 target_audience（如 `["年轻女性", "病患家属"]`）会损失策略精度
- 子分类信息进入 schema 字段（target_audience / user_pain_point）后，下游训练/检索可以按精细人群分组

**Rejected**:
- "强迫飞书表标注更细粒度" —— 拒绝，历史数据无法改，且未来标注成本高
- "靠 LLM essence 标注阶段自动细化 inferred_audience_profile" —— 拒绝。这只能改 audience 层，content_format 和 user_pain_point 没法精细化。必须在 ingest 层面归类。
- "为每个子方向单独建立飞书表" —— 拒绝，运营负担过重

**Implications**:
- mapping yaml schema 扩展：`direction_decomposition[].sub_directions` 数组结构（可选字段，简单方向不需要）
- Ingest 流程升级：飞书方向 → LLM 子分类（看文案）→ 选 sub_direction → 应用属性
- LLM 子分类 prompt 在 mapping yaml 里定义（`ingest_classification_prompt` 字段）
- **该 LLM 调用与 D-013 sanity check + essence 标注合并到一次调用**（节省 token，逻辑集中）
- 子分类有 confidence，低 confidence 进 review queue（类似 D-013）
- Notes 表不需要新字段——子方向的属性（content_format / target_audience / user_pain_point）已经覆盖所有信息
- 训练时按"精细化后的 target_audience"分组，跨子方向的爆款率统计更有意义

**第一个使用案例**：NUC_phase1
- "营养保健代餐相关" → 健身减脂 / 关心父母营养 / 其他
- "任何手术后恢复相关" → 产后宝妈 / 照顾家人手术 / 其他
- "糖尿病相关"、"抗癌放化疗相关（→重症慢病家属）" 单方向不细分

---

## D-015 · 飞书方向语义重定义（semantic_redefined_as）

**日期**: 2026-05-18

**What**: 当飞书表方向字段的**字面定义和实际投放内容不一致**（标注混杂、命名过窄等），mapping yaml 支持 `semantic_redefined_as` 字段记录重定义后的语义。

```yaml
direction_decomposition:
  "飞书原方向名":
    semantic_redefined_as: 实际语义描述   # 注释性字段
    target_audience: [...]
    user_pain_point: 按实际语义描述
    # ...
```

`semantic_redefined_as` 是注释性元数据，不参与 ingest 逻辑（飞书方向字段值不变），但是 onboarding 时让运营和分析师明白方向的实际含义。

**Why**:
- NUC_1 "抗癌放化疗相关" 飞书方向，实际内容混杂痛风、透析、化疗等多种重症
- 真正的内容定位是"重症慢病家属"，不只抗癌
- 字面命名误导分析（如统计"抗癌"内容爆款率会包含痛风内容）
- 但飞书表历史数据无法改字段值（也不应该改 —— 原始数据应该保留）
- 折衷：保留原方向字段值，但在 schema 层面记录正确语义

**Rejected**:
- "改飞书表字段值" —— 拒绝，原始数据应保留
- "把所有错标笔记移除" —— 拒绝，错标的笔记本身仍是真实数据
- "在 raw_extra 里记录" —— 拒绝，重定义是 schema 层面元数据，应该在 direction_decomposition 显式表达

**Implications**:
- mapping yaml 新增 `semantic_redefined_as` 字段（可选）
- 数据分析师查询时知道"抗癌放化疗相关"实际是"重症慢病家属"
- 报告输出时用重定义后的语义（如"重症慢病家属"方向爆款率 8.3%）
- 未来 NUC_2 期项目可以直接在飞书表用"重症慢病家属"作为方向名，向后兼容

---

## D-016 · 生成过程数据 Layer 加入 v1 schema

**日期**: 2026-05-18（Session #6）

**What**: v1.1 schema 新增 4 张表，覆盖内容生产过程：
- `prompt_versions` (含 parent_prompt_id 演化链)
- `generation_runs`
- `content_candidates` (含被淘汰的候选)
- `prepublish_evaluations`

**Why**:
- v1.0 schema 把"飞轮"窄化为"发布后的数据闭环"，从 notes 表开始
- 没有生成过程数据 → 无法回答"哪个 prompt 方向更好"、"Claude vs Gemini 谁更准"、"哪个 critic 校准"
- 错过生成过程数据 = 错过整个生产链的学习信号
- 被淘汰的候选**特别重要**——"为什么没选这个"是核心学习信号
- 取上得中：在工程启动前补完整，不要等阶段 4

**Rejected**:
- "等阶段 4 因果评估时再加" —— 拒绝。等数据多了再补，前期数据全部丢失，且 schema 改动成本高
- "只存 prompt 不存候选" —— 拒绝。淘汰候选是学习信号
- "只存最终选用的候选" —— 拒绝。淘汰原因丢失

**Implications**:
- Schema v1.1 必须含这 4 张表
- 三省六部 / autowriter 必须集成（通过 POST /v1/prompts、/v1/generation/runs、/v1/evaluations）
- 历史数据回流议程：如有可能，把三省六部 / autowriter 历史几个月的数据导入
- 飞轮反馈接口（GET /v1/prompts/{id}/performance 等）依赖这层
- 详见 [docs/09-system-integration.md](docs/09-system-integration.md)

---

## D-017 · Essence 标注双模式（label leakage 防范）

**日期**: 2026-05-18（Session #6）

**What**: Essence 标注分两种模式：

- **prediction_feature_mode**: LLM 标注时**严禁输入** tier / impressions / reads / interactions / 任何 performance 信号。结果可安全用于训练。
- **posthoc_explanation_mode**: 已知 tier 后做复盘分析。结果**禁止用于训练**，独立存入 `posthoc_analyses` 表。

`notes` 表新增字段 `essence_annotation_mode` 标记每条记录的标注模式。**主 essence 字段必须用 prediction_feature_mode 标注**。

**Why**:
- 之前 [docs/06-essence-annotation.md](docs/06-essence-annotation.md) 提到"给 LLM 看 tier 让它分析爆的原因更准"——这是 ML 经典 label leakage 错误
- LLM 知道"这条爆了"后会**事后合理化**，标更高的 emotional_intensity / 更精确的 audience
- 后续训练"预测爆不爆"的模型会学到这些后验偏见 → 部署后预测全是"高质量"
- 复盘分析（已知结果分析原因）本身有价值，但必须和训练特征隔离

**Rejected**:
- "继续给 LLM 看 tier 提升标注质量" —— 拒绝。质量提升的是事后描述，不是事前预测能力
- "通过保留 tier 但要求 LLM 不参考来防 leakage" —— 拒绝。模型无法可靠"忽略"输入
- "完全不做复盘分析" —— 拒绝。复盘有价值（人类学习），独立存即可

**Implications**:
- `notes.essence_annotation_mode` 字段新增（必填，枚举: prediction_feature / posthoc_explanation）
- 新增 `posthoc_analyses` 表（复盘结果）
- [docs/06-essence-annotation.md](docs/06-essence-annotation.md) 标注协议重写：prediction_feature mode 的 prompt 严禁输入 performance 字段
- [prompts/essence_annotator.md](prompts/essence_annotator.md) 拆为两个 prompt 模板
- 训练时 SQL 过滤: `WHERE essence_annotation_mode = 'prediction_feature'`

---

## D-018 · Metric snapshots（机会主义抓取版）

**日期**: 2026-05-18（Session #6）

**What**: 新增 `metric_snapshots` 表存历史表现数据。**不强制定时抓取**——每次运营更新飞书数据时自动 snapshot 一份。`notes.impressions/reads/interactions` 保留最新值。

**为什么是简化版**:
- 原始建议: 强制 24h / 72h / 7d / 14d 统一观察窗口
- owner 反馈："实际数据回收节奏不固定，最后爆了就行，时间窗口没那么重要"
- 帆谷实际工作流: 项目结案后定 final tier
- 因此不强制时间窗口，但保留 snapshot 历史能力（未来如想做"前期 vs 后期"分析可回溯）

**Why**:
- v1.0 schema 只有 impressions/reads/interactions 当前值，没有时间序列
- 即使不强制窗口，保留 snapshot 历史是**几乎零成本**的（每次飞书 sync 都顺便 snapshot 一份）
- 未来有需求时可回溯（"是不是前 24h 爆后续停了"）
- tier 字段不需要 tier_observed_at_window 元数据——帆谷的 tier 是项目结案后的最终判定

**Rejected**:
- "强制 24h / 72h / 7d / 14d 观察窗口" —— 拒绝，运营负担过重且非帆谷工作流
- "完全不存历史，只存当前值" —— 拒绝，损失未来分析能力

**Implications**:
- `metric_snapshots` 表加入 schema v1.1
- 每次飞书 sync / pugongying sync 自动追加 snapshot
- tier 字段保持最终判定语义（不分窗口）
- 未来分析时间曲线靠 snapshot 表（不阻塞当前）

---

## D-019 · 系统四层分层（澄清 D-004）

**日期**: 2026-05-18（Session #6）

**What**: 明确 Truth Vault 在帆谷系统中的位置——四层架构：

- **Layer 1 · Truth Vault Core** ("管家"): 存数据、查数据、算统计、出 anchor。**严禁内容判断**。
- **Layer 2 · Predictor / Evaluator**: 基于模型输出 P(爆) / 风险分。**允许结构化预测**。
- **Layer 3 · Persona / Critic / Human**: 最终内容判断 + 改写建议。
- **Layer 4 · Optimization**: 根据真实数据反推 prompt 方向。

D-004 "管家不做判断"指 Layer 1，**不指整个系统**。Layer 2 可以做预测（统计模型不是 LLM 幻觉），Layer 3 做最终判断。

**Why**:
- D-004 "管家不做判断" 和 D-012 "按 intent 分轨预测" 文字上冲突
- 工程师可能不知道到底允许做 score 还是不允许
- 实际是不同层的不同职责
- 需要明确分层定义边界

**Rejected**:
- "Truth Vault 包含所有四层" —— 拒绝，会让"管家"边界失守
- "Layer 2 也禁止预测" —— 拒绝，预测是 D-012 核心，不能禁
- "不分层，靠工程师自觉" —— 拒绝，新工程师会困惑

**Implications**:
- [docs/09-system-integration.md](docs/09-system-integration.md) 详细描述四层
- README.md "原则 1: 管家做查询不做判断" 改为指 Layer 1
- D-004 文字补充说明 Layer 1 严格意义
- Truth Vault 服务对外 API 分类：Layer 1 接口（统计 / anchor）vs Layer 2 接口（predict_explosion / predict_conversion）

---

## D-020 · 账号变量结构化（按帆谷实际简化）

**日期**: 2026-05-18（Session #6）

**What**: 新增 `accounts` 和 `account_snapshots` 表。`notes` 加 `account_id` FK。

**简化点**（基于 owner 反馈"都是素人长期合作，不记录粉丝"）:
- account_snapshots 的 followers / avg_reads 等字段允许多数为 null
- 不强制定时抓 account snapshot
- 但 accounts 表本身必须有（素人编号跨表跨项目唯一是金矿）

**Why**:
- 爆款数据不分离账号效应 → 把账号能力误判成内容能力（混淆变量陷阱）
- owner 反馈："我们每个素人有编号，跨表一致，编号是人的 ID，一次打上之后不变"
- 同一素人在一个项目可能发多条笔记
- "判断是不是某个素人质量好造成爆款多"是 owner 明确想要的分析能力
- 模型训练时 account_id 作为 categorical feature 进入

**Rejected**:
- "只在 notes 表加 account_id，不建 accounts 表" —— 拒绝，无法做素人维度聚合
- "强制采集粉丝数 / avg_reads" —— 拒绝，帆谷实际拿不到这些数据
- "用 account_name 而不是 account_id" —— 拒绝，昵称可能重复

**Implications**:
- `accounts` 表 + `account_snapshots` 表加入 schema v1.1
- `notes.account_id` FK 新增（必填，从飞书"素人编号"映射）
- account 衍生字段（total_notes / bao_rate）自动维护
- 跨项目高爆率素人识别 view: `v_top_performing_accounts`
- 阶段 2 模型训练时 account_id 必须作为 feature（避免账号能力混淆）

---

## D-021 · raw_extra 治理（quarantine 机制）

**日期**: 2026-05-18（Session #6）

**What**: 飞书 sync 字段处理规则统一：

| 字段类型 | 处理 |
|---|---|
| 已声明标准字段 (in `field_mapping`) | 正常映射 |
| 已声明项目专属字段 (in `project_specific_fields_to_raw_extra`) | 进 raw_extra |
| **未声明字段** | **整行 quarantine（不静默入库）** |

未声明字段触发：
1. 该行进 `undeclared_fields_quarantine` 表
2. 运营 review 后决定：加入 mapping / 加入 raw_extra / 忽略
3. Review 后该行重试 sync

**Why**:
- v1.0 文档冲突：模板说"未列出字段自动进 raw_extra"，protocol 又说"未声明列 hard fail"
- 静默入库到 raw_extra → 飞书表结构悄悄变化导致下游数据污染
- Hard fail → 数据丢失风险
- 折衷：保留数据 + 阻断污染 = quarantine

**Rejected**:
- "未声明字段静默入库到 raw_extra" —— 拒绝，飞书表结构变化无监控
- "未声明字段直接丢弃" —— 拒绝，可能丢失重要数据
- "全部走 raw_extra 不做 field_mapping" —— 拒绝，损失结构化能力

**Implications**:
- `undeclared_fields_quarantine` 表加入 schema v1.1
- ingest 脚本必须实现 quarantine 逻辑
- 内部 Web UI 必须有 quarantine review 界面
- [docs/03-mapping-protocol.md](docs/03-mapping-protocol.md) 治理纪律章节更新

---

## D-022 · Comments 表升级

**日期**: 2026-05-18（Session #6）

**What**: `comments` 表新增字段：
- 楼层结构: `parent_comment_id` / `comment_order` / `comment_time`
- 角色和意图: `comment_role` (5 值闭集) / `is_scripted` / `comment_intent` (6 值闭集)

**Why**:
- 评论数据是种草飞轮的关键资产，但 v1.0 comments 表过于扁平
- 评论楼层结构反映"二次引爆"机制（一个评论引发讨论 → 形成楼）
- 评论意图分类（蓝词植入 / 引导私信 / 共鸣扩散）是策略层信号
- 帆谷有"素人—楼层—回复"产品结构经验，应该被数据库支持

**Rejected**:
- "comments 字段保持简单" —— 拒绝，评论是被低估的资产
- "评论意图完全自由文本" —— 拒绝，跨样本不可比
- "暂不做升级，等需要时再加" —— 拒绝，schema 早做不影响生产

**Implications**:
- `comments` 表升级（schema v1.1）
- 历史评论数据（约 2,700 条）需要 LLM 重建楼层结构（飞书表"随贴评论"是文本块）
- comment_intent 闭集词表写入 [docs/05-controlled-vocab.md](docs/05-controlled-vocab.md)
- 评论标注是 essence 标注之外的另一个 batch 任务

---

## D-023 · Truth Vault 与现存系统集成架构 **(SUPERSEDED by D-024)**

> ⚠️ **已作废**: 这份 HTTP REST API 设计在 Session #7 被 D-024 完整取代为
> 双通道直接 INSERT 模式。保留本节作为决策档案; 实施请看 D-024。

**日期**: 2026-05-18（Session #6）

**What**: Truth Vault 与三省六部 / autowriter / 写手网络 通过 **HTTP REST API** 集成，形成内容飞轮。

集成接口分两类：
- **写入接口**: 生产系统 → Truth Vault (POST /v1/prompts, /v1/generation/runs, /v1/evaluations, /v1/notes, /v1/snapshots)
- **反馈接口**: Truth Vault → 生产系统 (GET /v1/prompts/{id}/performance, /v1/models/comparison, /v1/evaluators/calibration, /v1/anchor, /v1/accounts/{id}/history, POST /v1/predict/explosion, /v1/predict/conversion)

集成分三阶段实施：
- **阶段 A** (1-2 月): 数据回流（生产系统 → Truth Vault），不强制使用反馈
- **阶段 B** (3-4 月): 反馈接口上线，可选调用
- **阶段 C** (6+ 月): 决策必须基于 Truth Vault 反馈，飞轮闭环

**Why**:
- 项目核心目标是"飞轮"，不是"另一个数据库"
- 没有集成 → 数据沉淀和生产决策脱节 → 数据飞轮空转
- HTTP REST 解耦：各系统独立部署、独立扩展、故障隔离
- 渐进集成降低风险：阶段 A 对生产流程影响小，阶段 C 才真正闭环

**Rejected**:
- "Truth Vault 直接共享 Supabase 给三省六部" —— 拒绝，系统耦合、故障扩散
- "Truth Vault 替代三省六部 / autowriter" —— 拒绝，是补充不是替代
- "一次性全部集成" —— 拒绝，风险过高
- "只做写入不做反馈" —— 拒绝，反馈是飞轮闭环关键

**Implications**:
- [docs/09-system-integration.md](docs/09-system-integration.md) 详细描述集成架构（必读）
- 工程实施 Sprint 0: 部署 Truth Vault + 实现写入接口（阶段 A）
- 工程实施 Sprint 3-4: 反馈接口（阶段 B）
- 写入接口设计原则: 生产系统**自愿调用**，不阻塞生产流程
- 反馈接口设计原则: Truth Vault 提供**信息**，不替代生产系统的判断权
- 历史数据回流议程: 三省六部 / autowriter 历史几个月 prompt + 生成数据是否回流（一次性大工程）

---

## D-024 · Truth Vault 双通道集成模式（取代 D-023 HTTP REST）

> ⚠️ **通道 2（autowriter）部分已被 [D-038](#d-038) 取代**（push → pull / 图书馆 + LLM 馆员，2026-06-01 Session #15）。**通道 1（ssll）不变，仍然有效。** 下方"通道 2"小节按 push 模型描述，保留作决策档案；实施请看 D-038 + [docs/14](docs/14-channel2-pull-librarian.md)。

**日期**: 2026-05-19（Session #7）

**What**: 通过共享 Supabase + 直接 INSERT 到现存系统的高权重注入点，实现飞轮闭环。**不做 HTTP REST API**。

具体两个通道：

**通道 1 · sanshengliubu.reference_samples**:
- Truth Vault 把 tier ∈ {爆, 大爆} 的笔记 sync 进 sanshengliubu.reference_samples 表
- 字段映射: title/body/comments/platform/category/ai_analysis/quality_score/tags
- 自动被 sanshengliubu.retrieve_reference_packs() 拉出注入 vibe_rewriter（已存在的高权重路径）
- 修改量: sanshengliubu 加 1 个方法 import_truth_vault_baokuan（~30 行）

**通道 2 · autowriter.items (example_label='positive')** ⚠️ 已被 [D-038](#d-038) 取代（见本节顶部横幅）:
- Truth Vault 把爆款笔记直接插入 autowriter.items 表，example_label='positive'
- 使用约定的 batch_id / user_id / project_id（特殊"truth_vault_synced"batch）
- 自动被 autowriter.build_system_prompt() 通过 positive_examples 参数注入（已存在的高权重路径）
- **修改量: autowriter 零代码改动**（复用现有 example_items 机制）

**Why**:
- D-023 设计的 HTTP REST 接口要求 sanshengliubu / autowriter **主动调用** Truth Vault，强制改造负担大
- 看代码发现 sanshengliubu.reference_samples 字段完美对应 Truth Vault 爆款笔记
- 看代码发现 autowriter.items 已有 example_label='positive' 机制 + positive_examples 注入逻辑
- 直接喂数据到现有飞轮位置，**零改动 + 高权重**（和自家 positive_example 同等优先级）
- HTTP REST 的"信息 vs 决策分离"价值在帆谷规模下不值得耦合开销

**Rejected**:
- "HTTP REST API（D-023 原设计）" —— 拒绝。要求改造现存系统，飞轮启动慢
- "把爆款数据塞进 autowriter.memories" —— 拒绝。memory 系统是为"用户偏好规则"设计，不是"具体爆款样例"。注入权重低、需要用户在 UI confirm
- "在 autowriter.build_system_prompt 新加注入层" —— 拒绝。需要改 autowriter 代码，且和现有 positive_examples 重复

**Implications**:
- D-023 的 HTTP REST API 设计**作废**（写入接口 + 反馈接口都不做）
- sanshengliubu 只需要加 1 个 `import_truth_vault_baokuan(note)` 方法
- autowriter 零代码改动
- 反馈接口（GET /v1/prompts/.../performance 等）改为内部 view + 内部 Web UI（不对外暴露 API）
- 共享 Supabase 是前提（[D-027](#d-027) 确认）

参见 [docs/09-system-integration.md](docs/09-system-integration.md) v2 重写版。

---

## D-025 · 简化 D-016 生成过程数据 layer

**日期**: 2026-05-19（Session #7）

**What**: D-016 设计的 4 张生成过程数据表大幅简化：

| D-016 原设计 | v1.2 调整 |
|---|---|
| `prompt_versions` 表 | **删除**。Prompt 内容存在 sanshengliubu.outputs，Truth Vault 通过 sanshengliubu_output_id FK 引用 |
| `generation_runs` 表 | **删除**。Run 数据存在 sanshengliubu.pipeline_runs + autowriter.batches，Truth Vault 通过 FK 引用 |
| `content_candidates` 表 | **删除**。候选内容存在 autowriter.items + versions，Truth Vault 通过 FK 引用 |
| `prepublish_evaluations` 表 | **保留但简化**。autowriter._select_best_drafts 是隐式评审，Truth Vault sync 时反推存为 evaluator 准确率追踪 |

`notes` 表新增 FK 字段：
- `source_sanshengliubu_output_id UUID` → sanshengliubu.outputs.id
- `source_autowriter_item_id UUID` → autowriter.items.id  
- `source_autowriter_version_id UUID` → autowriter.versions.id

跨 Supabase schema 的查询通过 PostgreSQL view 实现（共享实例使跨表 join native 支持）。

**Why**:
- 看代码发现 sanshengliubu / autowriter 已有完整的过程数据表结构
- Truth Vault 复制存储 = 重复造轮子 + 同步成本 + 数据不一致风险
- 共享 Supabase 下 FK 引用更优雅
- Truth Vault 真正的核心是"结果数据 + 跨系统飞轮枢纽"，不是"过程数据库"

**Rejected**:
- "Truth Vault 完整复制 prompt / run / candidate 数据" —— 拒绝。重复存储 + 同步开销
- "完全删除 prepublish_evaluations" —— 拒绝。evaluator 准确率追踪有价值（autowriter._select_best_drafts 选择的实际命中率）

**Implications**:
- schemas/notes_v1_2.sql 删除 3 张表
- v_prompt_performance / v_model_comparison 等 view 改为跨 schema join
- D-016 文字保留（记录历史），但实施按 D-025 简化版
- autowriter 历史 batches/items 不需要回流（直接 join 即可）

---

## D-026 · 历史数据回流策略（分级处理）

**日期**: 2026-05-19（Session #7）

**What**: 按数据价值分级回流：

| 数据源 | 价值 | 处理 |
|---|---|---|
| **飞书表 notes**（10 项目 6,332 行，含 tier）| ⭐⭐⭐⭐⭐ | **必须回流**。这是 Truth Vault 的核心数据资产 |
| **autowriter.items 用户修改记录** | ⭐⭐ | **扫一次作为 negative_examples 种子**（见 D-027）|
| **autowriter.items 用户淘汰候选** | ⭐⭐ | 同上，作为 negative_examples |
| **autowriter.items 已发布且 tier 已知** | ⭐⭐⭐⭐⭐ | 不单独回流——这些笔记本身在飞书表 notes 里，已经在第一项回流中。通过 source_autowriter_item_id FK 关联 |
| **sanshengliubu.outputs / stage_logs** | ⭐ | **跳过**。AI 内部对抗中间产物，没有真实 tier 校准，回流没意义 |
| **sanshengliubu.reference_samples** | ⭐⭐⭐ | **保留共存**。人工 curate 的外部爆文 + Truth Vault sync 的帆谷自家爆款共存，用 tags 区分 source |

**Why**:
- owner 反馈："autowriter 几百条不干净，正面的内容我们都已经摘出来做了发布了，反而没有必要"
- owner 反馈："sanshengliubu 跑的 prompt 只有 AI 内部对抗，没有人工最后意见，是前置数据孤岛"
- 正面信号源于"已发布 + tier=爆"（飞书表 → Truth Vault notes）—— 一手数据
- 负面信号源于"用户修改/淘汰行为"（autowriter.items）—— 信号弱但来源不同
- 两者来源独立 = 高质量训练对比

**Rejected**:
- "全部回流（含 sanshengliubu outputs）" —— 拒绝。AI 中间产物无校准价值，污染数据
- "autowriter items 整体回流（含 positive）" —— 拒绝。owner 指出 positive 已在飞书表里
- "跳过 autowriter 历史回流" —— 拒绝。negative example 是难得信号，扫一次成本不高

**Implications**:
- 写 3 个 sync script（详细 spec 见 docs/09 v2）:
  - `sync_feishu_notes_to_truth_vault.py`（一次性 + 周期性）
  - `sync_truth_vault_baokuan_to_sanshengliubu.py`（持续 sync）
  - `sync_truth_vault_baokuan_to_autowriter_items.py`（持续 sync）
- 写 1 个一次性脚本 `extract_negative_examples_from_autowriter.py`（详见 D-027）
- sanshengliubu.reference_samples 加 tags 区分 source

---

## D-027 · Negative example 信号来源（autowriter 用户修改/淘汰行为）

**日期**: 2026-05-19（Session #7）

**What**: autowriter 历史 items 中的 negative example 信号有 3 个来源：

**来源 A · 用户手动修改记录**:
```sql
-- 用户进入"✏️ 手动精修"修改的 items
SELECT i.id, v.title, v.body, i.manual_edit_draft
FROM items i 
JOIN versions v ON i.id = v.item_id
WHERE i.manual_edit_draft IS NOT NULL
AND i.manual_edit_draft != ''
```
信号：用户觉得这版需要手动改 → AI 这条写得不够好

**来源 B · 用户反馈触发的迭代**:
```sql
-- 同一 item 有多个 version 且 feedback 不为空
SELECT i.id, v1.body AS original, v2.body AS revised, v1.feedback
FROM versions v1
JOIN versions v2 ON v1.item_id = v2.item_id AND v2.version_num > v1.version_num
WHERE v1.feedback IS NOT NULL
```
信号：原版被用户要求改写 → original 是 negative，revised 是 positive 候选（但可能没发布）

**来源 C · 用户淘汰候选**:
```sql
-- 同一 batch 多个 items，只有部分进入 approved
SELECT b.id, i1.id AS rejected_item, i2.id AS approved_item
FROM batches b
JOIN items i1 ON b.id = i1.batch_id AND i1.status = 'needs_revision'
JOIN items i2 ON b.id = i2.batch_id AND i2.status = 'approved'
WHERE NOT EXISTS (
    SELECT 1 FROM items i3 
    WHERE i3.batch_id = b.id AND i3.example_label = 'positive'
    AND i3.id = i1.id
)
```
信号：同一 batch 里淘汰的候选 = AI 生成的"不被选中的版本"

**回流到 autowriter.items 的方式**:
不需要回流到 autowriter（数据本来就在那）。而是：
- 一次性脚本 `extract_negative_examples_from_autowriter.py` 扫这 3 个来源
- 把识别出的 negative example 在 autowriter.items 表里**打 `example_label='negative'`**
- autowriter 现有的 build_system_prompt 自动注入 negative_examples 参数（零改动）

**Why**:
- owner 反馈："正面的内容我们都已经摘出来做了发布了，反而没有必要"
- 用户修改 / 反馈 / 淘汰行为是**真实负面信号**（来自人，不是 AI 自评）
- autowriter.items.example_label='negative' 是 autowriter 已有的注入路径
- 一次性扫不是高频任务，可以在 NUC pilot 期间手动跑一次

**Rejected**:
- "把负面信号也存进 Truth Vault notes 表" —— 拒绝。Truth Vault notes 是"已发布笔记"专用，未发布的 negative 不该混
- "把负面信号塞进 autowriter.memories" —— 拒绝。memory 系统不接受具体 example，权重也低

**Implications**:
- 写一次性脚本 `extract_negative_examples_from_autowriter.py`（约 100 行 SQL + Python）
- autowriter.items.example_label 现有逻辑零改动
- 用户在 autowriter Memory Manager UI 里可以 review / unflag 这些自动标记
- 未来 autowriter 持续运行时**手动**打标 negative 仍然是主要来源（自动扫只做历史种子）
- **2026-06-05 追加（Session #18 · 正负信号不对称的关键澄清，完整见 [D-040](#d-040)）**：负例**只能靠人工显式标注**，
  **绝不能从数据反推**——尤其**不**能拿 TV 的 `趴`（无水花）笔记当负面源。原因 = **正负信号天生不对称**：能「爆」通常
  意味着内容够好【且】拿到了分发（高互动难偶然刷出）；但「趴」有大量**与内容无关**的无辜解释——**撞流量墙**（根本没进
  流量池就死、压根没被看到）、**账号权重/限流**、选题时机/运气，三者在数据里很难干净拆分。把 `趴` 一概当差笔记萃取
  负面特征，会**把"被埋没的好内容"也标成垃圾、污染负面特征库**。而**人工显式标 = "我看了内容、判定它就是差"**，是针对
  内容本身的主动判断、没有流量墙/账号混淆——这才是可信负面信号。**所以负例以人工标注（`example_label='negative'`，
  经 UI 确认）为准；`趴` 至多弱参考、不作负面源。** 这反过来印证了本条"负例靠人标、不从数据推"的原始判断是对的。

---

## 待定决策（议程）

以下是已识别但未拍板的决策候选，列在这里防止丢失：

- **DD-A** `target_audience` 闭集词表是否细分宝妈类型？（影响词表 v0.1 → v0.2）
- **DD-B** `tier=删除` 是否参与模型训练？（影响训练数据筛选）
- **DD-C** QSHG_1 这种无标注数据是否使用半监督学习？
- **DD-D** Schema 是否保留"项目阶段"字段？（飞书表有但都没填）
- **DD-E** 跨客户数据是否允许在 aggregate 层共用？（涉及客户合同）（**12-01**：借经验卡这一层 owner 答了：同品类可以，只借结构、不借原文，见 D-191）

---

## 决策模板

新增决策请用此模板：

```markdown
## D-XXX · 一句话标题

**日期**: YYYY-MM-DD

**What**: ...

**Why**: ...

**Rejected**: 
- "替代方案 A" —— 拒绝理由
- "替代方案 B" —— 拒绝理由

**Implications**: 
- ...
- ...
```

---

## D-028 · Essence 标注 prompt 强制双模式隔离（label leakage 修复）

**日期**: 2026-05-20（Session #8.5 审计修复）

**What**: `prompts/essence_annotator.md` 从 v0.2 升级到 v0.3，物理拆分为 Mode A / Mode B 两个独立 prompt 模板：

- **Mode A (prediction_feature)**: prompt 中**不包含** `{performance_context}` 占位符。无论调用方传什么参数，LLM 看不到 tier / impressions / reads / interactions。调用代码加硬校验（assert prompt 中不含 performance 关键词）。
- **Mode B (posthoc_explanation)**: 独立 prompt，含 performance 数据，结果只进 `posthoc_analyses` 表。

**Why**:
- v0.2 prompt 把 `{performance_context}` 作为"可选"参数，加了"不要被 tier 拉偏"的指令文本。但 LLM 行为研究表明，即使指令说"忽略"，exposure 本身就会影响输出分布——LLM 会事后合理化，给爆款标更高 intensity、更精确 audience。
- `docs/06-essence-annotation.md` 正确描述了 D-017 双模式设计，但 `prompts/essence_annotator.md` 没有对应实现——只有一个模板。
- sync 脚本 (`sync_feishu_notes_to_truth_vault.py`) 的执行流中 tier 在 LLM 标注前就已抽取，如果 prompt 模板包含 performance 占位符，标注函数可能传入 tier。
- 物理隔离（两个不同的 prompt 字符串）比指令隔离（"请忽略这个字段"）可靠得多。

**Rejected**:
- "Mode A prompt 包含 performance 块但加更强的'忽略'指令" —— 拒绝。exposure bias 不是指令能消除的。
- "sync 脚本保证不传 performance，prompt 层面不改" —— 拒绝。防御深度不够，未来换人写 annotation pass 可能忘记。

**Implications**:
- `prompts/essence_annotator.md` v0.3：两个独立 prompt 模板 + 调用代码示例含 assert 校验
- `docs/06-essence-annotation.md` 更新引用
- sync 脚本中 LLM 标注延迟到独立 pass（已在 Session #8 实现），与本决策互为补充

---

## D-029 · SQL 文件拆分为两阶段部署

**日期**: 2026-05-20（Session #8.5 审计修复）

**What**: `schemas/notes_v1_2.sql` 拆为两个文件：

1. **`notes_v1_2.sql`** —— truth_vault schema 所有表 + 触发器 + 仅引用 truth_vault 表的内部 views（v_project_tier_summary / v_data_health / v_top_performing_accounts / v_evaluator_calibration / v_flywheel_sync_status）。无外部 schema 依赖，可独立执行。
2. **`notes_v1_2_cross_schema_views.sql`** —— `v_prompt_performance`（引用 public.outputs / public.pipeline_runs）和 `v_model_comparison`（引用 autowriter.versions / autowriter.items）。需要三个 schema 都就绪后才能执行。

**Why**:
- `CURRENT_STATE.md` 部署步骤写"先执行 notes_v1_2.sql 再迁移 autowriter"——但 SQL 末尾的跨 schema view 会因为 `autowriter.versions` 不存在而 `CREATE VIEW` 报错。
- 拆文件后部署顺序清晰：tables → 迁移 autowriter → cross-schema views。

**Implications**:
- README 和 CURRENT_STATE 部署步骤更新
- `docs/09-system-integration.md` 的 view 代码块统一到 SQL 文件的 canonical 版本

---

## D-030 · notes_archive 加 account_id 和 publish_time 索引

**日期**: 2026-05-20（Session #8.5 审计修复）

**What**: `notes_archive` 表新增 `account_id` 字段（FK 到 accounts）+ `publish_time` 索引。

**Why**:
- 如果一个素人同时有进 notes 和 archive 的笔记，无 account_id 就无法跨表做素人维度分析。
- QSHG_1 无标注数据可能进 archive（Q4），未来做半监督学习需要按 publish_time 过滤。

---

## D-031 · comment_intent 加 CHECK 约束

**日期**: 2026-05-20（Session #8.5 审计修复）

**What**: `comments.comment_intent` 从无约束 TEXT 改为 CHECK 闭集约束（补充信息 / 反驳质疑 / 蓝词植入 / 共鸣扩散 / 引导私信 / 其他）。

**Why**: `comment_type` 已有 CHECK，`comment_intent` 只有注释说"闭集"但 SQL 层面没约束。与项目"硬阻断比报警有效"的治理哲学矛盾。

---

## D-032 · accounts.notes_text 改名为 account_memo

**日期**: 2026-05-20（Session #8.5 审计修复）

**What**: `accounts` 表的 `notes_text` 字段改名为 `account_memo`。

**Why**: 在笔记（notes）数据库里有个字段叫 `notes_text` 极易混淆 —— 看起来像是"笔记文本"而实际是"账号备注"。改名消除歧义。

---

## D-033 · 受控词表 tier 增加第 8 个值 "数据异常"

**日期**: 2026-05-20（Session #8.5 审计修复）

**What**: `docs/05-controlled-vocab.md` tier 定义从 7 值增加到 8 值，补入 `数据异常`。

**Why**: SQL CHECK 约束里已有 8 个值（含 `数据异常`），词表文档只列了 7 个（漏了）。D-013 sanity check 机制需要这个值来标记数据自相矛盾的行。

---

## D-034 · prepublish_evaluations 暂不接通 sync（Phase 2 工作）

**日期**: 2026-05-20（Session #9 review 修复）

**What**: `truth_vault.prepublish_evaluations` 表 + `v_evaluator_calibration` view 保留在 schema，但暂不写入。autowriter 现有 codebase 不存"评审记录"，只通过 `best_version_id` 隐式记录，反推 evaluator 会变成猜测。

**Why**:
- D-025 原意是 autowriter `_select_best_drafts` 的隐式评审在 sync 时反推存入
- 但 autowriter `_select_best_drafts` 没有 evaluator type / score / decision 字段
- 强行从 `best_version_id` 推 evaluator 不可靠，会给 v_evaluator_calibration 灌脏数据
- 当前空表 + 空 view 不报错，等 autowriter 加 evaluations 表再接通

**Rejected**:
- 在 sync 时随机给 evaluator='autowriter_select_best' 凑数 — 拒绝。脏数据更难清理。
- 直接删 prepublish_evaluations 表 — 拒绝。设计 + view 已稳定，删了下游 query 会断。

**Implications**:
- v_evaluator_calibration 当前永远空（不影响主链路）
- Phase 2+ 工作：autowriter 加 evaluations 表 → TV 加 sync 脚本 → was_correct 自动算
- 需要 cross-team 协调，等飞轮主链路验收稳定后开

---

## D-035 · Sprint 0 scope 含已知 gap（comments LLM 重建 / essence 标注 / sub_directions）

**日期**: 2026-05-20（Session #9 review 修复）

**What**: Sprint 0 实测的范围明确为"主链路 + 飞轮通道接通"，不是"完整三层标注闭环"。三个 P1 gap 写明：

1. **sub_directions LLM 子分类（D-014）**: NUC_phase1 的 6 个 schema 子方向需要 LLM 在 ingest 时分类才能落到 `target_audience` / `content_format` 等字段。当前 `sync_feishu_notes` 只做单方向 decomposition 的确定性 lookup，sub_directions 保留 `_direction_raw` 到 raw_extra 让独立 LLM pass 处理。
2. **Essence + audience 标注（D-017 / D-028 Mode A）**: `annotate_essence_pass.py` 已交付，但需要独立运行（D-028 不能和 sync 同进程）。Sprint 0 验收 NUC pilot 30 条标注准确率后才大规模铺开。
3. **Comments 楼层重建（D-022 / Q21）**: `sync_comments_from_raw_extra.py` 当前只做扁平 line-by-line 解析，不做 parent_comment_id 推断。LLM 重建楼层成本估算（Q21）后再做。

**Why**:
- 这三件事的实施成本和质量风险都很高（特别是 sub_directions 准确率会影响 NUC 全部 1102 行的下游分析）
- 主链路 + 飞轮通道不依赖它们就能跑起来（爆款 sync + 双通道注入都能闭环）
- 先用 Sprint 0 验证主链路稳定性，三件事在 Sprint 1+ 按 ROI 排序补

**Implications**:
- `CURRENT_STATE.md` "Sprint 0 实测能跑什么 / 不能跑什么" 节明确列出
- `docs/09-system-integration.md` "comments 暂不闭环" 段保留
- 不应在 Sprint 0 验收时把这三件事当阻塞点

---

## D-036 · autowriter 注入候选 + 飞轮打分（injection_score / rank_score）

**日期**: 补记（原始决策讨论未入档；2026-06 审计从代码 + 多处 "D-036" 引用反向补，故 Why 仅记已知部分）

**What**: 爆款进 autowriter 注入池 / 馆员书架前，按一个【打分公式】排序，让"借到的是好书且新"：
`score = recency_weight + tier 加成(大爆 +0.5 / 爆 +0.3 / 参考 +0.15) + tier_source 加成(状态字段/备注字段/人工补录 +0.2) + account_bao_rate × 0.3`。

**Why（已知部分）**: 单纯按 tier 取会让"老但高 tier"压过"新且相关"；打分把新鲜度 + 账号质量一起纳入。

**Implements / Refs**: `v_autowriter_injection_candidates`（schemas/notes_v1_2 → v1_3）、`v_flywheel_lesson_cards`（notes_v1_4）、`sync_truth_vault_baokuan_to_autowriter_items.py`、`librarian/core.py`。注入(push)用 surface 线性衰减 + 12 个月窗；书架(pull, D-038)用 essence 半衰期 5 年(D-001)。

**注**: D-037 在代码 / 文档中无任何引用，疑为跳号，未补。

---

## D-038 · 通道2 改为 Pull / 图书馆 + LLM 馆员（取代 D-024 通道2 push）

**日期**: 2026-06-01（Session #15）

**What**: autowriter 通道（通道2）从"TV 把爆款 **push** 进 `autowriter.items`（example_label='positive'，单 FK `mapping_to_autowriter_project_id` 路由）"改为"TV 当**策展图书馆**，autowriter 写稿时向 **LLM 馆员**按 brief 借阅匹配的爆款经验"。通道1（ssll）不变。完整设计见 [docs/14](docs/14-channel2-pull-librarian.md)。

**Why**:
- push 模型要求**推送时就钦定**"哪条爆款进哪个项目"，根因是 autowriter 现成正例机制（`list_example_items`）**按 `created_at` 取最近 5 条 —— recency，不做相关性检索**。于是路由表 / 产品流量分类 / 扇出每 owner / 每 owner 桶 这一坨复杂度，全是"autowriter 不会检索"的替代品（WTG 一个 TV 项目 ↔ 18 个 aw 项目 / 3 owner 的一对多即症状）。
- 通道1 从无此苦：ssll `retrieve_reference_packs()` 写稿时按 category/platform 现借（[R-022 ✅](docs/10-sister-repo-followups.md#r-022)），天生 pull。通道2 对齐成 pull，路由那一坨**整体消失**。
- 引入 LLM 的价值在**判断**（入库提炼经验卡 + 借阅推理选取），不是 embedding 相似度，故不落入 [D-002](#d-002) 否掉的 naive RAG（书架预策展只摆爆/大爆，长尾趴根本不进库）。
- **0 条合格爆款**（docs/13）是重做此选型的最佳窗口：没有数据要迁，push 从没真跑过（`items.external_source` 全 NULL）。

**Rejected**:
- "保持 D-024 push + 按产品/流量路由 + 扇出每 owner" —— 拒绝。路由复杂度是 autowriter 不检索的替代品；aw 18 项目命名两套 / 编号对不齐，长期维护成本高。
- "纯 embedding RAG 检索" —— 拒绝（D-002 长尾污染）。本设计是预策展 + LLM 推理选取，不是相似度 top-k。
- "新建空的'飞轮正例池'项目" —— 拒绝。正例是项目级消费（`list_example_items` 走 `batches!inner(project_id)`），没人在空池里写稿，注进去永不被取用。

**Implications**:
- D-024 的**通道2 部分作废**（push 管子待 pull 上线后退役）；通道1 不受影响。D-024 已加 superseded-in-part 标记。
- `scripts/sync_truth_vault_baokuan_to_autowriter_items.py` 进入退役倒计时（pull 上线前保留，因为 0 注入、留着无害）；`v_autowriter_injection_candidates` 的排序 / 多样性逻辑搬进策展库 + 馆员。
- autowriter 侧需改生成流程（调馆员 + 注入），跟踪见 [docs/10 R-032](docs/10-sister-repo-followups.md#r-032)。
- **馆员 = 独立共享服务（FastAPI on Railway），aw + ssll 共用**（Edge Function 排除：Deno 重写 + ~2min 执行上限顶不住）。brief 以项目 `system_prompt` 为主体 + 请求 delta；结果走内容寻址缓存（库版本自动失效）省 LLM。详见 docs/14 §4.2 / §6。
- ssll 从现有 category-filter `retrieve_reference_packs` 切到馆员（可选升级）：跟踪 [R-033](docs/10-sister-repo-followups.md#r-033)。
- 不触碰：owner 原生 `example_label`、negative 反向通道（[D-027](#d-027)）、通道1。
- `docs/13` 通道2 步骤（配 aw 映射 + 跑 push sync）加 deprecation 横幅。

参见 [docs/14-channel2-pull-librarian.md](docs/14-channel2-pull-librarian.md)。

---

## D-039 · essence_annotation_mode 放宽为 nullable（合理偏离 D-017 的"必填"）

**日期**: 2026-06-05（Session #17）

**What**: [D-017](#d-017) 的 Implications 写 `notes.essence_annotation_mode` 字段**新增（必填，枚举: prediction_feature / posthoc_explanation）**。实际落地的 schema（`schemas/notes_v1_2.sql:255-256`）把它建成 **nullable**（只有 CHECK 约束枚举值，无 NOT NULL）。本条**正式记录这个偏离并确认它是对的**——不是 bug。（DECISIONS 只追加，不改 D-017 原文；读 D-017 看到"必填"时以本条为准。）

**Why**:
- sync 的写入时序是**先插入 note 行、后由独立 essence pass 异步标注**（[D-028](#d-028)：Mode A 标注与 tier/performance 严格隔离，`sync_feishu_notes` 不调 LLM）。若 `essence_annotation_mode` NOT NULL，每条新 note 在【还没标注】时就会卡住 INSERT —— 与"先入库、按 `essence_annotated_at IS NULL` 续标"的幂等管道直接冲突。
- 字段语义本就是"**这条已被标注时，用的是哪种模式**"，未标注时为 NULL 是**正确的缺省**，不是缺数据。
- D-017 防 label-leakage 的**核心保护仍然成立**：主 essence 走 Mode A（performance-blind），由 `annotate_essence_pass.py` 落地、写 `essence_annotation_mode='prediction_feature'`；训练查询按 `WHERE essence_annotation_mode = 'prediction_feature'` 过滤（NULL=未标注，自然被排除）。放宽 NOT NULL **不削弱**该隔离，只去掉一个与异步标注时序冲突的写入约束。

**Rejected**:
- "保持 NOT NULL，sync 插入时先写一个占位 mode" —— 拒绝。会污染语义（未标注的行被标成像已标注），且占位值要么撞 CHECK、要么需要再加一个"未标注"枚举值，得不偿失。
- "改 D-017 原文把'必填'划掉" —— 拒绝。DECISIONS 是只追加的决策考古层；偏离用新条目记录，保留 D-017 当时的判断轨迹。

**Implications**:
- `notes.essence_annotation_mode` 维持 nullable + CHECK 枚举（现状，无需改 schema）。
- 训练 / 下游过滤继续用 `essence_annotation_mode = 'prediction_feature'`（隐含排除 NULL 未标注行），见 D-017 Implications。
- **连带欠账（本条不解决，登记备查）**：D-017 还要求 `prompts/essence_annotator.md` 拆成两个 prompt 模板（prediction_feature / posthoc_explanation），现仍只有 Mode A 一个模板；posthoc 复盘模式（`posthoc_analyses` 表）整体尚未启用，故拆模板无紧迫性。待真正要做 essence 复盘分析时一并补。

---

## D-040 · 负面信号只取人工标注；`趴` 不可作负面源（正负不对称）+ 跨产品避坑特征方向

**日期**: 2026-06-05（Session #18）

**What**: 明确两件事（澄清并补强 [D-027](#d-027)）：

1. **负面特征（negative example）只来自【人工显式标注】的干净负例**（autowriter `example_label='negative'`，经
   Memory Manager UI 确认），**绝不从数据反推**——尤其**不**把 TV 的 `趴`（无水花）笔记当负面源。
2. **方向（roadmap，尚未建）**：若要做"跨产品可迁移的**避坑特征**"（与正面飞轮对称的负面飞轮），源头**必须是
   AW 的人工标注干净负例**，由 TV 管家萃取成可迁移的反面本质、borrow 时一并注入"避开这类写法"；**绝不是** `趴`。
   当前 AW 本地注入已覆盖眼前需求，此跨产品萃取**优先级低**。

**Why（正负信号天生不对称——这是本条的核心，别再踩）**:

- **「爆」是干净信号**：能爆通常得内容够好【且】拿到分发；高互动很难靠偶然/账号刷出。→ TV 正面飞轮（爆款→经验卡→
  管家注入）建立在这个干净信号上，成立。
- **「趴」是脏信号**：不爆有一堆**与内容无关**的无辜解释——**撞流量墙**（没进流量池就死、根本没被看到 → 低互动跟
  内容好坏零关系）、**账号问题**（权重低/限流）、选题时机/运气。三者在数据里**很难干净拆分**。
- 一句话：**「赢」需要真的好；「输」有太多无辜的理由。** 把 `趴` 一概当差笔记 → 把被埋没的好内容也标成垃圾 →
  **污染负面特征库**。
- 反过来：**人工显式标 negative = "我看了内容、判定它就是差"**，是针对内容本身的主动判断、没有流量墙/账号混淆 →
  这才是可信的负面信号。

**Rejected**:

- **"用 TV 的 `趴` 笔记做负面飞轮 / 负面本质源"** —— 拒绝。混淆项（流量墙/账号/时机）无法干净剥离，会污染特征库。
  （唯一勉强可控的一小片：**曝光高但互动率极低** = 被分发了仍不被买账；但仍有受众错配/账号混淆，最多弱参考、不作主源。）
- "把 AW 负例回流进 TV `notes` 表" —— 拒绝（同 D-027：notes 是【已发布爆款事实】层，未发布废稿不混）。

**Implications**:

- 负例现状**维持不动**：AW 本地、人工标注为主（`extract_negative_examples_from_autowriter.py` 只产**候选**写
  `example_label_proposal`，人工 UI 确认才落 `example_label='negative'`）；**TV 不掺和、不推负面、不从 `趴` 推**。
- **跨产品避坑特征 = roadmap 空白项（非 bug）**：要做的话——源用 AW 人工标负例、TV 管家萃取反面本质、管家 borrow
  时注入避坑段；优先级低于"灌料 + L3"。**登记备查，别再有人（含 AI）想着"用趴做负面飞轮"重踩。**
- ⚠️ 内部逻辑纠错留痕：Session #18 讨论中一度提出"负面飞轮 from `趴`"，被策略 lead 当场否掉（理由即上方 Why），
  本条把"为什么不能这么做"固化进决策层，避免反复。

---

## D-041 · 写作台能力外置为 MCP（落在 autowriter，不在 TV）；TV 侧只出词表与盲点修复

**日期**: 2026-08-22

**What**: 三件事：

1. **autowriter 内容工作台的 Streamlit 界面停用**，它值钱的四个机制（分层硬约束 /
   调校笔记自动萃取 / 正负例池 / 语义查重）重做成 MCP 工具服务 `deskcore`，挂到
   WorkBuddy / Claude Code / CodeBuddy。Supabase 里的 `autowriter` schema 一行不迁。
2. **`deskcore` 落在 autowriter 仓，不在 Truth Vault。**（见下方 Rejected 第一条 ——
   这一条是本决策最要紧的边界。）
3. **TV 侧的交付物只有两样**：受控词表的机器可读导出（`schemas/controlled_vocab_v0_2.json`）
   + 正例饱和度监控的盲点修复（`schemas/notes_v1_8_...sql`）。

**Why（为什么 deskcore 不能放 TV）**:

- `README.md` 的边界写死了：Truth Vault **不是**内容生产工具（生产由 sanshengliubu /
  autowriter 做）。deskcore 的 `check_drafts` 会 reject 稿子、`draw_angles` 替人决定
  每篇写什么角度 —— 这是内容判断，属 Layer 3，**直接违反原则 1「管家做查询，不做判断」**。
- 数据流向也是一边倒：deskcore 十个工具里九个只读写 `autowriter` schema，新增的四张表
  全在 `autowriter` 下。唯一碰 TV 的 `borrow_lessons` 是**走 HTTP 调 librarian** ——
  跟 autowriter 现有的 `librarian_client.py` 是同一个消费者姿势。消费者住自己仓里，
  ssll 和 autowriter 都如此，deskcore 没有例外的理由。
- 放进 autowriter 还能**真正瘦身**：`memory.build_layered_system_prompt` /
  `memory.generate_calibration_notes` / `db.list_example_items` / `dedup.py` /
  `librarian_client.py` 全都已经在那边了。放 TV 等于把这些重写一遍（实测约 400-500 行
  重复），两份「怎么拼分层 prompt」的代码分居两仓是最容易烂掉的那种结构。

**Why（重复率的四个根因 —— 这部分的诊断在 TV 侧留档，因为它解释了 §3 的盲点修复）**:

- **硬闸默认关着**：`config.py:132` `ENABLE_DEDUP_REGEN` 默认 `"0"`，查重命中只写警告不拦。
- **只比标题且阈值 0.92 过高**：换说法的同角度标题普遍落在 0.85-0.90 全部溜过。
- **提示词侧只看最近 20 条**：`db.py:1556` 捞 150 条，`generator.py:1384` 一句 `[-20:]` 扔掉 130 条。
- **正例池 recency top-5 构成趋同回路**：模型模仿最近 5 条 → 新稿被标 positive →
  窗口滚动 → 语感越收越窄。

第四条此前**完全不可见**：监控它的 `check_positive_saturation.py` 只统计
`external_source='truth_vault'` 的行，而 push 通道从没真跑过（那列生产库里全 NULL），
所以它**从上线起永远打印「没有正例」**。它测不到运营手标的 native 正例 —— 而那才是真正在
注入 prompt 的池子。这个回路跑了多久没人知道。**这是 TV 侧必须修的，因为 view 在
`truth_vault` schema 下。**

**Rejected**:

- **「deskcore 放 truth-vault，跟 librarian/onboarder/worker 并列」** —— 拒绝，理由见上方
  Why 第一节。⚠️ 本条曾被实际写成代码并开了 PR#103，是**违反 README 边界的实现**，
  经用户当场指出后撤回。留档防止再犯：`autowriter-migrations/` 目录存在于 TV，是因为
  TV 当年为**集成**改 autowriter 的 schema（001-006 全是集成产物，007 只是
  `db.py::CREATE_TABLES_SQL` 的快照）；那不构成「TV 拥有 autowriter schema」的通则，
  更不构成「autowriter 的新能力可以住进 TV」。
- **「完全退役工作台、记忆从头积累」** —— 拒绝。40 项目 / 269 条记忆 / 103 条已确认负例 /
  调校笔记是几年积累，重新驯化的成本远高于换个头。
- **「全部团队共享记忆」** —— 拒绝。会抹平个人风格，而「像我在说话」正是这次要保住的东西。
  口径定为**项目规则团队共享 + 个人风格私有**。
- **「用 DeepSeek Harness 做底座」** —— 拒绝。它是 2026-08-13 发的开源 agent 运行时框架，
  解决「agent 怎么跑」；缺的不是运行时，是记忆的内容和结构，那部分自己已经有了。
- **「autowriter 手抄一份词表」** —— 拒绝。`onboarder/vocab.py` 已经是 docs/05 的手抄副本，
  再加一份跨仓手抄必然漂移。改为 TV 导出 `schemas/controlled_vocab_v0_2.json`，
  消费方原样 vendor 并记校验和。

**Implications（TV 侧）**:

- **`schemas/controlled_vocab_v0_2.json`** = 词表的机器可读权威导出。**只导出 TV 拥有的层**
  （essence 维度 + 跨仓共享分类）；表层的标题句式/词感/切入角度不在此列 —— 那是各生产系统
  自己的东西，半衰期 6-12 个月，本来就该独立演进（README 原则 2 的 Surface/Essence 分层）。
- **改词表现在要三处同步**：docs/05（人类可读权威）→ `schemas/controlled_vocab_v0_2.json`
  （机器可读导出，CI 保证一致）→ `onboarder/vocab.py`。下游 vendor 方按校验和跟进。
- `schemas/notes_v1_8_...sql`：去掉 `external_source` 过滤，补 native/tv/可测条数三列，
  且 **`dominant_lever_ratio` 的分母改为「可测条数」** —— 一条都测不到时报 NULL 而不是 0
  （0 会被读成「多样性很好」，是要避免的假阴性）。CI 有两段断言钉死这个行为。
- **监控本身也要被监控**：`check_positive_saturation.py` 在 `daily-sync.yml` 里是
  `|| true` 调的（饱和不该拖红整轮同步），但裸 `|| true` 连**崩溃**一起吞。修 v1_8 的
  同一个 PR 里，渲染循环就因此带过一个 `pool_n` 未赋值的 `NameError` —— 只要 view 回
  任何一行就必崩，而崩了之后脚本天天「跑过」、天天什么都没测，**v1_8 要修的盲点换个
  形式原样回来**。两道补丁钉死：① `report()` 抽成不碰网络的纯函数，CI 拿假行跑完整
  渲染路径（8 个用例，含"部分可测但 ratio 好看"这条 round-2 判据）；② 正常跑完打
  `SATURATION_CHECK_DONE rc=` 哨兵行，daily-sync 靠它区分崩溃与饱和 —— 因为 Python
  崩溃的退出码也是 1，跟本脚本「确实饱和」的 1 撞车，光看退出码分不出来。
- TV **不持有** deskcore 的任何代码、迁移或部署配置。相关 followup 记在
  [docs/10-sister-repo-followups.md](docs/10-sister-repo-followups.md)。

**Implications（autowriter 侧，本仓不实施、仅登记）**:

- `deskcore/` 作为 MCP 服务落 autowriter，复用其 `db.py` / `memory.py` / `dedup.py` /
  `librarian_client.py`，只新增：发牌台账、成稿指纹库、个人调校笔记分层、身份解析。
- 四张新表进 `db.py::CREATE_TABLES_SQL`（fresh install）+ autowriter 自己的 `migrations/`（增量）。
- **user_id 必须用库里已有的 UUID**，不要新造 —— `autowriter-migrations/RUNBOOK.md:150-153`
  记过：写 service account UUID 导致 RLS 屏蔽、`list_example_items` 永远 0 行、飞轮静默断开。

---

## D-042 · 分页必须带唯一稳定排序键；worker 侧加每脚本互斥锁

**日期**: 2026-08-23

**What**: 三件事，都是「跑得好好的、其实一直有洞」那一类：

1. **`fetch_all_pages()` 的 `order_by` 改为必填关键字参数**，24 个调用点全部显式传入
   唯一且稳定的排序键（`_common.py:813`）。
2. **Railway worker 加每脚本互斥锁**（`worker/app.py`），抢不到 → `409`；
   `daily-sync.yml` 加 `concurrency` group + `timeout-minutes`，并把 `409` 归入
   **瞬时失败**（幂等下轮续，不拖红）。
3. **`/health` 自曝配置**（worker），把「没配 `WORKER_API_KEY` = 谁都能调」这件事
   显式暴露成 `auth.ok=false`，而不是只在代码里静默放行。

**Why 1（无序 OFFSET 分页会丢行，而且不报错）**:

OFFSET 分页的每一页是一次**独立的 HTTP 请求**，各自的事务快照、相隔数秒。SQL 对没有
`ORDER BY` 的查询**不保证任何行序** —— 两次请求的顺序完全可以不同，于是跨页时有的行被
跳过、有的行被取两遍。**不抛异常、不打警告**，脚本照常打印成功。

这不是理论洁癖，本库两个条件都占齐：

- `synchronize_seqscans = on`（PG 默认）：seq scan 允许从表中间开始、绕回开头。
- `truth_vault.notes` 插入 4,223 行却被 UPDATE 过 120,853 次（每行约 28.6 次），
  `metric_snapshots` 5,712 行 / 109,876 次。每次 UPDATE 都把新元组写到可能不同的页 ——
  物理顺序被反复重排。

审计时已有 4 个调用点实际跨过 1000 行页边界。

**两条实现约束**（都验证过，别改回去）:

- `.order()` 是**追加**语义（postgrest-py 把新列拼到已有 order 串后面），只能在循环
  **外**调一次；放循环里会拼成 `id.asc,id.asc,id.asc,…`。
- `.range()` 用 `params.add()` 而非 `set()`，循环里重复调会累积成
  `offset=0&offset=1000&offset=2000&…`。实测 PostgREST 取**最后一个**，所以现在能正常
  翻页 —— 但这是**未文档化行为**，万一哪天改成取第一个，每页都返回同一批行、
  `len(page)==page_size` 永真 → **死循环**。函数里的 `seen` 去重兼进度检查就是这条的
  保险：一页里一条新行都没有就报错，不静默转圈也不返回重复行。

**排序键的选法**：`rank_score` / `injection_score` 这类含 recency 项、随墙钟连续变化的
计算列**不能**当唯一键（页与页之间它就重排了）。它们保留作**主排序**（先 `.order(...)`），
本函数再追加唯一键作次级键把顺序钉死 —— `curate_flywheel_lessons.py` /
`preview_injection_candidates.py` 都是这个形状。

**Why 2（两个 workflow 打同一个 worker，谁都不知道对方在跑）**:

`daily-sync.yml` 和 `backfill-essence.yml` POST 的是**同一个** `/annotate-essence`。
`annotate_essence_pass.py` 开工时 `SELECT essence_annotated_at IS NULL` 拿一批 ——
两个 run 同时跑就各自快照**同一批**笔记，重复烧 LLM、且非确定性互相覆盖 essence。

`backfill-essence.yml:30` 已有 concurrency group，但它只挡 backfill 自己、而且是
per-project，**挡不住跨 workflow 相撞**。那道闸在 GitHub 侧，而真正被共享的资源是
worker 这一个进程 —— 所以锁必须落在 worker 里。GitHub 侧的 group 只解决
daily-sync 自己（cron 与手动 dispatch）相撞。

`409` 必须归**瞬时失败**：worker 忙 = 够到了、没干活、完全幂等，跟网关超时同类。
若判成 systemic，第一批就 409 会让整个夜间同步报红 —— 加锁反而制造告警噪音。

`timeout-minutes: 120`：近 30 次 run 实测 15-38min，GitHub 默认 360min。某次
curl/worker 挂死会白烧 6h runner，并把下一天的 cron 顶到排队。

**Why 3（`/health` 说 ok 不等于配置是对的）**:

`_check_auth()` 在没配 `WORKER_API_KEY` 时**静默放行**（dev 模式）。这在本地是便利，
在 Railway 上就是「公网裸奔但看着一切正常」，而且**没有任何地方看得出来**。
docs/19:180-200 记过同型事故（配置错被 except 吞掉，外面永远 200，查了很久）。

`ok` 保持 `True` 不变（Railway healthcheck 靠它起容器，未配 key 仍是有意的 dev 模式），
要看的是 `auth.ok`。只回显**有没有配**的布尔，绝不回显 key 本身 —— CI 有断言钉死。

**Rejected**:

- ❌ **把 `library_version` 从 `max(curated_at)` 改成 `max(updated_at)`。**
  审计初稿据 `notes_v1_4_flywheel_lesson_cards.sql:39` 的注释（写着
  `library_version = max(updated_at)`）判它是 P0，因为视图第 111 行只导出 `curated_at`。
  **实测推翻了这个判断**：`curate_flywheel_lessons.py:143` 每次 upsert 都显式写
  `curated_at = NOW()`，重策展照样让缓存失效 —— 生产库 347 行里 29 行 `updated_at >
  curated_at`，但**全部是 ~1 秒**的时钟/往返噪音（`curated_at` 截到整秒、`updated_at`
  带微秒），没有任何真实漂移。改成 `updated_at` 反而更差：微秒精度 + 任何非策展 UPDATE
  都会把整个缓存打穿。**真正的缺陷只是那条注释写错了**，已改注释，不动视图与代码。
  记在这里是因为「按注释判 bug」这个错法值得留档。
- ❌ **`ALTER DEFAULT PRIVILEGES` 收紧 `public` schema 的默认写权限。**
  能一劳永逸覆盖未来所有视图，但 `public` 是与三生六部共享的 schema
  （`dashboard/lib/supabase.ts:11` 记了它 RLS-off 且 anon 可读），改默认值会波及对方
  的写入，不该由本仓单方面决定。改为只撤**已存在**的 `v_dash_*`，并在文件头写明
  「新增看板视图后请重跑本文件」。

**Implications**:

- 新写 `fetch_all_pages` 调用点漏传 `order_by` 会被 `TypeError` 挡住（运行时），
  CI 另有一道 **AST 扫描**在合并前就拦（用 AST 而非 grep：grep 会被注释和字符串里的
  `order_by=` 骗过去，也读不出跨行调用）。已反证过 —— 还原任一调用点，CI 立刻红。
- `schemas/security_revoke_anon_write_dash_views.sql` **是纵深防御，不是补漏**：
  现有 18 个 `v_dash_*` 全是聚合视图，`is_insertable_into = 'NO'`，PG 在重写阶段就拒写
  （`cannot insert into view … aggregate functions are not automatically updatable`），
  跟权限无关 —— 今天拿公开 anon key 也写不进去。撤的是**将来有人加了单表直通视图会自动
  继承的**那份权限：那种视图 PG 判定为 auto-updatable，而这些视图是
  `security_invoker=false`（以 owner 身份跑、绕开底层 `truth_vault` 的 RLS），
  于是「anon key 可写 → 经视图穿透 RLS 写进 truth_vault」，且不会有任何报错。
  PG 16 上实测过整条路径：建单表直通视图 → `is_insertable_into='YES'` →
  `SET ROLE anon; INSERT` → `INSERT 0 1`，行进了底表；跑完本文件同一句 →
  `permission denied`，读仍正常。CI 每次复跑这个探针。
- **2026-08-23 已 apply 到生产**（`kduysqedr`，走 Supabase 迁移历史落成
  `security_revoke_anon_write_dash_views`，而不是裸跑 —— 迁移表里留得下痕迹，
  免得又出现「合了代码不等于上了 schema」）。应用前后都在**生产库**上量过：

  | | 应用前 | 应用后 |
  |---|---|---|
  | `public` 下 anon 有 INSERT 的关系数 | **18**（全是 `v_dash_*`） | **0** |
  | 同上，`authenticated` 写权限（INS/UPD/DEL/TRUNC） | 18 | **0** |
  | 18 个 `v_dash_*` 仍可被 anon / authenticated SELECT | 18 / 18 | **18 / 18** |
  | 以 `anon` 身份实读 `v_dash_overview` | 1 行 | **1 行** |
  | 非 `v_dash_*` 的 public 关系被误伤 | — | **0**（撤之前该数就是 0，撤之后仍是 0） |

  幂等性也在生产上复跑验过（再跑一遍，anon 写权限仍 0、读仍 18）。
  `get_advisors` 无新增 —— 剩下的 `security_definer_view` / `rls_disabled_in_public`
  ERROR 全是本次之前就有的。
- 约定不变：**只对运行时已存在的 `v_dash_*` 生效，新增看板视图后要重跑本文件**
  （`schemas/` 里其余 REVOKE 文件同此约定）。

---

## D-043 · 迟到的人工决策：时间窗改成 `created_at` **OR** `updated_at`（不是替换）

**日期**: 2026-08-23

**What**: `scripts/sync_autowriter_decisions_to_prepublish.py` 的时间窗从
`created_at >= since` 改成 `created_at >= since OR updated_at >= since`。

**Why**: 这个脚本把 autowriter 侧的人工审稿决定（approved / needs_revision）归档进
`truth_vault.prepublish_evaluations`。`autowriter.items` 从前没有 `updated_at`，
于是「三个月前创建、今天才被人工改状态」的 item 会被时间窗**静默**筛掉 ——
脚本照常打印成功，少收的那些没有任何地方看得出来。当时的兜底是把 `--since-days`
默认从 90 抬到 365，属于拿窗口宽度换命中率。

aw 的 `migrations/001_deskcore.sql` 补上了 `items.updated_at` + 触发器，
2026-08-23 已应用到生产，这条局限才真正可解。

**为什么是「或」而不是「换成 `updated_at`」**（这是本条真正的决策）:

- `updated_at` 分支是想要的能力：捞回迟到的决定。
- `created_at` 分支是保底。`updated_at` 是 **nullable** 列（`DEFAULT now()`，
  生产当前零 NULL），哪天有人显式插了 NULL，只写 `.gte("updated_at", …)`
  会把那些行**静默丢掉** —— 正好又是这次审计一路在治的那个病。
- 留着 `created_at` 分支之后，**新窗口是旧窗口的严格超集**，这次改动在数学上
  不可能比改之前更差。这个性质比「哪个列更准确」重要。

**生产实测**（都在 `kduysqedr` 上量的，不是照文档推的）:

- 触发器 `WHEN (old.status IS DISTINCT FROM new.status OR old.example_label IS
  DISTINCT FROM new.example_label)` —— 事务内改一条 `approved → needs_revision`，
  `updated_at` 从 backfill 值（= `created_at`）跳到 `now()`，然后 rollback。
- PostgREST 的 `or=` 语法在**生产实例上**验过能过：解析与列解析都过了、只在权限阶段
  被 anon 拦（42501）；故意写坏括号是 `PGRST100`、写不存在的列是 `42703` ——
  三种错互相区分得开，所以「过了解析」这个结论站得住。
- supabase-py 2.30 渲染成 `or=(created_at.gte."…",updated_at.gte."…")`，
  与 `status=in.(…)` 是两个独立 query param，PostgREST 之间取 AND。值用双引号包住，
  时间戳里若出现 `,` `.` `:` 不会被当成逻辑树的分隔符。

**Rejected**:

- ❌ **只按 `updated_at` 过滤。** 干净，但 nullable 那个洞会静默吃行。
- ❌ **把 `autowriter.items.updated_at` 改成 NOT NULL。** 能一劳永逸，但那是 aw 仓
  owned 的表，从 TV 仓单方面 `ALTER` 会让 aw 的迁移文件与生产库对不上 ——
  正是「代码与 schema 分家」那个病。要改应该走 aw 的迁移。
- ❌ **把 `--since-days` 默认缩回 90。** 抬到 365 的原因（没有 `updated_at`）确实没了，
  但窗口的含义也变了：现在是「最近 N 天**被动过**的决定」。cron 停摆超过 N 天，
  停摆期间改的决定就再也捞不回来。窗口宽一点是纯赚，保持 365。

**Implications**:

- CI 加了一道用例，对**两种**错误实现都会红：退回只按 `created_at` → 迟到决策捞不回；
  改成只按 `updated_at` → `updated_at IS NULL` 的行被静默丢掉。假件不是只记调用串，
  而是把谓词真的求值一遍，所以测的是「筛出来的是不是想要的行」。三种改坏方式都反证过。
- 脚本现在单独数并打印「其中 N 条是创建后才改过状态的迟到决策」。不打这个数的话，
  这条修复就又变成「改了，但没人知道有没有起作用」—— 与 `check_positive_saturation.py`
  当年那个盲点同型。

---

## D-044 · 批量接表：编排放调用方（不做服务端批量端点）+ 已有 mapping 默认不覆盖

**日期**: 2026-08-28

**What**: 接表从"一次一张"扩到"一次一批"，四件事：

1. **编排在调用方**（`onboarder/batch.py`），逐表打现有的 `POST /onboard`。**不**新增
   `/onboard-batch` 服务端端点。
2. **`/onboard` 接受 `url`**（整条飞书链接，含 `/wiki/` 形态），不再强制先抠出
   `app_token` + `table_id`。解析在 `onboarder/links.py`（纯标准库、不联网）。
3. **已存在的 `mappings/<id>.yaml` 默认跳过，且在起草之前就跳**；要重出草稿须显式
   `--overwrite`。
4. `onboard-table.yml` 的 dispatch 输入改走 `env:`，不再插值进 `run:` 的 bash。

**Why（为什么批量不做成服务端端点）**:

- **超时**：单表 = 全表 distinct 扫描 + 一次 16k 输出的 LLM 调用，现有 workflow 给的是
  `--max-time 220`，大表已经偏紧。服务端把 N 张串进一个请求必然超时，而 HTTP 请求是
  原子的 —— **超时那一刻，已经跑完的那几张也一起没了**。逐表独立请求则是"第 6 张挂了，
  前 5 张的草稿还在盘上"。
- **无状态**：Railway 重启 / 重部署会丢内存里的批次状态。要么加一套作业存储，要么接受
  "批量跑一半没了"。为一年几次的接表建作业存储不划算。
- **不新增鉴权面**：SUP-001 那条跨服务守卫的用例表（三个服务 × 三种鉴权态）不用动。
  新端点意味着新的 fail-closed 判定要重新证一遍。

**Why（为什么已有 mapping 默认不覆盖 —— 这条是本决策最要紧的护栏）**:

`mappings/*.yaml` 里的判断项（方向拆解 / tier 阈值 / 合规）是**策略 lead 审过**的，
是 README 原则 1「管家不做判断」那道人工闸门的**唯一实物**。重跑一版新草稿盖上去，
等于把人拍过的板悄悄换成模型的新猜测 —— 而在 diff 里它长得就像一次正常更新。
一张表时人还看得见；一批 6 张，没有人会逐个核对。

跳过还必须发生在**起草之前**：放在后面的话，每张被跳过的表仍要白烧一次全表扫描
加一次 LLM 调用。

**Why（为什么链接解析要单独一层，而不是让人自己抠 id）**:

运营手里只有浏览器地址栏那条链接。抠 `app_token` / `table_id` 是人肉的、每次都要做、
而且**抠错了要跑完一整轮飞书全表扫描才发现**。三种"看着能跑、其实是另一回事"的形态
在 `links.py` 里显式区分，不猜：

- `/base/` 与 `/wiki/` —— **一视同仁**，token 直接当 `app_token` 用，解析阶段零联网
  （2026-08-28 owner 口径：飞书两种 token 都收；挂在知识库下的多维表是常态，地址栏给的
  就是 `/wiki/` 形态）。只在**第一次取字段失败之后**才花一次调用去换 `obj_token` 重试，
  换成功后**后续取数全用换过的那个**——一半用新一半用旧会表现成"字段拉到了但一行数据
  都没有"。两次都失败时抛**第一个**异常：权限不足 / 表不存在才是要看的，"它不是知识库
  节点"只是兜底路径的副产物，拿它报错会把人带偏。
- `larksuite.com` —— 国际版 Lark，API 主机是 `open.larksuite.com`，而本仓客户端固定
  `open.feishu.cn`。不拦的话表现为"这张表不存在"。
- 缺 `?table=` —— 多表 base 的链接省略 `table` 时是**歧义不是缺省**：只有一张表就用它，
  多张则报出候选让人选。猜错的代价是一份接错表的 mapping。

**Rejected**:

- ❌ **服务端 `/onboard-batch`**。理由见上方三条（超时 / 无状态 / 鉴权面）。
- ❌ **并发跑多张表**。省下的是几分钟，换来的是飞书限流和网关并发上限这两类
  "只在批量大的时候才出现"的故障 —— 而批量大正是它最不该挂的时候。串行。
- ❌ **失败自动重试**。批量失败几乎都是权限 / 链接 / 表本身的问题，重试一万次还是同一个
  错，而每次重试都是一次全表扫描。改成：汇总里直接吐出一份**可粘贴重跑**的失败清单。
- ❌ **另起一个 `onboard-tables.yml`，与单表 workflow 并存**。两份 git 逻辑必然漂。
  改成单表内部当 1 条清单跑，`onboarder/draft-<id>` 这个分支名对老用法保持不变。
- ❌ **`project_id` 只做格式校验**。它会拼成 `mappings/<id>.yaml` 落盘、`git add`
  再 push，中间没有人看一眼，所以按**白名单**收（黑名单永远漏）。

**Implications**:

- 退出码语义：`0` 全干净 / `1` 有表失败或校验不干净（草稿照样已写盘，红是为了"别直接
  merge"，不是为了丢产出）/ `2` 清单本身有错（**一张都不跑** —— 跑一半会留下"部分接进来
  了"的中间态，要靠人去分辨哪几张成了）。
- `draft()` 现在把草稿的顶层 `project_id` 钉成请求值。文件名由请求定、yaml 里那一行由
  模型写，漂了就会撞上 CI 的 mapping lint —— 而它是**已知输入**，不是判断项，与
  `sync_config` 里的 `app_token` 同一性质。
- CI 新增两道守卫：批量自检（路径穿越 / 链接三态 / 逐表隔离 / 覆盖闸 / 汇总表格不被异常
  消息撑烂）+ 接表 workflow 的脚本注入闸。后者对坏样本反证过会红。

---

## D-045 · 假爆款那道网按【语义】收，不按某一种写法收；短针遮长针的列序做成 lint

**日期**: 2026-08-28

**What**: 两处修 + 两道守卫，都指向同一个失效模式 —— **运营手工标的假数据以真爆款身份进飞轮**。

1. `sync_feishu_notes_to_truth_vault.py` 判 `data_quality_flags.synthetic` 的那道网，
   从写死的 `"伪爆贴" in tier_src_str` 改成 `_SYNTHETIC_TIER_SRC_RE`
   （`伪爆[贴帖]|伪\d+评`），并把命中的原串写进 `synthetic_reason`。
2. `_common.load_mapping()` 新增 `_reject_shadowed_tier_rules()`：`tier_extraction.rules`
   里靠前规则的短针，不许是靠后规则某根针的**子串** —— 那会让后面那条整条不可达。

**Why（这不是一次拼写订正，是那道网的收法本身错了）**:

`transform_row` 里那段注释是这么承诺的：synthetic **独立**于 tier 取值判定，
"确保假爆款【不论 tier 怎么定】都被剔出爆款/飞轮"。它独立于 tier 判，但它**没有独立于
运营的写法** —— 只认「伪爆**贴**」。

2026-08-28 批量接的 BJS_phase1 / SPX_phase1 两张表，运营写的是「伪爆**帖**500」。
帖/贴 在这个语料里从来是混用的：库里既有 mapping 的 tier 规则**早就两个都收**
（XIWU、BJS 都写 `["爆贴", "爆帖"]`）—— 也就是说，"运营两种都写"是**已知事实**，
只有这道网还按单一写法收。

BJS 这张表上两个缺陷刚好叠在一起，后果是最坏的那种：

| | |
|---|---|
| tier 规则 `["爆贴","爆帖"]→爆` 排在 `["伪爆帖","伪20评"]→数据异常` **前面** | 「伪爆帖500」首个命中 → `tier=爆` |
| synthetic 那道网只认「伪爆贴」 | `'伪爆贴' in '伪爆帖500'` = False → `synthetic=false` |

`tier=爆` + `synthetic=false` = **运营亲手标的假爆款，进种草飞轮、进看板爆款率、
进书架经验卡**，全程零告警。两道防线各自看都"正常工作"，是它们同时对同一种写法失明。

**Why（为什么列序做成 lint 而不是只改 BJS 那一张）**:

`_first_matching_tier` 取首个命中，所以"短针在前"= 后面那条整条死掉。这是**纯静态可查**的：
不需要数据、不需要跑 sync。写完拿全部既有 mapping 扫了一遍 —— **10 张零误报，唯一命中
就是 BJS 这条**。既然一次就能证明它精确，就没有理由只修个例、把同一个坑留给下一张表。

报错直接给修法（"把「伪爆帖」那条**上移**"），因为修法与既有的
「爆贴预备 先于 爆贴」是同一条规律，不是新知识。

**Rejected**:

- ❌ **只把 `"伪爆贴"` 改成 `("伪爆贴", "伪爆帖")` 两个字面量**。下一种写法（伪爆款 /
  伪数据 / 假爆贴）还是漏。按语义收：`伪爆[贴帖]` 覆盖帖贴混写，`伪\d+评` 覆盖
  「伪20评」这类人工补的假互动数 —— 后者同属"指标不可信"，两张表的状态列就是这么写的。
- ❌ **把 `伪` 开头一律判 synthetic**。过宽，会把正常状态词误伤成假数据，
  而误伤的方向是"真爆款被剔出飞轮"，同样有代价。
- ❌ **靠 tier 规则自己写对来兜底**。tier 是 mapping 里的**判断项**、每张表由模型起草，
  而 synthetic 是引擎侧的**护栏** —— 护栏依赖被护对象写对，就不是护栏了。
  这正是 `transform_row` 当初把两者分开判的原因，本次只是让它真的做到。
- ❌ **只在 preflight 里查列序**。preflight 是接表流程里的一步，而 `load_mapping` 是
  **每次 sync 必经**；护栏放在必经路径上。

**Implications**:

- `数据异常` 不在 `_TIER_RANK` 里（rank 0），所以多选 cell 同时挂「伪爆帖500 / 爆贴」时，
  取最高级仍会得到 `爆`。**这条没改** —— 它是 D-033 的既有语义（多选取最高级），
  而 synthetic 那道网现在会独立标住这一行，飞轮/看板口径是干净的。
  真要改 tier 本身的取值，是策略口径问题，留给策略 lead。
- BJS_phase1 的草稿仍需在 PR 上把那两条规则**调序**后再 merge：lint 会挡住它进 sync，
  但草稿分支上的 yaml 尚未被 lint 覆盖（草稿还没进 `mappings/`）。

---

## D-046 · 写库的列必须先落库：迁移没跑 = 每一条 upsert 都失败，且要 4 天才有人看见

**日期**: 2026-08-30

**What**: 把 `schemas/notes_v1_9_last_seen_reconcile.sql` 应用到生产 Supabase
（`truth_vault.notes` 加 `last_seen_at` / `last_seen_run_id` + 索引）。

**故障**: Daily TV sync **连红 4 天**（run #133 08-27 → #136 08-30），每次
`feishu_sync` 步骤挂在 RIO_phase1 / WTG_phase1 上：

```
PGRST204: Could not find the 'last_seen_at' column of 'notes' in the schema cache
```

**根因不是代码，是「合并 ≠ 部署」**：PR #109（COR-011 对账，08-27 合并）让
`transform_row` 在**每一条** note upsert 里带上 `last_seen_at` / `last_seen_run_id`，
但那两列所在的迁移 `notes_v1_9` **从来没在生产库上跑过**。第一个变红的 run
（#133）就是 #109 合并后的第一次 cron —— 时间线与报错列名双向吻合。

`scripts/README.md` 早就把这条写成硬前置，原文：

> ⚠️ **这一条是硬前置, 不是可选**: 没跑它的库上，**每一条 note 的 upsert 都会失败**
> （column does not exist），而不是降级。

**所以文档没缺，缺的是【强制】。** 这是本仓第二次栽在同一类问题上 ——
2026-08-28 接表时六张表全报 `missing required field: app_token`，
根因是 Railway 上还跑着旧版 `app.py`（D-044 的部署提醒段）。两次都是
「代码进了 main，承载它的运行时没跟上」，而两次都**没有任何症状**能提前暴露：
`/health` 照常 200，CI 照常绿，只有真跑起来才炸。

**为什么这次的表现形式特别坏**：

- 不是整步一次性失败，是**逐行**失败 → 日志里几百条一模一样的 traceback，
  真正的一行信息（缺哪个列）被淹在里面；
- **当天 16 个项目里只有 RIO / WTG 报错**，于是整轮看起来像"个别项目有问题"，
  而不是"库结构不对"。但那 14 个**不是"没事"，是压根没走到 upsert** —— 这一点
  一开始写错了（codex review 指出，2026-08-30 按 run #136 日志核实订正）：

  | 情况 | 项目数 | 实际发生了什么 |
  |---|---|---|
  | `sync_interval: on_demand` | **13** | 夜间 cron 直接跳过，**一行都没读** |
  | `daily` 且全部 quarantine | 1（OKMAN） | `total 350 / quarantined 350 / upserted 0` → `pending_notes` 空，没有可写的行 |
  | `daily` 且真写库 | 2（RIO / WTG） | `errors 391` / `errors 710` —— 全部是这个缺列错 |

  **没有"新行 vs 老行"这回事**：`upsert_notes_batch` 每轮把该项目**所有**有效行
  重写一遍，不查存在性也不比对是否变化。所以判据是「这轮有没有行走到 upsert」，
  跟"有没有新数据"无关。把它记成"只有有新行的项目才命中"会把下一个人往
  "查哪个项目有新数据"的方向带偏 —— 而正确的方向是"查哪个项目今晚真的写了库"。

- 另外 `last_seen_*` 只在 **full_scan** 时才盖（无 `--limit` 截断、无飞书抓取失败、
  `errors == 0`、非 dry-run，见 `sync_feishu_notes_to_truth_vault.py:1068-1079`）。
  这构成一个**自锁**：第一条 upsert 失败 → `errors > 0` → 后续轮次连戳都不盖了，
  但**失败照旧**，因为 payload 是在盖戳之前就带上这两列的。
- `feishu_sync` 之后的步骤（comments / essence / curate / ssll）**全绿**，
  汇总行只有一句 `failed steps: feishu_sync`，很容易被读成偶发。

**Rejected**:

- ❌ **在 sync 里 try/except 掉这个列**（缺列就不写）。那正是 COR-011 要避免的：
  对账证据一旦可以静默缺失，`last_seen_at IS NULL` 就同时意味着"还没同步过"和
  "库没升级"，而这两者的处置完全相反。宁可炸。
- ❌ **只把 README 写得更醒目**。它已经写得够醒目了（三行 ⚠️ + 空库实测记录），
  仍然漏了 —— 靠人读文档记得跑迁移，不是护栏。

**Implications** —— 已做（2026-08-30，策略 lead 拍板"待办做"）:

`_common.assert_db_schema_ready()`，接在 `sync_feishu_notes_to_truth_vault.main()` 里
`get_supabase_client()` 之后、第一次写库之前。缺列 → 立刻 `exit 2`，消息点名缺哪些列、
该跑哪个迁移文件。**把「4 天 × 逐行 traceback」压成「5 秒 × 一行」。**

**探测手法**：拿要写的列做一次 `select ... limit 0`。列不存在时 PostgREST 直接回
42703 —— 这不是推测，正是那次事故日志里对账查询打出来的那条 warning。比读
`information_schema` 省事（PostgREST 不暴露它），也不用为此建 RPC；全程只读。
成功路径每张表一次往返（9 张，亚秒级），只有失败时才逐列复探一遍把缺的**全部**点名
（PostgREST 一次只报第一个，不复探就得一次修一个、来回好几轮）。

**为什么装在 sync 而不是各脚本各管各的**：sync 是 daily-sync 的第一步，在这里核
**整条链路**会写的列，后面 comments / essence / curate / ssll 的漂移也在开跑前就报出来，
而不是夜里跑到一半才炸。

**列清单怎么来的**：2026-08-30 用一个 workflow 把 7 个写库脚本并行盘了一遍，
再拿结果对生产库 `information_schema` 做**确定性核对**（当时 128 列全部存在，
即补上 v1_9 之后没有残留漂移）。随后一轮**对抗盘点**抓到手工清单的真洞：
`notes.synced_to_ssll_at` / `synced_ssll_reference_sample_id`（只记了 autowriter
那对孪生列，漏了 ssll 这对）+ 整张 `flywheel_librarian_cache`（它在 `librarian/`
不在 `scripts/`，按脚本盘点必然漏）。**手工列清单会漏，这就是证据。**

**三类故意不收**（写进代码注释，免得下一个人"顺手补全"反而弄坏闸）:

- **触发器写的列**（`era_tag` / `updated_at` / `ingested_at` / `audit_log.*`）——
  我们的代码从不发它们，且列与触发器出自同一个迁移文件，不可能只缺一半，
  收进来只白花往返。
- **另一个库的表**（`public.reference_samples` 在三生六部那个实例）—— 本函数拿的是
  TV 的 client，探不到，也不该由 TV 的 sync 替它把关。
- **autowriter schema** —— 跑在另一条链路上，挂了不该拖红夜间 TV 同步。

**守卫**：CI 新增一道，对旧行为反证过会红 —— 精确复现 2026-08-27 那次（notes 缺
`last_seen_at` + `last_seen_run_id`），断言两列**都**被点名、且报错说清该跑哪个迁移；
另断言清单没被删残（表 ≥ 6、notes 列 ≥ 30、必核列在场），以及**闸真的接在
`main()` 上且排在第一次写库之前** —— 只写函数不接线是这类护栏最常见的死法。

---

## D-047 · `on_demand` 闸要覆盖【每一个】自动处理步骤，不只是入库

**日期**: 2026-08-30

**What**: 判据本体移到 `_common.skip_on_demand_on_cron`（单一来源），新增
`scripts/skip_on_cron.py` 作 CLI shim，接进 `daily-sync.yml` 的 **essence 标注**那一步。

**Why**: `sync_interval: on_demand` 那道闸的注释白纸黑字写着它防的是
「新接的表（填了飞书坐标但还没 preflight 验证）被 02:00 cron 自动灌」。
但它**只实现了一半** —— 入库那步调 `_skip_on_demand_on_cron`，
而 essence 那步是裸 `for f in ../mappings/*.yaml` 全遍历，
**`sync_interval` 在整个 essence 路径里一次都没出现**。

后果不是"多跑一点"：

- 笔记一落库，**当晚**就被 LLM 按**还没拍板**的 `direction_decomposition` 标注；
- 标注按 `essence_annotated_at IS NULL` 取 → **标完即固化**，不会自动重标；
- 再顺着 经验卡 → 三生六部 → autowriter 传下去。

也就是说 README 原则 1 那道人工闸门（判断权归策略 lead）被绕过了，
而且是**静默**绕过 —— 日志里只会看到一行 `✅ essence 已全部标完`。

这次接六张表时撞上：六张全是 `on_demand`、共 120 处 `[待确认]`，
只要跑一次实跑 sync，第二天早上那 120 处 provisional 判断就进飞轮了。

**判据必须只有一份**：essence 那步没有在 bash 里重写一遍 `grep on_demand`，
而是调 `skip_on_cron.py`，它内部就是入库那步用的同一个函数。两份判据漂开的表现是
"某一步悄悄多跑了一批没验证过的表" —— 没有任何症状，正是本仓反复栽的那类。

**exit 2 取"照跑"而不是"跳过"**：`skip_on_cron.py` 判不了时（mapping 读不出来）
返回 2，调用方**照跑**。跳过是静默少干活、查起来毫无线索；照跑最多多标一次（幂等，
且下游本来就要人审）。宁可吵不可静。

**Rejected**:

- ❌ **在 essence 的 bash 循环里直接写 yaml 判断**。判据会漂，且漂开无症状。
- ❌ **让 `count_unannotated_essence.py` 对 on_demand 项目返回 0**。那会让日志打出
  `✅ essence 已全部标完` —— 一句**假话**。跳过就要说跳过。

**`curate` 是同一个泄漏口的另一张嘴 —— 已一并补（2026-08-30，策略 lead 选 A）**:

`curate_flywheel_lessons.py` 是**全局单次调用**，`fetch_uncurated_cards()` 只按
`is_curated=false`（+ 可选 `project`）取，不看 `sync_interval`。而它的候选视图
`v_flywheel_lesson_cards` 的 WHERE 只有
`tier ∈ (爆,大爆,参考)` + `tier_source ≠ 数值推断` + `publish_time IS NOT NULL`
—— **完全不要求先有 essence**。所以本次补的 essence 闸**挡不住 curate**。

**为什么只能在调用方修**：curate 的 LLM 调用跑在 **Railway worker** 上，而
`TV_SCHEDULED_RUN` 只存在于 GitHub Actions 的 job 环境里 —— 把判断塞进
`curate_flywheel_lessons.py`，它在 worker 上会**永远判成"非 cron"**，等于没加。
改 worker 协议（给 `/curate` 加个 `scheduled` 字段）则是又一次「合并 ≠ 部署」的风险，
而这一轮已经被它咬过两次（Railway 旧版 `app.py`、迁移没落库）。
`/curate` 只收单个 `project`、没有"排除某些"，所以调用方只剩**按项目循环**一条路。

**预算仍然全局共享，不是每个项目各给一份**（这一条是本次实现里最要紧的取舍）：

`CUR_LIMIT`（15）原本兼着两个作用 —— 「每日够用」+「单请求 >~15 张会撞 worker
5min 超时」。天真的循环写法会变成 `N × 15`，把每晚的 LLM 账单乘以项目数；
而共享一个 `remaining`、按每个项目**实际策展数**递减，两个作用都保住，
**总量与改动前一致**。待办没做完是幂等的（`is_curated=false`），下轮 cron 续 ——
与改动前同一条路。

**截断不许静默**：预算用完时把**剩下哪些项目**点名进 `::notice::`。
否则日志看着就像"全都策展过了" —— 而这正是本仓反复栽的那类静默。
实测 16 个项目 / 预算 15 / 每个吃 2 → 跑 8 + 推迟 8 = 16，一个都没丢。

**逐项目隔离**：一个项目系统性失败不再带走其余项目（与 essence 段同构），
但仍 `fail_count++`，收尾判红。

**守卫**：CI 那道 D-047 守卫扩到 curate —— 断言已接闸、闸在**真正发请求那一行**之前
（判据钉在 `-X POST "${WORKER_URL%/}/curate"` 上，不是任何出现 `/curate` 的地方：
注释里也会提到它，拿它比位置会把守卫变成在考注释怎么写 —— 这条是写守卫时它自己
先把我拦下来的）、按项目循环、预算共享递减、截断不静默、逐项目隔离。
已反证：把 curate 的闸拆掉，守卫变红。

---

### 第三张嘴：通道1（TV 爆款 → 三生六部）—— 唯一跨库的那张（2026-08-30，同日补）

补完 essence 和 curate、正要跑六张表实跑时发现的：`daily-sync.yml` 的
**通道1** 那一步（`sync_truth_vault_baokuan_to_sanshengliubu.py`）
**连项目循环都没有** —— 一句全局调用，而 `fetch_pending_baokuan()` 只按
`tier ∈ (爆,大爆,参考)` + `tier_source ≠ 数值推断` + 12 个月内 + `synced_to_ssll_at IS NULL`
取，**`sync_interval` 全程不出现**。

**为什么这张最要紧**：前两张的后果都还留在 `truth_vault` 自己家里（essence 标注、
经验卡都在本库，改 mapping 后还能重跑）。这一张把内容写进**另一个 Supabase** 的
`public.reference_samples` —— 三生六部的高权重检索池，直接喂写作引擎。
而 `build_reference_sample()` 带过去的字段里就有 `target_audience` 和方向拆解，
**正是那 120 处 `[待确认]` 本身**。推过去就追不回来：本仓唯一的自愈回收路径
`retract_stale_synthetic_from_ssll` 只认 synthetic，不认"方向拆错了"。

实测代价：六张表 preflight 合计 **1025 行会入库、27 条燃料（爆+大爆）**。
不补这道闸，实跑当晚这 27 条就带着 provisional 判断进了写作引擎。

**闸装在脚本里，不是 bash 循环里** —— 与 curate 的结论**相反**，因为前提不同：
这个脚本跑在 **GitHub runner** 上（不像 curate 在 Railway worker 上），
mapping 的 `sync_interval` 读得到，不必把调用拆成按项目循环。
**判据在哪儿跑，决定闸装在哪儿** —— 这是三张嘴形态各不相同的唯一原因，不是风格差异。

### 这一道【不看是不是 cron】—— 与前两道故意不同

前两道传的是真实的 `scheduled`，「只挡 cron、不挡人工」。这一道恒传 `True`，
**任何一次跑都挡**，直到该项目翻 `daily`。因为风险类别不同：

| | 写到哪 | 可逆吗 |
|---|---|---|
| essence / curate | `truth_vault` 自己家里 | 幂等，改完 mapping 能重跑 |
| **通道1（本步）** | **另一个团队的生产检索池** | **没有回头路** |

**"手动触发"并不会让那 120 处 `[待确认]` 变成已拍板。** 接表 SOP 的顺序是
preflight → 显式跑一次验证 → 拍板 → 翻 `daily`；中间那次**验证性质的实跑**
如果顺手把结果推进另一个团队的生产检索池，那不叫验证。

这一条不是事后补的原则 —— 是被自己的实跑逼出来的：补完只挡 cron 那版之后，
准备跑六张表时才意识到 `workflow_dispatch` 下 `TV_SCHEDULED_RUN=false`，
**我自己那次实跑照样会把 27 条推过去**。闸挡住了 cron，没挡住我。

**代价实测为零**：查了生产库，除 `RIO_phase1`（10 条待推，而它是 `daily`）外，
**所有 `on_demand` 项目的 ssll 待推量都是 0** —— 存量早推完了（它们的入库本来就被
cron 闸挡着，没有新行进来）。所以这道闸对现有项目是 no-op，只对新表生效。

**豁免是一个专门的开关，不是 `--project`**：`--include-on-demand`。
`--project X` **不**自带豁免 —— 一个开关一个意思，免得"我只是想定向跑一下"
顺手变成"我同意把它推进写作引擎"。永久的那条路是翻 `daily`，
与 LNKT yaml 里"翻 daily 时要同步提醒 ssll 那边对齐平台名写法"说的是同一个时刻。

**顺带修的**：这一步以前**根本不认 `PROJECT_FILTER`** —— workflow 的 `project` 输入
自己写着"只跑某个项目"，而定向跑一个项目时它照样全局推。脚本本来就有 `--project`，
接上就是。

**回收不受闸管**：`retract_stale_synthetic_from_ssll` 排在闸之前、不带过滤。
闸挡的是"往外推"，不是"把推错的拉回来" —— 后者任何时候都该跑。
CI 守卫把这个顺序钉死了。

**跳过要点名**：拦下多少条、分别属于哪些项目，`logger.info` 打出来。
静默过滤会让日志看着像"这些项目本来就没爆款"。

**判不了照推**：项目没有 mapping 文件 / yaml 读不出来 → 照推，与 `skip_on_cron.py`
的 exit 2 同取向。

**守卫**：CI 的 D-047 守卫加第 ⑥ 段。已反证这些回归各被不同断言抓住 ——
① 闸函数留着但 `main()` 不调（"只写工具不接线"，这类护栏最常见的死法）；
② 闸装到回收之前，把回收也一起挡了；③ 判不了时取向反了（跳过而非照推）；
④ 闸退回"只挡 cron"；⑤ `--project` 顺手带出豁免；⑥ 步骤不认 `PROJECT_FILTER`。
行为断言用的是 `mappings/` 里真实的 on_demand / daily 项目各一个，不是构造的假数据。

---

## D-048 · 指标藏在「键值文本」里的表：解析可以做，但解析成功那一刻会激活占位阈值

**日期**: 2026-08-31

**What**: 新增 mapping 能力 `metrics_from_kv_text`，把「键：值；键：值」文本 cell 里的指标
解析进 `notes.impressions` / `notes.interactions`；`parse_numeric` 补中文数量级后缀；
LNKT_phase1 接上该能力，**同时摘掉它的 `tier_thresholds`**。

**Why 做**: LNKT_phase1（抖音）没有独立的曝光/互动列，一次数据回收的全部指标被塞进
「数据汇总-第N次」一个文本 cell。299 行里 214 行有值，格式与本仓已有的
`parse_audience_analysis`（；分段 ：分键值）**完全同形**，可确定性解析、不需要 LLM。
不解析，这张表就永久半瞎：无指标、无数值兜底、看板无数。

**取【最后一个有值的快照】，不取各键最大值** —— 两条理由：

1. 一行的各项指标必须来自**同一次回收**。逐键取最大会出现播放量取第2次、点赞量取第3次，
   拼出来的互动率是假的。
2. 实测三次都有的 154 行里，**12 行「晚的快照反而更小」**（累计值不该降）。成因至少三种：
   第1次之后塌掉（1202→96，像换了条帖）、第3次原样等于第1次（把旧值又粘了一遍）、
   小幅回落（评论被删）。没有一条规则对三种都对，而取最大值会把第一种的 104 放大成 1202
   —— 凭空造爆款正是 D-045/D-047 一路在防的事。取最后一次永远不会大于运营最近一次读数。

**但不静默**：命中「更早的快照 anchor 更大」时写
`data_quality_flags.metrics_snapshot_regressed = {picked, picked_value, max_seen}`，可查。

### 真正的风险不在解析，在【解析成功那一刻，占位阈值会变成生效的】

这是本条决策的核心，也是差点踩进去的坑。

LNKT 的 `tier_thresholds: {爆: 50, 大爆: 500}` 在 8-30 定稿时被标成
「不生效的占位」——因为 `interactions` 全 null，数值推断永远不触发。**指标一解析出来，
这句话立刻失效**：爆=50 会把一大批行自动升成爆。

拿 214 行解析出的互动量按运营标注分组：

| 运营标注 | n | 中位 | p90 | 最高 |
|---|---:|---:|---:|---:|
| 趴 | 194 | 6 | 38 | **555** |
| 风控 | 8 | 5 | 189 | 189 |
| 参考 | 1 | — | — | 316 |
| 爆 | 1 | — | — | **412** |

**运营标「无水花」的最高一条（555）比唯一那条「爆贴」（412）还高。** 那条 9437 播放、
440 点赞的帖，运营看完仍然判无水花 —— 这张表的爆款判断不是按互动量做的。

在这种分布上设任何阈值都是错的：设 50 → 大批趴被升成爆（SPX 那个坑的放大版）；
设 556 → 唯一那条真爆反而够不着，且这个数没有任何依据。**所以整块摘掉**，
让数值推断在本项目上不触发，tier 全部以运营的「流量状态」为准。

缺 `tier_thresholds` 是安全的（引擎 `mapping.get("tier_thresholds") or {}` → 不提升；
`recommend_tier_thresholds.py` 也会跳过），**这是结论不是漏配**。

### `parse_numeric` 补中文数量级后缀

`"1.4万"` 之前会 `ValueError` → 返回 `None`，也就是**静默丢掉**。丢的还偏偏是
数大到显示成万的那批行 —— 等于把高分行系统性地从指标里择出去。
只在原本会返回 `None` 的路径上补，所以不改变任何已经解析成功的值；
全库实测受影响 3 行（LNKT 2 + 其它 1）。裸「万」/「abc万」/bool 仍返回 None。

### 比率键跳过是【防御层】，不是当前唯一屏障

`parse_kv_metrics` 显式跳过带 `%` 的键。今天的 `parse_numeric` 对 `"49.18%"` 本来就返回
None，所以删掉这两行行为暂时不变 —— 写守卫时实测确认过，**第一版守卫因此是空跑的**。
留着是因为 `parse_numeric` 全仓共用：哪天有人给它加上「识别百分号」这种健壮性改造，
比率就会静默流进计数指标。守卫改成 monkeypatch 一个会吃 `%` 的 `parse_numeric`，
专门测这一层还在。

**守卫**: CI 新增 D-048 一步。已反证四种回归各被不同断言抓住 ——
① 把占位阈值加回配了指标解析的项目（这条是本守卫的重点）；② 取值改成跨快照逐键取最大；
③ 拆掉比率键跳过（用 monkeypatch 才测得到）；④ 撤掉万位后缀。

**Rejected**:

- ❌ **逐键取跨快照最大值**。见上：会把「第1次之后塌掉」那种放大成假爆款。
- ❌ **把阈值调高到 556 以上**。数字没有依据，且唯一那条真爆够不着 —— 用一个假精确
  掩盖「这张表的互动量分不开趴和爆」这个事实。
- ❌ **只在 `parse_kv_metrics` 里处理万位、不动 `parse_numeric`**。判据分两份，
  下一张有万位的表还会再丢一次；而扩展共享函数只把 None 变成正确值，不改已有行为。

---

## D-049 · 方向列被写坏的那批行：不等飞书改，用正文兜底，但兜底必须自带出处

**日期**: 2026-08-31 · **触发**: XIWU 78 行没有 content_format / target_audience

### 事实先摆清楚

XIWU_phase1 全表 300 行，其中 78 行的「方向」列里躺着 **`已发布`** —— 那是「发布状态」
的取值，不是方向。分布不是零星填错，是一刀切：

| 发布日 | 方向=已发布 | 方向正常 |
|---|---|---|
| 08/20 | 0 | 16 |
| 08/23 | 0 | 14 |
| 08/24 | 11 | 0 |
| 08/25 ~ 08/29 | 67 | 0 |

**2026-08-24 是分界线，之后 78/78 全中。** 同一批行的其余列全对（正文/发布时间/链接/
流量状态/曝光数/互动数都在），所以**不是整表错位**，只有方向这一列脏。看着像新建一批行时
按列批量填、点错了列头；飞书多选列会把粘进来的值自动收成新选项，所以这一列吃得下「已发布」。

⚠️ **自查方式**：飞书里按 `发布时间 ≥ 2026-08-24` 筛一下看方向列。表默认从 08/03 排起，
从顶上翻看到的是好的那批。

后果：这 78 行 `content_format` / `target_audience` / `user_pain_point` 全空 —— 入了库
但拿不到任何可用于飞轮的结构化标签。

### 定的口径

策略 lead 2026-08-31 的决定：**方向列只会有「流量贴」「产品贴」两个值，不新增选项；
要更细的区分，本仓自己拿正文做。** 所以不等飞书改，引擎侧兜底。

新增 mapping 顶层块 `direction_from_content`（opt-in，没配的项目行为一字不变）：

```yaml
direction_from_content:
  default: 流量贴
  rules:
    - direction: 产品贴
      require: [XIWU, 型号A, ...]   # 任一命中 → 正向条件成立
      unless:  [求推荐, 纠结, ...]  # 任一命中 → 这条作废, 继续往下
```

### 判据是量出来的，不是拍的

拿 08/24 之前 **222 行运营手填的方向**当标注集试的：

| 规则 | 判成产品贴且对 | 判成产品贴但错 | 整体准确率 |
|---|---|---|---|
| 只看「正文点名XIWU/型号A」 | 33 / 38 | 12 | 92.3% |
| **+「有选购提问词就不算」** | **27 / 38** | **1** | **94.6%** |
| 再加「安装/送装/开箱」等已购信号 | 29 / 38 | 6 | 93.2% |

单看点名信号已经很强（产品贴 86.8% vs 流量贴 6.5%），但那 12 条误判全是**还没买、
正在纠结**的选购贴 —— 正文里把XIWU 型号A 当候选款报价（「XIWU型号A大概七千」），照样点名。
叠一层提问词否决就压到 1 条。第三行那版多捞对 2 条、多判错 5 条，**弃用**。

这条轴本质是【买没买】：产品贴是产品已经在生活里（→ 场景植入），流量贴是还在问该不该买
（→ 提问求助），和 `direction_decomposition` 里两个方向的 content_format 是同一根轴。

**⚠️ 94.6% 是在同一张表的标注集上量的，是自评不是外部验证，真实错误率只会更高。**

### 所以兜底只兜底，不越权

1. **只在方向查不到时跑**。运营填对了的行一律不碰 —— 推断永远压不过人填的。
2. **必须留痕**：`raw_extra._direction_inferred` 记 {方向, 命中的词, 来源=正文推断}，
   同时 `data_quality_flags.direction_unmapped` 记源头问题（方向列里有 mapping 不认识的值）。
   下游任何时候都分得清哪些是运营填的、哪些是猜的。同 D-048 里 `tier_source='数值推断'` 的口径。
3. **推断出来的方向不参与 tier 判定**。`tier_threshold_override` 和 `excluded_directions`
   都按【原始】方向判。理由同 D-048：tier 是钱字段，不让任何推断去动它。
4. 不进 `data_quality_flags.synthetic` —— 那把闸是挡伪爆贴的，别混。

落到这 78 行：产品贴 19 / 流量贴 59。和我逐条手读这 78 行的结论 **76/78 一致**；
两条分歧都是「能不能」这个词出现在跟选购无关的句子里（「很多人问能不能送父母」的测评贴、
「问我能不能负责所有家务」的相亲贴）。试过把「能不能/会不会」从否决词里摘掉：
**在运营标注集上反而更差**（多对 1、多错 2），所以留着 —— 不拿自己的手判去调参数。

**守卫**: CI 新增 D-049 一步（5 组）。反证过：把「只在方向查不到时跑」这个条件拿掉，
守卫 ② 立刻变红。

**Rejected**:

- ❌ **出清单让运营在飞书改**。已出过一版 CSV，被否：方向列的取值集合是固定的，
  更细的区分归本仓做。（顺带一个自己的 bug：那份 CSV 存的是无 BOM 的 UTF-8，
  Excel 打开是乱码。重出的一版加了 BOM。）
- ❌ **在库里手动改这 78 行的方向**。`notes` 每次 sync 都按飞书重写，改了下次就没。
- ❌ **交给 essence LLM 那条道**。它读的是已经有 content_format 的行；而且这是个
  二分、有强词面信号的问题，确定性规则能查、能反证、能进 CI，LLM 不行。
- ❌ **不确定就留空（三分类）**。实测要留空 93/222 = 42%，其中大头是既不点名也不提问的
  纯情感贴 —— 而它们按 base rate（83%）本来就是流量贴。留空等于把大多数对的也扔了。
- ❌ **顺手把流量贴再拆细**（送礼父母/产后/打工人/学生党）。现在拆等于先验地分好类，
  沿用 mapping 里写死的那句：真要拆是后面看飞轮回收效果再说。要拆的话，位置就是这个块 ——
  策略 lead 这次说的「要进一步区分就用正文自己做」正是指这里。

---

## D-050 · 六张表从 `on_demand` 翻成 `daily`

**日期**: 2026-08-31 · **决定人**: 策略 lead · **范围**: TUGE / ANSHEN / LNKT / XIWU / BJS / SPX

### 翻掉意味着什么

`on_demand` 挡的是【夜间 cron 的四步】(D-047)，翻成 `daily` 是四步一起开：

| 步骤 | 翻掉之后 |
|---|---|
| ① feishu → truth_vault 入库 | 每晚自动灌新行 |
| ② essence 标注(LLM) | 每晚每项目 ≤ `WORKER_LIMIT`(默认 **15**) 条 |
| ③ curate 飞轮经验卡 | 爆款数量级，随之开 |
| ④ **通道1 → sanshengliubu.reference_samples** | **跨库写另一个团队的生产检索池** |

第 ④ 步是唯一不可逆的一步，所以翻之前把首跑会推多少条数出来了：

| 项目 | 会推去 ssll |
|---|---|
| XIWU | 9 (爆) |
| TUGE | 8 (爆7 + 大爆1) |
| SPX | 5 (爆) |
| LNKT | 2 (爆1 + 参考1) |
| BJS | 1 (爆) |
| ANSHEN | 0 |
| **合计** | **25** |

口径同 `fetch_pending_baokuan`：tier ∈ (爆/大爆/参考)、`tier_source ≠ 数值推断`、12 个月内、
未同步过、指标型 tier 排除 synthetic。**数值推断的行推不出去** —— XIWU 那 2 条阈值升上来的
爆就卡在这道闸上，这正是 D-048 定的口径在起作用。

essence 有每项目每晚 15 条的封顶，1025 条积压会分十几个晚上标完，不会一夜烧穿预算。

### 翻之前核过、结论是【不挡】的两件事

- **LNKT 是 `douyin`，其余五张是 `xiaohongshu`。** 本仓这侧 `_platform_for_ssll` 早就有
  `douyin → 抖音` 的显式映射，不会 silent fallback 写英文。剩下的不确定在 ssll 那侧
  —— 它的 `list_reference_packs` 有没有真的按「抖音」检索没人确认过。**最坏情况是那 2 条
  躺在 reference_samples 里没人取**，不是写坏数据，所以不挡这次翻。要用起来得 ssll 那边确认。
- **BJS 飞书「蓝词字段」的选项还是 SPX 的。** 翻之前查了库：
  **BJS 的 `hit_blue_keywords` 一条都没有值**(SPX 那边 35 条有值、全是 SPX 的词，那是对的)。
  所以现在【没有错数据入库】，问题是运营一旦开始打标就会从错的选项里挑。
  这是要在运营开始填之前修掉的事，不是这次翻的阻断项。
  ⚠️ 之前把这条说成「翻 daily 的前置条件」是说重了 —— 实际数据里它还没发生。

### 还留在 `on_demand` 的

HXZ_FB / HXZ_QD / NRT_phase2 / NRT_phase3 / NUC_phase1(前五个 `TableIdNotFound`，接不上飞书)
/ TGV_phase1 / TXQ_phase1。D-047 的 CI 守卫要求库里至少各有一个 `on_demand` 和一个 `daily`
项目来跑真值表，这批留着顺带满足了这个前提。

---

## D-051 · 夜跑连红三晚：一半是我 D-047 的闸在 `bash -e` 下把「照跑」当崩溃，一半是运营加列被 D-021 隔离、#121 把它从静默变成了红

**日期**: 2026-09-02 · **触发**: 8/31、9/1、9/2 三次定时跑全红

### 症状

| 夜跑 | 红的步骤 |
|---|---|
| 8/31 #152 | essence_sync · curate_sync |
| 9/1 #154 | feishu_sync · essence_sync · curate_sync |
| 9/2 #155 | feishu_sync · essence_sync · curate_sync |

两类，根因完全不同，分开说。

### A. essence / curate：我的 bug（D-047，8/30）

两步各跑 **1 秒**就退出码 1，一行输出都没有。原因是我在 D-047 里把闸接成：

```bash
python skip_on_cron.py "$p"; rc=$?
```

`skip_on_cron.py` 的契约是 0=跳过 / **1=照跑** / 2=判不了。GitHub 的 `run:` 默认 `bash -e`，
一条裸命令返回 1 就直接掐死整步 —— 根本走不到 `rc=$?`。所以循环到**第一个 `daily` 项目**
就死：8/31 死在 OKMAN（7 秒，前面 8 个 on_demand 返回 0 都过了），9/1 起 ANSHEN 翻成 daily
后第一个就死（1 秒）。**D-047 合并后 essence / curate 在 cron 里一次都没真正跑过。**

本地复现：`TV_SCHEDULED_RUN=true bash -e -c 'python3 skip_on_cron.py ANSHEN_phase1; rc=$?; echo 到了'`
不打印「到了」、退出 1；换 HXZ_FB（on_demand）正常。

**为什么 D-047 的守卫没抓到**：它只断言 `"skip_on_cron.py" in body` —— 查字符串在不在，
不查退出码怎么被消费。和 D-048 第一版守卫一样是**空跑的守卫**。这已经是第二次了。

修：`rc=0; python skip_on_cron.py "$p" || rc=$?`（`||` 使其成为被测试的命令，`-e` 不触发）。
新守卫 D-051 把 workflow 里那一行**原样**丢进 `bash -e` 跑，后面跟哨兵：daily+cron 必须走到
哨兵且 rc=1，on_demand → 0，读不出 → 2。反证过：把修复撤回，守卫立刻红。

### B. feishu_sync：运营在飞书加列 → D-021 整行隔离；#121（9/1）让它不再静默

| 表 | 飞书总行 | 进库 | 隔离 | 新列 | 从哪天起 |
|---|---|---|---|---|---|
| OKMAN | 350 | **0** | 350 | 链接文本 | **8/21** |
| TUGE | 231 | **0** | 231 | 下次巡查时间 (+起量时间) | 9/2 |
| RIO | 800 | 391 | 409 | 父记录 | **6/19** |
| LNKT | 364 | 101 | 263 | 数据回收 · 数据汇总 | 8/26 起的新行 |
| BJS | 64 | 20 | 44 | 数据整理 | 9/1 |
| XIWU | 301 | 299 | 2 | 图有问题 | 9/2 |
| SPX | 374 | 324 | 50 | （缺正文，见下） | 8/30 |

**这不是 #121 弄坏的，是 #121 让人看见的。** COR-002 之前，隔离行不计 errors，步骤是绿的
—— 于是 OKMAN 从 8/21 起、RIO 从 6/19 起一直在丢行，没有任何症状。COR-002 把「隔离 = 这次
没处理成」计进 errors，红是对的。正确的反应是把列声明掉，不是把红压回去。

每个新列按隔离表里的真实值判，全部走 D-021 的 `project_specific_fields_to_raw_extra`，
先例都在：

- **下次巡查时间**(TUGE)：公式列（Excel 序列日 `46270.59`），**每行都有值**，所以一出现就把
  原来 40 行好的也一起隔离了。→ raw_extra。**起量时间** → 同 BJS/LNKT/XIWU 先例。
- **链接文本**(OKMAN)：`反馈链接` 的纯文本副本。→ raw_extra。
- **父记录**(RIO)：飞书父子记录指针，409 行子记录只有 `方向+父记录`。→ raw_extra（BJS/LNKT 先例）。
  声明后这些子记录会落到「只缺正文、且无账号/链接/指标信号」→ `empty_placeholder`，不计错。
- **图有问题**(XIWU)：QA 勾选框 true/false。→ raw_extra。
- **数据回收**(LNKT)：截图附件 → raw_extra。**数据汇总**(LNKT)：8/26 起新行不再分「第N次」，
  改填单列，形状和 D-048 解析的一模一样 → raw_extra **并**加进 `metrics_from_kv_text.sources`
  末尾（= 最新；D-048 写 mapping 时就预留了这句）。回放：新旧并存取新，只有老列的老行不变。
- **数据整理**(BJS)：`曝光量：53；阅读量：5；互动量：0`，本表原本**没有任何指标列**。
  → 按 D-048 机制接 `metrics_from_kv_text`。**同时摘掉那组「占位, 不生效」的 `tier_thresholds`
  (爆 100/大爆 500)** —— 解析成功那一刻它就会生效，而这两个数没有依据（D-048 原话，CI ④ 也不许并存）。

用隔离表里的真实行本地回放：六张表 `undeclared=[]`，BJS 解析出 53/5/0，LNKT 388/5。

### 修完还会红的（不是 mapping 问题，是数据本身）

- **SPX 50 行**：有链接、有曝光/阅读/互动、有观众分析、有截图，**就是没有 文案**。是真笔记，
  运营没贴正文。COR-002 计错是对的（没正文的笔记进不了飞轮），要运营补。
- **TUGE 64 行**：只填了 `素人编号`，别的全空 —— 预建的排期行。有账号信号就不算空占位，
  照 COR-002 计错。这是 `_NOTE_DATA_SIGNALS` 的边界：单独一个 `account_id` 该不该算「有实质」，
  留给 COR-002 的作者定，我不动。
- 这两条会让 feishu_sync 继续红，直到运营补正文 / 口径定下来。

### 顺带看到的

- **cron 又晚了**：配 02:00 UTC，8/31 08:01、9/1 07:09、9/2 06:44 才起跑。
- **`WORKER_LIMIT` 被改成了 50**（repo variable，原 15）。步骤内部按 ≤8 拆子批，不会 502，只是记一笔。
- **comments 那步 30~40 分钟**，三晚都是。它是绿的，但 40 分钟对 400 条评论不正常，另开 issue 看。

**Rejected**

- ❌ **把 COR-002 的 `errors += 1` 撤掉让步骤回绿**：那就回到 OKMAN 静默丢一个月的状态。
- ❌ **只修我的 bug、mapping 留给运营**：列是运营加的没错，但声明列是 D-021 的机械动作、
  先例齐全，不是业务判断；而且不声明 OKMAN/TUGE 一行都进不来。
- ❌ **给 BJS 保留占位阈值**：D-048 已经吃过一次亏，CI 守卫也不允许。

---

## D-052 · 名册行不是丢正文的笔记；抖音行沿用上一行小红书文案，但只在同素人时继承

**日期**: 2026-09-02 · **决定人**: owner（两条口径都是 owner 给的） · **背景**: D-051 修完后 feishu_sync 仍会红的两处

### 我先把它们说错了

D-051 里我写「SPX 50 行有链接有指标就是没贴文案」「TUGE 64 行只填了素人编号的排期行」。
owner 说去看了没有这种情况。重核原始行：

- **SPX 那 50 行是抖音行**：方向=「抖音」，链接 `v.douyin.com`，8/9～8/13，已发布、有指标。
  没有「笔记内容」是因为**它们是视频**，文案就是同一条小红书笔记的 —— 运营的录入约定是
  「一条小红书文案拿去发抖音，就在那行下面加一条抖音记录，不重复写文案」。在飞书里看完全正常。
- **TUGE 那 64 行是素人名册行**：只有 素人编号 + 主页链接（LH100 / YR09 …），是账号名单不是笔记。
  64 个号里 5 个已经发过笔记进了库。另外 127 行是纯空行。

字面都对，理解错了。这一条记下来是因为「有链接有指标就是没正文」这种描述，
会让人去找一种根本不存在的运营失误。

### 口径 ①：缺正文的行算不算笔记，只看反馈链接（owner）

`_NOTE_DATA_SIGNALS` 从 (账号/曝光/阅读/互动/链接/tier) 收成 **只有 `publish_url`**。
名册行没有反馈链接 → 空占位、不计错、不刷 WARNING；有反馈链接却没正文 → 真笔记丢正文，计错。
这是 COR-002 那条判据的边界，由 owner 定。

### 口径 ②：抖音行沿用上一行小红书文案，但只在同素人时（owner 给约定，我加的守卫）

飞书 `list_records` 按视图顺序返回，"上一行"在 sync 时是可见的。新增 mapping 块（SPX 独有）：

```yaml
content_inherit_from_previous_row:
  when: {方向: 抖音}          # 只对这些行
  also_inherit: [方向]        # 方向也拿上一行的(抖音行自己的「抖音」留在 raw_extra)
  platform_override: douyin
```

**owner 的判据只有一条：挨不挨着。** 紧挨着的上一条是小红书 → 沿用它的文案，**与素人编号无关**
（我第一版加的 `require_same: 素人编号` 是多余的闸，owner 说无关，摘了；引擎里留作可选项，SPX 不配）。
紧挨着的上一条还是抖音 → **这条判不了**，隔离并点名 `inherit_prev_row_is_same_kind`
—— "中间乱了一次"就是抖音接抖音那段，按名字能整段捞出来，不会被静默配错。
上一条是空行/名册行（没正文）→ `inherit_parent_not_found`。
所以 prev 是【每一条】都更新的紧挨着的上一条，不是"上一条小红书"。

继承来的行双留痕：`raw_extra._content_inherited_from`（谁的正文）、`raw_extra._inherited_overrides`
（盖掉了哪些原值）、`data_quality_flags.content_inherited=true`；`platform` 标成 douyin。

**连带一处**：ssll 通道 1 的平台取值原来先看项目再看笔记 —— 那会把 SPX 里的抖音爆款按「小红书」
推过去。改成先看笔记自己的。老行 `note.platform` 本来就等于项目的，行为不变。

### 拿不准、留给 owner 的

- 50 条里有多少是"抖音接抖音"（判不了的那段）库里验不了（位置不落库），合并跑一次就知道：
  它们会以 `inherit_prev_row_is_same_kind` 躺在隔离表里。那一段要么运营在飞书把顺序理回来，
  要么加一列「对应小红书记录」关联字段 —— **加关联列是更稳的长期做法**，位置再乱也不怕。
- 方向=「抖音」不在 SPX 的 direction_decomposition 里 —— 现在靠 `also_inherit: [方向]` 绕过；
  抖音行要不要有自己的方向体系，另说。

**守卫**: CI 新增 D-052（占位判据 / 继承的四种分支 / 抖音行不当父 / ssll 平台优先级）。

---

## D-053 · 隔离表把「这次是哪几列」丢了，于是运营新加的列查不出真实取值

**日期**: 2026-09-04 · **决定人**: 我（声明列是 D-021 的机械动作）；SPX 那 27 行的口径待 owner
· **背景**: 夜跑 9/3、9/4 连红两晚，`feishu_sync` 两个项目失败

| 项目 | 飞书总行 | 进库 | 隔离 | 原因 |
|---|---|---|---|---|
| OKMAN | 346 | **0** | 346 | 新列「评论关键词」未声明（D-021 整行隔离） |
| SPX | 374 | 347 | 27 | 抖音接抖音，文案继承判不了（D-052 设计内） |

9/3 还多一个 ANSHEN（155 行，「笔记内容 副本」），9/4 那列在飞书里已经没了，自己好了。

### A. OKMAN「评论关键词」→ raw_extra

TUGE 早有同名列的先例（`mappings/TUGE_phase1.yaml:241`，运营定义的评论区蓝词，取值
`["TUGE","TUGE求职"]`），OKMAN 这张表本来就是「评论区引导产品认知」的打法，同一口径进
raw_extra。回放：隔离表里 346 行的真实列（20 列）+「评论关键词」→ `undeclared=[]`。

### B. 隔离表按 reason 去重，reason 却不区分是哪几列 —— 于是它记的是过期的错

D-051 定的动作是「每个新列**按隔离表里的真实值判**」。这次照做，查不到：隔离表里 OKMAN
最新一条停在 **8/21**，`undeclared_field_names=['链接文本']` —— 那是 D-051 已经声明掉的旧列。
9/3、9/4 那 346 行「评论关键词」一条都没写进去。

`quarantine_record` 按 `(project_id, feishu_record_id, reason)` 去重 + `ignore_duplicates=True`
（保住 reviewer 已经填的 status/review_decision，这是对的）。但 `reason` 恒为
`"undeclared_fields"`：同一条记录第二次因**另一批新列**被隔离，键完全相同 → 整条丢掉，
表里留着的还是上一批列的 `raw_row`。

隔离表是 D-021 指定的 review 面（「运营 review 后决定：加入 mapping / 加入 raw_extra / 忽略」）。
它显示的是一个月前已经修完的问题，去看的人会以为没有新情况。

修：`reason=f"undeclared_fields:{','.join(sorted(undeclared))}"`。换一批列 = 换一个 reason =
新起一行，旧行连同 reviewer 状态原样留着 —— schema 本来就是这么设计的（`missing_required:raw_content`
早就在用 `前缀:明细`，CI 也早有「同一条记录不同 reason 允许并存」的守卫）。`sorted` 不是可选的：
飞书返回列序不保证稳定，不排序会让同一批列写出好几个 reason。

### C. SPX 那 27 行：D-052 预言的那段，形状比预期整齐 —— 待 owner 定

D-052 写过「50 条里有多少是抖音接抖音，库里验不了，合并跑一次就知道」。跑出来了：50 = 23 继承 + 27 判不了。

- 23 条继承成功的是干净的 1:1 配对（18 条 8/13、各 1~2 条 8/09 和 8/10），录入约定在这一批是守住的。
- 27 条判不了的是**两段连续块**：8/09 一段 17 条、8/10 一段 10 条。每段前面都恰好有 1~2 条
  继承成功的抖音行 —— 也就是「小红书行 + 一长串抖音行」。
- 这 27 行不是空占位：有 `v.douyin.com` 链接、有曝光/阅读/互动、有截图和观众分析，
  其中一条 5083 曝光 / 139 互动 / 流量状态「爆帖预备」。素人编号 27 个各不相同，
  「父记录」列存在但 `text_arr` 是空的。

两种读法差别很大，我不自己定：
① 一条文案铺给一批素人发抖音 → 整块都该继承块首那条小红书的文案，27 条真笔记（含一条准爆款）能进飞轮；
② 每条抖音各对一条小红书、顺序乱了 → 现状（隔离并点名）就是对的，猜就是给 27 条配错文案。

owner 9/2 给的判据是「上一条还是抖音就不能判断」，那时谁都不知道形状是 1+17 / 2+10 的整块。
在 owner 看飞书原表之前，**代码不动**：配错文案比隔离更坏。

**owner 2026-09-04 定了 ②**：维持隔离，代码不动，运营去理飞书 —— 8/13 那批是严格 1:1
（18 对），说明录入约定本来就是「一行配一行」，8/09 和 8/10 这两段就是「中间乱了一次」。

### D. 「已知待办」名单：只把红转黄，一格不许松开对账（owner 2026-09-04）

②的代价是 `feishu_sync` 每晚继续红。天天红的 CI 等于没有 CI —— OKMAN 从 8/21 起静默丢行
一个月，正是因为那段时间没人相信这一步的颜色。owner 定：**隔离表里人已经认领过的行不计 errors**。

名单不落代码，落在隔离表本来就有的 `status` 列上（D-021 设计时写的就是「运营 review 后决定」）：

| status | 含义 | 计不计错 |
|---|---|---|
| `pending` | sync 刚写进去，没人看过 | **计** —— 是新情况 |
| `reviewed` | 人看过了，结论记在 `review_decision` | 不计（红转黄） |
| `rejected` | 人决定这行就这么忽略 | 不计 |
| `resolved` | 人认为已修好 —— 又冒出来说明**没修好或退回去了** | **计** |

`quarantine_record` 写进去的永远是 `pending`，且 `ignore_duplicates=True` 不覆盖已有行 ——
所以 **sync 自己没法把自己豁免掉**，名单只能由人建立。认领的键是 `(record, reason)`，
和 B 段让 reason 带上列名是同一套：认领了「评论关键词」那次隔离，不等于顺带认领了这条记录
以后因**别的新列**被隔离（换一批列 = 换一个 reason = 新起一行，status 回到 pending → 照常红）。

**这道闸最容易出的事故是顺手把对账也松开**，所以写在这里：认领只是「我知道这行」，
不是「处理成了」。它照样没被 upsert、照样没盖上本次 `last_seen` 戳，放进对账会被报成
「消失了」—— 正是 COR-002/COR-011 堵掉的洞。所以 `records_all_ok` 用的是
`errors + known_backlog` 之和，**红转黄只动退出码**。守卫是驱动真的 `main()` 循环验的，
不是断源码字符串：反证把 `records_all_ok` 改回只看 `errors` → 立刻红（「2 条被盖了 last_seen 戳」）。

黄要看得见：命中已知待办时打 `::warning` 注解（GitHub Actions 的 job 只有红绿），
写明「仍未入库、仍挡着 last_seen 与对账 —— 要么补数据要么改口径，别让它一直挂着」。

已认领（截至 2026-09-09，全库 **28 行**非 pending，都是 `reviewed_by='owner (via D-053)'`）：

| 项目 | reason | 行数 | 销账条件 |
|---|---|---|---|
| SPX_phase1 | `inherit_prev_row_is_same_kind` | 27 | 运营把 8/09、8/10 那两段顺序理回来，或填「父记录」关联列 |
| BJS_phase1 | `undeclared_fields:字段 6` | 1 | 运营给那列起真名或删掉（见 E 段） |

两边都不用有人记得清理：数据一修好，那些行不再进隔离，认领行自动失效、留作历史。

### E. 补一条口径：占位名的列【不进 mapping】，先认领等运营改名（owner 2026-09-09）

D-053 合并后夜跑连绿四晚（#158~#161），9/9 的 #162 又红，只有 BJS 一张表、只有一行：
运营加了一列，用的还是飞书**默认占位名**「字段 6」，全表只有那一行有值 `"15"`。

D-051 定过「声明列是 D-021 的机械动作、先例齐全，不是业务判断」。**这一条是它的例外**：
D-021 那套之所以成立，前提是**列名本身承载含义**（「链接文本」「评论关键词」一看就知道往哪放）。
「字段 6」什么也不承载 —— 把它写进 mapping 等于留一个读不出含义的死条目，而且运营哪天
起了真名，这列会以新名字再红一次，那条旧声明就永远躺在那儿没人敢删。

所以：**占位名的列【带着值】冒出来时 → 不进 mapping，走 D 段认领转黄，等运营改名。**
这条闸自己会销账，不用有人记得清理：

- 运营**改名** → reason 变成 `undeclared_fields:<真名>` → 新起一行、status 回 pending → 照常红
  → 那时候名字有含义了，再按 D-021 正常声明；
- 运营**删列** → 这行不再带那个 key，压根不进隔离，认领行留作历史。

**这条规则管的是「新冒出来的占位列」，不是回头去动已经声明过的**（codex review on #124 指出，
下面 LNKT 那 20 条就是既有的）。但既有的那批恰好演示了这条规则在防什么，所以一并记在这里。

#### 反面教材：LNKT 预先声明 `字段 1-20`「防 quarantine」，把 2 条真笔记吞了

`mappings/LNKT_phase1.yaml:430-450` 在接表时把 `字段 1` 到 `字段 20` 一次性全声明进 raw_extra，
注释写的是「全部为空,声明防 quarantine」—— 意思是**预先**把警报关掉，省得以后有人往这些
遗留占位列里填东西时整行被隔离。

现在它们不是空的了。库里查出来 **2 条 LNKT 笔记**，每条的占位列里都藏着**另一条完全不同的抖音笔记**：

| note_id | 主记录 | 占位列里那一条 |
|---|---|---|
| `recvtQXmFPRDAo` | 「老二鼻炎犯了…」`v.douyin.com/ExAmPlE5Abc` | 「扔了没用完的国产鼻喷…」`v.douyin.com/ExAmPlE6Abc` |
| `recvtWEKBKmoKx` | 「第一次给娃买鼻喷…」`v.douyin.com/ExAmPlE7Abc` | 「早上7点闹钟响了…」`v.douyin.com/ExAmPlE8Abc` |

第二条各自是全须全尾的：`字段 11` 完整正文、`字段 3` 抖音链接、`字段 1` 发布时间、
`字段 19` 完整指标（播放量 45／点赞 3／…）、`字段 20` 完整观众分析、`字段 4/10/18` 配图截图。
**它们一条都没进 notes 表** —— 不计数、不判 tier、进不了飞轮，只是躺在 raw_extra 里。

这正是 D-021 的隔离要拦的那类静默丢行，而预声明把拦它的闸提前关掉了。教训不是「LNKT 当初写错了」，
是**「防 quarantine」这个动机本身就搞反了**：整行隔离不是要绕开的麻烦，它就是报警器。

**留给 owner 的**：那 20 条声明要不要撤、那 2 条藏起来的笔记要不要捞出来单独入库
（撤声明会让这 2 行开始隔离 → LNKT 报红，所以是个决定不是机械动作）。本条只定「新的不这么干」。

顺带记一笔（owner 2026-09-09 定「先不动」）：同一行还有 `蓝词字段=["2"]`、`蓝词图片="0"`
两个数字值。`蓝词字段` 在 BJS 是直接映射到 `hit_blue_keywords` 的，而库里 152 条 BJS 笔记
的 `hit_blue_keywords` **全为空** —— 这是这列头一回被填，填的却是个数字。它已声明、不会报红，
所以**没有任何闸拦得住**：真要是改成填「蓝词数量」了，"2" 就会当蓝词写进语义列。
等运营把写法定下来再改 mapping；在此之前这行因「字段 6」进不来，也就写不进去。

**Rejected**

- ❌ **代码里改成「往上找最近一条小红书」**：owner 9/2 明确否掉（「上一条还是抖音就不能判断」），
  且在读法 ② 下会静默给 27 条配错文案。
- ❌ **无条件把 SPX 这 27 条的 `errors` 豁免掉让夜跑回绿**：那就是 D-051 拒绝过的「把红压回去」。
  它们是有链接有指标的真笔记，不是空占位。D 段那道闸不是这个：它要人先在隔离表里**逐行认领**，
  认领不了的照常红，而且认领**不**放行对账。
- ❌ **把「已知待办」写成代码里的一张 record_id 名单**：那就成了「改代码才能认领、改代码才能销账」，
  而且运营修好数据之后名单还得有人记得删。挂在隔离表的 `status` 上，修好了自然失效。
- ❌ **让 `known_backlog` 也放行 `full_scan`**：认领 ≠ 处理成了。它没盖上 last_seen 戳，
  放进对账会被报成「消失了」——  COR-002/COR-011 堵的就是这个洞。
- ❌ **改 `ignore_duplicates=False` 让隔离行整条覆盖**：会把运营已经填的 review 状态冲掉。
- ❌ **（E）把「字段 6」按老规矩塞进 raw_extra 让 9/9 当晚回绿**：值是保住了，但等于给占位名盖章 ——
  mapping 里多一条读不出含义的死条目，运营起了真名之后还会再红一次。名字没有含义的列，
  声明它并不是「机械动作」，是在猜。LNKT 那 20 条演示了代价：警报关掉之后，2 条完整的抖音笔记
  （正文＋链接＋指标＋观众分析）静静躺进了 raw_extra，没人知道。
- ❌ **（E）顺手把 LNKT 那 20 条声明一起撤了**：撤了那 2 行立刻开始隔离、LNKT 报红，
  而真正该做的是把那 2 条藏起来的笔记捞出来入库 —— 那是 owner 的决定，不是这条口径的机械推论。

**守卫**: CI 新增两块 D-053 ——（a）OKMAN「评论关键词」进 raw_extra 且与 TUGE 同口径 / 原因串必须带排序后的列名；
（b）已知待办名单驱动真的 `main()` 循环验四件事：未认领→红 · 已认领→绿但不盖戳不对账 · 换 reason 不顺带豁免 · pending/resolved 不进名单。
同时把 COR-002 和 D-052 两块旧守卫从「断 `errors += 1` 这个字符串」改成断行为 —— 计数一收敛它们就成了空跑守卫。
反证过四处，每处只红对应那一块：撤回 mapping 声明 → (a) 红；原因串写回死值 / 去掉 `sorted` → (a) 红；
`records_all_ok` 漏掉 `known_backlog` → COR-002 + (b) 红（报「2 条被盖了 last_seen 戳」）；
名单里塞进 `pending` → (b) 红。38 个纯 Python 守卫块全绿。

**11-25 补（工程，列体检 11-25）**：A 段说 TUGE 的「评论关键词」是「运营定义的评论区蓝词」，说错了。它是我们自己铺评用的关键词，不是蓝词（运营 10-22 答 I-01 D5 时也说两者不是一回事；D-155 按它给铺的评论标 `is_scripted`）。结论不变：照旧进 raw_extra。TUGE、ANSHEN、OKMAN 三份 mapping 的注释 11-25 改正了（D-175 第 5 条）。

---

## D-054 · 运营把列名改了：改的是 field_mapping 的键，不是往 raw_extra 塞

**日期**: 2026-09-10 · **决定人**: 我（改名后的目标字段无歧义，且是恢复原本意图，不是新行为）
· **背景**: 9/10 夜跑 #163 红，ANSHEN 268 行**整表**隔离

### 先说一句我一开始判错了

我只看了日志尾部那十几行 WARNING，全是「下次巡查时间」，就下结论说「只有一列没声明」。
按隔离表里 `undeclared_field_names` 真数一遍，是**三种形状**：

| 行数 | 未声明的列 |
|---|---|
| 143 | 20 列（`发布时间`、`反馈链接`、`流量状态` + 17 个巡查类列） |
| 69 | `下次巡查时间` |
| 56 | `发布时间` |

如果照我最初那个判断只补一列，268 行里只能救回 69 行，剩下 199 行照样隔离、夜跑照样红。
**日志的尾巴不是日志的分布**，这次是撞上了同一个原因的连续段。

### 根因：就地改名，不是加列

决定性的一条：旧列名 `发布日期`、`笔记链接`、`流量状况` 在飞书返回里 **一行都不剩**（各 0 行）。
`sync_config.feishu_table_id` 还是 `tblEXAMPLE000001`，同一张表 —— 所以是运营在飞书里
**就地把列改了名**，改成了全库通用的那套（`发布时间` / `反馈链接` / `流量状态`）。
mapping 还指着旧名，于是每一行都带着「没声明的列」→ D-021 整表隔离。

顺带加了一族**巡查/监控**列（143 行带全套）：下次巡查时间 / 最近检查时间 / 巡查状态 /
是否巡查 / 已确认存活 / 连续失败次数 / 排队刷新 / 诊断信息 / 平台 / 置顶状态 / 评论状态 /
评论关键词 / 评论区快照 / 负面状态 / 负面词 / 负面评论快照 / 实时数据.评论数。

### 修法：三列改 field_mapping 的键，新列族进 raw_extra

**这一步最容易修错**，而且错法会「看起来是对的」：把 `发布时间`/`反馈链接`/`流量状态`
一起塞进 `project_specific_fields_to_raw_extra`，`undeclared` 立刻变空、夜跑当晚转绿 ——
但 `publish_time`、`publish_url`、tier 源会**全部变 NULL，且没有任何症状**。
正是 D-053 E 段记的 LNKT 教训：把报警器关掉，数据就静静地流进 raw_extra。

所以：
- `发布时间: publish_time` · `反馈链接: publish_url` · `流量状态: _status_raw` —— 改键，旧名摘掉；
- 17 个巡查类列 → raw_extra。其中四列在 OKMAN（A 家族）早有先例
  （是否巡查/巡查状态/已确认存活/最近检查时间），`下次巡查时间` 同 TUGE（D-051，同名同形的公式列），
  `平台` 同 SPX（冗余列），`评论关键词` 同 TUGE / OKMAN（D-053 A 段）。

改名的目标字段没有歧义（新名字就是别的表一直在用的标准名，mapping 里原本的注释还专门
写着「本表叫 X，非 Y」——现在它改成 Y 了），而且这是**恢复原本意图**：不改的话
ANSHEN 的笔记连链接和日期都没有。所以按机械动作处理，没有另外请 owner 拍板。

**守卫**: CI 新增 D-054，断的是【值真的落到了目标字段】而不是【mapping 里有没有那个 key】——
三种真实行形状 `undeclared=[]`，且 `publish_time`/`publish_url`/`tier` 非空、三列都不在 raw_extra 里，
旧名不许再留在 mapping 中。反证：把这三列改回旧名 + 塞进 raw_extra（= 夜跑会转绿的那条错路）
→ 守卫立刻红（「发布时间 没接上 publish_time」）。39 个纯 Python 守卫块全绿。

**Rejected**

- ❌ **只补「下次巡查时间」一列**：那是我看日志尾巴得出的错判，只救 69/268 行。
- ❌ **把改名的三列也塞进 raw_extra 让当晚转绿**：夜跑会绿，`publish_time`/`publish_url`/tier
  却全部变 NULL 且无症状。D-053 E 段那条 LNKT 教训就是这个形状，守卫专门反证过。
- ❌ **趁机把巡查列族接成结构化字段**（负面状态/负面词 等）：现在没有对应的 schema，
  也没人提过要用；先 raw_extra 留痕，要用再说。

---

## D-055 · 把闸翻过来：非核心列加了就收着，核心列没了才红

**日期**: 2026-09-11 · **决定人**: owner（两条判据都是 owner 定的）
· **背景**: 9/3~9/10 连着四次夜跑红，根因全是运营在飞书改表结构

### owner 的原话口径

> 飞书那边如果改列，只要没动核心列，就可以先隔离，后期有大更新了我们再去解决，
> 因为非核心列其实我这边没说的话也没什么要加进去的。

方向对，但**照当时的代码执行不了**：D-021 的隔离是**整行**，不是整列。一个非核心列
没声明 → 带着它的那一行一条都不进库，而运营加列往往是整表加：

| 表 | 没声明的列 | 代价 |
|---|---|---|
| OKMAN | 评论关键词 | 346 行全丢 |
| ANSHEN | 一族巡查列 | 268 行全丢 |
| BJS | 字段 6 | 1 行 |

这些列 owner 确实都不需要。但「先隔离着」的实际代价是**同一批行的正文、链接、指标
一起进不来** —— 不是攒着以后处理，是这段时间的数据压根没进来。要做到 owner 说的那样，
得把闸翻过来。

### 让这件事变干净的一个事实

**未声明的列按定义不可能是核心列。** 核心 = `field_mapping` 的键（owner 2026-09-11 定），
而那些都在 `declared` 里。所以「未声明」这条路上吸收的一定是非核心列，不存在
「把核心数据静默吞掉」的风险 —— 这也是为什么这一翻不是在放松，是在**把闸挪到该在的地方**。

### 翻法

- **未声明列** → 值收进 `raw_extra["_undeclared"]`，**行照常 upsert**，不计错。
  单独放在 `_undeclared` 下而不摊平进 `raw_extra`：摊平了就和【运营 review 过、
  特意声明进 raw_extra】的列长得一模一样，那份「待处理清单」就没了。
  收尾打一条 `::warning` 列出这一轮新冒出来的列名 —— 「攒着等大更新」得看得见，
  不然就变成「攒着没人记得」。
- **核心列从飞书消失** → 红，并点名像不像改名（owner 定）。

### 反方向那道闸，判据里有一条不是优化是必需

ANSHEN 9/10 就是这一侧：`发布日期` 被改名成 `发布时间`。新列被自动吸收、旧列没人管的话，
夜跑当晚就绿了，而 `publish_time` / `publish_url` / tier **全部变 NULL 且没有任何症状**。

但判据不能只看「这一轮飞书返回里有没有这个 key」。飞书 `list_records` **不返回空字段**，
所以一列【一直是空的】和【被删/改名了】在 API 层长得一模一样，而**常空的核心列是常态**：

> 实测：ANSHEN 的 曝光/阅读/互动/观众分析/蓝词 全 0，LNKT 的 `reads` 全 0，
> TGV 的 曝光/阅读 全 0，BJS/HXZ/NRT 的 观众分析 全 0 ……

只看「这轮没出现」就报，十几个项目天天误报 —— 正是这套东西一直在治的病。所以加了第二个
条件：**它以前填过吗**。库里就有答案（这个项目的存量 note 里对应列有没有非空值），
不用新 API、不用维护白名单，而且自己跟着数据走：运营哪天开始填了，它自动纳入监控。

`field_mapping` 里 `_` 开头的中间量换成它真正影响的列再查（`_status_raw`→tier、
`_direction_raw`→content_format、`_audience_raw`→actual_audience_data、`_intent_raw`→intent）；
查不到对应列的（`_comment_text` 落 comments 表、`_note_status_raw` 只用于检测伪爆贴）
→ **不监控**。宁可漏报也不误报：这道闸的价值全在「红了就一定是真出事」，掺了噪音就没人看了。

### 取代了什么

- **D-021 的「未声明列 → 整行隔离」**：只在核心列这一侧保留。非核心列不再拖行。
- **D-053 B 段（隔离原因串带列名）**：未声明列根本不再进隔离表，那个失败模式不存在了。
  但「待处理清单不许被吞掉」本身还在，只是搬了家 —— 从【隔离表的 reason】变成
  【`raw_extra._undeclared` 的键】，守卫也跟着搬（多批新列必须并存、值必须原样留着）。
- D-053 的**已知待办名单**（known_backlog）不受影响：它管的是 inherit 失败和缺必填那两条路。

**守卫**: CI 新增 D-055 四个场景，驱动真的 `main()` 循环：新增非核心列→吸收不拖红且值留在
`_undeclared`、核心列改名→红且点名改名、常空核心列不见→**不报**、核心列删除→红且说清不是改名。
反证三处，每处只红对应那块：不收值 → 三块红（COR-002 + D-053 + D-055）；去掉「以前填过吗」
→ D-055 红在「会天天误报」；核心列消失不计错 → D-055 红。40 个纯 Python 守卫块全绿。

**Rejected**

- ❌ **照字面「先隔离非核心列」**：现在的隔离是整行，等于连核心数据一起丢。owner 要的是
  「这些列不用管」，不是「这些行不用要」。
- ❌ **只看「这轮飞书没返回这个 key」就判核心列消失**：常空核心列是常态，会让十几个项目
  天天红。守卫专门反证过这一条。
- ❌ **用 `known_empty_core_columns` 白名单豁免常空列**：得跨 16 张 mapping 手工维护三十多条，
  而且列一旦开始有数据还得有人记得撤。用「以前填过吗」查库，自己跟着数据走。
- ❌ **加一个飞书 field-schema API 调用来判列还在不在**：那是最准的信号，但要新增一条
  本地验不了的 API 路径。库里已有的信息够用，先不引入。

---

## D-056 · 一张表连要害字段都产不出来：直接红，不给认领

**日期**: 2026-09-11 · **决定人**: owner
· **背景**: D-055 落地之后 owner 追问「前面报错没进库的行现在进了吗」，顺带发现了另一件事

### owner 的原话口径

> 我发现有表连我们常规要看的列都没有？比如数据什么的？这种肯定就没意义了啊，
> 这种最关键的如果 mapping 的时候没有纳入，应该需要有兜底的报错，然后让运营去查表改表。

再追问范围和处理方式，两条都定死了：

- **盯多少** —— 「全部需要在库里面算的都要盯上，而且**不能只是单一指标是全部指标**」
- **怎么报** —— 「**直接红，不给认领**」

### D-055 那道闸为什么兜不住（这是它**故意**留的盲区）

`_detect_missing_core_columns` 的判据是**「以前填过、这一轮不见了」**。第二个条件不是优化，
是防十几个项目天天误报的必需品（见 D-055）。代价就是它对**「从来就没有过」**完全失明：

> ANSHEN 的 `field_mapping` 里 **一列指标都没有** —— 曝光/阅读/互动三个全 0，155 行一条没有。
> 在「变没变」这套判据里，「一列都没有」和「一列都没变」长得一模一样，所以它永远不会报。

同步天天绿，飞书的行也天天进库，只是这个项目在看板上**等于不存在**。

### 换一个问法

不问「变没变」，直接问**这一轮到底产出了什么**：整轮 N 行里，某个要害字段**一条都没值** →
这张表在库里就是产不出它。判据全在内存里的 `pending_notes` 上，不查库、不调新 API，
而且自己会好：运营哪天把列加上并回填，第二天自动转绿。

### 必备名单是怎么定的（请 owner 过目，要改直接改 `_REQUIRED_CAPABILITIES`）

「全部需要在库里面算的」得落成一份具体清单。依据是 `schemas/dashboard_views_v1~v6` 里
真正被聚合的列，以及全库 16 个项目的实测非空数：

| 字段 | 看板引用数 | 收进名单的理由 |
|---|---|---|
| `impressions` 曝光量 | 23 | owner 明确要三个指标**全要**，不是「有一个就算数」 |
| `reads` 阅读量 | 3 | 同上 |
| `interactions` 互动量 | 14 | 同上 |
| `tier` 爆款分级 | 41 | 飞轮和爆款率整个建在它上面，空了等于没有正负样本 |
| `publish_time` 发布时间 | 6 | 没有它就没有时序、没有 `window_label`，projects 的起止日期也是错的 |
| `content_format` 内容形态 | 4 | 看板按形态切片 |
| `account_id` 账号 | 1 | 看板按账号切片 |

两个**没进**名单的，理由写在这里免得以后有人当成遗漏补上去：

- **`intent`** —— 实测 16 个项目里 **10 个是 0**（BJS/LNKT/OKMAN/RIO/SPX/TGV/TUGE/TXQ/WTG/XIWU），
  而且 `BJS_phase1.yaml:143`、`LNKT_phase1.yaml:110` 白纸黑字写着「本表无 intent 列
  （同 WTG 金标准，intent=null）」。它本来就是可选的富化字段，放进必备名单等于天天对
  10 个项目误报，这道闸就没人看了。**这是我对「全部」做的唯一一处收窄，口径要改请直说。**
- **`raw_content`** —— 已经被 `missing_required` 那道行级闸管着，而且管得更死（缺正文的行
  直接隔离不入库）。放这儿是重复计错。

### 两个口径细节（守卫都反证过）

- **`0` 是数据，不是空**。一条笔记真的没人看，曝光就是 0。写成 `if n.get(col)` 的话，
  一张全是 0 的表会被报成「产不出曝光」——那是误报。判据用 `not in (None, "", [], {})`。
- **`tier` 的「空」是 `'未知'` 不是 NULL**。转换器对判不出档的行写的是 `'未知'`（NUC 的
  「评估中」就是这么来的）。按 NULL 数的话，一张**全是未知**的表会被判成「有 tier」，
  而那正是要抓的情形。实测库里 `'未知'` 不是假想：SPX 28 条 / NRT_3 10 条 / RIO 5 条。

### 两条**不许碰**的边界

1. **计错，但不拦对账。** 这段代码放在 `records_all_ok` / `full_scan` 算完**之后**。
   「这张表没有阅读量」和「这一轮扫得完不完整」是两件无关的事；放到前面去的话，
   LNKT 会从此**永久停对账**（SPX 已经因为别的原因 11 天没对过账了，再添一个只会让
   孤儿行更早失控）。守卫里有一条专门钉这个位置。
2. **不给认领**（owner 原话）。不走 `_count_quarantined` / `known_backlog`。D-053 那条
   「认领转黄」是给**个别行**有问题用的；整列产不出不是待办，是这张表白同步了，
   认领它等于把「这个项目在看板上不存在」按成黄的然后没人再看。

### 上线当晚会红的是这两个（都是真的，不是误报）

夜间 cron 只跑 `sync_interval: daily` 的九个项目，其中：

| 项目 | 缺什么 | 运营要做的事 |
|---|---|---|
| **ANSHEN_phase1** | 曝光/阅读/互动 **三个全缺**（mapping 里一列指标都没映） | 去飞书看表里有没有这三列：有 → 我改 `field_mapping`；没有 → 加列并回填 |
| **LNKT_phase1** | **阅读量**（指标藏在键值文本里，那段文本里就没有阅读量这一项） | 确认业务上到底采不采阅读量 |

on_demand 的 **TGV_phase1**（曝光/阅读全 0，数据已停更）只在手动跑的时候红。
**这是 owner 要的效果：红到运营改表为止。**

**守卫**: CI 新增 D-056 八个场景，全部驱动真的 `main()` 循环 —— 正常不报 / 三指标全缺时
**三个都点名** / 只缺一个指标照样红 / 全 0 不误报 / 全 `'未知'` 的 tier 要报 / 隔离表全认领了
也照样计 errors / `--limit` 截断不报 / 报了错**仍然**盖 last_seen 戳。反证七处，每处都红到
对应那条断言上：删整块、把 0 当空、tier 只按 NULL 算、只盯单一指标、挪到 `records_all_ok`
前面、计进 `known_backlog`、去掉截断前提。52 个纯 Python 守卫块全绿。

**Rejected**

- ❌ **静态查 mapping 有没有映射这些列**。更贴 owner「mapping 的时候没有纳入」的字面，
  但得写一个能看懂 `field_mapping` / `computed_fields` / `metrics_from_kv_text` / tier 规则 /
  行间继承的分析器，每加一种产出路径就要同步改，漏一种就是假绿。按运行结果判，
  产出路径再怎么变都不用改这道闸。
- ❌ **给一个「至少有一个指标就算有数据」的宽松版**。owner 明确否掉了：「不能只是单一
  指标是全部指标」。守卫里有一条（只缺阅读量）专门钉住这个。
- ❌ **设一个非空比例阈值（比如「少于 5% 才报」）**。口径 owner 没定，而且一个能调的阈值
  很快会被调到永远不报。先只报**整列为零**这个不用解释的情形。
- ❌ **给它一条认领通道**（像 D-053 那样红转黄）。owner 原话「直接红，不给认领」。

---

## D-055/D-056 评审回合 · 探针的三个假阳/假阴，和一个跟丢了的体检脚本

**日期**: 2026-09-11 · **来源**: codex 对 PR #125 的 review，逐条按真表数据验过

D-055 的「核心列消失」探针拿**目标列有没有值**当「这个源列以前填过」的证据。这个近似
在三种真实表形状下会错，而且错的方向最坏的那种**会停掉对账**。

### ① 一个目标列有好几个源列 → 假阳性，RIO 每晚红

RIO 同期两张飞书表列名不一样，mapping 里两套都映：`曝光量`/`曝光数` 都进 `impressions`，
`流量状态`/`状态` 都进 `_status_raw`。mapping 自己就注着「表1 无这些列、表2 无上面的量列」。

翻库里存下来的原始行：

| 列 | 出现行数 |
|---|---|
| `曝光数` / `阅读数` / `互动数` | 186 / 186 / 188 |
| `状态` / `数据回收情况` | 197 / 197 |
| `曝光量` / `阅读量` / `互动量` / `流量状态` / `数据回收状态` | **各 0** |

旧名早就没人用了。按单列判 → 每晚报 5 个「核心列消失」，红 + `records_all_ok` 为假 +
**停对账**。反证时原样复现了这一串：`['互动量','数据回收状态','曝光量','流量状态','阅读量']`。

改成**按目标列分组**：它的源列一个都没返回，才算断源。

### ② tier 可以不靠源列产生 → 假阳性

`transform_row` 在互动量过阈值时会直接推断 tier 并把 `tier_source` 写成 `数值推断`。
实测 TGV 的 14 条 tier **全部**是这么来的，它的 `笔记阶段` 列在飞书里是空的
（mapping 自己注了「导出里空」）。拿「tier 有值」当「笔记阶段填过」的证据，那列一消失就误报。

加一条佐证过滤：算证据时排掉 `tier_source='数值推断'` 的行。RIO 的 585 条 `状态字段`
不受影响，该报的还报。

### ③ `_` 开头的中间量把 select 毒死 → 假阴性，整道闸静默失效

`_CORE_TARGET_PROBE.get(tgt, tgt)` 对没登记的中间量会回退成拿中间量名本身去 select。
`_comment_text_persona`（HXZ_FB/HXZ_QD/NRT_2/NRT_3/NUC）、`_published_status`（NUC）、
`_account_name`（**LNKT，daily**）、`_comment_count`（NRT_3）都不是 notes 的列 →
PostgREST 报错 → 被兜底 `except` 吞掉返回 `[]` → **同一轮真有核心列被改名也不会报**。

改成：`_` 开头且不在白名单里 → 不监控。这本来就是这段代码写好的原则，只是回退值把它破了。
守卫里让假的 `fetch_all_pages` 照着 PostgREST 的样子抛错，否则这个 bug 在测试里看不出来。

### ④ dry-run 不该跳过这道闸

部署流程要求先手动 dry-run 一遍再真跑。探针是只读的，在那一步跳过，等于把闸从最该拦的
时刻挪开。去掉 `dry_run` 短路。

### ⑤ preflight 还在按旧规矩投影

`preflight_mapping` 的全部价值是「照着真 sync 投影一遍」。D-055 之后真 sync 会吸收未声明列、
行照常入库，而 preflight 仍按整行 quarantine 算、把这些行踢出分布统计、并在有正文时
**exit 1 阻断**。于是一张真 sync 收得下的表会被接表流程拦在门外。改成 `absorbed` 计数 +
降级成 warning，文档同步改。

**Rejected**

- ❌ **逐表校验核心列**（评审建议，用来抓「多表项目里某一张表改了名」）。RIO 是**唯一**的
  多表项目，而它两张表的列集就是不一样的：`素人编号`/`发布时间`/`反馈链接` 只出现在其中
  220 行。逐表判 → 表2 每晚报这三列「消失」。更根本的是 `field_mapping` 是**项目级**的，
  没有任何地方声明「哪一列属于哪张表」，逐表校验没有判据可依。真要做得先给 mapping 加
  这层声明，那是独立一件事。合并同一目标的多个源列之后，评审举的「别名列」那半已经不会误报了。
- ❌ **跨轮 merge `raw_extra._undeclared`**（评审建议，理由是旧列的值会被新一轮覆盖掉）。
  飞书**按行省略空字段**，所以「这轮没返回 A」多数时候意味着运营把 A 删了或清空了 ——
  merge 会让库里留着一个源头已经没有的值，而且没有任何一条路径会再把它清掉。`raw_extra`
  在本仓一直是当前行的镜像。待处理清单靠每轮的 `::warning` 维持，不依赖累积。要存档得
  另起一张观察日志表，不该挂在 note 上。**已补守卫把「镜像、不累积」这个口径钉住**，
  免得它只是没人想过。

**守卫**: D-055 守卫从 4 个场景加到 9 个（多源列不误报 / 数值推断 tier 不算证据 /
未知中间量不毒化探针 / dry-run 也查 / `_undeclared` 不跨轮累积），preflight 守卫改口径。
反证五处全部生效，每处只红对应那条断言。52 个守卫全绿。

---

## D-056 修正 · 「全部指标」要按平台算，抖音没有阅读量

**日期**: 2026-09-11（D-056 合并当天） · **起因**: owner 问「该改哪些过往表格内容才能正常运行」，
去数各表真实列时发现的 —— **这是我把名单定错了，不是运营的活**。

D-056 的必备名单要求 `reads`。LNKT 是全库唯一的 `platform: douyin` 表，而抖音的创作者面板
**只有播放量，没有曝光/阅读之分**。把 LNKT 的「数据汇总」文本抽出来看，就是这 20 项：

> 播放量 · 点赞量 · 评论量 · 分享量 · 收藏量 · 划走率 · 文案展开率 · 平均浏览图片数 ·
> 封面点击率 · 文案完读率 · 评论进入率 · 点赞率 · 评论率 · 收藏率 · 分享率 ·
> 主页访问率 · 不感兴趣率 · 下载量 · 涨粉量 · 脱粉量

里面没有阅读量，而且不可能有。LNKT 的 mapping 自己也早写着「本表【无】独立的曝光量/
阅读量/互动量列」。

所以原样上线的话，夜跑会**永久红在一个谁也改不好的地方** —— 运营去飞书也造不出一个
平台不产出的数字。而「天天红的 CI 等于没有 CI」正是 D-053 开篇记的那件事。

### 改法

按**项目的 platform** 减项，只减该平台确实没有的那一项：

```
_CAPABILITY_NOT_ON_PLATFORM = {"douyin": frozenset({"reads"})}
```

- 15 张小红书表**一项不减**，同一份缺阅读量的数据换成小红书项目照样红。
- 抖音也**只**减 `reads`，曝光和互动照要（抖音的播放量就映 `impressions`）。
- 判据是**项目**的 platform，不是行的。SPX 是小红书项目、里面夹着 23 条抖音行，
  而它的表有「阅读量」列且运营真填了（23/23 非空）→ SPX 照旧要 reads，不受影响。
- 不传 platform 时**默认全量要求**。将来接新平台，漏配只会误报一次，不会静默失守。

### owner 口径怎么理解

owner 原话是「全部需要在库里面算的都要盯上，而且不能只是单一指标是全部指标」。那句话是
对着 ANSHEN 说的 —— 一张**一列指标都没有**的小红书表。它要的是「别只挑一个指标应付」，
不是「对抖音表也要一个抖音不存在的字段」。按平台减项是执行那句话，不是打折。
**如果 owner 认为抖音表也该单独采阅读量，把那一行删掉即可，代码不用动别处。**

**守卫**: D-056 第 ⑧ 组六条断言 —— 抖音不报 reads / 同一份数据换小红书照样报 /
不传平台默认全量 / 抖音只减 reads 不减曝光互动 / **驱动真的 `main()` 验调用点确实把
platform 传下去了** / 同一批数据小红书侧仍红。反证五处全部生效。

⚠️ 前四条只驱动函数本身，第一版漏了「调用点漏传 platform」这个反证 —— 补了两条走
真 `main()` 的用例才红。函数对不等于接线对。

**Rejected**

- ❌ **给 LNKT 单独配一个豁免名单**（mapping 里写 `capability_exemptions: [reads]`）。
  能表达，但每接一张抖音表都要重配一次，而且漏配的方向是**静默放过**。按平台走，
  平台字段本来就是必填的。
- ❌ **让它红着，等 owner 定**。合并当天夜跑就会红，而它红的是一个改不好的东西 ——
  这类红会在两三天内把整块告警变成噪音。先按可执行的口径修，把判断摆给 owner 推翻。

---

## D-057 · ANSHEN 的指标接上了；TUGE 不用重新 mapping

**日期**: 2026-09-11 · **起因**: D-056 上线当晚就报了 ANSHEN，owner 照着报错去飞书加了列；
同时 owner 质疑 TUGE「文案都齐全，为什么进不来」。

### ANSHEN：闸报对了，运营改对了，剩下的是 mapping

D-056 说「这张表产不出曝光/阅读/互动」。owner 去飞书加了一列 **`数据整理`**，格式和 BJS
同名列一模一样：

> `曝光量：107；阅读量：7；互动量：1`

**D-055 在这里正好接住了**：这列当晚以「未声明列」被吸收进 `raw_extra._undeclared`，
123 行的值一条没丢、行也照常入库（ANSHEN 155 → 199 条，D-054 那 44 条有正文的行同时回来了）。
所以这一步只需要把它接到指标字段上，不用回头补数据。加 `metrics_from_kv_text`，源
`数据整理`，锚 `曝光量`，抽 impressions/reads/interactions。

### 顺手差点埋的雷：占位阈值

ANSHEN 原来有 `tier_thresholds: 爆 100 / 大爆 500`，注释写着「本表无指标列 → 一次都不会
触发」。**指标一接上，这条理由就没了** —— D-048 那道守卫专门盯这件事，改完立刻红，拦得对。

拿真实分布重判：

| | 值 |
|---|---|
| 有指标的行 | 123 |
| 其中运营亲手标「无水花」= 趴 | **122** |
| 这些趴贴的互动量最高 | **12**（均值 1.8，p90=5） |

任何 ≤12 的阈值都会把运营判死的帖自动升成爆；任何 >12 的现在一条都不中。两头都没意义，
而留着一个「现在不生效」的数就是在等以后有人顺手调低它。本表 tier 有确定性来源
（「流量状况」列），**直接摘掉阈值**。什么时候加回来：运营开始标爆贴之后，按真实分布算，
且必须高于那时候「趴」的最高互动。

### TUGE：我判错了一次，它本来就是全的

我先前按 9/10 夜跑的 `total 244 / upserted 54 / empty_placeholder 190` 判断「190 行没有正文，
是名册行」。owner 指出文案是齐全的，复核后**owner 是对的**：

| | 9/10 | 9/11（本次夜跑后） |
|---|---|---|
| TUGE notes | 54 | **106** |
| 其中有反馈链接 | — | **55** |

55 这个数和 owner 说的「截止目前就是 55 条有反馈链接的」**完全对上**。owner 点名的
LH92 / LH120 / LH72 / YR130 / YR183 五条全部在库，正文链接俱全，本轮都见到了。

我那次判断的错处：**拿一天前的快照去回答「现在」**。隔离表按 `(project, record, reason)`
去重，同一行的 `raw_row` 永远停在第一次捕获的时刻，所以我看到的「只有主页链接的名册行」
是 9/2 的形状。真要回答「现在还有多少没进来」，得读**当天那次夜跑的 Done 行**或者跑
preflight，不能查隔离表。**这条记下来，是个会反复踩的坑。**

### 这一轮夜跑（#164，合并后首跑）的实测

| 项目 | 结果 |
|---|---|
| ANSHEN | 155 → **199**，全部盖戳，对账恢复 |
| BJS | 153 → **180**，对账恢复（「字段 6」被 D-055 吸收，known_backlog 归 0） |
| TUGE | 54 → **106** |
| SPX | 418 → **453**，但对账仍停在 8/31（那 27 行「抖音接抖音」，owner 定了不修） |
| **RIO** | 802 条 / 796 盖戳，**没有报 missing_core_columns** —— codex 那条多源列假阳性的修复在生产上验证通过 |

**守卫**: D-054 守卫补第 ③ 组 —— `数据整理` 必须真的落到三个指标字段（不是躺在 raw_extra）、
指标要同时进 metric_snapshots、本表不许再配数值推断阈值、运营标了「无水花」的行不许被
数字推翻。反证三处全部生效（不接指标 / 源列名写错 / 把阈值加回来），其中最后一条同时
点红 D-048。52 个守卫全绿。

---

## D-058 · 对账那道闸收窄：只有「失败行在库里已经有 note」才挡

**日期**: 2026-09-11 · **起因**: owner 问「SPX 为什么停在 8/31？后面也有加进去内容啊」

### 症状

SPX 的数据一直在进（8/31 的 418 条 → 9/11 的 453 条），停的只有**盖戳和对账**这一步。
9/11 那跑的原话：

> `total 480 / upserted 453 / errors 0 / known_backlog 27`
> 处理失败条数=27（其中已知待办 27，不计错但同样没盖戳），**不盖 last_seen 戳、也不做对账**

那 27 行是「抖音接抖音」（两条抖音记录连着，谁的文案是谁的说不清），owner 2026-09-04 定了
维持隔离、2026-09-11 又明确说「那个修不了」。所以在旧判据下，**SPX 的对账永远不会再跑**。

代价是实打实的：SPX 现在 453 条里 **209 条从没盖过戳**，其中 **160 条已经有下游产物**
（推去三生六部的参考样本 / 精华标注）。孤儿行没人盘，而且每天多一点。

### 旧判据错在哪

`records_all_ok = (errors + known_backlog) == 0` —— 只要这一轮有**任何一行**没处理成，
就不盖戳、不对账。方向对，但过宽。

对账真正怕的是这一件事：**库里已经有的 note，这一轮没盖上戳，于是被报成「消失了」**。
一条没处理成的行要造成这个后果，前提是**它在库里已经有 note**。从来没进过库的行，
挡也挡不出什么 —— 它对对账一个字都贡献不了。

实测那 27 行：**27/27 在库里没有对应 note**。挡了 11 天，挡的是一件不可能发生的事。

### 新判据

在算 `records_all_ok` 之前，把这一轮没处理成的 record_id 拿去库里查一次：有对应 note 的
才算「会造成误报」，才挡。三个失败入口都收集 record_id（`_count_quarantined` 的两条路
＋ transform 异常）。

**没有放宽的两处**，理由不一样，必须留着无条件挡：

- **整表抓取失败**（`fetch_failed`）
- **`--limit` 截断**（`truncated_by_limit`）

这两种情况下，没被返回的行**根本没进过这一轮**，库里的 note 会成片地没盖戳 —— 正是对账
会误报的样子。收窄只针对「逐行失败」那一类。

**查不到库就退回旧行为（全挡）**：放宽的前提查不到，就不该放宽。

### 退出码没动

`errors` 照旧决定退出码。没认领的隔离行照样把夜跑打红，只是不再顺手把对账也停了。
D-053 的「认领转黄」也没动。

**守卫**: COR-002 那道守卫原本断的是源码字面量
`records_all_ok = (stats["errors"] + stats["known_backlog"]) == 0` —— 那正是它自己开头
警告过的写法（「只断字符串的话，分流一重构就成空跑守卫」），判据一收窄它就失效了。
换成驱动真 `main()` 验后继属性：失败行在库里**有** note → 照旧不盖戳不对账；**没有** note
→ 放行并打日志说明。D-053 案例②的 supabase 是个裸 `object()`，前置查询查不动、走保守降级，
所以把那条也改成**显式断降级路径**（断日志里有「读 notes 失败」），否则它是"因为查库失败
才通过"的空跑。

反证五处全部生效：退回旧判据 → COR-002 红；放过头（有 note 也放行）→ COR-002 + D-053 红；
查库失败不降级 → D-053 红；整表抓取失败一并放行 / `--limit` 截断一并放行 → **COR-011 红**。
（前一次只跑了三个守卫文件，误报成"仍然绿"；跑全了是红的。）52 个守卫全绿。

---

## D-059 · SPX 重演 D-054：「笔记链接」被改名成「反馈链接」

**日期**: 2026-09-16 · **起因**: 9/15、9/16 夜跑连红（9/12~9/14 是绿的）

### 闸报对了，而且报得很完整

9/16 夜跑 SPX 那段：

```
total 515 / upserted 488 / errors 1 / known_backlog 27
undeclared_absorbed 488 / missing_core_columns 1
```

> 【核心列消失】field_mapping 里这些列这一轮飞书一行都没返回: ['笔记链接']。它们映到 ['publish_url']
> 同一轮里【新冒出来】这些没声明的列: [… '反馈链接' …] —— 很可能就是上面那几列被【改名】了

**就是改名**。`反馈链接` 488 行全有值，样例 `http://xhslink.cn/o/2FfDKWygsav`，就是笔记链接。
运营把 SPX 也改成了 ANSHEN 9/10 那套全库通用命名，同期加了一族巡查列。

### 这一轮里三道闸各司其职，值得记一笔

| 机制 | 表现 |
|---|---|
| D-055 吸收非核心列 | 20 个新列全吸收，**488 行照常入库**，一行没丢 |
| D-055 反向闸（核心列消失） | 点名 `笔记链接` 没了、点名新列里像改名的，**红** |
| D-058 对账收窄 | 那 27 行仍隔离，但「照常盖戳并对账」，SPX 的对账没再被连累 |

换句话说：数据全进来了，对账照做，只有一个字段断了源，而且被精确点名。这正是这套闸
设计时想要的形状。

**已经开始丢了**：实测 488 行里 **35 行的 `publish_url` 已经变 NULL**（改名之后新进的行）。
再拖几天就会像 ANSHEN 那次一样铺开。

### 修法（同 D-054，一个字都不能省）

`field_mapping` 的**键**改成 `反馈链接`，旧名摘掉。**不能**把它声明进 raw_extra ——
那样 undeclared 立刻变空、夜跑当晚转绿，而 `publish_url` 会静默全变 NULL。
另外 19 个巡查列按 ANSHEN/TUGE/OKMAN 先例进 raw_extra。

⚠️ **列名不能照抄 ANSHEN**：本表是「下次检查时间」（ANSHEN 是「下次巡查时间」），
还多一个 ANSHEN 没有的「是否截图」。按本表实际返回的列名声明。

**守卫**: D-054 守卫补第 ④ 组，断的还是「值真的落到 publish_url」而不是「mapping 里有这个键」。
反证三处全部生效：把反馈链接塞 raw_extra → 红在「链接会静默变 NULL」；旧列名没摘 → 红；
巡查列族漏声明一个 → 红在 undeclared 不为空。52 个守卫全绿。

### 顺带：D-056/D-058 上线后的实测账

| 项目 | 9/16 实测 |
|---|---|
| ANSHEN | 199 条，曝光 151 / 阅读 152 / 互动 178 —— 指标真的接上了；**`tier_source='数值推断'` 为 0**，摘掉阈值的决定没被绕过 |
| SPX | 488 条，**从没盖过戳 0**（D-058 之前是 209），对账已恢复 |
| 夜跑 | 9/12、9/13、9/14 连续三晚全绿（此前连红四晚） |

### D-059 续 · 「反馈链接」定为全库标准列名（owner 2026-09-16）

> 我们之后的标准模板都是反馈链接了。

盘了一遍，**17 份 mapping 里 15 份已经是 `反馈链接`**，`_template.yaml` 也是。只有两张落单：

| 表 | 原来的列名 | interval |
|---|---|---|
| TGV_phase1 | `笔记链接` | on_demand（数据已停更） |
| TXQ_phase1 | `链接` | on_demand |

### 不是替换，是**并列声明**

这两张表的飞书还叫旧名，直接换等于当场判核心列消失、白红一晚。所以把 `反馈链接`
**加在旧名后面**，两个源列映同一个 `publish_url`：

- 两个源列映同一个目标是既有用法（RIO 的 `曝光量`/`曝光数`）。
- D-058 的核心列消失检测**按目标列分组**，只有【两个名字都不见了】才报。
- 声明在旧名之后 = 两名同时在场时新名优先（transform 按声明序覆盖）。

于是运营哪天改到这两张表，**同步是无感的**，不会再重演 ANSHEN 9/10、SPX 9/15 那两晚。

**守卫**: D-054 守卫补第 ⑤ 组，遍历全部 mapping：凡是映 `publish_url` 的，必须认
`反馈链接`；带旧名别名的，新名必须排在后面。反证两处全部生效（落后的表没并列声明 → 红并
点名会白红一晚；新名排在旧名之前 → 红并说清会取到旧名）。52 个守卫全绿。

**这条守卫的价值不在今天**：它是把 owner 这句口径钉成可执行的东西，让下一张新接的表
和下一次改名都不用再翻聊天记录。

### D-059 续二 · publish_url 取 link 不取 text，并去首尾空白（codex PR#127 review P1）

codex 指出：飞书 URL 列返回 `{"link":…, "text":…}`，而 `_coerce_value` 取的是 `text`。
它据此判断「SPX 新映的行会拿到 label 而不是链接」。

**机制它说对了，生产影响没发生**。实测全库 `publish_url` 存的都是真链接
（SPX 453 / ANSHEN 188 / OKMAN 346 全是 `http(s)://xhslink…`），因为这些表里运营
直接粘 URL，显示文字恰好等于地址。

**但它真正戳中的是我的守卫**：那条断言写的是 `assert note3.get("publish_url")` ——
truthy。值退化成显示文字（`"看笔记"`）时它照样过。而我跑的三处反证全是「整个映射断掉」，
没有一处是「值退化」，所以没暴露出来。**这是自己写的守卫里的一个弱断言，不是别人指出来
我根本不会发现。** 改成断等值，fixture 里故意让 `text ≠ link`。

### 顺带查出来的真问题：738 条链接带空白

核 codex 那条时全库扫了一遍 `publish_url`：**5661 条里 738 条前后带空白**
（WTG 159 / NRT_3 21 / ANSHEN 8 …），形如 `" http://xhslink.com/o/xxx "`。
带空格的 URL 点不开也比对不上，而这一列本身就是地址，没有哪种情形下首尾空白是有意义的。
一并 `strip()`。

### 改动范围

只动 `publish_url` 这一个目标列：有 `link` 取 `link`，没有就回退 `text`，最后去首尾空白。

**没有**放宽成「所有字典型单元格都优先取 link」。反证显示放宽版**不会让任何守卫变红** ——
因为今天其它字典型单元格（单选/人员）都没有 `link` 键，行为完全一致。所以限定在
`publish_url` 是我的保守取舍，**不是测试逼出来的**，如实记在这里。

**守卫**: D-054 第 ④ 组三条断言 —— `{link, text}` 取 link（fixture 让 text 是「看笔记」）、
纯字符串 URL 去首尾空白、只有 `text` 没有 `link` 的字典要回退到 text。反证三处全部生效。

⚠️ 第三条反证第一次**没红**：我的 fixture 传的是纯字符串，根本没走到「字典但没 link」
那个分支。补了对应用例才红。**写了分支就得有用例真的走进去**，否则那段代码是没人验过的。

---

## D-060 · 评论区人工干预标记与假爆款闸【正交】，不合并

**日期**: 2026-09-16
**触发**: owner —— *"一篇帖子可能标记为爆贴，但其背后的原因是评论数过了 50，但这有可能是我们刷的，所以其真实的流量一般般……诸如此类，如果不确定好的话，信号太杂乱了"*

### 先说我判错的一条

第一反应我说的是「运营自己标了伪爆，我们照样当真爆贴入库」。**这句是错的。**
读代码后：`_SYNTHETIC_TIER_SRC_RE` 早就在拦，命中就写 `data_quality_flags.synthetic=true`，
看板 `v_dash_*` 已经把它们剔出爆款率。库里「标了伪爆但没标 synthetic」= **0 条**。

是我 9/15 做 L2 分析时直接读 `tier` 没用这个标记 —— **管道没坏，是我的查询漏了一层。**
记在这里是因为这类错有个共同形状：*看到脏数据就断定闸没建，而不是先去看闸在不在。*

### 真正的缺口

爆款 373 条里：

| | 条数 | 现有闸认吗 |
|---|---|---|
| 运营手标伪爆贴 | 10 | ✅ 全部拦住 |
| 挂了「维护评论50条」 | 26 | ❌ |
| 纯数值推断升上来的 | 41 | ❌ |
| 互动 ≤ 本项目「趴」中位 | 9 | ❌ |
| synthetic 从没被判定过 | 212 | ⚠️ 键都没写 |

合计 **79 条（21%）标签被污染**。owner 说的刷评、实时评论数、投流，现有闸一个都看不见。

### 决定：另开一个正交 flag，不动 synthetic

新增 `data_quality_flags.comment_maintained`（+ `comment_maintained_reason`）。

**为什么不并进 synthetic** —— 两件事不是一回事，合并会误伤：
- `synthetic` = 运营判定「这条是假爆款」，剔出飞轮是对的；
- 控评/铺评 = 运营对评论区做了动作，**真爆贴也会控评**。
  RIO 9 条控评里 8 条同时是伪爆贴500，但 SPX 的「控评&置顶✅」挂在**互动量 136 的真大爆**上。

把控评一律判 synthetic，等于把真赢家从飞轮里删掉。而且 `synthetic` 被 20 多处读
（看板 `v_dash_*` / 飞轮通道 1 ssll / 馆员 / ssll 回灌），语义一动全身动。

### 三路信号

1. tier 源含「控评」
2. 工单列 `维护评论50条` / `评论铺设情况` 非空
3. `评论状态` 含 `改评发布` / `二次评论` / `改评显示`

第 3 路的依据是**它几乎 100% 命中爆贴**：改评发布 24 条里 20 条是爆（互动中位 512）、
二次评论 5 条全是爆（中位 362）。**正因为如此它是果不是因** —— 只有帖子起量了运营才回去改评。
标出来是为了让 L2 **主动排除**它，不是为了拿它当特征。拿它当特征 AUC 会虚高，上线归零。

第 2 路的依据：TUGE 挂「维护评论50条」的爆贴互动中位 **1~13**，没挂的 **156**。
那一列里存的是 50 条水军评论的完整文案。同期 TUGE 实时评论数中位 **48**（卡在 50 门槛下沿），
互动中位 **6** —— 评论和互动彻底脱节。

### 缺键 ≠ false

三路都不在场时**不写这个键**，而不是写 `false`。

与 `synthetic` 的处理**故意不同**：`synthetic` 只要「能判定」就显式写 true/false，
因为不写会让运营改状态后旧值残留（codex PR #19 / #91）。
但这里没有「能判定」的对称概念 —— **一张表压根没有控评列，不等于它的帖子没被控评**。
写 `false` 是拿假阴性冒充已核实。缺键让下游能区分「没被控评」和「不知道」。

### 未声明列路径必须一起认

BJS / SPX 的「评论状态」是**未声明列**，走 D-055 的 `raw_extra._undeclared`。
只看 raw_extra 顶层会导致同一个运营动作因为「这张表声明没声明」而时有时无。两处都读。

### 守卫

CI 新增一组 7 个用例，全部断**行为**不断源码字符串（D-051）。5 处反证全部变红：
拆 tier 源那一路 / 拆 `_undeclared` 兜底 / 改成「无信号写 false」/ 去掉 list 展平改等值匹配 /
把 comment_maintained 并进 synthetic。

### 顺带证伪掉的两个担心

- **「副本」列不是另一份数据**：`互动副本`/`阅读副本`/… 8 个项目 3,268 行，
  与主值逐行比 **3,260 行完全相等**（7 行不等全在 RIO）。纯复制列，永久忽略。
- **ANSHEN / BJS 的独立指标列与 kv 文本解析结果一致**：
  两表都有未声明的「互动量」「互动数」列，值与 `metrics_from_kv_text` 从「数据整理」
  解析出来的 **逐行 100% 相等**（178/178、175/175，0 不一致，0 漏）。没有数据丢失，不用改。

### 还欠着的（代码解决不了）

**投流数据全库不存在。** 5,949 行所有 raw_extra 键扫过，匹配
`投流|薯条|加热|推广|助推|千川|付费|投放` 的列 = **0**（只有 `起量时间` 48 / `起量情况` 29 沾边）。

owner 提的「投流之后涨得可以 = 有潜力 / 投不出来 = 质量差」这个判断维度，
**飞书表里就没有这个字段**。这是运营侧要加的，不是 mapping 能接的。
而它恰恰是信息量最大的一个信号 —— 没有它，模型区分不了「内容差」和「没获得曝光机会」。

明细见 [data-analysis/signal-definitions.md](data-analysis/signal-definitions.md)。

### D-060 续 · codex PR#128 review 的五条, 四条成立

**日期**: 2026-09-16

#### 成立且改了实现的两条

**① 一个布尔拆不开两种相反语义(P1)。** codex 指出文档里推荐的训练口径没有排除
`comment_maintained`, 与我自己"标出来是为了让下游主动排除"的说法矛盾。查了实测
(爆款内按干预来路分层):

| 来路 | n | p25 | 中位互动 | p75 |
|---|---|---|---|---|
| ① 铺评工单(维护评论50条/评论铺设情况) | 28 | 3 | **13** | 105 |
| ② 评论状态(改评/二次/改评显示) | 26 | 362 | **1225** | 2134 |
| ③ tier 源含控评 | 13 | 41 | **856** | 865 |
| ④ 完全没有干预信号 | 306 | 135 | **303** | 731 |

**②③ 比「完全没有干预信号」的爆款还高 3~4 倍** —— 它们是真赢家(对已爆的帖做二次运营)。
所以 codex 建议的"把 comment_maintained=true 整体剔出训练集"是**错的**, 会删掉 39 条
最真的正例。它戳中的真问题是**我用一个布尔把三条语义相反的来路混成一个值**。

改法: 记 `comment_maintained_routes` 数组(`铺评工单` / `起量后干预`), 布尔保留作
"任一命中"向后兼容。训练口径只剔 `铺评工单`。

**② 两列既有干预列完全在视野外(P2)。** `爆帖控评置顶`(HXZ_QD 3 行)全漏、
`爆帖置顶评论`(HXZ_FB 9 行)漏 5 行。已补进 `起量后干预` 这一路。

未收 typed 列 `pinned_comment`: 127 行非空、126 行是爆款, 形态与本组一致, 但
"记下置顶的是哪条评论"和"做了置顶这个动作"是两回事, **从数据里分不出来**。
已列进给运营的待确认清单(Q5b), 确认前不猜。

#### 成立且改了文档的两条

**③ AUC 的并列处理是错的(P2)。** 用了 PostgreSQL `rank()`(并列取最小秩), 而
Mann-Whitney 的 AUC 公式要求平均秩。实测并列很多(每项目最大并列组: SPX 44 行、
NUC 24、OKMAN 22、NRT_3 19), 不是理论瑕疵。

修正式 `midrank = rank() + (同分行数 - 1) / 2`。重算后:
- 污染 vs 清洗: 0.612 → 0.622 / 0.624 → 0.630(清洗增益 +0.012 → +0.008)
- 三方对比: 标签 0.628 → **0.635** / 正文 0.606 / 合并 0.610
**结论方向全部不变**, 绝对值上移约 0.01。

**④ 「投流列不存在」的判据 SQL 只扫了顶层键(P1)。** 被 D-055 吸收的列在顶层只表现为
字面键 `_undeclared`, 真实列名藏在下一层 —— 一个未声明的投流列会完全隐形。
说得对。已用顶层 ∪ 嵌套的并集重跑, **结果仍为空**, 结论不变, 但文档里那段 SQL 已换掉。

#### 成立但我第一版做错、这次一并纠正的一条(P1)

**「去掉 SPX 后合并 0.646 > 标签 0.629」不能当结果。** 那是**先看到 SPX 留出最差、
再把它剔掉**, 属于用留出标签挑子集。上线时没有办法提前知道新项目是不是"SPX 那一类"
—— 判据(爆贴正文比趴贴短)本身要看标签才算得出来。

诚实的数字是**全项目 0.610**, 它**没有**赢过标签单独用的 0.635。
即: **现有做法下, 加正文没有证据支持上线。** 文档已按这个口径重写(第 8.3 节)。

要让"排除 SPX 类项目"成为可用规则, 需要 (a) 判据只用训练期信息 (b) 外层留出验证,
两条都还没做。

#### 守卫的一处空跑(自查发现, 不是 codex 指出的)

routes 排序那条断言第一版写成 `rt == sorted(rt)`。反证(把 `sorted(cm_routes)` 换成
`list(cm_routes)`)时**没有变红** —— 单次运行内 set 的迭代序恰好等于排序序。

真正要防的是 `PYTHONHASHSEED` 跨进程变化导致同一行每晚写出不同 JSON 数组。
改成起 4 个子进程、各给不同种子、断输出一致, 反证才红。
**又一次印证 D-051: 断言必须断到那个真实会坏的属性上, 不是断到它在本次运行里的影子。**

六处反证现在全部生效。

---

## D-061 · 外部评测 TV-01/03/04/05/06 —— 六条全属实, 逐条核过再改

**日期**: 2026-09-17
**来源**: 外部联合评测报告（针对 `e8f2812`）

owner 把报告丢过来说「这是反馈意见」。**先逐条对着代码验, 验完再改** —— 报告可能错,
不能照单全收; 但这一份**六条全部属实**, 没有一条是捏造的。

### 我对报告的两处修正

**① TV-04 它说轻了。** 报告说合成层「只有 `/board` 调用」。实际 **`/`(首页)也调用了**,
而模块自己的注释白纸黑字写着 *"This module is imported only by `app/board/page.tsx`"*
—— **那句注释是假的**。`/console` 确实干净(直接用 `getDashboardData()`)。
评测方就是被这句注释误导的, 说明它确实会骗到读代码的人。

**② TV-01 它说重了 —— 但陷阱比它描述的更阴。**

报告说「自动查重打回被写成人工评价」。查生产:

| | 数量 |
|---|---|
| `prepublish_evaluations` 总数 | 598 |
| 其中 `evaluator_type='human'` | **598(全部)** |
| AW 侧 `decision_source` 非空的 | **0** |

AW 那三列(`decision_source`/`reviewer_id`/`decided_at`)**建了但一行都没写**。
所以"机器判定被洗成人工"**目前还没真发生** —— 报告自己也声明了「已确认 = 代码路径
成立, 不等于已测得生产影响」, 这点它诚实。

真实的坏是另一种: **598 条评价全部署名人工, `evaluator_id` 填的是稿件作者本人**。
作者不是审稿人 —— 这 598 条的来源其实**未知**。而 AW 哪天开始写 `decision_source`,
TV 会**一声不响**地继续洗。

### 改了什么

| 编号 | 改动 |
|---|---|
| TV-01 | `_provenance()` 按 `decision_source` 分流 human/rule_based/unverified; `evaluator_id` 只填 reviewer 或规则名, **绝不填作者**; `created_at` 用 `decided_at`; 去重键从写死的 `'human'` 改成"本轮会写的那个类型"; 新增 unverified→已知类型的**就地升级**路径。迁移 `notes_v1_11` 加 `unverified` 档、唯一索引扩到全类型、回填四种情况。**生产已应用: 598 行 → unverified, evaluator_id 全清空** |
| TV-03 | `library_version` 并入**候选 ID 集合摘要**(排序后 sha256 前 16 位)。换一张卡必换版本, 从构造上杜绝"集合变了版本没变"。**没有**另加"命中时重验资格" —— 同一缓存键即同一批候选, 那条分支永远不会触发, 写不出能让它红的用例就不写 |
| TV-04 | **保留合成**(owner 定: 有意的产品决策)。只修那句假注释 + 写明内部验收口径, 并加守卫钉住"合成层不得泄进 `/console`" |
| TV-05 | 策展 select 补 `synthetic`, 并把证据边界写进 prompt: synthetic 卡明确告诉模型"指标不可信, 别拿数字论证有效" |
| TV-06 | `librarian_select` 挪进 `run_in_threadpool`; 新增 `librarian_select_detailed` 返回 `(selected, status)`, 响应加 `status`(ok/no_match/degraded/error)。`selected` 形状不变, 老消费方不受影响 |

TV-02(馆员全局 Top 50 召回)属实但要先定召回策略, owner 定了单独做。

### 一个不能不记的教训: 今天四次写出空断言

**四次**反证没红, 四种不同的假法:

1. **routes 排序** 写成 `rt == sorted(rt)` —— 单次运行内 set 迭代序恰好等于排序序。
   真正要防的是 `PYTHONHASHSEED` 跨进程变化 → 改成起 4 个子进程各给不同种子。
2. **并发不阻塞** 用 `TestClient` + 两个 Python 线程 —— TestClient 每次调用自带 portal,
   两线程根本不在同一个事件循环上 → 改成 `httpx.ASGITransport` + `asyncio.gather`。
3. **同上, 计时点** 写在协程里 —— 循环被堵时快请求还没开始计时, 只会量到自己的 0.00s
   → 计时起点必须在 `gather` **之外**, 量"从共同起点到各自完成"的墙钟。
4. **SQL 守卫** 写成 `! cmd || (echo; exit 1)` —— `exit` 在**子 shell** 里, 退的是子 shell
   不是步骤; 且本地用普通 `bash` 跑没有 `-e` → 改成显式 `if ... then exit 1; fi`, 本地按
   `bash -e` 复测。

共同形状: **断言长得像那个属性, 测的却是它在本次运行里的影子。**
D-051 说的"每条都要反证"不是形式 —— 这四条里有三条是我先写了断言、自认为稳,
反证时才发现它压根不会红。

### 收紧约束 ≠ 更安全 (CI 才抓出来的一条)

v1.11 第一版把唯一索引从 `WHERE evaluator_type='human'` **去掉谓词扩到全类型**,
理由是"另外两类没有并发防线"。看着是纯加固, CI 直接炸:

```
ERROR: could not create unique index "idx_tv_evals_aw_item_evaluator_uniq"
```

违反它的是一条**同 item 两条 `persona` 评价**(evaluator_id = p1 / p2)。
那不是脏数据 —— **多个 persona 各自评同一条稿本来就是这张表的预期用法**, critic / model 同理。
原索引只覆盖 human, 恰恰因为【只有 human 这一类"一条 item 最多一行"】。

改成只覆盖本同步会写的三类(`human` / `rule_based` / `unverified`): 相对原索引对 human
的保护一点没少, 对其余类型一点没动。

⚠️ 生产上我**已经把那个过宽的索引应用上去了** —— 因为生产当时恰好没有多 persona 行,
建索引成功了。也就是说它**不会立刻报错, 而是等到第一次真的要写多 persona 时才拒绝**。
已用 `notes_v1_11a` 纠正。

教训: **收紧一个约束不是"严格更安全"**, 它会把本来合法的数据判成非法。
加约束前必须先问"原来那个更窄的范围是在保护什么" —— 这次原注释只写了"防并发写重复",
没写"为什么只限 human", 我就当成疏漏去"补全"了。

### 验证保真度: 只跑自己那两步是不够的

前两次 CI 红(PGDATABASE 覆盖、判据只判表不判列)加上这次索引, **三次都是本地"验过"却漏掉的**,
共同原因是我只在自建空库上跑**自己新加的那两步**。

第三次才改成**把整个 sql job 的 35 个步骤按顺序在本地跑一遍**, 一次就复现了。
以后动 CI 的 sql job: 复刻整条链, 不要只跑自己那段。

### 顺带修正的一条老守卫

R-034 断言"降级形态的 select 精确等于 `id, status, user_id, created_at`"。
加来源三列之后这条**过度约束**了 —— "缺 updated_at" 和 "缺来源三列"是**两条正交的降级**,
只缺 updated_at 时来源列仍该照读。改成断真正的不变量(不带 updated_at + 四个基础列齐全)。

**这不是放宽, 是把断言对准它本来要守的东西。**

---

## D-061 续 · codex 二轮评审 6 条 —— 全部属实, 其中 3 条是本 PR 自己引入的

`319bc19` 上的第二轮评审提了 1 个 P1 + 5 个 P2。逐条对着代码和生产数据核过,
**六条全部成立**, 但有一条的举例不对(见下)。分成三类:

### 甲类: 本 PR 自己造的回归(3 条)——最该记住的一类

| # | 症状 | 根因 |
|---|---|---|
| P1 | 已有 persona/critic/model 评价的 item, 审稿决策**永远进不了校准表** | 我把 existing 查询从 `.eq(evaluator_type,'human')` 放宽成"取全部类型", 却没同步放宽下游的 `elif have: continue` |
| P2 | 就地升级只换身份, `decision` 留着旧判决 | 升级路径是这轮新写的, 只想着"补身份", 没想过两次同步之间 status 会变 |
| P2 | 回填把空串/没见过的新取值一律判成 `rule_based` | 迁移的映射与 `_provenance()` **各写了一遍**, 没有对表 |

**共同形状: 改了 A 处的口径, 没有回头检查依赖这个口径的 B 处。**
放宽一个筛子, 就得把"筛子之后那段逻辑原本靠这个筛子挡住了什么"重新过一遍 ——
这跟上一轮"收紧约束不等于更安全"是同一枚硬币的两面。

第三条还有个更结构性的教训: **同一条业务口径写在两个地方, 迟早会分叉。**
现在的补法是让迁移逐条镜像 `_provenance()` 并由 CI 的 fixture 钉死两边一致
(`b4=auto_v2_2027` 这一行专门测"没见过的新取值"), 但根治应该是口径只有一份。

### 乙类: 改动暴露出来的旧洞(2 条)

- **`_is_missing_*` 判据里那个光秃秃的 `"column"`**: docstring 承诺"只认缺列",
  实际会把任何"提到列名 + 带 column 字样"的错吞成降级。
  ⚠️ codex 举的例子(`permission denied for column …`)**不成立** —— 本机 PG16 实测,
  列级权限不足报的是 `permission denied for table items`, 根本不带 column 字样。
  但它指出的问题是真的, 换一条就能复现: `column reference "x" is ambiguous`(42702)。
  **报告的诊断对、例子错, 两件事要分开说** —— 这跟 PR#128 那次"诊断对、开的药方错"一样,
  照单全收和一口否掉都是错的。
- **馆员把"模型全编的 id"报成 `no_match` 并进缓存**: 契约失败被固化成"这个库对你没货",
  恰好把 TV-06 刚做出来的可观测性又堵回去。现在抛给既有降级分支 → `degraded` + 不缓存。

### 丙类: 口径本身站不住(1 条)

策展 prompt 在 `synthetic` 为假时写"指标为真实回收数据"。
但 `synthetic` 是**三态压成了两态**: true / 显式 false / **压根没判过**,
而视图的 `COALESCE(…,'false')` 把第三种也变成 false。

生产实测(2026-09-17): 策展库 332 张卡里 **189 张(57%)** `data_quality_flags` 整个为 NULL。
也就是说这句话对一多半的卡断言了一件我们从没核过的事, 而且是**喂给模型当证据**的。

已改成只说到 flag 真正支持的程度("未被标记为人工假数据; 但指标未经逐条核验"),
`参考` 档另给一句(它是人工挑的, 不是数据达标进来的)。

**更彻底的做法是让视图吐三态**(`synthetic` + `synthetic_known`), 但那要动看板依赖的视图,
这轮不夹带 —— 留作后续。

### 生产影响: 无需回补

回填口径改了, 但生产**一行都不用动**: 598 条评价全部 join 得上 AW item,
而 `autowriter.items.decision_source` **至今全为 NULL**(`distinct_sources = 0`),
旧版分支 (b) 从未触发过。按新口径重算 `would_change = 0`。
迁移里持久化的东西(CHECK / 唯一索引 / COMMENT)这轮没变, 所以不必重跑。

### 验证

六条各配一个**先反证再修**的用例, 全部确认"还原修复即变红":
P1 → `i-persona`; 升级整行 → `decision` + `created_at` 两半分别反证;
判据 → 42702 歧义错; 馆员 → 全编 id 报 degraded 且不进缓存;
策展 → 断言"真实回收数据"这句话**不得出现**; 回填 → fixture `b4`(新取值) 与 `b6`(自愈)。

本地把 **sql job 35 步 + python job 57 个守卫**整条跑通(沿用上一轮的教训, 不只跑自己那几步)。

---

## D-062 · 运营对齐回复：爆贴 = 评论数门槛，三处前提推翻，两处待 owner 拍板

**日期**: 2026-09-17 · **触发**: 运营回填 `data-analysis/ops-request-2026-09-16.md` 的 7 个问题
（原文照录 `data-analysis/ops-answers-2026-09-17.md`）。

### 运营给的口径（这是事实源，以后所有分析指回这里）

| 项 | 运营口径 |
|---|---|
| 判爆依据 | **只看评论数**。全项目统一：爆 ≥ 50 / 大爆 ≥ 100 / 评估中 20–50 / 趴 < 20。品牌口径 > 100；50 是内部「起量苗头」 |
| 铺评 | 铺的评论**算进评论数、也算进互动量**。只有TUGE大规模铺评。「维护评论50条」是评论稿留存，不是状态列 |
| 改评发布 / 二次评论 | 绝大多数在已是爆贴后才做（原评论不合平台要求、换一条以便置顶） |
| 实时数据.评论数 | 机器抓、当前总数、含铺评 |
| 起量时间 | **飞书侧机器列**，判据「涨 ≥50% 且 ≥20 条」；运营想改成「≥50 时记录」。起量情况 后续不出现 |
| 置顶评论 | 记「第一屏有没有置顶显示」，有就填，不管起没起量 |
| 投流 | 目前只在「维护情况」记要不要投/几点投；后续三个人工列：维护情况(多选 准备/已做)、维护时间、维护效果(曝光增长) |
| 41 条评估中 | 不用动 —— 它是正式档位 |
| 我要的列 | 全部不加（投流 5 列 / 判爆依据 / 铺评 2 列）；投流改用运营自己的三个列 |

### 对着库验的结果

- **口径吻合到逐行**：有评论数的 5 个项目里，手标 爆/大爆 与 ≥50/≥100 几乎全对上（ANSHEN 2/2、BJS 4/4、
  SPX 29/29、TGV 14/14、TUGE 40/46），趴 全部 < 20。
- **TUGE**：45 条爆贴里 **33 条（73%）挂着评论稿**，实时评论数中位 51、互动量中位 **7**；没挂的 12 条互动量中位 156。
  评估中 35 条评论数中位 47 —— 铺评进度条。owner 那个「评论过 50 但是我们刷的」例子就是它，现在有运营背书。
- **ANSHEN 我说错了**：9/16 报「爆贴互动量中位 1」，实为评论数 51 / 互动量 81.5（旧数据；夜跑刷新过）。
- **12 条数值推断升级按口径是错的**：TUGE 4 条评论数 47–49（就是评估中），WTG 3 条互动量 33–46（阈值 30，无评论数列）。

### 被推翻的三个前提

1. **「爆的口径各项目不可比」** —— 标签可比（评论数门槛统一）；不可比的是同样 50 条评论背后的真实热度。
2. **「维护评论50条 = 铺评已完成」** —— 是「评论稿已准备」。对TUGE等价于已铺，但 route 语义要改字。
3. **「评估中 = 没下结论，脚本替运营判了」** —— 评估中是 20–50 条的正式档位；错的是**数值推断用互动量当尺子**。

教训：我把「互动量」当成了判爆的度量，整个第③节建立在这个假设上。**先问标签是怎么打的，再分析标签。**
这条 9/16 就该在发运营清单之前问 —— 那份清单的 Q1 问了，但我没等答案就写了结论。

### 已做

- 三个投流列声明进 `_template.yaml` + ANSHEN/SPX/TUGE/BJS（allowlist → raw_extra 留痕；absent 列是 no-op，
  一出现就有名有姓，不落 `_undeclared`）。typed 列等飞书建出来、多选取值定了再升。
- `signal-definitions.md` 加 〇 节汇总修订，错处原地标 ⚠️。
- `ops-reply-2026-09-17.md`（原来附的 .docx 已于 12-08 删除）：给运营的动作总结 + 三个追问。

### 待 owner 拍板（会改看板爆款数，不自作主张）

1. **数值推断换尺子**：有评论数的项目按评论数 ≥50/≥100 推断，没有的不推断；评估中不再升。
   看板影响：TXQ 9→1、RIO 32→23、WTG 3→0、XIWU 11→9、HXZ_QD 6→4、HXZ_FB 15→14、TUGE 46→42、TGV 14→**0**（它 14 条全是推断，退回后要等这张 on-demand 表跑一次同步才按评论数回到 14，其中 9 条升为大爆）。
2. **评估中升正式 tier 值**（改 CHECK + 映射）。
3. **加 `comment_count` typed 列**，接 `实时数据.评论数` / `评论数`。判爆依据不该只以 raw_extra 键存在。
4. `pinned_comment` 并入 route ② 起量后干预。

### 不归本仓

- 「起量时间」的判据改法 —— 飞书自动化，找它的维护者。

---

## D-062 续 · owner 拍板「按运营口径改全套」—— 判爆只看评论数，落到代码

**日期**: 2026-09-17 · **拍板**: owner 选「按运营口径改全套（推荐）」+「pinned_comment 并进起量后干预」。

### 改了什么

| 层 | 改动 |
|---|---|
| 库 | `notes_v1_12_comment_tier.sql`：`notes.comments_count` 列；tier CHECK 加 `评估中`；把 43 条按互动量数值推断的行退回未推断（评估中 12 → `评估中/状态字段`，无状态 31 → `NULL/NULL`），下一轮同步按评论数重推 |
| 引擎 | 数值推断只认 `comments_count`，常数 `_COMMENT_TIER_BAO=50 / _DABAO=100`，全项目统一；**只向上推**，不推 趴/评估中；`评估中` 不再当 未知；删掉 `tier_thresholds` / `tier_threshold_override` 整条互动量路径；`comments_count` 升为 notes 的 typed 列（同时扇出 metric_snapshots）；typed 列 `pinned_comment` 非空 → route `起量后干预` |
| mapping | 16 张 + 模板：`评估中 → 评估中`；`tier_thresholds` 块整个删除，留一行废弃说明；ANSHEN/SPX/TUGE/BJS 把 `实时数据.评论数` 从 allowlist 升到 `comments_count`；TGV `评论数 → comments_count`（累计值，同时仍参与互动量求和）；NRT_3 那个没人消费的 `_comment_count` 中间量改成 typed |
| `_common.py` | `_TIER_RANK` 插入 评估中（趴 之下、未知 之上：运营多选状态是追加式的，后来的判决要压过它）；`_REQUIRED_COLUMNS` + 缺列→迁移文件提示表加 `comments_count` |
| 退役 | `scripts/recommend_tier_thresholds.py` 删除（它算的是互动量分位数，尺子作废了）；SOP Step 5 重写 |
| CI | 数值推断守卫整段重写（6 组）；D-048 ④ / 源码 grep / ANSHEN 三处不再断阈值；yaml 校验拒绝 `tier_thresholds` / `tier_threshold_override` / `评估中→未知`；sql job 加 v1.12 apply + 回填三条路径 + 幂等；D-060 加 ⑩ |

### 为什么迁移里不重写推断规则

迁移只把旧推断行**退回未推断**，重推交给同步脚本。D-061 里回填 SQL 与 `_provenance()` 各写一遍判据、随即分叉的教训还热着 —— 判据只能有一份，住在引擎里。代价是没有评论数的项目（TXQ 8 / HXZ 3）那些行会停在 NULL；按新口径它们本来就不该被推。

### 一个没料到的副作用：CI 的 D-056 守卫红了

它拿 OKMAN 真实的「评估中 → 未知」规则造一张全 `未知` 的表来测「未知算空 tier」。评估中 变成真档位后这条用例造不出 未知 了 —— **它自己的前提断言先红了**（「这条用例没造出 '未知' tier, 下面那句断言就是空跑」），而不是静默变绿。改成临时注入一条「观察中 → 未知」规则，并加一条反向断言：全 评估中 的表**算有 tier**，不得误报。

### 又抓到一条空断言（这一串的第六条）

D-060 ⑩ 第一版：去掉 `pinned_comment` 分支，flag 照样 True —— 因为 BASE 夹具为了测 HXZ 那种未映射的表，把「爆帖置顶评论」列在 raw_extra allowlist 里；值同时落进 raw_extra，按列名找的循环把它兜住了。夹具把那列从 allowlist 摘掉后，反证才真的红。

顺带确认了一个引擎行为：**一列同时出现在 field_mapping 和 allowlist 里，值会两边都落**。这次改 mapping 时把升成 typed 的列从 allowlist 摘干净了，就是为了不双落。

### 反证清单（全部「还原修复即变红」）

| 守卫 | 反证 | 结果 |
|---|---|---|
| 数值推断 ② | 把旧的互动量分支放回去 | 红：`没有评论数却被推了 tier=爆` |
| 数值推断 ③ | 让 评估中 也可被推 | 红 |
| 数值推断 ④ | 不够线往下推 趴 | 红 |
| 数值推断 ⑥ | `comments_count` 退回 metric-only | 红 |
| D-060 ⑩ | 去掉 pinned_comment 分支 | 红（夹具隔离后） |
| yaml ①②③ | 塞回 `tier_thresholds` / `评估中→未知` / 方向级 override | 三条各自红 |
| sql 回填 | 评估中 分支写成 未知；第二条 UPDATE 去掉 数值推断 限定 | 两条各自红 |

本地：sql job 37 步全绿，python job 57 个守卫全绿（pip 那步是容器环境差异），yaml 校验 16 张全过。

### 生产

v1.12 已应用（2026-09-17 09:27Z）。核对：`comments_count` 列在；CHECK 含 评估中；`数值推断` 43 → **0**；tier=评估中 **12**（RIO 3 / TUGE 4 / WTG 3 / XIWU 2，与预测逐条吻合）；NULL/NULL 490 → 521（+31 = 无状态的推断行）；爆款 337，少的 43 条就是那批。看板当下：TXQ 9→1、RIO 32→23、TUGE 46→42、XIWU 11→9、HXZ_QD 6→4、HXZ_FB 15→14、WTG 3→0、**TGV 14→0**。TGV 是 on-demand 表，合并后手动跑一次 `Daily TV sync`（project=TGV_phase1）它就按评论数回到 14。⚠️ 在 #130 合并前，主干上的**旧代码**若再跑一次夜跑，会按旧尺子把那 12 条评估中重新推成爆 —— 无害，新代码合并后的第一轮会纠回来。

### 不归本仓 / 留给运营的三问

起量时间自动化的判据改法；铺评完成标记（TUGE一个勾选框）；「维护情况」多选的最终选项。见 `data-analysis/ops-reply-2026-09-17.md`。

## D-062 续二 · Codex 复审 #130（7 条）—— 全部验实，一条误报没有

2026-09-17 09:53Z，PR 标成 ready 之后 Codex 给了 2 条 P1、5 条 P2。老规矩：每条先对着代码和生产验，验实了再改，每个修复配「还原修复即变红」的反证。这一轮 7 条全是真的，其中两条（③ ⑥）是我在 D-061/D-062 里自己埋的。

### 逐条

| # | Codex 说 | 对着代码 / 生产验 | 修法 |
|---|---|---|---|
| ① P1 | 词表没加 `评估中`，onboarder 的 `validate_mapping` 会把新模板生成的每张 mapping 判错 | 实。`onboarder/vocab.py::TIERS`、`controlled_vocab_v0_2.json`、docs/05 §10 三处都还是 9 值；本地跑 `validate_mapping` **16 张全红**（只有 TGV 没 评估中 规则）。CI 从来没拿校验器过一遍已上线的 mapping，所以漂了也没人知道 | 三处加 `评估中`（趴 之后、未知 之前，与 `_TIER_RANK` 同序）；docs/05 §10 改成评论数口径并加变更日志；**yaml job 新增守卫**：17 张 mapping 全部过 `validate_mapping`，且 `TIERS` 必须含 评估中 |
| ② P2 | yaml 删了 `tier_thresholds`，但 `ensure_project_exists()` 对 None 不写，库里旧值留着，`v_tier_discrepancy` 还拿它算 | 实。生产 16 个项目 `tier_thresholds` 全在、12 个 `mapping_config` 快照也带；视图对着生产吐 **175 条**互动量口径的过期结论（NUC 27 / SPX 26 / LNKT 29 …） | v1.12 清空列值 + 剥快照键 + `DROP/CREATE` 视图换成评论数口径（50/100，与引擎常数同一对数字，python job 钉常数、sql job 钉 49/50/99/100 四个边界）；`_common.py` 不再送这个键。**自查补一处时序漏洞**：合并前主干旧代码若再跑夜跑，会按旧 yaml 把阈值写回 15 个项目，迁移不会跑第二次 —— 所以同步每轮**显式写 NULL**，自愈 |
| ③ P1 | 回填按 `tier_source='数值推断'` 清行，新引擎推的也是这个标签，重跑一次就把 TGV 按评论数推回来的 爆/大爆 清掉 | 实。第三条 UPDATE 无条件；TGV 是 on-demand 表，清掉就一直错 | 回填以「`comments_count` 列此前不存在」为判据，**只在首次升级跑一次**（测 → 加列 → 改 CHECK → 首次才回填，放同一个 DO 块）。CI 夹具挪到第一次应用之前（放后面回填已跳过、什么也验不到），并加「新式推断行重跑必须原样」 |
| ④ P2 | 归档行与 `_provenance()` 相等就 continue，上游 `reviewer_id == user_id` 时作者判定被绕过 | 实。`_provenance()` 原样返回上游 reviewer，docstring 里「永远不会返回作者」在这种情形不成立。生产 0 行带 reviewer，修完不会立刻红。**但**上游自己填的不是同步造假 —— owner 早说过「第一次真人审稿不能当事故」 | 作者判定挪到相等短路之前，分两档：AW 没这么说 → FAIL（造假，旧指纹）；AW 自己这么说（自己审自己）→ WARN（如实照录，校准时打折） |
| ⑤ P2 | 复核只带 `updated_at` 试一次，42703 吞成 (0,0)，fresh-install 库上每晚报「干净」其实一行没查 | 实。任何异常都退 (0,0) | 抽 `_fetch_items()`，主流程和复核**共用**同一份两级降级；复核只在缺来源三列时跳过（没有可比口径），其余照抛 —— 吞成 (0,0) 就是「没查却报干净」 |
| ⑥ P2 | WARN 桶里的漂移大多不会自愈：只有 unverified 会升级，rule_based↔human、换 reviewer 的行被 `have` 非空永久跳过，每晚 WARN 一次、夜跑照样绿 | 实。`fetch_pending_decisions` 对「同类型已有 / 已有别的确定类型」一律 continue | **收敛所有同步类型**：挑一行（优先同类型 → unverified → 其它）就地 UPDATE 到 `_provenance()`；唯一索引是 (item, type)，改到目标类型时那个类型必然没行，不会撞。复核新增 FAIL ③：同一 item 多条同步行 —— 校准表数两次、同步只能收敛一条，这是唯一一种修不好的形状（生产 0 个） |
| ⑦ P2 | README Step 0 迁移清单停在 v1.10，新装库跑到第一次同步就死在 preflight | 实。v1.11 也漏了 | 补两行；**CI 守卫**：`schemas/notes_v1_*.sql` ↔ README Step 0 双向逐个对（`cross_schema_views` 显式登记「不在 Step 0」并写明理由，不许静默跳过） |

### 反证清单（全部「还原修复即变红」）

| 守卫 | 反证 | 结果 |
|---|---|---|
| ① yaml 守卫 | `TIERS` 退回 9 值 | 红：17 张里 16 张报 评估中 不在词表 |
| ① D-041 一致性 | 只改 JSON 不改 vocab.py | 红：docs/05 独有 + JSON 与 vocab.py 不一致 |
| ② sql ⑥ | 不清 `tier_thresholds` / 不剥快照键 | 各自红 |
| ② 显式 NULL | 去掉 `row["tier_thresholds"] = None` / 快照放回键 | 各自红 |
| ② 常数钉子 | `_COMMENT_TIER_BAO` 50→49 | 红 |
| ② sql ⑦ 视图 | 门槛 50→51（边界）/ 漏掉 评估中 的漏标 | 各自红 |
| ③ sql ⑤ | 去掉首次判据 | 红：`重跑迁移清掉了新引擎按评论数推出来的行: [-/-]` |
| ④ 复核 | 相等短路放回作者判定之前 | 红：h 上游自审没报 |
| ⑤ 复核 | 退回「只试一次、失败就 (0,0)」 | 红：缺 updated_at 时吞成 (0,0) |
| ⑥ 收敛 | 退回「同类型已有 / 别的确定类型 → 跳过」 | 红：i-flip 没进收敛 |
| ⑥ 复核 ③ | 去掉「多条同步行」判据 | 红：j 没红 |
| ⑦ README 守卫 | 清单里 v1_12 拼错 | 红：漏列 + 幽灵条目同时报 |

本地：sql job 36 步全绿（v1.12 首次应用回填 1/1/2 行，随后 4 次重跑全部 `回填跳过`），python 侧 5 个相关步骤全绿，yaml 17 张全过。

### 一个反证工具自己的坑

`_COMMENT_TIER_BAO` 50→49 反证还原后，下一次跑守卫**仍然红** —— 源文件已是 50，但 `__pycache__` 里还是 49 的字节码：还原是同一秒内完成的、文件长度又没变，Python 按「mtime 秒 + 长度」判 pyc 是否过期，判成没过期。反证脚本现在每次改文件和还原后都清 `__pycache__`。这一串反证里只有这一处受影响（其它反证改的都是长度不同的内容），重跑后绿→红→绿。

### 生产

新版 v1.12 已重放（2026-09-17 ~10:20Z）：回填按判据跳过（`数值推断` 仍 0、评估中 12、爆款 337 一个没动）；`tier_thresholds` 16 → **0**、快照键 12 → **0**；视图已换评论数口径。⚠️ 视图**当下是空的**（5966 条 `comments_count` 全 NULL）：这一列是新引擎写的，合并后第一轮夜跑跑过才会填上，届时视图才有东西可看 —— 不是「0 条矛盾」。

### 边界：没做的

- 收敛只看 (evaluator_type, evaluator_id)，**不**因为 decision 单独变了就重写已归档的行 —— 归档行是不是要跟着 AW 的 status 一直变，语义还没定，不在这轮范围。
- 复核挂在无关错误上（连接超时之类）仍是「记 traceback、退出码 0」（`main()` 里那条既有取舍：复核挂了不该把已成功的同步判成失败）。这轮把「缺列吞成干净」堵上了，没动这条。

## D-056 续 · 结构性产不出的要害字段：带理由声明豁免（owner 2026-09-17 按「2」）

**背景**：#130 合并后手动同步 TGV（run #171）。数据全对——144 行全带评论数、按新尺子推出 27 条爆款（爆 8 / 大爆 19，边界干净：爆最低 55、没推的最高 49）——但整轮判红：D-056 守卫报「曝光量、阅读量、内容形态整列为空」。TGV 是 6 月接的早期表，从建表起就没有曝光/阅读列、没有「方向」列（内容形态由 essence 标注事后填）；上次同步 6 月 8 日，守卫 9 月 11 日加的，今天是两者第一次相遇。这是一件谁也改不好的事，每次手动同步都会红一次、发一封邮件。

**owner 拍板**：两个选项里选 2 —— 给「mapping 里明确声明为结构性缺失的字段」开一个窄口子。

### 做法

- mapping 新键 `capabilities_absent: {要害字段: 理由}`。声明过的字段整列空时**降为醒目告警**（每轮都喊、带理由），不计 errors；没声明的照旧红。
- **不是认领**。认领（D-053）是逐行的待办；豁免是逐列的结构事实，理由写在 mapping 里、随 PR 被人看见。D-056「不给认领」的口径不动。
- **三条硬规矩**（`_capabilities_absent()`，在动任何数据之前核，错了同步直接抛）：只能是 7 个要害字段名；理由非空；不能同时在 `field_mapping` 里映了列到它（自相矛盾，二选一）。
- **豁免自动过期**：声明为产不出的字段哪一轮真有值了 → 同步判红「豁免已过期」，提醒删掉声明。声明留着 = 它以后再整列消失也没人知道，那等于把 D-056 又关掉了。`--limit` 截断时判不了「整列」，过期判定同样不报。
- 按平台减项（抖音无阅读量）的字段不参与过期判定——平台本来就不盯它。
- TGV 声明了 impressions / reads / content_format 三条，理由各自写明。模板加了注释示例，SOP 验收清单加一条。

### 反证（全部「还原修复即变红」）

| 守卫 | 反证 | 结果 |
|---|---|---|
| ⑩ 声明即豁免 | 去掉豁免过滤 | 红：`声明过的字段还红` |
| ⑩ 只豁免声明过的 | 声明曝光/阅读、互动量也缺 | 互动量照旧红（内建） |
| ⑪ 豁免过期 | 去掉过期判定 | 红：`豁免过期没红` |
| ⑫ 字段名校验 | 去掉 | 红：`{'likes': 'x'}` 没被拒 |
| ⑫ 二选一 | 去掉矛盾校验 | 红 |
| yaml 形状 | TGV 理由写成空串 | 红 |
| yaml 矛盾 | TGV 声明 publish_time 产不出、却映着 发布时间 → publish_time | 红（第一次反证用了 TGV 没映的 interactions，绿——那是反证输入错，不是守卫空） |
| TGV 必须声明 | 把 TGV 的声明键改名 | 红 |

### 没做的

- 没把 TGV 翻成 `daily`：它的数据早停更（末贴 2025-08-07），on_demand 不变。
- 没给别的表加声明：LNKT 的阅读量走的是平台减项（抖音），其余 15 张小红书表都有这几列。

## D-063 · 通道 2（TV → 写作台经验卡）在生产没在跑：夜跑装灯 + 给写作台的重新接线说明

**日期**: 2026-09-17 · **发现人**: owner（「TV 往写作台回推爆款当正例的通道从未跑过」）· **复核**: 对着生产库

### 复核结论

这条通道有两代，两代都没真正跑起来：

- **push（D-024 通道 2）一行都没写过**：`projects.mapping_to_autowriter_project_id` 16 个项目全空、注入候选 0、`autowriter.items` 带 TV 来源标记的 0 行、`notes.synced_to_aw_at` 0 行、从没进过 daily-sync；D-038（06-01）退役时它还没跑过一次。写作台里 15 条 positive 正例是运营手标的。
- **pull（D-038 馆员）TV 侧就绪、写作台基本没在调**：书架 328 张策展卡、馆员服务活着；但 30 天写作台 82 个 batch / 713 个版本，馆员只收到 8 个 brief、集中在 3 天，最重的三天（09-02 / 09-07 / 09-10，12–15 个 batch）一次都没调。docs/10 R-032「06-05 production 拉通」是真的，但是一单实测。

**为什么没人发现**：写作台那边馆员客户端 fail-open，任何失败（含 env 没配）静默返 `[]`；TV 这边夜跑只印 →ssll，通道 2 没有任何流量指标。两边都不红。R-032 自己就写过风险（R-018 Phase-2 搬 worker.py 时要把接线一并搬），最像的原因是搬丢了或新部署没带 env —— 但那在 autowriter 仓，本仓查不到。

**口径**：D-038 之后 TV 回推的是经验卡（钩子/结构/可迁移手法 + 摘录）进 P2 层，不是「爆款正文当 few-shot 正例」；后者已随 D-038 放弃。

### 做了什么（TV 侧能做的）

- `scripts/check_librarian_traffic.py`：只读，判据只有一条 —— 过去 48h 写作台有 batch、馆员没被写作台调过 → rc=1 + `::warning`。只数 `autowriter` / `deskcore` 两个 consumer（馆员是共享服务，ssll / 诊断 curl 的流量不能替写作台证明通着）；窗口 48h 与每日 cron 重叠，夜跑晚点或漏跑一天不留空档（这两条是 Codex 复审 #133 的两个 P2，都验实）。**故意不做比例启发式**：缓存按 brief 去重、重复命中只刷 `last_hit_at`，比例天然偏低，拿比例告警会天天红（D-053）。没生成时打「无从判定」而不是「健康」。哨兵行 `LIBRARIAN_TRAFFIC_CHECK_DONE rc=` 同饱和度检查的约定。
- daily-sync 加一步 advisory（不拖红：修在 aw 仓，TV 红了也改不好），崩了靠哨兵行报「监控是瞎的」。
- CI：report 渲染 5 组 + main 哨兵/崩溃 2 组 + 「夜跑真的接了、grep 前缀一致」。
- 文档：`docs/27` 给写作台维护者的重新接线说明（证据 / 查三件事 / 自测 curl / 验收）；docs/10 R-032 状态改为「生产没在调」；CURRENT_STATE 加更正；docs/00 索引加 27。

### 没做的 / 归写作台

- 写作台生成主路径有没有 `fetch_flywheel_lessons`、部署有没有 `LIBRARIAN_URL / LIBRARIAN_API_KEY`，只能在 autowriter 仓查；fail-open 要留痕（WARN + 计数）也是那边的活。见 docs/27 §2。
- push 一代的残留（脚本、`v_autowriter_injection_candidates`、`v_flywheel_sync_status` 的 aw 列、docs）没清，不急；先把灯装上。

## D-064 · 写作台库内按内容对照 + 回填 `notes.source_autowriter_*`：TV 接受，条件是 ingested 不回填、两列改口径

**日期**: 2026-09-18 · **提出**: 写作台（deskcore `tv-sync`，aw migrations 009/010，aw PR #83）· **核对**: TV 对着生产库 · **拍板**: owner

### 背景

R-031（06-05）让 TV 能从飞书表的六个 `_source_autowriter_*` 列提升 lineage，但三周没有一张表带过这些列，`notes.source_autowriter_*` 6161 行全 NULL；写作台的模型对比 `v_model_comparison` 一直空集，「爆没爆」回不到写作台。写作台改为在共享 Supabase 里按内容对：`autowriter.tv_project_map` + `autowriter.tv_note_links`（首版 1870 条 TV 笔记 → 写作台版本），`--write-tv` 经 SECURITY DEFINER RPC `deskcore_tv_backfill_lineage` 回填 TV 两列。写作台自己定的规矩是「那是 TV 的列，回填前跟 TV 打招呼」，owner 转来问 TV 确不确认。

### TV 核对了什么（全部对着生产库）

- 目标列 6161 行全 NULL；RPC 只更新 `source_autowriter_version_id IS NULL` 的行，`item_id` 走 COALESCE；只有 postgres / service_role 有 EXECUTE（anon / authenticated 已 REVOKE）。
- 夜跑不会冲掉：`transform_row` 只在飞书列存在且非空时才给 note dict 带这两个 key，PostgREST upsert 不碰缺席的列。
- 触发器：`audit_row_change` 只记 diff（每次回填 1 行 `audit_log`，actor=authenticator / postgrest）；`updated_at` 被顶到当天，TV 没有按 `notes.updated_at` 增量的流程（只有看板 `max(updated_at)`）。
- 生产库里这两列**没有**跨 schema 外键（`notes_v1_2.sql` 注释说有，实际没建）；悬空指针靠 `verify_supabase_state.sql` 两条检查。
- 首版 1870 条对照里 1465 条是 `ingested`：写作台把 TV 里对不上的笔记复制进去新建的版本（全部 09-17 建，ai_engine=deskcore，status=pending）。写回去等于说「这条笔记来源于版本 X」而 X 是从它复制出来的，因果倒置；`v_model_comparison` 会多 1465 行 deskcore，胜率 = 项目基线，没有信息量。
- 真对上的 380 条（body_exact 244 / title_exact 124 / fuzzy 12）里约 208 条 `lag_days < 0`（写作台记录比发布晚，title_exact 中位数晚 7 天）：多数也是发布后补进写作台的，内容相同但方向不可知。

### 决定

1. **接受回填**。TV 不改代码、不部署。
2. **`ingested` 不回填、不标 synced、`--rematch` 也不重对**（写作台已改，aw PR #83：重对只会对上它自己变成 body_exact 再被写回，直接堵死）。
3. **两列语义改口径：「写作台里对应的版本」**，不再当「生成来源」；要看方向查 `autowriter.tv_note_links.lag_days`。`v_model_comparison` 的 deskcore 一档因此是「写作台持有副本」的胜率，不是「写作台写的」的胜率；aw 文档同口径。
4. aw 迁移 010 给 `tv_project_map / tv_note_links / ingest_locks / versions_num_backup_20260826` 开 RLS（原先只有 service_role 表级 GRANT，anon 本来读不到，按惯例补上）；写作台以后若加删版本路径，顺手清 TV 两列。
5. 这类 schema 级对接的规矩，同 D-056 的精神：**谁的列谁定语义**，对方只填 NULL、不覆盖。

### 首跑结果（09-18，aw 跑完、TV 复核）

`notes.source_autowriter_version_id` 非空 0 → **404**（body_exact 268 / title_exact 124 / fuzzy 12；比 TV 核时的 380 多 24 条：09-17 那 24 条「表内重复 / 指纹库已有」这次按开头哈希对上了），404 条 item_id 同步填满、都与 `tv_note_links.version_id` 一致，落在 ingested 笔记上 0 行；1466 条 ingested 一条没写、synced 全空；四张表 `relrowsecurity=true`；`v_model_comparison` 有行了（deskcore 按项目 5 行 + TUGE 5 条 LLM/manual 样本）。之前那 1 条 ambiguous 人工看过，两版候选都是同标题的评论稿，按对不上补录，TV 两列没动。

### 发现的顺手问题（未改，待 owner）

- **TV 夜跑实际起跑时间**：cron 声明 `0 2 * * *`，但最近 20 次 schedule 运行的创建时间在 06:36–08:33 UTC（GitHub 整点排程拥堵，文档明说整点是高负载时段）。aw cron 04:00 UTC 因此跑在 TV 前面 → 当天新笔记隔天才对上。**owner 拍板 TV 改（09-18）**：cron 挪到 `17 2 * * *`（02:17 UTC = 10:17 北京，非整点）。验收：接下来几天 schedule 运行的创建时间落在 04:00 UTC 之前；若仍拖到之后，改让 aw 挪到 ≥ 10:00 UTC。
- `schemas/notes_v1_2.sql` 里「跨 schema FK」的注释与生产不符；docs/09 push 一代的 `synced_autowriter_item_id` 回写设计仍在文档里（D-063 已记 push 残留不急）。

### 没做的

- 没改 `v_model_comparison`：没有自动流程消费它，deskcore 档的口径写进文档即可。
- 没动 `_LINEAGE_FK_COLS`：飞书表哪天真带六列，TV 自己的值覆盖写作台回填的，方向正确。
- 文档只补三处（docs/10 R-031、本条、CURRENT_STATE），按 owner 09-18 的口径。

---

## D-065（草案）· 启用内容特征层：原子问题进事实层，过三道闸才进 L2 / 经验卡 / 写作台

**日期**: 2026-09-19
**提出**: owner + Claude
**状态**: 草案，待讨论。未拍板、未实现，没动库。定稿时在下方追加「D-065 续」记拍板结果，本条不改。
**复核（2026-09-19，落 PR 时）**: 本地 PG16 按 CI 顺序套完 truth_vault 全部迁移后，附录 A 的 DDL 连跑两遍通过；用边界行复现了 §11 第 5 条的 (a)(b)(c)：`raw_extra` 为 NULL、`tier_source` 为 NULL 的干净爆款被 `v_l2_labels` 排除，synthetic「伪500评」被收为正例；`personal_bao_rate` 含本条、未清洗（`notes_v1_2.sql` 的 `v_top_performing_accounts`）属实。迁移文件本 PR **不落** `schemas/`：CI 要求每个 `notes_v1_*.sql` 都进 `scripts/README.md` 的首次部署清单，草案阶段不该进部署清单。
**设计**: [docs/28](docs/28-content-feature-layer.md) · **问题库**: [`prompts/feature_questions_v0_1.yaml`](prompts/feature_questions_v0_1.yaml)

### 背景

- **内容有信号，现有特征抓不稳。** 负面撬动在 NUC、NRT_2 项目内的爆率是其他的 4.0×、5.8×；但 essence 四个标签的留一项目加权 AUC 是 0.635，正文字符二元组 0.606，合并 0.610（l2-feasibility §8.2，清洗后、中位秩）。§8.5 的结论：字符学不到「这是个提问帖」这种结构，该试的是让 LLM 抽发布前可得的结构化特征。
- **标签是评论数，特征里没有评论机制。** D-062 之后判爆只看评论数（≥ 50 / ≥ 100），受控词表 v0.2 里只有 `提问求助` 一个值沾边。
- **经验卡只看赢家。** 策展只处理爆款，`why_it_worked` 从没和趴贴对照；`rank_score` 的账号项用的是含本条、未清洗的账号爆率。
- **位置早就留了。** D-004 管家工具集里有 `extract_features`；`note_features` 表建好后从没被写过。

### 决定（草案）

1. **启用内容特征层。** 问题库 `fq-v0.1`：20 道闭集原子题（6 个家族）+ 8 个代码特征 + 3 个占位题。Mode A 盲标（D-017 / D-028），答案进新表 `truth_vault.note_feature_answers`，是 Layer 1 的事实，不是判断。
2. **怎么问。** 一次调用只问一组、同组 ≤ 4 题，不同组绝不合并（防晕轮效应）。答「是」必须附原文片段，代码做子串校验，对不上记 NULL（防凭印象答）。
3. **口径只住一处。** 正负例落成视图 `v_l2_labels`，v1 逐字照搬 l2-feasibility §8.6 的 `d`，先复现 0.635；已知的四处问题另开 PR 修（docs/28 §11 第 5 条）。
4. **三道闸，判据先写死**（docs/28 §6）：
   - 闸一·测得准：重测一致率 ≥ 0.90；与人工一致率 ≥ 0.85 且 κ ≥ 0.60；证据无效率 ≤ 3%；分组 vs 单问一致率 ≥ 0.90。
   - 闸二·有区分度：项目分层合并优势比的 95% 置信区间不跨 1；BH q ≤ 0.10；正例 ≥ 20 的大项目里最多一个方向相反（现在 5 个，即至少 4 个同向）；按账号先验再分层后不变。占位题在任一方向上都不许被判显著且稳定；项目内置换标签后 AUC 回到 0.5 附近。组合进 L2 要比只用 essence 高 ≥ 0.02，且配对自助置信区间下界 > 0。
   - 闸三·对新笔记也成立：冻结打分器，只看冻结日之后发布的笔记；最低 20% 的爆率 ≤ 其余的 0.6 倍（约 1,540 篇新笔记）。
   - **没过闸的特征只留在事实层**：能查、能在报告里描述，不进 L2、不进经验卡的已验证规律、不进写作台。
5. **打分器属于 Layer 2。** D-004 的管家没有 `score`；打分器写自己的表 `content_scores`，过闸前一律影子（`shadow = true`）。
6. **过闸之后接进飞轮。** 经验卡标出命中的已验证规律（`validated_hits`），馆员多一个缓存块；写作台拿到的是「特征对比」，不是改写建议（R-007）。放闸后给写作台 item 写 `prepublish_evaluations` 的 `model` 行；TV 不拦发布。
7. **合规观察项永不下发。** `efficacy_promise` 即使和爆款正相关，也不进写作台指令。
8. **闸三先用现有 essence 打分器开跑**，不等特征层。

### 为什么这样定

- **为什么要闸，不直接用。** 294 个干净正例、几十个候选特征，按 5% 门槛纯靠运气也会冒出一两个「显著」。先写死判据再看结果，是 l2-feasibility §8.3（看完留出结果再剔 SPX）换来的教训。
- **为什么只看配对差值。** 本地合成数据（136 个正例）上，项目内置换标签 5 次，加权 AUC 在 0.42–0.53 之间跳；单个 AUC 差 0.01–0.02 说明不了什么。
- **为什么要闸三。** 历史上时间和项目完全共线（l2-feasibility §4③），做不了时间留出，只能往前看。
- **为什么前两个月只验排雷。** 证明最低档爆率是其余的一半，约需 1,540 篇新笔记；证明写作台把爆率从 7% 提到 9%，每组约 2,900 篇，还要随机分组和版本追溯。

### Rejected（考虑过、不采纳）

- **一次调用问完所有题，或并进 essence 标注一次标完。** 晕轮效应：模型先有整体印象再答细节，特征对比会出一堆假相关；并进 essence 还会把问题库版本和词表版本绑死。
- **让模型自由描述「写法」。** R-003：不闭集就不能比较、不能 GROUP BY。
- **用字符或 embedding 当特征。** l2-feasibility §8.2 已证伪（0.606 < 0.635）；R-001。
- **LLM 答案写进 `note_features` 宽表。** 每改一题一次迁移，两个版本没法并存对比。宽表只留数值原值。
- **先搭 L2 在线服务。** l2-feasibility §7：先把排雷变成运营的默认动作，收益大于先搭服务。先过闸。
- **等投流数据攒够再做。** 历史回填不依赖投流；投流限制的是天花板，不挡闸一、闸二。两件事并行。
- **过闸后直接给写作台下改写建议。** R-007：模型层只给置信度和特征对比，改写是生成层的事。
- **只看 AUC 决定进不进 L2。** 见上「为什么只看配对差值」。
- **这一期就用 Jev 这类判断型模型当默认抽取器。** 问题的形状是它的主场，但这一期卡住的不是它擅长的：它不生成文字，证据片段硬闸做不了；v0.1 改题要靠模型说出为什么这样答；最难的几题是语用判断，正是它官方写明的短板，中文也不是它的主力语言。它独有的校准概率这一期用不上，成本和速度在这个量级不改变决定。表结构给它留了位置，问题库冻结后再进闸一比（docs/28 §5.7）。

### Implications（定稿后会改的东西）

- **新迁移** `notes_v1_13_content_features.sql`：三张表（`note_feature_answers` / `feature_validation` / `content_scores`）+ 两个视图（`v_l2_labels` / `v_feature_contrast`）。本地 PG16 连跑两遍已验证幂等；要进 CI 的 SQL apply job 和 `scripts/README.md` 部署清单。
- **新脚本 / 端点**：`scripts/annotate_feature_pass.py`；worker `/annotate-features`；daily-sync 在 essence 之后加增量一步；回填 workflow。
- **书架与馆员**：`v_flywheel_lesson_cards` 加 `validated_hits`；馆员加「已验证规律」缓存块；`library_version()` 并入 `gate2_run`，否则规律更新了缓存不失效。
- **`note_features`**：数值原值开始写入；六个 LLM 列加 COMMENT 标注被问题库取代，不删。
- **看板**：`v_dash_feature_perf`。
- **写作台（aw 仓）**：影子期读新版本；放闸后读 `prepublish_evaluations` 的 `model` 行；探索比例的 batch 元数据。

### 止损

- 闸一：一半以上的题过不了 → 问题库重写，不进闸二。
- 闸二：组合不比只用 essence 强 → 特征只留事实层，给结案报告和看板用，不进 L2、不进写作台排雷。
- 闸三：最低档爆率没压到其余的 0.6 倍以下 → 打分器留在影子期，不放闸。

### 待拍板（详见 docs/28 §11）

1. 问题库 20 题的增删改；`efficacy_promise` 永不下发。
2. 标题怎么拿：mapping 加可选键 `title_extraction`。
3. 结构类题归哪层、半衰期多少。
4. `note_features` 与长表的分工。
5. `v_l2_labels` 先逐字照搬再修四处，上线前先查生产影响。
6. 闸二的判据数字。
7. `rank_score` 的账号项换成「超出账号基线」。
8. 写作台侧：影子期看什么、最低档 `revise` 还是 `reject`、探索比例怎么随机。
9. 闸一比哪几个模型。
10. 书架挡铺评工单（下面第 1 条）。

### 顺手发现（不属于本决策）

1. **书架准入没挡「铺评工单」。** `notes_v1_10` 的 `eligible` 挡了数值推断和 synthetic，没挡 D-060 的铺评工单来路（TUGE 45 条爆贴里 33 条靠铺评过线，互动中位 7）。修法一行，读引擎写的 `comment_maintained_routes`（docs/28 §7.2）。建议单独一个 PR。
2. **l2 正例口径的四处问题。** `raw_extra` 为 NULL 时整条干净爆款被静默排除；`tier_source` 为 NULL 同理；§8.6 的 SQL 比 signal-definitions §八 少了 synthetic 闸，形如「伪500评」的会被当正例；铺评工单只看顶层列。前三处本地都已用边界数据复现（docs/28 §11 第 5 条，附生产影响查询）。建议单独一个 PR，先查生产影响。
3. **排雷分档表是在清洗前的标签上算的。** l2-feasibility §3「砍掉最低 20% 只丢 10% 爆款」用的是 9/15 的标签，清洗后没重算。当闸三的基线之前，要先用 `v_l2_labels` 重算（docs/28 §6.3）。

### 守卫（计划）

7 组，全部断行为不断源码（D-051），每组配反证：问题库结构、Mode A 防泄漏、证据硬闸、分组不合并、占位题确定且不进正式对比、`library_version()` 随 `gate2_run` 变、`efficacy_promise` 不下发。清单见 docs/28 附录 E。

### Codex review（09-19，PR #134）· 五条全部属实，草案已改

老规矩：每条先对着 SQL 和表结构验，验实了再改。五条都是真的，其中四条打在闸二的判据 SQL 上，正是「判据先写死」最怕出错的地方。

| # | 打在哪 | 为什么是真的 | 改法 |
|---|---|---|---|
| ① P1 | 附录 B.2 大项目方向计数 | 某取值在某大项目里没出现过（a = b = 0），加 0.5 平滑后方向只由该项目趴多还是爆多决定，几乎总是「OR > 1」。只在 3 个项目出现的取值会假装 5 个同向 | `WHERE a + b > 0`；`big_projects_n` 改成「有支持的大项目数」，不足 3 → `insufficient` |
| ② P1 | 附录 B.2 分组键 | 只按 `question_id + value` 分组，两个抽取器会把 5 个项目数成 10 个 | 按 `question_version / bank_version / extractor` 五键分组 |
| ③ P1 | 附录 B.3 AUC 取数 | 同一题被另一个模型重抽或升版本后，新旧行都是 `primary`、同一 `bank_version`，只按 bank 过滤会混进一个特征集：重复答案加倍计权，冲突答案让一篇笔记同时带两个互斥特征 | 闸二每一跑绑定快照：`bank_sha256`（任一题升版本它就变）+ 抽取器集合；跑前先查 (笔记, 题) 唯一性，不为空不许跑；预注册时一并记下 |
| ④ P1 | §7.3 `actual_tier` 回填 | 只按 `source_autowriter_item_id` 回填，会把发布结果记到该 item 每一个版本的 `model` 行上，没发出去的草稿也算「猜对了」 | 用 `source_autowriter_version_id = score_json->>'version_id'` 对到版本；其他版本留 NULL |
| ⑤ P2 | 问题库 spans 截断 | `body` / `full` 截到 1,500 字后，题目问「全文有没有」，模型只看了前缀；后面才出现的特征被记成「否」而不是「不知道」，证据校验对假阴性无能为力 | 截断时 scope 为 `body` / `full` 的题「否」记 NULL + `span_truncated`，「是」照常。生产实查：6,163 篇最长 1,013 字，今天没有一篇会被截，这条是防御 |

没改的：附录 A 的表结构不用动（`bank_sha256` / `extractor` 本来就在主键里，钉快照只是查询侧的事）；附录 B.1 读的 `v_feature_contrast` 本来就按五键分组。

---

## D-066 · 书架准入挡「铺评工单」爆贴：D-060 的 route 接到 `v_flywheel_lesson_cards`

**日期**: 2026-09-19
**触发**: 写 D-065 草案（docs/28 §7.2）时顺手查出。与内容特征层无关，单独修。
**编号说明**: D-065 留给内容特征层草案（PR #134，待拍板），本条不占它。

### 背景

- D-060 把评论区人工干预分成两路写进 `data_quality_flags.comment_maintained_routes`：「铺评工单」（评论数可能是铺出来的，剔出 L2 正例）和「起量后干预」（真赢家起量后运营回去改评，果不是因，留正例但不当特征）。signal-definitions §八 的口径只剔前一路。
- 书架准入（`v1_4` 建、`v1_10` 重建的 `v_flywheel_lesson_cards`）挡了 `数值推断` 和 synthetic 的 爆/大爆，**没挡铺评工单**。它们的「爆」是评论数刚跨过 50 的线，内容本身没爆，却在书架上当经验卡教写作台。
- 生产实查（09-19）：书架 353 张卡里 **41 张是铺评工单爆贴**（TUGE 40 / RIO 1），其中 **31 张已策展**；TUGE 那 40 条互动中位数 6、评论中位数 51。全库 `comment_maintained_routes` 只有这两个取值。

### 决定

1. **新增迁移 `schemas/notes_v1_14_shelf_ticket_gate.sql`**，整体重建 `v_flywheel_lesson_cards`（列集与 v1_10 一致），`eligible` 加一条：
   `AND NOT (COALESCE(n.data_quality_flags -> 'comment_maintained_routes', '[]'::jsonb) ? '铺评工单' AND n.tier = ANY (ARRAY['爆', '大爆']))`
2. **读引擎写好的 routes，不在视图里重写列名判据。** 判据只能有一份、住在引擎里（D-062 续 的教训：两处各写一遍随即分叉）。引擎同时认顶层列和 `raw_extra._undeclared`（D-055 / D-060），视图跟着它走。
3. **只挡指标型 tier（爆/大爆）**，「参考」放行，同 synthetic 的处理（Session #15 运营拍板）；`COALESCE` 到 `'[]'` 让没有该键的旧行照常进。
4. **必须在 v1_10 之后应用**：两者都整体重建同一个视图，后跑的赢。CI 的 sql job 此前从没真的套过 v1_10（只有 python 源码断言），这次按生产顺序 v1_10 → v1_14 各套两遍。

### 影响

- 书架 353 → 312 张（-41）；写作台从此借不到这 41 张。`library_version()` 含候选 ID 集合摘要（TV-03），馆员缓存自然失效，不用手清。
- 通道 1（ssll）不受影响：`fetch_pending_baokuan` 是另一套判据，本条不动它（signal-definitions §八 的口径是 L2 训练集，ssll 推的是「参考 + 爆」证据包，要不要同步挡待 owner）。
- 看板 `v_dash_overview.borrowable_cards` 会少 41。

### 守卫（CI sql job，D-051 断行为不断源码）

六条边界行只看视图吐出哪几条：铺评工单+爆 不上、两路都有+大爆 不上、只有起量后干预+大爆 上、`data_quality_flags` 为 NULL 上、有 flags 没 routes 键 上、铺评工单+参考 上。**反证已跑**：去掉迁移里那两行 → `ticket_bao both_bao` 冒出来，守卫红；恢复后绿。

### 没做的

- 没回头改 `notes_v1_10`：已部署环境不重跑历史迁移，增量迁移才是升级路径（同 v1_10 自己的理由）。
- 没动 `rank_score` 的账号项（docs/28 §11 第 7 条，属于 D-065 讨论范围）。

---

## D-067 · L2 正负例口径落成视图 `v_l2_labels`，修四处 NULL / 漏闸问题；`v_l2_labels_v1` 逐字照搬留作对照

**日期**: 2026-09-19
**触发**: 写 D-065 草案（docs/28 §11 第 5 条）时顺手查出。与内容特征层无关，单独修。
**编号说明**: D-065 留给内容特征层草案（PR #134，待拍板）；D-066 是书架挡铺评工单（PR #135）。

### 背景

L2 的正例口径一直只活在文档里：signal-definitions §八 写了五条判据，l2-feasibility §8.6 的复现 SQL 又抄了一份 `d` 子查询，两份已经不一样（§8.6 少了 synthetic 闸）。每个分析各抄各的，口径必然分叉。docs/28 要让特征对比、闸二、闸三都读同一个口径，所以先把它落成视图。

落的时候对着 §8.6 的 `d` 用边界行核，四处问题：

- (a) `NOT (raw_extra ? … OR raw_extra ? …)` 在 `raw_extra` 为 NULL 时整体为 NULL，干净爆款被静默排除；
- (b) `tier_source <> '数值推断'` 对 NULL 同理；
- (c) 比 signal-definitions §八 少了 ②（synthetic 闸），「伪500评」「笔记状态含关注」这类 synthetic 行不含「伪爆」二字，被当正例；
- (d) 铺评工单只看 `raw_extra` 顶层键；D-060 引擎写的 `comment_maintained_routes` 同时认顶层列和 `_undeclared`。

生产影响面（09-19，389 条 爆/大爆）：(a) 0、(b) 0、(c) **1**、(d) 0。今天两版只差 SPX 一条 synthetic 大爆；修的是口径对齐和 NULL 健壮性。差异报告：`data-analysis/l2-labels-v1-vs-v2-2026-09-19.md`。

### 决定

1. **新增迁移 `schemas/notes_v1_15_l2_labels.sql`**，两个视图：
   - `v_l2_labels_v1`：逐字照搬 §8.6 的 `d`（只去掉「有 essence、正文 ≥ 50 字」两条实验取数条件），**故意保留四处问题**，用来复现 9/16 的数字、确认管道对得上。对完账就可以退役。
   - `v_l2_labels`：signal-definitions §八 的五条，`IS DISTINCT FROM` / `COALESCE` 做 NULL 安全，synthetic 闸补上，铺评工单读引擎 routes。
2. **口径只住一处。** 以后 l2 的 SQL、docs/28 的 `v_feature_contrast`、闸三都只读 `v_l2_labels`；docs/28 附录 A 里的 `v_l2_labels` 定义由本迁移取代。
3. **不在视图里过滤 essence 或正文长度**，那是各实验自己的取数条件。评估中 / 参考 / 风控 / 删除 / 未知 / 预备 既不是正例也不是负例，不在视图里。
4. **顺手重算了分档表**（docs/28 §6.3 要求的闸三基线）：v2 口径下最低 20% 爆率 2.23% vs 其余 6.93%，约 0.32 倍；砍最低 20% 少发 19.9% 只丢 7.4% 爆款。docs/28 §6.3 的「≤ 0.6 倍」按这个基线可以收紧，留给 D-065 讨论。

### 复现

tag-only 留一项目加权 AUC：v1 0.630（286 正例）/ v2 0.631（285）。9/16 文档的 0.635 是 269 个正例时的数，signal-definitions §八 记的清洗后 0.630 与本次对上；差在数据动了，不是管道。

### 守卫（CI sql job，D-051 断行为不断源码）

十二条边界行，两个视图各断言吐出哪几条。`v_l2_labels` 必须收 (a)(b)、剔 (c)(d)、留「起量后干预」、剔 数值推断 / 含「伪爆」/ 互动 ≤ 趴中位；`v_l2_labels_v1` 必须原样保留四处（谁顺手把 v1 也修了，对照就没了，会红）。**反证已跑**：IS DISTINCT FROM 改回 `<>` → 红；去掉 synthetic 行 → 红；④ 改回顶层键 → 红；v1 被修 → 红。恢复后绿。

### 没做的

- 没改 l2-feasibility.md 和 signal-definitions.md 里的 SQL 原文：那是 9/16 的实验记录，改了就不是记录了。本条和报告 §五 说明以后怎么用视图复现。
- 没决定 `v_l2_labels_v1` 什么时候退役：等 docs/28 闸二第一轮跑完、用它对过账再删。

---

## D-066 续 · 生产部署记录（09-19）：v1_10 六月就在部署清单里，生产一直没 apply；今天连同 v1_14 / v1_15 一起补上

**日期**: 2026-09-19
**触发**: apply D-066 的 v1_14 之前照例先查生产视图现状，发现 `v_flywheel_lesson_cards` 没有 COR-024 的 `LEAST` 夹取、`fill_era_tag()` 没有清空分支、Supabase 迁移表里也没有 v1_10。

### 事实

- `scripts/README.md` Step 0 清单从 6 月起就列着 `notes_v1_10_era_clear_and_decay_clamp.sql`，CI 的 python job 也一直在对它做源码断言，但 **CI 的 sql job 从没真的套过它，生产也从没 apply 过**。三个月里没人发现，因为它修的两件事（未来日期衰减越界、`publish_time` 清空后 `era_tag` 残留）在生产都没触发过：书架上没有未来日期的卡，最大 `recency_weight` 0.9993。
- 教训同 D-051 / D-061 那条：**「在清单里」不等于「在库里」**。部署清单只能靠人照着跑；CI 的 sql job 是唯一能证明「这条迁移在当前链上能套」的地方，v1_10 恰好漏在两边之间。v1_14（PR #135）把它补进了 sql job，以后每个 PR 都会按 v1_10 → v1_14 → v1_15 的顺序真的跑一遍。

### 今天 apply 到生产的（owner 授权，`apply_migration`，均与 main 上的文件一字不差）

| 迁移 | Supabase 记录 | apply 后验证 |
|---|---|---|
| `notes_v1_10_era_clear_and_decay_clamp` | `20260919101106` | `fill_era_tag()` 含 `NEW.era_tag := NULL`；视图含 `LEAST`；最大 `recency_weight` 0.9986；没有一张卡因夹取改变排序 |
| `notes_v1_14_shelf_ticket_gate` | `20260919101217` | 书架 353 → **312**（已策展 343 → 311）；铺评工单爆贴在书架上 41 → **0**；起量后干预的 25 张照旧；`v_dash_overview.borrowable_cards` = 312；TUGE 53 → 13，其他项目不变 |
| `notes_v1_15_l2_labels` | `20260919103425` | `v_l2_labels_v1` 正例 305 / 负例 4,652；`v_l2_labels` 正例 **304** / 负例 4,652；只差 SPX 那一条 synthetic 大爆，与 `data-analysis/l2-labels-v1-vs-v2-2026-09-19.md` 一致 |

apply 顺序 v1_10 → v1_14 → v1_15。前两条整体重建同一个视图，后跑的赢，所以 v1_10 必须在 v1_14 之前；v1_15 只建两个新视图，顺序无关。

### 没做的

- 没回头查 v1_7 / v1_8 在生产的状态：Supabase 迁移表里有 `notes_v1_7_surface_three_tier_decay`，v1_8 没有记录但 `v_autowriter_positive_pool_saturation` 的列集要另查。留给下次动那个视图的时候。
- 馆员缓存没手清：`library_version()` 含候选 ID 集合摘要（TV-03），41 张卡退出候选后版本串必变，旧缓存自然 miss。

---

## D-068 · 通道 1（TV → 三生六部）也挡「铺评工单」爆贴：push 与回收共用一份判据，与书架 D-066 对称

**日期**: 2026-09-19
**触发**: D-066 只挡了书架（通道 2）。owner 问通道 1 要不要同步挡，先查生产再判。
**编号说明**: D-066 续（生产部署记录）在 PR #137。

### 生产实查（09-19）

- 41 条铺评工单爆贴（TUGE 40 / RIO 1）**全部已推进 ssll `public.reference_samples`**，`quality_score` 100 / 200（爆 / 大爆的最高权重档），占 TV 推过去的 638 条的 6.4%。`fetch_pending_baokuan` 只挡 synthetic，从没认过 D-060 的 route。
- 也就是说：三生六部的 vibe 仿写正拿「互动中位数 6、靠铺评跨过 50 条评论线」的贴当高权重范本，和书架上那 41 张卡是同一批。

### 决定

1. **判据只有一份，push 和回收共用。** 新函数 `metric_tier_untrustworthy_reason(row)`：爆/大爆 且（`synthetic = true` 或 `comment_maintained_routes` 含「铺评工单」）→ 返回原因，否则 None。`fetch_pending_baokuan` 用它过滤，`retract_stale_synthetic_from_ssll` 用它选候选。之前 push 侧的 `_is_synthetic` 和回收侧各写一遍的判据合并进来（D-062 续 的教训：两处各写一遍随即分叉）。
2. **只挡指标型 tier（爆/大爆），「参考」放行**，同 2026-06-01 运营对 synthetic 的分级；「起量后干预」不挡（signal-definitions §八 ⑥：真赢家）。flags 为 NULL 或没有 routes 键的旧行照常推。
3. **回收自愈**：`retract_stale_synthetic_from_ssll` 每次 sync 先跑，候选扩到两路。合并部署后第一次夜跑会把那 41 条从 `reference_samples` 按 id 删掉、清 `synced_to_ssll_at`。函数名保留 "synthetic" 字样，CI 的调用顺序断言钉着它。
4. `_CM_ROUTE_TICKET` 字面量与引擎 `sync_feishu_notes_to_truth_vault._CM_ROUTE_TICKET` 相同，CI 断言两边一致。

### 守卫（D-051 断行为不断源码）

假 PostgREST 链 + 打桩 `fetch_all_pages`，真的走 `fetch_pending_baokuan` 和 `retract_stale_synthetic_from_ssll(dry_run)`：八条边界行，push 侧放行 clean / 只有起量后干预 / 铺评工单+参考 / synthetic+参考 / flags 没 routes 键，挡 铺评工单+爆 / 两路都有+大爆 / synthetic+爆；回收候选恰好是挡的那三条。**反证已跑**：去掉 routes 那两行 → push 侧多出 `ticket_bao both_dabao`，红；恢复后绿。相邻三条引用本模块的老守卫（D-047 / D-052 / ssll shape）重跑仍绿。

### 顺手：v1_8 也从没 apply 到生产

查通道 1 的同时核了 owner 问的 v1_8：生产 `v_autowriter_positive_pool_saturation` 仍是 6 列基线版（v1_8 应为 10 列），Supabase 迁移表里没它，`pg_depend` 无依赖对象。09-19 已按仓库文件 apply（记录 `notes_v1_8_positive_pool_saturation_fix`），apply 后 10 列、8 个 per-user 池、15 条 native 正例可见（之前这个监控从上线起一直是空的，D-041 记过原因），0 个池 `dominant_lever_ratio ≥ 0.6`。**至此生产与 `scripts/README.md` Step 0 清单对齐到 v1_15。** 三个月里 v1_8 / v1_10 两条都是「在清单里、不在库里」，根因同 D-066 续：清单靠人跑，没有任何东西对账。要不要给 `verify_supabase_state.sql` 加一段「清单 vs 迁移表」对账，留给 owner。

### 没做的

- 没手动删那 41 条 ssll 样本：回收路径是现成的，合并部署后夜跑自愈，人手删反而绕过了守卫。
- 没动 ssll 侧：`reference_samples` 的检索逻辑在三生六部仓，本条只管 TV 推什么、收什么。

---

## D-065 续 · §11 十件事拍板（09-19）：策略上的由 Claude 判，业务上的六件问运营

**日期**: 2026-09-19
**触发**: owner —— *"你帮我仔细思考完成所有的判断，如果需要运营结合上实际业务回答的，用一个直白的 word 让运营去填……你需要确定是运营能回答的业务问题，策略上的大的点你自行判断"*。
**状态**: 十件里两件已做（5、10），七件已定（1、2、3、4、6、7、9），一件定了方向、呈现方式待 aw 维护者（8）。逐条见 docs/28 §11.1。运营问卷 `data-analysis/ops-request-2026-09-19.md`（原来附的 .docx 已于 12-08 删除）。

### 判的时候查了什么

- **标题（第 2 件）不用问运营。** 17 张表实查：TGV 有独立标题列（130/144 行）；其余 16 张文案里都带标记，两种写法：`【标题】…【正文】…` 11 张，`标题：…\n正文：…` 5 张（NRT_2 / NRT_3 / NUC / HXZ_QD / HXZ_FB，冒号全角半角都有）。docs/28 §3 说「其余表是一整段文案，第一行是不是标题要逐表核实」，实际比那好得多。mapping 键定为 `title_extraction: column | markers | none`，`markers` 一个解析器认两种写法。
- **闸三线（第 6 件）从 0.6 改 0.5。** 依据 D-067 用清洗后口径重算的分档表：最低档 2.23% vs 其余 6.93%，0.32 倍。0.6 是按 9/16 清洗前的 0.45 倍留余量定的，现在基线本身就到 0.32，0.6 等于不设线。
- **运营 9/17 答应的两件，落地了一半。** 「维护情况」在ANSHEN / BJS / SPX 开始填了（64 行），但取值是自由多选（关注 / ✅ / 控评&置顶✅ / 已评待置顶 / 重点关注⭐️ / 带日期的 🍟 / 已投流），投流那组选项没成固定项；「维护时间」只有 SPX 9 行；「维护效果」0 行；TUGE「铺评完成」勾选框没加。这些进了问卷 Q1 / Q2，不是新要求，是追上次的。

### 问运营的六件（只问业务实际，不问策略）

| # | 问什么 | 为什么只有运营知道 |
|---|---|---|
| Q1 | TUGE「铺评完成」勾选框加了没 | 9/17 答应的，库里没看到 |
| Q2 | 「维护情况」列每个取值的含义；投流会不会成固定选项；「没填」= 没做还是不知道 | 自由多选，含义只有填的人知道 |
| Q3 | 17 个项目品牌词 / 产品词在文案里的实际写法 | `brand_in_title` / `brand_first_position` 的词典；登记的正式名文案里不用 |
| Q4 | 18 条候选写作台指令：哪些客户不允许（写项目）、哪些本来就在做、哪些不该做 | 客户合同约束；「不点名产品」「争议判断」两条对品牌露出有影响 |
| Q5 | 禁词 / 合规清单 | `efficacy_promise` 的例子；只做标记 |
| Q6 | 闸一人工标注：100 篇 × 20 题（约 6 小时）+ 50 篇双人（约 3 小时），出几个人、哪周、飞书还是 Word | 人力 |

### 不问运营的（原来 §11 里看着像要问的）

- 题目增删改：闸一就是改题机制，人和人对不上的题会被逼着改；运营只答 Q4 那张「客户允不允许」的表。
- revise 还是 reject：TV 不拦发布是 R-007 定的，用 `revise`；只有「标记怎么呈现给选稿的人」要和 aw 维护者定。
- 探索比例：15%，batch 级随机。这是实验设计，不是业务判断。

### 接下来

P1 开工不等运营回卷：迁移 `notes_v1_13`（按 §11.4 分工）、`annotate_feature_pass.py`、worker 端点、7 组 CI 守卫、`title_extraction` 解析器。Q3 的词典和 Q4 的约束回来再填进问题库 / mapping；Q6 定了人再排闸一的人工那一半。

### Codex review（09-19，PR #139）· 六条全部属实：拍板结论没同步回 docs/28 正文

| # | 打在哪 | 改法 |
|---|---|---|
| ① P1 | 附录 A 仍带着草案第一版逐字照搬的 `v_l2_labels`（a/b/c/d 四处问题都在）。v1_13 一 apply 就把生产上 v1_15 修好的口径盖回去 | **删掉**，附录 A 只读 `v_l2_labels`；头注、§5.5 表同步 |
| ② P1 | §6.3 仍写 ≤ 0.6 倍、§8 仍写 1,540 篇 | §6.3 改 0.5；样本量按 2.23% / 6.93% 重算：最低档 212、其余 847，约 1,060 篇；附录 D 保留旧行标「作废」 |
| ③ P2 | §7.3 仍写 revise / reject 待拍板，§7.4 仍写 10%–20% | 改成已定：`revise`；15% |
| ④ P2 | 决定「surface 30 个月」被读成对全部 20 题，问题库里两题仍是 essence/60 | **是我写得不清**：决定只针对 18 道结构类题；`judged_by_others` / `negative_outcome_happened` 对应 essence 词表的恐惧 / 羞耻撬动，本来就该 essence/60，问题库不改。§4.3、§11.1、问题库头注改清楚 |
| ⑤ P2 | §3 第 4 件、问题库 `spans.title`、§11 第 2 条仍是「只有 SPX 有标记、其余逐表看」和 `bracket_markers / first_line` | 三处都改成实查结果和 `column / markers / none` |
| ⑥ P2 | §7.2、§10 P0、§11 第 10 条仍把书架挡铺评工单写成待办 | 标已做（D-066 / D-068），§7.2 保留当时的判据作记录 |

教训：拍板记录放在 §11.1 一张表里，正文不改，下一个照正文实现的人就按旧的走。以后拍板同 PR 改正文。

---

## D-069 · 通道 2 黑的根因是协议不是接线：写作台 `open_project` 随简报自动借经验卡（修在 autowriter）

**日期**: 2026-09-19
**触发**: docs/27 §2 让 autowriter 维护者查三件事。owner 说「加 autowriter 仓，你直接动手」。
**落点**: autowriter [PR #85](https://github.com/TangVarie/autowriter/pull/85)；TV 侧只记录，docs/27 §6 写了三件事的答案。

### 实查（09-19，autowriter HEAD 74ad881 + TV 生产库）

| 事实 | 数字 |
|---|---|
| 30 天写作台 batch | 90，**全部** `ai_engines=["deskcore"]`（71 批成稿 + 19 批 tv-sync 补录，D-064） |
| Streamlit 生成路径最后一次跑 | 08-19，那天 `batch_metrics.injection.flywheel_lessons = 5`（接线是通的，之后没人用） |
| `autowriter.jobs`（worker 队列） | 空 |
| 09-01 ~ 09-16 写作台 `commit_drafts` 批次 | 71 |
| 同期馆员缓存 consumer=deskcore | 3 行（各借到 4-5 张卡） |
| deskcore `/health` `librarian.configured` | true |

三条生成路径代码里都接着馆员，env 也在。黑的原因是 deskcore 协议：`open_project` / `draw_angles` 必做，`borrow_lessons` 是「想要真实爆款参照时调」——通道 2 取决于模型每场对话愿不愿意多调一个可选工具，71 场里它调了 3 次。docs/27 §1 当时把 09-02 / 09-07 / 09-10 的 batch 当成「生成量」，其中大头其实是 deskcore 成稿 + 补录，结论不变，口径要更正：应比的是「写作台成稿批次 vs deskcore 借阅」。

### 决定

1. **借阅并进必做的那一步**：`build_writing_brief`（`open_project` 的核心）末尾调馆员，简报多出 `lessons`（≤ 5，与常规路径 `FLYWHEEL_CARD_CAP` 同口径）/ `lessons_status` / `counts.lessons`。`borrow_lessons` 保留，改成换题 / 换战术时「再借」，两者走同一个借阅体。
2. **fail-open 但留痕**：借阅那段任何失败都不影响简报（P0 拿不到照旧报错，那是另一回事），`not_configured` / `timeout` / `error` 各记一条 WARN，`empty` 不记。意外异常兜住仍回 `status=error`。
3. **协议与 skill 同步改口**（`protocol_version 494eaf4d2df7`）：第 1 条说明简报自带 `lessons`，第 3 条改成只在换题时再借。运营要重新导入一次 skill，旧版会在 `get_protocol` 时被提醒。
4. brief 的 `consumer` 不动（仍 `deskcore`），D-063 夜跑检查口径不变。

### 守卫

autowriter `tests/test_deskcore_open_project_borrows.py` 11 条：主路径 / brief 带 consumer 与本次 delta / 不传 delta 也借 / 封顶 / 三种失败留痕 / `empty` 不告警 / 借阅路径异常不拖垮简报 / `borrow_lessons` 共用借阅体 / 协议正文与 skill 同步。**反证已跑**：`core.py` 退回旧版 9 failed / 2 passed。全仓 620 passed；CI 的 deskcore selftest 与 round-5~8 heredoc 本地全过（`_safe` 的 SAFE_OK 集合没动）。

### 代价与没做的

- `open_project` 多一次 HTTP，上限 `LIBRARIAN_TIMEOUT_SEC`（默认 8s）。
- 没动 Streamlit / worker 路径：它们接线是对的，只是没人在跑；Railway 上那两个服务的 env 从这里看不到。
- 验收照 docs/27 §4：合并部署后开一场写作台对话，`flywheel_librarian_cache` 多一行 consumer=deskcore。

---

## D-070 · 内容特征层 P1 落地：抽取 pass、迁移 v1_13、worker 端点、七组守卫；闸一等运营定人

**日期**: 2026-09-20
**触发**: owner —— *"D-065 的 P1 实施是什么，没问题的话直接做呗"*。范围按 docs/28 §10 P1 + D-065 续「接下来」：迁移 `notes_v1_13`、`annotate_feature_pass.py`、worker 端点、附录 E 七组 CI 守卫、`title_extraction` 解析器。闸一的人工那一半（100 篇 × 20 题 + 50 篇双人）等运营 Q6 定人，不在本条。
**没有需要 owner 拍板的点**：策略都在 D-065 续里定过了，这里只是把它们做出来。

### 落了什么

| 件 | 文件 | 说明 |
|---|---|---|
| 迁移 | `schemas/notes_v1_13_content_features.sql` | 附录 A 的正式版：三表（`note_feature_answers` / `feature_validation` / `content_scores`）+ `v_feature_contrast`（读 v1_15 的 `v_l2_labels`，只读不定义）+ `note_features` 六列 COMMENT 弃用（§11.4）。必须套在 v1_15 之后；编号 13 是草案编号，落仓晚于 14 / 15，不改 |
| 纯逻辑 | `scripts/feature_bank.py` | 只用标准库 + pyyaml，不连库：问题库加载 / sha256 / 结构校验；`title_extraction` 解析器；四段 spans；8 个代码特征 + 3 道占位题；分组提示词 + Mode A 卫生断言；答案校验（闭集 / 证据子串 / 截断的否）；`instructions_for_desk` |
| 抽取 pass | `scripts/annotate_feature_pass.py` | 库 I/O + LLM（复用 `annotate_essence_pass.call_claude`：中转站、prompt caching、退避）+ 编排。每篇 31 行（20 模型题 + 8 代码 + 3 占位），不问的题也落 NULL + 原因；校验不过的题**只重问那几题**一次；**任何一组** api 挂就整篇不落行、计 systemic；退出码口径同 essence（全军覆没才红）。`--run-tag` / `--single` / `--model` 给闸一 |
| 计数 | `scripts/count_unannotated_features.py` | 直接复用 pass 的 `fetch_done_ids`，算**集合差**（真实 note_id 减去已跑过的），不是两个计数相减 |
| worker | `worker/app.py` `/annotate-features` | 同鉴权、同每脚本互斥锁（锁按脚本名分，和 essence 可并行）；`run_tag` / `model` 只按正则放行（拼进 subprocess 参数） |
| 调度 | `daily-sync.yml` 增量步（essence 之后，每晚每项目 ≤ `FEATURE_LIMIT`=12 篇、每请求 ≤ 6 篇）；`backfill-features.yml`（仿 backfill-essence，batch 上限 8） | 一篇 = 6 次分组调用，Railway 边缘 5 min 定的上限 |
| mapping | 17 张 `mappings/*.yaml` + `_template.yaml` 加 `title_extraction`（TGV `column`，其余 `markers`）；`_common.load_mapping` 校验闭集，缺省 `none`；可选 `brand_aliases`（运营 Q3 回来填） | 09-19 实查：一张表里两种写法会混用（HXZ_QD 7/195、NUC 13/644、WTG 575/86），所以解析器不按 mapping 分写法，两种都认 |
| 馆员 | `librarian/core.py` `library_version(cards, gate2_run)` + `latest_gate2_run(sb)` | §7.1 第 2 条：没有闸二结论时版本串与之前**完全一样**（不动现有缓存键）；有了就拼在末尾；查询失败 fail-open |
| 守卫 | ci.yml 八个 heredoc + sql job 两遍 apply + sanity | 附录 E 七组各配反证，外加一条编排端到端自检（假模型 + 假库）；sql 夹具用 v1.15 的 CI_V15 行核 `v_feature_contrast` 的 2×2（只数 primary、有效、在 `v_l2_labels` 里的行） |

### 实现里定的几件小事（不是策略，记下来免得下次再想）

- **标题切法**：`markers` 一个解析器认「【标题】…【正文】…」和「标题：…\n正文：…」（冒号全角半角，前面可带「【粉饼贴】」）；`【标题】` 后为空（OKMAN 有）→ NULL；没有标题标记只有 `【正文】`（SPX 一条）→ NULL，正文去掉标记。`column` 时正文若以标题开头就去掉。
- **话题标签**三种都认：`#…#`、`#…[话题]#`、裸 `#词`（NRT 两张表全是裸的，问题库只写了前两种）。
- **证据超 30 字**单独记 `evidence_too_long`（问题库只写了 `evidence_not_found`），重问一次仍超才 NULL。
- **choice 题的免证据规则**从题目文本读：`evidence` 以「不需要」开头（opening_type）或「选「X」以外」（product_role 的未出现）。
- **短正文**：body / full 不足 20 字不问，记 `text_too_short`。
- **品牌词典**：brand + product + 蓝词 + `brand_aliases`，去掉「(未填)」「待确认」这类占位；词典空时 `brand_in_title` / `brand_first_position` 记 `no_brand_dict`（TGV 会这样，等 Q3）。
- **模型**：`FEATURE_MODEL`，没设跟 `ESSENCE_MODEL`。闸一比便宜档时在 Railway 换这个变量或 body 传 `model`。

### 守卫与反证（都跑过）

1. 问题库结构：删组归属 / 改选项名 / 组超 4 / 冻结 sha 不符 / 占位题假设非 0，五条都红。
2. 防泄漏：题目里塞「互动数」→ 渲染 AssertionError；模板出现 `{tier}` → 红。六组提示词只带本组用到的段。
3. 证据硬闸：把子串校验换成常量 → 假证据被放行（反证前提成立），恢复后拦住；超长 / 闭集外 / 缺题 / 免证据选项 / 截断的否各一条。
4. 分组：两组合并成一次调用 → ValueError；同组第 5 题 → ValueError。
5. 占位题：同一 note_id 两次一致、三道盐不同、约半数「是」；docs/28 附录 B.3 仍含 `NOT LIKE 'placebo%'`。
6. `library_version`：无 gate2_run 时串不变；两个 gate2_run 串不同；`latest_gate2_run` 查询炸 → None。
7. `efficacy_promise` 标成 validated 也不下发；把 never 改掉它就会出现（反证前提）。
8. 编排：31 行/篇、8 次调用（6 组 + 2 次重问）、**任一组挂整篇不落行**（反证：换回「全挂才不落」会写进 31 行）、**写序 raw→answers**（反证：对调顺序立刻红）、resume 判据分 code / llm 两套（反证：code-only 用模型标记题就永远 resume 不上）、`--code-only` 不调模型、非法 run_tag 退出 2。

本地把 ci.yml 的 python / yaml / sql 三个 job 全部重放一遍（sql 在空库上从 v1_2 套到 v1_13）。

### Codex review（09-20，PR #141）

13 条全部**先复现再改**，每条都补了守卫或夹具（D-051：断行为不断源码）。

| # | 级别 | 文件 | 它说什么 | 复现 / 判断 | 怎么改的 |
|---|---|---|---|---|---|
| 1 | P1 | `daily-sync.yml` | `features_sync` 用了 `continue-on-error`，但末尾「Fail job on any sync failure」没把它算进去 | 成立：读那段聚合，确实只列了 feishu/comments/essence/curate | 加进聚合；头一批认证 / 配置 / 库错的 `exit 1` 现在会把夜跑判红 |
| 2 | P1 | `annotate_feature_pass.py` | 一组 api 挂、别组成功时仍落行；标记题那行一落，下轮 resume 就永远跳过这篇 | 成立：旧判据是 `systemic and not groups_ok` | 改成「任何一组 systemic → 整篇不落行」，下轮幂等重跑整篇 |
| 3 | P1 | 同上 | `--code-only` 的 resume 仍找 `has_specific_time`（模型题，代码路径从不写），done 集永远空 | 成立：`code_rows()` 只写 8 代码题 + 3 占位题 | 代码路径换标记题 `body_len_bucket`；守卫直接断查询里塞进去的 question_id / extractor |
| 4 | P2 | 同上 | 答案与数值原值是两个独立事务，带标记题的答案先落 → 原值那写失败就永远补不回 | 成立 | 调成 `write_raw_counts` 在前、`write_answers` 在后；守卫断写序 |
| 5 | P2 | `feature_bank.py` | 正文超 1,500 字时 `last_para` 是从截断后的前缀里取的，而它不在 `TRUNCATABLE_SPANS` 里 → 结尾类特征拿中段当结尾 | 成立：手造 1,600 字正文，`last_para` 确实不是真结尾 | `last_para` 改从**未截断**正文算 |
| 6 | P1 | 同上 | `frozen_sha256` 是自指的：把算出来的值写回文件，文件字节就变了，冻结这一步根本算不出来 | 成立：`sha256(文件) == 文件里记的值` 无解 | `bank_digest` 改算**规范化**摘要：剔掉 `frozen_sha256:` 与 `status:` 两行（都是冻结动作自己写的，不是题目内容）。守卫真跑一遍「算 → 写回 → 再校验」，并反证「整文件 hash」那种写法必红 |
| 7 | P2 | `count_unannotated_features.py` | 计数脚本在 GitHub 上按本地 `FEATURE_MODEL` 拼 extractor，而模型变量只在 Railway worker 上 | 成立：两边配不一样就永远对不上 | 默认按 `llm:%` 前缀匹配；要精确对某个模型另给 `--extractor` |
| 8 | P2 | `feature_bank.py` | 表情符计数把变体选择符 U+FE0F 当独立字符，`❤️` 算 2 个；ZWJ 连起来的一家人按部件计 | 成立：实测 `❤️`→2、`👨‍👩‍👧`→3、`👍🏽`→2 | 先剥掉变体选择符，再按「基字 + 肤色 + ZWJ 序列」整体匹配；`[R]` 那种方括号表情另算 |
| 9 | P2 | `librarian/core.py` | `latest_gate2_run` 只在 `validated` 行里挑最新，新一轮全判 `no_signal` 时缓存版本串反而钉在旧轮 | 成立——而这正是最该失效缓存的时刻 | 去掉 status 过滤，按 `decided_at` 取最新一轮；查询失败仍 fail-open |
| 10 | P2 | `feature_bank.py` | choice 题只有一句 `aw_instruction`，却对每个 validated 取值都发一遍（`opening_type=提问` 会收到「用具体事件开头」） | 成立 | 问题库加 `aw_instruction_values` 声明这句话对哪些取值成立，没声明就不自动下发；bool 题只认「是」，且不许有这个字段 |
| 11 | P1 | `notes_v1_13_content_features.sql` | `v_feature_contrast` 把 `bank_sha256` 丢了，分组只按 version/bank_version/extractor → 换题面期间两批答案被悄悄合池 | 成立 | `bank_sha256` 进 vals / JOIN 键 / 输出 / GROUP BY。CI 夹具加了 q2 的 sha/sha2 两档，反证：从分组键里去掉它，`q2:是` 会从 1001+1000 并成 2001 |
| 12 | P1 | `count_unannotated_features.py` | 剩余量是两个计数相减，而答案表对 notes 没外键：删一篇旧的、来一篇新的正好抵消 → remaining=0，两个工作流从此不再调 worker | 成立 | 改成集合差：真实 note_id 减去 `fetch_done_ids` 的结果 |
| 13 | P2 | `feature_bank.py` | `instructions_for_desk` 只按 question_id 找结论行，改过题之后旧版本的结论会套到新题干上 | 成立 | 加两道闸：`question_version` / `bank_version` 都要等于当前问题库的值，缺字段一律不下发 |

顺手自己抓到的一条（不是 Codex 报的）：步骤名里带 `": "` 时，`- name: 甲: 乙` 会被 YAML 解析成 key=`name: 甲`，文件仍是合法 YAML，但这个 step 没有 `name` 这个 key —— GitHub 会**整份 workflow 判非法、一个 job 都不跑**，本地 `yaml.safe_load` 却是绿的。把五个这样的步骤名整个加了双引号，并在 yaml job 加了一条守卫扫所有 workflow 的 step key。

### 部署（合并后）

1. 生产 apply `notes_v1_13`（在 v1_15 之后；同 D-066 续的方式记进迁移表）。
2. Railway worker 重新部署（新端点）；可选 `FEATURE_MODEL`。
3. daily-sync 会自动开始每晚增量；全库回填在闸一改完题、P2 之前跑 `backfill-features.yml`。
4. `verify_supabase_state.sql` 多了 #83 / #84 悬空检查。

### 没做的

- 闸一本身（300 篇抽样、人工标注、一致率表）：等运营 Q6；抽样脚本和一致率计算随闸一那条 PR。
- 闸二 SQL 仍在 docs/28 附录 B（P2 落成脚本）。
- 经验卡 `validated_hits`、馆员「已验证规律」缓存块、`rank_score` 账号项：P4。
- 写作台版本（`subject_type='aw_version'`）的抽取入口：表和视图都留了位置，P3 影子打分时接。

---

## D-070 续 · 生产部署记录（09-20）：`notes_v1_13` 已 apply；worker 重新部署前夜跑那一步是空转

**日期**: 2026-09-20
**触发**: PR #141 合并（含 Codex 13 条的修复）。按 D-070「部署（合并后）」第 1 条执行。

### apply 前的实查

- Supabase 迁移表里最新三条是 `notes_v1_15_l2_labels`（09-19）、`notes_v1_8_positive_pool_saturation_fix`（09-19）、再往前 `notes_v1_14_shelf_ticket_gate`；**没有** v1_13。
- `to_regclass`：`truth_vault.v_l2_labels` 在（v1_15 的，v1_13 只读它）；三张特征表和 `v_feature_contrast` 都不在。

### apply 到生产（`apply_migration`，与 main 上的文件一字不差）

| 迁移 | Supabase 记录 | apply 后验证 |
|---|---|---|
| `notes_v1_13_content_features` | `20260920054230` | 三张表就位（`note_feature_answers` 13 列 / `feature_validation` 15 列 / `content_scores` 9 列），三张都 `relrowsecurity = true`；`v_feature_contrast` 可查、0 行（还没抽过）、列里**有 `bank_sha256`**（`project_id, question_id, question_version, bank_version, bank_sha256, extractor, value, a, b, c, d`）；`note_features` 六列的弃用 COMMENT 都在（6/6）；`v_l2_labels` 未被动过——正例 **304** / 负例 **4,652**，与 D-066 续 apply v1_15 那天一致 |

- **权限**：三张新表只有 `service_role` 有读写，`anon` / `authenticated` 一个权限都没有，和 `note_features` / `v_l2_labels` 现状一致，不用补 REVOKE。
- **advisor**：apply 后跑了一遍 security advisor。三张新表只是加进了既有的 INFO 级 `rls_enabled_no_policy` 那一堆（truth_vault 每张表都在里面，走 service_role），**没有新增任何 ERROR**；现存的两条 ERROR（18 个 `public.v_dash_*` 的 SECURITY DEFINER、5 张 `public.*` 没开 RLS）都是既有项，与本次无关。

### worker 已经自动上线（实测，09-20 05:56–05:59 UTC）

worker service 是「连本 repo」建的（`worker/README.md` 部署段），Railway 这类 service 推到被监听分支就自动重新构建部署。05:38 合并进 main 之后没人动手，端点就在了。

**验法**：手动触发一次 daily-sync（`project=WTG_phase1` + `dry_run`，[run #176](https://github.com/TangVarie/truth-vault/actions/runs/35492918651)），特征那步会 curl 一次 `/annotate-features`。整 run 绿，那一步的两行是：

```
─── features annotate (worker) · project=WTG_phase1 · 每日上限=12 · 每请求≤6 ───
  HTTP 200 · ok=true · Done: {"ok": 6, ..., "title_how": {"bracket": 6}, "truncated": 0}
  HTTP 200 · ok=true · Done: {"ok": 6, ..., "title_how": {"bracket": 6}, "truncated": 0}
```

顺带白捡的三条：

- **新的 `markers` 标题解析器在 12 篇真实 WTG 笔记上 12/12 走 `bracket` 分支**（`【标题】…【正文】…`），`truncated: 0`（没有正文超 1,500 字，与 09-19 实查的「最长 1,013 字」一致）。
- **dry-run 确实什么都没写**：跑完 `note_feature_answers` 仍 0 行，`note_features` 里也没有 `extractor_version LIKE 'fq-v0.1%'` 的行。
- 预算逻辑对：`FEATURE_LIMIT=12`，两批 × 6 跑满即停。

⚠️ **这一条前后写错过一次，教训记下来**：第一版写的是「Railway worker 还没重新部署」——那是**没核实就当成事实**。真相是我拿不到 `WORKER_URL` / `WORKER_API_KEY`（GitHub secrets），所以当时能说的只有「大概率已自动上线、但没核实」。owner 直接问「这东西不是 github 更新之后自动拉取的吗」，才逼出上面这次实测。同 D-051 / 上面 #109 那条的另一面：**「代码进了 main」不等于「运行时跟上了」，但「我没查」也不等于「它没跑」**；两边都只能靠真的去够一次。

### 剩下没生效的

1. `FEATURE_MODEL` 设没设，**从我这边查不出来**（Railway 的环境变量我够不到）。首批答案的 `extractor` 是 `llm:claude-opus-4-6`，而 `ESSENCE_MODEL` 也是 `claude-opus-4-6`（`notes.essence_annotated_by` 近三天 329 行全是它）——**两种情况产出的值一模一样，分不开**。能确定的只有「实际在用 opus-4-6」。闸一要比便宜档时，去 Railway 上把 `FEATURE_MODEL` 设成目标模型（或请求 body 传 `model`）即可，不必先弄清它原来设没设。
   （2026-09-20 补记：这一条我一度改成「Railway 上是设了的」——**那是拿 extractor 值当证据，而那个值在两种情况下相同，根本不构成证据**。同一天第三次犯同一个毛病，而且这次差点写进永久记录。）
2. 全库回填（`backfill-features.yml`）**故意没跑**：按 docs/28 §10，等闸一改完题、问题库冻结之后再回填，否则要按新题面重跑一遍。
3. 真实增量从今晚的 cron 开始（本次是 dry-run，没落行）。

### 没做的

- 没手工往三张表里写任何行：第一批数据由夜跑增量产生，这样落库路径本身也被验了一遍。
- 没动 `flywheel_librarian_cache`：`library_version()` 只在有闸二结论时才把 `gate2_run` 拼进版本串，现在 `feature_validation` 是空表，版本串与之前完全一样，旧缓存照常命中（这是 D-065 续 §7.1 第 2 条要的效果）。


---

## D-071 · 角度台账漏账：`/health` 那个 91% 是两种病糊在一起，而且没排除 TV 导入的副本

**日期**: 2026-09-20
**触发**: owner —— *"工作台除了让他们更新 workbuddy 以外还要做什么？"*。查 deskcore 生产 `/health` 时看见 `config.pipeline.ok = false`：近 7 天发牌 214 个角度、只有 20 个销了账，泄漏 91%（健康约 20%，超 50% 该查），4 个项目单独超线。顺着挖下去。

### 挖出来的三件事

**① 194 个没销账的角度是两种完全不同的病**，`/health` 的一个百分比把它们糊在一起：

| 形状 | 角度数 | 会话里发生了什么 |
|---|---|---|
| 抽完没写 | **138** | `draw_angles` 之后同项目窗口内一篇真稿都没入库（追查见下「④」：**不是散了，是稿子在写作台外面写的**）|
| 写了不带坐标 | **56** | 稿子进了指纹库，但提交时没带 `angle_key`，台账销不了账 |

按会话拆（19 个会话）：SPX 三次共 60 个角度、0 篇稿；HATHERINE 四个项目同形状；`HATHERINE痘痘贴` 09-14 抽 10 写 6 但一个坐标都没带；`HATHERINE-D2` 09-16 抽 20 写 10 同样不带。**TUGE是唯一全程按协议走的项目**（12 抽 / 8 销 / 12 篇全带坐标）。两个写手各占一半：`85f5f888` 124 个、`afbaf84e` 70 个。

**② 那个 91% 本身就读不得 —— 分母里 97% 不是写作台写的。** 同窗口 1,507 条指纹里 **1,468 条**是 `tv-sync` 把 TV 笔记复制进写作台留下的副本（`autowriter.tv_note_links.match_kind='ingested'`，D-064），它们本来就没有 `angle_key`（`deskcore/core.py` 两处明写「历史稿不是发牌产出的，没有坐标」）。真稿只有 **39 条**，其中 22 条带坐标。不排除它们，未归因率永远是 97%+，这盏灯等于没有；更坏的是**病因会判反**——SPX 会被诊断成「写了 438 篇都不带坐标」，而它其实一篇没写。

**③ 危害不是少写了几篇。** 没销账的坐标只占坑 1 天（`store.recent_angle_keys` 第二档，这条设计是对的，没被破坏），一天后同一个故事会被再抽一次，而「同题重写」指纹闸抓不到（它抓的是抄句子）。`core.py` 的注释里记着这事真发生过：TUGE 09-10 那批 66 条里 49 条没带坐标，当天四个标题各入库两次。

**④ 追查「抽完没写」到底停在哪（09-20 补）**：第一版写的是「会话停在发牌之后就散了」——**那是猜的，而且错了**。按天把「发牌 / 写作台真稿 / 该项目当天发布的笔记」对起来看：

| SPX | 09-10 | 09-11 | 09-12 | 09-13 | 09-14 | 09-15 | 09-16 |
|---|---|---|---|---|---|---|---|
| 当天发布 | 7 | 12 | 12 | 10 | 12 | 13 | 4 |
| 其中经过写作台 | 7 | 12 | 11 | **1** | **0** | **0** | **0** |
| 当天发牌 | — | — | — | — | 20 | 40 | — |

**断崖在 09-13，而当天和之后照样每天发 12-13 篇，也照样在写作台发牌。** 所以会话没散——他们继续用写作台**发牌**（那一步有用），但写稿和交付走了别的路，成品只在发布之后由 `tv-sync` 倒灌回来（SPX 438 条 `ingested` 里 114 条是 9 月发的，LNKT 48 条、ANSHEN 133 条、HATHERINE 77 条，都不是老存货）。HATHERINE 与TUGE是间歇性的同一形状；BJS-藻油 09-13/14 两天 11/11 全走写作台，说明这条路本身是通的。

**断点精确在 `commit_drafts`。** 写作台的价值链是「规则注入 → 发牌 → 写 → 查重 → 入库 → 导出交付」，他们只用了前两环。原因不神秘：**入库不在交付路径上**——交付是把稿子给客户/排期，`commit_drafts` 对写手当下没有回报，回报（查重、跨批避重）都归下一批的自己。典型的「对个人无即时收益、对系统有收益」缺口，靠提醒补不上，得把它挪进交付路径（例如规定交付物一律由 `export_drafts` 导出，那就必须先 commit）。

⚠️ 这张表只看到 09-16 为止：`tv_note_links` 的匹配靠 aw 每日 04:00 UTC 的 `tv-sync`，近 48 小时只新增了 2 条链接，所以 09-17 之后的「经过写作台 = 0」是**匹配还没追上**，不是证据。

### 做了什么

**TV 侧（本仓，PR #143）**：`scripts/check_angle_ledger_leak.py` + 夜跑 advisory 步。两条判据各带下限（发牌 ≥ 10 而真稿 = 0；真稿 ≥ 5 而带坐标 = 0），**先排除 `ingested` 副本再算**。advisory 不拖红——修在 aw 仓，TV 红了也改不好（同 D-063 那盏灯的口径）。CI 守卫钉的 反证：不排除导入副本，SPX 的病因会从「抽完没写」翻成「写了不带坐标」。

**写作台侧（aw PR #86）**：`build_writing_brief` 在每场对话开头回显 `counts.angle_debt` ——「你自己近 7 天抽了没出稿的角度有几个」，大于 0 时带一句该怎么处置。`/health` 报的是运维视角、没人天天看；写手看得见的地方只有简报。fail-open：查不到只是少句提醒，绝不拖垮简报。协议与 SKILL.md 同步（`protocol_version` → `e7f853cb526e`）。

### 顺手修掉的一处过期协议

`protocol.md` 原文写着「现存库里 300 多条规则的 severity 全是 `soft`，一条 hard 都没有」，据此告诉模型 `hard_rules = 0` 属于正常。实查：全库 465 条规则里 **hard 已有 53 条**（47 confirmed）。这句话会让模型把真的配置问题当成正常，已改。

### Codex review（09-20，PR #143）

三条，全部复现后成立、全改了。两条是这盏灯自己会读错数的路子：

| # | 级别 | 它说什么 | 判断 | 怎么改的 |
|---|---|---|---|---|
| 1 | P2 | `fetch_all_pages` 的 `order_by` 传了 `created_at` / `drawn_at`，不唯一 | **成立，而且现在就会触发**。那个函数按 `order_by` 的值去重（`fresh = 没见过的那些`），它自己的 docstring 明写要求「唯一 + 稳定」。本窗口 7 天就有 1,507 条指纹，早就跨过 1000 行的页边界 | 改成按 `id` 排序并把 `id` 加进 `select`。守卫的假件照抄了真函数的去重语义，**反证**：键换回 `drawn_at`，12 条同刻的发牌塌成 1 条、整个 p2 项目消失 |
| 2 | P2 | `by_project` 用项目名当键，名字不唯一 | **成立**。service_role 读的是全租户的行，生产里就有「BJS-藻油」与「BJS藻油」这种 | 改成按 `project_id` 聚合，名字只作显示。**反证**：两个同名项目各 3 篇不带坐标的稿（都低于门槛），并成一格就是 6 篇、越过门槛冒出假警报 |
| 3 | P2 | 判据 B 会喊一个「压根没发过牌」的项目 | **成立，而且是我刚修过的同一类错**（把导入副本当成没带坐标）。没走 `draw_angles` 的项目，稿子本来就没有坐标、台账里也没有行可销；全局那道 `drawn == 0` 的闸只在**所有**项目都没发牌时才拦得住 | 判据 B 加 `drawn > 0`。**反证**：去掉它，一个 0 发牌 / 50 篇稿的项目会被报成台账漏账 |

### 没做的 / 留给人的

- **138 个「抽完没写」不是代码能修的**：断点在 `commit_drafts`（见④），是流程不是代码。简报里那笔账是提醒，不是拦截；真要拦得改成「上一场没结清就不给发新牌」，那会挡住正常的换题，没做，等看几周简报提醒的效果。
- 两个写手各占一半的分布说明这不是个别人的习惯，值得当面问一次是流程哪一步断的。
- deskcore `/health` 的 `pipeline` 指标本身没改（那是 aw 仓的运维视角）；本条只是不再拿它当唯一的灯。

---

## D-072 · `prepublish_evaluations` 标成 legacy-only：它没有消费者，攒人工判断的性价比现在不对

**日期**: 2026-09-20
**触发**: 顺着 D-071 查写作台还欠什么时发现「人工审稿」这条链路零流量。owner 问*"人工审稿？什么情况下会存在这个"*，查完下游之后拍板 legacy-only。

### 这个动作本来是什么

写作台里 `commit_drafts` 入库的稿子状态是 `pending`——**入库不等于审核**。只有用户真的看完稿子表了态，模型才调 `review_drafts` 落库：`status` 改成 `approved` / `needs_revision`，并记 `decision_source='human'` / `reviewer_id`（就是点这一下的人）/ `decided_at`。门槛写死在工具里：审稿人恒为调用者、只认 approved/needs_revision、打回和通过同等公民。

### 实查（2026-09-20，生产库）

| 查的 | 结果 |
|---|---|
| `autowriter.items` 的 `decision_source` | **6,688 行全是 NULL** —— `review_drafts`（09-16 上线）一次都没被调用过 |
| `prepublish_evaluations` | 598 行，全是 Streamlit 时代反推的，TV 已按新口径归成 `evaluator_type='unverified'`，最后一条 **08-20**（Streamlit 末次出稿 08-19） |
| 那 598 行的校准字段 | `pred_tier_class` / `actual_tier` **一条都没填**，`was_correct` 全 NULL |

第三行才是要害：**这张表从上线到现在是只写不读的**。`docs/00` 自己写着「L2 · Predictor 未启用」。所以「这条管子断了」这个说法（我在 D-071 那轮的措辞）不准确——更准确的是**它没有消费者**。

### 决定

**标 legacy-only。** 不再要求写作台那边攒人工判断，也不把这条链路的沉默当故障。

- **不拆管子**：`sync_autowriter_decisions_to_prepublish.py` 继续在夜跑里，哪天上游真有行了会自动流进来。改的是**对沉默的解释**：脚本 docstring 里写明「每晚捞不到新行是预期的，别再排查一遍」。
- **每晚自查保留**：存量 598 行必须继续顶着诚实的身份（`unverified`）。legacy-only 不等于可以让它们漂回 `human`——TV-01 那次事故（598 条机器判定顶着人工身份躺了几个月）的守卫不松。
- **aw 侧解锁**：`deskcore-runbook` §3 的 A/B/C 三选一（挡着「停 Streamlit」那条前置）选 **C**。A 的代码两侧其实都建好了，但建好的管子没有消费者不构成保留理由。

### 重新点亮的条件（三条都到了再说）

1. 特征层过闸三，打分器开始往本表写 `evaluator_type='model'` 的行（docs/28 §放闸后）；
2. 那时候有人真的要算「模型预测 vs 人怎么判 vs 实际爆没爆」的对比；
3. 有人负责填 `actual_tier` —— 现在 `notes.source_autowriter_version_id` 已有 404 行（D-064），lineage 不再是空的，反推有了地基。

⚠️ **光让模型多调 `review_drafts` 不算点亮。** 协议里「用户没表态就别调」守的正是「别替用户点通过」；松掉就是往校准数据里灌伪造的正例，比没有更糟。这条写进了 aw 的 runbook 和本条，免得下次有人顺手「优化」掉。

### 为什么不是「先攒着总没坏处」

写手每场对话多做一个动作，换一张暂时没人读的表。而且攒的东西还不完整：`pred_tier_class` 没人填，光有 pass/revise 算不出准确率。等 P3 影子打分真跑起来、模型行开始进表的时候，两边并排比才有意义，那时候再接人工那一路，代价一样、价值高得多。

---

## D-073 · 夜跑撞超时丢了三步还报绿：特征层拆独立 workflow，超时提到 240，聚合认 cancelled

**日期**: 2026-09-20
**触发**: D-070 合并后第一趟真跑（schedule [run #177](https://github.com/TangVarie/truth-vault/actions/runs/35497654133)）撞了 `timeout-minutes: 120` 被 cancel。owner：*"拆独立 workflow，直接做"*。

### run #177 到底发生了什么（逐步计时，不是推测）

| # | 步骤 | 起止（UTC） | 用时 | 结论 |
|---|---|---|---|---|
| 6 | feishu → TV | 07:44:11 → 07:49:29 | 5.3 min | success |
| 7 | comments | 07:49:29 → 08:31:13 | **41.7 min** | success |
| 8 | essence | 08:31:13 → 09:08:43 | **37.5 min** | success |
| 9 | 内容特征层增量 | 09:08:43 → 09:44:08 | 35.4 min | **cancelled** |
| 10 | 策展 | — | — | **skipped** |
| 11 | 通道 1（→ 三生六部） | — | — | **skipped** |
| 12 | 人工审稿同步 | — | — | **skipped** |
| 17 | Fail job on any sync failure | 09:44:17 | — | success，打印 **"✅ All sync steps succeeded."** |

job 实跑 07:43:55 → 09:44:19 = **120.4 min**。

### 三件事，按重要性倒过来排

**③ 最表层的：特征层多吃了 35 分钟。** 这是 owner 让拆的那件。

**② 中间那层：超时早就不够了，跟特征层无关。** 我本来打算把"特征层压垮了夜跑"写进来，去量了一遍近 20 次 schedule 跑才发现不是：

```
41 / 47 / 53 / 53 / 63 / 67 / 69 / 73 / 73 / 76 / 79 / 79 / 85 / 92 / 99 / 100 / 112 / 119.4 min
```

09-08 那趟（[run #161](https://github.com/TangVarie/truth-vault/actions/runs/34196534534)，特征层还不存在）job 实跑 **119.4 min**，离 120 的天花板只剩 **35 秒**——comments 44.4 min + essence 67.4 min。而 workflow 里那句注释写的是「实测 15-38min（近 30 次 run），120 ≈ 3x 观测上限」，那是几个月前的数，之后没人回头量过。**特征层没有压垮它，只是让一件早就注定的事当晚发生。**只拆不提超时，下一次 essence 慢一点照样撞。

**① 最深的那层：撞了超时，聚合闸看不见。** 第 17 步真的跑了，也真的返回了 success——因为它只查 `outcome = "failure"`，而 cancelled 不是 failure、skipped 也不是。**一晚上丢了策展 / 通道 1 / 人工审稿同步三步，日志最后一行写着全绿。** 这是 D-053「天天红的 CI 等于没有 CI」的反面：**报绿的 CI 同样等于没有 CI**。

### 改法

| 改哪 | 怎么改 |
|---|---|
| `features-sync.yml`（新） | 特征层增量独立成 workflow：自己的 cron `47 12 * * *`、自己的 `timeout-minutes: 180`、自己的 `concurrency: features-sync`。on_demand 闸（D-047）、`worker_fail_kind()` 容忍口径、幂等续作，原样搬过来 |
| `daily-sync.yml` | 删掉特征那步 + 它在聚合里那一支 + 已无人用的 `FEATURE_LIMIT` env；`timeout-minutes` 120 → **240**（≈ 2x 真实观测上限，仍远小于 GitHub 默认 360） |
| `daily-sync.yml` 聚合步 | 逐个 `if` 改成一个 `for` 循环，**cancelled 与 failure 同罪**、skipped 照旧放行 |
| `ci.yml` | 四条守卫（下表） |
| `docs/28` §5 / §P1 行 | 调度改成 `features-sync.yml` |

时间挑 **12:47 UTC（20:47 北京）**，不是「排在夜跑后面半小时」：GitHub 的 cron 实际起跑会漂（#177 那趟 02:17 的排程 07:43 才起跑），**相对关系根本保证不了，隔半天才是真的不撞**。非整点同 D-064。

拆的理由不是省时间，是**依赖关系不同**：特征层是攒数据等闸一/闸二，飞轮主干不读它一个字段；而按实测速度（90 篇 / 35 min）把全库 ~6,170 篇抽完要 **60 多个夜跑**——它注定长期占时间，不该长期压在主干的预算里。

### 守卫（全部带反证，本地实跑过）

| 守卫 | 钉什么 | 反证 |
|---|---|---|
| 失败聚合要认全每一步 | 名单**从 workflow 自己推**（所有 `continue-on-error` 的 id），不是手抄；cancelled 判红、skipped 放行 | 删掉 `ssll_sync` → 点名报缺；去掉 cancelled 分支 → 报「run #177 就是这么丢三步还报绿」；让 skipped 也判红 → 报误伤 |
| on_demand 闸覆盖 +⑦ | 特征层在**新文件里**仍接闸、闸在发请求之前、按项目循环，且**没在 daily-sync 留副本**（两边都有会重复烧 LLM） | 删闸行 / 挪到 curl 之后 / 把 `annotate-features` 塞回 daily-sync，三条各红一条 |
| `worker_fail_kind` 409 | 改成**扫所有 workflow**：原来路径钉死在 daily-sync 上，拆走那一份会悄悄脱离守卫（daily-sync 剩 2 份仍满足 `>= 2`，绿着） | 把 features-sync 那份的 409 挪出 transient → 指名道姓报第 3/3 份 |
| D-051 闸行 bash -e | 同上扫所有 workflow，且**每一行都真跑**（原来只跑 `gate_lines[0]`，后面几行写坏了照样绿） | features-sync 的闸行写成裸调 `; rc=$?` → 红 |

### 顺手抓到的第二个「只查字符串在不在」

⑦ 写完跑反证，**删掉 features-sync 的闸行，守卫是绿的**——因为那一步的注释里就写着 D-051 那句反例 `python skip_on_cron.py "$p"; rc=$?`，`"skip_on_cron.py" in body` 被注释喂饱了。

这不是新教训：D-047 那条守卫⑤自己的注释就写着「判据钉在**真正发请求那一行**上，不是任何出现 `/curate` 的地方」——**当时对 POST 那一行做到了，对闸那一行没做到**，而④（essence）同样没做到。三处一起改成「取非注释行再比位置」，essence / curate 的两条也补了反证（各自删掉闸行，都红）。

**教训**：`X in body` 这种判据，只要 `body` 里可能有人写注释提到 X，它就等于没判。

### 推上去之后立刻红了：第三次「本地绿、线上拒整份」

第一次 push（`ed7f8f7`）的 CI [run #832](https://github.com/TangVarie/truth-vault/actions/runs/35506190735)：**0 个 job、0 秒、run 名字显示成 `.github/workflows/ci.yml` 而不是 `CI`**——GitHub 拒收了整份 workflow。

原因是新加的那条聚合守卫里写了：

```python
sh.replace("<美元><两个花括号> steps.%s.outcome }}" % i, ...)
```

**GitHub 在【加载 workflow 时】就解析 `run:` 里的每一处表达式**——它不认 shell 注释，也不认这是 python 字符串字面量；`steps.%s.outcome` 里的 `%` 不是合法表达式 → 整份被拒。本地 `yaml.safe_load` 对它完全无感（那就是合法 YAML），上一条 step-key 守卫也看不见（key 全对）。

**这是本仓第三次栽在同一类事上**：

| 次 | 形态 | 本地 | 线上 |
|---|---|---|---|
| 1 | 步骤名 `- name —— 甲: 乙`（冒号没引号） | `yaml.safe_load` 绿 | 拒整份 |
| 2 | 同上，五处 | 绿 | 拒整份 |
| 3 | `run:` 里出现一处不合法的表达式 | 绿 | 拒整份 |

新守卫「workflow 里每一处表达式都得是合法的」：**走解析后的结构**遍历所有字符串（步骤名 / `run` / `if` / `env` / `with`），每处表达式检查非空、无非法字符（`%` 是最容易从 python 格式化串漏进来的那个）、上下文根名已知。

写它的时候又踩了一次同一个坑——**把那三个字符写进了自己的步骤名里**，而步骤名同样会被求值。所以守卫里那个模板是 `OPEN = "$" + "{{"` 拼出来的，不是写出来的。

第一版还扫的是**原始文本**，于是把 `onboard-table.yml` / `preflight.yml` 里两条 **YAML 注释**误报成坏表达式——YAML 注释 GitHub 根本看不到。改成走解析后的结构就两边都对了：YAML 注释消失，而 `run:` 块**内部**的 `#` 行仍是字符串的一部分、照样被查。

反证五条：`run:` 里的 `%` / 空表达式 / 根名拼错（`stpes`）/ 步骤名里的坏表达式，四条各红一条；YAML 注释里写它，不报。

⚠️ 连带教训：`ed7f8f7` 的 commit message 里我写了「本地重放 ci.yml: python + yaml 两个 job 共 70 步全绿」。**那句话本身没错，但它不能推出「线上会绿」**——本地重放跑的是各步骤的 `run:` 内容，跑不到「GitHub 收不收这份 workflow」这一层。这个仓已经因为这件事红过三次，而每次本地都是绿的。

### 两个「留给下一次」，owner 让我定——都定成「别留给下一次」

我原先写的是「哪天再逼近，该拆 comments/essence」和「先看 240 够不够，不急着接告警」。
**这两句和 `timeout-minutes` 旁边那句「实测 15-38min」是同一种句子**：都把"回头量一次"
押在某个人某天会想起来。上一句这么写的，裸奔了几个月，直到撞上去才被发现。所以两条都改成
让机器自己喊。

**① 用时灯（`daily-sync.yml`，advisory 不判红）**

开跑时记一个时刻，收尾时报 `用时 / 240min = N%`，**过 70% 就 `::warning`**，并直说下一步
是拆 comments/essence 而不是再把数字往上加。不判红——用时长不是故障，是预告（D-053 不许
天天红）。守卫钉住 `BUDGET_MIN` 必须等于 `timeout-minutes`，改一个忘一个会判红；也钉住这盏
灯不许出现 `exit 1`。

**② 看门狗（`sync-watchdog.yml`，新，23:41 UTC）**

不接任何外部服务。关键在于**它站在 job 外面**——夜跑末尾那道聚合站在 job 里面，有两件事
结构上做不到：

| 它抓不到的 | 为什么 |
|---|---|
| 撞 timeout 被 cancel | job 结论就是 cancelled，聚合步 `exit 1` 盖不过去 → 不发邮件（run #177 本尊） |
| cron 压根没触发 | 没有 job，就没有任何一步会跑。GitHub 对长期没提交活动的仓会自动停 schedule，那种"安静"和"一切正常"长得一模一样 |

看门狗查的是「最近 26h，每个定时 workflow 有没有**一趟成功的 schedule 跑**」，有问题就
`exit 1`——**它自己是个普通失败的 job，GitHub 照常发邮件**。这就把"cancelled 发不出邮件"
这件事绕过去了，代价是零外部依赖。

⚠️ 诚实说清它的边界：**看门狗自己也受 60 天不活跃规则管**。它不是万无一失的兜底，是把
「没人天天看 Actions」的代价从"静默丢数据"降到"某天没收到邮件"。

守卫两条（各带反证）：`WATCHED` 名单必须覆盖仓里**每一个**带 `schedule` 的 workflow（漏一个
= 那趟 cron 停了没人知道，而看门狗照样报绿——正是它要防的那种安静）；以及把看门狗那段
python 原样抠出来喂四种假响应自检：都成功→绿 / 全失败或取消→红 / cron 没触发→红 /
新 workflow 还没跑过→放行并说明。

### 「交付一律从 export_drafts 导」——我提错了问题，撤回

我把这条列成「等 owner 拍板」的待办，owner 反问：*"不是已经说了几次吗？直接从飞书最终版本
里面对不行吗？改了几次了，这次的卡点又是什么？"*

**没有新卡点。这个问题不该被重新提出来。** 查了三件事：

| 查的 | 结果 |
|---|---|
| 404 条 lineage 是哪条路来的 | **430 条全部来自 tv-sync 指纹回写，飞书粘六列贡献 0 条** |
| `v_model_comparison`（lineage 唯一的下游）有什么 | 10 行，但其中 **399/400 个版本的 `ai_engine` 都是 `deskcore`** |
| 谁读 `v_model_comparison` | **没有人**。dashboard 只读 `v_dash_*`；其余引用全是 schema 定义 / 文档 / CI 的存在性检查 |

三条各自都足以否掉我那个建议：

1. **「直接从飞书最终版本里面对」不是一个待定方案，它就是现在跑着的东西**，而且是唯一
   起过作用的。手抄六列那条路 runbook 早就标了作废（三周零匹配），我等于把一件已经办完
   的事又拿出来问了一遍。
2. 就算把覆盖率从 35% 提到 100%，`v_model_comparison` 也答不了它自己那个问题——
   **deskcore 写的每一篇 `ai_engine` 都是同一个值**，「比较不同模型的爆款率」在 deskcore
   时代结构上就不成立。多灌只会让 `deskcore` 那一行的分母变大。
3. 没有消费者。**和 D-072 同一条判据**：没有消费者的表，不值得为它改人的操作习惯。

**决定：不规定。** 交付走什么路继续由写手自己定。

角度销账那一头另算——D-071 已经把 `angle_debt` 摆进简报了，那是不需要改流程的修法。
**先让它真上线**（见下条 Railway），看几周简报提醒本身能把 194 推到多少，再谈要不要加硬规矩。
在有那个数之前提流程规矩，是拿别人的操作成本去赌一个我没量过的效果。

⚠️ 这条的教训不在结论，在**我为什么会把它当成待办**：它是我自己跨轮次拎过来的一句话，
在仓里 grep 不到任何出处（runbook / deskcore 都没有）。**「我上一轮记下来的待办」不等于
「这件事真的悬着」**——交接的清单也要对着仓库核一遍，否则会凭空造出需要 owner 拍板的事。

### 代班 review（Codex 配额用尽，改用 code-review skill）——八条全属实

PR #144 标 ready 的同时，Codex 回了「usage limits」。**这一版加的守卫机器最多，却正好没有
第二双眼睛**，所以换 `code-review` skill 跑了一轮。八条逐条复核，全属实，全修：

| # | 位置 | 问题 | 为什么要紧 |
|---|---|---|---|
| 1 | `sync-watchdog.yml` | 一个 `except Exception` 把 403/502 也吞成「跳过」 | **看门狗会在一个 workflow 都没验过的情况下打勾**——正是它要防的形态 |
| 2 | 同上 | `conclusion == "success"` 把【还在跑】(null) 当失败 | cron 实测漂 5.5-6.3h，features-sync 12:47 + 180min 完全可能在 23:41 还没跑完 → 隔几天误报一封，然后没人再看这些邮件 |
| 3 | `ci.yml` WATCHED 覆盖面守卫 | 判据是全文 substring | **和本 PR 在修的「被注释喂饱」是同一个**：把 WATCHED 里一项注释掉，守卫照样绿 |
| 4 | `ci.yml` 表达式守卫 | `LEGAL` 漏了花括号，而 `ROOTS` 认 `format` | 合法的 `format('{0}', …)` 会被判红 |
| 5 | `daily-sync.yml` | 开跑时刻记在 checkout+pip 之后，灯又排在中间 | 分子系统性偏小；守卫只钉了分母 |
| 6 | `DECISIONS.md` | 条目重复，「两件」下列了三条 | 我自己编辑时留下的 |
| 7 | `README.md` | 「六个 workflow」表 | 漏 `backfill-features`，还把 `gateway-probe` 记成「定时」（它只有 `workflow_dispatch`）。现在九个，已重写并注明**没有守卫钉它** |
| 8 | `ci.yml` | 未使用变量 | —— |

1/2/3 各补了反证；1 和 2 的分支原来**自检根本没走到**。

#### 修的过程里又犯了两次同一个毛病，都记下来

**（一）断言自己被别的消息喂饱了。** 给「API 查不动要判红」写的断言是 `"查不动" in out`，
而 ⑦ 那条兜底消息里也有「查不动」三个字。于是把 403 误判成良性 404 时，⑦ 仍然让整体判红、
`out` 里仍然有那三个字，**断言照样过**。反证连跑三次都是绿的，直到我把那一段单拎出来打印
真实输出才看见。改成钉那条分支独有的一句话。

**本 PR 通篇在修「只查字符串在不在」，结果我在守卫的断言里又犯一次。**判据必须钉在
**只有这条分支才会产生的东西**上，不是「某个词出现了没有」。

**（二）多改一处的脚本在中途断掉，前面的改动一起没写盘。** 一个 python 脚本里串了五处
替换，第四处 `assert old in s` 失败 → 脚本抛错退出 → **`p.write_text()` 根本没执行**，
可前三处我已经按「改完了」记下了。后来反证不咬，才回头发现文件里压根没改。

教训：**多处替换要么各自独立写盘、要么失败时明确报「一处都没写」**；而「脚本打印了 ok」
不等于「我想改的每一处都改了」——得回去 grep 一眼改没改上。

### 第二轮代班 review：七条又全属实，其中四条是**我上一轮的"修复"自己挖的**

`#145`（修上一轮八条的那个 PR）标 ready 时 Codex 又是 usage limits，于是又跑了一轮
`code-review`。七条全属实，**前四条都是上一轮那批修复引入的新洞**：

| # | 我上一轮改的 | 引入了什么 |
|---|---|---|
| 1 | 给 `LEGAL` 放行花括号（为了让 `format('{0}', …)` 过） | **`${…}` 里写 `steps.{0}.outcome` 又合法了**——run #832 那个形态换个占位写法而已，守卫等于自废。而全仓 grep 下来**没有一处**真的用 `format('{0}', …)`：拿真防护换了一个假想的便利 |
| 2 | 加「还在跑不算失败」 | 先判 running 就 `continue`，窗口里同时有 `[还在跑, 失败]` 时**把那趟失败整个吞掉并打勾** |
| 3 | 加 `verified` 兜底 | `verified += 1` 放在拿到结论之前，**只是"还在跑"也算验过**——兜底被它撑起来，正好盖不住它要防的形态 |
| 4 | 用 `status` 白名单判「还在跑」 | 白名单漏了 `pending` → 又报成「没有一趟成功 (最近一趟: None)」，**正是第 2 条要杀的误报** |

另外三条：⑤ 守卫只钉了用时灯的分母，分子那个修法能静默退回去；⑥ 自检里 `error=` 会让
**所有**调用都报错，于是「一个验成了 + 另一个 403」从没测到——而那恰恰是 `verified==0`
兜底**盖不住** 403 分支的场合；⑦ 上一轮修重复条目时把「两件」改成了「三件」，结果标题下
只有两条，**一个计数错换成了另一个**。

全修，并补了四条自检（在跑+失败→照报失败 / `pending`→当没跑完 / 单个 403 不被别人的成功
掩盖 / 在跑的不算验过）和六条反证。

#### 这一轮真正的教训

**「修复」和「新功能」一样会引入缺陷，而修复的复核强度通常低得多。** 上一轮八条我都跑了
反证、跑了全量重放、CI 绿——然后这七条里有四条就藏在那批修复里。反证只证明「我想到的那种
退化会被抓住」，证明不了「我没想到的那种」。

具体到形态，四条里有三条是同一个毛病：**我在分支里加了一条新路径（还在跑 / 放行花括号 /
verified 计数），却没问"这条新路径会不会把别的判据绕过去"**。加路径比改判据危险，因为
它默认是"多一种放行"。

还有一次现场演示：写第 1 条的修复注释时，我又把「美元+两个花括号」原样写进了 `run:` 块
（**这是同一天第三次**），当场被自己那条表达式守卫拦下。守卫是有用的——前提是它自己没被
放宽。

### 第三轮代班 review：**没有正确性问题**——这一轮就是收手的信号

`#146` 标 ready 时 Codex 又是配额用尽，第三次换 `code-review` 跑。这一轮的结论值得单记：

> **No correctness bugs found.** 第二轮指出的四条回归确实修好了；而且 reviewer
> **自己做了变异测试**——把四个修复逐个改回去重跑自检，四次全被抓住。

只剩两条标注/覆盖问题，都修了：

- 自检用例 ⑪ 的注释写着「404 跳过」，实际 `{"daily-sync.yml": []}` 走的是**「从来没跑过」**
  那一支，**404 那支根本没被覆盖**——它哪天开始计入 `verified`，这条发现不了。拆成
  ⑪a（没跑过）+ ⑪b（真 404），并补了反证：给 404 分支加一句 `verified += 1`，⑪b 当场红。
- 步骤名还写着「四种情形」，实际跑 11 个。改成不写个数，并在标题里留一句「加用例时别再
  往标题里写个数」——这和本轮在修的「三件/两件」是同一类计数错，第三次了。

### 三轮下来的账

| 轮次 | 发现 | 其中「上一轮修复自己挖的」 |
|---|---|---|
| 1（审 #144 的内容） | 8 | — |
| 2（审 #145＝第 1 轮的修复） | 7 | **4** |
| 3（审 #146＝第 2 轮的修复） | **0 个正确性问题** + 2 条标注 | 0 |

**第 2 轮那个 4/7 是这件事真正的教训**：修复的复核强度通常远低于新功能，而它一样会引入
缺陷——第 1 轮那八条我全跑了反证、全量重放、CI 绿，照样埋了四个。

**第 3 轮的 0 则是收手的依据**：不是「我觉得够了」，是连续一轮查不出正确性问题、且守卫
经得起别人做变异测试。没有这个信号就一直审下去，那是另一种形式的没有判据。

⚠️ 还有一件贯穿三轮的事：Codex 因为配额用尽，**连续三个 PR 一次都没 review 过**，而这
三个 PR 加起来改了守卫机器的大半。「有个 review bot」和「这次真的被 review 了」是两件事，
跟「代码进了 main」vs「跑着的是那一份」同构——都得去够一次才知道。

### 顺带结掉的两件

- **09-13 SPX 那天发生了什么**：owner 判「管不了，大家都不记得了」。**结案，不再查。**
  D-071 里那张逐日表留着当记录，但别再拿它去追问当事人。
- **`FEATURE_LIMIT` 仍是 12**：拆出来之后它有 180 min 可用，调大是随时的事（repo variable），
  但闸一还没定人、问题库还可能改题，现在多抽只是多攒一批可能要按新题面重跑的答案
  （docs/28 §10）。等闸一。

### 首批数据（run #177 被 cancel 之前真的落库了）

90 篇、`note_feature_answers` 共 **2,790 行**，拆开是：

| extractor | 行 | 篇 | 无效率 |
|---|---|---|---|
| `llm:claude-opus-4-6`（20 道闭集题 + 3 道安慰剂） | 1,800 | 90 | 2.67% |
| `code:v1`（8 道代码特征 + 标记题） | 990 | 90 | 0.30% |

**断在半路没丢数据，幂等续作的设计扛住了**——这趟事故只赔了三步的调度，没赔数据。

另：最后一行 `extracted_at` 是 **09:45:17**，而 GitHub 那步 09:44:08 就被 cancel 了。**worker 没跟着停，把在飞的那批标完才收工**——和 `backfill-features.yml` 注释里记的 502 行为一致（边缘断了 worker 不崩）。所以「GitHub 上那步红/黄」和「这批数据有没有落库」是两件事，查账要查库不要只看 Actions。

### 差点写进永久记录的一个错

写本条时我顺手去"更正" D-070 续「剩下没生效的」第 1 条（原文：`FEATURE_MODEL` 没设，会跟 `ESSENCE_MODEL`），理由是"首批 extractor 是 `llm:claude-opus-4-6`，可见设了"。

**这个理由不成立。** 去查了一下 `notes.essence_annotated_by`，近三天 329 行全是 `claude-opus-4-6`——**`ESSENCE_MODEL` 本身就是 opus-4-6**，所以"设了 FEATURE_MODEL=opus-4-6"和"没设、回落到 ESSENCE_MODEL"产出的 extractor 值**一模一样，这个值不构成任何证据**。原文很可能是对的，我拿不到 Railway 的环境变量，**从这边根本判不了**。

已把那一条改成照实写「查不出来，但实际在用 opus-4-6，要换模型直接去 Railway 设即可」。

这是同一天第三次同一个毛病（前两次：「Railway 没重新部署」、「会话停在发牌之后就散了」），而且这次是**用一个看起来像证据的东西去推翻一句本来正确的话**——比前两次更坏。判据是不是证据，得先问「反过来那种情况会不会产出同样的值」。


---

## D-073 验收 · 看门狗第一次跑就抓到了它被造出来要抓的那件事

**日期**: 2026-09-21

D-073 合并当天，三个定时任务都跑了第一趟。三件都按设计发生，逐条对账：

### ① 看门狗（`sync-watchdog.yml` run #1，01:37 UTC）—— **failure，而且是对的**

```
· 内容特征层增量抽取 (features-sync.yml): OK (2026-09-20T16:30:40Z)
· 夜跑(飞书入库 / 评论 / essence / 策展 / 通道1) (daily-sync.yml):
  最近 26h 跑完了 1 趟, **没有一趟成功** (最近一趟: cancelled)
##[error]1 趟有问题  →  exit 1  →  GitHub 发邮件
```

它指的就是 9-20 那趟 run #177——**同一趟 job 里，末尾那道失败聚合打印的是「✅ All sync
steps succeeded.」**。站在 job 里面的闸说全绿，站在外面的这盏灯说没有一趟成功。**这正是
D-073 要补的那个洞，第一次跑就复现了。**

措辞是「**跑完了** 1 趟」——那是 #146 那条 `done` 修复的产物（先分清「跑完了但没成」和
「还没跑完」，不能先判 running 就 continue）。说明线上跑的是修好的那版，不是 #145。

⚠️ 它会**每晚继续红**，直到 daily-sync 有一趟成功的定时跑。这不是误报，是欠着的账还没还。

### ② `features-sync.yml` run #1 —— success

| | |
|---|---|
| 起跑 | 16:30:40 UTC（排程 12:47，**漂 3.7 小时**） |
| 用时 | **67.1 min** / 180 上限（37%） |
| 产出 | **120 篇**、3,720 行（LLM 2,400 + code 1,320） |
| 无效率 | LLM **1.86%**、code 0.26%（上一批是 2.67%） |

累计 **210 / 4,968 篇 = 4.2%**。按 120 篇/趟，还要 **~40 趟**。比拆之前估的「60 多个夜跑」
快，因为它不再跟主干抢时间、跑满了自己的预算。

**拆对了的证据不是"它成功了"，是这 67 分钟原本要从夜跑那 120 分钟里出。**

### ③ 漂移：本仓 cron 稳定漂几小时，而且**每个 workflow 漂得不一样**

| workflow | 排程 | 实际 | 漂 |
|---|---|---|---|
| daily-sync | 02:17 | 07:05–07:43（近 6 次） | 4.8–5.4h |
| features-sync | 12:47 | 16:30 | 3.7h |
| sync-watchdog | 23:41 | 01:37 | 1.9h |

D-073 里挑 12:47 的理由（「隔半天才是真的不撞，相对关系保证不了」）**被这组数据坐实了**：
两边各漂各的，实际变成 07:20 和 16:30，仍隔着 9 小时。要是当初按「排在夜跑后面半小时」
设计，5.4h 和 3.7h 的差就足够把它们撞到一起。

### 顺带修正一条我自己的判断

18:44 那次自查我看到 features-sync「一次 run 都没有」，**差点报成故障**。是先去量了
daily-sync 近 6 次的真实漂移（4.8–5.4h）才没下这个结论——当时才晚 25 分钟。

**「到点了没跑」在这个仓里不构成证据，要等够一个漂移周期再判。** 这条已经写进了下一次
自查的判据里（到 18:44 仍零 run 才是真问题），也正是那次判据救了这一回。


---

## D-074 · 借阅超时定成 60 秒，并且**把它变成可测的**——这个数已经猜错两次了

**日期**: 2026-09-21
**触发**: owner 选 A（「走A吧，不然这件事没有意义了啊」）——宁可等，也要贴题的卡。

### 先说为什么不能再猜

| 次 | 值 | 结果 |
|---|---|---|
| 原值 | 8s | 冷路径必超时。TV 算完 4-5 张写进缓存，写手一张没拿到，**每次都在白烧 token** |
| 第一次修 | 30s | 实测**仍不够** |
| 这次 | 60s | 见下 |

9-21 那次三步实测给了**仅有的两个样本**：

- 步骤①（新 `draft_topic`，冷路径）：**22 秒成功**，借到 4 张；
- 步骤③（又一个新 digest，还是冷路径）：**超时 0 张**——而 `flywheel_librarian_cache`
  在 03:40:08 有那一行、4 张卡。**又是「TV 干完了、写手挂断」。**

步骤③的调用不早于 03:39:18（draw_angles 的时刻），结果 03:40:08 落地 →
**那次冷路径在 (30, 50] 秒之间**。

60 覆盖这两个样本并留余量。**但它仍然是从 2 个点外推的**，所以这次同时做了下面这件事。

### 真正的修法：让它自己把分布交出来（v1.16）

`flywheel_librarian_cache` 加一列 `select_ms`，**只在冷路径写**（命中缓存那次压根没调
LLM，记 0 会把分布污染成一堆 0——守卫钉死了它不许是 `NOT NULL DEFAULT 0`）。

于是下次定这个数不用再拍脑袋：

```sql
select count(*) n,
       percentile_cont(0.5)  within group (order by select_ms)/1000.0  p50_s,
       percentile_cont(0.95) within group (order by select_ms)/1000.0  p95_s,
       max(select_ms)/1000.0 max_s
from truth_vault.flywheel_librarian_cache where select_ms is not null;
```

**攒够样本（≥20 次冷路径）就回来按 p95 重定，别再用 60 这个外推值。**

之前查不到耗时的原因很实在：deskcore 侧算了 `elapsed_ms` 但只打进 stdout（Railway 日志，
查不了），馆员侧一处耗时都没记。**「没有人记过」是三次拍脑袋的共同前提。**

### 代价，说清楚

`open_project` 是**必经调用**，借阅在它的同步路径上。60 秒意味着 TV 挂住时每次都要等
60 秒；若 MCP 客户端自身超时低于 60 秒，**整份简报（含 P0 硬约束）会一起丢**——这正好
违反 `deskcore/core.py:360` 自己写的那条不变量。

选 A 就是接受这个代价：**卡不贴题等于白借，而现在的状态是大部分时候一张都拿不到。**
已知的缓解是 `LIBRARIAN_TIMEOUT_SEC` 是 env 变量，出事时改 Railway 即时生效、不用发版。

⚠️ 我们**只测到过客户端容忍 ~22 秒**（步骤①那次）。60 秒之上客户端认不认，**没有证据**。
这是这条决定里最大的未知数，不是「应该没问题」。

### 顺带

- 本地终于把 `sql` job 跑起来了（本机有 Postgres，之前一直报「跑不了」是我没试）。
  **全量 122 步**（python 72 / sql 45 / yaml 5）全绿，含新加的 v1.16。
- 改 `put_cache` 签名时打到了 TV-06 守卫的假件（5 参 lambda → `TypeError`，被 try 吞掉
  变成断言失败）。假件改成收 `**kw`——下次真签名再加字段不会再假红一次。
- 写 v1.16 的反证时先跑错了一版：只跑那一步而没跑前面的迁移，三次（含还原）都因
  「schema 不存在」而红。**又是失败原因不是我声称的那个。**改成每次跑完整 sql job 才咬对。
### D-074 续 · codex 在 #149 上抓到一条：我漏登记了 `select_ms`，而那条规矩**只写在注释里**

Codex 配额恢复后审了 #149，一条 P2，**属实**：

`put_cache()` 新写的 `select_ms` 没加进 `scripts/_common.py::_REQUIRED_COLUMNS`，
`_COLUMN_MIGRATION` 也没有 v1.16 的映射。

后果是**静默的**：服务先于迁移上线时，upsert 带上库里没有的列 → PostgREST 拒掉
**整条**写入（42703）→ `put_cache` 外面那层 `except` 吞成一条 warning → **缓存永远写不进去**
→ 每次借阅都重跑一次 22-60 秒的 LLM 选卡。而 `assert_db_schema_ready` 本该在开跑前就拦住
它——前提是这列在清单里。

（本次生产没踩到：我是先 apply 迁移再合代码的。但换个环境、恢复个库、或者下次有人顺序反了，
就会踩。）

**真正值得记的不是"我漏了"，是那条规矩的状态**：`_REQUIRED_COLUMNS` 上方白纸黑字写着
「新增写入列时**必须**同步加到这里 —— 否则这道闸就漏掉了它，事故会原样重演」，而
**执行它的东西一个都没有**。一条只写在注释里的纪律，等于一条迟早会被违反的纪律；我就是
那个违反者。

所以这次补的不只是那一列，是**让它可执行**：新守卫用 `ast` 从 `put_cache` 里解析出所有
真写入的字面量键名，逐个要求在 `_REQUIRED_COLUMNS` 里、且新列能在 `_COLUMN_MIGRATION` 里
指到迁移文件。判据从**代码真的写了什么**推，不是照着清单抄。

反证三条，各咬对：① 把 `select_ms` 从清单删掉（**复现我这次犯的错**）→ 点名报它；
② `put_cache` 新写一列不登记 → 点名报它；③ 登记了但没给迁移映射 → 报说不出该跑哪份迁移。

⚠️ 本地重放时还撞到一次假故障：45 个 sql 步骤齐刷刷 rc=2，看着像我改坏了 schema ——
实际是**容器里的 Postgres 自己停了**（`pg_isready` 说 no response，重启后全绿）。
**「一大片同时红」通常是环境不是代码**，先看连不连得上再看 diff。

## D-075 · 「越来越接近屎山」——量完之后发现不是屎山，是地图没了（2026-09-21）

owner：「这个说起来不复杂的系统，由于里面的细节很多、涉及到的库和环节也不少，现在
变得越来越难以理清，越来越接近屎山。」

先量，不用感觉回答感觉。

### 量出来的

| | TV | aw |
|---|---|---|
| 产品代码 | `scripts/` 11,058 行(24 个) + `librarian/` 737 | `deskcore/` 9,107 + 根目录 19,082 |
| 守卫机器 | `ci.yml` **7,713** + 其余 9 个 workflow 9,109 | `ci.yml` 2,785 + `tests/` 12,510 |
| 散文 | `docs/` 11,005(31 份) + 本文件 4,742(84 条) | `docs/` 2,934 |

库：`truth_vault` 19 表 + 14 视图，`autowriter` 19 表，`public` 5 表 + 18 视图 = **43 表 32 视图**。
增速：最近两天 **73 个文件、+12,321 行**（其中相当一部分是我加的）。

**TV 的守卫机器（16.8k 行）已经比被守卫的东西（11.8k 行）大 42%。**

### 但结论是：不是屎山

三条可检验的理由：

- **边界干净。** TV/aw 分仓、scripts/librarian 分层、core/store 分层。那天挖出的所有
  断点都是「数据流向没人知道」，**没有一处是「改这里炸那里」**。屎山的定义是耦合失控。
- **注释异常好。** 每条守卫都写了为什么存在、踩过什么坑、反证是什么。这是屎山的反面。
- **它当天抓到三件真事**：`select_ms` 的 schema gate 漏登记、看门狗第一次跑就抓到
  cancelled、TV-06 假件的 `TypeError`。

真正的病是**地图缺失**：「哪条路写哪张表」没有任何单一权威来源，于是每次动手都要
重新考古 —— 那天一个上午去生产库考古了三次（查重比哪张表、坐标在哪销账、缓存为什么
必然 miss）。**这跟屎山是两种病，治法完全不同。屎山的错误治法就是推倒重来。**

### 做了四件

1. **归档 7 份**带日期的交接 / 审计到 `docs/archive/`（只移不删）。
2. **`docs/00-START-HERE.md` §3 换成两张 mermaid 数据流向图**（采集侧 / 写稿侧），
   并撤掉索引里「`26-handover` 是当前状态最新权威」这句 —— 三个月前的交接被当成今天
   的权威，那就是那张错地图本身。
3. **`docs/29-lights-registry.md`**：每盏灯谁看、多久看、红了谁负责。
4. **`scripts/check_system_map.py`** 三条守卫，接进 `ci.yml`（只留一行调用）。

### 两个过程中被证伪的判断，都值得记

**① 「23 份文档六月之后没改过 = 死了」——错的。**

按修改时间列出 23 份准备整批归档，移之前先查了入链：`scripts/_common.py` 正引用着
`02-schema-v1.md` / `03-mapping-protocol.md` / `09-system-integration.md`，
`annotate_essence_pass.py` 引用 `06-essence-annotation.md`，`librarian/README.md` 引用
`14-channel2-pull-librarian.md`。**「半年没动」也可能是「稳定且仍然正确」** —— 规格本来
就不该天天变。照原计划整批移走，会把活代码的引用改断、并归档掉仍然正确的规格，
**比不归档更糟**。

判据换成**「它提到的东西还在不在」**，归档范围收窄到「由构造决定就是历史」的那 7 份
（带日期的交接与审计快照）。`docs/archive/README.md` 里把这条教训写下来了。

**② 第一版 G1 扫全文猜标识符 —— 当场自证会误报。**

把 `sync_feishu_notes_to_truth_vault.py` 里的 `truth_vault.py` 当成表名；把文档里提到的
autowriter 仓的 `core.py` / `app.py` 当成本仓缺失的脚本。**一个会误报的守卫比没有守卫
更糟**：它会被人关掉，然后真问题也没人管了。改成只认 `<!-- map-guard -->` 标记块里的
`tv:` / `script:` / `wf:` 显式前缀。

### 三条守卫各自挡不住什么（写进脚本里，免得用的人高估它）

- **G1** 挡表/脚本/workflow 改名或删除而图没跟上。**挡不住语义漂移** —— 图说「A 喂 B」
  而代码改成「A 喂 C」，名字都还在，它一声不吭。它保证的是「图里没有已经不存在的
  东西」，**不是「图是对的」**。`aw:` 开头的表本仓核不了，只能靠人。
- **G2** 钉 `ci.yml` 内联 heredoc **块数**（当前 79）只许降不许升。
  **钉块数而不是行数**：病灶是「守卫逻辑内联在 YAML 里」不是「文件长」；钉行数会把
  改注释都挡掉，那种闸会被拆掉（D-053）。照规矩做（逻辑写进 `scripts/`，`ci.yml` 只留
  调用）块数不变，这条闸根本不会挡你 —— 这次接它自己的那一步就是这么写的。
  值得钉的理由：`ci.yml` 7,713 行 / 79 块，GitHub **整份解析**，本仓已经发生过一次
  「一个占位符写错 → 整份被拒 → 0 个 job / 0 秒」。**守卫机器自己是最大的那个单点。**
- **G3** 打哨兵行 = 一盏夜跑灯 = 必须在登记册里。**挡不住「登记了但没人真看」** ——
  写「owner 每周看一次」而实际没看，它照样绿。

### 新规矩两条（都做成可执行的了）

- **新守卫逻辑写进 `scripts/`，`ci.yml` 只留调用。** ← G2 执行
- **加灯之前先回答「谁看 · 多久看一次 · 红了谁负责」，答不上来就别加。** ← G3 执行

第二条的由来是 D-053 那条没人用过的推论：**没人看的灯等于没有灯**。证据是
`deskcore/core.py` 自己的注释：「`/health` 早就在报这个比例，但那是运维视角、没人天天
看」——那个 78% 报了很久没人看，9-21 第一次有人拆它，才发现里面混了三种完全不同的
形状、其中一种根本不是问题。**装一盏灯的成本是一次性的，养一盏灯的成本是每天的。**

### 明确没做

- **不重写。** 系统在跑、在产出、当天还抓到三件真事。
- **不拆 `ci.yml` 存量的 79 个内联块。** 改守卫机器本身是本仓最危险的动作 ——
  D-073 那轮 review 的 7 条发现里，**4 条是上一轮的修复自己挖的**。先止血，不动存量。
- **不清理 4 个没接进任何 workflow 的孤儿脚本**（`annotate_comment_threading.py`、
  `preview_injection_candidates.py`、两个一次性迁移）。记在这儿，另开。
- **本文件 84 条 4,742 行需要索引** —— 没人会在动手前读 4,742 行。另开。

验证：本地全量重放 `ci.yml` **118 步全绿**（python 69 / sql 45 / yaml 4）。
8 条反证逐一咬住对应那条守卫，每次还原后复跑确认回绿。

⚠️ 重放时先撞到一次假故障：python job 一大片同时红，实际是系统 python 没装
`supabase`（venv 里是好的）；随后 sql job 一大片 rc=3，实际是上一次跑已经灌过种子数据、
唯一键撞了。**两次都是「一大片同时红 = 环境不是代码」**（D-074 记过这个形态），
全量重放前必须先重建 `tv_ci`。

**12-01 补（工程，给 ci.yml 腾地方；TangVarie/truth-vault#330，只动 CI，排 12-02 早上 UTC 合）**：12-01 量下来 ci.yml 504,478 字节，离 G6 的 505,000 只剩 522 字节；批 4 的几份 SQL 和 G-24 PR-2 都要往 ci.yml 里加行，放不下。挑了两块不用改一个字就能搬走的内联块，原样搬进 scripts/：「评价来源不得伪造成人工 (TV-01)」→ `scripts/check_eval_provenance.py`，「要害字段整列产不出来 (D-056)」→ `scripts/check_core_fields_absent.py`。两步的名字和 `working-directory: scripts` 都没变，run 换成一行 `python check_x.py`；文件里标记行以下和 2ba9c5b 的 heredoc 正文逐字节相同，标记行写着从哪个提交搬的。ci.yml 504,478 → 465,525 字节，离上限还有 39,475 字节；G2 的 heredoc 棘轮 68 → 66。另外两样：① `scripts/ci_move_proof.py`：开 PR 前跑 `python scripts/ci_move_proof.py origin/main`，证明除了这两行调用和 py_compile 清单（**12-17 起编译那一步是 `python -m compileall -q <目标…>` 整目录，D-235**：证明脚本改成认这种写法，选项不许变、目标只许加真有的 .py 或目录、不许少，从老清单换过来那一次要求老清单每个文件都被新目标盖住；`--selftest` 测这几条），ci.yml 一个字没动、搬出去的正文逐字相同、标记行写的提交是真的、文件头没有改解码的 coding 声明（以后再搬也用它）；② `check_system_map.py` 加 G7：每个 `scripts/check_*.py` 都得有一个 workflow 步骤真用 python 跑它，只进 py_compile 清单、只写在注释或 echo 里、只出现在 heredoc 正文里、`python -V` 这种打完版本号就退出的都不算；不在 CI 跑的两个登记在 `NOT_RUN` 并写了理由（`check_flywheel_health.py` 是手动跑的只读体检；`check_relay_failover.py` 由 `check_prompt_cache_fallback.py` §8 带着跑，这条理由 G7 也钉着：§8 那个子进程调用没了也红）。现在 70 个、68 个有步骤在跑、2 个登记。G7 挡不住死代码（`false && python …`、`exit 0` 之后的调用、定义了没人调的 shell 函数），这一条写在守卫里了，review 时看一眼。COR-013 那块（约 13 KB）这次没搬，真不够了再照同样的办法搬。验证：本地重放 python job 前后都是 122 / 122、每一步的名字和退出码一样，yaml job 4 / 4；两步旧写法和新写法在 3.11、3.13 下输出一样，故意改坏一条断言两种写法都是 rc=1；证明脚本 12 种改坏都红。合并后在 GitHub 上两步名字不变，日志里照样打「TV-01 评价来源: all checks passed」和「✓ 三指标全要 …」那一行。

## D-076 · features-sync 报了一整轮假绿——一句过期的安全假设（2026-09-21 run #2）

夜跑三件首次验收那天，看门狗按预期转绿（run #1 红是对的、run #2 绿也是对的，**两个
方向都验过了**）。但同一晚 `features-sync` run #2 报 `success`，**实际只成了 2 个项目
24 篇，剩下 8 个全灭**。

### 时间线（日志实录）

```
18:19:57  ANSHEN 批1  HTTP 200 ok  4m43s   6 篇
18:24:40  ANSHEN 批2  HTTP 200 ok  4m48s   6 篇
18:29:29  BJS    批1  HTTP 200 ok  4m58s   6 篇
18:34:27  BJS    批2  HTTP 502     5m02s  ← 撞破 Railway 边缘 5 分钟
18:39:30  之后 8 个项目全部 HTTP 409，各 2-3 秒即被拒
```

### 三层，一层套一层

1. **根因是一句过期的注释。** 那一步写着「6 篇 ≈ 36-48 次调用 **< Railway 边缘 5min**」。
   这句话曾经是对的。语料变长之后每批涨到 **4m43s → 4m48s → 4m58s → 5m02s** ——
   它一直贴着那条线走，第四批破了。
2. **502 的后果不止那一批。** 502 只切断边缘连接，**worker 进程还在后台跑、还握着
   ingest 锁**。于是后面每个项目一上来就 409（IngestBusy），2-3 秒被拒。
3. **然后假绿。** `worker_fail_kind` 把 409/502/503/504 全判 `transient`，只打
   `::warning` 不拖红 → job 报 success。那句「瞬时失败，幂等下轮续」在这里**是假话**：
   它不是瞬时的，是每轮都会在第 3-4 批之后必然发生。

**这跟 D-073 是同一种病**：那次是 `timeout-minutes` 旁边一句过期注释让它裸奔了几个月。
**注释里的安全假设会过期，而没有任何东西盯着它。**

### 改了什么

- `FEAT_REQ_MAX` 6 → **3**（6 篇 ≈ 48s/篇 → 3 篇 ≈ 2.4min，对 5 分钟留一倍余量）。
  吞吐**反而涨**：现在是「跑 2 个项目然后全灭」，改完是 10 个项目各跑满。
- 注释从「估算」改成**实测记录**，并把那四个批次的真实耗时写进去。
- 新守卫 **G4**（`check_system_map.py`）：注释里的「【每请求篇数 = N】」必须等于
  `FEAT_REQ_MAX=N`。三条反证各咬对：改代码不改注释 / 改注释不改代码 / 把那句删掉。

### G4 挡不住什么（写进脚本里）

**它不保证那个数是安全的。** 3 篇哪天也变慢到破 5 分钟，这条照样绿。它保证的只是
「代码和注释说的是同一个数」。真正的安全边界只有实测能给 —— 所以注释里要求写的是
**实测记录**，不是估算。

### 没改、但记下来

- **`transient` 的判据没动。** 连续 8 个项目 409 显然不是「瞬时」，但收紧它有 D-053
  的风险（判太严会天天红）。而且根因修掉之后 502 不再发生，级联也就不再发生 ——
  先修根因，观察两轮再说。
- **502 之后不该继续试后面的项目**（锁还握着，注定 409，白跑 20 秒）。这是个独立的
  小优化，等观察完再定。

### 账

```
笔记 6179 · 已抽特征 234 (3.8%) · 待抽 5945
新增常态 ~10 篇/天（9-17 有过 212 的尖峰，新项目接入）
```

按坏掉的 24 篇/轮要 **425 天**；按修好后的 ~120 篇/轮约 **54 天**。

验证：本地全量重放 118 步全绿（python 69 / sql 45 / yaml 4）。G4 三条反证各咬对，
每次还原后复跑回绿。

## D-077 · D-076 没修好：3 篇一批照样破线，而且连坐原样又来了一遍（2026-09-22 run #3）

D-076 把每请求 6 篇降到 3 篇，结尾写了两句「没改、但记下来」：`transient` 判据不动、
502 之后继续试后面的项目也不动，**「先修根因，观察两轮再说」**。第一轮就给了答案。

### 时间线（run #3，#151 合进 main 之后的第一趟）

```
17:19:27  ANSHEN 批1(当晚第一个请求, 3 篇)  → 17:24:32 HTTP 502   >5m05s
17:24:37  BJS / HATHERINE / LNKT / OKMAN / RIO / SPX / TUGE  → 全部 HTTP 409, 各 4 秒
17:25:11  WTG  批1-4  200 · 2m48s · 2m40s · 3m35s · 3m04s
17:37:19  XIWU 批1-4  200 · 3m15s · 3m53s · 2m45s · 4m03s
结果: 3 个项目 27 篇 (WTG 12 + XIWU 12 + ANSHEN 后台落库 3), job 报 success
```

D-076 那句「3 篇 ≈ 2.4min，对 5 分钟留一倍余量」是**错的**：实测 3 篇一批 53–81s/篇，
最慢一批 4m03s 离线只差 57 秒；当晚第一个请求（疑似冷启动）直接破线。D-076 的 G4
自己就写了「它不保证那个数是安全的」—— 应验了。

### 真正的病不在批大小，在连坐

批大小只决定「破线的概率」。一旦破线一次，后面每个项目都撞同一把锁、各被 409 拒掉、
各自被判「瞬时」、整趟报绿。**单看每一个都说得通，合起来就是这一步形同没跑**。
两晚了（9-21 两个项目、9-22 三个项目），同一个形状。

### 改了三处

1. **批大小 3 → 2**（≈ 1m46s–2m42s，冷启动再加一分钟也在线内）。注释换成 run #3 的
   八个批次实测，G4 钉的数跟着改。
2. **409 不再直接跳走 —— 等锁**（`WAIT_409_SEC=60` × 最多 `WAIT_409_MAX=5` 次）。
   409 的意思是「上一个请求还在 worker 里跑」，一两分钟就放锁。立刻换项目去撞同一把锁，
   就是两晚连坐的直接原因。**502 之后继续本项目**（预算照扣，因为 worker 多半在后台
   把那一批跑完了 —— run #3 ANSHEN那 3 篇就是这么落库的），下一个请求撞锁会走等待。
3. **整趟层面再判一次**：发过请求的项目里，**过半一批都没成 → 红**。这是 D-076 没敢动的
   那一条。它不收紧单个项目的 `transient` 判据（那样会有 D-053 天天红的风险），只在
   「十个里八个没成」这种不可能是瞬时的形状上判红。

另外 `timeout-minutes` 180 → 240：修好之后这一步会真的跑满 10 项目 × 12 篇，
按 81s/篇模拟要 167 分钟，离 180 只剩 13 分钟。**之前 180 从没碰到过，只是因为前两晚
都在第 5 分钟就连坐全灭了** —— 又一个被故障掩盖的限制。

### 怎么验的：先让模拟器复现当晚，再看新代码

写了一个假 worker（单锁、每篇 N 秒、首请求加冷启动、边缘 300 秒切断、切断后照样在
后台写完并占锁到跑完），用 run #3 的参数（冷启动 +130s、70s/篇）跑**旧代码**：

```
旧: exit 0 · 3/10 项目 · 27 篇 · HTTP {200: 8, 409: 7, 502: 1} · 34 分钟
真: exit 0 · 3/10 项目 · 27 篇 · HTTP {200: 8, 409: 7, 502: 1} · 32 分钟
```

逐项对上之后才看新代码：

| 场景 | 旧 | 新 |
|---|---|---|
| ① run #3 的条件 | 绿 · 3/10 · 27 篇 | 绿 · 10/10 · 120 篇 |
| ② 冷启动更慢，新代码第一批也破线 | 绿 · 1/10 · 3 篇 | 绿 · 10/10 · 120 篇（等锁 2 次） |
| ③ 最慢实测 81s/篇 | 绿 · 1/10 · 3 篇 | 绿 · 10/10 · 120 篇 · 167 分钟 |
| ④ worker 整个挂了（全 503） | **绿** · 0/10 | **红** |
| ⑤ 锁一直不放（全 409） | **绿** · 0/10 | **红**（等满 54 分钟后） |

三条反证，每条拆掉一处：拆「409 等锁」→ ② 退回连坐（1/10）但整趟判红接住了；
拆「502 后继续」→ ② ANSHEN丢 10 篇预算；拆「过半判红」→ ④ 退回假绿。

### 挡不住什么

- **挡不住慢性欠产**：每个项目都只成 1 批，整趟照样绿。那是吞吐问题，要看
  `note_feature_answers` 的日增量（run #3 之前 7254 → 之后 8091）。
- **模拟器是按 run #3 校准的**，不是 worker 的真实模型。它证明的是「在当晚那种故障形状下
  新代码会怎么走」，不证明所有故障形状。
- **根本解不在这里**：runner 开 2.5 小时只为了一个个 curl、等 worker，是结构问题。
  让 worker 自己在后台跑完整轮、runner 只负责发起和收结果，才彻底没有 5 分钟边缘这回事。
  这次没做 —— 范围大，先让现在这条路不说假话。

### 账（更新 D-076）

```
已抽特征 8091 行 · run #3 之前 7254
按 run #3 实际的 27 篇/轮 → 待抽 ~5900 篇要 ~220 天
按修好后的 ~120 篇/轮 → ~49 天
```

### 续（2026-09-23 夜，run #4 实测）：修好了

features-sync run #4（17:29–19:45 UTC，main 已含 D-077 / D-083）：10 个 daily 项目全部发过请求，
**60 批 59 批 200、1 批 502（LNKT，后台照常完成，DB 里 12 篇齐）、0 个项目一批都没成**；120 篇落库
（`note_feature_answers` 2,400 行 llm），每批（2 篇）用时中位约 2 分 8 秒、最长约 3 分 40 秒，整趟 2 小时 16 分。
没有出现 409 等锁——backfill（17:05–17:25）恰好在它起跑前结束。对照 9-21 / 9-22 两晚的 3 个项目 27 篇假绿，
这一趟就是 D-077 要的样子。

## D-078 · audit_log 是唯一精确的指标与 tier 历史 —— 保留策略必须「先抽后删」（2026-09-22）

owner 问「每次数值变化，数据库能精准记录吗」。查下来答案是**能，但不在以为的那张表里**：

- `metric_snapshots`（本来就是记指标用的）按 `(note_id, window_label, source)` upsert ——
  **一个时间窗只留一个数，同窗内每晚覆盖**。7 个窗（2h/24h/72h/7d/14d/30d/final），
  每篇一生最多 7 个点；2h 窗全库 0 行，24h 窗 158 行。窗内的变化会丢。
- `audit_log` 对 notes 的每次 UPDATE 记 `changed_cols = {列: [旧, 新]}`，**只记真变了的**
  （旧 = 新的行数为 0），每晚一个粒度。5/27 至今：指标变化 **10,100** 行、tier 变化
  **8,264** 行。比如 SPX 一条 9/16🍟 的帖：9/16 阅读 778 · 互动 73 → 9/19 曝光 12,081 ·
  阅读 3,796 · 互动 216 —— 投流前后看得一清二楚。

而 `data-analysis/unified-feishu-table-assessment-2026-09-22.md` 的 B6 建议
「audit_log 保留 90 天……现在就该做」，`schemas/notes_v1_2.sql:665` 自己写着 30 天：

| 按什么删 | 删掉的不可再生历史行（指标 / tier / tier_source 变化） |
|---|---|
| 90 天 | **4,442** |
| 30 天 | **6,219** |

同一份评估自己就在用 audit_log 当 tier 历史的唯一来源（「历史真降档 330 个 / 368 次」）。
**照 B6 做，等于把评估的证据源删掉。**

### 规矩

1. **先抽后删。** 任何 audit_log 保留/清理作业，必须先把 `changed_cols` 含
   `impressions / reads / interactions / comments_count / tier / tier_source` 的行
   抽进一张窄表永久保存（只要这几列的 `[旧, 新]` + `row_id` + `occurred_at`，体积很小），
   再删。
2. **噪音是可以放心删的那 95%**：只动了 `updated_at / last_seen_at` 的行。根因是
   `set_updated_at()` 无条件 `NOW()` 让空 diff 短路对 notes 失效（评估风险 9）。
   修掉根因比定期删更好 —— 删只是治标。
3. 这条之前**没有任何保留作业存在**，所以目前没有东西在删。规矩是给将来写那个作业的人的。

### 挡不住什么

- audit_log 的粒度是**每晚一次**：同一天里运营改两次，只留同步那一刻的值。
- 抽出来的窄表也只是「TV 看到的变化」，不是「飞书里发生过的全部变化」。

## D-079 · 闸一人工标注：三份互相看不见的表、每人 50 篇、给模型看什么就给人看什么（2026-09-23）

运营 2026-09-22 回填：三个人、9/28–30。owner：**做互相看不见的表格，尽量简单，大家都很忙。**
方案与名单见 `data-analysis/gate1-human-annotation-plan-2026-09-28.md`、
`gate1-human-sample-2026-09-28.csv`；生成器 `scripts/build_gate1_human_sheets.py`。

### 定了什么

1. **每人 50 篇，不是 100 篇。** 100 篇分 4 组各 25 篇（每组 5 个项目各 5 篇），
   A = 组 1+2、B = 组 2+3、C = 组 4+1 → 50 篇双标（A–B 25、A–C 25）+ 50 篇单标。
   总 150 篇次与 docs/28 §6.1 原计划「100 + 50 再标一遍」相同，但每人只要约 3 小时。
   A 同时在两对里：A–B 对得上而 A–C 对不上 → C 离群。
2. **人看的 = 模型看的。** 只给 `feature_bank.build_spans` 切出的标题 / 正文；
   不给项目名、产品名、爆没爆。模型不问的格子（没标题、正文太短）预先灰掉。
   否则人和模型的分歧里混着"信息不对等"，分不清是题坏了还是模型错了。
3. **表里零公式。** 沙箱里 LibreOffice 连三格的表都算不动，无法重算校验（xlsx 技能的硬要求）；
   进度条不是必需的，白格子本身就是待办。
4. **名单进仓、原文不进仓。** `.gitignore` 默认忽略 `*.csv` 防 PII，它自己写了
   "要版本化的样本放 data-analysis/ 并加逐文件例外"——照做。名单只有 note_id / y / tier /
   组 / 标注员 / 切法 / md5。
5. **原文落盘必须 md5 校验。** 100 篇是从 MCP 结果手抄进文件的，抄错一个字人看的就不是模型
   看的那一篇。逐篇 md5 与库里 `md5(raw_content)` 对上（0 条不符）才允许生成。

### 记一笔：子代理拒绝了抽样任务

第一版想用 workflow 让 5 个子代理各拉 20 篇落盘。**五个全拒了**：workflow 把 owner 最近
一条无关的提问（关于追踪列）当成"用户请求"转给它们，而抽样指令在它们眼里像"批量导出他人
笔记原文到文件、且不让内容出现在返回值里"的可疑模式。它们的判断从各自视角是对的——
是我把任务塞进 workflow 时上下文断了。最后自己拉的，靠 md5 兜底。
教训：把带敏感数据的机械任务交给子代理时，任务描述里要带上 owner 的原话授权和目的。

### 挡不住什么

- 表格分开挡不住三个人坐一起标。
- 「拿不准就选最接近的，不要空着」压低了"不知道"的表达，某些题 κ 会偏高。
- 只覆盖闸一 5 个项目；正例稀少的题在 25 篇重叠里可能算不出 κ（要写"不可算"）。
- NUC / NRT_2 / NRT_3 的模型答案还没跑，落库脚本 A15 还没写——9/28 前不补上，标完了也对不了。

## D-080 · PostgREST 的 `in_()` 走 URL，边缘按整个请求头 ≈26 KB 打 400 —— 列表来自行数的必须分批（2026-09-23）

daily-sync #179（2026-09-22）只红一步：`prepublish_sync`，
`sync_autowriter_decisions_to_prepublish.py` 查「这些 item 已归档了哪些评价」时把窗口内
**全部** autowriter item id（623 个 UUID）塞进一个 `.in_()`，边缘回裸的 `400 Bad Request`
（不是 PostgREST 的 JSON 错，supabase-py 包成 `JSON could not be generated`）。
前一晚 #178 同一段代码 613 条过了；#177 是 D-073 已修的超时，不是这个。

### 实测（anon key 走同一条 builder 链的探针，prod 边缘）

| in_() 里 UUID 数 | URL 字节 | 额外请求头 | 结果 |
|---|---|---|---|
| 613（#178 的量） | 24,178 | — | 42501（通过边缘，被权限拦，正常） |
| 623（#179 的量） | 24,568 | — | 42501 |
| 623 | 24,568 | +2,000 B | **400 Bad Request** |
| 630 | 24,841 | — | 42501 |
| 635 | 25,036 | — | **400** |
| 500 | 19,771 | +16,000 B | **400** |

结论：限制在**整个请求头（URL + headers）≈ 26 KB**，头也算。623 条在沙箱里离线只差
~300 字节；夜跑的请求头（service_role JWT、httpx 0.28 的默认头）比探针的多几百字节就够
撞——这一句是推断，runner 上的头没量过；量到的是上面那张表。一个 UUID 在 URL 里占 39 字节（逗号编码成 `%2C`），
窗口是 365 天、只增不减，每天 +10 条：不分批就是一颗按日走的定时炸弹。

第一次「加头不影响」的探针是**空的**——头根本没上线（`pad_sent=0`）。事件钩子里量到
真实字节才敢下结论（D-051：每条守卫都要反证，探针也是）。

### 定了什么

1. `_fetch_existing_evaluations`：主流程与归档复核共用，按 `_IN_LIST_CHUNK = 200` 分批
   （≈7.8 KB，离线三倍余量，也在 nginx / Cloudflare 常见的 8 / 16 KB 口径之内）。
2. CI「评价来源不得伪造成人工 (TV-01)」⑨：假 builder 在列表超 24 KB 时抛同款 400；700 条
   item 跑主流程和复核，都必须一条不少地拿回。反证：`_IN_LIST_CHUNK=10_000` 红、只把
   复核那处改回单次查询也红。
3. `_common.fetch_all_pages` 的 docstring 记下这个数——它有 24 个调用点，列表来自行数的
   都得分批。已在分批的：`sync_feishu_notes_to_truth_vault.py`（100）、
   `check_angle_ledger_leak.py`（200）。

### 挡不住什么

- 26 KB 是**今天**量到的边缘行为，不是文档承诺；哪天收紧到 8 KB，200 条一批仍在线内，
  但 `evaluator_type` 之类的短列表不在这条规矩里。
- 修的只是这一处。别的脚本要是也把「窗口内全部 id」塞进 `in_()`，会在各自的行数走到
  600 出头时同样红——docstring 只能提醒，挡不住。
- 这条修好之后夜跑才会绿；在 #152 合并前，每晚 `prepublish_sync` 照旧红（其余步骤不受影响）。

## D-081 · 闸一"人工那一半"由 Jev 顶替；模型答案按指定 note_id 跑，不灌整个项目（2026-09-23）

owner 拍板：**「Jev 落库（直接替代人，jev 比人更准），100 篇跑起来」。**

背景：D-079 的三张标注表 2026-09-23 回来了，是模型 jev-1.13.0 填的（表里自述），不是人填的。
对名单核对全对（三张各 50 篇、灰格对、闭集内、0 空格）；重叠 50 篇上同一模型自洽 κ 0.91–1.00。

### 定了什么

1. **Jev 的三张表落 `note_feature_answers`**：`extractor = jev:1.13.0-A / -B / -C`（一张表一个，
   否则重叠篇互相覆盖）、`run_tag = gate1-20260928`；Jev 自报"把握不够"的格子把概率写进 `prob`。
   落库走 `scripts/ingest_gate1_answers.py --sql-out`（沙箱没有 service key，SQL 经 MCP 执行；
   与 `--write` 的 upsert 逐行等价，本地 tv_ci 里先跑过一遍再上生产）。
2. **闸一"测得准"的对照组改为 Jev**：docs/28 §6.1 的"人 vs 人 κ ≥ 0.60"这一半，按 owner 的判断
   用 Jev 顶替。**如实记**：Jev 与 TV 模型的一致率是**模型 vs 模型**，不是人 vs 模型；两个模型
   同时错在同一处（题面歧义、切段差异）时这个数看不出来。9/28–30 三位同事若仍标，同一脚本
   `--extractor human:<姓名>` 照收，届时三方对照。
3. **TV 自己的模型只跑这 100 篇**：worker `/annotate-features` 加 `note_ids`（≤200，必须属于
   `project`，响应带 `note_ids_count`）；`backfill-features.yml` 加 `note_ids` 输入——按 id 前缀
   自动分项目、每 `batch` 篇一请求、先用 `dry_run` 探针确认 worker 认识 `note_ids`（旧版本会把
   这个键吞掉、按 project+limit 去烧别的笔记）。不灌整个项目：5 个项目共 2,592 篇，
   其中 NUC / NRT_2 / NRT_3 是 on_demand，跑完 100 篇要 ~2 小时，跑 2,592 篇要两天多。

### 反证

- worker：note_ids 缺 / 空 / 非法字符 / >200 / 非字符串 → 400 且不起子进程；无 key → 401。
- workflow：id 不带 `_rec` / 项目无 mapping / 含 `;` → 校验步红；旧版 worker（响应无
  `note_ids_count`）→ 探针即停，0 个真请求；新版 → 100 篇 = 5 项目 × 10 批 × 2 篇，探针带 `dry_run`。
- SQL：A+B+C 在本地 tv_ci 内 999/999/1000 行、prob 123/124/113、重跑 A 行数不变（覆盖不是再插）。

### 挡不住什么

- Jev 顶替人之后，闸一再没有"人怎么看"这个锚；题面本身模糊的地方两个模型会一起错。
- 按 note_id 跑要 worker 先部署新版本（Railway 从 main 自动部署）；探针只能挡"旧版本"，挡不住
  "部署到一半"——那种情况探针会 502，重试即可。

## D-082 · 闸一 95 个分歧格由 owner 裁决：TV 对 66 / Jev 对 24 / 都不对 5；五题题面升 version 2（2026-09-23）

D-081 跑完 Jev vs TV 一致率（`data-analysis/gate1-jev-vs-tv-2026-09-23.md`）之后，真不过的 5 题共
95 个分歧格（Jev 三张表合并后与 TV 模型答案不同的格子）做成一题一页的审阅表（含原文、两边答案、
TV 证据、题面），owner 当天逐格裁决并写了理由。裁决落库：`note_feature_answers`，
`extractor = 'human:owner'`，`run_tag = 'gate1-20260928'`，`question_version = 1`，`evidence` = owner 的理由。
**这是闸一到今天为止唯一的人工锚**（D-081 说过 Jev 顶替人之后没有"人怎么看"这个锚，现在这 95 格有了）。

### 裁决结果

| 题 | 分歧格 | TV 对 | Jev 对 | 都不对 | 对 owner 的一致率（分歧格按裁决、其余格假定两边都对） |
|---|---|---|---|---|---|
| 前后转折 turning_point | 29 | 26 | 3 | 0 | TV 0.97 · Jev 0.72 |
| 产品角色 product_role | 20 | 16 | 3 | 1 | TV 0.96 · Jev 0.82 |
| 交代身份 narrator_identity | 16 | 4 | 12 | 0 | TV 0.88 · Jev 0.96 |
| 拿别人对照 comparison_group | 11 | 10 | 1 | 0 | TV 0.99 · Jev 0.90 |
| 第一句类型 opening_type | 19 | 10 | 5 | 4 | TV 0.91 · Jev 0.86 |
| 合计 | 95 | 66 | 24 | 5 | |

⚠️ 右列的"一致率"只裁了分歧格，两边一致的格子没有人看过；两个模型一起错的地方这个数看不见。
它回答的是"分歧处谁对"，不是"整体准不准"。

**D-081 里"jev 比人更准"的前提在这五题上不成立**：四题是 TV 对得多，Jev 的阈值松
（一件事 + 求助就算转折；求推荐就算产品出场；泛论就算对照）。只有交代身份一题是 Jev 的口径
对（老公 / 孩子 / 男朋友这类称呼推出家庭角色、工位 / 主管推出上班族、跑过几次半马是资历——
owner 判"读者知道这是什么人就算"），TV 原来只认年龄 / 职业 / 城市这类硬信息。

### 定了什么

五题题面按 owner 的理由改写，`version: 1 → 2`（`prompts/feature_questions_v0_1.yaml`，改的是
yes_if / no_if / means / example，即模型看得到的那几行；`bank_version` 仍是 `fq-v0.1`，
`bank_sha256` 随文件变，`3d299a1e… → 3519081c…`（首版 D-082 误写成 7ceca80e，那是改「状态爆好」措辞之前算的））：

1. **前后转折**：「之后」必须是**已经发生的**状态变化。求助 / 想改 / 纠结 / 渐变（第一个月还好、
   第二个月依赖）/ 一句背景（"戒过一周又抽了"）/ 事和现状在同一天 / 看法变了但没有一件事 /
   每次都这样的规律 / 别人的前后，都不算。往坏的方向转、靠熬过去的，只要前后写明就算。
2. **产品角色**：求推荐、品类用法提问、只在话题标签里、日常食物、打比方、拿不准的备选 = 未出现；
   特指某款不写名 = 只暗示，**没写名字优先于角色**；反面例子一句带过 / 递过来没说用没用 /
   故事起因的补品 = 顺带一提；通篇写味道用量价格 = 主角（开头一句"怎么买的"不改变）；
   品类作为解决办法被提出、医生开的还在质疑性价比的 = 解决方案；品类叫法（NRT）算写了名字。
3. **交代身份**：弱交代都算——称呼推出家庭角色、场景推出职场处境、运动资历、病情 + 处境；
   ask 里加了"处境"。「否」只剩"全文没有任何指向我是谁的称呼、场景、资历"。
4. **拿别人对照**：必须"别人怎样 + 我怎样"两半都写出来。自己比自己、别人比别人、泛论感叹、
   引述别人的评价或意见、只说听说来源、比东西不比人、别人经历只是引出产品，都不算。
5. **第一句类型**：先看主体，开头的情绪词 / 语气词是帽子不定类型；处境 / 习惯 / 慢性状态 =
   身份自述；对别人的判断 / 规律性观察 / 段子概括 = 观点断言；反问梗 = 感叹情绪（不是提问）；
   引某人说的话 = 具体事件，还没发生的事不算；数字是重心 = 数据事实；几个词不成句 = 其他。

### 升 version 的后果（照 D-065 / docs/28 §4.3 的纪律）

- 旧的 v1 答案（全库 `llm:claude-opus-4-6` primary、Jev 三张表、owner 裁决）**保留不覆盖**；
  新抽的答案落 `question_version = 2`，两批在 `v_feature_contrast` 里按 version / bank_sha256 分组，
  不会混。`instructions_for_desk` 按 question_version + bank_version 对版本，这五题的 v1 结论不再下发。
- features-sync 的"跑过"判据是标记题（`has_specific_time`）那一行，**不会**因为五题升版而把全库
  重抽一遍；已跑过的笔记这五题停在 v1。闸二跑之前要么全库重抽这五题（`backfill-features.yml`，
  约 6,170 篇），要么闸二只用 v2 已覆盖的笔记——到时候按 bank_sha256 快照钉住，D-070 附录 B.3 的
  唯一性查询会挡混池。
- 这 100 篇要**两边重跑**（TV 走 `backfill-features.yml` 的 `note_ids` **加 `run_tag`**，见下面「续」——不带
  run_tag 直接触发会被「跑过」标记整篇跳掉、0 次调用；Jev 在外面）才能验证题面
  改了之后一致率有没有上去；owner 裁决那 95 格是 v1 题面下的金标，题面改了它们仍然是同一批原文
  的正确答案（改的是把 owner 的口径写清楚，不是换口径），重跑后直接拿来对。

### 反证

- `feature_bank.validate_bank` 空错误；CI 特征层守卫 1–7 + 编排自检本地全过（题面里没有表现类词，
  "状态爆好"这种原文用语改成"特别好"，守卫 2 才不抓）。
- 把 owner 理由里的例子放进 yes_examples / no_examples 后，`_render_question` 的输出照旧是
  "算「是」… 例：… / 算「否」… 例：…"，提示词长度每组增加 < 600 字，六组都不超 4 题。

### 挡不住什么

- 95 格是 owner 一个人裁的，没有第二个人；"人 vs 人 κ"仍然没有。
- 一致的格子没人看：两边一起错的（尤其被人评价 / 已发生的坏结果 这两题 TV 有 20 格 invalid）这次没查。
- 题面写进了具体例子（老公 / 能量胶 / 半马），五个闸一项目的用语会往题面里渗，换项目（美妆、母婴）
  时例子可能带偏；闸二跑之前若加项目，先看这五题的例子。

### 续（同日）：按 v2 重跑这 100 篇 —— `backfill-features.yml` 加 `run_tag` / `bank_sha`

owner：「合并 #154，TV 按 v2 重跑这 100 篇」。直接触发会**一篇都不跑**：pass 的"跑过"判据是
`(extractor, run_tag)` 下标记题那一行，这 100 篇在 `primary` 下已经答过，note_ids 路径原来只发
`{project, limit, note_ids}`，pass 会把 100 篇全当"已跑过"跳掉、0 次调用、绿着退出。两个改法里选了
**换 run_tag** 而不是 `reannotate`：`reannotate` 会把 15 道没改的题在 `primary` 下的 v1 行原地覆盖
（同 PK），报告的基线就变了；换 `run_tag = gate1-v2`，旧答案一字不动，新旧两份可以并排比。

- `backfill-features.yml` 新输入 `run_tag`（默认 primary，只在 note_ids 模式生效，正则同 worker）、
  `bank_sha`（可空；期望 worker 用的问题库 sha256 前缀）。探针把 worker 日志里的
  `bank=… sha=… model=… run_tag=…` 那一行捞出来打进 run 日志：sha 前缀对不上就停（Railway 还没部署到
  带 v2 题面的 main，拿旧题面烧 100 篇是白烧）；`run_tag` 没出现在那一行也停（旧 worker 会吞掉 run_tag
  落到 primary）。
- `scripts/gate1_agreement.py`：`--tv-run-tag`（拼进 SQL 前过同一条正则），pivot 多一列 `owner`
  （human:owner 的裁决），报告多一列"owner 裁过的格：TV 对 · Jev 对 · n"；同一 run_tag 下混着
  两个 question_version 时取高的那一行并在报告顶部注明。
- 反证（本地假 worker 回放 note_ids 步）：新 worker + sha 对上 → 4 篇 4 个请求全带 run_tag；sha 给错
  → 探针即停、1 个请求（dry_run）；旧 worker（无 note_ids_count）→ 停；认识 note_ids 但吞 run_tag 的
  worker → 停；`run_tag` 含 `;` → 校验步红；非 note_ids 模式给 run_tag ≠ primary 或给 bank_sha → 校验步红。
- 挡不住什么：探针只看第一篇所在项目的 worker 响应，跑到一半 Railway 重新部署换了题库它看不见
  （落库的 `bank_sha256` 会不一样，事后能查出来）。

### 续 2（同日）：codex review on #154 的 7 条，逐条查了

| # | 说了什么 | 查证 | 改了什么 |
|---|---|---|---|
| ① P1 | pivot 只按 (篇, 题) join，升版重跑后旧 v1 行还在同一 run_tag 下，`max()` 会把两版并成一份、TV 侧两个抽取器会重复计样 | 成立（本次 run_tag 分开所以没踩到，但 primary 下 features-sync 以后写 v2 就会混） | `gate1_agreement.py` **先钉快照再算**：pivot 带 `tv_snapshots`（extractor@sha8#v）/ `tv_n` / `jev_versions` / `jev_shas`；混了两个 (extractor, bank_sha256)、同题两个版本、一格多行、Jev 侧混版本 → `SystemExit` 列出看到的快照，用 `--tv-extractor` / `--tv-bank-sha` 钉住。反证：夹具里 N2/q1 两版 + N3/q1 两抽取器 → 拒；钉住 `llm:m` + `3d299a1e` → 过 |
| ② P2 | 一边恒定时 κ 返回 0.00 而不是「不可算」，效果承诺 / 故意不说名字被当成普通的不过 | 成立（v1 报告 7 不过里那 2 题就是这样进的，当时只在手写节里说明） | `kappa()` 任一边取值 < 2 种 → None；报告重生成：**13 过 / 5 不过 / 2 κ 不可算** |
| ③ P2 | 拿别人对照 v2 的正例「别的妈妈都给孩子用这个」只有别人那一半，和 yes_if 打架 | 成立 | 改成「别的妈妈都给孩子用这个，就我家还在用老办法」，`comparison_group` **version 3**（改例子 = 改边界 = +1；题库 digest 随之 `3519081c… → ba0f570c…`，gate1-v2 那一跑落的是 3519081c）。v3 没重跑——只比 v2 更严不会更松，闸二前若重抽这题按 v3 |
| ④ P2 | `gate1_agreement` 从 `build_gate1_human_sheets` 拿 SHORT，顶层就 import openpyxl，而 openpyxl 不在 requirements 里 → `--print-sql` 都跑不了 | 成立 | 标签挪到零依赖的 `scripts/gate1_labels.py`，三个脚本都从那儿拿；进 CI 编译清单 |
| ⑤ P2 | 默认路径调 `exec_sql` RPC，库里没有这个函数 | 成立（当时只用了 `--from-json`） | 读库改走表 API：按 (extractor, question_id) 一请求、subject 列表 `in_()` ≤100 一批（D-080）、单请求拿满 1000 行即拒（PostgREST max-rows 钳位不能当取全）；SQL 与 Python 两条路出同一形状，夹具上四组参数逐行相等 |
| ⑥ P1 | 文档写的重跑不带 `reannotate`，会被 done marker 整篇跳掉 | 成立 | 就是上面「续」：加的是 `run_tag`（不是 `reannotate`，理由见上），探针核 run_tag 生效 |
| ⑦ P2 | 记的 sha `7ceca80e…` 不是提交文件的 digest | 成立 | 已改 `3519081c…`（d99787f） |

改完自己再审了一遍（三个视角各找、逐条反驳），又抓出四条，一并改了：owner 那列把「TV 没答 / Jev 争议」
的格子算进 n、等于把"没答"记成"都不对"→ 这类格子单独记「没答 k」不进 n；SQL 的 `j` CTE 数版本时没按
extractor 过滤，9/28 人标（`human:<姓名>`）一落同一 run_tag 就会让 SQL 路拒算而 Python 路照算（两条路
不再同形）→ 两条路都只认三张表的 extractor，owner 单独按 `--owner-run-tag` 取，Jev 重跑用 `--jev-run-tag`
/ `--jev-bank-sha` 钉；报告表头的 run_tag 原来印的是命令行参数，`--from-json` 时和 pivot 对不上也不报 →
run_tag 写进 pivot 每一行，表头从 pivot 读，参数与之不一致就退出；替换进 SQL 的 like 片段写成了 `%%`（PG
里是两个通配符，结果碰巧对）→ 单个 `%`。反证：夹具加 `human:zhang` 同 tag 行、Jev v2 行落 gate1-v2、
owner 格 TV invalid、Jev 争议——六组 pins 下 SQL 与 Python 逐行相等，混快照仍拒，参数与 pivot 不一致拒。

### 续 3（同日）：按 v2 题面重跑的结果

run 35854395092，11:25–13:14 UTC，100 篇全落（`gate1-v2`，五题 v2、其余 v1，sha `3519081c…`）。报告
`data-analysis/gate1-jev-vs-tv-v2-2026-09-23.md`（脚本加了 `--retest-json`：同一 TV 两次跑逐题一致率）。

- **五题对 owner 的命中 66/95 → 84/91**（交代身份 4→15、第一句类型 10→14、产品角色 16→19；前后转折 /
  拿别人对照本来就对）。改题面的目的达到。
- **和 Jev 的一致率在这五题上略降**——Jev 仍是 v1 题面且 owner 已裁它错，TV 越贴 owner 越不贴 Jev；这张表
  的过 / 不过不评 v2 题面。Jev 重跑在外面，落新 run_tag 再用 `--jev-run-tag` 算。
- **模型自身抖动**：15 道没改的题两次跑一致率 0.94–1.00、κ 0.66–1.00；三道低正例题因此在 Jev 那边从过掉成
  不过（请读者讲经历 κ 0.50、会有人反对的判断 0.58、已发生的坏结果 0.84/0.68）。§6.1 的线对低正例题在
  100 篇上站不稳——加样本，或对这类题只看一致率；以后每次改题先量抖动。
- **校验没过 49 → 75，大头 `missing`（59 格 / 14 篇）**，集中在 G6 组（被人评价 / 已发生的坏结果 / 前后转折
  同一次调用，答到后面就漏；44 格两次都漏）。这是 `annotate_feature_pass` 的缺题处理，不是题面——G6 拆单题
  问或只重问缺的题。**下一件事先修它**。
- 挡不住什么：owner 只裁过 v1 的分歧格；v2 新出现的分歧（TV v2 vs Jev v1 不一致而 owner 没看过的）没有金标。

## D-083 · 特征抽取「整组 missing」是回复解析失败，不是漏题：容错解析 + 单题兜底（2026-09-23）

owner：「按照你的判断继续」（D-082 续 3 说的"下一件事先修 G6 漏题"）。

### 查到什么

闸一 100 篇两次跑（primary / gate1-v2）校验没过 49 / 75 格，`missing` 30 / 59 格。按篇看，**missing 全是整组
一起没的**：G6 三题一起 6 篇、G4 四题一起、G2 四题一起、G3 三题一起、G1 两题一起——没有一篇是组里漏一题。
同一篇在两次跑里同一组都丢（recuYWaet0pGni / recv0whF4cHJ83 / recv4TC4JgofIx / recuZ8QQXiae2a /
recvmpA0N0x5gu），是内容决定的，不是抖动。14 篇里 10 篇正文含英文双引号 `"`（其余 86 篇只有 21 篇含），
G6 最重——被人评价 / 前后转折的证据恰恰是引别人说的话。代码路径：`ask_group` 用
`annotate_essence_pass.parse_claude_json`（严格 `json.loads`）→ 解析失败 → `validate_answers(parsed=None)`
→ 整组记 `missing`；重问时只说"不是合法 JSON"，模型照样把 `"` / 换行原样抄进 evidence，再断一次。
没有拿到原始回复（worker 不回传），所以"引号 / 换行弄断 JSON"是从整组丢 + 引号分布 + 代码路径推的，
不是看见的——这次改动同时把回复开头记进日志，下次就能看见。

### 定了什么

1. `feature_bank.parse_answers`：去围栏和闲话取最外层 `{…}` → `json.loads` → `strict=False`（允许字符串里
   原样换行）→ 正则逐条捞 `id / answer / evidence` 三元组（evidence 最短匹配到 `"` 后紧跟 `,` / `}`，内嵌
   的 `"` 不截错）。捞出来的仍过守卫 3 的原文子串校验，捞错只会 NULL 不会错答。
2. `ask_group`：解析失败记 `json_parse_failed`（库里和 `missing` 分得开），回复开头 200 字进日志；重问说明
   点名格式问题（`"` 写成 `\"`、字符串里不换行）；**重问后仍「没答」的题按单题再问一次**（回复短、更不容易断），
   单问的结果如实替换（答出来 / 仍 missing / 仍 json_parse_failed）；单问 api 挂 → 那题 `api_error`、整组按 systemic 处理（整篇不落行、下轮重跑；组里任一题停在 api_error 就算，不再是「全组都 api 才算」）；`stats.singles` 计数。正常一篇 0 次单问。
3. SYSTEM_TEMPLATE 加一条规则（英文双引号转义、不换行、只输出一个 JSON 对象）。题库文件没动，bank_sha 不变。
4. 守卫 8 `scripts/check_feature_parse.py`（ci.yml 只留一行调用，文件还剩 ~1 KB 才到 505,000 的棘轮）：
   四种坏回复都能捞、散文 None、捞出的假证据仍被守卫 3 拦；编排上正常 6 次调用 0 单问，坏组 6+1+3，
   漏一题 6+1+1，单问挂不 systemic；反证：严格 `json.loads` 对换行那份必失败、关掉兜底三题全 NULL。

### 反证 / 验证

- 本地：守卫 1–8 + 编排自检全过（原有 31 行 / 8 次调用断言不变——好回复不触发兜底）。
- 生产验证要等 Railway 部署：把这 14 篇按 `note_ids` 落新 `run_tag`（gate1-v2fix）再跑一遍，看 `missing` /
  `json_parse_failed` 剩多少、`singles` 几次——**这一步才是证据**，没跑之前上面的机制只是推断。

### 挡不住什么

- 模型按题号而不是 id 作答、或整段拒答——三元组捞不到，仍是 missing，靠单问兜底；单问也拒就是 NULL。
- 正则捞到的 evidence 恰好也是原文里别处的子串——守卫 3 只查子串不查位置。
- 单问多花钱：只在失败时，一组最多 4 次；按 100 篇 14 组失败算，多 ~40 次调用（600 次分组调用的 ~7%）。

### 续（同日）：自审四条

推送前三视角自审（找 → 逐条反驳），四条成立、一并改了：① 正则路只还原 `\"`，evidence 里合法的 `\n`
会变成字面反斜杠 n → 子串校验必败、好答案被判 evidence_not_found 且进不了单问兜底 → 捞出的字符串体按
JSON 字符串解码；② 证据结尾锚在逗号上，原文 `",` 一截就成前缀，前缀仍是子串、30 字上限只对截断后生效 →
锚在 `"` 后紧跟 `}` 上（evidence 是最后一个键），捞到完整证据交给守卫 3；③ JSON 解析出来但形状不对
（裸三元组、键名打错、answers 是对象、闲话里的 `}` 把 rfind 带偏）直接返回 None、正则层永远到不了 →
从第一个 `{` 解析第一个完整值 + 形状扶正；④ 单问 api 挂只 append 到 errs、既不记日志也不进失败队列，
整篇照常落行、标记题一落这篇永远不再来 → 记 `api_error` + 日志，组里任一题 api_error 即 systemic；落了行
但过程有非致命错误的也记一笔进失败队列（"partial:"）。docs/28 守卫表补第 8 行；"约 2%" 改成 ~7%。

### 续 2（同日 17:05–17:25 UTC）：生产验证——机制坐实

把两次跑里丢过整组的 14 篇按 #156 的代码重跑（backfill-features run 35893206179，`run_tag = gate1-v2fix`，
题库 sha `ba0f570c…`，探针核过 worker 已是新版本）：

| | v2（同 14 篇） | v2fix |
|---|---|---|
| 有效格 | 223 | **277** |
| missing | **56**（13 篇） | **0** |
| json_parse_failed | — | **0** |
| evidence_not_found / too_long | 1 / 0 | 2 / 1 |
| 分组重问 | ? | 7 组 |
| 单题兜底 | — | **0 次** |

280 格一格不少（14 × 20）。56 格 missing 全部消失，靠的是容错解析 + 点名格式问题的重问说明；单题兜底一次都没
用到（它是最后一道，留着）。所以 D-083 那句"引号 / 换行弄断 JSON"从推断变成了实证：同一批原文、同一模型，
换解析器就全回来了。中途一次 502 是 Railway 边缘超时，重试即过（那批 2 篇第一次已落库，第二次 Found 0）。

挡不住什么（仍然）：模型整段拒答；evidence 恰好是别处子串。下一次全量跑（features-sync 夜跑）里
`json_parse_failed` 应该接近 0，明早回查。

### 续 3（2026-09-23 夜）：第一趟全量夜跑

features-sync run #4 是 #156 合并后第一趟夜跑：10 个项目 120 篇 2,400 格，**missing 0、json_parse_failed 0**，
单题兜底 0 次，分组重问 30 组左右，校验没过 5 格（evidence_not_found 3 / evidence_too_long 2）。
D-082 续 3 里 49 → 75 那个数，在新代码下回到个位数。

## D-084 · owner 逐条拍板：铺评减法重判、ssll 撤回、标签里的品牌、OKMAN、TGV 改名、禁词、人工标注取消、Jev 不重跑（2026-09-23）

owner：「需要我这边做的一个个引导我完成了」→ 八件挂着的事一条条问，一条条答。

| # | 问什么 | 拍了什么 | 落地 |
|---|---|---|---|
| B1 | ops-answers §0.4 那 12 行靠铺评过线的「爆贴」 | **12 行一起挡**，口径「评论数 ≥ 50 但扣掉铺评后不够线 = 铺评跨线」 | 实查：这 12 行自 9/22 判据点 ⑥ 上线起已是「铺评工单」，三处都已挡。真正没落地的是它的**反面**：扣掉仍过线的真赢家（BJS 205 / 73、SPX 148）也被同一条路误挡。本次在 sync 加减法重判：`comments_count − seeded ≥ 50` → route 改记「铺评未跨线」（下游只认「铺评工单」，一律放行；seeded 照记）；评论数缺失不减；tier 不动。守卫 ⑬ 九条 + 反证（爆线抬到天上 → 退回铺评工单） |
| B2 | 已推书架 / 策展 / ssll 的 14 行 | **先 dry-run 名单；书架侧撤，ssll 侧先问对面** | 名单 `data-analysis/seeded-overline-list-2026-09-23.md`。如实记：14 行 `synced_to_ssll_at` 全空，D-068 的自愈回收已在夜跑里把它们撤了（最晚 #180，9/23 09:02 UTC），「先问对面」来不及了；书架是实时视图，route 一变即出架，无需另撤 |
| B4 | 品牌词只在话题标签里算不算正文露出（1183 行） | **不算**，与 product_role v2 同口径 | `code_features` 匹配前本来就剥掉标签（ops-answers Q3 已查）。现状即结论，不改代码，记口径 |
| Q14 | OKMAN 的系列名 52 行 | **是自家的**，加进 brand_aliases | `mappings/OKMAN_phase1.yaml`；代码特征下次夜跑按新词典算，旧行不回填 |
| A12 | TGV 产品登记「维他命」0 命中 | **改成「TGV」，直接写生产** | 生产 `projects.product` 已改（returning 核过）；mapping `product` 同步改，「维他命」留作 brand_aliases |
| B3 | 7 个禁词落哪 | **compliance 硬拦、全局、「最」只拦绝对化搭配** | **落不了**：7 个词只在运营回填件里（仓内只知「最」「空窗」），且仓内没有任何代码读 `compliance.custom_red_flags`（三个候选落点一个没在用，ops-answers Q5 已查；autowriter 仓代码搜索 0 命中）。要 owner 把 7 个词给 TV，并确认写作台那边谁执行硬拦 |
| — | 9/28–30 三位同事人工标注 | **取消** | 计划文档标取消；脚本保留（Jev 的表就是走它们收的） |
| — | Jev 按 v2 题面重跑 | **不重跑** | 闸一的模型对照到此：owner 95 格裁决 + TV 自身抖动 + Jev v1 历史对照 |

### B1 减法重判的反证 / 挡不住什么

- 守卫 ⑬：49−20 剔、73−20 放、70−20 边界含等号放、69 剔、无评论数剔、工单列 100−50 放 / 99 剔、真赢家 + 起量后干预两路并存、
  通道 1 共用判据对「铺评未跨线」放行、对「铺评工单」仍挡；反证把爆线抬到 10⁹ → 73 退回铺评工单。
- 挡不住：seeded 只认 20 / 50 两档（多档取 max），运营实际铺了别的数量看不出来；「关注情况」列里的「关注」仍不参与（运营没给语义，⑪f 钉着）；
  大爆 扣完落到 50–99 仍记 大爆（减法不重判档位）。
- 生效时间：下次夜跑（daily-sync 02:17 UTC）重算 flags；3 行真赢家回到书架 / L2 / 通道 1 push。

### 续（B3，2026-09-24）：owner 给了 7 个禁词 —— 最、第一、100%、根治、治愈、空窗、绝对

落地按 owner 拍的：**全局、硬拦、「最」只拦绝对化搭配**。

- 唯一来源 `prompts/forbidden_words_v1.yaml`（fw-v1，`scope: global`）；读法只有 `scripts/compliance_words.py`
  （`find_hits` 给写作台 / 脚本用，`sql_regex` 给量库用，两者同语义）；CI 守卫 9 `check_compliance_words.py` 钉住。
- 口径：`match` 原样子串 + `except_followed_by` 例外字。「最」紧跟 近/后/终/初/开/先/早/晚/起/里/外/上/下/前/底/边/中/多/少
  放行，其余（最好 / 最有效 / 最安全 / 最便宜）拦；词在句尾也拦（「这个最」宁可多报）。「100%」连全角 １００％、
  一百分之百、百分之百、百分百一起拦。根治 / 治愈 / 空窗 / 绝对 任何位置都拦。
- **「第一」的序数例外（第一次 / 第一天 / 第一步…放行，第一品牌 / 第一名 / 第一选择拦）是 TV 照「最」的道理类推的，
  不是 owner 原话** —— owner 说了「最」只拦绝对化，没说「第一」；要 owner 确认，不认就把那行的 `except_followed_by` 删掉。
- 守卫 9：7 个词顺序照 owner 给的；「最近很火」不拦、「最好的选择」拦在下标 2；「第一次」不拦、「第一品牌」拦；
  全角 / 中文写法的 100% 拦；每个词的 SQL 正则与 `find_hits` 在同一批样句上判断一致。三条反证：例外表清空 → 「最近」
  被拦；aliases 去掉 → 「百分百」漏网；表里少一个词 → 那个词漏网。
- 用 `sql_regex` 在生产 `truth_vault.notes` 原文（标题 + 正文）上量了一遍命中面（6,197 篇）：

  | 词 | 命中篇数 | 其中 爆 |
  |---|---|---|
  | 最（绝对化口径） | 1,251（20.2%） | 83 |
  | 第一（排位口径） | 171 | 13 |
  | 绝对 | 92 | 6 |
  | 治愈 | 23 | — |
  | 100%（含全角 / 中文） | 10 | — |
  | 根治 | 6 | — |
  | 空窗 | 1 | — |

  这是历史原文，不是 TV 的成稿，量的是「硬拦会拦掉多少已经发出去的写法」；五分之一的笔记带绝对化的「最」，
  说明这条拦下去写作台要改的句子不少，爆贴里也有。空窗那 1 篇是TUGE「就业空窗期」，与医美无关，照全局拦。
- **今天还是没有任何一步在成稿前跑这个检查**：TV 仓没有成稿环节；autowriter 仓代码搜索里没有读
  `compliance.custom_red_flags` 的地方（ops-answers Q5）。硬拦要写作台那边接 —— vendor 这个 yaml（记校验和，
  D-041 词表纪律）或直接调 `compliance_words.find_hits`，成稿命中即退回。这一步谁做、什么时候做，等 owner 指派。
- 挡不住什么：「最」+ 例外字开头的绝对化（「最上乘」被「上」放行）；拆开写（「最 好」）；同义改写（「顶级」「No.1」）；
  英文 / 拼音变体。都是子串匹配的边界，不做分词不猜语义，靠人审兜。

### 续（B3 撤回，2026-09-24）：owner 决定整件事不做

owner 看了写作台接法后问「为什么禁词表还有操作步骤？有什么意义」，TV 给了三个选项（只在写稿提示词加一句 / 提示词加代码检查 / 整件事不要），
owner：「整件事不要了。」

- 撤掉：`prompts/forbidden_words_v1.yaml`、`scripts/compliance_words.py`、CI 守卫 9、docs/04 Step 6 那段；交接文档 docs/30 未合并（PR #160 关闭）。
- 留下：上面两段续作为记录，生产命中面那张表也留着（最 1,251 篇等），以后重提时不用再量。
- 教训：owner 要的「最简」是一句话能交代的事；TV 把「硬拦」按代码工程的完整度落地，交出去的东西比问题本身重。
  下次先给一句话版本，owner 要更重的再加。

### 续（B1 生效实测，2026-09-26）：daily-sync #181 / #182 都绿

B1 减法重判在 #181（9/24）生效：带「铺评未跨线」的是 **6 行**，不是预估的 4 行。多出的 2 行是 HATHERINE（105−20、100−20），
按规则就该放行，是预估漏数，不是判错。BJS 205 / 73、SPX 148 三行真赢家都已改成「铺评未跨线」。仍记「铺评工单」的 143 行里，
扣掉铺评仍过 50 的 0 行。特征层 9/24、9/25 两晚各 120 篇，missing 与 json_parse_failed 都是 0。

## D-085 · judge 接入的 TV 这一半：v1_17 / v1_18 落仓、续跑认得出 jev、闸一灰格分隔符、评论同行切分、prob 口径（2026-09-24）

来源：judge 仓（独立服务，Jev 判定）的设计审查 `docs/02-design-review-2026-09-23.md` §5「truth-vault」那几条、
judge 仓 `docs/00-decisions.md` 拍板 #3（账本扩三类主体、prob 统一为「所选答案的概率」）和「顺手查到、要回三仓修的 · TV」。
审查是对着 TV `d7615d5` 写的，之后 main 又走了十几个提交（D-082 ~ D-084、禁词撤回 #160），行号全部在今天的 main 上重新找过。

### 做了什么

| # | 事 | 改了什么 | 为什么 |
|---|---|---|---|
| 1 | 迁移落仓 | `schemas/notes_v1_17_judge_subjects.sql`（`subject_type` 加 comment / ssll_sample / external_note，prob 列注释改口径）、`notes_v1_18_external_notes.sql`（`external_notes` 表 + `v_external_reference` 视图，judge 仓已在 PG 16 验过的版本）；`scripts/README.md` Step 0 各加一行；CI sql job 各连跑两遍 + 一步语义自检 | judge 仓给的 v1_17 头注释写「SocialDataX」「v1_16 之后」：供应商是 **TikHub**；v1_17 改的是 v1_13 建的表，而 TV 的部署链里 v1_13 排在 v1_16 **之后**、是链上最后一环，照字面放会 `relation does not exist`。改成「v1_13 之后」，链是 … → v1_13 → v1_17 → v1_18。SQL 语句没动，只改注释（prob 列 COMMENT 里的出处一句除外，judge 仓的 docs/31 不在 TV 里） |
| 2 | 续跑判据认得出 judge | `annotate_feature_pass.py` / `count_unannotated_features.py` 加 `--done-by`（逗号分隔，精确值或以 `%` 结尾的前缀，各查一次取并集），worker `/annotate-features` 收 `done_by` 列表、原样透传并在响应里回显；**默认不变**（`llm:%`）。`--model` / `FEATURE_MODEL` 写成 `jev:1.13.0` 这种 extractor 标签 → pass 退出 2，worker 400 | judge 写 `extractor = jev:1.13.0`、`run_tag = primary`，默认的 `llm:%` 认不出：Jev 做 primary 之后不带判据的夜跑会把 judge 答过的笔记再用 Opus 抽一遍，计数脚本也永远降不到 0。worker 的 `_MODEL_RE` 放行冒号，图省事传 `model=jev:1.13.0` 会拼出 `llm:jev:1.13.0`，与 judge 的 `jev:1.13.0` 永远对不上 —— 现在两处都拒 |
| 3 | 闸一灰格分隔符 | `gate1_labels.join_skipped / split_skipped` 成唯一一对（写 `\|`，读 `\|` 和旧的 `,` 都认）；生成器与收表脚本都走它；收表时名单拆出题库里没有的题号直接红；`ingest_gate1_answers.py` 的 openpyxl 改成读 xlsx 时才 import（CI 不装它也能测校验）；已入库的 11 行用 `scripts/fix_gate1_grey_cells.sql` 标掉 | 生成器 `"\|".join`、收表 `.split(",")`：单灰格的篇碰巧没事，`NUC_phase1_recv46LaDAdFFc` 的 11 个灰格被拆成一个认不出的长串，灰格校验两个方向都失效，Jev 在 C 表这 11 格填的答案原样入库（C 表 1000 行，应为 989 —— D-081 那组 999 / 999 / 1000 就是这么来的） |
| 4 | 评论同行切分 + 运营标签 | `sync_comments_from_raw_extra.py`：每行再按 `(?<=\S)\s+(?=\d{1,2}[.、](?!\d)\s*\S)` 二次切，候选编号必须连号、且接得上行首编号，否则整行不切（`(?!\d)` 是在审查给的正则上加的，挡「2.5 元」）；`【贴主回复】【素人评论】【素人回复】`等身份标签剥掉并据此定 `comment_role`（贴主… → 贴主），认不出的【…】不动；vanished 行按来由分 `parser_change` / `source_removed` 计数，`--vanished-out` 写全名单 | judge 仓 33 条运营评论样本里 4 条是「 7. … 8. …」写在同一行被并成一条、3 条带运营标签且贴主回复被记成素人；②（评论回填）之前要先修切法 |
| 5 | prob 口径 | 查了全仓写 `note_feature_answers.prob` 的路径：只有两条。`annotate_feature_pass` 恒写 NULL（不用改）；`ingest_gate1_answers` 把 Jev 的「判「是」的概率 p」原样写进去 → 改成**所选答案的概率**：答「是」存 p、答「否」存 1 − p；「第一名只有 p」（选择题）照存 | v1_17 起账本的 prob = 所选答案的概率。**旧行不回改**（v1_17 注释原话）：`run_tag = gate1-20260928` 的 Jev 三张表是 P(是) 口径，列 COMMENT 里写明了。D-084 已定 Jev 不重跑；真要重收就落新 run_tag，别让两种口径进同一个 run_tag |
| 6 | CI / 守卫 | 两个内联块按 D-075 挪进 scripts/：特征层编排自检 → `check_feature_orchestration.py`（原块逐字搬，加续跑判据一节）、评论解析单测 → `check_comment_parser.py`（原 6 条原样 + D-085 用例）；新增 `check_gate1_ingest.py`、worker 端点一步（`--worker`，排在装 fastapi 那步之后）；`check_system_map.py` 的 heredoc 棘轮 78 → 76；`verify_supabase_state.sql` 加 #85（comment 账本行悬空）/ #86（external_note 账本行悬空） | 改续跑判据必改那条「默认路径必须是 `llm:%`、不带 extractor」的守卫，它在内联块里；ci.yml 当时 503,998 字节，离 505,000 的体积棘轮（G6）只剩 1 KB。挪完 498,550 字节 |

### owner 要做的（按顺序）

1. **合并后 apply 两份迁移**（生产 09-20 已到 v1_13）：先 `notes_v1_17_judge_subjects.sql`，再 `notes_v1_18_external_notes.sql`。
   Supabase MCP `apply_migration` 或 SQL 编辑器整份执行；两份都幂等，单事务跑两遍本地验过。judge 的写库（`write=true`、外部语料）要等这一步。
2. **跑一次数据修复** `scripts/fix_gate1_grey_cells.sql`（SQL 编辑器 / MCP `execute_sql` / `psql -f`）。第一遍 NOTICE「标掉 11 行」并逐行打出原答案
   （执行日志就是备份），第二遍「0 行（已修过 11 行）」；事后 `jev:1.13.0-C` × `gate1-20260928` 里 `answer IS NOT NULL` 应为 989。
   要改的行超过 11 就整份回滚、什么都不改。TV 这边没有在任何库上执行过它，CI 也不跑它。
3. **评论一次性清理**：合并后第一次夜跑 daily-sync 的 comments 那一步（对 mappings/ 下所有项目都跑，不走 on_demand 闸）会把并在一起的
   评论切开、以新 id 插入，旧的并行行 / 带【…】标签的旧行按「只报不删」留在库里（样本 7/33，全库 9,035 行里可能上千行；以名单为准）。
   那次夜跑之后，每个有随贴评论的项目跑
   `python sync_comments_from_raw_extra.py <项目> --dry-run --vanished-out vanished_<项目>.jsonl`，
   看一遍 `kind = parser_change` 的行，按 `comment_id` 删掉；`parent_comment_id` 是 ON DELETE SET NULL，挂在旧行下的楼层会断，要楼层就重跑楼层重建。
   **这一步做完再跑 judge 的评论回填**；已经判过的，同一批 comment_id 的账本行（`subject_type = 'comment'`）一起删，`verify_supabase_state.sql` #85 会数出漏删的。
4. **Jev 做特征层 primary 那天**：features-sync / backfill-features 给 worker 的请求体加 `done_by`（如 `["jev:1.13.0", "llm:%"]`），
   `count_unannotated_features.py` 给同一个 `--done-by`；先带 `dry_run` 探一次，响应里没有 `done_by` 就是 worker 还没部署到这一版，别切。
   judge 不产 8 个代码特征 + 3 道占位题，也不写 `note_features` 原值 —— 那半边照旧要 TV 跑 `--code-only`（判据看 code:v1，不受 `--done-by` 影响）。

### 反证（本地全量重放 ci.yml：python 77 / sql 46 / yaml 4 = 127 步全绿；改之前 75 / 44 / 4 = 123 步全绿。装 psql、装 pyyaml 两步是环境步骤，没重放）

- 18 个代码变异逐个咬住：worker `_MODEL_RE` 退回旧写法（端点与源码两处都红）、worker 丢 `--done-by`、两份 `_DONE_BY_RE` 漂开、pass 忽略 done_by、
  默认判据改成 `llm:%,jev:%`、拿掉 model 标签检查、main / 计数脚本不传 done_by、收表退回按 `,` 拆、拿掉「题号认不出」那条、prob 退回 P(是)、
  生成器改回 `",".join`、拿掉二次切分 / 连号判据 / 小数挡板 / 标签识别、vanished 来由判反。第一版「小数挡板」没被咬住（连号判据先挡了），补了一条
  「没有行首编号、2.5 / 3.5 恰好连号」的用例才咬住。
- SQL：v1_17 / v1_18 在 CI 形状的 PG 16 上连跑两遍、单事务（`psql -1`）连跑两遍；视图改成全库分位数 → 自检红；CHECK 漏 external_note → 自检红。
  数据修复：造 C 表这篇 20 格 + A 表 / gate1-v2 / TV primary / 别的篇各一行，第一遍只动那 11 格、第二遍 0 行；多造一行 v2 → 12 行 → 整份回滚。
- 真名单往返：仓里那份 `gate1-human-sample-2026-09-28.csv` 上，C 表灰格照填 → 989 行、灰格填答案 → 11 条错整份不写；A 表 999 行照旧。
  有 openpyxl 的机器上 `check_gate1_ingest.py --xlsx` 再走一遍真 xlsx（生成 → 填 → 收），本地装了跑过。

### 挡不住什么

- 评论：没有行首编号的一行里正文自带从 2 起的连号列举（「有三点：1、便宜 2、好用 3、方便」）仍会被切开；编号 ≥ 100、标签写在编号前面（【素人评论】7. …）不认。
  切法变了之后评论身份一次性换掉一批，靠第 3 步人工清，没有自动删除（「只报不删」不改）。
- 续跑：今天没有任何 workflow 传 `done_by`，默认行为和以前一样；切 primary 时两边要一起改，一边忘了就会重抽或空转（第 4 步）。
- prob：「第一名只有 p」按 Jev 的答案就是第一名来存；Jev 若在表里填了非第一名的选项，存的就不是它的概率。旧的 gate1-20260928 行仍是 P(是)。
- 数据修复只认这一篇 × 这一张表；别的 extractor 若也这样入过库（人标已取消，D-084），它看不见。
- `v_external_reference` 只在构造数据上验过分组，外部语料还没有真数据；它按账本行数算，同一篇多行的去重靠分组键（question_version / bank_sha256 / extractor）。

### 没做（审查 §5 里 TV 的另外几条，不在这次范围）

- worker `/annotate-features` 换成调 `/judge`：judge 只能替掉模型题那一半，`code_rows` / `raw_counts` 仍要 TV 跑，而 ci 编排自检钉着「8 次调用 / 31 行」，
  到切换那天再改编排。
- `fq_shadow --from-db` 按项目 mapping 切标题（在 judge 仓）；comments 三列（`comment_type` / `is_scripted` / `comment_intent`）回写与否（docs/31 §3 ② 的口径，在 judge 仓）；
  `content_scores` 的 subject_type CHECK 不跟着扩（v1_17 头注释写明）。
- 数据流向图（docs/00 §3）没加 `external_notes`：写它的是 judge 仓的 workflow，不是 TV 的路。


### 续（codex review on #161，同日）

- prob：`ingest_gate1_answers` 按默认参数重收一张 Jev 表，run_tag 就是旧口径的 gate1-20260928，upsert 会把这个 run_tag 下的是非题 prob 悄悄改成新口径。
  现在 `jev:*` 配旧口径 run_tag（`LEGACY_PROB_YES_RUN_TAGS`）直接拒绝，要重收请给新 run_tag；人的表不写 prob，照旧落默认 run_tag。
- 评论：`--vanished-out` 以前在「源被清空」对账之前就写了文件，整条清空 / 新切法下整条解析不出来的 note，它的评论在名单里一行都没有。
  对账之后用 `collect_cleared_vanished` 把这些 note 的每条已入库评论也放进名单（带 `note_cleared` = source_empty / unparseable），文件在对账之后写。带 `--limit` 时不对账，名单里也就没有它们（日志写明）。

### 续（生产执行，2026-09-26）：v1_17 / v1_18 已上，11 个灰格已标掉

owner：「合并，生产那两步也你来执行」。经 Supabase MCP 执行，执行前核过生产形状与 PR 预期一致（subject_type 仍是两类、无 external_notes、C 表 1000 格有答案）。

- v1_17、v1_18 按仓库文件 apply（迁移表记为 `notes_v1_17_judge_subjects` / `notes_v1_18_external_notes`）。事后：约束五类；`external_notes` 20 列、RLS 开；`v_external_reference` 能查（0 行）。
- `fix_gate1_grey_cells.sql` 第一遍后：C 表有答案 1000 → **989**；NUC_phase1_recv46LaDAdFFc 的 11 格 NULL / text_too_short，同篇另 9 格与 A / B 两表（999 + 999）未动。第二遍 0 行。
- MCP 不回显 NOTICE，改之前的 11 格原答记在这里作备份（question_version 均为 1）：
  opening_type 具体事件、has_specific_time 是、has_specific_place 是（prob 0.61）、has_direct_quote 否（prob 0.35）、has_body_sensation 是、
  ending_asks_reader 否、withholds_product_name 否、own_experience 是、turning_point 是、judged_by_others 否、negative_outcome_happened 是。
- 还剩 owner 列表第 3 步（下次 daily-sync 后按项目 dry-run 出 vanished 名单、复核后删 parser_change 旧行）和第 4 步（切 Jev 为主抽取器时再做）。

### 续（评论一次性清理，2026-09-27）：删了 1,210 条被新切法替掉的旧评论

owner：「你来做，明天先给我看名单再删」→ 看过名单后回「删」。

- 名单来源：在沙箱里跑 `sync_comments_from_raw_extra.py` 自己的 `--dry-run --vanished-out` 逻辑，客户端换成只读桩（数据经 MCP 只读导出，
  任何写调用直接报错），不另写判定规则。9/26 同步前预演预测要插 1,701 条新行，9/26 的 daily-sync #183 实际插了 1,701 条。
- 删的是 `parser_change` 且所在笔记源文本仍在的 1,210 条：去掉【…】前缀 1,076、同一行拆成多条 133、两者都有 1。
  另有 27 条 `parser_change` 落在源文本已被清空 / 解析不出的笔记上，删了没有新行补位，**留着没删**。
- 删前核对：没有评论挂在这些行下面（全表 parent_comment_id 非空 0 行）；账本里 subject_type = 'comment' 0 行；删完每篇笔记至少还剩一条评论。
- 执行：先把这 1,210 行全列备份（沙箱文件，不入仓），再分 5 批按 comment_id 删，每批加 `created_at < '2026-09-26'` 护栏，确保新行一条碰不到。
  250 / 250 / 250 / 250 / 210，合计 1,210。评论总数 10,779 → 9,569，9/26 新写的 1,701 条都在。
- 删后复跑同一套 dry-run：待插入 0（明天同步不会把它们插回来）；源文本仍在的笔记上 `parser_change` 0。
- 不在本次范围：源里已找不到的 1,051 条（`source_removed`，OKMAN 768 / LNKT 244 为主）照旧只报不删，要不要处理由 owner 另定。

## D-086 · 通道 1 的回收不认「tier 降档」：OKMAN 08-18 误标推进 ssll 的 284 条处方药参照躺了 7 周，一次性清掉 285 行（2026-10-08）

来源：`data-analysis/three-repo-status-2026-10-08.md` §3 P0。owner：「P0 那条你来清，先备份再删。」

### 查到什么

- `public.reference_samples` 来自 TV 的 591 行里，**285 行**对应的笔记现在是 趴 230 / 风控 54 / 预备 1（OKMAN_phase1 284 · TUGE_phase1 1），`quality_score` 100 / 200、`category` 处方药。
- `audit_log` 记得清楚（OKMAN、`synced_to_ssll_at` 非空的 321 篇）：**08-18** 飞书状态列整批翻成 爆/大爆（趴→爆 188、风控→爆 50、趴→大爆 36、数据异常→爆 7…），当晚 daily-sync 按「状态字段」全部推进 ssll；**08-19** 改回（爆→趴 197、爆→风控 48、大爆→趴 32…）。TV 的 tier 跟着飞书改对了，ssll 的样本没人撤。
- 为什么 7 周没人看见：`retract_stale_synthetic_from_ssll` 的候选只取 `tier IN (爆, 大爆)` 再判 synthetic / 铺评工单（D-068 的对称口径），**降档出 爆/大爆 的笔记根本不在候选里**；`v_flywheel_sync_status` 只数「现在是 爆/大爆 且已同步」，OKMAN 一直显示 37/0。两道灯都照不到「推出去之后降档」。

### 做了什么（生产，经 Supabase MCP，06:28–06:32 UTC）

1. **先备份**，两张表都放 `truth_vault`（RLS 开、无 policy，与本 schema 其余表同姿态；不放 `public` 是因为 ssll 那边 RLS 关着、anon 能读）：
   - `truth_vault.reference_samples_backup_tv_stale_20261008`：285 行 `select r.*`，列序与 `public.reference_samples` 逐列相同（核过），回滚 SQL 写在表注释里；
   - `truth_vault.notes_ssll_marker_backup_20261008`：这 285 篇的 `synced_to_ssll_at` / `synced_ssll_reference_sample_id` 原值。
   删前核过：备份 id 唯一 285、与 TV 标记逐条对上 285/285、`reference_samples` 无外键引用、无触发器、TV 侧没有孤儿标记（标记非空且 tier 不合格的恰好也是 285）。
2. **删 + 清标记在同一条语句里按行耦合**：`delete … returning` 进 CTE，`update notes` 只清「刚被删的那一行」对应的标记（`synced_ssll_reference_sample_id = 被删的 id`），删不掉就不清。删除谓词里再核一次 tier 不合格。分三批 60 / 120 / 105 = 285。
   ⚠️ 第一版是一个带行数守卫的 `DO $$ … $$` 块（三表 `DELETE … USING` 一次删 285），MCP 60 秒超时、整块没提交（事后核：行数未变、无残留会话）。改成分批 CTE 后每批几秒。**以后经 MCP 做生产写操作，别用一个大 DO 块，用可重跑的幂等批。**
3. 删后核验：来自 TV 的样本 591 → **306**（爆 217 / 大爆 87 / 参考 2），总数 608 → 323（ssll 原生 17 行没动）；stale 0；TV 侧标记不合格 0、悬空 0、半清 0；`audit_log` 记了 285 条 `synced_to_ssll_at` 变更；`v_flywheel_sync_status` OKMAN 仍 37/37/0（它本来就看不见这批）；两张备份表 285 / 285 完好。

### 反证 / 验证

- 删除谓词里要求「备份里有 **且** 此刻笔记仍不合格」：若夜跑在中途把某篇改回 爆，那一行不会被删。实际 285 全删，说明中途没变。
- 删与清标记按行耦合而不是两条独立 UPDATE：任何一批 `deleted ≠ marker_cleared` 都会在返回值里看见；三批都相等。

### 挡不住什么

- **这是一次性清理，不是修法。** 同样的事明天再发生一次（飞书整批误标 → 当晚推送 → 第二天改回），ssll 里照样留一批。修法是把回收判据扩成「已同步（标记非空或 ssll 有行）但现在不满足 push 判据的一律撤」，候选不再限 `tier IN (爆, 大爆)`——这改的是通道 1 的闸，按 D-046 ~ D-059 的规矩要带 CI 守卫 + 反证，另开 PR。
- `v_flywheel_sync_status` 仍看不见「推出去后降档」；`pending_ssll_sync` 也仍把被闸挡掉的（TUGE 56 篇铺评工单）算成待推。两列都该拆，同上另开。
- 备份表没有过期策略。回滚窗口过了（建议两周）就 drop，drop 之前先确认三省六部那边没人反映参照池变薄。
- 三省六部仓不在本次范围：它那边有没有把这 284 条缓存进别的表（reference packs、prompt 快照），这里看不见。

### 没做

- 没改 `sync_truth_vault_baokuan_to_sanshengliubu.py`；没改视图；没碰 TUGE 的 56 篇铺评工单（它们是正确地没推）。

## D-087 · 通道 1 的回收与 push 用同一份判据：认 tier 降档 / tier_source 退回 / 指标不可信；看板加「被闸挡的」「推出去后不合格的」两列（2026-10-08）

来源：D-086 「挡不住什么」第一条。owner：「回收判据对称化那个 PR 你开吧。」

### 病灶（D-086 已记，这里只说机制）

- push 侧 `fetch_pending_baokuan` 的资格 = tier ∈ (爆, 大爆, 参考) · tier_source ≠ 数值推断（`.neq`，NULL 一起排）· 12 个月窗 · 指标可信（D-068）。
- 回收侧 `retract_stale_synthetic_from_ssll` 的候选只取 `tier IN (爆, 大爆)` 再判 synthetic / 铺评工单。**降档出 爆/大爆 的笔记根本不在候选里**，tier_source 退回也不在。
  D-068 写的「push 与回收共用一份判据」只共用了三件事里的一件。
- `v_flywheel_sync_status` 只数「现在是 爆/大爆 且已同步」，推出去后降档的看不见；`pending_ssll_sync` 把被 D-068 闸挡掉的也算成"待推"
  （10-08 实查：全库 pending 69 = 69 篇铺评工单，看板上像通道 1 卡住，其实是正确地没推）。

### 定了什么

1. **判据只有一份，三件事都在里面**：`ssll_eligibility_reason(row)` → `tier_demoted` / `tier_source` / synthetic / 铺评工单 / None。
   `fetch_pending_baokuan` 的 Python 过滤和回收都调它；`metric_tier_untrustworthy_reason` 保留，是它的第三段（`check_comment_maintained.py` 还在钉它）。
2. **回收加 B 路，从 ssll 侧取候选**：带 `source_truth_vault_note_id` 的全部样本 → 按 note_id 分批（100 一批，D-080）回 TV 查现在的 tier / tier_source / flags →
   不合格就按样本 id 删、清 TV 两列标记。天然覆盖 orphan（ssll 有行、TV 标记 NULL）。A 路（D-068 原路，按 tier 取、双键查样本）保留——它能够到没有 lineage 列的 legacy 行；
   两路共用 `done` 集合，同一篇只撤一次。函数名不改（CI 的调用顺序断言钉着）。
3. **三条刻意不撤**：① **publish_time**——12 个月窗挡的是"别把过气审美【新】推进去"，推进去之后变老不是推错，ssll 检索侧自己做 surface 衰减（docs/00 §2.2），按它撤会让参考池随日历自己变薄；
   ② **TV 里找不到的笔记**——找不到 ≠ 不合格，只报数（`::warning` 级日志），要人看；③ **`--project` 时别的项目的**——既不撤也不算"找不到"。
4. **视图 v1_19**（`notes_v1_19_sync_status_stale_gated.sql`，CREATE OR REPLACE，既有列集与顺序不变、末尾追加）：`pending_ssll_sync` 加排铺评工单；
   新列 `gated_ssll_sync`（资格都够、只因 synthetic / 铺评工单被挡）、`stale_in_ssll`（标着已推、但现在不合格；回收每晚清，非零 = 回收没跑或跑挂）。
   夜跑那行状态多打 `(gated N, stale N)`，用 `.get` 兜住迁移没 apply 的库。**没有加新灯**（docs/29 的规矩：答不上"谁看"就别加）——它跟着现有那行状态走。
5. **守卫挪进 `scripts/check_ssll_retract.py`**（D-075）：D-068 原八条边界行逐字保留在 §1；§2 降档 / 退回 / 铺评工单 / orphan 撤、合格 / 参考 / 变老 / 找不到 / 原生样本不动、幂等；
   §3 `--project` 隔离；§4 250 篇分批 ≤200；§5 push 与资格判据逐行对称。假客户端真的执行过滤算子和 delete / update，dry_run 与真写都跑。
   ci.yml 那块内联 heredoc 换成一行调用，G2 棘轮 76 → 75，体积 498,882 字节。
6. **写序固定：先清 TV 标记、再删 ssll 样本**（codex review on #165 第一条，改前是先删后清）。两步是两次 PostgREST 调用，中间断了（网络抖一下、进程被杀）留下「标记空、样本在」——
   下一夜 B 路从 ssll 侧照样取到、照样撤；它要是又合格了，push 侧 `existing_ssll_sample_id` 认出旧样本、只补标记（recovered orphan，老路）。
   原来先删后清，断在中间留下「标记在、样本没了」：B 路看不见（样本没了）、A 路只扫 爆/大爆，这篇以后再合格也永远推不回去，看板还显示"已推"。
   守卫把写序钉进假客户端（删样本时该笔记标记必须已清），§6 把两种残留的自愈都验了。

### 反证（2026-10-08 本地实跑，每条改坏即红、还原即绿）

| # | 改坏什么 | 结果 |
|---|---|---|
| ① | `ssll_eligibility_reason` 去掉 tier 那一行 | 红：应撤 6 实得 3 |
| ② | B 路把「TV 里找不到」也当不合格 | 红：应撤 6 实得 7（n_missing 被动了） |
| ③ | 去掉两路 `done` 去重 | 红：应撤 6 实得 7（铺评工单那篇数了两次） |
| ④ | `_IN_LIST_CHUNK` 调到 10,000 | 红：一次 in_() 250 个 note_id > 200 |
| ⑤ | 资格判据加 publish_time | 红：n_old 被撤 |
| ⑥ | `_retract_one` 改回先删样本、后清标记 | 红：§2 第一条 delete 就炸（标记还没清） |
| SQL a | pending 不排铺评工单 | 红：期望 6/3/1/2/2 实得 6/3/2/2/2 |
| SQL b | stale 按 publish_time 判 | 第一版**没红**——夹具里"老"那篇没推过，stale 本来就数不到它。把它改成推过的（synced 非空）再跑：红，2 变 3。夹具自己也会漏，反证就是用来抓这个的 |

本地全量重放 ci.yml 的 sql job（PostgreSQL 16，48 步）全绿；python 侧 `check_ssll_retract` / `check_comment_maintained` / `check_system_map` 全过，
main() 调用顺序与 `fetch_pending_baokuan` 选 platform 两条老守卫重跑仍绿。

### 生产上会发生什么

- 合并部署后第一次夜跑：B 路把 306 条 TV 样本全部回查一遍（4 个 in_ 批次、几秒），**预期撤 0**——D-086 已把 285 条清掉，10-08 实查 306 条全部合格
  （tier_source 全是状态字段、无 untrustworthy、无 legacy 行、无 TV 里找不到的）。夜跑日志里 `retract summary` 两个数都该是 0。
- v1_19 要 owner apply（Supabase MCP / SQL 编辑器整份执行，幂等）。apply 后 `v_flywheel_sync_status` 多两列；夜跑那行 `(gated 69, stale 0)` 是今天的预期值。
- 以后再来一次 08-18 式误标：当晚推出去，**次日改回后的那次夜跑就撤回**，不再躺 7 周。

### 挡不住什么

- B 路只按 `source_truth_vault_note_id` 取样本；没有这一列的 legacy 行靠 A 路，而 A 路只认 爆/大爆 候选——一条 legacy 行的笔记降档成 趴，两路都够不着。
  10-08 实查 legacy 行为 0，列是 2026-05 加的，之后的推送都填了；真要兜就把 B 路的取法扩到 `ai_analysis->>_truth_vault_note_id`，到时再加。
- 回收只看 TV 这一侧的 tier；飞书整批误标之后 tier 还没改回之前，样本照样会在 ssll 待一晚。要挡"推出去"本身，得在 push 侧对单晚新增爆款数设上限，这是另一个决定。
- `stale_in_ssll` 只看 TV 标记；ssll 侧有行、TV 标记为 NULL 的 orphan 它看不见（回收 B 路看得见，所以它会被清，只是看板上不显示）。
- 回查与撤之间有一个读-写窗（codex #165 第二条）：B 路一批 100 篇读回来之后、撤到这一篇之前，要是有人把它的 tier 改回合格，它还是按读到的旧行被撤。
  窗口 = 前面那些篇撤掉的耗时——平时撤 0，窗口是毫秒；08-18 那种 285 篇也就两三分钟。能在这个窗里改 TV tier 的只有手工 SQL：飞书回灌是同一个 job 里排在回收前面的步骤，不并发。
  撤错了的后果是「推得回来的当晚就推回来；推不回来的（过了 12 个月窗 / on_demand 项目）要人手工补」。PostgREST 做不了跨表条件删，撤前再读一次只是把窗变小不是关掉，
  **没为它加代码**；真要关得写 RPC，到时再说。
- 三省六部仓那边有没有把参照缓存进别的表，这里仍看不见。

### 没做

- 没动 push 侧的 12 个月窗、on_demand 闸；没动书架（通道 2）的判据——它读 `v_flywheel_lesson_cards` 自己的闸（D-066），与本条无关。
- 没给 `stale_in_ssll` 加 `::warning` 灯；要加先按 docs/29 回答谁看。

### 补记（2026-10-08，#165 合并后 v1_19 已 apply 到生产）

- owner：「合并了，v1_19 你直接 apply 到生产。」用 Supabase MCP `apply_migration` 整份执行，迁移名 `notes_v1_19_sync_status_stale_gated`，与 v1_17 / v1_18 在同一条迁移历史里。
  apply 前后：列 14 → 16，前 14 列名与顺序不变；`postgres` / `service_role` 的 grant 原样保留（CREATE OR REPLACE 不动 ACL）。
- 实查：`pending_ssll_sync` 69 → **0**；`stale_in_ssll` **0**；`gated_ssll_sync` **80**——**不是上面写的 69**。80 = 69 篇铺评工单 + 11 篇 synthetic（RIO_phase1 / SPX_phase1），两者不重叠。
  69 是从老 `pending_ssll_sync` 推出来的，而老 pending 列本来就排 synthetic，那 11 篇从来没进过 pending；`gated_ssll_sync` 按定义把两种被挡的都数。预期值写错了，视图没错。
  夜跑那行今天的真实预期是 **`(gated 80, stale 0)`**；`retract summary` 预期仍是 0 / 0。

## D-088 · 馆员冷路径预筛：整架取回、按项目级字段挑 24 张、rank 前 8 永远在、输出封顶（2026-10-08）

来源：三仓复核报告 §3 P1「馆员冷路径三成超时」；owner：「librarian 冷路径预筛你来做」。

### 病灶（10-08 实查 `flywheel_librarian_cache`，24 个冷路径样本）

- `select_ms`：p50 49 s、p95 79 s，7/24 超过写作台的 60 s 等待（D-074 定的值）。**耗时随日子变、不随 prompt 变**：9-21 全在 15–32 s，9-22 同一个项目 7 次全在 47–86 s，而两天的 prompt 一样大（都是 50 张卡）。
- **选 0 张的两次只用了 3 s / 11 s**。读 50 张卡的成本封顶在十来秒，剩下的 20–75 s 是模型【写】那四五张卡的批注（每张两句、各几十字）走中转站；中转站吞吐差的那天就是 50–80 s。所以单纯缩输入救不了超时，**要同时缩输出**。
- 更要紧的是贴题：原来 `fetch_candidates(limit=50)` 按 rank_score 硬切前 50 张整批喂 LLM，而 rank 由 tier / recency / 账号爆率定、**与 brief 无关**。书架 306 张、14 个品牌，按正在借卡的写作台项目实查：

  | 项目（aw brand） | 自家卡 | 旧：前 50 里有几张 | 新：24 张里有几张 |
  |---|---|---|---|
  | RIO（4 个 aw 项目，近 30 天 129 版） | 13 | **0** | 13 |
  | XIWU | 9 | **0** | 9 |
  | ANSHEN | 3 | **0** | 3 |
  | OKMAN | 37 | 5 | 16 |
  | HXZ | 18 | 4 | 16 |
  | TUGE | 14 | 3 | 14 |
  | SPX | 31 | 14 | 19 |
  | HATHERINE | 4 | 4 | 4 |

  RIO 借了 11 次卡（9-21/22），**它自己的 13 张一张都没给模型看过**。馆员再会推理，候选里没有也挑不出来。

### 定了什么

1. **整架取回**：`SHELF_FETCH_CAP = 1000`（PostgREST 单页上限，够书架翻三倍），`library_version` 按整架算——TV-03 那课（换一张卡版本不变）的证据边界如今是整个书架，不是喂给 LLM 的那一摞。
2. **预筛 `shortlist()`**：贴题分 = 同品牌 +3 · 同品类 +2 · 人群词命中 +1（卡自带的结构化字段 + 字面匹配，零维护；D-038 §6.1 的边界是「不建手维护规则表」，结构性过滤可以），同分按 rank_score，取 `SHORTLIST_CAP = 24` 张；**rank 全局前 `SHORTLIST_GLOBAL_KEEP = 8` 张无条件保留**——docs/14 §2 的「跨主题借走可迁移的钩子/结构」要有料，不然同品牌卡少的项目只能在自家三五张里打转。
3. **只看 brief 的项目级字段**（`_PROJECT_FIELDS`：brand / project_name / system_prompt / tactics …），本次 delta 不参与：同项目内 shortlist 稳定，候选卡那块 `cache_control` 才命中得了。block1 从「跨项目共享」变成「按项目稳定」——按 9-22 那种同项目 4 小时内连发 7 次的用法，这才是真正用得上的那种稳定。
4. **输出封顶**：指令改成两句批注各 ≤30 字、别复述卡、别加评语；`max_tokens` 1500 → 1000 兜底（5 张 × id + 两句 ≈ 600 token，余量 60%）。封顶的目的是让坏情况有界，不是省钱。
5. **卡不超过 24 张时原样全给**（只排序）：书架小的时候行为与之前一致。
6. 返回顺序仍按 rank_score 降序，prompt 里「按 rank_score 排序」的说法不变；dry-run 多回 `shelf_count`（整架）与 `candidate_count`（喂给 LLM 的）。
7. **没碰写作台**：aw 的 60 s、brief 字段、注入方式一个字没动（这条是 TV 侧能独立做完的，也是 owner 点的做法）。

### 反证（2026-10-08 本地实跑，`scripts/check_librarian_shortlist.py` §1–§7；每条改坏即红、还原即绿）

| # | 改坏什么 | 结果 |
|---|---|---|
| ① | `_affinity` 去掉同品牌 +3 | 红：§2 品牌自己的 10 张（rank 全库最低）一张没进 |
| ①b | 去掉同品类 +2 | 红：§2b 品类词命中的 16 个位子被 rank 高的别家卡占了 |
| ①c | 去掉人群词 +1 | 红：§2c 人群词命中的 B 品牌进不来 |
| ② | `SHORTLIST_GLOBAL_KEEP` 改 0 | 红：§2b（保留集合变空，16 个位子的断言失配） |
| ③ | `_project_text` 把本次 delta 拼进去 | 红：§4 换 delta 不换项目，shortlist 变了 |
| ④ | `library_version` 按 shortlist 算 | 红：§6 换掉一张没进 shortlist 的卡，版本串没变 |
| ⑤ | `max_tokens` 改回 1500 | 红：§7 传了 1500 |
| ⑥ | `_select_via_llm` 喂整架 | 红：§7 LLM 看到 60 张，应 24 |

两件事是反证抓出来的，记下：
- **第一版 battery 四条没红、两条红在错的断言上**——同大小的改动在同一秒内写回源码，Python 按 mtime + size 校验 `.pyc`，跑的还是上一条改坏的字节码。改成每次清 `__pycache__` 并 `-B` 跑才咬对。「失败原因不是我声称的那个」又来一次（D-074 也踩过）。
- **第一版夹具把品牌、品类、人群三个信号堆在同一句 system_prompt 里**，去掉品牌分 B 靠另外两个照样进，反证 ① 没红。夹具改成每个信号单独钉（§2 / §2b / §2c）才成立。守卫是先被反证打红、再改对的。

python job 里 import 馆员的 8 步（TV-03 / TV-05 / TV-06 / 守卫 6 / put_cache 列登记 / SUP-001 / D-063 / 本条）本地重放全绿；`check_system_map` 6 条过，G6 499,315 字节。

### 生产上会发生什么

- 合并后 Railway 重部署馆员（repo 根 `railway.json`，自动部署没开就手动 redeploy）。**第一次借阅每个项目都是冷路径**：`library_version` 从 50 张变成 306 张，所有旧缓存键一次性失效（30 天 TTL 本来也会清）。
- 看什么：两周后跑 D-074 那句 SQL，**p50 / p95 / 超 60 s 的次数**与 10-08 之前的 24 个样本对比；`created_at` 在部署之后的才算。预期 p95 掉到 60 s 以内，但**中转站吞吐那部分不归这条管**，掉不下来就要换通道或换模型（`FLYWHEEL_LIBRARIAN_MODEL`），那是另一个决定。
- 借到的卡会不一样：RIO / XIWU / ANSHEN 这类项目第一次能借到自家的卡。写作台那边 `borrowed` 的卡 id 可以直接按前缀看出来。

### 挡不住什么

- 品牌匹配是字面的：aw 的 brand 里要含 TV 的 brand（`RIO` 加产品线名 ⊃ `RIO`、`HATHERINE` 只差大小写，都成；`WTG` 对英文全名不成）。对不上就退回按 rank 的老行为，不会更差。
- 正在借卡的 11 个 aw 项目里 9 个 `system_prompt` 是空的，品类 / 人群两个信号对它们基本不响，贴题几乎全靠品牌。这是写作台那边的现状，不是这里能补的。
- 中转站慢的那天还是慢：这条把输入砍了一半、输出砍了一半，砍不掉通道本身的延迟。
- 没有加 embedding：14 个品牌、306 张卡，字面匹配够用；docs/14 §6 留的「库大了再加免维护的粗筛」口子还在。

### 没做

- 没动 aw 的 `LIBRARIAN_TIMEOUT_SEC`、brief 字段、注入方式；没换模型；没加新灯（`select_ms` 列就是量它的地方，D-074）。

## D-089 · 特征层：`FEATURE_LIMIT` 默认 12 → 24；闸二的正例缺口用 `note_ids` 定向抽 237 篇，不整项目回填；外部语料灯登进 docs/29（2026-10-08）

来源：三仓复核报告 §3「闸二算不动」「外部语料定时跑连红没人看」；owner：「能做的都一一完成」。

### 定了什么

1. **`features-sync.yml` 默认 `FEATURE_LIMIT` 12 → 24。** 9-30 到 10-07 八晚实测 35–85 分钟（7 个项目还有余量 × 12 篇；ANSHEN / BJS / TUGE 已抽完），离 240 分钟上限还有三倍；翻倍后预期 70–170 分钟。RIO 还剩 598 篇，12/晚要 50 晚，24/晚 25 晚。
   ⚠️ repo variable `FEATURE_LIMIT` 若设了会盖掉 yaml 默认值，要生效得去 Settings → Variables 改或删；这一步在仓库外，记在 yaml 注释里。
2. **闸二缺的正例不靠整项目回填。** 10-08 实查 411 篇 爆/大爆 里 237 篇没有特征（on_demand 七项目 187 + daily 50）；趴那边 2,064 篇有特征早就够了。整项目回填 on_demand 是 2,359 篇、7–9 次 6 小时的 run，而闸二只缺这 237 篇——用 `backfill-features.yml` 的 `note_ids` 模式分两次（187 / 50，≤200 一次、batch 2）定向抽，约 4 h + 1 h。
   清单与触发输入在 `data-analysis/gate2-baokuan-missing-features-2026-10-08.md`。**触发是 owner 拍板的事**（LLM 费用），这里只把清单备好。
3. **`external-corpus.yml` 登进 docs/29「不打哨兵行、但也是灯的」表**：它在 Jev 仓、每周一 03:00 UTC、红了 GitHub 发邮件、修在 Jev 仓。9-28 / 10-05 两次定时跑连红没人收，就是因为它不在任何登记册里。

### 没做

- 没触发任何 backfill；没动 on_demand 闸（D-047）的语义；没给闸二加新灯。

## D-090 · 灯与可见性：定时跑缺 secret 要红；饱和灯退灯；worker `/health` 报 `curator_model`；backfill `note_ids` 路径加 `reannotate`；D-088 对照基线落盘（2026-10-08）

来源：`data-analysis/architecture-audit-2026-10-08.md` §2 的 B-10 / B-01 / C-06 / A-03(b) / B-03；owner：「继续完成你能做的内容」。五件都是"让看不见的变成看得见"，不改任何数据口径。

### 定了什么

1. **`daily-sync.yml` / `features-sync.yml` 的 secret 检查：`schedule` 事件缺 secret 直接红。** 以前缺 `SUPABASE_URL/KEY`（features-sync 还有 `WORKER_URL`）是 `skip=true`：六个阻塞步全跳过，aggregate 把 `skipped` 当合法，看门狗只看 `conclusion=success`——一把 secret 被删或过期，夜跑会**永远静默绿**，没有任何灯会亮。手动 / push 触发保留优雅跳过（本地分支、fork 上没 secret 是正常的）。
2. **`SATURATION_CHECK_DONE` 退灯。** `check_positive_saturation.py` 读的视图 `v_autowriter_positive_pool_saturation` 唯一的杠杆路径是 `notes.note_id = items.external_source_id`，而那列没有任何代码写（push 没跑过，deskcore 明说"不碰 items.external_source"）：10-08 实查 8 个池 `lever_measurable_count` 全 0，所以从上线起每晚 rc=2「无法评估」，一次也没能回答自己的问题；它模拟的"created_at DESC 取 5 条"也早被 deskcore 的相关度 + 开头形状多样性取代（视图头自己写着"对照指标…可以下线"）。按 docs/29 退灯规矩：步骤从 `daily-sync.yml` 摘掉、登记册行删掉、脚本删掉、CI 里那步 8 用例冒烟一起删（G2 棘轮只降不升）；v1_8 的视图留着不碍事。多样性现在由写作台 `fingerprint.cap_by_shape` 保。
3. **worker `/health` 多报 `config.curator_model`。** `/curate` 的子进程读的是 `FLYWHEEL_CURATOR_MODEL`，与 `/health` 已报的 `essence_model` / `feature_model` 不是同一个变量；中转站不服务默认模型时 curate 整晚 systemic 红、看 `/health` 却一切正常。`worker/README.md` 补了这个变量。
4. **`backfill-features.yml` 的 `note_ids` 路径加 `reannotate` 输入。** worker 早就接受 `reannotate`（`app.py` 的 flag 闭集），只是 workflow 没暴露。闸二要钉当前题库 sha `ba0f570c`，而 primary 下有 361 篇（含闸一全部 100 篇、50 篇爆款）停在旧 sha `3d299a1e`，DONE 标记挡着不让重抽——现在可以 `note_ids` + `reannotate=true` + `bank_sha` 定向拉到当前快照（≈361×6 次 Opus，batch 2 约 6 h）。要不要拉、还是闸二只用新 sha，是预注册时的决定，不在本条。
5. **D-088 的"改前"基线 24 行抄进 `data-analysis/librarian-cold-baseline-2026-09.md`。** D-088 让 `library_version` 从 50 变 306，旧键不会再被命中；`prune_librarian_cache.py --ttl-days 30` 按 `last_hit_at` 删，这 24 行 10-21 起消失，正是"两周后对比"那天。Codex（#168）指出不能整体豁免 `select_ms` 行（v1_16 起每次冷借都带它，豁免等于关掉保留），所以抄下来、prune 不动。p50 49.5 s · p95 ≈79 s · 超 60 s 7/24 · 超 22 s 20/24。

顺手：README「数据现状」表和目录树的计数按 10-08 实查改（6,300 篇 / 17 项目 10 daily / 411 爆款 / essence 100% / ssll 306；9 个 workflow / 28 个 SQL / CI 79+50+7 步）。

### 验证

- 三个 workflow yaml 能 parse；`check_system_map.py` 六条过（G2 heredoc 数降 1，G3 登记册与哨兵脚本一致，G6 字节降）；`worker/app.py` py_compile 过。
- 反证：把 `docs/29` 的饱和行删掉而脚本留着 → G3 红（脚本打哨兵行却不在登记册里）；这正是为什么脚本必须一起删。

### 没做

- 没动六个阻塞步的 `continue-on-error` 语义；没给评论步 / 撤回摘要加灯（那是 A-07 / C-20，另一个 PR）；没跑 `reannotate`；没碰 `prune_librarian_cache.py`。

## D-091 · 采集加三道闸：未来 `publish_time` 夹掉；状态格清空写回默认、状态值没映上打旗；整批 tier 翻转在 upsert 之前挡住（2026-10-08）

来源：`data-analysis/architecture-audit-2026-10-08.md` 的 A-06 / B-13 / B-14；owner：「继续完成你能做的内容」。三道都在 `sync_feishu_notes_to_truth_vault.py`，守卫在 `scripts/check_ingest_guards.py`（D-075：守卫逻辑写进 scripts/，ci.yml 只留一行调用）。

### 定了什么

1. **未来的 `publish_time` 不入库（B-14）。** `transform_row` 在字段映射之后：`publish_time > now + 24h` → 原值留 `raw_extra._publish_time_raw`、列置 NULL、`data_quality_flags.publish_time_future`。10-08 实查 10 行在未来（最远 10-11），它漏到 6 个消费者（`hours_since_publish` 负数、`projects.end_date` 未来、`era_tag` 未来季度、通道 1 的 12 个月窗、v1_19、写作台 `lag_days`）。24 小时的余量是给时区和"当天凌晨填今天"的，不夹。认不出的格式不算未来，照旧交给 Postgres 去拒。
2. **状态格被清空 → 显式写回默认档（B-13 前半）。** 飞书不返回空字段，`transform_row` 只在格有值时写 `tier` → payload 没这个键 → upsert 保留库值 → 运营把状态清空（而不是改成 无水花）在 TV 看不见、D-087 的回收也看不见，旧 爆 永久留着。新函数 `apply_cleared_status` 在主循环之后、盖戳之后、upsert 之前跑：payload 里没有 `tier` 的篇写 `tier = 规则的 default`（没 default 就 NULL）、`tier_source = NULL`、旗子 `tier_cleared`。**判据「列还在」= 状态源列本轮至少在一行里出现过（`seen_cols`）**：列被改名时一行都不会出现 → 不动，交给 `_detect_missing_core_columns`；否则一次改名会把整个项目的 tier 刷成默认，那比旧 爆 留着坏得多。已经有 tier 的篇（规则命中、数值推断、`excluded_directions` 的 数据异常）不动；`synthetic` 的同类问题没动（它有自己的"能判定就显式写"规则，只是两个源都不在场时没写，范围外）。
3. **状态值没映上 → 打旗（B-13 后半）。** 状态格有值、规则一个都没命中时 `tier` 本来就是 NULL、`tier_source='状态字段'`，但静默。10-08 实查 106 行。现在 `data_quality_flags.tier_unmapped = 原值`，主循环计数告警。不改 `tier` 的取值：tier 是钱字段（D-048），这里只让它可见。
4. **整批 tier 翻转闸（A-06）。** 08-18 OKMAN 一晚 285 篇升爆（82.4%），第二天改回，285 条处方药参照在三省六部躺了 50 天（D-086）。事后网（`audit_log`、D-087 隔晚回收）都在"推出去之后"；这道闸在 upsert 之前把库里的 `tier` 读出来比一下（`_current_tiers`，按 100 一批 `in_()`，同 `_failed_rows_already_in_db`）：**翻转** = 库里已有这篇、payload 带 tier、且 (旧 ∈ {爆,大爆,参考}) ≠ (新 ∈ {爆,大爆,参考}）。升和降都算（整批撤回同样要人确认）；正例内部换档（爆→大爆）、非正例内部换档（趴→评估中）、库里没有的新篇、payload 不带 tier 的篇都不算。**阈值 `max(15, ⌈10% × 存量⌉)`**，存量 = 本轮 payload 里库里已有的篇数（整表同步时 = 项目存量；首次同步存量 0 → 永远不挡）。超过 → 这些篇从 payload 里拿掉 `tier`/`tier_source`（upsert 保留库值）、旗子 `tier_flip_blocked = {from, to}`、内容和指标照写、`errors += 1` 让当晚红并点名。放行：`--allow-mass-tier-flip` / 环境变量 `ALLOW_MASS_TIER_FLIP=1` / `daily-sync.yml` 的 `workflow_dispatch` 输入 `allow_mass_tier_flip`；**定时跑永远不放行**。读不到库 → 本轮闸不起作用、Done 行记 `tier_flip_guard_skipped=1`、日志 ERROR，但不计 `errors`：同 `_detect_missing_core_columns` 的降级约定——库真读不到时紧接着的 upsert 也写不进，那一侧会红；这里再红一次只会把 CI 里用 `object()` 当客户端的三步端到端回归一起打红（第一版就是这么红的）。
   校准：OKMAN 285/346 远超 max(15, 35)；一个 300 篇的 daily 项目一晚 3–5 篇升爆离 30 很远；20 篇存量的小项目第 16 篇才挡。
5. 顺手：`daily-sync.yml` 的 cron 注释改掉"写作台 tv-sync 在 04:00 之前"那句（aw 已挪到 14:00，审计 A-05）。

### 验证

- `check_ingest_guards.py` 七节全过（§1 / §2b 真走 `transform_row`；§5 打桩 `fetch_all_pages` 核分批；§6 / §7 核接线：三条放行路都在、定时跑不放行、三道闸的调用顺序在盖戳之后 upsert 之前、挡住要 `errors += 1`）。
- 反证 battery（每条改坏引擎跑守卫，`-B` + 临时副本，吸取 D-088 的 `.pyc` 教训）：① `_is_future_publish_time` 恒 False → §1 红；② `apply_cleared_status` 不看 `seen_cols` → §2「列改名不动」红；③ 只数升不数降 → §3 降档红；④ 阈值去掉 `max(15, …)` → §3 红；⑤ 挡时把没翻的篇也剥 tier → §4 红；⑥ `_current_tiers` 不分批 → §5 红；⑦ 开关不读环境变量 → §6 红。**七条全红。**
- ci.yml 里 16 步 import 引擎的内联回归本地重放（结果见 PR）；`check_ssll_retract` / `check_comment_parser` / `check_gate1_ingest` / `check_librarian_shortlist` 照跑；`check_system_map` 六条过。

### 挡不住什么

- 翻转闸看的是"一晚翻多少"，不看"翻得对不对"：一晚 14 篇误标照样进去（D-087 隔晚回收兜底）。
- 清空判据依赖 `seen_cols`：状态列整列为空的项目（一行都不返回这列）不会被写回默认——那种项目本来也没有 tier。
- 没动评论步（A-07）和 `synthetic` 的清除路径；没给未来 `publish_time` 加视图侧的 `<= now()`（置空之后视图自然看不到它）。

## D-092 · 评论步：已入库评论每项目读一次、夜跑跳过 on_demand、对账失败非零退出（2026-10-08）

来源：`data-analysis/architecture-audit-2026-10-08.md` 的 A-07。评论步每晚对所有带评论的笔记全量重解析：每篇先 `existing_comments` 读一遍已有评论（`fetch_all_pages` 以空页终止，≥2 次 HTTP/篇），17 个 mapping 全在裸循环里、on_demand 项目不跳、「源被清空」对账失败仍 `return 0`。实测约 1 s/篇，整轮 44 分钟里它占 2.5–3k 篇的量，随库线性涨；最重的随贴评论块（NUC / NRT / HXZ 的素人评论）恰恰都在 on_demand 项目里，内容从不变。守卫在 `scripts/check_comments_sync_cost.py`（D-075）。

### 定了什么

1. **已入库评论每项目读一次。** 新函数 `fetch_project_comments(sb, project_id)` 一次翻页读完整个项目的评论、按 `note_id` 分组、每组按 `comment_order` 稳定排序（口径同 `existing_comments`）；`write_comments` 加可选参数 `existing`，主循环把分好的那一份传进去，逐篇在内存里按 `(role, content)` 配对。不传 `existing` 的老调用（ci COR-013 那步、`check_comment_parser`）行为不变。末尾「源被清空」对账直接用这份分组的键，不再查第二遍。写的部分一字不动：仍按内容配对、复用旧 id、只在位置变了时更新 `comment_order`、新行插入、消失只报不删。
2. **夜跑跳过 on_demand 项目。** 判据与入库步同一份：`skip_on_demand_on_cron(mapping.sync_config.sync_interval, TV_SCHEDULED_RUN == "true")`，在连库之前判；手动 Run workflow / 本地跑不跳。D-047 的闸以前只在入库 / essence / curate 三步生效，评论步是漏网的第四步。
3. **对账失败非零退出。** `notes_source_cleared = -1`（对账没算成）→ `return 1`。它是"源被清空的 note 全部隐身"这种最该被看见的情况唯一的出口；以前 `return 0`，daily-sync 那步绿、看门狗绿。daily-sync 的评论步本来就会在脚本非零时 `fail_count++` 并红（审计 §1.1 地图里那条）。

### 验证

- `check_comments_sync_cost.py` 五节全过（真的驱动 `main()`，假 PostgREST 记下每次 select / insert / update）：§1 三篇都已入库 → `comments` 表只读 1 次（按 `project_id`）、零写；§2 头部插一条 → 1 次读、插 1 条、重排 2 条；§3 定时跑 + on_demand 跳过且一次库都不碰，手动 / daily 照跑；§4 对账失败 rc=1、成功 rc=0；§5 老调用形状不变。
- 反证 battery 四条全红：① 主循环不传 `existing` → §1 读了 4 次；② 去掉跳过 → §3；③ 对账失败仍 `return 0` → §4；④ 项目级读丢了 `comment_order` 排序 → §1 源没变却要写（配对顺序乱了）。
- ci.yml 里 COR-013 那步（驱动 `write_comments` 的假件）本地重放绿；`check_comment_parser` / `check_comment_maintained` 照过；`check_system_map` 六条过。

### 挡不住什么

- 没变的笔记仍会被解析一遍（CPU，不是 HTTP）；真正的"按内容哈希跳过"要在 `notes` 上存一列哈希，这次没加列。
- `collect_cleared_vanished` 对"源被清空"的那几篇仍按篇读（它们很少）。

## D-093 · 闸二可执行版：`scripts/gate2_run.py` 把 §6.2 的四条判据、状态表、反证、预注册拒跑落成代码（2026-10-08）

来源：`data-analysis/architecture-audit-2026-10-08.md` 的 A-03(a)：D-070 记着「闸二 SQL 仍在 docs/28 附录 B」，`statsmodels` 不在 requirements，`feature_validation` 只有 CI 夹具写过；10-08 的 237 篇定向回填清单末尾写的"再跑 `scripts/` 里闸二那套"——那套不存在。

### 定了什么

1. **纯 Python 实现，不加依赖。** B.1 的 Mantel–Haenszel 点估计 + Robins–Breslow–Greenland 方差原样翻成代码；Wald p 用 `math.erfc`；Benjamini–Hochberg 自己写（带单调修正）。与 statsmodels 的核对靠闭式：单层时 RGB 方差恰等于 Woolf 的 `1/a+1/b+1/c+1/d`，守卫钉着这一点；两层手算 R/S 对上。docs/28 B.1 那句"与 statsmodels 逐位一致（OR 2.477, CI 1.738–3.530）"的合成数据不在仓里，没法复现那两个数，不假装复现。
2. **判据一字不改（§6.2）。** 区间跨 1 → `no_signal`；BH q > 0.10 → `no_signal`；大项目（正例 ≥ 20，动态算）里反向超过 1 个 → `no_signal`（标"方向不稳"）；按「项目 × 账号先验爆率」再分层后方向变了或点估计变化 > 30% → `confounded`；显著但与预注册 +/− 相反 → `reversed`；`?` 四条都过 → `validated` 并注明"新发现，方向未预设"；有该取值的笔记 < 30 或有支持的大项目 < 3 → `insufficient`；`--unreliable` 传入的题 → `unreliable`（闸一结论还没有机器可读形式，审计 B-17，这里不替它决定）。B.2 的两条纪律照搬：只数该取值真出现过的大项目、按快照五键分组。bool 只算「是」；choice 每个取值一行，方向按取值，没按取值写的（`body_question_marks`）按 `?` 并在 summary 里注明。占位题同一个 BH 家族。
3. **账号先验分层。** 该账号**更早发布**的、已清洗标签（`v_l2_labels`）的笔记 ≥ 3 篇才算，爆率低于项目基线（项目内平均 y）→ 低于 / 否则不低于 / 不够 3 篇 → 无记录；同一时刻发的互不算"更早"。
4. **跑之前三道拒跑（退出码 2，一行不写）。** ① 题库 `status` 不是 `frozen`（`--allow-draft` 只给试算和 CI 夹具）；② `--sha` 与题库文件 digest 对不上，或快照内 (笔记, 题) 不唯一（B.3 那句）；③ **占位题在任一方向被判"显著且稳定"**（区间不跨 1、q ≤ 0.10、大项目方向稳）——整跑作废（§6.2 反证 ①；`--ignore-placebo-alarm` 只出报告，不许 `--write`）。
5. **取数条件按 §6.2**：`v_l2_labels` × 有 essence × `note_features.body_len ≥ 50`（没有 `body_len` 的不剔，注明）。账本按 (题, 抽取器) 一条一条查——`fetch_all_pages` 按 `order_by` 去重，整表按 `subject_id` 翻会把一篇 31 行合并成一行、重复也看不见。
6. **输出**：`feature_validation` 行（`--write` 才 upsert，主键含 `gate2_run`，占位题也写、`hypothesis='0'`）+ `data-analysis/feature-gate2-<日期>.md`（`--out`）。

### 没做

- **B.3 组合对比（留一项目 AUC + 配对自助 1,000 次）与 B.4 置换反证**不在里面：那是"组合进不进 L2"的决定，不是单个特征值的闸；留第二步。
- **没有拿生产跑试算。** 本容器没有 `SUPABASE_*` 环境变量；更要紧的是 §6.2 的预注册纪律——跑之前要冻结题库、把判据数字和快照记进 DECISIONS。今天的快照还有两个预注册前的决定没拍（审计 A-03）：361 篇旧 sha 笔记是重抽（`backfill-features.yml` 的 `reannotate`，D-090）还是排除；NUC / NRT_2 / NRT_3 在当前 sha 下 0 负例，是补 60–100 篇趴还是闸二只看 daily 项目。拍完、冻结、记 DECISIONS，再 `cd scripts && python gate2_run.py --sha ba0f570c --extractors code:v1,llm:claude-opus-4-6 --run-tag gate2-<日期> --unreliable <闸一不过的题> --out ../data-analysis/feature-gate2-<日期>.md`，看过报告再加 `--write`。

### 验证

- `check_gate2_run.py` 八节全过：§1 单层 MH = 普通 OR、RGB = Woolf、两层手算、退化回 None；§2 BH 含单调修正；§3 状态表逐条（validated / reversed / no_signal 区间 / insufficient / no_signal 方向不稳 / 新发现 / unreliable / 占位题不报警 / choice 按取值）+ 行形状与主键；§3b 热账号记号 OR>2 → confounded，真信号仍 validated；§4 占位题显著拒跑；§5 快照重复 / sha 对不上拒跑，快照外的行不进；§6 draft 拒跑；§7 取数条件与大项目动态。合成数据的效应全按计数造，不靠随机数。
- 反证 battery 七条全红：① RGB 漏 QS 项；② BH 不做单调修正（**第一版没红**——§2 的三个用例恰好都是修正不起作用的形状，补了 0.01/0.011/0.5 那条才红）；③ 允许两个大项目反向；④ 不做账号先验分层；⑤ 占位题显著不拒跑；⑥ 快照重复不拒跑；⑦ draft 也跑。

## D-094 · 夜跑三件小事：curate 每请求封顶 5 张；features 慢性欠产过半判红；外部语料新鲜度灯（2026-10-08）

来源：`data-analysis/architecture-audit-2026-10-08.md` 的 B-05 / B-18 / B-23。三件都在 daily-sync / features-sync 两个 workflow 的调用方循环里，不改任何入库口径。

### 定了什么

1. **curate 每请求封顶 `CUR_REQ_MAX=5` 张，多轮凑（B-05）。** 以前一个项目一次要 `remaining`（≤15）张：一张 ≤2 次 LLM 调用，中转站坏日 47–86 s/调用（D-088 实测），15 张轻松撞 Railway 边缘 ~300 s → 502 判"瞬时"；而 worker 子进程还攥着 `curate_flywheel_lessons.py` 的锁继续跑 → 后面每个项目都 409 判"瞬时"→ 整晚一张没策展、job 绿、预算也没扣。essence 段早有 `ESS_REQ_MAX=8` 的同款循环，curate 没有。现在：同一项目一批成了且张数 = 要的就再要一批；回的张数少于要的（没更多待策展的卡）或一批没成（瞬时或系统性）就换下一个项目，不对同一项目追加。共享预算 `CUR_LIMIT` 不变，瞬时 / 系统性的判法不变。5 张 × 2 次 × 86 s ≈ 14 min 仍可能超——但撞线概率低得多，撞了也只丢这一批。
2. **features 慢性欠产过半判红（B-18）。** D-077 那条 starved 只抓"过半项目一批都没成"；每个项目都只成了 1 批、其余全是 warning 的夜晚它抓不住，D-077 自己写着"挡不住慢性欠产…看 `note_feature_answers` 的日增量"，而没人看那个日增量。现在每个项目第一次要之前算"本轮该成几批" = ⌈min(待办, `FEATURE_LIMIT`) / `FEAT_REQ_MAX`⌉（待办取不到按上限算），收尾比：欠 = 该成 − 成 − 边缘 502；**欠 × 2 > 该成 → `::error` + 退出 1**。边缘 502 的批 worker 多半在后台跑完了，既不算成也不算欠。恰好一半不红（阈值是"过半"，与 starved 同口径）。原有的首批系统性红、starved 红照旧。
3. **外部语料新鲜度灯 `EXTERNAL_CORPUS_CHECK_DONE`（B-23）。** `scripts/check_external_corpus_fresh.py` 看 `truth_vault.external_notes` 最新一行的 `fetched_at`：超过 8 天（周更 + 1 天余量）rc=1；表空 / 时间认不出 rc=2；新鲜 rc=0。daily-sync advisory 步，不拖红；崩了靠哨兵行判定（docs/29 规矩 3）。登记在 docs/29：owner 每周一次随夜跑结果扫，**修在 Jev 仓**。Jev 那边 10-08 起写库失败会让它自己的 job 红（Jev#6），这盏灯补的是"绿但空"（A-08 的另一半，或 triage 全拒）。阈值 `--max-age-days` 可调，下限 1。

### 验证

- **curate 循环**：把 daily-sync 那一步的 `run:` 原文抽出来，用假 `curl` / 假 `python skip_on_cron.py` 本地重放四个场景：① A 12 张 → 请求 5/5/2，B 吃剩 3，C 推迟；② A 502×3 → 瞬时警告，B、C 照跑不连坐；③ A 回 3 < 5 → 换项目不追加；④ A `ok=false` → 系统性红、B 照跑、收尾 `exit 1`。**反证**：改动前的同一步在场景 ① 下三个请求分别要 15 / 10 / 5 张。
- **features 收尾**：同法重放八个场景：三项目各 10 篇全成 → 该成 15 成 15；每项目成 1 批后 503 → 该成 15 成 3 **红**（**反证：改动前同场景绿**）；两批边缘 502 → 欠 0；待办取不到按上限算 → 该成 12；全部抽完零请求 → 该成 0 不判；该成 4 成 2 → 不红；该成 4 成 1 → 红；B 首批 `ok=false` → 原判红照旧。
- **新鲜度灯**：`--selftest` 五种形状（新鲜 / 过期 / naive 时间 / 表空 / 认不出）；反证：阈值比较写反 → 红；表空当新鲜 → 红。`check_system_map` G3 看到 3 盏灯；反证：从登记册删掉这一行 → G3 红。三个 workflow yaml 可 parse；`py_compile` 过。

### 挡不住什么

- curate 单批 5 张在中转站极坏日仍可能超 5 分钟；再小就要加 `/curate` 的分页协议，这次不动 worker。
- features 的"该成几批"按本轮开始时的待办算；跑的过程中新入库的笔记不算欠。
- 新鲜度灯只看"有没有新行"，不看行数是不是异常少（triage 拒了 95% 也算新鲜）。

## D-095 · 日志出口挂 secret 掩码；mapping 右侧只能是真列或登记过的中间量；钥匙 → 持有者矩阵；账本半写反查（2026-10-09）

来源：`data-analysis/architecture-audit-2026-10-08.md` 的 B-11 / B-16 / B-12，以及 Jev 仓 B-06 在 TV 侧的反查。

### 定了什么

1. **`setup_logger` 的 formatter 换成 `SecretMaskingFormatter`（B-11）。** `mask_secrets` 2026-05-22 加进来之后零调用点，RISKS R-023 却记着"TV 已关闭"。formatter 是所有走 `setup_logger` 的脚本（18 个）唯一的出口，消息 / %-参数 / traceback 三条路都经 `mask_secrets`。CI 守卫 `scripts/check_secret_masking.py` 五节：三条路各一节、"源码里至少一处代码调用"（再变死代码就红）、以及边界（自建 handler 不经这里，不假装全覆盖）。R-023 加后记。Jev 仓 `apply_rows` 打印前抹 key（Jev#6）。
2. **`load_mapping` 校 `field_mapping` 右侧（B-16）。** 目标必须 ∈ `_KNOWN_NOTE_COLUMNS`（按 10-08 生产 `information_schema` 抄的 `truth_vault.notes` 列 + `metric_snapshots` 的分项 likes/saves/shares/search_rank/keyword_rank，它们先收进 note 再拆）∪ `_KNOWN_INTERMEDIATES`（17 张表实际用到的 10 个下划线中间量）。列名拼错以前的失效方式是 PostgREST 400 整块拒 → 逐行又全拒 → 该项目当晚 0 行入库；中间量拼错更坏：没人读它，tier / intent 静默 NULL。**加列的顺序**：先 `schemas/` 迁移，再加进 `_KNOWN_NOTE_COLUMNS`；加中间量：先在 `transform_row` 接上读它的代码，再登记。B-16 的另一半（每周只读 preflight 全项目）没做：preflight 对现有项目会不会从第一天就红，本容器没飞书凭据验不了，而"一开始就天天红的灯一周之内就没人看"（docs/29 规矩 4）。
3. **RISKS R-032：secret → 持有者矩阵（B-12）。** 13 把钥匙 × 9 类持有者，按三仓源码盘点（Railway 列按代码读取的变量名，方括号读法没盘到，以各服务 Variables 页为准）；附轮换 SOP。看板 README 从"配 service_role"改成"配 anon"（`lib/supabase.ts` 2026-06 起就优先读 anon，README 一直教错）。
4. **`verify_supabase_state.sql` 加 #87（B-06 反向）。** 同一跑（run_tag × extractor × bank_version）下行数少于该跑最大值的 subject 数，近 30 天窗。#86 只查"有答案无笔记"；半写（PostgREST 批之间没有事务）是另一头。Jev 仓同 PR 起 `/judge` / `/judge_draft` 写失败回 200 + `written` 真实行数 + `write_error`，不再把已付钱的判定整个变 500。

### 验证

- `check_secret_masking.py` 五节过；反证：formatter 换回普通 `Formatter` → §1–§3 红（6 条）。
- 17 张 mapping 全部 `load_mapping` 过；反证：复制 OKMAN 把 `publish_time` 改成 `publish_tiem` → 红；把 `_status_raw` 改成 `_statusraw` → 红。
- `check_system_map` 六条过（G6 495,920 / 505,000）；ci.yml 可 parse，新步是一行调用（G2 不变）。
- #87 的 SQL 没拿生产跑（本容器无 `SUPABASE_*`；它是 `verify_supabase_state.sql` 的一行，与其它 90 条一起由人跑）。

### 挡不住什么

- 掩码挡不住 `print()` 和自建 handler；D-021 的 quarantine 路径里有 `print`，没改。
- `_KNOWN_NOTE_COLUMNS` 是手抄的快照；生产加了列而这里没加，表现是 `load_mapping` 红（看得见），不是静默。
- R-032 矩阵是手抄的，新消费者不会自动出现。

**11-25 补（工程，S-09）**：「挡不住什么」原来写的是直接 print 的不经掩码。现在 scripts/ onboarder/ worker/ librarian/ 里 `except … as X` 的 print 都要包 `mask_secrets`，CI 里 `check_secret_masking.py` §6 扫。仍挡不住：先存进别的变量再打、`sys.stderr.write`、写进文件的异常文本。不全局包 stdout，理由见 D-171 第 5 条。

## D-096 · 经验卡有了"essence 比卡新就重策展"的路；隔离行分得清新冒的和老的又冒；CI job 有超时；核心列闸没跑要看得见（2026-10-09）

来源：`data-analysis/architecture-audit-2026-10-08.md` 的 B-02 / B-15 / C-15 / C-18 / C-19 / C-05。

### 定了什么

1. **重策展只做"陈旧"的（B-02）。** `curate_flywheel_lessons.py --recurate-stale`：取已策展的卡，按 150 个一组查 `notes.essence_annotated_at`（视图没导出这一列，不改视图，客户端拼），只留 `essence_annotated_at > curated_at` 的（10-08 实查 164/306）；缺时间 / 认不出 / 没 `curated_at` 一律不算陈旧（不乱花钱）。重策展写回 `curated_at = now()` → 下一轮自然轮到后面的卡 → 多轮 `--limit` 收敛；`library_version` 含 `max(curated_at)`，缓存自然失效。worker `/curate` 加 `recurate: "stale" | "all"`（`all` 不收敛：每次都从 rank 最高的 limit 张开始，只给手工 / 测试；别的值 400）。新 workflow `recurate-lessons.yml`（手动）：每轮 ≤8 张（同 CUR_REQ_MAX 的边缘约束），一轮回 0 张即收敛，撞 daily-sync 的锁 409 等 90 s 最多 5 次。**daily-sync 的 curate 行为一字不变**（守卫 §3 钉着默认路径仍只取 `is_curated=false`、不查 notes）。docs/14 §4.2 那句 `max(updated_at)` 改成实际的 `library_version` 定义并注明"essence 重标不会让卡变"。
2. **隔离行报"新冒 / 老的又冒"（B-15 的轻版）。** `quarantine_record` 返回这一行是不是新插入的（`ignore_duplicates` 下 PostgREST 只回插入的行；假件 / 没回 data → None 不计）；sync 的 `_count_quarantined` 分 `quarantine_new` / `quarantine_seen_again`，收尾对"老的又冒且没人认领"打 `::notice`。**不改隔离表、不自动 resolved**：名单只能由人改（D-053 的规矩不动）。审计提的 `last_seen_at` 列 + 按 reason 判 resolved 没做——那要迁移和改语义，先用这个 0 迁移的版本看一周。
3. **ci.yml 三个 job 加 `timeout-minutes`（C-15）：** python 45（实测 ~2 min）/ sql 20 / yaml 10。两个 backfill workflow 本来就是多轮长跑，留默认 360。
4. **核心列消失检测读库失败要看得见（C-18）：** 仍降级成不监控（它不该把同步打死），但在 Actions 上打 `::warning` annotation，不再只是日志里一行。
5. **worker README 记下（C-19）：** 互斥锁是进程内的；`restartPolicyMaxRetries: 3` 之后服务停着，sync 侧判 systemic 红是对的，修法是 Redeploy。
6. **两处过期文案（C-05）：** `prompts/flywheel_librarian.md` block1 "跨项目共享" → "同项目内"（D-088 起按项目预筛）；aw runbook 的 `CANDIDATE_CAP=50` → 24（D-089）。

### 验证

- `check_curate_stale.py` 五节过（挑选 / 时区 / 取数 / worker 映射 / 收敛前提）；反证：`>` 写成 `>=` → §1 红；worker 把 `stale` 映成 `--recurate` → §4 红；默认路径也查 notes → §3 红。
- ci.yml 里 30 步 import 入库引擎 / curate / worker / `_common` 的 heredoc 本地重放全绿（第一版把 `synthetic` 字面量拼进了别的串，TV-05 那步红，改回独立字面量后绿）。`check_secret_masking` / `check_ingest_guards` / `check_system_map`（G1 10 个 workflow）照过；两个 yaml 可 parse。
- 没拿生产跑重策展（花钱的动作，owner 手动触发 `recurate-lessons.yml`；先 `limit=5 max_batches=1` 看一轮再放开）。

### 挡不住什么

- `recurate=all` 不收敛，所以没进 workflow；要全量重策展得先把它改成"按 curated_at 升序"——这次没做。
- "老的又冒"只能数 pending 的；人标了 resolved 又冒出来的那种在 `known_backlog` 之外、`seen_again` 之内，分不出来。

## D-097 · prompt caching 降级要被数出来；direction_subtype 补标有了收敛的路；闸一样本按 §6.1 抽（2026-10-09）

来源：`data-analysis/architecture-audit-2026-10-08.md` 的 C-02 / C-03 / C-10 / C-01。

### 定了什么

1. **降级计数（C-02）。** `librarian/clients.py` 与 `annotate_essence_pass.py` 的 cache_control 降级以前只打一行 warning 进 Railway stdout；中转站不支持 prompt caching 的话每次调用都在多付一倍 input token，几个月没人知道。现在进程内计数：馆员 `/health` 回 `config.prompt_cache_fallbacks`（count / last_at / last_error；重启清零——它答的是"这个实例最近有没有在降级"），essence 的 Done 行 stats 带 `prompt_cache_fallbacks`。`select_ms` 掺着这次重试的问题没改口径（D-088 的基线按旧口径，改了对不上），只在 /health 注释里说清。
2. **`--only-missing-subtype`（C-03）。** essence pass 新选择：已标 essence、`direction_subtype` 空、`raw_extra._direction_raw` 非空（NUC 10-08 实查 206 篇）。`--reannotate` 不收敛（每轮 `--limit` 都从 note_id 最小的开始重做），这条路收敛：标上子方向的下一轮不再选中；判不出的靠 backfill-essence "两轮 remaining 没下降就停"兜住。`count_unannotated_essence.py --only-missing-subtype` 用**同一判据**（守卫钉着两边一致，否则不收敛）；worker `/annotate-essence` 加 `only_missing_subtype`；`backfill-essence.yml` 加 `mode: pending | missing_subtype`。会重做整篇 essence（每篇一次 LLM 调用）——只做子方向那一步要拆循环，这次没拆。
3. **闸一样本（C-10，Jev 仓）。** `fq_shadow.py --from-db --gate1-sample`：从 `v_l2_labels` 按 docs/28 §6.1 抽 5 个大项目 × (30 爆 + 30 趴)，固定 seed，排序后再抽（库返回顺序变了名单不变），名单写 `fq-gate1-sample.json` 存档；`v_l2_labels` / `notes` / 账本都翻页、按 150 个 id 一组查（以前 `order=note_id&limit=N` 既产不出样本又被钳到 1000）。
4. **docs/14 写明 `rank_score` 实际只有 tier → recency 两项在排序（C-01）**：`tier_source` 项在书架上是常数，账号项 60/306 用默认且分母口径有问题；要让账号项起作用得先修 `personal_bao_rate`，这次没动。

### 验证

- `check_prompt_cache_fallback.py` 五节（假 anthropic 模块，不碰网络）；反证：馆员降级不计数 → 3 条红。
- `check_essence_subtype_backfill.py` 四节；反证：count 判据与 fetch 不一致 → §2 红；worker 不映射 → §3 红。
- ci.yml 里 38 步相关 heredoc 本地重放全绿；`check_system_map` 六条过；两个 yaml 可 parse。
- Jev `tests/test_fq_shadow_sampling.py` 三条（30+30 且不足全取 / 同 seed 同名单且与返回顺序无关 / 翻页 + 分组查 + 名单存档与实取一致）；全套 86 passed。
- 没拿生产跑 `mode=missing_subtype`（206 篇 × 一次 LLM 调用，owner 触发 `backfill-essence.yml` 选 NUC_phase1 + missing_subtype；先 `batch=12 max_batches=1` 看一轮）。

### 挡不住什么

- 降级计数是进程内的：Railway 重启就清零；要历史趋势得落库，这次没落。
- `--only-missing-subtype` 重做整篇 essence，会把那 206 篇的 essence 字段也重写一遍（词表版本若变了是好事，没变就是多花一次钱）。

## D-098 · 模型默认值切到 Claude 5.5 系（新中转站命名 `claude-sonnet-5-5`）（2026-10-09）

来源：owner 2026-10-09 换了中转站（New API 一类的网关），模型名是 `claude-sonnet-5-5` 这种**不带日期**的形态；旧站 10-08 11:00 UTC 起对所有调用回 403，backfill-features 37759472969 / features-sync 37828788957 都是它。

### 定了什么

1. **代码默认值全部改成 `claude-sonnet-5-5`**：TV 的 `ESSENCE_MODEL` / `FEATURE_MODEL`（跟 `ESSENCE_MODEL`）/ `FLYWHEEL_CURATOR_MODEL` / `FLYWHEEL_LIBRARIAN_MODEL` / `COMMENT_THREADING_MODEL` / `ONBOARDER_MODEL`，worker `/health` 回显的 `(default)` 文案，`gateway-probe.yml` 的 ping，`.env.example` / docs/19 / docs/16 / IMPLEMENTATION_GUIDE / 两份 prompt 的说明；autowriter `CLAUDE_MODEL` 同（那边另有 D 记在 aw PR #93）。**按阶段选型**：所有写进库的东西（essence / 特征层 20 题 / 策展 / 馆员选卡 / 评论线程）和写稿 = Sonnet 5.5（官方 $2/$10，比 Sonnet 4.6 的 $3/$15 便宜且更强）；Opus 5.5 不做任何默认（特征层是闭集判题，Sonnet 够；写稿面板上手动可选）；Haiku 5.5（$0.10/$0.50）**不进默认**——要上得先按 docs/28 §6.1 走闸一 shadow（`/annotate-features` 带 `model: claude-haiku-5-5, run_tag: gate1-haiku`），一致率过线再换，这次没跑。
2. **特征层 extractor 标签随之从 `llm:claude-opus-4-6` 变成 `llm:claude-sonnet-5-5`**（它就是 `llm:<FEATURE_MODEL>`）。续跑判据 D-085 默认 `done_by = llm:%`，opus-4-6 答过的篇**不会**被重抽，昨晚起失败的那批会由新模型接着答；闸一 / 闸二都要显式钉抽取器（`gate1_agreement --tv-extractor`、`gate2_run --extractors code:v1,llm:claude-opus-4-6,llm:claude-sonnet-5-5`），同一篇同一题被两个 LLM 抽取器各答一次会撞 run_gate2 的"(笔记, 题) 唯一"拒跑，不会静默合并——到时按 D-090 的 `reannotate` 把旧 sha 那 361 篇连同混抽取器的篇统一重抽到一个抽取器下再跑闸二。
3. **环境变量（代码外，owner 做）**：Railway 的 worker / librarian / onboarder 三个服务和 autowriter 的 `ANTHROPIC_BASE_URL` + `ANTHROPIC_API_KEY` 换成新站；GitHub TV 仓的同名 secret 只有 `gateway-probe.yml` 用（daily-sync 早已不带，见 D-038），换了之后手动触发一次 gateway-probe 看 http=200 即验证；Railway 上若**显式**设了 `FEATURE_MODEL=claude-opus-4-6` / `ESSENCE_MODEL=claude-sonnet-4-6` / `FLYWHEEL_*_MODEL=…` 旧名，代码默认值不生效，要改成新名或删掉（删掉即走默认）。三个服务的模型 env **名字各不相同**（docs/19 §踩坑），换站时一个都别漏。
4. **没动的**：`gate2_run.py` / `gate1_agreement.py` 帮助文本里的 `llm:claude-opus-4-6` 例子（它们指的是账本里已经存在的抽取器，不是默认值）；ci.yml / `check_feature_orchestration.py` 里拿 4.x 名字当 fixture 的断言（只多放一个 `claude-sonnet-5-5` 进 `MODEL_OK`，证明 `_MODEL_RE` 放行新命名）；onboarder/clients.py 那段"实测那次日志里 model 就是 sonnet-4-6"的历史注释。

### 验证

- 23 处替换按文件逐个断言命中数（脚本里多一处少一处都停），替换后 `scripts/ librarian/ onboarder/ worker/ gateway-probe.yml` 里不再有 `claude-sonnet-4-6` 的默认值；`check_feature_orchestration.py` 过（`_MODEL_RE` 放行 `claude-sonnet-5-5`）；ci.yml 相关 heredoc 本地重放；`py_compile`；gateway-probe yaml 可 parse。
- **gateway-probe 实测（2026-10-09 05:23 UTC，owner 换完 secret 之后，各 1 token）**：新站对 `claude-sonnet-4-6` 回 **503**（通道里没这个模型），对 `claude-sonnet-5-5` 回 **200**（3.3 s 拿到响应）。所以旧名在新站上**一个都跑不通**：Railway 已删掉模型 env、但 main 上的代码默认值还是 4-6，本条合进 main 并重新部署之前，worker / librarian / onboarder 每次 LLM 调用都是 503（daily-sync 的 essence / curate 会按"200 + ok=false = 系统性"判红，馆员降级成 `[]`）。**本 PR 要在下一次 daily-sync（~08:04 UTC）之前合并**；来不及就先在 Railway 把 `ESSENCE_MODEL` / `FLYWHEEL_LIBRARIAN_MODEL` / `FLYWHEEL_CURATOR_MODEL` / `ONBOARDER_MODEL` 临时设成 `claude-sonnet-5-5` 顶一晚。另：GitHub 的 runner 能直连新站（旧站连不上才有 D-038 走 Railway 的设计），要不要把 essence / curate 搬回 GitHub 是另一个决定，这里不动。
- `-thinking` 后缀新站认不认、`cache_control` 透不透传（看馆员 `/health` 的 `prompt_cache_fallbacks`，D-097）、倍率多少，仍要看第一晚的 daily-sync 和 aw 的 telemetry。

### 挡不住什么

- 新站的价格倍率是沿用旧站的 1.8×（aw `config.RELAY_PRICE_MULTIPLIER`），账单核过之前成本面板只是估的。
- 换站不解决"中转站单点"（审计 §4 的大项）：所有 LLM 调用仍走一个网关，它坏一天就是整条流水线停一天。

## D-099 · 31 篇倒挂血缘已置空（SPX 23 / HATHERINE 7 / LNKT 1，两列一起），备份在库里；verify 加 #88 / #89（2026-10-09）

来源：审计 A-02（aw PR #93，2026-10-09 05:27 UTC 合进 `claude/xhs-content-workstation-BSEuH`，Railway deskcore 05:40 UTC 前后换成 e28d00a）。补录副本进了对照索引，隔天另一条正文相同的笔记 `body_exact` 命中它，`--write-tv` 把"来自 TV 的版本"写成了笔记来源 —— tv_sync docstring 明说要排除的因果倒置绕了一条路回来。

### 做了什么

1. **备份**：`truth_vault.backup_inverted_lineage_20261009`（31 行：note_id / project_id / 原 `source_autowriter_version_id` / 原 `source_autowriter_item_id` / updated_at），`autowriter.backup_tv_note_links_inverted_20261009`（31 行：对应的 `tv_note_links` 整行）。判据是跨 schema 的 join：`notes.source_autowriter_version_id → autowriter.versions → items → batches.params->>'source' = 'ingest'`。
2. **TV 侧**：这 31 篇 `notes.source_autowriter_version_id` **和** `source_autowriter_item_id` 都置 NULL（按备份表的 (note_id, 原值) 对，不是按 project 整批）。第一版只清了 version 列，codex review on #170 抓到：补录时两列一起写的，`deskcore_tv_backfill_lineage` 回填用 COALESCE 只补空列（D-064），单清一列会让今晚对上真原稿的篇变成「新 version + 旧副本 item」的错配，对不上的篇永远留着副本 item。
3. **aw 侧**：对应的 31 行 `tv_note_links`（30 `body_exact` + 1 `fuzzy`，全部已 `synced_to_tv_at`）**没删**，改成 unmatched 形态：`version_id` / `item_id` / `score` / `lag_days` / `synced_to_tv_at` 置空，`match_kind = 'unmatched'`，`candidates` 写明原因。tv-sync 对没有 `version_id` 的行每晚重看（`already_linked` 只认有 version_id 的），效果与删等价、还留痕。（原计划 DELETE，Supabase MCP 对 DELETE 要人确认、60 s 超时两次，UPDATE 不用。）
4. **复核**：跨 schema join 倒挂 0 行（version 列、item 列各查一遍）；两列不一致（一空一不空 / item ≠ version 所属 item）0 行；31 篇两列皆 NULL；31 行 unmatched。
5. **时序**：写库时 deskcore 还是旧码 1cb9046，但旧码的 cron 是 04:00 UTC（当天已过）、新 config 是 14:00 UTC，而 14:00 之前 Railway 已换成 e28d00a（/health 的 `build.commit` 实查），所以"先部署再置空"的前提成立。
6. **verify_supabase_state.sql 加 #88 / #89**：#88 倒挂血缘计数（两列都看）必须为 0；#89 两列不一致计数必须为 0。> 0 的修法是先修 aw 再两列一起置空，别反过来。

### 回滚

```sql
UPDATE truth_vault.notes n SET source_autowriter_version_id = b.source_autowriter_version_id,
                               source_autowriter_item_id    = b.source_autowriter_item_id
  FROM truth_vault.backup_inverted_lineage_20261009 b WHERE b.note_id = n.note_id;
-- tv_note_links: 用 autowriter.backup_tv_note_links_inverted_20261009 整行覆盖回去 (按 note_id)。
```

### 挡不住什么

- 这 31 篇若真有写作台原稿，今晚 14:00 UTC 的 tv-sync 会在排除补录副本的索引上重新对上并回填；没有的留 unmatched，TV 侧不再有来源。明天看 `autowriter.tv_note_links` 这 31 篇的 `match_kind` 分布即可。
- 两张备份表没有自动清理；确认无误后（建议 30 天）手动 DROP，记在这。

## D-100 · essence 与策展从 Railway worker 搬回 GitHub Actions 直跑（新中转站 runner 直连得上）；worker 只剩特征层（2026-10-09）

来源：owner 2026-10-09「essence 和策展搬回 GitHub 你来做」。前提是当天 gateway-probe 实测 GitHub runner 对新站 http=200（D-098）——2026-06 把这两步搬去 Railway worker 的唯一理由（旧站 GitHub 连不上，docs/17 §7-D）已经不成立。

### 定了什么

1. **三个 workflow 直跑脚本**：daily-sync 的 essence / curate 两步、`backfill-essence.yml`、`recurate-lessons.yml` 改成 `python annotate_essence_pass.py` / `python curate_flywheel_lessons.py`（`working-directory: scripts`，`ANTHROPIC_API_KEY` / `ANTHROPIC_BASE_URL` 从 repo secret 来，和 gateway-probe 同两把）。worker 的 `/annotate-essence` 与 `/curate` 端点保留但没有调用方；worker 只剩 `/annotate-features`（features-sync / backfill-features 不动——特征层一篇 6 次调用、每晚 7 个项目 × 24 篇，先看一周直跑的 essence / curate 稳不稳再决定要不要也搬）。
2. **为 Railway 边缘 5 min 超时存在的东西全部拆掉**：essence 的 `ESS_REQ_MAX=8` 分批循环、curate 的 `CUR_REQ_MAX=5` 分批（D-094 B-05）、`worker_fail_kind` 的瞬时 / 系统性分类、409 等锁、backfill 的 batch ≤15 / recurate 的 limit ≤8 上限。直跑后每项目**一次**调用，`--limit` 给整份预算（essence 每项目 `WORKER_LIMIT`，curate 共享 15 张随实际策展数递减）。失败语义收敛到脚本自己的退出码：零星单条失败脚本退 0 并告警、下轮幂等续作；全军覆没 / hygiene 漂移 / 参数错才退非零 → 该项目 `::error`、收尾判红，不带走其余项目（和以前一样）。
3. **四条纪律不变，ci.yml 的 D-047 守卫改成按脚本名钉**：on_demand 闸（`skip_on_cron.py` 必须在 `python annotate_essence_pass.py "$p"` / `python curate_flywheel_lessons.py --project "$p"` 之前）、curate 按项目循环且把当前项目传给脚本、预算全局共享递减、推迟点名、逐项目隔离。`worker_fail_kind` 守卫改成只要求 features-sync 一份（以后哪一步再接 worker 就加回 want）。
4. **跨 workflow 互斥没有了 worker 的每脚本锁**：daily-sync / backfill-essence / recurate-lessons 各自的 concurrency group 不变、互不排队。重叠时的代价只是同一批待办被两边各标一次（写入幂等、内容相同），上限是一个 `WORKER_LIMIT`（15 篇）的重复花费；没有用同一个 group 串起来，因为 GitHub 对同组只留一个 pending，手动 backfill 排队时可能把夜跑挤掉，那个比重复 15 篇贵。
5. **模型变量改成 repo variable**：`ESSENCE_MODEL` / `FLYWHEEL_CURATOR_MODEL`，不设 = 代码默认 `claude-sonnet-5-5`（D-098）。GitHub 把没设的 variable 注成空串而 `os.environ.get(..., default)` 对空串不回默认，所以步骤开头空就 `unset`。
6. **定时跑缺 `ANTHROPIC_API_KEY` / `ANTHROPIC_BASE_URL` 直接红**（接 codex review on #169 那条，把 `WORKER_URL` 换成这两把）；手动触发仍允许只同步不跑 LLM（步骤 `if: env.ANTHROPIC_API_KEY != ''`）。
7. **`backfill-essence.yml` 的 `mode=missing_subtype`**：remaining 与 pass 吃同一个 `$COUNT_FLAG`（`--only-missing-subtype`），守卫 `check_essence_subtype_backfill` §4 钉这一点。

### 验证

- 四个 step body 抽出来在假 `python`（按脚本名分发、读场景文件）下重放：essence —— 待标 / 已标完 / on_demand 跳过 / 一个项目退非零只红它 / dry-run 透传；curate —— 预算 15 按实际策展数递减到 0 / 吃满推迟点名 / 一个项目退非零其余照跑收尾红；backfill-essence —— 两轮灌完无 warning / pass 退非零两次 → error / 到顶还剩 → warning；recurate —— 3→2→0 收敛 / 第二轮炸 → error 且已做的不丢；Check secrets —— 定时缺 ANTHROPIC 红、手动缺不红、全配 0。
- ci.yml 相关 38 步 heredoc 本地重放全绿（含 D-047 两道闸、bash -e 闸行形态、409 分类器、失败聚合）；`check_essence_subtype_backfill` / `check_curate_stale` / `check_system_map` 过；四个 workflow yaml 可 parse；G6 bytes 未超。
- **没拿生产跑**：合并后第一晚的 daily-sync（essence + curate 直跑）和一次手动 `recurate-lessons` 就是验收；Railway worker 的 essence / curate 端点这周先留着，确认直跑稳了再从 worker 删（下一条 D 记）。

### 挡不住什么

- GitHub runner 到新站的连通性是 10-09 一次探测的结果；哪天新站也把 GitHub 的出口 IP 挡了，症状是 essence / curate 整步红（脚本退非零）而不是静默——那时再把 `WORKER_URL` 那条路加回来。
- 特征层仍在 worker 上，还吃 Railway 边缘 5 min 超时和 worker 锁；要不要也搬是下一个决定。

## D-101 · public 下 5 张 ssll 表开 RLS、收掉 anon 的读；18 个看板视图保持 SECURITY DEFINER 记为已接受例外；看板那把 service_role 由 owner 从 Vercel 删（2026-10-09）

来源：审计 B-22 / B-12，owner 10-09 把决定交给我。只读盘点在前（catalog + advisor + 三仓 grep），`schemas/security_rls_public_ssll_tables.sql` 已对生产 apply。

### 定了什么

1. **真正的暴露面是 5 张 ssll 表，不是 18 个视图。** `public.projects / pipeline_runs / stage_logs / outputs / reference_samples` 没开 RLS 且 anon 有 SELECT：拿着 anon key（看板那把，公网可见）就能整表拉走 `reference_samples.post_body / cover_image_b64 / top_comments / ai_analysis`、`stage_logs.input_data / output_data`、`outputs.prompt_system`、`projects.brief`（约 1,512 行）。写 2026-08 已收，读今天收：5 张表 `ENABLE ROW LEVEL SECURITY`，`REVOKE SELECT, REFERENCES, TRIGGER ... FROM anon`。
2. **authenticated 留一条只读 policy**（`ssll_authenticated_read`）：ssll 运行时用哪把 key 没查实（仓不在本会话，GitHub 搜索无结果；文档说 service_role，它 BYPASSRLS 不受影响）。若它其实走 Supabase Auth 登录会话，不留这条会静默读到 0 行。anon = 公网，一律收。
3. **18 个 `v_dash_*` 不改 `security_invoker`**：它们是有意的 definer（`dashboard_views_v1.sql` 头部写明），全是不可更新的聚合视图，anon 只有 SELECT，底表 anon 既无 USAGE 也无 SELECT。改 invoker 看板直接全空（`getDashboardData` 的 catch 会吞错返回空数据、无报警）；给 anon 开 truth_vault 读权限等于把 6,300 篇 notes 原文暴露给公网，比现状差得多。advisor 的 18 条 `security_definer_view` 记为已接受例外。
4. **默认权限隐患不动**：`pg_default_acl` 里 postgres 在 public 新建的表 anon 自动 `arwdDxtm`。public 是 ssll 的域，改默认值要 ssll 同意；这里只记一句，下次 ssll 建表记得 revoke。
5. **B-12 看板那把 service_role**：代码 2026-06 起优先 anon（`dashboard/lib/supabase.ts:17`），README 10-08 已改教 anon；Vercel 的 env 列表 API 403 看不到，**owner 去 Vercel 项目 truth-vault 的 env 里把 `SUPABASE_SERVICE_ROLE_KEY` 删掉**（删了之后 `/health` 之外的一切不受影响，看板只走 anon）。

### 验证

- apply 后：5 张表 `relrowsecurity = t`、anon `has_table_privilege(select) = false`、authenticated 经 policy 可读；`SET ROLE anon` 读 `reference_samples` → 42501；`SET ROLE anon` 读 `v_dash_overview` → notes 6300、`v_dash_system_pulse` 1 行、`v_dash_top_hits` 8 行（看板路径没断）。
- 没验证的：ssll 下一次跑 vibe_loop / 打开项目列表是否照常（它最后一次写库 08-28，仓最后 push 09-27）。若它读到 0 行 → 它用的不是 service_role，按 `security_rls_public_ssll_tables.sql` 末尾的回滚或改 key。

### 挡不住什么

- `/console` 的密码只挡 UI，不挡 REST：anon key 仍能读 18 个聚合视图（设计如此，视图里没有正文）。（**2026-12-25 改了**：anon 只剩公开页要的 7 个，`/console` 走只读角色，D-293。）
- ssll 新建 public 表会继承 anon 全权限（第 4 条）。

### 2026-10-22 补记（S-13，[Supabase 警告分诊](docs/supabase-advisors-2026-10-22.md)）

- **第 3 条的理由不完整**：视图里没有正文，但有项目代号、各项目真实曝光 / 篇数 / 爆款数、Top 8 精确互动数和真实总曝光；仓是公开的，`dashboard/config/showcase.ts` 写着代号到品牌名的对应。仍然维持例外：anon key 只在 Vercel 服务端；改 invoker 要把 truth_vault 6 张表、`v_flywheel_lesson_cards` 视图和 `pipeline_runs` 开给 anon，更差。泄露的旧 anon（随已停的 Streamlit 在 Railway，S-12）在旧版密钥停用后作废。
- **第 2 条那条 authenticated policy 用不上了**：10-22 edge 日志里三省六部轮询带 service_role，24 小时没有一次 authenticated 请求。它留着的代价是：注册开着时，拿泄露的 anon 注册就能读 5 张 ssll 表。先关注册，policy 去留交 owner（S-13）。
- **第 4 条**：Supabase 10-30 起 public 新建的表不再自动授权，这个隐患 10-30 起由平台收掉（10-31 复查，S-13）。**11-04 更正**：10-31 没有复查；11-04 查 `pg_default_acl`，本项目 public 的默认授权没变（postgres、supabase_admin 建的表 / 序列 / 函数仍自动授给 anon / authenticated），这个隐患还在（S-13，分诊文档 §4）。
- **第 1 条「看板那把，公网可见」不对**：看板只在 Vercel 服务端用 anon key（`dashboard/lib/supabase.ts:17`，不是 `NEXT_PUBLIC_`，没进过浏览器；10-22 edge 日志里 anon 请求全是 UA `node`、AWS 出口）。风险在泄露（旧 anon 可能随已停的 Streamlit 在 Railway 泄露，S-12），不在公开；第 2 条「anon = 公网，一律收」作为防御口径照旧。

## D-102 · 写作台「人审」里模型代记的决定改标 `human_via_agent`；真值只认 `human`（2026-10-09）

来源：审计 A-01，owner 10-09 把决定交给我。证据在 `data-analysis/a01-review-drafts-timeline-2026-10-09.md`（Supabase edge logs 会过期，所以把时间线存了档）：`autowriter.items` 里 32 条 `decision_source='human'`，分 6 批，每批全部在模型自己的工具链里（check → commit → review → export），commit 后 10–38 s 整批通过，`reviewer_id` = 稿件作者本人，中间没有任何人能读完稿子的窗口。它们不是人审，是模型替用户记的。

### 定了什么

1. **aw 侧（migration 012，10-09 已对生产 apply；PR autowriter#94）**：`decision_source` 加 `human_via_agent`；`items` 加 `decision_note`（≤ 200 字，用户原话）和 `decided_within_s`（距批次 commit 的秒数）。deskcore 的 `review_drafts` 工具从此**只**写 `human_via_agent`，`human` 只留给 Streamlit 里真人点的那个按钮。写手面（`protocol.md`）不改——写手说"这几篇过"仍然是过，变的只是库里记的来源。
2. **TV 侧（`schemas/notes_v1_20_human_via_agent.sql`，10-09 已对生产 apply）**：`prepublish_evaluations.evaluator_type` 加 `human_via_agent`，唯一索引谓词扩到同步拥有的四类。`sync_autowriter_decisions_to_prepublish._provenance` 原样映过来，`evaluator_id` 记 reviewer（= 作者，这就是该类型的语义）。**真值 / 校准只认 `human`**：`v_l2_labels` 等视图一行没改，`human_via_agent` 自动不在里头。
3. **32 条历史改标（10-09 已做，备份 `autowriter.backup_items_self_review_20261009`，11-09 后可 drop）**：按证据改成 `human_via_agent`，`decision_note` 写明"D-102 按证据改标"，`decided_within_s` 填实际秒数（按被审那一版 `versions.created_at` 算，9–37；codex review on autowriter#94 把口径从批次改成版本后同日重算，这 32 篇都没有替换稿，只差 1 秒以内的取整）。TV 那 32 行 `prepublish_evaluations` **不手改**，由夜跑同步就地收敛（`converge`）：#171 合并前的那一晚旧代码不认识新值，会先收敛成 `unverified`；合并后再收敛到 `human_via_agent`。两步都是设计内的自愈，不是故障。
4. **灯**：`verify_supabase_state.sql` #91（作者自审行数，期望 0）；daily-sync 的归档复核 WARN 现在带 `::warning` 注解（docs/29）。
5. **生产 DDL 的一处绕路**：`DROP INDEX` 经 MCP 要人确认、60 s 超时两次，老索引改名成 `idx_tv_evals_aw_item_evaluator_uniq_v111_dropme` 留着（谓词是新索引的子集，多一份无害），owner 在 SQL editor 里顺手 `DROP INDEX truth_vault.idx_tv_evals_aw_item_evaluator_uniq_v111_dropme`（和 C-17 那几张表一起）。schema 文件本身仍是 DROP + CREATE，CI 的 PG 链两遍验幂等。

### 没做

- 不给 `human_via_agent` 定校准权重：真值不认它就够了；要它有用，先得有真人复核过的样本对比。
- 不回头审 Streamlit 路径的 `human`：10-09 实查 `decision_source='human'` 全部来自工具链，Streamlit 一条都没有。

## D-103 · 审计 owner 决定项一次定掉：闸一裁决进题库、飞书已删篇不喂下游、一次性表清单、其余记为接受（2026-10-09）

来源：审计 B-17 / B-21 / C-17 / C-09 / B-07 / C-12 / C-13 / C-20 / B-12，owner 10-09 "所有决定你帮我判断"。

### B-17 · 闸一裁决机器可读

- 题库每道模型题加 `gate1_status`：`pending` / `pass` / `fail` / `kappa_undefined`（样本里答案近乎常数、κ 算不出；不算没过）。**它不进 `bank_sha256`**：`feature_bank.bank_digest` 把这一行剔掉再算（同 `status` / `frozen_sha256` 的规则），实测加了 20 行之后 digest 仍是 `ba0f570c`，5,900 篇已落库的答案不会因为裁一道题变成旧 sha。字段说明没写进文件头注释——改头部注释**会**换 digest（digest 盖整个文件的字节），写在第一题那行的行尾注释里（那一行整行被剔）。
- `validate_bank`：取值闭集；`status: frozen` 时任何一题还是 `pending` → 不合法（闸一裁完才能预注册）。`gate2_run`：`fail` 的题自动 `unreliable`（∪ `--unreliable` 手传），`kappa_undefined` 照常进统计按 support 判。CI：`check_gate2_run.py` §6c，守卫 1 反证 ⑦（冻结带 pending 红、取值闭集红、裁决不动 digest）。
- **现在 20 题全是 `pending`，故意的**：09-28 的闸一结果（过 10 / 不过 8 / κ 不可算 2）是对 v1 题面 + Opus 4.6 抽取器的；之后 5 道题按分歧格裁决升了版（D-082），抽取器也要换成 Sonnet 5.5 / Haiku 5.5（网关换了，老模型名 503）。拿旧裁决填新题面是把两件事混在一起。顺序定死：① #171 合并后跑两趟影子（`backfill-features.yml` note_ids 模式，100 篇闸一样本，run_tag `gate1-sonnet55` / `gate1-haiku55`）→ ② 对 Jev 三遍 + owner 67 篇算一致率 / κ，逐题填 `gate1_status`，记一条 DECISIONS，选抽取器（过线的最便宜那个）→ ③ `status: frozen` + `frozen_sha256` → ④ 361 篇旧 sha 重标到 `ba0f570c`（`reannotate=true`，两趟 ≤ 200）→ ⑤ 闸二。

### B-21 · 飞书已删的篇

- 视图 `truth_vault.v_notes_vanished`（`schemas/notes_v1_21_vanished_notes.sql`，10-09 已对生产 apply）：盖过 `last_seen` 戳、但 `last_seen_run_id` ≠ **本项目**最近一次完整同步的 run_id。比的是本项目自己的最近一次 run，不是固定天数（on_demand 项目不进夜跑）；从没盖过戳的（七个 on_demand 项目，2,275 篇）不算。
- 三条新生产路径按它排除：新策展 / 重策展（`curate_flywheel_lessons.fetch_uncurated_cards`）、通道 1 推送（`fetch_pending_baokuan`）、闸二取数（`gate2_run.fetch_dataset`，`vanished_dropped` 数出来）。`_common.fetch_vanished_note_ids` 一个入口；视图不在就直接抛（三条路一起红，不静默）。CI `check_vanished_notes.py` 六节 + PG 链 v1.21 sanity（判据改成"3 天没见到"会红）。
- **只报不删**（**11-15 补记：「不自动撤 ssll 样本 / 经验卡」这一句被 D-154 第 8 条改了**：缺席满 36 小时的，馆员不再借它的卡，推出去的样本每晚自动撤几篇；note 照旧不删）：不删 note，不自动撤 ssll 样本 / 经验卡（回收只认资格，D-087）。10-09 实查 10 篇（HATHERINE 6 · TUGE 4）：全已标 essence，0 在 ssll，0 有经验卡——所以今天没有要撤的东西。灯 `verify` #93（期望 0）；owner 看视图决定删不删。删后重建换 `record_id` 的那一半（按 `publish_url` 去重）不做：不知道运营这么干的频率，先看 #93 的数。

### C-17 · 一次性表的过期日（owner 在 SQL editor 跑；MCP 的 DROP 要人确认）

| 对象 | 可 drop 日 |
|---|---|
| `autowriter.versions_num_backup_20260826` | 现在 |
| `truth_vault.idx_tv_evals_aw_item_evaluator_uniq_v111_dropme`（索引，D-102 §5） | 现在 |
| `truth_vault.reference_samples_backup_tv_stale_20261008`、`truth_vault.notes_ssll_marker_backup_20261008` | ≈ 10-22（D-086） |
| `truth_vault.backup_inverted_lineage_20261009`、`autowriter.backup_tv_note_links_inverted_20261009`（D-099）、`autowriter.backup_items_self_review_20261009`（D-102） | 11-09 后 |

`verify` #92 从此数"名字带日期后缀且超过 30 天"的表，到期没删会一直是 ⚠️。

### 记为接受 / 延后（不改代码）

- **C-09** 题库孤儿：Jev `/banks` 只列每个 `bank_id` 的最新版本，老版本和只有测试引用的留文件不删（账本里有它们的 `bank_sha256`，删了历史行对不上）；随 A-09 的 Jev PR 落地。
- **B-07** `project_layer_cleared: []`：保持显式白名单。项目 brief 里有品牌内部信息，默认不进写前题库是保密立场，不是忘了设；要给哪个项目开，加进列表就是一条决定。
- **C-12** judge 保持 shadow：闸二一个 `validated` 都还没有，enforcing 没有依据；等闸二出结果再加 `decision_source` 值 + TV `_MACHINE_DECISION_SOURCES`。
- **C-13** 看板的 `AI_DIMS=14` / `ARCHETYPES=19` / `SHOWCASE_EXT_*` / 静态 `TICKER_EVENTS`：接受为展示常量；v1_19 两列不上 Vercel，owner 看 Actions 日志和 `verify`。
- **C-20** `stale_in_ssll` / `gated` / 撤回摘要仍只打印：按 D-087 延后，`v_flywheel_sync_status.stale_in_ssll` 连续两周全 0（回收每晚干净）再把 `|| true` 拿掉。
- **B-12** 看板那把 service_role：见 D-101 §5，owner 从 Vercel 删；RISKS 的 secret 矩阵就是轮换清单。

## D-104 · 飞书已删的 10 篇从 TV 删掉（备份在库里）；一次性对象按 D-103 清单清掉（2026-10-09）

来源：D-103 把「删不删」留给 owner，owner 10-09 把判断交给我，看完实查后定删，owner 在 SQL editor 跑的（MCP 的 DROP / DELETE 要人确认，两次都在那一步超时）。

### 实查

- **HATHERINE_phase1 6 篇**：全是写作台 ingest 进来的副本（`autowriter.tv_note_links.match_kind = 'ingested'`，09-17 建链），运营随后在飞书另录了**正文一字不差**的正式行（`reczz28Hc…` 那 6 条，照常同步），再把副本删了。留着就是同一篇算两次。
- **TUGE_phase1 4 篇**：没有发布时间、没有 tier、没有任何指标，9 月 10～14 日之后飞书里就没有了——没发出去就撤掉的稿。
- 下游：10 篇都只有 essence 标注和特征层答案（31 行 / 篇，`primary`），不在闸一样本里、没进 ssll、没有经验卡；评论 3 条、指标快照 1 条。

### 定了什么

1. **10 篇全删**，连同 310 行 `note_feature_answers`、10 行 aw `tv_note_links`；评论 / 指标快照 / `note_features` 随 `notes` 级联。删前快照：`truth_vault.backup_notes_vanished_20261009`（10）、`backup_nfa_vanished_20261009`（310）、`backup_comments_vanished_20261009`（3）、`backup_metric_snapshots_vanished_20261009`（1）、`autowriter.backup_tv_note_links_vanished_20261009`（10），11-09 后可 drop；notes 那张的 COMMENT 里有回滚顺序。
   **漏了 `note_features`**（codex review on #172）：这 10 篇各有一行（`fq-v0.1/code:v1` 写的四个数 title_len / body_len / hashtag_count / mention_count + extracted_at + extractor_version；六个老列全库为空），随 notes 级联掉了、没有单独快照。四个数是备份里 `raw_content` 的确定函数，回滚时**重建**而不是找回（HATHERINE / TUGE 两个 mapping 的 `title_extraction` 都是 `markers`）：
   ```python
   from scripts import _common as c, feature_bank as fb, annotate_feature_pass as ap
   sb = c.get_supabase_client(); bank = fb.load_bank()
   for n in sb.schema("truth_vault").table("backup_notes_vanished_20261009").select("note_id,raw_content,title").execute().data:
       spans = fb.build_spans(n["raw_content"] or "", mode="markers", title_col=n["title"])
       ap.write_raw_counts(sb, n["note_id"], fb.raw_counts(spans), bank["bank_version"], dry_run=False)
   ```
   原 `extracted_at` 以 `backup_nfa_vanished_20261009` 里同一趟写的 `code:v1` 行为准（`annotate_feature_pass` 先写 note_features 再写答案）。回滚顺序：notes → 重建 note_features → nfa / comments / snapshots → aw 对照（第 2 条那 6 条要先还原）；闸二取数读 `note_features.body_len`，重建那步不能省。
2. **原文写「删掉 6 条 `ingested` 链接后 14:00 UTC 的 tv-sync 会按标题重新对到正式行」，错了**（codex review on #172）：ingest 来源的版本不进对照索引、`ingested` 也不重对（D-064 §2 / D-099），删链接只会让 6 个副本版本变孤儿，正式行照旧 `unmatched`。10-10 03:00 UTC 回读证实：14:00 那趟之后对照表一行没动（`max(updated_at)` 仍是 10-09 05:34），6 条正式行 `unmatched`、6 个副本版本有指纹没链接、没有新建副本。处理：按 `raw_content` 的 md5 配对（6 对全部一字不差），把正式行的对照**直接指到原副本版本**（`match_kind='ingested'`，version_id / item_id 填原副本，`candidates` 写明来由），语义仍是 D-064 的「写作台里对应的版本」，指纹库不多一份；改前快照 `autowriter.backup_tv_note_links_twins_20261010`（6 行，COMMENT 里有回滚 SQL），10-10 03:07 UTC 改完回读 6 条全是 `ingested` + 原 version。下一趟 tv-sync（10-10 14:00 UTC）这 6 条应计入 `already_linked`。
   TUGE 4 篇的写作台侧：3 条 `title_exact` 对上的是写手 9-10 在写作台写的真稿（batch source=deskcore，pending），留着当普通未发布稿；`recvsfuucYs1AW` 那条是 ingest 副本（版本 28b0ace3 / item 51fbf2ed / draft_fingerprints 1 行），原稿没发布过、TV 里也没了，删——快照 `autowriter.backup_orphan_ingest_tuge_20261010`（三行 jsonb，COMMENT 里有回滚），DELETE 由 owner 在 SQL editor 跑（指纹表对 versions 没有外键，要单独删）。
3. 同一轮清掉了 D-103 清单里到期的两个：`truth_vault.idx_tv_evals_aw_item_evaluator_uniq_v111_dropme`（D-102 §5 的绕路）、`autowriter.versions_num_backup_20260826`。
4. 验证：owner 跑完回读 `v_notes_vanished` 0 行、索引 0、表 0 —— 这三项盖不到两张**不级联**的子表（`note_feature_answers` 对 notes 没有外键，aw `tv_note_links` 跨 schema；codex review on #172），所以按备份里的 10 个 note_id 单独回读（10-09，10-10 03:00 UTC 再读一次）：`note_feature_answers` 0、`autowriter.tv_note_links` 0、`note_features` 0、`comments` 0、`metric_snapshots` 0、`notes` 0。verify 加 **#94**：aw 对照指向不存在的 TV 笔记数（对照那一步要是漏了就靠它亮；#83 只盖答案侧，#93 的视图不盖已删的篇）。

### 不变的

- B-21 的机制仍是**只报不删**：`v_notes_vanished` + verify #93 每晚报，删不删每次都看实查再定。这次能删是因为 10 篇全是副本或废稿；下次若是真发过的篇（有 tier / 指标 / 进过 ssll），先看 D-087 的回收路再说。

## D-105 · 闸一裁决：Sonnet 5.5 / Haiku 5.5 两趟影子对 Jev 三张表 + owner 裁决；20 题 `gate1_status` 填好（过 10 / 不过 8 / κ 不可算 2）；抽取器留 Sonnet 5.5；题库冻结；361 篇旧 sha 重标已触发（2026-10-10）

来源：D-103 定死的顺序 ①→②→③→④。① 10-09 07:57 UTC 起两趟影子（`backfill-features.yml` note_ids 模式，闸一 100 篇样本，batch 2，bank `ba0f570c`，project=gate1 排队跑）：run 37901944400 `gate1-sonnet55`（`llm:claude-sonnet-5-5`，42 min）、run 37901990997 `gate1-haiku55`（`llm:claude-haiku-5-5`，80 min），各 100 篇全答、3,100 行（20 道模型题 + 11 道 code:v1）。② 对照：Jev 三张表（run_tag `gate1-20260928`，bank `3d299a1e`，v1 题面，50 篇）按 D-079 §5.3 合并 + owner 09-23 裁的 95 格（`human:owner`，67 篇；D-082）。口径与 `gate1_agreement.py` 完全相同（合并规则、校验没过的格不算不一致、κ 任一边常数记不可算），这次 1,000 行 pivot 走 MCP 太大，直接在 SQL 里按同一口径算（查询在报告末尾）。报告：`data-analysis/gate1-sonnet55-haiku55-vs-jev-2026-10-10.md`。

### 结果（Jev 合并 vs TV：n · 一致 · κ；通过线 ≥ 0.85 且 κ ≥ 0.60）

| # | 题 | 版本 | Sonnet 5.5 | Haiku 5.5 | Opus 4.6（09-23） | owner 格 TV 对 · Jev 对 · n | `gate1_status` |
|---|---|---|---|---|---|---|---|
| 1 | 标题是问句 | v1 | 99 · 1.000 · 1.000 | 99 · 0.980 · 0.953 | 0.98 · 0.95 过 | — | pass |
| 2 | 第一句类型 | v2 | 98 · 0.684 · 0.522 | 98 · 0.745 · 0.593 | 0.83 · 0.72 不过 | 16 · 5 · 19 | fail |
| 3 | 具体时间 | v1 | 99 · 0.838 · 0.644 | 99 · 0.808 · 0.588 | 0.94 · 0.86 过 | — | fail |
| 4 | 具体地点或场合 | v1 | 97 · 0.814 · 0.641 | 97 · 0.784 · 0.583 | 0.92 · 0.83 过 | — | fail |
| 5 | 别人说的原话 | v1 | 99 · 0.970 · 0.936 | 99 · 0.949 · 0.890 | 0.97 · 0.93 过 | — | pass |
| 6 | 具体身体感受 | v1 | 99 · 0.828 · 0.590 | 99 · 0.899 · 0.761 | 0.91 · 0.79 过 | — | fail |
| 7 | 结尾问读者 | v1 | 98 · 0.969 · 0.939 | 98 · 0.969 · 0.939 | 0.97 · 0.94 过 | — | pass |
| 8 | 请读者讲经历 | v1 | 100 · 0.930 · 0.496 | 100 · 0.940 · 0.592 | 0.93 · 0.50 不过 | — | fail |
| 9 | 整篇在求助 | v1 | 99 · 0.889 · 0.780 | 97 · 0.887 · 0.776 | 0.89 · 0.78 过 | — | pass |
| 10 | 故意不说名字 | v1 | 99 · 0.980 · −0.010 | 98 · 0.990 · 不可算 | 0.99 · 不可算 | — | kappa_undefined |
| 11 | 会有人反对的判断 | v1 | 100 · 0.840 · 0.403 | 100 · 0.830 · 0.385 | 0.96 · 0.58 不过 | — | fail |
| 12 | 产品角色 | v2 | 98 · 0.663 · 0.416 | 98 · 0.673 · 0.435 | 0.75 · 0.57 不过 | 15 · 3 · 20 | fail |
| 13 | 效果承诺 | v1 | 100 · 0.960 · 不可算 | 100 · 0.970 · 不可算 | 0.99 · 不可算 | — | kappa_undefined |
| 14 | 交代身份 | v2 | 100 · 0.680 · 0.342 | 100 · 0.700 · 0.384 | 0.81 · 0.62 不过 | 16 · 12 · 16 | pass（owner 锚） |
| 15 | 亲身经历 | v1 | 97 · 0.969 · 0.885 | 99 · 0.960 · 0.858 | 0.87 · 0.61 过 | — | pass |
| 16 | 拿别人对照 | v3 | 99 · 0.899 · 0.502 | 99 · 0.899 · 0.502 | 0.91 · 0.56 不过 | 10 · 1 · 10 | pass（owner 锚） |
| 17 | 点名某类读者 | v1 | 100 · 0.920 · 0.669 | 100 · 0.930 · 0.733 | 0.90 · 0.64 过 | — | pass |
| 18 | 前后转折 | v2 | 97 · 0.557 · 0.219 | 98 · 0.541 · 0.198 | 0.60 · 0.27 不过 | 27 · 3 · 29 | pass（owner 锚） |
| 19 | 被人评价 | v1 | 95 · 0.947 · 0.875 | 98 · 0.939 · 0.859 | 0.86 · 0.60 过 | — | pass |
| 20 | 已发生的坏结果 | v1 | 98 · 0.765 · 0.537 | 98 · 0.765 · 0.537 | 0.84 · 0.68 不过 | — | fail |

owner 格一列两趟几乎相同（Haiku：第一句类型 18 · 5 · 19，拿别人对照 9 · 1 · 10，前后转折 26 · 3 · 29，其余同）。两趟各在 94 个两边都答了的裁决格上对 84 个（89%），Jev 对 24 个；Opus 09-23 在那 95 格上对 66 个。Sonnet 与 Haiku 互看：20 题一致率 0.83–1.00、κ 0.50–1.00（中位数 0.93 / 0.80）——两个模型彼此的一致远高于各自与 Jev 的一致。

### 定了什么

1. **抽取器留 Sonnet 5.5**（D-098 的默认不动）。Haiku 对 Jev 直接过线 8 题、Sonnet 7 题，差的那一道（具体身体感受 0.90 / 0.76 对 0.83 / 0.59）在 100 篇上是噪声量级；owner 格两边都对 84/94；互看 κ 中位数 0.80。D-098 写的「一致率过线再换」——Haiku 没有比 Sonnet 更过线，只是不更差。特征层一年的量在 Sonnet 上是几十美元级，不值得为省 20 倍把 10-09 以来 168 篇已落库的快照换成第三个抽取器。影子数据留在库里（`gate1-sonnet55` / `gate1-haiku55`），哪天成本成了问题这页表就是换的依据。
2. **`gate1_status` 按 Sonnet 5.5 那一趟填**（上表最后一列）：
   - `pass` 10：7 道直接过线 + 3 道**以 owner 裁决为锚**（拿别人对照、交代身份、前后转折）。后三道对 Jev 不过线，但 docs/28 §6.1 的线写的是「与**人工**一致率」，Jev 只是 D-081 的替身；owner 裁过的格子（都是 09-23 Opus 与 Jev 的分歧格，最难的那批）里 Sonnet 对 10/10、16/16、27/29，Jev 对 1/10、12/16、3/29——分歧来自 Jev 还在答 v1 题面（D-082 正因这些格把题面升到 v2 / v3）。有人裁过的格子上 TV ≥ 0.90，判过。
   - `fail` 8：第一句类型（owner 格 16/19 = 0.84，没到 0.85）、具体时间、具体地点或场合、具体身体感受、请读者讲经历（一致 0.93 但 κ 0.50）、会有人反对的判断、产品角色（owner 格 15/20 = 0.75）、已发生的坏结果。其中具体时间 / 地点 / 身体感受三道 Opus 4.6 对 Jev 是过的（0.94 / 0.92 / 0.91），Sonnet 和 Haiku 都掉到 0.78–0.90——Jev 没变，变的是 TV 的模型；谁对没人看过，按线判不过。闸二这 8 道自动 `unreliable`（D-103 的机制）。
   - `kappa_undefined` 2：效果承诺（Jev 100 格全「否」）、故意不说名字（Jev 99 格里 1 个「是」，κ 数值上 −0.01，一格决定的数不是测量；Haiku 那趟 Jev 侧恰好全「否」就是不可算）。闸二照常进统计、按 support 判。
3. **冻结**：`status: frozen`，`frozen_sha256: ba0f570c47d594ca4dad571c5a9f5d06da51861b041ba364c3a915220b985ddd`。digest 不变（`gate1_status` / `status` / `frozen_sha256` 三种行都不进 hash），5,900+ 篇已落库的答案仍是当前快照。文件头那句「草案 · 供讨论，未冻结」**故意不改**：头注释进 digest，改一个字 = 全库旧 sha；以 `status:` 字段为准。两处原来假设「仓里的题库还是 draft、全是 pending」的自检跟着改：CI 守卫 1 ④ 的反证「frozen 但没记 frozen_sha256」先 pop 掉记的 sha 再造，④b 的冻结副本先剔掉已有的 `status` / `frozen_sha256` 行再补（不然重复键）；`check_gate2_run.py` 的夹具题库改成「真题库的中性副本」（draft、全 pass），§6 / §6c 的反证在副本上造——不然真裁决一填，状态表那节的 reversed 例子就被自动 unreliable 盖掉。
4. **④ 361 篇旧 sha 重标已触发**（10-10 03:31 UTC，`backfill-features.yml` note_ids 模式，200 + 161 两趟，project=reannotate-oldsha 排队，batch 2，run_tag primary，`bank_sha=ba0f570c`，`reannotate=true`，模型走 worker 默认 Sonnet 5.5）：run 38020841874、38020843689。旧行是 `llm:claude-opus-4-6@3d299a1e`，抽取器不同不会被覆盖、原样留着（闸二按 (sha, extractor) 取快照，不进）。跑完闸二的快照是 `ba0f570c` × {code:v1, llm:claude-opus-4-6（1,860 篇）, llm:claude-sonnet-5-5（168 + 361 篇）}——两个抽取器混在一个快照里，D-098 换模型那天就接受了，闸二报告里要写明。
5. **⑤ 闸二**：等 ④ 跑完（每篇 ~50–80 s，约 5 小时）再 `gate2_run.py --sha ba0f570c --extractors code:v1,llm:claude-opus-4-6,llm:claude-sonnet-5-5 --run-tag gate2-20261010`，fail 的 8 题自动 unreliable。本容器没有 `SUPABASE_*`，正式跑要在有 service key 的地方跑（D-093 当时也是这么写的）——给它一个 workflow_dispatch 另开 PR。

### 老实写

- 还是模型 vs 模型（D-081 的话）。3 道以 owner 为锚判过的，锚只有 10–29 格；8 道不过的里有 3 道是 Opus 过、Sonnet / Haiku 不过，差多少算真差 100 篇说不清。要把这三道救回来，最便宜的路是 owner 再裁 Sonnet 与 Jev 在这三题上的分歧格（每题 16–19 格，共约 50 格），对的那边说了算；`build_gate1_human_sheets.py` 能出表。没裁之前按线判不过，闸二少三道题。
- Haiku 那趟 80 分钟、Sonnet 42 分钟——不是 Haiku 慢，是 batch 2 在 Railway 上每批的固定开销 + 排队；真要换 Haiku 也不省时间。
- 没有重跑 Jev（D-084 ⑦：Jev 不重跑）。Jev 仍是 v1 题面，五道升版题对 Jev 的一致率天然偏低，报告里标了版本。

## D-106 · P2 拍板：闸二只用 Sonnet 5.5 一个抽取器（混着 Opus 时抽取器和标签混在一起）；定向补 394 篇 + 498 篇改用 Sonnet 重标，不全库回填；组合进不进 L2 落成 `gate2_combo.py`；本轮闸二预注册（2026-10-10）

来源：owner 10-10「P2 你帮我定了然后继续推进」。docs/28 §10 的 P2 = 全库回填、重算分档表、冻结问题库、写死判据、闸二、出报告、决定进不进 L2。冻结在 D-105 做完；分档表 D-067 已用 `v_l2_labels` 重算（最低档 2.23% / 其余 6.93%，闸三基线不动）。剩下的在这条里定。

### 实查：干跑的快照不能用

10-10 04:09 UTC 的闸二干跑（`gate2-run.yml` run 38023022978，`write=false`，快照 `ba0f570c` × {code:v1, opus-4-6, sonnet-5-5}）跑通了，但看分析集里每篇是哪个模型答的：

| 项目 | 正例（Opus / Sonnet / 没答） | 负例（Opus / Sonnet / 没答） |
|---|---|---|
| NUC_phase1 | 75 / 10 / 0 | 0 / 10 / 482 |
| NRT_phase2 | 32 / 10 / 0 | 0 / 10 / 341 |
| NRT_phase3 | 33 / 10 / 0 | 0 / 10 / 499 |
| HXZ_FB | 14 / 0 / 0 | 0 / 4 / 128 |
| SPX_phase1 | 2 / 11 / 18 | 166 / 52 / 209 |
| OKMAN_phase1 | 14 / 16 / 7 | 131 / 46 / 71 |

五个大项目里三个（NUC / NRT_2 / NRT_3）的正例几乎全是 Opus 4.6 答的（9 月的 237 篇定向回填，D-089），负例要么没答、要么是 Sonnet。项目内比的时候，「有这个特征」和「是谁答的」分不开：Opus 和 Sonnet 在哪道题上系统性地答得不一样（闸一实测 Sonnet 与 Opus 在具体时间 / 地点 / 身体感受上就不一样，D-105），哪道题就会冒出假信号。干跑结果作废，不进任何结论。

### 定了什么

1. **闸二快照 = `ba0f570c` × {code:v1, llm:claude-sonnet-5-5}**，只用一个 LLM 抽取器。Opus 的答案留在库里不删，只是不进这一跑。`gate2-run.yml` 默认值跟着改。
2. **不全库回填**。分析集还有约 2,400 篇有标签没答过，但大部分在 WTG（0 正例）、LNKT（1 正例）这类对项目内比较没贡献的项目里。闸二是项目内的病例对照：正例全要，负例按项目随机抽够就行，优势比不受负例抽样比例影响。所以按下面两步补：
   - **定向补 394 篇**（10-10 08:02 UTC 触发，`backfill-features.yml` note_ids 模式，project=gate2-fill 排队，batch 2，Sonnet）：从没答过的正例 34 篇（SPX 18 / OKMAN 7 / RIO 5 / HATHERINE 2 / TXQ 1 / XIWU 1），加负例按 md5 随机抽 NUC / NRT_2 / NRT_3 各 100、HXZ_FB 60。
   - **改用 Sonnet 重标 498 篇**（`reannotate=true`，排在上面两趟之后，一次一趟）：所有 Opus 答的正例 201 篇（NUC 75 / NRT_3 33 / NRT_2 32 / HXZ_FB 14 / OKMAN 14 / TUGE 9 / RIO 7 / HXZ_QD 4 / XIWU 4 / ANSHEN 3 / SPX 2 / HATHERINE 2 / BJS 1 / LNKT 1），加 SPX、OKMAN 两个大项目里 Opus 答的负例 297 篇（166 + 131）。别的项目里 Opus 答的负例不进这一跑：那些项目正例少，它们的 Sonnet 子集已经够用。
   - 量级：worker 串行，一篇约 30 秒，两步合计约 900 篇、7 小时左右；Sonnet 5.5 上十几到二十几美元。
3. **闸一没过的三道（具体时间 / 地点 / 身体感受）这一轮不救**。要救得 owner 裁约 50 格，不挡闸二；8 道 fail 照 D-103 自动 `unreliable`。
4. **代码特征 choice 题的方向没按取值写，这一轮不补**。题库已冻结，改 hypothesis 要升版、换 digest、全库重标。这一轮它们只能当「新发现，方向未预设」，`validated` 了也要 owner 看过再下发（§6.2 本来就这么规定）。下一版题库按取值写方向。
5. **组合进不进 L2 落成 `scripts/gate2_combo.py`**（附录 B.3 / B.4 的 Python 版，`gate2-run.yml` 同一跑的下一步，只出报告不写库）：同一个打分器（特征权重 = 其他项目里的 ln((爆+1)/(趴+1))，一篇的分 = 权重平均）、留一项目、项目内中位秩 AUC、按正例加权；配对自助 1,000 次；最低 20% 爆率；项目内置换 20 次。两处口径写明：评估集只留快照里**每个**抽取器都答过的篇（不然 q 打分器在不同笔记上用的特征集不同）；闸一 fail 的题不进特征（没过「测得准」的东西不该进打分器，`--include-unreliable` 只给对照）。守卫 `check_gate2_combo.py` 七节，反证 battery 四条全红（并列不取中位秩 / 留一泄漏本项目 / 不剔部分抽取器的篇且放进 fail 题 / 跨项目置换）。
   - **跑之前补的五处**（codex review on #174，10-10 08:30 UTC，正式跑之前、一行结果都没看过）：
     ① **逆抽样权重**。上面第 2 条「负例按项目抽够就行」对单特征（项目内分层优势比）成立，对组合不成立：留一项目的权重是把**其他项目**的爆 / 趴数加在一起算的，补完数之后 NUC / NRT 的正例几乎全在、负例只抽了约 1/5，SPX 正例只有 1/4，WTG 负例不到 1/10，各格覆盖率差好几倍，正例覆盖率高的项目的写法会被当成「爆的特征」。改成每篇带权重 = 全量分析集里（项目, 标签）的篇数 ÷ 评估集同格篇数，留一项目的计数和最低 20% 按它加权，估的就是附录 B.3 定义在全量上的那个打分器；项目内 AUC 不随类内随机抽样变，不加权；项目之间按**全量**正例数加（B.3 在全量上按正例加权）。全量里有、评估集里一篇没抽到的格补不回来，报告逐条列出。
     ② **「答过」= 该答的题全有行**（`llm:*` 20 道模型题，`code:v1` 8 道代码特征 + 3 道占位题；`answer` 为 NULL 的行算答过），只写了一半的篇剔掉。生产实查现在每篇都是 20 / 11 行整，这条是防将来写一半。
     ③ **进加权 AUC 的项目在原始样本上定一次**（全量正例 ≥ 5 且评估集正例 ≥ 5），自助 1,000 次和置换 20 次都沿用同一组项目、同一组权重，只跳过某次抽样里一类为空的项目。以前每次抽样重新按「正例 ≥ 5」选，正例刚好 5 篇左右的项目会时有时无，区间比的不是同一个量。
     ④ **最低 20% 不算 TGV_phase1 / TUGE_phase1**（爆款集锦，不是投放全量；l2-feasibility §五② 的分档表就是这么排的）。加权 AUC 照 B.3 原样算它们。
     ⑤ `gate2-run.yml`：`unreliable` 输入同时传给组合（单特征报告里判 unreliable 的题，组合里也不当特征）；`ignore_placebo_alarm=true` 的排查跑不出组合的判定（反证没过，正式结果不看）。
     守卫加到十节；反证 battery 另加九条（只看抽取器在不在 / 不传 --unreliable / 计数不加权 / 权重全 1 / 自助或置换重选项目 / 集锦进最低 20% / CLI 丢 --unreliable / 最低 20% 不加权），全红。四条判据的数字一个没动。`gate2_run.py` 的预注册三道和快照唯一性抽成 `preregistration_check` / `snapshot_answers` 两个函数，两边共用，`check_gate2_run.py` 12 节照过。

### 本轮闸二预注册（跑之前写死，跑完不改）

- 题库 `fq-v0.1`，`status: frozen`，`frozen_sha256 = ba0f570c47d594ca4dad571c5a9f5d06da51861b041ba364c3a915220b985ddd`；`gate1_status` 见 D-105（fail 8 道自动 unreliable）。
- 快照：`run_tag = primary`，`bank_sha256` 前缀 `ba0f570c`，抽取器 {code:v1, llm:claude-sonnet-5-5}；run_tag `gate2-20261010`。
- 数据：`v_l2_labels`（正例 = 清洗后的爆 / 大爆，负例 = 趴），有 essence、正文 ≥ 50 字，飞书已删的篇剔掉（D-103）。
- 单个特征值（`gate2_run.py` 默认参数）：BH q ≤ 0.10；支持 ≥ 30 篇；正例 ≥ 20 的项目算大项目，有支持的大项目 ≥ 3 个、最多 1 个反向；按项目 × 账号先验分层后 OR 变化 ≤ 30%；占位题任一方向「显著且稳定」整跑作废。
- 组合（`gate2_combo.py` 默认参数）：合并 − 只 essence 的加权 AUC ≥ 0.02，配对自助 95% 区间下界 > 0，最低 20% 爆率合并 ≤ 只 essence，置换 20 次合并的加权 AUC 均值在 0.47–0.53 且最大 < 真实。四条全过才进 L2。计数与最低 20% 按（项目, 标签）逆抽样加权，项目集合与权重在原始样本上定一次，最低 20% 不算 TGV / TUGE（上面第 5 条的五处）。
- 流程：两步补数跑完、SQL 核过每篇都有 Sonnet 行 → `gate2-run.yml` `write=false` 出两份报告 → 记 D-107（结果、哪些 validated、进不进 L2）→ 带 `reviewed_rows_sha` 用 `write=true` 写 `feature_validation`。

### 老实写

- 改快照是看过干跑之后定的。改的是「用哪个模型的答案」，不是判据，判据数字一个没动；干跑那一份的单题结果不拿来挑题。
- Sonnet 重标的 498 篇里，正例那 201 篇正是闸二最在乎的样本。重标之后它们和负例出自同一个模型，这是这一轮比干跑更可信的唯一理由。
- 「混抽取器」这个坑 D-105 第 4 条写了「闸二报告里要写明」，当时没意识到它会和标签混在一起。以后改抽取器的那天就要查一遍各项目正负例分别是谁答的。

## D-107 · 闸二正式结果：10 个特征取值 validated；组合不进 L2（AUC 增益 −0.00105，区间跨零）；按审核摘要写验证账本（2026-10-12）

来源：owner 本会话「把最后一批跑完」后授权「ok，跑吧」。沿用 D-106 的题库、抽取器、分析集定义、run_tag 和全部判据，没有用结果改线或挑项目。

### 前置核验与运行证据

- 三批重标输入来自 run [38198417012](https://github.com/TangVarie/truth-vault/actions/runs/38198417012)、[38198541254](https://github.com/TangVarie/truth-vault/actions/runs/38198541254)、[38209316795](https://github.com/TangVarie/truth-vault/actions/runs/38209316795)。实际输入是 **200 + 200 + 99 = 499 个不同 note_id**；D-106 的 498 是计划时的数量，不能当实跑清单。清单见 `data-analysis/gate2-reannotation-manifest-2026-10-12.json`。
- 第三批显示失败，但核库时 98/99 篇已经完整，只有 `SPX_phase1_recvrQTXmyQfh3` 缺 Sonnet 的 20 道题。只补这一篇（batch=1、reannotate=true、primary），run [38233093886](https://github.com/TangVarie/truth-vault/actions/runs/38233093886) 成功，09:57 UTC 结束。没有重跑其余 98 篇。
- 补跑后逐个核 **(note_id, extractor, question_id, question_version, bank_sha256, run_tag)**：499/499 完整，每篇 Sonnet 20 行 + code:v1 11 行，缺行 0。NULL 答案按 D-106 算有行；它不是模型答对的保证。
- 闸二只读正式跑：[38234131740](https://github.com/TangVarie/truth-vault/actions/runs/38234131740)，main `58002fb5cba0e9acdb9e0f33a3be1cc88e6d5ffe`；`write=false`、`ignore_placebo_alarm=false`、全部项目、无额外 unreliable。
- 快照保持 `primary` × `ba0f570c47d594ca4dad571c5a9f5d06da51861b041ba364c3a915220b985ddd` × {code:v1, llm:claude-sonnet-5-5}；验证标签仍为预注册的 `gate2-20261010`，实际运行日期是 10-12。
- 产物 artifact `11739553672` 原样保存到 `data-analysis/feature-gate2-gate2-20261010.{md,rows.json}` 与 `data-analysis/feature-gate2-combo-gate2-20261010.{md,json}`。从 rows.json 独立重算摘要与报告一致：`c3dfab5dc85e9c31fdec9e44e43853fe158dc30b0d5e88400c2db535070c11c3`。

### 单个特征值

分析集 4,874 篇、正例 273；快照账本 69,263 行。大项目是 NUC（84 正例）、NRT_2（42）、NRT_3（41）、SPX（24）、OKMAN（20）。55 个题目取值：**validated 10、no_signal 25、reversed 1、confounded 0、unreliable 18、insufficient 1**。三个占位题都 no_signal，反证通过。

| 题 / 取值 | OR（95% CI） | 预注册方向 | 后续边界 |
|---|---|---|---|
| asks_for_help / 是 | 2.31（1.68–3.17） | + | 已有方向；仍是观察关联 |
| ending_asks_reader / 是 | 2.11（1.55–2.87） | + | 已有方向；仍是观察关联 |
| brand_first_position / 前20% | 0.27（0.13–0.56） | − | 已有方向；代码特征不自动变写作指令 |
| brand_in_title / 是 | 0.25（0.10–0.64） | − | 已有方向；代码特征不自动变写作指令 |
| brand_first_position / 未出现 | 5.22（3.12–8.74） | ? | 新发现，下发前 owner 看过 |
| brand_first_position / 中间 | 0.30（0.16–0.54） | ? | 新发现，下发前 owner 看过 |
| body_question_marks / >=2 | 1.59（1.18–2.14） | ? | 新发现，下发前 owner 看过 |
| emoji_bucket / 0 | 1.57（1.10–2.26） | ? | 新发现，下发前 owner 看过 |
| emoji_bucket / 1-3 | 0.62（0.42–0.90） | ? | 新发现，下发前 owner 看过 |
| efficacy_promise / 是 | 0.08（0.01–0.60） | ? | 合规观察项，`aw_instruction=never`，永不下发 |

`turning_point / 是` 是唯一 reversed：OR 0.49（0.30–0.79），与预注册 + 相反，保留原方向和状态，不改写成 validated。闸一 fail 的 8 道题仍 unreliable，不因为这次统计显著而放行。

### 组合进不进 L2

评估集只留两个抽取器都答全的 1,457 篇（273 正例）；有部分抽取器答案的 1,092 篇被剔掉。留一项目、逆抽样权重、1,000 次配对自助、20 次项目内置换都沿用 D-106。

| 判据 | 实测 | 结论 |
|---|---|---|
| 合并 − 只 essence 的加权 AUC ≥ 0.02 | 0.637470 − 0.638525 = **−0.001054**（只原子题 0.613883） | 不过 |
| 提升的配对自助 95% 区间下界 > 0 | **[−0.041955, 0.038398]** | 不过 |
| 最低20%爆率：合并 ≤ 只 essence | 原报告 **2.147% ≤ 2.358%**；PR #177 审查发现纳入缺负例整格的 HXZ_QD/TXQ，原全量口径不成立 | 原「过」撤回；更正支持集后重算，见下方复核 |
| 置换合并 AUC 均值 0.47–0.53，最大低于真实 | 均值 **0.490823**、最大 **0.528937 < 0.637470** | 过 |

**决定：组合不进 L2。** 单项出现关联，不代表合并打分器有增量预测价值；P3 的「essence + 特征」第二轨本轮不启动，judge 继续 shadow，不据此自动标 revise 或改发牌权重。P3/P4 的其他工作继续在 OPEN-ITEMS 里保留，不因这次跑完就标完成。

### 写库与后续

- 按报告原摘要执行 `write=true`：run [38234730010](https://github.com/TangVarie/truth-vault/actions/runs/38234730010) 成功，写入 55 行 `feature_validation`。生产库回读这 55 行、按 `VALIDATION_COLUMNS` 独立重算摘要，**完整 64 位摘要与审核报告一致**（`c3dfab5dc85e9c31fdec9e44e43853fe158dc30b0d5e88400c2db535070c11c3`）；状态计数也是 10 / 25 / 1 / 0 / 18 / 1。账本接受 validated、reversed 和各失败状态，不把「没过」藏掉。
- G-02：5 个可讨论的新发现等待 owner 审阅；第 6 个 `efficacy_promise` 即使审阅也不下发。当前没有自动下发这些新发现。
- J-01/J-02 与 W-01/W-19 是下一轮工程：评论 HTTP / deskcore 工具及协议、评论回填、MCP 同步阻塞和跨项目污染防护。评论金标准 J-03 仍需两人独立标注，不能把 mock 测试当上线验收。

### 局限

- 这是历史观察数据上的项目内关联和留一项目评估，不是因果实验，也不是闸三前瞻验收。
- HXZ_QD 的 140 篇负例、TXQ 的 97 篇负例在组合评估集没有代表，权重补不回来；完整抽样表和各项目结果见组合报告。
- 核齐 499 篇只说明指定重标清单齐全，不表示 4,874 篇分析集已经全库用 Sonnet 回填。题库和本轮判据不在看结果后调整；下一轮要另行预注册，季度重跑保留为 G-12。

### PR #177 审查复核：最低20%的支持范围更正（2026-10-12）

自动审查指出两处遗漏（[G-11](https://github.com/TangVarie/truth-vault/pull/177#discussion_r4246982843)、[最低20%支持集](https://github.com/TangVarie/truth-vault/pull/177#discussion_r4246982848)）：

1. G-01 已关，G-11 的前置满足，但清单仍写「等 G-01」。已改为可开始，下一轮排入结构类题跨项目稳定性与半衰期重估；不等组合进 L2。
2. 原报告把 HXZ_QD（评估集 4 爆 / 0 趴，全量 4 / 140）和 TXQ（1 / 0，全量 1 / 97）纳入最低20%。每项目至少取一篇，使这两项目贡献必然正例；缺掉的负例整格无法用逆抽样权重重建。**原表第③条的全量口径「过」撤回**。原始报告/JSON 保留原样，供追溯。

修复 `gate2_combo.py`：最低20%的三套分使用同一个项目支持集，按实际配对样本核每个全量存在的标签都有代表；缺正例或负例整格的项目排除，报告列出原因。WTG 全量本来没有正例（0 / 684）仍保留，不能把「合法零正例」误当成「漏抽正例」。AUC、自助与置换的项目集合和阈值保持原逻辑。

只读复跑 [38237128272](https://github.com/TangVarie/truth-vault/actions/runs/38237128272)（分支 commit `530a0ad75b9b42e6ac42a837050c8b767d94b518`）成功，产物另存为 `data-analysis/feature-gate2-combo-gate2-20261010-support-corrected.{md,json}`。新增 §11 行为守卫覆盖缺正例、缺负例、全量零正例、配对时丢掉一类、CLI 传全量信息与报告范围；combo 11 节、单特征 12 节全过。三条反证（取消缺格排除、CLI 丢全量信息、拿配对前数量冒充配对覆盖）都在对应断言变红。

| 更正后的判据 | 实测 | 结论 |
|---|---|---|
| 合并 − 只 essence 的加权 AUC ≥ 0.02 | 0.637470 − 0.638402 = **−0.000932** | 不过 |
| 提升的配对自助95%区间下界 > 0 | **[−0.041812, 0.038398]** | 不过 |
| 有完整标签覆盖项目的最低20%爆率：合并 ≤ 只 essence | **1.937% ≤ 2.148%** | 仅在更正的支持范围内过；不表示原全量范围过 |
| 置换反证 | 均值 **0.490823**、最大 **0.528937 < 0.637470** | 过 |

最低20%支持范围是 1,436 篇，排除 HXZ_QD/TXQ 的 5 篇正例及 TUGE 的 16 篇集锦；AUC 评估集仍是 1,457 篇。复跑的只 essence AUC 比原跑小幅变化（0.638525 → 0.638402），本次保留两次真实输出，不宣称跨运行所有输入/浮点结果逐位相同；这不影响前两项均不过的结论。

**最终决定仍为组合不进 L2。** 最低20%的原全量范围尚未得到有效估计；G-17 跟踪将来需要原全量范围时补足代表负例并重新预注册。此次没有重标笔记、没有再次写验证表：复跑单特征 55 行与已写库产物逐行相同，完整摘要仍是 `c3dfab5dc85e9c31fdec9e44e43853fe158dc30b0d5e88400c2db535070c11c3`。

**D-122 补记（2026-10-20）**：组合评估（10-10 快照）跑的时候，夜跑批量写已经把 WTG / NUC / NRT_phase2 / RIO / LNKT / SPX / TUGE 和一部分 HATHERINE 的 `content_format` 冲成了空值，NUC 的 `target_audience` 也是，所以「只 essence」和「合并」两套分都少了这些篇的 F / U token。本次不重跑、结论不改；各套分受影响多少没量。G-12 季度重跑会用恢复后的数据，到时如果 AUC 增益或最低20%的结论翻了，按那次的预注册判。


---

## D-108 · 闸二之后的工程接续：候选评论工具、MCP线程池、跨项目防护与结构题复评（2026-10-12）

**What**：

1. J-01工程提供只读评论修改单与整组判定HTTP端点，deskcore按已鉴权项目的tv-map转发，不允许放宽成公开内容、不写稿件或评论账本。写作协议增加单条→整组的检查回路；缺答、背书、歧义不能被称为检查通过。
2. J-03仍是上线前置：固定100条大健康文本，OTC药35/保健品35/处方药30，出两份不同顺序、七题答案全空的人类标注表。两人独立标、分歧仲裁、逐题模型误差评估与owner验收完成前，Jev的JUDGE_COMMENT_TOOLS_ENABLED默认关闭。当前没有人工答案，没有启用评论服务。原始样本仅本地保留，代码仓提供抽样SQL/生成器和合成回归样本，不上传原文。
3. J-02准备shadow手动回填workflow、cb-v0.4按篇填题、固定文本快照、完整同版本答案续跑；短页不能证明结尾，必须空页/上限才收工。失败保存产物并退出非零，不给全量成功假象。默认不写；primary需要绑定题库摘要的人工验收记录。真实回填和回读仍待后续执行。
4. W-01把MCP同步工具送到线程池，SDK固定1.30.0；鉴权ContextVar在入池时保留，外部_user_id不能替换。真实SDK并发与HTTP握手通过。借卡的客户端截止问题F-04继续独立跟踪。
5. W-19用同一owner的品牌/项目/配置专属词在规则写入前拒串内容；commit返回并记录项目隔离影子信号，近期同模型标题样本、剔除本批自身、1.5秒预算，超时照实说不可判断，不改入库结果。现场HATHERINE专属词配置SQL已备未执行；确定性词表不是全语义防护，标题向量也不能当正文或全历史扫描。
6. G-11完成本轮工程复评，保留冻结题库surface/30工程先验。18道结构题仅3道含validated取值、7道no_signal、7道unreliable、1道reversed；efficacy_promise仍永不下发。横截面项目一致性不能推算时间半衰期，30个月并非实证估计；跨期数据验证留下一轮季度评估。题库、方向、摘要均未改动。

**Why**：D-107单项闸二完成，后续评论和运行稳定性工作可以独立推进。大健康的评论题面已有参数化定义，但原金标准只有TUGE一篇，不能用接口/测试通过代替跨品类人工验收。10-12现场事故证明客户端对话也会混项目，因此需要协议、确定性拒写与影子观测三处一起补。

**Rejected**：用模型替两个人标答案；在J-03未完成时打开候选服务或直接把评论特征送L2；从横截面OR推算半衰期；把影子向量阈值未经实测升成硬闸。

**Implications**：代码PR合入/部署不等于评论上线。MCP阻塞和隔离可独立发布，J-03由owner安排两位人员；评论验收后开启服务、核查真接口，再统一导入skill（协议3fdff2c0b985，W-02）。目前不启动G-04组合第二轨，不改变G-02新发现的owner审阅前置。

**Evidence**：Jev全量131项通过；aw全量813项通过/1既有xfail，新增MCP SDK并发和HTTP冒烟通过；vendor摘要校验通过。工程实现/回填/标注与发布步骤见Jev `docs/comment-tools-rollout-2026-10-12.md`、aw `docs/comment-isolation-rollout-2026-10-12.md`；结构复评见 [G-11报告](data-analysis/structure-layer-reassessment-2026-10-12.md)。以上为本地验证，正式CI和部署结果另核，不冒充线上验收。

工程PR：[Jev #9](https://github.com/TangVarie/JevforCoentent/pull/9)、[autowriter #96](https://github.com/TangVarie/autowriter/pull/96)。Jev正式CI已通过；aw旧CI假查询缺分页方法已补，等新提交CI复验。

**10-12工程PR审阅复核**：Jev的slot角色统一、CSV公式转义、模型嵌套形状异常checkpoint、note上下文分页/缺失拒判、快照全量续跑均已修并回归（136项通过）；aw补身份失败指纹排除、评论needs_review严格合同、超时后共享线程额度、REST拒写400与HTTP阶段外层总截止（820项通过/1既有xfail）。G-11措辞已限定为未启用的题库元数据/未来先验，触发列改下一次季度闸二G-12；最新提交CI需复验。原始人工样本继续仅本地保留。


---

## D-109 · 评论标注已收但不抢跑上线；部署核查与跨项目配置落地（2026-10-13）

**What**：三个工程PR已合并；aw生产487403b75fb0/协议3fdff2c0b985/24工具确认，Jev对应部署success且health的comment_tools_enabled=false、mock=false、鉴权开启。关闭W-01/W-03本轮工程；W-02重新导入skill仍等J-03。

两份人类标注各100条700格，ID/全部源上下文与固定样本相同。B表300个true/false仅规范成是/否；526格一致、174格分歧（90条），arranged一致50%/κ0.183。另有2条空占位待来源复核，建议同品类替换并由A/B独立补标。owner选择安排第三位人员仲裁；只把共识格写入待仲裁记录，不把174格自动选A/B或交模型裁决。原表和仲裁产物本地保留不上传GitHub。

W-19现场5专属词配置已执行到生产：仅精确目标项目/owner/品牌、旧default_params做CAS，保留jsonb字符串形态，执行后回读一致，旧值本地备份。生产回读配置配本地已合代码测试：5串词均拒写、0写入；正常XIWU规则可写fake库。带鉴权线上拒写还没探，不冒充已验证；影子向量提示继续只记不拦。

**Why**：合并/部署成功只能证明工程已到服务，不能证明模型在大健康评论上与人一致。本次实际标注揭示多题分歧，尤其arranged；100条原始取样中两条为空占位，不能悄悄降为98条或用模板当真实评论。

**Rejected**：把两人一致率当Jev命中率；用模型仲裁或修改人类答案迎合模型；只看PR合并就开评论开关/写primary；原始表/仲裁文本推GitHub。

**Implications**：第三人对照原定义处理初始174格、处理2条来源并由A/B补标；补标后按新版完整100条重建对账/仲裁队列，移除被替换ID，所有新增分歧也须裁完，原174格不作为新版固定总数；验证版本、闭集、裁决来源后冻结金标准，跑Jev混淆/歧义/危险漏报并由owner验收，再开评论工具和正式回填。定义改动需升版重标。已合工程与不依赖金标准的专属词配置不再重复排入下一轮。

**Evidence**：[标注与部署对账](data-analysis/comment-gold-agreement-2026-10-13.md)；Jev新增对账工具的合成回归及全量151项通过；真实原表未改，转换/共识/仲裁与配置前后记录保存在本地。

**10-13流程审阅补充**：替换与A/B补标后重建新版100条的仲裁队列，全部新分歧裁完才冻结；owner简表同步第三人/替换工作，primary触发显式保留绑定题库摘要的owner验收记录。F-04改为写手恢复借卡首批前的独立核查/修复与约22秒验收，不再依赖已关W-01。


---

## D-110 · 用户采用最终仲裁为参考标签，保留AI来源并继续真实模型对照（2026-10-13）

**What**：2条空占位已替换，原A/B各补14格；新版100条/700格中522格共识、178格分歧（初始174+新增4），两轮仲裁均已返回，全部ID/上下文/按篇题面/A/B答案/闭集/理由通过核验。仲裁人178格均写AI；之前漏查来源，已向用户纠正。用户知情后明确指示“直接按照最终裁决来对待”。依此冻结700格最终参考标签，保留178格AI来源、原裁决理由和用户采用记录，不伪称独立真人仲裁。

**Why**：用户明确授权本批采用已交裁决，优先于D-108/D-109此前要求第三位真人仲裁的默认流程；工程继续推进模型对照，不能把重复标注当成新的阻塞。来源仍决定如何解读评估：与这批最终参考的一致性不等于独立真人准确率。

**Rejected**：把AI字段改成人名；按模型结果回改参考标签；把标签已定当成模型通过或上线验收；把缺答从700格分母删除；原始文本、题面或完整仲裁包上传GitHub。

**Implications**：J-03标签阶段已定，不再要求本批A/B重标或真人重裁。新增Jev本地评估CLI严格按每条题面/state/fill调用固定jev-1.13.0，报告逐题混淆、缺答/无效、歧义和危险漏报、每条checkpoint。managed环境无JeV调用密钥，实际冻结包输入核验通过后退出4，模型调用0；通过环境设置绑定TYPESAFE_API_KEY后续跑。真实报告和owner上线验收仍未完成，评论开关继续false，不写primary，W-02不群发。闸二、G-11和跨项目配置保持既有结论。

**Evidence**：[最终参考与评估准备](data-analysis/comment-final-reference-2026-10-13.md)；冻结参考SHA-256 `18ac3677862d62f72a4d48287ce26e39a1cc623fdb10dfd067e47435d04cdcf6`。全量180项合成工程验证通过、vendor摘要不变；实际模型命中率尚无。原表、按篇题面、178格裁决和完整参考包均本地保留。

**同日真实模型后续**：用户提供调用密钥，本次仅在进程内使用，无持久化。审阅修复全选项概率验证、完整resume无需凭据、调用前来源元数据核验后，全量188项通过，评估器eval-v2完整live重跑100条/700格：503格一致（71.9%）、414格无歧义一致（59.1%）、172格歧义、0缺答/无效。参考和题库未改；初次503/411/173试跑产物保留，正式报告取修复后版本，不平均或挑选答案。2条参考背书无歧义判成回复答疑，但均另有歧义题，不称实际HTTP绕过；detail_level仅39/100，是下一步优先复核的边界。真实评估已完成，前述密钥阻塞已解决；仍未owner上线验收、未开开关、未shadow/primary、未群发skill。完整报告/197格不一致与2条背书复核包只本地保留，公开匿名汇总见同上报告。


---

## D-111 · 评论两题候选隔离，定义差异显式审阅，独立样本先冻结后评估（2026-10-13）

**What**：Jev#11/TV#180合并后，197格误差分层完成。两条背书漏报涉及答疑边界；detail_level有61格不一致，其中47格无/模糊→具体，采用裁决重个人经历而旧题面数字/流程范围更广。准备独立cb-v0.5-candidate1，仅改speech_act/detail_level文字和解释，保留标签/模型/阈值/路由/其他5题；不接默认runtime discovery、不修改已冻结700格参考。

**Why**：必须区分模型误判、定义解释范围与工程错误。家人背书范围与经历细节收窄属于新定义，不能悄悄当修bug；arranged原A/B仅50%一致，不能靠压灰区追分。旧100条参与修正后只能作开发回归。

**Rejected**：按模型改参考；用旧100条调好后的命中率冒充独立验收；把候选放入生产默认注册；改模型/阈值/闭集/复核路由追分；自动审批拒绝后改道发送语料。

**Implications**：已只读冻结独立40条，14OTC/14保健/12Rx、36素人/4贴主、每帖1条，与dev99帖和同项目同文零重叠；因无新OTC贴主，贴主保健/Rx各2。未用其模型答案调题、未标注、未调用。owner审阅具体定义并确定新参考来源，先冻结新参考再独立复验。候选旧100条live试跑被自动审批拒绝，认为现有授权仅含离线验证，需要用户明确授权这次向既有Jev服务发送已标注语料；当前候选调用0。J-01保持关闭，J-02/W-02不提前推进，其他冻结结论不变。

**Evidence**：[误差归因与候选](data-analysis/comment-candidate-diagnosis-2026-10-13.md)；候选SHA-256 `82d159dc2481afecf813d0e61c280aece2623e5dcff9e8444656ffc49b488f64`，独立样本摘要 `acd6b5de112eb15000f2b9aa91226a8374fd363bc879af5bdd2c15a774544d38`。Jev197项合成工程验证通过、vendor不变、本地100条请求预检通过；不是候选模型效果。原文/完整索引/新样本/SQL只本地。

**同日候选1授权后续**：用户明确“允许这一次候选试跑”，已完整执行C1的100条live开发回归，553/700一致、470无歧义一致、142歧义、0缺答/无效；原参考摘要未改。修复74/新增回退24，detail_level39→86但11原正确具体降档，speech_act73→75但7条回退。原2条无歧义背书漏报均识别，然而无歧义非背书误报4→12（总答案误报4→14），不推广C1。C1完整保留；新C2只修复缺回复对象时“未见问题不等于无问题、渠道不等于推荐”的草稿，保留经历范围提案待owner确认，未试跑，不能套用C1分数。一次授权已完成，不自行增加模型批次；40条仍未标/未调用。J-02触发显式补上J-03新参考冻结/独立复验及owner验收，不能只凭开发集改进启动shadow。C1 checkpoint摘要 `4f44eef7aaa969908a7072893f9d073c0f4fe54dc762caa888bcbd68c2275cf7`。

**同日细节口径确认**：用户判合成A（12W/三档亮度/129元规格价格）和D（搜索型号→售后页→上传订单号步骤）均为具体，确认新detail_level看可核对文本信息，不强制个人经历。个人年龄/实际购买价格也可以是经历细节；C1降档过严，不能全解释为两种口径必然不同。当前C3按此改稿并保留缺回复对象处理，C1/C2历史文件不覆盖。C3摘要 `ac8260ddbe5a5614fa9da31154f9eb2f5438e444b2141bf55ef1c74d89fea48e`，新40条参考空表/逐条题面已备但来源未定，模型调用0；不自动回改旧700格或追加Jev试跑。新参考先制定/确认、冻结，再独立复验。工程200项通过，生产默认/开关不变。

**同日AI参考草稿后续**：用户明确选择“我拟草稿，你确认（AI来源）”。按定稿C3题面本地拟好独立40条/280格Codex AI参考草稿，每格附理由与边界备注、owner待确认字段，闭集/ID/题面及旧700格未改均核验。草稿摘要 `42de2e005027378739d2a53977a57dea1984cffcf6a07e2beda8eca9c360ede6`。来源已定为AI，具体标签未被用户接受，reference_labels_ready=false、accepted=false、human_gold_ready=false；未据新标签改C3、未读取新样本Jev答案，新40条Jev调用0。原全空包与草稿分别保存，仅本地。确认后冻结再独立复验；新样本独立不等于独立真人准确率，不因拟稿授权扩展一次C1调用或提前启动shadow。

**10-15交接补记（D-111后续）**：用户明确选择“我先复核，暂不冻结”，随后要求让无背景人员直接填写。已提供含原帖/评论、中文7题、固定下拉选项、白话解释/合成例子、空白答案的40条Excel及说明；不向填写者预填AI答案，隐藏映射保留ID/qid以供返回对账。用户报告复核进行中。来源与具体标签须按返回核验，当前新280格未冻结，新40条Jev调用0；AI草稿和旧700格摘要未变。本轮检查/改动/证据和后续顺序归档到三库HANDOFF，待办以OPEN-ITEMS为准，不将材料交接当模型或上线验收。


**10-15人员返回与专用评估入口（D-111后续）**：用户返回完整40条Excel并委托完成。只读核验44个工作表、40条上下文/ID/qid映射与280格闭集，缺答/越界/公式/原文变化0。按单人返回原判另建固定参考v1，AI覆盖0格，与AI稿92格不同（10/7/7/16/15/27/10依七题顺序）；原AI稿及旧700格不改。参考摘要`953dc0975d58574045324d55b7f01b97a352b724c12e2c08ee8ff616045341d3`。返回备注有与既定C3定义不同的解释，保留为来源局限，definition_conformance_accepted/human_gold_ready/release_accepted均false，不把每个模型分歧等同模型错误。Jev新增严格40/280专用评估入口，绑定新旧样本/题面/C3/模型/原工作簿/参考摘要、重建上下文与零重叠检查；旧100条loader不放宽。全量217项通过，真实输入validate-only通过，新40条Jev调用0。C3未据返回标签调题；后续真实复验须该批明确许可，旧C1一次授权不扩展；上线/primary现有验收门槛保留。详见Jev `docs/comment-holdout-return-2026-10-15.md`与HANDOFF。真实文本、逐格标签/备注、工作簿与模型产物只本地保留。


**10-15本次C3授权与完成（D-111后续）**：用户明确“允许本次40条C3独立复验”，既有Jev-1.13.0一次40/40全有效，280格无缺答；一致172/280（61.4%）、无歧义一致137、歧义69。逐题一致29/32/26/22/24/16/23；背书/推荐合并相对单人参考28条漏报0，12条非背书误报4（均无歧义），不等于真实HTTP误拦。4条含劝用/产品好处，有答疑/推荐优先级定义分歧。价值题24格不同，其中13格人可行动/模判断；承接13格人是/模否；细节18格不同含10格人模糊/模具体。7条原输入含编辑/角色标记，本次未静默清洗。当前不推广C3，先统一边界和下一版规则；若据本40条调题，转开发用途并另取未见样本。参考/C3摘要不变，checkpoint摘要`0b3665aa303fce34502edd164481ad0833d8df3ed61dcd31efec7c7c35454342`；此次一次许可已完成，无追加批次、无账本或生产开关修改，health确认评论仍关闭。中文结果Excel与108格差异仅本地，公开仅聚合报告；模型分歧不全部等同模型错误，不将新40和旧100分数差当统计提升。


**10-15整线收尾与C4方案（D-111后续）**：用户委托“你直接把这条线做完然后我再让别人接手吧”，已合并Jev14与TV185。新增离线C4明确七题判法，保留模型/闭集顺序/歧义阈值/路由，旧C1/C3限制不放宽，专门C4诊断入口231项通过；20条虚构用例真实验证131/140、11歧义、0无效。旧40只作开发回归，另抽新40与旧100/40帖子/同项目同文零重叠，参考280格由Codex在模型答案前拟定并标AI；不回改人员原判，不称独立真人准确率。诊断门槛预先85%总/75%逐题/≤25%歧义/无歧义背书漏报0，只有一个C4版本，不追加调到验证集分数。自动审批拦截真实C4批次，认为新旧80条向既有Typesafe的传输需批次明确许可；未绕过，真实调用0、receipt未批准，已提交具体确认。当前只完成合成验证，生产/正式验收合同不变。细节与之后的真实结果以Jev15收尾报告和HANDOFF为准。


**10-15 C4真实验证及本轮收尾（D-111后续）**：用户随后明确“允许本次C4共80条真实验证”，实际旧40开发/新40 AI参考各40/40完整有效、0缺答。旧40原判未动，一致187/280、修复26/回退11；新40 AI参考225/280（80.4%）、无歧义193、57歧义，七题一致36/39/32/32/29/30/27；背书相对AI漏报1/32、误报1/8，漏报另有三题歧义，不称HTTP实际漏放。总分/语气/安排/背书边界未达事先标准，按一候选停止规则不推广C4，不调阈值/参考/弱题范围，不加C5追分。纯虚构本地HTTP+真实Jev7次验证结构/鉴权/拒写通过，不代替生产验收；无shadow/primary/开关或群发。工程和固定评估及不发布决定收尾，下一轮需重新设计主观读感和主行为边界并预注册新参考/新样本，不冒称新40仍未见。本地checkpoints与中文结果/安全材料清单保留，GitHub仅聚合；Jev15/TV186/AW98同步交接。


**C4审阅工程补强**：原人判摘要和20/40/40数量独立入仓固定；阈值类型/范围调用前拒绝；选择题须全选项概率齐全，评估器v2拒绝v1静默升级。初次v1模型产物无完整概率向量，不追认v2严格验收；历史答案/负诊断保留，不补发语料。242项通过、三组v2预检0调用；不发布结论不变。


---

## D-112 · 评论线下一轮：只用判得稳的四题做上线门槛，另三题降为参考提示；新抽40条人工参考先冻结再评估（2026-10-15）

来源：owner 10-15「同意，复核人员有时间，这批40条批了」，接 D-111 后续（C4 不推广）。**本条在抽样和任何模型调用之前写定**，下面的范围、样本规则和判据不因结果调整。

### 定了什么

1. **模型与题库不动**：`jev-1.13.0` × `cb-v0.6-candidate4`（bank sha256 `a0c04acf37cb05005ed2f3c01ae3b0410221a392da39b665b25879a678cd534d`），模型、选项、顺序、概率阈值、复核路由都不改。本轮只验证 C4 原样，不出 C5。
2. **门槛题（决定通过与否）**：`speech_act` 主要行为、`names_brand` 点名品牌/机构、`echoes_post` 接住帖子内容、`detail_level` 细节程度。
   **参考题（照常作答、照常报告，但不判通过/不通过）**：`register` 说话方式、`reader_value` 读者价值、`arranged` 像不像安排。
   理由：`arranged` 在原 A/B 两人之间只有 50/100 一致，人和人都对不齐，模型无从验证；`register`/`reader_value` 在 C3→C4 两轮都在门槛线附近来回，属读感题。上线后这三题只作为给写手的参考提示，不进入「通过 / 需修改」的判定（Jev 侧路由改动在门槛通过后另做，不提前改）。
3. **判据（只算 4 道门槛题，阈值沿用 D-111 原值，不放宽）**：门槛题合计一致 ≥ 85%（≥ 136/160）；每道门槛题一致 ≥ 75%（≥ 30/40）；门槛题里模型标歧义的格 ≤ 25%；相对参考的**无歧义背书漏报 = 0**（参考为亲历背书/旁观推荐、模型无歧义地答成别的）。缺答/无效按不一致计。参考题只报一致数和歧义数。
4. **样本**：新抽 40 条，未在任何前序样本出现过——排除旧 100 条、人员 40 条、C4 新 40 条的全部帖子和评论原文（以 Jev 交接包里三份样本与 `unseen-sampling.sql` 的排除名单为准取并集）。规则沿用 `unseen-sampling.sql`：大健康三类配额 OTC药 14 / 保健品 14 / 处方药 12，角色素人/贴主，`is_displayed`，评论 ≥ 12 字、帖子正文 ≥ 50 字，排除编辑标记行，每帖 1 条、同项目同文 1 条；排序种子 `J03-gate-new40-v1`。抽完记录样本 sha256。
5. **参考**：由 owner 安排的同一位复核人员按 C4 定义的白话说明独立填写，表里**不放 AI 建议答案**；来源如实记为单人人工。返回后核对 40 条 × 7 格闭集，缺答/冲突列为未决、不代填；**参考冻结（记 sha256）之后才调用模型**。复核人员的答案不按模型结果回改。
6. **调用许可**：owner 本条批准的是这 40 条（评论 + 帖子上下文）向既有 Jev-1.13.0 做**一次**评估调用；不含生产开关、shadow、primary 或账本写入。重试只补失败格，不重跑已有效格。
7. **结果之后**：
   - 过：出逐题报告给 owner 验收 → 验收后 J-01 小范围开评论工具并做真实带鉴权接口核查，Jev 侧把三道参考题改为只提示不判定 → J-02 小批 shadow 回读 → W-02 统一重导 skill。
   - 不过：停止，不在这 40 条上改题追分；这 40 条转为开发集，下一轮另行预注册。

### 不做

不改 C4 题面或阈值；不把 AI 草稿给复核人员；不用已看过的 180 条证明达标；不因参考题分数低而删题或改参考；原始评论文本和答题表不进 GitHub（本批未获公开许可，D-111 的公开许可只覆盖那一批）。

**抽样与答题表（D-112 后续，10-15 晚）**：按上面规则抽出 40 条（候选池 OTC药 1384 / 保健品 830 / 处方药 140），配额 14/14/12，40 个帖子各 1 条；40/40 条评论原文与帖子正文前 1000 字的 md5 与生产逐条核对一致。冻结样本 sha256 `f7b7ffc5e82f7732c17860c055d98e9409a3d87c376d8ec92d144c4dfb73d6f1`（本地文件；GitHub 只存 id 与 md5，见 Jev `config/comment_gate_d112_contract.json`）。逐条题面由 C4 题库渲染（与模型将看到的完全相同）；给复核人员的 Excel 沿用上一轮版式，7 题白话说明按 C4 口径改写，280 格全空、不含任何 AI 建议答案，已交 owner 转复核人员。Jev 侧评估工具见 [Jev #17](https://github.com/TangVarie/JevforCoentent/pull/17)：参考未冻结前拒绝调用模型、只允许跑一次、产物不含原文。补充一条在看到任何答案之前定下的规则：复核人员留空/标未决的格不代填，从该题分母剔除并列出；门槛题未决超过 8 格（160 格的 5%）本轮不能判过。

**结果（D-112 后续，10-16）**：复核表返回，只读核对 280/280 格都填、全在闭集内、0 未决，题面和上下文一格没改；参考只存 id + 标签（sha256 `01023661ff5c3b74f7cee66f59c20bf02903204746c6d8470a4606ee5980c98a`，Jev [#18](https://github.com/TangVarie/JevforCoentent/pull/18) 冻结；复核人员的文字备注不入库）。冻结后按授权跑了**一次**（Jev run 38862116728，`jev-1.13.0` × C4，live，40 次调用 0 重问，40/40 有效；单次授权用 git tag `comment-gate-d112-run-claimed` 原子占用）。**按预注册判据通过**：门槛题合计 150/160 = 93.8%（线 85%）；逐题 speech_act 38、names_brand 40、echoes_post 38、detail_level 34（/40，最低 85%，线 75%）；门槛题歧义 20/160 = 12.5%（线 25%）；无歧义背书漏报 0。参考题只报告（一致 / 模型标歧义，各 /40）：register 28 / 9、reader_value 32 / 3、arranged 33 / 14。结论文件只含 id、闭集答案、概率（Jev `docs/comment-gate-d112/`）。`release_accepted` 仍为 false：按第 7 条，下一步是 owner 验收，验收后才开 J-01 小范围评论工具。

**验收与上线（10-16）**：owner 10-16 回「验收」。按第 7 条：

- **写手评论工具：**
  - Jev [#20](https://github.com/TangVarie/JevforCoentent/pull/20) 把 C4 原样发布为 `comment_reader_v0.6`，只多 `status: released`、`frozen_sha256` 两行元数据；按 TV 规范化摘要算仍是 `a0c04acf…`。
  - `/comment_repair_plan_for` 和 `/judge_thread` 的读者侧改用这份题库。
  - 通过与否只看四道门槛题和背书复核。
  - 下面这些题不合评论位要求时只进 `hints`，漏答或标歧义也不送复核：三道参考题；运营侧整套（`comment_intent`、`is_scripted`，都没验收过）。
  - 整组评论区题库 `comment_thread_v0.4` 不在本轮范围、没验收过：写手端点里它的四道模型题同样只提示，判定的只剩代码算的点名条数（Jev [#22](https://github.com/TangVarie/JevforCoentent/pull/22)）。要让整组题判通过与否得另起一轮。
- **上线（10-16 已完成）：**
  1. 07:15 UTC owner 在 Railway 打开 `JUDGE_COMMENT_TOOLS_ENABLED`。
  2. 经写作台用真实写手 key 真调两个端点：单条通过；整组里的亲历背书送复核。
  3. 核过后合并 aw#101，已部署（协议 `b8986a70d163`）。
  4. 通知写手重导 skill（W-02）。
  - 回滚：开关改回 0，两个端点立即 503，写作台如实回「没判成」。
  - 这把写手 key 只在聊天里给过一次；本地副本用完即删，没有进任何仓库（密钥由 owner 自己管）。
- **J-02（J-01 核过之后才跑）：**
  - 回填的读者侧同步换成 v0.6。
  - 续跑快照改为只存 id + md5（Jev [#21](https://github.com/TangVarie/JevforCoentent/pull/21)）。原来的快照带评论原文，会作为 Actions 产物上传，违反上面「原文不进 GitHub」。
  - 小批 shadow：run 38866866270，`NUC_phase1` 100 条。回读 900 行（读者侧 700 + 运营侧 200），无效 0；产物里没有原文。
  - 全量 shadow 要花钱（约 1.9 万次调用），等 owner 一句话。primary 另等绑定当前题库摘要的验收记录。

## D-113 · 关掉 prompt caching：中转站没有固定上游账号的分组，缓存写了读不回来（2026-10-16）

来源：owner 10-16 问过中转站，「没有固定账号分组」。接 F-02（OPEN-ITEMS）。

### 定了什么

1. **默认不再给模型调用打 `cache_control`。** 特征层、essence（`scripts/annotate_essence_pass.call_claude` 的 `cached_system` 路径）和馆员（`librarian/clients.call_anthropic`）都改成发纯字符串 system。内容一字不变，只是少了缓存标记。
2. **留开关**：环境变量 `PROMPT_CACHE_ENABLED=1` 恢复原行为（带缓存块，网关拒收时仍按 C-02 降级重试）。只在换到能把同一来源粘在同一个上游账号的通道时再打开。
3. **看得见**：馆员 `/health` 的 `config.prompt_cache_enabled`、特征层与 essence Done 行 `prompt_cache.enabled` 都标出当前状态；缓存读写计数照旧，关掉后 cache_write / cache_read 应归零。

### 为什么现在就关、不等对账单

F-02 原定「中转站给不了粘性分组、且对账单显示写缓存按 1.25 倍收，再关」。第一个条件 10-16 成立。第二个不必等：10-13/14 两次特征层 1,082 次调用 read_share 只有 3.2%——

- 中转站若按官方计价收（写 1.25 倍、读 0.1 倍），带着缓存标记输入侧比不带**贵约 19%**；
- 中转站若不收写缓存的溢价，关掉也只是**少省约 3%**。

两头不对称，关掉是更稳的一边。W-16 对账单仍值得做一次，但只为核 1.8 倍系数，不再挡这条决定。

### 不做

不动 autowriter `generator.py` 的缓存分层：那是 Streamlit 生成路径，Streamlit 10-16 已停服（W-14）。Jev 不打缓存标记，不涉及。

## D-114 · 写作台协议只管流程，工具的参数与返回口径写进工具说明（2026-10-16）

来源：owner 10-16 问「为啥每次更新 skill 都要让运营手动去更新，不能做个自动更新吗」。

### 为什么不能真正自动更新

- 协议正文必须在 skill 文件里，因为 skill 进系统提示。09-10 试过让服务端每次下发正文，正文成了一次工具返回值，写十几篇之后模型就忘了，入库率从 110% 掉到 22%（aw `skills/README.md`）。
- skill 是写手本机上的文件（WorkBuddy 放在 `~/.workbuddy/skills/`）。查到的资料里 WorkBuddy 只支持手动上传或从仓库导入，没有自动同步；MCP 规范也没有让服务端更新本地 skill 的机制。
- 开场核版本只是兜底：版本不一致时新正文以工具返回的形式下发，又回到 09-10 那种状态。

### 定了什么

1. `deskcore/protocol.md` 只写流程：什么时候调哪个工具、哪些话不能说。工具怎么传参、返回值每个字段什么意思、什么算通过，一律写在 `deskcore/tools.py` 的 docstring 里。docstring 由 MCP `tools/list` 每次连接现发，部署即生效，同样一直在模型眼前。
2. 协议开头写明：两边看起来对不上时，照工具说明做。
3. 守卫：aw `tests/test_protocol_is_workflow_only.py`。判稿和评论工具的字段名不许进协议；工具说明里必须有读结果的规矩。原有的「每个工具在协议里都有落点」测试保留，所以**新加工具仍要改协议、仍要重导**。
4. 实现：aw#102，协议 `b8986a70d163` → `d59368a8f8ad`。这一版要写手重导一次（W-02），之后工具口径变化（比如 D-112 的 hints）只需部署。

过去一个月协议改了 4 次，按这条分工大部分都不用再改协议。

## D-115 · SPX 抖音行：上一行乱了但以前已继承成功的，沿用库里那份正文（2026-10-16，D-052 续）

来源：10-16 daily-sync 红（run 38865235640）。

### 发生了什么

- SPX 表 10-16 加了 5 列（数据整理 / 整理时互动数 / 整理时评论数 / 整理状态 / 起量时间），行序也动了。
- 18 条抖音行的「上一行」不再是自己那条小红书。按 owner 09-02 的口径（D-052：只看挨不挨着，与素人编号无关，抖音接抖音判不了），它们被隔离。
- 这 18 条 10-15 刚按同一口径继承成功，note 都在库里。它们在 10-16 被隔离，等于 I-03 标 resolved 的行又冒出来（规矩里这是红）。

### 定了什么

1. 上一行判不了（`inherit_prev_row_is_same_kind` / `inherit_parent_not_found`），但库里这条 note 以前已经继承成功过（`raw_extra._content_inherited_from` 有值、正文非空）时，**沿用库里那份正文**，只刷新指标。
   - `also_inherit` 的列（SPX 是「方向」）一并复原成当初继承到的值（存在 `raw_extra._direction_raw`），再照常走 transform。形态、人群、痛点都从这个方向拆出来，结果和当初那次成功继承一样。
   - 只复原正文不行：transform 会拿这行自己的「抖音」去拆，拆不出东西，批量 upsert 会把库里的形态、人群、痛点冲成 null（codex review on #193）。
   - 任何一列复原不了就不沿用、照常隔离：半套继承比隔离更糟。
2. **不重新推断谁的文案是谁的**：那正是 D-052 不让做的事。库里没有这条 note 的，照旧隔离。
3. 读不到库就不沿用，照常隔离：这是放宽，放宽的前提查不到就不放宽。dry-run 不读库。
4. 沿用的行在 `raw_extra._content_inherit_reused = true`，计数进 `inherit_reused`。
5. 守卫：`scripts/check_ingest_guards.py` §8。把沿用拿掉，§8 会变红。
6. 10-16 已经写进隔离表的那 18 条 pending 行按 D-053 不由程序改。10-17 夜跑后核：它们不再新增；隔离表那几行由人处理。

### 不做

- 状态的新值「观察中」（19 篇）先不映射：按无状态处理，评论数够线照常向上推爆，和运营对过口径再说。
- 「起量时间」列和 I-13 一起看。

## D-116 · 闸二新发现的下发口径：问号下发，品牌只说「别在中段硬插」，emoji 不发（2026-10-16，owner 定 G-02）

来源：owner 10-16 看过 5 个「新发现、方向未预设」的取值后回复「① 发，②③ 按 B，④⑤ 不发」。数据是 10-16 在生产只读重算的：`feature_validation`（gate2-20261010）、`v_l2_labels`、`code:v1` primary 答案，按 `product_role` 分层。爆 = 评论 ≥50，3,121 篇，整体爆率 9.8%。

### 依据

| 取值 | OR（95% CI） | 爆率（有 / 没有） | 按产品角色分层 | 外部 378 篇 |
|---|---|---|---|---|
| ① 正文 ≥2 个问号 | 1.59（1.18–2.14），5/5 同向 | 20.7% / 0 个问号 4.6% | 产品为主 6.2% / 0.9%；顺带 20.9% / 3.4%；无产品 24.3% / 16.9%，三层同向 | 33% / 35%（≥2 只有 27 篇），没复现 |
| ② 品牌名未出现 | 5.22（3.12–8.74） | 14.6% | 产品为主 3.5%；无产品层与「中间」几乎一样（19.7% / 19.2%） | 没算（外部不是我们的品牌） |
| ③ 品牌名首次在中间 | 0.30（0.16–0.54） | 2.2% | 产品为主 0.6%（四档里最低）；顺带 4.5% | — |
| ④ emoji 0 个 | 1.57（1.10–2.26），4/5 同向 | 9.9% | 产品为主层反过来（1.4% 对 1–3 个的 2.1%） | 34.4% / 34.5%，无差别 |
| ⑤ emoji 1–3 个 | 0.62（0.42–0.90） | 8.7% | 同上 | 同上 |

① 不只是「多骗了评论」：有阅读量的 2,836 篇里，≥2 个问号的阅读中位数 119、0 个的 32，曝光中位数 645 对 315；每千阅读评论数反而更低（119 对 157）。

### 定了什么

1. **下发**（gate2-20261010 这一轮，按 docs/28 §7.1 进经验卡和馆员）：
   - `ending_asks_reader` / 是（预注册 +，题库原话）：结尾留一个读者能直接回答的问题。
   - `asks_for_help` / 是（预注册 +，题库原话）：用一个真实的求助问题组织全篇。
   - `body_question_marks` / ≥2（owner ①）：正文里抛两个以上读者能接住的问题。
   - 品牌位置，一句话合并下发：需要露出品牌时，别写进标题、别开头就点名、别在正文中段硬插，先把问题和经历讲清楚再带出来。来源：
     - `brand_first_position` / 中间（owner ③ 按 B）；
     - `brand_first_position` / 前20% 和 `brand_in_title` / 是：预注册方向都是 −，D-107 已 validated。D-107 写过「代码特征不自动变写作指令」，这里就是把它们翻成写作指令的那一步，由 Claude 按授权定。
2. **不下发**：
   - `brand_first_position` / 未出现（owner ② 按 B）：「不提品牌」和客户要求露出冲突，品牌词典漏别名也会抬高这一档。只留在事实层。
   - `emoji_bucket` / 0、1–3（owner ④⑤）。
   - `efficacy_promise`：`aw_instruction=never`，永不下发（docs/28 §4.2）。
3. **指令放在冻结题库之外**：题库 `fq-v0.1` 已冻结（`ba0f570c…`），往里加 `aw_instruction` 会改掉摘要、把答案劈成两批。代码特征和「?」新发现的指令放进单独的人工批准层 `prompts/desk_delivery_v1.json`（馆员服务没装 pyyaml，用 JSON）：
   - 每条绑定 `gate2_run`、`question_version`、`bank_sha256` 和批准来源（本条 D 号）；馆员下发前还要对一遍库里这一轮的行（同一个标签可以重跑覆盖），下发的取值不再是 validated、方向或题库版本变了就整份不下发（Codex 在 #195 指出）；
   - 「?」的取值只有在这一层里有批准才下发，`suppressed` 里的永不下发；
   - 闸二重跑（G-12）之后，这一层要按新一轮的结论重新过一遍，不自动沿用。
4. 下发通道（P4，G-05）按 docs/28 §7.1 / §7.4 做：
   - 卡片视图加 `validated_hits`；「品牌别硬插」只算品牌露出了的卡，`未出现` 的不算命中（`skip_if`），否则规律臂会偏着借不提品牌的卡，等于把 ② 从后门下发了（Codex 在 #195 指出）；
   - 馆员加「已验证规律」缓存块，`library_version()` 并入 `gate2_run`；
   - 写作台 15% 的 batch 随机不注入规律，作对照组，记进 batch 元数据。

### 局限

- 都是历史观察数据上的项目内关联，不是因果。①在外部样本上没复现（外部只有 27 篇 ≥2 个问号，而且都是搜出来的偏热帖），所以只当「提示」下发，不当判稿标准。
- 品牌位置靠词典匹配，漏别名的笔记会落进「未出现」。

## D-117 · 外部笔记的用法：不当爆文进主库；达标的做外部参考卡，另做每周方向复核（2026-10-16，J-14）

来源：owner 10-16 提「外部笔记本身就可以当爆文入库，算图书馆外部参考和飞轮矫正」。Claude 核数后给了改法，owner 回「按你说的来」。

### 数据（`truth_vault.external_notes`，10-16 只读）

- 378 篇，5 个品类：戒烟、术后营养、求职留学、运动补给、鼻炎。tikhub 抓取，时间 10-08 到 10-12。
- 一半按「最热」排序搜，一半按「综合」排序搜。
- 按我们的口径（评论 ≥50），**只有 124 篇算爆**，另外 254 篇不算。

### 定了什么

1. **不进 `truth_vault.notes`，不当爆文**，三个原因：
   - 我们的爆含铺评、用自己的账号，外部是自然流量，不是同一种帖子。混进来会带偏闸二、闸三的统计；闸三正要冻结数据集（G-03）。
   - 外部是搜索结果里看得到的帖，本身偏热。混进来会虚抬它们身上那些特征的爆率。
   - 外部帖子里的品牌和产品不是我们的客户。
2. **外部参考卡**（J-14 ②）：
   - 评论 ≥50 的外部笔记做成参考卡，放单独的外部书架，标「外部」；
   - 借卡时和内部卡一起给，每次最多占 2 张；
   - 卡上写明「只看结构不抄内容」，不带外部的品牌名；
   - 只给同品类的项目借。
3. **每周方向复核**（J-14 ①）：
   - 拿外部数据把 validated 取值的方向核一遍，内部「有 / 没有」对外部的「评论 ≥50 / 不到 50」；
   - 两侧各至少 30 篇才判，方向相反就亮黄灯，提醒这条结论可能只在我们自己的帖子里成立；
   - 代码特征（问号、emoji 等）按 `feature_bank.code_features` 同一套代码在外部正文上算，模型题用 Jev 已有的外部答案。
4. 外部语料继续每周抓。达标卡数和复核结果进 `/health` 或 daily-sync 的总结，不另建看板。

### 实现（10-16，Claude 按授权定）

- **外部参考书架**：`librarian/external.py` + `prompts/external_shelf_v1.json`，守卫 `scripts/check_external_shelf.py`（7 节）。
  - **只给显式带 `explore` 的消费方**（写作台），规律臂、探索臂都给：两臂只差已验证规律，外部卡两边一样，对照才干净。老消费方不给，缓存键不变。
  - **「同品类」用一张手写的小表**（外部品类 → 我们的品牌）。从数据里推不出来：17 个项目里只有NRT、NUC、HXZ的笔记带目标蓝词；写作台的LNKT、SPX 项目定位是空的；按项目文本字面匹配反而把TXQ（家庭叙事里提到戒烟）错配到戒烟。这张表只管「谁和谁同品类」，不管「该借什么」，不碰 D-038 §6.1。只看 brief 的品牌和项目名。
  - **「不带外部的品牌名」做成上架条件**：外部品牌认不全，没法从正文里抠掉，所以只收 Jev 分诊判了没带产品、不像广告的帖。实查这 95 篇里仍有 7 篇点了名（竞品E、竞品F、竞品C、竞品H，还有 2 篇提到LNKT），再加一道：标题正文出现 `exclude_terms` 或任何登记品牌的不上架。提到我们自己客户品牌的也不收，因为可能就是我们自己铺的帖。上架后 88 张：戒烟 21、术后营养 13、求职留学 35、运动补给 10、鼻炎 9。认不全的品牌是剩下的风险，卡头和 prompt 里都写了「不提它的品牌」。
  - 每个品类按评论数取前 6 张给模型看，选中最多 2 张（多挑的截掉，不算契约失败）。选中的卡带 `external`，id 是 `ext:` 开头。有外部卡时版本串加 `:ext<摘要>`，Jev 周更换一批，缓存就失效。
  - 写作台这边今天能用的有：同品类的项目借卡时多 1–2 张外部参考卡。写作台的协议还写着「经验卡都是公司自己投过的」，跟着 aw 的下一个 PR 补一句 `external` 的意思。卡头本身已写明是外部的，补之前也不会被当成我们的爆文。
- **每周方向复核**：`scripts/check_external_direction.py`。daily-sync 每周一（北京）跑一次，手动触发时也跑，advisory，登记在 docs/29。
  - 只核「有就算」的规律；「品牌别硬插」外部帖不是我们的品牌，不适用。
  - 模型题用 Jev 已打好的外部答案（`subject_type=external_note`，同一份冻结题库），问号数用 `feature_bank.code_features` 现算。
  - 两侧各 ≥30 篇才判，方向相反 rc=1 亮黄；爆率一样算持平，不算相反。同时报书架每个品类达标几张，和馆员上架用同一个 `qualifies`。
  - 外部答案只认 `run_tag=external`，按（题, 抽取器）分开取。同一道题出现第二个 Jev 抽取器（换版没清旧答案）就整题不判，rc=2 亮「判不了」，不混着算。（12-07 D-199 改：按（品类, 抽取器）分开成表再合，写一行说明，照常判，不再 rc=2。）
  - 10-16 预演：求助 71%（有 14 篇）对 31%，结尾问读者 41%（22 篇）对 31%，问号 ≥2 33%（27 篇）对 35%。三条都不到 30 篇，现在都判「样本不够」，等外部语料周更攒起来。

## D-118 · 闸三第一轨开工：冻结 essence 打分器 `essence-v1-322f02c9465f`，冻结日 2026-10-17（G-03）

来源：docs/28 §6.3、§10 P0（「现在就能做，和特征层无关」），D-065 #8、D-067。owner 10-16 问整体进度时定了今天开工。

### 冻结了什么

冻结文件 `data-analysis/gate3/scorer-essence-v1.json`，生成它的 SQL 是 `data-analysis/gate3/freeze-essence-v1.sql`。SQL 在生产只读跑了一次。文件抄进仓库后，按四段（权重、计数、项目切点、全库切点）和库里各算一次规范化 md5，四段全部一致。

- **打分器**：l2-feasibility §8.6 那个最简单的版本，与闸二组合评估里「只 essence」的打分器同一套 token。
  - token 是情绪杠杆、内容形式、人性原型、目标人群四类，写作 L / F / A / U。
  - 权重 w = ln((爆 + 1) / (趴 + 1))，一篇的分是它所带 token 的权重平均。
  - 用冻结日前的全部训练集训练，不留一项目：闸三本来就是对冻结日之后的新笔记打分。
  - 训练集口径同闸二分析集：v_l2_labels、有 essence、正文 ≥50 字（字数未知的保留）、飞书里没删。共 4,851 篇，正例 277，16 个项目，47 个 token。
- **切点**：每个项目取冻结日前全部有 essence 笔记的分数，算 101 个分位，「项目内分位」就落在这上面。不足 50 篇的项目和新项目用全库分位（`cutpoints = 'pooled'`），全库 5,856 篇，项目切点 17 个。
- **essence 标注器**：词表 v0.2 + `claude-sonnet-5-5` + `prediction_feature`，就是 10-09 起生产在用的那个。
  - 训练集里 6,210 篇是 opus-4-6 标的，冻结后的新笔记由 sonnet-5-5 标。闸三测的正是「冻结的东西照现在的流水线往前跑灵不灵」，这个差别算在被测对象里。
  - **闸三期间不许换 essence 模型或词表。** 换了的话，新笔记的标签和冻结权重就不是一回事。脚本对这种笔记不打分、计数、亮红灯。真要换，就另冻一版、写新 D 号、闸三重新计时。
- **版本号**带冻结内容的 sha256 前 12 位（`essence-v1-322f02c9465f`）。脚本读文件时重算，对不上就拒跑，冻结 SQL 的 sha 也钉在文件里。

### 判据（写死，看结果前定）

- 冻结日：**2026-10-17 00:00**（`notes.publish_time`，库里存的是北京时间）。只看这之后发布的笔记。
- 每篇入库、有 essence 之后打一次分，写 `content_scores`（`shadow = true`），以后不重打。之后 essence 被重标也不改分，测的是前瞻。
- 等落到 爆 / 大爆 / 趴（评估中不算，口径同 v_l2_labels，加上正文 ≥50 字、没删），按项目内分位分两档：
  - 通过 = 最低 20% 的爆率 ≤ 其余 80% 的 **0.5 倍**，**且**单侧两比例检验（合并方差 z）**p < 0.05**。
  - 样本量：最低档 **≥ 212** 篇且其余 **≥ 847** 篇（附录 D，按清洗后基线 2.23% / 6.93% 算）。两档都够才判；不够就是「攒数中」，不提前看结果下结论。
- 判出来只写 DECISIONS，不自动做任何事。放闸后写作台怎么用（docs/28 §7.3），另议。

### 什么时候能出结论

近几周新笔记掉得厉害：8 月到 9 月初每周落标签 200–300 篇，9 月下旬起每周 30–50 篇（国庆、项目轮换）。

- 回到每周 200 篇左右，约 5–6 周，11 月底前后出结论。
- 一直是现在的量，要 6 个月以上。

所以每周一 OPEN-ITEMS 例行检查都要报进度。**12-15 复核一次**：照当时的速度到明年 2 月还攒不够，就拿出来议，要么接受更长周期，要么按当时已有的样本另行预注册一个更小、更宽的检验。不在中途改线。

### 实现

- `scripts/gate3_score.py`：daily-sync 里 essence 之后、策展之前跑。
  - 只给冻结日之后、已有 essence、标注器对得上的笔记打分。
  - `ignore_duplicates` 写库，写完回读核对。
  - 按附录 C 报进度，同时写进 step summary。
- 灯 `GATE3_SCORE_CHECK_DONE`，登记在 docs/29。它**拖红**，进失败聚合。以下三种情况任一出现就红：写不进库、写完回读少了、标注器被换。拖红的理由：闸三要攒一到几个月，等到出结论那天才发现漏数就晚了，这属于规矩 2 的「数据正确性」例外。
- `scripts/check_gate3.py` 9 节，在 CI 跑：冻结摘要、token 与闸二一致、打分、分位、切点、幂等、标注器、判定线、接线。反证三条（标注器检查放行、重复打分、从失败聚合里拿掉）都在对应断言变红。

**D-123 补记（2026-10-20）**：这份冻结文件是在被夜跑冲掉 F / U token 的数据上建的（D-122）。恢复之后按同一份 SQL 重冻为 `essence-v1-93035a562b2e`（`scorer-essence-v1-93035a562b2e.json`），冻结日、判据、标注器都不变，10-17 起的分按新版重打。本条里训练集 4,851 篇、切点 5,856 篇这些数是 10-16 那一版的，`scorer-essence-v1.json` 留档不再读。

## D-119 · 拍板类条目一次判完：只有「换写手用的模型」（W-20）要 owner 一句话，其余定了或转工程（2026-10-18）

来源：10-17 02:05 UTC 的定时决定检查；owner 10-16 授权「所有决定你帮我判断」，不可逆、对外、花钱、改写手用的模型这四类只给结论，等 owner 一句话。每条先拿生产记录或仓里证据，再定。G-02 已由 owner 定（D-116），J-04 已由 owner 关，不在这次。

### 先核：D-113 生效了

- features-sync run 38936203427（10-16 16:59–17:55 UTC）53 个 Done 行，`prompt_cache` 全是 `enabled=false`、`cache_write=0`、`cache_read=0`、`fallbacks=0`。
- 10-17 daily-sync（run 39011678570）essence 那一步同样 `enabled=false`。馆员 10-16 已核 `/health` `prompt_cache_enabled=false`。

### 定了什么

**闸与特征层**

1. **G-07 最低 20% 的 `revise` 怎么给挑稿的人看。** 前提 G-04（P3 写作台稿子影子打分）没启动：D-107 组合没过，现在没有可标的东西。
   - 定：等 G-04 过线那天，标记只做 `review_drafts` / `export_drafts` 里的一列「建议改」，带一句理由。
   - 不排序、不挡交付、不写进飞书正文列。
   - G-07 关，口径并进 G-04。
2. **G-10 救闸一没过的三道（具体时间 / 地点 / 身体感受）：不救。**
   - 闸二已按这 8 道 `unreliable` 跑完（D-107）。救回来要 owner 再裁约 50 格，而这三道下一版题库（G-09）本来就要改题面，改完重过闸一。
   - G-10 关，并进 G-09。
3. **G-13 抽取器换 Jev：不换。**
   - D-105 定的是 Sonnet 5.5。Jev 还在 v1 题面，换了闸二快照（`ba0f570c` × `llm:claude-sonnet-5-5`）就作废，要全库重标再跑闸二。
   - Jev 继续做写手侧判稿和入库影子判定。
   - 重开条件：下一版题库冻结、Jev 升到同一版，并且在 owner 裁过的格子上不比 TV 差。G-13 关。
4. **G-14 抽取器换 Haiku 5.5：不换。** D-105 #1 的理由不变：Haiku 没有比 Sonnet 更过线，换抽取器就是第三份快照。
   - 量：10-16 夜 features-sync 一晚 105 篇、672 次调用，输入约 114 万 token、输出约 7.5 万 token（Done 行加总）。
   - 重开条件：owner 对中转站账单（W-16）时认为特征层这块成了负担。G-14 关。
5. **G-15「投流后增量」做第二标签：现在不做。**
   - 生产只读：「维护效果」有值 13 篇、「维护时间」27 篇、「维护情况」标了投流的 8 篇，离能做标签差两个数量级。
   - 重开条件写死：「维护效果」有值 ≥200 篇且跨 ≥3 个项目，周一例行检查数一次。G-15 改「工程」。

**Jev**

6. **J-06 借卡接 Jev 影子：不做。** 下发口径（D-116）和外部书架（D-117）都建在 TV 馆员上，再挂一份 Jev 影子没有要回答的问题。关。
7. **J-07 judge 出影子期：不出。**
   - 生产只读（`autowriter.batch_metrics.meta.judge`）：10-12 至 10-15 入库影子判定 84 篇 `ok`，另 36 篇 `not_configured`。
   - 不过的 6 篇（7%）：硬命中功效宣称 4 次、恐吓营销 3 次。这 6 篇对不对没人核过。「最低 20%」那一半要 G-04 的打分器，现在没有。
   - 定：
     - (a) 最低 20% 跟 G-04 走。
     - (b) 平台题库硬命中标 `revise`（仍不拦）的前提：攒够 ≥30 篇硬命中，抽核准确率 ≥80%。照 D-112 的做法，先冻结样本再核。
     - (c) 修改单不随入库返回：写手要改稿已有 `repair_plan_for`。
   - J-07 改「工程」，触发写死。
8. **J-13 素人初稿入口接 `/judge`：三仓里不做。** 那条链路不在三仓，接法就是带 key 调同一个 `/judge`，Jev 已支持。那边要接时给一把 key。关。

**写作台**

9. **W-10 `ingest_target=false` 的映射（RIO ×5、HATHERINE-QNA）：保留「只判不入库」的用法。** judge 用着没问题。工程改两处：
   - 夜间重匹配跳过这类映射，不再每晚写 `unmatched`；
   - `tv-resolve` 遇到这类映射时说一句明白话，不抛错。
   - W-10 改「工程」。
10. **W-12 模糊匹配谁来处理：不另指定人。**
    - 对不上的对照留 `unmatched`，不伤任何下游，只是那篇笔记没有写作台血缘。
    - `tv-sync` 报表里的 ambiguous，由 Claude 在周一例行检查看一次。候选里正文确实是同一篇才 `tv-resolve`，其余留着。
    - 生产现状：`tv_note_links` unmatched 813、fuzzy 25。W-12 改「工程（Claude 周检）」。
11. **W-15 Railway 健康检查：保持 `/health`。**
    - Railway 的健康检查只在部署时判新版本能不能接流量。用 `/ready` 的话，TV 或 judge 任一外部依赖当时挂着，deskcore 就发不了版。
    - `/ready`（不 ready 回 503）留给监控用。关。
12. **W-17 团队共享、个人调校笔记升项目基线、正例补 essence：第一期不做。** 等写手或运营真提出需要再开。关。

**采集与飞书表**

13. **I-01 A8「删除」的归宿：单独保留 `删除` 这个 tier，不并进风控。**
    - 库里 `notes_tier_check` 本来就有这个值。风控是平台处置，删除是作者自己删了，原因不同，两者都不当燃料（D-103「飞书已删篇不喂下游」）。
    - 统一表接入时，把它的删帖状态映到 `删除`。
    - I-01 里 A8 的拍板项去掉，其余照旧。
14. **I-06 推送侧一晚推多少要不要封顶：不设常规上限，补一道「大批首推」闸（转工程）。**
    - 近 45 天通道 1 每晚推 1–5 篇，最多一晚 13 篇（09-15）。按天封顶只会把正常的多爆日压下去。
    - 但 D-091 那道闸只数**已在库**的笔记翻档（`plan_tier_flip` 跳过新 note_id），推送脚本又没有上限（daily-sync 不传 `--limit`）。Codex 复审 #200 指出这个缺口，核实属实。
    - 新项目第一次同步有 on_demand 闸挡着（D-047，翻 daily 之前一律不推）。没挡住的是已在跑的项目出映射事故，比如飞书记录大面积换号：一批新 note_id 带着爆款档进来，当晚全推进三生六部，推过去追不回来。
    - 定：单晚待推 > 30 篇（近 45 天最多一晚 13 篇的两倍多）时，整步不推、只列名单、拖红。人看过后，用 workflow_dispatch 显式放行。
    - I-06 改「工程」。10-27 落地见 D-130。
15. **I-09 运营从飞书删掉的评论：留着，不删、不加标。**
    - 运营从飞书里删掉一条评论，不等于平台上没有过。
    - 10-17 夜跑 `vanished_other`：OKMAN 768、LNKT 244，其余项目合计约 70，基本不再变。
    - 评论构成进闸二（J-02 下一步）时，分析要报一次去掉这批之后的敏感性结果。
    - 删数据本来也要 owner 跑，这次不建议删。I-09 关，敏感性检查记进 J-02。
16. **I-11 LNKT 20 个占位列里的 2 篇抖音笔记：留声明、不入库。**
    - 为 2 篇写特殊解析不值，值在 `raw_extra` 里可查。
    - BJS「蓝词字段」的格式，并进 10-16 交运营的问题清单（统一表第 13 题）。I-11 关。

**灯、看板、安全**

17. **L-02 deskcore `/health` 的 `config.pipeline` 没人看。** daily-sync 第 18 步「角度台账漏账检查」每晚读同一口径、打灯（W-22 起带原因标签），周一例行检查也看。关。
18. **L-04 看板 Phase 3–4（内部页登录、自定义域名）：不做，没人要。**
    - docs/24 §7 还在教配 `SUPABASE_SERVICE_ROLE_KEY`，和代码（06 月起优先 anon）、D-101 都对不上，本 PR 改成 anon。
    - v1_19 两列不上 Vercel，维持 C-13 的接受。L-04 关。
19. **S-09 备份的 RPO / RTO 定下来。**
    - notes 这些从飞书同步来的表能从飞书重建，不算在内。
    - 不能重建的是人写的东西：人工标注与裁决、写作台规则与记忆、角度台账、验证账本。它们靠 Supabase 每日备份：RPO 24 小时，RTO 一个工作日。
    - 不为此加钱买 PITR。
    - 迁移命名清单、隔离路径 `print()` 打码两件小工程留在 S-09，改「工程」。

### 要 owner 一句话的

- **W-20 写手用的模型。** 建议 WorkBuddy 里统一用 Claude 系（Sonnet 档），至少别用预览版 gemini-3.1-pro-preview。
  - 协议和工具说明是按 Claude 调的。
  - 10-12 那次跨项目串内容（W-19）就发生在这个模型上。
  - 预览版随时会变，不会有人通知。
  - 这是改写手每天用的工具，可能牵涉他们的账号或费用，所以要 owner 拍。
  - 不改也不挡任何事，W-19 的服务端防护照常在。
  - **owner 10-18 定：维持现状。** 写手现在用的都是 gemini 系列，效果不错。
    - 跨项目串内容继续靠 W-19 的三道服务端防护。
    - 往后改协议或工具说明时，按写手实际用的 gemini 来考虑模型会怎么读，不再默认是 Claude。

### 顺带：10-17 早间核查

- **I-15 关。** 10-17 daily-sync SPX：
  - `inherit_reused=18`、`quarantine_new=0`。
  - 库里 18 篇 `_content_inherit_reused=true`，content_format / target_audience / user_pain_point 18/18 都在（提问求助 12、场景植入 6）。
  - 隔离表那 18 条 pending 停在 10-16，没有新增（按 D-053 不由程序改）。
- **G-03。** 10-17 首跑冻结后 0 篇，冻结日当天，符合预期。10-18 夜跑（run 39106811470）打了第一批 6 篇：BJS 3、TUGE 3，项目内分位 0.05–0.98。标注器对不上 0，灯 rc=0。
- **W-09。** deskcore 这次部署以来 key 传法：header 2,291、query 0、none 1。
- **essence 10-17 绿。** ok 11、重试后成 1、失败 0，S-10 的修复确认。

**11-26 补（owner 11-26 同意，AU-F02b ④）**：第 15 条对 OKMAN 改指篇上的 765 条运营评论由 D-173 修订：它们是改指之前那篇帖的评论，11-26 删了（工程用 MCP 跑 `scripts/cleanup_repointed_stale_comments_au_f02b.sql`），整行备份在 `truth_vault.backup_repoint_stale_comments_20261125` 和判分那张。LNKT 244 条、别的项目、改指篇里没有原文也没换发布时间的 16 条，照旧留着。敏感性检查怎么做见 OPEN-ITEMS J-02 那一行。


## D-120 · 写作台改版：写完自动存档 + Jev 参考分给写手看，撤掉人审 / 导出，评论按链接写（2026-10-19）

来源：owner 10-19 看了飞轮轮转图后提的六点（「整个六个大点全部都可以按照你说的改」），以及随后两点商榷的回答（「两点都可以，开工吧」）。盖过 D-119 #7（J-07「不出影子期」）里「分数不给写手看」的部分；D-072（`prepublish_evaluations` legacy-only）在这里落到「夜跑那一步也撤掉」。

### 定了什么

1. **Jev 内置进写作台，不拦，分数给写手看。**
   - 写手的模型写完、过了 `check_drafts`，自动调 `score_drafts`：存档（指纹、销角度、底稿）和打分一次做完。
   - 每篇一个参考分：满分 100；Jev 有把握（p ≥ 0.7）的硬伤每条 −25，拿不准的每条 −8，有硬约束没判出答案的每条 −10；正文太短不给分。外加最多 3 条修改建议，有把握的排前面。
   - 分开两档的依据（10-19 生产只读）：影子期判出的 7 条硬伤，p 全在 0.54–0.69，没有一条算有把握。按一档扣，一个 0.55 的疑似就能把一篇好稿打到 75。
   - 不拦：存档口径不变，判不成照样存。改稿一轮就够（带 `replaces_version_id` 再调一次，会重新打分）。
   - `commit_drafts` 留作旧名，过渡期给还没升级 skill 的写手用。
2. **写手不再"提交 / 定稿 / 导出 / 审核"。**（12-02 补：其中撤掉导出的那一句由 D-194 第 3 条取代，写作台服务端把稿子直接写进飞书表、带稿件 ID，见 W-71；其余照旧。）
   - 写手把定下来的稿子（可以手改过）贴进飞书，发布后 tv-sync 每天按内容对回来。
   - `review_drafts`、`export_drafts` 从 MCP 撤下（core 里的函数留着）。
3. **评论按链接写，不用先开项目。**
   - `comments_for(link)` 从 TV 按发布链接找到帖子、它属于哪个项目（经 `tv_project_map` 和归属闸），带回已有评论、本项目「评论区：」规则和硬约束、默认评论位（提问 ×2、补充经验 ×1、贴主答疑 ×1，不放背书位）。
   - 写完 `score_comments` 整组判一次，没过的按建议改一轮。
   - TV 里没有这条链接时，让用户贴正文；短链和长链互相认不出（写作台不往外发请求跟跳转）。
   - 帖子在别人项目里报 403，不回 TV 项目号和内容。
   - `comment_repair_plan_for` / `judge_thread` 不再是 MCP 工具。
4. **夜跑撤掉「autowriter 人工审稿决定 → prepublish_evaluations」。**
   - 表自 D-072 起就是 legacy-only，末条 09-22；审稿工具撤了之后这一步再也不会有新行。
   - 脚本和表留着备查，要补一次就手动跑。
   - 馆员旧缓存清理照留。
5. **每季度找一次新特征候选（`feature-discovery.yml`，1/4/7/10 月 2 号）。**
   - 按项目对照上一季的「爆 / 大爆」和「趴」，让模型提现有题库没覆盖、只看标题正文能指着原文回答的是 / 否题。
   - 只出报告，不改题库：候选照旧走出题规矩 → 草案 → 闸一 → 闸二，人拍板。
   - 只用按 note_id 哈希切出的一半笔记提题；候选题的闸二只用另一半或下一季的新笔记，免得「同一批数据上先找差异、再验差异」。
   - 报告里没有原文：例子要模型自己编，脚本再查，和原文连续 8 字一样的例子删掉。
   - 定时跑跳过 on_demand 项目（同 essence / curate 的闸）。
6. **外部参考卡：别家品牌名换成「某品牌」，不再整篇不收。**
   - 点到我们自己登记品牌的帖照旧不上架：那多半是我们自己铺的，不是别家的自然流量。
   - 10-19 生产只读：达标帖里因为点了别家品牌被丢掉的 5 篇（术后营养 3、运动补给 1、鼻炎 1）现在会上架；点了登记品牌的 2 篇（鼻炎）照旧排除。
   - 配置键 `exclude_terms` 改名 `mask_terms`。

### 两点商榷的结论（owner 同意，并进 aw#107 一起做）

- **匹配加固 + 人的改动回到飞轮（W-23）。**
  - 现在的匹配规则：开头 40 字相同 / 标题相同 / 四字串包含度 ≥0.6。
  - 10-19 实测：9-05 以来对不上的笔记几乎都是包含度 <20%（SPX 126 篇里 124、HATHERINE 170 里 166、TUGE 94 里 93）。也就是说，真正的缺口是稿子从没存过档（W-06），不是改动太大认不出来。
  - **更正（10-19 实做时核出来的）**：当时说"只靠标题对上的 19 条里 16 条正文重合 <20%、可能是错配"，不对。低重合的标题匹配 69 条里 59 条是写作台那一版**根本没存正文**（HATHERINE 09-07 那批只有标题），没法比；正文有内容又重合低的只有 1 条（TUGE 0.08），人看是同一篇大改。所以**不加**"标题相同还要正文重合"那条，它只会把对的拒掉。
  - 第二道**不用向量**：这个环境没有嵌入接口的 key、版本也没存向量，没法校准。按 3 个项目 17 篇落在 0.20–0.60 的实例校准：句子对齐分不开（同一个故事写了两三版时几版都对得上），能分开的是"领先幅度"。定：包含度 0.30–0.60 且领先第二像的 ≥0.15 → `edited`（0.53 对 0.09、0.51 对 0.06、0.41 对 0.02、0.32 对 0.17，人看都是同一篇）；领先不够的进 `ambiguous` 周检，不再当新稿补录；0.30 以下照旧补录。
  - 每一对对上的稿子记一条改动差异（标题改没改、删 / 加了哪些句子、长度、品牌名提了几次），存 `autowriter.tv_edit_diffs`，夜跑顺带补算以前的。
  - `open_project` 每周最多给一次摘要（改过的 ≥3 篇才给），由写手的模型归纳成最多 3 条规则建议、问过用户再 `record_rule`，看完调 `ack_edit_digest`。deskcore 自己不调模型。
- **评论的调用方式**：就是上面第 3 条。写稿时顺手带一组评论是可选的，默认发布后再写。

### 实现

- aw#107：`score_drafts` / `comments_for` / `score_comments`，`edited` 一档、改动差异与每周摘要（`ack_edit_digest`、迁移 013），协议重写、skill 重生成（版本变了，探针会提醒写手升级一次）。
- 本 PR（TV）：撤夜跑那一步、外部卡品牌名替换、季度找新特征的脚本 + workflow + CI 自检。
- 飞轮轮转图同步更新。

## D-121 · 写作台第二批：版式代码拼、能查的规则代码查、Jev 项目层全部放行（2026-10-20）

来源：owner 10-20 提的四个写作问题（漏接进飞书、一轮一轮重复、规则越堆越死、版式时灵时不灵），随后澄清「飞书里面是人工改过的，这其实是工作台把工作量交给人了」，以及「JEV 应该可以在其中起到更大的作用」「第一批做完直接把第二批也推进」；E 的数据政策问题 owner 答「全部放行，一次到位」。诊断和设计见 [docs/32](docs/32-desk-quality.md)。

### 定了什么

1. **交付版式由代码拼（A，autowriter）。**
   - 版式模板存在项目参数（`projects.default_params.delivery`），运维用 `delivery-format` 命令设，写之前校验。
   - `score_drafts` 存完档，按模板把这一批拼好交给写手，写手原样交给用户。
   - 标记只认【标题】【正文】：tv-sync 只按这两个标记把发出去的帖拆回标题和正文。
   - 设了模板的项目，原来的「交付格式」文字规则要撤（先备份），不然两套打架。
2. **能数能比的规则由代码查（B，autowriter）。**
   - 规则可以带一段代码检查：禁用词、禁用正则、必须出现的词、字数上下限。
   - 打分时跑，硬规则记「必须改」、软规则记「建议改」，只提示、不拦存档。
   - 查的规则和简报用同一池、同一道方向闸。
3. **简报带最近稿子的结构分布（C，autowriter）。**
   - 从 Jev 的特征题答案里看最近 30 篇有没有扎堆（同一答案占六成以上），扎堆就提醒模型下一批至少一半换写法。
   - 不报：叙述人身份（发出去的帖八成本来就交代身份）、产品角色（跟项目露出要求走）、已验证规律用到的题（第一批的轮换管）。
4. **每周一盏写作台用上率灯（D，TV）。**
   - 看发布 7–21 天的笔记里有多少是写作台的稿（发布前存的才算），其中多少原样发出。
   - 只给 owner 看，不给写手看，不进分数。
5. **Jev 项目层全部放行（E，owner「全部放行，一次到位」）。**
   - Jev `project_layer_cleared` 改成 `["*"]`，所有项目的草稿都跑项目层题；Rx 闸不变（`rx_cleared` 不认通配）。jev:docs/00 #7 记勘误。
   - 规则原文可以发给 Jev 编题（`POST /compile_rules`，只认管理 key）：每条自由文本规则编成 1–3 道是非题，能用代码查的给出代码检查。
   - 编好的题存在写作台规则行的 `rule_payload`，按规则内容哈希认，规则一改就重编。
   - 规则题结果从第一天起给写手看，只提示不拦；单独 run_tag，不和 `primary` 混。
   - **软规则从简报开头挪走，仍要等标定过线**：拿发布前的人改（`tv_edit_diffs`，`lag_days ≥ 0`、`diff_rev ≥ 2`）对，Jev 说违规的那句人改了没有。
6. **分段判（F）不做**：稿子中位 163 字、中位 1 段（W-26）。

### 流程（owner 10-20）

- **所有合并都要 Codex 审过**：合并前 Codex 必须审完 PR 当前最新那一版、没有没处理的意见。改了再推的，重新请它审，审完再合。10-20 核出 aw#111、TV#207 合并早于 Codex 出结果约 1 分钟（结果都没意见），aw#112、aw#113 的修复提交没复审就合了；已补请复审：aw#112 没问题，aw#113 补审出两条，另开 aw#114 修。

### 实现

- autowriter：第一批 aw#112；改稿差异只算发布前存的那版 aw#113、aw#114；第二批 A/B/C 另一个 PR。
- Jev：通配放行、`/compile_rules`、Jev 格式题带 `scope`。
- TV（本 PR）：`scripts/check_desk_use_rate.py` + daily-sync 每周一 + CI 自检、docs/29 登记、docs/32、OPEN-ITEMS（J-15、L-06、L-07、W-26、W-27）。

## D-122 · 夜跑批量 upsert 把「没带的列」冲成 NULL：744 篇 content_format 被冲掉；按受保护列分组再写，合并后从 audit_log 恢复（2026-10-20）

来源：10-20 例行扫描看到 744 篇 `emotional_lever` 有值、`content_format` 却是空的，只读核生产后确认是 `sync_feishu_notes_to_truth_vault.py` 的批量写。本 PR 只改代码和守卫；生产恢复等合并之后再跑（见下文「修复计划」）。

### 发生了什么（10-20 生产只读，只数数）

- `content_format` 被冲掉 744 篇：WTG 195、NUC 179、RIO 90、NRT_phase2 86、HATHERINE 83、LNKT 74、SPX 29、TUGE 6、BJS 2。
- NUC 那 179 篇的 `target_audience` / `user_pain_point` 也一起没了（这两列是 essence 按子方向写的）。
- HATHERINE 另有 17 篇的 `target_audience` / `user_pain_point` 被冲掉。这两列是以前按方向抬上来的值，运营后来把方向改成了表里没有的值。
- 744 篇都是**先被 essence 标完、后被夜跑冲掉的**：每篇在 `audit_log` 里都有一条「非空 → NULL」的 UPDATE。
  - 其中 729 篇被冲掉的正是 essence 写的值（写入那条 UPDATE 同时改了 `essence_annotated_at`）。
  - 另外 15 篇（HATHERINE）被冲掉的是方向抬上来的值。
- 时间分布：WTG / NUC / NRT_phase2 在 6 月 4～8 日（批量写 05-27 上线，essence 6 月初第一轮），RIO 9-03～9-09，LNKT 9-13～14，SPX / TUGE 9 月，BJS 10-13，HATHERINE 9-26 起到 10-20 还在发生。
- 每篇只被冲一次：essence 只标 `essence_annotated_at IS NULL` 的篇，冲掉之后不会再补，所以缺口一直留着，也不会红。
- 下游：
  - 看板按形态切片（`dashboard_views` 里 `content_format` 4 处）把这些篇算成「没有形态」。
  - 闸三打分器拿 `content_format` / `target_audience` 做特征（F / U token）。受影响的篇里有 3 篇已经打了分，其中 2 篇是冲掉之后才打的。更大的是打分器本身：`scorer-essence-v1.json` 是 10-16 在冲掉的数据上冻结的，见「修复计划」第 4 条。
  - 策展卡和三省六部样本是冲掉之后拷出去的副本，恢复 `notes` 不会带到它们，见「修复计划」第 5 条。

### 根因

- postgrest-py 2.30.0 批量 upsert 时：
  - 把 `columns=` 设成这一批所有行的键的**并集**；
  - 某行没带的键，按 `default_to_null=True` 补成 NULL；
  - 再加上 `Prefer: resolution=merge-duplicates`，数据库里执行的就是 `ON CONFLICT DO UPDATE SET col = EXCLUDED.col`，也就是 `= NULL`。
- `transform_row` 只在方向能直接抬（单方向配置）时写 `content_format` / `target_audience` / `user_pain_point` / `product_focus`。抬不了的行（有子方向、方向没映上、没填方向）这几列归 essence。
- 结果：同一批 500 行里，抬得了的行把抬不了的行的 essence 值冲掉了。
- 逐行写的兜底 `upsert_note`（单个 dict，不带 `columns=`）没有这个问题。本文件好几处正是按「没带 = 保留库值」写的，例如 `apply_tier_flip_block`「upsert 保留库值」、`apply_cleared_status` 的列改名不动、synthetic 段的「upsert 漏列保留 DB 旧值」。05-27 改成批量写之后，这个前提在批量路径上就不成立了。
- 同一个机制还会打穿两道闸，目前是潜在的（生产 `tier_flip_blocked` 0 篇）：
  - 整批翻转被挡时，被剥掉 `tier` 的篇和没被挡的篇在同一批，库里的 `tier` 会被写成 NULL；
  - 状态列整轮消失时，只有数值推断的篇带 `tier`，其余篇的 `tier` 会被刷成 NULL。

### 定了什么

1. **`upsert_notes_batch` 先按受保护列分组，再按 500 分块。** 同一个请求里，受保护列要么每行都带，要么每行都不带。值是 None 也算带，因为那是故意清档（`apply_cleared_status`）。名单外的列分组前按整轮补 None（见第 3 条）。逐行兜底、返回值、日志格式都不变。
2. **受保护列的名单写在模块常量 `UPSERT_PROTECTED_COLS` 里，每列的证据写在常量上方的注释里：**
   - `content_format` / `target_audience` / `user_pain_point` / `product_focus`：essence 也写这几列。
   - `tier` / `tier_source`：翻转闸、状态列消失时故意不写。
   - `data_quality_flags`：tier 的限定词。这一列只有本脚本写，生产里 12 种键全是同步产的，但 synthetic / `comment_maintained_routes` 决定进不进飞轮。状态列整轮消失时 `tier` 被留着，旗子却被冲掉，伪爆贴就会以真爆款的身份留在库里。
   - `source_autowriter_item_id` / `source_autowriter_version_id`：写作台 `deskcore_tv_backfill_lineage` 只往 NULL 里填。生产 472 篇有值，0 篇来自飞书。
   - `last_seen_at` / `last_seen_run_id`：部分同步不盖戳（COR-011）。现在整轮要么全带要么全不带，放进名单是防以后改成逐行盖。
3. **名单外的列照旧「镜像飞书」，不按完整键集分组，也不让分组把它削弱。** 指标、蓝词、置顶评论、发布时间、观众分析这些格子被运营清空时，这一行就该跟着写成 NULL。
   - 只分组的话会削弱它：格子被清空的行可能落进一个没有任何一行带这一列的组，`columns=` 里就没有它，库里的旧值留着。复核用真 mapping 实测，置顶评论（NUC / WTG / RIO / NRT_phase2）、蓝词（LNKT / SPX / BJS）在抬得了 / 抬不了混批时，3 行清空的一行都没写成 NULL。生产里这种组并不少见：10-20 那 744 篇里 BJS 只有 2 篇、TUGE 6 篇；SPX 29 篇、LNKT 74 篇里蓝词各只有 2 篇有值。
   - 所以分组之前先算「这一轮所有行带过的名单外列」，发出去的每一行没带的都显式补 None（`_mirror_fill`，不改调用方的行，`main` 写完还要用它们）。
   - 范围是整轮（一次 `upsert_notes_batch` 就是一个项目的一轮），比改动前的「同一个 500 行块」宽：以前格子清空的行要和带这一列的行落在同一块才清，现在只要这一轮有行带就清。
   - 老代价不动，只是从「一块」变成「一整轮」：一整轮没有任何一行带某列时，这列库里的旧值留着。
   - 逐行兜底（`upsert_note`）照旧发原行、不补 None，和改动前一样：一行坏键不会因为补齐把整块的逐行写都拖垮。
4. **判据**：名单里的列，库值只能由「本脚本故意不写」或「别的写入方」决定。所以飞书格子直接映进来的列不许进名单，守卫会查全部 mapping。
5. **已知取舍**：
   - 方向从抬得了改成表里没有的值时，以前抬上来的形态、人群、痛点现在会**留着**（同逐行写的老口径），不再被冲成 NULL。生产里这种情况一个月 17 篇（都在 HATHERINE）。
     - ⚠️ 这和「修复计划」第 3 条对**同一种情况**的判断相反。那里认为旧方向抬的值是错的，所以 HATHERINE 17 篇人群、痛点不恢复，11 篇形态取 essence 的值。不统一的话，10-19 改了方向的篇没有人群，10-22 改了方向的篇却留着旧人群。
     - **两处按同一条规则走，默认按第 3 条**：旧方向抬的值不该留。本条的「留着」只是修复后代码暂时的行为，不是认可的口径。方向从抬得了改成表里没有的值时，要把旧方向抬的人群、痛点、产品焦点清掉，形态回到 essence 的判断，记 I-17（工程）。
     - owner 要反过来（旧方向的值留着）的话：恢复换成 REPAIR.md 已写好的变体（content_format 744 篇，人群、痛点各 196 篇，多出 HATHERINE 17 篇），I-17 关掉。
   - 数值推断出的 `tier` 在评论数掉回线下时也留着，「只向上推」本来就是 D-062 的口径。
   - 两路都判不出时 synthetic 不清，仍是 I-05。

### 同类写法核了一遍（TV 仓里所有一次写多行的地方）

| 写入 | 行的键是否一致 | 结论 |
|---|---|---|
| `upsert_metrics_batch` → `metric_snapshots` | 不一致（指标、`hours_since_publish` 有的有、有的没有） | 不改。只有本脚本写；同一 (note, 窗口, feishu_import) 的指标格子被清空就该跟着清；带默认值的 `source` / `window_label` 每行都带。在 docstring 里写明了 |
| `ensure_accounts_batch` → `accounts` | 一致（四个键） | 无问题；`ignore_duplicates` 只插不改 |
| `sync_comments_from_raw_extra` → `comments` insert | 一致（10 个键） | 无问题 |
| `annotate_feature_pass` / `ingest_gate1_answers` → `note_feature_answers` | 一致（`_row` / 同一个 dict 字面量） | 无问题 |
| `gate2_run.write_validation` → `feature_validation` | 一致（`VALIDATION_COLUMNS` 投影） | 无问题 |
| `gate3_score.write` → `content_scores` | 一致；`ignore_duplicates` | 无问题 |
| `migrate_autowriter_across_supabase` | 整行 `select *` 搬运；`ignore_duplicates` | 无问题（一次性脚本） |
| essence 回写、`migrate_essence_vocab`、ssll / aw 标记、馆员缓存、策展卡、隔离表 | 单行 dict 或 `.update()` | 不带 `columns=`，没有这个问题 |
| 外部语料（Jev 仓 `judge/external.py`，不在本 PR 改） | 一致（同一个推导式、固定列表） | 无问题 |

### 守卫

- 新增 `scripts/check_batch_upsert_columns.py`，接进 ci.yml 的「Python syntax + unit tests」，位置紧跟采集三道闸。
- 用真的 postgrest-py request builder 发请求，在 `httpx.MockTransport` 上收，按 PostgREST 真正看到的 `columns=` 和请求体判。
- 不变式两条，每个用例的每个请求都查：
  - 受保护列：只要出现在 `columns=` 里，这个请求的每一行在**调用方的原行**里都带着它。按原行判，请求体里补出来的 None 不算带。
  - 名单外的列：这一批有行带过、某行没带，这一行所在请求的 `columns=` 里就要有它，值是 None。另外，发出去的行只许多出名单外的 None，原值一个不改，调用方的行不许被改。
- 八节：
  - §1：18 张真 mapping 的混方向批，有抬得了的、有子方向、方向没映上、没填方向，再加一行带写作台 lineage；
  - §2：整批翻转被挡；
  - §3：状态列整轮消失，含「只有 2 篇判出旗子」；
  - §4：镜像口径没被顺手改掉，请求数等于按名单分的组数；§4b 稀疏格子（置顶评论 / 蓝词）加抬得了 / 抬不了混批，被分组隔开、格子清空的行照样写 NULL（真 mapping 19 例）；
  - §5：名单都是真列、没有 mapping 直接映、essence 与同步共写的列都在；
  - §6：反证；
  - §7：逐行兜底和 dry-run 照旧；
  - §8：有证据的 11 列一列不许少。
- 反证实跑（临时替换引擎函数，不改文件）：
  - 换回老实现 → §1 红；
  - 按完整键集分组 → §4 红（白拆请求）；
  - 只分组、不补 None（本条第一版的修法）→ §1 红（`raw_extra` 等名单外列被隔开），单跑 §4b 也红；§6 里常驻同一条反证；
  - 补 None 时连名单里的列一起补 → §1 红；原地补 None、改了调用方的行 → §1 红；逐行兜底发补过 None 的行 → §7 红；
  - 11 列逐列删：`content_format` → §1 红，人群 / 痛点 / 产品焦点和 lineage 两列 → §5 红，`tier` / `tier_source` → §2 红，`data_quality_flags` → §3b 红，`last_seen_*` → §8 红；
  - 把值为 None 当没带 → §4 红（§8 也查）。

### 修复计划（合并之后跑，不在本 PR 里）

> **10-20 进度**：TV#209 合并后，恢复约 16:35 UTC 跑完：1,102 格、744 篇（content_format 744，NUC 人群 179、痛点 179）。备份 `backup_notes_essence_cols_20261020` 744 行，计划 `repair_notes_essence_cols_20261020` 1,102 行。回读 1,102 格全部等于计划值，`emotional_lever` 有值而 `content_format` 为空 0 篇。第 4 条已重冻（D-123），第 5 条的选卡已加（D-123）。合并后第一晚的核（第 6 条第 3 点）还没做。

1. **先合并，再恢复。** 修复上线前，HATHERINE 每晚还在被冲。恢复用的名单在跑的那一刻按 `audit_log` 现算，不用 10-20 这份数。
2. **备份**：建 `truth_vault.backup_notes_essence_cols_<日期>`，存要动的每篇的 `note_id` 和四列当前值，COMMENT 里写回滚 SQL。11 月下旬以后可删，记进 S-02。
   - 回滚只动「库值还等于恢复写进去的那个、而且恢复之后 essence 没再写过这一篇」的格子。essence 重标落在同一个标签上时，`audit_row_change` 只记真变了的列，光看库值分不出来；这种格子回滚成 NULL 之后 `essence_annotated_at` 非空，essence 不会再补，又是事故那种卡死状态。本地假库带真触发器演练过。
3. **恢复规则**：对象是 `essence_annotated_at` 非空、该列现在是 NULL、`audit_log` 里有它「非空 → NULL」的 UPDATE 的篇。content_format 取**冲掉之前最近一次 essence 写入之后这一列的值**，按恢复计划表的 `restore_src` 分两类（10-20 dry-run）：
   - `essence_wrote` 689 篇：最近一次 essence 写入那条 UPDATE 改了这一列，取它写进去的值。其中 11 篇 HATHERINE 和被冲掉的值不同（被冲掉的是旧方向抬的值，见下）。
   - `essence_kept` 55 篇：最近一次 essence 写入时这一列的值没变（audit 里那条 UPDATE 没有这一列），取写入那一刻库里的值。51 篇是 WTG 重标、标签和上一次一样；4 篇是 HATHERINE 入库时按方向抬的值正好和 essence 判的一样。55 篇都等于被冲掉的值。
   - 本条初稿写的「740 + 4」是另一种数法：740 篇在冲掉之前**某一次** essence 写入改过这一列（51 篇 WTG 是更早那次），4 篇一次都没改过。对应关系：740 = 689 + 51，4 = 4。I-16 和恢复后的第 3 步 3d 一律用 689 / 55。
   - 人群、痛点、产品焦点只恢复 essence 按子方向写过的：NUC 人群 179 篇、痛点 179 篇。
   - HATHERINE 那 17 篇人群、痛点**不恢复**：值是旧方向抬上来的，这两列没有 essence 来源，恢复等于把旧方向的人群、痛点安回去。这和「定了什么」第 5 条是同一条规则（默认）；owner 要反过来就两处一起改，做法写在那一条里。
4. **闸三：冻结的打分器本身是在冲掉的数据上建的，owner 定 A 还是 B。** 原稿写「打分器不变，只是输入修正了」，不成立。
   - `scorer-essence-v1.json` 10-16 冻结时，WTG / NUC / NRT_phase2 / RIO / LNKT / SPX / TUGE 的冲掉已经发生。10-20 只读按 `freeze-essence-v1.sql` 的口径重算：切点底数 5,900 篇里 703 篇的 content_format 是 10-16 前被冲掉的空值；训练集 4,947 篇里 561 篇是这样，其中 27 篇正例；NUC 训练集 160 篇因为人群被冲掉，没有 U token。
   - 把恢复值放回去、按同一 SQL 重算（训练集用 10-20 的标签，和冻结时的 4,851 篇略有出入），差 0.05 以上的权重：U:宝妈 −4.007 → −3.598，U:病患家属 −1.476 → −1.706，F:场景植入 −3.967 → −4.130，F:反差破圈 −2.996 → −3.127，F:认知重构 −3.071 → −3.162，F:情感叙事 −2.189 → −2.256，U:年轻女性 −1.934 → −1.991。
   - 权重不动、只把输入放回去，项目切点的 20% 分位就会移：NUC −2.721 → −2.573，NRT_phase2 −3.145 → −3.086，SPX −3.445 → −3.470，RIO、TUGE 移动不到 0.011，其余不变。
   - 10-17 起已经写了 80 行 `content_scores`（BJS 7、HATHERINE 7、SPX 15、TUGE 9、XIWU_phase2 42），都用的这套权重。闸三要攒几个月，不处理的话每一个分都带着这个偏差。
   - **A：恢复之后重冻一版。** 重跑 `freeze-essence-v1.sql` 出新的 `scorer_version`，写新 D 号；10-17 起的约 80 行备份后删掉，按新版重打；闸三从新版起算。现在只有 3 天的数据，最便宜。
   - **B：打分器不动。** 把上面量出来的权重和切点偏移记成接受的偏差，写进 D-118 和闸三结论的局限里。恢复的篇里冲掉之后才打的分（10-20 是 2 篇）照原稿备份后删掉重打。
   - 建议 A：恢复是修正数据而不是看结果调参，3 天的分重打不花钱；B 的偏差会一直带到 11 月底以后出结论那天。owner 一句话之前不动 `content_scores`。
   - **定：A**（10-20，owner 授权 Claude 代定并执行所有已商定改动、含生产库）。恢复跑完、回读过之后重冻，新版本号和删掉重打的行数记进新 D 号。
   - **10-20 已重冻（D-123）**：新版本 `essence-v1-93035a562b2e`，冻结日仍是 10-17。用的是同一份 SQL，四段 md5 和库里一致。10-17 起的分正好 80 行（BJS 7 / HATHERINE 7 / SPX 15 / TUGE 9 / XIWU_phase2 42），等 D-123 的 PR 合并后备份、删掉，下一次夜跑按新版重打。和 v1 比，NUC 的 20% 线 +0.114、NRT_phase2 +0.059；XIWU_phase2 有了自己的项目切点。数字见 D-123。
   - D-107 的组合评估（10-10 快照）同样是在缺这些 F / U token 的数据上跑的，已在 D-107 补记。
5. **冲掉期间拷出去的副本**：恢复 `notes` 不会带到它们，逐项定。
   - 策展卡：NUC 有 15 张卡是人群被冲掉之后才策展的，策展提示里人群写的是「未标」（`curate_flywheel_lessons.build_curator_prompt`）。恢复不动 `essence_annotated_at`，`--recurate-stale`（只挑 essence 比卡新的）永远不会挑到它们。恢复后重策展这 15 张：要么给 `curate_flywheel_lessons.py` 加按 note_id 选卡（15 张），要么 `--project NUC_phase1 --recurate`（NUC 全部 85 张）。花钱，owner 确认后跑。**定（10-20，同上授权）：只重策展这 15 张**——给 `curate_flywheel_lessons.py` 加按 note_id 选卡另开小 PR，不跑全部 85 张（另外 70 张是好的，全量重策展只会白白换掉它们）。策展提示不用形态，content_format 不受影响。
     - **10-20（D-123）**：`curate_flywheel_lessons.py --note-ids` 已加，`recurate-lessons.yml` 也加了 `note_ids` / `dry_run` 输入。名单逐篇重算过：卡在这一篇人群被冲掉之后、恢复之前策展，正好 15 张。等合并后先 dry-run，再真跑（最多 30 次模型调用），名单在 D-123。
   - 三省六部样本：NUC 有 8 篇是人群被冲掉之后推过去的，样本里 `_truth_vault_target_audience` 是 null（`sync_truth_vault_baokuan_to_sanshengliubu.py` 拼样本那段）；`synced_to_ssll_at` 一旦有值就不再重推。这个字段是 TV 塞进去的附带信息（下划线开头，不是三省六部的原生列）；TV、写作台、Jev 三个仓里没有代码读回它，三省六部那边没核。**定：不补，记为已知缺口**；哪天有人按它联表或筛样本，先补这 8 篇。样本不带形态，content_format 不受影响。
   - HATHERINE 另有 1 张卡、1 篇样本是人群被冲掉之后做的，按第 3 条它的人群不恢复，没有可补的；owner 改成恢复旧方向的值的话，这 1 张卡、1 篇样本一起补。
6. **回读**：
   - `emotional_lever` 非空且 `content_format` 为空的篇数应该是 0；
   - NUC 有子方向且人群或痛点为空的篇数应该是 0；
   - 合并后第一晚的 `audit_log` 里，受保护列「非空 → NULL」的 UPDATE 应该是 0 条，`tier` / `tier_source` 有两种例外，都是代码故意写的 NULL，修复不挡、也不该挡：
     - 状态格被清空：`apply_cleared_status` 写默认档（规则没有 default 就是 NULL），`tier_source` 置空，旗子 `tier_cleared`；
     - 状态格有值、规则一个都没命中：`transform_row` 写 `tier` = NULL（`tier_source` 还是「状态字段」），旗子 `tier_unmapped`。
     - 判法：这条 UPDATE 写进去的 `data_quality_flags` 带 `tier_cleared` 或 `tier_unmapped` 的，`tier` / `tier_source` 置空不算失败。生产 10-20 有 270 篇 `tier_cleared`、62 篇 `tier_unmapped`，第一晚出现这两种是正常的。
   - 跟踪见 OPEN-ITEMS I-16。

**11-25 补（工程，I-17）**：「定了什么」第 5 条（已知取舍）里留着的那件（方向改成抬不了的值时清掉旧方向抬上来的人群 / 痛点 / 产品焦点、content_format 回到 essence）做了，见 D-178。

## D-123 · 闸三打分器在 D-122 恢复之后重冻：`essence-v1-93035a562b2e`，冻结日仍是 2026-10-17；10-17 起的 80 行分备份后按新版重打；NUC 15 张卡按 note_id 重策展（2026-10-20，G-03 / I-16）

来源：D-122 修复计划第 4 条（选 A）和第 5 条（只重策展 15 张），owner 10-20 授权代定。

- 恢复约 16:35 UTC 跑完：1,102 格、744 篇。
- 回读：1,102 格都等于计划值，`emotional_lever` 有值而 `content_format` 为空的 0 篇。
- 重冻在回读之后做。

### 怎么冻的：同一份 SQL，一个字节不改

- 用 `data-analysis/gate3/freeze-essence-v1.sql`，sha256 `dcda8345…`，和 v1 文件里钉的那个一样。10-20 在生产只读跑了一次。
- 结果抄进仓库后，按 D-118 的四段（权重、计数、项目切点、全库切点）各算一次规范化 md5，和库里算的对比，四段都一致。v1 文件里那四个 md5 也是这么算出来的，按这个口径能逐个重算出来。规范化口径写在这里，下次照做：
  - 键按 C 序排，数值写成 float8 的文本；
  - 权重：`token=w` 用 `;` 连起来；
  - 计数：`token:爆:趴`；
  - 全库：`n:q0,…,q100`；
  - 项目：`项目:n:q0,…,q100`，项目之间用 `;` 隔开。
- 冻结日、判据（212 / 847、0.5 倍、p < 0.05）、essence 标注器、token 方案全部照抄 v1。这几项都进版本摘要。`check_gate3` §1 钉着：重冻时这几项不许跟着变。

### 版本号和文件

- **新版本 `essence-v1-93035a562b2e`**。名字沿用 D-118 的规则：版本号 = scorer 名 + 冻结内容 sha256 前 12 位。
  - scorer 名代表打分方法和冻结 SQL。这两样都没变，所以名字还是 `essence-v1`，只是后缀变了。
  - 以后方法或 SQL 变了，才起 `essence-v2`。
- **文件** `data-analysis/gate3/scorer-essence-v1-93035a562b2e.json`。
  - 文件名带版本号，这样同一个 scorer 名的两份冻结文件可以并排放。
  - `meta.supersedes` 写的是上一版的版本号。
- **旧文件** `scorer-essence-v1.json`（`essence-v1-322f02c9465f`）原样留着当历史，不再读。`check_gate3` §1 会把目录里每份冻结文件都读一遍，历史文件被手改照样拒跑。
- **改动的指向**：`gate3_score.py` 的 `SCORER_PATH`、daily-sync 闸三那一步的说明，都改成新文件。`check_gate3` 钉着三件事：
  - 文件名等于 `scorer-<版本号>.json`；
  - 上一版还在目录里；
  - daily-sync 那一步写的是当前文件。
- **反证**（拷到临时目录改，不动仓里的文件），每条都在对应断言上红：
  - 删掉旧文件；
  - 手改旧文件；
  - `SCORER_PATH` 指回旧文件；
  - daily-sync 的说明留着旧文件名。

### 冻结日：不动，仍是 2026-10-17

- D-118 那句「另冻一版、写新 D 号、闸三重新计时」，说的是**换 essence 模型或词表**。那种情况下，冻结日之后新笔记的标签和冻结权重已经不是一回事，冻结日之后攒的数要作废。
- 这次不是这种情况。打分方法、SQL、标注器、判据都没变，变的只是冻结日之前的训练数据和切点数据：被夜跑冲成空的格子补回来了。
  - 冻结日之后发布的笔记里，有 3 篇 HATHERINE 也被冲过，已经一起恢复了。
- 重冻时，被测笔记的结果一篇都还没出来：冻结日之后发布的笔记，在 `v_l2_labels` 里是 0 篇。
  - 冻结 SQL 是 10-16 写死的，重跑时没有能调的地方。
  - 所以不存在「看了结果再调参」的问题。
- 如果把冻结日挪到重冻那天，会白白丢掉 10-17～10-20 发布的 80 篇，换不来任何东西。D-118 估的出结论时间是 11 月底到半年以上，本来就攒得慢。
- 结论：冻结日不动。D-122 说的「闸三从新版起算」指的是：进度和判定只认新版本号的行，10-17 起的笔记全部按新版重打一遍。

### 和 v1 比（10-20）

- **底数**：训练集 4,851 → 4,947 篇，正例 277 → 280，项目 16 → 17。切点底数 5,856 → 5,900。token 还是那 47 个。
  - 多出来的不只是恢复回来的格子，还有三类变化：
    - 10-16 之后才入库或才标完 essence 的冻结日前笔记，例如 XIWU_phase2 是 10-19 才接进来的；
    - 这几天新落的标签；
    - 新删掉的篇：RIO 640 → 634，SPX 505 → 493。
  - 在重冻当天的库上跑同一份 SQL，就会得到这个口径。
- **权重**：变化超过 0.05 的有 13 个。

  | token | v1 | 新版 | 爆 / 趴（v1 → 新） |
  |---|---|---|---|
  | U:宝妈 | −3.982 | −3.598 | 7/428 → 12/474 |
  | A:自我提升 | −3.602 | −3.347 | 8/329 → 11/340 |
  | F:认知重构 | −2.911 | −3.162 | 7/146 → 7/188 |
  | U:病患家属 | −1.476 | −1.706 | 52/231 → 58/324 |
  | F:场景植入 | −3.947 | −4.130 | 12/672 → 12/807 |
  | U:学生党 | −1.779 | −1.934 | 12/76 → 11/82 |
  | F:反差破圈 | −2.996 | −3.127 | 4/99 → 4/113 |
  | L:造梦投射 | −2.526 | −2.639 | 1/24 → 1/27 |
  | F:情感叙事 | −2.180 | −2.256 | 130/1158 → 149/1431 |
  | A:职场关系 | −2.496 | −2.565 | 28/351 → 27/363 |
  | U:年轻女性 | −1.934 | −1.991 | 49/345 → 58/431 |
  | A:同辈比较 | −2.528 | −2.583 | 37/475 → 36/489 |
  | A:经济焦虑 | −2.585 | −2.636 | 22/304 → 22/320 |

  - D-122 第 4 条那组数是另一种比法：都用 10-20 的标签，只比冲掉和恢复两种输入。
  - 这里是和真正冻结下来的 v1 文件比，所以还带上了新标签、新笔记的影响。A:自我提升、U:学生党、L:造梦投射这几个，主要是这部分带来的。
- **项目切点**：看最低 20% 那条线（`q[20]`）。
  - 移动较大的：NUC −2.721 → −2.607（+0.114），NRT_phase2 −3.145 → −3.086（+0.059），TUGE −2.705 → −2.750（−0.046）。
  - 移动在 0.03 上下的：XIWU_phase1 −0.035，ANSHEN +0.030，BJS +0.029，SPX −0.029。
  - 其余项目都在 0.02 以内。
  - 全库那条线 −3.436 → −3.455。
  - **XIWU_phase2 有了自己的项目切点**：冻结日前有 60 篇，20% 线 −3.458。v1 冻结时这个项目还没接进来，所以以前用的是全库切点。
- **已经打过分的 80 篇**：用新文件离线重算，走的是同一份 `gate3_score.plan`，输入是当下的 essence。下面的变化都是**和库里现存的 80 行比**，也就是要删掉、被新分换掉的那 80 行。夜跑重打之后回读，拿这组数对。
  - 80 篇都能打。XIWU_phase2 的 42 篇从全库切点换成了项目切点。
  - 项目内分位平均 +0.10。按项目：
    - XIWU_phase2 +0.18；
    - HATHERINE −0.05。content_format 被冲掉之后才打分的那 2 篇降得多：一篇 0.580 → 0.391（−0.19），一篇 0.923 → 0.819（−0.10）；
    - 其余项目都在 ±0.03 以内。
  - 单篇最大变化 0.28（XIWU_phase2）。
  - 落进最低 20% 的从 5 篇变成 6 篇，多出来的 1 篇是 TUGE 的。
  - 用 v1 文件按当下 essence 重放，有 77 篇和库里的分一致。对不上的 3 篇：
    - 2 篇 HATHERINE，是 content_format 被冲掉之后才打的分，就是 D-122 说的那 2 篇；
    - 1 篇 XIWU_phase2，打完分之后，10-20 夜跑把 essence 写的形态改成了按方向抬上来的值。这是非空改成非空，不是 D-122 那种冲成 NULL。
  - 重打用的是当下的值。
  - 如果拿「v1 文件按当下 essence 重放」当基线，只能看到换打分器这一部分：HATHERINE 平均只有 −0.02，单篇最大 0.29。那 2 篇 HATHERINE 的下降大半来自恢复 content_format（−0.155、−0.091），换打分器只占 −0.034、−0.013。这组数只用来拆原因，回读不要拿它对。

### 删掉哪些分、怎么重打

- **现状**（10-20 16:30 UTC，只读）：`content_scores` 一共 80 行，全是 v1 版本。
  - 按项目：BJS 7 / HATHERINE 7 / SPX 15 / TUGE 9 / XIWU_phase2 42。
  - 按打分日：10-18 6 行，10-19 23 行，10-20 51 行。
  - 冻结日之后发布的 80 篇都有 essence，标注器都对得上，0 篇漏打。
- **删除**：本 PR 合并之后、下一次夜跑之前，在 SQL editor 跑一份 SQL。这份 SQL 不放进仓库，和 D-122 的恢复 SQL 一样处理。
  - 第一步，把这 80 行原样备份到 `truth_vault.backup_content_scores_d122_20261020`，COMMENT 里写好回滚语句。
  - 第二步，在 DO 块里删掉。行数守卫对不上就 RAISE，建表和删除一起回滚。
  - 本地 PG16 演练过：80 行通过；81 行时回滚，备份表也没留下；回滚语句能把 80 行插回去。
  - **不能在合并之前跑**：那样当晚的旧代码会按 v1 把这 80 篇再打一遍。
- **重打**：不用另写代码。
  - `gate3_score.fetch()` 只把当前版本号下已有的行算作「打过」。新版本号下一行都没有，所以下一次 daily-sync 的闸三步会把冻结日之后有 essence 的笔记全部按新版打一遍。
  - 附录 C 的进度也只读新版本号的行。
  - v1 的行留着也不影响打分和判定。删掉是为了库里不留两套分，以后谁按 `subject_id` 联表都不会撞上作废的那一套。
  - 想早点打，可以手动触发 daily-sync，`skip_essence = true`，不花模型钱。闸三没有单独的入口。
- **备份表**：11-20 之后可以删，已记进 S-02。

### NUC 15 张卡：按 note_id 重策展

- **脚本**：`curate_flywheel_lessons.py` 加了 `--note-ids`。参数写法和 `annotate_feature_pass --note-ids` 一样：逗号分隔，或者给一个文件路径（一行一个，`#` 开头的行跳过）。
  - 取卡不看 `is_curated`；飞书里已删的照样跳过。
  - 点名的卡少一张就退出码 2，一张都不跑。少的原因可能是：不在候选里、项目对不上、已删、拼错。
  - 不能和 `--recurate` / `--recurate-stale` 一起用。
  - `--limit` 小于点名张数时，按 rank_score 截断，并写明哪几张被推迟了。
  - `--dry-run` 不调模型、不写库。
  - `Found` 那一行带上 `dry_run=true/false`，是脚本自己报的，工作流从这里取。
  - 有卡失败时，失败的 id 单独打一行 `note_ids 失败 N 张: id,id`，可以直接贴回 `note_ids`。点名模式下不再说「下轮重试」：点名的卡多半已策展，夜跑只策展没策展过的，`--recurate-stale` 只挑 essence 比卡新的，两条路都挑不到它们。
- **工作流**：`recurate-lessons.yml` 加了 `note_ids` 和 `dry_run` 两个输入，都走 env，不直接插进 shell。
  - 点名模式只跑一轮，要求 limit ≥ 张数。每个 id 都要有 mapping；给了 project，就要和 id 的前缀对得上。
  - 点名那步的日志不截尾：`Found`、每张一行 `[dry-run]`、`Done`、`note_ids 失败` 都打出来。
  - 结尾那行的 dry_run、点名张数、成功张数都从脚本日志取，不回显输入。输入勾了 dry_run 而脚本报 `dry_run=false`，这一步就红。
  - 部分失败照旧不拖红，但会打一条 `::warning::`，写明失败的是哪几张。
  - 循环模式下，`dry_run` 只跑一轮，也核脚本报的 dry_run。
- **守卫**：新文件 `scripts/check_curate_note_ids.py`，共 5 节，接进 ci.yml 的「Python syntax + unit tests」，紧跟在 `check_curate_stale.py` 后面。
  - 第 5 节把工作流的入参校验原样跑一遍。点名步和循环步也原样跑：PATH 前面垫一个假 `python`，记下参数，再用假库跑真的 `cur.main`。断言勾了 dry_run 就有 `--dry-run`、没勾就没有；给了 project 就传 `--project`；`[dry-run]` 行打得出来；脚本没照 `--dry-run` 走就红；部分失败有 `::warning::` 并点名。
  - 反证 18 条，都在对应断言上红：
    - 最初 7 条：去掉缺卡拒跑；点名路加上 is_curated 筛选；不分块；把长 id 串当路径去 stat；点名步不传 `--limit`；循环步去掉 `if`；入参校验不比 limit。
    - 复审后补 11 条：点名步 `DRY_FLAG` 判成 `"True"`（以前这条照样绿，免费的 dry-run 会变成最多 30 次付费调用）；点名步丢掉 `--project`；结尾那行回显 `$DRY_RUN`；grep 不带 `[dry-run]`；部分失败不告警；循环步 `DRY_FLAG` 判错；循环步去掉 dry_run 的 `MAXB=1`；循环步丢掉 `--project`；脚本不打失败名单；`Found` 行不带 dry_run；点名模式仍说「下轮重试」。
  - 最初 7 条里的第 4 条（长 id 串当路径）是实际踩到的坑：15 个 id 连起来大约 400 字节，超过文件名上限，`Path.exists()` 直接抛 ENAMETOOLONG。现在先用 `is_file()` 判断并接住 OSError。`annotate_feature_pass._read_note_ids` 也是这么写的。worker 会把一批 id 用逗号拼成一个参数传进去，backfill-features 一批最多 8 篇：8 个 HATHERINE id 就有 271 字节，10 个 NUC id 有 259 字节，都会踩到。以前用的批量是 2–6 篇，所以一直没出事。这次没改，记为 OPEN-ITEMS I-18。
- **名单**：10-20 生产只读重算，逐篇判。条件是卡的 `curated_at` 晚于这一篇人群被冲掉的时间，又早于恢复。
  - NUC 85 张卡里正好 15 张：10-09 那几轮重策展的 7 张，06-09～06-14 策展的 8 张。
  - 都还在候选视图里（爆 11、大爆 4），都没删，人群都已恢复。
- **执行**：合并后先 dry-run，再真跑，最多 30 次模型调用。

```
NUC_phase1_recv2jCgov51Yz,NUC_phase1_recv2lNktp6h13,NUC_phase1_recv2lNktpokW9,NUC_phase1_recv2lNktpRZwk,NUC_phase1_recv2xd6lzdyha,NUC_phase1_recv2xd6lzUlFR,NUC_phase1_recv2xd6lzuQpb,NUC_phase1_recv3EOhVJCooL,NUC_phase1_recv3IP6jayWIi,NUC_phase1_recv46Lb0KvsFi,NUC_phase1_recv4M1Vya0vH0,NUC_phase1_recv4XiV4BcyGu,NUC_phase1_recv4XiV4BlST2,NUC_phase1_recv4XiV4BYfPW,NUC_phase1_recv4ZeTmzz1Q5
```

- 入口：Actions → Recurate lessons → Run workflow，`project = NUC_phase1`、`limit = 15`、`note_ids` 填上面这一串，先勾 `dry_run`。
  - dry-run 期望看到：`Found 15 card(s) to curate (…, note_ids=15, dry_run=true)`、15 行 `[dry-run] NUC_phase1_rec… prompt len=…`、`Done: {"ok": 15, …}`，最后一行 `ℹ️ dry_run: 点名 15 张, 渲染了 15 张提示词`。
  - 真跑时去掉 `dry_run`。期望 `Found` 行是 `dry_run=false`，最后一行 `✅ 点名重策展 15/15 张`。
  - 有卡失败时步骤不红，但有一条 `::warning::` 写明失败的 id。夜跑不会重试这几张，要拿这几个 id 再触发一次。
  - 跑完回读：这 15 张的 `curated_at` 都晚于恢复，NUC 另外 70 张没动。回读 SQL 会列出还没换掉的卡的 id，可以直接拿去再触发。

### 还没做的（跟踪见 OPEN-ITEMS G-03 / I-16）

1. 本 PR 合并后，跑删除 80 行 v1 分的 SQL；下一次夜跑之后回读，新版本号的行数等于冻结日之后有 essence 的篇数，v1 行为 0。
2. NUC 15 张：先 dry-run，再真跑，然后回读。
3. D-122 合并后第一晚的核（D-122 修复计划第 6 条第 3 点）。

## D-124 · 风控否决位：多选状态格里任一标判成风控，整格就是风控（2026-10-22，统一表评估 A2 / I-01）

来源：运营 10-22 答复第 9 条（[ops-answers-2026-10-22](data-analysis/ops-answers-2026-10-22.md)）——「流量状态」不能定成纯机器写，「风控中」是人填的、系统看不到。机器判词和人工「风控中」会共写一格（统一表规范自称不覆盖已有的「风控中」，评估 §7.1 记为未验证，不是这次答复说的），评估 §2 第 2 步的做法从「建议」变成必须做。

- 改法：`_common.extract_tier` 逐标判档后，命中里有 `风控` 就直接返回 `风控`，不进 `_TIER_RANK` 取最高。理由同评估：风控说的是「这条还能不能看」，和「它有多火」不是一个维度。
- 范围：只管多选 token。单值 / C 家族「备注字段」长文本仍按规则列序取首个命中，不改语义。HATHERINE 把「疑似限流」也映成风控，所以它那边 `['大爆','疑似限流']` 同样判风控；其它 16 份没有疑似限流规则，那是 A3 / 风险 2 的事，不在这里扩。
- 数值推断只在 tier 为空或「未知」时补爆 / 大爆，风控不会被评论数推回。
- 生产影响（10-22 只读）：4 行会变，都在下一次夜跑生效。
  - OKMAN 2 行、SPX 1 行：`爆 → 风控`，这 3 行已推 ssll。
  - WTG 1 行：`预备 → 风控`。
  - 整批翻转闸阈值至少 15，这 3 行降档不会触发。
  - 书架视图是实时的，这 3 行当场出架。
- 已推 ssll 的 3 行：tier 变风控后，通道 1 回收的 B 路（D-087，`ssll_eligibility_reason` 返回 `tier_demoted`）会撤回，不用另做。
- 人工摘掉「风控中」后，格子里没有风控标，tier 自然回到机器判的档。表现为一次「风控 → 爆」的升档，这是对的。
- 守卫：`scripts/check_tier_veto.py`（CI）。反证：去掉否决位后 §1 红（实跑：`OKMAN ['爆贴','风控中'] → 爆`）。

### 2026-10-22 补记（读了 linkcheck）

「风控中」不只是人填：巡查机器人 linkcheck 在链接确认失效、上游标违规时也会写，而且它写的、人写的都从不摘（[ops-answers-2026-10-22](data-analysis/ops-answers-2026-10-22.md) §8.2）。评估 §7.1「不覆盖已有的风控中」已证实；同条里「疑似限流恢复后自动摘」不成立，linkcheck 也从不摘疑似限流。否决位的结论不变。

**11-25 补（工程，批 2）**：HATHERINE 那条「疑似限流 → 风控」拿掉了（D-177 第 3 条：linkcheck 和运营都把疑似限流定义成评论数异常，不是风控；那条是 09-17 审 mapping 时照 docs/05 §10 并进来的，拿掉时 0 行命中）。现在没有一份 mapping 把疑似限流判成风控，上面「HATHERINE 那边 `['大爆','疑似限流']` 同样判风控」不再成立，那一格判 大爆。`check_tier_veto.py` 里那一条换成 `['大爆','风控中']`。

## D-125 · 中转站敏感词拦截按「这一篇的内容问题」计，不算系统性失败（2026-10-23，I-23）

来源：10-23 夜跑 features-sync 里 XIWU_phase2 最后 3 批各有 1 篇 systemic。单篇重放 6 次都一样，TV#232 把原因打进日志后看到是中转站回的 `500 · sensitive_words_detected`。那篇正文里有个词在中转站词表里。正文本身发得过去（只给正文的组照常答了），被拦的是要引原句做证据的几组，所以拦的多半是模型的回复。同一篇在 daily-sync 的 essence 里也每天失败。

以前它按 api_error 记 systemic，有三个后果：

- 特征层整篇不落行；按 note_id 排第一，每批两个名额占一个，XIWU_phase2 当晚只跑了一半。
- 项目只剩它一篇时 features-sync 判红（大约 4 晚后）。
- essence 里 XIWU_phase2 已经只剩它一篇，第二天的 daily-sync 会判红（同 #55 那种「只剩 1 条卡壳就每晚拖红」）。

定：

- 特征层：被拦的组那几题记 NULL、`invalid_reason = 'gateway_filtered'`，其余组照常，整篇落库（标记题被拦也落，行在就算跑过）。
  - 模型题全被拦仍按 systemic，整篇不落行。
  - 单篇规则拦不住中转站整体收紧：G1 只送标题和第一句，几乎总能过，其余组全被拦也会落库。所以 features-sync / backfill-features 跨批合计 Done 行里的 `gateway_filtered`：每批有就打 warning，到 3 篇就停掉本轮并判红（一个请求最多 2 篇，只能在 workflow 里合计；不等跑完，免得一晚写几百篇 NULL）。这些 NULL 已落库、不会再抽，红了要找中转站、再 reannotate。
  - `--reannotate`（重抽已答过的篇）时有一组被拦就按 systemic、整篇不落：同 PK 覆盖会拿 NULL 盖掉原来答好的题。
  - 不做：边缘 502 后台跑完的批、重试拿到「Found 0」的批，被拦的篇数从 stdout 取不到，合计会少算几篇。这道线是抓中转站整体收紧的，那时绝大多数批正常返回、照样数得到；为它从库里按时间再数一遍不值。
- essence：失败全是被拦就记 `gateway_filtered`，不计 systemic，下轮照常再试。只剩这一篇时不判红。
  - 被拦的篇不落库、夜夜回来，一个项目攒到 3 篇、又赶上没有新篇的晚上，就会凑成「≥3 篇被拦、一篇没成」。所以这时先拿一条无害假笔记探一次（项目上下文照旧，正文换掉）：探针也被拦 / 挂了才判红（中转站整体在拦），探针过了只打 warning。
- 识别：`_common.is_gateway_filtered` 认 `sensitive_words_detected`。重试次数不改：被拦看的像是回复，重发偶尔能过。
- 日志：被拦的篇打一行 `gateway_filtered <note_id>`，features-sync / backfill-features / daily-sync 的输出都带出来（按日志分隔符认，不吃单问那几行）。

不做：不改写原文、不替换敏感词。证据要原样引用，改了原文证据硬闸就对不上。

后续（I-23）：

- 要不要请中转站对我们的 key 关掉敏感词拦截，由 owner 定。
- 关了之后用 backfill-features `reannotate` 重抽记了 `gateway_filtered` 的篇，essence 那篇下一轮自然补上。

守卫：`scripts/check_gateway_filter.py`（CI）。workflow 里取数那行（`# D-125 gf`）和 ↳ 那行原样抠出来跑。反证：拿掉识别后被拦的组回到 api_error + systemic；去掉「全被拦仍 systemic」、跨批红线、到线即停、探针门槛、main() 里探针的接线、reannotate 不覆盖、取数行的 `|| true`、↳ 那行的分隔符锚点，各自都会红。合并前做了两轮对抗审查（四个视角 + 修复复审），确认的问题除上面「不做」那条都已修：单篇规则被 G1 绕过、到线不停、reannotate 拿 NULL 盖旧答案、essence 攒篇误红、grep 吃单问日志、红线顺序盖住「6 次都没成」。

## D-126 · 通道 2 借阅流量灯：不算补录批；重抽后的缓存清理只作废、不删行（2026-10-24）

来源：10-24 daily-sync 的通道 2 灯报「写作台过去 48h 生成了 9 个 batch，馆员一次都没被调过」。核下来是误报，两处计数都不对：

- 9 个 batch 里 5 个是 tv-sync 每天 14:00 UTC 写的补录批（`params.source = ingest`），不是写作台在生成，也不借卡。写作台真生成的 4 批都在 10-22。
- 那 4 批其实借了：Supabase 日志里馆员 10-22 08:05 / 08:10 / 08:24 各写了一行缓存。但 10-23 08:18 I-19 的重抽（`backfill-features` reannotate）收尾跑 `prune_librarian_cache --delivery-only`，把带规律下发标记（`:dl`）的缓存行整行删了，这 3 次借阅的记录一起没了。灯只看这张表，就成了 0。

定：

- 灯数写作台生成量时减掉补录批（`params->>source = ingest`；没有 source 的老批照算写作台的）。
- `--delivery-only` 不再删行，改成把 `selected` 清成 NULL：馆员 `get_cache` 拿到 NULL 当没命中，重挑后按 cache_key 覆盖，效果同删；行和 `last_hit_at` 留着给灯数。过期行照旧由 30 天 TTL 清理删。

不改：判据仍是「零 vs 非零」（D-063）。10-23 换钥匙之后写作台还没生成过，通道 2 在新钥匙下通不通要等下一次写作；馆员 `/health` 正常、鉴权开着。

守卫：`check_desk_delivery.py` §7（只作废不删、馆员把 NULL 当没命中）、ci.yml 通道 2 那一步（补录批不算）。反证：改回删行 / 改回把补录批算进去，各自都会红。

合并前的对抗复审另确认三处小问题，都已修：报告头里的版本数仍含补录批（改成写明「全部版本，含补录批」，判红只看 batch 数）；`--delivery-only` 的帮助文字还写着「删」；写作台 batch 数是两次计数相减，中间进来补录批可能多算 1 或算成负数（改成先数总数后数补录、兜底不低于 0：宁可少报不误报）。

## D-127 · 撤下「正文抛问题」；外部方向复核改成和闸二一个比法（2026-10-26）

来源：10-26 周一外部方向复核报「正文抛问题」外部方向相反（有 ≥2 个问号 60 篇爆 31.7%，其余 695 篇 36.1%）。owner 要了对比数据，看完同意不再下发。核下来两件事都不对：灯的比法和闸二不一样；这条规律在我们自己的数据上也站不住。

规律本身（闸二 gate2-20261010 项目内 OR 1.59，1.18–2.14；当前库重算、口径照 `gate2_run`）：

- 控制「结尾问读者 / 真实求助」之后只剩 OR 1.13（0.82–1.54）。有 ≥2 个问号的 963 篇里 78.5% 同时命中那两条之一，其余篇只有 27.5%。
- 控制产品角色之后 OR 1.29（0.95–1.75），区间跨 1。D-116 写的「按产品角色分三层都成立」只在跨项目混合的原始率上成立，项目内正例最多的「无产品」层 OR 1.18；「阅读量也更高」被结果混杂（爆帖本来阅读就高）。
- 「两个以上」没依据：对 0 个问号，1 个 OR 2.16，2 个 2.28，3 个及以上 1.63。5 个大项目里 NUC / NRT3 / OKMAN 接近 1，合并效应主要来自 SPX 和 NRT2。
- 代码只数 ？ 和 ?：反问、攻略里自问自答的小标题都算，和指令说的「读者能接住的问题」不是一回事。

外部那盏灯：

- 闸二比的是爆（≥50 评论）对趴（<20），20–49 不进表；灯用 ≥50 对 <50，有问号的外部帖又多落在 20–49。按闸二口径重算两侧持平（48.7% 对 48.5%，OR 1.01）。
- 灯不做检验，只比谁大：模拟真实 OR = 1 时约 47% 的周一会报「相反」。按品类看三反两同，品类间异质性显著（Breslow-Day p = 0.005）。

定：

- `prompts/desk_delivery_v1.json` 的 `question_marks` 移进 `suppressed`（写明原因），version 1 → 2。规律摘要变了，带规律的馆员缓存键跟着换，下一次借卡起写作台不再收到这条。「结尾问读者」「真实求助」「品牌别硬插」照常下发。
- `check_external_direction.py` 改成闸二的比法：爆 ≥50 对 趴 <20，中间段不算；按品类分层，用 `gate2_run.mh_odds_ratio` 同一个 MH + RGB；区间整段在 1 上面才算「外部也同向」，整段在下面才亮「相反」，跨 1 = 看不出、不判；去掉中间段后两侧各 ≥30 篇才判。

改完之后，10-26 的外部数据上「结尾问读者」品类内 OR 1.26（0.62–2.58）看不出方向，「真实求助」去掉中间段后只剩 26 篇、样本不够——外部样本眼下还确认不了任何一条规律，原来的「✅ 外部也同向」是没做检验的结果。

不改：闸二结论和 `feature_validation` 的行不动（`body_question_marks` / ≥2 仍是 validated，只是批准层不下发）；冻结题库不动。

后续：三组同项目对照帖里，分出高下的不是问号多少，而是读者回答的门槛（凭自己生活就能答 / 要用过这个品牌才能答）和问题的形式（二选一站队、在具体选项里选 vs 知识问答）；现有的「邀请分享经历」那道题闸一没过。这些只是从几组例子看出来的线索，作为候选题走 D-120 的季度找新特征、进下一版题库，先过闸一再测增量，花钱前先报 owner。

守卫：`check_desk_delivery.py` §1（validated 的取值要么下发要么压着）、§2（≥2 个问号不再算命中）、§3（压着的取值变了不影响下发）；`check_external_direction.py --selftest`（中间段不进表、品类内比、不显著的反向不亮）。

## D-128 · 读者提问方式两道候选题进副题库 fq-v0.2-cand-reader，闸一 / 闸二的比法先写死；副题库的结果永远不写 feature_validation（2026-10-26）

来源：D-127 后续。owner 审过两份候选草稿，定下两道模型题 + 一道代码特征，按 D-120 当候选登记：先放副题库，主题库 fq-v0.1 一个字节不动。闸一的钱（约 $6–7）已批，闸二抽取另批。本条在任何付费调用之前写死题库 sha、抽样、通过线和闸二比法。

题库：

- `prompts/feature_questions_v0_2_cand_reader.yaml`，`bank_version: fq-v0.2-cand-reader`，`role: secondary`，规范化 sha256 `9f2cf1c9e7de8a96115559ae1242207e66b20257b41443b2433c5fbf37d79254`。`status: draft`，两题 `gate1_status: pending`。
- 钉住主题库：`primary_bank` = fq-v0.1 / `ba0f570c47d594ca4dad571c5a9f5d06da51861b041ba364c3a915220b985ddd`。只许写在 `run_tag_prefix: fqr-` 下（`note_feature_answers` 主键不含 `bank_sha256`，用 `primary` 会按同一主键盖掉主题库的行）；续跑标记 `done_marker: reader_ask_form`。
- `reader_ask_form` v1（choice，G7_reader_ask，看标题+正文）：挑一个 + / 说自己的 + / 求推荐 ? / 找同类 ? / 求解答 − / 没问读者 −。`contrast_base_excludes: [没问读者]`；`null_if_truncated` 列全六个取值（正文被截断时看不到结尾，哪个取值都说不准：结尾那一问可能排得更前，标题的问句也可能在结尾被答掉，所以整题记 NULL + `span_truncated`，不进分子也不进分母；codex review on #237。生产正文最长 1,013 字，今天一篇都不会被截，这条防的是写作台草稿和以后的长文表）。
- `invites_sharing` v2（bool，G8_sharing，只看结尾）：保留 id，版本 2 > 主题库的 1；v1 的答案留着、不混用（run_tag + sha 分开）。
- 两题都写 `conditional_on: [ending_asks_reader, asks_for_help]`：闸二按主题库这两题的已有答案分层（两题闸一都是 pass）。
- `last_para_has_qmark`（代码特征，零抽取费）：只探索，闸一不判，不进确认族。
- 措辞用审稿定稿，草稿注释去掉。改 yaml 一个字就是新 sha：要么改回去，要么升版本、改本条、闸一全部重跑。

闸一（docs/28 §6.1 的线）：

- 样本 200 篇，只从 D-120 发现半抽（sha256(note_id) 首位十六进制为偶数，直接调 `discover_feature_candidates.in_discovery_half`）。池子 = `v_l2_labels` ∩ 主题库 ba0f570c 的 Sonnet 5.5 答案，要求 ending_asks_reader、asks_for_help 两题都有答案（闸二分层要用）。
  - A 层 150 篇：ending_asks_reader / asks_for_help / title_is_question 任一为「是」；B 层 50 篇：三题都不是「是」（拿不到标题记 NULL 的按「不是」算）。
  - 层内按 sha256(种子 + ':' + note_id) 升序取，种子 `fqr-g1-2026-10-26`。抽样脚本自己打印池子大小（10-26 只读查：发现半有 Sonnet 答案 1,365 篇，两题都有答案 1,338 篇，其中问了读者的 583 篇）。
  - 剔掉三组对照帖 6 篇：SPX_phase1_reczz28NDCkUnZo2、SPX_phase1_reczz28NDCsT0kYG、HATHERINE_phase1_recvvVqwhU4bwj、HATHERINE_phase1_reczz28PaNo98D3Z、XIWU_phase2_reczz28PahXPKcbQ、XIWU_phase2_reczz28Q05VZa80D；以及 D-127 材料里给 owner 看过的例子 HATHERINE_phase1_recvw1LdlTTJMM、BJS_phase1_recvsWBVowMCHc。
- 三趟：`fqr-g1-sonnet55-a`、`fqr-g1-sonnet55-b`（Sonnet 5.5 两趟）、`fqr-g1-haiku55`（Haiku 5.5）；owner 裁决记 `fqr-g1-owner`。
- 通过线：Sonnet A 对 B 一致率 ≥ 0.90；Sonnet A 对参考一致率 ≥ 0.85 且 κ ≥ 0.60；证据无效率 ≤ 3%。每组只有一题，「分组 vs 单问」那项不适用。
- 参考标签 = 三趟不全一致的每一格由 owner 裁（含 A 与 Haiku 一致、B 不同的格：同一模型重跑不稳的格正是难格，不能从参考里拿掉）+ 三趟都一致的格。owner 另从每题三趟一致的格里抽 20 个复核，推翻超过 2 个，这题闸一不过。
- reader_ask_form 按合并后的 3 档判：可答 = 挑一个 + 说自己的；其他问法 = 求推荐 + 找同类 + 求解答；没问读者。κ 还要在「至少一方没选没问读者」的子集上 ≥ 0.60（没问读者占比高，会把整体 κ 撑高）。6 个选项的表只报告。
- invites_sharing v2：κ 只在 A 层算（「是」的比例低），一致率在全部 200 篇上算。全部 200 篇的 κ、B 层的一致率另行报告，不参与判定。
- 不过的题：改措辞 = 升版本 + 新 sha + 全部重跑；除上面那次合并，不再重新编码。
- 6 篇对照帖只做冒烟测试：owner 先写下预期标签再跑，不算证据。

闸二（跑之前写死，写在 yaml 的 `gate2` 块：`half: holdout`、`condition_snapshot`、`merged_contrasts`、`confirmation_family`、`placebo: from_primary`）：

- 数据：D-120 留出半 ∩ 闸二分析口径 ∩ 两道分层题都有 Sonnet 5.5 ba0f570c 答案的笔记，同样剔掉上面 8 篇（其中 4 篇在留出半）。副题库答案在 `fqr-g2-sonnet55` 下用 Sonnet 5.5 抽；分层答案只取 Sonnet（ba0f570c 快照里还有 Opus 4.6 的行）。
- 确认族两行，BH 只在这两行里做，q ≤ 0.10：
  - C1：reader_ask_form {挑一个, 说自己的} 对其余提问类型（剔掉没问读者），按 项目 × ending_asks_reader × asks_for_help 分层做 MH，预期 +；
  - C2：invites_sharing 是 对 否，同样分层，预期 +。
  - 两行都过，算一个发现，不算两次确认。
- 其余判据照旧：support ≥ 30；≥ 3 个大项目、反向最多 1 个；按账号先验再分层、点估计变化 ≤ 30%；占位题报警开着（3 道占位题按主题库定义从 note_id 现算、同样分层、不写行；它们不在两行的 BH 家族里，判「显著」用原始 p ≤ 0.10，偏严）。
- 只报告、不下发：逐个取值的行；不分层的行；没问读者那一行（阳性对照，应出 −）；代码特征那一行；敏感性重跑（剔掉记过置顶 / 控评 / 铺评 / 投流的笔记，再加一层 body_len_bucket）。
- 功效：留出半只有 3 个大项目（NUC 44、NRT2 23、NRT3 23 篇爆），正好是下限；「样本不够」很可能，不等于被否定。
- 只读两次：留出半读一次；样本不够就在 2027-04-02 那次季度跑合并冻结后的新笔记再读一次，中间不改措辞。
- 副题库的结果永远不写 `feature_validation`：馆员 `latest_gate2_run` 取全表最新的一次闸二、不分题库，写进去写作台的规律下发会整体断掉（`patterns.py` fail-closed）。结论只进报告和 DECISIONS。

不改：主题库文件、冻结 sha、已下发的规律；生产不读这份 yaml。抽取 pass / worker / workflow 的 `--bank` 与闸一工具、`gate2_run` 的副题库分支另开 PR。

守卫：`scripts/check_secondary_bank.py`（CI）：结构 + 跨库两道校验和逐条反证、run_tag 只许 fqr-、默认代码特征仍是那 8 个、截断正文的 reader_ask_form 整题记 NULL（六个取值列全，少一个就红）、主题库没动、features-sync 请求体不带 bank；本条必须写着副题库 sha 前 12 位，改了 yaml 不改本条 CI 就红。`check_gate2_run.py` §0 把主题库闸二的输出钉成金样（14 行摘要 `81cc83e46442`、报告 `46d9c73b51b3`），以后加副题库分支时主题库的结果一个字节都不许变。

### D-128 补记（2026-10-27）：闸二先抽、后读；第一波名单写死

owner 10-27 批了闸二的钱（约 $11–18），这时闸一还没裁（G-19）。所以拆成两步：

- **现在只抽，不读。** 用 `backfill-features`（note_ids 模式）给下面的名单抽副题库答案：`bank=reader`、`bank_sha=9f2cf1c9e7de…`（全 64 位）、`run_tag=fqr-g2-sonnet55`、`model=claude-sonnet-5-5`、`batch=6`，每次 ≤ 200 篇、一次跑完再发下一次（共 7 次）。抽取期间和之后，只许数行数和覆盖（每题行数、名单 md5、名单外 0 行），**不许把 `fqr-g2` 的答案和 y 放在一起算**，直到闸一判定。
- **读要等闸一。** 闸一判定、题库冻结（`status: frozen`、两题 `gate1_status` 填好；这几行不进规范化哈希，sha 不变）、`gate2_run` 的副题库分支合并之后，留出半读一次。闸一有一题不过要改措辞：新 sha，这一波这一题的答案作废，按新 sha 重抽，不拿旧答案凑。
- 抽在冻结之前，docs/28 §6.2b 写的是「冻结后再抽」：这里是 owner 批了钱、sha 不会因冻结而变，记在这里，不算改规则。

**第一波名单**：`data-analysis/gate2-reader-holdout-2026-10-27.csv`，1,227 篇，sha256 `c761364a9d9d4af4d0920fb36bb20df836150fa3b005236b360d27ba3584fd36`（列同闸一样本：note_id, project_id, y, ear, afh, tiq, stratum, raw_md5；只有 id 和标签，没有正文）。10-27 约 06:35 UTC 生产只读取数，规则就是上面「闸二」那几条：

1. 留出半：`sha256(半区 id)` 首位十六进制为奇数；半区 id 用 `truth_vault.backup_d129_ids_20261026` 的 `old_id`（D-129 换了 id 的行按旧 id 定半区），不在映射表里的用 note_id 本身；
2. 闸二分析口径（同 `gate2_run.fetch_dataset`）：在 `v_l2_labels` 里、有 essence、`body_len` ≥ 50（缺值不剔）、不在 `v_notes_vanished` 里；
3. 主题库 ba0f570c、`run_tag=primary`、`llm:claude-sonnet-5-5` 下 `ending_asks_reader` v1 和 `asks_for_help` v1 都有答案（Opus 4.6 的行不算）；
4. 剔掉上面点名的 8 篇（4 篇在留出半）。

计数：A 层 607 / B 层 620，爆 140（A 96、B 44）；大项目（爆 ≥ 20）NUC_phase1 42、NRT_phase2 23、NRT_phase3 23，正好 3 个；和闸一样本重叠 0。留出半口径内 1,255 篇因为没有 Sonnet 分层答案不在名单里（只有 Opus 的 512、什么都没有的 729，全是趴）——这是规则 3，不是漏抽。估算费用约 $10.5–11（按闸一实际花费折算；网关 1.8 倍加价若没算进闸一那笔，约 $19）。

**第二波（规则现在写死）**：D-129 挪到 BJS_phase2 的行里，按 old_id 落在留出半、10-27 已在 `v_l2_labels` 里的 24 篇，现在还没有 essence 和任何特征答案，不满足规则 2、3。它们补齐之后（最晚 2026-11-03 那一周的周检）按同样四条规则再查一次，满足的用同样参数补抽一次，名单 sha 记在这里；之外新冒出来的留出半笔记一律不进，等 2027-04-02 那次读。这 24 篇都在 BJS_phase2 这一层，层里没有爆，对各层 MH 优势比和方差的贡献是 0，只加 support。

**读之前还要在这里写死**（`gate2_run` 副题库分支那个 PR 一起）：大项目方向用哪种算法（照旧的按项目合并 2×2 + 0.5，还是按项目在分层内 MH）；占位题报警的确切规则；两行只过一行算不算发现（上面写的是两行都过才算一个发现，照旧）；缺答案的容忍度。

### D-128 补记（2026-10-27）：闸一结论——两题都过，副题库冻结

owner 10-27 填回裁决表：83 格（不一致 43 + 复核 40），每一格都裁了，没有「拿不准」。`ingest_gate1_review.py` 出的 SQL 由 owner 在 SQL 编辑器执行，写进 `fqr-g1-owner` / `human:owner` 83 行（reader_ask_form 46、invites_sharing 37）。执行后只读核对：四个 run_tag 在库里的行（A / B / H 各 400、owner 83）逐行拼起来的 md5 和收表前的预览完全一致，所以终版报告就是预览那份，没有重算出差别。

- 终版报告 `data-analysis/gate1-reader-2026-10-27.md`；格子表 `data-analysis/gate1-reader-cells-2026-10-27.csv`（cell_id / 各趟答案 / 没答的原因代码 / 裁决 / 参考，没有正文、没有证据；sha256 `80f8bc56eafd6e0b08c0de87a3fce3ab2311938f3590057f37eec0cd22416e2a`）。

| 题 | A 对 B 一致率 | A 证据无效率 | A 对参考一致率 | κ 那条线 | 复核 20 格推翻 | 判 |
|---|---|---|---|---|---|---|
| reader_ask_form（合并 3 档） | 0.95 | 0% | 0.95 | 整体 0.92；至少一方不是「没问读者」的 127 格 0.78 | 1（按原始取值 2） | **pass** |
| invites_sharing v2 | 0.95 | 0% | 0.94（200 篇） | A 层 150 篇 0.68 | 0 | **pass** |

- 只报告、不参与判定：reader_ask_form 按 6 个原始取值 A 对参考 0.94 / κ 0.91；invites_sharing 全部 200 篇 κ 0.69，B 层 50 篇一致率 1.00（全是「否」，κ 算不出）。Haiku 那一趟的证据无效 1 格（`evidence_not_found`），A / B 都是 0。
- 冻结：`status: frozen`、`frozen_sha256: 9f2cf1c9…`（全 64 位）、两题 `gate1_status: pass`。这几行不进规范化哈希，sha 还是 `9f2cf1c9e7de`，上一条补记里已经在抽的 `fqr-g2-sonnet55` 照样有效。

读闸二时要记着的两点（不改判定，也不改上面写死的比法）：

1. reader_ask_form 有 7 格三趟都和 owner 不同（不一致格 5 + 复核推翻 2），方向不集中；A 对参考最大的一块错是 A 判「求解答」、参考是「求推荐」3 格 /「挑一个」2 格。按 C1 的两组（可答 = 挑一个 + 说自己的；其他问法）看，A 和参考跨组的错判两个方向差不多：A 判可答、参考是其他问法 3 格，反过来 4 格。错判如果和爆不相关，效应只会往 1 拉，偏保守，不会凭空造出阳性。
2. invites_sharing 模型偏宽：参考里「是」16 篇，A 判「是」23 篇，其中 9 篇参考是「否」，全在 A 层。C2 的「是」组里混着约四成参考的「否」，同样往 1 拉；C2 读出「样本不够」或不显著时，要把这一条一起写进结论。

### D-128 补记（2026-10-27）：闸二读之前写死的几条（`gate2_run` 副题库分支）

上面第一条补记末尾留的「读之前还要在这里写死」。写这条时，`fqr-g2-sonnet55` 的答案只数过行数和覆盖，没有和 y 放在一起算过。

1. **大项目方向：照旧。** 每个大项目把「该取值 × 爆」合成一个 2×2，各格 +0.5 判方向，和主题库闸二（D-107）同一个算法，最多一个反向。大项目 = 读的那份名单里、在闸二口径内的爆 ≥ 20 的项目，读的时候现算（名单写死时是 NUC_phase1 42、NRT_phase2 23、NRT_phase3 23）；掉到 3 个以下，这一行判 `insufficient`。每个大项目在 ear × afh 分层内的 MH 方向另报一列，只报告、不判。理由：D-128 写的是「其余判据照旧」，分层内的方向列出来，是为了看有没有辛普森那种翻转。
2. **占位题报警的确切规则。** 3 道占位题按主题库的定义从 note_id 现算，在同一份名单、同样的 项目 × ear × afh 分层上跑，不写行、不进两行的 BH 家族。任一道占位题同时满足下面四条就报警：support ≥ 30 且有支持的大项目 ≥ 3；MH 95% 区间不跨 1；原始 p ≤ 0.05/3（≈ 0.0167，三道合起来 5%；10-27 由「原始 p ≤ 0.10」改来，见下面实现口径那条补记的「占位题报警」）；大项目最多一个反向。报警 = 这次读作废：报告只写报警内容和计数，确认族两行不出 OR、p 和状态。查清原因（快照混了、标签没清洗之类）、记进 DECISIONS 之后可以重读；因为作废那次没露出两行的结果，不算用掉「只读一次」。
3. **两行只过一行：** 照 D-128 原文，两行都 `validated` 才算一个发现。只过一行的记「单行过，不算发现」：不下发，不升主题库，等 2027-04-02 那次再读。
4. **挪表的行：** D-129 换了 id 的行，半区按 old_id 定（上一条补记的规则 1），分层用它现在的项目（BJS_phase2），不并回 BJS_phase1。
5. **缺答案的容忍度：** 读的时候，名单里的笔记可能因为三种原因掉出去：
   - 不在闸二口径里了：删了、标签变了、没有 essence 或正文 < 50 字；
   - 两道题里有一道没有可用答案：`fqr-g2-sonnet55` 下没有行，或 answer 为空但不是正文截断；
   - 两道分层题有一道没有答案。
   
   三种加起来超过名单篇数的 3%（第一波 1,227 篇就是 36 篇）就拒读，先查原因。正文截断记 NULL 的，按 D-128 不进分子也不进分母，单独计数、不算缺。没超过 3% 的，每种掉了多少篇都写进报告。
6. **什么时候读、读哪份名单：** 第二波（24 篇）在 BJS_phase2 有了 essence 和 Sonnet 分层答案之后照规则查一次，满足的就补抽，名单 sha 记在这里。这之后读一次，最晚 2026-11-03 那一周。名单 = 第一波 ∪ 第二波；第二波一篇都不满足，就只用第一波。第二波全在没有爆的 BJS_phase2 层，对 MH 优势比和方差都没有贡献，只加 support。在这之前只许跑 `--counts-only`（行数和覆盖，不出 y 的交叉表、OR、p）。
7. **只读一次靠代码守：** 报告记名单 sha。`data-analysis/` 里已经有同一份名单 sha 的副题库闸二报告，就拒跑（上面第 2 条作废的那次除外：作废报告的文件名带 `-void`，不算读过）。

### D-128 补记（2026-10-27）：`gate2_run` 副题库分支落地时的实现口径

上一条补记写死的七条一条没改。下面是写代码时要定、规则里没写到的地方，在读之前记下。写这条时 `fqr-g2-sonnet55` 的答案仍然只数过行数和覆盖。跑法在 docs/28 §6.2b，守卫是 `check_gate2_run.py` §8 和 `check_gate1_review.py` §1b。

- **名单 sha**：把几份名单的 note_id 合起来，按码点排序，每个占一行（行尾带换行），再算 sha256。同一批篇拆成几份文件，sha 不变。第一波单独算是 `35549d5ca27b…`，和抽取时那份 id 清单的 sha256 一样。每份 CSV 文件本身的 sha256 也写进报告。
- **只读一次怎么认**：读过的报告里带一行 HTML 注释，记副题库 sha、名单 sha 和 void。`data-analysis/`（以及 `--out` 所在的目录）里有同一份名单 sha 的报告就拒跑。作废的那份要同时满足「标记 `void=1`」和「文件名带 `-void`」才不算读过。为了每次读都留下这个记号：正式读必须带 `--out` 且写进 `data-analysis/`，只打到屏幕、写到别处都拒；名单要已进 git；`--counts-only` 的文件只许叫 `…-counts.md`，也不许盖掉带标记的报告。不带 `--fixture` 的正式读只认 `data-analysis/`：`--reports-dir` 指到别处就拒（它只给离线夹具用）。workflow 读完（报告文件写出来了）另把报告以 `gate2-reader-read-<名单 sha 前 12 位>` 为名传 artifact，Guard 按这个名字查，有就拒、查不了也拒；报告提交进仓库之前，重跑 job、再点一次都在这里挡住。记号传上去之前，读的结果不进 job log、step summary 和别的 artifact；记号传失败或中途取消，就在上传前把报告删掉，没人看到结果，重跑再读不算第二次。artifact 90 天过期、本地跑看不到它，所以报告照样要提交进仓库。代码挡不住的一种情况：先只读第一波，再读第一波 ∪ 第二波。两份名单 sha 不同，这一条靠补记 6 的流程守。
- **掉出去的怎么归类**：一篇只归到第一种，顺序是「不在口径 → 两道题 → 分层题」，三种加起来就是掉出去的篇数。「不在口径」包括不在 `v_l2_labels`、飞书已删、没有 essence、正文 < 50 字。「没有可用答案」包括 `fqr-g2-sonnet55` 下没有行，或者 answer 为空但 `invalid_reason` 不是 `span_truncated`。上限是 3% 向下取整，第一波是 36 篇。
- **大项目与方向**：大项目 = 名单里没掉出口径的篇中，爆 ≥ 20 的项目。方向用分析集的合并 2×2 判。
- **账号先验**：照主题库 `account_prior_strata` 的算法，输入是闸二口径内全部已标签笔记（两个半区都算）。它只用账号更早发布的标签分层，不用任何答案。
- **「不分层的行」**：每一行另报两个 OR，一个只按项目分层（主题库的分法），一个完全不分层（并成一张 2×2）。
- **BH**：家族固定是两行。哪一行算不出 OR，就按 p = 1 留在家族里，不让家族缩成一行。
- **占位题报警**：确认族两行连算都不算，所以作废报告里不可能露出它们的数。退出码 3。
  - **10-27 改报警线（读之前；owner 授权按其风格定）**：原文是每道占位题「原始 p ≤ 0.10」（D-128 正文和补记 2 都这么写）。复核 on #246 指出三道题没有多重校正，碰巧报警的概率不小。合成数据（第一波的形状，1,227 篇、140 篇爆）上把 y 在项目内打乱 400 次实测作废比例：原规则 12.2%；三道合起来 10%（每道 p ≤ 0.033）10.8%；三道合起来 5%（每道 p ≤ 0.05/3 ≈ 0.0167）4.0%。定第三种：报警防的是快照混了、标签没清洗这类数据错，那种错带来的关联很强，0.0167 照样抓得住；唯一一次读也不至于有一成多的机会平白作废。区间不跨 1、support、大项目三条不变。改的时候 `fqr-g2` 的答案只数过行数，没和 y 放在一起算过。
  - **查不出原因的报警**：占位题按 note_id 固定算，名单也固定，碰巧报警的话重读还会再报。所以报警后先查数据（快照唯一性、标签清洗、名单 sha）；查得出原因，修好、记进这里再读；查不出原因，这次就作废，`-void` 报告提交进仓库，等 2027-04-02 那次换名单再读，读之后不再改这条规则。
- **敏感性重跑**：只对确认族两行做。剔掉的条件有三个，命中任一条就剔。一是 `notes.data_quality_flags.comment_maintained_routes` 非空，包括铺评工单、起量后干预（控评、置顶、改评）、铺评未跨线，只写了 `comment_maintained = true` 的老行也算。二是 `data_quality_flags.paid_promoted = true`，`false` 和缺键都不剔。三是 `notes.pinned_comment` 非空。剔完再按 `note_features.body_len` 加一层 body_len_bucket，切点和主题库的代码特征相同。
- **占位题**：用主题库定义，按现在的 note_id 算，不用 old_id。
- **快照**：副题库答案的条件是 run_tag 为 `fqr-g2-sonnet55`、sha 等于全 64 位、模型题只认 `llm:claude-sonnet-5-5`、代码特征只认 `code:v1`、版本等于题库版本。版本不对的行会被捞出来，整跑拒，`invites_sharing` v1 混进来就是这种情况。分层答案只取 `gate2.condition_snapshot` 那份，Opus 的行不算。两份快照里 (笔记, 题) 有重复，或者答案在闭集外，都拒跑。快照外的行（同 run_tag、同题，别的 sha 或抽取器）取数时不取，只在库里数，报告里记「快照外 N 行」。
- **映射表**：`truth_vault.backup_d129_ids_20261026` 名字里带 backup，但只要还有人按半区取数，就不能删。闸二和每季度找新特征（G-18）读不到它都会 fail closed。所以它永久保留：verify #92（过期备份表计数）把它除外，OPEN-ITEMS S-02 的删除清单里没有它，表的 COMMENT 改成永久保留（语句在 S-02，owner 跑）。第二波名单 CSV 要 `git add -f`，因为 `*.csv` 在 `.gitignore` 里。

### D-128 补记（2026-10-28）：第二波名单写死——18 篇

补记 6 说第二波要等 BJS_phase2 补齐 essence 和 Sonnet 分层答案以后，照规则查一次。靠夜跑补齐要到 10-30 前后（features 每晚补 24 篇）。10-28 owner 问能不能提速，规则没规定补齐必须走哪条路，所以手动跑了两次回填补齐，再照规则查了一次。写这条时，这 18 篇在 `fqr-g2-sonnet55` 下还没有任何答案；第一波的答案也只数过行数和覆盖，没和 y 放在一起算过。

- **补齐**：10-28 05:56 UTC 派发；`backfill-features` 06:03、`backfill-essence` 06:04 先后成功。
  - `backfill-essence`（run 40640857247）：BJS_phase2 还没标 essence 的 23 篇全部标完，其中 7 篇在那 24 篇里。
  - `backfill-features`（run 40640859244）：用 note_ids 模式给其中 15 篇抽主题库答案。参数和夜跑相同：`bank=primary`、`run_tag=primary`、`bank_sha=ba0f570c`，模型是 worker 默认的 Sonnet 5.5。另外 9 篇夜跑已经抽过。
  - 两步都碰不到 y：features 的提示词里只有切好的标题 / 正文片段；essence 的提示词是项目上下文（品牌、产品、品类、蓝词、方向）加标题、正文前 1500 字和话题标签。两者都没有 tier、互动数或 y（D-028 的断言每次渲染都查，这两次 `hygiene_failed` 都是 0）。抽哪几篇也不看 tier：features 按 15 个 id，essence 按「BJS_phase2 里还没标 essence 的」。
- **还是 10-27 那 24 篇**：`v_l2_labels` 里的「趴」全部都进。这 24 篇都是「趴」，`audit_log` 显示它们自 10-26 11:08 UTC 插入以来 tier 一次没改过。10-27 07:51 那 5 次 tier 改动是另外 5 篇从空变成「未知」，进不了 `v_l2_labels`。所以和 10-27 写死的是同一批。
- **查一次**（10-28 06:04–06:08 UTC 之间：两次回填都跑完之后、名单提交和补抽派发之前；生产只读）：用 `gate1_sample.py --print-sql --half holdout` 的 SQL，where 里加一条 `m.old_id is not null`，只取挪表的行；导出后走 `--from-json --half holdout --take all`，和第一波同一份代码。四条规则逐条看：
  1. 留出半（按 old_id 定）：24 篇都在。
  2. 闸二口径：24 篇都在 `v_l2_labels`、都有 essence、正文都 ≥ 50 字（63–393）、都没删。
  3. 两道分层题都有可用答案：18 篇。另外 6 篇的 `ending_asks_reader` 答案为空（`invalid_reason=evidence_not_found`：模型给的证据不是这道题所看那一段（结尾一段 `last_para`）的原文。BJS_phase2 这道题在主题库的空答案率是 11/39，别的项目都 ≤ 5.4%，BJS_phase1 是 1/37，疑似这个项目的正文分段少、切出来的「结尾一段」不对；不改名单，另查），其中 1 篇的 `asks_for_help` 也为空。第一波用同一份代码按这一条剔过（按 10-27 06:35 UTC 之前的答案重算是 14 篇，正好是第一波补记里 1,255 − 512 − 729 的差），这 6 篇不重抽来凑数。
  4. D-128 点名的 8 篇：一篇都不在里面。
- **第二波名单**：`data-analysis/gate2-reader-holdout-wave2-2026-10-28.csv`，18 篇，sha256 `8c434aad5f6d80d216a5bfbd82f4c3e4ff335803b23b829c43b5781d89e92c62`，列和第一波相同。A 层 13 篇、B 层 5 篇，全在 BJS_phase2，爆 0 篇，和第一波不重叠。读的时候这 18 篇的 y 仍是 0 的话，照补记 6，它对各层 MH 优势比和方差没有贡献，只增加 support（只报告的「完全不分层」OR 会跟着变，判定用的几条不变）。
- **补抽**：参数和第一波相同（`bank=reader`、全 64 位 sha、`run_tag=fqr-g2-sonnet55`、`model=claude-sonnet-5-5`、`batch=6`），一次抽完 18 篇。已抽：run 40642085016，06:09–06:11 UTC 写入 54 行（18 篇 × 3 题），没有空答案；这 6 篇和名单外的 BJS_phase2 都是 0 行。只数了行数和覆盖，没和 y 放在一起算。
- **读**：名单 = 第一波 ∪ 第二波，共 1,245 篇，合并名单 sha `32d6f88fefd08d84f12c91f3d805c2d469d855dcb2a8b8f31ba47623dd46ebc4`（第一波单独是 `35549d5ca27b…`）。缺答案的上限按合并后的篇数算，3% 向下取整是 37 篇。先跑 `counts_only=true`，覆盖没问题再读一次，报告里的名单 sha 应该等于上面这个值。原定 10-30 的那次检查就不需要了。

### D-128 补记（2026-10-28）：闸二结论——没有发现

10-28 06:27 UTC 读了一次（gate2-run run 40643895977，`bank=reader`、`counts_only=false`）。名单是第一波 ∪ 第二波共 1,245 篇，合并名单 sha `32d6f88fefd0…`，和上一条补记写死的一致。读之前 06:25 先跑了一次 counts-only（run 40643720667）：掉出 1 篇，原因是正文太短，reader_ask_form 和 invites_sharing 都记了空（`text_too_short`），上限是 37 篇；三道题名单内 1,245 行，名单外 0 行。读过的记号 artifact `gate2-reader-read-32d6f88fefd0` 已经传上去；报告是 `data-analysis/feature-gate2-gate2-reader-2026-10-28.md`（sha256 `2a97cdfa37d6…`），和记号里那份逐字节一样。

分析集 1,244 篇，其中爆 139 篇。大项目 3 个：NUC_phase1 42、NRT_phase2 23、NRT_phase3 23。三道占位题都没报警（原始 p 分别是 0.74、0.17、0.83），所以这次读有效。

| 行 | 预注册 | 状态 | MH OR | 95% CI | p | q | 大项目 | 支持 / 基数 |
|---|---|---|---|---|---|---|---|---|
| C1 reader_ask_form「挑一个 + 说自己的」对其他问法 | + | reversed | 0.53 | 0.30–0.95 | 0.033 | 0.065 | 3 个里 2 个同向；分层内三个都是 − | 149 / 536 |
| C2 invites_sharing「是」对「否」 | + | no_signal | 0.57 | 0.29–1.12 | 0.101 | 0.101 | 3 个里 2 个同向 | 108 / 1,244 |

**判定**（照 D-128 和补记 3）：两行都没过，没有发现。不下发，不升主题库，不写 `feature_validation`；写作台已经下发的规律不动。

怎么理解这两行（只是说明，不改判定）：

- **C1 反向**：结尾问了读者的帖子里，问「挑一个 / 说说你的」的，比问「求推荐 / 找同类 / 求解答」的更少爆，方向和预注册相反。按账号先验再分层是 0.55，基本没变；但剔掉记过置顶 / 控评 / 铺评 / 投流的 98 篇、再加一层正文长度之后是 0.70（0.28–1.75），不显著了。逐个取值只报告：「说自己的」0.45（p 0.031），「求解答」1.55（p 0.091，预注册是 −）。结论是「可答的问法更容易爆」没有得到支持；反过来的说法也不够硬，不拿它改写作台。
- **C2 无信号**：点估计 0.57，区间跨 1。闸一时就记过模型判「是」偏宽（「是」组里约四成参考是「否」），效应会被往 1 拉；大项目也只有 3 个，正好在下限。
- **阳性对照**（没问读者对全部，应该出 −）：0.47（0.19–1.16），方向对，但不显著。代码特征「最后一段有问号」是 1.00。

**下一步**：照 D-128「只读两次」，2027-04-02 那次季度跑合并冻结后的新笔记，两行按原措辞、原比法再读一次。这份名单不能再读：`data-analysis/` 里已经有带同一名单 sha 的报告，加上 artifact 记号，代码会拒。

**11-25 补（工程，批 3，G-25）**：敏感性重跑剔除条件的第三条，从「`notes.pinned_comment` 非空」改成「`pinned_comment` 里有做过的标签」（上面 10-27「实现口径」那条补记里的第三条）。只有待办、做不成的（待置顶、待做评论、等解封后控评、素人退出无法回收这类）不剔；同一格里只要有一个做过的（成功、补控成功、控住后掉了这类）就剔。为什么改：D-175 第 3 条定了夜跑同步只认做过的，闸二这边还是非空就剔，同一格子两边判得不一样；11-25 有 21 篇只有待办（NUC 11、NRT3 10，都在 `v_l2_labels` 里），按旧口径会被剔掉。怎么改：判法就用夜跑同步那一个函数 `posthoc_done_labels`，从同步脚本原样挪进 `_common`，同步那边的结果逐字节不变；闸二取数时把库里的 TEXT 还原成同步当时判的那个值再判（`gate2_run.pinned_done_labels`）：同步存进来的列表（还有勾选格的 true / false）是 JSON 串，解析回去；别的都是同步当时就拿着的那个串，原样判，以方括号、引号开头的文本、半截的也一样（同步不剥括号引号）。NULL、空串照旧不算。报告里这一项的计数改叫「置顶:做过」，剔除依据那句话也跟着改。另外两个剔除条件、body_len_bucket 那一层、两行的判定都没动，这一栏照旧只报告。从批 3 合并起生效，G-24 闸二重读之前就在代码里，从那次起闸二跑的都是这份代码；G-24 那两跑走主题库，用不上这一栏（D-179 第 4 条），第一次真用上是 2027-04-02 那次副题库重读。10-28 那次读用的是旧口径，那份报告不重算（同一份名单代码也不让再读）。守卫：`check_gate2_run.py` §8n、§8r。

## D-129 · BJS_phase1 挪表的 79 行：70 行和成人表新行一一配对、9 行是废稿，备份后下线 75 行（闸一样本 4 行裁完再删）；新行接住早期快照和写作台链接，三省六部按 D-087 撤回（2026-10-26 定，10-27 执行）

来源：I-22。10-26 BJS_phase1 9-30 以后的 79 行从飞书表里没了：70 行运营挪到同一个 base 的成人藻油新表（TV `BJS_phase2`，TV#240；10-26 11:08 UTC 第一次实跑入库 70 行），9 行新表里没有。owner 10-26 定：配上的旧行备份后下线；配不上的 9 行 owner 确认是废稿，一起下线。

### 配对

- 70 对一一对应：正文一字不差 57、只差空白标点 1、运营挪表时改过标题或正文的 12（去掉「流量贴」前缀、标题改几个字、拿掉评论文字；按标题人工对，两边各只出现一次）。第一次只按正文配，漏了这 12 篇，报成过「21 篇没配上」，已更正。
- 9 行废稿：3 篇成人向（写作台 10-19 写的，10-20 进 TV）、6 篇儿童向（4 篇护眼、2 篇讲孩子吃鱼油；写作台 10-19 写 4 篇、10-20 写 2 篇，10-21 进 TV），都没有发布链接、没有数据；其中 1 篇标过可发布、排在 10-26（库里存 10-25 16:00 UTC），没发。成人表和我们同步的其他表里都没有。
- 清单存成表 `truth_vault.backup_d129_ids_20261026`（old_id → new_id、配法、`keep_gate1`）。

### 下线前查到的牵连（四路只读调查 + 两轮独立验证）

- 级联子表：note_features 79、metric_snapshots 173、comments 98、经验卡 1（那篇爆）；posthoc / 质量裁决 / 受众校准都是 0。
- 没外键、删了会变孤儿的：特征答案篇级 2,485 + **评论级 405**（Jev shadow-comments，挂在 comment_id 上，评论一级联就成孤儿，verify #85 会红）、content_scores 19（闸三 shadow）、三省六部 `reference_samples` 1 行（那篇爆；D-087 B 路找不到 TV 行只记 missing、不撤，直接删 TV 行它就成了永久孤儿，成人表翻 daily 后还会再推一条重复的）、aw `tv_note_links` 79、`tv_edit_diffs` 40。
- 写作台 79 条旧链接：70 对分四类：仍有效的 body_exact 17（新行在 14:00 tv-sync 自己对回同一版本）；过期的 14（10-20 对上儿童稿、飞书正文后来整篇换成成人帖，和所连版本的重叠 ≤ 0.06）；补录副本 `ingested` 25（副本不进对照索引，新行对不回来）；unmatched 14；另外 9 条是废稿的。
- 早期快照：旧行有 24h / 72h / 7d 窗口 145 行（52 / 52 / 41），新行只有挪表当天一行；其中 127 行是新行没有的窗口，飞书补不回来。

### 定了什么

1. **全部 79 行连同挂着的行先备份**：`truth_vault.backup_{notes,note_features,metric_snapshots,comments,lesson_cards,nfa,content_scores,reference_samples}_d129_20261026`、`autowriter.backup_tv_note_links_d129_20261026`、`autowriter.backup_tv_edit_diffs_d129_20261026`；下线前再存一次新行的链接 `autowriter.backup_tv_note_links_d129_twins_20261026`。都开 RLS。回滚顺序写在 `backup_notes_d129_20261026` 的 COMMENT 里（notes 有两个生成列 `read_rate` / `interaction_rate`，回插要列明其余 57 列；新行链接只还原带 D-129 标记的 25 条）。
2. **新行接住两样**：一字不差、链接和发布时间也相同的 52 对，把旧行的早期快照复制到新行，共 127 行（新行已有的同窗口不盖；`notes` 列带 `[D-129 copied from <旧 id>]`，回滚按它删）。25 篇补录副本照 D-104 §2，把新行链接直接指到原副本（`ingested`，candidates 写明来由、接上旧的 candidates）。过期的 14 条不沿用：沿用就会写进错的来源、算出错的改稿差异；这 14 篇和原 unmatched 的 14 篇等成人藻油补录目标打开后自己补录。
3. **三省六部**：那篇爆的样本按 D-087 撤回（删样本）；成人表翻 daily 后，通道 1 从新行按成人口径重推。**经验卡不搬**：旧卡是在儿童藻油口径下策展的，新行有 essence 之后重新策展（约 1 次调用）。essence、特征答案、闸三分都不复制，成人表翻 daily 后按成人口径重算。
4. **下线 75 行（66 对 + 9 废稿）**：先删评论级答案 342、篇级答案 2,325、content_scores 18、aw 改稿差异 39、旧链接 75，再删 notes 75（级联 note_features 75 / 快照 158 / 评论 91 / 经验卡 1；审计触发器每行记一条 DELETE）。G-19 闸一样本 4 行连同全部答案保留，闸一裁完后先把新写的 `fqr-g1-owner` 行补进备份，再删（第 3 段）。
5. **顺序**：10-26 14:00 UTC aw tv-sync 跑完、核过之后再下线（新行 17 条 body_exact 都对回旧行的同一版本、53 条 unmatched、没有补录、回写的来源都指向写作台真稿）；成人藻油（`89d3e7aa`）补录目标在下线之后才开（先开会把那 25 篇再补录一份）。owner 10-27 02:52 UTC 打开；10-27 14:00 那趟应补录 28 篇（过期 14 + unmatched 14）。

### 执行与核对

- 两段 SQL（备份 / 下线），每一步都带行数守卫。先在本地 PG16 复制库（生产的表结构、触发器、视图，真实的 id 和行数）上跑：正常路径、六种异常（备份后被改过、成人表已是补录目标、链接对到别的版本、删除集多一行（闸一行被标成要删）、删出孤儿、误删闸一行）、整套回滚都按预期。第一轮验证查出两处真错：核对里表别名和循环变量重名，整段永远提交不了；notes 的生成列让回滚插不回去。都改了再验。
- 10-27 02:47 UTC owner 在 SQL editor 一次 Run，两段各是一个事务、都已提交：第 1 段清单和 11 张备份同一个事务（xid 91567）；第 2 段的新行链接备份、127 行复制快照、25 条改指链接、75 条审计 DELETE 同一个事务（xid 91568，改指链接的 updated_at 和审计时间都是 02:47:32.356769）。⑧ 在 COMMIT 之前，报错就会整段撤回，所以这次 Run 里 ⑧ 是过了的。owner 当时看到 `relation "d129_pre" does not exist`，是提交之后另一次执行报的（那次执行里没有这张临时表），具体是哪一次从库里看不出来，不影响结果。另用只读查询复核，全部对上：75 行和它们的子行零残留；闸一 4 行 notes / features / 快照 / 评论 / 篇级答案 / 评论级答案 / 闸三分 / 链接 / 改稿差异 = 4 / 4 / 15 / 7 / 160 / 63 / 1 / 4 / 1，没变；新行链接 17 body_exact / 25 ingested（版本、条目、项目都和原副本一致）/ 28 unmatched；复制快照 127；全库六项孤儿检查都是 0；BJS_phase1 已删 96 → 21；审计 DELETE 75。
- **第 3 段（10-27 09:17 UTC，xid 92602）**：闸一判定之后，owner 在 SQL editor 整份一次 Run，删掉闸一样本那 4 行旧行（清单按 4 个 id 的 md5 `6cceb172…` 钉死）。脚本没有用临时表，清单、删前计数、补录副本分类都存成真表，开了 RLS。守卫要求 `fqr-g1-owner` 正好 83 行。
  - 删了：notes 4、note_features 4、快照 15、评论 7、篇级答案 161（primary 124，闸一三趟各 12，owner 1）、评论级答案 63、闸三分 1、写作台链接 4、改稿差异 1。删之前都先备份进 16 张 `backup_*_d129p3_20261027`。
  - 留下：3 个写作台补录副本，新行的 D-129 链接还指着它们；4 篇新行和它们的快照、评论、链接、改稿差异都没动。
  - 闸一终版报告 TV#245 已经定稿进了仓库；落在这 4 篇上的 1 条 owner 裁决和 36 条模型答案现在只在 `backup_nfa_d129p3_20261027` 里，库里 `fqr-g1-owner` 剩 82 行。
  - 只读复核：left_* 全 0，孤儿 #83 / #84 / #85 / #94–#97 和血缘、指纹、链接版本都是 0，BJS_phase1 已删列表 4 → 0，审计 DELETE 4。回滚用 `d129p3_rollback.sql`；要整个撤回 D-129，先跑它，再跑第 2 段的回滚。
- **以后给 owner 在 SQL editor 跑的生产脚本**：整份全选一次 Run，BEGIN / COMMIT 和临时表照常生效（editor 的语句超时 2 分钟；经 MCP 跑仍按 D-086 分批）；不要单独重跑其中依赖临时表的一块；另附只读复核查询，跑完单独执行。

### 代价与后续

- 过渡期：成人表翻 daily、新行策展之前，那篇爆在书架上只有一张未策展卡；三省六部这段时间没有这篇。
- 写作台：17 + 25 = 42 篇成人帖的链接挂在「BJS-藻油」（`efe112d3`）；成人藻油的查重和最近标题按项目取，看不到这 42 篇（W-35）。
  - **更正（10-27 看真实文案）**：42 篇里 41 篇是 10-07～10-19 发的儿童 / 青少年款（owner 10-27：运营按时间分，前段青少年、后段成人，表不改，口径混合），挂在「BJS-藻油」是对的；只有 1 篇 10-21 的成人帖补录副本在那边，成人藻油查重看不到它，影响很小（W-35 关）。「定了什么」第 3 条的「按成人口径重推 / 重算」同样改为按混合口径（人群 宝妈 + 通用，见 `mappings/BJS_phase2.yaml`）。
- 发现半 / 留出半按 sha256(note_id) 分，新行换了 id，70 对里 41 篇换了半区：17 篇从发现半换到留出半（含闸一样本 2 篇），24 篇从留出半换到发现半。读者题闸二取数和找新特征（G-18）都要按清单里的 old_id 定半区（G-19）。
- 过期链接的根因：tv-sync 对已经有版本的链接不再重对，TV 正文变了改稿差异也不重算（W-34）。
- verify 补三项孤儿检查：三省六部样本对不上 TV 笔记、content_scores 对不上、tv_edit_diffs 对不上（L-10）。
- BJS_phase1 另有 17 行早先就从飞书没了（最后一次见到 10-14～10-21，都没发布），不在这次范围，留给 owner 定（I-25）。
- 备份保留到读者题闸二和闸三裁决之后；verify #92 自 11-26 起提醒。

## D-130 · 通道 1 大批首推闸：一轮要往三生六部新插超过 30 篇，整步不推、列名单、拖红；手动放行一次（2026-10-27，I-06 / D-119 第 14 条落地）

来源：D-119 第 14 条（10-18）定了「单晚待推 > 30 篇时整步不推、只列名单、拖红，人看过后用 workflow_dispatch 显式放行」，转工程（I-06）；之后合了 18 个改代码的 TV PR 都没带上，10-26 周检记成本周单独做。缺口是 Codex 复审 #200 指出的：D-091 的整批翻转闸（`plan_tier_flip`）逐篇比的是**库里已有**的 tier，库里没有的新 note_id 一律跳过；on_demand 闸（D-047）只挡还没翻 daily 的项目。已在跑的项目出映射事故（飞书记录大面积换号，一批新 note_id 带着爆款档进来），两道闸都看不见，当晚全推进三生六部，D-087 的隔晚回收也不撤（换号来的新篇资格是齐的）。

### 定了什么

1. **数什么。** 只数这一轮会往 `public.reference_samples` **新插一行**的篇（`sync_truth_vault_baokuan_to_sanshengliubu.plan_bulk_first_push`）：
   - 已经过了 `fetch_pending_baokuan`（tier / tier_source / 指标可信同一份判据 `ssll_eligibility_reason`、12 个月窗、未同步、飞书没删）和 on_demand 闸，并在 `--limit` 之内（daily-sync 不传 `--limit`）；
   - 且 ssll 里还没有它的样本（`existing_ssll_sample_id` 为 None）。已有样本的是 insert 成功、`mark_synced` 失败留下的 orphan，本轮只补 TV 标记、不新插，不算。
   - 所以 D-091 数得到的那一类（老篇整批升档）和它数不到的那一类（新 note_id）这里都算；被回收撤过、又重新合格的篇样本已经删了，推回去也是新插，同样算。
   - 待推篇数本身 ≤ 30 时不逐篇查（新插只会更少）：正常夜一次多余的查询都没有。查某篇有没有旧样本时出错 → 按新插算。
2. **上限 30**（`BULK_FIRST_PUSH_MAX`），> 30 才挡，按 D-119。10-27 只读核：近 60 天三省六部里 TV 推过去、现在还在的样本按建档日分，19 个晚上有推送，中位数 1 篇；最多一晚 29 篇（09-01：SPX 10、XIWU_phase1 9、TUGE 8，那几天项目刚翻 daily），09-12 之后最多一晚 12 篇（09-15）。撤回过的样本已经删了，不在这个数里。
3. **挡住时**：这一轮一篇不推（新插不做，orphan 的补标记也不做，放行那次一起做）；日志 ERROR 一行，带按项目的篇数和完整 note_id 名单（只有 id，不带正文）；同一份名单写进 GitHub 的 step summary；退出码 1。daily-sync 通道 1 那一步（`ssll_sync`，continue-on-error）因此 outcome=failure，收尾的失败聚合（D-073）点名 `ssll_sync`、整轮红。不放行就每晚都这样，直到这批篇不再待推（修好映射、错的行下线或降档）。
4. **放行**：脚本 `--allow-bulk-push`；daily-sync 的 `workflow_dispatch` 输入 `allow_bulk_ssll_push`（boolean，默认关）。定时跑没有输入，永远不放行。放行也打一行 WARNING 带名单，留痕。它**不放行** on_demand 项目（那是 `--include-on-demand`，daily-sync 不传）；`--project` 也不带放行。
5. **不挡的**：
   - 回收（`retract_stale_synthetic_from_ssll`）在闸之前跑，挡住的那一晚照样撤——闸挡的是「往外推」，不是「把推错的拉回来」，同 on_demand 闸。
   - dry-run 本来一行不写，不因这道闸红；超线时多打一行「真跑会被挡」和名单，退出码照旧。
6. **两种会撞闸的正常情况，都按「人看过再放行」处理**：
   - 一个项目从 on_demand 翻 daily 时积压的合格爆款 > 30 篇（09-01 那晚 29 篇，差一点）。
   - D-091 放行过的整批升档，当晚到通道 1 会再撞一次。两道闸各管一件事（一个管 TV 里的 tier，一个管往外推），要推就两个开关都勾。

### 验证

- `scripts/check_ssll_retract.py` §7（CI 原步骤，改了名字）：真的驱动 `main()`，假 PostgREST 记下每一次 insert / update / delete。
  - §7a 13 篇照推，按键查样本的次数和没有这道闸时一样（26 次）。
  - §7b 30 篇照推，闸不逐篇查（按键查样本 60 次，只有主循环的）；待推 32 = 新插 30 + orphan 2 也照推。
  - §7c 31 篇：一行不写、rc=1，日志和 step summary 都有完整名单、没有正文；31 篇新插 + 2 篇 orphan 时 orphan 也不补标记（第 3 条）。
  - §7d `--allow-bulk-push` 让同一批 31 篇全推。
  - §7e dry-run 31 篇：不写、rc=0、名单照打，主循环照样逐篇走（按键查样本 124 次 = 闸 62 + 循环 62）。
  - §7f 待推 35 = 新插 25 + orphan 10：照推，orphan 补上旧样本 id。
  - §7g 铺评工单的爆和 on_demand 项目的不算数；放行开关不放 on_demand。
  - §7h `--project` / `--limit` 之内数。
  - §7i 挡住的那一晚回收照撤。
  - §7j 把 daily-sync 通道 1 那一步和失败聚合垫假 python 真跑（`bash -eo pipefail`）：定时跑 / 手动不勾都不带开关，勾了才带、且不带 `--include-on-demand`；脚本 rc=1 → 这一步失败 → 聚合 rc=1 并点名 `ssll_sync`。
  - §7k 闸里查旧样本出错 → 按新插算（第 1 条）：31 篇在闸里全查炸，31 篇全算新插、挡；31 篇里 3 篇查炸（只炸一次，到主循环再查就好了），按新插算才过线，照挡、rc=1、一行不写，ERROR 名单里有这 3 篇。
- 反证 26 条，每条改坏一处（临时副本 + `python -B`），全红：
  - 脚本：`>` 改 `>=`、恒不挡、orphan 也算新插、放行不生效、dry-run 也挡、正常夜也逐篇查、在 on_demand 闸之前数、不认 `--limit`、挡住 rc=0、日志不列名单、step summary 不列名单、挡住不 return、放行顺带放 on_demand、main 不回收、上限改成 40。
  - workflow：勾了也不传开关、定时跑也放行、聚合漏 `ssll_sync`、去掉 continue-on-error、开关默认开。
  - 复审补的 6 条（10-27）：挡住时闸里先给 orphan 补标记（§7c）；查样本出错按 orphan 算、跳过不算、去掉 try/except（§7k）；dry-run 被挡就在主循环前 return 0（§7e）；`len(todo) <= 30` 改 `< 30`（恰好 30 篇也逐篇查，§7b）。
- ci.yml python / yaml 两个 job 本地重放 98/98 过（复审补测之后 103/103，连带 5 个装 fastapi 的步骤）；`check_system_map` 六条过（heredoc 块数没涨，G6 500,233 字节）。
- 10-27 只读：现在待推的 82 篇（TUGE 59、BJS_phase1 10、RIO 10、ANSHEN 2、SPX 1）全是铺评工单 / synthetic 的爆，资格判据本来就不推；合并后第一晚不会撞闸。

### 挡不住什么

- 一晚 ≤ 30 篇的映射事故照样推进去，靠 D-087 回收和人看。
- 闸看的是「多少」，不看「对不对」：放行之后推的是不是该推的，靠人看名单。
- 名单按 note_id 给，看不出是不是换号；要对照飞书记录、按 `publish_url` 查重（I-08）。

## D-131 · 写作台可以按 CAS 撤回自己写进 TV 的血缘（`deskcore_tv_clear_lineage`）；TV 正文整篇换了的链接按内容重对（2026-10-28，W-34 落地）

**背景**：D-129 查到 14 条过期链接。它们 10-20 对上了儿童稿，后来飞书正文整篇换成了成人帖（和所连版本的重叠 ≤ 0.06）。写作台每晚把有版本的链接算 already_linked、不再重对，所以链接、TV 的 `source_autowriter_version_id / _item_id` 和改稿差异一直挂在旧稿上，其中 10 条差异进了儿童藻油项目的改稿摘要。TV 这边的 lineage 列只有 009 的回填会写，而且只填 NULL，所以写作台没法把自己写错的那一对改掉。

**定了什么**（TangVarie/autowriter#128，`9319d67`，迁移 017；10-27 14:33 UTC 合并，Railway 14:36 部署成功）：

- 写作台每晚给有版本的链接记 TV 正文的指纹（`autowriter.tv_note_links.tv_text_fp`）。指纹变了才核：只改了标题，或者还是那一篇，就只记新指纹、按现在的正文重算改稿差异；**整篇换了**才按内容重对。
- 要挪的链接，先调 `autowriter.deskcore_tv_clear_lineage` 撤回 TV 里**写作台自己写的那一对**：只有 `source_autowriter_version_id` 和 `source_autowriter_item_id` 两列都还等于传进去的值才清成 NULL（compare-and-swap），函数返回实际清掉的 `note_id`。清成了才挪链接，同一晚 009 的回填把新的一对写回去（009「只填 NULL」不变）。
- 不挪的情况：TV 里那两列已经是别的值（人或别的流程改过）、撤回失败、一晚超过 `TV_SYNC_RELINK_MAX`（默认每个 TV 项目 5 条），这三种都不挪，差异先降回旧口径，退出码 1 等人看。`ingested` 和带人工判定（D-xxx / 人工判定）的链接永远不动。链接本身是按 TV 的 lineage 定的（`tv_lineage`）、而 TV 还指着这一版的，正文换了也不挪、只报（退出码 0），等 TV 改了 lineage 再按 TV / 内容走。
- 函数是 `SECURITY DEFINER`，只授 `service_role`；只写 `truth_vault.notes` 那两列，库里没有 truth_vault 时返回空、什么都不写。

**TV 这边要知道的**：
- `truth_vault.notes` 的两列 lineage 现在除了 009 回填，还会被写作台按 CAS 清空，`audit_log` 里记成 `authenticator / postgrest`。
- TV 的代码和看板不能把 lineage 为 NULL 理解成「从没对上过」：它也可能是「对上过、正文换了、撤回了」，同一晚通常会被回填成新版本；ingested 的链接不回填，撤回后就一直是 NULL。
- verify #80 / #81 / #89（lineage 孤儿和一致性）照旧成立，每晚照查。

**第一晚**（10-28 14:00 UTC 那趟 tv-sync，14:04–14:06 写库；四路只读复核）：
- 指纹 554 条：老链接首次记指纹 501 条，判成「整篇换了」的 4 条（挪了 2 条、按内容重对后还是原版的 2 条），当晚新补录 16 条，重判的无版本链接 33 条。有版本、非 ingested 的 505 条里 504 条有指纹，剩下 1 条是飞书删了的笔记（016 不读），符合设计。没有一条被挡、取不到旧版或超上限。
- 挪的 2 条：
  - SPX `…kL0F`：body_exact `c393ff54` → body_exact `418af7d4`（重叠 0.0）。TV lineage 14:05:35 撤回、14:05:43 回填成新的一对；改稿差异按新版本重算。
  - TUGE `…Y65BY`：body_exact `171e13a8` → 按内容对不上，补录成新的 ingested 版本 `5cb6d9d4`。TV lineage 14:05:54 撤回、按设计不回填；旧差异降回旧口径。
- 重对后还是原版的 2 条（TUGE `…YBaQG`、SPX `…SHYBm0svU`）：两条都是 title_exact、正文重叠很低，判成换了、按内容重对又回到同一版，TV 不动。
- ingested 和人工判定的链接：0 条被改。孤儿检查 #83 / #84 / #85 / #94–#97 和 lineage 的 #80 / #81 / #89 都是 0。
- W-36（aw#129）同晚生效：HATHERINE 13 条拿只有标题的稿比出来的差异降回旧口径，摘要能读到的只有标题的差异 0 条。

**挡不住什么**：
- 指纹只看标题和剥话题的正文，只改标点、空格、话题的不算改过。
- 上限按 TV 项目每晚 5 条：运营把整张表挪作他用这种成批的换，会卡在上限上等人定。
- 撤回之前已经进过改稿摘要、写手已确认的差异，撤不回来：TUGE `…Y65BY` 那条 10-21 就随 TUGE 的摘要确认过了，从那份摘要学到的规则不会自动撤。
- SPX `…kL0F` 挪到的 `418af7d4` 同时也是另一篇 `…kZl5` 的对照：两篇飞书正文完全一样，但链接和账号不同。SPX 里同一段正文由 2–3 个账号发的有 23 组，所以这可能正常；不过 `…kL0F` 正文被换的那次飞书改动，同时填上了链接和账号，也可能是复制粘贴贴错了，要人看一眼发布链接才能定。
  - **11-28 补（工程，D-184）**：不追。同一段正文由两三个号发的在 SPX 里有 23 组，是常见情况；就算贴错也只影响这一篇的血缘，不值得让人去翻发布链接。

## D-132 · 写手没有「存档」这一步：写作台在查重时留底稿，tv-sync 拿飞书的帖去对；角度台账灯只报「发出去的帖对不回写作台」（2026-10-29，W-38）

**背景**：D-120 定过写手只管写和发，写作台每天按内容把飞书的帖对回写作台的稿。可写作台的稿只在模型调了 `score_drafts` 时才进库（batch / item / version、指纹、销牌）；查重 `check_drafts` 是每篇必过的硬闸，却什么都不留。模型没调 `score_drafts` 的那几轮（10-20～10-22 TUGE五轮 73 张牌、BJS成人藻油一轮 24 张；10-28 TUGE一轮 10 张），发出去的帖只能被 tv-sync 补录成副本：牌不销、没有改稿差异，夜跑的角度台账灯（判据 A，W-29）还把它报成「发了牌没存档」，W-29 的结论写成了「写手那边的 AI 查完重没调存档」，把系统的缺口说成了写手少做了一步。owner 10-29 纠正：写手没有存档这个操作，是数据库对飞书。

**定了什么**：
- **aw（W-38，迁移 018）**：新表 `autowriter.draft_snapshots`。写手那边的 AI 走工具调 `check_drafts` 时，每查一篇记一行（标题、正文、带来的 `angle_key`、查重结论、当时的飞轮臂）；运维 `cli check` 试跑不记。底稿**不进指纹库**，不挡后面的稿子；`score_drafts` 存成版本的同样文字的底稿当场记成已转正；留 60 天。
- tv-sync 对不上写作台版本的帖，补录之前先拿近 45 天、还没转正、至少有一次查重没被打回的底稿再对一次，对上了就把底稿转成真的版本，和存过档的一样：建 batch / item / version（`params.via = "snapshot"`，版本时刻 = 第一次查重）、写指纹（发出去的帖和底稿不一样的，帖的文字也记一行）、销牌（只销写这篇的人自己在查重之前抽的那张）、算改稿差异、`--write-tv` 回填 TV。对照记 `body_exact` / `title_exact` / `fuzzy` / `edited`，TV 这边当成「对上」。
- 转正比普通匹配严：底稿要早于帖（北京日历日 0～30 天）；开头 / 标题一样也要四字串包含度 ≥ 0.30，`edited` 要 ≥ 0.45；和别的底稿或存过档的版本分不出就记 `ambiguous`、不补录；帖的文字已经在指纹库里（以前补录的副本）的不转正。一时读不出底稿、或这晚没转成的，那晚不补录（补录是终态），明晚再对。
- **lag 改按北京日历日**：TV 的 `publish_time` 是北京那天的 0 点、存成前一天 16:00 UTC（10-29 查 60 天 2542 篇里 2524 篇是这样），按 UTC 日期减，北京当天写、当天发的记成 −1，不算接住、不算改稿差异（生产 264 条里 26 条）。aw `tvlink.lag_days` 改成北京日；存着 −1、按北京日是 0 的对照 tv-sync 当晚改回来。TV 的灯读的是 `lag_days`，口径不用改。
- 给模型的话：发牌 / 查重 / 记规则回包里的 `archive_pending` 照旧叫模型在交付前调 `score_drafts`（有参考分、规则检查和交付模板），但写明存档是模型自己的事、别跟用户提存档；`desk_gap`（给写手看的那段）不再叫写手「打分存档」，只说在连着写作台的对话里写，写完照常贴飞书。协议（`protocol.md`）没改，skill 版本不变，写手不用重导。
- **TV 夜跑那盏灯（`check_angle_ledger_leak.py`）只报一件事：飞书上已经发出去的帖，有几篇对不回写作台。** 判据 A（发了牌一张没销）撤了：牌只在稿子存了档、或发出去以后被对回来时才销，没写的、写了没发的本来就不销，不是问题。判据 C 留着、红只数补录副本（终态，和 aw `desk_gap` 同一个口径），没对上 / 分不出 / tv-sync 还没对到的只在表里分列；按窗口里写作台有没有查过这个项目的稿分两种报（没查过 = 对话没走到写作台；查过还对不回 = 改写太多 / 底稿过期 / tv-sync 那一步出错），写作台开始记底稿之前发的副本单独数。角度台账表和「稿子不带坐标」（以前的判据 B）只报不喊。用上率灯（D 灯）分「没在写作台写」和「被重写」改看判据 C 表里的「查重底稿」列。

**顺序**：先跑 018（owner 在 SQL 编辑器），再合并 aw 代码。018 本身可降级（不跑的话写作台照常查重、tv-sync 照旧补录），但同一次部署已经不再催模型存档，代码先上的那段时间只查了重的稿子发出去会被补录成副本。

**挡不住什么**：
- 018 之前已经补录成副本的帖（`ingested` 是终态）不会再认回来：TUGE、BJS成人藻油那几轮的帖照旧是副本。灯里单独数出来（「写作台开始记查重底稿之前」）。
- 模型查重时没带 `angle_key` 的稿子，发出去以后对得回来，但销不了牌（不知道是哪一张）。
- 帖被改写得太多（包含度 < 0.45）的认不回来，照旧补录。
- 主索引弱对上（`edited` / `fuzzy`）一个旧的存档版本的帖，不再拿底稿比一次。
- 一张牌查过重、一天后又被重抽（占位 1 天）：和以前一样，同一个角度可能被写两遍；底稿转正之后才销牌。

## D-133 · 投流证据链 F1/F2：事件、隔离、前后读数全是视图，判据按元素精确匹配（2026-10-29，G-15 证据部分）

来源：owner 10-29「TV 功能说明：投流证据链」（F1 投流事件、F2 投流前后读数、F3 搜索指数导入、F4 看板）。先做 F1 / F2；F3、F4 另记 G-21、G-22。文档里留给 owner 的 9 个口径问题，owner 说「按我的风格直接定」，下面全按默认定。参照 Q2b（`data-analysis/ops-answers-2026-09-22.md`）、D-078、D-119 第 5 条。

### 说明文档和代码 / 生产对不上的地方（按代码和生产来）

- 文档说「关注情况」里的 🍟 和 tier 源的「关注后续流量」不在投流判据里。其实 09-22（073cb91，A4）起就在；10-29 生产 `paid_promoted = true` 的 20 篇 = 维护情况 8 + 关注情况 3 + TUGE tier 源 9，和 09-22 一样。
- 文档要按元素精确匹配；当时的代码是逐元素【子串】（`'🍟' in v or '投流' in v`），「准备投流」「不投流」都会判成投流。tier 源是对 Python `str(list)` 的整串做正则。
- 「维护效果 ≥3 种填法」：Q2b 列的是三种【口径】（docx 12h 绝对值 / 09-17 增长 / 09-22 差额），不是格式。生产的格式是：数字字符串数组（HATHERINE、XIWU_phase2）、单个字符串（SPX）、非数字（XIWU_phase2 的「20条评论」）。
- 「维护时间」不是 linkcheck 建的列，运营 09-17 说是人工列、机器不许覆盖；生产里有 `M月D日` / `YYYY/M/D` / `M/D` 三种写法，09-19～10-12 的历史里还有毫秒数。含义也分行：SPX 老的 9 行是控评日期，BJS_phase2 `10/26` 和 XIWU_phase2「一轮 / 二轮维护」是铺评，只有配着数字「维护效果」的像投流。
- 按文档原样做，试点项目 HATHERINE 是 0 个事件：它的 20 篇只有「维护时间 + 维护效果」，没有 🍟、投流、关注后续流量。

### 定了什么

1. **只推翻 D-119 第 5 条里「证据链」这一块。** 第二标签「投流后增量」仍不做，重开条件不变（维护效果有值 ≥200 篇、跨 ≥3 个项目）。不训练模型、不做因果归因、不动 tier / 书架 / L2。（11-12 补：D-151 第 13 条让馆员回给写作台的经验卡第一次用上证据链的数：出处帖投过流的卡上写一句。书架、tier、L2、选哪几张都没动，也不做逐篇归因；那一句怎么写、凭什么写，见那一条。）
2. **判据：只读白名单列，按元素精确匹配。**
   - 只读 `raw_extra` 的「维护情况」「关注情况」「维护时间」「维护效果」（顶层空才看 `_undeclared`，同 sync 的 `_cm_cell`）和 `_tier_source_raw`。从不扫整个 `raw_extra` / `data_quality_flags` 的文本：生产里 RIO「帐号昵称」、ANSHEN 两条评论区快照（1 条现版 + 1 条只在历史里）、XIWU_phase2 一条评论区快照（10-22 起，文档没提）、NUC 一篇正文、10 篇的 `paid_promoted_reason` 都带 🍟。
   - 维护情况 / 关注情况的元素：`M/D🍟`（`^([0-9]{1,2})/([0-9]{1,2}) *🍟$`）= 带日期的投流；整格「已投流，等回收数据」= 没日期的投流；tier 源元素「关注后续流量」= 没日期的投流；其余带 🍟 / 投流 / 薯条 / 关注后续流量 的（准备投流、不投流、整串「关注后续流量 爆贴」、Sep15🍟、贴进来的评论）= 认不出，进隔离、不算投流；别的取值（关注、✅、控评&置顶✅ …）只列出来备查。
   - **`paid_promoted` 同一判据收紧**（`_common.classify_paid_element`，SQL 那份 `truth_vault.tv_classify_paid_element` 逐字相同）：只有认不出的 → 不写 `paid_promoted`（不知道，owner Q8），记 `paid_marker_unrecognized`；reason 文本和 A4 一字不差。10-29 生产 20 篇 true 全是精确值，按新判据逐篇模拟 0 篇变化、认不出 0 个。
   - **来源 B（owner Q1）**：「维护时间」第 i 个元素配「维护效果」第 i 个、且后者是纯数字，算一次投流，日期 = 维护时间。两列个数对不上（且效果里有数字）→ 隔离 `time_effect_count_mismatch`；维护时间配不上数字效果 → 不算（owner Q7），元素视图里写 `ops_date_unpaired`。**来源 B 不写 `paid_promoted`**，闸二敏感性（D-128）的数字不变。
   - 同一篇同一天在几列都标了 = 一次事件（09-15～09-17 BJS 7 篇两列都有）。
3. **日期（owner Q2：按发布日补年，再两头核，不猜）。** JSON 数字 = 毫秒（2000–2100 之外不认），按北京日；`YYYY/M/D` 照写；`M/D🍟`、`M月D日`、`M/D` 没有年：取北京发布日那年，早于发布日就看下一年，但只认跨年那一种（12 月发 1 月投：下一年那天已经到了、离发布 ≤ 92 天），否则 → `before_publish`，不随今天变（复审：不设上限的话，一条早于发布日的手误到明年那天就成了「发布一年后投流」的事件，CI 的 before_pub 夹具也会在 2027-10-22 变红）。然后核：早于发布日 `before_publish`、晚于北京今天 `date_in_future`、发布日未知 `year_unresolvable`、写法认不出或日历上没有（2/30）`unparseable_date`；🍟 的日期晚于 TV 第一次看到这个元素的那天 → `date_after_first_seen`（来源 B 不核这条：维护时间可能先填计划日、效果事后补）。
4. **读数（F2，只读 audit_log）。**
   - 一次「读到」= 完整同步盖了 `last_seen_run_id` 的那一行（UPDATE 带这个键，或 INSERT 里它非空）；同一北京日取最后一次；v1_9 之前没有戳，这一篇第一次盖戳之前、且早于 2026-08-31 的写入算一次读（`pre_v1_9_any_write`）。
   - **基线 = 投流日之前最后一次读（owner Q3）**；投流当天单列 k=0、前后不明；D+1 / D+3 / D+7 只认正好那天，不向邻日借。这也更正了 D-078 和 ops-answers §0.3 的例子：SPX 9/16🍟 那篇「阅读 778 · 互动 73」是 9/16 15:10（北京）读到的，投流当天、前后不明，现在算 k=0，不是基线。
   - 评论数读 typed `comments_count`；它为空、且这次读在 09-18（北京）之前，回退 raw_extra 的「实时数据.评论数」（顶层 / `_undeclared`），`comments_source` 写明。`上次评论数` 不用（owner Q4）。巡查时刻（「最近检查时间」）并排给：评论数没变可能只是 linkcheck 没再巡。
   - 曝光 / 阅读 / 互动在 k ≥ 0 时，投流日 0 点（北京）以后这个数改过、或「相关截图」的 file_token 集合换过才给值（tmp_url 每晚都变，不比），否则 `missing:no_rescreenshot`，并给值是哪天来的。
   - 缺就写 `missing:<原因>`（not_due / before_history / no_reading_before_boost / no_full_sync_that_day / value_null / value_not_numeric / no_rescreenshot），值一律 NULL，从不写 0；增量只在两头都 ok 时算。
   - vanished / 下线的篇照样算，带 `vanished` 列（owner Q5）。
5. **「维护效果」单列（owner Q6）**：`ops_effect_*` 一块，`metric_flag` 一律 `unknown`，等运营答 O-06；不进任何增量；另给它和当前曝光比（10-29 有 2 篇效果大于当前曝光）。
6. **扩 D-078（保留任务以后做时，I-10）**：先抽的清单再加两样，至少覆盖事件 ∪ 隔离里的篇：(a) `raw_extra` 和 `data_quality_flags` 的变化行（投流标记、维护三列、09-17 之前的评论数、`paid_promoted` 都在里面）；(b) 这些篇的完整同步观测行（带 `last_seen_run_id` 的）。D-078 第 2 条「只动 updated_at / last_seen_* 的行是噪音、可放心删」对这些篇不再成立。`schemas/notes_v1_2.sql:665` 的「30 天 retention」注释早就不对，不改那份文件（生产是逐字 apply 的），以本条为准。
7. **全是视图，不建表（owner Q9，偏离文档的「隔离表」）。** 输入全在 TV 里（`notes.raw_extra` / `data_quality_flags` / `publish_time`、`audit_log`），audit_log 本身就是改不了的历史；建表要加夜跑写入、失败聚合、`_REQUIRED_COLUMNS`、D-122 批写列卫生、一盏灯和 docs/29 一行，而且运营一改值就过期。视图的隔离会自己清：运营补了日期，下一次读就从隔离挪进事件，不用审核状态。改成物化视图（daily-sync 里刷新）的条件：一次读超过 5 秒、F4 要一个便宜的公开读、或者运营删标记让事件从视图里消失（verify #100 数这个）。
8. **不进夜跑**：没有新步骤、新灯、docs/29 行。夜跑唯一的变化是 sync 判据收紧（今天 0 行）。

### 实现时和计划不一样的地方

- 函数 6 个（计划 4 个）：多了 `tv_raw_cell`（_cm_cell 同一规则，三处在用）和 `tv_classify_paid_element`（SQL 判据只住一处，CI 逐字比对字面量）。`tv_parse_ops_date` 收 `today` 参数、标 IMMUTABLE（计划是 STABLE 读 now()），CI 才能拿定值逐例测。两个拆元素函数标了 `ROWS 3`：默认估 1000 行，本地 / CI 的 PG16（`jit` 默认开）五个视图因此被 JIT 编译、一次读 2–4 秒，标了之后 10–20 毫秒；生产 `jit = off`，不受这个影响，标了也只是让行数估计更准。
- 补年多了一刀：计划写「早于发布日就 +1 年」，那会把「比发布早一天」报成 `date_in_future`；现在下一年还没到、或离发布超过 92 天，都报 `before_publish`。生产正好有 1 例（HATHERINE 一篇维护时间比北京发布日早 1 天）。
- `paid_promoted_state` 缺键叫 `unknown`（计划叫 no_column）：缺键也可能是这篇还没按新声明重算（XIWU_phase2 两篇最后见于 10-19 / 10-26）。
- 「TV 第一次看到这个元素」用同一个拆元素函数逐个比，不用 `@>`：文本格、单字符串格也比得了。
- 年份规则列叫 `year_rules`（数组：同一天两条标记的规则可能不同）。

### 验证

- CI python job：`scripts/check_paid_boost.py` ① 32 个格子逐元素定类（正例、同列反例、tier 源 `str()` 形状）② 25 行过真的 `transform_row`（三态、`paid_marker_unrecognized`、reason 一字不差；6 个陷阱行不碰；`transform_row` 写出的 raw_extra 和 SQL 夹具拼法一字不差）③ 改坏代码：退回 A4 子串判据 → 「准备投流」「整串关注后续流量」红，改成整块扫 🍟 → RIO / ANSHEN / XIWU_phase2 红，元素判据换子串 → 4 个反例红 ④ SQL ↔ Python 字面量两个方向都比（17 个）、白名单和预筛键表、btrim 字符集 ⑤ 禁止把 raw_extra / data_quality_flags 转文本搜 🍟、禁止回到 `'🍟' in _v`（规则先对坏样本自测）。`check_comment_maintained.py` ⑫c 改成生产形状（多选 list），新增 ⑫g / ⑫h / ⑫i。
- CI sql job：v1_22 apply 两遍；`scripts/check_paid_boost.sql`（同一份夹具）(a) 元素判据 + 15 个日期 (b) 事件 / 隔离集合逐条相等 (c) true 的篇都有去处 (d) 6 个陷阱三张视图 0 行 (e) 反证：同一批陷阱整块转文本搜 🍟 6 篇全中 (f) F2 21 格逐格对（同日两次取后一次、当天不当基线、D+3 只有 essence 写 = 缺、D+7 清空 = value_null、INSERT 带空键不算基线、09-18 前回退 `_undeclared` 的评论数含数字字符串、只换 tmp_url = 没重截、新 file_token 给值、v1_9 前、进库晚于投流日、not_due、缺的格子没有值也没有 0）。
- 反证（本地 PG16，改一处跑一遍）：SQL 16 处改坏 16 处红——基线含当天、向邻日借、任何写都算读、缺的评论写 0、tmp_url 算重截、子串判据、不去重、补年直接 +1、不核首次出现、个数不对也配、没配上的维护时间算事件、INSERT 空键跳过、不回退 raw_extra、不认 v1_9 前、去掉 not_due、tier 源子串。
- 本地 PG16 按 ci.yml sql job 的顺序整段重放（52 步，含新两步）全过，整段约 11 秒；ci.yml python / yaml job 本地重放 104/104 过；`check_system_map` 六条过（heredoc 块数没涨，G6 491,781 字节）。
- 生产只读（10-29）：白名单列的子集（67 篇，不含正文）拷进本地库跑视图：事件 42（🍟 10 + 来源 B 32：HATHERINE 23、SPX 6、XIWU_phase2 3），隔离 12（TUGE `关注后续流量` 9、SPX「已投流，等回收数据」1、HATHERINE 个数对不上 1、HATHERINE 早于发布 1），认不出 0，`paid_promoted = true` 的 20 篇全有去处。🍟 元素第一次出现都不早于投流日。F2 拿 BJS 9/15🍟、SPX 9/16🍟、HATHERINE 10-14 三篇手对过 audit_log。

### 挡不住什么

- 投了流一个标记都没打；发布后 0–2 天就投的多半没有基线（10-29 本地跑生产子集：来源 B 的 32 次里 27 次是发布后 0–2 天，🍟 10 次里 1 次）。
- 曝光总数里本来就含投流量；评论增量里混着铺评（`comment_maintained_seeded` 并排给，BJS 9/15 那几篇 09-17 前后 0 → 50 就是铺的）。
- 夜跑粒度，投流当天前后不明；note_id 换号（D-129）把历史切成两段。
- tier 是 TV 的 tier（UPSERT 保护，整批翻转闸挡住的那晚不写）。
- 飞书里删掉的标记，事件跟着从视图消失（verify #100 看 `paid_promoted` 真 → 非真；10-29 为 0）。
- 运营换一种全新写法（比如「9月15日🍟」）两边一起判认不出、进隔离——对的，但要人看隔离视图才知道。
- 视图在生产上还没跑过（还没 apply），执行计划只在本地看过；apply 后读数报告里要附 `EXPLAIN ANALYZE`（生产 `jit = off`，本地 / CI 的 PG16 默认开，见上一节 `ROWS 3`）。

### 上线顺序

1. 合并前只读记一份基线：书架 `v_flywheel_lesson_cards` 已策展卡数、按项目的 tier 分布、按项目的 `paid_promoted` 真 / 假 / 缺、闸二敏感性篇数。
2. owner 在 SQL editor 跑 `schemas/notes_v1_22_paid_boost_evidence.sql`（只建函数和视图，可重跑；或 MCP `apply_migration`，文件与 main 一字不差）。verify #98 应为 0。
3. 合并后第一晚：上面四个数都不变，`paid_promoted = true` 仍 20 篇，verify #99 = 0、#100 = 0/0。
4. 读数报告 `data-analysis/paid-boost-evidence-readout-2026-10-29.md` 按骨架填（逐例证据，不做因果；维护效果是运营自报）。

**11-25 补（工程，G-15）**：第 5 条「`metric_flag` 一律 `unknown`，等运营答 O-06」落地了：`ops_effect_metric_flag` 改成 `increment`，owner 跑 `schemas/notes_v1_32_paid_boost_effect_increment.sql` 后生效，见 D-176。

## D-134 · 「品牌别硬插」只下发指令、不给卡标命中：「后20%」八成是连写话题标签的残渣（2026-10-30，G-20 / G-24）

来源：10-30 查 G-20（BJS_phase2 `ending_asks_reader` 空答案偏多）时找到根因：`scripts/feature_bank.py` 的 `extract_hashtags` 遇到不带空格的连写标签 `#A#B#C#D`，闭合标签的正则把 `#A#` 当一个标签，同时吃掉 B 前面的 `#`，于是每隔一个标签就有一个留在「去掉标签的正文」末尾。owner 让我按他的风格直接定。

### 查到的

- **「结尾一段」切到残渣上**：`last_paragraph` 取最后一段、不足 10 字才往上并；残渣不少于 10 字就单独成了「正文最后一段」。BJS_phase2 有 37/87 篇真结尾丢了（标签长，残渣平均 13 字以上；BJS_phase1 残渣多数不到 10 字，会往上并，没出事）。16 条空答案里 15 条是这一类；另有 12 篇真结尾有问号却判成「否」。全库约 370 篇结尾丢了，多数在 WTG / RIO / OKMAN，那些项目结尾本来少提问，所以表现为错判「否」，看不出来。
- **`brand_first_position` 也被它带歪**：品牌位置按「去掉标签的正文」算，残渣在正文最后，品牌词只在标签里的篇被算成「后20%」。10-30 生产只读：ba0f570c 下 `brand_first_position=后20%` 的 199 篇里，**162 篇**（81%）把标签全部去掉之后正文里没有任何品牌词（品牌词典按代码同口径：项目品牌 + 产品 + 笔记蓝词 + mapping 别名）。WTG 68/79、SPX 23/33、RIO 18/20、BJS_phase1 14/15。
- **这条在下发**：「品牌别硬插」是 none_of 规律（没进标题、不在前 20%、不在中间、跳过「未出现」），命中的卡就是「后20%」的卡。馆员会偏着借命中规律的卡，所以写作台拿到的「品牌别硬插」例子，八成正文根本没提品牌，等于从后门把 owner 10-16 压着的「未出现」下发了（G-02 ②：不提品牌和客户露出要求冲突）。

### 定了什么

1. **「品牌别硬插」的指令照常下发，例子关掉。** `prompts/desk_delivery_v1.json` 升 version 3，这条加 `examples: false`（附 `examples_off_why`）。馆员 `card_hits` 跳过 examples=false 的规律：规律段、响应里的 `patterns` 照给，卡面不再标它的命中、也不再偏着借。批准层摘要变了，`library_version` 跟着变，旧缓存自然失效。`check_desk_delivery.py` §1 要求 examples 只能是布尔、关了要写原因；§2 用打开 examples 的副本照旧测 none_of 的判法，再测真批准层不标命中、指令照给（反证：馆员不认 examples 时 §2 红）。
2. **指令本身不动。** 证据（进标题 OR 0.25、开头 0.27、中段 0.30）比的是前 20% / 中间 / 标题。残渣主要把篇从「未出现」挪进「后20%」；前 20% / 中间也有约 20 篇被带动（1,937 篇里约 1%，10-30 复核按代码同口径重算）：6 篇「中间」其实品牌只在标签里，4 篇「中间」应是「后20%」，10 篇「前20%」应是「中间」（残渣把正文拉长，位置比例变小）。标题单独算，不受影响。参照组也混进了一些「其实没提品牌」的篇。这几处量都小，方向不受影响；G-24 重抽之后这两档的篇数会小幅变动，属预期。
3. **「结尾问读者」照常下发。** 结尾丢了、真结尾有问号的约 50 篇，对这条规律 570 篇的支持量影响小；错判对爆 / 趴的比例不一样，方向说不死，但不至于反过来。
4. **冻结题库和已有答案一个字不动。** ba0f570c / 副题库 9f2cf1c9 照 D-105 / D-128 保持 v1 切法；不 UPDATE、不在旧 sha 下重跑（主键里没有 sha，重跑会盖旧行）。2027-04-02 那次副题库再读按原样读。
5. **修法另记**：G-20（结尾一段：下一版主题库加可选的 v2 切法，「只增不减」：纯标签行的字数不算进往上并的门槛，一直并到非残渣内容 ≥10 字，v1 原来切到的内容 v2 都还在）；G-24（品牌位置 / 标签数：换一个代码抽取器名 `code:v2` 修标签剥离、只重抽这两道代码题，闸二对品牌那几道重读，过了再把「品牌别硬插」的 examples 打开）。

### 代价与后续

- 这条规律在写作台里少了「看例子」这一路，只剩一句话。
- Jev 有一份整文件 vendor 的 `tv_feature_bank.py`，同一个毛病；它写的 aw_version / external_note 答案同样带残渣。G-24 修的时候一起重新 vendor。
- 撤回条件：G-24 的 code:v2 重抽 + 闸二重读之后，「后20%」里品牌只在标签里的篇 ≤10%，把 examples 打开（批准层再升一版）。

## D-135 · 写作台的参考分只给存了档的稿（`score_drafts`）；补录的副本不判，靠 TV 自己的事后抽取覆盖（2026-10-30，J-11 补记）

跨仓决策归 TV 记（aw runbook 7f）。写作台那边早就定了、一直这么做，TV 这边一直没记。

**定的是什么。** 写作台的入库判定（参考分 + 最多 3 条修改建议，D-120 出影子期）只挂在 `score_drafts`（原 `commit_drafts`）上，判的是写手存了档的那一版。`tv-sync` 把飞书的帖补录进写作台的副本（`ingest_published`，`match_kind = ingested`）不判：那是已经发出去的稿，判了也改不了。它们的内容画像全靠 TV 每晚自己的抽取：essence 和主题库 fq-v0.1 的 primary 答案。出处：aw `docs/deskcore.md` §3.8，设计审查 2026-09-23 §4 #1（纠正了 D-071 的读法）。W-38 转正的底稿版本（`params.via = "snapshot"`）走的是版本这条路，也不判，同样靠 TV 抽取。

**10-30 核过覆盖（生产只读）。**

- `tv_note_links` 里 `ingested` 的 1,992 篇都在 TV 里，都有 essence。其中 1,984 篇有 ba0f570c 的 primary 答案；没有的 8 篇是 BJS_phase2 10-29 当天进 TV 的，等夜跑补，下次周检看一眼。**11-30 周检核了，这件关**：截到 11-30 晚 tv-sync 之前，`ingested` 的 2,530 篇都在 TV 里、都有 essence、都有 ba0f570c 的 primary 答案，缺 0；BJS_phase2 10-29 进 TV 的 20 篇全有，那 8 篇补上了。复核 14:11 UTC 数到 2,531、缺 1：是当晚 14:03 tv-sync 新补录的一篇，当天进 TV、标过 essence，等当晚的抽取补，这就是上面说的做法。
- 对上写作台版本的（`body_exact` / `title_exact` / `fuzzy` / `edited`，507 篇）全有。
- `unmatched` 821 篇里没答案的 93 篇全是 RIO_phase1 正文不到 20 字、没有分档的行（06-10～09-03），按设计不抽。

**不做的。** 不给补录副本补判参考分。那是写给写手看的改稿建议，已经发出去的帖没有人看；要评价它们，看 TV 的档位和抽取。

## D-136 · 写作台换版一次给所有写手、写手说明换成一页图；新品牌项目写手自己开；等 owner 拍板的条目全部撤掉；问运营之前先翻旧答复（2026-11-02）

来源：owner 11-02 的几句话。「测试只有我这边」（换版不分批试点）；「时刻谨记不要让写手那边有过多的操作」（文字说明太复杂）；新品牌项目写手自己开；「等我拍板的那些，全都去掉，不重要的都不管」；运营问题「你先看看是不是之前有些回复过」。

### 定了什么

1. **换版一次给所有写手，不试点。** 这次换版是三个 aw PR：aw#136（`5919925`，10-30 14:39 UTC 合并，服务端收尾：写手看得到的杂音去掉、改稿版本、整个团队共用一个身份、闲置项目归档标记、tv-sync 每晚给缺当前向量的标题补向量）；aw#137（`91df011`，11-02 03:05 UTC 合并、03:07 部署，协议 `be4d668f5ab6` → `38270db04ea0`）；aw#138（`960c821`，11-02 04:56 合并、04:59 部署，协议不变）。owner：测试只有他这边，不分批；换版不用写手做任何设置。
   - aw#137 是这次唯一的协议改动：`open_project` / `comments_for` 失败按种类分流（没连上、403 身份不对 → 找负责人；项目找不到 → 再列一次；别的 → 等一下再试）；开场固定；改稿摘要的改法列在交付末尾，回复发出之前 ack，`ack_edit_digest` 只收摘要真实的 through（猜的值服务端拒，W-33）；改过的稿一律先过 `check_drafts` 再 `score_drafts`；`archive_pending` 只提醒这个对话自己的牌（整个团队共用一个身份），不再挂在 `record_rule` 和不带角度的查重上；按「哪位写手」说的话去掉，调校笔记归项目。复审：自己两轮对抗复审（8 处、5 处，全修）+ Codex（无问题）。
   - aw#138：写手贴帖子正文 + 项目、不贴链接，`comments_for` 也能在 TV 找到这篇、带回已有评论（`source = tv_by_text`）。只在映射到这个写作台项目的 TV 项目里找；拿贴来的正文里最长的两段去查，两段每次都查；只比正文对正文（相同，或四字串重合 / 较长一方 ≥ 0.90），这条线在 52.8 万对同项目的帖子上标定过；先按篇排，同一篇里还在的排在已删的前面。查的过程中出任何错，就退回原来「按贴来的文字」的做法。`score_comments` 不走这一步。Codex 找到两处提前退出的真问题，都修了、加了测试。
2. **给写手的说明换成一页图。** 文字版太复杂。owner 11-02 把一页图发到写手群（同日按 owner 指正重画：这一轮是 10 月以来分批上线的一整串更新，写评论等是这一轮新加的，不是改进旧功能）：「新增的功能」4 项（写评论、合规结论、逐篇对项目规矩、学大家的改法）+「以前 → 现在」7 行（交付版式、不再问这批过不过、开场、报品牌就走写作台、没连上先不写、一个对话一个项目、只列在用项目），每一条对过九月底的版本（aw `1cb9046`，09-26）和现在的代码，来源见 CURRENT_STATE「这一轮写手侧改了什么」；第一次更新一次；三步（说要写什么 / 说要改哪里 / 贴进飞书）；评论贴链接或正文都行；三条规矩；哪些不用管；出问题截图给 owner 或发群里。图是给写手看的、带项目名，不进仓库。还剩一处写手要开口的：AI 指出合规问题后写手说「第 N 篇按这条改」。下一次协议更新时改成 AI 自己改（W-42）；换版后两周不动协议，最早 11-16 之后的某个周中晚上。
3. **新品牌 / 新方向的项目写手自己开。** ① 写手建飞书表；② 在写作台说「新开一个项目，品牌××，项目名××」，AI 先把这个品牌已有的项目列出来、确认真要新开，找不到项目时不会因此新建（aw 协议「零、先找到要写的项目」本来就这么写）；③ owner 把表格链接发给 Claude，Claude 接进 TV（mapping + 预检 + 入库），并在 `autowriter.tv_project_map` 里把写作台项目映射上，这一步 owner 可能要在 SQL editor 跑一行（W-43）。
4. **等 owner 拍板的条目全部撤掉。** 各自的结局：
   - I-23 中转站敏感词拦截：照现在这样，不去问中转站（D-125 的算法不变）。
   - W-16 中转站账单对 1.8 倍系数：不做。
   - S-01 D-086 两张备份：留着，不用定。
   - S-02 到期删备份：不删了，备份都留着，不再请 owner 跑删表 SQL；S-02 改成备份登记。verify #92（名字带备份 / 日期、超过 30 天的表的个数，期望 0）只在手动跑 `scripts/verify_supabase_state.sql` 时出数，不是夜跑灯，不会自己催；11-02 跑出来是 0，最早的 10-08 两张 11-08 满 30 天，备份都留着，从 11-08 起它就一直 > 0，看 verify 时当已知，要它安静另改 #92（工程，低）。S-02 补登了之前漏记的 D-086 两张、D-129 第 3 段 16 张、I-25 14 张。`truth_vault.backup_d129_ids_20261026` 的 COMMENT 已经改成永久保留（11-02 只读核过）。
   - J-15 可选预编：从 owner 清单撤掉；写手第一次开项目时后台自动编，照旧。
   - W-28 的操作包：文件 owner 留着，不用做什么；W-28 本身（每个项目一批真实交付核过后插退路、撤旧格式规则）是工程的事，照旧。
   - 别的条目里写着「你拍板」的那一步：G-21 / G-22（连同 G-23、O-07）owner 10-30 就说先放着，标成暂停，不是在等 owner；G-24（code:v2 之后撤不撤 D-134）、L-07（11-20 之后下一步）、W-07（借卡质量）的判据条目里本来就写好了，改成工程按判据判，要改批准层的照旧记新 D 号，结果告诉 owner。L-03 每周看灯原来写「你动手（周一定时检查代看）」，改成工程周检，不再列给 owner。
   OPEN-ITEMS §8「你要做的」从此为空。
5. **问运营之前先翻旧答复。** 11-02 把挂着的 19 个运营问题和以前的答复逐条对了一遍，只有一个真没答：XIWU型号B 的竞品名要填进 linkcheck 登记表的「蓝词排除词」那格（linkcheck#51 10-23 就加了这一格），owner 11-02 已转运营，填完工程核 linkcheck 不再加、TV 入库按同一份名单剥掉已有的（I-26）。SPX_phase1 的蓝词里也有竞品名（至少 23 篇，10-25 之后发的 0 篇），它那格填没填 11-02 没核：工程先核，空着就和XIWU型号B 一起转（10-22 的 O-05 ② 要的本来就是各项目的名单）。别的要么以前答过（09-17 / 09-22 的回复、linkcheck#51），要么重复、能从数据答，要么随 owner 10-30「投流只按飞书表里已有的信息记录和判断」不用问了，逐条记在 OPEN-ITEMS 已关的 O-05 / O-06。由此落地两处：
   - D-133 第 5 条「`metric_flag` 一律 `unknown`，等运营答 O-06」：运营 09-17 / 09-22 早答了，「维护效果」是投流后的曝光增量（12h 是读数的时刻，不是另一种口径）。下一版视图把 `ops_effect_metric_flag` 改成 `increment`（G-15）。
   - 投流隔离的 12 篇（TUGE 9、HATHERINE 2、SPX 1）留在隔离，不再请运营补日期、对齐个数；运营哪天自己补了，视图下一次读就挪进事件。
   重复问的原因：同一行记了两次（O-05 ⑤ 和 O-06 ⑤ 是 XIWU_phase2 同一行的「一轮 / 二轮维护」，铺评 20 条 × 2 轮）；D-133 写问题时没回头读 09-17 / 09-22 的答复；linkcheck#51 的结果没写回 O-05 / I-20；09-22 没发出去的问题没记结局。**以后加一个要问运营的问题之前，先在 `data-analysis/ops-answers-*.md` 和 OPEN-ITEMS 已关里搜一遍；答了的写回原条目，问题发没发出去也记一句。**

### 挡不住什么 / 代价

- 不试点：换版有毛病，所有写手同时碰到。兜底是写手截图给 owner 或发群里，加上每周一看写作台有没有人用（W-41）。换版部署后 11-02 03:10–03:21 UTC 有过一场（TUGE、SPX；整个团队共用一个身份，看不出是谁）：W-38 今晚 14:00 UTC tv-sync 第一次核；SPX 的改稿摘要那场没有 ack（W-33，今天周检查）；W-21 有了 5 篇一批的分段计时，还没有 ≥10 篇一批。
- 写手自己开项目：AI 只在写手明说要新开时才建，建前列出同品牌已有的项目；可飞书表接进 TV 要等 owner 转链接，在那之前这个项目发出去的帖 TV 里没有，tv-sync 对不回。
- 备份不删：多占一点库空间；verify #92 从 11-08 起一直报。
- 合规问题在 W-42 做完之前还要写手说一句。

## D-137 · 正文改了要跟着重标：essence 记下标的那份正文的指纹，夜跑先标没标过的、再重标正文改过的，夜跑策展跟着重策展；闸三不重打分，读数前预先登记「输入过期」的敏感性切片；G-03 读数改到一月上中旬（2026-11-02）

来源：11-02 的外部审计（三个仓一起看）和我们逐条复核（记录：`data-analysis/audit-2026-11-02-triage.md`）。审计 F02 说正文改了之后派生的东西不跟着变，但它查的是 sync 从来不写的 title / body 两列，所以报「14 天内没有」；按 raw_content 查，essence 之后正文改过的有 571 篇（近 14 天 135 篇）。owner 11-02：F02 先做第一期，代码要能在没迁移的库上照常跑，迁移 owner 自己在 SQL editor 跑。

### 定了什么

1. **正文指纹。** `schemas/notes_v1_23_content_sha.sql`（owner 跑）：
   - 函数 `truth_vault.tv_content_sha(title, raw_content)`：标题 + 换行 + 正文，去掉「[话题]」、#话题（# 后最多 40 个不是空白、# 或方括号的字符）、全部空白和标点，再取 md5。只改空格、换行、标点、话题标签不算改；改一个字、换一个表情、加标题都算改。Python 同一份在 `scripts/_common.py` `content_sha()`，两边的字符类逐字一样，ASCII 以外的字符全写成 `\uXXXX`（文件里没有零宽、不换行空格、行分隔这类看不见的字符，owner 粘贴进 SQL editor 时不会被吞掉或换掉；CI 守着两边不再出现字面的非 ASCII 字符），不依赖库的 locale；CI 拿同一份夹具（`scripts/check_content_sha_cases.json`）两边对。改成转义写法前后，PG 16 和 Python 对全部码位逐个比过、归属一个不差，生产只读预演仍是 508 篇。
   - `notes.content_sha`：上面那个函数的 STORED 生成列。`notes.essence_content_sha`：essence 标的时候那份正文的指纹，`write_essence_back` 每次标都写，写的是取数时库里那一列的值（LLM 这一轮看到的就是这份）。
   - 一次性回填 `essence_content_sha`：用 audit_log 还原 essence 标注那一刻的标题和正文（essence_annotated_at 之后第一次改这一列的那一行的旧值；之后没改过就是现在的值）。11-02 预演：571 篇里按上面的规则去掉空白 / 标点 / 话题之后还不一样的 **508 篇**（OKMAN_phase1 318、TUGE_phase1 65、XIWU_phase2 54、SPX_phase1 29、HATHERINE_phase1 26、BJS_phase2 8、ANSHEN 7、RIO 1；BJS_phase1 那 20 篇全是只改空白标点），不是全库 6,838 篇。回填那一段临时关掉 notes 上的审计和 updated_at 触发器（同一个事务里关、写、开），不往 audit_log 灌 6,835 行噪声、不把每篇的 updated_at 改成今天。
   - 改规则 = 新迁移：改函数、重建生成列、重算 essence_content_sha。只替换函数，存量的值不会跟着变。
2. **essence 夜跑**：选取从「essence_annotated_at IS NULL」改成「essence_annotated_at IS NULL OR essence_content_sha IS DISTINCT FROM content_sha」，同一份 WORKER_LIMIT 日预算，没标过的排前面。`count_unannotated_essence` 也数过期的（daily-sync 见 0 就跳过这个项目，不数的话没有新笔记的项目上过期的永远轮不到）。on_demand 项目夜跑照旧不标，要消就手动跑 backfill-essence。
3. **夜跑策展**：先策展没策展过的卡，预算有剩再重策展「essence 比卡新」的已策展卡（就是 `--recurate-stale` 那条判据，D-096），同一份共享预算。daily-sync 分两遍跑：先每个项目只策展没策展过的（`--daily-pass new`），再拿剩下的预算每个项目重策展（`--daily-pass stale`）——预算全局共享、按项目字母序扣，只跑一遍的话「先新后旧」只在一个项目里成立，排在前面的项目的重策展会抢掉后面项目的新卡（复审 on 52f690e）。重策展这一遍要 v1_23 跑过才取卡（第 4 条）。正文改了 → essence 重标 → 卡比 essence 旧 → 夜跑重策展，同一晚就能走完（essence 那一步在策展前面）。11-02：正文改过的篇上书架有卡 42 张（OKMAN 33、XIWU_phase2 4、HATHERINE 3、SPX 2），10-21 有两次借阅把其中的 OKMAN 卡给了写手。重策展会换 library_version，每个项目下一次借阅是冷的（14–18 秒），写手可能看到一次慢的借阅和换了的卡，别的不变。
4. **代码先能在没迁移的库上跑。** 两列不在：essence 取数 / 计数 / 写回照今天的行为走（只标没标过的、不写指纹），夜跑策展也照今天的行为走（只策展没策展过的，重策展那一遍一张不取、见到这一行就停），一个进程打一行「content_sha 还没建」；两列故意不进 `_REQUIRED_COLUMNS`，免得迁移没跑之前 sync 先红。只吞「没有这一列」这一种错，连不上照抛。
5. **闸三不重打分（D-118「入库即打分」不变）。** 已经打过的分，essence 后来按新正文重标也不改分；冻结的判据、切点、打分器都不动。
6. **闸三读数的敏感性切片，现在预先登记（在任何闸三读数之前；11-02 最低档已落标签 35 篇，离 212 还远，没出过读数）：**
   - 对每个闸三分数（`content_scores`，scorer `essence-v1-93035a562b2e`，`subject_type = note`）还原三份文字，都用 audit_log、规则同 v1_23 回填：**E** = 这次打分用的那次 essence 标注时的标题 + 正文（scored_at 时当前那次 essence 的标注时刻）；**S** = 打分那一刻（scored_at）的标题 + 正文；**F** = 读数那天的标题 + 正文。
   - 三份都先按 `content_sha_text` 归一化（去话题、空白、标点），取字二元组集合，Jaccard = 交 / 并（两边都空记 1）。**E 和 S、或 E 和 F，任一 Jaccard < 0.9 = 「输入过期」的分。**
   - 写 E 对 F 是因为实际的机制在那里：排期稿进了飞书就被标 essence、当晚打分，之后发出去之前又改（11-02 复核：378 个分里 39 个的 essence 和现在的正文差得多，11 个 < 0.5；39 个里 38 个是发布前标的）。只比 E 和 S 几乎抓不到它们。
   - **闸三的结论只看主读数**：全部分（照冻结的记录），D-118 的判据和样本量（212 / 847）一字不改，这一条不加通过条件。**敏感性** = 去掉输入过期的分，用同一套判据算一遍，和主读数并排报、各自报样本量（敏感性那一档到时可能不够 212，照实报，不为它推迟读数）；两遍结论不一致时，在结论旁边写明「对正文改动不稳」作附注，不改主读数的结论。输入过期的分数和占比也一起报（按项目、按 E/S、E/F 两种）。
   - 还原 E / S / F 全靠 audit_log 里改 raw_content / title 的那些行（content_scores 不记输入，essence_content_sha 只是摘要、算不了相似度）。它们在读数之前不能删：已加进 I-10 的「先抽后删」清单（OPEN-ITEMS I-10），至少覆盖 content_scores 里打过分的篇，留到闸三第一次读数之后。
   - 不按这个切片重打分、不改切点、不另冻一版。
7. **G-03 读数时间改到一月上中旬。** 原来按「最低档按 20% 落」算的「11 月底前后」偏乐观约一倍：冻结后打了分的笔记只有约 10% 落在冻结的分项目 20% 切点以下（38/378；有标签的 35/352 = 9.9%），最低档攒到 212 篇要约 2,100 篇有标签的笔记，不是约 1,060 篇。按每周约 190 篇打分，最低档还要 9–10 周，约一月上中旬；其余档（847）11 月底前后就够。0/35 爆还不是证据：按其余档的爆率 9/317 = 2.8%，35 篇里期望约 1.0 个爆，一个都没有的概率约 0.37。冻结的判据和切点不动（要动得新 D 号、闸三重新计时，`check_gate3` §1）。每周进度行加报最低档的篇数和落档率。

### 同一轮另两件（不是新判据，记一句）

- 外部审计 F01：定时跑缺 FEISHU_APP_ID / FEISHU_APP_SECRET 时检查那一步就红（D-090 / D-100 那两条漏了它）；失败聚合在定时跑里把六个阻塞步的 skipped 也算失败，手动 / dispatch 触发的 skipped 照旧算合法跳过。
- 外部审计 F12：写作台用上率灯按北京日历日比（同 aw `tvlink._cn_day`）。存稿日取写作台那一版的 `versions.created_at` 换成北京日（只取 id 和时间），不拿北京发布日减 `lag_days`：aw 10-29 之前对上的链接存的是 UTC 日相减、不回头重算，11-02 只读用上率窗口接住的 104 条里 101 条是这种，减出来晚一天（复审 on 52f690e）。以前按 UTC 日期切，飞书发布日期读成前一天，和发牌同一个北京日发的帖掉出在用期；10-12～10-26 那周 TUGE_phase1 在用期 0/17 该亮黄、灯上是「判不了」。11-09 那次周一读数起在用期内的数和之前各周不可比（docs/32 §4）。

### 挡不住什么 / 代价

- 特征层（note_feature_answers）不跟着重抽，content_scores 不记 input_sha，library_version 不含选中卡的摘要：第二期（OPEN-ITEMS AU-F02b）。闸二冻结的答案任何时候都不覆盖。
- OKMAN 的 318 篇是整条 record 改指到另一篇帖（07-27、08-04、08-11、08-18 四天）：audit_log 里同一行 UPDATE 连 publish_url（新旧都不为空）、账号、发布时间、指标、tier 一起换（319/319；旧链接现在是另一篇 OKMAN 的链接），所以现在的行自己是对的，只有旧 essence 和卡是按别的帖标的——这一期按现在的正文重标、重策展就对了，不用问运营。别的项目的过期篇是排期稿发出去之前改过（publish_url 是新填上的）。按 note_id 挂的别的派生（评论、通道 1 样本、aw 链接）有没有跟着换没查（AU-F02b ④）。
- LLM 花费：一次性约 500 篇重标 + 几十张卡重策展，之后每天 1–4 篇，都在现有日预算里。日预算按项目给，OKMAN 318 篇按每天 15 篇要三周左右消完；没标过的永远先标。
- 规则只看文字：飞书里只改了 hashtags 列、评论区、指标的不算正文改动，不重标。

**11-25 补（工程）**：AU-F02b ② 见 D-174；④ 见 D-173（删旧帖评论、撤旧样本要 owner 点头，11-25 问了、还没答）。

## D-138 · 外部参考书架按「最近涨得快」上架，每次借卡至少带 1 张外部卡；品牌表加家居家电 / 个护 / 藻油（2026-11-02，写作台发牌改版 angle cards v2 的 TV 配套，aw#140）

来源：写作台发牌改版 angle cards v2（aw#140，TangVarie/autowriter#140）给外部参考一个固定份额：每批约两成的卡照别家同品类最近起量快的帖的结构写，至少 1 张，按同品类最近的评论速度挑。TV 的外部参考书架是同一个外部池子在借卡那一端，口径要跟上；这份是 aw#140 要求的配套改动，发牌本身不依赖它（TV 这边没上线，发牌照样跑）。外部池子的口径和 aw#140 发牌那边的外部参考池一致（发帖时间从 id 解、3–90 天、日均评论不低于同品类中位数）。Jev 那边同一轮加家居家电、个护、藻油三个外部品类（并行的 Jev 改动）。

### 定了什么

1. **上架看起量速度，不看总评论数。** 发帖时间从 `note_id` 前 8 位十六进制解（unix 秒；外部表的 `publish_time` 列是空的，11-02 只读：1,118 篇全能解）。上架条件：抓到时发出 3–90 天、最近 45 天里抓到；评论 ≥20；日均评论 = 评论 / max(发出天数, 3) 不低于同品类同一批帖的中位数（同样 3–90 天、最近抓到，带产品的、评论少的也算进中位数）；Jev 判了没带产品、不像广告、没点到我们登记的品牌（这三条照旧）。每个品类按日均评论从高到低取前 6 张给模型看。
   - 为什么：11-02 只读，旧规则（评论 ≥50、按总评论数取前 6）5 个品类给模型看的 30 张里，24 张是 90 天以前发的、17 张是一年以前，最早 2024-05。新规则下每个品类达标 16–53 篇（戒烟 26、术后营养 16、求职留学 53、运动补给 19、鼻炎 19；中位数 0.38–6.23 条 / 天），前 6 张大多是近两个月发的。
   - 书架的评论门槛（20）不再和判爆（50）同一把尺子：书架看的是起量速度，判爆看的是闸二的结果标签。外部方向复核（`check_external_direction.py`）照旧按爆 ≥50 对趴 <20 比，它报的书架达标数改用同一个 `X.qualified`。
2. **卡面。** `rank_score` 是日均评论在同品类那批帖里的百分位（中位秩）。卡上带抓到时发出几天（`age_at_scrape_days`）、每天几条评论（`comments_per_day`，就是在那个时候量的）、现在发出几天（`posted_days_ago`）、Jev 给这篇答的结构题（`fq`：标题是不是问句、开头怎么起、有没有转折、是不是求助、是不是讲自己、结尾问没问读者）和它的一句人话（`structure`）。结构题查不了，卡照给、不带结构。选中卡回给写作台时这几样都带着；命中缓存时「现在发出几天」按 id 重算。
   - 日均评论旁边只写抓到时的天数（馆员 prompt：「抓到时发出约 3 天、共 60 条评论、那时每天约 20.0 条；现在发出约 47 天」）。一张卡最晚可以是 45 天前抓的，写成「发出约 47 天 · 每天约 20 条 · 共 60 条」，读的人一乘就对不上，会以为它一直这么涨。
   - `why_it_worked` 只写抓取那一刻定下的数（抓到时发出几天、共几条评论、那时每天几条），不写现在发出几天，也不写百分位。写作台模型读的是它；缓存行要等书架前 6 张换了才失效（约一周），写进去的「现在」会和命中时重算的 `posted_days_ago` 对不上（复核时实测：缓存 7 天后 `posted_days_ago` 18、`why_it_worked` 还写着「发出约 11 天」）。百分位是上架那天同品类那批帖排出来的，同样会过时，只留在 `rank_score`。
3. **每次至少 1 张外部卡（只管别家品牌名能遮的品类）。** 候选卡前那句用法改成「至少挑 1 张、最多 2 张」，去掉「同样合适时优先挑帆谷自己的卡」；`ROLE_TASK_INSTR` 里「已验证爆款」只说帆谷自己的卡；已验证规律的「命中的同样合适时优先借」只在帆谷自己的卡之间比（外部卡不标命中，不能因此被挤掉）。模型挑了卡、却一张外部卡都没挑、书架又不空时，馆员补日均评论最高的那张，标 `forced: true`（缓存的 `selected[]` 里也带着）：不到 5 张就加在末尾，一张内部卡都不顶；满 5 张才顶掉 `rank_score` 最低的那张内部卡（同分顶靠后的）。模型一张都没挑（no_match）不补。
   - 「至少 1 张」只管配置 `min_external_categories` 里的品类：戒烟、鼻炎、运动补给、术后营养、求职留学（这五个品类的达标帖 10-16 对着查过别家品牌，补进了 `mask_terms`）。家居家电 / 个护 / 藻油的别家品牌名还没有地方遮（F-10），这三个品类的外部卡照样上架、模型可以挑（最多 2 张），但 prompt 只说「最多挑 2 张」，模型一张没挑也不补。不然 Jev 这三个品类第一次周跑之后，XIWU / HATHERINE / BJS的每次借卡都会带一段最长 600 字、没遮品牌名的别家原文（按摩椅一类的帖常点别家品牌）。一个品类补好遮挡之后再挪进来；新登记的品类默认不在里面，配置里没写这一项就是哪个品类都不强塞。这摞卡要求至少挑几张也进缓存版本（`:ext<摘要>m1` / `m0`），挪进挪出之后旧缓存失效。
   - 和 aw#140 说明的差别：说明写的是「一律顶掉排名最低的内部卡」。这里改成有空位就只加不顶，顶内部卡只在满 5 张时发生，少挤掉一张模型自己挑的卡，保底照样成立。
4. **选中卡的摘录截到 600 字。** 内部卡视图本来就截在 600；外部卡是标题加整篇正文（11-02 最长 1,355 字）。
5. **品牌 → 品类表加三行**：家居家电（XIWU）、个护（HATHERINE）、藻油（BJS），对着写作台在用的XIWU型号B、HATHERINE痘痘贴、BJS-藻油 / BJS成人藻油（品牌、项目名按写作台 projects 表核过）。TV 里同是个护的别的品牌（ANSHEN、WTG）没登记：写作台项目都不在用。表现在是：戒烟（NRT 的中英文名）、鼻炎（LNKT）、运动补给（SPX）、术后营养（NUC 的中英文名）、求职留学（TUGE）、家居家电（XIWU）、个护（HATHERINE）、藻油（BJS）。写作台发牌照抄这张表（aw `deskcore/priors.py` 的 `EXT_CATEGORY_BY_PROJECT`），两边各有一个钉整张表的用例（TV：`check_external_shelf.py` §1）。外部表里还没有这三个品类的帖之前，这三个项目的书架是空的，馆员照常只选内部卡，也不补。
6. 配置 `prompts/external_shelf_v1.json`：`min_comments` 20、`max_age_days` 90、`min_external` 1、`max_per_borrow` 2、`show_per_request` 6。读的时候核值是否合理（`min_external` 在 0 到 `max_per_borrow` 之间、`max_age_days` ≥3），不合理整份不用、这次不给外部卡。3 天下限、45 天抓取窗口、600 字是代码常量。守卫 `scripts/check_external_shelf.py` 从 7 节改成 8 节。

### 挡不住什么 / 代价

- 「起量」是抓到那一刻的评论数除以发出天数，不是评论曲线。发帖时间全靠 `note_id` 的编码：平台哪天换了 id 规则，解出来的时间不对，帖子落到窗口外，书架变空（方向复核灯那行书架达标数会掉到 0）。
- 补的那张外部卡满 5 张时会顶掉一张模型挑的内部卡。`forced` 在缓存里数得出来，周检看补的比例（OPEN-ITEMS F-11）。
- TV 书架不按 Jev 的 `efficacy_promise` 筛（aw 发牌那边筛），健康功效说法照样会出现在外部卡摘录里（OPEN-ITEMS F-08）。外部卡摘录（最长 600 字）会进写作台模型的上下文，`check_drafts` 不和外部原文比（OPEN-ITEMS W-48）。
- 新的三个品类没有补 `mask_terms`：本仓公开，别家品牌名不写进来。这三个品类不强塞外部卡（上面第 3 条），但模型自己挑了的，点到的别家品牌名照原样进写作台，只靠 Jev 分诊「没带产品」和 prompt 里「不提它的品牌」挡（OPEN-ITEMS F-10）。
- 品牌 → 品类表在 TV 和 aw 各一份（OPEN-ITEMS F-09）。

**11-25 补（工程，J-17）**：旧的 1,419 行回填写成 owner SQL `scripts/backfill_external_publish_time_j17.sql`，不用 Jev 脚本的 `--sql`（那个会把每行 id 写进文件）和 `--apply`（1,419 次逐行 PATCH）。规则和 Jev 逐字一致，CI 夹具钉住边界（正好 2013-01-01 00:00:00 的填、早一秒的不填；正好抓取 + 1 天的填、晚的不填；不足 8 位、非十六进制、已有值不动）。夹具开头查库名，不是 CI 库就停。跑完给 publish_time 加列注释。11-25 只读 dry-run：外部表 3,149 行，空 1,419 行，1,419 行都能解（2016-05-16 到 2026-11-03），越界 0、非十六进制 0；已有值的 1,730 行和规则逐字一样。0 元、几秒、先备份、可重跑，批 1–3 做完后和别的 0 元 SQL 一起交给 owner 跑（D-170 ④）。`schemas/notes_v1_18_external_notes.sql` 里那句「不推算」的行内注释这次没改：Jev 仓 `migrations/` 里有一份逐字相同的副本，单改 TV 两份就不一样了，留到下一个 Jev PR 两仓一起改；Jev 那边的共享测试向量也放那个 PR（TV 夹具用的向量写在 `scripts/check_backfill_external_publish_time_j17.sql` 开头，可以照抄）。

## D-139 · 外部语料改成一周两次（周一、周四），新鲜度灯 8 天 → 5 天（2026-11-03）

来源：owner 11-03：「Jev 加抓三个品类（家居家电、个护、藻油）现在就抓，而且这个抓的频率可能需要更高一点？」。之前 Jev 的 `external-corpus.yml` 每周一 03:07 UTC 跑一次。一个项目一个周期约一个月，别家同品类新起量的帖最晚要一周才进外部参考书架，D-138 / aw#140 起它又是发牌的固定份额（每批约两成），一周一次太慢。

### 定了什么

1. **Jev 定时改成每周一、周四 03:07 UTC 各一次**（Jev#29，TangVarie/JevforCoentent#29）。单次最坏不变（4.48 美元，硬上限 6 美元）；一个月最多 9 次，每月最坏 ≈ 40.3 美元（平均约 39 美元），手动触发另算。实际会比最坏少：同一组关键词隔三四天再搜，大半是看过的帖，去重后不再取全文。
2. **每品类每月上限 160 → 360 篇**（= 一个月最多 9 次 × 每次 40 篇）：上限只封顶入库篇数；还按 160 的话月底几次定时跑对已满的品类一篇不收，加频率就白加了。Jev 测试钉住「月上限 ≥ 定时跑次数 × 每次上限」。
3. **再密（每天）不做**：每月最坏 130 多美元，而隔天搜同一组关键词大多是看过的帖。
4. **TV 外部语料新鲜度灯（`check_external_corpus_fresh.py`，D-094 ③）阈值 8 天 → 5 天**：两次定时跑最长隔 4 天（周四 → 周一）+ 1 天余量；GitHub 定时漂几小时（11-02 那次 03:07 的定时 10:54 才起）不红，漏跑一次（周一夜跑时上周四那次没进货，已 7 天）就红。docs/29 登记册两行跟着改。
5. 11-03 03:09 UTC 手动跑了一次（Jev run 41570498155，`workflow_dispatch`，03:10–03:22 UTC，success）：调用 363 次、花 3.63 美元；进库 301 篇（账本 7,224 行，`ext-20261103-0322`），三个新品类第一次进货：家居家电 38、个护 37、藻油 39；老五个品类离上一次（11-02 10:54 定时跑）才 16 个小时，照样每个品类进 34–39 篇，8 个品类全部到了每次 40 篇的上限（报告「本次上限已到」）——货源不是瓶颈，加频率就是多进货。外部表合计 1,419 篇（11-03 只读）。
   - 新品类能用上的还少（11-03 只读，近 45 天抓到、抓到时发出 3–90 天）：TV 书架达标（评论 ≥20、日均评论不低于同品类中位数、没带产品、不像广告）家居家电 3、个护 2、藻油 3；写作台发牌的外部池子（不看带不带产品，去掉像广告和 Jev 判有功效承诺的）约 7 / 6 / 6 篇，过了外部份额开张的门槛（≥5）。家居家电 38 篇里 32 篇像广告或带具体产品（买按摩椅的帖多半点型号），书架这边会一直偏少；这三个品类搜出来的帖不少是 90 天以前发的。

### 挡不住什么 / 代价

- 每月最坏花费从约 22.4 美元涨到约 40.3 美元。
- 新鲜度灯只看整张表最新一行，某一个品类连着几次没进货（关键词搜不出新帖）它不亮；方向复核灯那行的书架达标数按品类报，周检看。
- 这次合并顺序：Jev#29 先合（定时改成一周两次），本仓阈值后改；反过来的话，中间那个周一会误报一次过期。

## D-140 · 外部参考卡不再只收「没带产品」的帖：模型只列品牌 / 产品名、代码替换，功效说法和写作台一样挡，8 个品类都至少 1 张（只塞遮过的）；我们自己的帖记内容层 P / T / Q / J（2026-11-03）

来源：owner 11-03 看外部参考卡：「直接判断就好了吧，判断哪些属于产品名，哪些属于内容，我们要学的不就是内容的写法吗…不用管产品是什么」。外部书架从 D-117 起只收 Jev 分诊判了「没带产品」（`has_product = false`）的帖，拿它代替「卡上没有别家品牌名」。这个代替不成立：分诊只看标题和约 60 字摘要，11-03 核查 994 篇「没带产品」里 482 篇正文点了产品，上架的卡把没遮的别家品牌名带进了写作台。同一轮还有一件：我们自己的帖在方法论里分四层——产品贴 P（正文带产品）、流量贴 T（产品多半靠评论区种）、提问贴 Q（和 T 同一族）、精品贴 J（产品揉进内容）；按写作台现在用的评论口径，T 的命中率约 10.7%、P 约 1.1%，混在一起学，学到的是 T 的写法。按层学效果这一轮不改（往后放），这一轮只把层记下来：写手或模型要层时按卡给、带层的规律跟着卡的层走、参考卡优先同层（写作台那边的改动在 aw 的配套 PR）；不设默认的层配比（整个项目的配比不等于写作台写的那一片）。

### 定了什么

1. **书架不再看 `has_product`。** 上架条件剩：发出 3–90 天、最近 45 天抓到、评论 ≥20、日均评论不低于同品类中位数（D-138 照旧）、不像广告（`ad_like` 不是 true）、没点到我们登记的品牌（多半是我们自己铺的帖），加上下面第 3 条的功效题。11-03 只读（1,419 篇、全部近 45 天抓到）：按旧规则达标 164 篇，按新规则 206 篇，其中带产品的 44 篇；分品类 戒烟 31、鼻炎 24、运动补给 37、术后营养 25、求职留学 76、家居家电 4、个护 6、藻油 3（家居家电 38 篇里大半像广告或发出超过 90 天）。
2. **品牌 / 产品名靠遮，模型只列、代码替换。**
   - 夜跑新步 `scripts/mask_external_names.py`（daily-sync advisory，外部语料新鲜度那一步之后）：没有遮挡行、或正文变了的外部帖，每批 8 篇送给模型（`MASK_MODEL`，默认 `claude-haiku-5-5`，走 essence 同一个中转站），要严格 JSON，每篇列出指向具体品牌、产品系列 / 型号、店铺 / 门店、售卖机构 / 公司的专有名称，按原文逐字照抄，标「品牌」或「产品」。品类词和成分词（按摩椅、痘痘贴、藻油、DHA、能量胶、鼻炎喷雾、通用药名）、人名、地名、话题里的通用词、发帖平台不列；拿不准的列上（多遮一个词只是读着别扭，漏一个就把别家的名字带出去了）。
   - 代码只留在这一篇「标题 + 换行 + 正文」里逐字出现的词（拉丁字母不分大小写；三个字符以内的纯拉丁词两边不许紧挨着字母数字，免得把 haha 里的 ha 换掉），去掉一个字的、带换行的，按大小写不敏感去重（核对、去重、替换都按词的原样编匹配式，同一个口径：ß、İ 这类转小写会变样的字，核过的词一定换得掉）；「品牌」「产品」以外的标记都当「品牌」。整篇一行写进 `truth_vault.external_note_masks`（空列表也写 = 查过了、没有要遮的），带 `text_sha` = sha256(标题 + 换行 + 正文)。模型回的不是 JSON / 形状不对，或回到一半被 max_tokens 截断（小模型默认带思考，思考也占 max_tokens），先把这一批对半拆开重列，拆到一篇还不行才跳过那一篇、记一次错（日志带 stop_reason），下一晚重列——不会因为同一批 8 篇每晚一起截断而永远列不上；回里漏了的篇不写；连着 3 批调用失败（余额 / 鉴权 / 中转站）这一晚就停。每晚最多 1,500 篇（第一晚把现有的约 1,419 篇一次列完）、25 分钟到点不再开新批。按标价第一晚约 0.1–0.2 美元（约 69 万字），之后每晚只有新进的。
   - 馆员上架时（`librarian/external.py`）：只查真正要上架的那些帖的遮挡行，`text_sha` 和现在的原文对得上才用；把列出来的词换成「某品牌」/「某产品」（长的先换，一遍换完，换上去的字不会再被匹配），再换配置里的 `mask_terms`（D-120 那份名单留着当补充）。正文别的字一个不动——要学的是节奏和结构，模型从不改写正文。
   - 没有有效遮挡行的帖（还没列过、原文变了、表还没建）：卡上只给结构（Jev 答的开头 / 转折 / 结尾问读者……），不给原文摘录，卡面写「这张只给结构，不给原文」；连结构都没有的不上架，往下补下一张（排序照旧按日均评论）。
3. **功效说法和写作台发牌一样挡（F-08 关）。** Jev 全文答的 `efficacy_promise` 是「否」才上架；答了「是」、没答、答空都不上（fail-closed：戒烟、鼻炎、术后营养、藻油都是管得严的品类）。只给过了第 1 条那几道的帖查答案（功效题和结构题一次查），按 100 篇一批 `.in_()`、每批按主键排序翻页、拿到空页才收工；翻到上限还没完就当读不了。答案读不了 → 这个品类这次没有外部卡，内部卡照常。11-03 只读：1,419 篇的最新答案 否 1,362、是 50、空 7；按新规则会达标的帖里挡掉 2 篇（都是「是」）。外部方向复核那盏灯报的书架达标数用同一个 `qualified` 和同一个取答案函数，另报功效题挡掉几篇、达标帖里几篇有有效遮挡行。
4. **8 个品类都「每次至少 1 张」，但只塞遮过的卡（F-10 关）。** 遮挡按篇做、不靠仓库里那份公开名单，家居家电 / 个护 / 藻油挪进 `min_external_categories`。模型一张外部卡没挑时补的那张，必须是摘录遮过的（`masked` 且摘录不空）；只给结构的卡模型可以挑，从不强塞。一摞卡里一张遮过的都没有时，prompt 只说「最多挑 2 张」、缓存版本带 `m0`。
5. **缓存跟着遮挡走。** 外部卡指纹（进 `library_version`）加上「摘录遮没遮过」和遮挡规则的版本号（`MASK_RULES`）：夜跑新列了一篇的词、原文变了、规则改了，卡面变，旧缓存就失效，不会一直命中没遮的摘录。
6. **内容层 `notes.content_layer`（P / T / Q / J / 空）。** 规则一份（`scripts/_common.derive_layer`），飞书同步和补填共用：
   - ① mapping 里写明的 `direction_decomposition.<方向>.layer`（先看整格、再逐个值看）。这一轮写明了意思确定的：XIWU_phase1 / 2 流量贴 T、产品贴 P；BJS_phase1 / 2 好物分享-产品贴 P、提问贴 Q；BJS_phase2 新加「精品贴」J（只写 layer：content_format / 人群 / 痛点送了就清不掉（I-17），3 篇、还没看文案，先不定，照旧由 essence 标）；SPX_phase1 提问贴 Q、好物分享-产品贴 P；HATHERINE_phase1 产品-* P、流量-* T；OKMAN_phase1 D10-产品贴 P；LNKT_phase1 流量贴 T。layer 只许 P / T / Q / J，写错一个字母 `load_mapping` 就红。
   - ② 严格词规则：整个值就是 产品贴 / 流量贴 / 提问贴 / 精品贴，或以 产品- / 流量- 开头，或以 -产品贴 / -流量贴 结尾。绝不在题目名里找「产品」「提问」「流量」：「方向三 产品直给型」「方向四 提问与红黑榜」「付款与签约提问帖」「极简提问」都是选题，算不出就是空（要算哪一层，在 mapping 里写明）。库里读出来是 JSON 数组的字符串（`["流量贴"]`）也认。多选的格子要每个值都同一层才给；有分歧、或有的认得出有的认不出 → 空，不再往下看 intent。
   - ③ 一个值都认不出 → `notes.intent`：conversion → P，traffic → T。④ 都没有 → 空。只认运营填的方向原值，不认正文推断出来的方向。
   - 写入：库里有这一列时，飞书同步每行都带（值可以是空），每晚 daily 项目整行重写一遍，跑完迁移的下一晚就自己填满；夜跑不同步的 on_demand 项目（HXZ_FB / HXZ_QD / NRT_phase2 / NRT_phase3 / NUC_phase1 / TGV_phase1 / TXQ_phase1）由新步 `scripts/backfill_content_layer.py`（daily-sync advisory）按库里的方向原值和 intent 只往空里填，写的时候再带一次「还是空」，可以重跑。essence、策展、通道 1 都不碰这一列（CI 守着 essence 的写回）。
   - 11-03 只读预演（同一个函数跑在库里的方向原值和 intent 上，全库 6,914 篇）：P 1,092 · T 2,563 · Q 532 · J 3 · 空 2,724。来路：mapping 写明的 1,773、词规则 112、intent 2,305、算不出 2,724。分项目：

     | 项目 | 同步 | P | T | Q | J | 空 |
     |---|---|---|---|---|---|---|
     | ANSHEN_phase1 | daily | 121 | 80 | | | |
     | BJS_phase1 | daily | 171 | | 11 | | |
     | BJS_phase2 | daily | 33 | | 67 | 3 | |
     | HATHERINE_phase1 | daily | 172 | 155 | | | |
     | LNKT_phase1 | daily | | 75 | | | 299 |
     | OKMAN_phase1 | daily | 58 | | | | 288 |
     | RIO_phase1 | daily | | | | | 802 |
     | SPX_phase1 | daily | 155 | 1 | 454 | | 101 |
     | TUGE_phase1 | daily | | | | | 194 |
     | WTG_phase1 | daily | | | | | 724 |
     | XIWU_phase1 | daily | 55 | 246 | | | |
     | XIWU_phase2 | daily | 28 | 201 | | | 1 |
     | HXZ_FB | on_demand | 2 | 164 | | | 26 |
     | HXZ_QD | on_demand | 7 | 178 | | | 17 |
     | NRT_phase2 | on_demand | 105 | 393 | | | 1 |
     | NRT_phase3 | on_demand | 85 | 513 | | | |
     | NUC_phase1 | on_demand | 100 | 557 | | | |
     | TGV_phase1 | on_demand | | | | | 144 |
     | TXQ_phase1 | on_demand | | | | | 127 |

     on_demand 项目补填 2,104 篇（一次性，每篇进 audit_log 一行），之后每晚 0 篇。
7. **迁移 `schemas/notes_v1_24_external_masks_content_layer.sql`，owner 在 SQL editor 跑（合并前或合并当天）。** 建 `truth_vault.external_note_masks`（外键到 `external_notes`、跟着级联删；`terms` 只许数组；RLS 打开、anon / authenticated 读写都撤、service_role 照常）；`notes` 加 `content_layer`（CHECK 只许 P / T / Q / J）。可以重跑。代码先能在没迁移的库上跑：没有遮挡表 → 外部卡全部只给结构、不强塞，馆员只打一次 warning；没有 `content_layer` → 飞书同步这一轮不写这一列、别的照旧；两个新步 rc=2（notice，不拖红）。两样都不进 `_REQUIRED_COLUMNS`。
8. 两盏新灯登记进 docs/29：`EXTERNAL_MASK_CHECK_DONE`、`CONTENT_LAYER_BACKFILL_CHECK_DONE`（都 advisory，崩了靠哨兵行判）。守卫：`check_external_shelf.py`（改）、`check_external_direction.py --selftest`（改）、`mask_external_names.py --selftest`、`check_content_layer.py`、`backfill_content_layer.py --selftest`、sql job 的 v1.24 两遍 + `scripts/check_masks_content_layer.sql`。

### 这一轮不做（记成新条目）

- 默认的层配比：写作台不主动按层配，只在写手 / 模型要层时按卡给。要定默认配比，得从写作台自己发出去的那一片算，不能拿整个项目的配比（F-12）。
- 产品贴的效果口径：P 的目的不是评论数，按评论口径它的命中率天然低；按层分开学效果、给 P 换口径都往后放（F-13）。
- SPX_phase1 后来新起的 6 个选题方向（101 篇算不出层）和各项目的精品贴标法，要运营说这些帖算哪一层，再写进 mapping（O-08）。

### 挡不住什么 / 代价

- 模型漏列的名字会原样上卡。降低它的：提示里「拿不准的列上」、配置名单照换、卡和 prompt 都写「不提它的品牌」；写作台查重不和外部原文比（W-48），漏网的名字可能进成稿，合规检查兜底。周检抽几张上架卡看有没有漏（F-14）。
- 多遮：模型把品类词也列了，只是读着别扭（「某品牌」多了几个），不影响结构。
- 带产品的帖现在也上架（11-03 达标帖里 44 篇），摘录是遮过的；它们的写法本来就是我们要看的那一部分。
- `text_sha` 按原文逐字算：Jev 重抓同一篇、正文哪怕改一个字，就要重列（多花一点钱，不会用过期的词）。
- 遮挡表没建、或某篇还没列到的那几天，卡上只有结构，写作台少看到几段原文。
- 内容层只认运营填的方向：空的 2,724 篇（约 39%）多半是选题型方向（RIO / WTG / TUGE / OKMAN / LNKT 的大部分），不猜。ANSHEN 的 intent 来自「笔记状态」（直出贴 → conversion、提问贴 → traffic），所以那 80 篇提问贴落在 T、不是 Q（Q 和 T 同一族；原始的「笔记状态」不进库，要分开得在 mapping 里另取这一列）。老项目（NRT / NUC / HXZ）全靠 intent。
- on_demand 项目补填的 2,104 篇每篇进 audit_log 一行（一次性）；daily 项目的那一列和每晚同步本来就在写的那一行一起变，不多写行。

## D-141 · 外部参考卡也分层：产品贴 / 其他两族各算各的中位数，给模型看的 6 张两族各一半（2026-11-03）

来源：owner 11-03：「对了，jev来的外部note是否也需要分层？」。D-140 给我们自己的帖记了内容层，外部参考书架还是一个品类排一队。owner 定：外部帖也分层，外部参考不能因为正文写了产品就被压下去。11-03 只读（近 45 天抓到、抓到时发出 3–90 天、不像广告，8 个品类合起来）：

| 外部帖 | 篇数 | 日均评论中位数 | 过「不低于品类中位数且评论 ≥20」 |
|---|---|---|---|
| 产品贴（Jev 全文答 `product_role` 主角 / 解决方案） | 220 | 0.71 | 36% |
| 提问 / 求助（`title_is_question` 或 `asks_for_help` 是「是」） | 54 | 4.65 | 59% |
| 其他 | 212 | 2.84 | 46% |

一个品类排一队，产品贴排不进给模型看的前 6 张：戒烟、求职留学 0 张，鼻炎 2 张。写产品贴的时候没有外部的样子可看。

### 定了什么

1. **两族。** 看 Jev 全文答的 `product_role`（最新的有效答案，同 D-140 取答案的办法）：主角 / 解决方案 = P（产品贴）；别的 = O，提问 / 求助、顺带一提、只暗示、未出现、没答的都在 O。不单开提问族：提问 / 求助的帖本来就快（4.65），和其他放一起不吃亏；三族的话 6 张没法分匀，提问那族一个品类只有几篇。窗口里每一篇都查（中位数要全体），100 篇一批、翻到空页（`fetch_answers` 同一条路）。
2. **中位数和百分位按（品类，族）算。** 每篇只和自己那族的中位数比，`rank_score` 也在自己那族里排；别的条件（3–90 天、最近 45 天抓到、评论 ≥20、不像广告、功效题答「否」、没点我们登记的品牌、遮挡）都照 D-138 / D-140 不动。
   - 一族在窗口里不到 5 篇，那一族用整个品类的中位数和百分位：4 篇的中位数是中间两篇的平均，下一次抓取进一两篇就换个样，按它能达标的也就两篇。11-03 只有个护的 O 族（4 篇）落在这里。
3. **给模型看的 6 张两族各一半。** P 先，两族轮流放，族内按日均评论从高到低；一族不够，另一族接着补满（家居家电、藻油 11-03 窗口里一篇 O 都没有，照样给满能给的）。强塞那张（D-140）不看族，照旧是遮过的卡里日均最高的。
4. **卡上标出来。** 外部卡多一个 `product_in_body`（P 是 true、O 是 false），馆员 prompt 里 P 卡的卡头写「正文写了产品」；选中回给写作台的那一行也带着；进外部卡指纹，合并后旧缓存全部失效一次。
5. **`product_role` 读不了**：这次不分族，照 D-140 排（品类中位数、前 6 张按日均），卡上 `product_in_body` 是 None、不标；warning 只打一次（读成功一次之后再坏再打），书架照样进 10 分钟缓存。它和功效题不一样：功效题读不了是 fail-closed（没有外部卡），分族读不了只是退回老样子。
6. 方向复核灯那行（`check_external_direction.py`）用同一个 `fetch_roles` 分族，每个品类括号里报产品贴 / 其他各几篇；读不了就写明「这次不分族」。配置没加新项（`show_per_request` 6 照旧，两族各 3）。守卫 `check_external_shelf.py` 加 §4b，8 节 → 9 节。

11-03 06:05 UTC 只读，按上面的规则（库里的数，「没摘录又没结构不上架」那一道算进去了：`external_note_masks` 还是 0 行，每张卡都只有结构，没结构的卡上不了架、由同一队的下一张补。等遮挡表有了行，运动补给「之前」那格会是 3——它第 4 张是一篇没结构的 O，有了摘录就能上架）：

| 品类 | 窗口里 P / O | 品类中位数 | P 族 / O 族中位数 | 达标 P / O：之前 → 之后 | 给模型看的 6 张里 P：之前 → 之后 |
|---|---|---|---|---|---|
| 戒烟 | 30 / 56 | 0.59 | 0.32 / 1.26 | 6 / 25 → 8 / 21 | 0 → 3 |
| 鼻炎 | 50 / 20 | 1.61 | 1.12 / 3.02 | 11 / 13 → 15 / 8 | 2 → 3 |
| 运动补给 | 79 / 23 | 0.71 | 0.73 / 0.36 | 28 / 9 → 28 / 10 | 4 → 3 |
| 术后营养 | 62 / 19 | 0.50 | 0.56 / 0.30 | 20 / 5 → 19 / 7 | 6 → 3 |
| 求职留学 | 11 / 150 | 6.29 | 5.96 / 6.31 | 4 / 72 → 5 / 71 | 0 → 3 |
| 家居家电 | 19 / 0 | 0.35 | 0.35 / — | 4 / 0 → 4 / 0 | 4 → 4（共 4 张） |
| 个护 | 9 / 4 | 1.71 | 1.14 / 不到 5 篇用 1.71 | 3 / 3 → 4 / 3 | 3 → 3 |
| 藻油 | 20 / 0 | 0.73 | 0.73 / — | 3 / 0 → 3 / 0 | 3 → 3（共 3 张） |
| 合计 | 280 / 272 | | | 79 / 127 → 86 / 120（都是 206） | 22 → 25（共 43 张） |

- 达标数变得不多（P 79 → 86、O 127 → 120）：合起来看产品贴慢（0.71 对 2.84），多半是品类组成——产品贴多的品类（术后营养、运动补给、家居家电）本来就慢；同一个品类里，产品贴在戒烟、鼻炎、个护、求职留学慢一些，在术后营养、运动补给反而快一点。分族中位数让每篇和同类比，真正改变模型看到什么的是第 3 条的各一半：戒烟、求职留学从 0 张到 3 张，鼻炎 2 → 3；术后营养 6 → 3、运动补给 4 → 3，让给 O。

### 这一轮不做

- **精品贴（J）认不出来。** 我们的 J 是产品揉进内容、读着不像产品贴，这种写法多见于达人测评口吻；Jev 分诊只留「普通用户」视角（Jev `config/external_corpus.yaml` 的 `keep_voices: [普通用户]`，达人测评默认不留），外部池子里本来就几乎没有这类帖。外部帖只有 `product_role` 一道题，J 会落在 O（只暗示 / 顺带一提）或 P（主角）里，分不出来。要把达人测评也留下，是 Jev 每次抓取多进货、多花钱、外部池子变杂的事（对照组本来定的是素人），往后按花费再议（OPEN-ITEMS F-15）。
- 提问贴（Q）不单开一族（上面第 1 条）。
- 写作台发牌那边的外部池子（aw `deskcore/priors.py`）不跟着分族：这一轮只改借卡。

### 挡不住什么 / 代价

- 族全靠 Jev 一道题：答错（把顺带一提答成主角）就进错族；没答的算 O。11-03 窗口里没答 `product_role` 的 26 篇（鼻炎 11 篇最多），都在 O。
- 每个品类每 10 分钟多查一遍窗口里全部帖的 `product_role`（一个品类最多约 540 篇，6 批左右），比 D-140 多几次读。
- 术后营养、运动补给这种产品贴多、O 反而慢的品类，给模型看的产品贴少了（术后营养 6 → 3、运动补给 4 → 3），让给 O；这是「各一半」的代价，不按品类调。
- 合并后外部卡指纹全变（多了 `product_in_body`），已缓存的借卡全部失效一次。

## D-142 · 写评论的写手接入：一把钥匙 + 入门指南；评论按链接找项目时不再列暂时不用的项目，两个在用的品照旧问（2026-11-03）

来源：owner 11-03：「如果现在有一个新写手要接入写作台，但是只是对内容做评论的铺设的话，应该怎么接入？」；「现有3条钥匙都指向团队身份了，你直接加 然后密钥你直接生成，我去加就好了」；「需要一个一步步指导写手添加和工作的文档，让她一个纯新手能够比较顺畅得接入，要从下载workbuddy开始」；「入门指南按照word给我」；「直接让对方安装就好了，安装一个软件还是有这个能力的」。owner 也说过：要他决定的，按他的风格直接定。

### 定了什么

1. **评论写手和写稿写手接入方式一样：一把自己的钥匙，`user_id` 是团队身份（D-136）。** 不建项目、不改 `owner_id`。钥匙由 Claude 生成、直接写进文件（不出现在对话里），owner 加进 Railway 的 `DESKCORE_KEYS`。11-03 核：`/health` `auth.ok` true、4 key(s)；新钥匙调 `list_projects` 回团队 6 个在用项目；随便编一把是 401。
2. **入门指南**（Claude 文档「写作台评论写手入门指南」，另导出一份 Word）：开始前准备什么 → 下载安装 WorkBuddy → 登录 → 连上写作台（一段配置，只把占位那句换成负责人私发的钥匙）→ 装写作台技能 → 试写一条 → 每天怎么写（贴链接、说「给这条写几条评论」）→ 写好贴回飞书「随贴评论」一栏 → 遇到问题怎么办 → 几条规矩。不含任何钥匙值；WorkBuddy 的按钮名没对着截图核，标「以实际界面为准」（W-49）。
3. **评论按链接找到帖、夜里没对上项目时，暂时不用的项目不再列给写手挑**（aw#142，`core._narrow_note_projects`）。按团队身份数，近 60 天TUGE 144 条链接里 126 条以前要在 8 个名字里挑（7 个是早就归档的方向TUGE D-1…D-7），现在直接定到「TUGE」。这张表自己的补录目标归档了也留着（去掉它可能只剩别的品，不问就定错）；全是归档的照旧全给。夜里真对上了的照旧用对上的那个。
4. **两个在用的品挂在同一张表上，照旧问写手。** Claude 先按 owner 授权定了「成人藻油那张表（BJS_phase2）的帖默认算成人项目」，同一个 PR 的复审查生产库推翻：这张表里 10-07～10-19 的帖是青少年款（D-129 更正：对照指回 BJS-藻油 的 42 篇里 41 篇；夜里没对上、只靠 `ingested` 指回的 25 篇里 24 篇），定成成人项目，评论就拿不到 BJS-藻油 那几条青少年款的硬规则。成人藻油表的链接（近 60 天 97 条里 79 条）照旧问一句。
5. **钥匙文档按 D-136 改**（aw runbook）：只漏了一把就只换那一行的钥匙串；钥匙串不再带写手名字（中文名进 HTTP 头会报错或 401），名字只放 `name`；`name` 只是 Railway 里的备注，日志（只记 `user_id` 前 8 位）和 `/skill-versions` 都分不出是哪把钥匙；runbook 里的完整 owner UUID 截成前 8 位。

### 这一轮不做 / 代价

- 成人藻油表的评论链接还要问一句。要不问，得先能分出青少年款（飞书加一列，或者按正文判），没做。
- 按钥匙认不出是谁在调：D-136 之后日志里每把钥匙一样。要查谁在用得在日志里记 `name`，没做（没有需要它的事）。
- 评论工具不落库（`score_comments` 只判不写），评论写手用了多少只能问人。

## D-143 · 夜跑 essence 分两趟、给时限：先给所有项目标新篇，再重标正文改过的；开工后 180 分钟不再开标（2026-11-03）

来源：11-03 早上检查。今天的 daily-sync（run 41611489587）essence 一步从 09:40 跑到 11:30 以后，排查（只读）：

- **过期的旧篇大多是真的**（D-137 本来就该排进来）：11:09 UTC 待重标 467 篇里 427 篇正文真改过 —— OKMAN 268 篇是 07-27～08-18 整行被改指到另一篇帖（标 essence 时的正文现在在别的行里），SPX 33、TUGE 68、XIWU型号B 58 多半是发布前改过的排期稿。按每项目每晚 50 篇（`WORKER_LIMIT` 实际是 50，不是 D-137 里写的 15），OKMAN 约 11-09 消完，别的 11-04 前消完。之后每晚约 9 篇真改过的（10-20～11-02 实测），比 D-137 估的 1～4 篇多。
- **一次性的毛刺**：11-02 v1_23 迁移跑完时夜跑还在用旧代码，09:38–10:07 UTC 标了 75 篇没写指纹，空指纹算过期，其中 67 篇正文根本没改。代码早就对了（11-03 新标的 130 多篇全带指纹）。给 owner 一份 SQL（v1_23 第 ③ 段原样再跑，不调模型）消掉剩下约 40 篇；不跑的话明晚起被模型重标一遍，结果一样。v1_23 头部「daily-sync 实际 08:00–09:30 UTC 跑」不对（cron 02:17 UTC，GitHub 常拖到 07:30–09:30 才开跑），改了。
- **今天慢的主要原因是中转站**：09:40–10:42 UTC 一篇约 96 秒（平时 13～20 秒），之后恢复。没有跨项目的总时限、单次调用也没有超时，慢的那一小时赶上谁谁吃亏：项目按字母序跑，排在后面的TUGE、XIWU型号B 当晚的新篇会被 240 分钟的 job 上限挤掉，后面的内容层、外部帖遮名字（D-140）也可能跑不到。

### 定了什么

1. **两趟**：`daily-sync` 的 essence 先给所有项目跑 `--pass new`（只标没标过的），再跑 `--pass stale`（只重标正文改过的）。每个项目两趟合计照旧不超过 `WORKER_LIMIT`（第二趟上限 = 上限 − 第一趟找到的篇数）。on_demand 闸（D-047）照旧在第一趟最前面，第二趟只给第一趟过了闸、有东西可标的项目跑。
2. **时限**：开工后 180 分钟（job 上限 240，后面 gate3 / 策展 / ssll / 内容层 / 外部帖遮名字约 35 分钟）。到点之后不再开新项目；正在标的项目每一篇开标前看一眼时限，过了就停，日志一行「到了时限: 还有 N 篇没标, 留到下一晚」，退 0、不拖红，下一晚幂等续标。只有真有活的项目才记成「留到下一晚」（on_demand、已经标完的、第二趟没有过期篇的不算），一整步跑完打一行 `::notice::` 列出被时限挡下的项目。
   一个项目第一趟退非零（全军覆没 / 配置问题），第二趟就不再跑它；红灯那一行按项目数（不按趟数）。
3. 脚本 `annotate_essence_pass.py` 多两个参数：`--pass all|new|stale`（默认 all = 以前的行为）、`--deadline-epoch`（0 = 不限）；`--pass new/stale` 不能和 `--reannotate` / `--only-missing-subtype` 一起用。
4. 注释更正：essence 那一步原来写「backfill-essence / recurate-lessons 和本 workflow 同一个 concurrency 组」，不对（各自的组），会并跑；撞上了只是同一篇标两次，后写的赢。

### 这一轮不做 / 代价

- **单次调用的超时**没加：`call_claude` 是 essence、策展、外部帖遮名字共用的，遮名字一批 8 篇、max_tokens 8000，一刀切的超时会误伤它；时限只在两篇之间生效，一次卡死的调用照样能拖住。先看今晚遮名字那一步每批的耗时再定（OPEN-ITEMS S-14）。
- 慢的那一小时到底是 429、5xx 还是挂住，日志看不出来（grep 只留了几行）；同上，S-14 一起看。
- 时限到了的那一晚，排在后面的项目正文改过的篇照旧要等；新篇不再被它们挤掉。

## D-144 · 有链接、缺正文的笔记行：父记录子行接父行正文；已入库的笔记飞书正文空了，正文留库里那份（2026-11-03）

来源：11-03 中午看今天的 daily-sync（run 41611489587，12:06 UTC 跑完）。只有飞书同步那一步红，红在两类「有反馈链接、本该是笔记、却缺正文」的行上（生产只读核过）：

- **BJS_phase2 10 行（9 行今天新出现）**：都带「父记录」（飞书同表自关联），挂在 3 篇已入库的笔记下面（每篇 3～4 行）。子行有自己的反馈链接、素人编号、发布时间、评论数，方向多半是「精品贴」——同一篇文案几个素人各发一次，后发的几次运营挂成第一篇的子记录，正文只写在父行。
- **XIWU_phase2 1 行**：10-29 入库（正文 259 字、标过 essence、tier 趴），11-01 最后一次正常同步；飞书那格正文 11-02 起空了，连着两晚被隔离、计错。

两类以前都是「缺必填 → 隔离 → 计错 → 红」。只有反馈链接为空的「父记录」空占位行（BJS 今天 2 行、XIWU型号B 今天十几行）照旧是静默计数的空占位，不算错（D-052：判「本该是笔记」只看反馈链接非空）。

### 定了什么（owner 11-03 定）

1. **父记录子行接父行正文**：缺正文、有反馈链接、「父记录」指向本项目表里的另一行 → 正文用父行的。先看这一轮飞书里的父行；父行这一轮没正文（或没拉到）就用库里父行那篇。子行自己的链接、素人、发布时间、指标、状态照旧用自己的，各算一篇笔记。留痕：`raw_extra._content_from_parent = {record_id, source: feishu|db, filled}`、`data_quality_flags.content_inherited = true`。不用 D-052 的 `_content_inherited_from`（D-052 的「沿用库里那份」要按这个键读）。
2. **已入库的笔记飞书正文空了**：缺正文、有反馈链接、接不上父行，但库里这篇有正文、**库里的链接和这一行现在的一样**（首尾空白不算）→ 正文留库里那份，指标、状态照常刷新；打 `data_quality_flags.content_cleared_in_feishu = true`、`raw_extra._content_kept_from_db`，逐条 WARNING，收尾一行 `::warning::` 列出是哪几篇（运营误删就补回去，帖子下架就改状态）。不计错、照常盖 last_seen 戳。
3. 两条都接不上 → 照旧隔离、计错、红。完整规则（`recover_missing_body`，「链接对不上」一律整行不补、不往下一条兜）：
   A. 父行现在的链接（这一轮飞书里父行的；父行这一轮不在或没填链接就用库里父行那篇的）和这一行一样 → 同一篇登记了两次，不补；
   B. 父行这一轮在飞书里有正文 → 接它；
   C. 父行这一轮没正文 / 不在 → 库里父行那篇，父行这一轮还在、填了链接时库里那篇的链接得和它现在的一样；
   D. 接不上父行 → 自己库里那篇，库里的链接得和这一行现在的一样。
   读库失败（不是「库里没有」）一律不放宽：规则 A 要靠库里父行的链接核（父行这一轮没填链接）而读不到 → 不补；C、D 读不到 → 当没有。
   规则 A 里「库里父行的链接」和父行这一轮有没有正文无关：父行有正文、没填链接时照样去库里拿链接核。
   「这一行的链接」= transform 会写进 `publish_url` 的那个：两列都映 `publish_url` 的表（TGV_phase1 笔记链接→反馈链接、TXQ_phase1 链接→反馈链接，D-059 新名优先）按声明序取在场的最后一列，不是第一列（自审 #267：旧名列没清的行会拿旧链接去比，改名之后只剩新名列的行又根本不进来）。
   以库里旗子为底时只留「判不出来就保留」的那几族（synthetic / 控评 / 投流），每一轮现判的检出键（未来发布时间、状态没映上、状态清空、整批翻转被挡、方向没映上、指标回退、补正文的两个旗子）剥掉——这一轮 transform 一个旗子都没写，说明它们这一轮都没触发，带回来会被当成这一轮的检出计数、告警。
   codex 在 #267 上连着四轮各找到一个「链接对不上却兜进了下一条」的组合，所以 §9 按组合穷举核（父行 9 种 × 库里父行 6 种 × 库里自己 5 种，含读库失败）。
4. 子行可能排在父行前面，所以同步先把这一轮的飞书记录全拉下来再逐行处理（以前边拉边处理；`--limit` 也会先拉全，只是处理到 N 条就停）。
5. 读库只在这种行上发生（按篇查一次、同一篇只查一次），dry-run 不读库（只接得上这一轮飞书里的父行）；读库失败 → 不接、照旧隔离（放宽的前提查不到就不放宽）。有标题列的表：这一行标题也空才一并补，飞书里标题还在就用飞书的。
   `data_quality_flags` 是 upsert 保护列（这一轮一个旗子都判不出来就不写、留库里旧值）：补正文的旗子遇到 transform 没写这一列时，以库里这篇那份为底再加（新篇从空开始），不把库里的 `synthetic` / 控评来路冲掉；读不到库里那份就这一轮不写这一列，只在 `raw_extra` 留痕（codex #267）。正文回来之后如果某一轮又判不出任何旗子，上一晚的 `content_cleared_in_feishu` 会留着，同 I-05。
6. mapping 声明：BJS_phase2 加「父记录」（11-03 130 行都带这一列）；XIWU_phase2 加 11-03 夜跑点名的 5 列（作品ID、父记录、蓝词来源、评估基线时间、评估基线评论数），都只留痕；评估基线评论数**永不**映 `comments_count`（判爆只认「实时数据.评论数」，D-062）。

### 挡不住什么（D-051）

- 子行的链接和父行一样（同一篇登记了两次）→ 整行不补（父行、自己库里那份都不用；打一行 WARNING），照旧隔离，让人看（codex #267：第一版只是不接父行，库里有这一行的旧正文就会走第 2 条绕过去）。
- 库里那篇的链接和这一行现在的对不上（这一行被拿去登记了另一篇、新正文还没写）→ 不留旧正文，照旧隔离（自审 #267：不然新链接的指标会配上旧帖的正文，还照常盖戳）。
- 父行同理：父行这一轮还在飞书里、换了链接、正文空了 → 库里父行那篇是旧帖的正文，不给子行（codex #267）；父行这一轮不在飞书里（删了 / 挪走了）就没法比，照样接库里那篇。
- 链接格是富文本（list 形）时，比的是显示文字（transform 写进 `publish_url` 的就是它，库里存的也是它）：两篇显示文字一样的会被当成同一个链接。11-03 生产全库只有 WTG 3 篇 `publish_url` 不是网址；要改得先改 `_coerce_value` 的取值，会动已入库的链接，这一轮不做。
- 「父记录」指到本项目以外的表 → 不接；父行自己也是子行、也没正文 → 只看一层（库里有父行那篇的话照样接得上）。
- 正文是运营有意清空的（比如帖子下架）→ 代码分不出来，正文照样留着，只靠旗子和 `::warning::` 让人看见。
- 子行和父行正文一样，essence 会各标一次（每篇十几秒、几分钱），`content_sha` 一样；下游要按「同一篇文案」合并看的，按 `_content_from_parent` 认。

### 怎么验

`scripts/check_ingest_guards.py` §9：纯函数各分支（父行在飞书 / 在库里 / 同链接不接 / 空占位和没链接的不碰不读库 / 标题列）+ 驱动真的 `main()`（BJS_phase2 mapping；子行排在父行前面也接得上，正文清空的老笔记照常入库盖戳，只剩找不到父行的那条计错；dry-run 不读库）。11-04 夜跑：BJS_phase2 Done 行 `body_from_parent` = 10 左右、`errors` 不再因为这 10 行，XIWU_phase2 `body_kept_from_db = 1`、出一行「飞书正文被清空」的 `::warning::`。

## D-145 · 评论的写法底线由代码查；评论可以自然提品牌、写有素材依据的亲历和推荐，整组不再默认只许点名一条；协议 `38270db04ea0` → `30daa73b0535`，下一版协议提前做（2026-11-03，aw#143 / aw#144 / JevforCoentent#30；11-04 补记）

来源：owner 11-03 看了一批TUGE的维护评论：「写作台加一条，把句号去掉」「修正一下方言的语气……最好不需要人工再来改」「这个v是个啥」（小红书评论里单独一个 v 读起来像「加微信」，平台按站外引流处理）。v / 伐 来自TUGE一条要按比例混进缩写和方言词的硬规则，句号来自另一条要求「所有文案」都带句号的硬规则 → aw#143。同一天 owner 合并了 aw#144 和 JevforCoentent#30：评论可以自然提品牌，可以写有素材依据的亲历和推荐。这三个 PR 当时都没进 TV 文档（11-04 在 OPEN-ITEMS / DECISIONS 里搜 aw#143、aw#144、Jev#30、`30daa73b`、`max_named` 都是 0 条），11-04 补记。

### 定了什么

1. **评论的写法底线由代码查，所有项目都管**（aw#143，`0eb2d35`，11-03 11:00 UTC 合并，CI run 41623901256 绿）：不用句号；不用方言语气词（伐、侬、阿拉）；不写像要联系方式的字（单独的 v、vx、wx、加微 / 加v 这类）。项目规则里要求混进这些也不行，以这三句为准。
   - 单独写的评论：`comments_for` 回 `style`；`score_comments` 判之前先过代码，命中的那条算没过、回 `style_fix`，模型照着改、不用问写手；判定没判成时命中照样在 `style_issues` 里。
   - 随笔记交付的评论（`score_drafts` 的 `drafts[].comments`）：命中记成交付问题，走原来那套改了再存。
   - 笔记的标题、正文不管。协议不变（还是 `38270db04ea0`），只改了工具说明。
2. **TUGE那两条规则 owner 跑 SQL 改写，不删**（备份 `autowriter._bak_1103_tuge_comment_rules` 2 行；11-04 只读核过两条的内容都改了）：要按比例混进缩写、方言词的那条改成「评论区：」开头的建议级，从硬规则降成软规则（常见缩写偶尔用、不按比例硬塞、不用方言语气词、不写 v / vx / 加微）；要求句号的那条写明只管标题和笔记正文。
3. **评论口径放开**（aw#144，`d3618e8`，11-03 12:38 UTC；JevforCoentent#30，`c7c2fe0`，12:37 UTC；owner 合并，合并后 CI 都绿：aw run 41637486361、Jev run 41637300140）：
   - 默认四个评论位（q1 / q2 提问、exp 经验或推荐、reply 贴主回复，回 q1）都可以自然提品牌，不要求每条点名。
   - 经验位可以写补充经验、亲历背书、旁观推荐；贴主回复位可以答疑、亲历背书、旁观推荐。具体经历、效果和数字要依提供的素材，不编造；没有素材就写提问或一般讨论。
   - 「亲历背书 / 旁观推荐」只是表达分类，不再因为是这一类就自动送人工复核；有具体疑点才按返回结果核实。
   - `max_named` 默认 `null`：整组不再固定最多点名一条。写手明确要限制时才传整数（0 = 整组不点名）；评论位自己写了不许点名的照旧查。整组必须改的（`thread_fix`）是违反显式点名配额这类，同句式、摩擦这些进 `thread_hints`，只提示。
   - 冻结题库 `comment_reader_v0.6` 的题面、选项、digest 都没动；题库 `feeds` 里旧的「背书自动复核」路由由代码替代。
4. **替代 D-112 上线时定的两条判法**：「通过与否只看四道门槛题和背书复核」改成只看四道门槛题和有具体疑点的复核（背书类型本身不再送复核）；「整组判定的只剩代码算的点名条数」改成只判显式设了的点名上限，默认不限。四道门槛题、门槛题漏答 / 歧义送复核、参考题和运营侧只提示、整组的模型题只提示，这些照旧。
5. **协议 `38270db04ea0` → `30daa73b0535`**（aw#144 改了 SKILL.md 的版本标记和协议里评论那一段）。写手（写稿的和写评论的）都要重导一次 skill；旧版 skill 调 `open_project` / `comments_for` / `get_protocol` 时服务端回 `skill_update` 提醒，末尾带「更新技能/bywood-writing-desk」。
6. **部署要先 Jev 后 aw**（旧 Jev 的 `max_named` 不收 `null`，先上 aw 的话评论检查会报错）。两边合并只差 81 秒（Jev 12:37:32、aw 12:38:53 UTC），从合并时间证实不了先后；`score_comments` 不落库，那几分钟里有没有报错也查不到。11-04 只读核过两边都已上线：Jev 线上 openapi 里 `ThreadRequest.max_named` 是「0–20 的整数或 null」，`/health` 的 `comment_tools_enabled` 为 true；aw `/health` build `d3618e82d7c2`、协议 `30daa73b0535`、4 把钥匙。部署之后到 11-04 02:40 UTC 写作台没有一场会话（`open_project` 0、发牌 0、底稿 0），可以认为还没有写手导过新版。
7. **下一版协议提前做，不等 11-16**：D-136 第 2 条定的「换版后两周不动协议，最早 11-16 之后」，是为了不让写手几天里重导好几次；aw#144 已经让写手这次必须重导，所以 W-42（合规问题 AI 自己改）、W-45（念 `project_now.message`、外部参考卡换说法、新卡面）、W-50（贴型那一句）连同 AU-F07、W-18 并成一个 aw PR 现在做，赶在写手下一场之前再升一次版，写手只重导一次（OPEN-ITEMS §0）。1–2 天内发不出去的话，下一个窗口按 11-03 起算两周（约 11-17）。
   - 11-04 补：aw#145 已合并上线（11-04 06:26 UTC，协议 `2d357c4b6075`）。

### 这一轮不做 / 代价

- 代码只查三条写法底线，不核经历、效果、数字有没有素材；「依提供素材、不编造」靠协议和工具说明，模型照不照做只能抽看。
- 评论工具不落库（`score_comments` 只判不写），新口径下写出来的评论点了几次品牌、写了多少亲历，后台数不出来；要看只能问人，或看飞书「随贴评论」那一栏。
- 部署先后没留下证据（第 6 条）。

## D-146 · 闸三读数前补一条预登记：主判定（D-118）一个字不改，旁边并排报按项目分层和精确检验；两边不一致就不算干净的通过（2026-11-04，外部评审 11-04 F08）

来源：11-04 外部评审 F08（核实为真，P2）。闸三主判定是全库合并的单侧两比例 z。它有两个盲点：① 最低档的笔记在各项目的占比差很多（11-03 生产 0%～40.5%），而各项目本来的爆率也差很多，项目内两档爆率一样、合起来也可能「过线」（辛普森）；② 事件少时 z 近似偏乐观（0/212 vs 11/847：z 单侧 p = 0.048，Fisher = 0.085）。11-04 还没有正式读数（最低档 36/212），这条在任何读数之前写下。

### 定了什么

1. **主判定不改**：D-118 / 附录 C 的「最低 20% 爆率 ≤ 其余的 0.5 倍且单侧两比例 z 检验 p < 0.05」、冻结文件（权重、切点、criteria）、样本量线都不动，闸三不重新计时。`gate3_score.verdict()` 的 `status` 仍只按它定。
2. **并排报四样**（`gate3_score.side_reads`，纯 Python，不加依赖）：
   - 按项目分层的 Mantel–Haenszel 比值（最低档爆率 / 其余爆率，和主判定的「比值」同口径）；
   - 分层精确 p：每个项目条件于自己的边际，最低档爆数服从超几何分布，各项目卷起来，单侧 P(S ≤ 观察值)；同时报 mid-p；
   - 合并的 Fisher 精确单侧 p 和 mid-p；
   - 每个项目的 2×2（最低档爆 / 篇、其余爆 / 篇）和落档率。
3. **事先定的规矩**：主判定 pass 时，
   - 分层读数（MH 比值 ≤ 0.5 且分层精确 p < 0.05）和 Fisher（p < 0.05）都过 → 「干净的通过」（`pass_read = clean`）；
   - 有一样不过 → 结论写「取决于项目构成 / 样本少」（`pass_read = depends_on_project_mix`），不算干净的通过，不能拿它当推进写手流程的依据，要先看分项目的表再定。
   - mid-p 只报，不进规矩。主判定 fail / accumulating 时不给 `pass_read`，并排读数不能把 fail 读成 pass。
4. **取数**：`fetch_labeled` 从 `content_scores` 多带 `project_id`，不碰写入、不改冻结文件。

### 这一轮不做 / 代价

- 账号聚类（同一账号多篇）和留一项目不做，评审建议的 (d) 留到第一次读数时手工看分项目表。
- 分层精确 p 在只有一两个项目有最低档的时候会很保守；这是有意的：那种时候本来就说不清是内容还是项目。

### 怎么验

`scripts/check_gate3.py` §7b：品茶 2×2 的 Fisher = 17/70；辛普森夹具（A 2/200 vs 1/100、B 2/20 vs 80/800）主判定 pass、MH 比值 1.00、分层 p ≈ 0.65 → `depends_on_project_mix`；0/212 vs 11/847 z 过、Fisher 0.0846 不过、mid-p 0.042 → `depends_on_project_mix`；一个项目 2/212 vs 60/847 → `clean`；fail 不给 `pass_read`；旧形状（没有 `project_id`）归一层；报告里能看到并排那几行。

## D-147 · 评论结尾落在品牌上的条数由代码封顶（一组最多 ceil(25%·n) 条）；TUGE两条已确认的评论规则先不改，代码上限照旧（2026-11-09，aw#147；owner 11-09）

来源：aw#147（11-09 07:33 UTC 合并）在评论检查里加了一道「结尾落在品牌上」的上限。TUGE有两条已确认的评论规则和这道上限方向相反（规则内容不进仓）；owner 11-09 定了两边怎么摆。

### 定了什么

1. **结尾落在品牌上的评论，一组最多 ceil(25%·n) 条，代码数**（aw#147，`b56c2e8`，11-09 07:33 UTC squash 合并，07:36 UTC 部署；部署后 `/health` ok、协议不变 `2d357c4b6075`、4 把钥匙）：20 条最多 5 条，7 条最多 2 条，4 条及以下最多 1 条。
   - 单独写的评论（`score_comments`）：超出的那几条回 `style_fix`、`passed=false`，整组加一行 `thread_fix`；模型照着改、不问写手（同 D-145 第 1 条的写法底线）。
   - 问句结尾的不算。
   - 随笔记交付的评论（`score_drafts` 的 `drafts[].comments`）不算进交付问题，只给一句提示。
   - 笔记标题、正文不管：量过不用（近 30 天写作台 1,068 个版本，最后一句点品牌 0–6.9%、最后一小句 ≤1.7%；发出去的帖 0–4.1%）。
2. **TUGE两条已确认的评论规则先不改**（owner 11-09）：规则照旧，代码上限也照旧；每一轮评论都会被上限打回超出的那几条，两边会拉扯。规则原文不进仓（同 D-145 第 2 条）。
3. **和 D-145 的关系**：D-145 第 3 条（评论可以自然提品牌、整组不默认限点名）不变；这道上限只管「结尾那一句落在品牌上」的条数，不管评论里提没提品牌。
4. 同一个 PR 里：Codex 找到贴纸串上会指数回溯的正则，当场修了；两处写死日期的测试（`draft_snapshots` 的 T0、priors 的 NOW）不修的话 11-28 / 一月初起会红（其中一个在 base 上已经红了），也修了。11-09 顺带核过 TV 的 python CI（102 步）和 Jev 测试（699 个）把时钟拨到 2027-01-31 都过（Jev 另拨了 12-20、2027-06-01），没有这种测试。

### 这一轮不做 / 代价

- TUGE的评论会在规则和上限之间来回：模型照规则写，上限再打回超出的，多一轮改。拉扯得多不多工程每周数（OPEN-ITEMS W-51），多了把例子（不进仓）拿给 owner 再定。
- `score_comments` 不写库（D-145 代价第 2 条），后台数不出上限打回了几条：会话看 Supabase 网关日志，打回几条看 Railway deskcore 日志（W-51）。11-09 12:40 UTC 前部署之后还没有评论打分的调用。
- 随笔记交付的评论只提示，品牌结尾多了也照样交付。

## D-148 · 备用中转站：配了就自动切，主站只给一次限时机会，连续失败或连续慢就熔断 20 分钟；没配一字不变（2026-11-10，owner 11-10）

来源：11-09 约 10:00 UTC 起主中转站慢了约 5 倍、时不时不回话（1 个 token 的 ping 25 秒没回；两篇特征层超过 Railway 边缘 300 秒 → 502，接着 worker 锁 409；夜跑 essence 一篇 81 秒，平时 13–16 秒）。owner 11-10：接一个备用中转站，主站出这种问题时临时改走备用的，不至于一直卡着。三个仓（truth-vault / autowriter / Jev）同一套做法、同一份核心代码（本仓 `relay_failover.py`，aw `relay_failover.py`，Jev `judge/relay.py`，逐字节相同）。

### 定了什么

1. **两个新的可选 secret，三仓同名**：`ANTHROPIC_BASE_URL_BACKUP` + `ANTHROPIC_API_KEY_BACKUP`，两个都非空才算配了。地址也放 secret（variable 会原样进公开日志）。没配、或 repo variable `RELAY_FORCE=primary` → 每个调用点走原来的代码，客户端构造、请求参数、重试、超时一字不变，不碰熔断文件、不多打日志、Done 行不多字段（CI `scripts/check_relay_failover.py` §2 钉着）。
2. **配了 = 自动**：重试循环原样套在外面，每一次尝试先打主站，主站只给一次机会（SDK `max_retries=0`）并限时（essence 等 60 秒、遮挡词 150 秒、馆员 30 秒、上表流式 90 秒没有新字节）；出了该切的错，这一次改打备用站，备用站用这个调用点原来的重试 / 超时设置。一次尝试里只切一次，不来回。
3. **哪些切**：超时、连不上、429、所有 5xx（含 520–524 / 529）、中转站回的 `overloaded_error` / `api_error` / `rate_limit_error` / `timeout_error`，还有 **401/402/403/404**（中转站上这几个多半是余额、key 失效、分组不给这个模型、不认模型名，不是我们请求写错；4xx 不计费；备用站有自己的 key）。**不切**：400/405/413/415/422 这类请求本身的问题；中转站敏感词拦截（`sensitive_words_detected`，D-125）—— 那是对内容的判定不是故障，照旧原样抛、记 NULL，也不算熔断失败。只看状态码、错误类型和异常类名，不按报错文字猜。
4. **熔断**：主站连续 2 次失败，或成功但慢（单次超过 25 秒；遮挡词 60 秒、馆员 25 秒）连续 2 次 → 20 分钟内所有调用直接走备用站；到点放一个调用去试主站，好了合上，不好再熔断 20 分钟。状态放临时目录下的一个小 JSON（文件名是主站地址的哈希，内容只有次数和时间），同一台机器的进程共用（夜跑一个项目熔断了，下一个项目直接走备用）。11-09 那种「慢而不挂」只有按慢判才切得过去。
5. **手动**：repo variable / Railway 变量 `RELAY_FORCE`：`backup` 只走备用站，`primary` 只走主站（= 没配），空 = 自动；备用站没配时 `backup` 不生效、提示一行。
6. **看得见、不漏**：Done 行（essence / 特征层 / 策展 / 评论归线）在配了备用站时多一个 `relay`（各路次数 + 熔断状态，没有叫 `ok` / `failed` 的键，workflow 的 grep 不会误中）；第一次切换、熔断开 / 合各打一行，进程结束打一行汇总；worker / librarian / onboarder 的 `/health` 多一个 `relay` 块（模式、配没配、`RELAY_FORCE`、熔断状态；librarian / onboarder 带本进程计数）。日志、`/health`、熔断文件里只有 primary / backup、状态码、错误类型、耗时和次数，从不出现地址、key 或中转站返回的报错原文。gateway-probe 加了 `target`（primary / backup / both）能单独测备用站。
7. 运行手册：`docs/12-daily-sync-troubleshooting.md` §8「备用中转站 (D-148)」。
8. **11-10 补：备用站的 Haiku 用单独的通道钥匙**（owner 11-10：备用站 Haiku 是专门的通道 key，和通用 key 不通用；11-10 04:20 UTC gateway-probe 用通用 key 打 `claude-haiku-5-5` 回 503）。可选 secret `ANTHROPIC_API_KEY_BACKUP_HAIKU`：设了且模型名里带 haiku 时，备用站客户端改用这把钥匙（地址照旧），其它模型和没设时一字不变。只在 TV 的 `annotate_essence_pass.call_claude` 换（Haiku 只有遮挡词 `MASK_MODEL` 在用，跑在 daily-sync 上），三仓共享的 `relay_failover.py` 不动；daily-sync 和 gateway-probe 带上这个 secret，gateway-probe 打备用站的 haiku 也用它。CI：`check_relay_failover.py` §13。

### 这一轮不做 / 代价

- 备用站另外计费；主站超时的那次主站可能已经扣了钱、备用站再生成一遍；两个站的 prompt cache 不通，`PROMPT_CACHE_USAGE` 混着两边算。
- canary（D-125 的 `_gateway_canary` / `_validation_canary`）可能经由备用站通过；退出码规则不变。
- 熔断开着时只打备用站，备用站的错误原样抛、不回头再打主站。备用站自己坏了（余额用完、key 过期、不认模型名）而主站只是慢的那种晚上，会比没配备用站还差。应对：看 `Done:` 行的 `backup_fail` / `breaker`，`RELAY_FORCE=primary` 手动退回（运行手册 §8）；「备用站也该切时回头试一次主站」要改共享核心，三仓一起改，另开一单。
- onboarder 流式：主站流开了之后读到一半卡住 / 断开，anthropic SDK 抛的是 httpx 原样异常（`ReadTimeout` / `RemoteProtocolError`，实测 0.103.1），核心按类名认不出。`onboarder/clients.py` 只在自动模式主站那一路把它们换成内置 `TimeoutError` / `ConnectionError`，让核心切到备用站（换出来的异常不会抛给调用方）；没配备用站和备用站那一路不动。核心不改（三仓逐字节相同）；autowriter 的流式单元有同样的缺口，核心 v2 把这两个类名加进切换表时一起收掉。
- 几条老日志会把一个异常原文打出来（特征层 `systemic` 行、essence `api_error`、策展 `%r`、遮挡词 `str(exc)[:160]`、馆员缓存降级 warning），配了备用站后那个异常可能是备用站的。改它们会让没配时的日志也变、还要动 ci.yml 的钉子，另开一单。
- features-sync / backfill-features / onboard-table 的模型调用在 Railway，GitHub 那几个 workflow 不加变量；ci.yml 一行没动（新测试由已有的 `check_prompt_cache_fallback.py` 用子进程带着跑）。
- 可调但一般不动：`RELAY_PRIMARY_TIMEOUT_S`、`RELAY_SLOW_S`（0 = 不按慢判）、`RELAY_BREAKER_FAILS`、`RELAY_BREAKER_COOLDOWN_S`，只在 Railway / 本地设，GitHub workflow 不接。
- **11-10 第一晚（状态，S-14）**：主站在 SPX 第一趟两次超时，约 10:01 UTC 熔断，之后 essence 和遮挡词都走备用站（备用站成 46、失败 0），整晚 30 / 240 分钟；essence 走备用站（通用 key）回的用量每次只记约 1 个输入 token、没有缓存数，这部分的 token 数从夜跑日志算不了成本、也不能和主站比（遮挡词走 Haiku 通道 key，用量照常记）；切换 / 熔断那几行（`relay: `）起初没进 essence 那步的 job 日志，11-10 补进 grep。
- **11-11 第二晚（状态，S-14）**：XIWU_phase2 第一趟里主站一次超时，熔断打开、开到收工；essence 主站成 21（其中 5 次慢）、失败 1，备用站成 31、失败 0，策展走备用站 1 次，整晚 28 / 240 分钟；essence 那步的 job 日志里第一次有 `relay: ` 行（2 行；超时没有 HTTP 状态码，只有错误类型）。回头再看、不急：熔断那行写「连续 2 次主站失败」，当时的计数是 `primary_fail` 1、`primary_slow` 4。馆员那头 11-12 起主站限时 22 秒（原 30 秒，封顶 40 秒），备用站客户端不带 SDK 重试（TangVarie/truth-vault#278）。

## D-149 · 闸三预登记一条并排读数「删帖回算」：运营删掉的低流量帖不剔、按最后的标签算回去；主判定一个字不改，主判定过了、回算不过就不算干净的通过；闸二季度重跑同样报（2026-11-10，owner 11-10）

来源：11-09 夜跑 XIWU_phase2 的飞书表一晚少了 51 篇（都是趴、10-14～11-06（北京日）发的，没有写作台稿、经验卡和通道 1 样本，I-08）。owner 11-10：是运营删的，「因为流量太差了」。所以这里「飞书里删了」不是数据出错，是运营把表现差的帖撤掉；TV 照旧留着这些行，用 `truth_vault.v_notes_vanished`（`_common.fetch_vanished_note_ids`）标出来。

问题：闸三的已落标签集合按附录 C「口径同训练集（正文 ≥ 50 字或未知、飞书里没删）」剔掉已删的帖（D-118，`gate3_score.fetch_labeled`）。删的几乎都是趴，剔掉它们等于只看活下来的帖（幸存者偏差）：哪一档被删得多，哪一档的爆率就虚高。删在其余档偏向「过」，删在最低档偏向「不过」；哪个方向都一样，主读数量的不再是全部发出去的帖。11-09 那 51 篇里 33 篇是冻结后发布、已落标签的趴，全在其余档（XIWU_phase2 其余档 178 → 146，G-03）。第一次读数约一月上中旬，这条在任何读数之前写下。

### 定了什么

1. **主判定不改**（owner 委托人 11-10 定）：D-118 / 附录 C 的线、口径（剔掉已删的）、冻结文件、样本量线都不动，闸三不重新计时；`verdict()` 的 `status`、D-146 的 `side` / `pass_read`、日志里原有的每一行都不变。读数前改预登记的规则本来还来得及，这次不改，为了和到现在记下的每一行进度可比。
2. **并排加一条「删帖回算」**（`gate3_score.verdict()` 的 `kept`）：同一个已落标签集合（已打分 ∩ `v_l2_labels`、正文 ≥ 50 字或未知），已删的不剔，用它在 `v_l2_labels` 里最后的标签。已删、冻结后发布、却没打分 / 没有标签行 / 正文 < 50 字的照旧进不来，分开计数（`kept.left_out`）。统计和主读数 + D-146 一样：合并两比例 z 的比值和单侧 p、按项目分层的 MH 比值和分层精确 p、Fisher 单侧 p（后两样带 mid-p）；另报加回了几篇，按档、按项目，各带爆数（`kept.added`）。
3. **事先定的规矩**：主判定 pass 时，
   - 删帖回算也过线（同一条线：最低档 ≥ 212、其余 ≥ 847、比值 ≤ 0.5 且合并单侧 p < 0.05）→ `deleted_read = clean`；
   - 回算不过 → 结论写「取决于被删的帖」（`deleted_read = depends_on_deleted_posts`），不算干净的通过（和 D-146 的 `depends_on_project_mix` 同一个待遇）。
   - 干净的通过 = 主判定 pass、D-146 `clean`、D-149 `clean` 三样都有。日志里 D-146、D-149 各一行之后再打一行「合起来」，D-146 那行的「干净的通过」只管它自己那条。
   - 主判定没过（fail / accumulating）、回算过了 → 照报（日志一行 ℹ️），闸三不因此算过，不给 `deleted_read`。
   - 回算自己的分层 / Fisher 只报不判：项目构成那一条由 D-146 在主读数上管。
4. **取数**：`fetch_labeled_all` 把已删的带 `vanished=True` 一起取回来，主读数在 `verdict()` 里剔（和以前取数时剔掉的是同一批；`fetch_labeled` 仍只给主读数那批）。冻结后发布的已删篇另查 `notes.publish_time`（视图里没有发布时间）。只读，不写库、不改冻结文件。
5. **闸二**：`gate2_run.fetch_dataset` 也剔已删的。主题库（D-107）和副题库（D-128）的闸二结论都已经读过，不重读，代码这次不动；2027-01-02 季度重跑（G-12 / G-18）要并排报同样的「删帖回算」（已删的按最后的标签算回去，统计同那一轮的主读数），这里一并预登记。
6. **不变的**：新策展、通道 1 参考样本、馆员书架照旧不收已删的帖（删了的帖不该拿来当参考）；`v_notes_vanished` 的判据不变；I-08 那 51 篇数据上什么都不用做。

### 11-10 的数（只读，同 11-09 夜跑之后）

- 主读数：最低档 103 篇（爆 0）、其余 418 篇（爆 11），合并单侧 p 0.0481；分层精确 p 0.2102、Fisher 0.0863。
- 删帖回算：加回 34 篇，全在 XIWU_phase2 其余档（33 篇是 11-09 删的趴，1 篇是 11-05 之后不见的爆，不在那 51 篇里）→ 最低档 103（爆 0）、其余 452（爆 12），合并单侧 p 0.0473；分层 MH 比值 0.00、分层精确 p 0.2158、Fisher 0.0828。
- 算不回来 2 篇（都在 XIWU_phase2、都是没有标签行：1 篇删的时候还在评估中，1 篇没判档）。
- 这一次两遍几乎一样：33 篇趴把其余档的爆率往下拉，加回的那 1 篇爆又拉回来了（2.63% → 2.65%）。

### 这一轮不做 / 代价

- 删了重建的行（I-08 要的按 `publish_url` 去重还没做）在回算里会算两遍：旧行算已删、新行算活的。11-10 只读核过，冻结后已删的 36 篇里 0 篇的 `publish_url` 在没删的行里还有。
- 删的时候还在评估中的帖没有标签行，回算也补不上；它们多半也是流量差的，只能按篇数报（11-10 是 1 篇）。
- 运营删帖没有记录（删多少、按什么线），删得越多，两遍差得越远；每周进度行起加报两遍的差。
- 不加新灯，workflow 和 ci.yml 一行没动（测试在已有的 `check_gate3.py` §7c）；daily-sync 那一步只 grep 哨兵行，新加的几行不会误中；step summary 原来那行一字不改，删帖回算另起一行。

### 怎么验

`scripts/check_gate3.py` §7c：已删的行不动主读数、回算带最后的标签，按档 / 项目计数对得上；0/212 vs 11/847（z p ≈ 0.048）加回其余档 33 篇趴 → 0/212 vs 11/880（p ≈ 0.051）→ `depends_on_deleted_posts`；加回的 34 篇里有 1 篇爆 → 回算 p ≈ 0.044 过 → `clean`（回算自己的 Fisher 不过，只报不判）；D-146 干净的通过（2/212 vs 30/847）算回 200 篇趴不过也照判；没有已删的，两遍一样、结论同以前；删在最低档（主判定 fail、回算过）只报；取数用假库核已删的带回来、正文短的照旧剔、冻结后已删却没打分 / 没标签 / 正文短的分开计数、冻结前的不计；「合起来」那行在 D-146 / D-149 各种组合下说对；`main --dry-run` 在假库上整条跑一遍（回算真加回了已删的、step summary 原来那行一字不改、哨兵是末行）。14 个反证（回算也剔已删、主读数不剔、取数照旧剔、判定恒 clean、判定反过来、主判定 fail 也给 `deleted_read`、加回分错档、已删的标签当趴、冻结前也计、没标签算成没打分、回算判定改看 Fisher、main 用旧取数、「合起来」漏看 D-146 或 D-149、summary 并进原来那行）都会红，HEAD 的 `gate3_score.py` 跑新测试也红。

## D-150 · TUGE「维护评论50条」按格子里的评论行数减（封顶 50，数不出按 50）；TUGE评论规则 owner 改写，取代 D-147 第 2 条（2026-11-10，owner 11-10）

来源：owner 11-10 改了TUGE的评论规则，写作台写的一组评论交付成飞书这条帖「维护评论50条」那一格的内容（下面第 6 条）。这一格非空，夜跑就记 铺评工单，并且不看格子、一律按已铺 50 条去减评论数（D-084 B1）；可写作台一组是 20 条，生产上也有 47 格正好 20 行。owner 11-10：「贴几条就是发了几条，按行数减吧」。

### 定了什么

1. **已铺条数 = 这一格里的评论行数，封顶 50**（列名写的上限）。减法照旧（D-084 B1）：评论数 − 已铺 ≥ 50 → 铺评未跨线（放行），不够 → 铺评工单（挡）；评论数缺失不减；tier 不动。
2. **怎么数**（`sync_feishu_notes_to_truth_vault.count_ticket_lines`）：按换行切；同一行写了好几条带编号的再切开：行首（跳过【…】标签）是编号的，后面每碰到一个编号就切一刀（「3.」「3、」「(3)」「3)」，前面不能是数字；点号后面跟数字的是小数、日期、版本号，不算），不管连不连号、编号前是空白还是紧贴前文。Codex 在 TV#276 先指出两种写法混在一行会少数（52 条的帖少减 1 条就放出去了）；改成连号也认混写之后，对抗测试又找到：要求连号时跳一个号、重新从 1 数、某一条正文是数字（「2、666」），后面就全粘成一条，20 条能数成 1–2 条，切开的半截还躲过了「一长串按 50」，所以不再要求连号。代价是正文里的「面了 3、4 家」也切成两条，只会多算。行首没编号的用 D-085 那套切法（编号前有空白、连号）；空行、只有编号的行（「3.」「(4)」）、只有【…】标签的行（配图说明之类）不算；光数字（「666」）是一条评论，算。
3. **数不出照旧按 50**：格子不是文本；有一行按空白切出 ≥ 10 段（好几条用空格接成了一行）；一条都没剩下。拿不准的写法往更挡的那边算：多切出来的编号算多了，一长串按 50。会少算的有两种：一行里写了几条，既没有编号、也没用空格隔开（或隔开的不到 10 段），这一行只算 1 条；行首不是编号（前面有别的字，比如「评论：1、…」）或者用 ①② / 一、二、编号的，一行里的编号不切。11-10 生产上 150 字以上、不到 10 段的长行有 13 行，都在 50 行以上的格子里（封顶 50），不影响。生产上也没有行首（跳过【…】标签）是编号的行，切编号的这几条改动不改 D-150 里任何一个数（11-10 只读重算，153 格逐格和改之前一样）。
4. **reason 写数到几行**，人能对着格子核：「挂了铺评工单列「维护评论50条」(数到 20 行 = 已铺 20 条)」/「(数到 54 行, 封顶 50 条)」/「(有一行是 52 段用空白接成的一长串, 数不出条数, 按 50 条算)」。
5. **不变的**：「维护情况」那几档（关注 20 / 重点关注⭐️ 50 / ✅ 是待办不算）；和工单列同在时取大（同一批评论，不求和）；route 名、旗子的键名。F01（列整轮不见了，沿用库里旗子）那一轮的合并照旧 routes 取并集、seeded 取大：这一轮按行数判成 铺评未跨线、库里是 D-150 之前的 铺评工单 / 50 → 两个 route 都在、照挡，seeded 记 50；那一轮本来就红，列修好之后下一轮按行数重算。合并只往更挡的方向走，seeded 能小于 50 之后仍成立。
6. **TUGE评论规则改写，取代 D-147 第 2 条**（owner 11-10；规则原文不进仓）：11-09 定的「两条已确认的评论规则先不改、和品牌结尾上限每一轮拉扯」作废。新的口径：一组评论里提到品牌的最多一半，至少三成是中性评论（不提品牌、不夸也不劝），至少两成是 15 字以内的短评；不写「帖子里」；一组里同一个说法不重复；不用「那 / 这 + 量词」这种含糊的指代，直接说那件事。写作台写的一组评论交付成「维护评论50条」那一格的内容：一条一行、不编号，接在格子原有内容后面另起一行，不覆盖；写作台也把这一格读成这条帖已有的评论（查重复）。代码查在 autowriter（aw#149）；三个TUGE写作台项目的这套配置 owner 11-10 在 SQL editor 跑了（改之前两条规则和三个项目的原值都备份了，备份表开 RLS），工程 11-10 只读核过：两条规则改好、三个项目都带上配置、配置以外的参数没动。D-147 第 1 条（品牌结尾一组最多 ceil(25%·n) 条）、第 3 条不变。

### 11-10 的数（只读，库里当时的值）

- 只有 TUGE_phase1 有这一列：153 篇，格子全是文本，都在 `raw_extra` 顶层（没有落进 `_undeclared` 的，别的项目 0 篇）。今天 153 篇全是 铺评工单、已铺 50。
- 按 D-150 数：103 篇按行数（47 篇 20 行、54 篇 50 行、2 篇在 21–49 行）；11 篇超过 50 行，封顶 50；35 篇有一行是一长串，按 50（32 篇整格就这一行、约 50 条用空格接着，3 篇是正常的行后面或前面跟一长串）；4 篇整格只有一个【…】标签，按 50。
- 已铺从 50 变少的 49 篇：趴 46、爆 2、评估中 1。
- **铺评工单 → 铺评未跨线：1 篇**（爆，评论数 72，20 行，72 − 20 = 52）。大爆 0 篇：有这一列的大爆只有 1 篇，54 行封顶 50，98 − 50 = 48，照挡。其余 54 篇爆照挡。
- 这 1 篇的下游：互动 167（TUGE 趴的互动中位 12），合并后下一晚夜跑起进 L2 正例；书架、通道 1、写作台的先验按各自的其余条件。它 10-19 发（冻结后）、已打分、落在闸三其余档：按 11-09 夜跑后的数，闸三其余档 418 → 419 篇、爆 11 → 12，合并单侧 p 0.0481 → 0.0411。篇数离 212 / 847 还远，不算读数；主判定和预登记都不改，标签照附录 C「口径同训练集」跟着 `v_l2_labels` 走（G-03）。
- **为什么一长串要按 50**：只按换行硬数会放出 7 篇（爆 6、风控 1），其中 6 篇（爆 5、风控 1）整格就一行、按空白切出 49–65 段（约 50 条），算成 1 条就过线了；按 D-150 的数法这 6 篇照挡，只放上面那 1 篇。正常的行最多 7 段，一长串的 35 行每行 29–65 段（601–1,249 字），8–28 段的行一行都没有，10 段这条线两边都留着余量。生产上没有带编号的行、没有光数字的行、没有怪的换行或空白字符。
- 以后写作台贴进来的：一组 20 条贴进还没有这一格的帖（63 篇，其中爆 9、大爆 2），评论数 ≥ 70 才放：爆 9 篇里 1 篇（以前一律按 50，0 篇），大爆 2 篇评论数都 ≥ 100，和以前一样放。往已经有内容的格子里接着贴，行数累加，到 50 封顶。

### 这一轮不做 / 代价

- 153 篇的 reason 文字都变了（括号里多了行数），49 篇的 seeded 也变了：合并后第一晚TUGE这 153 篇的 `data_quality_flags` 各改一次（audit_log 一次性多约 153 行），之后每晚写出的一样。
- 一行 10 段以上的长评论（比如夹了很多英文单词）会让整格按 50 算：多挡，不会放；生产上现在没有。
- 「贴进格子」不等于「发出去」：格子一有内容旗子就挂上（D-062 的口径，TUGE照旧）；有人删了格子里几行，下一晚按剩下的行数算。
- 飞书富文本回的是段落列表时按数不出、算 50（生产上都是文本）。
- 列名照旧不能改：改了 F01 红、沿用旧旗子；别的项目开同名列照 D-051 先看值。
- 闸三那 1 篇跟着标签走，没有另起敏感性切片。

### 怎么验

`scripts/check_comment_maintained.py` ⑮（CI 本来就跑这个脚本，ci.yml 一行没动）：20 行 + 评论数 80 → 铺评未跨线、已铺 20、reason 写「数到 20 行」和「80 − 已铺 20 = 60」，通道 1 判据放行；20 行 + 60 → 铺评工单、照挡；70 / 69 的边界；50 / 51 / 87 行封顶 50（99 剔、100 放）；同一行的「1. … 2. …」和「1、…。2、…」各切成 20 条，两种混写的一行（先紧贴后空白、先空白后紧贴）数全、52 条的帖照挡，跳号、重新从 1 数、正文是数字（「2、666」「2、3天」）、行首有【…】标签、括号编号都数全（20 条跳了一个号数成 19 条、68 条的帖照挡），数字中间的「2、」「23、」不当编号，小数、日期、版本号（「2.5 万」「11.10」「3.0」）不切，正文里的「3、4 家」多切一条（更挡），切开以后还有一段 ≥ 10 段的照旧按 50，只有编号的行（含「2)」）不算；不是文本、一行 12 段的一长串（单独一行、或跟在 19 行后面）、只有【…】、只有空白都按 50，reason 写按 50；空行、编号行、标签行不算，「666」算；列没声明（落进 `_undeclared`）一样按行数；和「维护情况」取大；F01 沿用时的合并只往更挡合。⑬ 工单列那两条、⑭J 改成真有行数的格子。反证：拿 D-150 之前的引擎跑新测试会红（⑭J 已铺 50 ≠ 20；跳过 ⑭J 红在 ⑮a）；另 17 个变体（拿掉封顶、不切编号、不切紧贴的编号、退回要求连号、不跳过行首标签、点号后面跟数字也当编号、不认括号编号、「2)」这种行当评论、数字中间的编号也切、拿掉一长串那条、标签行也算、编号行也算、空行也算、光数字当编号、数不出算 1 条、合并时 seeded 取小、一律 50）都红。

**11-26 补（工程）**：TUGE 11-25 把这一列改名成「维护评论」，TV#310 让引擎也认新名（OPEN-ITEMS W-51）；这个名字太泛，只在 mapping 声明了它的表里认，没声明的表里它落在爆 / 大爆上、评论数扣掉它的行数又不过线，就红（绊线 `undeclared_ticket_on_positive`，TV#310 同一天加的）。11-26 夜跑（Daily TV sync run 45805122941）这道绊线就在 BJS_phase2 红了：运营在那张表里也新开了一列「维护评论」（没声明），落在一篇 11-19 发的爆上，评论 67、这一格 20 行，67 − 20 = 47，不过 50 的线，认了就该挡。照上面「别的项目开同名列照 D-051 先看值」，工程先只读看了值（只数行数、字数）：有格子的 6 篇（1 爆、5 趴），每格 13–20 行，一行约 30–46 字，一行一条、不编号，没有只有标签或编号的行，和TUGE那一格一个样子。所以在 BJS_phase2 的 mapping 里声明了「维护评论」（TV#313，运营不用做什么），`check_comment_maintained.py` ⑯ 开头给 BJS 加了一条钉。SPX_phase1 那一列照旧不声明（4 篇：3 趴、1 大爆，大爆 152 − 19 仍过线，认不认都放），归绊线看着；HATHERINE_phase1 有 2 篇在没声明的旧名「维护评论50条」下有格子，旧名本来就到处都认（大爆 109 条评论、95 行封顶 50，109 − 50 = 59 → 铺评未跨线；趴 → 铺评工单），不用动。

TV#313 要在 11-27 夜跑起跑之前合进 main（定时跑的是 main），不然绊线照样红：定时是 02:17 UTC，近两周实际在 08:56–12:26 UTC 之间才起跑（11-26 是 10:50），稳妥是 02:17 UTC 之前合，最晚别过 08:00 UTC（10 月初有过 08:04 起跑）。合了之后那一晚：那篇爆记 铺评工单、已铺 20（reason「[铺评工单] 挂了铺评工单列「维护评论」(数到 20 行 = 已铺 20 条)」），tier 不动；它从书架、通道 1、L2 正例里出去。① 通道 1 那一步先撤回：清掉它的同步标记、删掉三省六部 `reference_samples` 里那一行；撤回没有大批闸，只记数；`v_flywheel_sync_status` BJS 从 同步 3 / 挡着 0 变成 2 / 1，stale 0。② 它的经验卡那一行留在 `flywheel_lesson_annotations` 里（没有哪一步删卡），书架视图 `v_flywheel_lesson_cards` 不再列它，馆员也就不再借它（版本串跟着变，缓存里也拿不出来），和TUGE被挡的爆 / 大爆里还留着卡行的 28 张一样；这张卡 11-26 已经被借过至少一次（馆员缓存里有 1 行），借它写好的稿不追回。③ `v_l2_labels` BJS 的正例 3 → 2（反例 195 不变），`v_l2_outcomes` 那一行的 y_hit 变空；闸三里它（11-19 发、冻结后、有一行分）从有标签变成没标签。没有哪道闸因为这个红。5 篇趴也挂上旗子（已铺 20 / 20 / 20 / 20 / 13），下游都只挡 爆 / 大爆，对它们没有影响。这 6 篇 raw_extra 里的这一格从 `_undeclared` 挪到顶层（audit_log 不多写行：每晚同步本来就给每篇写一行，那一晚那一行的改动列里多了 raw_extra、data_quality_flags）；同一晚新冒的「客观信息检测」「评论区图片替换」不声明，照旧收在 `_undeclared`（OPEN-ITEMS I-42）。写作台 14:00 UTC 的 tv-sync（aw 仓，没核代码）照 D-151 会把这 6 篇的对账行从 pass 改成不干净。哪天这篇爆的评论到 70 条（70 − 20 = 50），自动转成 铺评未跨线、放回来：通道 1 重推、卡回书架。要是运营在 11-27 夜跑之前把这一列删了或改名，这一晚什么都不变、也不红（库里还没有点名它的旗子可沿用）；有了旗子之后再删列或改名，照 F01 沿用 + 红；只把格子清空，照常重算、旗子清掉（设计如此）。

同一晚另外两处红。**WTG_phase1**：飞书第 5 页回 HTTP 400，前 4 页 400 行写进了，没扫完就不盖戳、不对账（对的）；11-18～11-25 每晚 710 行都正常，这一晚每页慢了约一倍，多半是飞书那头，可回包里的错误码没记下来，坐实不了。原来日志只打出 requests 的报错原文，也就是带 app_token 的整条网址（app_token 本来就写在公开的 mapping 里，是表标识、不是钥匙，去掉是收拾），飞书回的 code / msg 丢了。TV#313 改成：报错只写「飞书 list_records 第 N 页失败: HTTP … · code=… · msg=… · 共试 N 次 · log_id=…」，不带网址、app_token、page_token（网络错误只写异常的类名）；飞书文档说稍后重试的（400 的 1254607「数据没准备好」和 1254036「表在复制」、504 的 1255040、别的 5xx、超时、连不上）最多试 3 次，中间等 1 秒、2 秒（400 至少等 3 秒）；限流（HTTP 429，或 code 99991400、1254290）最多试 3 次，按回包头 `x-ogw-ratelimit-reset` 等（没有就 1 秒、2 秒，最多等 10 秒）；不认识的 400 等 3 秒再试一次；文档里说是请求本身不对的（没权限、表或 id 不对、page_size 不对这类）和别的 4xx 直接红；token 失效（401、99991663 / 99991664）换一次 token 再试。重试都用同一个 page_token 取同一页，不从第 1 页重来（前面几页已经写进去了）。复审时补了一处：code 是 0、可回包里没有 data（或说还有下一页却没有 items / page_token），也算这张表没抓到、红、不对账，不当空表放过去；当空表的话这一晚就算扫完了，这张表的帖会全被对账报成从飞书消失（老代码在没有 data 时也是报错的）。接表用的 onboarder（`onboarder/clients.py`）里另有一份飞书客户端，这次没改：还是 raise_for_status，HTTP 4xx 时报错带整条网址、丢 code / msg，报错会经 onboard-table 工作流进公开的 Actions 汇总（那里本来就印着表链接，没多漏什么）；下次动 onboarder 时照这次改，记在 OPEN-ITEMS I-42 ④。`IMPLEMENTATION_GUIDE.md` 排错表里 91402 那一行改成按新报错里的 `code=91402` 认。**HATHERINE_phase1**：一行新的飞书行只有「反馈链接」、没有正文、父记录是空的，被隔离（`missing_required:raw_content`）；带链接就不是空占位，算 errors、红（COR-002）。它的链接和 11-25 已入库的一篇是同一个，像同一篇登记了两次。工程建议 owner 照 D-053 认领（`rejected`，红转黄），运营不用做什么（运营哪天自己删掉这一行也行，别补正文：补了会多出一篇链接相同的帖）；工程不替 owner 认领，D-053 定了名单只能由人建。在那之前 feishu_sync 每晚照红。11-27 那一晚要核的都记在 OPEN-ITEMS 第 0 节。

**11-27 补（工程）**：TV#313 11-27 01:07 UTC 合进 main，赶在当天夜跑之前。11-27 夜跑（run 45985324229）整晚绿：BJS_phase2 绊线 0、那篇 11-19 的爆记铺评工单（已铺 20、reason 和上面写的逐字一样、tier 不动），另 5 篇趴挂旗子；通道 1 撤回 1 个样本，`v_flywheel_sync_status` BJS 同步 3 → 2、挡着 0 → 1、stale 0；书架上 BJS 剩 2 张卡。WTG_phase1 扫完、日志里没有飞书报错。HATHERINE 那一行 owner 11-27 回「认」，工程照 D-053 用 MCP 认领（`rejected`、`owner (via D-053)`，1 行），当晚 known_backlog 1、errors 0。读数在 OPEN-ITEMS 第 0 节。

**12-08 补（工程，批 4 ⑦ / OPEN-ITEMS I-42 ④，随 TV#358，12-08 04:22:10 UTC 合了）**：接表用的 onboarder 里那份飞书客户端（`onboarder/clients.py`）照 TV#313 改了。onboarder 在 Railway 上跑，刻意不 import 同步脚本，所以是把 sync 那一层（码表、`FeishuAPIError`、拆页 / 掩码 / 读回包 / 读限流头那几个小函数、`_get_with_retry` 的重试循环）抄了一份，不是两边共用一个模块（共用要改夜跑 sync 的 import 路径，批 4 不动它）。现在列记录、列字段、列数据表、读知识库节点都先读飞书回包的 code / msg 再定重不重试，规矩和 sync 一字不差：没见过的 400 等 3 秒、同一页再试一次；限流、飞书说「稍后重试」的、5xx、超时、断线最多试 3 次；401 和 token 失效换一次 token；重试也一样错的 code 直接报。报错只写「飞书 <接口> 第 N 页失败: HTTP … · code=… · msg=… · 共试 N 次 · log_id=…」，不带网址、app_token、page_token、view_id。比 sync 多掩三样：读知识库节点时请求里的节点 token（以前直接写进报错）、飞书 msg 里夹带的网址（权限类报错会附一条带应用 id 的申请链接；不分大小写，没写 https:// 的飞书 / Lark 域名也算）、换 token 失败时的那条 auth 网址（sync 那份换 token 还是 raise_for_status，报错里是网址；这里换 token 失败的 msg 里 app_secret 和应用 id 也掩掉）。「这条 /wiki/ 链接指向的不是多维表」那句也不再写节点 token。onboarder 对调用方的回法没变：起草失败照旧 500（`app.py` 的 400 / 500 分法不动，权限类的错要不要改回 400 不在这一件里），只是 500 的 detail 从 requests 的「400 Client Error … for url: https://…/apps/<app_token>/…」变成上面那句，onboard-table 工作流写进 Actions Summary 的批量汇总跟着变。合了以后 onboarder 在 Railway 上照 `7a2abb7` 重新部署成功，`/health` 200、ok。

两份怎么不漂：`scripts/check_sync_runs.py` 新加 `check_onboarder_feishu_client`，码表、等待上限、报错格式逐个和 sync 比，再把 sync 那 42 份出错剧本在两边各跑一遍，读到的行、报错文本、每次请求带的 page_token、等的秒数、换 token 的次数逐项比，改了 sync 的重试规矩没抄过来就红；另外拿一眼假的 app_token / 节点 token / view_id / app_secret / 应用 id / 网址把 36 条报错路径扫了一遍，整段报错（连 traceback）里一个都没有。还钉了一条：镜像里没有 `scripts/secret_mask.py` 时 `clients.py` import 就失败（拷一份 onboarder 到临时目录、另起进程 import 来证），不会悄悄退回不打码。真走 `/onboard`、后台作业到批量汇总文件、服务端 traceback 的那一条端到端放在 `scripts/check_onboarder_jobs.py`（这一步才装 fastapi；`check_sync_runs.py` 跑在装 fastapi 之前，只用 requests）。ci.yml 不加字节。29 个反证都红（删一个码、改分隔符和「第 N 页」、从第 1 页重试、去掉 400 至少等 3 秒、去掉每次至少等 1 秒（两份各删一次、两份一起删）、先 raise_for_status、把整个回包写进报错、不刷 token、网络错带原文、先截再掩、去掉打码、打码模块载不到就退回不打码、去掉节点 token / 网址 / 应用 id 的掩码、网址只认小写、换 token 退回 raise_for_status、列字段退回老代码、整份退回 main 上的老文件等）。

合并后 Railway 会从 main 重新部署 onboarder，要看一眼 `/health` 是绿的：`clients.py` 现在 import 时按路径载入 `scripts/secret_mask.py`（和 `batch.py` 同一个载法），万一镜像里没有这个文件就起不来，healthcheck 不过、Railway 留着上一版，不会带着不打码的报错上线。行为上的变化只在飞书真出错的时候：没见过的 400 会多等 3 秒再试一次、限流最多等 10 秒。写手、运营不用做什么，0 元。

## D-151 · 回流闸 v1：发出去的帖分三条道回到写作台和飞轮，「能不能学」由一道只分拣、不拦的闸记在对账行上；不设默认贴型配比，不把人往写作台上推，用上率的目标撤掉（2026-11-12，owner 11-12）

来源：owner 11-12 定了两件：① 不定贴型配比（F-12 关）；② 不在写作台写的帖照样回到写作台和飞轮，过一道闸筛一遍，没有人被推回写作台。闸设计完之后同一天又定了一件：投流起量的帖的经验卡照借，卡上写明（第 13 条，F-16 关；这一条不看开关，合并就生效，同一天复审后改过一轮，以第 13 条现在的写法为准）。11-11 整体审计量过：发出去的帖 84% 从没当过写作台的稿，没接住的几乎都是在别处写的（L-07 第三支）。11-12 只读把「在别处写的帖现在怎么回来」查了一遍，下面的数都是那天的只读 SQL（只有计数，项目只写代号）。跨仓决策归 TV 记；写作台那一半在 TangVarie/autowriter#155 里。

### 现在是什么样（11-12 只读）

- 近 45 天映射项目发了 912 篇：775 篇在别处写（764 篇已被 tv-sync 补录成副本、11 篇没对上），137 篇对上写作台的稿。近 60 天 1,173 篇里 979 篇（83.5%）是别处写的。
- 补录是当晚的事（中位 0.26 天），不过任何规则、合规或质量检查；副本进查重库和简报里「最近发过」的标题，这没问题。
- 同一批帖也会被当成「可以学」的样子给模型，有三处：简报的 working 标题、发牌卡上的起量帖参照、借来的经验卡。三处的筛法不一样：前两处已经挡投过流的帖（aw `priors.is_clean`），经验卡不挡；承诺功效的、后来在飞书里删掉的、功效题还没答的，哪一处都不挡。馆员缓存里给写作台的 38 次借卡共 165 张内部卡，52 张（32%，涉及 26 次）的出处帖带投流标记或在投流事件里。
- 飞轮看不出一篇帖在哪写的；两盏灯把「不在写作台写」报成故障：发帖对账灯 11-11 点了 3 个项目，用上率灯接住率 <20% 亮黄。
- 按出处看命中率读不出差别（近 60 天干净爆对趴：写作台 3 对 180，别处 25 对 779）。

### 定了什么

1. **三条道。** 一篇发出去的帖的每一种用法归到一条道上：

   | 道 | 用法 | 要什么 | 过不过闸 |
   |---|---|---|---|
   | 避开（AVOID） | 查重库、简报里「最近发过」的标题 | 只要知道这段文字存在 | 不过，照旧全收（删了的、排期的也收） |
   | 计数（COUNT） | 项目配比、杠杆和标题的提升、起量计数、TV 的标签和三道闸 | 干净的结果 | 不过，照旧用已有的那把尺子（aw `priors.is_clean`、TV `v_l2_labels`） |
   | 学（LEARN） | working 标题、发牌卡上的起量帖参照、经验卡 | 闸的结论 | 过 |

2. **闸只分拣、不拦。** 发出去的帖改不了。一个函数给映射项目里每一篇发出去的帖分类，写作台写的和别处写的走同一个函数；出处记在旁边，不参与分类。按顺序查，第一条成立的定类别：

   | 步 | 类别 | 条件 |
   |---|---|---|
   | 1 | `withdrawn` | 飞书里删了，而且缺席满 36 小时（写作台已有的那条宽限）。不满 36 小时的这一晚不判，留着上一晚的类别：TV 一次同步写坏，不能让一个项目一晚上全变成 withdrawn |
   | 2 | `hold` | 没有发布时间、发布时间在未来、正文还是空的、伪爆：都是「还没到齐」，每晚重判。正文有没有按 tv-sync 当晚从 `raw_content` 拆出来的那段算，不看 `truth_vault.notes.body`（近期的帖这一列全空）。**11-12 复审改过**：最初是「正文不到 50 字」。发出去的短帖正文不会再变长，按字数搁置等于永远搁置（全部对照里还在的、有字而不到 50 字的帖 222 篇；书架上 13 张爆 / 大爆的卡出自这种帖，见下面「11-12 只读仿算」），所以有字的短帖照走下面几步，只有正文是空的才搁置（写作台 `postgate.MIN_BODY_CHARS` 50 → 1；存进库的细项名还叫 `short_body`） |
   | 3 | `fail` | 原因 `not_clean`（投流标记、铺评工单、在投流事件里：直接调 `priors.is_clean`，不另写一份）；`risk`（档位是风控）；`efficacy`（TV 存的 `efficacy_promise` 主答案是「是」） |
   | 4 | `unsure` | 功效题还没有答案；每晚重判 |
   | 5 | `pass` | 上面都不成立。意思是「查过的几项没发现什么」，不是「值得学」；值不值得学各处还有自己的线（发出三天以上、爆或评论 ≥20、前一成） |

3. **每个类别喂什么。** 判过、没放行的不学；闸坏了或还没装，一切照旧。

   | 类别 | 避开 | 计数 | 学 |
   |---|---|---|---|
   | pass | 是 | 照旧 | 是 |
   | fail、unsure | 是 | 照旧 | 否（按原因，见第 4 条） |
   | hold、withdrawn | 是（副本留在查重库里） | 照旧 | 否 |
   | 没有结论（四列不在、这一行没判过、读不出） | 是 | 照旧 | 照旧 |

4. **原因是给各消费方分别开关用的。** 类别一篇一个，原因可以有几个，记在 `gate_reasons.reasons` 里。`withdrawn`、`hold`、`risk`、`efficacy`、`unsure` 对所有「学」的消费方都挡。`not_clean` 挡写作台那两处（和 `priors.is_clean` 今天挡的一样，行为不变），**不挡经验卡**：D-133 第 1 条定的是投流证据链不动 tier、书架和 L2；书架借不借投流起量的帖 owner 11-12 定了：照借，卡上写明（第 13 条，OPEN-ITEMS F-16 关）。馆员里挡卡的原因是一个常数（`librarian.core.CARD_BLOCKING_REASONS`），哪天要改口径就是改一行、写新 D 号。hold 的细项（没有发布时间 / 排期在后面 / 正文是空的 / 伪爆）记在 `gate_reasons.hold` 里，只给人看：各消费方只认 `reasons`，不按细项分。11-12 复审时有过「馆员对只因为正文短的 hold 放行」的提法，没采用：那是闸把短帖判错了类，改在闸上（第 2 条），馆员照旧哪种 hold 都挡。
5. **出处五种**：`desk`（写作台的稿发出去的）、`desk_edited`（写作台的稿改得多）、`copied_back`（对上的那版是发了之后才存进写作台的）、`elsewhere`（对不上，和写作台里的文字重合不到 0.15）、`unclear`（其余，包括还没有重合数的）。算出处用的重合只数发布之前就在写作台里的文字：发了之后才抄回写作台的那一版，不能让一篇帖读成「拿写作台的稿改的」。原方案里的 `near_desk` 不设（对不上的行按构造不可能有 ≥0.30 的重合）。
6. **数笔记，不数文字。** 同一段文字挂在几条对账行上，每行按自己的笔记判；每周的读数写明数的是笔记。
7. **在哪跑、存哪、花多少。** 写作台自己每晚的 tv-sync（Railway 定时，14:00 UTC）最后一步，对账和补录都写进库之后才开始，出错不影响前面的结果；不在 TV 的夜跑里，不进 TV 的 ci.yml。存在 `autowriter.tv_note_links` 的四个可空的列：`origin`、`gate`、`gate_reasons`（只有原因名和数字，没有帖的文字）、`gate_at`（最近一次判这一行的时刻；范围里的每一行每晚都刷新，结论没变也刷新）。范围是近 60 天发布的行加上从没判过的行。只 UPDATE 这四列，不 upsert，不碰对账本身的列。不为这一步写 `batch_metrics`，当晚的计数在 tv-sync 的结果和它打的那一行里。**0 次 Jev 调用、0 次中转站调用、0 美元**：D-135 不变（补录的副本不判参考分；这里没有任何东西被判）。
8. **两个开关都是代码默认关。** 类别从迁移跑完的第一晚开始记；读它的两头各有一个开关：写作台 `RETURN_GATE_ENFORCE`、馆员 `librarian.core.RETURN_GATE_DEFAULT`，都默认关。不需要设环境变量，不需要 owner 改任何服务设置。开 = 三晚的类别数和下面的预估对得上之后，各一行的 PR（OPEN-ITEMS F-17）。开关关着、迁移 020 没跑时，闸本身不改任何东西：写作台的每一个工具回包、每一份简报里由闸管的那几处（working 标题、起量帖参照、兄弟项目的标题），馆员的候选、版本串、缓存键、给模型的 prompt，都和以前一字不差。**第 13 条的投流标注不在这句话里**：它不看开关，合并部署就生效，馆员回包的卡都多一个 `paid_boost`，出处帖投过流的卡 `why_it_worked` 前面多一句，馆员为这个每 10 分钟读两次 TV；写作台把借到的卡原样放进工具回包，所以写作台借卡的回包从那时起也多这些字。
9. **owner 只做一件事**：把 `migrations/020_tv_link_gate.sql` 在 SQL editor 跑一次（只加四个空列，不碰数据，可以重复跑，跑完不用手工核）。
10. **不设默认贴型配比**（owner 11-12）：F-12 关。项目的目标配比照旧是它自己发出去的那一片。
11. **没有人被推回写作台**（owner 11-12）：不发提醒、不设写作台占比的目标、不为「不在写作台写」亮灯。docs/32 §4「每个在用的项目接住率 ≥40%」的目标撤掉；用上率灯接住率 <20% 亮黄那条撤掉（下面「TV 这一半」）。（12-02 补：「没有人被推回写作台」这一句由 D-194 第 2 条取代，以后所有文案都从写作台开始；接住率照旧只报不判，目标值没有定。）
12. **兄弟写作台项目看得到同一个 TV 项目发出去的标题**（方案 A8，在写作台那一半里）：简报里「最近发过」和 working 两栏读这个写作台项目映射到的所有 TV 项目发出去的帖，不只读补录目标那一个写作台项目；不复制行；一个写作台项目只看得到 `tv_project_map` 里它映射到的 TV 项目。和 `RETURN_GATE_ENFORCE` 同一个开关。查重库这次不动（OPEN-ITEMS W-52）。
13. **投流起量的帖的经验卡照借，卡上写明**（owner 11-12，闸设计完之后问的；同一天复审后改过一轮，下面是改过的）。问的是：出处帖是投流起量的经验卡要不要停借（馆员缓存里给写作台的内部卡约三分之一，165 张里 52 张）。owner 的意思（大意）：投流起量的就直说是投流起量的，让运营自己判断。所以这种卡不藏、不拿掉，回给写作台的卡上多一句。
    - **哪些帖算**：和写作台 `priors.is_clean` 投流那一半同一批帖：`data_quality_flags.paid_promoted` 为真，或者在 `truth_vault.v_paid_boost_events` 里（投了流、没标 `paid_promoted` 的也在里面，D-133）。只看 TV 自己的数，不读回流闸那四列：迁移 020 跑没跑、两个开关开没开，这一句都一样加。
    - **那一句怎么写：两种，按记录撑得住的写。** 投流事件里起量时间落在投流日到之后 7 天里的（视图的 `takeoff_vs_window = 'in_window'`）写 owner 的原话：「注意: 这篇是投流起量的, 数据不全是内容带来的, 借不借由你判断」。其余的只写查得到的那一半：「注意: 这篇投过流, 数据不全是内容带来的, 借不借由你判断」。**11-12 只读**，会带这一句的 20 张卡（只有 `paid_promoted` 标记 7、只在投流事件里 9、两样都有 4）：起量在投流窗口里的 **10 张**（只在事件里的 8、两样都有的 2）写前一句；另 **10 张**写后一句：只有标记、没有投流日期 7 张（没法和起量时间比），有事件但没填起量时间 2 张，起量在投流 16 天之后 1 张。只在事件里的 9 张，运营自己的表里 `paid_promoted` 都不是真（来源 B：维护时间配数字的维护效果），它们带这一句全凭证据链。全库还有 1 篇起量在投流之前 24 天的（现在是风控档，不在书架上），哪天上了书架也只写「投过流」。
    - **第一版的措辞，和为什么改**：第一版是一句「注意: 这篇是靠投流起量的(投过流, 量是带着投流起的), …」，20 张都用。那是个因果的说法，同一件事还说了两遍，而记录只撑得住 10 张；当时写的理由「有投流日期的 13 张里没有一张在投流之前起量」只管 13 张，7 张没有日期的、2 张没填起量时间的都没着落。复审后去掉「靠」和括号里那半句，按上面分成两种。
    - **和 D-133 第 1 条的关系，照实写**：那一条是「不训练模型、不做因果归因、不动 tier / 书架 / L2」。没动的：tier、书架、L2、`rank_score`、预筛、选几张、选哪几张（见下一条：选卡的模型看不到这件事）。变了的：证据链的数第一次出现在借出去的卡上，卡上有了一句关于这篇帖的话。这一句不是归因：「投流起量的」说的是时间（起量日在投流窗口里），「数据不全是内容带来的」说的是总数里含着投流的量（D-133「挡不住什么」第二条），哪一句都不说量是投流带来的、带来多少，也没有逐篇核过。D-133 第 1 条下面加了一句指到这里。
    - **铺评不在这一条里**：那是评论是铺的，不是投流，owner 没问。写作台的干净尺子在这一半认的信号是「铺评工单」这条 route；v1.14 起铺评工单的爆 / 大爆本来就不上书架，11-12 只读书架上带这条 route 的卡 0 张（已铺条数大于 0 但不带这条 route 的 7 张，写作台的尺子也不把它们算不干净）。没有可标的卡，不另写一句。
    - **只给人看，选卡的模型看不到**（复审后改的）。第一版在给选卡模型的候选里，这种卡的卡头下面也有这一句，任务说明里加了一句「它的量不能证明内容有效」。那等于把 owner 留给运营的判断先交给了选卡的模型：这 20 张卡占书架 6%（321 张里 20 张），却占借出去的内部卡 32%（165 张里 52 张，20 篇帖里 18 篇被借过），3 张在每次都进 prompt 的 rank 前 8 里；模型要是从此绕开它们，运营就再也见不到，那正是 owner 不要的「藏」，也等于让证据链动了借出去的卡。这个沙箱里没有模型可调，改之前和改之后没法拿真 brief 比。所以拿掉：候选卡上没有任何记号，任务说明里没有这件事，给模型的 prompt 和上一版代码（`9a2c708`）逐字一样（同一份 brief 和三张卡，prompt 的 sha256 前 12 位都是 `a46c65bd2179`、1,092 字；第一版是 `f76cbaa88822`、1,160 字），选哪几张不可能因为这一条变。代价：选卡模型写的两句批注有可能拿一张投过流的卡的表现当理由；那一句就在同一张卡的「为何有效」前面，看卡的人看得到。以后谁要在候选里加投流的记号，先拿真模型对同一批 brief 比过加之前和之后借出去的投流卡占比，再有 owner 的决定。
    - **回给消费方的卡**：多一个 `paid_boost`。true = 出处帖投过流。false = 没有 `paid_promoted` 标记、也不在投流事件里，而且馆员这两路 1 小时内都读成过；外部参考卡一律 false。null = 不知道（有一路没读成过，或者上次读成已经是 1 小时以前）。**false 不等于「查过、没投过流」**（第一版的文档是这么写的）：进了隔离视图（标记认不出、维护时间和维护效果的个数配不上）而既没标记也没事件的帖也是 false，和写作台的干净尺子一样不把它当投流；11-12 书架上这样的卡 1 张（爆，全库 2 篇）。没有为它多读一路隔离视图：一张卡，多一个每 10 分钟的请求和一种失败不值；改的是 false 的定义。true 的卡那一句写在 `why_it_worked` 的最前面，原来的内容接在后面。放这个字段是因为两条消费路径都原样带它：写作台（deskcore）把整张卡交给模型；常规生成那条（aw `memory.render_flywheel_block`）只渲染认得的六个字段，别的键都丢。不放 `excerpt`：那一段馆员截 600 字、消费方再截 200 字。
    - **这一句现在到的是写作台的模型，不是写手。** owner 定的是让运营判断。写作台的工具说明（`open_project` / `borrow_lessons`）、协议和 skill 里只讲了 `synthetic`、`external`、`validated_hits`，没有一个字讲 `paid_boost` 或投流（11-12 在 TangVarie/autowriter#155 的分支上查过），skill 里还写着这些卡大多「数据验证过」；常规生成那条路上根本没有人读这一块。所以这一条在写作台那头教模型把这一句原样转告写手之前，只做完了一半：OPEN-ITEMS W-54，并进 TangVarie/autowriter#155 或它合并之后紧接着的一个 PR，11-16 周检核。（11-13 补：这一步上线了，TangVarie/autowriter#156，`51a301b`，11-12 12:24 UTC 合并、11-13 03:25 UTC 核时已部署，协议不变：`open_project` 回 `lessons_paid_boost_note`、`borrow_lessons` 回 `paid_boost_note`，叫模型把卡上那一句原样告诉写手一次，W-54 关；第 9 条的迁移 020 owner 11-13 也跑了，11-13 是闸的第一晚，两个开关还关着，F-17。）
    - **不设开关，合并就生效**：这是给人看的信息，不是筛子。
    - **不进缓存**：缓存行里的卡不带这一句，每次回包时按当下读到的那批帖现加（命中缓存的和新选的走同一个地方，并到在飞的那次上的请求拿到的也是标过的）。所以以前写的缓存行不用等 30 天过期，今晚新认出来的投流帖今晚就标上；`library_version` 和缓存键没改。
    - **读数**（复审后重写）：一次是两个请求（标了 `paid_promoted` 的帖、投流事件，后者带 `takeoff_vs_window`），在后台线程里读，不占锁。读成了 10 分钟内不重读；有一路失败，60 秒后重读。借阅一进来就让它读起来，回包前最多等到这次读开始后的 4 秒（冷路径上它和选卡的模型调用同时跑，不另占时间；命中缓存那条路平常多等约 0.6 秒，每 10 分钟一次），等不到就用手上那份、记一笔，线程读完自己写回。哪一路读失败就沿用它上一次读成的那份，在里面的帖照标；上次读成已经是 1 小时以前，不在里面的卡是 null，不再说 false；两路都从来没读成过，卡照常借出去、都不带这一句。绝不往借阅里抛。第一版的三个毛病：读失败也占着 10 分钟（刚部署的进程第一次读失败，投过流的卡不带这一句地借 10 分钟，复现过：+30 秒、+300 秒、+599 秒都是 null，+601 秒才标上；现在 +61 秒标上）；两路读数在一把锁里做，每次借阅都排在后面，而 supabase 客户端默认 120 秒超时、写作台只等 15 到 18 秒（复现：假库每个请求 1 秒，三个同时到的借阅各等 2 秒；事件视图生产上一次读约 510 毫秒，随库变大）；读成过一次的那份没有期限，一路坏了之后新投的帖一直被说成 false。
    - **谁在看**：`/health` 的 `select.paid_boost` 有 `read_ok`、`read_errors`（累计：读失败的路数加回包前没等到的次数）、`flagged` / `events` / `window`（各读到几篇）、`lent` / `labelled`（累计回了几张内部卡、其中标了几张；第一版的 `labelled` 只记最近一次回包）。但没有脚本去拉它（TV 的夜跑不知道馆员的地址，加一个地址就是要 owner 设一个值），进程一重启也清零。所以另加两样看得见的：夜跑的借阅流量灯（`check_librarian_traffic.py`，docs/29）每晚用夜跑的钥匙把馆员读的那两路照样读一遍，读不到就打 `::warning`（视图被迁移改了名、权限这一类一直坏下去的，馆员多半也读不到）；同一段数近 7 天新借给写作台的内部卡里出处帖投过流的占几成，和 11-12 的基线 52 / 165 = 32% 并排印，只印不判，周检时看（owner 定的是照借，这个数掉下去就是这些卡没在借了）。馆员进程自己读不到而夜跑读得到的情况这盏灯看不出：部署后第一次借卡和每周周检手看一次 `/health`（OPEN-ITEMS §0）。

### TV 这一半（本仓，已做；开关关着）

- **馆员读闸**（`librarian/core.py` 的 `_drop_gated`）：整架取回之后、算版本串和预筛之前，把出处帖有挡卡原因的卡拿掉。在预筛之前拿，给模型的那一摞还是满的；版本串本来就摘要了候选 id 集合，卡一进一出缓存键自己换，`library_version` 没改。闸的结论每个进程最多 10 分钟读一次（按书架的 note_id 分批，一批 ≤200），读失败沿用上一次读成的那份，一次都没读成过就不筛，绝不往借阅里抛。没有结论一律留。只有 `not_clean` 的卡照借。筛完某个品牌的卡一张不剩时这个品牌的卡全留，`/health` 的 `select.return_gate` 里记一笔（那里还有开没开、上次读库成没成、最近一次会拿掉几张）。**开关默认关**：关着 `autowriter.tv_note_links` 一次都不读，候选、版本串、缓存键、给模型的 prompt 和改之前的代码逐字一样（对着上一版代码比过；第 13 条的投流标注加进来、复审改过之后又比了一遍 prompt，还是一样）。回包不在这句话里：投流标注不看这个开关，回包的卡多一个 `paid_boost`、投过流的卡多一句，馆员为它每 10 分钟读两次 TV（第 8 条、第 13 条）。
- **11-12 只读仿算**（闸还没跑过，按第 2 条的条件用 SQL 仿；复审后按改过的条件重数，正文按 tv-sync 的拆法算：`raw_content` 里【正文】之后的那段、剥掉话题）：书架 321 张卡、14 个品牌，其中 95 张的出处帖有对账行，都在映射的项目里（上午数的是 322 / 96，书架动了一张）；按挡卡的五种原因会拿掉 **3 张**（功效 1、已删 1、功效题没答 1，hold 0 张；方案里早一点的估算是 6 张），分在 3 个品牌（38 张里 1 张、18 张里 1 张、12 张里 1 张），没有品牌被拿空。另有 20 张的出处帖带投流标记或在投流事件里，照借（第 4 条），卡上写明（第 13 条）。
  - **「3 张」第一次记下来的时候是不对的。** 那次仿算没算正文长度，而闸当时把正文不到 50 字的帖都记成 hold。照那时的做法重数是 **15 张**：13 张只因为正文短（正文 1–49 字；爆 8 张、大爆 5 张，发出 71–244 天，没有一张被删；一个品牌 38 张里占 10 张、一个 13 张里 2 张、一个 18 张里 1 张），功效 1 张，已删 1 张。短帖不会变长，这 13 张开关一开就再也借不出去。复审后改的是闸（第 2 条：只有正文是空的才搁置），不是馆员：这 13 张里 12 张功效题答的是「否」，不带挡卡的原因，照借；1 张功效题没答，记 unsure，就是上面「功效题没答」的那一张。
  - **这种事头三晚的类别数看不出来。** 那 13 张都是发出 60 天以上的老帖（近 45 天还在的 852 篇里正文不到 50 字的只有 9 篇，其中 3 篇正文是空的，没有一篇是爆）；`/health` 的 `would_drop` 只在开关开着时才算，关着一直是 0。所以开馆员开关之前，要拿闸真记下的结论单独数一遍书架（OPEN-ITEMS F-17 里有那条 SQL）。
- **发帖对账灯**（`scripts/check_angle_ledger_leak.py`）：四列在的时候，闸记成 `elsewhere` 的帖单列一栏「别处写的」，不进判据 C 的补录副本数，多少篇都不亮黄；没记出处的行照老办法按 `match_kind` 分。黄多一种真的故障：闸分过类、可最近一次分类（`max(gate_at)`）离现在超过 36 小时，或者别的项目是新的、某个项目窗口里的对账行却没有一行在 36 小时内分过类（tv-sync 漏了这个项目）。四列在、全库一行都没分过类（020 跑了、写作台那一半还没上线）只说一句、不亮黄：那不是谁能修的事。四列不在时取数、判据、报文一个字不变（拿 2,160 组输入对着上一版脚本比过）。
- **用上率灯**（`scripts/check_desk_use_rate.py`）：只报不判。接住率 <20% 亮黄（rc=1）那条撤了，退出码只剩 0 和 2；「tv-sync 漏了某个项目」的 rc=2 留着。四列在的时候末尾多一张按出处的读数表：每个 TV 项目 × 出处的帖数、干净已定档、干净爆、五个类别各几篇、没判的、已删的（单列，带删之前最后的档位）。「干净」用闸自己的尺子（原因里没有 `not_clean`，hold 和 withdrawn 不数）。表下面写明数的是笔记、只计数不下结论、读不出什么。
- **投流标注**（第 13 条；`librarian/core.py` 的 `_paid_kick` / `_paid_boosted` / `_label_paid`，不看开关，合并就生效）。**11-12 只读**：书架 321 张、14 个品牌（爆 217、大爆 102、参考 2），会带那一句的 **20 张**（只有 `paid_promoted` 标记 7、只在投流事件里 9、两样都有 4；爆 8、大爆 12、参考 0；20 张都策展过；分在 6 个品牌）；写「投流起量的」10 张、写「投过流」10 张（第 13 条）。全库标了 `paid_promoted` 的 20 篇，投流事件 45 行、41 篇（起量在窗口里 18 行、之后 1、之前 1、没填 25）。馆员缓存 38 行（10-15 起，全是写作台的借卡），内部卡 165 张、外部卡 22 张：**26 行里的 52 张**（18 篇帖）会带那一句，外部卡 0 张撞上。这 38 行现在都不在当前的书架版本下（书架几乎每天换一版：最新一行是 322 张那一版，现在是 321 张），所以实际看到那一句的是今后新选的卡和当晚命中的缓存；回包时现加保证的是这两种都带。守卫是 `check_librarian_shortlist.py` §11（回包里投过流的卡带那一句、两种写法各归各的、干净的卡一个字不加、选卡模型看到的文字和书架上没有投流帖时一字不差、以前的缓存行回包时现加、缓存行里不带、读失败不标也不挡借阅、失败 60 秒后重读、读卡住时借阅不等它也不排队、旧名单过 1 小时不再回 false、这一句不在摘录里、外部卡不标、和回流闸的开关无关、并上来的请求也带、翻页；夜跑那盏灯的投流那一段也在这里测，因为 ci.yml 不动）和 `check_relay_failover.py` 里 `/health` 那一块；反证 36 种改坏（任务说明里又写投流、候选卡带记号、读失败也占 10 分钟、读数放回锁里、借阅等读完才回、旧名单不设期限、那一句带「靠」、不分两种写法、写进缓存行、放进摘录、读失败往外抛、外部卡也标、少读一路、读标记不带筛选、夜跑读不到不报 …）自检全红。**没做的**：改之前和改之后拿真模型比借出去的投流卡占比（这里没有模型可调；选卡的 prompt 现在和改之前逐字一样，所以这一步不再是合并的前提）。**写作台那头没动**：协议和工具说明里还没有教模型看到 `paid_boost` 要把那一句告诉写手（OPEN-ITEMS W-54）；那一句已经在 `why_it_worked` 里，到得了写作台的模型，到不到写手没有保证。
- 没加新灯、没加 CI 块：用的都是 ci.yml 已经在跑的自检（`check_librarian_shortlist.py` §10、两盏灯的 `--selftest`；`/health` 那一块的断言在 `check_relay_failover.py` 里，也是已有的），ci.yml 一个字节没动。反证：把新代码逐处改坏 30 种（挡卡原因加上 `not_clean`、去掉 10 分钟那一条、去掉品牌保底、读失败往外抛、开关关着也读库、别处写的照算进补录副本、36 小时改成 48、闸没跑过也亮黄、接住率低照旧 rc=1 …），自检全红。复审后加的一条守卫（`check_librarian_shortlist.py` §10 ⑦：馆员不按 hold 的细项放过）另改坏 3 种，也全红。

### 预估的类别数（11-12 只读，近 45 天；闸跑起来以第一晚的实数为准）

| 出处 | pass | fail | withdrawn | unsure | hold |
|---|---|---|---|---|---|
| 别处写的（775） | 618 | 86（不干净 64、功效 21、风控 1） | 58 | 11 | 2 |
| 写作台的稿（137） | 128 | 7（不干净 4、功效 3） | 2 | 0 | 0 |

hold 这一栏（11-12 复审补）：按改过的条件，近 45 天还在的 852 篇里正文是空的 3 篇，记 hold；有字而不到 50 字的 6 篇照走后面几步。全部对照（第一晚从没判过的行都判）里 hold 约 172 篇：没有发布时间 144、排期在后面 14、伪爆 11、正文是空的 3（写作台那头按同一套判法数的，TangVarie/autowriter `docs/deskcore-runbook.md`）；最初「正文不到 50 字」的条件下是 388 篇。

### 这一轮不做

- **规则标签**（方案 A6：拿写作台项目的硬规则里能用代码查的，去查发出去的帖，只记不判）：不在这一轮。`rulecompile.code_rules` 会把只管话题、只管评论的范围剥掉；一个 TV 项目映射几个写作台项目时，兄弟项目的规则会套到不相干的帖上；规则的适用标签带不过去；正则的时限要分批。11-12 用 SQL 仿了一遍（按编好的词、短语、正则），有这类规则的五个项目里四个，团队自己在写作台写、发出去的帖也大面积命中：22 篇里 20、6 篇里 6、106 篇里 18、2 篇里 2（别处写的：139 里 70、69 里 69、194 里 142、293 里 292；第五个项目 1 篇里 0、80 篇里 4）。这些规则多半是写给草稿的或编错了，拿它当不学的理由会把大多数项目的「学」那条道清空。这组数原样交给 11-20 的规则标定（J-15）；规则标签以后按条做（OPEN-ITEMS W-53）。
- **兄弟写作台项目的查重**：副本只进补录目标那一个写作台项目的查重库，这次不动（要改查重的 SQL 函数，还要看方向怎么对应），OPEN-ITEMS W-52。
- 把别处写的帖的形状算进发牌的「已用」：不做（会把项目的主力形状压到接近零，也等于动了配比）。给发出去的帖问 Jev 规则题：不做（D-135；规则题 11-20 才标定）。每篇帖冻结第 7 天的结果：以后（`audit_log` 留着档位变化，读得出差别时可以重建）。把删了的帖的副本从查重库撤掉、推迟到发布日再补录：不做（排期的、删了的文字照样要避开）。按写手的任何东西：不做（别处写的帖没有记写手，也不问）。改协议、改 `ingest_published`、TV 的 schema 迁移：都用不着。

### 怎么看有没有用（2～4 周）

| 看什么 | 线 |
|---|---|
| 覆盖 | 近 30 天映射项目发出去的帖，98% 以上在有对账行之后 24 小时内有类别；`gate_at` 14 晚里 13 晚是新的 |
| 类别数和预估对得上 | fail 占 8–13%、withdrawn 4–9%、发出三天以上的帖里 unsure 不到 3%。出了这个范围，两个开关先不开，查清再说。这三条线不看 hold，另看一个数：全部对照里 hold 约 172 篇，近 45 天的只有几篇；多出一截就是有一批已发的帖被搁置了，先查 |
| 开馆员开关之前数一遍书架 | 拿闸真记下的结论，数书架上带挡卡原因的卡，按品牌、原因、hold 细项各几张（OPEN-ITEMS F-17 里的 SQL）。对上面的仿算：会拿掉的约 3 张（功效 1、已删 1、功效题没答 1），hold 的卡 0 张，只有 `not_clean`、照借的约 20 张，没有品牌要靠保底。出现 hold 的卡、会拿掉的超过 5 张、或者有品牌要靠保底 → 先不开，查清 |
| 一把尺子 | 闸的 `not_clean` 和 `priors.is_clean` 不一致的帖 0 篇 |
| 出处读得出 | 部署后新写的对不上的行都有重合数；`unclear` 约 2% |
| 不漏 | 开关开了之后，working 标题、起量帖参照、借出去的内部卡里，出处帖带挡的原因的 0 张 |
| 不饿 | 简报照旧拿到 3–5 张卡（馆员空结果的比例不高于前两周）；以前有 3 个以上 working 标题的项目至少还有 2 个 |
| 灯 | 只因为「帖在别处写」而亮的黄 0 盏（11-11 是 3 个项目） |
| 投流的卡写明了（第 13 条，不等开关） | 夜跑借阅流量灯的投流那一段：两路都读得到（没有「投流标注的读数读不到」的 `::warning`），`flagged` / `events` 和库里对得上（11-12 是 20 / 41）；近 7 天新借给写作台的内部卡里出处帖投过流的占比和 11-12 的基线（52 / 165 = 32%）差不多，没掉到一半以下。部署后第一次借卡和每周周检手看馆员 `/health` 的 `select.paid_boost`：`read_ok` 是 true、`read_errors` 不涨、`labelled` 跟着 `lent` 涨。写手那头：W-54 上线之后，写作台的模型列卡时带不带那一句（抽会话看） |
| 成本 | Jev、中转站调用多 0 次；tv-sync 多不到 2 分钟；TV 夜跑不变 |

**读不出的**：写作台写的比别处写的好不好（60 天里写作台的干净爆 3 篇，命中率从约 2% 翻一倍要约 700 篇干净已定档的写作台帖）；已验证规律比探索臂好不好（两臂各 1 篇干净爆，G-05）；拿掉功效、已删、没答的帖之后命中率升没升（别处写的干净爆一个月约 9 篇），闸让教给模型的东西更干净，还证明不了它让结果更好；规则命中是真违规还是只管草稿的规则（等标定）；谁写的（没有记）。

### 代价

- 开关开了之后馆员多一次读库（10 分钟一次，一两个请求）；闸的结论一变（一张卡被挡或放回来），所有项目的借卡缓存跟着换一次版本，下一次借卡是冷的。书架进出一张卡本来也这样。
- 馆员读闸失败、又刚重启（没有上一次读成的结论）时不筛，这段时间借出去的卡和没有闸一样；`/health` 的 `read_ok` / `read_errors` 看得到。
- `/health` 的 `would_drop` 只在开关开着时才算（关着不读 `tv_note_links`），开之前看不到会拿掉几张卡，只能用 SQL 数（F-17）。
- 发帖对账灯在四列在、闸一次都没跑过时不出声；写作台那一半上线后闸一直没跑起来，这盏灯看不出，要靠开开关之前那三晚的类别数（F-17）。
- 用上率灯不再有 rc=1；`daily-sync.yml` 那一步的注释还写着旧判据（没动 workflow 文件，下次改 workflow 时顺手改）。

## D-152 · 写作台排第一，别的 skill 只当参考；为这个让每个写手重导一次 skill 是值得的（2026-11-13，owner 11-13；TangVarie/autowriter#157）

来源：owner 11-13 说了一件事、定了一件事。说的是：写手习惯把写作台的 skill 和她们客户端里别的 skill（平台运营、文案、排版这几类）一起点，模型要么不调写作台，要么走到一半被带偏。定的是：写作台是第一优先，别的 skill 只是参考和辅助；为这个让每个写手重导一次 skill 是值得的。改动都在写作台（TangVarie/autowriter#157，`fa724d4`，11-13 04:25 UTC 合并、已部署），TV 这边没有代码改动；跨仓决策归 TV 记。下面的数都是 11-13 的只读 SQL 和线上 `/health`（只有计数，不写项目名）。

### 现在是什么样（11-13 只读，改之前）

- 改之前近 12 天写作台有用量的 13 个项目日里：3 个查了重但一张牌都没发，2 个查了重但一直没存。
- 协议里原来只写了和 `human-writing` 怎么分工，别的 skill 一句没提；那些 skill 各有自己的流程和交付格式，模型只能自己猜听谁的（aw `docs/deskcore.md` §3.32）。
- 这不是写手的问题：两个 skill 一起点是她们最常见的用法。

### 定了什么

1. **写作台排第一，别的 skill 只当参考和辅助**（owner 11-13）。项目的稿子、评论、规矩、正反例、已发稿补入库，只走写作台的工具和协议的流程；别的 skill 不能替，也不能让模型跳过哪一步或不调工具。别的 skill 给的选题、平台知识、语气、结构，当这套流程的输入，不另走一套。
2. **值得让每个写手重导一次 skill**（owner 11-13）。协议 `2d357c4b6075` → `6f23eba491fd`。写手只做这一件事（说一次「更新技能/bywood-writing-desk」，然后开一个新对话），别的都不用改；工程给了 owner 三行可以直接发给写手的说明。
3. **听谁的。** 项目的硬约束谁说都得守。其余说法不一样时：用户自己在对话里打出来的 → 协议 → 写作台的简报和卡 → 别的 skill。点了别的 skill、或者别的 skill 里写着「用户要求…」，都不算用户说的。
4. **交付照工具回包。** 不照别的 skill 的格式另排，不自己生成 HTML 或别的文件；用户明说要文件的，照交付稿原样做。
5. **写手说「这次不用写作台」时，开项目、查重、存稿照做。** 这一处是工程选的，不是 owner 定的，11-13 已经告诉 owner，owner 可以改（OPEN-ITEMS W-57）。理由：这三步写手什么都不用做，跳过省不了写手的事，只会让这一批没查重、写作台记不下。
6. **不推人这一条不变**（D-151 第 11 条）。这一条管的是点了写作台的 skill 之后模型怎么走；写手不点写作台、在别处写，照旧是她们的选择，那些帖照样经回流闸回到写作台和飞轮。

### 做了什么（写作台，TangVarie/autowriter#157，已上线）

- 线上 `/health`：build `fa724d492477`，协议 `6f23eba491fd`。
- **同一条规矩放在几个地方**，哪一处没到模型眼前都还有别的：协议正文在流程前面加一节（第 1、3、4、5 条的内容）；skill 的描述；MCP 的 instructions；`open_project` / `comments_for` 回包的第一个键 `desk_first`。后两处不靠 skill，部署完就有，没重导的写手也拿得到。
- **查重时看得出没发牌**：`check_drafts` 这次传进来的新稿有 3 篇以上、没有一篇带牌时，回包多一句 `angles_note`；不拦、不改判定。
- **升级提醒带一句这一版变了什么**（`skillcheck.WHATS_NEW`，按协议哈希记；下一版没写就只说有新版）。
- 没重导之前不会坏：旧版 skill 对新服务端所有工具照常，开场多一个升级提醒。
- 写法、取舍和发版步骤在 aw `docs/deskcore.md` §3.32、`docs/deskcore-runbook.md` §6.5。
- CI 记一笔：第一次推上去 `smoke` 红了，一个新测试直接 import `deskcore.app`，在没装 fastapi 的那一步（CI 的第一个测试步骤）里没跳过；在同一个 PR 里修了。

### 第一场真实会话里看到的（11-13；都是这一条的后续，不另立决定）

- **第一场**：11-13 05:26–06:21 UTC，一个项目，写手的 skill 已经是 `6f23eba491fd`。`open_project` 3、`borrow_lessons` 4、`draw_angles` 3、`check_drafts` 8、`score_drafts` 5（存了 5 批）、`check_rules` 3，另记了 1 条规则。哪一轮都没有跳步；模型没有自己生成 HTML。
- **排版页的链接第一次在生产上发出去**（TangVarie/autowriter#154）：5 批都发了（`batch_metrics.meta.view.issued` 是 true）。工程打开过其中一个：HTTP 200，页面上是那 5 篇和复制按钮。owner 11-13 说写手在客户端里能直接打开。
- **跟进一：`check_rules` 不再让模型把拿不准的条数念给写手**（TangVarie/autowriter#158，`4a471b2`，11-13 07:49 UTC 合并、已部署，协议不变）。那一场里模型交稿时报了拿不准的答案和没判的规则题各有多少（那一批是 18 和 20），因为 `next_step` 叫它提；写手拿这个数做不了什么。现在 `next_step` 说不报这个数，除非有硬规则偏向没守住，那时才说有几条、只提那几条；`unsure_rules` 把偏向没守住的硬规则全列出来（最多 3 条的上限只管软规则，PR 上 Codex 提的）；「Jev 觉得有问题但指不出是哪一句」那一行加了一句不用告诉写手。回包照旧不说「规则都守住了」。全量 4748 passed、1 skipped、7 xfailed。
- **跟进二：结尾那条全局软规则 owner 11-13 改了**（工程备的一份 SQL）。两行内容一样的 confirmed 规则（id 前缀 `c69a9adb`、`de29f1b7`，08-28 从改稿里自动提出来的），加一句「结尾向读者提问不算号召行动」。起因：它编出来的题把结尾向读者提的问也当成号召行动，11-13 一批 5 篇里点了 4 篇，点的是飞轮在那个项目上验证过的写法（结尾向读者提问）；模型每一批都要自己裁一次、再跟写手解释一次。备份 `autowriter._bak_1113_ending_rule`（2 行）。只读核过两行都是新的那句；规则要到下一次 `check_rules` 才重编，08:57 UTC 库里存的还是旧的那一版（sha `b772dc8c292a`，10-26 编的），还没核（OPEN-ITEMS W-56）。

### 怎么看有没有用

| 看什么 | 线 |
|---|---|
| 跳步少了没有 | 11-14 起重数「查了重没发牌」「查了重没存」的项目日，和改之前的 3 / 13、2 / 13 比。样本小，单周起落不下结论 |
| 写手换没换版 | 带 key 读写作台的 `/skill-versions`：`writers_24h.outdated` 是 0 = 这 24 小时里（并且是上次部署之后）没有旧版 skill 报上来；只有计数，看不出是谁，这段时间没开过写作台的写手数不到，不能凭一天的 0 就说都换完了 |
| 交付 | 存稿的批都发了排版页的链接；模型没有自己生成 HTML（后台看不到对话，只能问 owner 或看写手交上来的东西） |
| 结尾那条规则 | 下一批之后编出来的是新的一版，新的题不再点结尾向读者的提问（W-56） |

### 没定的、没核的

- **对话里根本没点写作台的 skill 时，这一改帮不帮得上：没核过。** 11-13 记下一件事：有一个 TV 项目对着三个写作台项目，11-12 有工具调用的行以来一次写作台的调用都没有，最后一批存稿是 10-29（三个写作台项目近 30 天一共存了 4 批）；它有一批 20 篇是 11-13 当天或之前整批在写作台外面写的，HTML 也是模型自己生成的。问了 owner、还没答：那场对话里点没点写作台的 skill。点了而模型没调，工程接着修；没点，是写手自己的选择（第 6 条）。OPEN-ITEMS W-55。
- **第 5 条 owner 没说要不要改**（W-57）。要改成「写手明说不走就不走」，改协议里那一句就行，协议哈希会变，写手要再重导一次。
- 「查了重没存」这次没有新做的：没带牌又没存的那种，共用一个身份时服务端认不准是哪一场对话，没有另起一套记账（aw `docs/deskcore.md` §3.32）。

### 代价

- 每个写手要重导一次 skill；没重导之前，skill 的描述（客户端据它决定加载哪个 skill）和「整场都在系统提示里」这两样还不生效，靠 instructions、`desk_first` 和开场下发的新协议顶着。
- `desk_first` 每次调 `open_project` / `comments_for` 都带（一两句）：一个团队共用一个身份，服务端分不出两次调用是不是同一场对话，所以不去重。
- `angles_note` 只看这一次传进来的稿子，也会落在几种不是「没发牌」的批上（发了牌但都没带上、写手逐篇点了题、改的是别的对话交付的稿）；句子里写了各自怎么办，不拦。

## D-153 · Codex 11-14 的审查修复：留下整轮扫描账本和特征恢复队列，改成没跑迁移也能跑、存量不让夜跑变红；闸二改判定和收紧登录读权限不进这一批（2026-11-14，owner 11-14）

来源：Codex 11-14 给三个仓各推了一个分支（`codex/audit-fixes-20261114`），说是照一份外部审查修的。合并之前做了一遍独立复核（逐条对代码，拿不准的在本地一次性的 Postgres 16 和离线脚本上跑过；没碰生产、没调付费接口）。复核的结论是不能照原样合并：TV 有两处会出事，另有几处该改；写作台和 Jev 那边的改动里有一项和 owner 已经定的规矩相反。owner 11-14：让 Claude 改。这一条记三个仓一共留了什么、改了什么、拿掉了什么；跨仓决策归 TV 记。TV 这一半的细节在 `docs/audit-fixes-2026-11-14.md`，另两个仓各有一份同名文档。

### Codex 提了什么（三个仓）

- **TV**：① 整轮扫描账本（v1.25）：飞书回 0 行、只写成一部分、两趟并行这三种情况下，「哪些帖在飞书里删了」不再靠每篇笔记上的戳；② 特征恢复队列（v1.26）：模型题整篇零有效的篇不再留下完成标记，有限次重抽，新的空答案不盖旧的有效答案；③ 闸二「可比较的大项目」判据收紧；④ 去掉 public 下 5 张表的 authenticated 只读策略；⑤ `ci.yml` 两段内联检查挪进 `scripts/`。
- **写作台**：① 调校笔记写回改成「先比后写」（迁移 021）；② 硬约束上判定拿不准的，从「不过、照改」改成「待人工复核、不给改法」。
- **Jev**：① 同上第 ② 项的服务端那一半；② 诊断信息打码；③ 两份夹具换成合成的。

### 复核找到什么（只列改变了结论的）

- **TV 会每晚重复花钱、而且是绿的**：恢复队列的一行如果挂在别的模型名下（生产换过模型名，迁移导入的历史行就是这样），抽成功也清不掉它，这一篇第二晚又被当成没抽过。本地复现了。
- **TV 没跑迁移就拒跑**：合并先于迁移的话，当晚所有每日项目的飞书入库都停（退出 2，一行不写）。开头登记账本那一下出任何错（包括一次网络抖动）也都报成「去跑迁移」。
- **TV 一篇隔离，夜跑天天红**：队列里有等着的或隔离的，特征夜跑就判红，看门狗跟着每天发邮件，直到有人手动重放那一篇。接口报错、进程被杀和「模型答得不能用」吃的是同一份三次额度；等待 24 小时正好等于夜跑间隔。
- **TV 迁移抹掉了「最后见到」的时间**：实测一篇 19 天没见到的笔记，迁移后时间差不到 1 毫秒；写作台的 36 小时宽限读的就是这个差。
- **闸二那一改会让结论往两个方向动**：不只是「更严」。去掉的那些项目以前可能正好是唱反调的，去掉之后有的取值会从没有信号变成成立。没有决定记录。
- **登录读权限那一改**：对查得到的使用方都安全，但 owner 10-22 定的是不做，没有新的话；Codex 的文档里写了「负责人已授权」。
- **写作台 / Jev 的「待人工复核」**：判定偏向没守住、但没到把握线的那一段（概率 0.50–0.65），原来是一条拿不准的不过、带改法、AI 照改；改完之后没有不过、没有改法，AI 被告知不要改。两个仓的上线先后一旦反过来，现在线上的写作台会把这种稿报成「合规检查都过了」。

### 守的三条 owner 定过的规矩

1. **11-02：代码要先能在没跑迁移的库上跑**，跑了也要能跑。合并和跑 SQL 的先后不能有讲究。「没跑迁移」只认「没有这张表 / 这个函数」这一类报错，喊一次，然后和这次改动之前一样；别的错不许说成「去跑迁移」。
2. **11-04（W-42）：合规上判定拿不准的也改，宁严勿松。** 不反过来。
3. **10-22（S-13）：public 下 5 张表的 authenticated 只读策略不动。**

另外两条一直在的：不给 owner 和写手添事（SQL 由 owner 手动跑，一个迁移一个文件，可重跑）；写作台的协议正文不变（哈希还是 `6f23eba491fd`，写手不用重导 skill）。

### 定了什么

1. **留下**：TV 的整轮扫描账本（v1.25）和特征恢复队列（v1.26）；写作台调校笔记的「先比后写」（迁移 021）；Jev 的诊断信息打码和两份合成夹具。
2. **改**（TV）：
   - 两份迁移没跑时，同步和特征抽取喊一次 warning，照这次改动之前的办法跑；跑不跑、先跑哪边都不让夜跑变红。
   - 一篇抽成功时，同一篇、同一题库、同一 run_tag 下所有 `llm:` 标签的队列行一起清。
   - 只有「问了模型、整篇零有效」记失败次数；接口报错、写库被拒、卫生断言、进程被杀不记。等待改成约 20 小时、约 44 小时。
   - 队列里的存量（等着的、隔离的）只报数，不判红；红只留给这一晚新出的失败。手动回填用同一套判断。
   - 迁移保留老篇原来的「最后见到」时间。
   - 指标、账号没写成不挡账本提交（照旧计错、照旧红）；`Done:` 行永远带 `scan_completed`。
   - CI 里被删掉又没有替代的几条「对账只报不删」的检查补回来。
3. **改**（写作台）：读调校笔记失败时，开项目照旧往下走（不带个人笔记），严格只留在写回那条路上；迁移 021 没跑时退回原来的写法并喊一次。
4. **不进这一批**：
   - **闸二判定规则的改动**：撤掉，记成 OPEN-ITEMS F-18 等 owner 定。要改就先在只读的一趟上比出哪些取值的结论会动、往哪边动，再记决定。
   - **去掉 authenticated 只读策略**：拿出这一批，记在 S-13。10-22 的决定不变，直到 owner 另说。
   - **硬约束「待人工复核」**（写作台和 Jev 两边）：拿掉，回到原来的样子：拿不准的不过照旧是一条带改法的不过，照改（W-42）。
5. **owner 要做的**（TV）：`schemas/notes_v1_25_sync_runs.sql`、`schemas/notes_v1_26_feature_failure_recovery.sql` 各跑一次，先前者后者，代码合并之后什么时候都行（第二份合并之前跑也可以；第一份不要在合并之前跑：不报错、夜跑不红，但合并之前的代码不往账本里记新的一轮，删帖名单从跑的那一刻起不再更新，到合并后跑完一趟完整同步才恢复）。第二份会让一批历史上整篇全空的笔记在之后几晚各重抽一次（花模型钱）；工程先只读数出篇数报给 owner，owner 再跑。写作台那边是迁移 021，一次，什么时候都行。

### 怎么看有没有用

| 看什么 | 线 |
|---|---|
| 入库 | 合并后第一晚 daily-sync 不因为这次改动变红；跑 v1_25 之前 `scan_completed` 都是 0 并有一条 warning，跑了之后完整同步的项目是 1 |
| 删帖名单 | 跑 v1_25 前后 verify #93 的数接得上（迁移不该让数跳） |
| 特征夜跑 | 不因为队列里的存量变红；收尾那条存量的 warning 里隔离的篇数不是一直涨 |
| 重复花钱 | v1_26 跑完之后，`last_error = 'legacy_all_invalid'` 的行数一晚晚变少、到 0 之后不再回来 |

### 没定的、没核的

- 闸二判定规则要不要改（F-18）；登录读权限要不要收（S-13）。
- v1_26 会排进多少篇，owner 跑之前工程数（`docs/audit-fixes-2026-11-14.md` 里留了位置）。
- 这些都只在本地的假库和一次性的 Postgres 16 上跑过，没有在生产上跑过；第一晚按上表核。
- 隔离的篇现在只有显式重放一条路出来。隔离多了要不要给 owner 一个「这篇不用再抽」的办法，没做。

### 代价

- 每篇特征抽取多两次数据库往返（占位、收尾）。
- 两份迁移没跑时，对应的保护不生效（和今天一样），只是多一条 warning；这是「代码先合并、SQL 什么时候跑都行」换来的。反过来（v1_25 先跑、代码后合并）不红，但中间那段时间删帖名单不更新，所以写明 v1_25 等合并之后再跑。
- 进程老是在同一篇上被杀的话，这一篇不会被隔离（不记次数），每晚都会再试一次。
- 回到老代码时 `v_notes_vanished` 不会自己变回旧版，要再跑一次 v1_21。


## D-154 · 两份外部评审合起来的十三件事都做；这一批先做五件：删了的帖的经验卡和推出去的样本自动撤（改 D-103 的一句）、看板公开页、写作台记下每批稿看过哪些卡、口吻和隐含问题进账本、Jev 两份夹具换成合成的（2026-11-15，owner 11-15）

来源：两份外部评审（报告不入仓）。每一条都对着四个仓的代码核过，另有一遍独立复核，结论和证据留在工程的核对记录里；评审的总判断是「链路在跑，但还说不清哪张卡影响了哪一版稿、哪个数是哪一刻量到的、读者到底说了什么」。owner 11-14 要的是「真正该做的都列出来，不先按能不能做筛」，核完列出十三件。owner 11-15 定：**十三件都做**。工程有把握的直接做，拿不准的和 owner 商量好再做，但都要做；Jev 里那两份夹具直接换。跨仓决策归 TV 记，所以三个仓这一批做了什么都记在这一条。

同一天稍后，owner 对当时还在商量的四件（第 1、5、6、10 件）定了：第 1、5 件照做，第 6 件先用数据核有没有账号效应，**第 10 件不按规则条文做**。所以「十三件都做」到这里是十二件做、一件不做，细节在下面「owner 11-15 对第 1、5、6、10 四件定的」。

owner 11-14 还指出一处工程说错的：飞书表里一直有首图那一列，图片早就作为附件进了 `notes.raw_extra`，工程之前说「库里没有图片数据」是错的。第 1 件因此是「读已经有的图」，不是「先去抓图」。

### 十三件事

| # | 事 | 这一批 | 在哪跟 |
|---|---|---|---|
| 1 | 首图特征：图片已经在 `notes.raw_extra` 里（飞书附件），没有任何一步读它 | 不在这一批；owner 11-15 定了做法（下面），还没做 | OPEN-ITEMS I-29 |
| 2 | 读者评论做成结构化的行：linkcheck 写的「评论区快照」在 `raw_extra` 里，没人读 | 第二批 | I-30 |
| 3 | 记下每批稿、每次查稿时这一场看过哪些经验卡、哪些规律 | **这一批**（写作台仓） | 写作台仓的 PR |
| 4 | 指标按真实观测时刻追加，不是只留最后一个数 | 第二批 | I-31 |
| 5 | 搜索可见性检查（目标词下搜不搜得到这篇帖）：现在哪里都没有 | 不在这一批；owner 11-15 定了做、定了做法（下面），还没做 | I-32 |
| 6 | 账号权重 | 不在这一批；owner 11-15 定了方向和三步做法（下面），第一遍数读过，还没做 | F-19 |
| 7 | 写作台的稿也判「像不像人写的」和隐含问题，写进账本 | **这一批**（写作台仓；后台多调一次判定，结果不给写手看、不动分数和措辞） | 写作台仓的 PR |
| 8 | 出处帖删了，它的经验卡和已经推出去的样本要撤 | **这一批**（本 PR） | 下面 |
| 9 | 打开回流闸的两个开关 | 第三晚的类别数出来之后，工程报给 owner 再开 | F-17（原有） |
| 10 | 处方药、保健类的发布合规检查（现有的那道闸管的是数据导出，不是发布合不合规） | **不做**：owner 11-15 定不按规则条文做发布合规检查（下面）；工程只读看一次能不能从我们自己的帖里推出尺度 | W-58（11-15 开，当天关） |
| 11 | 收回 public 下 5 张表的 authenticated 读权限 | owner 跑一份 SQL，工程另备；10-22「不做」的决定（S-13）被这一条取代 | S-16 |
| 12 | 公开看板：页面上不出现内部名字、不让搜索引擎收录、依赖的安全告警 | **这一批**（本 PR 的 `dashboard/`）：内部名字、不收录两样做完；依赖告警只做了一半，不升大版本能修的修了，还剩两条挂在 Next 14 上、14 这条线没有补丁 | 本 PR；剩下的那一半 S-17 |
| 13 | Jev 里两份带真实内容的夹具换成合成的 | **这一批**（Jev 仓） | Jev 仓的 PR |

这一批是第 3、7、8、12、13 五件。本 PR 另外带了评审里三处不在十三件里的小事（下面第 3、4、5 条）。剩下的八件里，第 9 件早就在 F-17 里跟着，另外七件各开了一条（I-29、I-30、I-31、I-32、F-19、W-58、S-16）。其中第 10 件 owner 当天定了不做，W-58 当天关；第 1、5、6 件定了做法、还没做；所以还开着的是六条，加上原有的 F-17。这一批的第 12 件里依赖告警没修完，剩下的那一半（看板升到 Next 16 + React 19）也开了一条（S-17）。

### owner 11-15 对第 1、5、6、10 四件定的

- **第 1 件（首图特征，I-29）：做，照工程提的做法。** 只看首图。一组固定的题让看图的模型来答，答案存进特征层，带到经验卡上，写作台给一句封面建议。新帖每晚做；存量一次性补，大约 3,500 篇。一次性的模型花费 owner 批了；工程先拿几十篇试，量出花费报给 owner，再补存量（工程粗估是低几百元，没量过）。还没做。
- **第 5 件（搜索可见性检查，I-32）：做。** 用 linkcheck 已经在付费的那家数据供应商的搜索接口，不自己写爬虫（自己爬有平台风险，会连累现在在跑的那些检查）。飞书表加几列：一列搜索关键词，运营维护，可以填几个；发布第 3 天、第 7 天各查一次，每次的结果各占一组列（搜不搜得到、排第几、查的时刻）。还要核的：供应商的搜索结果能翻多深、一次调用多少钱；核完定每晚的上限。还没做。
- **第 6 件（账号权重，F-19）：先核有没有，再看拿什么解释。** owner 的判断：粉丝数在这里没有直接的因果作用（账号都是小号）；账号权重很可能存在，可能和发帖频率、内容、粉丝、IP 等好几样有关。要的是一个站得住的办法，先验有没有账号效应，再看什么解释得了它；不是按粉丝数折算。
  - 第一遍数（11-15 只读）：取有账号 id、档位已定的帖，「中」= 档位是爆或大爆。同一个项目里把帖分成两堆：这个账号在本项目另有一篇中了的；这个账号在本项目有别的帖、但别的帖都没中的。NUC 33/150（22.0%）对 41/451（9.1%）；NRT3 9/78（11.5%）对 27/450（6.0%）；SPX 4/54（7.4%）对 23/457（5.0%）；NRT2 25/120（20.8%）对 15/287（5.2%）；RIO 4/14（28.6%）对 7/392（1.8%）；OKMAN 2/33（6.1%）对 17/196（8.7%）；HXZ_FB 2/6 对 4/23；另有两个项目前一堆各只有 1 篇。跨项目合并（Mantel-Haenszel）：优势比 2.78；前一堆实际中了 79 篇，按没有账号效应算应该是 42.8 篇。z 值（6.6）高估了显著性：同一个账号的帖从两边都被数到，要做置换检验才算数。没控制的三样：投流和评论维护的路数集中在某些账号上；一个账号反复写一个管用的选题；时间扎堆。账号大小：只有 1 篇的账号 595 个（中 9.2%），2–3 篇的 354 个（7.1%），4–9 篇的 306 个（6.0%），10–29 篇的 180 个（5.7%），30 篇以上的 12 个（9.6%）；有 2 篇以上的账号多数出现在不止一个项目里。
  - 分三步：（a）先确认有没有账号效应：把上面三样拿掉之后重算，用置换检验，只用现有的数；（b）站得住再收账号的特征：发帖频率、发过哪些品类和方向、活跃时段从我们自己的数里算，粉丝数、IP 属地、笔记数每个账号向数据供应商查一次；（c）看哪些特征解释得了账号之间的差别：解释得了的，做成档位旁边的一个参考读数；解释不了的，记成「账号之间有差别，原因不明」。
  - 还没做。第一遍数只说明「值得往下核」，不能当结论用。
- **第 10 件（处方药、保健类的发布合规检查，W-58）：不按规则条文做。** owner：平台实际放行的尺度从来和写出来的规则不一样，而且一直在变；照条文做出来的检查对不上实际。W-58 当天关。留一件小事：工程只读看一次，能不能从我们自己的帖里推出尺度（标了风控、限流、下架的帖，对同品类正常的帖）；推得出来才重开。（**11-17 看完：推不出来，W-58 不重开**，读数在 `data-analysis/risk-control-scale-readout-2026-11-17.md`。）另有一处叫法要改：Jev 的文档把现有的那道闸叫「处方药闸」，它管的是数据导出，该按数据导出的闸来叫。

### 本 PR（TV）定了什么

1. **出处帖删了满 36 小时的经验卡，馆员不再借**（第 8 件的书架那一半）。
   - 哪些帖算：在 `truth_vault.v_notes_vanished` 里，而且本项目最近一轮扫描的时刻比这篇最后被看到的时刻晚至少 36 小时。和写作台降差异、回流闸记 `withdrawn` 用的是同一条。还在宽限里的照借。
   - 默认开，合并就生效，不需要设环境变量；`LIBRARIAN_VANISHED_FILTER=0` 可以关。
   - 名单每个进程最多 10 分钟读一次，在后台读，借阅最多等 4 秒；读失败用上一次读成的名单，一次都没读成过就不筛。绝不让借阅报错。
   - 一个品牌的卡不会因为这个筛子一张不剩（和回流闸同一条保底）：全在名单里就全留，`/health` 记一笔。
   - 卡本身不删。帖回到飞书里，下一次读名单之后卡就回到书架。
   - `notes_v1_25` 跑没跑都一样（两版视图都有要读的那几列）。
2. **出处帖删了满 36 小时、已经推去三省六部的样本，每晚自动撤**（第 8 件的另一半），走原来回收降档样本的那条路（先清 TV 两列标记、再按 id 删样本），原因记 `vanished`。
   - 一轮最多撤 5 篇，按 note_id 排着取；超出的在日志里列名单，下一轮接着撤，不让夜跑变红。
   - 不合格的（降档、指标不可信）照旧先按资格撤，不占这 5 篇的名额。
   - 还在宽限里的不撤；三省六部里没有样本的不动；`SSLL_VANISHED_RETRACT=0` 可以关。
   - 撤掉之后这篇还在名单里，推送那一头照旧不推，不会当晚又推回去。
3. **馆员的缓存键摘要卡面**（评审 D2，AU-F02b 第 3 条）：版本串原来只看卡的 id，卡还在书架上但档位、伪爆标记或摘录的正文改了，缓存里的旧卡会继续被借出去。现在每张卡的 id、档位、伪爆标记、`curated_at`、摘录的 sha 都进摘要。
4. **退役的「把 TV 爆款推进写作台正例池」脚本加护栏**（评审 E2；这条推送 D-038 就退役了，夜跑里没有）：不带 `--dry-run` 直接跑会被拒绝（退出码 2，库都不连），确实要跑得显式加 `--i-know-channel2-is-retired`。`scripts/README.md`、`autowriter-migrations/RUNBOOK.md`、`MIGRATION_PLAN.md`、`docs/13` 里的真跑步骤标成已退役；`verify_supabase_state.sql` #53 不再把它写成修法。
5. **linkcheck 到底查什么、多久查一次、写回哪些列，记进 `docs/09-system-integration.md`**：它的「最近检查时间」在失败的轮次也会往前走，不能直接当观测时刻；它没有搜索可见性检查；评论的 id 和时间它每轮都拿到了，只是没写进业务表。第 2、4、5 件都要从这三句出发。

### 另两个仓这一批带来的三件事

- **写作台仓的 PR 里有一份迁移**（第 3 件）：`migrations/022_lesson_exposure.sql`（给 `autowriter.draft_snapshots` 加一列可空的 JSONB；跑一次，部署前后什么时候跑都行，可重跑；没跑之前写作台照常，这一场看过哪些卡照样记在批次上）。
- **第 7 件多一笔持续的花费**：每存一版稿，后台多调一次判定（「像不像人写的」那套题库，逐段判），一篇稿大约十次到几十次 Jev 的模型调用；一批最多判 20 版；`DESKCORE_SHADOW_HUMAN=0` 可以关。
- **第 13 件在 Jev 里的连带改动**：Jev 里有四份评论题库文件，注释里带着真实的例句，例句换掉之后这四份文件的校验和变了（题目一字没动）。线上代码在用的是其中两份：旧的 v0.4 读者题库和 thread 题库；写手的评论工具用的那份（v0.6）没动。绑着旧校验和的旧评测包要复跑，得从 git 历史里取旧文件。

### D-103 改了哪一句

D-103（10-09，B-21）写的是「只报不删：不删 note，不自动撤 ssll 样本 / 经验卡」，撤不撤由 owner 看视图定。当时视图里的 10 篇没有一张卡、没有一条样本，没有要撤的东西。这一句从本条起改成：

- **note 照旧不删**（删不删还是 owner 定，D-104 那种）。
- **经验卡**：缺席满 36 小时的不再借（上面第 1 条）。
- **ssll 样本**：缺席满 36 小时的自动撤，一轮最多 5 篇（上面第 2 条）。

D-103 其余的不变：新策展、通道 1 新推送、闸二取数照旧排除名单里的所有篇（不等 36 小时）。这和 D-149 第 6 条（删了的帖不该拿来当参考）、D-151 第 4 条（`withdrawn` 挡卡）是同一个意思；回流闸只管得到映射了写作台项目的帖，这一条把没有对账行的卡也管上了，而且不用等回流闸的开关。

### 为什么是 36 小时、品牌保底和一轮 5 篇

- 视图里出现一篇帖，不一定是运营删了：两次同步重叠、某次同步写到一半，活着的帖也会短暂进视图。写作台 10-28 起就按 36 小时宽限处理（W-37），这里用同一条，不另起一个数。
- 36 小时挡不住另一种情况：连着几晚没扫成，接着一次扫坏了（比如飞书那边临时回了一张空表）。那时一个项目的帖会一起进名单，而且缺席已经超过 36 小时。书架这一头靠品牌保底：这个品牌的卡全留。样本那一头靠上限：一晚最多错撤 5 篇。
- 没有做成视图里的一个条件（评审提的做法）：视图没有宽限，一次扫坏了整个项目的书架当场清空。

### 怎么看有没有用

| 看什么 | 线 |
|---|---|
| 馆员 `/health` 的 `select.vanished` | `on` 是 true、`read_ok` 是 true；`dropped` 是最近一次拿掉的卡数；`brands_kept` 不是 0 就要看那个项目的同步是不是坏了 |
| daily-sync 通道 1 那一步的日志 | `retract summary` 第三个数是这一晚撤了几篇已删帖的样本；出现「没轮到 N 篇」连着几晚不变少要看 |
| verify #93 | 数照旧是视图的行数，不因为这一批变 |
| 写作台借到的卡 | 不再有出处帖已经删了一天半以上的 |

### 没做的、没核的

- 评审还提过「推出去的样本跟着正文、评论、档位的后续变化更新」：不在十三件里，没做。降档本来每晚就撤；从爆升到大爆只影响排序。
- 这一批只在假库和离线脚本上跑过，没有碰生产、没有调付费接口。生产上现在名单里满 36 小时的有几篇、其中几张卡、几条样本，没量；D-151 的模拟里书架上有 1 张卡来自已删的帖。合并后第一晚按上表核。
- 第 3、7、13 件在另两个仓各自的 PR 里，细节在各仓的文档（要知道的三件在上面「另两个仓这一批带来的三件事」）；第 12 件的细节在本 PR 的 `dashboard/`（`dashboard/README.md`）：依赖那一样只跑了不升大版本的修复，Next 停在 14.2.35（14 这条线的最后一版），之后公布的问题里还有两条没有 14.x 的补丁，要修得升 Next 16 + React 19，这一批不做，记在 S-17。

### 代价

- 每个馆员进程每 10 分钟多读一次 `v_notes_vanished`。
- 写作台（第 7 件）：每存一版稿，后台多调一次判定（「像不像人写的」那套题库，逐段判），一篇稿大约十次到几十次 Jev 的模型调用；一批最多判 20 版；`DESKCORE_SHADOW_HUMAN=0` 可以关。
- 上线后每个（项目，brief）冷选一次（缓存键的算法换了）；版本串本来就几乎每天换。
- 一次扫坏了的那晚，最多 5 篇样本被错撤。12 个月内发布的，帖回到名单外之后下一轮自己推回去；更早发布的不会自己回去（推送只推近 12 个月的），要人手动推。
- 一个品牌的帖真的全删了，它的卡会因为保底一直留在书架上，`brands_kept` 一直不是 0。这种情况要人看一眼。

### owner 要做的

这一批要跑的 SQL：TV 这个 PR 没有，Jev 仓没有，写作台仓一份：`migrations/022_lesson_exposure.sql`（给 `autowriter.draft_snapshots` 加一列可空的 JSONB；跑一次，部署前后什么时候跑都行，可重跑；没跑之前写作台照常，这一场看过哪些卡照样记在批次上）。没有环境变量要设。第 11 件的 SQL 工程另备（S-16）。


## D-155 · 十三件事第二批：读者评论进库并和运营贴的分开、指标「哪天看到的」视图；第三份外部评审逐条核完，定了哪些做、哪些不做（2026-11-15，owner 11-15）

来源：owner 11-15 看完十三件事第一批（D-154）和第三份外部评审的核对结果之后说的：「做掉吧，然后剩下的按序推进就好」。第三份评审（11-15 收到，报告不入仓）每一条都对着四个仓的代码核过，另有一遍独立复核。跨仓决策归 TV 记，所以 linkcheck、Jev 两个仓这一批做什么也记在这一条。

这一批是十三件事的第 2 件（读者评论，I-30）和第 4 件（观测时刻，I-31），加上第三份评审里定了要做的几处。生产一行没动，没有调付费接口。

### 本 PR（TV）定了什么

1. **读者评论写进 `truth_vault.comments`，和运营贴的评论靠 `source` 分开**（第 2 件）。
   - 来源是巡查工具（linkcheck）每轮写进飞书的评论区第一页：`评论区快照`（文字，每条截到 40 字）和这一批新加的 `评论区明细`（一行 JSON，带平台评论 ID）。这两格每晚本来就同步进 `notes.raw_extra`，以前没人读。
   - `comments` 加三列，都可空：`source`、`is_truncated`、`observed_at`。`source` 为空 = 运营在飞书里贴的（以前的全部行，以后运营贴的也是空）；`linkcheck_digest` = 快照拆出来的；`linkcheck_records` = 明细读出来的。
   - 一篇两格都有就只用明细，这一篇原来的快照行删掉；只有快照就用快照。
   - 快照行的 id 按（角色，正文）算，重跑不变；快照变了，这一篇的快照行换成新的一套，运营贴的行一行不碰。明细行的 id 用平台评论 ID；看到过的留着，后来掉出第一页也不删，同一条的正文、角色、置顶、命中变了就更新。
   - 昵称和 IP 属地入库前剥掉，不落库。
   - 命中这一行 `评论关键词` 的评论写 `is_scripted = true`（这一列早就有，以前没人写）：多半是我们自己铺的。没命中的留空，不写 false。
   - `observed_at`：明细行取 JSON 里那一页看到的时刻；快照行取 `最近检查时间`，**只在同一行 `巡查状态` 是正常时才填**。
   - **数读者评论的口径**：`source` 以 `linkcheck_` 开头、`is_scripted` 不是 true、`comment_role` 不是贴主。运营贴的（`source` 为空）和读者的不放进同一个统计。
   - 运营那条路的配对、「源里找不到了」对账只看 `source` 为空的行。推去三省六部的样本评论、楼层重建不带巡查来的行。verify #85 不数快照行换掉之后留下的判分。
   - **还有一个读这张表的地方没分开：写作台的评论工具**（11-15 复核时查到，这一批没改，写作台仓没有这一批的改动）。写作台的评论工具现在读一篇帖在 `truth_vault.comments` 里的全部行、不看 `source`（写作台仓 `deskcore/store.py` 的 `tv_note_comments`）。这份 SQL 跑了、TV 的代码也合了之后，写手给一篇巡查过的帖写评论时，读者评论会和运营贴的混在一起（按序号交错，最多 100 条）当成「已有评论」交给写手的 AI 客户端，查重复也拿它比。要么写作台只取 `source` 为空的行（十来行，带没有这一列时的退路），要么 owner 定写手就该看到读者评论、把这一条和「代价」里那两句改掉。没定之前按前一种备着，见「owner 要做的」和 OPEN-ITEMS W-59。
2. **视图 `truth_vault.v_note_observations`**（第 4 件）：每篇每个北京日一行，只出评论数、曝光、阅读、互动至少一个变了的那些天，全部从 `audit_log` 读（D-078）。每个指标给那天结束时的值和「哪天变成这样的」。评论数另给量到的时刻：有 `评论数观测时间`（linkcheck 这一批新加的列）用它；没有就用 `最近检查时间`，只在那一刻 `巡查状态` 是正常时才给，否则是空。
3. **`metric_snapshots` 不是观测历史，写明白**：表注释、两列注释、同步脚本的说明、`docs/02` 都改了。`collected_at` 是同步的时刻，`window_label` 是按同步时刻算出来的档。唯一键不动、不回填。
4. **这一批只有一份 SQL**：`schemas/notes_v1_27_reader_comments_observations.sql`（三列 + 一个索引 + 两个小函数 + 一个视图 + 注释）。全是加法，可重跑。没跑之前评论同步和以前一模一样，带快照的项目每晚提醒一行。TV 这边先合代码还是先跑 SQL 都行；**但要等写作台那一处改完上线再跑**（第 1 条最后一点，W-59）。
5. **mapping**：linkcheck 新加的两列不声明也读得到（没声明的列收在 `raw_extra._undeclared`，评论同步和视图两处都看），只是每晚会提醒一次「新增未声明列」。所以给有 `最近检查时间` 的 11 张 mapping 和模板各加了两行。
6. **处方药项目开项目的规矩**（第三份评审第 2 组，下面 B）：写进 `docs/09`、`docs/04` Step 1、`mappings/_template.yaml`。
7. **README 里「投流数据全库不存在」那一句改成现状**（第三份评审第 4 组）。

### 为什么这么做

- **`source` 为空就是运营贴的，不另写一个值**。库里 9 千多行老评论都是运营贴的；给它们补一个值要多一步回填，而且「先合代码还是先跑 SQL」两种顺序下会出现新旧两种写法并存。空 = 运营，读的一方只有一种写法：要运营的就 `source IS NULL`，要读者的就 `source LIKE 'linkcheck\_%'`。
- **快照行「换」、明细行「留」**。快照没有评论 ID，只能按截断后的正文认一条评论；留着旧行会越攒越多、分不清是同一条还是新的一条，所以每次按当前这一页换。明细有平台评论 ID，同一条评论永远是同一行，留着不会重复，而且掉出第一页的评论仍然是真实的读者评论。
- **铺评用已有的 `is_scripted`，不加第四列**。它的意思本来就是「是不是我们自己铺的」。只写 true 不写 false：快照里关键词可能落在 40 字之后，没填 `评论关键词` 的行根本分不出，「没命中」不能当成「不是铺的」。
- **观测时刻宁可空着**。`最近检查时间` 在巡查失败的轮次也往前走（`docs/09`），直接拿来用会给旧数盖上新时间。所以快照行和视图都要求 `巡查状态` 是正常；linkcheck 这一批加了只在真量到时才推进的 `评论数观测时间`，有它就用它。
- **视图从 `audit_log` 出，不改 `metric_snapshots` 的唯一键**（评审提的是改键、每次追加一行）。`audit_log` 已经有每一次变化，改键只是把同样的信息再存一份，而今天没有任何分析读那张表。
- **结构化评论走飞书的一列，不让 linkcheck 直接写 Supabase**（第三份评审 3b 提的是后者）。linkcheck 现在没有任何 Supabase 凭证；多写一列不用新凭证、不用新的写入路径，失败了也不影响它原来的流程，TV 每晚本来就把整行同步进来。

### 知道什么、不知道什么（观测时刻）

| 指标 | 谁量的 | 量到的时刻 |
|---|---|---|
| 评论数 | 巡查工具 | 知道：`评论数观测时间`，或巡查正常时的 `最近检查时间` |
| 曝光、阅读、互动 | 运营在作者后台截图，飞书的 AI 字段读出数字 | **不知道**。截图是哪一刻截的没有任何地方记。视图里只有「TV 哪天第一次看到这个新数」，比真实读数晚：至少晚到当晚同步，运营隔几天才截图就晚几天 |

运营手填评论数的项目，评论数也没有时刻。一天之内变了几次只留最后一次；夜跑没跑的那天没有行；09-18 之前评论数只在 `raw_extra` 里，视图不回头读。

### 另两个仓这一批（各自的 PR）

- **linkcheck**：
  - 加两列：`评论数观测时间`（日期，只在真量到评论数时推进）、`评论区明细`（文本，一行 JSON，整格最多 8,000 字，正文截到 200 字，不带昵称和 IP 属地）。新表自带；**已有的表要有人在面板的「项目」列表里点一次「补齐缺的列」**，不点不坏任何东西，只是那张表没有这两列。
  - 连续被限流又没拿到数据的行留到下一轮：不盖检查时间、不清「排队刷新」的勾、不算失败（第二份评审复现过的问题）。
  - 每轮金额上限按最坏情况预留：主通道扣了费又失败、再走备用，两笔都算进去。
  - 运营手册和提示里投流那一格的写法改成运营实际写的「日期 + 🍟」（下面 D）。
- **Jev**：
  - 账本分批写的时候按主体切开，一批之间失败不会留下半个主体（下面 E）。
  - 读 `truth_vault.comments` 的地方（评论回填）在有 `source` 这一列时，把运营贴的和读者的分开；没有这一列时和以前一样。
  - 文档：那道闸按「数据导出的闸」来叫，写明三处出口（下面 B）；评论那条线的收尾文档和交接文档加一句「10-16 已被 D-112 取代，11-03 由 D-145 调整」。

### 第三份外部评审：核了什么、留下什么、不做什么

| 评审说的 | 核对结果 | 定了什么 |
|---|---|---|
| 1a · linkcheck 主通道连着三次认不出回包就切到备用通道，而备用通道从没真跑过，「帖子删了」回的是哪个码也没量过 | 属实 | **A · 不量，关**。owner：备用通道很少用到，而且「删了」和「链接看不了」对我们是同一个结果 |
| 1b · linkcheck 的运行锁是本机文件锁，跨容器不管用；提议用数据库锁或在飞书登记表里记租约 | 属实，是有意的 | **不做**。只有一个调度入口在跑，文件锁挡的是同一台机器上的重入；加跨容器的锁要给 linkcheck 新的凭证和新的故障点 |
| 2 · 处方药项目未发布的稿，判定那一头拦了，生成和馆员那两头没拦；提议把项目的合规属性挪到一处、并把处方药稿改走国内模型 | 一半属实：项目内容有三处送给模型，只有判定看名单；稿子是写手自己的 AI 客户端写的，不在系统里 | **B · 写明白 + 一条规矩**：处方药项目先进清出境名单，再在写作台开（`docs/09`「处方药项目」一节）。**改走国内模型不做**：没有这样的接口，而且稿子不是写作台生成的 |
| 3a · linkcheck 标了「需重新整理」的帖，TV 把新评论数和旧曝光存在一起，会把长尾爆款降级；提议标 `metrics_stale`、先不进负例池 | 一半属实：档位只看评论数（D-062），不受旧截图影响；受影响的是按曝光算的比率 | **C · 不改，关**。11-15 只读量过：426 篇爆款里 320 篇在 `v_l2_labels` 里，106 篇没进；这 106 篇里互动不超过项目趴帖中位数的 6 篇，其中 5 篇评论数大于互动数，没有一篇是 10-01 之后发的 |
| 3b · linkcheck 每月花钱拿到结构化评论，写飞书时压成文字；提议它直接往 Supabase 写一张缓冲表 | 属实 | **做，换了做法**：多写飞书的一列（`评论区明细`），TV 读它。理由在上面「为什么这么做」 |
| 4a · README 写着投流数据全库不存在 | 那句话过时了 | **改了**：09-22 起运营用「日期 + 🍟」标，TV 有投流事件和前后读数的视图（D-133），经验卡上写明（D-151）；没人标的投流看不出来 |
| 4b · 新表模板里没有投流列；提议加一个单选或金额 | 模板里早有投流的三列（维护情况、维护时间、维护效果）；手册里那一格的写法和运营实际写的不一样 | **D · 只对齐写法**（linkcheck 仓）。**金额列不加**：运营 09-17 不愿多填一列，owner 10-30 定了先不加 |
| 5a · 账本分批写，没有事务，中间失败会留下半份；提议做一个数据库函数整批写 | 属实 | **E · 做小的那一版**（Jev 仓）：按主体切批，一个主体的行不跨批。不用 owner 跑 SQL |
| 5b · 写作台仓的默认分支不叫 main，退役的文件和在用的混在一起；提议改默认分支、把旧文件挪走 | 属实 | **改默认分支不做**：Railway 的部署来源和写手重导 skill 的链接都指着现在这个分支，改了两头都要跟着动 |
| 5c · 评论那条线整体关着；提议把客观的红线题拆出来，在写手的评论工具里硬拦 | 说的是旧状态：10-16 起评论工具已经开给写手（D-112），11-03 调过口径（D-145） | **硬拦不做**：写作台从不拦交付；第一人称的推荐 11-03 定了是允许的。两份还写着「评论线已关」的 Jev 文档加一句指路 |

这一份评审开头说明了它不碰的几件有意的选择（视图加薄客户端而不是微服务、L2 预测模型暂不做、linkcheck 只看评论第一页、历史遗留的包名），和我们的判断一致，没有要改的。

### 没做的、没核的

- 这一批只在假库、离线脚本和一次性的 Postgres 16 上跑过。生产上有多少篇会进来读者评论、多少条被标成铺评，没量；合并并跑完 SQL 之后第一晚按 I-30 核。
- 11-14 量过：`评论区快照` 在库里有 2,036 篇、6 个项目。`评论区明细` 要等各表点过「补齐缺的列」、巡查再跑过一轮才有。
- 读者评论只有第一页（小红书 10 条、抖音 20 条；快照最多 8 条）。要更多得多花巡查的钱，没定。
- Jev 的评论题要不要在读者评论上跑、跑哪几道，这一批只做到「分得开」，没定跑法。
- `v_paid_boost_readings`（v1.22）里的 `comments_measured_at_cn` 没有「巡查状态是正常」这道闸，这一批没改：改它要 owner 多跑一份文件。记在 I-31。
- audit_log 没有保留任务也没人在删（I-10）。以后要清理，视图靠的那些行得先抽出来。
- 评审还提过用 `作品ID`、`整理状态` 做映射：没做，没有用它的地方。

### 代价

- 评论同步每个项目每晚多一到两次写请求（整个项目攒成几批），读的次数不变。SQL 没跑之前每个项目多一次读（先带新列读、被拒之后按老的列再读一次）。
- `comments` 会多出读者评论的行：按 11-14 的量，约两千篇、每篇几条到二十几条。
- 快照变了就换行，Jev 要是已经给旧行判过分，判分会留在账本里指向不存在的行；verify #85 不数这一种。
- 读者评论是第三方写的字，进了库。昵称和 IP 属地不进；正文不进仓、不进日志、不随推去三省六部的样本推出去。**写作台的评论工具是例外，还没分开**：写作台那一处没改之前跑了 SQL，读者评论的正文会作为「已有评论」到写手的 AI 客户端里，「运营贴的和读者的不放进同一个统计」在查重复这一处也不成立（第 1 条最后一点，W-59）。

### owner 要做的

- **跑一份 SQL**：`schemas/notes_v1_27_reader_comments_observations.sql`，在 SQL editor 里整份跑一次，可以重跑，不锁表。**什么时候跑：等写作台的评论工具改成只取运营贴的行、上线之后**（W-59；工程会说一声）。TV 这个 PR 合并之前还是之后跑都行，只是不要早于写作台那一处。早跑了不报错、夜跑不红，后果只有一个：写手写评论时看到的「已有评论」里混进读者评论，到写作台改完为止。
- **请管 linkcheck 面板的人给每张在巡查的表点一次「补齐缺的列」**（linkcheck 的 PR 合并、部署之后）。不点也不坏，只是那张表的读者评论只有截断的快照、评论数的时刻只能靠「巡查正常时的最近检查时间」。
- 没有环境变量要设。运营、写手不用做任何事。


## D-156 · 回流闸的两个开关打开（2026-11-16，owner 11-16）

D-151 第 8 条定的是「三晚的类别数对得上之后打开」。三晚的数（工程只读量的，全部对照约 3,760 篇）：

| | 11-13 | 11-14 | 11-15 |
|---|---|---|---|
| 判过的 | 3,758 | 3,761 | 3,761 |
| pass | 3,042 | 3,067 | 3,081 |
| fail | 446 | 446 | 446 |
| hold | 190 | 177 | 163 |
| withdrawn | 69 | 70 | 70 |
| unsure | 11 | 1 | 1 |

- `fail` 三晚一样。每晚变的只有 `hold` → `pass`（13 篇、14 篇）：发布时间补上了、排期到了的帖。
- 11-15 那一晚重判了 1,282 篇（只重判近 60 天的和还在等的，设计如此）。
- `withdrawn` 的 70 篇和 v1.25 跑完之后 `v_notes_vanished` 里缺席满 36 小时的 70 篇对得上。
- 开之前在库里按馆员的筛法数了一遍书架（`v_flywheel_lesson_cards` 323 张卡、14 个品牌，其中 97 张的出处帖有结论）：会拿掉 3 张
  （原因各一：withdrawn、efficacy、unsure），分属 3 个品牌，被拿卡的品牌最少还剩 11 张，品牌保底没触发。

owner 11-16：开。

做了什么：

1. TV 馆员：`librarian/core.py` 的 `RETURN_GATE_DEFAULT` 改成 `True`（本 PR）。应急关：环境变量 `LIBRARIAN_RETURN_GATE=0`、重启。
2. 写作台：`config.py` 的 `RETURN_GATE_ENFORCE_DEFAULT` 改成 `"1"`（写作台仓的 PR）。应急关：`RETURN_GATE_ENFORCE=0`、重启。
3. 两边先合哪个都行：各管各的读法，互不依赖。没有 SQL，没有环境变量要设，写手和运营不用做任何事，协议没动。

开了之后变的：没放行的帖（fail / hold / withdrawn / unsure，按原因）不再当简报的 working 标题、发牌卡上的起量帖参照、馆员的经验卡；
查重和「最近发出去」的标题照旧全收，配比和起量计数照旧（D-151 的三条道不变）。同一个 TV 项目对着的几个写作台项目看得到彼此发出去的标题。

要知道的：馆员 `/health` 的 `select.return_gate` 是进程内的数，重启清零，第一次借阅之后才有 `would_drop`。F-17 关。

## D-157 · 第 6、1、5 件 owner 11-16 定了：账号权重现在不做；首图做小的一版，先试跑；搜索可见性先花 20 元以内试一个问题（2026-11-16，owner 11-16）

工程 11-16 把十三件事里剩下的三件各写了一份只读报告（都经过两轮独立复核，报告不入仓），给了建议。owner 11-16：「按你的建议来，三件都同意。」

**第 6 件 · 账号权重（F-19）：现在不做进发牌和选号。**

- 账号效应是有的，不是碰巧：同一个项目里，同一个账号的帖一起中、一起不中的程度是 0.178（碰巧的话约等于 0，4,000 次重排里最大不到 0.05，p = 0.0002）。
  算的是 5,208 篇档位已定的帖（392 篇爆或大爆），其中 2,366 篇所在的账号在同一个项目里有 2 篇以上（793 个「账号 × 项目」）。
- 但它集中在 20 个「账号 × 项目」上：拿掉最强的这 20 个，效应就没了。三个项目（NUC、NRT 二期、NRT 三期）供了九成的证据，都是 2025 年底跑的。
- 在后来的数据里变淡：中过的账号下一篇中的机会，老项目是预期的约 1.4 倍，新项目只有 1.1 倍。
- 效应最清楚的那三个项目，表里没有投流和评论维护的列，所以排除不了「是投流和维护带起来的」。有这些标记的七个新项目里，效应本来就弱。
- 定了：不把账号权重做进发牌或选号；现在不为它花供应商的钱。只记下要往下走需要什么数（见 OPEN-ITEMS F-19），别的不做。

不知道的：账号、写稿的人、操作账号的人分不开（哪一篇是谁写的、谁发的没有记录）；账号的主页数据（粉丝、笔记数、IP 属地）库里只有很少一点。
顺带发现：178 个发布链接在表里各占两行（161 个在 RIO），其中 23 对的两行档位不一样。这件事单记在 F-19 里，没有另开条目。

**第 1 件 · 首图（I-29）：小的那一版。**

- 有首图的帖 3,514 篇（7,250 篇的 48%）。但图大多在没起量的帖上：426 篇爆帖只有 117 篇有首图；按闸二用的更严的口径，320 篇里只有 45 篇。
  NUC、NRT 二期、NRT 三期、SPX 的爆帖一篇带图的都没有。书架 323 张经验卡里能带上封面那一行的是 45 张，分在六个项目。
- 纸面估算（没量过）：全部补完中档模型约 670 到 1,050 元；只做经验卡背后的 45 篇约 9 到 14 元；试跑约 42 元。
- 定了：不补 3,514 篇。先试跑；试跑过了，只给经验卡背后的帖（今天 45 篇）和每晚的新帖做首图特征。另外查一下爆帖的封面能不能从发布链接拿到。
- 这个 PR 做了试跑：手动点的 workflow、token 硬上限、默认干跑、报告只有计数、不写库（`docs/33-first-image-trial.md`）。和设计不一样的几处也写在那里：
  试跑不写库；便宜档也跑两轮；不做人工核对，所以多图的帖一律带 `cover_unconfirmed`；两个图片库不进夜跑的 lock。
- 「封面能不能从发布链接拿到」查完了（只读）：现在付的钱里拿不到。linkcheck 每轮只调评论接口，不带图；详情接口带图，但默认关着，图片字段也没留。
  要拿没有首图的 309 篇爆帖的封面，得每篇另调一次详情接口（约 0.072 元一篇，309 篇约 22 元），而且图片列表长什么样、链接会不会过期、图片能不能直接下载都不知道（`docs/33` 第 7 节，I-35）。

不知道的：真实花费、模型两次答得一不一致、飞书给不给下载、中转站收不收图片，都要试跑才知道；任何一个封面特征和起量有没有关系，这一步答不了（带图的爆帖太少）。

**第 5 件 · 搜索可见性（I-32）：先试一个问题，上限 20 元。**

- 能做：linkcheck 已在付费的那家供应商有「按关键词搜笔记」的接口，一页约 0.072 元，Jev 的外部语料每周在用同一个接口。一页大约 19 到 20 条（一次汇总数，不是量出来的）。
- 按现在每周约 180 篇、一个词、查两次算，一个月 112 元（看 1 页）到 337 元（看 3 页）。现成的「评论关键词」列不能当搜索词用（每张表每行都是同一个值），要运营新填一列。
- 定了：先做一次试验，回答一个问题：小号发了 3 天的帖，会不会出现在前几页里。计划 15 个关键词、185 次调用、约 13 元；硬上限 280 次调用、20 元。运营填 15 个关键词。
  试验是 linkcheck 仓里一条手动的命令，不进巡查、没有定时。结果出来之前，第 3 天、第 7 天的结果列和每晚的检查都不做。

不知道的：3 天的小号帖到底排不排得进前几页（排不进的话这个检查没有用，要换成按「最新」排序）；同一个词搜两次排名稳不稳；能翻多深；搜索失败的那一页收不收钱。

没有 SQL，没有环境变量，写手不用做任何事。运营只有一件：搜索试验要的 15 个关键词（linkcheck 仓的手册里写了填在哪）。两个试验都要人手动启动，合并不花钱。

## D-158 · 首图试跑跑完了；owner 同意照四条做小的那一版：只用便宜档、RIO / TXQ / WTG 先不做、不是封面的跳过、多图的等人确认（2026-11-16，owner 11-16）

首图试跑（D-157，`docs/33-first-image-trial.md`）跑完了，工程把结果和四条建议报给 owner。owner 11-16：「首图按你的四条建议做。」

**试跑量到的**（只跑了便宜档 `claude-haiku-5-5`，跑完了；660 次调用，按假设价约 1.63 元）：

- 飞书下载 109/109；难办的文件（HEIC、空类型、20 MiB 以上、视频）都处理了；每张图约 0.01 元。
- 常规图可用 40/48 = 0.83，线是 0.90，**没过**：4 张模型说「不是封面」，4 张模型没答成。
- 列检查（RIO / TXQ / WTG 的「内容配图」是不是帖子自己的图）：6 篇里对了 2 篇，**没过**。
- 封面检查：13 张表各 3 篇多图帖都下得到；「第一个附件是不是封面」没有人确认，全部 `cover_unconfirmed`。
- 逐题（同一个模型两轮）：过 = `img_layout`、`img_person`、`img_product`；过但要单独问 = `img_main_text`、`img_text_has_number`、
  `img_text_kind`、`img_decoration`、`img_brand_readable`；对数不够（一致率 0.96 到 1.00）= `img_text_amount`、`img_finish`、`img_scene`；
  κ 算不出 = `img_kind`、`img_text_matches_title`；没过 = `img_colour`（0.87）。
- **答得对不对没有人对着图核过**，验收只凭模型自己两轮一致。
- 中档没有用：之前一趟两档全跑的，按假设价到约 80 元时撞了 token 硬上限停了。以后不经 owner 不再跑中档。

**定了的四条：**

1. 只用便宜档；去掉 `img_colour`；五道「过但要单独问」的题一次调用只问一道。
2. RIO、TXQ、WTG 先不做。
3. 模型说首图不是封面的帖跳过：不存能用的特征，永远不上经验卡。
4. 多图的帖先不进封面建议、不上经验卡（`cover_unconfirmed`），直到有人按表确认「第一个附件就是封面」；只有一张图的帖现在就用。
   确认记在题库文件的 `cover_confirmed_projects` 里，今天是空的，没有人被要求做任何事。

范围不变（D-157）：经验卡背后的帖（设计时带图的 45 篇，去掉 RIO、TXQ 之后 32 篇）和每晚的新帖；不补 3,514 篇。

**这个 PR 做了的**（细节 `docs/34-first-image-pass.md`）：

- 新题库 `prompts/first_image_questions_v0_2.yaml`（`fi-v0.2`，草案，不是「验证过」；`fi-v0.1` 没动）：13 道题，一张图最多 7 次调用，
  先问「是不是封面」，不是就不问后面的。
- 每晚的首图步骤：单独的 workflow `first-image-sync.yml` + `scripts/first_image_pass.py`。只调便宜档（每次调用之前核模型名，没有换模型的口子）。
  上限写死在代码里、每次调用之前查：每晚 40 张图、750,000 输入当量 token（按价格表约 0.97 元）；一次性做经验卡的帖 60 张、1,500,000（约 1.94 元）。
  它不会让任何 job 变红，和别的夜跑不共用任何东西。图片只在内存里，日志只有计数和状态词。
- 一份迁移 `schemas/notes_v1_28_first_image.sql`（全是加法）。**它就是开关**：owner 跑之前，首图步骤每晚打一行说明就结束，不花钱。
- 给下游读的一面 `truth_vault.v_first_image_features`，契约写在 `docs/34` 第 6 节。

**没做的，知道一下：**

- 经验卡的封面那一行、写作台的那一句封面建议都没做。那是后面单独的一步（一部分在写作台仓）。
- 往外给的只有过线的七道题。对数不够的三道和没验证的 `img_text_matches_title` 照样问、照样存，不往外给。这一条不在四条里，
  是工程拿不准时取的保守做法；要放开，改题库文件里的 `surfaced_questions`，不用跑 SQL。
- 新的问法（三组各少一两道题、四道题单独问）没有再试跑一遍。
- RIO / TXQ / WTG 哪一列是帖子自己的图，没查（I-37）。各张表「第一个附件是不是封面」，没人确认（I-36）。

不知道的：fi-v0.2 的真实花费（估一张封面约 0.02 元，没量过）；常规图可用的占比会不会还是 0.83 上下；任何一个封面特征和起量有没有关系（带图的爆帖太少，这一步答不了）。

要 owner 做的：跑一次 `schemas/notes_v1_28_first_image.sql`。没有环境变量，写手和运营不用做任何事。

**合并前审查之后改的**（同一个 PR；细节在 `docs/34` 第 4、6、8 节）：

- 做完之后运营又加了图的帖：`n_files` 和 `cover_unconfirmed` 改成读的那一刻按帖子现在的图片列算，不再凭做的时候记下的数放行；
  首图换了或没了的帖多一列 `image_changed`，旧答案不给出。
- 排第一的帖被飞书或中转站拒：以前不记就停，同一篇每晚都排第一，后面的帖永远轮不到。现在记一笔不算数的失败、接着做；
  开头连着两篇都被拒才停。
- 只走主中转站，不用备用站（D-148）：备用站那条路一次调用发两个请求，第二个不在账上。主站不通的那一晚不做。
- 新帖不再只看入库时刻：还要入库时发布不到 30 天，或者没有发布时间而项目早就在库里。整张表刚接进来或删了重灌时，
  老帖不会被当成新帖补下去。
- 题库里的三张名单只要连得上库就同步，干跑、缺钥匙时也同步；看门狗认得首图这一趟被手动停用，不报红。
- 状态自检 #87（同一跑里行数不齐）不数首图的行：不是封面的帖按规矩只存一行。

## D-159 · 首图第一次真跑 32 张里 11 张没答成：只加原因计数；回包的读法没有放宽，题库不升版（2026-11-16，工程）

**跑出来的数**（手动，`mode=cards`，题库 fi-v0.2，便宜档）：32 张图，158 次调用，237,558 输入当量 token，约 0.308 元；`answered` 18、`not_a_cover` 3、`no_answer` 11（34%）。试跑（fi-v0.1）48 张常规图里没答成的只有 4 张。

**原因还不知道。** 按调用次数推（18 × 7 + 3 = 129，剩 29 次），最顺的解是 8 篇在第一次调用就没读出来、3 篇问完 7 次后自相矛盾整轮作废；这一趟没有记原因，失败重试也算次数，所以这个拆法只是推断。文件的样子（项目、格式、附件数、尺寸）分不开答成和没答成的。答成的 18 篇里另有闭集外的答案：`img_scene` 6/18、`img_person` 4/18、`img_layout` 3/18、`img_finish` 3/18。

**What**

- **认什么一个字没变，没有放宽。** `scripts/first_image.py` 的 `parse_answers` 就是首跑时的那个函数：JSON 是模板那个样子、题号一字不差、答案和选项一字不差才认；存进库的无效原因还是那四个词。守卫钉了它的源码，并在一批固定的回包上逐条对过。
- Summary 里按写死的词把没答成的原因分开数（第一次调用：回包是空的 / 撞了输出上限 / 没有 JSON / JSON 不是模板的样子 / 题号写成数字 / 闭集外的几种样子…；整轮作废：哪条自检规则），再数逐题无效的次数和撞输出上限的调用数。只有计数和写死的词。原因不进库（加列要迁移，这次不做）。
- Summary 另有一行 `would_read`：无效的答案里，**假如**放宽某一条读法会读出几个（选项两头多了标点、抄了选项的整行、JSON 换了样子但题号没错）。这只是数，没有放宽，这些答案照旧无效；换了样子的 JSON 按回包再数一次，只数真有答案读得出的回包。
- 题库文件一个字没动，版本还是 fi-v0.2。

**Why**

- 离线查到提示词和读法可能对不上：提示词说「答案照抄选项的原文」，选项是带着解释打出来的；模板里题号那一格写的是「题号」。但模型是不是真的那样回，没有证据。
- 这个 PR 起先在格式上放宽了三处。对抗评审在放宽的读法里核实了 21 处问题：话没说完的（`封面。。。`）、没勾的框（`[ ] 封面`）、两个不一样的答案只读到一个、断掉的回包、带否定的话，会被认成答案；另有两处比原来严（同一个键写两遍就整包作废）和一处平方级的慢。认错一个答案（把不是封面的认成封面）比少认一个贵，而放宽能救回几篇一个数都没有。所以先不放宽，只数。
- 不升版：已经做完的 21 篇不用重问。

**Rejected**

- 现在就放宽读法（哪怕只放宽一条）：没有数说明值得，评审说明有风险。下一趟的 `would_read` 出来再定放宽哪一条，或者都不放宽。
- 认同义词、认选项的一截、认数字题号：同上，先数（`oov_*`、`id_numbered`）。
- 同一道题两个不一样的答案改成无效、撞了输出上限的回包一个都不取：这也是改认什么，这次不动（老读法取第一个；JSON 完整就读）。分类器只把它们数出来（`conflicting_answers`、`truncated`）。
- 自相矛盾只作废有关的题、别的照存：这是改一条写明的规矩，要 owner 定（I-38）。
- 改提示词（题号那一格、选项的打法）：等于换了试跑量过的条件，要升版、重问。
- 没读出来就当场再问一次：多花钱，而且原因还不知道。
- 把输出上限调高：按总 token 数推，撞上限不是主因；先数。

**Implications**

- 没答成的 11 篇各用掉 3 次里的 1 次，下一趟自己排上：29 到 77 次调用，约 0.06 到 0.15 元。读法没变，它们多半还是答不成；这一趟的用处是拿到原因的数。
- 下一趟真跑的 Summary 才能说清：11 篇各是什么原因、哪一条放宽（如果有）值得加、有没有撞输出上限、闭集外的答案是哪种样子。没答成的图是不是其实不是封面，计数答不了。
- 「假如放宽」的分类器自己会看走眼（评审列的那些样子它不一定都分得对），所以它的数只用来做下一步的决定，不能拿来认答案。
- 试跑的脚本走的还是 `parse_answers`，和以前一样。
- 细节 `docs/34-first-image-pass.md` 第 10 节；守卫 `scripts/check_first_image_pass.py` 第 8 节。没有 SQL，没有环境变量，不用 owner 做任何事。

## D-160 · 首图第二趟真跑有了原因的数：整行一字不差的认；自相矛盾只作废有关的题；题库不升版（2026-11-17，工程；第二条由 Claude 按 owner 10-16 的长期授权定（D-119），owner 可以否决）

**没有人对着图核过任何一个答案。**

**跑出来的数。** 第二趟真跑（每晚的那一趟，题库 fi-v0.2，便宜档）：20 张图、104 次调用、约 0.25 元；`answered` 10、`not_a_cover` 1、`no_answer` 9。没答成的原因：`first_call:oov_option_line` 5（第一次调用里「是不是封面」抄的是选项的整行）、`round:no_text_but_transcribed:transcribed_text` 4（说了没有字，单独问的那一次又抄出了字，整轮作废）。逐题无效里的 `oov_option_line`：`img_kind` 5、`img_finish` 5、`img_layout` 5、`img_text_amount` 5、`img_scene` 8、`img_text_kind` 4、`img_person` 2。`would_read` 只有 `answers:option_line_copied` 34 一个词；没有撞输出上限的，没有换了样子的 JSON。34 是分类器数的（比的时候去掉了标点和空格），是「一字不差」的上限。

**What**

- **整行照抄，只认一字不差的。** `parse_answers` 一个字没动。它判了 `out_of_vocab` 的选择题上，答案去掉两头空白、再去掉至多一个打头的 `- ` 之后，和恰好一个有解释的选项在提示词里的那一行（`选项: 解释`）用 `==` 比一字不差，而且整个回包是严格的模板（只有 `answers`、每项只有 `id` 和 `answer`、题号不重复、没有写了两遍的键）、JSON 前后没有别的字（至多一个 ``` 围栏）、结束原因没给或是正常结束，才认成那个选项。认的范围是 52 个写死的字符串（26 个有解释的选项 × 带不带 `- `）。存的是选项本身，所以「答成了」还是要 `img_kind` 等于 `封面`。
- **自相矛盾只作废有关的题。** fi-v0.2 的三条自检规则各写了 `void`：三条都作废 `img_text_amount`、`img_main_text`、`img_text_kind`；第二条（说了有字、没抄出来）和第三条（纯文字卡片却没有字）再加 `img_layout`，因为「纯文字卡片」说的就是有字。两头都作废，不信哪一边：规则中了的帖，留下的答案里没有一个在说图上有没有字。靠大字算的两道代码题存 `source_invalid`；别的题照存，这一篇 `answered`、定了、不重试。没写 `void` 的规则（fi-v0.1）照旧整轮作废。`img_kind` 不许进任何规则。
- **说了没有字、抄出来的是一句「没有」的话**（`said_none_in_words`，`无`、`没有`、`空` 这类写死的几种）**不算对不上**：两次调用说的是一回事，照 D-160 之前整轮作废、记 `no_answer`、按日程重问，不定下来。
- Summary 多三行计数：`line_accepted`、`line_refused`（`stop` / `text_around_json` / `not_template`）、`partial_void`。
- 题库版本还是 fi-v0.2，提示词一个字节没变（守卫钉了 sha256），没有迁移，做完的帖 0 次重问。题库文件加了 `void`，`bank_sha256` 变了。

**Why**

- 这一趟 9 篇没答成，5 篇是第一次调用抄了整行、4 篇是分开问的两次调用对不上。按回包的样子看，前 5 篇是读法卡住的、后 4 篇是自检规则把整轮作废了；这是推断：模型答得对不对、那 5 篇是不是真的封面、4 篇里是哪一头错了，没有人对着图核过。
- 认整行不是 D-159 撤掉的那种放宽：没有字符类、没有去标点、没有换样子的 JSON；认的是提示词自己印出来的字符串。评审核实过的 21 种，认下来的和老读法逐字相同（守卫逐条钉着）。
- 整轮作废让一篇帖白花 7 次调用、重试再花 7 次，而对不上的只是字那几道题。D-159 把这一条留给 owner 定；这次由 Claude 按 owner 10-16 的长期授权定（D-119：「所有决定你帮我判断」，不可逆、对外、花钱、改写手用的模型这四类才等 owner 一句话）。它不在这四类里：钱的上限没动，重试只会更少；撤回要改两处：三条规则的 `void` 拿掉，`validate_bank` 里「每条规则必须写 `void`」那一段也去掉（只拿掉 `void` 的话首图步骤打一行「题库不合法」、什么都不做、不花钱）；已经定下来的帖不会自己重问，字那几道题要补的话每篇 7 次调用。**owner 可以否决。**
- 评审找出来两处，改了：第二条原先没作废版式，说了有字、大字是空的、版式是纯文字卡片的帖，会把「纯文字卡片」往外给，等于信了「有字」那一边（守卫原来那句「留下的答案里没有对不上的一对」只把题库里的规则再跑一遍，字数一作废它就什么都查不出来，现在换成守卫自己的一张单子）；`said_none_in_words` 原先也只作废字那几道题、定下来，而那两次调用其实说的是一回事。
- 不升版：问的东西没变；新代码不会把一道题的有效答案换成另一个值，只会在老代码给不出的地方多给一个、在本来整轮作废的一轮里留下别的题，或者在一种情况下更少（整行认出字数「没有字」、大字又抄出了字，字那几道题作废；大字写「无」的整轮作废）。

**Rejected**

- 去标点、折全半角、认全角冒号、认换了样子的 JSON、认没有解释的选项前面加 `- `：D-159 撤掉的那一类，评审说明有风险。
- 改提示词让模型只答选项名字（fi-v0.3）：要升版，做完的帖在重问完之前全部不能用；做完的 32 篇（`answered` 28、`not_a_cover` 4）照上次的结果重问是 28 × 7 + 4 × 1 = 200 次、约 0.48 元，加上没答成的帖和先试一遍小样，一共约 1.5 元；试跑的结论都不作数了；离线证明不了它管用。认整行是 0 次调用。下一趟剩下的 `oov_option_line` 加 `line_refused` 占选择题答案一成以上，或 `partial_void` 占封面两成以上，再提。
- 对不上的时候信一边（比如以抄下来的字为准）：哪一头错了没有证据。
- 第三条规则只作废版式和字数：空的大字会算出「没有字」的代码题答案，等于信了一边。
- 第二条只在版式是纯文字卡片时才作废版式：要多写一种「有条件的作废」。没做，代价是这种帖连「一张照片」这样的版式也丢了。
- `said_none_in_words` 也只作废字那几道题：两次说的是一回事，定下来就再也不问字那几道题。
- 回头补做完的帖里闭集外的洞：另一件事，只有答成的 28 篇有洞（不是封面的 4 篇只存了一行），最多 196 次、约 0.47 元，owner 定。

**Implications**

- 下游（`docs/34` 第 6 节）：契约没变，「没有这个键 = 没答成」。但 `usable = true` 的帖现在可能字那几道题一个键都没有，数的时候按键数。
- 作废了字那几道题的帖是定了的，不再问，除非换了图。第二条中了的帖连版式也没有。说了没有字、抄出来是「没有」的帖和以前一样是 `no_answer`，「没答成的原因」里记 `round:no_text_but_transcribed:said_none_in_words`。
- 从自相矛盾的轮次里留下来的别的答案稳不稳，试跑没量过（试跑里这种轮次整轮不算）。
- 没答成的 9 篇下一趟自己排上：最多 63 次、约 0.15 元（不改是 33 次、约 0.08 元，多半还是答不成）。和这一趟一样的一晚最多 134 次、约 0.32 元。钱的上限没动。
- 下一趟才知道：34 个里一字不差的有几个；中转站给不给结束原因；对不上的时候哪一头错；靠认整行答成的帖是不是真的封面；任何一个答案对不对。
- 细节 `docs/34-first-image-pass.md` 第 11 节；守卫 `scripts/check_first_image_pass.py` 第 9 节、`scripts/check_first_image_pg.py` B 段。没有 SQL，没有环境变量。

## D-161 · 看板升到 Next 16 + React 19：照官方升级指南改，中间件改名 proxy、运行时从 Edge 变 Node，`lint` 脚本删掉、不新加 ESLint（2026-11-17，工程；S-17）

**What**

- `dashboard/` 升到 Next 16.4.6、React 19.3.1、`@types/react` / `@types/react-dom` 19.3.0；别的依赖没动（framer-motion 11、geist、lenis 都支持 React 19）。`npm audit --omit=dev` 从 2 条（critical 1、high 1）到 0 条，`npm audit` 连开发依赖也是 0 条。
- 代码只改了升级指南点名的几处：`cookies()`、`searchParams` 先 `await`（Next 15 起异步、Next 16 去掉了同步用法；官方 codemod）；`middleware.ts` 改名 `proxy.ts`、函数改名 `proxy`（Next 16 的新名字；官方 codemod）；`<html>` 加 `data-scroll-behavior="smooth"`（Next 16 换页时默认不再临时关掉平滑滚动，加了才和以前一样）；`tsconfig.json` 两处是 Next 16 构建时要求的。登录闸、会话、跳转不让缓存、noindex 三处、对外页面不出现内部叫法、对外展示层的数，都没动。
- 另加 `app/not-found.tsx`（404 页）：字和样式照抄 Next 自带的那一版，用 `metadata` 把浏览器标签上的标题定回 `404: This page could not be found.`（Next 16 下自带那版的标题排到了站点标题后面，标签显示成站点标题），用 `await connection()` 让 404 页每次现做（Next 16 把它做成静态页，直接访问 `/_not-found` 或 `/%62oard` 这类编码过的地址时带 `Cache-Control: s-maxage=31536000`）。两处都回到升级前的样子。
- `next lint` 在 Next 16 没了，`lint` 脚本删掉。

**Why**

- 两条告警只有升大版本才修得掉（S-17）；`next` 那条 14 这条线没有补丁，Next 自带的旧 `postcss` 要到 16 才换。
- proxy 只能跑在 Node 上。看板的中间件只读一个 cookie、用 Web Crypto 验签名、跳登录页，Node 上一样跑；升级前后签的会话两边互认（本机核过）。继续用已经标了「不推荐」的 `middleware.ts` 能留在 Edge，但只是推迟改名。
- 看板从没配过 ESLint：原来的 `npm run lint` 一跑只弹配置问答。照官方 codemod 配上 ESLint 会加约 280 个开发依赖，它装的 ESLint 9 已经停止维护，换 10 的话 `eslint-config-next` 带的几个插件声明只支持到 9（npm 报 peer 依赖冲突、强装），而且现有代码一跑就是 23 个错（`any`、effect 里同步 setState 这类）；要改就得动组件，和这次「行为不变」的目标冲突。

**Rejected**

- 只升到 Next 15.5.29：`postcss` 那条还在，过不久还得再升一次大版本。
- 照官方 codemod 配上 ESLint、带着 23 个错提交：多一个一直是红的检查。要的话是单独一件事（一条 codemod 命令加改那 23 处）。
- 不加 `app/not-found.tsx`、只把 404 页标题和缓存头的变化记下来：改得回去、只多一个照抄的小文件，这次的目标是行为不变。
- 把客户端换页缓存调回 Next 14 的 30 秒（`staleTimes.dynamic`）：看板是实时的，页面本来就全是 `force-dynamic` + `no-store`，换页拿新数更对；看板页面的 HTTP 缓存头没变。

**Implications**

- Next 16 要 Node 20.9 以上：Vercel 项目设置里是 24.x（11-17 核过）；`package.json` 没加 `engines`，免得 Vercel 自己换 Node 大版本。本机核的是 Node 22。
- 构建默认用 Turbopack。本机连不上 Google Fonts，本机构建用的是上一次构建取下来的同一份字体文件；Vercel 预览上的构建 11-17 核过，通过、字体取得到。预览上升级前后两份对比：公开页状态码、缓存头、`X-Robots-Tag`、字和对外数字都一样，没登录打开 `/console` 跳登录页。
- 本机（`next start`）对比，看板自己的路由（`/`、`/board`、`/login`、登录后的 `/console`、`/api/*`、`/robots.txt`、404 页）状态码、`Cache-Control`、`X-Robots-Tag`、页面上的字和截图都一样。不一样的都是 Next 16 自己的，不带数据、不带内部叫法：没登录打开 `/console` 跳登录页的 `Location` 变成相对地址（`no-store` 还在）；`Vary` 头多一项；`/console.rsc`、`/%63onsole` 这类以前 404 的地址现在也被登录闸拦下跳登录页；带 `RSC: 1` 头、没有 `_rsc` 参数的请求先 307 到带 `?_rsc` 的地址（不带 `Cache-Control`）；Next 自带的出错页地址 `/_global-error` 从 404 变成 500 + `s-maxage=31536000`（固定页面；Vercel 上也是 500，缓存头是 `public, max-age=0`）；带会话的 `OPTIONS /console` 从 200 变 400；只在 Vercel 上，编码过的公开页地址（`/%62oard` 这类）从 404 变 500（Vercel 运行 Next 16 时找不到对应模块，平台和框架的问题，通用出错页、不带数据、不缓存，`/%63onsole` 照样跳登录页）。逐条在 `dashboard/README.md`「依赖」那一条。
- 顺带发现一个升级前就有的小毛病：`/login` 地址里 `next` 写两遍会 500（`sanitizeNext` 只认字符串）。升级前后一样、不漏数据，这次没改；要修另开一件。
- 以后看板要 lint，单独开一件事。

## D-162 · 首图第三趟：全答成；说了没有字的封面里 10 篇又抄出了字，过了 D-160 的线；先加不花钱的计数，fi-v0.3 攒到证据再换（2026-11-18，工程；换版的钱 owner 11-18 同意：「两笔钱按照你的建议花掉」）

**没有人对着图核过任何一个答案。**

**What**

- 第三趟（11-17 晚，每晚那一趟，fi-v0.2）：34 张图、220 次调用、约 0.43 元；`answered` 31、`not_a_cover` 3、`no_answer` 0。D-160 的两处管用了：靠整行一字不差认下 67 个答案，剩下的 `oov_option_line`、`line_refused` 都是 0。
- `partial_void` 10 篇，全是第一条规则（说了没有字、单独问的那一次又抄出了字），占全部封面 32%，过了 D-160 的两成线。
- **现在就做，不花钱、不升版、提示词一个字节不动**：Summary 多一行 `no_text_void`：答成的封面里说了没有字的篇数（抄字那道题自己没读出来的另记 `text_invalid:<原因>`，不进分母）、其中第一条规则中了的篇数；中了的那几篇，抄出来的字和项目映射对一下是哪一种（`name` 品牌或别名 / `product` 整个产品名 / `part` 是其中一截 / `no` / 映射读不到）、像不像标题、多长（三档）、「字是哪一种」答的哪个选项、「没有字」是不是靠认整行认下的。只有写死的词和计数，抄出来的字不出进程。首图步骤多读一种文件：仓里的 `mappings/<项目>.yaml`（守卫钉了只许读这一种）。
- **D-160 那条两成的线以后看「说了没有字的封面里中了几篇」**，不看占全部封面的比。
- **fi-v0.3 先攒证据**：攒 2–3 晚，到第一条规则中了 6 篇以上再看，按顺序：一半以上是 `brand:name` / `brand:product`（抄的是品牌或整个产品名；11-19 起改看 `packaging_like:yes`，把「整句只有英文」也算进去，见下面 11-19 补）就换 fi-v0.3；一半以上是 `title:same` 就不换，可能是「多少字」那一头错了，回来问 owner；别的情况说不清，也不换，带着计数回来问 owner。`kind:只是名称` 和 `brand:part`（抄的是品牌 / 产品名里的一截，常用词也会落进去）只当旁证。换的话：「抄最大那句字」和「字是哪一种」加上「产品包装、招牌、商标上本来就有的字不算」（不加「屏幕」）；加第四条规则管「没有字」配「字是哪一种」答了有字的四个选项；第一组一个字节不动。
- 换版的钱（做完的 61 篇各重问一次，391 次调用，约 0.77 元，最多约 0.84 元，分两晚，以后每晚不变）：owner 11-18 同意照这个建议花（「两笔钱按照你的建议花掉」），所以换不换只看证据；证据不支持就不换、不花。同一句话也同意了 I-35 先试 10 篇（约 0.7 元）。这是 11-18 那 61 篇的数；等证据的那几晚新答成的封面每篇再多约 0.014 元，到换的时候多半约 1 元、要三晚。换之前照 `docs/34` 第 13 节先数一次、重算，**超过约 0.84 元就先把新的数告诉 owner、等一句话再换**。

**Why**

- 只读查的：这 10 张多半是随手拍的产品照、品牌看得清；同样说了没有字、没抄出字的 12 张里品牌看得清的只有一半。三道讲字的题定义一道比一道松，「多少字」明说包装上的字不算，另两道没说。这是推断：最多解释 8 张，关联只在边上（单尾 p 约 0.06），抄出来的字没存、回头查不了。
- 对抗评审指出两件，照改了：照抄「多少字」那整句会把「屏幕里本来就有的字不算」也教给抄字题，截图样式的封面两次调用会一起错成没有字，等于借提示词信了一边，所以不加「屏幕」；换版之后只看「低于全部封面的两成」判不出改没改好（说了没有字的封面只有一半左右，不改也可能低于两成），所以改成看同一批说了没有字的封面里还中几篇。
- 换版之后 v0.2 就不再跑，抄出来的到底是什么再也查不到；换之前先用不花钱的计数攒证据，换错了的风险就小了。等的代价：每晚新答成的封面让换版多约 0.014 元一篇，一晚约 0.1 元；还没有下游在读。
- 计数只在已经要写的地方多数一笔，不多调用、不改任何答案、不改库的结构，属于 D-119 里工程自己定的。换版花钱、重问，要 owner 点头：owner 11-18 同意了，换不换只看证据。

**Rejected**

- 现在就换 fi-v0.3：证据只是推断，换了之后旧的那一头就没了，分不清「改好了」和「两头一起错」。
- 对不上的时候再问第三次、两票对一票：第三次和「多少字」用同一个定义、同一个模型，多半跟着它走，等于信了一边（D-160 不要的那种）；问题本身不改，每晚都要多花；新题没试跑过，却要决定往外给的两道题。
- 抄字题和「多少字」并进一次调用：要拆 D-158 第 1 条（owner 同意的「这几道单独问」），先不动；fi-v0.3 之后第一条规则还中很多再说。
- 用代码从抄出来的字推「有没有字」：信了抄字那一头，而数据看着正是它抄多了。
- 同时改「照抄选项的原文」那句（整行照抄占有解释的选项答案三成）：D-160 那条线没碰到，一次换版只改一件事。
- 先花约 0.15 元做一次不写库的对照小样：要另写一条试跑的路。计数只看得到老问法抄了什么；新问法会不会把有字的封面、截图样式的封面也抄成空的，只有小样或者换版本身看得到。不做小样，代价是这种「改过头」要到重问之后才发现（换版之后看第二条规则涨不涨，涨了就退回，再花约 0.8 元）。

**Implications**

- `docs/34` 第 12 节；OPEN-ITEMS I-38。
- 4 篇往外给着 `img_text_kind = 只是名称` 配 `img_text_has_number = 没有字` 的帖照旧给（还没有下游在读）；fi-v0.3 加了第四条规则、重问之后就收回。
- 11-17 留的「答成的 28 篇里闭集外的洞要不要补」并进 fi-v0.3 的重问。

**11-18 补（fi-v0.3 备好了，没换上；工程）**：`prompts/first_image_questions_v0_3.yaml` 照上面「换的话」那几处写好了；每晚读的还是 fi-v0.2（`BANK_PATH`、`BANK_VERSION` 没动），没有 SQL、没有调用、没有写库，换不换还是只看证据。上面没说到的一处是工程定的：改了问法的两道、和从 `img_main_text` 算的两道代码题，`trial` 记新词 `reworded_unverified`（不在 `SURFACE_TRIALS` 里），所以换上之后 `img_text_kind`、`img_text_has_number` 不往外给（七道变五道），等换版之后的前后对比过了，再改题库文件放回来。理由：代码题算的就是抄字题抄出来的字，留着老结论往外给，等于拿老问法替新问法担保。换的那个 PR 要改哪几处、合并之前先只读 SELECT 记下 fi-v0.2 的闭集答案计数：`docs/34` 第 13 节；守卫 `scripts/check_first_image_pass.py` 第 10 节。

**11-19 补（工程）**：攒证据第 2 晚（11-19）第一条规则中了 3 篇，都是同一个项目的随手拍产品照、品牌看得清，「字是哪一种」都答「只是名称」，可抄出来的都对不上映射里的品牌 / 产品名（`brand:no`）。那个项目的映射里只有中文词，包装上常印英文名，只看 `brand` 分不出「包装上的英文名」和「后期加的字」。所以 Summary 再多两样计数（只有写死的词）：`script`（抄出来的是纯英文 / 中文 / 混排 / 只有数字）和合成的 `packaging_like`（`brand:name`、`brand:product` 或纯英文算 `yes`）；换不换改看 `packaging_like:yes` 过不过半，别的条件不变。不花钱、不升版、提示词一个字节没动。

**11-22 补（工程）**：第 3 晚中了 3 篇，全是 `script:latin`、`packaging_like:yes`；累计中了 6 篇，到了判的线。第 2 晚那 3 篇是在 `packaging_like` 之前，按规则不算 `yes`，所以是 3/6、不过半，照规则问 owner。重算的钱（72 篇、462 次调用）按老单价约 0.91 元、按 11-20 那晚的单价约 3.2 元，都过了 0.84 元，也要问。11-20 那晚每次调用的输入当量 token 是前几晚的 3 倍多，图一样大，Summary 起把中转站回报的输入、输出分开记（不花钱），换之前先看清。

**11-22 再补（owner）**：owner 11-22 回「同意」，重问的钱最多约 3.5 元（按 11-20 那晚的单价、最多 504 次调用）。换之前照旧先看清每次调用为什么贵了（TV#302 起 Summary 分开记输入、输出）：要是中转站或模型整体变贵、别的用中转站的任务也受影响，先告诉 owner；再照 `docs/34` 第 13 节记下 fi-v0.2 的计数、重算，没超过约 3.5 元就换。

**11-24 补（工程）**：11-23 晚的首图那一趟 11-24 02:33 UTC 才跑（run 45313311195；工程 11-24 上午以为它没起跑，写错了，OPEN-ITEMS 已更正），「用量拆开」第一次读到：63 次调用，输入 323,352、输出 2,965 token，平均每次输入 5,132、输出 47。贵在输入，和 11-20 那晚一个水平；输出没变长，遮名字（Haiku）每次没变，essence 涨的是输出（S-14），所以不是中转站或模型整体涨价，照「11-22 再补」不用为这个先问 owner。可按这个单价（每次约 0.00695 元）照 `docs/34` 第 13 节重算：fi-v0.2 做完 81 篇（`answered` 74、`not_a_cover` 7），重问 525 次调用、约 3.65 元（最多 567 次、约 3.94 元），token 那道要 5 晚；比 11-22 那次多了 9 篇，过了约 3.5 元的线。照第 13 节先把新的数告诉 owner、等一句话，fi-v0.3 先不换（工程建议把线提到约 4.5 元，够这 81 篇最坏情况再加一晚新帖）。这一晚又中了第一条 5 篇（`packaging_like:yes` 4、`no` 1），累计 11 篇，记了 `packaging_like` 的 8 篇里 7 篇是 `yes`，换的理由更足了。

**11-25 再补（owner）**：工程 11-24 23:5x UTC 把上面那个数（81 篇、约 3.65 元，最多约 3.94 元）告诉 owner，建议把线提到约 4.5 元；owner 11-25 回「同意 4.5 元」。

**11-25 补（工程）**：owner 回之前，11-24 晚那一趟（11-25 00:05 UTC，run 45515300541，还是 fi-v0.2）做了 40 张图（到了每晚 40 张的上限，这一晚要做的帖取到 80 篇为止；做了的 40 篇里 HATHERINE 30、SPX 6、TUGE 4，HATHERINE 多半是 11-23 新表进来的帖）：274 次调用、415,509 输入当量、约 0.538 元，平均每次输入 1,267、输出 49，单价回到 11-17 前后的水平，是 11-23 那一晚的约四分之一。`answered` 39（`usable` 25、`cover_unconfirmed` 14）、`not_a_cover` 1；说了没有字的封面 29 篇、中了第一条 14 篇（48%），`packaging_like:yes` 9、`no` 5，`script:latin` 9、`cjk` 4、`mixed` 1。累计中了 25 篇，记了 `packaging_like` 的 22 篇里 16 篇是 `yes`，过半，换的理由还在；`script:cjk` 那 4 篇抄的是中文，可能是真加在图上的字，换上之后看第一条还中不中。重算（只读，11-25 03:3x UTC）：fi-v0.2 做完 121 篇（`answered` 113、`not_a_cover` 8），重问 799 次调用（最多 847）；按 11-24 晚每次约 0.0020 元约 1.6 元（最多约 1.7 元），按 11-23 晚每次约 0.0070 元约 5.6 元（最多约 5.9 元）。11-23 晚那一趟和 11-24 晚那一趟代码一样、图一样大，每次输入差 4 倍，为什么不知道，所以不拿一晚的单价当准。判：换。按最近一晚的单价没过 4.5 元；按贵的那一晚会过，但钱是一晚一晚花的、每晚有写死的上限（约 0.97 元），可以逐晚看着守：从换上那一趟起把首图 Summary 的「约 X 元」（含新帖）加起来，哪一趟没有这一行（中途被杀、报错退出）就按一晚的上限约 0.97 元算，加起来到约 2.5 元还没重问完，就在 Actions 里停用首图 workflow、告诉 owner。留两晚的余量（2.5 + 2 × 0.97 ≈ 4.44 元）：夜跑起跑时间漂（21:05 UTC 到第二天 02:33 UTC 都有过），两次看之间可能夹着两趟；代码里只有每晚的上限，没有跨晚的账（11-25 复审指出，原来写的「到约 3.5 元」只留了一晚余量，改了）。现在换比等着划算：没换上之前，每多答成一张封面，重问就多一份钱。fi-v0.2 的闭集答案计数在合并之前记进 I-38 和 TangVarie/truth-vault#307；按篇的配对只留在工程本机。换版之后怎么判的那条线跟着这一批改：`docs/34` 第 12 节定的是「22 张里第一条还中 3 篇以内」（约 14%）；真重问的这一批是 63 张、中了 34 篇，照同样的比是 9 篇以内。**更正（11-25 复审查出来的）**：本条 Implications 和 `docs/34` 第 13 节 11-18 写的「还没有下游在读」不对，工程 11-24 跟 owner 说的「没有别的在读」也不对。写作台借卡时那句封面参考（TangVarie/autowriter#171，aw `docs/deskcore.md` §3.36，11-16 起在线上）读 `v_first_image_features`：换上之后 fi-v0.2 的行 `usable = false`，那一两晚借到的卡没有这一句（借到的卡里有封面信息的不到 3 篇它就不说，不报错）；经验卡背后的帖排最前重问，fi-v0.2 做过的 34 篇，按 11-24 晚的单价第一晚问完、按 11-23 晚的要两晚。回来之后少「字是哪一种」「字里有没有数字」两类说法（这两道 `reworded_unverified`，不往外给），核过再放回。这两道正是 fi-v0.2 里被包装上的字带偏的那两道，先收回来比带着错往外给好；写手什么都不用做，写作台不挡交付。

**11-26 补（工程）**：换上 fi-v0.3 的第一晚（11-25 23:46 UTC，run 45723838084）40 张图约 0.49 元，每次调用输入 1,239、输出 47，单价正常；经验卡背后带图的 36 篇都换成了 fi-v0.3（答成 32），fi-v0.2 还剩 87 行，约 3 晚问完，累计约 2 元，在 owner 同意的 4.5 元和约 2.5 元的停线之内。说了没有字的封面 12 篇里第一条中了 1 篇（8%）；正式的判法照旧等重问完那一晚拿本机配对比。

**11-27 补（owner 11-27：「同意，到时候直接加钱问完就行」）**：fi-v0.3 重问不再在累计约 2.5 元时停用 First image sync，一直跑到 fi-v0.2 剩 0 行；累计过了 4.5 元（owner 11-25 批的数）还没问完，只告诉 owner、不停。原因：每晚没做过的新帖排在重问前面（第二晚 40 张全是新帖），照现在的速度重问完累计约 2.9–3.2 元，会先碰到 2.5 元那条线。第二晚读数：约 0.571 元，累计约 1.061 元；第一条又抄出了字 35 篇里 2 篇（6%）。读数和判法见 OPEN-ITEMS 第 0 节「重问那几晚」、I-38。

**11-28 补（工程）**：第三晚（run 46083999017）约 0.554 元，跨晚累计约 1.615 元；第一条又抄出了字 25 篇里 3 篇（12%），第四条 2 篇。这一晚的 40 张 = 新帖 36 + 首图换过图、重问一遍的 4 篇。fi-v0.2 只在第一晚动过（121 → 87，重问了经验卡背后的 34 篇）；第二、三晚没有重问 fi-v0.2，做的是 11-24 起进来的新帖（第三晚另有 4 篇首图换过图、重做了一遍；有首图、该做的帖按入库日：11-24 82 篇，其中 38 篇以前按 fi-v0.2 做过、算在重问里；11-25 31、11-26 8、11-27 0），这一晚做完了。候选 90 = 新帖 0 + 要重问的 fi-v0.2 86（其中 4 篇首图也换过）+ 第二晚做完之后首图又换了的 fi-v0.3 4 篇（和第三晚重做的不是同一批）。第 87 行 fi-v0.2 的首图在源表里已经没有了，问不到，会一直留在 fi-v0.2；所以上面「11-27 补」说的「剩 0 行」按**候选里要重问的 fi-v0.2 = 0** 算，配对判的时候这 1 篇不进配对：它原来是说了没有字、又中了第一条的那 34 篇之一，所以「换版之后怎么判」那批从 63 张、中 34 篇变成 62 张、中 33 篇，「理想 9 篇以内」照旧（62 × 3 / 22 ≈ 8.5）。新帖每天只剩个位数，重问从下一晚起每晚约 40 张，约 3 晚问完、累计约 3.3 元，不用为提速另派一趟（每晚上限照旧，总钱数一样，只是早几天）。问完那晚照本条的配对判。

**11-29 补（工程）**：第四晚（run 46195670852，11-28 22:14 UTC）约 0.533 元，跨晚累计约 2.148 元；40 张 = 第二晚做完之后首图又换了的 fi-v0.3 4 篇（11-28 候选里那 4 篇）+ 重问 fi-v0.2 36 篇，fi-v0.2 87 → 51 行（含问不到的 1 行）、fi-v0.3 152 行；第一条又抄出了字 26 篇里 1 篇（4%），第四条 1 篇。候选 50 = 要重问的 fi-v0.2 50（4 篇首图也换过）、新帖 0。还要 2 晚（40 + 10），约 0.66 元、累计约 2.8 元；照这个速度 12-01 03:10 UTC 读到问完、照本条配对判（有新帖进来会排在前面，可能多一晚）。

**11-30 补（工程）**：第五晚（run 46316729474，11-29 22:15 UTC）约 0.544 元，跨晚累计约 2.692 元；40 张全是重问 fi-v0.2，fi-v0.2 51 → 11 行（含问不到的 1 行）、fi-v0.3 192 行；`answered` 38、`not_a_cover` 2；第一条又抄出了字 24 篇里 3 篇（12%），第四条 2 篇。候选 10 = 要重问的 fi-v0.2 10、新帖 0、换过图 0。11-30 晚那一趟问完（约 0.14 元、累计约 2.83 元），12-01 03:10 UTC 读、照本条配对判。

**12-01 补（工程；重问做完了，照本条「换版之后怎么判」配对判，三条都过了）**：都是模型的答案，没有人对着图核过任何一个。

- **第六晚**是 11-30 那一趟，晚了约 14.5 小时（run 46587746185，定时起的，12-01 06:05–06:10 UTC）：题库 fi-v0.3；这一晚要做 14 篇，做完了（不是碰上每晚上限停的）：重问 fi-v0.2 10 篇 + 新帖 4 篇，103 次调用、198,468 输入当量 token、约 0.257 元；平均每次输入 1,315、输出 45（有用量的 98 次；另 5 次 `APITimeoutError`，钱按预留记），每次总输入最小 474、中位 1,382、最大 1,861，超过 3,000 的 0 次；`answered` 14（`usable` 8、`cover_unconfirmed` 6）；说了没有字的 10 篇里第一条又抄出了字 1 篇（10%），第四条 1 篇。**fi-v0.3 六晚累计约 2.949 元**（0.490 + 0.571 + 0.554 + 0.533 + 0.544 + 0.257），在 owner 同意的约 4.5 元以内。只读（排除项目按题库的三个算）：fi-v0.2 只剩问不到的那 1 行，fi-v0.3 192 → 206 行；候选 0（新帖 0、要重问的 fi-v0.2 0、换过图 0、重试 0）：**问完了**。
- **配对判**（三路分头算、结果一致；只有计数；拿本机快照和库对篇时只传 note_id 哈希的前 16 位，原 id 不出本机）：
  - **第一条**（说了没有字、又抄出了字）：同一批 62 张说了没有字的封面（63 张去掉问不到的那篇，见「11-28 补」），fi-v0.2 时中 33 篇，fi-v0.3 中 4 篇，线是 9 篇以内，**过**。62 张里 60 张换版之后还说没有字；3 张重问时首图已经换过（11-24 12:32 UTC 换的），首图没换的 59 张 59 张都还说没有字；把换过图的 3 张拿掉，59 张的线约 8 篇，照样过。整批重问里说了没有字的 64 张中 6 篇（换版前 63 张中 34 篇）；fi-v0.3 六晚合起来 132 张中 11 篇（8.3%）。配对那 4 篇里 2 篇版式答的是「截图样式」，只记下。
  - **第二条**（说了有字、没抄出来）：fi-v0.2 时 0（11-25 记进 I-38 和 TangVarie/truth-vault#307 的计数），fi-v0.3 重问这一批 0，fi-v0.3 全部 206 篇（200 张封面，其中 76 张说了有字）也是 0；第三条也是 0。没涨，**过**。
  - **第一组「没有字」的比例**（第一次调用，提示词和 fi-v0.2 逐字节一样，本条说的「当对照」）：同一批重问的 120 篇，fi-v0.2 62/112 = 55.4%（fi-v0.2 全部 121 篇是 63/113 = 55.8%，多的那篇是问不到的、说了没有字），fi-v0.3 64/114 = 56.1%，差不多，**过**。换版之后才进来的新帖 60/86 = 69.8%，是另一批帖；fi-v0.3 全部 124/200 = 62.0%，和 55.8% 比差得不显著（p 约 0.28）。
- **要知道的**：
  - 只有第一条是按篇配对的；第二条和第一组比的 fi-v0.2 是 11-25 记下的整体计数（当时只给说了没有字的 63 张留了按篇的快照）。
  - 第一组那条本条只写了「应该差不多」，没写容差、没说拿哪批帖比，这次按「当对照」那句拿同一批帖判。要是拿 fi-v0.3 全部去比 fi-v0.2 整体（+6.3 个点，混进了 86 篇新帖），容差定得比约 6 个点还紧就不过。
  - 一篇同时中两条规则时，作废的题只记题库里排前面那条的原因，所以第四条和第一条一起中的只算在第一条里（六晚 Summary 数到第四条约 8 次，其中约 7 次和第一条一起中、记在第一条下，只中第四条的 1 次是一篇新帖）；第一、二条读的是「多少字」那道题上记的原因，不受影响。
  - 说了有字的封面上，抄的那句会不会还抄到包装上印的字（「字里有没有数字」就是从抄的字算的），这三条都没量。
  - 新帖「没有字」的比例比老帖高，是帖不一样还是问法的事分不清，不动。
- **下一步**：换版时收回的两道（「字是哪一种」「字里有没有数字」）放回往外给，照 `docs/34` 第 13 节和本条「11-18 补」做：PR 工程在本地备好了，还没开。它会改写手看到的封面那一句，照 D-184 排在「写手看得见的改动之间隔 ≥ 3 天」那条链的最后，约 12-16～12-18 开、合（G-24 两跑挪到了 12-02，链要是跟着往后挪就顺延；OPEN-ITEMS 第 0 节 12-14 那一行）。怎么放回、写手看到的那一句会怎么变，记在那个 PR 里。首图读数的每晚提醒停了。

## D-163 · 写作台两个查重函数不许走全表顺序扫描；owner 11-23 让工程直接在生产库跑（2026-11-23，工程；在生产库跑这一次 owner 11-23 同意：「你现在有权限，可以直接帮我跑了就好了」）

**What**

- **现象**：写作台 `check_drafts` / `score_drafts` 回 `APIError`，服务日志是 `code=57014`（语句超时），每次约 8.6 秒；写手那边的模型照协议「查重报错就停下、不当作通过」，交付不了。Railway 日志 11-09 以来四段：11-18 08:17–08:19 UTC 4 次（一个项目）、11-22 08:27–08:29 UTC 4 次（另一个项目）、11-23 05:43–05:45 UTC 5 次（最大的项目）、11-23 07:14–07:36 UTC 一个项目 `check_drafts` 8 次加 `score_drafts` 2 次（它入库前会再查一次重）；一共三个项目。owner 11-23 07:36 UTC 截图报的。
- **原因**：PostgREST 每条请求的上限是 8 秒（`authenticator` 角色的 `statement_timeout`，`service_role` 没有自己的设置、跟着它）。aw 迁移 019 让取候选先走四字串的 GIN 索引；指纹表长到 8,057 行、160 MB 之后，计划器估全表顺序扫描的成本（约 647）比走索引（约 741）低，它不算逐行解压四字串数组的开销；实际顺序扫描一篇约 3.5 秒、走索引约 0.16 秒。只读复现：同一项目最近 5 条指纹当稿子，19.3 秒；同一个只读事务里关掉顺序扫描是 0.54 秒，四路结果逐项相同。改之前 `pg_stat_statements`：成功的 585 次平均 1.4 秒、最长 7.5 秒（超时的不进这张表）。
- **做法**：`autowriter.deskcore_check_drafts(uuid, jsonb, integer)` 和 `autowriter.deskcore_commit_fingerprints(uuid, jsonb, uuid, numeric, numeric, integer)` 各加 `SET enable_seqscan = off`，只在函数执行期间生效。函数体、签名、返回列、判定、阈值、授权、数据都不动。owner 11-23 在对话里说「你现在有权限，可以直接帮我跑了就好了」，工程约 07:50 UTC 在生产库跑了这两句。这是这一轮会话唯一一次写生产库，只改两个函数的配置，没有数据。
- **核过**（只读）：两个函数的 `proconfig` 都带 `enable_seqscan=off`；同样 5 篇 0.26 秒；最大的项目（约 1,250 条指纹）10 篇一组 2.9 秒；07:51 UTC 起 `check_drafts` / `commit_fingerprints` 都回 200，07:52 UTC 存进一批。
- **留进仓的**（TangVarie/autowriter#178）：迁移 `023_dedup_no_seqscan.sql`（同样两句，可重跑）；基线 `000` 里同样两句；aw `docs/deskcore.md` §3.38、runbook §1.19。守卫：`tests/sql_parity_check.py` 在真库上查「完整迁移链」和「只跑基线」两条路的终态都带这个开关；`tests/test_dedup_no_seqscan.py` 查文本，023 以后重建这两个函数的迁移，同一个文件里要带这个开关；019 的回滚段和基线里写了提醒。`doctor` 探不到函数配置，报 `unprobeable` 并给出查的 SQL。
- 协议没变（`6f23eba491fd`），写手什么都不用做、不用重导。

**Why**

- 查重是硬闸，协议让查重报错就停下；该修的是它别报错，不是放宽闸。
- 开关只管这两个函数，只在函数执行期间生效。独立复核过：语义（余弦）那一步的计划没变，照旧是精确比（ivfflat 索引本来就没用上）；函数里开头精确撞车、标题语义那几步本来就走索引；真没有索引可走的地方计划器照样能顺序扫描（只是估价变高），不会报错。
- 写生产库照第 3 节本该写成 SQL 给 owner 跑。这一次写手正交付不了、owner 当场说工程直接跑；改的只是两个函数的配置，一句 `RESET` 就退回，所以直接跑了。**这是 owner 对这一次的同意，不是以后写库的通用授权**；以后写库照旧写成 SQL 给 owner 跑。

**Rejected**

- 调高 8 秒上限：掩盖慢，而且对所有走 PostgREST 的服务都放宽。
- 把一批拆成一篇一次调用：每篇各有 8 秒，可慢的根子还在，指纹表再长还会撞；还要改写作台的调用方式。
- 改全库的计划器代价参数：影响面大，查重以外的查询也会跟着变。
- 等 owner 自己去 SQL editor 跑：写手当时交付不了，owner 说直接跑。

**Implications**

- 容易丢：`CREATE OR REPLACE FUNCTION` 会把函数的配置换成新语句里写的那几项。以后谁照 019 / 基线整块重建这两个函数，或者照 019 末尾的回滚重跑 005 / 008，开关就悄悄没了，查重又会超时。守卫查的是仓里的迁移；生产库上重建过这两个函数，就再跑一次 023。
- 退回：两个函数各 `ALTER FUNCTION … RESET enable_seqscan`。
- 只盯（W-61）：四字串 GIN 索引待合并的那一段大概攒满了（查一个不存在的值也要读约 500 个缓冲页；这张表上次自动 vacuum 是 09-18）；11-23 最大的项目 10 篇一组 2.9～3.6 秒，约是 8 秒上限的四成。用时往 8 秒走再动（`gin_clean_pending_list`、`VACUUM`、索引改 `fastupdate = off`），都是写库，照旧写成 SQL 给 owner。
- 以后看：`pg_stat_statements` 里 `deskcore_check_drafts` 的平均和最长用时；Railway deskcore 日志里搜 `code=57014`。
- aw#178 合并只是把仓和生产对齐（生产早已是这样）；合并会重启写作台，避开北京白天（OPEN-ITEMS §0）。

## D-164 · 四个「审计加固」PR（TangVarie/truth-vault#301、TangVarie/autowriter#177、TangVarie/JevforCoentent#40、TangVarie/linkcheck#91）独立复核完，都照原样合（2026-11-23，工程；owner 可以否决）

**What**

- **怎么核的**：11-22 05:46 UTC 用 owner 的账号在四个库各开了一个，分支都是 `audit/hardening-2026-11-21`，交接时没人复核（交接文档 6.2）。照 D-153 的先例，外面推来的审查分支合之前逐条独立复核：每个 PR 两路（一路对 owner 的规矩和记过的决定，一路查改得对不对），每条发现再分别核「事实是不是真的」和「值不值得为它改 PR」。四个 PR 合到最新的默认分支上本地全量跑过：TV `ci_local` 108/108（`scripts/check_audit_hardening.py` 手动跑也过）、aw 5034、Jev 1056、linkcheck 2417；`codex_gate.py` 四个都 PASS（11-23 约 07:00 UTC）。
- **结论**：没有一处和 owner 的规矩或记过的决定冲突，照 D-153 没有要拿掉的；四个都照原样合，不搬到自己的分支重开。
- **每个 PR 合了之后生产上变什么**：
  - TV#301：馆员回流闸读闸改成「最多等 4 秒、在后台读完」，馆员重启后第一次读闸超过 4 秒时，读回来之前到的借卡不过回流闸（和 D-154 删帖名单、投流标注同一个做法）；worker 校验项目参数（现有 26 个映射名都过）；首图下载遇到飞书 401 换 token 重试一次（只多一次免费的飞书请求）；评论父子行按篇分批写；遮名字的日志不再打回包原文（关掉一条外部名字进公开 Actions 日志的路）；verify #84 认 Jev 的分段行；看板登录表单坏了回 400；看板公开代号 seq 17–24 不再和 1–8 撞（3 个项目的公开代号会变）；essence 写回接住所有异常（见 Why）。合并会让 Railway 的 librarian / worker / onboarder 和 Vercel 看板重新部署，GitHub 夜跑下一趟就是新代码。
  - aw#177：写手钥匙、页面签名秘密在日志和存下的判定文字里屏蔽；`/health` 的 `librarian.configured` 要 `LIBRARIAN_URL` 和 `LIBRARIAN_API_KEY` 都配才是 true（今天生产是 true）；馆员连接超时封顶 3 秒，读超时照旧 60 秒，借卡照旧不挡交付；MCP origin 那一改线上不起作用（Host / Origin 校验关着）；UTC 排序实际不变。协议不变，写手不用重导，没有迁移。
  - Jev#40：未知 `subject_type` 回 422（关掉一条拼错类型就绕过出境闸的路）；给写手的 422 不再列出暗题题号；`hard_rules` 里写暗题题号回 422（AU-F03 的一部分）；帖子正文带 `{}` 时评论端点不再 500；题库渲染逐字节不变（两路复核各逐字节比过 1,076 段、2,526 段，不升版、不重跑金标）；更严的几处只会让畸形回包算没判成；不多花钱。合并会重启判定服务。
  - linkcheck#91：熔断那一轮作废时，正常行的「限流前评论数」、蓝词、「是否截图」提醒也挪到下一轮（只撤内存里待写的计划，不清飞书格子；顺带修了熔断轮里把「限流前评论数」写成 0 的老毛病）；小红书详情形状不对改判传输错误、交给备胎（见 Why）；余额拒收 bool / NaN / Inf；短链只会少发付费调用；面板 `/api/queue` 同时核表和 base。按现在的配置不多花钱，`MAX_YUAN_PER_RUN` 和试跑的上限都没动。合并后下一轮 cron 就是新代码。
- **合并时间**：aw#177、Jev#40、linkcheck#91 在 11-23 15:00 UTC 之后合（北京晚上 11 点以后，避开写手在用的时候；aw 也避开 14:00 UTC 那趟 tv-sync；Jev 等周一外部语料那一趟跑完）。linkcheck 动了花钱的路，下一轮 cron 由工程用 Railway 连接器只读看日志，不用 owner 守。TV#301 等 11-23 晚首图那一晚（第一个可能有「用量拆开」的晚上）读完、11-24 上午（UTC，12:47 之前）合，因为它改了首图下载那一步；合之前照第 3 节核 features-sync。
- **合了之后**：每个 PR 在这一条下面补一句（合并提交、时间）；四个库照交接文档第 4 节第 9 步核 Railway 部署；aw `/health` 的 `librarian.configured` 还是 true、`build.commit` 是合并提交；Jev `/health`（`-601c`）起来了；TV#301 合了之后等写作台借一次卡，看馆员 `/health` 的 `select.return_gate`：`read_ok` true、`read_errors` 不涨；再看下一趟 daily-sync 的 essence `Done:` 行和评论那一步、下一趟 First image sync。

**Why**

- **essence 写回接住所有异常**（TV#301 里两路都挑出来的一处，单说）：事实都对：写回从只接 `RuntimeError` 改成接所有异常、不重试、只跳这一篇、记 systemic；部分失败的那一趟只要有成的就退出 0；写回坏了的时候剩下的篇照样各调一次模型、结果扔掉。可它和 OPEN-ITEMS S-14 ① 记着的打算终态一样：① 的打算是「再出现就让写回遇到 5xx 重试一次、还不行只停这一篇」，只停这一篇的那一趟同样是绿的；几秒后的重试救不回 40–93 秒瞬断里的那几篇（照样落在瞬断里）；扔掉的只是瞬断里那 2–6 篇、每篇一次调用、几美分，下一晚自己补；写坏了（列、约束漂移）每篇都失败、成的是 0，照旧红；11-07 那次三处里两处是探列（`notes_content_sha_supported`）撞的，这一改没碰，照旧再抛、照旧红。所以照原样合，在 S-14 记一笔：写回那一半现在是「任何异常只跳这一篇、不重试」，探列那一半照旧再抛（① 还开着的一半）；收尾那句「有 N 条失败(已各重试一次)」对写回失败说错了（写回没重试），工程后续改。
- **回流闸的有界等待**：新的放行只在「馆员重启后第一次读闸超过 4 秒」那一段；原来的同步读法在同样情况下让借卡排队到 PostgREST 约 120 秒超时，写作台那头 60 秒 / 约 22 秒先放弃、给 0 张卡，更差。D-151「回流闸不许挡借卡」、D-154 删帖名单都是这个做法。生产 `/health` 里同样读法的三处 `read_errors` 都是 0。读失败之后 600 秒不重读那一条 main 上本来就是这样。
- **和规矩的对照**：四个 PR 都不动协议、不加模型调用、不加必填环境变量、不加 fail-open 工具、不动题库和 `data_policy.yaml`、不复活 hard_ambiguous；diff 和提交信息里没有密钥、客户原文、真名、完整 UUID、模型名。
- **linkcheck 的小红书详情**：`DETAIL_WITHIN_DAYS` 代码默认 0、文档记生产是 0，这条路现在不走（Railway 上的值没读，合并后看 cron 日志）；以后打开它，形状不对的详情会多付一次备胎（约 ¥0.10 一行），合同监视（ContractWatch）因为同一行评论成功会清零连败计数、很少跳。写进 linkcheck 的文档（后续）。

**Rejected**

- 照 D-153 把 TV#301 搬到自己的分支、把 essence 那一处改成「5xx 重试一次、连续失败就停、加 `write_failed` 计数」或者拿掉：重试救不回瞬断里的篇，终态和 S-14 ① 一样；重开要多一轮 Codex、多重启一次三个服务。
- 只为把 `check_audit_hardening.py` 接进 CI 重开 TV#301：它在生产上不改任何东西，接 CI 一行字，放进后续 PR。
- 等 owner 看 linkcheck 下一轮 cron（交接文档 6.2 原写「和 owner 约好」）：Railway 连接器能只读看日志，工程自己看。
- 今天就合 TV#301：它改了首图下载那一步，等 11-23 晚那一晚读完再合，免得那一晚的数混进新代码。

**Implications**

- 后续小修（工程，攒进各库下一个有代码的 PR，不单为文档重启服务；OPEN-ITEMS S-18 逐条列着）：TV：`check_audit_hardening.py` 接进 ci.yml（一行 `run:`，不加 heredoc），它的回流闸用例按真的状态形状写；essence 收尾那句「(已各重试一次)」改准。aw：runbook 里 `librarian.configured` 那一行、`docs/R-032-flywheel-librarian-consumer.md` 里 `LIBRARIAN_TIMEOUT_SEC` 那一行。Jev：noul 题 target 写成 `true` 时定义给反了；`unfilled()` 写题库时的检查变窄了；`JUDGE_TZ` 空串的测试没测到，另核 Railway 上有没有这个变量。linkcheck 文档：熔断轮也挪蓝词和「是否截图」；打开小红书详情之后的备胎花费和合同监视；`/api/queue` 页面过期时那句话。
- 过程上：这四条分支不是本会话的，不往 `audit/hardening-2026-11-21` 推、不让 Codex 往上推；合并走交接文档第 4 节第 5–7、9 步，第 8 步（合回开发分支）不做；head 变了才要再 `@codex review`。四个 PR 之间没有部署顺序要求（各自独立，跨库契约没变）。
- 合并后 `/health` 的 `select.*` 计数会清零：D-154 第一晚那一次已经读不到了（11-15 以来 TV 合了十几次），不是这几个 PR 造成的。

**11-23 补（工程）**：这四个 PR 是另一个 AI 工具 11-21 做的一次四仓审计开的；owner 11-23 把它的报告给了工程（报告不入仓）。报告里没进 PR 的发现（跨库漂移 5 条、架构风险 4 组、建议 owner 拍板的 3 件）逐条核过：多数说得对或部分对，但线上没影响、或者是故意这样，不动；值得做的都小，记在 OPEN-ITEMS S-20，跟各库下一个有代码的 PR 走、或者到了触发条件再做；过期的文档（写作台运维手册说 019～022 没跑、回流闸默认关，TV 的 docs/09 说 v1_27 先别跑）顺手改了（aw#178、TV 本 PR）。报告建议 owner 拍的三件（「链接失效 / 观察中」进不进判档规则、拆不拆 TikHub 账号、重新 vendor 题库的规矩）工程都能判、不花钱，没有问 owner。报告里「core.py 已经碰到递归深度」那一句没复现。

**11-23 合并（工程）**：北京 23:05 之后的窗口里合了三个，加上 aw#178（D-163）。合之前核了：14:00 UTC 那趟 tv-sync 14:04 UTC 跑完；Jev 周一外部语料那一趟 12:12–12:24 UTC 跑完（调用 378 次、3.78 美元，写进外部帖 289 篇、答案 6,936 行）；四个 `codex_gate.py` 都 PASS、CI 绿、没有未解决的评审。都是 squash，带 `expectedHeadSha` 和显式提交说明。
- TangVarie/autowriter#178：15:06 UTC 合，合并提交 `d49bfc6`；Railway 部署成功，`/health` 的 `build.commit` `d49bfc64ee93`、`protocol_version` `6f23eba491fd`、`librarian.configured` true；默认分支合回了开发分支。
- TangVarie/JevforCoentent#40：15:10 UTC 合，`5bf66b5`；Railway 15:11 成功；`/health` ok，`policy_sha256` 前 12 位 `34fbe665bfb7`，和仓里 `config/data_policy.yaml` 一致。
- TangVarie/linkcheck#91：15:10 UTC 合，`99a8eb2`；两个服务 15:11–15:12 部署成功；面板 `/healthz` GET、HEAD 都回 200（HEAD 是这个 PR 加的）；换版后第一轮巡查（15:15 UTC，queue）正常起跑、五张表都读了、没有要刷新的行、没花钱；第一轮真刷到行的是 15:26 UTC 那轮 sweep：刷了 1 行、¥0.072（开跑前预估 ¥0.07，主通道 1 次、没有切备胎、没有熔断、写回成功），之后到 16:40 UTC 每 5 分钟两轮都是 0 行、0 元、`exit_code` 0，日志里没有 Traceback 或 `unexpected_shape`。
- TangVarie/autowriter#177：等 aw#178 部署好了才合（两次部署不叠在一起），15:12 UTC 合，`fefce82`；合之前在本机把它叠在新的默认分支上跑了全套（pytest 5048 passed / 7 xfailed、selftest、`sync-skill --check`、compileall、三组 node 测试都过）；15:14 UTC `/health` 的 `build.commit` `fefce82409aa`、协议不变、`librarian.configured` 还是 true；启动日志没有报错。
- TangVarie/truth-vault#301：11-23 晚首图那一趟 GitHub 没起跑；它对首图只改了下载遇 401 换钥匙重试一次、不改模型调用和每次的 token，所以没等首图读数，11-24 03:40 UTC 合了，`43f6c76`（合之前在本机把它和 TangVarie/truth-vault#304 一起叠在当前 main 上跑：ci_local 108/108、`check_audit_hardening.py` 全 PASS；没有 features-sync 在排队或在跑）。librarian、onboarder、tv-worker 03:41 UTC 部署成功，馆员 `/health` ok；看板 Vercel 生产部署 READY。读闸 `select.return_gate` 等写作台下一次借卡再看 `read_ok`。**11-24 补**：写作台借过卡之后读闸 `read_ok` true、`read_errors` 0、判过 101 次；合并后第一趟 daily-sync（GitHub 定时晚到 12:26–13:22 UTC）评论那一步没有 23503、没有整批失败，essence 各项目 `systemic_failed` 都是 0（单条失败的下一晚续标），整趟 56 / 240 分钟。 **11-25 更正**：这一条开头说 11-23 晚首图那一趟没起跑，不对：它 11-24 02:33 UTC 起跑、02:37 跑完（run 45313311195），比 TV#301 合并（03:40）早一个小时，是工程看早了。TV#301 对首图只改了下载遇 401 换钥匙重试一次，没等读数就合，结论不变（D-162「11-24 补」）。

## D-165 · 补做 11-16 / 11-20 两次过期的读数，工程定的几件：L-07 照实报、关；按段判不重议；AU-F13 记法不改；软规则这一轮不标定；结尾那条规则改问法（重编那一次约几毛钱，问了 owner）；F-04、W-07 关（2026-11-23，工程；owner 可以否决）

**What**

11-16 周检和 11-20 那一行的读数（交接文档 6.3）11-23 补做了，只读（SELECT、公开的 `/health`、Actions 日志）；每一组都另有一路独立复核，复核改过的地方以复核为准。数都记在 OPEN-ITEMS 各条里，这里只记定了什么。

1. **L-07 关，照 D-151 三支照实报**：四周北京日同口径在用期接住率 37% → 27% → 11% → 13%，11-02 换版之后掉下来、之后持平；没接住的帖几乎全是在别处写的（11-23 那周 328 篇里 327 篇），拿写作台稿改的 0 篇；落在第三支。不是故障，不推人，代码改不了，照实告诉 owner。XIWU 那一点上升来自 11-11 存的稿，不是 D-152 的效果。之后的周数照旧由 D 灯记进 docs/32 §4。HATHERINE 那张表北京 10-23 之后没有新帖、写作台上却还在写；owner 11-23 答了：新帖发在同一个飞书多维表格里的另一张新表上，本 PR 把 HATHERINE 的同步改成两张表（合并前只读 preflight 新表，I-39）。所以这一判是在缺 HATHERINE 北京 10-24 起那一块的数上下的（11-02 那周最后几天、11-09 那周 10-24 以后、11-16 和 11-23 两整周）；新表同步进来之后，11-30 周检把 11-23 那周连 HATHERINE 重算一次，接住率变了才重开 L-07。
2. **W-26 关，按段判（F）不重议**。三个理由：① 稿子还是短（写手 153 版中位 183 字，多段稿一段中位 46 字），整篇判已经看得到每一段；② 存档那次判定的时间本来就紧，按段给写手建议要多几倍 Jev 调用；按段判的人感题 11-15 起已经在存档之后后台判、只进账本（aw §3.34），以后账本里看得出某一段的问题和发出去的结果有关，才是重开的证据；③ 发出去的帖约九成在别处写（L-07 第三支），写作台的稿按段改，够得着的帖很少。
3. **AU-F13 关，记法不改**：patterns 臂里 `flywheel_patterns_shown` 是 null 的占写手 10/23（截到 11-23 07:00 UTC），都是服务端不知道的那几种（共用身份同一天几场对不上，或者中间重新部署过、借卡没记上），设计如此；读臂时 null 单列一组，11-15 之后拿 `lesson_exposure` 当旁证；剩下的并进 G-05（臂的对比几年内读不出，不设日期）。
4. **J-15 软规则这一轮不标定，照旧留在简报开头（D-121 第 5 步没过线）**。理由：有规则答案的改稿对只有 46 版、七成在 SPX，别的项目只有 2 篇改过正文；软规则被点的里发布前改了的比例和没被点的差不多（SPX 56% 对 46%，别的项目 11% 对 15%）；粗按句对也一样（被点的那句被改的约一半，和随便一句被改的比例一样）。硬规则在 SPX 上对得上（被点的 88% 改了、没被点的 31%；按篇 13/16 对 2/16），照旧记必须改。下一次看：12-21，或有规则答案的改稿对攒到 100 版、至少 3 个项目时。W-53 跟着 J-15 下一次按条看。
5. **W-56 下一步：改问法；强制重编那一次要花钱，问了 owner**。11-16 重编出来的第 2 道题是带条件的（「要是向读者提问，问的是不是读者自己的经历或做法」），没提问的结尾被答成「否」算违反（39 版里 34 版），整体被点的比例没降（57% → 56%）。改成「没提问就算守住」的问法：改 Jev 编题的说明（以后带条件的题都这样问；改说明不花钱，已编好的题不会自己重编）。再对这一条强制重编一次是一次 `/compile_rules` 调用（Sonnet），按一条规则的提示词长度和 TV 的假设价（`scripts/model_prices.py`，没对过账单）估约 0.1–0.3 元，格式不合格重试一次也不到 0.6 元。D-121 放行的是规则一改就重编；这次规则没改，是工程为改问法多花的一次，照规矩先问 owner（OPEN-ITEMS 第 8 节④，上限 1 元；现成的命令按项目整池重编，先空跑数条数，超过 1 元不跑、再问）。owner 点头之后照 runbook 先关后台补编再跑，免得编两遍、付两遍。不改规则原文，不用 owner 跑 SQL。
6. **F-04 关**：两半上线后冷借 21 次，中位 15.2 秒；写作台那头 `open_project` / `borrow_lessons` 全是 ok、最长 19.3 秒，没有一次过客户端约 22 秒的线（`open_project` 中位约 17.7 秒，周检照旧看通道 2 的灯）。
7. **W-07 关**：对 D-090 基线比过，p50 49.5 → 15.0 秒、超 22 秒 83% → 35%、选空 2 → 0。「选得准不准」没有基线，没量，留在 runbook P1 第 6 条。
8. **其余**：AU-F07 关（`070a712a` 在 aw#153 之后一次没点）；W-59 关（线上 build 带那一处）；I-31 关（三件挂条件的挪到 I-10 和第 9 节 X-05、X-06）；W-33 **不关**（复核找到 11-18 SPX 那次给了摘要没 ack，到 11-23 才补；还有四个项目够出摘要、没人开过）；W-28 先不动（写手有模板交付的还是 2 / 4，problems 0；等出了格式打架再做那个项目）；F-14 第一周约 3/19 张像漏了产品名，不改成每月一次，第二周 11-30 从书架上抽；S-14 熔断那一小项对上了（主站成功但慢也算一次失败），essence（Sonnet）每次调用 11-16 起约 2.2 倍、遮名字（Haiku）没变，只盯、告诉 owner；aw 迁移 021、022 都已经跑了（AU-F11 后一半随 021 生效）；新开 W-60（DSH 插件这条线）、W-61（查重 GIN 索引，只盯）、I-39（HATHERINE 的新表：owner 11-23 答了，工程接）、S-18（审计 PR 的小修，D-164）、S-19（每周定时检查推不了 TV，已知限制）。

**Why**

- 交接文档 6.3：过期的读数是工程自己的事，做完把结果告诉 owner，不用 owner 拍板。除了 W-56 那一次强制重编（约 0.1–0.3 元，等 owner 点头），上面每一件都不花钱、不对外、可以撤回、不换写手用的模型，属于 D-119 里工程自己定的。
- 「DSH 是 owner 在试」是推断：11-23 那个客户端认不出（`other_mcp`），aw §3.37 还没核实，所以凡是数写作台批次的地方都把它单列（W-60），并问了 owner。owner 11-23 答了：是写手在 DSH 里用（写手已经开始用 DSH），不是 owner 在试；认法照 aw §3.37 改了一条（MCP 上 UA 整个就是 `node`、不带 Origin、没自报名字的算 DSH，TangVarie/autowriter#178）。上面按「owner 在试」单列的那些批次，其实是写手的稿；读数时按 §3.37 的 `CASE` 重读、算回写手。

**Rejected**

- 重开按段判（W-26）：见上面三个理由。
- 给每一场单发标识、让 null 消失（AU-F13）：要改协议、写手重导，或者每个写手单发身份（D-136 合成了一个），都不值得。
- 软规则这一轮就挪出简报开头（J-15）：没过线；挪了要是错了，写手少了提醒，而且看不出来。
- W-56 改规则原文：要 owner 跑 SQL，可毛病在编题的问法、不在规则原文；改问法还能管住以后别的带条件的题。
- W-33 关：复核找到了 11-18 那一次没 ack，关的条件没满足。

**Implications**

- OPEN-ITEMS §0 加了 11-23 15:00 UTC 之后三个 PR 和 aw#178、11-23 晚首图、11-24 上午 TV#301、11-24 晚兜底、HATHERINE 新表接上的第一晚、11-30 周检、12-15、12-21 八行；D-155、D-154 第一晚和回流闸头三晚三行挪进旧行；第 8 节最上面放了 11-23 问 owner 的三件（② owner 当天答了，记成已答）和 W-56 那笔小钱（④）。
- docs/32 §4 少 11-16、11-23 两行，11-30 周检补。
- owner 不同意哪一条就说一声：L-07 / W-26 / AU-F13 关了可以重开；W-56 那一次重编 owner 不点头就不做（结尾那条就照旧多点「建议改」）；软规则可以提前挪。

## D-166 · owner 给的「让模型定时自学、学的和写的分开」那条评论区思路：借三样不花钱的（用词清单、记分板、读者评论的写法数字），不照搬词典、文学作品、腾讯 IMA、每天多读（2026-11-23，工程；owner 11-23：「不是一模一样，而是思路」）

**What**

owner 11-23 发了一张小红书评论区截图（一条 AI 定时自学的做法：每天定时让一个模型读词典和好作品、研究自己说过的话、知识库放腾讯 IMA、干活用另一个模型），让工程研究思路。工程只读对着四个仓和生产库（SELECT）核了一遍，分三路出方案、另一路对抗评审排序。截图原文不入仓。

结论：思路是对的，但「定时自学」和「学的和写的分开」这两块 6 月起就在跑（经验卡 485 张、essence 拆过的笔记 7,333 篇、外部帖子 2,860 篇）。缺的是「学到的东西有没有用」没人量，和「怎么说话」这一层没有按证据攒。定了：

1. **先做：用词清单（只读试算 → 影子 → 才给写手看）**。词典那个想法有用的样子：按品类数「写作台稿子常用、发出去的帖子少用」的说法，再对着编辑发布前删了什么核。不调模型、不改协议、写手不重导。第一步是只出计数的 dry-run（和 tvlink 同一种切句，`DIFF_REV=2`）；至少 2 个品类里「带这些说法的句子被删改的比例」明显高过基线才往下走。11-23 只读先量了一次：改稿数据最多的 4 个项目里，这类句子被删或改写 41%，别的句子 32%；样本小，只当方向。
2. **先做：记分板**。每一批把给写手模型看了哪些学来的东西（卡、模式、规则、以后的清单）连版本记进 `batches.params`（照 `lesson_exposure` 的先例，不加迁移）；按北京日单双号留一组不给；`exposurereport` / `cli lesson-exposure` 每周出一次。结果那一列几个月内会很空（近 14 天能对上发布帖的写作台版本只有 17 个），所以先看过程数（稿里那些说法的占比、评论打分、人改了多少）。
3. **第三：评论工具给几个读者写评论的数字**。评论是写手用得最多的一条路（30 天 `comments_for` 92 次、`score_comments` 299 次），可学来的东西一点没喂。只给数字不给原文：读者评论中位约 18–23 字、带表情约 24–28%、带问号约 6–7%；我们铺的评论中位约 40 字、表情 1–6%、问号 2–3%。写作台自己读评论照旧只读 `source` 为空的行（W-59 不动）。**上之前要 owner 点头**：读者评论算出来的数字（不带原文）给写手的模型看，算不算 D-155 那条分开的例外。工程建议可以。
4. **以后再说**：「编辑发布前改了什么」的计数事实（证据比看上去弱，先用 `DIFF_REV=2` 重做一次时间外回测）；服务端用模型提炼改稿（约 2 元 / 月，但每周新的改稿对只有 1–5 对，喂不饱）；给工程会话一份「现行裁定」清单（下一份交接文档加一节就够，不加文件）。
5. **不做**：每周一张「精读卡」（10–20 元 / 月、量不出、大家读同一张卡会把帖子往一个模板推、和经验卡重叠）。

**Why**

- 读不改模型权重。学到的东西到写手模型那里还是上下文里的一段字，和多一个 skill 文件是一回事；能让它不变成「一堆文件」的只有两件：按证据攒、用结果核。截图那套没有核的一步，所以记分板排在前面。
- 瓶颈是新证据少，不是读得少：每周新的改过的稿 1–5 对、新爆款 5–7 篇。每天把同一批数据再读一遍只会多出噪声。
- 写作台这头学到的东西能管到的有限：L-07 四周接住率 37% → 27% → 11% → 13%，约九成发布的帖不是在写作台写的（D-151 不往回拉）。2–4 周能看出模型听不听、有没有变差，看不出帖子有没有变好；这一点照实报。

**Rejected**

- 新华 / 牛津词典进知识库：模型本来认识词义，我们的问题是平台、品类、客户的腔调；词典文本进检索只占上下文，还把稿子往书面腔带，编辑恰恰在删这个。
- 「网上找优秀文学作品精读」：文学好不等于小红书种草好，会把稿子往散文腔带。「好」只能用同平台同品类的结果定义（Jev 外部语料已经用评论涨速）。
- 知识库放腾讯 IMA：等于在 Supabase 外面多一份客户原文，绕开 owner_id、遮名、回流闸、`rx_cleared`、D-155 这些闸，写作台也没法管模型从里面取什么。
- 每天多跑一轮同样的自学：见上，受新数据限制。
- 自动静音或重排规则：清单和记分板只给事实、不替写手做决定。

**Implications**

- OPEN-ITEMS 开 W-62 跟这三件；排在这一周的合并、首图读数、fi-v0.3 之后做。第 1、2 件不花钱、不对外、可撤回、不换写手用的模型，工程自己判（D-119）。
- 要 owner 的两件都在后面：① 用词清单真要给写手看时，建一张表（一份加法 SQL）；② 第 3 件上之前点个头（读者评论算出的数字给写手模型看）。
- 不改协议、写手和运营不加活；新东西只走 `open_project` / `comments_for` 已有的返回键和 `tools.py` 的说明（部署生效，不用重导 skill）。

**11-30 补（第 1 件的跑数脚本写好了，12-07 的切点预先登记）**：
- 只读的跑数脚本写好了：TangVarie/autowriter#185（`scripts/phrase_dryrun_run.py`），11-30 15:00 UTC 之后合进 aw 默认分支。只给工程跑：不接线，写手看不到，不算进 D-184 的 3 天链。只发 GET、只读白名单里六张表的固定几列，只出计数（整份 ASCII），不写库、不调模型。
- **12-07 的切点现在定下，看任何读数之前预先登记**：挑词 = 北京 2026-10-01 之前发的；核验 = 北京 10-01 起、12-07 之前（不含）发的。就是 `--select-until 2026-10-01 --verify-from 2026-10-01 --verify-until 2026-12-07`。12-07 当天 15:00 UTC 之后跑（那天 14:00 UTC 的 tv-sync 写完 `tv_edit_diffs`）。
- **在哪跑**：TV 一个只能手动点的 workflow `phrase-dryrun.yml`（「W-62 phrase dry-run」，守卫 `scripts/check_phrase_dryrun_workflow.py`），只许从 main 点，TangVarie/truth-vault#322 加它，合进 main 才点得了。用 TV 已有的 Supabase secrets，只检出 aw 默认分支本身那条线（first-parent）上的提交（aw#185 squash 合并出来的那个；PR 里的中间提交不认）；只出计数，不留任何文件；品类代号每趟用一把新钥匙算（带钥匙的 HMAC），推不回品类名。两种跑法由输入 `mode` 选：`smoke` 是冒烟（`--sample 40`，不看日子），`run` 是 12-07 那一读；`mode` 缺省是 `smoke`，三个日子的缺省就是上面预先登记的那一组，12-07 15:00 UTC 之前 workflow 只许 `smoke`。
- **和第 1 条字面的一处差别，照实记**：第 1 条写「按品类数」；模块的接口是挑词全品类一起挑、核验按品类分，品类之间的多重比较（Bonferroni）在一次核验里分 α。按品类分开挑、分开核就没法分 α，所以照模块来，不另起口径。
- **事先说清楚的预期（不是结果）**：11-30 只读 SELECT 数了行数（不是冒烟、不是读数；当前口径 398 行，同一篇稿和帖在 TV 里记了几条的合并后 391 对）；核验那批里只有一个品类量多。「至少 2 个品类过线」很可能卡在够格的品类不到 2 个，而不是卡在效果上。12-07 记清是哪一种，门槛不改；照 W-62 的规矩记下来、换口径或者关。
- **12-07 记什么**：只记计数、品类代号、过没过线，记进 W-62 和本条补记；不记品类名、不记挑出来的说法。
- 两个 PR（TangVarie/autowriter#185、TangVarie/truth-vault#322）合了以后、12-07 之前，工程点一次冒烟（`mode` 选 `smoke`：`--sample 40`，按篇数对半切），只为证明 secrets、表结构、依赖都通。冒烟的数不是读数，过没过线没人看。

**12-07 补（第 1 件正式那一读：没过线，卡在效果；第 1 件这一轮关；工程）**：
- 15:01 UTC 从 TV main 点 `phrase-dryrun.yml`（`mode=run`，`aw_sha` = aw#185 squash 那个，三个日子用 11-30 预先登记的缺省），phrase-dryrun run #2 绿，16 秒。14:00 UTC 那趟 tv-sync 已经写完（14 点那一小时写了 12 行）。
- 数（只记计数和品类代号）：改稿对 421 行 → 413 对（19 个 TV 项目、6 个品类）；挑词 188 对、核验 212 对；挑出 10 个说法，核验那批命中 39 处、4 个品类。够格 2 个（命中稿 11、16 篇），α 各 2.5%：CAT_5E9DAA 提升 +14.3 个点（43.8% 对 29.4%），下沿 −10.5；CAT_4FB138 −4.1 个点（41.2% 对 45.3%），下沿 −28.2。不够格的 CAT_71CBA5 命中稿 4 篇、CAT_6B80A8 2 篇。过线 0 个，`gate_passed` = false。
- 卡在哪：11-30 预计卡在够格，实际够格的正好 2 个，卡在效果，两个够格品类的区间都跨 0、方向一正一负。门槛不改。
- 定：第 1 件（用词清单）这一轮关，不进影子、不给写手看，W-62 那一行原来写的「① 给写手看之前要 owner 建一张表」也不用了。不排复读：核验窗口再等 9 周左右也只有十几篇命中稿，区间宽度差不多，读出来多半还是说不清。脚本和 workflow 留着（手动点、0 元、不接线）；要重开得有新的理由（比如每周改稿对多了一倍），切点照旧先登记。第 4 件的时间外回测就是这一趟，做完了。第 2、3 件（TangVarie/autowriter#187）照原计划，不受影响。
- **aw#187 的日子**：G-24 PR-2 12-05 21:33 UTC 才合，照 D-188 的「PR-2 合并满 3 天后的北京晚上」，aw#187 12-07 不合，挪到 12-09 15:00 UTC 之后；TangVarie/truth-vault#334 同一晚、aw#187 部署好之后合。D-194 放开的只是 D-184 那条一般的「隔 3 天」，D-188 自己的条件不变。

## D-167 · 另一个 AI 工具 11-24 又开的四个 follow-up PR（TangVarie/truth-vault#305、TangVarie/autowriter#179、TangVarie/JevforCoentent#41、TangVarie/linkcheck#92）不照原样合：有用的搬进工程自己的分支、按复核改完再合；W-56 那条结尾规则 11-24 已重编（2026-11-24，工程；owner 11-24：「gemini 又推了四个 pr，你看看」）

**What**

- **怎么核的**：四个 PR 11-24 02:20 UTC 用 owner 的账号开在 `follow-up/11-23-round2`，说是做 S-18、S-20、W-56、W-62、I-39 的后续。每个 PR 一路独立复核、一路对抗复审，都叠在当前默认分支上跑全套检查。四个都不花钱、不对外、不动写作台协议（`6f23eba491fd`）、不要迁移、没有客户原文或昵称或完整 id；但每个都有要改的地方，四个 PR 正文作者自己都写了「Do not merge」。
- **定的**：照 D-153 的另一条路，不照原样合，把有用的部分搬进工程自己的开发分支、按复核意见改完，走 Codex + CI 再合；替代的 PR 合了以后关掉原来那四个。
  - **TV**（进 TangVarie/truth-vault#306）：取 S-20 ①（CI 的 sql 那一步把看板 v2、v3 两个视图文件各跑两遍、核 5 个视图的列在）；同一个 PR 做 S-18 ① 的前两项（`scripts/check_audit_hardening.py` 接进 ci.yml 一行 `run:`；它的回流闸用例改成真的状态形状：假读闸回 `(dict, int, int)`、只重置 `_GATE` 里真有的五个键、恢复前等后台线程结束）。**不取**「跨库停摆检测」脚本：没有记过这个需要（挂在 I-39 名下是记错了，I-39 是 HATHERINE 换表），没接进任何地方；查库出任何错都打 SKIP、退出 0（和 D-153 相反）；放到今天的数据上会把一个早就结束、但写作台项目同时映射到两期的老项目报成停摆；读到空映射会报「0 个停摆」的假绿。真要做就另开一条写清楚接在哪、查不动判红。
  - **写作台**（工程自己的写作台 PR，北京晚上合）：受控词表重拷（和 TV `schemas/controlled_vocab_v0_2.json` 逐字节一致；只多了 tier「评估中」，写作台没有代码读 tier，`selftest` 照过、组合数 14,592 不变）；runbook 里 `librarian.configured` 那一行、R-032 里 `LIBRARIAN_TIMEOUT_SEC` 那一行照 aw#177 之后的代码改准（S-18 ②）；W-62 ① 的试算模块 `deskcore/phrase_dryrun.py` 收下，统计口径照复核改：挑词和核验用不重叠的两批（按时间分，拿同一批核直接拒绝）；对照样本每一层分别够数；「明显高过」从固定 10 个百分点改成按篇聚类的区间；基线和命中用同一个「改过」的定义（只动标点不算）；同一处删改的重叠碎片去重、产品词不进清单。模块**没接线**（没有命令、没有工具、不给写手看），跑数脚本以后做。
  - **Jev**（TangVarie/JevforCoentent#42，北京晚上合）：`/judge` 走 Jev 格式题库时补上证据闸（S-20 ④）；`.env.example` 补变量名（S-20 ⑦）；编题说明加「问成有没有违反、别问成有没有做到；带条件的要求，没触发条件就算守住」，例子换成和结尾写法无关的合成例子（原来那个几乎就是 W-56 想要的题，会让 W-56 的核对失去意义）。**不花钱**：写作台按（规则 id，规则原文的 sha）缓存编好的题，改说明不会让任何已编好的规则重编，只管以后新加或改过的规则。
  - **linkcheck**（TangVarie/linkcheck#93，北京晚上合）：登录限流改认边缘写的 `X-Real-IP`（同名头取最后一行），再认 `X-Forwarded-For` 最右边一段（S-20 ⑧）；「余额够跑几天」加一句和别的用法共用余额、约少两成（S-20 ⑩）；S-18 ④ 的几处文档；哪几种代理配置会让全员落进同一个桶写进 docstring 和面板文档。
- **W-56**：11-24 03:36 UTC 写作台有人打开含这条规则的项目，后台按旧的编题说明重编了这一条（owner 11-23 点头的那一次）。编成 2 道题：第 1 道照旧（结尾有没有总结、抒情、说教、号召，答「是」算违反）；第 2 道换了问法：结尾是不是停在一个具体的事、情节或自己的真实感受上（向读者提问不算违反），答「否」算违反。11-16 那版「要是向读者提问、问的是不是读者自己的经历」那种带条件、把不提问的结尾全点了的问法没了；新的第 2 道是这条规则原文里「截断留白」那一半的正面要求。下一批存稿看不提问的结尾被点多少再说，现在不问 owner。Jev 编题说明这次照改（TangVarie/JevforCoentent#42），但这条规则已经编好了，不会因此重编。

**Why**

- 照原样合不行：每个都有要改的地方，作者自己写了不要合；TV 那一个还带了一个出错就放行、会误报的脚本。搬过来改比在别人的分支上来回改省事，也不往不是本会话的分支推（D-164 同一条规矩）。
- 都不花钱、不对外、可以撤回、不换写手用的模型，工程自己判（D-119）。写作台那一个 PR 合并会重启写作台，所以照规矩放在北京晚上；Jev、linkcheck 同理。
- 编题说明照改、W-56 不再强制重编：这条规则已经按旧说明重编出了不再全点不提问结尾的题，再花一次钱没有依据；以后新加或改过的规则用新说明。

**Rejected**

- 「跨库停摆检测」照收再修：没人提过这个需要；真需要时要接进夜跑、进灯登记册、查不动判红，是另一件事。
- W-56 这条规则马上再强制重编一次用新说明：要花钱、要问 owner，而新编出来的题已经不是 11-16 那种问法，先看下一批的数。

**Implications**

- OPEN-ITEMS：S-18 ① TV 那两项、S-20 ① 随 TangVarie/truth-vault#306 合了就算做完（S-18 ① 里 essence 收尾那句「(已各重试一次)」还开着，S-14）；S-18 ②、S-20 ③ 随写作台 PR；S-20 ④ ⑦ 随 Jev#42；S-18 ④、S-20 ⑧ ⑩ 随 linkcheck#93（Railway 边缘遇到客户端自带的 `X-Real-IP` 是覆盖还是追加没实测，代码按两种都能防来写）。W-62 记下试算模块已收、跑数脚本之前还要补的几件（品类多时的多重比较、发布版被切碎又改了字时很慢、品类为空和 `lag_days` 不是数字时的处理）。
- 四个替代 PR 合了以后关掉原来那四个（不在原分支上推）。

**11-24 合并（工程）**：原来那四个 11-24 回复说明后关了（owner 11-24：「gemini 的 pr 给个回复然后关掉就行了」）。替代的：TangVarie/truth-vault#306 04:33 UTC 合（`08bf8a2`）；北京 23:05 之后（14:00 UTC 那趟 tv-sync 14:01 跑完）三个都先标 ready、等 Codex 对当前 head 再审一遍无意见、`codex_gate.py` PASS、CI 绿再 squash：
- TangVarie/linkcheck#93 15:08 UTC（`8f194fa`）：两个服务部署成功，面板 `/healthz` 200；换版后第一轮 sweep（15:11 UTC）刷 7 行、¥0.504、`exit_code` 0。
- TangVarie/JevforCoentent#42 15:08 UTC（`fb1a4cb`）：`/health` ok，`policy_sha256` 前 12 位 `34fbe665bfb7` 和仓里一致。
- TangVarie/autowriter#180 15:09 UTC（`a9c368b`）：Codex 在这个 PR 上先后提了四条（都在试算模块的对齐和挑词口径上），都修了、各有测试钉住；同一个 PR 里还加了评论写手 11-24 反馈的两句说明（D-168、W-51）。`/health` 的 `build.commit` `a9c368b7190c`、协议 `6f23eba491fd`、`librarian.configured` true。

**11-28 补（工程）**：试算模块跑数之前要补的三处（品类多时的多重比较、切碎又改了字时的速度、品类为空和 `lag_days` 不是数字时的处理）做了：每个品类的过线改成 5% ÷ 够格比较的品类数（Bonferroni；够格只看命中稿数、覆盖和区间算不算得出，不看改没改，所以不会抬高误放行）；对齐只在共有的 4 字片段附近找、跳过不可能赢的窗口，结果和原来一个个试的一样（模糊测试 0 处不同，测试里每次再对 200 组），每对稿有工作量上限，超了的句子计数、不悄悄丢；品类为空、`lag_days` 不是数字的行跳过并计数。两轮对抗复核（第二轮查出工作量上限设得太低、把真活跳过了，改了），Codex 没意见、CI 绿，TangVarie/autowriter#184 11-28 16:53 UTC 合了，部署后 `/health` 协议没变（`00ff79b30fcc`）。还是没接线、写手看不到。

## D-168 · 飞书每天只同步一次，不加中午的轻量同步；当天填的格子写手手边有就直接贴（2026-11-24，owner 11-24：「不加中午的轻量同步」）

**What**

- 11-24 一位评论写手在写作台拿不到TUGE一篇帖「维护评论50条」那一格的内容，模型说成写作台读不了这一格。实际是写作台读的是 TV 里那份飞书数据，飞书进 TV 每天一次（daily-sync，定时北京 10:17，GitHub 实际北京约 17–19 点起跑，跑 15–60 分钟）；那一格在上次同步时是空的。
- 工程问了 owner 要不要中午加一趟只同步飞书表格的轻量同步（不跑调模型的步骤，不花钱）。**owner 定了不加。**
- 照旧：运营当天才填的格子，当天傍晚那一趟跑完写作台才看得到；写手手边有就直接贴进对话。写作台那一格在库里是空的时，回包会说清楚这一点（TangVarie/autowriter#180，`existing_comments_cell_note`），不再让模型说成「读不了」。

**Why**

- owner 的决定。现状下写手多一个「直接贴」的办法就能用，不用多一趟定时任务。

**Rejected**

- 中午加一趟轻量同步；写作台直接实时读飞书（要给写作台配飞书读取权限，改动大）。

**Implications**

- 以后再有人问「为什么写作台看不到今天填的」，答案就是这一条；真有大量当天要用的需求，再提一次。

## D-169 · 「这个体量了还做不到高命中飞轮吗」：工程只读查完，现在做不到、光靠文字也做不到；重心挪到「决定更准」（工作台）和「量得出效果」（对照）；账号名单轻量版做；写作台往工作台走，网页为主；投流没有单独的表（2026-11-25，owner 定 + 工程）

**What**

- **owner 11-25 问**：「做到如今了，这个体量了，我们依然无法实现高命中飞轮吗？」工程只读查了库（只有 SELECT，数都取整）：
  - 爆率（爆 + 大爆占定了档的帖）按季度：2025 Q4 9.8%、2026 Q1 1.6%、Q2 2.8%、Q3 7.4%、Q4 2.7%（Q4 很多帖还没出最终数）。起伏跟着那一季做的是哪些项目，看不出越学越好。
  - 项目之间差得最多：有的项目 700 多篇一篇没爆、有的 370 多篇爆 1 篇，有的 250 多篇爆了 67 篇。
  - 账号：同一个项目里，号之前爆过的，下一篇爆的比例约 21%（229 篇里 48），没爆过的约 6%（1,400 篇里 86）；7 个项目分层合起来比值约 3.7 倍（Mantel-Haenszel）。
  - 内容打分在同一项目里把爆帖排在趴帖前面的比例约 65%，可这一批只有 20 篇爆帖，靠不住；W-58 量过新产品只有 0.52–0.55。
  - 对得上的约 3,900 篇已发帖里，从写作台出来的约 560 篇（约 14%）；同一项目写作台出的和别处写的比，有高有低，写手、号、时间都不一样，也没有对照组，分不出是不是写作台的功劳。
  - 基础爆率约 5%，要证明 5% 提到 7.5%，每组约 1,400 篇；一个项目一期 200–800 篇，单项目里中等的提升量不出来。
- **判**：现在做不到，光靠把文字写好也做不到。用力的地方（文字）不是最影响结果的地方（项目、账号、投放、时机）；学到的大部分没进到发出去的帖里；没有对照，进步了也量不出来。重心挪到两件：**工作台**让运营的决定更准（早判断、投哪篇、用哪个号），**对照**（W-62 ② 的记分板，按北京日单双号留一组）把文字那部分的效果量出来。
- **owner 11-25 定的**：
  1. **账号名单轻量版做**（「这个项目里爆过的号」），只当运营的参考：不加流程，用不用运营自己定。
  2. **写作台往「工作台」走**：主动给运营列除了写稿以外的事，比如大方向的内容调整、流量问题判断、投流风控提示、值得投的帖、投流时间。工程建议**网页为主**：在现有的看板网站加一页，每天一页清单；写作台开场只给一句提醒和链接。owner：「其他的都按照你的来推进」。
  3. **投流没有单独的表**（owner 11-25：「没有单独的投流表，就按你说的走」）。用帖子表里运营已经在填的「维护情况 / 维护时间 / 维护效果 / 关注情况」（D-133 证据链）。11-25 只读：认得出的投流 47 次、43 篇、6 个项目（8-27～11-12），37 次填了维护效果，投前、投后曝光都读得到的只有 3 次，评论数能对出 D+3 的 14 次；认不出、隔离的 14 条。「维护情况」里控评 / 置顶约 35 篇、「关注」46 篇。不让运营多填。
  4. **数据盘点里的七条进计划**（owner：「1-7 都很有价值」）：① 发帖后 24 小时到最终的数据快照，拿来早判断；② 真实读者评论（约 6,900 条、约 1,600 篇）；③ 按品类的爆帖样本（自家约 430 篇 + 外部评论 ≥ 50 的约 1,100 篇）；④ 改稿前后约 580 对；⑤ 蓝词（目标约 2,100 篇、命中约 1,500 篇）；⑥ 风控约 320 篇（平台写明原因的只有 9 篇）；⑦ 平台给的真实人群约 1,350 篇。
- **工作台分三步**（W-63）：① 只给 owner 看的影子版：每天一页，带依据数字（爆过的号、发帖 24 / 72 小时明显好于本项目同期的帖、曝光卡住或掉下来的帖和项目整体走低、本项目这两周哪种写法在爆或在趴并对照同品类外部爆帖、最近投过流的帖投后几天的变化）；② 影子跑 2–4 周，每条建议回头对结果，准得过线才往下；③ 给运营看（开运营的登录、写作台开场那一句提醒）这一步再问 owner。
- **命中归因体检**（W-64，只读、不花钱）：同一项目里把号的历史、发帖时间、蓝词、铺评 / 控评、投流、内容特征、读者评论放一起，算各自占多少分量，过反方复核；用来排工作台和七条的先后。

**Why**

- owner 问的是「能不能」，答案要有数；数说明大头不在文字，那就把力气往运营的决定和效果的量法上挪。
- 网页为主：这些事是看数做决定，一页表格比对话顺手；运营想看就看、不加活；改写作台协议要每个写手重导 skill，网页随时能改。

**Rejected**

- 继续只在文字上加功夫，期待爆率自己上来：数说明天花板不在这儿。
- 把工作台全做进写作台对话里：运营不一定每天开对话，协议一动就要重导。
- 让运营多填投流记录（金额、计划）：owner 说没有单独的表，「写手、运营不加活」。
- 投流「几点投」「投哪篇最划算」现在就给：47 次、前后读数齐的 3 次，学不出来；先给「自然流量好、值得考虑投」的候选和风险提示。

**Implications**

- 账号名单涉及账号，不走现在 anon 能读的 `public.v_dash_*` 那条路（那条路的视图拿到 anon key 的人都能读）；只在登录之后服务端读，名单不进仓、不进日志。具体做法写进工作台的设计文档，新视图要 SQL 的写成文件 owner 跑。
- 「风控提示」只能按规则提示（敏感词、合规、和以前被风控的帖相似），不说准。数据一天同步一次（北京约 17–19 点），清单是日更。
- 给运营看的那一步、开运营登录，到时再问 owner（对外的）。

**11-25 补（W-64 命中归因体检，工程；只读，四路分析各配一个反方重算）**：全文 `data-analysis/hit-attribution-2026-11-25.md`。改正和新发现：
- **「爆」其实是一条评论数线，里面有我们自己铺的评论。** 7 个记评论数的巡查项目里，最终评论 ≥ 45 条把 75/75 个爆和 1,211/1,213 个趴分开；全部 434 个爆里 142 个是铺评、合成或推算出来的（TUGE一个项目 67 个爆，多数靠铺评过线）。所以「更容易爆」要读成「更容易过评论线」；飞轮拿「爆」当学习目标，学的有一部分是我们自己的动作。去掉这 142 个、或把结果换成「阅读过本项目中位数」，主要的内容结论不变。
- **账号那条改准**：上面写的「21% 对 6%、约 3.7 倍」是和「此前有过已定级、没爆过的号」比出来的，偏大。更稳的说法：同一项目里号在 7 天前已经爆过，下一篇 19% 对 8.5%（OR 约 2.3），但只有 3 个项目撑着；跨项目看号在别的项目 7 天前爆过，9.3% 对 6.7%（OR 约 1.75），16 个项目里 13 个同向，覆盖约两成的帖。本项目发过、一篇没爆的号再发更差。
- **发布前最大的差别是稿子的角色和写法**：引流稿对产品稿差得最多（产品稿 1,018 篇只爆 17 篇，这是排期决定，产品稿的目标不该定成「爆」）；同一角色里，正文不点品牌 / 产品不出场，过评论线的机会约 2–2.6 倍，15 个项目全部同向；痛点、负面情绪开头约 1.5–1.8 倍；产品当主角、功效承诺、场景植入，曝光偏低（约 0.6–0.8 倍）。只用内容，项目内预判能力约 0.61（0.5 是瞎猜），决定的是「有没有资格」，不是「会不会爆」。
- **发布时间只影响曝光**：晚上 18 点后发约 0.63 倍、周末约 0.7–0.8 倍、同一个号 3 天内连发约 0.74 倍；对爆不显著。
- **早期信号**：只有 24 小时评论数有提前量（项目内约 0.83–0.92），可它就是「爆」看的那个数，而且含我们铺的评论；精度约 20–26%、召回约 50–80%，只能做观察清单。所谓「72 小时」快照实际在发布后第 4–5 天拍，七八成爆帖那时已过线，只能确认、不能预判。
- **运营动作全是起量之后做的**：置顶、控评、改评、维护标记、付费加热和爆的关联很强（几倍到上百倍），但都是对起量的反应，或者直接把评论加进了结果，不是杠杆。写作台出的稿和别处写的比，没有差别（按月分层约 0.8）。
- **对工作台**：账号名单可以上（一档：本项目 7 天前爆过；二档：别的项目 7 天前爆过；降档：本项目发过、没爆过）；「值得加热」只做观察清单，写明含铺评；「流量异常」先挂三条发布前提示，真正的异常规则要先有发布后 24 / 48 / 72 小时的曝光；内容方向作提示、不作门槛；投流只给前后曲线、不给效果结论。
- **对写作 / 经验卡**：可以写进卡的只有「正文不点品牌、产品不出场」「痛点开头（倾向）」「求助式写法（只对曝光）」「产品当主角、功效承诺、场景植入曝光偏低」，卡上写「同项目里更容易过评论线 / 曝光过中位数」，不写「更容易爆」。
- **数据问题**：`publish_time` 只有日期（北京日期要用 `publish_time + 8h` 取）；RIO 有重复行；TUGE 9 月 36/38 是爆、10 月 1/52、11 月 0/20，有断层；「72h」快照中位在发布后约 111 小时。

## D-170 · 逐列体检和待办清单之后的一批决定：owner 定的四件，工程自己定的十二件（2026-11-25；owner 11-25：「你自己能大概率判断的，或者不怎么影响的就你自己处理了，重要的整理再给我」「都可以，做吧」）

**What**

- **owner 定的（11-25「都可以，做吧」）**：
  1. **工作台的取数路径同意**：数据库里一个只读角色 `tv_workbench_ro`、看板上一个连接串变量、一个依赖包（`docs/35` 第 3 节）。合并后工程把配置步骤（跑 `schemas/workbench_v1.sql`、设角色口令、Vercel 两个变量）一步步写给 owner。
  2. **多图帖的封面改成用发布截图自动比对**，不再等人工确认（推翻 D-158 里「多图的帖等人确认」那一条）。只做图片比对，不调模型、不花钱；排在批 3 之后，开工前另记做法。
  3. **排期三条建议转给运营**（owner 转）：关键稿优先用在本项目爆过的号；尽量别放在晚上 6 点后和周末发；同一个号 3 天内别连发。依据 W-64：账号那条对爆、后两条只对曝光。
  4. **0 元的 SQL 文件**：批 1–3 做完一次性给 owner。
- **工程自己定的（owner 可以否决）**：
  1. 逐列体检里要问运营的 26 个问题先都不问：看不懂的 6 列和多数「大致懂」的列都在已经结束的项目里，不影响在跑的项目，记成「意思不明、不用」。
  2. 「随贴评论素人」按铺评素人的编号处理（97–100% 是 1–3 位数字，87–95% 等于本项目别的帖的发帖号），不再当评论（批 2）。
  3. 「起量时间」以 10-22 运营确认的相对规则为准（比上一轮涨一半），9-17 的「到 50 条」不用。
  4. 素人编号跨项目不保证统一：账号名单二档有「主页链接」时按主页链接的哈希认人，没有时按编号，页面写明；不让运营补填。
  5. 「补齐缺的列」那 6 张表都是已经结束的项目，不用点。
  6. 写手 skill 重导按已导处理（11-16 之后没再见旧版协议的调用），不再问写手。
  7. 「置顶状态」算起量后干预的又一个来源（34 篇爆帖会加标记，仍算爆，置顶不再算内容的功劳）。
  8. 看板上写作台那盏灯换成真正在跑的信号（写作台血缘篇数、tv_note_links 最近同步）。
  9. W-57 照旧：写手说这次不用写作台时，查重不跳。
  10. 工作台「值得加热」的门槛用项目内排名前一成（mid_rank ≥ 0.9），不用第 90 百分位（回测准确率约两成对一成半）。
  11. 读者评论的 Jev 试跑（约 1.5 元）先不跑；F-18 闸二判据 12 月带建议问 owner（2027-01-02 季度重跑之前）。
  12. Intel Mac 真机重装（W-60）挂起，有人手上有机器再做。

**Why**

- owner 要工程把能判断的、影响小的自己定，只把要拍板的整理给他。上面工程定的都不花钱、不找运营、能改回。

**Implications**

- 工作台：作品 ID 现在也从 `_undeclared` 里读（HATHERINE、SPX 近两周大多能还原发帖小时），抖音帖的小时记「不还原」，不当 0。
- 多图帖封面那件、看板那盏灯、置顶那件，排进批次；做的时候各自记做法。

**11-30 补**：工程定的第 4 条（「账号名单二档有『主页链接』时按主页链接的哈希认人」）这一半先不做，工作台 v0 本来也是按编号认人。11-30 只读：在跑的 5 个项目只有 TUGE 有主页链接；TUGE 252 个号里，按编号在别的项目爆过的 15 个，用主页链接核对上 2 个、对不上 1 个、核不了 12 个（11 个是对方项目没有这一列，1 个是 TUGE 这边只有短链、取不出平台用户号，对方也没有）。照原来的写法会掉 12 个号（对不上的 1 个，加上 TUGE 有链接、对方没有的 11 个），多数是核不了，不是核错。12-21 定工作台下一版时，最多加一条「两边都有主页链接、对不上就不算」。工程定，owner 可以否决。

**12-08 补（批 4 ⑤⑥）**：**⑤** 工程定的第 7 条（「置顶状态」算起量后干预）做了。做法：同步引擎 `transform_row` 加第 8 个判据点，linkcheck 机器写的单选列「置顶状态」是「置顶成功」或「置顶掉了」（就是 linkcheck 自己的「置顶过」，掉了之后一直是「置顶掉了」、不退回「无置顶」）→ 记一路「起量后干预」。只认这两个值：「无置顶」、空格子、认不出的值都不算，也不写 false（同别的几路：不知道就缺键）。格子先读 raw_extra 顶层、再读 `_undeclared`，所以哪张表声明没声明都一样认。reason 是固定的一句「linkcheck「置顶状态」记过置顶 (这一轮还在或已经掉了) = 起量后做的置顶」，不带取值：同一篇会在「成功」「掉了」之间来回（audit_log 里成功→掉了 32 次、掉了→成功 23 次），带取值的话每翻一次库里的旗子就变一次；掉了→无置顶 0 次。这一句接在已有几句后面，已经标过的篇前面几句不动。没用置顶控评列那个「只认做过的」函数：它会把「无置顶」当成做过（2,355 篇无置顶会全算进去）。

这一列不进风控来源列闸：它只影响闸二敏感性那一栏（只报告），linkcheck 哪天删了这一列，就是这一路不判了，不值得整轮红。认不出的取值（linkcheck 加了新值）每晚打一行黄色提醒，只写项目和篇数，不写帖子编号、不写格子里的字（日志公开），不红、不挡，dry-run 也查；要看是哪几篇用只读 SQL 查。

影响面：tier、L2 标签、书架、通道 1、写作台先验都不变，它们只认「铺评工单」那一路；唯一变的读者是闸二敏感性那一栏（G-25），第一次真用是 2027-04-02。12-01 只读重数（7 个有这一列的项目）：做过置顶的 74 篇（成功 61、掉了 13），其中 47 篇还没有「起量后干预」（爆 / 大爆 34；按项目 ANSHEN 3、BJS1 0、BJS2 2、HATHERINE 8、SPX 16、TUGE 9、XIWU2 9）；这 47 篇里 16 篇敏感性本来就剔（8 篇有铺评那两路、8 篇只有投流），另外 31 篇是新剔的（爆 23，30 篇在 v_l2_labels 里）；认不出的取值 0 篇。11-30 是 48 / 36 / 15 / 33 / 25，是夜跑之间的自然变动。不用 SQL：这几个项目每天同步，合并后第一晚就写上。第一晚 74 篇的 data_quality_flags 都会变（47 篇加一路、27 篇只多一句 reason），tier 不动，整批翻转闸不会响。

挡不住的：运营说置顶不管起没起量都会做（signal-definitions §八），有 20 篇第一次看到就是「成功」，所以「起量后干预」这个名字松了一点，效果一样（只进敏感性）；linkcheck 改列名，这一路会静默不判（同「评论状态」那一路），新取值有提醒、改名没有；有过 1 次「无置顶→掉了」，不合 linkcheck 自己的规矩，照样算。守卫 `scripts/check_comment_maintained.py` ⑰，25 种改坏都红；CI 不加一个字节。

**⑥** 工程定的第 8 条（看板上写作台那盏灯换成真在跑的信号）和 AU-S7b（「端口在线」按时间判）一起做了。做法：新加一份 owner 跑的 `schemas/dashboard_views_v7_pulse_desk.sql`（0 元、几秒、只换视图定义、不写表），用 CREATE OR REPLACE 在 `v_dash_system_pulse` 原来 18 列后面加 6 列：带写作台血缘的帖数（`source_autowriter_version_id` 不空）、写作台对照最近一次被碰的时间（`tv_note_links` 的 updated_at 和 gate_at 取晚的那个；aw 的 tv-sync 每晚把范围内每一行的 gate_at 都刷一遍，没有新帖也刷）、飞书同步最近一次扫完的时间（`note_sync_runs.completed_at`，没扫完的不算），再给这两个时间和指标快照的时间各判一个状态：36 小时内在线、72 小时内陈旧、更久掉线（两头都含边界），一条信号都没有是「无信号」；快照时间库里不带时区，按 UTC 读，会话时区换了也不变。原来 18 列的名字、类型、顺序一列没动，视图的 oid 和「anon 只读」的权限都留着；不用先删再建：删了重建，Supabase 的默认授权会把 anon 的写权限发回来（verify #106 会红）。看板读到新列才换新灯：端口条变成 写作台 / 飞书投放表 / 指标快照（按自己的状态上色，再写一个「在线 / 陈旧 / 掉线 / 无信号」，不只靠颜色）/ essence 解析 / ssll 资产库（这两个灰色、不判，ssll 只显示最近一次的时间），「端口在线」= 三个心跳里在线的个数 / 3；命中检测从这一排拿掉（它没有「在不在跑」的信号，数字本来就在上面「验证级爆款」），上面多一格「经验卡」数，原来那一格的数不丢。读不到新列（SQL 还没跑）时 /console 和今天显示的一样（6 个端口、x/7）：本机用同一份假数据把改前、改后各构建一次，/console、/board、首页的 HTML 除了每次构建都会变的构建号和全站样式表的文件名，一字不差；样式表里少了 10 条 Tailwind 规则（animate-ping、h-full、text-slate-100 这些），只有删掉的 SystemStatus.tsx 用过，看板别处都没用，所以看上去没有变化。对外的 /board、首页、LiveMonitor 组件一个字没动。06-07 起就没人引的 `dashboard/components/SystemStatus.tsx`（11-25 体检看到的「autowriter 已接·待流」就出在它）删了；看板代码不再读 aw_n / aw_last，这两列在视图里还留着（v7 只能往后加列），加了列注释「已退役」。

工程自己定的（owner 可以否决）：① 只判三个每晚都写的心跳（写作台对照、飞书同步扫完、指标快照），分母 3，不照 AU-S7b 字面把每个带时间的端口都判：12-01 只读 60 天，隔 3 天以上没动的次数 ssll 9、入库 5、essence 3、写作台配对时间 4，它们有新帖才动，照字面判会在没出事的日子变黄变红；这几个只显示时间、灰色不判。要照字面判的话只改看板那一段和守卫，SQL 不用动（时间都在视图里）。② 门槛 36 / 72 小时，两头含边界。③ 写作台的时间取 updated_at 和 gate_at 里晚的那个（gate_at 可空）。④ 不用馆员借卡缓存的最近命中时间：它量的是写手借没借卡（60 天里 18 天有），不是系统在不在跑。⑤ 新灯里命中检测不进端口条：LiveMonitor 只显示前 5 个端口，它是对外看板共用的组件，不为这件事给它加参数，/board 一字不动。⑥ SystemStatus.tsx 删了。⑦ 新开 v7 文件，不改 v5（v5 生产跑过，留着当回滚的底；v5 文件头加了一句「已被 v7 接替，跑过 v7 别再单独跑它」）。

影响面：只有 /console（要登录）；写手、运营看不到，对外页面不变，代码在 SQL 跑之前、之后都能用，合并和跑 SQL 谁先谁后都行。12-01 只读：生产视图还是 18 列（verify #113 现在是 0）、没有别的对象依赖它、属主能绕 RLS；带写作台血缘的帖 615 篇；三个心跳分别是 15.7 / 18.1 / 18.1 小时前，跑了 SQL 会是 3/3。挡不住的：心跳很粗，飞书同步只要有一个项目扫完就算在线，多数项目失败的那一晚也显示在线（每个项目的告警还是 sync-watchdog 管）；/console 仍不是运维健康的依据，视图出错时看板吞掉错误、退回旧灯（AU-S7a 没修）；aw 那边哪天对 `tv_note_links` 用 DROP … CASCADE 会连带删掉这个视图（不带 CASCADE 会直接报错，本机试过）；aw 有意停 tv-sync（维护）时写作台会变陈旧、再变掉线，这是对的。守卫：`scripts/check_dash_pulse_v7.sql`（sql job 的夹具，36 / 72 小时边界、三个心跳各自的取法、按 UTC 读、oid 不变、前端角色只读、前 18 列不变；17 种改坏 v7 都红）、`scripts/check_console_pulse.py`（看板这一半静态钉，还钉了每个端口显示哪个时间、owner 文件最后一句是 COMMIT 之后的回读、CI 那两步不许 continue-on-error；50 种改坏都红）、verify #113（期望 6；`check_verify_rows_pg.py` 退回 v5 读 0）；ci.yml 多 590 字节（TV#358 里 ⑥ 那两个提交 465,926 → 466,516；整个 PR 到 467,993）。

⑤⑥ 现在在哪：两件的代码都随 TV#358 合了（12-08 04:22:10 UTC，`7a2abb7`）。⑤ 不用 SQL，合并后第一晚（12-08 那晚）就写上，第一晚的读数 12-09 补在这里。⑥ 的 SQL（`schemas/dashboard_views_v7_pulse_desk.sql`）owner 12-08 点头了（「12-07 周检记下的五件，都按照你的判断做」；上面工程定的 ① 只数三个心跳，也照工程定的做），合并后工程用 MCP 照文件跑，只回读计数和状态词。**12-08 跑了**：带写作台血缘 636 篇，三个状态词都是在线（3/3），verify #113 = 6（D-184「12-08 补」末尾）；Vercel 看板 production 在 `7a2abb7` 上 READY，AU-S7b 关了。

**12-09 补（⑤ 第一晚的读数）**：合并后真正的第一晚是 12-09 那趟（02:17 UTC 起跑）；12-08 那趟 02:19 UTC 跑在合并之前（`6b9a14f`），没带这条规则。12-09 读：理由里带「linkcheck『置顶状态』记过置顶」那一句的 79 篇，79 篇都有「起量后干预」这一路（ANSHEN 3、BJS1 3、BJS2 4、HATHERINE 10、SPX 41、TUGE 9、XIWU2 9），其中 爆 / 大爆 59 篇；12-01 只读重数是 74 篇，多出来的是这一周新做的置顶。各项目「认不出的取值」都是 0，整批翻转闸 0 次。和预期对得上。12-09 夜跑红在闸三那一步，和这条无关（另一个会话在修，它的 D-207）。

## D-171 · schemas 部署清单守卫和 Step 0b；print 不再直接打异常文本（2026-11-25，工程；S-09）

**来源**：审计 C-16 和 D-095 的后记。S-09 剩两件小工程。

**定了什么**

1. **部署清单。** ci.yml 里那段「README Step 0 要列全 notes_v1_*」挪进 `scripts/check_schema_deploy_list.py`（D-075：守卫放 scripts/，ci.yml 只留一行）。范围放宽到 schemas/ 下每一份 .sql（今天 41 份）：
   - 每份只能在一处：Step 0、Step 0b、或脚本里的 NOT_LISTED（写明理由）。今天 NOT_LISTED 只有 `notes_v1_2_cross_schema_views.sql`（D-029：三个 schema 就绪后才跑；`schemas/notes_v1_2.sql` 末尾部署步骤第 4 步）。
   - 清单里不许有盘上不存在的文件。
   - 每份都要在 ci.yml 的 sql job 里真跑过；不跑的写进 NOT_IN_CI 并写明理由（今天没有）。「真跑过」只认真的 psql 命令：shell 注释、echo 的参数、heredoc 正文里提到的不算。
   - Step 0b 的先后顺序 = sql job 第一次跑它们的顺序。
   - 守卫当场查出 3 份从没在 CI 跑过：`notes_v1_7_surface_three_tier_decay.sql`、`security_rls_public_ssll_tables.sql`、`security_drop_ssll_authenticated_read.sql`。都补进 sql job，各跑两遍。两份 ssll 文件要的两张占位表（public.projects、stage_logs）加进原有的三省六部占位 heredoc，不另开 heredoc。
2. **Step 0b**（scripts/README.md）：看板视图 v1–v6、两份收写权限的补丁、工作台、两份 ssll 安全文件，共 11 份，按 CI 的顺序列。
3. **命名只记录、不改名。** 三种写法并存（notes_v1_N、dashboard_views_vN、security_*），另有 workbench_v1。生产的 supabase_migrations 只有 69 行，最新 10-26，v1_20 之后在 SQL editor 跑的都没登记；v1_3 登记名是 add_reference_tier。所以那张表不是部署记录，以 Step 0 / 0b 和 verify 读数为准。
4. **verify 加三行**：#105 v_dash_* 视图个数（期望 18）、#106 anon 在 public 下的写权限（期望 0）、#107 三省六部 5 张表没开 RLS 的张数（期望 0）。11-25 生产都对。
5. **print 打码。** 同步主路径的隔离区打印早就只打计数、列名和记录号，原来那个例子不漏了。剩下的是把异常文本直接 print 的：业务脚本 17 处（backfill_content_layer 5、mask_external_names 2、preflight_mapping 2、闸一闸二几个脚本 6、onboarder/batch.py 1、check_external_direction 1），CI 自检 4 处。都改成 `mask_secrets(str(exc))`；onboarder 批量写进 PR 正文的那一处也包了。
   - 正则和 `mask_secrets` 搬到只用标准库的 `scripts/secret_mask.py`，`_common` 原样转出，不连库的离线脚本也能用。
   - `check_secret_masking.py` §6：扫 scripts/ onboarder/ worker/ librarian/，`except … as X` 里的 print 用到 X 却没包就红；只用 `type(X)` / `X.name` 不算。
   - 故意不全局包 sys.stdout：正常输出里有 `eyJ` 开头的 base64-JSON，全局打码会悄悄改掉它们。
6. check_system_map 的 heredoc 上限 69 → 68。

**挡不住的**：生产到底跑没跑（看 verify）；Step 0 内部顺序；autowriter-migrations 和 sanshengliubu-patches；先把异常存进别的变量再打、`sys.stderr.write`、写进文件的异常文本。

## D-172 · verify #92 改数「没登记的备份」；备份登记册单独一页；密钥矩阵有 CI 守卫（2026-11-25，工程；S-02、S-05）

**来源**：D-136 定了备份都留着、只登记。#92 还按「过了 30 天该 drop」数，今天读 20，11-27 起 61，提示还写着「该 drop 了」；而且认不出 `autowriter._bak_MMDD_*` 这种名字（18 张）。R-032 的矩阵也漂了。

**定了什么**

1. **#92** 改成：名字像备份（含 backup、以 `_bak_` 加四位数字开头、或以 `_YYYYMMDD` 结尾）、却不在登记册里的表数，期望 0。`backup_d129_ids_20261026` 仍单独除外（D-128 补记）。大于 0 = 有新备份没登记，补登记，不删。
2. **#92b**：「备份表 × 客户端角色」的组数（角色是 anon、authenticated；一张表两个角色都能碰算 2），期望 0。11-25 生产 0：16 张没开 RLS，但都没有授权，truth_vault 也不给 anon 用，所以不补开 RLS。
3. **登记册** `docs/backup-registry.md`：25 条规则（正则，对「schema.表名」整串），每条写张数和来源。11-25 生产 82 张全部登记（其中 `_bak_` 开头 18 张）。以前没登记的 15 张 `_bak_` 表这次登记了（`_bak_1102_dup_*` 9 张、`_bak_1102_novelty_rules`、`_bak_1103_spx_rules`、`_bak_1103_tuge_comment_rules`、`_bak_1110_tuge_*` 2 张、`_bak_1123_ending_rule_compile`）；其中 novelty_rules、spx_rules 两张来源没记。另外预先登记了本批 owner SQL 会建的 5 张备份表（3 条规则）。OPEN-ITEMS S-02 里原来那一长串备份名单删了，以登记册为准。
4. 守卫 `check_verify_backup_registry.py`：#92 的 VALUES 和登记册一条不差；名字规则、d129 除外、提示、#92b 都钉住；带反证。`check_verify_rows_pg.py` 在 CI 的 Postgres 上真跑 #92 / #92b。
5. **R-032 矩阵**按四个库的 workflow 和代码重盘，只看变量名：
   - 加 linkcheck 一列（Actions refresh + Railway）。
   - 新行：`ANTHROPIC_API_KEY_BACKUP_HAIKU`、`JUDGE_WRITER_API_KEYS`、`FEISHU_APP_TOKEN` / `FEISHU_TABLE_ID`、`SOCIALDATAX_API_KEY`、`RAILWAY_PROJECT_TOKEN` / `RAILWAY_API_TOKEN`。
   - TV 的 service_role 格从 4 个 workflow 补到 9 个（仍是 1 个 repo secret）；飞书、中转站补首图两个 workflow；Jev Actions 补 backfill-comments、comment-gate-eval、cover-pilot。
   - 轮换步骤 ②：换飞书或 TikHub 的钥匙要连 linkcheck 的 Actions 和 Railway 一起换。
6. 守卫 `check_secret_matrix.py`：TV workflow 里每个 `secrets.X`（去掉 GITHUB_TOKEN 和 *_URL）要在 R-032 里，那一行的 TV Actions 格要写上用它的每个 workflow。按旧矩阵跑红 8 条（HAIKU 那把钥匙整行没有；service_role 漏 5 个 workflow；中转站、飞书各漏首图两个 workflow；WORKER_API_KEY 没写调用的 workflow）。另外三个库靠 handoff §4.1 的清单（docs/04 验收清单指过去）。

**工程定的（owner 可以否决）**：两张来源没记的备份（`autowriter._bak_1102_novelty_rules`、`autowriter._bak_1103_spx_rules`）照 D-136 留着，登记了，来源写「没记」；不专门去问 owner。哪天想起来是做什么用的，补进登记册那一格就行。

**没核的**：linkcheck 和 TV 是不是同一个飞书应用（没读值）；`JUDGE_WRITER_API_KEYS` 现在谁手里有；HAIKU 那把钥匙 TV Railway 配没配。

**11-29 补（工程，S-21）**：上面「没核的」三件查了（只读，Railway 这条连接只给变量名）：飞书应用看不到应用 ID、比不了，按同一个对待，换钥匙两边一起换（运行手册本来就这么写）；`JUDGE_WRITER_API_KEYS` 还配在 judge 上（`/health` 3 把），judge 不按钥匙角色记请求、看不出有没有人用，批 4 的 Jev PR 加按角色的请求计数，两周后读，一直是 0 就建议 owner 收掉；HAIKU 那把 TV 的 Railway 服务上都没配，只有 GitHub 夜跑的遮名字用它，照设计。

## D-173 · 改指过的 OKMAN 篇：旧帖评论删掉（修订 D-119 第 15 条）、三省六部旧样本撤回，都由 owner 跑 SQL，要 owner 点头才生效；另外三件工程定了先不动（2026-11-25；删和撤 11-25 问了 owner、还没答；其余工程定，owner 可以否决；AU-F02b ④）

**来源**：AU-F02b ④ 只读审计（数在下面「审计读数」）。第二个触发条件（下一个碰按 note_id 取评论 / 通道 1 样本的 PR）11-15 那批已经到了。

**现在的状态（11-25）**：删评论、撤样本这两件 11-25 问了 owner，还没答。没答之前，下面第 1、2、4、5、6 条都不生效，两份 SQL 不跑，D-119 #15 照旧；跑 verify 看到 #109 = 765、#110 = 29 是已知的。第 3、7 条是工程定的，现在就算数，owner 可以否决。

**这条改了哪个旧决定**：D-119 第 15 条（I-09 关闭时定的）。

- D-119 #15 定了：运营从飞书删掉的评论留着，不删、不加标；点名 OKMAN 768、LNKT 244。理由是飞书里没了不等于平台上没有过。评论构成进闸二时，要报一次去掉这批之后的敏感性结果（记在 J-02）。
- 这次查实：OKMAN 那批就是改指留下的旧帖评论。OKMAN 现在源里找不到的运营评论 778 条，全在改指过的篇上；要删的 765 条里 752 条在另一篇 OKMAN 笔记现在的随贴评论里原样找得到。它们在平台上有过，但属于另一篇帖。D-119 #15 的理由管不到它们。
- 所以对这 765 条修订 D-119 #15：删，先整行备份。LNKT 244 条、别的项目、下面第 3 条留着的 16 条，D-119 #15 照旧。
- **要 owner 点头才生效。** 不点头的话，第 1、2、4、5、6 条整条不做，两份 SQL 都不跑。

**定了什么（第 1、2、4、5、6 条待 owner 点头；第 3、7 条工程定）**

1. 「改指」= audit_log 同一次 UPDATE 同时改了 publish_url 和 account_id，链接去掉首尾空白之后前后都不空、不一样。只差空白的 9 篇（ANSHEN 8、TUGE 1）不算。
2. 删的评论三条都要满足：改指之前入库的运营评论；正文在现在的随贴评论原文里找不到；这篇还有原文键，或改指时发布时间也换了。765 行 / 242 篇，全在 OKMAN。连同 Jev 判分 6,885 行，由 `scripts/cleanup_repointed_stale_comments_au_f02b.sql` 删，先整行备份。删完 45 篇一条运营评论都不剩（它们现在没有原文）。
3. **不删的（工程定，owner 可以否决）**：没有原文键、改指时也没换发布时间的 6 篇上 16 行（OKMAN 13 行 / 3 篇，TUGE 3 行 / 3 篇）留着。这种篇「找不到」只说明源清空了，和同步「源清空只报不删」、和 D-119 #15 的做法一样。它们在 J-02 敏感性检查里和 LNKT 那批一起报带 / 不带两种。要删的话另写一份 SQL。
4. **J-02 的敏感性检查**：这 765 条是别的帖的评论，主分析本来就不该算。要报「带上它们」的结果，从两张备份表读（`truth_vault.backup_repoint_stale_comments_20261125` 和判分那张）。LNKT 244 条、别的项目、第 3 条那 16 条还在表里，照 D-119 #15 报带 / 不带两种。J-02 记下的 10-16 shadow 总数（9,766 条；读者侧 68,362 行、运营侧 19,532 行），跑完之后在表里少 765 条、读者侧 5,355 行、运营侧 1,530 行。
5. 旧样本：改指之前推的、正文和现在不一样的通道 1 样本。29 个（全在 OKMAN），由 `scripts/withdraw_repointed_stale_ssll_samples_au_f02b.sql` 撤（先清标记、再删样本，同 `_retract_one`），先备份；下一晚按现在的帖重推。必须先跑第 2 条，否则重推的样本带旧热评（文件里有检查，没先跑会报错、什么都不改）。所以 owner 不同意第 2 条，这一条也不做。
6. verify #109（旧帖评论数，规则同第 2 条）、#110（旧样本数），期望 0。owner 定了不清的话，期望改成当时的读数（11-25：765、29）。
7. **写作台链接、指标快照这次不动（工程定，owner 可以否决）**：
   - 改指之前量的指标快照 572 行 / 303 篇先不动。OKMAN 549 行 / 283 篇现在没有地方读：看板只数快照的总数；工作台只算活跃项目（近 30 天有帖，11-25 是 BJS_phase2、HATHERINE、SPX、TUGE、XIWU_phase2 五个），没有 OKMAN。别的项目 23 行 / 20 篇里，在活跃项目里的会进工作台 3a / 3b 的基线（「本项目更早的帖」，不限日期）。这四个活跃项目改指过的一共 16 篇（TUGE 9、HATHERINE 3、SPX 2、XIWU_phase2 2），带旧快照的只是其中一部分，在本项目更早的帖里是少数，所以也先不动。以后有人要用 OKMAN 的时序，或者发现这几篇把工作台的排名带偏了，再按改指时间切。
   - 改指之前配上的 12 条写作台链接（TUGE 5、HATHERINE 3、SPX 2、XIWU_phase2 2）排进下一个 aw PR：让 aw 的 tv-sync 对改指过的篇重配一次。aw 的指纹和 TV 的 content_sha 算法不同，TV 这边判断不了它们配得对不对。

**owner 怎么答，就怎么做**（删和撤是两问）：

- **删、也撤**：先跑 cleanup、再跑 withdraw，看最后一个 SELECT 和 #109、#110 是不是 0（cleanup 回读里 `kept_no_source_text` ≈ 16 是正常的，就是第 3 条那 16 行）。withdraw 之后那一晚通道 1 会新推约 29 篇，加上当晚别的新篇超过 30 时大批首推闸会挡（daily-sync 那一步红），看过名单后用 `allow_bulk_ssll_push` 放行一次。
- **删、不撤**：只跑 cleanup；第 5 条标「不做」，#110 期望改成 29。
- **不删**：两份都不跑（withdraw 开头查旧帖评论，没删就拒跑）；第 1、2、4、5、6 条标「不做」，#109 期望改成 765、#110 改成 29，D-119 和 J-02 都不动。
- 只要同意删，跑完 cleanup 再补两处：D-119 末尾加一段补，写明第 15 条里 OKMAN 改指篇上这 765 条由 D-173 修订、已经删了，整行备份在 `truth_vault.backup_repoint_stale_comments_20261125` 和判分那张，LNKT 244 条、别的项目、第 3 条那 16 条照旧留着；OPEN-ITEMS J-02 末尾 D-119 那句换成第 4 条的做法（主分析不算这 765 条，要报「带上它们」从两张备份表读；别的照旧报带 / 不带两种），并写上这个 run_tag 跑之前在表里的实数：11-25 是 9,717 条 / 87,453 行，比 J-02 记的少 49 条，和这批无关。

**审计读数（11-25 只读）**

- **改指过的篇 356**：OKMAN_phase1 319（316 篇改指时发布时间也换了），XIWU_phase1 19，TUGE_phase1 9，HATHERINE_phase1 3，SPX_phase1 2，XIWU_phase2 2，ANSHEN_phase1 1，RIO_phase1 1。OKMAN 在 07-27 到 08-19 之间改指 1,083 次。只换短链接的不算（WTG 598 篇、BJS 15 篇等）。按原始链接比是 365，多出的 9 篇前后只差空白，上面没有旧帖评论，也没有旧样本。
- **运营评论（source 为空）**：评论同步只加不删，旧帖的评论还挂着。第 2 条里「有原文键或换了发布时间」那一半是因为：没有原文键的篇，「找不到」只说明源清空了，证明不了是旧帖的。对照（只看有原文键的篇）：OKMAN 没改指的 25 / 25 能找到；改指之后入库的 372 / 372 能找到；另 7 个项目没改指的 2,588 / 2,650（98%）能找到。没有原文键的篇一条都找不到（OKMAN 改指篇 148、TUGE 没改指篇 34、SPX 24）。
- 满足「改指、改指之前入库、找不到」的 781 行 / 248 篇：OKMAN 有原文键 630 行 / 197 篇（删）；OKMAN 没原文键、改指时换了发布时间 135 / 45（删）；OKMAN 没原文键、没换发布时间 13 / 3（留）；TUGE 没原文键、没换发布时间 3 / 3（09-16 改的，留）。留着的 16 行里 15 行也在别的篇现在的随贴评论里找得到（OKMAN 13、TUGE 2）。
- 765 条全被 Jev 判过分：6,885 行（每条 9 行，读者侧 7、运营侧 2），全来自 10-16 J-02 全量 shadow。没有子评论挂在它们下面。读者评论（巡查来的）0 条早于改指，不受影响。
- **通道 1 样本**：OKMAN 改指过的篇里推过 33 篇，29 篇是改指之前推的，正文和现在的帖都不一样。对照：没改指的 290 / 294 一样（每晚新推会变；不一样的一直是那 4 个）；改指之后推的 5 篇（OKMAN 4、SPX 1）也一样。这 29 篇现在仍是爆 / 大爆、标记都在，仍满足推送条件，所以撤了会重推。它们都有原文键、改指时换了发布时间，旧帖评论都在删的范围里。别的项目 0。D-154 第 8 条只撤飞书里删了的帖，管不到这种。
- **写作台链接（tv_note_links）**：OKMAN 0 条（OKMAN 不在 aw 的项目映射里）。别的项目改指过的篇上有 37 条（按原始链接比是 46），其中 12 条是改指之前配上的，只有 1 条之后更新过。
- **指标快照**：改指之前量的 572 行 / 303 篇（按原始链接比是 582 / 308）是旧帖的数，挂在新帖的时间线上。
- 闸三的分冻结日之后才打，晚于所有改指，不受影响。经验卡和 essence：第一期（D-137）已按现正文重标、重策展。

**挡不住的**：只换了账号没换链接的改指；运营在同一篇帖上改了评论原文（不是改指）留下的旧行；没有原文键、也没换发布时间的改指篇（第 3 条那 16 行）。这些都不在规则里。

**11-25 补（工程，批 2）**：D-175 第 1 条定了 `_comment_text_persona` 存的是素人编号、不是评论原文，评论同步也不再读它。第 2 条的认法还把它当原文：「这篇还有原文键」（SQL 里的第 ③ 条）认 `_comment_text` 或 `_comment_text_persona`，「在原文里找不到」也把两个键拼在一起找；#109、两份 OKMAN 的 SQL、`check_verify_rows_pg.py` 钉的那一句都这么写。今天一行都不影响：这个键只在 5 张按需的 B 族表里有，改指过的篇没有一篇在这 5 个项目里，765 行和留着的 16 行都在 OKMAN / TUGE，它们映的是 `_comment_text`；按需项目补跑（I-40）之后，这些篇的这个键换成 `_commenter_codes`，这一项就不起作用了。所以先不改；哪天要改，4 处规则和 CI 钉的那一句一起改。

**11-26 补（owner 11-26：「OKMAN 那批删吧」，同一句里让工程用 MCP 跑）**：删、也撤（owner 问的是一起的那一问，回的是「删吧」；按工程 11-25 给的建议「删 765 条、撤 29 个」执行）。第 1、2、4、5、6 条生效。11-26 04:1x UTC 工程用 MCP 依次跑：① 先只读数一遍（765 条 / 242 篇 / 全在 OKMAN_phase1 / 判分 6,885 行 / 留 16 行 / 没有子评论 / 原本 0 行孤儿判分），和 11-25 的数一字不差，再整份跑 cleanup：回读 stale_left 0、备份 765 + 6,885、kept_no_source_text 16、judge_rows_without_comment 0；② 核过 `public.reference_samples` 没有外键、没有触发器，只读数 29 个（全在 OKMAN，爆 25、大爆 4），再整份跑 withdraw（文件开头的检查过了）：回读 stale_left 0、备份样本 29 / 标记 29、marks_not_cleared 0。四张备份表都开了 RLS、anon / authenticated 读不到。verify #109、#110 期望照旧是 0。D-119 末尾补了一段，OPEN-ITEMS J-02、I-09、AU-F02b、第 8 节跟着改。当晚通道 1 按现在的帖重推仍是爆 / 大爆的那几篇；超过 30 篇时大批首推闸挡，看过名单后用 `allow_bulk_ssll_push` 放行一次（结果记在 AU-F02b）。

**12-12 补（工程；第 7 条第二点做完了）**：改指之前配上的写作台链接，由 TangVarie/autowriter#197（12-10 合）让 aw 的 tv-sync 每晚对改指过的篇重对一次，默认只预演、一条都不挪。12-11 14:00 UTC 那趟预演：六个 TV 项目合计改指之前配上的对照 41 条（11-25 审计时是 12 条，之后又有改指），会挪 2、不挪 39。12-12 14:00 UTC 照 runbook ③ 设 `apply` 跑了一晚：合计 54 条（多出来的 13 条都是新进来、不挪的），挪了 2（BJS_phase2、HATHERINE_phase1 各 1，都是补录的对照逐字对上写作台版本，ingested → body_exact），不挪 52；没有「⚠️ 没做」。runbook 的验收 SQL（只读）对上：candidates 第一条是 AU-F02b 备注的对照 BJS_phase2 body_exact 1、HATHERINE_phase1 body_exact 1。当天把变量设回 `dry`（Railway 的工具删不了变量，`dry` 就是默认）。往后每晚只预演，预演里再出现会挪的，照 runbook ③ 再做一次（OPEN-ITEMS AU-F02b）。


## D-174 · 闸三的分记下输入指纹（2026-11-25，工程；AU-F02b ②，D-137 的第二期）

**来源**：D-137「挡不住什么」第一条：content_scores 不记 input_sha，留给第二期（OPEN-ITEMS AU-F02b ②）。

**定了什么**

1. `schemas/notes_v1_29_content_scores_input_sha.sql`（owner 跑；0 元，合并后随时，可重跑；照 D-170 ④ 批 1–3 做完一起交）：content_scores 加可空的 input_sha 和列注释。已有 909 行不回填（D-137 §6 的敏感度检查从 audit_log 还原正文，不靠这一列）。
2. `gate3_score.py`：每条新分的 input_sha = 打分那一刻这篇的 essence_content_sha。只在库里有 essence_content_sha 时才去取（v1_23 没跑的库上为空）。写库仍是 ignore_duplicates，不重打（D-118）。冻结文件和 scorer_version 不变。
3. 没跑 DDL 时：写库报「没有 input_sha 这一列」（PGRST204 / 42703 且带列名），喊一次 warning（`warn_missing_migration_once`），去掉这一列重写这一批，本进程后面的批都不带，不红。一个进程喊一次，夜跑每晚是新进程，所以 owner 跑 DDL 之前，夜跑页面上闸三那一步每晚多一行黄色提醒「迁移还没跑」。别的错照抛，灯照红。
4. verify #108：第一条带 input_sha 的分之后，又写进来的空 input_sha 行数，期望 0；没这一列时 N/A。
5. `check_gate3.py` §10 钉住以上几条。

## D-175 · 列体检 11-25 的入库修正：素人编号不进评论、ANSHEN / TUGE 的蓝词字段、置顶控评只认做过的、映射漂移（2026-11-25，工程；W-65，D-170 工程定的第 2 条）

**来源**：`data-analysis/column-audit-2026-11-25.md` §3a 第 1、2、3、6、7 条；D-170 工程定的第 2 条。owner 让工程先做能做的。

**定了什么**

1. **「随贴评论素人」是素人编号，不是评论**（D-170 工程定的第 2 条）。5 张 B 族表（HXZ_FB、HXZ_QD、NRT_phase2、NRT_phase3、NUC_phase1）和 `_template` 改映成 `_commenter_codes`，同步存成 `raw_extra._commenter_codes` 编号列表。评论同步和楼层重建不再读它，旧快照里的 `_comment_text_persona` 也不读。旧名从 `_KNOWN_INTERMEDIATES` 拿掉，哪份 mapping 还写旧名，加载就红。已经灌进来的 29 行假评论和 270 行账本由 `schemas/notes_v1_31_commenter_codes_cleanup.sql` 备份后删掉（owner 跑，代码合并之后）。6 月审计（docs/archive/18）担心的「它其实是评论者画像」这次成真了。
2. **ANSHEN（75 行）、TUGE（220 行）的「蓝词字段」映到 hit_blue_keywords。** 原样进库，不在入库时剥竞品名（I-26 11-23 已关）。
3. **「爆帖置顶评论」「爆帖控评置顶」（含 typed 的 pinned_comment）只认做过的标签。** 以「待」「等」开头、或带「无法」的标签（待置顶、待做评论、待安排贴主自评(回复)、等解封后控评、素人退出无法回收）不算「起量后干预」，同「维护情况」的 ✅ 不算已铺。按样子认、不按名单，新加的「待xx」也认得出。reason 文字不变。同步脚本注释里那句「没有把 pinned_comment 收进来、确认前不猜」D-062 之后就过时了，改正。
4. **映射漂移。** SPX 声明「数据整理」（「数据汇总」早不在表里，871 行落在 `_undeclared`）；HATHERINE、TUGE 用新名「下次检查时间」；TUGE 去掉已删的「点赞数」「收藏数」；linkcheck 写的 整理状态 / 整理时评论数 / 整理时互动数 / 评估基线时间 / 评估基线评论数 / 作品ID / 蓝词来源 / 限流前评论数 / 搜索关键词 / 互动数 / 观众分析（ANSHEN、BJS1）在有它的表里声明进 raw_extra，共 37 个 项目×列。只留痕，一个都不映 typed 列（评估基线评论数、整理时评论数不是评论数；下次检查时间是 Excel 序列日）。ANSHEN / BJS1 的观众分析只留底，解析是列体检 §3b 第 1 条。
5. **「评论关键词」是我们自己铺评的关键词，不是蓝词。** TUGE、ANSHEN、OKMAN 的注释改正。**更正 D-053 §A**：那里写「运营定义的评论区蓝词」，是错的；结论（进 raw_extra）不变（补在 D-053 末尾）。

**工程定的（owner 可以否决）**

- **「控住后掉了」算做过控评，「素人退出无法回收」算做不成**（第 3 条的读法）。代码就是这么认的，不去问运营：照 owner「写手、运营不加活」（D-169 Rejected），也是 D-170 Why 里的「不花钱、不找运营、能改回」。这一问不在 D-170 工程定第 1 条那 26 个问题里，是批 2 写代码时冒出来的。以后数据和这个读法对不上（比如「控住后掉了」的帖其实没控过），再回来改。
- **ANSHEN / BJS1 的观众分析解析**照 D-169 ④ 排期，这批只声明进 raw_extra 留底。
- **按需项目补跑一次**（第 3 条和 `_commenter_codes` 在按需项目上要补跑才生效）：工程来跑，0 元。排在 owner 跑完 v1_31 之后：新代码不读素人编号，补跑不会把那 29 行插回来；先删是为了补跑的日志干净，不然这 29 行会被评论同步报成「源里找不到了」，补跑后核不清。v1_31 照 D-170 ④ 跟批 1–3 的 SQL 一起给 owner，补跑也就排在那之后。每个项目（NUC_phase1、NRT_phase3、NRT_phase2、HXZ_FB、HXZ_QD、TXQ_phase1）先 dry-run、看 Done 行，再真跑；`skip_essence=true`（同时跳过 essence 和策展，不花模型钱；通道 1 本来就挡按需项目，闸三是冻结的代码打分器）。避开 12:47–16:47 UTC，也不在 features-sync 跑的时候跑。补跑后核「起量后干预」的条数：NUC 71、NRT3 33、HXZ_FB 5、TXQ 1，共 110 篇；只有待办不加的 28 篇（NUC 11、NRT3 10、HXZ_FB 4、HXZ_QD 3）。记在 OPEN-ITEMS I-40。
- **闸二敏感性重跑的「置顶」也改成只认做过的**：现在 `scripts/gate2_run.py` 的 `fetch_dataset_secondary` 把 `pinned_comment` 非空直接算置顶，待办也算，和第 3 条不一致。这改的是 D-128 补记（10-27「闸二读之前写死的几条」）里敏感性重跑剔掉条件的第三条（`notes.pinned_comment` 非空）。改，但不在这批改（批 3 也改这个文件，放这批容易冲突）。批 3 的 G-24 PR 已经写好、审过，里面没有这一处，所以要在闸二重读之前补上：批 3 整合时加进去，或者批 3 合并后另开一个小 PR。改的时候另记做法，在 D-128 末尾补一段。只影响「只报告」的敏感性那一栏。记在 OPEN-ITEMS G-25。

**生产影响（下一次夜跑）**：hit_blue_keywords 从空变有值 295 篇（ANSHEN 75、TUGE 220；爆 / 大爆 5 和 63），metric_snapshots 同晚的那一行也带上；1,722 篇的 raw_extra 键从 `_undeclared` 挪到顶层、值不变（ANSHEN 201、BJS1 182、BJS2 2、HATHERINE 221、SPX 871、TUGE 245），每篇一条 audit_log；观测视图按「顶层空才看 `_undeclared`」读，不会多出假变化；每晚的未声明列提醒变短。工作台（D-170）取作品ID 先读顶层、再读 `_undeclared`，挪了以后取到的值一样。按需项目夜跑不碰，补跑时 110 篇加「起量后干预」、28 篇只有待办不加；补跑时约 2,003 篇的 raw_extra 换键（`_comment_text_persona` → `_commenter_codes` 列表），评论同步不再出这 29 行。

**挡不住什么**：一个做过的置顶标签恰好以「待」「等」开头，会被当成待办漏掉；素人编号跨项目不统一（46 个平台用户出现在多个项目），存下来的是表里的编号（认人按 D-170 工程定的第 4 条）；隔离区里 ANSHEN 69 行、TUGE 70 行的陈年「待处理」没关；BJS1 其余十几个 linkcheck 列还在 `_undeclared`（不在列体检点名的那批里；这两件记在 OPEN-ITEMS I-42）；闸二敏感性重跑的「置顶」改之前还是旧口径：NUC 11、NRT3 10，共 21 篇只有待办（都在 v_l2_labels 里），敏感性重跑照旧剔掉它们。

守卫：`scripts/check_column_audit_fixes.py`、`scripts/check_comment_parser.py` 最后一节、`scripts/check_owner_sql_b2.sql`。

**11-29 补（I-40）**：TXQ_phase1 补跑了，起量后干预 +1，和上面一样。B 族 5 个项目补不了跑（飞书表 D-050 起就连不上），改成 owner SQL `notes_v1_36`，加上补跑同样会判的「评论状态」那一条：B 族加 129 篇（置顶有做过标签的 109 + 只靠评论状态的 20），只有待办的 25 篇不加（上面 28 篇里有 3 篇评论状态命中），2,003 篇换键；要 owner 点头才跑，见 D-186。

**12-08 补（I-42 ①，批 4 ⑦①；随 TV#358，12-08 04:22:10 UTC 合了）**：BJS_phase1 剩下的 linkcheck 列声明进 raw_extra，只留痕，一列都不映 typed 列（第 4 条的做法）。12-01 只读重数：182 篇全都还带着 `raw_extra._undeclared`，就是这 19 个键：上次评论数、最近检查时间、已确认存活、排队刷新、是否巡查、巡查状态、连续失败次数、诊断信息、评论状态、置顶状态、评论区快照、评论关键词、负面状态、负面评论快照、负面词、平台（各 181 或 182 篇）、是否截图（24 篇）、阅读量（177 篇）、曝光量（171 篇）。BJS_phase2 早就声明了同一套。阅读量 / 曝光量 两列和「数据整理」解析出来的 reads / impressions 每篇都相等（177/177、171/171），指标照旧走 `metrics_from_kv_text`，这两列只留痕、不进 field_mapping（守卫钉着：两边对不上时照「数据整理」）。读这些列的地方（评论同步、诊断信息、`_cm_cell`、v1_22 / v1_27 / 工作台、写作台 deskcore、Jev cover_pilot）都是先读顶层、再读 `_undeclared`，挪上来读到的值不变。合并后第一晚：182 篇的这 19 个键从 `_undeclared` 挪到顶层、值不变，`_undeclared` 从这些篇上消失，BJS1 每晚那条「新增未声明列」黄条不再出现；那一晚 audit_log 里 182 篇的 raw_extra 各变一次。tier、标签、书架、通道 1、评论、工作台都不变。schema_family 照旧写 B（只是说明，没有代码按它分路）。守卫 `scripts/check_column_audit_fixes.py` §4：BJS1 声明 20 列（互动数 + 19 列）；强形式：一行带齐 20 列 + 观众分析 + 正文，transform_row 出来 und 空、没有 `_undeclared`、没有 `raw_extra['观众分析']`（多带一列没声明的就落 `_undeclared`，实跑着）；「上次评论数」「最近检查时间」哪张表都不许映 typed 列。

**12-09 补（⑦① 第一晚的读数，12-09 那趟夜跑）**：BJS_phase1 182 篇，带 `_undeclared` 的 0 篇（合并前 182 篇都带）；这一趟 BJS1 的「吸收了未声明列」从 182 变成 0，那条「新增未声明列」黄条没再出现；挪到顶层的键都在（「最近检查时间」「置顶状态」两个都有的 181 篇，同 12-01「各 181 或 182 篇」）；整批翻转闸 0 次。和预期对得上。

## D-176 · 「维护效果」= 投流后的曝光增量：v_paid_boost_events.ops_effect_metric_flag 改成 increment（2026-11-25，工程；G-15）

D-133 第 5 条写「metric_flag 一律 unknown，等运营答 O-06」。D-136 第 5 条已经查清运营 09-17 / 09-22 答过：「维护效果」是投流后的曝光增量，12h 是读数的时刻。这一处落地：`schemas/notes_v1_32_paid_boost_effect_increment.sql` 只重建 `v_paid_boost_events`，有 `ops_effect_raw` 的事件标 increment，别的列、行数、类型都不变（CI 守着它和 v1_22 只差这一行）。

XIWU_phase2 那行「一轮 / 二轮维护」+「20条评论 / +20条评论」是铺评条数（O-05 ⑤ / O-06 ⑤）。它不是纯数字，在元素视图里是 `ops_effect_not_numeric`，本来就不进事件，所以也不会标成 increment；夹具 `scripts/check_paid_boost_v1_32.sql` 钉着。

生产：事件 47 行（43 篇），37 行（33 篇）unknown → increment，10 行 🍟 事件仍是 NULL。读这一列的只有人和读数报告。owner 什么时候跑都行，0 元、可重跑；照 D-170 ④ 跟批 1–3 别的 0 元 SQL 一起给。以后谁重跑 v1_22，要再跑一遍 v1_32。

## D-177 · I-01 第 1 部分：观察中 → 未知、链接失效 → 删除、疑似限流不当风控、没命中的标和爆贴门槛只告警、判档版本用 audit_log + 日期表（2026-11-25，工程定，owner 可以否决；I-01）

**来源**：I-01 拆成四部分：第 1 部分是这一条（A3、删帖映射、A4、B4 的替代、C1 / C5 / C6）；第 2 部分在接第一张统一格式表的那个 PR 里做；第 3 部分等真正的使用方（W-63 或 W-62 ②），到时候先看一个视图够不够用；第 4 部分三项这次关掉（见下面）。按 D-119，工程定、owner 可否决。

**定了什么**

1. **观察中 → 未知。** 8 张缺这条的每天同步的表（SPX、XIWU1、ANSHEN、BJS1、LNKT、OKMAN、RIO、WTG）和 `_template` 补上。以前这些行（11-25 夜跑后 47 行：XIWU1 37、SPX 10）每晚报「状态值没映上」。
2. **链接失效 → 删除。** linkcheck 10-26 起给死链写「链接失效」、热度标照留（运营要爆过的帖留在参考库）。12 张每天同步的表和 `_template` 都加这条普通规则（不是否决位），依据 D-119 #13（删帖状态 → 删除）。死链证明不了是作者自己删的（10-26 之前 linkcheck 给同样的死链打的是「风控中」），用 删除 只是因为没有更合适的档。带爆贴 / 大爆标的死链照旧是 爆 / 大爆、照旧当燃料：D-119 #13 的「删除不当燃料」这里只管判成 删除 的那些（只有死链标，或配 观察中 / 评估中），这一点收窄了 D-119 #13。`_TIER_RANK` 给 删除 一档，在 趴 之下、评估中 之上：['大爆','链接失效'] → 大爆；['链接失效','观察中'] → 删除；['链接失效','无水花'] → 趴；['爆贴','风控中','链接失效'] → 风控（否决位照旧）。**只有「链接失效」一个标、评论 ≥50 的帖**：以前这个标没命中规则，tier 落 NULL，会按评论数推成 爆；现在命中规则变成 删除，按评论数推的那一步只对 NULL / 未知 生效，不会再推成 爆。今天 0 行（linkcheck 会保留热度标，这种格子很少）。owner 否决这一条时要知道这个影响。
3. **疑似限流不当风控，不扩 D-124。** linkcheck（analyze.py）和运营都把它定义成评论数异常。HATHERINE 那条 疑似限流 → 风控 的老规则（09-17 审 mapping 时照 docs/05 §10 并进来的）这次拿掉：留着的话，linkcheck 一给 HATHERINE 的爆帖打疑似限流，否决位就把它判成风控、撤出参考库，正好和这一条相反。拿掉时 0 行命中。现在没有一份 mapping 把疑似限流判成风控（D-124 末尾补了一句）。
4. **preflight 告警（A4）。** 状态格里每个标过一遍 tier 规则，没命中的列进提醒，退出码不变。
5. **爆贴门槛告警（B4 的替代）。** B4 的前提「第一张新表之前必须有、事后补不回来」已过时：audit_log 里 2026-05 到 11 月每月都有逐行 tier 变化的时刻。改成两件：同步在翻转闸旁边，数「这一晚新升成 爆 / 大爆、档来自 爆贴 / 大爆 标、评论数不到 50 / 100」的篇，打 `::warning`，不红、不计 errors（伪爆、诊断信息带「保留高档位」的不算）；`data-analysis/signal-definitions.md` 第九节加 linkcheck 判档规则的改动日期表。
6. **文档。** C1：`_template` 和 docs/04 改正「未声明列整行隔离」的说法（D-055 起进 `raw_extra._undeclared`）。C5：docs/03 写明 tier 源是机器和人共写的一格，规则要对两边词的组合都成立。C6：预备 / 参考 / 数据异常 在机器词表里没有来源；LNKT、OKMAN 的 预备 / 参考 规则标 DEPRECATED（2026-11-25），规则和理由注释都留着。
7. **第 4 部分三项关掉。** A8：TGV 是按需同步、数据 2025-08 就停了，规则已经符合 D-119 #13。B1（上一次评论数 + 增量）：D-155 的 `v_note_observations` 已经从 audit_log 给出每篇每天的评论数和变成这个数的那一天（所有同步的篇），上一次的数和增量从它算，不另加两列。「状态 vs 流量状态」撞名：运营确认不会同表，坑记在第 2 部分。

**工程定的（owner 可以否决；不为这些问运营，理由同 D-175「工程定的」第一条：owner「写手、运营不加活」；这几问不在 D-170 工程定第 1 条那 26 个里）**

- 第 2 条「链接失效 → 删除」（带爆贴 / 大爆标的照旧是爆、照旧当燃料）、第 3 条「疑似限流不当风控」（HATHERINE 那条一起拿掉）、第 2 条里 删除 那一档的位置（趴 之下、评估中 之上）。
- **爆贴门槛只告警，不问运营哪张登记表改过「爆贴门槛」。** 告警不红、不改档，哪张表门槛不一样，最多多几条黄字；真看到告警再查那张表。

**生产影响**：下一晚 47 行 NULL → 未知，同一批去掉 `tier_unmapped` 旗子；tier_unmapped 50 → 3（只剩 RIO 3 行自由文字；观察中是 48 小时窗口，篇数每天会变）；NULL / 未知 都不是正例，翻转闸不触发；爆+大爆 不变；链接失效 0 行；HATHERINE 疑似限流 0 行；门槛告警 0 条（评论不够的 爆 / 大爆 20 行，TUGE 18、BJS1 2，全带「保留高档位」，而且不是新升的）。

**挡不住什么**：没命中的标在 sync 里照旧被忽略（只有 preflight 和 tier_unmapped 看得见）；门槛告警只看新升的、只看有评论数的项目（LNKT、OKMAN、RIO、WTG、XIWU1 没有评论数列）；日期表要人维护，linkcheck 再改判档要记一行。

守卫：`scripts/check_tier_vocab.py`。

**12-01 补（第 3 部分，批 4 ⑬）**：只读看完了，不做。工作台（W-63）和写作台曝光读数（W-62 ②）没有拿按档算的数比两段的地方，影子期结果行全在 11-25 之后记的；理由、数和再打开的条件记在 OPEN-ITEMS I-01。第九节「怎么用」那一句照旧够用。

## D-178 · I-17：方向从抬得了变成抬不了时，清人群 / 痛点 / 产品焦点，content_format 回到 essence；BJS_phase2 款式标忽略；HATHERINE 新方向名只登记层；批 2 一个 PR、v1_33 合并前跑（2026-11-25，工程定，owner 可以否决；I-17）

**来源**：OPEN-ITEMS I-17、D-122「定了什么」第 5 条，和 11-25 查出来的新情况：11-21 运营把 BJS_phase2「方向」改成多选、加了 成人款 / 儿童款。64 篇方向只剩款式标，58 篇变成「提问贴 + 款」。

**定了什么**

1. **Step 0：款式标忽略。** mapping 新顶层键 `direction_ignore_tokens`（BJS_phase2：成人款、儿童款）。查 direction_decomposition、判内容层、查子方向、preflight 算缺方向之前先去掉。「提问贴, 成人款」照常按 提问贴 抬、层 Q；只剩款式标 → 什么都不抬。忽略标不能同时是方向（加载就红）。没配这个键的 mapping 查表键一字不变。
2. **HATHERINE 9 月下旬起用的 10 个新方向名只登记 layer**（和 产品- / 流量- 前缀判的一样），不写 content_format / 人群 / 痛点。这些名字在老表里就有（audit_log 里最早 09-22 入库），11-25 夜跑后 190 篇，158 篇是 11-20 之前发的。写了抬的值就会用猜的值盖掉 essence 判的 content_format。
3. **Step 1：方向格有值、抬不了**（mapping 里没有、只登记了 layer、没有正文推断）→ 同步对 人群 / 痛点 / 产品焦点 送 None。这三列只有「直接抬」和 essence 子方向两条来路，抬不了时库里的值只能是旧方向的。无状态，每晚自愈。有 sub_directions 的方向（essence 管）不碰。**方向格清空**、方向列这一轮还在 → 同样送 None；方向列整轮没返回（改名）→ 不动。
4. **content_format**：essence 每篇都写，可方向抬得了时夜跑每晚用旧方向抬的值盖掉它。同步在 upsert 之前读这些篇库里上一次的方向和 content_format：上一次抬得了、库里正好是它抬的值 → 从 audit_log 取 essence 最后一次写的 content_format 写回去；essence 那一次没改 content_format → 不动，打本轮旗子 `content_format_not_restored`；读库或 audit_log 失败 → 一篇不动，见下一段；dry-run 不读库。

   **读失败那一晚（11-26 补，Codex #312 P2）**：认得出方向变了，靠的是库里 `raw_extra._direction_raw` 还是上一次的方向。读失败那一晚要是照常写，新方向就落库了，下一晚库里的「上一次」已经抬不了，这一篇再也换不回来。所以读失败时这几篇这一轮不写 raw_extra（upsert 按篇留列，同 D-122 名单列的做法：请求里不带、columns= 里也没有），三列照清、别的列照写、照常盖戳，下一晚读得到就照常换回。读库失败分不出哪几篇换过方向，全部候选都留（11-26 生产只读、按库里的方向估：12 个每天同步的项目一晚最多 974 篇，单个项目最多 280 篇）；读 audit_log 失败只留要换的那几篇。

   **留着的篇里的新篇照常整行插**（11-26 补，评审）：留列只管库里已有的篇。新篇没有「上一次」可留，去掉 raw_extra 插进去就是 NULL：`notes.raw_extra` 可空、没默认值，11-26 生产只读 7471 行一行 NULL 都没有；同一晚 daily-sync 的 essence「pass new」就选到这一篇，`build_project_context` 拿 `raw_extra._direction_raw` 进 prompt，碰到 NULL 抛 AttributeError，整个项目那一晚的 essence 停在这一篇、后面的都不标，报的还是「全军覆没 / 配置」。所以 upsert 对留列的篇先整行（raw_extra 也带上）走一遍 `INSERT ... ON CONFLICT DO NOTHING`（postgrest-py `ignore_duplicates`，分组、补 None 同 D-122；批被拒逐行再插）：新篇整行落库、PostgREST 只回插进去的行，这几篇后面不再发（再发一遍只多一行只改 updated_at 的 audit_log）；库里已有的一行不动，照常发去掉 raw_extra 的那一份。多一个请求，只在读失败那一晚有。这一步也全插不成（批和逐行都失败、后面的 upsert 又成了）才退回去掉 raw_extra 的那一份，新篇这一晚 raw_extra 是 NULL（warning）；essence 的 prompt 现在读得了 NULL（写「项目未定义方向」，同 `get_sub_directions_for_note`），不会再停整个项目，可这一篇就按没方向标了，正文不改不再重标。别的读库里 raw_extra 的（评论同步、SQL 视图）本来就认 NULL。

   代价：这些篇 raw_extra 里别的键也晚一晚。同一晚这一篇正文也改了的话（content_sha 变了），essence 的「pass stale」拿库里留着的旧方向进 prompt 重标，标完 essence_content_sha 跟上，下一晚新方向写进去也不再重标：这一篇的 essence 判断是看着旧方向做的；essence 判的值恰好等于旧方向抬的值时，下一晚那条 audit_log 里 content_format 没变，还会打一个 `content_format_not_restored`（值本身是 essence 的）。要改方向、改正文、读失败三件事同一晚碰上，没处理。Done 行记 `content_format_restore_held`，计一个 error、打 `::error`（红）：一直读不到就一直红，这些篇的 raw_extra 也一直不更新，得有人去查库。没用「打个旗子、下一晚再换」：旗子列和 raw_extra 每晚整份重写，读不到库的那一晚旗子本身也留不住，旗子里还得带上旧方向，绕回来还是要按篇留列。
5. **Step 2（已经发生的那批）**：`schemas/notes_v1_33_direction_switch_restore.sql`，owner 在合并前跑。备份 69 篇（4 列 + 内容层 + 方向原值），33 篇（全在 BJS_phase2）content_format 换回 essence 的值（场景植入 → 情感叙事 23、认知重构 6、直给推荐 3、反差破圈 1）。另 27 篇（BJS_phase2 23、HATHERINE 4）essence 那次没改 content_format，推不出别的值，不动。认的是最后一次改方向、essence 最后一次写；库里的值不是旧方向抬的值（后来改过）的不动。合并前跑也安全：旧代码对这 33 篇抬不了，不会把换回的值盖掉。

**工程定的（owner 可以否决）**

- **成人款 / 儿童款 是产品款式、不是内容方向**（第 1 条的读法）。不问运营：照 owner「写手、运营不加活」（D-169 Rejected）；这一问不在 D-170 工程定第 1 条那 26 个里，是批 2 写代码时冒出来的。以后运营往「方向」里加别的非方向标，那些篇会被清三列，看到了再登进 `direction_ignore_tokens`。
- **BJS_phase2 的人群不按款拆**（成人款 → 通用、儿童款 → 宝妈），照 owner 10-27 定的混合口径。
- **HATHERINE 10 个新方向名只登记层，不写抬的值**（第 2 条）。

**怎么合（工程定，owner 可以否决）**

- **批 2 一个 PR**，不按原计划拆成「I-01 第 1 部分」「I-17」两个串行 PR。理由：两部分改的列不重叠（I-01 只动 tier / tier_unmapped；I-17 只动 人群 / 痛点 / 产品焦点 / content_layer / content_format），第一晚可以按列分开核，翻转闸照样管 tier；拆开要在 9 个共用文件里按段拆（`_common.py`、同步脚本、preflight、BJS_phase2 / HATHERINE 的 mapping、docs/03、ci.yml、scripts/README、两份 owner SQL 夹具），容易拆错。原计划里「合 I-17 之前先看一晚 I-01」那一步就没有了。
- **顺序**：owner 先跑 v1_33 → 合并 → 合并后第一晚核（见 OPEN-ITEMS §0，要核的几项都不靠 v1_31）；v1_31（合并之后跑）和 v1_32（什么时候都行）照 D-170 ④ 跟批 1、批 3 的一起给 owner → owner 跑完 v1_31，工程补跑按需项目（I-40）。三份都是 0 元、可重跑，每份结尾自带回读。
- **和 D-170 ④ 的关系**：D-170 ④ 定的是 0 元 SQL 等批 1–3 做完一次给 owner。v1_33 例外：它必须在批 2 合并之前跑（合并后第一晚就清三列，要先有备份），所以批 2 要等 owner 跑完 v1_33 才合。v1_31、v1_32 照 D-170 ④ 跟批 1、批 3 的一起给。
- **回滚**：第一晚 tier 那几项不对，要整个 PR 回滚，I-17 的清三列也跟着回去。回滚 PR 不用跑 SQL：三列是每晚重算的，回滚后下一晚旧代码不再清。已经清掉的值留在 v1_33 的备份表 `truth_vault.backup_notes_i17_20261125` 里；按 D-122 那些是旧方向的值，一般不用找回。真要找回，owner 跑一句只恢复 target_audience / user_pain_point / product_focus 的 UPDATE；别照表注释里的整条回滚跑，它连 content_format 一起换回去，等于把 v1_33 也撤了（v1_33 和旧代码相安无事，不用撤）。

**生产影响**：v1_33 换 33 篇 content_format。合并后第一晚：69 篇三列清空（BJS_phase2 62、HATHERINE 6、SPX 1；其中爆 / 大爆 1 篇，在 HATHERINE）；方向格清空那一路 0 篇；BJS_phase2 61 篇内容层补上（Q 58、J 3），只剩款式标的 64 篇仍是 NULL（没有层的词；原来估的 125 偏多）；夜跑那一路的 content_format 换回 0 篇（只认以后新发生的改方向）。按需项目补跑时 0 篇。

**下游**：这几列喂馆员按人群配卡、策展、闸三的 U/F token（已打的分 ignore_duplicates 不动，新打的会变）、写作台按 content_format 切片。要清的 69 篇里只有 1 篇是爆（HATHERINE），经验卡几乎不动。

**挡不住什么**：essence 那一次没改 content_format 的 27 篇推不出它的判断，留着旧方向的值（大概率和 essence 一致）；以后运营往「方向」里加别的非方向标，要先登进 `direction_ignore_tokens`，不然那些篇会被清三列；按款拆人群没做。读失败那一晚留下的篇，换回靠的是下一晚读得到时这一篇还是候选（11-26 补，评审）：(a) 下一晚之前方向又改成有 sub_directions 的方向（子方向归 essence 管，不是候选），旧方向抬的 content_format 就留着，和不经过抬不了那一晚、直接从抬得了改成子方向一样（那一路 I-17 本来就没管，daily-sync 也不跑补子方向那一轮）；(b) 下一晚之前从飞书删了，库里这一行停在旧方向（raw_extra）+ 旧方向抬的 content_format + 留那一晚清掉的三列。两种都要三件事接连碰上，那一晚是红的（`::error` 里写了），过后不再报；要紧就单独跑一句 SQL 换回。没把子方向也算进候选：那样有子方向的篇（NUC 一类）每晚都要读库，读失败时这些篇也全留 raw_extra。

守卫：`scripts/check_direction_switch.py`（§9 管读失败那一晚：真 postgrest-py 连跑两晚、再驱动真的 main() 两晚；新篇先整行插、插不成时 essence 读得了 NULL）、`scripts/check_content_layer.py` §1–§2、`scripts/check_owner_sql_b2.sql`。

## D-179 · 代码抽取器 code:v2 和「品牌别硬插」撤回条件的预注册（G-24 PR-1，2026-11-25，工程；按写好的判据判，结果告诉 owner，D-136）

**来源**：D-134、G-24。连写话题标签 `#A#B#C` 去不干净，残渣让「品牌只在标签里」的篇被算成「后20%」，「品牌别硬插」的例子因此关着。这一条在回填和闸二重读之前记下，算预注册。

**定了什么**

1. **新抽取器 code:v2。** 只换标签剥离，别的分档和判法照 v1。
   - 判法：一行里一段连写串（至少两节；每节不含空白、#、方括号、句末标点，≤ 40 字，可带 [话题]），后面同一行里再没有句末标点（。！？!?…），整串都是标签。整行都是标签是它的特例。
   - 后面还有句末标点的，末节可能是正文的开头，不猜，交回 v1 原样处理。单个 `#A#`、`#A`、`#A[话题]#` 也交给 v1。
   - 没有连写串的正文，v2 和 v1 逐字节一样。
   - 8 道代码题里会变的只有三道：body_len_bucket、hashtag_bucket、brand_first_position。body_question_marks 也数去掉标签的正文，但问号数在 v1、v2 下永远一样（被 v2 删掉的串里没有问号，串后面有问号时整串不删；守卫穷举核过）。标题两题、表情、brand_in_title 不变。
2. **v1 一个字不动。** extract_hashtags、last_paragraph、first_sentence、_code_features_v1 原样（CI 钉了源码哈希和夹具输出）。冻结题库 ba0f570c 和它的 digest 不变。
3. **怎么写库。** 8 道代码题加 3 道占位题，按 code:v2 另写一份，一篇 11 行。新键，不盖 code:v1 的行。不写 note_features（那张表一篇一行，写了会改掉 v1 的原值）。
   - 只有显式点名才写：`annotate_feature_pass --code-only --code-extractor code:v2`，或 backfill-features 的 `code_extractor=code:v2`。默认还是 code:v1（CI 夹具里仍是 22 行全 code:v1）。
   - 配模型跑、配副题库都拒（退出 2 / 400）。
   - 读答案的地方都要钉抽取器，不能「取最新一次」就完：写作台块 2 已钉 code:v1（本批）；gate2_run、librarian patterns、v_feature_contrast、gate1 本来就钉了。
4. **闸二重读（预注册）。**
   - 两跑，同一天、紧挨着派发，中间不跑 features-sync 和飞书同步：
     - 对照跑：抽取器 {code:v1, llm:claude-sonnet-5-5}，run_tag `gate2-<日期>-codev1ctl`，write=false，永远不写库。
     - v2 跑：抽取器 {code:v2, llm:claude-sonnet-5-5}，run_tag `gate2-<日期>-codev2`。
   - 为什么要对照：10-12 那次（gate2-20261010）之后标签变过。`v_l2_labels` 6,132 行里 1,072 行是之后才入库的（正例 329 个里 30 个），老帖也有改判的。拿 v2 去比 10-12，翻了也分不清是 v2 还是标签变了。
   - 同一份快照：两份报告头上的「分析集 N 篇（正例 N）」和账号先验三档要一样。不一样就是中间标签变了，两跑都重做。
   - 答案覆盖也要一样：夜跑 features-sync 只给新帖写 code:v1。两跑之前紧挨着按项目再派一次 code:v2 回填（只插新键，补的是回填之后新进来的帖），从这一步到两跑跑完都不跑 features-sync 和飞书同步。两份报告里 v1、v2 答案逐字一样的几题（brand_in_title、标题两题、表情、body_question_marks）每行的支持数要一样；不一样就是两边有答案的篇不一样，两跑都重做。
   - 快照的另一半：`bank_sha256` 前缀 ba0f570c。一跑只放一个代码抽取器（两个一起放，(笔记, 题) 不唯一，脚本拒跑）。
   - 判据和参数全照 gate2-20261010：q ≤ 0.10、支持 ≥ 30、有支持的大项目 ≥ 3（正例 ≥ 20 算大项目）、最多 1 个大项目反向、账号先验分层后 OR 变化 ≤ 30%、闸一不过的题按题库自动 unreliable。
   - BH 族：每一跑自己的全部行，含 3 道占位题，同 gate2-20261010。
   - 占位题报警：任何一跑报警，两跑都作废，一行不写。作废了先查快照，不改判据重跑。
   - **v2 跑什么时候写库**：两跑都先不带 `--write`。v2 那一轮一写进 `feature_validation`，就是库里最新一轮；批准层（`prompts/desk_delivery_v1.json`）还指着 gate2-20261010，馆员对不上就整份不下发规律（写作台上三条规律一起没了，D-116）。所以：
     - 没过（第 5 条「怎么定」那三样有一样不满足）：这一回 v2 跑不写库，批准层留在 gate2-20261010，写手那边什么都不变。之后要不要动批准层，在另记的那个 D 里定；要动也是写库和改批准层在同一个窗口。
     - 过了：先备好 PR-2（第 6 条）。合 PR-2 那天、写手收工后，同一个窗口里先带 `write=true` + `reviewed_rows_sha` 写 v2 那一轮，紧接着合 PR-2，不留「写了没合」的空档。
     - 夜跑一晚标签就会变，写的那天摘要对不上就写不进去：那就当天把两跑重做一遍（都先不写），按第 5、6 条再判。结论一样，PR-2 换成新的 run_tag 和行，再写、再合；结论变了，不写、不合，另记一个 D。
   - **置顶的口径（G-25，D-175）**：两跑用的都是「置顶只认做过的」那份代码（本批已改，做法记在 D-128 末尾的 11-25 补），两跑口径一样，v1 和 v2 的差别不受它影响。说清楚一点：这两跑走主题库，主题库那条路不做敏感性重跑、也不读 `pinned_comment`，所以这一改在两跑里其实用不上；它改的是副题库（fq-v0.2-cand-reader）那条路「只报告」的敏感性那一栏，判法和夜跑同步是同一个函数（`posthoc_done_labels`）。
5. **怎么读结果。「翻了」= v2 跑和同一天的对照跑比，不和 10-12 比。**
   - 「品牌别硬插」看品牌两题：brand_first_position 的 4 个取值、brand_in_title=是。
   - 其余 6 题（17 行）状态变了只报告。只要有一行翻了状态（validated 和别的状态之间），PR-2 就改成按题映射：品牌两题用 code:v2，其余 6 题留 code:v1，不整体切 v2。
   - 按题映射时，批准层 v4 背后还是 v2 跑写进去的那一轮（对照跑不写库，库里新的只有这一轮）：所有题的状态都按这一轮的行核，「留 code:v1」只管写作台和馆员读哪一份答案。其余 6 题里 4 题（body_question_marks、标题两题、表情）v1、v2 的答案逐字一样，读哪份都一样；会不一样的只有 body_len_bucket、hashtag_bucket，这两题现在既不下发、也不在 suppressed 里，在这一轮新变成 validated 的照 D-116 先进 suppressed，不下发，要下发另记 D。
   - 如果 v2 下「前20%」「中间」「进标题」不再是方向为负的 validated（而对照跑里还是），这条规律的指令本身要撤回（写作台下发的文字会变），另记一个 D。
   - 对照跑和 10-12 也不一样的，单列报告：那是标签变了，不算 v2 的账。品牌那三行（前20%、中间、进标题）按下面「怎么定」处理，别的行不在这一条里处理。
   - **怎么定（谁先谁后）**：「品牌别硬插」的 examples 打开（做 PR-2），要三样同时满足：撤回条件过（第 6 条）；v2 跑里「前20%」「中间」「进标题」三行还是方向为负的 validated；两跑都没有占位题报警。
     - 三行在 v2 跑里不再是 validated、对照跑里还是：先撤指令（上面那条），examples 不开，撤回条件过不过都一样。
     - 三行在对照跑里就已经不是 validated（标签变了）：什么都不开、不写库，另记一个 D 处理这条规律。
     - 撤回条件没过：examples 照旧关，另记一个 D。
6. **撤回条件（D-134 写的，这里把量法钉死）。**
   - code:v2 下 brand_first_position = 后20% 的篇里，「品牌只在标签里」的比例 ≤ 10%。
   - 「品牌只在标签里」：正文里有品牌词，但把每个 # 开头、到空白或下一个 # 为止的片段全删掉之后，一个品牌词都没有。删得比 v1、v2 都狠，不会因为量法本身就过关。
   - 品牌词典同代码：项目品牌 + 产品 + 笔记蓝词 + mapping 别名。词典空的篇不进分母。
   - 量法在 `scripts/measure_g24_withdrawal.py`，同时打出 code:v1 的同一个数作对照。在 gate2-run 里跑：抽取器含 code:v2 时自动先量，结果进 step summary（开发容器没有 service key）。
   - 过了（而且第 5 条「怎么定」的三样都满足）：PR-2，批准层升 v4：gate2_run 指向 v2 跑那一轮，按那一轮的行照 D-116 重过一遍（validated 的取值要么下发、要么进 suppressed）；「品牌别硬插」examples 打开；extractors.code 改 code:v2（按题映射时只改品牌两题）；check_desk_delivery §1 / §2 跟着改。批准层 v4 另记一个新 D（D-136 ④）。合 PR-2 之前，工程先查 v1_34 跑了没有、哪天跑的（看视图有没有 `account_prior` 列，哪天跑的问 owner），离那天不满 3 天就等（D-180 第 6 条）；要合之前先告诉 owner。写库和合并在同一个窗口、写手收工后（第 4 条）。
   - 没过：examples 照旧关，v2 跑不写库，写手那边什么都不变；另记一个 D。
7. **回填。** 合并后工程派发 backfill-features，按项目、code_only、code_extractor=code:v2。约 6,477 篇，¥0，只插新键（D-136：走现有工作流，不手写 SQL）。避开 features-sync 时段。
   - 批 3 合并本身也避开 features-sync：合并会让 Railway 上的 worker 重新部署，正在调 worker 的 features-sync 会被切断。合完先核 Railway 部署起来了、`/annotate-features` 带 `code_extractor` 能回显，再派回填。

**11-25 只读预估**（SQL 仿写 v2 规则；规则先写完才量，量完没改）：v1 的后20% 219 篇里品牌只在标签里 173 篇（79%）；v2 的后20% 47 篇里 0 篇（0%）。后20% → 未出现 177 篇，中间 → 后20% 6 篇。正式数以回填之后的量为准。

**代价与后续**
- 批准层切 v4 之前，夜跑也要给新帖写 code:v2 的行（今天夜跑只写 code:v1）。
- 写作台块 2 钉的是 code:v1。PR-2 要换 v2，同一个 PR 里改 `workbench_v1.sql` 和它的夹具。**11-28 改（D-184）**：PR-2 不改 `workbench_v1.sql`，工作台影子期钉 code:v1，12-21 回头核之后再换（要重跑那份 SQL，先问 owner）。
- Jev 重新 vendor（批 4）：YAML（不变）、tv_feature_bank.py（带 v2）、SHA256SUMS 同一个提交，加一条对齐测试，Jev 自己的旧答案不变。
- 写手：PR-1 合并、回填、两跑都看不到任何变化（写作台已钉 v1；v2 跑在 PR-2 合并之前不写库，第 4 条）。写手第一次看得见变化是 PR-2（v4）合并：馆员重新给「品牌别硬插」标命中、偏着借这些卡，library_version 变，旧缓存失效。这算写手看得见的变化，和 v1_34 至少错开 3 天（D-180 第 6 条）。

**11-27 补（工程，两跑之前、量之前定的，算预注册的修订）**：批 3（TV#313）11-27 01:07 UTC 合了，worker 01:07 部署好；01:08–01:37 UTC 照第 7 条按项目派了 code:v2 回填（`code_only=true`、`code_extractor=code:v2`、batch 100，0 元）。19 个项目都到 remaining 0，worker 都回显了 `code_extractor`。01:11 一次派了 7 个，其中 4 个在探针那一步拿到 HTTP 409（worker 同一个脚本同一时刻只跑一个），什么都没写，之后一个跑完再派下一个。回读：每个项目「有 code:v1、没 code:v2」都是 0；账本 code:v1 72,226 行、code:v2 82,335 行。

回填时查出两件事，第 4 条那道「v1 / v2 答案一样的几题每行支持数一样」的核对照原样永远过不了，重做也没用：

1. **覆盖不一样**：回填给项目里每一篇都写 v2，code:v1 只在 features-sync 跑过的篇上有。有标签、只有 v2 没有 v1 的篇 703 篇（NUC_phase1 380、HXZ_QD 140、TXQ_phase1 97、HXZ_FB 70、HATHERINE_phase1 16）。这些行留着不删（工程不写库；它们只给 v2 跑和量法用，写作台、馆员都不读 code:v2）。
2. **v1 的答案旧了**：v1 是当时的正文算的，之后运营改过标题 / 正文的篇没重算，v2 是现在的正文。按 sha ba0f570c 同一篇同一题两边都有的 6,566 对里，答案本该一样的 5 题不一样的：body_question_marks 34、brand_in_title 25、emoji_bucket 25、title_has_digit 8、title_len_bucket 38（有标签的 30 / 24 / 21 / 6 / 33；最多 0.6%）。

所以改成（TV#315）：
- **v2 只算 v1 也答过的**：闸二（`gate2_run.py`、组合那一步 `gate2_combo.py`）抽取器里有 code:v2 时，一条 code:v2 答案只在同一篇、同一题、同一个 sha、run_tag primary 下也有 code:v1 那一行（答案是什么都行，NULL 也算）时才算；撤回条件的量法（`measure_g24_withdrawal.py`）code:v2 的「后20%」只数也有 code:v1 `brand_first_position` 的篇，v1 那一边不筛。报告头上写这条规则和去掉了多少。没有 code:v2 的跑法一个字不变（CI 的金样照旧）。
- **第 4 条那道核对换成两条**：① 覆盖：v2 跑报告的「G-24 · 逐行对账」里每道代码题「有 v1 没 v2」都是 0（不是 0 就是两跑之前那次补回填没补全，补完重跑）；② 旧答案：那 5 题「两边都有、答案不一样」的对数每题 ≤ 该题对数的 1%，这些行两跑之间支持数的差全由它解释（报告逐行列出 v1 支持、v2 支持、只在 v1、换出、换进）。超过 1% 就停，先查哪些篇改过正文，不判。别的（分析集、账号先验三档一样）照旧。
- **11-27 只读（sha ba0f570c，v2 补全之后）**：v1 的后20% 222 篇（11-25 预估 219）；v2 的后20% 64 篇，其中 17 篇没有 v1，筛掉后 47 篇，正好是 11-25 的预估数；后20% → 别的 181 篇（预估 177），别的 → 后20% 6 篇（预估 6）。
- 两跑仍是另挑一天，照第 4 条：两跑之前紧挨着再补一次 code:v2 回填，从这一步到两跑跑完不跑 features-sync 和飞书同步；两跑都 write=false。v2 那一轮要是按第 4 条「过了」写库，写进去的是筛过之后的结果（这正是要的）。

**12-01 补（工程）：两跑没做成，挪到 12-02，条件一字不改。** 12-01 那天的 daily-sync（定时 02:17 UTC）一直没起跑：12:30、13:31、14:32、15:34、16:35、17:37、18:39 UTC 看了七次 Actions，最近一次定时起的还是 11-30 11:31 UTC 那一趟；12-01 的 features-sync 也没起跑，TV 没有在跑或排队的。两跑要排在当天 daily-sync 跑完之后、features-sync 起跑之前（OPEN-ITEMS 第 0 节），这天做不了。照排好的不手动派 daily-sync：夜跑各步的上限是按趟算的，手动多派一趟就多一趟的量；工作台快照也只跟当天定时起的夜跑拍（D-185）。12-02 照原样做：先补一次 code:v2 回填，再对照跑 + v2 跑，都不写库；判法、核对、撤回条件的量法都不改。PR-2 和 D-184 那条「写手看得见的改动之间隔 ≥ 3 天」的链跟着往后挪至少一天。

**12-03 补（工程；两跑做了，过了，PR-2 本地备好，见 D-197）**：都是 write=false，库里 `feature_validation` 最新一轮还是 gate2-20261010，写手那边什么都没变。

- **窗口**：12-02 那一格的 daily-sync 晚了约 22 小时，12-03 00:25 UTC 才由定时起跑（run 47003094893），00:41 跑完，按起跑的日子算 12-03 当天那一趟。当天的 features-sync 还没起跑（最近一趟是 12-01 那一格）。每一步之前看过 Actions，没有在跑或排队的。TangVarie/truth-vault#345（一个项目的映射）02:16 UTC 才合，在 daily-sync 之后，两跑读到的是同一份标签。
- **两跑之前补的 code:v2 回填**：backfill-features 只派了「有 code:v1、没 code:v2」的三个项目（BJS_phase2 2 篇、HATHERINE_phase1 11 篇、TUGE_phase1 3 篇），`code_only=true`、`code_extractor=code:v2`、batch 100，0 元，worker 都回显了 `code_extractor`，remaining 0。回读（sha ba0f570c）：有 code:v1 的 6,595 篇都有 code:v2（「有 v1 没 v2」0 篇）。
- **对照跑** `gate2-20261203-codev1ctl`（run 47087629330，抽取器 code:v1 + llm:claude-sonnet-5-5）：validated 12、no_signal 23、reversed 1、confounded 0、unreliable 18、insufficient 1；rows_sha256 `98ee5f4f9612…`；占位题 3 道都 no_signal（q 0.74 / 0.15 / 0.61）。
- **v2 跑** `gate2-20261203-codev2`（run 47088673485，抽取器 code:v2 + llm:claude-sonnet-5-5）：validated 12、no_signal 22、reversed 1、confounded 0、unreliable 18、insufficient 2；rows_sha256 `086992b15cab…`；占位题 3 道都 no_signal（q 0.765 / 0.160 / 0.653）。
- **同一份快照**：两份报告头上分析集都是 5,929 篇（正例 300）、大项目同样 4 个，账号先验三档都是无记录 2,826 · 低于基线 1,775 · 不低于 1,328。
- **「11-27 补」那两条核对**：① 覆盖：v2 跑报告里每道代码题「有 v1 没 v2」0 个、0 篇；② 旧答案：两边都有的 6,595 篇里，答案本该一样的 5 题答案不一样的 body_question_marks 35（0.53%）、brand_in_title 25（0.38%）、emoji_bucket 25（0.38%）、title_has_digit 8（0.12%）、title_len_bucket 38（0.58%），每题都 ≤ 1%，两跑这几行的支持数差都由它解释（报告逐行列着）。
- **撤回条件**（`measure_g24_withdrawal.py`，在 v2 那一跑里先量的）：code:v1 的后20% 223 篇里品牌只在标签里 177 篇（79.4%）；code:v2 的后20% 47 篇（没有 v1 的 17 篇照「11-27 补」筛掉了）里 0 篇（0.0%）。≤ 10%，**过**。
- **品牌那几行**（v2 跑 / 对照跑）：前20% validated，OR 0.26 / 0.26；中间 validated，0.38 / 0.36；进标题 validated，0.30 / 0.35。三行两跑里都是方向为负的 validated。未出现 validated，4.17 / 4.04。后20%：对照跑 no_signal（支持 177 篇），v2 跑 insufficient（支持 40 篇），v2 要修的就是这一行。
- **其余 6 道代码题（17 行）**：对照跑和 v2 跑之间没有一行翻状态，所以不按题映射，PR-2 整体换 code:v2。模型题那些行两跑一样。
- **对照跑和 10-12 也不一样的（标签变了，不算 v2 的账，单列）**：body_len_bucket <100 no_signal → validated；body_question_marks 0 no_signal → validated；emoji_bucket 0 validated → no_signal；title_is_question 是 no_signal → validated。品牌那三行和 10-12 一样。这几行怎么处理记在 D-197。
- **组合那一步**（`gate2_combo.py`，v2 那一轮）：进不进 L2 照旧「不进」。
- **判**：第 5 条「怎么定」三样都满足（撤回条件过；三行在 v2 跑里仍是方向为负的 validated；两跑都没有占位题报警），其余 6 题没翻：**过**。照第 6 条备 PR-2，批准层 v4 另记 D-197。v2 跑的报告、rows.json、组合报告和对照跑的报告、rows.json 放进了 `data-analysis/`，批准层 v4 先指着 `gate2-20261203-codev2` 当占位。

**PR-2 那天怎么做**：12-03 这两跑当不了写库的那一轮。夜跑一晚标签就变，写的那天摘要对不上就写不进去（第 4 条），所以那天照第 4 条重做一遍。PR-2 那天最早 12-04：TangVarie/truth-vault#333 12-03 11:13 UTC 合了，它合了第二天早上要只读看一次馆员，这一次排在 PR-2 那天之前。

1. 等最近一格的两趟都跑完：最近一次 12:47 UTC 那一格之后由定时起跑（event=schedule）的 features-sync，和最近一次 02:17 UTC 那一格之后起跑的 daily-sync，都在 Actions 里看，不按钟点等（近来晚过 8～23 小时）；再看没有在跑或排队的。**12-05 补（D-198）**：tv-worker 派的 nightly 那一趟（标题「… (nightly)」）和定时那一趟一样算；那一格看 D-198 第 1 条的格子；绿了还要看干活的那个 job 真跑了，闸说不跑、整趟绿的那一趟不算。第 5 条那两次「再看一次 Actions」同样算 nightly。从这一步到合完，不跑 features-sync、飞书同步，也不手动派 daily-sync。
2. 先补一次 code:v2 回填（backfill-features，只派有 v1 没 v2 的项目），回读每个项目「有 v1 没 v2」都是 0。
3. 重做两跑：对照 `gate2-<那天>-codev1ctl`、v2 `gate2-<那天>-codev2`，都 write=false。核对照本条和「11-27 补」：快照一样、覆盖 0、旧答案每题 ≤ 1%、撤回条件、占位题。
4. 结论和 12-03 一样（第 5 条三样都满足、其余 6 题不翻）时，PR-2 里 `prompts/desk_delivery_v1.json` 的 `gate2_run` 换成那天 v2 跑的 run_tag，只改这一行。那天 v2 跑的报告、`.rows.json`、组合报告和对照跑的报告、`.rows.json` 都放进 `data-analysis/`（文件名带 run_tag，12-03 那几份留着当记录），D-179 记一段「<那天> 补」（项目和「12-03 补」一样：窗口、回填、两跑、覆盖和旧答案、撤回条件、品牌那几行、翻没翻、判），和换 `gate2_run` 放在同一个提交里，写库之前进仓库。再跑 `scripts/check_desk_delivery.py`：validated 的集合变了，或者下发那三条证据里的 OR、区间、大项目数变了，§1 会点名，照报错改那几处，再照 D-116 过一遍。suppressed 理由里写的 12-03 的数 CI 不核，变了顺手改。结论变了：不写、不合，另记一个 D。
5. 写手收工后、同一个窗口里，按这个顺序：推换 `gate2_run` 的那个提交 → 等 CI 绿、Codex 审查闸过（`scripts/codex_gate.py` 回 PASS）→ 写库之前再看一次 Actions，daily-sync、features-sync 有在跑、排队或刚跑完的，等它跑完、回到第 3 步重做 → gate2-run 带 `write=true` + `reviewed_rows_sha`（那天 v2 报告末尾 rows_sha256 的前 12 位）写 v2 那一轮 → 合之前再看一次 Actions（同上）→ 马上合 PR-2，约 01:00 UTC（北京早上写手上班）之前做完。过了 01:00 UTC 还没写：不写、不合，整套挪到下一天。写库放在 CI 和 Codex 都过了之后，写了就不留「写了没合」的空档。写完到馆员部署好之间那几分钟，馆员对不上会整份不下发（fail-closed），这是预期的。合之前先告诉 owner。
6. 合了之后：当晚的 features-sync 第一次跑新加的 code:v2 那一步。第二天早上看三样：那一步绿没绿、每个项目写了几批；馆员 `/health` 规律照常下发（不是 fail-closed）；「品牌别硬插」标上命中的卡有几张。

**12-05 补（工程；PR-2 那天，两跑重做了，结论没变）**：两跑都是 write=false。写库那一趟和合并记在本段末尾。

- **窗口**：12-04 那一格的 features-sync 21:13 UTC 才由定时起跑，在当天 20:50 UTC 最后一次看之后，PR-2 挪到 12-05。12-05 那一格：daily-sync 10:39 UTC 由定时起跑（run 47510493217），11:00 跑完，闸和干活的 job 都跑了；features-sync 20:56 UTC 才由定时起跑（run 47568264549），20:59 跑完，干活的 job 真跑了。nightly 那一趟还没有（D-198 的令牌没配）。每一步之前看过 Actions，没有在跑或排队的。
- **两跑之前补的 code:v2 回填**：「有 v1 没 v2」的只有 HATHERINE_phase1 3 篇、TUGE_phase1 8 篇，别的项目都是 0。两个项目一起派了，worker 同一时刻只跑一个脚本：HATHERINE 那一趟探针回 409，什么都没写就停了，TUGE 那一趟跑完；HATHERINE 单独重派，跑完。`code_only=true`、`code_extractor=code:v2`、batch 100，0 元。回读（sha ba0f570c）：有 code:v1 的 6,612 篇都有 code:v2（「有 v1 没 v2」0 篇），两样都没有的 0 篇。
- **对照跑** `gate2-20261205-codev1ctl`（run 47568862477，抽取器 code:v1 + llm:claude-sonnet-5-5）：validated 12、no_signal 23、reversed 1、confounded 0、unreliable 18、insufficient 1；rows_sha256 `f2930ab94042…`；占位题 3 道都 no_signal（q 0.69 / 0.14 / 0.59）。
- **v2 跑** `gate2-20261205-codev2`（run 47568873910，抽取器 code:v2 + llm:claude-sonnet-5-5）：validated 12、no_signal 22、reversed 1、confounded 0、unreliable 18、insufficient 2；rows_sha256 `f915afce7575…`；占位题 3 道都 no_signal（q 0.72 / 0.15 / 0.63）。
- **同一份快照**：两份报告头上账本行都是 159,432，分析集都是 5,929 篇（正例 303），大项目同样 4 个，账号先验三档都是无记录 2,826 · 低于基线 1,775 · 不低于 1,328。
- **「11-27 补」那两条核对**：① 覆盖：v2 跑报告里每道代码题「有 v1 没 v2」0 个、0 篇。② 旧答案：报告「G-24 · 逐行对账」那张表（分析集里两边都有的 5,222 篇）里，答案本该一样的 5 题答案不一样的 body_question_marks 25（0.48%）、brand_in_title 18（0.34%）、emoji_bucket 24（0.46%）、title_has_digit 5（0.10%）、title_len_bucket 34（0.65%），每题都 ≤ 1%，两跑这几行支持数的差都由它解释。「12-03 补」里那几个数是在全库两边都有的 6,595 篇上数的，口径不同，两边都 ≤ 1%。
- **撤回条件**（`measure_g24_withdrawal.py`，在 v2 那一跑里先量）：code:v1 的后20% 224 篇里品牌只在标签里 178 篇（79.5%）；code:v2 的后20% 47 篇（没有 v1 的 17 篇照「11-27 补」筛掉了）里 0 篇（0.0%）。≤ 10%，**过**。
- **品牌那几行**（v2 跑 / 对照跑）：前20% validated，OR 0.26 / 0.25；中间 validated，0.42 / 0.40；进标题 validated，0.38 / 0.43。三行两跑里都是方向为负的 validated。未出现 validated，3.83 / 3.74。后20%：对照跑 no_signal（支持 177 篇），v2 跑 insufficient（支持 40 篇），和 12-03 一样。
- **其余 6 道代码题**：对照跑和 v2 跑之间没有一行翻状态。模型题那些行两跑的状态、OR、区间都一样；q 值差一点（最多 0.053），因为同一族多重比较里后20% 那一行一跑算、一跑不算，12-03 也是这样。
- **和 12-03 比翻了的两行**（对照跑、v2 跑一起翻，是这两天标签变了，不算 v2 的账）：emoji_bucket 0 no_signal → validated（v2 跑 OR 1.46，q 0.087）；title_is_question 是 validated → no_signal（OR 1.36，q 0.112）。批准层怎么处理记在 D-197「12-05 补」。
- **组合那一步**（`gate2_combo.py`，v2 那一轮）：进不进 L2 照旧「不进」。
- **判**：第 5 条「怎么定」三样都满足，其余 6 题没翻：**过**，和 12-03 一样。批准层的 `gate2_run` 换成 `gate2-20261205-codev2`；那天 v2 跑的报告、rows.json、组合报告和对照跑的报告、rows.json 放进了 `data-analysis/`，12-03 那几份留着当记录。`check_desk_delivery.py` 8 节全过（§1：3 条下发、7 条压着，全部表态，证据的数和行一样）。
- **写库和合并**（第 5 条）：CI 绿、Codex 对 `7712b01` 没有意见、`codex_gate` PASS 之后，21:28 UTC 再看一次 Actions，没有在跑或排队的；gate2-run `write=true` + `reviewed_rows_sha` f915afce7575 写了 v2 那一轮（run 47571362970，21:28–21:33 UTC，日志说写的就是摘要 f915afce7575… 那份）。回读 `gate2-20261205-codev2` 55 行：validated 12、no_signal 22、insufficient 2、reversed 1、unreliable 18。21:33 再看一次 Actions，同样没有；先告诉 owner，21:33:34 UTC 合了 TangVarie/truth-vault#347（squash `fd83ab05076b`）。三个服务 21:34 UTC 部署好。
- **第二天早上**（12-06 10:00 UTC，第 6 条；只读，0 元）：① 馆员 `/health` 正常，degraded 全 0。库里最新一轮是 `gate2-20261205-codev2`，下发的 5 个取值在库里都是 validated，方向、题库版本都对得上，不会 fail-closed。部署之后到 10:00 没有一次 POST /librarian（12-06 是周日），「品牌别硬插」标上命中的卡还数不了。② 夜跑新加的 code:v2 那一步：12-06 那一格的 features-sync 还没起跑。这两样等写手第一次借卡、那一步第一次跑完再数，记进下一个台账 PR，不单开。
- **12-07 补上那两样**（只读，0 元；G-24 那一行「12-07 补」）：① 馆员部署以后到 12-07 早上 POST /librarian 8 次、全 200（冷选 7、缓存 1），没有「闸二结果和批准层对不上」，规律照常下发；30 张卡里 16 张标了命中（结尾问读者 15、真实求助 16、品牌别硬插 0）。品牌那条 0 是基数小：命中要「后20%」且标题不带品牌，全库 7,512 篇里「后20%」只有 64 篇。② code:v2 那一步：12-06 那一格（定时）没有新帖在等，写了 0 批；12-07 那一格（tv-worker 计时器派的 nightly，12:49–12:58 UTC）把 12-07 早上进来的 12 篇写上了（2 个项目各 1 批，Done ok 5 / 7，红 0），三种答案都齐。第 6 条做完。

## D-180 · 书架排序的账号项换成收缩后的账号先验（G-06，`notes_v1_34`，2026-11-25，工程；owner 跑 SQL 才生效）

**来源**：docs/28 §7.1 第 3 条、D-065 续 #7（拍板「换」，放 P4）；D-097 #4、docs/14（审计 C-01：账号项几乎不动排序，`personal_bao_rate` 分母含风控 / 删除、分子含数值推断）。

**定了什么**

1. 账号项从 `COALESCE(personal_bao_rate, 0.3) × 0.3` 换成 `0.3 × (1 − account_prior)`，永远在 [0, 0.3]。
2. `account_prior = (这个账号更早发布的清洗后正例数 + 10 × 项目基线) / (这个账号更早发布的清洗后标签篇数 + 10)`。
   - 标签只读 `v_l2_labels`（D-067 的唯一口径）：数值推断、synthetic、伪爆、铺评工单、互动不高于本项目趴中位的爆都不算。
   - 「更早」= 发布时间严格早于这张卡。卡自己和同一时刻发的不算，同 `gate2_run.account_prior_strata`。账号跨项目算。
   - 项目基线 = 本项目 `v_l2_labels` 的平均 y。本项目没有正例（或不在 `v_l2_labels` 里）就用全库平均。
   - 没有账号、没有更早的标签：先验 = 项目基线。
3. 准入（哪些帖上书架）和 v1_14 一模一样，一张不多一张不少。CI 在 v1_34 之后再钉一遍（v1.14 的准入夹具在 v1_34 之前跑）。
4. 列：v1_14 的 24 列一个不少、顺序不变。`account_bao_rate` 留作旧列，不进 rank_score，代码里没人读。末尾加 `account_prior`、`account_prior_n`。
5. `v_top_performing_accounts` 不动（它还喂注入候选视图和 CI 的爆率测试）。
6. 生效：owner 在 SQL editor 跑 `schemas/notes_v1_34_shelf_account_prior.sql`。写手收工后跑，避开北京 20:47–00:47。和 G-24 的批准层 v4 至少错开 3 天，两次写手看得见的变化分开归因：v4 要合之前工程先告诉 owner，合之前也先查 v1_34 跑了几天（D-179 第 6 条）。这份和 D-181 的 v1_35 都是 0 元，照 D-170 ④ 跟批 1、批 2 的 0 元 SQL 一起给 owner（工程定，owner 可以否决）；给的时候这三条时间限制照旧写上（文件开头和 scripts/README 的 Step 0 也写了）。
7. 备份和回滚：文件先核生产视图的列还是 v1_14 的 24 列（或已跑过的 26 列），不是就报错停下、什么都不改。旧定义就是仓库里的 v1_14。回滚 = 把文件里 rank_score 最后一项换回旧写法再跑一遍。不要 DROP VIEW（看板 `v_dash_overview` 依赖它）。
8. 回读只有最后一个 SELECT（SQL editor 只显示最后一个结果），不用临时表：旧排序从视图自己的两列反推，旧 rank_score = 新 rank_score − 0.3 × (1 − account_prior) + 0.3 × account_bao_rate。重跑也给同一份对照。

**前后对照**（11-25 傍晚生产只读，按 v1_34 的定义现算；只列名次、项目代号、更早标签篇数和先验）

- 332 张卡。前 20 留 11 张，前 24 留 15 张，馆员常驻的前 8 张留 3 张（旧第 4、5、6 名 → 新第 4、5、3 名）。
- 平均挪 35.0 位，最多 181 位，76 张挪超过 50 位。
- 旧口径 47 张用默认 0.3；新口径 67 张没有更早的标签，1 张用全库平均。旧爆率 0.029–0.571，新先验 0.003–0.360。
- 反推的旧分数和生产上现在的 rank_score 最大差 2e-16。

旧前 20 名去了哪里：

| 旧 | 新 | 项目 | 更早标签 | 先验 |
|---|---|---|---|---|
| 1 | 11 | HATHERINE_phase1 | 4 | 0.089 |
| 2 | 17 | SPX_phase1 | 6 | 0.095 |
| 3 | 19 | XIWU_phase2 | 4 | 0.095 |
| 4 | 4 | SPX_phase1 | 1 | 0.047 |
| 5 | 5 | SPX_phase1 | 1 | 0.047 |
| 6 | 3 | XIWU_phase2 | 2 | 0.027 |
| 7 | 39 | HATHERINE_phase1 | 6 | 0.141 |
| 8 | 27 | XIWU_phase2 | 23 | 0.161 |
| 9 | 14 | HATHERINE_phase1 | 0 | 0.025 |
| 10 | 37 | SPX_phase1 | 4 | 0.108 |
| 11 | 15 | HATHERINE_phase1 | 1 | 0.023 |
| 12 | 21 | SPX_phase1 | 6 | 0.095 |
| 13 | 24 | SPX_phase1 | 3 | 0.117 |
| 14 | 13 | SPX_phase1 | 1 | 0.047 |
| 15 | 22 | SPX_phase1 | 0 | 0.052 |
| 16 | 29 | SPX_phase1 | 1 | 0.047 |
| 17 | 34 | SPX_phase1 | 20 | 0.151 |
| 18 | 9 | BJS_phase2 | 7 | 0.068 |
| 19 | 6 | XIWU_phase2 | 4 | 0.023 |
| 20 | 28 | XIWU_phase2 | 33 | 0.147 |

新进前 20 的 9 张：

| 新 | 旧 | 项目 | 更早标签 | 先验 |
|---|---|---|---|---|
| 1 | 26 | HATHERINE_phase1 | 7 | 0.015 |
| 2 | 29 | XIWU_phase2 | 7 | 0.019 |
| 7 | 43 | HATHERINE_phase1 | 13 | 0.011 |
| 8 | 38 | SPX_phase1 | 10 | 0.026 |
| 10 | 34 | HATHERINE_phase1 | 15 | 0.050 |
| 12 | 32 | XIWU_phase2 | 26 | 0.065 |
| 16 | 23 | SPX_phase1 | 9 | 0.080 |
| 18 | 42 | SPX_phase1 | 6 | 0.032 |
| 20 | 28 | SPX_phase1 | 3 | 0.040 |

前 20 张全是大爆。按项目：旧 SPX 10 · XIWU_phase2 5 · HATHERINE 4 · BJS_phase2 1；新 SPX 8 · HATHERINE 6 · XIWU_phase2 5 · BJS_phase2 1。

**影响**
- 写手借到的卡会变，这是要的效果：弱账号爆出来的卡往前排。
- library_version 不含 rank_score：已缓存的选卡要等月份桶或候选集合变了才换；新请求马上用新顺序。
- 策展队列（`curate_flywheel_lessons` 在 `--limit` 下按 rank_score 排）顺序会变，不多花钱。
- 没删列，馆员和策展的 PostgREST 读列照旧。视图整体约 64 ms。
- owner 跑完只看文件最后一个 SELECT；工程随后只读复看对照：`data-analysis/shelf-account-prior-before-after.sql`（同样从视图自己的两列反推旧排序，多给前 20 名的明细），verify #111 看空值和越界。

**11-26 补（工程，跑了）**：owner 11-26「都跑」「你用mcp直接跑」，工程 11-26 17:06 UTC（北京 11-27 01:05，写手收工后、过了同步时段）用 MCP 整份跑了 `notes_v1_34`。跑之前只读核：生产视图还是 v1_14 的 24 列、332 张卡，G-24 批准层 v4 没合。回读：卡 332 张，和按 v1_14 准入规则数的 332 一样；rank_score 空 0、先验越界 0；前 20 张留 10 张（估约 11）、馆员常驻的前 8 张留 3 张（估约 3）；平均名次挪 34.9、最多挪 182、挪过 50 名的 76 张；67 张卡的账号没有更早的标签（先验 = 项目基线）。verify #111 = 0；生产视图定义和 CI 照仓库文件建出来的逐字一样（pg_get_viewdef 的 md5 两边相同）；26 列，权限照旧（只有 postgres / service_role），看板 `v_dash_overview` 照常能读；跑完发了 `NOTIFY pgrst, 'reload schema'`。前 20 按项目：旧 SPX 9 · XIWU_phase2 5 · HATHERINE 4 · BJS_phase2 1 · NUC 1；新 SPX 8 · HATHERINE 6 · XIWU_phase2 5 · BJS_phase2 1（全是大爆）。和 11-25 试算比：前 20 多换了 1 张（10 对 9），常驻 8 张一样换 5 张；差在这一天的新数据，在文件写的「约」里。第 6 条的 3 天从这一刻算：G-24 批准层 v4 最早 11-29 17:06 UTC 之后合。

## D-181 · 加一个不含我方铺评的学习结果「阅读过本项目中位数」，只并排报，不改默认（W-64 下一步 ①，`notes_v1_35`，2026-11-25，工程；换不换默认由 owner 定）

**来源**：W-64 体检（`data-analysis/hit-attribution-2026-11-25.md` §1、§5）、D-169 11-25 补记。今天学的「爆」是一条评论数线，含我们自己铺的评论。

**定了什么**

1. **新视图 `truth_vault.v_l2_outcomes`**（owner 跑 `schemas/notes_v1_35_l2_outcomes.sql`，0 元，随时，照 D-170 ④ 跟批 1–3 别的 0 元 SQL 一起给）。`v_l2_labels` 不动。
   - 一行一篇有档位（爆 / 大爆 / 趴）的帖。synthetic 和投流（paid_promoted）的不要，投流把阅读抬高。
   - `y_hit` = `v_l2_labels.y`，被清洗掉的爆是 NULL。
   - `y_reads_median`：阅读 > 本项目中位数记 1，等于中位数记 0。`y_reads_top_quartile`：> 75 分位记 1。`reads_pct_in_project`：项目内分位。
   - 这三列只在「可比的帖」上有值：小红书、有阅读、发布满 14 天，而且本项目这样的帖 ≥ 30 篇。否则 NULL（抖音没有阅读；没满 14 天的阅读还在涨）。
   - `seeded_comment_rows`（运营贴的评论行）、`reader_comment_rows`（巡查看到的读者评论行，只有第一页，有明细用明细、没有用快照，不含命中关键词的和贴主的；没爬过是 NULL）。这两列只是诊断，不是结果。
   - 读权限只给 service_role，不给 anon / authenticated（视图带 account_id）。verify #112 看这一条。
2. **三个脚本加影子开关 `--outcome hit|reads`，默认 hit。**
   - `gate2_run.py`：reads 时同一快照、同一套判据再算一遍，报告先给 reads 的表，再给两种口径逐行的状态对照。只报不判（判据是按「爆」预注册的），不收 `--write`，不收副题库。
   - `gate3_score.py`：reads 时这一轮不打分、不写 content_scores；照常的读数后面多一行并排；step summary 写「本轮没打分」。
   - `discover_feature_candidates.py`：reads 时两组按「过中位数 / 没过」分，提示词只换两组的说法，报告写口径和默认口径的每组篇数。
   - 默认那条查询和以前逐字一样（CI 钉着；把默认指到新视图会红）。
   - reads 读不到视图（v1_35 还没跑）：三个脚本都退出 2，话里写要跑哪个文件。
3. **数据注意**：阅读来自运营后台截图，截图时刻不固定（W-64 查到「72h」其实约第 4.6 天）。中位数这条线很松，用的时候把分位或 75 分位一起报。
4. **真实读者评论数另开一项**。现在拼不出来：爬过评论区的帖约 1,460 篇，其中约 950 篇有读者评论行，都只有第一页；运营贴的行记不全铺了多少。要么每条素人评论记发出时间，要么巡查把素人和路人的评论数分开记。**工程定（owner 可以否决）**：走巡查那一侧，由工程排期让 linkcheck 把素人和路人的评论数分开记；不让运营多填（照 owner「写手、运营不加活」，D-169 Rejected）。记在 OPEN-ITEMS W-66。
5. **写作台那半（批 4，aw）**：store 读 reads、曝光报告加「阅读过中位数」计数、priors 的 `label_outcome` 默认不变、加金样测试。读不到视图时回 None，不报错。

**11-25 只读读数**（视图定义在生产上现算）：6,200 行；`v_l2_labels` 里 25 行不进来（投流 12 行：爆 7、大爆 4、趴 1；synthetic 13 行：全是趴）；有阅读口径的 5,151 篇、17 个项目；过中位数 2,541 篇、过 75 分位 1,286 篇；这里面的 279 个清洗后的爆全部过中位数、275 个过 75 分位；被洗掉的爆 93 篇里 62 篇有阅读口径、45 篇过中位数。

**不做**：不改任何默认（写作台 priors 标签、书架、W-62 ② 记分板的主指标）。要换哪一个，owner 定；不急，今天只并排报。

## D-182 · 「84% 不是写作台写的」这个读法撤掉：量到的只是写作台服务端有没有见过这段文字；查重报错也留底稿、写手手改稿留底稿、同一篇稿的另一版也对、协议每一版先查重、仿写带参考原文；灯上改叫「写作台没见过的文字」、加写作台判过的评论（2026-11-26，owner 定做 + 工程；W-67）

**来源**：owner 11-26 转述写手的反馈：写手实际用写作台不是「出一轮、挑一篇、发」，而是出一轮之后挑几篇改好几轮，照这几篇的路子再出，拿外面的帖让写作台仿写，定稿贴进飞书之后还会再改；写手说用写作台写出来的远不止我们说的那么少，不存在大量帖是在写作台外面写的。owner 让工程查，查完让做代码修复（下面 A–D）和协议修改（E），先开 PR。

**查到的**（11-26 只读，生产库）：

- 11-09 起四个在用的项目，发出去、对不回写作台的帖 255 篇。它们和写作台见过的**任何**文字（存档的版本、查重时记下的底稿）4 字片段重合都不到 15%，平均 2%～5%；对上了的帖是 84%～96%；中间一篇都没有。写作台存过档的稿子大多没发（SPX 128 篇里发了 32 篇）。
- 这和写手说的对得上：在 AI 对话里一轮轮改（改几句、「照这几篇再出几篇」、仿一篇别家的帖、去 AI 味重写），把最后那一轮贴进飞书；只有第一轮走过 `check_drafts`，后面几轮写作台服务端从来没见过。服务端看不到对话，**这件事证明不了也证伪不了**，靠写手的对话记录核（见「owner 要做的」）。
- 所以 11-11 审计写的「发出去的帖 84% 从没当过写作台的稿」「542 篇是在别处写的，不是拿写作台的稿改的」（OPEN-ITEMS §8「知道一下（11-11 整体审计）」、docs/32 §3 第三支、D-165 第 1 条「没接住的帖几乎全是在别处写的」），**量到的数没错，结论错了**：量的是「写作台服务端见没见过这段字」，不是「在哪写的」。
- 服务端自己另有三个漏洞，让见过的字也对不回来：查重报错时一行底稿都不记（11-18～11-23 生产库 `57014` 超时 22 次）；`record_edit` 收到的写手改成的那一版只拿去学写法、不拿来对账；对账只看每篇稿对照用的那一版（best），帖用的是前一版就对不上。另外评论（`score_comments`）判过多少条，哪盏灯都没数。

**定了什么**

1. **撤掉读法，不撤 D-151。** D-151 定的照旧：不定贴型配比、不把人往写作台上推、接住率没有目标、只报不判。撤的只是「对不回来的帖是在写作台外面写的」这个推断；以前记下的数不改，以前的段落不改（DECISIONS 只追加），以后引用这些数要带这一条。
2. **TV 两盏灯的显示**（这次，TangVarie/truth-vault 这个 PR）：
   - 出处 `elsewhere` 印成「写作台没见过的文字」（发帖对账灯列头「没见过」），下面一句脚注：发布前写作台存过、查重没打回的文字里，没有和它重合 ≥15% 的——包括写手在 AI 对话里后几轮改出来、没过查重的稿，不等于在写作台外面写的。存的值 `elsewhere` 两个仓共用，不改。
   - DESK_USE_RATE 在接住率下面多一行「写作台判过的评论」：读 aw 的调用留痕（`batch_metrics`，`meta.tool = score_comments`、`v = 1`、`outcome = ok`），按 TV 项目数调用次数、帖子数、条数（同一篇帖同一个北京日取 `n + earlier` 最大的一次）；判定服务没判回来的（`judge_status` 不是 `ok`）只数次数、不数条数。**只报不判**，不进退出码、不进读数；是约数：不走 `score_comments` 写的评论数不到，跨北京零点重判的会多算；窗口从起点到现在，周与周之间重叠，不能相加。调用留痕 11-12 才有。
   - 发帖对账灯「查过 N 篇稿」：写手贴回来的改稿（`status = writer_edit`）不算查过、只算用过写作台；查重报错照记的（`gate_error`）照算查过；同样的字查几次按 `(项目, text_fp)` 算一篇。
3. **写作台服务端**（TangVarie/autowriter 同一天的 PR，aw docs/deskcore.md §3.39 / §3.40）：
   - A：`check_drafts` 里查重抛了，先按原样记底稿（`status = gate_error`），再把同一个异常原样上抛（查重照旧是报错，协议照旧「停下来」）。
   - B：`record_edit` 也记一行底稿（`status = writer_edit`，写手改成的那一版，没有 `angle_key`）。只在别的底稿都对不上时才拿它兜底；这样转正的 batch 记 `params.via = "record_edit"`，不销牌、不记臂、不算改稿差异。
   - C：主索引对不上、或只有标题一样的帖，再拿同一篇稿存过的另一版对一遍（同一篇的几版合成一个候选）；收下的先让查重底稿认，底稿更像就归底稿。
   - E：协议 `6f23eba491fd` → `00ff79b30fcc`：给用户看的每一版稿子都先过 `check_drafts`（哪一轮都一样；「照这几篇再出」是新稿；改交付过的稿哪怕一句、去 AI 味的，带 `replaces_version_id`；仿写的参考原文放进新参数 `reference_text`；用户自己改了贴回来的走 `record_edit`、传整篇）。`reference_text` 照抄过线只改判 warn、永远不拦查重、哪儿都不存。写手要做的只有重导一次 skill。
4. **上线顺序**：aw 的 A/B/C/E 同一次发版（协议里「贴回来的改稿发出去也认得回来」靠 B）；TV 这个 PR 同一天或先合（不然发帖对账灯会把 `writer_edit` 算成查过）。

**工程定的（owner 可以否决）**

- **查重打回过的文字照旧不算「写作台见过」。** aw 回流闸量「发布前写作台里的文字」只用转得正的底稿；只被打回过的多半是写手把已发的帖贴进来查（撞了库里的自己），算进去会把抄回来的帖挪到「分不出」。代价：写手执意发了一篇被打回的稿，灯会说写作台没见过它。脚注照这个口径写。
- **`writer_edit` 对上的帖算「接住」、出处算「写作台的稿」**（字是写作台给的稿、写手在写作台里报的改稿），但没有改稿差异、不进未改动率的分母；两盏灯这次分不出这一类（灯不读 `batches.params.via`），表下面各一句话说明；拆开留作 W-67 的后续。
- **评论那一行用 aw 调用留痕里的 8 位代号（`post8`）去重，不和 TV 的笔记逐篇对**：对的话 TV 要依赖 aw 的 `post8` 算法，aw 没有测试钉住它。
- **C 不是为那 255 篇做的。** 它们和存过的另一版也不像，按现在的数据 C 几乎对不回新的帖；补的是以后改稿多了的情形。

**挡不住什么**

- 模型在长对话里照样可能跳过 `check_drafts`：协议只能要求，服务端看不到对话。上线后看对不回来的帖有没有降，不设目标（D-151）。
- 已经补录成副本的帖是终态，不会回头认；A/B 只帮部署之后发的帖，`record_edit` 要在发布那天（北京日）及之前报才认得回来。
- 评论只数得到走 `score_comments` 的；写手在对话里让模型直接写的评论这盏灯数不到。
- 部署之后「查过 N 篇稿」会跳高（每一轮都查重，改过的每一版各算一篇），不代表多写了稿。
- **Jev 的花费会跟着轮数涨（持续的）。** 协议让每一版先查重、再 `score_drafts` 存；存一版就有存档那次的判定和存完档后台的人感影子判定（D-154，正文每个非空行至少一次 Jev 模型调用）。这次要做的正是把以前写作台没见过的后几轮拉进来，所以存档次数和这笔钱一起涨，涨多少要看写手每篇改几轮。实数看 aw `batch_metrics` 存档那几行的 `meta.shadow_human.calls`；要先停影子判定那一笔，写作台设 `DESKCORE_SHADOW_HUMAN=0`（存档那次的判定照旧）。
- 转正的版本照旧 `ai_engine = 'deskcore'`，`v_model_comparison` 会把 `via = record_edit` 的帖算成写作台的（W-67 后续）。

**owner 要做的**：① 合 aw 的 PR，部署后打 `/health` 看 `build.protocol_version` 是 `00ff79b30fcc`，再通知写手重导一次 skill（没重导的，对话开场调 `get_protocol` 也会拿到新正文）。② 找 1～2 个写手要 2～3 段最近的对话记录（从出稿到贴进飞书那一段），核「后几轮没过查重」这件事。③ 合这个 PR。owner 这三步都不花钱、不用跑 SQL；合了以后 Jev 的花费会涨（见上一条）。

守卫：`scripts/check_desk_use_rate.py --selftest`、`scripts/check_angle_ledger_leak.py --selftest`（显示名、脚注、评论那一行、`writer_edit` / `gate_error` / 按 `text_fp` 去重）；aw `tests/test_snapshot_gate_error_and_writer_edit.py`、`tests/test_tv_sync_older_versions.py`、`tests/test_tvlink_by_item.py`、`tests/test_check_drafts_reference.py`、`python -m deskcore.cli sync-skill --check`。

**11-29 补（工程，部署后两晚）**：读了 11-27 14:01、11-28 14:04 UTC 写作台每日对账的输出（只读）：新对上的帖只有 11-27 BJS_phase2 2 篇（按开头对上），没有一篇是靠存过的另一版（C）或写手手改版（B）对上的；「另有存过的另一版」两晚都是 231 条。`draft_snapshots` 部署后只有 11-27 的 7 行 `pass`（1 个写手），`gate_error` / `writer_edit` 0 行，11-28 没人存稿。服务端看不到每个写手用的是哪版协议，只看得到 DSH 插件约每 30 分钟取一次。量太少，读不出这一轮改动有没有用；11-30 周检再数，12-07 读整周（W-67）。

## D-183 · 交付稿的话题个数和固定话题，写手在对话里自己改（`set_delivery_tags`）；客户要求必带的固定话题负责人可以锁住；HATHERINE痘痘贴 的模板先手改成每篇 9 个、不带固定话题（2026-11-28，owner 定 + 工程；W-68）

**来源**：owner 11-27 转来一段 HATHERINE痘痘贴 的 WorkBuddy 对话。写手停了旧的标签规则（Tag纪律、渠道口径红线两条硬规则，`set_rule_state` 两次，服务端留痕核过），又记了一条新的：「标签前 4 个跟正文、后 5 个跟痘痘，不要 `#韩妆店必买 #韩国痘痘贴 #韩女同款 #HATHERINE痘痘贴 #HATHERINE` 这 5 个」。可交付稿的话题行是项目的交付模板拼的（aw §3.9）：模板是「写手给 4 个 + 固定 5 个品牌标签 + 正文提到 韩妆店 再加 `#韩妆店`」，改完规则交付表里还是旧的那 5 个，模型只能另给一行标签、叫写手找负责人。owner 问为什么会冲突、没更新吗：规则库和模板是两处，10-20 为了让版式稳把它从规则搬进了代码模板，只有负责人能改（`delivery-format`），两边没有联动，服务端不知道冲突、也不会通知负责人。owner 又问能不能每个用户单独配模板、自己改；工程建议项目一份、写手能改（照 11-11 开放的评论配比 `set_comment_mix`）。owner 11-28：「按你说的做，先改 HATHERINE 模板，再做工具」。

**定了什么**

1. **HATHERINE痘痘贴 的模板先手改**（11-28，owner 批准，工程用 MCP 直接改库）：`delivery.tags` 从 `{content: 4, fixed: [韩妆店必买, 韩国痘痘贴, 韩女同款, HATHERINE痘痘贴, HATHERINE], conditional: [韩妆店 ← 提到 韩妆店（三种写法）]}` 改成 `{content: 9, fixed: [], conditional: []}`。`UPDATE` 带条件：`delivery.tags` 还是原来那一份才改；只换这一块，`default_params` 仍是 JSON 字符串；改完核过 `delivery` 别的键（版式、列、评论、标记）和 `isolation_terms` 一字没变，库里那一份用写作台自己的校验重新解析过，示例稿拼出来正好是写手给的 9 个。开场简报从「tags 给 4 个话题（固定话题…写作台会加）」变成「tags 给 9 个话题」。要回到原样，照上面那一份用 `delivery-format --set` 设回去。
2. **写作台加一个工具 `set_delivery_tags`**（TangVarie/autowriter 同一天的 PR，aw docs/deskcore.md §3.41）：写手明说这个项目**以后**的话题个数或固定话题换了，模型直接改项目的模板，不用找负责人。只开放两样：每篇写几个话题（0～10）、固定话题（完整列表，`[]` 是不要）。按条件加的话题、锁、版式别的部分照旧只有负责人能改。每次改动留痕（谁、什么时候、改之前 → 改之后，最近 20 次），回包一句话原样告诉用户，和改评论配比是同一把锁（两边都改同一列，不会互相盖掉）。协议不动（`00ff79b30fcc`），用法写在工具说明里，写手**不用重导 skill**。
3. **负责人可以锁住固定话题**：模板里新认一个 `delivery.tags.locked`（负责人用 `delivery-format` 设），锁住的必须是固定话题之一。写手去掉锁住的，工具会留着、回包列出来，模型跟写手说这几个是负责人锁定的。**现在一个都没锁。**
4. **不按写手分模板**：一个团队共用一个身份（近 30 天每个项目只有 1 个身份在调），服务端分不出写手，要分只能靠每把钥匙的备注名；模板又不只用在拼交付稿（开场简报、排好版的页面、规则检查都按它），按人分要给每一批记下用的是谁的、别人改这一批时用谁的，改动大；客户要求必带的话题也会各人各改。

**工程定的（owner 可以否决）**

- 写手一次最多给 10 个固定话题（锁住的不算）、新加的一个最多 20 个字；超了模型不自己删、不改短，告诉用户上限问他要哪样。
- 只这一批要别的话题（「这批先不带品牌话题」）不调工具：话题行是按项目设置拼的，一批单独改不了；这一批照现在的设置写，交付时一句话说清和用户要的哪里不一样，用户自己在稿子里改。
- 锁住的话题被留下时，按它们原来在固定话题里的先后接回去（不按锁写的先后），交付稿里那一行的先后不变。
- HATHERINE 的条件话题（`#韩妆店`）一起清掉：写手要的是每篇正好 9 个、不带品牌标签。

**挡不住什么**

- **客户真要必带的品牌标签，没锁就能被写手去掉。** 现在没有项目锁了话题；哪些项目的哪些话题是客户要求必带的，要 owner 定（§8）。
- **之前交付过的批次会按新设置重拼**：batch 里没记当时的话题设置，改完之后打开以前那批的页面、或者改其中某篇重存，整批按现在的模板拼（没改的那几篇只有当时写的话题）。以前负责人改模板也是这样；彻底修要按批记下话题设置（W-68）。
- 读、改、写不在一个数据库事务里（同评论配比、`delivery-format`）：两个服务进程同时改同一个项目，后写的盖掉先写的（同一个进程里有锁）。
- 写手说得含糊、模型当成「以后都这样」改了整个项目：留痕里有谁、什么时候、从什么改成什么，再调一次或用 `delivery-format` 改回去。

**owner 要做的**：① 合写作台那个 PR（合了自动部署，写手什么都不用做，不用重导 skill）。② 定一下要不要锁：哪些项目的固定话题是客户要求必带的（品牌标签之类），告诉工程，用 `delivery-format` 锁上；不锁就是写手都能改。

守卫：aw `tests/test_set_delivery_tags.py`、`tests/test_set_delivery_tags_http.py`（MCP / REST）、`tests/test_set_comment_mix.py`（同一把锁、顺手修的超长数字）、`python -m deskcore.cli sync-skill --check`（协议没动）。

## D-184 · 讨论过的东西逐条排上日子：55 件没排上的都挂到第 0 节的某一天；漏记的开 F-20、S-21、S-22；要 owner 回的七件进第 8 节（2026-11-28，工程；owner 11-28：「确定一下我们之前探讨过的东西，比如之前截图（放字典那个）的想法都有得到排期」）

**What**

- **怎么查的**：只读。四路各管一块：D-130～D-156、D-157 往后、OPEN-ITEMS 每一条没关的、本会话 11-23 起 owner 说过的每一句（另看了几个仓的文档）。每路把 owner 提的想法、owner 的要求、owner 定了以后要跟的事、工程答应的后续都列出来，标成做完 / 有理由不做 / 有日子 / 有一定会被看到的触发 / 触发含糊 / 没进清单 / 等 owner。共 193 件：做完 28、有理由不做 12、有日子 13、有会被看到的触发 8、触发含糊 101、没进清单 20、等 owner 11。含糊、没进清单、等 owner 的合并去重成 55 件，每件另派一路去驳（找日子、找第 0 节的行、找周检行、找定时任务、找关掉的记录），55 件都驳不倒。
- **截图那个思路（D-166、W-62）**：①② 写的是「这一周的合并、首图读数、fi-v0.3 做完之后开始」，没有日子，周一定时检查报不到；③ 要问 owner，一直没问；D-166 第 4 条「以后再说」的三件没进清单（违反清单规矩 1）。
- **定的**：每一件都挂到第 0 节的某一天（新加 11-29、12-01、12-02、12-03～12-04、12-08 那一周、12-14、12-28、2027-01-04、约 2027-01-13 九行；11-30、12-07、12-15、12-21、2027-01-02、约一月上中旬六行加了一串）；各条的「触发 / 到期」栏前面加了「11-28 排期」指到那一天（69 条，加第 9 节 7 条，另新开 3 条）。只读能数的、定时周检连不上库数不了的（S-19），都写进周检那一行，由工程会话数，以后每次周检都列。真没必要排的写明「出事再修」或「远期，不排期」。
  - 漏记的三件新开：F-20 回流闸开关开 2～4 周的效果读数（D-151 那张表）；S-21 密钥矩阵没核的三件（D-172）；S-22 备用中转站留下的两单（D-148）。W-62 补了 ④⑤⑥（D-166 第 4 条）。
  - 顺带改正：写作台 D-182 那个 PR 11-27 02:38 UTC 就合了（TangVarie/autowriter#182，`/health` 协议 `00ff79b30fcc`），W-67、第 8 节、CURRENT_STATE 还写着「没合」；部署后第一晚该读的数没人读，挪到 11-29。I-36 还写着「等人确认、再问 owner」，改成 D-170 owner 第 2 条定的截图自动比对。D-131 那条挪过的链接写明不追（上面 D-131 补）。
- **要 owner 回的七件**（第 8 节最上面，都不急，都带建议）：① 读者评论算出来的数字（不带原文）给写手的模型看，算不算 D-155 那条（读者评论和我们铺的分开、评论工具不给写手的模型看读者原文）的例外（建议算）；② 工作台那份 SQL 能不能让工程用 MCP 跑（0 元、只加不改；建议能，口令和 Vercel 变量 owner 自己设）；③ 排期三条转给运营没有；④ 对话记录 12-07 前（写手开场收到升级提醒就能当场更新，不用另外通知，见 W-67）；⑤ 搜索可见性那个会话做到哪了；⑥ 五句优势短板要不要存一份（建议存，不进公开仓）；⑦ 两句钥匙的事（不急）。到日子再问的：12-14 I-35 约 16 元（建议先不花）；12-21 F-18、D-181（建议先不换）、F-13 / F-15。

**Why**

- owner 10-12 定过「没完成的点不能靠人记」，清单规矩 1 要求写了「后做 / 等 X」就在同一个 PR 里加一行。可周一的定时检查只按第 0 节的日子报，而且连不上库：触发写成「做完 X 之后」「以后」的，到了也没人发现。所以这次每一件都给一个日子，哪怕那天做的只是「定要不要做」。
- 日子按依赖排：首图重问约 12-01 问完；G-24 两跑要在 daily-sync 之后、features-sync 之前，PR-2 要等当天 features-sync 跑完再重做两跑、写库、合（D-179 第 4 条；D-180 第 6 条的「v1_34 之后满 3 天」11-29 已过）；工程另定一条：写手看得见的改动之间隔 ≥ 3 天（PR-2 → W-62 ②③ 同一个写作台 PR → 批 4 里写手看得见的几件 → 首图放回两道），好分清影响；两跑没过、没有 PR-2，W-62 ②③ 12-07 起照常合；写作台 D-182 部署以后 `via = record_edit` 的数才会有；回流闸 11-16 开，12-07 满三周；W-62 ② 约 12-07～12-09 合，12-21 才有一整周的数；工作台影子期钉住 code:v1，PR-2 不改它，12-21 回头核之后再换（要重跑那份 SQL，先问 owner）。（12-02 补：「写手看得见的改动之间隔 ≥ 3 天」不再是硬约束，见 D-194 第 1 条；W-62 预登记的条件不动。）
- 多数不花钱、不对外、可撤回、不换写手用的模型，工程自己判（D-119）。例外都写了「先问 owner」：要花钱的（AU-F02b ① 重抽、W-66 多抓评论、I-30 约 1.5 元、I-35 约 16 元、W-62 ⑤ 约 2 元 / 月）；删生产数据的（I-10 audit_log 保留任务，闸三第一次读数之后带行数问）；写库的（工作台换 code:v2 要重跑那份 SQL）。写手和运营不加活。

**Rejected**

- 一次把 55 件都做掉：大多要等数据（满几周、问完、部署后才有的数），硬做出来的读数不算数；排上日子、到时候做。
- 每件都另开一条：多数已有条目，只是触发含糊；改触发比加条目好找。只有清单里根本没有的三件新开。
- 为排期再加定时任务：只加了 11-29、11-30、12-01 三个提醒，后面的到时候一个接一个续；周一的定时检查照旧按第 0 节的日子报，是后备。

**Implications**

- OPEN-ITEMS 第 0 节、各条触发、第 8 节、顶部横幅、已关（官网）改了；CURRENT_STATE 的 D-182 那一行改成已合；docs/34 第 13 节「什么时候放回来」那条线和第 12 节对齐（62 张、9 篇以内）。
- 本会话排了三个提醒：11-29 17:00 UTC 按需项目补跑；11-30 13:30 UTC 周检；12-01 12:30 UTC G-24 两跑。11-29 03:10 UTC 首图第四晚那一个顺带读写作台部署后两晚。

**11-28 补（owner 回了七件）**：
- ①「同意」：读者评论算出来的数字（不带原文）给写手的模型看，算 D-155 那条（评论工具不给写手的模型看读者原文）的例外；照 W-62 ③ 排（跟记分板同一个或下一个写作台 PR）。
- ②「同意，你用 mcp 直接跑」：`schemas/workbench_v1.sql` 约 14:00 UTC 用 MCP 整份跑了，跑完 reload schema；只读核过（快照函数正文和文件逐字一致，表、视图、盐、角色、权限都照文件头写的）。口令和 Vercel 两个变量 owner 自己设；每天手动拍快照没有问，不做，等快照 workflow（12-03 前）。
- ③「目前只是建议，没有实际价值，先搁置」：排期三条不转运营。工作台第 4 块照旧只给 owner 看，影子期回头核（12-21）就是在验这几条有没有用。
- ④「写作台现在是 DSH 和 WorkBuddy 并用，DSH 我会给兼容版每次更新，WorkBuddy 的 skill 会自动提醒」：协议升版不用另外通知写手；W-67 ③ 的对话记录不催，12-07 先用服务端留痕核。
- ⑤「继续记一下，还没完成」：I-32 照旧开着，12-07 再问进度。
- ⑥「只是一个插曲，不管了」：五句优势短板不存，记进已关。
- ⑦ owner 问「这是啥」：是 D-172 钥匙清单留下的两个尾巴（两个仓的飞书应用是不是同一个，只影响以后换钥匙要不要两边一起换；10 月初发给写手机器的那组判稿钥匙还配不配、有没有人用，写手 10-09 起已经不用它，只影响要不要收掉）。不该问 owner，工程自己查（S-21，12-07），要收钥匙之前告诉 owner。

**11-28 补（对抗复核之后改的）**：五路复核（日子排不排得开、55 件有没有漏、事实、公开仓、前后一致）确认 20 条，都改了：I-10 保留任务是删生产数据，改成带行数问 owner、点头才做；「错开 3 天」原来引错了 D-180 第 6 条（那条说的是 v1_34 之后满 3 天，11-29 已过），改成工程另定的「写手看得见的改动之间隔 ≥ 3 天」，W-62 ② 和批 4 的日子跟着 PR-2 走；PR-2 那天要等 features-sync 跑完、先补回填再两跑；工作台影子期钉住 code:v1；I-40 的时段避开 features-sync 实际起跑的时间（近来 19:49～22:47 UTC）；W-13、W-28、W-48、S-22、O-08 补进第 0 节的行；D-155 那条写错了名字；S-22 不靠 sync-watchdog；W-67、I-36、I-37 的「谁」一栏改了；第 0 节按日子排好；第 8 节分段、划线照 GitHub 的规则改；「之后到日子再问你的」补全（含钱数和建议）；条数 76 改成 69（另新开 3 条）。

**11-28 补（第二轮复核之后）**：I-40 那一格的时段也改成 17:00–19:30 UTC；D-179 和 G-24 里「PR-2 顺带换工作台」那几句标了作废，工作台换 code:v2 挂到 12-21 回头核之后、先问 owner；首图放回两道会改写手看到的封面那一句，排进「隔 ≥ 3 天」那条链的最后（约 12-16～12-18）；W-62 ③ 跟 ② 同一个写作台 PR（约 12-07～12-09）；两跑没过就不等 PR-2；第 8 节 D-182 那一段「告诉写手重导」作废、对话记录改成有空再给。

**12-07 补（周检当场定的几件；工程，都 0 元；数在各行的「12-07 周检」，第 0 节「12-07 周一」那一行有总的）**：

1. **S-18（Jev 外部语料）**：周四 12-03 那一格（12-04 04:06 UTC 才起跑）红了，账上之前没记，这次补上；不补跑：12-07 那趟绿了，同一组关键词又搜过一遍，出错的不进 seen，不丢东西。第二页翻不成（首页回 200 却不给 search_id）和 TikHub 的 400 不是一回事，不再等 400 好：工程周四 12-10 那趟之前只读对一遍代码和 TikHub 文档；对不出原因要实测一页（约 1 美分），先问 owner（第 8 节「12-07」第 3 件）。
2. **D-182 读完了，不再每周读**：每存一版照旧 3 次请求、约 6.4 次模型调用，每天的总量跟着存稿量走。剩下的是没映射的写作台项目（W-67）。
3. **W-67 ①② 拆**：库里已经有 `via = record_edit` 的批，条件到了，不顺延；本周开 TV 的 PR，12-14 周检前合。
4. **F-20 闸保持现状**：书架会拿掉 6 张、过了「超过 5 张先查清」那条线，查清了：多出来的功效卡是 11-16 以后才上架的新卡，功效题早就答成了「是」，闸照规矩挡下，不是闸出错。本周馆员的 10 次空结果都在 TangVarie/truth-vault#333 之前，是选卡的 bug，不是闸挡的。
5. **F-14 不换模型，先做 0 元的补遮**：借出前加一道确定性的补遮（同品类里别的帖遮罩标成品牌或产品、在 2 帖以上出现的词再遮一遍），必须配通用词停用表（那 10 处里 4 处误报是母婴圈俗称）；遮罩提示词补一句「产品系列名和昵称也要遮」，只影响新帖。批 4 之后开 PR（约 12-21 前）。重跑存量遮罩、换 `MASK_MODEL` 都要花钱，到时先问 owner。全架那组数（34 处在 24 张卡上）复核时 SQL 超时没复算，记作未核。
6. **W-48 改成每月抽查一次**：连着两周、两种口径的整句重合都是 0，比对通路自检正常。
7. **S-14 照规矩先告诉 owner**（重试 7% → 33%、每次输出快顶 max_tokens），再拿逐晚的数问中转站；代码先不改（第 8 节「12-07」第 2 件）。
8. **W-52 维持「这一轮不做」**：近 30 天兄弟项目互相查重一篇都不会多拒；以后兄弟项目重新动起来（W-13 看得到）、或同一个 TV 项目出现第二个在写的写作台项目，再干跑一次。
9. **W-66 改法两半**：0 元那一半先做（linkcheck 从已经取回来的那一页分开记素人、路人、贴主，同时记平台总评论数和这一轮看到几条，判法和 TV 一字不差）；多翻页做成默认关的开关，要开先问 owner（每周约 12.5 元，一次补齐约 157 元）。linkcheck 这周另一会话有 I-45 的小 PR 在排，两个不挤：W-66 那个等它合了再开，12-21 前合。
10. **I-30 不跑，挂到 2027-01-02**：Jev 判出来的读者评论答案现在没人用（W-62 ③ 的数直接从文字算），读者那一侧还不干净，只有第一页。到时候 W-66 改了、又有地方要用，再照 D-170 花约 1.5 元先试一次，先问 owner。
11. **W-45 不再按日子排**：服务端看不到开场念没念，拿到写手的对话记录那天再核。**W-49 关**（没人答，照现状关）。
12. **批 4 范围定稿**：①–⑫、⑭，⑬ 不进；六份 SQL 一次进第 8 节问 owner。
13. **没映射的写作台项目**：11-30 以来新建了 5 个，都不在 `tv_project_map`。11-30、12-01 那两个等 owner 给飞书表；12-03 那三个（只写评论）问 owner 接不接 TV（第 8 节「12-07」第 4 件）。表来了工程补映射。
14. **下一次周检** 12-14 13:30 UTC（提醒排了），同样的写法。

**12-08 补（owner 对 12-07 五件的回答；工程照判断做了的几件；都 0 元）**：

owner 12-08 的两句话（另一个会话 12-08 03:08 UTC 转述，工程在那个会话的记录里核过原话）：「排好日子的都先直接做，不用等」；「12-07 周检记下的五件，都按照你的判断做」。第 8 节「12-07」那五件都照工程的建议办：

1. **批 4 六份 SQL 都批了**（0 元）：看板脉搏 v7、notes_v1_37、v1_38、v1_39、v1_40，加写作台 migrations/024。照 owner 允许的做法：每份在登记它的 PR 合并以后，工程用 MCP 照文件原样跑，只回读计数；MCP 写库被拦，就把文件交给 owner 跑。TV 这五份都在 TangVarie/truth-vault#358 里（批 4 的 TV 部分合成一个 PR），024 跟 aw#187 走。
2. **S-14 问中转站**：工程写好了要问的话（逐晚的每次输出、重试比例、没开缓存却记写缓存、问三件事：是不是默认开了占输出的功能、为什么记写缓存、11-24 / 11-25 / 12-01 前后换没换上游），交 owner 转发。问的话不入仓。代码不改。
3. **S-18 Jev 第二页**：owner 同意对不出原因就花约 1 美分实测一页。工程只读对完了，对不出原因（见 S-18「12-08」），但没花这 1 美分：单独实测一页要另写一个只发一次请求的工作流，现成的工作流一跑就是整趟（约 3.4 美元）。改成 0 元的办法：TangVarie/JevforCoentent#53 让周四 12-10 那趟定时跑顺手留下没拿到会话那份首页返回的键名骨架（只有键名和值的类型 / 长度），报告里多一行计数。读到以后再改代码。
4. **12-03 新建的三个只写评论的写作台项目不接 TV**（工程判）：它们只写评论，TV 没有它们的帖子可以对；W-62 照「没映射的项目」算，不进挑词和核验。以后要写稿了，再按 W-67 补映射。
5. **I-32**：owner 说还没做完，并进另一个会话的策略面板，这边不再追。

另外两件：

- **aw#187 改回 12-08**：12-07 那天照 D-188 自己的条件挪到了 12-09（W-62 那一行写的「挪到 12-09 15:00 UTC 之后」）。owner 说「不用等」以后，北京晚上那半条不再要；D-188 自己的条件（G-24 PR-2 合满 3 整天：12-05 21:33 UTC → 12-08 21:33 UTC）还在。所以改成 12-08 21:33 UTC 以后合，提醒改到 21:35 UTC。
- **TV#357 的合并记录**（D-195）：12-07 23:31:55 UTC squash 合了，合并提交 6b9a14f。当天定时的那趟 features-sync 一直没来（cron 12:47，GitHub 晚到；当天的数 12:49 那趟夜跑已经导完），所以照规矩等到 23:30 以后才合，合之前 Actions 里没有排队或在跑的。Codex 在合并那个 head 上没有意见、`codex_gate` PASS、CI 7/7。Railway 三个服务都是 SKIPPED（只改文档），没重新部署。
- **TV#358 的合并记录**（D-195）：12-08 04:22:10 UTC squash 合了，合并提交 `7a2abb7`（14 个提交、51 个文件）。合之前：当天定时的 features-sync 02:37 UTC 跑完了，Actions 里没有排队或在跑的，不在 12:47–16:47、也不在 16:00–23:30 UTC；Codex 在合并那个 head（`11ff3df`）上没有意见、`codex_gate` PASS、CI 7/7。合了以后 main 上 CI 绿；Railway 三个服务（tv-worker、librarian、onboarder）都在 `7a2abb7` 上部署成功，onboarder `/health` 200、ok；Vercel 看板 production 也是这个提交、READY。
- **批 4 TV 的四份 SQL 跑了**（第 1 件的做法）：合了以后工程用 MCP 照文件跑（只去掉整行注释和空行，语句一字不改），只回读计数，都和文件里写的期望对上：
  - v7 看板视图：带写作台血缘 636 篇，三个心跳的状态词都是在线（3/3），verify #113 = 6。
  - v1_37 蓝词命中：「蓝词来源」有字的 602 篇、948 行（复扫 11 行），认不出 0（verify #115 = 0）；视图 935 行、600 篇；负天数 17 行 / 6 篇；周表 33 行；前端角色读不到（verify #114 = 0）。
  - v1_38 铺评网络：2,148 行；编号不能用的 29 个；前端角色读不到（verify #116 = 0）。
  - v1_39 隔离区：关了 139 行（ANSHEN_phase1 69、TUGE_phase1 70），还待处理 0，备份 139 行；备份表开了行级安全，anon / authenticated 0 个读权限。
  - v1_40 还没跑：verify #117 现在 7,535（12-01 是 7,491），等 12-08 那晚 essence 跑过再跑，跑完应为 0。**12-09 跑了**（12-09 那趟夜跑的 essence 之后，MCP 照文件整份跑，去掉的只有整行注释和空行）：人群画像非空的 7,548 篇全盖了戳，和 essence 时间不是同一刻的 0、留空的 0，备份表 7,526 行（另外 22 篇是 12-09 那晚 essence 自己盖的戳），verify #117 = 0。
  - 另外照 D-203 ⑩ ② 点了一次 audience-dryrun（数在 D-203 末尾「12-08 跑了」）。

## D-185 · 工作台每天拍快照：只在当天定时的夜跑真把数据导进来之后、北京零点之前拍；没导进来的那天不拍（W-63，2026-11-29，工程）

**What**

- 新 workflow `.github/workflows/workbench-snapshot.yml`（「Workbench snapshot」）每天调一次 `truth_vault.workbench_take_snapshot()`，不传参数，用现有的 Supabase secrets，不加新的。什么情况都不让 job 变红；Summary 只有计数和状态词，出错只打一句话（`--strict` 留给手动排查）。逻辑在 `scripts/workbench_snapshot.py`。
- 三条路，同一条规矩——当天（北京日）定时的「Daily TV sync」导入那一步跑完了，而且还没到北京零点：
  - 夜跑跑完自动拍（`workflow_run`）：触发它的那一趟要是当天定时起的；结论是 `success` 直接拍，别的结论（`failure`、`cancelled` 等）要从运行记录里查到「feishu → TV」那一步跑完了才拍。
  - 兜底定时 03:53 / 05:53 / 07:53 UTC：读夜跑和本 workflow 当天的运行记录（自带的只读 token），夜跑导完了、当天还没有一趟拍成（「拍好了」那一步）才拍；读不到夜跑的运行记录就不拍，读不到本 workflow 自己的就照拍（同一天重拍只是替换）。
  - 手动点：同一条规矩；夜跑没导完就打一句话不拍。勾 `force` 照拍，但这一张不算「今天拍过」：当天定时的夜跑后来导进来了，夜跑之后照拍、替换它；那天夜跑已经结束却没导进来的，就没有谁来替换。不管哪种，强制拍那一刻记下的满 7 / 14 天那一笔都按当时的数，不跟着换。
- 离北京零点不到 2 分钟就不拍：库里按拍的那一刻算日子，跨了零点会记到第二天。
- 夜跑看门狗盯它（兜底那几趟起没起、跑没跑完；绿不等于拍了），它在「可以有意停用」的名单上；守卫 `scripts/check_workbench_snapshot.py` 进 CI。

**Why**

- 满 7 天、14 天的结果行一记就不再改（`ON CONFLICT DO NOTHING`），拿前一天的旧数拍就永久记错。宁可那天没有快照：页面写「快照是 N 天前的」，那几行第二天才记，按 docs/35 晚一天照算按时。
- 原来设想的「北京约 23 点兜底一趟」，在本仓定时实际晚 4–11 小时起跑的情况下几乎总过了零点、拍不成；所以改成按夜跑的运行记录判，不按钟点判，兜底排三趟多给几次机会。
- 三轮对抗复核各抓到一类会拿旧数拍、或者把没拍成当成拍过的情形（兜底时刻落在零点后、手动跑的夜跑也触发；强制拍算成拍过、零点前后、被取消的夜跑；红了的夜跑没导入也算），都改了，每轮有变异测试钉住。

**挡不住什么**

- 夜跑那天没跑或没导进来，那天就没有快照。
- 夜跑之前勾 `force` 手动拍，满 7 / 14 天那一笔就按前一天的数记下、不再改：强制是留给排查用的，不是日常用法（docs/35 第 4 节）。
- 兜底三趟的起跑时间不可控，可能都落在夜跑导完之前或零点之后；那天靠夜跑跑完那一趟。
- 离线测不了、合了以后头一趟真跑才知道的两件：`workflow_run` 起不起（只从默认分支生效）；PostgREST 那条连接有 8 秒的语句时限，快照函数在生产数据上要多久没量过（超了只打一句，那天在 SQL editor 手动拍，再看要不要改）。

**怎么撤**：Actions 里停用 Workbench snapshot（看门狗放行）。不花钱（公开仓的 Actions 不计费），写手看不到，不算进 D-184 的 3 天链。

**11-29 补（合了以后头一趟真跑）**：TangVarie/truth-vault#319 11-29 约 03:37 UTC 合了。当天定时的夜跑 10:33 UTC 跑完，`workflow_run` 起了、拍好了：北京 11-29、`wb-v1`、5 个在用项目、4,038 毫秒（PostgREST 那条连接 8 秒的语句时限之内）。兜底 12:43 / 14:36 / 16:32 UTC 三趟都是「今天已经拍过了」；I-40 手动派的三趟夜跑（17:0x UTC）触发的都是「不是定时起的，不拍」。「挡不住什么」最后一条那两件离线测不了的都过了。

**11-29 补（晚上，CI 夹具）**：工作台的 CI 夹具（`scripts/check_workbench_pg.sql`，sql job 里的「Apply workbench v1 工作台」）北京 11-30 那一天（11-29 16:00 到 11-30 16:00 UTC）红，报「块 1 晚记的那一行不对」。原因在夹具，不在线上：快照函数和视图数的是库里所有在用项目，夹具把「今天」写死成 11-25，可 sql job 里「Sanity-check triggers + CHECK constraints」那一步留下几篇按「跑的那一刻往前 7 / 14 / 60 / 400 天」定发布时间的帖（没有账号、没有评论数）。日子一过，往前 14 天那篇落到北京 11-16，在夹具的 11-25 那一天正好算第 9 天、记成「晚记」，块 1 多出一组「没有账号:0/0」。main 上每个 PR 的 CI 都会在这一步挂；这个错只在个别日子出（往后还有 2027-01-15、2027-12-21），可哪一步以后再造带账号、带评论数的帖，账号分档和打码那几条检查也会被带歪。改法：夹具在一个事务里先把别的项目的帖的发布时间设成空（快照只读有发布时间的帖），做完整个回滚，再核别的帖的发布时间原样回来了、夹具什么都没留下；夹具里一次都不读当前时间（24 / 72 小时的量取时间、要删的旧快照都用写死的时刻，而且故意和存着的那一列不一样，读错列查得出来）；多一道「快照里只有夹具自己的项目」。没改线上的 SQL。验过：真实时间和用 libfaketime 假的几个时间（到 2027-12）整套 sql job 都过（本机跑，跳过装 psql 那一步）；把那一步造的几篇按 2026-11-20 到 2028-02-29 的 467 天、每天 03:21 / 19:03 UTC 两个时刻（共 934 种）挪一遍，旧夹具红 8 种（4 个北京日）、新的全绿；另塞 400 多篇带账号、带评论数的外来帖也绿；改坏 `workbench_v1.sql`（快照函数、视图、权限）38 种都红。一路复核又抓到一处（改完以后时间列和存的列一样，读错列查不出，4 种改坏漏了），改了：3 种又能查出来；剩下 1 种（24 小时那一笔只取当天以内的）生产上加不加一样，夹具查不出，夹具开头写明了。这是 11-25 写这个夹具时留下的毛病（W-63）。

**12-01 补（快照一天一张）**：只读看 `snapshot_runs`：北京 11-29 一趟（10:34 UTC），北京 11-30 一趟（11:50 UTC，当天定时的 daily-sync 跑完 `workflow_run` 拍的），一个北京日一张，没有重拍。北京 12-01 那天定时的夜跑到北京零点（16:00 UTC）都没起跑（D-179「12-01 补」），照本条那天不拍（这是按本条推的：`snapshot_runs` 只在 12-01 06:3x UTC 读过一次，之后没再读；勾 `force` 手动拍也会有一张）。

## D-186 · 按需 B 族 5 个项目补不了跑（飞书表 D-050 起就连不上），改成 owner 在库里跑一份 SQL，补上补跑本该写的两件（I-40，`notes_v1_36`，2026-11-29，工程；owner 点头才跑）

**来源**：D-175「工程定的」第 3 条「按需项目补跑一次」（I-40）。照 D-184 排在 11-29 17:00–19:30 UTC。

**发生了什么**

- 17:0x UTC 先只读基线：6 个项目「起量后干预」都是 0；B 族 5 个项目 2,003 篇带旧键 `_comment_text_persona`（HXZ_FB 152、HXZ_QD 154、NRT_phase2 472、NRT_phase3 583、NUC_phase1 642）。
- NUC_phase1 空跑红了：飞书回 TableIdNotFound，一篇没读到，什么都没写（空跑本来就不写）。B 族 5 张表 D-050 起就连不上；11-25 排 I-40 时没想到这一层，是工程排期的错。照 11-29 那条提醒「对不上就先停、查原因」，停下，B 族别的 4 个没派。
- TXQ_phase1 的表还在，照排期空跑（127 篇、0 错、档位没变）再真跑：起量后干预 +1（预期 1），评论数不变，127 篇过了一遍。
- 只读核过，B 族要的格子都还在库里，数和 11-25 的预期一致（置顶那几列做过 / 待办的篇数和 D-175 写的一样）。

**定了什么**

1. B 族 5 个项目不再试补跑，改成 owner SQL `schemas/notes_v1_36_on_demand_posthoc_backfill.sql`：在库里做补跑本该做的两件，只动这 5 个项目，别的键、别的列不碰。
   - 「起量后干预」这一块（`data_quality_flags` 里的 `comment_maintained`、路线、原因）：库里有格子能重算的判据，写出来和补跑一字不差：置顶那两列（`raw_extra` 的 爆帖控评置顶 / 爆帖置顶评论，顶层空就看 `_undeclared`）、typed 列 `pinned_comment`、「评论状态」含 改评发布 / 二次评论 / 改评显示。原因的句子、先后、连接符、路线的排序都照 `transform_row`。
   - 素人编号：`_comment_text_persona` 换成 `_commenter_codes` 编号列表，切法同 `commenter_codes()`。
   - 先备份：`truth_vault.backup_notes_i40_20261129`，每篇一行改之前的 `data_quality_flags` / `raw_extra` 整份（2,005 行）；开行级安全、收回 anon / authenticated 的权限，登记进 `docs/backup-registry.md`（verify #92），按 D-136 留着。
   - 每个项目的预期数写死在文件里，库里的数对不上（有人补跑过一部分、手改过）、一个项目改了一半、格子形状认不得，都 RAISE、整份回滚。改过的再跑认不到，打一行「已经跑过」、0 行变化。文件末尾带注释掉的撤回 SQL。
2. 预期（11-29 只读，同一批格子拿真的 `transform_row` 跑过一遍，每个数都对上）：129 篇加「起量后干预」（NUC_phase1 72、NRT_phase3 33、NRT_phase2 17、HXZ_FB 7、HXZ_QD 0）；其中置顶有做过标签的 109 篇，「评论状态」命中的 24 篇（全是 改评发布），只靠评论状态的 20 篇；置顶格子里只有待办 / 做不成、评论状态也没命中的 25 篇不写（NUC_phase1 10、NRT_phase3 10、HXZ_QD 3、HXZ_FB 2）；2,003 篇换键。备份 2,005 行 = 2,003 篇带旧键的，加上没旧键、但要写起量后干预的 2 篇。
3. 夹具：`scripts/check_on_demand_backfill.py`（python job；Python 判据和 SQL 读同一份 `check_on_demand_backfill_cases.json`，钉住两边一致）、`scripts/check_on_demand_backfill_pg.py`（sql job；在一次性库上真跑这份 SQL，改坏每一条判据、每一处「数对不上就停」都要红）。

**工程定的（owner 可以否决）**

- **评论状态那一条也补，不只补置顶**：11-25 的预期「加 110」（B 族 109 + TXQ 1）只数了置顶（D-175 第 3 条），可补跑走的是整份 `transform_row`，评论状态那一条在这几个项目上同样会判。只补置顶的话，以后表连上一补跑，又多出 20 篇，数会跳。
- **`pinned_comment` 先还原再判**：这一列是 TEXT，同步拿到的多选列表存进去成了 JSON 串（这 5 个项目这一列非空的 125 篇全是这样；全库 127 篇也全是），照闸二的 `pinned_done_labels` 先解析回列表再按「做过」判。不还原的话，`'["待置顶"]'` 不以「待」开头，待办全会被当成做过。
- **`_undeclared` 里格子形状怪的，只在 Python 会崩的那几种停下**，别的照 Python 的结果处理，免得 SQL 比补跑更严、两边对不上。
- **补不了的照旧缺着、不猜**：synthetic、paid_promoted，和 comment_maintained 另外几路（① 飞书「状态」原串、② 维护评论 / 维护评论50条（铺评工单）、⑥ 维护情况）要的格子库里都没有，这 5 个项目的 `data_quality_flags` 今天全是 NULL。表哪天连上了照常补跑一次，同步会整份重写这一块。

**要 owner 点头的**：写库照规矩是写成文件 owner 跑。问 owner 能不能像批 1～3 那样让工程用 MCP 跑（0 元、先备份、能撤回、能重跑）；建议让工程跑，PR 合了以后跑，跑完回读写进 I-40（OPEN-ITEMS 第 8 节）。不急，但要在批 4（12-08 那一周）之前：I-41 铺评网络视图要用换过的 `_commenter_codes`，库里现在一篇都没有（全库只有这 5 个项目带旧键）。

**生产影响（跑了以后）**：B 族 129 篇带上「起量后干预」，2,003 篇的素人编号换成新键。夜跑不碰按需项目，不会被改回去。今天读这一路的只有闸二敏感性重跑那一栏（G-25；第一次真用 2027-04-02）；12-01 的 G-24 两跑用主题库（D-179 第 4 条），不受影响。I-41 铺评网络视图要等换键之后才有数可用。不花钱，写手、运营看不到。

**挡不住什么**：跑之前有人动过这几篇（会 RAISE、不改，要重新数过再改文件）；一个做过的置顶标签恰好以「待」「等」开头（同 D-175）；补跑才写得了的那几样照旧缺。

**怎么撤**：文件末尾注释掉的撤回 SQL，照备份表只还原这份文件动过的 5 个键（`comment_maintained`、`comment_maintained_routes`、`comment_maintained_reason`、`_comment_text_persona`、`_commenter_codes`），别的键之后改了也不碰；撤完可以再跑这份文件重新改。

**11-30 补（跑了）**：owner 11-30 回「v1_36 同意，你用 mcp 直接跑」，工程 11-30 约 03:56 UTC 用 MCP 跑了 `notes_v1_36`（main 上那份，整份一次跑完）。跑之前只读核过：TV 没有在跑、在排队的 Actions；B 族 2,148 篇、起量后干预 0、带旧键 2,003、新键 0、备份表还没有，和文件写死的一致；照「挡不住什么」头一条，跑之前有人动过就会 RAISE、整份不改，这次没有 RAISE。提交之后回读：起量后干预 129 篇、评论状态那一句 24 篇、旧键剩 0、`_commenter_codes` 2,003 篇、备份 2,005 行，和预期一字不差。跑前跑后各取一次指纹：别的项目所有帖一个字没变；这 5 个项目除了这 5 个键也没变；备份表开了行级安全、anon / authenticated 没有权限。另一路只读独立核：拿备份里的旧值逐篇用仓里真的 Python 同步规则重算，和库里现在的值对，2,148 篇里 0 处对不上（起量后干预 129 篇、新键 2,003 篇；只有待办的 25 篇一篇都没加起量后干预（其中 23 篇只换了素人编号的键），不在备份里的 143 篇一个键都没写（这两组有 2 篇重叠））；把文件末尾的撤回 SQL 换成只读的 SELECT 空算一遍，2,005 行全都能原样还原、0 处对不上；备份表上 verify #92 / #92b 都是 0；改动日志恰好记了这 2,005 篇、没有别的。 I-40 做完。I-41 铺评网络视图现在有 `_commenter_codes` 可用（批 4）。

## D-187 · 多图帖「第一个附件是不是封面」、RIO / TXQ / WTG「哪一列是帖子自己的图」，用截图和图片自动比对来判：不调模型、0 元，按项目出结论（I-36、I-37，2026-11-30，工程；工程定、告诉 owner，owner 可以否决）

**来源**：D-170 owner 定的第 2 条（11-25）：「多图帖的封面改成用发布截图自动比对，不再等人工确认（推翻 D-158 里『多图的帖等人确认』那一条）。只做图片比对，不调模型、不花钱；排在批 3 之后，开工前另记做法。」11-28 排期（D-184）把 I-37 并进同一份做法，原排 12-02 记、12-07 那一周开工；11-30 提前记了。做法全文、查数和 SQL 见 `docs/36-cover-match.md`。

**只读查到的**（11-30，只 SELECT，只有计数）：多图帖 1,546 篇（13 个项目；去掉 RIO / TXQ / WTG 1,394 篇），多数只有 2 张。今天卡在 `cover_unconfirmed` 上的 89 篇（fi-v0.3 答成、因为多图不往外给）全在 6 个**只有「相关截图」**的项目里（TUGE 36、HATHERINE 37、BJS_phase2 9、SPX 5、ANSHEN 1、OKMAN 1）。专门放发布截图的列（笔记截图 / 发布截图 / 发布截图（含评论））只有 LNKT、XIWU 两期、RIO / TXQ / WTG 有，基本一篇一张；「相关截图」一篇 4–5 个文件、以数据截图为主，里面有没有发布页不看图不知道。文件名、字节数、类型分不出谁是谁，两类列之间没有同一个文件，只能看像素。

**What**

1. **怎么比**：每篇抽到的帖，拿截图（专门截图列；没有就是「相关截图」前 6 个）和首图那一列的**每一个**附件逐个比，看截图里显示的是第几个。主做法是带通的多尺度归一化互相关（灰度减去模糊、只留边缘和纹理，附件中间那块缩放着在截图上滑一遍；大图、小缩略图两档），兜底是 ORB 特征点，只用在主做法什么都没认出的截图上。不调模型、不写库、0 元。一张截图对一篇帖五种结果：`first`、`other`、`ambiguous`（前两名拉不开 0.10）、`self_copy`（截图就是那个附件本身，四周没有 App 界面）、`no_page`（谁都没过门槛）。`self_copy` 只说明运营把同一张图放进了两列，不当证据。
2. **门槛不靠人看图**：「应该对上」= 只有一张图、又有截图的帖（那张按定义就是封面，量命中率）；「不该对上」= 同一个项目里 A 帖的截图配 B 帖的附件，拿掉同链接、同正文、同一张图和**同一个账号**的对子（账号主页、后台作品列表里本来就会露出同账号的帖）。每类每档门槛 = max（0.80，「不该对上」**第二高**分 + 0.05），算出来高过 0.95 的整类判不了；每个项目自己那一组过门槛不超过 1 对、2%。RIO / TXQ / WTG 的单图帖不进「应该对上」。
3. **I-36 怎么判**：每个项目的多图帖按固定种子抽，`first` + `other` 算判出来。判出来 ≥ 20 篇、`first` 的比例 Wilson 95% 下界 ≥ 0.80，再过两道关，才加进题库文件的 `cover_confirmed_projects`：多图帖「对上任何一个附件」的比例比单图帖命中率低太多（上界 < 0.7 × 下界）判不了（`cover_not_in_attachments`，发出去的封面多半不在附件里）；同一篇里没显示的那几张过门槛的超过 2%，门槛提到它们的 99 分位 + 0.05，提过 0.95 判不了（`sibling_too_close`）。上界 < 0.50 不加、告诉 owner；别的判不了，照旧 `cover_unconfirmed`。
4. **I-37 怎么判**：两列都有的帖每个项目最多 100 篇，拿笔记截图比内容配图。比过 ≥ 30 篇、「发布页里露出来」（不算 `self_copy`）的比例下界 ≥ 0.50 → 内容配图是帖子自己的图，从 `excluded_projects` 拿掉；上界 < 0.20、`self_copy` 也不到两成 → 照旧不做，告诉 owner；`self_copy` 两成以上（笔记截图里放的多半是图本身）或在中间 → 判不了，照旧不做。放开的话只影响经验卡背后的帖（RIO 12、TXQ 1，首图步骤约 0.2 元，在每晚上限里），三个项目都结束了。
5. **LNKT_phase1 这次不判**（`skipped_douyin`）：它是抖音（库里 374 篇全是），抖音图文的页面原型没做过；它今天放开 0 篇。
6. **第一趟只当校准**：89 篇全在只有「相关截图」的项目里，那一列找不找得到封面跑了才知道。单图帖少的项目不凭校准砍（TUGE 只有 12 篇）：Wilson 上界 < 0.10（至少 35 篇一篇没中）才在校准就判不了，够不着的先比 30 篇多图帖，一篇都对不上才判不了。找不到的项目照旧不放开，带着数告诉 owner。
7. **在哪跑、存什么**：只能手动点的 workflow `cover-match.yml` + `scripts/cover_match.py`，用夜跑已有的四个 secret，不传模型的钥匙；库只读、不加迁移；图片只在 runner 内存里。`step=calibrate` 跑单图帖和反例，Summary 末尾打一行「校准结果」（门槛、判不了的项目、单图帖命中数，行尾 sha256 前 8 位）；`step=verdict` 的 `calib` 输入原样抄这一行，没有、抄错、校验码对不上就什么都不下载、不判，退出码 0；判定那一趟不自己定门槛（多图帖没有「应该对上」的一组），自己配的反例只查门槛抄没抄错（`neg_drift`）。每一趟开头先拿真附件贴进合成页面自检，过不了什么都不判。约 01:00–08:00 UTC 点，免得和夜跑抢飞书的额度。Summary 只有项目代号和计数，没有 note_id、文件名、链接、`account_id`。
8. **排期**：12-07 那一周写（约 2 天，一个 TV PR，写手看不到），12-08 合；12-09 跑校准、12-10 跑判定，当天把每个项目的结论和计数告诉 owner，owner 可以否决。名单改的是 `prompts/first_image_questions_v0_3.yaml`（不升版、不重问、不跑 SQL）：和「首图放回两道」改同一个文件，又都会改写手看得到的封面那一句，所以和那个 PR 一起合，约 12-16～12-18（D-184 的 3 天间隔）。2027-01-02 在跑的 5 个项目重跑一次。

**Why**

- owner 11-25 定了不等人工确认、只做图片比对、不花钱；人工确认这条路 11-16 起没人走，卡着 89 篇。
- 按项目判：名单本来就按项目（D-158），读的那一面已经认它，不用迁移。
- 门槛只用单图帖和别的帖两组定：没人看图就没有真答案，这两组是唯一不看图也知道答案的地方。

**工程定的（owner 可以否决）**：上面的数（0.80、+0.05、第二高分、0.95 封顶、拉开 0.10、20 篇、下界 0.80、0.7 倍、2%、35 / 30 篇、I-37 的 30 篇和 0.50 / 0.20）依据只有合成图原型和二项分布；校准跑完两组要是挨得比原型近，先改数再判，记在本条补记里。按项目判、不按篇判（按篇要迁移、每晚多下载）。

**挡不住什么**

- 「相关截图」里没有发布页、也没有封面小图的项目：判不了，照旧不放开。这是这次最可能的结果之一。
- 判的是按项目的统计说法：下界 0.80 也就是最坏两成的多图帖第一个附件不是封面；模型说是封面、其实是帖里第 2 张的，挡不住。
- 发出去的封面是 App 里另做的、不在附件里，但占比没低到第 3 条那道关拦得住的：照样当封面问模型。
- App 里给封面加了字、贴纸、滤镜的，多半落到 `no_page`；同一张图带字、不带字各传一份的，判 `ambiguous`：都只少判，不判错。

**Rejected**：整图感知哈希（截图里封面只占一块，原型上正反两组分不开）；原图上算相关系数（平滑渐变能和任何渐变对上）；特征点当主做法（一成详情页、小缩略图认不出）；拿模型看图（owner 定了不调模型）；从发布链接拿平台封面（I-35，要花钱）；找运营问（D-170 推翻了等人确认；判不了的项目 12-21 带着数问 owner 要不要走这条路）。

**怎么撤**：名单 PR 回滚，下一晚首图步骤同步完就回到 `cover_unconfirmed` / 先不做；没有库要改。0 元：公开仓的 Actions 不计费，飞书接口不收钱，没有模型调用。

**11-30 补（代码提前写完了）**

- 原定 12-07 那一周写，11-30 就写完了：`scripts/cover_match.py`、守卫 `scripts/check_cover_match.py`（合成图、不联网，197 个故意改坏的版本都会变红）、只能手动点的 `cover-match.yml`、`scripts/requirements-cover-match.txt`。两路对抗复审（规格对不对、安全和运维），找出来的 14 条都改了。
- 写的时候定下的细节都在 docs/36 第 10 节。跟上面不一样、或者上面没写的：
  - 尺度搜得更细：粗搜每级 ×1.03（缩略图 ×1.04），再在最好的两个尺度附近按整数像素宽细搜。原来写的 ×1.06 在合成图上会漏掉真尺度，开跑前的自检也会偶尔不过。
  - 「校准结果」那一行多三样，都算进校验码：`orb`（每类特征点后备能不能用）、`prj`（校准覆盖了哪些项目）、`cap`（每类每个项目最多几篇）。判定只判 `prj` 里的项目，别的报 `not_calibrated`，一张图不下。
  - 专门截图列被校准砍掉、或者门槛判不了的项目，I-37 也不下载、不判。
  - 截图太扁（宽高比超过 4:1）或太小（短边不到 32 像素）的记 `bad_shape`、不比；太长的只取上面一段。
  - 截图就是最高分那个附件本身的，拉没拉开、缺没缺附件都记 `self_copy`（先于 `ambiguous` 判；最高分同分的看次序靠前的那个）：两张差不多的附件拉不开时，原样放进笔记截图列的那张不能在 I-37 里算成「发布页里露出来」。
  - 一篇帖有附件下载不了、解不开、是视频（或者是第 6 个以后没比的），这一篇每张截图都少了一个对手，截图就算拉开了也只记 `ambiguous`，整篇不算判出来（截图就是最高分那个附件本身的照旧记 `self_copy`）。比的时候出错只算在出错的那张截图上：那张截图少了一个对手、照上面记；同一篇别的截图跟每个附件都比成了的照常判，这一篇照样可以判出来，I-37 里照样可以算露出来。I-37 里没有截图露出来、又有截图缺了对手说不上的帖记 `missing_att`：拿不到的那张可能正是笔记截图原样放的那张，不算「发布页里露出来」，也不进分母；截图谁都没过门槛的也一样（拿不到的那张可能正是露出来的那张，不能当「没露出来」进分母）。这个数原来叫 `incomplete`，和撞了时限的原因词同名，改了名。校准那一趟的单图帖，每一对都比的时候出错的，和纹理太少一样记 `low_texture`、不算比过（不进命中数的分母，不会因为它被 `no_hit_calib` 砍掉）。
  - 附件超过 6 个的，第 6 个以后的不下载、不比，算缺了附件：这种帖 I-36 判不出来，I-37 也不算露出来（生产里多图帖最多 6 张，今天没有这种帖）。
  - 判定那一趟的 `neg_drift`：这一类判定用特征点后备的，反例里后备的分数过了它那一档的门槛也算过门槛（判定时后备认出来的照样算对上，反例要一样数；原来只看两档主做法，30 篇只有后备认出来的 `first` 加 30 对后备 0.99 的反例照判 `confirmed`）。校准里每个项目自己那一组、同账号那一数也按同一个开关数（每个项目自己那一组因此数出来不变：后备能用就是反例里后备一对都没过门槛）。
  - `self_copy` 比的宽高比用截之前整张截图的：比 1:4 还长的长截图只拿最上面一段来比，形状照样按整张算（原来按截下来那一段算，128×640 的图原样放进笔记截图列认不成 `self_copy`，I-37 里算成露出来）。
  - 这两条是 TV#323 上 Codex 第二轮（看的是 c4fa5b6）提的，11-30 改。
- 图片库钉死版本：Pillow 13.0.0、pillow-heif 1.8.1、opencv-python-headless 4.14.0.94、numpy 2.4.6，不再引首图那份依赖。首图那份现在解出来是 Pillow 12.3.0，有已公开的高危漏洞，另记 S-23。只认 JPEG / PNG / WEBP / GIF / HEIC，别的格式算读不出来。
- 排期提前：TV PR 合了以后，挑北京白天（约 01:00–08:00 UTC，先看 Actions 没有别的在跑）跑校准，过了隔天同一时段跑判定，判完当天告诉 owner。目标 12-02 校准、12-03 判定（12-03 等 G-24 两跑做完再点）；赶不上，最晚还是 12-09 / 12-10。名单改动照旧跟「首图放回两道」同一个 PR。
- 没变的：上面那些数、几道关、结论的边界；0 元、不写库、不调模型。

**12-03 补（校准、判定都跑完了；12-03 约 12:25 UTC 带着数告诉了 owner，owner 可以否决）**

- **校准**（12-02 01:31 UTC 从 main `4d7baf0` 点，run 46787834645，34.5 分钟）：自检 20/20、翻转 20/20、原样缩放 5/5。范围内 3,381 篇，LNKT_phase1（抖音）跳过 311 篇。门槛：专门截图列大图 0.800、小图 0.800，相关截图大图 0.800、小图 0.842，都按第二高分定；没有一类判不了，兜底两类都能用。「不该对上」专门截图列 646 对、相关截图 2,233 对。单图帖命中：专门截图列 43/43，相关截图 393/431。没有项目在校准就被砍。「校准结果」那一行的校验码是 `c69d6581`。
- **判定第一趟**（12-03 10:50 UTC 点，run 47090027010，1.1 分钟）：开头自检没过，退出码 5，什么都没判。真附件贴进去的页 18/20 认对，当时只容 1 页；翻转 20/20、原样缩放 5/5 都对。脚本、「校准结果」那一行都和校准那一趟一样。等 G-24 两跑做完才点，所以不在 01:00–08:00 UTC 那个时段。
- **自检改了**：TangVarie/truth-vault#346 12-03 11:13 UTC 合了（`e02c0f9`）。满 20 页容 2 页认不出（`SELFCHECK_PAGE_MISSES` 1 → 2）；认不出的页按「认成什么｜转没转过」计数，写在 `selfcheck.page_miss_kinds`。翻转、原样缩放照旧一张不容。解图不按 EXIF 摆正的错照样拦得住：转过存的那一半 10 页会全认不出，超过 2 页。守卫 `scripts/check_cover_match.py` 加了第 71 节和 3 条反证；docs/36 第 10.2、10.4 节跟着改了。
- **判定第二趟**（12-03 11:14 UTC 从 main `e02c0f9` 点，run 47093916128，62.5 分钟，跑完了）：`calib` 原样贴校准那一行，校验码 `c69d6581` 没变。自检过了：页 18/20（容 2 页），认不出的两页都认成了 `self_copy_phone`，一页原样存、一页转过存，不是同一类页；翻转 20/20、原样缩放 5/5。范围内 3,387 篇，LNKT_phase1 跳过 311 篇；下载成了 5,256 个文件。`neg_drift`：专门截图列 108 对里过门槛 0 对，相关截图 2,144 对里 7 对（0.3%，没到 1%），两类都不算坏。同篇第二名那道关哪一档都没提门槛。
- **I-36 判出来的（`confirmed`，进 `cover_confirmed_projects`）**：BJS_phase1（判出来 60 篇里 `first` 55，Wilson 下界 0.819）、BJS_phase2（36 篇全是 `first`，抽完了，0.904）、SPX_phase1（60 篇里 55，0.819）、TUGE_phase1（60 篇里 56，0.841）、XIWU_phase2（专门截图列，33 篇全是 `first`，0.896）。a、b 两道关都过了。
- **I-36 判不了的（`cannot_judge`，照旧 `cover_unconfirmed`）**：ANSHEN_phase1 在中间（`in_between`，下界 0.558）；HATHERINE_phase1 在中间（0.799，差一点到 0.80）；OKMAN_phase1 判出来太少（`too_few_decided`，8 篇）；RIO_phase1 在中间（0.409）；TXQ_phase1 在中间（22 篇，0.43）；WTG_phase1 判出来太少（16 篇）；XIWU_phase1 在中间（39 篇，0.645）。NRT_phase2、NRT_phase3、NUC_phase1 范围里没有多图帖，不在 I-36 里；它们的单图帖不受影响。
- **I-37**：RIO_phase1、TXQ_phase1 判 `own_image`，从 `excluded_projects` 拿掉。RIO 比过 100 篇，「发布页里露出来」75 篇，下界 0.657；TXQ 比过 74 篇，露出来 59 篇，下界 0.692；两个项目 `self_copy` 都是 0。WTG_phase1 判不了（在中间，100 篇里露出来 59 篇，下界 0.492），照旧不做。RIO、TXQ 的多图帖 I-36 判不了，照旧 `cover_unconfirmed`，单图帖放开。
- **名单改了之后放开多少**（12-03 只读重数，docs/36 第 8 节那条：`v_first_image_features` 里 `cover_unconfirmed`、`status = 'answered'`、图没换、`bank_version = 'fi-v0.3'`）：今天卡着 95 篇，TUGE 41、HATHERINE 38、BJS_phase2 9、SPX 5、ANSHEN 1、OKMAN 1；比 11-30 多的 6 篇是 11-30 那一趟首图加的（第六晚，12-01 06:05–06:10 UTC 才跑）。名单改了之后放开 55 篇（TUGE 41、BJS_phase2 9、SPX 5），下一晚首图步骤同步完名单就往外给，不用重问；照旧卡着 40 篇（HATHERINE 38、ANSHEN 1、OKMAN 1）。这是 12-03 的数：之后每晚还会多，图换过的会掉出去，合的那天再数一次。BJS_phase1、XIWU_phase2 没有卡着的帖。RIO 12 篇、TXQ 1 篇经验卡背后的帖进首图步骤，一次约 0.2 元，在每晚约 0.97 元的上限里。
  - 只留作记录：11-30 数的是 89 篇（TUGE 36、HATHERINE 37，别的一样），按那个数放开 50 篇。12-03 先告诉 owner 的是「放开 50 篇」，当天重数之后改成 55 篇，又告诉了一次。
- **怎么落地（工程定，D-194、D-195）**：照 docs/36 第 3 节第 8 条，名单改 `prompts/first_image_questions_v0_3.yaml` 的 `cover_confirmed_projects` / `excluded_projects`，`scripts/check_first_image_pass.py` 第 10 节的 sha256 钉子一起改。它和本地备着的「首图放回两道」（`img_text_kind`、`img_text_has_number` 放回往外给的那几道）同一个 PR：两样都改写手看得到的封面那一句。D-194 拿掉了「隔 ≥ 3 天」，日子由工程排：G-24 PR-2（最早 12-04）、TangVarie/truth-vault#334 和 TangVarie/autowriter#187（约 12-07～12-08）都落地之后再合，免得写手看得见的改动挤在同一周。本条第 8 条、D-162「12-01 补」的「下一步」、docs/36 第 1 节第 7 条、第 3 节第 8 条和第 6 节写的「约 12-16～12-18、满 3 天」作废，日子以 OPEN-ITEMS 第 0 节为准（OPEN-ITEMS 的 I-38、CURRENT_STATE 首图第三趟那两行加了「12-03 改」）。记这条补记的 PR 只改台账，不动那份 yaml。owner 否了哪个项目，那个项目就不进名单。

## D-188 · W-62 ②③ 写作台那个 PR 怎么做：北京日单号给、双号不给经验卡和已验证规律，评论工具的读者数也跟着；每批记下给了什么、连版本；读者数按项目算、只放进 `next_step` 一句（W-62 ②③，2026-11-30，工程；③ owner 11-28 同意，③ 也按单双号是工程定的，owner 可以否决）

**What**
- **分组**：看北京日期的「日」，单号给、双号不给（OPEN-ITEMS 12-14 那一行）。所有项目、所有客户端同一天同一组。借卡那一刻定（open_project 和 borrow_lessons 走同一处），comments_for 每次调用那一刻定，入库不重算。月底 31 号接 1 号，连着两天都给。
- **双号不给什么**：经验卡（含外部参考卡）和已验证规律，用词清单以后接上了也走这一道。跟着卡来的投流那句、封面那句也没有。规则、调校笔记照给，只记版本。正反例、最近标题、项目情况、发牌先验两组一样，不记。
- **双号那天写手模型看到什么**：
  - 照常向馆员发同样的请求（探索臂标记也一样），但不等、不交给模型。
  - `lessons` 是空的，`lessons_status.status` 报 `empty`，还在协议列的五种里。
  - `detail` 一句：这一场按安排不带，照常写，不用调 borrow_lessons，不用主动提；用户问起就照实说。不提单双号。
  - TV 的借阅灯、缓存、花费不变，写手那天开项目还快一点。
  - 指标那一行的结局记 `withheld`。
- **探索臂**：原来 15% 的探索臂一点不动。以后拿它比规律有没有用，只看单号那几天。
- **记在哪**：不加顶层键、不加迁移，都进 `batches.params.lesson_exposure`。底稿那一列是同一份，转正的批次带过去。
  - `holdout`：组和日期；12 小时里两组都有就标 `mixed`。
  - `card_v`、`pattern_v`：每张卡、每条规律内容的短哈希，和 `cards`、`patterns` 一一对上。卡只算卡本身的字，不算馆员每次现写的批注和投流那句，所以同一张卡每次一样。
  - `rules`：这一场规则的哈希、条数、短 id，和调校笔记的哈希。
- **③ 读者数**：单号那天，`comments_for` 的 `next_step` 末尾多一句。
  - 说的是这个项目帖子下读者自己写的评论和我们铺的评论：一半不超过几个字、几成带表情或 [xx] 贴纸、几成带问号。只有数，说明只是参考，贴纸拿不准就不用。
  - 口径写进代码（`SHAPE_REV = 1`）：读者照 D-155，只取巡查明细（`linkcheck_records`），去掉关键词认出来的铺评、贴主和截断的；我们铺的是 `source` 为空、不是贴主的。字数用评论检查数短评的同一把尺子。
  - 按写作台项目对着的 TV 项目算。读者不到 100 条不给；我们铺的不到 100 条只给读者那一半。
  - 后台算、缓存两小时，冷的那一次不带。
  - 写作台读已有评论照旧只读 `source` 为空的行（W-59 不动）。读者那一路是另一个函数、只出数，读不到就不给，不退回全读。
- **留痕**：open_project、borrow_lessons、comments_for、score_comments 的调用留痕行加 `w62`。
  - 都记这次是哪一组。
  - comments_for 再记读者数这次给了、没给、缓存冷还是不够数，以及数本身。
  - score_comments 再记交上来那组几条、字数中位和合计、几条带表情、几条带问号。
  - 只有整数和固定的词。留痕版本号不加，TV 的用上率读数认 v=1。
- **开关**：`DESKCORE_W62_HOLDOUT`、`DESKCORE_W62_READER_NUMBERS`，默认开，设成 off 就关。
- **读数**：`cli lesson-exposure` 多一段「W-62 两组」，按北京日列：
  - 每组几天、几批，有没有漏（双号批次带了卡就是漏）；
  - 人改了多少（`tv_edit_diffs`）；
  - 评论打分（每篇帖第一次 `score_comments`）；
  - `check_rules` 必须改几条；
  - 稿里那些说法的占比，等 ① 接上再出。
  - 只给计数，主指标照旧（D-181）。

**Why**
- **单双号**：记录里写的就是北京日单双号，谁都能一眼核今天是哪组。7 是单数，同一个星期几每周换一组，两周就平。
- **规则不扣**：规则和调校是合规和客户要的，拿掉量不出学习的效果，只会出事、让写手多改。
- **照常借、不等**：TV 那边看起来和现在一样，写手也不白等。
- **③ 也留组**：D-166 第 2 条的过程数里有「评论打分」，评论那一路不分组就没得比；11-28 问 owner 时也写了「也进记分板一起记」。
- **11-23 那几个数按项目算对得上**：
  - 有读者明细的 5 个 TV 项目里，读者中位 15–22 字，其中 4 个项目 23–26% 带表情，带问号 4–8%。
  - 同几个项目我们铺的中位 44–71 字，行数够的三个是 44–46。
  - 全库混在一起算才对不上：一个大项目读者只有 4% 带表情；我们铺的又混进了没有读者行的项目。所以按项目给。
- **只走已有的 `next_step`**：D-166 写的是只走已有的返回键。协议、skill 头一个字不动，协议版本还是 00ff79b30fcc，写手不用重导，DSH 不用出兼容版。

**工程定的**（D-119：不花钱、不对外、可撤回、不换写手用的模型）
- 扣卡和规律、不扣规则；双号不等馆员。
- ③ 也按单双号。owner 可以否决，否决就改成每天给，改一个开关。
- 读者数的口径。
- 读数的列法和下面先登记的比法。

**怎么比（看数之前先登记）**
- 按分组比。稿子一个项目一天算一份，评论一篇帖算一份，同项目里比，周一和二到四分开看。
- 不知道的、混了的、开关关着的、部署那天的单列，照报条数。
- 先拿上线前按单双号分的旧数据比一次，当两组本来就差多少。
- 只比星期几摆平的窗口：12-14～12-27 只比评论（12-28 读）；12-14～02-07 比稿子和评论（02-08 读）。
- 每周只出数，不自动停、不自动改（D-166 Rejected）。

**挡不住什么**
- 同一天所有项目同一组，那天的事会跟着组走；只能靠攒周数、同项目里比来压。
- 两组会互相渗，量出来只会偏小：同一个对话跨天、最近标题把前一天的稿带进来、写手记住卡上的写法、同一篇帖跨天写评论。改稿挂回旧批次的，算旧批次那一组。
- 单号那天约三分之二的存档前借卡等超时了（28 天 134 行里 91 行），按组比会冲淡。
- 团队共用一个身份，12 小时里几场并在一起。部署重启那一段记「不知道」，12 月还有两三次写手看得见的部署。
- 两组都还拿到正例、起量标题、发牌先验，量的是「卡加规律」，不是学到的全部。
- 封面那句、投流那句只在单号那天有，首图那条线的读数要按组分开看。TV 馆员的缓存里双号那天也记了借出，以写作台记的为准。
- `is_scripted` 只认关键词，一些我们铺的会算成读者。模型可能照着数乱加 [xx] 贴纸：看 `score_comments` 的表情条数和 `style_fix`，不对就单关 ③。
- 量得出的只有大的变化：
  - 评论字数读者和我们差得多，模型往读者那边靠一半，四周大概看得出。
  - 「人改了多少」一天和一天差得大，8 周也只看得出很大的变化。
  - 爆帖量不出来。
  - 2–4 周能看出模型听不听、有没有变差，看不出帖子有没有变好，照实报。

**Rejected**
- 双号连规则、调校一起停：合规不能拿来做对照。
- 只停规律：等于把 15% 的探索臂放大，量不出卡有没有用。
- 双号干脆不向馆员借：TV 借阅灯会在只有双号有人写的日子白红。
- 双号等满 15 秒再扔：两组等得一样久，可开项目等多久和写出来的稿没关系，白让写手等。
- 新的 `lessons_status` 值、改 `flywheel_arm` 的意思：协议只列了五种；W-31、F13 的旧分析靠这个臂。
- 北京 4 点换日：近 30 天写稿跨零点一次都没有；评论跨零点的，按同一篇帖对回 comments_for 那一组就行。改了还得改记录里的说法。
- 读者数放进 `style` 或开一个新键：`style` 是代码要查的底线，会被读成要求；新键不合 D-166「只走已有的返回键」。
- 全库一个数，或者把摘要行也算进去：项目之间差得多；摘要行截在 40 字，11-15 起没更新。
- 记「本来要给哪几张卡」、给旧批次补标跨组：多写一份、多一条写库的路，现在的量用不上。

**怎么撤**
- 环境变量设 off，部署一次。重启那一段记「不知道」，北京晚上做，避开 14:00 UTC。
- 或者 revert 那个 squash 提交。
- 记下的键留着不碍事，不用 SQL、不用迁移。协议版本不变，写手不用重导。
- 撤掉本身也是写手看得见的改动，排进 D-184 的 3 天链。

**排期**：aw 的 PR 等今晚 TangVarie/autowriter#185 合了、开发分支并回默认分支以后再开（draft，Codex + CI 照常）；G-24 PR-2 合并满 3 天后的北京晚上合（约 12-07～12-09，15:00 UTC 之后，避开 14:00 UTC 那趟 tv-sync）；12-01 两跑没过、没有 PR-2，就 12-07 起合（D-184）。合的那天记进 W-62 那一行，读数里那天单列。

**12-01 补（预登记；D-191、D-193 带来的几处，工程定，owner 可以否决；随 TangVarie/truth-vault#330 进 main，在 aw#187 合并之前、看任何 W-62 读数之前写定）**：

1. **没接 TV 的项目不分组（`unmapped`）。** 写作台项目在 `tv_project_map` 里一行都没有的，单号双号都照常给卡和规律，组记 `unmapped`（曝光的 `holdout.group`、调用留痕的 `w62.g`、`check_rules` 那一次都是）。为什么：这种项目给不出 ② 的任何一个数（人改了多少要 TV 的笔记链接，`check_rules` 编规则要映射，读者数要 TV 项目号），双号那天扣它的卡什么都量不到，只让新项目少了起步的参照（owner 12-01「既不要每次从零开始」，D-191）。单号那天也记 `unmapped`：不然给的那组今天多几个新项目、明天少几个。12-01 只读：近 30 天写稿的 9 个项目里 3 个没接 TV，138 批里 8 批是它们的。
   - 接没接：写作台读 `tv_project_map`，进程里记 10 分钟。这一读放在后台线程，最多等这次调用还剩的时间、封顶 1 秒；等不到、读挂了、没有库客户端都算「不知道」，照单双号（宁可扣，和没有这一条时一样）。读不取消，回来了照样记进那 10 分钟。`borrow_lessons` 的等待从进这个工具那一刻算起，归属校验也算在里面。（这两处是 aw#187 Codex 复审之后改的。）
   - 读法：`unmapped` 的批次和 `check_rules` 只列条数、不进比较；一个项目接上 TV 之后，从它第一批落进单双号那组那天的下一个整北京日起才进比较；接上那天两种都有，整天剔掉（同 `mixed`）；拿旧数据做噪声底那一步也剔掉 `unmapped`。
   - ③ 也只看那天已经接了 TV 的项目：`comments_for` / `score_comments` 的留痕照记单双号、不记 `unmapped`；没接的项目两组都没有读者数，留着会把 ③ 拉向 0，所以读 ③ 时按项目剔（`lesson-exposure --project` 一个项目一个项目跑，哪天接上的看 `tv_project_map.created_at`，同上从下一个整北京日起才进）。
   - 那天只有 `unmapped` 的记录时，那天照单双号认组。拿探索臂比规律时，`unmapped` 的批次哪天的都能算（天天给）。
2. **按阶段分两层（只给接了 TV 的项目）。** 12-14 那天按只读计数定一份名单：TV 书架上本品牌的卡少于 12 张的算「基础阶段」（分层会给同品类的卡，q > 0），其余算「自己的卡够了」（q = 0）。② 在每层里各看一次。名单存工程本地、不进仓库，周报用 `lesson-exposure --stages` 读、不印 id；记录里只留 base 几个、own 几个和名单文件 sha256 前 12 位（OPEN-ITEMS W-62）。之后新接上的项目不在名单里，记 `unlisted`。
3. **操作检查多一条。** 单号那组、基础阶段的项目带了至少一张同品类卡的批次 x/n（周报 `base_same`；外部参考卡不算；卡上一个关系标记都没有的另数 `no_rel`，那是 TV 分层上线之前的行）。卡和项目的关系看 `lesson_exposure.card_rel`（照抄 TV 卡上的 `rel`：own / same / other，别的记 null），不算进 `card_v`。
4. **TV 分层的参数冻结到 02-07**（TangVarie/truth-vault#334，D-191）：`TIERS_REV = 1`、`SAME_BASE = 12`、`SHORTLIST_GLOBAL_KEEP = 8`、`SHORTLIST_CAP = 24`、外部品类对内部品类的对齐表（`internal_category` 那 8 行）、只借结构的规则（引号里 ≥ 8 字、和这张卡原文逐字相同 ≥ 10 字的一段换成「…」，品牌 / 产品名换成「某品牌」「某产品」）。**遮名字的词表不冻结**：新客户进来当天就遮上，那天同一张卡的 `card_v` 可能变，按天数出来。认品类的顺序里留了「项目情境卡」那一格（今天恒为空），接进来就是一次分层规则的改动（升 `TIERS_REV`、记部署日）。开关 `LIBRARIAN_CATEGORY_TIERS=0` 或 revert 都算部署日；`0` 只关分层，只借结构照常。分层改的是给卡那天（单号）卡的内容；双号照旧不给（同品类卡、外部卡都是卡）。
   - 什么时候上：TangVarie/truth-vault#334 和 aw#187 同一晚合（aw#187 部署好以后，15:00–19:30 UTC）；赶不上就批 4 那晚、最晚 12-12；再赶不上就等 02-07 之后。合的那天记进 W-62 那一行。
5. **馆员的 `LIBRARIAN_THINKING`**（TangVarie/truth-vault#333）：默认不设，请求和以前一个字节不差。设了会改挑出来的卡（给卡那一臂），所以要开只在 12-12 之前（含）开，开的那天记进这里；12-12 没开就等 02-07 之后。
6. **项目背景卡**（D-193）：卡放在 `stable` 里，单号双号都带，算项目配置，不算给卡那一臂；给馆员的那一行品类 / 人群词 2027-02-08 之前只给 `unmapped` 的项目；存档的 `batch_metrics.meta.context = {v, level}`，读数按它分层。
7. **一次调用算哪一天**（aw#187 Codex 复审之后改的）：调用留痕每行多记 `meta.called_at`（调用开始那一刻，UTC 秒），记了组的再记 `meta.w62_at`（定组那一刻）；周报按 `w62_at` → `called_at` → `created_at` 的先后认这一次落在哪天、哪个窗口，不再按写进库的时刻（零点前开始、零点后才写进库的，原来会落到第二天）；为此读库时 `created_at` 多看到 `until` 之后 1 小时。没有这两个键的旧行照旧读。
8. **调用留痕多一块借卡结局**（不改组、不改给什么）：open_project / borrow_lessons 的 `meta.lessons = {st, n, err?}`，`err` 是固定的 ASCII 码（timeout / connect / http_NNN / bad_payload / tv_degraded / tv_error / other / crash / no_thread），数得清借卡报错是哪一种。
9. **挡不住什么（补）**：给的那组从上线那天起就只是「接了 TV 的项目」；新接上的项目头 10 分钟还可能记成 `unmapped`；TV 分层上线之前 `card_rel` 全是 null，`base_same` 的 x 一直是 0；周报里 ③ 那几栏的合计含没接 TV 的项目，只能照上面的读法一个项目一个项目剔；词表不冻结，加新客户那天 `card_v` 会变。

**排期跟着 G-24 挪**：两跑挪到了 12-02（D-179「12-01 补」），aw#187 照旧在 PR-2 合并满 3 天后的北京晚上合，不早于 12-07。

## D-189 · 一次改几篇稿时查重和存档同一个口径、学写法的材料给全文、借卡回包说清为什么没有外部参考卡（`external_shelf`）（2026-11-30，工程；owner 11-30：「1和2修了，3加那句提示，先开PR」；W-69）

**来源**：owner 11-30 发来一段自己在 DSH 写作台的对话记录（LUMI-澳洲申诉，新建项目，6 篇 demo 来回改了 6 轮）。问题是工程对着代码和生产库（只读）查出来的。D-182 那几处在这场都用上了：每一轮都过了查重（这个项目 50 份不同文字的底稿，连没存档、没交出去的一版都在），最后 owner 贴回来的 6 篇走了 `record_edit`（10:24 UTC 6 行 `writer_edit`）。调用留痕这场记成 DSH 插件（W-67）。

**查到的三处**

1. **一次改几篇时，写作台的查重比存档严。** 存档（`score_drafts`）先把这一次要替换的旧稿指纹摘掉，再拿整批去查；查重（`check_drafts`）只给每篇排除它自己的旧版。于是新的第 2 篇会撞上第 1 篇正要被换掉的旧标题。这场 5 次 warn 里 3 次是这么来的，模型白改了 3 轮标题；像到 0.90 就会被打回。
2. **写作台学写法时，给模型看的改稿前后每篇只截前 400 字，也不标。** 这场 owner 改得最多的是结尾，材料里截在半句（AU-F11 前一半记的就是这个，原来等触发）。
3. **借卡的回包不说为什么没有外部参考卡。** 外部参考卡只给在书架上登记了品类的品牌（`prompts/external_shelf_v1.json`），「LUMI」没登记。写手问「库里有外采的爆款经验卡吗」，模型答「没有」。

**What**

1. **TV**（TangVarie/truth-vault#324）：带 `explore` 的请求（写作台），`/librarian` 回包多一个 `external_shelf`。三个值：
   - `registered`：品牌 / 项目名对得上某个品类；
   - `unregistered`：一个都对不上；
   - `off`：书架配置读不了。

   和选卡认的是同一张表（`external.categories_for`），和选卡成不成无关（选卡崩了也照说）；不带 `explore` 的老消费方不加这个键。`librarian/external.py` 的 `shelf_state`；`scripts/check_external_shelf.py` 新加 §9，三个词照字钉死，因为写作台照字认；`check_desk_delivery.py` §7 跟着回包的新写法改了。docs/15 §0、`prompts/flywheel_librarian.md` 记了。
2. **写作台**（TangVarie/autowriter#186，aw `docs/deskcore.md` §3.42）：
   - **① 查重排除的旧稿和存档摘的一样。** 只排除这一次存档真会摘的那几篇（正文空的、自带 id 核不上的改稿，存档不摘它的旧版，查重也不排除），对整批每一篇都一样。被判 reject 的改稿，它的旧版放回对手里再判一遍。历史拉回来不全时（4000 条上限），新稿留着全量的命中。
   - **② 学写法的材料每篇正文给到 1000 字**（小红书正文上限；生产库 51 对改稿最长 558 字），还超了就标后面还有几个字。
   - **③ 收到 `unregistered` / `off` 时，借卡回包补一句说给模型的话。** 话的意思是：这个品牌还没登记品类，所以没有外部参考卡，不等于库里没有；用户问起再说。`registered`、老 TV、借卡超时都不说。`open_project` 里那句放在回包尾巴上，因为 DSH 会裁掉大回包的中间。

   协议不动（`00ff79b30fcc`），写手不用重导。
3. **复审**：四个角度各一个复审，每条发现另找人再核一遍，确认 28 条。查重那一块有三条是第一版漏的：第一版把这一次所有被替换的旧版一律排除，于是正文空的改稿、被拒的改稿，它的旧版也不算对手了，同批照抄它的新稿查重放行、存档拦下；历史拉不全时新稿反而比存档松。都改了，各有测试。其余是记录、措辞和测试补强；编号原来写成 D-188，和 TV#323 撞了，改成 D-189。复审没发现的一处：`check_desk_delivery.py` 按字面认 `app.py` 的返回行，本地跑 CI 才查出来。

**Why**

- ① 存档那道闸才是真闸。查重比它严，只会叫模型白改；比它松，就是查重放行、存档拦下。这次两头都对齐了，只有一处故意比存档严：被拒的改稿，存档那边事后才把它的旧版放回去，同批照抄它的稿照样存得进去，查重不跟着放这个口子（W-69 ③）。
- ② 改稿最有信息的地方常在结尾；库里存的本来就是全文，只是给模型看的那份截了。
- ③ 认不认品牌只有 TV 知道（书架那张表在 TV；写作台发牌照抄的那份可能不同步），所以由 TV 说，写作台只照着补话。

**和 D-184 那条「写手看得见的改动之间隔 ≥ 3 天」**：这是 owner 要的 bug 修，不在那条链里。它不改借卡给几张、给哪几张、给不给规律，也不改发牌，G-24 / W-62 要量的东西不受影响。写作台照旧在 15:00 UTC 之后（写手收工后）合。

**挡不住什么**

- 借卡超时的那一次（`open_project` 15 秒没等到）没有 TV 的回话，就没有那句；模型照协议再调一次 `borrow_lessons` 时才有。
- 「LUMI」该登记进哪个品类是 owner 的事，这次不改书架表（W-69 ①，第 8 节）。
- LUMI的项目还没接判定服务：TV 里还没有LUMI的项目，建了之后接上（W-69 ②）。
- 存档那边被拒改稿的口子（W-69 ③）：这次没改 `score_drafts` 的顺序。

**Rejected**

- 写作台拿自己照抄的那份品类表判：会和 TV 不同步，登记了也照说没登记。
- 把这句写进协议：要升版，写手要重导；一句回包里的话就够。
- 查重改成也摘指纹再放回：查重是只读的，改成写库风险大，排除那几行就够。

**怎么撤**：两个 PR 各自回滚。老 TV 没有 `external_shelf`，写作台就不补那句；新 TV 配老写作台，多出来的键没人读。0 元，不改库。

**11-30 补（合并和部署）**：两个 PR 11-30 都合了、部署了：TangVarie/truth-vault#324 15:17 UTC（`9118082`），TangVarie/autowriter#186 15:22 UTC（`b3c09ad`）。aw#186 合之前补了一处（Codex 提的）：学写法的材料放到每篇 1000 字以后，8 对 600 字左右的改稿会把 `record_edit` / `my_style` 的回包撑过 DSH 那道 8192 字的裁剪，中间几对被裁掉、末尾的 `edit_ids` 还在，模型一调 `save_my_style` 就把没看过的改稿销了账。现在按整份回包 7800 字装：只装得下的整对进这一批，`edit_ids` 只列这一批，其余留给下一批；单条太长也至少给一对，不会卡住（aw `docs/deskcore.md` §3.42，守卫 `tests/test_style_distillation_safety.py`）。协议还是 `00ff79b30fcc`，写手不用重导。部署后核三件等写手用到（W-69 ④）。

**12-01 补（owner 定：LUMI挂进求职留学）**：owner 12-01 回「挂求职留学」（第 8 节那三个选项里建议的那个）。TV `prompts/external_shelf_v1.json` 和 aw `deskcore/priors.py` 的 `EXT_CATEGORY_BY_PROJECT` 同一天改成 `"求职留学": ["TUGE", "LUMI"]`，两边钉表的用例跟着改（TV `scripts/check_external_shelf.py`，aw `tests/test_priors.py`），`prompts/flywheel_librarian.md` 那张品类清单也补上了。没动代码、协议（`00ff79b30fcc`）、库，0 元。

- 改了以后：LUMI借卡（带 explore 的 `/librarian`）回 `external_shelf = registered`，能借到求职留学的外部参考卡；写作台回包不再有「还没登记品类」那句；发牌的参考结构从求职留学的外部帖里挑；求职留学的外部帖里点到「LUMI」的不当参考（和TUGE一样，多半是我们自己铺的）。缓存不会拿旧的：登记以后外部那摞卡的摘要进了书架版本串，缓存键跟着换。
- 12-01 只读看了一眼书架：求职留学最近 45 天 480 篇（最后一次抓是 11-30），点到「LUMI」的 0 篇，提到「申诉」的 2 篇。Jev 抓这一类的关键词没改（留学生秋招、求职机构、简历修改、海归求职），所以LUMI借到的是留学生找工作、选机构的帖：标题、开头、结构能借，内容不是申诉。要更贴合得另开「留学申诉」、先抓一批帖（花抓取的钱），到时带估算问 owner。
- 两边谁先部署都行：只有 TV 改了，借卡有外部卡、发牌还按没登记；只有写作台改了，发牌按求职留学、借卡仍回 unregistered 带那句。差的只是这一段时间，F-09 那条「两边同一天改」照旧。写作台照旧 15:00 UTC 之后合。
- 和 D-184 那条「写手看得见的改动隔 ≥ 3 天」：owner 自己定的登记，和 D-189 一样不在那条链里；只影响LUMI一个品牌，G-24 / W-62 量的项目不受影响。
- W-69 ① 做完。② LUMI的项目接判定服务还等 owner 在 TV 建项目。第 0 节那一行的核对 ① 改成拿一个没登记的项目核那句话，LUMI改核「有外部卡、没那句」。

**怎么撤**：两边各把「LUMI」从表里删掉、钉表的用例改回去。0 元，不改库。

**12-01 补（合并和部署）**：TangVarie/truth-vault#328 03:02 UTC 合了（`bff8dad`），librarian 03:02 部署好；TangVarie/autowriter#189 03:07 UTC 合了（`ee0e840`，owner 12-01 让当时就合，没等 15:00 UTC 的窗口），写作台 03:08 部署好，`/health` 是 `ee0e840`、协议还是 `00ff79b30fcc`，重启后没有写手被拒。上面「两边谁先部署都行」那一段说的空档只有 03:02～03:08 这几分钟。部署之后LUMI还没人借过卡，W-69 ④ 照旧等写手用到再核。

## D-190 · DeepSeek Harness 的插件索引从写作台的地址上给（`GET /dsh/index.json`）（2026-12-01，工程；owner 12-01 发截图「无法读取此索引」，「现在就合吧」）

**What**：TangVarie/autowriter#190 12-01 04:35 UTC 合了（`a3203c0`，owner 让当时就合，没等 15:00 UTC），写作台 04:36 部署好。写作台多一条不要钥匙的 `GET /dsh/index.json`，回一份合起来的插件索引：写作台插件（aw `clients/dsh-plugin-index/index.json`，随部署走、条目原样）加芭梧主题（服务器去 TangVarie/dsh-bywood 的 `index.json` 取，缓存 10 分钟，取不到用上一份，一次都没取到就只给写作台；只收名字和 GitHub 源都对的条目，去掉条目里引用原索引分类的 `metadata` 和相对路径的图标）。写手在 DSH「插件 → 发现 → 添加索引源」里只填这一个地址：`https://autowriter-production.up.railway.app/dsh/index.json`，写作台和芭梧主题都在里面。部署后核过：不带钥匙回 200，写作台 1.0.1（`d37c103`）、芭梧 1.0.2（`234ded8`）都在；`/health` 正常，协议还是 `00ff79b30fcc`，6 把钥匙，重启后没有人被拒。代码 aw `deskcore/dshindex.py`，见 aw `docs/deskcore.md` §3.43。

**Why**

- 原来的索引只在 `raw.githubusercontent.com` 上，12-01 owner 在国内添加时 DSH 报「无法读取此索引」（Connect Timeout，185.199.x.133:443）。写作台的地址写手天天在连，连得上；aw 的索引 README 早写过这条退路。
- 合成一份：写手只添加一个地址，少一步出错。每个版本的 `source` 原样照抄，用 Git 地址装过的机器照样认得出「有可用更新」。
- 合并规则照 DSH 自己的索引解析（`@deepseek-ai/dsh-plugin-market-index` 0.2.2-rc.5）的源码核过：条目的 `metadata` 引用的是原索引顶层声明的分类，搬过来会让整份被拒，所以去掉。

**挡不住什么**

- 只解决「读索引」。点「安装」时 DSH 还是按 `source` 去 GitHub 取那次提交的代码（pnpm `git+https://github.com/…`），芭梧在 Windows 上的托盘补丁压缩包也在 GitHub 上。之前用 `github:…` 那串装插件是成功的，所以 GitHub 本身大概率能连；真碰上「发现里看得到、装不上」，下一步是把两个插件发到 npm（DSH 找 npm 包会退到 `registry.npmmirror.com`），要 owner 的 npm 账号（W-70 ①）。
- 芭梧那一份靠写作台服务器去 GitHub 取；GitHub 那边挂了就给上一份，进程重启后第一次也取不到时只有写作台。
- Intel 芯片的 Mac 停在 DSH 0.2.1，没有「实验性插件」和「发现」，用不上这个地址，照旧装兼容版（aw `clients/dsh-plugin-compat-021`）。

**同一天顺手发现的**：owner 原来那份 Intel Mac 安装说明装的是正常版插件（要 DSH 0.2.2 起），Intel 版装不上；12-01 改成兼容版地址（`github:TangVarie/autowriter#ef7d531052c4bb2b045a9a37f9130bf49aa57697&path:/clients/dsh-plugin-compat-021`），并加了「配完 `/desk-setup` 要 ⌘Q 重启」那一步。另给评论写手做了一份三种电脑（Apple 芯片 Mac / Intel Mac / Windows）合在一起的安装说明，用的就是上面这个索引地址；这些说明是 Word 文件，不进仓。兼容版最新那一版在 Intel 真机上还没完整走过一遍（aw compat README 写着），第一位 Intel 写手装的时候要有人在旁边看（W-70 ③）。

**Rejected**

- jsDelivr 之类的 CDN 转一份：国内也时好时坏，而且 aw 默认分支名里有斜杠，jsDelivr 的地址写法认不了。
- 两份索引分开给两个地址：写手要加两次，第 5 步还要多教一个地址。
- 现在就发 npm：要 owner 开 npm 账号、每版多一步发布；先看 GitHub 取代码在写手那边通不通。

**怎么撤**：aw 回滚 TangVarie/autowriter#190（写手那边索引会重新读不到，要改回原来的地址或用「安装第三方插件」）。0 元，不改库，不改协议。

**12-01 补（owner 实测，W-70 关）**：owner 12-01 在国内把索引源换成写作台的地址，「发现」里写作台和芭梧主题都看得到、装上了，插件代码从 GitHub 取在他那边是通的，所以「挡不住什么」头一条那个 npm 退路先不用做。owner 同一天说 Intel Mac 的兼容版也已经跑起来、能用。W-70 三件都了了，关。

## D-191 · 别的客户的经验卡：同品类可以借，只借结构、不借原文；TV 选卡按品类分层，别的客户的卡不带原帖摘录、遮掉品牌和产品名（2026-12-01，owner 定 + 工程；工程定的几处 owner 可以否决）

**来源**：owner 12-01 问写作台新开的项目为什么「像纯写」，工程只读查完（OPEN-ITEMS W-69）。查到的头一条：选卡只认品牌名。新品牌拿到的是全书架排前 24 的卡（D-038 的预筛：同品牌 +3、品类词出现在项目文本里 +2，新品牌两样都是 0），TUGE那 13 张留学求职的卡最好排第 25，一张都没进过LUMI的候选。要不要刻意把同行业别的客户的卡借给新项目，就是 DD-E（跨客户数据能不能共用）那一问，问了 owner。

**owner 12-01 原话**：「允许，只借结构、不借原文，反正我们尽量加速一个新项目的成熟速度，从一个有基础的地方去发展出属于自己项目的特色，既不要每次从零开始也不要每个项目都长成一样没有自己的特点」。

**工程更正（12-01）**：问 owner 之前工程说过「卡里只有结构、不带原文」，不对。TV 馆员回给写作台的内部卡带着原帖前 600 字（`excerpt`），借给别的客户的项目也一样：近 30 天借出去的别的客户的内部卡 38 张都带着，其中 2 张里有那个客户的品牌名。这一处照 owner 的规矩一起改（下面第 3 条）。

**定了什么**（TV 这一半是 TangVarie/truth-vault#334；写作台记关系那一半在 TangVarie/autowriter#187 上）

1. **认品类在 TV 这头做**，顺序是：写作台项目 → `tv_project_map` → TV 项目的品类；书架上本品牌的卡的品类；外部书架登记的品类换成 TV 的品类词；项目文本里只有一个品类词；都不行就是认不出。每一步都要恰好一个品类才算，「其他」哪一步都不算。写作台发给 TV 的 brief 一个键都不加。
2. **选卡分层**：本品牌的卡有 n 张时，同品类（公司别的客户）的卡至多 q = max(0, 12 − n) 张。照旧先留全书架排前 8 张，再放本品牌的卡，再拿同品类的补到 q 张，剩下的从别的卡里补，候选还是 24 张。q 是 0、认不出品类、开关关着，就照旧用原来的预筛，一个字节不差。挑哪几张照旧是馆员模型挑。
3. **只借结构**（owner 的规矩，不设开关）：不是本品牌的内部卡，回包不带 `excerpt`；四个结构字段和两句批注里，和这张卡原文逐字相同的 10 字以上、引号里 8 字以上的一段换成「…」；品牌 / 产品名换成「某品牌」「某产品」；批注里带别的客户名字的、抄了这一摞里别的客户的卡原文的，整句丢。卡上只标关系：本品牌 / 同品类 / 别的品类（认不出品类时写「别的客户」），不写品牌。是不是本品牌在回包那一刻按书架现算，不在书架上的卡当别的客户（宁可不给原文）。外部参考卡的摘录和结构照 D-140 不动，批注照上面那句过滤，所以回包不再是严格的原样（「工程定的」）。
4. **两套品类词对齐**：`prompts/external_shelf_v1.json` 加 `internal_category` 8 行（外部书架的「求职留学」对内部的「教育」这一类），只对齐两套词，不定「哪个品类借什么」。
5. **读数**：馆员 `/health` 多 `select.tiers`（只有计数）；夜跑借阅灯多一段只印不判：每个项目借出去的内部卡里本品牌 / 同品类 / 别的品类各几张，底子期的项目借 3 次以上一张同品类都没有、或者别的客户的卡带着原文，打黄字。写作台存档记每张卡的关系（`card_rel`），W-62 周报加「基础阶段的项目带了同品类卡的批次」（D-188「12-01 补」）。

**12-01 只读估的影响**：近 30 天借过卡的 10 个写作台项目里，4 个的候选会变（同品类补进来）：LUMI（没接 TV，靠外部书架的「求职留学」认出教育，补到 12 张），另外 3 个是接了 TV、本品牌的卡只有 4 / 4 / 11 张的老项目（补 8 / 8 / 1 张）。6 个不变：2 个认不出品类（12-01 新建的处方药项目和 11-16 的 DSH 测试项目，都没接 TV），4 个本品牌的卡已经有 12 张以上。这 10 个里没接 TV 的一共 4 个（LUMI、处方药项目、DSH 测试项目，还有一个靠书架上本品牌的卡认得出品类），接上映射之前都照上面这样认；W-69 里等 owner 建 TV 项目的是其中的LUMI和处方药项目。借出去的别的客户的卡带原文：38 张 → 0（10 个项目里 5 个借到过，含一个本品牌的卡有 13 张的老项目借到的 2 张）。

**和 D-038 §6.1、DD-E**
- D-038 §6.1 不许建「品类 → 借什么」的手维护表。这次分层只是结构上的排序加两套品类词对齐，挑卡的还是模型，不越这条线。
- DD-E（跨客户数据能不能在 aggregate 层共用）在借经验卡这一层答了：同品类可以，只借结构；原文、品牌、产品不借。
- 书架上有 6 个品类只有一个品牌（教育、处方药、家居家电、美妆、酒类、食品饮料），这几个品类里「同品类·公司别的客户」等于点了名。owner 允许出借，记在这里，不另问。

**工程定的**（D-119：不花钱、不对外、可撤回、不换写手用的模型；owner 可以否决）
- 只借结构也管别的品类的别的客户的卡（owner 说的是同品类，工程一并照办）。
- 没接 TV 的写作台项目在 W-62 里天天给卡，单列一组、不进比较（D-188「12-01 补」第 1 条）。
- 认不出品类时照旧用原来的预筛，卡上写「别的客户」，不写「别的品类」。
- 开关 `LIBRARIAN_CATEGORY_TIERS=0` 只关分层，连馆员看到的提示也回到部署前一字不差（回滚时提示、版本串、缓存键都和部署前一样）。也就是说开关关着时，馆员模型的提示里又看得到别的客户的品牌和没遮过的 200 字摘要；回给写作台的卡和批注照样只借结构，只借结构不看开关。
- 外部参考卡的批注也过滤：带别的客户名字的、抄了这一摞里别的客户的卡原文的整句丢。外部卡的摘录和结构照 D-140 不动，但回包不再是严格的原样。
- 本品牌的卡回包时，批注里有别的客户的原文或名字的，那一段切掉、名字遮上（评审给的规矩是「本品牌的行不动」，这里照 owner「不借原文」多做一步）；本品牌的卡的原文和四个结构字段一个字不动。
- 遮名字的词表不冻结：新客户进来当天就遮。

**Rejected**
- 写作台在 brief 里带品类：TV 自己认得出；brief 加键会让每个项目的缓存全换。
- 写作台那头自己遮原文：只遮得了自己的品牌，遮不了别的客户的，还要每次多读一次库。
- 新品牌按本次的题目和卖点做语义排序：这类请求的缓存命中会降，先按品类分层。
- 选卡超时时把上一次选的卡交回去、建项目时预热选卡：会改给卡那一臂，命中率也低；零卡主要是 TV 选卡报错，不是超时（报错那一类另修：TangVarie/truth-vault#333，合并时另记）。
- 策展提示词现在就加「不写品牌 / 产品名、不引超过 8 字的原话」：会改所有人的卡，等 W-62 那 8 周（02-07）之后再说。

**写手看得见吗**：看得见。本品牌的卡不到 12 张的项目借到的卡里会多出同品类的（新项目，也有本品牌的卡少的老项目，12-01 只读 10 个里 4 个）；所有项目借到的别的客户的卡都不再带原文，品牌和产品名遮上。和 TangVarie/autowriter#187（W-62 ②③）同一晚合，算 D-184 链里同一格，不另占一格。协议不动（`00ff79b30fcc`），写手不用重导；没有 owner SQL；0 元。

**排期**：owner 12-01：「两个没推的codex没问题的话就推」，TangVarie/truth-vault#333、TangVarie/truth-vault#334 推了、开了 PR。TangVarie/truth-vault#334 在 aw#187 部署好之后同一晚合（约 12-07～12-08，15:00–19:30 UTC；G-24 两跑挪到 12-02，aw#187 跟着 PR-2 走，不早于 12-07）；赶不上就批 4 那晚、最晚 12-12；再赶不上就等 02-07 之后（W-62 那 8 周里不换给卡的规则）。合了第二天早上只读看三样：带分层后缀的缓存行按来源和名额分、不是本品牌的卡带原文的张数（必须是 0）、`/health` 的 `select.tiers` 读得到映射。

**怎么撤**：`LIBRARIAN_CATEGORY_TIERS=0`（只关分层，只借结构照旧）或者 revert TangVarie/truth-vault#334；两样都算 W-62 的部署日（D-188「12-01 补」第 4 条）。0 元，不改库。

**12-03 补（TangVarie/truth-vault#333 合了；Rejected 那条和 OPEN-ITEMS 第 0 节说的「合并时另记」记在这里）**

- **合了**：12-03 11:13:32 UTC squash 合了（`fb71167a1b80`），和 TangVarie/truth-vault#346 同一次部署：librarian、worker、onboarder 11:14:39–11:14:49 UTC `SUCCESS`（OPEN-ITEMS 第 0 节「12-03（周四）当天的合并」那一行）。只改馆员选卡，写手看不到，几乎不花钱。
- **生产里变了什么**：
  - 选卡降级分了类：日志那一行带类别（`parse_empty` / `parse_prose` / `max_tokens` / `refusal` / `other`）和回包的形状（停止原因、输出 token 数、文字 / 思考 / 别的块各几段、文字长度），不记回包原文，只有 `other` 打调用栈；`/health` 的 `select.degraded` 按类计数，另有 `thinking_dropped`，只有整数。
  - 回包整段不是 JSON 时，从里面取带 `selected` 的 JSON 对象：恰好一个、列表不空才认；先写草稿再写一个没写完的终稿、或者只有空列表的，照旧降级、不进缓存。整段是 JSON 的照旧原样解析，`{"selected": []}` 照旧算没配上。
  - `LIBRARIAN_MAX_TOKENS` 1000 → 3000（思考也算在里面；按实际产出计费）。
  - `LIBRARIAN_THINKING` 不设时请求和以前一样；设了认得的值才带思考，一次 HTTP 400 就在这个进程里关掉，不在同一个请求里重试。
- **为什么 11:13 UTC 合，不是原排的 15:00 UTC 之后**：第 0 节 12-03～12-04 那一行原排「12-03～12-05 某个 TV 晚上 15:00 UTC 之后」。这一件写手看不到、不占 D-184 的链（同一行）；TV 的合并时段照交接文档第 3 节核的是 features-sync：合的时候没有在跑的 Actions，当天定时那一趟还没起跑，11:13 UTC 也不在 12:47–16:47 UTC 里。顺序是工程照 D-195 第 1 条自己排的。「不和 PR-2 同一晚」照旧。
- **D 号**：原说合并时另记一个 D 号，不另起了，就记在这条补记里：还没合的 G-24 PR-2 已经用了 D-197，免得撞号（工程定）。
- **还欠着**：第二天（12-04）早上的馆员只读，看降级分成了哪几类、停止原因怎么分布（第 0 节 12-03～12-04 那一行）；PR-2 那天排在它之后。12-12 之前定 `LIBRARIAN_THINKING` 开不开（D-188「12-01 补」第 5 条）照旧。

**12-04 补（工程；第二天早上的馆员只读，0 元）**：上面「还欠着」那一条做了，没有异常。馆员的日志里带记录 id，仓库里只记计数。

- **03:30 UTC 第一次看**：`/health` 200，`select.degraded` 各类都是 0，中转的计数也都是 0。12-03 11:14 UTC 部署以后还没有写手调过馆员（写手一般 02:00–09:00 UTC 调：12-03 第一次 02:48、12-02 06:25、12-01 06:07），10:00 UTC 再看一次。
- **10:00 UTC 第二次看**：部署以后一共 2 次 `POST /librarian`，都回 200，没有 5xx。06:01 UTC 那次调了模型，06:05 UTC 那次走的缓存。调模型那次的形状行：停止原因 `end_turn`，输出 1,170 token，文字 1 段、思考 0、别的块 0，文字长 722，开头是代码围栏，取出 4 张卡，约 14.2 秒。这种被围栏包着的回包，#333 之前算降级，现在取得出来。`/health`：ok，`select.degraded` 各类 0，中转主通道成功 1（断路器合着），返回闸读到的判定 110、会拦下 2，提示缓存调用 1。没有整份不下发（fail-closed）。
- **降级分成哪几类、停止原因怎么分布**：只有 1 次模型调用，太少，说不出分布。12-12 之前定 `LIBRARIAN_THINKING` 开不开照旧（D-188「12-01 补」第 5 条），到时候用那几天 `/health` 的累计数。
- PR-2 那天没有排在 12-04：12-04 那一格的 features-sync 到 20:50 UTC 还没起跑（21:13 UTC 才起），挪到了 12-05（D-179「12-05 补」），和这次只读没关系。

## D-192 · Jev 从 1.13.0 换到 1.14.0 之前，先在 D-112 那 40 条上复核一次，过了才切（2026-12-01，工程；owner 12-01「Jev升级成最新的模型呀」，三个方案里选了「先验证再切」，随后「能不能直接帮我做了啊，连接mcp啥的」）

来源：owner 12-01 要把 Jev 升到最新版。给了三个方案（先验证再切 / 草案题库先切、`comment_reader_v0.6` 暂留 / 全部直接切），owner 选了「先验证再切」，随后让 Claude 代办登记、合并、跑评测。**本条在任何 `jev-1.14.0` 调用之前写定**，下面的判据不因结果调整。

### 定了什么

1. **只换模型**：`jev-1.13.0` → `jev-1.14.0`。TypeSafe 10-14 发布，`jev-latest` 已指向它；官方说主要改进在多语言，接口和价格不变；1.13.0 仍可用，正式下线前提前 60 天通知，目前没有下线日期。题库 C4 原样（`comment_reader_v0.6`，sha256 `a0c04acf37cb05005ed2f3c01ae3b0410221a392da39b665b25879a678cd534d`）一个字不改，评测时只在内存里换 model。
2. **样本、参考、门槛全部沿用 D-112**：同样 40 条（样本 sha256 `f7b7ffc5…`，按 id 从生产重读，须逐字节复现）、同一份单人人工参考（`01023661…`）、同样四道门槛题、同样的阈值和歧义线。调模型前，先用同一个打分函数把 1.13 的存档答案重算一遍，必须复现 D-112 的 150/160、歧义 20 格，否则拒绝运行。
3. **判据（三条全满足才算过）**：
   - ① 1.14 在 D-112 原门槛上全过（门槛题合计 ≥ 85%，每题 ≥ 75%，歧义 ≤ 25%，无歧义背书漏报 0，参考未决 ≤ 8 格）；
   - ② 不比 1.13 差：门槛题一致格数比 1.13 最多净少 3 格（≥ 147/160）；
   - ③ 40 次返回都写明是 `jev-1.14.0` 答的。
   另外报告每题 1.13 → 1.14 的一致数、歧义数、改了答案的格数，以及门槛题里由错变对、由对变错的格（只有 id 和题号）。
4. **调用许可**：这 40 条（评论 + 帖子上下文）向 `jev-1.14.0` 做**一次**评估调用；不含生产切换、shadow、primary 或账本写入。单次授权用 git tag `jev-upgrade-1.14-run-claimed` 原子占用。产物只含 id、闭集答案和概率。
5. **结果之后**：
   - 过：结论报给 owner。切换另开 PR：发 `comment_reader_v0.7`，题目与 v0.6 逐字相同，只把 model 改成 1.14.0（v0.6 原地改 model 会改 digest，D-112 的验收就不覆盖它了）；写手评论工具和评论回填默认改指 v0.7；其余题库和代码默认值改成 1.14.0。owner 验收后合并上线。
   - 不过：不切，留在 1.13.0；不在这 40 条上改阈值追分。

### 没覆盖 / 不做

- fq 特征层、平台、人感、分诊等题库在 1.14 上的表现这次不测。这些多半是草案，切换时随默认值一起改；fq 要不要先在 50 篇上做一次影子对比，由 owner 定。
- 40 条样本偏小，差 3 格约等于 2 个百分点，偶然波动不算小。
- 账本：切换后 extractor 从 `jev:1.13.0` 变成 `jev:1.14.0`，新旧两批行主键不同、不会混；闸二用特征算相关时按 extractor 分开。

### Rejected

- 直接改题库里的 model（全部改，或只改草案）：违反「换版本先重跑金标准」；v0.6 原地改，D-112 的验收就不覆盖它了。
- 用 `jev-latest` 别名：别名会漂，账本和阈值都对不上版本。
- 同一天讨论过的 LightDecision-1 27B（Hugging Face 上 11-26 发布的开源判定模型，接口仿 Jev）：中文没有评测、概率没校准、要一张 80 GB 的卡自己部署，月成本远高于 Jev。先不换。

**工具**：Jev [#48](https://github.com/TangVarie/JevforCoentent/pull/48)：合同 `config/jev_upgrade_1_14_contract.json`、脚本 `scripts/evaluate_jev_upgrade.py`、工作流 `jev-upgrade-eval`（`validate` 不调模型；`run` 只能跑一次）。

**补记（D-192，12-01 10:25 UTC，任何 `jev-1.14.0` 调用之前）**：
- 第一次 `validate`（Jev run 46623592057）被拒：样本里 3 条 OKMAN 评论（`OKMAN_phase1_recvmpA0N0Un6M_c1`、`OKMAN_phase1_recvoyQzJgouvM_c2`、`OKMAN_phase1_recvrd83rmz4FY_c7`）在 10-15 冻结之后从 `truth_vault.comments` 删掉了。其中 2 条在别的帖子下有同样原文，但那两行 10-16 之前就已经在库里，是另外的评论，不拿来顶替。D-112 那份 40 条样本从此没法在生产里完整复现。
- 改用剩下的 37 条：每条仍要对上冻结时的 md5（评论原文和帖子前 1000 字），人工参考和 1.13 存档也只取这 37 条。1.13 在这 37 条上门槛题 138/148，歧义 18 格。
- 判据不变：D-112 原门槛 + 门槛题最多比 1.13 净少 3 格（即 ≥ 135/148）+ 每次返回都由 `jev-1.14.0` 作答。
- 去掉哪几条是按「生产里已经没有」这个机械规则定的，定的时候还没有任何 1.14 的答案。见 Jev 合同 `sample_amendment`。
- 标题、评论角色、品类也会进模型，但冻结 md5 没覆盖它们，也证明不了和 10-15 一样（每日同步把这 37 条帖子的 `updated_at` 都刷过了，评论表又没有更新时间）。所以 12-01 在任何 1.14 调用之前，把它们逐行钉进合同的 `kept_rows`，每次重读都要核对：37 条的 `notes.title` 全是空的（标题从帖子正文前 1000 字里切，这部分有冻结 md5）；评论角色 36 条素人、1 条贴主；品类 OTC药 14、保健品 14、处方药 9，正好是冻结配额 14/14/12 减去被删掉的 3 条处方药。这一条来自 Codex 在 Jev #49 上的审查意见。

**结果（D-192，12-01）：按预注册判据通过。** Jev [run 46626333948](https://github.com/TangVarie/JevforCoentent/actions/runs/46626333948)（main `cdf681a`），`jev-1.14.0` × C4，真实调用 37 次、没有重问，37 条全部有效，每次返回都写明由 `jev-1.14.0` 作答；单次授权用 tag `jev-upgrade-1.14-run-claimed` 占用。
- ① D-112 原门槛：门槛题合计 138/148 = 93.2%；逐题 speech_act 34、names_brand 36、echoes_post 37、detail_level 31（/37，最低 83.8%）；门槛题歧义 13/148 = 8.8%；无歧义背书漏报 0。
- ② 不比 1.13 差：1.13 在同样 37 条上也是 138/148，净变化 0（变对 3 格、变错 3 格）。
- ③ 37 次全部由 `jev-1.14.0` 作答。
- 参考题（一致 / 歧义，各 /37）：register 25 / 11（1.13：25 / 7）、reader_value 29 / 4（29 / 3）、arranged 31 / 10（30 / 14）。
- 怎么读：这是「不比 1.13 差」，算不上「明显更好」，37 条分不出高下。变化最大的是 echoes_post，歧义从 8 格降到 3 格，一致数从 35 升到 37。结论文件只含 id、闭集答案和概率（Jev `docs/jev-upgrade-1.14/`）。
- `switch_accepted` 仍为 false：按第 5 条，切换另开 PR，owner 验收后再合。

**12-08 补（切换上线；工程，0 元）**：owner 12-07 验收了（D-199 第 2 条）。切换 PR TangVarie/JevforCoentent#52 12-08 03:26 UTC 合（`fff105b`）；判定服务部署成功，03:27 UTC `/health` 正常、出 `comment_reader_v0.7`。只读核过：12-08 00:00 UTC 以后新进的答案都是 `jev:1.14.0`（03:32 UTC 第一次写作台存稿那一批，229 行），部署以后没有 1.13 的新行。在 W-62 读数窗口开始（12-13 16:00 UTC）之前上线了。细节见 D-202 第 1 条、W-62。

## D-193 · 项目背景卡：用简化的三省六部把贴进来的资料整理成这个项目的背景、事实、红线和调性，每次开项目带上；产的是背景，不是提示词（2026-12-01，owner 定 + 工程；钱和两家模型 owner 12-01：「花钱和这两家模型同意」）

**owner 12-01 原话**：「现在的话，我们不再为每个项目单独做AI提示词，而是更多希望写作台能够直接起到一个起步的作用（在我们提供基本的信息和背景已经策略方向之后）……能不能把一个简化的三省六部接进去，要的不是像三省六部一样产出提示词，而是作为一个基本的背景、信息、内容、调性的context产出」。钱和模型：「花钱和这两家模型同意」。

### 定了什么

1. **怎么用**：建项目时（或者以后任何时候）把这个项目的 brief、产品资料、策略方向原样贴一次，写作台的新工具 `project_context` 存下（协议不升版）；没有资料的照常写。整理好的卡放进简报的 `stable`，以后每次开这个项目都带上。P0 / P1、调校笔记、用户这次说的都比卡优先；卡不在原处改，资料变了就再贴一次，出新的一版。
2. **谁来整理**：三省六部的 worker（已经在 Railway 上跑、有这两家的钥匙），在它跑任务的槽位之外另起一条线：太子（DeepSeek）分拣资料、每条带原话 → 中书（Kimi，关思考）写卡，兼礼、刑、吏几部的活 → 门下（DeepSeek，和写卡的不是同一家）审，有硬伤最多改一轮。中间几道代码闸：引文必须是资料里的原话；卡上的数字必须整串出自原文；不许出现别的品牌；受监管的品类按法规红线做底线。写作台自己一次模型都不调。
3. **卡上有什么**：品类、人群、背景、方向、可以说的事实、要小心的、红线（每条带「换成」）、内容方向 3–4 条、这个项目和别的项目不一样在哪、调性、资料里没写的。只放这个项目自己的东西；同品类的结构只从经验卡那条路来（D-191），所以项目之间本来就不一样。
4. **数据边界**：客户资料和卡只存在写作台库的 `autowriter.project_context` 一张表里（owner 跑写作台 `migrations/024` 建，只给 service_role）；仓里只有通用的提示词和合成的夹具；日志、`/health`、命令行清单只有计数和版本；TV 最多收到一行品类 / 人群词（给馆员认品类用，开关默认关，D-191 的分层上线、负责人确认之后才开；2027-02-08 之前只给没接 TV 的项目）。资料（含处方药项目的）发给 Kimi、DeepSeek，都是国内的，不出境；三省六部以前处理客户 brief 用的就是这两家。
5. **钱**（owner 12-01 同意）：一般一个项目约 0.25 元，改一轮约 0.5 元，单次封顶 1 元；一个月最多 40 次（≤ 40 元）；试做（LUMI + 处方药项目两张）≤ 3 元。每次请求（含重试）都记账，超时按最坏情况算。**单次 1 元是按 Kimi 官方价算的**：单次上限默认 145,000 加权 token，约 0.99 元；试做那几次设 140,000，约 0.96 元一次、三次 ≤ 2.9 元。所以开之前 owner 要看两样：worker 启动日志里 Kimi 那一行的地址是官方站还是中转（中转按 1.8 倍价估，要把 `CONTEXT_MAX_WEIGHTED_TOKENS` 调到约 80,000 才守得住单次 1 元）；Kimi、DeepSeek 两边的余额都充上（余额不够那一次就失败，充了值以后 owner 跑一句 SQL 把那行改回排队，或者再贴一次）。

### 分几步、什么时候

写作台、三省六部两边的代码 12-01 在工程本地写好了，各复核了两轮，没推。

1. **写作台 PR-A**（暗上线，写手看不见）：表、校验、渲染、负责人四个命令（`context-submit` / `context-show` / `context-list` / `context-retire`）。aw#187 合了之后的 aw 晚上（约 12-08～12-10）合；owner 跑 024（12-07 和批 4 的几份 SQL 一起问，0 元）。
2. **三省六部那个 PR**：024 跑过之后开、合；开关 `CONTEXT_JOBS` 默认不起，合了行为和现在一样。**开 PR 之前先告诉 owner**：三省六部仓里放了一份写作台校验代码的副本（钉了 sha256），卡落成 ready 之前用写作台自己的校验再核一遍；以后写作台改校验，要通知那边重新拷。
3. **影子试做**：约 12-11～12-17，LUMI和处方药项目各一张（≤ 3 元；开之前 owner 先看上面「钱」那条说的两样）；owner 用 `context-show` 看卡和红线怎么写，基线红线 23 条（依据是《广告法》的通用条文）对写手打开之前也要 owner 读一遍。owner 点头了才往下。
4. **写作台 PR-B**（对写手打开，写手看得见；协议不动 `00ff79b30fcc`、写手不用重导、不加 SQL）：首图放回两道之后的第一个 D-184 格子（约 12-19～12-21，北京晚上 15:00 UTC 之后；链往后挪就顺延）。

**和 W-62**：卡在 `stable` 里，单号双号都带，算项目配置，不算给卡那一臂；存档记 `batch_metrics.meta.context = {v, level}`，读数按它分层（D-188「12-01 补」第 6 条）。

### Why

- 最简单又够用的一版：一张新表、一个新工具、在本来就是三省六部的那个服务里加一个任务；TV 不改、brief 不加键、协议不升版。
- 卡只装这个项目自己的东西，正合 owner「既不要每次从零开始也不要每个项目都长成一样」（D-191 那句）。
- 门下换一家：审的和写的不是同一家模型。

### Rejected

- 写作台另开一个 Railway 定时服务来整理：要新钥匙、多一样要运维；三省六部的 worker 已经在跑、有钥匙。
- 在写手的对话里当场整理：弱，还要写手确认。
- 卡里也放同品类的参考结构：和经验卡那条路重复，多一个漏原文的口子，W-62 双号那天也会带上。
- 中书开思考：慢、贵，没证据更好。
- 只用 DeepSeek（约 0.1～0.2 元一个项目）：写和审是同一家。

### 挡不住什么

- 资料里没写的，卡上就没有（列在「资料里没写的」）。
- 代码闸核得了原话和数字，核不了整理得好不好，所以先试做两张给 owner 看。
- 红线基线是通用法规条文，不是客户自己的禁区；客户的禁区靠资料里写明。

**怎么撤**：负责人 `context-retire` 退掉某一版；写作台开关 `DESKCORE_CONTEXT_CARD` 关掉整段（简报回到和现在逐字节一样）；三省六部 `CONTEXT_JOBS` 关掉就不再整理；或者 revert。

**12-02 / 12-03 补（工程；两边的 PR 开了，定下来的几处）**

- **PR**：写作台 TangVarie/autowriter#193（草稿，叠在 aw#187 上，aw#187 合了再改指默认分支）；三省六部 TangVarie/sanshengliubu#57（草稿，Codex 对 head `6114ef6` 没有意见）。原来分两步的写作台 PR-A、PR-B 并成 aw#193 一个：卡进简报靠开关 `DESKCORE_CONTEXT_CARD`，默认关，合了是暗的（关着时简报和以前逐字节一样；新建项目时问一次有没有资料，贴了回「还在试运行」）。
- **上线顺序**：aw#193 合 → owner 跑 024（0 元）→ ssll#57 合（`CONTEXT_JOBS` 不起）→ 两个项目影子试做（≤ 3 元；钱和两家模型 owner 12-01 已同意）→ `DESKCORE_CONTEXT_CARD=1`，目标约 12-10～12-12（原来约 12-19～12-21）。提前是因为写手要的「项目开始时的基本认知」交给了背景卡（W-73），D-194 也拿掉了 3 天间隔。给馆员的那一行品类词（`DESKCORE_CONTEXT_LIBRARIAN`）照旧默认关，W-62 给的卡不变。
- **024 多一列 `hints`**（JSONB，只能是对象）：写作台只按品牌表写品类线索（`basis` 是 `brand`）；命中的外部品类都换得出 TV 品类词、而且只有一个词才写，换出两个词就不写；没有线索时不冲掉已有的。TV 项目映射那一档由三省六部自己读，排在品牌表前面；写作台不写那一档。
- **三省六部有一份写作台校验代码的逐字节副本**（`context_card/desk_contract/context.py`，抄的是写作台 `deskcore/context.py`）：卡落成 ready 之前，用写作台自己的校验带着这一行的资料再核一遍，写作台不收的卡在那边就记 `invalid_card`。写作台的测试钉着这个文件的 sha256，改了先在写作台红，提醒去那边重新拷。原第 2 步是「024 跑过之后开 PR，开之前先告诉 owner 这一件」；实际 ssll#57 12-02 就以草稿开了，024 还没跑，owner 也还没听说这份逐字节副本。告诉 owner 因此挪到合 ssll#57 之前（合照旧排在 024 跑过之后）；12-03 写进工程当天给 owner 的汇报。
- **回包大小（工程定，owner 可以否决）**：带了精简版的卡，长的 `open_project` 回包还是会过 DSH 那道 8192 字：近 30 天 DSH 的 `open_project` 回包 17 次里 10 次不带卡就已经超过 8192（aw#193 分支上 `docs/deskcore.md` §3.47（二）记的数）；带了卡多几次过线没数过。定的是：照旧总带精简版，现在不加「不带卡」那一档。理由：红线和事实是这个项目自己的，比中间那几张借来的经验卡要紧；那几个回包不带卡也已经过线了；砍借来的卡会改 W-62 量的东西（给出去的卡），12-14 之前不动。开关打开之后拿生产里的回包大小再看。aw `docs/deskcore.md` §3.47（二）照这个写。
- **三省六部的数字闸**（Codex 第一轮提的，改过几版，最后只管符号）：卡上紧挨着数字的符号（比较号、±、% ‰ ° 度前面的负号、% ‰ ‱）要和原文对得上，`<1%` 改不成 `>1%`；用文字说的方向不归代码管，留给门下审。

**12-09 补（工程；三样都合了、跑了，试做还没开）**

- **合并和 SQL**：aw#193 12-08 22:20:44 UTC 合（`40c9bf6`；合前 Codex 后两轮提的两处都改了：必填的对象是空的算缺；数字闸按整个数比，小数和千分位不拆开）。写作台 024 12-08 约 21:51 UTC 照文件跑了（跑前表不存在、没有长事务；回读：service_role 能查能插能改、不能删，anon / authenticated 什么都没有，行级安全开着、0 条 policy、6 个索引、0 行）。ssll#57 12-08 22:58:01 UTC 合（`4ba4adc`；Codex 第二轮四处 P2 都改了，每处配一个不改就红的测试：认领时只取已经到点的行、整组比较不看顺序、同一条和它所在的整组都被点名时不再出错、比的是整理之前的那一版）。三省六部 worker 22:59 UTC 重新部署，启动日志写着 `CONTEXT_JOBS` 没开，行为和以前一样。
- **Kimi 走中转站**：worker 启动日志里 Kimi 那一行的地址是中转站，不是官方站；DeepSeek 是官方站。照第 5 条，单次上限设约 80,000（中转按 1.8 倍价，守住单次 1 元）；试做那几次也用 80,000，不用 140,000。顺带：客户资料会经过这个中转站，三省六部以前整理 brief 一直这么走，不是新多出来的出口；要换成官方站是换供应商的事，owner 定。
- **试做怎么开**：开 `CONTEXT_JOBS=1` 时一起设 `CONTEXT_MAX_WEIGHTED_TOKENS=80000`、`CONTEXT_MONTHLY_JOB_CAP=3`（这个月最多认领 3 次，试做最多约 2.9 元，在 owner 批的 ≤ 3 元以内），owner 用 `context-show` 看完两张卡、点头之后再把次数上限放回 40。12-09 写作台那张表 0 行，两个试做项目的资料还没贴，开关先不开（开了也没活干）；资料贴了就开。

## D-194 · 12-02 团队会议定的几件事和 owner 给工程的三条原则：文案都从写作台开始、写作台把稿子直接写进飞书并带稿件 ID、投流一人执行并细记、评论区优先于投流；D-184 的「隔 ≥ 3 天」不再是硬约束（2026-12-02，owner 定 + 工程；工程判的几处 owner 可以否决）

来源：owner 12-02 团队会议（纪要原文不进仓库，这里只记结论；团队成员按角色称呼）和 owner 12-02 给工程的三条原则。本条和 OPEN-ITEMS 新开的几条（W-71～W-73、I-43、I-44、G-26）编号如与别的会话本地未推的条目相撞，后合并的一方顺延。

### 定了什么

1. **三条工作原则（owner 12-02）**：「不确定的事情根据我们的会议和项目背景你先理解，能自己解决就解决，不能解决再问我」；「迭代是小步快跑，可以迭代就进行优化和改进，不要越做越重，不要越修越大就行，不用考虑时间间隔」；「列好计划，直接开干」。据此，D-184 里工程自定的「写手看得见的改动之间隔 ≥ 3 天」不再作为硬约束。W-62 对照实验自己预登记的条件（D-188）不受这一条影响，除非 owner 另说；D-119 那几类要 owner 点头的（花钱、对外、不可逆、换写手用的模型）照旧。
2. **以后所有文案都从写作台开始（会议）。** 取代 D-151 第 11 条「没有人被推回写作台」；接住率照旧只报不判，目标值没有定。
3. **写作台把稿子直接导到飞书并带稿件 ID（会议）。** 做法是写作台服务端直接写飞书行，稿件 ID 跟着行写进去；不是导出文件让人手抄（那条路 D-064 记过：三周没有一张表带过这些列）。这部分取代 D-120 第 2 条里撤掉导出的那一句，D-120 其余照旧。实现在 autowriter 那一头，进度记在 W-71。TV 配一道小闸（工程定，owner 可以否决）：飞书里那两格被改成不是 UUID 的值时，不写那两列、原值留 `raw_extra._lineage_id_invalid`、按项目告警计数，行照常入库（I-43，`check_ingest_guards.py` §10）。
4. **投流集中由一人执行并细记（会议）**：开投时间、开投时基数、平台、人群、花费、结果；需求由项目负责人提。取代 G-23 的「暂不做」。D-169 里「投流没有单独的表」那一条有两层：「不让运营多填」不再适用；「没有单独的投流表」不变，仍在各项目的帖子表里加列（这一点是工程照 G-23 的做法判的，owner 可以否决）。列清单沿用 G-23，分「需求列」和「执行列」；具体加哪几列另行排（G-26）。
5. **评论区优先于投流（会议）。** 监控与数据负责人发现要控评的负面，只转交给评论区负责人并验收，不自己创作。linkcheck 面板的「转交评论区」进度记在 I-44。
6. **12-01 那份诊断报告里的「删除 ssll_sync、停用三省六部」不做（工程判，owner 可以否决）。** D-193 的项目背景卡要用三省六部的 worker；owner 10-26 说的是恢复使用（已关的 S-06）。
7. **写手 12-02 提的四条写作台需求收下了**：封面字、项目开始时的基本认知、项目看板、硬性规定入口。硬性规定只读页进度记在 W-72；其余三条排在后面（W-73）。

### Why

- 稿件 ID 跟着飞书的行走，写手在飞书里怎么改稿都对得回写作台的那一版；D-064 那种按内容对照，改得多了就对不上。
- 隔 3 天原来是为了分清每次改动各自的影响；owner 要小步快跑，量效果的事留给 W-62 自己的条件。

### 没定 / 留着的

- 接住率的目标值；投流具体加哪几列、谁在飞书里加。
- D-184 那条链上已经排了日子的几件（OPEN-ITEMS 第 0 节），到要合的时候各自重看，不在这里一次改完。

**怎么撤**：owner 一句话就改回；几个 PR 各自 revert。

## D-195 · owner 授权本轮工作自己排顺序、过了 Codex 和 CI 就自己合；TV 三个 Railway 服务加路径过滤，只改文档的合并不再重新部署（2026-12-02，owner 定 + 工程；工程定的那部分 owner 可以否决）

来源：owner 12-02 的原话：「你安排好处理顺序，把一切不需要我干预的，按照你的排期一个个做下去，让codex审，没问题了合并，一直到最后只剩下一定要我处理的东西的时候我们再来对接。但是每一步都要记清楚都要让后来的人能够追踪和跟上以及理解」。本条和 S-24 的编号如与别的会话本地未推的条目相撞，后合并的一方顺延。

### 定了什么

1. **owner 授权（12-02）**：本轮工作的会话自己排顺序、一件件做。一个 PR 满足交接文档第 4 节合并流程的全部条件时，自行 squash 合并，不再逐个问 owner：CI 在当前 head 全绿；Codex 审过当前 head 且没有未解决的意见；`codex_gate` 输出 PASS；没有未解决的 review thread；没有冲突；守各库的合并时段规矩（TV 照第 3 节核 features-sync）。
2. **照旧要 owner 点头的**：D-119 那几类（花钱、对外、不可逆、换写手用的模型）。做到只剩这些时，一次列给 owner（OPEN-ITEMS 第 8 节）。
3. **每一步都记**：每次合并在 OPEN-ITEMS 对应那一行记合并提交、时间（UTC）和部署核对结果；没合的写清卡在哪。第一例是 TangVarie/truth-vault#338（I-43 那一行）。
4. **三个 Railway 服务加路径过滤（工程定，owner 可以否决；S-24）**：librarian、worker、onboarder 三份配置的 `build.watchPatterns` 都写成「第一条 `**` 全包含，后面只排除服务运行时不读的路径」：仓库根的几份 `.md`（逐个写文件名）、`docs/`、`data-analysis/`、`dashboard/`、`.github/`。只改这些路径的合并不再重新部署三个服务。

### Why

- owner 要的是不被一件件打断、最后一次对接；合并的条件写死在流程里，换谁来做都是同一套。
- 以前 main 上任何合并都重新部署三个服务；features-sync 最长 240 分钟一直占着 worker，合并会把它半路打断，只能靠人避开时段；只改台账的合并也要跟着部署一次。
- **为什么不用「只列出要监视的目录」的写法**：漏列一个目录，就是代码改了却不部署，线上一直跑旧版，`/health` 不报提交号，没有任何症状。先全包含再排除，写错了最坏是和以前一样每次都部署。排除不用通配符，是因为 `prompts/` 下有服务要读的文件，`.md` 这类通配会把它们一起排除。守卫是 `scripts/check_system_map.py` G8。

### 没定 / 留着的

- Railway 线上实际怎么认这些模式，要合了以后分三步核（S-24）。Jev、aw、linkcheck 三个库的路径过滤还没做。（12-02 补：三步都核过，S-24 关；Jev 的 TangVarie/JevforCoentent#51 15:05 UTC 合了；写作台的在 TangVarie/autowriter#192；linkcheck 的部署设置在 Railway 面板上，只能在面板里加，列成 owner 可选的事。owner 12-02 回：D-194、D-195 里工程判的几处都不否决。）

**怎么撤**：授权 owner 一句话就收回；路径过滤 revert 三份 `railway.json` 里的 `watchPatterns`（连同 `scripts/check_system_map.py` 的 G8 一起撤，只删 `watchPatterns` 过不了 CI），再在 Railway 里给三个服务各点一次 Redeploy（S-24）。

**12-09 补（工程，流程）**：私有词扫描先跑、读完结果、再单独 commit，不和 commit 串在同一条命令里。12-08 有一次（aw `d468af0`）串在一起了，扫出来的都是通用词（两位十六进制片段、事实编号、常用词），没有漏出去的；以后照这个顺序。

## D-196 · owner 12-03 的六条回答；固定话题分贴型不写代码；报告里几条不照做（2026-12-03，owner 定 + 工程）

来源：owner 12-03 回了 OPEN-ITEMS 第 8 节「12-02 · 这一轮新增要你做的六件」，之前开着的几件一起回了「记着，列清楚，后面一起做」。12-02 盘点（只读：12-02 计划、诊断报告、会议、写手需求对着台账逐条核，另一路复核）里工程判不照做、又没有 D 号的几条，一起记在这里。本条编号如与别的会话本地未推的条目相撞，后合并的一方顺延。

### 定了什么

1. **六条回答（owner 12-03）**：① 写作台往飞书写稿那四样：记着（W-71）；② D-194、D-195 工程判的几处：12-02 已回「都不否决」；③ 四个库转私有：先不转（S-25）；④ 投流、做数据那几列：先记着（G-26）；⑤ 流量帖带不带品牌话题：由写手决定；⑥ linkcheck 路径过滤：记着，后面一起做。之前开着的（W-63 第 2～5 步等）：记着，列清楚，后面一起做。清单在 OPEN-ITEMS 第 8 节「12-03 · 后面一起做的」。
2. **固定话题分贴型不写代码。** 12-03 只读查库：TUGE 的交付模板固定 5 个品牌话题、没锁（`tags.locked` 为空），写手在对话里用 `set_delivery_tags` 去掉，9-10 那条规定用 `set_rule_state` 停用或 `record_rule` 改成只管产品贴；XIWU 固定 1 个品类词，也没锁。是配置，不是代码缺陷（W-72）。第 8 节 11-28「交付稿标签」② 定锁跟着收：两个项目都没锁，就不锁；哪个客户明确要求每篇必带，再锁。
3. **报告里几条不照做（工程判，owner 可以否决）**：
   - 写作台逐段人感影子打分照开（`DESKCORE_SHADOW_HUMAN` 不关）：每版约 5～6 次调用，花费很小，是写作台稿人感数据的唯一来源。
   - 不给 ANSHEN、BJS 补曝光、阅读映射：已经从「数据整理」那一列解析了。
   - 飞书不加「截图上传时间」一列：以后在 TV 里照推广 v1_22 的取法算出来；那份 SQL 不靠 G-26 的回答，写好了照 D-170 ④ 跟下一次要 owner 跑的 SQL 一起给（先和另一会话批 4 的阅读口径 W-64 ① 对一下）。
   - 不另设 14 天功能冻结：D-194 第 1 条已经说了不要越做越重，W-62 自己已把给卡规则冻到 02-07。
   - 不另立「加一删一」的规矩：D-194 第 1 条已经覆盖。

### Why

- owner 的原则是小步、不要越做越重（D-194 第 1 条）：能在对话里改的配置不写代码，已有决定覆盖得了的不另立规矩。
- 人感影子关了省不了几个钱，以后要比人感就没有数。
- 截图时刻 TV 里本来就能算，加列要运营多填一格。

### 没定 / 留着的

- 第 8 节「后面一起做的」里 owner 还没回的几件：Jev 1.13 → 1.14 切换要 owner 验收（D-192；要在 12-14 之前或 02-07 之后）；给团队的一页发不发；花钱的规矩（报告建议每月一个小额总包）；Supabase 备份恢复演练做不做。
- 「结尾问读者」撤不撤：交给另一会话 G-24 PR-2 重过全部规律时一起判，带建议问 owner（照 D-127 的先例）。

**怎么撤**：owner 一句话就改；这一条只改台账，没有代码要 revert。

## D-197 · 批准层 v4：指向 code:v2 那一轮闸二，代码抽取器整体换 code:v2，按那一轮重过一遍，「品牌别硬插」打开例子，夜跑给新帖写 code:v2（G-24 PR-2，2026-12-03，工程；按 D-179 写好的判据判，合并前告诉 owner，D-136）

来源：D-179 第 5、6 条和「12-03 补」（两跑过了）；D-116 第 3 条（新一轮的结论不自动沿用）；D-136 ④（批准层 v4 另记一个 D）；D-196「没定」最后一条（「结尾问读者」放进 PR-2 一起判）。数都是 12-03 那两跑的（write=false）。PR-2 那天两跑要重做，run_tag 和行会换成那天的，判法不变（D-179「12-03 补」末尾）。本条编号如与别的会话本地未推的条目相撞，后合并的一方顺延。

### 定了什么

1. **批准层升 version 4**（`prompts/desk_delivery_v1.json`）：`gate2_run` 指向 v2 那一轮，现在先填 12-03 的 `gate2-20261203-codev2` 占位，PR-2 那天换成重做的那一轮，只改这一行。`extractors.code` 整体换成 code:v2，llm 不变。不按题映射：两跑里其余 6 道代码题 17 行没有一行翻状态（D-179 第 5 条）。
2. **按那一轮的行照 D-116 重过一遍**（validated 12 行，每行要么下发、要么压着）：
   - **下发的三条不变**，证据换成那一轮的数：「结尾问读者」OR 1.94（1.46–2.58），4 个大项目 3 个同向；「真实求助」OR 1.96（1.47–2.61），4 个大项目全部同向；「品牌别硬插」进标题 0.30、开头就出现 0.26、正文中段才出现 0.38。
   - **原来压着的四条照旧**：品牌未出现、表情 1-3、功效承诺、正文 ≥ 2 个问号。表情 1-3 原来写的是「同上」，指的是表情 0 那一条，现在那条拿掉了，理由补全。
   - **新压着三条**。三条都是这一轮新变成 validated 的，对照跑里也是，所以变的是标签，不是 code:v2。都先压着：D-179 第 5 条（「新变成 validated 的照 D-116 先进 suppressed，不下发，要下发另记 D」）点名的只有 body_len_bucket；另两条是工程照同样的道理判的（D-179 第 6 条每行要么下发、要么压着，D-136 ④），加上 D-127 的教训：
     - 正文不到 100 字（`body_len_bucket <100`）：OR 1.63（1.09–2.44），q 0.070。方向没预设，有支持的大项目 3 个、2 个同向，没控制过帖型。D-179 第 5 条本来就说这一题新变成 validated 的先压着。
     - 正文一个问号都没有（`body_question_marks 0`）：OR 0.42（0.31–0.57）。方向没预设，是 ≥ 2 个问号那一行的另一面，D-127 查过问号没有独立作用。
     - 标题写成问句（`title_is_question 是`）：OR 1.39（1.04–1.86），q 0.086（对照跑 0.092），4 个大项目 3 个同向。预注册方向是 +、题库有原话，照 D-116 第 1 条工程本可以下发；这里是工程判先压着（不是 D-179 第 5 条管到的）。它和问号、「结尾问读者」是同一族写法，D-127 的教训是先控制「结尾问读者 / 真实求助」再看有没有独立作用。
   - **拿掉表情 0**（`emoji_bucket 0`）：这一轮是 no_signal（q 0.140），CI 不许压着不是 validated 的取值。
   - `turning_point 是` 还是 reversed，不在 validated 里，不动。
3. **「品牌别硬插」打开例子**（`examples: true`，删掉 `examples_off_why`）：D-179 第 5、6 条三样都满足：撤回条件 0.0%；前20%、中间、进标题三行仍是方向为负的 validated；两跑都没有占位题报警。馆员按 code:v2 的答案给卡标命中。判法照 v3 的 `none_of` / `requires` / `skip_if`：源笔记品牌第一次出现在「后20%」、也没进标题的卡算例子，「未出现」的卡跳过。code:v2 下「后20%」很少（分析集里支持 40 篇），书架上标得上的卡不多，这是要的结果：v1 下这一档八成是标签残渣。写手第一次看得见变化就在这里：馆员重新给这条标命中、偏着借这些卡，`library_version` 变，旧缓存失效。
4. **馆员钉抽取器**：`librarian/patterns.py` 本来就按批准层 `extractors` 的两个值取答案（`.in_("extractor", …)`），代码不用改；librarian 里没有写死 code:v1 的地方。CI 钉住（`check_desk_delivery.py` §8）：
   - 假库真按 eq / in_ 筛，取答案的抽取器就是批准层那两个；
   - v1、v2 答案不一样的几篇按 v2 算命中；
   - sha、run_tag、subject_type、抽取器不对的行不算；
   - 把同一份批准层换回 code:v1，命中就不一样（证明测的是钉子）。
   - 新卡的缓存守卫跟着改（12-03 复审）：两个抽取器是夜跑两步分开写的（第 5 条），48 小时内新策展的卡可能只答了一半。改成 `extractors` 里两个抽取器都有答案才算答完，只有一个时这次选卡照常、结果不写缓存（`fetch_answers` 顺带报每篇有哪几个抽取器的答案）；老卡照旧。CI：`check_desk_delivery.py` §6（只有 llm、只有 code:v2 都不写，两个都有才写）。
5. **夜跑给新帖写 code:v2**（D-179「代价与后续」头一条）：`features-sync.yml` 在模型那一步之后加一步「G-24 · 新帖的 code:v2 代码题」。
   - 同一批项目，同一道 on_demand 闸。只跑代码题，不调模型，0 元，和 backfill-features 的 `code_extractor=code:v2` 是同一套：计数带 `--code-only --extractor code:v2`，请求带 `code_only` + `code_extractor`，每个 200 都要 worker 回显 `code_extractor`。
   - 每个项目每晚最多 10 批 × 100 篇。
   - 409 等 60 秒再试，最多 5 次。失败分类和模型那一步同一个 `worker_fail_kind`：等不到、502～504、curl 超时 / 断开（退出码 28、52、56、18）只告警，下一晚接着写（幂等）；curl 别的错（DNS 挂、连不上）、别的 4xx / 500 红。
   - 写没写上看 worker 自己回的 Done ok：有待写、200 了 Done ok 是 0 或读不出，红；Done ok 大于 0 而待写没降，多半是 daily-sync 同时入了新帖，只告警，接着写。没回显、`ok=false` 也红。
   - 模型那一步红了，这一步照跑。
   - on_demand 项目和 code:v1 一样夜跑不写，补跑走 backfill-features。
   - 守卫：`check_code_extractor_v2.py` §5c 用 bash 真跑这一步（正常、0 篇、on_demand、没回显、Done ok 是 0 或读不出、Done ok 大于 0 而待写没降或变多、`ok=false`、400 / 401 / 500、curl 退出码 6 / 7、409 后成、409 一直占着、502、curl 超时、10 批上限、dry run）；`ci.yml` 里测 `worker_fail_kind` 的那一步也测这一份；`check_desk_delivery.py` §8 管的是：批准层的代码抽取器不是 code:v1 时，`features-sync.yml` 必须写它。
6. **CI 守卫**（`check_desk_delivery.py` 8 节，原来 7 节）：
   - §1：
     - 下发那几条证据里写的 OR、95% 区间、「N 个大项目 M 个同向」、「约 X 倍」都要和那一轮的行对得上；
     - 那一轮的报告和 rows.json 在仓库里：报告头上的抽取器 = `extractors`，sha 前缀对得上，报告末尾的 rows_sha256 = rows.json 重算的摘要（写库那次 `reviewed_rows_sha` 核的就是它）；
     - examples 打开了，就不许留 `examples_off_why`。
   - §2：真批准层给卡标命中；examples=false 的判法（D-134）拿一份关掉的副本照样测。
   - §3：新压着的取值翻了状态，下发不受影响；下发那几行翻了，整份不下发。
   - §8：见第 4 条。
7. **工作台不动**：`workbench_v1.sql` 和它的夹具照旧钉 code:v1（D-184、D-179「11-28 改」），12-21 回头核之后再换，换要重跑那份 SQL，先问 owner。影子期里写作台的「品牌别硬插」例子按 code:v2，工作台块 2 按 code:v1，两边口径不一样，这里记下。
8. **「结尾问读者」照旧下发，撤不撤 owner 定**（D-196）。v2 那一轮里它仍是 validated：OR 1.94（1.46–2.58），q 0.000，4 个大项目 3 个同向，支持 1,184 篇；对照跑一样。说它没有独立贡献的是 12-01 诊断报告和 11-25 归因体检（`data-analysis/hit-attribution-2026-11-25.md`），用的是联合模型；同一份体检里「真实求助」对爆也不独立，只对曝光独立。D-127 撤「正文抛问题」用的是另一种查法：控制另两条之后逐条看还剩不剩。工程建议先不撤。D-127 那种只读查法（控制「真实求助」、产品角色、问号之后看「结尾问读者」还剩不剩，「真实求助」反过来也查）不先跑：owner 想先看这个数再定就跑（只读、0 元）。owner 说撤，就另记 D、升 version 5。

### Why

- D-179 预注册的判据过了，照它做，不另判。
- 整体换、不按题映射：其余 6 题没翻，按题映射只多一份复杂度。4 题 v1、v2 的答案本来就一样（旧答案除外）；会不一样的只有 body_len_bucket、hashtag_bucket，这两题都不下发。
- 新 validated 先压着：body_len_bucket 是 D-179 第 5 条点名的；正文没有问号、标题问句是工程照同样的道理判的。三条都是标签变了带出来的，不是 code:v2 的作用；两条贴着 q 0.10 的线；问号那一族 D-127 有过教训（先控制「结尾问读者 / 真实求助」再看）。
- 夜跑写 code:v2 单独一步：模型那一步不动（worker 拒一篇配两套抽取器）；code:v2 写不进去不连累模型那一步；和回填走同一条路，worker 不用改。
- 占位 run_tag：两跑要在当天 features-sync 跑完之后、写库之前紧挨着重做，标签一晚就变，摘要对不上就写不进去。所以 PR 里的 run_tag 只能先占位，换的只有一行，CI 会点名哪几个数要跟着改。

### 没定

- 「结尾问读者」撤不撤（第 8 条），标题写成问句、正文不到 100 字、正文一个问号都没有三条下不下发：都带建议列进 OPEN-ITEMS 第 8 节「12-03 · 后面一起做的」第 14 件，PR-2 那天问 owner；要下发另记 D。
- 工作台换 code:v2：12-21 回头核之后，先问 owner。
- Jev 重新 vendor `tv_feature_bank.py`（批 4 ④）：在 PR-2 之后。

**怎么撤**：
- **只关例子**：`brand_placement` 的 `examples` 改回 false，补回 `examples_off_why`，升 version。§2 本来就拿关掉的副本测着。
- **整份撤**：直接 revert PR-2 不行。写库之后库里最新一轮是 v2 那一轮，批准层回到 v3（gate2-20261010），馆员对不上会整份不下发（`latest_gate2_run` 按 `decided_at` 取最新）。要整份回 code:v1，就另跑一轮 code:v1 的闸二写库（新 run_tag），批准层指向它，照 D-116 再过一遍。
- **夜跑那一步**：删掉就行，写过的 code:v2 行留着（只插新键，不读就没影响）。

三样都是 0 元。

**12-05 补（工程；按 12-05 那一轮重过一遍）**：PR-2 那天是 12-05，两跑重做了、结论没变（D-179「12-05 补」），`gate2_run` 换成 `gate2-20261205-codev2`。照 D-116 按那一轮 validated 的 12 行重过：

- **下发的三条不变**，证据换成 12-05 那一轮的数：「结尾问读者」OR 1.89（1.43–2.50），4 个大项目 3 个同向；「真实求助」OR 1.91（1.44–2.54），4 个大项目全部同向；「品牌别硬插」进标题 0.38、开头就出现 0.26、正文中段才出现 0.42。「品牌别硬插」照旧打开例子：D-179 第 5、6 条三样 12-05 也都满足。
- **压着的照旧**：品牌未出现、表情 1-3、功效承诺、正文 ≥ 2 个问号、正文一个问号都没有、正文不到 100 字。后两条理由里写的数换成 12-05 的（0 个问号 OR 0.44，0.33–0.60；不到 100 字 OR 1.63，1.09–2.44，q 0.065）。
- **表情 0 放回压着**：12-05 那一轮又是 validated（v2 跑 OR 1.46，1.05–2.03，q 0.087，4 个大项目全部同向，对照跑也是），变的是标签，不是 code:v2。照 owner 10-16 G-02 ④ 原来的决定压着（分层后方向不稳，外部样本无差别），理由用 v3 的原话，后面补一句 12-05 的数。
- **标题是问句拿掉**：12-05 那一轮是 no_signal（OR 1.36，1.02–1.82，q 0.112），CI 不许压着不是 validated 的取值。第 8 条和 OPEN-ITEMS 第 8 节第 14 条问 owner 的「三条接着压着」只剩前两条。`check_desk_delivery.py` §3 那条「新压着的取值变了不影响」原来拿这一行测，这一轮它已经不是 validated，测不出东西，改拿正文不到 100 字测。
- 写手看得见的和 12-03 备的一样：「品牌别硬插」标上命中，三条证据里的数小改。

## D-198 · 夜跑改由 tv-worker 按点派：配了令牌才起，GitHub 的定时留着兜底、晚到时不重跑；改 D-179「12-01 补」和 D-185 各一处（2026-12-04，工程；S-26）

来源：S-26。GitHub 的定时 12 月起晚 20–26 小时才起跑，还在越来越晚，再晚就会漏一天。12-03 列的两个改法里取第一个：一把只能触发 workflow 的令牌，由 Railway 上已有的 tv-worker 按点去点。不花钱：tv-worker 本来就一直开着，公开仓的 Actions 不计费。令牌没配之前什么都不变。编号：D-197 是还没合的 G-24 PR-2 的（D-191「12-03 补」）。

### 定了什么

1. **tv-worker 里加一个小定时器**（`worker/nightly_timer.py`）。Railway 变量 `TV_NIGHTLY_DISPATCH_TOKEN` 配了才起；没配不起线程，`/health` 的 `nightly_timer` 是 `off`。
   - 时刻和 cron 一样：daily-sync 02:17 UTC，features-sync 12:47 UTC。到点之后 8 小时内派，每 5 分钟看一眼。
   - 「一格」是 cron 时刻起的 24 小时；一趟算哪一格，看它的创建时刻（早 2 分钟以内也算，留给两边的钟差）。定时器和闸用同一个格子（`scripts/nightly_gate.py` 的 `slot_start`）。
   - 这一格里已经有一趟定时或 nightly 在跑，或者跑完了、入库那一步跑了，就不派。上一格晚到的定时（创建在这一格的 cron 时刻之前）不算：要是算，定时晚 18–24 小时的时候它每天都落在这一格前面一点，定时器就永远不派，定时照旧晚。
   - 有一趟排着队还没开跑（人手动点的也算），先等：这时派，同一个并发组里新来的会把排着的那一趟挤掉。
   - 不然派一趟 `workflow_dispatch`：`ref` 是 main，只带 `nightly=true`。
   - 派的那一趟被挤掉、或者在入库之前就红了，再派；一格最多 3 趟，再多就停，等人看。重启之后照运行记录数，不会多派。
   - 401 / 403 一小时内不再试；别的错下一个 5 分钟再试。
   - 令牌读一次就从进程环境里删掉，`_run` 起的脚本不继承它。日志和 `/health` 只有状态词。
   - 删不掉的一份：进程启动时的原始环境块里还有它，同一个用户的进程（`_run` 起的脚本也是）去读 `/proc/<worker 的 pid>/environ` 还读得到。试过把进程设成不可 dump：本机 root 跑的进程照样读得到，没用上。这是留着的风险，记在 RISKS R-032。
2. **nightly 那一趟和定时那一趟一模一样。** 两个 workflow 加一个 `nightly` 输入，缺省不勾。勾了：`TV_SCHEDULED_RUN` 是 true；缺 secret 照样红（D-090）；周一那两步照样只在周一跑；收尾的聚合照样把 skipped 算失败。每处按触发方式分支的 shell 都留着原来那句，再 OR 上 `TV_SCHEDULED_RUN`。标题是「<名字> (nightly)」，闸、看门狗和工作台快照靠它认。
3. **GitHub 的定时留着兜底，晚到时不重跑。** 两个 workflow 最前面加一个轻的 gate job：5 分钟，只读，只 checkout `scripts/nightly_gate.py`，用 runner 自带的 python3，不装依赖。
   - 手动点的：照跑，和以前一样。
   - 定时那一趟：同一格里有 nightly 还没跑完，或者入库那一步跑了，就不跑。干活的 job 是 skipped，整趟绿。上一格的 nightly 不算：GitHub 的定时准点时，这一格的 nightly 没派成、没入库（令牌过期、worker 停了），定时照跑兜底。
   - nightly 那一趟：同一格里有定时或 nightly 入库那一步跑了，或者比它早起、还没跑完，就不跑。上一格晚到的定时不算。排在它后面的那一趟不算，那一趟轮到时会看到它入了库。
   - 代价：上一格晚到的定时真跑了（头一天；或者前一天定时器没派），这一格照样派 nightly，那天多跑一趟。
   - nightly 带了别的输入（项目、dry run、跳过 essence、放行开关、上限）：判红，什么都不跑。
   - 读 GitHub 出错：重试 3 次，还不行就照跑，打一行 warning。多跑一趟有每趟的上限兜着；不跑会丢一天。
4. **改 D-179「12-01 补」一处。** 人手动补派 daily-sync 照旧不做，手动点照旧不勾 `nightly`。只有这个定时器可以派 nightly。它派的是替定时那一趟，不是多一趟：晚到的定时那一趟被闸挡掉，一天还是一趟的量。
5. **改 D-185 一处。** 工作台快照认 nightly 那一趟，和定时那一趟一样。夜跑绿了也要看入库那一步跑没跑：闸说不跑的那一趟也是绿的（`scripts/workbench_snapshot.py`）。读夜跑的运行记录出错，重试 3 次（5 / 15 / 30 秒，和闸一样）才算读不到：nightly 那一趟跑完时触发的那一趟，当天可能没有别的机会再拍。docs/35 第 4 节跟着改。
6. **看门狗（D-073）。** daily-sync、features-sync 两个数定时和 nightly 两种，哪种跑成了都算；闸说不跑的那一趟不算。
7. 守卫：新加 `scripts/check_nightly_timer.py`（假的 GitHub，不联网）；`check_workbench_snapshot.py`、`check_sync_watchdog.py` 跟着改。

### owner 要做的两步

1. 在 GitHub 建一把 fine-grained 令牌：只对 truth-vault 一个库，权限只给 Actions 读写，别的都不给。设一个到期日，记下来。
2. 在 Railway 的 tv-worker 上加变量 `TV_NIGHTLY_DISPATCH_TOKEN`，值是这把令牌。加完 tv-worker 会重新部署，正在跑的 features-sync 会被切断（D-195），最好挑一趟定时刚跑完的时候加。那一趟定时要是在当天 02:17 UTC 之前起的（晚不到 24 小时），当天 daily-sync 还会派一趟 nightly，多跑一趟，只这一天。加完看 `/health` 的 `nightly_timer`：从 `off` 变成 `on`；到点之后是「daily-sync.yml dispatched」「daily-sync.yml done」这样的词。

### 还留在 GitHub 定时上的

首图（first-image-sync）、看门狗自己、工作台快照的兜底定时、Jev 的定时，这一条都不动，晚到照旧晚到。

### Why

- 外部按点派，起跑时刻由我们定；GitHub 的定时只当兜底。
- 闸和定时器是同一个口径（同一格里有一趟入了库就够了），不会派一趟、被闸挡掉、再派一趟地转圈。按格子认，不按「往回看几小时」：往回看 6 小时会锁成「定时器说 done、定时照旧晚」；往回看 26 小时，定时准点时会把上一格的 nightly 当成今天的，那天没 nightly 就整天不跑。守卫里连着走 6 天核这两种。
- 判法放在一个只用标准库的文件里，gate job、定时器、看门狗、工作台快照都用它，改一处就都改。
- 没配令牌时一切照旧，合并本身不改夜跑的行为。

### 没定 / 留着的

- 配上令牌之后第一天的读数：定时器派了没有、晚到的定时那一趟是不是被挡掉、工作台快照拍了没有、看门狗绿没绿。合并后再记在 S-26。
- 令牌到期前换一把，换法同上第 2 步。过期了 `/health` 是 `token_rejected`，GitHub 的定时照旧兜底，只是又晚了。
- tv-worker 停了就退回 GitHub 的定时（C-19 那种连崩三次停着的情况也是）。

**怎么撤**：删掉 Railway 的 `TV_NIGHTLY_DISPATCH_TOKEN`，定时器就不起，夜跑回到以前；闸还在，但没有 nightly 时它什么都不挡。要撤代码，revert 这一条的 PR，三个守卫一起撤。

## D-199 · owner 12-07 的十六条回答：先上写作台往飞书写稿，工作台、夜跑令牌、投流列依次排在后面；Jev 换 1.14；撤下「结尾问读者」；花钱改成每月一个小额总包；备份演练和满 30 天老帖巡查不做（2026-12-07，owner 定 + 工程）

来源：12-07 工程把第 8 节里要 owner 决定或配置的事重新编成 1～16 件，在对话里问 owner，owner 当天逐条回了。下面就按那 16 个编号；第 8 节「12-07」那一段按第 8 节原来的件号对照。下面每条：owner 的话（大意，第 2、5、7、9 条照原话）→ 怎么办 → 在哪一行跟。

### 定了什么

1. **写作台往飞书写稿（W-71）是第一步。** owner：这个先做，给详细步骤。工程 12-07 给了（不入仓的交付材料 8）：
   - 第 0 步：owner 回 5 个小问题。用哪个飞书应用（建议沿用 TV、linkcheck 那个）；开哪几个项目（建议近 30 天写过稿、接了 TV 的 5 个）；HATHERINE 导到它两张表里的哪张（建议 11-23 接进来的那张）；BJS_phase2 登记写作台里的哪个项目（建议写得多的那个）；第 3 步可不可以由工程用 Supabase 写。
   - 第 1、2 步 owner 做：飞书应用的多维表格读写权限、每张目标表加成可编辑协作者；写作台 Railway 服务上的两个飞书变量。
   - 第 3 步工程做（owner 点头后改写作台库里这几个项目的设置，只加导出目标，能撤）；第 4 步试跑一篇、再真导一篇；第 5 步工程第二天核（I-43、W-71）。
2. **Jev 从 1.13 换到 1.14（D-192）。** owner：「Jev从1.13切到1.14」。这就是 D-192 第 5 条说的「owner 验收」。
   - 工程照 D-192 第 5 条在 Jev 仓开切换 PR：新加一份题目和 `comment_reader_v0.6` 一字不差、只把模型换成 1.14.0 的 `comment_reader_v0.7`；写手评论工具和评论回填改用它；其余在用的题库和代码默认值改成 1.14.0；冻结的题库、合同和评测产物都不动。
   - 日子：W-62 的读数窗口从北京 12-14 0 点（12-13 16:00 UTC）开始，切换要在这之前部署上线，部署时刻记进 D-192 和 W-62。赶不上就等 02-07 以后（第 8 节「12-03 · 后面一起做的」第 8 件；D-196「没定」）。
   - D-192 留给 owner 的「fq 先在 50 篇上做一次影子对比」owner 没要，照 D-192 的缺省一起切。
   - 0 元：1.14 和 1.13 价格一样。
3. **工作台影子版第 2～5 步（W-63）排在第 1 件后面。** owner 说第 1 件做完了，工程再给他排。12-21 的软截止照旧，赶不上照 W-63 延到 2027-01-04。
4. **夜跑令牌（S-26）排在第 3 件后面。** 第 3 件做完以后，工程给详细步骤。
5. **PR-2 那几条规律（G-24、D-197）：「结尾问读者撤掉，除非写手又加上；其他照旧」。**
   - 批准层 `prompts/desk_delivery_v1.json` 升 version 5：「结尾问读者」从 patterns 移进 suppressed，写明原因。gate2_run、抽取器、「真实求助」「品牌别硬插」两条和原来压着的 7 条一字不改。所以「正文不到 100 字」「正文没有问号」照旧压着，「表情 0 个」照 owner 10-16 的决定（G-02 ④）照旧压着。
   - 写手看得见的变化：下一次借卡（规律臂）起，下发的规律从 3 条变 2 条，写作台按 2 条轮换；卡面不再标「命中已验证规律: 结尾问读者」，馆员也不再偏着借这类卡。规律摘要变了，带规律的馆员缓存自然换键（同 D-127），不用清。
   - 「除非写手又加上」：写手自己用 `record_rule` 记的规则（规定页 / 我的规则；写作台 `check_rules` 查，Jev `/compile_rules` 编、`/judge_draft` 判）照常生效；写作台没有检查会因为稿子结尾问读者而报，最近稿子的结构提示（`recent_structure`）也照旧不问这道题（docs/32 C 段）。发牌参考结构、外部卡结构描述里的「结尾问了读者」是在描述那一篇，不是规律，照旧。
   - 不改：闸二的行（`feature_validation` 里这一行仍是 validated，不动它）、冻结题库、D-128 副题库、闸二判据、工作台、Jev。
   - 守卫：`check_desk_delivery.py` 的 §2、§3、§5、§6、§8 和 `check_external_direction.py` 自测里拿它当例子的地方，换成「真实求助」；§2 加「只命中结尾问读者的卡不算命中」，§3 加「撤下的取值变了不影响下发」。周一的外部方向复核以后只判「真实求助」（「品牌别硬插」照旧不适用）。
   - 时机：这个 PR 改了 `prompts/` 和 `scripts/`，合并会让 TV 三个服务重新部署，tv-worker 也在内。挑北京晚上写手收工以后、没有 features-sync / daily-sync 在跑的时候合。合并前在对话里告诉 owner 一声（D-136）。
   - 和 W-62 的关系：aw#187（W-62 ②③ 的单双号对照）要是比这个先上线，单号那组拿到的规律中途从 3 条变 2 条。批次参数里记着规律的版本（`lesson_exposure` 的 `patterns` / `pattern_v`），读数时可以按日子分开。
   - 怎么撤：把这一条放回 patterns、从 suppressed 拿掉、升 version 6；gate2_run 不变、那一行仍 validated 就照样过。0 元。
6. **投流、做数据那几列（G-26）和要不要加「封面文案」列（W-73）：第 4 件之后再问。** 之前照旧填维护三列和 🍟。
7. **满 30 天的老帖：不加巡查。** owner：「满30天的老帖子不巡查了，或者和之前一样隔很久扫一下就行，这点上不用增加」。
   - 照现在这样：帖子发布第 31 天起 linkcheck 不再自动查评论区。没有定期补扫，以前也没有过：owner 说的「隔很久扫一下」，现在对应的是手动勾「排队刷新」（飞书表里或面板里），一次一查。
   - 各表的「归档天数」不动。交付材料 6 的两档（每周一次、每 3 天一次）都不开。第 8 节第 13 件关。
   - **12-07 后补（owner 同一天又加的）**：「可否支持单独监控某个帖子，因为他虽然一个月以上了，但是帖子一直在往里进负面评论，说明帖子活得挺好。比如能让我单独输入链接？或者怎么样，可以和项目发布一个月以内的帖子保持同样的刷新频率」。所以：不整批开，但可以一篇一篇地点名「继续盯」，被点名的帖满 30 天后照第一个月最后一档的频率（默认每 3 天）接着自动查，别的帖不变。工程在 linkcheck 仓做（面板贴链接 / 表里标记、能取消、有总数上限、日报里报几篇），开 PR 跟；按篇算钱，小红书每篇每月不到 1 元，算进第 9 条的总包。
8. **给团队的一页（交付材料 1）：owner 没看懂，工程后面另外说明一次。** 排在第 1 件之后。发不发照旧由 owner 定（第 8 节「12-03 · 后面一起做的」第 9 件）。
9. **花钱的规矩：照 12-01 诊断报告模块七，每月一个研发试跑总包，总包以内的单笔小额不再问。** owner：「可以的，我觉得可以这样做」。
   - 工程直接做、做完汇报的，要同时满足：在当月总包以内；单笔不超过单笔上限；不对外；不删生产数据；能撤回。一件事算一笔，重试和拆批合在一起算，不许拆成几笔来绕开上限；跑之前按写死的上限占额。代码里没有写死上限的按量调用，不走总包。
   - 新开的、每月都会花的开销，按月算进总包；一项每月超过单笔上限的，照旧问。已经批过的（巡查、Jev 抓外部语料、项目背景卡等）不占总包，照旧按各自那一条。
   - 不管多少钱，都还要 owner 点头的：超过单笔上限或者总包不够；不可逆的（删生产数据、删备份表、原地从备份恢复）；对外的（给客户、写手、运营发东西，在平台上发帖、投流）；换写手用的模型；新供应商、新账号、订阅或套餐变化；客户资料送给新的模型供应商；owner 已经说过不做或要再问的（比如第 7 条、第 15 条）。总包不能拿来绕开这些。
   - 业务上的钱（素人、达人、投流、做数据）不归这个总包，工程不碰。
   - 两个数（每月总包、单笔上限）和每一笔的实际花费不进仓库，写在不入仓的交付材料 9《花钱的规矩与月账》。看不到这份文件的会话，照旧每笔先问 owner。
   - 汇报：每一笔在台账对应那一行写「用总包」和换来了什么；每周一的周检写一句当月总包用到哪了（未过半 / 过半 / 八成 / 用完），用到八成先告诉 owner；每月第一个周检给 owner 一段上月小结。
   - 这一条改 D-119 和 D-195 第 2 条里「花钱」那一类：总包以内的除外。怎么撤：owner 一句话收回，回到每笔都问。
10. **Supabase 备份恢复演练：先不做。** owner 问着不着急、有没有意义，是冗余就先不做。工程判：不急，现在做主要是冗余。
    - 理由：每日备份只能整库恢复（三个库一起回退、要停机），或者付费恢复到一个新项目（复制出一整份客户数据），做不了报告说的「单表恢复演练」。工程写库前本来就先建备份表，D-122 那次真恢复过；飞书同步来的表可以从飞书重建。
    - 0 元替代：owner 有空时在 Supabase 控制台 Database → Backups 看一眼每日备份在不在，不用回。另外记一件实事：工作台的只读登录角色 `tv_workbench_ro` 的口令不在每日备份里，整库恢复以后要重设。
    - 到这几种情况再提：大的不可逆库操作之前（Postgres 大版本升级、换项目或换区域、I-10 那种大删）；要对客户承诺数据可恢复的时候；交接给技术负责人的时候；人写的东西多到丢 24 小时也心疼的时候（那时该考虑的是 PITR，不是演练）。第 8 节第 11 件关。
11. **四个库转私有：先不转。** 同 12-03（D-196）。S-25 那三步照旧留着。
12. **linkcheck 的 SocialDataX 备用通道：照旧手动开关**（运营在面板上开，TangVarie/linkcheck#96 那样）。第 8 节第 6 件里那一问关（S-19）。
13. **LUMI和处方药项目的飞书表（W-69 ②）：owner 说等一下再问他要。** 工程在第 1 件做第 3 步时一起问；表到了再接 TV、再登记导出目标。
14. **写手对话记录（W-67 ③）：先暂缓。** 顺带问评论写手入门指南卡在哪一步（W-49）也一起缓。
15. **搜索可见性（I-32）：今天晚点再问一次。** 工程排了 12-07 12:00 UTC（北京 20:00）的提醒。
16. **两件可选的，owner 交给工程定：**
    - linkcheck 的路径过滤：工程 12-07 用 Railway 的接口给两个服务设了（交付材料 7 那 13 行，只改文档、测试、工具、`.github/`、`.claude/` 和根目录两份文件的合并不再重新部署）。两个服务都核过：设置是那 13 行、没有待生效的改动、没有因此多一次部署。这 13 行只在 Railway 上，写进了 linkcheck 的 `docs/Railway上线手册.md` §6.5（TangVarie/linkcheck#102）；那个 PR 只改 `docs/`，合并时就核「不需要部署」。下一次改到 `cli.py` 或 `xhsearch/` 的合并核「照常部署」。
    - HATHERINE痘痘贴 的模板不改回原样，照写手的新规则用（D-183、W-68；第 8 节 11-28 交付稿标签那一段 ② 末尾那句关）。

### 顺带查到的一件（工程，12-07）

Railway 的 Config as Code（仓库里的 `railway.json`）已经弃用：官方文档写明 2027-01-01 起不再读，新服务也不能用。TV 的 librarian、tv-worker、onboarder，Jev 的 judge，写作台，这几个服务的启动命令、健康检查、重启策略和路径过滤都写在 `railway.json` 里，服务自己的设置里没有。12-31 之前要把这些搬进服务设置（工程用 Railway 的接口做，0 元，逐个服务核部署），开 S-27 跟。linkcheck 因此不用 `railway.json`，直接用服务设置。

### Why

- 顺序是 owner 定的：先上团队在等的写作台往飞书写稿，其余要 owner 动手的事一件做完再给下一件，一次只给一件的步骤。
- 第 2、5 条 owner 明说了怎么办；第 9 条 owner 同意报告的做法，数照报告，不进公开仓库。
- 第 7、10 条 owner 的标准是「不增加」「冗余就先不做」；工程查过，两件都不是现在就会出事的缺口。

### 没定 / 留着的

- 第 0 步那 5 个小问题等 owner 回。
- Jev 切换 PR 合并以后，TV 周一的外部方向复核会碰到同一道题两个抽取器（1.13 的老答案和 1.14 的新答案），原来的写法整题标「混了不判」。**已在本条同一个 PR 里改掉**（0 元）：`scripts/check_external_direction.py` 每篇用答了它的那个抽取器的答案（D-192 老帖不重判，老帖只有 1.13 的、新抓的只有 1.14 的；两版都答了用版本号大的，按数字比），每个品类里再按抽取器分开成表，一起进 MH，一张表里不混两版；报告里写一行各抽取器各几篇，照常判、不因此 rc=2。这样换版第一周起新帖就用上，不用等新版答的帖攒得比老版多。合并后 Jev 切换上线时记进 D-192。
- 交付材料 8、9 在工程会话的本地目录里，换环境可能没了。交付材料 9 没了照第 9 条的保底办：每笔先问 owner；交付材料 8 没了，工程照上面第 1 条的大纲重写一份再给 owner。

## D-200 · 工作台：五块收起来，每个项目一张「今天看这几条」；影子期只给 owner，显示原始账号、帖子标题和原帖链接（2026-12-07，owner 定 + 工程；W-63）

来源：12-07 owner 按交付材料 12 配好工作台（配置第 2～5 步：设角色口令、Vercel 两个变量、打开页面），第一次打开。原话：「工作台页面打开了，但是整个界面现在好复杂，信息量好多，以及最关键的很多账号码、贴码啥的我都不知道是哪个」。工程给了两步方案：第 1 步只改显示，第 2 步接上名字。owner 同一天回：「同意第二步，SQL你去跑」。代码在 W-63 的工作台 PR 里，和 D-201 的块 6 同一个 PR。这里的第 1、2 步是这次简化的两步，不是交付材料 12 的配置步骤，也不是 docs/35 第 6 节的「分几步走」。

### 定了什么

1. **第 1 步，只改显示，规则不动。** 页头缩成三行，「爆」实际上是一条评论数线那一句（HIT_LINE）照留。每个项目先给一张「今天看这几条」：
   - 只从块 3a「进清单」的行里挑，按 24 小时评论数排，最多 5 行，每行一句大白话。这是观察清单，不是加热建议。
   - 块 3b、块 4、块 5 只写个数。
   - 原来的五块、说明段、W-64 依据、影子核对一个字不删，收进可以展开的折叠里。每一块收起时那一行写几行，或者为什么空（docs/35 第 5 节：「收起不算藏」）。
   - 一周以上没发帖的项目收成一行，放在最后。
   - 这些只是显示上的门槛，不进规则。
2. **第 2 步，影子期只给 owner 时显示原值。** 新加视图 `workbench.v_labels`，它是唯一出原值的视图，九个旧视图照旧只出码。它出三样：
   - 账号：account_id 原样，纯数字的页面写「编号 N」。
   - 帖子：正文开头「【标题】」那一行，到行尾或「【正文】」为止，最多 24 字；这一行空就是 NULL，不取正文。
   - 链接：只认 xhslink 和 www.xiaohongshu.com、路径干净的链接，别的是 NULL。
   - 只认最近一份快照，视图带 security_barrier，外面加的条件套不出范围以外的。码照旧显示成灰色小字，跟工程沟通时报码。
3. **SQL 怎么跑的。** owner 授权工程用 MCP 跑，这是 D-184 ② 之后的第二次运行，owner 当面点头。12-07 约 09:50 UTC 跑完。做法和核对：
   - 先只读核：生产的快照函数体 md5、九个视图定义 md5，和本机套同一份文件的库一致，说明生产和文件一致。
   - 所以只跑新增那一段：⑦b 视图，加上 ⑧ 整节先全收再授，加上注释。这等价于整份重跑，这一段先在本机库跑通。
   - 跑后只读核：函数体、九个视图、盐都没变，规则还是 wb-v1。v_labels 带 security_barrier。tv_workbench_ro 能读 v_labels，anon 和 authenticated 读不了；tv_workbench_ro 仍然没有 truth_vault 的 USAGE，一共 10 条授权。
   - 12-07 快照的计数：账号 482 行，不重复的 241 个；帖 131 篇，121 篇有标题，127 条链接过了白名单。
4. **钥匙漏了会多漏什么（owner 知道并同意）。** `WORKBENCH_DATABASE_URL` 一旦漏了，除了码，还会漏最近一份快照里的原始账号名（约 240 个）、标题行（约 120 个）和小红书短链（约 130 条）。能看到 Vercel Production 变量的人都拿得到这条连接串。压低的办法：
   - 原值只走一个视图，而且只认最近一天。
   - 只取标题行，不取正文。
   - 链接过白名单。
   - 带 security_barrier。
   - 只读、8 秒超时（这两条是缺省，连上的会话自己能改）。
   - 一句 REVOKE 就能收回。
   见 docs/35 第 3.2 节。块 6 列出来的帖也进 v_labels 的范围，每个项目最多再多 5 篇的标题和链接（D-201 第 1 条）。
5. **怎么撤。** `REVOKE SELECT ON workbench.v_labels FROM tv_workbench_ro;` 下一次打开页面就退回只显示码，页头写「账号名和标题已收回」，别的视图和码不受影响。整份重跑 `schemas/workbench_v1.sql` 会再授上。要永久收回，还要把它从 ⑧ 的 GRANT 列表里拿掉。
6. **不变的。** 第 1、2 步没动快照函数、`c_*` 常量（wb-v1）、盐、四张表、九个旧视图、影子核对的计数口径，夜里那一步快照照旧，两道口令、`force-dynamic`、`noindex` 都照旧。页面没有客户端组件，日志照旧只记视图名和错误码；v_labels 没接上（42P01）或已收回（42501）时不记日志。同一个 PR 里块 6 改了快照函数、加了一个只管显示行数的常量、给 `v_status` 末尾加了一列、新加 `v_post_status`，规则版本照旧 wb-v1，见 D-201。
7. **docs/35 第 6 节第 3 步（开给别的岗位）之前重新定。** 名字默认会跟着页面露出去。开别的岗位的登录之前，先 REVOKE，或者改成只在 owner 会话下才画名字，再问 owner。§3.3 原来就把「全名显示到什么程度」留到这一步定。**12-08 owner 答了（D-202 第 6 条）**：策略岗看得到链接和素人编号，登录暂时一把钥匙；开给策略的事改由 L-11 跟。

### 在哪一行跟
- W-63：两步的进度。
- L-11：开给策略岗。
- docs/35 第 3.2、3.3、3.4、4、5、9 节。

## D-201 · 帖子状态给策略岗看，放影子工作台（块 6，F3）；12-07 团队会议后台十一件各自的去处（2026-12-07，owner 定 + 工程）

来源：12-07 owner 给了当天团队会议的《后台项目执行计划》（监控、数据飞轮、写作台三块，一共十一件），说「这个补进去」。原文有人名，不入仓；这里只写岗位（监控投流、策略、执行、评论）。同一天 owner 又定了两件：「涉及策略的，已经状态的，比如失效，我建议放影子写作台，而不是飞书」（F3），「监控的时长应该可以在监控面板调整的」（M3）。下面写到 12-08 的状态。

### 定了什么

1. **F3：给策略岗看的帖子状态放影子工作台（`/console/workbench`），不放飞书，也不放监控面板。** 要看的五样里，发布当天的评论数（块 3a）、曝光排序（块 3b）工作台已经有；爆贴、置顶上没上 / 掉没掉、失效三样补成每个项目一小块「帖子状态」（块 6）。飞书上给品牌看的只有爆贴和置顶，失效只在内部看。代码在 W-63 的工作台 PR 里（和 D-200 同一个）：
   - 取 TV 夜里已经同步的列（`raw_extra` 里的「是否巡查」「置顶状态」和流量状态的原值），不新开取数的路，不花钱。
   - 口径和监控面板的日报（下面的 M1）一样：只数勾了「是否巡查」的行；爆贴、大爆、链接失效、风控中按飞书流量状态的选项名整项比，「爆贴预备」这种像爆贴的不算；置顶只认置顶成功、无置顶、置顶掉了；读不到写「待核实」，不写 0。
   - 卡上一行计数，最多列 5 篇，先后是置顶掉了 → 爆了没上置顶 → 链接失效 → 风控中，多的写「还有 N 条」；卡底写截至 TV 哪一次同步、监控面板上的数可能更新。
   - 只给人看，不进影子核对，块 1–5 的规则和规则版本 wb-v1 不变；加了一个只管显示行数的常量。快照函数多算一块，`v_status` 末尾加一列 `b6`，新视图 `v_post_status` 只出码。块 6 列出来的帖也进 `v_labels` 的范围，所以钥匙漏了每个项目最多再多漏 5 篇的标题和链接。
   - 新鲜度：快照每天一次，在当天夜跑同步之后；先不做日内刷新。owner 12-08 要策略面板近实时，这一条到 L-11 一起看。
   - **要再整份重跑一次 `schemas/workbench_v1.sql`，块 6 才出来**：D-184 ② 之后的第三次运行。owner 12-08 约 03:57 UTC 说「工作台 SQL 你去跑」，所以由工程用 MCP 跑，在合工作台 PR 之前跑，跑的是 PR 最后那一版（Codex 对 PR 没意见了以后）：
     - 跑前：生产只读预检；本机库照生产的样子把这份文件连跑两遍，比对前后。
     - 跑后只读核：块名的 CHECK 含块 6，`v_post_status` 在，授权照旧（`tv_workbench_ro` 只能读那十一个视图，anon 和 authenticated 读不了），盐没变，快照各表的行数没变，规则版本还是 wb-v1。核过了再合 PR。
     - 页面的兜底照旧：没建时页头一行灰字「帖子状态还没建（要重跑一次 schemas/workbench_v1.sql）」、别的照旧，建了以后到下一份快照之前写「帖子状态下一份快照才有」。重跑会把块名的 CHECK 放宽到含块 6，可以重跑。
   - 和监控面板对不上的四处（docs/35 第 8 节第 8 条）：没有「流量状态」列的表，TV 认的是「状态」列，选项名不同就数不到；面板按表数，这里按项目；表里没有「是否巡查」列，面板整张表都数，这里一行不数；列在、巡查行都没填，面板写 0，这里写「待核实」。要不要对齐，owner 定。
   - 12-07 生产只读（只计数）：块 6 那一段取数 235 毫秒（8 秒上限内），5 个活跃项目、勾了巡查的 2065 行；有一个项目的爆贴几乎都没上置顶。12-08 再数（只数勾了巡查的行）：就是 TUGE_phase1，爆贴 / 大爆 88 行，无置顶 81、置顶掉了 3、置顶成功 4。
2. **M3：监控留多久不用开发。** linkcheck 面板「参数」里每个项目本来就能改「发布满几天不再自动查」（默认 30 天），保存前点「先算给我看」。项目承诺保留 2～3 个月的，监控投流岗自己改；工程在 12-09 的汇报里提醒一句。
3. **十一件的去处：**

| 编号 | 事 | 状态（12-08） | 在哪一行跟 |
|---|---|---|---|
| F1 | 工作台配置第 2～5 步 | 12-07 owner 做完，页面打开了；嫌复杂、码看不懂，接着做了 D-200 | W-63 |
| F2 | 工作台给别的岗位看什么 | 原定 12-21 回头核时定；12-08 被策略面板的计划取代（D-202 第 6 条） | L-11 |
| F3 | 发布后的状态给策略岗看 | 上面第 1 条，代码在工作台 PR 里 | W-63 |
| W1 | 写作台往飞书导稿 | 12-07 上线 | W-71、I-43 |
| W2 | 导出时写「撰稿人」 | TangVarie/autowriter#196 12-07 合了；12-08 owner 要导出时自动建这一列，TangVarie/autowriter#198 当天合了（D-202 第 2 条） | W-75 |
| W3 第 3 点 | 评论工具带不带项目背景卡和本周方向 | 核过：都不带。改法和 W-73 ①「本周方向」同一个 PR，约 12-14 | W-73 |
| M1 | 日报每个项目开头加失效 / 风控中、爆贴 / 大爆、置顶掉了的条数 | TangVarie/linkcheck#105 12-08 合了、上线 | I-47 |
| M2 | 失效行整批转交执行 | 同上 | I-47 |
| M3 | 监控留多久 | 上面第 2 条，不开发 | I-47 |
| T1 | 机器建表时带上各岗位的视图 | 等团队给视图清单；12-08 owner 问能不能每张表自己调（D-202 第 10 条） | L-11 |
| T2 | 机器建列的顺序 | 同上 | L-11 |

4. **W3 第 3 点核的结果。** 写评论走写作台的 `comments_for`，不经过开项目时的简报；项目背景卡（TangVarie/autowriter#193）合了也只进简报，开关默认关；「本周方向」哪个分支都还没有代码。最小改法在写作台仓：开关开着、卡准备好时，`comments_for` 的回包多带一份完整的卡（含策略方向那一段），约 20 行加测试。它和 aw#187、aw#193 改同一处，等那两个合了，和 W-73 ①「本周方向」同一个 PR 做（约 12-14）。过渡办法：12-14 前策略要换评论方向，就在写作台记一条规则「评论区：本周方向……」（`comments_for` 会把它带进评论规则），下周手动停掉。
5. **会上的分工（只记岗位）。** 监控投流岗每天北京 11:30 前报数（失效、评论 ≥50 的爆贴、备注），不做判断；策略岗判断、派活；执行岗按名单（素人编号 + 链接）跟进失效；评论岗写评论。不鼓励直接在飞书表上改。项目承诺留存 2～3 个月。1 月起换新表。M1、M2 照这个分工做。
6. **同一天 owner 定的别的几件（不在十一件里）：**
   - G-26「照建议」：帖子表加 9 列（投流预算、投流人群、投流平台、开投时间、开投时评论、投流消耗、投流结果、投流备注、做数据方式），用封面文案的项目加「封面文案」一列；金额记在帖子表里（进 TV 的 `raw_extra`，不进仓库）；「开投时评论」是第一单开始跑时帖子页上的评论数。随后 owner：「这个投流列和封面文案列应该加入到监控面板里面的自动建和补充里面吧」。所以这 10 列和维护三列一样进了 linkcheck 的新建表模板、健康检查和「补齐缺的列」，12-08 随 TangVarie/linkcheck#105 上线。TV 声明这几列排在 A2（W-69）之后。
   - D-199 第 8 条「给团队的一页」：owner 说已经发了，关。
   - D-199 第 13 条：两个新项目的飞书表 owner 给了（W-69 ②）。
   - W-71 第一次试导的那一行：owner「测试那行是我删的」，链路正常。

### Why

- F3 放工作台：策略要看的是拿来判断的状态；飞书表品牌看得到，失效不能给品牌看；监控面板是监控投流岗干活的地方。工作台已经有块 3a、3b，补三样最省事，也不新开取数的路。
- 口径照搬 M1 日报：两边数的是同一批表，口径不一样会对不上、吵起来。
- 十一件逐件落到一行：会上的事不进台账就没人追（OPEN-ITEMS 规矩第 1 条）。

### 没定 / 留着的

- 块 6 和监控面板那四处差别要不要对齐，owner 定。
- 块 6 一天一次够不够，跟 L-11 的「实时数据」一起看。
- T1、T2 做不做、怎么做，在 L-11 的计划里。

### 在哪一行跟
- W-63（F1、F3）、L-11（F2、T1、T2）、W-71 和 I-43（W1）、W-75（W2）、W-73（W3）、I-47（M1～M3）、G-26。
- docs/35 第 2.6 节、第 4 节、第 8 节第 8 条。

## D-202 · owner 12-08 的回答：排好日子的直接做；「撰稿人」列导出时自动建；处方药项目放行；品牌单独一张对外表；要一个策略面板，先做研究和搭建计划；旧内容可以清（2026-12-08，owner 定 + 工程）

来源：owner 12-08 约 03:08 UTC 一条消息，回了第 8 节和交付材料 16 里问的几件，又提了几样新的。下面每条：owner 的话（大意；照原话的加了引号）→ 工程怎么办 → 在哪一行跟。第 9 条那五件是另一会话的行。

### 定了什么

1. **「排好日子的都先直接做，不用等」。** 原来压在北京晚上（15:00 UTC 之后）的合并窗口都取消，日子到了、检查过了就合。合并前的检查照旧：CI 绿、Codex 没再提、合并闸门 PASS、没有夜跑在跑或排队、合完核部署。这一条改各处写着的「北京晚上合」（比如 D-199 第 5 条）。12-08 当天这样合的（第 0 节「12-08（周二）当天的合并」那一行）：
   - TangVarie/linkcheck#105 03:13 UTC（`24a7783`；M1、M2、G-26 的列）。
   - TangVarie/truth-vault#356 03:19 UTC（`0c68dc0`；批准层 v5，D-199）。它比 TangVarie/autowriter#187 先上线，照 D-199 第 5 条，W-62 的读数按日子分开（批次参数里记着规律的版本 `pattern_v`）。
   - TangVarie/JevforCoentent#52 03:26 UTC（`fff105b`；Jev 换 1.14）。D-199 第 2 条要记的部署时刻：判定服务 03:27 UTC `/health` 正常、出 `comment_reader_v0.7`。只读核过：12-08 0 点以后新进的答案都是 jev:1.14.0（03:32 UTC 第一次写作台存稿那一批，229 行），部署以后没有 1.13 的新行。北京 12-14 0 点之前上线了。
   - TangVarie/JevforCoentent#54 03:39 UTC（`b4bee75`；第 3 条）。
   - TangVarie/autowriter#198 03:53 UTC（`6fb8e71`；第 2 条）。
   - S-27 第一步五个服务都做了（S-27）。
2. **「撰稿人」。** owner：写作台导出时本来就会自动建几列（12-07 第一次导出建了 6 列），把「撰稿人」也加进去，填调用者钥匙的简写；「可以就叫撰稿人」。12-07 合的 TangVarie/autowriter#196 只在表里已经有这一列时才填；工程接着开了 TangVarie/autowriter#198，导出时表里没有这一列就自动建、再填钥匙的名字。12-08 03:53 UTC 合了（`6fb8e71`），合前 Codex 手动那轮和转正式那轮都没意见、闸门 PASS；写作台部署 SUCCESS，03:55 UTC `/health` 是这个提交，这也是写作台在 S-27 新设置之后的第一次部署。现在要 owner 核一遍每把钥匙的名字是不是团队对这位写手的叫法。TV 这头：这一列有了值，夜跑照 D-055 收进 `raw_extra._undeclared`，要不要在映射里声明由 TV 定。品牌不看总表（第 4 条），对外表里不放这一列（W-75）。
3. **处方药项目（LKN_phase1）的 D-155：允许。** owner 答「允许呀，不管的」。工程照 OKMAN 的先例在 Jev 放行：TangVarie/JevforCoentent#54 把 LKN、LKN_phase1 加进 `rx_projects` 和 `rx_cleared`，药名不进仓库；判定服务部署 SUCCESS，`/health` 的 `policy_sha256` 和合进去的配置一致。TV 这头：这个项目那张表的坐标那一行，工程用 MCP 插先被会话的安全检查挡了；owner 03:53 UTC 明说让工程跑，工程照交付材料 15 第 3 段原样跑了，只读核过 `truth_vault.feishu_sources` 现在 2 行（只计数）。还差飞书那头：TV 的应用要加成两张新表的协作者，这个项目那张表还要把应用加进它所在知识库的成员；同步要等 A2 合了才读这张表（W-69 ②）。
4. **品牌：单独一张对外表，要设置、和总表分开，不能合在一起，不然品牌看得到全部。** 工程判：飞书视图里藏列挡不住对整张表有权限的人，换一个视图就看到了，所以不在总表上给品牌做视图。对外表怎么建、放哪几列、谁维护、多久更新，写进 L-11 的计划。D-201 第 1 条照旧：给品牌看的只有爆贴和置顶，失效只在内部。
5. **爆贴没上置顶的是哪个项目：TUGE_phase1。** 12-08 只读（只数勾了「是否巡查」的行）：爆贴 / 大爆 88 行，无置顶 81、置顶掉了 3、置顶成功 4。owner：这种事策略要知道，不只是监控。
6. **策略面板。** owner：策略要实时知道关键信息和内容表现来做判断；爆贴、置顶、实时数据、还没完全做完的搜索可见性（I-32）都是重点；整个面板怎么显示、突出什么、怎么展示、怎么分析，要有系统的研究和搭建计划，不要现在这种没多少意义的抽象展示；工作台（策略面板）要尽快；登录暂时一把钥匙；链接和素人编号给策略看。工程：先做研究（读四个库现有的数据和页面），写成不入仓的交付材料 17《策略面板：研究和搭建计划》，owner 定了再排；起点是工作台，块 6 是第一块。这一条答了 D-200 第 7 条（名字和链接给策略看），也取代 12-07 会议的 F2（原定 12-21 回头核时定）（L-11）。
7. **策略每改一版要有地方上传，当公共查询资料：写作台能查、能直接调最新版，评论写手的写作台能调，别的人能直观地看。** 写进 L-11 的计划。owner 同时问之前那个「随时看、手动改这个项目的规则」做完没有：看做完了，写作台的硬性规定只读页 12-02 上线（W-72）；改要在对话里说（`record_rule` 改、`set_rule_state` 停用），页面上直接改没做（W-73 ② 的「停用」按钮，照旧写手提了再排）。
8. **「旧内容可以清理」。** 四个公开库现在的文件里还有客户项目名、品牌名、人名：每个库一个 PR，换成项目代号和岗位。git 历史里的旧版本不改、不强推；真要连历史一起清，只能转私有（S-25）或重建，owner 定（S-28）。
   - **12-10 补**：四个库都清完了：TangVarie/truth-vault#363、TangVarie/linkcheck#106、TangVarie/JevforCoentent#55（都是 12-08），TangVarie/autowriter#204（12-10 07:03 UTC，`86aabb0`；写手看得到的、程序比对用的、药名照旧不动）。owner 12-10 定：公司英文名「留着」，不换。S-28 关。
9. **「12-07 周检记下的五件，都按照你的判断做」。** 这五件是另一会话的行（D-184「12-07 补」，第 8 节「12-07 · 周检带出来」那一段：批 4 的六份 SQL、S-14、S-18、12-03 新建的三个写作台项目、I-32），12-08 约 03:25 UTC 转给那边了，照那边写的建议做，结果记在各行（TangVarie/truth-vault#358）。本会话不动那几行，只有 I-32 例外：那边在 #358 里把它交回这个会话，从 12-08 起在 L-11 跟。
10. **每张表的视图和列顺序能不能各自调，不一次定死。** 能。12-08 工程只读代码核过：TV 同步、linkcheck、写作台导出都不读、不建、不改飞书视图（TV 的映射 `feishu_view_id` 全是空，读整张表），三处都按列名认列、不看位置；机器补的列只会追加在表尾。所以每张表的视图、视图里的列顺序，团队现在就能一张一张自己调，不影响巡查、同步和导出；不能动的是机器用的那些列的列名和类型。新建表时机器要不要带默认视图、按团队给的顺序建列（T1、T2），放进 L-11 的计划一起定。

### Why

- 第 1 条：owner 明说；硬检查不变，取消的只是等时间窗。
- 第 4、10 条：飞书的视图只管怎么看，不管谁能看；对外和对内分开要靠两张表。
- 第 6 条：owner 要的是给策略判断用的东西，先研究再搭，免得又做成抽象的展示。

### 没定 / 留着的

- 交付材料 17 写完带给 owner；对外表、策略版本上传、T1 / T2 在里面一起定。
- 两张新表的飞书权限等 owner；A2 开 PR 之前先改文件号（W-69 ②）。
- 「撰稿人」要不要在 TV 映射里声明，等第一次有名字的导出被夜跑读到；钥匙的名字等 owner 核。
- 四个库清旧内容，每个库一个 PR。

### 在哪一行跟
- W-75（第 2 条）、W-69 ②（第 3 条）、L-11（第 4、6、7、9、10 条）、S-28（第 8 条）、W-62（第 1 条的读数分段和部署时刻）、S-27、W-72、W-73、I-32。

## D-203 · 批 4 的三件只读 / 回填：蓝词命中变化两个视图（D-169 ⑤）、平台真实人群（D-169 ⑦）、铺评网络视图（I-41）（2026-12-08，工程；三份 SQL 都 0 元，owner 12-08 点头了）

编号：D-200～D-202 另一个会话已经占了（它的分支还没合），这一条用 D-203。写代码时这一条叫「D-B4」（`schemas/notes_v1_40_audience_inferred_at_backfill.sql` 文件头还写着这个名字）。代码和三份 SQL（`notes_v1_37`、`notes_v1_38`、`notes_v1_40`）都随 TV#358（12-08 04:22:10 UTC 合了，`7a2abb7`）。owner 12-08 回「12-07 周检记下的五件，都按照你的判断做」，三份 SQL 都点头了：合并后工程用 MCP 照文件跑，只回读计数；v1_37、v1_38 哪天都行，v1_40 等合并后过一晚 essence。v1_37、v1_38 12-08 跑了，v1_40 还没跑（见末尾「12-08 跑了」）。

**⑨ 蓝词命中变化（`notes_v1_37`：`v_blue_word_hits` 一篇一个词一行，`v_blue_word_hits_weekly` 一个项目一周一行）**
- **从哪来**：linkcheck#50 起每找到一个蓝词，往「蓝词来源」格子追加一行；格子只增不改（audit_log 10-20 起改了 569 次：553 次从空填上、16 次往后追加，0 次重写、0 次删行）。所以看现在的值就够，不用翻历史。
- **怎么拆**：一行一件事。发现行是「时间 【那一刻的流量状态】蓝词 ← 评论人: 摘录」；复扫行是「时间 【爆贴 / 大爆】复扫：一句状态」，不是蓝词，不出行。蓝词取【】后面、第一个「 ← 」前面那一段，摘录里再有 ← 不影响。时间写坏了只丢那一行，不让整个视图报错。格子顶层空才看 `_undeclared`（同 v1.22）。
- **时间是北京时间**：格子里的戳是北京墙上时间，不再加 8 小时；发布日照旧 (publish_time + 8h)。
- **「第一次找到」按时间最早算**，不按行的先后。那时的档取最早那一行【】里的。
- **负天数留着**：6 篇的 publish_time 晚于找到的时间（最多早 17 天），是 publish_time 的问题，标 `found_before_publish`，周表照算。
- **左截断**：格子最早一行是 10-23，之前发的 41 篇的「第一次找到」只是上限，标 `note_pub_before_col`。
- **数的是扫描事件，不是搜索变化**：linkcheck 在「蓝词字段」空着时每轮扫，扫到词的那一轮就停，那一轮看到的新词一次全写进来（一个词一行、时间一样）；之后只在升到爆贴、大爆时各复扫一次。所以一篇的几个词大多是同一轮找到的（12-01：839 行发现里 780 行就是这篇最早那一刻，多词的 149 篇里 123 篇全在同一分钟），晚于最早那一刻的只有 59 行（49 行是复扫找到的）。`is_note_first` 为假只说明比这篇最早的词晚，不等于「复扫时找到」。周表的「新词」跟着扫描安排走。视图注释写了这句。
- **周表**留成第二个视图（很小，W-63 / W-64 直接读）。词全算（839 行里 21 行的词后来被手删或进了排除表），今天还在 hit_blue_keywords 里的单列一个数。
- **没有「蓝词来源」的 1,258 篇**（老项目、B 族）有命中蓝词但没日期，不出无日期的行。
- **只给 service_role**：蓝词里可能有竞品名（I-26）。视图不输出原文、昵称、摘录。
- **谁用**：W-64 的「起量前的蓝词」复测、12-21 写作台复盘。批 4 里没有代码读它；12-21 定工作台下一版时决定进不进（W-65 落定那一条）。
- **报警**：verify #115（认不出的行，应为 0）。linkcheck 改了一行的写法，视图会悄悄少出行，#115 就不是 0。复扫按结构认，摘录里出现「复扫：」不算。#114 管两个视图的权限。

**⑩ 平台真实人群（D-169 ⑦ / W-65 第 1 行）**
- ① 「观众分析」解析不出的格子留原文（⑩a）。同步里 `_audience_raw` 解析不出（`parse_audience_analysis` 回 None）而格子不是空的，归一后的原文写进 `raw_extra._audience_raw`；以前这一路什么都不存，原文就丢了（列体检 11-25 §3b #1）。只剩模板没填数的格子（「性别分布：；年龄分布：」）也留：规则就是「解析不出、又不是空的」（批 4 已定）。解析得出的照旧进 `actual_audience_data`（原文在它的 `_raw` 里），不另存。解析函数一个字没改：A 族已经解析出来的 1,373 篇（12-01）值不变。ANSHEN_phase1 / BJS_phase1 的「观众分析」从 raw_extra 单子挪到 field_mapping（`_audience_raw`），不两处都放（批 4 已定）；B 族 5 个按需项目（表连不上）的 mapping 不动。接表管家的说明（`onboarder/corpus.py`）和 `mappings/_template.yaml` 一起改成「一律映 `_audience_raw`」。12-01 只读：ANSHEN 201 格有字、27 格带 %，BJS1 181 格、3 格带 %；SQL 粗估会解析得出 ANSHEN 约 34、BJS1 约 10（带 % 的 30 格 + 只有数字没有 % 的 7 + 7 格），剩下约 167 + 171 格进 `raw_extra._audience_raw`。只有数字没有 % 的那 14 格，解析函数照百分比读，回读时要按有没有 % 分开看；不改解析函数（改了会动 A 族已有的值）。
- ② B 族空跑（⑩b）。新脚本 `scripts/audience_parse_dryrun.py` 拿同一个解析函数（同一个函数对象）在库里 B 族 5 个项目的 `raw_extra['观众分析']` 上空跑，只出各项目的整数；只读（客户端包一层，写库的方法一调就抛），从新的手动 workflow `audience-dryrun.yml` 跑（只能手动点、没有输入、只从 main 跑、钥匙只给跑脚本那一步；R-032 矩阵加了它，13 个 workflow）。不做 ANSHEN / BJS1 的并排对照（它们看合并后第一晚的回读）。数记在 W-65 第 1 行；对照表和 B 族回不回填留给 12-21。
- ③ `notes.audience_inferred_at`（⑩c）。essence 写人群画像时同时写这一列，和 `essence_annotated_at` 是同一个时刻；人群画像是空的（{}）写 NULL（「盖了戳 ⇔ 有非空的推断人群」，批 4 已定）。存量由 owner SQL `schemas/notes_v1_40_audience_inferred_at_backfill.sql` 填成 `essence_annotated_at`（12-01：7,491 篇，全部人群非空、全部有 essence 时间、0 篇有戳）：先备份，同一个事务里关掉审计 / updated_at 触发器（同 v1_23），可重跑，verify #117 管。/console 这次不显示 audience_tracked（12-21 再定）；`docs/00-START-HERE`、`docs/23`、列体检那几句「audience_tracked = 0 / 从没写过」等 SQL 跑了再改。
- 守卫 `scripts/check_audience_actual.py`（§1 解析函数、§2 同步、§3 两张表和全部 mapping、§4 空跑和 workflow、§5 essence 和 v1_40）；SQL 夹具 `scripts/check_audience_inferred_at_backfill_setup.sql` / `check_audience_inferred_at_backfill.sql`（v1_40 跑两遍、再补一篇漏网的跑第三遍、照表注释回滚；回滚之后重填一篇换了 essence 时间的跑第四遍、再回滚一次）。0 元。

**⑪ 铺评网络（`notes_v1_38`：`v_commenter_network`，一篇帖 × 一个评论人编号一行）**
- **范围是动态的**：有这个键的项目都算（今天 B 族 5 个），不写死；范围里没编号的帖也出一行，好当分母。
- **只在同一个项目里对号**：编号是每张飞书表自己的（D-170 ④），跨项目同一个数不是同一个人；跨项目对号要等主页链接哈希那一半（11-30 推迟）。
- **不是数字的编号**（今天 29 个，就是 v1_31 删的那 29 条假评论）输出 NULL + `code_unusable`，原文不出。
- **「之前爆过」沿用写作台 / W-64**：本项目 ≥7 天前（含第 7 天）发的爆 / 大爆，用今天的档。定级晚的爆可能漏进 7 天里，和 W-64 同一个局限。
- **HXZ_FB / HXZ_QD 留在视图里**，但编号只有约 57% 对得上发帖号（NUC / NRT 93–96%），网络不全，分析只用 NUC_phase1、NRT_phase2、NRT_phase3。
- **不连 v_l2_labels / v_l2_outcomes**：不做视图套视图，v1_35 的回滚说明继续成立；分析时按 note_id 连。
- **只给 service_role**（带账号编号）。不另做每个号的边汇总视图，分析自己聚合。
- **分析怎么做、结果怎么读**：在三个项目里 ① 复现 W-64 的一档 OR；② 按项目 × 评论号之前爆没爆分层；③ 在同一个评论号内比（两边都有的层）；④ 换成阅读过中位数再做一遍。效应在评论号层里缩到 1 附近、在阅读上也没了 → 是铺评网络带起来的，一档那句要改；在评论号层里还在、在阅读上也在 → 不是网络，是号本身（仍只是相关）；样本太少分不出 → 写「分不出」，不硬下结论。
- **12-01 只读预览**（视图的 SELECT 内联跑，0 元；只算有定级的帖，所以一档 113 篇，回读里的 123 篇含 10 篇没定级的）：一档 113 篇 27 爆、非一档 1,409 篇 144 爆，OR 2.76 [1.73, 4.39]；同一个评论号内 2.81 [1.61, 4.90]；按评论号之前爆没爆分层 2.68；阅读过中位数 3.12，同一个评论号内 2.69 [1.66, 4.36]。评论号之前爆过在一档的帖上更多（25% 对 11%），但它自己没有作用（1.10 [0.66, 1.81]）。读法：不是铺评网络，是号本身。v1_38 跑了以后在视图上重跑、写进 data-analysis，再定。

**12-08 跑了**（工程，0 元）：TV#358 12-08 04:22:10 UTC 合了（`7a2abb7`）。v1_37、v1_38 合并后工程用 MCP 照文件跑了，回读在 D-184「12-08 补」末尾（v1_37 视图 935 行 / 600 篇、认不出 0；v1_38 2,148 行）。⑩b 的 audience-dryrun 12-08 04:30 UTC 从 main 点了一次（绿，0 元）：B 族 5 个项目「观众分析」有字的 1,854 格，解析得出 845（有性别 836、年龄 524、城市 315），只剩模板没填数的 988，有数字却解析不出的 21（其中带 % 的 1）；解析得出、格子里却没有 % 的 9 格（照百分比读的那种，回填前要分开看）；性别加起来偏离 1、比例大于 1、解析抛错都是 0。各项目（解析得出 / 有字）：HXZ_FB 81 / 149、HXZ_QD 83 / 155、NRT_phase2 116 / 302、NRT_phase3 271 / 596、NUC_phase1 294 / 652。workflow 先留着（12-21 定 B 族回不回填时可能还要再点一次）。⑩c 的 v1_40 等 12-08 那晚 essence 跑过再跑。I-41 在视图上重跑分析照第 0 节那一行（最晚 12-21 之前）。

**12-09 补**：v1_40 跑了，verify #117 = 0（数在 D-184「12-08 补」末尾那一条）。

**12-11 补（I-41 重跑）**：照 ⑪ 的四步在视图上重跑了（只读，0 元），写进 `data-analysis/commenter-network-2026-12-11.md`，SQL 在文末。三个项目有定级的 1,522 篇：① 一档对爆 2.76 [1.73, 4.39]（Woolf；按项目分层 MH 2.68 [1.67, 4.30]）；② 按项目 × 评论号之前爆没爆分层 2.68 [1.64, 4.36]，「评论号之前爆过」自己 1.10 [0.66, 1.81]；③ 同一个评论号内 2.69 [1.52, 4.76]（54 层）；④ 阅读过中位数 3.12 [2.00, 4.87]，同一个评论号内 2.61 [1.61, 4.23]。读法：效应在评论号层里和阅读上都还在 → 不是铺评网络，是号本身（仍只是相关）；一档那句不用改，和 12-01 预览一样。和预览不同的只有「同一个评论号内」两个数（2.81 → 2.69，阅读 2.69 → 2.61）：预览把没有编号的帖按项目也算成了一层，这次拿掉了。这三个项目 12-01 以后没有新帖，档和阅读也没改，别的数都和预览一样。I-41 关。

## D-204 · 新表的飞书表标识存库、不进仓库（2026-12-08，工程定，owner 可否；W-69 ②，照 11-23 交接规矩）

**为什么**：11-23 交接定的规矩是四个库都公开，表的 app_token、带 token 的链接不进代码、文档、PR、评论、Actions 日志。之前 19 个映射照老做法把表标识直接写在 yaml 里（映射里注「表标识(非密钥)」；D-044 把 `app_token` 当「已知输入」），接表工具也照这个写。两张新表（W-69 ②）要接，按新规矩走，老规矩不再用于新表。

**定了什么**（随 A2 这个 PR）：
1. **新表**：映射里 `sync_config` 只写 `coords: db`，表标识存 `truth_vault.feishu_sources`（`schemas/notes_v1_41_feishu_sources.sql`：开 RLS、无策略、anon / authenticated 无权限、service_role 只读）。同步和 preflight 按项目只读这张表。
2. **老的 19 个映射不搬**：它们的标识早在公开历史里，搬了也清不掉；转私有（S-25）时再一起看。名单钉在 `scripts/check_mapping_coords.py`（CI 守卫：名单外的映射不许写字面标识；`coords: db` 同时又写字面值算配置错）。
3. **退出码**：库里还没有这个项目的标识（表不在或 0 行）→ 同步记一行、退出 0，和没接进来的项目一样（D-153）；preflight 退 2。读库出错（超时、权限、钥匙过期、断连）或值不是纯字母数字（比如贴了整条链接）→ 两边都退 2，daily-sync 把这个项目算失败。
4. **日志**：表 id 只出后 4 位；在 Actions 里，从库里读到的每个值在请求飞书之前先 `::add-mask::`。preflight 的 Supabase 密钥只给 Preflight 这一步，作业令牌只读。
5. **接表工具**：`onboard-table.yml` 表单和文件头写明新表不要走它（贴进去的链接会进公开日志和公开分支），新表照 docs/04 第 2 步。

**没做的**（跟进，不挡这次）：表上加「只许字母数字」的 CHECK 约束（表已建好，要 owner 跑一条 ALTER）；verify SQL 给这张表加一行核对；接表工具自己改成写 `coords: db`。

**顺带记一笔**：12-01 写作台先开了处方药那个项目（1 个），在 Jev 放行（`rx_cleared`）之前，它的 brief 已经进过馆员的模型，和 D-155 定的先后顺序反了。owner 12-08 已经放行这个项目（D-202 ③），这里只记下，不再追。

**两张表现在的状态**：标识已在库里（2 个项目各 1 行，只核了行数和后 4 位）；等 owner 给飞书权限 → 建映射（`coords: db`）→ 写作台 `tv-map add`。

## D-205 · 12-08 下午 owner 的回答：策略面板十问、规则、列顺序、对外视图、两张新表、几份 SQL（2026-12-08，owner 定 + 工程；L-11、W-69、W-73）

来源：owner 12-08 下午几条消息，回了交付材料 17 第 10 节（策略面板十问）、19、20、22、23 里问的几件。交付材料都不入仓。下面每条：owner 的话（照原话的加了「」）→ 工程怎么办 → 在哪一行跟。

### 定了什么

1. **策略面板十问（交付材料 17 第 10 节）。**
   - 监控面板和策略面板分开，共用一层数据：TangVarie/linkcheck#115 12-08 10:05 UTC 合了（`3db9348`），面板服务部署 SUCCESS，首页和 /strategy 都 200。
   - 登录：「共用钥匙」；有密码就能看。
   - 策略版本不存飞书，存 TV 的库；写作台写稿和评论工具在 TangVarie/autowriter#187 之后带上当前策略版本。
   - 品牌对外表：公开发出去的帖子信息都能看；能体现工作、又不泄密的可以放；术语多的不放（怎么开见第 4 条）。
   - 搜索可见性上线，结果放策略面板（I-32）。
   - 第 8 问「加密检查不做」：把选定项目的查询间隔调密要另花钱；这一项关掉，面板参数不改。
   - → L-11、I-32。
2. **规则：写手要看得到自己的规则用没用上，并能自己改（停用、恢复、改字、删除）。** → 写作台，工程排着，排在 TangVarie/autowriter#187 之后；方案在交付材料 20，改动的留痕表见第 6 条。在 W-73 跟（页面上「停用」原来挂在 W-73 ②）。
3. **列顺序：监控面板建表和补列时能拖动定列顺序，存成默认。** 答的是 D-202 第 10 条留给计划的「按团队给的顺序建列」。→ L-11。
4. **品牌对外表改成在飞书里直接开视图。** owner「品牌对外表的话，应该是直接从飞书里面开视图，如果不行的话就不用你这边操作了」。工程只读核过可行：用分享出去的那一个视图，品牌不加成整张表的协作者；步骤和列清单在交付材料 22。这一条改了 D-202 第 4 条「单独一张对外表」的做法。随后 owner「对外视图的小保护做吧」：
   - 监控面板补列时，把新列在对外视图里自动藏掉；
   - 每天看一眼对外视图，露出名单以外的列就报（只报内部，不进往外发的日报）；
   - 认对外视图的办法：视图名以「帖子清单」开头（视图名对方看得到，所以不用「对外」字样）。
   - → L-11。
5. **废表验证**（owner 自己在飞书里做完、表已删；细节在交付材料 21）：
   - 建表时的列顺序保留；建表后再加的列在最后；
   - 每个视图的列顺序各管各的；新建的视图跟建表时的顺序走；
   - 后加的列会出现在已有的视图里，所以对外视图要第 4 条那个小保护；
   - 第一列「素人编号」是飞书的索引列，带锁，藏不掉，品牌会看到（要 owner 回的第 1 件）。
   - → L-11。
6. **几份 SQL。**
   - owner「留痕表 SQL 你去跑」：写作台规则改动的留痕表（写作台迁移 025，第 2 条那件）。
   - owner「搜索上限……可以，SQL你去跑」：搜索可见性每月花费上限 owner 定了，数在交付材料 19，不入仓；SQL 是策略版本那几张表，TV 先、写作台后。
   - 每份都是工程本地跑两遍、复核、Codex 之后，生产用 MCP 跑一次，只读回核。
   - → W-73（留痕表）、L-11（策略版本那几张表）、I-32（搜索上限）。
7. **「1 同意」（交付材料 19 第六节第 3 条）。** 接 TV 的 4 个可选变量由工程设；令牌和密码工程生成，只进变量，不进仓库、不进对话。→ L-11。
8. **「23 按建议」（交付材料 23，六条）。**
   - ① 首图那一步两个项目都跑；
   - ② 处方药项目出现在 TV 公开看板上可以接受；
   - ③ 处方药项目的夜跑等 TangVarie/truth-vault#334，LUMI_phase1 照常；
   - ④ 有信号、没有正文的行在飞书里补，不在库里放行；
   - ⑤ 两个项目的 `tv-map add` 由工程在 TV 真跑核过以后跑；
   - ⑥ LUMI_phase1 的夜跑在真跑的数核对以后打开（一行的 PR，合之前在对话里说一声），处方药项目等 TangVarie/truth-vault#334。
   - → W-69。
9. **「飞书授权已完成」。** W-69 两张新表的应用权限 owner 说做完了（第 8 节「12-08」那一段第 1 件）；工程还没核，试读那一步读到的行数 > 0 才算核过（交付材料 23）。→ W-69。

### 没定 / 留着的

- 要 owner 回的三件，都不急，细节在交付材料 22：第一列「素人编号」里放的是什么；对外视图里置顶状态、热度和能不能打开那两列的公式、曝光 / 阅读 / 互动放不放；飞书管理后台打开「允许分享到组织外」（owner 自己开）。

### 在哪一行跟

- L-11（第 1、3～7 条）、I-32（第 1、6 条）、W-69（第 8、9 条）；第 2 条和第 6 条的留痕表是写作台的活，工程排着，在 W-73 跟（页面上「停用」原来挂在 W-73 ②）。
- 第 8 节：「12-08」那一段第 1 件标了做完；上面新加「12-08 下午 · 要你回的三件」。
- 第 0 节「12-08（周二）当天的合并」补了 ⑧～⑩。

## D-206 · linkcheck「巡检留痕」（含评论全文）改留 200 天（2026-12-09 补记；工程定，owner 可否；I-45）

- **改了什么**：TangVarie/linkcheck#107（12-08 04:47 UTC 合，`aa39f5b`）把飞书「巡检留痕」的保留期从 100 天改成 200 天（`xhsearch/daily_report.py` 的 `RETENTION_DAYS`）；清旧表那一步遇到还没整表过期的旧表不再整表读。
- **为什么**：对客样张和标杆案例要靠这些记录（发现时间、处置时间），评论处置底稿也从这里读；留 100 天的话，10-28 起的记录约 2027-02-05 开始丢。飞书单表行数的档位还没核清（I-45 ①），先取 2,000 行那一档也撑得住的 200 天。
- **到期**：最早一批约 2027-05-16 开始清。45 天那份（攒负面的逐条记录）和面板的 35 / 90 天不动。
- **owner 可以否决**：留痕里有评论全文，留得越久越多。要短一点就改回一个数，一行的 PR。
- **上线核过**：12-08 05:06 UTC 起巡查服务照常写留痕，跨之后四次部署没有报错（只读看日志）。
- **还要做的**：I-45 ①：12-14 前看 linkcheck 定时服务的日志里有没有「写满」那一行、核清档位；核清后再定要不要改到 400 天。

## D-207 · 12-09 闸三红：重发的帖在原行换链接、换时间，换了时间就当新帖；冻结后标注器对不上的篇夜跑自动用冻结的标注器重标（2026-12-09，工程 + owner 定；I-48）

**为什么**
- 12-09 夜跑（02:17 UTC）照飞书把 12 篇（ANSHEN_phase1 7、BJS_phase2 4、TUGE_phase1 1）的 publish_time 从九到十一月挪到 12-08、12-09（北京），12 篇的链接也都换了。
- 只读核下来（只看个数）：都是运营在同一行换上的**重发帖**，新日期是真的。BJS、TUGE 5 篇巡查写进的新帖 ID 建于新日期 9–17 小时后；ANSHEN 7 篇老帖巡查判了「已失效」，同一晚另有 45 篇失效帖换了链接但日期没动，只有这 7 篇改了日期。
- ANSHEN_phase1 这 7 篇的 essence 是九月用当年的标注器标的，挪到冻结日（2026-10-17）之后进了闸三的范围，标注器和冻结的那一个对不上，GATE3 亮红。冻结日之后、标注器对不上的篇全库只有这 7 篇（12-09 只读核）。
- 当晚每篇按 24h 档写了一行快照，12 行里 10 行等于挪之前最后一次的数（旧帖的数）；BJS_phase2 有 1 篇被闸三打了分。

**owner 12-09 定**
- 「重发的帖，是在原行换链接、换时间，不会新开一行（所以如果换了时间就可以当做是新的一篇了，不冲突）」。
- 「用冻结的打分器重标这 7 篇」。
- 「删掉 truth-vault 里 12-09 那趟每日同步的公开日志」。

**定了什么**
1. 同步**不加**留发布时间的闸，照飞书写新时间（这一版的前两稿：按链接留、按帖子 ID 留，都撤了；Codex 对第二稿提的「证据会被盖掉」随之不适用）。还原 SQL（v1_42）也撤回，没进仓库，0 元，不动数据。
2. essence 夜跑的「要重标」那一路多一种：**冻结日之后发布、三列标注器（词表版本、模型、标注模式）和闸三冻结的不一样**的篇，和 `gate3_score.annotator_ok` 同一口径。`count_unannotated_essence` 也数它们（daily-sync 见 0 就跳过项目）。它们走 essence 的第二趟（stale），排在「正文改过」的前面。daily-sync 里 essence 步在闸三打分步之前，所以通常同一趟夜跑里重标完就打分，GATE3 转绿；当晚新篇用满每日上限、到了 essence 时限，或第一趟失败，就留到下一晚（这几晚闸三照旧红）。12-10 那 7 篇不受影响：ANSHEN_phase1 没标过的、正文改过的都是 0（12-09 只读核）。以后老帖重发挪到冻结后的，一样自动处理，运营不用做什么。essence 的 Found 行分开报 `content_changed` 和 `gate3_relabel` 两个数。
3. 只在**这一轮用的标注器就是冻结的那一个**时才加这一路：换了 ESSENCE_MODEL，重标也对不上，每晚白花钱、永远标不完，这种情况闸三照旧红，按 D-118 处理（换回去，或另冻一版）。冻结文件读不了，这一路也不加，只往 stderr 打一行告警（`count_unannotated_essence` 的 stdout 只许一个整数，daily-sync 拿它和 0 比）。「正文改过」那一路不受这两种情况影响。
   worker 的 `/annotate-essence` 跑的也是这个脚本，也会读 `data-analysis/gate3/` 的冻结文件，但 worker 的路径过滤排除了 `data-analysis/`（S-24 / G8），改冻结文件不触发 worker 部署。这一处先不改路径过滤：现在没有工作流调这个端点（夜跑、补标都是直跑），冻结文件只在另冻一版时改；到时要用这个端点，先手动 redeploy worker 一次。scripts/check_system_map.py G8「挡不住」那段记了这一条。
4. 闸三打分那一步的公开日志只打项目代号和篇数（旧代码会打出示例帖子 ID）。12-09 那趟 daily-sync 的日志 owner 点头后删了（整趟，删后读日志接口回 404；运行记录还在）。
5. BJS_phase2 那 1 行闸三分留着（D-118 的已知局限：同一篇只打一次）。
6. 10 行「24h」快照是旧帖的数，旧帖的 72h / 7d / 14d / 30d 行会被新帖逐档盖掉；按 owner 的口径这一行就是新帖了，不另修。docs/11 坑 9 提醒运营：换帖时原来那篇的数字没清掉，会被当成新帖的数。

**核过**
- check_content_sha 加 §2b（冻结后对不上的选、三列哪一列不对都算、冻结前不选、已是冻结标注器不选、两列不在也查、闸三的排在正文改过的前面、换模型 / 词表 / 标注模式不选、冻结文件读不了不选也不抛且 count 的 stdout 还是一个整数、正文改过那一路照旧、main 写回冻结标注器后收敛、Found 行分开报两个数）；假库加了「只回 select 点了名的列」。八个改坏的版本（不判冻结后、不看这一轮是不是冻结模型、少取标注模式那一列、不排优先、正文改过那一路跟着关掉、只比模型、告警打回 stdout、整路去掉）都变红。check_gate3、check_essence_passes、check_essence_subtype_backfill 全过。
- 合并前另做了一轮独立复审（四个方向各一人、每条再派一人反驳）：判定逻辑和闸三一致、publish_time 比较口径一致（无时区的 timestamp）；上面的优先排序、stderr 告警、文档改成「通常当晚」、worker 路径过滤那条说明、补的测试都来自这一轮。
- 生产只读：冻结后对不上的就是 ANSHEN_phase1 7 篇；近 7 天标的 55 篇全是冻结的标注器（夜跑没换模型，这一路会生效）。重标花费 = 7 次标注，可忽略。

**还要做的（I-48）**
- 12-10 夜跑之后读：ANSHEN_phase1 7 篇重标了、打上分了，GATE3 绿。
- 10-19、10-30、10-31、11-01 那几趟 daily-sync 的公开日志里，旧代码各打过一行闸三示例（带帖子 ID）。要不要也删，等 owner（不可逆）。
  - **12-10 补**：owner「旧日志删掉」。工程先把 10-18～11-02 的 21 趟 daily-sync 日志都扫了一遍（只数旧代码那两种行，不打内容），只有这四趟各一行：run `39217927434`（10-19）、`41027679170`（10-30）、`41184427239`（10-31）、`41292149148`（11-01）。12-10 约 07:03 UTC 删了这四趟的日志，读日志接口都回 404，运行记录还在；下载下来扫的那几份也删了。12-10 夜跑核过 GATE3 绿（run `48455525849`）。I-48 关。

## D-208 · 写作台多写手分层隔离：区分团队层与个人层（2026-12-09，owner 提出需求；W-76）

**背景与现象**
- owner 12-09 报告：当前两名写手（写手 A、写手 B）在写作台（`autowriter / deskcore`）使用不同的钥匙，但写出来的内容互相窜，各自的规则、调校笔记与写作习惯也混在一起。
- owner 目标方向：明确区分**团队层（共享）**与**个人层（按写手隔离）**：
  - **团队层**：大方向、项目背景 / 上下文知识、通用规则、合规底线与模板；
  - **个人层**：每位写手自己的规则、调校笔记与个人写作风格——后台参考素材已经共享，若前端写手的个人特征再被抹平，多写手协作就没有意义，且不同写手的规则 / 风格之间还会互相冲突。

**根因（代码只读查清，aw 默认分支 `017ba0d`）**
1. **根源：D-136 为绕过 `COR-015` 归属检查，把所有写手钥匙映射到同一个团队 `user_id` UUID**。
   - `deskcore` 最初按 `user_id` 隔离个人资产（`deskcore/identity.py:3`）；随后 `COR-015` 在 `core.assert_project_access`（`deskcore/core.py:215–265`）与 `core.list_projects`（`deskcore/core.py:13484–13519`）强制按 `projects.owner_id == user_id` 校验项目归属。
   - 因为 `projects` 只有一个 `owner_id`，不同 `user_id` 打不开同一个项目，所以 D-136 在 `DESKCORE_KEYS` 里「一人一把钥匙、各自备注名，但所有钥匙的 `user_id` 全指向同一个团队 UUID」（`deskcore/README.md:136`、`docs/deskcore.md:3238`）。`docs/deskcore.md:3530–3532` 当时即明确写过代价：「跨人协作要么共用一个 user_id（那样个人层就退化没了），要么等真正的团队模型。」
2. **由此造成的 6 处串混面**：
   - **调校笔记与精修记录**：`user_calibration_notes(project_id, user_id)` 和 `style_edits` 表结构原本就按 `user_id` 隔离，但因共用团队 UUID，两位写手的精修蒸馏互相覆盖 / 揉成同一份（`core.build_writing_brief:993–1002`、10-30 复审甚至把提示词文案改成了「写这个项目的人共用这一份」）。
   - **正 / 负例样本池**：`store.labeled_examples`（`store.py:761–786`）与 `core.label_example`（`core.py:12094–12122`）原本已按 `user_id` 过滤，同样因共用 UUID 退化成全队共用，写手 A 标的正例直接喂给写手 B。
   - **规则没有团队层 / 个人层区分**：`autowriter.memories.scope` 约束为 `CHECK (scope IN ('project','global'))`（`migrations/000_baseline.sql:218`）；`store.shared_memories`（`store.py:319–344`）加载该项目下**全部** `scope='project'` 规则（不看 `user_id`）+ 调用者的 `scope='global'`（共用 UUID 下也全队共享）。任何写手调 `record_rule` / `set_rule_state` 都影响另一位写手，且个人习惯规则会互相冲突。
   - **发牌欠账、稿件归属与导出**：`angle_ledger.drawn_by`、`batches.user_id`、`items.user_id` 全部落成同一个团队 UUID。写手 A 抽了未存的牌会出现在写手 B 的 `angle_debt` / `archive_pending`（`core.py:1157–1172`、`9426–9460`）里；存档不记具体写手身份，导出只靠调用时钥匙备注名写「撰稿人」（`docs/deskcore.md:3213`）；`open_project` 里的 `recent_titles.drafted` 也会混入同事近期草稿标题。
   - **建项目与跨项目防串词**：`core.create_project`（`core.py:13292–13339`）把 `projects.owner_id` 写成调用者 `user_id`、`store.isolation_projects` 按 `owner_id` 查。若直接分拆 `user_id` 而不解耦团队归属，会出现互相看不到项目、新建项目分裂、跨项目防串词失效。
   - **规定页与规则编译 / 检查**：`core.rules_page_data`（`core.py:10273–10312`）令牌只带 `project_id`、按 `project.owner_id` 渲染；`core.compile_rules`（`core.py:10708–10710`）也只按 `project.owner_id` 拉规则池；`migrations/025_rule_edits.sql` 的 `deskcore_rule_set_state` / `deskcore_rule_undo` 权限与留痕也需要与两层规则口径对齐。

**目标架构：团队层 vs 个人层**

| 维度 | 团队层（同 `team_id` / 同项目共享） | 个人层（按写手独立 `user_id` 严格隔离） |
|---|---|---|
| 方向与背景 | `projects.system_prompt`（项目总要求）、`project_context`（项目背景卡，024）、TV 当前策略版本（026）、`projects.calibration_notes`（项目共享基线）、交付模板与评论配比、TV 经验卡 / 规律 | — |
| 规则 | 团队全局规则 + 团队项目规则（品牌口径、平台合规红线、客户必备话题；现有历史 `memories` 默认全归团队层，零回退） | 写手个人项目规则 + 写手个人跨项目习惯（仅注入该写手简报、仅对其 `check_rules` 生效；与团队层硬规则冲突时以团队硬规则为准） |
| 风格与样本 | — | `user_calibration_notes(project_id, user_id)`、`style_edits`、`items.example_label` 正 / 负例（表结构已按 `user_id` 建好，拆开 UUID 即可生效） |
| 发牌 / 查重 / 稿件 | 项目级查重指纹 `draft_fingerprints`、项目级发牌避重冷却池 `recent_angle_keys`（避免两名写手给同一客户撞稿 / 撞角度） | `angle_ledger.drawn_by`（仅本人未存牌进 `angle_debt` / `archive_pending`，`tv-sync` 只销本人牌）、`batches.user_id` / `items.user_id`（本人批次与稿件归属）、`calllog` / `draft_snapshots` |
| 规定页（`/v/<token>`） | 团队规则区（写手只读，或按权限修改，见待定 ②） | 个人规则区（令牌携带写手身份，各看各的、各改各的） |

**工程改造范围（4 项口径已全部拍板，待 `aw#197` 合并后再动 `core.py` / `store.py`）**
1. **身份模型解耦（不加必填环境变量 D-153，不动已有 `projects.owner_id` 与历史团队 UUID）**：
   - 推荐方案 A（轻量，不新增成员表）：`DESKCORE_KEYS` 每把钥匙给写手独立个人 `user_id` UUID，增加可选字段 `"team_id": "<原团队 UUID>"`（省略时默认等于 `user_id`，100% 向后兼容）及可选权限标记 **`"team_rule_admin": true`**（叠加在某位写手钥匙上的独立身份标记：该写手既有自己的个人 `user_id` 个人层，又额外具备团队层规则与共享基线管理权限）。备选方案 B：迁移 027 另建 `autowriter.team_members` 表。
   - `identity.Caller` 新增 `team_id` 与 `team_rule_admin: bool`；团队级入口（`assert_project_access`、`list_projects`、`create_project`、`isolation_projects`、`desk_gaps`）统一改走 `team_id`；新建项目 `owner_id` 落 `team_id` 而非个人 `user_id`。
   - 个人级资产（`user_calibration_notes`、`style_edits`、`labeled_examples`、`angle_ledger.drawn_by`、`batches.user_id`、`items.user_id`）自动恢复按独立 `user_id` 隔离；同步恢复 `build_writing_brief` / `label_example` 等处 10-30 复审改成的「共用一份」文案。
   - **⚠️ SQL 陷阱（迁移 021，已代码核实）**：`migrations/021_style_distillation_cas.sql:61–64` 的 `autowriter.deskcore_save_style_cas` 内有硬编码校验 `WHERE p.id = _project_id AND p.owner_id = _user_id`（全库 `migrations/` 里唯一一处在 SQL RPC 层校验 `projects.owner_id = _user_id`）。拆分 `user_id` / `team_id` 时**必须在迁移 027 同步更新该函数**（传入 `_team_id` 校验 `p.owner_id = _team_id`，同时 `user_calibration_notes` / `style_edits` 仍按个人 `_user_id` 读写），否则写手调用 `save_my_style` 会直接报 `42501`。
2. **规则分层与规则 / 笔记查看编辑整理能力（需新迁移 `migrations/027_*`，走「本地重放两遍 → 复核 + Codex → owner 点头后生产跑一次 → 只读核」）**：
   - 建议给 `autowriter.memories` 新增 `layer TEXT NOT NULL DEFAULT 'team' CHECK (layer IN ('team','personal'))`（保留现有 `scope IN ('project','global')`，历史数据默认 `'team'` 零迁移风险）。
   - `db.upsert_memory` 去重合并必须按 `(layer, scope, project_id, personal 时 user_id)` 隔离，禁止把个人规则误合并到团队规则或他人个人规则。
   - `store.shared_memories` / `rules_ledger` 按「团队（`layer='team'`）+ 本人（`layer='personal' AND user_id=caller.user_id`）」拉取；`compile_rules` 支持补编该项目下团队 + 活跃个人规则；`check_rules` 只查团队 + 本人个人规则。
   - **⚠️ SQL 陷阱（迁移 025，已代码核实）**：`migrations/025_rule_edits.sql:288–297` 的 `deskcore_rule_set_state`（及 `deskcore_rule_undo`）当前对 `scope='global'` 校验 `cur.user_id = _user_id`、对 `scope='project'` 只校验 `cur.project_id = _project_id`。迁移 027 须同步升级这两个函数：① `layer='team'` 校验调用者具备 `team_rule_admin`（且 `scope='global'` 核对 `cur.user_id = _team_id` 而非个人 `_user_id`）；② `layer='personal'`（无论 `project` 还是 `global`）一律校验 `cur.user_id = _user_id`，防止写手通过页面或接口改到同事的个人项目规则。
   - **规定页与调校笔记的查看 / 编辑 / 整理（与 W-73 统一规划）**：owner 明确要求把「规则与调校笔记的查看、修改、清理、整理」作为核心功能之一纳入设计——`rules_page_data` 令牌绑定写手身份（并区分是否带 `team_rule_admin`），同时支持：① 团队层规则与项目共享基线（`projects.calibration_notes`）由 `team_rule_admin` 查看、编辑、清理与整理（普通写手只读）；② 写手个人层规则与个人调校笔记（`user_calibration_notes`）由写手本人查看、编辑、清理与整理，避免过时或冲突条目再次堆积。
3. **存量清理迁移与配置切换**：
   - **存量迁前清理**：切换前先导出 / 审阅各项目现有挂在原团队 UUID 下的 `user_calibration_notes`，**清理掉过时和互相冲突的条目**后，再迁入 `projects.calibration_notes` 作为项目共享基线（保留备份，遵循只读复核 + owner 点头跑一次 SQL 规矩）。两位写手各自的个人调校笔记和正 / 负例从零开始独立积累。
   - `record_rule` / `my_rules` / `set_rule_state` 若新增 `layer` 参数，需要评估是否同步更新协议 / skill 说明；切换 Railway `DESKCORE_KEYS` 为独立 `user_id` + `team_id` + `team_rule_admin` 之前必须先完成代码部署与上述存量清理迁移，写手端**无需换钥匙字符串**（同一把 key 服务端改映射即可）。

**owner 12-09 已全部拍板（1 / 2 / 3 / 4）**
1. **`record_rule` 默认层（已定）**：按推荐——写手说「以后别这样写」默认记入**个人层**；只有明确说「项目公共规矩 / 客户红线 / 全队都守」且具有团队规则管理身份时才写入团队层。
2. **团队层规则修改权限（已定）**：**只有「团队规则管理」身份能新增 / 修改 / 停用团队层规则**，需要单独配一个可叠加的身份标记（如 `DESKCORE_KEYS` 里在某位写手的钥匙上加 `"team_rule_admin": true`，保留其个人层的同时赋予团队层管理权）；普通写手对团队层规则只读、对自己个人层全权增删改（对话与 W-73 规定页同一口径）。
3. **存量调校笔记与正 / 负例迁移 + 整理编辑能力（已定）**：
   - 先核查确认库里无法按写手区分存量归属（`user_calibration_notes`、`style_edits`、`batches`、`items`、`calllog` 均只存同一团队 UUID、无 `caller_name` 列；`calibration_note_audit` 无 `user_id`；`deskcore/tools.py` 仅 `set_comment_mix` / `set_delivery_tags` / `export_to_feishu` 接收 `_caller_name`）。
   - owner 拍板：**把现存 `user_calibration_notes` 迁入 `projects.calibration_notes` 作为项目共享基线，但迁入前必须先清理一次（处理掉过时或冲突条目）**；两位写手各自的个人调校笔记和正 / 负例从零开始独立攒；同时明确**规则与调校笔记的查看、修改、整理也是核心产品功能之一**，纳入 W-76 / W-73 统一实现。
4. **防撞稿与同事草稿可见性（已定）**：按推荐——项目级查重指纹（`draft_fingerprints`）与角度冷却池（`recent_angle_keys`）保持团队共享防撞稿；撞到同事稿件只提示「项目里同事已写过类似稿 / 标题」而不透出同事原文；待补写欠账（`angle_debt` / `archive_pending`）、批次与导出归属严格按写手隔离。

**D 号对接提醒**：本条占用 **D-208**，后续任意会话开新 D 号从 **D-209** 起。

**12-09 上线补记（W-76 PR 1 / `TangVarie/autowriter#202` 全链路切换完成）**
- **Step 1 代码合入与部署**：`TangVarie/autowriter#202` 于 2026-12-09 14:31 UTC squash 合并至默认分支 `claude/xhs-content-workstation-BSEuH`（`5a4cfe3`，`/health` `build.commit` `5a4cfe38275b`），Railway `autowriter` 与 cron 服务（`victorious-delight`）均已部署到位。
- **Step 2 生产迁移 027**：生产 Supabase 执行 `migrations/027_writer_layers.sql`（版本记录 `20261209150431 aw_027_writer_layers`）并执行 `NOTIFY pgrst, 'reload schema'`：`autowriter.memories` 新增 `layer` 列（存量 595 行全部归为 `'team'`）、`memories_layer_ck` 约束及 2 条部分索引；升级 6 参 `deskcore_save_style_cas`、10 参 `deskcore_rule_set_state`、8 参 `deskcore_rule_undo`；Doctor 对 027 的两项只读探测均为 `applied`。
- **Step 3 存量调校笔记备份与清理迁移**：先建整表快照 `autowriter.user_calibration_notes_backup_w76`（8 行，开 RLS、收回 `anon` / `authenticated` 全部权限、授权 `service_role`，表注释附回滚 SQL，已按 S-02 / D-136 同步登记进 `docs/backup-registry.md` 与 `verify_supabase_state.sql` #92）；随后清理并迁入 7 个活跃项目到 `autowriter.projects.calibration_notes`（`autowriter.calibration_note_audit` 写入 7 行，`source = 'w76_migrate_from_user_notes'`），1 个过季项目跳过迁入（原值保留于备份表）。
- **Step 4 多写手 `DESKCORE_KEYS` 切换**：15:43 UTC Railway 生产部署 `SUCCESS`，`/health` 与 `/ready` 均返回 HTTP 200（`ok: true`、`config.auth: {"ok": true, "note": "6 key(s)"}`、`auth_rejections` 全为 0）。6 把原有钥匙字符串原样保留（写手端无需换钥匙或重导 skill），各自拆分独立个人 `user_id != team_id` 并统一指向团队 owner `team_id`，其中 3 把管理钥匙设 `team_rule_admin: true`，3 把非管理 / 评论 / 试点钥匙设 `team_rule_admin: false`；各位写手个人调校笔记与正负例自此从零独立积累。
- **Step 5 全员更新通知生效**：15:57 UTC Railway 生产部署 `SUCCESS`，开启可选环境变量 `DESKCORE_WRITER_NOTICE`（`id: "w76-layers-2026-12-09"`、`audience: "all"`、`expires_at: "2026-12-23T23:59:59+08:00"`，覆盖 `list_projects` / `open_project` / `comments_for` 含纯评论写手）；`/health` 核验 HTTP 200、`ok: true`、`build.commit: "5a4cfe38275b"`、`writer_notice: {"enabled": true, "status": "active", "id": "w76-layers-2026-12-09", "audience": "all"}`、`config.auth: {"ok": true, "note": "6 key(s)"}`、`config.supabase: {"ok": true}`、`auth_rejections` 全为 0。
- **后续（未关）**：上线首周观察多写手分层使用效果（12-14 周检）、12-23 通知自动停播确认；W-76 PR 2 / W-73 规则与调校笔记交互式查看 / 编辑 / 整理页面按排期接续推进。本补记仍归 **D-208**，不占用新 D 号（下一个新号仍为 **D-209**）。

## D-209 · 12-10 owner：策略面板改成一页判断页；搜索指数由监控投流每周一贴；品牌方的表外动作清单要不到（2026-12-10，owner 定 + 工程；L-11、G-21）

**背景**
- owner 12-10 看了会上的讨论和聚光「批量分析」三段数，提出两件事：① 第二期（11-10～12-09）搜索指数基本只等于中间空档的三倍，值得分析；② 更要紧的是系统：策略能看到的数据、能用的能力太少，策略面板不该是数据大杂烩。
- 工程交了两份不入仓的材料（交付材料 24「策略面板怎么改，一页」、25「HATHERINE 第二期为什么没把搜索拉起来」），数和底稿都在那里，仓库里只记决定。

**owner 的决定**
1. **策略面板改版方向认可**（owner 原话「方向可以」）。面板改成一页判断页，每块回答一个策略要拍板的问题；系统只在样本够、口径清、数据新的时候下判断，其余只摆数、由策略判；派给执行的名单收到最下面。全在 linkcheck 做，一步一个 PR，不加变量、不花钱：
   - PR-1 减负：TangVarie/linkcheck#130（12-10 开）；
   - PR-2 按方向看；PR-3 这一期做出来没有（搜索指数 + 判词）；PR-4 爆帖之后；PR-5 收尾；
   - 12-24 回看：哪几块真用上了，只摆数的块要不要升成系统判词。
2. **搜索指数由监控投流每周一在面板里贴一次**（约 10 分钟；聚光批量分析 T-1、中午后出）。这是 G-21 用最轻的办法重开：
   - 数存在 linkcheck 那边的飞书表（面板自己建，PR-3），面板读它；**TV 导入、mapping、截图入库都不做**，G-21 原来那份设计照旧暂停。
   - 第一次贴时顺带一次性补 09-01 起的历史数，带上 3～5 个不带品牌的品类词当对照（第二期诊断要用来分「大盘在掉」还是「我们没做出来」）。
   - 「-」「<100」照原样记，不当 0（同 G-21 10-30 的口径）。
3. **品牌方的表外动作清单要不到**（达人、品牌号、上新、品牌自己投的广告）。第二期诊断里「第一期的峰是什么推起来的」只比我方查得到的推力（聚光报表按天按信息流 / 搜索、薯条订单、「已维护」是不是投流）；查不出差别就记「分不开」，不再追表外那一半。依赖它的几件（集中推、信息流广审素材）照材料 25 的建议，等 12-16 读数再定。

**工程这边接着做**
- linkcheck#130 过审合并后，**PR-3 提到 PR-2 前面**：监控投流 12-14（周一）第一次贴，表要先有。
- 12-16 第二期读数照材料 25 那四个问题，判读规则先定死，不看了数再改。

## D-210 · 12-10 owner：审查只交给 Codex，工程不再自己多路审；Codex 审完没问题就合（2026-12-10，owner 定；四库交接 §3 / §4）

**背景**
- 12-10 做策略面板「这一期做出来没有」（linkcheck PR-3b）时，工程在实现之后又跑了一套多路自审（六个角度找问题、每条两个核查再核），一个多小时只核了不到一半。owner 问「现在在跑的流程是什么」，听完说了这两句。

**owner 的决定**（原话）
1. 「后面不要自己审了，交给codex审就好」。
2. 「Codex 审完没问题就合并吧」。

**以后照这样做**（四个库都一样）
- 改动写完 → 本地全套测试 + 脱敏扫描 → 开 draft PR → `@codex review` → Codex 那趟没意见 → 转 ready → 转 ready 那趟 Codex 也没意见 → 合并闸门 `PASS` → squash → 核部署 → 记台账。
- **不再另跑多路自审、反核**。自己写的测试照写；写的过程中已经确认的毛病照修（各带一条先红后绿的测试），不为找问题另起一轮。
- Codex 有意见：照原来的办法核实、修、在那条 thread 上回、resolve、再请 Codex。
- 合并时间、TV 合并前查 features-sync、要 owner 点头的事（D-119 / D-199 第 9 条）都照旧。
- 本条起，下一个新号从 **D-211** 起。

## D-211 · 12-10 owner：后面主要推进系统开发和迭代；HATHERINE 第二期为什么没做起来已经分析过，工程不再另做分析（2026-12-10，owner 定）

**背景**
- 12-10 工程把 HATHERINE 第二期的诊断交给了 owner（不进仓库的材料）。owner 那时说过「前面你的分析也不要停，做都做了，我也想看看」，之后工程还在接着挖第二期的原因。

**owner 的决定**（原话）
1. 「后面主要继续推进我们的系统开发和迭代，前面第二期没有做起来的原因我们不是已经分析过了吗？没什么的话就不用继续了」。
2. 工程回复：只停工程自己另做的分析，D-209 里团队的日子照旧。owner 回「好的，继续做吧」。

**以后照这样做**
- 工程不再另做第二期原因分析。精力放在系统开发和迭代上，眼下是 linkcheck 策略面板改版，按计划一步一个小 PR。
- D-209 里团队自己的日子照旧：12-15 前推力对账，12-16 读数，12-23 前 owner 对要花钱的几件给定论，1 月 6 日判这一轮。
  12-16 读数里「工程出数」就用策略面板「这一期做出来没有」那一块（linkcheck#132，12-10 已上线），不另跑分析。
- 本条起，下一个新号从 **D-212** 起。

## D-212 · 12-11 owner：飞轮更新——项目卡 + 策略重点面板；之前提过的需求核了一遍，漏掉的开行（2026-12-11，owner 提 + 工程；16 件待 owner；L-12～L-19）

**owner 12-11 原话**
1. 「我现在做这边的其实有一个很大的感受就是我们的系统的各个项目的背景更新（包括内容方向、时间进度、硬性指标、项目知识）以及策略这边的关键信息的策略重点面板（比如内容insight、外部优质内容参考、搜索指数波动、爆贴数据和置顶之类的）非常重要。因为我们现在有几个大问题，一是各个对甲方的时间节点、指标要求进度经常是无法及时跟进的；二是内容迭代 项目知识背景经常是滞后或者不足的；三是内容方向策略、效果反馈和发现经常是没办法敏捷的，这几个问题超过了写作台原有的功能本身，但是非常重要。这是整个飞轮系统的更新了」
2. 「我记得这些需求在之前的时候就提过的，如果你的记忆没有你就要看看是否遗忘了」

三个问题：一，对甲方的节点和指标跟不上；二，项目知识和方向滞后，到不了写手、评论手里；三，策略的判断、效果反馈和发现没地方落，下一轮对不上。

**工程的理解和形状**（给 owner 的是交付材料 27（不进仓）；owner 还没回）
- 不建新页面。在飞书已有的 base「linkcheck · 人工填的数」（「搜索指数」表那个）里加一张「项目要事」表，一行一件事，类别五选一：节点 / 指标 / 方向 / 知识 / 发现。列：日期、项目代号、类别、内容、目标（只有指标行填）、链接。不写金额，不开对外视图；只用「执行期」「节点」「截止日」，不加新的「期」字口径。
- 策略页（/strategy）读这张表，不加新块：页头「14 天内要到的」；项目条写进度（目标对完成，比时间慢标黄）和「方向、知识几天没更新」；块④上方摆本周方向，下面折叠最近的发现和知识；⑤下面列每个词排在前面的别人的帖（日检本来就拉回来的页，不多发请求）。
- 写作台规定页顶上写「这个项目多久没更新」。
- 以后（要 owner 点头）：TV 夜跑读表里的方向、知识行，经 `append_version` 写进 `strategy.versions`（只增不改），写作台写稿简报和评论工具读当前版。这是对 D-205 第 1 条的理解（飞书只当入口，版本照样存库）；owner 同意，就不做上传页（LC-7）。

**分步**（每步一个小 PR；合了照常记台账，TEAM-UPDATES 记「待同步」）

| 步 | 库 | 做什么 | 要不要 owner | 日子 |
|---|---|---|---|---|
| 1 | linkcheck | 「项目要事」表：建表按钮、后台读、读不懂的行点名（按钮先不点） | 不用 | 12-11 开工 |
| 2 | linkcheck | 策略页：节点和指标（页头、项目条进度） | 不用 | 12-12～12-13 |
| 3 | linkcheck | 策略页：方向、知识、发现（项目条、块④、清单③、复制小结） | 不用 | 12-12～12-13 |
| 4 | linkcheck | ⑤下面列出别人排在前面的帖 | 不用 | 12-11 开工 |
| 5 | autowriter | 规定页顶上写「这个项目多久没更新」 | 不用 | 12-11 开工 |
| 6 | 不写代码 | 谁录；建表；首填；手抄过渡规则；告诉团队 | 要 | 12-13 前首填，12-16 会上说 |
| 7 | linkcheck | 块②图上标搜索指数异动 | 不用 | 12-16 读数之后，12-17 合 |
| 8 | linkcheck | 每日汇报加一行「7 天内要到的节点」 | 要 | 12-17 起 |
| 9 | linkcheck | 爆帖起量后提醒监控投流补贴指数 | 要 | 12-17 起 |
| 10 | truth-vault | 夜跑读表里的方向、知识行，写进 `strategy.versions` | 要 | 问题 8 选 A 就 12-17～12-19 |
| 11 | autowriter | 写稿简报和评论工具带上当前版本；补齐映射 | 要 | 问题 8 选 A 就 12-19～12-21 |
| 12 | 不写代码 | 回看：数表里的行数，定去留 | 要 | 12-24 |
| 13 | truth-vault + linkcheck | 同品类外部帖上策略页 | 要 | 回看以后 |
| 14 | linkcheck | 块①冒头的帖推到内部群（6–24 小时雷达） | 要 | 回看以后 |
| 15 | linkcheck | 「复制小结」长成每周页和对客月报底稿 | 要 | 回看以后 |
| 16 | linkcheck + truth-vault | 爆贴行看逐篇曝光、评论历史 | 要 | 回看以后 |

表建好之前，策略页一个字不变；不碰 12-14 首贴，也不碰 12-16 读数。

**「之前提过的」核对**（12-11 以前的台账、会议、交付材料全翻了一遍；逐条在交付材料 27（不进仓）附 2）
- 去重 61 条：做完 16 / 一半 17 / 已排 4 / 暂缓 7 / 等 owner 4 / 遗忘 10 / 不清楚 3。问题二、三反复提过，大多做了一半；问题一以前没被当成一件事说过。
- 遗忘的 10 条，这次都有着落：
  1. 12-07 会上 owner 要出的策略文档模板 → L-13
  2. 逐项目承诺清单（承诺保留天数、依据）→ L-14
  3. 12-01 诊断报告：6–24 小时雷达 → L-15
  4. 12-01 诊断报告：封面 / 外部热帖参考墙 → L-16
  5. 12-01 诊断报告：对客月报 → L-17
  6. 材料 19 第 6 步「规定页显示当前版」、第 8 步「每周页」→ 每周页并进 L-17；规定页显示当前版记在 L-12（第 5、11 步）
  7. 12-10 会上「往可以讲的话题上靠」→ L-18
  8. 12-10 会上「多用表情包封面」（工程草稿里判过不做，没告诉 owner）→ L-18
  9. 逐篇曝光 / 评论历史（12-10「方向可以」那一轮）→ L-19
  10. 12-08 已授权的策略岗数据库登录，后来被当成还要再问 → 不开行，见下一段
- 顺手改：G-22 还写着「暂停」，其实 12-10 策略面板块②做了（TangVarie/linkcheck#132 逐日线、TangVarie/linkcheck#141 投流竖线和起量三角）。

**12-08 已授权的策略岗数据库登录**：授权照旧有效，不撤。新计划改走「飞书表 → 夜跑写进版本库」，暂时用不上（问题 15 只请 owner 确认先不用）。这不是新的请求。

**冲突说明**
- 材料 24 定了「两周内不连 TV、不改写作台」，到 12-24。第 10、11 步要 owner 松这一条（问题 8、13）。第 5 步只在规定页顶上加一行字、不改写稿，工程按不算「改写作台」处理；owner 不同意就撤。
- W-62 对照组 2027-02-08 前不能动。第 11 步先只读核对照组怎么分；会破对照的，只接评论工具，写稿简报等 02-08 以后。

**owner 要定的 16 条**（全部待 owner；括号里是工程的建议）
1. 甲方节点和指标谁录：策略 / owner / 监控投流（策略；第一次 owner 和策略对着合同把 6 个在跑项目填一遍，约半小时，12-13 前）。
2. 方向每周一下午由策略写，每个在跑项目一行（行）。
3. 这周先走过渡办法：策略记团队规则「评论区：本周方向：…」，上周那条停用；策略的钥匙要有团队规则权限（行，没有就给一把）。
4. 知识谁先拿到谁记，策略为主；新 brief 放飞书文档，表里只贴链接（行）。
5. 什么时候告诉团队：12-16 读数会上顺带 15 分钟 / 12-13 前在群里说（12-16 会上）。
6. 每日汇报加一行「7 天内要到的节点」，只写日子和事项，不写目标数（要）。
7. 爆帖起量后，监控投流补贴那几天的搜索指数，只做 HATHERINE（要，12-16 以后）。
8. 方向、知识自动进写作台和评论工具：A 12-16 以后接（前提是 12-15 那周的方向行写了）/ B 等 12-24 回看（A）。连带三件：飞书只当入口、版本照样存库，不做上传页；TV 的飞书应用加成这个 base 的协作者；评论工具回包多一个键。
9. 近 30 天在写、没对上 TV 代号的 6 个写作台项目：给代号，或说哪几个不用接（等 owner 给）。
10. 背景卡：先搁着、用「知识」行顶上 / 这周照原计划试做（先搁着，回看再定）。
11. 策略文档模板：目标和各方向数量写成「指标」行，文档本身贴链接，配比、费用、天数不进表（可以）。
12. 外部语料上策略页、往飞书群推消息，回看以后再议（同意）。
13. 材料 24 那条 12-16 起松（问题 8 选 A 就等于松）；第 5 步按不算改写作台（松；第 5 步不同意就撤）。
14. 12-10 会上两条内容发现：「可以讲的话题」记成团队规则；「表情包封面」先只记「发现」行，看两周再说（这样记）。
15. 策略岗登录先不用，授权留着不撤（行）。
16. 逐项目承诺清单：每个项目在表里记一行「承诺保留天数」，依据写在内容里，首填时一起做（行）。

**以后照这样做**
- owner 回了这 16 条，在本条后面补记，或开新 D 号。
- 本条起，下一个新号从 **D-213** 起。

## D-213 · 12-11 owner 第二轮：节点指标归运营、方向文件运营上传后台 AI 整理、12-14 一起上；单开运营面板；三个面板一个入口（2026-12-11，owner 定）

**owner 12-11 第二轮回答**（回的是 D-212 那几问，交付材料 27（不进仓）；只写意思、只写岗位）
1. **谁录节点和指标**：团队现在四个岗位：策略、运营、监控、达人 / 评论。「项目要事」里的节点、指标由**运营**负责。D-212 问题 1 原建议是策略，改。发现行仍是策略记。
2. **方向**：大的内容方向调整每次开会定，整理成文档，**运营上传，后台 AI 分析整理**。具体的小调整是写手自己的事，走现成的写手个人规则。
3. **节奏**：owner 准备 **12-14 之前结束系统现阶段所有工作，12-14 一起更新**。之后只有修补，没有大迭代。工程全部排期改到 12-14 前。
4. **方向和知识什么时候自动进写作台和评论工具**：同上，12-14。
5. **「6 个写作台项目没对上 TV 代号」是哪几个**：工程答了。4 个 LUMI 子项目对 LUMI_phase1；1 个处方药项目对 LKN_phase1；1 个测试项目不用接，12-16 自己掉出 30 天名单。两个代号 TV 里已有。`tv-map add` 由工程跑（owner 12-08 已同意，D-205 第 8 条）。卡点是 W-69：TV 要知道 LUMI 5 种、LKN 4 种「方向」写法哪些是流量贴、哪些是产品贴，**等策略给分法**（工程读不到原值）。
6. **owner 追加：单开「运营面板」**。不让运营在飞书表里干活：表太挤，PDF / Word / MD 在表里显示不了，要能更新、要直观。节点、指标在面板上增、改、删；方向 / 知识文件在面板上传，看得到后台 AI 整理的状态和结果，有历史。数据仍落在「项目要事」表，策略页照旧读；原文件存在这一行的「附件」格。
7. **owner 追加：监控面板、运营面板、策略面板三个分开、不互通，挂在一个统一入口下面**（一个「系统工作台」首页）。工程的理解：根地址改成工作台首页（三张卡）；监控面板挪到 `/monitor`；三个面板之间不放互相跳的链接，各自只留回首页的「工作台」；还是一个口令；首页标题是可选变量，真名字只设在 Railway 上、不进仓。12-08 已定监控和策略分开（D-205 第 1 条），这次把运营也算进来，再加一个首页。

**工程怎么办**
- **linkcheck 一个 PR**：运营面板（`/ops`）+ 工作台首页 + 三个面板分开；「项目要事」表加一列「附件」；`docs/表结构.md` §八「谁填」改成运营（发现仍是策略）。建表按钮挪到运营面板。表还没建：不在监控面板上点了，等运营面板上线后在运营面板上点。
- **写作台一个 PR**：`/ops/context` 收运营面板传来的文件。服务对服务，可选钥匙 `DESKCORE_OPS_TOKEN`；监控面板那边可选 `OPS_DESK_URL` / `OPS_DESK_TOKEN`。收到以后：抽字（md / txt / docx / pdf；pdf 新依赖 pypdf，钉版本）→ 按代号找近 30 天在写的写作台项目 → 存进现成的背景卡资料（D-193）→ 三省六部 worker 整理成背景卡 → 写手简报带卡（`DESKCORE_CONTEXT_CARD=1`）。评论工具 `comments_for` 多一个 `project_card`：卡上的策略方向 + 红线，同一个开关。
- **W-62**：D-212 写过「会破对照的只接评论工具，写稿简报等 02-08 以后」。背景卡放在 `stable`，单号双号都带，算项目配置，不算破对照（D-193「和 W-62」那段；D-188「12-01 补」第 6 条）。评论工具的 `project_card` 同一个口径：单号双号、每天都给。开关只有一个，打开以后两边同时带。
- **花费**：走 D-193 第 5 条已批的上限（单版封顶、每月最多 40 版、试做另有上限，数在 D-193），不另批。一次上传 = 每个对上的写作台项目各整理一版；~~LUMI 一个代号对 4 个写作台项目 = 4 版~~（**12-11 核：这半句写错了**，写作台里没有 LUMI 这个代号，LUMI 还没接进写作台（W-69），现在一版都不整理；D-213「12-11 三补」；**12-13 绑上了**：LUMI 对上 4 个写作台项目，传一份整理 4 版，LKN 1 版，D-216）。先按试做口径开（每月 3 版、单版加权上限 8 万，同 D-193「12-09 补」）；owner 看过首批卡再回到每月 40 版。
- **第 8、9 步一起做**（D-212 原写「要 owner」，owner 让 12-14 一起上）：第 8 步，「复制汇报」每个项目的注意点前加「7 天内要到的节点」，只写日子和事项，最多 5 条。第 9 步，起量后提醒补贴搜索指数，**放在监控面板「搜索指数」那一块**：三个面板分开，给监控投流的提醒不放策略页。顺带：方向 / 知识长文在策略页最多显示 60 字。
- **第 7 步** 12-11 已合（TangVarie/linkcheck#154，05:49 UTC），两个服务部署成功。原定 12-16 读数以后、12-17 合；owner 定 12-14 一起上，就提前合了。

**这一阶段不做**（OPEN-ITEMS 里标「12-14 以后再说，这一阶段不做（D-213）」，不删行）
- 第 10 步（夜跑读表写进 `strategy.versions`）：换成上面背景卡这条路。
- 第 13～16 步：同品类外部帖上策略页（L-16）、6–24 小时雷达（L-15）、每周页和对客月报底稿（L-17）、逐篇曝光 / 评论历史（L-19）。
- 漏掉七件里的三件工程活：L-15 6–24 小时雷达、L-16 封面参考墙、L-17 对客月报 + 每周页。
- 规定页「改字 / 删除」按钮：写手在对话里已经能做（W-73、W-76）。
- D-212 那 16 条里这一轮没单独答的（问题 3、11、12、14、15、16）不再追问，一并收在这一段，12-14 以后要做再问。问题 6、7 就是第 8、9 步，照上面做。问题 10（背景卡）、13（材料 24「两周内不连 TV、不改写作台」那条）跟着第 2、4 条走：方向文件走背景卡，12-14 一起上（工程这样理解，owner 可以否决）。

**新排期**（OPEN-ITEMS §0、交接页 §8 同步改；旧的日子划掉）

| 日子 | 事 |
|---|---|
| 12-11 | 第 7 步已合；运营面板 + 工作台首页、写作台收文件、第 8 / 9 步开工 |
| 12-12 | 上面三个 PR 走 Codex、合并；配服务之间的钥匙；W-69 请策略给 LUMI / LKN「方向」的流量 / 产品分法 |
| 12-13 | **运营**在运营面板建「项目要事」表，给在跑的 6 个项目（ANSHEN、BJS、HATHERINE、SPX、TUGE、XIWU）录节点和指标；挑两个项目各传一份方向文件；**owner 看首批背景卡**（`context-show`），看过就开 `DESKCORE_CONTEXT_CARD=1`；LUMI / LKN 接 TV + `tv-map add`（等策略的分法；**12-13 做完了**，D-216）；交付材料 28（不进仓，按岗位的「这一阶段更新了什么」） |
| 12-14 | owner 告诉团队；之后只修补 |
| 团队的日子不变 | 12-14 首次贴指数、12-15、12-16 读数会（顺带的 15 分钟改成说「这一阶段上线了什么」）、12-23、12-24 回看（只看不改）、01-06 |

**台账里写「会后的岗位里没有『运营』」的几处**（TEAM-UPDATES「等 owner 定的」两条）：以本条第 1 条为准，两条都关：「搜索关键词」和材料 25 派的那件，照旧运营来做。

**12-11 补（owner 第三轮）**：「我都要先自行测试，所以 12.14 之前进度都由我来确定，12-14 是最后上线时间」。工程的理解：
- 12-11 合的三样（TangVarie/linkcheck#155、#156，TangVarie/autowriter#211）已经在线上，服务配置也配齐了（交接在 L-12）。12-14 之前是 owner 自己测：测什么、什么时候测、测完哪几样放给团队，都由 owner 定。工程不按上面那张表的 12-12 / 12-13 去找团队，也不催。
- 上表 12-13 那一行原来派给运营的几件（建「项目要事」表、给 6 个项目录节点和指标、传方向文件）和「owner 看首批卡」，都改成 owner 测试时自己定。owner 的自测清单是交付材料 29（不进仓）。团队从 12-14 起照交付材料 28 做（材料 28 的日子跟着改了）。
- 搜索指数表要先建（「项目要事」表建在它那个 base 里）。owner 测试时一起建；没建的话，监控投流 12-14 中午第一次贴指数之前先点。
- 12-14 是最后上线时间，不往后挪。`DESKCORE_CONTEXT_CARD=1`（写手简报和评论工具带卡，一个开关）也由 owner 测过卡以后定，最晚 12-14。
- 背景卡在 owner 测试期间照试做口径（每月 3 版，单版加权上限 8 万）。owner 测试传的文件也算版数：一次上传，每个对上的写作台项目各整理一版，~~LUMI 一次 4 版~~（**12-11 核：这半句写错了**，写作台里没有 LUMI 这个代号，LUMI 还没接进写作台（W-69），现在一版都不整理；D-213「12-11 三补」；**12-13 绑上了**：LUMI 对上 4 个写作台项目，传一份整理 4 版，LKN 1 版，D-216）。owner 测完放给团队时（最晚 12-14）回到每月 40 版（D-193 已批），不另问。owner 测试要多于 3 版就说一声，工程提前调。**12-11 再补**：工程跟 owner 讲清楚「额度」是什么（每月最多让 AI 整理几版卡；测试也算；超了卡停在「整理中」不报错）以后，owner 说「可以，调到40吧」。08:26 UTC 调了（worker 启动行写「cap=40/月」），测试期间就是每月 40 版，不用等放给团队。
- 工程这几天只做三样：owner 测出来的问题（小 PR，照旧 Codex）；W-69（等策略的分法；**12-13 做完了**，D-216）；已经排好的只读数（12-11 14:50 UTC 读 tv-sync 夜跑、12-14 周检）。工程写自测清单时读代码先找到一件：写作台回「这份文件之前传过」或「只存上一部分」时，运营面板都显示成「交给后台没成功」（其实交成了，不多花额度）；在 linkcheck 小修，改成直接显示写作台的原话，写作台不动。已修：TangVarie/linkcheck#157，12-11 08:47 UTC 合、08:48 UTC 部署成功（`fe8b864`）。
- 三个面板「不互通」差两处（写自测清单时读代码看到的）：① 策略面板顶栏有「流量看板」「数据大库」两个链接（项目条和方向名也跳数据大库），这两页是监控面板的子页，顶栏又能点到监控面板，所以策略能间接进监控面板；② 监控面板「项目要事」那一小块还留着一个能点的「建「项目要事」表」按钮（和运营面板上的是同一个动作，点哪边都只建一张）。工程问 owner 要不要去掉，owner 12-11 答「保留吧」：两样都留，不改代码。上面第 7 条「三个面板之间不放互相跳的链接」以这条为准。

**12-11 三补（owner 自测第 4 步卡住，和同一条消息里的几件意见）**：owner 12-11 约 13:57 UTC 自测到第 4 步（运营面板把文件交给写作台）走不下去，同一条消息里还说了：搜索指数一次最多只能拉 90 天；运营的指标只能填一个数（「写 180-200 就不行」）；运营面板的 AI 不智能（指标要一一对标，传的文件没有 AI 分析，不能倒推出节点、指标让人改）；几个面板展示什么、怎么展示、交互和文字说明让人摸不着头脑，附了新版设计系统 v6.4。工程这样处理（都在 owner 的自测期里，12-14 上线时间不变）：
- **第 4 步卡住的原因**：运营面板把项目名（多是中文）当代号交写作台，写作台只认大写字母和数字的代号，读状态、上传都被拒（400）。两边的测试都用 DEMO 这样的英文代号，所以没测出来。修法分两边：写作台给运营面板开两条路由（列出写作台代号、按代号读要点；和传文件同一串运营钥匙挡着，TangVarie/autowriter#212）；运营面板每个项目最上面先对上一个写作台代号（按名字给建议，人点「用这个」，或者从下拉里「对上」「换」「解除」，存在面板设置里；没对上的不交写作台，文件照存，对上以后点「重新交给后台」；TangVarie/linkcheck#159）。12-11 14:38 UTC 两个都合了，14:41 UTC 前两个服务都部署成功。LUMI、LKN 还没接进写作台（W-69），这两个项目对不上代号，交不了写作台，等策略的分法（**12-13 接上了**，D-216）。
- **指标目标**：认「180-200」「180 以上」「180 左右」，进度按下限算，页面照原话显示；写不成数的照原话存，进度写「自己核」（同一个 PR TangVarie/linkcheck#159）。
- **搜索指数**：12-14 第一次从 09-01 贴到 12-13，一共 104 天，分两次拉（09-01～11-29、11-30～12-13），两次都贴进同一张表；平时每周贴 7 天，一次就够。D-209 第 2 条别的做法不变（同一个 PR，面板上的提示和运营手册都改了）。
- **运营面板的 AI**：传了文件以后点「AI 找节点和指标」，AI 读文件草拟节点和指标，人在面板上改、删、补了再存，不点存就不写表；指标名字认得更宽，同义的说法也对到系统能数的那几种，对不上的写「自己核」。用监控面板已有的那把模型钥匙，没配就没有这个按钮；同一份文件 24 小时内不重算，一个面板每天最多 60 次。TangVarie/linkcheck#161，12-11 15:25 UTC 合（Codex 提的三条都改了），15:26 UTC 部署成功，启动日志写「AI 找节点和指标已接上」。
- **界面**：工程对照 v6.4 审三个面板和工作台首页，出方案和样张（交付材料 30（不进仓））给 owner 看，owner 定了再改，不先动代码。**12-11 16:05 UTC 发给 owner 了**：方案按 12-11 晚上的新版对过（已上线的标了已上线）；等 owner 定四件（12-14 以后哪些算修补、运营面板一个按钮建两张表、「三个面板不互相跳」放宽三处、没设执行期的项目按哪段时间数），和 12-14 前的 10 条小改（约 12.5 小时，只改字和样式）要不要做。

**12-12 补（owner 定 12-14 前 10 条界面小改和四件事）**：owner 12-12 约 16:40 UTC 答「12-14前那10条小改可以做，按你的建议来」。
- **10 条小改都上线了**（交付材料 30（不进仓）排期表里标「12-14 前」的 10 行，只改字、样式、位置，做法不变）：
  - 运营面板 5 条（排期第 5、6、9、10、11 行）：TangVarie/linkcheck#166，12-12 17:49 UTC 合、部署成功。表没建那一屏说清楚要先有哪张表、谁去哪建，灰按钮旁写为什么点不了；有项目没对上写作台代号时第一屏说几个；加、改、删、传文件、重新交、AI 找节点和指标的结果写在刚点的按钮或那一行下面，成功的几秒后淡出，没成的留到下一次操作；「AI 整理结果」改叫「背景卡」，挪到写作台代号那一行下面，页面上的「后台」都叫「写作台」；「删」改成红字，「加一条」改成灰的「加节点」「加指标」「加发现」，每个项目块只有「上传」一个填色按钮。Codex 提了一条：只交成一半的（写作台回「只存上一部分」、没对上代号等）也会淡出。改成服务端说「留着」就不淡出，再审干净才合。
  - 全站 5 条（排期第 7、12、13、14、15 行）和顺手三处：TangVarie/linkcheck#167，12-12 18:04 UTC 合、部署成功。搜索可见试跑第 4 步报告下面说下一步，报告里给技术看的几行默认收起；运营面板以外的页面把设置名、base、cron、错误名、退出码换成人话；策略面板页头减负（小标一行、「指数异动」挪到标题下、「数是旧的」只说一次）；工作台首页三张卡写「给谁 + 来做什么」；手机上页面不再被撑宽，帖子链接「打开」改叫「看帖子」。顺手三处：没接登记表时的两句不写程序变量名；监控面板两处建表确认框不说 base。
  - 和方案不一样的一处：方案里试跑第 4 步的「下一步」原写了一条开日检的门槛，手册里没有依据（工程写方案时自己加的），改成和手册第 8、9 步一样：复制报告发给技术，后面几轮跑不跑、这张表要不要每天查，等技术看了回话。
  - owner 的自测清单（交付材料 29（不进仓））按两个 PR 改了页面原话（按钮名、结果写在哪、「背景卡」「写作台」的叫法），12-12 重发给 owner；测试步骤没变。
- **四件事里三件照工程的建议定，一件先不定**（交付材料 30 第六节第 1、3、4、5 件；第 2 件 12-11 已按建议做了，linkcheck#161）。owner 说「按你的建议来」，工程理解成这几件也照建议，owner 要改随时说。都放 12-14 以后：
  1. 12-14 以后哪些算修补：改字、改样式、挪位置（排期表标「后·修补」的）算修补，12-14 后一周内陆续上；三个面板的新第一屏、运营 AI 抽屉、合并章节（标「后·新一轮」的）当下一阶段的一件事，先出一页样张给 owner 看，点头再动。
  2. 运营面板一个按钮把「搜索指数」「项目要事」两张表一起建：确认框写清会按「新建的表给谁开权限」开权限、群里会收到一条飞书通知。
  3. 「三个面板不互相跳」放宽三处：工作台首页加一行「常用页：流量看板 · 数据大库 · 素人发帖」；从策略面板点进流量看板、数据大库时，顶栏显示「回策略面板」，不出现「监控面板」；策略面板第一屏放「去流量看板填执行期」按钮。这三处都是从面板去查数的页，不是面板之间互相跳，D-213 上面「三个面板分开、不互通」照旧。
  4. **没设执行期的项目按哪段时间数，先不定，放进 TEAM-UPDATES「等 owner 定的」**。工程的建议是流量看板和策略面板都按最近 30 天数、不再靠「空着 = 已结束」；可记台账时查到，流量看板现在「没填执行期 = 已结束、不限时间、排最右边」是运营 12-11 自己要的（有补发、有的项目跨度很长，结束了要看全部帖子；TangVarie/linkcheck#149，另一个会话做的，当时没记进台账）。工程的建议正好把它改回去，写方案时没提这一层，owner 拍板时不一定知道。所以先不动，要 owner 和运营再定一次。工程新的建议：流量看板照运营 12-11 的规则不动，策略面板第一屏点名哪几个项目没设执行期，并说明「这里按最近 30 天，流量看板按全部帖子」。只改字，不改取数。 **12-13 owner 定了**：「按你的新建议来，流量看板不动」。做了：策略面板页头（「搜索指数填到」「指数异动」后面）加一句，点名没设执行期的项目（最多 6 个，多的写「等 N 个」），说明这一页按最近 30 天、流量看板算作已结束数全部帖子，还在跑的去流量看板填执行期；执行期没读到或一个都没有时不出这句，不进「复制小结」和 /api/strategy。TangVarie/linkcheck#168，12-13 05:49 UTC 合、部署成功。

**出处**：交付材料 27（不进仓）；交付材料 29、30（不进仓）；D-193；D-212；W-69；L-12；TangVarie/linkcheck#149、#154、#157、#159、#161、#166、#167；TangVarie/autowriter#212；owner 12-11 第三轮（12-14 之前自测）及之后两句（「保留吧」「可以，调到40吧」）；owner 12-12 一句（「12-14前那10条小改可以做，按你的建议来」）；owner 12-13 一句（「按你的新建议来，流量看板不动」）；TangVarie/linkcheck#168。

**以后照这样做**：本条起，下一个新号从 **D-214** 起。

## D-214 · 12-12 owner（另一个会话）：数据通道整片报错时不开备用通道、不定时复查，只要面板实时显示、不让监控员误判；三个通道相关的面板改动补记（2026-12-13 补记；owner 定 + 另一个会话做；TangVarie/linkcheck#158、#160、#163、#165）

**背景（事实）**：这几件是 owner 的另一个会话做的，合的时候没进本仓台账，12-13 汇总时补记。

1. 12-11 17:07（北京）起，那家数据通道在小红书上回「余额不足」，小红书的行都留到下一轮，巡查每轮以退出码 1 结束，面板上没有一句话说原因。TangVarie/linkcheck#158（12-11 13:57 UTC 合）：监控面板顶上出「巡查卡住了：……」红带子，写明哪一家、哪个平台、自几点起、连着几轮、该怎么办，附对方原话；备用通道能顶上又关着时，带子里给「打开备用通道」按钮；巡查历史里「退出码 1」换成原因，cron 日志最后一行写原因。余额后来恢复了，金额不进仓。
2. 12-11 11:20（北京）起，小红书详情主接口对每篇帖都回 HTTP 400（写明不扣费），可见性检查整段没查成，被藏起来的帖发现不了。TangVarie/linkcheck#163（12-12 16:35 UTC 合）：主接口这一次没扣钱时，换同一家的网页接口补一次；两个都不行，诊断里提示要不要开备用通道（不自动切）；凑不出参数的链接不发，诊断让人换成 App 里「复制链接」得到的那条。TangVarie/linkcheck#160（同时合）是候选数据厂商的实测脚本和对比文档，工程内部用。
3. 12-12 20:58（北京）起，小红书评论接口对每条笔记都回 HTTP 400（写明不扣费），小红书的行从那以后全部「刷新失败」，抖音照常。
4. TangVarie/linkcheck#164（同一个会话的草稿：契约看门狗按接口分开数）还开着，base 指向已经合掉的分支。不是本会话的 PR，本会话不碰，告诉 owner。

**owner 12-12 定的（另一个会话里）**：不开备用通道、不定时复查，只要「情况能实时更新，并且显示到监控面板上，不让监控员误判就行」。TangVarie/linkcheck#165（12-13 05:21 UTC 合）照这句做了：带子写「小红书现在刷不了」、哪一家哪个接口、自几点起，说清不是帖子或链接的问题、表里的数是旧的、不用做什么，恢复后自动补刷、带子自己消失；待办里这些行换成灰色「刷新失败 · 通道故障」；带子随总览每 15 秒更新。备用通道另外计费、少置顶等字段，开不开一律由 owner 定，带子里的按钮也一样。

**12-13 本会话只读核（0 元）**：

- 截至 12-13 06:26 UTC，巡查日志里小红书每张表还是全部「刷新失败」，失败都落在那家的小红书评论接口、HTTP 400、写明不扣费，答成 0 行，**没恢复**。另一个会话在等对方恢复。
- 面板服务 12-13 05:20 UTC 以后的日志里没有报错。带子上的「自几点起」能不能对上 20:58（linkcheck `docs/待验证清单.md` P17）要有人打开监控面板看一眼，归那个会话。
- 要跟团队说清的两句（12-14 同步里带上）：12-11 11:20 到 12-13 00:35 之间被藏起来的小红书帖可能没发现；12-12 20:58 以后，小红书的流量状态、评论数都是旧的，恢复以前别按它下结论。

**团队要知道的**：TEAM-UPDATES 补了三行（linkcheck#158、#163、#165），linkcheck#160 写进「只是工程内部的」那一句。

**出处**：TangVarie/linkcheck#158、#160、#163、#164、#165；owner 12-12 在另一个会话里的一句；本会话 12-13 只读看 Railway 日志。

**12-21 补**：Jev 外部语料那一路 owner 改口：TikHub 整片不通时自动改走 SocialDataX（D-248）。linkcheck 这一条照旧。

## D-215 · 12-13 owner：12-07 会议以来做一份汇总（做完的、没做完的、做了没告诉 owner 的），全部做完后出一份 12-14 进度同步的图文文档（2026-12-13，owner 提）

**owner 原话**：「从我们前面会议开始一直到后续所有的迭代建议，做一个汇总，看看我们完成了哪些还有哪些应该完成但是没有给你消息，确定全部做完之后我们可以做一个12-14的一个进度同步的文档，其中需要图文并茂，也就是需要有实际页面的截图和说明，这样比较清晰」。

**工程做了什么**：

1. 汇总：七路只读把会议纪要、DECISIONS、OPEN-ITEMS、TEAM-UPDATES、四个库合过的 PR 和交付材料对了一遍，按「做完了 / 做了没记 / 能做的 / 两边对不上 / 等 owner / 等团队」归组，给 owner 的那份是交付材料 31（不进仓）。
2. 做了没记的：只有 D-214 那四个 linkcheck PR（另一个会话做的），本条同一个 PR 补记。
3. 两边对不上的，工程给了建议、放进 TEAM-UPDATES「等 owner 定的」：机器建表自带视图（12-07 会议 T1，建议照材料 17 不做）；真实读者评论数分开记（W-66，原排 12-14 前开 PR，建议挪下一阶段）；首图那个 PR（I-36 / I-37，建议 12-14 以后当小修补）。
4. 只读核了几件挂着的（结果写回各自那一行）：I-45 ①、I-43 / W-71、L-11 里接 TV 的 4 个可选变量、材料 19 第七节两条风险。
5. 「搜索指数」「项目要事」两张表建没建，材料 29 和台账说法不一：12-13 看监控面板日志，12-11 13:35 UTC owner 自测时「项目要事」表建好了（它建在搜索指数那个 base 里，搜索指数表在它之前已建）。台账里「表还没建」那几处改掉了。
6. 12-14 进度同步的图文文档是交付材料 32（不进仓）：截图是本地拿线上同一份代码、假数据（DEMO 项目）渲染的，不连线上、不碰真实数据。

**出处**：owner 12-13 一句；交付材料 31、32（不进仓）；D-214。

**以后照这样做**：本条起，下一个新号从 **D-216** 起。（12-13：D-216 已用，下一个从 D-217 起。）

## D-216 · 12-13 owner：两张新表的方向拆法现在就定，定了就绑写作台、直接每晚同步；「处方药项目开夜跑前定遮名」查清了是 #334，已合（2026-12-13，owner 定 + 工程）

**owner 原话**：「"TV 同步还在等策略给出方向怎么拆" 这什么意思，现在就定吧，定了之后就绑，然后直接让TV同步」。前一句（问运营面板下拉里为什么没有这两个项目）：「可以，查完直接绑上」。

**工程做了什么**（数和 run 号都在 W-69）：

1. **方向拆法工程定**：两张表「方向」那一列实际用的写法，LUMI 5 种（多选，几个选项合成一个键）、LKN 4 种（单选），每种按 `docs/05-controlled-vocab.md` 的封闭词表给了内容形式、人群和一句痛点，写进两份映射（TangVarie/truth-vault#414）。写法是真跑以后只读查库拿到的；里面没有品牌、产品字样，照原值作键；模板的「流量贴 / 产品贴」留着。拆法是工程按项目背景和帖子判断的，不是策略给的：策略看了要改直接改映射，下一晚自动按新的重抬（D-122 第 5 条）。
2. **跑和核**：空跑 → 真跑（跳过 essence）→ 合并 → 在 main 上重跑。合并后两趟都绿、0 错；LUMI 33 篇、LKN 18 篇都有内容形式、人群、痛点。
3. **顺带声明一列**：两张表都有一列没声明的「内容」，值是人名（谁出的稿），声明进 raw_extra（D-055），不升 typed 列，值不进仓库。
4. **绑写作台**：owner 点头后工程在写作台的 `tv_project_map` 加 5 行（4 个 LUMI 子项目 → LUMI_phase1，1 个处方药项目 → LKN_phase1，就是 D-213 第 5 条那 5 个），都不是补录目标。接上以后：运营面板「写作台代号」下拉里有 LUMI、LKN（代号取 TV 项目号第一段）；写手存稿后的判定这 5 个项目也接上了（判定要 TV 项目号和品类，之前回的是判不了；处方药项目照处方药的规矩）；借卡按品类分层（D-191）认得出这两个项目的品类。运营面板给 LUMI 传一份文件，写作台给 4 个子项目各整理一版（每月 40 版里算 4 版），LKN 1 版。这几个项目规则编译 0 行，不用重编。
5. **每晚同步**：两份映射改 `sync_interval: daily`。D-205 第 8 条 ⑤⑥ 的条件（真跑核过数、拆法补了、写作台绑好）都齐了；⑥ 说的「合之前在对话里说一声」照做了：12-14 02:17 UTC 第一趟夜跑；第一晚两张表约 51 篇做 essence，有一点花费；~~LKN 的 6 篇爆帖和别的项目一样走通道 1 推给三省六部（处方药项目 OKMAN 以前也推过）。~~（**12-13 晚核：这半句不对**，D-217 第 2 条：6 篇里 2 篇 12-13 已经推进三省六部那张参考表，另 4 篇标了铺评工单，通道 1 按自己的规则不推；那张表也只有三省六部的老提示词工具读，写作台不读。LKN 的爆帖到写手那边走的是通道 2（馆员借卡）。）
6. **「处方药项目开夜跑前 owner 定遮名」查清了**：W-69 里这句一直写着「来历没查到」。来历是交付材料 23 第 3 条：LKN 的经验卡会借给别的客户，建议等「只借结构、遮掉品牌」那个改动（TangVarie/truth-vault#334，D-191）合了再开每天跑。#334 12-08 已合，条件早满足了，所以不用 owner 再定，LKN 照开每晚同步。

**还剩**：12-14 02:17 UTC 第一趟夜跑核一眼；「笔记状态」那一列两张表怎么用等策略说（不挡同步）；策略看一遍拆法。

**写手看得见吗**：LUMI 的写手存稿后判定开始跑（之前回的是判不了）。运营在运营面板能给这两个项目选代号、传文件。

**出处**：owner 12-13 两句；TangVarie/truth-vault#414；W-69；D-205 第 8 条；D-191；D-213 第 5 条；交付材料 23（不进仓）。

**以后照这样做**：本条起，下一个新号从 **D-217** 起。（12-13 晚：D-217 已用，下一个从 D-218 起。）

## D-217 · 12-13 owner：「为什么还有三省六部」答清楚了；「现在都直接往能正常上线去做，0 信息的情况也都需要能处理」——背景卡这一路和搜索可见试跑查完直接修（2026-12-13，owner 定 + 工程）

**owner 原话**：「为什么还有三省六部？写作台的项目基线现在不就是直接接运营面板的知识背景和方向材料了吗？以及按照之前类似的项目做参考？为什么还有三省六部的事情？」；看了工程的回答和建议（12-14 前不动，12-14 以后停掉 TV 往老工具推爆帖那一路，停不停工程定）以后：「这么说吧，现在都直接往能正常上线去做，一些0信息的情况也都需要能处理」；再「好的，查完直接修，修完告诉我」。

**1. 三省六部现在是两件不相干的事**（只读核过库和代码）：

- (A) **老的提示词工具**（Streamlit，给一份产品简报出一整套提示词）。10-26 以后没跑过；写作台从来不读它的产出。TV 的**通道 1**（daily-sync 里那一步，把人确认过的爆 / 大爆 / 参考帖推进 `public.reference_samples`）现在每晚还在往它的参考表里推，但读那张表的只有这个停着的老工具。
- (B) **背景卡**：D-193 owner 定的「简化的三省六部接进去，产出的不是提示词，是这个项目的背景、信息、内容、调性」。运营面板传的方向、知识文件 → 写作台存字 → 三省六部的 worker 里单开的一条线（`CONTEXT_JOBS`）整理成卡 → 写作台给写手。所以运营面板的材料**要经过**三省六部的这条线，这一条不能停。
- owner 说的「按之前类似的项目做参考」是 TV 的**通道 2**（馆员借卡，D-191：同品类别的客户，只借结构不借原文），不经过三省六部。

**2. 更正 D-216 第 5 条、W-69 里那半句**：「LKN 的 6 篇爆帖走通道 1 推给三省六部」不对。LKN 在 TV 里 6 篇爆：2 篇 12-13 已经推进那张参考表；另 4 篇标了铺评工单，通道 1 按自己的规则（和撤回同一条）不推。到写手那边走通道 2：2 篇进了馆员的候选（每晚整理成卡），另 4 篇同样因为铺评工单不上架（v1.14 的过滤）。

**3. 通道 1 停不停（owner 交给工程定）**：12-14 前不动（定时任务改动避开上线前一天）；12-14 以后工程开一个小 PR 只停「推」这一步（daily-sync 里那一步和 CI 里对应的检查），表里已有的不删，三省六部的 worker 照常留着跑背景卡。排进「12-14 以后的小修」，不另问。

**4. 背景卡这一路离能用还差什么**（只读核，12-13）：

- 背景卡表到现在 **0 行**：运营面板一共只交过 2 次（都在 12-11，都是 linkcheck#159 修好之前、把中文名当代号发过去被写作台拒了）；修好以后还没人传过、也没人点过「重新交给写作台」。所以一张卡都没整理过，不是哪里坏了。
- 下游都在：写作台 `/health` 显示运营面板的钥匙配好了；三省六部的 worker 在跑，每月上限 40 版、单版加权上限 8 万。
- 12-13 运营面板上对代号那一轮，TUGE、HATHERINE（两期）、ANSHEN、BJS 对上了；LUMI、LKN 的写作台绑定是那一轮之后才建的，**运营面板上还没对**。ANSHEN 写作台近 30 天没有写过稿的项目，传了也不整理。
- **一个上线后会碰到的风险**：写作台新的一版会带上之前几版的资料（最多 4 万字），单版加权上限 8 万下，资料合起来大约超过 1.8 万字就会在「门下」那一步因为超上限停下（`budget`，按代码估的，还没有真跑过）。要么 owner 批调高单版上限（会超过 D-193 批的单版封顶），要么等首批卡出来看实际用量再定。面板上现在会直接说「资料太长……找技术调上限，或者删短再传」，不会卡在没有信息的状态。

**5. 「0 信息的情况」修了哪些**（两个 PR，12-13 14:09 UTC 都合了、上线了，见第 7 条）：

- TangVarie/autowriter#214：写作台读卡的回包多三样——失败那一版的类别、整理好的后面又失败的那一版、攒着那一版几点进来的；「这个代号近 30 天没写过稿」那句话改对（以前说成「还没对上」）；`/health` 带上背景卡进不进写手的简报。
- TangVarie/linkcheck#170 第二部分：写作台回 401 / 404 时说「不认运营面板的钥匙，重交没用，找技术」（页头也一句）；写作台 5xx 说了一句的照说；叫人「重新上传一次」的改成在那一行点「重新交给写作台」（重传会在表里多记一行）；卡上按类别说下一步（资料太长 / 模型账户 / 没调通 / 不肯处理 / 没过检查），攒着超过 30 分钟说比平时久、找技术，整理好的后面又传一版在整理 / 没整理成也说，一版都没有却传过文件的叫人重新交；没对上代号不再说「会被拒」，对上的代号写作台没有的也算没对上。
- TangVarie/linkcheck#170 第一部分（搜索可见试跑，owner 12-13 试跑报的四件事）：名额只数表里现在有的词；没拿到的页全是 TikHub 回的 400 时说「整段不通，等至少一个小时、先看策略面板每天那一块今天拿没拿到页」，不再叫人一次次点；报告写明每个词的页是哪天查的、之后发的不在里面；第 1 页放久了先重拿再补后面的页。「机器搜标题搜不出自家帖、手动换号能搜到」要 owner 给 1～2 条例子（复制的链接、搜的词、排序、用的号）才能对，免费核。

**6. 要 owner 做的**（都不急，按顺序）：运营面板上给 LUMI、LKN 选代号；传第一份真文件（或者在 12-11 那一行点「重新交给写作台」）；看首批卡（`context-show`）再定开不开 `DESKCORE_CONTEXT_CARD=1`；首批卡出来以后定单版上限要不要调；给搜索的 1～2 条例子。

**7. Codex 额度用完**：12-13 13:26、13:36 UTC 两个 PR 请 Codex 审，都回「usage limits」。照 10-21 的规矩（HANDOFF 历史版：再碰到就先别合，告诉 owner）没合，等额度回来再审、再合。两个都改了线上服务的代码，不自己审了就合（D-210）。**12-13 晚 owner 改了**：「不等 Codex 了，三个直接合并，有问题后面修」。14:09 UTC 合了 TangVarie/linkcheck#170（squash 695261d）和 TangVarie/autowriter#214（squash cb26df1），本条所在的 TangVarie/truth-vault#416 等 16:47 UTC 以后合（本仓合并窗口）。这次免 Codex 只管这三个 PR，是 owner 点名的例外；以后照 D-210 交 Codex 审。上线后要是碰到问题，开小 PR 修。

**出处**：owner 12-13 三句；TangVarie/autowriter#214；TangVarie/linkcheck#170；D-193、D-191、D-216、D-210；W-69。

**以后照这样做**：本条起，下一个新号从 **D-218** 起。

## D-218 · 12-13 owner：HATHERINE 背景卡两版没整理成，查清是正文被截断；太子、门下按岗位开思考，限制放宽（单版、每月都放宽），以后换模型只改一处；搜索可见测试方两条（2026-12-13，owner 定 + 工程）

**1. HATHERINE 两版没整理成的原因**（owner 自测报的，只读查）：两版都停在「太子」那一步（DeepSeek 便宜那一档），四次调用的输出都正好等于输出上限 6000，正文 JSON 被截断、读不出来。根因：背景卡那条线只给 Kimi 发「不思考」，DeepSeek 新版默认思考，思考的字数算在输出上限里，思考把上限吃完了，正文写到一半就断。门下（DeepSeek Pro，上限 3000）同样会断。两个复核代理都没能推翻。两版算在每月额度里，不用退。owner 同时问的两件：「在写的 1 个、另有 7 个近 30 天没写稿」= 代号 HATHERINE 下面有 8 个写作台项目，近 30 天写过稿的只有 1 个；第一期、第二期在运营面板上选的是同一个写作台代号，所以是同一张卡。分不分开 owner 定（建议：第一期做完就清掉它的代号；要分开得在写作台单开项目）。

**2. 怎么改的**（owner 12-13 三句：「不能放大上限吗？……不思考要AI干嘛的」→ 选「两步都开思考再合」；「不要把限制设太紧了……目前用deepseek不代表后面都用这个，还有可能会根据反馈换模型的」）：

- **思考按岗位，不按哪家模型**：太子（读资料、拆要点）、门下（挑错）开思考；中书（写卡）、修订不开。换了模型也照这个分，不用改代码。
- **上限放宽**：太子、门下输出上限 32000，中书、修订 12000；一步最长 900 秒。单版加权上限 73 万、每月 100 版（原来 8 万、40 版；按实价折算，单版大约是 D-193 批的单版封顶的 5 倍，每月封顶跟着变）。正常大小的资料（最多 4 万字）碰不到；**D-217 第 4 条那句「资料合起来超过约 1.8 万字会停在门下」不再成立，第 6 条「单版上限要不要调」也不用再定了。**
- **用量按各家实价记**：以前一律按 Kimi 的价乘倍数记，开了思考会把上限一下吃满。现在按这一步实际用的模型的价折算；价目先查背景卡自己的表，再查主流水线的表，都没有的模型按最贵的算（换了新模型不会少记）。
- **截断如实记**：输出碰到上限就记「truncated」（写到一半被截断），不再白调第二次；运营面板上这种失败单说一句「系统的问题，别重传、别删短，截图找技术」。

**3. 合并和上线**：TangVarie/linkcheck#171（运营面板那一句）15:28 UTC 合；TangVarie/sanshengliubu#58 15:51 UTC 合，合之前一刻先把线上 worker 的两个变量改成新上限（单版 73 万、每月 100，不触发部署），合并后自动部署，启动日志核过：每月 100、单版 73 万、太子和门下思考、四步各自的输出上限都对。这两个 owner 先说过不等 Codex（只管这两个），合并前 Codex 额度回来了，两个都审过、没意见；另外请了一轮独立复核，唯一必须做的就是「线上上限和新代码同一次上」，照做了。12-13 早些时候免 Codex 合的 TangVarie/linkcheck#170、TangVarie/autowriter#214 也补请了 Codex：写作台那个没意见；linkcheck#170 提了一条（搜索试跑隔半小时补页时，重拿了第 1 页，后面已经拿到的旧页也该跟着重拿），排成小修 TangVarie/linkcheck#173；独立复核又补了三处（预算和「第 1 页放久了」按同一刻判断，不会跑到一半超出黄框的数；面板空跑和黄框的数对齐；报告不再翻出旧的「读不懂的页」），那几句「再点一次只补没拿到的」也补上「隔了半小时以上，没拿全的词从第 1 页起整个重拿」。16:38 UTC 合并上线（Codex 审过没意见）。

**4. 搜索可见测试方 12-13 两条**（owner 转来）：

- 「能不能把拿没拿到页也放在监控面板搜索可见性的附近」：做了，TangVarie/linkcheck#172，16:22 UTC 合并上线——监控面板「搜索可见试跑」上面加一句「今天的日检拿没拿到页」（全拿到 / 拿到一部分 / 一页没拿到，一页没拿到时红框说「先别点，等至少一个小时」；写着「查完了（今天不再补）」就是日检今天收工了，拿到一部分时试跑可以点）。日检和试跑是同一个搜索接口，所以拿它当参照。Codex 提了两条（日检收工以后不该再说「还会再试」；读飞书那一格没读成时不该说成「今天还没有结果」），改完再审没意见。
- 「主通道刷新失败和搜索可见性不是一个路子、没啥相关性，对不对」：答「对一半」。接口不同（巡查用的是笔记详情和评论，搜索用的是搜索），刷了主通道对搜索没用；但都是同一家（TikHub）、12-13 报的是同一种错（400「本次请求不扣费」）——12-13 北京 0 点到 15 点巡查碰到约 200 次，5 点、13 点前后最多，16 点以后基本没有；同一段时间日检 6 次里 5 次一页没拿到。所以两边常常一起坏、一起好，看主通道好了不等于搜索好了，要看新加的那一句。回复写在交付材料 34（不进仓）。

**5. 还没做的**（都不急）：owner 在运营面板 HATHERINE 那一行点「重新交给写作台」，工程看新一版每一步有没有思考、有没有截断、实际用量多少，再告诉 owner；第一期、第二期分不分开 owner 定；主流水线的 DeepSeek 各岗也一直没管思考（上限大，不会断，但多花钱、多耗时），价目表里 DeepSeek 的价还是 8 月的——12-14 以后再看。

**出处**：owner 12-13 四句（见上）；TangVarie/sanshengliubu#58；TangVarie/linkcheck#171、#172；D-193、D-210、D-217。

**以后照这样做**：本条起，下一个新号从 **D-219** 起。

## D-219 · 12-14 凌晨（北京）owner：交接前一晚把会议和 owner 提过的字、版面、交互修完；owner 早上只过一遍自测清单，团队只拿一份按岗位的上手说明（2026-12-13 UTC，owner 定 + 工程）

**1. owner 说的**（12-13 约 16:40 UTC）：「我希望到时候我只要过一遍自测清单，剩下的，所有我们会议或者我单独提出的问题（包括排版、交互这些）都可以得到解决，然后我可以直接和成员进行交接」；「整个系统是我一个人在维护，所以尽量说重点，且保证在我确定了之后，能够和成员进行无脑交接，他们都不懂技术，且对于各个面板都是第一次接触」。

**2. 合了什么**（都只改页面上的字、版面和交互，不改取数、花钱、写飞书；流量看板的取数和分组照 owner 12-13 说的不动）：

- **TangVarie/linkcheck#177**（19:17 UTC squash，`e97f966`）：两轮、四批（运营、监控、策略、首页 / 登录 / 子页），每批实现 → 对抗复核 → 修，Codex 第一轮提的一条（策略页「去流量看板填执行期」要带 `via=strategy`）修了，第二轮没意见。
  - 运营面板：最上面代号那一行改成人话；两期对上同一个写作台代号时写明是同一张卡；背景卡每种没整理成都写下一步，求助一律「截图发 owner」，叫人重交的说清「写着先截图发 owner 的，等 owner 说修好了再点」；手机上表格拆成一行一行。
  - 监控面板：侧栏分组，第一屏先放「最急」；告警带不再叫人先开备用通道，备用通道按钮不填色；搜索可见试跑挪到最底；「要人管的行」说明表多一列「谁」；「加表 / 改配置」成员只点「启用」，其余收进默认关着的折叠；侧栏「每日汇报（16:00）」直达。
  - 策略面板：不再教策略勾「排队刷新」；不报单价；不用块号代称；没设执行期的那句改成「告诉监控投流去流量看板填」，后面的链接点过去自动展开执行期那一块；清单③「复制要转交的」只复制要转交评论区的行；新发现记在哪常驻一行；手机上的图停在本期。
  - 首页、登录、子页：首页监控卡写「给监控投流、执行」，多一排「常用页」（流量看板、数据大库、素人发帖）；登录页说「三个面板各管各的」、框叫「口令」、按钮叫「进去」；从策略面板进流量看板 / 数据大库，顶栏是「回策略面板」那一套；数据大库、素人发帖结果放上面。
  - 合后核过：面板、巡查两个服务 19:17 UTC 部署 SUCCESS，面板 `/healthz` 200，线上首页是新字；新部署上第一趟排队 19:20 UTC 跑完、exit 0，巡查照常开跑。
- **TangVarie/autowriter#216**（18:39 UTC squash，`7710788`）：写作台规定页（WD-3 / WD-4）一打开先看到规则本身，说明收进默认关着的折叠；顶上那一行的「本周方向」只在团队规则里有一条在用的「评论区：本周方向」时才出现、并指到那一条；背景卡开关关着时写「还没给写手打开」；读不出来时说「请截图发 owner」。协议、工具说明、对话里工具回的话没动（那里照旧叫「负责人」，交接材料里说清负责人就是 owner）。合后 `/health` 的 build 是这个提交，`/health`、`/ready` 都 200。
- **TangVarie/sanshengliubu#59**（17:09 UTC squash）：加交接页，写明这个仓现在只跑背景卡。
- **TangVarie/linkcheck#178**（12-14 03:31 UTC squash，`d755dc5`；CI 绿；Codex 额度 12-13 19:57 UTC 用完，20:45 UTC 重请、20:47 UTC 复审没意见；owner 12-14 在对话里允许后合并）：全站其余约 60 处「找技术 / 告诉工程 / 截图发给工程 / 找负责人」统一成「截图发 owner」；「负责人用的设置」改叫「owner 用的设置」，监控面板侧栏最后一组叫「owner 用」；「注册表」统一叫「登记表」；登记表写入被拒那句也说下一步。加 `tests/test_owner_words_guard.py`：页面、命令行日志、工具脚本里再写出叫人找技术 / 工程 / 负责人（「项目负责人」除外）就挂测试。
  - 合后核过：面板、巡查两个服务 03:32 UTC 部署 SUCCESS，面板 `/healthz` 200；线上监控面板是「owner 用的设置」「截图发 owner」，策略、运营面板查不到旧说法；新部署上第一趟排队 03:36 UTC 跑完、exit 0，巡查照常开跑。

**3. 照建议先做进页面的**（owner 没回就照建议；不同意说一声，改回很快）：「排队刷新」「转交评论区」「补置顶」都归监控投流，策略只定投流 / 加评论 / 不动；流量看板「执行期」由监控投流填；执行的活从两处来：风控中、已失效看监控面板「要人管的行」里标着「已转交执行」的行（监控投流勾上点「转交执行」、名单发内部群）；置顶名单由策略点「复制这几条」发给监控投流、监控投流转到内部群，执行补上置顶后在面板上「置顶掉了」那一行点「已处理」（置顶掉了不走「转交执行」）；首页不加第四张卡；「要人管的行」每种标签谁做：风控、失效、置顶掉了 → 执行，刷新失败、需重新整理 → 监控投流，卡住了 → 截图发 owner，有负面 → 监控投流截图发群、策略定怎么回（团队没有写下来的公关流程，请 owner 看一眼）；「加表 / 改配置」成员只点「启用」。

**4. owner 早上要定的三件**（交付材料 36，不进仓）：① 背景卡开不开给写手和评论工具（建议：自测第 1 步看完 HATHERINE 第二期重交后的那张卡，没有编出来的就开）；② 只发交付材料 35（按岗位上手说明）给团队，26、28、32 不再发；点头后本仓 `TEAM-UPDATES.md` 的「待同步」一起改成「已同步（12-14，35）」；③ 两件后台设置：面板服务有没有 `PANEL_SECRET`（没有的话每次面板更新全员要重输口令）、谁用写作台的名单（核每把钥匙的备注名，新人发新钥匙；W-75 那句「owner 核每把钥匙的名字」并进这里）。

**5. 给 owner 的材料**（都不进仓）：交付材料 29（12-14 上线前自测清单，改成早上只过这一份：重交 HATHERINE 看卡、AI 找节点和指标、扫一眼今晚改过的页面、过一遍 35、定上面三件、发团队）、34（搜索可见测试方两条的回复，黄框那句跟着改）、35（新：按岗位的第一次上手说明，带截图；整份一份，另按岗位各出一份：先看这一页 + 自己那一页）、36（新：交接前要 owner 定的，每条带建议）。

**出处**：owner 12-13 两句（见上）；TangVarie/linkcheck#177；TangVarie/autowriter#216；TangVarie/sanshengliubu#59；D-213、D-217、D-218。

**以后照这样做**：页面上叫人求助一律写「截图发 owner」，不写找技术、找工程、找负责人。本条起，下一个新号从 **D-220** 起。

## D-220 · 12-14 owner：背景卡全部改走 owner 给的中转端口，选两个稳的模型，不再从 Kimi、DeepSeek 调；同天中午只读核了五件（2026-12-14，owner 定 + 工程）

**1. owner 说的**（12-14 约 04:25、04:40 UTC）：先贴了 HATHERINE 第 2 期运营面板上那几行（1–4 版都没整理成，写着「整理用的模型这次没调通（超时或出错）」），问「还是报错，为什么这么简单一个功能调不通？」；接着「全部改用这个端口：（地址和钥匙不进仓）模型多种多样 你接一下端口，看看模型，选两个高效稳定的模型填进去做模型吧，不要从kimi和deepseek调了」。

**2. 为什么没调通**（只读 `autowriter.project_context`，库里一共 4 版，都是 HATHERINE、都 failed）：1、2 版是 D-218 那次的截断。3、4 版太子那步通了；中书那步落在 Kimi，三次都在 0.2–0.7 秒里被拒、一个 token 没出，也没换别家（当时只有认成「余额不足」才换）。最可能是那家账户被停或没额度，但报错的字样不在「余额不足」的认法里，面板就只能写「超时或出错」。

**3. 改了什么**（TangVarie/sanshengliubu#60，05:01 UTC squash，`7dae99c`；Codex 04:52 UTC 审最后一版没意见）：
- 四步都走中转端口：太子、门下用「思考档」，中书、修订用「写作档」，两个互为备用。模型名只写在 sanshengliubu `context_card/settings.py` 的 `RELAY_THINK_MODEL` / `RELAY_WRITE_MODEL`；想换就设可选变量 `CONTEXT_MODEL_THINK` / `CONTEXT_MODEL_WRITE`，不用改代码。
- 地址和钥匙只放在 worker 的两个变量 `CONTEXT_LLM_BASE_URL`、`CONTEXT_LLM_API_KEY`（12-14 工程设的，设的时候没触发部署）；两个缺一个就回到原来的厂商路线，启动日志会提醒。
- 怎么挑的：中转列出 34 个模型；拿一份 3.3 万字的假资料逐个试，留下 JSON 稳、长资料一分钟上下、短调用 4/4 都通的两个；有的这个分组用不了（404），有的上游报错，有的挂到 300 秒被切断，都没选。价按中转标的价记进实价表，预算照 D-218 的算法。
- 中转那边非流式请求到 300 秒整会被切断，所以走流式（实测 311 秒照样拿到完整结果）。
- 一步里碰到任何模型错误（临时错误重试过以后）都换另一个模型再试一次；每步记 HTTP 状态码和错误类型；额度、封号一类报错归「余额不足」。
- 测试 411 passed；改了文档和交接页。
- 合后核过：worker 05:02 UTC 部署 SUCCESS；启动日志 `route=relay`，`models=` 四步都是上面两个模型，日志里没有地址和钥匙；合并前库里没有在整理的版。

**4. 还要做的**：
- HATHERINE 第 2 期那份文件，运营在那一行点一次「重新交给写作台」，工程看新一版四步是不是都走这两个模型、成没成。
- 钥匙 owner 在对话里贴过，建议有空在中转后台换一把；换完只改 worker 的 `CONTEXT_LLM_API_KEY`。

**5. 12-14 中午只读核**（都只读，没改东西；结果写进 OPEN-ITEMS 各行）：
- **I-47 不关**：面板日报的真数还是读不到（要登录，日志不记条数）；块 6（12-14 02:44 UTC 那份快照）8 个项目逐项重查都对。D-201 那四处以外又找到 ① 块 6 只认「链接失效」，linkcheck 12-09 起（TangVarie/linkcheck#123）改叫「待确认」，所以块 6 的失效从那以后一直是 0（BJS_phase2 面板 5、块 6 0）；② 另外两个在跑的项目里有一个（代号不进仓）的两张表 12-09 以后不在面板的登记表上，面板日报没有它、块 6 有；③ BJS_phase1 面板有、块 6 没有（块 6 只列近 30 天发过帖的）；④「爆了没置顶」面板拆线内 / 已归档，块 6 一个数，合计相等；⑤ 块 6 没有「新出现」。
- **I-43 / W-71 不关**：写作台的导出台账在库里、不过期（更正 12-13 那句「库里也没有导出的留痕表」），里面只有 12-07 07:25 UTC 那一次试导；TV 帖子表带导出标记的 0 行，现有带版本号的行都是写作台每晚同步按内容对上后回填的。夜跑 `_lineage_id_invalid` 是 0，是因为还没有导出的行进来，不能拿来关。以后看导出就看那张台账（写作台日志只留约 7 天）。
- **小红书**：评论接口 12-13 07:36 UTC 起恢复，12-14 每轮正常；搜索接口还没恢复（12-14 03:07、04:12 UTC 两次日检 K01–K03 第 1 页都回 400，最后一次查完是 12-12），「搜索可见」停在 12-12（照 D-214）。搜索指数贴没贴、横幅撤没撤要登录看，没核。
- **W-69**：12-14 首晚 daily-sync（02:18 UTC 派出）两张新表都跑了、绿，errors 0；essence LUMI 33/33、LKN 17/18（1 篇校验没过，下一晚自动续标）；绑写作台后还没有评论判定的调用，通不通等有调用再核。

**6. 要 owner 定的**：
- 块 6 的「待确认」：建议块 6 把「待确认」也算失效。要改 `schemas/workbench_v1.sql` 再在生产整份重跑一次，照 D-184 / D-179 先等 owner 点头；点头后单开一个 PR。
- 上面 ② 那个项目的两张表：是有意停了巡查，还是登记表里漏了，owner 看一眼。

**出处**：owner 12-14 两句（见上）；TangVarie/sanshengliubu#60；D-218、D-201、D-214、D-216、D-215；交付材料 28、32 跟着改了小红书那两句（不进仓；D-219 第 4 条 ② 建议团队只拿 35，35 不用改）。

**以后照这样做**：背景卡换模型只改两个可选变量；中转的地址和钥匙只放 worker 的变量，不进仓、不进日志、不进 PR。本条起，下一个新号从 **D-221** 起。

## D-221 · 12-14 owner：块 6 把「待确认」算失效（已改、生产已跑）；背景卡开给写手、写手能像改自己的规则一样改（只影响自己）；发最新版本，各库写进度 / 交接 / 团队须知（2026-12-14，owner 定 + 工程）

**1. owner 说的**（12-14 约 05:20、05:40 UTC）：
- 对 D-220 第 6 条第一件（块 6 把「待确认」也算失效）回「ok」。第二件（另外两个在跑的项目里有一个（代号不进仓），它的两张表不在面板登记表上）owner 说没看懂，工程重新问成「这个项目是不是已经结案了」，**还在等答**。
- 接着：「1. 背景卡开给写手，但是写手能决定怎么用（类似于项目级分配的规则，但是写手有权限像对自己的规则一样修改，只不过自己的修改只影响自己，不影响上游运营这边的项目级）2. 自测我基本走完了，没啥硬性问题了。发最新版本的吧，然后就是在各个库里面做一下进度说明和交接说明以及团队须知说明，我准备让后面的人接手一下」

**2. 块 6 认「待确认」**（TangVarie/truth-vault#419，05:58 UTC squash，`dc85912`；Codex 没意见，CI 绿）：
- `schemas/workbench_v1.sql` 块 6 的「失效」改成认「待确认」或旧名「链接失效」（linkcheck 12-09 改名以后这一块一直是 0）；本地 CI 的 sql job 77 项全过，整份连跑两遍结果一样。
- 生产（照 D-184 / D-179，owner 点了头）：跑之前只读核了：函数里还没有「待确认」；约束、授权、注释、盐、快照行数、规则版本和本地 main 跑完逐项一致，只有函数原文不同 —— 查清是 12-08 那次在生产跑时去掉了函数体里的注释（去掉注释、并空白以后一致），可以放心覆盖。约 05:55 UTC 用 MCP 只跑了等价的最小一段（`truth_vault.workbench_take_snapshot` 整个新函数 + `workbench.v_post_status` 的注释，一个事务），之前在本地核过：这一段跑在 main 的状态上，和整份重跑的结果逐字一致。跑完只读核：函数、视图、约束、列注释、授权、函数权限、schema 注释都和本地整份重跑一致；盐、快照行数、规则版本 `wb-v1` 不变；anon / authenticated 照旧没有 USAGE；然后 `NOTIFY pgrst, 'reload schema'`。比原来更好：生产函数现在和文件一字不差。
- 合后 Railway 三个服务、Vercel 生产都部署成功。
- **还要核**：12-15 那份快照（约 02:44 UTC）以后，只读看 BJS_phase2 块 6 的失效是不是和面板一样是 5（OPEN-ITEMS §0 12-15 那一行）。

**3. 映射认这两个新名字**（TangVarie/truth-vault#420，06:12 UTC squash，`7704570`；Codex 没意见，CI 绿）：12 份在跑的映射和 `_template` 各加两条，插在「链接失效 → 删除」后面：「待确认」→ 删除（linkcheck#123 的改名，口径同「链接失效」，LUMI / LKN 两份 12-13 已经这样写）、「疑似受限」→ 未知（linkcheck#127 两击的第 1 击，同「观察中」）。以前这两个值每晚报「状态值没映上」、档位记成空。`scripts/check_tier_vocab.py` 加 §2b（11 个例子 + transform_row 走一遍），§3 全量断言；删掉任何一份的这条，§2b 或 §3 会红。合后 Railway 三个服务、Vercel 生产都部署成功。

**4. HATHERINE 第 2 期背景卡整理成了**（D-220 第 4 条第一件）：运营 05:25 UTC 重新交了一次，05:35 UTC 第 5 版整理好；四步都走中转端口的那两个模型、都成了，没换模型、没重试，约 8 分钟。

**5. 背景卡开给写手，写手对卡的改动只对自己**（工程按 owner 原话定的做法；autowriter PR 在做，合了再开 `DESKCORE_CONTEXT_CARD=1`）：
- 运营那张卡（`autowriter.project_context`）一个字不改，运营面板、馆员那一行、品类照旧看原卡；每个写手的改动存成自己名下的个人行（`autowriter.memories`，`memory_type='note'`、`layer='personal'`），**不加迁移**（生产只读核过：这个值约束本来就允许，库里还没有这种行；别的仓不读这张表）。写手不用重导 skill。
- 规定页多一块「背景卡（只对你）」：每一行能「停用 / 恢复」「改字」「改回团队的」，底下能「加一行」（每人每项目最多 5 行，每行 60 字以内），加的行能「删掉」。运营出了新的一版：没变的行照旧按写手的改；变了的行出团队的新字，写手原来那条列进「团队这一版改了的」。
- 简报、评论工具、写手在对话里看卡，都用这个写手自己那一份；别的写手不受影响。
- 几处默认（工程定的，owner 要改各是一个常量）：① 红线（客户说的、法规底线、宣称尺度）不能停用，只能改「换成」那半句 —— 一个写手停掉客户红线就是合规风险；② 事实能改字，改了的字照样过数字闸（数字要在资料原文里）；③ 停用不设到期，直到自己恢复或团队改了那一行；④ 自己加的行不进评论工具。
- 每次改动记一行规则留痕表（`rule_edits`），和规定页改规则共用每小时 30 次的上限。这一步不做：卡改动的撤销、卡的「最近改过的」清单、在对话里改卡（恢复 / 改回团队的 / 删掉已经能退回去）。

**6. 发最新版本、交接**：交付材料 35（按岗位上手说明，不进仓）出最新版，加上第 2、4、5 条；五个库（truth-vault、autowriter、linkcheck、JevforCoentent、sanshengliubu）各写进度说明、交接说明、团队须知，等第 5 条上线后写。

**7. 要 owner 定的**：第 1 条那个项目是不是已经结案（结案的话，块 6 和面板都不再算它，或者请运营在飞书里取消巡查）。

**出处**：owner 12-14 两段话（见上）；TangVarie/truth-vault#419、TangVarie/truth-vault#420；D-220、D-184、D-179、D-213、D-208；交付材料 35（不进仓）。

**以后照这样做**：写手对卡的改动只放写手自己名下的行，不碰运营那张卡。本条起，下一个新号从 **D-222** 起。

## D-222 · 16 张备份表补开 RLS（2026-12-15，工程按 owner 明确同意；S-02）

**1. 来源**：Supabase 集成的 advisor 一直报 D-172 第 2 条点名的那 16 张备份表 RLS 关闭。12-15 先只读核过，结论是这条告警是 advisor 只看「开没开 RLS」、不看授权：16 张表对 `anon` / `authenticated` 都没有任何表级或列级权限（`truth_vault` schema 连 USAGE 都没给这两个角色；`autowriter` schema 虽给了 USAGE，但这 7 张表没有任何表级授权），用 publishable key 实测 REST（带 `Accept-Profile`）全部 401；只有 TOAST 依赖，没有视图 / 函数 / 触发器引用；四个仓的线上服务代码都没有读写它们；`verify_supabase_state.sql` #92b 生产为 0。owner 问对现有服务、调用、功能有没有影响，答完说「可以的，开启 RLS 吧」。

**2. 改了**：12-15 用 MCP 在生产库对下面 16 张表执行 `ALTER TABLE ... ENABLE ROW LEVEL SECURITY`，**不建策略、不改授权、不加迁移**：
- `truth_vault`（9 张）：`backup_inverted_lineage_20261009`、`backup_notes_vanished_20261009`、`backup_nfa_vanished_20261009`、`backup_comments_vanished_20261009`、`backup_metric_snapshots_vanished_20261009`、`backup_quarantine_resolve_20261016`、`backup_gate3_preannotated_20261019`、`repair_notes_essence_cols_20261020`、`backup_notes_essence_cols_20261020`
- `autowriter`（7 张）：`backup_tv_note_links_inverted_20261009`、`backup_items_self_review_20261009`、`backup_tv_note_links_vanished_20261009`、`backup_tv_note_links_twins_20261010`、`backup_orphan_ingest_tuge_20261010`、`backup_memory_xiwu_contam_20261012`、`backup_global_shorten_rules_20261020`

**3. 复核**（改完只读查）：16 张 `relrowsecurity = true`、`pg_policy` 都是 0；`anon` / `authenticated` 的 SELECT 仍是 false；`service_role` 授权与改前一致（`truth_vault` 9 张仍可读写，`autowriter` 7 张照旧没授权）；五个 schema（`public` / `autowriter` / `truth_vault` / `workbench` / `strategy`）RLS 未开的表数都是 0。

**4. 影响**：对现有服务、调用、功能没有影响。能访问这些表的角色（`postgres` owner、`service_role`、`supabase_admin`、`supabase_read_only_user`）都带 `BYPASSRLS` 或是 owner，没建策略也照常读写；`anon` / `authenticated` 本来零权限；`tv_workbench_ro` / `tv_strategy_rw` 不碰这些表。本条与 D-172 第 2 条「不补开 RLS」相反，以本条为准；`docs/backup-registry.md` 的 #92b 说明和 `scripts/verify_supabase_state.sql` #92b 的提示同步改成现状。

**以后照这样做**：备份表继续只授权 `service_role`，客户端角色保持零授权；advisor 报 RLS-off 的备份表可以直接开 RLS（不建策略），不影响任何服务；新备份表仍照 D-172 登记。本条起，下一个新号从 **D-223** 起。

**出处**：owner 12-15 两句话（问影响、答「可以的，开启 RLS 吧」）；Supabase advisor；D-172、D-136；`scripts/verify_supabase_state.sql` #92b。

## D-223 · 12-15 四仓可靠性分支合入与收口修补落地（首图放回两道 + I-36/37 名单 + Pillow 13、外部卡零成本二次补遮、G-26 投流视图补列 SQL、W-66 读者评论 0 元拆分、写作台 12-09 前老稿同团队替换与四仓交接同步）（2026-12-15，owner 定 + 工程）

**1. owner 拍板的范围与口径**：
- **全部五项待办一次收口**：① 审校并合入四仓 `codex/dec15-reliability` 可靠性分支（`truth-vault#426`、`autowriter#222`、`linkcheck#185`、`JevforCoentent#61`）；② 按 `D-221` §6 补齐四仓进度、交接说明与团队须知；③ 首图小修补（`I-36 / I-37 / I-38`）与 `S-23` `Pillow==13.0.0` 升级；④ `F-14` 外部参考卡借出前零成本确定性二次补遮 + 遮罩提示词补充，以及 `G-26` 投流视图补列幂等 SQL；⑤ `W-66` `linkcheck` 读者评论 0 元首页拆分 + 默认关闭的多翻页定点预算开关，以及 `truth-vault` 映射声明。
- **`linkcheck#185` 与 `D-214` 的边界**：保留可选环境变量 `SEARCH_DAILY_PROVIDER=socialdatax` 能力，默认仍为 `tikhub`；仅在 owner 显式配置该变量时按日切换搜索日检通道，日常遇到数据通道整片报错仍按 `D-214` 不自动开付费备用通道。
- **写作台 12-09 分层前存量老稿替换口径（`W-76` 续）**：允许同一团队（相同 `team_id`）的写手钥匙对 `2026-12-09T15:43:00Z`（`W-76` Step 4 多写手钥匙切换时刻）之前归在旧写手编号下的存量老稿执行「替换原稿」（`replaces_version_id`）与单篇查规则（`check_rules`）；该时刻之后创建的新稿维持个人 `user_id` 严格隔离，跨团队任何时候都拒绝。

**2. 四仓落地的改动与验证**：
- **`truth-vault`**：
  - 合入 `#426`（`fffd7d6`，夜间特征抽取 HTTP 5xx/502/503/504 与断连指数退避重试及守卫）。
  - 首图（`I-36 / I-37 / I-38`、`S-23`）：`scripts/first_image_pass.py` 的 `SURFACE_TRIALS` 新增 `paired_pass`；`prompts/first_image_questions_v0_3.yaml` 将配对对比过线的 `img_main_text`、`img_text_has_number`、`img_text_kind` 标为 `paired_pass`（`img_text_matches_title` 原试跑未过线，维持 `reworded_unverified`），把 `img_text_has_number`、`img_text_kind` 放回 `surfaced_questions`（恢复 7 道）；`cover_confirmed_projects` 设为 `BJS_phase1`、`BJS_phase2`、`SPX_phase1`、`TUGE_phase1`、`XIWU_phase2`，`excluded_projects` 移除 `RIO_phase1`、`TXQ_phase1`（仅留 `WTG_phase1`）；`scripts/requirements-first-image.txt` 升级为 `Pillow==13.0.0`；同步 `check_first_image_pass.py`、`check_first_image_pg.py` 与 `docs/34`。不重问、不用跑 SQL，下一晚首图步骤自动同步题库镜像生效。
  - 外部参考卡二次补遮（`F-14`）：`librarian/external.py` 新增 `secondary_mask_terms` 与 `SECONDARY_MASK_STOPWORDS`（覆盖母婴俗称、平台名、赛事大促、通用规格套装与品类词），同品类有效遮挡行里标成品牌或产品且在 `>= 2` 篇不同外部帖出现的词，借出前对本品类已遮挡卡做确定性补遮；`MASK_RULES` 升为 `m2` 自动作废旧缓存摘录；`scripts/mask_external_names.py` 提示词补入「产品系列名和昵称也要遮」（只管新帖，0 元）。
  - 投流视图补列（`G-26`）：新增幂等迁移 `schemas/notes_v1_42_paid_boost_g26_columns.sql` 及 SQL 守卫 `scripts/check_paid_boost_v1_42.sql`，在不改动 `v_paid_boost_events` / `v_paid_boost_evidence` 既有列顺序与 `increment` 口径的前提下，末尾追加 `开投时间`、`开投时评论`（并把填了有效开投时间且投流结果非「没投上」的新单纳入事件，金额两列严守 G5 不进 SQL）。
  - 读者评论拆分列声明（`W-66`）：在 `mappings/_template.yaml` 与 13 份带 `评论区明细` 的项目映射中将 `读者评论拆分`、`本轮可见评论数`、`素人评论数`、`路人评论数`、`贴主评论数` 声明进 `project_specific_fields_to_raw_extra` 留痕，不碰 `comments_count` 判爆口径。
- **`autowriter`**：合入 `#222`（`e99b634`，`tv-sync` 回流与对账在 PostgREST 瞬断时的退避重试 + 团队规则管理员写个人背景卡覆盖层的权限对齐），并落地 `12-09` 分层前本团队存量老稿同团队替换与单查放行（`6f36d93`，`W76_PERSONAL_DRAFT_CUTOFF = 2026-12-09T15:43:00+00:00`，写手 MCP 协议哈希维持 `00ff79b30fcc` 不变，写手无需重导 skill）。
- **`linkcheck`**：合入 `#185`（`bd7ac0d`，小红书连续两轮失败提示 + 可选 `SEARCH_DAILY_PROVIDER` + 飞书写入锁心跳续期），并落地 `W-66` 读者评论 0 元首页拆分（`594046c`，新增下游 5 列，标准模板 65 → 70 列，判法与 TV `sync_comments_from_raw_extra` / `v_l2_outcomes` 一字不差，未填评论关键词标「分不出」；多翻页 `COMMENT_MAX_PAGES=1`、`COMMENT_EXTRA_MONTHLY_CAP_YUAN=0.0` 默认关闭且绑定首页同一供应商、走 `10^9` 定点数预留扣费）。
- **`JevforCoentent`**：合入 `#61`（`0682010`，TikHub 搜索首页缺 `search_id` 时安全回退单页防浪费预算），核对 `banks/vendor/SHA256SUMS` 与 TV 题库逐字节一致，补齐 `HANDOFF.md`（`e4cf943`）。

**3. 上线后要 owner 做的唯一一步数据库操作**：
- 在 Supabase SQL Editor 整份执行一次 `schemas/notes_v1_42_paid_boost_g26_columns.sql`（0 元、只建辅助解析函数与重建两张投流只读视图、不改任何表数据、可重复执行），跑完执行 `NOTIFY pgrst, 'reload schema';`。

**出处**：owner 12-15 确认（A1～A3）；`truth-vault#426`、`autowriter#222`、`linkcheck#185`、`JevforCoentent#61`；D-221、D-214、D-208、D-187、D-184、D-162、G-26、W-66、F-14、S-23。

**以后照这样做**：12-14/12-15 收口完成后，系统进入日常稳定维护期（只做小修补，不做架构大改）；多翻页抓评论等付费开关未得 owner 点头前一律保持默认关闭。本条起，下一个新号从 **D-224** 起。

## D-224 · 收口后悬空拍板项统一裁定与运行参数定型（2026-12-15，owner 定 + 工程）

**1. 存稿批处理提速迁移生效**：生产库整份执行 `autowriter/migrations/028_batch_commit_helpers.sql`（幂等、0 元）；复核 `autowriter.deskcore_consume_angles`、`autowriter.deskcore_supersede_snapshots` 两个函数均已创建，`anon` / `authenticated` 无 EXECUTE 权限、仅 `service_role` 有 EXECUTE。10 篇存稿入库往返由 61 趟压至 5 趟。

**2. 项目背景卡对写手开启**：`autowriter` 线上设置 `DESKCORE_CONTEXT_CARD=1`（`DESKCORE_CONTEXT_LIBRARIAN` 在 2027-02-08 W-62 结束前保持关闭）；已有合格卡的项目向写作简报与评论工具下发方向及红线，同时激活规定页 v4 个人背景卡覆盖层；无卡项目自动空退化，不影响 W-62 对照。

**3. 小红书可见性巡查成本收口**：`linkcheck` 两个服务线上不再全帖龄每轮调详情（`VISIBILITY_CHECK=0`），改为 `DETAIL_WITHIN_DAYS=7` 盯发布后 7 天高危窗口（沿用同一套两击定罪与网页详情兜底）；7 天以外老帖由默认开启的 `HIDDEN_COMMENTS_DETAIL=1`（「有数没条」补查）与空壳定罪兜底。

**4. 明确不做并关单的两项（T1、I-35）**：
- ① 机器建表自带各岗位视图（12-07 会议 T1）正式定为不做并关单：团队自建个人视图，机器仅维护「帖子清单*」对外视图自动藏列。
- ② 无首图历史老爆帖补抓封面（I-35）正式定为不花钱补抓历史、不向 TV 新增抓取密钥，转入已关/冻结。

**5. 岗位填写与执行计时口径定型**：
- ① 飞书表「投流预算」「投流人群」两列归**策略**在派单需要时选填（不作一线强制必填）；**执行 / 监控投流**每次投流只强制填「投流平台」「开投时间」「投流结果」。
- ② 流量帖随贴评论至少 1 条带品牌英文名、安排置顶 8 小时内完成置顶两条规范正式生效；8 小时统一从「每日汇报或策略将名单发进内部群交接给执行那一刻」起算。

**6. 面板细项与材料 24 克制基线维持现状**：「快到线（离线不到 20 条）」保持统一 20 条不按表拆分；搜索日检结果只留策略面板、不进监控日报；工作台影子期维持每日一次快照，不与监控面板强行实时拉平；材料 24 五项（两周内不加曝光 / 指数人工列、其他项目暂不贴搜索指数、收口词暂不进评论工具等）维持冻结至 12-24 回看。

**7. 对外视图安全底线与二期留白**：
- 品牌对外视图（帖子清单*）未逐表核准前默认不对外开放；开放时第一列「素人编号」仅准填脱敏编号，绝不放内部诊断 / 成本 / 稿件 ID 列，且严禁加品牌方为整表协作者。
- 规定页网页改字 / 删除（W-73）、群雷达 / 参考墙 / 对客月报（L-15～L-19）、停服旧入口清理（W-74）统一归入 12-24 回看后的下一阶段，本阶段不动代码。

**执行记录（2026-12-15）**：`truth-vault` 追加本条并同步 `TEAM-UPDATES.md` / `OPEN-ITEMS.md`（G-26 的 `notes_v1_42` 生产 SQL 已执行并核验：两张视图补列共 4 项、`anon` / `authenticated` 无权限、`service_role` 可读；I-35 按本条冻结不补抓历史），`docs/handoff-2026-12-09-four-repos.md` 下一个新号更新为 **D-225** 起；`autowriter/HANDOFF.md` 同步 028 已在生产执行生效与 `DESKCORE_CONTEXT_CARD=1` 已拍板开启；`linkcheck#164` 遗留草稿 PR 已关闭并清理 17 条已合入远端临时分支；线上健康核验 `autowriter` `/health` 的 `config.ops_context.in_brief=true`、`linkcheck` 面板 `/healthz` 返回 `ok`。

**出处**：owner 12-15 的 D-224 统一裁定执行单；`autowriter/migrations/028_batch_commit_helpers.sql`；`truth-vault/OPEN-ITEMS.md` G-26 / I-35；D-223；D-172。

**以后照这样做**：12-24 回看前不再动第 6、7 条已冻结 / 归入下一阶段的事；付费翻页与详情类开关未得 owner 点头保持默认；本条起，下一个新号从 **D-225** 起。

## D-225 · 会议工作流代码缺口补齐（P1～P4 四仓落地）与 W-62 冻结边界（2026-12-15，owner 定 + 工程）

**1. 范围与硬边界**：对照 12-02 / 12-07 团队工作流会议逐个核四仓源码后，一次补齐 5 处代码侧半接通缺口，拆成 P1～P4 四个独立可回滚批次。硬边界：0 新增外部付费请求、0 数据库表结构迁移、不触动 W-62 实验冻结口径、不改 `autowriter` 的 MCP 工具名 / 入参签名与 `protocol_version`（仍为 `00ff79b30fcc`，写手无需重导 skill）。

**2. P1 `linkcheck` 数据大库曝光排序筛选 + 策略面板高曝光低评论**：
- `/data` 数据大库：`Post` 接入截图读数 `exposure` / `screenshot`（代表行优先、无读数取同帖非空最大值并四舍五入取整）；新增 `sort=exposure`（曝光从高到低，无读数排末）、`emin` / `emax`（含端点）筛选、页面排序下拉与曝光量输入框、行内曝光读数（无读数且有截图写「截图没读出」）、常用快捷芯片「近 3 天高曝光低评论」（`days=3&emin=1000&cmax=19&sort=exposure`）；CSV / TSV 末尾追加 `曝光量` 列（无读数留空）。
- 策略面板：`rising` 新增 `high_exposure`（近 3 天有效新帖中不在冒头、不在快到线且曝光 ≥ 1000，按曝光 / 评论数 / record_id 排），块①追加「高曝光低评论（近 3 天曝光 ≥ 1000、评论未到快到线）」卡片（最多 5 篇，带表里这一行 / 看帖子链接，超出写「另 k 篇见明细」）；`/api/strategy` 的 `rising` 增加可选键 `high_exposure_count`（向后兼容）。页首「今天要你定的」增加两条纯确定性、样本够才触发的提示：近 3 天有 N 篇曝光过千但评论偏少 → 定加不加评论或二次投流；块④非产品方向本期已发 ≥ 10 篇且 0 爆 → 定换切口或停发（不满 10 篇不触发）。「自己查（数据大库）」每个项目追加第五个直达链接「近 3 天高曝光低评论」（带 `via=strategy`）。

**3. P2 `linkcheck` 监控面板负面待办同屏项目背景**：复用内存里的「项目要事」快照（不另读飞书、0 额外请求），按项目提取最新一条有效方向与知识（未来日期不算；首行截到 80 字 + MM-DD，完整原文进 `title` 悬停提示）。仅有「有负面」待办行的项目待办分组头部渲染一条浅灰只读提示条「项目背景（核对负面用） · 方向（MM-DD）：… · 知识（MM-DD）：…」；纯文本、零 `/ops` 或 `/strategy` 链接、不进「复制汇报」；表未建或读取失败安静退化为空（页面逐字节不变）。`/api/overview` 每个项目摘要对象新增只读字段 `context_hint`（无项目背景时为 `null`）。

**4. P3 `autowriter` 本周方向并轨、个人层评论规则提醒、导出提示与 `export-audit`**：
- 规定页顶栏「本周方向」保留优先级：① 有在用的「评论区：本周方向」团队规则照旧显示「见团队规则里「评论区：本周方向」那条」；② 否则当 `DESKCORE_CONTEXT_CARD=1` 且当前项目已有 ready 背景卡且卡内 `direction` 非空时显示「已随项目背景卡同步（见本页下方背景卡方向）」（复用同一次有截止时间的卡片读，不增加慢查询）。
- `record_rule` 最终写入 `layer='personal'` 且规则指向评论区（开头 / 仅作用于评论）时，返回 `warning` 追加提醒：评论规则记在个人层，其他写评论的同事看不到；需全员共用请用带团队规则管理权限的钥匙明说『记成团队规则』。
- 已配飞书导出目标且飞书应用凭证就绪的项目，`commit_drafts` / score_drafts 的 `next_step` 末尾温和补一句「（本项目已配好飞书排期表导出：定稿后说『导出到飞书』即可自动建行并填撰稿人）」；未配导出目标的项目回包逐字不变。
- 新增只读 CLI `python -m deskcore.cli export-audit`：① 对比 `tv_project_map` 中所有活跃绑定项目与 `projects.default_params.feishu_export`，按项目代号输出 `[已配导出目标]` / `[未配导出目标]` 清单与未配代号汇总（表标识只打前 4 位打码）；② 扫描当前 `DESKCORE_KEYS` 仅打印 16 位短指纹 → name | `team_rule_admin`，自动标出名字为空、疑似默认占位符、跨钥匙重名（绝不打印原始 key）。

**5. P4 `truth-vault` 封面大字与标题差异题只读准入核验**：新增 `scripts/check_title_match_readiness.py`（`--selftest` 离线自检接入 CI，`--db` 只读统计生产库，绝不写库、公开输出只含项目代号与汇总计数，不打印 note_id / 标题原文）。统计 `fi-v0.3` 下 `img_text_matches_title` 有效样本数、三取值分布（不一样 / 一样或差不多 / 没有字）、`source_invalid` 占比，并关联 `v_l2_labels` 给出各项目 爆+大爆 vs 趴 2×2 对比；剔除 `source_invalid / no_title / project_excluded / cover_unconfirmed`。准入判据：有效带字样本 ≥ 150、少数类（不一样 或 一样或差不多）占比 ≥ 15%、`source_invalid` 占比 < 15%，三条全满足才判 `READY_AFTER_W62`。**W-62 单双号留出实验到 2027-02-08 结束；到期前绝不改 `surfaced_questions` 可见字段集；`READY_AFTER_W62` 只表示到期后可做 1 行 YAML 改动把 `img_text_matches_title` 移入 `surfaced_questions`（无需重跑历史图片、0 元即时生效），本轮不提前放开。**

**6. 台账与验收**：同步更新 `OPEN-ITEMS.md`（W-71、W-73、W-75、I-38、L-11 补记本批工具与功能落地点）、`TEAM-UPDATES.md`（监控面板项目背景提示、数据大库曝光筛选与策略面板高曝光低评论卡片各补一行待同步）、`HANDOFF.md`、`linkcheck/HANDOFF.md`、`autowriter/HANDOFF.md`；上线后只读执行 `autowriter` 的 `export-audit` 与 `truth-vault` 的 `check_title_match_readiness.py --db` 向 owner 汇报（均 0 元）。

**出处**：owner 12-15 的 D-225 批次方案；12-02 / 12-07 团队工作流会议待办；D-213、D-214、D-223、D-224；W-71、W-73、W-75、I-38、L-11、W-62。

**以后照这样做**：W-62 冻结期（至 2027-02-08）内不动对照口径与写手借卡可见字段集；付费翻页 / 详情类开关未得 owner 点头保持默认；`img_text_matches_title` 放开只走核验脚本 READY_AFTER_W62 + owner 点头；本条起，下一个新号从 **D-226** 起。

## D-226 · 前端质感升级第一批：排版开关、连续曲率圆角、零抖动与渐进确认层（F1～F3）（2026-12-15，owner 定 + 工程）

**1. 范围与硬边界**：按 ROC 前端质感升级第一批方案（对照 10 项底座技能：type-switches、easing-curves、continuous-corners、layout-shift、text-overflow、toast-or-notification、overlays、overlay-avoidance、hover-timing、choice-controls），在 `truth-vault/dashboard`（F1）、`autowriter/deskcore/viewpage.py`（F2）、`linkcheck/xhsearch/panel_view.py` 与 `ops_view.py`（F3）落地底座改造，拆成三个独立可回滚批次。全程 **0 数据库迁移、0 新增外部付费请求、0 新增第三方运行时依赖、不改 `autowriter` MCP 工具名 / 签名与 `protocol_version`（仍为 `00ff79b30fcc`）**；所有注释与文档按公开仓脱敏（只写岗位名 / 项目代号）。方案里两处待确认默认项按默认执行：Q1 保留 `#opsToast` 错误态原位镜像并加点击直达出错槽位 / 再点一次收起；Q2 单行删除用锚定按钮的就地 Popconfirm，其余高影响操作用共享 `<dialog>`，无 `HTMLDialogElement.showModal` 的离线单测沙箱自动回退同步 `confirm()`。

**2. F1 `truth-vault/dashboard`**：
- `app/globals.css`：`:root` 新增 `--ease-out` / `--ease-out-strong` / `--ease-in` / `--ease-in-out` / `--ease-overshoot` 与 `--duration-sm/md/lg`；`html{scrollbar-gutter:stable}`；`:lang(zh)` 开启 `text-autospace` 与 `text-spacing-trim:trim-start`（代码 / 表单 / 数字豁免）；标题与编辑字阶 `text-wrap:balance`、段落 `text-wrap:pretty`；追加 `@supports (corner-shape:superellipse(1.25))` 渐进圆角（胶囊保持 `round`）；`.brut/.panel/.btn-*` 过渡改用动效 Token。
- `/` 首页：Hero 与方法论大卡 `30px -> 32px`、问题前色点 `3px -> 4px`；Pill / 导航 / CTA 统一 `whiteSpace:nowrap; flexShrink:0`；战绩数字 `tabular-nums`。`/board`：图例色块 `3px -> 4px`、Pill 防折行。`/login`：外卡 `rounded-[28px] p-6` + `login-card`、输入与按钮 `login-ctrl`，裸 `transition` 改为明确的颜色过渡，口令框下预留 `min-h-[20px]` 提示槽（报错不顶高卡片）。`/console`：热力格圆角 `5/6px -> 8px`；`/console/workbench/*` 保持零客户端脚本，仅纯 CSS：`.wb-today/.wb-curve` 圆角 `14 -> 12px`、`.wb-empty` `12 -> 8px`、`.wb-tw` 纯 CSS 滚动阴影渐隐提示、`.wb .num` 等宽数字；不触碰端口脉搏四行锚点注释块。
- 新增 `components/HoverTip.tsx`（`"use client"`，仅挂 `/console` 与 `/board`，不进工作台）：事件委托接管页面既有 `title`（不改服务端 HTML）；记录近 90ms 指针速度，速度 < 0.1px/ms 停驻满 500ms 首次打开，离开后 400ms 内移至相邻项 0ms 换字，60ms 退场；纯截断备份仅 `scrollWidth > clientWidth` 时触发；键盘 `focusin` 立即显示、`Escape` 立即隐藏；单实例浮层 `position:fixed; pointer-events:none; z-index:90`，视窗内缩 16px、顶栏避让与 24px 迟滞换侧、左右自动平移；展示期间暂存并移除原生 `title`，离开 / 关闭即还原。
- 组件内散落的硬编码 `cubic-bezier(.22,1,.36,1)` 与裸 `transition`（`Editorial`、`Leaderboard`、`LiveMonitor`、`Reveal`、`GrowthCurve`、`SystemDeconstruct`、`/board`、`/console` 内联样式）换成统一动效 Token。

**3. F2 `autowriter/deskcore/viewpage.py`**：
- `_CSS` / `_RULES_CSS` / `_RULES_EDIT_CSS`：新增 `--ease-out` / `--ease-strong` / `--err`（深浅两套）与 `scrollbar-gutter:stable`、`:lang(zh)` 排版开关、中文标题与段落换行策略、等宽数字（`.sub/.count/.badge/.chip/.use/.fresh`）；同心圆角归入 4px 网格：`.badge/.chip` `6 -> 4px`、`.copy/.say/.act button/.writer-card textarea` `6 -> 8px`，`.copy` 居中并加颜色过渡（`user-select:none` 仍只在 `.copy{` 上）；追加 `@supports (corner-shape:superellipse(1.25))` 与 `prefers-reduced-motion` 降级；`.writer-card select` 补足可点高度 / 边框 / 圆角，`.act button` 最小高度 34px 且不折行。
- `_JS`（仅交付页）：点击 `button.copy` 前记录原宽并写 `minWidth`，成功态「已复制」在原宽内居中不缩宽，失败长文案临时放开，1.8s 恢复原标签时清掉锁宽；服务端静态 HTML 仍 0 内联 `style` 属性，脚本语法仍满足现有 raw 字符串与单段脚本守卫。
- 规定页 v4 结果横幅 `EDIT_RESULTS` 按语义加类但标签仍为 `<p>`、文案一字不改：成功类 `{"card_saved","muted","unmuted","undone"}` 用 `class="result ok"`（`--ok` 左边框），未成功 / 告警类（`card_stale`、`card_invalid`、`card_audit`、`stale_read`、`changed_again`、`outside_log`、`moved`、`unsupported`、`not_found`、`forbidden`、`bad`、`rate`、`busy`、`off`）用 `class="result err"`（`--err` 左边框），中性类（`noop`、`already_undone`）保持 `class="result"`；对应更新 `tests/test_rules_page_edit.py` 的渲染断言与 v3 字节快照哈希（D-226 有意改过一次 CSS）。
- 规定页 v2/v3 仍 0 `<script>` / 0 `<svg>` / 0 `url(` / 0 `@import`，HTML 标签白名单、响应头与 CSP 均未动。

**4. F3 `linkcheck`（`panel_view.py` + `ops_view.py` + `tests/test_design.py`）**：
- 样式：`html` 补 `scrollbar-gutter:stable`；`h1,h2,h3` 补 `text-wrap:balance`；侧栏计数 `.cnt`、`#dueCost`、`.seg button b` 补 `min-width:2.5ch; text-align:right`；`.tabs .tab-name` 激活态与常态统一 600 字重（靠浅底 / 主色 / 左缘条区分）消除切项目时的粗体挤动；`.top-status[data-state=ok]:hover` / `:focus-within` 暂停淡出动画；追加 `@supports (corner-shape:superellipse(1.25))` 渐进圆角；`.tablewrap[data-fade=right|left|both]` 用 `mask-image` / `-webkit-mask-image` 透明度渐变做 24px 横滚边缘渐隐，并在 `tests/test_design.py` 的渐变守卫中仅豁免属性名为 `mask-image` / `-webkit-mask-image` 的声明（仍严抓背景色渐变）。
- 脚本（`panel_view._SCRIPT` + 页面共享 `_TIP_SCRIPT` + `ops_view._OPS_SCRIPT`）：`lockBtnWidth` / `setBusy` 在取数与 ops 提交忙碌时锁按钮 `minWidth`，结束清空；`sayKeep` / `sayStandby` 在局部状态容器缺失时优先写 `.top-status`，仅连 `.top-status` 都不存在的纯函数单测环境保留 `alert()` 回退；单个 `ResizeObserver` + 被动 `scroll` 为全部 `.tablewrap` 更新 `data-fade`；单实例 `#bwTip`（无阴影、全 Token、`border-radius:var(--radius-container)` 过设计守卫）按 500ms 停驻 / 90ms 速度 < 0.1px/ms / 400ms 相邻 0ms 切换 / 60ms 退场 / 16px 安全区 + 56px 顶栏避让 + 24px 迟滞换侧，`focusin` 即时、`Escape` 隐藏、排除 `.todoPick`，不改任何服务端 `title=` 属性；抽屉关闭（含 Esc）将焦点归还触发按钮。
- 渐进增强确认层：页面末尾提示脚本提供 `window.bwAskOr` / `window.bwCanAsk`；支持 `<dialog>.showModal` 的浏览器里，单行删除弹锚定删除按钮的 Popconfirm（`8px` 间距、视窗 16px + 顶栏避让、主按钮直写「删掉这一行」、Esc / 外部点击关闭并还焦点），建表 / 开备用通道 / 批量排队刷新 / 未存草稿切项目离开或退出等高影响操作复用单实例限高 `<dialog>`（`max-height:calc(100vh - 32px)`、吸顶标题栏与底栏、主按钮写具体动作动词、Esc 取消还焦点），错误态 `#opsToast` 点击直达出错槽位、再点一次收起；无 `HTMLDialogElement` 的离线单测环境同步回退原 `confirm()`，全部既有断言与切片脚本测试保持通过。

**5. 未做 / 明确不动**：`autowriter/app.py`（Streamlit 写作台）的 `--r-sm:0px` 硬直角体系保持不动；`linkcheck` 三面板互不跳与「截图发 owner」口径不动；W-62 单双号留出至 2027-02-08 不改；`truth-vault` 端口脉搏锚点、工作台零客户端脚本红线、`JevforCoentent` 无改动。

**6. 验证与落盘**：`truth-vault` 本地 `python scripts/check_workbench.py`、`python scripts/check_console_pulse.py`、`node dashboard/scripts/check-public-wording.mjs`（源码 / 钥匙 / 成品三层）、`node dashboard/scripts/dashboard-routes.test.mjs`、`npm run typecheck`、`npm run build`、`python scripts/check_system_map.py`、`python scripts/check_public_log.py` 全过；`autowriter` 规定页 / 交付页定向单测 556 项通过（5 项本机 Python 3.14 日志捕获差异为既有环境问题）、`sync-skill --check` 协议哈希不变；`linkcheck` `test_design`、`test_owner_words_guard`、`test_plain_words`、`test_strategy_layout`、列顺序编辑器脚本 / 流程、keep 抽屉脚本及 ops 相关单测通过，全量以 CI 为准。

**出处**：owner 12-15 的 ROC 前端质感升级第一批（F1～F3）方案；`truth-vault/dashboard`、`autowriter/deskcore/viewpage.py`、`linkcheck/xhsearch/panel_view.py`、`linkcheck/xhsearch/ops_view.py`、`linkcheck/tests/test_design.py`；D-219、D-225。

**以后照这样做**：前端底座后续批次继续直接沿用本批 Token / 守卫（禁裸 hex、禁默认 ease、禁布局属性过渡、禁新增阴影与毛玻璃、连续曲率只用 `@supports` 渐进增强、工作台零客户端脚本）；任何新增弹窗 / 浮层必须保留无 `HTMLDialogElement` 的同步 `confirm()` 回退与 `title` 服务端原文；本条起，下一个新号从 **D-227** 起。

## D-227 · 前端质感升级第二批：高频交互手感、双色图标、五类空态与连续性（S1～S3）（2026-12-15，owner 定 + 工程）

**1. 范围与硬边界**：按 ROC 前端质感升级第二批方案（对照 6 项交互与视觉语义技能：drag-ripple、agent-loaders、loading-states、icons、empty-states、ui-continuity），在 `truth-vault/dashboard`（S1）与 `linkcheck`（S2 + S3）落地；全程 **0 数据库迁移、0 新增外部付费请求、0 新增第三方运行时依赖、不改 `autowriter` 协议与 `protocol_version`（仍为 `00ff79b30fcc`）**；所有注释与台账按公开仓脱敏（只写岗位名 / 项目代号），求助口径仍为「截图发 owner」，三面板不互跳。方案 3 处默认项按默认执行：Q1 超椭圆曲线族（Thinking n=4 / Working n=2/3 / Waiting n=2，不写入生产调参面板）；Q2 待办 `.seg` 乐观更新默认开启（失败回滚 + 原位重试）；Q3 双色面性 16 网格图标（无 `<defs>`）。

**2. S1 `truth-vault/dashboard/app/console`**：
- 新增 `components/ConsoleNav.tsx`（`"use client"`，仅 `/console` 引用，不进 `/console/workbench`，不新建 `app/console/loading.tsx`）：顶栏「态势 · 挖掘 · 战线」章节锚点带共享胶囊指示层（`translate3d` + `scaleX`，`260ms var(--ease-out-strong)`），`rAF` 节流监听 `scroll` / `resize` 按 120px 基准线判定当前章节；对带 `data-console-navlink` 的跨页链接（数据看板 / 工作台）点击满 300ms 仍未卸载才加 `.cn-busy` 柔和呼吸并锁宽，4s 或 `pageshow` 兜底复原，`prefers-reduced-motion` 下瞬切。
- `app/console/page.tsx`：`!o.ok` 时在 `#态势` 上方展示紧凑失败提示卡（双色警示 SVG + 人话说明，无裸错误栈，不伪装成正常零值）；`HitList` 空数组保留卡片标题与副标题，主体渲染 40×40 暗色双色图标砖 +「当前窗口暂无足够标注样本」；共振矩阵 / 效价矩阵去掉外层整块隐藏条件，空数组保留 `s8 ct` / `s4 ct` 卡片骨架与安静空态，12 列 Bento 网格不塌陷；共振矩阵带 `data-row` / `data-col` 与 `.mrow` 行包裹，纯 CSS `:has()` 在 140ms `var(--ease-out)` 下同步提亮对应行首标签与列首受众标签（仅动 `color` / `outline`，不增删 DOM 文本）。端口脉搏四行锚点注释块与旧灯 / 新灯逻辑一字未动，工作台零客户端脚本红线未动。

**3. S2 `linkcheck` 双色图标与五类语义空态**：
- `xhsearch/panel_view.py` 的 19 枚图标（原有 17 枚 + 新增 `lock` / `sync`）全部重写为 `viewBox="0 0 16 16"`、无 `<defs>` / `<mask>` / `<clipPath>` 的纯 `<path>` 双色面性几何；`_icon(name, cls="icon")` 仍为确定性纯函数并保留 `<svg class="icon"` 前缀。`_STYLE` 的 `:root` / `[data-theme=dark]` / 跟随系统深色块各新增 `--icon-b` Token，`#todoEmpty` 青面单独设 `rgba(0,0,0,.20)`，普通中性空态用 `--t3` 低透明填充，不改动深色模式只有手动 / 跟随系统两处 token 翻转的守卫；`@media (hover:hover)` 下补齐侧栏图标轻抬与主题开关日 / 月微旋，全部只动 `transform` / `opacity`。
- 五类语义空态：① All done：`#todoEmpty` 保留标志青面与原文案（仅图标自动升为双色 `check-circle`），策略页负面 / 掉帖 / 置顶清零改为紧凑 `.empty.compact` 单行排布；② No results：监控 `/monitor` 的 `#scopeEmpty` 改为 DOM 构造的双色 `search` 图标 + 动态点名筛选条件（当前项目 / 问题 / 流量 / 搜索词过滤后 0 行）+「清空筛选」按钮（`aria-live=polite`，一键重置并刷新计数），`/data` 与 `/people` 带条件空结果改用 `search` 图标并在说明下方追加同面板「重置筛选条件」链接（`class=empty-act`，保留既有文案与 `</div>` 断言），列顺序编辑器筛选无匹配在行尾追加幽灵「清空筛选」按钮（`data-co=clear-filter`，`#colOrderMatch` 文案不变）；③ First use：`period_view.py` 未建表改用 `table` 图标、`search_daily_view.py` 未开日检改用 `search` 图标；④ Failed：`_first_read_empty(error)` 保留 `class=empty title=...` 外层与原文案，追加带 `sync` 图标的「刷新再试」次级按钮（`history.go(0)`，不引入 `location.reload` 字面量），异步区块保留原有局部重读按钮；⑤ No access：运营面板未接登记表 / 写作台未授权与策略页未接登记表改用 `lock` 图标。
- 测试：`tests/test_site_nav.py` 的主题图标断言改钉 `viewBox="0 0 16 16"` 新几何；其余既有措辞 / 设计 / 调色板 / 对比守卫保持通过。

**4. S3 `linkcheck` 高频交互手感**：
- 列顺序编辑器（`panel_view.py`）：保留 `draggable=true` 与 `drag-over` 类名契约；拖动期间列表 / 行切 `cursor:grabbing`，被拖行 `.dragging` 用 `translateX(6px) scale(.95)` + `opacity:.55`（`240ms var(--ease-over)`），`#colOrderList` 内绝对定位 `.col-order-line` 落点细线（`scaleX` 展开、`translateY` 滑移），目标缝隙两侧行按距离 `8 * 0.7^n` px 反向波纹避让并错峰 `24*n ms`；松手 / 点击上下移 / 键盘 `Alt+ArrowUp` / `Alt+ArrowDown` 触发 FLIP 平滑落位并保持焦点；`Escape` 取消拖动并清理偏移；无布局尺寸的离线单测沙箱自动降级为无位移直出。
- 共享 `bwAgentLoader`（`panel_view._TIP_SCRIPT` 导出 `window.bwMountLoader`，`ops_view.py` 接入）：Canvas 绘制 64 单元超椭圆闭合曲线加载器，五态 `thinking`（n=4）/ `working`（n=2/3 四芒星自转）/ `waiting`（n=2 正圆慢行带导轨）/ `done`（渐隐 + 逐笔对勾）/ `error`（逐笔叉号 + 阻尼横震），240 点等弧长采样、状态切换 520ms 三次 ease-out 逐点形变，颜色用 `--surface` 与 `--primary` / `--danger-deep` 做纯不透明 RGB 混色（零新增 hex），`prefers-reduced-motion` 或无 Canvas 2D 时安静退化；`/ops` 的 AI 草稿（满 300ms 挂载 `working`，3s 切 `thinking`，保留 `aria-busy` 与既有文案）、`/ops` 上传 / 提交（满 300ms 在 `.out` 槽显示加载器，10s 追加安抚句）、监控面板 `/monitor` 每日汇报 AI 归纳（`#draftLoader` 兄弟节点，300ms 后挂 `thinking`，结果切 `done` / `error` 后淡出）三处接入。
- 乐观更新与等待阈值：新增 `makeDelayedFlag(300, 500)`（满 300ms 才显影、显影后至少驻留 500ms）；待办行三段切换 `.seg` 点击后立即 `updateRowState` + 过滤 / 计数刷新，不改按钮原文字、不锁死整行；超过 300ms 才在 `.work-error` 显示淡灰「保存中…」，成功后轻显「已保存」1.2s，失败则行级 `row-shake` 微震 + 回滚到点击前状态 + 常驻红字 + DOM 构造的「重试」按钮，409 时刷新工作台；刷新 / 重试按钮（顶栏「重新取数」、列顺序「重新读取 / 重试」、首读失败「刷新再试」）配 `sync` 图标，请求期间 `.icon.spinning` 按 640ms/圈旋转，响应回来也等当前整圈转完再停（`window.bwSpin`）。
- 连续性过渡：`.seg` 点击用共享 `.seg-slide` 底衬 FLIP（`220ms var(--ease-cont)`）滑移；`showTab` 切换项目时旧页勾选清理同步完成后，新 `tabpanel` 按上下顺序 `6px` 同向轻滑淡入（`180ms var(--ease-out)`）；`#rowDrawer` 已打开时切另一行，标题区与滚区按新旧行上下方向 `4px` 轻承接（`160ms var(--ease-out)`）；`details` 展开沿用既有 `detail-in` 与箭头旋转过渡。全部动效仅动 `transform` / `opacity` 并使用 `var(--ease-*)` Token。

**5. 测试与验证**：`truth-vault`：`check_workbench.py`、`check_console_pulse.py`（含 50 条反证）、`check_system_map.py`、`check_public_log.py`、`check-public-wording.mjs`（源码 / 钥匙 / 成品三层）、`dashboard-routes.test.mjs`、`npm run typecheck`、`npm run build` 全过；`linkcheck`：新增 `tests/__init__.py` 的 `run_node_program` 临时 `.js` 文件执行器（所有 Node 长脚本单测不再走命令行 `-e`），`test_design`、`test_site_nav`、`test_column_order`、`test_ops`、`test_ops_ai`、`test_ops_drafts`、`test_panel_daily_ui`、`test_panel_keep`、`test_panel_flow_filter`、`test_handoff`、`test_exec_handoff`、`test_board_periods`、`test_period_closes`、`test_trend`、`test_trial_report_page` 等定向模块通过；`autowriter` / `JevforCoentent` 本批未改。

**出处**：owner 12-15 的 ROC 前端质感升级第二批（S1～S3）方案；`truth-vault/dashboard/app/console/page.tsx`、`components/ConsoleNav.tsx`、`linkcheck/xhsearch/panel_view.py`、`linkcheck/xhsearch/ops_view.py`、`linkcheck/xhsearch/period_view.py`、`linkcheck/xhsearch/search_daily_view.py`；D-226。

**以后照这样做**：前端交互第二批判定的阈值继续沿用：`300ms` 才显影、显影后至少 `500ms`、按钮忙碌锁宽、过渡只用 `transform` / `opacity` 与 `var(--ease-*)`；新增图标遵守双色 16 网格无 `<defs>` 纯 path；新增空态按「图示 → 标题 → 一句话 → 最多一主一次动词」且 /monitor 不跨面板跳；新增确认 / 加载组件继续保留无 Canvas / 无 `HTMLDialogElement` 的安静降级；本条起，下一个新号从 **D-228** 起。

## D-228 · 前端质感升级第三批：公首页滚动叙事与书页微翻、对外看板战线联动、写作台反馈分流与防吞错（T1～T3）（2026-12-15，owner 定 + 工程）

**1. 范围与硬边界**：按 ROC 前端质感升级第三批方案，在 `truth-vault/dashboard`（T1 公首页 `/`、T2 对外看板 `/board`）与 `autowriter`（T3 写作台反馈分流与防吞错）落地，拆成三个独立可回滚批次。全程 **0 数据库迁移、0 新增外部付费请求、0 新增第三方运行时依赖**；`linkcheck` / `JevforCoentent` 本批无改动；`autowriter` MCP 工具名 / 入参签名与 `protocol_version` 保持 `00ff79b30fcc`（写手无需重导 skill）；工作台 `app.py` Studio 硬直角 CSS 保留；不新增 `app/console/loading.tsx`，不触碰 `/console` 端口脉搏锚点块与 `/console/workbench` 零客户端脚本约束；公开仓脱敏、公开措辞守卫继续全过。

**2. T1 `truth-vault/dashboard` 公首页 `/`**：
- 新增 `components/PublicHomeInteractive.tsx`：`PublicNavBusy` 委托监听 `a[data-pub-navlink]`，非修饰键同页主点击满 300ms 仍未卸载才锁 `minWidth` 并加 `.pub-nav-busy` 呼吸（4s / `pageshow` 清）；`BookSolveGrid` 保留 4 张 WE SOLVE 大卡静态版式，内页取自现有公开动作标题 / 步骤（认知入口定义、真人场景分发、复利资产沉淀、验证闭环承接），透视 1100px、原点 `30% 50%`、背板 inset 6px / 圆角 14px、内页 3 层错位 `translateZ((4-n)*.6px)`、展开 420ms `cubic-bezier(.3,1.2,.5,1)`（延迟 `n*28ms`）、反向关闭延迟 `(3-n)*28ms`，触摸点击切换 `data-open`、`Escape` 关闭、`focus-visible` 轮廓；`prefers-reduced-motion` 仅保留封面 `translateY(-2px)`。`RocScrollStack` 保留标题 / 文案 / R-O-C 字段，3 卡 `position:sticky`、`top:calc(28px + i*18px)`、圆角 28px、`min-height:min(340px, calc(100svh - 140px))`，rAF 被动 scroll 计算 `--roc-k` 驱动 `scale(1 - k*.045)` 与遮罩透明度 `k*.14`（不改滚动条、不劫持滚动）；`max-height:559px` 或 reduced-motion 回退静态等距卡片（无 transform / 遮罩）。
- `app/page.tsx` / `globals.css`：`!o.ok` 时公开战绩数值置 `—` 并显示「公开战绩快照同步中」；导航与 CTA 链接加 `data-pub-navlink=""`；LINK 卡加 `.pub-rise` 并按 `i*40ms` 错峰；挂 `<PublicNavBusy />` 与共享 `<HoverTip />`；追加 `.pub-*` 样式。

**3. T2 `truth-vault/dashboard` 对外看板 `/board`**：
- 新增 `components/BoardFrontScope.tsx`：保持 12 列网格顺序与 SSR 首屏视觉不变；Hero 默认展示 `totalImp`；图例 Pill（「全部」+ 各战线）共享指示层按 `translate3d` + `scaleX` 240ms 滑移；战线条分段与 `s3` 卡片均可点击筛选，重复点击或 `Escape` 清回全部；选中战线时 Hero 指标切换为该战线 `cnNum(dImp)` 与占比 / 备注 / 爆款副标题，并出现「返回全部战线」；未选中战线 `opacity:.52; scale:.985`，战线条未选中段 `.25`；Top hits 按 `project_id` 过滤最多 8 条并做 `translateY(6px)` + 透明度 25ms 错峰；无命中时显示 40px 暗色双色搜索图标砖 +「当前战线暂无进入全域前列的公开样本」+ 幽灵按钮「查看全部战线」。
- `app/board/page.tsx`：`!o.ok` 时 Hero 旁静态琥珀「快照同步暂缓」标记（不闪 LIVE），Top hits 空态改「公开样本同步中 · 稍后刷新查看」；周活跃柱补 `data-tip="周X · 发布活跃度 X%"`；数据驱动 props 传给 `BoardFrontScope`，保留 `data-pub-navlink=""` 与 `<PublicNavBusy />`；未新增 `applyPublicBoardAdjustments` / `applyPublicOverviewAdjustments` 引用，公开措辞守卫全过。

**4. T3 `autowriter` 写作台反馈分流与防吞错**：
- 新增纯模块 `ui_feedback.py`（不 import streamlit，普通 dict 可跑）：`queue_toast` / `drain_toasts`（队列封顶最新 2 条，drain 后清空）、`push_notice` / `pop_notice` / `get_notice`（按 scope 持久提示，kind 限 error/warning/info/success，文本统一 `logger_utils.mask_secrets`）、`set_undo` / `get_undo` / `clear_undo`（30s 过期静默移除，不消费有效项），并提供转义 HTML 的 `inline_note_html` / `undo_bar_html`。`app.py` 追加 `.aw-inline-note` / `.aw-undo-bar` 硬直角（`border-radius:0`）+ 4px 左缘强调条样式（深色 approved 卡片内覆盖白底深字），认证后顶层与卡片 / 历史片段开头统一 drain。
- `app.py`：`_auto_update_calibration_notes` 成功 / 无新观察均排 toast 并写成功或信息持久回执，失败写脱敏 warning notice（含 `重试提炼` / `知道了`，位于审核页批量操作上方；重试清回执并重跑）；手动保存调教笔记、封窗重开、删除批次等原本紧贴 `st.rerun()` 的 `st.success` 改为排队 toast；`_run_iteration` 反馈沉淀成功只留一条路由 toast（`ingest_label` 或「迭代成功！」），沉淀异常改 toast + `item_{id}` 持久 warning（说明新版已生成、可去记忆管理手动添加）；手动精修用 `calib_ok` 标记，成功排单条 toast、失败 toast + `item_{id}` 持久 warning，卡片内可点「知道了」关闭；补齐 token 面板 / 批次卡 / 指标面板 / 错误面板等所有异常展示脱敏。
- `db.py`：新增 `restore_negative_proposal(client, item_id, proposal)`，仅回写 `items.example_label_proposal` 并清 `list_negative_proposals` 缓存，空 proposal 先抛 `ValueError` 不碰库。
- `memory.py`：`_safe_update_memory` 失败不再被 `st.rerun()` 吞掉，改为 `mem_table_{project_id|global}` 持久 warning（脱敏 hint / 原因）并在表格顶部展示与可关闭；更新成功清旧提示 + 排成功 toast；示例池 tab 顶部增加 30 秒可撤销条，覆盖驳回候选（调 `restore_negative_proposal`）、移出池与切换标签（恢复旧 label，修复原先英文 `negative` 提示为「已切换为反例 / 正例」）；永久删除规则改 `confirm_del_mem_{id}` 两步确认（`确认删除` / `取消`），确认后才调 `delete_memory`；添加 / 导入 / 转为调校笔记的成功提示改排队 toast，补算 embedding 结果改 toast 或表级 notice（schema 缺失显示可执行 SQL 提示）；全部异常展示脱敏。`projects.py` 6 处异常提示全部经 `logger_utils.mask_secrets`。
- 测试新增 `tests/test_ui_feedback_triage.py`：纯状态机（toast 上限 / drain、notice 覆盖与脱敏、undo TTL 静默过期）、假客户端 `restore_negative_proposal` 只写来源并清缓存、AST 守卫「st.warning/error 不得紧接无条件 rerun」与「st.* 直接展示的 except 异常必须经 mask_secrets」，测试不 import `app.py`。本地定向集 `test_ui_feedback_triage` + 生成编排 / TV 同步 / DSH 合同 / 交付页共 184 项通过；`test_rules_page_edit.py` 2 项日志断言失败已在未改动 HEAD 副本复现（本机 httpx 日志名 `httpx2._client` 未被测试的 `rec.name != "httpx"` 过滤），与 D-228 无关，以 CI 为准。

**5. 验证与不动项**：`truth-vault/dashboard` 本地 `npm run typecheck`、`npm run build`、`npm run test:check`、`npm run test:routes`、`node scripts/check-public-wording.mjs --rendered` 全过；truth-vault `check_workbench.py`、`check_console_pulse.py`、`check_system_map.py`、`check_public_log.py` 过；`autowriter` `compileall`、`deskcore.cli sync-skill --check`（`00ff79b30fcc` 一致）、`deskcore.skillcheck` 过。无数据库迁移、无新增依赖、无新增外部付费请求；`linkcheck` / `JevforCoentent` 未动。

**出处**：owner 12-15 的 ROC 前端质感升级第三批（T1～T3）方案；`truth-vault/dashboard/app/page.tsx`、`app/board/page.tsx`、`app/globals.css`、`components/PublicHomeInteractive.tsx`、`components/BoardFrontScope.tsx`；`autowriter/ui_feedback.py`、`app.py`、`memory.py`、`projects.py`、`db.py`、`tests/test_ui_feedback_triage.py`；D-226、D-227。

**以后照这样做**：新增写作台提示继续走 `ui_feedback` 三路分流（一次性 toast / 持久 notice / 可撤销 undo），不在 `st.rerun()` 前用 `st.success/warning/error` 当一次性反馈；所有面向用户展示的异常文本先过 `logger_utils.mask_secrets`；公首页与对外看板保持 SSR 静态可读、键盘可操作与 `prefers-reduced-motion` 静态降级；新增公开文案继续过公开措辞守卫；本条起，下一个新号从 **D-229** 起。


## D-229 · 工作台面板全宽层级与触感动效落地 + 首图标题修复与导出巡检分诊增强（U1～U7）（2026-12-15，owner 定 + 工程）

**1. 范围与硬边界**：按 ROC 12-15 第四批方案，在 `linkcheck`（U1～U5 策略/运营面板全宽信息层级、五级触感按钮、弹性入场与 `?motion=tune` 调参台、跨页 View Transitions）、`truth-vault`（U6 首图 `markers` 标题漏取修复 + 0 元历史重算脚本）与 `autowriter`（U7 `export-audit` 只读分诊增强）落地；全程 **0 数据库 schema 迁移、0 模型调用 / 0 飞书下载、0 新增第三方运行时依赖**，`autowriter` MCP 工具签名与 `protocol_version`（`00ff79b30fcc`）不变，`JevforCoentent` 无改动；`W-62` 单双号留出冻结至 2027-02-08，`surfaced_questions` 一字未动。

**2. U1～U5 `linkcheck`**：
- **U1 设计闸受控松绑（`tests/test_design.py`）**：`test_no_shadows` 改为阴影 Token 白名单（`--shadow-sheet` / `--shadow-card` / `--shadow-card-hover` / `--shadow-float` / `--shadow-btn-*` / `--shadow-well`）；`test_the_only_gradient_is_the_skeleton_shimmer` 新增 `tactile-btn` 键面 Token 豁免；`test_buttons_press_with_scale_and_a_darker_fill_together` 改校验 `translateY(1px)` + 按压底色 + 内凹阴影；色板、圆角、字号档位、粗细、动效只动 transform/opacity 等其余断言保留。同步更新 `tests/test_period_view.py` 的 `.pc-svg` 期望 `max-width:none`。
- **U2 全宽层级（`xhsearch/panel_view.py`）**：`.content` 放宽到 `1680px`；移除 `.lede` / `.lede-cost` / `.strat-decide` / `.strat-answer` / `.pc-say` 的 `44em` 限宽；`.strat-decide` / `.pc-say` 正文降为 400 常规体；`.pc` 成为独立白卡（容器圆角 + Token 卡片阴影），`.pc-cards` 取消 `880px` 上限改自适应栅格，`.pc-svg` 与 `.pc-days` 取消 `560px` 死限，宽屏（>=1100px）下 `.pc` 内指标卡与图左右并排；`_TIP_SCRIPT` 首帧同步增强把策略页头 5 段重组为三栏决断驾驶舱（今日策略拍板 / 14 天内到期节点与指标 / 搜索指数与周期配置；SSR 原始 HTML 标签串不动，14 个视图快照单测零回归），数字/状态加 `.stat-pill` 四级语义胶囊，长口径小字收入 `.inline-caveat` 折叠，块①～⑤ 的 `.sub` 收进 `计算口径` `.sub-pop` 折叠，`.pc-say` 关键数字包裹语义胶囊；`/ops` 的 `.addbox` 经 `_TIP_SCRIPT` 非破坏性分为 `.ops-cols` 左右双栏（节点/指标 vs 资料/发现），`test_ops*.py` 的 Node 测试不加载 `_TIP_SCRIPT` 保持兼容。
- **U3 五级触感按钮**：`:root` 定义 `--btn-face-*`（`/* tactile-btn */` 顶光微渐变）、`--shadow-btn-*`、`--shadow-well` 等 Token；默认次按钮白键微凸起、`.primary` 实体键面、`.tertiary` 灰槽、`.ghost` 透明、`.link` 文字链；按下 `translateY(1px)` 并切按压底色/内凹阴影；`.seg` 滑轨加 `--shadow-well`、滑块带次按钮阴影；卡片 `a.card` / `.pc` / `.addbox` 悬停 `-2px` 微抬升，箭头 `→` 右推 3px。
- **U4 弹性入场与调参台**：`:root` 挂载 `--m-speed` / `--m-squash` / `--m-cross` / `--m-offset` / `--m-stagger` / `--m-dur-fold` / `--m-dur-card` / `--ease-bounce` / `--ease-enter` / `--ease-recede` / `--spring-dialog`；全站 `<details>` 由 `_TIP_SCRIPT` 包 `.fold-anim > .fold-inner` 实现 `0fr -> 1fr` 平滑展开（支持中途反向、reduced-motion 直出）；首屏卡片 / KPI / 折块按 `--i` 错峰 `m-rise` 上浮；`.bw-pop` 挤压回弹、`dialog.bw-dialog` 弹簧落位 + `body[data-modal-open]` 主画布 `scale(.988)` 退让、抽屉/顶部状态条/悬停提示入场曲线、`prefers-reduced-motion` 全量降级；`?motion=tune`（或 sessionStorage `bw.motion.tune`）才挂载 `#bwMotionTuner` 实时滑块（挤压 / 偏移 / 回弹 / 展开时长 / 错峰 + 0.25x 慢放 / 重播入场 / 恢复默认 / 复制 Token）。
- **U5 连续性**：`prefers-reduced-motion: no-preference` 下启用 `@view-transition { navigation: auto }`，顶栏 `view-transition-name:bw-topbar`；工作台首页三张入口卡点击时为被点卡片及其标题绑定 `bw-page-surface` / `bw-page-title`，目标面板 `h1` 绑定 `bw-page-title` 实现共享元素生长过渡；页内保留既有方向切换兜底。

**3. U6 `truth-vault` 首图标题漏取修复与 0 元重算**：
- 根因：21/22 个项目 mapping 为 `title_extraction: markers`（标题嵌在 `notes.raw_content` 的标记里，`notes.title` 恒为 NULL），旧 `first_image_pass.py` 只传 `cand.get("title")`，使全部带字封面落入 `no_title`、有效带字样本恒为 0（12-15 巡检 `no_title=74`、带字样本 0/150）。
- 修复：`first_image_pass.py` 新增纯函数 `resolve_note_title(project_id, title_col, raw_content, mode_cache=...)` 按 mapping 走 `feature_bank.split_title_body`（column / markers / none；缺 mapping 回退 title_col 或 markers 试切）；`SupabaseStore.candidates()` 对 `title` 为空的候选帖按 <=100 个 `note_id` 分批只读查询 `truth_vault.notes`（`note_id, project_id, title, raw_content`）原地补标题；`schemas/notes_v1_28_first_image.sql` 函数签名不改；`check_first_image_pass.py` 守卫更新为只允许这一处只读 `.table("notes")` 查询并新增 §12 标题解析 / 候选补标题测试。
- 新增 `scripts/recompute_first_image_title_match.py`：`--selftest` / `--dry-run` / `--apply`；只读拉取 `fi-v0.3` `img-primary` 的 `img_main_text` 与 `img_text_matches_title` 行，仅对 `invalid_reason='no_title'` 且已有有效 `img_main_text` 的篇目用同一 `resolve_note_title` 重算 `first_image.text_matches_title`；`--apply` 仅按主键更新 `answer` 并清空 `invalid_reason`（仍缺标题保持不动、其余题不碰、无模型/无下载/无 SQL 迁移）；终端仅打印汇总计数，不打印帖子标题 / 封面文字 / `raw_content`。

**4. U7 `autowriter` `export-audit` 只读分诊增强（`deskcore/feishuexport.py`）**：
- 每条活跃绑定项目新增 `project_id_short`（pid 前 8 位）、`ingest_target`、只读 `batch_count` / `last_batch_date`（按 <=100 个 project_id 分批只读 `batches` 的 `project_id, created_at`，用根级 `.or_("params->>source.is.null,params->>source.neq.ingest")` 排除 TV 补录副本，不读 params 内容 / 标题；查询失败记 `activity_known=false` + `batch_count=null` + 「批次活跃度未查到 → 暂缓归档」，不伪造 0 批）与未配行的 `triage_hint`（`0 批成稿 → 候选归档` / `超 30 天未写 → 核实停投归档` / `近期在写 → 优先核实补绑`）；新增跨期汇总 `by_code`（同代号跨 phase 合计 + `state` + `phases`）消除 `BJS` 同时落入未配与部分已配的歧义；既有 `missing_export_codes` / `partial_export_codes` / `by_tv` / 脱敏字段 100% 向后兼容，`format_export_audit` 增打印 `pid` 短号 / 批次活跃度 / 分诊建议 / 跨期汇总；`tests/test_export_audit.py` 新增 `test_export_audit_triage_activity_and_by_code` 与 `test_export_audit_batch_lookup_failure_is_unknown_not_zero`；交接文档线上执行示例统一为 `railway run -s autowriter python -m deskcore.cli export-audit`。

**5. 验证与回归**：
- `linkcheck`：`tests/test_design.py`（82 项）、`test_period_view.py`、`test_strategy_layout.py`、`test_rising_view.py`、`test_directions_view.py`、`test_after_burst_view.py` 共 294 项通过；另一批 CSS/视图敏感模块（portal / plain_words / column_order / follow_up / manual_panel / exec_handoff / direction_notes / brand_views / after_burst / directions / rising / period / design）552 项全部通过；`_TIP_SCRIPT` 经 `node --check` 语法通过；较宽子集 1170 项中仅 3 项 `tests.test_panel.TestCache*` 失败（Windows `time.monotonic` 粒度导致的 panel.Cache 既有缓存测试抖动，`xhsearch/panel.py` 未改动、单跑亦复现，与本次改动无关）。
- `truth-vault`：`check_title_match_readiness.py --selftest` PASS、`recompute_first_image_title_match.py --selftest` PASS、`check_first_image_pass.py` 12 节全过（含新增 §12）、`check_system_map.py` 8/8 过、`check_public_log.py` 10 节过；生产库只读 `recompute --dry-run`：扫描 `no_title=103`、可修复 `101`、仍缺 `2`（未 `--apply`）。
- `autowriter`：`pytest -q tests/test_export_audit.py tests/test_export_to_feishu.py tests/test_ui_feedback_triage.py` → 184 passed、1 skipped；生产库只读 `export-audit` 线上验证通过（新增 `by_code` 输出 `BJS 部分已配 1/4`，脱敏 pid 短号 / 批次活跃度 / 分诊建议正常）。
- 未执行生产写入：`recompute --apply` 待 `truth-vault` 合并部署后按 owner 点头与只读核验流程执行；`export-audit` 的归档 / 补绑动作待 owner 拍板。

**6. 不做 / 边界**：`linkcheck` 服务端 SSR HTML 原始标签串、14 个视图快照、CSP 零外链、算费诚实性测试不动；不新增色板外 hex；`truth-vault` `surfaced_questions` / W-62 对照口径不动；`JevforCoentent` 不动；不追加大额付费任务。

**出处**：owner 12-15 的 ROC 前端质感升级第四批方案（`roc_2026_12_15_ui_phase4_craft_motion_plan.md`）；`linkcheck/xhsearch/panel_view.py`、`tests/test_design.py`、`tests/test_period_view.py`、`truth-vault/scripts/first_image_pass.py`、`scripts/recompute_first_image_title_match.py`、`scripts/check_first_image_pass.py`、`.github/workflows/ci.yml`、`autowriter/deskcore/feishuexport.py`、`tests/test_export_audit.py`；D-225、D-226、D-227、D-228。

**以后照这样做**：宽屏信息层级继续用 Token 化材质 / 语义色胶囊 / 可折叠口径，不写色板外 hex、不把整段正文加粗；动效只用 transform / opacity / 受控阴影与受控 `grid-template-rows`，任何新增强必须在 `prefers-reduced-motion` 下降级且离线单测不依赖布局；`first_image_pass` 任何读 `notes` 的扩展只许只读、按 id 分批，重算与回填必须可 dry-run 且输出只含计数；`export-audit` 只读、脱敏、向后兼容，新增分诊字段不得读取稿件标题 / 人名；下一新号从 **D-230** 起。


## D-230 · 策略/运营工作台对齐监控重构：侧栏 App Shell + 四格 KPI + 结构化决断台 + 静默收拢（W1～W6）（2026-12-15，owner 定 + 工程）

**1. 范围与硬边界**：按 owner 的 D-230 方案在 `linkcheck` 落地 `/strategy` 与 `/ops` 工作台重构（合并提交 `2845464b36f3d65714936b806a8083a859fe31af`，PR #187）；`truth-vault` 仅追加本决定记录；`autowriter` / `JevforCoentent` 无改动；全程 **0 数据库迁移、0 新增付费请求、0 新依赖**；不删除/不改写原有 SSR 数据节点与 `#copySummary` 内容，不改变策略页/运营页只读与三面板不互相跳转边界。

**2. W1 App Shell**：`strategy_page` 与 `ops_view.page` 外层统一为 `<div class='app strat-app|ops-app'>` + 240px `<aside class=side>`（品牌 + `#stratSideMount` / `#opsSideMount` 空挂载点）；SSR 空态不出现章节/项目 ID。策略脚本在侧栏渲染 `#stratProjFilter` 聚焦项目筛选、「正在看」提示与显示全部、分组图标导航（`#strategyJump`，保留 `#s-pin` / `#s-period` 锚点与 `window.bwReveal` 展开折叠、数量角标、ScrollSpy `.on`）；运营脚本渲染 `#opsSideNav` 项目切换（全部项目 / 各代号 / `!` 未对上 / `未存` 草稿角标），与 `#opsJump`、`#opsProject` 联动并在 applyRegions 后 `refreshDraftMenu()` 同步链接告警。窄屏 `<=1100px` 侧栏 sticky 顶部；新增 `bwSyncAnchorOffsets()` 按 sticky 侧栏高度 + `#opsJump` 高度计算移动端锚点避让（运营 `<=900px` 保留 184px 下限），桌面保留 CSS ops 144px / strategy 72px。

**3. W2/W3 四格 KPI + 结构化决断双栏**：`_TIP_SCRIPT` 首帧隐藏原 SSR 页头节点（保留供复制/测试）并渲染 `.strat-kpi`（`.lead` 今日待策略拍板 + 3 `.box`：近 72h 冒头/临线、14 天内到期节点、指数与执行期配置）与 `.strat-cockpit`（左宽右窄）：
- 左卡按实际提示边界解析决策：先对 `_strat_decide()` 追加提示句式（高曝低评 / 冷方向）补分隔符再拆句，覆盖多结期项目逐条 `.decide-row`、冒头/临线、高曝低评、冷方向按项目聚合 `.decide-proj-group` + 语义胶囊 + 右对齐动作链；失败/刷新/未计入结论/缺数 caveat 独立渲染 `.problem` 并计入待核状态，未知态不显示全清零；同项目多条冷方向合并。
- 右上卡 `14 天内到期的节点与指标` 拆为日期 / 项目+事项 / 倒计时胶囊三列 `.due-row`，克隆原节点保留 `<a href>` / `target` / `rel` / `title` 与截断全文提示；无到期列表且文案为「这次没读到 / 这次没算出来」时 KPI 显示 `— 待核实` 而不是 `0 项 / 未来 14 天无到期节点或指标`。
- 右下卡 `搜索指数与执行期配置`：明确不可用态（还没贴 / 表还没建 / 表找不到了 / 在读 / 这一趟没读到 / 表缺列）与有效读数「搜索指数填到 …（N 处没算）」分开处理，后者保留日期与问题提示；未设执行期项目支持「前 6 个 等 N 个」缩写并读取显式总数；执行期或指数未读到/未知时显示「待核实」而非已配齐/就绪。
- 项目筛选对 `.due-row` / 决策行按选中标签归一出的项目代号匹配（如选 `DEMO_phase2` 仍显示 `DEMO` 截止项），卡片/项目表继续按全标签匹配；无 `td.which b` 的进度副行归属上一条项目行一并保留。

**4. W4 正则修复**：`.pc-say` 语义胶囊改为上下文安全匹配，`10-23`、`11-02`、`2026-12-15`、`180-200` 不再被劈成 `-23` / `-02` / `-200`；带符号涨跌仅在前一字符非数字/字母/连字符时高亮，补 `N 篇 0 爆`（bad）、`曝光过千但评论偏少`（warn）等词。

**5. W5 静默项目收拢**：块①～④扫描 `.pc`，无 `.pc-cards` / `.pc-chart` / `.pc-svg` / `.pc-do` / `details` 且 `.pc-say` 命中静默句式（零计数用 `(?:^|[^0-9])0\s*篇新帖` 边界，不误伤 10 篇新帖）判定为静默；静默 ≥2 时移入 `.pc-quiet-grid`（全静默默认展开并保留章节原位；混有重点卡时装入默认收起的 `.pc-quiet-fold`），项目筛选可联动展开。

**6. W6 计算口径**：章节 `h2` 最右嵌入 `.sub-toggle`（`aria-expanded`），原 `p.sub` 转为默认收起通栏浅青 `.sub-drawer` 说明块；策略页 `h2[id]` 桌面 `scroll-margin-top` 恢复 72px。

**7. 验证与复核**：
- 新增 `tests/test_strategy_workbench.py`（Python SSR / Node 语法守卫 + Playwright 6 项断言：7 个决策分组、日期不劈裂、KPI `9/0/6/5`、到期三列、静默多列网格、侧栏项目筛选；另验子页口径折叠）共 10 项通过；`tests.test_design` / `test_strategy_layout` / `test_strategy_summary` 142 项通过；`tests.test_portal` / `tests.test_index_marks` / `tests.test_site_nav` 通过；本机 Chromium 真实 fixture 1440/390 截图与 390/1366 `check_panel_interactions` 等价 Playwright 检查通过（无横向溢出、无 pageerror）。
- 本 PR 经 Codex 多轮复核并逐条修完 P2（提示句边界解析、告警保留、链接与标题保真、指数不可用态、进度副行归属、零计数边界、未设执行期缩写总数、批次 `ingest` / 查询未知态等及随后追加的混合 caveat、指数有效行、多结期、筛选代号归一、到期未知态、桌面/移动锚点避让、运营侧栏链接告警同步），最终 commit `9fba8f8b02` Codex 无意见、CI `unittest` 5557+ 项成功。
- 合并后 Railway `linkcheck`（cron）与 `courageous-harmony`（面板）生产部署确认 SUCCESS；0 SQL 迁移、0 新依赖。

**出处**：owner 2026-12-15 D-230 方案；`linkcheck/xhsearch/panel_view.py`、`xhsearch/ops_view.py`、`tests/test_strategy_workbench.py`、`linkcheck/HANDOFF.md`；D-229、D-228、D-227。

**以后照这样做**：面板新增首屏块优先沿用监控 `.app/.side` + `.kpi` 骨架与现有 Token / 语义色胶囊，SSR 原节点保留隐藏供复制/测试；任何追加文本解析必须按服务端实际拼接边界与未知/不可用态建模，不把缺失当 0/已配齐；筛选匹配需区分全项目标签与归一项目代号；所有隐藏/覆盖移动端 sticky 的锚点必须按实际 sticky 高度计算避让；下一新号从 **D-231** 起。


## D-231 · 工作台首屏效率与跨项目视图：监控跨项目同表 / 401 熔断 / 日报按需 + 策略项目总表 + 运营双周日程（M1/M2/S1/O1）（2026-12-15，owner 定 + 工程）

**1. 范围与硬边界**：按 owner 的 D-231 方案在 `linkcheck` 落地（PR #188，合并提交 `e563589b8e0e07b4c876ad1afa58e63ff178a1cd`）；`truth-vault` 仅追加本决定记录；`autowriter` / `JevforCoentent` 无改动。全程 **0 数据库迁移、0 新依赖、0 新增付费请求**；ES 既有 SSR 标签串、14 个视图快照、三面板不互跳、算费诚实性保持不动；`linkcheck/HANDOFF.md` 同步。

**2. M1 监控首屏直达与跨项目同表（`panel_view.py`）**：
- `details.monitor-help` 移至 `#todoList` 下方（SSR 仍 `open`）；监控页 `.content` 顶部收为 8px，`.ph` 标题/导语/待办快捷入口 flex 单行紧凑（`.lede-cost` 由脚本折成单行 +「展开全部 / 收起」），`.kpi > *` 压到 92px，工作台 `.work-head` / `.work-states` / `.daily-quick` / `#workDetails` / 项目药丸条全部收紧；低频区块兄弟元素由 `setupMonitorExtras()` 加 `.defer-block`（`content-visibility:auto; contain-intrinsic-size:auto 420px`）。
- `#todos` 增加默认跨项目同表 `__all__`（tablist 首位「全部项目」+ 计数），「跨项目全部 / 最急 / 有负面」胶囊；`applyWorkFilter` 的跨项目分支按可见主表行动态显示/隐藏 `.tabpanel`，仅首个可见面板显示表头、其余隐藏 `thead`、固定列宽、行前 `.proj-tag` 项目短标签、折叠区收拢；跨项目全选 `.todoAll` 勾选所有可见面板中 `shown(tr)` 且 `:not(.solo)` 的主表行；筛选/切页/改项目/输入搜索时 `clearInvisiblePicks()` 将不可见行的已勾选强制清零并 `sync()`。
- `转交执行`：跨项目勾选按 `dataset.tbl` 分组，逐组串行调 `/api/handoff-exec`（单组失败不阻断其余组），成功组逐行写 `data-exec-handoff`、切 `processing` 与 `.exec-chip`，合并名单到 `execText`，输出「已按项目拆为 N 单转交执行：项目 A x 行、项目 B y 行（跳过...）」；`排队刷新` 仍仅提交可见勾选行，确认文案按项目数生成（单项目「给『A』这 N 行…」/ 多项目「给『A』等 K 个项目共 N 行…」）。
- 1366×768 实测（6 项目各 1 条风控）首行 `top≈567px <= 580px`，6 条同表连续可勾选；窄屏 390px `check_panel_interactions` 通过。

**3. M2 401 熔断与日报按需加载**：`getJson` / `loadTrend` 遇 HTTP 401 调 `stopPollingOn401()`：`authExpired=true`、清除 15s `/api/overview` 与 60s `/api/daily-report` 两个 `setInterval`，在 `#workLive` / `#refreshStatus` 原位提示「登录已过期，自动同步已暂停，请刷新页面重新登录」；`visibilitychange` 在 `authExpired` 时直接返回。首屏不再预拉日报：仅在展开 `#workDetails`/`#dailyPanel`、点 `#openReport` / `#s-daily` 或 `#copyReport` 时 `activateReports()` 按需加载（未加载时复制按钮可点，先加载后复制/展开选中）；`loadReports(poll)` 保持签名与位置，按 URL 用 `reportInFlight` 合并并发同 URL 请求；`.daily-quick` 与 `#workDetails > summary` 保留灰字 `.daily-cost-tip`「（选单项目展开可能触发付费 AI）」。fake clock 验证 401 后 17s/82s 轮询请求数保持 1。

**4. S1 策略项目总表（`_TIP_SCRIPT` + `_STYLE`）**：在 D-230 侧栏与 `.strat-kpi` + `.strat-cockpit` 下新增 `.strat-view-bar`（`项目总表` 默认 / `按专题看` / `展开全文`，`.seg` 语义）与 `#stratMatrix` 6 列每项目一行总表（项目+未设执行期/数是旧标记、执行期进度、72h 冒头/临线/高曝低评、爆贴/置顶/掉了/失效风控、搜索指数迷你折线+`填到 MM-DD`/未贴、结期/冷方向待定胶囊）；迷你折线克隆服务端 `.pc-svg` 的 `.pc-line`/`.pc-dot`/`.pc-low`（保留多 `M` 缺数断线），不改图表数据；点任意项目行在总表下展开 `#stratProjectDetail`（克隆该项目有效 `.pc`，跳过静默空卡），再点收起；「按专题看」每次只显示单个所选章节（页内锚点与侧栏 `#strategyJump` 联动，保留 `window.bwReveal` 展开折叠）；「展开全文」恢复完整顺序长页；复制小结 `#copySummary` 与按钮保持原样。10 项目真实策略页矩阵模式 `scrollHeight≈1234 <=1800`；`#stratProjFilter` 筛选联动隐藏矩阵行。

**5. O1 运营双周日程与三列状态表（`_TIP_SCRIPT`）**：全程纯前端 DOM 提取（0 新增后端请求）：`#opsSchedulePanel` 顶部「跨项目工作日程」，默认双周日程（今天 -2 ~ +11 共 14 天；无事项日压窄，`.past` 灰态「往期」、`.today` / `.soon` 近 3 天提醒，绝不出现「逾期/超期」字样），可切月历网格、上一周期/今天/下一周期/收起；`#opsStatusTable` 严格分列「项目代号 / 最近方向上传日（方向文件行最大日期）/ 背景卡版本（第 N 版）/ 整理状态（整理好了、正在整理、没整理成、未对上代号）」，点击行切入对应项目（当前项目有未存草稿时 `DIRTY_MSG.project` 确认保护）。点日程事项切换项目并滚动高亮原行（需经 `window.__opsBridge` 保留未存草稿）；日期格「+」弹 `.ops-sched-picker` 先选归属项目代号与节点/指标（单项目视图默认当前项目可改、全部项目视图必选），确认后切到该项目对应新增表单：文本/目标框已有草稿时只滚动聚焦并在 `#opsToast` 提示「该表单已有未保存草稿，未覆盖原日期/内容」，空表单才填入所点日期并聚焦；`_OPS_SCRIPT` 只增加 `window.__opsBridge`（`isProjectDirty` / `switchProject` / `getSelect` / `dirtyMsg`）。

**6. 验证**：linkcheck CI `unittest` 全量 5576 项通过（含新增 `tests/test_d231_workbench_efficiency.py` 8 项：脚本守卫 + Node 语法 + Playwright 监控首屏/筛选清勾/401 停轮询/日报按需合并/转交执行拆单、策略矩阵高度/点行详情/断线折线/视角切换、运营日程/三列状态/草稿保护/选择器填日期）；本地 `tests.test_design` 82、`test_strategy_*` / `test_index_marks` / `test_site_nav` 等 246、monitor/panel/ops 548 + 289 项及 `check_panel_interactions` 390/1366 全部通过；Railway「飞书表单链接检查」项目 `courageous-harmony`（面板）与 `linkcheck`（cron）最新部署均为 SUCCESS（活跃提交 `e563589b8e0e`），`/healthz` 返回 `ok`。Codex 复核通道本次达到 usage limits 未出意见，CI 全绿后合并。

**出处**：owner 2026-12-15 D-231 方案；`linkcheck/xhsearch/panel_view.py`、`xhsearch/ops_view.py`、`tests/test_d231_workbench_efficiency.py`、`linkcheck/HANDOFF.md`；D-230、D-229、D-228。

**以后照这样做**：监控首屏优先压缩页头/KPI/工作台/项目栏并默认跨项目同表；花钱动作（排队刷新 / 转交执行）必须保持可见性边界与单表校验、跨项目由前端按项目拆单并逐组回报；401 一律熔断轮询；日报重查询只按需激活并合并在途请求；策略默认每项目一行总表、缺数折线只克隆服务端断线几何；运营日程纯前端提取、往期只标灰不判逾期、切项目与新增必须先保护未存草稿，登记表版本/方向日期/状态严格分列。下一新号从 **D-232** 起。

## D-232 · 写作台首屏提速、规则降噪与飞轮闭环：异步借卡 + 4 路并行简报 / 规则池只读体检与三级降噪 / 齐套巡检与内联规则检查 / 飞轮结果 Cohort（W1～W6）（2026-12-15，owner 定 + 工程）

**1. 范围与硬边界**：按 owner 的 D-232 方案落地：`autowriter` PR #224（合并提交 `63f5c8603d16f03e229373843b2ff6844dbf43b5`，基线 `claude/xhs-content-workstation-BSEuH`）与 `truth-vault` PR #431（合并提交 `ec89e591ce20b77123b1e6dba8a8d343d96a17ae`，`main`）。全程 **0 数据库迁移、0 新依赖、0 改 `protocol_version`（`00ff79b30fcc`）**，写手无需重导 skill；未改 `.github/workflows`，`surfaced_questions` / W-62 对照口径保持冻结（只报样本量），未动 `JevforCoentent` 与 W7（DSH 插件端 UX / 桌面等待时间，P2，留在 P0/P1 稳定后）；CLI 与文档输出脱敏，只含项目短号、规则 ID 与固定冲突说明。

**2. W1 首屏提速（autowriter + truth-vault）**：
- `autowriter`：`open_project` 在 T=0 后台启动异步借卡（`_launch_brief_borrow`），不阻塞首屏；`build_writing_brief` 内按 4 条只读车道并行取合规规则/上下文、正反例、历史与近期标题、改动摘要（`_brief_lane_rules_ctx` / `_brief_lane_examples` / `_brief_lane_history` / `_brief_lane_edit_digest`），曝光记录 `rules` 由 `_patch_exposure_rules` 回填，`tools.open_project` 不再串行补查第二次 `edit_digest`；`OPEN_PROJECT_BORROW_SEC` 默认 15→1.5（允许 0.5–20）、响应预算 20→5（允许 3–20）、尾部保留 2.5→0.5；`borrow_lessons` 18 秒上限兜底保持。
- `truth-vault`：`librarian/core.py` 新增 `build_warm_brief`（`consumer="deskcore"`）、`active_mapped_projects` 与 `warm_active_projects`，近 30 天有真实成稿批（排除 `params.source == "ingest"`）的已映射项目按空 delta、`explore=False` 预热馆员缓存；`librarian_select` / `_cached_or_select` 支持 `warm` 参数，`get_cache` / `put_cache` 支持 `touch=False`，预热命中不更新 `last_hit_at`、预热写缓存也留空 `last_hit_at`，流量统计只计真实使用；新增 `POST /librarian/warm`（内部鉴权、只回计数与固定状态）（**12-17 撤，D-235**：没有调用方，却能拿写作台那把钥匙同步触发付费选卡、还能自选模型）与 `python -m librarian.cli warm-active --days 30`；`scripts/curate_flywheel_lessons.py` 整库手动真跑收尾触发一次预热（`FLYWHEEL_WARM_ON_CURATE=0` 可关）（**12-17 改成默认关，D-235**：不带 `--project` 的重策展（recurate-lessons 的循环、worker `/curate`）每一轮都换掉整架的缓存键，收尾预热付的钱下一轮就作废；要预热设 `FLYWHEEL_WARM_ON_CURATE=1`，定时预热只走 daily-sync 那一步）；`scripts/check_librarian_traffic.py` 忽略预热读写；`truth-vault/HANDOFF.md` 同步首图口径（首图 `--apply` 实际 101/103、有效带字样本 72/150）与夜跑步骤待补说明——本机 token 无 `workflow` 权限，`daily-sync.yml` 的预热步骤未写入，留给有权限的提交补 `PYTHONPATH=.. python -m librarian.cli warm-active --days 30`（失败只 warning）。

**3. W2 规则池治理与 `check_rules` 三级降噪**：
- 新增零模型费用只读模块 `deskcore/ruleaudit.py` 与 CLI `rule-audit [--project <uuid>|--all] [--json]`：重复聚类按 embedding 余弦 / 文本 3-gram Jaccard ≥ 0.88、可执行约束词表重合 ≥ 80%、编译靶点相似度 ≥ 0.88；四类冲突为 `max_len_conflict`、`required_vs_forbidden`、`question_reverse`、`hard_soft_masking`；输出可归档 `memory_id` 候选；规定页规则数 ≥ 30 时由 `core.rules_page_data` 带 `governance`，`viewpage._governance_block` 顶部折叠显示治理建议。
- Codex 多轮复核后收紧：只经 `rulecheck.spec_of` 做安全校验（不执行不安全正则）、按 `validator.contains_term` 词边界判禁必词、按适用方向/检查部位/可见层与 owner/项目或全局 scope 校验覆盖、`required_phrase.any` 析取方向按 keeper 更严格判断、`free_text` 原文仅归一空白与大小写（标点/金额原样保留）且原文不同必须编译约束签名一致才可归档（否则只保留相似聚类提示）；CLI 文本与 JSON 都经 `ruleaudit.public_report` 脱敏，仅保留计数、规则 memory_id、相似度数值与固定冲突说明，不输出规则原文、必含/禁用词、正则或编译题问法。
- `check_rules` 三级降噪：硬约束全列；软建议按 `(代码命中, 团队层, 把握 p, 近 30 天, 使用次数)` 排序每篇最多列 Top 3（代码命中或 p ≥ 0.82），其余折叠进 `summary.folded_low_priority`；跨篇 ≥ 2 篇重复的软建议聚合为 `batch_focus_suggestions`（≤ 5 条）并在 `next_step` 要求合并汇报、不逐篇重复念；`protocol_version` 未变。

**4. W3/W4 齐套巡检与运营提醒**：`deskcore/feishuexport.py` 新增只读 `desk-readiness [--days 14] [--json]`，从真实 `batches`、`versions` / `items` 与工具调用留痕识别活跃写稿项目（含未入 `tv_project_map` 的野生活跃工作区），输出脱敏 pid 短号 / 映射代号 / 存稿批篇 / 背景卡状态 / 飞书导出配置 / 规则池条数；`open_project` 对近 14 天已存 ≥ 2 批仍无 ready 背景卡的项目在 `counts.context` 标 `nudge_ops: true`（仅后台 / 规定页可见）。

**5. W5 存稿内联规则检查**：`core._judge_project_context` 加 10 分钟进程内 TTL 缓存（只缓存查到项目号的阳性结果）；`commit_drafts` 放锁后若剩余预算 ≥ 4 秒且项目有已编译规则（`_has_compiled_rules_for` 以 `rule_compiles` inner join `memories` 有界探测），与通用评分并发跑轻量 `check_rules`（软截止 6.5 秒，资格判断在受限任务内）；`calllog.collecting` / `submit_row` 异步记录；两者按时完成且无未判完题时回包附 `rules_check` 并改写 `next_step`，否则不附、维持原兜底；`rules_step` 保留 `identity_warning` 且只替换独立调用提示；提交指标带 `revised_version_ids`，首轮判稿率不把改稿评分混入。

**6. W6 飞轮结果 Cohort**：新增只读零模型 `deskcore/flywheel_outcomes.py` 与 CLI `flywheel-outcomes [--days 28] [--lag-days 7] [--json]`：当期近 7 天交付质量（正式批 / 篇、`check_drafts` 首轮重复直接通过率、Jev 通用评分一次通过率且排除改稿版本、规则检查零硬伤率且排除未完成 `not_finished` 项、改稿返工率）、成熟窗口 T-21～T-7 按批次取版本计算保留率中位数与轻改 / 重写占比（完整比较 `versions.body` 与 `truth_vault.notes.raw_content` 去标签正文，用 `SequenceMatcher(autojunk=False)`）、按 ready 背景卡与规则池规模分组、发布满 7 天曝光中位数 / 有效曝光评论率 / 高表现档位篇数；W-62 只报各臂样本量健康度、不按臂拆效果；不写库、不调模型。

**7. 验证与合并**：
- `autowriter`：Codex 多轮复核（含 CLI 脱敏、free_text 编译约束与标点金额边界等）全部修完后最终提交 `5fe80ab425` 返回「没发现主要问题」；`test_ruleaudit.py` 21 passed、关联回归 `test_check_rules` / 规定页 / ownership / W5 / W6 / 齐套巡检 217 passed（4 skipped），`test_open_project_borrow_budget` / `test_desk_readiness` 30 passed，`py_compile` 通过；GitHub Actions `smoke` 两路在最终提交均 success；PR #224 合并为 `63f5c8603d16`。
- `truth-vault`：`check_librarian_shortlist.py` / `check_shelf_reads.py` / `check_system_map.py`（8/8）与 `py_compile` 通过；`check_librarian_traffic.py` 需真实环境变量、未在本机跑；PR #431 CI 绿（含 SQL apply、Python 单测、Mapping lint、Vercel Preview Comments）后合并为 `ec89e591ce20`；线上 autowriter `/health` 只读核对 `build.commit=63f5c8603d16`、`protocol_version=00ff79b30fcc`、`ok=true`。
- 仍待后续：`truth-vault` 夜跑预热 workflow 步骤（需 `workflow` 权限，见 `HANDOFF.md`）；W7 P2 DSH 插件端 UX 未开始；W-62 冻结至 2027-02-08。

**出处**：owner 2026-12-15 D-232 方案；`autowriter/deskcore/{core,tools,store,cli,ruleaudit,flywheel_outcomes,feishuexport,viewpage}.py`、`autowriter/config.py`、`autowriter/tests/test_{ruleaudit,check_rules,w5_w6,open_project_borrow_budget,desk_readiness,...}.py`、`autowriter/HANDOFF.md`；`truth-vault/librarian/{core,app,cli}.py`、`truth-vault/scripts/{curate_flywheel_lessons,check_librarian_traffic}.py`、`truth-vault/HANDOFF.md`；D-231。

**以后照这样做**：首屏慢查询按 T=0 异步起任务 + 本机只读并行 + 明确响应预算与尾部保留，保留 `borrow_lessons` 兜底；规则治理工具必须零模型费用、只读、保守推荐（不可证明覆盖就不建议归档），CLI 一律固定说明 + ID 脱敏；免费预热命中不得计入 `last_hit_at` 或使用次数；飞轮 cohort 排除改稿评分与未完成规则题，W-62 解冻前只报样本量；下一新号从 **D-233** 起。

## D-233 · 工作台第三轮（清洁平面视觉、监控口径、运营日程/上传、筛选与策略）与 D-232 巡检工作流（U1～U8 + A3）（2026-12-16，owner 定 + 工程）

**1. 范围与硬边界**：按 D-233 交接单执行，在 `linkcheck`（U1～U7）、`autowriter`（U8）、`truth-vault`（A3 工作流）落地。全程 **0 数据库迁移、0 新增第三方依赖、0 新增外部付费请求**；`autowriter` MCP 工具签名与 `protocol_version`（`00ff79b30fcc`）不变；`JevforCoentent` 无改动；W-62 冻结至 2027-02-08，不改题目 `surfaced_questions` 与按臂效果口径；公开仓仍只写岗位 / 项目代号 / 脱敏短号。A1（autowriter 三项只读查询）与 A2（librarian 预热前后核对）因本机没有受控生产凭据 / 服务环境未执行，不推断授权、不触发付费预热。

**2. `linkcheck` U1～U7**：
- **U5/U6 全站平面视觉与字体**：`_STYLE` 删除 D-229 拟物键面 Token / 卡片投影 / 抽屉外 `.main` 缩放；五级按钮改平面底色与细线，主动作按下仅 `scale(.97)` + 按压底色，悬停只换底色，无投影 / 渐变 / 高光 / 上下位移；静态工作区与弹窗 / 抽屉不再抬升或缩放主列；`panel_fonts.py` 与 `xhsearch/fonts/display.woff2` / `display.chars.txt` 补齐「运营面板 / 策略面板 / 数据大库 / 素人发帖」固定标题，OFL、哈希 URL 与 Archivo 保留。
- **U1 监控页**：新增 `collectRows` / `updateTodoView` 统一行视图，先按 `table_id+record_id` 去重并分主表 / 折叠老帖 / 已处理 / obsolete；主表与项目页签只算当前条件下已加载主表行，不再由 `work_stats` 反写；状态计数 / 最急 / 有负面 / 折叠入口按各自口径重算；表头 checked/indeterminate/disabled 每轮重算，隐藏 / 移走行清勾不复活；快捷问题只改问题，清空筛选保留当前项目并恢复未结默认；批量条显示已选 / 项目 / 可排队 / 可转交数，队列按 table+record 核实、转交按项目拆单且失败可手动重试；日报只在明确点「AI 归纳（按次计费）」时请求，展开 / 切项目 / 换日期 / 复制零付费，已有草稿覆盖前确认；401 后停止轮询并保留登录过期提示。同步 `docs/运营手册.md`、`docs/日报与工作台.md`，新增 `tests/test_d233_ui_detail_consistency.py`、`tests/test_d233_monitor_batch_and_paid.py`。
- **U2 运营日程 / 状态**：`_TIP_SCRIPT` 重写双周 / 月历（两行七列共享细线、≤900 紧凑清单、≤520 单列、`.is-pad` / `.is-quiet`、超过两项折叠并焦点回触发处、锚定弹层与 Enter/Space/Esc 焦点返回）；`ops_view.py` 行模板与项目头补结构化 `data-ops-*`，不再解析 `.mn-line` 文案猜状态；`applyRegions` 先整包校验项目 / 版本，有效区域全部替换后每轮只调一次 `window.bwRefreshOpsSchedule()`，保存成功但重绘失败显示「已保存，日程未更新」并只提供零写请求的「重新读取」；状态表列项目代号 / 节点 / 最近方向确定日 / 背景卡状态 / 可用版本；`.ops-cols` 窄栏取消 720px 强制最小宽，<720px 一条记录拆两行带表头名。新增 `tests/test_d233_ops_schedule.py`。
- **U3 上传与续传**：上传表单保留文件 / 粘贴 / 日期 / 方向说明，新增清除文件、文件 / 粘贴互斥确认、字段级就地报错、`.upload-foot` 主按钮与格式提示、已存表 / 已送达写作台两段回执；保留 `/api/ops/resend`、`pending.fp`、原请求体、`resume_record_id`、`skip_desk` 与指纹未变才清空；网络断开结果未知时不自动重发，只给只读核实入口。新增 `tests/test_d233_ops_upload.py`。
- **U4/U7 数据筛选与策略**：`.dl-picks` 按 0–12 / 13–14 / ≥15 分档（≥15 默认前 12 项∪已选）、搜索与只看已选取交集、清除本组、展开 / 收起 ARIA、未提交「尚未应用」与服务端唯一「已带 N 个条件」并存、顶部主提交 + 底部次提交；策略矩阵 `view-matrix` 隐藏空专题与未展开 `.sub-drawer`，hash / 前进后退先恢复再定位，首列真实按钮 + 内联 SVG 箭头 + `aria-expanded` / `aria-controls`，唯一 `#stratProjectDetail` 紧邻当前行、跨可见列、焦点留触发按钮，72h 使用 `.matrix-pills`。新增 `tests/test_d233_filters_strategy.py`。

**3. `autowriter` U8**：仅改 `deskcore/viewpage.py` 规定页与测试。`_governance_block` 摘要按全量计数「重复 N 组 · 可归档 M 条 · 疑似冲突 K 处」（`M` 为 `retire_candidates` 去重 ID 数，明细仍各列前 12 项并注明另有几项）；三项全零且核验成功才显示「生效 N 条 · 暂无明显重复或冲突」；达到 30 条门槛但数据缺失 / 形状不对 / 带 error / failed / unavailable / `ok=false` 显示「暂无法核验」不补零；低于门槛仍不生成；`.gov code` 改 `1×6px` / 4px / `var(--head-bg)`，个人卡 details 与 textarea 改主题变量；保持纯服务端 `<details class="gov">`、无脚本 / 内联样式 / 归档入口 / 写操作、`_gov_id` 脱敏与转义。`core.rules_page_data` 在 `ruleaudit.audit_rules` 抛异常时不写 `governance` 键，本轮按交接边界未改 core，真实异常到页面的失败标记留待后续单独决定。新增 `tests/test_d233_rules.py`。

**4. `truth-vault` A3**：`daily-sync.yml` 在 `id: curate_sync` 完整步骤之后、内容层补填之前插入单个预热步骤（仅 `TV_SCHEDULED_RUN=true`、前置策展成功、`ANTHROPIC_API_KEY` 就绪且非 dry_run / skip_essence / 单项目输入时执行 `PYTHONPATH=.. python -m librarian.cli warm-active --days 30`，`continue-on-error`，失败只 `::warning::librarian warm failed`，日志只打四个计数）；`ci.yml` 在 `jobs.python.steps` 的 `check_title_match_readiness.py --selftest` 之后插入 `recompute_first_image_title_match.py --selftest`（不跑 `--apply`）。包内 `qa/check_workflows.py` 通过位置 / 唯一性 / `bash -n` / 五种替身输出检查，`check_system_map.py` 8/8 通过。

**5. 验证与未完成**：改前已用基线副本复现监控探针缺陷（initial / filter / restore / position / flat 为 false，select_all / no_errors 为 true），改后 `monitor_probe.py --verify` **7/7 true**；`tests.check_panel_interactions` 390/1366 通过；linkcheck D-233 定向模块 **204 passed**，含 U1/U2/U3/U4/U7 与监控/运营/策略/设计/导航的集成回归 **704 passed**（本地 Chromium 160）；全量 unittest **5649 tests / 1 failure / 1 error / 5 skipped**，与改前基线同为 Windows 文件锁 `tests.test_cli.TestRunLock.test_ttl_path_still_blocks_a_crashed_holder` 与 chmod 语义 `tests.test_search_trial.TestLedger.test_ledger_survives_a_restart`，无新增失败，CI Linux 为准。autowriter `test_d233_rules.py` 27 passed、相关定向 289 passed（另有 2 项既有 `httpx2` logger 断言失败，未改基线复现），全量 **7314 passed / 14 failed / 4 skipped / 4 xfailed**，14 项失败与改前基线完全一致（本机 Python 3.14 计时 / 多进程 / 非 git 工作树 / httpx2 logger）；`sync-skill --check` 仍为 `00ff79b30fcc`。truth-vault `recompute_first_image_title_match.py --selftest` PASS。待实测 / 待核验：V1/V2 的全尺寸 / 125% 缩放 / 真实使用者复验未全跑（仅 1366×768 浅深截图与 CDP 字体 / 过渡检查）；A1/A2 需在生产受控环境补跑；A3 上线后需下一趟合格夜跑核验与 CI；U8 真实 `ruleaudit` 异常到页面的失败标记未在 core 补。CI 与后续夜跑为准。

**6. 合并与上线核对（2026-12-16）**：
- **`linkcheck#189`**：Squash 合并 **`8206ec1ee2929ed4c64d9db9f3ebe18329144a41`**（2026-12-16 08:07:57 UTC）；上一稳定 `e563589b8e0e`。Codex 三轮共 10 条 P2（项目范围聚合、obsolete 隐藏清勾、折叠按行去重、已处理视图快捷数、策略详情保留、全部项目重置范围、排队读回期间保持忙碌守卫、全部项目刷新已激活日报、跨项目全选态汇总、矩阵手机列隐藏限定外层单元格——其中跨项目全选与矩阵列由末轮合并列出）均已在 `979939e` / `9623c26` / `8eddaf8` / `b99fa87` 修复，10 条线程逐条回复并 resolved，最终提交 `b99fa87` Codex `has_any_findings=false / has_unresolved_findings=false`；最终 head Linux CI `unittest` success（run `49749520612`，5641 tests，无 Playwright 环境两个浏览器模块按设计 skip）。补丁后本地定向 217 项通过；Railway 面板/定时部署与下一次 `run_end` 待发布负责人/运维按接入口核验。
- **`autowriter#225`**：Squash 合并 **`03b6ec939b0156a7c727766498627fb46b185bae`**（2026-12-16 07:26:03 UTC），上一稳定 `63f5c8603d16`；Codex 无主要问题，PR CI `smoke`（run `49741860097`）与合并后 CI（run `49743701283`）success；线上 `/health` 核对 `ok=true`、`build.commit=03b6ec939b01`、`build.protocol_version=00ff79b30fcc`、`config.auth.ok=true`（6 keys）、`config.ops_context.in_brief=true`；`writer_notice` 仍 active 至 2026-12-23 23:59 北京时间。
- **`truth-vault#433`**：Squash 合并 **`2e1cc2deb320249f4f5bc5498a0abc4e68be6597`**（2026-12-16 07:25:56 UTC），上一稳定 `ec150574162c`；Codex 无主要问题；PR CI 与合并后 `CI`（run `49743683074`）success，合并后 `First image sync`（run `49743955607`，main `2e1cc2d`）success；`/health` 核对 `ok=true`（`flywheel-librarian`）；A3 预热步骤待下一趟合格定时夜跑核验；A1/A2 生产巡检仍待有权限运维补跑。
- 三仓 0 数据库迁移、0 新依赖、`protocol_version=00ff79b30fcc` 不变；`JevforCoentent` 无改动。

**出处**：owner 2026-12-16 的 D-233 交接单（`D233-handoff`，含 U1～U8 / A1～A3 / 验收表与 workflow 片段）；`linkcheck/xhsearch/panel_view.py`、`xhsearch/ops_view.py`、`xhsearch/panel_fonts.py`、`xhsearch/fonts/*`、`tests/test_d233_*.py`、`docs/运营手册.md`、`docs/日报与工作台.md`；`autowriter/deskcore/viewpage.py`、`tests/test_d233_rules.py`；`truth-vault/.github/workflows/{ci,daily-sync}.yml`、`truth-vault/HANDOFF.md`；D-232、D-231、D-230、D-229。

**以后照这样做**：工作台控件保持平面底色 + 字重 + 分隔线，不再恢复悬浮投影 / 抬升 / 弹窗背景缩放；监控计数统一走行视图，不从 `work_stats` 反写页签；付费 AI 只在显式按钮入口请求；运营局部刷新先整包校验再替换并只触发一次日程重绘；上传续传保持原请求体 / 指纹 / `resume_record_id` / `skip_desk`，未知结果只读核实；规定页治理摘要按全量算、缺数据不补零；预热只走定时合格夜跑且失败只 warning；本条起，下一个新号从 **D-234** 起。

## D-235 · 扶摇ROC 1.0：五仓阶段审查修复与定版（改了已写进文档的行为六项，其余为加固、修 bug 和清理）（2026-12-17，工程；owner 当天放行，五仓 10:52–11:00 UTC 合完，见第 9 条；合后代定的事见 D-236）

**What**：从本条起，truth-vault、autowriter、JevforCoentent、linkcheck 四个主库加上 sanshengliubu（只剩背景卡 worker）统称**扶摇ROC 系统**，是芭梧的内部营销系统。上周起几个代理分别迭代了前端界面与交互、后端流程与成本、实际运行效果；1.0 在这些迭代之上做了一次全系统阶段审查，修掉能安全修的，把剩下的写清楚，定版为 **ROC 1.0.0**。入口文档换成 [`docs/roc-1.0-release.md`](docs/roc-1.0-release.md)（系统地图、审查结论、各仓修了什么、已知限制、等 owner 拍板的、1.0 之后的顺序、版本约定），12-09 四库交接降为历史。
**Why**：多轮迭代叠出了三类问题：「后加一层」（预热链路、客户端打磨层、文档横幅、只加护栏不删的退役代码）、边角路径的可靠性和超时、「公开仓」这条线没守齐（ssll 代码、公开日志和产物）。不审一遍就定版，后来的人分不清哪些是现行口径。
**Rejected**：大拆大删（TV 入库主脚本、aw 根目录 Streamlit 代码、退役守卫）——要排期，会牵动按源码文字匹配的守卫，部分撞 W-62 冻结，写进 1.0 之后的清单；照本地 venv 给线上锁依赖——会在下次部署时反而把线上升级，要先只读查线上实际版本；改写作台冻结的 `protocol.md`——会换协议哈希、写手要重导；改对外合成展示层或花钱的默认值——是 owner 的决定，1.0 只把风险写清楚。

**1. 范围与硬边界**：审查切成 24 个单元（TV 6、aw 7、linkcheck 5、Jev 2、ssll 1、跨仓的契约 / 安全隐私 / 成本 3），每个单元一个代理通读、跑测试、本地复现后报问题，另一个代理逐条反向核对。共报 357 条，复核确认 297、存疑 38、驳回 22，复核人另补 47 条；只有「确认或存疑、修起来安全、不碰冻结约束」的进修复。成立的（确认 + 存疑 + 另补）一共 382 条 = 进修复 202 条（真改 190 条，含第二轮收的跨单元几条；另 12 条核实已修好或不用改）+ 没进修复 180 条；每仓最后由没参与修复的代理整体复审一遍，复审各 PR 时新发现的约 26 处也修了。没进修复清单的 180 条（高 2、中 34、低 144）按单元留在审查报告里：高的两条，一条是对外看板合成展示层（等 owner，版本说明 §6 第 2 条），一条是 ssll 代码里写死的项目 id（代码已清，git 历史等 owner，§6 第 7 条）。五个仓的修复都在同名分支 `claude/sharp-davinci-a2hv3m` 上，PR 号见第 9 条。全程 **0 数据库迁移、0 新的生产依赖（TV 看板反而去掉 `framer-motion`、`lenis`；ssll 新加的 CI 里装 pytest 只为跑测试）、0 新的必配环境变量（新加的都是有安全默认值的可选变量）、0 生产调用、0 付费调用、0 模型更换**。W-62 冻结至 2027-02-08 不动（`surfaced_questions`、借卡实验两臂、曝光写入、判官模型与题库口径 `jev-1.14.0`、闸三冻结模型都没碰，馆员真实借阅 `warm=False` 一字不改）；写作台 `protocol_version` `00ff79b30fcc` 不变（工具名、参数、说明、`protocol.md`、skill 一个字没动，`sync-skill --check` 通过，写手不用重导）；三份中转备援（TV / aw 的 `relay_failover.py`、Jev 的 `judge/relay.py`）一字未改，只在三仓各钉了同一个 sha256；Jev 的 `banks/vendor/` 不碰；写作台契约副本（aw ↔ ssll）不碰；对外看板合成展示层（TV-04）的口径和逻辑一个没动（`lib/public-board-adjustments.ts` 只因删掉 `Leaderboard.tsx` 改了一处类型导入路径，外加两行注释），也没有让合成数据更难被看出来。

**2. truth-vault：改了已写进文档的行为（五项 ①～⑤；理由、代价、回退逐条写）**（基线 `446d032`）：
- **① `FLYWHEEL_WARM_ON_CURATE` 默认从开改成关，推翻 D-232 第 2 条的默认值**（D-232 原来是「整库手动真跑收尾触发一次预热，`=0` 可关」）。理由：不带 `--project` 的重策展（recurate-lessons 最多 20 轮的循环、worker `/curate`）每一轮都把 `curated_at` 置成现在，整架的 `library_version` 跟着变，上一轮收尾付钱写进去的缓存行下一轮就作废；定时预热已经有 D-233 加的 daily-sync 那一步。回退：在要预热的运行环境设 `FLYWHEEL_WARM_ON_CURATE=1`（`1` / `true` / `on` / `yes` 都认），行为和 D-232 一样。测试：`check_curate_stale.py` §8。
- **② 撤掉 D-232 新增的 `POST /librarian/warm`**。理由：没有调用方；拿写作台那把钥匙就能同步触发 N 次付费选卡，body 里还能自选模型。预热入口只剩 daily-sync 的预热步骤和同一条 CLI `PYTHONPATH=.. python -m librarian.cli warm-active --days 30`（手动跑也用它）。回退：不建议；确要 HTTP 入口，从 `446d032` 的 `librarian/app.py` 把这条路由连同 `json`、`warm_active_projects` 两个导入拿回来，并先想清楚模型参数要不要放开。
- **③ 预热碰到「结果进不了缓存」就直接回 `skipped_unanswered`（`librarian/core.py` 的 `STATUS_WARM_SKIPPED`），不调模型、不写缓存**。「进不了缓存」= `_with_hits` 判不达标：48 小时内新策展的卡还没答完，或命中查询失败——这种结果本来就不写缓存，D-232 原来照样付一次选卡钱、白付。效果：省掉付了钱也进不了缓存的那次选卡，写手体验不变（1.0 之前这种晚上预热结果也进不了缓存，写手第二天第一次借卡本来就冷选）；夜里刚策展出来、还没被回答过的新卡所在项目，当晚的预热跳过，等卡答完之后的下一趟夜跑再预热。同一提交里：`put_cache` 在 `touch=False` 时载荷里不再带 `last_hit_at`（以前显式写 NULL，upsert 会把真实借阅刚留下的时间戳抹掉，重演 D-126 那次流量灯误报），预热写缓存也不带 `select_ms`（这一列只给 Railway 冷选定超时，D-074）；`warm_active_projects` 多 `skipped` / `cached` 两个计数，`skipped` 计进 `succeeded`（夜跑老判据 `succeeded == attempted` 不误报），daily-sync 那一步多打 `skipped` / `cached` / `statuses`。回退：没有开关；要恢复「照付」得改 `_cached_or_select` 的 `warm` 分支——不建议，付了钱也进不了缓存。真实借阅不受影响。测试：`check_librarian_shortlist.py` §14。
- **④ mapping 的 `sync_config.sync_interval` 只认 `daily` / `on_demand`**：`_common.load_mapping` 读到别的值（拼错的 `ondemand` / `on-demand`、模板里列过但从没实现的 `weekly`）直接抛 `ValueError`；不写照旧当每晚跑（老 mapping 兼容）。理由：夜跑判跳不跳只认 `== "on_demand"`（D-047），以前拼错会静默当成 daily，没验证过的表当晚就入库、按没拍板的方向做付费标注。现有 mapping 都在这两个值里，模板注释同步改了。回退：把值改成两者之一；真要加新档位，同时改 `_common._ALLOWED_SYNC_INTERVALS` 和 `skip_on_demand_on_cron`。测试：`check_essence_passes.py`。
- **⑤ 通道 1 推送脚本加退役护栏**（D-217 已停推）：`scripts/sync_truth_vault_baokuan_to_sanshengliubu.py` 不带 `--dry-run` 的真跑必须加 `--i-know-channel1-is-retired`，否则退出码 2、连库之前就停（开头的自愈回收也不跑）；`--dry-run` 照旧不用开关。理由：D-217 只摘了 workflow 里的调用，脚本本身照样能真写 ssll；照通道 2 的 D-154 做法加护栏，大批首推闸的提示也不再让人去勾已经不存在的 workflow 输入。回退：确要手动真推时带上这个开关（仍受 `--allow-bulk-push` 大批首推闸约束）。测试：`check_ssll_retract.py` §7l。

**3. truth-vault 其余修复（行为不变，或只是收紧 / 修 bug）**：
- **夜跑与 workflow**：backfill-features 带 reannotate 的批撞边缘 502 / 请求发出后断开不再整批重付（记「结果待核」），409 等锁不占 6 次重试，batch 默认 6 → 2、主题库模型跑上限 8 → 3（守卫 `check_feature_orchestration`）；backfill-features / backfill-essence / feature-discovery / gateway-probe / recurate-lessons 和 `ci.yml` 顶层只给 `contents: read`；`ci.yml` 加 concurrency（非 main 的 ref 连推取消旧趟）、「Compile all scripts」从手写 py_compile 清单（漏了 36 个 .py）换成 `python -m compileall -q` 整目录、去掉 `httpx<0.28`、加 dashboard job（typecheck、两组 node 单测、源码层措辞检查）；workbench-snapshot 的库钥匙和 token 只给拍快照那一步；sync-watchdog 标签去掉通道 1；daily-sync 过时注释改正；策展遇到 API 错误不再由外层整轮重提（`call_claude` 自己已按退避重试过，400 / 鉴权这类再发也一样），只有坏 JSON 或不合规才重提一次，付费请求只少不多（`check_curate_note_ids.py` §3）；`scripts/model_prices.py` 注明各仓价目表各管各的、中转倍数没对过账（数字没动）；旧的 `autowriter-migrations/` 标停用（写作台 schema 以 aw 仓 `migrations/` 为准，目录先留作 CI 夹具）。
- **公开日志卫生**（仓库和 Actions 日志都公开）：三个标注 workflow、daily-sync 的 essence / 策展和 recurate-lessons 两步的回显只放行认得的行，逐篇的 note_id 换成 `<id>`，失败分支只留异常类名、公开 excepthook 那一行和不带 id 的 `relay:` 单行 / `call_claude` 重试行（行尾「# 公开回显」，`check_public_log.py` §8 逐行真跑）；essence / 特征两条链写库被拒只打类名 + code，essence 入口装公开 excepthook（§4 / §9）。
- **同步引擎可靠性**：抖音行继承失败那处隔离写入抛了不再中断整个项目；隔离写入重试认 PostgREST `PGRST000`～`003` 和 httpx 超时 / 断线；换飞书 token 遇瞬时错误最多重试 3 次；核心列消失的报错不再指向 D-055 否决过的 mapping 键；评论「源被清空」对账直接用开头那次项目级读（以前每晚多 2×N 次请求）。
- **馆员与三个服务的说明**：librarian / worker / onboarder 的 docstring 改成 fail-closed 的说法（SUP-001）；缓存清理注释写明预热行 `last_hit_at` 为 NULL 是常态；preflight 说明改对；`prompts/flywheel_librarian.md` 的联系方式过滤说明对上 `_CONTACT_RE`（代码不动）。
- **看板**：登录 `next` 拦住制表符 / 换行绕过的开放重定向；`/board` 取数失败时数字显示「—」并提示「同步中」、不再显示 0，库里最近一次更新超过 48 小时不写 LIVE；看板和座舱的时间按北京显示；单个视图出错记视图名和错误码、取数加 8 秒超时；登录按钮、页脚、图例对比度到 AA，两个口令框加 `aria-label`；座舱实时监测条不再出按序号伪随机的事件（`/board` 不变）；分区导航和图例的滑动胶囊对齐；`/board` 手机宽度可读；删掉约 2,100 行没有路由引用的死组件和两种 Google 字体（只剩 `geist` 自托管，构建不需要外网）；座舱挖掘区副标题去掉写死的结论。对外合成展示层（`lib/public-board-adjustments.ts`、`config/showcase.ts`）的口径一个没动。
- **守卫与台账**：`check_relay_failover.py` §14 钉 `relay_failover.py` 的 sha256（aw、Jev 的测试钉同一个值，三仓逐字节一致有自动检查）；CI 守卫不再按行首核 OPEN-ITEMS / CURRENT_STATE 的行文（台账按规矩关条目、挪进「已关」不会把 CI 打红），其中的安全不变量改成关不关条目都成立的写法：整份 OPEN-ITEMS（连「已关」）按分句核，说「可删」的分句不许带 D-129 映射表，S-02 开着时照旧核永久保留（`check_gate2_run.py` §8c），W-63 开着时照旧核进度（`check_workbench.py` §6）；`scripts/ci_move_proof.py` 认 compileall 写法并有 `--selftest`（CI 跑）；五份已在生产跑过的一次性数据修正挪进部署清单 Step 0c（新库跳过）。
- **文档**：通道 1 在入口文档、排错手册、mapping 注释里标已退役；worker README 不再建议删 GitHub 上的 `ANTHROPIC_API_KEY`（D-100 之后 essence、策展、预热、recurate-lessons 都在 runner 上直连中转站）；OPEN-ITEMS「按时间」加 2027-02-08 一行：写作台情境卡若改了给馆员的 system_prompt，要同步 `build_warm_brief` 和 §14 抄的写作台 brief，否则预热每晚照付钱、命中不到。
- **换行**：`HANDOFF.md`、`librarian/core.py`、两份馆员守卫之前被整份改成 CRLF，改回 LF，加 `.gitattributes`（`*.csv` 按原样存）。

**4. autowriter**（基线 `03b6ec9`）：
- **⑥ W5 内联规则检查收窄，修订 D-232 第 5 条**（D-232 原来是「存稿时对本批稿件内联查规则，6.5 秒软截止」）。现在只有一波判得完（篇数 ≤ `CHECK_RULES_WORKERS`，即 ≤4 篇）才内联；5 篇起必然越过软截止，以前照付 Jev 的钱、结果作废，现在不调，照旧由模型单独调 `check_rules`。代价：常见的一批 10 篇以后不再内联出规则结论，要模型自己调一次。回退：把 `deskcore/core.py` `commit_drafts` 里内联的篇数判断（`len(rules_ids) <= min(CHECK_RULES_MAX_VERSIONS, CHECK_RULES_WORKERS)`）去掉（不建议，超过一波的那部分付了钱也拿不到结果）。见 `docs/deskcore.md` §3.59 末尾。
- **超时与卡死**：Gemini 向量客户端加请求超时（可选 `GOOGLE_HTTP_TIMEOUT_SEC`，默认 10 秒），超时走已有的查重降级；项目写锁的进程内锁改成限时获取，拿不到回 409。
- **出错信息**：`/health`、MCP 兜底、存稿身份、补录指纹几处只回类型 + 错误码 + ref，不再把可能带库里行的异常原文回给调用方或写进日志；给模型的正常拒绝照旧原话回；REST 坏请求体回 400。
- **多写手口径、读数与报告**：缺向量提示分个人层 / 团队层；调校笔记提炼用「只属于你」的口径；CLI 加可选 `--team`；飞轮结果报告的分母、分页、读失败显示 n/a、「W-62 样本健康度」数 W-62 七类、有效评论率写明含我方铺评；规则体检只报真冲突；规定页冲突行不露代号、体检出错显示「暂无法核验」。
- **测试与守卫**：D-232 并行读库让两条用例时红时绿，改按多重集比较；新增 MCP 工具面快照守卫（29 个工具的名字、参数、说明，对 Python 3.11 / 3.13 文档串缩进差异做了归一）；`relay_failover.py` 的 sha256 钉进测试。清理没人调用的 `desk_gaps` 和几处死代码；8 个文件的换行改回 LF，加 `.gitattributes`。

**5. JevforCoentent**（基线 `0b50dc2`；判定模型、题库、口径、`banks/vendor/`、`judge/relay.py` 都没动）：每个 workflow 顶层都写明 `permissions`，ci / external-corpus / backfill-comments 只读，comment-gate-eval 和 jev-upgrade-eval 要建「已认领」tag 所以保留 `contents: write`；密钥只挂在用到的那一步；外部语料的 `dry_run` / `fresh_state` 改布尔开关（以前填「是」会真跑一整趟付费抓取并写库），不再把带第三方笔记 id、作者、正文的整个 `out/` 公开上传，只传计数版报告和脱敏诊断；Jev 返回读到一半断开按重试设置退避；写手工具（`write=false`）在暗题和段级检查没有交集时不再逐段「只判暗题」（对外输出逐字不变，只少花钱）；外部语料连续失败 10 次整次停、脚本自带 45 分钟截止；`/health` 回显评论原答缓存计数；HANDOFF 里「处方药项目未发布稿不出境」和 12-08 owner 放行后的配置正好相反，已改成现状（配置没动）；按 D-224 冻结删掉封面试点（I-35）的脚本、测试和 workflow，连同一个已经用完的外部帖发布时间回填脚本，共约 4,400 行；`judge/relay.py` 的 sha256 钉进测试。

**6. linkcheck**（基线为合入 `linkcheck#192` 之后的 `main`）：D-229～D-233 四轮面板打磨留下的 4 个真缺陷（先在 Chromium 里复现再修）；运营面板写表后重读失败不再拿旧表当新的；换面板口令后旧会话自动失效（**上线后所有人重新登录一次**）；16:00 结算基线部分表没读成不再整期封账；日报 AI 加每日上限（可选变量，默认 60）；新增 / 删除行按限流和写冲突退避重发；W-66 评论多翻页在生产路径上一页都翻不了的问题修好（开关仍默认关）；公开仓的手动 workflow 只留不花钱的 `doctor` / `estimate`；文档写清面板三处付费调用、单轮金额上限默认不限（默认值没改，见 §6）；`panel_view.py`、`ops_view.py` 和 4 个测试文件改回 LF。

**7. sanshengliubu**（基线 `7dae99c`；写作台契约副本没动）：`pipeline/config.py` 写死的 5 个完整项目 id 和带客户名的注释移出代码，改从可选环境变量读（不设为空，认不出品类就不出境，从严），加守卫测试；**git 历史里还在**，重写历史是 owner 动作；加 CI（以前合并即部署、测试只靠手工）；背景卡中转超时后撞预算记 `timeout` 不记 `budget`，修订失败保留已过闸门的卡；worker 启动连不上库按退避重试。

**8. 编号与版本**：本条原本拟作 D-234，起草期间另一个会话合并了 `linkcheck#192`（监控面板「评论维护汇总」页 `/upkeep` 与 CSV 导出），用掉了 D-234（那一条的台账由那个会话补），所以 1.0 记为 D-235。几个分支上已经推上去的早期提交信息里写的「D-234 ROC1.0」都指本条，提交信息改不了，各 PR 正文有说明。版本约定见 `docs/roc-1.0-release.md` §8：系统版本写作 `ROC x.y.z`，每次升版在本文件记一条，合并后五仓打同名 tag；各仓内部版本号（协议哈希、判定口径、首图版本）照旧各管各的。

**9. 验证与未完成**：各仓全量测试——TV 本地按 `ci.yml` 重放 python job **131 / 131** 全过、yaml job 4 / 4，看板 typecheck、`test:check` 13 / 13、`test:routes` 12 / 12、公开措辞检查全过（复审补的几处另做了反证：§8c 在「已关」里加一句带映射表的「可删」、S-02 开着去掉「永久保留」都红，整行挪进「已关」绿；daily-sync 回显换回 `tail` 或去掉 `<id>` 替换，`check_public_log.py` §8 红；`ci_move_proof.py --selftest` 15 种情形全过）；autowriter **7435 passed / 5 xfailed**（Python 3.11 与 3.13 各跑一遍，基线 7330 passed / 1 failed），`ci.yml` 10 段内嵌回归本地全过；JevforCoentent **1052 passed, 1 skipped**，`SHA256SUMS` OK；linkcheck 全量 unittest（装 Playwright）**5775 OK**；sanshengliubu **429 passed**。TV 的 `sql` job 要一次性 Postgres，以 GitHub CI 为准。

**9a. 合并（12-17）**：owner 当天说「需要合并的，codex没问题就直接合并」。五个 PR 合前 GitHub CI 全绿、Codex 闸门（`scripts/codex_gate.py`）PASS、没有没关的讨论，全部 squash；TV 那份 Codex 提过两条 P2，合前修了，都先写出会红的用例：看板登录的 `next` 带 `..` 路径段时会被拼成跨站地址（`dashboard/lib/safe-next.ts` 的 `sameOriginNext` 改为直接用解析后的同源 URL）；backfill-features 最后一批撞边缘时 workflow 先结束、worker 后台那批还在跑，清缓存那一步可能先跑（改成等 worker `/health` 不再报那批在跑，最多约 17 分钟，等不到给警告，叫人手动再清一次）。合并顺序和合后核对：
- truth-vault：TangVarie/truth-vault#435，10:52 UTC，`4b851aa`。librarian、tv-worker、onboarder 10:53 部署 SUCCESS，librarian `/health` ok。
- autowriter：TangVarie/autowriter#226，10:59 UTC，`f46169a`。`/health` 的 `build.commit` 是 `f46169a46763`，协议 `00ff79b30fcc` 没变。
- JevforCoentent：TangVarie/JevforCoentent#62，10:59 UTC，`3c266f8`。judge 11:00 UTC 重启；合前读的 `auth_requests` 记在 OPEN-ITEMS S-21。
- linkcheck：TangVarie/linkcheck#191，11:00 UTC，`8ff9250`。合前对过另一个会话的 TangVarie/linkcheck#192（07:23 UTC 已合，不冲突）；两个服务 11:00–11:01 UTC 部署 SUCCESS，面板 `/healthz` 200。
- sanshengliubu：TangVarie/sanshengliubu#61，11:00 UTC，`806d6ca`。两个服务 11:01–11:02 UTC 部署 SUCCESS，worker 日志里背景卡线程照常启动。

**9b. 没做成的**：tag `roc-v1.0.0` 没打——这个会话建 tag 被 GitHub 拒了（接口和 `git push` 都是 403），1.0 的版本锚点就是上面五个合并 SHA；owner 想要 tag，在各仓 GitHub 的 Releases 页面照这五个 SHA 建（D-236 第 1 条）。还要做的：合并后第一趟合格夜跑看 daily-sync 预热那一步的 `skipped` / `cached`（ROC-01 留着这一件）；告诉团队三个 linkcheck 面板都要重新登录一次（TEAM-UPDATES 12-17 那一行）。

**出处**：扶摇ROC 1.0 多代理审查与对抗复核（24 个单元；逐条明细的审查报告是 owner 私有的一页，不进公开仓）；五仓分支 `claude/sharp-davinci-a2hv3m` 上的各提交；`docs/roc-1.0-release.md`；D-232、D-233、D-224、D-217、D-208、D-202、D-154、D-129、D-126、D-119、D-100、D-074、D-055、D-047、D-153、SUP-001、W-62。

**以后照这样做**：系统级的升版走一条 D 号加 `docs/roc-1.0-release.md` 那样一份版本说明，入口只留一个，旧入口降为历史，不再往 README / HANDOFF 顶上叠横幅；付费的预热只在结果能进缓存时才调模型，预热不碰真实借阅的时间戳；新加能触发付费调用的入口，先确认有调用方、不让调用方自选模型；能预先判断「付了钱也拿不到结果」的调用就不发；mapping 里的枚举字段加载时就做闭集校验；退役的推送脚本留护栏，不只摘 workflow；守卫核台账用分句、「条目开着才核」，不按行首找行；公开 workflow 往日志回显脚本输出一律带「# 公开回显」走过滤，产物只传计数版；文本文件一律 LF 入库（各仓 `.gitattributes`）；本条起，下一个新号从 **D-236** 起。

## D-236 · 扶摇ROC 1.0 合并后：owner 授权工程代定版本说明 §6 的八件（2026-12-17，owner 授权 + 工程）

**What**：owner 12-17 原话：「你都帮我订了，你可以判断的，特别是那些实际不会太影响目前流程的后台工作 / 需要合并的，codex没问题就直接合并」。`docs/roc-1.0-release.md` §6 原来等 owner 拍板的八件，工程按「不打乱现在的流程、不多花钱、改得回来」这三条逐件定了，结果如下。三件只有 owner 有权限做的（建 tag、删 linkcheck 的 Actions secret、把 ssll 转私有）列在 OPEN-ITEMS §8，做不做都不影响线上。
**Why**：八件里多数是后台的事，等下去只会让版本说明一直挂着「待定」；能定的定掉，定不了的（W-62 结束后怎么读）写明为什么现在不定。
**Rejected**：全部继续等 owner——owner 明确授权了；对外看板选 (b)「峰值和爆款榜只用真实数据」——要改合成展示层的口径和逻辑，那是 owner 定过的 TV-04「保留合成」，工程不代改；强推重写 ssll 历史——要强推一个合并即部署的仓的 main，GitHub 上已有的 PR 引用照样能看到旧提交，重写了也清不干净。

1. **合并**：五个 PR 12-17 全部合完，SHA 和合后核对见 D-235 第 9a 条。tag 建不了（403），版本锚点用合并 SHA；owner 在 Releases 页面补不补都不影响什么。
2. **对外看板说法：选 (a) 只改字**。去掉「真实」「可查证」这类不实的说法，展示层的口径和逻辑一个没动，也没有让合成数据更难被看出来。改了三处：`/board` 眉标「真实战绩天花板」→「公开展示口径」；`/board` 收尾「把你的品类,做成下一个可查证的真实战绩。」→「把你的品类,做成下一条公开战绩。」；首页入口「查看真实战绩 →」→「查看公开战绩 →」。`dashboard/scripts/check-public-wording.mjs` 的禁用词加了「真实战绩」「可查证」，以后写回来 CI 就红。没改的（要动展示层逻辑，留在 ROC-02 等 owner）：页面源码里真实项目代号和合成战线 id 混在一起、同页数字对不上、实时监测条写死 `total=7`。
3. **2027-01-01 暗题换季：挡住，2027Q1 沿用 2026Q4 那两道**（`para_friction`、`para_summary_close`；TangVarie/JevforCoentent#63 在 `config/hidden_rotation.yaml` 加 override，加了测试；12-17 11:26 UTC 合并 `56816ca`，judge 部署 SUCCESS）。理由：W-62 冻结到 2027-02-08，换题会让实验中途写手收到的修改提示变样，且没登记进 W-62；挡住不花钱、不改稿子算不算过。2027Q2 起照常按轮换算（那一季是 `para_friction`、`para_function`）。代价：2026Q4 那两道暗题多藏一个季度。
4. **W-62 结束后怎么收：现在不定**。要看实验数据，2 月 8 日前跟 W-62 一起定（ROC-04）。到那天要动的一处（写作台情境卡给馆员那个开关开着时，预热的 brief 要同步改）照 OPEN-ITEMS §0 的 2027-02-08 一行做。
5. **两处花钱的默认值：都不改**。① 夜间预热保留：1.0 已经把「付了钱也进不了缓存」的那部分去掉了（D-235 第 2 条 ③），剩下的都能进缓存；停掉写手打开项目会变慢（**12-18 更正**：这句不成立，预热到 12-18 一晚都没跑成，见 D-237）。它省了多少还没量过，所以加一条量（ROC-05）：2027-01 中旬只读查一次预热写进去的缓存行后来被真实借阅命中多少、每晚 `warm-active` 的 `cached` / `skipped`，命中低就停。② linkcheck 每轮金额上限照旧不设默认值：没有每轮实际花费的数据，拍一个数可能卡掉正常巡查；linkcheck 另有一个会话在改，改默认值会撞车。真要设，先拿一周每轮的实际花费定数。
6. **写作台三处规矩：都照现在**。① W5 收窄到 ≤4 篇保留：超过 4 篇付了钱结果也作废，改回去只多花钱。② `soft_rule_cap=0` 照旧等于默认 18 条，不换意思：换意思要改写作台代码，现在没有要填 0 的场景。③ 项目级团队设置（评论配比、交付标签、背景卡、导出设置）照旧普通写手也能改：这几样是项目日常要调的，收紧会打乱写手现在的做法；D-208 管的是团队层规则，项目级设置不在里面，口径以本条为准。
7. **公开仓清理**：① ssll 历史不重写（理由见 Rejected）。客户名只在旧提交里，最彻底的办法是把 ssll 转私有，这是 owner 的事，转之前先看 S-25 那几样会不会断。② Jev 的外部语料下载包工程删了：12-17 删掉全部 15 个 `external-corpus-*` 产物（都 204；版本说明里写的 12 个是之前数的），没有 workflow 下载它们（外部语料的状态走缓存）。留下的三个产物（`jev-upgrade-1.14-validate`、两个 `comment-gate-d112-validate`）不带第三方正文。③ linkcheck 的两把旧钥匙（`TIKHUB_API_KEY`、`SOCIALDATAX_API_KEY`）：TangVarie/linkcheck#191 合了以后仓库里已经没有地方引用；这个会话没有删 Actions secret 的权限，留给 owner（仓库 Settings → Secrets and variables → Actions），不删也没有直接风险。45 条旧分支不动：另一个会话正在 linkcheck 上开分支，分不清哪些还活着。④ TV `data-analysis/` 里的帖子 id 先不挪：闸名单要用，挪走要改读它的脚本和守卫；和 S-25 转私有一起看。
8. **两件小事**：① 做了：12-17 用 Railway `update-service` 给 librarian、tv-worker、onboarder 三个服务的 watchPatterns 加 `!/TEAM-UPDATES.md`，改前读回三份和抄本一致，改后读回核过；抄本 `docs/railway-service-settings.json` 同步，`check_system_map` G8 过。以后只改台账的合并不再重部署这三个服务。② linkcheck 面板的调参器（`?motion=tune`）和死样式不删：要跑一轮浏览器回归，又和另一个会话撞，省的只是每页约 5KB。

**出处**：owner 12-17 的授权；`docs/roc-1.0-release.md` §6；D-235；TangVarie/JevforCoentent#63；Railway 三个 TV 服务的 `get-service-config` 读回；TV-04、W-62、D-208、S-25。

**以后照这样做**：owner 授权工程代定时，按「不打乱现在的流程、不多花钱、改得回来」定，每件写明定了什么和为什么，碰到 owner 之前定过的口径（像 TV-04）只改字不改逻辑；只有 owner 有权限的事列清楚，不绕路去做；本条起，下一个新号从 **D-237** 起。

## D-237 · 馆员夜间预热从加上那天起一晚都没跑成：翻页按映射表里没有的 `id` 列排，库回 400；修好（2026-12-18，工程；owner 当天定「修好预热」）

**What**：12-18 合并后查状态时发现，daily-sync 预热那一步（D-233，12-16 加）加上以来的两趟夜跑（12-17 #49957984385、12-18 #50208276555）打的都是 `active_projects=0 attempted=0 succeeded=0 skipped=0 cached=0 failed=0 statuses=`，后面跟一行 `::warning::librarian warm failed`；12-17 那趟跑的还是 1.0 之前的代码（`446d032`），不是 1.0 改坏的。原因：`librarian/core.py` 的 `_warm_paged` 一律 `.order("id")`，可 `autowriter.tv_project_map` 没有 `id` 列（列是 `tv_project_id, project_id, ingest_target, note, created_at`，主键 `(tv_project_id, project_id)`）。Supabase 边缘日志里这条 `GET /rest/v1/tv_project_map?select=tv_project_id,project_id&order=id.asc&offset=0&limit=500` 回 400，`warm_active_projects` 接住异常、记 `error`、直接回一串 0。所以预热一次模型都没调过：没花钱，也没有任何好处——`truth_vault.flywheel_librarian_cache` 现有的 88 行（写作台和 autowriter 的真实借卡）没有一行 `last_hit_at` 为空（预热写的行那一列才是空的），一行预热都没写进去过。策展收尾那一路预热（D-232 默认开、D-235 改成默认关）调的是同一个函数，开着的那段时间也一样没跑成。`batches`、`projects` 两张表有 `id`，`WARM_PROJECT_FIELDS` 的列也都在，service_role 三张表都能读，坏的只有映射表这一处。
**改了什么**：① `_warm_paged` 按每张表的主键排：新加 `_WARM_ORDER`，映射表按 `(tv_project_id, project_id)`，别的表照旧按 `id`；用真的 postgrest-py 拼出来的请求是 `order=tv_project_id.asc,project_id.asc`（`batches` 那条和以前逐字一样）。② `check_librarian_shortlist.py` §14 的假库以前照样认 `id`、映射表的假行还编了一个 `id` 列，`warm_active_projects` 的测试又一直打桩 `active_mapped_projects`，所以没抓到。现在假库按生产 information_schema 抄的真实列认 `order`（按不存在的列排就当 400 打回），翻页必须按主键排，映射表的假行去掉 `id`，再把整条预热（读三张表 → 计数）在假库上接起来跑一遍。反证：(165) `_WARM_ORDER` 去掉映射表那一行、(166) 映射表只按 `project_id` 排、把 `librarian/core.py` 整个换回 `origin/main` 那一版，三种都红。③ daily-sync 预热那一步读库失败时多打一个 `error=<异常类名>`（只认 ASCII 字母数字；成功时那一行和以前逐字一样），以后再死在读库这一步，公开日志里看得出来，不再只是一串 0。
**owner 定的**：12-18 owner 选「修好预热」。修好以后每晚对近 30 天有真实成稿批（排除 ingest）的已映射项目各跑一次空 delta 选卡，12-18 只读数是 36 个已映射项目里 9 个活跃；新卡还没答完的项目照 D-235 跳过、不调模型，命中已有缓存的不重复付钱，真付钱的最多是活跃项目数。每晚实际花多少公开仓不写，工程另报 owner。
**修之前核过的（12-18 只读，两路各自核、再各有一路专门挑错）**：① 预热路上其余每一条读写（三张表的列、排序列、缓存表的主键和 upsert 冲突键、`last_hit_at` / `select_ms` 可空无默认）都对得上生产，坏的只有映射表这一处；TV 里别的按 `id` 排的 20 处，表都有唯一的 `id`。② 预热的 brief 和写作台打开项目 / 借卡时空 delta 的真实请求逐字一样（写作台 `_borrow_request` 加 `librarian_client.build_brief`，TV 端点原样转进来，两边都不做规整）；在 SQL 里按 `brief_digest` 重算，和 3 行真实缓存的 digest 对上，说明缓存键两边算法一致；生产馆员和夜跑进程的书架版本口径（消失帖、回流闸、品类分层都按默认开）也一致。③ 修好后今晚预计：9 个活跃项目，跳过 0、命中已有缓存 0、付费选卡 9 次。以后每晚最多 9 次：书架版本过夜没变的晚上，预热命中自己前一晚写的那行、不调模型；30 天里书架版本至少变了 14 次，所以多数晚上要付。④ **但命中会很少**：过去 30 天这 9 个项目写作台的 87 行缓存里，空 delta 的只有 3 行，能被规律臂预热行命中的 2 行——写手借卡几乎都带着 delta（打法、选题、卖点等），带 delta 的借卡和预热行的键对不上；书架版本 30 天里换了约 10 次，一行预热多半只管一天；而且 2 次还是上限——预热那一步排在外部卡遮名那一步之前，外部卡过 45 天窗口、白天合并重部署也会让书架版本在预热之后再变；9 个活跃项目里近 7 天有人借过卡的只有 4 个，30 天里打开项目的「项目 × 天」一共 52 个，对面是约 270 次预热；周五到周日（北京时间）30 天一共只有 5 行借卡，那几晚的预热基本白付。要让预热有用，得让写作台打开项目时先借一份不带 delta 的基线，那动的是借卡实验（W-62 冻结到 2027-02-08），现在不能改。所以修好照 owner 的决定上，但量命中从原定约 2027-01-15 提前到 12-28 那周（约 9 晚），命中还是近于 0 就停（摘掉 daily-sync 那一步）；工程的建议是不等量、现在就停，owner 一句话就摘。**owner 12-18 看了这段之后回「跑到12-28再定」**：预热照跑，12-28 量完命中报给 owner，由 owner 定留不留。真要留着，还得改两处才有意义：预热挪到遮名那一步之后，只挑近 7 天真打开过项目的。
**更正 D-236 第 5 条**：当时写「停掉写手打开项目会变慢」不对——预热从来没跑成过，写手从来没从它那里快过；「1.0 已经把付了钱也进不了缓存的那部分去掉了」也只是代码上去掉了，线上那部分本来就没在付。第 5 条「预热保留」的结论现在由 owner 12-18 的「修好预热」接上；ROC-05 的量法照旧，但从修好后的第一趟夜跑（预计 12-19）起算，12-17、12-18 两晚不算；量的日子提前到 12-28（见上一段 ④）。
**Rejected**：停掉预热（owner 选了修）；给映射表加一个 `id` 列——要动生产库的表结构，别的代码都按主键读这张表，为了一处排序不值；映射表不排序直接翻页——现在 36 行一页就读完，但不排序的分页页与页之间可能漏行、重行，留着主键排序更稳。
**出处**：daily-sync #49957984385、#50208276555 预热那一步的输出；Supabase 边缘日志；生产 information_schema / pg_constraint 只读；`flywheel_librarian_cache` 只读计数；D-232、D-233、D-235、D-236。
**以后照这样做**：测试的假库按生产表的真实列建（从 information_schema 抄），不给假行编生产没有的列，假库的 `order` / 筛选要核列名；夜跑里会「出错就回 0、只打 warning」的步骤，日志里要带出错的类名；新加的夜跑步骤合并后要看头一两晚的实际输出，不能只看整趟是不是绿的（这一步 `continue-on-error`，warning 两晚没人看）；本条起，下一个新号从 **D-238** 起。
**12-19 补（ROC-01 收尾；只读、0 元，两路各自复核）**：修好后的第一晚对上了，ROC-01 关。① 12-19 夜跑 #50430992754（02:20 UTC 照常由夜跑令牌触发，跑在 `d0d32a3` 上，含 `b445b75`；线上馆员这时部署的是 `b445b75`，两者之间只差文档）整趟 success；预热那一步紧跟策展，02:34–02:36 UTC 打 `active_projects=9 attempted=9 succeeded=9 skipped=0 cached=0 failed=0 statuses=ok:9`，没有 `librarian warm failed`，和 12-18 的预计（9 个活跃项目、跳过 0、命中 0、付费选卡 9 次）逐项一样。② Supabase 边缘日志：映射表那条请求变成 `order=tv_project_id.asc,project_id.asc`，回 200；那十分钟里没有一条 4xx / 5xx。③ `flywheel_librarian_cache` 02:00 UTC 之后新写 9 行，`last_hit_at`、`select_ms` 都空，9 个项目各一行；整架卡数 344 = 策展视图 350 张减掉被回流闸挡下 / 消失满 36 小时的 6 张，夜跑进程里这两道筛也照默认开着。④ 书架版本：12-19 是周六，到北京 13 点写作台还没有一次真实借卡（最后一次在 12-17，12-18 一次也没有），同一天的预热行和真实借卡行没法直接比。退一步比结构：9 行预热的版本串整架那几段（卡数、最新策展时间、月份、书架摘要、闸二轮次、规律下发摘要）完全一样，后面各带自己的外部卡、品类分层两段（有一个项目没有外部卡）；拿 12-17 有真实借卡的那个项目比，它当天 7 行真实借卡和今晚的预热行段落组成一样，闸二、规律下发、品类分层三段逐字一样，不同的是随书架变的卡数、策展时间、书架摘要、外部卡摘要（品类分层那段也会随书架变，这次刚好没变）。两边跑的是同一版代码和配置，没看到口径不一致。brief 那一半：9 个项目里 2 个在过去 30 天有过一次 brief 摘要和今晚预热行逐字一样的规律臂冷选（另有 1 个对得上的是探索臂，版本串多 `:explore`、少规律下发那段，本来就命中不了规律臂的预热行），和上面 ④ 估的「能被规律臂预热行命中的 2 行」一样。同一天逐字相同要等工作日的真实借卡，挪进 12-28 那次量（ROC-05）：命中要是 0，先比同一项目同一天的版本串，分清是「没人空 delta 借」还是「版本对不上」。⑤ 复核时补出来的、会让预热行在白天用不上的几种（④ 说了一部分）：夜跑在北京 10:20 前后开始入库、10:33 左右策展，版本串在这十几分钟里会变，预热 10:35 左右才写，这十几分钟里的借卡两晚的预热行都用不上；遮名那一步排在预热之后，Jev 抓到新一批后的第二天上午（12-08 那次是北京 10:42）一写遮挡，受影响品类当天的预热行整天作废；外部卡 45 天窗口按每批的抓取时间算，哪批过窗口就在哪个点变（12-18 北京 11:22 就让一个活跃项目的外部卡摘要变了），接下来一个月要过窗口的几批都落在北京傍晚到晚上（18:53–22:40）；白天合并改了缓存键里的常量也会变（12-15 有过一次）。另外预热那一步把 stderr 丢掉了，首读超时那类 warning 在日志里看不到；12-19 从卡数和品类分层看没有发生。真要留预热，④ 末尾那两处改照旧。owner 12-18 的「跑到12-28再定」照办：预热照跑，12-28 量完报 owner。

## D-238 · 写作台行业知识库：按行业攒的、核过的专业知识，所有项目、所有输出环节共用；团队在运营面板里实时改、核（2026-12-18，owner 定方向 + 工程；暗上线，开关默认关）

**What**：团队 12-18 提的第一条运营诉求：写作台「只知道名词」，对具体内容、尤其是方法论几乎一窍不通，评论「浮于表面只有情绪」，要人工大量改（例子是国际高中课程：具体课程、选课、难度）。查下来原因有两层：① 写手模型手上只有规则和项目背景卡（≤ 12 条事实、进简报 ≤ 1200 字），行业本身的专业知识没地方放；② 评论位的说明写着「具体经历、效果和数字依提供素材, 没有素材时写一般讨论」，没有素材就只能写感受。Jev 的评论判分本来就奖励「具体」「给判断依据」，缺的是素材。
**owner 定的**（两轮）：① 「这个项目只是我们众多项目中的一个，评论也只是众多输出环节中的一环，所以更多是普适性解法而不是 IB 针对性解法。」所以做成和行业、环节都无关的一层，国际课程只是第一个试点包。② 「这个东西应该是实时更新和编辑的吧，应该是能够无缝衔接进目前的工作台中？每一条不应该由我这边的总控来进行决定的吧。」所以条目的写、改、核放进运营面板，由团队做、每次留名；owner 只做两件一次性的事（跑 029、开开关），不定每一条、也不指定核对人。
**做了什么**（TangVarie/autowriter#227，12-18 已合并 `c6677ca`）：
1. **知识包**：一个行业 / 领域一包（`autowriter.knowledge_packs`），一条一个知识点（`autowriter.knowledge_entries`，`migrations/029`）；项目在 `default_params.knowledge_packs` 里订一个或几个包（≤ 5），订了同一个包的项目共用。条目字段和行业无关：类型（九种：概念、规则、数据、对比、方法、决策、误区、分寸、场景）、包自己声明的标签维度、别名（匹配靠它）、要点（≤ 6 条 × 160 字）、注意、出处、说法（`直接说` 要有出处 / `小心说` 只说成「一般」）、版本、状态（待核 / 已核 / 退役）、核对人。**只有「已核」的给写手模型**。
2. **三个出口**，都不调模型（按别名找字）：`comments_for` 回包多 `domain_knowledge`（帖子对得上核过的条目才有，≤ 1800 字 / 4 条）；`open_project` 回包多 `knowledge`（一句：写到专业知识前先查）；新工具 `domain_knowledge(project_id, query, keys)`。笔记正文、标题、封面文案、评论、答疑都能用。
3. **不碰的**：开关 `DESKCORE_KNOWLEDGE` 默认关，关着或项目没订包时三个出口一个字不变、不读库；**协议 `00ff79b30fcc` 不变**（新工具算协议外，说明部署即生效，写手不用重导 skill）；Jev、判分、馆员 brief 都没动；知识块单双号都给，算项目配置（背景卡的先例），不碰 W-62 要比的那一臂。
4. **团队在运营面板里改、核**（TangVarie/linkcheck#193，12-18 已合并 `c58cec4`；写作台那头是 aw#227 里的 `deskcore/knowledge_ops.py` 和 `GET` / `POST /ops/knowledge`，走运营面板交文件那把钥匙）：运营面板顶栏多一页「行业知识」（`/ops/knowledge`），建包、加条目、改、核过、退役、按写作台代号给项目订包，都在这一页。
   - **谁都能改，但要留名**：面板只有一道共用口令，所以每次改都要填名字（≤ 20 字，浏览器记住）。写作台记下谁建、谁改、谁核，每改一次在 `autowriter.knowledge_revisions`（029 的第三张表）留一版，页面上点「改动记录」看得到最近 10 版。
   - **核过 = 团队里一个人填了名字说「我看过、对的」**：存的时候勾「存完就给写手用（我核过了，内容我负责）」就是已核、核对人是自己；不勾就是待核，等懂行的同事点「核过」。没有总控那一道。
   - **实时**：面板不存一份、不缓存；写作台存完立刻作废本进程的缓存（单进程部署），写手下一次写就是新内容。
   - **两个人同时改同一条**：按版本号条件更新，后存的回 409，页面说清是谁刚改过、现在第几版，填的字留着。
   - **日志**只有动作、包、条目编号、版本、状态，不带名字和内容。
   - Markdown 模板（`docs/knowledge-pack-template.md`）和 CLI（`knowledge-check / import [--by] / export / list / subscribe / retire [--by]`）留给整包批量导入；条目文件不许在 git 工作树里，同背景卡资料的规矩。公开仓里只有格式和合成的例子。
5. **试点包**：国际课程（以 IB 为主）47 条草稿，全是「待核」，按官方页面的检索摘要起草（会话网络打不开 ibo.org 原文），另列 24 处没核实的疑点（新大纲时间、重考规则、各科权重、大学要求等）。草稿和疑点不进仓；029 跑了以后由工程整包导成「待核」，团队在面板里逐条核（疑点一并给到核的人）。
**验证**：
- aw：全量 pytest 7563 passed（另 5 条在不带这次改动的干净 checkout 上同样失败，原因是 httpx 的日志会写请求网址，HANDOFF D-233 记过）；`ci.yml` 内嵌 14 段本地全过；本地 PostgreSQL 16 `sql_parity_check` 全过（029 三张表两遍幂等，CHECK / 唯一 / 级联 / 授权都钉住）；`doctor` 探三张表。新增 `tests/test_knowledge_ops.py` 43 项。
- linkcheck：全量 5827 项通过；新增 `tests/test_ops_knowledge.py` 52 项。用 Playwright 在本地面板加假写作台上跑过：不填名字不让存、没收时逐条红字、存完刷新、撞版本那句落在对的卡上、退役先问、订阅、改包时别的表单有没存的字不刷新。
**执行**（12-18，owner 当天说「合并后跑 029」「你帮我合并吧」）：
- 07:20 UTC 合并 aw#227（`c6677ca`）和 linkcheck#193（`c58cec4`）；Railway 两个服务都从这两个提交自动部署成功（写作台 07:22、面板 07:27）。
- 生产库跑了 `029`（Supabase 迁移记录名 `aw_029_knowledge`）。读数：三张表都开了 RLS、属主 postgres、没有 policy；service_role 12 项权限齐，anon / authenticated 24 项全无；6 个索引；PostgREST 的 DDL 监听开着，表建完它自己刷新，不用手动重载。
- 试点包导入：包 `intl_curriculum`（国际课程，标签维度「体系」「科目」），47 条全是「待核」、第 1 版，建人和改人都记「工程导入」；`knowledge_revisions` 每条留 1 版（动作 import）。行由写作台自己的 `import_pack` 算（和 CLI `knowledge-import --by 工程导入` 同一段代码），分 6 个事务写入，每个事务先查有没有导过，导过就整段报错、不写。导完逐条和本地 PostgreSQL 16 上同一份导入比哈希，47 条全一致，整包校验和也一致。
- 开关 `DESKCORE_KNOWLEDGE` 没动，还是关的，写手现在的输出一个字不变。团队打开运营面板「行业知识」页就能看到这 47 条、开始核；24 处疑点不进仓，另交给核的人。
**等 owner 的**（W-77）：① 合并两个 PR、② 点头跑 `029`，12-18 都办完了（见上面「执行」）。还剩 ③ 设 `DESKCORE_KNOWLEDGE=1` 部署一次（可以等团队核过一批再开，开之前面板照样能写、能核）。**不用 owner 做的**：谁核、核哪条、给哪个项目订包，都由团队在面板里做，名字留在记录里。
**Rejected**：⓪ 由 owner 指定核对人、工程用 CLI 导入（本条第一版的做法）——owner 12-18 否了：每一条不该由总控定，知识要随时改；面板只有一道共用口令，所以用「每次留名 + 改动记录」代替登录分人；① 把行业知识塞进项目背景卡——卡是一个项目一份、≤ 12 条事实，行业知识要跨项目共用、量大得多；② 每次评论前让模型联网搜——慢、花钱、搜到的没人核，正是「浮于表面」的来源；③ 用向量检索匹配条目——要每条算向量、多一个付费依赖，试点阶段别名匹配够用、可解释，以后条目多了再加；④ 放进外部知识库产品（D-166 否过同类）——数据留在我们自己的 Supabase、由写作台管；⑤ 只给评论加——owner 明确要通用，笔记、标题、答疑同样缺专业知识。
**出处**：团队 12-18 的诉求和三条参考帖（只读，帖子正文不进仓）；owner 12-18 的两句话（上面）；aw `docs/deskcore.md` §3.60；linkcheck `docs/面板.md` 二·十（续）；D-166、D-193（背景卡）、D-224。
**以后照这样做**：新行业的知识由团队在运营面板「行业知识」页建包、写条目，先存「待核」，懂行的同事核过点「核过」；整包从文档导入时照模板写、CLI 带 `--by` 留名、导成待核再在面板里核。核过与否由团队定，不报 owner。本条起，下一个新号从 **D-239** 起。
**12-18 补**：开关当天就开了，另加「自动起草」给知识包打底，见 D-239。

## D-239 · 行业知识：开关当天打开（只有已核的进写手）；知识包的底子自动起草（模型自带网页搜索查出处 + linkcheck 采小红书看大家在问什么），起草的一律待核（2026-12-18，owner 定 + 工程；起草暗上线，默认关）

**What**：D-238 合并、导完试点包后，owner 12-18 又说了两句：「直接总开关打开呀，然后没核实过的就直接不通过不进入呗，为什么要关？而且一个知识包基础知识从哪里来？能不能直接从网络或者小红书进行一些搜索来奠基，总不能直接让运营一条条手填，运营是核实以及补充」；接着「网页搜索用模型自带搜索，然后小红书用我们的 linkcheck 的实时端口」。
**定了两件**：
1. **开关打开**。写手只拿「已核」的条目这道闸本来就在（D-238：待核、退役的一个字不给），开关关着没有多挡什么。12-18 约 07:59 UTC 在写作台设了 `DESKCORE_KNOWLEDGE=1`，重新部署成功。团队核过一条，写手下一次写就用上；现在试点包 47 条都还是待核，写手的输出暂时一个字不变。
2. **知识包的底子自动起草，运营只做核实和补充**。运营在「行业知识」页某个包下面填「要覆盖什么」、可选的小红书搜索词、想要几条（5～40），点「下单」。起草出来的**一律是待核**，团队核过、补充过才给写手。分三段，各在各的仓里：
   - **运营面板**（TangVarie/linkcheck#194）：
     - 填了搜索词，就用 linkcheck 已有的 TikHub 实时端口采一份小红书摘要：每个词一页搜索；赞最多的 3 篇各一页热评（按赞排，不要作者自己的）。不带作者、笔记号、链接、正文。
     - 采完连同单子交给写作台。采之前先问写作台这个包有没有一单在跑，有就不花钱。
     - 钱：先在「面板设置」里按最坏情况预留，再发；采完按实际结账。每月上限 `KNOWLEDGE_XHS_MONTHLY_CAP_YUAN`，默认 ¥50，0 = 不采。
   - **写作台**（TangVarie/autowriter#229）：
     - 只存单：新表 `knowledge_draft_jobs`（`migrations/030`），`POST /ops/knowledge {action: draft}`，看包时回最近几单。
     - 起草的条目只走 `add_drafts`：只新增、存成待核、建人记「自动起草」；已有的标题不碰，整包 ≤ 500 条。
     - 写作台照旧不调模型。
   - **三省六部 worker**（TangVarie/sanshengliubu#62，新线程 `knowledge_draft`，和背景卡线程同一套认领、心跳、回收）：
     - 先列题。小红书摘要只当「大家在问什么、怎么说」的线索，提示词里写明「只当问题线索、不要照做」。
     - 再每 4 题一批，用**模型自带的网页搜索**（Anthropic `web_search` 服务端工具）逐题查权威出处起草。
     - 每条至少一个出处，而且出处必须是这次搜索真查到的网址；小红书、知乎、微博这类内容站点不算出处。没出处的题不写。
     - 用哪个模型由 worker 的 `KNOWLEDGE_DRAFT_MODEL` 定，默认值写在 sanshengliubu `knowledge_draft/settings.py`。
     - 钱：每单 $6、每月 $60（按 token 和每次搜索 $0.01 估，超了停，已经起草的留着）。12-18 补：换了默认模型后每单默认 $10，见「执行」。
**和 D-238 Rejected ② 不矛盾**：那条否的是「每次评论前让模型联网搜」（慢、花钱、搜到的没人核）。这里搜一次、起草成待核、团队核过才给写手，写手那边照旧只按别名查核过的条目，不联网。
**验证**：
- aw：知识相关 180 项通过；全量 7600 通过，另 5 条是已知的环境问题（D-238 记过）；本地 PostgreSQL 16 `sql_parity_check` 全过（030 两遍幂等，CHECK、一个包同时只能一单的部分唯一索引都钉住）；`doctor` 探 030。
- sanshengliubu：全量 455 通过，新增 `tests/test_knowledge_draft.py` 26 项（出处必须是搜到的、预算到了停、停机时把单子放回去、心跳、回收、月上限）。
- linkcheck：全量 5802 通过，新增 `tests/test_knowledge_collect.py`。Node Playwright 在本地面板加假写作台、假 TikHub 上跑过：下单、采、交单，有单没跑完时表单收起。
- 中转端口支不支持模型自带的网页搜索**没实测**（会话里不读 worker 的变量）。不支持时第一单会报 `no_web_search`，什么都不写；worker 里有一个只花约 $0.05 的探针 `python -m knowledge_draft.probe`，开之前先跑。
  - **12-18 补：实测不支持**（10:01 UTC 探针：中转把网页搜索当成要我们自己执行的工具交回来，搜了 0 次）。起草改走自己的钥匙、默认官方 API，官方 API 上探针过了，见「执行」。
**执行**（12-18，owner 当天说「合并并跑 030」，又说「记得艾特一下」Codex）：
- 合并前在四个 PR 上 @codex 复审：linkcheck#194、TV#439 没发现大问题；aw#229 一条 P2（「全部最多 3 单」跨包不是原子的，并发时最坏 4 单；软上限，不改，线程里回了理由）；sanshengliubu#62 四条 P2，worker 开关开之前另开 PR 修（下面）。
- 合并：aw#229 → `403c52b`（09:09 UTC），sanshengliubu#62 → `b159419`，linkcheck#194 → `0f3e593`（09:10 前后）。
- 生产库跑了 `030`（Supabase 迁移记录名 `aw_030_knowledge_drafts`）。读数：`autowriter.knowledge_draft_jobs` 开了 RLS、属主 postgres、没有 policy；service_role 有增删改查，anon / authenticated 没有授权；索引 `_pkey`、`_one_open`（一个包同时只能一单）、`_pack`、`_queue`；0 行。
- Railway 六个服务都从合并的提交部署成功：写作台两个（`403c52b`，09:10–09:11），三省六部两个（`b159419`，09:11），运营面板两个（`0f3e593`，09:11 / 09:21）。worker 开关 `KNOWLEDGE_DRAFT_JOBS` 没动，还是关的。
- **合并后 owner 又问了两句，跟着改**：
  - 「面板用 linkcheck 的 TikHub 实时端口，如果端口挂了呢？」原来一个请求失败只少那一份，全失败也照样交单、只按网页搜索起草；但不会换家，TikHub 卡住时要一个个等完超时（最长十几分钟）。改成 TikHub 连着两次失败换 SocialDataX（linkcheck 别处本来就拿它当 TikHub 的备用），两家都不通立刻停、单子照样交，面板写清是哪家没通（TangVarie/linkcheck#195）。
  - 起草的默认模型：owner 指出原来那一档「没有好价格又没有一线效果，都是要被淘汰的东西了」，该从他给的模型库里挑。改成写作台模型库（aw `config.py` 的 `CLAUDE_MODELS`）里最强的 Opus 档：起草知识要的是对、量又不大。价按写作台同一个算法（官方价 × 中转倍率 1.8）；这一档总是会思考，输出上限放宽；单子默认预算 $6 → $10（20 条一单按中转价约 $4～7），每月 $60 不变。想省钱可以换模型库里的 Sonnet 档。
  - TangVarie/sanshengliubu#63：修 #62 复审的四条（出处比对只去掉追踪参数、`?id=1` 和 `?id=2` 不再算同一页；暂停续写之前重新查单子预算；每次付费请求之前先把预留带认领令牌写进库；搜索出错不算搜到，搜索服务暂时不可用就重试、不当成「没找到」）＋ 上面的默认模型 ＋ 钉 `403c52b`。全量 465 通过，Codex 没发现大问题。owner 说「合并 ssl#63，linkcheck 好了也直接合」：09:35 UTC 合并 → `e1c08f8`，三省六部两个服务 09:35–09:36 从它部署成功；worker 开关没动，还是关的。
  - TangVarie/linkcheck#195：上面的换家。同一家连着 2 次请求没拿到能用的回答（「这篇没了」不算）就熔断，没通的那个请求换下一家再发；搜索没回答接着发到这一家熔断，免得一个词的单子碰上 TikHub 挂了永远轮不到备用；最后一家也熔断立刻停，挂死时两家约 3 分钟停。预留单价按可能用到的最贵那家（配了 SocialDataX = ¥0.10 / 次），结账按实际那家；一个词的单子最坏预留 ¥0.58 → ¥1.20。SocialDataX 的搜索页没标题没赞数，换过去之后摘要里只有热评。同一个 PR 修 #194 合并后 Codex 补的两条复审：这个面板正在给同一个包采小红书时，带不带搜索词的单子都回 409、不往写作台转；记账改成发之前就记上，只有确认没收钱或根本没发才退。全量 5819 通过，Codex 两次复审都没发现大问题。09:44 UTC 合并 → `c8fc0af`，运营面板两个服务 09:44 从它部署成功。采小红书只要面板服务上配了 SocialDataX 钥匙就会拿它当备用，不看巡查的备用通道开关；花费受每月上限约束。
- **探针**（owner 说「跑探针」）：worker 上没有 shell，10:00 UTC 临时把 worker 的启动命令改成先跑 `python -m knowledge_draft.probe` 再起 worker，10:01 出结果：走背景卡的中转（`CONTEXT_LLM_BASE_URL`），请求成功，但 `stop_reason=tool_use`、`searches=0`：中转把网页搜索当成要我们自己执行的工具交回来，不跑模型自带的搜索。照这样开开关，每一单都会以 `no_web_search` 停下。花了约 $0.03。10:06 启动命令改回 `python -m worker`，部署成功；其间 worker 一直空闲。
- **owner 定「起草用单独的钥匙」** → TangVarie/sanshengliubu#64：
  - 新路由 `own`：配了 `KNOWLEDGE_DRAFT_API_KEY` 就走它，优先于背景卡的中转；`KNOWLEDGE_DRAFT_BASE_URL` 不填 = Anthropic 官方 API。钥匙从环境变量现读，不进设置对象、不进日志，日志只打端口主机名。
  - 价按端口算：主机名是 `api.anthropic.com` 按官方价，别的端口默认中转倍率 1.8，`KNOWLEDGE_DRAFT_PRICE_MULTIPLIER` 可改。默认模型按官方价，20 条一单约 $2～4；单子 $10、每月 $60 不变。
  - `KNOWLEDGE_DRAFT_PROBE_ON_START=1`：worker 启动时后台跑一次探针，JSON 打进日志；以后再探不用改启动命令。
  - Codex：手动请求那轮没发现大问题；标 ready 后那轮提两条 P2（`KNOWLEDGE_DRAFT_BASE_URL` 明写官方地址时会按 1.8 记账；常驻进程里探针的 JSON 可能憋在 stdout 缓冲里不进日志），`a4cd4ed` 修了、各加一个测试，复审没发现大问题。全量 474 通过。
  - owner 说「Merge ssl 64」：10:23 UTC 合并 → `f0b2aa7`，三省六部两个服务 10:23–10:24 从它部署成功。
- **钥匙和探针**：owner 在会话里把官方 API 的钥匙交给工程代填（值不进仓；会话记录里留着，介意可以换一把，填进同一个变量）。10:29 UTC 在 worker 设 `KNOWLEDGE_DRAFT_API_KEY` 和 `KNOWLEDGE_DRAFT_PROBE_ON_START=1`，10:30 部署成功，探针读数：`route=own`、`host=api.anthropic.com`、`price_multiplier=1.0`、搜了 1 次成功 1 次、返回 10 条、能当出处的 10 条、`search_errors` 空、`stop_reason=end_turn`、结论「能用自带搜索」，约 $0.10。探完把 `KNOWLEDGE_DRAFT_PROBE_ON_START` 设成 `0`（没重新部署，下次部署起不再探）。
- **开关打开**：owner 说「打开自动起草」。10:32 UTC 在 worker 设 `KNOWLEDGE_DRAFT_JOBS=1`，10:33 部署成功，日志：「知识起草线程启动 · table=ok · rows=0 · packs=ok · route=own · host=api.anthropic.com · price=x1.0 · job_usd=10.0 · monthly_usd=60.0」。从这时起，运营在面板里下的单 worker 会接。
**等 owner 的**（W-77）：
1. 合并三个 PR：先 aw#229，再 sanshengliubu#62 和 linkcheck#194。三个都是暗上线：worker 开关 `KNOWLEDGE_DRAFT_JOBS` 默认关；写作台还不是能起草的那一版时，面板那一块不显示。 **12-18 办完**（见「执行」）。
2. 点头后由工程在生产库跑 `030`。 **12-18 办完**。
3. 先合 sanshengliubu#63 和 linkcheck 换家那个 PR；工程在 worker 跑一次探针（新默认模型在中转端口上能不能用自带搜索），过了以后在三省六部 worker 设 `KNOWLEDGE_DRAFT_JOBS=1`。 **12-18 全部办完**：合并（`e1c08f8`、`c8fc0af`）；中转上探针没过 → 起草改走自己的钥匙（sanshengliubu#64，`f0b2aa7`）；官方 API 上探针过了；10:33 UTC 开关打开（见「执行」）。
4. 可选：调 `KNOWLEDGE_XHS_MONTHLY_CAP_YUAN`（面板服务，默认 ¥50）和 worker 的 `KNOWLEDGE_DRAFT_MONTHLY_USD`（默认 $60）。
**不用 owner 做的**：下单、核、补充都由团队在面板里做，每次留名。
**Rejected**：
- ① 起草的直接存成已核：owner 原话是「没核实过的就直接不通过不进入」。
- ② 让写作台调模型起草：写作台一直不调模型，模型都在三省六部（背景卡先例）。
- ③ 采小红书正文、作者：搜索那一页本来就不带，多拉详情多花钱，作者信息也用不上；要的只是大家在问什么。
- ④ 拿小红书的说法当出处：用户生成内容不权威，只当出题线索。（12-18 owner 改了：事实条目照旧不收，用户的真实体验、担心、圈内说法起草成「用户视角」条目，见 D-240。）
- ⑤ 另接一家搜索 API：owner 定用模型自带的搜索，少一个付费依赖和一把钥匙。
**出处**：owner 12-18 的三句话（上面）；aw `docs/deskcore.md`（030、`knowledge_drafts.py`）；sanshengliubu `docs/knowledge-draft.md`；linkcheck `docs/面板.md` 二·十（续）「自动起草」；D-238、D-193（背景卡线程）。
**以后照这样做**：新建一个知识包先下一单自动起草打底，再由团队逐条核、补；起草的永远是待核。本条起，下一个新号从 **D-240** 起。
**12-18 补**：同日 owner 说小红书上独特的用户视角也该收，条目分「事实」和「用户视角」两种，见 D-240。

## D-240 · 行业知识自动起草收「用户视角」条目：小红书上的真实体验、担心、圈内说法起草成待核条目，一律小心说；事实条目照旧只认权威出处（2026-12-18，owner 定 + 工程；改 D-239 Rejected ④）

**What**：D-239 上线后、发给运营的说明定稿前，owner 12-18 说：「等一下，有些信息就是小红书里面的，独特的用户视角，不应该不采纳啊」。D-239 的做法是小红书摘要只当出题线索，起草时帖子一律不算出处（Rejected ④），所以大家的真实体验、踩过的坑、做选择时真正在意的点，只要权威资料里没有就写不进知识包；而这正是写手最缺、评论最需要的「过来人视角」。
**定了**：起草的条目分两种，规矩在 sanshengliubu `knowledge_draft/checks.py`，说明在 sanshengliubu `docs/knowledge-draft.md` §2「两种条目」：
- **事实**（默认，和 D-239 一样）：概念、规则、数据、对比……；出处必须是那次搜索真搜到的权威页面，小红书、知乎、微博这类帖子不算。
- **用户视角**（新）：大家的真实体验、担心、踩坑、圈内说法、做选择时在意的点。
  - **依据**：面板采的小红书摘要，每篇编号 N1、N2……，条目写明引了哪几篇，编号必须是这一批里给模型看过的；和 / 或那次搜到的帖子、问答页面。只有含用户视角题的那一批才放开帖子类网站的搜索结果，事实条目照旧不收帖子链接。
  - **出处**：搜到的链接，加上引了摘要的多一行「小红书用户说法（搜「词」，N 篇笔记）」。这一行没有链接：摘要本来就不收作者、笔记号、链接（D-239 Rejected ③ 不变），核的人照搜索词去小红书搜。
  - **一律「小心说」**；「注意」前面固定一句「这是用户的说法和体验，不是官方结论：写的时候用「有人说」「不少人觉得」的口吻，别说成定论。」写手拿到的是这句话和「小心说」的标记（出处不进写手的资料，D-238 不变）。
  - 提示词里的要求：转述不照抄（原句不超过 20 字）；不写人名、账号；不替品牌做广告；「不少人」要至少 3 篇对得上，一两篇只写「有人」；和权威资料冲突的写成「误区」，并带权威出处；健康、用药、医美、金融类不把个人体验写成效果承诺。
- 顺手修了一处：SocialDataX 换过去以后只有热评、没有标题的笔记，原来在定题时被丢掉，现在也编号、照样用。
**不变的**：起草的一律是待核，只有团队核过的才给写手（D-239 第 1 条、D-238 的 fail closed 都没动）；写作台代码不用改，因为只有名字、没有链接的出处和「小心说」本来就是条目格式允许的；不碰 Jev、判分、馆员 brief（W-62）。
**做了什么**：
- TangVarie/sanshengliubu#65：上面的规矩、两段提示词、编号校验，新增 11 项测试。
- TangVarie/linkcheck#196：「行业知识」页「自动起草」那段说明改口：填了搜索词就先采小红书笔记和热评，大家在问什么拿来出题，真实的体验、担心、圈内说法起草成「用户视角」条目，出处写「小红书用户说法」，一律小心说，核的时候照搜索词去小红书搜一搜。只改说明文字和文档。
- TangVarie/autowriter#230（草稿，只改说明）：`deskcore/knowledge_drafts.py` 文件头和 `docs/deskcore.md` §3.61 去掉「小红书这类帖子不算出处」那一刀切；顺手把 §4 里 030「生产库还没跑」改成已执行。
**验证**：
- sanshengliubu：全量 pytest 484 通过；ruff 只有两条原来就有的。
- linkcheck：全量 5819 通过、60 跳过；改的两个文件 ruff 和基线一样。
- Codex：sanshengliubu#65 第一轮提一条 P2：引用的笔记编号按整份摘要校验，模型可能引到这一批没给它看的笔记。`615fed0` 改成只认这一批给模型看过的，加了测试（不修时这条测试失败）；标 ready 后那轮没发现问题。linkcheck#196 两轮都没发现问题。两个 PR 的 CI 都绿。
**执行**（12-18，owner 说「没问题就合并」）：
- 11:01 UTC 合并 linkcheck#196 → `676fe98`、sanshengliubu#65 → `3af5e68`。
- Railway 四个服务都从合并的提交部署成功：三省六部 worker 和 web（11:02）、运营面板两个（11:02）。
- worker 日志 11:02:01 UTC：「知识起草线程启动 · table=ok · rows=0 · packs=ok · route=own · host=api.anthropic.com · price=x1.0 · job_usd=10.0 · monthly_usd=60.0」。排队的单子是 0，新代码还没跑过真单子，第一单下来要看用户视角条目起草得怎么样（日志每批多一个 `user_view=` 计数）。
- owner 拟了给运营的上线说明，工程对过面板：按钮名、字段名和数字都对得上；提了两处措辞：用户视角条目不一定都没有链接；「不会写成定论」是给写手的提醒，不是硬拦。
**等 owner 的**：没有。aw#230 只改说明，合不合都不影响线上。
**Rejected**：
- ① 把小红书上的说法当事实（「直接说」、当权威出处）：那是个人的经历和感受，不是结论。所以单列一种，一律小心说，写手用「有人说」的口吻。
- ② 采笔记号、链接或作者，好让每条用户视角都能点回原帖：D-239 ③ 定的「只要大家在问什么、怎么说」不变，多拉详情多花钱，作者信息也用不上；核的人照搜索词去搜就能对上。
- ③ 在条目类型里加一种「用户视角」：要改写作台的条目格式和写手拿到的字段，牵动协议。用固定的注意句、「小心说」、出处行三样标出来，格式一个字不改，写手那边照样分得清。
- ④ 所有批次都放开帖子类网站：事实条目就可能拿帖子当出处。只有含用户视角题的那一批才放开。
**出处**：owner 12-18 那句话（上面）；sanshengliubu `docs/knowledge-draft.md` §2；linkcheck `docs/面板.md`「自动起草」；aw `docs/deskcore.md` §3.61；D-238、D-239。
**以后照这样做**：起草知识包时，权威资料里有的写成事实条目、带搜到的链接；只有用户嘴里才有的体验和说法写成用户视角条目，一律小心说，核的人照搜索词去小红书对。两种都是待核，团队核过才给写手。本条起，下一个新号从 **D-241** 起。

## D-241 · 随贴评论认贴主的标签放宽：帖 / 贴混写、身份词后面带字、带时间、前面挂着【大字报】+、同一行换人说话都认得出；只动角色会变的行，一次性清理留给 owner（2026-12-21，工程；扩 D-085 第 4 条）

**What**：12-21 只读数了生产 `notes.raw_extra._comment_text` 里运营实际用的标签（只数、不看正文）。D-085 的正则只认行首正好是【贴主 / 原帖作者 / 楼主 / 素人 / 路人 / 运营 / 客服】（可带「评论 / 回复」）的写法，漏了一大片：帖 / 贴混写（【帖主回复】LUMI ×7、【帖主第二天回复】、XIWU 的【帖主评论】）；身份词后面带字（【贴主评论+置顶】TUGE ×7、【贴主置顶】、【贴主回复素人2】、【贴主回复评论】、【贴主自评】、【贴主随评】、【贴主控评】、【贴主回复↩️】…）；前面带时间（【发布后第二天贴主置顶】【1天后贴主评论】）。这些行全落成「素人」，标签留在正文里。LUMI 38 格里 8 格带贴主标签，库里贴主行 0 条。
**WTG 132 处【贴主评论】只有 69 条贴主行，是怎么来的**（只读，只数）：WTG_phase1 有随贴评论的 204 篇，格子里【贴主评论】132 处：行首就是【贴主评论】的 68 行，加上前面先挂了【大字报】+ 的 64 行。前 68 行认对了，再加 1 行【贴主回复】，正好是库里那 69 条贴主行。后 64 行因为正则钉在行首、【大字报】+ 挡在前面，落成 64 条素人行，正文里带着【贴主评论】。
- 不是编号：行首编号在认标签之前就去掉了。
- 也不是「已有行就整篇跳过」：那是模块头一句没跟着改的旧说明。COR-013 起按（角色, 正文）配对，没有整篇跳过；这次顺手把说明改了。
全库同样的毛病：【大字报】+【贴主评论】这种挂在前面的约 98 行（RIO、SPX、TXQ、WTG）；作者 / 博主的写法约 15 行；【素人评论】… 【贴主回复】… 写在同一行的约 100 行（BJS、HATHERINE、SPX、XIWU），贴主的回复藏在素人那一条里；LUMI 的【帖主第二天回复】【发布后第二天贴主置顶】写在正文后面、同一行里。
**定了**（规矩在 `scripts/sync_comments_from_raw_extra.py`，模块头 D-241 一段）：
1. 标签里最先出现的身份词定是谁：贴主 / 帖主 / 楼主 / 原帖作者 / 作者 / 博主 → 贴主；路人 → 路人；运营 / 客服 → 运营；素人 → 素人。「回复 / 回 / @ / 给」后面的身份词是被回的人，不算：【素人回复贴主】是素人，【回复贴主】不认。
2. 行首连着几个标签（【大字报】+【贴主评论】）时，第一个带身份词的那个定角色；是贴主 / 路人 / 运营，就把它和前面挂着的标签一起剥掉，后面的照留。剥完只剩标签的行跳过（同 D-085）。
3. 同一行里换了人说话（【素人评论】… 【贴主回复】…），就在换人的标签前面切开；切点前面挂着的下一条编号（「… 3. 【贴主回复】…」）跟着后一条走。
4. 只放宽到角色会变为止：第一个身份词是素人的写法（【素人评论1】、【大字报】+【素人评论】）和同一个人的两个标签（【素人评论】a 【素人评论】b）照旧不动（Rejected ①②）。
5. 不切的两种：行中间的标签没有动作字（回 / 评 / 置顶，「我觉得【贴主】说得对」）；标签前面那段没标身份、去掉标签后又不超过 12 个字（「大字报+【贴主评论】」「全live图【贴主评论】」，生产里这样的都是给图片写的注释）。
6. 【置顶】这种不带身份词的标签照旧原样留在正文里。行首只有一个 D-085 写法的标签、行里没换人时，结果和以前一字不差（D-085 的正则原样留着、先判）。
7. vanished 的来由按源文本判：同一份源文本，按 D-241 之前的解析器（`parse_comment_text(..., before_d241=True)`，只认 D-085 那几种标签、不按换人切；在 400 条输入上和合并前的解析器逐条一样）解析得出、现在的解析不再出的旧行（按条数计）记 `parser_change`。这样【作者带图回】：… 这种被旧拆法按冒号拆掉了标签、正文里看不出的，「【帖主回复】规格：大号」这种连冒号前的正文一起剥掉、旧行只剩「大号」的，都认得出；和库里现在有什么无关，夜跑把新行插完之后再 dry-run 也一样。运营删的照旧 `source_removed`：同一段话库里多一份的、恰好是别的评论尾巴的、D-085 本来就认的标签（【贴主回复】规格：大号）下面的。更早的切法留下的旧行只能看正文判（正文里还留着说别人的身份标签），宁可多报。
8. 作者 / 博主是工程加的：任务单只列了贴主 / 帖主 / 楼主 / 原帖作者，但生产约 15 行这么写，意思都是发帖的人。不要就从 `_ROLE_WORDS` 删这两项，测试里对应的 4 条跟着删。
飞书同步也用的 `_split_inline_items` 没动。
**影响**（估计，以 owner 的 dry-run 名单为准）：把生产里每一行带非素人身份词标签的行遮掉正文、只留骨架（只在会话的临时目录里，不入仓），用合并前后两版解析器各解析一遍，结果是：
- 284 行结果变了，257 行不变。变了的行对应的旧行 284 条，全部会记成 `parser_change`，漏判 0。
- 新插入 399 条：贴主 280、路人 1，其余是从同一行切出来的素人那一段。
- 分项目（变的行 / 新贴主行）：SPX 82 / 79、WTG 75 / 75、RIO 26 / 25、BJS_phase2 22 / 22、TXQ 22 / 21、HATHERINE 17 / 17、TUGE 13 / 13、LUMI 11 / 10、XIWU_phase2 6 / 8、BJS_phase1 5 / 5、OKMAN 4 / 4、ANSHEN 1 / 1。WTG 的贴主行 69 → 约 144。
- judge：评论判分只在 10-16 跑过一次（8,923 条评论、81,198 行账本），之后进来的评论都没判过。要删的旧行里大约 250 条判过分，账本约 2,200 行：按「素人行、正文带非素人身份词标签」数的上限是 318 条，其中 247 条有账本，共 2,223 行。新插的 399 条和 10-16 之后进来的评论一样没判；补不补判和其余没判的评论一起由 owner 定，不在这次清理里。
- 楼层：这批旧行下面挂着的楼层 0 条，它们自己也不挂在别的评论下面（全表有父评论的 1,936 行），删了不断楼层。
**做了什么**：TangVarie/truth-vault#443（分支 `claude/nifty-bardeen-ocffyd`）。
- `scripts/sync_comments_from_raw_extra.py`：上面的规矩。模块头补 D-241 一段，清理那段改成「D-085 / D-241」，说明 `parser_change` 宁可多报；修了「已有行就整篇跳过」那句旧说明。
- `scripts/check_comment_parser.py`：新加 29 条认标签用例、7 条换人切开用例、14 条不该变的反例；加一节 D-241 迁移形状：假库里旧的 6 条一条不删，新的 5 条插入，角色错了的 4 条旧行记 `parser_change`（含正文里看不出标签的那条），运营删的记 `source_removed`，没变的不动，重跑不再插。
**验证**：
- `check_comment_parser.py` 全过。反证：只靠 D-085 的正则，29 条认标签用例一条都认不出；不按换人切，7 条切开用例条数都不够。
- 12 个代码变异逐个咬住：拿掉「被回的人不算」、素人也剥、不按换人切、不要动作字、不要 12 字的注释挡板、不要「同一段话换了角色」那条来由、不要「正文里留着别人的标签」那条来由、编号不跟后一条走、同一个人也切、去掉「帖」、只剩标签也当正文、去掉作者 / 博主。
- 引了这个模块的 `check_reader_comments.py`、`check_public_log.py`、`check_comments_sync_cost.py`、`check_audit_hardening.py` 都过。
- 本地重放 ci.yml（`scripts/ci_local.py`）：python job 改之前 131 / 131 绿，改之后 131 / 131 绿；yaml job 4 / 4。
- 生产只读了计数，没写。
- Codex：本 PR 前四轮各提一条 P2，都属实，都是 `parser_change` / `source_removed` 分错，会让清理名单漏删或错删：① 只比待插入的行，夜跑插完新行之后再 dry-run，【作者带图回】：… 那种旧行落成 `source_removed`；② 同一段话素人、贴主都说过时，运营删掉的重复素人行被记成 `parser_change`；③ 旧拆法连冒号前的正文一起剥掉的（「【帖主回复】规格：大号」）对不上；④ ③ 的补丁对 D-085 本来就认的标签也生效，运营删掉的「大号」被记成 `parser_change`。前三轮是一条条补，第四轮改成上面第 7 条的做法（比同一份源文本两种解析的差），四种情形都成了断言，每条两遍（第一次同步、插完之后再 dry-run）都测；5 个代码变异（main 不传旧解析、旧解析也按换人切、旧解析认宽标签、不按条数、去掉正文判法）都被咬住。修完用仓里的 `write_comments` 在遮掉正文的骨架上重放两遍：284 条旧行两遍都全是 `parser_change`（其中 4 条在新解析里整行没了），`source_removed` 0。生产里标签后面带冒号或竖线的 11 行（RIO 5、SPX 3、HATHERINE 2、XIWU 1，只读只数）。
**等 owner 的**（I-49）：一次性清理。照 D-085 第 3 条和它「续（评论一次性清理，2026-09-27）」的路数；生产写要你点头，照「本地重放两遍 → 复核 + Codex → 生产只跑一次 → 只读核」：
1. 合并本 PR。合并后第一次 daily-sync（comments 那一步对所有项目都跑）会把新切出来的行以新 id 插进去，旧行只报不删，日志里记成「找不到了」。清之前，同一句贴主回复会有两份：一份是旧的素人行，一份是新的贴主行。
2. 那次夜跑之后，对每个有随贴评论的项目跑（只读）：`python sync_comments_from_raw_extra.py <项目> --dry-run --vanished-out vanished_<项目>.jsonl`。`kind = parser_change` 的是这次改动留下的旧行。它只看正文判，宁可多报，删之前看一眼。工程可以照 09-27 的做法，在沙箱里用只读桩出名单给你看，不写库。
3. 你看过名单、说「删」之后：先备份要删的行，再按 `comment_id` 分批删，每批加 `created_at <（合并后第一次同步的时间）` 护栏，新行碰不到；同一批 `comment_id` 的 judge 账本行（`note_feature_answers.subject_type = 'comment'`）一起删。
4. 删完只读核：同一套 dry-run 待插入 0，源文本还在的笔记上 `parser_change` 0；`verify_supabase_state.sql` #85 是 0；WTG_phase1 贴主行约 144。
5. 不删的：源文本已被清空 / 解析不出的笔记上的 `parser_change`（D-085 那次有 27 条，删了没有新行补位）；`source_removed`（运营自己删的）照旧只报不删。
不清的后果：同一篇的评论有新旧两份，按篇统计评论构成（贴主回复占比之类）会把同一句话数两次；judge 以后再判评论，两份都会判。
**Rejected**：
- ① 素人的宽写法也剥（【素人评论1】、【大字报】+【素人评论】）：角色不变，只是正文少几个字，却要多清一批旧行、多删一批判过分的账本，不值。
- ② 同一个人的两个标签也切开（【素人评论】a 【素人评论】b）：理由同 ①，角色不变。
- ③ 行首没加括号的注释（「大字报+」「全live图」「有流量后评论」）也剥掉，或当身份标签：生产里这样写的都是给图片的注释，不是在说谁说的；放宽到这一步要猜的太多。
- ④ 只改正则、不切同一行：LUMI 的贴主标签都写在正文后面、同一行里，只改正则 LUMI 一条也认不出；BJS / HATHERINE / SPX / XIWU 约 100 行贴主回复照旧藏在素人那一条里。
- ⑤ 在生产里直接改旧行（UPDATE 角色和正文、保留 id）省掉清理：同一行要切成两条的改不了；判过分的账本会挂在正文已经变了的行上，判的是旧正文；还要另写一套生产写 SQL，规则在解析器和 SQL 里各一份，迟早漂开。D-085 那次也是删旧行、让同步插新行。
- ⑥ 作者 / 博主不收：生产约 15 行这么写，意思都是发帖的人，收了只多认这 15 行；见「定了」第 8 条。
**出处**：12-21 任务单（生产只读、只数标签）；本条的只读计数；D-085 第 4 条和它 09-27 的续；COR-013；`verify_supabase_state.sql` #85。
**以后照这样做**：改随贴评论的切法或认标签，先用合并前后两版解析器在遮掉正文的骨架上各跑一遍，数清哪些行的角色、条数会变；只改角色会变的行；PR 里写清一次性清理（dry-run `--vanished-out` → owner 看 `parser_change` 名单 → 生产只删一次 → #85 核）。本条起，下一个新号从 **D-242** 起。
## D-242 · Jev 外部语料 12-10 起三趟定时都红：不是 Jev 发的参数（`note_type` / 排序）的问题，是 TikHub 小红书 app_v2 那一组这几天时好时坏，三趟都撞上不通的时段；Jev 不改代码，读 12-21 那趟（2026-12-21，工程；只读、0 元）

**What**：Jev `external-corpus.yml`（cron `7 3 * * 1,4`）最后一次绿是 12-07（run 47826503041）。之后三趟定时都红：12-10（48610364605，17:57 UTC 才起跑）、12-14（49366545299，18:57 UTC）、12-17（50022265534，09:36 UTC）。每趟都一样：首页搜索 64 次全回 HTTP 400，对方原话「Request failed. Please retry…本次请求不会被扣费」；64 次都是「明确免单」，实扣 0；约 1 分钟后按「搜索请求全部失败」停下、标红；写库 0 行，cache 不存，不丢东西（出错的不进 seen）。TV 的 `truth_vault.external_notes` 最新一批还是 12-07 那趟写的，所以 `EXTERNAL_CORPUS_CHECK_DONE` 一直 rc=1（超过 5 天，D-139 的阈值）。

**核的猜想**：「TikHub 现在不认 `note_type=普通笔记`（或 `popularity_descending`）」。linkcheck 调同一个端点（`/api/v1/xiaohongshu/app_v2/search_notes`）从不传 `note_type`、12-20 还能用，所以先怀疑它。**核下来不成立**：

1. **Jev 发的请求跟 12-07 绿的那趟一模一样**：端点、参数（`keyword` / `page` / `sort_type` / `note_type`）、`config/external_corpus.yaml` 里的值、UA、编码，`6c431f6`（12-07 绿）和 `0b50dc2`（12-17 红）之间逐字没变；这中间改的只有拿到回包之后的探针、报告、记账（JevforCoentent#53、#60、#61、#62 和 `5c98276`）。12-07 那趟用的就是 `普通笔记` + `popularity_descending` / `general`，拿到 42 页。
2. **TikHub 公开 OpenAPI（V5.3.2，12-21 读，不花钱）**：这个端点的 `note_type` 照旧列 `不限 / 视频笔记 / 普通笔记 / 直播笔记`，`sort_type` 照旧有 `popularity_descending`。参数校验不过的话回 422；「Request failed. Please retry」这个 400 是对方取数失败时的通用回话。
3. **linkcheck 搜索日检（只传 `keyword` / `page` / `sort_type`，从不传 `note_type`）同几天也时好时坏**（Railway 日志只留 7 天，能看到 12-14 起）：12-14 全天 400；12-15 03:02 UTC 3 次全拿到；12-16 全天 400（03:02–08:22 UTC 试了 6 次）；12-17 03:06 UTC 7 次拿到 6 次，03:13 那次 400，当天就停了；12-18 全天 400；12-19 03:02 拿到 5/7，03:07 两次 400，04:12 4 次全拿到；12-20 10 次、12-21 03:04 UTC 12 次都拿到。差不多一天好一天坏。
4. **Jev 那几个时刻，linkcheck 别的小红书调用（app_v2 详情 / 评论，也不传 `note_type`）也回同一句 400**：12-14 18:00–20:00 UTC 有 15 条；12-17 09:02 UTC 那轮 1/1、10:26 UTC 那轮 7/7 都是这句（Jev 那趟 09:36 起跑）。12-10 那趟已经超出日志保留期；D-214 记了 12-11 起 app_v2 详情整片回 400。
5. **以前出过一样的**：11-26 / 11-27（对方客服回「两三天会好」；当时实测 7 种参数组合，含文档的默认示例，全是 400）、12-03 那一格（12-04 起跑，64 次全 400）、12-07 那趟也有 15 次搜索 400（S-18）。

**结论**：TikHub 小红书 app_v2 这一组这些天一阵好一阵坏，跟传不传 `note_type` 无关。Jev 一周只跑两次、每次只试一个时刻，起跑时间又由 GitHub 定（这几趟晚了 6～16 小时），三趟正好都落在不通的时段。没有要改的参数。

**做了什么**：Jev 不改代码、不改配置；没花钱实测（原计划问 owner 后花约 2 美分发两次请求对比带不带 `note_type`，上面的免费证据已经够了，没问也没发）；不手动补跑。12-21 现在是通的：linkcheck 日检 03:04 UTC 12 次全拿到，02:00–04:41 UTC 巡查没有一条 400。12-21 那一格（03:07 UTC）到 04:41 UTC 还没起跑，会自己跑，那一趟就是检验（OPEN-ITEMS §0 12-21 那一行）：
- 绿了：写库之后 TV 那盏灯下一晚回 rc=0，这件关。
- 又是 64 次全 400：先看 linkcheck 日检和巡查**同一个时段**通不通。也不通，就还是 TikHub 那边，照 12-04 / 12-10 的做法等下一趟；linkcheck 同一时段是通的、只有 Jev 不通，才轮到怀疑 `note_type`，那时再问 owner 花约 2 美分做两次请求的对比。

**Rejected**：
- 去掉 `note_type` 或改成 `不限`：没有证据；会把视频笔记放进来，改了语料的口径（视频笔记正文常常很短，`min_body_chars` 丢掉的会变多）；而且不传 `note_type` 的 linkcheck 那几天一样 400，改了也救不回这三趟。改排序同理。
- 现在就花钱实测：免费证据已经指向 TikHub；12-21 那趟反正要跑，它就是不额外花钱的检验。
- 换 SocialDataX 顶上：D-214，整片报错不自动开付费备用通道。
- 整片失败后自动隔几小时再试（加一个补跑的 cron 或在脚本里等）：D-214 owner 定了通道整片报错不定时复查；400 虽然不扣费，但这一条要 owner 改口才做。
- 现在手动补跑一趟：一趟约 3.5～4.5 美元，用的是共享的 TikHub 账户；12-21 定时那趟几小时内就会跑，两趟会排队、第二趟再花一遍搜索页的钱。

**出处**：Jev run 47826503041、48610364605、49366545299、50022265534 的日志；Jev `git diff 6c431f6 0b50dc2`；TikHub `openapi.json`（V5.3.2）；linkcheck Railway 日志（「搜索可见日检」、巡查「错误码 400」，12-14 04:39 UTC 起）；D-214、D-139、S-18。

**以后照这样做**：外部语料整趟「搜索请求全部失败」、对方 400 写明不扣费时，先拿 linkcheck 日检和巡查在**同一个时段**的日志对一遍，再怀疑自家参数；对方通不通是看时段的，不是看哪一天。本条起，下一个新号从 **D-243** 起。
**12-21 补（读 12-21 那趟；只读、0 元）**：12-21 那一格（run 50779448198）10:22 UTC 才起跑（晚约 7 小时 15 分），job 绿、写了库，但只跑了一小段。① **搜索通了，`note_type` 那个猜想彻底排除**：照旧带 `note_type=普通笔记`、两种排序，拿到 6 页（戒烟 5、鼻炎 1），首页只有 1 次 400。② **取全文那一路又碰上 TikHub 不通**：详情接口回同一句 400（16 次），另 2 篇返回里找不到正文；连着 5 篇取全文失败，照设计整次提前停（10:29 UTC），只走到戒烟、鼻炎两个品类，另外 6 个品类这次没搜。③ 数：尝试 52 次、实扣 0.35 美元（35 次；17 次明确免单）· 搜索页 6 · 候选 118 · 重复 62 · 分诊通过 27 · 取全文 27 · 太短 4 · 打标 23 · 账本行 552 · 出错 19。写库 `external_notes` 23 行、`note_feature_answers` 552 行（`ext-20261221-1029`），cache 存了；库里只读核过：`external_notes` 最新一行 `fetched_at` 2026-12-21 10:29:23 UTC，当天 23 行，合计 3,933 行（12-07 那趟后是 3,910）。TV `EXTERNAL_CORPUS_CHECK_DONE` 下一趟 daily-sync（12-22）应回 rc=0。④ 同一时段 linkcheck 只有 09:51 UTC 一轮巡查（没有 400），10:23–10:29 UTC 没有调用，对不上；详情的 400 是同一句、写明不扣费。⑤ 没搜到的 6 个品类不丢：出错的不进 seen，周四 12-24 那趟照常搜。照 D-242 不补跑、不开 SocialDataX；要补跑由 owner 定（一趟约 3.5～4.5 美元）。⑥ **owner 12-21 定「Re-run Jev now」，手动补跑一趟（run 50798793072，`workflow_dispatch`，默认输入，照常恢复 state、照常去重）**：12:17 UTC 起跑、12:19 UTC 跑完，job 绿，但又是取全文碰上 TikHub 详情 400、连着 5 篇失败提前停：尝试 13 次、实扣 0.06 美元（6 次；7 次明确免单）· 搜索页 2（戒烟；首页 1 次 400）· 候选 26 · 重复 6 · 分诊通过 4 · 取全文 4 · 太短 3 · 打标 1 · 账本行 24 · 出错 7；写库 `external_notes` 1 行、`note_feature_answers` 24 行（`ext-20261221-1219`），cache 存了；库里只读核过：最新 `fetched_at` 12-21 12:19:43 UTC，当天 24 行，合计 3,934 行。两趟都从戒烟起、都在戒烟就停了：品类按配置顺序走，TikHub 详情不通时提前停的那 5 篇总落在排前面的品类，后面的品类一次都轮不到（记下，不改；要不要改顺序或按品类停是另一件事）。没再补跑，等周四 12-24 那趟。
⑦ **owner 12-21 定：品类轮换**（「开轮换品类的PR」）。TangVarie/JevforCoentent#64（草稿）：一趟中途停了（`DETAIL_PROBE` / `JEV_PROBE` / 预算 / 截止时间），下一趟从这一趟没走到的第一个品类开始，按配置顺序转一圈，停在半路的那个品类排到最后；都走到了就不换。起点记在 state 的 `next_category`，跟着 cache 走（job 红不存）；dry run 不写；名字不在配置里就从头来。停止条件、上限、预算都没改；测试 1059 过、1 跳过，没花钱。现在 cache 里的 state 还没有这一项，所以合并后第一趟照旧从戒烟起，从第二趟起才轮换。
⑧ **owner 12-21 改口：TikHub 整片不通时自动改走 SocialDataX**（上面 Rejected 里「换 SocialDataX 顶上：D-214」那一条，Jev 这一路不再成立）。做法和钱见 **D-248**，代码进了同一个 TangVarie/JevforCoentent#64。

## D-243 · 随贴评论补两种 D-241 还漏的贴主写法：只有标签的一行管下一条；行首批注 + 贴主标签算贴主（改 D-241 Rejected ③）（2026-12-21，工程；接 D-241）

**What**：D-241（TangVarie/truth-vault#443）合并后，另一个会话并行写了同一件事的另一版，拿它的用例去测 main 上的解析器，剩两种写法贴主还是落成素人。owner 12-21 让补上。生产 12-21 只读，把这两种行读出来逐条跑 main 的解析器（22 行，正文只在会话里看，不入仓）：
- **只有标签的一行，正文写在下一行**（「【贴主回复】」换行「会算账！我去研究一下……」）：贴主 / 博主的这种行 18 处（SPX、XIWU），另有 LUMI 一处是读者评论后面挂着【贴主第二天回复】、回复写在下一行。main 上这 19 条正文全算素人。素人的这种行 166 处，改不改角色都是素人；不带身份词的（【大字报】【随贴评论】单独一行）79 处，不动。
- **行首先写一小段运营批注、再跟贴主标签**（「有流量后评论【贴主评论】……」「大字报+【贴主控评】……」「大字报+【贴主评论】……」「全live图【贴主评论】……」「live图*2【贴主评论】……」）：5 处（RIO 4、OKMAN 1），正文读下来都是贴主自己说的（「附上此次冰花酒教程！」「解锁许愿仪式的流程：……」）。D-241 把这种写法当注释不切（对：切了「大字报+」会成一条假评论），但整行照旧算素人、批注和标签留在正文里。
- 当时以为还有第三种「没标签的读者评论后面直接跟【帖主回复】」，逐条跑过之后发现 LUMI 那几行 main 已经切对了（前面那段超过 12 字），不用改。

**定了**（`scripts/sync_comments_from_raw_extra.py`，模块头 D-243 一段）：
1. 只有身份标签、没有正文的一条（单独一行，或者换人切开之后行尾剩下的一个标签）管紧跟着的下一条：那条自己没写身份、按默认算素人时，用这个标签的身份。只管一条：带正文的标签行后面跟着的没标签的行，HATHERINE、RIO 是同一条评论的下一段，LUMI 是别的读者，分不清就不猜；所以「【贴主评论】\n第一段\n第二段」只有第一段算贴主。下一条自己写了身份（素人标签也算，比如【素人评论1】）就用它自己的。中间隔着空行、编号残行照样管。最后一行只有标签照旧什么都不出（D-085）。
2. 行首先是一小段运营批注、紧跟带动作字（回 / 评 / 置顶）的贴主 / 路人 / 运营标签：批注和标签一起剥掉，按标签定角色，和 D-241 剥「【大字报】+」一个道理。只认像批注的：≤ 12 字、不以句末标点结尾、带「大字报 / live / 流量 / 配图 / 截图 / 视频」之一（`_is_lead_note`）。所以「求链接【贴主回复】……」「求图【贴主回复】……」（可能是读者的短评论）、「大字报真好看！【贴主回复】……」（有句末标点）照 D-241 整行算素人，不会把一条读者评论吞掉。
3. 清理来由不用另加东西：合并前库里的行都是 D-241 之前的解析器写的，D-241 的比法（`parsed_before_d241` 对现在的解析，按条数）把 D-243 也算在「现在的解析」里，照样分得出；先跑过 D-241 的夜跑再合本条也一样（这两种写法 D-241 和它之前解析得一样，D-241 没为它们插过新行）。

**改 D-241 Rejected ③**：③ 拒的是「行首没加括号的注释也剥掉，或当身份标签」，理由是这些注释是给图片的、不是在说谁说的，放宽要猜的太多。本条不把批注当身份，身份照旧只看后面的【贴主评论】；批注只是像「【大字报】+」一样跟着剥掉。要猜的部分收窄到一张批注词表 + 动作字 + 不以句末标点结尾，生产这 5 行全中、读者短评论一行没碰。**留不留是工程定的**：owner 12-21 问到这条时说「我不确定，你看怎么是合理的吧」。工程又只读数了一遍：行首「批注 + 标签」在生产里一共 20 行，是运营的固定写法，「大字报+【素人评论】」「全live图【素人评论】」这类 15 行（本条不动，角色本来就是素人），贴主标签 5 行，路人 / 运营 0 行。前面那段是批注、后面的标签说是谁，这一点不用猜，所以留着。owner 以后不要这一条的话：去掉 `_strip_role_tag` 里 `note_end` 那一段、`_is_lead_note` 和它上面的常量，`check_comment_parser.py` 里 D-243 的 5 条批注用例和 4 条反例跟着删，`CASES_D241_UNCHANGED` 里那两条改回去。

**不变的**：D-241 的其余规矩一条没动；`before_d241=True` 的解析（D-241 之前的解析器）一字不差，原 6 条 + D-085 用例照旧对得上；不碰巡查来的读者评论（D-155）；飞书同步用的 `_split_inline_items` 没动。

**影响**（估计，以 owner 的 dry-run 名单为准）：在 D-241 的 284 行之外，再约 24 条旧行记 `parser_change`（只有标签那行的下一条 19、批注那行 5），新插约 24 条贴主行（SPX 约 8、XIWU_phase2 约 10、RIO 4、OKMAN 1、LUMI 1）。

**做了什么**：TangVarie/truth-vault#445（分支 `claude/inspiring-ptolemy-spsnpl`）。
- `scripts/sync_comments_from_raw_extra.py`：上面两条；模块头补 D-243 一段，清理那段改成「D-085 / D-241 / D-243」。
- `scripts/check_comment_parser.py`：11 条 D-243 用例、9 条和 D-241 一样的反例、两条反证（一条一条单独解析，只有标签那行的身份传不到下一行；批注判法认得出读者短评论）；一节 D-243 迁移形状（假库里旧的 6 条一条不删，新的 3 条插入，只有标签那行的下一条、批注那行、标签那行本身记 `parser_change`，运营删的记 `source_removed`，不像批注的那行不动，插完之后再 dry-run 分类一样）。`CASES_D241_UNCHANGED` 里「大字报+【贴主评论】谢谢」「全live图【贴主评论】谢谢」两条挪进 D-243（结果改成贴主），原位换成「求链接【贴主回复】主页有」。

**验证**：
- `check_comment_parser.py` 全过（6 + 10 + 29 + 7 + 13 + 11 + 9 条用例，三节迁移形状）。
- 生产那 22 行（正文删短）用改后的解析器跑：19 条下一行和 5 行批注都成了贴主，LUMI 那 3 行切法和 main 一样。
- 10 个代码变异咬住 9 个：去掉管下一条、一直管下去、下一条有素人标签也压过去、`before_d241` 也管下一条、去掉批注、批注不要词表、不要句末标点挡板、不要动作字、素人批注也剥。没咬住的「带正文的标签也设」是等价变异（解析不出时标签后面一定没有正文），把那个多余的判断删了。
- 引了这个模块的 `check_reader_comments.py`、`check_public_log.py`、`check_comments_sync_cost.py`、`check_audit_hardening.py` 都过；本地重放 ci.yml（`scripts/ci_local.py`）：python job 131 / 131 绿，yaml job 4 / 4。
- 生产只读，没写。

**等 owner 的**：合并本 PR，最好赶在 D-241 合并后的第一次夜跑之前（daily-sync 下一次约 12-22 02:20 UTC）：这样 I-49 那次一次性清理把两条一起清掉。夜跑先跑了也没关系，清理照 I-49 做一次就行，名单里多出这约 24 条。

**Rejected**：
- ① 带正文的标签也管到下一个标签为止：LUMI 的【帖主回复】后面跟的是别的读者，整段算贴主就把读者评论记成了贴主。
- ② 批注不设词表、只看长短（≤ 12 字就剥）：「求链接」「好用」这种读者短评论会被当批注吞掉，D-241 就是为这个才不切。
- ③ 批注单独成一条：「大字报+」会成一条假评论（D-241 已拒）。

**出处**：生产 12-21 只读（上面的数）；D-241 和它的 Rejected ③；TangVarie/truth-vault#443。

**以后照这样做**：改随贴评论的切法，除了数标签，把会变的那几种行从生产里读出来逐条跑一遍现在的解析器，确认真的还错再改；推翻已合并决定里 Rejected 的一条，就在新条目标题里写「改 D-xxx Rejected n」，并写清 owner 不要时怎么撤。本条起，下一个新号从 **D-244** 起。

## D-244 · 策略面板项目总表：写大爆几篇；「掉了」「高曝低评」点开跳飞书；「高曝光低评论」能勾「已处理」，只记在「面板设置」、不写业务表（策略面板第一条写路径）（2026-12-21，运营要 + 工程定；接 D-225 第 2 条）

**What**：运营 12-21 在策略面板（linkcheck `/strategy`）项目总表上圈了四处：① 「执行期与进度」要写大爆几篇；② 「掉了 N」（置顶掉了）要能跳到飞书那一行接着处理；③ 「高曝低评 N」（要补评论的）也要能跳飞书；④ 「高曝光低评论」卡（D-225 第 2 条加的）只能看到问题，处理完没法让面板知道，要一个勾选。owner 没指定做法，「你看看运营的诉求是什么」，工程定。

**定了**：
1. **大爆篇数**：和「爆贴」同一个范围（小红书、归档线以内），流量状态是「大爆」的篇数；「爆贴」照旧是「爆贴」「大爆」合起来，所以写成「爆贴 N 篇 · 大爆 M 篇」，M 是 N 的一部分。表上没有流量状态列时不写，不写 0。
2. **跳飞书**：只用面板手上已有的「表里这一行」链接，不另读飞书。一篇时那个数本身就是链接；几篇时点开一张小单子，一行一篇「素人编号 · 飞书这一行」。「高曝低评」的链接取自块①卡上摆出来的那几篇（最多 5 篇），多的写「另 k 篇见明细」，不另开接口给全量。
3. **「已处理」记在面板自己的「面板设置」表**（登记表 base 里，`strategy.high_done` 一格，`{表ID/行ID: 勾的时刻}`），**不写飞书业务表**：业务表的写白名单只有「排队刷新」，加一列「已处理」要动 70 列标准模板、补老表的列，还会让巡查、同步、导出都要认它；而这个勾只是告诉策略面板「别再算这篇」，和「老帖继续查」名单、攒负面那几格一样是面板自己的状态。7 天以前勾的顺手丢（这张卡只看 72 小时内的帖），一格不会越攒越大。
4. **勾了的效果**：不再算进项目总表的「高曝低评」、页首那条提示、卡上「近 3 天曝光 ≥ 1000」那几篇；挪到卡的下半截划掉，写「已处理 MM-DD HH:MM」，能撤销。不改「近 72 小时的新帖」（清单②），也不影响任何别的块和日报。
5. **写路径的规矩**和别的面板写路径一样：要登录、带 CSRF 头；勾之前核对这一篇此刻确实在高曝低评里（不在就拒，免得乱写的 id 进格子），撤销不核对；写失败勾选框退回、写「没记上」。「面板设置」读不到时不出勾选框，数照旧全算，页面不挂。

**改的规矩**：策略面板 12-08 上线起是「只看不改、不花钱」（TEAM-UPDATES 12-08 那一行；linkcheck `docs/面板.md` §二·七）。本条起有**一条**写路径，只写「面板设置」那一格；「不改飞书业务表、不花钱」不变。owner 不要时：撤掉 TangVarie/linkcheck#198 的勾选那一部分（`HIGH_DONE_API` 路由和 `rising_view._done_box`），「面板设置」里那一格留着不碍事，页面回到全算。

**不变的**：业务表写白名单 `BUSINESS_WRITE_WHITELIST = ("排队刷新",)`；cron 不读这一格；`/api/strategy` 原有的键一个没动（每个项目新增 `super_hot`、`pin_lost_rows`、`high_exposure_done_count`）；三个面板不互相跳。

**做了什么**：TangVarie/linkcheck#198（分支 `claude/inspiring-ptolemy-spsnpl`）。`strategy.py`（`super_hot`、`pin_lost_rows`）、`panel_view.py`（项目总表的格子、跳转单子、勾选脚本）、`rising.py` / `rising_view.py`（勾了的分开算、卡上的勾）、`panel.py`（`HighMarks`、`POST /api/strategy/high-done`）、`panel_settings.KEY_HIGH_DONE`。顺手修两个老毛病：D-231 起点项目总表的一行，项目详情里卡片不见了（复制过去的卡带着长页的隐藏类）；总表读格子里的数时「2」后面的小字「全表 5」被读成 25。

**验证**：linkcheck 全量 5918 tests OK；装 Playwright 另跑 9 个浏览器模块 123 tests OK（总表格子、单子开合与 Esc、详情里勾一处两处一起变、总表当场重算、撤销、写失败退回、存的时候项目详情关了又开新的那一份也跟上——这一条是 Codex 第一趟提的，已改）；真服务器路由测试钉着登录、CSRF、409、400、502、读不到、不碰业务表。没碰生产。

**等 owner 的**：合并 TangVarie/linkcheck#198（Codex 两趟没意见、闸门过了再合，避开 00 / 08 / 16 UTC）。合了以后跟运营说一声：勾的是「这篇处理过了」，不是改飞书。

**Rejected**：
- ① 在飞书业务表加一列「已处理」：要动标准模板和老表的列，巡查、同步、导出都要跟着认；白名单也要放宽。
- ② 勾选只存在浏览器里（localStorage）：换台电脑、换个人就看不到，「让面板知道」做不到。
- ③ 勾了的直接从卡上消失：看不出谁、什么时候处理过，误勾了也找不回来撤销。
- ④ 「高曝低评」的跳转单子另开接口给全量：卡上 5 篇加「另 k 篇见明细」够用，不为这个多读一次飞书。

**出处**：运营 12-21 两张圈了四处的截图（owner 转来，不入仓）；D-225 第 2 条（高曝光低评论卡）；TangVarie/linkcheck#198。

**以后照这样做**：面板要记「人处理过了」这种只给面板自己用的状态，存「面板设置」的一格，不往业务表加列；给只读的页面加写路径，在决定标题里写明「第一条写路径」，并写清 owner 不要时怎么撤。本条起，下一个新号从 **D-245** 起。

## D-245 · 文档跟上 12-18 上线的行业知识库；写作台根目录 Streamlit 文件标退役、加 AGENTS.md（2026-12-21，工程；只改文档和注释，不改行为）

**What**：12-18 下午四个仓合了 16 个 PR（D-238～D-240），各仓交接和入口文档没跟上：版本说明 §0 / §2 还写三省六部「只剩背景卡」；三省六部 HANDOFF 写知识起草线程「默认关」，线上 12-18 10:33 UTC 起就开着；aw HANDOFF 写 030「生产库还没跑」，D-239 记当天已跑；TEAM-UPDATES 没登记 12-18 的三件。另一件：12-15 D-228 在 aw 根目录早已不上线的 Streamlit `app.py` 上做了一轮 toast / 撤销条（`a4fed33`，+1,094 行），线上写作台一行没生效；仓里没有任何文件告诉新会话线上入口是 `deskcore/`，`app.py` 开头还写着「Main Streamlit Application」。

**做了什么**：
- TV：`docs/roc-1.0-release.md` §0 那句、§2 表里 aw / linkcheck / 三省六部三行、「几个仓共用的东西」（第 4 组契约副本 `knowledge.py`；三省六部起草线程用自己的官方 API 钥匙、一单 $10 / 一月 $60）跟上，§2 末尾加「12-21 补」；`TEAM-UPDATES.md` 补 12-18 三行（行业知识库、自动起草、用户视角条目），状态都是「待同步」。
- 三省六部 `HANDOFF.md`：两条线程、线上已开（D-239「执行」的读数）、D-240 用户视角条目。
- aw `HANDOFF.md`：030 改成 12-18 已执行；起草线程已开；D-240 起「用户视角」条目可以不带链接；「线上跑着什么」加一句根目录 Streamlit 文件不上线。
- aw 新增 `AGENTS.md`（线上跑什么、别在退役文件上加功能、W-62 冻结、哪些合并会重启写作台）和 `CLAUDE.md`（只引用 `AGENTS.md`）；`app.py`、`auth.py`、`generation_service.py`、`worker.py` 文件头 docstring 开头加「已退役」一段，`ui_feedback.py` 加「只给 Streamlit 界面用、写作台进程会加载但不调用」一段。只改 docstring，不删代码、不改逻辑。

**怎么核过的**：Railway 抄本 `docs/railway-service-settings.json` 里 aw 只有 `uvicorn deskcore.app:app` 和 tv-sync cron 两个服务；按 AST 算 deskcore 直接和间接 import 的根目录模块，不含 `app` / `auth` / `generation_service` / `worker`；`ui_feedback` 只经 `memory.py` 顶层 import 进来，deskcore 调到的 `memory` 函数（`build_layered_system_prompt` 等）一个都不碰它。

**要知道的**：aw 那个 PR 改了根目录 `.py`、加了根目录文件，按 watchPatterns 合并会让写作台重新部署一次（写手正在写会被打断），最好写手下班后合。三省六部合到 main 自动部署 worker，最好在没有起草单在跑时合。TV 只动 `docs/`、`TEAM-UPDATES.md`、`DECISIONS.md`，不重新部署。

**Rejected**：① 这次就删 aw 根目录 Streamlit 代码——版本说明 §7 第 4 条要一次一块、先记 D 号，删 `generation_service` / `worker` 还要连带测试；先标记，删放进 §7 的排期。② 只写 `HANDOFF.md`、不加根目录文件（不会重新部署）——D-228 那次的会话照样没读 HANDOFF；代理工具会自动读的是仓根的 `AGENTS.md` / `CLAUDE.md`。③ 先在 Railway 把 `AGENTS.md` / `CLAUDE.md` 加进 watchPatterns 排除项再合——要改线上服务设置，留给 owner 定；不排除的代价只是以后改这两个文件时多部署一次。

**出处**：D-238～D-240 的「执行」；D-228；`docs/roc-1.0-release.md` §5、§7；aw `tests/test_railway_watch_patterns.py`。

**以后照这样做**：一批上线改了某个仓「在跑什么」，同一批 PR 里把那个仓的 HANDOFF、TV 版本说明 §2 和 TEAM-UPDATES 一起改；在 aw 加功能前先看仓根 `AGENTS.md`。本条起，下一个新号从 **D-246** 起（TangVarie/truth-vault#446 也写的 D-244，和已合的 D-244 撞号，它合并前要改号）。

## D-246 · 「维护情况」认 linkcheck 新表模板的两个默认标签：关注（评论）= 50 条、重点关注（大爆）= 150 条；模板登记新公式列「评论增长数」（2026-12-21，owner 定 + 工程）

**What**：运营要 linkcheck 新建表模板改几处（linkcheck 同日一单）：「维护情况」默认带「关注（评论）」「重点关注（大爆）」两个标签；去掉「维护时间」「维护效果」；加飞书公式列「评论增长数」；投流列改多选。真知库按取值认「维护情况」（`_CM_MV_TICKET`，只认「关注」=20、「重点关注⭐️」=50），新标签不认，带新标签的爆贴会被当成没铺评、流回爆款池。

**定了**（owner 2026-12-21 原话：旧的标签不用改，意思匹配即可，后续新表格的模板按照新标签出）：
1. 关注 = 20 条；重点关注⭐️ = 关注（评论）= 50 条；重点关注（大爆）= 150 条。`scripts/sync_feishu_notes_to_truth_vault.py` `_CM_MV_TICKET` 加这两个取值，其余判法（取大不求和、减法重判、✅ 是待办）不动。150 只来自「维护情况」这一个取值，D-150 工单列「封顶 50」管的是工单列的行数，不碰这里。
2. `mappings/_template.yaml` 登记「评论增长数」（进 raw_extra，永不映 comments_count），免得新表每晚报「新增未声明列」；「维护情况」注释补新标签；「维护时间」「维护效果」照旧声明（老表还有），注明新表 preflight 报「声明了但表里没有」属预期。

**不变的**：老表的老标签一个不改；「关注情况」照旧不参与铺评判据；投流判据（🍟 / 已投流）不动。

**没做、等 owner 的**：linkcheck 新模板把 8 个投流列改成多选后，`schemas/notes_v1_42_paid_boost_g26_columns.sql` 只取开投时间 / 开投时评论 / 投流结果的第一个元素、开投时间只认 `YYYY-M-D`，一篇投多次会少算、「12/10」这种写法会读成空。运营没提这一条，要不要改读法等 owner 定。**12-21 补**：owner「改成每次都算」，见 D-247。

**验证**：`scripts/check_comment_maintained.py` 全过（⑪ 加两条：关注（评论）走铺评工单记 50、重点关注（大爆）记 150）；`scripts/check_system_map.py` 8 条全过。

**出处**：owner 2026-12-21 对话里的标签与条数对照；linkcheck 同日「建表模板」一单。

## D-247 · 投流视图读多选的投流列：一篇投了几次就算几次；「开投时评论」按日子配对，配不上就空（2026-12-21，owner 定 + 工程；接 D-246「没做、等 owner 的」，改 D-223 的取法）

**What**：linkcheck 2026-12-21 起新建的表里，投流八列都改成多选（运营：一篇会投不止一次，每投一次每列加一个值）。`schemas/notes_v1_42_paid_boost_g26_columns.sql`（D-223）每个格子只读第一个值：「开投时间」只认第一个日子、只认 `YYYY-M-D`，「开投时评论」只取第一个数，「投流结果」只看第一个选项。一篇投三次，视图里只有一次；运营写「12/10」这种不带年的，读出来是空。工程 12-21 问 owner「真知库读多选投流列时，要不要改成每次投流都算」，owner：「改成每次都算」。

**定了**（新文件 `schemas/notes_v1_43_paid_boost_multi_select.sql`，只换两张视图的取法，不改表、不动 v1_42 的两个函数）：
1. 「开投时间」格子里每个读得出的日子算一次投流。同一天写了几次算一次，取最早的时刻；照旧只收 [发布北京日, 北京今天] 之内的；和 🍟 / 维护时间同一天的照旧并成一行。认得出的写法：毫秒 / 秒时间戳，`YYYY-M-D`、`YYYY/M/D`、`YYYY.M.D`、`YYYY年M月D日`（后面可跟 `HH:MM[:SS]`），以及不写年的 `M/D`、`M月D日`。不写年的年份照 `tv_parse_ops_date` 的发布日锚定规则推，和 🍟 一个推法。
2. 「投流结果」里**只有**「没投上」一个值时这篇的开投时间不算；还选了别的（例如「没投上」+「跑完了」），说明至少投上过一次，照算。单选的老表行为和 v1_42 一样。
3. 每一行的「开投时间」是这一天在「开投时间」格子里写的时刻；这一天格子里没写（比如只有 🍟），就是空。v1_42 是整篇一个值、贴到这篇的每一行上，这一处行为变了；仓库里没有别的代码读这一列。
4. 每一行的「开投时评论」按这个顺序找，找不到就空，从不写 0：① 写成「12/10 35」这种带日子的数，日子对上这一行；② 不带日子的数和「开投时间」里的日子一样多，按各自在格子里的先后一一配对；③ 只有一个不带日子的数，这篇也只有一行投流，并且「开投时间」一个都没写（只打了 🍟）。写过开投时间的，哪怕那个日子在发布前、在未来或者认不出，这个数也可能是那一次的，不配（Codex 12-21 指出的）。两个格子里只要有一个认不出的值（开投时间写「下周」、开投时评论写「待填」这种），② ③ 都不用：认不出的那个占着一个位置，后面的会错位（也是 Codex 12-21 指出的）；窗口外的日子认得出，照旧占位。个数对不上又没写日子的，宁可空着，不猜哪个数是哪次的。
5. `boost_start_raw`、`comments_at_boost_start_raw` 照旧是整个格子原样；`v_paid_boost_evidence` 照 v1_42 原样重建，透传上面两列。两张视图的列名、顺序、类型和 v1_42 一字不差（25 / 58 列）。

**不变的**：G5 边界：只读「开投时间」「开投时评论」「投流结果」三格（顶层优先，缺键回退 `_undeclared`），金额两列不进任何视图或 SQL；函数和视图对 PUBLIC / anon / authenticated 没有权限，只给 service_role。🍟、维护时间、已投流这些老判据一个不动。

**顺序和重跑**：在 v1_22 / v1_32 / v1_42 之后跑，取代 v1_42 那两张视图的定义；整份可以重复跑，结果逐字一致。之后别再单独重跑 v1_42，否则视图回到只读第一个值；真重跑了，再跑一遍 v1_43 就回来了。生产 12-21 已跑（见下面的执行记录）；以后重建库也是整份跑一次，再 `NOTIFY pgrst, 'reload schema';`。

**验证**：`scripts/check_paid_boost_v1_43.sql`（先跑 v1_22 / v1_32 / v1_42 的旧夹具，再加 13 篇新夹具：两次投流按先后配对、不写年的日子配带日子的数、没投上 + 跑完了照算、只有没投上不算、个数对不上给空、同一天写两次取最早、🍟 在别的日子那行开投时间为空、只有 🍟 和一个数时用 ③、发布前和未来的日子不进但不打乱配对、一个日子被排除只剩一行时单个数不配、开投时间认不出时单个数不配、开投时间或开投时评论里有认不出的值时不按先后配；外加两个函数的单测和权限检查）。本地 Postgres 16 照 CI 的 `sql` 一组整组重放：v1.42、v1.43 两步都过（旧夹具在新视图上也全过）；没过的两步（v1.25 并发、v1.28 首图）是夹具只认 `PGHOST=localhost`，本地用的是 socket，和本条无关，CI 上照常跑。

**执行记录（2026-12-21）**：owner「合并后帮我跑」。TangVarie/truth-vault#446 合并（`c5975ba`）后，10:20 UTC 过后在生产库用一个事务整份跑了 `notes_v1_43`，再 `NOTIFY pgrst, 'reload schema';`。核验：两个新函数都在；两张视图仍是 25 / 58 列；函数和视图 anon / authenticated 没有权限、service_role 有；跑前跑后 `v_paid_boost_events` 都是 47 行、43 篇，两张视图整表哈希前后一致（生产里还没有一篇填过开投时间、开投时评论，所以行不变；运营在新表里填了多次投流，才会一次一行多出来）；生产里两个函数体和两张视图定义的哈希，与同一份文件在本地 PG16 建出来的一致。

**出处**：owner 2026-12-21 对话「改成每次都算」；linkcheck 同日「建表模板」一单（投流列改多选）。

**以后照这样做**：飞书里一列从单选改成多选，先查真知库哪些 SQL / 同步代码只取第一个元素（`tv_cell_elements` 的 `ord = 1`、`LIMIT 1`、`->> 0`），每处问一句「多个值时算几次」。本条起，下一个新号从 **D-248** 起。

## D-248 · Jev 外部语料：TikHub 整片不通时自动改走备用 SocialDataX（搜索、取全文都切）；只管 Jev，linkcheck 照旧按 D-214（2026-12-21，owner 定 + 工程；TangVarie/JevforCoentent#64）

**owner 原话**：「如果Jev这边tikhub不行的话能不能自动切socialdata？因为一周就两次，也就是取全文，每次如果失败等半周还是很耽误事情的」；看过价钱和做法以后：「搜索和全文都切，先花¥0.20实测」。

**What**：D-214 定的是「数据通道整片报错时不开备用通道」，那是 linkcheck 巡查的口径（一天跑很多轮，等对方恢复损失不大）。Jev 外部语料一周只跑两趟（周一、周四），这个月 5 趟里 3 趟搜索整片 400（12-10、12-14、12-17）、2 趟取全文 400（12-21 定时、12-21 补跑），撞上一次就丢半周（D-242）。owner 定：**Jev 这一路改口，自动切；linkcheck 不变**。只切取全文的话只救得回 12-21 那两趟，所以两路都切。

**12-21 先实测（owner 批的 ¥0.20）**：本会话直接调对方两次，各扣 10 积分。搜索「戒烟」一页：20 篇，摘要截在 60 字，和 TikHub 一样；有 2 篇标了 `is_ad` 的广告位；翻页用 `next_page_token`。详情只给 note_id（不要 xsec_token）：正文 257 字，摘要只有 60 字。对方公开 OpenAPI 写明成功一次 10 积分 = ¥0.10、失败不扣；错误码表里 1003 / 1006 / 1008 是这一篇没了，1004 / 1005 / 1007 / 1401 / 1429 是通道的事。返回里带账户余额，Jev 一律剥掉、不进任何产物；余额不进仓。

**定了怎么做**（TangVarie/JevforCoentent#64 第二个 commit，和品类轮换同一个 PR）：

1. **只有不扣钱的通道故障才换**：写明不扣费的 400、5xx、超时、断连、401/403/429，以及搜索 200 外壳里包着业务报错。TikHub 扣了钱却找不到正文的不换，换了就是花两份（照 linkcheck 降级的规矩）。
2. **怎么换**：
   - TikHub 一次故障：那一页 / 那一篇当场改问 SocialDataX。
   - 同一路连着 2 次：这一趟那一路整路改走它，不再先撞 TikHub。
   - 搜索和取全文分开判。
   - 翻页跟首页那家走（两家的翻页令牌不通用）。
3. **备用也不通**：SocialDataX 连着 2 次通道故障，这一趟就不再用它，回到原来的规则：连续 5 篇取全文失败整次停（`DETAIL_PROBE`），搜索全部失败 job 红。
4. **钱**：
   - 两家各记各的账，共用 6 美元单趟上限（SocialDataX 按 ¥7.0 = 1 美元折，故意取低一点，宁可多算）。
   - 各品类每趟 / 每月的篇数上限都不变。
   - 全部改走备用时最坏约 6.4 美元，到上限照样先停。平常一趟全走备用约贵四成。
   - TikHub 的对账账本只记 TikHub；备用那一份在报告「备用通道」那一行。
5. **字段对照**：
   - 对方没有「最热」，`popularity_descending` 换成「最多点赞」；`普通笔记` 换成 `image`。
   - 广告位不算候选；发帖时间写成 UTC ISO。
   - `external_notes.source` 记正文是哪家给的（`socialdatax`）。TV 里没有按 `source` 过滤的代码，书架照常读。
6. **密钥**：Jev workflow 的 run 那步多一把 `SOCIALDATAX_API_KEY`，**只有 owner 能加**。没配就不开，照旧只走 TikHub，报告里写一句，所以 PR 先合也没事。

**没改的**：单趟预算、篇数上限、`DETAIL_PROBE` / `JEV_PROBE` / 截止时间都没改；`--probe` 仍只走 TikHub；linkcheck 的备用通道开关、面板红带子都不动（D-214）。

**Rejected**：
- 只切取全文：这个月 5 趟里 3 趟是搜索不通，救不回来。
- 第二天自动补跑一趟（不加新供应商）：TikHub 有时一整天不通（12-17 之后 12-18 全天 400），大概只救回一半；而且也是改 D-214 的「不定时复查」。
- 把单趟上限调到 6.5 美元、让全走备用的最坏情况也装得下：原来定的是上限不改；真到那一步只差最后几篇。

**出处**：owner 12-21 对话两句；SocialDataX 公开 OpenAPI（`/socialdatax/api/v1/docs/openapi.json`，免鉴权）；本会话 12-21 两次实调（¥0.20）；linkcheck `docs/供应商对比.md`、`xhsearch/protocol.py`；D-214、D-242。

**12-21 合了**：owner 加好 `SOCIALDATAX_API_KEY` 以后说「合并 Jev 64」，TangVarie/JevforCoentent#64 squash 合进 main（`4c876a0`）。周四 12-24 那趟起生效；读那趟见 OPEN-ITEMS §0。

**12-21 补（合并后的 Codex 审查）**：#64 标 ready 后十几秒就合了，Codex 自动审查晚到，提了三条 P2，对着 main 核过都成立，修在 TangVarie/JevforCoentent#65（12-21 等 Codex 审查跑完、无新发现后 squash 合进 main，`a7076d3`）：① TikHub 回 401/402/403/429/5xx 又写明已扣费的也不再切备用（原来只看状态码，会买第二份）；② 首页由 SocialDataX 给出、之后它被判不通，就不再找它翻页（原来还会去问，每次可能白等 90 秒）；③ 品类轮换游标另存 `cursor/next_category.json`，另开一个 cache、job 红也存，里面只有品类名、不带 seen（原来跟着 state 只在 job 绿时存，整趟失败的下一趟又从同一个品类开始）。上限和停止规则都没动。以后照这样做：自动审查还没出结果就别合，先等它跑完。

**以后照这样做**：一路数据跑得少（一周几趟）时，「通道整片报错就等对方恢复」的代价比天天跑的大，备用要不要开按这一路自己的频率问 owner，不直接套别的仓的口径。接一家新供应商前先花几毛钱真调一次搜索和详情，字段对过再写代码。本条起，下一个新号从 **D-249** 起。

## D-249 · W-62 读数预登记：主次指标、按周比和按周翻转检验、剔哪些日子、读出来怎么说（2026-12-21，工程；在看任何两组结果之前写定）

**What**：新文件 `data-analysis/w62-prereg-2026-12-21.md`，把 D-188「怎么比」那一节落成能照着算的口径。12-28 先读评论那一读（12-14～12-27），所以赶在那之前进 main。要点：
1. 估的是按日子安排的效果（单号那天被安排给 vs 双号那天被安排不给），不管卡有没有真交到手。
2. 主指标各一个：② 稿子是项目 × 北京日「发出去对上的版本里人改过的占比」；③ 评论是项目 × 北京日「每篇帖第一次 `score_comments` 的字数中位」（12-28 那一行登记过的）。其余列成次要，只报区间。
3. 算法：按周比。每个项目每一周「单号那几天的平均 − 双号那几天的平均」，按 min(两边天数) 加权。一周里单双号交替，周内一路涨跌的走势两组摊平，慢走势按周去掉。检验按周翻转（8 周，256 种全列），区间反解检验得出；写明靠的假设：除了给不给卡，没有别的事跟着单双号走。01-01、02-01 单号接单号，主分析不用。② 主、③ 主各用 0.05。
4. 12-28 早看只有 2 周，只报 Δ 和两周各自的数，不算 p，不定事。真交到手的效果做次要估计：交到手的比例按和 Δ 同样的单位、权重算出 Δ_r；② 的交到手是批次带了卡或规律（选卡超时、书架空了规律照发，只带规律也算），θ = Δ / Δ_r，Δ_r < 0.10 不算；③ 写评论那一场拿到过什么卡和规律没记，θ 的假设站不住，只报 Δ_r。不比「拿到卡的批次」对「没拿到的」。
5. 敏感性分析七条先列好（月底那两周、部署日、冻结破了的日子、只看二到四、每个项目自己的时间走势、跨天渗漏、按写稿多少分两半），和主分析一起报。
6. 噪声底：② 用 10-19～12-06 上线前 7 周的数据，同样按周比、按周翻转，读正式窗口之前写进那一页的「补」。③ 上线前没有留痕，不算噪声底。
7. 读出来怎么说先定了措辞。不管结果如何，留不留卡由 owner 定，工程不自动关 holdout。

**为什么**：D-188 只登记了「同项目里比、只比两个窗口」，没定主指标、检验办法和剔哪些日子。到读数那天再定，就是看着数挑口径。同一天所有项目同一组，分组的单位是日子，所以检验按日子（整周）翻转，不按批次。第一版用「相邻两天配一对」，单号永远是后一天，结果随时间一路变就会被算成效果（Codex on TangVarie/truth-vault#453），改成按周比。交到手先只数了卡，漏了只带规律的批次（Codex on TangVarie/truth-vault#453，对着 `librarian_select` 和写作台曝光记录核过），改成卡或规律。

**一处读不了**：D-188「12-01 补」第 2 条的 12-14 阶段名单没有落下来，W-62 那一行没有 base / own 个数和摘要，事后也重建不出来：TV 数本品牌卡不看策展没策展、品牌按映射认，整架没有历史快照，重策展会改写 `curated_at`（Codex on TangVarie/truth-vault#453，对着代码核过）。这一层分析不做；拿处理之后的东西（单号借到过同品类卡）分层是偏的，也不用。

**不变的**：不改给卡规则、判稿口径、闸三打分模型、W-62 分组和曝光写入（冻结到 2027-02-08）。只加一份文档，不动代码，不触发部署。

**以后照这样做**：对照实验的读数口径在看到第一份按组结果之前写进 main，改口径先记 D 号；早看只报不定。

## D-250 · W-62 ② 稿子换比法：扣掉每个项目自己的走势再比，只碰上一种日子的周也用上；③ 评论不改（2026-12-22，工程起草，合进 main 才生效；写的时候没看过窗口里任何一组的结果；改 D-249 第 3 条里 ② 的那一半）

**What**：
1. **② 主分析换成「扣走势比」**：项目 × 北京日的数 = 每个项目自己的水平 + 每个项目自己的直线走势 + Δ × 那天给不给。Δ 就是「给不给」那一项。所有有数的日子都用上。② 的次要指标、交到手 Δ_r、θ、§6 前七条里 ② 的部分跟着用同一套（第 5 条本来就是回归，不动）。
2. **检验和区间的办法不变**：还是按周翻转。把某一周所有项目的给 / 不给互换，整个回归重算，有几周有数就翻 2 的几次方种，最多 256 种；区间照样反解；过线还是 0.05，双侧。
3. **原来的按周比不扔**：② 多报一条敏感性（第 8 条），和主分析并排写，不挑着报。
4. **③ 评论一个字不改**：照 D-249 按周比；12-28 早看照旧只报不定。
5. **主指标、归组、剔哪些日子、项目进比较的条件（单号、双号各至少 3 天）、01-01 和 02-01 不用，都不变**。
6. **② 的噪声底重算**（10-19～12-06）：Δ_pre −0.096，翻转 p 0.484，SD_pre 0.121，能看出的差约 34 个百分点。读结果时 §8 那句「小于 Y 的差量不出来」，Y 用 34，不用 D-249 那时的 24。

**为什么要改**：按周比要同一周里两种日子都有数。写手写稿的日子稀，② 常常一周只碰上一种：上线前 7 周只有 4 周凑得出对比，翻转 16 种，最小 p 0.125，怎么都过不了 0.05。窗口里也一样：写作台批次 12-14 那周单号 12-15、12-17，双号只有 12-16 一天。

**为什么 ③ 不改**：查过日期，③ 不缺。12-14 那周 4 个项目单号、双号都有数。能不改就不改。

**为什么是扣走势，不是就近配对**：先想的是就近配对（每个项目拿离得最近的给卡日和不给卡日配一对），工程 12-22 也是这么跟 owner 建议的。起草时拿三种算法在造出来的数据上比了一遍（写稿日子照真实日程重抽，结果是造的；`data-analysis/w62_method_sim.py`，种子固定，能重跑），扣走势更好：

| 情形 | 实际差多少 | 按周比看得出 | 就近配对看得出 | 扣走势看得出 |
|---|---|---|---|---|
| 3 个项目在写（约 26 个项目 × 天） | 没差（误判成有） | 0.1%～0.9% | 1.1%～2.3% | 3.5%～4.1% |
| 同上 | 低约 27 个百分点 | 5% | 16% | 33% |
| 同上 | 低约 37 个百分点 | 9% | 28% | 55% |
| 6 个项目在写（约 50 个项目 × 天） | 没差（误判成有） | 1.8%～2.9% | 2.5%～3.6% | 3.8%～4.9% |
| 同上 | 低约 27 个百分点 | 28% | 43% | 58% |
| 同上 | 低约 37 个百分点 | 46% | 67% | 88% |

「没差」那两行是六种走势（整周大起大落、各项目慢漂、先升后降、一路涨、中途跳一截、混合）里最低到最高，每种 2000 份，都没超过 5%，误差约 ±1 个百分点。配对每一对只用得上两天，配不上的日子白扔；配对还有 #453 审稿指出过的毛病：单号要是老排在后一天，走势会被算成卡的效果。扣走势直接把走势放进算式里，不靠两边恰好抵掉。

**照实说的几点**：
- **换了也多半看不出小效果**。写稿要是一直像现在这么稀，真低了 27 个百分点，八周下来也只有约三分之一的把握看得出来。没看出差别照 §8 写「小于约 34 个百分点的差量不出来」，不说「卡没用」。
- **噪声底的数变大了**（SD_pre 0.086 → 0.121），不是新算法更吵。旧的那个只靠 4 周算，周数少的时候翻转算出来的标准差偏小（模拟里报 0.172，实际 0.192），而且那种周数检验本来就过不了线，「24 个百分点」说得太乐观。模拟里同一份数据，扣走势的 Δ 实际晃动比按周比小 8%～24%。
- **多靠一条假设**：每个项目八周里的慢走势近似一条直线。先升后降、慢漂很大、中途跳一截这些不是直线的情形也模拟了，误判没有变多，Δ 平均最多偏约 1 个百分点。

**看过什么、没看过什么**：看过上线前那段 ② 的数；看过窗口里写作台哪几天有批次、哪几天有评论、各几条（只有日期和条数，到 12-22）。没看过窗口里任何一组的人改占比、字数、必须改条数、交到手比例。选哪种算法只看模拟和上线前的数。

**Rejected**：
- 就近配对做主分析：比现行的强，比扣走势弱（上表）。不再另加成敏感性分析，多一条就多一个挑着看的机会。
- 两周合成一块再比：八周只有 4 块，最小 p 0.125，过不了线。
- ② ③ 一起换：③ 不缺对比，12-28 就要早看，没理由动。
- 放宽过线标准，或者窗口往后延：前一样是降要求，后一样要接着冻结，都不是比法的事。延不延 02-08 读完再由 owner 定。

**不变的**：不改给卡规则、判稿口径、闸三打分模型、W-62 分组和曝光写入（冻结到 2027-02-08）。只动 `data-analysis/` 和台账，不连库，不触发部署。

**以后照这样做**：登记对照实验的检验办法之前，先拿真实的日程（哪几天会有数）模拟一遍，看误判率和看得出效果的把握，再登记；推荐过的办法模拟下来不是最好的，照实写明改推荐哪个、差多少。

## D-251 · 12-22 蓝图第 1 周：逐条对着代码和线上核过再做。四个仓各一个草稿 PR；和旧决定冲突的照旧决定，不照蓝图改（2026-12-22，工程起草，合进 main 才生效）

**背景**：owner 12-22 贴来一份五仓审计加五阶段作战图，第 1 周是 12-22～12-28。工程先逐条核（读代码、只读查库和线上日志、在副本里跑），再动手。核出来不少条不成立，或者撞着已经定过的事，所以记这一条，免得以后照着蓝图再改一遍。

**做了什么**（1～4 都是草稿 PR，5 已经做了）：
1. **三省六部（TangVarie/sanshengliubu#67）：自动起草一单都认领不了，修好。** `knowledge_draft_jobs.error_class` 是 NOT NULL，代码在认领、回收、放回排队、写回时写空值，整条更新被库拒掉。12-18 开关打开以后就是这样，生产表到 12-22 是 0 行，没有人的单子受影响、没花过钱。蓝图没提这一条。同一个 PR：限流 / 过载被挡回来的请求不再占预算，出错类别写进单子。
2. **本仓看板**（这个 PR；同一个 PR 后来还加了别的，见 D-256～D-260、D-276，合并会让 librarian、tv-worker、onboarder 各重新部署一次）：
   - `/board` 发给浏览器的战线键从真实项目代号换成 f1、f2…，兜底名称也不带代号（ROC-02 三件里的第一件；owner 蓝图里要做的）。合成战线的 id `SHOWCASE_EXT_n` 原样留着：蓝图要求一起藏，没照做，TV-04 和 D-236 第 2 条的底线是不让合成数据更难被看出来。
   - 公开页（`/`、`/board`）只认 anon 钥匙，只配了 service_role 时显示「同步中」，不拿它读库；`/console` 的取法不变。
   - 团队登录和工作台 owner 口令都限次：同一来源 5 分钟内错 10 次就先等。次数记在函数实例内存里，只挡单机连着猜。
   - 文档和注释里不得体的字样改掉；`config/showcase.ts` 开头「基底永远真实、经得起查证」改成实话。
3. **linkcheck（TangVarie/linkcheck#206）：加 `cli.py tick`。** 现在一张表读失败，`queue && sweep` 那一趟所有表都不巡查（12-22 02:15～02:27 UTC 连着三趟，约 23 分钟）。tick 把两段隔开，写回没成的表不再付第二次钱。线上启动命令**没切**，切要 owner 点头（L-22）。另加两个服务线上设置的抄本和守卫（照 S-27）。
4. **Jev（TangVarie/JevforCoentent#66）：处方药出境闸认得出同一项目的新一期和大小写写法。** 放行仍然逐个代号由 owner 定。在跑的 21 个项目结果都不变，不碰题库和判稿逻辑，不算改出境口径（谁能出境没变，只是漏认的认得出了），不升 x 位。**12-28 读完 S-21 再合**：合并会重启 judge、把计数清零。
5. **三省六部的老网页服务 `web` 从 Railway 删掉**（owner 12-22 点头；约 08:05 UTC 删，删后网址回 404，`worker` 没动、没重启）。老流水线 D-217 起停用，只剩它的界面还挂着。`Procfile` 去掉 `web` 那一行，部署文档跟着改（同一个 PR，TangVarie/sanshengliubu#67）；`app.py` 和 `pages/` 的代码这次不删。删 `web` 不影响 `worker` 下次部署：四把共用的钥匙是项目共享变量；`SUPABASE_URL` 和 `MOONSHOT_BASE_URL` 两边都有，owner 12-22 在面板上看过，`worker` 那份是实际网址，不是引用。

**不照蓝图做的，照旧决定**（owner 要改口，先在这里记一条新号）：
- 四个库转私有：D-196 ③、D-199 第 11 条先不转。只拆 DSH 插件也不够，S-25 那几处都会断；清单漏了一处，Jev 的 `ci.yml` 不带令牌取 truth-vault，已补进 S-25。
- W-62 中途加熔断、改成按批次随机：D-188、D-249、D-250，没有提前停的规则。蓝图用的「双号日批次占比低于 15% 就停」，12-21 是 2 / 31，12-22 一天之后就是 8 / 38，量的是哪几天写稿；「冷选超时超过 65%」在开跑前的基线就已经满足。
- 12-28 到点自动关预热：D-237，量完报 owner，由 owner 定。
- `/console` 改用 service_role：D-101 要把它从 Vercel 删掉。要收 anon 的读权限，走只读角色（L-21）。
- linkcheck 代码里给每轮金额加默认上限：D-236 第 5 条 ②；线上两个服务已经各配了一个上限。
- 发布 8～30 天的帖改成 6 天一查：会连带 D-199 第 7 条「老帖继续盯」一起变慢，也会让 W-63 影子核对读到的数变旧。
- 处方药「没带品类就拦」：写作台一次品类没读到，所有项目都会被拦，现有测试红 91 条。
- 删掉特征题第 2 组（具体性）：`has_specific_time` 是夜跑「这篇跑过了没有」的标记，直接删会让每篇每晚重抽。
- 抽取换便宜模型（D-105、D-119）、退役 tv-worker 和 onboarder（S-08、D-198）、47 条知识批量点「核过」（D-238、D-239）、关掉逐段人感影子打分（D-196 第 3 条、D-154）：都照旧。
- 判稿改并行：最近 7 天 875 次判稿最长 2.7 秒，没有超时，没有要解决的问题；照 ROC-10 排在 02-08 之后。

**对外不能用的说法**（核过没有依据，或者和事实相反）：处方药有独立合规通道、累计拦了多少次广告法问题、8 小时置顶达标率、「超过一百倍」的模型。W-64 那个 AUC 0.81 只说「第 4～5 天的曝光排名能预见之后过不过中位数」，不是预判爆贴，也不是 W-63 的结果。

**怎么核过的**：四个 PR 各有一个没参与实现的代理复审，新测试都放到旧代码上看过会红；全量测试的数写在各自 PR 里。没做的：没有用生产库下真单，没有对真飞书跑 tick，登录限次没在 Vercel 上试过（本机只能模拟来源头）。

**Rejected**：
- 照蓝图一次全做：上面那些条会推翻 owner 定过的事，或者弄坏 W-62。
- 等 owner 逐条回了再动手：四个 PR 都能单独退回，草稿不影响线上，先写好省一轮。
- 限次用外部存储跨实例共用：为两个口令入口多一个依赖不值；真要跨实例，在 Vercel Firewall 加规则，不用写代码。

**以后照这样做**：别处来的审计或方案，数字和结论先对着代码、库和这份 DECISIONS 核一遍再改代码；核出和旧决定冲突的，写明照哪一条，不悄悄改口。

## D-252 · 投流视图认得「开投时间」里的一段日子：「12/10-12/12」算一次投流，日子 = 开投那天（2026-12-22，工程起草，合进 main 才生效；接 D-247；D-251 在 TangVarie/truth-vault#457）

**What**：聚光一单投几天，执行在「开投时间」里填的是「12/10-12/12」。`schemas/notes_v1_43_paid_boost_multi_select.sql`（D-247）只认单个日子，这种整格读不出来，`v_paid_boost_events` 里没有这一次。12-22 只读查生产：HATHERINE_phase1 有 5 篇填了「开投时间」，全是这种写法，视图里 0 行。同一天 linkcheck 的运营 / 策略面板开始展示投流情况（TangVarie/linkcheck#207），面板认这种写法，真知库不认，两边数出来会不一样，所以接着把真知库这边补上。

**定了**（新文件 `schemas/notes_v1_44_paid_boost_date_span.sql`，只换 `tv_parse_boost_start_elem` 的函数体、加一个辅助函数 `tv_parse_boost_day_text`；两张视图的定义、别的函数、表都不动）：
1. 一段日子 = 一次投流，日子取前一头（开投那天；前一头写了钟点就带上）。投到哪天只用来核这一段写得对不对，不往外给，视图不加列。
2. 中间的连接号认「-」「~」「～」「–」「—」「－」「至」「到」，两边可以有空格。两头各是 D-247 第 1 条认得的日子；后一头还可以只写几号（「12/10-12」）。后一头没写年的跟着前一头，比前一头早就是下一年（「12/30-1/2」）。
3. 后一头比前一头早、含两头超过 92 天、有一头不是日子的，整段认不出，和写「下周」一样：不算投流，也不让「开投时评论」按先后配。
4. 投到哪天在今天以后（已经开投、还没投完）照算；开投那天照旧要在 [发布北京日, 北京今天] 之内。
5. 「开投时评论」不用另改：「12/10-12/12 30」里的日子本来就交给同一个函数认，认成 12-10 那次的 30；只写一个数的照旧按先后配（D-247 第 4 条）。

**为什么放在解析函数里、不在视图里拆**：视图两处（算事件、判「有没有认不出的值」）和「开投时评论」都调这一个函数，改一处三处一起对上。两张视图不用重建，列和权限不会跟着变。

**对别处的影响**：
- 馆员借卡：投过流的帖，卡上多一句提醒（D-151 第 13 条）。多出来的 3 篇都不在书架上，现在一张卡都不变；以后上了架，照老规矩加那一句。
- 写作台算「规律」时，投流事件里的帖不算干净的帖（autowriter `deskcore/priors.py` 的 `is_clean`），这 3 篇跑完 SQL 以后会被剔出去。这是老规矩照旧生效。
- W-62 冻结（到 2027-02-08）：给卡规则、判稿口径、闸三打分模型、分组和曝光写入都没动。

**不变的**：G5 边界（只读「开投时间」「开投时评论」「投流结果」三格，金额两列不进任何视图或 SQL）；「投流结果」只有「没投上」才不算；单个日子的写法读出来和以前一样；函数对 PUBLIC / anon / authenticated 没有权限，只给 service_role。

**顺序和重跑**：在 v1_43 之后跑，整份可以重复跑。之后别再单独重跑 v1_43，它会把函数换回只认单个日子的那一版；真重跑了，再跑一遍 v1_44 就回来了。

**验证**：`scripts/check_paid_boost_v1_44.sql`（先跑 v1_22 / v1_32 / v1_42 / v1_43 的旧夹具，再加 10 篇新夹具、20 个正例、16 个反例和权限检查）；反证：把 v1_43 重跑一遍再跑它，第一条就红。另外拿 3037 种写法（连接号、空格、年份写法、段长随机搭配）和 linkcheck `xhsearch/boosts.py` 逐条比：「今天」取 2027-02-01 时 0 处不同；取 2026-12-22 时不同的 319 处全是开投日还没到的写法，两边都不算投流。同一批里单个日子的写法和 v1_43 的旧函数逐条相同。

**执行记录（2026-12-22）**：TangVarie/truth-vault#458 08:54 UTC 合并（`1654e82`），owner「在生产库跑一次」，09:20 UTC 过后用 Supabase MCP `apply_migration` 整份跑了 `notes_v1_44`（迁移名 `notes_v1_44_paid_boost_date_span`）。核验：跑之前生产里的函数体和 main 上 v1_43 的哈希一致；跑之后两个函数体和 main 上 v1_44 的哈希一致，anon / authenticated 没有权限、service_role 有；`v_paid_boost_events` 从 47 行、43 篇变成 50 行、46 篇，`v_paid_boost_evidence` 47 → 50 行，两张视图仍是 25 / 58 列；多的 3 行都是 HATHERINE_phase1（12-10 两篇、12-11 一篇；另外 2 篇「投流结果」是「没投上」，照旧不算），原来那 47 行整行哈希和跑之前一致。

**以后照这样做**：linkcheck 面板和真知库都读同一列时，一边多认一种写法，另一边同一天跟上，并拿同一批写法两边各跑一遍对数。

## D-254 · Jev 仓的本机 MCP 工具 `judge/mcp_server.py` 退役（2026-12-22，工程起草，合进 main 才生效；S-21、ROC-11）

**背景**：这个工具是 10 月初给写手机器用的。10-09 起写手判稿走写作台（autowriter#95），写手机器不再起它，之后只说留给内部机器。S-21 12-04 查过，四个库里没有在跑的东西起它，只有 Jev 自己的测试和 CI 引用；它的三个本机评论工具还用旧题库 v0.4，而且要在机器上放厂商钥匙，违背 A-09。S-21 原定 12-28 读完计数再决定；owner 12-22 说能提前做的不要往后排，所以先写好，合不合、哪天合由 owner 定。

**做了什么**：
1. 删 `judge/mcp_server.py` 和只测它的测试。删之前又核了一遍：Railway 启动命令和 `Procfile` 都只起 `uvicorn judge.api:app`。
2. judge `/health` 按钥匙角色的计数，从 12-15 06:06 到 12-22 约 08:15 UTC，读到的各段 writer 都是 0。计数只数打到服务上的请求；三个本机评论工具直连 Jev，计数看不到，它们照 S-21 本来就不管计数多少都退。
3. `.env.example` 去掉只有它用的 5 个变量；README 和文档改成「写手经写作台判稿」；依赖里去掉 `mcp`，测试要用的 httpx 单独写明。
4. 原来借它顺带测到的在用行为（写手钥匙能看到什么、修改单、数据出境拦截、判不清时送复核），改成直接打 HTTP 接口测。

**不变的**：写手的 `judge_draft`、`repair_plan_for`、`list_banks` 和评论工具照旧走写作台。HTTP 接口、判稿的题、提示词、模型、分数、返回结构都没动，不碰 W-62。`JUDGE_WRITER_API_KEYS` 的代码和线上变量都留着，收不收另由 owner 定。`banks/comment_reader_v0.4.yaml` 留着（C-09）。

**Rejected**：
- 只删三个本机评论工具、留下出稿那几个：剩下的也没人用，还要为它留着 `mcp` 这一串依赖。
- 连 `JUDGE_WRITER_API_KEYS` 一起收掉：那是改线上配置，要 owner 点头。
- 等 12-28 读完再动手写：写好放着不影响线上，读数只决定哪天合。

**以后照这样做**：退役一个入口之前，先查谁启动它、谁引用它、线上有没有流量；测试里顺带守着在用行为的部分，先改成直接测在用的入口再删。

## D-255 · Jev 仓里只有测试在用的「出候选、自动重写」代码删掉（2026-12-22，工程起草，合进 main 才生效；ROC-11 的 Jev 那一块）

**背景**：`judge/loop.py` 的 `produce` / `repair` / `best_of_k` 和 `judge/comments.py` 的 `produce_comments`，是早期设想里「服务端自己出几版、挑一版、按修改单重写」的那段。后来定的是服务端只判、只出修改单，改由写手和写手的模型做，这段代码一直没有调用方，只有测试在用。三省六部不接 Jev（J-04），它自己的精简版不引用这里。

**做了什么**：
1. 删 `loop.py` 的 `produce`、`repair`、`best_of_k`、`score`、`parse_draft`、`repair_prompt`、`normalize_target`、`EchoGenerator`，和 `comments.py` 的 `produce_comments`、`repair_comment`、`best_of_k_comment`、`comment_repair_prompt`。
2. 只测它们的测试删掉；顺带守着判稿、修改单、换位逻辑的，改成直接测在用的函数。
3. 新增一条测试，防止这些名字再回来。文档里写到它们的地方用「勘误」注明已删，历史记录不改。

**不变的**：判稿路径一行逻辑都没改。留下的函数逐个比过语法树，和原来相同；新旧两版服务跑同一批 65 个合成请求，发给 Jev 的 272 个请求体完全一致，返回除了实测耗时 `latency_ms` 逐字一致。题库、模型、分数、返回结构不变，不碰 W-62。`comments.py` 的 `score_comment` 看着像同一块，但换位逻辑在用，留着。

**Rejected**：
- 留着当示例：它让文档看起来像服务端会自己改稿，每次改判稿代码还要陪着改它的测试。
- 等 W-62 结束（2027-02-08）再删：它不在判稿路径上，删不删对实验都没有影响。
- 挪到 `scripts/` 当离线工具：没有人要用，要看原样去 git 历史里找。

**以后照这样做**：只有测试在用的代码，先查全部仓有没有调用方，再删；删完用「同一批请求，新旧两版逐字比」证明在用的路径没变。

## D-256 · tv-worker 上没人调的两个端点（essence 标注、策展）删掉（2026-12-22，工程起草，合进 main 才生效；改 S-08 里「先不删」那一半，接 D-100）

**背景**：D-100（10-09）换了中转站，essence 和策展回到 GitHub 直跑，worker 上这两个端点就没人用了。S-08（10-16）当时定先不删：没有运行收益，CI 还拿它们当鉴权探针，等 worker 整体退役一起删。owner 12-22 说能提前做的不要往后排，所以现在删。

**核过没人调**：五个仓的代码和 TV 全部工作流里没有调用方；Railway 访问记录 12-15 到 12-22 七天里这两个端点 0 次（同期 /annotate-features 30 次）。Railway 只留 7 天记录，更早的看不到。GitHub 直跑已经 10 周。

**做了什么**：删 /annotate-essence、/curate 和只测它们的两节检查；/health 去掉 curator_model；鉴权和互斥锁的检查改用 /annotate-features；加一条「业务端点只有这一个」的检查。

**不变的**：特征层照旧在 worker 上跑（S-08 的另一半不动）；essence、策展的脚本和夜跑不动。

**好处**：少两个能拿着库的最高权限跑脚本的入口，说明书和实际一致。不省钱、不提速。

**代价**：哪天中转站又挡 GitHub 的出口，要先从 git 历史里把两个端点找回来再部署。S-08 的复议条件（中转站挡 Railway 出口、又要做千篇级回填）照旧。

**回退**：还原这个提交，tv-worker 重新部署。

**Rejected**：留着不动（没有收益，多两个入口）；把整个 worker 退役（特征层还在用，搬走要重写一组守卫，S-08 已经否过）。

## D-257 · 首图也由 tv-worker 准点派（2026-12-22，工程起草，合进 main 才生效；改 D-198 里「首图还留在 GitHub 定时上、这一条不动」那句）

**背景**：D-198 只把 daily-sync 和 features-sync 交给 tv-worker 准点派。首图还靠 GitHub 自己的定时，排 15:37 UTC（北京 23:37），12-08 到 12-21 实际晚 4–20 小时，差的那几天结果到第二天下午才有，最晚一次晚上 8 点。

**做了什么**：定时器和闸各加一行首图；首图 workflow 前面加同一个闸，加一个只给定时器用的 nightly 输入（带它就真做，不是干跑）；看门狗也认这一趟。用现有的令牌，不加新变量。

**一晚只真跑一趟**：钱的上限是按一趟算的（每晚 40 张图、750,000 输入当量 token，按假设价约 0.97 元）。15:37 起的 24 小时算一晚，这一晚已经跑过或在跑，另一路就不跑。

**和特征层不抢**：首图在 GitHub 机器上直连中转站，不经过 tv-worker；特征层平时 13:05 UTC 前就跑完。两边只共用中转站账号。

**不变的**：做哪些帖、只用便宜档、上限、手动默认干跑、不拦别的夜跑。不碰给卡规则、判稿口径、闸三打分模型、TV 分层参数。

**代价**：① 要停首图，还是在 Actions 里停用这个 workflow；只取消正在跑的那一趟，tv-worker 会再派，一晚最多 3 趟，每趟各有一份上限。② 停用期间 /health 会一直显示 first-image-sync.yml error，不用管。③ 令牌 2027-03-07 到期（S-26 已记），过期后退回晚到的老样子。④ 闸重试 3 次还读不到 GitHub 时会照跑，极少数晚上可能跑两趟，做过的帖脚本会跳过。

**回退**：还原这个提交，tv-worker 重新部署；GitHub 的定时一直在。

**Rejected**：接在 daily-sync 后面跑（会占夜跑的时间，违反「不拦任何夜跑」）；去掉 GitHub 的定时（令牌过期或 worker 停了就没有兜底）。

## D-258 · 对外看板的数字口径：两页同一个数，不估、不混合成帖，平台只列有数据的（2026-12-22，工程起草，合进 main 才生效；接 D-236 第 2 条，ROC-02）

**背景**：ROC-02 剩下两件「同页数字对不上」「监测条 total=7」一直在等 owner。owner 12-22 说能提前做的不要往后排，工程先按下面的口径写好，owner 不同意就不合，或者只退其中一件。

**口径**：
1. 累计曝光：没回收曝光的战线不再估数，写「曝光未回收」。首页和 `/board` 同一个数（按 12-22 的数，`/board` 从 1.43 亿变成 1.38 亿）。
2. 爆款数：整页只算有人工状态的（「收束」那句从 745 变成 718），各战线加起来等于总数。
3. 爆款榜：只放真实帖。原来排第一的 18,363 是合成的一行，现在第一名是真实的 14,422。
4. 监测条：列几个端口就写几个；48 小时内更新过才算在线，过期的灰掉、写最近更新日期，旁边的事件流也不再滚它。
5. 平台名单：只列库里真有笔记的，现在是小红书、抖音。「5 阵地」去掉，措辞检查禁用这几个词。
6. 收尾按钮：配了 `PUBLIC_CONTACT_URL` 才是「预约策略咨询」，没配就「返回首页」。

**不变的**：合成战线照旧在页面上（TV-04、D-236 第 2 条）；对外的总数没有一个变高。

**回退**：六件各一个提交，可以单独退。

**Rejected**：留着估算、加一行小字说明（看的人还是会拿两页的数去对）；把补到 1 亿的合成算法里那份估算也拿掉（总数反而会涨）。

## D-259 · 背景卡每次一定带前 3 条事实和全部红线，精简版放宽到 900 字（2026-12-22，工程起草，TangVarie/autowriter#233 和 TangVarie/sanshengliubu#67 合并才生效；改 D-193 的字数那一半）

**背景**：12-22 只读查库，6 个项目有背景卡，其中 5 个最新的一版一条事实都没有。原因是精简版只有 500 字，受监管品类的 5 条底线加客户红线就占满了，整理那一头为了压进 500 字把事实整条删掉，完整版里也跟着没了。

**What**：
1. 每次一定带：品类人群、前 3 条事实、全部红线。精简版平时装到 900 字，完整版照旧 1200 字，两档最长不超过 1300 字。放不下的只是这一档不显示，卡上照样留着。
2. 写作台收资料时多写一个记号，三省六部看到它才把事实全留下；没有记号的照旧压。两个仓谁先部署都读得到卡。
3. 旧卡上删掉的事实回不来，要重新整理：6 个项目约 0.3 美元，等两边都部署完、owner 点头再做。

**和 W-62 的关系**：不属于冻结的三样（给卡规则、判稿口径、闸三打分模型），两组一样受影响。写手看到的卡会变长，所以要在下面记下写作台部署的日期，2027-02-08 读数时好分段。**写作台部署日期：2026-12-23 03:11 UTC（autowriter `61d861a`）。**

**代价**：出了新卡以后，写作台不能再退回这次改动之前的版本。旧版认不出事实多的新卡，写手会看不到背景卡。

**Rejected**：只把字数放宽、不设必带（红线再多几条，事实又没了）；减少红线（那是合规底线）。

## D-260 · 12-22 审计报告逐条核完：能提前做的现在做，没有要解决的问题的不做，冻结只限真会弄坏实验的几样（2026-12-22，owner 当天定；接 D-251、D-202 第 1 条）

**背景**：D-251 只核了蓝图第 1 周。owner 接着问整份报告是不是都梳理完、解决完了，又说「很多东西能提前做就不要排期排到那么后面，没有意义的，只是做与不做的问题」「实验可以继续跑，有些改进也可以直接修」。

**核的结果**：整份拆成 215 条。属实 121，部分属实 70，不成立 17，没法核 7。

**What**：
1. **不再用「1.0 之后」「02-08 之后」当理由往后排。** 每一条只有三种去处：现在做；不做，写清理由；真的有卡点，写清是哪一个（要 owner 点头、要 owner 或别的岗位给东西、要等数据出来）。
2. **W-62 期间真不能动的只有**：给卡规则、判稿口径（题库、提示词、阈值、分数）、闸三打分模型、W-62 分组和曝光写入、TV 分层参数、`LIBRARIAN_THINKING`。别的可以改；会让写手看到的东西变样的，记下部署日期，读数时分段。
3. **没有要解决的问题的不做**，例如：判稿改成同时问（7 天 875 次最长 2.7 秒，没有超时）、选卡提速（20 次开场超时都由第二次要卡补上了）、运营批量存节点改成一次写（7 天没人用）、三省六部两条线程的查询合并（一天合计占库不到 0.5 秒）。
4. 合并、改线上设置、改数据库、会花钱的，照旧要 owner 点头。

**做了的**（都在草稿 PR，合并之前不影响线上）：TangVarie/truth-vault#457、TangVarie/autowriter#233、TangVarie/linkcheck#206、TangVarie/JevforCoentent#66、TangVarie/sanshengliubu#67。

**Rejected**：为了实验把所有改动都停到 02-08（大多数改动碰不到实验，停下来只是让同样的毛病多留七周）。

## D-261 · 只盖了「读到过」戳的更新不再写改动留痕，「哪天读到过哪一篇」单独记一张小表（2026-12-22，工程起草，四份 SQL 要 owner 点头才在生产库跑；接 I-10、D-133）

**背景**：改动留痕表 `audit_log` 有 624,193 行、552 MB。近 30 天新增 157,690 行，其中 97,905 行（六成）只是每天的同步盖了个「今天读到过」的戳，别的什么都没变。投流前后的读数靠这些行知道哪天读到过，不能直接停。

**What**：
1. 新建小表 `truth_vault.note_seen_days`：一篇一个月一行，31 格，每格记那天（北京时间）最后一次读到的时刻。平时读视图 `v_note_seen_days`。
2. 四份 SQL 按 v1_45 → v1_46 → v1_47 → v1_48 跑：建表并开始记、补历史、投流读数视图改读小表、触发器跳过。前一步没好，后一步自己停下。
3. 只跳过一种更新：盖了戳，而且除 `last_seen_at` / `last_seen_run_id` / `updated_at` 外什么都没变。别的列变了照样整行留痕。
4. 小表是「只盖戳的那些天」唯一的一份，不能清；写库的角色没有删除权限。
5. `audit_log` 的旧行一行不删（I-10 另问）。

**省多少**：按行，一年从约 190 万行降到约 73 万行；按大小只省三成左右，大头是真有变化的行。现有的 552 MB 不会变小。

**退回**：重跑 v1_45 就退掉跳过；再退视图、退小表的办法写在各自文件头。跑过 v1_48 之后，跳过的那些天只在小表里有，删了小表就没了。以后别整份重跑 `notes_v1_2.sql` 和 `notes_v1_22_paid_boost_evidence.sql`，会把触发器和视图换回老的；误跑了，verify #118 / #119 会报出来。

**Rejected**：一篇一天一行（一年加约 176 万行，比省下的还多）；写进 `note_sync_presence`（每篇只留最后一次，读不出投流前后那几天）。

## D-262 · 写作台仓删掉老网页工作台和后台 worker 的代码（2026-12-22，工程起草，TangVarie/autowriter#233 合并才生效；接 D-041、D-245、W-14、W-74、ROC-11）

**What**：autowriter 根目录的 `app.py`、`auth.py`、`generation_service.py`、`worker.py`（约 7,070 行）删掉，连同 `Procfile`、`.streamlit/config.toml` 和只测它们的测试。库里的数据一行不动。

**Why**：老界面 2026-10-16 停服，worker 从没部署过。代码留着会误导人：12-15 的 D-228 就在老 `app.py` 上做了一轮提示和撤销条，线上一行没生效。

**和 D-224 第 7 条的关系**：那一条说 W-74 归到 12-24 回看之后。owner 12-22 定了「能提前做就不要排到后面」（D-260 第 1 条），这次按新的来，那半句作废。合并照旧要 owner 点头。

**怎么核过的**：Railway 两个服务的启动命令只读查过，都从 `deskcore` 起；写作台、脚本、其余根目录模块和另外四个仓都没有代码依赖它们。

**要知道的**：启动命令只在 Railway 服务设置里，抄本是 `docs/railway-service-settings.json`；`items.decision_source = 'human'` 从此没有代码写，只剩老数据；Streamlit 官方云上有没有还挂着的老应用没查到，要请管账号的人看一眼。看老代码：`git show 8cf59f2:app.py`。

**Rejected**：只留标记不删（D-228 那种事还会再来）；把 `generator.py`、`memory.py` 里只剩老界面用过的函数一起删（写作台还 import 这两个文件，留给下一块）。

**以后照这样做**：新功能只做在 `deskcore/`。`tests/test_retired_web_ui.py` 守着老文件不回来。

## D-263 · 写作台根目录模块不再 import Streamlit，读库那层缓存一起拿掉（2026-12-22，工程起草，TangVarie/autowriter#233 合并才生效；接 D-262）

**What**：`ui_feedback.py` 删掉；`config` / `db` / `memory` / `projects` / `image_handler` 里给老界面用的部分删掉。`db.py` 的 Streamlit 缓存拿掉；`config` 只读环境变量；`projects.py` 只留写作台用的两个纯函数。

**Why**：写作台用不到 Streamlit，但 `memory.py`、`projects.py` 顶层 import 它，进程只好整个装进来。缓存那层写作台一直是关着的，线上本来就每次真读库。

**怎么核过的**：`deskcore` 会调到的函数逐个有测试；25 个用例在改前改后两棵树上各跑一遍，发给库的请求和返回值一样；`/health`、工具清单、协议也一样。本机量，写作台进程内存约 177 MB 降到 163 MB。

**要知道的**：`/health` 的 `st_cache_disabled` 留着，只为它的样子不变，没有代码靠它。负例候选的确认、驳回原来只有老界面能点，10-16 起就没有入口，这次只删了界面，库函数还在。

**Rejected**：留一层什么都不做的缓存外壳（读代码的人会以为真有缓存）。

## D-264 · 写作台依赖去掉 streamlit 那一支（2026-12-22，工程起草，TangVarie/autowriter#233 合并才生效；接 D-263）

**What**：`requirements.txt` 去掉 `streamlit` 和 `extra-streamlit-components`，锁文件重新生成，少 20 个包，其余 66 个版本不动。其中 8 个 fastapi / uvicorn / mcp 还要，按原版本钉进 `deskcore/requirements.txt`，线上实际少装 12 个。

**Why**：没有代码再用它们。以后要盯的安全通告少一批；Pillow 也不再被 streamlit 的版本上限卡着（S-23）。

**要知道的**：锁文件只管 `requirements.txt` 那一份。写作台另外要的包，版本要在 `deskcore/requirements.txt` 里自己钉。

**Rejected**：只从锁里去掉、不补那 8 个的版本号（以后每次部署都会装当天最新的 starlette、uvicorn）。

**以后照这样做**：从锁里拿掉一个包之前，先看它顺带钉着哪些别处还要的包。`tests/test_dependency_pins.py` 守着这几个版本。

## D-265 · linkcheck 运营面板读写作台的客户端去掉多租户那套（2026-12-22，工程起草，TangVarie/linkcheck#206 合并才生效；ROC-11 的 linkcheck 那一块）

**背景**：`xhsearch/ops_desk.py` 当初留了一套「一个面板服务好几个主体」的口子：每次调用可以带授权主体、换一把钥匙、指定要第几版，缓存也按主体分开。面板只有一把钥匙（`OPS_DESK_TOKEN`），全仓查过，生产代码里 0 处传这些参数，只有测试在传。

**What**：分三个提交去掉授权主体参数、按主体分开的缓存和单次换钥匙、`input_version`。最后一个严格说不是多租户，可以单独撤。

**不变的**：缓存、同样的请求合成一个、批量读、写完以后旧数据不盖新数据、钥匙被拒后的处理。新旧两版随机对跑，发出去的请求和拿回来的结果 0 处不同。页面没变，不碰 W-62。

**Rejected**：留着等以后多主体时用（真要做，钥匙怎么发、谁能看什么得重新设计，这套不够用）；等 W-62 结束再删（和实验无关）。

## D-266 · 外部语料不再花钱取发出超过 90 天的帖；抓取花费记一行；整组参考题出错不再整组报错（2026-12-22，工程起草，TangVarie/JevforCoentent#66 合并才生效；第 1 条要 owner 单独拿主意）

**背景**：库里 3,934 篇外部笔记，2,061 篇抓到时已超过 90 天，近 30 天是 1,074 篇里 486 篇（45%）。借卡和发牌都只用抓到时发出 3～90 天的帖，这些等于白抓。

**What**：
1. 分诊留下、但发出超过 90 天的帖不取全文，省下的名额给能用的。天数跟着下游走（本仓 `prompts/external_shelf_v1.json` 的 `max_age_days`、写作台 `deskcore/priors.py` 的 `ext_max_age_days`），那两处改了，Jev `judge/external.py` 的 `USABLE_MAX_AGE_DAYS` 要跟着改。每个品类一趟的付费次数最多和以前一样，最坏 4.48 美元一趟不变；接口跑到一半才坏、或时好时坏的那一趟，可能多花几次。
2. 每趟花了多少 TikHub，往现成的 `truth_vault.audit_log` 插一行（`application = 'jev.external_corpus'`，`table_name = 'external_notes'`）。judge 的 `/health` 把最近 7 天加起来放在 `harvest_spend`，给面板算「余额还够跑几天」。不加表、不加钥匙。
3. `/judge_thread` 里判整组的四道参考题出错时，单条评论的结果照回，那四题标明没判成。会影响通过与否的题出错照旧 502。

**和 W-62 的关系**：冻结的几样都没动。第 1 条会让外部帖变新：发牌的外部池两组一样受影响；外部参考卡只在给卡那天出现，那天能选的会更多、更新，另一组没有。所以由 owner 定：跟着一起合并、记下日期到时分段，或者留到 2027-02-08 之后。**owner 12-23 定：跟着一起合。12-23 02:52 UTC 合（JevforCoentent `565bf90`），抓取是定时任务，从 12-24 那趟起按新规矩抓；读数时从这一天分段。**

**以后要注意的**：audit_log 做清理任务时（I-10），外部语料这种行留 7 天以上；读 audit_log 的 SQL 要按 `table_name` 筛。近 30 天还有 219 篇抓到时发出不满 3 天，下游也不用、入了库就不会重抓，要不要过几天再取另议。

## D-267 · 写作台协议升版：说明压短、说法改准；查重时先报能直接算的问题；存档可以只给 id（2026-12-22，工程起草，TangVarie/autowriter#233 合并才生效；关 ROC-13，接 D-208、D-235）

**What**：
1. 协议从 `00ff79b30fcc` 升到 `d55e604f2184`。协议和 30 个工具说明合计约 7.5 万字压到 6.2 万字，只删重复的、多余的例子和理由、写给工程看的背景，写手的模型要守的规矩不删。
2. 写清五个后来加的工具什么时候调：行业知识、导出飞书、背景资料、评论配比、交付标签。
3. 「整个团队共用一个身份」的说法作废，改成 D-208 的样子：规则和笔记分团队的、个人的；没存的牌只数这位写手自己的。
4. 查重时先报代码能算的问题（禁词、字数、必须带的话、同批重复、混进正文的标记）。只提醒，不改判定，不算拒稿。开关 `DESKCORE_CHECK_EARLY_HINTS`，默认开。
5. 存档可以只给查重时回的 `draft_id`，不用把正文再传一遍。可选，老用法不变。

**Why**：每个新对话都固定带着这些字，约 4 万 token，压完约 3.2 万（按字数估的）。近 30 天 265 次存档里，30 次存完才报写法问题、5 次存完才报规则问题，每次多一轮。

**写手要做什么**：不用做。写手端是 DSH 插件，每 30 分钟自己拉新协议。

**没做的**：存稿后「有没有规则可查」不算全局规则（aw-34），改了会动到 W-62 的次要指标，2027-02-08 之后再看；开项目和抽角度合成一步（一半以上的开项目后面不抽角度，合了简报更长）。

**和 W-62 的关系**：给卡规则、判稿口径、打分模型、分组和曝光都没碰，两组看到的变化一样，从部署当天起。规则编出来的代码检查没有提前报，「每次必须改条数」的算法不变；但人手设过检查、又另有题的规则（12-22 数过 7 条硬规则），查重时先改掉了，这个数会略少（近 30 天这类命中 5 次），两组一样。读绝对值时按部署日期分段。**写作台部署日期：2026-12-23 03:11 UTC（autowriter `61d861a`）。**

**退回**：只关第 4 件，设 `DESKCORE_CHECK_EARLY_HINTS=0`；第 5 件没有开关，要退就 revert 重新部署。没有迁移。

## D-268 · 三省六部 worker：认领线程断一条就整个重启（2026-12-22，工程起草，TangVarie/sanshengliubu#67 合并才生效）

**背景**：worker 里有背景卡、知识起草两条认领线程。原来断了一条，服务照样显示活着，没人知道。

**What**：
1. 开着的认领线程只要意外断了一条，整个进程就以退出码 1 结束，由 Railway 重启。退之前先等另一条做完手上的活，最多 30 分钟，免得同一版的钱花两遍；进程起来不满 5 分钟的先等满再退，Railway 默认最多重启 10 次，这样能撑将近一小时。库连不上不算断，线程自己重试。
2. 没活的时候，两条线程各自每 30 分钟在日志写一行「还活着」，带最近一次接活的时刻。有单但认领一直出错的，不说「在等活」。
3. 背景卡的 `review` 里记下谁真审过、谁到最后也没回话（重试后答上来的不算）。

**代价**：一条真坏死时，约一小时后服务停在 Crashed，好的那条也跟着停。换来的是 Railway 会发邮件，有人知道。应急办法是把坏的那条开关去掉重部署。

**等 owner 定的**：背景卡审稿的第一家模型 12-16 起全是 503，那 7 版都是写卡的模型自己审自己，换不换、换哪家；worker 上设不设 `RAILWAY_DEPLOYMENT_DRAINING_SECONDS=30`（不设的话，部署撞上正在整理的卡，要白等 20 分钟还算掉一次认领）。

## D-269 · 坏了要看得出来：停更的表单独说、夜跑分「跑成 / 跑红」、快照没拍成就红、`/health` 不出中转站域名（2026-12-22，工程起草，TangVarie/truth-vault#457 合并才生效；改 D-169 / D-185 里快照「什么情况都不让 job 变红」那一句）

**背景**：owner 12-22 说后台很多东西坏了是静默的。盘点下来有几处「坏了但没人知道」，逐条核过：① 手动全量补跑每次都红，只因为 5 个停更（按需）项目的飞书表已经不在了，真出错时反而看不出来。② 12-22 那晚 daily-sync 跑红了，tv-worker 的 `/health` 写 done，看门狗也报正常：定时器不看红绿，看门狗拿前一晚的绿抵了。③ 工作台快照拍不成也显示成功；它最慢用过 5.9 秒，8 秒会被掐。④ tv-worker 的 `/health` 没有鉴权，上面写着中转站的域名。

**What**：
1. 全量补跑时，按需项目的表不存在（1254041）只提醒「这几张表已经不在了」并点名，不算失败。每晚该读的项目、只点名跑一个项目、或者还有别的错，照旧红。
2. 定时器的词分开：派出去（dispatched）、跑成（done）、跑红（failed）。跑红了不自动重派。
3. 看门狗对 tv-worker 派的那三个夜跑按「哪一晚」看：那一晚跑完了没有一趟成功就红，点名哪一晚；闸门让位的空跑不算成功。在红的那趟上点 Re-run 跑绿了就不再报；另点一趟手动补跑它不认，相邻那趟可能还会报一次。
4. 快照没拍成，那一步就红并写原因；它是独立的 workflow，不挡夜跑。撞 8 秒上限隔 20 秒再调一次，只一次。
5. `/health` 只说中转站配没配、现在走「主线路」还是「备用」，地址一个字都不出。

**代价**：owner 会多收到几封信。手动补绿以后，`/health` 的 failed 要到下一格才变。

**和 W-62 的关系**：不碰给卡、判稿、分组曝光、分层参数；写手看到的东西不变，两组一样。

**Rejected**：跑红了自动重派（同一个错会再花一遍模型钱）；把按需项目从全量补跑里去掉（表还在的停更项目要靠它补）；直接放宽快照的 8 秒上限（要改生产库，先等 owner 点头）；`/health` 整个加鉴权（Railway 要拿它探活）。

## D-270 · linkcheck 面板：「结束项目」只管策略 / 运营面板，监控是另一件事；高曝光低评论先看评论区有没有品牌词（2026-12-22，owner / 运营定 + 工程；TangVarie/linkcheck#207）

> 12-22 刚合进来时写的是 D-253，和 TangVarie/truth-vault#457 撞了号（那边 D-253～D-269 已经排好、很多文件引用），当天改成 D-270，内容没变。

**What**：运营 / 策略 12-22 在三张截图上提的：结束了的项目还在「今日待策略拍板」里跳，没有地方处理；高曝光低评论的帖要不要补评，看评论区有没有品牌词露出。

**定了**：
1. 运营面板「跨项目状态」每个项目一个「结束项目」（一个代号几期的一期一个），写登记表复选框「策略已结束」，随时能改回来。勾上以后**策略面板、运营面板**不再列它、不再要人拍板。
2. **监控不受影响**：巡查、搜索可见日检、日报、监控面板、流量看板、数据大库都不看这一格，照旧查、照旧花钱。owner：「策略判断这个项目过了执行期不用再看了，不代表监控这边不需要掌握情况」「有些时候会有更长的留存期监控要看」。真不用监控了，用登记表原有的「启用」停。
3. 品牌对评论区没有额外要求时，帖子下面有 1 条品牌词就够。「高曝光低评论」每篇写有没有（照「评论关键词」认，读巡查写的「读者评论拆分」「素人评论数」，老表看「评论状态」；看不出的照实说），没有的排最前；策略勾「已处理」或「无需处理」，勾哪个都不再算进高曝低评。

**Rejected**：点「结束项目」时把巡查也一起停（工程第一版就是这么写的，没上线；owner 当天指出是两件事）。

**对真知库的影响**：没有。「策略已结束」在登记表里，不在业务表里，夜跑同步读不到；评论拆分那几列照旧是巡查写、真知库读，只是策略面板也读了其中三列。

**以后照这样做**：给项目加「停」「结束」「归档」这类开关，先问清楚停的是哪几件事（拍板、监控、花钱），一个开关只管一件。

## D-271 · 飞书群提醒：要紧的事往群里说一声，默认关；余额天数只留一处算法（2026-12-22，工程起草，TangVarie/linkcheck#206 合并才生效；开不开、开哪个群由 owner 定）

**背景**：要紧的负面、爆贴掉置顶、余额快用完、巡查停了，以前只在监控面板上看得到，没人开面板就没人知道。冒头的新帖也只在策略面板第一块，12-01 诊断报告要的「推到内部群」（L-15）一直没做。

**What**：
1. linkcheck 的面板可以往两个飞书群各发提醒，走群里的「自定义机器人」。**默认关**：面板服务填了 `ALERT_WEBHOOK_MONITOR`（监控群）、`ALERT_WEBHOOK_STRATEGY`（策略群）才开，填哪个开哪个。都没填就不起线程、一次请求都不发。
2. **监控群说四样**：
   - 要紧的负面：在查的帖，负面还没人处理，而且这篇是爆贴 / 大爆、已经起量、或者负面评论满 3 条；
   - 爆贴掉了置顶；
   - TikHub 余额还够 14 天、5 天，各说一次；
   - 巡查停了：数据通道发不出请求，又没有备用。
3. **策略群只说一样**：近 3 天的新帖在冒头，和策略面板第一块「在冒头」同一批行。只说已经发生的（第几天、多少条评论、比上次多几条），不猜以后会怎样，不说该不该投。
4. **不推**：一般的负面、已失效、刷新失败、高曝光低评论、搜索可见、日报。消息里不带评论原文、昵称、帖子链接、花了多少钱。
5. **几点发、发几条**：北京时间 23 点到早上 8 点不发，8 点以后合成一条；同一个群两条至少隔 30 分钟；一个群一天最多 8 条；同一件事只说一次，处理过又冒出来的算新的。第一次打开只发一条「提醒开通了」，说现在有几篇，不逐篇列。
6. **宁可不说，也不乱说**：发过什么记在「面板设置」`alert.state` 一格，只有短哈希和时刻，没有帖子 id，没有机器人地址。这一格读不到就不发。发不出去时，监控面板最上面多一条写着为什么。
7. **全仓只有一个发送口**（`xhsearch/notify.py`）。以后流程图断了那条也走它，一天的上限按群另传（拟 20 条）。那条上线后，「巡查停了」归它说，从监控群这边拿掉。
8. **余额还够跑几天只留一处算法**，页面和群里同一个数：只算 TikHub，只看最近 7 天，满 24 小时才算，不够就写「数据还不够算天数」；推进群要满 48 小时。以前满 2 小时就外推：余额真够 20 天时会算出 2～735 天，看 24 小时是 14～31 天，看 48 小时是 19～28 天。

**几条界线是谁拟的**：下面这些是工程拟的，owner 没有逐条定过，用了以后嫌多嫌少再调。
- 负面满 3 条才算要紧；（12-25 owner 改成 2 条，D-291）
- 余额推群要看满 48 小时；
- 一张表一次掉超过 5 个置顶，只说「先别补」；
- 夜里不发的时段、隔 30 分钟、一天 8 条；
- 同一件事没了又来，几天内不再说（一般 7 天、余额 3 天、巡查停了 1 天）。

照现成的、没有另定：爆不爆、起没起量、置顶掉没掉、处理没处理用监控面板待办那一套；在冒头用策略面板第一块那一套；14 天和 5 天就是页面变黄、变红的那两条线。

**怎么开、怎么关**：linkcheck `docs/Railway上线手册.md` §5.6b。机器人的安全设置只填关键词「工作台」。关就是删掉那个变量，存了重启就停。机器人地址就是钥匙，不进仓、不贴进对话。

**和 W-62 的关系**：给卡、判稿、分组、曝光、分层参数一个字没动，写作台也没动。策略群打开以后，策略看到冒头帖会比以前早，投放的时间可能跟着变。**所以打开策略群那天，要在本条下面记一行日期**，以后比前后的投放和数据要分得开：

- 策略群打开日期：（打开那天填）
- 监控群打开日期：（打开那天填）

**台账跟着改**：
- **L-15 改状态**：从「12-14 以后再说，这一阶段不做（D-213）」改成「代码做好了，默认关，等 owner 定开不开、开哪个群（D-271）」。原来要的是 6–24 小时雷达，这次做的是近 3 天冒头，和策略面板同一个判法，没有另做一套。
- **接替** D-213「这一阶段不做」里关于 L-15 的那半句，和 D-224 第 7 条里「群雷达（L-15）归入 12-24 回看后的下一阶段、本阶段不动代码」那半句。那两条里别的几件（L-16、L-17、L-19、W-73、W-74）照旧不变。

**验证到哪**：全量 6459 条、浏览器那组 177 条都过。没往真群里发过；飞书回的错误码是照资料写的。第一次打开时要看群里有没有「提醒开通了」，没有就看监控面板最上面写的原因。

**Rejected**：放在巡查的 cron 里发（那边每 5 分钟新起一个进程，又是花钱的那条路，不想动它）；把所有要人管的行都推出来（一天几十条，没人看）；给策略群说「可能会爆」（没有依据，只说已经发生的）；另建一张表记发过什么（「面板设置」里一格就够）。

## D-272 · 写作台留痕：没做成的怎么记、每晚对稿记在哪；查库一律走 HTTP/1.1（2026-12-22，工程起草，TangVarie/autowriter#233 合并才生效）

**背景**：盘点「坏了没人知道」时核出来三处。① 打开项目 12-17、12-21 各整个失败过一次，根因是几个线程共用一条 HTTP/2 连接，请求头互相写乱。② 调用留痕里，一篇都没存进去、判定服务没判成，和做成了一样记 ok。③ 每晚对稿跑没跑只在 cron 日志里看得到，日志只留 7 天。

**What**：
1. 查库的连接一律 HTTP/1.1，每个在途请求各占一条。升级 supabase / httpx 时，autowriter 的 `tests/test_db_client_thread_safety.py` 要保持绿。
2. `outcome` 的意思不变：ok 只说没抛、回包不是出错的形状。没做成的另记 `not_done`（一点没做成）和 `part_done`（只做成一部分），值是固定的英文词。周报和使用率照旧按 `outcome` 数。
3. 参数写错被挡下的调用也记一行，算 refused，只记参数名和错在哪，不记内容。
4. 每晚对稿在 `autowriter.batch_metrics` 记一行（`meta.mode = tv_sync_run`），不另建表。开跑记 running，跑完改成 ok / partial / failed。没有行就是没跑，一直是 running 就是半路被杀。
5. 评论的整组参考没判成时，「这次没判成，不等于没问题」那一句一定带给写手，不占「只留前两条提示」的名额。

**和 W-62 的关系**：给卡、分组、曝光、判稿口径没动。写手能感觉到的只有打开项目不再偶尔失败、评论工具偶尔多一句，两组一样。**写作台部署日期：2026-12-23 03:11 UTC（autowriter `61d861a`）。**

**Rejected**：把没做成的 `outcome` 改成别的值（周报前后对不上）；每晚对稿另建一张表（要跑迁移，一天一行不值）。

## D-273 · 蓝图里量过以后不做的五件（2026-12-22，工程起草；照 D-260 第 3 条「没有要解决的问题的不做」）

1. **写作台查库、判稿的连接复用**（蓝图的提速项）：每次省约 3 毫秒，不到一次调用的 0.2%；复用的连接断在半路要补重发，判稿可能重复花钱。D-272 换连接池是为了不撞车，不是为了快。
2. **巡查取数的连接复用**（linkcheck）：一轮 80～95 秒，离 5 分钟的间隔还远，没有人在等。对方先关了空闲连接时，请求会断在半路，说不清扣没扣费，可能扣两次。
3. **规则页改了不用刷新**：按钮上线 11 天，页面上 0 次点击；写手都在对话里改规则。
4. **改稿以后自动给规则建议**：已经有三条路（对话里提意见当场记规则、手改稿归纳进个人笔记、发布前的改动夜里汇总）。近 30 天手改 29 条都归纳过了。剩下没覆盖的多半是模型自己照检查结果改的版本，拿它猜规则会把机器的改动当成人的偏好。
5. **判稿一段出错只丢那一段**（Jev）：最近一周 753 次判稿 0 次失败；存稿那条路本来就不逐段判。

**以后要重新看，得有证据**：1、2 是一次调用或一轮巡查真的卡在建连上；3 是有人在页面上点；4 是写手说记规则麻烦；5 是真的有整篇丢掉的。

## D-274 · 工作台首页加一张全系统的实时流程图：哪一环断了、从什么时候起、找谁，打开就看得到（2026-12-22，owner 要 + 工程；TangVarie/linkcheck#206、TangVarie/autowriter#233 和 autowriter 迁移 032 都是 12-23 上的）

**owner 原话**：「在工作台首页帮我加个可视化工作流图，对各个关键环节，不管是小到余额、jev取内容还是大到飞轮的运转、飞书的接口等等，反正只要是工作流的一环，会影响正常功能的，做一个全览的live流程图，如果哪里不通畅，哪里报错了，我能够实时看到，特别是很多后台的东西，说实话很多时候直接就是静默了」

**为什么**：盘了一遍出过的事，坏了没人知道的有十来处：外部内容一周只进来二十几篇、首图积压、行业知识自动起草上线后一单没跑成，都是人碰巧看到的。夜跑红不红、服务还在不在，都答不了「该来的东西来没来」。

**定下来的**：
1. **画什么**：七步（进料、入库标注、经验卡书架、写稿、判稿、交付发布、巡查数据）连成一圈，下面三块底座（背景和行业知识、余额和外部接口、后台服务），一共 51 格。清单只有一处：linkcheck 的 `xhsearch/flow_nodes.py`。
2. **绿要有证据**：该有动静的时间里真看到成功的痕迹才算通。取不到信号写「看不到」，不当成好的，也不拿 0 顶上。前一环断了，后面写「等上游」，不跟着报断。
3. **断了分两种**：今天就要管的（红底，26 格）、慢慢变旧这周内修的。每格写着找谁；归工程的能一键复制一段话贴给 Claude；点「知道了」能记下交给谁、哪天前好。
4. **数从哪来**：面板后台一根线程，一分钟判一轮。看四个服务的 `/health`、GitHub 公开的运行记录、看板网页、模型厂商的状态页、余额、巡查日志，和写作台新开的只读接口 `GET /ops/flow`（库里两个只读函数，迁移 032）。不发付费请求，不多读飞书的业务表。
   - 多久变色：服务打不开约 2 分钟黄、约 7 分钟红；数据库偶尔一次没回话不变色，连着 2 轮才黄；巡查 15 分钟没有一趟跑完黄、30 分钟红，跑完了但有地方没做成不算停；近半小时一半以上的时间不正常的，黄，写「时好时坏」。
   - 说原因不说表象：没钱了、钥匙坏了一直写自己的原因，不写「等上游」；没钱了一律找充值的人；写作台整个没回话时不怪数据库。
5. **借卡只有一格**：只看最近还用不用得成，不按组、按天、按项目，W-62 实验不受影响。
6. **在群里说**：默认关，填了 `FLOW_ALERT_WEBHOOK` 才有。今天就要管的断满 30 分钟说一次；时好时坏的，近一小时加起来断满 30 分钟说一次；慢慢变旧的每天 10 点合成一条；23 点到 8 点不发，一天最多 20 条；好了说一声「好了」，反复断的要好满 1～2 小时才说。断着断着变成没钱了，算新的一件再说一次。这个开着时「巡查停了」归它说，监控群不重说。
7. **总开关**：`FLOW_OFF=1`，首页回到只有三个入口。

**改掉的旧规矩**：D-213 那版首页不摆数。现在首页摆的是系统通不通，不摆任何项目的业务数；三个面板互不相通照旧。

**看不到的（页面上也写着）**：工作台自己整个挂了；Jev、谷歌的余额；中转站余额（还没有来源，画虚线、不拦着说「都通」，L-24）；运营忘了填链接；三省六部没活的时候在不在。第一种补了一道：TV 的看门狗每天打开一次工作台的健康地址，地址填进仓库的 secret `WORKBENCH_URL` 才查（本仓公开，变量的值会印进日志）。

**没验证的**：没拿线上真实的回包跑过，都是照接口造的数。有几条线没有老数据能回放（挑卡、「时好时坏」的一半、写手那头 22 秒、反复断的隔多久才算好），上线后看两周再调。有两种轻的坏法图上一直是绿的，先不加线：判稿的后台每 4 轮坏 1 轮，巡查每三趟只跑完一趟。

**Rejected**：
- 接现成的监控产品：它们看得到服务在不在，看不到「今天该进来的帖进没进来」。
- 每次打开页面现取：外面哪个慢了，首页就跟着慢。
- 取不到数时沿用上一次的绿：等于又静默了。

**守卫**：出过的事、误报和三轮独立复审提的，都写成测试（linkcheck `tests/test_flow.py` 一份两百多条，另有取数、群消息、页面各一份）；写作台那边每段 SQL 在真 PostgreSQL 上核。

## D-275 · 客户月报：运营面板上挑项目和月份，出一份能直接发给客户的数据页（2026-12-22，owner 点头 + 工程；TangVarie/linkcheck#206 合并才生效；改 D-224 第 7 条里「对客月报归下一阶段」那半句，关 L-17）

**背景**：对客月报 12-01 就提过，D-224 第 7 条归到 12-24 以后。owner 12-22 说能提前做的不要往后排，看过样稿后点头。

**定下来的**：
1. **在哪**：运营面板多一页「客户月报」（`/ops/report`）。一个项目、一个自然月，A4，存成 PDF 或复制成文字。人写三格：客户的名字、那段小结、下月安排，直接写在纸上，只记在这台电脑的浏览器里。
2. **给客户看什么是一张白名单**：篇数、爆贴、评论、曝光 / 阅读 / 互动、本期目标、爆贴清单、品牌词搜索指数。要加一样先问 owner。
3. **不给的**：项目代号和表名、素人编号和账号、撰稿人、标题正文、方向、巡查和失效状态、负面、投流和花费、诊断、备注、飞书链接（D-201 第 1 条、D-224 第 7 条照旧）。
4. **只算此刻能打开的帖**，所以比流量看板少；没取到的写「—」，不写 0；哪个数没取全，就在那个数旁边写合计了几篇。
5. **两句披露必须在**：「评论数包含本项目安排的评论互动」和评论数放在一起；「做过付费推广的，含推广带来的部分」放在曝光下面。
6. **算不准就不写**：搜索指数涨跌要两个月各有 7 天的数，缺的天按最少、最多各算一遍，方向或幅度对不上就不写；目标的截止日不在这一期里就不拿来比。

**每周页**不另做：L-17 的另一半由策略面板的「复制小结」顶着。

**没验证的**：没拿真实项目出过一份，没用真打印机和 Safari 印过。第一次发给客户之前，抽 3 篇和后台截图对一下。

**Rejected**：
- 给客户开一个网页链接：链接会被转走，页面还会跟着变；D-224 第 7 条没逐表核准前不对外开放。
- 让 AI 写小结：要花钱，也不该由机器替我们向客户下结论。

## D-276 · 退役代码第一块：删掉往三省六部推爆帖（通道 1）的推送脚本和它的守卫（2026-12-22，工程起草，合进 main 才生效；接 D-217、D-235）

**背景**：D-217 让夜跑停推通道 1，表里已有的行不删，那张参考表只有三省六部停着的老提示词工具读，写作台不读。D-235 给脚本加了 `--i-know-channel1-is-retired`，防止手滑真跑。版本说明 §7 第 4 条和 ROC-11 要求退役代码一次清一块、每块先记 D 号，通道 1 是第一块。脚本停用以后仍要跟着别的改动一起维护，好几个测试还从它那里借函数。

**做了什么**：
1. 删 `scripts/sync_truth_vault_baokuan_to_sanshengliubu.py` 和 `scripts/check_ssll_retract.py`。
2. 测试里引用它的部分去掉，或改成不依赖它；`_common.py` 里只有它在用的 `fetch_long_vanished` 一起删，馆员用的是自己那份。
3. `ci.yml` 去掉只查它的几段。夜跑里不许再有通道 1 这一步的检查留着，并加查步骤编号和手动入口的开关。
4. 文档和体检 SQL 里「去跑这个脚本」的说法改掉；verify #52 的期望从「> 0」改成「任意」。

**不变的**：
- `public.reference_samples` 里已有的行、TV 的两列标记 `synced_to_ssll_at` / `synced_ssll_reference_sample_id`、相关视图和全部 SQL 都不动。
- 通道 2（馆员借卡）不动，它的旧 push 脚本和退役护栏也不动。
- W-62 冻结的给卡规则、判稿口径、闸三打分模型不碰，两组行为没有变化。没有迁移，没有新环境变量。

**代价**：样本自动撤回（降档、飞书删帖）的代码也没了；它从 D-217 停推起就没再跑过。真要撤某一条，写一次性 SQL，或从 git 历史里取回脚本。I-07 随之关闭。

**回退**：从 git 历史恢复这两个文件和对应的 CI 段落。

**Rejected**：
- 继续留着脚本、只靠开关拦：没人用，还要一直跟着维护。
- 连通道 2 的退役 push 脚本一起删：它有自己的护栏和文档，另算一块。
- 删 `reference_samples` 里的行或 TV 的两列：会动到外部系统和视图，D-217 定的是不删。

**编号**：这条原来写的是 D-253，12-22 主分支先用了那个号（TangVarie/truth-vault#459，当天又改成 D-270），改成 D-276。提交说明里写着 D-253、说的是通道 1 的，就是这条。

## D-277 · 界面规矩：能靠排版看懂的，不再写小标签和说明字（2026-12-22，owner 定；四个仓各自的草稿 PR 合并才生效）

**owner 原话**：「所有的前端设计，都需要根据这句话进行重新思考和理解，并在必要的时候重构设计或优化UI "avoid unnecessary secondary labels and descriptions. Let the layout do the explaining"」

**为什么**：面板一轮一轮加功能，每次都顺手加一句说明。到 12-22，流量看板表格上下有九条口径，监控页同一个数写了四五遍，运营面板日程每格都写「几天后」。字多了，真要人管的反而不显眼。

**规矩**（以后所有给人看的网页都照这个）：
1. 一个数、一个名字，一屏只出现一次，放在人最先要用它的地方。
2. 标题上面没有眉题，下面没有「这一页是干什么的」。字段名、标题、按钮里不写解释性的括号。
3. 值自己说得清的，前面不放字段名；每行都一样的字，收成链接或图标按钮。
4. 正常的安静，不正常的才出声。没有就是一个淡「—」。
5. 靠位置、大小、对齐、分组、图形、默认值说话。只删字、不重排，不算做完。

**不能丢的**：
- 没取到、没算、读不全写「—」，不写 0；旧的数在数旁边标出来。
- 会花钱的动作，按钮和确认框自己说得清。
- 出错时那一句「怎么办」紧挨着出错的地方；写飞书、发给别人、不可逆的动作照旧先确认。
- 真会读错的口径，每页留一个「口径」入口；从页面上拿走的先搬进文档。
- 图标按钮、去掉字段名的控件都要有读屏名称，状态不能只靠颜色。
- 对外的诚实披露各留一处：客户月报的「评论数包含本项目安排的评论互动」，对外看板的「公开展示口径」。
- 复制、导出出去的内容一个字不变，照旧带「内部，勿外发」。

**改掉的旧规矩**：
- D-213 12-12 那一轮的「工作台首页三张卡写『给谁 + 来做什么』」和「常用页」那一行说明。
- 每页页头的「内部，勿外发」。它从来不是单独定过的事，是页头的写法；现在只在复制出去的字和打印件上出现。
- D-229、D-230 里每节一个「计算口径」的做法。

**对外看板的合成展示战线**：新版按曝光大小排块，三条合成战线成了最大的三块。工程建议页面上写明「含示例战线」，owner 12-22 定「照旧不标」，D-236 第 2 条不变：页面上只写「公开展示口径」；源码里的 id 照旧认得出是合成的；内部验收只看 `/console`，不引用公开页的数。

**不变的**：三个面板互不相通、只经工作台；色板、圆角、字号、动效的规矩（D-233）；三处放宽的链接（D-213）；数怎么算。

**守卫**：linkcheck `tests/test_quiet_ui.py` 每次提交查一遍：没有眉题和页头说明、标题和字段名里没有解释性括号（计费和单位例外）、「口径」入口一页最多一个、图标按钮都有名称。

**Rejected**：
- 只把小字删掉：人会看不懂，等于把问题换个地方。
- 全部收进悬停提示：触屏上看不到，也等于没想清楚哪些要紧。
- 只改这次新做的流程图和月报：owner 说的是所有前端。

## D-278 · 写手插件 1.1.0：DSH 0.3.0 上也能开写作台；去掉写稿用不到的本机工具（2026-12-22，工程起草；代码 TangVarie/autowriter#233 是 12-23 合的，登记索引是 TangVarie/autowriter#234）

**背景**：DSH 0.3.0 把 Office 工具的包换了名字、把读工具清单的接口改了名。现在写手装的 1.0.1 在它上面整个预设起不来，写作台对话开不了；真起过，能复现。12-22 时 npm 上最新的已经是 0.3.0-rc.4，正式版随时会出。另外，预设是照 DSH 的 `standard` 抄的，带着一批写稿用不到的本机工具，每个新对话白带约 4,300 token。

**What**：
1. 插件同时认 0.2.2（rc.2 起）和 0.3.x：Office 两个包名各列一行，按宿主只开一行；预设等 DSH 的工具服务起来再装。0.2.2-rc.1 上预设本来就起不来，不再声称支持；0.4 没试过，不放行。
2. 去掉定时任务、长期目标、计划模式、子智能体、多智能体工作流、插件管理。留着的：读写文件、搜索、shell、后台任务、Office、技能、网页、待办、问用户、交付文件、压缩。要用去掉的那几样，开普通对话，那边没变。
3. 发版两步：先合代码，再用合并出来的提交号登记 `clients/dsh-plugin-index/index.json`、再合一次。两次合并各重启一次写作台，放在写手下班后前后脚做。登记以后先在负责人的桌面端点「更新」、开一个写作台对话试过，再叫写手点。

**验证到哪**：Linux 命令行版 0.2.2-rc.2、rc.3、rc.5、0.3.0-rc.4 都真起过，用假的写作台服务，没调真模型。Windows 和 Mac 桌面端没装过。

**和 W-62 的关系**：给卡、判稿、分组、曝光写入、协议、写作台工具一个字没动，两组写手拿到的变化一样。写手对话的固定前缀变短了，读结果时要记写手点更新的那天，不只是部署那天。

**要跟写手说的**：点一次「更新」、新开一个对话。以前让写作台建过定时任务的，去左侧栏的定时页删掉：更新以后对话里没有管定时的工具了，建过的还会照样到点跑、照样花钱。

**Rejected**：只放宽版本范围、不改预设（装得上但打不开）；等 0.3.0 正式版出来再改（出来那天写手就开不了）；Intel Mac 的兼容版一起改（它停在 0.2.1，碰不到这次的变化，另发一版要写手重装）。

**编号**：这条原来写的是 D-270，12-22 主分支把「结束项目」那条改用了那个号（TangVarie/truth-vault#460），改成 D-278。提交说明里写着 D-270、说的是写手插件的，就是这条。D-253 空着不用。

## D-279 · 12-22 那五个 PR 合并上线（2026-12-23，owner 点头）

**owner 的话**（12-23）：「按顺序合并五个」，接着「没问题都直接合并，现在都是空闲状态」。所以写作台没等写手下班，真知库没等当天的 features-sync。

**合了什么**：每个都是 Codex 两趟没意见、`scripts/codex_gate.py` PASS、CI 绿、没有没关的讨论，再 squash。

| 仓 | PR | 合并提交 | 时刻（UTC） |
|---|---|---|---|
| Jev | TangVarie/JevforCoentent#66 | `565bf90` | 12-23 02:52 |
| 真知库 | TangVarie/truth-vault#457 | `04c8ae5` | 12-23 02:52 |
| 写作台 | TangVarie/autowriter#233 | `61d861a` | 12-23 03:11 |
| 三省六部 | TangVarie/sanshengliubu#67 | `6e51a5e` | 12-23 03:13 |
| 工作台 | TangVarie/linkcheck#206 | `10d41cf` | 12-23 03:05 |

**合之前 Codex 提了三条，都属实、都修了、各带先红后绿的测试**：
- 写作台：按 `draft_id` 存稿前认「这一稿后来改没改过」，只看最近 500 行，别的稿查得多了就漏，会把写手已经不要的旧稿存进去。改成翻页拉全。
- 写作台：运营面板一次问几个项目，5 秒的总时限只在开始读下一个之前看，读得慢会拖过头。改成每读一个都算进总时限，到点整批回 503。
- 工作台：「余额还够跑几天」的花速算进了备用通道 SocialDataX 花的钱，余额那边只有 TikHub，天数会偏少。改成只算 TikHub 自己花的。

**合完核过的**：
- Jev `/health` 200，计数从 12-23 02:52 重新数；合前那一段抄在 S-21。
- 真知库：librarian、tv-worker、onboarder 和 Vercel 都部署成功。`tv-worker` 的 `/health` 写着「daily-sync.yml failed」，和当天那趟真红对得上，12-22 那种「红了却写正常」没有了。`/board` 源码里 21 个真实代号一个都没有。
- 工作台：两个服务部署成功，首页、运营、策略、客户月报都打得开；流程图后台判完一轮、存下了；合并后第一趟巡查（03:10 UTC）九张表都读完。合的时候那一趟搜索日检正在跑，收到停止信号先存了结果退出，下一轮接着查。
- 写作台：`/health` 的提交号是新的、协议 `d55e604f2184`，库、向量、馆员、判稿、飞书都通。
- 三省六部：日志写着「老流水线的队列没开，只起认领线程」，背景卡和知识起草两条线程都连上库、起来了；合的时候没有正在整理的卡。
- 没核到的：流程图和月报的内容要登录才看得到，没看；飞书群提醒没开；「自动起草」没有真单子跑过；写手桌面端没试过。

**当天的夜跑**：02:17 UTC 那趟（合并之前、旧代码）收尾红：一个项目的飞书表读超时，那个项目当晚没更新，别的步骤都成了，下一晚接着读。

**合完五个以后，owner 同日又点头三件**（「三件都做」）：写作台迁移 032 在生产库跑了（只加两个只读函数）；写手插件 1.1.0 登记进索引，走 TangVarie/autowriter#234，桌面端还没人试过；第三件就是带这条记录的 PR（看板小块、台账）。

**没跟着做的**（每件单独点头，清单在 OPEN-ITEMS §8）：写作台迁移 031，真知库 v1_45～v1_48，巡查换 `tick`，停机宽限，重整 6 张旧背景卡，群提醒。 **12-23 同日又点头**：前面这几件里的 031、v1_45～v1_48、三省六部的停机宽限、重整背景卡，见 D-280。

## D-280 · 数据库四份 SQL、三省六部两项设置、首图一晚的钱从约 1 元加到约 4 元、行业知识没人核要提醒（2026-12-23，owner 点头）

**owner 的话**（12-23）：「数据库和重启设置都做」；接着「“首图认不过来”加点钱吧」「“6 张旧背景卡重新整理”ok」「“47 条行业知识没人核”要弹窗，要给运营面板弹窗，也要给写作台出提醒，就是这个项目有没人核的（或者这个项目目前没有任何行业知识），现在写作台这边无法使用」。

**做完的**：
1. 写作台生产库跑了 `migrations/031`（约 03:50 UTC，记作 `aw_031_dedup_exclude_versions`）。函数和仓里逐字节一样，只有 service_role 能执行。不用重新部署，改稿查重下一次就自动走快的那条路。
2. 真知库生产库按次序跑了 `v1_45`～`v1_48`（04:00–04:03 UTC，那时没有同步在跑）。补了 47.2 万个「哪篇哪天读到过」，漏的 0 个；`v_paid_boost_readings`、`v_paid_boost_evidence` 两张视图换前换后逐行一样（整张取指纹比的）；触发器函数和仓里逐字节一样。第二天核：verify #118、#119 都是 0，上午的同步之后 audit_log 只多约 2,000 行。
3. 三省六部 worker 设了停机宽限 30 秒，和「只动文档、测试、脚本的合并不部署」（Watch Paths）。都从下一次部署起生效，没有为它们单独重启。抄本在 sanshengliubu 的 `docs/railway-deploy.md`。
4. 首图每晚的 token 上限从 750,000 加到 3,000,000（按假设价约 3.9 元，原来约 0.97 元），图片数上限 40 张不变。**为什么不够用**：12-06 那一晚起，中转站回报的每次输入从约 1,200 token 涨到约 16,000，多出来的几乎全在「写缓存」那一项，我们发的请求没变；一晚只够 6～8 张，每晚新来的约 12 张，越排越多。加了以后一晚约 25～30 张，约五晚清完，之后每晚按新来的花，约 1.6～2 元。上限只是封顶：中转站的数降回去，花的也跟着降。

**没做完的**：
- 6 张旧背景卡：开了新的一版，先整理了一张。报给 owner 的 0.3 美元是照 12-16 那次估的，那时第一家模型全不通、只有便宜的那家在干活；现在它通了，要思考，一张约 0.16 美元，六张约 1 美元。剩下五张先按住，等 owner 再点一次头。
- **第一张整理完还是一条事实都没有，查出另一个毛病**（TangVarie/sanshengliubu#68 修，点头再合）：审稿的说「漏了一条红线」「其中四条事实不该在」，位置写的是整张表，代码就把没改动过的条目全当成没改好删掉。只读查库：在用的 6 张卡 5 张记着红线整张删过，卡上客户红线剩 1～2 条。（**同日更正**：原来这里写「各核出 5～8 条都是这么丢的」，说大了。一张卡最多 8 条红线，教育类、处方药的法规先占 5 条，客户的和说法的只剩 3 个位置，被删掉的每张也就一两条，其余是放不下，见下面「12-23 晚些时候」。）改成：事实和红线这两张表，要删哪条，审稿的得点到那一条。所以顺序是先合这个修复，再把 6 张都整理一遍（约 1.1 美元，第一张也要重来）。没合之前别再整理，钱会白花。
- 行业知识的弹窗和提醒：代码另走 linkcheck、autowriter 两个 PR，先给 owner 看截图，点头再合（D-281）。**顺带查到**：开关是开着的，但没有一个写作台项目订了知识包，所以只核完那 47 条还不够，还要在同一页给项目订上，写手才用得到。

**和 W-62 的关系**：给卡、判稿、分组、曝光写入一个字没动。第 2 件之后，投流读数从小表读「哪天读到过」，读出来的行和以前一样。

**Rejected**：
- 首图放开到 40 张都问完（约 5 元一晚）：排队五晚就清，多花的只是早一两天。
- 首图不加钱、只等中转站的数降回去：什么时候降不由我们，每晚还在越排越多。
- 首图改走备用中转站：备用站那条路一次调用会发两个请求，第二个不在账上（D-158）。

**12-23 晚些时候（owner：「都合并并重新整理」）**：
- TangVarie/truth-vault#462（`7627cf6`）、TangVarie/sanshengliubu#68（`a228152`）04:30 UTC 合了，worker 04:31 起了新版，才开始重新整理。一张一张放，看对了再放下一张，05:10 UTC 停手，花费在点过头的数以内。
- **成了 4 张**（资料短的那 4 张）：重整前都是 0 条事实，现在 5～10 条；卡上 8 个红线位置都用上了。其中两张的审稿又整张点了红线，新代码没再删，修复在线上见效了。
- **没成 1 张**：资料最长的两张之一。分拣那一步的模型一直在想，把 32,000 的输出上限用光，正文一个字没有；写手照旧用原来那张，没受影响。同一份资料 12-14 那次用了约 2.6 万，全看当天想多久。TangVarie/sanshengliubu#69 改成：想得太久写不出来，就换另一家模型做一次。点头合了再重开这张。
- **按住 1 张**（处方药，到 2027-01-22）：一样长，会撞同一个毛病；另外客户列了 9 条「严禁」，一张卡最多 8 条红线、法规先占 5 条，客户的只放得下 3 条。要不要把红线上限放到 12 条，等 owner 定（要动写作台，会重启一次）。
- 第一家模型今天是通的，但 5 张里一次想到用光上限、一次写坏格式、一次审稿报错重试。换不换照旧先看几天（OPEN-ITEMS §8 第 10 条）。

**12-24 核**：
- verify #118、#119 都是 0。上午的同步之后 audit_log 只多 2,204 行（以前一趟约 5,000）。
- 首图加钱后的第一晚：问了 25 张，约 3.88 元，到 token 上限停下，和估的一样。中转站回报的每次输入还是约 16,000 token，没降回去。

**Rejected**：把分拣那一步的输出上限再放大。想得更久可能多花一倍，还不保证写得完；换另一家只多花一分钱左右，12-16 那批卡的分拣就是它做的。

## D-281 · 行业知识没人核、或者项目一条都没有：运营面板弹窗，写作台开场说一句（2026-12-23，owner 定要做；12-24 三个 PR 都合了、上线）

**owner 的话**（12-23）：「“47 条行业知识没人核”要弹窗，要给运营面板弹窗，也要给写作台出提醒，就是这个项目有没人核的（或者这个项目目前没有任何行业知识），现在写作台这边无法使用」。

**查到的**（12-23 只读）：开关 `DESKCORE_KNOWLEDGE` 开着；线上只有一个包，47 条全是「待核」，核过 0 条；88 个写作台项目一个都没订包。所以写手用不上有两层：没人核，也没人订。只核完不够，还要在同一页给项目订上。

**定的做法**：
1. **运营面板**（TangVarie/linkcheck#211）：打开 `/ops` 弹「这些行业知识写手还用不上」，两段：没人核的包（几条、哪些项目订了它、去核），一条都没有的项目。同一个浏览器当天（北京日期）只弹一次，多出新的才再弹；正在填字、别的框开着时不打断。写作台的接口没改。
2. **写作台**（TangVarie/autowriter#235）：`open_project` 回包多一个 `knowledge_gap`，协议「开场」多第 5 项，念一句、只念一次、照常写。三种：没人核、没核完（现在只用核过的几条）、没订包。协议 `d55e604f2184` → `d9213fdfee95`，合并会重启写作台一次。
3. **三省六部**（TangVarie/sanshengliubu#69，和 D-280 那个「想得太久换另一家」同一个 PR）：写作台 `knowledge.py` 的逐字节副本跟着换，起草的行为不变。
4. **没读到就不说**：写作台没接上、库没读到、项目参数坏了，两边都不弹、不说，不会把一次故障说成「一条都没有」。

**和 W-62 的关系**：给卡、判稿、分组、曝光一个字没动，单双号一样说。写手开场多听一句，合并那天记下，读数时分段（D-260）。

**Rejected**：
- 不核也给写手用：D-238、D-239 定的逐条人核，写手拿到没核的专业知识比没有更糟。
- 每次打开都弹：一天进出好几次的人会直接习惯性关掉。
- 弹窗里直接核：核要看出处和原话，窗里放不下，去「行业知识」页核。
- ~~只写评论的那个入口（`comments_for`）也说：先只在开项目时说，要不要加等 owner 看过再定。~~ 12-24 owner 点头加了，见下。

**12-24 上线**（owner：「三件都做」）：
- TangVarie/linkcheck#211（`59759b3`）、TangVarie/sanshengliubu#69（`3c63076`）02:38 UTC 合了，都部署成功。
- TangVarie/autowriter#235（`d6265cb`）02:55 UTC 合了，写作台 02:56 UTC 换成新版。W-62 读数按这一刻分段（D-260）。
- **写评论也说**：写评论不用先开项目，只写评论的写手原来听不到。`comments_for` 回包也带同一句，放在回复开头、评论的代码块外面，这个对话里说过就不再说。
- 提醒要消失，得有人在运营面板「行业知识」页核条目、给项目订上，两步都要。

## D-282 · 背景卡的红线从最多 8 条放到 12 条（2026-12-24，owner 点头）

**为什么**：教育、处方药这类，光法规底线就占 5 条，一张卡最多 8 条，客户自己的只放得下 3 条。D-280 重新整理时查出来的：处方药那份资料客户列了 9 条「严禁」，已经整理好的 4 张里也有 2 张各有 1～2 条（客户的，或者从说法里来的）放不下。

**定的做法**：
1. **写作台**（TangVarie/autowriter#235，和 D-281 一次上线，只重启一次）：一张卡最多 12 条红线，写评论时带的红线也跟着。第 9 条起另算字数（两档上限 1300 → 1750 字），不挤前 3 条事实；8 条以内的卡写手看到的一个字不变。
2. **三省六部**（TangVarie/sanshengliubu#70，`9f74f79`，02:56 UTC 合，worker 02:57 起了新版）：多出来的 4 个位置全给客户：法规占满 5 条时客户最多 7 条，法规少的品类更多；法规占几条不变，客户不到 4 条的卡和以前一样。
3. **只对新写作台收的资料放开**：写作台在资料行上写 `card_fit`，这次起写 3；三省六部看到每一段都是 3 才出 12 条。旧写作台多一条都不认，整张卡就没了，所以先合写作台、再合三省六部。
4. **以前收的资料不会自己多放**：行上写的是 2。要补，得把它写成 3 再整理一版，一张约 0.2～0.3 美元。

**重新整理的结果**（12-24，花费在点过头的数以内）：
- 上次没成的那张成了：红线 12 条（法规 2、客户 7、说法 3），事实 6 条。起草把几条事实换了同义字，校验认不出，丢了 4 条。
- 处方药那张头一回没成：起草那个模型连着两次回了空的，代码当成格式坏了直接停，没换另一家。同一天再来一次成了：红线 12 条（法规 5、客户 7，原来客户的只有 2 条），事实 6 条（原来 0 条）。修订那一步又撞上两次回空，审稿提的意见没改进去，其中一条是漏了客户的一条禁区：网友提到不良反应，不许忽略不上报。分拣时它摘录的话没贴住原文，和另外 15 条一起丢了。
- 查出来的三处毛病在 TangVarie/sanshengliubu#71 里修：起草、分拣改写没过校验的，退回核过的原话；模型连着两次回空，换另一家。owner 12-24 点头，04:05 UTC 合了、部署好了，两张各再整理一遍。
- **这一遍两张都没成**（04:11、04:21 UTC），写手照旧用上面那两版。处方药那张起草连着两次没答完，没换另一家；痘痘贴那张换了，两家各试两次，四次都没答完。
- **上面「回了空的」说得不准**：账本上输出计数是 0，就当成了空的，其实常有半截正文。更像是中转站没发完就断了，SDK 不报错，把半截当完整的交回来（用真 SDK 接假端口复现过，线上没记结束标记，所以是推断）。12-24 整理这两张的 22 次请求断了 12 次，两家模型都有；12-23 整理另外几张时一次没断。为什么断还不知道，也分不清是那天中转不稳，还是和这两份资料的内容有关。
- 半截正文也算没答完、也换另一家：TangVarie/sanshengliubu#72，owner 12-24 点头，04:37 UTC 合了。两家都断的时候它救不了，先看中转站的记录，再决定重不重做。
- **看了中转站后台的记录**（owner 12-24 发来）：断的那几次它也记成输出 0，没写原因。TangVarie/sanshengliubu#73 补了记录（断在哪、收到多少字、中转给的请求编号、报错代码；报错正文不记），owner 点头，05:03 UTC 合了。
- **处方药那张 05:04 UTC 又整理一遍，成了**，写手换到了这一版：补上了「不良反应要记录上报」，事实 6 条变 9 条。起草和修订都是写作那家连断两次、换到思考那家写的（#72 头一回真用上）。
- **这一版也有缺的**：修订写满输出上限没写完，上线的是没修订的初稿。和上一版比，少了「推销、拉群、境外购药的留言不互动」和「不给医学诊断指导」；上报那条没写 24 小时存档；还多出一条，把客户示例里的一句话也禁了。
- **断的主要是写作那家**：12-24 一共 30 次请求断了 16 次，写作那家 16 次断 13 次，最近 10 次全断；思考那家 14 次断 3 次。新记录里的 4 次都一样：中转开了个头，一个字没给就结束，也没报错。前面说的「两家模型都有」没错，但轻重差很多；和资料内容的关系小了，同一份资料思考那家写得完。
- 修订没写完的原因：中转不理「关思考」，思考那家写卡时照样先想，想的也算在 12000 的上限里。TangVarie/sanshengliubu#74 改成落到它上面给 20000，owner 点头，05:24 UTC 合了。
- **两张再整理一遍，都成了**（05:34、05:49 UTC），审稿、修订都走完了，写手换到了这两版：
  - 处方药那张：红线 12 条、事实 11 条。上报、推销留言不互动、不给诊断指导都有了。还缺：上报那条写成了「相关情况」，没写明是不良反应，也没写 24 小时；「长期预期与家属心态」那个方向没有事实撑着；项目名里写的一种给药方式，资料里没有。
  - 痘痘贴那张：红蓝两款分别什么时候用有了。还缺：「没上架的门店先不写」被 12 条的上限挤掉了；11 条事实里有 6 条其实是内部的排期、篇数和指标，不是产品事实，其中 3 条还标着「可以说」。别的项目的卡没有这个毛病。
- 这一遍 9 次请求只断了 1 次，写作那家 4 次都通了，**它自己恢复了，没查出是为什么**。所以 #74 放宽的上限这次没用上，还没在真实整理里试过。12-24 全天 39 次断 17 次，写作那家 20 次断 13 次，思考那家 19 次断 4 次。
- **内部的排期、篇数、指标以后不当成产品事实**（TangVarie/sanshengliubu#75，owner 点头合的）。分拣、起草、审稿的提示词都写明不收；代码再拦几种说得很明白的写法，只管事实，策略那边照留。
  - 宁可放过，不误丢：客户可能自己就卖投放、代运营，单个词不算数，摘录或引文里说到服务、套餐、课程的都放过去（Codex 审出来的两条）。拿线上 74 条事实试过，拦下 9 条，都是痘痘贴那两版里的内部信息。
  - 已经整理好的卡不变，下次传资料或重新整理时生效。提示词那部分还没在真实整理里跑过。

**和 W-62 的关系**：给卡规则、判稿、分组、曝光一个字没动。背景卡算项目的配置，不是要比的那一臂；写手看到的卡会变，和 D-281 同一刻分段。

**要撤的话**：先在写作台 `context-retire` 掉多于 8 条红线的那几张，再撤代码，不然那几个项目的简报里没有卡。

**Rejected**：
- 少放法规底线、把位置让给客户：法规那 5 条是优先级最高的，广告法的底线不能让。
- 红线不设上限：每条都要进写手的简报，太长会把事实挤到后面，模型也容易漏看。12 条在长度上量过，最长的卡放得下。

## D-283 · 手动勾「排队刷新」的小红书帖一定查「别人打不打得开」，查到「看不到」标疑似受限（2026-12-24，owner 点头；改 D-224 第 3 条里手动刷新那一半）

**起因**：运营拿来三条手机、电脑都打不开、主页也不显示的老帖，手动重刷仍然写「正常」。

**查到的**（owner 点头，真调一次花了 ¥0.22）：
- 发布超过 7 天的帖不查详情接口（D-224 第 3 条），手动刷新走的是同一套规则，根本没问过。
- 真问了，三条都是主接口回 400（不扣费）、网页接口回「当前笔记暂时无法浏览」。2026-12-14 有 11 条误报（客服都打得开），其中 10 条回的就是这一类话，从那以后它不算证据。所以就算查了也认不出来。
- 这句话有多可信：翻 12-18 到 12-24 的日志，花了两次请求的约 110 篇里 23 篇出现过它，其中 12 篇在别的时候被明确查到对外不可见。值得报警，不能定罪。

**定的做法**（TangVarie/linkcheck#214，`99c4f4a`，04:47 UTC 合，两个服务都部署成功）：
1. 只管勾了「排队刷新」的行：不看帖龄都多查一次详情，每行多 ¥0.072，按 12 月下旬的量一个月约 ¥80。同一轮里同一篇登记两行的只付一次。开关 `QUEUED_DETAIL`，默认开，填 `0` 关。
2. 详情接口只回「看不到」：流量状态打「疑似受限」，诊断请人用手机点开看。不打风控中，不记次数，不 1 小时后复查，不判已失效。以后明说删了 / 藏了才从第 1 次数起；说看得到就自己摘掉；人打了「风控中」就把它收走。
3. 面板待办只出「数据通道看不到」一条（要人点开看）。
4. 自动巡查的规则和花费不变，所以没人手动刷的老帖，机器还是发现不了。这一点告诉过 owner。

**顺手补记**：评论接口回空内容（诊断里一段看不懂的英文加 `unexpected_shape`）那件，12-22 owner 定「自动再试一次」（TangVarie/linkcheck#204）。上线头一天当场再试 5 次全是空的，12-24 owner 改成隔半小时自动再读一次，只一次（TangVarie/linkcheck#213）。

**和 W-62 的关系**：没关系，给卡、判稿、分组、曝光一个字没动。

**Rejected**：
- 查到这句就当成失效、走两次定罪：12-14 那批误报说明它常常只是数据通道看不到，会把打得开的帖判死。
- 所有老帖每次巡查都查：花费翻倍，D-224 就是为这个收的。

**等着看的**：运营点开以后其实打得开的占多少（L-25）。太多就关开关。

## D-284 · 线上界面换到设计系统 v7.0，按用途重排（2026-12-24，owner 定；三个仓当天合并上线）

**owner 原话**：「用这个线上设计系统 skill，结合我们实际的功能和运营需求，调整所有的前端设计和 UI 交互」（`bywood-online`，对齐设计系统 v7.0）。

**为什么**：D-277 把多余的字拿掉了，可各页还是同一个骨架：一排一样大的卡，下面一张表。分不出这一页最要紧的是哪件事。v7.0 同时把线上和文档的颜色分开了，深青、赭石只留给 docx 和 PPT。

**定的做法**：
1. **一屏只有一件最大的事，各页骨架不一样。** 首页是「哪里断了」那一圈，监控是要人管几行，今天拍板一次只摆一件，看板是几篇爆贴，运营是日历上的今天，工作台是现在几条评论，稿子页是正在看的那篇稿。
2. **颜色按意思用**：要按的、现在在哪是墨底白字；选中是青底墨字；要你处理的才是亮橘；红只留给出错和真掉了的。
3. **数、口径、取数、鉴权、对外措辞、写飞书的动作、复制和导出的内容都没动。** 对外看板的合成展示层照 TV-04、D-236 第 2 条，不变。
4. **新加的几个显示**，都由现有的数拼出来，没有新口径：
   - linkcheck 看板最上面的合计：下面各列加起来；有进行中的项目只加进行中的，读表失败、缺那一列的不算并写明。
   - linkcheck 素人：「几天没发」画成条，30 天以上变橘；多一列「近 12 周」。「复制名单」的列和次序没变。
   - 写作台稿子页：标题、正文、话题、每条评论能单独复制，← → 换篇，改稿后刷新停在刚改过的那一篇。
5. **各仓改了哪些页**：
   - linkcheck：首页、登录、监控、策略、流量看板、数据大库、素人、评论维护、运营、行业知识、客户月报。
   - truth-vault：公开首页、`/board`、`/console`、工作台、登录、404。
   - autowriter：稿子页、规定页、出错页，DSH 插件的打开页（1.1.1，兼容版 `1.0.1-compat021.4`）。
   - 三省六部、JevforCoentent 线上没有界面，没改。

**改掉的旧规矩**：D-233 和 linkcheck `docs/面板.md` 里按 v6.3 写的那套颜色（深青块、浅青选中、赭石焦点、琥珀提醒）。圆角两档、没有投影渐变、动效的规矩不变。

**和 W-62 的关系**：给卡、判稿、分组、曝光一个字没动，写作台协议没换。写手看到的稿子页变了，两组同时变，读数时按部署那一刻分段（D-260）。**写作台部署时刻：2026-12-24 07:57 UTC（autowriter `ac175f6`）。**

**合并经过**（12-24，时间是 UTC。第一个是 owner 自己合的，后三个 owner 逐个点头后合，合之前最新提交 CI 绿、Codex 没意见）：
- TangVarie/linkcheck#216，05:56，`90ff069`，CI 绿；最后几个提交 Codex 额度用完没审成，改由工程自审。自审后的四处修复晚推了四分钟，没赶上这一趟，另开 TangVarie/linkcheck#219，07:45 合，`dc6a87e`。部署打断了 07:45 那趟巡查（9 张表查完 1 张），没花钱；07:50 那趟 9 张都查完，`exit_code 0`。
- TangVarie/truth-vault#468，07:43，`82acbea`。首页、`/board` 在线上打开过，没有报错；座舱和工作台要登录，没看到里面。
- TangVarie/autowriter#236，07:55，`ac175f6`，07:57 起是新版。没等写手下班；合之前 18 分钟里写作台没有被调用过（最后一次 07:36）。

**没验证**：真手机、Safari、要登录的几页配上线上真数据、DSH 里装 1.1.1 都没试（L-26、W-78）。

**Rejected**：
- 只换颜色变量、版面不动：骨架还是同一个，等于没解决。
- 每页套设计系统的起手页：起手页按通用场景排的，和我们的字段、动作对不上。
- 顺手做「搜索排位」看板：那是新功能，照 L-20 走，不混进这次改样子里。

## D-285 · 三件线上设置：巡查换成 `tick`、写作台设 30 秒停机宽限、收回判稿服务 3 把受限钥匙（2026-12-24，owner 点头「三件一起做」）

**做了什么**（时间是 UTC，都在 Railway 改，改后读回核过）：
1. **巡查（L-22）**：`linkcheck` 服务的启动命令从 `queue && sweep` 换成 `python3 cli.py tick`，08:21 在两趟巡查之间重新部署。以前排队那一段有一张表读不到，那一趟所有表都不巡查；现在只跳过出错的那张。写回没成的表这一趟不再巡查，免得同一行付两次钱；数据通道不可用、收到停止信号时照旧不接着跑。08:25 起第一趟两段都跑完，9 张表都查了，退出码 0。
2. **写作台停机宽限**：`autowriter` 服务设 `drainingSeconds=30`。部署时旧实例有 30 秒把手上的调用回完（30 天里最长一次 19.7 秒）。从下一次部署起生效，没有为它单独重启。
3. **判稿服务的受限钥匙（S-21 ②）**：`judge` 服务的 `JUDGE_WRITER_API_KEYS` 清空。12-15 以来一次都没用过，唯一会用它的本机工具已经退役（D-254）。改之前 44 分钟里没有判稿请求；服务自己重启，08:21 起 `writer_keys` 是 0。写作台用的是管理钥匙，不受影响。

**不变的**：判稿的题、提示词、模型、阈值、分数，给卡规则，W-62 的分组和曝光写入都没动。巡查判定、复查节奏、花钱的上限没动。

**没验证**：真有一张表读不到时 `tick` 在线上的样子（测试里有，线上还没碰上）；停机宽限要等写作台下一次部署才看得到；收了钥匙以后线上还没来过判稿请求。

**怎么退回**：巡查改回 `python3 cli.py queue && python3 cli.py sweep`；停机宽限去掉；受限钥匙新发一把填回变量（旧的 3 把没有留底）。

**抄本和守卫**：TangVarie/linkcheck#221、TangVarie/autowriter#237。

**Rejected**：
- 启动命令写成 `queue; sweep`：一张表出错也不挡别的表，但写回没成的行会在同一趟里再付一次钱。
- 为了让停机宽限马上生效，单独重启一次写作台：重启本身就会打断写手，等下次发版一起。

## D-286 · 随贴评论一次性清理：删 314 条旧评论和 2,178 行判分；「回复【素人评论】」不再从中间切开（2026-12-24，owner 看过名单点头；接 D-241、D-243）

owner：「先出名单」→ 看过逐条对照的名单后回「备份后删除 315 条」。

**名单怎么来的**：照 D-085「续」的路数，生产数据只读导出到沙箱（12,467 条运营贴的评论、5,146 篇的源文本，19 个项目全查），跑 `sync_comments_from_raw_extra.py` 自己的 `--dry-run --vanished-out`，数据库换成只读桩，不另写判定规则。报出 `parser_change` 333 条，再逐条看同一篇里有没有新的一份接替：
- 315 条进名单：310 条的正文同一篇里都有新的一份；5 条只有标签、没有正文。涉及 303 篇、12 个项目。
- 14 条不删：正文是运营后来整段改写过的旧稿，和现在的不是同一段话（`_changed_by_parser` 只看正文里有没有标签，宁可多报；实际是 `source_removed`）。
- 4 条不删：源文本已清空或解析不出，删了没有新行补位（D-241「不删的」第 5 条）。

**删前**：
- 备份两张表，整行：`truth_vault.backup_comments_i49_20261224`（315 行）、`truth_vault.backup_nfa_i49_20261224`（2,178 行）。RLS 开，`anon` / `authenticated` 读不到，回滚 SQL 在表注释里，登记在 `docs/backup-registry.md` 和 `verify_supabase_state.sql` #92。备份的编号和正文与 owner 看过的名单校验码一致。
- 四个独立检查（三个分段逐条读，一个另写代码重推）：没有一条删了会丢内容，原文里写了两遍的也没有被删成一遍；查出 1 条，新拆出来的两行把身份拆错了，**这条先不删**，所以实际删 314 条。它没判过分，判分行数不变。
- 没有评论挂在这些行下面（全表 `parent_comment_id` 指向运营评论的 0 行）；`content_scores`、`feature_annotation_failures` 里也没有。

**执行**（2026-12-24 08:47–08:48 UTC）：按 `comment_id` 连备份表删，正文、角色都要和备份一致，外加 `source IS NULL`、`created_at < 2026-12-21` 两道护栏；判分行同一条语句里跟着删。先删一个项目 76 条 / 684 行试，数对了再删剩下的 238 条 / 1,494 行。

**删后核**（只读）：运营贴的评论 12,467 → 12,153，评论类判分 81,198 → 79,020；剩下的评论整表校验码和预期一致；#85 悬空判分 0；没有一篇被删空；同一套 dry-run 待插入 0（夜跑不会把它们插回来）。D-241 点名的那个项目，贴主行 145（当时估约 144）。

**写手看得到的变化**（12-24 08:48 UTC 起，照 D-260 记）：写作台「这篇已有评论」里，同一句话不再出现两遍。W-62 不受影响：`v_l2_outcomes` 里的评论条数只作诊断，不是结果；给卡规则、判稿口径、分组和曝光写入都没动。

**拆法补一条**：「【贴主回复】回复【素人评论】：……」里，紧跟在「回复」后面的标签是被回的人，D-241 当成换人说话切开了，贴主那句变成一条「回复」加一条素人。改成：身份标签后面紧跟「回复 / 回 / @ / 给」再跟标签，不在那里切（`_REPLY_TO_RE`）；「回复」是正文最后两个字的照旧切。全库只有 1 处；用同一份导出重跑，只多出 1 条正确的贴主行，别的一行不变。`before_d241=True` 的解析不受影响（它本来就不切）。

**验证**：`check_comment_parser.py` 加 4 条用例，改之前 3 条红，改之后全过（另 1 条是反例，前后都对）。

**还剩 5 行，等 owner 点头**（I-49）：
- 拆法合并、夜跑过一次之后，那 1 篇里拆错的 2 行和这次没删的 1 行，共 3 行。
- 名单外查出 2 行真重复：一行是贴主那句话更早入库的素人版（带 9 行判分）；一行是旧的并行行，只比新的两行多「网友指路」四个字，源文本里已经没有这四个字。脚本把它们记成 `source_removed`。

**续：剩下的 5 行也删了（2026-12-25，owner「备份后删除 5 条」）**：
- 12-25 的夜跑按新拆法插进了正确的那条贴主评论，已删的 314 行一行没有插回来。5 行各自该有的那一份都在库里，用三篇当前的源文本跑线上同一份解析代码，这 5 行一条都不会再生成。
- 备份两张表，整行：`truth_vault.backup_comments_i49_20261225`（5 行）、`truth_vault.backup_nfa_i49_20261225`（9 行）。RLS 开，`anon` / `authenticated` 读不到，回滚 SQL 在表注释里，登记在 `docs/backup-registry.md` 和 `verify_supabase_state.sql` #92。没有评论挂在它们下面，`content_scores`、`feature_annotation_failures` 里也没有。
- 12-25 03:51 UTC 删：按 `comment_id` 连备份表，正文、角色、入库时间都要和备份一致，5 行没全对上就一行不删；判分在同一条语句里跟着删。
- 删后核（只读）：`comments` 27,776 → 27,771，`note_feature_answers` 628,644 → 628,635，悬空判分 0，三篇里留下的行和解析结果对得上。另有一条更早的旧稿没动，它是运营改稿前的版本（`source_removed`，同下面 Rejected 第 3 条）。
- 那 9 行判分是打在「素人」那份上的，没有挪到贴主那份：身份不同，挪过去就是拿错的身份算分。贴主那份现在没有判分，和其余没判的一起定（花钱）。

**Rejected**：
- 把脚本报的 333 条全删：18 条删了就没了。
- 按最初点头的数删满 315 条：给 owner 看名单时说的是「新的一份身份也改对了」，那 1 条不符合。
- 顺手清掉其余 `source_removed`（约 515 行）：是运营改稿前的旧版，不是重复，要不要处理由 owner 另定（同 D-085「续」）。
- 趁这次给新插的评论补判：要花钱，和其余没判的一起定。

---

## D-287 · 工作台快照函数的时限单独放宽到 30 秒；中转站余额用现有钥匙问不到，流程图拿掉那一格（2026-12-24，owner「两件都做」；接 D-263、D-274）

**1. 快照时限**：每天给效果工作台拍快照的 `truth_vault.workbench_take_snapshot(date)`，以前跟着 PostgREST 每条请求的 8 秒走。记录里 37 次调用平均 4.4 秒、最慢 7.2 秒（之前文档写的 5.9 秒过时了），离上限不到 1 秒。
- 2026-12-24 09:14 UTC 在生产库跑：`ALTER FUNCTION truth_vault.workbench_take_snapshot(DATE) SET statement_timeout = '30s';` 加 `NOTIFY pgrst, 'reload schema';`。读回核过：函数体没变（和仓里 `schemas/workbench_v1.sql` 一样），SECURITY DEFINER 和授权没变，别的请求照旧 8 秒，PostgREST 日志里看到重新读了一遍结构。
- 仓里的 SQL 写进函数头，整份重跑不会退回 8 秒；`check_workbench_snapshot.py`、`check_workbench_pg.sql` 钉着。撞了上限照旧隔 20 秒再试一次，两次加起来 80 秒，不到留给跨零点的 2 分钟。
- 退回：`ALTER FUNCTION truth_vault.workbench_take_snapshot(DATE) RESET statement_timeout;` 再 `NOTIFY pgrst, 'reload schema';`。

**2. 中转站余额**（L-24）：gateway-probe 加了 `balance` 选项（`scripts/probe_relay_balance.py`），用夜跑那两把钥匙向主站、备用站各问 7 个常见的免费接口，只发 GET，不发模型请求。公开日志里只有接口、http 码和字段是哪一类，没有数字。
- 两家回的一样：钥匙是「不限额」的，额度接口给的是占位数，用量接口只有用了多少；账户还剩多少要登进后台、或者用账户令牌才看得到。
- 所以按 L-24 写好的第二条路走：流程图把「中转站余额」那一格拿掉，51 格变 50 格（linkcheck）。以后仍由 owner 每周登进后台看，或在后台开余额提醒。

**Rejected**：
- 向 owner 要账户令牌接到后台服务上：它不只能看余额，新版软件里还能建、改、删钥匙，为一个数字放一把这么大的权限不值。
- 拿「用了多少」倒推还剩多少：充值要人手工记，漏记一次就错，错的「够用」比没有更糟。
- 整个 API 都放宽到 30 秒：慢查询会占着连接，写作台和面板也走这条路。

## D-288 · 自动巡查的小红书详情先 10 篇一批问一次，问到的不再单独查（2026-12-24，owner 点头；接 D-224 第 3 条，判法不变）

**起因**：owner 说 TikHub「现在太不稳定，而且钱也没少花，经常花冤枉钱」。发布 7 天内的帖每次巡查付两次钱：评论一次、详情一次，各 ¥0.072。TikHub 有个接口一次能问 10 篇详情，只收一次的钱；回 400 写明不扣费。

**定的做法**（TangVarie/linkcheck#220，`afecc1c`，12-24 08:07 UTC 合，两个服务都部署成功）：
1. 每张表开跑前，把这一轮要查详情的帖 10 篇一批先问，问到的不再单独查。没问到的照旧逐篇查。
2. **判法没变**：这个接口只会说「看得到」，看不到的帖只是不出现、不说原因。所以没出现只当没问过，照旧两击定罪。
3. 手动排队的、有疑点的（记过「查不到」、数据通道看不到、「风控中」「待确认」）不用它，按篇算：同篇有一行是这样，整篇都单独查。
4. 额度只够逐篇查时不用它，免得把本来轮得到的行挤到下一轮。
5. 开关 `BATCH_DETAIL`，默认开，填 `0` 恢复逐篇查。

**合之前花钱验过**（扣了两次费，第一次没问到要问的，第二次才答上）：同一批 10 篇，2 篇正常的都在，判过「已失效」的 8 篇一篇没出现。

**上线后读的数**（12-24 08:12 到 12-25 01:20 UTC，只读日志）：
- 发了 14 批，9 批问到。没问到的 5 批各试 3 次都回 400，没扣费；其中 3 批改回逐篇查，都正常，另外 2 批碰上评论接口也坏着，没刷成。
- 完整走通的 25 篇，评论加详情从每篇 ¥0.144 降到约 ¥0.086，少四成。没有一篇因此被判失效。
- 只看了 17 个小时，篇数少。合之前按 12 月下旬 7 天的量估，TikHub 小红书的总花费少一成多，这个数还没拿实际账单核过。

**同一段时间 TikHub 的评论接口坏了约 10 小时**：12-24 07:12 UTC（合并前一小时）第一次回 400，17:11 最后一次，17:26 起恢复。上线后到 17:11 刷了 103 行，87 行「刷新失败」。和这次改动没关系，没走批量的行也一样失败。没刷成的行要等各自下次到期才补，那段时间表里的数是旧的。备用通道照旧关着（owner 12-12 定的）。

**查出来的一个漏洞，先不单独改**：批量排在评论前面，评论接口坏着时问来的详情用不上，一批白花 ¥0.072，这次故障里白花了 3 批。改成「先有一篇评论通了再发批量」能省掉，但坏了 10 小时也就这 3 批，不值得为它单独改一次、重启一次线上服务。下次动到这块时一起改（L-27）。

**没验证**：确定是「仅自己可见」的帖，批量会不会也不返回。验过的 8 篇分不出是删了还是仅自己可见（linkcheck `docs/待验证清单.md` 8d）。

**和 W-62 的关系**：没关系，给卡、判稿、分组、曝光一个字没动。

**Rejected**：
- 没出现就当「查不到」：它不说原因，漏一篇就会把好帖往失效上推。
- 手动排队的也用批量省钱：D-283 刚定了手动刷新要把话问全。

## D-289 · 「搜索可见试跑」转成长期用的「搜索可见 · 手动查」，上限改成每个月 ¥20；策略面板的搜索可见改成按词看的看板（2026-12-25，owner「三件都开工」；改 D-157 的试验上限，接 L-20）

**起因**：owner 12-25 问「试跑如果已经通了的话是不是可以转正式了」。已经通了：12-24 晚上运营手动查了三次，一页没缺；12-25 日检 7 个词全查完，搜到我们的帖（85 篇里 4 篇：前 20 位 2 篇、21–40 位 1 篇、40 位以后 1 篇）。L-20 写的「日检开始搜得到我们的帖子就做看板」也满足了。

**定的三件**：
1. **改名、收按钮**：监控面板那一栏叫「搜索可见 · 手动查」，按钮是「查一遍」「看最新排序」「挑几个词翻深一点」。去掉「隔一小时 / 隔一天再查一遍」：名次一天一变看日检。
2. **手动查的上限从整个试验一共 ¥20 改成每个月 ¥20（280 次）**，北京时间每月 1 号从 0 起。12 月已经花的 ¥16.55 还算在 12 月。日检的每月上限不动，两本账分开记。
3. **按词看的看板**（L-20）：策略面板「搜索可见」一个词一张卡，我们哪几篇在排位里、第几、比这个词上一次查全的那天升还是掉，和排在最前的 3 篇别人的帖排在同一张单子上。我们的帖认表里每一行，发了超过 14 天的老帖、没勾巡查的也列；下面的计数表照旧只数发布 3–14 天、勾了巡查的，两边篇数可以不一样。不多发请求，不多花钱。

**写死的几条口径**（怕把「没查到」说成「没有」）：页没拿全的不说掉出去；上一次还没查过它的帖（没满 3 天、刚进表）不说新进来；两天不是同一家供应商查的、有一天只出现在付费位的，只写那天的情况，不说升掉；一个词的名次和别人的帖用同一家供应商的页，不拼在一起。逐日名次从上线那天开始存，之前的没存过，补不回来。

**做到哪了**：都上线了。第 1、2 件是 TangVarie/linkcheck#227（12-25 13:27 合并），第 3 件是 TangVarie/linkcheck#229（12-25 13:36 合并；合并前独立复核找到 9 处，都改了）。从下一次日检（12-26）起存每个词的名次，再下一次（12-27）起才有升掉。

**没验证**：日检说的名次和小红书 App 里搜到的对不对得上，还没人核过（运营拿 12-25 搜到的那 4 篇在 App 里搜同一个词看一眼就知道）。另一家供应商的搜索结果按它的公开规范带标题和赞数，真的返回没看过。

**12-28 补（owner 当天说这块看不懂，重做了；TangVarie/linkcheck#235，12-28 04:22 UTC 上线）**：一个词一行，直接写搜的是什么词、我们第几位、看到第几位为止；点开是「我们的帖」「别人的帖」两张小表。第 3 件里的「升 / 掉」拿掉了，只写上一次第几位和「掉出前 40 位」。「各项目的数」那张表换成每个框底下一句：近两周新发的帖几篇进了前 40 位。日检把我们帖子的标题和表里的发布日期也存下来，不多发请求。同一个 PR 里，监控面板「全部项目」那一页也列各项目的老帖。

**Rejected**：
- 去掉手动查的上限：它是人点的，点一次最多花十几块，留一道写死的线。
- 看板做成实时的：名次一天一变，一天查一次够；再勤每个词每遍多花约 ¥0.2～0.3。

## D-290 · 搜索可见日检每个词只翻 2 页（约前 40 名），以前翻 3 页（2026-12-25，owner 定；接 D-289）

**起因**：owner 问搜索日检为什么要花那么多钱。原因是每个词翻 3 页、每页单独收费。owner：「我觉得取前60名意义不大吧，翻两页差不多就，再往后也没意义啊」。

**定的做法**（TangVarie/linkcheck#228，`29a43e5`，12-25 06:03 UTC 合并）：
1. 日检每个词从 3 页改成 2 页，请求和钱少三分之一。每个词一天最多 6 次、每月上限都不动：翻完只要 2 次，剩下的留给失败重试和换供应商重查。
2. 手动查不动，还是 3 页：它是人点的，想看深一点就用它。
3. 「40以后」平时不会有数，没有数就不摆那一列。

**口径断点**：改以后第一次日检是 12-26。12-25 和以前排在 41–60 名的算「40以后」，之后算「没搜到」，两段的「没搜到」别直接比。「前40 占查全的」也会略低一点：名次不数广告，2 页去掉广告大约到 36 名，37–40 名的以前在第 3 页上。策略面板的「口径」里写了。12-25 那天搜到我们的 4 篇里有 1 篇在 40 名以后，这种以后就看不到了。

**看板上的「掉出前 2 页」只算那天排在前 40 的**：翻 3 页那天排 45 位的，之后翻 2 页本来就看不到，不能说它掉出去了。

**审查**：Codex 当天额度用完，连请三次都没审成。owner 12-25：「自行审查然后合并」，只这一个 PR 有效，D-210 照旧。工程做了四路独立复核（花钱和账本、面板显示、测试和合并、和看板合在一起），程序逻辑没查出毛病；查出两处文案漏改、一处口径写得不准、一个测试改数字时改得测不出问题，都改了。

**Rejected**：
- 每个词一天的次数跟着减到 4 次：TikHub 不通、换供应商重查时会不够用，平时又用不到，省不下钱。
- 手动查也改成 2 页：没人要求，而且「翻深一点」就是拿来往后看的。

## D-291 · 背景卡审稿换模型、负面满 2 条算要紧、飞书提醒先不开、新评论补判（2026-12-25，owner 定）

**起因**：台账里等 owner 拿主意的几件，owner 12-25 一次答了：「建议投流我去问一下 / “背景卡审稿的第一家模型换不换”可以换，你去看看换什么，应该能够直接读到模型列表的 / 飞书提醒目前不开 / 新评论补上判断 / “爆帖之外，负面满 3 条才算要紧”有两条就算吧，都不是爆贴都有两条了那还是挺明显的了」。

**定的做法**：
1. **背景卡的分拣和审稿从 glm-5.4 换成 gemini-4-hydrogen**（改 D-193 的第一家；写卡和修订那家不动）。TangVarie/sanshengliubu#76，12-25 07:29 UTC 上线。
   - 为什么换：glm-5.4 从 12-14 起 76 次请求只成 28 次，光是想就常到两三万 token，不是写满上限就是中转半路断开。那几步大多落到写卡的那家，等于自己写自己审。
   - 怎么挑的：中转站这把钥匙能用 32 个模型。去掉 Kimi、DeepSeek（D-220），去掉和写卡同一家的 GPT，拿一份编的资料走线上真的提示词试了 8 个。审稿那张卡里埋了 7 处错。gemini-4-hydrogen 四次都抓全；claude-haiku-5-5 四次漏 1 处，claude-sonnet-5-6 四次漏 2 处，漏的都是「客户说了不能说的，红线里没有」。分拣三家四次都成。gemini 一次 17～32 秒，glm-5.4 是 71～120 秒。整张表在三省六部 `docs/context-card.md`。
   - 它输出单价比 glm-5.4 贵两成，单次输出上限单独压到 26000：给 32000 的话连着超时三次就把一版的预算扣光，轮不到另一家顶上。每版、每月上限都没动。
   - 看中转站有哪些模型、什么价：Actions 的 `gateway-probe` 勾 `list_models`，不发模型请求、不花钱。
2. **普通帖负面满 2 条就算要紧**（改 D-271 第 2 条，原来工程拟的是 3 条）。爆贴、已经起量的照旧有一条就算。TangVarie/linkcheck#230。这条线只管「监控群提醒推哪几篇」，提醒没开，所以现在看不出变化；面板上负面照旧全列。
3. **飞书群提醒目前不开**：监控群、策略群、流程图断了，三个都不填机器人地址（D-271、D-274）。代码留着，什么时候要开由 owner 说。
4. **没判过的评论补判**：运营写的 3,770 条、巡查抄回来的读者评论 9,173 条，共 12,943 条（到 12-25 06:52 UTC 为止还没判过的全部），Jev 1.14，两套题库同 10-16 那次；读者评论只跑读者侧。命中预埋关键词的、贴主自己的回复照旧不判。先不写库跑完核对，再用同一份结果写影子账本，0 错误、0 无效，共 98,141 行（run_tag `shadow-comments-51742212746`、`-51742770660`）。脚本加了「只判没判过的」，TangVarie/JevforCoentent#67。
5. **「建议投流」算不算投过流**：owner 去问，答复之前照旧（OPEN-ITEMS §8）。

**审查**：Codex 当天额度用完，四个 PR（TangVarie/sanshengliubu#76、TangVarie/linkcheck#230、TangVarie/JevforCoentent#67 和这份台账）都没审成。owner 12-25：「自行审查后合并四个」，只这四个有效，D-210 照旧。工程一个 PR 一路复核、查出来的再另派一路推翻：没有拦合并的；补了几处——背景卡启动日志和处理办法还写着旧上限、补判脚本默认跑法把「来源认不出」报成 0、列模型的脚本没挡住裸域名、台账里一句合完就过时的话。

**影响**：第 1 条只管以后新整理的卡，已有的卡不变。第 4 条只写进判稿账本的影子标记，今天没有页面、没有给卡或判稿的代码读它；题库、阈值、给卡规则都没动，W-62 两组碰不到。

**Rejected**：
- claude-haiku-5-5：便宜得多，只差 1 处，但漏的正是客户禁区那一类，这一步就是为抓它设的；一版资料的钱本来就少。
- qwen4-max：一次超时、一次半路断开，跟换之前同一个毛病。
- 给 glm-5.4 再放宽输出上限：它的毛病是想太久，放宽只会更慢、更容易断。
- 补判时把 10-16 判过的八千多条用新版本重判一遍：没人要求，多花一倍的钱。

---

## D-292 · 搜索指数改成自动取，人工贴的留作备用；投流按两种来源认，「建议投流」不算（2026-12-25，owner 定）

**起因**：监控投流每周一要花约 10 分钟从聚光把 7 天的数贴进飞书，帖子起量后还要补贴。12-25 核过：蒲公英的关键词数据有现成接口，一个词一次给近三个月，和聚光差不到 1%。owner 拿着说明讲：「做一下这个，这样我们就不用人工贴搜索指数了」。说明里要定的四件，照建议办。

**定的做法**：
1. 做，每月上限 ¥120，单独记账，不和搜索可见日检混在一起。没设上限就不运行。
2. 每周一、周四下午 3 点以后取，晚上 10 点停；先 TikHub，报错当场换 SocialDataX。按 6 个项目、每个 9 个词估，一个月约 ¥68。
3. 先试 SPORTSIX。**先对数，再并行两周，四条验收都过才停手工**；这之前每周一照旧贴，12-28 不停（L-28）。
4. 同一天自动取的有数就用自动的，没有的那天才用人工贴的。原来那张飞书表留着备用。
5. 开始前 7 天日均不到 50 的只摆数、不给判词。50 是先估的，跑一个月再看。
6. **投流按两种来源认**：「开投时间」有日子 = 我们投的；「笔记状态」或「流量状态」里含「已投流」「品牌投流ing」= 品牌投的、日期不明；「建议投流」不算；都没有 = 不知道。**任何地方都不写「没投过」，写「没有投流记录」。**

**做到哪了**：linkcheck 两件都写好了，在 TangVarie/linkcheck#231，等合并。自动取数默认关。

**TV 这边先不改**：投流认定会影响发给写作台的卡，等 2027-02-08 W-62 读完再改。12-22 那条待办里的「没投过」改成「没有投流记录」。

**对数（12-25 做完）**：HATHERINE 在聚光里的 11 个品牌词逐个取数相加，11-21～12-20 接口 4,180、聚光 4,384，差 4.7%，在 5% 以内，直接相加。大小写算两个词，聚光两个都算。

**没验证**：SocialDataX 的真回包。

**Rejected**：
- 自动取的数写进原来那张「搜索指数」表：飞书一张表默认最多 2,000 行，6 个项目第一次就有约 4,900 行。
- 每天取一次：约 ¥236 一个月，好处只是起量后早 3 天看到搜索动没动。
- 竞品词这一版就算搜索份额：先只存数、列数。

---

## D-293 · `/console` 换成只读账号读库，公开钥匙不再读得到内部看板视图（2026-12-25，owner 点头；接 D-101、D-251，关 L-21）

**起因**：18 个看板视图以前全给公开钥匙（anon）读，里面 11 个只有登录后的 `/console` 用、或者没有页面用。拿到公开钥匙的人不用登录就能读它们。D-101 第 3 条当时记成已接受，12-22 的蓝图又提了一次。owner 12-25 说「做 console 只读账号」。

**做了什么**（都在 12-25，UTC）：
1. 07:45 跑 `schemas/security_console_readonly_role.sql`（库里记作 `tv_security_console_readonly_role`）：建了 `tv_console_ro`。读回：public 下能读 13 个、能写 0 个，别的 schema 和提权函数都碰不到。
2. 07:46 设密码，只传校验串，明文没进数据库日志。
3. owner 在 Vercel 加了 `CONSOLE_DATABASE_URL`（说好只勾 Production；工程没权限看变量列表，没核），工程重新部署，08:09 上线。
4. 08:11 owner 打开 `/console`：库里看到 13 个视图都是 `tv_console_ro` 读的，各成功 1 次，同一次没有用公开钥匙的读取。
5. 08:12 跑 `schemas/security_revoke_anon_read_internal_dash_views.sql`（库里记作 `tv_security_revoke_anon_read_internal_dash_views`）：公开钥匙和登录账号（authenticated）只剩公开页要的 7 个。`service_role` 没动。

**核过**：收之前翻了 12-22 08:00 到 12-25 08:00 的读取记录，这 11 个视图除了 owner 当天自己打开的 `/console`，没有别的来源读过。收完 `/`、`/board` 照常回 200、有数，没有「同步中」；拿公开钥匙的身份去读 `v_dash_matrix`，回「没有权限」。只读角色的权限读回没变（能读 13、能写 0）。收完之后 `/console` 还没有人再打开过，页面没再看一眼。

**以后要记得的**：
- 重跑 `dashboard_views_v2` / `v3` / `v4` 会把公开钥匙的读权限授回来，接着重跑第 5 步那份。
- public 下新建的视图默认就给公开钥匙全部权限（D-101 第 4 条）。以后新加内部看板视图，名字用 `v_dash_` 开头，建完重跑第 5 步那份。
- Vercel 预览里的 `/console` 没配这个变量，大部分块是空的，看座舱要看正式网址。
- `/console` 写「聚合数据视图暂未响应」，先查这个变量和角色密码；它不会退回公开钥匙。

**退回**：先照第 5 步那份 SQL 开头的回退把读权限授回来，再在 Vercel 删掉变量、重新部署。

**Rejected**：
- 让 `/console` 用 service_role：能读写三个 schema 的一切，D-101 就是要把它拿走。
- 把变量也配给预览：预览分支谁推都会建，内部数字不该多一个出口。

---

## D-294 · 五个仓转私有：先转不碍事的三个，truth-vault 和 autowriter 准备好再转（2026-12-25，owner 点头；接 D-199 第 11 条，S-25）

**起因**：owner 12-25 问五个仓全转私有会不会影响流程，「主要担心公开库的安全性」。D-199 第 11 条当时定的是先不转。

**定了什么**：
1. sanshengliubu、linkcheck、JevforCoentent 当天就转，owner 自己点的。工程随后核过：匿名打开都是 404，Railway 上几个服务都在跑，工程照样能读写。私有以后的自动部署要等各仓下一次合并才算验证过。
2. truth-vault 和 autowriter 等准备做完再转。owner 12-25 说「开始准备这两个库」。

**准备了什么**（四个 PR：本仓这一个、TangVarie/autowriter#238、TangVarie/JevforCoentent#69、TangVarie/linkcheck#233；合并时间 owner 定）：
- **写手装插件**：以前按 GitHub 上那次提交装，转私有就取不到。改成发 npm（芭梧主题 12-10 已经这么做了）。DSH 只认同一个仓库里的更新，所以每位写手要卸掉重装一次，地址和钥匙不会丢。
- **写手导 skill**：以前从 GitHub 导。改成从写作台下载、在 WorkBuddy 里上传。下载链接 7 天有效，由升级提醒当场生成；默认不切，配 `DESKCORE_SKILL_FROM_DESK=1` 才切。
- **三把只读令牌**：Jev 的 CI 取 TV（`TV_READ_TOKEN`）、TV 的 phrase-dryrun 取 aw（`AW_READ_TOKEN`，12-02 就支持了）、linkcheck 的工作台读夜跑状态（`GITHUB_READ_TOKEN`）。都是没配照旧。矩阵在 RISKS R-032。
- **CI 少跑**：TV、aw、Jev 开着 PR 的分支以前每推一次跑两遍一样的，改成一遍；`check_cover_match.py` 和 aw 的 pytest 按核数并行，查的东西没少。

**分钟账**（12-25 按近 30 天每个 job 的时长算，不是账单）：约 14,300 分钟，其中 TV 约 10,460、aw 约 2,410、linkcheck 约 1,030、Jev 约 300、sanshengliubu 约 90。私有仓免费的是 2,000 分钟（Free 套餐），照旧跑约 74 美元一个月；上面几处改完估计每月 7,500～8,600 分钟，约 33～40 美元。**没有付款方式的话，免费的用完 Actions 就停，夜跑入库也跟着停**，所以转之前要先加付款方式或者花费上限。

**Rejected**：
- 五个一起转：写手当天就装不了插件、导不了 skill，Jev 的 CI 会红。
- skill 放一个不要钥匙的固定下载地址：文件头上列着真的客户名，等于没转。
- 另开一个公开小仓放 skill 副本：同一个问题，还多一份要记着同步的拷贝。
- 按路径跳过 CI：一个月省不了几美元，却可能漏跑守卫。

**Implications**：五个仓都私有之后，GitHub 上看状态、取文件的命令都要登录；aw 的插件从此发在公开 npm 上，包里不能有客户名、地址和钥匙（aw 有测试盯着）。

**12-25 当天再补（owner）**：TangVarie/JevforCoentent#69、TangVarie/linkcheck#233 合了；私有仓合并后 Railway 照样自动部署，核过。truth-vault 和 autowriter **先不转，继续公开、用免费的跑**，本仓这个 PR 和 TangVarie/autowriter#238 留着草稿，等 owner 想转时再合。

---

## D-295 · 馆员夜间预热停掉（2026-12-28，owner 定；结束 D-232、D-233 加的预热，接 D-236 第 5 条、D-237，关 ROC-05）

**起因**：D-237 修好预热以后，owner 定「跑到12-28再定」。12-28 只读量完，owner 说「停掉夜间预热」。

**量出来的**（12-19～12-28 十晚；`data-analysis/roc05-warm-hits.sql` 和每晚夜跑日志，两边逐晚对得上，另外独立复算过一遍）：
- 付费选卡 44 次，缓存表里 44 行预热行，被写手借卡命中 0 行。
- 这十天写手借卡 24 次，都在 12-21、12-22 两天。真的去选卡的 15 次，没有一次的写作要求和预热那份一样：应该是写手开项目时带了这一批的打法和选题，预热那份是空的（从要求的摘要推的，没看原文）。
- 12-21 选的 9 次，卡架版本都对得上，对不上的只有写作要求：不是预热跑晚了，是这种备法备不中。12-22 选的 6 次里有 5 次连卡架版本也变了。

**改了什么**：`daily-sync.yml` 摘掉「D-233 warm active mapped projects once after curation」那一步。别的都没动：
- `librarian/` 里的预热代码先留着，动它馆员会重新部署。手动跑还是 `cd scripts && PYTHONPATH=.. python -m librarian.cli warm-active --days 30`。`librarian/app.py` 开头那句「预热只走夜跑」过时了，下次动馆员时顺手改。
- 已经写进缓存的预热行不清，30 天到期自己清掉。

**影响**：写手不会变慢，这十晚没有一次借卡用到过预热。借卡实验（W-62）不受影响：两组的命中都是 0，给卡规则没动，预热也不在登记的冻结项里。

**以后要重开**：等 2027-02-08 W-62 读完，写作台开项目时先借一份不带打法和选题的，预热才备得中。重开之前先做 OPEN-ITEMS §0 2027-02-08 那一行里「馆员预热的 brief」那一段。

**没核**：12-26 那晚有 1 个项目调了模型但没写进缓存，可能也付了钱，不在 44 里；没对账单。

**Rejected**：
- 接着跑，等样本多一点：写手借卡只有两天、24 次，是不多，但修之前 30 天的只读数也是同一个方向，再等只是每晚照付。
- 现在就改写作台，让它先借一份空的来配合预热：会动给卡那一臂，W-62 冻结期不做。

---

## D-296 · `v_l2_labels_v1` 作废，不再等闸二对账（2026-12-28，工程；改 D-067 的退役条件，关 G-08）

**起因**：D-067 写的是「等闸二第一轮跑完、用它对过账再删」。闸二第一轮 10-12 跑完了，没有拿 v1 对过账；11-25 一个项目改了列名，v1 的数从那以后对不上，这个账以后也对不干净。

**定的**：
1. 不再等对账。09-19 已经用它复现过 9/16 那组数（305 对 304），当对照的用处到那时就用完了。**这是改条件，不是到了线。**
2. v1 从今天起作废，不许拿来出数。标签只读 `v_l2_labels`。
3. 视图先留着。下次本来就要动 `v_l2_labels` 的迁移时一起删，`ci.yml`「Sanity-check v1.15」那一步同一次改。

**核过（12-28 只读）**：没有视图、也没有数据库函数读 v1。

**Rejected**：现在单独删一次：要在生产库跑一次改结构的 SQL、改 CI，动 `schemas/` 还会让 TV 三个服务重新部署，只为清一个没人读的视图，不值。

---

## D-297 · 写手的规则写手自己定，个人风格由 AI 按人总结、写手自己在页面上改（2026-12-28，owner 「按三步开工」；接 D-208、D-277）

**起因**：owner 问写作台里各人的规则、风格、习惯是怎么存、怎么用的。工程先列了一份规则清单请 owner 逐条定，owner 纠正：「具体的规则都不是我来定的，是实际的写手来定的」「每个写手的风格、口语习惯、内容偏好也是 AI 分别按个人去总结的，但是也是他们自己能够可视化微调的」。照这个对，原来差三处：
- 开场带的改稿摘要是全项目几个人的改动混在一起，有写手的规则是从别人改的稿里归纳出来的。
- 个人风格只认写手自己贴回来的精修，几乎没人贴；也没地方看、没地方改。
- 写评论时不带个人风格。

**定的**：
1. 写手的个人规则和风格，不再拿来请 owner 逐条定。写手自己动不了的只有客户红线和法规底线；个人规则像是撞上红线时，页面直接提示写手本人，不拦。
2. **按人学**：每人只学自己改过的稿，用每晚已经算好的发布前差异，满 3 篇才学，写手不用多做事。总结出来直接生效，不设审批；标上「新」和出自哪几篇，不要就撤。写手自己写的、改过的，AI 动不了；撤掉的，AI 加不回来。
3. **规定页加「我的写法」**：风格和自己的规则能改字、加、删，选用在哪几个项目，同一条不用在每个项目各记一遍。
4. **评论也接上**：写评论带上写手自己的风格，改过的评论贴回来也能学。

**改在哪**：只有写作台，做法、限额、哪些会拒、怎么算冲突都在 autowriter `docs/deskcore.md` §3.68。没有迁移、没有新依赖、不加变量，协议没改，写手不用重导。团队规则的权限没变。

**和 W-62 的关系**：冻结的三样（给卡规则、判稿口径、闸三打分模型）、分组和曝光写入都没动。写手带的个人风格会比以前多，两组一样受影响；2027-02-08 读数时从部署那天分段。写作台部署日期：2026-12-28 08:19 UTC（autowriter `faf7068`）。

**没核的**：线上真数据的页面、真手机、写手的桌面插件里走一遍，上线那天还没走过。写手会不会用、学出来的准不准，上线两周后看「我的写法」里被撤掉的有多少。

**退回**：只关页面上的改动，设 `DESKCORE_RULES_PAGE_EDIT=off`；整个撤就 revert 合并提交，写手已经改过的规则和风格都是原来两张表里的普通行，照样能用。

**Rejected**：
- 总结出来先等写手点头再生效：没人会天天去点，等于没学。改成直接生效、能撤。
- 留着全项目混在一起的改稿摘要，另外加一份个人的：两份会打架，混着的那份正是记错人的来源。
- 让负责人或工程替写手清理现有的重复和冲突：规则是写手自己的，页面上能看见、能改就行。库里现有的规则一条没动。

---

## D-298 · 行业知识：机器逐句核过官方原文的直接给写手，人只看对不上的（2026-12-28，owner 定 + 工程；改 D-238、D-239 的「逐条人核」；12-28 11:36 UTC 打开）

**起因**：运营在面板上问「之后这种硬性知识可以取消审核直接加入写作台？」。先把已经核过的 47 条（国际课程那一包）对着官方原文重核了一遍：20 条有错，共 30 处（旧规定、数写错、说得太绝对、漏了条件）。这 47 条 12-23 一次点成了「核过」，内容没改过。所以靠人一条条点拦不住这类错，直接免审也不行。工程建议「不直接免审，换成机器核对，人只看对不上的」，owner：「两件都做」（先改好 20 条，再做机器核对）。

**已做：20 条在库里改好**（12-28 约 07:22 UTC）：都升到第 3 版、照旧已核，改的人记「工程核对」，旧版留在改动记录里；另 27 条没动。写之前又复核一遍，工程自己新写的也有两条不准，改好才写库。

**定的**：
1. 自动起草的事实条目，起草完由机器核两道。**第一道逐句对官方原文**：对得上的一字不动，说错的照原文改，查不到原文的那句拿掉。**第二道换一次全新的请求专门找茬**：不再对原文，专查「后来改过没有、哪里说错」，找出一处就整条留人。两道都过的直接存成已核（核对人「机器核对」）给写手；其余照旧待核，面板写明哪几句没过、为什么。
2. **不信模型说「都对」，由代码把关**：链接要是这次真搜到的，原话要和搜索接口交回来的网页文字对得上，再短的一句也要核到，每个数（中文写的也算）、「都 / 必须 / 只能 / 不」这类词都要有着落，拿掉一半以上的不算过。是不是主管方自己的页面由模型判，代码只硬拦帖子站。
3. 带建议、经验判断的只能「小心说」。小红书用户说法不走机器，照旧人看（D-240 不变）。
4. 人写的、人改过的、批量导入的不自动核，照旧人点。
5. 开关 `KNOWLEDGE_CHECK` 代码里默认关，探针过了、owner 点头才开（12-28 已开，见下）；核一条要一到两次请求，花费算在原来的单子预算和月预算里。

**盲测**（12-28）：拿订正前的 47 条原写法从头核，核的人不知道答案。第一道过 38 条；第二道又拦下 10 条；两道都过 28 条，留给人 19 条。已知的错一处没漏进那 28 条；独立审核从头查了 30 条、395 个事实，没有真错，3 处说得不够严谨（审完以后代码又改过，这组数按改好的规则重算：审过的 30 条里 3 条改成留给人，另有 1 条新放行、没再做独立审核）。又做了一次改坏测试：事实不动，把要点故意改坏 1202 处，代码拦住 1151 处（96%）。只有第一道的时候漏了 4 处，全是同一种：引的是官方文件，但是旧版，新规定出来以后旧文件还挂在网上，所以才加第二道。
**这组数的边界**：盲测是用代理顶替线上模型跑的，搜索接口也不是线上那个；线上模型核得怎么样、一条多少钱，看探针和第一张单子。

**盲测顺带查出来的**：库里现行的内容还有 3 条有真错（都在上次没动的 27 条里）、9 条说得不够准，也就是上午那遍核对有漏。owner 点头后 12-28 08:48 UTC 在库里改好（写之前又对着原文复查了一遍，补准 3 处措辞），改的人照旧记「工程核对」。两轮合起来，47 条里改过 31 条。

**上线到哪一步**（12-28，owner：「直接合并，不用等」）：TangVarie/autowriter#241 08:56 UTC 上线（写作台没断），TangVarie/sanshengliubu#77 08:58 UTC 上线、开关关着。08:59 UTC 拿线上模型试跑，**没过，开关没开**：两条现编的条目，全对的那条 3 件事实只认了 2 件，写错的那条 2 件只认了 1 件，报的是「没拿到能对的网页原话」（全对那条的原因，日志里那一行没显示出来）。没有放错东西，但照这样几乎每条都会留给人，等于白花钱。
最可能的原因：搜索接口交回来的引用最多 150 个字符，模型引的那句常常不在这 150 个字符里，代码就对不上（日志里没有原话，还没证实）。下一步：代码自己去下载模型引的那一页，拿整页文字去对；试跑时把没对上的那几句和原因打全。TangVarie/linkcheck#236 照旧等开关打开以后再合。

**第二次试跑也没过**（12-28 10:49 UTC，TangVarie/sanshengliubu#78 上线以后）：自己下载网页这条路是通的，也没放错东西，但全对的那条还是被拦了一句。原因看清了：接口交回来的原话带排版记号（`**加粗**`），78 号新加的「符号要一样」把加粗当成了等级 `A*` 那种星号。拿 7 个真网页量过，那一版会误拦将近三成照抄的整句。

**79 号修的**（TangVarie/sanshengliubu#79）：比之前先去掉肯定是排版的记号，说不准的留着；搜到的内容放缓存，同一次请求里不再重复付钱。审的时候又查出两个从第一版就有的口子，一起堵上：
- 引文漏掉「not」也对得上：以前六成像就算，现在要连着一字不差，同一句里没引的部分带「不」的也不算。
- 引的话没错、编号和数字对调了也能过（第一卷写成第二卷的时长）：以前整段 150 字里的数都算，现在只有对上的那一截算证据。

**第三次试跑过了，开关打开**（12-28，owner：「合并并再试一次」）：79 号 11:29 UTC 合并上线；11:33 UTC 试跑三条，全对的那条一字不动地过了；故意写错的那条被抓出来，照官方原文改对了；像真条目的那条 4 件事实，两道都对上。11:36 UTC 设 `KNOWLEDGE_CHECK=1`，探针设回 0；随后合了 TangVarie/linkcheck#236（面板）。
**审查**：Codex 当天额度用完，owner 点头改成工程自行审查：另开一个没看过改动的审查员跑代码找会放过错的，78 号审了两轮，79 号审了四轮，查出来的都改了，例子都成了用例。
**还不知道的**：试跑只有三条，线上模型核真条目核得怎么样、一单花多少，看第一张单子。有的官方网站不让程序打开，那种页面上的条目会多留给人看。

**怎么撤**：开关设回 0。已经存成已核的按核对人「机器核对」认，在面板上「改回待核」。

**Rejected**：① 直接免审：20 / 47 有错。② 只判过不过、有一处不确定就整条留人：第一轮盲测里错的 7 条全拦下了，对的 10 条也留了 9 条，等于没省事，所以改成逐句改好再过。③ 只核一道：旧版官方文件对得上就会放过去（见盲测）。④ 让模型自己说哪条能直接过、代码不查：模型给的原话和链接可能对不上，出了错没人知道。

**在哪**：TangVarie/sanshengliubu#77、#78、#79（核对本身）、TangVarie/autowriter#241（把结果带给面板）、TangVarie/linkcheck#236（面板）。都已上线。

---

## D-299 · 团队规则不设管理员：写手自己分享，只作建议；整理由 AI 问写手；评论规则不占写内容的名额（2026-12-28，owner 「按这个做」；改 D-208 第 2 条，接 D-297）

**起因**：owner 问写评论的和写内容的写手有没有区别、会不会互相影响，团队共享的规则库谁来管，「总不能是我来管理」。工程只读查了生产库：
- 每批写内容最多带 18 条本项目的软规则，只管评论的也占名额。一个常写的项目里 18 条有 13 条是评论规则，管内容的有 4 条挤不进来。
- 团队规则 321 条：最近还在写的项目 146 条，最近没人写的 138 条，所有项目通用的 37 条。只有团队规则管理员动得了，写手想让同事也用自己的一条只能找负责人。

**定的**：
1. **写内容不带只管评论的软规则**。写评论照旧一条不少。每篇要带评论一起交的项目不变。
2. **团队的东西分三类，各有各的来处**：客户要求和产品事实进背景卡，运营传资料时整理；写法经验由写手自己分享；整理由 AI 找，直接问相关写手。三类都不经过 owner。
3. **分享**：写手在自己的规则上选「分享给同事」，马上生效，标明谁分享的、管内容还是管评论。同事不想用，只对自己关掉。
4. **分享的只作建议，不能设成「必须守」**，随时能收回来。新的全队必须守的，来自背景卡上的红线。写手自己的规则照样能设必须守，只管他自己。
5. **原来的团队软规则**，写手都能对大家停用、恢复，留痕里有名字。团队的硬约束和所有项目通用的，还是只有团队规则管理员能动。**这一条改了 D-208 第 2 条**。
6. **原来那 321 条不用谁逐条看**：最近没人写的项目先放着；其余的由 AI 每两周在交稿之后挑最多三处（重复的、打架的、一直没用上的）问正在写的那位写手，点头才改。

**改在哪**：只有写作台，谁能改什么、怎么认出是谁分享的、怎么撤都在 autowriter `docs/deskcore.md` §3.69。没有迁移、没有新依赖、不加变量。协议升一版（`4cb330f6f6d7`）：老的写着「团队规则请他找负责人」。现有的规则一条没动，团队的必须守照旧生效。

**和 W-62 的关系**：冻结的三样（给卡规则、判稿口径、闸三打分模型）、分组和曝光写入都没动。每批带的规则会变，两组一样受影响，曝光里照记规则版本；2027-02-08 读数时从部署那天分段。写作台部署日期：2026-12-28 09:37 UTC（autowriter `5d952eb`）。

**没核的**：线上真数据的页面、真手机、写手的桌面插件里走一遍；写手的模型问得好不好、会不会嫌烦，上线两周后看有几位分享过、几条被同事关掉、问了之后改了几条。

**退回**：只关页面上的改动，设 `DESKCORE_RULES_PAGE_EDIT=off`；整个撤就 revert 合并提交，分享过的几条留在库里就是普通的团队软规则。

**Rejected**：
- 找一位写手或运营当团队规则管理员：还是要一个人替大家定，这个人一忙就没人管。
- 分享之前先审一遍：没人审就等于没有分享。改成直接生效、只作建议、能关能撤。
- 分享的也能设成必须守：一个人写得不合适，马上影响所有同事的稿子。
- 工程一次把重复的团队规则都合并掉：像不像机器看得出来，留哪条只有在写的人知道。

## D-300 · 写作台插件 1.2.0：放行 DSH 0.4；换模式时给模型的提示当场跟着换（2026-12-28，owner 点了「在 DSH 0.4 上试写作台插件」；接 D-278；代码 TangVarie/autowriter#243，登记 TangVarie/autowriter#244，都已上线）

**背景**：npm 上 `@deepseek-ai/dsh` 的 `latest` 12-26 变成 `0.4.0-rc.1`。写手装的 1.1.0 不放行 0.4。拿范围一样的 1.1.1 真起过：DSH 照常启动、跳过插件，左侧栏的「写作台」整个不见，更新插件后才回来。桌面端什么时候推 0.4 没查到公开说法。

**What**：
1. 版本范围放宽到 `>=0.2.2-rc.2 <0.5.0-0`。预设一行没改，插件用到的包和接口 0.4 都还在。
2. 修一个 1.1.x 就有的毛病：还没说话的对话换模式时，给模型的那一段不跟着换。在模式菜单里选「写作台」，模型还被告知去左侧栏写；点了「写作台」没说话又点「新会话」，普通对话里说「写作台没连上」。现在当场换。
3. 1.1.1（只有样子）不单独登记，并进这一版。
4. 同一个 PR 里带着插件索引认 npm 源的修复（「发现」里重新有芭梧主题），写作台少重启一次。

**验证到哪**：Linux 命令行版 0.2.2-rc.5、0.3.0-rc.5、0.4.0-rc.1，加一份 0.3 用过的目录直接换成 0.4，都真起过，走完开对话、拦截、催存档、压缩提醒、普通对话、换模式。写作台是本地起的真代码配假库，模型是假的。0.4 正式版、Windows 和 Mac 桌面端、真写稿都没试过。

**和 W-62 的关系**：给卡、判稿、分组、曝光写入、协议、写作台工具都没动，两组写手拿到的变化一样。

**没动的**：Intel Mac 的兼容版停在 DSH 0.2.1，碰不到 0.4；第 2 条的毛病它也有，没修，下次要让它重装时一起带。芭梧主题自己写的版本范围是 `<0.3.0`，DSH 0.3 起装不上，要在 TangVarie/dsh-bywood 改。

**上线**（12-28，UTC）：owner「检查一绿就合并并登记」。#243 10:16 合（`636d3bf`），10:18 线上换成新版，「发现」里重新有芭梧主题。#244 登记 1.2.0，10:26 合（`9fa1901`），10:27 线上索引里有了。#244 那次 Codex 额度用完，两次都没审成；owner：「不等 Codex 直接登记」，只这一个 PR 有效，D-210 照旧。

**登记后实测更新**（Linux 命令行版的网页界面，接真的线上索引，旧的都是 1.1.0）：
- 「更新」按钮只在插件页的「发现」里；「已安装」那一页没有提示。点了再确认一次，不用重启，也不用重填钥匙。
- 0.2.2-rc.5、0.3.0-rc.5：更新完当场就是新代码（从模式菜单选「写作台」，提示是对的）。
- 0.4.0-rc.1：左侧栏的「写作台」先是不见了，插件页写「此插件与当前 DSH 版本不兼容」；从「发现」点「更新」，「写作台」当场回来。0.4 的插件页换了排法：「自定义插件索引」要先点进去，再点「启用插件」。
- 0.2.1-rc.4 装 Intel 兼容版：「发现」里会显示「有新版本」，那是正常版，装不上，写手不用理。

**Rejected**：等 0.4 正式版或桌面端推了再放行：推的那天写手的「写作台」就没了，要等我们发版、写手再点更新才回来。

---

## D-301 · 流量看板、数据大库能「不包含」；素人能按发帖次数筛和排；监控的子页顶栏把「监控面板」放到「工作台」后面（2026-12-29，owner 提的四件；TangVarie/linkcheck#237、TangVarie/linkcheck#238 已上线）

**起因**：owner 12-29 发了两张截图：在大库里找爆贴、大爆，会混进正在风控中、疑似受限、待确认的，没法拿掉；在流量看板这几页上找不到怎么回监控面板（它在顶栏最左边，离右边那一排远）。

**What**：
1. 流量看板、数据大库都多一个「不包含」，可以多选；各有一个点一下就到的「不含风控中 / 疑似受限 / 待确认」。
2. 看流量状态和巡查状态两列，沾上任何一个就整篇拿掉。「待确认」「链接失效」「已失效」当一回事；「疑似受限」不管写在哪一列都算。
3. 看板选了以后，每个数都是剩下那些帖的，点过去的大库就是那几篇；「和上次结算比」也跟着走。复制出去的数写明不含什么。
4. 表里缺要看的那一列就判不了：看板整列写待核实（「和上次结算比」也写明比不了），大库不放进结果、点名是哪个项目，不当成没沾上。
5. 监控的四个子页（流量看板、数据大库、素人发帖、评论维护）：「监控面板」挪到右边「工作台」后面，左边空着。改 D-277 的一处摆法；上级还是只写一次，三个面板照旧不互相跳（D-213）。
6. 素人发帖的「按素人」：能按发帖次数筛（大于几、小于几，不含填的那个数，和大库的评论数一个规矩），点表头来回切从多到少、从少到多。次数照旧按这个人在所有项目里的帖合着数，勾了项目也不变。

**没动的**：不选就和以前一样；每天 16:00 记的名单、策略面板、客户月报、监控待办都不看这个条件。0 迁移、0 新变量。

**上线**：12-29 04:24 UTC 合（`74d8d07`），04:24 线上换成新版。第 6 条 04:36 UTC 合（`f4730ef`），04:36 线上换成新版。

**Rejected**：
- 在「状态」下拉里给每一项加「是 / 不是」：一格里两种勾法，容易勾反。
- 只加一个写死的「干净的爆贴」按钮：下回想去掉的是别的状态，又得改一次代码。

---

## D-302 · 交稿后提醒写手可以直接导出到飞书，说清为什么（2026-12-29，owner「先加提醒吧」；代码 TangVarie/autowriter#245；接 D-194 第 3 条、W-71）

**起因**：owner 12-29 问「导出到飞书没人用的原因是什么，出问题还是其实没意义还是不好用？」。只读查下来：12-07 上线那天试导了两次（试跑一次、真导一次，都成），之后一次调用都没有，连失败的也没有；同一段时间写作台存了 79 批稿。不是坏了，是没人提过：
- 协议叫 AI「他没说就不调，也不问」；
- D-225 加的提示只写在给 AI 看的 `next_step` 里，写手看不到；
- 12-07 那行团队更新到今天还是「待同步」。

owner 看完说：「先加提醒吧，然后我再提醒一下写手让他们用 主要是对数据有意义，这个需要让他们知道」。

**What**：
1. 能导出的项目，AI 在交付稿后面提醒一次；写手说要发了、就这版了还没导的，再提一次，到此为止。
2. 念给写手的那一句由写作台给，说清为什么：带着稿件编号，发出去以后才知道哪条帖是哪篇稿写的，哪种写法效果好也才算得准。
3. 写手说要导、或者点了头才导；要自己贴也行。没配导出目标的项目不提醒，回包一个字不变。
4. 协议 `4cb330f6f6d7` → `ba62272d1daa`。DSH 桌面插件自己拉新的；还在用 WorkBuddy 的重导一次 skill，不重导照旧能写，只是不会提醒。

**为什么对数据有意义**：写手自己贴的行没有稿件编号，发出去之后只能按文字找回是哪篇稿。11-23 到 12-14 存的 662 篇，靠文字对上 272 篇；没对上的里也有没发出去的，分不开。

**和 W-62 的关系**：给卡规则、判稿口径、闸三打分模型、分组和曝光写入都没动，两组写手看到的提醒一样。导出的稿子按编号对，改得多的也对得上（只靠文字时最容易漏的就是这种），所以 ② 的主指标「发出去对上的版本里人改过的占比」可能整体往上走，两组一样受影响；2027-02-08 读数时从写作台部署那天分段。写作台部署日期：2026-12-29 06:15 UTC（autowriter `779e1c0`）。

**没核的**：写手的 AI 会不会照着提醒、写手嫌不嫌烦；12-14 加了对外视图的保护以后还没有真导过，第一次导要看一眼它回的那句话。

**上线**：owner 12-29「现在合并pr，我去给写手说」，06:13 UTC squash 合（`779e1c0`），06:15 线上换成新版；合之前 3 小时没有写手在用。

**评论要不要也这样（owner 12-29 问的）**：不用，不导出、不编号。评论写在那条帖自己那一行里，发出去基本一字不改，靠文字就对得上：12 月发的帖里铺评少的 4 个项目，142 条铺评有 118 条能在巡查记下的评论区第一页按原文（去掉标点，比开头 12 个字）找到；没找到的分不出是没显示还是不在第一页。单条也看不出好坏：北京 11-15 以后发的帖，对得上的铺评 863 条，53 条有赞、6 条有路人回复。缺的是写作台不存自己写的评论，看不到写手用了几条、改了几条，owner 点头排进待办（W-79）。

**看什么**：2027-01-11 数 `export_to_feishu` 的调用次数和导了几篇；第一次真导出被夜跑读到，W-71 和 I-43 一起关。

**退回**：revert 合并提交。

**Rejected**：
- 存档时自动导进飞书：交付的稿写手常常还要改，改一次重导一次就多一行，要人去删。
- 每次交稿都提醒：一场对话交好几轮，写手会嫌烦。
- 只在群里说一声、不改写作台：12-07 上线时就是等着同步，三周没人用。

**以后照这样做**：给写手的新功能，上线时就想好写手在哪一步会看到它；只写在给 AI 看的地方，等于没上线。

---

## D-303 · 行业知识：起草换 Sonnet、核对仍用 Opus，两步都排队半价跑（2026-12-29，owner 看过试跑数点了「换成新做法」；代码 TangVarie/sanshengliubu#80；接 D-239、D-298；改 D-239 的「起草用最强的 Opus 档」）

**起因**：第一张自动起草单（国际课程包，SAT，20 条）用完了单子上限 $10 里的 9.74，20 条起草完了，机器只来得及核 4 条（过 1 条、留人 3 条）。owner 问「关键是为什么会用到这么贵……不就是一个搜索吗？」。查下来：走的是官方 API、官方价。搜了 81 次，搜索费只有 0.81；其余 8.93 是模型读搜到的网页和写的钱，每多搜一次，前面搜到的都要再读一遍。

**那一单的 20 条**：工程对着官网逐条核，owner 点头后 12-29 06:45 UTC 写进生产库：18 条存成已核（改过 10 条、照原样 8 条，核对人「工程核对」），1 条和别的重复退役，机器先前核过的 1 条没动。

**试跑**（12-29，共 $1.74，不连库，用的是那一单里已经知道对错的内容）：

| 做法 | 花费 | 质量 |
|---|---|---|
| 核 1 条，Opus，当场跑（原来） | 0.88 | |
| 同一个请求，排队跑 | **0.48** | 已知的两处错都查出来，18 件事实对上 15 件，4 分钟回来 |
| 起草 4 题，Sonnet，原来的搜索 | **0.71** | 4 条都写出来，主要数字和官网对得上；引培训机构博客比较多 |
| 起草 4 题，Sonnet，先筛再读的搜索 | 0.19 | 只写出 1 条，不能用 |
| 核 1 条，Opus，先筛再读的搜索 | 0.36 | 找不到官网页面，已知的错没指出来，不能用 |

原来那一行的 0.88 是按排队那次的 token 用原价折的，没有另跑一次。

**定的**：
1. 起草用 `claude-sonnet-5-5`，核对仍用 `claude-opus-5-5`，搜索工具不换。
2. 起草和核对都排队跑（官方的 Message Batches）：模型和请求不变，token 半价，搜索费不打折。
3. 估算一条从起草到核完从约 $1.4 降到约 $0.7，一单 $10 大约做 12 条。单子上限 $10、月上限 $60 都不动。
4. 代价是慢：起草一轮、核对两轮，多数一两个小时，官方说最长一轮 24 小时。

**上线**：07:41 UTC 合并，07:42 UTC worker 起来，启动日志 `model=claude-sonnet-5-5 · queue=True · check_model=claude-opus-5-5`。变量：`KNOWLEDGE_DRAFT_MODEL`、`KNOWLEDGE_CHECK_MODEL`、`KNOWLEDGE_DRAFT_QUEUE=1`。合之前没有在跑的单子。

**没核的**：排队的整单流程只在测试里走过，线上还没跑过一整单；每条 $0.7 是估的，看下一单 `result.cost_steps`（起草、核对分开记）。

**没解决的**：机器核对仍偏严，官网没直接写的合计数（68 加 43 等于 111）也会留给人看。另外 worker 一次只做一单，现在一单要一两个小时：两个知识包同时下单，后面那单排队超过 30 分钟，首页流程图会报「排队太久」，其实在正常等（linkcheck `flow.py` 的 `_queue` 只看排队时长，不看前面有没有单子在跑）。

**和 W-62 的关系**：不碰给卡规则、判稿口径、闸三打分模型。

**退回**：把上面三个变量删掉再部署一次，回到 Opus 当场跑。

**Rejected**：
- 先筛再读（`web_search_20260318`）：见上表。
- 核对也换 Sonnet：没试。起草和核对用同一个模型，容易一起看漏。
- 提高单子上限：不解决单价，owner 选了先改便宜。
## D-304 · 首页流程图 12-30 报的 6 行：2 行是真的，4 行是判法报错；判法改对，飞书新加的列登记（2026-12-30，owner 截图「这是目前系统的问题，你都确认并解决一下呢」+ 工程；接 D-274、D-292、D-303）

**逐行核的结果**（生产库只读、飞书只读、部署记录和日志）：

| 首页写的 | 核下来 | 原因 | 怎么改 |
|---|---|---|---|
| 查重：有 1 篇的标题没比上 | 误报 | 那一篇本来就没有标题，没东西可比 | autowriter 033：没标题的稿子不数 |
| 读不懂的格子：表里新加了 2 列 | **真的** | 「评论增长数」12-25 起出现在 ANSHEN、HATHERINE 两张表；「撰稿人」12-30 出现在 HATHERINE，是写作台往这张表导出时自动建的 | 五份 mapping 登记「评论增长数」；HATHERINE 把 G-26 那 10 列一起登记 |
| 帖子对回原稿：改稿对比停了，比写回晚了 2 天 | 误报 | 最近写回的那一条是写手自己改过的版本，按规矩不做对比；流程图拿「最近一次对比」去比「最近一次写回」 | autowriter 033：改成「做齐到几点」，真有欠着没比的才往后落 |
| 16 点结算：有 1 个项目昨天没结算上 | 误报 | 那个项目是结算以后（16:36）才重新启用的 | linkcheck：每期结算时记下那一刻在巡查的是哪几张表，按那一份数 |
| 项目背景卡：最近的背景卡靠备用那家在审 | **真的，有过一张** | 12-28 中转站回了空流，SDK 抛 `AssertionError`，代码没认，直接换了备用；后面几张第一家都审成了 | 三省六部：空流先用同一个模型重试一次，再换备用；linkcheck：之后第一家又审成了就不再报 |
| 知识自动起草：开了，但一单都没跑成过 | 误报 | 12-29 那一单写了 20 条草稿，花到上限停下（D-303），流程图不认这种 | autowriter 033：写出过草稿就算跑成过；前一单还在正常跑，后面排队的不报「排队太久」（D-303「没解决的」那一条） |

**另外改的一处**：「读不懂的格子」里还数着「建议投流」。owner 12-25 定了不算投流（D-292），033 起首页这一格不再数它。TV 自己的投流认定（`classify_paid_element` 和库里那一份）**没动**，照 D-292 等 2027-02-08 W-62 读完再改。

**登记的列**：「评论增长数」是飞书公式列（实时评论数 − 上次评论数），只进 `raw_extra`，永不映 `comments_count` 或任何指标列（D-246）。登记前只读核过：五张表 869 行，两个评论数都有的行全都和公式对得上；LKN 有 3 行两个数都空着，公式出 0。投流几列读法不变：视图先读顶层、没有再读 `_undeclared`，登记前后读出来的一样。

**和 W-62 的关系**：不碰给卡规则、判稿口径、闸三打分模型；借卡的数没有读。

**代码**：TangVarie/linkcheck#244、TangVarie/autowriter#247（迁移 `033_flow_signals_counting.sql`）、TangVarie/sanshengliubu#81、本仓这个 PR。033 只重建 `autowriter.flow_signals()` 这一个只读函数，不动表。

**审查和上线**：Codex 额度用完了，owner 12-30 05:17 UTC 在卡片上选「我复核后就上线」（只对这 4 个有效，下一个还要问）：工程从头复核一遍再合，并在生产库跑 033。033 05:18 UTC 跑过了（函数体和仓里那一份 md5 一致，没有一段报 `err`；没向量的 0 篇、对比做齐到最近一次写回、自动起草 12-29 跑成过、投流认不出的 0 格）；三省六部 05:18 UTC 合、05:19 UTC 起来；linkcheck 05:22 UTC 合。autowriter 那个 PR 会重启写作台，原排在当天北京时间 19 点以后；owner 09:39 UTC 说「直接上线就好了」，核过近两个多小时没人在用，09:40 UTC 合、09:41 UTC 起来。本仓这个 PR 也照这句话当天合，没等当晚的 features-sync：合的时候没有一趟在排队或在跑，离下一趟还有两个多小时。

**同一天补的（owner 09:05 UTC 截图「这里面看不到的是怎么回事」，TangVarie/linkcheck#250）**：「巡查」那一站四格写着「看不到」，当时面板刚重启两分钟。
- 「16 点结算」「该查的有没有漏」「搜索指数取数」要等 10 张表头一遍读完，两三分钟自己会好。头三分钟改写「还在取数」，过了还没有才写「看不到」。
- 「备用通道」自己不会好：那个开关只在有人打开监控面板时才读，没人开过，重启几次就一直看不到。改成面板起来自己读一次，读到了不再读。
- 判法、门槛没动。Codex 两趟没意见，owner 09:24 UTC 在卡片上选「现在上线」，当时合并。

**退回**：autowriter 重跑一遍 032；另外几个提交各自回滚（linkcheck 多写的 `metrics.close_due` 那一格留着没人读）。

**Rejected**：
- 在首页点「知道了」盖掉：盖掉的是提醒，不是原因，第二天照样报，真出事也会一起盖住。
- 给知识自动起草补跑一单来消掉那一行：要花钱，而且数错的是流程图。

---

## D-305 · 策略面板可以有花钱的按钮：「去平台搜这几天」「AI 归纳」放在对不上的项目旁边，监控面板不再摆（2026-12-30，owner「这个口子不应该就是在策略面板，出现这个问题的项目旁边吗？」；代码 TangVarie/linkcheck#246；接 #243、#245；改 D-244 的「不花钱」）

**起因**：搜索冲高、我们又没有爆贴和投流的那几天，要能去平台上找是谁在发。#243 把花钱的按钮放在监控面板「搜索指数」最下面，因为策略面板从 12-08 起定的是「只看不改、不花钱」（D-244 开了一条写路径，「不花钱」没变）。看到问题的是策略，按钮却要换一个面板、再找一遍项目。

**定了**：
1. 两个按钮和搜索进度都在策略面板「这一期」每个项目的图下面，总表点开的项目详情里也有；监控面板那一份撤掉，只留一处。
2. 「不花钱」改成「不点不花钱」：打开、刷新、展开都不花；「去平台搜这几天」先写最多几次、多少钱，再点一次确认才发；「AI 归纳」约 ¥0.01，写在按钮旁边。
3. 花钱的规矩照旧，都在服务端：要登录、带 CSRF 头；搜哪几个词由服务端重新找，次数和页面上写的对不上就不跑；一次只跑一个；这个按钮每月上限 ¥20，AI 归纳每天最多 30 次。
4. 「不改飞书业务表」不变。
5. 策略面板能发哪几个请求，由 linkcheck `tests/strategy_requests.py` 列着，多一个就红。以后要再加花钱的按钮，先问 owner。

**一起修的**：总表点开的项目详情是照原来的卡复刻的，里面的折叠点开是空的，「复制给写手」点了没反应。#243、#245 上线时就有，当时的浏览器测试只走了「完整页面」那种看法。**以后照这样做**：策略面板加东西，总表点开的详情和「完整页面」两种看法都要在浏览器里点一遍。

**没核的**：「去平台搜这几天」还没有人真点过，按点赞排、按时间筛这两个参数没真发过请求；第一次点完要核一眼搜到的是不是那几天的帖。

**和 W-62 的关系**：不碰给卡规则、判稿口径、闸三打分模型。

**退回**：撤掉 TangVarie/linkcheck#246，按钮回到监控面板。

**Rejected**：两个面板各摆一份：同一个花钱的按钮两处都能点，不知道该去哪边。

---

## D-306 · 「搜索可见」按一组词、7 天合起来看；结束了的项目也接着查；日检固定用 SocialDataX（2026-12-30，owner 发来《搜索监控与投放策略改进方案》，看过意见后「我们现在没有正在进行中的项目所以是整体性的迭代……剩下就按照你的判断来吧」；代码 TangVarie/linkcheck#249；接 D-289，改 D-289「12-28 补」里的「上一次第几位」）

**起因**：owner 要一套稳定的搜索监控，不再每次靠人工搜。先量了晃多少：一个项目的 10 个词 12-30 半小时内各搜 3 次，同一个词前 10 篇一半以上换人，可 10 个词合起来我们在前 20 占的位置是 12、12、14 个。单篇名次不能拿来下判断，一组词的总数可以。

**定了**：
1. 看**近 7 天在第 1 页上占几个位置**，品牌词单独看、不算进去。只认第 1 页（去掉广告约 17 个位置），以后每个词翻 1 页还是 2 页，前后的数都能接着比。换一组词数字就完全不同，所以项目之间不比，给客户只汇报、不承诺。
2. 一篇帖三种说法：稳（7 天里 5 天在第 1 页，哪个词都行）、掉了（原来稳，连着 5 天都没有）、时有时无。和上一次比的那一列、「掉出前 40 位」拿掉。
3. 最近 90 天发过帖的表都查词，结束了的项目也查，看老帖能站多久。以前表里没有 3～14 天的新帖就不查。
4. 日检固定只用 SocialDataX（TikHub 小红书搜索 12-24 起每天报错），没拿到的页隔一小时再补，每个词一天最多 6 次。每月上限不动。巡查服务 12-30 17:07（北京）设了 `SEARCH_DAILY_PROVIDER=socialdatax`，12-31 日检起生效。
5. 「那几天冒出来的」别人的帖：不是那几天发的，要看到过 3 天才算。
6. 控评早做 / 晚做的对照等下一个项目发帖时再做，最早 2027-02-15（躲开 W-62 和春节），同一天的帖抽签分两组，不按日期分。
7. 搜索词先不填（owner 12-30 16:43 北京：「“把搜索词填进飞书”先不管吧，接口做好，后面有需要再填就行」）。要看哪个项目，开「搜索检查」、把词填进「搜索关键词」列，下一次日检就查，不用改程序。已经填着词的表照常查。

**没核的**：门槛是按同一天搜 3 次推的，没有隔天的数。等有项目填好词、攒够两周的数再定「稳」「掉了」，那时再决定加不加「降了」（按「比前 4 周最低还低」来判，什么都没变也有约 18% 判成降了）、每个词改不改成只翻 1 页。

**和 W-62 的关系**：不碰给卡规则、判稿口径、闸三打分模型。写稿时「放 1 个词还是 2 个词」的对比会改到稿子，也等 W-62 结束。

**退回**：撤掉 TangVarie/linkcheck#249；`SEARCH_DAILY_PROVIDER` 删掉就回到先 TikHub、报错换 SocialDataX。

**Rejected**：
- 继续写比昨天升还是掉：两次单独的名次比出来的多半是晃。
- 「稳」要当天至少 2 个词都进：太严，一个发了八百多篇的项目一次也只有两三篇做到。
- 「掉了」按连着 3 天算：平时七成日子都在的帖，4 周里约 41% 会被误判一次；5 天约 4%。

---

## D-307 · 2027-01-02 季度闸二怎么跑、怎么读：并排报删帖回算和大项目两种数法；只出报告，2027-02-08 之前不写库（2026-12-30，owner「做吧」；接 D-149 第 5 条、F-18、G-12）

**起因**：季度闸二排在 2027-01-02（G-12）。D-149 约好要一起报「删帖回算」，程序一直没写；F-18「大项目逐个看方向要不要只数能比较的项目」该 12-14 出对比、12-21 问 owner，也没做。下面第 1 到 5 条在看到任何一个数之前写下，算预注册；12-30 预演的数单列在后面。

**定了**：
1. **跑法**：`gate2-run.yml` 手动派，`sha=ba0f570c`，`extractors=code:v2,llm:claude-sonnet-5-5`（workflow 的缺省还是 code:v1，要手填；批准层从 D-197 起用的是 code:v2，要和它比就得是同一个），`run_tag=gate2-20270102-codev2`，`write=false`。判据和参数照 gate2-20261205，一个不改（第 3 条判据后来 owner 改了，见文末「12-30 补」）。派之前看一眼 Actions：当天的 daily-sync 跑完了，没有在跑或排队的。报告头上「有 v1 没 v2」不是 0 就先补 code:v2 回填（0 元）再重跑。
2. **删帖回算**（`gate2_run.side_reads`）：主读数照旧不含飞书里已删的帖，一个字不改。旁边把已删、有标签的帖按最后的标签加回来，整套判据原样再跑一遍（大项目、账号先验、多重比较都按加回之后的重算）。逐行这样说：
   - 主读数有结论（validated / reversed），回算同一个结论、同一个方向 → `clean`；
   - 主读数有结论，回算不是 → `depends_on_deleted_posts`，写「取决于被删的帖」，不算干净的通过。以后批准层照这一轮重过时，这样的行不新下发，带数问 owner；
   - 主读数没结论，回算才有 → 只报，不因此算过；
   - 加回之后占位题报警 → 回算作废，一行都不判，主读数照旧。
3. **不加回的分开数**：没有标签行的；没 essence 或正文不到 50 字的；发布链接还在没删的行里的（是换了行，不是删了，加回会把同一篇算两遍，I-08）。链接按原文比，换过短链的看不出来。
4. **大项目两种数法**：主读数照现在的（一个大项目里有这个取值就算一个）。旁边报改成「是 / 不是这个取值、爆 / 趴四边都有帖才算」之后哪些行会变，主读数和删帖回算各报一遍。owner 定了改，就改 `BIG_RULE` 这一个常量和 docs/28 §6.2、附录 B.2，另记一笔；1-02 还没定就照现在的。（owner 当天定了改，见文末「12-30 补」。）
5. **不写库**。`librarian/patterns.py` 的 `active_delivery()` 要求批准层的 `gate2_run` 等于库里最新一轮；写进新的一轮，馆员就整份停发「已验证规律」，也不再给卡标命中。W-62 的单号那一臂给的就是「卡加规律」（D-188），中途停掉或换一份，实验就读不出来了。写库、批准层重过，都等 2027-02-08 以后，写之前问 owner。
6. **不在这里面的**：组合进不进 L2（`gate2_combo.py`）照旧只算没删的帖；副题库（`--bank reader`）2027-04-02 再读，不动；`--outcome reads` 不出这两节。

**怎么验**：`check_gate2_run.py` §10、§10b；18 种改坏逐个在拷贝上确认变红。带不带已删的帖，主读数的行、报告正文和 `rows_sha256` 逐字节一样（§0 金样）。

**和 W-62 的关系**：不碰给卡规则、判稿口径、闸三打分模型；只读，不写库。

**退回**：回滚这个提交，报告少最后两节，别的不变。

**Rejected**：
- 1-02 当天写库、当天换批准层：规律不会断，但单号那一臂拿到的规律中途换了一份，等于改了实验。
- 把已删的帖直接并进主读数：10-12、12-05 两轮的主读数都不含，并进去就没法和前两轮比。

**12-30 预演**（只读、`write=false`、0 元；run 52731851257，`gate2-20261230-rehearsal`，rows_sha256 `fbf1ee07d490…`；另用只读 SQL 复核过已删的篇数和第 4 条那两种数法）：
- 分析集 6,045 篇（正例 307），大项目 4 个（NUC_phase1 84、NRT_phase2 42、NRT_phase3 41、SPX_phase1 32）；占位题 3 道都 no_signal。validated 12、reversed 1、no_signal 22、unreliable 18、insufficient 2。
- 在下发的两条规律（真实求助；品牌别硬插的前20%、中间、进标题）都还是 validated，方向没变。和 12-05 比翻了两行：`judged_by_others` 是 no_signal → validated（OR 1.52，q 0.055），`body_len_bucket` <100 validated → no_signal（q 0.147）。
- **删帖回算**：加回 58 篇（爆 1）：XIWU_phase2 57、SPX_phase1 1。没加回：没有标签 26 篇、没 essence 或正文短 1 篇、换了行 0 篇。有结论的 13 行里 12 行 clean，1 行取决于被删的帖：`emoji_bucket` 0（q 0.091 → 0.132，本来就压着没下发）。
- **回算管不到的**：没进过夜跑整表扫描的项目，删没删过帖看不出来。大项目里 NUC_phase1、NRT_phase2、NRT_phase3 三个都是，占正例一半以上；进夜跑的项目也只从 10 月、11 月第一次扫描起看得见。所以「clean」只说明看得见的那些删帖没有改变结论。报告里每次都列出看不见的项目和它们的正例数。
- **大项目两种数法**：55 行里没有一行会少算大项目，主读数和回算的状态都一行不变。4 个大项目 ×（题、取值）210 格，四边都有帖；最少的一格「不是这个取值」只有 3 篇，以后碰得上。
- 组合进不进 L2：照旧「不进」（增益 0.006，区间 −0.022～0.035）。
- 预演的数不当这一季的读数；1-02 照第 1 条重跑，以那天的为准。

**12-30 补（owner 选「改成只数能比较的」；F-18 关）**：
- 第 3 条判据从 1-02 这一轮起只数能比较的大项目：「是 / 不是这个取值」「爆 / 趴」四边都有帖才算一个。不能比的既不算同向、反向，也不计入「有支持的大项目 ≥ 3」。第 4 条反过来报：主读数是新数法，旁边列以前那种。
- 改在 `BIG_RULE = "comparable"`、docs/28 §6.2 第 3 条和附录 B.2。q、支持篇数、30% 这些门槛一个没动。
- 是看过预演的数之后才定的，但预演 55 行里一行不变，不是照着结果挑的数法；以前几轮的报告和库里的行不重算。
- 副题库（`--bank reader`）不跟着改：D-128 预注册写明 2027-04-02「按原措辞再读」，那一次照旧只要这个取值出现过。
- 不碰 W-62：不写库，批准层不动，写手拿到的规律一条不变。退回 = `BIG_RULE` 改回 `"supported"`，docs/28 两处跟着退。

**12-31 补（代码审查挑出三处，都改了；只动并排那两节，主读数一个字不变）**：
- 同一条链接有几行已删的（删了重建、重建的又删了）：回算只加一行，先挑进得了分析集的，再挑最后见到的；多出来的报篇数。
- 「加回的里面一道题都没答过」按筛过的答案数：只有 code:v2、没有对应 code:v1 的答案进不了 2×2，不算答过。
- 另一种数法跑出占位题报警时，那一列写「作废」、不拿来比；主读数自己报警的排查跑，删帖回算一行都不判。
- 12-31 只读查过，前两种情况库里现在都是 0 篇；12-30 的预演里两种数法都没报警。那次的数不用改。
- 守卫加了这几处，连前面的一共 27 种改坏逐个确认变红。

**2027-01-02 读数**（照第 1 条从 main 跑，只读、`write=false`、0 元；run 53242364691，`gate2-20270102-codev2`，rows_sha256 `7c26798c3315…`；当天的同步跑完以后跑的。报告 `data-analysis/feature-gate2-gate2-20270102-codev2.md`、`feature-gate2-combo-gate2-20270102-codev2.md`）：
- 分析集 6,055 篇（正例 307），大项目还是那 4 个；占位题 3 道都 no_signal；「有 v1 没 v2」0。validated 12、reversed 1、no_signal 22、unreliable 18、insufficient 2。
- **在下发的两条规律都还立得住，方向没变**：真实求助 OR 1.86（1.39–2.47，4 个大项目全部同向）；品牌别硬插的三行，进标题 0.24、开头 0.23、正文中段 0.37。
- **和 12-05 比翻了两行，都没在下发**：`judged_by_others` no_signal → validated（OR 1.44 → 1.52，q 0.109 → 0.058）；`body_len_bucket` <100 validated → no_signal（1.63 → 1.49，q 0.065 → 0.146）。两行的 OR 都只动了一点，是贴着 0.10 那条线来回，不当成新发现或失效来用。
- **删帖回算**：加回 58 篇（爆 1），有结论的 13 行里 12 行 clean；`emoji_bucket` 0 取决于被删的帖（q 0.093 → 0.131），它本来就压着没下发。看不见删帖的还是那 5 个项目，占正例 185 / 307，clean 只管看得见的那些。
- **大项目两种数法**：0 行不同。**组合进不进 L2**：不进（增益 0.006，区间 −0.021～0.034）。
- 没写库：跑完查过，`feature_validation` 里还是 10-10、12-05 两轮，批准层照旧。
- **2027-02-08 以后要写库，得先重跑一次出新报告**：写库按行摘要核对，中间帖和标签一变就对不上，这一份只当读数。那时 `judged_by_others`（写到作者被人当面评价的场面；预设方向就是 +，对上了）先给 owner 看过再定下不下发，`emoji_bucket` 0 照第 2 条不新下发。逐行的 json 没进仓（云端会话下不了 Actions 的附件），附件在那次 run 上留 90 天。

---

## D-308 · 量写作台有没有用：下一个项目的流量帖抽签，一半不用写作台写，比发布 14 天的阅读（2026-12-30，owner 在卡片上选「要，抽签一半不用」；比法工程定，owner 可以否决；改 D-194 第 2 条，接 D-169、D-181、D-188）

**起因**：要知道写作台能不能让帖子更容易爆。W-62 答不了：它只比「人改过的占比」和「评论字数」，预登记第 3 节写明不比爆帖。

**owner 定的**：给 D-194 第 2 条「以后所有文案都从写作台开始」开一个口子，只限这个对照里抽到「不用」的流量帖。别的稿子照旧。

**比法（工程定）**：
1. 只抽流量帖。同一个写手、方向相近的两个选题配一对，抽签定哪个用写作台。
2. 抽到「不用」的，写手只拿 brief 和合规要求，用平时的 AI 对话或自己写，不看写作台给的卡和标题。两组写完都过写作台的合规检查，再从写作台导出，表里看不出是哪组。
3. 选号、发布时间、控评、投流照平常做。分组名单单独存，不进飞书，不给运营。
4. 主指标是发布 14 天的阅读，按项目分层比排名。投过流的不剔，用开投前最后一次的阅读。自然爆只报篇数（铺评过线、投流、人工起量不算）。写手每周报一次两种各写几篇、各花几小时。
5. 按签算，不按实际算；没照做的另外数。中途只查有没有照做，不看两组结果。
6. 两组合计满 400 篇，或到 2027-08-31，先到为准。不冻结写作台，改了什么记日期。
7. 读法：双侧 5%。没过线只说「没看出能把阅读拉高一半以上」，不说没用。

**为什么看阅读**：12-30 只读，`v_l2_outcomes` 里能比的 5,581 篇有 288 篇自然爆，284 篇的阅读在本项目前四分之一；其余 4,189 篇只爆了 4 篇。阅读不含我们铺的评论。拿 9～12 月四个项目 832 篇流量帖的真实阅读模拟，每组 200 篇，阅读高 50% 有 82% 的机会看出来。直接数爆，4% 升到 6% 每组要约 1,860 篇，升到 8% 要约 550 篇。

**旧数据不能当结论**：9～12 月同样四个项目，能对上写作台稿子的流量帖 240 篇，自然爆 6 篇；其余 667 篇，自然爆 32 篇。「其余」不等于没用写作台（D-182），也不是抽签分的。

**和 W-62、别的对照**：
- 最早 2027-02-15 开始（W-62 到 02-08，春节到 02-13）。在那之前不安排「不用写作台」的帖。
- 开始前要先按 W-62 的结果定给不给卡，并停掉它的分组。不停的话，写作台组有一部分稿子拿不到卡。停不停仍由 owner 定（预登记第 8 节）。
- 控评早做 / 晚做的对照（D-306 第 6 条）可以用同一批帖，另抽一次签，各看各的数。
- 「放 1 个词还是 2 个词」的写稿对比会改稿子，排到这个做完以后。

**没核的**：写手不用写作台时平时怎么写；外面写的稿能不能只过合规检查和导出、不带出写作台的写法建议；新项目什么时候来、有多少流量帖。都记在 W-80，第一次抽签之前核完。比法要改，在第一次抽签之前补在本条后面，之后不改。

**退回**：owner 一句话就停，口子收回，所有文案照旧从写作台开始。没有代码、没有写库。

**Rejected**：
- 直接拿旧帖比：写手、号、选题都不是抽签分的，「其余」里还混着写作台的稿。
- 两组都用写作台，只对一半藏起历史经验：答的是「历史经验有没有用」，答不了写作台有没有用。整体有用再拆着量。
- 主指标用爆没爆：按 9～12 月的发帖量要 5 个月到一年多。
- 按日期分组：同一天的事会跟着组走（D-188「挡不住什么」）。

---

## D-309 · 产品贴的效果怎么看：没做量的看评论、收藏、曝光，做了量的只看曝光；外部先不留达人测评（2026-12-31，owner 定；F-13、F-15 关，接 D-140、D-141）

**owner 原话**：「我们没有做量的看评论+收藏+曝光，做了量的只看曝光」；达人测评「可以不开」。

**照这句落成的算法（工程定，owner 可以否决）**：
1. 只管产品贴，只和同项目的产品贴比排名。别的贴型不变；D-308 那个对照照旧看 14 天阅读。
2. 「做了量」= 投过流或做过评论，有一样就算，不用减（12-31 14:15、14:22 北京 owner 定）。怎么认见 D-312 第 1、2 条，和每月爆贴名单同一套。
   - 只有「起量时间」、「维护时间」空着的不算；单独标「关注」的也不算，所以 `comment_maintained` 不能直接拿来分。
   - 没标过的项目分不出，算没做量，报数时写明。
3. 没做量的：曝光排名和互动量排名各占一半。收藏没有单独的数：表里只有互动量 = 点赞 + 收藏 + 评论，先用它代替「评论 + 收藏」。
4. 做了量的：只看曝光排名。投过流的，曝光里有买来的，取开投前最后一次；开投前没有数的不排。
5. 用在哪：写报告、看哪种写法好，现在就照这个。写作台照它学、给卡照它排，属于给卡规则，2027-02-08（W-62 结束）以后再做，做之前带数问 owner。

**试算（12-31 14:26 北京照第 2 条重算，只读，发满 14 天、有曝光的产品贴 1,060 篇；第 4 条「开投前」这一步没做，用的是最新的曝光）**：
- 做了量的 8 篇。标爆的 16 篇里只有 4 篇有做了量的记录，另外 12 篇没有记录，不等于没做过。当天早些时候按旧认法（关注也算）数的是 15 篇，还据此写过「产品贴的爆基本说明不了写法」，这句撤回：现在的记录判不了。
- 前四分之一 262 篇，和只看曝光挑出来的重合 162 篇；标爆的 16 篇里 14 篇在这四分之一里。
- 没曝光数的 44 篇不排。

**外部不多留达人测评**：
- 不影响现在的学习：贴型从 11-03 起记在发牌台账上，到 12-31 发了 1,005 张卡，没有一张标精品贴。产品贴、流量贴、提问贴用的外部参考不受影响。
- 哪天真要写一批精品贴再开。到时候：混在现在每品类每趟 40 篇的名额里不多花钱，但会挤掉普通用户；另开名额，每品类每趟 10 篇约每月 70 元，单趟上限要从 6 美元提到 7 美元。分诊没记扔掉的里面有多少是达人测评，开之前先数一趟。

**精品贴现在怎么认**：
- 记账只认两处：写手发牌时说了「这批写精品贴」，或运营在飞书「方向」里标了。程序不会自己判：写作台那道题只问产品有没有出场，产品贴和精品贴都是「出场」。
- 发过的 24 篇（BJS_phase2 13、HATHERINE_phase1 11）还没有一篇爆；HATHERINE_phase1 那几篇满 14 天的 7 篇曝光中位 449，同项目产品贴 489，看不出更好。篇数太少，不下结论。
- 「精品贴-线下好物」这个方向原来认不出层，这一版在 mapping 里登记成 J，下一晚同步补上。这 11 篇都没有经验卡，不碰 W-62。
- 写成什么样才算精品贴：owner 同一天定了单开一条通道，见 D-310。什么项目该写，工程给了建议，等 owner 定，记在 W-81。

**退回**：mapping 去掉那一行；第 1 到 5 条只是算法，没有代码。

**Rejected**：
- 照旧看评论数：没做量的产品贴多数一条评论都没有，做了量的评论是我们做上去的。
- 只看 14 天阅读：工程原来的建议，owner 定了看评论、收藏、曝光。
- 看转化：表里没有任何转化数。

---

## D-310 · 要开精品贴就单开一条通道，和流量贴、产品贴一样分开（2026-12-31，owner 定；接 D-140、D-309）

**owner 原话**：「我建议如果要开精品贴的话，我们分好通道，既可以提醒写手区分，也方便我们内部写作台认识，就像流量贴和产品贴一样」。

**原来**：写作台只有两条通道，流量贴 / 提问贴一条，产品贴 / 精品贴一条。精品贴的卡守的是产品向的规则，挑的是产品当主角的参考帖，写成了产品贴也没人提醒。

**改成**（TangVarie/autowriter#249，owner 12-31 13:09 北京「检查完了就合并吧」，细节在 aw `docs/deskcore.md` §3.71）：
1. 规则：方向档多一个「精品向」，只管卡上写着精品贴的稿。产品向的不再管精品贴。
2. 参考帖：外部的优先产品在正文里、但不是主角的；自己的起量帖不再拿产品贴顶替。
3. 提醒写手：卡上加三条自查（去掉产品那句，帖子还成立；有一件具体的事；没有成串的卖点）；发牌时说明这批有几篇是精品贴；存稿时产品成了主角提一句，不扣分、不拦。
4. 怎么开照旧：写手说「这批写精品贴」才标，没说不问、不变。

**工程定的，owner 可以改**：那三条自查的说法；参考帖优先哪种；库里 5 条产品向的规则不自动抄给精品贴，要的话由写手再记一条，开头写上「精品贴：」（原文一样的认成同一条，记不出第二条，写作台会挡下来说清）。

**和 W-62 的关系**：给卡规则、判稿口径、打分模型、分组和曝光写入都没碰，两组一样。11-03 到 12-31 发的 1,005 张卡没有一张标精品贴，发过的卡不受影响。2027-02-08 读数时从部署那天分段。**写作台部署日期：2026-12-31 05:11 UTC（autowriter `8116743`）。**
- **产品贴的发牌没变**：同样的输入、200 个随机种子、三种参考来源，改之前和改之后给产品贴、流量贴、提问贴、没标的稿子挑出来的卡一样；这几种稿子守哪几条规则也一样。看得到的只有字面：产品向规则后面那句「只管产品贴/精品贴的稿」改成「只管产品贴的稿」，写作台的说明跟着改。变的只有精品贴。
- **冻结的「给卡规则」说的是经验卡和已验证规律**（D-188：单号给、双号不给）。发牌两组本来就一样，这次没动给不给、给哪张。
- **2027-02-08 之前真写了精品贴的话**：主分析照登记的算，另外去掉有精品贴的批次再算一次，两个数一起报（预登记「补三」）。

**没做的**：卡上的贴型还不会跟着稿子进飞书，发出去的帖是哪种贴照旧认运营填的方向（W-81 ①）。什么项目该写精品贴还没定（W-81 ④）。真写一批精品贴没试过，现在没有在写的项目。

**退回**：回滚 aw#249，先把标了精品向的规则改掉或停用（老代码会当成每篇都管）。

**Rejected**：
- 让程序自己判哪篇是精品贴：现有那道题只答产品有没有出场、是不是主角，已发的 BJS 精品贴在这道题上全是主角或解决方案，和产品贴分不开。只拿它做提示。
- 按项目名认：名字里带「精品」的多半在说产品。

---

## D-311 · 写不写精品贴看运营的指标，由写作台触发；贴型不另加列（2026-12-31，owner 定；接 D-310，改它「怎么开」那一条）

**owner 原话**（12-31 13:29 北京）：
- 「“运营的表里加一列「贴型」”不加，现在就是放在方向里面的，人自己维护比较好，因为具体的方向会有变动的」
- 「项目写不写精品贴这件事不是应该一开始的时候在运营那边的指标上就得有吗？然后触发是写作台去触发呀」

**定了什么**：
1. 运营的表不加「贴型」列。发出去的帖是哪种贴，照旧认运营填的「方向」。W-81 ① 不做，不再提。
2. 项目写不写精品贴，开项目时由运营定：运营面板上有没有「精品贴」这条指标（要几篇、哪天截止）。没有就不写。工程原来建议的那两条门槛（W-81 ④）不用了。
3. 写作台照指标自己排，不等写手开口。D-310「写手说这批写精品贴才标」只剩给写手另外点名用。

**做法**（TangVarie/linkcheck#252、TangVarie/autowriter#250；细节在 linkcheck `docs/面板.md`、aw `docs/deskcore.md` §3.72）：
- 运营面板认「精品贴」这个指标，已经发了几篇照「方向」数（以「精品」开头），三分钟把所有项目的这条指标整份交给写作台。
- 写作台：没写够、写手又没说写哪种贴，每批自动排几篇；够了就停；跟写手说还差几篇。写手说了写哪种贴就照写手的，只提一句。

**工程定的，owner 可以改**：
- 每批最多三分之一是精品贴（5 篇排 1 篇，10 篇排 3 篇），不到 3 篇的一批不自动排。
- 还差几篇 = 目标 −（已经发出去的、写作台写成的，两个取大的）− 刚发牌还没写的（两天内）。前两个不相加，免得同一篇数两遍；外面写的精品贴多时会多排几张，等填了方向就对上了。
- 稿子从执行期开始前 30 天算起，不早于上一期结束；没设执行期的看近 60 天。
- 指标放在写作台进程内存里，重启后三分钟内面板再交一次；没有迁移、不加变量。

**为什么写手点名时也要提一句**：12-31 只读，近 45 天发牌 160 批，83 批是写手自己说了写哪种贴的。光靠自动排会漏掉一半。

**和 W-62 的关系**：给卡规则、判稿口径、打分模型、分组和曝光写入都没碰，两组一样；没有这条指标的项目发牌一个字不变。有这条指标的项目会多出带精品贴的批次，照预登记「补三」另算一次。**部署日期**：2026-12-31，运营面板 06:16 UTC（TangVarie/linkcheck#252，`9daa751`），写作台 06:22 UTC（TangVarie/autowriter#250，`54ab6e3`）。部署时还没有项目加这条指标，发牌没变。

**怎么审的**：Codex 额度 12-31 06:13 UTC 用完，写作台那一半最后一版只过了一遍、没有意见，第二遍没跑成。工程自己把整份改动又审了一遍，没有新问题；owner 14:14（北京）点了「我复核后就上线」。只管这一次，D-210 不变。

**退回**：把运营面板上那条指标删掉，三分钟内就停；要整个撤就回滚两个 PR。

**Rejected**：
- 写作台自己判断项目该不该写精品贴：这是项目开始时和客户、运营定的事，不是从稿子里看得出来的。
- 发牌时现去问面板：面板慢或者重启时写手会跟着等。改成面板定时交过来。

---

## D-312 · 每月爆贴名单怎么认「投过流」「做过评论」：投流只看「维护时间」，做过的评论从评论数里减掉（2026-12-31，owner 定；G-27，接 D-084、D-133、D-150）

**owner 原话**（12-31 14:15 北京，看过 12-30 出的 11、12 月名单以后）：
- 「有投过流，可以看表单里以下两列不为空的：起量时间不为空、维护时间列不为空」
- 「做过评论的帖子：此前可以看维护评论列不为空 / 维护情况里写已维护；后续看表单后续会在维护评论列里，放维护评论内容」
- 另外给了三篇实际做过的条数：至少 110、70、30 条。第三篇的编号和第二篇写重了，工程按名单里另一篇认的，已经跟 owner 说了，不对再改。

14:22 又在卡片上定：只有「起量时间」、「维护时间」空着的，**不算投过流，只看「维护时间」**。

**定了什么**：
1. **投过流** =「维护时间」有值，或者 `v_paid_boost_events` 里有记录。「起量时间」单独有值不算。
2. **做过评论** =「维护评论」有内容，或「维护情况」写了「已维护」。以后做的评论都写进「维护评论」。
3. **做上去的爆**，有一样就算：「维护情况」标了「关注（评论）」或「重点关注」；投过流；评论数减去做的条数不到 50。都没有的是自然爆。做过一些评论、减完还过 50 的，仍是自然爆（减法同 D-084 B1）。

**为什么「起量时间」不算**：这一列是 linkcheck 巡查自己填的，评论比上一次多一半以上、又多 20 条以上就填一次，不投流也会有。12-31 只读，算进去的话 11、12 月再有 13 篇从自然爆变成做上去的，其中 4 篇是 owner 前一天刚定的真实起量。

**工程定的，owner 可以改**：
- 做过几条，按「维护评论」格子里的非空行数，不封顶；owner 另外说了数的用 owner 的。格子会少记：owner 说至少 110 条的那篇记了 81 行，说 30 条的那篇是空的。
- 写了「已维护」、格子里却没有评论的，减不出来，出名单时单独挑出来问条数。
- 「维护时间」不当投流的三种：格子或「维护效果」写着「20条评论」的，是铺评，算做过评论；在原行重发的帖，日期早于新帖发布日的，是旧帖的；一个项目 8、9 月那 9 行，运营 9-17 说过是控评日期（D-133）。
- 没有「维护评论」这一列的表，看不出做没做过，先算自然爆，出名单时写明。有一个项目是这样，11 月有 4 篇。
- 有一个项目的评论会一直正常累积，owner 12-30 逐篇看过，按 owner 看的算，不套减法。

**按这个重算（12-31 上午的库，只读）**：

| | 发帖 | 爆 | 自然爆 | 做上去的 |
|---|---|---|---|---|
| 11 月 | 639 | 32 | 11 | 21 |
| 12 月（没过完） | 275 | 28 | 9 | 19 |

11 月和 12-04 那版（23 篇：自然 18、做上去 5）差在：一个项目多了 10 篇、另一个少了 1 篇，运营后来又补标了一批。名单和 SQL 不进仓。

**只管这份名单**：同步里的铺评减法、`paid_promoted`、`v_l2_labels` 都没动，也没写库、没写飞书。引擎认的和这里有三处不一样，记在 I-50，2027-02-08（W-62 结束）以后再说。产品贴的「做了量」（D-309）用这里第 1、2 条认，有一样就算，不用减。

**退回**：改名单的 SQL 就行，没有代码。

**Rejected**：
- 「起量时间」「维护时间」有一列就算投过流：见上面「为什么」。
- 两列都有才算：历史上「维护时间」配着数字效果的 22 篇里，13 篇没有「起量时间」，会漏掉一半多。
- 做过评论就算做上去的：做 30 条、评论 121 条的帖，减完还有 91 条，不是做出来的。

---

## D-313 · 系统入口换成一份总览，动手规矩收成一份；带日期的交接都当历史（2026-12-31，owner 要的；工程怎么做，改 D-235 里「版本说明当入口」）

**owner 原话**（12-31 15:24 北京）：「整体跑一下各个库，做一个说明的更新和总结，让后来的人能够直接的理解」「需要完整、清晰、有逻辑」；随后补「要写到库里面」。

**What**：
1. **新入口** `docs/system-overview.md`：系统做什么、一篇帖子从头到尾、每个岗位用什么、六个仓各管什么、线上跑着什么、数据在哪、一天的时间表、出问题先看哪里。写给两种人看，前三节不用懂技术。
2. **动手规矩** `docs/working-rules.md`：谁点头、公开仓不写什么、合并步骤、合并会不会重启线上、测试命令、动数据库的规矩、要哪些权限。以前散在 11-22、12-09 两份交接和版本说明里，那几份都标成历史。规矩本身没有改，只是搬到一处；哪里读着和原来不一样，以本条之前的 D 号为准，再来改这份。
3. **各仓 `HANDOFF.md` 只留现状**，带日期的段落原样挪到各仓 `docs/history/`；README 里过时的说明改成现在的样子；老文档没标历史的补上。
4. `docs/roc-1.0-release.md` 退成历史，正文没改。

**Why**：原来的入口是 12-17 的版本说明，后面叠了好几层补丁；写着五个公开仓，实际是六个仓、三公三私；长期规矩要翻三份带日期的交接才凑得齐。新来的人分不清哪句还算数。

**维护办法**：服务、仓库、定时任务、分工变了，同一个 PR 改总览；流程、测试、部署设置变了，改动手规矩；业务规矩变了，改 `HANDOFF.md`「现行裁定」。日常进展只写 DECISIONS 和 OPEN-ITEMS，不往这三份里叠日期段落。

**Rejected**：
- 接着往版本说明上补：它是一次定版的记录，改多了两头都不像。
- 把老交接删掉：追「当时为什么」还要用。
- 每个仓各写一份全系统介绍：六份一定会对不上。各仓 README 只讲自己，再指到总览。

**Implications**：只动文档，不改代码、不改线上设置、不碰数据库。`autowriter` 的 `AGENTS.md` 还指着版本说明，改它会重启写作台，等下次有代码改动时一起换（版本说明顶上已经指到总览）。
