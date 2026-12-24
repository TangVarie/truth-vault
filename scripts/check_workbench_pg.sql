-- check_workbench_pg.sql —— schemas/workbench_v1.sql 的 CI 夹具 (W-63, docs/35; ci.yml sql job 调, 迁移已经跑过两遍之后)。
--   psql -v ON_ERROR_STOP=1 -q -f scripts/check_workbench_pg.sql   (在仓库根目录跑; 任何一条对不上 → RAISE → 这一步红)
-- 全是合成数据: 项目 CI_WB_A (小红书, 活跃)、CI_WB_B (小红书, 60 天前停了)、CI_WB_C (抖音, 活跃)、
--   CI_WB_D (小红书, 活跃; 只放块 4 的笔记 ID 来源: 帖都在 6 天内、没账号、没定级, 不动 A / C 的任何计数);
--   CI_WB_E、CI_WB_F、CI_WB_G、CI_WB_H (小红书, 活跃; 只放块 6 帖子状态: 帖都没账号、没定级, 发布在 6 天内、40 天前或没有发布时间,
--   不进满 7 / 14 天那一笔, 不动 A–D 的任何计数); 账号都以 ci_wb_ 开头。
-- 固定「今天」= 2026-11-25 (周三), 先给 11-15 拍一份快照, 再给 11-25 拍两遍 (第二遍替换当天)。最后 ROLLBACK, 什么都不留。
-- 只核夹具自己的帖, 和真实日期无关 (改之前 2026-11-29 16:00 UTC 起红过一个北京日: 前面一步 NOW() - 14 天的那篇落到北京 11-16,
--   有 11-15 的快照可分组、11-25 才记 = 第 9 天, 晚记那一行多出「没有账号:0/0」; 同样的窗口 2027-01-15、2027-12-21 还会再来):
--   · 快照函数和视图按全库算 (v_shadow_check 不分项目; 块 1 的二档看同平台别的项目)。CI 库里还有前面步骤留下的帖, 有的
--     日期是 NOW() - N 天 (北京日期还随 UTC 16 点翻), 落到 11-15 之后几天就会进影子核对的分组。所以整份在一个事务里跑,
--     一开头把夹具以外所有帖的 publish_time 置空 (快照函数只看有发布时间的帖, 别的表都经由这些帖、活跃项目进来),
--     拍完核快照里只有 CI_WB_* 的项目, 末尾 ROLLBACK 之后再核别的步骤的帖原样回来了、夹具一行没留。
--   · 夹具自己不读当前时间: 24h / 72h 快照的 collected_at、120 天前那份快照的 taken_at 都是夹具里固定的「现在」(北京 11-25 23:00),
--     故意不跟 hours_since_publish、day 对齐, 函数改读这两列就红 (见反证: 留 90 天、3b 的小时数)。块 5 读的 v_paid_boost_* 按真实的
--     今天解析日期, 投流日 11-20 早于此后任何一天, 核的又只是「缺的点是 NULL」。
--
-- 守的是:
--   A 权限: anon / authenticated / service_role 没有 workbench 的 USAGE; 表、视图、函数对 PUBLIC / anon / authenticated 一个授权都没有;
--     函数只有 service_role 能执行; tv_workbench_ro 能登录、不是超级用户、NOINHERIT、不在任何角色里 (含 authenticator)、
--     没有 truth_vault 的 USAGE、只读视图读不到表; 正好能读十一个视图; 视图的列名里没有原始列; anon 读视图报 42501;
--     v_labels (唯一出原值的视图) 的列正好是 kind / project_id / code / label / link, 叫 label、link 的列只许在它里面, anon 读它也报 42501,
--     它是 security_barrier 视图; v_post_status (块 6) 的列正好六个, anon / authenticated 读它报 42501;
--     snapshot_items 的块名 CHECK 先换回 12-07 之前那一版 (七个块名, 生产上表就是那时建的), 再整份重跑 workbench_v1.sql:
--     放宽成八个、只有一个 CHECK, 而且再跑一遍不出错 (这一段在事务外, 夹具开头)
--   B 块 1: 一档要 ≥7 天前的爆 (3 天前的爆不算); 二档只认同平台别的项目的爆 (抖音项目的爆不算); 二档 90 天没发帖不列;
--     降档 = 有 ≥7 天前已定级的帖、一篇没爆; 二档同时降档的那一行带降档标; 新号 / 没账号的帖数
--   C 块 2: 每题取最新一次有效的 primary 答案 (老答案、retest、无效答案都不算); 没标两边都不算, 单独数;
--     代码题只认 code:v1 (G-24 的 code:v2 行更新也不算, 不然回填一跑「不提品牌」就换口径);
--     抽特征那一次正文是空的 (note_features.body_len = 0), 代码题「未出现」和模型题都按没标算
--   D 块 3a: mid_rank 对比本项目更早北京日期的帖 (含 6 天前那篇); 0.952 进; 0.886 不进 (它 ≥ 第 90 百分位 9.9, 按「≥ P90」会进); 24h 没记评论数单列; 别的项目不到 20 篇;
--     铺评只数运营贴的素人评论 (巡查来的、路人不算); 今天的线 line_now = 11 条 (第 90 百分位是 10, 10 条进不了); 不到 20 篇没有线
--   E 块 3b: 不到 96 小时的「72h」快照丢掉; 过了中位数的不进; 按快照曝光排
--   F 块 4: 晚上发只认笔记 ID 还原出的小时、且日期对得上; 日期对不上 → 不知道几点、不算周末; 同号连发只往前看 3 天;
--     笔记 ID 先取顶层、再取 raw_extra -> '_undeclared' (没声明的「作品ID」「笔记ID」); _undeclared 里的 ID 一样要日期对得上;
--     抖音帖不还原 (19 位作品 ID 不解, 抖音行里带的小红书 ID 也不用): 小时 NULL、状态「抖音帖不还原」
--   G 块 5: 一个投流事件; 缺的点是 NULL 不是 0; 视图里没有 event_id、note_id
--   H 影子核对: 满 7 天那一笔按发布前最近一份快照分组 (一档 / 二档 / 降档 / 名单外有历史 / 新号 / 没有账号);
--     第一份快照之前就发了的帖不分组; 同一天重跑不重复记; 90 天前的快照被删; 「已定级为爆」只数爆 / 趴 (评估中是 NULL);
--     满了之后晚 2 天以上才记的 (第 9 天以后) 单独一行「晚记」; 块 1 每一组几篇 (含没有账号那一组)、准时 / 晚记各几篇都逐行核
--   I 打码: 读视图的人看到的码是 8 位十六进制, 名字提示是首字加 **, 任何视图的任何一行里都没有原始 account_id / note_id
--     (十个只出码的视图, 含 v_post_status; v_labels 不进这一段的扫描)
--   I2 名字对照 v_labels (W-63 第 2 步), 以 tv_workbench_ro 读: (a) 它的每个码都在十个视图的 account_code / note_code 里,
--     十个视图的每个码在它里面都正好一行 (防公式漂移; 块 6 只出现在 v_post_status 里的帖也有名字); (b) ci_wb_t1 的 label 是它自己, 码等于 v_accounts 里它的账号码;
--     (c) 【标题】那一行进 label、到【正文】为止 (同一行也截断), 那一行空着 (\n、\r\n、只有空格) 是 NULL、不往下一行找,
--     正文哪里都不出现, 没有【标题】行的是 NULL; (d) javascript: 链接是 NULL, 白名单内的照出, 抖音链接 NULL;
--     (e) 只在更早那天快照里出现的帖和号都不进; (f) 读的人自己加的条件 (关掉嵌套循环和索引扫描) 碰不到范围以外的号和标题。
--     改 notes、往 11-15 的快照补一行都放在 B–H 核完之后 (v_labels 实时接 notes, 别的视图只读快照表)
--   J 块 6 帖子状态 (12-07, 和监控面板日报同一个口径): 只数勾着「是否巡查」的行 (JSON true、字串「是」/「TRUE」、数字 1、
--     _undeclared 里的都算; false、「否」、「yes」、没有这一格都不算); 飞书里删了的行 (v_notes_vanished) 不算; 发布时间不限 (40 天前的、没有发布时间的都算);
--     流量状态整项比: 「爆帖预备」「伪爆贴500」「爆贴预备」不算爆贴; 爆贴、大爆两个都打的算一行; 爆了的行按置顶状态分四种;
--     置顶掉了数全部巡查的行; 本项目勾着巡查的行里一行都没有置顶状态 (F; 没勾的那一行有也不算) → 置顶的数是 NULL, 不是 0;
--     没有勾着巡查的行 (D) → 计数全是 NULL、状态词说为什么; 巡查行有置顶状态、一行都没有流量状态 (G) → 爆贴、大爆、失效、
--     风控中是 NULL, 置顶掉了照数; 有流量状态、没有置顶状态、什么都没列出来 (H) → 状态词不说「没有…爆了没上置顶」, 写待核实;
--     失效 (12-14) = 「待确认」或旧名「链接失效」整项比: E 一行新名 (dead)、一行旧名 (dead2); F 的 both 两个都有只算一行、只列一次「失效」;
--     「疑似受限」(susp)、「待确认中」(pend_like) 不算失效、不列;
--     列出来的按 置顶掉了 → 爆了没上置顶 → 失效 → 风控中、
--     组里新发的在前 (没有发布日期的排最后), 只存前 5 行, 一共几行在 b6.listed; 以 tv_workbench_ro 读 v_post_status 对得上
-- 反证 (改坏之后必须变红):
--   函数里把 c_hit_lag_days 改成 0 → B 红 (3 天前爆的号进一档); other 那段去掉 platform 条件 → B 红 (抖音号进二档);
--   fa 去掉 run_tag / invalid_reason 条件 → C 红 (ORDER BY 去掉 extracted_at DESC 这个夹具抓不到, 不算反证); fa 去掉抽取器那一条 → C 红 (t1_hit 的 code:v2 盖掉 v1);
--   mid_rank 改成 cc24 ≥ p90_prior → D 红 (W2 也进);
--   c_min_hours72 改成 0 → E 红 (第 60 小时拍的 X3 进候选); weekend 不看 id_day_diff → F 红 (E3 算周末);
--   块 4 去掉 _undeclared 那四列 → F 红 (U1 没有笔记 ID); _undeclared 排到顶层前面 → F 红 (U2 成了 22 点);
--   xid 去掉「平台是小红书」的条件 → F 红 (DY 用了继承来的小红书 ID, 成了 20 点); hour_status 去掉抖音那一支 → F 红;
--   视图里加一列 i.account_id → A、I 红; GRANT SELECT ... TO anon → A 红; 去掉函数的 REVOKE ... FROM PUBLIC → A 红;
--   v_labels 加一列 body → A 红; GRANT SELECT ON workbench.v_labels TO anon → A 红; v_labels 的帖不限最近一天 → I2 (a) 红;
--   v_labels 的号不限最近一天 → I2 (a)、(e) 红; v_labels 去掉 security_barrier → A、I2 (f) 红;
--   v_labels 去掉链接白名单 → I2 (d) 红; 标题改取整段 raw_content → I2 (c) 红; v_labels 的账号去掉 DISTINCT → I2 (a) 红 (同一个码好几行);
--   标题改回 【标题】\s*([^\n]+) (能跨行、不在【正文】处截断) → I2 (c) 红;
--   wb_lab 去掉 nf.body_len = 0 的条件 → C 红 (空正文的「未出现」算成不提品牌); outcomes 的 hit 改回 tier IN (...) → H 红;
--   v_shadow_check 不分晚记 → H 红; line_now 的 >= c_mid_rank 改成 >= c_p90 的百分位 → D 红;
--   准时 / 晚记: days_since 少一天、多一天、一律按准时记 → H 红; 晚记的线改成第 8 天 / 第 10 天、块 1 不分晚记 → H 红 (准时那一行);
--   满 7 天差一天 (< 或 +1)、分组用发布当天或今天的快照、拿掉「没有账号」那一支 → H 红; 过评论线改成 > 45 → H 红 (g5 正好 45 条);
--   wb_nb 把没有发布时间的帖也算进来 → 隔离那一条红;
--   留 90 天改成按 taken_at 删 (比 v_d0 前 90 天的北京零点早, 或比 clock_timestamp() 早 90 天), 单用或跟 day 用 OR 拼 → H 红
--   (11-24 那份被删); 跟 day 用 AND 拼 → H 红 (7-28 那份没删; 按 clock_timestamp() 的那种只抓到 2027-02-23, 夹具不读时钟);
--   3b 的小时数改用 collected_at - publish_time → E 红 (X3 成了 119 小时)。
--   块 6 (12-07 实跑): 流量状态改成按字串包含 (LIKE '%爆贴%', 计数或 hot 那一格) → J 红 (prep 那一行算成爆贴);
--   置顶的数去掉「一行都没有就是 NULL」(直接 count, 或 ELSE 0) → J 红 (F 成了 0); 「是否巡查」不认「是」/ 不读 _undeclared /
--   去掉 lower() / 多认一个 yes → J 红;
--   去掉 v_notes_vanished 那一条 → J 红; 发布日期改成 NULLS FIRST / 前两组换了先后 → J 红;
--   流量状态的数去掉「一行都没有就是 NULL」(CASE WHEN count(*) > 0) → J 红 (G 成了 0); 状态词只在两格都读不到时才说待核实 → J 红 (G、H);
--   块名 CHECK 不 DROP 就 ADD → 这一步红 (ADD 撞名); v_labels 不取块 6 的帖 → I2 (a) 红。
--   失效 (12-14): 只认「链接失效」或只认「待确认」→ J 红 (E 的 link_dead 成了 1); 改成 LIKE '%待确认%' → J 红 (pend_like 算进去);
--   两个名字各数一遍再相加 → J 红 (F 成了 3); 「疑似受限」也算失效 → J 红 (F 的 link_dead、listed 都多一)。
--   (3a 只取 collected_at 在 v_d0 当天以内的 24h 快照: 这个夹具抓不到, 不算反证。生产不传 p_day, 快照都早于今天结束, 加不加一样。)
--   (11-29 实跑以上 38 条, 也在一份塞满别的项目的帖 —— 有账号、有爆、有评论数、有 24h / 72h 快照、有投流, 发布日从 11-25 往前
--    铺 46 天 —— 的库上跑过, 全红、不改时全过; 改之前的夹具在那份库上 B、H、I 都红。按 clock_timestamp() 的三条又用 libfaketime
--    拨到 2027-02-23 前后和 2028-06 跑过: 只有跟 day 用 AND 拼的那条过了 2027-02-23 15:00 UTC 不红。)

\set QUIET on
SET client_min_messages = warning;

-- ═══ 准备: 清掉上一轮 (老版本夹具中途红了会留行; 这一段在事务外, 删了就是删了) ═══════════
TRUNCATE workbench.snapshot_runs, workbench.snapshot_items, workbench.snapshot_outcomes;
DELETE FROM truth_vault.comments WHERE project_id LIKE 'CI\_WB\_%';
DELETE FROM truth_vault.note_feature_answers WHERE subject_id LIKE 'CI\_WB\_%';
DELETE FROM truth_vault.metric_snapshots WHERE note_id LIKE 'CI\_WB\_%';
DELETE FROM truth_vault.note_sync_presence WHERE project_id LIKE 'CI\_WB\_%';
DELETE FROM truth_vault.note_sync_runs WHERE project_id LIKE 'CI\_WB\_%';
DELETE FROM truth_vault.notes WHERE project_id LIKE 'CI\_WB\_%';
DELETE FROM truth_vault.projects WHERE project_id LIKE 'CI\_WB\_%';
DELETE FROM truth_vault.accounts WHERE account_id LIKE 'ci\_wb\_%';
DELETE FROM truth_vault.audit_log WHERE row_id LIKE 'CI\_WB\_%' OR row_id LIKE 'ci\_wb\_%';
-- A (12-07): 生产上的 snapshot_items 是 11-25 那一版建的, 块名 CHECK 只有七个。CREATE TABLE IF NOT EXISTS 不动老表,
--   所以把 CHECK 换回老的, 整份重跑一遍 (事务外; 表刚 TRUNCATE 过), 要放宽成八个、只剩一个 CHECK; 上面 CI 已经跑过两遍,
--   这是第三遍, 不出错就是还能重跑
ALTER TABLE workbench.snapshot_items DROP CONSTRAINT snapshot_items_block_check;
ALTER TABLE workbench.snapshot_items ADD CONSTRAINT snapshot_items_block_check
    CHECK (block IN ('accounts', 'content_counts', 'content_notes', 'watch_24h', 'watch_72h', 'exposure_hints', 'boost_curves'));
\ir ../schemas/workbench_v1.sql
DO $$
DECLARE
    got TEXT;
BEGIN
    SELECT string_agg(conname || '=' || pg_get_constraintdef(oid), ' | ') INTO got
      FROM pg_constraint WHERE conrelid = 'workbench.snapshot_items'::regclass AND contype = 'c';
    IF got IS DISTINCT FROM 'snapshot_items_block_check=CHECK ((block = ANY (ARRAY[''accounts''::text, ''content_counts''::text, '
                            '''content_notes''::text, ''watch_24h''::text, ''watch_72h''::text, ''exposure_hints''::text, '
                            '''boost_curves''::text, ''post_status''::text])))' THEN
        RAISE EXCEPTION 'A: 重跑之后 snapshot_items 的块名 CHECK 该是放宽后的那一个, 实得 %', got;
    END IF;
END $$;
-- 别的步骤留下的、有发布时间的帖: 末尾 ROLLBACK 之后逐篇核它们原样回来了 (临时表在事务外建, ROLLBACK 不带走它)
CREATE TEMP TABLE wb_foreign_before AS
    SELECT note_id, publish_time FROM truth_vault.notes WHERE publish_time IS NOT NULL AND project_id NOT LIKE 'CI\_WB\_%';

BEGIN;

-- ═══ 隔离: 只让快照函数看见夹具的帖 ═══════════════════════════════════
UPDATE truth_vault.notes SET publish_time = NULL WHERE publish_time IS NOT NULL AND project_id NOT LIKE 'CI\_WB\_%';

-- ═══ 造数 ═════════════════════════════════════════════════════════════
-- d = 固定的「今天」; t = 夹具里的「现在」(北京 11-25 23:00): 24h / 72h 快照的 collected_at、120 天前那份快照的 taken_at 都是它
CREATE TEMP TABLE wb_ci AS SELECT DATE '2026-11-25' AS d, TIMESTAMPTZ '2026-11-25 23:00+08' AS t;

INSERT INTO truth_vault.projects (project_id, brand, product, category, platform) VALUES
    ('CI_WB_A', 'b', 'p', '保健品', 'xiaohongshu'),
    ('CI_WB_B', 'b', 'p', '保健品', 'xiaohongshu'),
    ('CI_WB_C', 'b', 'p', '保健品', 'douyin'),
    ('CI_WB_D', 'b', 'p', '保健品', 'xiaohongshu'),
    ('CI_WB_E', 'b', 'p', '保健品', 'xiaohongshu'),
    ('CI_WB_F', 'b', 'p', '保健品', 'xiaohongshu'),
    ('CI_WB_G', 'b', 'p', '保健品', 'xiaohongshu'),
    ('CI_WB_H', 'b', 'p', '保健品', 'xiaohongshu');
INSERT INTO truth_vault.accounts (account_id, platform)
SELECT 'ci_wb_' || a, 'xiaohongshu'
FROM unnest(ARRAY['t1', 't1r', 't2', 't2old', 'dg', 't2dg', 'dy', 'new', 'fill', 'g5', 's', 'e3', 'e4',
                  'w1', 'w2', 'w3', 'w4', 'x1', 'x2', 'x3', 'x4', 'bst']) AS a;

-- 帖: (note 后缀, 项目, 账号后缀, 几天前发, tier, 评论数, 曝光, 情绪, 内容形式, 平台)
INSERT INTO truth_vault.notes (note_id, project_id, account_id, raw_content, publish_time, tier, comments_count, impressions,
                               emotional_valence, content_format, platform, publish_url, raw_extra)
SELECT 'CI_WB_' || v.p || '_' || v.k, 'CI_WB_' || v.p, CASE WHEN v.acc IS NOT NULL THEN 'ci_wb_' || v.acc END, 'c',
       (w.d - v.ago)::timestamp - interval '8 hours', v.tier, v.cc, v.imp, v.val, v.fmt, v.plat, v.url, v.rx
FROM wb_ci w
CROSS JOIN LATERAL (VALUES
    -- 块 1
    ('A', 't1_hit',    't1',    20, '爆',   80,   3000, 'negative', NULL::text, 'xiaohongshu', NULL::text, NULL::jsonb),
    ('A', 't1_g2',     't1',     9, NULL,   50,   NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 't1r_hit',   't1r',    3, '爆',   60,   NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('B', 't2_hit',    't2',    60, '爆',   70,   NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 't2_g1',     't2',     8, NULL,   50,   NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('B', 't2old_hit', 't2old', 100, '爆',  70,   NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 'dg_pa',     'dg',    18, '趴',   10,   NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 'dg_g3',     'dg',     8, NULL,   10,   NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('B', 't2dg_hit',  't2dg',  60, '大爆', 120,  NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 't2dg_pa',   't2dg',  12, '趴',   10,   NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('C', 'dy_hit',    'dy',    30, '爆',   90,   NULL, NULL, NULL, 'douyin',      NULL, NULL),
    ('A', 'dy',        'dy',     2, NULL,   NULL, NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 'new',       'new',    1, NULL,   NULL, NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 'fill_g4',   'fill',   7, '评估中', 5,  NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 'g5',        'g5',     9, NULL,   45,   NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),  -- 正好 45 条: 线上 (≥45)
    ('A', 'null_g6',   NULL,     8, NULL,   0,    NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    -- 块 3a (W4 在 5 天窗外, 但算 W1 / W2 的「更早的帖」)
    ('A', 'w1',        'w1',     2, NULL,   60,   NULL, 'positive', NULL, 'xiaohongshu', NULL, NULL),
    ('A', 'w2',        'w2',     1, NULL,   20,   NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 'w3',        'w3',     3, NULL,   NULL, NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 'w4',        'w4',     6, NULL,   NULL, NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('C', 'p1',        NULL,     8, NULL,   NULL, NULL, NULL, NULL, 'douyin',      NULL, NULL),
    ('C', 'p2',        NULL,     7, NULL,   NULL, NULL, NULL, NULL, 'douyin',      NULL, NULL),
    ('C', 'c1',        NULL,     1, NULL,   NULL, NULL, NULL, NULL, 'douyin',      NULL, NULL),
    -- 块 3b
    ('A', 'x1',        'x1',     5, NULL,   NULL, 600,  NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 'x2',        'x2',     6, NULL,   NULL, 900,  NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 'x3',        'x3',     4, NULL,   NULL, NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    ('A', 'x4',        'x4',     7, NULL,   NULL, 6000, NULL, NULL, 'xiaohongshu', NULL, NULL),
    -- 块 4: E1 周一 20:30 发; E2 周六 10:00 发; E3 记在周日、笔记 ID 是周五 21:00; E4 没有链接
    ('A', 'e1',        's',      2, NULL,   NULL, NULL, NULL, '场景植入', 'xiaohongshu',
        'https://www.xiaohongshu.com/explore/' || lpad(to_hex(extract(epoch FROM (((w.d - 2)::timestamp + interval '20 hours 30 minutes') AT TIME ZONE 'Asia/Shanghai'))::bigint), 8, '0') || '0123456789abcdef', NULL),
    ('A', 'e2',        's',      4, NULL,   NULL, NULL, NULL, NULL, 'xiaohongshu',
        'https://www.xiaohongshu.com/explore/' || lpad(to_hex(extract(epoch FROM (((w.d - 4)::timestamp + interval '10 hours') AT TIME ZONE 'Asia/Shanghai'))::bigint), 8, '0') || '0123456789abcdef', NULL),
    ('A', 'e3',        'e3',     3, NULL,   NULL, NULL, NULL, NULL, 'xiaohongshu', NULL,
        jsonb_build_object('笔记链接', 'https://www.xiaohongshu.com/explore/' || lpad(to_hex(extract(epoch FROM (((w.d - 5)::timestamp + interval '21 hours') AT TIME ZONE 'Asia/Shanghai'))::bigint), 8, '0') || '0123456789abcdef')),
    ('A', 'e4',        'e4',     6, NULL,   NULL, NULL, NULL, NULL, 'xiaohongshu', NULL, NULL),
    -- 块 5: 11-20 投流 (维护时间 + 维护效果), 读数一个都没有
    ('A', 'b1',        'bst',   10, NULL,   NULL, NULL, NULL, NULL, 'xiaohongshu', NULL,
        jsonb_build_object('维护时间', jsonb_build_array(to_char(w.d - 5, 'YYYY/MM/DD')), '维护效果', jsonb_build_array('300')))
) AS v(p, k, acc, ago, tier, cc, imp, val, fmt, plat, url, rx);

-- 块 4 的笔记 ID 来源 (项目 CI_WB_D): 「作品ID」的值照线上的样子是「24 位十六进制 ← 短链」
--   U1 周二 19:15 发, ID 只在 _undeclared 的「作品ID」里; U2 周一, 顶层「笔记ID」是 09:00、_undeclared「作品ID」是 22:00 → 先认顶层;
--   U3 记在周日, _undeclared「笔记ID」是周五 21:00 (定时发: ID 是创建时刻) → 日期对不上;
--   DY 周六, 这个小红书项目里的一篇抖音帖: 链接里的 19 位作品 ID 高 32 位当 unix 秒是周六 20:00, _undeclared 里还带着一个
--   周六 20:00 的小红书 ID (像从上一行继承来的) → 都不用, 小时 NULL
INSERT INTO truth_vault.notes (note_id, project_id, account_id, raw_content, publish_time, platform, publish_url, raw_extra)
SELECT 'CI_WB_D_' || v.k, 'CI_WB_D', NULL, 'c', (w.d - v.ago)::timestamp - interval '8 hours', v.plat, v.url, v.rx
FROM wb_ci w
CROSS JOIN LATERAL (VALUES
    ('u1', 1, 'xiaohongshu', NULL::text,
        jsonb_build_object('_undeclared', jsonb_build_object('作品ID',
            lpad(to_hex(extract(epoch FROM (((w.d - 1)::timestamp + interval '19 hours 15 minutes') AT TIME ZONE 'Asia/Shanghai'))::bigint), 8, '0')
            || '0123456789abcdef ← https://xhslink.com/o/Ab12Cd34Ef'))),
    ('u2', 2, 'xiaohongshu', NULL,
        jsonb_build_object(
            '笔记ID', lpad(to_hex(extract(epoch FROM (((w.d - 2)::timestamp + interval '9 hours') AT TIME ZONE 'Asia/Shanghai'))::bigint), 8, '0') || '0123456789abcdef',
            '_undeclared', jsonb_build_object('作品ID',
                lpad(to_hex(extract(epoch FROM (((w.d - 2)::timestamp + interval '22 hours') AT TIME ZONE 'Asia/Shanghai'))::bigint), 8, '0')
                || '0123456789abcdef ← https://xhslink.com/o/Ab12Cd34Ef'))),
    ('u3', 3, 'xiaohongshu', NULL,
        jsonb_build_object('_undeclared', jsonb_build_object('笔记ID',
            lpad(to_hex(extract(epoch FROM (((w.d - 5)::timestamp + interval '21 hours') AT TIME ZONE 'Asia/Shanghai'))::bigint), 8, '0') || '0123456789abcdef'))),
    ('dy', 4, 'douyin',
        'https://www.douyin.com/video/'
            || ((extract(epoch FROM (((w.d - 4)::timestamp + interval '20 hours') AT TIME ZONE 'Asia/Shanghai'))::bigint << 32) + 123456789)::text,
        jsonb_build_object('_undeclared', jsonb_build_object('作品ID',
            lpad(to_hex(extract(epoch FROM (((w.d - 4)::timestamp + interval '20 hours') AT TIME ZONE 'Asia/Shanghai'))::bigint), 8, '0')
            || '0123456789abcdef ← https://xhslink.com/o/Ab12Cd34Ef')))
) AS v(k, ago, plat, url, rx);

-- 20 篇垫底的帖: 11–30 天前, 同一个号, 没定级, 曝光都是 1000; 24h 评论数 0×10、1..10
INSERT INTO truth_vault.notes (note_id, project_id, account_id, raw_content, publish_time, impressions)
SELECT 'CI_WB_A_f' || lpad(k::text, 2, '0'), 'CI_WB_A', 'ci_wb_fill', 'c', (w.d - (10 + k))::timestamp - interval '8 hours', 1000
FROM wb_ci w, generate_series(1, 20) AS k;

-- 块 6 帖子状态 (项目 CI_WB_E–H, 没账号、没定级)。raw_extra 照生产的形状: 「是否巡查」JSON 布尔或字串「是 / 否」,
--   _tier_source_raw 是 Python 列表写法的字串, 「置顶状态」是字串。几天前发: NULL = 没有发布时间。
--   E: lost_old / lost_new 置顶掉了; hot_ok 爆贴已置顶; super_none 大爆没上置顶 (巡查是字串「是」); both_none 爆贴 + 大爆没上置顶;
--      hot_nopin 爆贴、没有置顶状态; prep 只有像爆贴的选项 (不算爆贴), 没上置顶; dead2 40 天前、链接失效 + 风控中;
--      dead 没有发布时间、链接失效; risk 今天、风控中; 不算的: risk_off (巡查 false)、risk_no (巡查「否」)、nopatrol (没有这一格)、
--      gone (飞书里删了: 本项目最近一次完整同步没见到它)
--   F: 勾着巡查的行都没有置顶状态 (und 的「是否巡查」收在 _undeclared 里); off 没勾巡查, 它的置顶状态不算 → F 置顶的数是 NULL;
--      str_true (字串 TRUE)、num_one (数字 1) 算勾上, str_yes (字串 yes, 面板不认) 不算
--   G: 勾着巡查的两行有置顶状态 (置顶成功 / 无置顶), 都没有流量状态; H: 一行爆贴、巡查是字串「是」、没有置顶状态。都列不出行
INSERT INTO truth_vault.notes (note_id, project_id, account_id, raw_content, publish_time, platform, raw_extra)
SELECT 'CI_WB_' || v.p || '_' || v.k, 'CI_WB_' || v.p, NULL, v.body,
       CASE WHEN v.ago IS NOT NULL THEN (w.d - v.ago)::timestamp - interval '8 hours' END, 'xiaohongshu', v.rx
FROM wb_ci w
CROSS JOIN LATERAL (VALUES
    ('E', 'lost_old',  5,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['无水花']$q$, '置顶状态', '置顶掉了')),
    ('E', 'lost_new',  1,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['爆贴', '风控中']$q$, '置顶状态', '置顶掉了')),
    ('E', 'hot_ok',    4,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['爆贴']$q$, '置顶状态', '置顶成功')),
    ('E', 'super_none', 3,   'c', jsonb_build_object('是否巡查', '是', '_tier_source_raw', $q$['大爆']$q$, '置顶状态', '无置顶')),
    ('E', 'both_none', 2,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['爆贴', '大爆']$q$, '置顶状态', '无置顶')),
    ('E', 'hot_nopin', 6,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['爆贴']$q$)),
    ('E', 'prep',      2,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['爆帖预备', '伪爆贴500', '爆贴预备', '评估中']$q$,
                                                     '置顶状态', '无置顶')),
    ('E', 'dead2',     40,   E'【标题】合成标题庚\n【正文】合成正文庚',
                             jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['链接失效', '风控中']$q$)),
    ('E', 'dead',      NULL, 'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['待确认']$q$)),
    ('E', 'risk',      0,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['风控中']$q$)),
    ('E', 'risk_off',  1,    'c', jsonb_build_object('是否巡查', false, '_tier_source_raw', $q$['风控中', '链接失效']$q$, '置顶状态', '置顶掉了')),
    ('E', 'risk_no',   1,    'c', jsonb_build_object('是否巡查', '否', '_tier_source_raw', $q$['链接失效']$q$)),
    ('E', 'nopatrol',  1,    'c', jsonb_build_object('_tier_source_raw', $q$['爆贴']$q$, '置顶状态', '置顶掉了')),
    ('E', 'gone',      3,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['爆贴']$q$, '置顶状态', '置顶掉了')),
    ('F', 'hot',       2,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['爆贴']$q$)),
    ('F', 'risk',      3,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['风控中', '无水花']$q$)),
    ('F', 'und',       4,    'c', jsonb_build_object('_tier_source_raw', $q$['链接失效']$q$, '_undeclared', jsonb_build_object('是否巡查', true))),
    ('F', 'off',       1,    'c', jsonb_build_object('是否巡查', false, '_tier_source_raw', $q$['链接失效']$q$, '置顶状态', '置顶掉了')),
    ('F', 'str_true',  5,    'c', jsonb_build_object('是否巡查', 'TRUE', '_tier_source_raw', $q$['无水花']$q$)),
    ('F', 'num_one',   5,    'c', jsonb_build_object('是否巡查', 1, '_tier_source_raw', $q$['无水花']$q$)),
    ('F', 'str_yes',   5,    'c', jsonb_build_object('是否巡查', 'yes', '_tier_source_raw', $q$['链接失效']$q$)),
    ('F', 'both',      2,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['待确认', '链接失效']$q$)),
    ('F', 'susp',      1,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['疑似受限']$q$)),
    ('F', 'pend_like', 1,    'c', jsonb_build_object('是否巡查', true, '_tier_source_raw', $q$['待确认中']$q$)),
    ('G', 'ok',        1,    'c', jsonb_build_object('是否巡查', true, '置顶状态', '置顶成功')),
    ('G', 'none',      2,    'c', jsonb_build_object('是否巡查', '是', '置顶状态', '无置顶')),
    ('H', 'hot',       1,    'c', jsonb_build_object('是否巡查', '是', '_tier_source_raw', $q$['爆贴']$q$))
) AS v(p, k, ago, body, rx);
-- E 的 gone: 本项目两次完整同步, 只有早的那次见到它 → v_notes_vanished 里有它
INSERT INTO truth_vault.note_sync_runs (run_id, project_id, started_at, completed_at, seen_count) VALUES
    ('ci_wb_e_run1', 'CI_WB_E', '2026-11-23 12:00+00', '2026-11-23 12:30+00', 14),
    ('ci_wb_e_run2', 'CI_WB_E', '2026-11-24 12:00+00', '2026-11-24 12:30+00', 13);
INSERT INTO truth_vault.note_sync_presence (note_id, project_id, last_seen_run_seq)
SELECT 'CI_WB_E_gone', 'CI_WB_E', run_seq FROM truth_vault.note_sync_runs WHERE run_id = 'ci_wb_e_run1';

-- 快照时刻一律是夹具的「现在」(collected_at 和 publish_time 一样是 UTC 的无时区值), 不读当前时间。它故意和 hours_since_publish
--   对不上 (发布后 47 小时到 31 天不等): 函数该读 hours_since_publish; 3b 的小时数改用 collected_at - publish_time → E 红 (X3 成了 119 小时)
INSERT INTO truth_vault.metric_snapshots (note_id, collected_at, window_label, hours_since_publish, comments_count, impressions, reads)
SELECT s.note_id, w.t AT TIME ZONE 'UTC', s.window_label, s.h, s.cc, s.imp, s.rd
FROM wb_ci w CROSS JOIN (
    SELECT 'CI_WB_A_f' || lpad(k::text, 2, '0'), '24h', 16, CASE WHEN k <= 10 THEN 0 ELSE k - 10 END, NULL::int, NULL::int
    FROM generate_series(1, 20) AS k
    UNION ALL VALUES
    ('CI_WB_A_w1', '24h', 16, 12,   NULL, NULL),
    ('CI_WB_A_w2', '24h', 16, 10,   NULL, NULL),
    ('CI_WB_A_w3', '24h', 16, NULL, NULL, NULL),
    ('CI_WB_A_w4', '24h', 16, 50,   NULL, NULL),
    ('CI_WB_C_p1', '24h', 16, 1,    NULL, NULL),
    ('CI_WB_C_p2', '24h', 16, 2,    NULL, NULL),
    ('CI_WB_C_c1', '24h', 16, 3,    NULL, NULL),
    ('CI_WB_A_x1', '72h', 110, NULL, 500,  50),
    ('CI_WB_A_x2', '72h', 100, NULL, 800,  40),
    ('CI_WB_A_x3', '72h', 60,  NULL, 300,  30),
    ('CI_WB_A_x4', '72h', 120, NULL, 5000, 500)
) AS s(note_id, window_label, h, cc, imp, rd);

-- 标签: dg_pa 老答案「未出现」(另一个抽取器, 早一次)、新答案「中间」→ 取中间; e4 只有 retest 的答案; e3 的答案无效 → 都算没标;
--   t2dg_pa 抽特征那一次正文是空的 (body_len = 0): 「未出现」两题都按没标算; t1_hit 正文 300 字, 照常算;
--   t1_hit 另有一行更新的 code:v2「中间」(G-24 回填会写这种行) → 不算, 仍是 code:v1 的「未出现」
INSERT INTO truth_vault.note_feature_answers (subject_type, subject_id, question_id, question_version, bank_version, bank_sha256,
                                               extractor, run_tag, answer, invalid_reason, extracted_at) VALUES
    ('note', 'CI_WB_A_t1_hit',  'brand_first_position', 1, 'fq', 's', 'code:v1',  'primary',    '未出现', NULL, '2026-11-10'),
    ('note', 'CI_WB_A_t1_hit',  'brand_first_position', 1, 'fq', 's', 'code:v2',  'primary',    '中间',   NULL, '2026-11-24'),
    ('note', 'CI_WB_A_t1_hit',  'product_role',         1, 'fq', 's', 'llm:m',    'primary',    '未出现', NULL, '2026-11-10'),
    ('note', 'CI_WB_A_dg_pa',   'brand_first_position', 1, 'fq', 's', 'llm:old',  'primary',    '未出现', NULL, '2026-11-01'),
    ('note', 'CI_WB_A_dg_pa',   'brand_first_position', 1, 'fq', 's', 'code:v1',  'primary',    '中间',   NULL, '2026-11-10'),
    ('note', 'CI_WB_A_t2dg_pa', 'brand_first_position', 1, 'fq', 's', 'code:v1',  'primary',    '未出现', NULL, '2026-11-14'),
    ('note', 'CI_WB_A_t2dg_pa', 'product_role',         1, 'fq', 's', 'llm:m',    'primary',    '未出现', NULL, '2026-11-14'),
    ('note', 'CI_WB_A_e4',      'brand_first_position', 1, 'fq', 's', 'code:v1',  'retest-1',   '未出现', NULL, '2026-11-20'),
    ('note', 'CI_WB_A_e3',      'brand_first_position', 1, 'fq', 's', 'code:v1',  'primary',    '未出现', 'evidence_not_found', '2026-11-23');

INSERT INTO truth_vault.note_features (note_id, body_len, extracted_at, extractor_version) VALUES
    ('CI_WB_A_t1_hit', 300, '2026-11-10', 'fq-v0.1/code:v1'),
    ('CI_WB_A_t2dg_pa', 0,  '2026-11-14', 'fq-v0.1/code:v1');

-- 评论: W1 两条运营贴的素人评论 (算), 一条巡查来的素人评论、一条路人 (都不算)
INSERT INTO truth_vault.comments (comment_id, note_id, project_id, content, comment_role, source) VALUES
    ('ci_wb_c1', 'CI_WB_A_w1', 'CI_WB_A', 'x', '素人', NULL),
    ('ci_wb_c2', 'CI_WB_A_w1', 'CI_WB_A', 'x', '素人', NULL),
    ('ci_wb_c3', 'CI_WB_A_w1', 'CI_WB_A', 'x', '素人', 'linkcheck_records'),
    ('ci_wb_c4', 'CI_WB_A_w1', 'CI_WB_A', 'x', '路人', NULL);

INSERT INTO truth_vault.note_sync_runs (run_id, project_id, started_at, completed_at, seen_count)
VALUES ('ci_wb_run1', 'CI_WB_A', '2026-11-24 12:00+00', '2026-11-24 12:30+00', 45);

-- 留 90 天按 day 删, 不看 taken_at。两份反着放的快照, 拍 11-15 那一趟之后核:
--   7-28 那份 (120 天前) 在夹具的「现在」拍 → 要删; 11-24 那份 taken_at 写成 7-28 (比 day 还早, 现实里没有, 只为反证) → 要留。
--   按 taken_at 删 (比 v_d0 前 90 天的北京零点早、或比 clock_timestamp() 早 90 天) → H 红, 跟真实日期无关。
--   11-24 那份核完就删: 它比 11-15 晚, 不改「第一份快照」; 11-15 那一趟只给 11-08 以前发的帖分组, 也用不上它; 后面 11-25 两趟看不见它
INSERT INTO workbench.snapshot_runs (day, taken_at, rule_version)
SELECT w.d - 120, w.t, 'wb-v1' FROM wb_ci w
UNION ALL VALUES (DATE '2026-11-24', TIMESTAMPTZ '2026-07-28 23:00+08', 'wb-v1');

-- ═══ 拍快照: 11-15 一份, 11-25 两遍 ════════════════════════════════════
SELECT truth_vault.workbench_take_snapshot(DATE '2026-11-15') IS NOT NULL AS ok \gset
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM workbench.snapshot_runs WHERE day = DATE '2026-11-25' - 120) THEN
        -- 11-15 那一趟只删 11-15 往前 90 天以前的: 120 天前那份 (7-28) 应该已经没了
        RAISE EXCEPTION 'H: 90 天前的快照没删';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM workbench.snapshot_runs WHERE day = DATE '2026-11-24') THEN
        RAISE EXCEPTION 'H: 90 天内的快照 (11-24, taken_at 很早) 被删了: 留 90 天该看 day, 不看 taken_at';
    END IF;
END $$;
DELETE FROM workbench.snapshot_runs WHERE day = DATE '2026-11-24';
SELECT truth_vault.workbench_take_snapshot(DATE '2026-11-25') IS NOT NULL AS ok \gset
CREATE TEMP TABLE wb_first_pass AS
    SELECT block, count(*) AS n FROM workbench.snapshot_items WHERE day = DATE '2026-11-25' GROUP BY block;
CREATE TEMP TABLE wb_outcomes_first AS SELECT count(*) AS n FROM workbench.snapshot_outcomes;
SELECT truth_vault.workbench_take_snapshot(DATE '2026-11-25') IS NOT NULL AS ok \gset

-- 隔离起作用了: 三趟快照里只有夹具的项目 (红了 = 快照函数读到了 publish_time 以外的来源, 开头的隔离要跟着加)
DO $$
DECLARE
    bad TEXT;
BEGIN
    SELECT string_agg(DISTINCT q.x, ', ') INTO bad FROM (
        SELECT 'snapshot_items:' || i.project_id AS x FROM workbench.snapshot_items i WHERE i.project_id NOT LIKE 'CI\_WB\_%'
        UNION ALL
        SELECT 'snapshot_outcomes:' || o.project_id FROM workbench.snapshot_outcomes o WHERE o.project_id NOT LIKE 'CI\_WB\_%'
        UNION ALL
        SELECT 'snapshot_runs.projects:' || (p.j ->> 'project_id')
        FROM workbench.snapshot_runs r CROSS JOIN LATERAL jsonb_array_elements(r.projects) AS p(j)
        WHERE p.j ->> 'project_id' NOT LIKE 'CI\_WB\_%') q;
    IF bad IS NOT NULL THEN RAISE EXCEPTION '隔离: 快照里进了夹具以外的项目: %', bad; END IF;
END $$;

-- ═══ A 权限 ═══════════════════════════════════════════════════════════
DO $$
DECLARE
    bad TEXT;
    r   RECORD;
BEGIN
    FOR r IN SELECT unnest(ARRAY['anon', 'authenticated', 'service_role']) AS role LOOP
        IF has_schema_privilege(r.role, 'workbench', 'USAGE') THEN
            RAISE EXCEPTION 'A: % 有 workbench 的 USAGE', r.role;
        END IF;
    END LOOP;
    -- 表、视图: 除了属主, 只许 tv_workbench_ro 对 v_* 有 SELECT
    SELECT string_agg(c.relname || ':' || CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END
                      || ':' || a.privilege_type, ', ')
      INTO bad
      FROM pg_class c
      JOIN pg_namespace n ON n.oid = c.relnamespace
      CROSS JOIN LATERAL aclexplode(coalesce(c.relacl, acldefault('r', c.relowner))) a
     WHERE n.nspname = 'workbench' AND c.relkind IN ('r', 'v', 'm', 'S')
       AND a.grantee <> c.relowner
       AND NOT (c.relkind = 'v' AND c.relname LIKE 'v\_%' AND a.grantee = 'tv_workbench_ro'::regrole AND a.privilege_type = 'SELECT');
    IF bad IS NOT NULL THEN RAISE EXCEPTION 'A: workbench 里多出来的授权: %', bad; END IF;
    IF (SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
         WHERE n.nspname = 'workbench' AND c.relkind = 'v' AND c.relname LIKE 'v\_%'
           AND has_table_privilege('tv_workbench_ro', c.oid, 'SELECT')) <> 11 THEN
        RAISE EXCEPTION 'A: tv_workbench_ro 不是正好能读十一个视图 (十个只出码 + v_labels)';
    END IF;
    IF NOT has_table_privilege('tv_workbench_ro', 'workbench.v_post_status', 'SELECT')
       OR has_table_privilege('anon', 'workbench.v_post_status', 'SELECT')
       OR has_table_privilege('authenticated', 'workbench.v_post_status', 'SELECT') THEN
        RAISE EXCEPTION 'A: v_post_status 的 SELECT 只许给 tv_workbench_ro';
    END IF;
    -- 函数: 只有属主和 service_role
    SELECT string_agg(CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END, ', ')
      INTO bad
      FROM pg_proc p
      CROSS JOIN LATERAL aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) a
     WHERE p.oid = 'truth_vault.workbench_take_snapshot(date)'::regprocedure
       AND a.grantee <> p.proowner AND a.grantee <> 'service_role'::regrole;
    IF bad IS NOT NULL THEN RAISE EXCEPTION 'A: 快照函数还能被这些角色执行: %', bad; END IF;
    IF NOT has_function_privilege('service_role', 'truth_vault.workbench_take_snapshot(date)', 'EXECUTE') THEN
        RAISE EXCEPTION 'A: service_role 不能执行快照函数';
    END IF;
    IF NOT (SELECT prosecdef AND 'search_path=""' = ANY(proconfig) AND 'statement_timeout=30s' = ANY(proconfig) FROM pg_proc
             WHERE oid = 'truth_vault.workbench_take_snapshot(date)'::regprocedure) THEN
        RAISE EXCEPTION 'A: 快照函数不是 SECURITY DEFINER、search_path 不是空, 或时限不是 30 秒';
    END IF;
    -- 读视图的角色
    IF NOT (SELECT rolcanlogin AND NOT rolsuper AND NOT rolinherit AND NOT rolbypassrls AND NOT rolcreaterole AND NOT rolcreatedb
                   AND rolconnlimit = 5 AND rolpassword IS NULL
              FROM pg_authid WHERE rolname = 'tv_workbench_ro') THEN
        RAISE EXCEPTION 'A: tv_workbench_ro 的属性不对 (要 LOGIN NOINHERIT、没有特权、连接上限 5、SQL 里不设密码)';
    END IF;
    IF EXISTS (SELECT 1 FROM pg_auth_members WHERE member = 'tv_workbench_ro'::regrole) THEN
        RAISE EXCEPTION 'A: tv_workbench_ro 是别的角色的成员 (不许进 authenticator)';
    END IF;
    IF has_schema_privilege('tv_workbench_ro', 'truth_vault', 'USAGE') THEN
        RAISE EXCEPTION 'A: tv_workbench_ro 有 truth_vault 的 USAGE';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_db_role_setting s
                    WHERE s.setrole = 'tv_workbench_ro'::regrole AND s.setdatabase = 0
                      AND 'default_transaction_read_only=on' = ANY(s.setconfig) AND 'statement_timeout=8s' = ANY(s.setconfig)) THEN
        RAISE EXCEPTION 'A: tv_workbench_ro 没设只读事务和 8 秒超时';
    END IF;
    -- 视图的列名里没有原始列
    SELECT string_agg(c.table_name || '.' || c.column_name, ', ')
      INTO bad
      FROM information_schema.columns c
     WHERE c.table_schema = 'workbench' AND c.table_name LIKE 'v\_%'
       AND c.column_name IN ('account_id', 'note_id', 'event_id', 'item_key', 'publish_url', 'feishu_record_id', 'title', 'body',
                             'raw_content', 'hashtags', 'pinned_comment', 'compliance_notes', 'raw_extra', 'account_memo',
                             'marker_raw', 'ops_effect_raw', 'ops_effect_value', 'screenshot_tokens_new_d7', 'salt', 'content', 'data');
    IF bad IS NOT NULL THEN RAISE EXCEPTION 'A: 视图出了原始列: %', bad; END IF;
    -- v_labels 是唯一出原值的视图: 列正好这五个; 叫 label / link 的列只许在它里面
    SELECT string_agg(c.column_name, ',' ORDER BY c.column_name COLLATE "C")
      INTO bad
      FROM information_schema.columns c
     WHERE c.table_schema = 'workbench' AND c.table_name = 'v_labels';
    IF bad IS DISTINCT FROM 'code,kind,label,link,project_id' THEN
        RAISE EXCEPTION 'A: v_labels 的列只许 kind, project_id, code, label, link, 实得 %', bad;
    END IF;
    -- v_post_status (块 6) 只出码: 列正好这六个
    SELECT string_agg(c.column_name, ',' ORDER BY c.column_name COLLATE "C")
      INTO bad
      FROM information_schema.columns c
     WHERE c.table_schema = 'workbench' AND c.table_name = 'v_post_status';
    IF bad IS DISTINCT FROM 'grp,note_code,project_id,publish_day,seq,states' THEN
        RAISE EXCEPTION 'A: v_post_status 的列只许 project_id, note_code, seq, grp, states, publish_day, 实得 %', bad;
    END IF;
    SELECT string_agg(c.table_name || '.' || c.column_name, ', ')
      INTO bad
      FROM information_schema.columns c
     WHERE c.table_schema = 'workbench' AND c.table_name LIKE 'v\_%' AND c.table_name <> 'v_labels'
       AND c.column_name IN ('label', 'link');
    IF bad IS NOT NULL THEN RAISE EXCEPTION 'A: 只有 v_labels 能出原值, 别的视图出了 label / link 列: %', bad; END IF;
    -- v_labels 要是 security_barrier: 读的人加的条件排在视图自己的过滤之后 (行为在 I2 (f) 核)
    IF NOT (SELECT coalesce('security_barrier=true' = ANY(c.reloptions) AND 'security_invoker=false' = ANY(c.reloptions), false)
              FROM pg_class c WHERE c.oid = 'workbench.v_labels'::regclass) THEN
        RAISE EXCEPTION 'A: v_labels 要是 security_barrier 视图 (security_invoker = false, security_barrier = true)';
    END IF;
END $$;

SET ROLE anon;
DO $$
BEGIN
    PERFORM 1 FROM workbench.v_status;
    RAISE EXCEPTION 'A: anon 读到了 workbench.v_status';
EXCEPTION WHEN insufficient_privilege THEN NULL;
END $$;
DO $$
BEGIN
    PERFORM 1 FROM workbench.v_labels;
    RAISE EXCEPTION 'A: anon 读到了 workbench.v_labels';
EXCEPTION WHEN insufficient_privilege THEN NULL;
END $$;
DO $$
BEGIN
    PERFORM 1 FROM workbench.v_post_status;
    RAISE EXCEPTION 'A: anon 读到了 workbench.v_post_status';
EXCEPTION WHEN insufficient_privilege THEN NULL;
END $$;
RESET ROLE;
SET ROLE authenticated;
DO $$
BEGIN
    PERFORM 1 FROM workbench.v_post_status;
    RAISE EXCEPTION 'A: authenticated 读到了 workbench.v_post_status';
EXCEPTION WHEN insufficient_privilege THEN NULL;
END $$;
RESET ROLE;

SET ROLE tv_workbench_ro;
DO $$
DECLARE
    t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['workbench.snapshot_items', 'workbench.snapshot_runs', 'workbench.snapshot_outcomes',
                             'workbench.mask_salt', 'truth_vault.notes'] LOOP
        BEGIN
            EXECUTE 'SELECT 1 FROM ' || t || ' LIMIT 1';
            RAISE EXCEPTION 'A: tv_workbench_ro 读到了 %', t;
        EXCEPTION WHEN insufficient_privilege THEN NULL;
        END;
    END LOOP;
    BEGIN
        PERFORM truth_vault.workbench_take_snapshot(DATE '2026-11-25');
        RAISE EXCEPTION 'A: tv_workbench_ro 能执行快照函数';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
END $$;
-- I 打码: 以读视图的人的身份看, 每一行里都没有原始 id
CREATE TEMP TABLE wb_seen AS
          SELECT 'v_status' AS v, to_jsonb(x)::text AS t FROM workbench.v_status x
UNION ALL SELECT 'v_accounts', to_jsonb(x)::text FROM workbench.v_accounts x
UNION ALL SELECT 'v_content_counts', to_jsonb(x)::text FROM workbench.v_content_counts x
UNION ALL SELECT 'v_content_notes', to_jsonb(x)::text FROM workbench.v_content_notes x
UNION ALL SELECT 'v_watch_24h', to_jsonb(x)::text FROM workbench.v_watch_24h x
UNION ALL SELECT 'v_watch_72h', to_jsonb(x)::text FROM workbench.v_watch_72h x
UNION ALL SELECT 'v_exposure_hints', to_jsonb(x)::text FROM workbench.v_exposure_hints x
UNION ALL SELECT 'v_boost_curves', to_jsonb(x)::text FROM workbench.v_boost_curves x
UNION ALL SELECT 'v_shadow_check', to_jsonb(x)::text FROM workbench.v_shadow_check x
UNION ALL SELECT 'v_post_status', to_jsonb(x)::text FROM workbench.v_post_status x;
CREATE TEMP TABLE wb_seen_acc AS SELECT * FROM workbench.v_accounts WHERE project_id = 'CI_WB_A';
CREATE TEMP TABLE wb_seen_boost AS SELECT * FROM workbench.v_boost_curves WHERE project_id = 'CI_WB_A';
CREATE TEMP TABLE wb_seen_shadow AS SELECT * FROM workbench.v_shadow_check;
CREATE TEMP TABLE wb_seen_status AS SELECT * FROM workbench.v_status;
CREATE TEMP TABLE wb_seen_hints AS SELECT * FROM workbench.v_exposure_hints;
CREATE TEMP TABLE wb_seen_post AS SELECT * FROM workbench.v_post_status;
RESET ROLE;

DO $$
DECLARE
    bad TEXT;
BEGIN
    SELECT string_agg(DISTINCT v, ', ') INTO bad FROM wb_seen
     WHERE t LIKE '%ci\_wb\_%' OR t LIKE '%CI\_WB\_A\_%' OR t LIKE '%CI\_WB\_C\_%' OR t LIKE '%CI\_WB\_D\_%'
        OR t LIKE '%CI\_WB\_E\_%' OR t LIKE '%CI\_WB\_F\_%' OR t LIKE '%合成标题%'
        OR t LIKE '%xiaohongshu.com%' OR t LIKE '%douyin.com%' OR t LIKE '%xhslink%' OR t ~ '[0-9a-f]{8}0123456789abcdef';
    IF bad IS NOT NULL THEN RAISE EXCEPTION 'I: 这些视图里出现了原始 account_id / note_id / 链接: %', bad; END IF;
    IF (SELECT count(DISTINCT v) FROM wb_seen) <> 10 THEN
        RAISE EXCEPTION 'I: 十个只出码的视图里有的读出来是空的 (夹具该让每个视图都有行)';
    END IF;
    IF EXISTS (SELECT 1 FROM wb_seen_acc WHERE account_code !~ '^[0-9a-f]{8}$' OR name_hint <> 'c**') THEN
        RAISE EXCEPTION 'I: 账号码不是 8 位十六进制, 或名字提示不是首字加 **';
    END IF;
    IF EXISTS (SELECT 1 FROM wb_seen_acc a JOIN workbench.mask_salt s ON TRUE
                WHERE a.account_code = left(md5('ci_wb_t1'), 8) OR a.account_code = left(encode(sha256(convert_to('a:ci_wb_t1', 'UTF8')), 'hex'), 8)) THEN
        RAISE EXCEPTION 'I: 账号码没加盐';
    END IF;
END $$;

-- ═══ B 块 1 ═══════════════════════════════════════════════════════════
DO $$
DECLARE
    got TEXT;
    j   JSONB;
BEGIN
    SELECT string_agg(account_id || ':' || coalesce(data ->> 'tier', '-') || ':' || (data ->> 'downgrade') || ':' || (data ->> 'listed'),
                      ',' ORDER BY account_id COLLATE "C")
      INTO got FROM workbench.snapshot_items
     WHERE day = DATE '2026-11-25' AND block = 'accounts' AND project_id = 'CI_WB_A';
    IF got IS DISTINCT FROM 'ci_wb_dg:-:true:false,ci_wb_t1:一档:false:true,ci_wb_t2:二档:false:true,ci_wb_t2dg:二档:true:true,ci_wb_t2old:二档:false:false' THEN
        RAISE EXCEPTION 'B: CI_WB_A 的账号档不对, 实得 %', got;
    END IF;
    SELECT string_agg(account_id || ':' || coalesce(data ->> 'tier', '-'), ',' ORDER BY account_id COLLATE "C")
      INTO got FROM workbench.snapshot_items
     WHERE day = DATE '2026-11-25' AND block = 'accounts' AND project_id = 'CI_WB_C';
    IF got IS DISTINCT FROM 'ci_wb_dy:一档' THEN RAISE EXCEPTION 'B: CI_WB_C 的账号档不对, 实得 %', got; END IF;
    SELECT string_agg(tier || ':' || downgrade || ':' || other_hit || ':' || posts_here, ',' ORDER BY seq) INTO got FROM wb_seen_acc;
    IF got IS DISTINCT FROM '一档:false:false:2,二档:false:true:1,二档:true:true:1' THEN
        RAISE EXCEPTION 'B: v_accounts 列出来的不对 (一档在前、二档按最近发帖日), 实得 %', got;
    END IF;
    SELECT b1 INTO j FROM wb_seen_status WHERE project_id = 'CI_WB_A';
    IF j IS DISTINCT FROM '{"tier1": 1, "tier2": 3, "tier2_recent": 2, "tier2_listed": 2, "downgrade": 2,
                           "new_acct_posts_30d": 18, "no_acct_posts_30d": 1, "status": "有"}'::jsonb THEN
        RAISE EXCEPTION 'B: CI_WB_A 的 b1 计数不对, 实得 %', j;
    END IF;
    IF EXISTS (SELECT 1 FROM wb_seen_status WHERE project_id = 'CI_WB_B') THEN
        RAISE EXCEPTION 'B: 60 天没发帖的 CI_WB_B 不该算活跃项目';
    END IF;
    IF (SELECT posts_30d FROM wb_seen_status WHERE project_id = 'CI_WB_A') <> 44
       OR (SELECT data_as_of FROM wb_seen_status WHERE project_id = 'CI_WB_A') <> TIMESTAMPTZ '2026-11-24 12:30+00'
       OR (SELECT median_impressions FROM wb_seen_status WHERE project_id = 'CI_WB_A') <> 1000 THEN
        RAISE EXCEPTION 'B: CI_WB_A 的近 30 天帖数 / 数据截至 / 曝光中位数不对';
    END IF;
END $$;

-- ═══ C 块 2 ═══════════════════════════════════════════════════════════
DO $$
DECLARE
    got TEXT;
    j   JSONB;
BEGIN
    SELECT data - 'seq' - 'hint' - 'side' - 'scope' - 'w64' INTO j FROM workbench.snapshot_items
     WHERE day = DATE '2026-11-25' AND block = 'content_counts' AND project_id = 'CI_WB_A' AND item_key = '正文不提品牌';
    IF j IS DISTINCT FROM '{"n_flag": 1, "n_noflag": 1, "n_unlabeled": 43, "graded_flag": 1, "hits_flag": 1, "graded_noflag": 1,
                           "hits_noflag": 0, "expo_known_flag": 1, "expo_hi_flag": 1, "expo_known_noflag": 0, "expo_hi_noflag": 0}'::jsonb THEN
        RAISE EXCEPTION 'C: 「正文不提品牌」的计数不对 (老答案 / retest / 无效答案 / 空正文的答案算进去了?), 实得 %', j;
    END IF;
    SELECT string_agg(item_key || ':' || (data ->> 'n_flag') || '/' || (data ->> 'n_noflag') || '/' || (data ->> 'n_unlabeled'), ',' ORDER BY (data ->> 'seq')::int)
      INTO got FROM workbench.snapshot_items
     WHERE day = DATE '2026-11-25' AND block = 'content_counts' AND project_id = 'CI_WB_A';
    IF got IS DISTINCT FROM '正文不提品牌:1/1/43,产品不出场:1/0/44,负面痛点基调:1/1/43,求助式写法:0/0/45,产品当主角:0/1/44,产品当解决方案:0/1/44,功效承诺:0/0/45,场景植入:1/0/44' THEN
        RAISE EXCEPTION 'C: 八种写法的 有/没有/没标 不对, 实得 %', got;
    END IF;
    SELECT (data -> 'minus') || (data -> 'unlabeled') INTO j FROM workbench.snapshot_items
     WHERE day = DATE '2026-11-25' AND block = 'content_notes' AND item_key = 'CI_WB_A_e1';
    IF j IS DISTINCT FROM '["场景植入", "品牌位置", "产品角色", "情绪基调", "求助式", "功效承诺"]'::jsonb THEN
        RAISE EXCEPTION 'C: E1 的减分 / 没标不对, 实得 %', j;
    END IF;
    SELECT b2 INTO j FROM wb_seen_status WHERE project_id = 'CI_WB_A';
    IF j IS DISTINCT FROM '{"graded_7d": 3, "hits_7d": 1, "notes_14d": 26, "notes_14d_all_unlabeled": 24,
                           "notes_14d_some_unlabeled": 26, "body_empty": 1, "body_empty_14d": 1, "status": "多数帖没标"}'::jsonb THEN
        RAISE EXCEPTION 'C: CI_WB_A 的 b2 计数不对, 实得 %', j;
    END IF;
    SELECT jsonb_build_object('plus', data -> 'plus', 'unlabeled', data -> 'unlabeled', 'body_empty', data -> 'body_empty') INTO j
      FROM workbench.snapshot_items
     WHERE day = DATE '2026-11-25' AND block = 'content_notes' AND item_key = 'CI_WB_A_t2dg_pa';
    IF j IS DISTINCT FROM '{"plus": [], "unlabeled": ["品牌位置", "产品角色", "情绪基调", "求助式", "功效承诺", "内容形式"],
                           "body_empty": true}'::jsonb THEN
        RAISE EXCEPTION 'C: 空正文那篇该六维全没标、不带加分写法, 实得 %', j;
    END IF;
END $$;

-- ═══ D 块 3a ══════════════════════════════════════════════════════════
DO $$
DECLARE
    got TEXT;
    j   JSONB;
BEGIN
    SELECT string_agg(item_key || ':' || (data ->> 'status') || ':' || coalesce(data ->> 'mid_rank', '-') || ':' || (data ->> 'n_prior')
                      || ':' || (data ->> 'seeded_known'), ',' ORDER BY item_key COLLATE "C")
      INTO got FROM workbench.snapshot_items
     WHERE day = DATE '2026-11-25' AND block = 'watch_24h' AND project_id IN ('CI_WB_A', 'CI_WB_C');
    IF got IS DISTINCT FROM 'CI_WB_A_w1:进清单:0.952:21:2,CI_WB_A_w2:没进:0.886:22:0,CI_WB_A_w3:24h 没记评论数:-:21:0,CI_WB_C_c1:本项目更早的帖不到 20 篇:1.000:2:0' THEN
        RAISE EXCEPTION 'D: 24h 清单不对, 实得 %', got;
    END IF;
    IF (SELECT (data ->> 'p90_prior')::numeric FROM workbench.snapshot_items
         WHERE day = DATE '2026-11-25' AND block = 'watch_24h' AND item_key = 'CI_WB_A_w1') <> 9 THEN
        RAISE EXCEPTION 'D: W1 的第 90 百分位不是 9';
    END IF;
    SELECT b3a - 'p90_now' INTO j FROM wb_seen_status WHERE project_id = 'CI_WB_A';
    IF j IS DISTINCT FROM '{"recent_notes": 10, "candidates": 3, "no_24h": 7, "listed": 1, "short_prior": 0, "cc_null": 1,
                           "prior_now": 23, "line_now": 11, "status": "有"}'::jsonb
       OR (SELECT round((b3a ->> 'p90_now')::numeric, 2) FROM wb_seen_status WHERE project_id = 'CI_WB_A') <> 10 THEN
        RAISE EXCEPTION 'D: CI_WB_A 的 b3a 计数不对, 实得 %', j;
    END IF;
    IF (SELECT b3a ->> 'status' FROM wb_seen_status WHERE project_id = 'CI_WB_C') IS DISTINCT FROM '本项目更早的帖不到 20 篇' THEN
        RAISE EXCEPTION 'D: CI_WB_C 该写「本项目更早的帖不到 20 篇」';
    END IF;
    IF (SELECT b3a -> 'line_now' FROM wb_seen_status WHERE project_id = 'CI_WB_C') IS DISTINCT FROM 'null'::jsonb THEN
        RAISE EXCEPTION 'D: CI_WB_C 更早的帖不到 20 篇, 不该有线';
    END IF;
END $$;

-- ═══ E 块 3b ══════════════════════════════════════════════════════════
DO $$
DECLARE
    got TEXT;
    j   JSONB;
BEGIN
    SELECT string_agg(item_key || ':' || (data ->> 'rank') || ':' || (data ->> 'impressions_72h') || ':' || (data ->> 'ctr_72h'), ',' ORDER BY item_key COLLATE "C")
      INTO got FROM workbench.snapshot_items
     WHERE day = DATE '2026-11-25' AND block = 'watch_72h' AND project_id = 'CI_WB_A';
    IF got IS DISTINCT FROM 'CI_WB_A_x1:2:500:0.100,CI_WB_A_x2:1:800:0.050' THEN
        RAISE EXCEPTION 'E: 72h 排序不对 (不到 96 小时的、过了中位数的不该进), 实得 %', got;
    END IF;
    SELECT b3b INTO j FROM wb_seen_status WHERE project_id = 'CI_WB_A';
    IF j IS DISTINCT FROM '{"recent_notes": 16, "with_72h": 4, "too_early": 1, "no_impressions": 0, "above_median": 1,
                           "candidates": 2, "status": "有"}'::jsonb THEN
        RAISE EXCEPTION 'E: CI_WB_A 的 b3b 计数不对, 实得 %', j;
    END IF;
END $$;

-- ═══ F 块 4 ═══════════════════════════════════════════════════════════
DO $$
DECLARE
    got TEXT;
    j   JSONB;
BEGIN
    SELECT string_agg(item_key || ':' || coalesce(data ->> 'hour_bj', '-') || ':' || (data ->> 'hour_status') || ':'
                      || coalesce(data ->> 'evening', '-') || ':' || coalesce(data ->> 'weekend', '-') || ':' || coalesce(data ->> 'same_acct_3d', '-'),
                      ',' ORDER BY item_key COLLATE "C")
      INTO got FROM workbench.snapshot_items
     WHERE day = DATE '2026-11-25' AND block = 'exposure_hints' AND item_key IN ('CI_WB_A_e1', 'CI_WB_A_e2', 'CI_WB_A_e3', 'CI_WB_A_e4', 'CI_WB_A_null_g6');
    IF got IS DISTINCT FROM 'CI_WB_A_e1:20:知道:true:false:true,CI_WB_A_e2:10:知道:false:true:false,CI_WB_A_e3:-:日期对不上:-:-:false,CI_WB_A_e4:-:没有笔记 ID:-:false:false,CI_WB_A_null_g6:-:没有笔记 ID:-:false:-' THEN
        RAISE EXCEPTION 'F: 三条提示不对, 实得 %', got;
    END IF;
    SELECT b4 INTO j FROM wb_seen_status WHERE project_id = 'CI_WB_A';
    IF j IS DISTINCT FROM '{"notes_14d": 26, "evening": 1, "weekend": 6, "same_acct_3d": 4, "any_hint": 9, "hour_unknown": 24,
                           "date_mismatch": 1, "no_account": 1, "status": "有"}'::jsonb THEN
        RAISE EXCEPTION 'F: CI_WB_A 的 b4 计数不对, 实得 %', j;
    END IF;
    -- 笔记 ID 的来源: 顶层先于 _undeclared; _undeclared 的也要日期对得上; 抖音帖不还原 (NULL, 不是 0)
    SELECT string_agg(item_key || ':' || coalesce(data ->> 'hour_bj', '-') || ':' || (data ->> 'hour_status') || ':'
                      || coalesce(data ->> 'evening', '-') || ':' || coalesce(data ->> 'weekend', '-') || ':' || coalesce(data ->> 'same_acct_3d', '-'),
                      ',' ORDER BY item_key COLLATE "C")
      INTO got FROM workbench.snapshot_items
     WHERE day = DATE '2026-11-25' AND block = 'exposure_hints' AND project_id = 'CI_WB_D';
    IF got IS DISTINCT FROM 'CI_WB_D_dy:-:抖音帖不还原:-:true:-,CI_WB_D_u1:19:知道:true:false:-,CI_WB_D_u2:9:知道:false:false:-,CI_WB_D_u3:-:日期对不上:-:-:-' THEN
        RAISE EXCEPTION 'F: 笔记 ID 的来源 (顶层 → _undeclared、只认小红书) 不对, 实得 %', got;
    END IF;
    IF EXISTS (SELECT 1 FROM workbench.snapshot_items
                WHERE day = DATE '2026-11-25' AND block = 'exposure_hints' AND item_key = 'CI_WB_D_dy' AND data -> 'hour_bj' IS DISTINCT FROM 'null'::jsonb) THEN
        RAISE EXCEPTION 'F: 抖音帖的小时该是 JSON null (不知道), 不是 0';
    END IF;
    SELECT b4 INTO j FROM wb_seen_status WHERE project_id = 'CI_WB_D';
    IF j IS DISTINCT FROM '{"notes_14d": 4, "evening": 1, "weekend": 1, "same_acct_3d": 0, "any_hint": 2, "hour_unknown": 2,
                           "date_mismatch": 1, "no_account": 4, "status": "有"}'::jsonb THEN
        RAISE EXCEPTION 'F: CI_WB_D 的 b4 计数不对, 实得 %', j;
    END IF;
    IF (SELECT string_agg(hour_status || ':' || coalesce(hour_bj::text, '-'), ',' ORDER BY hour_status COLLATE "C", hour_bj)
          FROM wb_seen_hints WHERE project_id = 'CI_WB_D') IS DISTINCT FROM '抖音帖不还原:-,日期对不上:-,知道:9,知道:19' THEN
        RAISE EXCEPTION 'F: v_exposure_hints 里 CI_WB_D 的小时 / 状态不对';
    END IF;
END $$;

-- ═══ G 块 5 ═══════════════════════════════════════════════════════════
DO $$
BEGIN
    IF (SELECT count(*) FROM wb_seen_boost) <> 1
       OR (SELECT boost_date FROM wb_seen_boost) <> DATE '2026-11-20'
       OR (SELECT days_after_publish FROM wb_seen_boost) <> 5
       OR (SELECT event_code !~ '^[0-9a-f]{8}$' OR note_code !~ '^[0-9a-f]{8}$' FROM wb_seen_boost) THEN
        RAISE EXCEPTION 'G: 投流事件不对';
    END IF;
    IF EXISTS (SELECT 1 FROM wb_seen_boost
                WHERE comments_base IS NOT NULL OR comments_d1 IS NOT NULL OR comments_d7 IS NOT NULL
                   OR impressions_base IS NOT NULL OR impressions_d7 IS NOT NULL OR comments_base_status = 'ok') THEN
        RAISE EXCEPTION 'G: 没有读数的点该是 NULL (不补 0)';
    END IF;
    IF (SELECT b5 ->> 'status' FROM wb_seen_status WHERE project_id = 'CI_WB_C') IS DISTINCT FROM '近 30 天没有投流记录' THEN
        RAISE EXCEPTION 'G: CI_WB_C 该写「近 30 天没有投流记录」';
    END IF;
END $$;

-- ═══ H 影子核对 ═══════════════════════════════════════════════════════
DO $$
DECLARE
    got TEXT;
BEGIN
    SELECT string_agg(block || ':' || n, ',' ORDER BY block COLLATE "C") INTO got
      FROM (SELECT block, count(*) AS n FROM workbench.snapshot_items WHERE day = DATE '2026-11-25' GROUP BY block) x;
    IF got IS DISTINCT FROM (SELECT string_agg(block || ':' || n, ',' ORDER BY block COLLATE "C") FROM wb_first_pass) THEN
        RAISE EXCEPTION 'H: 同一天重跑之后行数变了: % (第一遍 %)', got, (SELECT string_agg(block || ':' || n, ',' ORDER BY block COLLATE "C") FROM wb_first_pass);
    END IF;
    IF (SELECT count(*) FROM workbench.snapshot_outcomes) <> (SELECT n FROM wb_outcomes_first) THEN
        RAISE EXCEPTION 'H: 同一天重跑又记了一遍结果';
    END IF;
    IF (SELECT count(*) FROM workbench.snapshot_runs) <> 2 THEN RAISE EXCEPTION 'H: 应该正好两份快照 (11-15、11-25)'; END IF;
    SELECT string_agg(note_id || ':' || coalesce(acct_group, '-'), ',' ORDER BY note_id COLLATE "C") INTO got
      FROM workbench.snapshot_outcomes
     WHERE mark = 7 AND recorded_day = DATE '2026-11-25' AND project_id LIKE 'CI\_WB\_%';
    IF got IS DISTINCT FROM 'CI_WB_A_b1:-,CI_WB_A_dg_g3:降档,CI_WB_A_f01:-,CI_WB_A_f02:-,CI_WB_A_f03:-,CI_WB_A_f04:-,CI_WB_A_f05:-,CI_WB_A_f06:-,'
                            'CI_WB_A_fill_g4:名单外有历史,CI_WB_A_g5:新号,CI_WB_A_null_g6:没有账号,CI_WB_A_t1_g2:一档,CI_WB_A_t2_g1:二档,'
                            'CI_WB_A_t2dg_pa:-,CI_WB_A_x4:新号,CI_WB_C_p1:没有账号,CI_WB_C_p2:没有账号' THEN
        RAISE EXCEPTION 'H: 满 7 天那一笔的账号分组不对, 实得 %', got;
    END IF;
    SELECT string_agg(note_id || ':' || recorded_day || ':' || days_since, ',' ORDER BY note_id COLLATE "C") INTO got
      FROM workbench.snapshot_outcomes
     WHERE mark = 7 AND recorded_day = DATE '2026-11-15' AND project_id LIKE 'CI\_WB\_%'
       AND note_id IN ('CI_WB_A_t1_hit', 'CI_WB_A_dg_pa', 'CI_WB_A_f07', 'CI_WB_A_f14');
    IF got IS DISTINCT FROM 'CI_WB_A_dg_pa:2026-11-15:8,CI_WB_A_f07:2026-11-15:7,CI_WB_A_f14:2026-11-15:14,CI_WB_A_t1_hit:2026-11-15:10' THEN
        RAISE EXCEPTION 'H: 11-15 那一份记的满 7 天不对 (漏了要补、记实际第几天), 实得 %', got;
    END IF;
    IF EXISTS (SELECT 1 FROM workbench.snapshot_outcomes WHERE note_id = 'CI_WB_A_f15') THEN
        RAISE EXCEPTION 'H: 第一份快照前 14 天以前发的帖不该记';
    END IF;
    SELECT string_agg(grp || ':' || n || '/' || n_yes, ',' ORDER BY grp COLLATE "C") INTO got
      FROM wb_seen_shadow WHERE block = '1' AND measure = '满 7 天过评论线';
    IF got IS DISTINCT FROM '二档:1/1,名单外有历史:1/0,新号:0/0,没有账号:1/0,降档:1/0' THEN
        RAISE EXCEPTION 'H: 块 1 的影子核对 (准时记的) 不对, 实得 %', got;
    END IF;
    -- t1_g2、g5 是 9 天前发的, 11-25 才记 (第 9 天): 晚记, 单独一行
    SELECT string_agg(grp || ':' || n || '/' || n_yes, ',' ORDER BY grp COLLATE "C") INTO got
      FROM wb_seen_shadow WHERE block = '1' AND measure = '满 7 天过评论线（晚记：第 9 天以后才记）';
    IF got IS DISTINCT FROM '一档:1/1,新号:1/1' THEN
        RAISE EXCEPTION 'H: 块 1 晚记的那一行不对, 实得 %', got;
    END IF;
    -- 「已定级为爆」只数定级为爆 / 趴的: 名单外有历史那一组只有 fill_g4 (评估中), n 该是 0
    IF (SELECT n FROM wb_seen_shadow WHERE block = '1' AND grp = '名单外有历史' AND measure = '已定级为爆') IS DISTINCT FROM 0 THEN
        RAISE EXCEPTION 'H: 「已定级为爆」把没定级的帖 (评估中) 算成了没爆';
    END IF;
    -- 开头把别的 CI 步骤的帖隔离了, 块 1 每一组都只有夹具的帖, 另外两种看什么也逐行核。
    --   「其中有投流记录」不会是 NULL, n 就是组里的篇数: 没有账号 = null_g6 和 C 项目的 p1、p2; 分组的帖一篇都没定级为爆 / 趴
    SELECT string_agg(CASE WHEN measure LIKE '已定级为爆%' THEN '爆' ELSE '投流' END || CASE WHEN measure LIKE '%晚记%' THEN '晚记' ELSE '' END
                      || ' ' || grp || ':' || n || '/' || n_yes, ',' ORDER BY measure COLLATE "C", grp COLLATE "C") INTO got
      FROM wb_seen_shadow WHERE block = '1' AND measure NOT LIKE '满 7 天过评论线%';
    IF got IS DISTINCT FROM '投流 二档:1/0,投流 名单外有历史:1/0,投流 新号:1/0,投流 没有账号:3/0,投流 降档:1/0,投流晚记 一档:1/0,投流晚记 新号:1/0,'
                            '爆 二档:0/0,爆 名单外有历史:0/0,爆 新号:0/0,爆 没有账号:0/0,爆 降档:0/0,爆晚记 一档:0/0,爆晚记 新号:0/0' THEN
        RAISE EXCEPTION 'H: 块 1 每组的篇数 (其中有投流记录) / 已定级为爆不对, 实得 %', got;
    END IF;
    SELECT string_agg(note_id || ':' || coalesce(tier, '-') || ':' || coalesce(hit::text, '-'), ',' ORDER BY note_id COLLATE "C") INTO got
      FROM workbench.snapshot_outcomes
     WHERE mark = 7 AND note_id IN ('CI_WB_A_fill_g4', 'CI_WB_A_t2dg_pa', 'CI_WB_A_t1_hit', 'CI_WB_A_dg_g3');
    IF got IS DISTINCT FROM 'CI_WB_A_dg_g3:-:-,CI_WB_A_fill_g4:评估中:-,CI_WB_A_t1_hit:爆:true,CI_WB_A_t2dg_pa:趴:false' THEN
        RAISE EXCEPTION 'H: snapshot_outcomes.hit 不对 (爆 TRUE、趴 FALSE、没定级 NULL), 实得 %', got;
    END IF;
END $$;

-- ═══ J 块 6 帖子状态 (12-07) ═════════════════════════════════════════════
DO $$
DECLARE
    got TEXT;
    j   JSONB;
BEGIN
    -- E: 10 行勾着巡查 (false、「否」、没有这一格、飞书里删了的都不算; 40 天前的、没有发布时间的都算);
    --   爆贴 4 (prep 那一行只有像爆贴的选项, 不算)、大爆 2, 两个都打的 both_none 算一行 → 爆了的 5 行 = 置顶成功 1 + 没上 2 + 掉了 1 + 没记 1;
    --   置顶掉了数全部巡查的行 = 2; 失效 2 (待确认 1 + 链接失效 1)、风控中 3; 列得出来的 7 行
    SELECT b6 INTO j FROM wb_seen_status WHERE project_id = 'CI_WB_E';
    IF j IS DISTINCT FROM '{"patrolled": 10, "hot": 4, "super_hot": 2, "hot_rows": 5, "hot_pin_ok": 1, "hot_pin_none": 2,
                           "hot_pin_lost": 1, "hot_pin_unknown": 1, "pin_lost": 2, "link_dead": 2, "risk": 3, "listed": 7,
                           "status": "有"}'::jsonb THEN
        RAISE EXCEPTION 'J: CI_WB_E 的 b6 不对 (像爆贴的选项算成爆贴? 没勾巡查的、删了的行算进来了?), 实得 %', j;
    END IF;
    -- F: 勾着巡查的 8 行 (und 的「是否巡查」在 _undeclared 里; 字串 TRUE、数字 1 也算; 字串 yes 不算) 一行都没有置顶状态
    --   → 置顶的数是 NULL, 不是 0 (off 没勾巡查, 它的「置顶掉了」不算, 也不让置顶变成「读得到」);
    --   失效 2 = und (旧名) + both (两个名字都有, 算一行); susp (疑似受限)、pend_like (待确认中) 不算
    SELECT b6 INTO j FROM wb_seen_status WHERE project_id = 'CI_WB_F';
    IF j IS DISTINCT FROM '{"patrolled": 8, "hot": 1, "super_hot": 0, "hot_rows": 1, "hot_pin_ok": null, "hot_pin_none": null,
                           "hot_pin_lost": null, "hot_pin_unknown": null, "pin_lost": null, "link_dead": 2, "risk": 1, "listed": 3,
                           "status": "有"}'::jsonb THEN
        RAISE EXCEPTION 'J: CI_WB_F 的 b6 不对 (没有置顶状态时置顶的数该是 NULL, 不是 0; 「是否巡查」只认 true / 1 / 是; 失效两个名字都有算一行, 疑似受限、待确认中不算), 实得 %', j;
    END IF;
    -- D: 没有勾着巡查的行 → 计数全是 NULL, 状态词说为什么
    SELECT b6 INTO j FROM wb_seen_status WHERE project_id = 'CI_WB_D';
    IF j IS DISTINCT FROM '{"patrolled": 0, "hot": null, "super_hot": null, "hot_rows": null, "hot_pin_ok": null, "hot_pin_none": null,
                           "hot_pin_lost": null, "hot_pin_unknown": null, "pin_lost": null, "link_dead": null, "risk": null, "listed": 0,
                           "status": "没有勾「是否巡查」的行"}'::jsonb THEN
        RAISE EXCEPTION 'J: CI_WB_D 没有勾着巡查的行, b6 该全是 NULL, 实得 %', j;
    END IF;
    -- G: 巡查行有置顶状态、一行都没有流量状态 → 流量状态的数是 NULL (不是 0), 置顶掉了照数; 状态词不说「没有失效、风控中」
    SELECT b6 INTO j FROM wb_seen_status WHERE project_id = 'CI_WB_G';
    IF j IS DISTINCT FROM '{"patrolled": 2, "hot": null, "super_hot": null, "hot_rows": null, "hot_pin_ok": null, "hot_pin_none": null,
                           "hot_pin_lost": null, "hot_pin_unknown": null, "pin_lost": 0, "link_dead": null, "risk": null, "listed": 0,
                           "status": "没有置顶掉了的行；流量状态没有值，爆了没上置顶、失效、风控中待核实"}'::jsonb THEN
        RAISE EXCEPTION 'J: CI_WB_G 的 b6 不对 (没有流量状态时那几样该是 NULL、状态词写待核实), 实得 %', j;
    END IF;
    -- H: 有流量状态、没有置顶状态、什么都没列 → 状态词不说「没有置顶掉了、爆了没上置顶」
    SELECT b6 INTO j FROM wb_seen_status WHERE project_id = 'CI_WB_H';
    IF j IS DISTINCT FROM '{"patrolled": 1, "hot": 1, "super_hot": 0, "hot_rows": 1, "hot_pin_ok": null, "hot_pin_none": null,
                           "hot_pin_lost": null, "hot_pin_unknown": null, "pin_lost": null, "link_dead": 0, "risk": 0, "listed": 0,
                           "status": "没有失效、风控中的行；置顶状态没有值，置顶掉了、爆了没上置顶待核实"}'::jsonb THEN
        RAISE EXCEPTION 'J: CI_WB_H 的 b6 不对 (没有置顶状态时状态词该写待核实), 实得 %', j;
    END IF;
    -- 列出来的: 置顶掉了 (新的在前) → 爆了没上置顶 → 失效 (没有发布日期的排最后) → 风控中; 只存前 5 行
    SELECT string_agg(item_key || ':' || (data ->> 'rank') || ':' || (data ->> 'grp') || ':' || coalesce(data ->> 'publish_day', '-')
                      || ':' || (SELECT string_agg(x, '+') FROM jsonb_array_elements_text(data -> 'states') AS x),
                      ',' ORDER BY (data ->> 'rank')::int)
      INTO got FROM workbench.snapshot_items
     WHERE day = DATE '2026-11-25' AND block = 'post_status' AND project_id = 'CI_WB_E';
    IF got IS DISTINCT FROM 'CI_WB_E_lost_new:1:置顶掉了:2026-11-24:置顶掉了+爆贴+风控中,CI_WB_E_lost_old:2:置顶掉了:2026-11-20:置顶掉了,'
                            'CI_WB_E_both_none:3:爆了没上置顶:2026-11-23:爆贴+大爆+没上置顶,'
                            'CI_WB_E_super_none:4:爆了没上置顶:2026-11-22:大爆+没上置顶,CI_WB_E_dead2:5:失效:2026-10-16:失效+风控中' THEN
        RAISE EXCEPTION 'J: CI_WB_E 列出来的行 / 先后不对, 实得 %', got;
    END IF;
    -- F 带上这几样: both 两个名字都有, 只写一次「失效」
    SELECT string_agg(item_key || ':' || (data ->> 'rank') || ':' || (data ->> 'grp')
                      || ':' || (SELECT string_agg(x, '+') FROM jsonb_array_elements_text(data -> 'states') AS x),
                      ',' ORDER BY (data ->> 'rank')::int)
      INTO got FROM workbench.snapshot_items
     WHERE day = DATE '2026-11-25' AND block = 'post_status' AND project_id = 'CI_WB_F';
    IF got IS DISTINCT FROM 'CI_WB_F_both:1:失效:失效,CI_WB_F_und:2:失效:失效,CI_WB_F_risk:3:风控中:风控中' THEN
        RAISE EXCEPTION 'J: CI_WB_F 列出来的行不对, 实得 %', got;
    END IF;
    IF EXISTS (SELECT 1 FROM workbench.snapshot_items
                WHERE block = 'post_status' AND (account_id IS NOT NULL OR project_id NOT IN ('CI_WB_E', 'CI_WB_F'))) THEN
        RAISE EXCEPTION 'J: 块 6 只该有 E、F 两个项目的行, 而且不记账号';
    END IF;
    -- 读视图的人看到的: 码、先后、哪一组、哪几样、发布日期, 和快照对得上
    SELECT string_agg(c.note_id || ':' || v.seq || ':' || v.grp || ':' || coalesce(v.publish_day::text, '-') || ':' || array_to_string(v.states, '+'),
                      ',' ORDER BY v.seq)
      INTO got FROM wb_seen_post v
      JOIN (SELECT n.note_id, left(encode(sha256(s.salt || convert_to('n:' || n.note_id, 'UTF8')), 'hex'), 8) AS code
              FROM truth_vault.notes n CROSS JOIN workbench.mask_salt s WHERE n.project_id = 'CI_WB_E') c ON c.code = v.note_code
     WHERE v.project_id = 'CI_WB_E';
    IF got IS DISTINCT FROM 'CI_WB_E_lost_new:1:置顶掉了:2026-11-24:置顶掉了+爆贴+风控中,CI_WB_E_lost_old:2:置顶掉了:2026-11-20:置顶掉了,'
                            'CI_WB_E_both_none:3:爆了没上置顶:2026-11-23:爆贴+大爆+没上置顶,'
                            'CI_WB_E_super_none:4:爆了没上置顶:2026-11-22:大爆+没上置顶,CI_WB_E_dead2:5:失效:2026-10-16:失效+风控中'
       OR (SELECT count(*) FROM wb_seen_post) <> 8 THEN
        RAISE EXCEPTION 'J: v_post_status 和快照对不上, 实得 %', got;
    END IF;
END $$;

-- ═══ I2 名字对照 v_labels (W-63 第 2 步) ═══════════════════════════════════
-- 全是合成值。v_labels 实时接 truth_vault.notes, 所以拍完快照、B–H 核完之后再改几篇帖 (别的视图只读快照表, 不受影响):
--   W1 写上【标题】和正文两行; W2 标题空着、下一行是【正文】; W3 同样但换行是 \r\n; E3 标题和【正文】在同一行;
--   E4 标题那一行只有空格、下一行是没带标记的正文; F10 (只在 11-15 的快照里) 也有标题行;
--   E2 的链接改成 javascript:; E1 的链接照旧 (白名单内), D 项目的抖音帖链接不在白名单。
--   再往 11-15 的快照里补一行块 1 列着的号 ci_wb_oldacct (11-25 哪里都没有它): v_labels 的号只认最新一天
UPDATE truth_vault.notes SET raw_content = E'【标题】 合成标题甲\n【正文】合成正文' WHERE note_id = 'CI_WB_A_w1';
UPDATE truth_vault.notes SET raw_content = E'【标题】\n【正文】合成正文乙' WHERE note_id = 'CI_WB_A_w2';
UPDATE truth_vault.notes SET raw_content = E'【标题】\r\n【正文】合成正文丙' WHERE note_id = 'CI_WB_A_w3';
UPDATE truth_vault.notes SET raw_content = '【标题】合成标题丁【正文】合成正文丁' WHERE note_id = 'CI_WB_A_e3';
UPDATE truth_vault.notes SET raw_content = E'【标题】  \n合成正文戊' WHERE note_id = 'CI_WB_A_e4';
UPDATE truth_vault.notes SET raw_content = E'【标题】合成旧标题\n【正文】合成正文己' WHERE note_id = 'CI_WB_A_f10';
UPDATE truth_vault.notes SET publish_url = 'javascript:alert(1)' WHERE note_id = 'CI_WB_A_e2';
INSERT INTO workbench.snapshot_items (day, block, project_id, item_key, note_id, account_id, data)
VALUES (DATE '2026-11-15', 'accounts', 'CI_WB_A', 'ci_wb_oldacct', NULL, 'ci_wb_oldacct', '{"listed": true}');
SET ROLE tv_workbench_ro;
CREATE TEMP TABLE wb_seen_lab AS SELECT * FROM workbench.v_labels;
CREATE TEMP TABLE wb_seen_codes AS
          SELECT 'a'::text AS kind, project_id, account_code AS code FROM workbench.v_accounts
UNION     SELECT 'a', project_id, account_code FROM workbench.v_content_notes WHERE account_code IS NOT NULL
UNION     SELECT 'a', project_id, account_code FROM workbench.v_watch_24h WHERE account_code IS NOT NULL
UNION     SELECT 'a', project_id, account_code FROM workbench.v_watch_72h WHERE account_code IS NOT NULL
UNION     SELECT 'a', project_id, account_code FROM workbench.v_exposure_hints WHERE account_code IS NOT NULL
UNION     SELECT 'n', project_id, note_code FROM workbench.v_content_notes
UNION     SELECT 'n', project_id, note_code FROM workbench.v_watch_24h
UNION     SELECT 'n', project_id, note_code FROM workbench.v_watch_72h
UNION     SELECT 'n', project_id, note_code FROM workbench.v_exposure_hints
UNION     SELECT 'n', project_id, note_code FROM workbench.v_boost_curves
UNION     SELECT 'n', project_id, note_code FROM workbench.v_post_status;
CREATE TEMP TABLE wb_seen_t1 AS SELECT account_code FROM workbench.v_accounts WHERE project_id = 'CI_WB_A' AND tier = '一档';
RESET ROLE;

DO $$
DECLARE
    bad TEXT;
BEGIN
    -- (a) 两边的码一一对上, 每个 (kind, 项目, 码) 只有一行
    IF NOT EXISTS (SELECT 1 FROM wb_seen_lab WHERE kind = 'a') OR NOT EXISTS (SELECT 1 FROM wb_seen_lab WHERE kind = 'n') THEN
        RAISE EXCEPTION 'I2: v_labels 里账号或帖一行都没有 (夹具该让两种都有)';
    END IF;
    SELECT string_agg(x.kind || ':' || x.project_id || ':' || x.code, ', ') INTO bad FROM (
        (SELECT kind, project_id, code FROM wb_seen_lab EXCEPT SELECT kind, project_id, code FROM wb_seen_codes)
        UNION ALL
        (SELECT kind, project_id, code FROM wb_seen_codes EXCEPT SELECT kind, project_id, code FROM wb_seen_lab)) x;
    IF bad IS NOT NULL THEN RAISE EXCEPTION 'I2 (a): v_labels 的码和十个视图的码对不上: %', bad; END IF;
    SELECT string_agg(kind || ':' || project_id || ':' || code, ', ') INTO bad FROM (
        SELECT kind, project_id, code FROM wb_seen_lab GROUP BY kind, project_id, code HAVING count(*) > 1) x;
    IF bad IS NOT NULL THEN RAISE EXCEPTION 'I2 (a): v_labels 里同一个码有好几行 (页面会当成码撞了): %', bad; END IF;
    -- (b) 账号: label 是 account_id 原样, 码和 v_accounts 的一样; 账号没有链接
    IF (SELECT count(*) FROM wb_seen_lab WHERE kind = 'a' AND project_id = 'CI_WB_A' AND label = 'ci_wb_t1') <> 1
       OR (SELECT count(*) FROM wb_seen_t1) <> 1
       OR (SELECT code FROM wb_seen_lab WHERE kind = 'a' AND project_id = 'CI_WB_A' AND label = 'ci_wb_t1')
          IS DISTINCT FROM (SELECT account_code FROM wb_seen_t1) THEN
        RAISE EXCEPTION 'I2 (b): ci_wb_t1 在 v_labels 里的 label / 码不对';
    END IF;
    IF EXISTS (SELECT 1 FROM wb_seen_lab WHERE kind = 'a' AND (label IS NULL OR link IS NOT NULL)) THEN
        RAISE EXCEPTION 'I2 (b): 账号行要有 label、不带链接';
    END IF;
END $$;

-- 夹具的帖 → 码 (查的人自己算, 读盐; 读视图的人碰不到盐)
CREATE TEMP TABLE wb_i2_note AS
    SELECT n.note_id, left(encode(sha256(s.salt || convert_to('n:' || n.note_id, 'UTF8')), 'hex'), 8) AS code
    FROM truth_vault.notes n CROSS JOIN workbench.mask_salt s
    WHERE n.project_id LIKE 'CI\_WB\_%';
DO $$
DECLARE
    bad TEXT;
BEGIN
    -- (c) 只取【标题】那一行、到【正文】为止; 那一行空着是 NULL (不往下一行找); 正文哪里都不出现; 没有【标题】行的帖 label 是 NULL
    SELECT string_agg(c.note_id || ':' || coalesce(l.label, '-'), ', ' ORDER BY c.note_id COLLATE "C") INTO bad
      FROM wb_seen_lab l JOIN wb_i2_note c ON c.code = l.code
     WHERE l.kind = 'n' AND l.project_id = 'CI_WB_A' AND c.note_id IN ('CI_WB_A_w1', 'CI_WB_A_w2', 'CI_WB_A_w3', 'CI_WB_A_e3', 'CI_WB_A_e4');
    IF bad IS DISTINCT FROM 'CI_WB_A_e3:合成标题丁, CI_WB_A_e4:-, CI_WB_A_w1:合成标题甲, CI_WB_A_w2:-, CI_WB_A_w3:-' THEN
        RAISE EXCEPTION 'I2 (c): 标题该是 W1「合成标题甲」、E3「合成标题丁」, W2 / W3 / E4 是 NULL, 实得 %', bad;
    END IF;
    IF EXISTS (SELECT 1 FROM wb_seen_lab x WHERE to_jsonb(x)::text LIKE '%合成正文%' OR to_jsonb(x)::text LIKE '%【正文】%') THEN
        RAISE EXCEPTION 'I2 (c): v_labels 里出现了正文';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM wb_seen_lab l JOIN wb_i2_note c ON c.code = l.code
                    WHERE l.kind = 'n' AND c.note_id = 'CI_WB_A_e1' AND l.label IS NULL) THEN
        RAISE EXCEPTION 'I2 (c): 没有【标题】行的帖 (E1) label 该是 NULL';
    END IF;
    -- 块 6 才列出来的帖 (dead2: 40 天前发, 别的块都没有它) 也有名字: v_labels 取的是最近一份快照里所有块的帖
    IF (SELECT count(*) FROM workbench.snapshot_items
         WHERE day = DATE '2026-11-25' AND note_id = 'CI_WB_E_dead2' AND block <> 'post_status') <> 0
       OR (SELECT string_agg(coalesce(l.label, '-'), ',') FROM wb_seen_lab l JOIN wb_i2_note c ON c.code = l.code
            WHERE l.kind = 'n' AND l.project_id = 'CI_WB_E' AND c.note_id = 'CI_WB_E_dead2') IS DISTINCT FROM '合成标题庚' THEN
        RAISE EXCEPTION 'I2 (c): 只在块 6 里的帖 (CI_WB_E_dead2) 在 v_labels 里该有标题「合成标题庚」';
    END IF;
    -- (d) javascript: 链接是 NULL; 白名单内的照出 (E1); 抖音链接不在白名单 → NULL
    SELECT string_agg(c.note_id || ':' || coalesce(l.link, '-'), ', ' ORDER BY c.note_id COLLATE "C") INTO bad
      FROM wb_seen_lab l JOIN wb_i2_note c ON c.code = l.code
     WHERE l.kind = 'n' AND c.note_id IN ('CI_WB_A_e1', 'CI_WB_A_e2', 'CI_WB_D_dy');
    IF bad IS DISTINCT FROM (SELECT 'CI_WB_A_e1:' || publish_url || ', CI_WB_A_e2:-, CI_WB_D_dy:-' FROM truth_vault.notes WHERE note_id = 'CI_WB_A_e1')
       OR bad NOT LIKE 'CI_WB_A_e1:https://www.xiaohongshu.com/explore/%' THEN
        RAISE EXCEPTION 'I2 (d): 链接白名单不对, 实得 %', bad;
    END IF;
    -- (e) 只在更早那天 (11-15) 的快照里出现的帖不进 (比如 F10: 11-05 发, 11-25 已经出了近 14 天)
    CREATE TEMP TABLE wb_i2_old AS
        SELECT DISTINCT i.project_id, c.code, c.note_id
        FROM workbench.snapshot_items i JOIN wb_i2_note c ON c.note_id = i.note_id
        WHERE i.day = DATE '2026-11-15'
          AND NOT EXISTS (SELECT 1 FROM workbench.snapshot_items j WHERE j.day = DATE '2026-11-25' AND j.note_id = i.note_id);
    IF NOT EXISTS (SELECT 1 FROM wb_i2_old WHERE note_id = 'CI_WB_A_f10') THEN
        RAISE EXCEPTION 'I2 (e): 夹具该有只在 11-15 快照里出现的帖 (F10)';
    END IF;
    SELECT string_agg(o.note_id, ', ' ORDER BY o.note_id COLLATE "C") INTO bad
      FROM wb_i2_old o JOIN wb_seen_lab l ON l.kind = 'n' AND l.project_id = o.project_id AND l.code = o.code;
    IF bad IS NOT NULL THEN RAISE EXCEPTION 'I2 (e): 只在更早那天快照里出现的帖进了 v_labels: %', bad; END IF;
    -- 号也一样: ci_wb_oldacct 只在 11-15 的快照里 (上面补的那一行)
    IF EXISTS (SELECT 1 FROM wb_seen_lab WHERE kind = 'a' AND label = 'ci_wb_oldacct') THEN
        RAISE EXCEPTION 'I2 (e): 只在更早那天快照里出现的号 (ci_wb_oldacct) 进了 v_labels';
    END IF;
END $$;

-- (f) security_barrier: 读的人在外面加的条件只看得到视图给的行。wb_peek 碰到范围以外的值就报错 (像 label::int 那样
--   靠报错信息往外带); 关掉嵌套循环、索引扫描, 不让计划碰巧先按最新一天过滤。去掉 security_barrier → 这里红
CREATE FUNCTION pg_temp.wb_peek(t TEXT) RETURNS BOOLEAN LANGUAGE plpgsql STABLE COST 0.0000001 AS $$
BEGIN
    IF t IN ('ci_wb_oldacct', '合成旧标题') THEN
        RAISE EXCEPTION 'I2 (f): 外面加的条件看到了 v_labels 范围以外的值「%」(v_labels 要是 security_barrier)', t;
    END IF;
    RETURN true;
END $$;
SET ROLE tv_workbench_ro;
SET enable_nestloop = off;
SET enable_mergejoin = off;
SET enable_indexscan = off;
SET enable_bitmapscan = off;
SELECT count(*) AS wb_peek_rows FROM workbench.v_labels WHERE pg_temp.wb_peek(label) \gset
RESET enable_nestloop;
RESET enable_mergejoin;
RESET enable_indexscan;
RESET enable_bitmapscan;
RESET ROLE;

-- ═══ 收尾: ROLLBACK 带走夹具的一切 (帖、快照、audit_log), 别的步骤的帖拿回 publish_time ═══════
ROLLBACK;
DO $$
DECLARE
    bad TEXT;
BEGIN
    SELECT string_agg(note_id, ', ') INTO bad FROM (
        (SELECT note_id, publish_time FROM wb_foreign_before
         EXCEPT SELECT note_id, publish_time FROM truth_vault.notes WHERE publish_time IS NOT NULL AND project_id NOT LIKE 'CI\_WB\_%')
        UNION ALL
        (SELECT note_id, publish_time FROM truth_vault.notes WHERE publish_time IS NOT NULL AND project_id NOT LIKE 'CI\_WB\_%'
         EXCEPT SELECT note_id, publish_time FROM wb_foreign_before)) d;
    IF bad IS NOT NULL THEN RAISE EXCEPTION '收尾: 别的步骤的帖的发布时间没还原: %', bad; END IF;
    IF EXISTS (SELECT 1 FROM truth_vault.notes WHERE project_id LIKE 'CI\_WB\_%')
       OR EXISTS (SELECT 1 FROM truth_vault.projects WHERE project_id LIKE 'CI\_WB\_%')
       OR EXISTS (SELECT 1 FROM truth_vault.accounts WHERE account_id LIKE 'ci\_wb\_%')
       OR EXISTS (SELECT 1 FROM truth_vault.audit_log WHERE row_id LIKE 'CI\_WB\_%' OR row_id LIKE 'ci\_wb\_%')
       OR EXISTS (SELECT 1 FROM workbench.snapshot_runs) THEN
        RAISE EXCEPTION '收尾: 夹具的行没走干净';
    END IF;
END $$;
DROP TABLE wb_foreign_before;
\echo 'check_workbench_pg: 权限 / 五块 / 影子核对 / 打码 / 名字对照 / 块 6 帖子状态 全过'
