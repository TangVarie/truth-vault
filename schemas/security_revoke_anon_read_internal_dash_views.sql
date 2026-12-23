-- ─────────────────────────────────────────────────────────────
-- security_revoke_anon_read_internal_dash_views.sql  (L-21 第 ② 份, 共两份; 后跑这份)
-- 收回公开钥匙 (anon) 和登录账号 (authenticated) 对内部看板视图的读权限。公开页 / 和 /board 要的 7 个不动。
--
-- ⚠️ 只有做完第 ① 份 (security_console_readonly_role.sql) 文件头的 1～5 步才跑这份:
--    /console 最底下写着「读库身份 · 只读角色」、各块都有数。次序反了 /console 会变空。
--    数据库看不到 Vercel 配没配好, 这份只能替你查角色建没建、权限给没给; 页面那一眼要人看。
--
-- 收哪些: public 下所有 v_dash_* 视图, 除了下面 public_views 那 7 个。今天是 11 个:
--   只有 /console 用的 10 个, 加没有页面在读的 v_dash_levers。以后新加的内部视图, 重跑这份就一起收。
-- 不动的: service_role 照旧; 三省六部和工作台不读这些视图。
--
-- 怎么跑: owner 在 Supabase SQL Editor (默认身份 postgres) 整份跑一次。0 元、几秒、不写任何表; 能重跑。
--   角色没建、角色少了哪个视图、公开页要的 7 个有一个 anon 读不到, 都当场停, 什么都不改。
-- ⚠️ 以后重跑 dashboard_views_v2 / v3 / v4 会把 anon 的读权限授回来, 要接着重跑这份。
-- 跑完马上看三页: / 和 /board 数字照旧, /console 各块都有数。
-- 回退 (立刻生效, 不用重新部署):
--   do $x$ declare v text; begin
--     for v in select viewname from pg_views where schemaname = 'public' and viewname like 'v\_dash\_%' loop
--       execute format('grant select on public.%I to anon, authenticated', v);
--     end loop;
--   end $x$;
-- 名单守卫: dashboard/scripts/dashboard-routes.test.mjs 拿 public_views 和代码里 /、/board 实际读的视图逐个比。
-- ─────────────────────────────────────────────────────────────

begin;

do $$
declare
  -- 公开页 / 和 /board 读的 7 个 (和 dashboard/lib/dashboard-data.ts 的 BOARD_QUERY_VIEWS 一样; 首页那 3 个也在里面)
  public_views text[] := array[
    'v_dash_overview', 'v_dash_projects', 'v_dash_top_hits', 'v_dash_project_tier', 'v_dash_system_pulse',
    'v_dash_monthly', 'v_dash_pub_activity'
  ];
  -- /console 读的 13 个 (和第 ① 份一样)
  console_views text[] := array[
    'v_dash_overview', 'v_dash_projects', 'v_dash_matrix', 'v_dash_lever_perf', 'v_dash_valence_matrix',
    'v_dash_archetype_perf', 'v_dash_intent_perf', 'v_dash_tier_funnel', 'v_dash_project_perf', 'v_dash_audience_perf',
    'v_dash_format_perf', 'v_dash_reach_concentration', 'v_dash_system_pulse'
  ];
  v text;
  r text;
  n int := 0;
begin
  if not exists (select 1 from pg_roles where rolname = 'tv_console_ro') then
    raise exception '角色 tv_console_ro 还没建: 先跑 security_console_readonly_role.sql, 并把 /console 换过去';
  end if;
  foreach v in array console_views loop
    if to_regclass(format('public.%I', v)) is null or not has_table_privilege('tv_console_ro', format('public.%I', v), 'SELECT') then
      raise exception 'tv_console_ro 读不到 public.%: 先重跑 security_console_readonly_role.sql', v;
    end if;
  end loop;

  for v in
    select viewname from pg_views
     where schemaname = 'public' and viewname like 'v\_dash\_%' and viewname <> all (public_views)   -- \_ 转义: _ 在 LIKE 里是通配符
     order by viewname
  loop
    foreach r in array array['anon', 'authenticated'] loop
      if exists (select 1 from pg_roles where rolname = r) then
        execute format('revoke select on public.%I from %I', v, r);
        if has_table_privilege(r, format('public.%I', v), 'SELECT') then
          raise exception '% 还读得到 public.%: 权限是从别处来的 (比如授给了 PUBLIC), 先查清', r, v;
        end if;
      end if;
    end loop;
    n := n + 1;
  end loop;

  -- 公开页要的一个都不能少: 少一个就整份退回
  if exists (select 1 from pg_roles where rolname = 'anon') then
    foreach v in array public_views loop
      if to_regclass(format('public.%I', v)) is null or not has_table_privilege('anon', format('public.%I', v), 'SELECT') then
        raise exception '公开页要用的 public.% anon 读不到, 整份不生效', v;
      end if;
    end loop;
  end if;
  raise notice '收回了 % 个内部视图的读权限', n;
end $$;

commit;

-- 跑完看这一行: 期望 anon_can_read = 7
select count(*) as anon_can_read
  from pg_views v join pg_roles r on r.rolname = 'anon'
 where v.schemaname = 'public' and v.viewname like 'v\_dash\_%'
   and has_table_privilege(r.oid, format('public.%I', v.viewname), 'SELECT');
