-- truth_vault v1.48 · 只盖了戳的更新不再写 audit_log (D-261, 2026-12-22) —— 四步里的第 4 步, 真正省地方的是这一步
-- ════════════════════════════════════════════════════════════════════
-- 做什么: 只换触发器函数 audit_row_change 的函数体。一次 UPDATE 盖了戳 (last_seen_run_id 换了)、而且除了
--   last_seen_at / last_seen_run_id / updated_at 这三列别的都没变 → 记进小表 note_seen_days 就结束, 不写 audit_log。
--   先记小表再跳过, 在同一次写里: 要么都成, 要么都不成, 不会出现「没记也没留痕」。
-- 别的照旧留痕, 一行不少: 任何别的列变了 (哪怕同时也盖了戳, 整行照记, 带着 last_seen_*); 新帖 INSERT; 删帖; projects 表的一切;
--   只有 updated_at 变了、没盖戳的 (不是完整同步写的, 小表里没有它, 留着; 近 30 天帖子 470 行); 把戳清成空的。
-- 省多少 (照 12-22 往前 30 天算): 少写 97,905 行 / 30 天, 约占新增行的六成; 小表一年只加约 6 万行。
--   按大小只省三成左右: 盖戳行本来就小, 大头是真有变化的行 (改前改后的 raw_extra 整格都在里面), 那些一行不动。
--   audit_log 已有的行一行不删 (删旧行是 I-10, 另问 owner)。
-- 先跑 v1_45、v1_46、v1_47: 小表漏着、或 v_paid_boost_readings 还从 audit_log 读「哪天读到过」, 本文件报错停下, 函数不动。
--   顺序反了会怎样: 视图没改就跳过, 投流前后读数从那天起全变成「那天没有完整同步」。
-- 看得见的变化: 看板视图 v_dash_system_pulse 的 audit_n / audit_last (留痕行数 / 最后一行的时刻) 涨得慢了, 页面上没有地方显示它俩。
-- 锁: 不锁表, 马上生效。避开上午的同步 (北京 10:15–12:00) 和有人手动跑同步的时候。
-- 重跑: 可以。退回: 重跑一遍 notes_v1_45_note_seen_days.sql (函数换回「照记 audit_log、也记小表」那一版), 什么都不丢。
-- 夹具与反证: scripts/check_note_seen_days_pg.py。
-- ════════════════════════════════════════════════════════════════════
BEGIN;

DO $$
DECLARE n bigint;
BEGIN
    IF to_regclass('truth_vault.v_note_seen_gaps') IS NULL THEN
        RAISE EXCEPTION 'v1_48: 还没有小表, 先跑 v1_45、v1_46、v1_47';
    END IF;
    SELECT count(*) INTO n FROM truth_vault.v_note_seen_gaps;
    IF n > 0 THEN
        RAISE EXCEPTION 'v1_48: 小表还漏着 % 个 帖×天, 先 (重) 跑 notes_v1_46_note_seen_days_backfill.sql', n;
    END IF;
    IF pg_get_viewdef('truth_vault.v_paid_boost_readings'::regclass) NOT LIKE '%v_note_seen_days%' THEN
        RAISE EXCEPTION 'v1_48: v_paid_boost_readings 还从 audit_log 读「哪天读到过」, 先跑 notes_v1_47_paid_boost_readings_seen_days.sql';
    END IF;
END $$;

-- 和 v1_45 那一版只差「盖戳」那一段末尾的 RETURN NEW。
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
        -- v1.48: 这次除了盖戳 (和自动跟着变的 updated_at) 什么都没变, 小表已经记下了, 不再往 audit_log 写一行。
        IF TG_OP = 'UPDATE' AND changed - ARRAY['last_seen_at', 'last_seen_run_id', 'updated_at'] = '{}'::jsonb THEN
            RETURN NEW;
        END IF;
    END IF;

    INSERT INTO truth_vault.audit_log
        (schema_name, table_name, row_id, operation, changed_cols, actor_user, application)
    VALUES
        (TG_TABLE_SCHEMA, TG_TABLE_NAME, pk_value, TG_OP, changed, actor, app);

    RETURN COALESCE(NEW, OLD);
END;
$$;

COMMIT;

-- 跑完看这一行: 该是 t
SELECT prosrc LIKE '%v1.48:%' AS skips_pure_stamp FROM pg_proc WHERE oid = 'truth_vault.audit_row_change'::regproc;
