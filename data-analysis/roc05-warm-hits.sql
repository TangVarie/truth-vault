-- ROC-05 读数（只读、0 元）：馆员夜间预热写进缓存的行，后来被写作台真实借卡命中多少，按 W-62 组拆开。
-- 12-28 当天在生产只读跑（OPEN-ITEMS §0「12-28 周一」那一行）；之前跑也行，只是看形状。
-- 四段各自独立，一段一段跑。只出计数、北京日期、项目代号（project_id 前 8 位），不出卡、不出 brief、不出版本串原文。
-- 每晚预热那一步自己打的 cached / skipped 不在库里，在 daily-sync（workflow 280682639）的公开日志里。取法（只读）：
--   for id in $(gh api "repos/TangVarie/truth-vault/actions/workflows/280682639/runs?per_page=30&created=%3E%3D2026-12-19" --jq '.workflow_runs[].id'); do
--     for jid in $(gh api repos/TangVarie/truth-vault/actions/runs/$id/jobs --jq '.jobs[].id'); do
--       gh api repos/TangVarie/truth-vault/actions/jobs/$jid/logs | grep -o 'active_projects=[0-9].*' | head -1 | sed "s/^/run $id: /"; done; done
--   真付钱的预热 = succeeded − skipped − cached，几晚加起来应等于 ① 的 warm_rows（12-21 试跑：9 + 0 + 7 = 16，对上）。
--
-- 口径（D-236 第 5 条、D-237；按 W-62 组拆开、第 ④ 段是 12-21 写这份文件时加的，量法本身没改）：
--   预热行  = consumer = 'deskcore'、select_ms 为空、created_at ≥ 起算点。librarian/core.py 写缓存只有 _cached_or_select 两处：
--            真实冷选一定带 select_ms、写入就刷 last_hit_at；预热（warm=True）两样都不带。所以起算点之后 select_ms 为空的就是预热写的。
--   被真实命中 = last_hit_at 有值、且不早于 created_at。get_cache 只有真实借阅（touch=True）刷 last_hit_at，预热命中不刷。
--            一行预热最多省一次付费选卡（没有它，第一次真实借卡冷选写一行，后面的本来就命中那一行），
--            所以省下的付费选卡 = 被命中过的预热行数，这个总数和组无关。
--   W-62 组 = 写作台定组那一刻的北京日单双号（aw deskcore/core.py learned_group；预热只跑接了 TV 的项目，不会是 unmapped）：
--            单号 give：卡交给写手，命中既省钱又让写手那一次不用等冷选；
--            双号 withhold：选卡照常在后台跑、budget 0，交出去的是空的（D-188），命中只算省了一次付费选卡，不算帮写手提速。
--   省下的那一次算在【第一次】真实命中头上，可 last_hit_at 每命中一次就盖掉一次，只留最近一次（Codex on TangVarie/truth-vault#451）。
--            第一次命中落在 [created_at, last_hit_at] 里。首次命中的组这样定（first_hit_g）：
--              窗口里写作台留痕（autowriter.batch_metrics，meta.mode = 'tool_call'）记下的同项目借卡只有一个组 → 就是它；
--              窗口里一次留痕都没有、但整个窗口在同一个北京日里 → 那天的组；
--              其余（窗口里两组都有借卡，或者跨日又没留痕）→ unknown，报告里单列，不分给哪一组。
--            off（开关关着）、unmapped 照留痕原样记，算进「别的组」。最近一次命中的组另外列在 ② 里，只作参考，不拿来分省下的那一次。
--   作废过的行不算确认命中（Codex on TangVarie/truth-vault#451）：backfill-features 手动带 reannotate 重抽 primary 答案后，
--            prune_delivery 把版本串带 :dl 的行 selected 清成空、行和 last_hit_at 留着（D-116、D-126）。之后真实借阅 get_cache
--            照样刷 last_hit_at，拿到的却是空（等于没命中）；重选要是降级、没写回，这一行就一直是 select_ms 空 + last_hit_at 有值。
--            所以 selected 为空的行不算进 hit_rows，① 单列 hit_cleared，② 标 selected_cleared。清空那一刻库里没记：
--            只有清空之前的那次借阅是真命中 —— latest_hit_at 早于那次 backfill-features「清掉带规律命中的馆员缓存」那一步完成的时间，
--            这一行才补算成省下一次（组照 ② 的 first_hit_g）；晚于它的不算。那一步的时间（只读；步骤没跑是 skipped）：
--              for id in $(gh api "repos/TangVarie/truth-vault/actions/workflows/backfill-features.yml/runs?per_page=30&created=%3E%3D2026-12-19" --jq '.workflow_runs[].id'); do
--                gh api repos/TangVarie/truth-vault/actions/runs/$id/jobs --jq '.jobs[].steps[] | select(.name | test("清掉带规律命中")) | "\(.conclusion) \(.completed_at)"' | sed "s/^/run $id: /"; done
--            backfill-features 只能手动触发，起算以来到 12-21 没跑过（最近一次 12-05），这一类到那天为止是 0。
--   起算点 = 修好后的第一晚 12-19 夜跑（预热那一步 02:34–02:36 UTC，D-237「12-19 补」）。12-17、12-18 两晚预热没跑成，不算。
--   时间：缓存表两列是 naive UTC（librarian/clients.py iso_now），batch_metrics.created_at 带时区；北京日期 = UTC + 8 小时。
--   缓存行 30 天才按 TTL 清（daily-sync prune_librarian_cache --ttl-days 30），12-19 起写的行 2027-01-18 前都还在。


-- ① 总数：几行预热、几晚、几个项目、被命中过几行（= 省下几次付费选卡），按首次命中的组拆开；作废过的另列，不算进 hit_rows
WITH p AS (SELECT timestamp '2026-12-19 02:00' AS t0),
w AS (
    SELECT c.project_id, c.created_at,
           CASE WHEN c.last_hit_at >= c.created_at THEN c.last_hit_at END AS hit_at,
           c.last_hit_at < c.created_at AS hit_before_write,
           c.selected IS NULL AS cleared               -- 被 prune_delivery 作废过（见文件头）
    FROM truth_vault.flywheel_librarian_cache c, p
    WHERE c.consumer = 'deskcore' AND c.select_ms IS NULL AND c.created_at >= p.t0
),
calls AS (
    SELECT m.project_id::text AS project_id, m.meta->'w62'->>'g' AS g,
           to_timestamp(COALESCE((m.meta->>'w62_at')::bigint, (m.meta->>'called_at')::bigint)) AT TIME ZONE 'UTC' AS g_at
    FROM autowriter.batch_metrics m, p
    WHERE m.meta->>'mode' = 'tool_call' AND m.meta->>'tool' IN ('open_project', 'borrow_lessons')
      AND m.created_at >= (p.t0 AT TIME ZONE 'UTC') AND m.meta->'w62'->>'g' IS NOT NULL
),
f AS (
    SELECT h.*,
           CASE WHEN cardinality(h.groups_in_window) = 1 THEN h.groups_in_window[1]
                WHEN h.groups_in_window IS NULL
                     AND (h.created_at + interval '8 hours')::date = (h.hit_at + interval '8 hours')::date
                  THEN CASE WHEN extract(day FROM h.hit_at + interval '8 hours')::int % 2 = 1 THEN 'give' ELSE 'withhold' END
                ELSE 'unknown' END AS first_hit_g
    FROM (
        SELECT w.*,
               (SELECT array_agg(DISTINCT c.g ORDER BY c.g) FROM calls c
                 WHERE c.project_id = w.project_id
                   AND c.g_at BETWEEN w.created_at AND w.hit_at + interval '10 seconds') AS groups_in_window
        FROM w WHERE w.hit_at IS NOT NULL AND NOT w.cleared
    ) h
)
SELECT (SELECT count(*) FROM w)                                              AS warm_rows,
       (SELECT count(DISTINCT (created_at + interval '8 hours')::date) FROM w) AS warm_nights,
       (SELECT count(DISTINCT project_id) FROM w)                            AS projects,
       count(*)                                                              AS hit_rows,
       count(*) FILTER (WHERE first_hit_g = 'give')                          AS hit_first_give,
       count(*) FILTER (WHERE first_hit_g = 'withhold')                      AS hit_first_withhold,
       count(*) FILTER (WHERE first_hit_g NOT IN ('give', 'withhold', 'unknown')) AS hit_first_other,
       count(*) FILTER (WHERE first_hit_g = 'unknown')                       AS hit_first_unknown,
       (SELECT count(*) FROM w WHERE cleared)                                AS cleared_rows,      -- 作废过的预热行
       (SELECT count(*) FROM w WHERE cleared AND hit_at IS NOT NULL)          AS hit_cleared,       -- 其中有借阅时间的：按文件头和 ② 一行行核，补算的只算清空之前那次
       (SELECT count(*) FROM w WHERE hit_before_write)                       AS hit_before_write   -- 应为 0；不是 0 见文件尾「怪行」
FROM f;


-- ② 每一行被命中过的预热行：哪天预热、首次命中窗口里留痕记的组、首次命中的组；
--    最近一次命中的时刻、按日子推的组、对上的那次借卡（留痕记的组、工具、交出去的结局）—— 最近一次那几列只作参考。
--    selected_cleared = true 的是作废过的行（① 的 hit_cleared），不算确认命中；按文件头的办法拿 latest_hit_at 和清空时间比，
--    早于清空的才补算，那时 latest_st 应是交了卡（ok / no_match），不是 timeout、degraded 这类没拿到的结局
WITH p AS (SELECT timestamp '2026-12-19 02:00' AS t0),
w AS (
    SELECT c.project_id, c.created_at, c.last_hit_at AS hit_at, c.selected IS NULL AS selected_cleared
    FROM truth_vault.flywheel_librarian_cache c, p
    WHERE c.consumer = 'deskcore' AND c.select_ms IS NULL AND c.created_at >= p.t0
      AND c.last_hit_at >= c.created_at
),
calls AS (
    SELECT m.project_id::text AS project_id, m.meta->>'tool' AS tool,
           m.meta->'w62'->>'g' AS g, m.meta->'lessons'->>'st' AS st,
           to_timestamp(COALESCE((m.meta->>'w62_at')::bigint, (m.meta->>'called_at')::bigint)) AT TIME ZONE 'UTC' AS g_at
    FROM autowriter.batch_metrics m, p
    WHERE m.meta->>'mode' = 'tool_call' AND m.meta->>'tool' IN ('open_project', 'borrow_lessons')
      AND m.created_at >= (p.t0 AT TIME ZONE 'UTC')
),
h AS (
    SELECT w.*,
           (SELECT array_agg(DISTINCT c.g ORDER BY c.g) FROM calls c
             WHERE c.project_id = w.project_id AND c.g IS NOT NULL
               AND c.g_at BETWEEN w.created_at AND w.hit_at + interval '10 seconds') AS groups_in_window
    FROM w
)
SELECT left(h.project_id, 8)                                          AS project8,
       h.selected_cleared,
       (h.created_at + interval '8 hours')::date                       AS warm_day_cn,
       array_to_string(h.groups_in_window, '+')                        AS groups_in_window,
       CASE WHEN cardinality(h.groups_in_window) = 1 THEN h.groups_in_window[1]
            WHEN h.groups_in_window IS NULL
                 AND (h.created_at + interval '8 hours')::date = (h.hit_at + interval '8 hours')::date
              THEN CASE WHEN extract(day FROM h.hit_at + interval '8 hours')::int % 2 = 1 THEN 'give' ELSE 'withhold' END
            ELSE 'unknown' END                                         AS first_hit_g,
       to_char(h.hit_at + interval '8 hours', 'YYYY-MM-DD HH24:MI')    AS latest_hit_at_cn,
       round((extract(epoch FROM h.hit_at - h.created_at) / 3600)::numeric, 1) AS latest_hours_after_warm,
       CASE WHEN extract(day FROM h.hit_at + interval '8 hours')::int % 2 = 1 THEN 'give' ELSE 'withhold' END AS latest_g_by_day,
       c.g AS latest_g_logged, c.tool AS latest_tool, c.st AS latest_st
FROM h
LEFT JOIN LATERAL (
    -- 定组在前、去 TV 选卡命中在后，隔不了几秒；往前最多找 2 分钟，先取命中之前最近的那次；
    -- 之前没有才取之后 10 秒内的（两台机器的时钟差）。不能只按「离得最近」取：12-21 拿真实冷选行试过，
    -- 紧跟着的下一次 borrow_lessons 会比真正发起的那次 open_project 离得更近
    SELECT * FROM calls c
    WHERE c.project_id = h.project_id
      AND c.g_at BETWEEN h.hit_at - interval '120 seconds' AND h.hit_at + interval '10 seconds'
    ORDER BY c.g_at > h.hit_at, abs(extract(epoch FROM h.hit_at - c.g_at))
    LIMIT 1
) c ON true
ORDER BY h.hit_at;


-- ③ 分母：起算点以来写作台每个北京日、每组的真实借卡次数（open_project + borrow_lessons），以及其中有几次落在有预热的项目上
WITH p AS (SELECT timestamp '2026-12-19 02:00' AS t0),
warmed AS (
    SELECT DISTINCT c.project_id
    FROM truth_vault.flywheel_librarian_cache c, p
    WHERE c.consumer = 'deskcore' AND c.select_ms IS NULL AND c.created_at >= p.t0
),
calls AS (
    SELECT m.project_id::text AS project_id, m.meta->>'tool' AS tool, m.meta->'w62'->>'g' AS g,
           (to_timestamp(COALESCE((m.meta->>'w62_at')::bigint, (m.meta->>'called_at')::bigint)) AT TIME ZONE 'Asia/Shanghai')::date AS day_cn
    FROM autowriter.batch_metrics m, p
    WHERE m.meta->>'mode' = 'tool_call' AND m.meta->>'tool' IN ('open_project', 'borrow_lessons')
      AND m.created_at >= (p.t0 AT TIME ZONE 'UTC')
)
SELECT day_cn,
       CASE WHEN extract(day FROM day_cn)::int % 2 = 1 THEN 'give' ELSE 'withhold' END AS g_by_day,
       COALESCE(g, '(没记)')                                        AS g_logged,
       count(*)                                                    AS borrow_calls,
       count(*) FILTER (WHERE tool = 'open_project')               AS open_project,
       count(*) FILTER (WHERE tool = 'borrow_lessons')             AS borrow_lessons,
       count(*) FILTER (WHERE project_id IN (SELECT project_id FROM warmed)) AS on_warmed_projects,
       count(DISTINCT project_id)                                  AS projects
FROM calls
GROUP BY day_cn, g
ORDER BY day_cn, g;


-- ④ 没命中的为什么没命中：起算点以来写作台每一行真实冷选（select_ms 有值），拿同一项目在它之前最近的那一行预热比
--   1  同 brief 同版本  ：本该命中，要查（不该出现）；
--   3  探索臂          ：版本串带 :explore，和规律臂的预热行永远对不上（D-116）。brief_digest 不含 explore，
--                        空 delta 的探索臂借卡 brief 和预热一样、只差版本串，所以先认探索臂、再认 2（Codex on TangVarie/truth-vault#451）；
--   2  同 brief 版本不同：规律臂空 delta 借了，但版本串对不上 —— 预热白跑的那一种。shelf / dl / ext / ct 哪一段不同另列；
--   4a brief 不同、项目设置没改：前后两晚的预热行 brief 一样。预热的 brief 只由项目那几栏拼成（build_warm_brief，delta 全空），
--                        前后两晚一样 = 这段时间项目设置没改（改了又改回来的不算），那么 brief 不同只能是这一次带了 delta；
--   4b brief 不同、分不开：还没有下一晚的预热行（下一晚命中自己没写新行、或者还没到），或者前后两晚 brief 不同（项目设置改过）。
--                        brief_digest 含项目名、定位、语气、执行要求、战术、校准笔记（_BRIEF_DIGEST_KEYS），项目设置一改，
--                        空 delta 借卡的 brief 也和预热对不上，所以这一类不能当成「带了 delta」（Codex on TangVarie/truth-vault#451）；
--   5  之前没有预热行  ：那时这个项目还没被预热过。
--   版本串的段（librarian/core.py library_version）：{卡数}:{最新策展时间}:{月份}:{卡摘要}[:{闸二轮次}][:dl..][:explore][:ext..][:ct..]
--   shelf = 去掉 :dl / :explore / :ext / :ct 之后剩下的书架那几段。
WITH p AS (SELECT timestamp '2026-12-19 02:00' AS t0),
w AS (
    SELECT c.project_id, c.created_at, c.brief_digest, c.library_version
    FROM truth_vault.flywheel_librarian_cache c, p
    WHERE c.consumer = 'deskcore' AND c.select_ms IS NULL AND c.created_at >= p.t0
),
r AS (
    SELECT c.project_id, c.created_at, c.brief_digest, c.library_version
    FROM truth_vault.flywheel_librarian_cache c, p
    WHERE c.consumer = 'deskcore' AND c.select_ms IS NOT NULL AND c.created_at >= p.t0
),
pair AS (
    SELECT r.project_id, r.created_at AS r_at, pw.created_at AS w_at,
           r.library_version LIKE '%:explore%'                  AS r_explore,
           r.brief_digest = pw.brief_digest                     AS same_brief,
           nw.brief_digest = pw.brief_digest                    AS project_unchanged,   -- 没有下一晚的预热行时是 NULL
           r.library_version = pw.library_version               AS same_version,
           regexp_replace(r.library_version, ':(dl|explore|ext|ct).*$', '')
             = regexp_replace(pw.library_version, ':(dl|explore|ext|ct).*$', '') AS same_shelf,
           substring(r.library_version FROM ':dl([^:]*)')  IS NOT DISTINCT FROM substring(pw.library_version FROM ':dl([^:]*)')  AS same_dl,
           substring(r.library_version FROM ':ext([^:]*)') IS NOT DISTINCT FROM substring(pw.library_version FROM ':ext([^:]*)') AS same_ext,
           substring(r.library_version FROM ':(ct[^:]*)')  IS NOT DISTINCT FROM substring(pw.library_version FROM ':(ct[^:]*)')  AS same_ct
    FROM r
    LEFT JOIN LATERAL (
        SELECT * FROM w
        WHERE w.project_id = r.project_id AND w.created_at <= r.created_at
        ORDER BY w.created_at DESC
        LIMIT 1
    ) pw ON true
    LEFT JOIN LATERAL (
        SELECT * FROM w
        WHERE w.project_id = r.project_id AND w.created_at > r.created_at
        ORDER BY w.created_at
        LIMIT 1
    ) nw ON true
),
k AS (
    SELECT pair.*,
           CASE WHEN w_at IS NULL                  THEN '5 之前没有预热行'
                WHEN same_brief AND same_version   THEN '1 同 brief 同版本（本该命中，要查）'
                WHEN r_explore                     THEN '3 探索臂'
                WHEN same_brief                    THEN '2 同 brief 版本不同（规律臂空 delta 借了，版本对不上）'
                WHEN project_unchanged             THEN '4a brief 不同、前后两晚预热一样（带了 delta）'
                ELSE                                    '4b brief 不同、分不开（带了 delta 或项目设置改过）' END AS kind
    FROM pair
)
SELECT kind,
       CASE WHEN extract(day FROM r_at + interval '8 hours')::int % 2 = 1 THEN 'give' ELSE 'withhold' END AS g_by_day,
       count(*)                                                    AS real_cold_rows,
       count(DISTINCT project_id)                                  AS projects,
       count(*) FILTER (WHERE kind LIKE '2 %' AND NOT same_shelf)  AS v_shelf_diff,
       count(*) FILTER (WHERE kind LIKE '2 %' AND NOT same_dl)     AS v_dl_diff,
       count(*) FILTER (WHERE kind LIKE '2 %' AND NOT same_ext)    AS v_ext_diff,
       count(*) FILTER (WHERE kind LIKE '2 %' AND NOT same_ct)     AS v_ct_diff,
       round(avg(extract(epoch FROM r_at - w_at) / 3600)::numeric, 1) AS avg_hours_after_warm
FROM k
GROUP BY 1, 2
ORDER BY 1, 2;

-- 怪行：① 的 hit_before_write 不是 0，是同一个键被预热重写过：作废过的行（见文件头）下一晚预热拿到空、重选一次按 cache_key 覆盖，
-- created_at 换成预热那一刻，last_hit_at 留着原来的（put_cache 的 touch=False 不带它，D-235）。原来那次借阅可能是清空之前的真命中，
-- 也可能是清空之后落空的那次，和 hit_cleared 一样拿 last_hit_at 和清空时间比：早于清空的补算，晚于的不算。没核之前一律不算命中。
