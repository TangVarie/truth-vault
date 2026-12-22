-- truth_vault v1.46 · 把已有的盖戳历史从 audit_log 补进小表 note_seen_days (D-261, 2026-12-22) —— 四步里的第 2 步
-- ════════════════════════════════════════════════════════════════════
-- 做什么: audit_log 里每一次盖戳, 按 帖 × 北京日 取最后一次的时刻, 填进小表对应的格子 (要补哪些由视图 v_note_seen_gaps 说,
--   认法和 v1_22 视图 4 一样)。格子里已经有同一刻或更晚的就不动。只往小表写, audit_log 一行不删不改。
-- 先跑 v1_45 (没有小表、或触发器还没往小表记, 本文件报错停下, 什么都不写)。
-- 要多久、锁不锁: 12-22 生产只读跑过取数那一半, 2.5 秒 (顺着读一遍 audit_log 的 62 万行); 写进去约 2.1 万行。
--   整份估计 10 秒以内 (SQL editor 的 2 分钟上限够用)。不锁 notes / audit_log, 别人照样能读能写。
--   只锁小表自己: 正好同一时刻在盖戳的同步要等到这一份跑完 (反过来也一样)。盖戳的是上午那趟同步, 避开北京 10:15–12:00 和有人手动跑同步的时候就碰不上。
-- 重跑: 随便跑几遍结果都一样, 第二遍改 0 行。以后小表哪天漏了 (见 v1_45 头里「误跑 notes_v1_2」), 再跑一遍就补齐。
-- 退回: 补错了再跑一遍就对。真要清空只能在 v1_48 还没跑过的时候 (DELETE FROM truth_vault.note_seen_days; 再跑本文件);
--   v1_48 跑过之后只盖戳的那些天只有小表里有, 清了就没了。
-- ════════════════════════════════════════════════════════════════════
BEGIN;

DO $$
BEGIN
    IF to_regclass('truth_vault.note_seen_days') IS NULL
       OR (SELECT prosrc FROM pg_proc WHERE oid = 'truth_vault.audit_row_change'::regproc) NOT LIKE '%note_seen_days%' THEN
        RAISE EXCEPTION 'v1_46: 小表还没建好或触发器还没往里记, 先跑 notes_v1_45_note_seen_days.sql';
    END IF;
END $$;

-- 先把小表整张锁住再补: 不锁的话会和正在盖戳的同步一行一行互相等, 数据库可能掐掉同步那一边 (死锁)
LOCK TABLE truth_vault.note_seen_days IN SHARE ROW EXCLUSIVE MODE;

WITH by_month AS (
    SELECT note_id, date_trunc('month', cn_day::timestamp)::date AS cn_month, extract(day FROM cn_day)::int AS d, last_at
    FROM truth_vault.v_note_seen_gaps
),
months AS (      -- 帖 × 月: 31 格
    SELECT m.note_id, m.cn_month, array_agg(b.last_at ORDER BY g.d) AS seen_at
    FROM (SELECT DISTINCT note_id, cn_month FROM by_month) m
    CROSS JOIN generate_series(1, 31) AS g(d)
    LEFT JOIN by_month b ON b.note_id = m.note_id AND b.cn_month = m.cn_month AND b.d = g.d
    GROUP BY m.note_id, m.cn_month
)
INSERT INTO truth_vault.note_seen_days AS s (note_id, cn_month, seen_at)
SELECT note_id, cn_month, seen_at FROM months
ON CONFLICT (note_id, cn_month) DO UPDATE
    SET seen_at = (SELECT array_agg(greatest(u.a, u.b) ORDER BY u.d)
                   FROM unnest(s.seen_at, EXCLUDED.seen_at) WITH ORDINALITY AS u(a, b, d));

COMMIT;

ANALYZE truth_vault.note_seen_days;

-- 跑完看这一行: missing 必须是 0 (audit_log 里有、小表里没有或更早的 帖×天); 12-22 生产约 2.1 万行、46.8 万个 帖×天
SELECT (SELECT count(*) FROM truth_vault.note_seen_days) AS month_rows,
       (SELECT count(*) FROM truth_vault.v_note_seen_days) AS note_days,
       (SELECT count(*) FROM truth_vault.v_note_seen_gaps) AS missing;
