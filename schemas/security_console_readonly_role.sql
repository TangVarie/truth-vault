-- ─────────────────────────────────────────────────────────────
-- security_console_readonly_role.sql  (L-21 第 ① 份, 共两份; 先跑这份)
-- 建一个只能读 /console 那 13 个看板视图的角色 tv_console_ro。照工作台 tv_workbench_ro (workbench_v1.sql ⑧) 的做法。
--
-- 为什么: 公开钥匙 (anon) 现在能读全部 v_dash_* 视图, 里面有 10 个只给登录后的 /console 用 (情绪杠杆、人性原型、
--   受众、每个项目的命中率……)。要收回 anon 对它们的读权限, 得先让 /console 换一个身份, 不然 /console 会变空。
--   这个身份不是 service_role: 它只读、只能碰下面这 13 个视图 (D-101)。
-- 这 13 个 = 只有 /console 用的 10 个 + /console 和公开页都要的 3 个 (总览、项目、系统脉搏):
--   /console 整页用一个身份读, 少给这 3 个它照样是空的。
--
-- 先后 (次序反了 /console 会变空):
--   1. 看板代码先合、先部署 (没配新变量时一切照旧)
--   2. 跑这一份
--   3. 设密码: 本机跑 python3 scripts/workbench_role_password.py, 把它打出来的那句 ALTER ROLE 里的
--      tv_workbench_ro 改成 tv_console_ro 再贴进 SQL Editor (只有校验串)。不要在 SQL Editor 里写明文密码, 会进日志。
--   4. Vercel 加变量 CONSOLE_DATABASE_URL (连接池事务模式, 端口 6543, 用户 tv_console_ro.<项目 ref>), 重新部署
--   5. 打开 /console, 最底下写着「读库身份 · 只读角色」、各块都有数
--   6. 才跑第 ② 份 security_revoke_anon_read_internal_dash_views.sql
--
-- 怎么跑: owner 在 Supabase SQL Editor (默认身份 postgres) 整份跑一次。0 元、几秒、不写任何表; 能重跑
--   (角色没有才建, 权限和注释覆盖写, 设过的密码不动)。缺哪个视图就当场停, 什么都不改。
-- 回退: 先在 Vercel 删掉 CONSOLE_DATABASE_URL 并重新部署 (第 ② 份跑过的, 先照它末尾把 anon 的读权限加回来), 再跑
--   revoke select on all tables in schema public from tv_console_ro;
--   revoke usage on schema public from tv_console_ro;
--   drop role tv_console_ro;
-- 名单守卫: dashboard/scripts/dashboard-routes.test.mjs 拿这份的名单和代码里 /console 实际读的视图逐个比。
-- ─────────────────────────────────────────────────────────────

begin;

do $$
declare
  -- /console 读的 13 个 (和 dashboard/lib/dashboard-data.ts 的 CONSOLE_QUERY_VIEWS 一样)
  console_views text[] := array[
    'v_dash_overview', 'v_dash_projects', 'v_dash_matrix', 'v_dash_lever_perf', 'v_dash_valence_matrix',
    'v_dash_archetype_perf', 'v_dash_intent_perf', 'v_dash_tier_funnel', 'v_dash_project_perf', 'v_dash_audience_perf',
    'v_dash_format_perf', 'v_dash_reach_concentration', 'v_dash_system_pulse'
  ];
  v text;
begin
  foreach v in array console_views loop
    if to_regclass(format('public.%I', v)) is null then
      raise exception '缺视图 public.%: 先跑 dashboard_views_v1 到 v7', v;
    end if;
  end loop;

  if not exists (select 1 from pg_roles where rolname = 'tv_console_ro') then
    create role tv_console_ro login noinherit nosuperuser nocreatedb nocreaterole noreplication nobypassrls
      connection limit 10;
  end if;
  alter role tv_console_ro set default_transaction_read_only = on;
  alter role tv_console_ro set statement_timeout = '8s';
  alter role tv_console_ro set search_path = public;
  comment on role tv_console_ro is
    '内部座舱 /console 服务端读看板视图的身份 (L-21)。只有 public 的 USAGE 和 13 个 v_dash_* 视图的 SELECT, 不在 authenticator 里, '
    '没有 truth_vault 的 USAGE。密码只在 Vercel 的 CONSOLE_DATABASE_URL 里。';

  -- 先全收, 再只给该给的
  revoke all on all tables in schema public from tv_console_ro;
  revoke all on schema public from tv_console_ro;
  grant usage on schema public to tv_console_ro;
  foreach v in array console_views loop
    execute format('grant select on public.%I to tv_console_ro', v);
  end loop;
end $$;

commit;

-- 跑完看这一行: 期望 can_read = 13, can_write = 0
select count(*) filter (where has_table_privilege('tv_console_ro', c.oid, 'SELECT')) as can_read,
       count(*) filter (where has_table_privilege('tv_console_ro', c.oid, 'INSERT, UPDATE, DELETE, TRUNCATE')) as can_write
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
 where n.nspname = 'public' and c.relkind in ('r', 'v', 'm', 'p', 'f');
