-- check_blue_word_hits.sql —— D-169 ⑤ (notes_v1_37) v_blue_word_hits / v_blue_word_hits_weekly 的边界夹具。
-- CI sql job 在 v1_37 套两遍之后跑一次。全在一个事务里, 最后 ROLLBACK。断言失败 → RAISE EXCEPTION → psql (ON_ERROR_STOP) 非零退出。
-- 全是合成数据: 蓝词 kwA…kwG、昵称 cinick、摘录 ciexcerpt, 没有一条真数据。
--
-- 项目 CI_BWHA (北京日 = publish_time + 8h; 2026-11-15 是星期日, 那一周从 11-09 开始):
--   n1 爆, hit_blue_keywords {kwA}: kwA 第 1 行 11-05【爆贴】、第 2 行 11-03【评估中】→ 最早 11-03、出现 2 次、那时 评估中 (没爆、最后爆了);
--      kwB 11-04【观察中】→ in_hit_now false
--   n2 趴, 发布 11-01 16:00 UTC (北京 11-02): kwC 11-02 09:00 → 第 0 天; 摘录里还有 ← → 词还是 kwC;
--      kwD 11-15 23:30 (星期日)【大爆】→ 那周是 11-09、找到时已爆;
--      复扫行带 ' ← ' → 不出行; 不是复扫、也没有 ' ← ' 的行 → 不出行
--   n3 一行乱码、一行 02-30 (不是真日期) → 都不出行, 视图照样跑; 同一个 kwE 还有一行真的 → 出现 1 次;
--      还有一行【】里只有空格 (更早, 11-01) 和一行 ← 前面没有词 → 都不出行, kwE 仍是 11-06、观察中
--   n4 只有 _undeclared → 收; n5 顶层 "" → 退到 _undeclared; n6 两边都有 → 只用顶层
--   n7 发布 11-20 16:00 UTC, 11-10 就找到 → −11 天, found_before_publish, 周表照算
--   n8 synthetic → 不在
--   n9 大爆 (发布 11-05 16:00 UTC, 北京 11-06): kwB、kwA 同一分钟 11-08 10:00 (星期日) 找到 (同一轮扫到, 生产里多词的篇大多这样)
--      → 两个都是 is_note_first; kwC 11-11【爆贴】(复扫找到) → 找到时已爆、最后是大爆 → 算 found_while_hit, 不算 found_before_hit
-- 项目 CI_BWHB: m1 的两个词在两周里找到 (行尾带 \r、行首带空格) → notes_first_hit 只在第一周算 1, notes_with_new_word 两周各 1;
--   n10 发布 10-22 15:30 UTC (北京 10-22, 早于格子最早的 10-23) → note_pub_before_col
-- 反证 (改坏之后必须红):
--   取第一行 / 按行号取最早 → n1 kwA 变 11-05;  去掉 + 8 小时 → n2 kwC 变第 1 天;  把戳当 UTC 再 +8h / AT TIME ZONE → kwD 那周变 11-16;
--   懒惰正则代替 split_part → kwC 吞进昵称;  去掉「不是复扫」→ 多出 复扫：… 一行;  去掉 ' ← ' 要求 → 多出没有箭头那一行;
--   直接 ::timestamp / to_timestamp → 02-30 那行让整个视图报错;  去掉 COALESCE / NULLIF → n4 / n5 没了或 n6 用错一边;
--   in_hit_now 反了 / 去掉 → n1 红;  加 WHERE 天数 >= 0 → n7 没了;  tier_then 用最后一行或今天的档 → n1 kwA 变 爆贴 / hit_then;
--   notes_first_hit 按词算 → CI_BWHB 第二周变 1;  加一列原文 / 昵称 / 摘录 → 隐私那条红;
--   final_hit 不认 大爆 → n9 红;  周表 found_before_hit 去掉 NOT hit_then → A@11-09 多 1 (n9 kwC);
--   is_note_first 每篇只留一个词 (row_number) → n9 的 kwA / kwB 有一个变 false;  note_pub_before_col 的日子改了 → n10 红;
--   去掉「档不空」/「词不空」→ n3 的 kwE 变 11-01 空档, 或多出一个空词;
--   删掉文件里 REVOKE … FROM anon, authenticated → 在 Supabase 的默认授权下 (ALTER DEFAULT PRIVILEGES, 同 check_verify_rows_pg.py)
--   重建视图之后 anon 能读, 最后一段红 (check_l2_outcomes.sql 没模拟默认授权, 删 REVOKE 它不红; 这里补上);
--   删掉 REVOKE … FROM PUBLIC → 模拟里多给了 PUBLIC 一份, anon 经 PUBLIC 能读, 红;
--   删掉 GRANT … TO service_role → 模拟里收掉了 CI 库原有的 service_role 默认授权, service_role 读不到, 红。
BEGIN;
INSERT INTO truth_vault.projects (project_id, brand, product, category) VALUES
  ('CI_BWHA', 'b', 'p', '其他'), ('CI_BWHB', 'b', 'p', '其他') ON CONFLICT DO NOTHING;
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, tier, publish_time, platform, hit_blue_keywords, raw_extra, data_quality_flags) VALUES
  ('CI_BWHA_n1', 'CI_BWHA', 'c', '爆', '2026-11-01 16:00', 'xiaohongshu', '{kwA}',
   jsonb_build_object('蓝词来源', E'2026-11-05 10:00 【爆贴】kwA ← cinick: ciexcerpt\n2026-11-03 09:00 【评估中】kwA ← cinick: ciexcerpt\n2026-11-04 12:00 【观察中】kwB ← cinick: ciexcerpt'), NULL),
  ('CI_BWHA_n2', 'CI_BWHA', 'c', '趴', '2026-11-01 16:00', 'xiaohongshu', '{kwC,kwD}',
   jsonb_build_object('蓝词来源', E'2026-11-02 09:00 【观察中】kwC ← cinick: a ← b\n2026-11-15 23:30 【大爆】kwD ← cinick: ciexcerpt\n'
                                  '2026-11-16 08:00 【大爆】复扫：kwX ← ciexcerpt\n2026-11-16 09:00 【大爆】kwY ciexcerpt 没有箭头'), NULL),
  ('CI_BWHA_n3', 'CI_BWHA', 'c', '趴', '2026-11-01 16:00', 'xiaohongshu', NULL,
   jsonb_build_object('蓝词来源', E'乱码 cinick ciexcerpt\n2026-02-30 10:00 【观察中】kwE ← cinick: ciexcerpt\n2026-11-06 10:00 【观察中】kwE ← cinick: ciexcerpt\n'
                                  '2026-11-01 10:00 【 】kwE ← cinick: ciexcerpt\n2026-11-06 11:00 【观察中】 ← cinick: ciexcerpt'), NULL),
  ('CI_BWHA_n4', 'CI_BWHA', 'c', '趴', '2026-11-01 16:00', 'xiaohongshu', NULL,
   jsonb_build_object('_undeclared', jsonb_build_object('蓝词来源', '2026-11-07 10:00 【观察中】kwF ← cinick: ciexcerpt')), NULL),
  ('CI_BWHA_n5', 'CI_BWHA', 'c', '趴', '2026-11-01 16:00', 'xiaohongshu', NULL,
   jsonb_build_object('蓝词来源', '', '_undeclared', jsonb_build_object('蓝词来源', '2026-11-07 11:00 【观察中】kwF ← cinick: ciexcerpt')), NULL),
  ('CI_BWHA_n6', 'CI_BWHA', 'c', '趴', '2026-11-01 16:00', 'xiaohongshu', NULL,
   jsonb_build_object('蓝词来源', '2026-11-07 12:00 【观察中】kwA ← cinick: ciexcerpt',
                      '_undeclared', jsonb_build_object('蓝词来源', '2026-11-07 12:00 【观察中】kwB ← cinick: ciexcerpt')), NULL),
  ('CI_BWHA_n7', 'CI_BWHA', 'c', '趴', '2026-11-20 16:00', 'xiaohongshu', NULL,
   jsonb_build_object('蓝词来源', '2026-11-10 10:00 【观察中】kwG ← cinick: ciexcerpt'), NULL),
  ('CI_BWHA_n8', 'CI_BWHA', 'c', '爆', '2026-11-01 16:00', 'xiaohongshu', NULL,
   jsonb_build_object('蓝词来源', '2026-11-03 10:00 【观察中】kwA ← cinick: ciexcerpt'), '{"synthetic": true}'),
  ('CI_BWHA_n9', 'CI_BWHA', 'c', '大爆', '2026-11-05 16:00', 'xiaohongshu', '{kwA,kwB,kwC}',
   jsonb_build_object('蓝词来源', E'2026-11-08 10:00 【观察中】kwB ← cinick: ciexcerpt\n2026-11-08 10:00 【观察中】kwA ← cinick: ciexcerpt\n'
                                  '2026-11-11 10:00 【爆贴】kwC ← cinick: ciexcerpt'), NULL),
  ('CI_BWHB_m1', 'CI_BWHB', 'c', '趴', '2026-10-31 16:00', 'xiaohongshu', NULL,
   jsonb_build_object('蓝词来源', E'  2026-11-03 10:00 【观察中】kwA ← cinick: ciexcerpt\r\n2026-11-12 10:00 【爆贴】kwB ← cinick: ciexcerpt\r\n'), NULL),
  ('CI_BWHB_n10', 'CI_BWHB', 'c', '趴', '2026-10-22 15:30', 'xiaohongshu', NULL,
   jsonb_build_object('蓝词来源', '2026-11-03 10:00 【观察中】kwC ← cinick: ciexcerpt'), NULL);

DO $$
DECLARE
  got text;
  want text;
BEGIN
  -- 明细: 词 / 最早时刻 / 那周 / 天数 / 那时的档 / 那时爆没爆 / 次数 / 还在命中里 / 是不是这篇最早的 / 最后爆没爆
  SELECT string_agg(replace(note_id, 'CI_BWH', '') || ':' || blue_word || '=' || to_char(first_found_at_bj, 'MM-DD HH24:MI')
                    || '/' || to_char(found_week, 'MM-DD') || '/' || COALESCE(days_after_publish::text, '-') || '/' || tier_then
                    || '/' || hit_then::text || '/' || times_found || '/' || in_hit_now::text || '/' || is_note_first::text
                    || '/' || final_hit::text || '/' || COALESCE(found_before_publish::text, '-'),
                    ' ' ORDER BY note_id COLLATE "C", blue_word COLLATE "C")
    INTO got FROM truth_vault.v_blue_word_hits WHERE project_id IN ('CI_BWHA', 'CI_BWHB');
  want := 'A_n1:kwA=11-03 09:00/11-02/1/评估中/false/2/true/true/true/false'
       || ' A_n1:kwB=11-04 12:00/11-02/2/观察中/false/1/false/false/true/false'
       || ' A_n2:kwC=11-02 09:00/11-02/0/观察中/false/1/true/true/false/false'
       || ' A_n2:kwD=11-15 23:30/11-09/13/大爆/true/1/true/false/false/false'
       || ' A_n3:kwE=11-06 10:00/11-02/4/观察中/false/1/false/true/false/false'
       || ' A_n4:kwF=11-07 10:00/11-02/5/观察中/false/1/false/true/false/false'
       || ' A_n5:kwF=11-07 11:00/11-02/5/观察中/false/1/false/true/false/false'
       || ' A_n6:kwA=11-07 12:00/11-02/5/观察中/false/1/false/true/false/false'
       || ' A_n7:kwG=11-10 10:00/11-09/-11/观察中/false/1/false/true/false/true'
       || ' A_n9:kwA=11-08 10:00/11-02/2/观察中/false/1/true/true/true/false'
       || ' A_n9:kwB=11-08 10:00/11-02/2/观察中/false/1/true/true/true/false'
       || ' A_n9:kwC=11-11 10:00/11-09/5/爆贴/true/1/true/false/true/false'
       || ' B_m1:kwA=11-03 10:00/11-02/2/观察中/false/1/false/true/false/false'
       || ' B_m1:kwB=11-12 10:00/11-09/11/爆贴/true/1/false/false/false/false'
       || ' B_n10:kwC=11-03 10:00/11-02/12/观察中/false/1/false/true/false/false';
  IF got IS DISTINCT FROM want THEN
    RAISE EXCEPTION 'v_blue_word_hits 明细不对: 期望 [%] 实得 [%]', want, got;
  END IF;
  IF (SELECT publish_bj_date FROM truth_vault.v_blue_word_hits WHERE note_id = 'CI_BWHA_n2' AND blue_word = 'kwC') <> DATE '2026-11-02'
     OR (SELECT note_pub_before_col FROM truth_vault.v_blue_word_hits WHERE note_id = 'CI_BWHA_n2' AND blue_word = 'kwC')
     OR (SELECT platform FROM truth_vault.v_blue_word_hits WHERE note_id = 'CI_BWHA_n2' AND blue_word = 'kwC') <> 'xiaohongshu'
     OR (SELECT publish_bj_date FROM truth_vault.v_blue_word_hits WHERE note_id = 'CI_BWHB_n10') <> DATE '2026-10-22'
     OR NOT (SELECT note_pub_before_col FROM truth_vault.v_blue_word_hits WHERE note_id = 'CI_BWHB_n10') THEN
    RAISE EXCEPTION 'publish_bj_date / note_pub_before_col / platform 不对 (n2 北京 11-02 不早于 10-23; n10 北京 10-22 早于 10-23)';
  END IF;
  -- 周表: 项目 / 周 / 首次 / 有新词的篇 / (篇, 词) / 其中还在命中里 / 找到时已爆 / 找到时没爆、最后爆了 / 早于发布
  SELECT string_agg(replace(project_id, 'CI_BWH', '') || '@' || to_char(found_week, 'MM-DD') || '=' || notes_first_hit || '/'
                    || notes_with_new_word || '/' || new_note_words || '/' || new_note_words_in_hit_now || '/' || found_while_hit
                    || '/' || found_before_hit || '/' || found_before_publish,
                    ' ' ORDER BY project_id COLLATE "C", found_week)
    INTO got FROM truth_vault.v_blue_word_hits_weekly WHERE project_id IN ('CI_BWHA', 'CI_BWHB');
  want := 'A@11-02=7/7/9/4/0/4/0 A@11-09=1/3/3/2/2/0/1 B@11-02=2/2/2/0/0/0/0 B@11-09=0/1/1/0/1/0/0';
  IF got IS DISTINCT FROM want THEN
    RAISE EXCEPTION 'v_blue_word_hits_weekly 不对: 期望 [%] 实得 [%]', want, got;
  END IF;
  -- 隐私: 两个视图里都不许出现昵称 / 摘录 / 行原文
  IF EXISTS (SELECT 1 FROM truth_vault.v_blue_word_hits v WHERE v.project_id LIKE 'CI_BWH%'
             AND (row_to_json(v)::text LIKE '%cinick%' OR row_to_json(v)::text LIKE '%ciexcerpt%' OR row_to_json(v)::text LIKE '%←%'))
     OR EXISTS (SELECT 1 FROM truth_vault.v_blue_word_hits_weekly w WHERE w.project_id LIKE 'CI_BWH%'
             AND (row_to_json(w)::text LIKE '%cinick%' OR row_to_json(w)::text LIKE '%ciexcerpt%')) THEN
    RAISE EXCEPTION 'v_blue_word_hits 漏出了昵称 / 摘录 / 行原文';
  END IF;
  RAISE NOTICE '  ✓ v1.37 v_blue_word_hits: 按时间取最早 / 北京日第 0 天 / 周日那周 / 摘录里的 ← / 复扫、没箭头、空档、空词的行不出 / 坏日期不报错 / _undeclared 兜底 / in_hit_now / 负天数留着 / 那时的档 / 大爆算最后爆了 / 同一分钟的词都是首个 / 找到时已爆不算 found_before_hit / 左截断 / 周表按篇算首次 / 不漏原文';
END $$;

-- 权限: 模拟 Supabase 的默认授权 (truth_vault 下新建的表、视图默认给 anon / authenticated), 再多给 PUBLIC 一份 (文件里的
-- REVOKE … FROM PUBLIC 才有东西可收); 同时收掉 CI 库里早先的迁移给 service_role 的默认授权 (不收的话, 删掉文件里的
-- GRANT … TO service_role 也照样能读, 「service_role 能读」那一条就白断言了)。先在探针视图上证明模拟生效: PUBLIC 能读;
-- 收掉 PUBLIC 之后 anon / authenticated 还能读 (直接给的), service_role 读不到 (只剩文件里的 GRANT 能给它)。再删掉视图、按文件重建
ALTER DEFAULT PRIVILEGES IN SCHEMA truth_vault GRANT SELECT ON TABLES TO anon, authenticated, PUBLIC;
ALTER DEFAULT PRIVILEGES IN SCHEMA truth_vault REVOKE ALL ON TABLES FROM service_role;
CREATE VIEW truth_vault.ci_bwh_default_grant_probe AS SELECT 1 AS x;
DO $$
BEGIN
  IF NOT has_table_privilege('public', 'truth_vault.ci_bwh_default_grant_probe', 'SELECT') THEN
    RAISE EXCEPTION '默认授权没模拟出来 (PUBLIC 读不到探针), 下面的权限断言就成了假阳性';
  END IF;
END $$;
REVOKE ALL ON truth_vault.ci_bwh_default_grant_probe FROM PUBLIC;
DO $$
BEGIN
  IF NOT has_table_privilege('anon', 'truth_vault.ci_bwh_default_grant_probe', 'SELECT')
     OR NOT has_table_privilege('authenticated', 'truth_vault.ci_bwh_default_grant_probe', 'SELECT')
     OR has_table_privilege('service_role', 'truth_vault.ci_bwh_default_grant_probe', 'SELECT') THEN
    RAISE EXCEPTION '默认授权没模拟出来 (收掉 PUBLIC 后 anon / authenticated 要还能读探针, service_role 要读不到), 下面的权限断言就成了假阳性';
  END IF;
END $$;
DROP VIEW truth_vault.v_blue_word_hits_weekly;
DROP VIEW truth_vault.v_blue_word_hits;
\ir ../schemas/notes_v1_37_blue_word_hits.sql
DO $$
BEGIN
  IF has_table_privilege('anon', 'truth_vault.v_blue_word_hits', 'SELECT')
     OR has_table_privilege('authenticated', 'truth_vault.v_blue_word_hits', 'SELECT')
     OR has_table_privilege('public', 'truth_vault.v_blue_word_hits', 'SELECT')
     OR has_table_privilege('public', 'truth_vault.v_blue_word_hits_weekly', 'SELECT')
     OR has_table_privilege('anon', 'truth_vault.v_blue_word_hits_weekly', 'SELECT')
     OR has_table_privilege('authenticated', 'truth_vault.v_blue_word_hits_weekly', 'SELECT')
     OR NOT has_table_privilege('service_role', 'truth_vault.v_blue_word_hits', 'SELECT')
     OR NOT has_table_privilege('service_role', 'truth_vault.v_blue_word_hits_weekly', 'SELECT') THEN
    RAISE EXCEPTION 'v1.37 两个视图的读权限不对 (在默认授权下重建): 只给 service_role, 不给 PUBLIC / anon / authenticated';
  END IF;
  RAISE NOTICE '  ✓ v1.37 在 Supabase 默认授权下重建: PUBLIC / anon / authenticated 读不到两个视图, service_role 靠文件里的 GRANT 能读';
END $$;
ROLLBACK;
