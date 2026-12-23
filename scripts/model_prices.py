"""scripts/model_prices.py — 模型花费只在这一个文件里算 (D-157, 2026-11-16)。

三样东西, 各带来源和日期:
  · PRICES                  官方标价, 美元 / 百万 token (输入, 输出)。原先在 mask_external_names.py, 11-16 搬到这里,
                            那边改成从这里 import, 数字一个没变。
  · RELAY_PRICE_MULTIPLIER  中转站在标价上乘的倍数。**假设值**: 抄自 autowriter/config.py (那边自己写着没对过现在
                            这家中转站的账单), truth-vault 从没配过、也没对过账。
  · CNY_PER_USD             美元折人民币。**假设值**: 哪个仓都没配过, 和 linkcheck 的默认汇率取同一个数。

两个假设值没对过账单之前, 这里算出来的「元」一律带「按假设价估算」的标记 (ASSUMED = True); 中转站回报的 token 数
才是实数。花费的硬上限因此按 token 算 (first_image_trial.py), 不按元。
只用标准库, 不 import 别的脚本。

别处还有几份价目表, 各管各的, 互不 import (D-235 复审记下, 只记来源, 不动数; 2026-12-22 五个仓又对了一遍, 补齐名单:
同一个 Claude 模型的官方价和倍数各处都一样)。改 Claude 的价或倍数时, 下面标「要一起改」的都要改:
  · autowriter/config.py 的 MODEL_PRICING / RELAY_PRICE_MULTIPLIER: 本文件倍数的出处。那边只给旧 Streamlit 链路
    (telemetry.add_tokens) 用, 写作台 deskcore 生产不读; 停服旧入口的清理见 OPEN-ITEMS W-74, 这份价表删不删没定。truth-vault 的估算以本文件为准。(要一起改)
  · sanshengliubu knowledge_draft/settings.py 的 _OFFICIAL_PER_M / RELAY_PRICE_MULTIPLIER: 知识起草的预算按它算, Claude 官方价 × 同一个倍数。(要一起改)
  · sanshengliubu context_card/settings.py 的 PRICE_PER_M: 背景卡自己的价表, 背景卡预算按它算; 里面没有 Claude。
  · sanshengliubu pipeline/config.py 的 COST_PER_1M_INPUT / COST_PER_1M_OUTPUT: 主流水线的成本显示。和背景卡那份的 DeepSeek 价不一样是知道的
    (那边写了为什么), 不是漂了。
  · JevforCoentent config/external_corpus.yaml、linkcheck tools/probe_vendors.py: 外部数据按次计价, 和 token 价不是一个口径。
中转站倍数以中转站账单为准, 对账之后改这里并记日期 (只记日期和来源, 不记金额)。上次对账: 未对过 (中转站 2026-10-09
换过一次, 之后没人对过)。
"""
from __future__ import annotations

# 官方标价 (美元 / 百万 token: 输入, 输出)。只用来估算; 中转站实价可能不同。
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.00, 10.00)}

RELAY_PRICE_MULTIPLIER = 1.8      # 假设 · 2026-11-16 · 来源 autowriter/config.py RELAY_PRICE_MULTIPLIER (未对账;
                                  # 那份只给旧 Streamlit 链路用, 生产不读; 对账以中转站账单为准, 上次对账: 未对过)
CNY_PER_USD = 7.2                 # 假设 · 2026-11-16 · 哪个仓都没配过 (linkcheck 默认汇率同数)
ASSUMED = True                    # 上面两个数对过一次中转站账单之后才改成 False
ASSUMED_NOTE = "按假设价估算 (中转站倍数 1.8、汇率 7.2 都没对过账单)"

# 输出 token 的标价是输入的几倍 (两档模型都是 5 倍)。token 硬上限把输出按这个倍数折成「输入当量」。
OUTPUT_WEIGHT = 5


def usd(model: str, input_tokens: int, output_tokens: int) -> float | None:
    """按官方标价的美元数; 不认识的模型回 None (不猜)。"""
    price = PRICES.get(model)
    if not price:
        return None
    return input_tokens / 1e6 * price[0] + output_tokens / 1e6 * price[1]


def yuan(model: str, input_tokens: int, output_tokens: int) -> float | None:
    """按假设的倍数和汇率折成人民币; 不认识的模型回 None。调用方打印时要带 ASSUMED_NOTE。"""
    base = usd(model, input_tokens, output_tokens)
    return None if base is None else base * RELAY_PRICE_MULTIPLIER * CNY_PER_USD


def weighted_tokens(input_tokens: int, output_tokens: int) -> int:
    """输入当量 token = 输入 + 5 × 输出。花费硬上限数的是这个。"""
    return int(input_tokens) + OUTPUT_WEIGHT * int(output_tokens)


def yuan_of_weighted(model: str, weighted: int) -> float | None:
    """多少输入当量 token 合多少元 (同上, 假设价)。"""
    return yuan(model, weighted, 0)
