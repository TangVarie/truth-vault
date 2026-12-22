#!/usr/bin/env python3
"""v1_45–v1_48 (只盖了戳的更新不再写 audit_log, 「哪天读到过」单独记小表) 在真 Postgres 上的夹具与反证。D-261。

ci.yml 的 sql job 在 v1_44 那一步之后跑: seed → 四份迁移各跑两遍 → check。只在一次性的本地库上跑; 走 psql, 只用标准库。
夹具全带 CI_SEEN 前缀, check 跑完删干净 (含 audit_log 和小表)。

  seed  §0 顺序写死: 没跑 v1_45 时 v1_46 / v1_47 / v1_48 都停下; 没补历史时 v1_47 / v1_48 停下; 视图没换时 v1_48 停下。
           停下的那几次视图和触发器都没动。再照文件头的退回办法退到最初 (函数、表、视图都没了), 库和没跑过一样。
        §1 造一份像生产的留痕 (120 篇、2026-08 到 11 月): 每晚盖戳, 六成只盖戳、别的带指标 / 截图 / 档的变化; 有漏掉的晚上、
           一天盖两次的、半夜盖的 (北京日和 UTC 日不同)、essence 之类没盖戳的写、v1_9 之前没有戳的写、入库就带戳的和不带戳的。
           每篇都有投流标记。用老视图把 v_paid_boost_readings / v_paid_boost_evidence 的每一行存下来。
  check §2 改前改后逐行一致 (两张视图, 两头各多 0 行); 夹具里各种读法都有 (不是空对空)。
        §3 不靠巧合: 把 audit_log 里纯盖戳的行全拿掉 (事务里, 回滚), 新视图还是逐行一致, 老视图就变了。
        §4 补历史: 漏 0 个; 再跑一遍一个字节没变; 人为抠掉几格、删掉几行、改早一格, 再跑一遍全回来, 记得更晚的不会被改早。
           每个月最后一天、北京零点前后都落对格子。补的同时有同步在盖戳: 两边都成, 不死锁。
        §5 触发器 (用 service_role 写): 只盖戳 → audit_log 不多一行、小表今天那格记上; 盖戳的同时改任何一列 (notes 的每一列
           逐个试) → 照样多一行, 改了什么、戳, 都在里面; 只有 updated_at 变 / 把戳清空 / INSERT / DELETE / 改 projects 都照记;
           把「这一刻」写死成北京零点前后、跨年跨月的几个时刻, v1_45 和 v1_48 两版触发器都落对格子;
           戳清空不算读到; 帖删了历史还在; 小表那格已经更晚时不会改早; 小表写不进去时整次写都不成 (不会「没记也没留痕」)。
        §6 跳过之后视图照样看得见: 昨天投流、今天只盖了戳 → D+1 = 今天读到, 数是上次的数。老视图这一格是 not_due。
        §7 退回: 重跑 v1_45 → 只盖戳又留痕了; 单独跑 v1_22 视图 4 那一段 → 和最初存的逐行一致; 再跑 v1_47、v1_48 又回到现在。
        §8 误跑老函数 (notes_v1_2 那一段) 之后 gaps 数得出来, verify #118 也数得出来, 照 v1_45 头里写的补齐。
           verify #119: 触发器在跳、视图却是老的 → 1。
        §9 投流视图的旧夹具 (v1_22 / v1_32 / v1_42 / v1_43 / v1_44) 在新视图上全过。
        §10 权限: anon / authenticated 什么都没有 (ci.yml 先模拟最坏的默认授权); service_role 能读、插、改, 不能删 (小表是唯一的一份)。
反证 (改坏之后必须红):
  · v1_48 的三列名单多写一列 (比如 raw_extra) → §5 那一列红; 少写 updated_at → §5「只盖戳不多一行」红
  · v1_48 不看有没有盖戳就跳 → §5「只有 updated_at 变」红; 先跳过再记小表 → §5「今天那格记上」红
  · v1_46 的北京日忘了加 8 小时 → §2 红; 当天取第一次而不是最后一次 → §2 红
  · v1_45 / v1_48 触发器里的北京日或北京月忘了加 8 小时 → §5 写死时刻的那一段红 (不看是几点跑的这个检查)
  · v1_46 合并时不取更晚的 → §4 红; 二月没有 31 号却把格子错位 → §4 红
  · v1_46 不先锁整张小表 → §4 同步那一边被数据库掐掉 (deadlock detected), 红
  · v1_47 还从 audit_log 读「哪天读到过」 → §3、§6 红 (v1_48 自己也停下)
  · v1_47 / v1_48 开头的自检删掉 → §0 红
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
S = ROOT / "schemas"
V45, V46, V47, V48 = (S / f for f in (
    "notes_v1_45_note_seen_days.sql", "notes_v1_46_note_seen_days_backfill.sql",
    "notes_v1_47_paid_boost_readings_seen_days.sql", "notes_v1_48_audit_skip_pure_stamp.sql"))
PSQL = ["psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1"]
P = "CI_SEEN"
PURE = """(a.operation = 'UPDATE' AND a.changed_cols ? 'last_seen_run_id'
           AND NOT EXISTS (SELECT 1 FROM jsonb_object_keys(a.changed_cols) k
                           WHERE k NOT IN ('last_seen_at', 'last_seen_run_id', 'updated_at')))"""
VIEWS = ("v_paid_boost_readings", "v_paid_boost_evidence")


def psql(args: list[str], text: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(PSQL + args, input=text, text=True, capture_output=True, timeout=300, cwd=ROOT)


def sql(text: str) -> str:
    res = psql([], text)
    if res.returncode:
        raise SystemExit(f"❌ psql 失败:\n{res.stderr[-2000:]}\n--- 输入开头:\n{text[:400]}")
    return res.stdout.strip()


def run(*files: Path) -> None:
    for f in files:
        res = psql(["-f", str(f)])
        if res.returncode:
            raise SystemExit(f"❌ psql -f {f.name} 失败:\n{res.stderr[-2000:]}")


def refuses(f: Path, needle: str, why: str) -> None:
    res = psql(["-f", str(f)])
    if res.returncode == 0 or needle not in res.stderr:
        raise SystemExit(f"❌ {why}: {f.name} 该停下并说「{needle}」, 实际 rc={res.returncode}: {res.stderr[-500:]}")


def want(got, exp, why: str) -> None:
    if got != exp:
        raise SystemExit(f"❌ {why}: 期望 {exp!r}, 实得 {got!r}")


def cut(path: Path, start: str, end: str) -> str:
    text = path.read_text(encoding="utf-8")
    i = text.index("\n" + start) + 1
    return text[i:text.index(end, i) + len(end)]


def old_function() -> str:
    """v1_45 头里写的退回办法 a: notes_v1_2 里的那一段。"""
    return cut(S / "notes_v1_2.sql", "CREATE OR REPLACE FUNCTION truth_vault.audit_row_change()", "$$;\n")


def old_view() -> str:
    """v1_47 头里写的退回办法: v1_22 里的视图 4 那一段 (到它的 COMMENT 结束)。"""
    return cut(S / "notes_v1_22_paid_boost_evidence.sql",
               "CREATE OR REPLACE VIEW truth_vault.v_paid_boost_readings AS", "要投流日之后改过或换过截图才给值。';\n")


def state() -> str:
    """触发器函数 + 视图 4 的样子。"""
    return sql("SELECT md5((SELECT prosrc FROM pg_proc WHERE oid = 'truth_vault.audit_row_change'::regproc)"
               " || pg_get_viewdef('truth_vault.v_paid_boost_readings'::regclass));")


def diff_counts(pre: str = "", post: str = "") -> str:
    """两张视图各和 seed 存下的比: 「以前有现在没有/现在有以前没有」, 逐行全列。每张视图只算一遍 (evidence 一遍要几秒)。"""
    ctes = ", ".join(f"n{i} AS MATERIALIZED (SELECT * FROM truth_vault.{v} WHERE note_id LIKE '{P}\\_n%')" for i, v in enumerate(VIEWS))
    parts = [f"(SELECT count(*) FROM (SELECT * FROM {a} EXCEPT ALL SELECT * FROM {b}) x)"
             for i, v in enumerate(VIEWS) for a, b in ((f"public.ci_seen_before_{v}", f"n{i}"), (f"n{i}", f"public.ci_seen_before_{v}"))]
    return sql(f"{pre} WITH {ctes} SELECT " + " || '/' || ".join(parts) + ";" + post).splitlines()[-1]


CLEAN = f"""
    DELETE FROM truth_vault.notes WHERE note_id LIKE '{P}\\_%';
    DELETE FROM truth_vault.projects WHERE project_id LIKE '{P}%';
    DELETE FROM truth_vault.audit_log WHERE row_id LIKE '{P}%';
    DO $$ BEGIN IF to_regclass('truth_vault.note_seen_days') IS NOT NULL THEN
        DELETE FROM truth_vault.note_seen_days WHERE note_id LIKE '{P}\\_%'; END IF; END $$;
    DROP TABLE IF EXISTS public.ci_seen_before_v_paid_boost_readings, public.ci_seen_before_v_paid_boost_evidence;"""

FIXTURE = f"""
    INSERT INTO truth_vault.projects (project_id, brand, product, category) VALUES ('{P}', 'b', 'p', '保健品');
    INSERT INTO truth_vault.notes (note_id, project_id, raw_content, publish_time, raw_extra)
    SELECT '{P}_n' || i, '{P}', 'c', timestamp '2026-08-10 04:00',
           jsonb_build_object('维护情况', to_jsonb(ARRAY[to_char(date '2026-08-22' + i % 75, 'FMMM/FMDD') || '🍟']
               || CASE WHEN i % 9 = 0 THEN ARRAY[to_char(date '2026-09-20' + i % 30, 'FMMM/FMDD') || '🍟'] ELSE '{{}}' END))
    FROM generate_series(1, 120) i;
    DELETE FROM truth_vault.audit_log WHERE row_id LIKE '{P}%';   -- 触发器记的不要, 下面按时间线手写

    CREATE TEMP TABLE w AS   -- 每篇每晚一个「掷骰子」(按篇和日子算死, 每次跑都一样)
    SELECT '{P}_n' || i AS note_id, i, d::date AS d, d::date = date '2026-08-14' + i % 60 AS first_day,
           abs(hashtext(i || '|' || d::date || '|hit')) % 100 AS hit, abs(hashtext(i || '|' || d::date || '|kind')) % 100 AS kind,
           abs(hashtext(i || '|' || d::date || '|v')) % 5000 AS v, abs(hashtext(i || '|' || d::date || '|sec')) % 3000 AS sec
    FROM generate_series(1, 120) i, generate_series(date '2026-08-14' + i % 60, date '2026-11-12', interval '1 day') d;
    CREATE TEMP TABLE ev AS
    -- 入库: v1_9 之前没有戳; 之后七成带戳
    SELECT note_id, 'INSERT' AS op, d + time '12:50' + sec * interval '1 second' AS at,
           d >= '2026-08-31' AND kind < 70 AS stamp, true AS body, v, kind FROM w WHERE first_day
    UNION ALL   -- 夜跑: 八月底起盖戳, 之前是没有戳的写; 六成只盖戳; 一成的晚上漏掉
    SELECT note_id, 'UPDATE', d + time '12:50' + sec * interval '1 second', d >= '2026-08-30', kind >= 62, v, kind
    FROM w WHERE NOT first_day AND hit < 90
    UNION ALL   -- 又跑一趟, UTC 傍晚 = 北京下一天的半夜: 和下一晚同一个北京日
    SELECT note_id, 'UPDATE', d + time '18:30' + sec * interval '1 second', d >= '2026-08-30', kind % 2 = 0, v + 1, kind
    FROM w WHERE hit % 11 = 0
    UNION ALL   -- 没盖戳的写 (essence 之类), 有的还带着指标
    SELECT note_id, 'UPDATE', d + time '02:37' + sec * interval '1 second', false, kind % 3 = 0, v + 2, kind
    FROM w WHERE NOT first_day AND hit % 13 = 0
    UNION ALL   -- 北京零点前后各一次, 每个月最后一天都有
    SELECT note_id, 'UPDATE', d + x.t, true, false, v, kind
    FROM w, (VALUES (time '15:59:59.999999'), (time '16:00:00')) x(t)
    WHERE i % 20 = 0 AND NOT first_day AND d >= '2026-08-31' AND extract(day FROM d + 1) = 1;
    INSERT INTO truth_vault.audit_log (schema_name, table_name, row_id, operation, changed_cols, occurred_at)
    SELECT 'truth_vault', 'notes', note_id, op,
           CASE WHEN op = 'INSERT' THEN
               jsonb_build_object('note_id', note_id, 'comments_count', CASE WHEN kind % 2 = 0 THEN v % 90 END, 'impressions', v,
                                  'last_seen_run_id', CASE WHEN stamp THEN 'r' || at::date END,
                                  'raw_extra', jsonb_build_object('_undeclared', jsonb_build_object('实时数据.评论数', v % 80)))
           ELSE jsonb_build_object('updated_at', jsonb_build_array(at - interval '1 day', at))
                || CASE WHEN stamp THEN jsonb_build_object('last_seen_at', jsonb_build_array(at - interval '1 day', at),
                                                           'last_seen_run_id', jsonb_build_array('r', 'r' || at)) ELSE '{{}}' END
                || CASE WHEN NOT body THEN '{{}}'::jsonb
                        WHEN kind % 4 = 0 THEN jsonb_build_object('comments_count', jsonb_build_array(v % 90, v % 97))
                        WHEN kind % 4 = 1 THEN jsonb_build_object('impressions', jsonb_build_array(v, v + 7), 'reads', jsonb_build_array(v / 9, v / 8))
                        WHEN kind % 4 = 2 THEN jsonb_build_object('tier', jsonb_build_array('趴', '爆'), 'interactions', jsonb_build_array(null, v / 30))
                        ELSE jsonb_build_object('raw_extra', jsonb_build_array(
                                 jsonb_build_object('相关截图', jsonb_build_array(jsonb_build_object('file_token', 'a', 'tmp_url', v))),
                                 jsonb_build_object('相关截图', jsonb_build_array(jsonb_build_object('file_token', 'b' || v % 3, 'tmp_url', v + 1)),
                                                    '实时数据.评论数', v % 70))) END
           END, at
    FROM ev ORDER BY at, note_id;
    ANALYZE truth_vault.audit_log; ANALYZE truth_vault.notes;   -- 刚灌完没有统计, 视图的计划会忽快忽慢 (十几秒到一分多钟)"""


def seed() -> None:
    sql(CLEAN)
    start = state()
    want(sql("SELECT to_regclass('truth_vault.note_seen_days') IS NULL;"), "t", "§0 要从没跑过 v1_45 的库开始")
    want((verify_row("118"), verify_row("119")), ("N/A", "0"), "§0 没跑过 v1_45 时 verify #118 / #119")
    # §1
    sql(FIXTURE + "".join(
        f"\nCREATE TABLE public.ci_seen_before_{v} AS SELECT * FROM truth_vault.{v} WHERE note_id LIKE '{P}\\_n%';" for v in VIEWS))
    # §0
    for f in (V46, V47, V48):
        refuses(f, "v1_45", "§0 小表还没建")
    run(V45)
    after45 = state()
    refuses(V47, "还漏着", "§0 历史还没补")
    refuses(V48, "还漏着", "§0 历史还没补")
    run(V46)
    refuses(V48, "先跑 notes_v1_47", "§0 视图还没换")
    want(state(), after45, "§0 停下的那几次视图和触发器都不该动")
    sql(old_function() + "DROP VIEW truth_vault.v_note_seen_gaps, truth_vault.v_note_seen_days; DROP TABLE truth_vault.note_seen_days;")
    want(state(), start, "§0 照 v1_45 头里的退回办法退完, 函数和视图该和没跑过一样")
    print("  §0 顺序不对就停下、什么都不动; 照文件头退得回去 ✓")


def table_sha() -> str:
    return sql("SELECT md5(string_agg(note_id || cn_month || seen_at::text || xmin::text, '|' ORDER BY note_id, cn_month))"
               " FROM truth_vault.note_seen_days;")


def content_sha() -> str:
    return sql("SELECT md5(string_agg(note_id || cn_month || seen_at::text, '|' ORDER BY note_id, cn_month))"
               f" FROM truth_vault.note_seen_days WHERE note_id LIKE '{P}\\_n%';")


def gaps() -> str:
    return sql("SELECT count(*) FROM truth_vault.v_note_seen_gaps;")


def verify_row(ord_: str) -> str:
    out = psql(["-F", "\x1f", "-f", str(HERE / "verify_supabase_state.sql")]).stdout
    return next(ln.split("\x1f")[3] for ln in out.splitlines() if ln.startswith(ord_ + "\x1f"))


# §5 每一步: 做一件事, 回「audit_log 多了几行 / 小表今天那格是不是这一刻」
LIVE = f"""
    INSERT INTO truth_vault.projects (project_id, brand, product, category) VALUES ('{P}_live', 'b', 'p', '保健品');
    INSERT INTO truth_vault.notes (note_id, project_id, raw_content, publish_time, updated_at)
    VALUES ('{P}_a', '{P}_live', 'c', '2026-12-01 04:00', '2026-12-01 04:00');   -- updated_at 写成以前的: 下面每次写它都真的跟着变
    CREATE FUNCTION pg_temp.seen_now(id text) RETURNS boolean LANGUAGE sql AS $$
        SELECT EXISTS (SELECT 1 FROM truth_vault.v_note_seen_days
                       WHERE note_id = id AND project_id = '{P}_live' AND last_seen_at = now() AT TIME ZONE 'UTC'
                         AND cn_day = (now() AT TIME ZONE 'Asia/Shanghai')::date) $$;
    CREATE FUNCTION pg_temp.n(id text) RETURNS bigint LANGUAGE sql AS $$
        SELECT count(*) FROM truth_vault.audit_log WHERE row_id = id $$;"""


def live(stmt: str, note: str = "a", pre: str = "", post: str = "") -> str:
    """事务里 (最后回滚): 建一篇 → pre → 数 → 用 service_role 跑 stmt → 回「多了几行/小表今天那格」。"""
    return sql(f"""BEGIN; {LIVE} {pre}
        CREATE TEMP TABLE b ON COMMIT DROP AS SELECT pg_temp.n('{P}_{note}') AS n;
        SET LOCAL ROLE service_role; {stmt}; RESET ROLE;
        SELECT (pg_temp.n('{P}_{note}') - n) || '/' || pg_temp.seen_now('{P}_{note}') FROM b; {post} ROLLBACK;""").splitlines()[-1]


STAMP = f"UPDATE truth_vault.notes SET last_seen_run_id = 'r1', last_seen_at = now() WHERE note_id = '{P}_a'"


def check() -> None:
    # §2
    want(diff_counts(), "0/0/0/0", "§2 改前改后要逐行一致 (readings 少/多, evidence 少/多)")
    mix = sql("SELECT string_agg(DISTINCT slot_status || ':' || coalesce(obs_kind, '-'), ',' ORDER BY slot_status || ':' || coalesce(obs_kind, '-'))"
              " || '|' || count(*) FROM public.ci_seen_before_v_paid_boost_readings;")
    want(mix.split("|")[0], "missing:before_history:-,missing:no_full_sync_that_day:-,ok:full_sync,ok:pre_v1_9_any_write",
         "§2 夹具里各种读法都该有")
    print(f"  §2 投流两张视图改前改后逐行一致 ({mix.split('|')[1]} 行读数, 四种读法都有) ✓")
    # §3
    drop = f"BEGIN; DELETE FROM truth_vault.audit_log a WHERE a.row_id LIKE '{P}\\_n%' AND {PURE}; "
    want(diff_counts(drop, " ROLLBACK;"), "0/0/0/0", "§3 拿掉 audit_log 里的纯盖戳行, 新视图也该逐行一致")
    if diff_counts(drop + old_view(), " ROLLBACK;").startswith("0/0"):
        raise SystemExit("❌ §3 拿掉纯盖戳行老视图也没变: 夹具考不到东西")
    n_pure, n_all = sql(f"SELECT count(*) FILTER (WHERE {PURE}) || ' ' || count(*) FROM truth_vault.audit_log a WHERE a.row_id LIKE '{P}\\_n%';").split()
    print(f"  §3 夹具 {n_all} 行留痕里 {n_pure} 行是纯盖戳, 全拿掉新视图也不变 (老视图就变了) ✓")
    # §4
    want(gaps(), "0", "§4 补完一个都不漏")
    before, full = table_sha(), content_sha()
    run(V46)
    want(table_sha(), before, "§4 再补一遍, 一行都不该再写")
    want(sql(f"""SELECT count(*) FROM (
                SELECT row_id, (occurred_at + interval '8 hours')::date d, max(occurred_at) t FROM truth_vault.audit_log
                WHERE row_id LIKE '{P}\\_n%' AND (changed_cols -> 'last_seen_run_id' ->> 1 IS NOT NULL
                      OR operation = 'INSERT' AND changed_cols ->> 'last_seen_run_id' IS NOT NULL) GROUP BY 1, 2) h
            FULL JOIN (SELECT * FROM truth_vault.v_note_seen_days WHERE note_id LIKE '{P}\\_n%') s ON s.note_id = h.row_id AND s.cn_day = h.d
            WHERE h.t IS DISTINCT FROM s.last_seen_at;"""), "0", "§4 小表和 audit_log 逐 帖×天 一样, 不多不少")
    sql(f"""INSERT INTO truth_vault.audit_log (schema_name, table_name, row_id, operation, changed_cols, occurred_at)
            SELECT 'truth_vault', 'notes', '{P}_edge', 'UPDATE', '{{"last_seen_run_id": ["a", "b"]}}', t::timestamp
            FROM unnest(ARRAY['2026-12-31 15:59:59.999999', '2026-12-31 16:00:00', '2027-02-28 15:59:59', '2027-02-28 16:00:00',
                              '2028-02-29 15:00:00', '2028-02-29 17:00:00', '2028-03-30 16:00:00']) t;""")
    run(V46)
    want(sql(f"SELECT string_agg(cn_day::text || '=' || to_char(last_seen_at, 'MM-DD HH24:MI'), ',' ORDER BY cn_day) FROM truth_vault.v_note_seen_days"
             f" WHERE note_id = '{P}_edge';"),
         "2026-12-31=12-31 15:59,2027-01-01=12-31 16:00,2027-02-28=02-28 15:59,2027-03-01=02-28 16:00,"
         "2028-02-29=02-29 15:00,2028-03-01=02-29 17:00,2028-03-31=03-30 16:00",
         "§4 北京零点前一刻算当天、零点算第二天; 跨年、二月、闰年、31 号都落对格子")
    sql(f"""UPDATE truth_vault.note_seen_days SET seen_at[5] = NULL, seen_at[17] = seen_at[17] - interval '1 hour'
            WHERE note_id LIKE '{P}\\_n1%' AND cn_month = '2026-10-01';
        DELETE FROM truth_vault.note_seen_days WHERE note_id LIKE '{P}\\_n2%' AND cn_month = '2026-09-01';""")
    if gaps() == "0":
        raise SystemExit("❌ §4 抠掉几格之后 gaps 还是 0: 数不出漏的")
    run(V46)
    want(content_sha(), full, "§4 抠掉的格子、删掉的行、改早的格子, 再补一遍该全回来")
    sql(f"UPDATE truth_vault.note_seen_days SET seen_at[5] = timestamp '2026-10-05 15:00', seen_at[6] = NULL WHERE note_id = '{P}_n7' AND cn_month = '2026-10-01';")
    run(V46)
    want(sql(f"SELECT seen_at[5] FROM truth_vault.note_seen_days WHERE note_id = '{P}_n7' AND cn_month = '2026-10-01';"),
         "2026-10-05 15:00:00", "§4 小表里记得更晚的不该被改早")
    sql(f"DELETE FROM truth_vault.note_seen_days WHERE note_id = '{P}_n7' AND cn_month = '2026-10-01';")
    run(V46)
    want(content_sha(), full, "§4 收拾回来")
    # 一边补历史、一边有同步在一篇一篇盖戳: 两边都要成 (不先锁整张小表的话, 数据库会掐掉同步那一边)
    sql(f"""INSERT INTO truth_vault.notes (note_id, project_id, raw_content) SELECT '{P}_c' || i, '{P}', 'c' FROM generate_series(1, 60) i;
            INSERT INTO truth_vault.audit_log (schema_name, table_name, row_id, operation, changed_cols)
            SELECT 'truth_vault', 'notes', '{P}_c' || i, 'UPDATE', '{{"last_seen_run_id": ["a", "b"]}}' FROM generate_series(1, 60) i;""")
    sync = subprocess.Popen(PSQL + ["-c", f"""DO $$ DECLARE r record; BEGIN
            FOR r IN SELECT note_id FROM truth_vault.notes WHERE note_id LIKE '{P}\\_c%' ORDER BY md5(note_id) LOOP
                UPDATE truth_vault.notes SET last_seen_run_id = 'r2', last_seen_at = now() WHERE note_id = r.note_id; PERFORM pg_sleep(0.05);
            END LOOP; END $$"""], text=True, stderr=subprocess.PIPE)
    time.sleep(1)
    run(V46)
    err = sync.communicate(timeout=120)[1]
    want((sync.returncode, gaps()), (0, "0"), f"§4 补历史的同时在盖戳, 同步那一边也要成 ({err.strip()[:200]})")
    print("  §4 补历史: 不多不少, 重跑一行不写, 漏了能补, 更晚的不改早, 跨月跨零点落对格子; 和同步同时跑两边都成 ✓")
    # §5
    want(live(STAMP), "0/true", "§5 只盖戳: audit_log 不多一行, 小表今天那格记上")
    want(live(f"INSERT INTO truth_vault.notes (note_id, project_id, raw_content, last_seen_run_id, last_seen_at) VALUES ('{P}_a', '{P}_live', 'c', 'r1', now())"
              " ON CONFLICT (note_id) DO UPDATE SET last_seen_run_id = EXCLUDED.last_seen_run_id, last_seen_at = EXCLUDED.last_seen_at,"
              " raw_content = EXCLUDED.raw_content"), "0/true", "§5 同步走的整行 upsert, 别的列没变")
    want(live(STAMP.replace("last_seen_at = now()", "last_seen_at = now(), raw_content = 'c2'")), "1/true", "§5 盖戳同时改了正文")
    want(live(f"UPDATE truth_vault.notes SET raw_content = raw_content WHERE note_id = '{P}_a'"), "1/false", "§5 只有 updated_at 变、没盖戳: 照记")
    want(live(STAMP.replace("'r1'", "NULL"), pre=STAMP.replace("now()", "now() - interval '1 day'") + f"; DELETE FROM truth_vault.note_seen_days WHERE note_id = '{P}_a';"),
         "1/false", "§5 把戳清空: 照记, 不算读到")
    want(live(f"INSERT INTO truth_vault.notes (note_id, project_id, raw_content, last_seen_run_id) VALUES ('{P}_b', '{P}_live', 'c', 'r1')", "b"),
         "1/true", "§5 新帖入库带戳: 照记, 小表也记")
    want(live(f"INSERT INTO truth_vault.notes (note_id, project_id, raw_content) VALUES ('{P}_b', '{P}_live', 'c')", "b"), "1/false", "§5 新帖入库没带戳")
    want(live(f"DELETE FROM truth_vault.notes WHERE note_id = '{P}_a'", pre=STAMP + ";",
              post=f"SELECT pg_temp.n('{P}_a') || '/' || (SELECT count(*) FROM truth_vault.v_note_seen_days WHERE note_id = '{P}_a' AND project_id IS NULL);"),
         "2/1", "§5 删帖照记 (INSERT + DELETE), 小表里的历史还在")
    want(live(f"UPDATE truth_vault.projects SET brand = 'b2' WHERE project_id = '{P}_live'", "live"), "1/false", "§5 projects 表照记")
    want(live(STAMP, pre=STAMP.replace("'r1'", "'r0'") + f"; UPDATE truth_vault.note_seen_days SET seen_at = "
              f"(SELECT array_agg(x + interval '1 hour' ORDER BY o) FROM unnest(seen_at) WITH ORDINALITY u(x, o)) WHERE note_id = '{P}_a';",
              post=f"SELECT count(*) FROM truth_vault.v_note_seen_days WHERE note_id = '{P}_a' AND last_seen_at = (now() AT TIME ZONE 'UTC') + interval '1 hour';"),
         "1", "§5 那格已经更晚 (两趟同步交错): 不改早")
    res = psql([], f"BEGIN; {LIVE} ALTER TABLE truth_vault.note_seen_days ADD CONSTRAINT ci_no CHECK (note_id <> '{P}_a'); {STAMP}; COMMIT;")
    if res.returncode == 0 or "ci_no" not in res.stderr:
        raise SystemExit("❌ §5 小表写不进去时整次写该失败, 不能悄悄跳过")
    _fixed_clock()
    each = _each_column()
    print(f"  §5 触发器: 只盖戳不多一行、小表记上; 跨零点、跨月、跨年都落对格子; 盖戳同时改 notes 的 {each} 列里任何一列都照样留痕; 别的写照旧 ✓")
    # §6
    today_case = f"""BEGIN; {LIVE}
        UPDATE truth_vault.notes SET publish_time = now() - interval '6 days', raw_extra = jsonb_build_object('维护情况',
            jsonb_build_array(to_char((now() AT TIME ZONE 'Asia/Shanghai')::date - 1, 'FMMM/FMDD') || '🍟')) WHERE note_id = '{P}_a';
        DELETE FROM truth_vault.audit_log WHERE row_id = '{P}_a';
        INSERT INTO truth_vault.audit_log (schema_name, table_name, row_id, operation, changed_cols, occurred_at) VALUES
            ('truth_vault', 'notes', '{P}_a', 'INSERT', '{{"comments_count": 7}}', (now() AT TIME ZONE 'UTC') - interval '5 days');
        SET LOCAL ROLE service_role; {STAMP}; RESET ROLE;"""
    probe = f"SELECT slot_status || ':' || coalesce(comments::text, '-') FROM truth_vault.v_paid_boost_readings WHERE note_id = '{P}_a' AND k = 1; ROLLBACK;"
    want(sql(today_case + probe).splitlines()[-1], "ok:7", "§6 昨天投流、今天只盖了戳: D+1 该读得到")
    want(sql(today_case + old_view() + probe).splitlines()[-1], "missing:not_due:-", "§6 老视图读不到 (= 不先换视图就跳过会坏)")
    print("  §6 只盖了戳的那天, 投流读数照样认得「读到过」 ✓")
    # §7
    now_state = state()
    run(V45)
    want(live(STAMP), "1/true", "§7 重跑 v1_45 = 退回第 4 步: 只盖戳又留痕了, 小表照记")
    sql(old_view())
    want(diff_counts(), "0/0/0/0", "§7 换回老视图")
    run(V47, V48)
    want(state(), now_state, "§7 再往前走又回到现在")
    print("  §7 退回第 4 步、第 3 步, 再走回来, 都对 ✓")
    # §8
    want((verify_row("118"), verify_row("119")), ("0", "0"), "§8 verify #118 / #119 的底数")
    sql(old_function() + LIVE.split("CREATE FUNCTION")[0] + STAMP + ";")
    want(gaps(), "1", "§8 误跑老函数之后漏了一个")
    want(verify_row("118"), "1", "§8 verify #118 也数得出来")
    run(V45, V46, V48)
    want((gaps(), state()), ("0", now_state), "§8 照 v1_45 头里写的补齐")
    sql(old_view())
    want(verify_row("119"), "1", "§8 触发器在跳、视图是老的")
    run(V47)
    want(verify_row("119"), "0", "§8 换回来")
    print("  §8 误跑老函数 / 老视图, verify #118 #119 数得出来, 照文件头补得齐 ✓")
    # §9
    res = psql(["-f", "scripts/check_paid_boost_v1_44.sql"])
    if res.returncode:
        raise SystemExit(f"❌ §9 投流旧夹具在新视图上没过:\n{res.stderr[-2000:]}")
    want(sql("SELECT count(*) FROM truth_vault.note_seen_days WHERE note_id LIKE 'CI\\_V22%';"), "0", "§9 旧夹具在小表里也删干净了")
    print("  §9 投流视图的旧夹具 (v1_22 到 v1_44) 在新视图上全过 ✓")
    # §10
    want(sql("""SELECT string_agg(r || ':' || o || ':' || p, ',' ORDER BY r, o, p)
                FROM unnest(ARRAY['anon', 'authenticated', 'service_role']) r,
                     unnest(ARRAY['note_seen_days', 'v_note_seen_days', 'v_note_seen_gaps']) o,
                     unnest(ARRAY['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'TRUNCATE']) p
                WHERE has_table_privilege(r, 'truth_vault.' || o, p);"""),
         "service_role:note_seen_days:INSERT,service_role:note_seen_days:SELECT,service_role:note_seen_days:UPDATE,"
         "service_role:v_note_seen_days:SELECT,service_role:v_note_seen_gaps:SELECT", "§10 权限")
    want(sql("SELECT relrowsecurity FROM pg_class WHERE oid = 'truth_vault.note_seen_days'::regclass;"), "t", "§10 RLS 开着")
    print("  §10 前端角色什么都没有, service_role 能读能写不能删 ✓")
    sql(CLEAN)
    print("✓ check_note_seen_days_pg.py: all checks passed (夹具已清)")


def _fixed_clock() -> None:
    """把触发器里的「这一刻」换成写死的时刻再盖戳。只拿 now() 比的话, UTC 0–16 点跑看不出忘了加 8 小时。"""
    clock = "now() AT TIME ZONE 'UTC'"
    for f in (V45, V48):
        body = cut(f, "CREATE OR REPLACE FUNCTION truth_vault.audit_row_change()", "$$;\n")
        if body.count(clock) != 1:
            raise SystemExit(f"❌ §5 {f.name}: 触发器里取「这一刻」的写法变了, 这段考不到, 跟着改")
        steps = "".join(body.replace(clock, f"timestamp '{t}'") + STAMP.replace("'r1'", f"'t{i}'") + ";\n" for i, t in enumerate(
            ("2026-12-31 15:59", "2026-12-31 16:30", "2027-02-28 15:59", "2027-02-28 16:30", "2027-03-15 02:20")))
        want(sql(f"BEGIN; {LIVE} {steps} SELECT string_agg(cn_day || '=' || to_char(last_seen_at, 'MM-DD HH24:MI'), ',' ORDER BY cn_day)"
                 f" FROM truth_vault.v_note_seen_days WHERE note_id = '{P}_a'; ROLLBACK;").splitlines()[-1],
             "2026-12-31=12-31 15:59,2027-01-01=12-31 16:30,2027-02-28=02-28 15:59,2027-03-01=02-28 16:30,2027-03-15=03-15 02:20",
             f"§5 {f.name}: 触发器该按北京日落格子")


def _each_column() -> int:
    """notes 的每一列: 盖戳的同时只改这一列, audit_log 该多一行, 里面有这一列和戳。约束先拿掉 (事务里, 回滚), 免得挑值。"""
    return int(sql(f"""BEGIN; {LIVE}
        DO $$ DECLARE c record; BEGIN
            FOR c IN SELECT conname FROM pg_constraint WHERE conrelid = 'truth_vault.notes'::regclass AND contype IN ('c', 'f') LOOP
                EXECUTE format('ALTER TABLE truth_vault.notes DROP CONSTRAINT %I', c.conname); END LOOP;
        END $$;
        CREATE FUNCTION pg_temp.each_column() RETURNS int LANGUAGE plpgsql AS $$
        DECLARE c record; val text; n0 bigint; ch jsonb; k int := 0; bad text[] := '{{}}';
        BEGIN
            FOR c IN SELECT a.attname, format_type(a.atttypid, a.atttypmod) AS t FROM pg_attribute a
                     WHERE a.attrelid = 'truth_vault.notes'::regclass AND a.attnum > 0 AND NOT a.attisdropped AND a.attgenerated = ''
                       AND a.attname NOT IN ('note_id', 'last_seen_at', 'last_seen_run_id', 'updated_at', 'ingested_at') LOOP
                val := CASE WHEN c.t LIKE '%[]' THEN '{{ci1}}' WHEN c.t = 'jsonb' THEN '{{"ci": 1}}' WHEN c.t = 'boolean' THEN 'true'
                            WHEN c.t ~ '^(integer|bigint|smallint|numeric|double|real)' THEN '1'
                            WHEN c.t = 'date' OR c.t LIKE 'timestamp%' THEN '2026-01-02'
                            WHEN c.t = 'uuid' THEN '00000000-0000-0000-0000-000000000001' ELSE 'ci1' END;
                SELECT count(*) INTO n0 FROM truth_vault.audit_log WHERE row_id = '{P}_a';
                -- 先单独把这一列设成 NULL 或别的值保证真会变, 再盖戳 + 改它
                EXECUTE format('UPDATE truth_vault.notes SET %I = %L::%s, last_seen_run_id = %L WHERE note_id = %L', c.attname, val, c.t, 'e' || k, '{P}_a');
                SELECT changed_cols INTO ch FROM truth_vault.audit_log WHERE row_id = '{P}_a' ORDER BY audit_id DESC LIMIT 1;
                IF (SELECT count(*) FROM truth_vault.audit_log WHERE row_id = '{P}_a') <> n0 + 1 OR NOT ch ? c.attname
                   OR ch -> 'last_seen_run_id' ->> 1 IS DISTINCT FROM 'e' || k THEN bad := bad || c.attname::text; END IF;
                k := k + 1;
            END LOOP;
            IF cardinality(bad) > 0 THEN RAISE EXCEPTION '§5 盖戳同时改了这几列却没留痕 (或留得不全): %', bad; END IF;
            RETURN k;
        END $$;
        SELECT pg_temp.each_column(); ROLLBACK;""").splitlines()[-1])


if __name__ == "__main__":
    db = os.environ.get("PGDATABASE") or sql("SELECT current_database()")
    if not (db.startswith("tv_ci") or db in ("tv_repair", "tv_full_ci")):
        raise SystemExit(f"这个夹具只在一次性的 CI 库上跑, 现在连的是 {db}: 停, 什么都没改")
    if sys.argv[1:] not in (["seed"], ["check"]):
        raise SystemExit("用法: check_note_seen_days_pg.py seed | check")
    {"seed": seed, "check": check}[sys.argv[1]]()
