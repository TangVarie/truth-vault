# librarian/ · 飞轮 LLM 馆员服务

pull 模型(D-038 / [docs/14](../docs/14-channel2-pull-librarian.md))的**借阅端**:aw / ssll
写稿时按 brief 向馆员借阅匹配的"经验卡"。

```
librarian/
├── clients.py   自包含 Supabase(service_role) / Anthropic 客户端 (便于独立部署 Railway)
├── core.py      选取核心: 取候选 + 缓存 + LLM 按 brief 推理选 3-5 张 + 降级
├── cli.py       命令行测试器 (--dry-run 看 prompt; 真跑连库 + LLM)
├── sample_brief.json   示例 brief
├── app.py       FastAPI 端点 (POST /librarian, GET /health), aw/ssll 调它
└── requirements.txt  服务依赖 (fastapi/uvicorn/supabase/anthropic)
```
> Railway 部署设置(构建、启动、健康检查、重启、路径过滤)在 **Railway 服务设置**里(root 设 repo 根, 让 `librarian` 包可导入)。
> 仓库根不再有 `railway.json`, 也不许加回来(S-27, `scripts/check_system_map.py` 的 G8 会红); Railway 不读的抄本在 [`docs/railway-service-settings.json`](../docs/railway-service-settings.json)。

## 流程 (core.librarian_select)

1. 取【整架】(`v_flywheel_lesson_cards`, 按 rank_score, 上限 1000; 10-08 实查 306 张)。**空库 → 返回 `[]`**(消费方降级到自有正例)。
   出处帖在飞书里删了满 36 小时的卡在这里拿掉(D-154, 默认开); 回流闸开着时(D-151, 默认关)被闸挡下的卡也在这里拿掉。
2. 算 `library_version` = f(整架候选数, max(curated_at), 月份桶, 每张卡的摘要(id / 档位 / 伪爆标记 / curated_at / 摘录的 sha)[, gate2_run]) → 算 `cache_key`。
3. **同一个 `cache_key` 已经有一次在选 → 等它,拿同一份结果**(AU-F09 在飞合并;进程内,最多等 75 秒,等不到就自己选)。
   **命中缓存 → 直接返回**(跳过 LLM)。
4. 未命中 → **预筛 `shortlist()`(D-088)**: 按 brief 的项目级字段打贴题分(同品牌 +3 · 同品类 +2 · 人群词 +1)挑 ≤24 张,
   rank 全局前 8 张无条件保留(跨主题迁移要有料); 只看项目级字段、不看本次 delta(同项目内候选块稳定, prompt cache 才命中);
   D-191 起本品牌卡不到 12 张、认出了品类时, 同品类 (公司别的客户) 的卡先补到 12 - 本品牌卡数 张 (见下面「品类分层」)
   → LLM 按 brief 推理选 3-5 张(两句批注各 ≤30 字, `max_tokens` 封顶 3000: D-088 定的 1000, 12-01 抬到 3000, 默认模型的思考也占这个数)→ 校验 id 在候选内、同一张卡只留一遍(F14a)→ 富集卡内容 → 写缓存。
   **LLM 失败 → 返回 `[]`**(绝不阻塞写稿; 飞轮是增强项)。12-01 起降级那行日志带分类 (parse_empty / parse_prose / max_tokens /
   refusal / other) 和回包形状 (停止原因、输出 token、各类块几个、text 长度; 不带回包文字), `/health` 的 `select.degraded` 按分类计数。
   回包整段不是 JSON 时取带 `selected` 列表的完整 JSON 对象 (前面多一段话也认), 只认恰好一个、列表不空的; 两个不一样的
   (草稿 + 最终、先引了个空的) / 只有空列表 / 截断的半截仍算失败 (空列表要是算 no_match 会进缓存)。
   `LIBRARIAN_THINKING` 不设 = 请求和以前一样; 设了才发 thinking 字段, 被 400 一次就本进程不再发、不在请求里重发
   (开了 prompt cache 也不走 cache_control 降级那一发; 默认模型不收 `disabled`, 关思考用 `between_tools`; core.py「降级分类」)。

> 为什么要预筛(D-088): 之前 fetch 前 50 张按 rank 硬切整批喂 LLM —— 品牌自己的卡常常不在前 50 里;
> 冷路径 24 个样本 p50 49s / p95 79s, 7 次超过写作台 60s 的等待, 耗时大头是模型【写】的那几百 token 走中转站
> (选 0 张的两次只用 3s / 11s)。所以卡给得更贴、字写得更少。守卫: `scripts/check_librarian_shortlist.py`。

**两层省钱(应用 autowriter 同款策略)**:
- **结果缓存**(上面 step 3, `flywheel_librarian_cache`):挡"完全相同的请求"(同 brief + 同 library_version),直接复用上次精选、**整次跳过 LLM**。
- **Anthropic prompt caching**(`cache_control: ephemeral`):候选卡库 + 项目 system_prompt 作为缓存 system 块,挡"同库不同 brief"的请求 —— 只重算 delta 部分,大前缀缓存命中省 ~90%。
- LLM 调用支持**中转站**(`ANTHROPIC_BASE_URL`,同 autowriter `clients.get_anthropic_client` 约定);重试覆盖 429/502/503/529(中转站常见 overloaded)。
- **备用中转站**(可选, D-148):`ANTHROPIC_BASE_URL_BACKUP` + `ANTHROPIC_API_KEY_BACKUP` 都配了才启用。每次尝试先打主站
  (只给一次机会、限时 22 秒, `RELAY_PRIMARY_TIMEOUT_S` 可改, 超过 40 按 40), 超时 / 连不上 / 429 / 5xx / 401-404 → 这次改打备用站; 主站连续
  2 次失败 → 熔断 20 分钟直接走备用站 (「成功但慢 >25 秒」那条在 22 秒限时下用不上)。`RELAY_FORCE=backup` / `primary` 手动切。
  `/health` 的 `relay` 块带模式、熔断状态和本进程计数 (`relay_counts`), 不出地址或 key。运行手册:
  `docs/12-daily-sync-troubleshooting.md`「备用中转站 (D-148)」。
- **时限**(AU-F09, `clients.py`):SDK 一律 `max_retries=0`, 重试只留 `call_anthropic` 自己那一层 (最多 3 次, 退避 2 / 4 秒);
  单次调用限时 45 秒 (配了备用站时主站 22 秒); 整轮 (各次尝试 + 切备用站 + 退避) 最多 60 秒, 每次调用的限时再按整轮剩下的
  时间收紧。最坏: 主站挂住 22 秒 → 备用站正常约 15 秒 ≈ 37 秒拿到卡; 两边都挂住 → 第 60 秒降级返回 `[]`。60 秒不能再低:
  写作台 `open_project` 起的借阅在后台等满 60 秒, 慢的那次也要写进缓存, 接着来的 `borrow_lessons` 才拿得到。
  `/health` 的 `select` 块回显现在生效的三个时限和在飞合并的计数。三条边界:
  - 限时都按「没有新字节」算 (httpx 按每次读计), 不是墙上时钟。中转站挂着不出字节时上面的数成立 (线上见到的就是这种);
    中转站一直滴保活字节的话不封顶, 一次调用和整轮都可以超过, 等同一个请求的人到 75 秒 (`MERGE_WAIT_S`) 自己去选。
  - 主站本来会在 22-30 秒答完的那种 (线上 10 月中到 11-12 见过 3 次: 11-01 25.5 秒、11-05 28.7 秒、11-11 22.7 秒) 也在
    22 秒被切到备用站, 约 37 秒才拿到卡 (原来 26-29 秒), 写作台那次 `borrow_lessons` 可能等不到 (缓存照样写进去), 被切的
    那次主站可能照样计费。要保这种就把 `RELAY_PRIMARY_TIMEOUT_S` 调到 30, 代价是主站挂住时回到约 45 秒。
  - `RELAY_PRIMARY_TIMEOUT_S` 超过 40 按 40 (整轮 60 秒 - 2 × 10 秒): 再高的话快失败不再重试、缓存块降级不做、备用站
    剩不下一次冷选卡的时间。`/health` 回显的是按 40 封过的值。

## 本地测试

```bash
# 前置: schemas/notes_v1_4 + notes_v1_5 已 apply 到目标库
export SUPABASE_URL=... SUPABASE_SERVICE_ROLE_KEY=...   # service_role
# 只看 prompt + cache_key (不调 LLM):
python -m librarian.cli --brief librarian/sample_brief.json --dry-run
# 真跑 (需 ANTHROPIC_API_KEY):
export ANTHROPIC_API_KEY=...
python -m librarian.cli --brief librarian/sample_brief.json
```

> 当前书架有 **1 张卡**:WTG 那条「参考」(`WTG_phase1_recvk9VPCTNG1b`)。它 synthetic=true
> 但 tier=参考 → 放行(synthetic 只挡爆/大爆;参考是人工内容判断、与指标真假无关,Session #15;
> 卡带 `synthetic` 标记,馆员 `_render_cards` 会提示"指标未验证")。`is_curated=false`,馆员用
> essence + excerpt 兜底,下次策展 pass 补 hook/structure 等 4 字段。真·爆款进库后书架扩充。

## 与"策展员"的区别

- **策展员**(`prompts/flywheel_curator.md` + `scripts/curate_flywheel_lessons.py`):入库时把**单条**爆款提炼成一张经验卡。
- **馆员**(`prompts/flywheel_librarian.md` + 本目录):写稿时从**多张**卡里**按 brief 推理选取**。

## 部署 (Railway)

构建、启动、健康检查、重启策略、路径过滤都在 Railway 服务设置里, 值照 `docs/railway-service-settings.json` 填
(改设置先改 Railway, 再改这份, 用 get-service-config 读回核对);在 Railway 建一个 service、root 指 repo 根、设环境变量
(`SUPABASE_URL` / `SUPABASE_SERVICE_ROLE_KEY` / `ANTHROPIC_API_KEY` / **`ANTHROPIC_BASE_URL`**
(中转站/第三方网关, 可选, 不设走官方) / `FLYWHEEL_LIBRARIAN_MODEL`(见下方⚠️) /
**`LIBRARIAN_API_KEY`** / 可选的备用中转站 `ANTHROPIC_BASE_URL_BACKUP` + `ANTHROPIC_API_KEY_BACKUP` 与 `RELAY_FORCE`
(D-148, 见上))即可。healthcheck 走 `/health`。

> ⚠️ **`LIBRARIAN_API_KEY` 从"建议设"变成"必须设"**(2026-08-26,跨库审计 SUP-001)。
> 不设的话服务照常起、`/health` 照常 200,但**所有业务请求一律 401** ——
> 因为它持 service-role 客户端读 lesson cards、且每次 miss 都打一次 LLM,
> 漏配一个 secret 就等于把这两样交给公网,而漏配**没有任何症状**。
> 本地开发要免鉴权,显式设 `LIBRARIAN_ALLOW_ANONYMOUS=1`(别设进 Railway);
> 当前处于哪一态看 `/health` 的 `auth.mode`。

> ⚠️ **模型 env 名各服务不同(2026-06-04 踩过的坑)**:馆员读 **`FLYWHEEL_LIBRARIAN_MODEL`**(默认
> `claude-sonnet-5-5`),而 worker 读 `ESSENCE_MODEL`、autowriter 读 `CLAUDE_MODEL` —— **三个名字都不一样**。
> 如果你的中转站通道**不 serve 默认的 `claude-sonnet-5-5`**,却只给 worker/aw 设了能跑通的模型、忘了给馆员
> 设 `FLYWHEEL_LIBRARIAN_MODEL`,馆员每次调用都会失败、**降级成 `{"selected":[]}`**(且 `flywheel_librarian_cache`
> 一直 0,从外面 200 看不出错)。**换通道模型时,三个服务的模型 env 都要设成通道认的那个名字。**

调用(消费方):
```
POST /librarian   header: X-Librarian-Key: <key>   body: <brief JSON>
→ {"selected": [ {source_note_id, why_relevant, borrow_what, hook_type, structure, excerpt, ...}, ... ]}
```

## 出处帖已经删了的卡不借（D-154 第 8 条，默认开，合并就生效）

运营在飞书里删掉一篇帖（下架、合规撤稿），它在 TV 里的档位不变，所以它的经验卡以前一直在书架上、一直借得出去（D-103 当时定的是只报不删）。owner 11-15 定了：删了的帖不该再当参考，也不该要人去看视图。馆员在整架取回之后、回流闸之前把这些卡拿掉（`core._drop_vanished`）。

- **哪些帖算**：在 `truth_vault.v_notes_vanished` 里，而且缺席满 36 小时（`core.VANISHED_GRACE_S`）：本项目最近一轮扫描的时刻 `latest_seen_at` 比这篇最后被看到的时刻 `last_seen_at` 晚至少 36 小时。和写作台降差异、回流闸记 `withdrawn` 用的是同一条。还在宽限里的照借：TV 一次同步写坏，活着的帖只会短暂进视图。两个时刻有一个读不懂的也照借。`notes_v1_25` 跑没跑读法一样（这三列两版视图都有）。
- **默认开**，不需要设环境变量；`LIBRARIAN_VANISHED_FILTER=0` 可以关掉。关着的时候视图一次都不读。
- **10 分钟读一次**（进程内），整张视图一次读完；在后台线程里读，借阅最多等 4 秒，等不到用上一次读成的名单。读失败沿用上一次读成的名单，一次都没读成过就不筛；库里没有这张视图（新库）不算故障，也不筛。绝不往借阅里抛。
- **品牌保底**（和回流闸同一条）：一个品牌的卡全在名单里 → 这个品牌的卡全留，`/health` 里记一笔。36 小时挡不住「连着几晚没扫成、接着一次扫坏了」，那时一个项目的帖会一起进名单，保底让这个品牌照样有卡可借。
- **先于回流闸**：两个筛子各自保底，先拿删了的、再过闸。
- **`/health` 的 `select.vanished`**（只有布尔、整数和 `null`）：`on` 开没开、`read_ok` / `read_errors` 上次读视图成没成 / 累计读失败和没等到的次数、`view` 视图在不在、`long_gone` / `in_grace` 视图里满 36 小时 / 还在宽限里的篇数、`dropped` 最近一次筛书架拿掉几张卡、`brands_kept` 保底留了几个品牌、`read_age_s` 上次读视图是多少秒前。
- 已经推去三省六部的样本是另一头撤的（`scripts/sync_truth_vault_baokuan_to_sanshengliubu.py` 的 C 路，一轮最多 5 篇）。note 本身不删。D-217 起这个脚本不再跑（通道 1 停推、夜跑里没有这一步），那张表里已有的样本也不再自动撤。
- 守卫：`scripts/check_librarian_shortlist.py` §12、`scripts/check_vanished_notes.py` §2b。

## 版本串摘要卡面（D-154，评审 D2）

`library_version` 原来只摘要候选的 id 集合：一张卡还在书架上、没重策展，但档位改了、伪爆标记变了、或者摘录的那段正文改了，版本串不变，缓存里那张旧卡继续被借出去。现在每张卡摘要的是 id、档位、伪爆标记、`curated_at`、摘录的 sha（`core._card_digest`），卡面一变缓存键就换。排序分和批注不进摘要（排序分每天连续重排）。上线后每个（项目，brief）冷选一次。守卫：`check_librarian_shortlist.py` §12 ⑨。

## 回流闸（D-151，已做、开关关着）

写作台每晚 tv-sync 的最后一步给映射项目里每篇发出去的帖分一次类，记在 `autowriter.tv_note_links` 的 `gate` / `gate_reasons` 上（aw 迁移 020；分类那一半在 TangVarie/autowriter）。馆员可以在整架取回之后、算版本串和预筛之前，把出处帖「不能学」的卡拿掉（`core._drop_gated`）。

- **默认关**：`core.RETURN_GATE_DEFAULT = False`。要开就是改这一行的一个 PR（写作台那头的类别数连着三晚对得上之后，OPEN-ITEMS F-17）。环境变量 `LIBRARIAN_RETURN_GATE` 可以盖过代码默认，但不需要设。关着的时候 `autowriter.tv_note_links` 一次都不读，候选、版本串、缓存键、给模型的 prompt 和以前一字不差。回包不在这句话里：下一节的投流标注不看这个开关，回包的卡多一个 `paid_boost`，投过流的卡 `why_it_worked` 前面多一句，为这个每 10 分钟读两次 TV。
- **挡卡的原因只有五个**（`core.CARD_BLOCKING_REASONS`）：`withdrawn`（飞书里删了）、`hold`（没发布时间 / 排期在后面 / 正文还是空的 / 伪爆，都是「还没到齐」；细项在 `gate_reasons.hold` 里，馆员不看细项，哪种都挡。发出去的短帖有字就不是 `hold`：11-12 复审后写作台那头改的，最初按「正文不到 50 字」搁置，书架上 13 张爆 / 大爆的卡会一直借不出去）、`risk`（风控）、`efficacy`（功效承诺）、`unsure`（功效题还没答）。**只有 `not_clean`（投流标记 / 铺评工单 / 投流事件）的卡照借**：D-133 第 1 条定的是投流证据链不动书架；owner 11-12 定了这种卡照借、卡上写明（D-151 第 13 条，F-16 关），那一句由下一节加，和这个闸的开关无关。
- **没有结论一律留**：四列不在（020 没跑）、这篇没有对账行（没映射写作台的项目）、这一行还没分过类、`gate_reasons` 读不懂（只认 `{"reasons": [名字, …]}`）。
- **10 分钟读一次**（进程内），不是每次借阅都读；读失败沿用上一次读成的结论，一次都没读成过就不筛。绝不往借阅里抛。
- **品牌保底**：筛完某个品牌的卡一张不剩 → 这个品牌的卡全留，`/health` 里记一笔。
- **`/health` 的 `select.return_gate`**（只有布尔、整数和 `null`）：`on` 开没开、`read_ok` / `read_errors` 上次读库成没成、`columns` 那两列在不在、`verdicts` / `unreadable` 书架里有结论 / 读不懂的行数、`would_drop` 最近一次筛书架拿掉几张、`brands_kept` 保底留了几个品牌、`read_age_s` 上次读库是多少秒前。
- 版本串（`library_version`）不用改：它本来就摘要了书架上的每张卡，一张卡被挡或放回来，缓存键自己换。
- 守卫：`scripts/check_librarian_shortlist.py` §10（开和关两种状态都跑）。

## 出处帖投过流的卡照借，回包的卡上写明（D-151 第 13 条，不设开关，合并就生效）

owner 11-12 定的：投流起量的帖就直说是投流起量的，让运营自己判断。馆员不藏、不拿掉这种卡，回给消费方的卡上多一句，两种写法，按记录撑得住的写：

> 注意: 这篇是投流起量的, 数据不全是内容带来的, 借不借由你判断　（`core.PAID_BOOST_LINE`：投流事件里起量时间落在投流日到之后 7 天里的）
>
> 注意: 这篇投过流, 数据不全是内容带来的, 借不借由你判断　（`core.PAID_BOOSTED_LINE`：其余的，只知道投过流）

- **哪些帖算**：`data_quality_flags.paid_promoted` 为真，或者在 `truth_vault.v_paid_boost_events` 里（D-133；投了流、没标 `paid_promoted` 的也在里面）。和写作台 `priors.is_clean` 投流那一半是同一批帖。只看 TV 自己的数，不读回流闸那四列：迁移 020 跑没跑、回流闸开没开都一样。铺评工单不在这一条里（那是评论是铺的；这种爆 / 大爆本来就不上书架）。
- **哪种写法**：「投流起量的」是 owner 的原话，只给记录撑得住的卡：事件视图的 `takeoff_vs_window = 'in_window'`（起量日在投流日到之后 7 天里）。这说的是时间，不是归因（D-133 第 1 条「不做因果归因」没动）。只有 `paid_promoted` 标记、没有投流日期的，起量在投流窗口之外的，没填起量时间的，只写「投过流」。11-12 只读书架上 20 张：前一种 10 张，后一种 10 张（只有标记 7、事件里没填起量时间 2、起量在投流 16 天之后 1）。
- **只给人看，选卡的模型看不到**（11-12 复审后改的；最初候选卡上也有这一句、任务说明里也有一句）：候选卡上没有任何记号，任务说明里没有这件事，所以这一步的 prompt、候选、缓存键、选哪几张都不因为投流变（对着 `9a2c708` 的 prompt 逐字比过）。原因：owner 把判断留给运营；这 20 张卡占书架 6%、占借出去的内部卡 32%，选卡模型要是看得到、自己绕开，运营就再也见不到它们，等于藏了，也等于让投流证据链动了借出去的卡（D-133 第 1 条）。
- **回给消费方的卡**：都带 `paid_boost`（`true` = 出处帖投过流；`false` = 没有 `paid_promoted` 标记、也不在投流事件里，而且这两路 1 小时内都读成过，外部参考卡一律 `false`；`null` = 不知道：有一路没读成过，或者上次读成已经是 1 小时以前）。`true` 的卡那一句写在 `why_it_worked` 的最前面，原来的内容接在后面（原来是空的就只有这一句）。放这个字段是因为两条消费路径都原样带它（写作台把整张卡交给模型；常规生成那条只渲染认得的几个字段）；不放 `excerpt`，那一段会被截。**`false` 不等于「查过、没投过流」**：进了隔离视图（标记认不出、日期和效果配不上）而既没标记也没事件的帖也是 `false`，和写作台的干净尺子一样不把它当投流（11-12 书架上 1 张）。
- **到没到写手眼前**：这一句到的是写作台的模型。写作台的协议和工具说明还没教模型把它转告写手（OPEN-ITEMS W-54），在那之前写手看不看得到没有保证。
- **不进缓存**：缓存行里的卡不带这一句，每次回包时按当下读到的那批帖现加（`core._label_paid`；命中缓存的、新选的、并到在飞那次上的都一样）。以前写的缓存行照样带，今晚新认出来的投流帖今晚就标上；`library_version` 和缓存键没改。
- **读数**：一次两个请求（标了 `paid_promoted` 的帖、投流事件），在后台线程里读，不占锁。读成了 10 分钟内不重读；有一路失败，60 秒后重读。借阅一进来就让它读起来，回包前最多等到这次读开始后的 4 秒（冷路径上它和选卡的模型调用同时跑），等不到就用手上那份、记一笔，线程读完自己写回（supabase 客户端默认 120 秒超时，不能在借阅的路上干等）。哪一路读失败就沿用它上一次读成的那份（在里面的帖照标）；上次读成已经是 1 小时以前，不在里面的卡是 `null`，不再说 `false`。两路都从来没读成过，卡照常借出去、都不带这一句。绝不往借阅里抛。
- **`/health` 的 `select.paid_boost`**（只有布尔、整数和 `null`，重启清零）：`read_ok` 上次两路都读成没有、`read_errors` 累计读失败的路数加上回包前没等到的次数（涨了 = 有卡在不带这一句地借出去，或者用的是旧的那批帖）、`flagged` / `events` 两路各读到几篇、`window` 事件里起量在投流窗口内的几篇、`lent` / `labelled` 累计回了几张内部卡、其中标了几张、`read_age_s` 上次去读是多少秒前。
- **谁在看**：`/health` 没有脚本去拉（TV 的夜跑不知道馆员的地址）。夜跑的借阅流量灯（`scripts/check_librarian_traffic.py`）每晚用夜跑的钥匙把这两路照样读一遍，读不到就打 `::warning`（视图被迁移改了名、权限这一类，馆员多半也读不到）；同一段印近 7 天新借给写作台的内部卡里出处帖投过流的占几成，和 11-12 的基线（165 张里 52 张，32%）并排，只印不判。馆员进程自己读不到而夜跑读得到的情况这盏灯看不出，周检时手看 `/health`。
- 11-12 只读：书架 321 张里 20 张会带这一句（爆 8、大爆 12，6 个品牌）；馆员缓存 38 次借卡的 165 张内部卡里 52 张（26 次）。
- 守卫：`scripts/check_librarian_shortlist.py` §11（夜跑那一段也在这里测）；`/health` 那一块在 `scripts/check_relay_failover.py`。

## 品类分层和别的客户的卡只借结构（D-191，owner 12-01；`librarian/tiers.py`）

owner 12-01：「允许，只借结构、不借原文，反正我们尽量加速一个新项目的成熟速度，从一个有基础的地方去发展出属于自己项目的特色，既不要每次从零开始也不要每个项目都长成一样没有自己的特点」。

- **认品类**（`tiers.resolve_category`）：`map`（写作台项目 → `autowriter.tv_project_map` → `truth_vault.projects.category`）> `card`（预留：写作台的项目情境卡落地后从卡上来，今天恒为空）> `own`（书架上本品牌的卡的品类）> `ext`（品牌登记的外部品类经 `prompts/external_shelf_v1.json` 的 `internal_category` 换成 TV 品类词，对上的外部品类全部换得出来、只换出一个才算）> `word`（项目级文本里只有一个受控词表的品类词）> `none`。每一步都是恰好一个品类才算；「其他」在哪一步都不算（评审 12-01）。brief 契约一个键都不加。
- **哪些卡算本品牌**（`tiers.own_brands`）：有映射的项目 = 卡的品牌和映射到的 TV 项目的品牌是同一个词（不是包含；书架卡的品牌就是它 TV 项目的品牌）；没映射的 = 卡的品牌出现在 brief 的品牌 / 项目名里（老预筛同品牌 +3 的口径）。评审 12-01：后一条遇到项目名里提到别的客户（「新牌对标乙牌」）或者品牌是别的客户品牌的加长版（「乙牌课堂」）会把别的客户的卡当成本品牌、原文整段借出去，有映射就不靠它；没映射的项目只剩这条（W-69 ② 建映射之后就没有了）。12-01 只读：31 个有映射的写作台项目两种认法认出的本品牌一模一样。
- **预筛分层**（`tiers.shortlist_tiered`）：本品牌卡 `n_own` 张时，同品类（公司别的客户的）卡至多 `q = max(0, 12 - n_own)` 张。rank 前 8 照旧无条件在 → 本品牌的卡全进 → 同品类补到 `q` 张（同一个外部品类里登记的品牌先、人群词其次、再按 rank）→ 剩下的位子按（人群词，rank）从不是同品类的卡里补。`q = 0`、认不出品类、开关关着 → 原样走老预筛（`core._shortlist_legacy`），一个字节都不差。
- **prompt**（分层开着时）：内部卡卡头第二格写关系（本品牌 / 同品类 / 别的品类；品类认不出时写「别的客户」）不写品牌；不是本品牌的卡四个字段切原句、遮名字，摘要照给但遮名字（馆员挑题材要看）；任务说明多三句（`core.TIERS_INSTR`）。
- **只借结构**（不设开关，回包前、投流那一句之前做；`tiers.structure_only`）：不是本品牌的内部卡 `excerpt = null`；四个结构字段和两句批注里，和这张卡原文逐字相同的 ≥10 字、引号里 ≥8 字的一段换成「…」，词表里的品牌 / 产品名换成某品牌 / 某产品。词表 = TV 项目的品牌 + 产品（按 ，,、/；;+&|（）() 和空白拆开，留 2 个字以上的）、外部书架登记的品牌、`mask_terms`、书架上卡的品牌；品类词和不到 2 个字的不进；这次项目自己的词不遮（有映射的项目只认映射到的 TV 项目的词，brief 的字里提到的别的客户照遮）；本品牌的名字里含着别的客户的名字（「乙牌课堂」⊃「乙牌」）时，整段落在本品牌词里的命中不遮、不算批注带了别的客户（评审 12-08，`tiers.Lex`），盖过本品牌词的更长的别家词照遮。**词表不冻结、不进缓存键**。批注带别的客户的名字、或者和【这次给馆员看的那一摞里任何一张】别的客户的内部卡的原文有逐字 ≥10 字的，整句丢（`core.clean_note`；评审 12-01：只和批注挂的那张卡比，抄另一张卡的摘要就漏过去了；挂在本品牌的卡、外部卡上的批注也比）。外部参考卡（D-140 那条路）回包时原样。本品牌的卡原文和四个字段原样，批注里别的客户的原文切掉、名字遮掉（部署前的缓存行的批注没过滤过），缺 `rel` 那几个键的补上。进缓存的那一行已经是只借结构的样子，回包时**按内存里的书架再算一遍**关系（不信缓存行写的 `rel`；不在书架上的卡算别的客户），所以开关关掉命中部署前的缓存行时，本品牌的卡照样带原文、别人的照样不带。这一步自己出错 → 每一行内部卡都拿掉原文、照别的客户的卡切 / 遮（再出错就把那几个字段整个拿掉）。
- **回包行多四个键**：`rel`（own / same / other；外部卡是 same）、`category`、`provenance`（固定的几句、不带品牌，例如「同品类·公司别的客户的帖·只借结构，不提品牌」）、`structure_only`。部署前的缓存行回包时也补上（内容不动）。
- **版本串**：分层开着时末尾加 `:ct1.{src}.{q}.{sha6}`（sha6 摘要品类词、细分品类的品牌和本品牌：映射改到另一个品牌时缓存键跟着换）；关着不带，和部署前一字不差。上线当晚每个（项目，brief）冷选一次。
- **后台读数**：`truth_vault.projects`、`autowriter.tv_project_map` 两张小表，借阅一进来就在后台线程里读，认品类之前最多等 4 秒；读成了 10 分钟不重读，有一张读失败 60 秒后重读、沿用上一次读成的；从没读成过 → `map` 跳过、词表只有书架和配置里的品牌（产品名遮不了）。不在锁里做网络请求，绝不往借阅里抛。
- **开关** `LIBRARIAN_CATEGORY_TIERS`：默认开；`0` / `off` 只关分层（预筛、prompt、版本串回到部署前），只借结构照常。回滚它或者 revert 都算 W-62 的部署日。
- **`/health` 的 `select.tiers`**（只有布尔、整数和 `null`）：`on`、`rev`、`read_ok` / `read_errors` / `read_age_s`、`tv_projects`、`mapped_projects`、`lexicon_terms`、`lexicon_digest`（词表 sha256 前 6 位转成整数，只用来比两天是不是同一份）、`alias_mismatch`（`internal_category` 和数据推出来的不一致几行，上线第二天看它是 0）、`alias_bad`、`src`（各来源认出几次）、`base_stage`（几次是底子期：q > 0 且认出了品类）、`lent`（回包按关系各几张）、`withheld`（回包时还带着原文、在这里拿掉的）、`notes_dropped`。
- **夜跑**（`scripts/check_librarian_traffic.py`，只印不判）：近 7 天写作台缓存行里带 `:ct` 后缀的，按关系数借出去的内部卡、同品类占几成，每个项目一行（只印 sha256 前 6 位）；底子期项目借了 3 次以上一张同品类都没借到、或者缓存里不是本品牌的卡带着原文 → `::warning`。
- 守卫：`scripts/check_librarian_shortlist.py` §13（反证 71 条 + `check_external_shelf.py` §10 的 5 条，见两个文件头）；`internal_category` 的词表对齐在 `scripts/check_external_shelf.py` §10；`/health` 那一块在 `scripts/check_relay_failover.py`。

## 待办

- 前置:`schemas/notes_v1_4` + `notes_v1_5` apply 到 prod(否则视图/表不存在)。
- 接入消费方:autowriter([R-032](../docs/10-sister-repo-followups.md#r-032))、sanshengliubu([R-033](../docs/10-sister-repo-followups.md#r-033))——写稿前调本服务、把 selected 注入 prompt。
