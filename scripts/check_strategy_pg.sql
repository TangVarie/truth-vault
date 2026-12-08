-- check_strategy_pg.sql —— schemas/strategy_v1.sql 的 CI 夹具 (owner 12-08 策略版本; ci.yml sql job 调, 迁移已经跑过两遍之后)。
--   psql -v ON_ERROR_STOP=1 -q -f scripts/check_strategy_pg.sql   (在仓库根目录跑; 任何一条对不上 → RAISE → 这一步红)
-- 全是合成数据: 项目 FAKE_strat1 … FAKE_strat5、FAKE_strat_lock (品牌、产品都是 FAKE, 品类「其他」), 作者都叫 ci, 链接都是 example.invalid。
--   项目那几行在事务外插、提交 (ON CONFLICT DO NOTHING; 后面 ci.yml 两路并发要用 FAKE_strat_lock); 其余全在一个事务里, 末尾 ROLLBACK,
--   之后再核 strategy.versions 里 FAKE_strat% 的行数和开头一样 (表只能新增, 夹具要是提交了就删不掉)。
--   因为项目那几行是提交的, 开头先核库名 (tv_ci* / tv_repair / tv_full_ci, 同 check_dash_pulse_v7_setup.sql): 连的不是一次性的 CI 库就停, 一行不写。
-- 「今天」= 临时表 t_today 里的北京日期, 和函数、视图一样按 Asia/Shanghai 从 now() 算。整份一个事务, now() 不动, 跨北京零点也不会时红时绿。
-- 会话时区故意拨到 Etc/GMT+12: CI 和生产的时区都是 UTC, 一天里有 16 个小时 CURRENT_DATE 恰好等于北京日期,
--   函数或视图改用 CURRENT_DATE / 会话时区的话这里多半还是绿的; 拨到 UTC-12 以后, 一天里有 20 个小时日期差一天, G 会红。
--
-- 守的是:
--   A0 SECURITY DEFINER 的临时 domain 洞 (单独一个事务, 放在整份最前面: plpgsql 按连接缓存编译结果, 同一连接里先调过 append_version,
--      临时 domain 就骗不到它了): 以 tv_strategy_rw 建 pg_temp.date、pg_temp.text 两个 domain, CHECK 里调一个「当前用户不是
--      tv_strategy_rw 就报错」的临时函数, 再调 append_version。search_path 是 pg_catalog, pg_temp 时函数体用的是 pg_catalog 的类型, 过;
--      只写 '' 时 DATE / TEXT 被临时 domain 顶替, 那个临时函数以 postgres 的身份跑, 报错 → 红。然后 ROLLBACK。
--   A 权限 (只看目录): anon / authenticated / service_role / tv_workbench_ro 没有 strategy 的 USAGE; 谁都没有 strategy.versions 的授权
--     (包括 tv_strategy_rw; 表级、列级都没有); tv_strategy_rw 在 strategy 里正好是 schema 的 USAGE、两个视图的 SELECT、append_version 的
--     EXECUTE 这四条 (没有 refuse_change 的 EXECUTE, 没有两个视图的增改, 列级的也没有); 三个关系上一条列级授权都没有, 表上一条 policy
--     都没有 (列级 INSERT 打在 v_history 上, 拿到的人能以视图属主的身份绕过 append_version 直接写); PUBLIC 不能执行 strategy 里任何函数;
--     两个函数的属主都是表的属主;
--     tv_strategy_rw 是 NOINHERIT、NOBYPASSRLS、不是超级用户、连接上限 3、正好四个默认设置、不在任何角色里。
--   B anon / authenticated / service_role (SET ROLE): 读 v_current、v_history、versions, 调 append_version, 全都 42501。
--   C tv_strategy_rw: FAKE_strat1 连存三版拿到 1、2、3 (第一版今天生效、只给链接; 第二版后天生效、只给原文; 第三版今天生效、
--     照第一版回退、带本周方向到大后天); 直接读 / 写 / 清空 versions、改 v_history, 全都 42501。
--   D 表的属主: 改、删、清空 versions, 经 v_history 改, 全都 SV403; 复制模式 (session_replication_role = replica) 下删也 SV403。
--   E 输入: 每个字数上限多一个字都 SV400 (内容方向 201、本周方向 201、要点 1501、原文 20001、链接 501、谁改的 41、改了什么 201、
--     项目代号 101); 每样正好卡在上限的一行收下 (生效日正好 60 天后、本周方向正好管 31 天); 下面这些都 SV400: 谁改的只有空白
--     (含全角空格)、没填生效日、链接是 javascript: / ftp:// / 中间有空格、原文和链接都没给、本周方向和到期日只给一样、到期日早于生效日
--     或晚于生效日 31 天、生效日是昨天或 61 天后、reverts_to = 0; 项目不在 truth_vault.projects、reverts_to 指向不存在的第 99 版
--     都 SV404。每条报错的消息、DETAIL、HINT 里都不许出现填进来的标记 LEAKMARK (超长的内容方向、不存在的项目代号里都带着它)。
--   F 每天 20 版: 属主先给 FAKE_strat2 插 25 行 created_at = 北京今天零点前一秒、1 行正好零点; 之后 19 次都过, 最后一次拿到 45;
--     再来一次 SV429; FAKE_strat1 这时还能存 (拿到 4): 限的是每个项目。
--   G v_current: FAKE_strat4 (第 1 版 10 天前生效、本周方向到 4 天前; 第 2 版 3 天前生效、本周方向到 3 天后; 第 3 版后天生效)
--     → 当前第 2 版、带本周方向; FAKE_strat5 (第 1 版昨天生效、本周方向到昨天; 第 2 版 5 天前生效) → 当前第 1 版 (生效日晚的赢,
--     不看版本号), 本周方向是 NULL、weekly_expired 是 TRUE; FAKE_strat1 当前是今天生效里版本号最大的第 4 版, 后天生效的第 2 版不算;
--     FAKE_strat3 只有 60 天后生效的一版, 不出现; v_current 的列正好是那 12 个, 没有原文、没有链接; 视图定义里按 Asia/Shanghai 算今天。
--   H tv_strategy_rw 经视图读得到上面这些行 (属主读表、行级安全挡不住视图属主): v_current 4 行, v_history 55 行, 原文读得全。
--
-- 反证 (改坏之后必须变红; 12-08 本地 PG16 逐条试过):
--   去掉 append_version 里的 pg_advisory_xact_lock → ci.yml 里两路并发那一行红 (第二路撞主键 23505);
--   c_daily_max 改成 21 → F 红; 每天的计数 >= 改成 > → F 红 (正好零点那一行不算了);
--   去掉两句 ENABLE ALWAYS → 文件自检先 RAISE; 自检里那一句也去掉 → D 的复制模式 DELETE 红;
--   v_current 加一列 original_text → G 红; v_current 只按 version_no 排 → G 红 (FAKE_strat5 成了第 2 版);
--   v_current 改用 CURRENT_DATE → G 红 (会话时区 UTC-12, 一天里 20 个小时);
--   去掉查 truth_vault.projects 那一段 → E 红 (FAKE_nope 过了);
--   报错消息带出项目代号或内容 (比如 SV404 那句加回 v_code) → E 红 (LEAKMARK);
--   search_path 改回 '' → 文件自检先 RAISE; 自检里那一句也去掉 → A0 红 (临时函数以 postgres 的身份跑);
--   文件里加 GRANT USAGE ON SCHEMA strategy TO anon、或去掉 REVOKE ... ALL FUNCTIONS ... FROM PUBLIC → 文件自检 RAISE (这一步在跑夹具之前就红);
--   文件的 GRANT 后面加 GRANT INSERT (change_note) ON strategy.v_history TO tv_strategy_rw、或 CREATE POLICY ... ON strategy.versions
--     → 文件自检 RAISE; 自检里那一段也去掉 → A 红。名单外的角色拿列级授权、表上有 policy (重跑收不掉的两种): ci.yml 里每次都试, 自检必须报错。

\set QUIET on
\set ON_ERROR_STOP on
SET client_min_messages = warning;
SET TimeZone = 'Etc/GMT+12';

-- 只在一次性的 CI 库上跑: 下面合成项目那几行是提交的 (并发那一步要用), 连错库 (比如 PG* 还指着生产) 会留在 truth_vault.projects 里
DO $$
BEGIN
    IF NOT (current_database() LIKE 'tv\_ci%' OR current_database() IN ('tv_repair', 'tv_full_ci')) THEN
        RAISE EXCEPTION '策略夹具只在一次性的 CI 库上跑, 现在连的是 %: 停, 什么都没改', current_database();
    END IF;
END $$;

-- ═══ 准备 (事务外, 提交): 合成项目 ═══════════════════════════════════════
INSERT INTO truth_vault.projects (project_id, brand, product, category) VALUES
    ('FAKE_strat1', 'FAKE', 'FAKE', '其他'), ('FAKE_strat2', 'FAKE', 'FAKE', '其他'), ('FAKE_strat3', 'FAKE', 'FAKE', '其他'),
    ('FAKE_strat4', 'FAKE', 'FAKE', '其他'), ('FAKE_strat5', 'FAKE', 'FAKE', '其他'), ('FAKE_strat_lock', 'FAKE', 'FAKE', '其他')
ON CONFLICT DO NOTHING;
SELECT count(*) AS strat_rows_before FROM strategy.versions WHERE project_code LIKE 'FAKE\_strat%' \gset

-- ═══ A0 临时 domain (单独一个事务; 这个连接里第一次调 append_version) ══════════
BEGIN;
SET LOCAL ROLE tv_strategy_rw;
CREATE FUNCTION pg_temp.must_be_caller() RETURNS pg_catalog.bool LANGUAGE plpgsql AS $$
BEGIN
    IF current_user <> 'tv_strategy_rw' THEN
        RAISE EXCEPTION 'A0: 调用方的临时代码以 % 的身份跑了 (append_version 的 search_path 要是 pg_catalog, pg_temp)', current_user;
    END IF;
    RETURN true;
END $$;
CREATE DOMAIN pg_temp.date AS pg_catalog.date CHECK (pg_temp.must_be_caller());
CREATE DOMAIN pg_temp.text AS pg_catalog.text CHECK (pg_temp.must_be_caller());
SELECT strategy.append_version('FAKE_strat1', (pg_catalog.now() AT TIME ZONE 'Asia/Shanghai')::pg_catalog.date, 'x', 'ci', 'x',
                               p_doc_link => 'https://example.invalid/a0') AS a0_no \gset
ROLLBACK;

-- ═══ 其余全在一个事务里, 末尾 ROLLBACK ═══════════════════════════════════
BEGIN;
CREATE TEMP TABLE t_today ON COMMIT DROP AS SELECT (now() AT TIME ZONE 'Asia/Shanghai')::date AS d;
GRANT SELECT ON t_today TO PUBLIC;

-- 跑一句, 要报 p_state; 报错消息、DETAIL、HINT 里不许有 LEAKMARK
CREATE FUNCTION pg_temp.expect(p_case TEXT, p_sql TEXT, p_state TEXT) RETURNS VOID LANGUAGE plpgsql AS $$
DECLARE
    v_state  TEXT;
    v_msg    TEXT;
    v_detail TEXT;
    v_hint   TEXT;
BEGIN
    BEGIN
        EXECUTE p_sql;
    EXCEPTION WHEN OTHERS THEN
        GET STACKED DIAGNOSTICS v_state = RETURNED_SQLSTATE, v_msg = MESSAGE_TEXT, v_detail = PG_EXCEPTION_DETAIL, v_hint = PG_EXCEPTION_HINT;
        IF v_state <> p_state THEN
            RAISE EXCEPTION '%: 该报 %, 实得 % (%)', p_case, p_state, v_state, v_msg;
        END IF;
        IF strpos(concat_ws(' ', v_msg, v_detail, v_hint), 'LEAKMARK') > 0 THEN
            RAISE EXCEPTION '%: 报错里带出了填进来的内容: % / % / %', p_case, v_msg, v_detail, v_hint;
        END IF;
        RETURN;
    END;
    RAISE EXCEPTION '%: 该报 %, 却过了', p_case, p_state;
END $$;
GRANT EXECUTE ON FUNCTION pg_temp.expect(TEXT, TEXT, TEXT) TO PUBLIC;   -- 下面以 anon 等身份调它

-- ═══ A 权限 (只看目录) ═══════════════════════════════════════════════════
DO $$
DECLARE
    v_rw  OID := 'tv_strategy_rw'::regrole;
    r     TEXT;
    got   TEXT;
BEGIN
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated', 'service_role', 'tv_workbench_ro'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            IF has_schema_privilege(r, 'strategy', 'USAGE, CREATE') THEN
                RAISE EXCEPTION 'A: % 有 strategy 的 USAGE 或 CREATE', r;
            END IF;
            IF has_table_privilege(r, 'strategy.versions', 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER')
               OR has_table_privilege(r, 'strategy.v_current', 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER')
               OR has_table_privilege(r, 'strategy.v_history', 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER')
               -- has_table_privilege 只看表级; 列级的另问 (v_history 一列的 INSERT 就能以视图属主的身份写进 versions)
               OR has_any_column_privilege(r, 'strategy.versions', 'SELECT, INSERT, UPDATE, REFERENCES')
               OR has_any_column_privilege(r, 'strategy.v_current', 'SELECT, INSERT, UPDATE, REFERENCES')
               OR has_any_column_privilege(r, 'strategy.v_history', 'SELECT, INSERT, UPDATE, REFERENCES') THEN
                RAISE EXCEPTION 'A: % 对 strategy 的表或视图有权限 (表级或列级)', r;
            END IF;
        END IF;
    END LOOP;
    -- 表上除了属主自己, 谁的授权都没有 (表级、列级都没有)
    SELECT string_agg(pg_get_userbyid(a.grantee) || ' ' || a.privilege_type, ', ') INTO got
      FROM pg_class c, aclexplode(c.relacl) a
     WHERE c.oid = 'strategy.versions'::regclass AND a.grantee <> c.relowner;
    IF got IS NOT NULL
       OR has_table_privilege(v_rw, 'strategy.versions', 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER')
       OR has_any_column_privilege(v_rw, 'strategy.versions', 'SELECT, INSERT, UPDATE, REFERENCES') THEN
        RAISE EXCEPTION 'A: strategy.versions 上有属主以外的授权: %', coalesce(got, 'tv_strategy_rw');
    END IF;
    -- 三个关系上一条列级授权都没有, 表上一条 policy 都没有 (开行级安全、没有策略)
    SELECT string_agg(x, ', ') INTO got FROM (
        SELECT a.attrelid::regclass::text || '.' || a.attname || ':' || pg_get_userbyid(g.grantee) || ' ' || g.privilege_type AS x
          FROM pg_attribute a, aclexplode(a.attacl) g
         WHERE a.attrelid IN ('strategy.versions'::regclass, 'strategy.v_current'::regclass, 'strategy.v_history'::regclass)
        UNION ALL
        SELECT 'policy ' || p.polname FROM pg_policy p WHERE p.polrelid = 'strategy.versions'::regclass
    ) s;
    IF got IS NOT NULL THEN
        RAISE EXCEPTION 'A: strategy 里有列级授权或 policy: %', got;
    END IF;
    -- tv_strategy_rw 在 strategy 里正好这四条
    SELECT string_agg(x, ' | ' ORDER BY x) INTO got FROM (
        SELECT 'schema:' || a.privilege_type AS x
          FROM pg_namespace n, aclexplode(n.nspacl) a WHERE n.oid = 'strategy'::regnamespace AND a.grantee = v_rw
        UNION ALL
        SELECT c.relname || ':' || a.privilege_type
          FROM pg_class c, aclexplode(c.relacl) a WHERE c.relnamespace = 'strategy'::regnamespace AND a.grantee = v_rw
        UNION ALL
        SELECT p.proname || ':' || a.privilege_type
          FROM pg_proc p, aclexplode(p.proacl) a WHERE p.pronamespace = 'strategy'::regnamespace AND a.grantee = v_rw
    ) s;
    IF got IS DISTINCT FROM 'append_version:EXECUTE | schema:USAGE | v_current:SELECT | v_history:SELECT' THEN
        RAISE EXCEPTION 'A: tv_strategy_rw 在 strategy 里的授权该是四条, 实得 %', got;
    END IF;
    IF has_function_privilege(v_rw, 'strategy.refuse_change()', 'EXECUTE')
       OR has_table_privilege(v_rw, 'strategy.v_history', 'INSERT, UPDATE, DELETE, TRUNCATE')
       OR has_any_column_privilege(v_rw, 'strategy.v_history', 'INSERT, UPDATE, REFERENCES')
       OR has_any_column_privilege(v_rw, 'strategy.v_current', 'INSERT, UPDATE, REFERENCES')
       OR has_schema_privilege(v_rw, 'strategy', 'CREATE') THEN
        RAISE EXCEPTION 'A: tv_strategy_rw 能执行 refuse_change、能改 v_history / v_current (表级或列级) 或能在 strategy 里建东西';
    END IF;
    SELECT string_agg(p.proname, ', ') INTO got
      FROM pg_proc p WHERE p.pronamespace = 'strategy'::regnamespace AND has_function_privilege('public', p.oid, 'EXECUTE');
    IF got IS NOT NULL THEN
        RAISE EXCEPTION 'A: PUBLIC 能执行 strategy 里的函数: %', got;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_proc p WHERE p.pronamespace = 'strategy'::regnamespace
                AND p.proowner <> (SELECT relowner FROM pg_class WHERE oid = 'strategy.versions'::regclass)) THEN
        RAISE EXCEPTION 'A: strategy 里有函数的属主不是表的属主';
    END IF;
    IF (SELECT rolsuper OR rolinherit OR rolbypassrls OR rolconnlimit <> 3 FROM pg_roles WHERE oid = v_rw) THEN
        RAISE EXCEPTION 'A: tv_strategy_rw 的角色属性不对 (要 NOSUPERUSER、NOINHERIT、NOBYPASSRLS、连接上限 3)';
    END IF;
    SELECT array_to_string(s.setconfig, ' | ') INTO got
      FROM pg_db_role_setting s WHERE s.setrole = v_rw AND s.setdatabase = 0;
    IF got IS DISTINCT FROM 'statement_timeout=8s | lock_timeout=5s | idle_in_transaction_session_timeout=15s | search_path=strategy' THEN
        RAISE EXCEPTION 'A: tv_strategy_rw 的默认设置该是四个, 实得 %', got;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_auth_members m WHERE m.member = v_rw) THEN
        RAISE EXCEPTION 'A: tv_strategy_rw 在别的角色里';
    END IF;
END $$;

-- ═══ B PostgREST 的三个角色一样都碰不到 ═══════════════════════════════════
SET LOCAL ROLE anon;
DO $$
BEGIN
    PERFORM pg_temp.expect('B anon 读 v_current', 'SELECT * FROM strategy.v_current', '42501');
    PERFORM pg_temp.expect('B anon 读 v_history', 'SELECT * FROM strategy.v_history', '42501');
    PERFORM pg_temp.expect('B anon 读 versions', 'SELECT * FROM strategy.versions', '42501');
    PERFORM pg_temp.expect('B anon 调 append_version',
        $q$SELECT strategy.append_version('FAKE_strat1', (SELECT d FROM t_today), 'x', 'ci', 'x', p_doc_link => 'https://example.invalid/b')$q$, '42501');
END $$;
SET LOCAL ROLE authenticated;
DO $$
BEGIN
    PERFORM pg_temp.expect('B authenticated 读 v_current', 'SELECT * FROM strategy.v_current', '42501');
    PERFORM pg_temp.expect('B authenticated 读 v_history', 'SELECT * FROM strategy.v_history', '42501');
    PERFORM pg_temp.expect('B authenticated 读 versions', 'SELECT * FROM strategy.versions', '42501');
    PERFORM pg_temp.expect('B authenticated 调 append_version',
        $q$SELECT strategy.append_version('FAKE_strat1', (SELECT d FROM t_today), 'x', 'ci', 'x', p_doc_link => 'https://example.invalid/b')$q$, '42501');
END $$;
SET LOCAL ROLE service_role;
DO $$
BEGIN
    PERFORM pg_temp.expect('B service_role 读 v_current', 'SELECT * FROM strategy.v_current', '42501');
    PERFORM pg_temp.expect('B service_role 读 v_history', 'SELECT * FROM strategy.v_history', '42501');
    PERFORM pg_temp.expect('B service_role 读 versions', 'SELECT * FROM strategy.versions', '42501');
    PERFORM pg_temp.expect('B service_role 调 append_version',
        $q$SELECT strategy.append_version('FAKE_strat1', (SELECT d FROM t_today), 'x', 'ci', 'x', p_doc_link => 'https://example.invalid/b')$q$, '42501');
END $$;
RESET ROLE;

-- ═══ C tv_strategy_rw 存三版; 表本身碰不到 ═════════════════════════════════
SET LOCAL ROLE tv_strategy_rw;
DO $$
DECLARE
    v_d DATE := (SELECT t.d FROM t_today t);
    n1  INT;
    n2  INT;
    n3  INT;
BEGIN
    n1 := strategy.append_version('FAKE_strat1', v_d, '合成内容方向一', 'ci', '第一版', p_doc_link => 'https://example.invalid/s1');
    n2 := strategy.append_version('FAKE_strat1', v_d + 2, '合成内容方向二', 'ci', '第二版', p_original_text => '合成原文二');
    n3 := strategy.append_version('FAKE_strat1', v_d, '合成内容方向一', 'ci', '照第一版回退',
                                  p_weekly_direction => '合成本周方向', p_weekly_until => v_d + 3,
                                  p_doc_link => 'https://example.invalid/s1', p_reverts_to => 1);
    IF (n1, n2, n3) IS DISTINCT FROM (1, 2, 3) THEN
        RAISE EXCEPTION 'C: FAKE_strat1 连存三版该拿到 1、2、3, 实得 %、%、%', n1, n2, n3;
    END IF;
    PERFORM pg_temp.expect('C tv_strategy_rw 直接读表', 'SELECT * FROM strategy.versions', '42501');
    PERFORM pg_temp.expect('C tv_strategy_rw 直接插表',
        $q$INSERT INTO strategy.versions (project_code, version_no, effective_on, content_direction, doc_link, author_name, change_note)
           VALUES ('FAKE_strat1', 99, (SELECT d FROM t_today), 'x', 'https://example.invalid/c', 'ci', 'x')$q$, '42501');
    PERFORM pg_temp.expect('C tv_strategy_rw 清空表', 'TRUNCATE strategy.versions', '42501');
    PERFORM pg_temp.expect('C tv_strategy_rw 经 v_history 改', $q$UPDATE strategy.v_history SET change_note = 'x' WHERE project_code = 'FAKE_strat1'$q$, '42501');
END $$;
RESET ROLE;

-- ═══ D 表的属主也改不了、删不了、清不了 ═══════════════════════════════════
DO $$
BEGIN
    PERFORM pg_temp.expect('D 属主改', $q$UPDATE strategy.versions SET change_note = 'x' WHERE project_code = 'FAKE_strat1'$q$, 'SV403');
    PERFORM pg_temp.expect('D 属主删', $q$DELETE FROM strategy.versions WHERE project_code = 'FAKE_strat1'$q$, 'SV403');
    PERFORM pg_temp.expect('D 属主清空', 'TRUNCATE strategy.versions', 'SV403');
    PERFORM pg_temp.expect('D 属主经 v_history 改', $q$UPDATE strategy.v_history SET change_note = 'x' WHERE project_code = 'FAKE_strat1'$q$, 'SV403');
END $$;
SET LOCAL session_replication_role = replica;
DO $$
BEGIN
    PERFORM pg_temp.expect('D 复制模式下属主删', $q$DELETE FROM strategy.versions WHERE project_code = 'FAKE_strat1'$q$, 'SV403');
END $$;
SET LOCAL session_replication_role = origin;

-- ═══ E 输入 (以 tv_strategy_rw 调; 都打在 FAKE_strat3 上) ═══════════════════
SET LOCAL ROLE tv_strategy_rw;
DO $$
DECLARE
    v_d  DATE := (SELECT t.d FROM t_today t);
    -- 只差一个参数的调用: %1$L 生效日 %2$L 内容方向 %3$L 谁改的 %4$L 改了什么, 其余的从 %5$s 起直接拼
    c    TEXT := 'SELECT strategy.append_version(''FAKE_strat3'', %1$L::date, %2$L, %3$L, %4$L%5$s)';
    link TEXT := ', p_doc_link => ''https://example.invalid/e''';
    n    INT;
BEGIN
    -- 每个上限多一个字
    PERFORM pg_temp.expect('E 内容方向 201 字', format(c, v_d, 'LEAKMARK' || repeat('字', 193), 'ci', 'x', link), 'SV400');
    PERFORM pg_temp.expect('E 本周方向 201 字',
        format(c, v_d, 'x', 'ci', 'x', link || format(', p_weekly_direction => %L, p_weekly_until => %L::date', repeat('周', 201), v_d)), 'SV400');
    PERFORM pg_temp.expect('E 要点 1501 字', format(c, v_d, 'x', 'ci', 'x', link || format(', p_writer_notes => %L', repeat('要', 1501))), 'SV400');
    PERFORM pg_temp.expect('E 原文 20001 字', format(c, v_d, 'x', 'ci', 'x', format(', p_original_text => %L', repeat('原', 20001))), 'SV400');
    PERFORM pg_temp.expect('E 链接 501 字',
        format(c, v_d, 'x', 'ci', 'x', format(', p_doc_link => %L', 'https://example.invalid/' || repeat('a', 477))), 'SV400');
    PERFORM pg_temp.expect('E 谁改的 41 字', format(c, v_d, 'x', repeat('人', 41), 'x', link), 'SV400');
    PERFORM pg_temp.expect('E 改了什么 201 字', format(c, v_d, 'x', 'ci', repeat('改', 201), link), 'SV400');
    PERFORM pg_temp.expect('E 项目代号 101 字',
        format('SELECT strategy.append_version(%L, %L::date, ''x'', ''ci'', ''x''%s)', 'FAKE_' || repeat('x', 96), v_d, link), 'SV400');
    -- 正好卡在上限: 收下
    n := strategy.append_version('FAKE_strat3', v_d + 60, repeat('内', 200), repeat('人', 40), repeat('改', 200),
                                 p_weekly_direction => repeat('周', 200), p_weekly_until => v_d + 60 + 31,
                                 p_writer_notes => repeat('要', 1500), p_original_text => repeat('原', 20000),
                                 p_doc_link => 'https://example.invalid/' || repeat('a', 476));
    IF n IS DISTINCT FROM 1 THEN
        RAISE EXCEPTION 'E: 卡在上限的那一版该收下、拿到 1, 实得 %', n;
    END IF;
    -- 别的输入错
    PERFORM pg_temp.expect('E 谁改的只有空白', format(c, v_d, 'x', E' \t' || chr(12288), 'x', link), 'SV400');
    PERFORM pg_temp.expect('E 没填生效日', format(c, NULL, 'x', 'ci', 'x', link), 'SV400');
    PERFORM pg_temp.expect('E javascript 链接', format(c, v_d, 'x', 'ci', 'x', ', p_doc_link => ''javascript:alert(1)'''), 'SV400');
    PERFORM pg_temp.expect('E ftp 链接', format(c, v_d, 'x', 'ci', 'x', ', p_doc_link => ''ftp://x'''), 'SV400');
    PERFORM pg_temp.expect('E 链接中间有空格', format(c, v_d, 'x', 'ci', 'x', ', p_doc_link => ''https://a b'''), 'SV400');
    PERFORM pg_temp.expect('E 原文和链接都没给', format(c, v_d, 'x', 'ci', 'x', ''), 'SV400');
    PERFORM pg_temp.expect('E 只给本周方向', format(c, v_d, 'x', 'ci', 'x', link || ', p_weekly_direction => ''w'''), 'SV400');
    PERFORM pg_temp.expect('E 只给本周到期日', format(c, v_d, 'x', 'ci', 'x', link || format(', p_weekly_until => %L::date', v_d + 3)), 'SV400');
    PERFORM pg_temp.expect('E 到期日早于生效日',
        format(c, v_d + 5, 'x', 'ci', 'x', link || format(', p_weekly_direction => ''w'', p_weekly_until => %L::date', v_d + 4)), 'SV400');
    PERFORM pg_temp.expect('E 到期日晚于生效日 32 天',
        format(c, v_d, 'x', 'ci', 'x', link || format(', p_weekly_direction => ''w'', p_weekly_until => %L::date', v_d + 32)), 'SV400');
    PERFORM pg_temp.expect('E 生效日是昨天', format(c, v_d - 1, 'x', 'ci', 'x', link), 'SV400');
    PERFORM pg_temp.expect('E 生效日 61 天后', format(c, v_d + 61, 'x', 'ci', 'x', link), 'SV400');
    PERFORM pg_temp.expect('E reverts_to = 0', format(c, v_d, 'x', 'ci', 'x', link || ', p_reverts_to => 0'), 'SV400');
    PERFORM pg_temp.expect('E 项目不在 truth_vault.projects',
        format('SELECT strategy.append_version(''FAKE_nope'', %L::date, ''x'', ''ci'', ''x''%s)', v_d, link), 'SV404');
    PERFORM pg_temp.expect('E 项目代号带标记、不存在',
        format('SELECT strategy.append_version(''FAKE_LEAKMARK_nope'', %L::date, ''x'', ''ci'', ''x''%s)', v_d, link), 'SV404');
    PERFORM pg_temp.expect('E reverts_to 指向不存在的第 99 版',
        format('SELECT strategy.append_version(''FAKE_strat1'', %L::date, ''x'', ''ci'', ''x''%s, p_reverts_to => 99)', v_d, link), 'SV404');
END $$;
RESET ROLE;

-- ═══ F 每个项目每个北京日 20 版 ═════════════════════════════════════════
-- 属主直接插: 25 行在北京今天零点前一秒 (昨天的, 不算), 1 行正好零点 (今天的第 1 版)
INSERT INTO strategy.versions (project_code, version_no, effective_on, content_direction, doc_link, author_name, change_note, created_at)
SELECT 'FAKE_strat2', g, t.d - 1, '合成内容方向', 'https://example.invalid/f', 'ci', '属主插的',
       (t.d::timestamp AT TIME ZONE 'Asia/Shanghai') - CASE WHEN g <= 25 THEN interval '1 second' ELSE interval '0' END
  FROM t_today t, generate_series(1, 26) g;
SET LOCAL ROLE tv_strategy_rw;
DO $$
DECLARE
    v_d DATE := (SELECT t.d FROM t_today t);
    n   INT;
BEGIN
    FOR i IN 1..19 LOOP
        n := strategy.append_version('FAKE_strat2', v_d, '合成内容方向', 'ci', format('今天第 %s 次', i + 1),
                                     p_doc_link => 'https://example.invalid/f');
    END LOOP;
    IF n IS DISTINCT FROM 45 THEN
        RAISE EXCEPTION 'F: 今天第 20 版该拿到 45, 实得 %', n;
    END IF;
    PERFORM pg_temp.expect('F 今天第 21 版',
        format('SELECT strategy.append_version(''FAKE_strat2'', %L::date, ''x'', ''ci'', ''x'', p_doc_link => ''https://example.invalid/f'')', v_d), 'SV429');
    n := strategy.append_version('FAKE_strat1', v_d, '合成内容方向四', 'ci', '第四版', p_doc_link => 'https://example.invalid/s4');
    IF n IS DISTINCT FROM 4 THEN
        RAISE EXCEPTION 'F: 限的是每个项目, FAKE_strat1 这时该还能存、拿到 4, 实得 %', n;
    END IF;
END $$;
RESET ROLE;

-- ═══ G v_current ═══════════════════════════════════════════════════════
INSERT INTO strategy.versions (project_code, version_no, effective_on, weekly_until, content_direction, weekly_direction,
                               doc_link, author_name, change_note)
SELECT x.code, x.no, t.d + x.eff, t.d + x.until, '合成内容方向', CASE WHEN x.until IS NOT NULL THEN format('合成本周方向 %s-%s', x.code, x.no) END,
       'https://example.invalid/g', 'ci', '属主插的'
  FROM t_today t,
       (VALUES ('FAKE_strat4', 1, -10, -4), ('FAKE_strat4', 2, -3, 3), ('FAKE_strat4', 3, 2, NULL),
               ('FAKE_strat5', 1, -1, -1), ('FAKE_strat5', 2, -5, NULL)) AS x(code, no, eff, until);
DO $$
DECLARE
    got TEXT;
BEGIN
    SELECT string_agg(format('%s:%s:%s:%s', c.project_code, c.version_no, coalesce(c.weekly_direction, '-'), c.weekly_expired),
                      ' | ' ORDER BY c.project_code) INTO got
      FROM strategy.v_current c WHERE c.project_code ~ '^FAKE_strat[0-9]$';
    IF got IS DISTINCT FROM 'FAKE_strat1:4:-:f | FAKE_strat2:45:-:f | FAKE_strat4:2:合成本周方向 FAKE_strat4-2:f | FAKE_strat5:1:-:t' THEN
        RAISE EXCEPTION 'G: v_current 对不上, 实得 %', got;
    END IF;
    SELECT string_agg(a.attname, ',' ORDER BY a.attnum) INTO got
      FROM pg_attribute a WHERE a.attrelid = 'strategy.v_current'::regclass AND a.attnum > 0 AND NOT a.attisdropped;
    IF got IS DISTINCT FROM
       'project_code,version_no,effective_on,weekly_until,content_direction,weekly_direction,weekly_expired,writer_notes,author_name,change_note,reverts_to,created_at' THEN
        RAISE EXCEPTION 'G: v_current 的列该是那 12 个 (没有原文和链接), 实得 %', got;
    END IF;
    IF strpos(pg_get_viewdef('strategy.v_current'::regclass), 'Asia/Shanghai') = 0 THEN
        RAISE EXCEPTION 'G: v_current 没按 Asia/Shanghai 算今天';
    END IF;
END $$;

-- ═══ H tv_strategy_rw 经视图读 ═══════════════════════════════════════════
SET LOCAL ROLE tv_strategy_rw;
DO $$
DECLARE
    n_cur  INT := (SELECT count(*) FROM strategy.v_current WHERE project_code ~ '^FAKE_strat[0-9]$');
    n_hist INT := (SELECT count(*) FROM strategy.v_history WHERE project_code ~ '^FAKE_strat[0-9]$');
    orig   TEXT := (SELECT original_text FROM strategy.v_history WHERE project_code = 'FAKE_strat1' AND version_no = 2);
    big    INT := (SELECT char_length(original_text) FROM strategy.v_history WHERE project_code = 'FAKE_strat3' AND version_no = 1);
BEGIN
    IF (n_cur, n_hist, orig, big) IS DISTINCT FROM (4, 55, '合成原文二', 20000) THEN
        RAISE EXCEPTION 'H: tv_strategy_rw 经视图该读到 v_current 4 行、v_history 55 行、原文全文, 实得 % / % / % / %', n_cur, n_hist, orig, big;
    END IF;
END $$;
RESET ROLE;

ROLLBACK;

-- ═══ 收尾: 夹具一行没留 ═════════════════════════════════════════════════
SELECT count(*) AS strat_rows_after FROM strategy.versions WHERE project_code LIKE 'FAKE\_strat%' \gset
SELECT :strat_rows_before = :strat_rows_after AS strat_rows_same \gset
\if :strat_rows_same
\else
    DO $$ BEGIN RAISE EXCEPTION 'ROLLBACK 以后 strategy.versions 里 FAKE_strat%% 的行数变了 (表只能新增, 夹具提交的行删不掉)'; END $$;
\endif
