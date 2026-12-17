#!/usr/bin/env python3
"""CI 守卫 (python job): I-40 owner SQL schemas/notes_v1_36_on_demand_posthoc_backfill.sql 和 Python 判据对得上。

按需 B 族 5 个项目的飞书表回 TableIdNotFound, 补跑不了; owner SQL 在库里补上补跑本该写的 (D-175: 起量后干预只认做过的、
素人编号换成 _commenter_codes; 外加 comment_maintained 这一块库里能重算的另一条: 判据点 ⑤「评论状态」)。SQL 的判据是把
Python 的照抄一遍, 这里拿真的 Python 核同一份夹具:

  §1 labels: _common.posthoc_done_labels(格子) = 期望 (raw_extra 里的 爆帖控评置顶 / 爆帖置顶评论)
  §1b status: 「评论状态」一格交给真的 transform_row (放在 raw_extra 顶层跑一次、按未声明列放进 _undeclared 再跑一次) →
             写没写 起量后干预、reason 里是哪个词 = 期望 (⑤: str() 之后按 _COMMENT_MAINTAINED_STATUS 的顺序第一个含的)
  §1c undeclared: raw_extra._undeclared 整个是一个不是对象的值 (null / false / 0 / "" / [] / 非空数组 / 非空串 / 非零的数 / true)
             时真的 transform_row 怎么办 = 夹具写的: ok (同步的 `get("_undeclared") or {}` 当空, 和没有 _undeclared 时写的一样) /
             crash (_cm_cell 去里面找格子时 .get 崩) —— owner SQL 只在 crash 的上停 (pg 夹具 A 逐个核 i40_und_odd)
  §2 pins:   gate2_run.pinned_done_labels(TEXT) = 期望 (typed 列 pinned_comment 先还原成同步当时的值再判)
  §3 codes:  sync.commenter_codes(格子) = 期望
  §4 notes:  每一篇用这个项目自己的 mapping 跑一遍真的 transform_row (feishu 那一行):
             · db 就是旧同步存进库的样子 (pinned_comment 的 JSON 串 / raw_extra 里的格子 / 旧键 _comment_text_persona = 原格子);
             · 分类按 transform_row 写的 reason 一句一句认: ③ ④ 的句子 (posthoc: done / 格子非空却没有 = pending / 不沾),
               ⑤ 的句子 (status = 哪个词); 句子的顺序就是同步追加的顺序 (③ ④ 在前、⑤ 在后);
             · expect 的 comment_maintained* = transform_row 写的 (原来就有 routes 的: 合并、sorted()、reason 接在后面);
             · expect 的 raw_extra = db 去掉旧键、加上 transform_row 写的 _commenter_codes, 别的键原样;
             · 别的项目 / 不沾的篇 expect 就是 db。
             (SQL 那一半: scripts/check_on_demand_backfill_pg.py 在 sql job 里拿 owner SQL 真跑, 核同一份 expect)
  §5 SQL 文本: 5 个项目 = mapping 里 on_demand、表连不上的那 5 个 (不含 TXQ_phase1), 每个都把「随贴评论素人」映成
             _commenter_codes; 切分 / 待办正则和 Python 的一样, Python 的空白 (str.isspace 那 29 个字符) 一个不差;
             reason 三句 = transform_row ③ ④ 的原文、顺序同 _CM_POSTHOC_COLS; ⑤ 那一句的模板 = 真的 transform_row 对
             每个词写的那一句 (三个词套进去都对上); ⑤ 的词 = _COMMENT_MAINTAINED_STATUS、顺序一样, 而且全是可打印的非 ASCII
             字符 (SQL 按「某个字符串含这个词」找, 只在这个前提下才等于 Python 的 str() 里含; 见 owner SQL 文件头);
             写死的期望数合计 109 / 24 / 129 / 25 / 2,003、每个项目 max(③④, ⑤) ≤ 写的 ≤ ③④ + ⑤; owner SQL 和
             pg 夹具里每一处「109 / …」连写都是这一串 (说明、注释、报错不留旧数); 3 节 odd 用 i40_und_odd 判 _undeclared;
             夹具的期望数只在 CI 库名上认; 回滚段整段注释掉
  §6 接线: ci.yml sql job 有 seed → psql -f owner SQL → check 那一步、python job 跑本文件; 备份表登记在
             docs/backup-registry.md 和 verify #92; scripts/README.md Step 0c (已在生产执行过的一次性修正) 列了这份文件
  反证 (每次都跑): 置顶 TEXT 不还原直接判 / reason 改一个字 / 空白少一个 \\u3000 / 期望数改一个 / 登记册删掉 /
             项目列表多一个 TXQ_phase1 / 夹具期望数不看库名 / ⑤ 的词序换了 / ⑤ 的 reason 改一个字 / ⑤ 的词里混进 ASCII /
             ⑤ 的期望数改一个 / 夹具里 ⑤ 那句挪到置顶那句前面 / 夹具里 ⑤ 该命中的词换成位置在前的那个 /
             夹具里 _undeclared 的 Python 结论反过来写 (null 写成崩、非空数组写成当空) / 3 节 odd 不用 i40_und_odd /
             pg 夹具里一处合计还是旧的 109 / 28 / 2,003 → 红

跑法: python3 scripts/check_on_demand_backfill.py (仓库根目录或 scripts/ 都行)
"""
from __future__ import annotations

import copy
import json
import logging
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import yaml  # noqa: E402

import gate2_run  # noqa: E402
import sync_feishu_notes_to_truth_vault as s  # noqa: E402
from _common import _CM_POSTHOC_PENDING_RE, _CM_POSTHOC_SPLIT_RE, load_mapping, posthoc_done_labels  # noqa: E402

OWNER = ROOT / "schemas" / "notes_v1_36_on_demand_posthoc_backfill.sql"
CASES = json.loads((HERE / "check_on_demand_backfill_cases.json").read_text(encoding="utf-8"))
FIVE = ("HXZ_FB", "HXZ_QD", "NRT_phase2", "NRT_phase3", "NUC_phase1")
BACKUP = "truth_vault.backup_notes_i40_20261129"
CM_KEYS = ("comment_maintained", "comment_maintained_routes", "comment_maintained_reason")
PIN_REASON = f"[{s._CM_ROUTE_POSTHOC}] typed 列 pinned_comment 非空 = 做了置顶"
STATUS_COL = "评论状态"
NEEDLES = tuple(s._COMMENT_MAINTAINED_STATUS)
logging.disable(logging.WARNING)   # transform_row 对夹具里故意的形状打 warning, 这里只看结果


def run_row(project: str, feishu: dict, undeclared: tuple[str, ...] = ()) -> dict:
    """真的 transform_row, 用这个项目自己的 mapping; undeclared 里的列按未声明列跑 (D-055: 进 raw_extra._undeclared)。"""
    m = copy.deepcopy(load_mapping(project))
    if undeclared:
        m["project_specific_fields_to_raw_extra"] = [c for c in m.get("project_specific_fields_to_raw_extra") or []
                                                     if c not in undeclared]
        m["field_mapping"] = {k: v for k, v in m["field_mapping"].items() if k not in undeclared}
    note, _, _ = s.transform_row(m, "recCII40", feishu)
    return note


def status_template() -> tuple[str | None, list[str]]:
    """⑤ 那一句的模板 (词的位置写 %s), 从真的 transform_row 推: 每个词单独放进「评论状态」跑一遍, reason 只有一句,
    去掉这个词剩下的前后缀三个词都一样 → 模板。推不出来 (前后缀不一样 / 写了别的) → (None, 原因)。"""
    fails, tmpl = [], None
    for h in NEEDLES:
        flags = run_row("NUC_phase1", {STATUS_COL: h}).get("data_quality_flags") or {}
        r = flags.get("comment_maintained_reason") or ""
        if flags.get("comment_maintained_routes") != [s._CM_ROUTE_POSTHOC] or "; " in r or r.count(h) != 1:
            fails.append(f"「评论状态」= {h!r} 时 transform_row 写的不是一句 ⑤: {flags}")
            continue
        t = r.replace(h, "%s")
        if tmpl not in (None, t):
            fails.append(f"⑤ 的 reason 三个词套不进同一个模板: {tmpl!r} / {t!r}")
        tmpl = t
    return (None if fails else tmpl), fails


def needle_precondition(needles=NEEDLES) -> list[str]:
    """SQL 按「格子里某个字符串含这个词」找 ⑤; 只有词全是可打印的非 ASCII 字符时, 这才等于 Python 的「str(格子) 里含」
    (repr 原样留着这种字符, 加的引号 / 逗号 / 转义全是 ASCII)。"""
    bad = [h for h in needles if not h or any(ord(c) < 128 or not c.isprintable() for c in h)]
    return [f"§5 _COMMENT_MAINTAINED_STATUS 里有词不全是可打印的非 ASCII 字符 {bad}: owner SQL 的 i40_status_hit 不再等于 str() 里含"] if bad else []


def status_hit_of(flags: dict, tmpl: str) -> tuple[str | None, list[str]]:
    """reason 一句一句认: ⑤ 的句子 → 哪个词; 其余的句子原样回。"""
    hit, rest = None, []
    for part in (flags.get("comment_maintained_reason") or "").split("; ") if flags.get("comment_maintained") else []:
        hs = [h for h in NEEDLES if part == tmpl % h]
        if hs:
            hit = hs[0]
        else:
            rest.append(part)
    return hit, rest


def py_ws_class() -> str:
    """Python 的空白 (str.isspace) → PG 正则方括号里的写法 (连续的写成区间; 和 owner SQL 里的逐字比)。"""
    cps = [c for c in range(0x110000) if chr(c).isspace()]
    named = {9: r"\t", 10: r"\n", 11: r"\v", 12: r"\f", 13: r"\r", 32: " "}
    out, i = [], 0
    while i < len(cps):
        j = i
        while j + 1 < len(cps) and cps[j + 1] == cps[j] + 1 and cps[j] not in named and cps[j + 1] not in named:
            j += 1
        one = lambda c: named.get(c, f"\\u{c:04x}")  # noqa: E731
        out.append(one(cps[i]) if j == i else f"{one(cps[i])}-{one(cps[j])}" if j > i + 1 else one(cps[i]) + one(cps[j]))
        i = j + 1
    return "".join(out)


def merge_ref(old: dict | None, new: dict) -> dict:
    """原来就有 comment_maintained* 的篇: 同 _merge_risk_family 的合法 —— routes 并集 sorted(), reason 按 "; " 切开去重、新的接后面。"""
    out = dict(old or {})
    out["comment_maintained"] = True
    out["comment_maintained_routes"] = sorted(set(out.get("comment_maintained_routes") or []) | set(new["comment_maintained_routes"]))
    parts: list[str] = []
    for src in (out.get("comment_maintained_reason"), new["comment_maintained_reason"]):
        for part in str(src or "").split("; "):
            if part and part not in parts:
                parts.append(part)
    out["comment_maintained_reason"] = "; ".join(parts)
    return out


def undeclared_outcome(value) -> tuple[str, list[str]]:
    """raw_extra._undeclared 整个是 value 时真的 transform_row 怎么办: "ok" (同步的 `get("_undeclared") or {}` 当空, 照常跑) /
    "crash" (_cm_cell 去里面找格子时 .get 崩)。把「_undeclared」声明成进 raw_extra 的列, 值就原样进 raw_extra._undeclared
    (同步对没声明的列只会写对象, 这是唯一能让真的 transform_row 看到别的形状的办法)。"""
    m = copy.deepcopy(load_mapping("NUC_phase1"))
    m["project_specific_fields_to_raw_extra"] = [*(m.get("project_specific_fields_to_raw_extra") or []), "_undeclared"]
    row = {STATUS_COL: [], "_undeclared": value}
    try:
        note, _, _ = s.transform_row(m, "recCII40", row)
    except AttributeError as e:
        return ("crash", []) if "'get'" in str(e) else ("crash", [f"崩在别处: {e}"])
    rx = note.get("raw_extra") or {}
    fails = []
    if "_undeclared" not in rx or rx["_undeclared"] != value or type(rx["_undeclared"]) is not type(value):
        fails.append(f"值没原样进 raw_extra._undeclared ({rx}), 这一条核不了")
    if not isinstance(value, dict):
        base, _, _ = s.transform_row(load_mapping("NUC_phase1"), "recCII40", {STATUS_COL: []})
        if note.get("data_quality_flags") != base.get("data_quality_flags"):
            fails.append(f"不是对象却没当没有: {note.get('data_quality_flags')} ≠ 没有 _undeclared 时的 {base.get('data_quality_flags')}")
    return "ok", fails


def check_cases(cases: dict, pin_judge=gate2_run.pinned_done_labels) -> list[str]:
    fails: list[str] = []
    tmpl, tfails = status_template()
    if tmpl is None:
        return [f"§1b {f}" for f in tfails]
    for c in cases["labels"]:
        got = posthoc_done_labels(c["cell"])
        if got != c["done"]:
            fails.append(f"§1 labels/{c['id']}: posthoc_done_labels → {got}, 夹具写的 {c['done']}")
    for c in cases["pins"]:
        got = pin_judge(c["text"])
        if got != c["done"]:
            fails.append(f"§2 pins/{c['id']}: pinned_done_labels → {got}, 夹具写的 {c['done']}")
    for c in cases["status"]:
        for und in (False, True):
            note = run_row("NUC_phase1", {STATUS_COL: c["cell"]}, (STATUS_COL,) if und else ())
            rx = note.get("raw_extra") or {}
            where = (rx.get("_undeclared") or {}) if und else rx
            if STATUS_COL not in where or where[STATUS_COL] != c["cell"] or (not und and "_undeclared" in rx):
                fails.append(f"§1b status/{c['id']}: transform_row 没把这一格原样放在 {'_undeclared' if und else '顶层'}: {rx}")
            flags = note.get("data_quality_flags") or {}
            hit, rest = status_hit_of(flags, tmpl)
            if hit != c["hit"] or rest or set(flags) - set(CM_KEYS) \
                    or (hit and flags.get("comment_maintained_routes") != [s._CM_ROUTE_POSTHOC]):
                fails.append(f"§1b status/{c['id']}{' (_undeclared)' if und else ''}: transform_row 写了 {flags}, 夹具写的命中 {c['hit']!r}")
    for c in cases["undeclared"]:
        got, why = undeclared_outcome(c["value"])
        if got != c["python"] or why:
            fails.append(f"§1c undeclared/{c['id']}: transform_row 对 _undeclared = {c['value']!r} 是 {got} {why}, 夹具写的 {c['python']}")
    und_kinds = {k: sum(c["python"] == k and not isinstance(c["value"], dict) for c in cases["undeclared"]) for k in ("ok", "crash")}
    if min(und_kinds.values()) < 3:
        fails.append(f"§1c 夹具里不是对象的 _undeclared 太少 (Python 当空的 / 会崩的各要 3 个以上) {und_kinds}")
    for c in cases["codes"]:
        got = s.commenter_codes(c["cell"])
        if got != c["codes"]:
            fails.append(f"§3 codes/{c['id']}: commenter_codes → {got}, 夹具写的 {c['codes']}")
    for n in cases["notes"]:
        tag, db = f"§4 notes/{n['id']}", n["db"]
        if n.get("other_project"):
            if n["project"] in FIVE or not n.get("untouched"):
                fails.append(f"{tag}: 别的项目的篇要不在那 5 个里、且标 untouched")
            continue
        if n["project"] not in FIVE:
            fails.append(f"{tag}: 项目 {n['project']} 不在那 5 个里")
            continue
        note = run_row(n["project"], n["feishu"], tuple(n.get("undeclared") or ()))
        rx_new = note.get("raw_extra") or {}
        rx_db = db["raw_extra"] or {}
        # db 就是旧同步存的样子
        pin = note.get("pinned_comment")
        if isinstance(pin, (list, bool)):
            ok = db["pinned_comment"] is not None and json.loads(db["pinned_comment"]) == pin
        else:
            ok = db["pinned_comment"] == pin
        if not ok:
            fails.append(f"{tag}: db.pinned_comment {db['pinned_comment']!r} 不是同步存 {pin!r} 的样子")
        for col in (*s._CM_POSTHOC_COLS, STATUS_COL):
            if rx_new.get(col) != rx_db.get(col) or (rx_new.get("_undeclared") or {}).get(col) != (rx_db.get("_undeclared") or {}).get(col):
                fails.append(f"{tag}: db.raw_extra 里「{col}」的位置 / 值和同步存的不一样")
        if "随贴评论素人" in n["feishu"]:
            if rx_db.get("_comment_text_persona") != n["feishu"]["随贴评论素人"]:
                fails.append(f"{tag}: db 的旧键 _comment_text_persona 该是原格子")
        elif "_comment_text_persona" in rx_db:
            fails.append(f"{tag}: feishu 里没有「随贴评论素人」, db 却有旧键")
        # 分类: reason 一句一句认 (③ ④ 的句子 / ⑤ 的句子), ⑤ 只能在最后 (同步先判 ③ ④、再判 ⑤)
        flags = note.get("data_quality_flags") or {}
        hit, rest = status_hit_of(flags, tmpl)
        cells = [n["feishu"].get(c) for c in (*s._CM_POSTHOC_COLS,)]
        kind = "done" if rest else "pending" if any(v not in (None, "", []) for v in cells) else None
        if kind != n["posthoc"]:
            fails.append(f"{tag}: transform_row 判成 {kind}, 夹具写的 {n['posthoc']}")
        if hit != n.get("status"):
            fails.append(f"{tag}: transform_row 的 ⑤ 命中 {hit!r}, 夹具写的 {n.get('status')!r}")
        if hit and not flags["comment_maintained_reason"].endswith(tmpl % hit):
            fails.append(f"{tag}: ⑤ 那一句该接在最后: {flags['comment_maintained_reason']}")
        # 期望
        if flags.get("comment_maintained"):
            new_cm = {k: flags[k] for k in CM_KEYS}
            if set(flags) - set(CM_KEYS):
                fails.append(f"{tag}: transform_row 还写了别的旗子 {sorted(set(flags) - set(CM_KEYS))}, 夹具别带会触发别的规则的格子")
            old = db["data_quality_flags"]
            if n.get("merge"):
                want_dqf = merge_ref(old, new_cm)
            else:
                if any(k in (old or {}) for k in CM_KEYS):
                    fails.append(f"{tag}: db 里原来就有 comment_maintained*, 要标 merge")
                want_dqf = {**(old or {}), **new_cm}
        else:
            want_dqf = db["data_quality_flags"]
        want_rx = {k: v for k, v in rx_db.items() if k not in ("_comment_text_persona", "_commenter_codes")}
        if "_commenter_codes" in rx_new:
            want_rx["_commenter_codes"] = rx_new["_commenter_codes"]
        exp = db if n.get("untouched") else n.get("expect")
        if exp is None:
            fails.append(f"{tag}: 没写 expect")
            continue
        if n.get("untouched") and (want_dqf != db["data_quality_flags"] or want_rx != (db["raw_extra"] or {})):
            fails.append(f"{tag}: 标了 untouched, 可同步会改它")
        if exp["data_quality_flags"] != want_dqf:
            fails.append(f"{tag}: expect.data_quality_flags {exp['data_quality_flags']} ≠ 同步会写的 {want_dqf}")
        if (exp["raw_extra"] or {}) != want_rx:
            fails.append(f"{tag}: expect.raw_extra {exp['raw_extra']} ≠ 同步会写的 {want_rx}")
    kinds = {k: sum(n.get("posthoc") == k for n in cases["notes"]) for k in ("done", "pending")}
    kinds["status"] = sum(bool(n.get("status")) for n in cases["notes"])
    kinds["status_and_cells"] = sum(bool(n.get("status")) and n.get("posthoc") is not None for n in cases["notes"])
    if min(kinds.values()) < 3:
        fails.append(f"§4 夹具里做过 / 只有待办 / ⑤ 命中 / ⑤ 和格子都有的篇太少 {kinds}")
    return fails


def check_sql(src: str, needles=NEEDLES) -> list[str]:
    fails: list[str] = needle_precondition(needles)
    # 5 个项目 = on_demand 而且不是 TXQ_phase1 (它的表还在, 照常补跑)
    lists = re.findall(r"project_id IN \(([^)]*)\)", src)
    want = ", ".join(f"'{p}'" for p in FIVE)
    if not lists or any(x != want for x in lists):
        fails.append(f"§5 owner SQL 里的项目列表不是 ({want}): {lists}")
    for p in FIVE:
        m = yaml.safe_load((ROOT / "mappings" / f"{p}.yaml").read_text(encoding="utf-8"))
        if (m.get("sync_config") or {}).get("sync_interval") != "on_demand":
            fails.append(f"§5 {p} 不是 on_demand 了 —— 夜跑会补跑它, 本文件不该再碰")
        if (m.get("field_mapping") or {}).get("随贴评论素人") != "_commenter_codes":
            fails.append(f"§5 {p} 的 mapping 没把「随贴评论素人」映成 _commenter_codes")
    exp_rows = re.findall(r"\('(\w+)',\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)",
                          src.split("INSERT INTO i40_expect VALUES", 1)[-1].split(";", 1)[0])
    if sorted(r[0] for r in exp_rows) != list(FIVE):
        fails.append(f"§5 期望数表的项目不对: {exp_rows}")
    sums = [sum(int(r[i]) for r in exp_rows) for i in (1, 2, 3, 4, 5)]
    if sums != [109, 24, 129, 25, 2003]:
        fails.append(f"§5 写死的期望数合计 {sums}, 该是 109 / 24 / 129 / 25 / 2,003 (11-29 只读)")
    for r in exp_rows:
        done, hit, cm = int(r[1]), int(r[2]), int(r[3])
        if not max(done, hit) <= cm <= done + hit:
            fails.append(f"§5 {r[0]} 要写的 {cm} 篇不在 max(③④ {done}, ⑤ {hit}) 和两者之和之间")
    if "(109 / 24 / 129 / 25 / 2,003)" not in src:
        fails.append("§5 期望数表的合计自检没跟着改 (109 / 24 / 129 / 25 / 2,003)")
    if "(current_database() LIKE 'tv\\_ci%' OR current_database() IN ('tv_repair', 'tv_full_ci'))" not in src:
        fails.append("§5 夹具给的期望数 (tv.i40_expected) 要只在 CI 库名上认")
    ws = py_ws_class()
    if src.count(f"[{ws}]+") < 2 or src.count(f"[{ws}、,，;；/]+") != 1:
        fails.append(f"§5 owner SQL 里的空白不是 Python 那一组 ({ws})")
    if s._COMMENTER_CODE_SPLIT_RE.pattern != r"[\s、,，;；/]+":
        fails.append(f"§5 commenter_codes 的切分正则变了 ({s._COMMENTER_CODE_SPLIT_RE.pattern}), owner SQL 跟着改")
    if f"'{_CM_POSTHOC_SPLIT_RE.pattern}'" not in src:
        fails.append(f"§5 owner SQL 里没有 posthoc 切分正则 '{_CM_POSTHOC_SPLIT_RE.pattern}'")
    if f"!~ '{_CM_POSTHOC_PENDING_RE.pattern}'" not in src:
        fails.append(f"§5 owner SQL 里没有待办正则 !~ '{_CM_POSTHOC_PENDING_RE.pattern}'")
    tmpl, tfails = status_template()
    fails += [f"§5 {f}" for f in tfails]
    want_reasons = [f"[{s._CM_ROUTE_POSTHOC}] 挂了爆帖控评/置顶列「{c}」" for c in s._CM_POSTHOC_COLS] + [PIN_REASON, tmpl]
    got_reasons = re.findall(r"\(\d, '[^']*',\s*'(\[[^']*)'\)", src)
    if got_reasons != want_reasons:
        fails.append(f"§5 reason 四句 {got_reasons} ≠ 同步写的 {want_reasons}")
    m = re.search(r"unnest\(ARRAY\[([^\]]*)\]\) WITH ORDINALITY AS h\(w, o\)", src)
    got_needles = re.findall(r"'([^']*)'", m.group(1)) if m else None
    if got_needles != list(needles):
        fails.append(f"§5 owner SQL ⑤ 的词 {got_needles} ≠ _COMMENT_MAINTAINED_STATUS {list(needles)} (顺序也要一样: 第一个含的才算)")
    if "pg_temp.i40_status_hit(pg_temp.i40_cm_cell(n.raw_extra, '评论状态'))" not in src:
        fails.append("§5 ⑤ 的格子要和同步的 _cm_cell 一样取 (顶层是空就看 _undeclared)")
    if "CASE WHEN pg_temp.i40_und_odd(s.rx) THEN" not in src:
        fails.append("§5 3 节 odd 要用 i40_und_odd 判 _undeclared (只在 Python 会崩的形状上停; pg 夹具 A 逐个核它)")
    if src.count(f"'[\"{s._CM_ROUTE_POSTHOC}\"]'") < 3:
        fails.append(f"§5 route 名不是 {s._CM_ROUTE_POSTHOC}")
    m = re.search(r"-- >>> i40 undo\n(.*?)-- <<< i40 undo", src, re.S)
    if not m or any(ln and not ln.startswith("-- ") for ln in m.group(1).splitlines()):
        fails.append("§5 回滚段要在 -- >>> i40 undo / -- <<< i40 undo 之间, 整段注释掉")
    if BACKUP not in src or "ON CONFLICT (note_id) DO NOTHING" not in src or "ENABLE ROW LEVEL SECURITY" not in src:
        fails.append("§5 备份表 / 只补一次 / RLS 少了一样")
    return fails


TOTALS = "109 / 24 / 129 / 25 / 2,003"


def check_totals_text(texts: dict[str, str]) -> list[str]:
    """写死的期望数合计在 owner SQL / pg 夹具的说明、注释、报错里抄了好几处: 每一处「109 / …」连写都得是现在这一串
    (改期望数时漏改一处, 读的人就照着旧数核)。"""
    fails: list[str] = []
    for name, text in texts.items():
        chains = re.findall(r"(?<![\d,])109(?: / [\d,]+)+", text)
        if not chains:
            fails.append(f"§5 {name} 里找不到写死的期望数合计 ({TOTALS})")
        for c in chains:
            if c != TOTALS:
                fails.append(f"§5 {name} 里有一处合计是旧的「{c}」, 该是 {TOTALS}")
    return fails


def check_wiring(ci: str, registry: str, verify: str, readme: str) -> list[str]:
    fails: list[str] = []
    step = ("python3 scripts/check_on_demand_backfill_pg.py seed\n"
            "          psql -v ON_ERROR_STOP=1 -q -f schemas/notes_v1_36_on_demand_posthoc_backfill.sql\n"
            "          python3 scripts/check_on_demand_backfill_pg.py check")
    if step not in ci:
        fails.append("§6 ci.yml sql job 少了 seed → psql -f owner SQL → check 那三行")
    if "python3 scripts/check_on_demand_backfill.py" not in ci:
        fails.append("§6 ci.yml python job 没跑 check_on_demand_backfill.py")
    i_owner, i_verify = ci.find(step), ci.find("python3 scripts/check_verify_rows_pg.py")
    if i_owner < 0 or i_verify < i_owner:
        fails.append("§6 夹具那一步要在 check_verify_rows_pg.py (#92 / #92b) 之前, 备份表才会被它一起核")
    pat = r"^truth_vault\.backup_notes_i40_20261129$"
    if f"`{pat}`" not in registry:
        fails.append(f"§6 docs/backup-registry.md 没登记 {pat}")
    if f"('{pat}')" not in verify:
        fails.append(f"§6 verify_supabase_state.sql #92 的 VALUES 没有 {pat}")
    if not re.fullmatch(pat, BACKUP):
        fails.append("§6 登记的规则配不上备份表名")
    if "#   - schemas/notes_v1_36_on_demand_posthoc_backfill.sql" not in readme:
        fails.append("§6 scripts/README.md Step 0c 没列 notes_v1_36_on_demand_posthoc_backfill.sql")
    return fails


def swap_status_first(cases: dict) -> dict:
    """反证用: 夹具里一篇 ③ ④ 和 ⑤ 都有的, 把 ⑤ 那句挪到前面 (同步不是这个顺序)。"""
    out = copy.deepcopy(cases)
    n = next(x for x in out["notes"] if x["id"] == "nuc_pin_and_status")
    parts = n["expect"]["data_quality_flags"]["comment_maintained_reason"].split("; ")
    n["expect"]["data_quality_flags"]["comment_maintained_reason"] = "; ".join(parts[::-1])
    return out


def status_by_position(cases: dict) -> dict:
    """反证用: ⑤ 按字符串里先出现的词算 (同步是按 _COMMENT_MAINTAINED_STATUS 的顺序) —— 夹具改成那样必须红。"""
    out = copy.deepcopy(cases)
    c = next(x for x in out["status"] if x["id"] == "order_is_tuple_order_not_position")
    c["hit"] = min((h for h in NEEDLES if h in c["cell"]), key=c["cell"].index)
    return out


def flip_undeclared(cases: dict, cid: str) -> dict:
    """反证用: 夹具里一个 _undeclared 形状的 Python 结论反过来写 (ok ↔ crash) —— 真的 transform_row 不是那样, 必须红。"""
    out = copy.deepcopy(cases)
    c = next(x for x in out["undeclared"] if x["id"] == cid)
    c["python"] = "crash" if c["python"] == "ok" else "ok"
    return out


def main() -> int:
    src = OWNER.read_text(encoding="utf-8")
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    registry = (ROOT / "docs" / "backup-registry.md").read_text(encoding="utf-8")
    verify = (ROOT / "scripts" / "verify_supabase_state.sql").read_text(encoding="utf-8")
    readme = (ROOT / "scripts" / "README.md").read_text(encoding="utf-8")
    pg_src = (HERE / "check_on_demand_backfill_pg.py").read_text(encoding="utf-8")
    totals_texts = {"owner SQL": src, "pg 夹具 check_on_demand_backfill_pg.py": pg_src}
    fails = check_cases(CASES) + check_sql(src) + check_totals_text(totals_texts) + check_wiring(ci, registry, verify, readme)
    # 反证: 改坏之后必须红
    ws = py_ws_class()
    mutants = {
        "置顶 TEXT 不还原、直接按串判": lambda: check_cases(CASES, pin_judge=posthoc_done_labels),
        "reason 改一个字": lambda: check_sql(src.replace("= 做了置顶'", "= 置顶了'", 1)),
        "空白少一个 \\u3000": lambda: check_sql(src.replace(ws, ws.replace("\\u3000", ""), 1)),
        "期望数改一个": lambda: check_sql(src.replace("('NUC_phase1', 71,  3, 72, 10, 642)", "('NUC_phase1', 82,  3, 72,  0, 642)", 1)),
        "⑤ 的期望数改一个": lambda: check_sql(src.replace("('NRT_phase2',  0, 17, 17,  0, 472)", "('NRT_phase2',  0,  0,  0,  0, 472)", 1)),
        "⑤ 的词序换了": lambda: check_sql(src.replace("ARRAY['改评发布', '二次评论', '改评显示']", "ARRAY['二次评论', '改评发布', '改评显示']", 1)),
        "⑤ 的 reason 改一个字": lambda: check_sql(src.replace("= 起量后的二次干预'", "= 起量后二次干预'", 1)),
        "⑤ 的词里混进 ASCII": lambda: needle_precondition((*NEEDLES, "OK")),
        "夹具里 ⑤ 那句挪到置顶那句前面": lambda: check_cases(swap_status_first(CASES)),
        "夹具里 ⑤ 该命中的词换成位置在前的那个": lambda: check_cases(status_by_position(CASES)),
        "夹具里 _undeclared = null 写成 Python 会崩": lambda: check_cases(flip_undeclared(CASES, "null")),
        "夹具里 _undeclared = 非空数组写成 Python 当空": lambda: check_cases(flip_undeclared(CASES, "list")),
        "3 节 odd 不用 i40_und_odd": lambda: check_sql(src.replace("CASE WHEN pg_temp.i40_und_odd(s.rx) THEN", "CASE WHEN false THEN", 1)),
        "pg 夹具里一处合计还是旧的 109 / 28 / 2,003": lambda: check_totals_text(
            {**totals_texts, "pg": pg_src.replace(f"写死的 {TOTALS}", "写死的 109 / 28 / 2,003", 1)}),
        "备份登记册删掉这一条": lambda: check_wiring(ci, registry.replace("backup_notes_i40_20261129", "backup_notes_i4x_20261129"),
                                             verify, readme),
        "项目列表多一个 TXQ_phase1": lambda: check_sql(src.replace("'NUC_phase1')", "'NUC_phase1', 'TXQ_phase1')", 1)),
        "夹具期望数不看库名": lambda: check_sql(src.replace(
            " AND (current_database() LIKE 'tv\\_ci%' OR current_database() IN ('tv_repair', 'tv_full_ci'))", "", 1)),
    }
    for name, fn in mutants.items():
        if not fn():
            fails.append(f"反证没红: {name}")
    for f in fails:
        print("  ❌", f)
    if fails:
        print(f"❌ I-40 owner SQL v1_36: {len(fails)} 条不过")
        return 1
    print(f"✅ I-40 owner SQL v1_36: {len(CASES['labels'])} 个格子 / {len(CASES['pins'])} 个置顶 TEXT / {len(CASES['status'])} 个评论状态"
          f" / {len(CASES['undeclared'])} 个 _undeclared 形状 / {len(CASES['codes'])} 个编号格子"
          f"和 Python 判据一致, {len(CASES['notes'])} 篇的期望 = transform_row 会写的; SQL 文本 / 接线都对; {len(mutants)} 条反证都红了")
    return 0


if __name__ == "__main__":
    sys.exit(main())
