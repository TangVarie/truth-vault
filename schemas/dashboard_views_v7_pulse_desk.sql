-- ─────────────────────────────────────────────────────────────
-- dashboard_views_v7_pulse_desk.sql
-- 看板「系统脉搏」第 7 版: v_dash_system_pulse 在 v5 的 18 列后面加 6 列 —— /console 写作台那盏灯
-- 换成真在跑的信号, 「端口在线」按三个夜跑心跳的时间判 (D-170 工程第 8 条 / AU-S7b; 批 4 ⑥)。
--
-- 新列:
--   desk_lineage_n   带写作台血缘的帖数 (truth_vault.notes.source_autowriter_version_id 不空)
--   desk_sync_last   写作台对照最近一次被碰 = greatest(max(updated_at), max(gate_at)) over autowriter.tv_note_links
--                    (aw 的 tv-sync 每晚把范围内每一行的 gate_at 都刷一遍, 没新帖也刷; updated_at 是对照本身改了)
--   sync_run_last    飞书同步最近一次完整扫完 = max(completed_at) over truth_vault.note_sync_runs (v1_25)
--   desk_state / sync_run_state / snaps_state
--                    上面两个时间和 v5 的 snaps_last 各判一个状态词, 对 now() 算:
--                    36 小时内 (含正好 36 小时) 'online'; 72 小时内 (含正好 72 小时) 'stale'; 更久 'down'; 没信号 'none'
-- 只判这三个: 它们每晚都写, 没新数据也写。ssll / 入库 / essence 是有新帖才动的 (60 天里隔 3 天以上没动的:
--   ssll 9 次、入库 5 次、essence 3 次), 照 AU-S7b 字面判会在没出事的日子变黄变红, 所以看板上只显示时间、不判。
-- metric_snapshots.collected_at 是不带时区的 UTC 时间, 这里显式按 UTC 读 (AT TIME ZONE 'UTC'),
--   会话时区换了 (比如 PostgREST 设了别的时区) 状态也不跟着变。
--
-- 用 CREATE OR REPLACE: v5 的 18 列名字、类型、顺序都不动, 视图 oid 和权限 (anon 只读) 原样留着。
--   ⚠️ 不要改成 DROP VIEW + CREATE: Supabase 的默认授权会把 anon 的写权限 (INSERT / UPDATE / DELETE / TRUNCATE)
--   重新发回来 (verify #106 变红), 要重跑 security_revoke_anon_write_dash_views.sql 才收得回。CI 夹具钉住 oid 不变。
-- 前提: notes_v1_25 (note_sync_runs) 跑过; aw 迁移 009 (tv_note_links.updated_at) 和 020 (gate_at) 跑过。缺了就停, 什么都不改。
-- 要用视图属主跑 (Supabase SQL Editor 的默认身份 postgres; 它有 BYPASSRLS): 视图以属主身份读底表 (security_invoker = false),
--   tv_note_links 和 note_sync_runs 都开着 RLS、没有 policy, 换一个不能绕 RLS 的属主, 两个时间永远是空、状态永远 'none', 不报错。
--   所以先验属主, 不够格当场停。
--
-- 看板 (dashboard/lib/dashboard-data.ts) 读到 desk_state 这个键才用新灯, 读不到照旧灯: 这份文件跑之前、之后代码都能用。
-- 0 元、几秒、只换视图定义, 不写任何表 (不用备份); 能重跑。最后一句是提交之后的回读 (SQL Editor 只显示最后一个结果);
--   跑完再对照 verify_supabase_state.sql #113 (期望 6)。
-- 守卫: scripts/check_dash_pulse_v7.sql (CI 夹具, 36 / 72 小时边界、三个心跳各自的取法、oid 和权限)、
--       scripts/check_console_pulse.py (前 18 列和 v5 逐个一样、看板读不到新列照旧灯)。
-- ─────────────────────────────────────────────────────────────

begin;

do $$
declare owner_ok boolean;
begin
  if to_regclass('truth_vault.note_sync_runs') is null then
    raise exception 'truth_vault.note_sync_runs 不在: 先跑 schemas/notes_v1_25_sync_runs.sql (Step 0)。什么都没改';
  end if;
  if (select count(*) from pg_attribute
      where attrelid = to_regclass('autowriter.tv_note_links') and attname in ('updated_at', 'gate_at') and not attisdropped) <> 2 then
    raise exception 'autowriter.tv_note_links 缺 updated_at 或 gate_at: 先跑 aw 迁移 009 / 020。什么都没改';
  end if;
  select r.rolsuper or r.rolbypassrls into owner_ok
  from pg_roles r
  where r.oid = coalesce((select relowner from pg_class where oid = to_regclass('public.v_dash_system_pulse')),
                         (select oid from pg_roles where rolname = current_user));
  if not coalesce(owner_ok, false) then
    raise exception 'v_dash_system_pulse 的属主不能绕 RLS: 新列会永远是空。用 postgres 跑 (SQL Editor 默认身份)。什么都没改';
  end if;
end $$;

create or replace view public.v_dash_system_pulse with (security_invoker = false) as
with hb as (
  select
    (select greatest(max(updated_at), max(gate_at)) from autowriter.tv_note_links)  as desk_sync_last,
    (select max(completed_at) from truth_vault.note_sync_runs)                      as sync_run_last,
    ((select max(collected_at) from truth_vault.metric_snapshots) at time zone 'UTC') as snaps_utc
)
select
  (select count(*)                  from truth_vault.notes)                                        as notes_total,
  (select max(updated_at)           from truth_vault.notes)                                        as last_update,
  (select max(ingested_at)          from truth_vault.notes)                                        as last_ingest,
  (select count(*)                  from truth_vault.notes where feishu_record_id is not null)     as feishu_n,
  (select count(*)                  from truth_vault.notes where essence_annotated_at is not null) as annotated_n,
  (select max(essence_annotated_at) from truth_vault.notes)                                        as annotated_last,
  (select count(*)                  from truth_vault.notes where synced_to_ssll_at is not null)    as ssll_n,
  (select max(synced_to_ssll_at)    from truth_vault.notes)                                        as ssll_last,
  (select count(*)                  from truth_vault.notes where synced_to_aw_at is not null)      as aw_n,
  (select max(synced_to_aw_at)      from truth_vault.notes)                                        as aw_last,
  (select count(distinct account_id) from truth_vault.notes)                                       as accounts_n,
  (select count(*)                  from truth_vault.metric_snapshots)                             as snaps_n,
  (select max(collected_at)         from truth_vault.metric_snapshots)                             as snaps_last,
  (select count(*)                  from truth_vault.audit_log)                                     as audit_n,
  (select max(occurred_at)          from truth_vault.audit_log)                                     as audit_last,
  (select count(*)                  from truth_vault.projects)                                      as projects_n,
  (select count(*)                  from public.pipeline_runs)                                      as pipeline_runs_n,
  now()                                                                                             as server_now,
  -- ── v7 新加的 6 列 (只能加在末尾) ──
  (select count(*) from truth_vault.notes where source_autowriter_version_id is not null)          as desk_lineage_n,
  hb.desk_sync_last                                                                                 as desk_sync_last,
  hb.sync_run_last                                                                                  as sync_run_last,
  case when hb.desk_sync_last is null then 'none'
       when hb.desk_sync_last >= now() - interval '36 hours' then 'online'
       when hb.desk_sync_last >= now() - interval '72 hours' then 'stale'
       else 'down' end                                                                              as desk_state,
  case when hb.sync_run_last is null then 'none'
       when hb.sync_run_last >= now() - interval '36 hours' then 'online'
       when hb.sync_run_last >= now() - interval '72 hours' then 'stale'
       else 'down' end                                                                              as sync_run_state,
  case when hb.snaps_utc is null then 'none'
       when hb.snaps_utc >= now() - interval '36 hours' then 'online'
       when hb.snaps_utc >= now() - interval '72 hours' then 'stale'
       else 'down' end                                                                              as snaps_state
from hb;

comment on view public.v_dash_system_pulse is
  '看板系统脉搏:数据新鲜度 + 各接口/板块真实同步状态(单行)。v7 (D-170 工程第 8 条 / AU-S7b) 末尾加写作台血缘和三个夜跑心跳的状态。';
comment on column public.v_dash_system_pulse.aw_n is
  '已退役 (D-038 通道 2 改成馆员 pull, synced_to_aw_at 不再写)。看板不读; 只为 CREATE OR REPLACE 保住 v5 的列才留着。';
comment on column public.v_dash_system_pulse.aw_last is
  '已退役 (D-038 通道 2)。看板不读; 只为 CREATE OR REPLACE 保住 v5 的列才留着。';
comment on column public.v_dash_system_pulse.desk_lineage_n is
  '带写作台血缘的帖数 (notes.source_autowriter_version_id 不空; aw tv-sync 回填)。';
comment on column public.v_dash_system_pulse.desk_sync_last is
  '写作台对照最近一次被碰: greatest(max(updated_at), max(gate_at)) over autowriter.tv_note_links (tv-sync 每晚刷 gate_at)。';
comment on column public.v_dash_system_pulse.sync_run_last is
  '飞书同步最近一次完整扫完: max(completed_at) over truth_vault.note_sync_runs (v1_25; 只认扫完的, 不看 started_at)。';
comment on column public.v_dash_system_pulse.desk_state is
  'desk_sync_last 的状态 (AU-S7b): 36 小时内含边界 online / 72 小时内含边界 stale / 更久 down / 没信号 none。';
comment on column public.v_dash_system_pulse.sync_run_state is
  'sync_run_last 的状态 (AU-S7b): 36 小时内含边界 online / 72 小时内含边界 stale / 更久 down / 没扫完过 none。';
comment on column public.v_dash_system_pulse.snaps_state is
  'snaps_last (按 UTC 读) 的状态 (AU-S7b): 36 小时内含边界 online / 72 小时内含边界 stale / 更久 down / 没快照 none。';

-- GRANT(包 IF EXISTS; 同 v5, 幂等。CREATE OR REPLACE 本来就保留原来的授权, 这里只是新库也给得上)
do $$
declare r text;
begin
  foreach r in array array['anon','authenticated','service_role'] loop
    if exists (select 1 from pg_roles where rolname = r) then
      execute format('grant select on public.v_dash_system_pulse to %I', r);
    end if;
  end loop;
end $$;

commit;

-- 提交之后再读一遍 (SQL Editor 只显示最后一个结果, 所以这一句放在 COMMIT 后面; 只出篇数和状态词): 跑完贴回这一行即可
select desk_lineage_n, desk_state, sync_run_state, snaps_state from public.v_dash_system_pulse;

-- ─────────────────────────────────────────────────────────────
-- 回滚 (退回 v5): 列不能用 CREATE OR REPLACE 删, 只能
--   1) drop view public.v_dash_system_pulse;  (今天没有别的对象依赖它; 有的话这一句会报错停下, 别加 CASCADE)
--   2) 跑 schemas/dashboard_views_v5_pulse.sql
--   3) 跑 schemas/security_revoke_anon_write_dash_views.sql —— DROP 之后重建的视图会被 Supabase 的默认授权发回 anon 的写权限
--   4) 对照 verify_supabase_state.sql: #106 = 0、#105 = 18、#113 = 0
--   看板读不到新列会自己退回旧灯, 不用改代码。
-- ⚠️ 跑过 v7 之后单独重跑 v5 会报 cannot drop columns from view: 视图的列、oid 和权限都不变; 只有视图注释可能退回 v5 那句
--    (psql 不带 ON_ERROR_STOP 时报错之后接着跑, v5 的 comment on view 会生效; 再跑一遍本文件就回来了)。v5 文件头也写了。
-- ─────────────────────────────────────────────────────────────
