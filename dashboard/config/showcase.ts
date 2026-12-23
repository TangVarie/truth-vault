/**
 * v5 展示层(对外口径)。把底座的数**派生**成对外展示的口径。
 * ⚠️ 对外页(`/` 和 `/board`)的数字混有合成展示战线(SHOWCASE_EXT_n,在 lib/public-board-adjustments.ts 叠加,TV-04),
 *    不全是真实值。内部验收只看 /console 或直接查库。
 *
 * 原则:
 *  ① 行话死。对外页**绝不**出现「通道 / 馆员 / essence / sub_direction」等内部行话。
 *  ② 小数字派生。`97` 这种**单独**很弱;包装成「97 / 1,824 已部署(=5%)」就有了"建设中"的感觉。
 *  ③ 派生有据。本文件只做组合 / 维度展开;对外文案不说「真实战绩」「可查证」(D-236)。
 */

export type Overview = {
  projects: number;
  notes: number;
  baokuanReal: number;
  cards: number;
  librarian: number;
  essence: number;
  impressions: number;
  reads: number;
  interactions: number;
  topInteractions: number;
  levers: number;
  audiences: number;
  platforms: string[];
  ok: boolean;
};

/** 对外口径放大倍数(默认 1 = 真值)。基底真实,可调对外表达。 */
export const AMPLIFY = {
  impressions: 1,
  reads: 1,
  interactions: 1,
};

// ─────────────────────────────────────────────
// 派生大数(从真实底座组合出来的对外口径)
// ─────────────────────────────────────────────

/** 每条内容平均经过的 AI 解析维度(essence 12 杠杆 + audience 8 维 + 子方向 + 评论关系 + 结构特征 ≈ 14) */
export const AI_DIMS = 14;

/** 人性原型受控词表(D-009),固定 19 个。 */
export const ARCHETYPES = 19;

/**
 * 全域阵地: 只列库里真有笔记的平台, 不写打算接的。名单从库里来 (v_dash_overview.platforms, dashboard_views_v8_platforms.sql),
 * 这里只管换成中文叫法; 库里出现了新平台, 在这里加一行才会上页面 (没登记的平台名不对外露)。
 */
const PLATFORM_NAME: Record<string, string> = { xiaohongshu: "小红书", douyin: "抖音" };
/** 那份 SQL 还没跑、或者这次没读到库时用 (2026-12-22 查过: 库里只有这两个平台有笔记)。 */
export const PLATFORMS_FALLBACK = ["小红书", "抖音"];
export function platformNames(keys: unknown): string[] {
  const names = Array.isArray(keys) ? keys.map((k) => PLATFORM_NAME[String(k)]).filter((n) => typeof n === "string") : [];
  return names.length ? names : PLATFORMS_FALLBACK;
}

/** 派生:AI 推理调用 = 内容资产 × 维度。2,478 × 14 ≈ 35K 次推理 */
export const derivedAiInferences = (notes: number) => notes * AI_DIMS;

/** 派生:策略组合空间 = 杠杆 × 受众 × 原型。12 × 8 × 19 = 1,824 组 */
export const derivedStrategySpace = (levers: number, audiences: number) =>
  levers * audiences * ARCHETYPES;

/** 派生:跨品类迁移候选 = 品类 × (品类-1)。4 个品类 = 12 路径 */
export const derivedTransferPaths = (categories: number) => Math.max(0, categories * (categories - 1));

/** 派生:信号通量 = 曝光 + 阅读 + 互动 × 50(互动加权)。展示用,体现"系统在动" */
export const derivedSignalFlux = (imp: number, reads: number, inter: number) =>
  imp + reads + inter * 50;

// ─────────────────────────────────────────────
// 格式化
// ─────────────────────────────────────────────

/** 紧凑中文数字:31,685,547 → "3,168万";1,824 → "1,824" */
export function cnNum(n: number): string {
  if (!isFinite(n)) return "0";
  if (n >= 1e8) return trimZero(n / 1e8) + "亿";
  if (n >= 1e6) return Math.floor(n / 1e4).toLocaleString("en-US") + "万";
  if (n >= 1e4) return (n / 1e4).toFixed(1) + "万";
  return Math.round(n).toLocaleString("en-US");
}
function trimZero(x: number) { return x.toFixed(2).replace(/\.?0+$/, ""); }

/** 千分位整数 */
export function comma(n: number): string {
  return Math.round(n).toLocaleString("en-US");
}

// ─────────────────────────────────────────────
// 编辑级标签(杀对外行话)
// ─────────────────────────────────────────────

/**
 * 项目战线对外代号 —— 数据驱动,新表零改前端自动接入。
 * 战线全称 = 希腊字母[注册序 seq] · 品类(seq + category 来自 v_dash_projects)。
 * 注册序由 projects.created_at 决定(append-stable):新表入库即自动拿到下一个希腊字母,无需改前端。
 * 下面两个 map 仅作【缺 seq 时的兜底】(如看板库 v_dash_projects 还没 seq/category,例如指向旧库):
 * 库里有 seq → 一律走实时 seq+品类(created_at 顺序 / 品类改了也跟着变);只有缺 seq 才回落到这里,
 * 所以这些写死值【不会】盖掉活的 seq/category。新表(库里有 seq)全自动,无需在此登记。
 */
export const PROJECT_LABEL: Record<string, string> = {
  WTG_phase1: "战线 α · 个护",
  NRT_phase2: "战线 β · OTC",
  NUC_phase1: "战线 γ · 保健",
  NRT_phase3: "战线 δ · OTC",
};
export const PROJECT_SHORT: Record<string, string> = {
  WTG_phase1: "α",
  NRT_phase2: "β",
  NUC_phase1: "γ",
  NRT_phase3: "δ",
};

const GREEK = ["α", "β", "γ", "δ", "ε", "ζ", "η", "θ", "ι", "κ", "λ", "μ", "ν", "ξ", "ο", "π", "ρ", "σ", "τ", "υ", "φ", "χ", "ψ", "ω"];
/** 品类对外简写(代号更紧凑;未列则用原值)。 */
const CAT_SHORT: Record<string, string> = { "OTC药": "OTC", "保健品": "保健", "食品饮料": "食饮", "医疗器械": "医械", "3C数码": "3C", "家居家电": "家电", "服饰鞋包": "服饰" };

export type FrontMeta = { project_id: string; seq?: number; category?: string };
function greekOf(seq?: number): string { return seq && seq >= 1 ? GREEK[(seq - 1) % GREEK.length] : "·"; }
/** 对外战线全称:战线 ε · 美妆。数据驱动优先 —— 有 seq 就用实时 seq+品类;只有缺 seq 才回落兜底 map,再没有就只写品类,不露项目代号。 */
export function frontLabel(p: FrontMeta): string {
  const cat = CAT_SHORT[p.category ?? ""] ?? p.category ?? "—";
  if (p.seq && p.seq >= 1) return `战线 ${greekOf(p.seq)} · ${cat}`;
  return PROJECT_LABEL[p.project_id] ?? `战线 · ${cat}`;
}
/** 对外战线短号:ε。数据驱动优先;只有缺 seq 才回落兜底 map。 */
export function frontShort(p: FrontMeta): string {
  if (p.seq && p.seq >= 1) return greekOf(p.seq);
  return PROJECT_SHORT[p.project_id] ?? "·";
}

/**
 * 【仅对内 /console 用】真实战线名 —— 明确标到具体项目/品牌,不做对外的希腊代号遮罩。
 * 对外页(/ 与 /board)严禁用本函数;新项目缺登记时回落 project_id(仍明确,如 TXQ_phase1)。
 */
export const PROJECT_NAME: Record<string, string> = {
  WTG_phase1: "WTG",
  NRT_phase2: "NRT_phase2",
  NRT_phase3: "NRT_phase3",
  NUC_phase1: "NUC",
  HXZ_QD: "HXZ_QD",
  HXZ_FB: "HXZ_FB",
  TGV_phase1: "TGV 维他命",
  RIO_phase1: "RIO",
  TXQ_phase1: "TXQ",
};
export function consoleLabel(p: FrontMeta): string {
  return PROJECT_NAME[p.project_id] ?? p.project_id;
}

/** 生态节点对外名(已脱掉"通道/馆员"行话) */
export const NODE_LABEL: Record<string, { label: string; sub?: string }> = {
  feishu:        { label: "全域投放数据流", sub: "OMNIDATA" },
  truth_vault:   { label: "ROC 智能中台",   sub: "结构化策略库" },
  channel1:      { label: "跨域审美注入",   sub: "VIBE INJECTION" },
  channel2:      { label: "AI 决策回流",    sub: "STRATEGY RECALL" },
  autowriter:    { label: "AI 创作工作台",  sub: "AI WRITER DESK" },
  sanshengliubu: { label: "智能仿写网络",   sub: "SSL ENGINE" },
  decentralized: { label: "去中心化创作网络", sub: "DCN · 规划中" },
};

/** 活动播报(滚动条,全部走专业口径) */
export const TICKER_EVENTS: string[] = [
  "AI 决策回流 · 为新选题匹配 5 张爆款策略卡",
  "跨域审美注入 · 同步 25 条验证级爆款样本",
  "ROC 智能中台 · 结构化策略内核 +50",
  "数据飞轮 · 跨品类策略迁移命中 +1",
  "全域投放 · 当日内容资产入库 +200",
  "AI 创作工作台 · 调用飞轮策略库生成新稿",
  "智能仿写网络 · 高权重爆款审美注入完成",
  "全链路心跳 · 在线",
];

/** 确定性 S 形复利上扬序列(用于增长曲线)。 */
export function cumulativeSeries(total: number, points = 24): number[] {
  const out: number[] = [];
  for (let i = 1; i <= points; i++) {
    const t = i / points;
    const eased = Math.pow(t, 1.7); // 先缓后陡 = 复利
    out.push(Math.round(total * eased));
  }
  return out;
}
