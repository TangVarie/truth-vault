-- ════════════════════════════════════════════════════════════════════
-- truth_vault v1.38 · 铺评网络: 视图 v_commenter_network (I-41; 列体检 2026-11-25 §3a #1 后半; 批 4 ⑪)
-- ════════════════════════════════════════════════════════════════════
--
-- 改什么: 只新建一个视图 truth_vault.v_commenter_network, 再收紧它的读权限。不动表, 不改任何默认, 代码里没有谁读它。
--
-- 为什么: W-64 的「本项目 ≥7 天前有爆」(爆 OR 约 2.26, data-analysis/hit-attribution-2026-11-25.md 第 40 行) 几乎全靠
--   NUC_phase1、NRT_phase2、NRT_phase3 三个项目撑着; 写作台的「一档」用的就是它。这三个项目是 B 族, 每篇帖有一个
--   「随贴评论素人」编号 (v1_36 之后在 raw_extra._commenter_codes; D-175 第 1 条), 编号和本项目发帖号是同一套编号。
--   I-41 要回答: 「这个号之前爆过」是不是其实是「给它铺评的号之前爆过 / 是同一张铺评网」。这个视图把每篇帖和它的
--   评论人编号摆在一起, 分析只读它 (follow-up: data-analysis/commenter-network-<日期>.md, 只写计数和 OR)。
--
-- 一行 = 一篇帖 × 一个评论人编号。范围是动态的: 有任一篇 (非 synthetic) 带 _commenter_codes 键的项目都算 (今天是 B 族
--   5 个项目: HXZ_FB、HXZ_QD、NRT_phase2、NRT_phase3、NUC_phase1), 不写死项目。范围内没有编号的帖 (没有键 / 空数组)
--   也出一行, commenter_code 为 NULL, 好当分母。synthetic 的帖不要。
--   publish_bj_date      发布的北京日 = (publish_time + 8h)::date (同 workbench_v1.sql)
--   hit                  爆 / 大爆 = 1, 趴 = 0, 别的档 NULL (同 workbench)
--   commenter_code       评论人编号, 只认 1–4 位数字; 不是数字的 (今天 29 个, 正是 v1_31 删掉的假评论那 29 个,
--                        对不上任何发帖号, 可能是随手写的字) 输出 NULL, code_unusable = true, 原文一律不输出
--   code_is_self         编号 = 这篇自己的发帖号 (今天 4 篇)
--   code_posts_in_project 本项目里发帖号 = 这个编号的帖数 (0 = 这个评论号没在本项目发过帖)
--   poster_prior_hit_7d  发帖号在本项目有一篇 ≥7 天前 (北京日 <= 本篇 − 7, 含第 7 天) 发的爆 / 大爆 (= W-64 / 写作台的一档)
--   code_prior_hit_7d    评论号在本项目有一篇 ≥7 天前发的爆 / 大爆
--   poster_seeded_before 本项目里更早 (北京日严格更早) 的帖里, 发帖号自己当过评论人的篇数 (它本身也是铺评号)
--   pair_prior_notes     本项目里更早的、同一个发帖号 + 同一个评论号的篇数;  pair_prior_hit_7d 其中有 ≥7 天前的爆 / 大爆
--   这几个「之前」都只在同一个项目里比, publish_time 为空 (或发帖号为空、编号为空) 时是 NULL。
--   用的是今天的档 (没有定级时间), 和 W-64 同一个局限: 定级晚的爆可能漏进 7 天的滞后里。
-- 只在同一个项目里对: 编号是每张飞书表自己的编号 (D-170 ④), 跨项目同一个数不是同一个人; 跨项目对号要等「主页链接」
--   哈希那一半 (11-30 推迟)。HXZ_FB / HXZ_QD 的编号只有 57% 对得上本项目发帖号 (NUC / NRT 93–96%), 网络不全:
--   分析只用 NUC_phase1、NRT_phase2、NRT_phase3, HXZ 两个留在视图里但别拿来下结论。
-- 故意不连 v_l2_labels / v_l2_outcomes: 不做视图套视图 (v1_35 的回滚说明「还没有别的视图依赖它」要一直成立); 分析时按 note_id 连。
--
-- 读权限: 带发帖号和评论人编号, 只给 service_role, 不给 anon / authenticated (同 v1_35)。
-- 怎么跑: owner 在 Supabase SQL editor 整段粘贴运行一次。只依赖 truth_vault.notes; 要在 v1_36 之后 (11-30 已跑)。
-- 可以重跑: CREATE OR REPLACE VIEW + REVOKE / GRANT, 跑几遍结果都一样。不写任何表, 没有要备份的数据;
--   回滚 = DROP VIEW truth_vault.v_commenter_network; (没有别的视图依赖它)。
-- 跑完看最后一个 SELECT (只有计数, 按项目): 行数、带编号的篇数、不同编号数、对得上本项目发帖号的行数、认不了的编号数、
--   一档的篇数、前端角色能不能读 (应是 false / false)。
-- 夹具: scripts/check_commenter_network.sql (CI sql job; 含 Supabase 默认授权下的权限反证)。verify #116 (权限)。
-- ════════════════════════════════════════════════════════════════════

CREATE OR REPLACE VIEW truth_vault.v_commenter_network AS
WITH nb AS (
    SELECT n.note_id, n.project_id, n.account_id, n.tier,
           (n.publish_time + interval '8 hours')::date AS bj_date,
           CASE WHEN n.tier IN ('爆', '大爆') THEN 1 WHEN n.tier = '趴' THEN 0 END AS hit,
           CASE jsonb_typeof(n.raw_extra -> '_commenter_codes')
                WHEN 'array'  THEN n.raw_extra -> '_commenter_codes'
                WHEN 'string' THEN jsonb_build_array(n.raw_extra -> '_commenter_codes')
                ELSE '[]'::jsonb END AS codes
    FROM truth_vault.notes n
    WHERE COALESCE(n.data_quality_flags ->> 'synthetic', 'false') <> 'true'
      AND n.project_id IN (SELECT s.project_id FROM truth_vault.notes s
                           WHERE s.raw_extra ? '_commenter_codes'
                             AND COALESCE(s.data_quality_flags ->> 'synthetic', 'false') <> 'true')
),
cc AS (
    SELECT DISTINCT nb.note_id, btrim(e.code, E' \t\r\n') AS raw_code
    FROM nb
    CROSS JOIN LATERAL jsonb_array_elements_text(nb.codes) AS e(code)
    WHERE btrim(e.code, E' \t\r\n') <> ''
),
r AS (
    SELECT nb.note_id, nb.project_id, nb.account_id, nb.tier, nb.bj_date, nb.hit,
           cc.raw_code IS NOT NULL AS has_raw_code,
           CASE WHEN cc.raw_code ~ '^[0-9]{1,4}$' THEN cc.raw_code END AS code
    FROM nb
    LEFT JOIN cc ON cc.note_id = nb.note_id
),
acct AS (
    SELECT nb.project_id, nb.account_id, count(*)::int AS posts,
           min(nb.bj_date) FILTER (WHERE nb.hit = 1) AS first_hit_bj
    FROM nb
    WHERE nb.account_id IS NOT NULL
    GROUP BY nb.project_id, nb.account_id
)
SELECT
    r.note_id, r.project_id, r.account_id,
    r.bj_date AS publish_bj_date,
    r.tier, r.hit,
    r.code AS commenter_code,
    (r.has_raw_code AND r.code IS NULL) AS code_unusable,
    (r.code = r.account_id) AS code_is_self,
    CASE WHEN r.code IS NOT NULL THEN coalesce(ca.posts, 0) END AS code_posts_in_project,
    CASE WHEN r.bj_date IS NOT NULL AND r.account_id IS NOT NULL
         THEN coalesce(pa.first_hit_bj <= r.bj_date - 7, false) END AS poster_prior_hit_7d,
    CASE WHEN r.bj_date IS NOT NULL AND r.code IS NOT NULL
         THEN coalesce(ca.first_hit_bj <= r.bj_date - 7, false) END AS code_prior_hit_7d,
    CASE WHEN r.bj_date IS NOT NULL AND r.account_id IS NOT NULL
         THEN (SELECT count(DISTINCT q.note_id) FROM r q
               WHERE q.project_id = r.project_id AND q.code = r.account_id AND q.bj_date < r.bj_date)::int END AS poster_seeded_before,
    CASE WHEN r.bj_date IS NOT NULL AND r.account_id IS NOT NULL AND r.code IS NOT NULL
         THEN (SELECT count(*) FROM r q
               WHERE q.project_id = r.project_id AND q.account_id = r.account_id AND q.code = r.code
                 AND q.bj_date < r.bj_date)::int END AS pair_prior_notes,
    CASE WHEN r.bj_date IS NOT NULL AND r.account_id IS NOT NULL AND r.code IS NOT NULL
         THEN EXISTS (SELECT 1 FROM r q
                      WHERE q.project_id = r.project_id AND q.account_id = r.account_id AND q.code = r.code
                        AND q.hit = 1 AND q.bj_date <= r.bj_date - 7) END AS pair_prior_hit_7d
FROM r
LEFT JOIN acct pa ON pa.project_id = r.project_id AND pa.account_id = r.account_id
LEFT JOIN acct ca ON ca.project_id = r.project_id AND ca.account_id = r.code;

COMMENT ON VIEW truth_vault.v_commenter_network IS
    'I-41: 一行一篇帖 × 一个评论人编号 (raw_extra._commenter_codes; 范围 = 有这个键的项目, 没有编号的帖也出一行, 编号 NULL)。'
    '编号只认 1–4 位数字, 别的输出 NULL + code_unusable, 原文不输出。北京日 = (publish_time + 8h)::date; 爆 / 大爆 = 1, 趴 = 0。'
    '「之前有爆」= 本项目 ≥7 天前 (含第 7 天) 发的爆 / 大爆, 用今天的档 (同 W-64 / 写作台一档)。只在同一项目里对号: 编号是每张表自己的。'
    'HXZ_FB / HXZ_QD 编号对得上发帖号的只有约 57%, 分析只用 NUC_phase1、NRT_phase2、NRT_phase3。'
    '带账号编号: 只给 service_role, 不给 anon / authenticated。不连 v_l2_* (分析时按 note_id 连)。';

REVOKE ALL ON truth_vault.v_commenter_network FROM PUBLIC;
REVOKE ALL ON truth_vault.v_commenter_network FROM anon, authenticated;
GRANT SELECT ON truth_vault.v_commenter_network TO service_role;

-- 回读 (只有计数, 按项目)
SELECT project_id,
       count(*)                                                        AS rows_total,
       count(DISTINCT note_id) FILTER (WHERE commenter_code IS NOT NULL) AS notes_with_code,
       count(DISTINCT commenter_code)                                  AS distinct_codes,
       count(*) FILTER (WHERE code_posts_in_project > 0)               AS codes_matching_poster,
       count(*) FILTER (WHERE code_unusable)                           AS unusable_codes,
       count(DISTINCT note_id) FILTER (WHERE poster_prior_hit_7d)      AS exposed_notes,
       has_table_privilege('anon', 'truth_vault.v_commenter_network', 'SELECT')          AS anon_can_read,
       has_table_privilege('authenticated', 'truth_vault.v_commenter_network', 'SELECT') AS authenticated_can_read
FROM truth_vault.v_commenter_network
GROUP BY project_id
ORDER BY project_id;
