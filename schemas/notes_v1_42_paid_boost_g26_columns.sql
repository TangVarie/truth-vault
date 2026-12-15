-- truth_vault v1.42 · 投流证据链 G-26 补列: 把「开投时间」「开投时评论」接入投流视图 (G-26, D-201 第 6 条, D-223, 2026-12-15)
-- ════════════════════════════════════════════════════════════════════
-- 改什么:
--   1. 新增 2 个 IMMUTABLE 辅助解析函数 (不改任何表, 异常输入一律回 NULL、绝不炸视图):
--        · truth_vault.tv_parse_boost_start_cn(cell jsonb) → timestamp (北京时间无时区: 认毫秒/秒时间戳、YYYY-M-D [HH:MM[:SS]]、M/D 等)
--        · truth_vault.tv_parse_nonneg_numeric(cell jsonb) → numeric   (认 JSON 数字或纯非负数字文本, 空/非数字一律回 NULL, 从不写 0)
--   2. CREATE OR REPLACE VIEW truth_vault.v_paid_boost_events:
--        · 原有 20 列的顺序、名字、类型和 v1_32 一字不差 (ops_effect_metric_flag 维持 'increment');
--        · 末尾追加 4 列: 开投时间 (timestamp, 北京时间)、开投时评论 (numeric)、boost_start_raw (jsonb)、comments_at_boost_start_raw (jsonb);
--        · 同时把填了有效「开投时间」(且「投流结果」不是「没投上」、日期在 [发布北京日, 北京今天] 内) 但没打旧版 🍟 / 维护时间 标记的新单
--          也纳入事件 (date_sources 记 '开投时间', marker_cols 记 '开投时间'); 同日既有旧标记又填了开投时间则自动合并为同一事件行。
--   3. CREATE OR REPLACE VIEW truth_vault.v_paid_boost_evidence:
--        · 原有 42 列的顺序、名字、类型一字不差; 末尾追加 开投时间、开投时评论 两列透传自 v_paid_boost_events。
-- 隐私与 G5 边界:
--   · 只读取「开投时间」「开投时评论」「投流结果」(顶层优先, 缺键回退 _undeclared); G-26 的金额两列只留在 notes.raw_extra, 永不进任何视图或 SQL。
--   · 显式收紧权限: 函数与两张视图对 PUBLIC / anon / authenticated 无权限, 仅授权 service_role。
-- 幂等与顺序: 在 notes_v1_22 / notes_v1_32 之后执行; 整份可任意重复执行, 结果逐字一致。
-- ════════════════════════════════════════════════════════════════════

CREATE OR REPLACE FUNCTION truth_vault.tv_parse_boost_start_cn(cell jsonb) RETURNS timestamp
    LANGUAGE plpgsql IMMUTABLE
    SET search_path = ''
AS $$
DECLARE
    s text;
    n numeric;
    m text[];
    d date;
    hh int := 0;
    mi int := 0;
    ss int := 0;
BEGIN
    IF cell IS NULL OR jsonb_typeof(cell) = 'null' THEN
        RETURN NULL;
    END IF;
    IF jsonb_typeof(cell) = 'number' THEN
        n := (cell #>> '{}')::numeric;
        IF n >= 946684800000 AND n < 4102444800000 THEN
            RETURN date_trunc('second', to_timestamp((n / 1000.0)::double precision) AT TIME ZONE 'Asia/Shanghai');
        ELSIF n >= 946684800 AND n < 4102444800 THEN
            RETURN date_trunc('second', to_timestamp(n::double precision) AT TIME ZONE 'Asia/Shanghai');
        END IF;
        RETURN NULL;
    END IF;
    SELECT e.txt INTO s FROM truth_vault.tv_cell_elements(cell) AS e ORDER BY e.ord LIMIT 1;
    IF s IS NULL OR s = '' THEN
        RETURN NULL;
    END IF;
    IF s ~ '^[0-9]{10,13}$' THEN
        n := s::numeric;
        IF n >= 946684800000 AND n < 4102444800000 THEN
            RETURN date_trunc('second', to_timestamp((n / 1000.0)::double precision) AT TIME ZONE 'Asia/Shanghai');
        ELSIF n >= 946684800 AND n < 4102444800 THEN
            RETURN date_trunc('second', to_timestamp(n::double precision) AT TIME ZONE 'Asia/Shanghai');
        END IF;
        RETURN NULL;
    END IF;
    m := regexp_match(s, '^([0-9]{4})[/.-]([0-9]{1,2})[/.-]([0-9]{1,2})(?:[ T]+([0-9]{1,2}):([0-9]{1,2})(?::([0-9]{1,2}))?)?$');
    IF m IS NULL THEN
        RETURN NULL;
    END IF;
    d := truth_vault.tv_safe_date(m[1]::int, m[2]::int, m[3]::int);
    IF d IS NULL THEN
        RETURN NULL;
    END IF;
    IF m[4] IS NOT NULL THEN
        hh := m[4]::int;
        mi := m[5]::int;
        ss := coalesce(m[6]::int, 0);
        IF hh > 23 OR mi > 59 OR ss > 59 THEN
            RETURN NULL;
        END IF;
    END IF;
    RETURN d::timestamp + make_interval(hours => hh, mins => mi, secs => ss);
END;
$$;

CREATE OR REPLACE FUNCTION truth_vault.tv_parse_nonneg_numeric(cell jsonb) RETURNS numeric
    LANGUAGE plpgsql IMMUTABLE
    SET search_path = ''
AS $$
DECLARE
    s text;
    n numeric;
BEGIN
    IF cell IS NULL OR jsonb_typeof(cell) = 'null' THEN
        RETURN NULL;
    END IF;
    IF jsonb_typeof(cell) = 'number' THEN
        n := (cell #>> '{}')::numeric;
        RETURN CASE WHEN n >= 0 THEN n END;
    END IF;
    SELECT e.txt INTO s FROM truth_vault.tv_cell_elements(cell) AS e ORDER BY e.ord LIMIT 1;
    IF s IS NOT NULL AND s ~ '^[0-9]+(\.[0-9]+)?$' THEN
        RETURN s::numeric;
    END IF;
    RETURN NULL;
END;
$$;

REVOKE ALL ON FUNCTION truth_vault.tv_parse_boost_start_cn(jsonb) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION truth_vault.tv_parse_nonneg_numeric(jsonb) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION truth_vault.tv_parse_boost_start_cn(jsonb) TO service_role;
GRANT EXECUTE ON FUNCTION truth_vault.tv_parse_nonneg_numeric(jsonb) TO service_role;


CREATE OR REPLACE VIEW truth_vault.v_paid_boost_events AS
WITH el AS MATERIALIZED (
    SELECT * FROM truth_vault.v_paid_marker_elements
    WHERE outcome = 'event' OR (class = 'ops_date' AND outcome = 'excluded')
),
g26 AS MATERIALIZED (
    SELECT n.note_id, n.project_id,
           (n.publish_time + interval '8 hours')::date AS publish_cn_date,
           (now() AT TIME ZONE 'Asia/Shanghai')::date AS today_cn,
           truth_vault.tv_raw_cell(n.raw_extra, '开投时间') AS start_cell,
           truth_vault.tv_parse_boost_start_cn(truth_vault.tv_raw_cell(n.raw_extra, '开投时间')) AS start_at_cn,
           truth_vault.tv_raw_cell(n.raw_extra, '开投时评论') AS start_comments_cell,
           truth_vault.tv_parse_nonneg_numeric(truth_vault.tv_raw_cell(n.raw_extra, '开投时评论')) AS start_comments,
           coalesce((SELECT e.txt FROM truth_vault.tv_cell_elements(truth_vault.tv_raw_cell(n.raw_extra, '投流结果')) AS e ORDER BY e.ord LIMIT 1), '') AS boost_result_txt
    FROM truth_vault.notes n
    WHERE n.raw_extra ?| ARRAY['开投时间', '开投时评论']
       OR n.raw_extra -> '_undeclared' ?| ARRAY['开投时间', '开投时评论']
),
ev_src AS (
    SELECT note_id, project_id, parsed_date AS boost_date,
           CASE WHEN class = 'paid_dated' THEN '🍟前日期' ELSE '维护时间' END AS date_source,
           year_rule,
           source_col AS marker_col,
           ord,
           raw_elem AS marker_elem,
           paired_effect,
           paired_effect_txt,
           first_seen_cn_day
    FROM el
    WHERE outcome = 'event'
    UNION ALL
    SELECT g.note_id, g.project_id, g.start_at_cn::date AS boost_date,
           '开投时间'::text AS date_source,
           'explicit'::text AS year_rule,
           '开投时间'::text AS marker_col,
           1 AS ord,
           coalesce((SELECT e.txt FROM truth_vault.tv_cell_elements(g.start_cell) AS e ORDER BY e.ord LIMIT 1), g.start_cell #>> '{}') AS marker_elem,
           NULL::jsonb AS paired_effect,
           NULL::text AS paired_effect_txt,
           NULL::date AS first_seen_cn_day
    FROM g26 g
    WHERE g.start_at_cn IS NOT NULL
      AND g.boost_result_txt <> '没投上'
      AND (g.publish_cn_date IS NULL OR g.start_at_cn::date >= g.publish_cn_date)
      AND g.start_at_cn::date <= g.today_cn
),
ev AS (
    SELECT note_id, project_id, boost_date,
           array_agg(DISTINCT date_source) AS date_sources,
           array_agg(DISTINCT year_rule) AS year_rules,
           array_agg(DISTINCT marker_col) AS marker_cols,
           array_agg(marker_elem ORDER BY marker_col, ord) AS marker_raw,
           jsonb_agg(paired_effect ORDER BY ord) FILTER (WHERE paired_effect IS NOT NULL) AS ops_effect_raw,
           array_agg(paired_effect_txt ORDER BY ord) FILTER (WHERE paired_effect_txt IS NOT NULL) AS ops_effect_txt,
           min(first_seen_cn_day) AS first_seen_cn_day
    FROM ev_src
    GROUP BY note_id, project_id, boost_date
),
unpaired AS (
    SELECT DISTINCT note_id, parsed_date
    FROM el
    WHERE class = 'ops_date' AND outcome = 'excluded' AND parsed_date IS NOT NULL
),
x AS (
    SELECT ev.*, n.impressions, n.data_quality_flags,
           (n.publish_time + interval '8 hours')::date AS publish_cn_date,
           truth_vault.tv_raw_cell(n.raw_extra, '起量时间') AS takeoff_cell,
           (now() AT TIME ZONE 'Asia/Shanghai')::date AS today_cn,
           CASE WHEN cardinality(ev.ops_effect_txt) = 1 THEN ev.ops_effect_txt[1]::numeric END AS ops_effect_value,
           g.start_cell, g.start_at_cn, g.start_comments_cell, g.start_comments
    FROM ev
    JOIN truth_vault.notes n ON n.note_id = ev.note_id
    LEFT JOIN g26 g ON g.note_id = ev.note_id
)
SELECT x.note_id || '@' || to_char(x.boost_date, 'YYYY-MM-DD') AS event_id,
       x.note_id, x.project_id, x.boost_date,
       x.date_sources, x.year_rules, x.marker_cols, x.marker_raw,
       x.publish_cn_date,
       x.boost_date - x.publish_cn_date AS days_after_publish,
       x.first_seen_cn_day,
       tk.d AS takeoff_cn_date,
       CASE WHEN x.takeoff_cell IS NULL THEN 'missing'
            WHEN tk.problem IS NOT NULL THEN 'invalid:' || tk.problem
            WHEN tk.d < x.boost_date THEN 'before'
            WHEN tk.d <= x.boost_date + 7 THEN 'in_window'
            ELSE 'after' END AS takeoff_vs_window,
       CASE x.data_quality_flags -> 'paid_promoted'
            WHEN 'true'::jsonb THEN 'yes' WHEN 'false'::jsonb THEN 'no' ELSE 'unknown' END AS paid_promoted_state,
       CASE WHEN jsonb_typeof(x.data_quality_flags -> 'comment_maintained_seeded') = 'number'
            THEN (x.data_quality_flags ->> 'comment_maintained_seeded')::numeric END AS comment_maintained_seeded,
       EXISTS (SELECT 1 FROM unpaired u WHERE u.note_id = x.note_id AND u.parsed_date = x.boost_date) AS ops_date_agrees,
       x.note_id IN (SELECT v.note_id FROM truth_vault.v_notes_vanished v) AS vanished,
       x.ops_effect_raw,
       x.ops_effect_value,
       CASE WHEN x.ops_effect_raw IS NULL THEN NULL ELSE 'increment' END AS ops_effect_metric_flag,
       CASE WHEN x.ops_effect_value IS NULL THEN NULL
            WHEN x.impressions IS NULL THEN 'impressions_missing'
            WHEN x.ops_effect_value > x.impressions THEN 'exceeds'
            ELSE 'ok' END AS ops_effect_vs_current_impressions,
       x.start_at_cn AS "开投时间",
       x.start_comments AS "开投时评论",
       x.start_cell AS boost_start_raw,
       x.start_comments_cell AS comments_at_boost_start_raw
FROM x
LEFT JOIN LATERAL truth_vault.tv_parse_ops_date(x.takeoff_cell, x.publish_cn_date, x.today_cn) AS tk ON x.takeoff_cell IS NOT NULL;

COMMENT ON VIEW truth_vault.v_paid_boost_events IS
    '投流证据链 F1 (D-133, v1_32 口径 increment, v1_42 补入 G-26 开投时间与开投时评论): 一篇一个投流日一行, event_id = note_id@日期。'
    '日期来源 🍟前日期 / 维护时间 (配数字效果) / 开投时间 (排除投流结果=没投上); 金额两列不进视图。';


CREATE OR REPLACE VIEW truth_vault.v_paid_boost_evidence AS
WITH r AS (
    SELECT * FROM truth_vault.v_paid_boost_readings
),
p AS (
    SELECT event_id,
           max(obs_cn_day) FILTER (WHERE k = -1)                AS base_cn_day,
           max(obs_kind) FILTER (WHERE k = -1)                   AS base_obs_kind,
           max(comments) FILTER (WHERE k = -1)                   AS comments_base,
           max(comments_status) FILTER (WHERE k = -1)            AS comments_base_status,
           max(comments_source) FILTER (WHERE k = -1)            AS comments_base_source,
           max(comments) FILTER (WHERE k = 0)                    AS comments_d0,
           max(comments_status) FILTER (WHERE k = 0)             AS comments_d0_status,
           max(comments) FILTER (WHERE k = 1)                    AS comments_d1,
           max(comments_status) FILTER (WHERE k = 1)             AS comments_d1_status,
           max(comments) FILTER (WHERE k = 3)                    AS comments_d3,
           max(comments_status) FILTER (WHERE k = 3)             AS comments_d3_status,
           max(comments) FILTER (WHERE k = 7)                    AS comments_d7,
           max(comments_status) FILTER (WHERE k = 7)             AS comments_d7_status,
           max(impressions) FILTER (WHERE k = -1)                AS impressions_base,
           max(impressions_status) FILTER (WHERE k = -1)         AS impressions_base_status,
           max(impressions_changed_cn_day) FILTER (WHERE k = -1) AS impressions_base_changed_cn_day,
           max(impressions) FILTER (WHERE k = 7)                 AS impressions_d7,
           max(impressions_status) FILTER (WHERE k = 7)          AS impressions_d7_status,
           max(reads) FILTER (WHERE k = -1)                      AS reads_base,
           max(reads_status) FILTER (WHERE k = -1)               AS reads_base_status,
           max(reads) FILTER (WHERE k = 7)                       AS reads_d7,
           max(reads_status) FILTER (WHERE k = 7)                AS reads_d7_status,
           max(interactions) FILTER (WHERE k = -1)               AS interactions_base,
           max(interactions_status) FILTER (WHERE k = -1)        AS interactions_base_status,
           max(interactions) FILTER (WHERE k = 7)                AS interactions_d7,
           max(interactions_status) FILTER (WHERE k = 7)         AS interactions_d7_status,
           max(screenshot_tokens_new::text) FILTER (WHERE k = 7)::jsonb AS screenshot_tokens_new_d7,
           max(tier) FILTER (WHERE k = -1)                       AS tier_base,
           max(tier) FILTER (WHERE k = 0)                        AS tier_d0,
           max(tier) FILTER (WHERE k = 7)                        AS tier_d7
    FROM r
    GROUP BY event_id
)
SELECT e.event_id, e.note_id, e.project_id, e.boost_date, e.date_sources, e.marker_cols, e.marker_raw,
       e.publish_cn_date, e.days_after_publish, e.paid_promoted_state, e.vanished,
       e.takeoff_cn_date, e.takeoff_vs_window,
       e.comment_maintained_seeded,
       p.base_cn_day, p.base_obs_kind,
       p.comments_base, p.comments_base_status, p.comments_base_source,
       p.comments_d0, p.comments_d0_status,
       p.comments_d1, p.comments_d1_status,
       p.comments_d3, p.comments_d3_status,
       p.comments_d7, p.comments_d7_status,
       CASE WHEN p.comments_base_status = 'ok' AND p.comments_d1_status = 'ok' THEN p.comments_d1 - p.comments_base END AS comments_delta_d1,
       CASE WHEN p.comments_base_status <> 'ok' THEN 'base:' || p.comments_base_status
            WHEN p.comments_d1_status <> 'ok' THEN 'd1:' || p.comments_d1_status ELSE 'ok' END AS comments_delta_d1_status,
       CASE WHEN p.comments_base_status = 'ok' AND p.comments_d3_status = 'ok' THEN p.comments_d3 - p.comments_base END AS comments_delta_d3,
       CASE WHEN p.comments_base_status <> 'ok' THEN 'base:' || p.comments_base_status
            WHEN p.comments_d3_status <> 'ok' THEN 'd3:' || p.comments_d3_status ELSE 'ok' END AS comments_delta_d3_status,
       CASE WHEN p.comments_base_status = 'ok' AND p.comments_d7_status = 'ok' THEN p.comments_d7 - p.comments_base END AS comments_delta_d7,
       CASE WHEN p.comments_base_status <> 'ok' THEN 'base:' || p.comments_base_status
            WHEN p.comments_d7_status <> 'ok' THEN 'd7:' || p.comments_d7_status ELSE 'ok' END AS comments_delta_d7_status,
       p.impressions_base, p.impressions_base_status, p.impressions_base_changed_cn_day,
       p.impressions_d7, p.impressions_d7_status,
       p.reads_base, p.reads_base_status, p.reads_d7, p.reads_d7_status,
       p.interactions_base, p.interactions_base_status, p.interactions_d7, p.interactions_d7_status,
       p.screenshot_tokens_new_d7,
       p.tier_base, p.tier_d0, p.tier_d7,
       coalesce(p.tier_d0, p.tier_base) AS tier_on_boost_day,
       CASE WHEN p.tier_d0 IS NOT NULL THEN 'k=0' WHEN p.tier_base IS NOT NULL THEN 'k=-1 (投流当天没读到)' END AS tier_on_boost_day_src,
       e.ops_effect_raw, e.ops_effect_value, e.ops_effect_metric_flag, e.ops_effect_vs_current_impressions,
       e."开投时间",
       e."开投时评论"
FROM truth_vault.v_paid_boost_events e
LEFT JOIN p ON p.event_id = e.event_id;

COMMENT ON VIEW truth_vault.v_paid_boost_evidence IS
    '投流证据链 (D-133, v1_42 补入开投时间与开投时评论): 一个投流事件一行。评论数 基线 / 当天 / D+1 / D+3 / D+7 各带状态, 增量只在两头都 ok 时算; '
    '曝光类给基线和 D+7; tier 给基线 / 当天 / D+7。ops_* 与开投时基数并排展示, 不改历史增量口径。';

REVOKE ALL ON truth_vault.v_paid_boost_events FROM PUBLIC, anon, authenticated;
REVOKE ALL ON truth_vault.v_paid_boost_evidence FROM PUBLIC, anon, authenticated;
GRANT SELECT ON truth_vault.v_paid_boost_events TO service_role;
GRANT SELECT ON truth_vault.v_paid_boost_evidence TO service_role;
