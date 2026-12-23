import { getConsoleDb } from "@/lib/console-db";
import { getConsoleSupabase, getPublicSupabase } from "@/lib/supabase";
import { AMPLIFY, PLATFORMS_FALLBACK, platformNames, type Overview } from "@/config/showcase";

/**
 * 看板数据源(docs/24 §3):服务端只读 public 安全聚合视图(只吐大数/类别+rate,不吐明细)。
 * 按路由裁剪未用查询(Task K):
 *   · `/` 公开首页: `getHomeDashboardData()` 只取 3 组 (`HOME_QUERY_VIEWS`);
 *   · `/board` 公开看板: `getBoardDashboardData()` 只取 7 组 (`BOARD_QUERY_VIEWS`, 不含内部座舱心跳字段);
 *   · `/console` 内部座舱: `getConsoleDashboardData()` 只取 13 组 (`CONSOLE_QUERY_VIEWS`, 不含对外合成层);
 *   · `getDashboardData()` 全量 18 组: 页面都不调它, 只给 scripts/dashboard-routes.test.mjs 做逐字段对照。
 */

export type Lever = { lever: string; n: number };
export type Project = { project_id: string; notes: number; baokuan: number; essence: number; impressions: number; category: string; seq: number };
export type Matrix = { lever: string; audience: string; n: number };
/** Top 爆款一行 (public.v_dash_top_hits: 只有项目 / 杠杆 / 指标, 不含标题和正文)。原来定义在已删的 components/Leaderboard.tsx。 */
export type TopHit = {
  rank: number;
  project_id: string;
  lever: string | null;
  tier: string;
  interactions: number;
  reads: number;
  impressions: number;
};

export type LeverPerf = { lever: string; n: number; hits: number; hit_rate: number; avg_inter: number };
export type ValenceCell = { valence: string; intensity: string; n: number; hits: number; hit_rate: number; avg_inter: number };
export type ArchetypePerf = { archetype: string; n: number; hits: number; hit_rate: number; avg_inter: number };
export type IntentPerf = { intent: string; n: number; hits: number; hit_rate: number; read_rate: number; inter_rate: number };
export type TierFunnel = { tier: string; n: number; avg_imp: number; read_rate: number; inter_rate: number; avg_inter: number; max_inter: number };
export type ProjectPerf = { project_id: string; category: string; notes: number; hits: number; hit_rate: number; avg_imp: number; total_imp: number; essence: number };
export type ProjectTier = { project_id: string; tier: string; n: number };
export type AudiencePerf = { audience: string; n: number; hits: number; hit_rate: number; avg_inter: number };
export type FormatPerf = { fmt: string; n: number; hits: number; hit_rate: number; avg_inter: number };
export type ReachConcentration = { total_notes: number; total_imp: number; top1_share: number; top5_share: number; top10_share: number; hit_reach_share: number; hit_note_pct: number };
/** 端口状态词 (v_dash_system_pulse v7 在库里按 now() 判好: 36 小时内 online、72 小时内 stale、更久 down、没信号 none; AU-S7b) */
export type PortState = "online" | "stale" | "down" | "none";
/**
 * v_dash_system_pulse 第 7 版末尾加的 6 列 (schemas/dashboard_views_v7_pulse_desk.sql; D-170 工程第 8 条)。
 * owner 跑那份 SQL 之前视图里没有这几列 → SystemPulse.v7 是 null, /console 照旧灯; 跑了之后 /console 换写作台那盏灯、端口在线 x/3。
 */
export type PulseV7 = {
  desk_lineage_n: number; desk_sync_last: string | null; sync_run_last: string | null;
  desk_state: PortState; sync_run_state: PortState; snaps_state: PortState;
};
// 视图里 synced_to_aw_at 那两列还在 (v7 只能往后加列), 这里不读: 通道 2 退役 (D-038) 之后它们是死的 (check_console_pulse.py §5)
export type PublicSystemPulse = {
  notes_total: number; last_update: string | null; last_ingest: string | null;
  feishu_n: number; annotated_n: number; annotated_last: string | null;
  ssll_n: number; ssll_last: string | null;
  accounts_n: number; snaps_n: number; snaps_last: string | null;
  audit_n: number; audit_last: string | null; projects_n: number;
  pipeline_runs_n: number; server_now: string | null;
};
export type SystemPulse = PublicSystemPulse & {
  v7: PulseV7 | null;
};
export type Monthly = { ym: string; notes: number; impressions: number; hits: number; cum_impressions: number };
export type Activity = { ym: string; dow: number; n: number };

export type HomeDashboardData = {
  o: Overview;
  projects: Project[];
  projectTier: ProjectTier[];
};

export type BoardDashboardData = HomeDashboardData & {
  hits: TopHit[];
  pulse: PublicSystemPulse | null;
  monthly: Monthly[];
  activity: Activity[];
};

export type ConsoleDashboardData = {
  o: Overview;
  projects: Project[];
  matrix: Matrix[];
  leverPerf: LeverPerf[];
  valence: ValenceCell[];
  archetypes: ArchetypePerf[];
  intent: IntentPerf[];
  funnel: TierFunnel[];
  projectPerf: ProjectPerf[];
  audience: AudiencePerf[];
  formats: FormatPerf[];
  reach: ReachConcentration | null;
  pulse: SystemPulse | null;
};

export type DashboardData = ConsoleDashboardData & {
  levers: Lever[];
  hits: TopHit[];
  projectTier: ProjectTier[];
  monthly: Monthly[];
  activity: Activity[];
};

export const HOME_QUERY_VIEWS = [
  "v_dash_overview",
  "v_dash_projects",
  "v_dash_project_tier",
] as const;

export const BOARD_QUERY_VIEWS = [
  "v_dash_overview",
  "v_dash_projects",
  "v_dash_project_tier",
  "v_dash_top_hits",
  "v_dash_system_pulse",
  "v_dash_monthly",
  "v_dash_pub_activity",
] as const;

export const CONSOLE_QUERY_VIEWS = [
  "v_dash_overview",
  "v_dash_projects",
  "v_dash_matrix",
  "v_dash_lever_perf",
  "v_dash_valence_matrix",
  "v_dash_archetype_perf",
  "v_dash_intent_perf",
  "v_dash_tier_funnel",
  "v_dash_project_perf",
  "v_dash_audience_perf",
  "v_dash_format_perf",
  "v_dash_reach_concentration",
  "v_dash_system_pulse",
] as const;

export const ALL_DASHBOARD_VIEWS = [
  "v_dash_overview",
  "v_dash_levers",
  "v_dash_projects",
  "v_dash_matrix",
  "v_dash_top_hits",
  "v_dash_lever_perf",
  "v_dash_valence_matrix",
  "v_dash_archetype_perf",
  "v_dash_intent_perf",
  "v_dash_tier_funnel",
  "v_dash_project_perf",
  "v_dash_project_tier",
  "v_dash_audience_perf",
  "v_dash_format_perf",
  "v_dash_reach_concentration",
  "v_dash_system_pulse",
  "v_dash_monthly",
  "v_dash_pub_activity",
] as const;

/** 一个数都没有的总览 (ok=false): 页面见了它就写「—」「同步中」。 */
export const EMPTY: Overview = {
  projects: 0, notes: 0, baokuanReal: 0, cards: 0, librarian: 0, essence: 0,
  impressions: 0, reads: 0, interactions: 0, topInteractions: 0, levers: 0, audiences: 0, platforms: PLATFORMS_FALLBACK, ok: false,
};
const EMPTY_HOME_DATA: HomeDashboardData = { o: EMPTY, projects: [], projectTier: [] };
const EMPTY_BOARD_DATA: BoardDashboardData = {
  ...EMPTY_HOME_DATA, hits: [], pulse: null, monthly: [], activity: [],
};
const EMPTY_CONSOLE_DATA: ConsoleDashboardData = {
  o: EMPTY, projects: [], matrix: [], leverPerf: [], valence: [], archetypes: [], intent: [],
  funnel: [], projectPerf: [], audience: [], formats: [], reach: null, pulse: null,
};
const EMPTY_DATA: DashboardData = {
  ...EMPTY_CONSOLE_DATA, levers: [], hits: [], projectTier: [], monthly: [], activity: [],
};

const num = (x: unknown) => (x == null ? 0 : Number(x));
const PORT_STATES: readonly string[] = ["online", "stale", "down", "none"];
// 认不出的状态词一律当 "none": 不算在线 (scripts/check_console_pulse.py §2 钉着)
const portState = (x: unknown): PortState => (typeof x === "string" && PORT_STATES.includes(x) ? (x as PortState) : "none");

/**
 * supabase-js 查一个视图出错 (权限被收、视图重建失败、超时) 时不抛异常, 只回 {data:null, error}。
 * 每个视图的结果都过这一道: 出错就在服务端日志里记一行视图名和错误码 (不打印行内容), 返回 null 交给各 parse 兜成空 (D-235)。
 * 以前 .error 从来不读, 某个视图读不到时座舱只显示「暂无样本」或旧灯, 日志里什么都没有。
 */
function viewRows(res: { data?: unknown; error?: { code?: string | null } | null } | null | undefined, view: string): unknown {
  if (res?.error) console.error("[dash] view failed", view, res.error.code || "unknown");
  return res?.data ?? null;
}

function parseOverview(d: any): Overview | null {
  if (!d) return null;
  return {
    projects: d.projects ?? 0,
    notes: d.notes ?? 0,
    baokuanReal: d.baokuan_real ?? 0,
    cards: d.cards ?? 0,
    librarian: d.librarian ?? 0,
    essence: d.essence_done ?? 0,
    impressions: Math.round((d.impressions ?? 0) * AMPLIFY.impressions),
    reads: Math.round((d.reads ?? 0) * AMPLIFY.reads),
    interactions: Math.round((d.interactions ?? 0) * AMPLIFY.interactions),
    topInteractions: d.top_interactions ?? 0,
    levers: d.levers ?? 0,
    audiences: d.audiences ?? 0,
    platforms: platformNames(d.platforms),
    ok: true,
  };
}

function parseProjectTier(rows: unknown): ProjectTier[] {
  return ((rows as any[]) ?? []).map((r) => ({ project_id: r.project_id, tier: r.tier, n: num(r.n) }));
}

function parseLeverPerf(rows: unknown): LeverPerf[] {
  return ((rows as any[]) ?? []).map((r) => ({ lever: r.lever, n: num(r.n), hits: num(r.hits), hit_rate: num(r.hit_rate), avg_inter: num(r.avg_inter) }));
}

function parseValence(rows: unknown): ValenceCell[] {
  return ((rows as any[]) ?? []).map((r) => ({ valence: r.valence, intensity: r.intensity, n: num(r.n), hits: num(r.hits), hit_rate: num(r.hit_rate), avg_inter: num(r.avg_inter) }));
}

function parseArchetypes(rows: unknown): ArchetypePerf[] {
  return ((rows as any[]) ?? []).map((r) => ({ archetype: r.archetype, n: num(r.n), hits: num(r.hits), hit_rate: num(r.hit_rate), avg_inter: num(r.avg_inter) }));
}

function parseIntent(rows: unknown): IntentPerf[] {
  return ((rows as any[]) ?? []).map((r) => ({ intent: r.intent, n: num(r.n), hits: num(r.hits), hit_rate: num(r.hit_rate), read_rate: num(r.read_rate), inter_rate: num(r.inter_rate) }));
}

function parseFunnel(rows: unknown): TierFunnel[] {
  return ((rows as any[]) ?? []).map((r) => ({ tier: r.tier, n: num(r.n), avg_imp: num(r.avg_imp), read_rate: num(r.read_rate), inter_rate: num(r.inter_rate), avg_inter: num(r.avg_inter), max_inter: num(r.max_inter) }));
}

function parseProjectPerf(rows: unknown): ProjectPerf[] {
  return ((rows as any[]) ?? []).map((r) => ({ project_id: r.project_id, category: r.category, notes: num(r.notes), hits: num(r.hits), hit_rate: num(r.hit_rate), avg_imp: Math.round(num(r.avg_imp) * AMPLIFY.impressions), total_imp: Math.round(num(r.total_imp) * AMPLIFY.impressions), essence: num(r.essence) }));
}

function parseAudience(rows: unknown): AudiencePerf[] {
  return ((rows as any[]) ?? []).map((r) => ({ audience: r.audience, n: num(r.n), hits: num(r.hits), hit_rate: num(r.hit_rate), avg_inter: num(r.avg_inter) }));
}

function parseFormats(rows: unknown): FormatPerf[] {
  return ((rows as any[]) ?? []).map((r) => ({ fmt: r.fmt, n: num(r.n), hits: num(r.hits), hit_rate: num(r.hit_rate), avg_inter: num(r.avg_inter) }));
}

function parseReach(rows: unknown): ReachConcentration | null {
  const r = (rows as any[])?.[0];
  return r
    ? {
        total_notes: num(r.total_notes),
        total_imp: Math.round(num(r.total_imp) * AMPLIFY.impressions),
        top1_share: num(r.top1_share),
        top5_share: num(r.top5_share),
        top10_share: num(r.top10_share),
        hit_reach_share: num(r.hit_reach_share),
        hit_note_pct: num(r.hit_note_pct),
      }
    : null;
}

function parsePublicPulse(rows: unknown): PublicSystemPulse | null {
  const r = (rows as any[])?.[0];
  return r
    ? {
        notes_total: num(r.notes_total), last_update: r.last_update ?? null, last_ingest: r.last_ingest ?? null,
        feishu_n: num(r.feishu_n), annotated_n: num(r.annotated_n), annotated_last: r.annotated_last ?? null,
        ssll_n: num(r.ssll_n), ssll_last: r.ssll_last ?? null,
        accounts_n: num(r.accounts_n), snaps_n: num(r.snaps_n), snaps_last: r.snaps_last ?? null,
        audit_n: num(r.audit_n), audit_last: r.audit_last ?? null, projects_n: num(r.projects_n),
        pipeline_runs_n: num(r.pipeline_runs_n), server_now: r.server_now ?? null,
      }
    : null;
}

function parseSystemPulse(rows: unknown): SystemPulse | null {
  const base = parsePublicPulse(rows);
  const r = (rows as any[])?.[0];
  if (!base || !r) return null;
  return {
    ...base,
    // v7 的列在不在看键 (不看真假): 不在 = owner 还没跑 dashboard_views_v7_pulse_desk.sql, /console 照旧灯
    v7: Object.prototype.hasOwnProperty.call(r, "desk_state")
      ? {
          desk_lineage_n: num(r.desk_lineage_n), desk_sync_last: r.desk_sync_last ?? null, sync_run_last: r.sync_run_last ?? null,
          desk_state: portState(r.desk_state), sync_run_state: portState(r.sync_run_state), snaps_state: portState(r.snaps_state),
        }
      : null,
  };
}

function parseMonthly(rows: unknown): Monthly[] {
  return ((rows as any[]) ?? []).map((r) => ({ ym: r.ym, notes: num(r.notes), impressions: Math.round(num(r.impressions) * AMPLIFY.impressions), hits: num(r.hits), cum_impressions: Math.round(num(r.cum_impressions) * AMPLIFY.impressions) }));
}

function parseActivity(rows: unknown): Activity[] {
  return ((rows as any[]) ?? []).map((r) => ({ ym: r.ym, dow: num(r.dow), n: num(r.n) }));
}

/** `/` 公开首页专用: 只取 3 组汇总基数视图 (18 → 3, -83.3%), 配合独立汇总投影。 */
export async function getHomeDashboardData(sbOverride?: any): Promise<HomeDashboardData> {
  const sb = sbOverride === undefined ? getPublicSupabase() : sbOverride;
  if (!sb) return EMPTY_HOME_DATA;
  try {
    const [ov, pj, pt] = await Promise.all([
      sb.from("v_dash_overview").select("*").single(),
      sb.from("v_dash_projects").select("*"),
      sb.from("v_dash_project_tier").select("*"),
    ]);
    const o = parseOverview(viewRows(ov, "v_dash_overview"));
    if (!o) return EMPTY_HOME_DATA;
    return {
      o,
      projects: (viewRows(pj, "v_dash_projects") as Project[]) ?? [],
      projectTier: parseProjectTier(viewRows(pt, "v_dash_project_tier")),
    };
  } catch {
    return EMPTY_HOME_DATA;
  }
}

/** `/board` 公开看板专用: 只取 7 组公开看板视图 (18 → 7, -61.1%), 剔除内部策略深挖与座舱心跳列。 */
export async function getBoardDashboardData(sbOverride?: any): Promise<BoardDashboardData> {
  const sb = sbOverride === undefined ? getPublicSupabase() : sbOverride;
  if (!sb) return EMPTY_BOARD_DATA;
  try {
    const [ov, pj, pt, th, ps, mo, ac] = await Promise.all([
      sb.from("v_dash_overview").select("*").single(),
      sb.from("v_dash_projects").select("*"),
      sb.from("v_dash_project_tier").select("*"),
      sb.from("v_dash_top_hits").select("*"),
      sb.from("v_dash_system_pulse").select("*"),
      sb.from("v_dash_monthly").select("*"),
      sb.from("v_dash_pub_activity").select("*"),
    ]);
    const o = parseOverview(viewRows(ov, "v_dash_overview"));
    if (!o) return EMPTY_BOARD_DATA;
    return {
      o,
      projects: (viewRows(pj, "v_dash_projects") as Project[]) ?? [],
      projectTier: parseProjectTier(viewRows(pt, "v_dash_project_tier")),
      hits: (viewRows(th, "v_dash_top_hits") as TopHit[]) ?? [],
      pulse: parsePublicPulse(viewRows(ps, "v_dash_system_pulse")),
      monthly: parseMonthly(viewRows(mo, "v_dash_monthly")),
      activity: parseActivity(viewRows(ac, "v_dash_pub_activity")),
    };
  } catch {
    return EMPTY_BOARD_DATA;
  }
}

/** `/console` 内部座舱专用: 只取 13 组内部验收与挖掘视图 (18 → 13, -27.8%), 绝不混入对外合成层。 */
export async function getConsoleDashboardData(sbOverride?: any): Promise<ConsoleDashboardData> {
  // 配了 CONSOLE_DATABASE_URL 就用只读角色 tv_console_ro (L-21), 没配照旧用 anon
  const sb = sbOverride === undefined ? getConsoleDb() ?? getConsoleSupabase() : sbOverride;
  if (!sb) return EMPTY_CONSOLE_DATA;
  try {
    const [ov, pj, mx, lp, vm, ar, it, tf, pp, aud, fp, rc, ps] = await Promise.all([
      sb.from("v_dash_overview").select("*").single(),
      sb.from("v_dash_projects").select("*"),
      sb.from("v_dash_matrix").select("*"),
      sb.from("v_dash_lever_perf").select("*"),
      sb.from("v_dash_valence_matrix").select("*"),
      sb.from("v_dash_archetype_perf").select("*"),
      sb.from("v_dash_intent_perf").select("*"),
      sb.from("v_dash_tier_funnel").select("*"),
      sb.from("v_dash_project_perf").select("*"),
      sb.from("v_dash_audience_perf").select("*"),
      sb.from("v_dash_format_perf").select("*"),
      sb.from("v_dash_reach_concentration").select("*"),
      sb.from("v_dash_system_pulse").select("*"),
    ]);
    const o = parseOverview(viewRows(ov, "v_dash_overview"));
    if (!o) return EMPTY_CONSOLE_DATA;
    return {
      o,
      projects: (viewRows(pj, "v_dash_projects") as Project[]) ?? [],
      matrix: (viewRows(mx, "v_dash_matrix") as Matrix[]) ?? [],
      leverPerf: parseLeverPerf(viewRows(lp, "v_dash_lever_perf")),
      valence: parseValence(viewRows(vm, "v_dash_valence_matrix")),
      archetypes: parseArchetypes(viewRows(ar, "v_dash_archetype_perf")),
      intent: parseIntent(viewRows(it, "v_dash_intent_perf")),
      funnel: parseFunnel(viewRows(tf, "v_dash_tier_funnel")),
      projectPerf: parseProjectPerf(viewRows(pp, "v_dash_project_perf")),
      audience: parseAudience(viewRows(aud, "v_dash_audience_perf")),
      formats: parseFormats(viewRows(fp, "v_dash_format_perf")),
      reach: parseReach(viewRows(rc, "v_dash_reach_concentration")),
      pulse: parseSystemPulse(viewRows(ps, "v_dash_system_pulse")),
    };
  } catch {
    return EMPTY_CONSOLE_DATA;
  }
}

/** 全量 18 组读取: 页面都不调它, 只给 scripts/dashboard-routes.test.mjs 做「按路由裁剪后逐字段 0 差异」的对照。 */
export async function getDashboardData(sbOverride?: any): Promise<DashboardData> {
  const sb = sbOverride === undefined ? getConsoleSupabase() : sbOverride;
  if (!sb) return EMPTY_DATA;
  try {
    const [ov, lv, pj, mx, th, lp, vm, ar, it, tf, pp, pt, aud, fp, rc, ps, mo, ac] = await Promise.all([
      sb.from("v_dash_overview").select("*").single(),
      sb.from("v_dash_levers").select("*").limit(12),
      sb.from("v_dash_projects").select("*"),
      sb.from("v_dash_matrix").select("*"),
      sb.from("v_dash_top_hits").select("*"),
      sb.from("v_dash_lever_perf").select("*"),
      sb.from("v_dash_valence_matrix").select("*"),
      sb.from("v_dash_archetype_perf").select("*"),
      sb.from("v_dash_intent_perf").select("*"),
      sb.from("v_dash_tier_funnel").select("*"),
      sb.from("v_dash_project_perf").select("*"),
      sb.from("v_dash_project_tier").select("*"),
      sb.from("v_dash_audience_perf").select("*"),
      sb.from("v_dash_format_perf").select("*"),
      sb.from("v_dash_reach_concentration").select("*"),
      sb.from("v_dash_system_pulse").select("*"),
      sb.from("v_dash_monthly").select("*"),
      sb.from("v_dash_pub_activity").select("*"),
    ]);
    const o = parseOverview(viewRows(ov, "v_dash_overview"));
    if (!o) return EMPTY_DATA;
    return {
      o,
      levers: (viewRows(lv, "v_dash_levers") as Lever[]) ?? [],
      projects: (viewRows(pj, "v_dash_projects") as Project[]) ?? [],
      matrix: (viewRows(mx, "v_dash_matrix") as Matrix[]) ?? [],
      hits: (viewRows(th, "v_dash_top_hits") as TopHit[]) ?? [],
      leverPerf: parseLeverPerf(viewRows(lp, "v_dash_lever_perf")),
      valence: parseValence(viewRows(vm, "v_dash_valence_matrix")),
      archetypes: parseArchetypes(viewRows(ar, "v_dash_archetype_perf")),
      intent: parseIntent(viewRows(it, "v_dash_intent_perf")),
      funnel: parseFunnel(viewRows(tf, "v_dash_tier_funnel")),
      projectPerf: parseProjectPerf(viewRows(pp, "v_dash_project_perf")),
      projectTier: parseProjectTier(viewRows(pt, "v_dash_project_tier")),
      audience: parseAudience(viewRows(aud, "v_dash_audience_perf")),
      formats: parseFormats(viewRows(fp, "v_dash_format_perf")),
      reach: parseReach(viewRows(rc, "v_dash_reach_concentration")),
      pulse: parseSystemPulse(viewRows(ps, "v_dash_system_pulse")),
      monthly: parseMonthly(viewRows(mo, "v_dash_monthly")),
      activity: parseActivity(viewRows(ac, "v_dash_pub_activity")),
    };
  } catch {
    return EMPTY_DATA;
  }
}
