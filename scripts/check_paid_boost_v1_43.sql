-- check_paid_boost_v1_43.sql · 投流视图读多选投流列 (每次都算) 的 SQL 侧守卫 (D-247)。
-- 先重跑 v1_22 / v1_32 既有夹具和 v1_42 的四个用例, 确认单选的老表行为不变, 再测:
--   ① 多选「开投时间」里每个日子各算一次投流; 同一天写两次算一次、取最早的时刻; 不写年的照发布日推年份;
--   ② 「开投时评论」: 带日子的按日子对, 不带日子的个数和日子一样多才按先后对, 对不上回 NULL 不写 0;
--      单个数配单行投流只在「开投时间」一个都没写时用 (写过的, 窗口外 / 认不出也算, 不配);
--      两个格子里有认不出的值 (「下周」「待填」), 按先后和单个数都不配;
--   ③ 「投流结果」只有「没投上」才不算, 还选了别的照算;
--   ④ 发布前、未来的日子不入事件, 但不打乱先后配对; 🍟 那天格子里没写开投时间的那一行开投时间是 NULL;
--   ⑤ 两个新函数逐个格子元素的解析; anon / authenticated 无权限, service_role 可用。

\set QUIET on
\set ON_ERROR_STOP 1

\i scripts/check_paid_boost_v1_42.sql

INSERT INTO truth_vault.projects (project_id, brand, product, category) VALUES ('CI_V43', 'b', 'p', '保健品');
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, publish_time, raw_extra) VALUES
  -- 1. 投了两次: 两个日子、两个数, 按先后对上
  ('CI_V43_two', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"开投时间": ["2026/10/15 14:30", "2026/10/20"], "开投时评论": ["18", "40"], "投流结果": ["跑完了"]}'),
  -- 2. 不写年 + 带日子的数 (写的先后和日子先后相反)
  ('CI_V43_dated', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"开投时间": ["10/16", "10月18日 09:00"], "开投时评论": ["10/18 52", "10/16 30"]}'),
  -- 3. 投流结果里有「没投上」也有「跑完了」: 照算
  ('CI_V43_mixed', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"开投时间": ["2026/10/16", "2026/10/19"], "投流结果": ["没投上", "跑完了"]}'),
  -- 4. 投流结果只有「没投上」(多选里一个): 不算
  ('CI_V43_notrun', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"开投时间": ["2026/10/16"], "开投时评论": ["5"], "投流结果": ["没投上"]}'),
  -- 5. 两个日子只写了一个数: 对不上, 两行都是 NULL
  ('CI_V43_short', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"开投时间": ["2026/10/16", "2026/10/19"], "开投时评论": ["25"]}'),
  -- 6. 同一天写了两次: 一行, 取早的那个时刻
  ('CI_V43_sameday', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"开投时间": ["2026/10/16 20:00", "2026/10/16 10:00"], "开投时评论": ["7"]}'),
  -- 7. 🍟 那天和开投时间不是同一天: 两行; 🍟 那一行开投时间、开投时评论都是 NULL
  ('CI_V43_marker', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"维护情况": ["10/17🍟"], "开投时间": ["2026/10/15"], "开投时评论": [12]}'),
  -- 8. 只打了 🍟、只写了一个数: 这一篇只有一行投流, 数给它
  ('CI_V43_markeronly', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"维护情况": ["10/17🍟"], "开投时评论": "9"}'),
  -- 9. 发布前、未来的日子不入事件, 但先后照数: 第 2 个日子配第 2 个数
  ('CI_V43_window', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"开投时间": ["2026/10/05", "2026/10/16", "2099/01/01"], "开投时评论": ["1", "2", "3"]}'),
  -- 10. 两个日子一个在发布前被排除, 只剩一行投流, 一个数: 这个数可能是被排除那次的, 不配 (③ 不适用)
  ('CI_V43_exclone', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"开投时间": ["2026/10/05", "2026/10/16"], "开投时评论": ["25"]}'),
  -- 11. 开投时间写了认不出的「下周」, 另有一个 🍟、一个数: 一样不配
  ('CI_V43_unread', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"维护情况": ["10/17🍟"], "开投时间": ["下周"], "开投时评论": "9"}'),
  -- 12. 开投时间里一个认不出、一个认得出, 一个数: 不按先后配
  ('CI_V43_badstart', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"开投时间": ["下周", "2026/10/16"], "开投时评论": ["25"]}'),
  -- 13. 开投时评论里有认不出的「待填」: 两个日子两个认得出的数也不按先后配 (会错位)
  ('CI_V43_badcount', 'CI_V43', 'c', '2026-10-10 04:00',
   '{"开投时间": ["2026/10/15", "2026/10/16"], "开投时评论": ["待填", "25", "30"]}');

DO $$
DECLARE
    r record;
BEGIN
    -- ①
    IF (SELECT count(*) FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V43_two') <> 2 THEN
        RAISE EXCEPTION '① CI_V43_two: 两个日子应是两行投流';
    END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V43_two' AND boost_date = date '2026-10-15'
       AND "开投时间" = timestamp '2026-10-15 14:30:00' AND "开投时评论" = 18
       AND date_sources = ARRAY['开投时间'] AND year_rules = ARRAY['explicit'];
    IF NOT FOUND THEN RAISE EXCEPTION '① CI_V43_two 10-15: 时刻或基数不对'; END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V43_two' AND boost_date = date '2026-10-20'
       AND "开投时间" = timestamp '2026-10-20 00:00:00' AND "开投时评论" = 40;
    IF NOT FOUND THEN RAISE EXCEPTION '① CI_V43_two 10-20: 第二次投流的时刻或基数不对'; END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_evidence
     WHERE note_id = 'CI_V43_two' AND boost_date = date '2026-10-20' AND "开投时评论" = 40;
    IF NOT FOUND THEN RAISE EXCEPTION '① v_paid_boost_evidence 没透传第二次投流'; END IF;

    -- ② 不写年 + 带日子的数
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V43_dated' AND boost_date = date '2026-10-16'
       AND "开投时评论" = 30 AND year_rules = ARRAY['publish_anchor'];
    IF NOT FOUND THEN RAISE EXCEPTION '② CI_V43_dated 10-16: 不写年的日子或带日子的数没对上'; END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V43_dated' AND boost_date = date '2026-10-18'
       AND "开投时间" = timestamp '2026-10-18 09:00:00' AND "开投时评论" = 52;
    IF NOT FOUND THEN RAISE EXCEPTION '② CI_V43_dated 10-18: M月D日 HH:MM 或带日子的数没对上'; END IF;

    -- ③
    IF (SELECT count(*) FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V43_mixed') <> 2 THEN
        RAISE EXCEPTION '③ CI_V43_mixed: 投流结果还选了「跑完了」, 两次都该算';
    END IF;
    IF EXISTS (SELECT 1 FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V43_notrun') THEN
        RAISE EXCEPTION '③ CI_V43_notrun: 投流结果只有「没投上」不该入事件';
    END IF;

    -- ② 对不上回 NULL
    IF (SELECT count(*) FROM truth_vault.v_paid_boost_events
         WHERE note_id = 'CI_V43_short' AND "开投时评论" IS NULL) <> 2 THEN
        RAISE EXCEPTION '② CI_V43_short: 两个日子一个数, 对不上应两行都是 NULL';
    END IF;

    -- ① 同一天
    SELECT count(*) AS n, min("开投时间") AS t INTO r
      FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V43_sameday';
    IF r.n <> 1 OR r.t <> timestamp '2026-10-16 10:00:00' THEN
        RAISE EXCEPTION '① CI_V43_sameday: 同一天写两次应一行、取早的时刻 (得到 % 行, %)', r.n, r.t;
    END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V43_sameday' AND "开投时评论" = 7;
    IF NOT FOUND THEN RAISE EXCEPTION '② CI_V43_sameday: 同一天写两次并成一行, 一个数照样按先后配上'; END IF;

    -- ④ 🍟 那天
    IF (SELECT count(*) FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V43_marker') <> 2 THEN
        RAISE EXCEPTION '④ CI_V43_marker: 🍟 和开投时间不同天应两行';
    END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V43_marker' AND boost_date = date '2026-10-15'
       AND "开投时间" = timestamp '2026-10-15 00:00:00' AND "开投时评论" = 12;
    IF NOT FOUND THEN RAISE EXCEPTION '④ CI_V43_marker 10-15: 开投时间那一行该有时刻和基数'; END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V43_marker' AND boost_date = date '2026-10-17'
       AND "开投时间" IS NULL AND "开投时评论" IS NULL;
    IF NOT FOUND THEN RAISE EXCEPTION '④ CI_V43_marker 10-17: 🍟 那一行格子里没写开投时间, 两列都该是 NULL'; END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V43_markeronly' AND boost_date = date '2026-10-17'
       AND "开投时间" IS NULL AND "开投时评论" = 9;
    IF NOT FOUND THEN RAISE EXCEPTION '④ CI_V43_markeronly: 只有一行投流、一个数, 数该给它'; END IF;

    -- ④ 窗口外的日子
    IF (SELECT count(*) FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V43_window') <> 1 THEN
        RAISE EXCEPTION '④ CI_V43_window: 发布前和未来的日子不该入事件';
    END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V43_window' AND boost_date = date '2026-10-16' AND "开投时评论" = 2;
    IF NOT FOUND THEN RAISE EXCEPTION '④ CI_V43_window: 第 2 个日子该配第 2 个数'; END IF;

    -- ② ③ 写过开投时间 (窗口外 / 认不出) 的篇, 单个数不硬配给剩下的一行
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V43_exclone' AND boost_date = date '2026-10-16'
       AND "开投时间" = timestamp '2026-10-16 00:00:00' AND "开投时评论" IS NULL;
    IF NOT FOUND OR (SELECT count(*) FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V43_exclone') <> 1 THEN
        RAISE EXCEPTION '③ CI_V43_exclone: 一个日子被排除、只剩一行, 单个数不该配给它';
    END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V43_unread' AND boost_date = date '2026-10-17'
       AND "开投时间" IS NULL AND "开投时评论" IS NULL;
    IF NOT FOUND THEN RAISE EXCEPTION '③ CI_V43_unread: 开投时间写了认不出的值, 单个数不该配给 🍟 那一行'; END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V43_badstart' AND boost_date = date '2026-10-16' AND "开投时评论" IS NULL;
    IF NOT FOUND THEN RAISE EXCEPTION '② CI_V43_badstart: 开投时间里有认不出的值, 不该按先后配'; END IF;
    IF (SELECT count(*) FROM truth_vault.v_paid_boost_events
         WHERE note_id = 'CI_V43_badcount' AND "开投时评论" IS NULL) <> 2 THEN
        RAISE EXCEPTION '② CI_V43_badcount: 开投时评论里有认不出的值, 两行都该是 NULL';
    END IF;

    -- ⑤ 函数逐个元素
    IF (truth_vault.tv_parse_boost_start_elem('"2026年12月10日14:00"'::jsonb, date '2026-12-01', date '2026-12-21')).at_cn
         IS DISTINCT FROM timestamp '2026-12-10 14:00:00'
       OR (truth_vault.tv_parse_boost_start_elem('"2026-12-10T08:05:09"'::jsonb, NULL, NULL)).at_cn
         IS DISTINCT FROM timestamp '2026-12-10 08:05:09'
       OR (truth_vault.tv_parse_boost_start_elem('1792045800000'::jsonb, NULL, NULL)).at_cn
         IS DISTINCT FROM timestamp '2026-10-15 14:30:00'
       OR (truth_vault.tv_parse_boost_start_elem('"12/10"'::jsonb, date '2026-12-01', date '2026-12-21')).at_cn
         IS DISTINCT FROM timestamp '2026-12-10 00:00:00'
       OR (truth_vault.tv_parse_boost_start_elem('"1/3"'::jsonb, date '2026-12-20', date '2027-01-05')).year_rule
         IS DISTINCT FROM 'publish_anchor_next_year' THEN
        RAISE EXCEPTION '⑤ tv_parse_boost_start_elem 认得出的写法没认对';
    END IF;
    IF (truth_vault.tv_parse_boost_start_elem('"明天下午"'::jsonb, date '2026-12-01', date '2026-12-21')).at_cn IS NOT NULL
       OR (truth_vault.tv_parse_boost_start_elem('"2026/13/01"'::jsonb, NULL, NULL)).at_cn IS NOT NULL
       OR (truth_vault.tv_parse_boost_start_elem('"2026/12/10 25:00"'::jsonb, NULL, NULL)).at_cn IS NOT NULL
       OR (truth_vault.tv_parse_boost_start_elem('"12/10"'::jsonb, NULL, NULL)).at_cn IS NOT NULL
       OR (truth_vault.tv_parse_boost_start_elem('{"a": 1}'::jsonb, NULL, NULL)).at_cn IS NOT NULL THEN
        RAISE EXCEPTION '⑤ tv_parse_boost_start_elem 认不出的写法该回 NULL';
    END IF;
    SELECT * INTO r FROM truth_vault.tv_parse_boost_count_elem('"12/10 500"'::jsonb, date '2026-12-01', date '2026-12-21');
    IF r.on_date IS DISTINCT FROM date '2026-12-10' OR r.val IS DISTINCT FROM 500 THEN
        RAISE EXCEPTION '⑤ tv_parse_boost_count_elem: 「12/10 500」该是 12-10 的 500';
    END IF;
    IF (truth_vault.tv_parse_boost_count_elem('"待填"'::jsonb, NULL, NULL)).val IS NOT NULL
       OR (truth_vault.tv_parse_boost_count_elem('-3'::jsonb, NULL, NULL)).val IS NOT NULL
       OR (truth_vault.tv_parse_boost_count_elem('"下周 500"'::jsonb, date '2026-12-01', date '2026-12-21')).val IS NOT NULL THEN
        RAISE EXCEPTION '⑤ tv_parse_boost_count_elem: 非数字、负数、日子认不出的都该回 NULL';
    END IF;

    IF has_function_privilege('anon', 'truth_vault.tv_parse_boost_start_elem(jsonb, date, date)', 'EXECUTE')
       OR has_function_privilege('authenticated', 'truth_vault.tv_parse_boost_count_elem(jsonb, date, date)', 'EXECUTE')
       OR has_table_privilege('anon', 'truth_vault.v_paid_boost_events', 'SELECT')
       OR has_table_privilege('authenticated', 'truth_vault.v_paid_boost_evidence', 'SELECT') THEN
        RAISE EXCEPTION '⑤ anon / authenticated 不应有新函数或投流视图的权限';
    END IF;
    IF NOT has_function_privilege('service_role', 'truth_vault.tv_parse_boost_start_elem(jsonb, date, date)', 'EXECUTE')
       OR NOT has_table_privilege('service_role', 'truth_vault.v_paid_boost_evidence', 'SELECT') THEN
        RAISE EXCEPTION '⑤ service_role 应能用新函数、读投流视图';
    END IF;
    RAISE NOTICE '✓ check_paid_boost_v1_43.sql: 多选投流每次都算、基数按日子 / 先后配对、没投上只认唯一选项、窗口外不入、函数与权限全部通过';
END $$;

DELETE FROM truth_vault.notes WHERE project_id = 'CI_V43';
DELETE FROM truth_vault.projects WHERE project_id = 'CI_V43';
DELETE FROM truth_vault.audit_log WHERE row_id LIKE 'CI\_V43%';
