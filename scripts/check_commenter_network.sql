-- check_commenter_network.sql —— I-41 (notes_v1_38) v_commenter_network 的边界夹具。
-- CI sql job 在 v1_38 套两遍之后跑一次。全在一个事务里, 最后 ROLLBACK。断言失败 → RAISE EXCEPTION → psql (ON_ERROR_STOP) 非零退出。
-- 全是合成数据: 账号 / 编号只用 '1'–'4', 不是数字的编号用 cinickcode。北京日 = publish_time + 8h (这里都写 02:00 UTC, 同一天)。
--
-- 项目 CI_CNA (发帖号 → 评论号, 档, 北京日):
--   p1  1 → 2  爆 03-01      p2  2 → 1  趴 03-03      p3  1 → 2  趴 03-08      p4  1 → 3  趴 03-07
--   p5  3 → 1  趴 03-10      p6  4 → "2" (JSON 字符串, 不是数组) 03-12          p7  4 → cinickcode (不是数字) 03-12
--   p8  4 没有这个键 03-13   p9  4 → [] 03-13         p10 4 → ["", " 3 "] 03-14   p11 2 → 2 (自己) 03-14
--   p12 1 → 2 爆 02-20 synthetic (不在视图里; 也不许让 p4 变成一档)     p13 3 → 1 参考 03-15     p14 3 → 1 没有发布时间
--   p15 4 → 1 趴 03-08 (和 p3 同一天)
-- 项目 CI_CNC: c1 1 → 2 爆 02-01 (跨项目的坑: 号 1 在别的项目爆过, CI_CNA 里不许算)
-- 项目 CI_CNB: b1 1 没有编号 爆 02-01 → 整个项目不在视图里
-- 断言: 7 天滞后含第 7 天 (p3 一档、p4 不是); 评论号之前爆过 (p5); 只在同一项目里对 (p4); 字符串编号 (p6); 不是数字的编号
--   NULL + code_unusable、原文不出 (p7); 没有编号的帖也出一行 (p8、p9); 去空白去空串 (p10); 自己评自己 (p11);
--   发帖号之前当过评论人 (严格更早: p3 = 1, 同一天的 p15 不算); 同一对之前出现过 (p3、p13); synthetic 不在、参考 hit NULL、
--   没有发布时间 → 之前的几列 NULL (p14); CI_CNB 不在。
-- 反证 (改坏之后必须红):
--   <= 改成 < 或滞后改成 8 天 → p3 不是一档; 滞后改成 6 天 → p4 变一档;  code_prior 拿发帖号比 → p5 变 false;
--   去掉 project_id 相等 → p4 / p1 被 CI_CNC 的爆带成一档 (或行数翻倍);  去掉 jsonb_typeof 守卫 → p6 让整个视图报错;
--   输出编号原文 → cinickcode 出现在视图里;  内连接 → p8 / p9 没了;  不 btrim / 不去空串 → p10 多一行或编号带空格;
--   seeded_before 用 <= 或不限日期 → p3 变 2 或更多;  不排 synthetic → p12 出现、p4 变一档、号 1 的帖数变 4;
--   范围改成全部帖 → CI_CNB 出现;
--   删掉文件里 REVOKE … FROM anon, authenticated → 在 Supabase 的默认授权下重建视图之后 anon 能读, 最后一段红。
BEGIN;
INSERT INTO truth_vault.projects (project_id, brand, product, category) VALUES
  ('CI_CNA', 'b', 'p', '其他'), ('CI_CNB', 'b', 'p', '其他'), ('CI_CNC', 'b', 'p', '其他') ON CONFLICT DO NOTHING;
INSERT INTO truth_vault.accounts (account_id) VALUES ('1'), ('2'), ('3'), ('4') ON CONFLICT DO NOTHING;
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, account_id, tier, publish_time, raw_extra, data_quality_flags) VALUES
  ('CI_CNA_p01', 'CI_CNA', 'c', '1', '爆',   '2026-03-01 02:00', '{"_commenter_codes": ["2"]}', NULL),
  ('CI_CNA_p02', 'CI_CNA', 'c', '2', '趴',   '2026-03-03 02:00', '{"_commenter_codes": ["1"]}', NULL),
  ('CI_CNA_p03', 'CI_CNA', 'c', '1', '趴',   '2026-03-08 02:00', '{"_commenter_codes": ["2"]}', NULL),
  ('CI_CNA_p04', 'CI_CNA', 'c', '1', '趴',   '2026-03-07 02:00', '{"_commenter_codes": ["3"]}', NULL),
  ('CI_CNA_p05', 'CI_CNA', 'c', '3', '趴',   '2026-03-10 02:00', '{"_commenter_codes": ["1"]}', NULL),
  ('CI_CNA_p06', 'CI_CNA', 'c', '4', '趴',   '2026-03-12 02:00', '{"_commenter_codes": "2"}', NULL),
  ('CI_CNA_p07', 'CI_CNA', 'c', '4', '趴',   '2026-03-12 02:00', '{"_commenter_codes": ["cinickcode"]}', NULL),
  ('CI_CNA_p08', 'CI_CNA', 'c', '4', '趴',   '2026-03-13 02:00', '{}', NULL),
  ('CI_CNA_p09', 'CI_CNA', 'c', '4', '趴',   '2026-03-13 02:00', '{"_commenter_codes": []}', NULL),
  ('CI_CNA_p10', 'CI_CNA', 'c', '4', '趴',   '2026-03-14 02:00', '{"_commenter_codes": ["", " 3 "]}', NULL),
  ('CI_CNA_p11', 'CI_CNA', 'c', '2', '趴',   '2026-03-14 02:00', '{"_commenter_codes": ["2"]}', NULL),
  ('CI_CNA_p12', 'CI_CNA', 'c', '1', '爆',   '2026-02-20 02:00', '{"_commenter_codes": ["2"]}', '{"synthetic": true}'),
  ('CI_CNA_p13', 'CI_CNA', 'c', '3', '参考', '2026-03-15 02:00', '{"_commenter_codes": ["1"]}', NULL),
  ('CI_CNA_p14', 'CI_CNA', 'c', '3', '趴',   NULL,               '{"_commenter_codes": ["1"]}', NULL),
  ('CI_CNA_p15', 'CI_CNA', 'c', '4', '趴',   '2026-03-08 02:00', '{"_commenter_codes": ["1"]}', NULL),
  ('CI_CNC_c1',  'CI_CNC', 'c', '1', '爆',   '2026-02-01 02:00', '{"_commenter_codes": ["2"]}', NULL),
  ('CI_CNB_b1',  'CI_CNB', 'c', '1', '爆',   '2026-02-01 02:00', '{}', NULL);

DO $$
DECLARE
  got text;
  want text;
BEGIN
  -- 编号 / 认不了 / 自己 / 编号的帖数 / 一档 / 评论号一档 / 之前当过评论人 / 同一对之前几篇 / 同一对之前爆过 / hit
  SELECT string_agg(replace(note_id, 'CI_CNA_', '') || '=' || COALESCE(commenter_code, '-') || '/' || code_unusable::text
                    || '/' || COALESCE(code_is_self::text, '-') || '/' || COALESCE(code_posts_in_project::text, '-')
                    || '/' || COALESCE(poster_prior_hit_7d::text, '-') || '/' || COALESCE(code_prior_hit_7d::text, '-')
                    || '/' || COALESCE(poster_seeded_before::text, '-') || '/' || COALESCE(pair_prior_notes::text, '-')
                    || '/' || COALESCE(pair_prior_hit_7d::text, '-') || '/' || COALESCE(hit::text, '-'),
                    ' ' ORDER BY note_id COLLATE "C", commenter_code COLLATE "C")
    INTO got FROM truth_vault.v_commenter_network WHERE project_id = 'CI_CNA';
  want := 'p01=2/false/false/2/false/false/0/0/false/1'
       || ' p02=1/false/false/3/false/false/1/0/false/0'
       || ' p03=2/false/false/2/true/false/1/1/true/0'
       || ' p04=3/false/false/3/false/false/1/0/false/0'
       || ' p05=1/false/false/3/false/true/1/0/false/0'
       || ' p06=2/false/false/2/false/false/0/0/false/0'
       || ' p07=-/true/-/-/false/-/0/-/-/0'
       || ' p08=-/false/-/-/false/-/0/-/-/0'
       || ' p09=-/false/-/-/false/-/0/-/-/0'
       || ' p10=3/false/false/3/false/false/0/0/false/0'
       || ' p11=2/false/true/2/false/false/3/0/false/0'
       || ' p13=1/false/false/3/false/true/2/1/false/-'
       || ' p14=1/false/false/3/-/-/-/-/-/0'
       || ' p15=1/false/false/3/false/true/0/0/false/0';
  IF got IS DISTINCT FROM want THEN
    RAISE EXCEPTION 'v_commenter_network 不对: 期望 [%] 实得 [%]', want, got;
  END IF;
  SELECT string_agg(project_id || ':' || n, ' ' ORDER BY project_id COLLATE "C") INTO got
    FROM (SELECT project_id, count(*) AS n FROM truth_vault.v_commenter_network WHERE project_id LIKE 'CI_CN%' GROUP BY project_id) t;
  IF got IS DISTINCT FROM 'CI_CNA:14 CI_CNC:1' THEN
    RAISE EXCEPTION '范围 / 行数不对 (CI_CNA 14 行、CI_CNC 1 行、CI_CNB 没有): 实得 [%]', got;
  END IF;
  IF (SELECT account_id || '/' || publish_bj_date || '/' || tier FROM truth_vault.v_commenter_network WHERE note_id = 'CI_CNA_p03')
     IS DISTINCT FROM '1/2026-03-08/趴' THEN
    RAISE EXCEPTION 'account_id / publish_bj_date / tier 不对';
  END IF;
  IF EXISTS (SELECT 1 FROM truth_vault.v_commenter_network v WHERE v.project_id LIKE 'CI_CN%' AND row_to_json(v)::text LIKE '%cinickcode%') THEN
    RAISE EXCEPTION '不是数字的编号原文漏进了视图';
  END IF;
  RAISE NOTICE '  ✓ v1.38 v_commenter_network: 7 天滞后含第 7 天 / 评论号之前爆过 / 只在同一项目里对 / 字符串编号 / 认不了的编号 NULL 不出原文 / 没编号也出一行 / 去空白 / 自评 / 严格更早当过评论人 / 同一对 / synthetic、参考、没发布时间 / 范围按有没有这个键';
END $$;

-- 权限: 模拟 Supabase 的默认授权 (同 check_blue_word_hits.sql), 先证明模拟生效, 再删掉视图、按文件重建
ALTER DEFAULT PRIVILEGES IN SCHEMA truth_vault GRANT SELECT ON TABLES TO anon, authenticated;
CREATE VIEW truth_vault.ci_cn_default_grant_probe AS SELECT 1 AS x;
DO $$
BEGIN
  IF NOT has_table_privilege('authenticated', 'truth_vault.ci_cn_default_grant_probe', 'SELECT') THEN
    RAISE EXCEPTION '默认授权没模拟出来, 下面的权限断言就成了假阳性';
  END IF;
END $$;
DROP VIEW truth_vault.v_commenter_network;
\ir ../schemas/notes_v1_38_commenter_network.sql
DO $$
BEGIN
  IF has_table_privilege('anon', 'truth_vault.v_commenter_network', 'SELECT')
     OR has_table_privilege('authenticated', 'truth_vault.v_commenter_network', 'SELECT')
     OR NOT has_table_privilege('service_role', 'truth_vault.v_commenter_network', 'SELECT') THEN
    RAISE EXCEPTION 'v_commenter_network 的读权限不对 (在默认授权下重建): 只给 service_role, 不给 anon / authenticated';
  END IF;
  RAISE NOTICE '  ✓ v1.38 在 Supabase 默认授权下重建: anon / authenticated 读不到, service_role 能读';
END $$;
ROLLBACK;
