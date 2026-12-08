"""onboarder/core.py — 接表起草核心(确定性取数 + 单次 Anthropic 调用)。

不用 agent-sdk / claude CLI。流程(全确定性,除第 3 步一次 LLM):
  1. 飞书:list_fields(权威列名 + 单选/多选完整选项)+ N 行文案样本 +
     全表 distinct(枚举型列取全集,不靠样本 → 稀有方向不漏)
  2. corpus:历史 mapping + 家族指纹 + 词表(跨表对齐)
  3. 拼一次 prompt → call_anthropic → ===MAPPING_YAML=== / ===REVIEW_BRIEF===
  4. 词表 + D-021 校验
判断项(方向/阈值/合规)一律 [待确认];人审 PR 才进库(原则 1)。

draft() 只产草稿(不写盘),CLI(run_onboarding)和 Railway 端点(app.py)共用。
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from . import clients, corpus, links, vocab

DEFAULT_MODEL = os.environ.get("ONBOARDER_MODEL", "claude-sonnet-5-5")
DISTINCT_CAP = 40   # 不同值超过这个数的列视为自由文本,只报数量不铺开(控 prompt 体积)

SYSTEM_PROMPT = f"""你是 Truth Vault 的接表管家。把一张飞书投放表【起草】成一份
mappings/<project_id>.yaml(结构对齐现有 mapping,尤其 mappings/WTG_phase1.yaml),供策略 lead 审。

宪法(README 原则 1「管家不做判断」):只做【梳理 + 闭集抽取 + 起草】。判断权属于
策略 lead —— 以下【永远只出草稿、标 [待确认]】,绝不替人拍死:
  · direction_decomposition(方向拆解)· tier_thresholds(阈值)· compliance(合规)
  · brand 中文名 / product / category 拿不准也标 [待确认]

分工(对着 docs/04 的 7 步 SOP):
  1 元数据  : 按字段指纹判 schema_family(A:有巡查状态/最近检查时间/主页链接;
             B:有关键词/蓝词记录/项目阶段、缺粉丝数;C:无方向、无数据回收、日期化结算列)
  2 字段映射: 飞书【每一列】都要交代,一条不漏(漏的列会进 D-021 quarantine —— 包括你在
             "异常/备注"里提到要保留的列,如 备注,也必须真的列进 raw_extra allowlist):
             · field_mapping 只放:① 直接入库的 typed 列;② 需要二次处理的下划线中间变量
               (仅限 _status_raw / _direction_raw / _comment_text / _note_for_tier 这类)
             · 其它"保留但不处理"的列(图片/附件/巡查/副本/备注/截图…)一律进
               project_specific_fields_to_raw_extra,**别用 _xxx_raw 塞进 field_mapping**
  3 方向拆解: 「方向」是多选,distinct 里会出现组合(如「方向三 / 方向六」)。**只给每个
             【基础方向】(方向一…方向六这种单项)各写一条 direction_decomposition,
             不要为多选组合单独建条目** —— 组合行由 sync 拆成各基础方向分别套用。
             同一基础方向内的产品线/场景差异,用该方向下的 sub_directions(带
             detection_signal;写法见 mappings/WTG_phase1.yaml 方向六)。每条起草
             content_format/target_audience/user_pain_point,全标 [待确认]。
  4 tier    : tier_extraction.source 只能填【状态字段】或【备注字段】(sync 只认这两个)。
             A/B 家族填 状态字段(把表里的状态列——哪怕它叫"流量状态"——映射成 _status_raw);
             C 家族填 备注字段(映射成 _note_for_tier)。规则里的 tier 值用受控词表。
  5 阈值    : 看互动量分布给推荐,标 [待确认]
  6 合规    : 按 category 提模板 + 扫候选蓝词,标 [待确认]
  ★ intent  : 仅当表里有【意图列】(如「发布笔记」,原值像 流量帖/直给笔记/科普贴)才写
             intent_mapping(把该列原值映射成 traffic/conversion/educational/other)。
             **没有意图列时 intent 留空**:既不写 intent_mapping(写了也是死配置,sync 不会用),
             也【不要】给方向凭空造 intent_override —— WTG 金标准就是 intent=null。
             ⚠️ intent_override 拿不准时【省略该键、或写 null】,**绝不要写 [待确认] 占位**:
             sync 对确定性方向会把非 None 的 intent_override 直接写进 notes.intent,而
             "[待确认]" 不在 intent 的 DB CHECK 闭集(traffic/conversion/educational/mixed/other)里
             → 该方向每行 sync 都 CHECK 失败(其它判断字段标 [待确认] 由人审前填实值,intent 例外:
             正确解常是"无值")。不确定只写进 review brief 让策略 lead 定;确有先例/源据才填实值。

受控词表(闭集,只能从中取值,编造会被校验拒绝):
{vocab.vocab_reference()}

输出两段,用下面两行分隔标记隔开;**不要用 ``` 代码块包裹,也不要输出 JSON**:
===MAPPING_YAML===
(完整 mapping.yaml 文本,结构对齐 mappings/WTG_phase1.yaml;所有判断项写成 [待确认])
===REVIEW_BRIEF===
(给策略 lead 的 review brief,markdown:只列要拍板的项,每项带草稿 + 理由 + 在别的表里的先例;别复述整份 yaml)"""


def _render_fields(fields: list[dict]) -> str:
    if not fields:
        return "(list_fields 不可用 —— 只能依据下面样本里出现过的列;注意空列可能漏)"
    out = []
    for f in fields:
        opts = f.get("options") or []
        tail = f"  选项({len(opts)}): {opts}" if opts else ""
        out.append(f"- {f.get('field_name')} (type={f.get('type')}){tail}")
    return "\n".join(out)


def _render_distinct(distinct: dict, cap: int = DISTINCT_CAP) -> str:
    out = []
    for col, items in distinct.get("distinct", {}).items():
        if len(items) > cap:
            out.append(f"[{col}] {len(items)} 个不同值(高基数,疑似自由文本,略)")
        else:
            vals = ", ".join(f"{v}×{c}" for v, c in items)
            out.append(f"[{col}] {len(items)} 个: {vals}")
    return "\n".join(out) or "(无)"


def _render_samples(rows: list[dict], k: int = 8) -> str:
    import json
    return json.dumps([r.get("fields", {}) for r in rows[:k]], ensure_ascii=False, indent=2)


def build_user_message(project_id: str, fields: list, sample: dict, distinct: dict) -> str:
    return "\n\n".join([
        corpus.build_corpus_context(exclude=project_id),
        f"═══ 本次要接的表 ═══\nproject_id: {project_id}\n拉到 {sample.get('n')} 行样本。",
        "── 字段清单(权威列名 + 单选/多选的完整选项)──\n" + _render_fields(fields),
        "── 全表 distinct(枚举型列的取值【全集】;高基数列只报数量)──\n" + _render_distinct(distinct),
        "── 文案样本(看风格,不用于枚举)──\n" + _render_samples(sample.get("rows", [])),
        f"据此起草 mappings/{project_id}.yaml + review brief,按系统提示的两段分隔格式输出。",
    ])


def _strip_fence(s: str) -> str:
    s = (s or "").strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[1] if "\n" in s else ""
        if s.rstrip().endswith("```"):
            s = s.rstrip()[:-3]
    return s.strip()


def _split_output(raw: str) -> tuple[str, str]:
    """从模型输出切出 (mapping_yaml, review_brief)。

    首选 ===MAPPING_YAML=== / ===REVIEW_BRIEF=== 分隔;兼容旧 JSON;再不行整段当 yaml。
    """
    M, B = "===MAPPING_YAML===", "===REVIEW_BRIEF==="
    if M in raw and B in raw:
        after = raw.split(M, 1)[1]
        y, b = after.split(B, 1)
        return _strip_fence(y), _strip_fence(b)
    parsed = clients.parse_json(raw)
    if isinstance(parsed, dict) and "mapping_yaml" in parsed:
        return parsed["mapping_yaml"], parsed.get("review_brief", "")
    return _strip_fence(raw), ""


def _rewrite_sync_config(mapping_text: str, app_token: str, table_id: str) -> str:
    """把已知的 app_token / table_id 写进草稿的 sync_config 段(§7-B)。

    daily cron 遍历 mappings/*.yaml 时,sync_config.feishu_app_token/table_id 为 null
    的项目会被【跳过】(视为从未 onboard)。接表时这俩值是已知输入 → 删掉模型可能输出的
    sync_config 段,改追加一个带实值的规范段。这俩是【表标识、非密钥】;App ID/Secret
    仍走 env / GitHub Secrets,不进 git。
    """
    out: list[str] = []
    skip = False
    for ln in (mapping_text or "").splitlines():
        if skip:
            # 跳到下一个顶层键(行首非空白、非注释)或文件尾,期间的块内行/注释一律丢弃
            if ln and not ln[0].isspace() and not ln.lstrip().startswith("#"):
                skip = False  # 本行是新的顶层键 → 不再跳过,正常往下处理
            else:
                continue
        if ln.startswith("sync_config:"):
            skip = True
            continue
        out.append(ln)
    body = "\n".join(out).rstrip()
    block = (
        "sync_config:\n"
        "  source_type: feishu_api\n"
        f"  feishu_app_token: {app_token}   # 表标识(非密钥), 接表时已知\n"
        f"  feishu_table_id: {table_id}\n"
        "  feishu_view_id: null\n"
        "  sync_interval: on_demand\n"
    )
    return f"{body}\n\n{block}"


def _ensure_project_id(mapping_text: str, project_id: str) -> str:
    """把草稿里的顶层 ``project_id`` 钉成本次请求的值(§CI mapping yaml lint)。

    CI 的 mapping lint 判 ``data["project_id"] != 文件名`` 直接红, 而文件名由请求
    参数决定、yaml 里那一行由模型写 —— 两者本来就有漂的空间(模型偶尔把品牌全名或
    表名写进去)。这不是判断项, 是**已知输入**, 和 sync_config 里的 app_token 同一
    性质:与其让人在 PR 上修一个纯机械的字段, 不如在出草稿时就钉死。

    只动**顶层**那一行(行首非空白), 不碰任何缩进块里同名的键。
    """
    out: list[str] = []
    replaced = False
    for ln in (mapping_text or "").splitlines():
        if not replaced and ln.startswith("project_id:"):
            if ln.strip() != f"project_id: {project_id}":
                print(f"· 草稿的 project_id 与请求不符,已钉成 {project_id}(原:{ln.strip()})")
            out.append(f"project_id: {project_id}")
            replaced = True
            continue
        out.append(ln)
    if replaced:
        return "\n".join(out)
    # 模型压根没写这个键 —— 补在最前面(yaml 顶层键无序,放哪都等价)
    print(f"· 草稿缺 project_id,已补 {project_id}")
    return f"project_id: {project_id}\n" + "\n".join(out)


def _with_wiki_fallback(fn, app_token: str):
    """跑 ``fn(app_token)``;失败了就把 token 当知识库节点换一次 obj_token 再跑一遍。

    返回 ``(结果, 真正生效的 app_token)``。

    /base/ 和 /wiki/ 的 token 现在都能直接当 app_token 用, 所以**成功路径上一次额外
    调用都没有** —— 不为"可能是知识库"这件事先探一次路。只有在第一次取数就失败时,
    才花一次调用去试"它是不是需要换 obj_token 的老式知识库节点"。

    两次都失败时抛的是**第一个**异常:那才是调用方真正要看的(权限不足 / 表不存在),
    而"这个 token 不是知识库节点"只是兜底路径的副产物, 拿它报错会把人带偏。
    """
    try:
        return fn(app_token), app_token
    except Exception as first:  # noqa: BLE001
        try:
            resolved = clients.resolve_wiki_node(app_token)
        except Exception:  # noqa: BLE001
            raise first
        if resolved == app_token:
            raise first
        print(f"· 直接用该 token 取数失败,已按知识库节点换成 {resolved} 重试")
        try:
            return fn(resolved), resolved
        except Exception:  # noqa: BLE001
            raise first


def resolve_table_ref(
    *, url: str | None = None, app_token: str | None = None, table_id: str | None = None
) -> tuple[str, str]:
    """(链接 | app_token+table_id) → (app_token, table_id)。

    /base/ 与 /wiki/ **同一条路径**, token 直接当 app_token 用(见 links.py 模块头)。
    唯一可能联网的情况:链接省了 ``?table=`` —— 那时去列表, 只有一张就用它, 多张则
    **报错并列出候选, 不猜**。猜错的代价是跑完一整轮飞书全表扫描 + 一次 LLM 调用,
    才得到一份接错表的 mapping。
    """
    if url:
        info = links.parse_feishu_url(url)          # 坏链接在这里就抛(未联网)
        app_token = info["token"]
        table_id = info["table_id"] or table_id
        if not table_id:
            tables, app_token = _with_wiki_fallback(clients.list_tables, app_token)
            if len(tables) == 1:
                table_id = tables[0]["table_id"]
                print(f"· 链接没带 ?table=,该 base 只有一张表 → {tables[0].get('name')} ({table_id})")
            else:
                listing = "\n".join(
                    f"    {t['table_id']}  {t.get('name')}" for t in tables
                ) or "    (一张表都没有)"
                # LinkError(ValueError 子类)而不是 RuntimeError —— 这是**调用方能自己
                # 修**的输入问题(在链接里带上 ?table=), app.py 据此回 400。抛
                # RuntimeError 的话端点回 500, 批量那侧会把它报成"服务故障", 于是人
                # 去查 Railway 和网关, 而真正要做的只是换一条链接。(codex review)
                raise links.LinkError(
                    f"链接没带 ?table=,而这个 base 有 {len(tables)} 张表 —— 不猜。"
                    f"请在链接里带上要接的那张(浏览器里点开该表再复制地址),或直接给 table_id:\n{listing}"
                )
        return app_token, table_id

    if not app_token or not table_id:
        # 同上:少给参数是调用方的问题, 不是服务故障。
        raise links.LinkError("要么给 url,要么给 app_token + table_id(两者缺一不可)")
    return app_token, table_id


def draft(
    *,
    project_id: str,
    app_token: str | None = None,
    table_id: str | None = None,
    url: str | None = None,
    sample_n: int = 30,
    model: str = DEFAULT_MODEL,
) -> dict[str, Any]:
    """确定性取数 + 单次 Anthropic 调用 → 草稿(不写盘;CLI 和 Railway 端点共用)。

    表标识给 ``url``(飞书链接,``/base/`` 与 ``/wiki/`` 一视同仁)或 ``app_token`` +
    ``table_id`` 皆可。

    返回 {mapping_yaml, review_brief, errors, uncovered, pending, is_error, app_token,
    table_id};解析不出 mapping 时返回 {is_error, reason, raw_head}(无 mapping_yaml)。
    """
    project_id = links.safe_project_id(project_id)
    app_token, table_id = resolve_table_ref(url=url, app_token=app_token, table_id=table_id)
    try:
        # 第一次真取数。token 直接当 app_token 用;只有这一步失败, 才去试
        # "它是不是需要换 obj_token 的知识库节点"(见 _with_wiki_fallback)。
        # 换成功的话, 后面的样本 / distinct 全用换过的那个 —— 否则会一半用新
        # 一半用旧, 表现为"字段拉到了但一行数据都没有"。
        fields, app_token = _with_wiki_fallback(
            lambda tok: clients.list_fields(tok, table_id), app_token
        )
    except Exception as exc:  # noqa: BLE001
        # 不降级到样本列:list_fields 是【权威列清单】的唯一来源,失败时退回样本列会漏掉
        # 空列/稀有取值 → 出 D-021 校验 → 真导入时 quarantine。宁可快速失败,让人修权限。
        # 飞书那边的错, exc 是 clients.FeishuAPIError (I-42 ④, 同 sync 的 TV#313): 文本是
        # 「飞书 list_fields 第 N 页失败: HTTP … · code=… · msg=…」, 不带网址 / app_token; 它是 raise … from None,
        # 下面 from exc 的链上也没有 requests 的原文。这段文本会进 /onboard 的 500 detail 和公开的 Actions 汇总。
        raise RuntimeError(
            f"list_fields 失败({exc})—— 飞书 bot 需要对该表的【字段读权限】"
            "(表在知识库里的话,还要把 bot 加进该知识库)。"
            "不降级到样本列(否则空列/稀有取值会漏过 D-021 校验,真导入时 quarantine)。"
            "确认 bot 权限后重试。"
        ) from exc
    if not fields:
        raise RuntimeError("list_fields 返回空字段 —— 该表无字段?或 bot 权限不足,请检查。")
    sample = clients.pull_columns_and_samples(app_token, table_id, sample_n)
    all_cols = [f["field_name"] for f in fields]   # 权威列清单(不靠样本,空列也覆盖)
    print(f"· 拉到 {len(all_cols)} 列、{sample['n']} 行样本;全表 distinct 扫描中…")
    distinct = clients.distinct_values(app_token, table_id, all_cols)
    print(f"· distinct 扫描了 {distinct['scanned']} 行")

    user = build_user_message(project_id, fields, sample, distinct)
    print(f"· 调 {model}(单次,走中转站)起草中…")
    raw = clients.call_anthropic(user, model, system=SYSTEM_PROMPT, max_tokens=16000)
    mapping_text, brief = _split_output(raw)
    if not mapping_text.strip():
        return {"is_error": True, "reason": "模型没产出可解析的 mapping", "raw_head": (raw or "")[:1200]}

    # §7-B: 把已知 app_token/table_id 写进 sync_config —— 否则 daily cron 见 null 会跳过该项目。
    mapping_text = _rewrite_sync_config(mapping_text, app_token, table_id)
    # 文件名 = <project_id>.yaml, CI mapping lint 要求 yaml 里那一行与之相等。
    mapping_text = _ensure_project_id(mapping_text, project_id)

    try:
        mp = yaml.safe_load(mapping_text)
        yaml_err = None
    except yaml.YAMLError as exc:
        mp, yaml_err = None, str(exc)
    res = (vocab.validate_mapping(mp, columns=all_cols) if isinstance(mp, dict)
           else {"errors": [f"yaml 解析失败: {yaml_err}"], "pending": [], "uncovered_columns": []})
    return {
        "mapping_yaml": mapping_text,
        "review_brief": brief,
        "errors": res["errors"],
        "uncovered": res["uncovered_columns"],
        "pending": res["pending"],
        "is_error": bool(res["errors"] or res["uncovered_columns"]),
        # 回显解析后的表标识 —— 链接式调用时,调用方(批量/人)只给了一条 URL,
        # 出了问题要知道它到底解到了哪张表(尤其 /wiki/ 换过 obj_token 之后)。
        "app_token": app_token,
        "table_id": table_id,
    }


def run_onboarding(
    *,
    project_id: str,
    app_token: str | None = None,
    table_id: str | None = None,
    url: str | None = None,
    sample_n: int = 30,
    model: str = DEFAULT_MODEL,
    out_dir: str = "mappings",
    dry_run: bool = False,
) -> dict[str, Any]:
    """CLI 入口:dry_run 只拼 prompt;否则 draft() + 写盘 + 打印。

    ⚠️ project_id 在这里就归一化, 因为**文件名在这一层拼**。draft() 内部归一化只
    影响写进 yaml 的那一行 —— 两边不一致的话, `--project-id ' TXQ_phase2 '` 会产出
    `mappings/ TXQ_phase2 .yaml`(带空格的文件名)而内容是 `project_id: TXQ_phase2`,
    正好撞上 CI 那条"project_id 必须等于文件名"的 lint。(codex review)
    """
    project_id = links.safe_project_id(project_id)
    if dry_run:
        user = build_user_message(project_id, [], {"columns": [], "rows": [], "n": 0}, {"distinct": {}})
        print("=== SYSTEM PROMPT ===\n" + SYSTEM_PROMPT)
        print("\n=== USER (corpus 已省, 仅结构) ===\n" + user[-1500:])
        return {"dry_run": True}

    res = draft(project_id=project_id, app_token=app_token, table_id=table_id,
                url=url, sample_n=sample_n, model=model)
    if "mapping_yaml" not in res:
        print("❌ " + res.get("reason", "失败") + "。原始响应前 1200 字:\n" + res.get("raw_head", ""))
        return res

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    yaml_path = out / f"{project_id}.yaml"
    brief_path = out / f"{project_id}.brief.md"
    yaml_path.write_text(res["mapping_yaml"], encoding="utf-8")
    brief_path.write_text(res["review_brief"], encoding="utf-8")
    print(f"\n=== 写出 {yaml_path} + {brief_path} ===")
    print("词表 errors:", res["errors"] or "无")
    print("未覆盖列(D-021):", res["uncovered"] or "无")
    print(f"待确认项 {len(res['pending'])} 个(交策略 lead 拍板)")
    return res
