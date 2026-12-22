#!/usr/bin/env python3
"""W-62 ② 换比法之前的模拟（D-250）：同一批造出来的数据，按周比（D-249）、就近配对、扣走势比三种算法各算一次。

看两件事：没有效果时有几成会误判成有（应 ≤ 5%）；真有效果时有几成看得出来。
结果全是造的。写稿的日子照写作台 2026-10-19 ～ 12-21 真实的批次日期逐周重抽（只有日期，没有任何结果数）；每天对上几版、
有几成日子对得上，照上线前那段的计数。算法直接调 w62_flip.py，和读数时跑的是同一份代码。只用标准库，种子固定。

    python3 data-analysis/w62_method_sim.py                 # 全部情形，4 核约一分钟（按核数并行）
"""
from __future__ import annotations

import itertools
import math
import multiprocessing
import os
import random
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w62_flip as wf  # noqa: E402

DAYS = {   # 项目代号 → 有批次的北京日（月日）
    "59d5ae92": "1020 1021 1022 1111 1117 1123 1124 1125 1126 1127 1130 1201 1202 1203 1207 1208 1209 1210 1215 1216 1217 1221",
    "0d6f50df": "1019 1020 1021 1022 1026 1102 1104 1105 1111 1112 1113 1117 1123 1124 1125",
    "8ee00417": "1209 1211 1215 1221",
    "a14f15a4": "1123 1124 1130 1202 1203 1204 1207 1208",
    "89d3e7aa": "1021 1029 1116 1117 1125 1126 1207 1209",
    "baae0e9c": "1130 1201 1202 1203 1207 1209 1215",
}
FIRST_WEEK = {"59d5ae92": date(2026, 10, 19), "0d6f50df": date(2026, 10, 19), "89d3e7aa": date(2026, 10, 19),
              "a14f15a4": date(2026, 11, 23), "baae0e9c": date(2026, 11, 30), "8ee00417": date(2026, 12, 7)}
PAIRS = [15, 20, 19, 5, 3, 20, 4, 1, 4, 9, 5, 4, 1, 2, 1, 1, 3, 4, 1, 3, 1, 2, 1, 10, 2, 1, 1, 4, 14, 6, 5, 2, 4]
HAS_PAIRS = 0.7
SPARSE, FULL = list(DAYS)[:3], list(DAYS)
# 走势（logit 尺度）：day 当天所有项目一起动、week 整周一起动、wd 星期几、ar 每个项目自己慢慢漂、trend 八周直线、hump 先升后降、step 第 5 周起抬一截
DRIFT = {
    "混合": dict(week=.6, ar=.8, day=.5, wd=.4, trend=1.5),
    "整周大起大落": dict(week=1.6, day=.4),
    "各项目慢漂很大": dict(ar=1.8, day=.4),
    "先升后降": dict(hump=3, day=.4),
    "一路涨": dict(trend=3, day=.4),
    "中途跳一截": dict(step=2, day=.4),
}


def patterns(p):
    ds = [date(2026, int(x[:2]), int(x[2:])) for x in DAYS[p].split()]
    out, w = [], FIRST_WEEK[p]
    while w <= date(2026, 12, 14):
        out.append([(d - w).days for d in ds if 0 <= (d - w).days < 7])
        w += timedelta(days=7)
    return out


PATTERNS = {p: patterns(p) for p in DAYS}


def make(rnd, projects, drift, effect):
    g = lambda k: rnd.gauss(0, drift.get(k, 0))    # noqa: E731
    wk, wd, day = [g("week") for _ in range(8)], [g("wd") for _ in range(7)], {}
    rows = {}
    for p in projects:
        base = rnd.choice([.25, .35, .5, .6])
        x, ar = g("ar"), []
        for _ in range(56):
            x = .93 * x + g("ar") * math.sqrt(1 - .93 ** 2)
            ar.append(x)
        for w in range(8):
            for k in rnd.choice(PATTERNS[p]):
                if rnd.random() > HAS_PAIRS:
                    continue
                t = 7 * w + k
                d = wf.WINDOW[0] + timedelta(days=t)
                lo = (math.log(base / (1 - base)) + ar[t] + wk[w] + wd[k] + day.setdefault(d, g("day"))
                      + drift.get("trend", 0) * (t / 56 - .5) + drift.get("hump", 0) * (1 - ((t - 28) / 28) ** 2)
                      + (drift.get("step", 0) if t >= 28 else 0)
                      + rnd.gauss(0, .8))
                pr = 1 / (1 + math.exp(-lo))
                if wf.group_of(d) == "give":
                    pr = min(1.0, max(0.0, pr + effect))
                m = rnd.choice(PAIRS)
                rows[(p, d)] = {"pairs": m, "changed": sum(rnd.random() < pr for _ in range(m))}
    return rows


def weekly(rows, inc, flt):
    wk = wf.by_week(wf.contrasts(rows, "d_changed", inc, flt))
    if not wk:
        return None
    cs, tw = [v[0] for v in wk.values()], sum(v[1] for v in wk.values())
    dist = wf.flip_distribution(cs, tw)
    return dist[0], wf.flip_p(cs, [v[1] for v in wk.values()], 0.0, tw), rms(dist)


def nearest(rows, inc, flt, max_gap=7):
    """每个项目：给卡日和不给卡日先配隔得最近的（一样近先配早的），配过不再用，隔 7 天以上不配。共用同一天的几对一起翻。"""
    groups = []
    for p in inc:
        ds = sorted(d for q, d in rows if q == p and flt.keep(d) and rows[q, d]["pairs"] > 0)
        cand = sorted((abs((a - b).days), min(a, b), a, b) for a in ds for b in ds
                      if wf.group_of(a) == "give" and wf.group_of(b) == "withhold" and abs((a - b).days) <= max_gap)
        used = set()
        for _, _, a, b in cand:
            if a in used or b in used:
                continue
            used |= {a, b}
            c = rows[p, a]["changed"] / rows[p, a]["pairs"] - rows[p, b]["changed"] / rows[p, b]["pairs"]
            new = [{a, b}, c, 1]
            for old in [x for x in groups if x[0] & new[0]]:
                groups.remove(old)
                new = [new[0] | old[0], new[1] + old[1], new[2] + old[2]]
            groups.append(new)
    if not groups:
        return None
    cs, n = [x[1] for x in groups], sum(x[2] for x in groups)
    if len(cs) <= 10:
        dist = wf.flip_distribution(cs, n)
    else:                                     # 太多就抽 1024 种（只有这里抽样）
        r = random.Random(1)
        dist = [sum(cs) / n] + [sum(c if r.random() < .5 else -c for c in cs) / n for _ in range(1023)]
    return dist[0], sum(abs(x) >= abs(dist[0]) - 1e-12 for x in dist) / len(dist), rms(dist)


def trend(rows, inc, flt):
    fit = wf.trend_fit(rows, "d_changed", inc, flt)
    if not fit or not fit["y"]:
        return None
    return fit["y"][0], wf._p_sums(fit["y"], fit["g"], 0.0, 1.0, fit["extra"]), rms(fit["y"])


def rms(xs):
    return math.sqrt(sum(x * x for x in xs) / len(xs))


METHODS = {"按周比": weekly, "就近配对": nearest, "扣走势": trend}


def run(job):
    name, projects, drift, effect, n, seed = job
    rnd, flt = random.Random(seed), wf.DayFilter(*wf.WINDOW)
    acc = {m: [0, [], []] for m in METHODS}
    days = 0
    for _ in range(n):
        rows = make(rnd, projects, DRIFT[drift], effect)
        inc, _ = wf.included_projects(rows, "drafts", flt)
        days += sum(1 for k in rows if k[0] in inc)
        for m, f in METHODS.items():
            r = f(rows, inc, flt) if inc else None
            if r:
                acc[m][0] += r[1] < wf.ALPHA
                acc[m][1].append(r[0])
                acc[m][2].append(r[2])
    out = {}
    for m, (hit, ds, sds) in acc.items():
        mean = sum(ds) / len(ds)
        out[m] = (hit, mean, math.sqrt(sum((x - mean) ** 2 for x in ds) / len(ds)), sum(sds) / len(sds))
    return name, drift, effect, n, days / n, out


def main() -> int:
    n_null, n_eff, chunk = 2000, 1000, 250
    cells = [(nm, ps, dr, 0.0, n_null) for nm, ps in (("稀（3 个项目）", SPARSE), ("多（6 个项目）", FULL)) for dr in DRIFT]
    cells += [(nm, ps, "混合", e, n_eff) for nm, ps in (("稀（3 个项目）", SPARSE), ("多（6 个项目）", FULL))
              for e in (-.25, -.35, -.60)]
    jobs = [(nm, ps, dr, e, chunk, 1000 * i + j) for i, (nm, ps, dr, e, n) in enumerate(cells) for j in range(n // chunk)]
    with multiprocessing.Pool(os.cpu_count()) as pool:
        res = pool.map(run, jobs, chunksize=1)
    print("情形 | 走势 | 设的效果 | 平均几个项目 × 天 | " + " | ".join(f"{m}：看出几成 / Δ 平均 / Δ 的标准差 / 翻转算的标准差" for m in METHODS))
    for key, grp in itertools.groupby(res, key=lambda r: r[:3]):
        grp = list(grp)
        k = len(grp)
        cols = []
        for m in METHODS:
            hit = sum(r[5][m][0] for r in grp) / sum(r[3] for r in grp)
            mean = sum(r[5][m][1] for r in grp) / k
            sd = math.sqrt(sum(r[5][m][2] ** 2 for r in grp) / k)
            cols.append(f"{hit:.1%} / {mean:+.3f} / {sd:.3f} / {sum(r[5][m][3] for r in grp) / k:.3f}")
        print(f"{key[0]} | {key[1]} | {key[2]:+.2f} | {sum(r[4] for r in grp) / k:.0f} | " + " | ".join(cols))
    return 0


if __name__ == "__main__":
    sys.exit(main())
