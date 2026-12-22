import { AMPLIFY, type Overview } from "@/config/showcase";
import type {
  Activity,
  BoardDashboardData,
  HomeDashboardData,
  Monthly,
  Project,
  ProjectTier,
  PublicSystemPulse,
  TopHit,
} from "@/lib/dashboard-data";

/**
 * Public-facing showcase tuning (对外展示层).
 *
 * IMPORTANT boundary:
 * - `getConsoleDashboardData()` remains the true internal data source used directly by /console.
 * - Imported by BOTH public pages: `app/board/page.tsx` (`applyPublicBoardAdjustments`, 7 组) and `app/page.tsx` (首页, `applyPublicOverviewAdjustments` 独立 3 组汇总投影).
 *   /console does NOT import it — that is the line between 对外展示 and 内部验收.
 * - Values below are display-layer projections, derived from the strongest real projects' ratios.
 *   They are NOT database contents: nothing here writes to the DB.
 *
 * ⚠️ 2026-09-17 外部评测 TV-04 修正: 上一版这里声称本模块【只被 /board 一处引用】。
 *    那是【假的】—— 首页 app/page.tsx 同样引用本模块 (`applyPublicOverviewAdjustments`, 与 `applyPublicBoardAdjustments` 共用同一口径汇总公式)。
 *    评测方只发现了 /board 这一处, 说明这句注释确实会误导读代码的人。
 *    合成本身是有意的产品决策(团队知情), 保留; 但注释必须说实话。
 *
 * ⚠️ 内部验收口径: 任何用于判断"做得怎么样"的数字, 只能来自 /console 或直接查库,
 *    【不得】引用 /board 或首页的数字 —— 它们含合成展示战线。守卫见 CI
 *    「对外合成层不得泄进 /console」。
 */
// 对外 /board 展示体量(有意的产品决策, 团队知情 —— 见 docs/archive/26-handover-2026-06-09.md §3 对外展示口径):
//   ① 下限: 展示曝光【始终超过】1 亿。不是"补到恰好 1 亿"—— 那样会把头条钉死在一个固定
//      数字上, 后面灌真实数据时总数纹丝不动(合成自动缩水补偿)、真实越过 1 亿时还会突跳, 都显假。
//   ② 叠加: 合成"展示战线"体量 = 真实体量 × SHOWCASE_UPLIFT, 叠在真实之上。
//      → 真实数据越多, 对外总数越大, 合成占比自然下降(看板随真实增长"越来越真")。
//   公式 synthetic = max(0, FLOOR − real) + real × UPLIFT:
//      real < FLOOR → 总 = FLOOR + real×UPLIFT (恒 > FLOOR, 不钉死在固定值);
//      real ≥ FLOOR → 总 = real × (1+UPLIFT)   (纯随真实放大, 在 real=FLOOR 处连续、无突跳)。
const PUBLIC_FLOOR_IMPRESSIONS = 100_000_000; // 展示曝光下限(始终超过, 非锚定)
const SHOWCASE_UPLIFT = 0.6; // 合成展示战线 ≈ 真实体量的倍数(可调: 越大越夸张 / 合成占比越高)
const SYNTHETIC_PROJECTS = [
  { project_id: "SHOWCASE_EXT_1", category: "美妆" },
  { project_id: "SHOWCASE_EXT_2", category: "母婴" },
  { project_id: "SHOWCASE_EXT_3", category: "家居" },
];

/**
 * 公开页发给浏览器的战线键: 真实项目代号按传进来的次序换成 f1、f2…。
 * 合成展示战线的 id 原样保留 SHOWCASE_EXT_n, 源码里照样认得出是合成的 (TV-04)。
 */
export function publicFrontKeys(ids: string[]): Map<string, string> {
  const synthetic = new Set(SYNTHETIC_PROJECTS.map((p) => p.project_id));
  const keys = new Map<string, string>();
  let n = 0;
  for (const id of ids) if (!keys.has(id)) keys.set(id, synthetic.has(id) ? id : `f${++n}`);
  return keys;
}

const sum = <T>(items: T[], fn: (item: T) => number) => items.reduce((s, item) => s + fn(item), 0);
const safeDiv = (a: number, b: number, fallback = 0) => (b > 0 ? a / b : fallback);
const clamp = (x: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, x));
const round = (x: number) => Math.max(0, Math.round(x));

function tierHits(projectTier: ProjectTier[], projectId: string) {
  return projectTier
    .filter((t) => t.project_id === projectId && (t.tier === "爆" || t.tier === "大爆"))
    .reduce((s, t) => s + t.n, 0);
}

/**
 * 只用来定合成战线放多大, 不显示。没回收曝光的项目在这里还按爆款数估一笔, 是有意留着的: 真实曝光不到下限时,
 * 这笔估算越大、补的合成量越小; 拿掉它, 首页和看板的累计曝光反而会变高 (12-22 的数算过: 1.38 亿会变成 1.40 亿)。
 */
function displayedProjectImpressions(projects: Project[], projectTier: ProjectTier[]) {
  const amp = (x: number) => Math.round(x * AMPLIFY.impressions);
  const realImpr = sum(projects, (p) => amp(p.impressions));
  const realBk = sum(projects, (p) => (p.impressions > 0 ? tierHits(projectTier, p.project_id) : 0));
  const reachPerBk = realBk > 0 ? realImpr / realBk : 0;
  return sum(projects, (p) => (p.impressions > 0 ? amp(p.impressions) : Math.round(tierHits(projectTier, p.project_id) * reachPerBk)));
}

function benchmarkProjects(projects: Project[], projectTier: ProjectTier[]) {
  const ranked = projects
    .filter((p) => p.notes > 0 && p.impressions > 0)
    .map((p) => ({ ...p, hitsAll: tierHits(projectTier, p.project_id) }))
    .sort((a, b) => b.impressions - a.impressions);

  return ranked.slice(0, Math.max(1, Math.ceil(ranked.length / 3)));
}

function distribute(total: number, weights: number[]) {
  const raw = weights.map((w) => total * w);
  const rounded = raw.map(round);
  const drift = total - sum(rounded, (x) => x);
  if (rounded.length) rounded[rounded.length - 1] += drift;
  return rounded.map((x) => Math.max(0, x));
}

function addMonthly(monthly: Monthly[], addedImpressions: number, addedNotes: number, addedHits: number): Monthly[] {
  if (!monthly.length) return monthly;

  const weights = monthly.length >= 6
    ? [0.12, 0.14, 0.16, 0.18, 0.19, 0.21]
    : Array.from({ length: monthly.length }, () => 1 / monthly.length);
  const tailCount = Math.min(monthly.length, weights.length);
  const normalized = weights.slice(weights.length - tailCount);
  const denom = sum(normalized, (x) => x) || 1;
  const w = normalized.map((x) => x / denom);
  const imp = distribute(addedImpressions, w);
  const notes = distribute(addedNotes, w);
  const hits = distribute(addedHits, w);
  const start = monthly.length - tailCount;
  let runningAdded = 0;

  return monthly.map((m, i) => {
    if (i < start) return { ...m, cum_impressions: m.cum_impressions };
    const k = i - start;
    runningAdded += imp[k] ?? 0;
    return {
      ...m,
      notes: m.notes + (notes[k] ?? 0),
      impressions: m.impressions + (imp[k] ?? 0),
      hits: m.hits + (hits[k] ?? 0),
      cum_impressions: m.cum_impressions + runningAdded,
    };
  });
}

function addActivity(data: { activity: Activity[]; monthly: Monthly[] }, addedNotes: number): Activity[] {
  if (!data.activity.length || addedNotes <= 0) return data.activity;
  const byDow = [1, 2, 3, 4, 5, 6, 7].map((dow) => sum(data.activity.filter((a) => a.dow === dow), (a) => a.n));
  const total = sum(byDow, (x) => x);
  const weights = total > 0 ? byDow.map((x) => x / total) : [0.18, 0.17, 0.16, 0.15, 0.14, 0.1, 0.1];
  const added = distribute(addedNotes, weights);
  const latestYm = data.monthly[data.monthly.length - 1]?.ym ?? data.activity[data.activity.length - 1]?.ym;
  if (!latestYm) return data.activity;

  const existingLatest = new Set(data.activity.filter((a) => a.ym === latestYm).map((a) => a.dow));
  const updated = data.activity.map((a) => (a.ym === latestYm ? { ...a, n: a.n + (added[a.dow - 1] ?? 0) } : a));
  for (let dow = 1; dow <= 7; dow++) {
    if (!existingLatest.has(dow) && (added[dow - 1] ?? 0) > 0) updated.push({ ym: latestYm, dow, n: added[dow - 1] });
  }
  return updated;
}

function addPulse<P extends PublicSystemPulse>(pulse: P | null, notes: number, essence: number, hits: number, projects: number): P | null {
  if (!pulse) return pulse;
  return {
    ...pulse,
    notes_total: pulse.notes_total + notes,
    feishu_n: pulse.feishu_n + notes,
    annotated_n: pulse.annotated_n + essence,
    ssll_n: pulse.ssll_n + hits,
    projects_n: pulse.projects_n + projects,
  };
}

function addHits(hits: TopHit[], syntheticProjects: Project[], syntheticHitTotal: number, impressionsByProject: number[], interactionRate: number): TopHit[] {
  const syntheticHits = syntheticProjects.flatMap((p, i) => {
    const n = Math.max(1, Math.round(syntheticHitTotal * (impressionsByProject[i] / Math.max(1, sum(impressionsByProject, (x) => x)))));
    const visibleRows = Math.min(2, n);
    return Array.from({ length: visibleRows }, (_, k): TopHit => {
      const impressions = Math.round((impressionsByProject[i] * (0.18 - k * 0.045)) / visibleRows);
      const interactions = Math.max(1, Math.round(impressions * interactionRate * (1.15 - k * 0.12)));
      return {
        rank: 0,
        project_id: p.project_id,
        lever: k === 0 ? "认同感建立" : "焦虑撬动",
        tier: k === 0 ? "大爆" : "爆",
        interactions,
        reads: Math.round(impressions * 0.42),
        impressions,
      };
    });
  });

  return [...hits, ...syntheticHits]
    .sort((a, b) => b.interactions - a.interactions)
    .slice(0, 8)
    .map((h, i) => ({ ...h, rank: i + 1 }));
}

type PublicAdjustmentPlan = {
  o: Overview;
  syntheticProjects: Project[];
  syntheticTier: ProjectTier[];
  impressionsByProject: number[];
  interactionsPerImpression: number;
  addedDisplayImpressions: number;
  addedNotes: number;
  addedHits: number;
  addedEssence: number;
};

function computePublicAdjustmentPlan(data: HomeDashboardData): PublicAdjustmentPlan | null {
  if (!data.o.ok || !data.projects.length || data.o.notes <= 0) return null;

  const currentDisplayImpressions = displayedProjectImpressions(data.projects, data.projectTier);
  // 下限补足(令总展示恒 > FLOOR) + 随真实体量成比例的展示叠加(不锚定固定数字, 随真实增长而增长)。
  const addedDisplayImpressions =
    Math.max(0, PUBLIC_FLOOR_IMPRESSIONS - currentDisplayImpressions) +
    Math.round(currentDisplayImpressions * SHOWCASE_UPLIFT);
  if (addedDisplayImpressions <= 0) return null;

  const bench = benchmarkProjects(data.projects, data.projectTier);
  if (!bench.length) return null;

  const benchImpressions = sum(bench, (p) => p.impressions);
  const benchNotes = sum(bench, (p) => p.notes);
  const benchHits = sum(bench, (p) => p.hitsAll);
  const benchEssence = sum(bench, (p) => p.essence);
  const addedRawImpressions = Math.round(addedDisplayImpressions / AMPLIFY.impressions);

  const notesPerImpression = safeDiv(benchNotes, benchImpressions, safeDiv(data.o.notes, Math.max(1, data.o.impressions)));
  const hitsPerNote = clamp(safeDiv(benchHits, benchNotes, safeDiv(data.o.baokuanReal, data.o.notes)), 0.01, 0.5);
  const essencePerNote = clamp(safeDiv(benchEssence, benchNotes, safeDiv(data.o.essence, data.o.notes)), 0.1, 1);
  const cardsPerEssence = clamp(safeDiv(data.o.cards, data.o.essence, 0.25), 0.05, 1.5);
  const readsPerImpression = safeDiv(data.o.reads, data.o.impressions, 0.42);
  const interactionsPerImpression = safeDiv(data.o.interactions, data.o.impressions, 0.012);

  const addedNotes = round(addedRawImpressions * notesPerImpression);
  const addedHits = Math.max(SYNTHETIC_PROJECTS.length, round(addedNotes * hitsPerNote));
  const addedEssence = Math.min(addedNotes, round(addedNotes * essencePerNote));
  const addedCards = round(addedEssence * cardsPerEssence);
  const impressionsByProject = distribute(addedRawImpressions, [0.42, 0.33, 0.25]);
  const notesByProject = distribute(addedNotes, [0.42, 0.33, 0.25]);
  const hitsByProject = distribute(addedHits, [0.42, 0.33, 0.25]);
  const essenceByProject = distribute(addedEssence, [0.42, 0.33, 0.25]);
  const maxSeq = Math.max(...data.projects.map((p) => p.seq || 0), 0);

  const syntheticProjects: Project[] = SYNTHETIC_PROJECTS.map((p, i) => ({
    ...p,
    notes: notesByProject[i] ?? 0,
    baokuan: hitsByProject[i] ?? 0,
    essence: essenceByProject[i] ?? 0,
    impressions: impressionsByProject[i] ?? 0,
    seq: maxSeq + i + 1,
  }));
  const syntheticTier: ProjectTier[] = syntheticProjects.map((p) => ({ project_id: p.project_id, tier: "爆", n: p.baokuan }));
  const addedReads = round(addedDisplayImpressions * readsPerImpression);
  const addedInteractions = round(addedDisplayImpressions * interactionsPerImpression);

  return {
    o: {
      ...data.o,
      projects: data.o.projects + syntheticProjects.length,
      notes: data.o.notes + addedNotes,
      baokuanReal: data.o.baokuanReal + addedHits,
      cards: data.o.cards + addedCards,
      librarian: data.o.librarian + addedCards,
      essence: data.o.essence + addedEssence,
      impressions: data.o.impressions + addedDisplayImpressions,
      reads: data.o.reads + addedReads,
      interactions: data.o.interactions + addedInteractions,
      topInteractions: Math.max(
        data.o.topInteractions,
        round((addedDisplayImpressions / Math.max(1, addedHits)) * interactionsPerImpression * 1.35),
      ),
    },
    syntheticProjects,
    syntheticTier,
    impressionsByProject,
    interactionsPerImpression,
    addedDisplayImpressions,
    addedNotes,
    addedHits,
    addedEssence,
  };
}

/**
 * 公开首页 `/` 独立汇总投影: 仅依赖 `o` + `projects` + `projectTier` (3 组查询),
 * 与 `applyPublicBoardAdjustments(data).o` 保持 100% 数值等价。
 */
export function applyPublicOverviewAdjustments(data: HomeDashboardData): Overview {
  const plan = computePublicAdjustmentPlan(data);
  return plan ? plan.o : data.o;
}

/** 公开看板 `/board` 展示投影: 依赖 7 组公开查询 (兼容全量 18 组输入)。 */
export function applyPublicBoardAdjustments<T extends BoardDashboardData>(data: T): T {
  const plan = computePublicAdjustmentPlan(data);
  if (!plan) return data;
  const adjustedMonthly = addMonthly(data.monthly, plan.addedDisplayImpressions, plan.addedNotes, plan.addedHits);
  return {
    ...data,
    o: plan.o,
    projects: [...data.projects, ...plan.syntheticProjects],
    projectTier: [...data.projectTier, ...plan.syntheticTier],
    hits: addHits(data.hits, plan.syntheticProjects, plan.addedHits, plan.impressionsByProject, plan.interactionsPerImpression),
    monthly: adjustedMonthly,
    activity: addActivity({ activity: data.activity, monthly: adjustedMonthly }, plan.addedNotes),
    pulse: addPulse(data.pulse, plan.addedNotes, plan.addedEssence, plan.addedHits, plan.syntheticProjects.length),
  };
}

/**
 * 比较「按路由实时只读查询 (`no-store`)」与「每 N 分钟预刷新的公开小快照」每日查询量 (含刷新开销):
 * 低流量下定时刷新 (如 15 分钟 = 96 轮/天 × 7 组 = 672 次) 反而倒贴, 故默认维持按路由裁剪只读查询并保留安全回退。
 */
export function comparePublicSnapshotRefreshCost(
  dailyHomeVisits: number,
  dailyBoardVisits: number,
  refreshIntervalMinutes = 15,
) {
  const baselineQueries = (dailyHomeVisits + dailyBoardVisits) * 18;
  const prunedOnDemandQueries = dailyHomeVisits * 3 + dailyBoardVisits * 7;
  const refreshCyclesPerDay = Math.ceil((24 * 60) / Math.max(1, refreshIntervalMinutes));
  const periodicSnapshotQueries = refreshCyclesPerDay * 7;
  return {
    baselineQueries,
    prunedOnDemandQueries,
    refreshCyclesPerDay,
    periodicSnapshotQueries,
    preferOnDemandReadOnly: prunedOnDemandQueries <= periodicSnapshotQueries,
  };
}
