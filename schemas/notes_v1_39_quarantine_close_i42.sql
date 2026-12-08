-- truth_vault v1.39 · 隔离区陈年「待处理」关掉: ANSHEN 69 行、TUGE 70 行 (I-42 ②) —— owner 在 SQL editor 跑, 一次跑完整个文件
-- ════════════════════════════════════════════════════════════════════
-- 为什么: 2026-09 初运营给 ANSHEN、TUGE 的表加了「下次巡查时间」这一列。当时 (D-021) 没声明的列会让整行进隔离表
--   truth_vault.undeclared_fields_quarantine, 留下 139 行 status = 'pending' (「待处理」)。
--   D-055 (09-11) 起没声明的列只收进 raw_extra._undeclared、不再整行隔离; 这一列后来也声明了 (ANSHEN) 或改了名
--   (TUGE 现在叫「下次检查时间」, D-175 第 4 条)。所以这 139 行不会再被写、也不会自己变。
--   没有代码读 pending 的行: 同步只读人认领过的 reviewed / rejected (D-053, _common.fetch_acknowledged_quarantine),
--   看板、视图、别的仓都不读这张表 (12-01 grep: TV 里只有 _common.py 和同步脚本, autowriter / Jev / linkcheck 一处都没有)。
--   关掉只是记账, 让隔离表里的「待处理」只剩真要人看的。
-- 动哪几行 (下面 0、1 节; 几样全对上才算):
--   ANSHEN_phase1: reason = 'undeclared_fields:下次巡查时间'
--   TUGE_phase1:   reason = 'undeclared_fields' (D-053 之前的写法, 不带列名)
--   并且 undeclared_field_names 正好是 {下次巡查时间}、quarantined_at 早于 2026-09-11 (D-055 那天)、status 还是 'pending'。
--   同样条件下 TUGE 还有 156 行 10-16 已经关成 resolved 的 (I-03, 不是本文件的标记): 不算、不碰, 回读里的 others 就是它们。
-- 只改这几行的 4 列: status → 'resolved'; review_decision → 下面 0 节那句固定的话 (不带任何客户内容);
--   reviewed_by → 'owner (via I-42)' (同 11-27 HATHERINE 那一行的 'owner (via D-053)'); reviewed_at → 跑的时刻 (UTC, 这一列不带时区)。
--   别的列、别的行一个不碰。同一条飞书记录还各有一行 'missing_required:raw_content' (当时缺正文), 69 + 70 行照旧 pending、不碰。
--   为什么是 resolved: 同 I-03 (10-16 关 2,477 行旧隔离行用的就是它)。照 D-053, resolved 不算认领: 这几条哪天要是
--   又因为同一个原因被隔离, 当晚照样红 —— 那就是真的退回去了, 该红。
-- 生产 12-01 只读 (只出计数):
--   ANSHEN_phase1 69 行 (都是 09-10 隔离的; 69 条记录都不在 notes 里)
--   TUGE_phase1   70 行 (都是 09-02 隔离的; 其中 8 条记录后来进了 notes)
--   139 行 review_decision / reviewed_by / reviewed_at 都是空, raw_row 里都没有「笔记内容」, 一行一条记录、不重复,
--   每条记录都还有一行 pending 的 missing_required:raw_content (twins: ANSHEN 69、TUGE 70)。
--   69 / 70 写死在下面 0 节。库里对不上 (有人手关了几行、或又多出几行) 就 RAISE、整份回滚, 什么都不改。
-- 安全重跑: 改过的行已经是 resolved + 'owner (via I-42)', 再跑认得出 —— 打一行「已经跑过」, 0 行变化。
--   一个项目改了一半 (有的改了、有的没改), 或跑过之后有人又改过其中几行, 也 RAISE 停下, 不去补一半。
-- 备份: truth_vault.backup_quarantine_i42_20261208, 每行一条: 改之前的 status / review_decision / reviewed_by / reviewed_at,
--   连同 project_id、feishu_record_id、reason、quarantined_at (同 I-03 的 backup_quarantine_resolve_20261016)。不删行, 所以不存 raw_row。
--   只补没备份过的行, 重跑不覆盖第一次的值。表开 RLS、收回 anon / authenticated 的权限 (verify #92b)。
--   按 D-136 留着不删; 登记在 docs/backup-registry.md (verify #92), 你不用做什么。回滚 SQL 写在这张表的注释里, 文件末尾也有一份 (注释掉的)。
-- 什么时候跑: 登记这张备份表的 PR 合了之后 (先跑的话生产 verify #92 会读 1, 直到合并)。别的不挑: 没有代码读这几行,
--   夜跑写隔离表用的是 ignore_duplicates、碰到的是别的 reason。0 元。
-- 夹具: scripts/check_quarantine_close_i42_setup.sql + scripts/check_quarantine_close_i42.sql (ci.yml sql job: 跑两遍、
--   数不对要停、照表注释回滚、回滚之后能再关)。
-- 跑完看回读: 5 节按项目 (pending_left 0、resolved_marker = marker_rows = backup_rows = want、twins 和 others 跑前跑后一样),
--   6 节是提交之后的合计: 第一次跑完应是 resolved_marker 139、pending_left 0、backup_rows 139, 之后一直是这几个数。
-- ════════════════════════════════════════════════════════════════════

BEGIN;

-- ── 0. 期望数 (生产 12-01 只读; 对不上就停) 和要写的那几个字 ─────────────────────
CREATE TEMP TABLE i42_expect (project_id text PRIMARY KEY, reason text NOT NULL, n int NOT NULL) ON COMMIT DROP;
INSERT INTO i42_expect VALUES
    ('ANSHEN_phase1', 'undeclared_fields:下次巡查时间', 69),
    ('TUGE_phase1',   'undeclared_fields',              70);
CREATE TEMP TABLE i42_mark (reviewed_by text NOT NULL, review_decision text NOT NULL) ON COMMIT DROP;
INSERT INTO i42_mark VALUES ('owner (via I-42)',
    'I-42 ②: 2026-09 未声明列「下次巡查时间」让整行进了隔离的陈年行。D-055 (09-11) 起未声明列只收进 raw_extra、不再整行隔离, '
    '这个原因不会再写; 同一记录当时缺正文的那件事由它的 missing_required:raw_content 行照旧管 (本次不碰)');
DO $$
BEGIN
    IF (SELECT sum(n) FROM i42_expect) <> 139 OR (SELECT count(*) FROM i42_expect) <> 2 THEN
        RAISE EXCEPTION 'v1_39: 期望数表和文件头 (ANSHEN 69 + TUGE 70 = 139) 对不上, 文件被改坏了: 停, 什么都没改';
    END IF;
END $$;

-- ── 1. 找行: 这两个项目、各自那个 reason、只差「下次巡查时间」一列、D-055 之前隔离的。
--       还是 pending 的 (todo, 这一遍要改) 和本文件改过的 (resolved + 'owner (via I-42)') 都算进来; 别的 (I-03 关过的那些) 不算 ──
CREATE TEMP TABLE i42_target ON COMMIT DROP AS
SELECT q.quarantine_id, q.project_id, q.feishu_record_id, (q.status = 'pending') AS todo
FROM truth_vault.undeclared_fields_quarantine q
JOIN i42_expect e ON e.project_id = q.project_id AND e.reason = q.reason
WHERE q.undeclared_field_names = ARRAY['下次巡查时间']::text[]
  AND q.quarantined_at < '2026-09-11'
  AND (q.status = 'pending' OR (q.status = 'resolved' AND q.reviewed_by = (SELECT reviewed_by FROM i42_mark)));

-- ── 2. 跑之前: 每个项目的数 (state: pending = 这一遍要改; applied = 已经跑过, 不改; 别的 = 停)
--       twins = 同一记录那行 pending 的 missing_required:raw_content (不碰, 跑完要一样);
--       others = 同样条件、但不是 pending 也不是本文件标的 (TUGE 12-01 是 156 行 I-03 关的; 不碰, 跑完要一样) ─────
CREATE TEMP TABLE i42_state ON COMMIT DROP AS
SELECT e.project_id, e.reason, e.n AS want,
       count(t.quarantine_id) FILTER (WHERE t.todo) AS pending,
       count(t.quarantine_id) FILTER (WHERE NOT t.todo) AS applied,
       (SELECT count(*) FROM truth_vault.undeclared_fields_quarantine w
         WHERE w.project_id = e.project_id AND w.reason = 'missing_required:raw_content' AND w.status = 'pending'
           AND w.feishu_record_id IN (SELECT x.feishu_record_id FROM i42_target x WHERE x.project_id = e.project_id)) AS twins,
       (SELECT count(*) FROM truth_vault.undeclared_fields_quarantine o
         WHERE o.project_id = e.project_id AND o.reason = e.reason AND o.undeclared_field_names = ARRAY['下次巡查时间']::text[]
           AND o.quarantined_at < '2026-09-11'
           AND NOT EXISTS (SELECT 1 FROM i42_target x WHERE x.quarantine_id = o.quarantine_id)) AS others,
       ''::text AS state
FROM i42_expect e
LEFT JOIN i42_target t ON t.project_id = e.project_id
GROUP BY e.project_id, e.reason, e.n;
UPDATE i42_state SET state = CASE
    WHEN pending = want AND applied = 0 THEN 'pending'
    WHEN pending = 0 AND applied = want THEN 'applied'
    ELSE 'mixed' END;
SELECT 'before' AS step, project_id, state, pending, applied, want, twins, others FROM i42_state ORDER BY project_id;

DO $$
DECLARE r record;
BEGIN
    FOR r IN SELECT * FROM i42_state ORDER BY project_id LOOP
        IF r.state = 'mixed' AND r.applied = 0 THEN
            RAISE EXCEPTION 'v1_39: % 待处理的有 % 行 (期望 %): 库变了 (有人手关了几行, 或又多出几行); 停, 什么都没改。先只读重数, 再改文件头和 0 节的期望数',
                r.project_id, r.pending, r.want;
        ELSIF r.state = 'mixed' THEN
            RAISE EXCEPTION 'v1_39: % 本文件关过的 % 行、还待处理的 % 行 (第一次跑应 0 / %, 跑过应 % / 0): 改了一半, 或跑过之后又有人改过 / 又多出几行; 停, 什么都没改',
                r.project_id, r.applied, r.pending, r.want, r.want;
        END IF;
    END LOOP;
    IF NOT EXISTS (SELECT 1 FROM i42_state WHERE state = 'pending') THEN
        RAISE NOTICE 'v1_39: 两个项目都已经跑过, 没有要改的 (0 行变化)';
    ELSE
        RAISE NOTICE 'v1_39: 这一遍关 % 行 (%); 已经跑过的 %',
            (SELECT sum(pending) FROM i42_state WHERE state = 'pending'),
            (SELECT string_agg(project_id, ' / ' ORDER BY project_id) FROM i42_state WHERE state = 'pending'),
            coalesce((SELECT string_agg(project_id, ' / ' ORDER BY project_id) FROM i42_state WHERE state = 'applied'), '无');
    END IF;
END $$;

-- ── 3. 备份 (从表里现读改之前的值; 只补没备份过的行) ────────────────────────────
CREATE TABLE IF NOT EXISTS truth_vault.backup_quarantine_i42_20261208 (
    quarantine_id    text PRIMARY KEY,
    project_id       text NOT NULL,
    feishu_record_id text,
    reason           text NOT NULL,
    status           text,
    review_decision  text,
    reviewed_by      text,
    reviewed_at      timestamp,
    quarantined_at   timestamp,
    backed_up_at     timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE truth_vault.backup_quarantine_i42_20261208 ENABLE ROW LEVEL SECURITY;
DO $$
DECLARE r TEXT;
BEGIN
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('REVOKE ALL ON truth_vault.backup_quarantine_i42_20261208 FROM %I', r);
        END IF;
    END LOOP;
END $$;
INSERT INTO truth_vault.backup_quarantine_i42_20261208
    (quarantine_id, project_id, feishu_record_id, reason, status, review_decision, reviewed_by, reviewed_at, quarantined_at)
SELECT q.quarantine_id, q.project_id, q.feishu_record_id, q.reason, q.status, q.review_decision, q.reviewed_by, q.reviewed_at,
       q.quarantined_at
FROM truth_vault.undeclared_fields_quarantine q
JOIN i42_target t ON t.quarantine_id = q.quarantine_id
WHERE t.todo
ON CONFLICT (quarantine_id) DO NOTHING;

COMMENT ON TABLE truth_vault.backup_quarantine_i42_20261208 IS
'I-42 ② (v1_39, 2026-12-08): 隔离区 ANSHEN_phase1 69 行、TUGE_phase1 70 行陈年「待处理」(2026-09 未声明列「下次巡查时间」整行隔离) 关成 resolved 之前, 每行的 status / review_decision / reviewed_by / reviewed_at 原值。
回滚 (只还原本文件关过、之后没人再改过的行; 跑完可以再跑 schemas/notes_v1_39_quarantine_close_i42.sql 重新关):
-- >>> i42 undo
UPDATE truth_vault.undeclared_fields_quarantine q SET status = b.status, review_decision = b.review_decision, reviewed_by = b.reviewed_by, reviewed_at = b.reviewed_at FROM truth_vault.backup_quarantine_i42_20261208 b WHERE q.quarantine_id = b.quarantine_id AND q.status = ''resolved'' AND q.reviewed_by = ''owner (via I-42)'';
-- <<< i42 undo
登记在 docs/backup-registry.md (D-136: 留着, 不删)。';

-- ── 4. 改 (只改这一遍要改的 pending 行) ─────────────────────────────────
UPDATE truth_vault.undeclared_fields_quarantine q
SET status = 'resolved',
    review_decision = m.review_decision,
    reviewed_by = m.reviewed_by,
    reviewed_at = now() AT TIME ZONE 'UTC'
FROM i42_mark m
WHERE q.quarantine_id IN (SELECT quarantine_id FROM i42_target WHERE todo)
  AND q.status = 'pending';

-- ── 5. 回读 (对不上就 RAISE、整份回滚) ─────────────────────────────────
-- 第一次跑完和之后: pending_left 0、resolved_marker = marker_rows = backup_rows = want、twins / others 和跑之前一样。
CREATE TEMP TABLE i42_after ON COMMIT DROP AS
SELECT s.project_id, s.want, s.twins AS twins_before, s.others AS others_before,
       count(q.quarantine_id) FILTER (WHERE q.status = 'pending') AS pending_left,
       count(q.quarantine_id) FILTER (WHERE q.status = 'resolved' AND q.reviewed_by = m.reviewed_by
                                        AND q.review_decision = m.review_decision AND q.reviewed_at IS NOT NULL) AS resolved_marker,
       count(q.quarantine_id) FILTER (WHERE NOT coalesce(q.status = 'pending'
                                                         OR (q.status = 'resolved' AND q.reviewed_by = m.reviewed_by), false)) AS others,
       (SELECT count(*) FROM truth_vault.undeclared_fields_quarantine a
         WHERE a.project_id = s.project_id AND a.reviewed_by = m.reviewed_by) AS marker_rows,
       (SELECT count(*) FROM truth_vault.backup_quarantine_i42_20261208 b WHERE b.project_id = s.project_id) AS backup_rows,
       (SELECT count(*) FROM truth_vault.undeclared_fields_quarantine w
         WHERE w.project_id = s.project_id AND w.reason = 'missing_required:raw_content' AND w.status = 'pending'
           AND w.feishu_record_id IN (SELECT x.feishu_record_id FROM i42_target x WHERE x.project_id = s.project_id)) AS twins
FROM i42_state s
CROSS JOIN i42_mark m
LEFT JOIN truth_vault.undeclared_fields_quarantine q
       ON q.project_id = s.project_id AND q.reason = s.reason AND q.undeclared_field_names = ARRAY['下次巡查时间']::text[]
      AND q.quarantined_at < '2026-09-11'
GROUP BY s.project_id, s.want, s.twins, s.others, m.reviewed_by;
SELECT 'after' AS step, project_id, want, pending_left, resolved_marker, marker_rows, backup_rows, twins_before, twins,
       others_before, others
FROM i42_after ORDER BY project_id;

DO $$
DECLARE r record; stray bigint;
BEGIN
    FOR r IN SELECT * FROM i42_after ORDER BY project_id LOOP
        IF r.pending_left <> 0 OR r.resolved_marker <> r.want OR r.marker_rows <> r.want OR r.backup_rows <> r.want
           OR r.twins <> r.twins_before OR r.others <> r.others_before THEN
            RAISE EXCEPTION 'v1_39: % 回读不对 (pending_left % 应 0, resolved_marker % / marker_rows % / backup_rows % 应 %, twins % 应 %, others % 应 %); 停, 整份回滚, 什么都没改',
                r.project_id, r.pending_left, r.resolved_marker, r.marker_rows, r.backup_rows, r.want,
                r.twins, r.twins_before, r.others, r.others_before;
        END IF;
    END LOOP;
    SELECT count(*) INTO stray FROM truth_vault.undeclared_fields_quarantine
    WHERE reviewed_by = (SELECT reviewed_by FROM i42_mark) AND project_id NOT IN (SELECT project_id FROM i42_expect);
    IF stray > 0 THEN
        RAISE EXCEPTION 'v1_39: 别的项目里有 % 行带着本文件的标记; 停, 整份回滚, 什么都没改', stray;
    END IF;
END $$;

COMMIT;

-- ── 6. 提交之后再读一遍 (SQL editor 只显示最后一个结果; 第一次跑完应是 139 / 0 / 139, 之后一直是这几个数) ─────
SELECT 'committed' AS step,
       count(*) FILTER (WHERE q.status = 'resolved' AND q.reviewed_by = 'owner (via I-42)') AS resolved_marker,
       count(*) FILTER (WHERE q.status = 'pending') AS pending_left,
       (SELECT count(*) FROM truth_vault.backup_quarantine_i42_20261208) AS backup_rows
FROM truth_vault.undeclared_fields_quarantine q
JOIN (VALUES ('ANSHEN_phase1', 'undeclared_fields:下次巡查时间'), ('TUGE_phase1', 'undeclared_fields')) e(project_id, reason)
  ON e.project_id = q.project_id AND e.reason = q.reason
WHERE q.undeclared_field_names = ARRAY['下次巡查时间']::text[] AND q.quarantined_at < '2026-09-11';

-- ── 回滚 (要撤就去掉每行开头的 "-- ", 整段跑; 只还原本文件关过、之后没人再改过的行, 照备份表; 跑完可以再跑本文件重新关) ──────
-- 同一句也在备份表的注释里 (夹具照注释那一份跑, 并核两份一字不差)。
-- >>> i42 undo
-- UPDATE truth_vault.undeclared_fields_quarantine q SET status = b.status, review_decision = b.review_decision, reviewed_by = b.reviewed_by, reviewed_at = b.reviewed_at FROM truth_vault.backup_quarantine_i42_20261208 b WHERE q.quarantine_id = b.quarantine_id AND q.status = 'resolved' AND q.reviewed_by = 'owner (via I-42)';
-- <<< i42 undo
