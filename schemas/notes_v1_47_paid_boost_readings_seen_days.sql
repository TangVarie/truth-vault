-- truth_vault v1.47 · 投流前后读数改从小表读「哪天读到过」 (D-261, 2026-12-22) —— 四步里的第 3 步
-- ════════════════════════════════════════════════════════════════════
-- 做什么: 只重建一张视图 v_paid_boost_readings (v1_22 视图 4)。「这一篇哪天读到过」以前从 audit_log 里挑带 last_seen_run_id 的行,
--   现在从 note_seen_days 读; 那天的评论 / 曝光 / 阅读 / 互动 / 截图 / 档 照旧从 audit_log 的变化行读。
--   列、类型、顺序一个没变, 出来的每一行也和以前一样; 读它的 v_paid_boost_evidence 和工作台不用动。
-- 为什么小表每天只留最后一次也够: 这张视图本来就一天只取最后一次。唯一还用到「第一次盖戳的时刻」的地方是认 v1_9 之前的老写入
--   (第一次盖戳之前的写算一次读); 换成「第一天的最后一次」, 多算进来的只会是同一天的写, 而同一天已经有盖戳那次, 照旧取盖戳的。
-- 先跑 v1_45、v1_46: 小表没有、或还漏着 audit_log 里的盖戳, 本文件报错停下, 视图不动。
-- 锁: 只在换视图那一下拦住读这张视图的人 (人看 / 工作台快照), 不碰 notes 和 audit_log。自检要把 audit_log 过一遍, 几秒。
-- 重跑: 可以。⚠️ 之后别再整份重跑 v1_22 (会把这张视图换回老的; v1_48 跑过之后老的看不到只盖了戳的那些天)。真重跑了, 再跑一遍
--   v1_32、v1_42、v1_43、v1_44 和本文件。
-- 退回: 单独跑 notes_v1_22 里从 CREATE OR REPLACE VIEW truth_vault.v_paid_boost_readings 到它的 COMMENT 结束那一段 (别跑整份)。
--   v1_48 已经跑过的话先退 v1_48; 跳过没记的那几天老视图会写成「那天没有完整同步」, 小表里照样有, 再跑本文件就回来。
-- 夹具与反证: scripts/check_note_seen_days_pg.py。
-- ════════════════════════════════════════════════════════════════════
BEGIN;

DO $$
DECLARE n bigint;
BEGIN
    IF to_regclass('truth_vault.note_seen_days') IS NULL OR to_regclass('truth_vault.v_note_seen_gaps') IS NULL THEN
        RAISE EXCEPTION 'v1_47: 还没有小表, 先跑 notes_v1_45_note_seen_days.sql 和 notes_v1_46_note_seen_days_backfill.sql';
    END IF;
    SELECT count(*) INTO n FROM truth_vault.v_note_seen_gaps;
    IF n > 0 THEN
        RAISE EXCEPTION 'v1_47: 小表还漏着 % 个 帖×天, 先 (重) 跑 notes_v1_46_note_seen_days_backfill.sql', n;
    END IF;
END $$;

CREATE OR REPLACE VIEW truth_vault.v_paid_boost_readings AS
WITH ev AS MATERIALIZED (
    SELECT event_id, note_id, boost_date,
           boost_date::timestamp - interval '8 hours' AS d0_utc,
           (now() AT TIME ZONE 'Asia/Shanghai')::date AS today_cn
    FROM truth_vault.v_paid_boost_events
),
au AS MATERIALIZED (
    SELECT a.row_id AS note_id, a.audit_id, a.occurred_at, a.operation, a.changed_cols,
           (a.occurred_at + interval '8 hours')::date AS cn_day,
           ((a.operation = 'UPDATE' AND a.changed_cols ? 'last_seen_run_id')
            OR (a.operation = 'INSERT' AND a.changed_cols ->> 'last_seen_run_id' IS NOT NULL)) AS full_sync
    FROM truth_vault.audit_log a
    WHERE a.schema_name = 'truth_vault' AND a.table_name = 'notes'
      AND a.operation IN ('INSERT', 'UPDATE')
      AND a.row_id IN (SELECT note_id FROM ev)
),
seen AS MATERIALIZED (   -- v1.47: 「哪天读到过」从小表来 (一天一行, 那天最后一次)
    SELECT s.note_id, s.cn_day, s.last_seen_at
    FROM truth_vault.v_note_seen_days s
    WHERE s.note_id IN (SELECT note_id FROM ev)
),
first_au AS (
    SELECT note_id, min(cn_day) AS first_cn_day, min(stamp_at) AS first_stamp_at
    FROM (SELECT note_id, cn_day, NULL::timestamp AS stamp_at FROM au
          UNION ALL
          SELECT note_id, cn_day, last_seen_at FROM seen) z
    GROUP BY note_id
),
obs AS MATERIALIZED (
    SELECT DISTINCT ON (x.note_id, x.cn_day) x.note_id, x.cn_day, x.occurred_at AS t_obs, x.kind
    FROM (
        SELECT note_id, cn_day, last_seen_at AS occurred_at, 'full_sync'::text AS kind FROM seen
        UNION ALL
        SELECT a.note_id, a.cn_day, a.occurred_at, 'pre_v1_9_any_write'
        FROM au a JOIN first_au f ON f.note_id = a.note_id
        WHERE NOT a.full_sync
          AND a.occurred_at < LEAST(f.first_stamp_at, timestamp '2026-08-31 00:00')
    ) x
    ORDER BY x.note_id, x.cn_day, (x.kind = 'full_sync') DESC, x.occurred_at DESC
),
vals AS MATERIALIZED (
    SELECT au.note_id, au.audit_id, au.occurred_at, au.cn_day, v.item, v.old_v, v.new_v
    FROM au
    CROSS JOIN LATERAL (
        SELECT t.item,
               CASE WHEN au.operation = 'UPDATE' THEN au.changed_cols -> t.item -> 0 END AS old_v,
               CASE WHEN au.operation = 'UPDATE' THEN au.changed_cols -> t.item -> 1
                    ELSE au.changed_cols -> t.item END AS new_v
        FROM (VALUES ('comments_count'), ('impressions'), ('reads'), ('interactions'),
                     ('tier'), ('tier_source')) AS t(item)
        WHERE au.changed_cols ? t.item
        UNION ALL
        SELECT r.item, r.old_v, r.new_v
        FROM (SELECT CASE WHEN au.operation = 'UPDATE' THEN au.changed_cols -> 'raw_extra' -> 0 END AS ob,
                     CASE WHEN au.operation = 'UPDATE' THEN au.changed_cols -> 'raw_extra' -> 1
                          ELSE au.changed_cols -> 'raw_extra' END AS nb) b
        CROSS JOIN LATERAL (VALUES
            ('raw:实时数据.评论数',
             truth_vault.tv_raw_cell(b.ob, '实时数据.评论数'), truth_vault.tv_raw_cell(b.nb, '实时数据.评论数')),
            ('raw:最近检查时间',
             truth_vault.tv_raw_cell(b.ob, '最近检查时间'), truth_vault.tv_raw_cell(b.nb, '最近检查时间')),
            ('raw:相关截图.file_token',
             (SELECT jsonb_agg(DISTINCT tok ORDER BY tok)
              FROM jsonb_array_elements_text(jsonb_path_query_array(truth_vault.tv_raw_cell(b.ob, '相关截图'),
                                                                    'lax $[*].file_token')) AS tok),
             (SELECT jsonb_agg(DISTINCT tok ORDER BY tok)
              FROM jsonb_array_elements_text(jsonb_path_query_array(truth_vault.tv_raw_cell(b.nb, '相关截图'),
                                                                    'lax $[*].file_token')) AS tok))
        ) AS r(item, old_v, new_v)
        WHERE au.changed_cols ? 'raw_extra'
          AND (au.operation = 'INSERT' OR r.old_v IS DISTINCT FROM r.new_v)
    ) v
),
base_obs AS (
    SELECT DISTINCT ON (e.event_id) e.event_id, ob.t_obs, ob.cn_day, ob.kind
    FROM ev e
    JOIN obs ob ON ob.note_id = e.note_id AND ob.cn_day < e.boost_date
    ORDER BY e.event_id, ob.cn_day DESC
),
slot AS (
    SELECT e.event_id, e.note_id, e.boost_date, e.d0_utc, e.today_cn, k.k,
           CASE WHEN k.k >= 0 THEN e.boost_date + k.k END AS target_cn_day,
           coalesce(bo.t_obs, ob.t_obs) AS t_obs,
           coalesce(bo.cn_day, ob.cn_day) AS obs_cn_day,
           coalesce(bo.kind, ob.kind) AS obs_kind,
           f.first_cn_day
    FROM ev e
    CROSS JOIN (VALUES (-1), (0), (1), (3), (7)) AS k(k)
    LEFT JOIN first_au f ON f.note_id = e.note_id
    LEFT JOIN base_obs bo ON k.k = -1 AND bo.event_id = e.event_id
    LEFT JOIN obs ob ON k.k >= 0 AND ob.note_id = e.note_id AND ob.cn_day = e.boost_date + k.k
),
slot2 AS MATERIALIZED (
    SELECT s.*,
           CASE
               WHEN s.k >= 0 AND (s.target_cn_day > s.today_cn OR (s.target_cn_day = s.today_cn AND s.t_obs IS NULL))
                   THEN 'missing:not_due'
               WHEN s.t_obs IS NOT NULL THEN 'ok'
               WHEN s.k = -1 AND (s.first_cn_day IS NULL OR s.first_cn_day >= s.boost_date) THEN 'missing:before_history'
               WHEN s.k = -1 THEN 'missing:no_reading_before_boost'
               WHEN s.first_cn_day IS NULL OR s.first_cn_day > s.target_cn_day THEN 'missing:before_history'
               ELSE 'missing:no_full_sync_that_day'
           END AS slot_status
    FROM slot s
),
-- 每格每项: 读的那一刻之前最后一次改 (lv); 那之前 audit 里没改过 → 之后第一次改的旧值 (fv)
lv AS MATERIALIZED (
    SELECT DISTINCT ON (s.event_id, s.k, va.item)
           s.event_id, s.k, va.item, va.new_v, va.occurred_at, va.cn_day
    FROM slot2 s
    JOIN vals va ON va.note_id = s.note_id AND va.occurred_at <= s.t_obs
    ORDER BY s.event_id, s.k, va.item, va.occurred_at DESC, va.audit_id DESC
),
fv AS (
    SELECT DISTINCT ON (s.event_id, s.k, va.item)
           s.event_id, s.k, va.item, va.old_v
    FROM slot2 s
    JOIN vals va ON va.note_id = s.note_id AND va.occurred_at > s.t_obs
    ORDER BY s.event_id, s.k, va.item, va.occurred_at, va.audit_id
),
sv AS (
    SELECT event_id, k, item, new_v AS v, occurred_at AS changed_at, cn_day AS changed_cn_day FROM lv
    UNION ALL
    SELECT fv.event_id, fv.k, fv.item, fv.old_v, NULL::timestamp, NULL::date
    FROM fv
    WHERE NOT EXISTS (SELECT 1 FROM lv WHERE lv.event_id = fv.event_id AND lv.k = fv.k AND lv.item = fv.item)
),
piv AS (
    SELECT s.event_id, s.note_id, s.boost_date, s.d0_utc, s.k, s.target_cn_day, s.obs_cn_day, s.t_obs, s.obs_kind,
           s.slot_status,
           max(sv.v::text) FILTER (WHERE sv.item = 'comments_count')::jsonb           AS cc_typed,
           max(sv.v::text) FILTER (WHERE sv.item = 'raw:实时数据.评论数')::jsonb       AS cc_raw,
           max(sv.v::text) FILTER (WHERE sv.item = 'raw:最近检查时间')::jsonb          AS measured_raw,
           max(sv.v::text) FILTER (WHERE sv.item = 'impressions')::jsonb              AS imp_v,
           max(sv.changed_at) FILTER (WHERE sv.item = 'impressions')                  AS imp_at,
           max(sv.changed_cn_day) FILTER (WHERE sv.item = 'impressions')              AS imp_day,
           max(sv.v::text) FILTER (WHERE sv.item = 'reads')::jsonb                    AS rd_v,
           max(sv.changed_at) FILTER (WHERE sv.item = 'reads')                        AS rd_at,
           max(sv.changed_cn_day) FILTER (WHERE sv.item = 'reads')                    AS rd_day,
           max(sv.v::text) FILTER (WHERE sv.item = 'interactions')::jsonb             AS it_v,
           max(sv.changed_at) FILTER (WHERE sv.item = 'interactions')                 AS it_at,
           max(sv.changed_cn_day) FILTER (WHERE sv.item = 'interactions')             AS it_day,
           max(sv.v::text) FILTER (WHERE sv.item = 'raw:相关截图.file_token')::jsonb   AS shot_v,
           max(sv.changed_at) FILTER (WHERE sv.item = 'raw:相关截图.file_token')       AS shot_at,
           max(sv.changed_cn_day) FILTER (WHERE sv.item = 'raw:相关截图.file_token')   AS shot_day,
           max(sv.v #>> '{}') FILTER (WHERE sv.item = 'tier')                         AS tier,
           max(sv.v #>> '{}') FILTER (WHERE sv.item = 'tier_source')                  AS tier_source
    FROM slot2 s
    LEFT JOIN sv ON sv.event_id = s.event_id AND sv.k = s.k
    GROUP BY s.event_id, s.note_id, s.boost_date, s.d0_utc, s.k, s.target_cn_day, s.obs_cn_day, s.t_obs,
             s.obs_kind, s.slot_status
),
num AS (
    SELECT p.*,
           CASE WHEN p.cc_typed IS NOT NULL AND jsonb_typeof(p.cc_typed) <> 'null' THEN p.cc_typed
                WHEN p.obs_cn_day < date '2026-09-18' AND p.cc_raw IS NOT NULL AND jsonb_typeof(p.cc_raw) <> 'null'
                    THEN p.cc_raw END AS cc_v,
           CASE WHEN p.cc_typed IS NOT NULL AND jsonb_typeof(p.cc_typed) <> 'null' THEN 'comments_count'
                WHEN p.obs_cn_day < date '2026-09-18' AND p.cc_raw IS NOT NULL AND jsonb_typeof(p.cc_raw) <> 'null'
                    THEN 'raw_extra:实时数据.评论数' END AS cc_src,
           (p.k >= 0 AND (p.shot_at IS NOT NULL AND p.shot_at >= p.d0_utc)) AS shot_fresh
    FROM piv p
),
fin AS (
    SELECT n.*,
           CASE WHEN jsonb_typeof(n.cc_v) = 'number' THEN (n.cc_v #>> '{}')::numeric
                WHEN jsonb_typeof(n.cc_v) = 'string' AND n.cc_v #>> '{}' ~ '^[0-9]+(\.[0-9]+)?$' THEN (n.cc_v #>> '{}')::numeric
           END AS cc_num,
           CASE WHEN jsonb_typeof(n.imp_v) = 'number' THEN (n.imp_v #>> '{}')::numeric END AS imp_num,
           CASE WHEN jsonb_typeof(n.rd_v) = 'number' THEN (n.rd_v #>> '{}')::numeric END AS rd_num,
           CASE WHEN jsonb_typeof(n.it_v) = 'number' THEN (n.it_v #>> '{}')::numeric END AS it_num
    FROM num n
)
SELECT f.event_id, f.note_id, f.boost_date, f.k,
       CASE f.k WHEN -1 THEN 'baseline' WHEN 0 THEN 'boost_day_order_unknown' ELSE 'd+' || f.k END AS slot_label,
       f.target_cn_day, f.obs_cn_day, f.t_obs AS obs_at_utc, f.obs_kind, f.slot_status,
       -- 评论数
       CASE WHEN f.slot_status = 'ok' THEN f.cc_num END AS comments,
       CASE WHEN f.slot_status <> 'ok' THEN f.slot_status
            WHEN f.cc_v IS NULL THEN 'missing:value_null'
            WHEN f.cc_num IS NULL THEN 'missing:value_not_numeric'
            ELSE 'ok' END AS comments_status,
       CASE WHEN f.slot_status = 'ok' AND f.cc_num IS NOT NULL THEN f.cc_src END AS comments_source,
       CASE WHEN f.slot_status = 'ok' AND jsonb_typeof(f.measured_raw) = 'number'
             AND (f.measured_raw #>> '{}')::numeric BETWEEN 946684800000 AND 4102444800000
            THEN (to_timestamp(((f.measured_raw #>> '{}')::numeric / 1000.0)::double precision) AT TIME ZONE 'Asia/Shanghai')
       END AS comments_measured_at_cn,
       -- 曝光 / 阅读 / 互动 (k ≥ 0 要求投流日之后改过或换过截图)
       CASE WHEN f.slot_status = 'ok' AND f.imp_num IS NOT NULL
             AND (f.k = -1 OR f.shot_fresh OR f.imp_at >= f.d0_utc) THEN f.imp_num END AS impressions,
       CASE WHEN f.slot_status <> 'ok' THEN f.slot_status
            WHEN f.imp_num IS NULL THEN 'missing:value_null'
            WHEN f.k >= 0 AND NOT (f.shot_fresh OR coalesce(f.imp_at >= f.d0_utc, false)) THEN 'missing:no_rescreenshot'
            ELSE 'ok' END AS impressions_status,
       CASE WHEN f.slot_status = 'ok' THEN f.imp_day END AS impressions_changed_cn_day,
       CASE WHEN f.slot_status = 'ok' AND f.rd_num IS NOT NULL
             AND (f.k = -1 OR f.shot_fresh OR f.rd_at >= f.d0_utc) THEN f.rd_num END AS reads,
       CASE WHEN f.slot_status <> 'ok' THEN f.slot_status
            WHEN f.rd_num IS NULL THEN 'missing:value_null'
            WHEN f.k >= 0 AND NOT (f.shot_fresh OR coalesce(f.rd_at >= f.d0_utc, false)) THEN 'missing:no_rescreenshot'
            ELSE 'ok' END AS reads_status,
       CASE WHEN f.slot_status = 'ok' THEN f.rd_day END AS reads_changed_cn_day,
       CASE WHEN f.slot_status = 'ok' AND f.it_num IS NOT NULL
             AND (f.k = -1 OR f.shot_fresh OR f.it_at >= f.d0_utc) THEN f.it_num END AS interactions,
       CASE WHEN f.slot_status <> 'ok' THEN f.slot_status
            WHEN f.it_num IS NULL THEN 'missing:value_null'
            WHEN f.k >= 0 AND NOT (f.shot_fresh OR coalesce(f.it_at >= f.d0_utc, false)) THEN 'missing:no_rescreenshot'
            ELSE 'ok' END AS interactions_status,
       CASE WHEN f.slot_status = 'ok' THEN f.it_day END AS interactions_changed_cn_day,
       -- 截图: 这次读时的 file_token 集合里, 基线那次没有的
       CASE WHEN f.slot_status = 'ok' THEN f.shot_day END AS screenshot_changed_cn_day,
       CASE WHEN f.slot_status = 'ok' AND f.k >= 0 THEN
           (SELECT jsonb_agg(t.tok ORDER BY t.tok)
            FROM jsonb_array_elements_text(coalesce(f.shot_v, '[]'::jsonb)) AS t(tok)
            WHERE NOT coalesce(b.shot_v, '[]'::jsonb) ? t.tok)
       END AS screenshot_tokens_new,
       CASE WHEN f.slot_status = 'ok' THEN f.tier END AS tier,
       CASE WHEN f.slot_status = 'ok' THEN f.tier_source END AS tier_source
FROM fin f
LEFT JOIN fin b ON b.event_id = f.event_id AND b.k = -1 AND b.slot_status = 'ok';

COMMENT ON VIEW truth_vault.v_paid_boost_readings IS
    '投流证据链 F2 (D-133): 每个投流事件 × k (-1 基线 = 投流日之前最后一次完整同步, 0 = 投流当天、前后不明, 1/3/7 = 正好那天) 一行, '
    '哪天读到过从小表 note_seen_days 读 (v1.47), 那天的数从 audit_log 读。missing:<原因> 的值一律 NULL, 从不写 0; 曝光类 k≥0 要投流日之后改过或换过截图才给值。';

COMMIT;

-- 跑完看这一行: 该是 t
SELECT pg_get_viewdef('truth_vault.v_paid_boost_readings'::regclass) LIKE '%v_note_seen_days%' AS reads_seen_days;
