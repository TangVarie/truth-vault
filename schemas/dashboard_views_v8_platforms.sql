-- ─────────────────────────────────────────────────────────────
-- dashboard_views_v8_platforms.sql
-- 对外页「全域阵地」的平台名单改从库里来: v_dash_overview 在 v2 的 16 列后面加 1 列
--   platforms   库里真有笔记的平台 (truth_vault.notes.platform 去重, 按篇数从多到少), 例: {xiaohongshu,douyin}
--
-- 看板代码读到这一列就按它列, 读不到就用代码里写的「小红书、抖音」两个 (dashboard/config/showcase.ts):
--   这份跑不跑页面都对, 不急。跑了之后, 库里出现新平台只要在 showcase.ts 加一行中文名。
-- 用 CREATE OR REPLACE: 前 16 列的名字、类型、顺序和算法照抄 v2, 视图 oid 和权限原样留着。
--   ⚠️ 不要改成 DROP VIEW + CREATE: Supabase 的默认授权会把 anon 的写权限重新发回来 (verify #106 变红)。
-- 怎么跑: owner 在 Supabase SQL Editor (默认身份 postgres) 整份跑一次。0 元、几秒、只换视图定义, 不写任何表; 能重跑。
-- 前提: dashboard_views_v2.sql 跑过。
-- ⚠️ 跑过之后别再单独重跑 v1 / v2: 会报 cannot drop columns from view, 视图不变 (和 v7 之后重跑 v5 一样)。
-- 回滚: 不用回滚 (多出来的列没人读也不碍事)。非要退, 照 dashboard_views_v7_pulse_desk.sql 末尾的办法:
--   DROP 视图 → 跑 v1、v2 → 跑 security_revoke_anon_write_dash_views.sql。
-- ─────────────────────────────────────────────────────────────

create or replace view public.v_dash_overview
  with (security_invoker = false) as
select
  (select count(*) from truth_vault.projects)                                   as projects,
  (select count(*) from truth_vault.notes)                                      as notes,
  (select count(*) from truth_vault.notes
     where tier in ('爆','大爆'))                                               as baokuan_all,
  (select count(*) from truth_vault.notes
     where tier in ('爆','大爆') and tier_source = '状态字段'
       and (data_quality_flags->>'synthetic') is distinct from 'true')          as baokuan_real,
  (select count(*) from truth_vault.flywheel_lesson_annotations)                as cards,
  (select count(*) from truth_vault.v_flywheel_lesson_cards)                    as borrowable_cards,
  (select count(*) from truth_vault.flywheel_librarian_cache)                   as librarian,
  (select count(*) from truth_vault.notes
     where inferred_audience_profile is not null)                              as essence_done,
  (select count(*) from truth_vault.notes
     where audience_inferred_at is not null)                                   as audience_tracked,
  now()                                                                         as as_of,
  (select coalesce(sum(impressions),0) from truth_vault.notes)                  as impressions,
  (select coalesce(sum(reads),0)       from truth_vault.notes)                  as reads,
  (select coalesce(sum(interactions),0) from truth_vault.notes)                 as interactions,
  (select coalesce(max(interactions),0) from truth_vault.notes)                 as top_interactions,
  (select count(distinct emotional_lever) from truth_vault.notes
     where emotional_lever is not null and emotional_lever <> '')               as levers,
  (select count(distinct a) from truth_vault.notes n,
     lateral unnest(n.target_audience) a where a <> '')                         as audiences,
  -- v8 追加:
  (select coalesce(array_agg(x.platform order by x.n desc, x.platform), '{}')
     from (select platform, count(*) as n from truth_vault.notes group by platform) x) as platforms;

comment on column public.v_dash_overview.platforms is
  '库里真有笔记的平台, 按篇数从多到少 (v8)。对外页「全域阵地」照它列, 中文名在 dashboard/config/showcase.ts。';

-- 跑完看这一行: 期望 {xiaohongshu,douyin}
select platforms from public.v_dash_overview;
