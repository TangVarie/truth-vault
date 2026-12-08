-- strategy v1 · 策略版本存在我们自己的库里 (owner 12-08: 不放飞书; 有面板钥匙的人能看全文、能加新版; 写作台只拿摘要)
-- ════════════════════════════════════════════════════════════════════
-- 这份 SQL 全是加法, 不改任何已有的表、列、视图、函数:
--   ① schema strategy                        策略版本的一切。不加进 Supabase 的 Exposed schemas (PostgREST 碰不到)。
--   ② 表 strategy.versions                    一个项目一版一行, 只能新增。版本号按项目从 1 连续往上数。
--   ③ 函数 strategy.refuse_change + 两个触发器  UPDATE / DELETE / TRUNCATE 谁来都拒 (ENABLE ALWAYS: 复制模式下也拒)。
--   ④ 函数 strategy.append_version            唯一的写法: 查字数和格式、按项目排队编号、每个项目每个北京日最多 20 版。
--   ⑤ 视图 strategy.v_current                 每个项目当前那一版 (生效日 ≤ 北京今天里生效日最晚的, 同一天取版本号大的);
--                                              本周方向过了到期日就是 NULL。不出原文和文档链接。
--      视图 strategy.v_history                 全部版本, 含原文和链接 (策略面板看历史、看全文)。
--   ⑥ 角色 tv_strategy_rw                     策略面板服务端的身份。建成 NOLOGIN、没有密码; 在 strategy 里只有 schema 的 USAGE、
--                                              两个视图的 SELECT、append_version 的 EXECUTE。表本身一个授权都没有。
--                                              另有每个角色都有的 PUBLIC 全库默认权限 (连库、建临时表、public 的 USAGE、
--                                              PUBLIC 能执行的函数): 给它 LOGIN 之前, 要只读核一遍生产上 PUBLIC 能碰到什么。
--
-- 谁能用:
--   · 表开行级安全、没有策略; PUBLIC / anon / authenticated / service_role / tv_strategy_rw 对表都没有授权 (表级、列级都没有)。
--     视图以属主身份读表 (属主不受行级安全限制), 所以 tv_strategy_rw 只能经视图读、经函数写。
--   · anon / authenticated / service_role 连 schema 的 USAGE 都没有: 就算有人把 strategy 加进 Exposed schemas, 也是 42501。
--   · 写作台 (autowriter) 不经 service_role 读: aw 迁移 026 的 deskcore_strategy_current 以属主身份读 v_current,
--     只回摘要, 不回原文和链接。service_role 的钥匙在好几个服务里, 不给它原文。
--   · 平台自己的角色照样读得到整张表 (含原文): pg_read_all_data 的成员和带 BYPASSRLS 的平台角色 (只读模式的 MCP 也是),
--     和它们今天读 truth_vault 一样。这份 SQL 管不到它们。
--   · 函数的 PUBLIC EXECUTE 是 Postgres 内置的默认 (生产上 strategy 没有别的默认授权, 12-08 只读核过 pg_default_acl), 单独 REVOKE。
--     以后往 strategy 里加函数, 也要 REVOKE ... FROM PUBLIC: tv_strategy_rw 有这个 schema 的 USAGE。文件末尾的自检会拦。
--   · append_version 是 SECURITY DEFINER, search_path 钉成 pg_catalog, pg_temp (pg_temp 必须写、必须放最后)。只写 '' 不够:
--     没列出 pg_temp 时, Postgres 找类型名和表名还是先找调用方自己的临时 schema。调用方建一个叫 date 或 text 的临时 domain,
--     CHECK 里调自己的临时函数, 函数体里的 DATE / TEXT 就用上它, 那个临时函数就以属主 (postgres) 的身份跑。
--     以后加 SECURITY DEFINER 函数也照这样写; 自检会拦, 夹具 (A0) 用临时 domain 真试一次。
--
-- 只能新增:
--   · 改字、换方向、回退都是再发一版。回退 = 把旧版的内容再发一次, reverts_to 记是照哪一版发的。
--   · 真要更正已经存进去的一行, 只有表的属主 (SQL editor 的 postgres) 能做, 而且要先关触发器 (这一步会进 ddl 日志):
--       BEGIN; ALTER TABLE strategy.versions DISABLE TRIGGER versions_no_update_delete;
--       UPDATE strategy.versions SET ... WHERE project_code = '<代号>' AND version_no = <N>;
--       ALTER TABLE strategy.versions ENABLE ALWAYS TRIGGER versions_no_update_delete; COMMIT;
--
-- 项目代号为什么不用外键: 历史要比项目那一行活得久。外键 ON DELETE RESTRICT 会让 TV 删项目时报一个和策略有关的错,
--   CASCADE 会连历史一起删 (触发器也会拒)。所以在 append_version 里查 truth_vault.projects, 没有就 SV404; 表里不建外键。
-- 版本号为什么连续: 不用 sequence (回滚的事务会把号吃掉)。函数先拿这个项目的事务级咨询锁, 再取 max + 1;
--   同一项目同时来两次, 第二次等第一次提交以后才取号。主键 (project_code, version_no) 兜底: 锁万一不起作用, 是报 23505, 不会重号。
--   调用方要用默认的 READ COMMITTED (REPEATABLE READ 下第二次看不到第一次提交的那一行, 会撞主键报 23505, 重试即可)。
-- 到期只管本周方向: weekly_until 是「本周方向到哪天」(含这一天)。整版不会过期, 没有新版时 v_current 一直给最后那一版的内容方向。
--   要整版到期的话, 以后加一列、v_current 加一个条件, 这份不用改 (待 owner 确认是哪种)。
--
-- 报错 (SQLSTATE; 消息里只有字段名和字数, 不带填进来的内容 (项目代号也不带), 免得进日志):
--   SV400 输入不对 (缺必填、超字数、日期不对、链接不是 http/https、原文和链接都没给、本周方向和到期日没成对)
--   SV404 项目代号不在 truth_vault.projects 里, 或 reverts_to 指的那一版不存在
--   SV429 这个项目今天 (北京) 已经存了 20 版
--   SV403 有人想改、删、清空 strategy.versions
--
-- 怎么跑: 整份跑一次, 用 SQL editor 的 postgres (或 owner 点头后工程用 execute_sql 跑)。不用 apply_migration: 它再套一层事务、
--   往 supabase_migrations 记一行, 那张表不是部署记录 (scripts/README.md Step 0b); 跑没跑以只读核的读数为准。
--   要在 notes_v1_2 (truth_vault.projects) 之后跑。先跑这份, 再跑 aw 迁移 026 (026 读不到 strategy 时返回空, 写作台只是一直读不到)。
-- 可以重跑 (IF NOT EXISTS; 函数、视图、触发器 CREATE OR REPLACE; 角色只在没有时建, 重跑不动它能不能登录; 权限和注释覆盖写;
--   不碰已有的行)。这只在 strategy 里只有这份建的东西时成立: 以后的 strategy_* 文件改了这两个视图、或者给 schema 加了别的授权,
--   就重跑那一份, 不再重跑这一份 (这份会把视图改回 v1 的样子, 自检也按 v1 的授权核, 会报错停下)。
-- 跑完以后: 角色没有密码、不能登录, 页面还用不了。给它 LOGIN 和密码、Vercel 加连接串, 是 owner 点头以后的下一个 PR。
-- 要撤 (先停掉用它的页面):
--   DROP SCHEMA strategy CASCADE;  DROP ROLE tv_strategy_rw;   (aw 的 deskcore_strategy_current 随后返回空)
-- 夹具与反证: scripts/check_strategy_pg.sql、scripts/check_strategy_rerun.sql (ci.yml sql job, 真 Postgres; 跑之前先模拟最坏的默认授权)。
-- ════════════════════════════════════════════════════════════════════
BEGIN;

-- ── ① schema ───────────────────────────────────────────────────────────
CREATE SCHEMA IF NOT EXISTS strategy;
COMMENT ON SCHEMA strategy IS
    '策略版本 (owner 12-08)。不加进 PostgREST 的 Exposed schemas。只有 tv_strategy_rw 有 USAGE: 经视图读、经 append_version 写。';

-- ── ② 版本表 ───────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS strategy.versions (
    project_code      TEXT        NOT NULL CHECK (char_length(project_code) BETWEEN 1 AND 100),
    version_no        INT         NOT NULL CHECK (version_no >= 1),
    effective_on      DATE        NOT NULL,
    weekly_until      DATE,
    content_direction TEXT        NOT NULL CHECK (char_length(content_direction) BETWEEN 1 AND 200),
    weekly_direction  TEXT                 CHECK (char_length(weekly_direction) BETWEEN 1 AND 200),
    writer_notes      TEXT                 CHECK (char_length(writer_notes) BETWEEN 1 AND 1500),
    original_text     TEXT                 CHECK (char_length(original_text) BETWEEN 1 AND 20000),
    doc_link          TEXT                 CHECK (char_length(doc_link) <= 500 AND doc_link ~* '^https?://[^[:space:]]+$'),
    author_name       TEXT        NOT NULL CHECK (char_length(author_name) BETWEEN 1 AND 40),
    change_note       TEXT        NOT NULL CHECK (char_length(change_note) BETWEEN 1 AND 200),
    reverts_to        INT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (project_code, version_no),
    CHECK ((weekly_direction IS NULL) = (weekly_until IS NULL)),
    CHECK (weekly_until IS NULL OR weekly_until >= effective_on),
    CHECK (original_text IS NOT NULL OR doc_link IS NOT NULL),
    CHECK (reverts_to IS NULL OR reverts_to < version_no),
    FOREIGN KEY (project_code, reverts_to) REFERENCES strategy.versions (project_code, version_no)
);
ALTER TABLE strategy.versions ENABLE ROW LEVEL SECURITY;

-- ── ③ 只能新增 ─────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION strategy.refuse_change()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $fn$
BEGIN
    RAISE EXCEPTION 'strategy.versions 只能新增, % 被拒: 要改就再发一版', TG_OP USING ERRCODE = 'SV403';
END;
$fn$;
CREATE OR REPLACE TRIGGER versions_no_update_delete
    BEFORE UPDATE OR DELETE ON strategy.versions
    FOR EACH ROW EXECUTE FUNCTION strategy.refuse_change();
CREATE OR REPLACE TRIGGER versions_no_truncate
    BEFORE TRUNCATE ON strategy.versions
    FOR EACH STATEMENT EXECUTE FUNCTION strategy.refuse_change();
-- 默认的触发器在 session_replication_role = replica 时不触发; ALWAYS 连这条路也堵上
ALTER TABLE strategy.versions ENABLE ALWAYS TRIGGER versions_no_update_delete;
ALTER TABLE strategy.versions ENABLE ALWAYS TRIGGER versions_no_truncate;

-- ── ④ 唯一的写法 ───────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION strategy.append_version(
    p_project_code      TEXT,
    p_effective_on      DATE,
    p_content_direction TEXT,
    p_author_name       TEXT,
    p_change_note       TEXT,
    p_weekly_direction  TEXT DEFAULT NULL,
    p_weekly_until      DATE DEFAULT NULL,
    p_writer_notes      TEXT DEFAULT NULL,
    p_original_text     TEXT DEFAULT NULL,
    p_doc_link          TEXT DEFAULT NULL,
    p_reverts_to        INT  DEFAULT NULL
)
RETURNS INT
LANGUAGE plpgsql
VOLATILE
SECURITY DEFINER
-- pg_temp 写明、放最后: 不写的话调用方的临时 schema 排在最前面找类型名, 下面的 DATE / TEXT 会被临时 domain 顶替 (见文件头)
SET search_path = pg_catalog, pg_temp
AS $fn$
DECLARE
    c_daily_max   CONSTANT INT := 20;    -- 每个项目每个北京日最多存几版
    c_ahead_days  CONSTANT INT := 60;    -- 生效日最多排到 60 天以后
    c_weekly_days CONSTANT INT := 31;    -- 本周方向最多管 31 天 (从生效日算)
    c_ws          CONSTANT TEXT := E' \t\r\n' || chr(12288);   -- 两头去掉的空白 (含全角空格)
    v_today   DATE := (now() AT TIME ZONE 'Asia/Shanghai')::date;
    v_code    TEXT := nullif(btrim(p_project_code, c_ws), '');
    v_content TEXT := nullif(btrim(p_content_direction, c_ws), '');
    v_weekly  TEXT := nullif(btrim(p_weekly_direction, c_ws), '');
    v_notes   TEXT := nullif(btrim(p_writer_notes, c_ws), '');
    v_orig    TEXT := nullif(btrim(p_original_text, c_ws), '');
    v_link    TEXT := nullif(btrim(p_doc_link, c_ws), '');
    v_author  TEXT := nullif(btrim(p_author_name, c_ws), '');
    v_change  TEXT := nullif(btrim(p_change_note, c_ws), '');
    v_n       INT;
    v_no      INT;
BEGIN
    -- 必填
    IF v_code IS NULL OR v_content IS NULL OR v_author IS NULL OR v_change IS NULL OR p_effective_on IS NULL THEN
        RAISE EXCEPTION '缺必填: 项目代号、生效日、内容方向、谁改的、改了什么都要填' USING ERRCODE = 'SV400';
    END IF;
    -- 字数 (按字算, 不按字节)。消息里只有字段名和字数
    IF char_length(v_code) > 100 THEN
        RAISE EXCEPTION 'project_code 超过 100 字 (现在 % 字)', char_length(v_code) USING ERRCODE = 'SV400';
    END IF;
    IF char_length(v_content) > 200 THEN
        RAISE EXCEPTION 'content_direction 超过 200 字 (现在 % 字)', char_length(v_content) USING ERRCODE = 'SV400';
    END IF;
    IF char_length(v_weekly) > 200 THEN
        RAISE EXCEPTION 'weekly_direction 超过 200 字 (现在 % 字)', char_length(v_weekly) USING ERRCODE = 'SV400';
    END IF;
    IF char_length(v_notes) > 1500 THEN
        RAISE EXCEPTION 'writer_notes 超过 1500 字 (现在 % 字)', char_length(v_notes) USING ERRCODE = 'SV400';
    END IF;
    IF char_length(v_orig) > 20000 THEN
        RAISE EXCEPTION 'original_text 超过 20000 字 (现在 % 字)', char_length(v_orig) USING ERRCODE = 'SV400';
    END IF;
    IF char_length(v_link) > 500 THEN
        RAISE EXCEPTION 'doc_link 超过 500 字 (现在 % 字)', char_length(v_link) USING ERRCODE = 'SV400';
    END IF;
    IF char_length(v_author) > 40 THEN
        RAISE EXCEPTION 'author_name 超过 40 字 (现在 % 字)', char_length(v_author) USING ERRCODE = 'SV400';
    END IF;
    IF char_length(v_change) > 200 THEN
        RAISE EXCEPTION 'change_note 超过 200 字 (现在 % 字)', char_length(v_change) USING ERRCODE = 'SV400';
    END IF;
    -- 格式
    IF v_link IS NOT NULL AND v_link !~* '^https?://[^[:space:]]+$' THEN
        RAISE EXCEPTION 'doc_link 只收 http:// 或 https:// 开头、中间没有空白的链接' USING ERRCODE = 'SV400';
    END IF;
    IF v_orig IS NULL AND v_link IS NULL THEN
        RAISE EXCEPTION '原文和文档链接至少给一样' USING ERRCODE = 'SV400';
    END IF;
    IF p_effective_on < v_today OR p_effective_on > v_today + c_ahead_days THEN
        RAISE EXCEPTION '生效日要在北京今天到 % 天以后之间', c_ahead_days USING ERRCODE = 'SV400';
    END IF;
    IF (v_weekly IS NULL) <> (p_weekly_until IS NULL) THEN
        RAISE EXCEPTION '本周方向和它的到期日要一起填 (或者都不填)' USING ERRCODE = 'SV400';
    END IF;
    IF p_weekly_until IS NOT NULL
       AND (p_weekly_until < p_effective_on OR p_weekly_until > p_effective_on + c_weekly_days) THEN
        RAISE EXCEPTION '本周方向的到期日要在生效日到生效日后 % 天之间', c_weekly_days USING ERRCODE = 'SV400';
    END IF;
    IF p_reverts_to IS NOT NULL AND p_reverts_to < 1 THEN
        RAISE EXCEPTION 'reverts_to 要是正整数' USING ERRCODE = 'SV400';
    END IF;
    -- 项目代号要是 TV 认识的项目 (不建外键的理由见文件头)。消息里不带代号: 调用方知道自己填了什么
    IF NOT EXISTS (SELECT 1 FROM truth_vault.projects p WHERE p.project_id = v_code) THEN
        RAISE EXCEPTION '项目代号不在 truth_vault.projects 里' USING ERRCODE = 'SV404';
    END IF;

    -- 同一个项目同时来两次: 排队。锁到事务结束; 下面每一句都在拿到锁以后另取快照, 看得到前一次提交的那一行
    PERFORM pg_advisory_xact_lock(hashtextextended('strategy.versions:' || v_code, 0));

    SELECT count(*) INTO v_n
      FROM strategy.versions v
     WHERE v.project_code = v_code
       AND v.created_at >= (v_today::timestamp AT TIME ZONE 'Asia/Shanghai');
    IF v_n >= c_daily_max THEN
        RAISE EXCEPTION '这个项目今天 (北京) 已经存了 % 版, 明天再存', c_daily_max USING ERRCODE = 'SV429';
    END IF;

    IF p_reverts_to IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM strategy.versions v WHERE v.project_code = v_code AND v.version_no = p_reverts_to
    ) THEN
        RAISE EXCEPTION 'reverts_to 指的那一版在这个项目里没有, 没法照它回退' USING ERRCODE = 'SV404';
    END IF;

    SELECT coalesce(max(v.version_no), 0) + 1 INTO v_no FROM strategy.versions v WHERE v.project_code = v_code;

    INSERT INTO strategy.versions (project_code, version_no, effective_on, weekly_until,
                                   content_direction, weekly_direction, writer_notes, original_text, doc_link,
                                   author_name, change_note, reverts_to, created_at)
    VALUES (v_code, v_no, p_effective_on, p_weekly_until,
            v_content, v_weekly, v_notes, v_orig, v_link,
            v_author, v_change, p_reverts_to, now());
    RETURN v_no;
END;
$fn$;

-- ── ⑤ 读的两面 ─────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW strategy.v_current AS
SELECT DISTINCT ON (v.project_code)
       v.project_code,
       v.version_no,
       v.effective_on,
       v.weekly_until,
       v.content_direction,
       CASE WHEN v.weekly_until >= (now() AT TIME ZONE 'Asia/Shanghai')::date THEN v.weekly_direction END AS weekly_direction,
       (v.weekly_until < (now() AT TIME ZONE 'Asia/Shanghai')::date) IS TRUE AS weekly_expired,
       v.writer_notes,
       v.author_name,
       v.change_note,
       v.reverts_to,
       v.created_at
FROM strategy.versions v
WHERE v.effective_on <= (now() AT TIME ZONE 'Asia/Shanghai')::date
ORDER BY v.project_code, v.effective_on DESC, v.version_no DESC;

CREATE OR REPLACE VIEW strategy.v_history AS
SELECT v.project_code, v.version_no, v.effective_on, v.weekly_until,
       v.content_direction, v.weekly_direction, v.writer_notes, v.original_text, v.doc_link,
       v.author_name, v.change_note, v.reverts_to, v.created_at
FROM strategy.versions v;

-- ── ⑥ 角色和全部权限 ───────────────────────────────────────────────────
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tv_strategy_rw') THEN
        -- 先不能登录、没有密码。给 LOGIN 和密码是 owner 点头以后的下一个 PR (密码不进 git、不在 SQL editor 写明文)。
        -- 只在没有时建: 重跑这份不会把已经给了的 LOGIN 收回去。
        CREATE ROLE tv_strategy_rw NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
            CONNECTION LIMIT 3;
    END IF;
END $$;
-- 下面四个是给面板连接的默认值, 不是边界: 这个角色自己能 SET 改掉 (也能拿会话级的咨询锁一直占着某个项目, 那个项目再写就等到
-- lock_timeout 报 55P03)。真正的边界是这把钥匙只在面板服务端。改不掉的是连续编号和每天 20 版 (锁 + 主键, 见文件头)。
ALTER ROLE tv_strategy_rw SET statement_timeout = '8s';
ALTER ROLE tv_strategy_rw SET lock_timeout = '5s';                            -- 同一项目排队默认最多等 5 秒
ALTER ROLE tv_strategy_rw SET idle_in_transaction_session_timeout = '15s';    -- 开着事务不动的连接默认 15 秒断开 (连带放掉事务级的项目锁)
ALTER ROLE tv_strategy_rw SET search_path = strategy;
COMMENT ON ROLE tv_strategy_rw IS
    '策略面板服务端的身份 (strategy v1)。在 strategy 里只有 schema 的 USAGE、v_current / v_history 的 SELECT、append_version 的 EXECUTE; '
    '表本身没有授权; 另有 PUBLIC 在全库的默认权限。不在 authenticator 里, 没有 truth_vault 的 USAGE。建成 NOLOGIN; LOGIN 和密码另走 PR。';

-- 先全收, 再只给该给的。收的只是这份自己建的对象 (加上 PUBLIC 对整个 schema 的): 以后的 strategy_* 文件给它们自己的对象授的权, 重跑这份不碰
REVOKE ALL ON SCHEMA strategy FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA strategy FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA strategy FROM PUBLIC;
DO $$
DECLARE
    r TEXT;
BEGIN
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated', 'service_role', 'authenticator', 'tv_workbench_ro', 'tv_strategy_rw'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('REVOKE ALL ON SCHEMA strategy FROM %I', r);
            EXECUTE format('REVOKE ALL ON strategy.versions, strategy.v_current, strategy.v_history FROM %I', r);
            EXECUTE format('REVOKE ALL ON FUNCTION strategy.refuse_change(), '
                           'strategy.append_version(TEXT, DATE, TEXT, TEXT, TEXT, TEXT, DATE, TEXT, TEXT, TEXT, INT) FROM %I', r);
        END IF;
    END LOOP;
END $$;
GRANT USAGE ON SCHEMA strategy TO tv_strategy_rw;
GRANT SELECT ON strategy.v_current, strategy.v_history TO tv_strategy_rw;
GRANT EXECUTE ON FUNCTION strategy.append_version(TEXT, DATE, TEXT, TEXT, TEXT, TEXT, DATE, TEXT, TEXT, TEXT, INT)
    TO tv_strategy_rw;

COMMENT ON TABLE strategy.versions IS
    '策略版本 (strategy v1): 一个项目一版一行, 只能新增 (触发器拒改删清空)。只经 strategy.append_version 写; '
    '读走 v_current / v_history。开行级安全、没有策略, 谁都没有表的授权。';
COMMENT ON COLUMN strategy.versions.project_code IS 'TV 的项目代号 (truth_vault.projects.project_id), append_version 里查; 不建外键: 历史要比项目那一行活得久。';
COMMENT ON COLUMN strategy.versions.version_no IS '本项目第几版, 从 1 连续往上数 (append_version 里按项目排队取号)。';
COMMENT ON COLUMN strategy.versions.effective_on IS '生效日 (北京日期)。当前版 = 生效日 ≤ 北京今天里生效日最晚的, 同一天取版本号大的。';
COMMENT ON COLUMN strategy.versions.weekly_until IS '本周方向到哪天 (含这一天, 北京日期)。过了这天 v_current 的 weekly_direction 是 NULL, 写作台不带。整版不过期。';
COMMENT ON COLUMN strategy.versions.writer_notes IS '给写手的要点 (≤1500 字)。不放投流和花费 (库里拦不住, 靠页面提示和人)。';
COMMENT ON COLUMN strategy.versions.original_text IS '原文 (≤2 万字)。只在 v_history 里出现; 写作台拿不到。';
COMMENT ON COLUMN strategy.versions.doc_link IS '文档链接, 只收 http / https (≤500)。只在 v_history 里出现; 写作台拿不到。';
COMMENT ON COLUMN strategy.versions.author_name IS '谁改的, 自己填 (≤40)。面板只有一把钥匙, 认不出是谁, 只能信这一格。';
COMMENT ON COLUMN strategy.versions.reverts_to IS '回退时照哪一版再发的 (同项目里已有的版本号); 平常是 NULL。';
COMMENT ON FUNCTION strategy.append_version(TEXT, DATE, TEXT, TEXT, TEXT, TEXT, DATE, TEXT, TEXT, TEXT, INT) IS
    '唯一的写法 (strategy v1): 查必填、字数、链接、日期; 项目要在 truth_vault.projects; 按项目排队取下一个版本号; '
    '每个项目每个北京日最多 20 版。回新行的版本号。报错 SV400 / SV404 / SV429, 消息里不带填进来的内容。';
COMMENT ON VIEW strategy.v_current IS
    '每个项目当前那一版: 生效日 ≤ 北京今天里生效日最晚的, 同一天取版本号大的。本周方向过了 weekly_until 是 NULL (weekly_expired = TRUE)。'
    '不出原文和文档链接。写作台 (aw 迁移 026) 也读这一面。';
COMMENT ON VIEW strategy.v_history IS '全部版本, 含原文和文档链接 (策略面板看历史、看全文)。';

-- ── 自检: 不对就报错停下, 整份回滚 ─────────────────────────────────────
DO $$
DECLARE
    v_me  OID := (SELECT oid FROM pg_roles WHERE rolname = current_user);
    v_rw  OID := 'tv_strategy_rw'::regrole;
    v_fn  OID := 'strategy.append_version(text, date, text, text, text, text, date, text, text, text, integer)'::regprocedure;
    r     TEXT;
    obj   TEXT;
BEGIN
    IF NOT (SELECT relrowsecurity FROM pg_class WHERE oid = 'strategy.versions'::regclass) THEN
        RAISE EXCEPTION 'strategy.versions 没开行级安全';
    END IF;
    IF (SELECT count(*) FROM pg_trigger WHERE tgrelid = 'strategy.versions'::regclass AND NOT tgisinternal AND tgenabled = 'A') <> 2 THEN
        RAISE EXCEPTION 'strategy.versions 的两个只能新增的触发器不在, 或者不是 ENABLE ALWAYS';
    END IF;
    -- 属主: schema 和里面的一切都归跑这份的人。IF NOT EXISTS 会默默沿用别人先建的同名 schema / 表, 那个属主不受行级安全限制、能关触发器
    SELECT string_agg(x, ', ') INTO obj FROM (
        SELECT 'schema strategy' AS x FROM pg_namespace n WHERE n.oid = 'strategy'::regnamespace AND n.nspowner <> v_me
        UNION ALL
        SELECT c.oid::regclass::text FROM pg_class c WHERE c.relnamespace = 'strategy'::regnamespace AND c.relowner <> v_me
        UNION ALL
        SELECT p.oid::regprocedure::text FROM pg_proc p WHERE p.pronamespace = 'strategy'::regnamespace AND p.proowner <> v_me
    ) s;
    IF obj IS NOT NULL THEN
        RAISE EXCEPTION '这些不归 % 所有: %', current_user, obj;
    END IF;
    -- strategy 里任何函数都不许有 PUBLIC 的 EXECUTE (tv_strategy_rw 有 USAGE, 碰得到 PUBLIC 能执行的函数)。proacl 是 NULL 也算 PUBLIC 能执行
    SELECT string_agg(p.oid::regprocedure::text, ', ') INTO obj
      FROM pg_proc p
     WHERE p.pronamespace = 'strategy'::regnamespace AND has_function_privilege('public', p.oid, 'EXECUTE');
    IF obj IS NOT NULL THEN
        RAISE EXCEPTION 'PUBLIC 能执行 strategy 里的函数: %', obj;
    END IF;
    -- strategy 里每个 SECURITY DEFINER 函数的 search_path 都要是 pg_catalog, pg_temp (只写 '' 挡不住临时 domain, 见文件头)
    SELECT string_agg(p.oid::regprocedure::text || ' = ' || coalesce(p.proconfig::text, '(没设)'), ', ') INTO obj
      FROM pg_proc p
     WHERE p.pronamespace = 'strategy'::regnamespace AND p.prosecdef
       AND p.proconfig IS DISTINCT FROM ARRAY['search_path=pg_catalog, pg_temp'];
    IF obj IS NOT NULL THEN
        RAISE EXCEPTION 'SECURITY DEFINER 函数的 search_path 不是 pg_catalog, pg_temp: %', obj;
    END IF;
    -- 授权白名单 (aclexplode: PG16 / PG17 都认, 含 PG17 的 MAINTAIN): 除了属主自己, 只许 tv_strategy_rw 的这几样。
    --   schema 看全部授权; 表、视图、函数只看这份建的 (以后的 strategy_* 文件给它们自己的对象授权, 不在这里核)
    SELECT string_agg(x, '; ') INTO obj FROM (
        SELECT 'schema strategy → ' || CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END
               || ' ' || a.privilege_type AS x
          FROM pg_namespace n, aclexplode(n.nspacl) a
         WHERE n.oid = 'strategy'::regnamespace AND a.grantee <> n.nspowner
           AND NOT (a.grantee = v_rw AND a.privilege_type = 'USAGE')
        UNION ALL
        SELECT c.oid::regclass::text || ' → ' || CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END
               || ' ' || a.privilege_type
          FROM pg_class c, aclexplode(c.relacl) a
         WHERE c.oid IN ('strategy.versions'::regclass, 'strategy.v_current'::regclass, 'strategy.v_history'::regclass)
           AND a.grantee <> c.relowner
           AND NOT (a.grantee = v_rw AND a.privilege_type = 'SELECT' AND c.relkind = 'v')
        UNION ALL
        SELECT p.oid::regprocedure::text || ' → ' || CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END
               || ' ' || a.privilege_type
          FROM pg_proc p, aclexplode(p.proacl) a
         WHERE p.oid IN (v_fn, 'strategy.refuse_change()'::regprocedure)
           AND a.grantee <> p.proowner
           AND NOT (a.grantee = v_rw AND a.privilege_type = 'EXECUTE' AND p.oid = v_fn)
    ) s;
    IF obj IS NOT NULL THEN
        RAISE EXCEPTION '授权白名单以外的授权: %', obj;
    END IF;
    -- 列级授权和行级安全策略: 上面的 relacl 只是表级。v_history 是能自动写的视图, 谁拿到它一列的 INSERT, 就能以视图属主的身份
    --   直接往 versions 里插 (不经 append_version: 不查字数、不排队、不限每天 20 版, created_at 还能往前填); 表上一条 policy 也一样开口子。
    --   这份一条列级授权、一条 policy 都不建。重跑时上面的 REVOKE ALL 会连带收掉名单里那几个角色的列级授权; 名单外角色的、和 policy, 在这里报错停下
    SELECT string_agg(x, '; ') INTO obj FROM (
        SELECT a.attrelid::regclass::text || '.' || a.attname || ' → '
               || CASE WHEN g.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(g.grantee) END || ' ' || g.privilege_type AS x
          FROM pg_attribute a, aclexplode(a.attacl) g
         WHERE a.attrelid IN ('strategy.versions'::regclass, 'strategy.v_current'::regclass, 'strategy.v_history'::regclass)
        UNION ALL
        SELECT 'policy ' || p.polname FROM pg_policy p WHERE p.polrelid = 'strategy.versions'::regclass
    ) s;
    IF obj IS NOT NULL THEN
        RAISE EXCEPTION '列级授权或行级安全策略 (这份一条都不建): %', obj;
    END IF;
    IF NOT has_schema_privilege(v_rw, 'strategy'::regnamespace, 'USAGE')
       OR NOT has_table_privilege(v_rw, 'strategy.v_current', 'SELECT')
       OR NOT has_table_privilege(v_rw, 'strategy.v_history', 'SELECT')
       OR NOT has_function_privilege(v_rw, v_fn, 'EXECUTE') THEN
        RAISE EXCEPTION 'tv_strategy_rw 少了该有的: schema 的 USAGE、两个视图的 SELECT、append_version 的 EXECUTE';
    END IF;
    IF (SELECT rolsuper OR rolbypassrls OR rolinherit OR rolcreaterole OR rolcreatedb OR rolreplication
          FROM pg_roles WHERE oid = v_rw) THEN
        RAISE EXCEPTION 'tv_strategy_rw 的角色属性不对 (不许超级用户 / 绕行级安全 / 继承 / 建角色 / 建库 / 复制)';
    END IF;
    IF EXISTS (SELECT 1 FROM pg_auth_members m WHERE m.member = v_rw) THEN
        RAISE EXCEPTION 'tv_strategy_rw 不许在任何角色里';
    END IF;
    -- PostgREST 那几个角色不许直接或隔着别的角色切到它
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated', 'service_role', 'authenticator'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) AND pg_has_role(r, v_rw, 'MEMBER') THEN
            RAISE EXCEPTION '% 是 tv_strategy_rw 的成员 (直接或隔着别的角色)', r;
        END IF;
    END LOOP;
END $$;

COMMIT;
