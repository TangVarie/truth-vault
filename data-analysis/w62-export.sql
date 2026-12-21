-- W-62 读数要用的数（只读、0 元），喂给 data-analysis/w62_flip.py。口径照 data-analysis/w62-prereg-2026-12-21.md（D-249）。
-- 每段各自独立，一段一段跑；每段回一行一个 JSON 数组，原样存成文件给脚本读。只出计数、北京日期、项目代号（project_id 前 8 位）。
--
-- 为什么不直接用 aw `python -m deskcore.cli lesson-exposure --json`：
--   · ③ 主指标是「每篇帖第一次 score_comments 的字数中位，取平均」（预登记 §3），周报那一列 len_med 是这些中位的中位，
--     还原不出平均；这里给 lm_sum / lm_n，脚本自己除。
--   · ② 交到手（预登记 §5）要「带了卡或规律」的批次数，周报的 give_with_cards 只数卡。
--   · 上线前那段（预登记 §7）周报不分组（那时的批次都是 before）。
--   · 那条命令要写作台的库密钥；这几段只要只读 SQL。
-- 归组和取数一条条照 aw deskcore/exposurereport.py 的 w62()（W62_REPORT_REV = 1）和 deskcore/store.py 那几个 report_*（12-21 的
-- aw 默认分支），按项目算（同 --project 一个项目一个项目跑）。哪一行对着哪一句，注释里写了。12-21 在本地 PG16 上拿一份造出来的
-- 数据对过：同一份数据，这几段的结果和 w62() 逐天一致（对法见 PR）。
--
-- 剔哪些（预登记 §4）：
--   · 只要和那天单双号对得上的那一类：单号天的 give、双号天的 withhold（cls = pg）。mixed / off / unknown / before / unmapped 不出，
--     各几批在 ⑤ 里数。
--   · 项目接上 TV 的那一天整天剔掉，从下一个整北京日起才进（d > conn_d）；没接 TV 的项目整个不出。
--   · 01-01、02-01 这种单号接单号的日子这里照出，主分析里脚本剔（--keep-boundary 加回，敏感性第 1b 条）。
--
-- 改窗口：只改每段开头 p 那一行。正式窗口 2026-12-14 ～ 2027-02-07；③ 早看 2026-12-14 ～ 2026-12-27；上线前那段（④）2026-10-19 ～ 2026-12-06。
-- 读窗口的 ②③ 就是读结果：② 02-08 才读，③ 12-28 才读早看。在那之前只许跑 ④ 和 ⑤，或者把 ②③ 包一层只数几行（见文件末尾）。


-- ② 稿子（正式窗口）：项目 × 北京日（批次建的那天），那天和单双号对得上的那一类批次的人改了多少，和交到手的批次数。
--   pairs / changed / ops：exposurereport.w62 里 edits[cls]（当前 DIFF_REV；一版对上两条笔记只取 note_id 排第一的那条，同 store.report_edit_diffs）。
--   rb_n / rb_x：那一类批次几批 / 其中 lesson_exposure 的 cards 或 patterns 至少一样不空的几批（预登记 §5；双号天的 rb_x 就是「漏了」）。
--   nb：那天这个项目所有写作台批次（不分类，敏感性第 6 条看前一天写没写稿用）。
WITH p AS (SELECT date '2026-12-14' AS since_d, date '2027-02-07' AS until_d, 2 AS diff_rev),
w AS (SELECT since_d, until_d, diff_rev,
             since_d::timestamp AT TIME ZONE 'Asia/Shanghai' AS since_ts,
             (until_d + 1)::timestamp AT TIME ZONE 'Asia/Shanghai' AS until_ts FROM p),
conn AS (SELECT project_id, min((created_at AT TIME ZONE 'Asia/Shanghai')::date) AS conn_d
         FROM autowriter.tv_project_map WHERE project_id IS NOT NULL GROUP BY project_id),
-- store.report_exposure_batches：source = deskcore、不是 record_edit 转正的；params 里没有 lesson_exposure 这个键 = before
b AS (SELECT b.id, b.project_id, (b.created_at AT TIME ZONE 'Asia/Shanghai')::date AS d,
             b.params -> 'lesson_exposure' AS exp
      FROM autowriter.batches b, w
      WHERE b.params ->> 'source' = 'deskcore'
        AND (b.params -> 'via') IS DISTINCT FROM '"record_edit"'::jsonb
        AND b.created_at >= w.since_ts AND b.created_at < w.until_ts),
-- exposurereport.batch_class
bc AS (SELECT b.*,
              CASE WHEN exp IS NULL THEN 'before'
                   WHEN jsonb_typeof(exp) IS DISTINCT FROM 'object' THEN 'unknown'
                   WHEN jsonb_typeof(exp -> 'holdout') IS DISTINCT FROM 'object' THEN 'before'
                   WHEN exp -> 'holdout' -> 'mixed' = 'true'::jsonb THEN 'mixed'
                   WHEN exp -> 'holdout' -> 'group' = ANY (ARRAY['"give"', '"withhold"', '"off"', '"unmapped"']::jsonb[])
                        THEN exp -> 'holdout' ->> 'group'
                   ELSE 'unknown' END AS cls,
              CASE WHEN extract(day FROM d)::int % 2 = 1 THEN 'give' ELSE 'withhold' END AS pg
       FROM b),
-- store.report_batch_versions：每个 item 的全部版本
v AS (SELECT bc.project_id, bc.d, ver.id AS vid
      FROM bc JOIN autowriter.items i ON i.batch_id = bc.id JOIN autowriter.versions ver ON ver.item_id = i.id
      WHERE bc.cls = bc.pg),
e AS (SELECT DISTINCT ON (t.version_id) t.version_id, t.diff_rev, t.changed, t.removed_count, t.added_count, t.edited_count
      FROM autowriter.tv_edit_diffs t WHERE t.version_id IN (SELECT vid FROM v)
      ORDER BY t.version_id, t.note_id),
ed AS (SELECT v.project_id, v.d, count(*) AS pairs, count(*) FILTER (WHERE e.changed IS TRUE) AS changed,
              sum(coalesce(e.removed_count, 0) + coalesce(e.added_count, 0) + coalesce(e.edited_count, 0)) AS ops
       FROM v JOIN e ON e.version_id = v.vid CROSS JOIN w WHERE e.diff_rev = w.diff_rev GROUP BY 1, 2),
rc AS (SELECT project_id, d, count(*) AS nb, count(*) FILTER (WHERE cls = pg) AS rb_n,
              count(*) FILTER (WHERE cls = pg AND (
                  (jsonb_typeof(exp -> 'cards') = 'array' AND jsonb_array_length(exp -> 'cards') > 0) OR
                  (jsonb_typeof(exp -> 'patterns') = 'array' AND jsonb_array_length(exp -> 'patterns') > 0))) AS rb_x
       FROM bc GROUP BY 1, 2)
SELECT json_agg(json_build_object('p', left(rc.project_id::text, 8), 'd', rc.d, 'nb', rc.nb, 'rb_n', rc.rb_n, 'rb_x', rc.rb_x,
                                  'pairs', coalesce(ed.pairs, 0), 'changed', coalesce(ed.changed, 0), 'ops', coalesce(ed.ops, 0))
                ORDER BY rc.project_id, rc.d) AS drafts
FROM rc JOIN conn ON conn.project_id = rc.project_id
LEFT JOIN ed ON ed.project_id = rc.project_id AND ed.d = rc.d
WHERE rc.d > conn.conn_d;


-- ②b check_rules（正式窗口，② 的次要指标）：项目 × 北京日（调用那一刻），那天的组是 give / withhold 时的调用次数和必须改条数。
--   调用那一刻：meta.w62_at，没有就 meta.called_at，都没有用 created_at（store._call_at）；库里先按 created_at 多读前 12 小时、后 1 小时
--   （store.report_tool_calls），再按那一刻筛。那天的组：exposurereport._day_group，凭据是那天这个项目的调用留痕 w62.g 和批次 holdout
--   （按借卡那天）；有 give / withhold / unmapped 就按单双号。没接 TV 那几次（w62.g = unmapped）不算（check_rules_unmapped）。
WITH p AS (SELECT date '2026-12-14' AS since_d, date '2027-02-07' AS until_d),
w AS (SELECT since_d, until_d,
             since_d::timestamp AT TIME ZONE 'Asia/Shanghai' AS since_ts,
             (until_d + 1)::timestamp AT TIME ZONE 'Asia/Shanghai' AS until_ts FROM p),
conn AS (SELECT project_id, min((created_at AT TIME ZONE 'Asia/Shanghai')::date) AS conn_d
         FROM autowriter.tv_project_map WHERE project_id IS NOT NULL GROUP BY project_id),
c AS (SELECT bm.id, bm.project_id, bm.created_at, bm.meta ->> 'tool' AS tool, bm.meta -> 'w62' AS w62, bm.meta -> 'rules' AS rules,
             coalesce(
               CASE WHEN jsonb_typeof(bm.meta -> 'w62_at') = 'number' AND bm.meta ->> 'w62_at' ~ '^[0-9]{1,11}$'
                    THEN CASE WHEN (bm.meta ->> 'w62_at')::bigint > 0 THEN to_timestamp((bm.meta ->> 'w62_at')::bigint) END END,
               CASE WHEN jsonb_typeof(bm.meta -> 'called_at') = 'number' AND bm.meta ->> 'called_at' ~ '^[0-9]{1,11}$'
                    THEN CASE WHEN (bm.meta ->> 'called_at')::bigint > 0 THEN to_timestamp((bm.meta ->> 'called_at')::bigint) END END,
               bm.created_at) AS at
      FROM autowriter.batch_metrics bm, w
      WHERE bm.meta ->> 'mode' = 'tool_call' AND bm.meta ->> 'tool' IN ('check_rules', 'comments_for', 'score_comments')
        AND bm.project_id IS NOT NULL
        AND bm.created_at >= w.since_ts AND bm.created_at < w.until_ts + interval '1 hour'),
cw AS (SELECT c.*, (c.at AT TIME ZONE 'Asia/Shanghai')::date AS d,
              CASE WHEN jsonb_typeof(c.w62) = 'object'
                        AND c.w62 -> 'g' = ANY (ARRAY['"give"', '"withhold"', '"off"', '"unmapped"']::jsonb[])
                   THEN c.w62 ->> 'g' END AS g
       FROM c, w WHERE c.at >= w.since_ts AND c.at < w.until_ts),
hb AS (SELECT b.project_id, (b.params -> 'lesson_exposure' -> 'holdout' ->> 'day')::date AS d,
              b.params -> 'lesson_exposure' -> 'holdout' ->> 'group' AS g
       FROM autowriter.batches b, w
       WHERE b.params ->> 'source' = 'deskcore' AND (b.params -> 'via') IS DISTINCT FROM '"record_edit"'::jsonb
         AND b.created_at >= w.since_ts AND b.created_at < w.until_ts
         AND jsonb_typeof(b.params -> 'lesson_exposure' -> 'holdout') = 'object'
         AND b.params -> 'lesson_exposure' -> 'holdout' -> 'group'
             = ANY (ARRAY['"give"', '"withhold"', '"off"', '"unmapped"']::jsonb[])
         AND b.params -> 'lesson_exposure' -> 'holdout' ->> 'day' ~ '^\s*[0-9]{4}-[0-9]{2}-[0-9]{2}\s*$'),
seen AS (SELECT project_id, d, bool_or(g IN ('give', 'withhold', 'unmapped')) AS on_, bool_or(g = 'off') AS off_
         FROM (SELECT project_id, d, g FROM cw WHERE g IS NOT NULL
               UNION ALL SELECT hb.project_id, hb.d, hb.g FROM hb, w WHERE hb.d BETWEEN w.since_d AND w.until_d) s
         GROUP BY 1, 2),
cr AS (SELECT cw.project_id, cw.d, count(*) AS calls,
              sum(CASE WHEN jsonb_typeof(cw.rules -> 'must_fix') = 'number' AND cw.rules ->> 'must_fix' ~ '^-?[0-9]+$'
                       THEN (cw.rules ->> 'must_fix')::bigint ELSE 0 END) AS must_fix
       FROM cw WHERE cw.tool = 'check_rules' AND jsonb_typeof(cw.rules) = 'object' AND cw.g IS DISTINCT FROM 'unmapped'
       GROUP BY 1, 2)
SELECT json_agg(json_build_object('p', left(cr.project_id::text, 8), 'd', cr.d, 'calls', cr.calls, 'must_fix', cr.must_fix)
                ORDER BY cr.project_id, cr.d) AS rules
FROM cr JOIN seen USING (project_id, d) JOIN conn ON conn.project_id = cr.project_id
WHERE seen.on_ AND cr.d > conn.conn_d;


-- ③ 评论（正式窗口；早看把 until_d 改成 2026-12-27）：项目 × 北京日，和单双号对得上的那一组里，每篇帖第一次 score_comments 的合计。
--   每篇帖第一次：同一项目、同一 post8 里调用那一刻最早的那次（一样早按写进库的先后）；那一刻要落在窗口里、要带 w62；
--   窗口开头之前（按 created_at）这个项目判过这篇的，整篇不进（store.report_scored_posts_before）。
--   归组：同一篇帖、那一刻之前 12 小时里最近那次带组的 comments_for 的组；没有就按它自己记的 w62.g；都没有不进（exposurereport.w62）。
--   lm_sum / lm_n：有字数中位的那几篇的中位加起来 / 几篇，脚本算平均（③ 主指标）。n / emoji / ask / style_fix / judged_n / passed_n 同周报。
--   cf_given / cf_total：那天 comments_for 读者数那一句「给了」的帖数 / 各种结局的帖数加起来（cf_posts，按帖去重；③ 的交到手比例）。
WITH p AS (SELECT date '2026-12-14' AS since_d, date '2027-02-07' AS until_d),
w AS (SELECT since_d, until_d,
             since_d::timestamp AT TIME ZONE 'Asia/Shanghai' AS since_ts,
             (until_d + 1)::timestamp AT TIME ZONE 'Asia/Shanghai' AS until_ts FROM p),
conn AS (SELECT project_id, min((created_at AT TIME ZONE 'Asia/Shanghai')::date) AS conn_d
         FROM autowriter.tv_project_map WHERE project_id IS NOT NULL GROUP BY project_id),
c AS (SELECT bm.id, bm.project_id, bm.created_at, bm.meta ->> 'tool' AS tool, bm.meta -> 'w62' AS w62, bm.meta -> 'comments' AS com,
             coalesce(
               CASE WHEN jsonb_typeof(bm.meta -> 'w62_at') = 'number' AND bm.meta ->> 'w62_at' ~ '^[0-9]{1,11}$'
                    THEN CASE WHEN (bm.meta ->> 'w62_at')::bigint > 0 THEN to_timestamp((bm.meta ->> 'w62_at')::bigint) END END,
               CASE WHEN jsonb_typeof(bm.meta -> 'called_at') = 'number' AND bm.meta ->> 'called_at' ~ '^[0-9]{1,11}$'
                    THEN CASE WHEN (bm.meta ->> 'called_at')::bigint > 0 THEN to_timestamp((bm.meta ->> 'called_at')::bigint) END END,
               bm.created_at) AS at
      FROM autowriter.batch_metrics bm, w
      WHERE bm.meta ->> 'mode' = 'tool_call' AND bm.meta ->> 'tool' IN ('check_rules', 'comments_for', 'score_comments')
        AND bm.project_id IS NOT NULL
        AND bm.created_at >= w.since_ts - interval '12 hours' AND bm.created_at < w.until_ts + interval '1 hour'),
cw AS (SELECT c.*, (c.at AT TIME ZONE 'Asia/Shanghai')::date AS d,
              CASE WHEN jsonb_typeof(c.w62) = 'object'
                        AND c.w62 -> 'g' = ANY (ARRAY['"give"', '"withhold"', '"off"', '"unmapped"']::jsonb[])
                   THEN c.w62 ->> 'g' END AS g,
              CASE WHEN jsonb_typeof(c.com) = 'object' AND jsonb_typeof(c.com -> 'post8') = 'string' AND c.com ->> 'post8' <> ''
                   THEN c.com ->> 'post8' END AS post8
       FROM c, w WHERE c.at >= w.since_ts - interval '12 hours' AND c.at < w.until_ts),
cf AS (SELECT * FROM cw WHERE tool = 'comments_for' AND jsonb_typeof(w62) = 'object'),
cfd AS (SELECT cf.project_id, cf.d,
               count(DISTINCT coalesce(cf.post8, 'row:' || cf.id::text)) FILTER (WHERE cf.w62 ->> 'rs' = 'given') AS cf_given,
               count(DISTINCT coalesce(cf.post8, 'row:' || cf.id::text)) FILTER (WHERE cf.w62 ->> 'rs' = 'withheld')
             + count(DISTINCT coalesce(cf.post8, 'row:' || cf.id::text)) FILTER (WHERE cf.w62 ->> 'rs' = 'cold')
             + count(DISTINCT coalesce(cf.post8, 'row:' || cf.id::text)) FILTER (WHERE cf.w62 ->> 'rs' = 'thin')
             + count(DISTINCT coalesce(cf.post8, 'row:' || cf.id::text)) FILTER (WHERE cf.w62 ->> 'rs' = 'off')
             + count(DISTINCT coalesce(cf.post8, 'row:' || cf.id::text)) FILTER (WHERE cf.w62 ->> 'rs' = 'given') AS cf_total
        FROM cf, w WHERE cf.d BETWEEN w.since_d AND w.until_d AND jsonb_typeof(cf.w62 -> 'rs') = 'string'
        GROUP BY 1, 2),
first AS (SELECT DISTINCT ON (project_id, post8) *
          FROM cw WHERE tool = 'score_comments' AND post8 IS NOT NULL
          ORDER BY project_id, post8, at, created_at, id),
fp AS (SELECT f.*,
              coalesce((SELECT x.g FROM cf x
                        WHERE x.project_id = f.project_id AND x.post8 = f.post8 AND x.g IS NOT NULL
                          AND x.at <= f.at AND f.at - x.at <= interval '12 hours'
                        ORDER BY x.at DESC, x.created_at, x.id LIMIT 1), f.g) AS grp
       FROM first f, w
       WHERE f.d BETWEEN w.since_d AND w.until_d AND jsonb_typeof(f.w62) = 'object'
         AND NOT EXISTS (SELECT 1 FROM autowriter.batch_metrics o
                         WHERE o.project_id = f.project_id AND o.meta ->> 'mode' = 'tool_call'
                           AND o.meta ->> 'tool' = 'score_comments' AND o.meta -> 'comments' ->> 'post8' = f.post8
                           AND o.created_at < w.since_ts)),
num AS (SELECT fp.project_id, fp.d, fp.grp,
               CASE WHEN jsonb_typeof(w62 -> 'n') = 'number' AND w62 ->> 'n' ~ '^-?[0-9]+$' THEN (w62 ->> 'n')::bigint ELSE 0 END AS n,
               CASE WHEN jsonb_typeof(w62 -> 'len_med') = 'number' AND w62 ->> 'len_med' ~ '^-?[0-9]+$'
                    THEN (w62 ->> 'len_med')::bigint END AS len_med,
               CASE WHEN jsonb_typeof(w62 -> 'emoji') = 'number' AND w62 ->> 'emoji' ~ '^-?[0-9]+$' THEN (w62 ->> 'emoji')::bigint ELSE 0 END AS emoji,
               CASE WHEN jsonb_typeof(w62 -> 'ask') = 'number' AND w62 ->> 'ask' ~ '^-?[0-9]+$' THEN (w62 ->> 'ask')::bigint ELSE 0 END AS ask,
               CASE WHEN jsonb_typeof(com -> 'passed_n') = 'number' AND com ->> 'passed_n' ~ '^-?[0-9]+$'
                    THEN (com ->> 'passed_n')::bigint END AS passed,
               CASE WHEN jsonb_typeof(com -> 'checks') = 'object' AND jsonb_typeof(com -> 'checks' -> 'style_fix') = 'number'
                         AND com -> 'checks' ->> 'style_fix' ~ '^-?[0-9]+$'
                    THEN (com -> 'checks' ->> 'style_fix')::bigint ELSE 0 END AS style_fix
        FROM fp
        WHERE fp.grp = CASE WHEN extract(day FROM fp.d)::int % 2 = 1 THEN 'give' ELSE 'withhold' END),
sd AS (SELECT project_id, d, count(*) AS posts, count(len_med) AS lm_n, coalesce(sum(len_med), 0) AS lm_sum,
              sum(n) AS n, sum(emoji) AS emoji, sum(ask) AS ask, sum(style_fix) AS style_fix,
              coalesce(sum(n) FILTER (WHERE passed IS NOT NULL), 0) AS judged_n, coalesce(sum(passed), 0) AS passed_n
       FROM num GROUP BY 1, 2)
SELECT json_agg(json_build_object('p', left(sd.project_id::text, 8), 'd', sd.d, 'posts', sd.posts, 'lm_n', sd.lm_n,
                                  'lm_sum', sd.lm_sum, 'n', sd.n, 'emoji', sd.emoji, 'ask', sd.ask, 'style_fix', sd.style_fix,
                                  'judged_n', sd.judged_n, 'passed_n', sd.passed_n,
                                  'cf_given', coalesce(cfd.cf_given, 0), 'cf_total', coalesce(cfd.cf_total, 0))
                ORDER BY sd.project_id, sd.d) AS comments
FROM sd JOIN conn ON conn.project_id = sd.project_id
LEFT JOIN cfd ON cfd.project_id = sd.project_id AND cfd.d = sd.d
WHERE sd.d > conn.conn_d;


-- ④ ② 的噪声底（上线前，预登记 §7）：北京 2026-10-19 ～ 2026-12-06，按批次建的那天的单双号分，不看类（那时都是 before）。
--   同 ② 的取法：写作台自己建的批次、每个 item 的全部版本、当前 DIFF_REV、一版只取一条。接 TV 那天和之前照样剔。随时可以跑。
WITH p AS (SELECT date '2026-10-19' AS since_d, date '2026-12-06' AS until_d, 2 AS diff_rev),
w AS (SELECT since_d, until_d, diff_rev,
             since_d::timestamp AT TIME ZONE 'Asia/Shanghai' AS since_ts,
             (until_d + 1)::timestamp AT TIME ZONE 'Asia/Shanghai' AS until_ts FROM p),
conn AS (SELECT project_id, min((created_at AT TIME ZONE 'Asia/Shanghai')::date) AS conn_d
         FROM autowriter.tv_project_map WHERE project_id IS NOT NULL GROUP BY project_id),
b AS (SELECT b.id, b.project_id, (b.created_at AT TIME ZONE 'Asia/Shanghai')::date AS d
      FROM autowriter.batches b, w
      WHERE b.params ->> 'source' = 'deskcore'
        AND (b.params -> 'via') IS DISTINCT FROM '"record_edit"'::jsonb
        AND b.created_at >= w.since_ts AND b.created_at < w.until_ts),
v AS (SELECT b.project_id, b.d, ver.id AS vid
      FROM b JOIN autowriter.items i ON i.batch_id = b.id JOIN autowriter.versions ver ON ver.item_id = i.id),
e AS (SELECT DISTINCT ON (t.version_id) t.version_id, t.diff_rev, t.changed, t.removed_count, t.added_count, t.edited_count
      FROM autowriter.tv_edit_diffs t WHERE t.version_id IN (SELECT vid FROM v)
      ORDER BY t.version_id, t.note_id),
ed AS (SELECT v.project_id, v.d, count(*) AS pairs, count(*) FILTER (WHERE e.changed IS TRUE) AS changed,
              sum(coalesce(e.removed_count, 0) + coalesce(e.added_count, 0) + coalesce(e.edited_count, 0)) AS ops
       FROM v JOIN e ON e.version_id = v.vid CROSS JOIN w WHERE e.diff_rev = w.diff_rev GROUP BY 1, 2),
nb AS (SELECT project_id, d, count(*) AS nb FROM b GROUP BY 1, 2)
SELECT json_agg(json_build_object('p', left(nb.project_id::text, 8), 'd', nb.d, 'nb', nb.nb,
                                  'pairs', coalesce(ed.pairs, 0), 'changed', coalesce(ed.changed, 0), 'ops', coalesce(ed.ops, 0))
                ORDER BY nb.project_id, nb.d) AS pre
FROM nb JOIN conn ON conn.project_id = nb.project_id
LEFT JOIN ed ON ed.project_id = nb.project_id AND ed.d = nb.d
WHERE nb.d > conn.conn_d;


-- ⑤ 过程数（不是结果，随时可以跑）：窗口里各类批次几批（预登记 §4「照报各几条」），和每个项目窗口开头之前 30 天的批次数
--   （敏感性第 7 条按这个切两半）。
WITH p AS (SELECT date '2026-12-14' AS since_d, date '2027-02-07' AS until_d),
w AS (SELECT since_d, until_d,
             since_d::timestamp AT TIME ZONE 'Asia/Shanghai' AS since_ts,
             (until_d + 1)::timestamp AT TIME ZONE 'Asia/Shanghai' AS until_ts FROM p),
b AS (SELECT b.project_id, b.created_at, b.params -> 'lesson_exposure' AS exp
      FROM autowriter.batches b, w
      WHERE b.params ->> 'source' = 'deskcore' AND (b.params -> 'via') IS DISTINCT FROM '"record_edit"'::jsonb
        AND b.created_at >= w.since_ts - interval '30 days' AND b.created_at < w.until_ts),
bc AS (SELECT b.*,
              CASE WHEN exp IS NULL THEN 'before'
                   WHEN jsonb_typeof(exp) IS DISTINCT FROM 'object' THEN 'unknown'
                   WHEN jsonb_typeof(exp -> 'holdout') IS DISTINCT FROM 'object' THEN 'before'
                   WHEN exp -> 'holdout' -> 'mixed' = 'true'::jsonb THEN 'mixed'
                   WHEN exp -> 'holdout' -> 'group' = ANY (ARRAY['"give"', '"withhold"', '"off"', '"unmapped"']::jsonb[])
                        THEN exp -> 'holdout' ->> 'group'
                   ELSE 'unknown' END AS cls
       FROM b)
SELECT json_build_object(
  'classes', (SELECT json_object_agg(cls, n) FROM (SELECT cls, count(*) AS n FROM bc, w WHERE bc.created_at >= w.since_ts GROUP BY 1) x),
  'volume',  (SELECT json_object_agg(p8, n) FROM (SELECT left(project_id::text, 8) AS p8, count(*) AS n FROM bc, w
                                                  WHERE bc.created_at < w.since_ts AND project_id IS NOT NULL GROUP BY 1) y)) AS process;


-- 读数那天之前只想确认 ②③ 跑得通、不看结果：把那一段最后的 SELECT json_agg(...) 换成 SELECT count(*) 就只回几行（项目 × 天的个数）。
