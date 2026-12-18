#!/usr/bin/env python3
"""馆员冷路径预筛 (D-088): 整架取回、按项目级字段挑 ≤24 张给 LLM、rank 前 8 永远在、输出封顶。

断行为不断源码 (D-051): 真的调 librarian.core.shortlist / librarian_select (打桩 fetch_candidates /
get_supabase / call_anthropic / 缓存读写), 核对 LLM 真正看到的候选、缓存版本串、max_tokens。

反证 (改坏之后必须变红, 每条在 D-088 里记了实跑结果):
  ① _affinity 去掉同品牌 +3                        → §2 品牌自己的卡 (rank 最低) 进不了 shortlist, 红
  ①b _affinity 去掉同品类 +2                       → §2b 品类词命中的 C 品牌填不满 16 个位子, 红
  ①c _affinity 去掉人群词 +1                       → §2c 人群词命中的 B 品牌进不来, 红
  ② SHORTLIST_GLOBAL_KEEP 改 0                      → §3 rank 前 8 (别的品牌) 不再无条件保留, 红
  ③ _project_text 把本次 delta 也拼进去             → §4 换 delta 不换项目, shortlist 变了, 红
  ④ library_version 改成看 shortlist 而不是整架     → §6 换掉一张没进 shortlist 的卡, 版本串不变, 红
  ⑤ LIBRARIAN_MAX_TOKENS 改回 1500 / 1000, 或抬过 3000 → §7 红 (12-01 从 1000 抬到 3000, 见 §7b)
  ⑥ _select_via_llm 喂整架 (cards) 而不是 shown     → §7 LLM 看到了没进 shortlist 的卡, 红

§8 选卡去重 (审计 11-02 F14a) 和 §9 同一个请求在飞的合并 (AU-F09) 也在这里, 同样真调 librarian_select。反证 (11-11 实跑):
  ⑦ _select_via_llm 去掉 `if nid in taken: continue`           → §8 同一张卡回来两遍, 红
  ⑧ librarian_select 里 _board 恒当领头 (不等在飞的那次)        → §9 第二个请求自己又调了一次模型, 红
  ⑨ _join 不拷贝 (直接回领头那份 list)                          → §9 两个请求拿到同一个对象, 红
  ⑩ librarian_select 的 finally 里不 _land                      → §9 降级之后登记还在, 后到的请求一直等, 红
  ⑪ _unboard 不看是不是自己那条就删                             → §9 领头那次落地时把别人的登记摘了, 红

§10 回流闸 (D-151): 出处帖被闸挡下的卡不进书架。默认关; 这一节两种状态都跑 (改 core.RETURN_GATE_DEFAULT, 不看环境变量)。
反证 (11-12 实跑, 13 个都红):
  ⑫ CARD_BLOCKING_REASONS 加上 not_clean                      → 只有 not_clean 的卡被拿掉, 红
  ⑬ _gate_blocked 去掉 10 分钟那一条 (每次借阅都读库)          → 读库次数, 红
  ⑭ _drop_gated 去掉品牌保底                                  → 一个品牌的卡一张不剩, 红
  ⑮ 读失败时往外抛 / 丢掉上一次读成的结论 / 失败那次不记时刻    → 红
  ⑯ librarian_select 里不在预筛之前筛                          → 书架、版本串没变, 红
  ⑰ _drop_gated 不看开关                                      → 关着也读了库, 红
  ⑱ gate_reasons 把字符串形状的原因也当结论                    → 读不懂的行被拿掉, 红
  ⑲ pass 却带着原因的行也挡 / ⑳ 不认识的类别也当结论           → 红
  ㉑ 没写品牌的卡也算一个品牌保底 / ㉒ 环境变量关不掉代码默认     → 红
  ㉓ _read_gate 按 gate_reasons.hold 的细项放过一部分 hold (11-12 复审后加的 ⑦) → 正文是空的帖的卡被借出去, 红

§11 出处帖投过流的卡照借、回包的卡上写明 (D-151 第 13 条, owner 11-12): 不开关, 合并就生效。11-12 复审后重写:
选卡模型看不到这件事 (prompt 不变); 两种写法 (起量在投流窗口里 / 只知道投过流); 读数在后台线程里、失败 60 秒重读、
旧名单 1 小时; 夜跑那盏灯 (check_librarian_traffic.py) 的投流那一段也在这里测 (ci.yml 不许动)。
反证 (11-12 实跑, 36 个都红):
  ㉔ 任务说明里又写了投流 / ㉕ 候选卡上带记号                                                         → 红
  ㉖ 读失败也占 10 分钟 / ㉗ 读成了 60 秒就重读 / ㉘ 旧名单没有期限 (一直回 false) / ㊽ 去掉 10 分钟那一条 → 红
  ㉙ 借阅等读完才回 / ㉚ 读数放回锁里 / ㉛ 没等到的那次读每次借阅都记一笔 / ㉜ 一笔都不记                  → 红
  ㉝ 那一句带「靠」/ ㉞ 都写「投流起量的」/ ㉟ 都写「投过流」/ ㊱ 事件里有行就算起量在窗口里              → 红
  ㊲ 那一句写进缓存行 / ㊳ 回包时原地改 / ㊴ 接在「为何有效」后面 / ㊵ 放进 excerpt                      → 红
  ㊶ 读失败往外抛 / ㊷ 不知道也写 false / ㊸ 外部卡也标 / ㊾ 并到在飞那次上的请求拿没标过的               → 红
  ㊹ 不看 paid_promoted 标记 / ㊺ 不看投流事件 / ㊻ 读标记不带筛选 / ㊼ 只读第一页 / (53) 事件按 note_id 翻页 → 红
  ㊿ dry-run 也去读那两路 / (51) 外部卡算进 lent / (52) labelled 只记最近一次                           → 红
  (54) 夜跑读的不是馆员读的那两路 / (55) 读不到不打 ::warning / (56) 外部卡算进借出去的卡 /
  (57) 缓存读不到当成馆员瞎了 / (58) 读失败往外抛 / (59) 有一路读不到还报占比                           → 红

§12 出处帖在飞书里删了满 36 小时的卡不借 (D-154 第 8 条, owner 11-15; 默认开) 和 library_version 的卡面摘要 (D-154, 评审 D2)。
反证 (11-15 实跑, 20 个都红):
  (60) long_vanished 不看 36 小时 (视图里有就算) / (61) 门槛改成 > 36 小时 / (74) 读不懂时刻的行也算      → 红
  (62) _drop_blocked 去掉品牌保底 / (63) 没写品牌的卡也保底                                             → 红
  (64) _vanished_ids 去掉 10 分钟那一条 / (65) 读失败丢掉上一次读成的名单 / (66) 读失败往外抛            → 红
  (67) librarian_select 里先过回流闸再拿删了的 / (68) 不在预筛之前拿 (librarian_select 里不调)           → 红
  (69) 环境变量关不掉 / (70) 代码默认改成关 / (71) 视图不在记成读库故障                                  → 红
  (72) 借阅等读完才回 / (73) 只读第一页                                                                 → 红
  (75) _card_digest 不看摘录 / (76) 不看档位 / (77) 不看伪爆标记 / (78) 不看 curated_at / (79) 不排序    → 红

§7b 降级分类 (12-01 馆员降级排查): 走真的 clients.call_anthropic (假的 anthropic 模块)。不设 LIBRARIAN_THINKING 时请求体的键
和以前一样、选出来的卡和打桩那条路一字不差; 回包前面多一段话也取得出; 宽路只认恰好一个、列表不空的 (先引个空的再给答案 /
草稿 + 最终 / 只有空列表 → 降级、不进缓存); 截断的半截仍降级; 分类 parse_empty / parse_prose / max_tokens / refusal / other;
meta 和日志不带回包文字 (日志整节累计着查, 哨兵在正文、思考、停止原因里都放); 400 一次就闩住、不在请求里重试 (开了
prompt cache 也不走 cache_control 那一发), 没带 thinking 的 400 不闩, 两个 400 同时到只记一次; /health 的 select.degraded 只有整数。
反证 (12-01 实跑, 都红):
  (80) extract_selection 只认整段 JSON (不往后找)              (81) 往后找时不看 selected (第一个完整的 {} 就算)
  (82) reply_shape 把回包开头放进 meta                         (83) call_anthropic 开头不清空 meta
  (84) stop_word 原样放行中转站给的停止原因                      (85) degraded_class 不看 max_tokens / refusal
  (86) 不设 LIBRARIAN_THINKING 也发 thinking                    (87) thinking 放在顶层参数而不是 extra_body
  (88) 400 不闩                                                 (89) 什么错都闩 (401 也闩)
  (90) 400 之后在这次请求里去掉 thinking 再试一次               (91) 降级计数不加
  (92) 取不出 selected 的那几类也带 traceback                   (93) /health 不回显 select.degraded (check_relay_failover §9 红)
  12-01 复核后补的 (同样都红):
  (94) 宽路取第一个就收 (不看有几个、不看空不空)                 (95) 宽路上的空列表也认 (no_match 进缓存)
  (96) reply_shape 把正文 / 思考打进日志                         (97) 降级 / 成功那行带上回包开头几个字
  (98) 带 thinking 的 400 照走 cache_control 降级重发            (99) 没带 thinking 的 400 也闩
  (100) _drop_thinking 查和置不在一把锁里 (两个 400 同时到记两次)

§7b 和 §13 的反证编号各自从 (80) 起 (12-01 两个 PR 同时加的); 引用时带节号, 比如 §13 (85)。

§13 品类分层 + 别的客户的卡只借结构 (D-191, owner 12-01; librarian/tiers.py)。夹具全是假品牌 (新牌 / 乙牌 / 丙牌 …)、
假的外部书架配置 (临时文件)。§1–§12 跑的时候分层开关先关着 (只借结构照常), 这一节换回真读法、开关两种状态都跑。
反证 (12-01 实跑, 76 个都红; check_external_shelf.py §10 的 5 个在那边跑; (122)–(150) 是 12-01 评审那一轮加的):
  (80) 分层预筛不放本品牌的卡 / (81) 名额不看本品牌卡数 / (82) 补位区也放同品类的卡 / (83) 分层预筛不留 rank 前 8     → 红
  (84) q == 0 也走分层预筛 (成熟品牌和老预筛不一样了) / (85) 不拿掉 excerpt / (86) 不遮产品名 / (87) 引号门槛改成 80   → 红
  (88) 不切和原文逐字相同的段 / (89) prompt 卡头还写品牌 / (90) prompt 摘要不遮名字 / (91) 版本串后缀不摘要品类       → 红
  (92) 关着也带后缀 / (93) 词表进了缓存键 / (94) 开关关不掉 / (95) 关着任务说明也多那三句 / (96) 先加投流那一句再遮    → 红
  (97) 不在书架上的卡算本品牌 / (98) 回包信缓存行写的 rel (回滚时本品牌丢原文) / (99) 本品牌的行也被改 / (100) 外部卡也被改 → 红
  (101) 只借结构那一步出错时原样放行 / (102) 进缓存的那份还带别的客户的原文 / (103) 批注抄原文不丢 / (104) 批注带名字不丢 → 红
  (105) 本品牌自己的词也遮 / (106) 品类词进词表 / (107) map 两个品类取第一个 / (108) ext 取第一个对上的 / (109) 「其他」算品类词 → 红
  (110) own 两个品类取第一个 / (111) 读数线程里的异常没兜住 / (112) 读数在锁里做 (卡死) / (113) 读数在借阅线程里做          → 红
  (114) 读成了每次都重读 / (115) 读失败丢掉上一次读成的 / (116) 没等到的那次读每次借阅都记一笔 / (117) /health 摘要是字符串 → 红
  (118) 夜跑印完整项目 id / (119) 夜跑不报底子期没借到同品类 / (120) 夜跑不数带着原文的 / (121) 夜跑那一段崩了带掉哨兵行   → 红
  (122) strip_row 不遮批注 / (123) 原文不按空白压一遍 / (124) 算上下文出错时词表是空的 / (125) 『』不算引号                → 红
  (126) 认不出品类时卡头写「别的品类」/ (127) 出处也写 / (128) 没策展的卡卡头还写品牌 / (129) 没策展的卡那两格不遮     → 红
  (130) 补进来的外部卡没带 tiers / (131) 冷路径批注只和自己那张卡的原文比 / (132) 不调 with_shown / (133) 只收同品类的  → 红
  (134) 回包时本品牌的批注不切 / (135) 不遮 / (136) 别的客户的卡的批注回包时只和自己那张比 / (137) 几段原文之间没隔断    → 红
  (138) 产品只按 ，,、/ 拆 / (139) 有映射还按 brief 的字认本品牌 / (140) 按包含认 / (141) 有映射的词表还把 brief 里提到的
  TV 项目算自己的 / (142) 还不遮 brief 里出现的词 / (143) 出错兜底不切不遮 / (144) 兜底再出错还留着字段                → 红
  (145) 本品牌的缓存行不补四个键 / (146)–(149) map / own / ext / 情境卡认「其他」/ (150) alias_bad 不数「其他」           → 红
  (check_external_shelf.py §10) 对齐表的值写成 OTC / 写成「其他」/ 少一行 / load_config 不核形状 / tiers 抄的词表少一个词 → 红

§14 预热 (D-232 / D-233; 12-17 D-235 补测): 夜跑按空 delta 把活跃项目的缓存先选好。只用假库 (CacheSB / WarmSB) 和打桩的模型,
不连库、不花钱。预热的结果只为进缓存: 进不了 (新卡还没答完) 就不调模型; 写缓存不碰 last_hit_at (真借阅的信号, D-126) 和
select_ms (定超时用的, D-074); 计数分得清花没花钱; brief 和写作台真借卡的一字不差 (写作台那份抄在 §14 ⑤)。
反证 (12-17 实跑, 14 个都红):
  (151) _cached_or_select 去掉「预热且新卡没答完就跳过」/ (152) put_cache touch=False 照写 last_hit_at=None / (153) 预热冷选照写 select_ms → 红
  (154) skipped 算 failed / (155) 不数 cached / (156) 命中不标 cache=hit / (157) get_cache touch=False 也刷 last_hit_at              → 红
  (158) build_warm_brief 的 consumer 改回 autowriter / (159) 多带一个写作台空 delta 不带的键 (draft_topic)                          → 红
  (160) active_mapped_projects 不排 ingest / (161) 只读第一页 / (162) 映射缺 TV 项目也算                                             → 红
  (163) 预热跳过的那次照给并上来的请求 / (164) warm_active_projects 真跑时不传 warm=True                                             → 红
D-237 (12-18): 预热从加上那天起每晚 active_projects=0 —— 翻页一律 order("id"), 映射表没有 id 列, 库回 400; 假库以前照样认
id、映射表的假行还编了个 id, 所以没抓到。现在假库按生产的真实列认 order、翻页必须按主键排, 并且整条预热接起来跑一遍。反证:
  (165) _WARM_ORDER 去掉映射表那一行 (回到一律按 id) / (166) 映射表只按 project_id 排 (不是主键, 翻页排不死)               → 红

跑法: cd scripts && python check_librarian_shortlist.py
"""
from __future__ import annotations

import json
import logging
import os
import pathlib
import random
import sys
import threading
import time
import types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))   # repo 根: 让 librarian 包可导入

from librarian import core  # noqa: E402

REAL_CALL = core.call_anthropic   # §7b 走真的 clients.call_anthropic (假的 anthropic 模块), 别的节打桩
REAL_GET_CACHE, REAL_PUT_CACHE = core.get_cache, core.put_cache   # §14 对着假库测真的缓存读写 (§7 起别的节打桩)

# 投流标注 (D-151 第 13 条) 回包前会去读出处帖投过流的那两路 (10 分钟一次)。§1–§10 的假库不认这两路读数, 这里先换成
# 「读到了, 一篇都没有」: 那几节的卡都是 paid_boost=false、一个字不加。§11 换回真的读法, 对着假库逐条测。
REAL_READ_PAID = core._read_paid_source
core._read_paid_source = lambda sb, table, where, cols, order: []
# 出处帖已经删了的卡 (D-154) 默认开, 每次借阅前会去读 v_notes_vanished (10 分钟一次)。§1–§11 的假库不认这一读, 同样先换成
# 「读到了, 一篇都没有」: 那几节的书架、版本串、读库次数都不因为它变。§12 换回真的读法, 对着假库逐条测。
REAL_READ_VANISHED = core._read_vanished
core._read_vanished = lambda sb: (frozenset(), 0)
# 品类分层 (D-191) 默认开, 每次借阅会去读 TV 项目和写作台映射那两张小表 (10 分钟一次)。§1–§12 测的是分层之前就有的行为
# (老预筛、版本串、在飞合并、回流闸、投流、已删的帖): 那两张表同样先换成「读到了, 一行都没有」, 开关先关着 —— 关着的时候
# 预筛、版本串、缓存键、prompt 和 D-191 之前一字不差 (这一条本身在 §13 钉着)。只借结构不看开关, §1–§12 里照样在跑:
# 夹具里不是本品牌的卡回包不带原文, 那几节只断言本品牌的卡 / 不碰原文。§13 换回真的读法、开关两种状态都跑。
REAL_READ_TIERS = core.T._read_source
core.T._read_source = lambda sb, schema, table, cols: []
SHIPPED_TIERS_DEFAULT = core.T.TIERS_DEFAULT
core.T.TIERS_DEFAULT = False


def card(nid, brand, category, rank, audience=None):
    return {"source_note_id": nid, "brand": brand, "category": category, "rank_score": rank,
            "target_audience": audience, "tier": "爆", "curated_at": "2026-09-01",
            "is_curated": True, "hook_type": "h", "structure": "s", "why_it_worked": "w",
            "transferable_tactic": "t", "raw_excerpt": f"excerpt of {nid}", "synthetic": False}


# 60 张: A 品牌 30 张 rank 最高 (1.90 → 1.61), C 品牌 20 张居中 (1.50 → 1.31), B 品牌 10 张【最低】(1.20 → 1.11)
A = [card(f"A_{i:02d}", "AlphaBrand", "保健品", 1.90 - i * 0.01, ["上班族"]) for i in range(30)]
C = [card(f"C_{i:02d}", "GammaBrand", "美妆", 1.50 - i * 0.01, ["学生党"]) for i in range(20)]
B = [card(f"B_{i:02d}", "BetaBrand", "酒类", 1.20 - i * 0.01, ["夜猫子", "上班族"]) for i in range(10)]
CARDS = A + C + B
ids = lambda cs: [c["source_note_id"] for c in cs]   # noqa: E731

# ⚠️ 夹具里 B 品牌【只有品牌】这一个信号: system_prompt 不提 B 的品类 (酒类) 和人群 (夜猫子)。
#    第一版把三个信号堆在一句话里, 反证 ① (去掉同品牌 +3) 没红 —— B 靠品类 +2 和人群 +1 照样进。
#    每个信号单独钉 (§2 品牌 / §2b 品类 / §2c 人群), 反证才咬得住。
BRIEF = {
    "consumer": "autowriter", "project_id": "p-beta", "brand": "BetaBrand", "project_name": "Beta 夏季新品",
    "system_prompt": "为 BetaBrand 预调酒写小红书种草, 微醺场景", "tactics": ["场景痛点"],
    # delta
    "tactic": "下班微醺", "key_messages": "低度好入口", "target_audience": "25-35 岁女性", "tone": "口语",
    "extra_instructions": "开头强钩子", "draft_topic": "一个人的夜晚怎么喝",
}

# ══ §1 · 上限与直通: 超过 cap 挑 cap 张; 不超过 cap 原样全给 (只排序) ═══════════════════════════
short = core.shortlist(CARDS, BRIEF)
assert len(short) == core.SHORTLIST_CAP == 24, f"应挑 {core.SHORTLIST_CAP} 张, 实得 {len(short)}"
small = core.shortlist(list(reversed(C[:10])), BRIEF)
assert ids(small) == ids(C[:10]), "卡不超过 cap 时必须原样全给、按 rank 降序"
print(f"✓ D-088: 60 张挑 {len(short)} 张; 10 张直通并按 rank 排序")

# ══ §2 · 品牌自己的卡优先 —— B 的 10 张 rank 全库最低, 按 rank 硬切 50 都进不了, 预筛必须全进 ═══════
assert set(ids(B)) <= set(ids(short)), f"品牌自己的卡没进 shortlist: 缺 {sorted(set(ids(B)) - set(ids(short)))}"
print("✓ D-088: 同品牌 10 张 (rank 全库最低) 全部在 shortlist 里")

# ══ §2b/§2c · 品类 +2 与人群 +1 各自单独钉: 没有品牌可对时, 品类词 / 人群词命中的卡要顶上来 ═══════
top8 = ids(sorted(CARDS, key=core._rank_key)[:core.SHORTLIST_GLOBAL_KEEP])
no_brand_cat = {"consumer": "autowriter", "project_id": "p-x", "brand": "", "project_name": "无名项目",
                "system_prompt": "写美妆种草"}                                   # 只命中 C 的品类
rest_c = set(ids(core.shortlist(CARDS, no_brand_cat))) - set(top8)
assert len(rest_c) == 16 and rest_c <= set(ids(C)), f"品类词命中的 C 品牌该填满保留之外的 16 个位子: {sorted(rest_c)}"
no_brand_aud = {"consumer": "autowriter", "project_id": "p-y", "brand": "", "project_name": "无名项目",
                "system_prompt": "写给夜猫子看的内容"}                            # 只命中 B 的人群词
short_aud = core.shortlist(CARDS, no_brand_aud)
assert set(ids(B)) <= set(ids(short_aud)), f"人群词命中的 B 品牌 (rank 最低) 该进 shortlist: {ids(short_aud)}"
print("✓ D-088: 品类词命中 +2、人群词命中 +1 各自单独成立")

# ══ §3 · 跨主题迁移要有料: rank 全局前 8 (全是 A 品牌) 无条件保留 ═══════════════════════════════
assert set(top8) <= set(ids(short)), f"rank 前 {core.SHORTLIST_GLOBAL_KEEP} 没无条件保留: 缺 {sorted(set(top8) - set(ids(short)))}"
assert core.SHORTLIST_GLOBAL_KEEP >= 1, "无条件保留至少要有 1 张"
print(f"✓ D-088: rank 前 {core.SHORTLIST_GLOBAL_KEEP} 张 (别的品牌) 无条件保留")

# ══ §4 · 只看项目级字段: 换 delta 不变、换品牌就变 (block1 的 prompt cache 靠这条) ══════════════════
other_delta = dict(BRIEF, tactic="完全另一个方向", key_messages="别的卖点", target_audience="学生党",
                   tone="正式", extra_instructions="", draft_topic="换个选题")
assert ids(core.shortlist(CARDS, other_delta)) == ids(short), "本次 delta 不该影响 shortlist (同项目内必须稳定)"
gamma = dict(BRIEF, brand="GammaBrand", project_name="Gamma", system_prompt="为 GammaBrand 写美妆种草, 学生党")
short_g = core.shortlist(CARDS, gamma)
rest_g = set(ids(short_g)) - set(top8)        # 无条件保留的 8 张之外的 16 个位子
assert len(rest_g) == 16 and rest_g <= set(ids(C)) and not (set(ids(B)) & set(ids(short_g))), \
    f"换成 Gamma 项目后 8 张保留之外应全是 C 品牌、B 品牌一张不剩: {ids(short_g)}"
print("✓ D-088: 换 delta 结果不变, 换项目结果跟着变")

# ══ §5 · 确定性: 输入乱序结果不变; 输出按 rank 降序 ═══════════════════════════════════════════
shuffled = list(CARDS)
random.Random(7).shuffle(shuffled)
assert ids(core.shortlist(shuffled, BRIEF)) == ids(short), "输入顺序不该影响结果"
assert ids(short) == ids(sorted(short, key=core._rank_key)), "输出必须按 rank_score 降序 (prompt 里的说法不变)"
print("✓ D-088: 乱序输入结果一样, 输出按 rank 降序")

# ══ §6 · 缓存版本看【整架】: 换掉一张没进 shortlist 的卡, 版本串必须变 (TV-03 那课, 边界是整架) ═════
core.get_supabase = lambda *a, **k: object()
core.latest_gate2_run = lambda sb: None
core.fetch_candidates = lambda sb, **kw: list(CARDS)
dry = core.librarian_select(BRIEF, dry_run=True)
assert dry["shelf_count"] == 60 and dry["candidate_count"] == 24, (dry["shelf_count"], dry["candidate_count"])
assert dry["library_version"] == core.library_version(CARDS), "版本串必须按整架算, 不是按 shortlist 算"
out_of_short = next(c for c in CARDS if c["source_note_id"] not in set(ids(short)))
swapped = [dict(c, source_note_id="NEW_X") if c is out_of_short else c for c in CARDS]
core.fetch_candidates = lambda sb, **kw: list(swapped)
dry2 = core.librarian_select(BRIEF, dry_run=True)
assert ids(core.shortlist(swapped, BRIEF)) == ids(short), "换掉的那张本来就不在 shortlist 里, shortlist 不该变"
assert dry2["library_version"] != dry["library_version"], "整架换了一张 (哪怕没进 shortlist) 缓存版本也得变"
assert "NEW_X" not in dry2["prompt"] and out_of_short["source_note_id"] not in dry["prompt"], "没进 shortlist 的卡不该出现在 prompt 里"
print("✓ D-088: 版本串按整架算; 换掉一张没进 shortlist 的卡, 缓存键照样失效")

# ══ §7 · LLM 真正看到的是 shortlist, 且输出封顶 3000 token ═════════════════════════════════════
core.fetch_candidates = lambda sb, **kw: list(CARDS)
core.get_cache = lambda sb, key: None
writes: list = []
core.put_cache = lambda sb, key, brief, lib_v, sel, **kw: writes.append((key, sel, kw.get("select_ms")))
seen: dict = {}


def fake_llm(prompt, model, *, system=None, **kw):
    seen["system"] = system
    seen["kw"] = kw
    return '{"selected": [{"source_note_id": "B_00", "why_relevant": "同品牌微醺场景", "borrow_what": "借开场钩子"},' \
           ' {"source_note_id": "A_00", "why_relevant": "跨主题借结构", "borrow_what": "借三段式骨架"}]}'


core.call_anthropic = fake_llm
st: dict = {}
sel = core.librarian_select(BRIEF, _status_out=st)
assert [s["source_note_id"] for s in sel] == ["B_00", "A_00"] and st["status"] == "ok", (sel, st)
assert sel[0]["hook_type"] == "h" and sel[0]["excerpt"] == "excerpt of B_00", "选中卡要富集卡内容"
assert seen["kw"].get("max_tokens") == core.LIBRARIAN_MAX_TOKENS == 3000, \
    f"输出封顶 3000 token (D-088 定 1000, 12-01 抬到 3000: 思考也占这个数; 再高就不是只动失败的那几次了): 传了 {seen['kw'].get('max_tokens')}"
block1 = seen["system"][0]["text"]
assert block1.count("\n[") == 24, f"LLM 应看到 24 张卡, 实看到 {block1.count(chr(10) + '[')}"
assert all(f"[{nid}]" in block1 for nid in ids(short)) and "[C_19]" not in block1, "LLM 看到的必须恰好是 shortlist"
assert "30 字" in block1, "指令里要写明两句批注各 ≤30 字 (输出封顶靠它, max_tokens 只是兜底)"
assert writes and writes[0][2] is not None, "冷路径结果要进缓存并带 select_ms"
assert [dict(s, paid_boost=False) for s in writes[0][1]] == sel and not any("paid_boost" in s for s in writes[0][1]), \
    "回包 = 进缓存的那份 + paid_boost (没有投流帖时都是 false, 别的一个字不差); 缓存行里不带这个键"
print("✓ D-088: LLM 看到的恰是 shortlist 24 张, max_tokens 封顶 3000 (12-01 从 1000 抬上来), 批注 ≤30 字写进指令, 结果进缓存")


# ══ §7b · 降级分类 (12-01): 回包形状只记固定词和整数; 前面多一段话也取得出; 截断仍降级; 不设开关请求一字不差; 400 闩 ═══════
# 走真的 clients.call_anthropic (假的 anthropic 模块, 不连网): 请求体、回包形状、分类、日志、/health 计数一起核。
from librarian import clients as LCL  # noqa: E402

CANARY = "CANARY-7b-正文不许出去"
SENT: list = []
REPLIES: list = []


class FakeStatusError(Exception):
    def __init__(self, status):
        super().__init__(f"Error code: {status} - invalid_request_error")
        self.status_code = status


def blk(kind, text=""):
    return types.SimpleNamespace(type=kind, text=text) if kind == "text" else types.SimpleNamespace(type=kind, thinking=text)


def reply(*blocks, stop="end_turn", out=120):
    return types.SimpleNamespace(content=list(blocks), stop_reason=stop,
                                 usage=types.SimpleNamespace(input_tokens=10, output_tokens=out))


class _FakeMessages:
    def create(self, **kw):
        SENT.append(kw)
        r = REPLIES.pop(0)
        if isinstance(r, BaseException):
            raise r
        return r


class _FakeClient:
    def __init__(self, **kw):
        self.messages = _FakeMessages()


class _Grab(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines: list = []   # 这一次借阅的 (borrow7b 每次清)
        self.every: list = []   # 整节累计, 从不清: 最后查哨兵用这个

    def emit(self, record):
        line = logging.Formatter("%(levelname)s %(message)s").format(record)
        self.lines.append(line)
        self.every.append(line)


fake_mod = types.ModuleType("anthropic")
fake_mod.Anthropic = _FakeClient
saved_mod = sys.modules.get("anthropic")
sys.modules["anthropic"] = fake_mod
ENV_KEYS = ("ANTHROPIC_BASE_URL", "ANTHROPIC_BASE_URL_BACKUP", "ANTHROPIC_API_KEY_BACKUP", "RELAY_FORCE",
            "PROMPT_CACHE_ENABLED", core.THINKING_ENV)
saved_env7 = {k: os.environ.pop(k, None) for k in ENV_KEYS}   # 这一节自己定: 只有主站、不开 prompt cache、不设 thinking
lib_log = logging.getLogger("flywheel_librarian")
grab = _Grab()
lib_log.addHandler(grab)
saved_level = lib_log.level
lib_log.setLevel(logging.DEBUG)   # DEBUG 也收: 哪一级把回包文字打出去都查得到
core.call_anthropic = REAL_CALL
CLEAN = ('{"selected": [{"source_note_id": "B_00", "why_relevant": "同品牌微醺场景", "borrow_what": "借开场钩子"},'
         ' {"source_note_id": "A_00", "why_relevant": "跨主题借结构", "borrow_what": "借三段式骨架"}]}')
SHOWN = core.shortlist(CARDS, BRIEF)
REQ_KEYS = {"model", "max_tokens", "messages", "system", "timeout"}


def borrow7b(*replies, env=None):
    """借一次: 返回 (selected, status, 这次发出去的请求, 这次的日志行, 这次缓存写了几行)。"""
    REPLIES[:] = list(replies)
    SENT.clear()
    grab.lines.clear()
    n_writes = len(writes)
    if env is None:
        os.environ.pop(core.THINKING_ENV, None)
    else:
        os.environ[core.THINKING_ENV] = env
    st7 = {}
    out = core.librarian_select(dict(BRIEF), _status_out=st7)
    assert not REPLIES, f"假回包没用完: 还剩 {len(REPLIES)} 个"
    return out, st7.get("status"), list(SENT), list(grab.lines), len(writes) - n_writes


def degraded_line(lines):
    hits = [ln for ln in lines if "选取失败" in ln]
    assert len(hits) == 1, f"降级要打一行 (且只有一行): {lines}"
    return hits[0]


d0 = core.degraded_health()
# ① 不设 LIBRARIAN_THINKING: 请求体和以前一样 (只有这五个键, 没有 thinking / extra_body), 提示词就是那两个函数拼出来的;
#    回包整段是 JSON → 走 parse_json, 选出来的卡和打桩那条路一字不差; 成功打一行只有形状的 INFO
base_sel, base_st, sent, lines, nw = borrow7b(reply(blk("text", CLEAN)))
assert base_st == "ok" and [s["source_note_id"] for s in base_sel] == ["B_00", "A_00"] and nw == 1, (base_st, nw)
assert len(sent) == 1 and set(sent[0]) == REQ_KEYS, f"不设 thinking 时请求体的键必须和以前一样: {sorted(sent[0])}"
assert sent[0]["max_tokens"] == core.LIBRARIAN_MAX_TOKENS == 3000
assert sent[0]["messages"] == [{"role": "user", "content": core.build_user_message(BRIEF)}], "user 消息变了"
assert sent[0]["system"] == LCL._flatten_system_blocks(core.build_system_blocks(BRIEF, SHOWN, None)), "system 变了"
core.call_anthropic = lambda *a, **k: CLEAN
stub_sel = core.librarian_select(dict(BRIEF))
core.call_anthropic = REAL_CALL
assert json.dumps(base_sel, ensure_ascii=False, sort_keys=True) == json.dumps(stub_sel, ensure_ascii=False, sort_keys=True), \
    "走真 call_anthropic 和打桩选出来的卡必须一字不差"
for ok_raw in (CLEAN, "```json\n" + CLEAN + "\n```"):
    assert core.extract_selection(ok_raw) == core.parse_json(ok_raw) is not None, "整段是 JSON (含 ``` 包着) 时结果和以前一样"
ok_lines = [ln for ln in lines if "librarian select ok:" in ln]
assert len(ok_lines) == 1 and ok_lines[0].startswith(
    f"INFO librarian select ok: stop=end_turn out_tok=120 blocks=t1/k0/o0 text_len={len(CLEAN)} lead=brace n=2 ms="), \
    f"成功打一行 INFO, 只有形状和耗时: {lines}"
assert core.degraded_health() == d0, "成功不记降级"

# ② 前面多一段话 / 包了 ``` / 前面有个配不上的花括号: 取第一个带 selected 列表的完整对象, 照常选出卡
for prose in ("好的, 我按要求挑了两张 (" + CANARY + "):\n```json\n" + CLEAN + "\n```\n以上。",
              "说明 {见下} 和 {\"x\": 1}:\n" + CLEAN + "\n完", "先给答案:\n" + CLEAN + "\n再贴一遍:\n" + CLEAN):
    assert core.parse_json(prose) is None, "夹具要让老的整段解析失败, 不然测不到"
    sel7, st7, sent, lines, nw = borrow7b(reply(blk("thinking", CANARY), blk("text", prose), out=900))
    assert st7 == "ok" and [s["source_note_id"] for s in sel7] == ["B_00", "A_00"] and nw == 1, \
        f"前面多一段话也该取得出 selected: {st7} {sel7}"
    assert json.dumps(sel7, ensure_ascii=False, sort_keys=True) == json.dumps(base_sel, ensure_ascii=False, sort_keys=True)
assert core.degraded_health() == d0

# ②b 宽路只认恰好一个、列表不空的 (12-01 复核): 先引了个空的再给答案 / 草稿 + 最终 / 只有空列表 → 降级 (parse_prose), 不进缓存
#     (宽路上的空列表要是算 no_match, [] 会进缓存, 同一个 brief 之后再也不调模型)。整段就是 {"selected": []} 照旧 no_match、进缓存
DRAFT = '{"selected": [{"source_note_id": "B_00", "why_relevant": "草稿", "borrow_what": "草稿"}]}'
for prose in ('如果都不合适我会返回 {"selected": []}。实际 (' + CANARY + '):\n' + CLEAN,
              "草稿 " + DRAFT + "\n最终 " + CLEAN, '没有合适的: {"selected": []}', '没有合适的: ```json\n{"selected": []}\n```\n抱歉',
              "草稿 " + DRAFT + "\n最终 " + CLEAN[:CLEAN.index('"A_00"') + 10]):   # 完整的草稿 + 截断的最终 (Codex 12-01): 不拿草稿顶
    assert core.parse_json(prose) is None and core.extract_selection(prose) is None, prose
    sel7, st7, sent, lines, nw = borrow7b(reply(blk("text", prose), out=300))
    line = degraded_line(lines)
    assert (sel7, st7, nw) == ([], "degraded", 0) and f"class=parse_prose stop=end_turn out_tok=300 blocks=t1/k0/o0 text_len={len(prose)} lead=text" in line, \
        f"宽路取到两个不一样的 / 只有空列表要降级、不进缓存: {st7} {nw} {line}"
sel7, st7, sent, lines, nw = borrow7b(reply(blk("text", '{"selected": []}')))
assert (sel7, st7, nw) == ([], "no_match", 1), f"整段就是空列表: 和以前一样 no_match、进缓存 ({st7} {nw})"

# ③ 截断的半截 JSON 仍然降级 (不拼残片): 停在 max_tokens → max_tokens; 停在 end_turn → parse_prose。不进缓存, 不带 traceback
cut = CLEAN[:CLEAN.index('"A_00"') + 10]
assert core.extract_selection(cut) is None, "截断的半截取不出 (第一张卡那个完整的 {} 没有 selected, 不算)"
for stop, want in (("max_tokens", "max_tokens"), ("end_turn", "parse_prose")):
    sel7, st7, sent, lines, nw = borrow7b(reply(blk("thinking", CANARY), blk("text", cut), stop=stop, out=3000))
    line = degraded_line(lines)
    assert (sel7, st7, nw) == ([], "degraded", 0), (sel7, st7, nw)
    assert f"class={want} stop={stop} out_tok=3000 blocks=t1/k1/o0 text_len={len(cut)} lead=brace err=LibrarianReplyError" in line \
        and "Traceback" not in line, line

# ④ 只有思考、没有文字 → parse_empty; 拒答 → refusal; 中转站回了不认识的停止原因 → other (不原样进日志)
for rep, want, frag in ((reply(blk("thinking", CANARY), out=1000), "parse_empty", "stop=end_turn out_tok=1000 blocks=t0/k1/o0 text_len=0 lead=none"),
                        (reply(stop="refusal", out=5), "refusal", "stop=refusal out_tok=5 blocks=t0/k0/o0 text_len=0 lead=none"),
                        (reply(blk("text", ""), stop=CANARY, out=7), "parse_empty", "stop=other out_tok=7 blocks=t1/k0/o0 text_len=0"),
                        (reply(blk("text", CANARY + " 没有合适的卡"), out=9), "parse_prose",
                         f"stop=end_turn out_tok=9 blocks=t1/k0/o0 text_len={len(CANARY) + 7} lead=text")):
    sel7, st7, sent, lines, nw = borrow7b(rep)
    line = degraded_line(lines)
    assert (sel7, st7, nw) == ([], "degraded", 0) and f"class={want} {frag}" in line, line

# ⑤ 调用本身失败 (401) → other, 照旧带 traceback; 形状是空的 (call_anthropic 一开头就清空 meta)
sel7, st7, sent, lines, nw = borrow7b(FakeStatusError(401))
line = degraded_line(lines)
assert (sel7, st7, nw, len(sent)) == ([], "degraded", 0, 1) and "class=other stop=- out_tok=- " in line \
    and "err=FakeStatusError" in line and "Traceback" in line, line

# ⑥ meta 只有形状、没有文字: 正文 / 思考 / 停止原因里的哨兵一个都不进 meta; 抛异常时 meta 是空的
meta: dict = {"stale": 1}
REPLIES[:] = [reply(blk("thinking", CANARY), blk("text", CANARY + CLEAN), blk("tool_use"), stop=CANARY, out=42)]
assert REAL_CALL("p", "m", meta=meta) == CANARY + CLEAN
assert meta == {"stop_reason": "other", "output_tokens": 42, "text_blocks": 1, "thinking_blocks": 1, "other_blocks": 1,
                "text_len": len(CANARY + CLEAN)}, f"meta 只能是形状: {meta}"
assert all(v is None or isinstance(v, int) or v in (*LCL.STOP_WORDS, "other", "none") for v in meta.values())
meta = {"stale": 1}
REPLIES[:] = [FakeStatusError(401)]
try:
    REAL_CALL("p", "m", meta=meta)
    raise AssertionError("401 该抛")
except FakeStatusError:
    pass
assert meta == {}, f"抛异常时 meta 该是空的 (不留上一次的): {meta}"

# ⑦ LIBRARIAN_THINKING: 设成认识的值才发 (走 extra_body, 别的键不变); 401 不闩; 一次 400 → 这次降级、不在请求里重试,
#    之后本进程不再发; 不认识的值不发
os.environ[core.THINKING_ENV] = "on"
assert core.thinking_param() is None, "不认识的值不发"
sel7, st7, sent, lines, nw = borrow7b(reply(blk("text", CLEAN)), env="on")
assert st7 == "ok" and set(sent[0]) == REQ_KEYS
sel7, st7, sent, lines, nw = borrow7b(FakeStatusError(401), env="between_tools")
assert st7 == "degraded" and sent[0]["extra_body"] == {"thinking": {"type": "between_tools"}} \
    and set(sent[0]) == REQ_KEYS | {"extra_body"} and not core._THINKING_DROPPED.is_set(), "401 不闩"
sel7, st7, sent, lines, nw = borrow7b(FakeStatusError(400))
assert st7 == "degraded" and len(sent) == 1 and set(sent[0]) == REQ_KEYS and not core._THINKING_DROPPED.is_set() \
    and core.degraded_health()["thinking_dropped"] == d0["thinking_dropped"], "没带 thinking 的 400 不闩、不记"
sel7, st7, sent, lines, nw = borrow7b(FakeStatusError(400), env="between_tools")
line = degraded_line(lines)
assert (sel7, st7, len(sent)) == ([], "degraded", 1) and sent[0]["extra_body"] == {"thinking": {"type": "between_tools"}}, \
    f"400 那次降级, 只发了一次 (不在请求里重试): {st7} {len(sent)}"
assert core._THINKING_DROPPED.is_set() and core.thinking_param() is None and "class=other" in line \
    and any(core.THINKING_ENV in ln for ln in lines), "400 之后闩住, 打一行说明"
sel7, st7, sent, lines, nw = borrow7b(reply(blk("text", CLEAN)), env="between_tools")
assert st7 == "ok" and set(sent[0]) == REQ_KEYS, f"闩住之后环境变量还在也不发: {sorted(sent[0])}"
sel7, st7, sent, lines, nw = borrow7b(FakeStatusError(400), env="between_tools")
assert core.degraded_health()["thinking_dropped"] == d0["thinking_dropped"] + 1, "闩只记一次"

# ⑦b 开了 PROMPT_CACHE_ENABLED (system 是带 cache_control 的块): 带 thinking 的 400 不走 cache_control 降级重发 (那一发还带着
#     thinking, 等于在请求里重试), 不记 prompt_cache_fallbacks, 照样闩; 没带 thinking 的 400 照旧走那一发 (去掉缓存块)、不闩
os.environ["PROMPT_CACHE_ENABLED"] = "1"
core._THINKING_DROPPED.clear()
fb0 = LCL.prompt_cache_fallbacks_snapshot()["count"]
sel7, st7, sent, lines, nw = borrow7b(FakeStatusError(400), env="between_tools")
assert (st7, len(sent)) == ("degraded", 1) and isinstance(sent[0]["system"], list) and "extra_body" in sent[0] \
    and LCL.prompt_cache_fallbacks_snapshot()["count"] == fb0 and core._THINKING_DROPPED.is_set(), \
    f"带 thinking 的 400: 只发一次、不算 cache_control 降级、闩住 ({st7} 发了 {len(sent)} 次)"
core._THINKING_DROPPED.clear()
sel7, st7, sent, lines, nw = borrow7b(FakeStatusError(400), FakeStatusError(400))
assert (st7, len(sent)) == ("degraded", 2) and isinstance(sent[0]["system"], list) and isinstance(sent[1]["system"], str) \
    and LCL.prompt_cache_fallbacks_snapshot()["count"] == fb0 + 1 and not core._THINKING_DROPPED.is_set(), \
    "没带 thinking 的 400: cache_control 降级照旧 (去掉缓存块重发一次), 不闩"
os.environ.pop("PROMPT_CACHE_ENABLED", None)

# ⑦c 两个请求同时被 400: 查和置在一把锁里, 只记一次、只打一行 (查的时候故意慢一点, 让两个线程都挤进来)
core._THINKING_DROPPED.clear()
dr0 = core.degraded_health()["thinking_dropped"]
real_is_set = core._THINKING_DROPPED.is_set
core._THINKING_DROPPED.is_set = lambda: (real_is_set(), time.sleep(0.05))[0]   # 先读、再慢: 读到的是旧值
grab.lines.clear()
racers = [threading.Thread(target=core._drop_thinking) for _ in range(2)]
for t in racers:
    t.start()
for t in racers:
    t.join()
del core._THINKING_DROPPED.is_set
assert core.degraded_health()["thinking_dropped"] == dr0 + 1 and sum(core.THINKING_ENV in ln for ln in grab.lines) == 1, \
    f"两个 400 同时到只记一次: {core.degraded_health()['thinking_dropped'] - dr0}"
d1 = core.degraded_health()

# ⑧ /health 的 select.degraded: 按分类计数 (只有整数), 和上面打出来的分类一致; 哨兵不进日志、计数、状态
want = {"parse_prose": 7, "max_tokens": 1, "parse_empty": 2, "refusal": 1, "other": 7}
assert {k: d1[k] - d0[k] for k in want} == want and d1["total"] - d0["total"] == sum(want.values()), (d0, d1)
assert d1["thinking_dropped"] - d0["thinking_dropped"] == 3, "闩: ⑦ 一次、⑦b 一次、⑦c 一次"
assert all(isinstance(v, int) and not isinstance(v, bool) for v in d1.values()) and set(d1) == set(d0)
assert len(grab.every) >= 25 and any("选取失败" in ln for ln in grab.every), "累计的日志要真收到了 (不然下面查了个寂寞)"
assert not any(CANARY in ln for ln in grab.every) and CANARY not in json.dumps(d1, ensure_ascii=False), \
    "哨兵 (回包正文 / 思考 / 停止原因里放的) 不能进这一节的任何一行日志、计数"

core._THINKING_DROPPED.clear()
lib_log.removeHandler(grab)
lib_log.setLevel(saved_level)
for k, v in saved_env7.items():
    os.environ.pop(k, None)
    if v is not None:
        os.environ[k] = v
if saved_mod is not None:
    sys.modules["anthropic"] = saved_mod
else:
    sys.modules.pop("anthropic", None)
print("✓ 12-01 降级分类: 不设 LIBRARIAN_THINKING 请求体和以前一样、选出的卡一字不差; 前面多一段话也取得出, 宽路只认恰好一个、"
      "列表不空的; 截断仍降级; 分类 parse_empty / parse_prose / max_tokens / refusal / other; meta 和日志不带回包文字; "
      "400 一次就闩住、不在请求里重试 (prompt cache 开着也是), 没带 thinking 的 400 不闩")


def pick(*nids):
    return '{"selected": [' + ", ".join(
        '{"source_note_id": "%s", "why_relevant": "第 %d 条", "borrow_what": "借结构"}' % (n, i)
        for i, n in enumerate(nids)) + "]}"


# ══ §8 · 选卡去重 (F14a): 同一张卡模型挑了两遍只留第一遍, 重复的不占 5 张的名额 ═══════════════════════
core.call_anthropic = lambda *a, **k: pick("B_00", "A_00", "B_00", "B_00", "A_01", "A_00", "A_02", "A_03", "A_04")
writes.clear()
st = {}
sel = core.librarian_select(BRIEF, _status_out=st)
assert [s["source_note_id"] for s in sel] == ["B_00", "A_00", "A_01", "A_02", "A_03"] and st["status"] == "ok", \
    f"同一张卡只该留一遍, 重复的不占名额: {[s['source_note_id'] for s in sel]}"
assert [s["why_relevant"] for s in sel[:2]] == ["第 0 条", "第 1 条"], "留的是第一遍的批注"
assert [s["source_note_id"] for s in writes[-1][1]] == ["B_00", "A_00", "A_01", "A_02", "A_03"], "进缓存的那份也没有重复"
core.call_anthropic = lambda *a, **k: pick("B_00", "B_00")
assert [s["source_note_id"] for s in core.librarian_select(BRIEF)] == ["B_00"], "只挑了一张、挑了两遍 → 一张"
print("✓ F14a: 同一张卡回来几遍只留第一遍, 不占名额, 缓存里也没有重复")

# ══ §9 · 同一个请求在飞的合并 (AU-F09): 第二个等第一个、拿同一份结果; 失败不传下去; 等有上限 ═══════════
logging.getLogger("flywheel_librarian").disabled = True   # ②–④ 故意让模型 / 查库失败、让等待超时, 那几段日志不用进 CI 输出
KEY = core.librarian_select(BRIEF, dry_run=True)["cache_key"]
OTHER = dict(BRIEF, draft_topic="换个选题")          # 换了 delta → 另一个 cache_key, 不该并
real_board = core._board
joined = threading.Event()


def spy_board(key):                                   # 第二个请求拿到在飞的那条登记时点一下, 主线程才放行领头那次
    flight, lead = real_board(key)
    if not lead:
        joined.set()
    return flight, lead


core._board = spy_board


def race(first_llm, *, wait_join=True):
    """两个线程借同一个 brief: 第一个卡在 first_llm 里, 等第二个并上来再放行。返回 (两边结果, 模型被调了几次)。"""
    gate, entered, calls, out = threading.Event(), threading.Event(), [], {}
    joined.clear()

    def llm(prompt, model, *, system=None, **kw):
        calls.append(1)
        if len(calls) > 1:                            # 只有领头那次卡住; 再有人调模型就是没并上
            return pick("A_05")
        entered.set()
        assert gate.wait(20), "领头那次没被放行"
        return first_llm()

    def borrow(name):
        st = {}
        try:
            out[name] = (core.librarian_select(dict(BRIEF), _status_out=st), st.get("status"))
        except Exception as exc:  # noqa: BLE001
            out[name] = (exc, "raised")

    core.call_anthropic = llm
    t1 = threading.Thread(target=borrow, args=("first",), daemon=True)   # daemon: 断言红了进程照样退得出去
    t1.start()
    assert entered.wait(20), "领头那次没走到模型"
    t2 = threading.Thread(target=borrow, args=("second",), daemon=True)
    t2.start()
    if wait_join:
        assert joined.wait(20), "第二个请求没并到在飞的那次上"
    return gate, calls, out, (t1, t2)


def finish(gate, threads):
    gate.set()
    for t in threads:
        t.join(20)
        assert not t.is_alive(), "线程没结束 (等在飞的那次没被叫醒?)"


# ① 正常: 模型只调一次, 两边拿到一样的卡、各自一份; 换 delta / use_cache=False 的请求不等
writes.clear()
merged0 = core.MERGE_STATS["merged"]
gate, calls, out, threads = race(lambda: pick("B_00", "A_00"))
assert [s["source_note_id"] for s in core.librarian_select(OTHER)] == ["A_05"] and len(calls) == 2, \
    "brief 不一样 (另一个 cache_key) 不该等在飞的那次"
assert [s["source_note_id"] for s in core.librarian_select(BRIEF, use_cache=False)] == ["A_05"] and len(calls) == 3, \
    "use_cache=False 是强制重跑, 不并"
finish(gate, threads)
(first, st1), (second, st2) = out["first"], out["second"]
assert len(calls) == 3, f"同一个请求在飞时第二个不该再调模型: 模型被调了 {len(calls)} 次 (该是领头 1 次 + 上面两次)"
assert [s["source_note_id"] for s in first] == ["B_00", "A_00"] and second == first and (st1, st2) == ("ok", "ok"), out
assert second is not first and second[0] is not first[0], "后到的拿的是拷贝, 不是领头那次的同一个对象"
assert len([w for w in writes if w[0] == KEY]) == 1, "这个 cache_key 只写一次缓存"
assert core.MERGE_STATS["merged"] == merged0 + 1 and KEY not in core._FLIGHTS and not core._FLIGHTS, \
    f"并了一次要记数, 结束后登记清空: {core.MERGE_STATS} {len(core._FLIGHTS)}"

# ② 领头那次降级 (模型挂了): 后到的一起拿降级结果、不自己再试; 登记摘掉、不进缓存, 再来的请求照常重新选
writes.clear()


def boom():
    raise RuntimeError("relay down")


gate, calls, out, threads = race(boom)
finish(gate, threads)
assert out["first"] == ([], "degraded") and out["second"] == ([], "degraded") and len(calls) == 1, \
    f"领头那次降级, 后到的拿同一个降级结果, 不再付一次: {out} 模型 {len(calls)} 次"
assert not core._FLIGHTS and not writes, "降级不进缓存, 登记要在 finally 里摘掉"
core.call_anthropic = lambda *a, **k: pick("B_00")
st = {}
assert [s["source_note_id"] for s in core.librarian_select(BRIEF, _status_out=st)] == ["B_00"] and st["status"] == "ok", \
    "一次失败不能传下去: 之后同一个请求照常选得到卡"

# ③ 领头那次崩了 (异常抛出去, 没有结果可拿): 后到的自己选, 和没有合并时一样
real_get = core.get_cache
state = {"n": 0}
gate3, entered3 = threading.Event(), threading.Event()


def flaky_get(sb, key):
    state["n"] += 1
    if state["n"] == 1:
        entered3.set()
        assert gate3.wait(20)
        raise RuntimeError("db down")
    return None


core.get_cache = flaky_get
out = {}


def borrow3(name):
    st = {}
    try:
        out[name] = (core.librarian_select(dict(BRIEF), _status_out=st), st.get("status"))
    except Exception as exc:  # noqa: BLE001
        out[name] = (type(exc).__name__, "raised")


joined.clear()
t1 = threading.Thread(target=borrow3, args=("first",), daemon=True)
t1.start()
assert entered3.wait(20)
t2 = threading.Thread(target=borrow3, args=("second",), daemon=True)
t2.start()
assert joined.wait(20)
finish(gate3, (t1, t2))
core.get_cache = real_get
assert out["first"] == ("RuntimeError", "raised"), out
assert [s["source_note_id"] for s in out["second"][0]] == ["B_00"] and out["second"][1] == "ok" and not core._FLIGHTS, \
    f"领头那次崩了, 后到的该自己选出卡来: {out}"

# ④ 等有上限: 等满了就摘掉卡住的那条登记、自己选; 卡住的那次后来落地, 不许把别人新登记的那条摘了
core.MERGE_WAIT_S, keep = 0.3, core.MERGE_WAIT_S
timeouts0 = core.MERGE_STATS["wait_timeouts"]
gate, calls, out, threads = race(lambda: pick("B_00"))
threads[1].join(20)
assert not threads[1].is_alive() and [s["source_note_id"] for s in out["second"][0]] == ["A_05"] and len(calls) == 2, \
    f"等满 {core.MERGE_WAIT_S} 秒后第二个请求该自己选: {out.get('second')}"
assert KEY not in core._FLIGHTS and core.MERGE_STATS["wait_timeouts"] == timeouts0 + 1, "卡住的那条登记要摘掉、记一次数"
newer, lead = real_board(KEY)                         # 这时又来一个同样的请求, 它当领头
assert lead
finish(gate, threads[:1])
assert core._FLIGHTS.get(KEY) is newer, "卡住的那次落地时只能摘自己那条登记"
core._land(KEY, newer, None)
assert not core._FLIGHTS and out["first"][1] == "ok"
core.MERGE_WAIT_S = keep
assert core.MERGE_WAIT_S >= 60, "等的上限不能比领头那次模型整轮 (60 秒) 短, 否则正常慢的那次也会被重选一遍"
core._board = real_board
logging.getLogger("flywheel_librarian").disabled = False
print("✓ AU-F09: 同一个请求在飞时第二个等它、拿同一份拷贝 (模型只调一次); 降级一起拿、不传下去; 崩了 / 等满了自己选")

# ══ §10 · 回流闸 (D-151): 出处帖被闸挡下的卡不进书架; 2026-11-16 起默认开 (D-156), 关着和以前一字不差; 读不到 / 读不懂就不筛 ═══════════
logging.getLogger("flywheel_librarian").disabled = True   # 下面故意让读库失败、让品牌保底触发, 那几行日志不用进 CI 输出
saved_env = os.environ.pop(core.RETURN_GATE_ENV, None)    # 这一节自己定开关, 不看跑它的机器上设了什么
saved_default, saved_clock, saved_chunk = core.RETURN_GATE_DEFAULT, core._gate_clock, core.RETURN_GATE_CHUNK
clock = [1000.0]
core._gate_clock = lambda: clock[0]


class GateSB:
    """假库: 只会 autowriter.tv_note_links 的 select(...).in_(note_id, [...]).execute(), 记下每次请求问了几个 id。"""

    def __init__(self, rows=(), fail=None):
        self.rows, self.fail, self.calls = {r["note_id"]: r for r in rows}, fail, []

    def schema(self, name):
        self._schema = name
        return self

    def table(self, name):
        self._table = name
        return self

    def select(self, cols):
        self._cols = cols
        return self

    def in_(self, col, vals):
        assert col == "note_id"
        self._vals = list(vals)
        return self

    def execute(self):
        self.calls.append((self._schema, self._table, self._cols, len(self._vals)))
        if self.fail is not None:
            raise self.fail
        return types.SimpleNamespace(data=[dict(self.rows[v]) for v in self._vals if v in self.rows])


def gate_row(nid, gate, *reasons, raw=None):
    return {"note_id": nid, "gate": gate, "gate_reasons": {"reasons": list(reasons)} if raw is None else raw[0]}


def use(sb, *, fresh=True):
    """换一个库; fresh = 像刚起的进程 (没有上一次读到的结论, 计数清零)。"""
    core.get_supabase = lambda *a, **k: sb
    if fresh:
        core._GATE.update(at=None, blocked=None)
        core.GATE_STATS.update(read_ok=None, columns=None, read_errors=0, verdicts=0, unreadable=0,
                               would_drop=0, brands_kept=0)
    return sb


def shelf():
    d = core.librarian_select(BRIEF, dry_run=True)
    return d["shelf_count"], d["library_version"], d["cache_key"], d["prompt"]


GATED = [gate_row("A_00", "withdrawn", "withdrawn"),            # rank 全库第一 (无条件保留的那 8 张里): 也要拿掉
         gate_row("A_01", "unsure", "unsure"), gate_row("A_02", "hold", "hold"),
         gate_row("B_00", "fail", "efficacy"), gate_row("B_02", "fail", "not_clean", "risk"),
         gate_row("B_01", "fail", "not_clean"),                 # 只有 not_clean: 照借 (D-133 第 1 条; owner 11-12 定了照借、卡上写明, §11)
         gate_row("A_03", "pass"),
         gate_row("A_04", None, raw=[None]),                    # 这一行还没分过类
         gate_row("A_05", "fail", raw=["efficacy"]),            # gate_reasons 是字符串: 读不懂 → 留
         gate_row("A_06", "fail", raw=[{"reasons": "efficacy"}]),
         gate_row("A_07", "fail", raw=[{"reasons": [{"name": "efficacy"}]}]),
         gate_row("A_08", "pass", "efficacy"),                  # 类别和原因对不上: 按 pass 留
         gate_row("C_00", "later", "efficacy")]                 # 不认识的类别 → 留
DROPPED = {"A_00", "A_01", "A_02", "B_00", "B_02"}
OFF = (60, dry["library_version"], dry["cache_key"], dry["prompt"])      # §6 算的: 没有闸时的书架、版本串、缓存键、prompt

# ① 开关关着 (代码默认关; 环境变量写 0 / off 也是关): tv_note_links 一次都不读, 书架、版本串、缓存键、prompt 和 §6 一字不差
#    (回包不在这句话里: 第 13 条的投流标注不看开关, 见 §11)
shipped = core.return_gate_enabled()                    # 环境变量没设 → 就是代码默认
core.RETURN_GATE_DEFAULT = False
sb = use(GateSB(GATED))
assert shelf() == OFF and not sb.calls, f"开关关着不该读库、不该动书架: 读了 {len(sb.calls)} 次"
assert OFF[2] == core.cache_key(BRIEF, core.library_version(CARDS)), "关着时缓存键就是以前那条算法"
whole = list(CARDS)
assert core._drop_gated(sb, whole) is whole and not sb.calls, "关着时原样返回同一个 list"
core.call_anthropic = lambda *a, **k: pick("B_00", "A_00")
assert [s["source_note_id"] for s in core.librarian_select(BRIEF)] == ["B_00", "A_00"] and not sb.calls, \
    "关着时被闸挡下的帖的卡照旧借得出去 (和以前一样)"
assert core.gate_health()["on"] is False and core.gate_health()["read_age_s"] is None
for raw, want in (("1", True), ("true", True), ("ON", True), ("0", False), ("off", False), ("", False)):
    os.environ[core.RETURN_GATE_ENV] = raw
    assert core.return_gate_enabled() is want, f"LIBRARIAN_RETURN_GATE={raw!r} 该是 {want}"
core.RETURN_GATE_DEFAULT = True
os.environ[core.RETURN_GATE_ENV] = "0"
assert core.return_gate_enabled() is False and shelf() == OFF and not sb.calls, "代码默认开了, 环境变量写 0 仍然关得掉"
del os.environ[core.RETURN_GATE_ENV]
assert core.return_gate_enabled() is True, "环境变量没设 → 听代码默认 (开的那个 PR 只改 core.RETURN_GATE_DEFAULT 一行)"

# ② 开着: 挡卡的五种原因拿掉, 只有 not_clean / pass / 没结论 / 读不懂的都留; 在预筛之前拿, 给模型的还是满 24 张
gate_seen: dict = {}


def gate_llm(prompt, model, *, system=None, **kw):
    gate_seen["system"] = system
    return pick("B_00", "B_01", "A_00", "A_03")


core.call_anthropic = gate_llm
n, v_on, k_on, _ = shelf()
kept = [c for c in CARDS if c["source_note_id"] not in DROPPED]
assert n == 55 and v_on == core.library_version(kept) != OFF[1] and k_on != OFF[2], \
    f"书架该剩 55 张、版本串按筛过的书架算 (卡一被挡缓存键就换): {n}"
st = {}
sel = core.librarian_select(BRIEF, _status_out=st)
assert [s["source_note_id"] for s in sel] == ["B_01", "A_03"] and st["status"] == "ok", \
    f"模型硬挑被挡的卡也拿不到 (不在候选里): {[s['source_note_id'] for s in sel]}"
block1 = gate_seen["system"][0]["text"]
assert block1.count("\n[") == 24, f"在预筛之前拿掉: 给模型的还是满 24 张, 实际 {block1.count(chr(10) + '[')}"
assert not [x for x in DROPPED if f"[{x}]" in block1], "被挡的卡不该出现在给模型的候选里"
assert all(f"[{x}]" in block1 for x in ("B_01", "B_03", "A_03", "A_04", "A_05", "A_06", "A_07")), \
    "只有 not_clean、pass、没分过类、读不懂的卡都要留在候选里"
h = core.gate_health()
assert h == {"on": True, "read_age_s": 0, "read_ok": True, "columns": True, "read_errors": 0, "verdicts": 8,
             "unreadable": 4, "would_drop": 5, "brands_kept": 0}, h
assert all(x is None or isinstance(x, (bool, int)) for x in h.values()), "/health 里只有布尔、整数和 None"
assert sb.calls == [("autowriter", "tv_note_links", "note_id, gate, gate_reasons", 60)], \
    f"两次借阅 + 一次 dry-run 只读一次库 (10 分钟内不重读): {sb.calls}"

# ③ 10 分钟读一次: 期间库里的结论变了也不重读; 过了 10 分钟才读到
sb.rows["B_01"] = gate_row("B_01", "fail", "not_clean", "efficacy")
clock[0] += core.RETURN_GATE_TTL_S - 1
assert shelf()[0] == 55 and len(sb.calls) == 1, "10 分钟内不重读"
clock[0] += 2
assert shelf()[0] == 54 and len(sb.calls) == 2 and core.gate_health()["would_drop"] == 6, "过了 10 分钟重读一次"
assert core.RETURN_GATE_TTL_S == 600, "decisions: 每个进程最多 10 分钟读一次"

# ④ 读失败: 沿用上一次读成的结论 (书架不抖), 失败那次也占着 10 分钟; 一次都没读成过 → 不筛。都不往借阅里抛
sb.fail = RuntimeError("PostgREST down")
clock[0] += core.RETURN_GATE_TTL_S + 1
assert shelf()[0] == 54 and len(sb.calls) == 3, "读失败时沿用上一次读到的结论"
assert shelf()[0] == 54 and len(sb.calls) == 3, "失败之后 10 分钟内也不再去撞库"
h = core.gate_health()
assert (h["read_ok"], h["read_errors"]) == (False, 1), h
sb = use(GateSB(GATED, fail=RuntimeError("PostgREST down")))
assert shelf() == OFF and len(sb.calls) == 1, "一次都没读成过: 不筛, 和关着一样"
st = {}
assert [s["source_note_id"] for s in core.librarian_select(BRIEF, _status_out=st)] == ["B_00", "B_01", "A_00", "A_03"] \
    and st["status"] == "ok", "读闸失败不影响借阅"
use(object())                                           # 连 .schema 都没有的库
assert shelf() == OFF, "库对象不对也不许抛进借阅"
sb = use(GateSB(GATED, fail=RuntimeError("{'code': '42703', 'message': 'column tv_note_links.gate does not exist'}")))
assert shelf() == OFF, "aw 迁移 020 没跑 (没有这两列): 不筛"
h = core.gate_health()
assert (h["columns"], h["read_ok"], h["read_errors"], h["would_drop"]) == (False, True, 0, 0), \
    f"没有这两列不是读库故障, 不记 read_errors: {h}"

# ⑤ 品牌保底: 一个品牌的卡全被挡 → 这个品牌的卡全留、记一笔; 没全挡的照筛; 没写品牌的卡不算一个品牌
sb = use(GateSB([gate_row(f"B_{i:02d}", "withdrawn", "withdrawn") for i in range(10)] + [GATED[0]]))
n, _, _, prompt_b = shelf()
assert n == 59 and all(f"[B_{i:02d}]" in prompt_b for i in range(10)) and "[A_00]" not in prompt_b, \
    f"B 品牌 10 张全被挡 → 全留; A_00 照样拿掉: 书架 {n}"
h = core.gate_health()
assert (h["would_drop"], h["brands_kept"]) == (1, 1), h
sb = use(GateSB([gate_row(f"B_{i:02d}", "withdrawn", "withdrawn") for i in range(9)]))
assert shelf()[0] == 51 and core.gate_health()["brands_kept"] == 0, "挡了 9 张、还剩 1 张: 不触发保底"
nameless = [dict(card("N_00", None, "保健品", 0.5)), dict(card("N_01", "", "保健品", 0.4))] + CARDS
sb = use(GateSB([gate_row("N_00", "hold", "hold"), gate_row("N_01", "hold", "hold")]))
assert ids(core._drop_gated(sb, nameless)) == ids(CARDS), "没写品牌的卡全被挡也照筛 (它们不是一个品牌)"

# ⑥ 分批: 一批不超过 RETURN_GATE_CHUNK 个 id (.in_ 走 URL)
core.RETURN_GATE_CHUNK = 25
sb = use(GateSB(GATED))
assert shelf()[0] == 55 and [c[3] for c in sb.calls] == [25, 25, 10], sb.calls
assert saved_chunk <= 200

# ⑦ hold 不看细项: 写作台把搁置的细项记在 gate_reasons.hold 里 (只给人看), 馆员只认 reasons 里的 hold —— 哪种细项都挡。
#    11-12 复审: 最初 short_body 是「正文不到 50 字」, 书架上 13 张爆 / 大爆的卡会因此一直借不出去。那是闸判错了类
#    (短帖不会变长, 不是「还没到齐」), 改在写作台那头: short_body 现在只指正文是空的, 有字的短帖照走后面几步。所以馆员
#    这里不为它开口子 —— 正文是空的帖的卡不该借
core.RETURN_GATE_CHUNK = saved_chunk
HOLDS = [dict(gate_row(nid, "hold", "hold"), gate_reasons={"reasons": ["hold"], "hold": list(details)})
         for nid, details in (("C_10", ["short_body"]), ("C_11", ["scheduled"]), ("C_12", ["no_publish_time", "short_body"]),
                              ("C_13", ["synthetic"]), ("C_14", []))]
sb = use(GateSB(HOLDS))
left = ids(core._drop_gated(sb, list(CARDS)))
assert sorted(set(ids(CARDS)) - set(left)) == [f"C_{i}" for i in range(10, 15)], \
    f"hold 不管细项是什么都挡 (正文是空的也是还没到齐): 拿掉了 {sorted(set(ids(CARDS)) - set(left))}"
h = core.gate_health()
assert (h["verdicts"], h["unreadable"], h["would_drop"]) == (5, 0, 5), f"带着细项的 hold 是读得懂的结论: {h}"

core.RETURN_GATE_DEFAULT, core._gate_clock, core.RETURN_GATE_CHUNK = saved_default, saved_clock, saved_chunk
if saved_env is not None:
    os.environ[core.RETURN_GATE_ENV] = saved_env
use(object())
assert core.CARD_BLOCKING_REASONS == {"withdrawn", "hold", "risk", "efficacy", "unsure"}, \
    "挡卡的原因是这五个; not_clean 不在里面 (owner 11-12: 投流起量的卡照借、卡上写明, D-151 第 13 条; 要改先有 owner 的决定和新 D 号)"
logging.getLogger("flywheel_librarian").disabled = False
print(f"✓ D-151: 回流闸关着候选 / 版本串 / 缓存键 / prompt 和以前一字不差 (不读 tv_note_links); 开着拿掉五种原因的卡、只有 not_clean 的照借; 没结论 / 读不懂 / 读失败不筛; "
      f"10 分钟读一次; 品牌保底; 代码默认现在是{'开' if shipped else '关'}")

# ══ §11 · 出处帖投过流的卡照借, 回包的卡上写明 (D-151 第 13 条): 只给人看, 选卡模型看不到; 不进缓存, 回包时现加 ═════════
_shipped_gate_default = core.RETURN_GATE_DEFAULT      # 这一节测的是投流标注, 和回流闸无关: 把闸关着跑 (闸开着会多读一次 tv_note_links)
core.RETURN_GATE_DEFAULT = False
logging.getLogger("flywheel_librarian").disabled = True   # 下面故意让读库失败
core._read_paid_source = REAL_READ_PAID
saved_clock, saved_page, saved_pages = core._gate_clock, core.PAID_BOOST_PAGE, core.PAID_BOOST_MAX_PAGES
saved_wait = core.PAID_BOOST_WAIT_S
saved_shelf_for = core.X.shelf_for
clock = [5000.0]
core._gate_clock = lambda: clock[0]
LINE, PLAIN = core.PAID_BOOST_LINE, core.PAID_BOOSTED_LINE   # 「投流起量的」(起量在投流窗口里) / 「投过流」(只知道投过流)
FLAG_FILTER = ("data_quality_flags->>paid_promoted", "true")
IN_WINDOW = core.PAID_TAKEOFF_IN_WINDOW


class _PaidQ:
    def __init__(self, sb, schema):
        self.sb, self.q = sb, {"schema": schema, "eq": None, "in": None, "range": None, "gte": None, "order": None}

    def table(self, name):
        self.q["table"] = name
        return self

    def select(self, cols):
        self.q["cols"] = cols
        return self

    def eq(self, col, val):
        self.q["eq"] = (col, val)
        return self

    def in_(self, col, vals):
        self.q["in"] = (col, list(vals))
        return self

    def gte(self, col, val):
        self.q["gte"] = (col, val)
        return self

    def order(self, col, **kw):
        self.q["order"] = col
        return self

    def range(self, lo, hi):
        self.q["range"] = (lo, hi)
        return self

    def execute(self):
        return self.sb._run(self.q)


class PaidSB:
    """假库: truth_vault.notes (只回 note_id; 带着 paid_promoted 那个筛选才只回标了的, 不带就整表都回)、
    truth_vault.v_paid_boost_events (一篇可以有几行; 每行带 takeoff_vs_window, 没写的当 missing)、
    truth_vault.flywheel_librarian_cache (夜跑那盏灯数借出去的卡)、autowriter.tv_note_links (回流闸那一读)。记下每个请求。
    stall: {表名: Event} —— 读这张表时卡住, 等 Event 被 set (最多 20 秒)。"""

    def __init__(self, flagged=(), events=(), clean=("A_01", "A_02", "C_00"), gate=(), fail=(), cache=(), stall=None):
        self.notes = {n: True for n in flagged} | {n: False for n in clean}
        self.events = [e if isinstance(e, tuple) else (e, "missing") for e in events]
        self.gate, self.fail, self.calls = {r["note_id"]: r for r in gate}, set(fail), []
        self.cache, self.stall = list(cache), dict(stall or {})

    def schema(self, name):
        return _PaidQ(self, name)

    def _run(self, q):
        self.calls.append((q["schema"], q["table"], q["eq"], q["range"]))
        if q["table"] in self.stall:
            assert self.stall[q["table"]].wait(20), "卡住的那次读没被放行"
        if q["table"] in self.fail:
            raise RuntimeError(f"PostgREST down ({q['table']})")
        if q["table"] == "tv_note_links":
            return types.SimpleNamespace(data=[dict(self.gate[v]) for v in q["in"][1] if v in self.gate])
        assert q["schema"] == "truth_vault", q
        if q["table"] == "flywheel_librarian_cache":
            # D-232: gather_paid 多取 last_hit_at 以排除预热行(last_hit_at 为空 = 还没有真写作台命中)
            assert q["cols"] in ("selected", "selected, last_hit_at"), q
            assert q["gte"][0] == "created_at" and q["in"][0] == "consumer", q
            return types.SimpleNamespace(data=[{
                "selected": r["selected"],
                "last_hit_at": r.get("last_hit_at", "2026-11-11T00:00:00"),
            } for r in self.cache
                if r["created_at"] >= q["gte"][1] and r["consumer"] in q["in"][1]])
        if q["table"] == "notes":
            assert q["order"] == "note_id", q
            rows = [{"note_id": n} for n in sorted(self.notes) if self.notes[n] or q["eq"] != FLAG_FILTER]
        else:
            assert q["table"] == "v_paid_boost_events" and q["eq"] is None and q["order"] == "event_id", q
            rows = [{"note_id": n, "takeoff_vs_window": tw} for n, tw in self.events]   # 假库里 event_id 的顺序 = 写进来的顺序
        keep = [c.strip() for c in q["cols"].split(",")]
        lo, hi = q["range"]
        return types.SimpleNamespace(data=[{k: r[k] for k in keep} for r in rows[lo:hi + 1]])


def settle():
    """等后台那次读写回 (断言之前叫一下, 读数才是定的)。"""
    t = core._PAID["thread"]
    if t is not None:
        t.join(20)
        assert not t.is_alive(), "后台那次读没结束"


def paid_use(sb):
    """换一个库, 像刚起的进程: 没有上一次读到的投流帖, 计数清零。"""
    settle()
    core.get_supabase = lambda *a, **k: sb
    core._PAID.update(at=None, next=None, flagged=None, events=None, window=None, thread=None, started=0.0, late=None)
    core._PAID["ok_at"] = {"flagged": None, "events": None}
    core.PAID_STATS.update(read_ok=None, read_errors=0, flagged=None, events=None, window=None, lent=0, labelled=0)
    return sb


def paid_reads(sb):
    return [c[1] for c in sb.calls if c[1] != "tv_note_links"]


paid_seen: dict = {}


def paid_llm(*nids):
    def llm(prompt, model, *, system=None, **kw):
        paid_seen["text"] = repr((prompt, system))            # 模型这一次看到的全部文字
        paid_seen["n"] = paid_seen.get("n", 0) + 1
        return pick(*nids)
    return llm


LONG = "长" * 2000                                         # 比摘录上限 (600) 和消费方的 200 字都长
SHELF = [dict(c, raw_excerpt=LONG) if c["source_note_id"] == "B_00" else c for c in CARDS]
core.fetch_candidates = lambda sb, **kw: list(SHELF)
core.get_cache = lambda sb, key: None
writes.clear()

# ⓪ 那两句话本身 (11-12 复审): 一句话只说一遍, 不带「靠」(不做归因); 「投流起量的」是 owner 的原话, 只给记录撑得住的卡,
#    别的卡只说查得到的那一半「投过流」
for line in (LINE, PLAIN):
    assert line.startswith("注意: 这篇") and line.endswith(", 数据不全是内容带来的, 借不借由你判断") and len(line) <= 35 \
        and "靠" not in line and "(" not in line, f"那一句要短、只说一遍、不带「靠」: {line!r}"
assert "是投流起量的" in LINE and "投过流" in PLAIN and "起量" not in PLAIN and LINE != PLAIN, (LINE, PLAIN)

# ① 冷路径。和写作台 priors.is_clean 投流那一半同一批帖: 标了 paid_promoted 的 (A_00)、只在投流事件里的 (B_00, 两行)、
#    两样都有的 (B_01); A_01 两样都没有。起量时间落在投流窗口里的 (B_00: 有一行是 in_window) 写「投流起量的」; 只有标记的
#    (A_00)、事件里没填起量时间的 (B_01) 写「投过流」。回包里 paid_boost=true, 那一句在 why_it_worked 最前面
sb = paid_use(PaidSB(flagged=["A_00", "B_01"], events=[("B_00", "after"), ("B_00", IN_WINDOW), "B_01"]))
core.call_anthropic = paid_llm("B_00", "A_00", "A_01", "B_01")
st = {}
sel = core.librarian_select(BRIEF, _status_out=st)
by = {s["source_note_id"]: s for s in sel}
assert list(by) == ["B_00", "A_00", "A_01", "B_01"] and st["status"] == "ok", "出处帖投过流的卡照借, 一张不少"
assert by["B_00"]["paid_boost"] is True and by["B_00"]["why_it_worked"] == f"{LINE}。w", \
    f"起量时间在投流窗口里: 写「投流起量的」, 原来的「为何有效」接在后面: {by['B_00']['why_it_worked']!r}"
for nid in ("A_00", "B_01"):
    assert by[nid]["paid_boost"] is True and by[nid]["why_it_worked"] == f"{PLAIN}。w", \
        f"{nid}: 只有标记 / 没填起量时间, 只写「投过流」: {by[nid]['why_it_worked']!r}"
assert by["A_01"]["paid_boost"] is False and by["A_01"]["why_it_worked"] == "w", "没有标记、不在事件里的卡: paid_boost=false, 一个字不加"
assert paid_reads(sb) == ["notes", "v_paid_boost_events"] and sb.calls[0][2] == FLAG_FILTER, \
    f"一次读 = 两个请求: 标了 paid_promoted 的帖 (带筛选)、投流事件: {sb.calls}"
# 只给人看: 选卡模型这一次看到的文字里没有这件事, 和书架上一篇投流帖都没有时一字不差, 缓存键也一样 (11-12 复审:
# owner 把判断留给运营; 模型看得到就可能自己绕开这些卡, 那就是藏)
with_paid, key_paid = paid_seen["text"], writes[-1][0]
assert "投流" not in with_paid and "投过流" not in with_paid and "投流" not in core.ROLE_TASK_INSTR, \
    "给选卡模型的候选和任务说明里不该有投流这件事"
assert with_paid.count("\\n[") == 24, "候选还是 24 张"
paid_use(PaidSB())
core.librarian_select(BRIEF)
assert paid_seen["text"] == with_paid and writes[-1][0] == key_paid, "书架上有没有投过流的帖, 给模型的文字和缓存键都一样"
sb = paid_use(sb)
sb.calls.clear()
sel = core.librarian_select(BRIEF)
by = {s["source_note_id"]: s for s in sel}
# 不进缓存: 缓存行里没有 paid_boost, why_it_worked 是原来的
cached_row = writes[-1][1]
assert [c["source_note_id"] for c in cached_row] == list(by) and not any("paid_boost" in c for c in cached_row) \
    and all(c["why_it_worked"] == "w" for c in cached_row), "进缓存的卡不带那一句 (回包时现加)"
# 那一句不在摘录里: 摘录回包截到 600 字、消费方再截 200 字, 那一句整句都在别的字段上
assert len(by["B_00"]["excerpt"]) == core.X.EXCERPT_CAP == 600 and LINE not in by["B_00"]["excerpt"], "摘录照旧截到 600 字"
DESK_FIELDS = ("hook_type", "structure", "why_it_worked", "transferable_tactic", "borrow_what", "why_relevant")
desk_text = "\n".join(str(by["B_00"][k]) for k in DESK_FIELDS) + "\n" + by["B_00"]["excerpt"][:200]
assert LINE in desk_text, "消费方只渲染认得的那六个字段 + 200 字摘录 (aw memory.render_flywheel_block) 时, 那一句也整句在"
h = core.paid_health()
assert h == {"read_age_s": 0, "read_ok": True, "read_errors": 0, "flagged": 2, "events": 2, "window": 1,
             "lent": 4, "labelled": 3}, h
assert all(x is None or isinstance(x, (bool, int)) for x in h.values()), "/health 里只有布尔、整数和 None"
core.librarian_select(BRIEF)
h = core.paid_health()
assert (h["lent"], h["labelled"]) == (8, 6) and len(sb.calls) == 2, "lent / labelled 是累计的 (不是只记最近一次); 10 分钟内不重读"
assert paid_seen["text"] == with_paid and "投流" not in core.librarian_select(BRIEF, dry_run=True)["prompt"], \
    "那批帖已经读在手上的时候再选一次 (冷路径、dry-run): 给模型的文字还是一字不差, 没有投流这件事"
# dry-run (诊断) 的 prompt 和生产冷路径一样不带; 诊断不回卡, 也就不去读那两路
fresh_sb = paid_use(PaidSB(flagged=["A_00"], events=[("B_00", IN_WINDOW)]))
dry = core.librarian_select(BRIEF, dry_run=True)
assert "投流" not in dry["prompt"] and dry["cache_key"] == key_paid and not fresh_sb.calls, "dry-run: prompt 不带, 不读那两路"
assert (core.PAID_BOOST_TTL_S, core.PAID_BOOST_RETRY_S, core.PAID_BOOST_STALE_S) == (600, 60, 3600) \
    and 0 < core.PAID_BOOST_WAIT_S <= 5, "读成了 10 分钟不重读; 读失败 60 秒后重读; 1 小时没读成新的不再说「不是」; 回包最多等几秒"
assert [(n, t, w) for n, t, w, _, _ in core._PAID_SOURCES] == \
    [("flagged", "notes", FLAG_FILTER), ("events", "v_paid_boost_events", None)], \
    "只看 TV 自己的两样: paid_promoted 标记、投流事件 (铺评工单是另一回事, 不在这条里)"

# ② 命中缓存: 这次改动之前写的缓存行 (没有 paid_boost、没有 external 键) 回包时现加那一句, 不调模型、不改缓存键;
#    新认出来的投流帖过了 10 分钟就标上, 还是同一行缓存
sb = paid_use(PaidSB(flagged=["A_00", "B_01"], events=[("B_00", IN_WINDOW), "B_01"]))
OLD_ROW = [{"source_note_id": "B_00", "why_relevant": "同品牌", "borrow_what": "借钩子", "tier": "爆", "synthetic": False,
            "hook_type": "h", "structure": "s", "why_it_worked": "w", "transferable_tactic": "t", "excerpt": "e"},
           {"source_note_id": "A_01", "why_relevant": "跨主题", "borrow_what": "借结构", "tier": "爆", "synthetic": False,
            "hook_type": "h", "structure": "s", "why_it_worked": "w", "transferable_tactic": "t", "excerpt": "e"},
           {"source_note_id": "A_02", "why_relevant": "没策展的卡", "borrow_what": "借结构", "why_it_worked": None}]
key_before = core.librarian_select(BRIEF, dry_run=True)["cache_key"]
core.get_cache = lambda sb, key: [dict(c) for c in OLD_ROW] if key == key_before else None
paid_seen["n"] = 0
writes.clear()
hit = core.librarian_select(BRIEF)
assert [(c["source_note_id"], c["paid_boost"]) for c in hit] == [("B_00", True), ("A_01", False), ("A_02", False)] \
    and hit[0]["why_it_worked"] == f"{LINE}。w" and hit[1]["why_it_worked"] == "w", \
    f"以前写的缓存行回包时也要带那一句: {[(c['source_note_id'], c.get('paid_boost')) for c in hit]}"
assert paid_seen["n"] == 0 and not writes and len(sb.calls) == 2, "命中缓存: 不调模型、不重写缓存; 那两路读一次"
sb.events.append(("A_01", "missing"))                     # 今晚的同步新认出一篇投流帖 (没填起量时间)
sb.notes["A_02"] = True                                   # 另一篇新标了 paid_promoted (这张卡没策展, why_it_worked 是空的)
assert [c["paid_boost"] for c in core.librarian_select(BRIEF)] == [True, False, False] and len(sb.calls) == 2, \
    "10 分钟内用的还是上一次读到的, 不重读"
clock[0] += core.PAID_BOOST_TTL_S + 1
hit = core.librarian_select(BRIEF)
assert [c["paid_boost"] for c in hit] == [True, True, True] and hit[1]["why_it_worked"] == f"{PLAIN}。w" \
    and hit[2]["why_it_worked"] == PLAIN, "新认出来的投流帖过了 10 分钟就标上; 原来没有「为何有效」的卡就只有那一句"
assert core.librarian_select(BRIEF, dry_run=True)["cache_key"] == key_before and paid_seen["n"] == 0 and len(sb.calls) == 4, \
    "投流帖多了一篇: 缓存键不变 (书架没动), 还是命中那一行、不调模型"
assert OLD_ROW[0]["why_it_worked"] == "w" and "paid_boost" not in OLD_ROW[0]

# ③ 读失败: 一次都没读成过 → 卡照常借出去、不带那一句, paid_boost 是 null, 计数加; 不往借阅里抛。
#    失败之后 60 秒重读 (11-12 复审: 原来失败也占 10 分钟, 刚部署的进程第一次读失败, 投过流的卡要不带那一句地借 10 分钟)
core.get_cache = lambda sb, key: None
sb = paid_use(PaidSB(flagged=["A_00"], events=[("B_00", IN_WINDOW)], fail=["notes", "v_paid_boost_events"]))
core.call_anthropic = paid_llm("B_00", "A_00", "A_01")
st = {}
sel = core.librarian_select(BRIEF, _status_out=st)
assert [s["source_note_id"] for s in sel] == ["B_00", "A_00", "A_01"] and st["status"] == "ok", "读投流帖失败不影响借阅"
assert all(s["paid_boost"] is None and s["why_it_worked"] == "w" for s in sel), \
    "一次都没读成过: 卡上不写那一句, paid_boost 是 null (不知道), 不是 false"
h = core.paid_health()
assert (h["read_ok"], h["read_errors"], h["flagged"], h["events"], h["lent"], h["labelled"]) == (False, 2, None, None, 3, 0), h
clock[0] += core.PAID_BOOST_RETRY_S - 1
core.librarian_select(BRIEF)
assert len(sb.calls) == 2 and core.paid_health()["read_errors"] == 2, "失败之后 60 秒内不再去撞库"
sb.fail.clear()                                           # 库好了: 失败之后过 60 秒 (不是 10 分钟) 就读到, 那一句回来
clock[0] += 2
sel = core.librarian_select(BRIEF)
assert [s["paid_boost"] for s in sel] == [True, True, False] and core.paid_health()["read_ok"] is True \
    and sel[0]["why_it_worked"] == f"{LINE}。w" and sel[1]["why_it_worked"] == f"{PLAIN}。w", \
    f"读失败 60 秒后重读, 读到就标上: {[s['paid_boost'] for s in sel]}"
clock[0] += core.PAID_BOOST_RETRY_S + 1
core.librarian_select(BRIEF)
assert len(sb.calls) == 4, "读成之后是 10 分钟不重读, 不是 60 秒"
# 两路各记各的: 之后事件那一路挂了 → 沿用它上一次读成的那份 (B_00 还标着、还是「投流起量的」), 标记那一路照常读到新的;
# 事件那一路上次读成还在 1 小时内, 不在两份里的卡还算「不是」(false)
core.call_anthropic = paid_llm("B_00", "A_01", "A_02")
sb.fail.add("v_paid_boost_events")
sb.notes["A_01"] = True
clock[0] += core.PAID_BOOST_TTL_S
sel = core.librarian_select(BRIEF)
assert [s["paid_boost"] for s in sel] == [True, True, False] and sel[0]["why_it_worked"] == f"{LINE}。w", \
    f"一路读失败: 沿用它上一次读成的, 另一路照常: {[s['paid_boost'] for s in sel]}"
h = core.paid_health()
assert (h["read_ok"], h["read_errors"], h["flagged"], h["events"], h["window"]) == (False, 3, 2, 1, 1), h
n_calls = len(sb.calls)
clock[0] += core.PAID_BOOST_RETRY_S + 1
core.librarian_select(BRIEF)
assert len(sb.calls) == n_calls + 2, "有一路失败: 60 秒后两路都重读"
# 那一路一直读不到, 上次读成已经是 1 小时以前: 在旧名单里的帖照标, 不在的不再说「不是」, 是不知道 (null) ——
# 这期间新投的帖不在旧名单里 (11-12 复审: 原来旧名单没有期限, 一直回 false)
clock[0] += core.PAID_BOOST_STALE_S
sel = core.librarian_select(BRIEF)
assert [s["paid_boost"] for s in sel] == [True, True, None] and sel[0]["why_it_worked"] == f"{LINE}。w", \
    f"旧名单过了 1 小时: 在里面的照标, 不在的是 null: {[s['paid_boost'] for s in sel]}"
sb.fail.clear()
clock[0] += core.PAID_BOOST_RETRY_S + 1
assert [s["paid_boost"] for s in core.librarian_select(BRIEF)] == [True, True, False], "读成了: 又能说「不是」"
# 事件那一路从来没读成过 (视图不在): 标了 paid_promoted 的照样写明; 别的卡是不知道 (null), 不是 false
core.call_anthropic = paid_llm("B_00", "A_00", "A_01")
sb = paid_use(PaidSB(flagged=["A_00"], events=[("B_00", IN_WINDOW)], fail=["v_paid_boost_events"]))
sel = core.librarian_select(BRIEF)
assert [s["paid_boost"] for s in sel] == [None, True, None] and sel[1]["why_it_worked"] == f"{PLAIN}。w", \
    f"一路从来没读成过: 读成的那一路照标, 别的卡不知道: {[s['paid_boost'] for s in sel]}"
paid_use(object())                                        # 连 .schema 都没有的库
assert [s["paid_boost"] for s in core.librarian_select(BRIEF)] == [None, None, None], "库对象不对也不许抛进借阅"

# ③b 读卡住 (视图慢 / 超时; supabase 客户端默认 120 秒): 借阅最多等 PAID_BOOST_WAIT_S, 不等它读完; 读在后台线程里,
#     不占着锁, 同时到的借阅不排队、不另起一次读; 读完自己写回 (11-12 复审: 原来两路读数在锁里做, 每次借阅都排在后面)
core.PAID_BOOST_WAIT_S = 0.05
go = threading.Event()
sb = paid_use(PaidSB(flagged=["A_00"], events=[("B_00", IN_WINDOW)], stall={"v_paid_boost_events": go}))
t0 = time.monotonic()
sel = core.librarian_select(BRIEF)
took = time.monotonic() - t0
assert took < 5 and [s["paid_boost"] for s in sel] == [None, None, None], f"读卡住: 借阅只等 {core.PAID_BOOST_WAIT_S} 秒就回 ({took:.1f}s)"
h = core.paid_health()
assert (h["read_ok"], h["read_errors"]) == (False, 1), f"没等到要记一笔: {h}"
assert core._PAID_LOCK.acquire(timeout=1), "读还卡着的时候锁不该被占着"
core._PAID_LOCK.release()
t0 = time.monotonic()
core.librarian_select(BRIEF)
assert time.monotonic() - t0 < 5 and paid_reads(sb) == ["notes", "v_paid_boost_events"] \
    and core.paid_health()["read_errors"] == 1, "读还卡着: 后到的借阅不等、不另起一次读, 同一次读只记一笔"
go.set()
settle()
sel = core.librarian_select(BRIEF)
assert [s["paid_boost"] for s in sel] == [True, True, False] and core.paid_health()["read_ok"] is True \
    and len(sb.calls) == 2, "卡住的那次读完自己写回, 下一次借阅就标上, 不用重读"
go.clear()                                                # 手上有上一次读成的: 再卡住, 借阅照样很快回, 用手上那份
clock[0] += core.PAID_BOOST_TTL_S + 1
t0 = time.monotonic()
sel = core.librarian_select(BRIEF)
assert time.monotonic() - t0 < 5 and [s["paid_boost"] for s in sel] == [True, True, False], "手上有上一次读成的: 不等, 照标"
go.set()
settle()
core.PAID_BOOST_WAIT_S = saved_wait

# ④ 外部卡从不标 (别家的帖, 不归这条管): 就算它的 id 出现在投流帖里, 回包也不带那一句
EXT = {"source_note_id": "ext:E1", "external": True, "category": "不在保底品类里", "comments": 90, "masked": True,
       "raw_excerpt": "别家的帖", "structure": "先问后答", "why_it_worked": "抓到时每天 30 条评论", "rank_score": 0.5}
core.X.shelf_for = lambda sb, brief, **kw: [dict(EXT)]
sb = paid_use(PaidSB(flagged=["ext:E1", "E1"], events=["ext:E1", "B_00"]))
core.call_anthropic = paid_llm("ext:E1", "B_00")
sel = core.librarian_select(dict(BRIEF, explore=False))
assert [(s["source_note_id"], s["external"], s["paid_boost"]) for s in sel] == [("ext:E1", True, False), ("B_00", False, True)], sel
assert sel[0]["why_it_worked"] == EXT["why_it_worked"] and sel[1]["why_it_worked"] == f"{PLAIN}。w" \
    and (core.paid_health()["lent"], core.paid_health()["labelled"]) == (1, 1), "外部卡: 回包不带那一句, 也不算进 lent"
core.get_cache = lambda sb, key: [dict(core._enrich(EXT, "r", "b")), dict(OLD_ROW[0])]    # 命中缓存的外部卡也一样
hit = core.librarian_select(dict(BRIEF, explore=False))
assert [(c["external"], c["paid_boost"]) for c in hit] == [(True, False), (False, True)] \
    and hit[0]["why_it_worked"] == EXT["why_it_worked"], hit
core.X.shelf_for = saved_shelf_for
core.get_cache = lambda sb, key: None

# ⑤ 和回流闸没关系: 闸关着不读那四列; 闸开着, 只有 not_clean 的卡照借、照标; 被闸拿掉的卡不会因为投流回来; 020 没跑一样标
saved_env = os.environ.pop(core.RETURN_GATE_ENV, None)
saved_default = core.RETURN_GATE_DEFAULT
core.RETURN_GATE_DEFAULT = False
rows = [gate_row("B_01", "fail", "not_clean"), gate_row("A_00", "withdrawn", "withdrawn")]
sb = paid_use(use(PaidSB(flagged=["A_00", "B_01"], events=["B_00"], gate=rows)))
core.call_anthropic = paid_llm("B_00", "B_01", "A_00")
assert [(s["source_note_id"], s["paid_boost"]) for s in core.librarian_select(BRIEF)] == \
    [("B_00", True), ("B_01", True), ("A_00", True)] and "tv_note_links" not in [c[1] for c in sb.calls], \
    "闸关着: 一次都不读 tv_note_links, 那一句照样有 (只看 TV 自己的数)"
core.RETURN_GATE_DEFAULT = True
sb = paid_use(use(PaidSB(flagged=["A_00", "B_01"], events=["B_00"], gate=rows)))
assert [(s["source_note_id"], s["paid_boost"]) for s in core.librarian_select(BRIEF)] == [("B_00", True), ("B_01", True)], \
    "闸开着: 只有 not_clean 的卡照借、照标 (没有对账行的 B_00 也标); 已删的帖的卡照旧拿掉"
sb = paid_use(use(PaidSB(flagged=["B_01"], events=["B_00"], fail=["tv_note_links"])))
assert [s["paid_boost"] for s in core.librarian_select(BRIEF)] == [True, True, False], "闸读不到 (020 没跑 / 库挂了) 一样标"
core.RETURN_GATE_DEFAULT = saved_default
if saved_env is not None:
    os.environ[core.RETURN_GATE_ENV] = saved_env
use(object())

# ⑥ 并到在飞的那次上的请求拿到的也是标过的 (AU-F09)
sb = paid_use(PaidSB(flagged=["B_00"]))
core._board = spy_board
gate, calls, out, threads = race(lambda: pick("B_00", "A_01"))
finish(gate, threads)
core._board = real_board
assert len(calls) == 1 and out["second"][0] == out["first"][0] and \
    [(s["paid_boost"], s["why_it_worked"]) for s in out["second"][0]] == [(True, f"{PLAIN}。w"), (False, "w")], out

# ⑦ 翻页: 一页读满就接着读 (事件按 event_id 排; 后面那一页上的 in_window 也算); 页数到顶就用读到的, 不抛
core.PAID_BOOST_PAGE = 2
sb = paid_use(PaidSB(events=["A_00", "A_01", "A_02", "B_00", ("A_00", IN_WINDOW)]))
assert core._paid_boosted(sb) == (frozenset({"A_00", "A_01", "A_02", "B_00"}), frozenset({"A_00"}), True) and \
    [c[3] for c in sb.calls if c[1] == "v_paid_boost_events"] == [(0, 1), (2, 3), (4, 5)], sb.calls
core.PAID_BOOST_MAX_PAGES = 2
sb = paid_use(PaidSB(events=["A_00", "A_01", "A_02", "B_00", "B_01"]))
assert core._paid_boosted(sb).ids == {"A_00", "A_01", "A_02", "B_00"} and core.paid_health()["read_ok"] is True, \
    "页数到顶: 用读到的这些"
core.PAID_BOOST_PAGE, core.PAID_BOOST_MAX_PAGES = saved_page, saved_pages

# ⑧ 夜跑那盏灯 (check_librarian_traffic.py) 的投流那一段: 馆员读的那两路夜里照样读一遍, 读不到 → ::warning (馆员那头读不到时
#    卡照常借出去、借卡返回 ok, 别处都不红); 近 7 天借给写作台的内部卡里投过流的占几成, 和 11-12 的基线并排印 (只印不判)
import contextlib  # noqa: E402
import io  # noqa: E402

import check_librarian_traffic as T  # noqa: E402

assert [(n, t, w) for n, t, w, _ in T.PAID_SOURCES] == [(n, t, w) for n, t, w, _, _ in core._PAID_SOURCES] \
    and [o for *_, o in T.PAID_SOURCES] == [o for *_, o in core._PAID_SOURCES], "夜跑读的那两路要和馆员读的是同一个表 / 视图、同一个筛选"
assert T.PAID_BASELINE == (52, 165), "11-12 的基线: 165 张内部卡里 52 张 (D-151 第 13 条)"
CACHE_ROWS = [
    {"consumer": "deskcore", "created_at": "2026-11-10T00:00:00",
     "selected": [{"source_note_id": "B_00"}, {"source_note_id": "A_01"}, {"source_note_id": "ext:E1", "external": True}]},
    {"consumer": "autowriter", "created_at": "2026-11-11T00:00:00",
     "selected": [{"source_note_id": "A_00"}, {"source_note_id": "ext:E2"}, "不是卡", {"source_note_id": "C_00"}]},
    {"consumer": "deskcore", "created_at": "2026-11-11T00:00:00", "selected": []},          # 作废过的行 (D-126)
    {"consumer": "deskcore", "created_at": "2026-11-01T00:00:00", "selected": [{"source_note_id": "B_00"}]},   # 7 天以前
    {"consumer": "sanshengliubu", "created_at": "2026-11-11T00:00:00", "selected": [{"source_note_id": "B_00"}]},  # 不是写作台
    {"consumer": "deskcore", "created_at": "2026-11-11T00:00:00", "last_hit_at": None,
     "selected": [{"source_note_id": "B_00"}, {"source_note_id": "A_00"}]},   # D-232 预热行: 没真命中, 不算借阅
]


def paid_report(sb, gha=False):
    buf, old = io.StringIO(), os.environ.pop("GITHUB_ACTIONS", None)
    if gha:
        os.environ["GITHUB_ACTIONS"] = "true"
    try:
        with contextlib.redirect_stdout(buf):
            p = T.gather_paid(sb, "2026-11-05T00:00:00")
            blind = T.report_paid(p)
    finally:
        os.environ.pop("GITHUB_ACTIONS", None)
        if old is not None:
            os.environ["GITHUB_ACTIONS"] = old
    return p, blind, buf.getvalue()


p, blind, text = paid_report(PaidSB(flagged=["A_00"], events=["B_00", "B_00"], cache=CACHE_ROWS), gha=True)
assert (p["flagged"], p["events"], p["rows"], p["lent"], p["lent_paid"], p["errors"]) == (1, 1, 3, 4, 2, []), p
assert blind is False and "::warning" not in text and "内部卡 4 张" in text and "投过流的 2 张 (50%)" in text \
    and "52 / 165 = 32%" in text, text
p, blind, text = paid_report(PaidSB(flagged=["A_00"], events=["B_00"], cache=CACHE_ROWS, fail=["v_paid_boost_events"]), gha=True)
assert blind is True and p["events"] is None and p["errors"] == [("events", "RuntimeError")] and "::warning" in text \
    and "v_paid_boost_events" in text and "数不出" in text and "%" not in text.split("近 7 天")[1].split("\n")[0], \
    f"有一路读不到: 打 ::warning, 不报一个算不准的占比: {text}"
assert "::warning" not in paid_report(PaidSB(fail=["notes"]))[2], "不在 GHA 里不打 ::warning (只印 ⚠)"
p, blind, text = paid_report(PaidSB(flagged=["A_00"], fail=["flywheel_librarian_cache"]), gha=True)
assert blind is False and p["lent"] is None and "::warning" not in text and "没有数" in text, "缓存读不到: 说没有数, 不当成馆员瞎了"
p, blind, text = paid_report(PaidSB(flagged=["A_00"]), gha=True)
assert blind is False and p["lent"] == 0 and "无从比" in text, "7 天里没有借卡: 不除零, 不报占比"
p, blind, text = paid_report(object(), gha=True)
assert blind is True and len(p["errors"]) == 3 and text.count("::warning") == 1, "库对象不对: 不抛, 当两路都读不到"

core._gate_clock = saved_clock
paid_use(object())
logging.getLogger("flywheel_librarian").disabled = False
print("✓ D-151 第 13 条: 出处帖投过流的卡照借, 回包的卡上写明 (起量在投流窗口里写「投流起量的」, 其余写「投过流」; 标记 ∪ 投流事件, "
      "和写作台同一批帖); 选卡模型看不到, prompt 和缓存键不变; 不进缓存, 以前的缓存行回包时现加; 读失败不标、不挡借阅、记数、"
      "60 秒后重读; 读卡住不堵借阅; 旧名单过 1 小时不再说「不是」; 外部卡不标; 和回流闸的开关无关; 夜跑那盏灯照读那两路")
core.RETURN_GATE_DEFAULT = _shipped_gate_default

# ══ §12 · 出处帖在飞书里删了满 36 小时的卡不借 (D-154 第 8 条); library_version 摘要卡面 (D-154, 评审 D2) ═══════════════
logging.getLogger("flywheel_librarian").disabled = True   # 下面故意让读库失败、让品牌保底触发
core._read_vanished = REAL_READ_VANISHED
core._read_paid_source = lambda sb, table, where, cols, order: []   # 投流那两路在 §11 测过了, 这一节的假库不认
saved_env_v = os.environ.pop(core.VANISHED_FILTER_ENV, None)
saved_env_g = os.environ.pop(core.RETURN_GATE_ENV, None)
saved_v = (core._gate_clock, core.VANISHED_PAGE, core.VANISHED_WAIT_S, core.RETURN_GATE_DEFAULT)
clock = [9000.0]
core._gate_clock = lambda: clock[0]
core.fetch_candidates = lambda sb, **kw: list(CARDS)
core.get_cache = lambda sb, key: None
core.RETURN_GATE_DEFAULT = False


def gone_row(nid, hours, *, seen="2026-11-01T00:00:00+00:00"):
    """v_notes_vanished 的一行: 这篇最后被看到是 seen, 本项目最近一轮扫描比它晚 hours 小时。"""
    from datetime import datetime, timedelta
    latest = datetime.fromisoformat(seen) + timedelta(hours=hours)
    return {"note_id": nid, "last_seen_at": seen, "latest_seen_at": latest.isoformat()}


class VanishedSB:
    """假库: truth_vault.v_notes_vanished (按 note_id 排着翻页) 和 autowriter.tv_note_links (回流闸那一读)。记下每个请求
    (最后一格: 读视图是翻到哪一页, 读闸是问了几个 id)。fail: 读视图时抛这个异常; stall: 读视图时卡住, 等 Event 被 set。"""

    def __init__(self, rows=(), gate=(), fail=None, stall=None):
        self.rows, self.gate, self.fail, self.stall, self.calls = list(rows), {r["note_id"]: r for r in gate}, fail, stall, []

    def schema(self, name):
        return _PaidQ(self, name)

    def _run(self, q):
        if q["table"] == "tv_note_links":
            self.calls.append((q["schema"], q["table"], q["cols"], len(q["in"][1])))
            return types.SimpleNamespace(data=[dict(self.gate[v]) for v in q["in"][1] if v in self.gate])
        self.calls.append((q["schema"], q["table"], q["cols"], q["range"]))
        assert (q["schema"], q["table"], q["order"]) == ("truth_vault", "v_notes_vanished", "note_id"), q
        assert q["cols"] == "note_id, last_seen_at, latest_seen_at", q
        if self.stall is not None:
            assert self.stall.wait(20), "卡住的那次读没被放行"
        if self.fail is not None:
            raise self.fail
        lo, hi = q["range"]
        return types.SimpleNamespace(data=[dict(r) for r in sorted(self.rows, key=lambda r: str(r.get("note_id")))[lo:hi + 1]])


def v_settle():
    t = core._VANISHED["thread"]
    if t is not None:
        t.join(20)
        assert not t.is_alive(), "后台那次读没结束"


def v_use(sb, *, fresh=True):
    """换一个库; fresh = 像刚起的进程 (没有上一次读到的名单, 计数清零; 回流闸那边也清)。"""
    v_settle()
    core.get_supabase = lambda *a, **k: sb
    if fresh:
        core._VANISHED.update(at=None, ids=None, thread=None, started=0.0, late=None)
        core.VANISHED_STATS.update(read_ok=None, view=None, read_errors=0, long_gone=None, in_grace=None,
                                   dropped=0, brands_kept=0)
        core._GATE.update(at=None, blocked=None)
        core.GATE_STATS.update(read_ok=None, columns=None, read_errors=0, verdicts=0, unreadable=0,
                               would_drop=0, brands_kept=0)
    return sb


def v_reads(sb):
    return [c for c in sb.calls if c[1] == "v_notes_vanished"]


# ⓪ 36 小时那条线: 和写作台同一条 (latest_seen_at - last_seen_at ≥ 36 小时); 时刻读不懂的行不算
assert core.VANISHED_GRACE_S == 36 * 3600 and core.VANISHED_TTL_S == 600, "36 小时宽限 / 每个进程最多 10 分钟读一次"
assert core.long_vanished(gone_row("x", 36)) and core.long_vanished(gone_row("x", 500)), "满 36 小时就算"
assert not core.long_vanished(gone_row("x", 35.99)) and not core.long_vanished(gone_row("x", 0)), "不满 36 小时不算 (宽限)"
for seen, latest, want in (
        ("2026-11-01T00:00:00+00:00", "2026-11-02T12:00:00+00:00", True),
        ("2026-11-01T00:00:00.5+00:00", "2026-11-02T12:00:00.123456+00:00", False),     # 小数秒位数不定: 差 0.38 秒不到 36 小时
        ("2026-11-01 00:00:00.12+00", "2026-11-03 00:00:00+00", True),                  # 空格分隔、+00 时区
        ("2026-11-01T00:00:00Z", "2026-11-02T12:00:00.000001Z", True),
        ("2026-11-01T00:00:00", "2026-11-02T12:00:00", True),                           # 两个都不带时区
        ("2026-11-01T08:00:00+08:00", "2026-11-02T12:00:00+00:00", True),               # 时区不同按同一个时刻比
        (None, "2026-11-09T00:00:00+00:00", False), ("昨天", "2026-11-09T00:00:00+00:00", False),
        ("2026-11-01T00:00:00+00:00", "", False), ("2026-11-01T00:00:00+00:00", 20261109, False)):
    got = core.long_vanished({"note_id": "x", "last_seen_at": seen, "latest_seen_at": latest})
    assert got is want, f"long_vanished({seen!r}, {latest!r}) 该是 {want}"
assert not core.long_vanished({**gone_row("x", 99), "note_id": ""}) and not core.long_vanished("x"), "没有 note_id / 不是一行: 不算"

# ① 默认开, 不用设环境变量: 缺席满 36 小时的帖的卡拿掉 (rank 全库第一的也拿), 还在宽限里的照借; 在预筛之前拿, 给模型的还是满 24 张
assert core.VANISHED_FILTER_DEFAULT is True and core.vanished_filter_enabled() is True, "这是纠错: 代码默认开, 不需要环境变量"
ROWS = [gone_row("A_00", 72), gone_row("B_03", 36), gone_row("C_05", 240),
        gone_row("A_01", 20), gone_row("B_04", 35),                 # 还在宽限里: 照借
        gone_row("Z_99", 99),                                      # 书架上没有这篇的卡
        {"note_id": "A_02", "last_seen_at": None, "latest_seen_at": "2026-11-09T00:00:00+00:00"}]   # 时刻读不懂: 照借
GONE = {"A_00", "B_03", "C_05"}
sb = v_use(VanishedSB(ROWS))
n, v_gone, k_gone, prompt_gone = shelf()
kept = [c for c in CARDS if c["source_note_id"] not in GONE]
assert n == 57 and v_gone == core.library_version(kept) != OFF[1] and k_gone != OFF[2], \
    f"书架该剩 57 张, 版本串按筛过的书架算 (卡一拿掉缓存键就换): {n}"
assert prompt_gone.count("\n[") == 24 and not [x for x in GONE if f"[{x}]" in prompt_gone] and "[B_04]" in prompt_gone, \
    "在预筛之前拿掉: 给模型的还是满 24 张, 删了的帖的卡不在里面, 还在宽限里的在"
core.call_anthropic = lambda *a, **k: pick("A_00", "B_03", "B_04", "A_01")
st = {}
sel = core.librarian_select(BRIEF, _status_out=st)
assert [s["source_note_id"] for s in sel] == ["B_04", "A_01"] and st["status"] == "ok", \
    f"模型硬挑删了的帖的卡也拿不到 (不在候选里): {[s['source_note_id'] for s in sel]}"
h = core.vanished_health()
assert h == {"on": True, "read_age_s": 0, "read_ok": True, "view": True, "read_errors": 0, "long_gone": 4, "in_grace": 3,
             "dropped": 3, "brands_kept": 0}, h
assert all(x is None or isinstance(x, (bool, int)) for x in h.values()), "/health 里只有布尔、整数和 None"
assert len(v_reads(sb)) == 1 and len(sb.calls) == 1, \
    f"一次借阅 + 一次 dry-run 只读一次视图; 回流闸关着, tv_note_links 不读: {sb.calls}"

# ② 10 分钟读一次: 期间视图变了也不重读; 过了 10 分钟才读到 (回到飞书里的帖 → 卡回到书架)
sb.rows = [r for r in ROWS if r["note_id"] != "A_00"] + [gone_row("C_06", 48)]
clock[0] += core.VANISHED_TTL_S - 1
assert shelf()[0] == 57 and len(v_reads(sb)) == 1, "10 分钟内不重读"
clock[0] += 2
n2, _, _, prompt2 = shelf()
assert n2 == 57 and len(v_reads(sb)) == 2 and "[A_00]" in prompt2 and "[C_06]" not in prompt2, \
    "过了 10 分钟重读一次: 回到飞书里的帖的卡回到书架, 新删满 36 小时的拿掉"

# ③ 读失败: 沿用上一次读成的名单 (书架不抖), 失败那次也占 10 分钟, 记数; 一次都没读成过 → 不筛。都不往借阅里抛
sb.fail = RuntimeError("PostgREST down")
clock[0] += core.VANISHED_TTL_S + 1
assert shelf()[0] == 57 and len(v_reads(sb)) == 3, "读失败时沿用上一次读到的名单"
assert shelf()[0] == 57 and len(v_reads(sb)) == 3, "失败之后 10 分钟内也不再去撞库"
h = core.vanished_health()
assert (h["read_ok"], h["read_errors"], h["long_gone"], h["dropped"]) == (False, 1, 4, 3), h
sb = v_use(VanishedSB(ROWS, fail=RuntimeError("PostgREST down")))
assert shelf() == OFF and len(v_reads(sb)) == 1, "一次都没读成过: 不筛, 书架 / 版本串 / 缓存键 / prompt 和没有这个筛子时一样"
core.call_anthropic = lambda *a, **k: pick("A_00", "B_03")
st = {}
assert [s["source_note_id"] for s in core.librarian_select(BRIEF, _status_out=st)] == ["A_00", "B_03"] \
    and st["status"] == "ok", "读名单失败不影响借阅"
h = core.vanished_health()
assert (h["read_ok"], h["read_errors"], h["long_gone"], h["dropped"]) == (False, 1, None, 0), h
v_use(object())                                         # 连 .schema 都没有的库
assert shelf() == OFF and core.vanished_health()["read_errors"] == 1, "库对象不对也不许抛进借阅"
for msg in ("{'code': 'PGRST205', 'message': \"Could not find the table 'truth_vault.v_notes_vanished' in the schema cache\"}",
            "{'code': '42P01', 'message': 'relation \"truth_vault.v_notes_vanished\" does not exist'}"):
    sb = v_use(VanishedSB(ROWS, fail=RuntimeError(msg)))
    assert shelf() == OFF, "库里没有这张视图 (新库): 不筛"
    h = core.vanished_health()
    assert (h["view"], h["read_ok"], h["read_errors"], h["long_gone"], h["dropped"]) == (False, True, 0, 0, 0), \
        f"视图不在不是读库故障, 不记 read_errors: {h}"
sb = v_use(VanishedSB(ROWS, fail=RuntimeError("{'code': 'PGRST205', 'message': 'Could not find the table truth_vault.other'}")))
assert shelf() == OFF and core.vanished_health()["read_errors"] == 1, "别的表不在是故障, 要记数 (只认带着这张视图名的)"

# ④ 品牌保底 (和回流闸同一条): 一个品牌的卡全在名单里 → 这个品牌的卡全留、记一笔; 没全在的照筛; 没写品牌的卡不算一个品牌
sb = v_use(VanishedSB([gone_row(f"B_{i:02d}", 100) for i in range(10)] + [gone_row("A_00", 100)]))
n, _, _, prompt_b = shelf()
assert n == 59 and all(f"[B_{i:02d}]" in prompt_b for i in range(10)) and "[A_00]" not in prompt_b, \
    f"B 品牌 10 张全在名单里 (一次扫坏了的样子) → 全留; A_00 照样拿掉: 书架 {n}"
h = core.vanished_health()
assert (h["dropped"], h["brands_kept"]) == (1, 1), h
sb = v_use(VanishedSB([gone_row(f"B_{i:02d}", 100) for i in range(9)]))
assert shelf()[0] == 51 and core.vanished_health()["brands_kept"] == 0, "名单里 9 张、还剩 1 张: 不触发保底"
nameless = [dict(card("N_00", None, "保健品", 0.5)), dict(card("N_01", "", "保健品", 0.4))] + CARDS
sb = v_use(VanishedSB([gone_row("N_00", 100), gone_row("N_01", 100)]))
assert ids(core._drop_vanished(sb, nameless)) == ids(CARDS), "没写品牌的卡全在名单里也照筛 (它们不是一个品牌)"
whole = list(CARDS)
sb = v_use(VanishedSB([gone_row("Z_99", 100)]))
assert core._drop_vanished(sb, whole) is whole, "一张都不用拿: 原样返回同一个 list"

# ⑤ 开关: 环境变量只能关 (0 / false / no / off); 关着视图一次都不读, 书架和没有这个筛子时一样
sb = v_use(VanishedSB(ROWS))
for raw, want in (("0", False), ("off", False), ("FALSE", False), ("no", False), ("1", True), ("on", True), ("", True)):
    os.environ[core.VANISHED_FILTER_ENV] = raw
    assert core.vanished_filter_enabled() is want, f"LIBRARIAN_VANISHED_FILTER={raw!r} 该是 {want}"
os.environ[core.VANISHED_FILTER_ENV] = "0"
whole = list(CARDS)
assert shelf() == OFF and core._drop_vanished(sb, whole) is whole and not sb.calls, "关着: 不读视图、不动书架"
assert core.vanished_health()["on"] is False and core.vanished_health()["read_age_s"] is None
del os.environ[core.VANISHED_FILTER_ENV]

# ⑥ 和回流闸一起: 先拿删了的、再过闸, 各自保底。B 品牌 9 张删了、剩下那张 (B_09) 被闸挡 → 闸的保底留下 B_09,
#    不是把删了的那 9 张留回来; 闸只问还在书架上的卡
core.RETURN_GATE_DEFAULT = True
sb = v_use(VanishedSB([gone_row(f"B_{i:02d}", 100) for i in range(9)] + [gone_row("A_00", 100)],
                      gate=[gate_row("B_09", "fail", "efficacy"), gate_row("A_01", "hold", "hold")]))
n, _, _, prompt_both = shelf()
assert n == 49 and "[B_09]" in prompt_both and not [i for i in range(9) if f"[B_{i:02d}]" in prompt_both] \
    and "[A_00]" not in prompt_both and "[A_01]" not in prompt_both, f"先拿删了的、再过闸: 书架 {n}"
assert (core.vanished_health()["dropped"], core.vanished_health()["brands_kept"]) == (10, 0) \
    and (core.gate_health()["would_drop"], core.gate_health()["brands_kept"]) == (1, 1), \
    (core.vanished_health(), core.gate_health())
assert [c[3] for c in sb.calls if c[1] == "tv_note_links"] == [50], f"回流闸只问还在书架上的 50 张: {sb.calls}"
core.RETURN_GATE_DEFAULT = False

# ⑦ 翻页: 一页装不下就接着读, 一行不漏
core.VANISHED_PAGE = 2
sb = v_use(VanishedSB(ROWS))
assert shelf()[0] == 57 and [c[3] for c in v_reads(sb)] == [(0, 1), (2, 3), (4, 5), (6, 7)], v_reads(sb)
assert core.vanished_health()["long_gone"] == 4
core.VANISHED_PAGE = saved_v[1]

# ⑧ 读卡住不堵借阅: 最多等 VANISHED_WAIT_S, 等不到用手上那份 (一次都没读成过 → 这次不筛)、记一笔 (一次读只记一笔);
#    线程读完自己写回, 下一次借阅就按名单筛
assert saved_v[2] <= 5, "借阅最多为这一读等几秒 (写作台等馆员 60 秒)"
core.VANISHED_WAIT_S = 0.2
release = threading.Event()
sb = v_use(VanishedSB(ROWS, stall=release))
t0 = time.monotonic()
assert shelf() == OFF and time.monotonic() - t0 < 5, "读卡住时借阅照常回 (不筛), 不干等"
assert shelf() == OFF and len(v_reads(sb)) == 1, "那次读还没回来: 不再起第二次读"
h = core.vanished_health()
assert (h["read_ok"], h["read_errors"]) == (False, 1), f"没等到记一笔, 同一次读只记一笔: {h}"
release.set()
v_settle()
assert shelf()[0] == 57 and len(v_reads(sb)) == 1 and core.vanished_health()["read_ok"] is True, "线程读完写回, 下一次借阅就筛"
core.VANISHED_WAIT_S = saved_v[2]

# ⑨ library_version 摘要卡面 (D-154, 评审 D2): 卡还在书架上、没重策展, 但档位 / 伪爆标记 / 摘录 / curated_at 变了 → 版本串变;
#    不进摘要的字段 (rank、批注) 不动版本串; 卡的顺序不影响
sb = v_use(VanishedSB([]))
base_v = core.library_version(CARDS)


def edited(nid="C_07", **kw):
    return [dict(c, **kw) if c["source_note_id"] == nid else c for c in CARDS]


for name, kw in (("摘录", {"raw_excerpt": "excerpt of C_07 (运营改过正文)"}), ("档位", {"tier": "参考"}),
                 ("伪爆标记", {"synthetic": True}), ("curated_at", {"curated_at": "2026-08-01"})):
    assert core.library_version(edited(**kw)) != base_v, f"卡面的{name}改了, 版本串必须变 (不然缓存里那张旧卡继续借出去)"
assert core.library_version(edited(rank_score=9.9, why_it_worked="别的批注", hook_type="x")) == base_v, \
    "排序分和批注不进摘要 (rank 每天连续重排, 进了就天天掉缓存)"
assert core.library_version(list(reversed(CARDS))) == base_v, "卡的顺序不影响版本串"
assert core.library_version(edited(raw_excerpt=None)) == core.library_version(edited(raw_excerpt="")) != base_v, \
    "没有摘录的卡照样能算"
assert core.library_version(edited(synthetic=None)) == base_v, "伪爆标记 None 和 False 是一回事"
assert core.library_version(edited("C_07", tier="参考")) != core.library_version(edited("C_08", tier="参考")), \
    "档位是跟着卡摘要的: 换一张卡降档, 版本串不一样"
core.fetch_candidates = lambda sb, **kw: edited(raw_excerpt="excerpt of C_07 (运营改过正文)")
assert shelf()[2] != OFF[2], "端到端: 一张卡改了摘录, 缓存键换了"
core.fetch_candidates = lambda sb, **kw: list(CARDS)
assert shelf() == OFF, "卡面没变: 版本串、缓存键、prompt 一字不差"

v_settle()
core._gate_clock, core.VANISHED_PAGE, core.VANISHED_WAIT_S, core.RETURN_GATE_DEFAULT = saved_v
for name, val in ((core.VANISHED_FILTER_ENV, saved_env_v), (core.RETURN_GATE_ENV, saved_env_g)):
    if val is not None:
        os.environ[name] = val
v_use(object())
logging.getLogger("flywheel_librarian").disabled = False
print("✓ D-154: 出处帖在飞书里删了满 36 小时的卡不借 (默认开, 环境变量只能关); 还在宽限里 / 时刻读不懂的照借; 10 分钟读一次, "
      "读失败沿用上一次的名单、从没读成过不筛、读卡住不堵借阅; 品牌保底; 先于回流闸; library_version 摘要卡面 "
      "(档位 / 伪爆标记 / 摘录 / curated_at 变了缓存键就换)")

# ══ §13 · 品类分层 + 别的客户的卡只借结构 (D-191, owner 12-01) ═══════════════════════════════════════════════════
# 夹具全是假的: 新牌 (这次写作的项目, 写作台项目 d-new → TV 项目 TV_N, 教育)、乙牌 (别的客户, 教育)、丙牌 (别的客户, 保健品)、
# 丁牌 (别的客户, 美妆)、戊牌 (别的客户, 只在 TV 项目表里)。外部书架配置也是假的 (写在临时文件里), 不碰真配置的品牌。
import json  # noqa: E402
import tempfile  # noqa: E402

TI = core.T
logging.getLogger("flywheel_librarian").disabled = True   # 下面故意让读数失败、卡住
core._read_vanished = lambda sb: (frozenset(), 0)          # 已删的帖、投流在 §11 / §12 测过了, 这一节的假库不认
core._VANISHED.update(at=None, ids=None, thread=None, started=0.0, late=None)
core._read_paid_source = lambda sb, table, where, cols, order: []
saved_env_t = os.environ.pop(TI.TIERS_ENV, None)
saved_t = (TI._clock, TI.READ_WAIT_S, core.RETURN_GATE_DEFAULT, core.X.shelf_for)
core.RETURN_GATE_DEFAULT = False
core.X.shelf_for = lambda sb, brief, **kw: []
core.get_supabase = lambda *a, **k: object()
tclock = [50000.0]
TI._clock = lambda: tclock[0]
TI._read_source = REAL_READ_TIERS

TV_ROWS = [
    {"project_id": "TV_B", "brand": "乙牌", "product": "乙牌课程、乙牌留学/乙行", "category": "教育"},
    {"project_id": "TV_C", "brand": "丙牌", "product": "丙牌营养粉", "category": "保健品"},
    {"project_id": "TV_D", "brand": "丁牌", "product": "丁丁面霜", "category": "美妆"},
    {"project_id": "TV_N", "brand": "新牌", "product": "新牌网课", "category": "教育"},
    {"project_id": "TV_E", "brand": "戊牌", "product": "教育，X", "category": "其他"},   # 品类词 / 一个字的「产品」不进词表
]
MAP_ROWS = [{"tv_project_id": "TV_N", "project_id": "d-new"}, {"tv_project_id": "TV_B", "project_id": "d-b"},
            {"tv_project_id": "TV_B", "project_id": "d-two"}, {"tv_project_id": "TV_C", "project_id": "d-two"},
            {"tv_project_id": "TV_GONE", "project_id": "d-gone"}]
TABLES = {"projects": TV_ROWS, "tv_project_map": MAP_ROWS}
tier_calls: list = []
TFAIL: set = set()
TSTALL: dict = {}


class TierSB:
    """假库: 只认那两张小表 select(cols).limit(n).execute(); 记下每次读了哪张表、哪几列、limit 多少。"""

    def schema(self, name):
        return _TierQ(name)


class _TierQ:
    def __init__(self, schema):
        self.q = {"schema": schema}

    def table(self, name):
        self.q["table"] = name
        return self

    def select(self, cols):
        self.q["cols"] = cols
        return self

    def limit(self, n):
        self.q["limit"] = n
        return self

    def execute(self):
        q = self.q
        tier_calls.append((q["schema"], q["table"], q["cols"], q.get("limit")))
        if q["table"] in TSTALL:
            assert TSTALL[q["table"]].wait(20), "卡住的那次读没被放行"
        if q["table"] in TFAIL:
            raise RuntimeError(f"PostgREST down ({q['table']})")
        return types.SimpleNamespace(data=[dict(r) for r in TABLES[q["table"]]])


def t_settle():
    t = TI._STATE["thread"]
    if t is not None:
        t.join(20)
        assert not t.is_alive(), "后台那次读没结束"


def t_use(sb):
    """换一个库, 像刚起的进程: 那两张表没读过, 计数清零。"""
    t_settle()
    core.get_supabase = lambda *a, **k: sb
    TI._STATE.update(at=None, next=None, projects=None, maps=None, thread=None, started=0.0, late=None, lex=None)
    TI.STATS.update(read_ok=None, read_errors=0, errors=0, src={s: 0 for s in TI.SOURCES}, base_stage=0,
                    lent={"own": 0, "same": 0, "other": 0}, withheld=0, notes_dropped=0)
    tier_calls.clear()
    return sb


# 假的外部书架配置 (只用来认品类 ext 那一步和细分品类; 形状和真配置一样, 过得了 load_config)
TMP = pathlib.Path(tempfile.mkdtemp(prefix="tiers_cfg_"))
FAKE_CFG = {"version": 1, "min_comments": 20, "max_age_days": 90, "min_external": 1, "max_per_borrow": 2,
            "show_per_request": 6, "mask_terms": ["己牌"], "min_external_categories": [],
            "categories": {"外教": ["新牌", "庚牌"], "外教二": ["乙牌"], "外补": ["丙牌"], "外药": ["辛牌"], "外空": ["壬牌"]},
            "internal_category": {"外教": "教育", "外教二": "教育", "外补": "保健品", "外药": "OTC药"}}
CFG_PATH = TMP / "shelf.json"
CFG_PATH.write_text(json.dumps(FAKE_CFG, ensure_ascii=False), encoding="utf-8")
real_load = core.X.load_config
core.X.load_config = lambda path=CFG_PATH: real_load(CFG_PATH if path == core.X.CONFIG_PATH else path)


def tcard(nid, brand, category, rank, **kw):
    c = {"source_note_id": nid, "brand": brand, "category": category, "rank_score": rank, "target_audience": None,
         "tier": "爆", "curated_at": "2026-11-01", "is_curated": True, "hook_type": "h", "structure": "s",
         "why_it_worked": "w", "transferable_tactic": "t", "raw_excerpt": f"excerpt of {nid}", "synthetic": False}
    c.update(kw)
    return c


# 真实的那种失败: 别的品类 (丙牌 / 丁牌) 40 张 rank 都高, 同品类 (乙牌) 13 张排在 41 名以后
TC = [tcard(f"TC_{i:02d}", "丙牌", "保健品", 2.00 - i * 0.01) for i in range(30)]
TD = [tcard(f"TD_{i:02d}", "丁牌", "美妆", 1.50 - i * 0.01) for i in range(10)]
TB = [tcard(f"TB_{i:02d}", "乙牌", "教育", 1.20 - i * 0.01) for i in range(13)]
EXCERPT_B0 = "我在乙牌报了课，三个月后终于拿到了第一份正式工作的录用通知，回头看那段日子真的很难熬"
TB[0].update(hook_type="反问开头",
             structure='先讲「乙牌课程帮我拿到面试邀请」再讲细节，最后说"三个月拿到offer真的不难"',
             why_it_worked="乙牌留学的真实经历引起共鸣：三个月后终于拿到了第一份正式工作",
             transferable_tactic="用“短句”收尾，可以套到新牌网课的开头", raw_excerpt=EXCERPT_B0)
TC[0].update(raw_excerpt="丙牌营养粉我喝了半年，体检报告上的数字一项一项好起来了", why_it_worked="丙牌营养粉的前后对比")
TN = [tcard(f"TN_{i:02d}", "新牌", "教育", 0.50 - i * 0.01, why_it_worked="新牌网课的用户故事") for i in range(4)]
SHELF13 = TC + TD + TB
NEW = {"consumer": "deskcore", "project_id": "d-new", "brand": "新牌", "project_name": "新牌-申诉",
       "system_prompt": "写给想换工作的人", "explore": False}
ids13 = lambda cs: [c["source_note_id"] for c in cs]   # noqa: E731
top8 = ids13(sorted(SHELF13, key=core._rank_key)[:8])


def ctx_for(brief, cards, sb=None):
    t_use(sb or TierSB())
    return TI.context(core.get_supabase(), brief, cards, project_text=core._project_text(brief), path=CFG_PATH)


# ⓪ 冻结的常数 (W-62 窗口里改一个就是部署日, D-188 补记) 和名额表
assert (TI.TIERS_REV, TI.SAME_BASE, core.SHORTLIST_GLOBAL_KEEP, core.SHORTLIST_CAP) == (1, 12, 8, 24), "冻结的常数变了"
assert [TI.same_quota(n) for n in (0, 4, 8, 11, 12, 13, 41)] == [12, 8, 4, 1, 0, 0, 0], "名额表: q = max(0, 12 - n_own)"
assert SHIPPED_TIERS_DEFAULT is True, "品类分层代码默认开 (合并就生效; 回滚设 LIBRARIAN_CATEGORY_TIERS=0)"
TI.TIERS_DEFAULT = True
for raw, want in (("0", False), ("off", False), ("FALSE", False), ("no", False), ("1", True), ("on", True), ("", True)):
    os.environ[TI.TIERS_ENV] = raw
    assert TI.enabled() is want, f"LIBRARIAN_CATEGORY_TIERS={raw!r} 该是 {want}"
del os.environ[TI.TIERS_ENV]

# ① 认品类: map > card (预留) > own > ext > word > none, 每一步恰好一个才算
snap = TI.Snap(tuple(TV_ROWS), tuple(MAP_ROWS))
cfg = core.X.load_config(CFG_PATH)
assert cfg and cfg["internal_category"]["外教"] == "教育", "假配置要过得了 load_config"
own_of = lambda brief, cards: frozenset(TI._key(c) for c in cards if TI.is_own_brand(c.get("brand"), TI.brand_text(brief)))  # noqa: E731
R = lambda brief, cards=(), s=snap: TI.resolve_category(brief, list(cards), s, cfg, own_of(brief, cards),   # noqa: E731
                                                       core._project_text(brief))
assert R(NEW, TN) == ("教育", "map"), "映射到的 TV 项目只有一个品类 → map"
assert R(dict(NEW, project_id="d-b"), [tcard("x", "新牌", "保健品", 1)]) == ("教育", "map"), "map 比 own 先"
assert R(dict(NEW, project_id="d-two"), TN) == ("教育", "own"), "映射到两个品类的 TV 项目: map 这一步不算, 看 own"
assert R(dict(NEW, project_id="d-gone"), TN) == ("教育", "own"), "映射到的 TV 项目不在项目表里: map 不算"
assert R(NEW, TN, TI.Snap(None, None)) == ("教育", "own"), "那两张表从没读成过: map 跳过"
assert R(dict(NEW, project_id="d-x"), TN + [tcard("y", "新牌", "美妆", 1)]) == ("教育", "ext"), \
    "本品牌的卡两个品类: own 不算, 落到 ext (新牌登记在外部品类里)"
assert R(dict(NEW, project_id="d-x", brand="新品牌甲", project_name=""), [tcard("y", "新品牌甲", "美妆", 1),
                                                                      tcard("z", "新品牌甲", "教育", 1)]) == (None, "none")
saved_hook = TI._context_card_category
TI._context_card_category = lambda brief, s: "母婴"
assert R(dict(NEW, project_id="d-x"), TN) == ("母婴", "card") and R(NEW, TN) == ("教育", "map"), \
    "预留的情境卡那一步: 排在 map 后面、own 前面"
TI._context_card_category = lambda brief, s: "不是品类词"
assert R(dict(NEW, project_id="d-x"), TN) == ("教育", "own"), "情境卡给的不是受控词表里的词: 不算"
TI._context_card_category = saved_hook
assert TI._context_card_category(NEW, snap) is None, "情境卡今天还没有: 恒为 None"
reg = {"consumer": "deskcore", "project_id": "d-r", "brand": "庚牌", "project_name": "庚牌-找工作"}
assert R(reg) == ("教育", "ext"), "登记在外部品类里、没有映射也没有自己卡的品牌 → ext (经 internal_category 换成 TV 品类词)"
assert R(dict(reg, project_name="庚牌 丙牌")) == (None, "none"), \
    "对上两个外部品类、换出两个 TV 品类: ext 不算 (不按配置顺序取第一个)"
assert R(dict(reg, brand="辛牌", project_name="")) == ("OTC药", "ext")
assert R(dict(reg, brand="壬牌", project_name="")) == (None, "none"), "外部品类没有对齐那一行: 换不出来, 不算"
assert R(dict(reg, project_name="庚牌 壬牌")) == (None, "none"), "对上的外部品类有一个换不出来: 整步不算"
cfg_ok_two = dict(cfg, internal_category=dict(cfg["internal_category"], 外药="教育"))
assert TI.resolve_category(dict(reg, project_name="庚牌 辛牌"), [], snap, cfg_ok_two, frozenset(), "") == ("教育", "ext"), \
    "对上两个外部品类、换出同一个 TV 品类: 算"
cfg_bad = dict(cfg, internal_category=dict(cfg["internal_category"], 外药="OTC"))
assert TI.resolve_category(dict(reg, brand="辛牌", project_name=""), [], snap, cfg_bad, frozenset(), "") == (None, "none"), \
    "对齐表的值不在受控词表里 (OTC ≠ OTC药): 当认不出"
w = {"consumer": "deskcore", "project_id": "d-w", "brand": "", "project_name": "无名"}
assert R(dict(w, system_prompt="写美妆种草")) == ("美妆", "word"), "项目文本里只有一个品类词 → word (老的 +2 那条)"
assert R(dict(w, system_prompt="美妆和个护都写")) == (None, "none"), "两个品类词: 不算"
assert R(dict(w, system_prompt="其他都不重要")) == (None, "none"), "「其他」不算品类词"
assert R(dict(w, draft_topic="美妆")) == (None, "none"), "只看项目级字段, 本次 delta 不算"
assert TI.is_own_brand("RIO", "rio 夏季") and not TI.is_own_brand("RIO", "period 夏季") and not TI.is_own_brand("", "x"), \
    "短拉丁品牌按词边界 (X._term_regex), 不会在长词里对上"
# 「其他」在哪一步都不算 (评审 12-01): 映射到「其他」的 TV 项目、本品牌的卡全是「其他」、对齐表 / 情境卡给「其他」→ 这一步不算, 往下看
snap_oth = TI.Snap(tuple(TV_ROWS), tuple(MAP_ROWS) + ({"tv_project_id": "TV_E", "project_id": "d-oth"},))
oth = {"consumer": "deskcore", "project_id": "d-oth", "brand": "戊牌", "project_name": "戊牌"}
assert R(oth, [tcard("o1", "戊牌", "其他", 1)], snap_oth) == (None, "none"), "映射 / 本品牌的卡给出「其他」: 不算认出了品类"
assert R(dict(oth, system_prompt="写美妆"), [tcard("o1", "戊牌", "其他", 1)], snap_oth) == ("美妆", "word"), "「其他」不算, 往下看"
cfg_oth = dict(cfg, internal_category=dict(cfg["internal_category"], 外空="其他"))
assert TI.resolve_category(dict(reg, brand="壬牌", project_name=""), [], snap, cfg_oth, frozenset(), "") == (None, "none"), \
    "对齐表写「其他」: ext 不算"
TI._context_card_category = lambda brief, s: "其他"
assert R(dict(NEW, project_id="d-x"), TN) == ("教育", "own"), "情境卡给「其他」: 不算"
TI._context_card_category = saved_hook
# 本品牌 (评审 12-01): 有映射的项目按映射到的 TV 项目的品牌认 (同一个词, 不是包含); 没映射的才看 brief 的品牌 / 项目名
assert TI.mapped_brands(NEW, snap) == ("新牌",) and TI.mapped_brands(dict(NEW, project_id="d-two"), snap) == ("丙牌", "乙牌")
assert TI.mapped_brands(dict(NEW, project_id="d-gone"), snap) is None and TI.mapped_brands(dict(NEW, project_id="d-x"), snap) is None \
    and TI.mapped_brands(NEW, TI.Snap(None, None)) is None, "没映射 / 映射到的 TV 项目不在表里 / 表没读成过 → None (老口径)"
SH_OWN = TB[:2] + TN[:2]
assert TI.own_brands(SH_OWN, TI.brand_text(dict(NEW, project_name="新牌对标乙牌")), ("新牌",)) == frozenset({"新牌"}), \
    "有映射: 项目名里提到别的客户 (乙牌) 也不算本品牌"
assert TI.own_brands(SH_OWN, TI.brand_text(dict(NEW, project_name="新牌对标乙牌")), None) == frozenset({"新牌", "乙牌"}), \
    "没映射: 还是老口径 (包含) —— 剩下的口子, 靠 W-69 ② 建映射 (D-191 记着)"
assert TI.own_brands(SH_OWN, "乙牌课堂", ("乙牌课堂",)) == frozenset() and TI.own_brands(SH_OWN, "乙牌课堂", None) == {"乙牌"}, \
    "有映射: 品牌是别的客户品牌的加长版 (乙牌课堂 ⊃ 乙牌) 也不算"
assert TI.own_brands([tcard("r", "RIO", "酒类", 1)], "", ("rio",)) == frozenset({"rio"}), "同一个词不分大小写 (X._same_term)"
snap_q = TI.Snap(tuple(TV_ROWS) + ({"project_id": "TV_Q", "brand": "乙牌课堂", "product": "乙牌课堂会员", "category": "教育"},),
                 tuple(MAP_ROWS) + ({"tv_project_id": "TV_Q", "project_id": "d-q"},))
brief_q = {"consumer": "deskcore", "project_id": "d-q", "brand": "乙牌课堂", "project_name": "乙牌课堂-求职"}
mq, tq = TI.mapped_brands(brief_q, snap_q), TI.brand_text(brief_q)
full_q = TI.full_lexicon(snap_q, cfg, SHELF13)
lex_q = {e["t"] for e in TI.request_lexicon(full_q, brief_q, snap_q, TI.own_brands(TB, tq, mq), tq, mq)}
assert mq == ("乙牌课堂",) and {"乙牌", "乙牌课程", "乙行"} <= lex_q and not {"乙牌课堂", "乙牌课堂会员"} & lex_q, \
    f"有映射: 词表只去掉映射到的 TV 项目的词, brief 的字里出现的别的客户名字照遮: {lex_q}"
lex_q_old = {e["t"] for e in TI.request_lexicon(full_q, brief_q, snap_q, TI.own_brands(TB, tq, None), tq, None)}
assert "乙牌" not in lex_q_old, "前提: 老口径 (没映射) 会把乙牌当成这个项目自己的词、不遮 —— 上面那条咬得住"
# 本品牌的名字里含着别的客户的名字 (评审 12-08, TV#334: 乙牌课堂 ⊃ 乙牌): 扫别家的词时整段落在本品牌词里的命中不算 ——
# 提到自己产品的批注不丢、四个字段里自己的名字不被遮掉半截; 单独提到乙牌的照丢照遮; 更长的别家词盖住本品牌的词照遮。
# 反证: 同一张词表去掉 protect (tuple(LQ)) 就是 12-08 之前的样子, 自己的名字遮掉半截、批注整句丢
LQ = TI.request_lexicon(full_q, brief_q, snap_q, TI.own_brands(TB, tq, mq), tq, mq)
assert {"乙牌课堂", "乙牌课堂会员"} <= set(LQ.protect) and {e["t"] for e in LQ} == lex_q, LQ.protect
assert core.clean_note("借乙牌课堂会员的开头提问", lex=LQ) == "借乙牌课堂会员的开头提问", "提到自己产品的批注不丢"
assert core.clean_note("借乙牌课堂会员的开头提问", lex=tuple(LQ)) == "", "反证: 不带 protect 就整句丢"
assert core.clean_note("借乙牌的开头提问", lex=LQ) == "" and core.clean_note("乙牌课堂和乙牌的开头都借", lex=LQ) == "" \
    and core.clean_note("借乙牌课程的结尾", lex=LQ) == "", "单独提到别的客户 (乙牌 / 乙牌课程) 照丢"
assert TI.transform("乙牌课堂会员的开头，对比乙牌", "原文无关", LQ) == "乙牌课堂会员的开头，对比某品牌"
assert TI.transform("乙牌课堂会员的开头", "原文无关", tuple(LQ)) == "某品牌课堂会员的开头", "反证: 不带 protect 就遮掉半截"
assert TI.own_notes({"why_relevant": "乙牌课堂会员的开头，对比乙牌"}, TI.Ctx(True, "教育", "map", 0, 0, frozenset(), tq,
                    frozenset(), LQ, {}))["why_relevant"] == "乙牌课堂会员的开头，对比某品牌"
LO = TI.Lex(({"t": "乙牌课堂", "k": "品牌"}, {"t": "课堂会", "k": "产品"}), protect=("乙牌",))
assert TI.transform("乙牌课堂的开头", "原文无关", LO) == "某品牌的开头" and TI.names_term("乙牌课堂的开头", LO), \
    "别家的词比本品牌的词长、盖住它: 整个遮"
assert TI.transform("乙牌堂课堂会员", "原文无关", TI.Lex(({"t": "课堂会", "k": "产品"},), protect=("乙牌堂课",))) == "乙牌堂某产品员" \
    and TI.names_term("乙牌堂课堂会员", TI.Lex(({"t": "课堂会", "k": "产品"},), protect=("乙牌堂课",))), \
    "别家的词和本品牌的词只重了半截: 照遮"
assert TI.Lex((), protect=("乙牌课堂",)) == () and not TI.names_term("乙牌课堂", TI.Lex((), protect=("乙牌课堂",))) \
    and TI.transform("乙牌课堂", "原文无关", TI.Lex((), protect=("乙牌课堂",))) == "乙牌课堂", "没有别家的词: 什么都不动"
# 产品那一格按 ，,、/；;+&|（）() 和空白拆, 留 2 个字以上的 (评审 12-01: 只按 ，,、/ 拆, 「乐享Pro；XQ9 套装」整个对不上)
snap_p = TI.Snap(({"project_id": "TV_P", "brand": "甲牌", "category": "个护",
                   "product": "乐享Pro；XQ9 套装（礼盒）+双子&星|月\n新线｜极光(mini);晨露"},), ())
terms_p = [e["t"] for e in TI.full_lexicon(snap_p, None, [])]
assert terms_p == ["甲牌", "乐享Pro", "XQ9", "套装", "礼盒", "双子", "新线", "极光", "mini", "晨露"], terms_p
assert TI.transform("用XQ9 做前后对比，乐享Pro的卖点放在第二段", "原文无关", tuple({"t": t, "k": "产品"} for t in terms_p[1:])) \
    == "用某产品 做前后对比，某产品的卖点放在第二段"
# 两个 TV 项目写了同一个产品 / 品牌 (评审 12-08; 同一品牌分了几期的就是这样): 词表把两个项目都记在这个词上, 映射到后一个的项目
# 不把自己的产品当别家的遮掉、不丢提到它的批注; 别家的照遮。反证: 只留第一个项目 → 丁牌贴进了词表, 下面两条红
snap_d = TI.Snap(({"project_id": "TV_D2", "brand": "丁牌", "product": "丁牌贴", "category": "OTC药"},
                  {"project_id": "TV_D3", "brand": "丁牌", "product": "丁牌贴；丁牌糖", "category": "OTC药"},
                  {"project_id": "TV_E", "brand": "戊牌", "product": "戊牌贴", "category": "OTC药"}),
                 ({"tv_project_id": "TV_D3", "project_id": "d-d3"},))
full_d = TI.full_lexicon(snap_d, None, [])
assert [(e["t"], e["o"]) for e in full_d] == [("丁牌", ("TV_D2", "TV_D3")), ("丁牌贴", ("TV_D2", "TV_D3")), ("丁牌糖", ("TV_D3",)),
                                              ("戊牌", ("TV_E",)), ("戊牌贴", ("TV_E",))], full_d
brief_d = {"consumer": "deskcore", "project_id": "d-d3", "brand": "丁牌", "project_name": "丁牌-三期"}
md, td = TI.mapped_brands(brief_d, snap_d), TI.brand_text(brief_d)
lex_d = TI.request_lexicon(full_d, brief_d, snap_d, TI.own_brands([], td, md), td, md)
assert {e["t"] for e in lex_d} == {"戊牌", "戊牌贴"}, f"映射到后一期: 两期共用的产品是自己的, 不遮: {lex_d}"
assert not TI.names_term("借丁牌贴的开头提问", lex_d) and TI.names_term("借戊牌贴的开头提问", lex_d), "批注提到自己的产品不丢, 提到别家的丢"

# ② 预筛分层: 新品牌 (本品牌 0 张, q = 12): rank 前 8 不变 + 12 张同品类 + 4 张别的品类
ctx = ctx_for(NEW, SHELF13)
assert (ctx.category, ctx.src, ctx.n_own, ctx.q) == ("教育", "map", 0, 12), ctx[:5]
legacy13 = core._shortlist_legacy(SHELF13, NEW)
assert not set(ids13(TB)) & set(ids13(legacy13)), "前提: 老预筛一张同品类的卡都给不到 (真实的那种失败)"
sl = core.shortlist(SHELF13, NEW, tiers=ctx)
same = [c for c in sl if c["category"] == "教育"]
assert len(sl) == 24 and len(same) == 12 and ids13(same) == ids13(TB[:12]), f"同品类该补满 12 张: {ids13(sl)}"
assert set(top8) <= set(ids13(sl)), "rank 前 8 张照旧无条件保留"
fill = [x for x in ids13(sl) if x not in top8 and x not in ids13(TB)]
assert fill == ids13(TC[8:12]), f"剩下 4 个位子按 rank 从【不是同品类】的卡里补: {fill}"
assert ids13(sl) == ids13(sorted(sl, key=core._rank_key)), "输出照旧按 rank 降序"
assert core.shortlist(SHELF13, NEW) == legacy13 and core.shortlist(SHELF13, NEW, tiers=None) == legacy13, \
    "不传上下文 (老调用方) → 老预筛"
# rank 前 8 是无条件的: 剩下的位子按 (人群词, rank) 补, 人群词命中的别的品类卡排在前 8 前面也挤不掉它们
aud_d = [tcard(f"AD_{i}", "丁牌", "美妆", 0.20 - i * 0.01, target_audience=["想换工作的人"]) for i in range(6)]
ctx_k = ctx_for(NEW, SHELF13 + aud_d)
sl_k = core.shortlist(SHELF13 + aud_d, NEW, tiers=ctx_k)
assert set(top8) <= set(ids13(sl_k)) and [x for x in ids13(sl_k) if x.startswith("AD_")] == ids13(aud_d[:4]) \
    and len([c for c in sl_k if c["category"] == "教育"]) == 12, f"前 8 照旧 + 12 张同品类 + 4 张人群词命中的: {ids13(sl_k)}"
# 本品牌 4 张 (rank 全库最低): 全进; 同品类 8 张; 别的品类补 4 张
ctx4 = ctx_for(NEW, SHELF13 + TN)
sl4 = core.shortlist(SHELF13 + TN, NEW, tiers=ctx4)
assert ctx4.q == 8 and set(ids13(TN)) <= set(ids13(sl4)) and ids13([c for c in sl4 if c["brand"] == "乙牌"]) == ids13(TB[:8]) \
    and len(sl4) == 24, f"本品牌 4 张全进、同品类 8 张: {ids13(sl4)}"
# 同品类的卡已经在 rank 前 8 里的算进名额; 细分品类 (同一个外部品类里登记的品牌) 先放; 人群词其次
hi_b = [tcard(f"HB_{i}", "乙牌", "教育", 3.0 - i * 0.01) for i in range(3)]
fine_cards = [tcard(f"GB_{i:02d}", "庚牌", "教育", 0.90 - i * 0.01) for i in range(3)]
aud_card = [tcard("AB_00", "乙牌", "教育", 0.10, target_audience=["想换工作的人"])]
shelf_f = SHELF13 + hi_b + fine_cards + aud_card
ctx_f = ctx_for(NEW, shelf_f)
assert ctx_f.fine == frozenset({"新牌", "庚牌"}) and ctx_f.q == 12, ctx_f.fine
sl_f = core.shortlist(shelf_f, NEW, tiers=ctx_f)
got_same = [c["source_note_id"] for c in sl_f if c["category"] == "教育"]
assert len(got_same) == 12 and set(ids13(hi_b)) <= set(got_same), "rank 前 8 里的同品类卡算进名额 (一共还是 12 张)"
assert set(ids13(fine_cards)) <= set(got_same) and "AB_00" in got_same and "TB_04" in got_same \
    and "TB_05" not in got_same, f"同品类里先放细分品类 (同一个外部品类里登记的品牌) 的卡, 再放人群词命中的, 再按 rank: {got_same}"
# 开关关着 / 品类认不出 / q == 0 → 老预筛, 一个字节都不差
assert core.shortlist(SHELF13, NEW, tiers=ctx._replace(on=False)) == legacy13, "关着: 老预筛"
assert core.shortlist(SHELF13, NEW, tiers=ctx._replace(category=None)) == legacy13, "品类认不出: 老预筛"
# 成熟品牌 (本品牌 12 / 13 / 20 / 41 张): 和老预筛一个字节都不差。夹具里同品类、不是本品牌的卡在老预筛的补位区里
# (带人群词, 老预筛靠 +1 把它们排在别的品类前面), 分层的算法要是在 q == 0 时也跑, 结果就不一样 (下面那条反证钉着)
for n in (12, 13, 20, 41):
    mine = [tcard(f"M{n}_{i:02d}", "新牌", "教育", 0.40 - i * 0.001) for i in range(n)]
    peers = [tcard(f"P{n}_{i:02d}", "乙牌", "教育", 0.30 - i * 0.001, target_audience=["想换工作的人"]) for i in range(6)]
    shelf_m = SHELF13 + mine + peers
    ctx_m = ctx_for(NEW, shelf_m)
    assert ctx_m.n_own == n and ctx_m.q == 0, (n, ctx_m.n_own, ctx_m.q)
    leg = core._shortlist_legacy(shelf_m, NEW)
    assert core.shortlist(shelf_m, NEW, tiers=ctx_m) == leg, f"本品牌 {n} 张: 预筛必须和老预筛一个字节都不差"
    if n < 16:   # 8 + n < 24: 还有补位区, 老预筛在那里放了同品类的卡
        assert any(c["source_note_id"].startswith("P") for c in leg), "前提: 同品类的卡在老预筛的补位区里"
        forced = TI.shortlist_tiered(shelf_m, NEW, ctx_m._replace(q=1), cap=24, keep=8, legacy=core._shortlist_legacy)
        assert forced != leg, "反证: 分层的算法在这个夹具上和老预筛不一样 (q == 0 走老预筛是构造出来的, 不是碰巧)"

# ③ 版本串后缀和缓存键: 开着 :ct1.{src}.{q}.{sha6}; 关着和以前一字不差; 映射 / 来源 / 名额 / 品类 / 本品牌变了就换; rank 变了不换
t_use(TierSB())
core.fetch_candidates = lambda sb, **kw: [dict(c) for c in SHELF13]
dry_on = core.librarian_select(NEW, dry_run=True)
assert ctx.own == frozenset(), "前提: 书架上没有新牌的卡, 本品牌那一段是空的"
sha = __import__("hashlib").sha256(f"教育\x1f{','.join(sorted(['新牌', '庚牌']))}\x1f".encode()).hexdigest()[:6]
assert dry_on["library_version"].endswith(f":ct1.map.12.{sha}") and dry_on["tiers"] == {"on": True, "src": "map", "q": 12, "n_own": 0}, \
    dry_on["library_version"]
assert TI.SUFFIX_RE.search(dry_on["library_version"]).groups() == ("1", "map", "12", sha)
assert TI.STATS["src"]["map"] == 0, "dry-run 不记来源计数"
os.environ[TI.TIERS_ENV] = "0"
dry_off = core.librarian_select(NEW, dry_run=True)
legacy_v = core.library_version(SHELF13)
assert dry_off["library_version"] == legacy_v and dry_off["cache_key"] == core.cache_key(NEW, legacy_v) \
    and dry_off["prompt"] == core.build_prompt(NEW, legacy13), "关着: 版本串、缓存键、prompt 和 D-191 之前一字不差"
assert dry_off["tiers"]["on"] is False and core.ROLE_TASK_INSTR_TIERS in dry_on["prompt"] \
    and core.TIERS_INSTR not in dry_off["prompt"], "开着用的是多三句的任务说明, 关着没有"
del os.environ[TI.TIERS_ENV]
v_of = lambda c: core.library_version(SHELF13, tiers=TI.suffix(c))   # noqa: E731
assert len({v_of(ctx), v_of(ctx._replace(src="own")), v_of(ctx._replace(q=11)), v_of(ctx._replace(category="保健品")),
            v_of(ctx._replace(fine=frozenset({"庚牌"}))), v_of(ctx._replace(own=frozenset({"甲牌"})))}) == 6, \
    "来源 / 名额 / 品类 / 细分品类 / 本品牌变了, 版本串都换 (评审 12-08: 映射改到同品类另一个品牌、本品牌卡数一样也要换)"
assert TI.suffix(ctx._replace(on=False)) is None and core.library_version(SHELF13, tiers=None) == legacy_v
reranked = [dict(c, rank_score=c["rank_score"] + 0.001) for c in SHELF13]
assert core.library_version(reranked, tiers=TI.suffix(ctx)) == v_of(ctx), "只有 rank 变了: 缓存键不换"
assert TI.suffix(ctx_for(dict(NEW, project_id="d-x", brand="无名", project_name="无名"), SHELF13)).startswith("ct1.none.12."), "认不出也带后缀 (prompt 变了)"

# ④ prompt: 任务说明多三句 (关着一字不差); 卡头写关系不写品牌; 不是本品牌的卡切原句、遮名字, 摘要照给但遮名字; 本品牌的原样
seen13: dict = {}


def llm13(*picks, notes=None):
    def llm(prompt, model, *, system=None, **kw):
        seen13["system"] = "\n".join(b["text"] for b in system)
        seen13["n"] = seen13.get("n", 0) + 1
        return json.dumps({"selected": [{"source_note_id": n, "why_relevant": (notes or {}).get(n, ("同品类申诉帖的开头", ""))[0],
                                         "borrow_what": (notes or {}).get(n, ("", "借结尾引导私信"))[1]} for n in picks]},
                          ensure_ascii=False)
    return llm


assert core.ROLE_TASK_INSTR_TIERS.count(core.TIERS_INSTR) == 1 and core.TIERS_INSTR not in core.ROLE_TASK_INSTR \
    and core.ROLE_TASK_INSTR_TIERS.replace("\n" + core.TIERS_INSTR, "") == core.ROLE_TASK_INSTR, "开着多三句, 别的一字不动"
assert core.TIERS_INSTR.count("。") == 3 and "投流" not in core.TIERS_INSTR and "外部参考" not in core.TIERS_INSTR \
    and "至少挑" not in core.TIERS_INSTR, "三句; 不提投流 (D-151 第 13 条) / 外部参考的用法"
core.fetch_candidates = lambda sb, **kw: [dict(c) for c in SHELF13 + TN]
core.get_cache = lambda sb, key: None
writes13: list = []
core.put_cache = lambda sb, key, brief, lib_v, sel, **kw: writes13.append((key, lib_v, json.loads(json.dumps(sel))))
t_use(TierSB())
core.call_anthropic = llm13("TN_00", "TB_00", "TC_00", notes={"TB_00": ("同品类申诉帖的开头", "借乙牌的结尾"),
                                                             "TC_00": ("体检报告上的数字一项一项好起来", "借结尾引导私信"),
                                                             "TN_00": ("新牌自己的老帖", "借新牌网课的开头")})
st13: dict = {}
sel13 = core.librarian_select(NEW, _status_out=st13)
sysx = seen13["system"]
cand = sysx.split("═══ 候选经验卡")[1].split("═══ 项目背景")[0]
assert core.ROLE_TASK_INSTR_TIERS in sysx, "开着: 任务说明多那三句"
assert "[TN_00] 爆|本品牌|教育" in cand and "[TB_00] 爆|同品类|教育" in cand and "[TC_00] 爆|别的品类|保健品" in cand, \
    "卡头第二格写关系, 不写品牌"
LEX_OTHERS = ("乙牌", "乙牌课程", "乙牌留学", "乙行", "丙牌", "丙牌营养粉", "丁牌", "丁丁面霜", "戊牌", "己牌", "庚牌")
assert not [x for x in LEX_OTHERS if x in sysx], f"别的客户的品牌 / 产品名一个都不出现在给馆员的 prompt 里: {[x for x in LEX_OTHERS if x in sysx]}"
b0 = cand.split("[TB_00]")[1].split("\n\n")[0]
assert "结构: 先讲「…」再讲细节，最后说「…」" in b0 and "为何有效: 某产品的真实经历引起共鸣：「…」" in b0, b0
assert "摘要: 我在某品牌报了课，三个月后终于拿到了第一份正式工作的录用通知" in b0, "不是本品牌的卡摘要照给 (挑题材要看), 名字遮掉"
n0 = cand.split("[TN_00]")[1].split("\n\n")[0]
assert "为何有效: 新牌网课的用户故事" in n0 and "摘要: excerpt of TN_00" in n0, "本品牌的卡原样"

# ⑤ 回包只借结构: 不是本品牌的内部卡 excerpt 拿掉、切原句、遮名字、批注带别的客户名字 / 抄原文的整句丢; 本品牌的原样
by13 = {s["source_note_id"]: s for s in sel13}
assert list(by13) == ["TN_00", "TB_00", "TC_00"] and st13["status"] == "ok", st13
own_row = by13["TN_00"]
assert own_row["excerpt"] == "excerpt of TN_00" and own_row["why_it_worked"] == "新牌网课的用户故事" \
    and own_row["borrow_what"] == "借新牌网课的开头" and own_row["rel"] == "own" and own_row["structure_only"] is False \
    and own_row["provenance"] == "本品牌自己的帖", f"本品牌的卡原样借 (自己的品牌 / 产品不遮): {own_row}"
b = by13["TB_00"]
assert b["excerpt"] is None and b["structure_only"] is True and b["rel"] == "same" and b["category"] == "教育" \
    and b["provenance"] == "同品类·公司别的客户的帖·只借结构，不提品牌", b
assert (b["hook_type"], b["structure"], b["why_it_worked"], b["transferable_tactic"]) == \
    ("反问开头", "先讲「…」再讲细节，最后说「…」", "某产品的真实经历引起共鸣：「…」", "用“短句”收尾，可以套到新牌网课的开头"), \
    f"四个字段: 引号里 ≥8 字切掉、短引号留着; 和原文逐字相同的 ≥10 字切掉; 别的客户的产品 / 品牌遮掉, 本品牌的不遮: {b}"
assert b["why_relevant"] == "同品类申诉帖的开头" and b["borrow_what"] == "", "批注带别的客户的品牌: 整句丢"
c0 = by13["TC_00"]
assert c0["excerpt"] is None and c0["rel"] == "other" and c0["provenance"] == "别的品类·公司别的客户的帖·只借可迁移的手法" \
    and c0["why_it_worked"] == "某产品的前后对比" and c0["why_relevant"] == "" and c0["borrow_what"] == "借结尾引导私信", \
    f"批注和原文逐字相同 ≥10 字: 整句丢; 「借结尾引导私信」这种手法批注留着: {c0}"
cached13 = {c["source_note_id"]: c for c in writes13[-1][2]}
assert cached13["TB_00"]["excerpt"] is None and cached13["TC_00"]["excerpt"] is None \
    and cached13["TN_00"]["excerpt"] == "excerpt of TN_00" and cached13["TB_00"]["rel"] == "same", \
    "进缓存的那份也不带别的客户的原文 (回包时再按书架算一遍)"
assert [dict(c, paid_boost=False) for c in writes13[-1][2]] == sel13, "回包 = 进缓存的那份 + paid_boost (再做一遍只借结构不变样)"
h13 = TI.tiers_health()
assert h13["lent"] == {"own": 1, "same": 1, "other": 1} and h13["src"]["map"] == 1 and h13["base_stage"] == 1 \
    and h13["notes_dropped"] == 2 and h13["withheld"] == 0, h13
assert TI.STATS["notes_dropped"] == 2
# 回包时按书架现算, 不信缓存行: 部署前的缓存行 (没有 rel、别的客户的卡带着原文) / 不在书架上的卡 / 缓存行说是别人的、其实是本品牌的
OLD13 = [{"source_note_id": "TN_01", "why_relevant": "同品牌", "borrow_what": "借钩子", "tier": "爆", "synthetic": False,
          "hook_type": "h", "structure": "s", "why_it_worked": "w", "transferable_tactic": "t", "excerpt": "excerpt of TN_01"},
         {"source_note_id": "TB_00", "why_relevant": "开头像：体检报告上的数字一项一项好起来了", "borrow_what": "借乙牌的结构", "tier": "爆", "synthetic": False,
          "hook_type": "反问开头", "structure": "s", "why_it_worked": "乙牌的帖", "transferable_tactic": "t", "excerpt": EXCERPT_B0},
         {"source_note_id": "GONE_1", "why_relevant": "r", "borrow_what": "b", "tier": "爆", "hook_type": "h", "structure": "s",
          "why_it_worked": "说「丙牌营养粉喝了半年真的有用」", "transferable_tactic": "t", "excerpt": "不在书架上的卡的原文", "rel": "own"},
         {"source_note_id": "TN_02", "why_relevant": "r", "borrow_what": "b", "tier": "爆", "hook_type": "h", "structure": "s",
          "why_it_worked": "某品牌的帖", "transferable_tactic": "t", "excerpt": None, "rel": "other", "structure_only": True},
         {"source_note_id": "TN_03", "why_relevant": "像那张：三个月后终于拿到了第一份正式工作", "borrow_what": "像乙牌那样收尾",
          "tier": "爆", "hook_type": "h", "structure": "说「新牌网课陪我走过最难的三个月」", "why_it_worked": "w",
          "transferable_tactic": "t", "excerpt": "excerpt of TN_03"}]
key_on = core.librarian_select(NEW, dry_run=True)["cache_key"]
core.get_cache = lambda sb, key: [dict(c) for c in OLD13] if key == key_on else None
seen13["n"] = 0
hit13 = core.librarian_select(NEW)
assert seen13["n"] == 0, "命中缓存: 不调模型"
TAGS_OWN = {"rel": "own", "category": "教育", "provenance": "本品牌自己的帖", "structure_only": False}
assert {k: v for k, v in hit13[0].items() if k != "paid_boost"} == dict(OLD13[0], validated_hits=[], external=False, **TAGS_OWN), \
    ("部署前的本品牌缓存行: 内容一个字节都不动, 只补上 rel / category / provenance / structure_only (validated_hits / external "
     "是命中缓存时一直就补的)", hit13[0])
assert hit13[1]["excerpt"] is None and hit13[1]["why_it_worked"] == "某品牌的帖" and hit13[1]["rel"] == "same" \
    and hit13[1]["borrow_what"] == "借某品牌的结构" and hit13[1]["why_relevant"] == "开头像：「…」", \
    "部署前的缓存行: 别的客户的卡回包时拿掉原文、四个字段和批注遮名字; 批注里抄的这一摞里另一张卡 (丙牌那张) 的原文切掉"
assert {k: v for k, v in hit13[4].items() if k not in ("paid_boost", "why_relevant", "borrow_what")} == \
    {k: v for k, v in dict(OLD13[4], validated_hits=[], external=False, **TAGS_OWN).items() if k not in ("why_relevant", "borrow_what")} \
    and (hit13[4]["why_relevant"], hit13[4]["borrow_what"]) == ("像那张：「…」", "像某品牌那样收尾"), \
    ("部署前的本品牌缓存行: 原文和四个字段不动 (本品牌自己的引号也不切); 批注里抄的别的客户的原文 (这一摞里乙牌那张的摘要) 切掉、"
     "别的客户的名字遮掉", hit13[4])
assert hit13[2]["excerpt"] is None and hit13[2]["rel"] == "other" and hit13[2]["why_it_worked"] == "说「…」", \
    "不在书架上的卡: 算别的客户 (不信缓存行写的 own), 不带原文"
assert hit13[3]["excerpt"] == "excerpt of TN_02" and hit13[3]["why_it_worked"] == "新牌网课的用户故事" and hit13[3]["rel"] == "own" \
    and hit13[3]["structure_only"] is False, "缓存行说是别人的、书架上是本品牌的: 按书架还回原文和四个字段"
assert OLD13[1]["excerpt"] == EXCERPT_B0 and "paid_boost" not in OLD13[1], "不改传进来的缓存行"
assert TI.tiers_health()["withheld"] == 2, "回包时还带着原文、在这里拿掉的记数 (部署前 / 回滚命中的缓存行)"
# 回滚 (LIBRARIAN_CATEGORY_TIERS=0): 缓存键回到部署前那一把, 命中部署前的缓存行 —— 本品牌的卡照样带原文, 别人的照样不带
os.environ[TI.TIERS_ENV] = "0"
key_off = core.cache_key(NEW, core.library_version(SHELF13 + TN))
assert core.librarian_select(NEW, dry_run=True)["cache_key"] == key_off != key_on
core.get_cache = lambda sb, key: [dict(c) for c in OLD13[:2]] if key == key_off else None
rb = core.librarian_select(NEW)
assert rb[0]["excerpt"] == "excerpt of TN_01" and rb[1]["excerpt"] is None and rb[1]["why_it_worked"] == "某品牌的帖" \
    and rb[1]["borrow_what"] == "借某品牌的结构" and rb[0]["rel"] == "own", f"回滚之后本品牌的卡还带原文, 别的客户的照样只借结构: {rb}"
del os.environ[TI.TIERS_ENV]
core.get_cache = lambda sb, key: None
# 外部卡原样 (D-140 那条路): 回包和 _enrich 的那一行一样 (多 paid_boost)
EXT13 = {"source_note_id": "ext:E9", "external": True, "category": "外教", "comments": 90, "masked": True,
         "raw_excerpt": "别家的帖, 提到乙牌", "structure": "先问后答「这是一段很长的引号里的话」", "why_it_worked": "抓到时每天 30 条评论",
         "rank_score": 0.5}
core.X.shelf_for = lambda sb, brief, **kw: [dict(EXT13)]
core.call_anthropic = llm13("ext:E9", "TN_00")
t_use(TierSB())
sel_e = core.librarian_select(dict(NEW, project_id="d-new"))
e_row = sel_e[0]
assert e_row["excerpt"] == "别家的帖, 提到乙牌" and e_row["structure"] == EXT13["structure"] and e_row["rel"] == "same" \
    and e_row["structure_only"] is False and e_row["provenance"] == "外部·别家同品类的帖·只借结构，不提品牌", \
    f"外部卡不归只借结构那一步管 (D-140 的遮挡照旧): {e_row}"
assert TI.structure_only([dict(EXT13)], ctx) == [dict(EXT13)], "外部卡一个字节都不动"
core.X.shelf_for = lambda sb, brief, **kw: []
# 先只借结构、再加投流那一句: 那一句原样在最前面 (写作台 card_v 按原话摘掉它), 投没投过流的同一张卡 card_v 一样。
# 夹具里有个客户的产品名正好是那一句里的几个字 (「内容带来」): 要是先加那一句再遮, 那一句就被遮坏了, 写作台摘不掉
TABLES["projects"] = TV_ROWS + [{"project_id": "TV_Z", "brand": "壹牌", "product": "内容带来", "category": "其他"}]
t_use(TierSB())
core._read_paid_source = lambda sb, table, where, cols, order: [{"note_id": "TB_00"}] if table == "notes" else []
core._PAID.update(at=None, next=None, flagged=None, events=None, window=None, thread=None, started=0.0, late=None)
core._PAID["ok_at"] = {"flagged": None, "events": None}
core.call_anthropic = llm13("TB_00")
paid_row = core.librarian_select(dict(NEW, draft_topic="换个选题"))[0]
core._read_paid_source = lambda sb, table, where, cols, order: []
core._PAID.update(at=None, next=None, flagged=None, events=None, window=None, thread=None, started=0.0, late=None)
core._PAID["ok_at"] = {"flagged": None, "events": None}
plain_row = core.librarian_select(dict(NEW, draft_topic="换个选题"))[0]
TABLES["projects"] = TV_ROWS
assert paid_row["paid_boost"] is True and paid_row["why_it_worked"].startswith(core.PAID_BOOSTED_LINE + "。某产品"), paid_row


def card_v(r):     # 写作台 card_v 的样子: 按原话摘掉投流那一句前缀
    why = r["why_it_worked"]
    for line in (core.PAID_BOOST_LINE, core.PAID_BOOSTED_LINE):
        why = why[len(line) + 1:] if why.startswith(line + "。") else ("" if why == line else why)
    return {k: (why if k == "why_it_worked" else r[k]) for k in TI.STRUCT_FIELDS + ("excerpt",)}


assert card_v(paid_row) == card_v(plain_row), "遮在投流那一句之前: 摘掉那一句前缀后两边一样 (aw card_v)"
# 词表: 本品牌的词不遮; 品类词、一个字的不进; 不冻结 (新 TV 项目 10 分钟后就遮上), 不进缓存键
full = TI.full_lexicon(snap, cfg, SHELF13)
terms = {e["t"] for e in full}
assert {"乙牌", "乙牌课程", "乙牌留学", "乙行", "丙牌营养粉", "丁丁面霜", "新牌网课", "己牌", "庚牌", "辛牌", "壬牌"} <= terms \
    and "教育" not in terms and "X" not in terms, f"词表: TV 项目品牌 + 产品 (按 、/ 拆开)、配置品牌、mask_terms; 品类词和一个字的不进: {terms}"
assert not {"新牌", "新牌网课"} & {e["t"] for e in ctx.lex} and "乙牌" in {e["t"] for e in ctx.lex}, "这次的词表去掉本品牌自己的词"
TABLES["projects"] = TV_ROWS + [{"project_id": "TV_K", "brand": "癸牌", "product": "癸牌新品", "category": "美妆"}]
TB[1].update(why_it_worked="癸牌新品的开箱")
core.fetch_candidates = lambda sb, **kw: [dict(c) for c in SHELF13 + TN]
core.call_anthropic = llm13("TB_01")
t_use(TierSB())
tclock[0] += 1
k1 = core.librarian_select(NEW, dry_run=True)["cache_key"]
TABLES["projects"] = TV_ROWS
tclock[0] += TI.READ_TTL_S + 1
t_settle()
k0 = core.librarian_select(NEW, dry_run=True)["cache_key"]
t_settle()
assert k0 == k1, "词表变了 (新进一个客户) 缓存键不换: 词表不进缓存键"
TABLES["projects"] = TV_ROWS + [{"project_id": "TV_K", "brand": "癸牌", "product": "癸牌新品", "category": "美妆"}]
r_before = core.librarian_select(NEW)[0]
tclock[0] += TI.READ_TTL_S + 1
core.librarian_select(NEW, dry_run=True)
t_settle()
r_after = core.librarian_select(dict(NEW, draft_topic="又一个选题"))[0]
assert r_before["why_it_worked"] == "癸牌新品的开箱" and r_after["why_it_worked"] == "某产品的开箱", \
    f"词表不冻结: 新 TV 项目读进来之后就遮上 ({r_before['why_it_worked']} → {r_after['why_it_worked']})"
TABLES["projects"] = TV_ROWS
TB[1].update(why_it_worked="w")
# 出错兜底: 只借结构那一步自己崩了 → 内部卡一律不带原文 (fail closed), 外部卡不动, 记数
saved_rel = TI.relation
TI.relation = lambda card, c: (_ for _ in ()).throw(RuntimeError("boom"))
fb = TI.structure_only([dict(OLD13[0]), dict(OLD13[1]), dict(EXT13)], ctx)
TI.relation = saved_rel
assert fb[0]["excerpt"] is None and fb[1]["excerpt"] is None and fb[2] == EXT13 and TI.STATS["errors"] >= 1, "出错时内部卡一律不带原文"
assert (fb[1]["why_it_worked"], fb[1]["borrow_what"]) == ("某品牌的帖", "借某品牌的结构"), \
    f"出错兜底也切原句、遮名字 (评审 12-01: 只拿掉 excerpt 不算 fail closed): {fb[1]}"
saved_tf = TI.transform
TI.transform = lambda *a: (_ for _ in ()).throw(RuntimeError("boom2"))
fb2 = TI.structure_only([dict(OLD13[1])], ctx)
TI.transform = saved_tf
assert fb2[0]["excerpt"] is None and all(fb2[0][f] is None for f in TI.STRUCT_FIELDS + TI.NOTE_FIELDS), \
    f"兜底里切 / 遮也出错: 那几个字段整个拿掉: {fb2}"

# ⑤b 批注和这一摞里【每一张】别的客户的卡的原文比 (评审 12-01): 抄了另一张卡的摘要 —— 挂在本品牌的卡上、别的客户的另一张卡上、
#     外部卡上 —— 都整句丢 (馆员看得到这一摞每张卡的摘要)
core.X.shelf_for = lambda sb, brief, **kw: [dict(EXT13)]
core.call_anthropic = llm13("TN_00", "TB_00", "TC_00", "ext:E9", notes={
    "TN_00": ("像同品类那张：三个月后终于拿到了第一份正式工作", "借新牌网课的开头"),
    "TB_00": ("体检报告上的数字一项一项好起来了", "借结尾引导私信"),
    "TC_00": ("申诉帖的开头", "我在某品牌报了课，三个月后终于拿到"),
    "ext:E9": ("体检报告上的数字一项一项", "借开头的反问")})
t_use(TierSB())
x13 = {r["source_note_id"]: r for r in core.librarian_select(dict(NEW, draft_topic="抄另一张卡"))}
assert (x13["TN_00"]["why_relevant"], x13["TN_00"]["borrow_what"], x13["TN_00"]["excerpt"]) == \
    ("", "借新牌网课的开头", "excerpt of TN_00"), f"本品牌的卡的批注抄了同品类那张的摘要: 丢 (原文照带): {x13['TN_00']}"
assert (x13["TB_00"]["why_relevant"], x13["TB_00"]["borrow_what"]) == ("", "借结尾引导私信"), \
    f"别的客户的卡的批注抄了另一个客户那张的摘要: 丢 {x13['TB_00']}"
assert (x13["TC_00"]["why_relevant"], x13["TC_00"]["borrow_what"]) == ("申诉帖的开头", ""), \
    f"抄的是馆员看到的遮过名字的摘要 (「某品牌」那几个字对不上, 后面的对得上): 丢 {x13['TC_00']}"
assert (x13["ext:E9"]["why_relevant"], x13["ext:E9"]["borrow_what"], x13["ext:E9"]["excerpt"]) == \
    ("", "借开头的反问", EXT13["raw_excerpt"]), f"外部卡的批注抄了内部卡的摘要: 丢 (外部卡的摘录不动): {x13['ext:E9']}"
assert TI.STATS["notes_dropped"] == 4, TI.STATS["notes_dropped"]
core.X.shelf_for = lambda sb, brief, **kw: []
# 有映射的项目: 项目名里提到别的客户 (新牌对标乙牌), 那个客户的卡照样只借结构、名字照遮 (评审 12-01)
core.call_anthropic = llm13("TB_00")
t_use(TierSB())
vs = core.librarian_select(dict(NEW, project_name="新牌对标乙牌"))[0]
assert vs["rel"] == "same" and vs["excerpt"] is None and vs["why_it_worked"] == "某产品的真实经历引起共鸣：「…」", vs
# 补进来的外部卡 (_ensure_external) 也带四个键
saved_fx = (core.X.forceable, core.X.min_external_for)
core.X.forceable = lambda cards, path=None: [c for c in cards if c.get("external")]
core.X.min_external_for = lambda cards, path=None: 1
fx = core._ensure_external([core._enrich(TN[0], "r", "b", ctx)], [dict(EXT13)], ctx)
core.X.forceable, core.X.min_external_for = saved_fx
assert fx[-1]["forced"] is True and (fx[-1]["rel"], fx[-1]["provenance"], fx[-1]["structure_only"], fx[-1]["excerpt"]) == \
    ("same", TI.PROVENANCE["external"], False, EXT13["raw_excerpt"]), f"补进来的外部卡: {fx[-1]}"
# 算上下文出错: 品类当认不出, 词表退到书架上别的客户的品牌 (不是空的), 本品牌的不进
saved_fl = TI.full_lexicon
TI.full_lexicon = lambda *a: (_ for _ in ()).throw(RuntimeError("boom"))
t_use(TierSB())
ctx_err = TI.context(core.get_supabase(), NEW, SHELF13 + TN, project_text=core._project_text(NEW), path=CFG_PATH)
TI.full_lexicon = saved_fl
assert (ctx_err.category, ctx_err.src, TI.STATS["errors"]) == (None, "none", 1) and ctx_err.own == frozenset({"新牌"}) \
    and {e["t"] for e in ctx_err.lex} == {"乙牌", "丙牌", "丁牌"}, ctx_err[:9]
# 品类认不出: 卡头写「别的客户」、出处写「公司别的客户的帖」, 不说「别的品类」(说不清是不是同品类)
unk = dict(NEW, project_id="d-x", brand="无名", project_name="无名")
t_use(TierSB())
p_unk = core.librarian_select(unk, dry_run=True)["prompt"]
assert "[TC_00] 爆|别的客户|保健品" in p_unk and "|别的品类|" not in p_unk and "|同品类|" not in p_unk, p_unk[:400]
core.call_anthropic = llm13("TC_00")
r_unk = core.librarian_select(unk)[0]
assert (r_unk["rel"], r_unk["provenance"]) == ("other", "公司别的客户的帖·只借可迁移的手法"), r_unk
# 没策展的别的客户的卡: 卡头也写关系, 情绪杠杆 / 人群两格也遮名字
TU = tcard("TU_00", "丁牌", "美妆", 9.0, is_curated=False, emotional_lever="丁丁面霜带来的焦虑", target_audience=["丁牌老用户"])
core.fetch_candidates = lambda sb, **kw: [dict(c) for c in SHELF13 + TN + [TU]]
t_use(TierSB())
p_u = core.librarian_select(NEW, dry_run=True)["prompt"]
u0 = p_u.split("[TU_00]")[1].split("\n\n")[0]
assert u0.startswith(" 爆|别的品类|美妆") and "情绪杠杆: 某产品带来的焦虑 · 人群: 某品牌老用户" in u0 \
    and not [x for x in LEX_OTHERS if x in p_u], u0
core.fetch_candidates = lambda sb, **kw: [dict(c) for c in SHELF13 + TN]

# ⑥ clean_note: 带别的客户的品牌 / 产品 → 丢; 和原文逐字 ≥10 字 → 丢 (只给不是本品牌的卡传原文); 手法批注留; 老规则照旧
LX = ctx.lex
assert core.clean_note("借乙牌的结尾", lex=LX) == "" and core.clean_note("像丙牌营养粉那样对比", lex=LX) == ""
assert core.clean_note("借结尾引导私信", lex=LX, excerpt=EXCERPT_B0) == "借结尾引导私信"
assert core.clean_note("三个月后终于拿到了第一份", lex=LX, excerpt=EXCERPT_B0) == "" \
    and core.clean_note("三个月后终于拿到了第一份", lex=LX) == "三个月后终于拿到了第一份", "抄原文的整句丢 (不给原文就不比)"
assert core.clean_note("三个月后终于拿到了", excerpt=EXCERPT_B0) == "三个月后终于拿到了", "9 个字不算原句"
assert core.clean_note("借新牌网课的开头", lex=LX) == "借新牌网课的开头", "本品牌自己的词不丢"
assert core.clean_note("加v领取资料", lex=LX) == "" and core.clean_note("x" * 50) == "x" * core.NOTE_CAP, "老规则照旧"
assert core.clean_note("借乙牌的结尾") == "借乙牌的结尾", "不传词表 = 和以前一样"
assert TI.cut_quotes("说『这是一段够长的引号里的话』, 再说『短句』") == "说「…」, 再说『短句』", "『』也是引号"
RAW_WS = "三个月后\n\n终于拿到了第一份正式工作的录用通知"
assert TI.cut_verbatim("她说三个月后 终于拿到了第一份正式工作", RAW_WS) == "她说「…」" \
    and TI.shares_verbatim("三个月后 终于拿到了第一份", RAW_WS) and core.clean_note("三个月后 终于拿到了第一份", excerpt=RAW_WS) == "", \
    "原文按空白压成一个空格也比一遍 (摘要里的换行在 prompt 里是空格)"
assert not TI.shares_verbatim("一二三四五六七八九十", TI.hay("一二三四五", "六七八九十")) \
    and TI.shares_verbatim("一二三四五六七八九十", TI.hay("零一二三四五六七八九十", "x")), "并起来的几段原文之间不能连着对"
assert TI.cut_verbatim("前面一二三四五六七八九十后面", TI.hay("x", "一二三四五六七八九十")) == "前面「…」后面"

# ⑦ 后台读数: 读的是那两张表那几列; 10 分钟一次、失败 60 秒重读; 失败沿用上一次; 从没读成过 → map 跳过、词表退到书架 + 配置的品牌;
#    不往借阅里抛; 读卡住最多等 READ_WAIT_S、不占着锁; /health 只有布尔、整数和 None
t_use(TierSB())
TI.snapshot(core.get_supabase())
t_settle()
assert sorted(c[:3] for c in tier_calls) == [("autowriter", "tv_project_map", "tv_project_id, project_id"),
                                            ("truth_vault", "projects", "project_id, brand, product, category")] \
    and all(c[3] == TI.READ_ROWS for c in tier_calls), tier_calls
assert (TI.READ_TTL_S, TI.READ_RETRY_S) == (600, 60) and 0 < TI.READ_WAIT_S <= 5
TI.snapshot(core.get_supabase())
tclock[0] += TI.READ_TTL_S - 1
TI.snapshot(core.get_supabase())
t_settle()
assert len(tier_calls) == 2, "10 分钟内不重读"
TFAIL.add("projects")
tclock[0] += 2
s_fail = TI.snapshot(core.get_supabase())
t_settle()
s_fail = TI.snapshot(core.get_supabase())
assert len(tier_calls) == 4 and s_fail.projects is not None and len(s_fail.projects) == len(TV_ROWS) \
    and TI.STATS["read_ok"] is False and TI.STATS["read_errors"] == 1, "一张读失败: 沿用它上一次读成的, 另一张照常, 记数"
tclock[0] += TI.READ_RETRY_S - 1
TI.snapshot(core.get_supabase())
assert len(tier_calls) == 4, "失败之后 60 秒内不重读"
TFAIL.clear()
tclock[0] += 2
TI.snapshot(core.get_supabase())
t_settle()
assert len(tier_calls) == 6 and TI.STATS["read_ok"] is True, "失败之后 60 秒重读"
TFAIL.update({"projects", "tv_project_map"})
t_use(TierSB())
ctx_blind = TI.context(core.get_supabase(), NEW, SHELF13 + TN, project_text=core._project_text(NEW), path=CFG_PATH)
t_settle()
blind_terms = {e["t"] for e in ctx_blind.lex}
assert ctx_blind.src == "own" and "丙牌" in blind_terms and "庚牌" in blind_terms and "己牌" in blind_terms \
    and "丙牌营养粉" not in blind_terms, "从没读成过: map 跳过 (落到 own); 词表只有书架和配置里的品牌 (产品名遮不了)"
TFAIL.clear()
t_use(object())                                              # 连 .schema 都没有的库
core.call_anthropic = llm13("TN_00", "TB_00")
safe = core.librarian_select(NEW)
t_settle()
assert [s["source_note_id"] for s in safe] == ["TN_00", "TB_00"] and safe[1]["excerpt"] is None \
    and TI.STATS["read_errors"] == 2, "读数崩了不往借阅里抛; 只借结构照做"
TI.READ_WAIT_S = 0.2
go13 = threading.Event()
TSTALL["projects"] = go13
t_use(TierSB())
t0 = time.monotonic()
s_late = TI.snapshot(core.get_supabase())
assert time.monotonic() - t0 < 5 and s_late == TI.Snap(None, None), "读卡住: 最多等 READ_WAIT_S, 用手上那份"
assert TI._LOCK.acquire(timeout=1), "读还卡着的时候锁不该被占着"
TI._LOCK.release()
TI.snapshot(core.get_supabase())
assert TI.STATS["read_errors"] == 1 and len([c for c in tier_calls if c[1] == "projects"]) == 1, \
    "同一次读只记一笔、不另起一次读"
go13.set()
t_settle()
TSTALL.clear()
assert TI.snapshot(core.get_supabase()).projects is not None, "卡住的那次读完自己写回"
TI.READ_WAIT_S = saved_t[1]
assert TI.tiers_health()["lexicon_terms"] is None, "这个进程还没算过词表: 不报数"
TI.context(core.get_supabase(), NEW, SHELF13, project_text=core._project_text(NEW), path=CFG_PATH)
h = TI.tiers_health()
flat = [v for v in h.values() if not isinstance(v, dict)] + [x for v in h.values() if isinstance(v, dict) for x in v.values()]
assert all(v is None or isinstance(v, (bool, int)) for v in flat), f"/health 里只有布尔、整数和 None: {h}"
assert (h["tv_projects"], h["mapped_projects"]) == (len(TV_ROWS), 4) and isinstance(h["lexicon_digest"], int) \
    and h["lexicon_terms"] > 0 and not [x for x in LEX_OTHERS if x in json.dumps(h, ensure_ascii=False)], h
core.X.load_config = lambda path=CFG_PATH: real_load(CFG_PATH)
assert (TI.tiers_health()["alias_mismatch"], TI.tiers_health()["alias_bad"]) == (0, 0), "对齐表和数据推出来的一致"
CFG_PATH.write_text(json.dumps(dict(FAKE_CFG, internal_category={"外教": "母婴", "外补": "其他", "外药": "OTC"}),
                               ensure_ascii=False), encoding="utf-8")
core.X._cache.pop(str(CFG_PATH), None)
assert (TI.tiers_health()["alias_mismatch"], TI.tiers_health()["alias_bad"]) == (2, 2), \
    "对齐表写的 (母婴 / 其他) 和数据推出来的 (新牌 → 教育 / 丙牌 → 保健品) 不一致各记一行; 不在词表里的 (OTC)、「其他」各记一行"
CFG_PATH.write_text(json.dumps(FAKE_CFG, ensure_ascii=False), encoding="utf-8")
core.X._cache.pop(str(CFG_PATH), None)
fake_real = types.SimpleNamespace(calls=[])


class _RealQ:
    def schema(self, n):
        fake_real.calls.append(("schema", n))
        return self

    def table(self, n):
        fake_real.calls.append(("table", n))
        return self

    def select(self, c):
        fake_real.calls.append(("select", c))
        return self

    def limit(self, n):
        fake_real.calls.append(("limit", n))
        return self

    def execute(self):
        return types.SimpleNamespace(data=[{"project_id": "a"}, "不是一行"])


assert REAL_READ_TIERS(_RealQ(), "truth_vault", "projects", "project_id") == [{"project_id": "a"}] \
    and ("limit", TI.READ_ROWS) in fake_real.calls, "真读法: 一页读完, 只留像行的"

# ⑧ 夜跑那盏灯 (check_librarian_traffic.py) 的品类分层那一段: 只印不判; 项目只印 6 位哈希; 两种 ::warning; 退出码不变
assert T.TIERS_SUFFIX.pattern == TI.SUFFIX_RE.pattern, "夜跑解后缀的式子要和馆员写的一样"
PID = "d-0123456789-abcdef"
CROWS = [
    {"consumer": "deskcore", "created_at": "2026-12-10T00:00:00", "project_id": PID, "library_version": "x:ct1.map.12.abcdef",
     "selected": [{"source_note_id": "a", "rel": "own"}, {"source_note_id": "b", "rel": "other"},
                  {"source_note_id": "ext:c", "external": True, "rel": "same"}]},
    {"consumer": "deskcore", "created_at": "2026-12-10T00:00:00", "project_id": PID, "library_version": "x:ct1.map.12.abcdef",
     "selected": [{"source_note_id": "b", "rel": "other"}]},
    {"consumer": "autowriter", "created_at": "2026-12-10T00:00:00", "project_id": PID, "library_version": "x:ct1.map.11.abcdef",
     "selected": [{"source_note_id": "d", "rel": "other"}, "不是卡"]},
    {"consumer": "deskcore", "created_at": "2026-12-10T00:00:00", "project_id": "d-2", "library_version": "x:ct1.own.0.123456",
     "selected": [{"source_note_id": "e", "rel": "same"}, {"source_note_id": "f"}]},
    {"consumer": "deskcore", "created_at": "2026-12-10T00:00:00", "project_id": "d-3", "library_version": "x:ext1m1",
     "selected": [{"source_note_id": "g", "rel": "other", "excerpt": "部署前的行"}]},          # 没有后缀: 不算
    {"consumer": "sanshengliubu", "created_at": "2026-12-10T00:00:00", "project_id": "d-4",
     "library_version": "x:ct1.map.12.abcdef", "selected": [{"source_note_id": "h", "rel": "same"}]},   # 不是写作台
    {"consumer": "deskcore", "created_at": "2026-12-10T00:00:00", "project_id": PID,
     "library_version": "x:ct1.map.12.abcdef", "last_hit_at": None,
     "selected": [{"source_note_id": "w", "rel": "other"}]},   # D-232 预热行: 没真命中, 不算借阅
]


def tiers_report(rows, gha=True, fail=False):
    sbr = PaidSB(cache=rows, fail=["flywheel_librarian_cache"] if fail else [])
    buf, old = io.StringIO(), os.environ.pop("GITHUB_ACTIONS", None)
    if gha:
        os.environ["GITHUB_ACTIONS"] = "true"
    try:
        with contextlib.redirect_stdout(buf):
            g = T.gather_tiers(sbr, "2026-12-05T00:00:00")
            n = T.report_tiers(g)
    finally:
        os.environ.pop("GITHUB_ACTIONS", None)
        if old is not None:
            os.environ["GITHUB_ACTIONS"] = old
    return g, n, buf.getvalue()


saved_run = PaidSB._run


def _run_with_cols(self, q):
    if q["table"] == "flywheel_librarian_cache" and q["table"] not in self.fail:
        assert q["cols"] in ("project_id, library_version, selected",
                             "project_id, library_version, selected, last_hit_at"), q
        assert q["in"][0] == "consumer", q
        return types.SimpleNamespace(data=[{
            **{k: r.get(k) for k in ("project_id", "library_version", "selected")},
            "last_hit_at": r.get("last_hit_at", "2026-12-10T00:00:00"),
        } for r in self.cache if r["created_at"] >= q["gte"][1] and r["consumer"] in q["in"][1]])
    return saved_run(self, q)


PaidSB._run = _run_with_cols
g, n, text = tiers_report(CROWS)
h6 = __import__("hashlib").sha256(PID.encode()).hexdigest()[:6]
assert (g["rows"], g["ct_rows"], g["rel"], g["ext"], g["norel"], g["leaks"]) == \
    (5, 4, {"own": 1, "same": 1, "other": 3}, 1, 1, 0), g
assert g["projects"][h6]["borrows"] == 3 and g["projects"][h6]["srcq"] == {"map/12", "map/11"}, g["projects"]
assert PID not in text and h6 in text and "同品类占 20%" in text and n == 1 and text.count("::warning") == 1 \
    and "底子期" in text, f"底子期、认出了品类、借 3 次一张同品类都没有: 打一条 ::warning; 项目只印 6 位哈希: {text}"
leak_rows = CROWS[:1] + [dict(CROWS[3], selected=[{"source_note_id": "x", "rel": "same", "excerpt": "别人的原文"}])]
g, n, text = tiers_report(leak_rows)
assert g["leaks"] == 1 and "::warning" in text and "带着原文" in text and n == 1, "带后缀的缓存行里别的客户的卡带着原文: 打 ::warning"
g, n, text = tiers_report(CROWS, gha=False)
assert "::warning" not in text and n == 1, "不在 GHA 里不打 ::warning (只印 ⚠)"
g, n, text = tiers_report(CROWS, fail=True)
assert g["error"] == "RuntimeError" and n == 0 and "没有数" in text, "缓存读不到: 说没有数, 不抛"
g, n, text = tiers_report([])
assert g["ct_rows"] == 0 and "无从比" in text and n == 0, "没有借卡: 不除零"
g = T.gather_tiers(object(), "2026-12-05T00:00:00")
assert g["error"] == "AttributeError", "库对象不对: 不抛"
PaidSB._run = saved_run
import unittest.mock as _m  # noqa: E402
fake_common = types.SimpleNamespace(get_supabase_client=lambda: object())
with _m.patch.dict(sys.modules, {"_common": fake_common}), \
        _m.patch.object(T, "gather", lambda sb, s, s7: {"aw_batches": 0, "aw_versions": 0, "lib_hits": 0, "lib_new_briefs": 0,
                                                         "lib_by_consumer": {}, "aw_batches_7d": 0, "lib_hits_7d": 0}), \
        _m.patch.object(T, "gather_tiers", lambda sb, s7: (_ for _ in ()).throw(RuntimeError("boom"))), \
        _m.patch.object(sys, "argv", ["x"]):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = T.main()
# 哨兵行拆开写: 整行写在这里, check_system_map G3 会把本文件当成一盏夜跑灯
assert rc == 0 and ("LIBRARIAN_TRAFFIC_CHECK_DONE" + " rc=0") in buf.getvalue() and "品类分层那一段没跑完" in buf.getvalue(), \
    "品类分层那一段崩了: 退出码和哨兵行不受影响"

t_settle()
core.X.load_config = real_load
TI._clock, TI.READ_WAIT_S, core.RETURN_GATE_DEFAULT, core.X.shelf_for = saved_t
TI.TIERS_DEFAULT = SHIPPED_TIERS_DEFAULT
if saved_env_t is not None:
    os.environ[TI.TIERS_ENV] = saved_env_t
t_use(object())
for f in TMP.iterdir():
    f.unlink()
TMP.rmdir()
logging.getLogger("flywheel_librarian").disabled = False
print("✓ D-191: 认品类 map > (情境卡, 预留) > own > ext > word, 每步恰好一个才算; 新品牌同品类补到 q = 12 - 本品牌卡数, rank 前 8 "
      "照旧、剩下的从别的品类补; q = 0 / 认不出 / 关着和老预筛一个字节都不差; 版本串 :ct1.src.q.sha6 (关着不带, 词表不进); "
      "prompt 写关系不写品牌、别的客户的名字一个都不出现; 回包不是本品牌的内部卡不带原文、切原句、遮名字, 批注带名字 / 抄原文的丢; "
      "回包按书架现算 (部署前 / 回滚命中的缓存行本品牌照带原文); 批注和这一摞里每张别的客户的卡比; 有映射的项目按映射认本品牌; "
      "「其他」不算品类; 外部卡不动; 先遮再加投流那一句; 词表不冻结; "
      "后台读数 10 分钟一次、失败沿用 / 60 秒重读、卡住不堵借阅、不占锁; /health 只有数; 夜跑那一段只印、6 位哈希")

# ══ §14 · 预热 (D-232 / D-233; D-235 补测): 进不了缓存就不付钱、不抹真实借阅时间戳、计数分得清、和写作台的键对得上 ══════
# 夹具全是假项目 (p-a / p-b …)、假品牌。每样东西测完都换回去。


class CacheSB:
    """只认 truth_vault.flywheel_librarian_cache 的 select / update / upsert; upsert 学 PostgREST 的 merge-duplicates:
    冲突时只改载荷里出现的列 (supabase-py 的 upsert 默认就是它)。"""

    def __init__(self, rows=()):
        self.rows = {r["cache_key"]: dict(r) for r in rows}
        self.updates: list = []
        self.upserts: list = []

    def schema(self, name):
        assert name == "truth_vault", name
        return self

    def table(self, name):
        assert name == "flywheel_librarian_cache", name
        return CacheQ(self)


class CacheQ:
    def __init__(self, sb):
        self.sb, self.op, self.payload, self.key = sb, None, None, None

    def select(self, cols):
        assert cols == "selected", cols
        self.op = "select"
        return self

    def update(self, payload):
        self.op, self.payload = "update", dict(payload)
        return self

    def upsert(self, row, on_conflict=None):
        assert on_conflict == "cache_key", on_conflict
        self.op, self.payload = "upsert", dict(row)
        return self

    def eq(self, col, val):
        assert col == "cache_key", col
        self.key = val
        return self

    def limit(self, n):
        return self

    def execute(self):
        rows = self.sb.rows
        if self.op == "select":
            r = rows.get(self.key)
            return types.SimpleNamespace(data=[{"selected": r.get("selected")}] if r else [])
        if self.op == "update":
            self.sb.updates.append((self.key, self.payload))
            if self.key in rows:
                rows[self.key].update(self.payload)
            return types.SimpleNamespace(data=[])
        self.sb.upserts.append(self.payload)
        rows.setdefault(self.payload["cache_key"], {}).update(self.payload)
        return types.SimpleNamespace(data=[])


saved_w = (core.get_cache, core.put_cache, core._with_hits, core._select_via_llm, core.active_mapped_projects,
           core.librarian_select, core._cached_or_select, core._land, core._WARM_PAGE)
core.get_cache, core.put_cache = REAL_GET_CACHE, REAL_PUT_CACHE
HIT_AT = "2026-12-10T03:00:00+00:00"   # 写手真借过的时刻 (prune --delivery-only 清了 selected、行留着, D-126)

# ── ① get_cache: 预热命中不刷 last_hit_at, 真借阅照刷 ──
sb = CacheSB([{"cache_key": "k-hit", "selected": [{"source_note_id": "B_00"}], "last_hit_at": HIT_AT}])
assert core.get_cache(sb, "k-hit", touch=False) == [{"source_note_id": "B_00"}] and sb.updates == [], \
    "预热命中 (touch=False) 一次 update 都不发"
assert core.get_cache(sb, "k-hit") and len(sb.updates) == 1 and set(sb.updates[0][1]) == {"last_hit_at"}, \
    "真借阅命中照刷 last_hit_at (只这一列)"

# ── ② put_cache: 预热写行不带 last_hit_at / select_ms, 同一个键上真实借阅的时间戳留着 ──
sb = CacheSB([{"cache_key": "k-pruned", "selected": None, "last_hit_at": HIT_AT, "select_ms": 14000}])
core.put_cache(sb, "k-pruned", BRIEF, "v1", [{"source_note_id": "B_00"}], select_ms=None, touch=False)
assert "last_hit_at" not in sb.upserts[0] and "select_ms" not in sb.upserts[0], \
    f"预热载荷不许带 last_hit_at (显式 NULL 会抹掉真借阅的戳) 和 select_ms: {sorted(sb.upserts[0])}"
assert sb.rows["k-pruned"]["last_hit_at"] == HIT_AT and sb.rows["k-pruned"]["select_ms"] == 14000 \
    and sb.rows["k-pruned"]["selected"] == [{"source_note_id": "B_00"}], "upsert 之后 selected 换了, 真借阅的戳和冷选耗时留着"
core.put_cache(sb, "k-new", BRIEF, "v1", [], select_ms=None, touch=False)
assert sb.rows["k-new"].get("last_hit_at") is None, "预热写的新行 last_hit_at 是空的 (表上没有默认值), 流量灯不算它"
core.put_cache(sb, "k-cold", BRIEF, "v1", [], select_ms=1234)
assert sb.upserts[-1].get("select_ms") == 1234 and sb.upserts[-1].get("last_hit_at"), "真借阅冷选照写 last_hit_at 和 select_ms"

# ── ③ _cached_or_select: 预热时新卡没答完 → 不调模型、不写缓存; 真借阅一字不改 ──
W_CARDS = [card("B_00", "BetaBrand", "酒类", 1.2), card("A_00", "AlphaBrand", "保健品", 1.9)]
W_DELIVERY = {"extractors": {"q1": "llm", "q2": "code:v2"}}
llm_calls: list = []


def w_llm(brief, cards, model, delivery=None, tiers=None, *, shape=None):
    llm_calls.append(brief.get("project_id"))
    return [dict(cards[0], why_relevant="w", borrow_what="b")]


def w_hits(ok):
    return lambda sb, cards, delivery: (cards, ok)


def w_select(sb, *, warm, hits_ok, delivery=W_DELIVERY, key="k1"):
    core._with_hits = w_hits(hits_ok)
    st: dict = {}
    out = core._cached_or_select(sb, BRIEF, key, "v1", W_CARDS, list(W_CARDS), delivery, "m", True, st, None, warm=warm)
    return out, st


core._select_via_llm = w_llm
sb = CacheSB()
out, st = w_select(sb, warm=True, hits_ok=False)
assert out == [] and st["status"] == core.STATUS_WARM_SKIPPED == "skipped_unanswered" and llm_calls == [] \
    and sb.upserts == [], f"预热 + 新卡没答完: 不调模型、不写缓存、status=skipped_unanswered: {st} llm={llm_calls}"
out, st = w_select(sb, warm=False, hits_ok=False)
assert len(out) == 1 and st["status"] == "ok" and len(llm_calls) == 1 and sb.upserts == [], \
    "真借阅 + 新卡没答完: 和以前一样照选、照回, 只是不写缓存"
out, st = w_select(sb, warm=True, hits_ok=True, delivery=None)
assert len(out) == 1 and st["status"] == "ok" and len(llm_calls) == 2 and len(sb.upserts) == 1, "没有规律 (delivery 空) 的预热照选"
assert "last_hit_at" not in sb.upserts[0] and "select_ms" not in sb.upserts[0], \
    f"预热冷选写缓存不带 last_hit_at / select_ms: {sorted(sb.upserts[0])}"
sb = CacheSB([{"cache_key": "k1", "selected": None, "last_hit_at": HIT_AT}])
out, st = w_select(sb, warm=True, hits_ok=True)
assert len(llm_calls) == 3 and sb.rows["k1"]["last_hit_at"] == HIT_AT and sb.rows["k1"]["selected"] == out, \
    "prune 清过 selected 的行: 预热重选写回, 真借阅的戳留着 (D-126 那次事故不重演)"
out, st = w_select(sb, warm=True, hits_ok=False)
assert len(llm_calls) == 3 and st == {"status": "ok", "cache": "hit"} and sb.updates == [], \
    f"预热命中已有缓存: 不调模型、不刷 last_hit_at, 标 cache=hit (新卡答没答完不用看): {st}"
out, st = w_select(sb, warm=False, hits_ok=True)
assert len(llm_calls) == 3 and st.get("cache") == "hit" and len(sb.updates) == 1, "真借阅命中照刷 last_hit_at"

# ── ③b librarian_select: 预热跳过的那次不给并到它上的请求 (它们自己选), 别的照给 ──
landed: list = []
core._land = lambda key, flight, outcome: (landed.append(outcome), saved_w[7](key, flight, outcome))
core.get_supabase = lambda *a, **k: object()
core.latest_gate2_run = lambda sb: None
core.fetch_candidates = lambda sb, **kw: list(W_CARDS)
seen_warm: list = []


def w_stub(status, sel):
    def f(sb, brief, key, lib_v, cards, shown, delivery, model, use_cache, st, tiers=None, *, warm=False):
        seen_warm.append(warm)
        st["status"] = status
        return sel
    return f


core._cached_or_select = w_stub(core.STATUS_WARM_SKIPPED, [])
st = {}
assert core.librarian_select(BRIEF, warm=True, _status_out=st) == [] and st["status"] == "skipped_unanswered"
assert landed == [None] and seen_warm == [True], f"预热跳过的那次落地时当没有结果 (并上来的请求自己选): {landed}"
core._cached_or_select = w_stub("ok", [dict(W_CARDS[0], why_relevant="w", borrow_what="b")])
assert len(core.librarian_select(BRIEF, warm=True)) == 1 and landed[1] is not None and landed[1][1] == "ok", \
    "选到了的预热照常给并上来的请求"
core._cached_or_select, core._land = saved_w[6], saved_w[7]

# ── ④ warm_active_projects: ok / no_match / skipped / cached 不算失败, degraded / 抛了算失败; 只回数和固定状态词 ──
W_PROJECTS = [{"id": f"p-{c}", "name": f"假项目{c}", "brand": "BetaBrand"} for c in "abcdef"]
W_PLAN = {"p-a": ("ok", None), "p-b": ("no_match", None), "p-c": ("degraded", None), "p-d": (None, "boom"),
          "p-e": ("skipped_unanswered", None), "p-f": ("ok", "hit")}


def w_fn(brief, *, model=None, _status_out=None):
    status, extra = W_PLAN[brief["project_id"]]
    if status is None:
        raise RuntimeError(extra)
    _status_out["status"] = status
    if extra == "hit":
        _status_out["cache"] = "hit"
    return []


logging.getLogger("flywheel_librarian").disabled = True   # 「项目 p-d 预热失败」那几行 warning 不刷屏
core.active_mapped_projects = lambda sb, days=30: list(W_PROJECTS)
res = core.warm_active_projects(object(), select_fn=w_fn)
assert {k: res[k] for k in ("active_projects", "attempted", "succeeded", "skipped", "cached", "failed", "error")} == \
    {"active_projects": 6, "attempted": 6, "succeeded": 4, "skipped": 1, "cached": 1, "failed": 2, "error": None}, res
assert res["statuses"] == {"ok": 2, "no_match": 1, "degraded": 1, "error": 1, "skipped_unanswered": 1}, res["statuses"]
blob = json.dumps(res, ensure_ascii=False)
assert not any(s in blob for s in ("p-a", "假项目", "BetaBrand", "boom")), f"回包不带项目 id / 名字 / 品牌 / 异常原文: {blob}"
W_PLAN.update({"p-c": ("ok", None), "p-d": ("skipped_unanswered", None)})
res = core.warm_active_projects(object(), select_fn=w_fn)
assert res["failed"] == 0 and res["succeeded"] == res["attempted"] == res["active_projects"] == 6 and res["skipped"] == 2, \
    f"新卡没答完的项目不让夜跑老判据 (succeeded == attempted) 误报: {res}"
core.active_mapped_projects = lambda sb, days=30: (_ for _ in ()).throw(RuntimeError("db"))
res = core.warm_active_projects(object(), select_fn=w_fn)
assert res["error"] == "RuntimeError" and res["attempted"] == 0, "读活跃项目失败: 记异常类型名, 不抛"
spy: list = []
core.librarian_select = lambda brief, **kw: (spy.append(kw), kw["_status_out"].update(status="ok"), [])[-1]
core.active_mapped_projects = lambda sb, days=30: W_PROJECTS[:1]
core.warm_active_projects(object())
assert spy and spy[0].get("warm") is True, f"真跑的预热要带 warm=True (不刷 last_hit_at、进不了缓存不付钱): {spy}"
core.librarian_select, core.active_mapped_projects = saved_w[5], saved_w[4]
logging.getLogger("flywheel_librarian").disabled = False

# ── ⑤ 预热的 brief 和写作台真实借卡的一字不差 (缓存键对不上 = 每晚白付钱) ──
# 写作台 (autowriter) librarian_client.build_brief(project) 空 delta, 再经 deskcore/core.py 的 _borrow_request 改
# consumer="deskcore"、规律臂 explore=False。TV 的 CI 没有写作台的检出, 不能 import, 只能抄一份字段表: 写作台那两个函数
# 改了字段 (或 W-62 之后情境卡那一行改了已映射项目的 system_prompt, 见 OPEN-ITEMS 2027-02-08 那一行), 这里和 build_warm_brief 一起改。


def aw_desk_brief(project):
    brief = {"consumer": "autowriter", "project_id": project.get("id"),
             "brand": project.get("brand"), "project_name": project.get("name"),
             "system_prompt": project.get("system_prompt"), "system_prompt_tone": project.get("system_prompt_tone"),
             "system_prompt_exec": project.get("system_prompt_exec"), "tactics": project.get("tactics"),
             "calibration_notes": project.get("calibration_notes"),
             "tactic": "", "key_messages": "", "target_audience": "", "tone": "", "extra_instructions": ""}
    brief["consumer"] = "deskcore"
    brief["explore"] = False
    return brief


W_PROJ = {"id": "p-a", "name": "假项目a", "brand": "BetaBrand", "system_prompt": "写微醺场景", "system_prompt_tone": "口语",
          "system_prompt_exec": None, "tactics": ["场景痛点"], "calibration_notes": "别写价格", "extra_col": "不进 brief"}
wb, ab = core.build_warm_brief(W_PROJ), aw_desk_brief(W_PROJ)
assert wb == ab, f"预热 brief 和写作台的不一样: 多 {sorted(set(wb) - set(ab))} 少 {sorted(set(ab) - set(wb))}"
assert core.brief_digest(wb) == core.brief_digest(ab) and core.cache_key(wb, "v1") == core.cache_key(ab, "v1")
assert core.cache_key(dict(ab, tactic="下班微醺"), "v1") != core.cache_key(wb, "v1"), "带了 delta 的借卡本来就不该命中空 delta 的那行"

# ── ⑥ active_mapped_projects: 只要近 N 天有真实成稿批 (排除 ingest) 的已映射项目; 每张表都翻完 ──
# D-237: 假库按生产表的真实列认 order —— 按表里没有的列排, PostgREST 回 400 (12-18 前每晚的预热就死在这:
# tv_project_map 没有 id 列, 主键是 (tv_project_id, project_id))。翻页还要按主键排 (排不死, 页与页之间会串行)。
# 列表照生产 information_schema 抄 (12-18 只读); batches / projects 只抄到这里碰得到的列。
WARM_COLS = {("autowriter", "tv_project_map"): {"tv_project_id", "project_id", "ingest_target", "note", "created_at"},
             ("autowriter", "batches"): {"id", "project_id", "created_at", "params"},
             ("autowriter", "projects"): {"id", "name", "brand", "system_prompt", "system_prompt_tone",
                                          "system_prompt_exec", "tactics", "calibration_notes"}}
WARM_PK = {("autowriter", "tv_project_map"): ("tv_project_id", "project_id"),
           ("autowriter", "batches"): ("id",), ("autowriter", "projects"): ("id",)}


class PostgrestBadRequest(Exception):
    """假库里模拟 PostgREST 的 400 (按不存在的列排)。"""


class WarmSB:
    def __init__(self, tables):
        self.tables, self.reads = tables, []

    def schema(self, name):
        self._schema = name
        return self

    def table(self, name):
        return WarmQ(self, self._schema, name)


class WarmQ:
    def __init__(self, sb, schema, table):
        self.sb, self.where, self.rng, self.only = sb, (schema, table), None, None
        self.since, self.orders = None, []

    def select(self, cols):
        return self

    def gte(self, col, val):
        self.since = (col, val)
        return self

    def in_(self, col, vals):
        self.only = (col, set(vals))
        return self

    def order(self, col):
        if col not in WARM_COLS[self.where]:
            raise PostgrestBadRequest(f"{self.where} 没有 {col} 列")
        self.orders.append(col)
        return self

    def range(self, a, b):
        self.rng = (a, b)
        return self

    def execute(self):
        rows = list(self.sb.tables[self.where])
        if self.rng:
            assert set(WARM_PK[self.where]) <= set(self.orders), \
                f"{self.where} 翻页要按主键 {WARM_PK[self.where]} 排 (现在按 {self.orders}), 不然页与页之间会串行"
        for col in reversed(self.orders):
            rows.sort(key=lambda r, c=col: (r.get(c) is None, str(r.get(c) or "")))
        if self.since:
            rows = [r for r in rows if r[self.since[0]] >= self.since[1]]
        if self.only:
            rows = [r for r in rows if r[self.only[0]] in self.only[1]]
        if self.rng:
            rows = rows[self.rng[0]:self.rng[1] + 1]
        self.sb.reads.append(self.where)
        return types.SimpleNamespace(data=[dict(r) for r in rows])


NEW, OLD = "2026-12-10T00:00:00+00:00", "2026-10-01T00:00:00+00:00"
wsb = WarmSB({
    ("autowriter", "tv_project_map"): [{"project_id": p, "tv_project_id": tv} for p, tv in
                                        [("p-e", "T5"), ("p-b", "T2"), ("p-a", "T1"), ("p-d", None), ("p-c", "T3")]],
    ("autowriter", "batches"): [{"id": i, "project_id": p, "created_at": at, "params": params} for i, (p, at, params) in enumerate([
        ("p-a", NEW, {"source": "desk"}), ("p-b", NEW, '{"source": "ingest"}'), ("p-c", OLD, None),
        ("p-d", NEW, None), ("p-x", NEW, None), ("p-e", NEW, "不是 JSON"), ("p-b", NEW, {"source": "ingest"})])],
    ("autowriter", "projects"): [{"id": p, "name": f"假项目{p}"} for p in ("p-a", "p-b", "p-c", "p-d", "p-e", "p-x")],
})
core._WARM_PAGE = 2
from datetime import datetime as _dt, timezone as _tz  # noqa: E402
got = core.active_mapped_projects(wsb, days=30, now=_dt(2026, 12, 17, tzinfo=_tz.utc))
assert [r["id"] for r in got] == ["p-a", "p-e"], \
    f"只留近 30 天有非 ingest 成稿批的已映射项目 (ingest 不管是 dict 还是 JSON 串都排; 没映射 / 映射缺 TV 项目 / 批太老的不要): {got}"
assert wsb.reads.count(("autowriter", "tv_project_map")) == 3 and wsb.reads.count(("autowriter", "batches")) == 4, \
    f"每页 {core._WARM_PAGE} 行时两张表都要翻到最后一页 (p-e 的映射和批都在第 3 页; 末页满了再读一页空的): {wsb.reads}"
assert not any("id" in r for r in wsb.tables[("autowriter", "tv_project_map")]), "假库的映射表不能有 id 列 (生产没有)"

# ⑦ D-237: 整条预热从读库到计数接起来跑一遍 (只打桩选卡, active_mapped_projects 用真的) —— 12-18 前这一步一直是
# 打桩的, 所以「读映射表就 400、每晚 active_projects=0」没被抓到。
wsb.reads.clear()
w_seen: list = []


def w_fn2(brief, *, model=None, _status_out=None):
    w_seen.append(brief["project_id"])
    _status_out["status"] = core.STATUS_OK
    return [{"note_id": "n1"}]


saved_ap = core.active_mapped_projects
core.active_mapped_projects = lambda sb, days=30: saved_ap(sb, days=days, now=_dt(2026, 12, 17, tzinfo=_tz.utc))
res = core.warm_active_projects(wsb, select_fn=w_fn2)
assert res["error"] is None and res["active_projects"] == 2 and res["attempted"] == 2 and res["succeeded"] == 2, \
    f"假库上整条预热要真读到两个活跃项目, 不能读库报错就回 0: {res}"
assert w_seen == ["p-a", "p-e"], w_seen
saved_order = core._WARM_ORDER
core._WARM_ORDER = {}  # 还原成 12-18 前的写法: 一律 order("id")
try:
    core.active_mapped_projects(wsb)
    raise AssertionError("映射表按 id 排应当被假库当 400 打回")
except PostgrestBadRequest:
    pass
logging.getLogger("flywheel_librarian").disabled = True
res = core.warm_active_projects(wsb, select_fn=w_fn2)
logging.getLogger("flywheel_librarian").disabled = False
assert res["error"] == "PostgrestBadRequest" and res["active_projects"] == 0, res
core._WARM_ORDER, core.active_mapped_projects = saved_order, saved_ap

(core.get_cache, core.put_cache, core._with_hits, core._select_via_llm, core.active_mapped_projects,
 core.librarian_select, core._cached_or_select, core._land, core._WARM_PAGE) = saved_w
print("✓ D-232 / D-233 预热 (D-235 补测): 新卡没答完不调模型、不写缓存 (status=skipped_unanswered, 真借阅照旧); 写缓存不带 "
      "last_hit_at / select_ms, 同一个键上真借阅的戳留着; 命中不刷戳、标 cache=hit; 跳过的那次不给并上来的请求; 计数 skipped / "
      "cached 不算失败、老判据不误报、只回数和固定状态词; 预热 brief 和写作台空 delta 借卡一字不差; 活跃项目排 ingest、翻完每一页; "
      "D-237 按每张表真有的主键排 (映射表没有 id 列), 整条预热在假库上读得到活跃项目")
print("\ncheck_librarian_shortlist: all checks passed")
