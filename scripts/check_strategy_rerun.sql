-- check_strategy_rerun.sql —— schemas/strategy_v1.sql 再跑一遍什么都不变 (ci.yml sql job, 策略版本那一步的最后一行)。
--   psql -v ON_ERROR_STOP=1 -q -f scripts/check_strategy_rerun.sql -f schemas/strategy_v1.sql -f scripts/check_strategy_rerun.sql
--   同一个连接里跑两次: 每次往临时表 strategy_snap 记一个 md5; 第二次记完, 两行不一样就 RAISE → 这一步红。
-- md5 盖住的: strategy 里每个关系的名字、种类、授权、行级安全; 每一列的列级授权; 表上的 policy; 每个函数的定义和授权; 视图定义;
--   触发器的定义和 ENABLE 状态; 表上的约束; schema 的授权; tv_strategy_rw 能不能登录、继不继承、连接上限和四个默认设置; 表的行数和最新一行的 created_at。
-- 反证: 两次快照之间上面任何一样变了 → 这里红 (12-08 本地试过: 中间夹一句 ALTER ROLE tv_strategy_rw LOGIN、或往表里插一行, 都红)。
-- 重跑不收 LOGIN: 本地先 ALTER ROLE tv_strategy_rw LOGIN, 再跑上面那一行 (快照、重跑、快照), 照样过, 跑完还是能登录。
CREATE TEMP TABLE IF NOT EXISTS strategy_snap (n SERIAL, h TEXT NOT NULL);
INSERT INTO strategy_snap (h)
SELECT md5(string_agg(x, E'\n' ORDER BY x)) FROM (
    SELECT 'rel:' || c.relname || ':' || c.relkind::text || ':' || coalesce(c.relacl::text, '') || ':' || c.relrowsecurity
      FROM pg_class c WHERE c.relnamespace = 'strategy'::regnamespace
    UNION ALL
    SELECT 'col:' || c.relname || '.' || a.attname || ':' || a.attacl::text
      FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
     WHERE c.relnamespace = 'strategy'::regnamespace AND a.attacl IS NOT NULL
    UNION ALL
    SELECT 'pol:' || polname || ':' || polcmd::text || ':' || polpermissive || ':' || polroles::text
      FROM pg_policy WHERE polrelid = 'strategy.versions'::regclass
    UNION ALL
    SELECT 'fn:' || p.oid::regprocedure || ':' || md5(pg_get_functiondef(p.oid)) || ':' || coalesce(p.proacl::text, '')
      FROM pg_proc p WHERE p.pronamespace = 'strategy'::regnamespace
    UNION ALL
    SELECT 'view:' || c.relname || ':' || md5(pg_get_viewdef(c.oid))
      FROM pg_class c WHERE c.relnamespace = 'strategy'::regnamespace AND c.relkind = 'v'
    UNION ALL
    SELECT 'trg:' || t.tgname || ':' || t.tgenabled::text || ':' || md5(pg_get_triggerdef(t.oid))
      FROM pg_trigger t WHERE t.tgrelid = 'strategy.versions'::regclass AND NOT t.tgisinternal
    UNION ALL
    SELECT 'con:' || conname || ':' || md5(pg_get_constraintdef(oid))
      FROM pg_constraint WHERE conrelid = 'strategy.versions'::regclass
    UNION ALL
    SELECT 'nsp:' || coalesce(nspacl::text, '') FROM pg_namespace WHERE nspname = 'strategy'
    UNION ALL
    SELECT 'role:' || rolcanlogin || rolinherit || rolconnlimit || ':'
           || coalesce((SELECT setconfig::text FROM pg_db_role_setting s WHERE s.setrole = r.oid AND s.setdatabase = 0), '')
      FROM pg_roles r WHERE rolname = 'tv_strategy_rw'
    UNION ALL
    SELECT 'rows:' || count(*) || ':' || coalesce(max(created_at)::text, '') FROM strategy.versions
) s(x);
DO $$
BEGIN
    IF (SELECT count(*) FROM strategy_snap) = 2 AND (SELECT count(DISTINCT h) FROM strategy_snap) <> 1 THEN
        RAISE EXCEPTION 'schemas/strategy_v1.sql 再跑一遍以后 strategy 变了 (md5 % → %)',
            (SELECT h FROM strategy_snap WHERE n = (SELECT min(n) FROM strategy_snap)),
            (SELECT h FROM strategy_snap WHERE n = (SELECT max(n) FROM strategy_snap));
    END IF;
END $$;
