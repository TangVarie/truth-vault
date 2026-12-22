-- truth_vault v1.45 · 「每天读到过哪些帖」的小表 (D-261, tv-pipeline-5, 2026-12-22) —— 四步里的第 1 步
-- ════════════════════════════════════════════════════════════════════
-- 为什么:
--   改动留痕表 audit_log 涨得快 (12-22 生产 624,193 行、552 MB, 一年再加约 190 万行)。里面最多的一种行是「盖戳」:
--   完整同步每晚给读到的每一篇写 last_seen_at / last_seen_run_id, 别的列一个没变, 也记一整行 (近 30 天 97,905 行, 占六成)。
--   这些行不能直接停: 投流前后读数 (v_paid_boost_readings) 就靠它们知道「这一篇哪天读到过」。
--   note_sync_presence (v1_25) 顶不了: 它每篇只留最后一次。所以先把「哪天读到过」单独记一份小的, 再停。
-- 四步, 一步一份文件, 按编号跑, 前一步没跑好后一步自己会停下:
--   ① v1_45 (本文件)  建小表; 触发器每次盖戳都往小表记一笔。audit_log 照旧一行不少。
--   ② v1_46           把 audit_log 里已有的盖戳历史补进小表。
--   ③ v1_47           v_paid_boost_readings 改从小表读「哪天读到过」, 别的一个字不动。
--   ④ v1_48           触发器不再为「只盖了戳」的更新写 audit_log (小表照记)。
--   停在哪一步都行: ①②③ 之后线上看到的和以前一样, 只是 audit_log 还没变慢。
-- 小表长什么样: 一篇一个月一行, 31 个格子, 第 d 格 = d 号 (北京时间) 最后一次读到它的时刻, 没读到就是空。
--   不用「一篇一天一行」: 那样一年要加约 176 万行, 比省下来的 (约 119 万行) 还多, 等于换个地方涨。
--   这样现有的 467,646 个「哪篇哪天」只要 21,223 行。平时读用视图 v_note_seen_days (一篇一天一行, 带项目)。
--   没有外键: 帖子删了, 「哪天读到过」这段历史照留, 和 audit_log 一样。
-- 只记真盖了戳的: UPDATE 换了 last_seen_run_id, 或 INSERT 带着它; 把戳清成空的不算读到 (生产里从来没有过)。
-- 锁: 不锁 notes, 也不锁 audit_log。CREATE OR REPLACE FUNCTION 马上换好, 不用停同步; 还是避开上午的同步 (北京 10:15–12:00) 和有人手动跑同步的时候。
-- 重跑: 整份可以重跑, 不动已记的数。注意重跑本文件会让第 ④ 步失效 (audit_log 又开始记盖戳行) —— 这正是第 ④ 步的退回办法。
-- 退回本文件 (② 之后的都没跑、或已经退回时才能退): 先把函数换回去, 再删表 —— 反过来的话函数找不到表, 同步写帖会全部失败:
--   a. 单独跑 notes_v1_2.sql 里 CREATE OR REPLACE FUNCTION truth_vault.audit_row_change() 那一段 (到它的 $$; 为止);
--   b. DROP VIEW truth_vault.v_note_seen_gaps, truth_vault.v_note_seen_days; DROP TABLE truth_vault.note_seen_days;
-- ⚠️ 跑过本文件之后别再整份重跑 notes_v1_2.sql: 它会把函数换回老的, 小表就停在那天。误跑了: 再跑一遍 v1_45、v1_46, 再跑 v1_48。
-- 夹具与反证: scripts/check_note_seen_days_pg.py; 生产核对: verify_supabase_state.sql #118。
-- ════════════════════════════════════════════════════════════════════
BEGIN;

CREATE TABLE IF NOT EXISTS truth_vault.note_seen_days (
    note_id  TEXT NOT NULL,
    cn_month DATE NOT NULL,          -- 北京时间那个月的 1 号
    seen_at  TIMESTAMP[] NOT NULL,   -- 31 格; 第 d 格 = d 号最后一次读到的时刻 (UTC、不带时区, 和 audit_log.occurred_at 一样)
    PRIMARY KEY (note_id, cn_month),
    CONSTRAINT note_seen_days_month_check CHECK (extract(day FROM cn_month) = 1),
    CONSTRAINT note_seen_days_cells_check CHECK (array_ndims(seen_at) = 1 AND array_lower(seen_at, 1) = 1 AND cardinality(seen_at) = 31)
) WITH (fillfactor = 70);            -- 每晚改同一行的下一格, 留点空让它原地改

COMMENT ON TABLE truth_vault.note_seen_days IS
    '每天读到过哪些帖 (v1.45): 一篇一个月一行, seen_at 第 d 格 = d 号 (北京时间) 最后一次完整同步读到它的时刻 (UTC), 空 = 那天没读到。'
    '由 audit_row_change 触发器写, 历史由 v1_46 从 audit_log 补。平时读视图 v_note_seen_days。'
    'v1_48 跑过之后, 只盖戳的那些天只有这里有记录, 不能清。';

CREATE OR REPLACE VIEW truth_vault.v_note_seen_days AS
SELECT n.project_id,
       s.cn_month + (u.d - 1)::int AS cn_day,
       s.note_id,
       u.at AS last_seen_at
FROM truth_vault.note_seen_days s
CROSS JOIN LATERAL unnest(s.seen_at) WITH ORDINALITY AS u(at, d)
LEFT JOIN truth_vault.notes n ON n.note_id = s.note_id
WHERE u.at IS NOT NULL;

COMMENT ON VIEW truth_vault.v_note_seen_days IS
    '哪个项目、哪天 (北京时间)、读到过哪一篇, 一篇一天一行 (v1.45)。last_seen_at = 那天最后一次读到的时刻 (UTC)。'
    'project_id 空 = 这篇后来从 TV 删了 (note_id 开头就是项目代号)。';

-- 对账用: audit_log 里有盖戳、小表里却没有 (或记得更早) 的 帖 × 天。补历史 (v1_46)、③④ 开跑前的自检、verify #118 都读它, 认法只写这一处。
-- 只能查出「audit_log 有、小表没有」; v1_48 之后只盖戳的那些天 audit_log 里本来就没有, 靠触发器先记小表、再跳过来保证。
CREATE OR REPLACE VIEW truth_vault.v_note_seen_gaps AS
SELECT h.note_id, h.cn_day, h.last_at
FROM (SELECT a.row_id AS note_id, (a.occurred_at + interval '8 hours')::date AS cn_day, max(a.occurred_at) AS last_at
      FROM truth_vault.audit_log a
      WHERE a.schema_name = 'truth_vault' AND a.table_name = 'notes' AND a.row_id IS NOT NULL
        AND ((a.operation = 'UPDATE' AND a.changed_cols -> 'last_seen_run_id' ->> 1 IS NOT NULL)
             OR (a.operation = 'INSERT' AND a.changed_cols ->> 'last_seen_run_id' IS NOT NULL))
      GROUP BY 1, 2) h
LEFT JOIN truth_vault.v_note_seen_days s ON s.note_id = h.note_id AND s.cn_day = h.cn_day
WHERE s.last_seen_at IS NULL OR s.last_seen_at < h.last_at;

COMMENT ON VIEW truth_vault.v_note_seen_gaps IS
    '小表 note_seen_days 漏了哪些 帖 × 天 (v1.45): audit_log 里有盖戳、小表里没有或记得更早。正常 0 行; 有就重跑 v1_46。会把 audit_log 过一遍 (几秒)。';

ALTER TABLE truth_vault.note_seen_days ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON truth_vault.note_seen_days, truth_vault.v_note_seen_days, truth_vault.v_note_seen_gaps FROM PUBLIC;
DO $$ DECLARE role_name TEXT;
BEGIN
    FOREACH role_name IN ARRAY ARRAY['anon','authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
            EXECUTE format('REVOKE ALL ON truth_vault.note_seen_days, truth_vault.v_note_seen_days, truth_vault.v_note_seen_gaps FROM %I', role_name);
        END IF;
    END LOOP;
    -- 触发器用写帖的那个角色的权限跑, 所以 service_role 要能插、能改 (和它写 audit_log 一样)。
    -- 生产的默认授权还会给它 DELETE, 收掉: v1_48 之后这张表是「只盖戳的那些天」唯一的一份, 不让程序删得动。
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
        REVOKE ALL ON truth_vault.note_seen_days, truth_vault.v_note_seen_days, truth_vault.v_note_seen_gaps FROM service_role;
        GRANT SELECT, INSERT, UPDATE ON truth_vault.note_seen_days TO service_role;
        GRANT SELECT ON truth_vault.v_note_seen_days, truth_vault.v_note_seen_gaps TO service_role;
    END IF;
END $$;

-- 和 notes_v1_2.sql 里那一版只差中间「盖戳」那一段。
CREATE OR REPLACE FUNCTION truth_vault.audit_row_change() RETURNS TRIGGER
    LANGUAGE plpgsql
    SET search_path = ''
AS $$
DECLARE
    pk_value TEXT;
    changed JSONB;
    actor TEXT;
    app TEXT;
    v_now TIMESTAMP;     -- 这次写入的时刻 (UTC); 和 audit_log.occurred_at 是同一个 now()
    v_day INT;           -- 北京时间几号
    v_cells TIMESTAMP[];
BEGIN
    actor := COALESCE(current_setting('request.jwt.claim.role', true),
                      session_user::TEXT,
                      'unknown');
    app := COALESCE(current_setting('application_name', true), '');

    IF TG_TABLE_NAME = 'notes' THEN
        IF TG_OP = 'DELETE' THEN pk_value := OLD.note_id;
        ELSE pk_value := NEW.note_id;
        END IF;
    ELSIF TG_TABLE_NAME = 'projects' THEN
        IF TG_OP = 'DELETE' THEN pk_value := OLD.project_id;
        ELSE pk_value := NEW.project_id;
        END IF;
    ELSE
        pk_value := NULL;   -- unrecognized table; just log without row_id
    END IF;

    -- changed_cols: full row on INSERT/DELETE; diff on UPDATE
    IF TG_OP = 'INSERT' THEN
        changed := to_jsonb(NEW);
    ELSIF TG_OP = 'DELETE' THEN
        changed := to_jsonb(OLD);
    ELSE  -- UPDATE
        SELECT jsonb_object_agg(key, jsonb_build_array(old_val, new_val))
        INTO changed
        FROM (
            SELECT key, old_val, new_val
            FROM jsonb_each(to_jsonb(OLD)) AS o(key, old_val)
            JOIN jsonb_each(to_jsonb(NEW)) AS n(key, new_val) USING (key)
            WHERE old_val IS DISTINCT FROM new_val
        ) diff;
        -- No changes? Skip the log row to keep noise down.
        IF changed IS NULL THEN
            RETURN NEW;
        END IF;
    END IF;

    -- 盖戳 (完整同步读到了这一篇): 往小表记一笔「今天读到过」。同一天读到几次只留最后一次。
    IF TG_TABLE_NAME = 'notes'
       AND ((TG_OP = 'INSERT' AND changed ->> 'last_seen_run_id' IS NOT NULL)
            OR (TG_OP = 'UPDATE' AND changed -> 'last_seen_run_id' ->> 1 IS NOT NULL)) THEN
        v_now := now() AT TIME ZONE 'UTC';
        v_day := extract(day FROM v_now + interval '8 hours')::int;
        v_cells := array_fill(NULL::timestamp, ARRAY[31]);
        v_cells[v_day] := v_now;
        INSERT INTO truth_vault.note_seen_days AS s (note_id, cn_month, seen_at)
        VALUES (pk_value, date_trunc('month', v_now + interval '8 hours')::date, v_cells)
        ON CONFLICT (note_id, cn_month) DO UPDATE
            SET seen_at[v_day] = greatest(s.seen_at[v_day], v_now);
    END IF;

    INSERT INTO truth_vault.audit_log
        (schema_name, table_name, row_id, operation, changed_cols, actor_user, application)
    VALUES
        (TG_TABLE_SCHEMA, TG_TABLE_NAME, pk_value, TG_OP, changed, actor, app);

    RETURN COALESCE(NEW, OLD);
END;
$$;

COMMIT;

-- 跑完看这一行: 三个都该是 t
SELECT to_regclass('truth_vault.note_seen_days') IS NOT NULL AS table_ready,
       to_regclass('truth_vault.v_note_seen_days') IS NOT NULL AS view_ready,
       (SELECT prosrc LIKE '%note_seen_days%' FROM pg_proc WHERE oid = 'truth_vault.audit_row_change'::regproc) AS trigger_writes_it;
