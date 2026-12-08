-- check_audience_inferred_at_backfill_setup.sql —— schemas/notes_v1_40_audience_inferred_at_backfill.sql 的 CI 夹具, 前半 (批 4 ⑩c)。
-- ci.yml sql job 在【同一个 psql 会话】里依次跑: 本文件 → v1_40 → check_audience_inferred_at_backfill.sql (中间那一读)
--   → v1_40 (第二遍) → check_audience_inferred_at_backfill.sql 后半 (同一个文件, 按 :phase 分两段)。临时表在会话里一直在。
-- 夹具 note_id 都带 CIV140 前缀 (合成的), 最后删干净, 连同备份表。
-- ⚠️ 只在一次性的 CI 库上跑 (库名 tv_ci 开头, 或 tv_repair / tv_full_ci): 它会真跑回填、最后照回滚语句撤掉、DROP 备份表;
--    连到生产上跑会把 owner 的回填撤掉。所以开头先查库名, 不对就停、什么都不改。
--
-- 篇 (都有非空的 essence 时间, 除了 E):
--   A  人群非空、没盖戳 → 填成正好它的 essence_annotated_at; updated_at 不变、audit_log 不多行 (触发器关着)
--   B  人群是 {} → 留 NULL                  C  人群 NULL → 留 NULL
--   D  已经盖了戳、和 essence 时间不一样 (合成) → 不动、不进备份
--   E  人群非空、essence 时间是空的 → 留 NULL (回读里算 left_null)
--   F  已经盖了戳、和 essence 时间一样 (代码写的样子) → 不动、不进备份
--   H  同 A; 两遍之后模拟 essence 重标 (两个时间都换成新的), 回滚时不许被撤
--   G  两遍之后才进来的「漏网」篇 (合并前那几晚标的): 第三遍补上、进备份; 回滚时撤掉
--   回滚之后: A 被旧代码重标 (essence 时间换新的、没盖戳) → 第四遍填成新时间, 备份里 A 的 filled_with 跟着换 (原值留 NULL);
--      G 填回同一个值, 备份那一行不动; 第二次照注释回滚照样撤掉 A、G
-- 反证 (改坏 v1_40 之后必须红): SET 成 now() → A 红; 去掉 <> '{}' → B 红; 去掉 audience_inferred_at IS NULL → D 红 (进备份 / 被改);
--   去掉 essence_annotated_at IS NOT NULL → E 进备份, 红; 不关触发器 → A 的 updated_at / audit_log 红; 不开回来 → tgenabled 红;
--   去掉 REVOKE → 默认授权下客户端角色拿到备份表, 红; 第二遍还在改行 → xmin 红; 回滚语句去掉 IS NOT DISTINCT FROM filled_with → H 红;
--   备份 ON CONFLICT 改成 DO NOTHING → 重填后 A 的 filled_with 停在旧值 (第二次回滚撤不掉 A), 红; 去掉 DO UPDATE 的 WHERE → G 的备份行被改, 红。

\set ON_ERROR_STOP on
DO $$
BEGIN
    IF NOT (current_database() LIKE 'tv\_ci%' OR current_database() IN ('tv_repair', 'tv_full_ci')) THEN
        RAISE EXCEPTION 'v1_40 夹具只在一次性的 CI 库上跑, 现在连的是 %: 停, 什么都没改', current_database();
    END IF;
END $$;

-- 上一次跑到一半红了留下的先清掉 (这一段本身可重跑)
DELETE FROM truth_vault.notes WHERE note_id LIKE 'CIV140%';
DELETE FROM truth_vault.audit_log WHERE row_id LIKE 'CIV140%';
DELETE FROM truth_vault.projects WHERE project_id = 'CIV140';
DROP TABLE IF EXISTS truth_vault.backup_notes_audience_inferred_at_20261208;
ALTER TABLE truth_vault.notes ENABLE TRIGGER tv_audit_notes;
ALTER TABLE truth_vault.notes ENABLE TRIGGER tv_notes_updated_at;
ALTER DEFAULT PRIVILEGES IN SCHEMA truth_vault REVOKE SELECT, INSERT ON TABLES FROM anon, authenticated;

INSERT INTO truth_vault.projects (project_id, brand, product, category) VALUES ('CIV140', 'b', 'p', '保健品');
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, inferred_audience_profile, essence_annotated_at, audience_inferred_at) VALUES
    ('CIV140_A', 'CIV140', 'x', '{"demographic": {"gender_skew": "female"}}', '2026-11-20 08:00:01.123456', NULL),
    ('CIV140_B', 'CIV140', 'x', '{}',                                          '2026-11-20 08:00:02', NULL),
    ('CIV140_C', 'CIV140', 'x', NULL,                                          '2026-11-20 08:00:03', NULL),
    ('CIV140_D', 'CIV140', 'x', '{"demographic": {"gender_skew": "male"}}',   '2026-11-20 08:00:04', '2026-11-01 00:00:00'),
    ('CIV140_E', 'CIV140', 'x', '{"demographic": {"gender_skew": "mixed"}}',  NULL,                  NULL),
    ('CIV140_F', 'CIV140', 'x', '{"demographic": {"gender_skew": "female"}}', '2026-11-20 08:00:06', '2026-11-20 08:00:06'),
    ('CIV140_H', 'CIV140', 'x', '{"demographic": {"gender_skew": "female"}}', '2026-11-20 08:00:08', NULL);

-- 回填之前的样子: updated_at、audit_log 行数 (插入那几行), 后面拿来比
CREATE TEMP TABLE _v140_before AS
SELECT note_id, updated_at, (SELECT count(*) FROM truth_vault.audit_log a WHERE a.row_id = n.note_id) AS audit_rows
FROM truth_vault.notes n WHERE note_id LIKE 'CIV140%';

-- 模拟最坏的默认授权: truth_vault 下新建的表默认给客户端角色 (生产没有; 这样 v1_40 的 REVOKE 才真被考到)。中间那一读收回
ALTER DEFAULT PRIVILEGES IN SCHEMA truth_vault GRANT SELECT, INSERT ON TABLES TO anon, authenticated;
