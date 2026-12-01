-- check_audience_inferred_at_backfill.sql —— schemas/notes_v1_40_audience_inferred_at_backfill.sql 的 CI 夹具, 后半 (批 4 ⑩c)。
-- 在同一个 psql 会话里跑两次: 第一遍 v1_40 之后 (中间那一读, 记下快照), 第二遍 v1_40 之后 (第二遍什么都没改、补漏、回滚、
-- 回滚之后重填、再回滚、清场)。哪一次靠会话里有没有 _v140_mid 这张临时表分。篇和反证见 check_audience_inferred_at_backfill_setup.sql 文件头。
-- ⚠️ 和前半一样只在一次性的 CI 库上跑: 后半会真回滚、DROP 备份表, 开头那几句也会改默认授权。所以这里也先查库名, 不对就停、什么都不改
--    (单独跑这个文件也一样)。

\set ON_ERROR_STOP on
DO $$
BEGIN
    IF NOT (current_database() LIKE 'tv\_ci%' OR current_database() IN ('tv_repair', 'tv_full_ci')) THEN
        RAISE EXCEPTION 'v1_40 夹具只在一次性的 CI 库上跑, 现在连的是 %: 停, 什么都没改', current_database();
    END IF;
END $$;

SELECT to_regclass('pg_temp._v140_mid') IS NULL AS v140_first \gset

\if :v140_first
-- ═══ 第一遍 v1_40 之后 ═══════════════════════════════════════════════
ALTER DEFAULT PRIVILEGES IN SCHEMA truth_vault REVOKE SELECT, INSERT ON TABLES FROM anon, authenticated;

DO $$
DECLARE
    got jsonb;
    bk  jsonb;
BEGIN
    SELECT jsonb_object_agg(note_id, audience_inferred_at) INTO got FROM truth_vault.notes WHERE note_id LIKE 'CIV140%';
    IF got->>'CIV140_A' IS DISTINCT FROM to_jsonb('2026-11-20 08:00:01.123456'::timestamp)#>>'{}' THEN
        RAISE EXCEPTION 'v1_40: A 应填成正好它的 essence_annotated_at (到微秒), 实际 %', got->>'CIV140_A';
    END IF;
    IF got->>'CIV140_H' IS DISTINCT FROM to_jsonb('2026-11-20 08:00:08'::timestamp)#>>'{}' THEN
        RAISE EXCEPTION 'v1_40: H 应填成它的 essence_annotated_at, 实际 %', got->>'CIV140_H';
    END IF;
    IF got->>'CIV140_B' IS NOT NULL THEN RAISE EXCEPTION 'v1_40: 人群是 {} 的 B 应留 NULL, 实际 %', got->>'CIV140_B'; END IF;
    IF got->>'CIV140_C' IS NOT NULL THEN RAISE EXCEPTION 'v1_40: 人群是 NULL 的 C 应留 NULL, 实际 %', got->>'CIV140_C'; END IF;
    IF got->>'CIV140_E' IS NOT NULL THEN RAISE EXCEPTION 'v1_40: essence 时间是空的 E 应留 NULL, 实际 %', got->>'CIV140_E'; END IF;
    IF got->>'CIV140_D' IS DISTINCT FROM to_jsonb('2026-11-01 00:00:00'::timestamp)#>>'{}' THEN
        RAISE EXCEPTION 'v1_40: 已经有值的 D 不许动, 实际 %', got->>'CIV140_D';
    END IF;
    IF got->>'CIV140_F' IS DISTINCT FROM to_jsonb('2026-11-20 08:00:06'::timestamp)#>>'{}' THEN
        RAISE EXCEPTION 'v1_40: 已经有值的 F 不许动, 实际 %', got->>'CIV140_F';
    END IF;
    -- 触发器关着写的: updated_at 不变, audit_log 不多行
    IF EXISTS (SELECT 1 FROM truth_vault.notes n JOIN _v140_before b USING (note_id) WHERE n.updated_at IS DISTINCT FROM b.updated_at) THEN
        RAISE EXCEPTION 'v1_40: 回填把 updated_at 改了 (updated_at 触发器没关)';
    END IF;
    IF EXISTS (SELECT 1 FROM _v140_before b
                WHERE (SELECT count(*) FROM truth_vault.audit_log a WHERE a.row_id = b.note_id) <> b.audit_rows) THEN
        RAISE EXCEPTION 'v1_40: 回填往 audit_log 写了行 (审计触发器没关)';
    END IF;
    -- 触发器开回来了
    IF (SELECT string_agg(tgname || '=' || tgenabled::text, ',' ORDER BY tgname) FROM pg_trigger
         WHERE tgrelid = 'truth_vault.notes'::regclass AND tgname IN ('tv_audit_notes', 'tv_notes_updated_at'))
       IS DISTINCT FROM 'tv_audit_notes=O,tv_notes_updated_at=O' THEN
        RAISE EXCEPTION 'v1_40: 跑完 notes 的审计 / updated_at 触发器没开回来';
    END IF;
    -- 备份: 只有这一次填的 A、H, 原值是 NULL, 记下填进去的值
    SELECT jsonb_object_agg(note_id, jsonb_build_array(audience_inferred_at, filled_with)) INTO bk
      FROM truth_vault.backup_notes_audience_inferred_at_20261208 WHERE note_id LIKE 'CIV140%';
    IF bk IS DISTINCT FROM jsonb_build_object(
           'CIV140_A', jsonb_build_array(NULL, '2026-11-20 08:00:01.123456'::timestamp),
           'CIV140_H', jsonb_build_array(NULL, '2026-11-20 08:00:08'::timestamp)) THEN
        RAISE EXCEPTION 'v1_40: 备份表应正好记下 A、H (原值 NULL + 填进去的值), 实际 %', bk;
    END IF;
    IF has_table_privilege('anon', 'truth_vault.backup_notes_audience_inferred_at_20261208',
                           'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER')
       OR has_table_privilege('authenticated', 'truth_vault.backup_notes_audience_inferred_at_20261208',
                              'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER') THEN
        RAISE EXCEPTION 'v1_40: 默认授权下, 备份表 anon / authenticated 还有权限 (REVOKE 没起作用)';
    END IF;
    IF NOT (SELECT relrowsecurity FROM pg_class WHERE oid = 'truth_vault.backup_notes_audience_inferred_at_20261208'::regclass) THEN
        RAISE EXCEPTION 'v1_40: 备份表没开 RLS';
    END IF;
    IF coalesce(col_description('truth_vault.notes'::regclass,
           (SELECT attnum FROM pg_attribute WHERE attrelid = 'truth_vault.notes'::regclass AND attname = 'audience_inferred_at')), '')
       NOT LIKE '%backup_notes_audience_inferred_at_20261208%' THEN
        RAISE EXCEPTION 'v1_40: audience_inferred_at 的列注释没写回填和备份表';
    END IF;
END $$;

-- 快照: 第二遍之后拿来比 (xmin 变了 = 那一行被改过)
CREATE TEMP TABLE _v140_mid AS
SELECT note_id, xmin::text AS x FROM truth_vault.notes WHERE note_id LIKE 'CIV140%';
CREATE TEMP TABLE _v140_mid_bk AS
SELECT note_id, xmin::text AS x FROM truth_vault.backup_notes_audience_inferred_at_20261208;
\echo '  ✓ v1_40 第一遍: 只填人群非空、没盖戳、有 essence 时间的 (正好等于 essence 时间), 别的不动; 触发器关着写、开回来了; 备份 / RLS / 授权 / 列注释都对'

\else
-- ═══ 第二遍 v1_40 之后 ═══════════════════════════════════════════════
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM truth_vault.notes n JOIN _v140_mid m USING (note_id) WHERE n.xmin::text <> m.x) THEN
        RAISE EXCEPTION 'v1_40: 第二遍不该再改任何一篇';
    END IF;
    IF (SELECT count(*) FROM truth_vault.backup_notes_audience_inferred_at_20261208) <> (SELECT count(*) FROM _v140_mid_bk)
       OR EXISTS (SELECT 1 FROM truth_vault.backup_notes_audience_inferred_at_20261208 b JOIN _v140_mid_bk m USING (note_id)
                   WHERE b.xmin::text <> m.x) THEN
        RAISE EXCEPTION 'v1_40: 第二遍不该往备份表加行或改行';
    END IF;
END $$;

-- 漏网的 G (合并之前那几晚标的, 没盖戳) 进来; H 被 essence 重标 (两个时间一起换新的, 代码写的样子)
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, inferred_audience_profile, essence_annotated_at, audience_inferred_at)
VALUES ('CIV140_G', 'CIV140', 'x', '{"demographic": {"gender_skew": "female"}}', '2026-12-07 08:00:07', NULL);
UPDATE truth_vault.notes SET essence_annotated_at = '2026-12-09 08:00:00', audience_inferred_at = '2026-12-09 08:00:00'
 WHERE note_id = 'CIV140_H';
\ir ../schemas/notes_v1_40_audience_inferred_at_backfill.sql
DO $$
BEGIN
    IF (SELECT audience_inferred_at FROM truth_vault.notes WHERE note_id = 'CIV140_G') IS DISTINCT FROM '2026-12-07 08:00:07'::timestamp
       OR NOT EXISTS (SELECT 1 FROM truth_vault.backup_notes_audience_inferred_at_20261208 WHERE note_id = 'CIV140_G') THEN
        RAISE EXCEPTION 'v1_40: 重跑应补上漏网的 G 并记进备份';
    END IF;
    IF (SELECT audience_inferred_at FROM truth_vault.notes WHERE note_id = 'CIV140_H') IS DISTINCT FROM '2026-12-09 08:00:00'::timestamp THEN
        RAISE EXCEPTION 'v1_40: 重跑不许动 essence 重标过的 H';
    END IF;
END $$;

-- 回滚: 照备份表注释里那一句跑 (check_audience_actual.py §5d 核它和文件末尾那一句一字不差), 然后核结果。下面要回滚两次, 写成会话临时函数
CREATE FUNCTION pg_temp.v140_rollback_and_check(round text) RETURNS void LANGUAGE plpgsql AS $f$
DECLARE
    stmt text := substring(obj_description('truth_vault.backup_notes_audience_inferred_at_20261208'::regclass, 'pg_class')
                           FROM '(UPDATE truth_vault\.notes .*?;)');
    got  jsonb;
BEGIN
    IF stmt IS NULL THEN
        RAISE EXCEPTION 'v1_40: 备份表注释里找不到回滚语句';
    END IF;
    EXECUTE stmt;
    SELECT jsonb_object_agg(note_id, audience_inferred_at) INTO got FROM truth_vault.notes WHERE note_id LIKE 'CIV140%';
    IF got->>'CIV140_A' IS NOT NULL OR got->>'CIV140_G' IS NOT NULL THEN
        RAISE EXCEPTION 'v1_40 (%回滚): 照注释回滚之后, 这份文件填的 A、G 应回到 NULL: %', round, got;
    END IF;
    IF got->>'CIV140_H' IS DISTINCT FROM to_jsonb('2026-12-09 08:00:00'::timestamp)#>>'{}' THEN
        RAISE EXCEPTION 'v1_40 (%回滚): 回滚不许撤 essence 之后重标的 H (只撤这份文件填的、之后没改过的), 实际 %', round, got->>'CIV140_H';
    END IF;
    IF got->>'CIV140_D' IS DISTINCT FROM to_jsonb('2026-11-01 00:00:00'::timestamp)#>>'{}'
       OR got->>'CIV140_F' IS DISTINCT FROM to_jsonb('2026-11-20 08:00:06'::timestamp)#>>'{}' THEN
        RAISE EXCEPTION 'v1_40 (%回滚): 回滚不许动原来就有值的 D、F: %', round, got;
    END IF;
END
$f$;
DO $$ BEGIN PERFORM pg_temp.v140_rollback_and_check('第一次'); END $$;

-- 回滚之后又重填 (v1_40 里 ON CONFLICT … DO UPDATE 那条路): 比如回滚之后、代码修好之前, 旧代码又标了一次 A (essence 时间换了、
-- 没盖戳)。第四遍把 A 填成新的时间, 备份里 A 的「填进去的值」跟着换、原值留 NULL; G 填回同一个值, 备份那一行不动 (DO UPDATE 的
-- WHERE 挡着); 第二次照注释回滚照样撤得掉 A、G。
UPDATE truth_vault.notes SET essence_annotated_at = '2026-12-10 08:00:00' WHERE note_id = 'CIV140_A';
CREATE TEMP TABLE _v140_bk_g AS
SELECT xmin::text AS x FROM truth_vault.backup_notes_audience_inferred_at_20261208 WHERE note_id = 'CIV140_G';
\ir ../schemas/notes_v1_40_audience_inferred_at_backfill.sql
DO $$
DECLARE
    bk jsonb;
BEGIN
    IF (SELECT audience_inferred_at FROM truth_vault.notes WHERE note_id = 'CIV140_A') IS DISTINCT FROM '2026-12-10 08:00:00'::timestamp
       OR (SELECT audience_inferred_at FROM truth_vault.notes WHERE note_id = 'CIV140_G') IS DISTINCT FROM '2026-12-07 08:00:07'::timestamp THEN
        RAISE EXCEPTION 'v1_40: 回滚之后重跑, A 应填成新的 essence 时间、G 填回原来的';
    END IF;
    SELECT jsonb_object_agg(note_id, jsonb_build_array(audience_inferred_at, filled_with)) INTO bk
      FROM truth_vault.backup_notes_audience_inferred_at_20261208 WHERE note_id IN ('CIV140_A', 'CIV140_G');
    IF bk IS DISTINCT FROM jsonb_build_object(
           'CIV140_A', jsonb_build_array(NULL, '2026-12-10 08:00:00'::timestamp),
           'CIV140_G', jsonb_build_array(NULL, '2026-12-07 08:00:07'::timestamp)) THEN
        RAISE EXCEPTION 'v1_40: 重填之后备份里 A 的「填进去的值」应换成新的、原值留 NULL, G 不变; 实际 %', bk;
    END IF;
    IF (SELECT xmin::text FROM truth_vault.backup_notes_audience_inferred_at_20261208 WHERE note_id = 'CIV140_G')
       IS DISTINCT FROM (SELECT x FROM _v140_bk_g) THEN
        RAISE EXCEPTION 'v1_40: 填回同一个值的 G, 备份那一行不该被改 (DO UPDATE 的 WHERE)';
    END IF;
END $$;
DO $$ BEGIN PERFORM pg_temp.v140_rollback_and_check('第二次'); END $$;

DELETE FROM truth_vault.notes WHERE note_id LIKE 'CIV140%';
DELETE FROM truth_vault.audit_log WHERE row_id LIKE 'CIV140%';
DELETE FROM truth_vault.projects WHERE project_id = 'CIV140';
DROP TABLE truth_vault.backup_notes_audience_inferred_at_20261208;
DROP TABLE _v140_before, _v140_mid, _v140_mid_bk, _v140_bk_g;
DROP FUNCTION pg_temp.v140_rollback_and_check(text);
\echo '  ✓ v1_40 第二遍: 一行不改、备份不多行; 漏网的第三遍补上; 照注释回滚只撤这份文件填的 (重标过的不撤); 回滚后重填, 备份的填进去的值跟着换, 再回滚照样撤得掉; 清场'
\endif
