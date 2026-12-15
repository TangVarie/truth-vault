-- check_paid_boost_v1_42.sql · G-26 投流视图补列 (开投时间、开投时评论) 的 SQL 侧守卫 (D-223)。
-- 先重跑全部 v1_22 / v1_32 既有夹具确认 100% 向后兼容, 再测:
--   ① 顶层与 _undeclared 的「开投时间」(毫秒时间戳 / 字符串日期时间) 与「开投时评论」(数字 / 数字文本) 均能准确解析;
--   ② 只填了 G-26「开投时间」(未填旧版 🍟 / 维护时间) 的新单自动入事件; 同日既有 🍟 又填了开投时间合并为 1 行事件;
--   ③ 「投流结果」=「没投上」(广审未过) 或坏日期 / 空值不误入事件, 非数字评论基数回 NULL 不写 0;
--   ④ anon / authenticated 对两张视图和两个辅助函数无权限, service_role 可读。

\set QUIET on
\set ON_ERROR_STOP 1

\set want_flag increment
\set cases `cat scripts/check_paid_boost_cases.json`
\i scripts/check_paid_boost.sql

INSERT INTO truth_vault.projects (project_id, brand, product, category) VALUES ('CI_V42', 'b', 'p', '保健品');
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, publish_time, raw_extra) VALUES
  -- 1. 只填 G-26 顶层: 毫秒时间戳 2026-10-15 14:30:00 北京时间 (= UTC 2026-10-15 06:30:00 → 1792045800000) + 数字基数 18
  ('CI_V42_g26_only', 'CI_V42', 'c', '2026-10-10 04:00',
   '{"开投时间": 1792045800000, "开投时评论": 18, "投流平台": "聚光-搜索", "投流结果": "已完成"}'),
  -- 2. 未声明列落 _undeclared + 字符串时间 + 字符串数字 + 同日旧版 🍟 合并
  ('CI_V42_merged', 'CI_V42', 'c', '2026-10-10 04:00',
   '{"维护情况": ["10/16🍟"], "_undeclared": {"开投时间": "2026-10-16 20:15", "开投时评论": "27"}}'),
  -- 3. 广审没过 (投流结果 = 没投上): 不进事件
  ('CI_V42_rejected', 'CI_V42', 'c', '2026-10-10 04:00',
   '{"开投时间": "2026-10-16 11:00", "开投时评论": 5, "投流结果": "没投上"}'),
  -- 4. 坏日期与非数字基数: 不炸视图, 非数字回 NULL 不写 0
  ('CI_V42_badval', 'CI_V42', 'c', '2026-10-10 04:00',
   '{"维护情况": ["10/17🍟"], "开投时间": "明天下午", "开投时评论": "待填"}');

DO $$
BEGIN
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V42_g26_only' AND boost_date = date '2026-10-15'
       AND date_sources = ARRAY['开投时间']
       AND "开投时间" = timestamp '2026-10-15 14:30:00'
       AND "开投时评论" = 18;
    IF NOT FOUND THEN RAISE EXCEPTION '① CI_V42_g26_only: G-26 单独开投时间应入事件并解出北京时刻与基数'; END IF;

    PERFORM 1 FROM truth_vault.v_paid_boost_evidence
     WHERE note_id = 'CI_V42_g26_only'
       AND "开投时间" = timestamp '2026-10-15 14:30:00'
       AND "开投时评论" = 18;
    IF NOT FOUND THEN RAISE EXCEPTION '① v_paid_boost_evidence 未透传开投时间与开投时评论'; END IF;

    IF (SELECT count(*) FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V42_merged') <> 1 THEN
        RAISE EXCEPTION '② CI_V42_merged: 同日 🍟 与开投时间应合并为 1 行事件';
    END IF;
    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V42_merged' AND boost_date = date '2026-10-16'
       AND '🍟前日期' = ANY(date_sources) AND '开投时间' = ANY(date_sources)
       AND "开投时间" = timestamp '2026-10-16 20:15:00'
       AND "开投时评论" = 27;
    IF NOT FOUND THEN RAISE EXCEPTION '② CI_V42_merged: _undeclared 兜底或合并字段不对'; END IF;

    IF EXISTS (SELECT 1 FROM truth_vault.v_paid_boost_events WHERE note_id = 'CI_V42_rejected') THEN
        RAISE EXCEPTION '③ CI_V42_rejected: 投流结果=没投上 不应入投流事件';
    END IF;

    PERFORM 1 FROM truth_vault.v_paid_boost_events
     WHERE note_id = 'CI_V42_badval' AND boost_date = date '2026-10-17'
       AND "开投时间" IS NULL AND "开投时评论" IS NULL;
    IF NOT FOUND THEN RAISE EXCEPTION '④ CI_V42_badval: 非法日期/非数字基数应回 NULL 且不炸视图'; END IF;

    IF has_table_privilege('anon', 'truth_vault.v_paid_boost_events', 'SELECT')
       OR has_table_privilege('authenticated', 'truth_vault.v_paid_boost_events', 'SELECT')
       OR has_table_privilege('anon', 'truth_vault.v_paid_boost_evidence', 'SELECT')
       OR has_function_privilege('anon', 'truth_vault.tv_parse_boost_start_cn(jsonb)', 'EXECUTE') THEN
        RAISE EXCEPTION '④ anon / authenticated 不应有投流视图或解析函数权限';
    END IF;
    IF NOT has_table_privilege('service_role', 'truth_vault.v_paid_boost_events', 'SELECT') THEN
        RAISE EXCEPTION '④ service_role 应有 SELECT 权限';
    END IF;
    RAISE NOTICE '✓ check_paid_boost_v1_42.sql: G-26 开投时间/开投时评论解析、同日合并、没投上排除、坏值容错与权限全部通过';
END $$;

DELETE FROM truth_vault.notes WHERE project_id = 'CI_V42';
DELETE FROM truth_vault.projects WHERE project_id = 'CI_V42';
DELETE FROM truth_vault.audit_log WHERE row_id LIKE 'CI\_V42%';
