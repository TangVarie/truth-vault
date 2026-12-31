# docs/15 · autowriter 接入"飞轮馆员"接入说明(R-032)

> **历史（12-31 标）。** 6 月给当时的网页工作台写的接入说明，那份工作台的代码删了（D-262）。写作台现在怎么借卡，看 autowriter 的 `docs/deskcore.md` 和 `deskcore/librarian_client.py`；接口本身以 `librarian/README.md` 为准。

**面向**: autowriter 仓的维护者。
**目标**: 让 autowriter 写稿时,向 TV 的 **LLM 馆员服务**借阅匹配的"真实爆款经验",注入 system prompt —— 即 pull 模型(D-038 / [docs/14](14-channel2-pull-librarian.md))的消费侧。
**背景**: 通道2 已从 push(TV 预先把爆款塞进 `autowriter.items`)改为 pull(TV 当图书馆,aw 写稿时按 brief 来借)。TV 侧已全部建好 + 馆员服务**已上线 Railway**。aw 这边要做的就一件:**调一次 HTTP + 把返回注入 prompt**。

---

## 0. 馆员服务契约(TV 侧已交付、已上线)

```
POST  {LIBRARIAN_URL}/librarian
  header:  X-Librarian-Key: <内部 key>
  body (brief, JSON):
    { "consumer": "autowriter",
      "project_id":  "<aw 项目 id/名>",
      # —— 项目级稳定字段(馆员会 prompt-cache 这部分)——
      "brand": "...", "project_name": "...",
      "system_prompt": "...", "system_prompt_tone": "...",
      "system_prompt_exec": "...", "tactics": "...", "calibration_notes": "...",
      # —— 本次 batch 的 delta ——
      "tactic": "...", "key_messages": "...", "target_audience": "...", "tone": "...",
      "extra_instructions": "...", "draft_topic": "..."(可选) }

→ 200  { "selected": [
    { "source_note_id": "...", "why_relevant": "...", "borrow_what": "...",
      "tier": "爆|大爆|参考", "hook_type": "...", "structure": "...",
      "why_it_worked": "...", "transferable_tactic": "...", "excerpt": "..." }, ...(0-5 条) ] }
```

- **空库 / 馆员内部出错 → `{"selected": []}`**(不是 500)。所以 aw 永远拿得到一个可用结构,`[]` 就当"这次没飞轮料"处理。
- **P4 起（D-116，2026-10-16）**：响应多一个 `patterns`（这次下发的闸二已验证规律：id / label / instruction / evidence），选中的卡多一个 `validated_hits`。只有 brief 显式带 `explore` 才参与：`false` 是规律臂，`true` 是探索臂（写作台 15% 的对照批次），两样都是空的；不带这个键就和以前一样，不下发。不认这两个字段的老消费方不受影响。细节见 `prompts/flywheel_librarian.md` 末节。
- **D-117 起（2026-10-16）**：显式带 `explore` 的请求，如果项目品牌在外部参考书架登记的品类里，候选里多几张别家同品类的「外部参考」卡，选中最多 2 张。选中的卡多一个 `external`（true = 外部参考卡，id 是 `ext:` 开头，没有品牌，只借结构不抄内容）。不带 `explore` 的老消费方不受影响。细节见 `prompts/flywheel_librarian.md`「外部参考书架」。
- **D-138 起**：外部卡按「最近涨得快」上架（发出 3–90 天、评论 ≥20、日均评论不低于同品类中位数），选中至少 1 张、最多 2 张：模型一张没挑时系统补一张，那一行带 `forced: true`（D-138 时家居家电 / 个护 / 藻油不补；D-140 起都补，见下一条）。外部卡另带 `posted_days_ago`（现在发出几天）、`age_at_scrape_days`（抓到时发出几天）、`comments_per_day`（抓到时每天几条评论，是在 `age_at_scrape_days` 那个时候量的，别拿 `posted_days_ago` 去乘）、`fq`（结构题答案）；`why_it_worked` 只写抓取那一刻的数；`structure` 是结构题的一句人话。所有选中卡的 `excerpt` 最长 600 字。老字段都没变。
- **D-140 起**：外部卡的 `excerpt` 里别家品牌 / 产品名已经换成「某品牌」/「某产品」（夜跑模型只列名字、代码核过逐字出现才换，别的字不动）；还没列过遮挡词的外部卡 `excerpt` 是空串、只有 `structure`，这种卡不会被补（`forced` 只补遮过的）。8 个品类都补。Jev 功效题答「是」或没答的外部帖不上架。
- **D-151 第 13 条起（2026-11-12）**：选中的卡都多一个 `paid_boost`：`true` = 出处帖投过流（TV 的 `paid_promoted` 标记或投流事件，和 `priors.is_clean` 投流那一半同一批帖）；`false` = 没有 `paid_promoted` 标记、也不在投流事件里，而且馆员这两路 1 小时内都读成过（外部卡一律 `false`；隔离视图里认不出、配不上的标记不算投流，这种帖也是 `false`，11-12 书架上 1 张，所以 `false` 不等于「查过、没投过流」）；`null` = 不知道（有一路没读成过，或者馆员手上那份名单超过 1 小时没更新）。`true` 的卡 `why_it_worked` 最前面多一句，原来的内容接在后面：投流事件里起量时间落在投流日到之后 7 天里的是「注意: 这篇是投流起量的, 数据不全是内容带来的, 借不借由你判断」，其余的（只有标记没有投流日期、起量在窗口之外、没填起量时间）是「注意: 这篇投过流, 数据不全是内容带来的, 借不借由你判断」。卡照借、不少给：owner 11-12 定的是写明、让运营自己判断；选卡那一步看不到这件事，选哪几张不因为它变。老字段的名字和别的内容都没变；只渲染老字段的消费方（`memory.render_flywheel_block`）在「为何有效」那一行带得出这一句。**这一句现在到的是消费方的模型**：写作台的协议和工具说明还没教模型把它转告写手（TV OPEN-ITEMS W-54），在那之前写手看不看得到没有保证。
- **D-141 起**：外部卡多一个 `product_in_body`（true = 正文里把产品当主角 / 解决方案写的帖，false = 其他，null = 这次没分族）。书架按它分两族、各和自己那族的中位数比，给模型看的外部卡两族各一半；馆员 prompt 里 true 的卡头写「正文写了产品」。老字段都没变，不认这个字段的消费方不受影响。
- **D-189 起（2026-11-30）**：显式带 `explore`（布尔）的请求，回包顶层多一个 `external_shelf`，说这个品牌在不在外部参考书架上：`registered` = 品牌或项目名对得上某个登记的品类（这次有没有选到外部卡另说）；`unregistered` = 一个品类都对不上，这个项目借卡永远不会有外部卡，要负责人登记品类；`off` = 书架配置读不了，这次谁都没有外部卡。和选卡认的是同一张表（`external.categories_for`），和选卡成不成无关：`status` 是 `error` / `degraded` 时照样给；算不出来就不带这个键。不带 `explore` 的老消费方没有这个键，不受影响。写作台（aw `librarian_client` 只认这三个词）在 `unregistered` / `off` 时给模型补一句为什么没有外部卡（`borrow_lessons` 的 `external_note`、`open_project` 的 `lessons_external_note`），`registered` 不补。
- `GET {LIBRARIAN_URL}/health` → `{"ok":true}`(健康检查)。
- 鉴权:没带对 `X-Librarian-Key` → 401。

> URL 和 key 由 TV 侧给你(部署在 Railway)。馆员服务内部已做:结果缓存 + Anthropic prompt caching + 走帆谷中转站。aw 不用关心这些,只管发 brief、收 selected。

---

## 1. config.py:加两个配置(沿用现有 `_get_secret`)

```python
# ── Flywheel librarian (TV pull 馆员) ────────────────────────────────────
# 留空 = 不接飞轮(写稿照常,只是没有"真实爆款参照"这一节)。
LIBRARIAN_URL: str = _get_secret("LIBRARIAN_URL")       # 例 https://truth-vault-production.up.railway.app
LIBRARIAN_API_KEY: str = _get_secret("LIBRARIAN_API_KEY")
LIBRARIAN_TIMEOUT_SEC: float = float(_get_secret("LIBRARIAN_TIMEOUT_SEC") or "8")
```

---

## 2. 一个馆员客户端(放 `clients.py` 或新建 `librarian_client.py`)

```python
import httpx, config
from logger_utils import mask_secrets  # 你仓已有

def fetch_flywheel_lessons(brief: dict) -> list[dict]:
    """向 TV 馆员借阅经验卡。任何异常/超时/未配 → 返回 [](绝不阻塞写稿)。"""
    if not config.LIBRARIAN_URL or not config.LIBRARIAN_API_KEY:
        return []                              # 没接飞轮, 静默跳过
    try:
        resp = httpx.post(
            f"{config.LIBRARIAN_URL.rstrip('/')}/librarian",
            headers={"X-Librarian-Key": config.LIBRARIAN_API_KEY},
            json=brief,
            timeout=config.LIBRARIAN_TIMEOUT_SEC,
        )
        resp.raise_for_status()
        sel = resp.json().get("selected")
        return sel if isinstance(sel, list) else []
    except Exception as exc:                    # 超时/网络/4xx/5xx 全吞
        # 飞轮是增强项, 不是写稿前置依赖 —— 失败就当没有, 用 owner 自有正例照常写。
        import logging; logging.getLogger("autowriter").warning(
            "flywheel librarian unavailable, skipping (%s)", mask_secrets(str(exc)))
        return []
```

> 用同步 `httpx.post` 即可(generate_batch 本就在 worker 线程里同步跑)。

---

## 3. generate_batch:调一次 + 透传

`generator.py:generate_batch(...)` 里,在你已经拿到 `project` + 本次 batch 参数(tactic / target_audience / tone / extra_instructions)、且准备调 `memory.build_layered_system_prompt(...)` **之前**:

```python
from librarian_client import fetch_flywheel_lessons   # 或 clients.fetch_flywheel_lessons

brief = {
    "consumer": "autowriter",
    "project_id": project["id"],
    "brand": project.get("brand"),
    "project_name": project.get("name"),
    "system_prompt": project.get("system_prompt"),
    "system_prompt_tone": project.get("system_prompt_tone"),
    "system_prompt_exec": project.get("system_prompt_exec"),
    "tactics": project.get("tactics"),
    "calibration_notes": project.get("calibration_notes"),
    "tactic": tactic,                       # 本次 batch 的
    "target_audience": target_audience,
    "tone": tone,
    "extra_instructions": extra_instructions,
    # "draft_topic": <如有本次选题/主题, 填上更准>
}
flywheel_lessons = fetch_flywheel_lessons(brief)        # [] 时下面那节自动不出现
```

把 `flywheel_lessons` 透传给 `build_layered_system_prompt(...)`(下一步给它加形参)。

---

## 4. build_layered_system_prompt:加一节(注入 **P2 会话层、不缓存**)

`memory.py:build_layered_system_prompt(...)` 已有 Layer 4 (P1) 注入 owner 的 `positive_examples`(`[优质正案例 ...]`)。**飞轮经验跟它是两回事**(owner 主观正例 vs 现实爆款客观经验),且**按本次 brief 变化**——所以:

- **给函数加形参** `flywheel_lessons: Optional[list[dict]] = None`。
- **注入到 P2(会话层、`cache_control` 不缓存)**,不要放进缓存的 P1 —— 因为 selected 随 brief(tactic/选题)每批变,放进缓存层会把你的 prompt cache 每批打穿。(馆员服务自己已经把 LLM 结果缓存了,这里只是 aw 侧的 prompt-cache 卫生。)

P2 段里加(形状参考现有 `[优质正案例]`):

```python
if flywheel_lessons:
    blocks = []
    for L in flywheel_lessons[:5]:
        blocks.append(
            f"· 钩子：{L.get('hook_type') or '?'}｜结构：{L.get('structure') or '?'}"
            f"｜为何有效：{L.get('why_it_worked') or ''}\n"
            f"  可迁移手法：{L.get('transferable_tactic') or ''}\n"
            f"  借这条的：{L.get('borrow_what') or ''}（相关性：{L.get('why_relevant') or ''}）\n"
            f"  原文片段：{(L.get('excerpt') or '')[:200]}"
        )
    p2_sections.append(
        "[真实爆款参照 · 系统按本次选题从帆谷飞轮库匹配]\n"
        "下面是现实中真爆过 / 运营确认值得参考的帆谷笔记的提炼经验。"
        "借鉴其钩子 / 结构 / 手法与角度,**严禁照抄原文的标题主干或具体句子**。\n"
        + "\n\n".join(blocks)
    )
```

> **注入哪几个字段(回应消费侧落地反馈)**:返回的 `structure`(结构)与 `transferable_tactic`(可迁移手法)
> 是经验卡的**核心**(策展员的整个工作就是提炼这两样),请一并注入(上面已含)。`tier` 可选(轻量
> 权重信号,注入与否都行);`source_note_id` **不要**注入(内部 id,对模型是噪音)。
>
> 与 owner 的 `[优质正案例]` 并列、分区标注 —— 两套都进 prompt,互不替代(docs/14 §1 的"owner 判断 ⊕ 飞轮内容")。

---

## 5. 不要动的东西

- autowriter 原生 `items.example_label`(owner 在 Memory Manager 手标的正/负例)+ `build_system_prompt` 对它的消费 —— **完全不动**。飞轮是**新增并列**的一节,不替代 owner 自有正例。
- negative 反向通道(`example_label_proposal` → Memory Manager review)—— 不动。
- 旧的"TV push 进 items"那条 —— TV 侧已停(`external_source` 那套),aw 不用管;**别再依赖 `items` 里出现 TV 来源的 positive**。

---

## 6. 降级语义(重要)

- 未配 `LIBRARIAN_URL/KEY` / 馆员超时 / 返回 `[]` / 任何异常 → `flywheel_lessons = []` → P2 那节不出现 → **写稿照常(用 owner 自有正例)**。飞轮**永远不是**写稿的前置依赖。
- 现在 TV 书架是空的(还没有真·非 synthetic 爆款),所以**初期 selected 基本都是 `[]`**,接好了也"看不到效果"是正常的;等运营在飞书标真爆款 + TV 策展 pass 跑过,才会开始返回经验。先把管子接通即可。

---

## 7. 自测

```bash
# 馆员在不在
curl -s {LIBRARIAN_URL}/health           # {"ok":true,...}
# 发个 brief(带 key)
curl -s -X POST {LIBRARIAN_URL}/librarian -H "X-Librarian-Key: <key>" \
  -H "Content-Type: application/json" \
  -d '{"consumer":"autowriter","project_id":"x","brand":"WTG","tactic":"经期场景","target_audience":"经期人群"}'
# 现在期望 {"selected":[]}(空库)。接好后, 跑一个真 batch, 看 P2 是否在有料时出现该节。
```

**工时估计**: 0.5–1 天(一个 HTTP client + generate_batch 透传 + build_layered_system_prompt 加一节 + config + 自测)。**owner**: autowriter 维护者。**前置**: 无(TV 侧 + 服务已就绪;空库期间接好也只是 no-op,不影响现有写稿)。

---

## 8. R-032 回执 · 消费侧落地反馈处置(2026-06-02)

aw 维护者已完成消费侧落地(`librarian_client.py` + `config.py` + `memory.py` + `app.py`),
回了一份消费侧契约 + 4 个待 TV 侧确认项。TV 侧逐条处置如下:

**4 个待确认 → 已拍板 + TV 侧已落地:**

1. **`key_messages`(核心卖点)要发** —— 对匹配有用(优先同卖点的爆款)。TV 侧已把
   `key_messages` 加进馆员 brief 的 **delta 字段**(`librarian/core.py` `_DELTA_FIELDS`,
   并自动进结果缓存 key)。aw 在 brief 里发 `key_messages` 即可(此前发了也是被静默忽略)。
2. **`draft_topic` 不要用 `key_messages` 顶替** —— 两者语义不同(核心卖点 ≠ 选题)。
   `key_messages` 走自己的槽(见 1);`draft_topic` 保持**可选**,aw 暂无真·选题字段就
   **不发**(馆员对缺失字段按"无"处理)。日后 aw 有真选题字段再填。
3. **响应里 `structure` + `transferable_tactic` 请一并注入 prompt** —— 它们是经验卡的
   **核心**(策展员的整个工作就是提炼这两样)。已更新本文 §4 的 P2 渲染示例(含 结构 +
   可迁移手法)。`tier` 可选(轻量信号);`source_note_id` 不注入(内部 id、对模型是噪音)。
4. **`tactics` 字段形态** —— 发 `project["tactics"]` 原始值即可。TV 侧已在
   `_render_fields` 用 `json.dumps(..., sort_keys=True)` 序列化 dict/list 型字段,保证
   缓存块(block2)字节稳定、不会因 key 顺序漂移悄悄打穿 prompt cache。aw 无需特殊处理。

**aw 的 3 处与本规范的差异(A/B/C)—— 均合理、不影响契约,确认接受:**

- **A**(真正构建 system prompt 的点在 `app.py` 三处、非 `generate_batch`):本文 §3 是按
  "构建前透传"的意图写的近似描述;aw 把借阅接在两个 batch 生成点(`_queue_worker_impl` /
  `_quick_gen_worker`)、迭代点不接 —— 符合"新批生成才借阅"的 scope,✔。
- **B**(P2 原是单字符串、aw 重构成 `p2_sections` 列表,无飞轮料时 byte-identical):正是
  我们要的 prompt-cache 卫生(空料不破坏稳定前缀),✔。
- **C**(用 `requests` 而非 `httpx`,零新增依赖):契约只关心 HTTP 语义,客户端库随意,✔。

> 契约本身**未变**(brief 多了一个可选 `key_messages`、响应字段早就返回 `structure`/
> `transferable_tactic`)。TV 侧改动仅 `librarian/core.py` 两处(加 `key_messages` delta +
> `sort_keys` 稳定化),无 schema / 服务接口变更。
