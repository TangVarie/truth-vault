-- check_dash_pulse_v7.sql —— schemas/dashboard_views_v7_pulse_desk.sql 的 CI 夹具后半 (批 4 ⑥; D-170 工程第 8 条 / AU-S7b)。
-- 前半 scripts/check_dash_pulse_v7_setup.sql 和 v7 两遍在同一条 psql 里先跑 (同一个会话, 临时表 pulse_oid 在)。
-- 一开头 (事务外) 撤掉前半模拟的 Supabase 默认授权; 别的全在一个事务里, 最后 ROLLBACK, 一行不留。
-- 断言失败 → RAISE EXCEPTION → psql (ON_ERROR_STOP) 非零退出, 这一步红。只用合成数据 (项目 CI_PULSE7)。
--
-- 事务里先把三张心跳表 (note_sync_runs / metric_snapshots / tv_note_links) 清空、所有帖的写作台血缘清空,
-- 前面步骤留下的行就决定不了结果。now() 在一个事务里不变, 所以边界能卡到微秒。
--   (a) 血缘篇数 = 2: 两篇有 source_autowriter_version_id; 第三篇只有 synced_to_aw_at 和 source_autowriter_item_id
--       (item_id 三篇都有、synced_to_aw_at 只有第三篇: 数 count(*) / item_id / synced_to_aw_at 分别得一大堆 / 3 / 1)
--   (b) 三个心跳各自: 正好 36 小时 online; 36 小时 + 1 微秒 stale; 正好 72 小时 stale; 72 小时 + 1 微秒 down; 没行 none
--   (c) 写作台: updated_at 100 小时前、gate_at 1 小时前 → online; updated_at 1 小时前、gate_at 空 → online;
--       updated_at 100 小时前、gate_at 空 → down
--   (d) 飞书同步: 只有一趟没扫完的 (completed_at 空, started_at 刚刚) → none; 再加一趟 100 小时前扫完的 → down
--   (e) 指标快照: 会话时区设成 Asia/Shanghai, 存一条 UTC 正好 36 小时前的 collected_at (不带时区) → online
--   (f) 视图 oid 和 v7 跑之前 (前半记的) 一样 —— 是 CREATE OR REPLACE, 不是 DROP + CREATE
--   (g) anon / authenticated 能读、没有 INSERT / UPDATE / DELETE / TRUNCATE (前半模拟了默认授权, DROP + CREATE 会带上)
--   (h) 24 列: 前 18 列和 v5 一个名字一个名字一样、顺序一样; 后 6 列是 v7 的新列, 类型对
-- 反证 (改坏 v7 之后必须红; 12-0x 本机逐条实改实跑过, 见批 4 ⑥ 的 PR 说明):
--   任一 CASE 的 >= 改成 >                       → (b) 正好 36 / 72 小时那条红
--   36 改 48 或 72 改 96                          → (b) 36 小时 + 1 微秒 / 72 小时 + 1 微秒那条红
--   写作台只取 max(updated_at)                    → (c) 第一条红;  只取 max(gate_at) → (b)(c) 红
--   飞书同步取 started_at, 或 coalesce(completed_at, started_at) → (d) 红
--   collected_at 去掉 AT TIME ZONE 'UTC'          → (e) 读成 44 小时 (stale), 红
--   血缘数成 count(*) / synced_to_aw_at / source_autowriter_item_id → (a) 红
--   改成 DROP VIEW + CREATE                       → (f) oid 变了、(g) anon 拿到写权限, 红
--   v5 的列改名 / 调顺序 / 改类型                 → CREATE OR REPLACE 自己就报错; 绕过去也是 (h) 红
\set ON_ERROR_STOP on
DO $$
BEGIN
    IF NOT (current_database() LIKE 'tv\_ci%' OR current_database() IN ('tv_repair', 'tv_full_ci')) THEN
        RAISE EXCEPTION '看板脉搏 v7 夹具只在一次性的 CI 库上跑, 现在连的是 %: 停, 什么都没改', current_database();
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
        ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM anon, authenticated;   -- 撤前半模拟的默认授权
    END IF;
END $$;

BEGIN;
CREATE FUNCTION pg_temp.pulse_expect(label text, got text, want text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    IF got IS DISTINCT FROM want THEN
        RAISE EXCEPTION '看板脉搏 v7 %: 实得 %, 应为 %', label, coalesce(got, 'NULL'), want;
    END IF;
END $$;

DELETE FROM truth_vault.note_sync_presence;
DELETE FROM truth_vault.note_sync_runs;
DELETE FROM truth_vault.metric_snapshots;
DELETE FROM autowriter.tv_note_links;
UPDATE truth_vault.notes SET source_autowriter_version_id = NULL, source_autowriter_item_id = NULL, synced_to_aw_at = NULL
 WHERE source_autowriter_version_id IS NOT NULL OR source_autowriter_item_id IS NOT NULL OR synced_to_aw_at IS NOT NULL;
INSERT INTO truth_vault.projects (project_id, brand, product, category) VALUES ('CI_PULSE7', 'b', 'p', '其他') ON CONFLICT DO NOTHING;
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, source_autowriter_version_id, source_autowriter_item_id, synced_to_aw_at) VALUES
  ('CI_PULSE7_n1', 'CI_PULSE7', 'c', gen_random_uuid(), gen_random_uuid(), NULL),
  ('CI_PULSE7_n2', 'CI_PULSE7', 'c', gen_random_uuid(), gen_random_uuid(), NULL),
  ('CI_PULSE7_n3', 'CI_PULSE7', 'c', NULL,              gen_random_uuid(), now());

DO $$
DECLARE
    t0 timestamptz := now();
    c record;
    v5 text[] := ARRAY['notes_total', 'last_update', 'last_ingest', 'feishu_n', 'annotated_n', 'annotated_last',
                       'ssll_n', 'ssll_last', 'aw_n', 'aw_last', 'accounts_n', 'snaps_n', 'snaps_last',
                       'audit_n', 'audit_last', 'projects_n', 'pipeline_runs_n', 'server_now'];
    v7 text[] := ARRAY['desk_lineage_n:bigint', 'desk_sync_last:timestamp with time zone', 'sync_run_last:timestamp with time zone',
                       'desk_state:text', 'sync_run_state:text', 'snaps_state:text'];
    cols text[];
    r text;
    p text;
BEGIN
    -- (a)
    PERFORM pg_temp.pulse_expect('(a) 血缘篇数 desk_lineage_n', (SELECT desk_lineage_n::text FROM public.v_dash_system_pulse), '2');

    -- (b) 三个心跳的 36 / 72 小时边界
    FOR c IN SELECT * FROM (VALUES
            (interval '36:00:00',        'online', '正好 36 小时'),
            (interval '36:00:00.000001', 'stale',  '36 小时 + 1 微秒'),
            (interval '72:00:00',        'stale',  '正好 72 小时'),
            (interval '72:00:00.000001', 'down',   '72 小时 + 1 微秒')) v(age, want, label) LOOP
        DELETE FROM autowriter.tv_note_links;
        INSERT INTO autowriter.tv_note_links (note_id, updated_at, gate_at) VALUES ('CI_PULSE7_n1', t0 - c.age, NULL);
        PERFORM pg_temp.pulse_expect('(b) 写作台 ' || c.label, (SELECT desk_state FROM public.v_dash_system_pulse), c.want);

        DELETE FROM truth_vault.note_sync_runs;
        INSERT INTO truth_vault.note_sync_runs (run_id, project_id, started_at, completed_at, seen_count)
        VALUES ('CI_PULSE7_r1', 'CI_PULSE7', t0 - c.age - interval '10 minutes', t0 - c.age, 0);
        PERFORM pg_temp.pulse_expect('(b) 飞书同步 ' || c.label, (SELECT sync_run_state FROM public.v_dash_system_pulse), c.want);

        DELETE FROM truth_vault.metric_snapshots;
        INSERT INTO truth_vault.metric_snapshots (note_id, collected_at) VALUES ('CI_PULSE7_n1', (t0 AT TIME ZONE 'UTC') - c.age);
        PERFORM pg_temp.pulse_expect('(b) 指标快照 ' || c.label, (SELECT snaps_state FROM public.v_dash_system_pulse), c.want);
    END LOOP;
    DELETE FROM autowriter.tv_note_links;
    DELETE FROM truth_vault.note_sync_runs;
    DELETE FROM truth_vault.metric_snapshots;
    PERFORM pg_temp.pulse_expect('(b) 三张表都没行',
        (SELECT desk_state || '/' || sync_run_state || '/' || snaps_state FROM public.v_dash_system_pulse), 'none/none/none');

    -- (c) 写作台取 updated_at 和 gate_at 里晚的那个; gate_at 可空
    INSERT INTO autowriter.tv_note_links (note_id, updated_at, gate_at) VALUES ('CI_PULSE7_n1', t0 - interval '100 hours', t0 - interval '1 hour');
    PERFORM pg_temp.pulse_expect('(c) updated_at 100 小时前、gate_at 1 小时前', (SELECT desk_state FROM public.v_dash_system_pulse), 'online');
    DELETE FROM autowriter.tv_note_links;
    INSERT INTO autowriter.tv_note_links (note_id, updated_at, gate_at) VALUES ('CI_PULSE7_n1', t0 - interval '1 hour', NULL);
    PERFORM pg_temp.pulse_expect('(c) updated_at 1 小时前、gate_at 空', (SELECT desk_state FROM public.v_dash_system_pulse), 'online');
    DELETE FROM autowriter.tv_note_links;
    INSERT INTO autowriter.tv_note_links (note_id, updated_at, gate_at) VALUES ('CI_PULSE7_n1', t0 - interval '100 hours', NULL);
    PERFORM pg_temp.pulse_expect('(c) updated_at 100 小时前、gate_at 空', (SELECT desk_state FROM public.v_dash_system_pulse), 'down');

    -- (d) 飞书同步只认扫完的
    INSERT INTO truth_vault.note_sync_runs (run_id, project_id, started_at) VALUES ('CI_PULSE7_r2', 'CI_PULSE7', t0 - interval '1 minute');
    PERFORM pg_temp.pulse_expect('(d) 只有一趟没扫完的', (SELECT sync_run_state FROM public.v_dash_system_pulse), 'none');
    INSERT INTO truth_vault.note_sync_runs (run_id, project_id, started_at, completed_at, seen_count)
    VALUES ('CI_PULSE7_r3', 'CI_PULSE7', t0 - interval '101 hours', t0 - interval '100 hours', 0);
    PERFORM pg_temp.pulse_expect('(d) 100 小时前扫完一趟 + 一趟没扫完的', (SELECT sync_run_state FROM public.v_dash_system_pulse), 'down');

    -- (e) collected_at 不带时区, 是 UTC: 会话时区换成 +8 也照 UTC 读 (SET LOCAL, 到 ROLLBACK 为止)
    PERFORM set_config('TimeZone', 'Asia/Shanghai', true);
    INSERT INTO truth_vault.metric_snapshots (note_id, collected_at) VALUES ('CI_PULSE7_n1', (now() AT TIME ZONE 'UTC') - interval '36 hours');
    PERFORM pg_temp.pulse_expect('(e) 会话时区 Asia/Shanghai, UTC 正好 36 小时前的快照', (SELECT snaps_state FROM public.v_dash_system_pulse), 'online');

    -- (f) oid 没变
    PERFORM pg_temp.pulse_expect('(f) 视图 oid (v7 跑之前 → 之后)',
        ('public.v_dash_system_pulse'::regclass::oid)::text, (SELECT oid::text FROM pg_temp.pulse_oid));

    -- (g) 前端角色只读
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        CONTINUE WHEN NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r);
        PERFORM pg_temp.pulse_expect('(g) ' || r || ' 能读', has_table_privilege(r, 'public.v_dash_system_pulse', 'SELECT')::text, 'true');
        FOREACH p IN ARRAY ARRAY['INSERT', 'UPDATE', 'DELETE', 'TRUNCATE'] LOOP
            PERFORM pg_temp.pulse_expect('(g) ' || r || ' 没有 ' || p, has_table_privilege(r, 'public.v_dash_system_pulse', p)::text, 'false');
        END LOOP;
    END LOOP;

    -- (h) 列
    SELECT array_agg(a.attname::text ORDER BY a.attnum) INTO cols
    FROM pg_attribute a WHERE a.attrelid = 'public.v_dash_system_pulse'::regclass AND a.attnum > 0 AND NOT a.attisdropped;
    PERFORM pg_temp.pulse_expect('(h) 列数', cardinality(cols)::text, '24');
    PERFORM pg_temp.pulse_expect('(h) 前 18 列 = v5', cols[1:18]::text, v5::text);
    SELECT array_agg(a.attname || ':' || format_type(a.atttypid, a.atttypmod) ORDER BY a.attnum) INTO cols
    FROM pg_attribute a WHERE a.attrelid = 'public.v_dash_system_pulse'::regclass AND a.attnum > 18 AND NOT a.attisdropped;
    PERFORM pg_temp.pulse_expect('(h) 后 6 列 = v7 新列', cols::text, v7::text);

    RAISE NOTICE '  ✓ 看板脉搏 v7: 血缘篇数只数 version_id; 三个心跳 36 / 72 小时含边界、没行 none; 写作台取 updated_at 和 gate_at 晚的; '
                 '飞书只认扫完的; 快照按 UTC 读 (会话 +8 也对); oid 不变、前端角色只读; 前 18 列同 v5、后 6 列对';
END $$;
ROLLBACK;
