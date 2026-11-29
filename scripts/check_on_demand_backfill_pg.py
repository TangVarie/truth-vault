#!/usr/bin/env python3
"""schemas/notes_v1_36_on_demand_posthoc_backfill.sql (I-40, owner SQL) 在真 Postgres 上的夹具与反证。ci.yml sql job 一步三行:

    python3 scripts/check_on_demand_backfill_pg.py seed
    psql -v ON_ERROR_STOP=1 -q -f schemas/notes_v1_36_on_demand_posthoc_backfill.sql      ← 第一遍 (部署清单守卫 §3 认这一行)
    python3 scripts/check_on_demand_backfill_pg.py check

只在一次性的库上跑 (库名 tv_ci 开头, 或 tv_repair / tv_full_ci; 不对就停、什么都不改)。只用标准库, 走 psql。
夹具全是合成的, 行号带 CI_I40_ 前缀, 读 scripts/check_on_demand_backfill_cases.json (python job 的
scripts/check_on_demand_backfill.py 拿真的 Python 判据和 transform_row 核过同一份期望)。

seed: 清掉上一次的夹具和备份表 → 铺 5 个项目 + TXQ_phase1 (不在范围里) 的合成篇 → 把夹具的期望数写进库级设置
      tv.i40_expected (owner SQL 只在 CI 库名上认它; 生产认写死的 109 / 24 / 129 / 25 / 2,003) → 模拟最坏的默认授权。
check (第一遍之后):
  A  判据对齐: SQL 的 i40_done_labels / i40_pin_cell / i40_codes / i40_status_hit 和 json 里的期望 (= Python) 逐条一样
     (⑤ 的每一格再放进 raw_extra._undeclared 经 i40_cm_cell 判一次); 认不了的格子形状 (数字、嵌套、text 不是字符串) 回 NULL;
     raw_extra._undeclared 整个是一个值时 i40_und_odd 停不停 = Python 崩不崩 (json 的 undeclared, python job §1c 拿真的
     transform_row 核过), 不是对象的 i40_cm_cell 都当没有 (回 NULL)
  B  第一遍的结果: 每一篇的 data_quality_flags / raw_extra 逐字节等于期望 —— 做过的写 起量后干预 (原有 routes 合并、
     按码位排、reason 接在后面), 只有待办 / 做不成的不写, 逗号 / 顿号 / 换行 / 全角分号都切; 评论状态命中的也写, 那一句
     接在置顶 / 控评那几句后面 (按 改评发布 / 二次评论 / 改评显示 的顺序第一个含的, 不是位置在前的; 在 _undeclared 里的
     也认; 富文本拆成两段的不算); 旧键换成 _commenter_codes;
     别的键、pinned_comment、TXQ_phase1 一个字不变; 备份表正好是改了的那几篇、存的是改之前的整份、reason 对;
     备份表开了 RLS、默认授权下 anon / authenticated 碰不到, 表注释里有回滚
  C  第二遍: 打「都已经跑过」, 一行不改 (updated_at、audit_log 行数、备份表都不变)
  D  不给夹具的期望数 (设成空) → 用写死的 109 / 24 / 129 / 25 / 2,003 → 对不上, RAISE「库变了」, 一行不改
  E  期望数差 1 (NUC_phase1 的四个数各 +1 一次: 做过的 / 评论状态命中的 / 要写的 / 只有待办的) → 各自 RAISE「库变了」, 一行不改
  F  跑过之后改了一半 (一篇做过的 起量后干预 被拿掉) → RAISE「改了一半」, 一行不改
  G  认不了的格子: owner SQL 3 节 odd 的每一条各插一篇 (旧键 12.5 / 置顶格子 [5] / pinned_comment 带 NaN /
     data_quality_flags、raw_extra 不是对象 / raw_extra._undeclared 是非空数组 / 原有 routes 是字符串、里有数字 / 原有 reason
     不是字符串), 一次一篇, 期望数照「拿掉这条检查时会数出来的」给 → 各自 RAISE「格子形状本文件认不了」并点名这一篇、这一条,
     一行不改; 反面: _undeclared 是 Python 当空的 null / false / 0 / 0.0 / "" / [] 的一篇, 各插一次 → 不停, 打「都已经跑过」, 一行不改
  H  文件末尾注释掉的回滚整段照跑 → 每一篇回到改之前的样子 (只还原那 5 个键); 这时 5 个项目都还没跑, 再动 NUC_phase1
     一篇, 'pending' 的三个条件各拦一种 (一篇做过的已是跑过的样子、旧键都在 / 一篇旧键被手删 / 一篇旧键旁边已有
     _commenter_codes) → 各自 RAISE「改了一半」、一行不改, 还原; 再跑一遍 owner SQL → 又是 B 的结果,
     备份表还是第一遍那几行 (backed_up_at 不变)
收尾: 夹具的篇、它们的 audit_log、空项目删掉; 库级设置 RESET; 备份表留着 —— ci.yml 最后一步 check_verify_rows_pg.py 的
#92 = 0 (登记了) / #92b = 0 (客户端角色碰不到) 连它一起核。

反证 (11-29 实跑 50 条, 把 owner SQL 改坏之后, 除「夹具期望数不看库名」那一条都红; ⑤ 那 15 条之后的 4 条是 _undeclared 的):
  · 切分正则去掉顿号 → A 红; 去掉 \\n → 第一遍的数就对不上, RAISE (CI 里 psql 那一行红)
  · 待办正则去掉 ^ (「补控成功后待复查」被当成待办) → A 红
  · pinned_comment 不还原、直接 to_jsonb(TEXT) 判 → 第一遍的数对不上, RAISE
  · routes 不按码位排 / 原有 routes 被覆盖 / 原有 reason 被覆盖 → B、H 红 (nuc_merge_existing_route)
  · 编号不去重 / 整数写成 15.0 → A、B 红           · 不限项目 → B 红 (TXQ_phase1 被改)
  · 删旧键时没删 → B、C、E、G 红                   · 空编号也写 [] → B 红
  · 备份每遍都插 (去掉 ON CONFLICT) → H 红 (回滚后再跑主键冲突)
  · 去掉期望数检查 → D、E 红                       · 'mixed' 当成 'pending' / 没跑过的都当 'pending' → F、H 红
  · 'pending' 拿掉一个条件 (a_todo = want_cm / b_todo = want_persona / has_codes_key = 0, 各拿一个) → H 那一种红
  · 认不了的形状不停 → G 红                        · 去掉 REVOKE → B 红
  · 3 节 odd 拿掉任何一条 (置顶格子 / 旧键 / NaN / data_quality_flags / raw_extra / raw_extra._undeclared / reason /
    routes 整条, 或 routes 只看是不是数组) → G 那一篇红
  · 回滚段不还原 comment_maintained* → H 红
  · ⑤ 词序换了 / 命中几个写几个 (不停在第一个) → A 红 (all_three_first_wins / order_is_tuple_order_not_position)
  · ⑤ 把各段字符串拼起来再找 → A 红 (list_split_across_elements、object_key); 只认顶层字符串格 → 第一遍的数对不上, RAISE;
    不看对象的键 → A 红 (object_key)
  · ⑤ 的格子不经 i40_cm_cell (不看 _undeclared) → 第一遍的数对不上, RAISE (nrt2_status_undeclared)
  · ⑤ 那一句排到置顶 / 控评那几句前面 / 差一个字 / 总写第一个词 → B 红; 命中了却不写那一句 / 只在 ③ ④ 也命中时才写
    → 第一遍的数对不上, RAISE
  · 'pending' 还拿 ③ ④ 的数比 a_todo → 第一遍就 RAISE「改了一半」 · 不核 ⑤ 命中数 / 不核要写的数 → E 那一种红
  · 夹具期望数不看库名 (生产也认) → 这里测不出 (CI 的库名总是对的), 由 check_on_demand_backfill.py §5 守 (它的反证会红)
  · _undeclared 是 Python 当空的值也停 (i40_und_odd 回到只看是不是对象) → A、G 反面红; 只拿掉 '0' 或 'false' 那一个
    → A 红 (zero / zero_float, false)、G 反面红; i40_und_odd 总回 false → A 红、G 红 (odd_und)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OWNER = ROOT / "schemas" / "notes_v1_36_on_demand_posthoc_backfill.sql"
CASES = json.loads((HERE / "check_on_demand_backfill_cases.json").read_text(encoding="utf-8"))
PSQL = ["psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1"]
P = "CI_I40_"
FIVE = ("HXZ_FB", "HXZ_QD", "NRT_phase2", "NRT_phase3", "NUC_phase1")
BACKUP = "truth_vault.backup_notes_i40_20261129"
DEFAULT_GRANT = "ALTER DEFAULT PRIVILEGES IN SCHEMA truth_vault GRANT SELECT, INSERT ON TABLES TO anon, authenticated;"
UNDO_DEFAULT_GRANT = "ALTER DEFAULT PRIVILEGES IN SCHEMA truth_vault REVOKE SELECT, INSERT ON TABLES FROM anon, authenticated;"
FAILS: list[str] = []


def J(obj) -> str:
    """Python 对象 → SQL 里的 jsonb 字面量 (None → SQL NULL)。"""
    if obj is None:
        return "NULL::jsonb"
    return "$j$" + json.dumps(obj, ensure_ascii=False) + "$j$::jsonb"


def T(s) -> str:
    return "NULL::text" if s is None else "($j$" + json.dumps(s, ensure_ascii=False) + "$j$::jsonb #>> '{}')"


def sql(text: str) -> str:
    res = subprocess.run(PSQL, input=text, text=True, capture_output=True, timeout=120)
    if res.returncode:
        raise SystemExit(f"psql 失败:\n{res.stderr[-2000:]}\n--- 输入开头:\n{text[:400]}")
    return res.stdout.strip()


def last_json(out: str):
    """psql -At 的最后一行是 JSON (jsonb 里的 \\u2028 之类是原样字符, 只按 \\n 切)。"""
    return json.loads([x for x in out.split("\n") if x.strip()][-1])


def run_owner(override: str | None = "keep", pre: str = "") -> subprocess.CompletedProcess:
    """跑一遍 owner SQL。override: "keep" = 用库级设置 (seed 写的); 别的字符串 = 这一个会话 SET 成它 ("" = 不给)。"""
    args = list(PSQL)
    if override != "keep":
        args += ["-c", f"SET tv.i40_expected = '{override}'"]
    if pre:
        args += ["-c", pre]
    return subprocess.run(args + ["-f", str(OWNER)], text=True, capture_output=True, timeout=120)


def want(ok: bool, msg: str) -> None:
    if not ok:
        FAILS.append(msg)
        print("  ❌", msg)


def guard_db() -> None:
    db = os.environ.get("PGDATABASE") or sql("SELECT current_database()")
    if not (db.startswith("tv_ci") or db in ("tv_repair", "tv_full_ci")):
        raise SystemExit(f"I-40 夹具只在一次性的 CI 库上跑, 现在连的是 {db}: 停, 什么都没改")


def expected_counts(extra: dict | None = None) -> dict:
    """{项目: [③④ 做过的, ⑤ 命中的, 要写 起量后干预 的, 格子非空却什么都不写的, 带旧键的]} (owner SQL 2 节那五列)。"""
    out = {p: [0, 0, 0, 0, 0] for p in FIVE}
    for n in CASES["notes"]:
        if n.get("other_project"):
            continue
        c = out[n["project"]]
        done, hit = n["posthoc"] == "done", bool(n.get("status"))
        c[0] += done
        c[1] += hit
        c[2] += done or hit
        c[3] += n["posthoc"] == "pending" and not hit
        c[4] += "_comment_text_persona" in (n["db"]["raw_extra"] or {})
    for p, d in (extra or {}).items():
        out[p] = [a + b for a, b in zip(out[p], d)]
    return out


def compact(obj) -> str:
    return json.dumps(obj, separators=(",", ":"))


def snapshot() -> dict:
    return last_json(sql(f"""
        SELECT jsonb_build_object(
          'notes', (SELECT jsonb_object_agg(note_id, jsonb_build_array(data_quality_flags, raw_extra, pinned_comment, updated_at::text))
                    FROM truth_vault.notes WHERE note_id LIKE '{P}%'),
          'audit', (SELECT count(*) FROM truth_vault.audit_log WHERE row_id LIKE '{P}%'),
          'backup', (SELECT jsonb_object_agg(note_id, jsonb_build_array(data_quality_flags, raw_extra, reason, backed_up_at::text))
                     FROM {BACKUP}));"""))


# ── seed ─────────────────────────────────────────────────────────────────
def seed() -> None:
    guard_db()
    db = sql("SELECT current_database()")
    projects = sorted({n["project"] for n in CASES["notes"]})
    rows = ",\n".join(
        f"('{P}{n['id']}', '{n['project']}', 'c', {T(n['db']['pinned_comment'])}, "
        f"{J(n['db']['raw_extra'])}, {J(n['db']['data_quality_flags'])})" for n in CASES["notes"])
    sql(f"""
        {UNDO_DEFAULT_GRANT}
        ALTER DATABASE "{db}" RESET tv.i40_expected;
        DELETE FROM truth_vault.notes WHERE note_id LIKE '{P}%';
        DELETE FROM truth_vault.audit_log WHERE row_id LIKE '{P}%';
        DROP TABLE IF EXISTS {BACKUP};
        INSERT INTO truth_vault.projects (project_id, brand, product, category)
        SELECT p, 'b', 'p', '保健品' FROM unnest(ARRAY{projects!r}::text[]) p ON CONFLICT (project_id) DO NOTHING;
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM truth_vault.notes WHERE project_id IN {FIVE!r} AND note_id NOT LIKE '{P}%') THEN
                RAISE EXCEPTION 'I-40 夹具: 这 5 个项目里有别的 CI 步骤留下的篇, 期望数会对不上; 先让那一步收拾干净';
            END IF;
        END $$;
        INSERT INTO truth_vault.notes (note_id, project_id, raw_content, pinned_comment, raw_extra, data_quality_flags) VALUES
        {rows};
        ALTER DATABASE "{db}" SET tv.i40_expected = '{compact(expected_counts())}';
        {DEFAULT_GRANT}
    """)
    print(f"  · I-40 夹具铺好: {len(CASES['notes'])} 篇, 期望数 {compact(expected_counts())}")


# ── check ────────────────────────────────────────────────────────────────
def helpers_sql() -> str:
    src = OWNER.read_text(encoding="utf-8")
    m = re.search(r"-- >>> i40 helpers\n(.*?)-- <<< i40 helpers", src, re.S)
    if not m:
        raise SystemExit("owner SQL 里找不到 -- >>> i40 helpers … -- <<< i40 helpers 那一段")
    return m.group(1)


def undo_sql() -> str:
    src = OWNER.read_text(encoding="utf-8")
    m = re.search(r"-- >>> i40 undo\n(.*?)-- <<< i40 undo", src, re.S)
    if not m:
        raise SystemExit("owner SQL 里找不到 -- >>> i40 undo … -- <<< i40 undo 那一段")
    lines = m.group(1).splitlines()
    bad = [ln for ln in lines if ln and not ln.startswith("-- ")]
    if bad:
        raise SystemExit(f"回滚段要整段注释掉 (每行 '-- ' 开头), 这几行不是: {bad[:3]}")
    return "\n".join(ln[3:] for ln in lines)


def check_a() -> None:
    labels = ", ".join(f"({i}, {J(c['cell'])})" for i, c in enumerate(CASES["labels"]))
    pins = ", ".join(f"({i}, {T(c['text'])})" for i, c in enumerate(CASES["pins"]))
    codes = ", ".join(f"({i}, {J(c['cell'])})" for i, c in enumerate(CASES["codes"]))
    st = ", ".join(f"({i}, {J(c['cell'])})" for i, c in enumerate(CASES["status"]))
    und = ", ".join(f"({i}, {J({'评论状态': [], '_undeclared': c['value']})})" for i, c in enumerate(CASES["undeclared"]))
    ul = ", ".join(f"({i}, {J(c)})" for i, c in enumerate(CASES["unsupported"]["labels"]))
    uc = ", ".join(f"({i}, {J(c)})" for i, c in enumerate(CASES["unsupported"]["codes"]))
    got = last_json(sql(helpers_sql() + f"""
        SELECT jsonb_build_object(
          'labels', (SELECT jsonb_agg(to_jsonb(pg_temp.i40_done_labels(c)) ORDER BY i) FROM (VALUES {labels}) v(i, c)),
          'pins', (SELECT jsonb_agg(to_jsonb(pg_temp.i40_done_labels(pg_temp.i40_pin_cell(t))) ORDER BY i) FROM (VALUES {pins}) v(i, t)),
          'codes', (SELECT jsonb_agg(pg_temp.i40_codes(c) ORDER BY i) FROM (VALUES {codes}) v(i, c)),
          'status', (SELECT jsonb_agg(to_jsonb(pg_temp.i40_status_hit(c)) ORDER BY i) FROM (VALUES {st}) v(i, c)),
          'status_und', (SELECT jsonb_agg(to_jsonb(pg_temp.i40_status_hit(pg_temp.i40_cm_cell(
                             jsonb_build_object('评论状态', '[]'::jsonb, '_undeclared', jsonb_build_object('评论状态', c)), '评论状态')))
                         ORDER BY i) FROM (VALUES {st}) v(i, c)),
          'und_odd', (SELECT jsonb_agg(to_jsonb(pg_temp.i40_und_odd(rx)) ORDER BY i) FROM (VALUES {und}) v(i, rx)),
          'und_cell', (SELECT jsonb_agg(coalesce(pg_temp.i40_cm_cell(rx, '评论状态'), '"<NULL>"') ORDER BY i) FROM (VALUES {und}) v(i, rx)),
          'und_edge', jsonb_build_array(pg_temp.i40_und_odd(NULL), pg_temp.i40_und_odd('{{}}'), pg_temp.i40_und_odd('["_undeclared"]'),
                                        pg_temp.i40_und_odd('"_undeclared"')),
          'ul', (SELECT jsonb_agg(to_jsonb(pg_temp.i40_done_labels(c)) ORDER BY i) FROM (VALUES {ul}) v(i, c)),
          'uc', (SELECT jsonb_agg(pg_temp.i40_codes(c) ORDER BY i) FROM (VALUES {uc}) v(i, c)));"""))
    for key, field in (("labels", "done"), ("pins", "done"), ("codes", "codes")):
        for c, g in zip(CASES[key], got[key]):
            want(g == c[field], f"A {key}/{c['id']}: SQL 判出 {g}, Python 是 {c[field]}")
    for key in ("status", "status_und"):
        for c, g in zip(CASES["status"], got[key]):
            want(g == c["hit"], f"A {key}/{c['id']}: SQL 的 ⑤ 命中 {g!r}, Python 是 {c['hit']!r}")
    for c, odd, cell in zip(CASES["undeclared"], got["und_odd"], got["und_cell"]):
        # 停 = Python 会崩 (§1c 拿真的 transform_row 核过); 不停的、不是对象的 = 当没有 (同步的 `or {}`), 格子回 NULL
        want(odd == (c["python"] == "crash"), f"A undeclared/{c['id']}: i40_und_odd = {odd}, Python 是 {c['python']}")
        if not isinstance(c["value"], dict):
            want(cell == "<NULL>", f"A undeclared/{c['id']}: 顶层空、_undeclared 不是对象时 i40_cm_cell 该回 NULL, 实得 {cell!r}")
        else:
            want(cell == ((c["value"].get("评论状态")) or "<NULL>"), f"A undeclared/{c['id']}: i40_cm_cell 该取 _undeclared 里那一格, 实得 {cell!r}")
    want(got["und_edge"] == [False, False, False, False],
         f"A i40_und_odd 在没有 _undeclared / raw_extra 是 NULL 或不是对象时该是 false (后者另有一条停), 实得 {got['und_edge']}")
    want(all(g is None for g in got["ul"]), f"A 认不了的置顶格子该回 NULL, 实得 {got['ul']}")
    want(all(g is None for g in got["uc"]), f"A 认不了的编号格子该回 NULL, 实得 {got['uc']}")
    print(f"  ✓ A 判据对齐: {len(CASES['labels'])} 个格子 / {len(CASES['pins'])} 个 TEXT / {len(CASES['status'])} 个评论状态 (顶层、_undeclared 各一次)"
          f" / {len(CASES['undeclared'])} 个 _undeclared 形状 (停不停、当不当没有) / {len(CASES['codes'])} 个编号格子和 Python 一样,"
          f" {len(got['ul']) + len(got['uc'])} 个认不了的回 NULL")


def expect_of(n: dict) -> dict:
    return n["db"] if n.get("untouched") else n["expect"]


def check_b(snap: dict, tag: str) -> None:
    changed = []
    for n in CASES["notes"]:
        nid = P + n["id"]
        dqf, rx, pin, _ = snap["notes"][nid]
        e = expect_of(n)
        want(dqf == e["data_quality_flags"], f"{tag} {n['id']}: data_quality_flags {dqf} ≠ 期望 {e['data_quality_flags']}")
        want(rx == e["raw_extra"], f"{tag} {n['id']}: raw_extra {rx} ≠ 期望 {e['raw_extra']}")
        want(pin == n["db"]["pinned_comment"], f"{tag} {n['id']}: pinned_comment 不该动")
        if not n.get("untouched") and (n["expect"]["data_quality_flags"] != n["db"]["data_quality_flags"]
                                       or n["expect"]["raw_extra"] != n["db"]["raw_extra"]):
            changed.append(n)
    bk = snap["backup"] or {}
    want(sorted(bk) == sorted(P + n["id"] for n in changed),
         f"{tag} 备份表该正好是改了的 {len(changed)} 篇, 实得 {sorted(bk)}")
    for n in changed:
        row = bk.get(P + n["id"])
        if not row:
            continue
        reason = "+".join(x for x, on in (("posthoc_route", n["expect"]["data_quality_flags"] != n["db"]["data_quality_flags"]),
                                          ("commenter_codes", "_comment_text_persona" in (n["db"]["raw_extra"] or {}))) if on)
        want(row[0] == n["db"]["data_quality_flags"] and row[1] == n["db"]["raw_extra"],
             f"{tag} 备份 {n['id']} 存的不是改之前的整份")
        want(row[2] == reason, f"{tag} 备份 {n['id']} 的 reason {row[2]} ≠ {reason}")
    print(f"  ✓ {tag}: {len(CASES['notes'])} 篇逐字节对上 (改了 {len(changed)} 篇, 别的不动), 备份 {len(bk)} 行是改之前的整份")


def check_backup_acl() -> None:
    got = sql(f"""SELECT has_table_privilege('anon', '{BACKUP}', 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER')
                      OR has_table_privilege('authenticated', '{BACKUP}', 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER'),
                         (SELECT relrowsecurity FROM pg_class WHERE oid = '{BACKUP}'::regclass),
                         obj_description('{BACKUP}'::regclass) LIKE '%回滚%'""").split("|")
    want(got == ["f", "t", "t"], f"B 备份表: 客户端角色有权限 / 没开 RLS / 注释没写回滚 (anon|auth 有权限, RLS, 回滚) = {got}")


def expect_abort(tag: str, proc: subprocess.CompletedProcess, needle: str, before: dict, detail: str = "") -> None:
    want(proc.returncode != 0, f"{tag}: 该 RAISE 停下, 却跑完了")
    want(needle in proc.stderr, f"{tag}: 报错里该有「{needle}」, 实得 {proc.stderr[-400:]}")
    want(detail in proc.stderr, f"{tag}: 报错里该点名「{detail}」, 实得 {proc.stderr[-400:]}")
    want(snapshot() == before, f"{tag}: 停下之后不该改任何东西")
    if proc.returncode != 0 and needle in proc.stderr and detail in proc.stderr:
        print(f"  ✓ {tag}: RAISE「{needle}」{'「' + detail + '」' if detail else ''}, 一行没改")


# G: owner SQL 3 节 odd 的每一条一篇 (说明, 行号后缀, 项目, pinned_comment, raw_extra, data_quality_flags, 期望数加多少,
# RAISE 里点名这一篇时括号里该是的那一句 = 正好这一条检查、没有别的)。期望数照「拿掉这一条检查时 SQL 会数出来的」加,
# 所以拦下它的只能是这一条: 拿掉哪一条, 那一篇要么照跑 (rc 0), 要么撞上别的 RAISE (「改了一半」), 都红。
ODD = (
    ("旧键是 12.5", "odd_persona", "NRT_phase2", None, {"_comment_text_persona": 12.5}, None, [0, 0, 0, 0, 1],
     "_comment_text_persona 的形状认不了"),
    ("置顶格子是 [5], Python 会 str() 成做过的 '5'", "odd_label", "NUC_phase1", None, {"爆帖置顶评论": [5]}, None, [0, 0, 0, 1, 0],
     "置顶 / 控评格子的形状认不了"),
    ("pinned_comment 是带 NaN 的 JSON", "odd_nan", "NUC_phase1", '["成功", NaN]', {}, None, [1, 0, 1, 0, 0],
     "pinned_comment 像带 NaN / Infinity 的 JSON (Python 认、库不认)"),
    ("data_quality_flags 是数组", "odd_dqf", "NUC_phase1", '["成功"]', {}, ["x"], [1, 0, 1, 0, 0], "data_quality_flags 不是对象"),
    ("raw_extra 是数组, ? 会认成有旧键", "odd_rx", "NRT_phase2", None, ["_comment_text_persona"], None, [0, 0, 0, 0, 1],
     "raw_extra 不是对象"),
    ("raw_extra._undeclared 是非空数组: Python 的 _cm_cell 去里面找格子时 .get 会崩 (§1c), SQL 的 -> 会当没有", "odd_und",
     "NRT_phase2", None, {"_undeclared": ["评论状态"]}, None, [0, 0, 0, 0, 0], "raw_extra._undeclared 不是对象也不是空"),
    ("原有 routes 是字符串", "odd_routes_str", "NUC_phase1", '["成功"]', {}, {"comment_maintained_routes": "铺评工单"}, [1, 0, 1, 0, 0],
     "原有 routes 不是字符串数组"),
    ("原有 routes 里有数字", "odd_routes_num", "NUC_phase1", '["成功"]', {}, {"comment_maintained_routes": ["铺评工单", 3]},
     [1, 0, 1, 0, 0], "原有 routes 不是字符串数组"),
    ("原有 reason 不是字符串", "odd_reason", "NUC_phase1", '["成功"]', {}, {"comment_maintained_reason": ["x"]}, [1, 0, 1, 0, 0],
     "原有 reason 不是字符串"),
)


def half_touched(first: dict) -> list[tuple[str, str, str, object]]:
    """H: 回滚之后 (5 个项目都还没跑), 各动 NUC_phase1 一篇, 每种只让 'pending' 的一个条件不成立
    (a_todo = want_done / b_todo = want_persona / has_codes_key = 0), 别的两个照旧成立: (说明, 篇, 列, 改成什么)。"""
    by_id = {n["id"]: n for n in CASES["notes"]}
    rx = by_id["nuc_pending"]["db"]["raw_extra"]
    assert "_comment_text_persona" in rx and by_id["nuc_done"]["posthoc"] == "done"
    return [
        ("一篇做过的已经是跑过的样子, 旧键都还在", "nuc_done", "data_quality_flags", first["notes"][P + "nuc_done"][0]),
        ("一篇的旧键被手删了, 没有新键", "nuc_pending", "raw_extra", {k: v for k, v in rx.items() if k != "_comment_text_persona"}),
        ("一篇旧键旁边已经有 _commenter_codes", "nuc_pending", "raw_extra",
         {**rx, "_commenter_codes": by_id["nuc_pending"]["expect"]["raw_extra"]["_commenter_codes"]}),
    ]


def check() -> None:
    guard_db()
    db = sql("SELECT current_database()")
    sql(UNDO_DEFAULT_GRANT)
    check_a()
    first = snapshot()
    check_b(first, "B 第一遍")
    check_backup_acl()

    # C 第二遍
    p = run_owner()
    want(p.returncode == 0, f"C 第二遍跑失败了: {p.stderr[-600:]}")
    want("5 个项目都已经跑过" in p.stderr, f"C 第二遍该打「都已经跑过」: {p.stderr[-400:]}")
    want(snapshot() == first, "C 第二遍不该改任何东西 (updated_at / audit_log / 备份表都要一样)")
    print("  ✓ C 第二遍: 打「都已经跑过」, 一行没改")

    # D 不给夹具的期望数 → 写死的 109 / 24 / 129 / 25 / 2,003
    expect_abort("D 写死的期望数", run_owner(""), "库变了", first)
    # E 期望数差 1: 四个数各差一次 (带旧键的那一列差了是「改了一半」, 由 H 管)
    for i, col in enumerate(("做过的", "评论状态命中的", "要写的", "只有待办的")):
        bump = [0, 0, 0, 0, 0]
        bump[i] = 1
        expect_abort(f"E 期望数差 1 ({col})", run_owner(compact(expected_counts({"NUC_phase1": bump}))), "库变了", first)
    # F 改了一半: 一篇做过的拿掉 起量后干预 (同一个会话里改, 改完跑, 整个会话回滚不了 —— 跑完手动还原)
    victim = P + "nrt3_done"
    sql(f"UPDATE truth_vault.notes SET data_quality_flags = NULL WHERE note_id = '{victim}'")
    mid = snapshot()
    expect_abort("F 改了一半", run_owner(), "改了一半", mid)
    sql(f"UPDATE truth_vault.notes SET data_quality_flags = {J(first['notes'][victim][0])} WHERE note_id = '{victim}'")
    # G 认不了的格子: 3 节 odd 的每一条各插一篇, 一次一篇, 各自 RAISE「格子形状本文件认不了」并点名这一篇、这一条, 一行不改, 跑完删掉
    for tag, suffix, project, pin, rx, dqf, extra, why in ODD:
        sql(f"INSERT INTO truth_vault.notes (note_id, project_id, raw_content, pinned_comment, raw_extra, data_quality_flags) "
            f"VALUES ('{P}{suffix}', '{project}', 'c', {T(pin)}, {J(rx)}, {J(dqf)})")
        mid = snapshot()
        expect_abort(f"G 认不了的格子 ({tag})", run_owner(compact(expected_counts({project: extra}))), "格子形状本文件认不了", mid,
                     detail=f"{P}{suffix} ({why})")
        sql(f"DELETE FROM truth_vault.notes WHERE note_id = '{P}{suffix}'")
    # G 反面: _undeclared 是 Python 当空的值 (不是对象的那几个) 不停 —— 插一篇 (顶层「评论状态」空, 要去 _undeclared 找),
    # 期望数不变, 5 个项目都已经跑过 → 打「都已经跑过」, 一行不改 (同步对它照常跑, 本文件也不该停)
    for c in CASES["undeclared"]:
        if c["python"] != "ok" or isinstance(c["value"], dict):
            continue
        sql(f"INSERT INTO truth_vault.notes (note_id, project_id, raw_content, raw_extra) "
            f"VALUES ('{P}und_ok', 'NRT_phase2', 'c', {J({'评论状态': [], '_undeclared': c['value']})})")
        mid = snapshot()
        p = run_owner()
        want(p.returncode == 0 and "5 个项目都已经跑过" in p.stderr,
             f"G 反面 (_undeclared = {c['value']!r}): Python 当空、不该停, 实得 rc {p.returncode}: {p.stderr[-300:]}")
        want(snapshot() == mid, f"G 反面 (_undeclared = {c['value']!r}): 不该改任何东西")
        sql(f"DELETE FROM truth_vault.notes WHERE note_id = '{P}und_ok'")
    if not FAILS:
        print("  ✓ G 反面: _undeclared 是 Python 当空的 null / false / 0 / \"\" / [] 时不停, 一行没改")

    # H 回滚段照跑, 再跑一遍
    sql(undo_sql())
    back = snapshot()
    for n in CASES["notes"]:
        dqf, rx, pin, _ = back["notes"][P + n["id"]]
        want(dqf == n["db"]["data_quality_flags"] and rx == n["db"]["raw_extra"] and pin == n["db"]["pinned_comment"],
             f"H 回滚之后 {n['id']} 没回到改之前: {dqf} / {rx}")
    want(back["backup"] == first["backup"], "H 回滚不该动备份表")
    # H 还没跑、但被动过一篇的项目: 'pending' 的三个条件各拦一种, 一次一种, 各自 RAISE「改了一半」、一行不改, 跑完还原
    for tag, nid, col, val in half_touched(first):
        sql(f"UPDATE truth_vault.notes SET {col} = {J(val)} WHERE note_id = '{P}{nid}'")
        mid = snapshot()
        expect_abort(f"H 改了一半 ({tag})", run_owner(), "改了一半", mid)
        sql(f"UPDATE truth_vault.notes SET data_quality_flags = {J(back['notes'][P + nid][0])}, "
            f"raw_extra = {J(back['notes'][P + nid][1])} WHERE note_id = '{P}{nid}'")
    p = run_owner()
    want(p.returncode == 0, f"H 回滚之后再跑失败了: {p.stderr[-600:]}")
    again = snapshot()
    check_b(again, "H 回滚后再跑")
    want(again["backup"] == first["backup"], "H 再跑不该覆盖第一遍的备份 (backed_up_at 要不变)")
    if not FAILS:
        print("  ✓ H 回滚段照跑: 每篇回到改之前; 再跑一遍又是同样的结果, 备份还是第一遍那几行")

    # 收尾 (备份表留着给最后一步 #92 / #92b)
    sql(f"""
        DELETE FROM truth_vault.notes WHERE note_id LIKE '{P}%';
        DELETE FROM truth_vault.audit_log WHERE row_id LIKE '{P}%';
        DELETE FROM truth_vault.audit_log WHERE table_name = 'projects'
           AND row_id IN (SELECT p FROM unnest(ARRAY{sorted({n['project'] for n in CASES['notes']})!r}::text[]) p);
        DELETE FROM truth_vault.projects pr WHERE project_id IN (SELECT p FROM unnest(ARRAY{sorted({n['project'] for n in CASES['notes']})!r}::text[]) p)
           AND NOT EXISTS (SELECT 1 FROM truth_vault.notes n WHERE n.project_id = pr.project_id);
        ALTER DATABASE "{db}" RESET tv.i40_expected;
    """)
    if FAILS:
        print(f"❌ I-40 owner SQL 夹具: {len(FAILS)} 条不过")
        sys.exit(1)
    print("✅ I-40 owner SQL v1_36: 判据和 Python 对齐、第一遍 / 第二遍 / 期望数不对 / 改了一半 / 认不了 / 回滚再跑都对 (夹具已清, 备份表留给 #92 / #92b)")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("seed", "check"):
        raise SystemExit("用法: check_on_demand_backfill_pg.py seed|check")
    seed() if sys.argv[1] == "seed" else check()
