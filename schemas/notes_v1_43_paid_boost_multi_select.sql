-- truth_vault v1.43 · 投流视图读多选的投流列: 一篇投了几次就算几次 (D-247, 2026-12-21)
-- ════════════════════════════════════════════════════════════════════
-- 为什么:
--   linkcheck 2026-12-21 起新建的表里, 投流那八列都是多选 (运营: 一篇会投不止一次, 每投一次每列加一个值)。
--   v1_42 每个格子只读第一个值: 「开投时间」只认第一个日子、只认 YYYY-M-D, 「开投时评论」只取第一个数,
--   「投流结果」只看第一个选项——一篇投了几次只算一次。owner 12-21: 「改成每次都算」。
-- 改什么 (只换两张视图的取法, 不改任何表, 不动 v1_42 的两个函数):
--   1. 新增 2 个 IMMUTABLE 辅助函数 (坏输入一律回 NULL, 绝不炸视图):
--        · truth_vault.tv_parse_boost_start_elem(elem, anchor, today) → (at_cn timestamp, year_rule text)
--          一个格子元素 → 北京时间时刻。认毫秒 / 秒时间戳、YYYY-M-D / YYYY/M/D / YYYY.M.D / YYYY年M月D日
--          (后面可跟 HH:MM[:SS]), 以及不写年的 M/D、M月D日 (年份照 tv_parse_ops_date 的发布日锚定规则推)。
--        · truth_vault.tv_parse_boost_count_elem(elem, anchor, today) → (on_date date, val numeric)
--          一个格子元素 → 非负数; 写成「12/10 35」「2026/12/10 35」这种带日子的, 记下是哪天的。
--   2. CREATE OR REPLACE VIEW truth_vault.v_paid_boost_events: 列的顺序、名字、类型和 v1_42 一字不差, 取法改成:
--        · 「开投时间」格子里每个读得出的日子各算一次投流 (同一天写了几次算一次、取最早的时刻),
--          照旧要在 [发布北京日, 北京今天] 内; 和 🍟 / 维护时间同一天的照旧并成一行。
--        · 「投流结果」里**只有**「没投上」才不算 (还选了别的, 说明至少投上过一次)。单选的老表行为不变。
--        · 每行的「开投时间」= 这一天在「开投时间」格子里的时刻 (这一天格子里没写就是 NULL;
--          v1_42 是整篇同一个值, 贴到这一篇的每一行上)。
--        · 每行的「开投时评论」按这个顺序找, 找不到就 NULL、从不写 0:
--            ① 带日子的数, 日子对上这一行; ② 不带日子的数和「开投时间」里的日子个数一样多,
--            按各自在格子里的先后一一对上; ③ 只有一个不带日子的数、这一篇也只有一行投流,
--            并且「开投时间」一个都没写 (只打了 🍟); 写过开投时间的 (日子在窗口外或认不出也算),
--            这个数可能属于那一次, 不配。
--            ② ③ 都要两个格子里没有认不出的值 (「下周」「待填」这种占着位置, 后面的会错位); 有就留 NULL。
--        · boost_start_raw / comments_at_boost_start_raw 照旧是整个格子原样。
--   3. v_paid_boost_evidence 定义照 v1_42 原样重建 (透传上面两列), 列不变。
-- 隐私与 G5 边界: 只读「开投时间」「开投时评论」「投流结果」(顶层优先, 缺键回退 _undeclared);
--   G-26 的金额两列不进任何视图或 SQL。函数与视图对 PUBLIC / anon / authenticated 无权限, 仅授权 service_role。
-- 幂等与顺序: 在 notes_v1_22 / v1_32 / v1_42 之后执行, 取代 v1_42 那两张视图的定义 (之后别再单独重跑 v1_42,
--   否则视图回到只读第一个值; 真重跑了, 再跑一遍本文件即可)。整份可任意重复执行, 结果逐字一致。
-- ════════════════════════════════════════════════════════════════════

CREATE OR REPLACE FUNCTION truth_vault.tv_parse_boost_start_elem(elem jsonb, anchor date, today date,
                                                                 OUT at_cn timestamp, OUT year_rule text)
    LANGUAGE plpgsql IMMUTABLE
    SET search_path = ''
AS $$
DECLARE
    s text;
    dp text;
    n numeric;
    m text[];
    d date;
    hh int := 0;
    mi int := 0;
    ss int := 0;
    od record;
BEGIN
    IF elem IS NULL OR jsonb_typeof(elem) NOT IN ('number', 'string') THEN
        RETURN;
    END IF;
    IF jsonb_typeof(elem) = 'number' THEN
        n := (elem #>> '{}')::numeric;
    ELSE
        s := btrim(elem #>> '{}', E' \t\r\n');
        IF s ~ '^[0-9]{10,13}$' THEN
            n := s::numeric;
        END IF;
    END IF;
    IF n IS NOT NULL THEN
        IF n >= 946684800000 AND n < 4102444800000 THEN
            at_cn := date_trunc('second', to_timestamp((n / 1000.0)::double precision) AT TIME ZONE 'Asia/Shanghai');
        ELSIF n >= 946684800 AND n < 4102444800 THEN
            at_cn := date_trunc('second', to_timestamp(n::double precision) AT TIME ZONE 'Asia/Shanghai');
        END IF;
        IF at_cn IS NOT NULL THEN
            year_rule := 'explicit';
        END IF;
        RETURN;
    END IF;
    IF s IS NULL OR s = '' THEN
        RETURN;
    END IF;
    -- 后面带钟点的先拆开: 日子和钟点之间要有空格 / T, 或者紧跟在「日」后面
    dp := s;
    m := regexp_match(s, '^(.+?)(?:[ T]+|日)([0-9]{1,2})[:：]([0-9]{1,2})(?:[:：]([0-9]{1,2}))?$');
    IF m IS NOT NULL THEN
        dp := btrim(m[1]);
        hh := m[2]::int;
        mi := m[3]::int;
        ss := coalesce(m[4]::int, 0);
        IF hh > 23 OR mi > 59 OR ss > 59 THEN
            RETURN;
        END IF;
    END IF;
    m := regexp_match(dp, '^([0-9]{4})(?:[/.-]|年)([0-9]{1,2})(?:[/.-]|月)([0-9]{1,2})日?$');
    IF m IS NOT NULL THEN
        d := truth_vault.tv_safe_date(m[1]::int, m[2]::int, m[3]::int);
        IF d IS NULL THEN
            RETURN;
        END IF;
        at_cn := d::timestamp + make_interval(hours => hh, mins => mi, secs => ss);
        year_rule := 'explicit';
        RETURN;
    END IF;
    m := regexp_match(dp, '^([0-9]{1,2})(?:/|月)([0-9]{1,2})日?$');
    IF m IS NULL THEN
        RETURN;
    END IF;
    SELECT * INTO od FROM truth_vault.tv_parse_ops_date(to_jsonb(m[1] || '/' || m[2]), anchor, today);
    IF od.d IS NULL THEN
        RETURN;
    END IF;
    at_cn := od.d::timestamp + make_interval(hours => hh, mins => mi, secs => ss);
    year_rule := od.year_rule;
END;
$$;

CREATE OR REPLACE FUNCTION truth_vault.tv_parse_boost_count_elem(elem jsonb, anchor date, today date,
                                                                 OUT on_date date, OUT val numeric)
    LANGUAGE plpgsql IMMUTABLE
    SET search_path = ''
AS $$
DECLARE
    s text;
    n numeric;
    m text[];
    st record;
BEGIN
    IF elem IS NULL OR jsonb_typeof(elem) NOT IN ('number', 'string') THEN
        RETURN;
    END IF;
    IF jsonb_typeof(elem) = 'number' THEN
        n := (elem #>> '{}')::numeric;
        IF n >= 0 THEN
            val := n;
        END IF;
        RETURN;
    END IF;
    s := btrim(elem #>> '{}', E' \t\r\n');
    IF s ~ '^[0-9]+(\.[0-9]+)?$' THEN
        val := s::numeric;
        RETURN;
    END IF;
    m := regexp_match(s, '^(.+?)\s+([0-9]+(?:\.[0-9]+)?)$');
    IF m IS NULL THEN
        RETURN;
    END IF;
    SELECT * INTO st FROM truth_vault.tv_parse_boost_start_elem(to_jsonb(btrim(m[1])), anchor, today);
    IF st.at_cn IS NULL THEN
        RETURN;    -- 带了日子却认不出是哪天: 不猜, 当没写
    END IF;
    on_date := st.at_cn::date;
    val := m[2]::numeric;
END;
$$;

REVOKE ALL ON FUNCTION truth_vault.tv_parse_boost_start_elem(jsonb, date, date) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION truth_vault.tv_parse_boost_count_elem(jsonb, date, date) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION truth_vault.tv_parse_boost_start_elem(jsonb, date, date) TO service_role;
GRANT EXECUTE ON FUNCTION truth_vault.tv_parse_boost_count_elem(jsonb, date, date) TO service_role;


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
           truth_vault.tv_raw_cell(n.raw_extra, '开投时评论') AS start_comments_cell,
           (SELECT count(*) FROM truth_vault.tv_cell_elements(truth_vault.tv_raw_cell(n.raw_extra, '开投时间')) AS e
             WHERE btrim(coalesce(e.txt, '')) <> '') AS n_start_elems,
           coalesce((SELECT bool_and(e.txt = '没投上')
                     FROM truth_vault.tv_cell_elements(truth_vault.tv_raw_cell(n.raw_extra, '投流结果')) AS e),
                    false) AS only_not_run
    FROM truth_vault.notes n
    WHERE n.raw_extra ?| ARRAY['开投时间', '开投时评论']
       OR n.raw_extra -> '_undeclared' ?| ARRAY['开投时间', '开投时评论']
),
g26_start AS MATERIALIZED (
    -- 「开投时间」格子里每个读得出的日子一行; 同一天写了几次取最早的时刻, 先后按它在格子里第一次出现的位置
    SELECT s.note_id, s.start_date,
           min(s.at_cn) AS start_at_cn,
           min(s.ord) AS first_ord,
           (array_agg(s.txt ORDER BY s.ord))[1] AS first_txt,
           (array_agg(s.year_rule ORDER BY s.ord))[1] AS year_rule
    FROM (SELECT g.note_id, e.ord, e.txt, p.at_cn, p.at_cn::date AS start_date, p.year_rule
          FROM g26 g
          CROSS JOIN LATERAL truth_vault.tv_cell_elements(g.start_cell) AS e
          CROSS JOIN LATERAL truth_vault.tv_parse_boost_start_elem(e.elem, g.publish_cn_date, g.today_cn) AS p
          WHERE p.at_cn IS NOT NULL) s
    GROUP BY s.note_id, s.start_date
),
g26_start_k AS (
    SELECT st.*,
           row_number() OVER (PARTITION BY st.note_id ORDER BY st.first_ord) AS k,
           count(*) OVER (PARTITION BY st.note_id) AS n_starts
    FROM g26_start st
),
g26_count AS MATERIALIZED (
    -- 「开投时评论」格子里每个读得出的数一行; 写了日子的记下是哪天
    SELECT g.note_id, e.ord, p.on_date, p.val
    FROM g26 g
    CROSS JOIN LATERAL truth_vault.tv_cell_elements(g.start_comments_cell) AS e
    CROSS JOIN LATERAL truth_vault.tv_parse_boost_count_elem(e.elem, g.publish_cn_date, g.today_cn) AS p
    WHERE p.val IS NOT NULL
),
g26_bad AS (
    -- 两个格子里认不出的值各几个 (「下周」「待填」这种): 有一个, 不带日子的数就没法按先后对、也不能当唯一的数配
    -- (认不出的那个占着一个位置, 后面的全错位; Codex 12-21 P2)。窗口外的日子认得出, 不算在这里, 照旧占位
    SELECT g.note_id,
           (SELECT count(*)
              FROM truth_vault.tv_cell_elements(g.start_cell) AS e
              CROSS JOIN LATERAL truth_vault.tv_parse_boost_start_elem(e.elem, g.publish_cn_date, g.today_cn) AS p
             WHERE p.at_cn IS NULL) AS n_start_bad,
           (SELECT count(*)
              FROM truth_vault.tv_cell_elements(g.start_comments_cell) AS e
              CROSS JOIN LATERAL truth_vault.tv_parse_boost_count_elem(e.elem, g.publish_cn_date, g.today_cn) AS p
             WHERE p.val IS NULL) AS n_count_bad
    FROM g26 g
),
g26_count_plain AS (
    SELECT c.note_id, c.val,
           row_number() OVER (PARTITION BY c.note_id ORDER BY c.ord) AS k,
           count(*) OVER (PARTITION BY c.note_id) AS n_plain
    FROM g26_count c
    WHERE c.on_date IS NULL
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
    SELECT g.note_id, g.project_id, st.start_date AS boost_date,
           '开投时间'::text AS date_source,
           st.year_rule,
           '开投时间'::text AS marker_col,
           st.first_ord AS ord,
           st.first_txt AS marker_elem,
           NULL::jsonb AS paired_effect,
           NULL::text AS paired_effect_txt,
           NULL::date AS first_seen_cn_day
    FROM g26 g
    JOIN g26_start st ON st.note_id = g.note_id
    WHERE NOT g.only_not_run
      AND (g.publish_cn_date IS NULL OR st.start_date >= g.publish_cn_date)
      AND st.start_date <= g.today_cn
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
x0 AS (
    SELECT ev.*, n.impressions, n.data_quality_flags,
           (n.publish_time + interval '8 hours')::date AS publish_cn_date,
           truth_vault.tv_raw_cell(n.raw_extra, '起量时间') AS takeoff_cell,
           (now() AT TIME ZONE 'Asia/Shanghai')::date AS today_cn,
           CASE WHEN cardinality(ev.ops_effect_txt) = 1 THEN ev.ops_effect_txt[1]::numeric END AS ops_effect_value,
           g.start_cell, g.start_comments_cell,
           st.start_at_cn, st.k AS start_k, st.n_starts, g.n_start_elems,
           coalesce(b.n_start_bad, 0) + coalesce(b.n_count_bad, 0) AS n_bad,
           count(*) OVER (PARTITION BY ev.note_id) AS n_events
    FROM ev
    JOIN truth_vault.notes n ON n.note_id = ev.note_id
    LEFT JOIN g26 g ON g.note_id = ev.note_id
    LEFT JOIN g26_start_k st ON st.note_id = ev.note_id AND st.start_date = ev.boost_date
    LEFT JOIN g26_bad b ON b.note_id = ev.note_id
),
x AS (
    SELECT x0.*,
           coalesce(
               (SELECT c.val FROM g26_count c
                 WHERE c.note_id = x0.note_id AND c.on_date = x0.boost_date
                 ORDER BY c.ord LIMIT 1),
               (SELECT cp.val FROM g26_count_plain cp
                 WHERE cp.note_id = x0.note_id AND cp.k = x0.start_k AND cp.n_plain = x0.n_starts
                   AND x0.n_bad = 0),
               -- ③ 只给「开投时间」一个都没写 (只有 🍟) 的篇: 写过开投时间、哪怕日子落在窗口外或认不出,
               --    这个数也可能是那一次的, 不能硬配给剩下的这一行 (Codex 12-21 P2)
               (SELECT cp.val FROM g26_count_plain cp
                 WHERE cp.note_id = x0.note_id AND cp.n_plain = 1 AND x0.n_events = 1
                   AND coalesce(x0.n_start_elems, 0) = 0 AND x0.n_bad = 0)
           ) AS start_comments
    FROM x0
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
    '投流证据链 F1 (D-133, v1_32 口径 increment, v1_42 补入 G-26 开投时间与开投时评论, v1_43 读多选每次都算): '
    '一篇一个投流日一行, event_id = note_id@日期。日期来源 🍟前日期 / 维护时间 (配数字效果) / 开投时间 (格子里每个日子各算一次, '
    '投流结果只有没投上才排除); 开投时间、开投时评论按这一天对上, 对不上是 NULL; 金额两列不进视图。';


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
    '投流证据链 (D-133, v1_42 补入开投时间与开投时评论, v1_43 多选每次都算): 一个投流事件一行。评论数 基线 / 当天 / D+1 / D+3 / D+7 各带状态, '
    '增量只在两头都 ok 时算; 曝光类给基线和 D+7; tier 给基线 / 当天 / D+7。ops_* 与开投时基数并排展示, 不改历史增量口径。';

REVOKE ALL ON truth_vault.v_paid_boost_events FROM PUBLIC, anon, authenticated;
REVOKE ALL ON truth_vault.v_paid_boost_evidence FROM PUBLIC, anon, authenticated;
GRANT SELECT ON truth_vault.v_paid_boost_events TO service_role;
GRANT SELECT ON truth_vault.v_paid_boost_evidence TO service_role;
