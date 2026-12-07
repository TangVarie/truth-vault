#!/usr/bin/env python3
"""
check_desk_delivery.py —— P4 已验证规律下发 (D-116; prompts/desk_delivery_v1.json + librarian/patterns.py) 的离线守卫。

  §1 批准层与闸二产物 / 冻结题库一致: 每个取值 validated、版本对得上、方向对 (any_of 是 OR>1、none_of 是 OR<1)、
     新发现 (hypothesis ?) 必须 owner 批准、题库原话来源逐字一致、aw_instruction=never 的永不下发、
     validated 的取值要么下发要么在 suppressed (不许静默漏掉); examples 打开的不留 examples_off_why;
     证据里的 OR / 95% 区间 / 「N 个大项目 M 个同向」/「约 X 倍」和那一轮的行对得上 (换一轮闸二, 写手看到的数跟着换);
     那一轮的报告 (data-analysis/feature-gate2-<gate2_run>.md) 在仓库里: 抽取器 = 批准层的 extractors、sha 前缀对得上、
     报告末尾的 rows_sha256 = 提交的 rows.json 重算的摘要 (D-197: 馆员按 extractors 取答案算命中, 必须是那一轮闸二的那一份)
  §2 命中: any_of 有就算; none_of 要 requires 都答过且一个都没有; 没答过不算「做到了」; skip_if 的卡不算
     (没露品牌的卡不是「品牌别硬插」的例子 —— requires 题里被压着的取值必须进 skip_if, §1 核);
     v4 (D-197) 起「品牌别硬插」examples 打开、真批准层给卡标命中; examples=false 的判法 (D-134) 拿关掉的副本照旧测
  §3 下发开关: 探索臂 / 没闸二结论 / 批准层是旧一轮 → 不下发; 库里那一轮的行变了 (同标签重跑: 不再 validated /
     方向反了 / 题库版本变了 / 行没了) 或查不了 → 不下发; 对库结果进程内缓存 10 分钟, 查不了只记 30 秒
  §4 缓存版本: 规律版本、探索臂各自进版本串; 两样都没有时与以前完全一样
  §5 prompt: 规律段只在下发时出现、在卡前面; 卡面标命中
  §6 端到端 (打桩): 不带 explore 的老消费方不下发; 规律臂: 规律进 system、选中的卡带 validated_hits、响应带 patterns;
     探索臂什么都不带且缓存键不同;
     命中查询挂了照样选卡 (fail-open), 但这次结果不写缓存; 新策展还没抽特征的卡在 shortlist 里也不写缓存
     (老卡没答案照写); 新卡只有一个抽取器的答案 (只有 llm / 只有 code:v2, 夜跑分两步写) 也不写, 两个都答了才写
  §7 HTTP 响应带 patterns 键; primary 答案重抽 (backfill-features reannotate) 之后清掉带规律的馆员缓存
  §8 抽取器钉死 (G-24, D-197): 馆员取答案只认批准层 extractors 那两个 (假库真按 eq / in_ 筛): code:v1 是标签残渣「后20%」、
     code:v2 是「未出现」的篇不标「品牌别硬插」; 把批准层换回 code:v1, 同一批卡的命中就变 (反证: 钉的是批准层, 不是写死的)。
     代码抽取器不是 code:v1 时, 夜跑 features-sync 要另写这个抽取器的行 (D-179「批准层切 v4 之前夜跑也要写 code:v2」),
     否则新帖只有 code:v1, 新卡永远标不上命中

跑法: cd scripts && python check_desk_delivery.py
"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from librarian import core, patterns as P  # noqa: E402
import feature_bank as fb  # noqa: E402

D = json.loads((ROOT / "prompts" / "desk_delivery_v1.json").read_text(encoding="utf-8"))
FETCH_ANSWERS = P.fetch_answers     # §6 打桩会换掉 P.fetch_answers; §8 要测真的那个


def _evidence_matches(p: dict, rows: list[dict]) -> None:
    """证据是写手看得到的数 (馆员规律段、响应里的 patterns): 按 follow 里取值的顺序, 每个 OR 都要和那一轮的行一样
    (两位小数, 报告同一个格式); 写了 95% 区间 / 「N 个大项目 M 个同向」/「约 X 倍」的也要对得上。换一轮闸二 (D-197:
    PR-2 当天重做两跑、gate2_run 换成当天的 run_tag), 哪条证据的数过期了这里点名, 不会带着上一轮的数下发。"""
    ev = p["evidence"]
    want = [f"{r['mh_odds_ratio']:.2f}" for r in rows]
    got = re.findall(r"OR (\d+\.\d+)", ev)
    assert got == want, f"{p['id']}: 证据里的 OR {got} 和 {D['gate2_run']} 的行 {want} 对不上 (按 follow 的顺序)"
    cis = re.findall(r"95% CI (\d+\.\d+)–(\d+\.\d+)", ev)
    if cis:
        want_ci = [(f"{r['ci_low']:.2f}", f"{r['ci_high']:.2f}") for r in rows]
        assert cis == want_ci, f"{p['id']}: 证据里的 95% 区间 {cis} 和行 {want_ci} 对不上"
    m = re.search(r"(\d+) 个大项目\s*(?:(全部)|(\d+) 个)同向", ev)
    assert m or "大项目" not in ev, f"{p['id']}: 证据提了大项目, 但不是「N 个大项目 M 个同向 / 全部同向」的写法, 核不了"
    if m:
        assert len(rows) == 1, f"{p['id']}: 「N 个大项目 M 个同向」只给单个取值的规律写"
        n, same = int(m.group(1)), (int(m.group(1)) if m.group(2) else int(m.group(3)))
        r = rows[0]
        assert (n, same) == (int(r["big_projects_n"]), int(r["big_projects_same_dir"])), \
            f"{p['id']}: 证据写 {n} 个大项目 {same} 个同向, 行里是 {r['big_projects_n']} 个 {r['big_projects_same_dir']} 个"
        assert m.group(2) is None or same == n
    for x in re.findall(r"约 (\d+\.\d) 倍", ev):
        assert len(rows) == 1 and x == f"{rows[0]['mh_odds_ratio']:.1f}", f"{p['id']}: 「约 {x} 倍」和 OR 对不上"


def _report_matches(rows: list[dict]) -> str:
    """gate2_run 那一轮的报告也提交了: 抽取器 = 批准层的 extractors (馆员按它取答案算命中), sha 前缀对得上, 报告末尾的
    rows_sha256 = 提交的 rows.json 重算的摘要 (写库那次 reviewed_rows_sha 核的就是它; 两份文件是同一跑)。"""
    import gate2_run as G
    rep = (ROOT / "data-analysis" / f"feature-gate2-{D['gate2_run']}.md").read_text(encoding="utf-8")
    assert rep.startswith(f"# 闸二 · 单个特征值 · {D['gate2_run']}\n"), f"报告标题不是 {D['gate2_run']}"
    m = re.search(r"快照 `bank_sha256` 前缀 `([0-9a-f]{8,64})` · 抽取器 (\[[^\]\n]*\])", rep)
    assert m, "报告头上找不到「快照 … 抽取器 [...]」那一行"
    assert D["bank_sha256"].startswith(m.group(1)), f"报告的 sha 前缀 {m.group(1)} 和批准层对不上"
    ex = set(ast.literal_eval(m.group(2)))
    assert ex == set(D["extractors"].values()), \
        f"批准层 extractors {sorted(D['extractors'].values())} ≠ {D['gate2_run']} 那一轮的抽取器 {sorted(ex)}: 馆员会按另一份答案算命中"
    d = re.search(r"`rows_sha256` = `([0-9a-f]{64})`", rep)
    assert d and d.group(1) == G.rows_digest(rows), "报告的 rows_sha256 和提交的 rows.json 重算的对不上: 两份文件不是同一跑"
    return d.group(1)


def s1_consistency() -> None:
    bank = fb.load_bank()
    assert D["bank_version"] == bank["bank_version"] and D["bank_sha256"] == bank["frozen_sha256"] == bank["_sha256"], \
        "批准层的题库版本 / 摘要对不上冻结题库"
    rows = json.loads((ROOT / "data-analysis" / f"feature-gate2-{D['gate2_run']}.rows.json").read_text(encoding="utf-8"))
    by = {(r["question_id"], r["answer"]): r for r in rows if r["gate2_run"] == D["gate2_run"]}
    qs = {**{q["id"]: q for q in bank.get("code_features") or []}, **fb.question_index(bank)}   # 代码特征题不在 question_index 里
    used: set = set()
    for p in D["patterns"]:
        f = p["follow"]
        assert p.get("examples", True) in (True, False), f"{p['id']}: examples 只能是 true / false"
        if p.get("examples") is False:
            assert str(p.get("examples_off_why") or "").strip(), f"{p['id']}: examples=false 要写 examples_off_why (D-134)"
        else:
            assert "examples_off_why" not in p, f"{p['id']}: examples 打开了, 关掉时的理由 examples_off_why 要删 (D-197)"
        assert bool(f.get("any_of")) != bool(f.get("none_of")), f"{p['id']}: any_of / none_of 二选一"
        assert set(f.get("requires") or []) <= {q for q, _ in f.get("none_of") or []}, f"{p['id']}: requires 只给 none_of 用"
        assert not f.get("skip_if") or f.get("none_of"), f"{p['id']}: skip_if 只给 none_of 用"
        # 「别这么写」的规律, requires 题剩下的取值都会被当成「做到了」: 其中被压着的取值不排掉, 就等于从后门下发
        # (品牌别硬插 × 未出现; codex review on #195)
        backdoor = {tuple(s["value"]) for s in D["suppressed"] if s["value"][0] in (f.get("requires") or [])}
        assert backdoor <= {tuple(v) for v in f.get("skip_if") or []}, f"{p['id']}: 压着的 {backdoor} 没进 skip_if"
        vals = [(tuple(v), +1) for v in f.get("any_of") or []] + [(tuple(v), -1) for v in f.get("none_of") or []]
        for (q, a), sign in vals:
            r = by.get((q, a))
            assert r and r["status"] == "validated", f"{p['id']}: {q}={a} 在 {D['gate2_run']} 里不是 validated"
            assert r["bank_version"] == D["bank_version"] and int(r["question_version"]) == int(qs[q]["version"]), f"{q} 版本对不上"
            assert (r["mh_odds_ratio"] > 1) == (sign > 0), f"{p['id']}: {q}={a} 方向反了 (OR {r['mh_odds_ratio']})"
            if r["hypothesis"] == "?":
                assert "owner" in p["source"], f"{p['id']}: {q}={a} 是新发现, 下发要 owner 批准 (G-02)"
            assert str(qs[q].get("aw_instruction") or "").strip().lower() != "never", f"{q} 是 aw_instruction=never, 永不下发"
            used.add((q, a))
        _evidence_matches(p, [by[v] for v, _ in vals])
        if p["source"] == "bank":
            (q, a), = [tuple(v) for v in f["any_of"]]
            assert p["instruction"] == qs[q]["aw_instruction"], f"{p['id']}: 说是题库原话, 但和题库不一致"
            assert (qs[q]["type"] == "bool" and a == "是") or a in (qs[q].get("aw_instruction_values") or []), p["id"]
    sup = {tuple(s["value"]) for s in D["suppressed"]}
    assert not (sup & used), f"既下发又压着: {sup & used}"
    validated = {k for k, r in by.items() if r["status"] == "validated"}
    assert validated == used | sup, f"闸二 validated 但批准层没表态: {validated - used - sup}; 多出来的: {(used | sup) - validated}"
    assert ("efficacy_promise", "是") in sup
    digest = _report_matches([r for r in rows if r["gate2_run"] == D["gate2_run"]])
    print(f"  §1 批准层 v{D['version']} ↔ 闸二 {D['gate2_run']} (rows_sha256 {digest[:12]}, 抽取器 "
          f"{sorted(D['extractors'].values())}) ↔ 冻结题库: {len(D['patterns'])} 条下发、{len(sup)} 条压着, 全部表态; "
          "证据的数和行一样 ✓")


def s2_hits() -> None:
    ans = {
        "a": {"asks_for_help": "是", "brand_first_position": "后20%", "brand_in_title": "否"},
        "g": {"ending_asks_reader": "是"},                                # 结尾问读者 12-07 撤了, 不再算命中
        "b": {"body_question_marks": ">=2", "brand_first_position": "中间"},   # 正文抛问题 D-127 撤了, 不再算命中
        "c": {"brand_in_title": "否"},                                   # 位置没答过 → 品牌那条不算做到
        "d": {"asks_for_help": "否", "brand_first_position": "未出现"},   # 没露品牌 → 不是品牌位置的例子
        "e": {"brand_first_position": "后20%", "brand_in_title": "是"},
        "f": {"brand_first_position": "后20%"},
    }
    # v4 (D-197, G-24 PR-2): 撤回条件过了, 「品牌别硬插」examples 打开 —— 真批准层就按 none_of 给卡标命中
    bp = next(p for p in D["patterns"] if p["id"] == "brand_placement")
    assert bp.get("examples", True) is True, "D-179 第 5、6 条三样都满足, v4 起「品牌别硬插」要给卡标命中 (D-197)"
    h = P.card_hits(ans, D)
    assert h == {"a": ["asks_for_help", "brand_placement"], "f": ["brand_placement"]}, h
    # D-134 的 examples=false 判法照旧要对 (以后哪条规律再关例子还靠它): 拿一份关掉的副本测 —— 指令照常下发
    # (规律段 / patterns 里还有它), 但一张卡都不标命中
    off = json.loads(json.dumps(D))
    next(p for p in off["patterns"] if p["id"] == "brand_placement")["examples"] = False
    h = P.card_hits(ans, off)
    assert h == {"a": ["asks_for_help"]}, h
    assert bp["instruction"] in P.render_block(off), "examples=false 只关命中, 指令照给"
    assert "brand_placement" in {p["id"] for p in P.public_patterns(off)}
    print("  §2 命中: any_of / none_of / 没答过不算 / 没露品牌不算; v4「品牌别硬插」标卡; examples=false 只给指令不标卡 ✓")


class _FV:
    """feature_validation 的假库: 只认 .schema().table().select().eq().limit().execute()。"""
    def __init__(self, rows):
        self.rows, self.calls = rows, 0

    def schema(self, s):
        return self

    def table(self, t):
        return self

    def select(self, *a):
        return self

    def eq(self, *a):
        return self

    def limit(self, *a):
        return self

    def execute(self):
        self.calls += 1
        if isinstance(self.rows, Exception):
            raise self.rows
        return type("R", (), {"data": self.rows})()


def s3_switch() -> None:
    assert P.active_delivery(D["gate2_run"], explore=True) is None
    assert P.active_delivery(None, explore=False) is None
    assert P.active_delivery("gate2-20990101", explore=False) is None
    assert P.active_delivery(D["gate2_run"], explore=False)["patterns"]

    rows = [r for r in json.loads((ROOT / "data-analysis" / f"feature-gate2-{D['gate2_run']}.rows.json")
                                  .read_text(encoding="utf-8")) if r["gate2_run"] == D["gate2_run"]]
    assert P.matches_db(rows, D), "批准时的那份结果本身要过"
    flip = lambda q, a, **kw: [dict(r, **kw) if (r["question_id"], r["answer"]) == (q, a) else r for r in rows]  # noqa: E731
    assert not P.matches_db(flip("asks_for_help", "是", status="no_signal"), D), "同标签重跑后不再 validated"
    assert P.matches_db(flip("ending_asks_reader", "是", status="no_signal"), D), "12-07 撤下的取值变了不影响"
    assert not P.matches_db(flip("brand_in_title", "是", mh_odds_ratio=1.4), D), "「别这么写」那条方向反了"
    assert not P.matches_db(flip("asks_for_help", "是", bank_version="fq-v0.2"), D)
    assert not P.matches_db([r for r in rows if r["question_id"] != "asks_for_help"], D), "行没了"
    assert P.matches_db(flip("body_question_marks", ">=2", status="no_signal"), D), "压着不下发的取值变了不影响 (D-127)"
    assert P.matches_db(flip("body_len_bucket", "<100", status="no_signal"), D), "v4 新压着的取值变了不影响 (D-197)"
    assert P.matches_db(flip("emoji_bucket", "1-3", status="no_signal"), D), "没下发的取值变了不影响"
    assert not P.matches_db(flip("brand_first_position", "中间", status="insufficient"), D), "「别这么写」那条的取值不再 validated"

    P._verified.clear()
    sb = _FV(rows)
    assert P.active_delivery(D["gate2_run"], explore=False, sb=sb)["patterns"]
    sb.rows = flip("asks_for_help", "是", status="reversed")
    assert P.active_delivery(D["gate2_run"], explore=False, sb=sb), "10 分钟内复用上一次的核对结果"
    assert sb.calls == 1
    assert not P.verified_against_db(sb, D, now=__import__("time").monotonic() + P.VERIFY_TTL_S + 1), "过期后重查"
    P._verified.clear()
    sb = _FV(RuntimeError("db down"))
    t0 = __import__("time").monotonic()
    assert P.verified_against_db(sb, D, now=t0) is False, "查不了 → 不下发"
    sb.rows = rows
    assert P.verified_against_db(sb, D, now=t0 + 10) is False and sb.calls == 1, "30 秒内不重查"
    assert P.verified_against_db(sb, D, now=t0 + P.VERIFY_RETRY_S + 1) is True, \
        "查不了只记 30 秒, 库一恢复就重新下发 —— 别让一次抖动把规律关掉 10 分钟 (codex review on #195)"
    P._verified.clear()
    print("  §3 下发开关: 探索臂 / 无结论 / 旧一轮 / 库里结果变了 / 查不了 都不下发 ✓")


def s4_version() -> None:
    cards = [{"source_note_id": "x", "curated_at": "2026-10-01"}]
    base = core.library_version(cards, gate2_run="g")
    assert core.library_version(cards, gate2_run="g", delivery=None, explore=False) == base
    dl = core.library_version(cards, gate2_run="g", delivery=P.delivery_digest(D))
    ex = core.library_version(cards, gate2_run="g", explore=True)
    assert len({base, dl, ex}) == 3
    D2 = json.loads(json.dumps(D))
    D2["patterns"][0]["instruction"] += "。"
    assert P.delivery_digest(D2) != P.delivery_digest(D), "改了一条规律, 规律版本得变"
    print("  §4 缓存版本: 规律 / 探索臂各自分开, 都没有时不变 ✓")


CARD = {"source_note_id": "n1", "tier": "爆", "brand": "B", "category": "c", "rank_score": 1.0,
        "curated_at": "2026-10-01", "is_curated": True, "hook_type": "h", "structure": "s",
        "why_it_worked": "w", "transferable_tactic": "t", "raw_excerpt": "e", "synthetic": False}


def s5_prompt() -> None:
    plain = core.build_system_blocks({}, [CARD])[0]["text"]
    assert "已验证规律" not in plain
    blk = core.build_system_blocks({}, [dict(CARD, validated_hits=["真实求助"])], D)[0]["text"]
    assert blk.startswith(core.ROLE_TASK_INSTR)
    assert blk.index("已验证规律") < blk.index("候选经验卡"), "规律段要在卡前面 (稳定前缀)"
    brand = next(p for p in D["patterns"] if p["id"] == "brand_placement")       # 按 id 取, 撤一条规律下标就变 (D-127)
    assert "命中已验证规律: 真实求助" in blk and brand["instruction"] in blk
    print("  §5 prompt: 规律段只在下发时出现、在卡前、卡面标命中 ✓")


def s6_end_to_end() -> None:
    seen: dict = {}
    writes: list = []
    core.get_supabase = lambda *a, **k: object()
    P.verified_against_db = lambda sb, d, **kw: True        # 对库那一步 §3 单测过; 这里只看它有没有被接上 (见下)
    core.latest_gate2_run = lambda sb: D["gate2_run"]
    core.fetch_candidates = lambda sb, **kw: [dict(CARD), dict(CARD, source_note_id="n2", rank_score=0.5)]
    core.get_cache = lambda sb, key: None
    core.put_cache = lambda sb, key, brief, lib_v, sel, **kw: writes.append((key, sel))
    P.fetch_answers = lambda sb, ids, d, **kw: {"n1": {"asks_for_help": "是"}}

    def llm(prompt, model, *, system=None, **kw):
        seen["system"] = "\n".join(b["text"] for b in system)
        return json.dumps({"selected": [{"source_note_id": "n1", "why_relevant": "r", "borrow_what": "真实求助"}]})
    core.call_anthropic = llm
    res = core.librarian_select_full({"consumer": "t", "project_id": "p"})
    assert res["patterns"] == [] and "已验证规律" not in seen["system"] and res["selected"][0]["validated_hits"] == [], \
        "不带 explore 的老消费方 (通道 1 / 旧版写作台) 不参与分臂、不下发规律"
    k_legacy = writes[-1][0]

    res = core.librarian_select_full({"consumer": "t", "project_id": "p", "explore": False})
    assert res["status"] == "ok" and [p["id"] for p in res["patterns"]] == [p["id"] for p in D["patterns"]]
    assert res["selected"][0]["validated_hits"] == ["真实求助"]
    assert "已验证规律" in seen["system"] and "命中已验证规律: 真实求助" in seen["system"]
    k_rules = writes[-1][0]

    res = core.librarian_select_full({"consumer": "t", "project_id": "p", "explore": True})
    assert res["patterns"] == [] and "已验证规律" not in seen["system"]
    assert res["selected"][0]["validated_hits"] == [] and writes[-1][0] not in (k_rules, k_legacy), "探索臂要另一份缓存"

    dry = core.librarian_select({"consumer": "t", "project_id": "p3", "explore": False}, dry_run=True)
    assert dry["patterns"] == len(D["patterns"]) and "命中已验证规律: 真实求助" in dry["prompt"], \
        "dry-run 要给出生产冷路径真发的 prompt, 包括命中标记 (codex review on #195)"

    shelf = core.fetch_candidates
    core.fetch_candidates = lambda sb, **kw: []
    res = core.librarian_select_full({"consumer": "t", "project_id": "p4", "explore": False})
    assert res["selected"] == [] and [p["id"] for p in res["patterns"]] == [p["id"] for p in D["patterns"]], \
        "书架空了规律照样给 (codex review on #195)"
    core.fetch_candidates = shelf

    P.verified_against_db = lambda sb, d, **kw: False
    res = core.librarian_select_full({"consumer": "t", "project_id": "p5", "explore": False})
    assert res["patterns"] == [] and "已验证规律" not in seen["system"], "馆员下发前要对库 (active_delivery 带 sb)"
    P.verified_against_db = lambda sb, d, **kw: True

    from datetime import datetime, timezone
    fresh = datetime.now(timezone.utc).isoformat()
    core.fetch_candidates = lambda sb, **kw: [dict(CARD), dict(CARD, source_note_id="n9", curated_at=fresh)]
    n_writes = len(writes)
    core.librarian_select_full({"consumer": "t", "project_id": "p6", "explore": False})
    assert len(writes) == n_writes, "新策展、还没抽特征的卡在里面: 这份命中不完整, 不写缓存 (codex review on #195)"
    core.fetch_candidates = lambda sb, **kw: [dict(CARD), dict(CARD, source_note_id="n9")]
    core.librarian_select_full({"consumer": "t", "project_id": "p6", "explore": False})
    assert len(writes) == n_writes + 1, "老卡没答案是永远没有, 照写缓存"
    # 两个抽取器是夜跑两步分开写的 (模型那一步 llm、下一步 code:v2, D-197): 新卡只答了一半 (只有 llm / 只有 code:v2)
    # 也不写缓存, 两个都答了才写。走真的 fetch_answers (假库 _NFA, 见 §8), 看它报上来的抽取器
    sha, xs = D["bank_sha256"], D["extractors"]

    def ans(x, q, a):
        return {"subject_id": "n9", "question_id": q, "answer": a, "extractor": x, "subject_type": "note",
                "run_tag": "primary", "bank_sha256": sha}
    llm_row, code_row = ans(xs["llm"], "asks_for_help", "是"), ans(xs["code"], "brand_first_position", "后20%")
    core.fetch_candidates = lambda sb, **kw: [dict(CARD), dict(CARD, source_note_id="n9", curated_at=fresh)]
    # code:v2 那一步跑过、只写了 NULL (比如没有品牌词表) 也算写过: 不然这张卡 48 小时都不进缓存
    code_null = ans(xs["code"], "brand_first_position", None)
    for i, (rows, cacheable) in enumerate((([llm_row], False), ([code_row], False), ([llm_row, code_row], True),
                                           ([llm_row, code_null], True))):
        P.fetch_answers = lambda sb, ids, d, _r=rows, **kw: FETCH_ANSWERS(_NFA(_r), ids, d, **kw)
        n_writes = len(writes)
        core.librarian_select_full({"consumer": "t", "project_id": f"p7{i}", "explore": False})
        assert (len(writes) == n_writes + 1) is cacheable, \
            f"新卡的答案只有 {[r['extractor'] for r in rows]}: 两个抽取器都答了才写缓存 (D-197 夜跑分两步写)"
    P.fetch_answers = lambda sb, ids, d, **kw: {"n1": {"asks_for_help": "是"}}
    core.fetch_candidates = shelf

    def boom(sb, ids, d, **kw):
        raise RuntimeError("db down")
    P.fetch_answers = boom
    n_writes = len(writes)
    res = core.librarian_select_full({"consumer": "t", "project_id": "p2", "explore": False})
    assert res["status"] == "ok" and res["selected"][0]["validated_hits"] == [] and res["patterns"]
    assert len(writes) == n_writes, "命中没查成的选择不许写缓存, 否则库恢复了也一直命中它 (codex review on #195)"
    print("  §6 端到端: 老消费方不下发; 规律臂: 规律进 system、卡带命中、响应带 patterns; 探索臂全不带且另缓存; dry-run 带命中; 空书架照给规律; 下发前对库; 新卡没答完 (两个抽取器缺一个也算) / 命中查询挂了照样选、不写缓存 ✓")


class _Cache:
    def __init__(self, rows):
        self.rows, self.deleted = rows, []
        self._like = None
        self._del = False
        self._upd = None
        self._not_null = None

    def schema(self, s):
        return self

    def table(self, t):
        self._like, self._del, self._upd, self._not_null = None, False, None, None
        return self

    @property
    def not_(self):
        return _Not(self)

    def update(self, vals):
        self._upd = vals
        return self

    def select(self, *a, **k):
        return self

    def delete(self):
        self._del = True
        return self

    def limit(self, *a):
        return self

    def like(self, col, pat):
        import fnmatch
        self._like = fnmatch.translate(pat.replace("%", "*"))
        return self

    def execute(self):
        import re
        hit = [r for r in self.rows if re.match(self._like, r["library_version"])
               and (self._not_null is None or r.get(self._not_null) is not None)]
        if self._del:
            self.deleted += hit
            self.rows = [r for r in self.rows if r not in hit]
        if self._upd is not None:
            for r in hit:
                r.update(self._upd)
        return type("R", (), {"data": hit, "count": len(hit)})()


class _Not:
    def __init__(self, q):
        self.q = q

    def is_(self, col, val):
        assert val == "null"
        self.q._not_null = col
        return self.q


def s7_http() -> None:
    src = (ROOT / "librarian" / "app.py").read_text(encoding="utf-8")
    # D-189 起回包先拼成 out 再按需加 external_shelf: 认的是「selected / status / patterns 三样都在回包里」
    assert 'out = {"selected": selected, "status": status, "patterns": patterns}' in src and "return out" in src
    assert "librarian_select_full" in src

    import prune_librarian_cache as prune
    cards = [{"source_note_id": "x", "curated_at": "2026-10-01"}]
    with_dl = core.library_version(cards, gate2_run="g", delivery=P.delivery_digest(D))
    plain = core.library_version(cards, gate2_run="g")
    explore = core.library_version(cards, gate2_run="g", explore=True)
    sb = _Cache([{"library_version": v, "selected": [{"source_note_id": "x"}],
                  "last_hit_at": "2026-10-22T08:05:21"} for v in (with_dl, plain, explore)])
    prune.prune_delivery(sb)
    by = {r["library_version"]: r for r in sb.rows}
    assert not sb.deleted and len(sb.rows) == 3, "D-126: 只作废不删行 —— 借阅流量灯靠这张表的 last_hit_at 数借阅"
    assert by[with_dl]["selected"] is None and by[with_dl]["last_hit_at"], "带规律下发的那行: selected 清空, 借阅时间留着"
    assert by[plain]["selected"] and by[explore]["selected"], "只作废带规律下发的那几行, 老消费方 / 探索臂的不动"
    lib_src = (ROOT / "librarian" / "core.py").read_text(encoding="utf-8")
    assert 'return res[0].get("selected")' in lib_src and "if cached is not None:" in lib_src, \
        "馆员要把 selected 为 NULL 的行当没命中 (重挑后按 cache_key 覆盖), 作废才等于删"
    wf = (ROOT / ".github" / "workflows" / "backfill-features.yml").read_text(encoding="utf-8")
    step = wf[wf.index("清掉带规律命中的馆员缓存"):]
    step = step[:step.index("      - name:")]
    assert "python prune_librarian_cache.py --delivery-only" in step and "always()" in step
    assert "reannotate == 'true'" in step and "run_tag == 'primary'" in step
    print("  §7 HTTP 响应带 patterns; primary 答案重抽后作废带规律的馆员缓存 (selected 清空、行留着) ✓")


class _NFA:
    """note_feature_answers 的假库: fetch_answers 用到的 eq / in_ 真的筛、range 真的切页, 记下 in_ 收到的抽取器;
    select 列了哪几列就只回哪几列 (少取 extractor 这一列, 缓存守卫在生产上会永远算没答完, 这里要红)。"""
    def __init__(self, rows):
        self.rows, self.extractor_args, self._cols = rows, [], None

    def schema(self, s):
        return self

    def table(self, t):
        self._f, self._r, self._cols = [], (0, 10 ** 9), None
        return self

    def select(self, cols="*", *a):
        self._cols = None if cols.strip() == "*" else [c.strip() for c in cols.split(",")]
        return self

    def eq(self, col, val):
        self._f.append((col, {val}))
        return self

    def in_(self, col, vals):
        if col == "extractor":
            self.extractor_args.append(list(vals))
        self._f.append((col, set(vals)))
        return self

    def order(self, *a, **k):
        return self

    def range(self, a, b):
        self._r = (a, b)
        return self

    def execute(self):
        hit = sorted((r for r in self.rows if all(r.get(c) in vs for c, vs in self._f)),
                     key=lambda r: (r["subject_id"], r["question_id"], r["extractor"]))
        page = hit[self._r[0]:self._r[1] + 1]
        if self._cols is not None:
            page = [{c: r[c] for c in self._cols if c in r} for r in page]
        return type("R", (), {"data": page})()


def s8_extractor_pin() -> None:
    import feature_bank as fb
    sha, llm = D["bank_sha256"], D["extractors"]["llm"]

    def row(nid, q, a, x, **kw):
        return {"subject_id": nid, "question_id": q, "answer": a, "extractor": x, "subject_type": "note",
                "run_tag": "primary", "bank_sha256": sha, **kw}
    rows = []
    # n1: v1 的「后20%」是连写标签的残渣, v2 去干净了是「未出现」(D-134 那 162 篇的样子) → 不是「品牌别硬插」的例子
    # n2: 品牌真在正文最后 20%, v1 / v2 一样 → 例子;  n3: v1 被残渣拉长算成「中间」, v2 是「后20%」→ 只在 v2 下是例子
    for nid, v1, v2 in (("n1", "后20%", "未出现"), ("n2", "后20%", "后20%"), ("n3", "中间", "后20%")):
        rows += [row(nid, "brand_first_position", v1, "code:v1"), row(nid, "brand_first_position", v2, "code:v2"),
                 row(nid, "brand_in_title", "否", "code:v1"), row(nid, "brand_in_title", "否", "code:v2")]
    rows += [row("n1", "asks_for_help", "是", llm), row("n2", "asks_for_help", "是", llm),
             # 不该被读到的: 别的 sha / 别的 run_tag / 外部帖 / 别的模型 —— 读到了 n4 就会出现
             row("n4", "brand_first_position", "后20%", D["extractors"]["code"], bank_sha256="0" * 64),
             row("n4", "brand_first_position", "后20%", D["extractors"]["code"], run_tag="gate2-x"),
             row("n4", "brand_first_position", "后20%", D["extractors"]["code"], subject_type="external_note"),
             row("n4", "asks_for_help", "是", "llm:some-other-model")]
    sb = _NFA(rows)
    ids = ["n1", "n2", "n3", "n4"]
    got = P.card_hits(FETCH_ANSWERS(sb, ids, D), D)
    assert sb.extractor_args and all(sorted(a) == sorted(D["extractors"].values()) for a in sb.extractor_args), \
        f"馆员取答案要钉批准层的两个抽取器, 收到 {sb.extractor_args}"
    want = {"n1": ["asks_for_help"], "n2": ["asks_for_help", "brand_placement"], "n3": ["brand_placement"]}
    if D["extractors"]["code"] == fb.CODE_EXTRACTOR_V2:
        assert got == want, f"按 code:v2 的答案算命中: {got}"
    # 反证: 同一批卡、批准层换回 code:v1 → 命中跟着变 (残渣那篇标上、被拉长那篇不标)。钉的是批准层, 不是写死在馆员里的
    v1 = json.loads(json.dumps(D))
    v1["extractors"]["code"] = fb.CODE_EXTRACTOR
    got_v1 = P.card_hits(FETCH_ANSWERS(_NFA(rows), ids, v1), v1)
    assert got_v1 == {"n1": ["asks_for_help", "brand_placement"], "n2": ["asks_for_help", "brand_placement"]}, got_v1
    assert got_v1 != got or D["extractors"]["code"] == fb.CODE_EXTRACTOR

    # 夜跑: 批准层读的代码抽取器, 新帖每晚都要有它的行。code:v1 是模型跑顺带写的; 别的要 features-sync 另写一遍 (D-179)
    code_x = D["extractors"]["code"]
    assert code_x in fb.CODE_EXTRACTORS, code_x
    wf = (ROOT / ".github" / "workflows" / "features-sync.yml").read_text(encoding="utf-8")
    if code_x != fb.CODE_EXTRACTOR:
        assert f'\\"code_extractor\\":\\"{code_x}\\"' in wf and f"--code-only --extractor {code_x}" in wf, \
            f"批准层读 {code_x} 的答案, 夜跑 features-sync 却不写它: 新帖永远没有 {code_x} 的行, 新卡标不上命中 (D-179)"
    print(f"  §8 抽取器钉死: 馆员只读 {sorted(D['extractors'].values())} 的答案 (残渣那篇不标、换回 code:v1 命中就变); "
          f"夜跑 features-sync 写 {code_x} ✓")


def main() -> int:
    s1_consistency()
    s2_hits()
    s3_switch()
    s4_version()
    s5_prompt()
    s6_end_to_end()
    s7_http()
    s8_extractor_pin()
    print("\ncheck_desk_delivery: 8 节全过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
