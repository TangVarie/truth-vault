-- check_quarantine_close_i42_setup.sql · owner SQL v1_39 (I-42 ②, 隔离区陈年「待处理」关掉) 的夹具: 铺数据。
-- CI 的 sql job 一行 (在仓库根目录; 中间那个 -f 是 owner SQL 的第一遍, 部署清单守卫 §3 认 `-f schemas/...`):
--   psql -v ON_ERROR_STOP=1 -q -f scripts/check_quarantine_close_i42_setup.sql -f schemas/notes_v1_39_quarantine_close_i42.sql \
--        -f scripts/check_quarantine_close_i42.sql
-- 核对、第二遍、数不对要停、照表注释回滚、回滚之后再关、收尾都在 check_quarantine_close_i42.sql 里 (那份的文件头写了每样要钉什么)。
-- 夹具用真的项目号 (owner SQL 里写死了项目和期望数 69 / 70), 记录号全是合成的 CII42 前缀; 三张表一个真值都没有。
-- 末尾把会话时区设成 Asia/Shanghai、模拟最坏的默认授权, 这样 owner SQL 第一遍的 reviewed_at 要真按 UTC 写、REVOKE 要真起作用。

\set QUIET on
\set ON_ERROR_STOP 1

-- 上一次跑留下的: 备份表 (check 收尾时故意留着, 给 ci.yml 最后一步 check_verify_rows_pg.py 核 #92 / #92b) 和夹具的行。
DROP TABLE IF EXISTS truth_vault.backup_quarantine_i42_20261208;
ALTER DEFAULT PRIVILEGES IN SCHEMA truth_vault REVOKE SELECT, INSERT ON TABLES FROM anon, authenticated;
DELETE FROM truth_vault.undeclared_fields_quarantine WHERE feishu_record_id LIKE 'CII42\_%';

-- 这两个项目在库里还有别的隔离行 (不是本夹具的) 就停: 夹具要的是「正好 69 + 70 行」, 混进别的就数不准。
DO $$
DECLARE n bigint;
BEGIN
    SELECT count(*) INTO n FROM truth_vault.undeclared_fields_quarantine WHERE project_id IN ('ANSHEN_phase1', 'TUGE_phase1');
    IF n > 0 THEN
        RAISE EXCEPTION 'check_quarantine_close_i42_setup: 库里已有 % 行 ANSHEN_phase1 / TUGE_phase1 的隔离行 (别的步骤留下的), 夹具数不准; 停', n;
    END IF;
END $$;

-- 项目 (外键)。记下本夹具新加的, 收尾只删这些。
CREATE TEMP TABLE cii42_projects AS
SELECT p AS project_id FROM unnest(ARRAY['ANSHEN_phase1', 'TUGE_phase1', 'CII42_OTHER']) AS p
WHERE NOT EXISTS (SELECT 1 FROM truth_vault.projects WHERE project_id = p);
INSERT INTO truth_vault.projects (project_id, brand, product, category)
SELECT project_id, 'b', 'p', '保健品' FROM cii42_projects;

-- ═══ 要关的 139 行 (和生产 12-01 一样的形状) ═══════════════════════════════════
-- ANSHEN: 69 行 'undeclared_fields:下次巡查时间', 09-10; TUGE: 70 行 'undeclared_fields' (D-053 之前的写法), 09-02。
INSERT INTO truth_vault.undeclared_fields_quarantine
    (project_id, feishu_record_id, raw_row, undeclared_field_names, reason, status, quarantined_at)
SELECT 'ANSHEN_phase1', 'CII42_a' || lpad(i::text, 3, '0'), jsonb_build_object('下次巡查时间', 46000 + i),
       ARRAY['下次巡查时间'], 'undeclared_fields:下次巡查时间', 'pending', '2026-09-10 03:00'::timestamp + i * interval '1 second'
FROM generate_series(1, 69) AS i;
INSERT INTO truth_vault.undeclared_fields_quarantine
    (project_id, feishu_record_id, raw_row, undeclared_field_names, reason, status, quarantined_at)
SELECT 'TUGE_phase1', 'CII42_t' || lpad(i::text, 3, '0'), jsonb_build_object('下次巡查时间', 46000 + i),
       ARRAY['下次巡查时间'], 'undeclared_fields', 'pending', '2026-09-02 03:00'::timestamp + i * interval '1 second'
FROM generate_series(1, 70) AS i;
-- 本夹具认定的「该关的」139 行 (按记录号 + reason 认; 下面的诱饵记录号都不一样, 或者 reason 不一样)
CREATE TEMP TABLE cii42_target AS
SELECT quarantine_id, project_id FROM truth_vault.undeclared_fields_quarantine
WHERE (feishu_record_id ~ '^CII42_a[0-9]{3}$' AND reason = 'undeclared_fields:下次巡查时间')
   OR (feishu_record_id ~ '^CII42_t[0-9]{3}$' AND reason = 'undeclared_fields');

-- ═══ 诱饵 (都不该动) ═══════════════════════════════════════════════════════
-- ① 每条要关的记录都有一行 pending 的 missing_required:raw_content (twins, 同生产; 按记录号去改就会改到它们)
INSERT INTO truth_vault.undeclared_fields_quarantine
    (project_id, feishu_record_id, raw_row, undeclared_field_names, reason, status, quarantined_at)
SELECT project_id, feishu_record_id, '{}'::jsonb, ARRAY['笔记内容'], 'missing_required:raw_content', 'pending', '2026-08-30 03:00'
FROM truth_vault.undeclared_fields_quarantine
WHERE quarantine_id IN (SELECT quarantine_id FROM cii42_target);
INSERT INTO truth_vault.undeclared_fields_quarantine
    (project_id, feishu_record_id, raw_row, undeclared_field_names, reason, status, review_decision, reviewed_by, reviewed_at, quarantined_at)
VALUES
-- ② ANSHEN 3 行早就关过的 (09-05, 别人的标记): 不碰, reviewed_by / reviewed_at 留原样
    ('ANSHEN_phase1', 'CII42_d_r1', '{}', ARRAY['下次巡查时间'], 'undeclared_fields:下次巡查时间', 'resolved', 'CI 早先关的', 'CI earlier', '2026-09-06 01:00', '2026-09-05 03:00'),
    ('ANSHEN_phase1', 'CII42_d_r2', '{}', ARRAY['下次巡查时间'], 'undeclared_fields:下次巡查时间', 'resolved', 'CI 早先关的', 'CI earlier', '2026-09-06 01:00', '2026-09-05 03:00'),
    ('ANSHEN_phase1', 'CII42_d_r3', '{}', ARRAY['下次巡查时间'], 'undeclared_fields:下次巡查时间', 'resolved', 'CI 早先关的', 'CI earlier', '2026-09-06 01:00', '2026-09-05 03:00'),
-- ③ TUGE 同样条件下 I-03 关过的 (生产 156 行; 别人的标记): 不算进要关的、不碰
    ('TUGE_phase1', 'CII42_d_i03a', '{}', ARRAY['下次巡查时间'], 'undeclared_fields', 'resolved', 'CI I-03', 'CI I-03 marker', '2026-10-16 08:00', '2026-09-02 02:00'),
    ('TUGE_phase1', 'CII42_d_i03b', '{}', ARRAY['下次巡查时间'], 'undeclared_fields', 'resolved', 'CI I-03', 'CI I-03 marker', '2026-10-16 08:00', '2026-09-02 02:00'),
-- ④ TUGE 一行人认领过的 (reviewed, D-053): 同步认它是已知待办, 不碰
    ('TUGE_phase1', 'CII42_d_ack', '{}', ARRAY['下次巡查时间'], 'undeclared_fields', 'reviewed', 'CI 认领', 'owner (via D-053)', '2026-09-09 01:00', '2026-09-02 02:00'),
-- ⑤ TUGE pending 'undeclared_fields', 可是列是 {点赞数} (去掉列名条件就会算进来)
    ('TUGE_phase1', 'CII42_d_other_col', '{}', ARRAY['点赞数'], 'undeclared_fields', 'pending', NULL, NULL, NULL, '2026-09-02 03:30'),
-- ⑥ ANSHEN pending、其余全对, 可是 12-01 才隔离的 (D-055 之后; 去掉日期条件就会算进来)
    ('ANSHEN_phase1', 'CII42_d_late', '{}', ARRAY['下次巡查时间'], 'undeclared_fields:下次巡查时间', 'pending', NULL, NULL, NULL, '2026-12-01 03:00'),
-- ⑦ ANSHEN pending, 列和日期都对, 可 reason 是 TUGE 那种旧写法 (reason 不按项目配对就会算进来)
    ('ANSHEN_phase1', 'CII42_d_oldfmt', '{}', ARRAY['下次巡查时间'], 'undeclared_fields', 'pending', NULL, NULL, NULL, '2026-09-02 03:30'),
-- ⑧ 别的项目 pending 'undeclared_fields', 列和日期都对 (不按项目就会算进来)
    ('CII42_OTHER', 'CII42_d_proj', '{}', ARRAY['下次巡查时间'], 'undeclared_fields', 'pending', NULL, NULL, NULL, '2026-09-02 03:30'),
-- ⑨ ANSHEN pending, 列多了一个 (不是「正好只差这一列」)
    ('ANSHEN_phase1', 'CII42_d_two_cols', '{}', ARRAY['下次巡查时间', '巡查状态'], 'undeclared_fields:下次巡查时间', 'pending', NULL, NULL, NULL, '2026-09-10 03:30');

-- 跑之前整张表的样子 (CI 早先步骤留下的 CI_OK 行也在里面): 核「别的行一个没动」用
CREATE TEMP TABLE cii42_before AS
SELECT quarantine_id, project_id, feishu_record_id, reason, status, review_decision, reviewed_by, reviewed_at, quarantined_at,
       undeclared_field_names, raw_row
FROM truth_vault.undeclared_fields_quarantine;
CREATE TEMP TABLE cii42_t0 AS SELECT (clock_timestamp() AT TIME ZONE 'UTC') - interval '1 second' AS t0;

DO $$
BEGIN
    IF (SELECT count(*) FROM cii42_target) <> 139 THEN
        RAISE EXCEPTION 'check_quarantine_close_i42_setup: 要关的应铺 139 行, 实际 %', (SELECT count(*) FROM cii42_target);
    END IF;
END $$;

-- 会话时区不是 UTC (北京时间): reviewed_at 不带时区, owner SQL 要明写 now() AT TIME ZONE 'UTC', 不然会差 8 小时 (check S1 核)。
SET TIME ZONE 'Asia/Shanghai';
-- 模拟最坏的默认授权 (truth_vault 下新建的表默认给 anon / authenticated; 生产没有), 这样 owner SQL 的 REVOKE 才真被考到
-- (同 check_owner_sql_b2_setup.sql)。check_quarantine_close_i42.sql 一开头就收回。
ALTER DEFAULT PRIVILEGES IN SCHEMA truth_vault GRANT SELECT, INSERT ON TABLES TO anon, authenticated;
