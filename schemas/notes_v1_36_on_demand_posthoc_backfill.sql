-- truth_vault v1.36 · 按需 B 族 5 个项目: 补上补跑本该写的 (I-40 / D-175) —— owner 在 SQL editor 跑, 一次跑完整个文件
-- ════════════════════════════════════════════════════════════════════
-- 为什么不补跑: I-40 原计划用 daily-sync.yml 带 project 补跑 6 个按需项目, 让 D-175 的两条规则生效。11-29 空跑时
--   NUC_phase1 / NRT_phase3 / NRT_phase2 / HXZ_FB / HXZ_QD 的飞书表回 TableIdNotFound (D-050 起就知道), 补跑不了,
--   数据只在库里。TXQ_phase1 表还在, 照常补跑, 不在本文件里。
-- 本文件在库里做补跑会做的事, 只动这 5 个项目, 别的键、别的列一个不碰:
--   (a)「起量后干预」(comment_maintained 这一块): 补跑写出来的这一块, 凡是库里留着格子能重算的, 和补跑一字不差。
--       data_quality_flags.comment_maintained = true、comment_maintained_routes 加上 起量后干预 (和原有的合并、去重、
--       按 Python sorted() 的码位序排)、comment_maintained_reason 写成同步对命中的格子写的那几句, 用 "; " 连
--       (原文和顺序见下面 1 节; 原来就有 reason 的, 按 "; " 切开去重、新的接在后面)。库里能重算的判据点有三个:
--       ③ raw_extra 的 爆帖控评置顶 / 爆帖置顶评论 (顶层是空 (null / "" / []) 就看 raw_extra._undeclared, 同同步的 _cm_cell)
--          里至少有一个「做过」的标签 (D-175 第 3 条);
--       ④ typed 列 pinned_comment 里至少有一个「做过」的标签 (同 ③);
--       ⑤「评论状态」(同 _cm_cell 取格子) str() 之后含 改评发布 / 二次评论 / 改评显示: 按这个顺序找, 第一个含的就是它、
--          不再往下找 (同 transform_row 的 break), reason 写「评论状态「<它>」= 起量后的二次干预」。
--       「做过」= _common.posthoc_done_labels: 按 [,，、;；换行] 切开、去掉首尾空白、去掉以「待」「等」开头或带「无法」的。
--       pinned_comment 是 TEXT, 先还原成同步当时判的那个值 (同 gate2_run.pinned_done_labels): 同步拿到的字符串多选是 list,
--       存进 TEXT 成了 JSON 串 ('["待置顶"]'; 这 5 个项目这一列非空的 125 篇全是这样, 全库 127 篇也全是), 解析回 list 再判。不还原、直接按串判的话,
--       '["待置顶"]' 不以「待」开头, NUC 会数成 82 / 0、NRT3 41 / 2 —— 待办全被当成做过。
--       ⑤ 的 str(): 字符串格就是它自己; 多选 / 富文本 / 对象 str() 成 Python 的 repr ("['正常发布', '改评显示']")。这三个词
--       全是可打印的非 ASCII 字符, repr 原样留着这种字符、加进去的引号 / 逗号 / 转义全是 ASCII, 所以「str() 里含这个词」
--       = 格子里某一个字符串 (值, 或对象的键, 哪一层都算) 含这个词 —— SQL 就这么找 (i40_status_hit)。富文本拆成两段
--       [{"text": "改评"}, {"text": "发布"}] 两边都不算含 (str() 里两段之间隔着 "'}, {'text': '"; 把各段拼起来再找就错了);
--       数字 / 布尔 str() 出来全是 ASCII, 永远不含。所以 ⑤ 没有认不了的形状; 这个等价的前提 (三个词全是可打印的
--       非 ASCII 字符) 由 check_on_demand_backfill.py §5 钉着, 有人往 _COMMENT_MAINTAINED_STATUS 里加 ASCII 的词就红。
--       ③ ④ 的格子里只有待办 / 做不成的 (待置顶、等解封后控评、素人退出无法回收 这类)、⑤ 又没命中, 什么都不写。
--       已经带着 起量后干预 的篇不碰。
--   (b) 素人编号 (D-175 第 1 条): raw_extra._comment_text_persona (旧键, 存的就是「随贴评论素人」那一格) 换成
--       raw_extra._commenter_codes 编号列表, 切法同 commenter_codes(): 按 [空白、,，;；/] 切开、去空、保持顺序去重,
--       数字存成字符串; 切完是空的就不写新键 (同步也不写)。旧键删掉。
-- reason 的顺序 = transform_row 里判据点的执行顺序: ① tier 源含「控评」→ ② 铺评工单列 (维护评论50条 / 维护评论) →
--   ⑥ 维护情况 → ③ 爆帖控评置顶、爆帖置顶评论 (_CM_POSTHOC_COLS 的顺序) → ④ pinned_comment → ⑤ 评论状态 → ⑦ 铺评减法;
--   各句 "; " 连, routes 取 sorted()。这 5 个项目库里只有 ③ ④ ⑤ 的格子, 所以写出来的顺序是 ③ ④ ⑤。
-- 补跑还会写、本文件【写不了】的 (已知的缺口; 库里没有判它们要的格子, 11-29 只读核过, 2,148 篇一格都没有):
--   ① 要飞书「状态」列的原串 (raw_extra._tier_source_raw), 库里没存; ② ⑥ ⑦ 要 维护评论50条 / 维护评论 / 维护情况,
--   这 5 张表没有这些列; synthetic 要 tier 源 / 笔记状态, paid_promoted 要 维护情况 / 关注情况 / tier 源 —— 都不在库里。
--   这 5 个项目的 data_quality_flags 今天全是 NULL, 从没被同步判过: synthetic / paid_promoted 照旧缺着 (= 不知道),
--   comment_maintained 里 ① ② ⑥ 那几路也只能当没命中。表哪天连上了, 照常补跑一次, 同步会整份重写这一块。
-- 生产 11-29 只读 (跑之前; 同一批格子拿真的 transform_row 跑过一遍, 每个数都对得上):
--   写 起量后干预:                 NUC_phase1 72 · NRT_phase3 33 · NRT_phase2 17 · HXZ_FB 7 · HXZ_QD 0 = 129 篇, 其中
--     ③ ④ 有做过标签:              NUC_phase1 71 · NRT_phase3 33 · HXZ_FB 5 · HXZ_QD 0 · NRT_phase2 0 = 109 篇
--     ⑤ 评论状态命中 (全是 改评发布): NRT_phase2 17 · HXZ_FB 4 · NUC_phase1 3 · NRT_phase3 0 · HXZ_QD 0 = 24 篇
--     (只靠 ⑤ 的 20 篇: NRT_phase2 17、HXZ_FB 2、NUC_phase1 1; ③ ④ 和 ⑤ 都有的 4 篇 (HXZ_FB 2、NUC_phase1 2) reason 是两句)
--   ③ ④ 的格子只有待办 / 做不成、⑤ 也没命中 → 不写: NUC_phase1 10 · NRT_phase3 10 · HXZ_QD 3 · HXZ_FB 2 · NRT_phase2 0 = 25 篇
--   _comment_text_persona → _commenter_codes: HXZ_FB 152 · HXZ_QD 154 · NRT_phase2 472 · NRT_phase3 583 · NUC_phase1 642 = 2,003 篇
--   这几个数写死在下面 2 节。库里的数和它对不上 (比如有人补跑过一部分、有人手改过) 就 RAISE、整份回滚, 什么都不改。
-- 安全重跑: 改过的篇已经带着 起量后干预、旧键已经没了, 再跑认不到 —— 打一行「已经跑过, 没有要改的」, 0 行变化。
--   一个项目改了一半 (有的篇改了、有的没改) 也 RAISE 停下, 不去补一半。
-- 备份: truth_vault.backup_notes_i40_20261129, 每篇一行: 改之前的 data_quality_flags / raw_extra 整份 + 为什么进来。
--   只补没备份过的篇, 重跑不覆盖第一次的值。表开 RLS、收回 anon / authenticated 的权限 (verify #92b)。
--   按 D-136 留着不删; 已登记在 docs/backup-registry.md (verify #92), 你不用做什么。回滚 SQL 在文件末尾 (注释掉的), 表的 COMMENT 指过去。
-- 前提: 代码里已经是 D-175 的样子 (批 2 合了: mapping 映 _commenter_codes, 评论同步不读它)。
-- 夹具: scripts/check_on_demand_backfill_pg.py (ci.yml sql job); 和 Python 判据对齐: scripts/check_on_demand_backfill.py
--   (两边读同一份 scripts/check_on_demand_backfill_cases.json)。
-- 跑完看回读: 6 节按项目 (posthoc_route = want_posthoc_route、status_reason = want_status_hit、only_pending_with_route 0、
--   persona_left 0), 7 节是提交之后的合计: 第一次跑 posthoc_route 129、status_reason 24、persona_left 0、commenter_codes 2,003、
--   backup_rows 2,005 (要改的篇的并集: 2,003 篇带旧键, 加上没有旧键的 NRT_phase3 1 篇 (有置顶) 和 NRT_phase2 1 篇
--   (评论状态命中)), 之后一直是这几个数。
-- ════════════════════════════════════════════════════════════════════

BEGIN;

-- ── 0. 判据 (和 Python 一字一句对齐; 认不了的格子形状回 NULL, 下面 3 节见 NULL 就停) ─────────────────────
-- >>> i40 helpers
-- Python 的空白 = str.isspace() = re 的 \s (两者是同一组 29 个字符): 切和 strip() 都按这一组, 不靠库的 locale。
CREATE OR REPLACE FUNCTION pg_temp.i40_strip(t text) RETURNS text
LANGUAGE sql IMMUTABLE AS $$
    SELECT regexp_replace(t,
        '^[\t\n\v\f\r\u001c-\u001f \u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+'
        '|[\t\n\v\f\r\u001c-\u001f \u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$', '', 'g')
$$;

-- 同步的 _cm_cell: raw_extra 顶层这一格是空 (None / "" / []) 就看 raw_extra._undeclared。
CREATE OR REPLACE FUNCTION pg_temp.i40_cm_cell(rx jsonb, col text) RETURNS jsonb
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN rx -> col IS NULL OR rx -> col IN ('null', '""', '[]') THEN rx -> '_undeclared' -> col ELSE rx -> col END
$$;

-- 同步取 _undeclared 是 `raw_extra.get("_undeclared") or {}`: Python 当假的值 (null / false / 0 / "" / []) 就是 {}, 当没有;
-- i40_cm_cell 对这些也回 NULL (-> 在不是对象的值上回 NULL), 一样。别的不是对象的 (非空数组 / 非空串 / 非零的数 / true),
-- Python 的 _cm_cell 去里面找格子时 .get 会崩、补跑写不出来 —— 本文件不猜, 3 节当认不了的形状停下。
-- 哪些值 Python 崩、哪些不崩, check_on_demand_backfill.py §1c 拿真的 transform_row 逐个核过, 和这里的判法逐个对 (pg 夹具 A)。
CREATE OR REPLACE FUNCTION pg_temp.i40_und_odd(rx jsonb) RETURNS boolean
LANGUAGE sql IMMUTABLE AS $$
    SELECT coalesce(jsonb_typeof(rx) = 'object' AND rx ? '_undeclared' AND jsonb_typeof(rx -> '_undeclared') <> 'object'
                    AND rx -> '_undeclared' NOT IN ('null', 'false', '0', '""', '[]'), false)
$$;

-- posthoc_done_labels 的前半: 一格 → 要切的那几段文字。多选是数组 (元素是字符串或 {text}); null / true / false 跳过。
-- 数字、嵌套数组、text 不是字符串的 {text}: Python 会 str() 一下, 这里不猜, 回 NULL。
CREATE OR REPLACE FUNCTION pg_temp.i40_items(cell jsonb) RETURNS text[]
LANGUAGE sql IMMUTABLE AS $$
    WITH it AS (
        SELECT e.o, CASE WHEN jsonb_typeof(e.x) = 'object' THEN e.x -> 'text' ELSE e.x END AS v
        FROM jsonb_array_elements(CASE WHEN jsonb_typeof(cell) = 'array' THEN cell ELSE jsonb_build_array(cell) END)
             WITH ORDINALITY AS e(x, o)
    )
    SELECT CASE
        WHEN cell IS NULL OR cell IN ('null', '""', '[]') THEN '{}'::text[]
        WHEN EXISTS (SELECT 1 FROM it WHERE jsonb_typeof(it.v) NOT IN ('string', 'null', 'boolean')) THEN NULL
        ELSE coalesce((SELECT array_agg(it.v #>> '{}' ORDER BY it.o) FROM it WHERE jsonb_typeof(it.v) = 'string'), '{}'::text[])
    END
$$;

-- posthoc_done_labels: 「做过」的标签, 按原顺序。空数组 = 不算干预; NULL = 认不了。
CREATE OR REPLACE FUNCTION pg_temp.i40_done_labels(cell jsonb) RETURNS text[]
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN pg_temp.i40_items(cell) IS NULL THEN NULL ELSE coalesce((
        SELECT array_agg(q.p ORDER BY a.i, q.j)
        FROM unnest(pg_temp.i40_items(cell)) WITH ORDINALITY AS a(t, i)
        CROSS JOIN LATERAL (
            SELECT pg_temp.i40_strip(r.s) AS p, r.j
            FROM regexp_split_to_table(a.t, '[,，、;；\n]+') WITH ORDINALITY AS r(s, j)) q
        WHERE q.p <> '' AND q.p !~ '^[待等]|无法'), '{}'::text[]) END
$$;

-- typed 列 pinned_comment 是 TEXT: 还原成同步当时判的那个值 (同 gate2_run.pinned_done_labels / _pin_sync_kept)。
-- 同步拿到不全是 {text} 的 list (字符串多选) 或勾选格的 true / false, 原样写进 TEXT 列就成了 JSON 串 ('["待置顶"]');
-- 生产 11-29 这 5 个项目这一列非空的 125 篇 (全库 127 篇) 全是这种 JSON 列表。整串 (前后没有空白) 是 JSON、解析出来是这两种 → 用解析出来的;
-- 别的 (文本格、全是 {text} 的多选同步当时已拼成串) 原样当串判。
CREATE OR REPLACE FUNCTION pg_temp.i40_pin_cell(t text) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE v jsonb;
BEGIN
    IF t IS NULL THEN
        RETURN NULL;
    END IF;
    IF t = pg_temp.i40_strip(t) AND pg_input_is_valid(t, 'jsonb') THEN
        v := t::jsonb;
        IF jsonb_typeof(v) = 'boolean' OR (jsonb_typeof(v) = 'array' AND EXISTS (
               SELECT 1 FROM jsonb_array_elements(v) AS x WHERE NOT (jsonb_typeof(x) = 'object' AND x ? 'text'))) THEN
            RETURN v;
        END IF;
    END IF;
    RETURN to_jsonb(t);
END $$;

-- commenter_codes: 一格 → 编号列表 (jsonb 字符串数组)。字符串原样; 整数 (含 12.0) 写成 "12"; {text} 取 text 去空白;
-- 数组按 _direction_key 拼成 ", " 连起来的串再切。null / "" / [] / true / false → []。
-- 认不了的 (带小数的数、嵌套数组、text 不是字符串的 {text}、数组里的数): 回 NULL。
CREATE OR REPLACE FUNCTION pg_temp.i40_codes(cell jsonb) RETURNS jsonb
LANGUAGE sql IMMUTABLE AS $$
    WITH src AS (
        SELECT CASE
            WHEN cell IS NULL OR cell IN ('null', '""', '[]') OR jsonb_typeof(cell) = 'boolean' THEN ''
            WHEN jsonb_typeof(cell) = 'string' THEN cell #>> '{}'
            WHEN jsonb_typeof(cell) = 'number' THEN
                CASE WHEN (cell #>> '{}')::numeric = trunc((cell #>> '{}')::numeric)
                     THEN trunc((cell #>> '{}')::numeric)::text END
            WHEN jsonb_typeof(cell) = 'object' THEN
                CASE WHEN cell -> 'text' IS NULL THEN ''
                     WHEN jsonb_typeof(cell -> 'text') = 'string' THEN pg_temp.i40_strip(cell ->> 'text') END
            WHEN jsonb_typeof(cell) = 'array' THEN (
                SELECT CASE WHEN bool_and(x.p IS NOT NULL) THEN coalesce(string_agg(x.p, ', ' ORDER BY x.o) FILTER (WHERE x.p <> ''), '') END
                FROM (SELECT e.o, CASE
                          WHEN jsonb_typeof(e.x) = 'string' THEN pg_temp.i40_strip(e.x #>> '{}')
                          WHEN jsonb_typeof(e.x) = 'object' AND e.x -> 'text' IS NULL THEN ''
                          WHEN jsonb_typeof(e.x) = 'object' AND jsonb_typeof(e.x -> 'text') = 'string' THEN pg_temp.i40_strip(e.x ->> 'text')
                      END AS p
                      FROM jsonb_array_elements(cell) WITH ORDINALITY AS e(x, o)) x)
        END AS t
    ),
    parts AS (
        SELECT r.s, min(r.j) AS j
        FROM src, regexp_split_to_table(src.t,
            '[\t\n\v\f\r\u001c-\u001f \u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000、,，;；/]+')
            WITH ORDINALITY AS r(s, j)
        WHERE r.s <> ''
        GROUP BY r.s
    )
    SELECT CASE WHEN (SELECT t FROM src) IS NULL THEN NULL
                ELSE coalesce((SELECT jsonb_agg(parts.s ORDER BY parts.j) FROM parts), '[]'::jsonb) END
$$;

-- 判据点 ⑤: 「评论状态」一格 → str() 之后含的第一个词 (按 _COMMENT_MAINTAINED_STATUS 的顺序找, 找到就停); 都不含 → NULL。
-- 「str() 里含」= 格子里某一个字符串含: 字符串格本身、多选 / 富文本 / 对象里任一层的字符串值和对象的键 (见文件头 ⑤ 的说明;
-- 这三个词全是可打印的非 ASCII 字符才成立, §5 钉着)。富文本各段不拼起来找; 数字 / 布尔 / null / "" / [] 永远不含。
CREATE OR REPLACE FUNCTION pg_temp.i40_status_hit(cell jsonb) RETURNS text
LANGUAGE sql IMMUTABLE AS $$
    SELECT h.w
    FROM unnest(ARRAY['改评发布', '二次评论', '改评显示']) WITH ORDINALITY AS h(w, o)
    WHERE EXISTS (
        SELECT 1
        FROM jsonb_path_query(cell, 'strict $.**') AS v
        WHERE (jsonb_typeof(v) = 'string' AND strpos(v #>> '{}', h.w) > 0)
           OR EXISTS (SELECT 1 FROM jsonb_object_keys(CASE WHEN jsonb_typeof(v) = 'object' THEN v ELSE '{}'::jsonb END) AS k
                      WHERE strpos(k, h.w) > 0))
    ORDER BY h.o
    LIMIT 1
$$;
-- <<< i40 helpers

-- ── 1. 同步对这几个格子写的 reason (transform_row ③ ④ ⑤ 的原文; ord = 同步追加的顺序: 爆帖控评置顶、爆帖置顶评论、
--       pinned_comment、评论状态; ⑤ 那一句的 %s 填 i40_status_hit 找到的那个词) ─────
CREATE TEMP TABLE i40_reason (ord int, src text, reason text) ON COMMIT DROP;
INSERT INTO i40_reason VALUES
    (1, '爆帖控评置顶',   '[起量后干预] 挂了爆帖控评/置顶列「爆帖控评置顶」'),
    (2, '爆帖置顶评论',   '[起量后干预] 挂了爆帖控评/置顶列「爆帖置顶评论」'),
    (3, 'pinned_comment', '[起量后干预] typed 列 pinned_comment 非空 = 做了置顶'),
    (4, '评论状态',       '[起量后干预] 评论状态「%s」= 起量后的二次干预');

-- ── 2. 期望数 (生产 11-29 只读; 对不上就停) ─────────────────────────────────
-- 每个项目: ③ ④ 有做过标签的篇 / ⑤ 评论状态命中的篇 / 要写 起量后干预 的篇 (前两样的并集) /
--           ③ ④ 的格子非空、可什么都不写的篇 / 带旧键 _comment_text_persona 的篇。
CREATE TEMP TABLE i40_expect (project_id text PRIMARY KEY, posthoc_done int NOT NULL, status_hit int NOT NULL,
                              cm int NOT NULL, posthoc_pending_only int NOT NULL, persona int NOT NULL) ON COMMIT DROP;
INSERT INTO i40_expect VALUES
    ('HXZ_FB',      5,  4,  7,  2, 152),
    ('HXZ_QD',      0,  0,  0,  3, 154),
    ('NRT_phase2',  0, 17, 17,  0, 472),
    ('NRT_phase3', 33,  0, 33, 10, 583),
    ('NUC_phase1', 71,  3, 72, 10, 642);
DO $$
DECLARE ov text := current_setting('tv.i40_expected', true);
BEGIN
    IF (SELECT sum(posthoc_done) FROM i40_expect) <> 109 OR (SELECT sum(status_hit) FROM i40_expect) <> 24
       OR (SELECT sum(cm) FROM i40_expect) <> 129 OR (SELECT sum(posthoc_pending_only) FROM i40_expect) <> 25
       OR (SELECT sum(persona) FROM i40_expect) <> 2003 THEN
        RAISE EXCEPTION 'v1_36: 期望数表和文件头 (109 / 24 / 129 / 25 / 2,003) 对不上, 文件被改坏了: 停, 什么都没改';
    END IF;
    -- 只在一次性的 CI 库上认夹具给的期望数 (库名 tv_ci 开头, 或 tv_repair / tv_full_ci); 生产库名不是这些, 设了也不认。
    IF coalesce(ov, '') <> '' AND (current_database() LIKE 'tv\_ci%' OR current_database() IN ('tv_repair', 'tv_full_ci')) THEN
        IF (SELECT array_agg(k ORDER BY k) FROM jsonb_object_keys(ov::jsonb) k)
           IS DISTINCT FROM (SELECT array_agg(project_id ORDER BY project_id) FROM i40_expect) THEN
            RAISE EXCEPTION 'v1_36: tv.i40_expected 的项目不是那 5 个: %', ov;
        END IF;
        UPDATE i40_expect e SET posthoc_done = (ov::jsonb -> e.project_id ->> 0)::int,
                                status_hit = (ov::jsonb -> e.project_id ->> 1)::int,
                                cm = (ov::jsonb -> e.project_id ->> 2)::int,
                                posthoc_pending_only = (ov::jsonb -> e.project_id ->> 3)::int,
                                persona = (ov::jsonb -> e.project_id ->> 4)::int;
        RAISE NOTICE 'v1_36: CI 库 %, 期望数用夹具给的 tv.i40_expected', current_database();
    END IF;
END $$;

-- ── 3. 逐篇算一遍 (只看这 5 个项目) ─────────────────────────────────────
CREATE TEMP TABLE i40_scan ON COMMIT DROP AS
SELECT n.note_id, n.project_id, n.data_quality_flags AS dqf, n.raw_extra AS rx, n.pinned_comment AS pin,
       l.l1, l.l2, l.l3, pg_temp.i40_status_hit(pg_temp.i40_cm_cell(n.raw_extra, '评论状态')) AS hit,
       (NOT (c.c1 IS NULL OR c.c1 IN ('null', '""', '[]')) OR NOT (c.c2 IS NULL OR c.c2 IN ('null', '""', '[]'))
        OR coalesce(n.pinned_comment, '') <> '') AS posthoc_nonempty,
       coalesce(n.raw_extra ? '_comment_text_persona', false) AS b_todo,
       coalesce(n.raw_extra ? '_commenter_codes', false) AS has_codes_key,
       CASE WHEN n.raw_extra ? '_comment_text_persona' THEN pg_temp.i40_codes(n.raw_extra -> '_comment_text_persona') END AS codes
FROM truth_vault.notes n
CROSS JOIN LATERAL (SELECT pg_temp.i40_cm_cell(n.raw_extra, '爆帖控评置顶') AS c1,
                           pg_temp.i40_cm_cell(n.raw_extra, '爆帖置顶评论') AS c2) c
CROSS JOIN LATERAL (SELECT pg_temp.i40_done_labels(c.c1) AS l1, pg_temp.i40_done_labels(c.c2) AS l2,
                           pg_temp.i40_done_labels(pg_temp.i40_pin_cell(n.pinned_comment)) AS l3) l
WHERE n.project_id IN ('HXZ_FB', 'HXZ_QD', 'NRT_phase2', 'NRT_phase3', 'NUC_phase1');

ALTER TABLE i40_scan ADD COLUMN cells_done boolean, ADD COLUMN reasons text[], ADD COLUMN has_route boolean,
    ADD COLUMN a_todo boolean, ADD COLUMN odd text;
UPDATE i40_scan s SET
    cells_done = coalesce(cardinality(s.l1) > 0 OR cardinality(s.l2) > 0 OR cardinality(s.l3) > 0, false),
    reasons = (SELECT coalesce(array_agg(CASE WHEN r.ord = 4 THEN format(r.reason, s.hit) ELSE r.reason END ORDER BY r.ord), '{}'::text[])
               FROM i40_reason r
               WHERE (r.ord = 1 AND cardinality(s.l1) > 0) OR (r.ord = 2 AND cardinality(s.l2) > 0) OR (r.ord = 3 AND cardinality(s.l3) > 0)
                  OR (r.ord = 4 AND s.hit IS NOT NULL)),
    has_route = coalesce(jsonb_typeof(s.dqf -> 'comment_maintained_routes') = 'array'
                         AND s.dqf -> 'comment_maintained_routes' @> '["起量后干预"]', false),
    odd = concat_ws(', ',
        CASE WHEN s.l1 IS NULL OR s.l2 IS NULL OR s.l3 IS NULL THEN '置顶 / 控评格子的形状认不了' END,
        CASE WHEN s.b_todo AND s.codes IS NULL THEN '_comment_text_persona 的形状认不了' END,
        CASE WHEN s.pin ~ '^\[' AND NOT pg_input_is_valid(s.pin, 'jsonb') AND s.pin ~ '(NaN|Infinity)'
             THEN 'pinned_comment 像带 NaN / Infinity 的 JSON (Python 认、库不认)' END,
        CASE WHEN s.dqf IS NOT NULL AND jsonb_typeof(s.dqf) <> 'object' THEN 'data_quality_flags 不是对象' END,
        CASE WHEN s.rx IS NOT NULL AND jsonb_typeof(s.rx) <> 'object' THEN 'raw_extra 不是对象' END,
        CASE WHEN pg_temp.i40_und_odd(s.rx) THEN 'raw_extra._undeclared 不是对象也不是空' END,
        CASE WHEN s.dqf ? 'comment_maintained_routes'
                  AND (jsonb_typeof(s.dqf -> 'comment_maintained_routes') <> 'array'
                       OR EXISTS (SELECT 1 FROM jsonb_array_elements(CASE WHEN jsonb_typeof(s.dqf -> 'comment_maintained_routes') = 'array'
                                                                          THEN s.dqf -> 'comment_maintained_routes' ELSE '[]'::jsonb END) x
                                  WHERE jsonb_typeof(x) <> 'string')) THEN '原有 routes 不是字符串数组' END,
        CASE WHEN s.dqf ? 'comment_maintained_reason' AND jsonb_typeof(s.dqf -> 'comment_maintained_reason') <> 'string'
             THEN '原有 reason 不是字符串' END);
UPDATE i40_scan SET a_todo = cardinality(reasons) > 0 AND NOT has_route;

-- 跑之前: 每个项目的数 (state: pending = 这一遍要改; applied = 已经跑过, 不改)
CREATE TEMP TABLE i40_state ON COMMIT DROP AS
SELECT e.project_id, e.posthoc_done AS want_done, e.status_hit AS want_status_hit, e.cm AS want_cm,
       e.posthoc_pending_only AS want_pending_only, e.persona AS want_persona,
       count(s.note_id) FILTER (WHERE s.cells_done) AS done,
       count(s.note_id) FILTER (WHERE s.hit IS NOT NULL) AS status_hit,
       count(s.note_id) FILTER (WHERE cardinality(s.reasons) > 0) AS cm,
       count(s.note_id) FILTER (WHERE s.posthoc_nonempty AND cardinality(s.reasons) = 0) AS pending_only,
       count(s.note_id) FILTER (WHERE s.a_todo) AS a_todo,
       count(s.note_id) FILTER (WHERE s.b_todo) AS b_todo,
       count(s.note_id) FILTER (WHERE s.has_codes_key) AS has_codes_key,
       count(s.note_id) FILTER (WHERE s.b_todo AND jsonb_array_length(s.codes) = 0) AS persona_empty,
       count(s.note_id) FILTER (WHERE s.odd <> '') AS odd,
       ''::text AS state
FROM i40_expect e
LEFT JOIN i40_scan s ON s.project_id = e.project_id
GROUP BY e.project_id, e.posthoc_done, e.status_hit, e.cm, e.posthoc_pending_only, e.persona;
UPDATE i40_state SET state = CASE
    WHEN a_todo = 0 AND b_todo = 0 THEN 'applied'
    WHEN a_todo = want_cm AND b_todo = want_persona AND has_codes_key = 0 THEN 'pending'
    ELSE 'mixed' END;
SELECT 'before' AS step, project_id, state, done, want_done, status_hit, want_status_hit, cm, want_cm, pending_only,
       want_pending_only, a_todo, b_todo, want_persona, has_codes_key, persona_empty, odd
FROM i40_state ORDER BY project_id;

DO $$
DECLARE r record; ids text;
BEGIN
    FOR r IN SELECT * FROM i40_state ORDER BY project_id LOOP
        IF r.odd > 0 THEN
            SELECT string_agg(note_id || ' (' || odd || ')', '; ' ORDER BY note_id) INTO ids
            FROM (SELECT note_id, odd FROM i40_scan WHERE project_id = r.project_id AND odd <> '' ORDER BY note_id LIMIT 5) x;
            RAISE EXCEPTION 'v1_36: % 有 % 篇的格子形状本文件认不了 (头 5 篇: %); 停, 什么都没改', r.project_id, r.odd, ids;
        END IF;
        IF r.done <> r.want_done OR r.status_hit <> r.want_status_hit OR r.cm <> r.want_cm
           OR r.pending_only <> r.want_pending_only THEN
            RAISE EXCEPTION 'v1_36: % 置顶 / 控评有做过标签的 % 篇 (期望 %)、评论状态命中的 % 篇 (期望 %)、要写 起量后干预 的 % 篇 (期望 %)、格子只有待办的 % 篇 (期望 %): 库变了, 停, 什么都没改',
                r.project_id, r.done, r.want_done, r.status_hit, r.want_status_hit, r.cm, r.want_cm, r.pending_only, r.want_pending_only;
        END IF;
        IF r.state = 'mixed' THEN
            RAISE EXCEPTION 'v1_36: % 改了一半: 要写 起量后干预 的还有 % 篇 (第一次跑应 %、跑过应 0), 带旧键的还有 % 篇 (应 % 或 0), 已有 _commenter_codes % 篇 (第一次跑应 0); 停, 什么都没改',
                r.project_id, r.a_todo, r.want_cm, r.b_todo, r.want_persona, r.has_codes_key;
        END IF;
    END LOOP;
    IF NOT EXISTS (SELECT 1 FROM i40_state WHERE state = 'pending') THEN
        RAISE NOTICE 'v1_36: 5 个项目都已经跑过, 没有要改的 (0 行变化)';
    ELSE
        RAISE NOTICE 'v1_36: 这一遍改 %; 已经跑过的 %',
            (SELECT string_agg(project_id, ' / ' ORDER BY project_id) FROM i40_state WHERE state = 'pending'),
            coalesce((SELECT string_agg(project_id, ' / ' ORDER BY project_id) FROM i40_state WHERE state = 'applied'), '无');
    END IF;
END $$;

-- ── 4. 备份 (只补没备份过的篇) ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS truth_vault.backup_notes_i40_20261129 (
    note_id            text PRIMARY KEY,
    project_id         text NOT NULL,
    data_quality_flags jsonb,
    raw_extra          jsonb,
    reason             text NOT NULL,
    backed_up_at       timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE truth_vault.backup_notes_i40_20261129 ENABLE ROW LEVEL SECURITY;
DO $$
DECLARE r TEXT;
BEGIN
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('REVOKE ALL ON truth_vault.backup_notes_i40_20261129 FROM %I', r);
        END IF;
    END LOOP;
END $$;
INSERT INTO truth_vault.backup_notes_i40_20261129 (note_id, project_id, data_quality_flags, raw_extra, reason)
SELECT note_id, project_id, dqf, rx,
       concat_ws('+', CASE WHEN a_todo THEN 'posthoc_route' END, CASE WHEN b_todo THEN 'commenter_codes' END)
FROM i40_scan
WHERE a_todo OR b_todo
ON CONFLICT (note_id) DO NOTHING;

COMMENT ON TABLE truth_vault.backup_notes_i40_20261129 IS
    'I-40 (v1_36, 2026-11-29): 按需 B 族 5 个项目补写 起量后干预 / 素人编号改键之前, 每篇的 data_quality_flags 和 raw_extra 整份。'
    'reason: posthoc_route = 本文件写了 comment_maintained* (置顶 / 控评格子有做过的标签, 或评论状态命中); commenter_codes = 本文件把 _comment_text_persona 换成了 _commenter_codes。'
    '回滚 (只还原本文件动过的 5 个键, 别的键之后改了也不碰): 见 schemas/notes_v1_36_on_demand_posthoc_backfill.sql 末尾注释掉的那一段。'
    '登记在 docs/backup-registry.md (D-136: 留着, 不删)。';

-- ── 5. 改 ─────────────────────────────────────────────────────────────
UPDATE truth_vault.notes n
SET data_quality_flags = CASE WHEN NOT s.a_todo THEN n.data_quality_flags ELSE
        coalesce(n.data_quality_flags, '{}'::jsonb) || jsonb_build_object(
            'comment_maintained', true,
            'comment_maintained_routes', (
                SELECT jsonb_agg(x.r ORDER BY x.r COLLATE "C")
                FROM (SELECT DISTINCT e.r
                      FROM jsonb_array_elements_text(coalesce(n.data_quality_flags -> 'comment_maintained_routes', '[]'::jsonb)
                                                     || '["起量后干预"]'::jsonb) AS e(r)) x),
            'comment_maintained_reason', (
                SELECT string_agg(y.p, '; ' ORDER BY y.o)
                FROM (SELECT p, min(o) AS o
                      FROM unnest(string_to_array(coalesce(n.data_quality_flags ->> 'comment_maintained_reason', ''), '; ')
                                  || s.reasons) WITH ORDINALITY AS u(p, o)
                      WHERE p <> ''
                      GROUP BY p) y))
        END,
    raw_extra = CASE WHEN NOT s.b_todo THEN n.raw_extra ELSE
        (n.raw_extra - '_comment_text_persona' - '_commenter_codes')
        || CASE WHEN jsonb_array_length(s.codes) > 0 THEN jsonb_build_object('_commenter_codes', s.codes) ELSE '{}'::jsonb END
        END
FROM i40_scan s
WHERE n.note_id = s.note_id AND n.project_id = s.project_id AND (s.a_todo OR s.b_todo);

-- ── 6. 回读 ───────────────────────────────────────────────────────────
-- 第一次跑完: posthoc_route = 期望的 cm、status_reason = 期望的 status_hit、only_pending_with_route 0、persona_left 0;
-- 之后一直是这几个数。
SELECT 'after' AS step, e.project_id,
       count(n.note_id) FILTER (WHERE n.data_quality_flags -> 'comment_maintained_routes' @> '["起量后干预"]') AS posthoc_route,
       e.cm AS want_posthoc_route,
       count(n.note_id) FILTER (WHERE n.data_quality_flags ->> 'comment_maintained_reason' LIKE '%[起量后干预] 评论状态「%') AS status_reason,
       e.status_hit AS want_status_hit,
       count(n.note_id) FILTER (WHERE s.posthoc_nonempty AND cardinality(s.reasons) = 0
                                  AND n.data_quality_flags -> 'comment_maintained_routes' @> '["起量后干预"]') AS only_pending_with_route,
       count(n.note_id) FILTER (WHERE n.raw_extra ? '_comment_text_persona') AS persona_left,
       count(n.note_id) FILTER (WHERE n.raw_extra ? '_commenter_codes') AS commenter_codes,
       (SELECT count(*) FROM truth_vault.backup_notes_i40_20261129 b WHERE b.project_id = e.project_id) AS backup_rows
FROM i40_expect e
LEFT JOIN truth_vault.notes n ON n.project_id = e.project_id
LEFT JOIN i40_scan s ON s.note_id = n.note_id
GROUP BY e.project_id, e.cm, e.status_hit
ORDER BY e.project_id;

COMMIT;

-- ── 7. 提交之后再读一遍 (SQL editor 只显示最后一个结果; 第一次跑完应是 129 / 24 / 0 / 2,003 / 2,005, 之后一直是这几个数) ─────
SELECT 'committed' AS step,
       count(*) FILTER (WHERE data_quality_flags -> 'comment_maintained_routes' @> '["起量后干预"]') AS posthoc_route,
       count(*) FILTER (WHERE data_quality_flags ->> 'comment_maintained_reason' LIKE '%[起量后干预] 评论状态「%') AS status_reason,
       count(*) FILTER (WHERE raw_extra ? '_comment_text_persona') AS persona_left,
       count(*) FILTER (WHERE raw_extra ? '_commenter_codes') AS commenter_codes,
       (SELECT count(*) FROM truth_vault.backup_notes_i40_20261129) AS backup_rows
FROM truth_vault.notes
WHERE project_id IN ('HXZ_FB', 'HXZ_QD', 'NRT_phase2', 'NRT_phase3', 'NUC_phase1');

-- ── 回滚 (要撤就去掉每行开头的 "-- ", 整段跑; 只还原本文件动过的 5 个键, 照备份表; 跑完可以再跑本文件重新改) ──────────
-- >>> i40 undo
-- BEGIN;
-- UPDATE truth_vault.notes n
-- SET raw_extra = CASE WHEN n.raw_extra IS NULL AND b.raw_extra IS NULL THEN NULL ELSE
--         (coalesce(n.raw_extra, '{}'::jsonb) - '_comment_text_persona' - '_commenter_codes')
--         || coalesce((SELECT jsonb_object_agg(k, v) FROM jsonb_each(b.raw_extra) AS x(k, v)
--                      WHERE k IN ('_comment_text_persona', '_commenter_codes')), '{}'::jsonb) END,
--     data_quality_flags = CASE WHEN b.data_quality_flags IS NULL
--              AND coalesce(n.data_quality_flags, '{}'::jsonb)
--                  - 'comment_maintained' - 'comment_maintained_routes' - 'comment_maintained_reason' = '{}'::jsonb THEN NULL ELSE
--         (coalesce(n.data_quality_flags, '{}'::jsonb) - 'comment_maintained' - 'comment_maintained_routes' - 'comment_maintained_reason')
--         || coalesce((SELECT jsonb_object_agg(k, v) FROM jsonb_each(b.data_quality_flags) AS x(k, v)
--                      WHERE k IN ('comment_maintained', 'comment_maintained_routes', 'comment_maintained_reason')), '{}'::jsonb) END
-- FROM truth_vault.backup_notes_i40_20261129 b
-- WHERE n.note_id = b.note_id;
-- COMMIT;
-- <<< i40 undo
