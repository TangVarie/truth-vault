"""librarian/tiers.py — 新项目先借同品类的底子, 自己的卡多了底子退场; 别的客户的卡只借结构、不借原文 (D-191, owner 12-01)。

owner 12-01 原话: 「允许，只借结构、不借原文，反正我们尽量加速一个新项目的成熟速度，从一个有基础的地方去发展出属于自己项目的特色，
既不要每次从零开始也不要每个项目都长成一样没有自己的特点」。这里做三件事, 都在馆员 (TV) 这一头, 写作台的 brief 一个键都不加:

一、认品类 (resolve_category): map > card (预留) > own > ext > word > none, 每一步都是「恰好一个品类才算, 否则这一步没有」;
  「其他」在哪一步都不算品类 (NO_TIER: 拿它分层, 同品类的 12 个位子就给了一堆互不相干的卡)。
  · map: brief.project_id → autowriter.tv_project_map → truth_vault.projects.category (两张表由下面的后台读数读, 10 分钟一次)。
  · card: 【预留的口子, 今天恒为 None】写作台的「项目情境卡」(背景 / 信息 / 内容 / 调性 / 红线 / 品类) 落地之后, 品类从卡上来,
    排在 map 后面、own 前面 (见 _context_card_category)。
  · own: 书架上本品牌的卡都是同一个品类。哪些卡算本品牌 (own_brands): 有映射的项目 = 卡的品牌和映射到的 TV 项目的品牌是同一个词
    (书架卡的品牌就是它 TV 项目的品牌, 12-01 只读: 334 张 0 张不一样); 没映射的 = 卡的品牌出现在 brief 的品牌 / 项目名里
    (短拉丁词按词边界, 同 X._term_regex; 和老预筛的同品牌 +3 一个口径)。评审 12-01: 后一条是包含关系, 项目名里提到别的客户
    (「新牌对标乙牌」) 或者品牌是别的客户品牌的加长版 (「乙牌课堂」) 时会把别的客户的卡认成本品牌、原文整段借出去 ——
    有映射就不靠它。没映射的项目只剩这条 (W-69 ② 建 TV 项目 + tv-map add 之后就有映射了)。
  · ext: brief 的品牌 / 项目名对上的外部品类 (external_shelf_v1.json 的 categories), 每一个都经 internal_category 换成 TV 的品类词,
    全部换得出来、而且只换出一个品类才算 (配置顺序不算数)。
  · word: 项目级文本里只出现一个受控词表的品类词 —— 老的 +2 那条信号, 留作兜底。
  · none: 认不出 → 预筛和以前一字不差。

二、预筛分层 (shortlist_tiered): 本品牌卡 n_own 张时, 同品类 (公司别的客户) 的卡至多 q = max(0, SAME_BASE - n_own) 张。
  rank 前 KEEP 张照旧无条件在 → 本品牌的卡全进 → 同品类的卡补到 q 张 (先「细分品类」, 再人群词, 再 rank) → 剩下的位子按
  (人群词, rank) 从【不是同品类】的卡里补, 不够了才轮到多出来的同品类卡。q == 0 (本品牌卡 ≥ 12 张)、品类认不出、或者开关关着
  → 原样走老的预筛 (调用方传进来的 legacy), 和今天一个字节都不差 —— 构造上就一样, 不是碰巧一样。

三、只借结构 (structure_only / strip_row / clean_note 那两条): 回给消费方的【不是本品牌的内部卡】一律:
  · excerpt = None (不借原文);
  · 四个结构字段 (钩子 / 结构 / 为何有效 / 可借手法) 里: 和这张卡原文 (raw_excerpt) 逐字相同的 ≥10 字的一段 → 「…」;
    引号 (「」“”『』和成对的 ") 里 ≥8 字的一段 → 「…」; 词表里的品牌 / 产品名 → 某品牌 / 某产品 (mask; 本品牌的名字里含着
    别的客户的名字时 —— 「乙牌课堂」⊃「乙牌」—— 本品牌那一段整段不动, 见 Lex)。
  · 两句批注 (馆员写的) 同上, 而且比的原文不止这张卡的: 这次给馆员看的那一摞 (预筛 + 外部卡) 里【每一张】不是本品牌的内部卡的
    原文都比 (Ctx.foreign) —— 馆员看得到别的卡的摘要, 可能抄进另一张卡 (包括本品牌的卡、外部卡) 的批注里 (评审 12-01)。
    冷路径整句丢 (clean_note); 回包时 (缓存行) 切掉那一段。
  · 词表 (lexicon): TV 项目的品牌 + 产品 (产品按 ，,、/；;+&|（）() 和空白拆开, 留 2 个字以上的)、外部书架登记的品牌、mask_terms、
    书架上卡的品牌; 受控词表里的品类词和不到 2 个字的词不进; 这次项目自己的品牌 / 产品不遮。词表【不冻结】、不进缓存键
    (新客户进来当天就遮上), /health select.tiers 报词数和摘要。
  · 本品牌的卡: excerpt 和四个字段原样; 批注里别的客户的原文 / 名字照样切 / 遮 (部署前 / 回滚命中的缓存行的批注没过滤过);
    缺 rel / category / provenance / structure_only 就补上 (内容不动)。外部参考卡 (D-140 那条路) 回包时原样不动。
  「是不是本品牌」在回包那一刻按内存里的书架现算 (source_note_id → 卡的品牌, 对 own_brands), 不信缓存行里写的 rel:
  不在书架上的卡算别的客户 (fail closed)。所以开关关掉 (回滚) 命中部署前的缓存行时, 本品牌的卡照样带原文, 别人的照样不带。
  这一步自己出错 → 每一行内部卡都拿掉原文、四个字段和批注照样切 / 遮 (再出错就把那几个字段整个拿掉)。
  只借结构不设开关 (owner 的规矩, 同投流那一句: 合并就生效); 回滚它只能 git revert。

开关 LIBRARIAN_CATEGORY_TIERS (默认开; 0 / false / no / off 关): 只管一和二和 prompt 的样子 (卡头的关系标签、遮过的摘要、任务说明多的
三句) 和版本串后缀 :ct{TIERS_REV}.{src}.{q}.{sha6}。关着: 预筛、版本串、缓存键、prompt 和部署前一字不差; 三照常。

后台读数 (同 core 里出处帖已删 / 投流那两个读数的写法): truth_vault.projects 和 autowriter.tv_project_map 两张小表, 借阅一进来就
让它在后台线程里读 (kick), 认品类之前最多等到这次读开始后的 READ_WAIT_S 秒 (snapshot); 读成了 10 分钟不重读, 有一张读失败 60 秒后
重读, 失败的那张沿用上一次读成的; 从来没读成过 → map 那一步跳过、词表少了 TV 项目的产品名 (书架和配置里的品牌照遮)。
网络请求从不在锁里做, 绝不往借阅里抛。

D-038 §6.1 的边界: 品类分层是结构性的排序和名额 (和档位过滤一样), internal_category 只是两套品类词表的对齐; 挑哪几张还是模型推理。
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import threading
import time
from typing import Any, NamedTuple, Optional

from . import external as X

logger = logging.getLogger("flywheel_librarian")

TIERS_REV = 1                 # 规则一改 (名额、顺序、遮挡规则、认品类的步骤) 就升: 版本串跟着换, W-62 窗口里算部署日
SAME_BASE = 12                # 本品牌一张卡都没有时同品类的名额; 每多一张本品牌的卡少一个
TIERS_ENV = "LIBRARIAN_CATEGORY_TIERS"
TIERS_DEFAULT = True

# 受控词表 v0.2 的 category (schemas/controlled_vocab_v0_2.json, DB CHECK 在 notes_v1_2.sql); check_external_shelf.py 钉着两边一致。
CATEGORY_VOCAB = ("处方药", "OTC药", "保健品", "医疗器械", "美妆", "个护", "酒类", "食品饮料", "母婴", "3C数码", "家居家电",
                  "服饰鞋包", "教育", "其他")
_VOCAB = frozenset(CATEGORY_VOCAB)
_VOCAB_LOWER = frozenset(v.lower() for v in CATEGORY_VOCAB)
# 「其他」在哪一步都不算认出了品类: 项目文本里它是个常用词; 映射 / 本品牌的卡 / 对齐表给出「其他」也说明不了同品类 —— 拿它分层,
# 同品类的 12 个位子就给了一堆互不相干的「其他」卡 (评审 12-01; 那天 0 个 TV 项目是「其他」)。
NO_TIER = frozenset({"其他"})
_TIERABLE = _VOCAB - NO_TIER
SOURCES = ("map", "card", "own", "ext", "word", "none")

REL_OWN, REL_SAME, REL_OTHER = "own", "same", "other"
LABEL = {REL_OWN: "本品牌", REL_SAME: "同品类", REL_OTHER: "别的品类"}
LABEL_UNKNOWN = "别的客户"               # 这次品类认不出: 说不清是不是同品类, 不说「别的品类」
# 回给消费方的出处说明: 固定的几句、不带品牌, 写作台的模型可以照着跟写手说
PROVENANCE = {
    REL_OWN: "本品牌自己的帖",
    REL_SAME: "同品类·公司别的客户的帖·只借结构，不提品牌",
    REL_OTHER: "别的品类·公司别的客户的帖·只借可迁移的手法",
    "unknown": "公司别的客户的帖·只借可迁移的手法",
    "external": "外部·别家同品类的帖·只借结构，不提品牌",
}
STRUCT_FIELDS = ("hook_type", "structure", "why_it_worked", "transferable_tactic")
NOTE_FIELDS = ("why_relevant", "borrow_what")
QUOTE_MIN = 8                 # 引号里 ≥8 字的一段算原句
VERBATIM_MIN = 10             # 和原文逐字相同的 ≥10 字算原句
CUT = "「…」"
# 产品那一格常写几样: 「甲款，乙款」「甲款；乙款」「甲 + 乙」「甲款（乙款）」「甲Pro XQ9 套装」。评审 12-01: 只按 ，,、/ 拆时
# 「乐享Pro；XQ9 套装」整个当一个词, 哪儿都对不上, 两个名字都没遮 (19 个 TV 项目里 3 个产品格有别的分隔符、4 个有空格)。
_PRODUCT_SPLIT = re.compile(r"[，,、/／；;+＋&＆|｜（）()\s]+")
_PAIRED_QUOTES = re.compile(r"「([^「」\n]*)」|“([^“”\n]*)”|『([^『』\n]*)』")
_WS = re.compile(r"\s+")
_SEP = "\x00"                 # 比对用的原文串里几段之间的隔断 (比对的字里没有它, 跨不过去)

READ_TTL_S = 600.0            # 读成之后多久不重读
READ_RETRY_S = 60.0           # 有一张读失败之后多久重读
READ_WAIT_S = 4.0             # 认品类之前最多等一次在读的多久 (从那次读开始算)
READ_ROWS = 1000              # 两张表都是人工维护的几十行; 读满一页就是出事了, 记一笔、用读到的
_READS = (
    # (名字, schema, 表, 取哪几列)
    ("projects", "truth_vault", "projects", "project_id, brand, product, category"),
    ("maps", "autowriter", "tv_project_map", "tv_project_id, project_id"),
)
# 进程内计数, /health 回显 (重启清零): 只有布尔、整数和 None, 不带品牌、品类词、项目 id。
STATS: dict = {"read_ok": None, "read_errors": 0, "errors": 0, "src": {s: 0 for s in SOURCES}, "base_stage": 0,
               "lent": {REL_OWN: 0, REL_SAME: 0, REL_OTHER: 0}, "withheld": 0, "notes_dropped": 0}
# at = 上次开始读的时刻, next = 这个时刻之前不重读 (都是 _clock); projects / maps = 上次读成的行 (None = 从没读成过);
# thread = 正在读的线程, started = 它开始的时刻 (time.monotonic), late = 已经有借阅没等到的那个线程 (一次读只记一笔);
# lex = 最近一次借阅算出的整张词表 (词数和摘要给 /health)。
_STATE: dict = {"at": None, "next": None, "projects": None, "maps": None, "thread": None, "started": 0.0, "late": None,
                "lex": None}
_LOCK = threading.Lock()      # 只护着上面两个 dict 的读写, 从不在里面做网络请求


def _clock() -> float:        # 10 分钟那个钟; 检查脚本会换掉它
    return time.monotonic()


def enabled() -> bool:
    """品类分层开没开。代码默认开; LIBRARIAN_CATEGORY_TIERS 设成 0 / false / no / off 才关 (只关分层, 只借结构照常)。"""
    raw = (os.environ.get(TIERS_ENV) or "").strip().lower()
    if not raw:
        return TIERS_DEFAULT
    return raw not in ("0", "false", "no", "off")


def same_quota(n_own: int) -> int:
    """同品类卡的名额: 本品牌一张都没有 12 张, 每多一张少一张, 12 张起 0 (这时预筛和以前一字不差)。"""
    return max(0, SAME_BASE - max(0, int(n_own)))


# ── 后台读数 ──────────────────────────────────────────────────────────────────
class Snap(NamedTuple):
    projects: Optional[tuple]   # truth_vault.projects 的行; None = 从没读成过
    maps: Optional[tuple]       # autowriter.tv_project_map 的行; None = 从没读成过


def _read_source(sb, schema: str, table: str, cols: str) -> list:
    """一张小表整张读回来。出错直接抛, 调用方兜。"""
    rows = (sb.schema(schema).table(table).select(cols).limit(READ_ROWS).execute()).data or []
    if len(rows) >= READ_ROWS:
        logger.warning("品类分层: %s.%s 读满了 %d 行, 用读到的这些", schema, table, READ_ROWS)
    return [r for r in rows if isinstance(r, dict)]


def _refresh(sb) -> None:
    """读一次那两张表 (在后台线程里跑, 不拿锁), 读完在锁里一次写回。哪一张失败就不动它上一次读成的那份。不抛。"""
    got: dict = {}
    failed = 0
    for name, schema, table, cols in _READS:
        try:
            got[name] = tuple(_read_source(sb, schema, table, cols))
        except Exception as exc:  # noqa: BLE001 — 表不在、权限、网络、超时: 都不许挡住借阅
            failed += 1
            logger.warning("品类分层: 读 %s.%s 失败 (%s), %s", schema, table, type(exc).__name__,
                           "沿用上一次读到的" if _STATE[name] is not None else "这一张现在当没有")
    with _LOCK:
        now = _clock()
        for name, rows in got.items():
            _STATE[name] = rows
        STATS["read_errors"] += failed
        STATS["read_ok"] = not failed
        _STATE["next"] = now + (READ_RETRY_S if failed else READ_TTL_S)
        _STATE["thread"] = None


def kick(sb) -> None:
    """到点了 (从没读过 / 读成过了 10 分钟 / 上次失败过了 60 秒) 而且没有一次正在读 → 起一个后台线程去读。不等、不抛。"""
    try:
        with _LOCK:
            now = _clock()
            t = _STATE["thread"]
            if (t is not None and t.is_alive()) or (_STATE["next"] is not None and now < _STATE["next"]):
                return
            t = threading.Thread(target=_refresh, args=(sb,), name="librarian-tiers", daemon=True)
            _STATE.update(thread=t, at=now, started=time.monotonic())
            try:
                t.start()       # 线程读完才拿这把锁写回, 这里拿着锁起它不会卡住
            except RuntimeError:  # 起不了线程: 当一次读失败, 60 秒后再试
                _STATE.update(thread=None, next=now + READ_RETRY_S)
                STATS["read_errors"] += 1
                STATS["read_ok"] = False
    except Exception:  # noqa: BLE001
        logger.warning("品类分层: 起读数线程出错, 这次不读", exc_info=True)


def snapshot(sb) -> Snap:
    """认品类要用的那两张表。到点就让它读 (kick); 有一次正在读就等它, 最多等到它开始后的 READ_WAIT_S 秒, 等不到用手上那份
    (记一笔, 线程读完自己写回)。不抛。"""
    kick(sb)
    with _LOCK:
        t, started = _STATE["thread"], _STATE["started"]
    if t is not None:
        t.join(max(0.0, READ_WAIT_S - (time.monotonic() - started)))
    with _LOCK:
        if t is not None and _STATE["thread"] is t and _STATE["late"] is not t:   # 还在读: 这次用手上那份
            _STATE["late"] = t
            STATS["read_errors"] += 1
            STATS["read_ok"] = False
            logger.warning("品类分层: 这次读超过 %.0f 秒还没回来, 先用手上那份", READ_WAIT_S)
        return Snap(_STATE["projects"], _STATE["maps"])


# ── 本品牌 / 同品类 / 别的品类 ────────────────────────────────────────────────────
def brand_text(brief: dict) -> str:
    """brief 的品牌 + 项目名, 小写 (和老预筛的同品牌 +3、外部书架的 categories_for 看的是同一段)。"""
    return " ".join(str(brief.get(k) or "") for k in ("brand", "project_name")).strip().lower()


def _key(card: Optional[dict]) -> str:
    """卡的品牌, 去空白、小写; 没写 / 不是字符串 → 空串 (没写品牌的卡不算任何一个品牌)。"""
    b = (card or {}).get("brand")
    return b.strip().lower() if isinstance(b, str) else ""


def is_own_brand(brand: Any, text: str) -> bool:
    """卡的品牌出现在 brief 的品牌 / 项目名里 = 本品牌 (没映射的项目用这条)。短拉丁品牌 (≤3 个字母数字) 两边不许紧挨着字母数字
    (X._term_regex)。"""
    b = brand.strip() if isinstance(brand, str) else ""
    return bool(b and text and re.search(X._term_regex(b), text, flags=re.I))


def mapped_brands(brief: dict, snap: "Snap") -> Optional[tuple]:
    """写作台项目映射到的 TV 项目的品牌 (去空白)。没映射 / 那两张表没读成过 / 映射到的 TV 项目不在项目表里或没写品牌 → None。"""
    pid = str(brief.get("project_id") or "")
    if not pid or snap.maps is None or snap.projects is None:
        return None
    tv_ids = {str(m.get("tv_project_id")) for m in snap.maps if str(m.get("project_id") or "") == pid}
    brands = {p["brand"].strip() for p in snap.projects
              if str(p.get("project_id")) in tv_ids and isinstance(p.get("brand"), str) and p["brand"].strip()}
    return tuple(sorted(brands)) or None


def own_brands(cards: list, text: str, mapped: Optional[tuple]) -> frozenset:
    """书架上算本品牌的品牌 (小写)。有映射: 卡的品牌和映射到的 TV 项目的品牌是同一个词 (X._same_term, 不是包含) —— brief 的品牌 /
    项目名里提到谁都不算; 没映射: 卡的品牌出现在 brief 的品牌 / 项目名里 (is_own_brand, 和老预筛的同品牌 +3 一个口径)。"""
    if mapped:
        return frozenset(_key(c) for c in cards
                         if _key(c) and any(X._same_term(c["brand"].strip(), b) for b in mapped))
    return frozenset(_key(c) for c in cards if _key(c) and is_own_brand(c.get("brand"), text))


class Hay(str):
    """比对原句用的一串 (hay() 造): 几段原文各一份原样、一份空白压成一个空格的, 中间用 _SEP 隔开。"""
    __slots__ = ()


def hay(*raws: Any) -> Hay:
    """几段原文 (字符串; 已经是 Hay 的原样并进来; 别的跳过) → 一个 Hay。"""
    parts: list = []
    for r in raws:
        if isinstance(r, Hay):
            if r:
                parts.append(str(r))
        elif isinstance(r, str) and r:
            r = r.replace(_SEP, "")
            parts.append(r)
            n = _WS.sub(" ", r)
            if n != r:
                parts.append(n)
    return Hay(_SEP.join(parts))


class Ctx(NamedTuple):
    """一次借阅的分层上下文 (context() 算, with_shown() 补 foreign; 回包时 structure_only 也用它)。"""
    on: bool                  # 开关 (只管预筛 / prompt / 版本串)
    category: Optional[str]   # 认出来的 TV 品类词; None = 认不出
    src: str                  # 哪一步认出来的 (SOURCES 之一)
    n_own: int                # 书架上本品牌的卡几张 (筛过已删 / 回流闸之后的书架)
    q: int                    # 同品类的名额 (same_quota)
    fine: frozenset           # 外部书架上和这个项目登记在同一个外部品类的品牌 (小写): 同品类里先放它们的卡
    text: str                 # brief_text: 品牌 + 项目名, 小写
    own: frozenset            # 书架上算本品牌的品牌 (小写; own_brands)
    lex: tuple                # 这次要遮的词 [{t, k}] (本品牌自己的词已经去掉)
    shelf: dict               # source_note_id → 书架上的卡 (回包时现算 rel、拿原文比对)
    foreign: Hay = Hay()      # 这次给馆员看的那一摞里不是本品牌的内部卡的原文 (批注拿它比; with_shown 填)


def relation(card: Optional[dict], ctx: Ctx) -> str:
    """书架上的一张内部卡和这次写作的项目是什么关系。不在书架上 (None) → other (fail closed)。"""
    if card is None:
        return REL_OTHER
    if _key(card) and _key(card) in ctx.own:
        return REL_OWN
    if ctx.category and card.get("category") == ctx.category:
        return REL_SAME
    return REL_OTHER


def label(card: dict, ctx: Ctx) -> str:
    """prompt 卡头上代替品牌的那一格。"""
    rel = relation(card, ctx)
    return LABEL_UNKNOWN if rel == REL_OTHER and not ctx.category else LABEL[rel]


def provenance(rel: str, ctx: Ctx) -> str:
    return PROVENANCE["unknown"] if rel == REL_OTHER and not ctx.category else PROVENANCE[rel]


def _matches(a: str, b: str) -> bool:
    """两个品牌写法互相包含 (按 X._term_regex, 不分大小写): 「甲牌」和「甲牌集团」算同一家。"""
    return bool(a and b and (re.search(X._term_regex(a), b, flags=re.I) or re.search(X._term_regex(b), a, flags=re.I)))


def _context_card_category(brief: dict, snap: Snap) -> Optional[str]:
    """【预留】写作台的「项目情境卡」(背景 / 信息 / 内容 / 调性 / 红线 / 品类; 简化的三省六部那张卡) 落地之后, 品类从这里来:
    排在 map 后面 (人工维护的映射最可信)、own 前面 (新项目往往还没有自己的卡)。今天没有这张卡, 一律 None。
    接进来时: ① 只认受控词表里的词 (resolve_category 会再核一遍); ② brief 契约要不要加键另议 (加进 _PROJECT_FIELDS 会进
    brief 摘要、冲掉所有项目的缓存, 要特别处理); ③ 这是一次分层规则的改动: 升 TIERS_REV, 记部署日。"""
    return None


def resolve_category(brief: dict, cards: list, snap: Snap, cfg: Optional[dict], own: frozenset,
                     project_text: str = "") -> tuple:
    """(TV 品类词, 来源)。每一步恰好一个品类、而且不是「其他」(NO_TIER) 才算, 否则看下一步; 都没有 → (None, "none")。"""
    pid = str(brief.get("project_id") or "")
    if pid and snap.maps is not None and snap.projects is not None:
        tv_ids = {str(m.get("tv_project_id")) for m in snap.maps if str(m.get("project_id") or "") == pid}
        cats = {p.get("category") for p in snap.projects if str(p.get("project_id")) in tv_ids and p.get("category")}
        if tv_ids and len(cats) == 1 and cats <= _TIERABLE:
            return next(iter(cats)), "map"
    card_cat = _context_card_category(brief, snap)
    if card_cat in _TIERABLE:
        return card_cat, "card"
    cats = {c.get("category") for c in cards
            if not X.is_external(c) and _key(c) and _key(c) in own and c.get("category")}
    if len(cats) == 1 and cats <= _TIERABLE:
        return next(iter(cats)), "own"
    if cfg:
        aliases = X.internal_categories_for(brief, cfg)
        if aliases and all(a in _TIERABLE for a in aliases) and len(set(aliases)) == 1:
            return aliases[0], "ext"
    words = [v for v in CATEGORY_VOCAB if v in _TIERABLE and v.lower() in (project_text or "")]
    if len(words) == 1:
        return words[0], "word"
    return None, "none"


# ── 词表 ─────────────────────────────────────────────────────────────────────
class Lex(tuple):
    """这次要遮的词 [{t, k}] (就是个元组), 外加 protect: 认出来是这个项目自己的品牌 / 产品的词。评审 12-08 (TV#334): 本品牌的
    名字里含着别的客户的名字 (「乙牌课堂」⊃「乙牌」) 时, 只把本品牌的词从词表里去掉不够 —— 别家的「乙牌」照样在「乙牌课堂」里
    匹配上, 提到自己产品的批注整句丢、自己的名字被遮掉半截。扫别家的词时, 整段落在本品牌的词里的命中不算; 盖过本品牌词的
    更长的别家词 (本品牌「乙牌」、别家「乙牌课堂」) 照遮。protect 为空时 names_term / mask 和以前一个字节都不差。"""
    protect: tuple = ()

    def __new__(cls, items: Any = (), protect: Any = ()):
        obj = super().__new__(cls, items)
        obj.protect = tuple(dict.fromkeys(t.strip() for t in protect or () if isinstance(t, str) and len(t.strip()) >= 2))
        return obj


def _alt(terms: list) -> "re.Pattern":
    """几个词编成一个匹配式, 长的先 (同 X.apply_mask: 同一个位置上取最长的)。"""
    return re.compile("|".join(f"({X._term_regex(t)})" for t in terms), flags=re.I)


def _foreign_hits(text: str, lex: Lex) -> list:
    """别家的词在 text 里的命中 [(起, 止, k)]: 同 X.apply_mask 的口径 (长的先、从左往右、不重叠, 同一个词后来的 k 盖前面的);
    整段落在本品牌词的命中里的不算, 这时从它的下一个字接着找 (免得跳过一段和本品牌词只重了半截的别家词)。"""
    ents: list = []
    for it in lex:
        for e in ents:
            if X._same_term(e[0], it["t"]):
                e[1] = it["k"]
                break
        else:
            ents.append([it["t"], it["k"]])
    if not ents or not text:
        return []
    ents.sort(key=lambda e: len(e[0]), reverse=True)
    rx = _alt([t for t, _ in ents])
    own = sorted(lex.protect, key=len, reverse=True)
    spans = [m.span() for m in _alt(own).finditer(text)] if own else []
    hits, pos = [], 0
    while True:
        m = rx.search(text, pos)
        if m is None:
            return hits
        s, e = m.span()
        if any(a <= s and e <= b for a, b in spans):
            pos = s + 1
            continue
        hits.append((s, e, ents[m.lastindex - 1][1]))
        pos = e if e > s else s + 1


def mask(text: Any, lex: tuple) -> Any:
    """词表里别家的品牌 / 产品名 → 某品牌 / 某产品。没有 protect (Lex 以外的元组、或者没认出本品牌的词) 就是 X.apply_mask。"""
    if not lex or not isinstance(text, str) or not text:
        return text
    if not getattr(lex, "protect", ()):
        return X.apply_mask(text, list(lex), None)
    out, last = [], 0
    for s, e, k in _foreign_hits(text, lex):
        out.append(text[last:s])
        out.append(X.MASK_BY_KIND.get(k, X.MASK_BY_KIND["品牌"]))
        last = e
    out.append(text[last:])
    return "".join(out)


def full_lexicon(snap: Snap, cfg: Optional[dict], cards: list) -> list:
    """整张词表 [{t, k, o}] (o = 这个词属于哪些 TV 项目, 元组; 不知道是空元组)。先进来的写法留下 (X._same_term 去重), 后来的
    同一个词只把它的 TV 项目并进 o (评审 12-08: 两个项目写了同一个产品, 只留第一个, 映射到第二个的项目会把自己的产品当别家的遮掉)。"""
    out: list = []

    def put(t: Any, k: str, o: Optional[str]) -> None:
        t = t.strip() if isinstance(t, str) else ""
        if len(t) < 2 or "\n" in t or t.lower() in _VOCAB_LOWER:
            return
        for e in out:
            if X._same_term(t, e["t"]):
                if o is not None and o not in e["o"]:
                    e["o"] += (o,)
                return
        out.append({"t": t, "k": k, "o": () if o is None else (o,)})
    for p in snap.projects or ():
        o = str(p.get("project_id") or "") or None
        put(p.get("brand"), "品牌", o)
        for part in _PRODUCT_SPLIT.split(p.get("product") if isinstance(p.get("product"), str) else ""):
            put(part, "产品", o)
    for brands in ((cfg or {}).get("categories") or {}).values():
        for b in brands if isinstance(brands, list) else []:
            put(b, "品牌", None)
    for t in (cfg or {}).get("mask_terms") or []:
        put(t, "品牌", None)
    for c in cards:
        if not X.is_external(c):
            put(c.get("brand"), "品牌", None)
    return out


def request_lexicon(full: list, brief: dict, snap: Snap, own: frozenset, text: str,
                    mapped: Optional[tuple] = None) -> tuple:
    """这次要遮的词: 整张词表去掉这个项目自己的 —— 映射到的 TV 项目的品牌和产品、书架上算本品牌的品牌, 和这几个词是同一个词的
    (配置 / mask_terms 里的写法)。没映射的项目 (mapped is None) 还按老口径去掉: 品牌出现在 brief 品牌 / 项目名里的 TV 项目的词、
    出现在 brief 品牌 / 项目名里的词。有映射就不看 brief 的字 (项目名里提到别的客户, 那个客户的名字照遮; 评审 12-01)。
    回的是 Lex: 本品牌的这几个词记在 protect 上 (评审 12-08, 见 Lex)。"""
    pid = str(brief.get("project_id") or "")
    own_tv = {str(m.get("tv_project_id")) for m in snap.maps or () if pid and str(m.get("project_id") or "") == pid}
    if mapped is None:
        own_tv |= {str(p.get("project_id")) for p in snap.projects or () if is_own_brand(p.get("brand"), text)}
    mine = [e["t"] for e in full if not own_tv.isdisjoint(e["o"])] + list(mapped or ()) + list(own)
    keep = []
    for e in full:
        if not own_tv.isdisjoint(e["o"]) or any(X._same_term(e["t"], m) for m in mine) \
                or (mapped is None and text and re.search(X._term_regex(e["t"]), text, flags=re.I)):
            continue
        keep.append({"t": e["t"], "k": e["k"]})
    return Lex(keep, protect=mine)


def names_term(text: Any, lex: tuple) -> bool:
    """这段字里有没有词表里的词 (拉丁不分大小写, 短拉丁按词边界); 整段落在本品牌词里的不算 (Lex.protect)。"""
    if not isinstance(text, str) or not lex:
        return False
    if getattr(lex, "protect", ()):
        return bool(_foreign_hits(text, lex))
    return any(re.search(X._term_regex(e["t"]), text, flags=re.I) for e in lex)


def _as_hay(raw: Any) -> Hay:
    return raw if isinstance(raw, Hay) else hay(raw)


def shares_verbatim(text: Any, raw: Any) -> bool:
    """这段字和原文 (一段字符串, 或者 hay() 并好的几段) 有没有逐字相同的 ≥VERBATIM_MIN 字 (原文也按空白压成一个空格比一遍)。"""
    if not isinstance(text, str) or len(text) < VERBATIM_MIN:
        return False
    h = _as_hay(raw)
    return bool(h) and any(_SEP not in w and w in h
                           for w in (text[i:i + VERBATIM_MIN] for i in range(len(text) - VERBATIM_MIN + 1)))


def cut_verbatim(text: str, raw: Any) -> str:
    """和原文 (同上) 逐字相同的 ≥VERBATIM_MIN 字一段段换成「…」(从左往右, 每段取到最长)。"""
    h = _as_hay(raw)
    if not h or not isinstance(text, str) or len(text) < VERBATIM_MIN:
        return text
    out, i, n = [], 0, len(text)
    while i < n:
        w = text[i:i + VERBATIM_MIN]
        if len(w) == VERBATIM_MIN and _SEP not in w and w in h:
            j = i + VERBATIM_MIN
            while j < n and text[j] != _SEP and text[i:j + 1] in h:
                j += 1
            out.append(CUT)
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def cut_quotes(text: str) -> str:
    """引号里 ≥QUOTE_MIN 字的一段 (连引号) 换成「…」: 「」“”『』按对; 英文双引号按出现顺序两两配对 (落单的那个不动)。"""
    text = _PAIRED_QUOTES.sub(lambda m: CUT if len(m.group(m.lastindex) or "") >= QUOTE_MIN else m.group(0), text)
    if text.count('"') < 2:
        return text
    parts = text.split('"')
    out = [parts[0]]
    for i in range(1, len(parts)):
        if i % 2 == 1 and i < len(parts) - 1:       # 一对引号里面的那段
            inner = parts[i]
            out.append(CUT if len(inner) >= QUOTE_MIN and "\n" not in inner else f'"{inner}"')
        elif i % 2 == 0:
            out.append(parts[i])
        else:                                       # 落单的最后一个引号
            out.append('"' + parts[i])
    return "".join(out)


def transform(text: Any, raw: Any, lex: tuple) -> Any:
    """一个字段的只借结构: 先切掉和原文逐字相同的段, 再切引号里的长句, 再遮名字。不是字符串原样回。"""
    if not isinstance(text, str) or not text:
        return text
    out = cut_quotes(cut_verbatim(text, raw))
    return mask(out, lex) if lex and out else out


def strip_row(row: dict, raw: Any, lex: tuple, note_raw: Any = None) -> dict:
    """一行不是本品牌的内部卡 → 只借结构的样子 (原地改 row, 也回它)。四个字段只和这张卡的原文 (raw) 比 —— 写作台 card_v 看它们,
    不能跟着这次给馆员看的是哪一摞变; 两句批注和 note_raw 比 (不给就是 raw; 调用方给的是这张卡的原文 + Ctx.foreign)。"""
    row["excerpt"] = None
    for f in STRUCT_FIELDS:
        if f in row:
            row[f] = transform(row[f], raw, lex)
    for f in NOTE_FIELDS:
        if f in row:
            row[f] = transform(row[f], raw if note_raw is None else note_raw, lex)
    return row


def own_notes(row: dict, ctx: "Ctx") -> dict:
    """本品牌的一行回包时: excerpt 和四个字段一个字不动; 两句批注里别的客户的原文 (Ctx.foreign) 切掉、别的客户的名字遮掉 ——
    冷路径的 clean_note 已经整句丢过, 这里管的是部署前 / 回滚命中的缓存行 (那时的批注没过滤过)。不切引号 (本品牌的原句可以引)。
    没变就回原来那个 dict。"""
    new = {}
    for f in NOTE_FIELDS:
        v = row.get(f)
        if isinstance(v, str) and v:
            t = cut_verbatim(v, ctx.foreign)
            t = mask(t, ctx.lex) if ctx.lex and t else t
            if t != v:
                new[f] = t
    return dict(row, **new) if new else row


def annotate(card: dict, ctx: Ctx) -> dict:
    """_enrich 给回包行加的四个键: rel / category / provenance / structure_only。外部卡是 same (别家同品类, D-140 那条路)。"""
    if X.is_external(card):
        return {"rel": REL_SAME, "category": card.get("category"), "provenance": PROVENANCE["external"],
                "structure_only": False}
    rel = relation(card, ctx)
    return {"rel": rel, "category": card.get("category"), "provenance": provenance(rel, ctx),
            "structure_only": rel != REL_OWN}


def note_verdict(text: str, lex: Optional[tuple], raw: Any) -> bool:
    """馆员写的一句批注留不留: 带别的客户的品牌 / 产品名 (lex), 或者和原文 (raw: _enrich 给的是这次给馆员看的那一摞里不是本品牌的
    内部卡的原文, 不管批注挂在哪张卡上) 有逐字相同的 ≥10 字 → 不留。丢掉的记数。"""
    if names_term(text, lex or ()) or shares_verbatim(text, raw):
        with _LOCK:
            STATS["notes_dropped"] += 1
        return False
    return True


def structure_only(selected: Any, ctx: Ctx) -> Any:
    """回包前 (_label_paid 之前; 命中缓存的、新选的走同一个地方) 按书架现算每一行的关系:
    · 外部卡: 原样 (D-140);
    · 本品牌: excerpt 和四个字段原样 —— 只有缓存行写着它不是本品牌时 (卡的品牌后来对上了) 按书架上的卡把原文和四个字段还回去;
      批注过一遍 own_notes; 缺 rel / category / provenance / structure_only 的 (部署前 / 回滚命中的缓存行) 补上;
    · 别的: 复制一份, excerpt 拿掉, 四个字段和批注切原句、遮名字, rel / category / provenance / structure_only 按现算的写。
    不改传进来的行。出错 → 每一行内部卡都按别的客户的卡处理 (_closed: 拿掉原文、切 / 遮; fail closed), 记数。"""
    if not isinstance(selected, list):
        return selected
    try:
        out, lent, withheld = [], {REL_OWN: 0, REL_SAME: 0, REL_OTHER: 0}, 0
        for c in selected:
            if not isinstance(c, dict) or X.is_external(c):
                out.append(c)
                continue
            card = ctx.shelf.get(str(c.get("source_note_id")))
            rel = relation(card, ctx)
            lent[rel] += 1
            if rel == REL_OWN:
                tags = annotate(card, ctx)
                if c.get("structure_only") is True or c.get("rel") not in (None, REL_OWN):
                    excerpt = card.get("raw_excerpt")
                    c = dict(c, **{f: card.get(f) for f in STRUCT_FIELDS},
                             excerpt=excerpt[:X.EXCERPT_CAP] if isinstance(excerpt, str) else excerpt, **tags)
                c = own_notes(c, ctx)
                missing = {k: v for k, v in tags.items() if k not in c}
                out.append(dict(c, **missing) if missing else c)
                continue
            raw = (card.get("raw_excerpt") if card is not None else None) or c.get("excerpt")
            withheld += bool(c.get("excerpt"))        # 回包时还带着原文 (部署前 / 回滚时命中的缓存行), 在这里拿掉
            row = strip_row(dict(c), raw, ctx.lex, hay(raw, ctx.foreign))
            row.update(rel=rel, category=card.get("category") if card is not None else c.get("category"),
                       provenance=provenance(rel, ctx), structure_only=True)
            out.append(row)
        with _LOCK:
            for k, n in lent.items():
                STATS["lent"][k] += n
            STATS["withheld"] += withheld
        return out
    except Exception:  # noqa: BLE001
        logger.exception("只借结构: 回包处理出错, 这次内部卡一律当别的客户的卡 (不带原文、切原句、遮名字)")
        with _LOCK:
            STATS["errors"] += 1
        return [_closed(c, ctx) if isinstance(c, dict) and not X.is_external(c) else c for c in selected]


def _closed(c: dict, ctx: Ctx) -> dict:
    """structure_only 出错时的一行内部卡 (不管是谁的): excerpt 拿掉; 四个字段和批注照别的客户的卡切原句 (和缓存行自己带的原文、
    Ctx.foreign 比)、遮名字; 这也出错 → 那几个字段整个拿掉 (评审 12-01: 只拿掉 excerpt 不算 fail closed)。"""
    row = dict(c, excerpt=None)
    try:
        return strip_row(row, c.get("excerpt"), ctx.lex, hay(c.get("excerpt"), ctx.foreign))
    except Exception:  # noqa: BLE001
        for f in STRUCT_FIELDS + NOTE_FIELDS:
            if f in row:
                row[f] = None
        return row


# ── 一次借阅的上下文 ───────────────────────────────────────────────────────────
def context(sb, brief: dict, cards: list, *, project_text: str = "", path=None, count: bool = True) -> Ctx:
    """认品类、认本品牌 (own_brands: 有映射按映射)、数本品牌的卡、算名额和这次的词表。等后台读数最多 READ_WAIT_S 秒; 绝不抛
    (出错: 品类当认不出, 本品牌用出错之前认出的 (还没读到映射就按 brief 的字), 词表退到书架上别的品牌, 记数)。"""
    on = enabled()
    shelf = {str(c.get("source_note_id")): c for c in cards if isinstance(c, dict)}
    text = brand_text(brief)
    own = own_brands(cards, text, None)
    try:
        snap = snapshot(sb)
        mapped = mapped_brands(brief, snap)
        own = own_brands(cards, text, mapped)
        cfg = X.load_config(path) if path is not None else X.load_config()
        cat, src = resolve_category(brief, cards, snap, cfg, own, project_text)
        fine = frozenset(b.lower() for b in (X.registered_brands_for(brief, cfg) if cfg else []))
        full = full_lexicon(snap, cfg, cards)
        lex = request_lexicon(full, brief, snap, own, text, mapped)
        with _LOCK:
            _STATE["lex"] = tuple((e["t"], e["k"]) for e in full)
    except Exception:  # noqa: BLE001
        logger.warning("品类分层: 算这次的上下文出错, 品类当认不出, 词表只用书架上的品牌", exc_info=True)
        with _LOCK:
            STATS["errors"] += 1
        cat, src, fine = None, "none", frozenset()
        lex = tuple({"t": c["brand"].strip(), "k": "品牌"} for c in cards
                    if _key(c) and _key(c) not in own and len(c["brand"].strip()) >= 2)
    n_own = sum(1 for c in cards if not X.is_external(c) and _key(c) in own)
    q = same_quota(n_own)
    if count:
        with _LOCK:
            STATS["src"][src] += 1
            STATS["base_stage"] += int(q > 0 and cat is not None)
    return Ctx(on, cat, src, n_own, q, fine, text, own, lex, shelf)


def with_shown(ctx: Ctx, shown: list) -> Ctx:
    """预筛完 (shown = 这次给馆员看的那一摞, 含外部卡) 把里面不是本品牌的内部卡的原文并成 Ctx.foreign: 馆员写的批注不管挂在哪张卡上,
    都不许和它们有逐字相同的 ≥10 字 (评审 12-01: 只和批注挂的那张卡比, 抄另一张卡的摘要就漏过去了)。只算这一摞 (馆员只看得到
    这些), 不是整架。绝不抛: 出错就把这一摞里所有内部卡的原文都并进来 (本品牌的也算上, 宁可多丢几句批注)。"""
    try:
        raws = [c.get("raw_excerpt") for c in shown
                if isinstance(c, dict) and not X.is_external(c) and relation(c, ctx) != REL_OWN]
    except Exception:  # noqa: BLE001
        logger.warning("只借结构: 并这一摞的原文出错, 全部内部卡都算进来", exc_info=True)
        raws = [c.get("raw_excerpt") for c in shown or () if isinstance(c, dict) and not c.get("external")]
    return ctx._replace(foreign=hay(*raws))


def suffix(ctx: Ctx) -> Optional[str]:
    """版本串后缀 ct{TIERS_REV}.{src}.{q}.{sha6}; 关着 → None (版本串和以前一字不差)。sha6 摘要品类词、细分品类的品牌和本品牌
    (评审 12-08: 映射改到同品类另一个品牌、本品牌卡数一样时, 不摘本品牌缓存键就不换, 一直拿旧品牌那次的选卡)。"""
    if not ctx.on:
        return None
    sha = hashlib.sha256(f"{ctx.category or ''}\x1f{','.join(sorted(ctx.fine))}\x1f{','.join(sorted(ctx.own))}"
                         .encode("utf-8")).hexdigest()[:6]
    return f"ct{TIERS_REV}.{ctx.src}.{ctx.q}.{sha}"


SUFFIX_RE = re.compile(r":ct(\d+)\.([a-z]+)\.(\d+)\.([0-9a-f]{6})$")   # 夜跑那盏灯从缓存行的 library_version 里解它


# ── 预筛 ─────────────────────────────────────────────────────────────────────
def shortlist_tiered(cards: list, brief: dict, ctx: Optional[Ctx], *, cap: int, keep: int, legacy) -> list:
    """分层预筛 (见文件头第二条)。开关关着 / 品类认不出 / q == 0 → legacy(cards, brief, cap=cap, keep=keep), 一个字节都不差。"""
    if ctx is None or not ctx.on or not ctx.category or ctx.q <= 0:
        return legacy(cards, brief, cap=cap, keep=keep)
    from . import core as C   # 用时再取 (core 在文件顶上 import 了本模块)
    by_rank = sorted(cards, key=C._rank_key)
    if len(by_rank) <= cap:
        return by_rank
    ptext = C._project_text(brief)
    nid = lambda c: str(c.get("source_note_id"))   # noqa: E731
    aud = lambda c: any(t in ptext for t in C._match_tokens(c.get("target_audience")))   # noqa: E731
    fine = lambda c: any(_matches(_key(c), f) for f in ctx.fine)   # noqa: E731
    rel = {nid(c): relation(c, ctx) for c in by_rank}
    chosen: set = set()
    for c in by_rank[:max(0, keep)]:
        chosen.add(nid(c))
    for c in by_rank:
        if len(chosen) >= cap:
            break
        if rel[nid(c)] == REL_OWN:
            chosen.add(nid(c))
    n_same = sum(1 for n in chosen if rel[n] == REL_SAME)
    same_pool = sorted((c for c in by_rank if rel[nid(c)] == REL_SAME and nid(c) not in chosen),
                       key=lambda c: (not fine(c), not aud(c)) + C._rank_key(c))
    rest_same = []
    for c in same_pool:
        if n_same < ctx.q and len(chosen) < cap:
            chosen.add(nid(c))
            n_same += 1
        else:
            rest_same.append(c)
    for c in sorted((c for c in by_rank if rel[nid(c)] != REL_SAME and nid(c) not in chosen),
                    key=lambda c: (not aud(c),) + C._rank_key(c)):
        if len(chosen) >= cap:
            break
        chosen.add(nid(c))
    for c in rest_same:                              # 不是同品类的卡都放完了还有位子, 才轮到多出来的同品类卡
        if len(chosen) >= cap:
            break
        chosen.add(nid(c))
    return [c for c in by_rank if nid(c) in chosen]


# ── /health ──────────────────────────────────────────────────────────────────
def _alias_counts(snap: Snap, cfg: Optional[dict]) -> tuple:
    """(alias_mismatch, alias_bad): internal_category 里和数据推出来的不一致的行数 (登记的品牌 → TV 项目的品类, 推得出才比);
    值不在受控词表里、或者是「其他」(NO_TIER, 认品类时不算) 的行数。读不到 TV 项目 / 配置 → (None, None)。"""
    if not cfg or snap.projects is None:
        return None, None
    alias = cfg.get("internal_category") or {}
    mismatch = bad = 0
    for ext, val in alias.items():
        bad += val not in _TIERABLE
        derived = {p.get("category") for p in snap.projects for b in cfg["categories"].get(ext, [])
                   if _matches(str(p.get("brand") or "").strip(), str(b).strip())}
        mismatch += bool(derived) and derived != {val}
    return mismatch, bad


def tiers_health() -> dict:
    """/health 的 select.tiers: 开没开、规则版本、上次读那两张表成没成、累计读失败几次、读到几个 TV 项目 / 几个写作台项目有映射、
    词表几个词和摘要 (sha256 前 6 位转成整数, 只用来比两天是不是同一份)、alias 表和数据对不上几行 / 不在词表里几行、各来源认出
    几次、几次是「底子期」(q > 0 且认出了品类)、回包按关系各几张、拿掉原文几张、丢掉的批注几句。只有布尔、整数和 None。"""
    with _LOCK:
        at, snap, lex = _STATE["at"], Snap(_STATE["projects"], _STATE["maps"]), _STATE["lex"]
        stats = {k: (dict(v) if isinstance(v, dict) else v) for k, v in STATS.items()}
    try:
        mismatch, bad = _alias_counts(snap, X.load_config())
    except Exception:  # noqa: BLE001
        mismatch = bad = None
    digest = None
    if lex is not None:
        blob = "\n".join(sorted(f"{t}\x1f{k}" for t, k in lex)).encode("utf-8")
        digest = int(hashlib.sha256(blob).hexdigest()[:6], 16)
    return {"on": enabled(), "rev": TIERS_REV,
            "read_age_s": None if at is None else int(max(0.0, _clock() - at)),
            "tv_projects": None if snap.projects is None else len(snap.projects),
            "mapped_projects": None if snap.maps is None else len({str(m.get("project_id")) for m in snap.maps}),
            "lexicon_terms": None if lex is None else len(lex), "lexicon_digest": digest,
            "alias_mismatch": mismatch, "alias_bad": bad, **stats}
