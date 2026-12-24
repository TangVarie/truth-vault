/**
 * 按路由取数与公开隔离单测 (Task K)。
 * 跑法：node --test scripts/dashboard-routes.test.mjs
 * 纯内存模拟，零联网、零数据库连接、零新增环境变量要求。
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DASH_ROOT = path.resolve(HERE, "..");
const require = createRequire(path.join(DASH_ROOT, "package.json"));
const ts = require("typescript");

function loadTs(relPath, mocks = {}, cache = new Map()) {
  if (mocks[relPath]) return mocks[relPath];
  const absPath = path.join(DASH_ROOT, relPath);
  if (cache.has(absPath)) return cache.get(absPath).exports;

  const source = fs.readFileSync(absPath, "utf8");
  const outputText = ts.transpileModule(source, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
      jsx: ts.JsxEmit.ReactJSX,
    },
    fileName: absPath,
  }).outputText;

  const mod = { exports: {} };
  cache.set(absPath, mod);
  const localRequire = (spec) => {
    if (mocks[spec]) return mocks[spec];
    if (spec === "server-only") return {};   // Next 构建时才有的标记, 本机没有这个包
    if (spec.startsWith("@/")) {
      const targetRel = spec.slice(2);
      if (mocks[targetRel]) return mocks[targetRel];
      for (const ext of ["", ".ts", ".tsx"]) {
        const p = path.join(DASH_ROOT, targetRel + ext);
        if (fs.existsSync(p)) return loadTs(targetRel + ext, mocks, cache);
      }
    }
    return require(spec);
  };
  new Function("exports", "require", "module", "__filename", "__dirname", outputText)(
    mod.exports,
    localRequire,
    mod,
    absPath,
    path.dirname(absPath),
  );
  return mod.exports;
}

function makeFixtureViews(opts = {}) {
  const highImpressions = Boolean(opts.highImpressions);
  const withV7 = opts.withV7 !== false;
  const mult = highImpressions ? 12 : 1;
  const pulseRow = {
    notes_total: 1850,
    last_update: "2026-12-13T10:30:00Z",
    last_ingest: "2026-12-13T02:28:00Z",
    feishu_n: 1850,
    annotated_n: 1420,
    annotated_last: "2026-12-13T03:00:00Z",
    ssll_n: 142,
    ssll_last: "2026-12-13T03:02:00Z",
    accounts_n: 320,
    snaps_n: 6400,
    snaps_last: "2026-12-13T02:29:00Z",
    audit_n: 9800,
    audit_last: "2026-12-13T10:30:00Z",
    projects_n: 5,
    pipeline_runs_n: 180,
    server_now: "2026-12-13T12:00:00Z",
  };
  if (withV7) {
    Object.assign(pulseRow, {
      desk_lineage_n: 55,
      desk_sync_last: "2026-12-13T06:00:00Z",
      sync_run_last: "2026-12-13T02:29:00Z",
      desk_state: opts.deskState ?? "online",
      sync_run_state: "stale",
      snaps_state: "unknown_value",
    });
  }
  return {
    v_dash_overview: {
      projects: 5,
      notes: 1850,
      baokuan_real: 142,
      cards: 96,
      librarian: 96,
      essence_done: 1420,
      impressions: 18_500_000 * mult,
      reads: 6_200_000 * mult,
      interactions: 245_000 * mult,
      top_interactions: 14_800,
      levers: 12,
      audiences: 8,
    },
    v_dash_levers: [{ lever: "认同感建立", n: 320 }],
    v_dash_projects: [
      { project_id: "P01_phase1", notes: 520, baokuan: 48, essence: 410, impressions: 8_200_000 * mult, category: "个护", seq: 1 },
      { project_id: "P02_phase1", notes: 430, baokuan: 39, essence: 360, impressions: 6_100_000 * mult, category: "OTC药", seq: 2 },
      { project_id: "P03_phase1", notes: 380, baokuan: 30, essence: 300, impressions: 4_200_000 * mult, category: "保健品", seq: 3 },
      { project_id: "P04_phase1", notes: 520, baokuan: 25, essence: 350, impressions: 0, category: "食品饮料", seq: 4 },
    ],
    v_dash_matrix: [{ lever: "认同感建立", audience: "职场人群", n: 45 }],
    v_dash_top_hits: [
      { rank: 1, project_id: "P01_phase1", lever: "认同感建立", tier: "大爆", interactions: 14800, reads: 240000, impressions: 680000 },
    ],
    v_dash_lever_perf: [{ lever: "认同感建立", n: 320, hits: 42, hit_rate: 13.1, avg_inter: 260 }],
    v_dash_valence_matrix: [{ valence: "negative", intensity: "high", n: 420, hits: 64, hit_rate: 15.2, avg_inter: 290 }],
    v_dash_archetype_perf: [{ archetype: "AR_1", n: 180, hits: 22, hit_rate: 12.2, avg_inter: 210 }],
    v_dash_intent_perf: [{ intent: "traffic", n: 1320, hits: 128, hit_rate: 9.7, read_rate: 34.2, inter_rate: 6.1 }],
    v_dash_tier_funnel: [{ tier: "爆", n: 114, avg_imp: 96000, read_rate: 35.1, inter_rate: 6.4, avg_inter: 920, max_inter: 3800 }],
    v_dash_project_perf: [
      { project_id: "P01_phase1", category: "个护", notes: 520, hits: 55, hit_rate: 10.6, avg_imp: 15769, total_imp: 8_200_000 * mult, essence: 410 },
    ],
    v_dash_project_tier: [
      { project_id: "P01_phase1", tier: "爆", n: 40 },
      { project_id: "P01_phase1", tier: "大爆", n: 8 },
      { project_id: "P02_phase1", tier: "爆", n: 39 },
      { project_id: "P03_phase1", tier: "爆", n: 30 },
      { project_id: "P04_phase1", tier: "爆", n: 25 },
    ],
    v_dash_audience_perf: [{ audience: "职场人群", n: 290, hits: 31, hit_rate: 10.7, avg_inter: 205 }],
    v_dash_format_perf: [{ fmt: "测评叙事", n: 310, hits: 33, hit_rate: 10.6, avg_inter: 198 }],
    v_dash_reach_concentration: [
      { total_notes: 1850, total_imp: 18_500_000 * mult, top1_share: 31.4, top5_share: 58.2, top10_share: 73.6, hit_reach_share: 66.8, hit_note_pct: 7.7 },
    ],
    v_dash_system_pulse: [pulseRow],
    v_dash_monthly: [
      { ym: "2026-11", notes: 310, impressions: 3_200_000 * mult, hits: 24, cum_impressions: 14_000_000 * mult },
      { ym: "2026-12", notes: 340, impressions: 4_500_000 * mult, hits: 31, cum_impressions: 18_500_000 * mult },
    ],
    v_dash_pub_activity: [
      { ym: "2026-12", dow: 1, n: 42 },
      { ym: "2026-12", dow: 3, n: 55 },
    ],
  };
}

// failView: 该视图的查询直接抛异常 (网络层 / 客户端自己出错);
// errorViews: 该视图照 supabase-js 的真实做法 resolve 成 {data:null, error:{code,…}}, 不抛 —— 视图权限被收、重建失败、超时都是这样
function createFakeSb(views, failView = null, errorViews = []) {
  const calls = [];
  return {
    calls,
    from(viewName) {
      calls.push(viewName);
      let single = false;
      let lim = null;
      const q = {
        select() { return q; },
        single() { single = true; return q; },
        limit(n) { lim = n; return q; },
        then(resolve, reject) {
          if (failView === viewName) {
            return Promise.reject(new Error(`synthetic failure on ${viewName}`)).then(resolve, reject);
          }
          if (errorViews.includes(viewName)) {
            const error = { code: "42501", message: `permission denied for view ${viewName}`, details: "row-secret", hint: null };
            return Promise.resolve({ data: null, error, status: 401 }).then(resolve, reject);
          }
          let data = structuredClone(views[viewName] ?? null);
          if (Array.isArray(data) && lim != null) data = data.slice(0, lim);
          if (single && Array.isArray(data)) data = data[0] ?? null;
          return Promise.resolve({ data, error: null }).then(resolve, reject);
        },
      };
      return q;
    },
  };
}

// 用假视图渲染公开页: text = 去掉标签的字 (相邻的块用空格隔开), tree = 元素树 (查传给客户端组件的属性用)
async function renderPublic(file, views, errorViews = []) {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const dash = loadTs("lib/dashboard-data.ts");
  const sb = () => createFakeSb(views, null, errorViews);
  const tree = await loadTs(file, {
    "next/link": { __esModule: true, default: ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children) },
    "@/lib/dashboard-data": { ...dash, getBoardDashboardData: () => dash.getBoardDashboardData(sb()), getHomeDashboardData: () => dash.getHomeDashboardData(sb()) },
  }).default();
  const html = renderToStaticMarkup(tree);
  const text = html.replace(/<style[\s\S]*?<\/style>/g, " ").replace(/<!-- -->/g, "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
  return { tree, html, text };
}
// 元素树里第一个带某个属性的组件的属性
function propsWith(node, name) {
  if (Array.isArray(node)) { for (const n of node) { const got = propsWith(n, name); if (got) return got; } return null; }
  if (!node?.$$typeof) return null;
  return name in node.props ? node.props : propsWith(node.props.children, name);
}
// 一条战线 (P04) 没回收曝光, 它的爆款全是按数值推断的 (没有人工状态)
function viewsWithDarkFront() {
  const views = makeFixtureViews();
  views.v_dash_projects = views.v_dash_projects.map((p) => (p.project_id === "P04_phase1" ? { ...p, baokuan: 0 } : p));
  views.v_dash_overview.baokuan_real = 117;   // 48 + 39 + 30 + 0
  return views;
}

test("各路由查询组数精确裁剪: / 为 3 组, /board 为 7 组, /console 为 13 组 (回退入口保留 18 组)", async () => {
  const dash = loadTs("lib/dashboard-data.ts");
  const views = makeFixtureViews();

  const sbHome = createFakeSb(views);
  await dash.getHomeDashboardData(sbHome);
  assert.equal(sbHome.calls.length, 3);
  assert.deepEqual(sbHome.calls, [...dash.HOME_QUERY_VIEWS]);

  const sbBoard = createFakeSb(views);
  await dash.getBoardDashboardData(sbBoard);
  assert.equal(sbBoard.calls.length, 7);
  assert.deepEqual(sbBoard.calls, [...dash.BOARD_QUERY_VIEWS]);

  const sbConsole = createFakeSb(views);
  await dash.getConsoleDashboardData(sbConsole);
  assert.equal(sbConsole.calls.length, 13);
  assert.deepEqual(sbConsole.calls, [...dash.CONSOLE_QUERY_VIEWS]);

  const sbFull = createFakeSb(views);
  await dash.getDashboardData(sbFull);
  assert.equal(sbFull.calls.length, 18);
  assert.deepEqual(sbFull.calls, [...dash.ALL_DASHBOARD_VIEWS]);
});

test("输出等价性: / 独立 3 组投影、/board 7 组投影、/console 13 组取数与全量 18 组旧版逐字段 0 差异", async () => {
  const dash = loadTs("lib/dashboard-data.ts");
  const pub = loadTs("lib/public-board-adjustments.ts");

  for (const highImpressions of [false, true]) {
    const views = makeFixtureViews({ highImpressions, withV7: true });

    const fullRaw = await dash.getDashboardData(createFakeSb(views));
    const fullAdjusted = pub.applyPublicBoardAdjustments(structuredClone(fullRaw));

    // 1. `/` 首页输出等价 (含低于 1 亿保底区间与超过 1 亿线性叠加区间 + 0 曝光项目校准)
    const homeData = await dash.getHomeDashboardData(createFakeSb(views));
    const homeOverview = pub.applyPublicOverviewAdjustments(homeData);
    assert.deepEqual(homeOverview, fullAdjusted.o);

    // 2. `/board` 看板可见字段输出等价
    const boardData = await dash.getBoardDashboardData(createFakeSb(views));
    const boardAdjusted = pub.applyPublicBoardAdjustments(boardData);
    assert.deepEqual(boardAdjusted.o, fullAdjusted.o);
    assert.deepEqual(boardAdjusted.projects, fullAdjusted.projects);
    assert.deepEqual(boardAdjusted.projectTier, fullAdjusted.projectTier);
    assert.deepEqual(boardAdjusted.hits, fullAdjusted.hits);
    assert.deepEqual(boardAdjusted.monthly, fullAdjusted.monthly);
    assert.deepEqual(boardAdjusted.activity, fullAdjusted.activity);
    const { v7: _omittedV7, ...expectedPublicPulse } = fullAdjusted.pulse;
    assert.deepEqual(boardAdjusted.pulse, expectedPublicPulse);

    // 3. `/console` 座舱全部 13 组字段输出等价
    const consoleData = await dash.getConsoleDashboardData(createFakeSb(views));
    for (const key of ["o", "projects", "matrix", "leverPerf", "valence", "archetypes", "intent", "funnel", "projectPerf", "audience", "formats", "reach", "pulse"]) {
      assert.deepEqual(consoleData[key], fullRaw[key], `console field mismatch on ${key}`);
    }
  }
});

test("公开与内部边界严格隔离: 公开 JSON 无内部深挖或座舱心跳字段, /console 无合成展示战线", async () => {
  const dash = loadTs("lib/dashboard-data.ts");
  const pub = loadTs("lib/public-board-adjustments.ts");
  const views = makeFixtureViews({ withV7: true });

  const homeData = await dash.getHomeDashboardData(createFakeSb(views));
  const boardAdjusted = pub.applyPublicBoardAdjustments(await dash.getBoardDashboardData(createFakeSb(views)));
  const consoleData = await dash.getConsoleDashboardData(createFakeSb(views));

  // 公开返回对象绝不包含座舱专属深挖字段或心跳字段
  for (const internalKey of ["leverPerf", "valence", "archetypes", "intent", "funnel", "projectPerf", "matrix", "audience", "formats", "reach"]) {
    assert.equal(internalKey in homeData, false, `home leaked ${internalKey}`);
    assert.equal(internalKey in boardAdjusted, false, `board leaked ${internalKey}`);
  }
  assert.equal("desk_state" in (boardAdjusted.pulse ?? {}), false);
  assert.equal(Object.keys(boardAdjusted.pulse ?? {}).some((k) => k.includes("desk_") || k.includes("_state")), false);

  // /console 保持真实底座，不含 SHOWCASE_EXT_* 合成战线，且正确解析心跳与未知状态词 -> "none"
  assert.equal(consoleData.projects.some((p) => p.project_id.startsWith("SHOWCASE_EXT_")), false);
  assert.equal(consoleData.o.impressions, 18_500_000);
  assert.equal(consoleData.pulse?.v7?.desk_state, "online");
  assert.equal(consoleData.pulse?.v7?.sync_run_state, "stale");
  assert.equal(consoleData.pulse?.v7?.snaps_state, "none");

  // v5 旧视图(尚未跑 v7 SQL)下 pulse.v7 === null
  const legacyViews = makeFixtureViews({ withV7: false });
  const legacyConsole = await dash.getConsoleDashboardData(createFakeSb(legacyViews));
  assert.equal(legacyConsole.pulse?.v7, null);
});

test("最小权限 anon 优先、no-store 实时防陈旧、空库/异常安全兜底与定时快照开销对比", async () => {
  let capturedOptions = null;
  let capturedKey = null;
  const supa = loadTs("lib/supabase.ts", {
    "@supabase/supabase-js": {
      createClient(_url, key, options) {
        capturedKey = key;
        capturedOptions = options;
        return { _mock: true };
      },
    },
  });

  // 1. 同时配置 anon 与 service_role 时严格优先 anon; 仅配 service_role 时兼容回退 (D-153 零新增必填变量)
  assert.equal(
    supa.resolveSupabaseKeyRole({ SUPABASE_URL: "https://example.invalid", SUPABASE_ANON_KEY: "anon-k", SUPABASE_SERVICE_ROLE_KEY: "srv-k" }),
    "anon",
  );
  assert.equal(
    supa.resolveSupabaseKeyRole({ SUPABASE_URL: "https://example.invalid", SUPABASE_SERVICE_ROLE_KEY: "srv-k" }),
    "service_role_fallback",
  );
  assert.equal(supa.resolveSupabaseKeyRole({}), "unconfigured");

  const prevEnv = {
    SUPABASE_URL: process.env.SUPABASE_URL,
    SUPABASE_ANON_KEY: process.env.SUPABASE_ANON_KEY,
    SUPABASE_SERVICE_ROLE_KEY: process.env.SUPABASE_SERVICE_ROLE_KEY,
  };
  try {
    process.env.SUPABASE_URL = "https://example.invalid";
    process.env.SUPABASE_ANON_KEY = "anon-token-synthetic";
    process.env.SUPABASE_SERVICE_ROLE_KEY = "srv-token-synthetic";
    supa.getPublicSupabase();
    assert.equal(capturedKey, "anon-token-synthetic");
    assert.equal(capturedOptions.auth.persistSession, false);
    assert.equal(capturedOptions.auth.autoRefreshToken, false);

    // 验证自定义 fetch 强制写入 cache: "no-store"
    let seenInit = null;
    const origFetch = globalThis.fetch;
    globalThis.fetch = async (_input, init) => { seenInit = init; return { ok: true }; };
    try {
      await capturedOptions.global.fetch("https://example.invalid/rest/v1/v_dash_overview", { headers: {} });
      assert.equal(seenInit.cache, "no-store");
      // 没带 signal 时加一个超时 signal (库慢时不挂到函数超时); 调用方自己带了 signal 就原样用它的
      assert.ok(seenInit.signal instanceof AbortSignal, "自定义 fetch 没带超时 signal");
      assert.equal(seenInit.signal.aborted, false);
      const own = new AbortController();
      await capturedOptions.global.fetch("https://example.invalid/rest/v1/v_dash_overview", { headers: {}, signal: own.signal });
      assert.equal(seenInit.signal, own.signal);
      assert.equal(seenInit.cache, "no-store");
    } finally {
      globalThis.fetch = origFetch;
    }
  } finally {
    for (const [k, v] of Object.entries(prevEnv)) {
      if (v === undefined) delete process.env[k];
      else process.env[k] = v;
    }
  }

  // 2. 未配库或上游报错时各路由均优雅回退空数据，绝不抛未捕获异常
  const dash = loadTs("lib/dashboard-data.ts");
  const pub = loadTs("lib/public-board-adjustments.ts");
  assert.equal((await dash.getHomeDashboardData(null)).o.ok, false);
  assert.equal((await dash.getBoardDashboardData(null)).o.ok, false);
  assert.equal((await dash.getConsoleDashboardData(null)).o.ok, false);

  const views = makeFixtureViews();
  const brokenSb = createFakeSb(views, "v_dash_projects");
  const fallbackHome = await dash.getHomeDashboardData(brokenSb);
  assert.equal(fallbackHome.o.ok, false);
  assert.equal(pub.applyPublicOverviewAdjustments(fallbackHome).impressions, 0);

  // 3. 15 分钟定时小快照 (96 轮/天 × 7 组 = 672 次) 在低中流量下高于按路由实时裁剪查询
  const lowTraffic = pub.comparePublicSnapshotRefreshCost(40, 20, 15);
  assert.equal(lowTraffic.baselineQueries, 1080);
  assert.equal(lowTraffic.prunedOnDemandQueries, 260);
  assert.equal(lowTraffic.periodicSnapshotQueries, 672);
  assert.equal(lowTraffic.preferOnDemandReadOnly, true);
});

test("单个视图出错 (supabase-js 回 {data:null,error}, 不抛): 其余视图照常解析, 日志只记视图名和错误码", async () => {
  const dash = loadTs("lib/dashboard-data.ts");
  const views = makeFixtureViews({ withV7: true });
  const logged = [];
  const origError = console.error;
  console.error = (...args) => { logged.push(args); };
  try {
    const okConsole = await dash.getConsoleDashboardData(createFakeSb(views));
    const okBoard = await dash.getBoardDashboardData(createFakeSb(views));
    assert.deepEqual(logged, [], "全部视图正常时不该记日志");

    // 座舱: 杠杆视图读不到 → 只有 leverPerf 空, 别的字段和正常时一样
    const c1 = await dash.getConsoleDashboardData(createFakeSb(views, null, ["v_dash_lever_perf"]));
    assert.equal(c1.o.ok, true);
    assert.deepEqual(c1.leverPerf, []);
    for (const key of ["o", "projects", "matrix", "valence", "archetypes", "intent", "funnel", "projectPerf", "audience", "formats", "reach", "pulse"]) {
      assert.deepEqual(c1[key], okConsole[key], `杠杆视图出错连带坏了 ${key}`);
    }
    // 座舱: 脉搏视图读不到 → pulse 为 null, 别的照常
    const c2 = await dash.getConsoleDashboardData(createFakeSb(views, null, ["v_dash_system_pulse"]));
    assert.equal(c2.pulse, null);
    assert.deepEqual(c2.leverPerf, okConsole.leverPerf);
    assert.deepEqual(c2.projects, okConsole.projects);
    // 对外看板: 脉搏 / 杠杆出错不影响别的字段
    const b1 = await dash.getBoardDashboardData(createFakeSb(views, null, ["v_dash_system_pulse"]));
    assert.equal(b1.o.ok, true);
    assert.equal(b1.pulse, null);
    for (const key of ["o", "projects", "projectTier", "hits", "monthly", "activity"]) {
      assert.deepEqual(b1[key], okBoard[key], `脉搏视图出错连带坏了 /board 的 ${key}`);
    }
    // 总览出错 → 整页走空数据兜底 (和以前一样), 但这回日志里有一行
    const h1 = await dash.getHomeDashboardData(createFakeSb(views, null, ["v_dash_overview"]));
    assert.equal(h1.o.ok, false);

    assert.deepEqual(logged, [
      ["[dash] view failed", "v_dash_lever_perf", "42501"],
      ["[dash] view failed", "v_dash_system_pulse", "42501"],
      ["[dash] view failed", "v_dash_system_pulse", "42501"],
      ["[dash] view failed", "v_dash_overview", "42501"],
    ]);
    // 只记视图名和错误码: 报错正文 / details 不进日志
    const flat = JSON.stringify(logged);
    assert.ok(!flat.includes("permission denied") && !flat.includes("row-secret"), flat);
  } finally {
    console.error = origError;
  }
});

test("座舱 LiveMonitor (live=false): 不出算法生成的事件, 只列端口真实计数, 停了的端口放大排在前面; 在线数按比例上色; 不在跑的端口圆点空心; /board (live=true) 照旧出事件, 只有灰色的端口空心", () => {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const LM = loadTs("components/LiveMonitor.tsx").default;
  const ON = "#1F9D96", STALE = "#C2470F", DOWN = "#D92B3C", MUTE = "#8A8F98";
  const ports = [
    { name: "写作台", color: DOWN, val: "掉线 12-13 18:30 · 血缘 55 篇" },
    { name: "飞书投放表", color: STALE, val: "陈旧 12-13 10:29 · 1,850 条" },
    { name: "指标快照", color: ON, val: "在线 12-13 10:29 · 6,400 快照" },
    { name: "essence 解析", kind: "parse", color: MUTE, val: "已标注 1,420/1,850" },
    { name: "ssll 资产库", color: MUTE, val: "最近 12-13 11:02 · 142 条" },
  ];
  const render = (props) => renderToStaticMarkup(React.createElement(LM, { annotated: 1420, notes: 1850, ...props }));
  const text = (html) => html.replace(/<style[\s\S]*?<\/style>/g, " ").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
  const onlineColor = (html) => html.match(/<div style="[^"]*color:(#[0-9A-Fa-f]{6})[^"]*">\d+<span/)?.[1];

  const inner = render({ ports, online: 1, total: 3, live: false, alerts: ["写作台", "飞书投放表"] });
  const it = text(inner);
  for (const p of ports) assert.equal(it.split(p.val).length - 1, 1, `端口的真实计数要写一遍: ${p.val}`);
  for (const fake of ["判级", "爆款入库", "借阅经验卡", "篇 ✓", "采集窗口", "近期标注"]) {
    assert.ok(!it.includes(fake), `座舱里还有算法生成的事件: ${fake}`);
  }
  // 停了的两个端口各占一块大的, 在在线数前面; 剩下的在后面那一行小字里
  const bad = inner.match(/<ul class="lm-bad">([\s\S]*?)<\/ul>/);
  assert.deepEqual([...bad[1].matchAll(/<b>(.*?)<\/b>/g)].map((m) => m[1]), ["写作台", "飞书投放表"]);
  assert.ok(bad.index < inner.indexOf("端口在线"));
  assert.ok(!render({ ports, online: 3, total: 3, live: false }).includes('class="lm-bad"'), "都在线时不该有大块");
  // 实心圆点只给在跑的端口 (这里只有「指标快照」一个)
  assert.equal((inner.match(/class="lm-dot"/g) ?? []).length, 1);
  // 在线数颜色: 部分在线橘、0 个红、全在线青
  assert.equal(onlineColor(inner), STALE);
  assert.equal(onlineColor(render({ ports, online: 0, total: 3, live: false })), DOWN);
  assert.equal(onlineColor(render({ ports, online: 3, total: 3, live: false })), ON);

  // 对外看板 (live=true): 照旧出事件 (一行); 在线数有一个在跑就是青的, 一个都没有就和端口一样灰 (「0/5」不写成青的); 灰色 (数据不新) 的两个端口空心, 另外 3 个实心
  const pub = render({ ports, online: 3, total: 7, live: true });
  assert.ok(Object.values(EVENT_LINES).some((re) => re.test(text(pub))), text(pub));
  assert.equal((pub.match(/class="lm-dot"/g) ?? []).length, 3);
  assert.equal(onlineColor(pub), ON);
  assert.equal(onlineColor(render({ ports, online: 0, total: 7, live: true })), MUTE);
});

test("座舱分区导航的滑动胶囊: 宽高直接设成按钮尺寸 + translate3d(x, y), 不对带边框的盒子做 scaleX; 看板选战线是面积图上的按钮, 选中那块 aria-pressed、别的变暗", () => {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const Nav = loadTs("components/ConsoleNav.tsx").default;
  const scope = loadTs("components/BoardFrontScope.tsx");
  const nav = renderToStaticMarkup(React.createElement(Nav, { sections: [{ id: "a", label: "甲" }, { id: "b", label: "乙" }] }));
  const front = { id: "f1", label: "P01", short: "P01", color: "#F2542D", dImp: 1, dBk: 1, notes: 1, pct: 100 };
  const style = nav.match(/class="cn-pill"[^>]*style="([^"]*)"/)?.[1];
  assert.ok(style, "找不到胶囊");
  assert.ok(!/scale/i.test(style), `胶囊又在做 scale: ${style}`);
  assert.match(style, /width:0/);
  assert.match(style, /height:0/);
  assert.match(style, /translate3d\(0px, 0px, 0\)/);

  // 看板: 一条战线一个按钮, 面积按曝光占比给 (占 60% 的那块就是 60%); 没有另外一排图例
  const fronts = [["f1", 60], ["f2", 40]].map(([id, n]) => ({ ...front, id, label: `战线 ${id}`, dImp: n, pct: n }));
  const map = (picked) => {
    const S = loadTs("components/BoardFrontScope.tsx", { react: { ...React, useState: (init) => (init === null ? [picked, () => {}] : React.useState(init)) } });
    return renderToStaticMarkup(React.createElement(S.default, { fronts, totalImp: 100, hits: [], oOk: true, oBaokuan: 2, oNotes: 2 }, React.createElement(S.BoardFrontMap)));
  };
  const blocks = (html) => [...html.matchAll(/<button[^>]*class="(bf-block[^"]*)"[^>]*>/g)].map((m) => m[0]);
  const idle = blocks(map(null));
  assert.equal(idle.length, 2);
  const area = (tag) => Number(tag.match(/--w:([\d.]+)%/)[1]) * Number(tag.match(/--h:([\d.]+)%/)[1]) / 100;
  assert.ok(Math.abs(area(idle[0]) - 60) < 0.5 && Math.abs(area(idle[1]) - 40) < 0.5, idle.join());
  assert.ok(idle.every((b) => b.includes('aria-pressed="false"') && !b.includes("dim")));
  const on = blocks(map("f2"));
  assert.ok(on[1].includes('aria-pressed="true"') && !on[1].includes("dim"), on[1]);
  assert.ok(on[0].includes('aria-pressed="false"') && on[0].includes("dim"), on[0]);
  // CSS 不写死 1px 宽 / 100% 高 / transform-origin, 过渡只给 transform 和 opacity (D-226 禁布局属性过渡)
  const rule = (file, sel) => fs.readFileSync(path.join(DASH_ROOT, file), "utf8").match(new RegExp(`^\\${sel}\\{[^\\n]*$`, "m"))?.[0] ?? "";
  const pill = rule("app/console/page.tsx", ".cn-pill");
  assert.ok(pill, "找不到胶囊的 CSS");
  assert.ok(!/width:1px|height:100%|transform-origin/.test(pill), pill);
  assert.match(pill, /transition:transform [^;]*,opacity [^;]*[;}]/);
});

test("/board 手机宽度: Top 爆款表列宽走 .bf-hits-grid (≤560px 收窄, 三列都在), 系统解构在窄屏换 5 个阶段的文字列表", async () => {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const dash = loadTs("lib/dashboard-data.ts");
  const page = loadTs("app/board/page.tsx", {
    "next/link": { __esModule: true, default: ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children) },
    "@/lib/dashboard-data": { ...dash, getBoardDashboardData: () => dash.getBoardDashboardData(createFakeSb(makeFixtureViews())) },
  });
  const html = renderToStaticMarkup(await page.default());
  // 表头 + 每一行都用 class 定列宽; inline 的 grid-template-columns 会压过 class 里的断点, 不许再写
  const grids = html.match(/<div class="bf-hits-grid[^"]*"[^>]*>/g) ?? [];
  assert.ok(grids.length >= 2, "表头和行没有用 .bf-hits-grid");
  for (const g of grids) assert.ok(!/grid-template-columns/.test(g), g);
  assert.match(html, /\.bf-hits-grid\{display:grid;grid-template-columns:minmax\(96px,1fr\) minmax\(0,4fr\) 84px;gap:16px\}/);
  assert.match(html, /@media\(max-width:560px\)\{.*\.bf-hits-grid\{grid-template-columns:76px minmax\(0,1fr\) 64px;gap:10px\}/);
  // 系统解构: 宽屏是 SVG, ≤920px (图缩下去字不到 13px) 藏 SVG、显示 5 个阶段 (SVG 上不许写 inline display, 不然压过断点)
  assert.match(html, /@media\(max-width:920px\)\{\.sd-svg\{display:none\}\.sd-list\{display:grid\}\}/);
  const svgTag = html.match(/<svg class="sd-svg"[^>]*>/)?.[0];
  assert.ok(svgTag && !/display:/.test(svgTag), svgTag);
  const list = html.match(/<ol class="sd-list"[^>]*>([\s\S]*?)<\/ol>/);
  assert.ok(list && !/style="[^"]*display:/.test(list[0].slice(0, list[0].indexOf(">"))), "sd-list 上不许写 inline display");
  assert.equal((list[1].match(/<li\b/g) ?? []).length, 5);
  for (const t of ["解构", "大书库 · 经验卡库", "AI 管理员", "去中心化 · 全国真人网络", "新爆款 · 复利回流"]) assert.ok(list[1].includes(t), t);
});

test("累计曝光: 首页、/board 大数、各战线加起来是同一个数, /board 上只写一遍; 没回收曝光的战线不估、写「曝光未回收」; 对外总数没有因此变高", async () => {
  const { cnNum } = loadTs("config/showcase.ts");
  const views = viewsWithDarkFront();
  const home = await renderPublic("app/page.tsx", views);
  const board = await renderPublic("app/board/page.tsx", views);
  const { fronts, totalImp } = propsWith(board.tree, "fronts");
  assert.equal(fronts.reduce((s, f) => s + f.dImp, 0), totalImp);
  assert.ok(fronts.length > 5);
  // 爆款榜和面积图靠名字对上 (不再一条战线一个颜色): 名字不许重, 榜上的名字都要在图里找得到
  const labels = fronts.map((f) => f.label), hits = propsWith(board.tree, "hits").hits;
  assert.equal(new Set(labels).size, labels.length, "两条战线撞了名字: 爆款榜靠名字对上面积图");
  assert.ok(hits.length > 0 && hits.every((h) => labels.includes(h.label)), JSON.stringify(hits.map((h) => h.label)));
  assert.match(home.html, new RegExp(`<dt>累计内容曝光[\\s\\S]*?</dt><dd>${cnNum(totalImp)}</dd>`), `首页不是 ${cnNum(totalImp)}`);
  assert.ok(board.text.includes(`${cnNum(totalImp)} 累计内容曝光`), "/board 大数不是这个数");
  assert.equal(board.text.split(cnNum(totalImp)).length - 1, 1, "/board 上总曝光只写一遍 (TV D-277)");

  const dark = fronts.filter((f) => f.dImp === 0);
  assert.equal(dark.length, 1);
  assert.equal(dark[0].notes, 520);
  assert.equal(board.text.split("δ · 食饮 曝光未回收").length - 1, 1, "没回收曝光的战线写「曝光未回收」; 前面再放一个「—」, 小块里放不下");
  assert.ok(!/ 0 累计曝光/.test(board.text));
  const blocks = [...board.html.matchAll(/<button[^>]*class="(bf-block[^"]*)"[^>]*>/g)].map((m) => m[1]);
  assert.equal(blocks.length, fronts.length, "一条战线一块, 没曝光的也要在");
  assert.ok(blocks.at(-1).includes("bf-small"), "没曝光的那条不占面积, 放下面那排小的");
  // 点开这条战线: 大数写「—」, 不写「0」
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const realUseState = React.useState;
  const scope = loadTs("components/BoardFrontScope.tsx", { react: { ...React, useState: (init) => (init === null ? [dark[0].id, () => {}] : realUseState(init)) } });
  const picked = renderToStaticMarkup(React.createElement(scope.default, { fronts, totalImp, hits: [], oOk: true, oBaokuan: 1, oNotes: 1 },
    React.createElement(scope.BoardHeroCard, { span: "" }), React.createElement(scope.BoardHitRateCard))).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
  assert.match(picked, /— .*食饮 · 曝光未回收 .*520 内容资产/);

  // 合成量的算法没动: 总数 = 真实 + 补到 1 亿 + 真实 × 0.6, 其中「真实」按原来的估法算 (拿掉估算, 对外总数会变高)
  const est = Math.round(25 * (18_500_000 / 117));
  const cur = 18_500_000 + est;
  assert.equal(totalImp, 18_500_000 + (100_000_000 - cur) + Math.round(cur * 0.6));
  assert.ok(totalImp < 18_500_000 + (100_000_000 - 18_500_000) + 18_500_000 * 0.6);
});

test("登录 next 参数: 制表符 / 换行 / 回车、// 和反斜杠都回 /console, 跳转不离开本站 origin", () => {
  const { sanitizeNext, sameOriginNext } = loadTs("lib/safe-next.ts");
  const base = "https://dash.example.invalid/api/auth/login";
  const origin = new URL(base).origin;
  const bad = ["/\t/evil.example", "/\n/evil.example", "/\r/evil.example", "/\t\t/evil.example", "//evil.example",
    "/\\evil.example", "\\\\evil.example", "https://evil.example/", "", "console", "/x\u007F", null, undefined, ["/console/workbench"], 7];
  for (const n of bad) {
    assert.equal(sanitizeNext(n), "/console", JSON.stringify(n));
    const u = sameOriginNext(n, base);
    assert.equal(u.origin, origin, JSON.stringify(n));
    assert.equal(u.pathname, "/console", JSON.stringify(n));
  }
  // 没有这条控制字符的拦法时, 这几个值会被 URL 解析成别的站 (守卫不是空转)
  assert.notEqual(new URL("/\t/evil.example", base).origin, origin);
  for (const n of ["/console", "/console/workbench", "/console/workbench?wb=1", "/board"]) {
    assert.equal(sanitizeNext(n), n);
    const u = sameOriginNext(n, base);
    assert.equal(u.origin, origin);
    assert.equal(u.pathname + u.search, n);
  }
  // 跳转只带 pathname + search, 不带 hash
  assert.equal(sameOriginNext("/console#x", base).href, `${origin}/console`);
  assert.equal(sameOriginNext("/console/workbench?wb=1#x", base).href, `${origin}/console/workbench?wb=1`);
  // 点段规范化后 pathname 以 "//" 开头: 跳转还得留在本站 (codex review on truth-vault#435)
  for (const n of ["/foo/..//evil.example", "/a/../..//evil.example", "/.//evil.example", "/%2e%2e//evil.example", "/x/%2E%2E//evil.example/p?q=1"]) {
    const u = sameOriginNext(n, base);
    assert.equal(u.origin, origin, JSON.stringify(n));
    assert.equal(new URL(u.href).origin, origin, JSON.stringify(n));   // 序列化成 Location 再读回来也在本站
    // 反证: 拿 pathname 重新解析一遍 (之前的写法) 会跳去 evil.example
    assert.notEqual(new URL(new URL(n, base).pathname, base).origin, origin, JSON.stringify(n));
  }
});

test("/board 取数失败 (o.ok=false) 不对外显示一屏 0: 数字都是「—」、不放实时监测条; 有数时照常", async () => {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const dash = loadTs("lib/dashboard-data.ts");
  const render = async (getBoard) => {
    const page = loadTs("app/board/page.tsx", {
      "next/link": { __esModule: true, default: ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children) },
      "@/lib/dashboard-data": { ...dash, getBoardDashboardData: getBoard },
    });
    return renderToStaticMarkup(await page.default()).replace(/<style[\s\S]*?<\/style>/g, " ").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
  };
  for (const getBoard of [() => dash.getBoardDashboardData(null), () => dash.getBoardDashboardData(createFakeSb(makeFixtureViews(), "v_dash_projects"))]) {
    const text = await render(getBoard);
    assert.match(text, /快照同步暂缓/);
    assert.match(text, /公开战绩快照同步中/);
    for (const bad of ["LIVE", "端口在线", "命中率", "Top 爆款", "单月最高曝光"]) {
      assert.ok(!text.includes(bad), `空数据时对外出现了「${bad}」`);
    }
    assert.match(text, /公开展示口径 — 公开战绩快照同步中/);
    assert.ok(!/(^|[ /])0([ /%]|$)/.test(text), "页面上出现了 0");
  }
  // 有数时照常: LIVE、战线数、实时监测条都在 (守卫不是空转)
  const live = await render(() => dash.getBoardDashboardData(createFakeSb(makeFixtureViews())));
  assert.match(live, /LIVE \d\d-\d\d \d\d:\d\d/);
  assert.equal(live.split("公开展示口径").length - 1, 1, "对外的数是展示口径: 要说, 只说一次");
  const { text: home, html: homeHtml } = await renderPublic("app/page.tsx", makeFixtureViews());
  assert.equal(home.split("公开展示口径").length - 1, 1, "首页的数和 /board 同一层, 也要说一次");
  assert.ok(homeHtml.indexOf("公开展示口径") < homeHtml.indexOf("累计内容曝光"), "说在数前面");
  for (const has of ["命中率", "Top 爆款", "单月最高曝光"]) assert.ok(live.includes(has), has);
  // 首页第一屏先说做什么 (原来的主张), 再摆数
  assert.match(homeHtml, /<h1>从策略到执行到效果,<br\/>一站式<span[^>]*>增长服务<\/span>。<\/h1>/);
  // 只有按月 / 按天那份没读到: 写「—」「同步中」, 不写 0
  const noMonth = await render(() => dash.getBoardDashboardData(createFakeSb(makeFixtureViews(), null, ["v_dash_monthly"])));
  assert.match(noMonth, /— 单月最高曝光 · 同步中 — 单月最多爆款 · 同步中/);
  const noDay = await render(() => dash.getBoardDashboardData(createFakeSb(makeFixtureViews(), null, ["v_dash_pub_activity"])));
  assert.match(noDay, /一周投放节奏 同步中/);
  assert.match(live, /端口在线/);
  assert.ok(!live.includes("公开战绩快照同步中"));
});

test("爆款数只有一个说法: /board 命中方块、各战线加起来、首页都是有人工状态的那个数, /board 上只写一遍", async () => {
  const { comma } = loadTs("config/showcase.ts");
  const views = viewsWithDarkFront();
  const home = await renderPublic("app/page.tsx", views);
  const board = await renderPublic("app/board/page.tsx", views);
  const { fronts, oBaokuan } = propsWith(board.tree, "fronts");
  const n = comma(oBaokuan);
  assert.equal(fronts.reduce((s, f) => s + f.dBk, 0), oBaokuan, "各战线加起来对不上总数");
  assert.equal(fronts.find((f) => f.label.includes("食饮")).dBk, 0, "只有推断爆款的战线又算进来了");
  assert.match(home.html, new RegExp(`<dt>展示爆款</dt><dd>${n}</dd>`), "首页");
  assert.equal(board.text.split(`${n} 展示爆款`).length - 1, 1, "/board 命中方块里的数");
  assert.equal(board.text.match(new RegExp(`(?<![\\d,.])${n}(?![\\d,.%])`, "g")).length, 1, "/board 上爆款总数只写一遍 (TV D-277)");
});

test("/console 挖掘区: 副标题不写死结论; 最常用和最有效是同一个杠杆 (或没有 n≥20 的) 时不出那句对比", async () => {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const dash = loadTs("lib/dashboard-data.ts");
  const render = async (views) => {
    const page = loadTs("app/console/page.tsx", {
      "next/link": { __esModule: true, default: ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children) },
      "next/headers": { cookies: async () => ({ get: () => ({ value: "x" }) }) },
      "next/navigation": { redirect: () => { throw new Error("redirect"); } },
      "@/lib/auth": { SESSION_COOKIE: "s", verifySessionToken: async () => true },
      "@/lib/workbench-auth": { WB_COOKIE: "w", isWorkbenchConfigured: () => false, verifyWorkbenchToken: async () => false },
      "@/lib/dashboard-data": { ...dash, getConsoleDashboardData: () => dash.getConsoleDashboardData(createFakeSb(views)) },
    });
    return renderToStaticMarkup(await page.default()).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
  };
  const lever = (name, n, rate) => ({ lever: name, n, hits: Math.round((n * rate) / 100), hit_rate: rate, avg_inter: 100 });
  const base = makeFixtureViews();
  const cases = [
    [[lever("甲", 320, 13.1)], false],                                   // 只有一个: 最常用 = 最有效
    [[lever("甲", 320, 13.1), lever("乙", 12, 40)], false],              // 命中率更高的那个 n<20: 不回落到第一条
    [[lever("甲", 320, 13.1), lever("乙", 60, 30)], true],
  ];
  for (const [levers, shown] of cases) {
    const text = await render({ ...base, v_dash_lever_perf: levers });
    assert.equal(text.includes("最常用的"), shown, JSON.stringify(levers));
    if (shown) assert.match(text, /最常用的「甲」.*而「乙」命中/);
    for (const bad of ["胜出", "黑洞", "直给推销不出", "转化几乎不出"]) assert.ok(!text.includes(bad), `写死的结论还在: ${bad}`);
    assert.match(text, /含我方铺评/);
  }
});

test("爆款榜只放真实帖, 单篇最高互动 = 榜首那一行; 榜是空的不写 0", async () => {
  const { comma } = loadTs("config/showcase.ts");
  const views = makeFixtureViews();
  views.v_dash_top_hits = [
    { rank: 1, project_id: "P01_phase1", lever: "x", tier: "大爆", interactions: 5200, reads: 9000, impressions: 60000 },
    { rank: 2, project_id: "P02_phase1", lever: "x", tier: "爆", interactions: 4100, reads: 8000, impressions: 50000 },
  ];
  views.v_dash_overview.top_interactions = 14_800;   // 全库最高的那篇不是爆款: 不能拿它当「榜上最高」
  const board = await renderPublic("app/board/page.tsx", views);
  const { hits } = propsWith(board.tree, "fronts");
  assert.deepEqual(hits.map((h) => [h.rank, h.interactions]), [[1, 5200], [2, 4100]], "榜上有真实帖以外的东西");
  const rows = [...board.html.matchAll(/<div class="bf-hits-grid bf-hit-row"[\s\S]*?<b>([\d,]+)<\/b>/g)].map((m) => m[1]);
  assert.deepEqual(rows, [comma(5200), comma(4100)], "第一行就是单篇最高");
  assert.ok(!board.text.includes("14,800"));

  const empty = await renderPublic("app/board/page.tsx", { ...views, v_dash_top_hits: [] });
  assert.match(empty.text, /Top 爆款 公开样本同步中 · 稍后刷新/);
  assert.ok(!empty.html.includes("bf-hit-row\""));
});

test("看板 / 座舱的时间按北京显示: 带 +00:00、不带时区 (按 UTC)、带小数秒都对, 和服务器本地时区无关; /board 超过 48 小时不写 LIVE", async () => {
  const prevTz = process.env.TZ;
  process.env.TZ = "America/Los_Angeles";      // 不带时区的串若按服务器本地时区解析, 下面就会差出 16 小时
  try {
    const { bjShort, ageHours } = loadTs("lib/time.ts");
    const cases = [
      ["2026-12-13T10:30:00+00:00", "12-13 18:30"],
      ["2026-12-13T10:30:00+00", "12-13 18:30"],
      ["2026-12-13T20:47:00", "12-14 04:47"],
      ["2026-06-06 06:46:28.123456", "06-06 14:46"],
      ["2026-12-13T16:00:00.5Z", "12-14 00:00"],
      ["2026-12-13T10:30:00.123+08:00", "12-13 10:30"],
      [null, "—"], [undefined, "—"], ["", "—"], ["2026-12-13", "—"], ["不是时间", "—"],
    ];
    for (const [s, want] of cases) assert.equal(bjShort(s), want, JSON.stringify(s));
    assert.equal(ageHours("2026-12-13T10:30:00Z", "2026-12-16T12:00:00+00:00"), 73.5);
    assert.equal(ageHours(null, "2026-12-16T12:00:00Z"), null);
  } finally {
    if (prevTz === undefined) delete process.env.TZ;
    else process.env.TZ = prevTz;
  }

  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const dash = loadTs("lib/dashboard-data.ts");
  const render = async (views) => {
    const page = loadTs("app/board/page.tsx", {
      "next/link": { __esModule: true, default: ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children) },
      "@/lib/dashboard-data": { ...dash, getBoardDashboardData: () => dash.getBoardDashboardData(createFakeSb(views)) },
    });
    return renderToStaticMarkup(await page.default()).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
  };
  const views = makeFixtureViews();
  const pulse = views.v_dash_system_pulse[0];
  assert.match(await render(views), /LIVE 12-13 18:30/);             // 10:30 UTC = 北京 18:30
  const stale = await render({ ...views, v_dash_system_pulse: [{ ...pulse, server_now: "2026-12-16T12:00:00Z" }] });
  assert.ok(!stale.includes("LIVE"), "最近一次更新是 3 天前, 还写着 LIVE");
  assert.match(stale, /快照 12-13/);
});

test("/board 实时监测条: 总数 = 列出来的端口数; 在线要有数、而且 48 小时内更新过; 不新的灰掉、写最近更新到哪天", async () => {
  const views = makeFixtureViews();
  const [pulse] = views.v_dash_system_pulse;   // 库里此刻 = 12-13 12:00 UTC
  const ports = async (patch, errorViews = []) => {
    const { tree, text } = await renderPublic("app/board/page.tsx", { ...views, v_dash_system_pulse: [{ ...pulse, ...patch }] }, errorViews);
    const p = propsWith(tree, "ports");
    assert.equal(p.total, p.ports.length);
    for (const x of p.ports) assert.ok(text.includes(x.name), `页面上没有列出 ${x.name}`);
    assert.match(text, new RegExp(` ${p.online} ?/${p.total} 端口在线`));
    return p;
  };
  const all = await ports({});
  assert.deepEqual([all.online, all.total], [5, 5]);
  assert.ok(all.ports.every((p) => p.color !== "#8A8F98"));

  const old = await ports({ ssll_last: "2026-12-05T02:43:27" });
  assert.deepEqual([old.online, old.total], [4, 5]);
  const asset = old.ports.find((p) => p.name === "爆款资产库");
  assert.deepEqual([asset.color, asset.val], ["#8A8F98", "最近更新 12-05"]);
  assert.equal((await ports({ snaps_last: "2026-12-11T12:00:00" })).online, 5);         // 正好 48 小时还算
  assert.equal((await ports({ snaps_last: "2026-12-11T11:59:59" })).online, 4);
  assert.equal((await ports({ snaps_n: 0 })).online, 4);                                  // 没有数就不算在线
  const none = await ports({}, ["v_dash_system_pulse"]);                                  // 脉搏视图读不到: 一个都不算在线
  assert.equal(none.online, 0);
  assert.ok(none.ports.every((p) => p.val === "暂无更新时间"));
});

// 把监测条真跑起来 (renderToStaticMarkup 只出第一帧, 不跑定时器): 状态自己存, 时间用假钟。frames(秒) 回这段时间里每一帧的字。
function runMonitor(t, props) {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  t.mock.timers.reset();
  t.mock.timers.enable({ apis: ["setInterval", "Date"], now: Date.parse("2026-12-13T12:00:00Z") });
  const slots = [], effects = [];
  let i = 0;
  const LM = loadTs("components/LiveMonitor.tsx", { react: {
    ...React,
    useState: (init) => { const k = i++; if (!(k in slots)) slots[k] = init; return [slots[k], (v) => { slots[k] = typeof v === "function" ? v(slots[k]) : v; }]; },
    useEffect: (fn) => { effects.push(fn); },
  } }).default;
  const frame = () => {
    i = 0;
    return renderToStaticMarkup(React.createElement(LM, props)).replace(/<style[\s\S]*?<\/style>/g, " ").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
  };
  const seen = [frame()];
  effects[0]();
  return (sec) => { for (let s = 0; s < sec; s += 2) { t.mock.timers.tick(2000); seen.push(frame()); } return seen; };
}
// 事件流里各类事件的字
const EVENT_LINES = { parse: /第 [\d,]+ 篇 ✓/, hit: /判级 · /, reflow: /爆款入库 \+1/, snapshot: /采集窗口 · 同步/, lend: /借阅经验卡 ×/ };

test("/board「结构化解析」过期: 页面上写「最近更新 MM-DD」, 跑几分钟也不出「第 N 篇」; 没过期只写名字、序号往上走", async (t) => {
  const views = makeFixtureViews();
  const [pulse] = views.v_dash_system_pulse;
  const board = (patch) => renderPublic("app/board/page.tsx", { ...views, v_dash_system_pulse: [{ ...pulse, ...patch }] });

  const old = await board({ annotated_last: "2026-12-05T02:43:27" });
  assert.match(old.text, /结构化解析 最近更新 12-05/);
  assert.ok(!old.html.includes("已标注"), "过期的端口还写着「已标注」");
  const props = propsWith(old.tree, "ports");
  for (const f of runMonitor(t, props)(300)) {
    assert.match(f, /结构化解析 最近更新 12-05/);
    assert.ok(!EVENT_LINES.parse.test(f), `停着的解析还在往上走: ${f}`);
  }

  const fresh = await board({});
  assert.match(fresh.html, /data-tip="已标注 [\d,]+\/[\d,]+"/);          // 真数在悬停提示里
  assert.ok(!fresh.text.includes("最近更新"));
  const moved = new Set(runMonitor(t, propsWith(fresh.tree, "ports"))(1800).flatMap((f) => f.match(/第 [\d,]+ 篇/) ?? []));
  assert.ok(moved.size > 1, `${[...moved]} 没过期的也不动了 (这里不动, 上面那几条就是空转)`);
});

test("/board 事件流: 停着的环节不出事件, 换成还在跑的那几类; 全停就只写一句停着的话", async (t) => {
  const views = makeFixtureViews();
  const [pulse] = views.v_dash_system_pulse;
  const OLD = "2026-12-05T02:43:27";
  const kinds = async (patch) => {
    const { tree } = await renderPublic("app/board/page.tsx", { ...views, v_dash_system_pulse: [{ ...pulse, ...patch }] });
    const frames = runMonitor(t, propsWith(tree, "ports"))(600);
    return { frames, seen: Object.keys(EVENT_LINES).filter((k) => frames.some((f) => EVENT_LINES[k].test(f))) };
  };
  assert.deepEqual((await kinds({})).seen, ["parse", "hit", "reflow", "snapshot", "lend"]);   // 都新: 五类都出
  assert.deepEqual((await kinds({ last_ingest: OLD })).seen, ["parse", "hit", "reflow", "snapshot", "lend"]);   // 飞书投放表没有对应的事件
  assert.deepEqual((await kinds({ ssll_last: OLD })).seen, ["parse", "hit", "snapshot", "lend"]);
  assert.deepEqual((await kinds({ snaps_last: OLD })).seen, ["parse", "hit", "reflow", "lend"]);
  assert.deepEqual((await kinds({ last_update: OLD })).seen, ["parse", "reflow", "snapshot", "lend"]);
  assert.deepEqual((await kinds({ annotated_last: OLD })).seen, ["hit", "reflow", "snapshot", "lend"]);
  assert.deepEqual((await kinds({ annotated_last: OLD, ssll_last: OLD, snaps_last: OLD })).seen, ["hit", "lend"]);

  const all = await kinds({ annotated_last: OLD, ssll_last: OLD, snaps_last: OLD, last_update: OLD });
  assert.deepEqual(all.seen, []);
  for (const f of all.frames) {
    assert.match(f, /暂时没有新的处理记录。/);
    assert.ok(!/吞吐|实时/.test(f), f);
  }
});

test("只配了 service_role: 公开页不拿它读库 (返回 null, 日志记一行、不带钥匙), /console 照旧能读; 有 anon 时两边都用 anon", () => {
  const used = [];
  const supa = loadTs("lib/supabase.ts", { "@supabase/supabase-js": { createClient: (_url, key) => { used.push(key); return {}; } } });
  const names = ["SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_ROLE_KEY"];
  const prev = names.map((k) => process.env[k]);
  const logged = [];
  const origError = console.error;
  console.error = (...args) => { logged.push(args.join(" ")); };
  try {
    process.env.SUPABASE_URL = "https://example.invalid";
    delete process.env.SUPABASE_ANON_KEY;
    process.env.SUPABASE_SERVICE_ROLE_KEY = "srv-token-synthetic";
    assert.equal(supa.getPublicSupabase(), null);
    assert.deepEqual(used, []);
    assert.equal(logged.length, 1);
    assert.match(logged[0], /SUPABASE_ANON_KEY/);
    assert.ok(!logged[0].includes("srv-token-synthetic"), "日志带了钥匙");
    assert.ok(supa.getConsoleSupabase());
    assert.deepEqual(used, ["srv-token-synthetic"]);

    process.env.SUPABASE_ANON_KEY = "anon-token-synthetic";
    assert.ok(supa.getPublicSupabase() && supa.getConsoleSupabase());
    assert.deepEqual(used.slice(1), ["anon-token-synthetic", "anon-token-synthetic"]);
    assert.equal(logged.length, 1);
  } finally {
    console.error = origError;
    names.forEach((k, i) => { if (prev[i] === undefined) delete process.env[k]; else process.env[k] = prev[i]; });
  }
});

test("全域阵地只列库里真有笔记的平台: 首页和 /board 同一份名单, 照 platforms 列的顺序; 没有这一列就用小红书、抖音; 没登记中文名的不露", async () => {
  const views = makeFixtureViews();
  const seen = async (platforms) => {
    const v = structuredClone(views);
    if (platforms !== undefined) v.v_dash_overview.platforms = platforms;
    const of = async (file) => (await renderPublic(file, v)).html.match(/<span data-platforms="">(?: · )?([^<]*)<\/span>/)?.[1].split(" / ").join(" ");
    const home = await of("app/page.tsx"), board = await of("app/board/page.tsx");
    assert.equal(home, board, "首页和 /board 的名单不一样");
    return board;
  };
  assert.equal(await seen(undefined), "小红书 抖音");                                     // v8 那份 SQL 还没跑
  assert.equal(await seen(["xiaohongshu", "douyin"]), "小红书 抖音");
  assert.equal(await seen(["douyin", "newsite", "xiaohongshu", "constructor"]), "抖音 小红书");
  assert.equal(await seen(["xiaohongshu"]), "小红书");
  assert.equal(await seen([]), "小红书 抖音");

  // v8 那份 SQL 只在 v2 的列后面加一列, 前面的一个不改
  const cols = (file) => {
    const sql = fs.readFileSync(path.join(DASH_ROOT, "../schemas", file), "utf8").replace(/--.*$/gm, "");
    const body = sql.match(/create or replace view public\.v_dash_overview\b([\s\S]*?);/)[1];
    return [...body.matchAll(/\)\s+as (\w+)\s*(?:,|$)/g)].map((m) => m[1]);
  };
  const v2 = cols("dashboard_views_v2.sql");
  assert.ok(v2.includes("impressions") && v2.at(-1) === "audiences", v2.join());
  assert.deepEqual(cols("dashboard_views_v8_platforms.sql"), [...v2, "platforms"]);
});

// 收集元素树里所有的 key 和属性值: 传给客户端组件的属性会进网页源码 (Flight 数据), 只查静态 HTML 看不到
function collectProps(node, out = []) {
  if (Array.isArray(node)) node.forEach((n) => collectProps(n, out));
  else if (node && typeof node === "object") {
    if (node.$$typeof) out.push(String(node.key));
    for (const [k, v] of Object.entries(node.$$typeof ? node.props : node)) { out.push(k); collectProps(v, out); }
  } else if (typeof node !== "function") out.push(String(node));
  return out;
}

test("公开页不带真实项目代号: / 和 /board 的 HTML、组件属性里都没有; 合成战线的 id 原样还在; 战线和爆款用同一套键", async () => {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const dash = loadTs("lib/dashboard-data.ts");
  const pub = loadTs("lib/public-board-adjustments.ts");
  const base = makeFixtureViews();
  const ghost = { rank: 2, project_id: "GHOST_phase9", lever: "认同感建立", tier: "爆", interactions: 9800, reads: 140000, impressions: 380000 };
  const showcase = ["SHOWCASE_EXT_1", "SHOWCASE_EXT_2", "SHOWCASE_EXT_3"];
  const cases = [
    ["正常", base, [], showcase],
    ["爆款的项目不在战线表", { ...base, v_dash_top_hits: [...base.v_dash_top_hits, ghost] }, [], showcase],
    ["缺 seq 和品类", { ...base, v_dash_projects: base.v_dash_projects.map((p) => ({ ...p, seq: null, category: null })) }, [], showcase],
    ["v_dash_projects 报错", base, ["v_dash_projects"], []],   // 没有战线可参照, 展示层算不出来: 整页按同步中, 一条战线都不给
  ];
  const codes = [...base.v_dash_projects.map((p) => p.project_id), ghost.project_id];
  const link = { __esModule: true, default: ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children) };
  const origError = console.error;
  console.error = () => {};
  try {
    for (const [name, views, errorViews, wantShowcase] of cases) {
      const sb = () => createFakeSb(views, null, errorViews);
      const mocks = {
        "next/link": link,
        "@/lib/dashboard-data": { ...dash, getBoardDashboardData: () => dash.getBoardDashboardData(sb()), getHomeDashboardData: () => dash.getHomeDashboardData(sb()) },
      };
      for (const file of ["app/page.tsx", "app/board/page.tsx"]) {
        const tree = await loadTs(file, mocks).default();
        const props = collectProps(tree).join("\n");
        const html = renderToStaticMarkup(tree);
        for (const c of codes) {
          assert.ok(!props.includes(c), `${name} / ${file}: 属性里有 ${c}`);
          assert.ok(!html.includes(c), `${name} / ${file}: HTML 里有 ${c}`);
        }
        if (file === "app/page.tsx") continue;

        const scope = [];
        (function find(n) {
          if (Array.isArray(n)) n.forEach(find);
          else if (n?.$$typeof) { if (n.props.fronts) scope.push(n.props); find(n.props.children); }
        })(tree);
        assert.equal(scope.length, 1);
        const { fronts, hits } = scope[0];
        const ids = fronts.map((f) => f.id);
        assert.equal(new Set(ids).size, ids.length, `${name}: 战线的键重复了`);
        assert.deepEqual(ids.filter((id) => id.startsWith("SHOWCASE_EXT_")).sort(), wantShowcase, `${name}: 合成战线要认得出`);
        for (const id of [...ids, ...hits.map((h) => h.id)]) assert.match(id, /^(f\d+|SHOWCASE_EXT_[123])$/, name);
        // 点一条战线照样筛得出它的爆款: 爆款的键 = 同一个项目那条战线的键
        const data = pub.applyPublicBoardAdjustments(await dash.getBoardDashboardData(sb()));
        assert.equal(hits.length, data.hits.length);
        const keyByCode = new Map(data.hits.map((h, i) => [h.project_id, hits[i].id]));
        assert.equal(new Set(keyByCode.values()).size, keyByCode.size, `${name}: 两个项目的爆款共用了一个键`);
        for (const p of data.projects) {
          const front = fronts.find((f) => f.id === keyByCode.get(p.project_id));
          if (keyByCode.has(p.project_id)) assert.deepEqual([front?.notes, front?.dBk], [p.notes, p.baokuan], `${name}: 爆款对不上战线`);
        }
        if (keyByCode.has(ghost.project_id)) assert.ok(!ids.includes(keyByCode.get(ghost.project_id)), "没登记的项目不该对上别的战线");
      }
    }
  } finally {
    console.error = origError;
  }
});

test("战线或分档那份单独读不到: 首页和 /board 的总量写「—」「同步中」, 不掉成只剩真实那部分, 网页源码里也没有; /console 照旧是真实口径", async () => {
  const { cnNum, comma } = loadTs("config/showcase.ts");
  const dash = loadTs("lib/dashboard-data.ts");
  const pub = loadTs("lib/public-board-adjustments.ts");
  const views = makeFixtureViews();
  const { impressions, notes, baokuan_real: baokuan } = views.v_dash_overview;
  const dds = (html) => [...html.matchAll(/<dd>(.*?)<\/dd>/g)].map((m) => m[1]);
  // 真实那部分的数, 页面上怎么写、属性里怎么带都算
  const real = [cnNum(impressions), comma(notes), impressions, notes, baokuan, views.v_dash_overview.essence_done, `${Math.round((baokuan / notes) * 1000) / 10}%`].map(String);
  const logged = [];
  const origError = console.error;
  console.error = (...args) => { logged.push(args); };
  try {
    const whole = {};   // 总览读不到 = 整页没读到时的样子, 拿它当样板
    for (const file of ["app/page.tsx", "app/board/page.tsx"]) whole[file] = (await renderPublic(file, views, ["v_dash_overview"])).html;
    logged.length = 0;
    const noImp = views.v_dash_projects.map((p) => ({ ...p, impressions: 0 }));
    const cases = [
      ["报错", views, ["v_dash_projects"]],
      ["不报错但一行都没有", { ...views, v_dash_projects: [] }, []],
      ["有行, 但没有一条能当参照", { ...views, v_dash_projects: noImp }, []],
      ["分档那份报错", views, ["v_dash_project_tier"]],
      ["分档那份一行都没有", { ...views, v_dash_project_tier: [] }, []],
    ];
    for (const [name, v, errorViews] of cases) {
      const home = await renderPublic("app/page.tsx", v, errorViews);
      const board = await renderPublic("app/board/page.tsx", v, errorViews);
      assert.deepEqual(dds(home.html), ["—", "—", "—", "—"], `${name}: 首页四个数`);
      assert.match(home.text, /公开战绩快照同步中/, name);
      assert.match(board.text, /公开展示口径 — 公开战绩快照同步中/, name);
      assert.equal(home.html, whole["app/page.tsx"], `${name}: 首页和整页没读到时不一样`);
      assert.equal(board.html, whole["app/board/page.tsx"], `${name}: /board 和整页没读到时不一样`);
      // 传给客户端组件的属性会进网页源码: 那里也不许有。单篇的爆款榜本来就公开, 不算
      const { hits: _hits, ...scope } = propsWith(board.tree, "fronts");
      assert.deepEqual([scope.fronts, scope.totalImp, scope.oBaokuan, scope.oNotes, scope.oOk], [[], 0, 0, 0, false], name);
      const seen = [...collectProps(home.tree), ...collectProps({ ...scope })];
      for (const n of real) assert.ok(!seen.includes(n), `${name}: 源码里带着真实那部分 ${n}`);
      // 叠过才对外的几份一起不给, 以后页面多用一块也不会漏出真实的
      const { o, hits, ...rest } = pub.applyPublicBoardAdjustments(await dash.getBoardDashboardData(createFakeSb(v, null, errorViews)));
      assert.deepEqual([rest, o.impressions, hits.length], [{ projects: [], projectTier: [], monthly: [], activity: [], pulse: null }, 0, 1], name);
    }
    assert.deepEqual(logged, ["v_dash_projects", "v_dash_project_tier"].flatMap((v) => Array(3).fill(["[dash] view failed", v, "42501"])), "哪一份没读到, 日志里要有");

    const inner = await dash.getConsoleDashboardData(createFakeSb(views, null, ["v_dash_projects"]));
    assert.deepEqual([inner.o.ok, inner.o.impressions, inner.o.notes, inner.o.baokuanReal], [true, impressions, notes, baokuan]);
  } finally {
    console.error = origError;
  }
  // 真的一篇爆款都没有时, 分档本来就是空的: 不算没读到
  const none = { ...views, v_dash_overview: { ...views.v_dash_overview, baokuan_real: 0 }, v_dash_project_tier: [] };
  assert.ok(!(await renderPublic("app/page.tsx", none)).text.includes("同步中"), "没有爆款不等于没读到");
  // 都读到时照常出数 (上面不是空转)
  const ok = await renderPublic("app/page.tsx", views);
  assert.equal(dds(ok.html).length, 4);
  assert.ok(!dds(ok.html).includes("—") && !ok.text.includes("同步中"), ok.text);
});

test("/board 收尾按钮: 填了联系方式就写「预约策略咨询」并指过去; 没填或填错写「返回首页」指回首页", async () => {
  const { contactLink } = loadTs("lib/contact.ts");
  const logged = [];
  const origError = console.error;
  const prev = process.env.PUBLIC_CONTACT_URL;
  console.error = (...args) => { logged.push(args.join(" ")); };
  try {
    for (const v of [undefined, "", "   "]) assert.equal(contactLink(v ?? ""), null);
    assert.deepEqual(logged, []);
    const bad = ["wechat-abc", "http://form.example.invalid/x", "javascript:alert(1)", "data:text/html,x", "/login", "mailto:", "https://u:p@form.example.invalid/"];
    for (const v of bad) assert.equal(contactLink(v), null, v);
    assert.equal(logged.length, bad.length);
    assert.ok(!logged.join().includes("example.invalid"), "日志不带填的值");

    const button = async (value) => {
      if (value === undefined) delete process.env.PUBLIC_CONTACT_URL; else process.env.PUBLIC_CONTACT_URL = value;
      const { html } = await renderPublic("app/board/page.tsx", makeFixtureViews());
      const all = [...html.matchAll(/<a ([^>]*)>(预约策略咨询|返回首页) →<\/a>/g)];
      assert.equal(all.length, 1);
      return [all[0][2], all[0][1].match(/href="([^"]*)"/)[1], /target="_blank"/.test(all[0][1]) && /rel="noopener noreferrer"/.test(all[0][1])];
    };
    assert.deepEqual(await button(undefined), ["返回首页", "/", false]);
    assert.deepEqual(await button("随便写的"), ["返回首页", "/", false]);
    assert.deepEqual(await button(" https://form.example.invalid/ask "), ["预约策略咨询", "https://form.example.invalid/ask", true]);
    assert.deepEqual(await button("mailto:hi@example.invalid"), ["预约策略咨询", "mailto:hi@example.invalid", false]);
    assert.deepEqual(await button("tel:+8600000000"), ["预约策略咨询", "tel:+8600000000", false]);
  } finally {
    console.error = origError;
    if (prev === undefined) delete process.env.PUBLIC_CONTACT_URL; else process.env.PUBLIC_CONTACT_URL = prev;
  }
});

// 口令限次的两个路由共用一份模块缓存 (同一个函数实例); 时钟和口令都是假的
async function withThrottleRoutes(fn) {
  const names = ["DASHBOARD_PASSWORD", "WORKBENCH_PASSWORD", "AUTH_SECRET"];
  const prev = names.map((k) => process.env[k]);
  const realNow = Date.now;
  const clock = { t: 1_800_000_000_000 };
  Date.now = () => clock.t;
  process.env.DASHBOARD_PASSWORD = "team-synthetic";
  process.env.WORKBENCH_PASSWORD = "owner-synthetic";
  delete process.env.AUTH_SECRET;
  try {
    const cache = new Map();
    const session = await loadTs("lib/auth.ts", {}, cache).createSessionToken();
    const team = { in: true };   // 有没有团队会话
    const mocks = { "next/headers": { cookies: async () => ({ get: () => (team.in ? { value: session } : undefined) }) } };
    const login = loadTs("app/api/auth/login/route.ts", mocks, cache);
    const unlock = loadTs("app/console/workbench/unlock/route.ts", mocks, cache);
    const send = (route, path) => async (password, ip, extra = {}) => {
      const res = await route.POST(new Request(`https://dash.example.invalid${path}`, {
        method: "POST",
        body: new URLSearchParams({ password, next: "/console/workbench" }),
        headers: { ...(ip ? { "x-vercel-forwarded-for": ip } : {}), ...extra },
      }));
      return { status: res.status, to: res.headers.get("location") ?? "", cookie: res.headers.get("set-cookie"), retry: res.headers.get("retry-after") };
    };
    await fn({ clock, login: send(login, "/api/auth/login"), unlock: send(unlock, "/console/workbench/unlock"), team });
  } finally {
    Date.now = realNow;
    names.forEach((k, i) => { if (prev[i] === undefined) delete process.env[k]; else process.env[k] = prev[i]; });
  }
}

test("团队登录限次: 5 分钟内错 10 次就先等, 对的口令也不放; 换伪造头绕不过; 挡着时再试不加时; 一起发来的一批也只放 10 个", async () => {
  await withThrottleRoutes(async ({ clock, login }) => {
    const forged = (i) => ({ "x-forwarded-for": `198.51.100.${i}`, "x-real-ip": `198.51.100.${i}`, forwarded: `for=198.51.100.${i}` });
    for (let i = 0; i < 10; i++) assert.match((await login("bad", "203.0.113.1", forged(i))).to, /error=1&/, `第 ${i + 1} 次`);
    const blocked = await login("team-synthetic", "203.0.113.1", forged(99));
    assert.equal(blocked.status, 303);
    assert.match(blocked.to, /\/login\?error=wait&next=%2Fconsole%2Fworkbench$/);
    assert.equal(blocked.cookie, null);
    assert.equal(blocked.retry, "300");
    // 别的来源不受影响
    assert.match((await login("team-synthetic", "203.0.113.2")).cookie ?? "", /^tv_session=/);
    // 挡着的时候一直试, 不会越等越久: 第一次错满 5 分钟就放开
    clock.t += 200_000;
    for (let i = 0; i < 30; i++) assert.match((await login("bad", "203.0.113.1")).to, /error=wait/);
    clock.t += 100_000;
    assert.match((await login("team-synthetic", "203.0.113.1")).cookie ?? "", /^tv_session=/);

    // 没有 x-vercel-forwarded-for 时看 x-real-ip; 两个都没有的算一个来源, 不看 x-forwarded-for
    for (let i = 0; i < 10; i++) await login("bad", null, { "x-real-ip": "203.0.113.9", "x-forwarded-for": `198.51.100.${i}` });
    assert.match((await login("team-synthetic", null, { "x-real-ip": "203.0.113.9" })).to, /error=wait/);
    for (let i = 0; i < 10; i++) await login("bad", null, { "x-forwarded-for": `198.51.100.${i}` });
    assert.match((await login("team-synthetic", null, { "x-forwarded-for": "198.51.100.200" })).to, /error=wait/);

    const burst = await Promise.all(Array.from({ length: 30 }, () => login("bad", "203.0.113.5")));
    assert.equal(burst.filter((r) => /error=1&/.test(r.to)).length, 10);
    assert.equal(burst.filter((r) => /error=wait/.test(r.to)).length, 20);
  });
});

test("同一个出口 IP 的几个人共用一份次数: 有人登进去就清零; 有人错满 10 次, 他停手后同事最多等 5 分钟", async () => {
  await withThrottleRoutes(async ({ clock, login }) => {
    const office = "203.0.113.20";
    for (let round = 0; round < 3; round++) {
      for (let i = 0; i < 9; i++) await login("bad", office);
      assert.match((await login("team-synthetic", office)).cookie ?? "", /^tv_session=/, `第 ${round + 1} 轮: 前面几轮的错攒下来了`);
    }
    for (let i = 0; i < 10; i++) { await login("bad", office); clock.t += 20_000; }   // 200 秒里错满 10 次
    const wait = await login("team-synthetic", office);
    assert.match(wait.to, /error=wait/);
    assert.equal(wait.retry, "100");   // 从第一次错算起 5 分钟
    clock.t += 100_000;
    assert.match((await login("team-synthetic", office)).cookie ?? "", /^tv_session=/);
  });
});

test("工作台解锁限次: 错 10 次回 ?wb=wait, 对的口令也不放; 和团队登录各数各的; 没有团队会话的不算次数", async () => {
  await withThrottleRoutes(async ({ clock, login, unlock, team }) => {
    const ip = "203.0.113.30";
    for (let i = 0; i < 10; i++) assert.match((await unlock("bad", ip)).to, /\?wb=bad$/, `第 ${i + 1} 次`);
    const blocked = await unlock("owner-synthetic", ip);
    assert.equal(blocked.status, 303);
    assert.match(blocked.to, /\/console\/workbench\?wb=wait$/);
    assert.equal(blocked.cookie, null);
    assert.equal(blocked.retry, "300");
    // 团队登录照常, 而且登录成功不会替工作台清零 (知道团队口令的人不能靠它接着猜 owner 口令)
    assert.match((await login("team-synthetic", ip)).cookie ?? "", /^tv_session=/);
    assert.match((await unlock("owner-synthetic", ip)).to, /\?wb=wait$/);
    clock.t += 300_000;
    assert.match((await unlock("owner-synthetic", ip)).cookie ?? "", /^tv_wb=/);
    for (let i = 0; i < 9; i++) await unlock("bad", ip);
    assert.match((await unlock("owner-synthetic", ip)).cookie ?? "", /^tv_wb=/);

    // 没有团队会话 → 跳登录; 没配 owner 口令 → 404。都不算次数
    team.in = false;
    for (let i = 0; i < 12; i++) assert.match((await unlock("bad", ip)).to, /\/login\?next=/);
    team.in = true;
    delete process.env.WORKBENCH_PASSWORD;
    for (let i = 0; i < 12; i++) assert.equal((await unlock("bad", ip)).status, 404);
    process.env.WORKBENCH_PASSWORD = "owner-synthetic";
    assert.match((await unlock("owner-synthetic", ip)).cookie ?? "", /^tv_wb=/);
  });
});

test("L-21 两份 SQL 的名单和代码实际读的视图逐个一样; 收权那份不碰公开页要的 7 个, 也不自带放权", () => {
  const dash = loadTs("lib/dashboard-data.ts");
  const read = (f) => fs.readFileSync(path.join(DASH_ROOT, "../schemas", f), "utf8").replace(/--.*$/gm, "");
  const list = (sql, name) => {
    const m = sql.match(new RegExp(`${name} text\\[\\] := array\\[([^\\]]*)\\]`));
    assert.ok(m, `SQL 里找不到 ${name}`);
    return [...m[1].matchAll(/'([^']+)'/g)].map((x) => x[1]).sort();
  };
  const role = read("security_console_readonly_role.sql");
  const revoke = read("security_revoke_anon_read_internal_dash_views.sql");
  const publicViews = [...new Set([...dash.HOME_QUERY_VIEWS, ...dash.BOARD_QUERY_VIEWS])].sort();
  assert.equal(publicViews.length, 7);
  assert.deepEqual(list(role, "console_views"), [...dash.CONSOLE_QUERY_VIEWS].sort());
  assert.deepEqual(list(revoke, "console_views"), [...dash.CONSOLE_QUERY_VIEWS].sort());
  assert.deepEqual(list(revoke, "public_views"), publicViews);
  // 收掉的 = 全部 18 个减去公开页的 7 个: /console 独用的 10 个 + 没有页面读的 v_dash_levers
  const taken = dash.ALL_DASHBOARD_VIEWS.filter((v) => !publicViews.includes(v));
  assert.equal(taken.length, 11);
  assert.equal(taken.filter((v) => dash.CONSOLE_QUERY_VIEWS.includes(v)).length, 10);
  assert.ok(!/\bgrant\b/i.test(revoke), "收权那份的正文里不该有 grant");
  for (const sql of [role, revoke]) assert.ok(!/service_role|password/i.test(sql), "正文不碰 service_role、不带密码");
});

test("/console 配了 CONSOLE_DATABASE_URL 就用只读角色: 取回的数和原来逐字段一样; 连不上不退回公开钥匙; 日志不带连接串; 没配照旧", async () => {
  const names = ["SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_ROLE_KEY", "CONSOLE_DATABASE_URL"];
  const prev = names.map((k) => process.env[k]);
  const views = makeFixtureViews();
  const rowsOf = (v) => (Array.isArray(views[v]) ? views[v] : [views[v]]);
  const logged = [];
  const origError = console.error;
  console.error = (...args) => { logged.push(args.map(String).join(" ")); };
  // 假的 postgres.js: 记下发了哪些句子; mode 决定连得上、连不上、某个视图没权限、连接串读不了
  const load = (mode) => {
    const seen = { sql: [], opts: null, anon: 0 };
    const postgres = (url, opts) => {
      if (mode === "bad_url") throw Object.assign(new TypeError("Invalid URL"), { input: url });
      seen.opts = opts;
      return {
        unsafe: async (q) => {
          seen.sql.push(q);
          if (mode === "down") throw Object.assign(new Error("password authentication failed for secret-user"), { code: "28P01" });
          if (q === "select 1") return [{}];
          const view = q.match(/ from public\.(v_dash_\w+) dash_row$/)[1];
          if (mode === "denied" && view === "v_dash_lever_perf") throw Object.assign(new Error("denied"), { code: "42501" });
          return [{ data: structuredClone(rowsOf(view)) }];
        },
      };
    };
    const dash = loadTs("lib/dashboard-data.ts", {
      postgres: { __esModule: true, default: postgres },
      "@supabase/supabase-js": { createClient: () => { seen.anon++; return createFakeSb(views); } },
    });
    return { dash, seen };
  };
  try {
    process.env.SUPABASE_URL = "https://example.invalid";
    process.env.SUPABASE_ANON_KEY = "anon-token-synthetic";
    delete process.env.SUPABASE_SERVICE_ROLE_KEY;

    delete process.env.CONSOLE_DATABASE_URL;
    const old = load("ok");
    const want = await old.dash.getConsoleDashboardData();
    assert.deepEqual([want.o.ok, old.seen.anon, old.seen.sql.length], [true, 1, 0], "没配时要照旧用公开钥匙");

    process.env.CONSOLE_DATABASE_URL = "postgres://tv_console_ro.x:synthetic-pw@db.example.invalid:6543/postgres";
    const now = load("ok");
    assert.deepEqual(await now.dash.getConsoleDashboardData(), want);
    assert.equal(now.seen.anon, 0);
    assert.equal(now.seen.sql[0], "select 1");
    assert.deepEqual(now.seen.sql.slice(1).map((q) => q.match(/public\.(\w+)/)[1]), [...now.dash.CONSOLE_QUERY_VIEWS]);
    assert.deepEqual([now.seen.opts.prepare, now.seen.opts.max_pipeline, now.seen.opts.ssl], [false, 0, "require"]);
    // 公开页不碰这个身份
    await now.dash.getHomeDashboardData();
    await now.dash.getBoardDashboardData();
    assert.deepEqual([now.seen.anon, now.seen.sql.length], [2, 14]);
    assert.deepEqual(logged, []);

    const denied = await load("denied").dash.getConsoleDashboardData();   // 一个视图没权限: 只空那一块
    assert.deepEqual([denied.o.ok, denied.leverPerf, denied.audience], [true, [], want.audience]);
    assert.deepEqual(logged.splice(0), ["[dash] view failed v_dash_lever_perf 42501"]);

    for (const [mode, code, asked] of [["down", "28P01", 1], ["bad_url", "bad_url", 0]]) {
      const broken = load(mode);
      assert.equal((await broken.dash.getConsoleDashboardData()).o.ok, false, mode);
      assert.deepEqual([broken.seen.anon, broken.seen.sql.length], [0, asked], `${mode}: 退回公开钥匙了, 或者连不上还挨个去试`);
      assert.deepEqual(logged.splice(0), [`[dash] view failed v_dash_overview ${code}`]);
    }
  } finally {
    console.error = origError;
    names.forEach((k, i) => { if (prev[i] === undefined) delete process.env[k]; else process.env[k] = prev[i]; });
  }
});

test("限次的内存有上限: 最多记 MAX_KEYS 个来源, 满了丢最久没动的", () => {
  const { MAX_FAILURES, MAX_KEYS, takeAttempt } = loadTs("lib/rate-limit.ts");
  const t = 1_800_000_000_000;
  const fill = (key) => { for (let i = 0; i < MAX_FAILURES; i++) assert.equal(takeAttempt(key, t), 0); };
  fill("a");
  fill("b");
  for (let i = 0; i < MAX_KEYS - 2; i++) takeAttempt(`x${i}`, t);
  assert.equal(takeAttempt("a", t), 300);   // 正好满, 一个没丢
  assert.equal(takeAttempt("b", t), 300);
  takeAttempt("one-more", t);
  assert.equal(takeAttempt("b", t), 300);   // 只丢了最早的 a, 没有整个清空
  assert.equal(takeAttempt("a", t), 0);
});

test("连错太多次的提示: 登录页和工作台口令框各有单独一句, 不再说成「口令不正确」", async () => {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  await withThrottleRoutes(async () => {
    const text = (el) => renderToStaticMarkup(el).replace(/<style[\s\S]*?<\/style>/g, " ").replace(/<[^>]+>/g, " ");
    const loginPage = loadTs("app/login/page.tsx");
    const loginText = async (error) => text(await loginPage.default({ searchParams: Promise.resolve({ error }) }));
    assert.match(await loginText("wait"), /连错太多次,5 分钟后再试/);
    assert.ok(!(await loginText("wait")).includes("口令不正确"));
    assert.match(await loginText("1"), /口令不正确/);
    assert.ok(!/连错太多次|口令不正确/.test(await loginText(undefined)));

    const session = await loadTs("lib/auth.ts").createSessionToken();
    const wbPage = loadTs("app/console/workbench/page.tsx", {
      "server-only": {},
      "./_components/ui": loadTs("app/console/workbench/_components/ui.tsx"),
      "next/link": { __esModule: true, default: ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children) },
      "next/headers": { cookies: async () => ({ get: (k) => (k === "tv_session" ? { value: session } : undefined) }) },
    });
    const wbText = async (wb) => text(await wbPage.default({ searchParams: Promise.resolve({ wb }) }));
    assert.match(await wbText("wait"), /连错太多次，5 分钟后再试/);
    assert.ok(!(await wbText("wait")).includes("口令不对"));
    assert.match(await wbText("bad"), /口令不对/);
    assert.ok(!/连错太多次|口令不对/.test(await wbText(undefined)));
  });
});

// 盖掉 <style> 和标签, 剩看得见的字
const plain = (html) => html.replace(/<style[\s\S]*?<\/style>/g, " ").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

test("/console: 停了的心跳放大排最前; 口径全在一个抽屉里、一条不少; 整页没读到就一句话, 不摆 0", async () => {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const dash = loadTs("lib/dashboard-data.ts");
  const render = async (views, failView, errorViews) => {
    const page = loadTs("app/console/page.tsx", {
      "next/link": { __esModule: true, default: ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children) },
      "next/headers": { cookies: async () => ({ get: () => ({ value: "x" }) }) },
      "next/navigation": { redirect: () => { throw new Error("redirect"); } },
      "@/lib/auth": { SESSION_COOKIE: "s", verifySessionToken: async () => true },
      "@/lib/workbench-auth": { WB_COOKIE: "w", isWorkbenchConfigured: () => false, verifyWorkbenchToken: async () => false },
      "@/lib/dashboard-data": { ...dash, getConsoleDashboardData: () => dash.getConsoleDashboardData(createFakeSb(views, failView, errorViews)) },
    });
    return renderToStaticMarkup(await page.default());
  };
  const views = makeFixtureViews();
  const [pulse] = views.v_dash_system_pulse;
  const v7 = { ...pulse, desk_sync_last: "2026-12-05T02:43:27", desk_state: "offline", desk_lineage_n: 55, sync_run_last: pulse.last_ingest, sync_run_state: "online", snaps_state: "online" };
  const bad = await render({ ...views, v_dash_system_pulse: [v7] });
  const big = [...(bad.match(/<ul class="lm-bad">([\s\S]*?)<\/ul>/)?.[1] ?? "").matchAll(/<b>(.*?)<\/b>/g)].map((m) => m[1]);
  assert.deepEqual(big, ["写作台"]);
  assert.ok(bad.indexOf("lm-bad\"") < bad.indexOf("累计内容曝光"), "有事的要在总量前面");
  // 三个心跳都在: 先看总量, 端口那条在后面; 「态势」这个锚点跟着排在前面的那块走, 只有一个
  const good = await render({ ...views, v_dash_system_pulse: [{ ...v7, desk_state: "online" }] });
  assert.ok(!good.includes('class="lm-bad"') && good.indexOf("累计内容曝光") < good.indexOf("端口在线"), "没事的时候总量在前面");
  for (const html of [bad, good]) assert.equal((html.match(/id="态势"/g) ?? []).length, 1);

  // 只有一份没读到: 那一块还在、说没读到, 不是整块不见, 也不写成 0
  const partOf = async (view) => plain(await render(views, null, [view])).split("口径 读库身份")[0];
  assert.match(await partOf("v_dash_intent_perf"), /意图 没读到,或样本不够/);
  assert.match(await partOf("v_dash_tier_funnel"), /爆款分档 没读到,或样本不够/);
  assert.match(await partOf("v_dash_reach_concentration"), /触达集中在谁身上 没读到,或样本不够/);
  const noPulse = await partOf("v_dash_system_pulse");
  assert.match(noPulse, /端口在不在线没读到/);
  assert.ok(!/端口在线|已回流 0|0 快照/.test(noPulse), noPulse);
  const noFronts = await partOf("v_dash_projects");
  assert.match(noFronts, /没读到哪些是人工确认/);
  assert.ok(!/ 0 \+\d/.test(noFronts), "人工确认没读到, 写成了 0");

  // 口径只有一个入口; 原来散在各块小标题里的几条都还在
  assert.equal((bad.match(/popover="auto"/g) ?? []).length, 1);
  assert.equal((bad.match(/>口径<\/button>/g) ?? []).length, 1);
  const drawer = plain(bad.slice(bad.indexOf('id="caliber"')));
  for (const has of ["含我方铺评", "W-64", "已剔伪爆贴", "不进飞轮", "满 5 篇", "满 10 篇", "没分稿件角色", "36 小时"]) assert.ok(drawer.includes(has), `口径抽屉里少了「${has}」`);
  assert.match(plain(bad), /读库身份 · (公开钥匙|只读角色)/);

  const down = plain(await render(views, "v_dash_overview"));
  assert.match(down, /没读到库,数都不显示。/);
  for (const no of ["累计内容曝光", "端口在线", "0%"]) assert.ok(!down.split("口径 读库身份")[0].includes(no), `没读到时还写着「${no}」`);
});

test("工作台: 有事的项目展开、没事的收成一行; 名字只在字和链接里; 口径一条不少; 没取到写失败不写 0", async () => {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Shanghai" }).format(new Date());
  const ago = (n) => new Date(Date.parse(today) - n * 86400000).toISOString().slice(0, 10);
  const ok = (rows) => ({ ok: true, rows });
  const st = (project_id, last, extra = {}) => ({
    day: today, taken_at: new Date().toISOString(), rule_version: "wb-v1", n_days: 3, first_day: ago(3), seq: 1, project_id, platform: "xiaohongshu",
    posts_30d: 12, last_post_day: last, data_as_of: new Date().toISOString(), median_impressions: 6200,
    b1: { status: "有", tier1: 1 }, b2: { status: "有" }, b3a: { status: "近 5 天没有帖进清单", listed: 0 }, b3b: { status: "有" }, b4: { status: "有" }, b5: { status: "有" },
    b6: { status: "有", patrolled: 9, hot: null, super_hot: 0, hot_rows: 0, pin_lost: 0, link_dead: 0, risk: 0, listed: 0 }, ...extra,
  });
  const watch = (project_id, note_code, now, over) => ({ project_id, note_code, account_code: "acct0001", publish_day: ago(1), hours_24h: 16, comments_24h: 8, n_prior: 90, p90_prior: 4, mid_rank: 0.97, status: "进清单", comments_now: now, over_line_now: over, seeded_known: 2 });
  const LINK = "https://www.xiaohongshu.com/explore/0123456789abcdef01234567";
  const base = {
    configured: true,
    status: ok([
      st("DEMO_A", ago(0), { b3a: { status: "有", listed: 2 }, b6: { status: "有", patrolled: 9, hot: 2, super_hot: 0, hot_rows: 2, hot_pin_ok: 1, hot_pin_none: null, hot_pin_lost: 1, pin_lost: 1, link_dead: 0, risk: 0, listed: 1 } }),
      st("DEMO_B", ago(1)), st("DEMO_C", ago(20)),
    ]),
    accounts: ok([]), contentCounts: ok([{ project_id: "DEMO_A", seq: 1, hint: "正文不提品牌", side: "加分", scope: "过评论线和曝光", w64: "W-64 的一句原话", n_flag: 30, n_noflag: 20, n_unlabeled: 4, graded_flag: 21, hits_flag: 3, graded_noflag: 15, hits_noflag: 1, expo_known_flag: 9, expo_hi_flag: 5, expo_known_noflag: 8, expo_hi_noflag: 2 }]),
    contentNotes: ok([]), watch24: ok([watch("DEMO_A", "note0001", 60, true), watch("DEMO_A", "note0002", null, null)]), watch72: ok([]), exposure: ok([]), boost: ok([]), shadow: ok([]),
    postStatus: ok([{ project_id: "DEMO_A", note_code: "note0003", seq: 1, grp: "置顶掉了", states: ["置顶掉了", "爆贴"], publish_day: ago(12) }]),
    labels: ok([
      { kind: "n", project_id: "DEMO_A", code: "note0001", label: "一条示例标题", link: LINK },
      { kind: "n", project_id: "DEMO_A", code: "note0002", label: "另一条示例", link: "https://evil.example/x" },
      { kind: "a", project_id: "DEMO_A", code: "acct0001", label: "示例账号", link: null },
    ]),
  };
  const render = async (patch) => {
    const page = loadTs("app/console/workbench/page.tsx", {
      "server-only": {},
      "./_components/ui": loadTs("app/console/workbench/_components/ui.tsx"),
      "next/link": { __esModule: true, default: ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children) },
      "next/headers": { cookies: async () => ({ get: () => ({ value: "x" }) }) },
      "@/lib/auth": { SESSION_COOKIE: "s", verifySessionToken: async () => true },
      "@/lib/workbench-auth": { WB_COOKIE: "w", isWorkbenchConfigured: () => true, verifyWorkbenchToken: async () => true },
      "@/lib/workbench-data": { isNotBuilt: (c) => c === "42P01", getWorkbenchData: async () => ({ ...base, ...patch }) },
    });
    return renderToStaticMarkup(await page.default({ searchParams: Promise.resolve({}) }));
  };
  const html = await render({});
  // 有进清单的帖 / 帖子状态列得出行的展开成一段, 另外两个各一行、写着为什么
  assert.deepEqual([...html.matchAll(/id="p-(DEMO_\w)"/g)].map((m) => m[1]), ["DEMO_A"]);
  const quiet = plain(html.slice(html.indexOf("wb-quiet\"")));
  assert.match(quiet, /DEMO_B .*近 5 天没有帖进清单/);
  assert.match(quiet, /DEMO_C .*20 天没发帖/);
  // 标题就是原帖的链接; 不在白名单里的链接只写字; 名字不进 title= / data-*
  assert.match(html, new RegExp(`<a class="ext" href="${LINK}" target="_blank" rel="noreferrer noopener nofollow">一条示例标题</a>`));
  assert.ok(!html.includes("evil.example"));
  assert.ok(html.includes("另一条示例"));
  for (const m of html.matchAll(/\s(?:title|aria-label|data-[a-z-]+)="([^"]*)"/g)) assert.ok(!/示例/.test(m[1]), m[0]);
  // 过没过线不只靠颜色; 现在的评论数不知道就写「—」、不画条
  assert.match(plain(html), / 60 过了 45 条/);
  assert.match(plain(html), / — 过没过 45 条不知道/);
  // 不知道的写「待核实」, 是 0 的那几栏不画
  assert.match(plain(html), /1 置顶掉了/);
  assert.match(plain(html), /待核实 爆了没上置顶/);
  assert.ok(!/0 (失效|风控中)/.test(plain(html)));
  // 口径只有一个入口, 每块原来那句都在
  assert.equal((html.match(/popover="auto"/g) ?? []).length, 1);
  const drawer = plain(html.slice(html.indexOf('id="wb-caliber"')));
  for (const has of [
    "「爆」实际上是一条评论数线", "我们自己铺的评论", "不是加热建议", "不说明真实读者在涨", "20–26%", "不保证这个号发什么都会爆", "19.3% 对 8.5%", "同一个编号不一定是同一个人",
    "提示，不是门槛", "不说明会不会爆", "W-64 的一句原话", "正文是空的", "0.81", "现在没有检验过的流量异常规则", "0.63 倍", "不给效果结论", "不补 0", "口径和监控面板一样", "待确认", "晚记", "数不够，不下结论", "不写库、不调模型",
  ]) assert.ok(drawer.includes(has), `口径抽屉里少了「${has}」`);

  // 清单没取到: 写失败, 项目照样展开 (不敢说没事), 五块那排写「失败」
  const failed = plain(await render({ watch24: { ok: false, code: "57014" }, accounts: { ok: false, code: "57014" } }));
  assert.match(failed, /今天看 取数失败：取数超时/);
  assert.match(failed, /失败 一档号/);
  // 快照不是今天的: 醒目的一句
  const rows = base.status.rows.map((r) => ({ ...r, day: ago(3) }));
  assert.match(plain(await render({ status: ok(rows) })), /快照是 3 天前的/);
});

test("深色的每一层改了 --primary 就要跟着重写 --focus: 不然键盘焦点框是墨色, 在深底上看不见", () => {
  const css = fs.readFileSync(path.join(DASH_ROOT, "app/globals.css"), "utf8");
  const layers = css.match(/--primary: [^\n]*/g) ?? [];
  assert.equal(layers.length, 3, "浅色、深色、跟系统走的深色");
  for (const line of layers.slice(1)) assert.match(line, /--focus: var\(--primary\);/);
});

test("策略 × 受众矩阵: 选中记名字不记第几行第几列, 「重读」后重排、变少都不串格、不报错", () => {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  // 重读是软导航, 组件的 state 留着: 这里直接给它「上次选的那一对」, 再换一份数据渲染
  const render = (picked, props) => {
    const { default: Matrix } = loadTs("components/ConsoleMatrix.tsx", { react: { ...React, useState: () => [picked, () => {}] } });
    return renderToStaticMarkup(React.createElement(Matrix, { leverRate: {}, audienceRate: {}, ...props }));
  };
  const who = (html) => html.match(/<p class="mx-who">(.*?)<\/p>/)[1];
  const on = (html) => html.match(/aria-label="([^"]*)"[^>]*aria-selected="true"|aria-selected="true"[^>]*aria-label="([^"]*)"/)?.slice(1).find(Boolean);
  const full = { levers: ["甲", "乙", "丙"], audiences: ["学生", "妈妈"], counts: [[9, 1], [3, 4], [2, 0]] };
  assert.equal(who(render(null, full)), "甲 × 学生", "一开始停在篇数最多的那格");
  assert.equal(who(render(["丙", "学生"], full)), "丙 × 学生");
  // 行列换了次序: 还是同一对, 面板和格子说的是同一格
  const moved = render(["丙", "学生"], { levers: ["丙", "甲", "乙"], audiences: ["妈妈", "学生"], counts: [[0, 12], [1, 9], [4, 3]] });
  assert.equal(who(moved), "丙 × 学生");
  assert.equal(on(moved), "丙 × 学生: 12 篇");
  // 选的那一行没了: 回到篇数最多的那格
  const fewer = render(["丙", "学生"], { levers: ["甲", "乙"], audiences: ["学生", "妈妈"], counts: [[3, 1], [2, 8]] });
  assert.equal(who(fewer), "乙 × 妈妈");
});
