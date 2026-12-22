#!/usr/bin/env python3
"""W-62 ②③ 读数：② 扣走势比、③ 按周比，都按周翻转（data-analysis/w62-prereg-2026-12-21.md，D-249；② 的比法 D-250 改）。

只读本地 JSON（data-analysis/w62-export.sql 每段回的那一个数组，原样存成文件），不连库，只用标准库。同一份 JSON、同一组参数，
谁跑都是同一个数：翻转是全部列举，不抽样，没有随机数（自检里造数用固定种子）。

    python3 data-analysis/w62_flip.py early  --comments c.json                       # 12-28：③ 早看，只报 Δ 和两周各自的数
    python3 data-analysis/w62_flip.py noise  --pre pre.json                          # ② 噪声底（上线前 7 周）
    python3 data-analysis/w62_flip.py window --drafts d.json --rules r.json --comments c.json \\
        --volume process.json --deploy-days 2026-12-21,... [--frozen-from YYYY-MM-DD]   # 02-08：正式窗口 + 七条敏感性分析
    python3 data-analysis/w62_flip.py selftest

口径（都是预登记里写定的，这里只是照着算）：
  · 单号日 = give，双号日 = withhold；单号接单号的那天（01-01、02-01、11-01 这种，前一天也是单号）主分析不用（§2）。
  · 一个项目一天一个数：② 主 = changed / pairs（有 pairs 的日子）；③ 主 = lm_sum / lm_n，即每篇帖第一次判评论的字数中位取平均（§3）。
    次要指标同样一天一个比值，分母是 0 的日子没有数。
  · 周 = 从窗口第一天（周一）起每 7 天。
  · ②（D-250，trend_fit）：项目 × 北京日的数，对「给不给」、每个项目自己的水平、每个项目自己的直线走势做回归，「给不给」那一项就是 Δ。
    只碰上单号或只碰上双号的周也用得上。检验把某一周所有项目的给 / 不给互换、整个重算，2^周数 种全列；区间、θ 同样反解。
    原来的按周比照算，放在敏感性第 8 条。
  · ③（D-249 没改，contrasts）：每个项目每周：单号日的平均 − 双号日的平均，两边至少各有一天才算；
    权重 min(单号天数, 双号天数)；所有项目 × 周加权平均得 Δ（§4）。
  · 项目进不进：窗口里单号、双号各至少 3 个有数的日子；② 看有 pairs 的日子，③ 看有帖的日子（posts > 0）。同一个问题的次要指标
    用同一批项目；敏感性分析也用主分析定下的这批项目（第 7 条是把它们切两半）。
  · 检验：把一周里所有项目的对比一起取反，2^周数 种全列；p = 翻转后 |Δ| ≥ 观测 |Δ| 的比例（含观测本身）。区间反解：每个对比减去
    候选值 d 再翻转，p ≥ 0.05 的 d 都算进去，从最小写到最大（§4）；p 只在有限几个断点上跳，逐段精确算。
    不拒绝的 d 中间夹着被拒绝的段时另外列出来（预登记「补」2(c)）。
  · 交到手（§5）：② 是 rb_x / rb_n（带了卡或规律的批次占比），③ 是 cf_given / cf_total（那天没有 comments_for 就是 0），
    只在主指标有数的那些项目 × 天上算，用和 Δ 同一套算法得 Δ_r。θ = Δ / Δ_r 只算 ②、Δ_r ≥ 0.10 才算；区间把每天的数换成
    「结果 − θ × 交到手」再翻转。③ 只报 Δ_r。
  · 噪声底（§7）：上线前那段同样算，报 Δ_pre、翻转 p、翻转分布的标准差 SD_pre、能看出的差约 2.8 × SD_pre。
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import random
import sys
from datetime import date, timedelta

ALPHA = 0.05
MIN_DAYS = 3                 # 项目进比较：单号、双号各至少几个有数的日子（§4）
MIN_RECEIPT = 0.10           # Δ_r 小于它就不算 θ（§5）
MDE_FACTOR = 2.8             # 双侧 5%、八成把握（§7）
WINDOW = (date(2026, 12, 14), date(2027, 2, 7))
EARLY = (date(2026, 12, 14), date(2026, 12, 27))
PRE = (date(2026, 10, 19), date(2026, 12, 6))
BOUNDARY_WEEKS = (date(2026, 12, 28), date(2027, 2, 1))   # 敏感性第 1a 条整周去掉的两周（周一）
TUE_THU = (1, 2, 3)

# 指标：(问题, 分子, 分母, 说明)。一天的数 = 分子 / 分母，分母是 0 没有数。
METRICS = {
    "d_changed": ("drafts", "changed", "pairs", "② 主：发出去对上的版本里人改过的占比"),
    "d_ops": ("drafts", "ops", "pairs", "② 次：每版改了几句（删 + 加 + 改）"),
    "d_mustfix": ("drafts", "must_fix", "calls", "② 次：check_rules 每次调用的必须改条数"),
    "c_len": ("comments", "lm_sum", "lm_n", "③ 主：每篇帖第一次交上来那组评论的字数中位，取平均"),
    "c_emoji": ("comments", "emoji", "n", "③ 次：带表情的条数占比"),
    "c_ask": ("comments", "ask", "n", "③ 次：带问号的条数占比"),
    "c_style": ("comments", "style_fix", "n", "③ 次：写法底线打回的条数占比"),
    "c_pass": ("comments", "passed_n", "judged_n", "③ 次：判过的里面通过的占比"),
}
PRIMARY = {"drafts": "d_changed", "comments": "c_len"}
INCLUDE_KEY = {"drafts": "pairs", "comments": "posts"}    # 项目进不进看哪一列 > 0 的日子
RECEIPT = {"drafts": ("rb_x", "rb_n"), "comments": ("cf_given", "cf_total")}


# ── 读数据 ──────────────────────────────────────────────────────────────────────────────────────────────────

def load_rows(*paths) -> dict[tuple[str, date], dict]:
    """几份 export 的 JSON（各是一个数组）按 (项目代号, 北京日) 并成一行一天。同一天同一列在两份里都有就报错。"""
    rows: dict[tuple[str, date], dict] = {}
    for path in paths:
        if not path:
            continue
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict) and len(data[0]) == 1:
            data = next(iter(data[0].values()))   # execute_sql 原样回的 [{"drafts": [...]}] 也认
        for r in data or []:
            key = (str(r["p"])[:8], date.fromisoformat(str(r["d"])[:10]))
            row = rows.setdefault(key, {})
            for k, v in r.items():
                if k in ("p", "d"):
                    continue
                if k in row and row[k] != v:
                    raise ValueError(f"{key[0]} {key[1]} 的 {k} 在两份文件里不一样")
                row[k] = v
    return rows


def group_of(d: date) -> str:
    return "give" if d.day % 2 else "withhold"


def is_boundary(d: date) -> bool:
    """单号接单号：1 号，且前一天（上个月最后一天）也是单号。"""
    return d.day == 1 and (d - timedelta(days=1)).day % 2 == 1


class DayFilter:
    """哪些日子进分析。since 必须是周一。"""

    def __init__(self, since: date, until: date, *, keep_boundary=False, drop_days=(), frozen_from=None,
                 weekdays=None, drop_weeks=()):
        if since.weekday() != 0:
            raise ValueError("窗口第一天要是周一")
        self.since, self.until = since, until
        self.keep_boundary = keep_boundary
        self.drop_days = set(drop_days)
        self.frozen_from = frozen_from
        self.weekdays = set(weekdays) if weekdays else None
        self.drop_weeks = set(drop_weeks)

    def week(self, d: date) -> date:
        return self.since + timedelta(days=7 * ((d - self.since).days // 7))

    def keep(self, d: date) -> bool:
        if not (self.since <= d <= self.until):
            return False
        if is_boundary(d) and not self.keep_boundary:
            return False
        if d in self.drop_days or (self.frozen_from is not None and d >= self.frozen_from):
            return False
        if self.weekdays is not None and d.weekday() not in self.weekdays:
            return False
        return self.week(d) not in self.drop_weeks


def day_value(row: dict, num: str, den: str) -> float | None:
    n, m = row.get(num), row.get(den)
    if not isinstance(m, (int, float)) or m <= 0 or not isinstance(n, (int, float)):
        return None
    return n / m


def receipt_value(row: dict, question: str) -> float:
    x, n = RECEIPT[question]
    xv, nv = row.get(x) or 0, row.get(n) or 0
    return xv / nv if nv > 0 else 0.0


def included_projects(rows, question: str, flt: DayFilter) -> tuple[list[str], dict[str, dict]]:
    """(进比较的项目, 每个项目单号 / 双号各有几个有数的日子)。"""
    key = INCLUDE_KEY[question]
    counts: dict[str, dict] = {}
    for (p, d), row in rows.items():
        if not flt.keep(d) or not (row.get(key) or 0) > 0:
            continue
        counts.setdefault(p, {"give": 0, "withhold": 0})[group_of(d)] += 1
    ok = sorted(p for p, c in counts.items() if c["give"] >= MIN_DAYS and c["withhold"] >= MIN_DAYS)
    return ok, counts


# ── 按周比 ──────────────────────────────────────────────────────────────────────────────────────────────────

def contrasts(rows, metric: str, projects, flt: DayFilter, *, with_receipt=False) -> list[dict]:
    """每个项目 × 周一个对比：{week, p, c（结果）, r（交到手，只在 with_receipt 时有）, w, ng, nw}。"""
    question, num, den, _ = METRICS[metric]
    cells: dict[tuple[str, date], dict] = {}
    pset = set(projects)
    for (p, d), row in rows.items():
        if p not in pset or not flt.keep(d):
            continue
        y = day_value(row, num, den)
        if y is None:
            continue
        cell = cells.setdefault((p, flt.week(d)), {"give": [], "withhold": []})
        cell[group_of(d)].append((y, receipt_value(row, question) if with_receipt else None))
    out = []
    for (p, wk), cell in sorted(cells.items()):
        g, h = cell["give"], cell["withhold"]
        if not g or not h:
            continue
        item = {"week": wk, "p": p, "ng": len(g), "nw": len(h), "w": min(len(g), len(h)),
                "c": _mean(y for y, _ in g) - _mean(y for y, _ in h)}
        if with_receipt:
            item["r"] = _mean(r for _, r in g) - _mean(r for _, r in h)
        out.append(item)
    return out


def _mean(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs)


def by_week(items, key="c") -> dict[date, tuple[float, float]]:
    """{周: (Σ w·key, Σ w)}。"""
    out: dict[date, list] = {}
    for it in items:
        acc = out.setdefault(it["week"], [0.0, 0.0])
        acc[0] += it["w"] * it[key]
        acc[1] += it["w"]
    return {k: (v[0], v[1]) for k, v in sorted(out.items())}


def estimate(items, key="c") -> float | None:
    tw = sum(it["w"] for it in items)
    return sum(it["w"] * it[key] for it in items) / tw if tw else None


def _signs(n: int):
    return itertools.product((1, -1), repeat=n)


def _sign_sums(cs: list[float], ds: list[float]) -> tuple[list[float], list[float]]:
    """全部 2^J 种符号各自的 Σ s_j C_j、Σ s_j D_j；第 0 个是全 +1（观测本身）。"""
    signs = list(_signs(len(cs)))
    return ([sum(s * c for s, c in zip(v, cs)) for v in signs],
            [sum(s * dd for s, dd in zip(v, ds)) for v in signs])


def _p_sums(sc: list[float], sd: list[float], x: float, total_w: float, extra: int = 0) -> float:
    """extra：算不出数的翻转有几种（trend_fit），一律当作「不比观测小」，只会让 p 偏大。"""
    obs = abs(sc[0] - x * sd[0]) / total_w
    tol = 1e-12 * max(1.0, obs)
    return (sum(1 for a, b in zip(sc, sd) if abs(a - x * b) / total_w >= obs - tol) + extra) / (len(sc) + extra)


def flip_p(cs: list[float], ds: list[float], x: float, total_w: float) -> float:
    """每周 A_j = C_j − x·D_j；统计量 |Σ s_j A_j| / Σw，全部 2^J 种符号列举；p 含观测本身（全 +1）。"""
    return _p_sums(*_sign_sums(cs, ds), x, total_w)


def flip_distribution(cs: list[float], total_w: float) -> list[float]:
    return [sum(si * ci for si, ci in zip(s, cs)) / total_w for s in _signs(len(cs))]


def invert(cs, ds, total_w, *, alpha=ALPHA) -> tuple[float | None, float | None, list[list[float]]]:
    """反解检验（§4：不拒绝的那些值组成区间），逐段精确算，不靠往外试步长。

    p(x) 只在有限个断点上变：某种符号的 |Σ s(C − xD)| 正好等于观测的 |Σ(C − xD)|，也就是某几周的
    Σ(C − xD) = 0、x = ΣC / ΣD 的地方。断点之间 p 不变，所以把断点排好，每个断点、每两个断点之间各算一次 p，
    哪些 x 不拒绝就全知道了，中间夹着的拒绝段、不拒绝段都漏不掉。
    回 (lo, hi, gaps)：lo / hi 是不拒绝的 x 里最小、最大的，一头一直不拒绝回 None（开着）；
    D 有正有负（θ 那种）时不拒绝的 x 可能不连成一段，区间照最小～最大写，中间被拒绝的段放进 gaps。"""
    return invert_sums(*_sign_sums(cs, ds), total_w, alpha=alpha)


def invert_sums(sc, sd, total_w, *, alpha=ALPHA, extra=0) -> tuple[float | None, float | None, list[list[float]]]:
    """invert 的本体：吃每种翻转现成的 (结果, 被减的那一样)，第 0 个是观测本身。"""
    eps = 1e-9 * max(1.0, max(abs(b) for b in sd))
    bps = sorted({num / den for a, b in zip(sc, sd)
                  for num, den in ((a - sc[0], b - sd[0]), (a + sc[0], b + sd[0])) if abs(den) > eps})
    if not bps:
        return None, None, []
    span = bps[-1] - bps[0] + abs(bps[0]) + abs(bps[-1]) + 1.0
    pieces = [(-math.inf, bps[0], bps[0] - span)]          # (左端, 右端, 拿来算 p 的那一点)
    for i, b in enumerate(bps):
        right = bps[i + 1] if i + 1 < len(bps) else math.inf
        pieces += [(b, b, b), (b, right, (b + right) / 2 if right < math.inf else b + span)]
    ok = [_p_sums(sc, sd, x, total_w, extra) >= alpha for _, _, x in pieces]
    acc = [k for k, flag in enumerate(ok) if flag]
    if not acc:
        return None, None, []
    first, last = acc[0], acc[-1]
    gaps, k = [], first
    while k <= last:
        if ok[k]:
            k += 1
            continue
        j = k
        while not ok[j + 1]:
            j += 1
        gaps.append([pieces[k][0], pieces[j][1]])
        k = j + 1
    lo, hi = pieces[first][0], pieces[last][1]
    return (None if lo == -math.inf else lo), (None if hi == math.inf else hi), gaps


def analyse(items, *, early=False, alpha=ALPHA) -> dict:
    """一组项目 × 周对比 → Δ、各周的数、翻转 p、反解区间（early 只给前两样）。"""
    if not items:
        return {"delta": None, "n_cells": 0, "weeks": {}}
    wk = by_week(items)
    total_w = sum(v[1] for v in wk.values())
    delta = sum(v[0] for v in wk.values()) / total_w
    out = {"delta": delta, "n_cells": len(items), "n_projects": len({it["p"] for it in items}),
           "weeks": {k.isoformat(): {"contrast": v[0] / v[1], "w": v[1]} for k, v in wk.items()}}
    if early:
        return out
    cs, ws = [v[0] for v in wk.values()], [v[1] for v in wk.values()]
    out["p"] = flip_p(cs, ws, 0.0, total_w)
    out["flips"] = 2 ** len(cs)
    out["min_p"] = 2 / 2 ** len(cs)
    if out["min_p"] >= alpha:
        out["note"] = f"只有 {len(cs)} 周凑得出周内对比，翻转 {out['flips']} 种，最小 p {out['min_p']:.3f}：过不了 {alpha} 这条线，区间两头开着"
    lo, hi, gaps = invert(cs, ws, total_w, alpha=alpha)
    out["ci"] = [lo, hi]
    if gaps:
        out["ci_gaps"] = gaps
    return out


def wald(items, *, alpha=ALPHA) -> dict:
    """θ = Δ / Δ_r（同一批项目 × 周、同一套权重）。Δ_r < MIN_RECEIPT 不算。"""
    d = estimate(items, "c")
    dr = estimate(items, "r")
    out = {"delta_r": dr, "theta": None, "ci": None}
    if d is None or dr is None or dr < MIN_RECEIPT:
        out["note"] = "交到手太少，折不出来" if dr is not None else "没有数"
        return out
    wc, wr = by_week(items, "c"), by_week(items, "r")
    cs = [wc[k][0] for k in wc]
    rs = [wr[k][0] for k in wc]
    total_w = sum(wc[k][1] for k in wc)
    theta = d / dr
    lo, hi, gaps = invert(cs, rs, total_w, alpha=alpha)
    out.update(theta=theta, ci=[lo, hi])
    if gaps:
        out["ci_gaps"] = gaps
    return out


# ── 敏感性第 5 条：每个项目自己的线性走势（回归 + 按周翻转）──────────────────────────────────────────────────────

def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _orthobasis(cols, tol=1e-9):
    """改进的 Gram–Schmidt，丢掉和前面几列线性相关的列。"""
    basis = []
    for col in cols:
        v = list(col)
        norm0 = math.sqrt(_dot(v, v))
        if norm0 == 0:
            continue
        for q in basis:
            c = _dot(q, v)
            v = [vi - c * qi for vi, qi in zip(v, q)]
        n = math.sqrt(_dot(v, v))
        if n > tol * norm0:
            basis.append([vi / n for vi in v])
    return basis


def _resid(vec, basis):
    v = list(vec)
    for q in basis:
        c = _dot(q, v)
        v = [vi - c * qi for vi, qi in zip(v, q)]
    return v


def regression(rows, metric, projects, flt: DayFilter) -> dict:
    """项目 × 北京日的数对 给不给、项目、周、星期几、每个项目自己的线性时间项 回归，取给不给那一项；
    检验按周翻转（把那一周的给 / 不给互换）。周固定效应在模型里，所以互换一周 = 那一周的给不给那一列取反。"""
    _, num, den, _ = METRICS[metric]
    obs = []
    pset = set(projects)
    for (p, d), row in sorted(rows.items()):
        if p in pset and flt.keep(d):
            y = day_value(row, num, den)
            if y is not None:
                obs.append((p, d, y))
    if len(obs) < 5:
        return {"beta": None, "n": len(obs)}
    weeks = sorted({flt.week(d) for _, d, _ in obs})
    plist = sorted({p for p, _, _ in obs})
    t0 = flt.since
    cols = [[1.0] * len(obs)]
    cols += [[1.0 if p == q else 0.0 for p, _, _ in obs] for q in plist[1:]]
    cols += [[1.0 if flt.week(d) == wk else 0.0 for _, d, _ in obs] for wk in weeks[1:]]
    cols += [[1.0 if d.weekday() == k else 0.0 for _, d, _ in obs] for k in range(1, 7)]
    cols += [[float((d - t0).days) if p == q else 0.0 for p, d, _ in obs] for q in plist]
    basis = _orthobasis(cols)
    y = _resid([y for _, _, y in obs], basis)
    tw = [_resid([1.0 if (group_of(d) == "give" and flt.week(d) == wk) else 0.0 for _, d, _ in obs], basis)
          for wk in weeks]

    def beta(signs):
        t = [sum(s * col[i] for s, col in zip(signs, tw)) for i in range(len(obs))]
        tt = _dot(t, t)
        return _dot(t, y) / tt if tt > 1e-12 else None

    b_obs = beta([1] * len(weeks))
    if b_obs is None:
        return {"beta": None, "n": len(obs), "note": "给不给那一列被其他项吸收了"}
    tol = 1e-12 * max(1.0, abs(b_obs))
    bs = [beta(s) for s in _signs(len(weeks))]
    hits = sum(1 for b in bs if b is not None and abs(b) >= abs(b_obs) - tol)
    return {"beta": b_obs, "p": hits / len(bs), "n": len(obs), "flips": len(bs)}


# ── ② 的主分析（D-250）：扣掉每个项目自己的水平和直线走势，按周翻转 ─────────────────────────────────────────────────────

def trend_fit(rows, metric, projects, flt: DayFilter) -> dict | None:
    """项目 × 北京日的数 = 每个项目自己的水平 + 每个项目自己的直线走势 + Δ × 给不给。

    回每种翻转下「给不给」那一项的系数：y（结果）、g（给不给这一列本身，反解区间用）、r（交到手，θ 用），第 0 个是观测。
    翻转 = 把某一周所有项目的给 / 不给互换。给不给写成 +1 / −1，互换就是那一周取反；系数乘 2 换回「给 − 不给」。
    和 regression() 的差别：这里不放周和星期几，所以只碰上一种日子的周也算得进来（它和前后几周比，慢走势由直线项扣掉）。"""
    question, num, den, _ = METRICS[metric]
    pset = set(projects)
    obs = []
    for (p, d), row in sorted(rows.items()):
        if p in pset and flt.keep(d):
            y = day_value(row, num, den)
            if y is not None:
                obs.append((p, d, y, receipt_value(row, question)))
    if not obs:
        return None
    plist = sorted({o[0] for o in obs})
    span = max(1, (flt.until - flt.since).days)
    cols = [[1.0 if o[0] == q else 0.0 for o in obs] for q in plist]
    cols += [[(o[1] - flt.since).days / span if o[0] == q else 0.0 for o in obs] for q in plist]
    basis = _orthobasis(cols)
    yv, rv = _resid([o[2] for o in obs], basis), _resid([o[3] for o in obs], basis)
    z = [1.0 if group_of(o[1]) == "give" else -1.0 for o in obs]
    weeks, tw = [], []
    for wk in sorted({flt.week(o[1]) for o in obs}):
        t = _resid([zi if flt.week(o[1]) == wk else 0.0 for zi, o in zip(z, obs)], basis)
        if _dot(t, t) > 1e-9:          # 整周被水平和走势吸收了：翻不翻都一样，不算一周
            weeks.append(wk)
            tw.append(t)
    counts = {wk.isoformat(): {"give": 0, "withhold": 0} for wk in sorted({flt.week(o[1]) for o in obs})}
    for o in obs:
        counts[flt.week(o[1]).isoformat()][group_of(o[1])] += 1
    out = {"n_days": len(obs), "n_projects": len(plist), "week_days": counts, "J": len(weeks), "extra": 0,
           "y": [], "g": [], "r": []}
    gram = [[_dot(a, b) for b in tw] for a in tw]
    uy, ur = [_dot(t, yv) for t in tw], [_dot(t, rv) for t in tw]
    row_sum = [sum(g) for g in gram]
    for k, s in enumerate(_signs(len(tw))):
        tt = sum(si * sj * gram[i][j] for i, si in enumerate(s) for j, sj in enumerate(s))
        if tt <= 1e-9 * len(obs):      # 这种翻转下给不给和走势分不开，算不出系数
            if k == 0:
                return out             # 观测本身就分不开：y 空着，调用的地方报「没有数」
            out["extra"] += 1
            continue
        out["y"].append(2 * _dot(s, uy) / tt)
        out["r"].append(2 * _dot(s, ur) / tt)
        out["g"].append(_dot(s, row_sum) / tt)
    return out


def trend_analyse(rows, metric, projects, flt: DayFilter, *, with_receipt=False, alpha=ALPHA) -> dict:
    """trend_fit → 和 analyse 一样的一份结果；with_receipt 时另有 Δ_r 和 θ。"""
    fit = trend_fit(rows, metric, projects, flt)
    if fit is None or not fit["y"]:
        return {"delta": None, "n_days": fit["n_days"] if fit else 0, "method": "trend"}
    total = 2 ** fit["J"]
    out = {"method": "trend", "delta": fit["y"][0], "n_days": fit["n_days"], "n_projects": fit["n_projects"],
           "week_days": fit["week_days"], "p": _p_sums(fit["y"], fit["g"], 0.0, 1.0, fit["extra"]),
           "flips": total, "min_p": 2 / total,
           "sd_flip": math.sqrt(sum(b * b for b in fit["y"]) / len(fit["y"]))}
    if out["min_p"] >= alpha:
        out["note"] = f"只有 {fit['J']} 周有数，翻转 {total} 种，最小 p {out['min_p']:.3f}：过不了 {alpha} 这条线，区间两头开着"
    lo, hi, gaps = invert_sums(fit["y"], fit["g"], 1.0, alpha=alpha, extra=fit["extra"])
    out["ci"] = [lo, hi]
    if gaps:
        out["ci_gaps"] = gaps
    if with_receipt:
        dr = fit["r"][0]
        out["delta_r"] = dr
        wd = {"delta_r": dr, "theta": None, "ci": None}
        if dr < MIN_RECEIPT:
            wd["note"] = "交到手太少，折不出来"
        else:
            lo, hi, gaps = invert_sums(fit["y"], fit["r"], 1.0, alpha=alpha, extra=fit["extra"])
            wd.update(theta=fit["y"][0] / dr, ci=[lo, hi])
            if gaps:
                wd["ci_gaps"] = gaps
        out["wald"] = wd
    return out


def primary_analysis(rows, question, projects, flt: DayFilter) -> dict:
    """主指标照这一问登记的算法算一次（敏感性分析用）：② 扣走势（D-250），③ 按周比（D-249）。"""
    m = PRIMARY[question]
    if question == "drafts":
        return trend_analyse(rows, m, projects, flt)
    return analyse(contrasts(rows, m, projects, flt))


# ── 各个命令 ───────────────────────────────────────────────────────────────────────────────────────────────

def question_block(rows, question, flt, *, early=False) -> dict:
    inc, counts = included_projects(rows, question, flt)
    out = {"projects": inc, "excluded": {p: c for p, c in counts.items() if p not in inc}, "metrics": {}}
    for m, (q, _, _, label) in METRICS.items():
        if q != question or (early and m != PRIMARY[question]):
            continue
        if question == "drafts":          # D-250：② 的主指标和次要指标都扣走势比
            res = trend_analyse(rows, m, inc, flt, with_receipt=(m == PRIMARY[question]))
        else:
            items = contrasts(rows, m, inc, flt, with_receipt=(m == PRIMARY[question]))
            res = analyse(items, early=early)
            if m == PRIMARY[question] and not early:
                res["delta_r"] = estimate(items, "r")
        res["label"] = label
        res["primary"] = m == PRIMARY[question]
        out["metrics"][m] = res
    return out


def cmd_early(args) -> dict:
    rows = load_rows(args.comments)
    flt = DayFilter(*EARLY)
    return {"mode": "early", "window": [EARLY[0].isoformat(), EARLY[1].isoformat()],
            "note": "只有 2 周，只报 Δ 和两周各自的数，不算 p、不定事（预登记 §4）",
            "comments": question_block(rows, "comments", flt, early=True)}


def cmd_noise(args) -> dict:
    rows = load_rows(args.pre)
    flt = DayFilter(*PRE)
    inc, counts = included_projects(rows, "drafts", flt)
    items = contrasts(rows, "d_changed", inc, flt)
    old = analyse(items)
    if old.get("delta") is not None:
        wk = by_week(items)
        total_w = sum(v[1] for v in wk.values())
        dist = flip_distribution([v[0] for v in wk.values()], total_w)
        sd = math.sqrt(sum(x * x for x in dist) / len(dist) - (sum(dist) / len(dist)) ** 2)
        old.update(sd_pre=sd, mde=MDE_FACTOR * sd)
    res = trend_analyse(rows, "d_changed", inc, flt)
    if res.get("delta") is not None:
        res.update(sd_pre=res["sd_flip"], mde=MDE_FACTOR * res["sd_flip"])
    return {"mode": "noise", "window": [PRE[0].isoformat(), PRE[1].isoformat()], "projects": inc,
            "excluded": {p: c for p, c in counts.items() if p not in inc}, "d_changed": res, "d_changed_weekly": old}


def cmd_window(args) -> dict:
    rows = load_rows(args.drafts, args.rules, args.comments)
    flt = DayFilter(*WINDOW)
    out = {"mode": "window", "window": [WINDOW[0].isoformat(), WINDOW[1].isoformat()],
           "assumption": "不给卡的情况下，把任意一周的单双号互换，结果的分布不变。② 先扣掉每个项目自己的水平和直线走势再比（D-250），"
                         "③ 只在同一周里比（预登记 §4）",
           "drafts": question_block(rows, "drafts", flt), "comments": question_block(rows, "comments", flt)}
    deploy = [date.fromisoformat(x) for x in (args.deploy_days or "").split(",") if x.strip()]
    frozen = date.fromisoformat(args.frozen_from) if args.frozen_from else None
    volume = None
    if args.volume:
        with open(args.volume, encoding="utf-8") as fh:
            v = json.load(fh)
        if isinstance(v, list):
            v = next(iter(v[0].values()))
        volume = {str(k)[:8]: n for k, n in (v.get("volume") or {}).items()}
    out["sensitivity"] = sensitivity(rows, out, deploy=deploy, frozen=frozen, volume=volume)
    return out


def sensitivity(rows, main, *, deploy, frozen, volume) -> dict:
    """§6 七条，各算一次主指标；项目沿用主分析那一批。② 另有第 8 条：D-249 原来的按周比（D-250 起不是主分析）。"""
    res = {}
    variants = {
        "1a_drop_boundary_weeks": DayFilter(*WINDOW, drop_weeks=BOUNDARY_WEEKS),
        "1b_keep_boundary_days": DayFilter(*WINDOW, keep_boundary=True),
        "2_drop_deploy_days": DayFilter(*WINDOW, drop_days=deploy),
        "3_drop_frozen_broken": DayFilter(*WINDOW, frozen_from=frozen) if frozen else None,
        "4_tue_thu": DayFilter(*WINDOW, weekdays=TUE_THU),
    }
    for q in ("drafts", "comments"):
        m, inc = PRIMARY[q], main[q]["projects"]
        cell = {}
        for name, flt in variants.items():
            if flt is None:
                cell[name] = {"note": "冻结没破过，不用算"}
                continue
            cell[name] = primary_analysis(rows, q, inc, flt)
        cell["5_project_trends"] = regression(rows, m, inc, DayFilter(*WINDOW))
        if q == "drafts":
            cell["6_carryover"] = carryover(rows, inc, DayFilter(*WINDOW))
        if volume is not None:
            vals = sorted(volume.get(p, 0) for p in inc)
            if vals:
                med = (vals[(len(vals) - 1) // 2] + vals[len(vals) // 2]) / 2
                hi = [p for p in inc if volume.get(p, 0) > med]
                lo = [p for p in inc if volume.get(p, 0) <= med]
                cell["7_volume_split"] = {"median": med,
                                          "high": primary_analysis(rows, q, hi, DayFilter(*WINDOW)) | {"projects": hi},
                                          "low": primary_analysis(rows, q, lo, DayFilter(*WINDOW)) | {"projects": lo}}
        else:
            cell["7_volume_split"] = {"note": "没给 --volume（w62-export.sql ⑤）"}
        if q == "drafts":
            cell["8_weekly_contrast"] = analyse(contrasts(rows, m, inc, DayFilter(*WINDOW)))
        res[q] = cell
    return res


def carryover(rows, projects, flt: DayFilter) -> dict:
    """第 6 条（只看，不判）：双号日的 ② 主指标，按同一项目前一天（单号）有没有写稿分开报。
    前一天在窗口开始之前（12-14 的前一天 12-13），取数里没有那天，写没写不知道，单独数，不放进两边。"""
    _, num, den, _ = METRICS["d_changed"]
    split = {"prev_odd_wrote": [], "prev_odd_none": [], "prev_unknown": []}
    pset = set(projects)
    for (p, d), row in rows.items():
        if p not in pset or not flt.keep(d) or group_of(d) != "withhold":
            continue
        y = day_value(row, num, den)
        if y is None:
            continue
        if d - timedelta(days=1) < flt.since:
            split["prev_unknown"].append(y)
            continue
        prev = rows.get((p, d - timedelta(days=1))) or {}
        split["prev_odd_wrote" if (prev.get("nb") or 0) > 0 else "prev_odd_none"].append(y)
    return {k: {"days": len(v), "mean": _mean(v) if v else None} for k, v in split.items()}


# ── 输出 ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _f(x, nd=3):
    return "—" if x is None else f"{x:+.{nd}f}" if isinstance(x, float) else str(x)


def _u(x, nd=3):
    """不带正负号（p、标准差）。"""
    return "—" if x is None else f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def _ci(r: dict) -> str:
    ci = r.get("ci")
    if not ci:
        return ""
    txt = f"  95% 区间 [{_f(ci[0])}, {_f(ci[1])}]"
    if r.get("ci_gaps"):
        txt += "，中间不含 " + "、".join(f"({_f(a)}, {_f(b)})" for a, b in r["ci_gaps"])
    return txt


def _est(r: dict) -> str:
    return f"Δ {_f(r.get('delta'))}  p {_u(r.get('p'))}" + _ci(r)


def _week_lines(r: dict, pad: str) -> list[str]:
    if r.get("method") == "trend":          # 扣走势比没有「每周各自的对比」，报每周两种日子各几天
        return [f"{pad}{wk} 那周 单号 {c['give']} 天、双号 {c['withhold']} 天" for wk, c in (r.get("week_days") or {}).items()]
    return [f"{pad}{wk} 那周 {_f(v['contrast'])}（权重 {v['w']:g}）" for wk, v in (r.get("weeks") or {}).items()]


def render(out: dict) -> str:
    lines = [f"W-62 {out['mode']}  窗口 {out['window'][0]} ～ {out['window'][1]}"]
    if out.get("note"):
        lines.append(out["note"])
    if out["mode"] == "noise":
        r = out["d_changed"]
        lines.append(f"进比较的项目 {len(out['projects'])} 个；不够天数的 {len(out['excluded'])} 个")
        lines.append(f"Δ_pre {_f(r.get('delta'))}  p {_u(r.get('p'))}（{r.get('flips')} 种翻转，最小 {_u(r.get('min_p'))}）  "
                     f"SD_pre {_u(r.get('sd_pre'))}  能看出的差约 {_u(r.get('mde'))}")
        lines += _week_lines(r, "  ")
        if r.get("note"):
            lines.append("  " + r["note"])
        r = out["d_changed_weekly"]
        lines.append(f"原来的按周比（D-249）：Δ_pre {_f(r.get('delta'))}  p {_u(r.get('p'))}（{r.get('flips')} 种翻转）  "
                     f"SD_pre {_u(r.get('sd_pre'))}  能看出的差约 {_u(r.get('mde'))}")
        lines += _week_lines(r, "  ")
        return "\n".join(lines)
    if out.get("assumption"):
        lines.append("假设：" + out["assumption"])
    for q in ("drafts", "comments"):
        if q not in out:
            continue
        block = out[q]
        lines.append(f"\n[{q}] 进比较的项目 {len(block['projects'])} 个；不够天数的 {len(block['excluded'])} 个"
                     + ("：" + ", ".join(f"{p}（单 {c['give']} 双 {c['withhold']}）" for p, c in sorted(block["excluded"].items()))
                        if block["excluded"] else ""))
        for m, r in block["metrics"].items():
            ci = r.get("ci")
            lines.append(f"  {r['label']}：Δ {_f(r.get('delta'))}"
                         + (f"  p {_u(r.get('p'))}（{r.get('flips')} 种翻转）" if ci and r.get("primary") else "")   # 次要指标只报估计和区间（§4）
                         + _ci(r)
                         + (f"  （{r['n_days']} 个项目 × 天）" if r.get("method") == "trend"
                            else f"  （{r.get('n_cells', 0)} 个项目 × 周）"))
            if r.get("note") and r.get("primary"):
                lines.append("    " + r["note"])
            if "delta_r" in r:
                lines.append(f"    交到手 Δ_r {_f(r['delta_r'])}")
            if r.get("wald"):
                wd = r["wald"]
                lines.append(f"    θ {_f(wd['theta'])}" + _ci(wd)
                             + (f"  {wd['note']}" if wd.get("note") else ""))
            if out["mode"] == "early" or m in PRIMARY.values():
                lines += _week_lines(r, "    ")
    for q, cell in (out.get("sensitivity") or {}).items():
        lines.append(f"\n[敏感性 · {q}]")
        for name, r in cell.items():
            if "beta" in r:
                lines.append(f"  {name}：β {_f(r['beta'])}  p {_u(r.get('p'))}  （{r['n']} 个项目 × 天）"
                             + (f"  {r['note']}" if r.get("note") else ""))
            elif "prev_odd_wrote" in r:
                lines.append(f"  {name}：前一天写了 {r['prev_odd_wrote']['days']} 天、均值 {_f(r['prev_odd_wrote']['mean'])}；"
                             f"没写 {r['prev_odd_none']['days']} 天、均值 {_f(r['prev_odd_none']['mean'])}"
                             + (f"；前一天不在取数里 {r['prev_unknown']['days']} 天（不放进两边）"
                                if r.get("prev_unknown", {}).get("days") else ""))
            elif "high" in r:
                for half in ("high", "low"):
                    h = r[half]
                    lines.append(f"  {name}·{half}：" + _est(h) + f"  （{len(h['projects'])} 个项目）")
                    if h.get("note"):
                        lines.append("    " + h["note"])
            elif "delta" in r:          # 算出来了就把数报出来，周数少的提示跟在后面（§6、§8 要和主结果比方向）
                lines.append(f"  {name}：" + _est(r))
                if r.get("note"):
                    lines.append("    " + r["note"])
            else:
                lines.append(f"  {name}：{r.get('note', '—')}")
    return "\n".join(lines)


def _jsonable(o):
    if isinstance(o, date):
        return o.isoformat()
    raise TypeError(type(o).__name__)


# ── 自检（造数，不碰真数）────────────────────────────────────────────────────────────────────────────────────

def selftest() -> int:
    fails, n_checks = [], [0]

    def check(name, cond):
        n_checks[0] += 1
        if not cond:
            fails.append(name)

    flt = DayFilter(*WINDOW)
    days = [WINDOW[0] + timedelta(days=i) for i in range((WINDOW[1] - WINDOW[0]).days + 1)]
    kept = [d for d in days if flt.keep(d)]
    check("窗口 8 周", len({flt.week(d) for d in days}) == 8)
    check("剔掉 01-01 和 02-01", {d for d in days if not flt.keep(d)} == {date(2027, 1, 1), date(2027, 2, 1)})
    check("上线前那段剔掉 11-01", [d for d in (PRE[0] + timedelta(days=i) for i in range(49))
                               if not DayFilter(*PRE).keep(d)] == [date(2026, 11, 1)])

    def make(effect=0.0, slope=0.0, weekday=None, noise=0.0, projects=4, seed=7, receipt=None, density=1.0):
        rnd = random.Random(seed)
        rows = {}
        for k in range(projects):
            base = 0.3 + 0.05 * k
            for d in days:
                if rnd.random() > density:
                    continue
                t = (d - WINDOW[0]).days
                y = base + slope * t + (weekday[d.weekday()] if weekday else 0.0) + rnd.gauss(0, noise)
                give = group_of(d) == "give"
                got = 1.0 if (receipt is None or rnd.random() < receipt) else 0.0
                if give and receipt is not None:
                    y += effect * got
                elif give:
                    y += effect
                pairs = 1000
                rows[(f"p{k:07d}", d)] = {"pairs": pairs, "changed": y * pairs, "ops": 0,
                                          "rb_n": 1, "rb_x": int(got) if give else 0}
        return rows

    def delta(rows, f=flt):
        inc, _ = included_projects(rows, "drafts", f)
        return analyse(contrasts(rows, "d_changed", inc, f, with_receipt=True))

    r = delta(make())
    check("没效应没噪声 Δ = 0", abs(r["delta"]) < 1e-12)
    check("8 周 256 种翻转、最小 p = 2/256", r["flips"] == 256 and abs(r["min_p"] - 2 / 256) < 1e-12 and "note" not in r)
    few = analyse(contrasts(make(effect=0.1), "d_changed", ["p0000000"], DayFilter(*WINDOW, drop_weeks=[
        WINDOW[0] + timedelta(days=7 * k) for k in range(4)])))
    check("周数太少：标出过不了线、区间开着", few["flips"] == 16 and "note" in few and few["ci"] == [None, None])
    r = delta(make(effect=0.1))
    check("恒定效应原样估出来", abs(r["delta"] - 0.1) < 1e-9 and r["p"] == 2 / 256)
    r = delta(make(slope=0.01))
    r2 = delta(make(slope=0.01), DayFilter(*WINDOW, drop_weeks=BOUNDARY_WEEKS))
    check("线性走势：去掉月底两周后 Δ = 0", abs(r2["delta"]) < 1e-12)
    check("线性走势：全窗口偏差只来自月底两周（小于 0.3 × 每天斜率）", abs(r["delta"]) < 0.3 * 0.01)
    r = delta(make(weekday=[0, 0, 0, 0, 0, 0.2, 0.2]))
    check("周末效应摊平", abs(r["delta"]) < 0.2 * 0.1)
    rnd_rows = make(effect=0.05, noise=0.03, seed=11)
    r = delta(rnd_rows)
    check("有噪声：区间盖住真值", r["ci"][0] is not None and r["ci"][1] is not None and r["ci"][0] <= 0.05 <= r["ci"][1])
    wk = by_week(contrasts(rnd_rows, "d_changed", included_projects(rnd_rows, "drafts", flt)[0], flt))
    cs, ws = [v[0] for v in wk.values()], [v[1] for v in wk.values()]
    tw = sum(ws)
    check("区间端点上 p ≈ 0.05 那条线", flip_p(cs, ws, r["ci"][0] - 1e-6, tw) < ALPHA <= flip_p(cs, ws, r["ci"][0] + 1e-6, tw))
    rw = make(effect=0.2, receipt=0.5, seed=5)
    inc, _ = included_projects(rw, "drafts", flt)
    items = contrasts(rw, "d_changed", inc, flt, with_receipt=True)
    wd = wald(items)
    check("θ = Δ / Δ_r 折回真效应", wd["theta"] is not None and abs(wd["theta"] - 0.2) < 1e-9)
    check("交到手太少不算 θ", wald([dict(it, r=0.05) for it in items])["theta"] is None)
    reg = regression(make(effect=0.1, slope=0.004), "d_changed", inc, flt)
    check("回归（每个项目自己的走势）原样估出效应", reg["beta"] is not None and abs(reg["beta"] - 0.1) < 1e-9)
    reg0 = regression(make(slope=0.004), "d_changed", inc, flt)
    check("回归：纯走势没效应", abs(reg0["beta"]) < 1e-9)
    e = analyse(contrasts(make(effect=0.1), "d_changed", inc, DayFilter(*EARLY)), early=True)
    check("早看只给 Δ 和两周", "p" not in e and len(e["weeks"]) == 2 and abs(e["delta"] - 0.1) < 1e-9)
    sparse = make(projects=3, density=0.15, seed=3)
    inc_s, counts = included_projects(sparse, "drafts", flt)
    check("天数不够的项目不进", all(min(counts[p].values()) >= MIN_DAYS for p in inc_s)
          and all(min(c.values()) < MIN_DAYS for p, c in counts.items() if p not in inc_s))
    cm = {(p, d): {"posts": 2, "lm_n": 2, "lm_sum": 2 * (20 + (5 if group_of(d) == "give" else 0)),
                   "n": 10, "emoji": 1, "ask": 2, "style_fix": 0, "judged_n": 0, "passed_n": 0,
                   "cf_given": 2 if group_of(d) == "give" else 0, "cf_total": 2}
          for p in ("aaaaaaaa", "bbbbbbbb") for d in days}
    qb = question_block(cm, "comments", flt)
    check("③ 主指标用 lm_sum / lm_n", abs(qb["metrics"]["c_len"]["delta"] - 5) < 1e-9)
    check("③ 交到手比例", abs(qb["metrics"]["c_len"]["delta_r"] - 1.0) < 1e-9 and "wald" not in qb["metrics"]["c_len"])
    check("早看不报交到手", "delta_r" not in question_block(cm, "comments", DayFilter(*EARLY), early=True)["metrics"]["c_len"])
    check("③ 分母是 0 的次要指标没有数", qb["metrics"]["c_pass"]["delta"] is None)
    # θ 那种 D 有正有负时，不拒绝的值可以不连成一段（TangVarie/truth-vault#454 审稿举的例子）
    lo, hi, gaps = invert([.44, .45, .3, .3, -.34, .5, .12, -.15], [-.5, .1, .5, -.2, .1, -.5, .5, 1], 8.0)
    check("不拒绝的值不连成一段：区间照最小～最大，夹着的拒绝段单列",
          lo is None and hi is None and len(gaps) == 1
          and abs(gaps[0][0] + 2 / 3) < 1e-3 and abs(gaps[0][1] + 0.2111) < 1e-3)
    bad = 0
    for seed in range(20):
        rr = random.Random(100 + seed)
        n_w = rr.choice([4, 5, 6])
        cs_ = [rr.uniform(-1, 1) for _ in range(n_w)]
        ds_ = [rr.uniform(-1, 1) if seed % 2 else float(rr.choice([1, 2, 3])) for _ in range(n_w)]
        lo, hi, gaps = invert(cs_, ds_, float(n_w))
        sc_, sd_ = _sign_sums(cs_, ds_)
        for i in range(2001):
            x = -20 + 40 * i / 2000 + 1e-7
            inside = (lo is None or x >= lo) and (hi is None or x <= hi) and not any(a < x < b for a, b in gaps)
            bad += (_p_sums(sc_, sd_, x, float(n_w)) >= ALPHA) != inside
    check("反解区间和细网格逐点算的对得上（D 全正、有正有负各 10 组）", bad == 0)
    a8 = "aaaaaaaa"
    co = carryover({(a8, date(2026, 12, 14)): {"pairs": 10, "changed": 5, "nb": 1},
                    (a8, date(2026, 12, 15)): {"pairs": 10, "changed": 5, "nb": 2},
                    (a8, date(2026, 12, 16)): {"pairs": 10, "changed": 5, "nb": 1}}, [a8], flt)
    check("跨天渗漏：12-14 的前一天不在取数里，单独数",
          co["prev_unknown"]["days"] == 1 and co["prev_odd_wrote"]["days"] == 1 and co["prev_odd_none"]["days"] == 0)
    txt = render({"mode": "window", "window": ["2026-12-14", "2027-02-07"], "sensitivity": {"drafts": {
        "4_tue_thu": {"delta": 0.1, "p": 0.25, "ci": [None, None], "note": "只有 4 周凑得出周内对比"}}}})
    check("敏感性周数少：数和提示都报", "Δ +0.100" in txt and "只有 4 周" in txt)
    # ② 扣走势比（D-250）
    tr = make(effect=0.1, slope=0.004, density=0.4, seed=21)
    inc_t = included_projects(tr, "drafts", flt)[0]
    ta = trend_analyse(tr, "d_changed", inc_t, flt)
    check("扣走势：稀日子 + 走势，效应原样估出来", abs(ta["delta"] - 0.1) < 1e-9 and ta["p"] == 2 / 256)
    check("扣走势：纯走势没效应", abs(trend_analyse(make(slope=0.01, density=0.4, seed=22), "d_changed", inc_t, flt)["delta"]) < 1e-9)
    # 每周只碰上一种日子（周二、周四写稿，单双号一周换一次）：按周比一个对比都凑不出，扣走势照样估得出
    alt = {k: v for k, v in make(effect=0.1, slope=0.002, projects=2).items() if k[1].weekday() in (1, 3)}
    alt = {k: v for k, v in alt.items() if flt.keep(k[1])}
    one_kind = {(p, d): v for (p, d), v in alt.items()
                if group_of(d) == group_of(flt.week(d) + timedelta(days=1)) or d.weekday() == 1}
    inc_a = included_projects(one_kind, "drafts", flt)[0]
    pure = {(p, d): v for (p, d), v in one_kind.items()
            if len({group_of(x) for q, x in one_kind if q == p and flt.week(x) == flt.week(d)}) == 1}
    check("每周只有一种日子：按周比没有数、扣走势估得出",
          inc_a and not contrasts(pure, "d_changed", inc_a, flt)
          and abs(trend_analyse(pure, "d_changed", inc_a, flt)["delta"] - 0.1) < 1e-9)
    # 拿另一条路重算：真把那几周的给 / 不给换过来，整个回归从头做一遍
    nz = make(effect=0.05, slope=0.003, noise=0.08, projects=3, density=0.35, seed=31)
    inc_n = included_projects(nz, "drafts", flt)[0]
    fit = trend_fit(nz, "d_changed", inc_n, flt)
    ob = [(p, d, day_value(r, "changed", "pairs")) for (p, d), r in sorted(nz.items()) if p in inc_n and flt.keep(d)]
    wks = sorted({flt.week(d) for _, d, _ in ob})

    def direct(flip, shift=0.0):
        g = [float((group_of(d) == "give") != (flt.week(d) in flip)) for _, d, _ in ob]
        cols = [[1.0 if p == q else 0.0 for p, _, _ in ob] for q in inc_n]
        cols += [[float((d - flt.since).days) if p == q else 0.0 for p, d, _ in ob] for q in inc_n]
        bas = _orthobasis(cols)
        gr = _resid(g, bas)
        yy = _resid([v - shift * (group_of(d) == "give") for _, d, v in ob], bas)
        return _dot(gr, yy) / _dot(gr, gr)

    all_flips = [{w for w, si in zip(wks, s) if si < 0} for s in _signs(len(wks))]
    check("扣走势：每种翻转的系数和从头回归一样", len(fit["y"]) == len(all_flips) and fit["extra"] == 0
          and all(abs(a - direct(f)) < 1e-9 for a, f in zip(fit["y"], all_flips)))
    tn = trend_analyse(nz, "d_changed", inc_n, flt)

    def direct_p(shift):
        bs = [abs(direct(f, shift)) for f in all_flips]
        return sum(b >= bs[0] - 1e-12 for b in bs) / len(bs)

    lo, hi = tn["ci"]
    check("扣走势：区间两端内外的 p 和从头算的对得上", lo is not None and hi is not None and lo < tn["delta"] < hi
          and direct_p(lo - 1e-6) < ALPHA <= direct_p(lo + 1e-6) and direct_p(hi + 1e-6) < ALPHA <= direct_p(hi - 1e-6))
    rw2 = make(effect=0.2, receipt=0.5, seed=5, density=0.5, slope=0.002)
    wt = trend_analyse(rw2, "d_changed", included_projects(rw2, "drafts", flt)[0], flt, with_receipt=True)["wald"]
    check("扣走势：θ 折回真效应", wt["theta"] is not None and abs(wt["theta"] - 0.2) < 1e-9)
    gone = {(a8, WINDOW[0] + timedelta(days=i)): {"pairs": 1, "changed": 1} for i in (0, 1)}
    check("扣走势：天数太少、给不给和走势分不开，不出数",
          trend_analyse(gone, "d_changed", [a8], flt)["delta"] is None and trend_analyse({}, "d_changed", [a8], flt)["delta"] is None)
    few_t = trend_analyse(make(effect=0.1), "d_changed", ["p0000000"], DayFilter(*WINDOW, drop_weeks=[
        WINDOW[0] + timedelta(days=7 * k) for k in range(4)]))
    check("扣走势：周数太少标出过不了线", few_t["flips"] == 16 and "note" in few_t and few_t["ci"] == [None, None])
    qd = question_block(nz, "drafts", flt)
    sv = sensitivity(nz | cm, {"drafts": qd, "comments": qb}, deploy=[], frozen=None, volume=None)
    check("② 用扣走势、③ 用按周比，② 原来的按周比在敏感性第 8 条",
          qd["metrics"]["d_changed"]["method"] == "trend" and "method" not in qb["metrics"]["c_len"]
          and sv["drafts"]["4_tue_thu"]["method"] == "trend" and "method" not in sv["comments"]["4_tue_thu"]
          and sv["drafts"]["8_weekly_contrast"]["delta"] == analyse(contrasts(nz, "d_changed", inc_n, flt))["delta"]
          and "8_weekly_contrast" not in sv["comments"])
    if fails:
        print("自检没过：" + "；".join(fails))
        return 1
    print("自检过了（%d 条）" % n_checks[0])
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("early", help="12-28 ③ 早看")
    e.add_argument("--comments", required=True)
    n = sub.add_parser("noise", help="② 噪声底（上线前）")
    n.add_argument("--pre", required=True)
    w = sub.add_parser("window", help="02-08 正式窗口 + 敏感性分析")
    w.add_argument("--drafts", required=True)
    w.add_argument("--rules")
    w.add_argument("--comments", required=True)
    w.add_argument("--volume", help="w62-export.sql ⑤ 的输出")
    w.add_argument("--deploy-days", help="写作台写手看得见的部署日（北京日，逗号分开），敏感性第 2 条")
    w.add_argument("--frozen-from", help="冻结被破的那天（北京日），敏感性第 3 条；没破过就不给")
    for p in (e, n, w):
        p.add_argument("--json", help="完整结果另存一份 JSON")
    sub.add_parser("selftest", help="造数自检")
    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    out = {"early": cmd_early, "noise": cmd_noise, "window": cmd_window}[args.cmd](args)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1, default=_jsonable)
    print(render(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
