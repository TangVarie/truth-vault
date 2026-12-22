-- check_paid_boost_v1_44.sql · 「开投时间」里的一段日子 (「12/10-12/12」) 算一次投流 的 SQL 侧守卫 (D-252)。
-- 先重跑 v1_43 的夹具 (里面又先跑 v1_22 / v1_32 / v1_42), 确认单个日子的老行为一个没变, 再测:
--   ① 一段日子 = 一行投流, 日子和「开投时间」都是开投那天; 两段 = 两行; 投到今天以后 (还没投完) 照算;
--   ② 开投那天在发布前 / 在未来的不入事件; 后一头比前一头早、超过 92 天的认不出, 和「下周」一样挡住按先后配;
--   ③ 「开投时评论」: 带日子段的数按开投那天对; 不带日子的照旧按先后对 (日子和日子段可以混着写);
--   ④ 「投流结果」只有「没投上」的照旧不算;
--   ⑤ 函数逐个写法的正例 / 反例 (和 linkcheck tests/test_boosts.py 的日子段一套规则); anon / authenticated 无权限。
-- 反证: 把 v1_43 重跑一遍 (函数换回只认单个日子) 再跑本文件 → ① CI_V44_span 先红。

\set QUIET on
\set ON_ERROR_STOP 1

\i scripts/check_paid_boost_v1_43.sql

INSERT INTO truth_vault.projects (project_id, brand, product, category) VALUES ('CI_V44', 'b', 'p', '保健品');
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, publish_time, raw_extra) VALUES
  -- 1. 只写了一段日子
  ('CI_V44_span', 'CI_V44', 'c', '2026-10-10 04:00',
   '{"开投时间": ["10/15-10/17"], "投流结果": ["跑完了"]}'),
  -- 2. 两段日子、两个数, 按先后对上
  ('CI_V44_two', 'CI_V44', 'c', '2026-10-10 04:00',
   '{"开投时间": ["10/15-10/17", "2026/10/20～2026/10/22"], "开投时评论": ["18", "40"]}'),
  -- 3. 一个日子 + 一段日子混着写; 数带着日子段, 写的先后和日子先后相反
  ('CI_V44_dated', 'CI_V44', 'c', '2026-10-10 04:00',
   '{"开投时间": ["10/12", "10月16日至18日"], "开投时评论": ["10/16 - 10/18 52", "10/12 30"]}'),
  -- 4. 投流结果只有「没投上」: 不算
  ('CI_V44_notrun', 'CI_V44', 'c', '2026-10-10 04:00',
   '{"开投时间": ["10/15-10/17"], "投流结果": "没投上"}'),
  -- 5. 开投那天在发布前: 不入事件 (哪怕投到发布以后)
  ('CI_V44_before', 'CI_V44', 'c', '2026-10-10 04:00',
   '{"开投时间": ["2026/10/08-2026/10/12"]}'),
  -- 6. 后一头比前一头早: 认不出, 另一个日子照算, 但占着位置, 数不按先后配
  ('CI_V44_reversed', 'CI_V44', 'c', '2026-10-10 04:00',
   '{"开投时间": ["10/17-10/15", "10/20"], "开投时评论": ["25"]}'),
  -- 7. 🍟 和开投那天同一天: 并成一行
  ('CI_V44_marker', 'CI_V44', 'c', '2026-10-10 04:00',
   '{"维护情况": ["10/15🍟"], "开投时间": ["10/15-10/17"], "开投时评论": ["12"]}'),
  -- 8. 同一天写了一个日子又写了一段 (起头同一天): 一次
  ('CI_V44_sameday', 'CI_V44', 'c', '2026-10-10 04:00',
   '{"开投时间": ["10/15-10/17", "10/15"]}');
-- 9 / 10: 日子跟着今天走 —— 昨天开投、投到后天 (还没投完) 照算; 明天才开投的不入事件
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, publish_time, raw_extra)
SELECT v.note_id, 'CI_V44', 'c', now() - interval '20 days',
       jsonb_build_object('开投时间', jsonb_build_array(to_char(t.d + v.a, 'YYYY/MM/DD') || '-' || to_char(t.d + v.b, 'YYYY/MM/DD')))
FROM (SELECT (now() AT TIME ZONE 'Asia/Shanghai')::date AS d) AS t,
     (VALUES ('CI_V44_running', -1, 2), ('CI_V44_future', 1, 3)) AS v(note_id, a, b);

DO $$
DECLARE
    r record;
    today date := (now() AT TIME ZONE 'Asia/Shanghai')::date;
BEGIN
    -- ①
    SELECT count(*) AS n, min(boost_date) AS d, min("开投时间") AS t INTO r
      FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V44_span';
    IF r.n <> 1 OR r.d <> date '2026-10-15' OR r.t <> timestamp '2026-10-15 00:00:00' THEN
        RAISE EXCEPTION '① CI_V44_span: 一段日子应一行、日子是开投那天 (得到 % 行, %, %)', r.n, r.d, r.t;
    END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_evidence WHERE note_id = 'CI_V44_span' AND boost_date = date '2026-10-15';
    IF NOT FOUND THEN RAISE EXCEPTION '① v_paid_boost_evidence 没透传日子段那一次'; END IF;
    IF (SELECT array_agg((boost_date, "开投时评论")::text ORDER BY boost_date)
          FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V44_two')
         IS DISTINCT FROM ARRAY['(2026-10-15,18)', '(2026-10-20,40)'] THEN
        RAISE EXCEPTION '① ③ CI_V44_two: 两段日子应两行, 数按先后对上';
    END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V44_running' AND boost_date = today - 1;
    IF NOT FOUND THEN RAISE EXCEPTION '① CI_V44_running: 昨天开投、还没投完的该算'; END IF;
    IF (SELECT count(*) FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V44_marker') <> 1
       OR (SELECT "开投时评论" FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V44_marker') IS DISTINCT FROM 12 THEN
        RAISE EXCEPTION '① CI_V44_marker: 🍟 和开投那天同一天应并成一行, 数照旧配上';
    END IF;
    IF (SELECT count(*) FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V44_sameday') <> 1 THEN
        RAISE EXCEPTION '① CI_V44_sameday: 开投那天一样的只算一次';
    END IF;

    -- ② ④
    IF EXISTS (SELECT 1 FROM truth_vault.v_paid_boost_events
                WHERE note_id IN ('CI_V44_before', 'CI_V44_future', 'CI_V44_notrun')) THEN
        RAISE EXCEPTION '② ④ 开投那天在发布前 / 在未来, 或者只有「没投上」的不该入事件';
    END IF;
    IF (SELECT array_agg((boost_date, "开投时评论")::text) FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V44_reversed')
         IS DISTINCT FROM ARRAY['(2026-10-20,)'] THEN
        RAISE EXCEPTION '② CI_V44_reversed: 倒着写的一段认不出, 只剩 10-20 一行, 数不按先后配';
    END IF;

    -- ③ 带日子段的数
    IF (SELECT array_agg((boost_date, "开投时评论")::text ORDER BY boost_date)
          FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V44_dated')
         IS DISTINCT FROM ARRAY['(2026-10-12,30)', '(2026-10-16,52)'] THEN
        RAISE EXCEPTION '③ CI_V44_dated: 带日子段的数该按开投那天对上';
    END IF;

    -- ⑤ 正例: 发布 12-01, 今天 12-21
    FOR r IN SELECT * FROM (VALUES
        ('12/10-12/12',             timestamp '2026-12-10 00:00', 'publish_anchor'),
        ('12/10 - 12/12',           timestamp '2026-12-10 00:00', 'publish_anchor'),
        ('12/10～12/12',            timestamp '2026-12-10 00:00', 'publish_anchor'),
        ('12/10~12/12',             timestamp '2026-12-10 00:00', 'publish_anchor'),
        ('12/10–12/12',             timestamp '2026-12-10 00:00', 'publish_anchor'),
        ('12/10—12/12',             timestamp '2026-12-10 00:00', 'publish_anchor'),
        ('12/10－12/12',            timestamp '2026-12-10 00:00', 'publish_anchor'),
        ('12/10至12/12',            timestamp '2026-12-10 00:00', 'publish_anchor'),
        ('12/10到12/12',            timestamp '2026-12-10 00:00', 'publish_anchor'),
        ('12/10-12',                timestamp '2026-12-10 00:00', 'publish_anchor'),
        ('12月10日至12日',          timestamp '2026-12-10 00:00', 'publish_anchor'),
        ('12/10-12/10',             timestamp '2026-12-10 00:00', 'publish_anchor'),
        ('12/20-1/2',               timestamp '2026-12-20 00:00', 'publish_anchor'),     -- 跨年、还没投完
        ('12/10-3/11',              timestamp '2026-12-10 00:00', 'publish_anchor'),     -- 含两头正好 92 天
        ('2026/12/10-2026/12/12',   timestamp '2026-12-10 00:00', 'explicit'),
        ('2026-12-10-2026-12-12',   timestamp '2026-12-10 00:00', 'explicit'),           -- 日子自己带「-」
        ('2026-12-10-12',           timestamp '2026-12-10 00:00', 'explicit'),
        ('2026/12/10 14:00-2026/12/12 18:00', timestamp '2026-12-10 14:00', 'explicit'), -- 钟点取前一头的
        ('12/10-12/12 18:00',       timestamp '2026-12-10 00:00', 'publish_anchor'),     -- 后一头的钟点不算开投时刻
        ('2026-12-10',              timestamp '2026-12-10 00:00', 'explicit')            -- 单个日子照旧
      ) AS t(s, want, rule) LOOP
        IF (SELECT (p.at_cn, p.year_rule)::text
              FROM truth_vault.tv_parse_boost_start_elem(to_jsonb(r.s), date '2026-12-01', date '2026-12-21') AS p)
             IS DISTINCT FROM (r.want, r.rule)::text THEN
            RAISE EXCEPTION '⑤ 「%」该读成 % (%)', r.s, r.want, r.rule;
        END IF;
    END LOOP;
    -- ⑤ 反例: 倒着写 / 超过 92 天 / 没有这一天 / 少一头 / 三个日子 / 连着两个连接号 / 只有月和日用「-」
    FOR r IN SELECT * FROM unnest(ARRAY['12/12-12/10', '12/12-10', '12/10-3/12', '12/10-2027/12/12', '12/10-2/30', '2/30-3/2',
                                        '12/10-0', '12/10-32', '12/10-', '-12/12', '12/10-下周', '下周-12/12',
                                        '12/1-12/3-12/5', '12/10--12/12', '12-10-12-12', '2026-12']) AS t(s) LOOP
        IF (truth_vault.tv_parse_boost_start_elem(to_jsonb(r.s), date '2026-12-01', date '2026-12-21')).at_cn IS NOT NULL THEN
            RAISE EXCEPTION '⑤ 「%」该认不出', r.s;
        END IF;
    END LOOP;
    -- ⑤ 不写年又没有发布日: 认不出 (和单个日子一样)
    IF (truth_vault.tv_parse_boost_start_elem('"12/10-12/12"'::jsonb, NULL, NULL)).at_cn IS NOT NULL
       OR (truth_vault.tv_parse_boost_start_elem('"2026/12/10-12/12"'::jsonb, NULL, NULL)).at_cn IS DISTINCT FROM timestamp '2026-12-10' THEN
        RAISE EXCEPTION '⑤ 没有发布日时: 不写年的一段认不出, 前一头写了年的照认';
    END IF;
    SELECT * INTO r FROM truth_vault.tv_parse_boost_count_elem('"12/10-12/12 30"'::jsonb, date '2026-12-01', date '2026-12-21');
    IF r.on_date IS DISTINCT FROM date '2026-12-10' OR r.val IS DISTINCT FROM 30 THEN
        RAISE EXCEPTION '⑤ tv_parse_boost_count_elem: 「12/10-12/12 30」该是 12-10 的 30';
    END IF;
    IF (truth_vault.tv_parse_boost_count_elem('"12/10-12/12"'::jsonb, date '2026-12-01', date '2026-12-21')).val IS NOT NULL
       OR (truth_vault.tv_parse_boost_count_elem('"12/10 - 12"'::jsonb, date '2026-12-01', date '2026-12-21')).val IS NOT NULL THEN
        RAISE EXCEPTION '⑤ tv_parse_boost_count_elem: 只写了一段日子、没写数的该回 NULL';
    END IF;

    IF has_function_privilege('anon', 'truth_vault.tv_parse_boost_day_text(text, date, date)', 'EXECUTE')
       OR has_function_privilege('authenticated', 'truth_vault.tv_parse_boost_day_text(text, date, date)', 'EXECUTE')
       OR has_function_privilege('anon', 'truth_vault.tv_parse_boost_start_elem(jsonb, date, date)', 'EXECUTE')
       OR has_function_privilege('authenticated', 'truth_vault.tv_parse_boost_start_elem(jsonb, date, date)', 'EXECUTE') THEN
        RAISE EXCEPTION '⑤ anon / authenticated 不应能用这两个函数';
    END IF;
    IF NOT has_function_privilege('service_role', 'truth_vault.tv_parse_boost_day_text(text, date, date)', 'EXECUTE')
       OR NOT has_function_privilege('service_role', 'truth_vault.tv_parse_boost_start_elem(jsonb, date, date)', 'EXECUTE') THEN
        RAISE EXCEPTION '⑤ service_role 应能用这两个函数';
    END IF;
    RAISE NOTICE '✓ check_paid_boost_v1_44.sql: 一段日子算一次、日子 = 开投那天, 带日子段的数对得上, 倒写 / 超长 / 未来的不入, 权限全部通过';
END $$;

DELETE FROM truth_vault.notes WHERE project_id = 'CI_V44';
DELETE FROM truth_vault.projects WHERE project_id = 'CI_V44';
DELETE FROM truth_vault.audit_log WHERE row_id LIKE 'CI\_V44%';
