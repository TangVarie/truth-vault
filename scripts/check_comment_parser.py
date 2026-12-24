"""
check_comment_parser.py —— 随贴评论解析器的单测 (原 ci.yml 内联的 6 条 + D-085 的同行切分 / 【…】标签 + D-241 贴主标签放宽
+ D-243 只有标签的一行 / 行首批注)。

    cd scripts && python check_comment_parser.py

D-085 之前这 6 条内联在 ci.yml 的 heredoc 里; 要加用例, 而 ci.yml 离体积棘轮只剩约 1 KB, 按 D-075
挪进来, ci.yml 只留一行调用。原 6 条一字未改 (CASES_BASE)。

守得住什么:
  · 原 6 条: 行首编号 / 贴主前缀 / 竖线分隔 / 裸行 / 编号残行 / 全角冒号。
  · Pattern A 同一行写了好几条 (「 7. … 8. …」, judge 仓 33 条样本里 4 条) → 切开; 编号要连号、要接得上
    行首编号, 否则整行不切 (一条评论里的「1、便宜 2、好用」不切); 「2.5 元」这种小数不切。
  · 【素人评论】【贴主回复】【素人回复】等运营标签: 剥掉, 并据此定 comment_role (贴主回复 → 贴主);
    认不出的【…】原样留着; 标签后的冒号不再被当成「名字: 内容」切掉。
  · 反证: 同样的文本只按换行切 (改之前的做法) 就只有一条 —— 用例真的依赖二次切分。
  · 切法变了之后的迁移形状 (write_comments + 假库): 旧的并行行 / 带标签的旧行被记进 vanished_log、
    kind = parser_change, 不删; 新切出的行以新 id 插入; 运营真删的那条是 source_removed。
  · 整条 note 源被清空 / 新切法下整条解析不出来 (collect_cleared_vanished): 它的每条已入库评论也进 vanished_log,
    带 note_cleared; --vanished-out 在对账之后才写, 名单里有它们。
  · D-241 (生产 12-21 只数标签数到的写法, 正文是编的): 帖 / 贴混写、身份词后面带字 (【贴主评论+置顶】【贴主回复素人2】)、
    前面带时间 (【发布后第二天贴主置顶】)、作者 / 博主、前面先挂一个非身份标签 (【大字报】+【贴主评论】) → 贴主;
    同一行换人说话 (【素人评论】… 【贴主回复】…) → 切开。反例逐条和改之前一样: 先出现素人的 (【素人回复贴主】)、
    被回的人 (【回复贴主】)、素人的宽写法 (【素人评论1】【大字报】+【素人评论】)、同一个人的两个标签、短注释在前
    (「大字报+【贴主评论】」)、行中间不带动作字的【贴主】、【置顶】。反证: 只靠 D-085 的正则认不出这些写法、不按换人切
    条数不够。迁移形状: 角色错了的旧行记 parser_change —— 同一份源文本按 D-241 之前的解析器解析得出、现在不再出的 (按条数计);
    第一次同步和新行插完之后再 dry-run 分类一样; 运营删的 (重复的、恰好是尾巴的、D-085 本来就认的标签) 照旧 source_removed。
  · D-243 (生产 12-21 读出来的 22 行, 正文删短了): 只有标签的一行 (「【贴主回复】」, 正文在下一行; 或行尾剩下的一个标签)
    管紧跟着的下一条, 只管一条, 下一条自己写了身份 (素人标签也算) 就用它自己的; 行首运营批注 + 贴主标签
    (「大字报+【贴主评论】」「全live图【贴主评论】」「有流量后评论【贴主评论】」) 连批注一起剥掉、算贴主。反例: 不像批注的
    短评论 (「求链接【贴主回复】…」)、素人标签、没有动作字的标签、带正文的标签行后面那行, 都和 D-241 一样。迁移形状:
    这些旧行同一个「D-241 之前的解析」比法记 parser_change。
挡不住什么:
  · 没有行首编号的一行里, 正文自带从 2 起的连号列举 (「有三点：1、便宜 2、好用 3、方便」) 仍会被切开。
  · 编号 ≥ 100 的行 (同行切分只认 1–2 位编号) 不切。
  · 标签写在编号前面 (【素人评论】7. …) 不认。
  · D-241: 没标身份的短评论紧贴着贴主标签 (「好用【贴主回复】谢谢」, 前面 ≤ 12 字) 当注释不切, 整行照旧算素人;
    「1. 【素人评论】a 3. 【贴主回复】b」里, 正文末尾真有个「3.」也会跟着后一条走。生产 12-21 这两种都是 0 行。
  · 运营删掉的一条正文里恰好带着【贴主回复】这种说别人的标签, 清理名单里会记成 parser_change 而不是 source_removed。
  · D-243: 只有标签的一行后面, 一条评论分几行写 (「【贴主评论】\n第一段\n第二段」) 只有第一段算贴主。批注只认带
    大字报 / live / 流量 / 配图 / 截图 / 视频 的; 别的写法的批注照 D-241 整行算素人。
"""

from __future__ import annotations

import inspect
import sys

import sync_comments_from_raw_extra as M
from sync_comments_from_raw_extra import parse_comment_text

# ── 原 ci.yml「Comment parser unit tests」那 6 条, 原样 ──
CASES_BASE = [
    ("1. 用户A: 第一条\n2. 用户B: 第二条",
     [("素人", "第一条"), ("素人", "第二条")]),
    ("贴主: 谢谢姐妹\n素人小红: 好用吗",
     [("贴主", "谢谢姐妹"), ("素人", "好用吗")]),
    ("用户A | 第一条\n用户B | 第二条",
     [("素人", "第一条"), ("素人", "第二条")]),
    ("好用\n不好用",
     [("素人", "好用"), ("素人", "不好用")]),
    ("\n1.\n用户: 内容\n\n",
     [("素人", "内容")]),
    ("贴主:感谢",
     [("贴主", "感谢")]),
]

# ── D-085 ──
MERGED = ("6. 同款细心妈！我给娃吃啥药之前都得自己先尝一口味道。 7. 这个喷头设计确实比以前那种老式的要舒服很多。"
          " 8. 娃怕喷鼻子主要是怕那种冲鼻子的感觉，温和一点他们就不抗拒了。 9. 微微低头往外侧喷对吧？今晚回家就试试新姿势。")
CASES_D085 = [
    # 同一行 6–9 四条 → 四条
    (MERGED,
     [("素人", "同款细心妈！我给娃吃啥药之前都得自己先尝一口味道。"),
      ("素人", "这个喷头设计确实比以前那种老式的要舒服很多。"),
      ("素人", "娃怕喷鼻子主要是怕那种冲鼻子的感觉，温和一点他们就不抗拒了。"),
      ("素人", "微微低头往外侧喷对吧？今晚回家就试试新姿势。")]),
    # 行首没编号 (前一行带过来的), 同行 7–8 连号 → 切; 顿号编号也认
    ("5. 挂个专家号确实有用\n那个海盐水洗鼻哭得像家暴现场。 7、我也是！纯纯浪费钱。 8、听劝了姐妹",
     [("素人", "挂个专家号确实有用"), ("素人", "那个海盐水洗鼻哭得像家暴现场。"),
      ("素人", "我也是！纯纯浪费钱。"), ("素人", "听劝了姐妹")]),
    # 一条评论里的列举: 行首 5, 里面 2、3 接不上 → 整行不切
    ("5. 有三点：1、便宜 2、好用 3、方便",
     [("素人", "1、便宜 2、好用 3、方便")]),       # (「有三点：」被当名字切掉是原来就有的冒号拆法, 不在本次范围)
    # 小数不切 (第二条没有行首编号、2.5 / 3.5 又恰好「连号」—— 只有 (?!\d) 挡得住它)
    ("3. 只要 2.5 元 真香 12.5 也行\n便宜的 2.5 元 贵的 3.5 元",
     [("素人", "只要 2.5 元 真香 12.5 也行"), ("素人", "便宜的 2.5 元 贵的 3.5 元")]),
    # 跳号不切 (7 之后是 9)
    ("6. 甲 7. 乙 9. 丙",
     [("素人", "甲 7. 乙 9. 丙")]),
    # 运营标签定角色, 且剥掉
    ("1. 【素人评论】放心，完全不痛！\n2. 【贴主回复】真的不会扎破皮吗？\n3. 【素人回复】不会的：针尖极细",
     [("素人", "放心，完全不痛！"), ("贴主", "真的不会扎破皮吗？"), ("素人", "不会的：针尖极细")]),
    ("【贴主回复】谢谢姐妹", [("贴主", "谢谢姐妹")]),
    ("【运营】已私信", [("运营", "已私信")]),
    # 同行 + 标签一起
    ("1. 【素人评论】好用 2. 【贴主回复】谢谢 3. 【路人】路过",
     [("素人", "好用"), ("贴主", "谢谢"), ("路人", "路过")]),
    # 认不出的标签不动; 只有标签没内容的行跳过
    ("【置顶】欢迎来问\n【贴主回复】", [("素人", "【置顶】欢迎来问")]),
]

# ── D-241: 贴主标签认得更宽 (生产 12-21 只数标签数到的写法; 正文是编的) ──
CASES_D241_TAGS = [
    # 帖 / 贴混写
    ("【帖主回复】谢谢姐妹", [("贴主", "谢谢姐妹")]),
    ("1. 【帖主评论】欢迎来问", [("贴主", "欢迎来问")]),
    ("【帖主第二天回复】已经私信你啦", [("贴主", "已经私信你啦")]),
    # 身份词后面带字 / 前面带时间
    ("【贴主评论+置顶】链接在主页", [("贴主", "链接在主页")]),
    ("【贴主置顶】有问题评论区问我", [("贴主", "有问题评论区问我")]),
    ("【贴主回复素人】是的", [("贴主", "是的")]),
    ("【贴主回复素人2】对的", [("贴主", "对的")]),
    ("【贴主回复评论】嗯嗯", [("贴主", "嗯嗯")]),
    ("【贴主自评】补充一下", [("贴主", "补充一下")]),
    ("【贴主评论+配图】看图", [("贴主", "看图")]),
    ("【贴主回复+配图】看图", [("贴主", "看图")]),
    ("【贴主随评】顺便说一句", [("贴主", "顺便说一句")]),
    ("【贴主控评】别吵啦", [("贴主", "别吵啦")]),
    ("【贴主回复↩️】好的", [("贴主", "好的")]),
    ("【发布后第二天贴主置顶】更新一下", [("贴主", "更新一下")]),
    ("【1天后贴主评论】后续来了", [("贴主", "后续来了")]),
    ("【跑1天流量后，贴主置顶评论】总结一下", [("贴主", "总结一下")]),
    # 作者 / 博主; 楼主 / 原帖作者带别的字
    ("【作者回复】可以的", [("贴主", "可以的")]),
    ("【博主回复】可以的", [("贴主", "可以的")]),
    ("【2天后博主回复置顶+付款截图】已发货", [("贴主", "已发货")]),
    ("【楼主置顶】看这里", [("贴主", "看这里")]),
    ("【原帖作者补充】还有一点", [("贴主", "还有一点")]),
    ("【作者带图回】：看图", [("贴主", "看图")]),           # 以前「【作者带图回】」被当成名字剥掉, 落成素人
    # 前面先挂一个不是身份的标签: 和它一起剥掉
    ("【大字报】+【贴主评论】大家看这个", [("贴主", "大家看这个")]),
    ("【大字报】【贴主评论】大家看这个", [("贴主", "大家看这个")]),
    ("【图2live】【贴主评论】动图", [("贴主", "动图")]),
    ("【大字报】+【贴主评论】+【配图】看图", [("贴主", "【配图】看图")]),   # 身份标签后面的照留 (同 D-085)
    ("【大字报】+【路人评论】路过", [("路人", "路过")]),
    # 剥完只剩标签 / 什么都不剩: 跳过 (同 D-085「只有标签没内容的行」)
    ("【大字报】+【贴主评论】\n【博主回复】【博主回复】\n【博主回复】：", []),
]
# 同一行里换了人说话: 在换人的标签前面切开
CASES_D241_SPLIT = [
    ("【素人评论】这个好用吗 【贴主回复】好用的", [("素人", "这个好用吗"), ("贴主", "好用的")]),
    ("【素人评论】这个好用吗【贴主回复】好用的", [("素人", "这个好用吗"), ("贴主", "好用的")]),
    ("【素人评论】有副作用吗 【贴主回复】没有 【素人回复】那我也试试",
     [("素人", "有副作用吗"), ("贴主", "没有"), ("素人", "那我也试试")]),
    ("【楼主回复】谢谢 【素人评论】不客气", [("贴主", "谢谢"), ("素人", "不客气")]),
    ("【大字报】+【素人评论】这个好用吗 【贴主回复】好用的",
     [("素人", "【大字报】+【素人评论】这个好用吗"), ("贴主", "好用的")]),
    ("这家机构的老师很负责，推荐给有需要的同学 【发布后第二天贴主置顶】感谢大家支持",
     [("素人", "这家机构的老师很负责，推荐给有需要的同学"), ("贴主", "感谢大家支持")]),
    # 编号断了 (同行切分不切), 按换人切; 「3.」跟着后一条走, 不留在前一条尾巴上
    ("1. 【素人评论】好用 3. 【贴主回复】谢谢", [("素人", "好用"), ("贴主", "谢谢")]),
]

# 反例: 和改之前逐条一样 (本地拿改之前的解析器逐条对过)
CASES_D241_UNCHANGED = [
    ("【素人回复贴主】我也想知道", [("素人", "【素人回复贴主】我也想知道")]),   # 先出现的身份词是素人
    ("【素人A 回复 楼主】：同问", [("素人", "同问")]),
    ("【回复贴主】同问", [("素人", "【回复贴主】同问")]),                        # 「回复」后面的是被回的人
    ("【置顶】欢迎来问", [("素人", "【置顶】欢迎来问")]),                        # 不是身份标签
    ("【速人评论】错字不认", [("素人", "【速人评论】错字不认")]),
    ("【大字报】+【素人评论】好用", [("素人", "【大字报】+【素人评论】好用")]), # 素人的写法不放宽 (只换正文不换角色)
    ("【素人评论1】好用", [("素人", "【素人评论1】好用")]),
    ("【素人评论】好用 【素人评论】回购了", [("素人", "好用 【素人评论】回购了")]),   # 同一个人: 不切
    ("【贴主评论】第一句【贴主评论】第二句", [("贴主", "第一句【贴主评论】第二句")]),
    ("【贴主回复】【置顶】谢谢", [("贴主", "【置顶】谢谢")]),                    # D-085 的写法原样
    ("求链接【贴主回复】主页有", [("素人", "求链接【贴主回复】主页有")]),          # 前面一小段没标身份: 当注释, 不切
    # (D-241 这里原来还钉着「大字报+【贴主评论】」「全live图【贴主评论】」整行算素人; D-243 起算贴主, 挪到 CASES_D242)
    ("我觉得【贴主】说得对", [("素人", "我觉得【贴主】说得对")]),
    ("楼上说的我都试过了，确实是这样的，【贴主】讲得很清楚",                       # 行中间的标签没有动作字: 不切
     [("素人", "楼上说的我都试过了，确实是这样的，【贴主】讲得很清楚")]),
]

# ── D-243: 只有标签的一行管下一条; 行首运营批注 + 贴主标签 (生产 12-21 读出来的写法, 正文删短了) ──
CASES_D242 = [
    # 只有标签的一行, 正文在下一行 (SPX / XIWU 17 处)
    ("【贴主回复】\n会算账！我去研究一下蹲活动囤最划算。", [("贴主", "会算账！我去研究一下蹲活动囤最划算。")]),
    ("【大字报➕贴主评论】\n等短信的时候推款最近在吃的能量胶", [("贴主", "等短信的时候推款最近在吃的能量胶")]),
    ("【博主回复】\n千万别这么干！两样叠在一起渗透压直接上天", [("贴主", "千万别这么干！两样叠在一起渗透压直接上天")]),
    # 中间隔空行、编号残行照样管; 只管一条
    ("1. 【帖主回复】\n\n2.\n可以私信我\n下一条读者评论", [("贴主", "可以私信我"), ("素人", "下一条读者评论")]),
    ("【贴主评论】\n简单理解就是：\n普通版是给身体加油", [("贴主", "简单理解就是："), ("素人", "普通版是给身体加油")]),
    # 行尾剩下的一个标签也一样 (LUMI: 读者评论后面挂着【贴主第二天回复】, 回复写在下一行)
    ("对比下来最后选了一对一，上了一个月觉得还不错【贴主第二天回复】\n谢谢分享",
     [("素人", "对比下来最后选了一对一，上了一个月觉得还不错"), ("贴主", "谢谢分享")]),
    # 行首运营批注 + 贴主标签 (RIO 4 处、OKMAN 1 处): 批注和标签一起剥掉; D-241 时整行算素人
    ("大字报+【贴主评论】谢谢", [("贴主", "谢谢")]),
    ("全live图【贴主评论】附上此次冰花酒教程！", [("贴主", "附上此次冰花酒教程！")]),
    ("live图*2【贴主评论】解锁许愿仪式的流程：冷冻5小时", [("贴主", "解锁许愿仪式的流程：冷冻5小时")]),
    ("有流量后评论【贴主评论】血管年轻，人才行。", [("贴主", "血管年轻，人才行。")]),
    ("大字报+【贴主控评】工作还在，但是隐约有点尴尬", [("贴主", "工作还在，但是隐约有点尴尬")]),
]
# 反例: 和 D-241 一样
CASES_D242_UNCHANGED = [
    ("【贴主回复】\n【素人评论】\n好的", [("素人", "好的")]),                    # 下一条自己写了身份 (素人标签也算)
    ("【贴主回复】\n【素人评论1】好用", [("素人", "【素人评论1】好用")]),
    ("【贴主回复】\n运营: 已私信", [("运营", "已私信")]),
    ("好用\n【贴主回复】", [("素人", "好用")]),                                   # 最后只有标签: 什么都不出
    ("【帖主回复】先问清楚\n下一位读者的评论", [("贴主", "先问清楚"), ("素人", "下一位读者的评论")]),  # 带正文的标签不管下一行
    ("求图【贴主回复】在主页", [("素人", "求图【贴主回复】在主页")]),             # 不像批注: 可能是读者的短评论
    ("大字报真好看！【贴主回复】谢谢", [("素人", "大字报真好看！【贴主回复】谢谢")]),   # 句末标点: 是评论不是批注
    ("大字报+【素人评论】好用", [("素人", "大字报+【素人评论】好用")]),           # 素人照旧不放宽
    ("live图【贴主】好看", [("素人", "live图【贴主】好看")]),                     # 标签没有动作字
]

# ── D-286: 身份标签后面紧跟「回复【…】」, 后面那个标签是被回的人, 不是换人说话 (生产 1 处, 例子是编的) ──
CASES_D286 = [
    ("【素人评论】浅色的会不会不耐脏？【贴主回复】回复【素人评论】：还好，我用了半年",
     [("素人", "浅色的会不会不耐脏？"), ("贴主", "回复【素人评论】：还好，我用了半年")]),
    ("【贴主回复】@ 【素人评论】学到了", [("贴主", "@ 【素人评论】学到了")]),
    # 被回的人后面真换了人说话: 照样切
    ("【贴主回复】回复【素人评论】：学到了【素人评论】不客气",
     [("贴主", "回复【素人评论】：学到了"), ("素人", "不客气")]),
    # 反例: 「回复」是正文的最后两个字、不紧跟在标签后面: 照 D-241 切开
    ("【素人评论】等了两天终于有人回复【贴主回复】抱歉来晚了", [("素人", "等了两天终于有人回复"), ("贴主", "抱歉来晚了")]),
]


def check_cases() -> None:
    failed = []
    for i, (text, expected) in enumerate(CASES_BASE + CASES_D085 + CASES_D241_TAGS + CASES_D241_SPLIT + CASES_D241_UNCHANGED
                                         + CASES_D242 + CASES_D242_UNCHANGED + CASES_D286, 1):
        actual = list(parse_comment_text(text))
        if actual != expected:
            failed.append(i)
            print(f"  case {i}: FAIL\n    expected: {expected}\n    got:      {actual}")
        else:
            print(f"  case {i}: ok")
    if failed:
        raise SystemExit(f"\n{len(failed)} parser test(s) failed: {failed}")
    # 反证: 只按换行切 (改之前) 这行就只有一条 —— 用例靠的确实是二次切分
    old = [M._parse_comment_line(ln) for ln in MERGED.splitlines()]
    assert len([x for x in old if x]) == 1 and len(list(parse_comment_text(MERGED))) == 4
    # 反证: 标签不认的话贴主回复会落成素人、正文带着【贴主回复】
    assert M._BRACKET_ROLE_RE.match("【贴主回复】x") and not M._BRACKET_ROLE_RE.match("【置顶】x")
    # 反证 (D-241): 只靠 D-085 那条正则, 这些写法全都认不出 —— 用例靠的确实是放宽的认法和换人切分
    for text, _ in CASES_D241_TAGS:
        line = M._NUM_PREFIX_RE.sub("", text.splitlines()[0])
        assert not M._BRACKET_ROLE_RE.match(line), f"D-085 的正则本来就认得 {text!r}, 这条用例没测到新东西"
    for text, expected in CASES_D241_SPLIT:   # 不按换人切 (只切编号), 条数就少了
        unsplit = [M._parse_comment_line(x) for x in M._split_inline_items(text)]
        assert len([x for x in unsplit if x]) < len(expected), f"不切也有 {len(expected)} 条: {text!r}"
    # 反证 (D-243): 一条一条单独解析 (不管上一条只有标签), 只有标签那行的身份传不到下一行
    for text, expected in CASES_D242[:6]:
        alone = [x for ln in text.splitlines() for it in M._split_inline_items(ln)
                 for pc in M._split_role_switches(it) if (x := M._parse_comment_line(pc))]
        assert alone != expected and len(alone) == len(expected), f"单独解析也对: {text!r}"
    # 反证 (D-243): 批注的判法真的在起作用 —— 读者的短评论不算批注
    assert M._is_lead_note("大字报+") and M._is_lead_note("全live图") and M._is_lead_note("有流量后评论")
    assert not M._is_lead_note("求链接") and not M._is_lead_note("求图") and not M._is_lead_note("大字报真好看！")
    print(f"  ✓ {len(CASES_BASE)} 条原用例 + {len(CASES_D085)} 条 D-085 + {len(CASES_D241_TAGS)} + {len(CASES_D241_SPLIT)} 条 D-241 + "
          f"{len(CASES_D241_UNCHANGED)} 条反例 + {len(CASES_D242)} 条 D-243 + {len(CASES_D242_UNCHANGED)} 条反例 + {len(CASES_D286)} 条 D-286 全过; 只按换行切会并成 1 条、"
          "只靠 D-085 的正则认不出新写法、不按换人切条数不够、不管上一条只有标签身份传不过去 (反证)")


class _FakeSB:
    """与 ci.yml COR-013 那步同一个假件的最小版: select 按 comment_order 排, insert 按主键去重。"""

    def __init__(self, rows=()):
        self.rows = [dict(r) for r in rows]
        self._op = None

    def schema(self, _): return self
    def table(self, _): return self
    def select(self, *a): self._op = "select"; self._rng = None; return self
    def eq(self, k, v): self._eq = (k, v); return self
    def order(self, col): return self
    def range(self, a, b): self._rng = (a, b); return self
    def update(self, patch): self._op = "update"; self._patch = patch; return self

    def insert(self, rows):
        ids = {r["comment_id"] for r in self.rows}
        for r in rows:
            assert r["comment_id"] not in ids, f"主键冲突 {r['comment_id']}"
            ids.add(r["comment_id"])
        self.rows.extend(rows)
        self._op = "insert"
        return self

    def execute(self):
        if self._op == "select":
            data = sorted((dict(r) for r in self.rows), key=lambda r: r.get("comment_id") or "")
            if self._rng is not None:
                data = data[self._rng[0]:self._rng[1] + 1]
            return type("R", (), {"data": data})()
        if self._op == "update":
            for r in self.rows:
                if r["comment_id"] == self._eq[1]:
                    r.update(self._patch)
        return type("R", (), {"data": self.rows})()


def check_migration_shape() -> None:
    """改切法之后第一次同步长什么样: 旧行留着并被点名 (parser_change), 新行插入, 不删。"""
    note, proj = "p_note1", "p"
    old = [  # 老解析器写进库的三行: 一条正常、一条并行、一条带标签被当成素人
        {"comment_id": "p_note1_c1", "content": "挂个专家号确实有用", "comment_role": "素人", "comment_order": 1},
        {"comment_id": "p_note1_c2", "content": MERGED[3:], "comment_role": "素人", "comment_order": 2},
        {"comment_id": "p_note1_c3", "content": "【贴主回复】真的不会扎破皮吗？", "comment_role": "素人", "comment_order": 3},
        {"comment_id": "p_note1_c4", "content": "运营后来删掉的一条", "comment_role": "素人", "comment_order": 4},
    ]
    src = "5. 挂个专家号确实有用\n" + MERGED + "\n10. 【贴主回复】真的不会扎破皮吗？"
    parsed = list(parse_comment_text(src))
    assert len(parsed) == 6, parsed
    sb = _FakeSB(old)
    log: list[dict] = []
    n = M.write_comments(sb, note, proj, parsed, dry_run=False, vanished_log=log)
    assert n == 5, f"应插 5 条新行 (4 条拆开的 + 1 条去了标签的), 实际 {n}"
    assert len(sb.rows) == 9, "旧行一条都不该删"
    kinds = {v["comment_id"]: v["kind"] for v in log}
    assert kinds == {"p_note1_c2": "parser_change", "p_note1_c3": "parser_change", "p_note1_c4": "source_removed"}, kinds
    assert next(r for r in sb.rows if r["content"] == "真的不会扎破皮吗？")["comment_role"] == "贴主"
    # 不带 vanished_log 照旧能跑 (COR-013 那步的调用形状), 且重跑是 no-op
    assert M.write_comments(sb, note, proj, parsed, dry_run=False) == 0
    # dry-run 也收集得到 (清理就是靠 --dry-run --vanished-out 拿名单)
    log2: list[dict] = []
    M.write_comments(sb, note, proj, parsed, dry_run=True, vanished_log=log2)
    assert {v["comment_id"] for v in log2} == set(kinds), log2
    print("  ✓ 迁移形状: 新切出的 5 条插入、旧的 4 条一条不删; 并行行 / 带标签的旧行记 parser_change, 运营删的记 source_removed; dry-run 同样收得到")


def check_migration_shape_d241() -> None:
    """D-241 之后第一次同步: 角色错了的旧行留着并被点名 parser_change, 新行插入, 没变的行不动, 运营删的是 source_removed。"""
    note, proj = "p_note2", "p"
    old = [  # D-085 的解析器写进库的样子
        {"comment_id": "p_note2_c1", "content": "【帖主回复】谢谢姐妹", "comment_role": "素人", "comment_order": 1},
        {"comment_id": "p_note2_c2", "content": "【大字报】+【贴主评论】大家看这个", "comment_role": "素人", "comment_order": 2},
        {"comment_id": "p_note2_c3", "content": "这个好用吗 【贴主回复】好用的", "comment_role": "素人", "comment_order": 3},
        {"comment_id": "p_note2_c4", "content": "看图", "comment_role": "素人", "comment_order": 4},  # 「【作者带图回】：」被当名字剥了
        {"comment_id": "p_note2_c5", "content": "【素人回复贴主】我也想知道", "comment_role": "素人", "comment_order": 5},
        {"comment_id": "p_note2_c6", "content": "运营后来删掉的一条", "comment_role": "素人", "comment_order": 6},
    ]
    src = ("【帖主回复】谢谢姐妹\n【大字报】+【贴主评论】大家看这个\n【素人评论】这个好用吗 【贴主回复】好用的\n"
           "【作者带图回】：看图\n【素人回复贴主】我也想知道")
    parsed = list(parse_comment_text(src))
    assert parsed == [("贴主", "谢谢姐妹"), ("贴主", "大家看这个"), ("素人", "这个好用吗"), ("贴主", "好用的"),
                      ("贴主", "看图"), ("素人", "【素人回复贴主】我也想知道")], parsed

    def sync(sb, note_id, text, dry, log=None):
        """照 main 的调用形状: 同一份源文本的现在的解析 + D-241 之前的解析一起给 write_comments。"""
        return M.write_comments(sb, note_id, proj, list(parse_comment_text(text)), dry_run=dry, vanished_log=log,
                                parsed_before_d241=list(parse_comment_text(text, before_d241=True)))

    sb = _FakeSB(old)
    log: list[dict] = []
    assert sync(sb, note, src, False, log) == 5
    assert len(sb.rows) == 11, "旧行一条都不该删"
    kinds = {v["comment_id"]: v["kind"] for v in log}
    assert kinds == {"p_note2_c1": "parser_change", "p_note2_c2": "parser_change", "p_note2_c3": "parser_change",
                     "p_note2_c4": "parser_change", "p_note2_c6": "source_removed"}, kinds
    assert sync(sb, note, src, False) == 0, "重跑应是 no-op"
    # owner 的清理是夜跑把新行插完之后再 dry-run 出名单: 那时已经没有待插入的行, 分类必须和第一次同步时一样
    # (Codex #443: 只看待插入的行, 「看图」那条这时会落成 source_removed, 清理名单里漏掉)
    log2: list[dict] = []
    assert sync(sb, note, src, True, log2) == 0
    assert {v["comment_id"]: v["kind"] for v in log2} == kinds, log2

    def kinds_of(rows, note_id, text):
        """同一份源文本跑「第一次同步」和「插完之后再 dry-run」, 两遍的分类必须一样; 返回分类。"""
        sb_ = _FakeSB([dict(r) for r in rows])
        out = []
        for dry in (False, True):
            lg: list[dict] = []
            sync(sb_, note_id, text, dry, lg)
            out.append({v["comment_id"]: v["kind"] for v in lg})
        assert out[0] == out[1], out
        return out[0]

    def row(note_id, i, role, content):
        return {"comment_id": f"{note_id}_c{i}", "content": content, "comment_role": role, "comment_order": i}

    # 同一角色、同一段话库里多一份 (运营删了重复的那条): 不是换角色, 照旧 source_removed
    assert kinds_of([row("p_note3", 1, "素人", "好用"), row("p_note3", 2, "素人", "好用")], "p_note3", "好用") \
        == {"p_note3_c2": "source_removed"}
    # 同一段话素人、贴主都说过, 运营删了素人重复的那条 (Codex #443 第二轮)
    assert kinds_of([row("p_note4", 1, "素人", "好的"), row("p_note4", 2, "素人", "好的"), row("p_note4", 3, "贴主", "好的")],
                    "p_note4", "好的\n【贴主回复】好的") == {"p_note4_c2": "source_removed"}
    # 旧的「名字: 内容」/「名字 | 内容」拆法连标签带冒号 / 竖线前面的正文一起当名字剥了: 旧行只剩冒号后面那段,
    # 和新正文对不上, 也得认成换角色 (Codex #443 第三轮); 运营删的那条恰好是尾巴的一部分, 照旧 source_removed
    assert kinds_of([row("p_note5", 1, "素人", "大号"), row("p_note5", 2, "素人", "白色"), row("p_note5", 3, "素人", "好用"),
                     row("p_note5", 4, "素人", "号")],
                    "p_note5", "【帖主回复】规格：大号\n【帖主回复】颜色|白色\n【素人评论】好用") \
        == {"p_note5_c1": "parser_change", "p_note5_c2": "parser_change", "p_note5_c4": "source_removed"}
    # D-085 本来就认的标签 (【贴主回复】规格：大号) 两种解析一样: 运营删掉的素人「大号」不是切法变了 (Codex #443 第四轮)
    assert kinds_of([row("p_note6", 1, "贴主", "规格：大号"), row("p_note6", 2, "素人", "大号")],
                    "p_note6", "【贴主回复】规格：大号") == {"p_note6_c2": "source_removed"}
    # 同一篇里素人真说过「看图」、又有一条「【作者带图回】：看图」被旧拆法落成素人: 按条数, 多出来的那条是切法变了
    assert kinds_of([row("p_note7", 1, "素人", "看图"), row("p_note7", 2, "素人", "看图")],
                    "p_note7", "看图\n【作者带图回】：看图") == {"p_note7_c2": "parser_change"}
    # 按条数: 旧解析只出一条素人「大号」, 库里却有两条 → 一条是切法变了, 另一条是运营删的
    assert kinds_of([row("p_note9", 1, "素人", "大号"), row("p_note9", 2, "素人", "大号")],
                    "p_note9", "【帖主回复】规格：大号") == {"p_note9_c1": "parser_change", "p_note9_c2": "source_removed"}
    # 不传 D-241 之前的解析 (老调用形状): 只按正文判, 「看图」判不出来
    lg0: list[dict] = []
    M.write_comments(_FakeSB([row("p_note8", 1, "素人", "看图")]), "p_note8", proj, [("贴主", "看图")],
                     dry_run=True, vanished_log=lg0)
    assert [v["kind"] for v in lg0] == ["source_removed"], lg0
    # main 真的把 D-241 之前的解析传进去了 (不传, 上面这些在生产里一条都不起作用)
    assert "parsed_before_d241=parse_operator_comments(raw, before_d241=True)" in inspect.getsource(M.main)
    # D-241 之前的解析 = D-085 的解析器: 原 6 条 + D-085 用例照旧逐字对得上
    for text, expected in CASES_BASE + CASES_D085:
        assert list(parse_comment_text(text, before_d241=True)) == expected, (text, expected)
    # D-241 的写法在 D-241 之前长什么样 (就是库里现在那些旧行): 不按换人切、认不出的标签留在正文里或被当名字剥掉
    for text, expected in (("【素人评论】这个好用吗 【贴主回复】好用的", [("素人", "这个好用吗 【贴主回复】好用的")]),
                           ("【帖主回复】谢谢姐妹", [("素人", "【帖主回复】谢谢姐妹")]),
                           ("【作者带图回】：看图", [("素人", "看图")]),
                           ("【帖主回复】规格：大号", [("素人", "大号")]),
                           ("【帖主回复】颜色|白色", [("素人", "白色")])):
        assert list(parse_comment_text(text, before_d241=True)) == expected, (text, expected)
    # 「看图」那一行光看正文判不出 (没有标签留下来): 靠 D-241 之前的解析认出 (上面 p_note2_c4)
    assert not M._changed_by_parser("看图", "素人")
    # 只看正文的判法 (整条 note 源被清空时只能这样): 说别人的标签在正文里 → parser_change; 说自己的不算
    assert M._changed_by_parser("【帖主回复】谢谢姐妹", "素人") and M._changed_by_parser("谢谢 【素人评论】不客气", "贴主")
    assert not M._changed_by_parser("【素人回复贴主】我也想知道", "素人")
    assert not M._changed_by_parser("第一句【贴主评论】第二句", "贴主")
    cleared: list[dict] = []
    M.collect_cleared_vanished(None, ["p_note2"], unparseable=set(), vanished_log=cleared,
                               existing_by_note={"p_note2": old[:2] + old[4:5]})
    assert [v["kind"] for v in cleared] == ["parser_change", "parser_change", "source_removed"], cleared
    print("  ✓ D-241 迁移形状: 新的 5 条插入、旧的 6 条一条不删; 角色错了的 4 条旧行记 parser_change (含正文里看不出标签的那条), "
          "运营删的记 source_removed, 没变的一行不动; 整条清空时同样按正文判")


def check_migration_shape_d242() -> None:
    """D-243: 只有标签那行的下一条、行首批注那行, 库里是 D-241 之前的解析器写的素人行 → 同一个比法记 parser_change。"""
    note, proj = "p_note10", "p"
    src = ("【贴主回复】\n会算账！\n大字报+【贴主评论】谢谢\n求链接【贴主回复】主页有\n【大字报➕贴主评论】\n等短信的时候")
    before = list(parse_comment_text(src, before_d241=True))
    assert before == [("素人", "会算账！"), ("素人", "大字报+【贴主评论】谢谢"), ("素人", "求链接【贴主回复】主页有"),
                      ("素人", "【大字报➕贴主评论】"), ("素人", "等短信的时候")], before
    parsed = list(parse_comment_text(src))
    assert parsed == [("贴主", "会算账！"), ("贴主", "谢谢"), ("素人", "求链接【贴主回复】主页有"), ("贴主", "等短信的时候")], parsed
    old = [{"comment_id": f"{note}_c{i}", "content": c, "comment_role": r, "comment_order": i}
           for i, (r, c) in enumerate(before + [("素人", "运营后来删掉的一条")], start=1)]
    sb = _FakeSB(old)
    runs = []
    for dry in (False, True):          # 第一次同步, 和新行插完之后再 dry-run 出名单: 分类必须一样
        log: list[dict] = []
        n = M.write_comments(sb, note, proj, parsed, dry_run=dry, vanished_log=log, parsed_before_d241=before)
        runs.append((n, {v["comment_id"]: v["kind"] for v in log}))
    assert runs[0][0] == 3 and runs[1][0] == 0, runs
    assert runs[0][1] == runs[1][1] == {f"{note}_c1": "parser_change", f"{note}_c2": "parser_change",
                                        f"{note}_c4": "parser_change", f"{note}_c5": "parser_change",
                                        f"{note}_c6": "source_removed"}, runs
    assert len(sb.rows) == 9, "旧行一条都不该删"
    # 反证: 只看正文 (不传 D-241 之前的解析), 正文里没留标签的「会算账！」「等短信的时候」判不出来
    assert not M._changed_by_parser("会算账！", "素人") and not M._changed_by_parser("等短信的时候", "素人")
    print("  ✓ D-243 迁移形状: 新的 3 条插入、旧的 6 条一条不删; 只有标签那行的下一条、行首批注那行、标签那行本身记 parser_change,"
          " 运营删的记 source_removed, 不像批注的那行不动; 插完之后再 dry-run 分类一样")


class _FilterSB(_FakeSB):
    """select 时按 eq 过滤 (对账要按 project 查、按 note 取已有行)。"""

    def select(self, *a):
        self._eq = None
        return super().select(*a)

    def execute(self):
        if self._op == "select" and self._eq is not None:
            k, v = self._eq
            keep, self.rows = self.rows, [r for r in self.rows if r.get(k) == v]
            try:
                return super().execute()
            finally:
                self.rows = keep
        return super().execute()


def check_cleared_notes_in_vanished() -> None:
    """整条 note 被清空 / 新切法下整条解析不出来: 它的每一条已入库评论都要进 vanished 名单 (codex review on #161)。"""
    rows = [
        {"comment_id": "p_a_c1", "note_id": "p_a", "project_id": "p", "content": "还在源里的一条", "comment_role": "素人", "comment_order": 1},
        {"comment_id": "p_b_c1", "note_id": "p_b", "project_id": "p", "content": "运营清空了源", "comment_role": "素人", "comment_order": 1},
        {"comment_id": "p_b_c2", "note_id": "p_b", "project_id": "p", "content": "【贴主回复】带标签的旧行", "comment_role": "素人", "comment_order": 2},
        {"comment_id": "p_c_c1", "note_id": "p_c", "project_id": "p", "content": "源还在但解析不出来", "comment_role": "素人", "comment_order": 1},
        {"comment_id": "q_x_c1", "note_id": "q_x", "project_id": "q", "content": "别的项目", "comment_role": "素人", "comment_order": 1},
    ]
    sb = _FilterSB(rows)
    log: list[dict] = []
    M.collect_cleared_vanished(sb, ["p_b", "p_c"], unparseable={"p_c"}, vanished_log=log)
    got = {(v["comment_id"], v["kind"], v["note_cleared"]) for v in log}
    assert got == {("p_b_c1", "source_removed", "source_empty"), ("p_b_c2", "parser_change", "source_empty"),
                   ("p_c_c1", "source_removed", "unparseable")}, got
    assert len(sb.rows) == 5, "只收集, 一行都不删"
    print("  ✓ 整条清空 / 整条解析不出来的 note: 每条已入库评论都进 vanished 名单 (带 note_cleared), 别的 note 不混进来, 不删")


def check_commenter_codes_not_comments() -> None:
    """「随贴评论素人」是素人编号, 不是评论 (列体检 2026-11-25 §3a #1)。按需项目的旧快照里还有 _comment_text_persona:
    评论同步不能再把它拼进来解析 (以前带字母的编号成了 29 条假评论)。"""
    raw = {"_comment_text": "1. 用户A: 好用\n2. 用户B: 回购了", "_comment_text_persona": "12a"}
    assert M.parse_operator_comments(raw) == [("素人", "好用"), ("素人", "回购了")], M.parse_operator_comments(raw)
    assert not M.has_operator_comment_text({"_comment_text_persona": "12a"}), "只有素人编号的篇不该进评论同步"
    assert not M.has_operator_comment_text({"_commenter_codes": ["12a"]}), "新键也不是评论"
    assert M.has_operator_comment_text({"_comment_text": "好用"})
    # 反证: 按以前的拼法, 编号就成了一条「素人」评论 —— 用例真的依赖不拼
    old = list(parse_comment_text("\n".join([raw["_comment_text"], raw["_comment_text_persona"]])))
    assert ("素人", "12a") in old, old
    # 纯数字的编号以前被当成编号残片丢掉 (所以只有带字母的成了假评论)
    assert list(parse_comment_text("12")) == []
    # 楼层重建 (annotate_comment_threading) 也只认 _comment_text: 只有旧键 _comment_text_persona 的篇不进候选
    import annotate_comment_threading as T

    class _Q:
        def __getattr__(self, _n):
            return self

        def __call__(self, *_a, **_k):
            return self
    notes = [{"note_id": "p", "raw_content": "", "raw_extra": {"_comment_text_persona": "12a"}},
             {"note_id": "t", "raw_content": "", "raw_extra": {"_comment_text": "1. 用户A: 好用", "_comment_text_persona": "12a"}}]
    calls: list = []

    def fake_fetch(q, order_by=None, **_k):
        calls.append(order_by)
        if len(calls) == 1:
            return [dict(n) for n in notes]
        return [{"comment_id": "x_c1", "content": "好用", "comment_role": "素人", "comment_order": 1, "parent_comment_id": None}]
    saved = T.fetch_all_pages
    T.fetch_all_pages = fake_fetch
    try:
        got = T.fetch_notes_with_pending_threading(_Q(), "P", reannotate=False, limit=0)
    finally:
        T.fetch_all_pages = saved
    assert [(r["note_id"], r["_raw_comment_block"]) for r in got] == [("t", "1. 用户A: 好用")], \
        f"楼层重建不该拿素人编号当评论原文: {[(r['note_id'], r.get('_raw_comment_block')) for r in got]}"
    print("  ✓ 随贴评论素人 (素人编号) 不进评论: 评论同步和楼层重建都只认 _comment_text; 按旧拼法会多出一条「12a」(反证)")


def main() -> int:
    check_cases()
    check_migration_shape()
    check_migration_shape_d241()
    check_migration_shape_d242()
    check_cleared_notes_in_vanished()
    check_commenter_codes_not_comments()
    print("✓ 评论解析器 (原 6 条 + D-085 + D-241 + D-243): 全过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
