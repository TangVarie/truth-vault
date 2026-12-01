-- ════════════════════════════════════════════════════════════════════
-- truth_vault v1.37 · 蓝词命中变化: 视图 v_blue_word_hits / v_blue_word_hits_weekly (D-169 ⑤; W-65 第 5 行「蓝词来源」; 批 4 ⑨)
-- ════════════════════════════════════════════════════════════════════
--
-- 改什么: 只新建两个视图, 再收紧它们的读权限。不动表, 不改任何默认, 代码里没有谁读它们 (写手、运营都看不到)。
--
-- 为什么: 巡查工具 (linkcheck#50 起) 每发现一个蓝词, 就往飞书「蓝词来源」格子里追加一行; 同步把它原样存进
--   notes.raw_extra。D-169 ⑤ 要看「每个蓝词哪天第一次被找到、那时发了几天、那时是什么档」和「每周新找到的篇数」
--   (列体检 2026-11-25 §3b 第 5 行)。格子只增不改 (audit_log 10-20 起顶层这一格改了 569 次: 553 次从空填上、16 次往后追加,
--   0 次重写、0 次删行), 所以看现在的值就够了。
--
-- 格子的样子 (12-01 只读核过 850 行, 只看结构):
--   一行一件事, 用换行分开; 每行去掉首尾的空格、tab、\r。两种行:
--   A 发现 (839 行): 'YYYY-MM-DD HH:MM 【<那一刻的流量状态>】<蓝词> ← <评论人昵称>: <评论摘录>'
--   B 复扫 (11 行, 只在 爆贴 / 大爆 时): 'YYYY-MM-DD HH:MM 【爆贴|大爆】复扫：<一句状态>'。不是蓝词, 不出行。
--   - 时间戳是【北京时间】的墙上时间 (最新一行 11-30 19:26, 而那天最后一次同步 11:40 UTC 开跑, 只能是北京时间)。
--     所以 first_found_at_bj 不再加 8 小时; 发布日 = (publish_time + 8h)::date (同 workbench_v1.sql)。
--   - 蓝词 = 【】后面、第一个 ' ← ' 前面那一段 (split_part; 评论摘录里再出现 ← 也不影响)。
--   - 一行算「发现」: 是 A 的样子 (不是 B 的 '^<时间> 【…】复扫：'), 有 ' ← ', 时间是真日期, 档位和蓝词都不空。
--     时间写坏了 (比如 02-30) 用 pg_input_is_valid 挡掉, 只丢这一行, 不让整个视图报错。认不出来的行不出行,
--     由 verify #115 数 (应是 0; 不是 0 = linkcheck 改了行的格式)。
--   - 格子取法同 v1.22 的 tv_raw_cell: 顶层是 null / "" / [] 才看 raw_extra._undeclared (这里内联)。
--     格子不是字符串 (将来改成富文本之类) 就按它的 JSON 文本拆, 拆出来认不出 → verify #115 报。
--
-- 一行 (v_blue_word_hits) = 一篇帖 × 一个蓝词 (synthetic 的帖不要):
--   first_found_at_bj    这个词在这篇最早的那一行的时间 (按时间取最早, 不按行的先后)
--   found_week           first_found_at_bj 所在的周 (周一开始, 北京时间)
--   publish_bj_date      发布的北京日; days_after_publish = 找到的那天 − 发布日 (可以是负数: 6 篇的 publish_time 晚于找到的时间,
--                        最多早 17 天, 是 publish_time 的数据问题; 留着, found_before_publish 标出来)
--   tier_then / hit_then 最早那一行【】里的档位 (那一刻的流量状态) / 它是不是 爆贴、大爆; final_tier / final_hit 是 TV 今天的档
--   times_found          这个词在这篇里出现了几行
--   in_hit_now           这个词今天还在 notes.hit_blue_keywords 里 (21 / 839 行的词后来被手删或进了排除表; 周表照算, 带这个数)
--   is_note_first        这个词是不是这篇最早找到的词 (同一分钟找到的几个都算; 同一轮扫到的词时间一样, 多词的篇大多是这样)。
--                        false 只说明比这篇最早的词晚, 不等于「复扫时找到」
--   note_pub_before_col  发布日早于 2026-10-23 (格子里最早的一行): 这些篇的「第一次找到」只是上限 (左截断, 41 篇)
--   不输出任何行原文、昵称、摘录。
-- 一行 (v_blue_word_hits_weekly) = 一个项目 × 一周 (按 found_week):
--   notes_first_hit           这周第一次找到蓝词的篇数 (按篇最早的那个词算, 一篇只算一次)
--   notes_with_new_word       这周找到新词的篇数;  new_note_words 这周新找到的 (篇, 词) 个数,
--   new_note_words_in_hit_now 其中今天还在 hit_blue_keywords 里的
--   found_while_hit           找到时已是 爆贴 / 大爆 的;  found_before_hit 找到时还不是、但今天是 爆 / 大爆 的
--   found_before_publish      找到的那天早于发布日的 (publish_time 有问题)
--
-- 读的时候一定要知道: linkcheck 在「蓝词字段」还空着时每轮都扫这篇的评论, 扫到词的那一轮就停, 那一轮看到的新词一次全写进来
--   (一个词一行, 时间一样); 之后只在升到 爆贴、大爆 时各复扫一次 (ops-answers-2026-10-22.md 里 linkcheck#50 那一段)。
--   所以一篇的几个词大多是同一轮找到的: 12-01 的 839 行发现里 780 行就是这篇最早那一刻, 有不止一行发现的 149 篇里
--   123 篇全在同一分钟; 晚于最早那一刻的只有 59 行 (其中 49 行那时已是 爆贴 / 大爆, 即复扫找到的)。
--   周表数的是「扫描事件」, 不是搜索引擎的变化。10-23 之前发的帖左截断。
--   还有 1,258 篇有命中蓝词、却没有「蓝词来源」(老项目 / B 族), 没有日期, 不在视图里。
-- 用的人: W-64 的「起量前的蓝词」复测和 12-21 写作台复盘 (都是只读分析)。批 4 里没有代码读它。
--
-- 读权限: 蓝词里可能有竞品名 (I-26), 只给 service_role, 不给 anon / authenticated (同 v1_35)。
-- 怎么跑: owner 在 Supabase SQL editor 整段粘贴运行一次。只依赖 truth_vault.notes; 和批 4 别的 SQL 没有先后要求。
-- 可以重跑: CREATE OR REPLACE VIEW + REVOKE / GRANT, 跑几遍结果都一样。不写任何表, 没有要备份的数据;
--   回滚 = DROP VIEW truth_vault.v_blue_word_hits_weekly; DROP VIEW truth_vault.v_blue_word_hits; (没有别的视图依赖它们)。
-- 跑完看最后一个 SELECT (只有计数): 有格子的篇数、总行数、复扫行、认不出的行 (应是 0)、视图行数和篇数、负天数、
--   找到时已爆 / 找到时还没爆但最后爆了、周表行数、前端角色能不能读 (四个都应是 false)。
-- 夹具: scripts/check_blue_word_hits.sql (CI sql job; 含 Supabase 默认授权下的权限反证)。verify #114 (权限)、#115 (认不出的行)。
-- ════════════════════════════════════════════════════════════════════

CREATE OR REPLACE VIEW truth_vault.v_blue_word_hits AS
WITH src AS (
    SELECT n.note_id, n.project_id, n.platform, n.tier, n.publish_time, n.hit_blue_keywords,
           coalesce(nullif(nullif(nullif(n.raw_extra -> '蓝词来源', 'null'::jsonb), '""'::jsonb), '[]'::jsonb),
                    n.raw_extra -> '_undeclared' -> '蓝词来源') AS cell
    FROM truth_vault.notes n
    WHERE (n.raw_extra ? '蓝词来源' OR n.raw_extra -> '_undeclared' ? '蓝词来源')
      AND COALESCE(n.data_quality_flags ->> 'synthetic', 'false') <> 'true'
),
lines AS (
    SELECT s.note_id, l.ord, btrim(l.line, E' \t\r') AS line
    FROM src s
    CROSS JOIN LATERAL regexp_split_to_table(
        CASE jsonb_typeof(s.cell) WHEN 'string' THEN s.cell #>> '{}' ELSE s.cell::text END, E'\n') WITH ORDINALITY AS l(line, ord)
    WHERE s.cell IS NOT NULL
),
parsed AS (
    SELECT l.note_id, l.ord, m[1] AS ts_txt, m[2] AS tier_then, m[3] AS rest,
           l.line ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2} 【[^】]+】复扫：' AS is_rescan
    FROM lines l
    CROSS JOIN LATERAL regexp_match(l.line, '^([0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}) 【([^】]+)】(.*)$') AS m
),
events AS (
    SELECT p.note_id, p.ord, btrim(p.tier_then) AS tier_then,
           CASE WHEN pg_input_is_valid(p.ts_txt, 'timestamp') THEN p.ts_txt::timestamp END AS found_at,
           btrim(split_part(p.rest, ' ← ', 1)) AS blue_word
    FROM parsed p
    WHERE NOT p.is_rescan AND position(' ← ' IN p.rest) > 0
),
agg AS (
    SELECT e.note_id, e.blue_word,
           min(e.found_at) AS first_found_at,
           count(*)::int AS times_found,
           (array_agg(e.tier_then ORDER BY e.found_at, e.ord))[1] AS tier_then
    FROM events e
    WHERE e.found_at IS NOT NULL AND e.tier_then <> '' AND e.blue_word <> ''
    GROUP BY e.note_id, e.blue_word
)
SELECT
    a.note_id, s.project_id, s.platform,
    s.tier AS final_tier,
    coalesce(s.tier IN ('爆', '大爆'), false) AS final_hit,
    a.blue_word,
    a.first_found_at AS first_found_at_bj,
    date_trunc('week', a.first_found_at)::date AS found_week,
    (s.publish_time + interval '8 hours')::date AS publish_bj_date,
    a.first_found_at::date - (s.publish_time + interval '8 hours')::date AS days_after_publish,
    a.first_found_at::date < (s.publish_time + interval '8 hours')::date AS found_before_publish,
    a.tier_then,
    a.tier_then IN ('爆贴', '大爆') AS hit_then,
    a.times_found,
    coalesce(a.blue_word = ANY (s.hit_blue_keywords), false) AS in_hit_now,
    a.first_found_at = min(a.first_found_at) OVER (PARTITION BY a.note_id) AS is_note_first,
    (s.publish_time + interval '8 hours')::date < DATE '2026-10-23' AS note_pub_before_col
FROM agg a
JOIN src s ON s.note_id = a.note_id;

COMMENT ON VIEW truth_vault.v_blue_word_hits IS
    'D-169 ⑤: 每篇帖每个蓝词第一次被巡查找到的时刻 (从 raw_extra「蓝词来源」拆, 顶层空才看 _undeclared)、那时发了几天、那时的档。'
    '时间戳是北京时间, 不再加 8 小时; 发布日 = (publish_time + 8h)::date; 天数可以是负数 (publish_time 有问题, found_before_publish 标出)。'
    'linkcheck 在「蓝词字段」空着时每轮扫、扫到词的那一轮就停 (那一轮的新词一次全记, 时间一样), 之后只在升到 爆贴 / 大爆 时各复扫一次: '
    '一篇的几个词大多同一轮找到, is_note_first = false 不等于复扫时找到; 数的是扫描事件, 不是搜索变化。'
    '10-23 之前发的帖左截断 (note_pub_before_col)。复扫行不出行; 认不出的行看 verify #115。不输出原文、昵称、摘录。'
    '蓝词里可能有竞品名 (I-26): 只给 service_role, 不给 anon / authenticated。';

CREATE OR REPLACE VIEW truth_vault.v_blue_word_hits_weekly AS
SELECT
    h.project_id, h.found_week,
    count(DISTINCT h.note_id) FILTER (WHERE h.is_note_first)::int                  AS notes_first_hit,
    count(DISTINCT h.note_id)::int                                                AS notes_with_new_word,
    count(*)::int                                                                 AS new_note_words,
    count(*) FILTER (WHERE h.in_hit_now)::int                                     AS new_note_words_in_hit_now,
    count(*) FILTER (WHERE h.hit_then)::int                                       AS found_while_hit,
    count(*) FILTER (WHERE NOT h.hit_then AND h.final_hit)::int                   AS found_before_hit,
    count(*) FILTER (WHERE h.found_before_publish)::int                           AS found_before_publish
FROM truth_vault.v_blue_word_hits h
GROUP BY h.project_id, h.found_week;

COMMENT ON VIEW truth_vault.v_blue_word_hits_weekly IS
    'D-169 ⑤: 每个项目每周 (周一开始, 北京时间) 新找到蓝词的篇数和 (篇, 词) 个数, 读 v_blue_word_hits。'
    'notes_first_hit 按篇最早的词算 (一篇只算一次); 词全算, 今天还在 hit_blue_keywords 里的单列 new_note_words_in_hit_now。'
    '数的是 linkcheck 的扫描事件 (扫到词的那一轮就停, 爆贴 / 大爆 时各复扫一次), 不是搜索变化; 10-23 之前发的帖左截断。只给 service_role。';

REVOKE ALL ON truth_vault.v_blue_word_hits FROM PUBLIC;
REVOKE ALL ON truth_vault.v_blue_word_hits FROM anon, authenticated;
GRANT SELECT ON truth_vault.v_blue_word_hits TO service_role;
REVOKE ALL ON truth_vault.v_blue_word_hits_weekly FROM PUBLIC;
REVOKE ALL ON truth_vault.v_blue_word_hits_weekly FROM anon, authenticated;
GRANT SELECT ON truth_vault.v_blue_word_hits_weekly TO service_role;

-- 回读 (只有计数)。拆行和复扫的认法与视图、verify #115 一字不差。
WITH cells AS (
    SELECT coalesce(nullif(nullif(nullif(n.raw_extra -> '蓝词来源', 'null'::jsonb), '""'::jsonb), '[]'::jsonb),
                    n.raw_extra -> '_undeclared' -> '蓝词来源') AS cell
    FROM truth_vault.notes n
    WHERE (n.raw_extra ? '蓝词来源' OR n.raw_extra -> '_undeclared' ? '蓝词来源')
      AND COALESCE(n.data_quality_flags ->> 'synthetic', 'false') <> 'true'
),
lines AS (
    SELECT btrim(l.line, E' \t\r') AS line
    FROM cells c
    CROSS JOIN LATERAL regexp_split_to_table(
        CASE jsonb_typeof(c.cell) WHEN 'string' THEN c.cell #>> '{}' ELSE c.cell::text END, E'\n') AS l(line)
    WHERE c.cell IS NOT NULL
),
lc AS (
    SELECT count(*) FILTER (WHERE line <> '') AS total_lines,
           count(*) FILTER (WHERE line ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2} 【[^】]+】复扫：') AS rescan_lines
    FROM lines
),
v AS (
    SELECT count(*) AS rows_total, count(DISTINCT note_id) AS notes_in_view, coalesce(sum(times_found), 0) AS found_lines,
           count(*) FILTER (WHERE days_after_publish < 0) AS negative_days_rows,
           count(DISTINCT note_id) FILTER (WHERE days_after_publish < 0) AS negative_days_notes,
           count(*) FILTER (WHERE hit_then) AS found_while_hit,
           count(*) FILTER (WHERE NOT hit_then AND final_hit) AS found_before_final_hit
    FROM truth_vault.v_blue_word_hits
)
SELECT (SELECT count(*) FROM cells WHERE cell IS NOT NULL)                   AS notes_with_cell,
       lc.total_lines, lc.rescan_lines,
       lc.total_lines - v.found_lines - lc.rescan_lines                       AS unparsed_lines,
       v.rows_total, v.notes_in_view, v.negative_days_rows, v.negative_days_notes,
       v.found_while_hit, v.found_before_final_hit,
       (SELECT count(*) FROM truth_vault.v_blue_word_hits_weekly)             AS weekly_rows,
       has_table_privilege('anon', 'truth_vault.v_blue_word_hits', 'SELECT')                 AS anon_can_read,
       has_table_privilege('authenticated', 'truth_vault.v_blue_word_hits', 'SELECT')        AS authenticated_can_read,
       has_table_privilege('anon', 'truth_vault.v_blue_word_hits_weekly', 'SELECT')          AS anon_can_read_weekly,
       has_table_privilege('authenticated', 'truth_vault.v_blue_word_hits_weekly', 'SELECT') AS authenticated_can_read_weekly
FROM lc, v;
