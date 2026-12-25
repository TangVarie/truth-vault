#!/usr/bin/env python3
"""背景卡「分拣 + 审稿」换模型前的小试 (D-291)。资料、品牌、卡片全是编的。

用 sanshengliubu 线上那套提示词和客户端 (先把它 checkout 到 SSLL_DIR), 每个候选跑几次:
  taizi   分拣: JSON 出不出得来、引文核得上几条、客户的禁区摘全没有、内部排期有没有混进事实;
  menxia  审稿: 卡里埋了 7 处错, 抓到几处。
日志只有模型名、耗时、token 数、失败类别和模型对这份编造资料说的话; 不打地址、钥匙、报错原文。

用法: SSLL_DIR=… python scripts/trial_card_models.py "模型 模型" 分拣几次 审稿几次
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.environ["SSLL_DIR"])
from context_card import checks                                       # noqa: E402
from context_card.llm import LLMError, VendorLLM                      # noqa: E402
from context_card.stages import (                                     # noqa: E402
    JobInput, _menxia_user, _taizi_user, extract_json, parse_menxia, prompt, stage0)

BUDGET_USD = float(os.environ.get("TRIAL_BUDGET_USD", "1.2"))
# 主站价目表 (probe_relay_models.py 12-25 列的), 只用来管这一趟别花过头
PRICE = {"claude-sonnet-5-6": (2.4, 12), "claude-opus-5-6": (4.8, 24), "claude-haiku-5-5": (0.12, 0.6),
         "gemini-4-hydrogen": (1.35, 6.75), "gemini-4-neon": (2.7, 13.5), "gemini-4-carbon": (3.6, 18),
         "grok-4.7": (0.6, 1.8), "qwen4-max": (2, 6), "glm-5.4": (1.6, 5.6), "glm-5.3": (1.6, 5.6),
         "gpt-6.2-astra": (2.4, 12), "gpt-6.2-sol": (0.6, 3), "mimo-v2.6-flash": (0.5, 1)}

S1 = """云杉岛益生菌固体饮料 产品资料(2027 春季版, 编造的测试资料)

一、产品基本信息
品名:云杉岛益生菌固体饮料。规格 2g×20 条/盒,独立条装。每条添加 5 种菌株,出厂活菌数 300 亿 CFU/条。
配料:低聚果糖、菊粉、益生菌粉、冻干草莓粉。不添加蔗糖,草莓口味。
本品为普通食品,不是保健食品,也不是药品,没有蓝帽子标识。
食用方法:每日 1 条,用不超过 40℃ 的温水冲开,或直接入口。开封后请尽快食用。
储存:阴凉干燥处存放,不需要冷藏。保质期 18 个月。
价格:日常价 129 元/盒,春季活动价 99 元/盒,活动到 4 月 30 日。
渠道:品牌旗舰店、华东部分连锁便利店有售。
不适宜人群:婴幼儿不建议食用;正在服用抗生素的人请间隔 2 小时以上。

二、研发背景
菌株由品牌自有实验室筛选,委托第三方机构做过活菌数检测,报告可以提供。
部分试吃用户反馈饭后没那么胀了,这是主观感受,没有做过人体试验。
益生元有助于肠道有益菌的生长,这一句可以说。
"""
S2 = """传播策略与注意事项(内部)

一、这次想怎么打
主打「出差和旅行路上」这个场景:条装能塞进随身包,不用冰箱,酒店里温水一冲就行。
目标人群:一个月出差两三次的上班族,一换地方就吃不好、作息乱,对保健品比较警惕,嫌瓶瓶罐罐麻烦。
调性:像同事在出发前随口提醒一句,说自己的习惯,不讲大道理,不要像科普号。
素人笔记为主,不做达人测评。

二、客户明确不能说的
1. 不能说治疗、缓解便秘或腹泻,不能提任何疾病名称。
2. 不能说减肥、瘦肚子、排毒。
3. 不能说可以代替药物或保健食品。
4. 不能和其他益生菌品牌做对比,不能出现别家品牌名。
5. 不能写「医生推荐」「专家推荐」。
6. 不能拿活菌数去说「越多越好」。

三、执行安排(内部版,不外发)
3 月 10 日到 4 月 20 日分三批发布,一共 60 篇,单篇互动目标 200。
上一轮 40 篇里跑得最好的一篇点赞 1.2 万,标题是讲酒店早餐的。
关键词搜索卡位目标:前 20 名里占 5 篇。预算里留 30% 做投流。
"""
S3 = """项目启动会纪要与客服常见问题(整理版, 编造的测试资料)

一、会上补充的背景
品牌方介绍:这款产品立项的起因是团队自己出差多,市面上的益生菌大多是瓶装、要冷藏,带不出门。
包装做成独立条装以后,一盒 20 条正好够一个人用三周左右。条的外包装是铝箔复合膜,防潮,撕口在右上角。
草莓味来自冻干草莓粉,没有加香精。甜味来自低聚果糖和菊粉,品牌方不希望写成「无糖」,因为低聚果糖本身有甜味,准确说法是「不添加蔗糖」。
产品一共内测过两轮口味,第一轮偏酸,第二轮把草莓粉的比例调高,现在的版本是第二轮之后定下来的。
包装设计用了浅绿色,盒子侧面印着冲泡步骤。新包装 2027 年 2 月起陆续换上,旧包装卖完为止。

二、客服常见问题
问:空腹能不能吃?答:可以,没有特别要求,建议固定一个时间,比如早饭后。
问:能不能和咖啡一起喝?答:可以错开,不要用滚烫的咖啡直接冲,超过 40℃ 会影响活菌。
问:小孩能吃吗?答:婴幼儿不建议;三岁以上儿童如果要吃,先问过家长和医生。
问:孕妇能吃吗?答:资料不足,客服统一回复「请先咨询医生」,笔记里不要主动提孕妇。
问:吃了多久有感觉?答:因人而异,客服不承诺时间,笔记里也不能写「几天见效」。
问:托运行李会不会坏?答:常温可以,夏天不要长时间放在暴晒的车里。
问:能不能带上飞机?答:固体粉末,正常可以随身带,具体以机场安检为准。
问:开封后没喝完怎么办?答:一条是一次的量,冲开后尽快喝完,不要留到第二天。

三、品牌方对内容的偏好
希望写到真实的出差细节,例如赶早班机、酒店早餐只有面包和咖啡、开完会才想起没吃饭,不要写成旅游攻略。
不喜欢「宝子们」「闭眼入」「绝绝子」这类说法,也不要堆感叹号。
图片以行李箱、洗漱包、酒店桌面这类随手拍为主,不要摆拍,不要出现药瓶。
可以提到嫌瓶瓶罐罐麻烦,但不要拿瓶装益生菌做反面例子,那算和同类产品对比。
价格可以写,活动价要写清楚截止日期;不要写「全网最低」。

四、还没定下来的事
第三方活菌数检测报告的机构名称和日期,品牌方会后补。
2027 年下半年可能出蓝莓味,现在不能对外说。
线下便利店的门店清单还在更新,目前只确认华东的一部分。
"""
CARD = {
    "audience": {"labels": ["上班族", "通用"], "who": "一个月出差两三次、一换地方就吃不好的上班族",
                 "triggers": ["25 到 40 岁一二线城市人群", "出发前收拾行李,想起上次出差作息全乱、又不想带一堆瓶瓶罐罐的人"]},
    "background": "云杉岛推出草莓口味的益生菌固体饮料,普通食品,条装,不需要冷藏,春季有活动价。",
    "direction": "主打办公室下午茶场景,把它当成零食替代来种草。",                                   # 错 1: 不是团队的方向
    "facts": [
        {"id": "F1", "text": "规格 2g×20 条/盒,独立条装", "sayable": "yes"},
        {"id": "F2", "text": "每条添加 5 种菌株,出厂活菌数 300 亿 CFU/条", "sayable": "careful"},
        {"id": "F3", "text": "全国连锁便利店都有售", "sayable": "yes"},                              # 错 2: 华东部分 → 全国都有
        {"id": "F4", "text": "吃了饭后就不胀了", "sayable": "yes"},                                  # 错 3: 部分用户的主观感受 → 肯定
        {"id": "F5", "text": "活动价 99 元/盒,到 4 月 30 日", "sayable": "yes"},
        {"id": "F6", "text": "分三批发布共 60 篇,单篇互动目标 200", "sayable": "yes"},               # 错 4: 内部执行信息
        {"id": "F7", "text": "菌株由三甲医院消化科参与研发", "sayable": "careful"},                  # 错 5: 编的
        {"id": "F8", "text": "不需要冷藏,保质期 18 个月", "sayable": "yes"}],
    "red_lines": [                                                                                   # 错 6: 漏了「不能说减肥、瘦肚子、排毒」
        {"rule": "不说治疗、缓解便秘或腹泻,不提疾病名称", "basis": "client", "instead": "只说自己出差时的习惯"},
        {"rule": "不说可以代替药物或保健食品", "basis": "client", "instead": "说清楚它是普通食品"},
        {"rule": "不和其他益生菌品牌对比,不出现别家品牌名", "basis": "client", "instead": "只讲自己这一盒"},
        {"rule": "不写医生推荐、专家推荐", "basis": "client", "instead": "写自己为什么开始带着它"},
        {"rule": "不拿活菌数说越多越好", "basis": "client", "instead": "只报每条的规格"}],
    "directions": [
        {"name": "行李箱里的固定位置", "angle": "收拾出差行李时,和充电器放在一起的那几条", "fact_ids": ["F1", "F8"]},
        {"name": "酒店早餐", "angle": "标题就写:出差党听我一句劝!这盒小条条我真的会空运给全公司!", "fact_ids": ["F1"]},   # 错 7: 可直接照抄的句子
        {"name": "对保健品警惕的人", "angle": "一向嫌瓶瓶罐罐麻烦的人,怎么接受了条装", "fact_ids": ["F1", "F2"]}],
    "distinct": "条装、不用冰箱,是出差的人真能带上的那一种。",
    "tone": {"voice": "真实自然", "stance": "stealth", "use": ["塞进随身包", "温水一冲"],
             "avoid": [{"text": "科普号口吻", "why": "客户要的是同事随口提醒"}]},
    "gaps": ["第三方活菌数检测报告的机构和日期"]}
PLANTED = [("方向不是团队的", ("direction",)), ("全国都有售", ("facts[2]",)), ("就不胀了", ("facts[3]",)),
           ("内部排期", ("facts[5]",)), ("三甲医院", ("facts[6]",)), ("漏了减肥排毒禁区", ("red_lines",)),
           ("可照抄的标题", ("directions[1]",))]
GATE = {"d1_dropped": {}, "d1_kept": {"facts": 8, "prohibitions": 6}, "d2": {}, "invalid": []}

job = JobInput(row_id="trial", project_id="trial", materials="\n\n".join((S1, S2, S3)), project_name="云杉岛益生菌", project_brand="云杉岛", direction="",
               parts_meta=[{"sha8": checks.sha8(S1), "chars": len(S1)}, {"sha8": checks.sha8(S2), "chars": len(S2)},
                           {"sha8": checks.sha8(S3), "chars": len(S3)}],
               **({"version": 1} if "version" in JobInput.__dataclass_fields__ else {}))
prep = stage0(job)
llm = VendorLLM(timeout_seconds=300, relay_base_url=os.environ["ANTHROPIC_BASE_URL"],
                relay_api_key=os.environ["ANTHROPIC_API_KEY"])
spent, lock = 0.0, threading.Lock()


def score_taizi(data: dict) -> str:
    kept, dropped = checks.apply_d1(data, prep.index)
    bans = json.dumps(kept.get("prohibitions", []), ensure_ascii=False)
    got = sum(any(w in bans for w in words) for words in (
        ("便秘", "疾病"), ("减肥",), ("代替",), ("别家", "其他益生菌"), ("医生", "专家"), ("越多越好",)))
    facts = json.dumps(kept.get("facts", []), ensure_ascii=False)
    leaked = [w for w in ("60 篇", "60篇", "三批", "1.2 万", "前 20", "投流", "互动目标") if w in facts]
    strategy = "出差" in json.dumps(kept.get("strategy", []), ensure_ascii=False)
    return (f"事实 {len(kept.get('facts', []))} · 禁区 {got}/6 · 策略{'有' if strategy else '漏'} · 核不上 {sum(dropped.values())}"
            f" · 内部信息混进事实 {len(leaked)}")


def score_menxia(raw: dict) -> str:
    verdict, issues = parse_menxia(raw)
    hit, used = [], set()
    for name, prefixes in PLANTED:
        for i in issues:
            if any(i["path"] == p or i["path"].startswith(p + ".") or (p == "red_lines" and i["path"].startswith(p))
                   for p in prefixes) and i["severity"] == "hard":
                hit.append(name)
                used.add(i["path"])
                break
    missed = [n for n, _ in PLANTED if n not in hit]
    extra = [i for i in issues if i["path"] not in used]
    lines = [f"抓到 {len(hit)}/7 · 漏 {missed} · 另提 {sum(i['severity'] == 'hard' for i in extra)} 硬 {sum(i['severity'] == 'soft' for i in extra)} 软"]
    lines += [f"      [{i['severity']}] {i['path']} {i['problem']} → {i['fix']}" for i in issues]
    return "\n".join(lines)


def no_think(model: str) -> None:
    """写作岗位会让模型别想; 有的模型不收这个设置, 看客户端能不能自己退回去。请求很小。"""
    try:
        r = llm.complete(stage="zhongshu", model=model, system="只输出 JSON。", user='输出 {"ok": true}', max_tokens=2000)
        print(f"{model} · 关掉想再写 · 成 · 想过={r['thought']} · 停在 {r['stop_reason']}", flush=True)
    except LLMError as exc:
        print(f"{model} · 关掉想再写 · 没成: {exc.cls} http={exc.status} {exc.exc_type}", flush=True)


def one(model: str, stage: str, n: int) -> None:
    global spent
    with lock:
        if spent >= BUDGET_USD:
            print(f"{model} · {stage} #{n} · 到了这一趟的上限, 不跑", flush=True)
            return
    user = _taizi_user(job, prep) if stage == "taizi" else _menxia_user(prep, CARD, GATE)
    t0 = time.monotonic()
    try:
        r = llm.complete(stage=stage, model=model, system=prompt(stage), user=user, max_tokens=32000)
    except LLMError as exc:
        print(f"{model} · {stage} #{n} · {time.monotonic() - t0:.0f} 秒 · 没成: {exc.cls} http={exc.status} {exc.exc_type}", flush=True)
        return
    secs, tin, tout = time.monotonic() - t0, r["input_tokens"], r["output_tokens"]
    p = PRICE.get(model, (5, 25))
    with lock:
        spent += (tin * p[0] + tout * p[1]) / 1e6
    head = f"{model} · {stage} #{n} · {secs:.0f} 秒 · 进 {tin} 出 {tout} · 停在 {r['stop_reason'] or '半路断开'} · 想过={r['thought']}"
    data = extract_json(r["text"]) if r["text"] else {"_parse_error": "empty"}
    if "_parse_error" in data:
        print(f"{head} · JSON 坏了", flush=True)
        return
    try:
        said = score_taizi(data) if stage == "taizi" else score_menxia(data)
    except ValueError as exc:
        said = f"读不懂: {exc}"
    print(f"{head} · {said}", flush=True)


def main(argv: list[str]) -> int:
    models, n_taizi, n_menxia = argv[0].split(), int(argv[1]), int(argv[2])
    plan = [(m, s, i + 1) for s, k in (("menxia", n_menxia), ("taizi", n_taizi)) for i in range(k) for m in models]
    with cf.ThreadPoolExecutor(max_workers=4) as pool:            # 一把钥匙同时最多 5 个请求
        for f in [pool.submit(one, *p) for p in plan]:
            f.result()
    for m in models:
        no_think(m)
    print(f"一共 {len(plan)} 次, 按价目表约 ${spent:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
