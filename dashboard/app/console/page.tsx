import { Fragment } from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { SESSION_COOKIE, verifySessionToken } from "@/lib/auth";
import { WB_COOKIE, isWorkbenchConfigured, verifyWorkbenchToken } from "@/lib/workbench-auth";
import { getConsoleDashboardData } from "@/lib/dashboard-data";
import { usesConsoleRole } from "@/lib/console-db";
import { cnNum, comma, consoleLabel } from "@/config/showcase";
import LiveMonitor from "@/components/LiveMonitor";
import type { PortState } from "@/lib/dashboard-data";
import { ageHours, bjShort } from "@/lib/time";
import HoverTip from "@/components/HoverTip";
import ConsoleMatrix from "@/components/ConsoleMatrix";
import ConsoleNav from "@/components/ConsoleNav";

/**
 * /console = 内部座舱(登录后), 含策略机理。数据全来自真库聚合视图。固定深色。
 * 这一屏最大的是「策略 × 受众」那张矩阵和旁边青色面板里的篇数, 因为做策略的人来就是为了看哪种说法对谁写了多少、哪一格还是空的。
 * 总量收成一条细的; 只有心跳停了的端口能排到它前面。
 */
export const metadata: Metadata = { robots: { index: false, follow: false }, title: "内部座舱 · BYWOOD" };
export const dynamic = "force-dynamic";

// 端口的状态色, 和 components/LiveMonitor.tsx 里的逐字一样 (那边拿它判断圆点实心还是空心)。名字还是老的, 因为 scripts/check_console_pulse.py 逐字核下面用到它们的几行:
// LIME 在线 (现在是深青) · OLIVE 陈旧 (橘) · CORAL 掉线 (红) · MUTE 不判 (灰); LAV 只在旧灯里用, 和在线同色。
const LIME = "#1F9D96", OLIVE = "#C2470F", CORAL = "#D92B3C", MUTE = "#8A8F98", LAV = LIME;
const VAL: Record<string, string> = { negative: "负向", positive: "正向", neutral: "中性", mixed: "复合" };
const INT: Record<string, string> = { high: "强", medium: "中", mid: "中", low: "弱" };

const css = `
.cw{max-width:1392px;margin:0 auto;padding:0 clamp(16px,2.8vw,40px) 64px}
.cw>section{margin-top:clamp(40px,4.4vw,64px)}
.cw>section.tight{margin-top:24px}
.cw h2{font-size:20px;font-weight:700;line-height:1.4;color:var(--t1)}
.cw h3{font-size:16px;font-weight:700;color:var(--t1)}
.canchor{scroll-margin-top:80px}
.cbar{position:sticky;top:0;z-index:40;background:var(--bg);border-bottom:1px solid var(--border)}
.cbar>div{max-width:1392px;margin:0 auto;padding:6px clamp(16px,2.8vw,40px);display:flex;align-items:center;justify-content:space-between;gap:0 16px;flex-wrap:wrap}
.cbar .g{display:flex;align-items:center;gap:4px 24px;flex-wrap:wrap}
.cbar .g:last-child{gap:0;margin-right:-12px}
.cbar .logo{gap:10px;color:var(--t1);font-size:14px;font-weight:600;text-decoration:none;white-space:nowrap}
.cbar .navk{color:var(--t2);font-variant-numeric:tabular-nums}
.cbar .navk:hover{color:var(--t1)}
.cbar .navk.late{color:var(--accent)}
.cn-seg{position:relative;display:flex;align-items:center}
.cn-pill{position:absolute;left:0;top:0;border-radius:var(--radius-control);background:var(--field);pointer-events:none;transition:transform 200ms var(--ease-io),opacity 150ms var(--ease-out);will-change:transform}
.cn-sec{position:relative;z-index:1;display:inline-flex;align-items:center;min-height:36px;padding:0 14px;border-radius:var(--radius-control);font-size:14px;font-weight:600;color:var(--t2);text-decoration:none;white-space:nowrap;transition:color 200ms var(--ease-out)}
.cn-sec::before{content:"";position:absolute;inset:-4px 0}
.cn-sec:hover{color:var(--t1)}
/* 选中那一格自己也是青底: 滑块没量出来 (脚本还没跑) 时就靠它; 有滑块时等它滑到了再盖上 */
.cn-sec.on{color:var(--ink);background-color:var(--field);transition:color 200ms var(--ease-out),background-color 0s 200ms}
.cv{display:flex;flex-wrap:wrap;align-items:baseline;gap:16px clamp(28px,4.4vw,64px)}
.cv>div{display:flex;flex-direction:row-reverse;align-items:baseline;gap:10px}
.cv dt{font-size:14px;color:var(--t3)}
.cv dd{margin:0;font-family:var(--f-num);font-size:26px;font-weight:700;font-stretch:108%;line-height:1.1;color:var(--t1);font-variant-numeric:tabular-nums lining-nums;white-space:nowrap}
.csay{max-width:22em;font-size:clamp(24px,2.7vw,38px);font-weight:700;line-height:1.4;color:var(--t1)}
.csay span{display:inline-block}
.mx-h{margin:0 0 16px}
.csay+.mx-h{margin-top:32px}
.mx{display:grid;grid-template-columns:minmax(0,1fr) minmax(280px,340px);gap:24px}
.mx-scroll{order:1;min-width:0;overflow-x:auto;scrollbar-width:thin}
.mx-grid{display:grid;grid-template-columns:88px repeat(var(--cols),minmax(64px,1fr));min-width:560px;font-size:14px}
.mx-grid>[role=row]{display:contents}
.mx-c{padding:0 4px 8px;text-align:center;color:var(--t3);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mx-r{position:sticky;left:0;z-index:1;display:flex;align-items:center;padding-right:8px;background:var(--bg);color:var(--t2);white-space:nowrap}
.mx-c.on,.mx-r.on{color:var(--t1);font-weight:700}
.mx-cell{display:flex;align-items:center;justify-content:center;gap:6px;height:68px;border:0;border-top:1px solid var(--border);background:none;color:var(--t2);font:600 14px/1 var(--f-num);font-variant-numeric:tabular-nums;cursor:pointer;-webkit-tap-highlight-color:transparent}
.mx-cell i{flex:none;display:grid;place-items:center;border-radius:50%;background:#2E5F5C;color:#fff;font-style:normal;transition:transform 150ms var(--ease-out),background-color 150ms var(--ease-out)}
.mx-cell .none{width:14px;height:14px;border:1.5px dashed var(--t4);background:none}
.mx-cell:hover i:not(.none){background:#3F827E}
.mx-cell:active i{transform:scale(.92)}
.mx-cell:focus-visible{outline-offset:-3px;border-radius:var(--radius-control)}
.mx-cell[aria-selected=true]{color:var(--t1);background:var(--tint)}
.mx-cell[aria-selected=true] i:not(.none){background:var(--field);color:var(--ink)}
.mx-cell[aria-selected=true] .none{border-color:var(--field)}
.mx-pick{order:2;display:flex;flex-direction:column;min-width:0;padding:28px;border-radius:var(--radius-container);background:var(--field);color:var(--ink)}
.mx-who{font-size:20px;font-weight:700;line-height:1.4;overflow-wrap:anywhere}
.mx-n{display:flex;align-items:baseline;gap:8px;margin:auto 0;padding:24px 0;font-size:24px;font-weight:700}
.mx-n b{font-family:var(--f-num);font-size:clamp(96px,10vw,148px);font-weight:800;font-stretch:112%;letter-spacing:-.05em;line-height:.8;font-variant-numeric:lining-nums}
.mx-n span{font-size:40px;line-height:1.2}
.mx-pick dl{border-top:2px solid var(--ink)}
.mx-pick dl>div{display:flex;align-items:baseline;justify-content:space-between;gap:12px;padding:12px 0;border-bottom:1px solid rgba(20,20,20,.2)}
.mx-pick dl>div:last-child{border:0;padding-bottom:0}
.mx-pick dt{min-width:0;font-size:14px;overflow-wrap:anywhere}
.mx-pick dd{margin:0;font-family:var(--f-num);font-size:24px;font-weight:700;font-variant-numeric:tabular-nums}
.clists{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:32px clamp(24px,3vw,48px);margin-top:16px}
.clists h3{padding-bottom:8px;border-bottom:1px solid var(--rule)}
.clists h3 span{margin-left:8px;font-size:14px;font-weight:400;color:var(--t3)}
.crow{display:grid;grid-template-columns:88px minmax(0,1fr) 48px;gap:12px;align-items:center;min-height:36px;font-size:14px;color:var(--t2)}
.crow>span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.crow b{text-align:right;font-family:var(--f-num);font-variant-numeric:tabular-nums;color:var(--t2)}
.crow.top>span:first-child,.crow.top b{color:var(--t1);font-weight:700}
.ctrack{height:10px}
.ctrack i{display:block;height:100%;border-radius:3px;background:var(--border-strong)}
.top .ctrack i{background:var(--field)}
.cpair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:clamp(40px,4vw,56px) clamp(32px,5vw,80px)}
.ctab{width:100%;margin-top:12px;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
.ctab th{padding:4px 0 8px;font-size:14px;font-weight:400;color:var(--t3);text-align:right}
.ctab td{height:44px;padding:4px 0;border-top:1px solid var(--border);text-align:right}
.ctab :is(th,td):first-child{text-align:left}
.ctab td:first-child{font-weight:600;color:var(--t1)}
.cval{display:grid;gap:4px;margin-top:12px;font-size:14px}
.cval>span{display:flex;align-items:center;justify-content:center;color:var(--t3)}
.cval>.l{justify-content:flex-start;color:var(--t2)}
.cval>.v{min-height:44px;border-radius:var(--radius-control);background:var(--fill);color:var(--t1);font:600 14px/1 var(--f-num);font-variant-numeric:tabular-nums}
.cval>.v.top{background:var(--field);color:var(--ink);font-weight:800}
.cf{width:100%;font-size:14px;font-variant-numeric:tabular-nums}
.cf tr{display:grid;grid-template-columns:minmax(120px,1.1fr) minmax(0,4fr) 72px 72px 84px;grid-template-areas:"n b r c e";gap:0 20px;align-items:center;min-height:56px;border-top:1px solid var(--border)}
.cf thead tr{border-top:0;min-height:44px;border-bottom:1px solid var(--rule)}
.cf tbody tr:first-child{border-top:0}
.cf th{font-size:14px;font-weight:400;color:var(--t3);text-align:right}
.cf th:first-child{font-size:20px;font-weight:700;color:var(--t1)}
.cf :is(th,td){padding:0}
.cf td{text-align:right}
.cf :is(th,td):nth-child(1){grid-area:n;text-align:left}.cf :is(th,td):nth-child(2){grid-area:b;text-align:left}.cf :is(th,td):nth-child(3){grid-area:r}.cf :is(th,td):nth-child(4){grid-area:c}.cf :is(th,td):nth-child(5){grid-area:e}
.cf td:first-child{font-weight:700;color:var(--t1);overflow-wrap:anywhere}
.cf td:first-child span{margin-left:8px;font-weight:400;color:var(--t3)}
.cfb{display:flex;align-items:center;gap:2px}
.cfb i{height:24px;border-radius:4px;flex:none;width:calc((100% - 104px)*var(--r))}
.cfb b{margin-left:10px;font-family:var(--f-num);font-size:18px;font-weight:700;color:var(--t1);white-space:nowrap}
.cfb b span{font-size:14px;font-weight:500;color:var(--t2)}
.csure{background:var(--field)}
.cguess{border:1px solid var(--field);background:repeating-linear-gradient(135deg,rgba(126,209,205,.6) 0 2px,transparent 2px 7px)}
.call{background:var(--border-strong)}
.cwarn{margin-left:16px;color:var(--accent);font-weight:600}
.ckey{display:inline-block;width:14px;height:14px;border-radius:4px;vertical-align:-2px;margin:0 6px 0 16px}
.cend{display:flex;flex-wrap:wrap;align-items:center;gap:8px 20px;margin-top:40px;font-size:14px;color:var(--t3)}
.cprint{display:none}
@media print{.cprint{display:block;position:fixed;top:0;right:0;font-size:12px;color:#000}.cbar{position:static}}
@media(max-width:1100px){.clists{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:920px){.mx{grid-template-columns:minmax(0,1fr)}.mx-scroll{order:3}.mx-pick{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px 20px;padding:20px}.mx-who{align-self:center}.mx-n{margin:0;padding:0;font-size:18px}.mx-n b{font-size:64px}.mx-n span{font-size:24px}.mx-pick dl{grid-column:1/-1;border-top-width:1px}.mx-pick dl>div{padding:8px 0}.cpair{grid-template-columns:minmax(0,1fr)}}
@media(max-width:560px){.cbar{top:-50px}.cbar .g{display:contents}.cbar .cn-seg{order:1;margin-left:-14px}.cbar .g:last-child>:not(:first-child){order:2}.cbar>div{gap:0 8px}.cbar .cn-sec{padding:0 12px}.cbar .navk{padding:0 8px}.canchor{scroll-margin-top:72px}.cv{gap:16px 24px}.cv>div{flex:1 1 40%;flex-direction:column-reverse;gap:4px}.clists{grid-template-columns:minmax(0,1fr)}.cf td:first-child span{display:block;margin:0}.cf tr{grid-template-columns:minmax(0,1fr) 52px 48px 62px;grid-template-areas:"n r c e" "b b b b";gap:8px;padding:12px 0}.cf thead tr{padding-top:0}.cf thead th:nth-child(2){grid-column:1/-1}.ckey:first-of-type{margin-left:12px}}
@media(max-width:380px){.cbar>div{gap:0 4px;padding:6px 12px}.cbar .cn-sec{padding:0 9px}.cbar .navk{padding:0 5px}}
.cw-empty{margin:12px 0 4px;color:var(--t3);font-size:14px}
.cw-warn{display:flex;align-items:center;gap:12px;padding:18px 22px;border-radius:var(--radius-container);background:var(--tint-accent);color:var(--t1);font-size:18px;font-weight:700}
.cw-warn::before{content:"";width:12px;height:12px;border-radius:50%;background:var(--accent-mark)}
.cw-fail{display:flex;flex-direction:column;align-items:flex-start;justify-content:center;gap:32px;min-height:60svh}
.cw-fail b{font-size:clamp(32px,4.8vw,64px);font-weight:700;line-height:1.3;color:var(--t1)}
`;

// 实时监测条里事件流的内部叫法(对外看板用组件自带的对外说法, 见 components/LiveMonitor.tsx)
const MONITOR_LABELS = { parse: "essence 解析", hit: "命中检测", reflow: "ssll 回流", snapshot: "指标快照", lend: "autowriter·馆员" };

// 端口状态 → 颜色和字 (颜色之外再给一个字, 不只靠颜色分; AU-S7b: 36 小时内在线、36–72 小时陈旧、更久红)
const STATE_COLOR: Record<PortState, string> = { online: LIME, stale: OLIVE, down: CORAL, none: MUTE };
const STATE_WORD: Record<PortState, string> = { online: "在线", stale: "陈旧", down: "掉线", none: "无信号" };
// 库里的时间 (UTC) → 北京时间 "MM-DD HH:mm", 和工作台一个口径 (lib/time.ts; 不从 /board 引, TV-04)
function tsFmt(s: string | null | undefined): string {
  return bjShort(s);
}

type Row = { label: string; n: number; rate: number };
/** 这一块没数。读不到和样本不够在这里分不开 (读失败只在日志里有一行), 所以两样都说 */
function QuietEmpty() {
  return <p className="cw-empty">没读到,或样本不够</p>;
}
/** 一张榜: 命中率最高的那条是青的, 别的灰。items 已经按命中率排好 */
function HitList({ title, kinds, items }: { title: string; kinds?: number; items: Row[] }) {
  const max = Math.max(...items.map((i) => i.rate), 1);
  return (
    <div>
      <h3>{title}{kinds ? <span>{kinds} 种</span> : null}</h3>
      {items.length === 0 ? <QuietEmpty /> : items.slice(0, 7).map((it) => (
        <div key={it.label} className={`crow${it.rate === max ? " top" : ""}`}>
          <span title={it.label}>{it.label}</span>
          <span className="ctrack"><i style={{ width: `${Math.max(3, (it.rate / max) * 100)}%` }} /></span>
          <b>{it.rate}%</b>
        </div>
      ))}
    </div>
  );
}
function RefreshIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M20 12a8 8 0 1 1-2.6-5.9" /><path d="M20.5 2.5v5h-5" />
    </svg>
  );
}

export default async function ConsolePage() {
  // 登录闸第二道：proxy.ts(Next 16 前叫 middleware.ts)已经拦了一次，这里在页面自己的服务端代码里再验一次会话，
  // 验不过就回登录页、后面的取数一行都不跑。这样即使中间件那一层被绕过或没生效，座舱也进不来。
  if (!(await verifySessionToken((await cookies()).get(SESSION_COOKIE)?.value))) redirect("/login?next=%2Fconsole");
  // 工作台入口只给 owner 看 (owner 闸的 cookie 有效才显示; docs/35 第 3.2 节)
  const showWorkbench = isWorkbenchConfigured() && (await verifyWorkbenchToken((await cookies()).get(WB_COOKIE)?.value));
  const d = await getConsoleDashboardData();
  const { o, projects, matrix, valence, leverPerf, archetypes, audience, formats, reach, intent, funnel, projectPerf, pulse } = d;
  const flabel = (id: string) => consoleLabel({ project_id: id });
  // 对内诚实口径:验证级爆款=运营在飞书人工标「爆贴/大爆」(tier_source=状态字段, 已剔伪爆贴);
  // 数值推断=没标状态、评论数到 50 条推出来的 (D-062)、未经人工确认(= project_perf.hits − 验证级, perf.hits 本就剔了 synthetic)。
  const verifiedOf = new Map(projects.map((p) => [p.project_id, p.baokuan]));
  const hitRate = o.notes ? Math.round((o.baokuanReal / o.notes) * 1000) / 10 : 0;

  const byUse = [...leverPerf].sort((a, b) => b.n - a.n)[0];
  // 篇数够 (n≥20) 的里命中率最高的; 没有就不出「核心洞察」那句 (不回落到第一条, 免得和 byUse 是同一个、自己跟自己比)
  const byEff = [...leverPerf].filter((l) => l.n >= 20).sort((a, b) => b.hit_rate - a.hit_rate)[0];

  const tot = (k: "lever" | "audience", v: string) => matrix.filter((m) => m[k] === v).reduce((s, m) => s + m.n, 0);
  const levOrder = Array.from(new Set(matrix.map((m) => m.lever))).sort((a, b) => tot("lever", b) - tot("lever", a)).slice(0, 8);
  const audOrder = Array.from(new Set(matrix.map((m) => m.audience))).sort((a, b) => tot("audience", b) - tot("audience", a)).slice(0, 7);
  const mIdx = new Map(matrix.map((m) => [`${m.lever}|${m.audience}`, m.n]));
  const valOrder = Array.from(new Set(valence.map((v) => v.valence)));
  const intOrder = Array.from(new Set(valence.map((v) => v.intensity)));
  const vIdx = new Map(valence.map((v) => [`${v.valence}|${v.intensity}`, v]));
  const vMax = Math.max(...valence.map((v) => v.hit_rate), 1);

  // 端口条。看板脉搏视图读得到 v7 的新列 (pulse.v7, owner 跑了 schemas/dashboard_views_v7_pulse_desk.sql) 就按三个夜跑心跳判在线;
  // 读不到就原样用旧灯 (6 个端口、x/7)。D-170 工程第 8 条 / AU-S7b。scripts/check_console_pulse.py §3 按下面的锚点注释逐字核, 改这里先改它。
  // [console-ports:legacy:begin]
  const legacyPorts = [
    { name: "飞书投放表", color: LIME, val: `已接入 ${comma(pulse?.feishu_n ?? o.notes)} 条` },
    { name: "ssll 资产库", color: LIME, val: `已回流 ${comma(pulse?.ssll_n ?? 0)} 条` },
    { name: "指标快照", color: LIME, val: `${comma(pulse?.snaps_n ?? 0)} 快照` },
    { name: "essence 解析", kind: "parse" as const, color: LAV, val: `已标注 ${comma(pulse?.annotated_n ?? o.essence)}/${comma(o.notes)}` },
    { name: "命中检测", color: CORAL, val: `${comma(o.baokuanReal)} 爆款判级` },
    { name: "autowriter · 馆员", color: LIME, val: `${comma(o.cards)} 经验卡可借` },
  ];
  const legacyOnline = [pulse?.feishu_n, pulse?.ssll_n, pulse?.snaps_n, pulse?.annotated_n, o.baokuanReal, o.cards].filter((x) => (x ?? 0) > 0).length;
  const legacyTotal = 7;
  // [console-ports:legacy:end]
  // [console-ports:v7:begin]
  // 只判三个每晚都写的心跳 (写作台对照、飞书同步扫完、指标快照); essence / ssll 有新帖才动, 灰色不判 (essence 那一格 LiveMonitor 显示标注进度, ssll 显示最近一次的时间)。
  // 命中检测不进这一条 (它没有「在不在跑」的信号, 数字在上面「验证级爆款」); LiveMonitor 只显示前 5 个端口。
  const v7 = pulse?.v7 ?? null;
  const v7Ports = v7
    ? [
        { name: "写作台", color: STATE_COLOR[v7.desk_state], val: `${STATE_WORD[v7.desk_state]} ${tsFmt(v7.desk_sync_last)} · 血缘 ${comma(v7.desk_lineage_n)} 篇` },
        { name: "飞书投放表", color: STATE_COLOR[v7.sync_run_state], val: `${STATE_WORD[v7.sync_run_state]} ${tsFmt(v7.sync_run_last)} · ${comma(pulse?.feishu_n ?? o.notes)} 条` },
        { name: "指标快照", color: STATE_COLOR[v7.snaps_state], val: `${STATE_WORD[v7.snaps_state]} ${tsFmt(pulse?.snaps_last)} · ${comma(pulse?.snaps_n ?? 0)} 快照` },
        { name: "essence 解析", kind: "parse" as const, color: MUTE, val: `已标注 ${comma(pulse?.annotated_n ?? o.essence)}/${comma(o.notes)}` },
        { name: "ssll 资产库", color: MUTE, val: `最近 ${tsFmt(pulse?.ssll_last)} · ${comma(pulse?.ssll_n ?? 0)} 条` },
      ]
    : [];
  const heartbeat = v7 ? [v7.desk_state, v7.sync_run_state, v7.snaps_state] : [];
  // [console-ports:v7:end]
  const livePorts = v7 ? v7Ports : legacyPorts;
  const onlinePorts = v7 ? heartbeat.filter((s) => s === "online").length : legacyOnline;
  const portsTotal = v7 ? heartbeat.length : legacyTotal;
  const vitals = [
    { k: "累计内容曝光", v: cnNum(o.impressions) },
    { k: "内容资产", v: comma(o.notes) }, { k: "验证级爆款", v: comma(o.baokuanReal) }, { k: "命中率", v: hitRate + "%" },
    ...(v7 ? [{ k: "经验卡", v: comma(o.cards) }] : []),
  ];
  // 没在线的心跳 (掉线、陈旧、无信号) 在监测条里放大排最前; heartbeat 和 v7Ports 的前三个一一对应
  const alerts = v7Ports.filter((_, i) => i < heartbeat.length && heartbeat[i] !== "online").map((p) => p.name);
  // 端口那份没读到时不画旧灯: 那几个计数会写成 0、灯还是绿的
  const trouble = !pulse || alerts.length > 0;
  // 顶栏的读数时刻 = 库里最近一次更新; 今天的只写几点, 超过 48 小时变橘色
  const lastRead = bjShort(pulse?.last_update), nowBj = bjShort(pulse?.server_now ?? new Date().toISOString());
  const readAge = ageHours(pulse?.last_update, pulse?.server_now);
  const readAt = lastRead.split(" ")[0] === nowBj.split(" ")[0] ? lastRead.split(" ")[1] : lastRead;
  // 前后两半各自不断行 (窄屏除外)。「挖掘」这个锚点跟着它走, 没有这句就落在下一块上
  const say = byUse && byEff && byUse.lever !== byEff.lever
    ? [`最常用的「${byUse.lever}」用了 ${comma(byUse.n)} 篇,命中 ${byUse.hit_rate}%;`, `而「${byEff.lever}」命中 ${byEff.hit_rate}%。`] : null;
  // 人工确认那份 (v_dash_projects) 没读到: 不当成 0、把爆款全算成推断, 只画总数
  const split = projects.length > 0;
  const intentMax = Math.max(...intent.map((x) => x.hit_rate), 1);
  const totals = (
    <section id={trouble ? undefined : "态势"} className="tight canchor" aria-label="总量">
      <dl className="cv">
        {vitals.map((v) => <div key={v.k}><dt>{v.k}</dt><dd>{v.v}</dd></div>)}
      </dl>
    </section>
  );
  const frontMax = Math.max(...projectPerf.map((p) => Math.max(p.hits, verifiedOf.get(p.project_id) ?? 0)), 1);

  return (
    <main data-theme="dark">
      <style dangerouslySetInnerHTML={{ __html: css }} />
      <p className="cprint">内部,勿外发</p>
      <h1 className="sr-only">ROC 座舱</h1>
      {/* sticky nav + 分区锚点 */}
      <header className="cbar">
        <div>
          <div className="g">
            <Link href="/" aria-label="BYWOOD · ROC 座舱,回公开首页" className="logo"><img src="/brand/bywood-horizontal-white.svg" alt="" width={163} height={20} />ROC 座舱</Link>
            {o.ok && <ConsoleNav sections={[{ id: "态势", label: "态势" }, { id: "挖掘", label: "挖掘" }, { id: "战线", label: "战线" }]} />}
          </div>
          <div className="g">
            <Link href="/console" data-console-navlink className={`navk${readAge === null || readAge > 48 ? " late" : ""}`} aria-label={`库里最近一次更新 ${lastRead},点一下重读`} title={`库里最近一次更新 ${lastRead},点一下重读`}>{readAt}<RefreshIcon /></Link>
            {showWorkbench && <Link href="/console/workbench" data-console-navlink className="navk">工作台</Link>}
            <Link href="/board" data-console-navlink className="navk">数据看板</Link>
            <form action="/api/auth/logout" method="POST"><button type="submit" className="navk">登出</button></form>
          </div>
        </div>
      </header>

      <div className="cw">
        {/* 整页没读到: 只说这一件事, 不摆一屏 0 */}
        {!o.ok ? (
          <section className="cw-fail" role="alert">
            <b>没读到库,数都不显示。</b>
            <a href="/console" className="btn">再读一次</a>
          </section>
        ) : (
          <>
            {/* ── 态势: 有心跳停了 (或者没读到) 先看它; 都在跑就先看总量, 端口那条放后面 ── */}
            {!trouble && totals}
            <section id={trouble ? "态势" : undefined} className="tight canchor" aria-label="端口在不在线">{!pulse ? <p className="cw-warn" role="status">端口在不在线没读到</p> : <LiveMonitor ports={livePorts} annotated={pulse?.annotated_n ?? o.essence} notes={o.notes} online={onlinePorts} total={portsTotal} live={false} labels={MONITOR_LABELS} alerts={alerts} />}</section>
            {trouble && totals}

            {/* ── 挖掘 ── */}
            <section id="挖掘" className="canchor">
              {say && <p className="csay">{say.map((x) => <span key={x}>{x}</span>)}</p>}
              <h2 className="mx-h">策略 × 受众的篇数</h2>
              {levOrder.length === 0 || audOrder.length === 0 ? <QuietEmpty /> : (
                <ConsoleMatrix
                  levers={levOrder} audiences={audOrder}
                  counts={levOrder.map((l) => audOrder.map((a) => mIdx.get(`${l}|${a}`) ?? 0))}
                  leverRate={Object.fromEntries(leverPerf.map((l) => [l.lever, l.hit_rate]))}
                  audienceRate={Object.fromEntries(audience.map((a) => [a.audience, a.hit_rate]))}
                />
              )}
            </section>
            <section>
              <h2>命中率</h2>
              <div className="clists">
                <HitList title="情绪杠杆" kinds={o.levers} items={leverPerf.map((l) => ({ label: l.lever, n: l.n, rate: l.hit_rate }))} />
                <HitList title="人性原型" items={archetypes.map((a) => ({ label: a.archetype, n: a.n, rate: a.hit_rate }))} />
                <HitList title="受众" kinds={o.audiences} items={audience.map((a) => ({ label: a.audience, n: a.n, rate: a.hit_rate }))} />
                <HitList title="内容形态" items={formats.map((f) => ({ label: f.fmt, n: f.n, rate: f.hit_rate }))} />
              </div>
            </section>
            <section className="cpair">
              <div>
                <h2>效价 × 强度的命中率</h2>
                {valOrder.length === 0 || intOrder.length === 0 ? <QuietEmpty /> : (
                  <div className="cval" style={{ gridTemplateColumns: `48px repeat(${intOrder.length},1fr)` }}>
                    <span />
                    {intOrder.map((it) => <span key={it}>{INT[it] ?? it}</span>)}
                    {valOrder.map((va) => (
                      <Fragment key={va}>
                        <span className="l">{VAL[va] ?? va}</span>
                        {intOrder.map((it) => {
                          const rate = vIdx.get(`${va}|${it}`)?.hit_rate ?? 0;
                          return <span key={it} className={`v${rate === vMax ? " top" : ""}`} aria-label={`${VAL[va] ?? va} · ${INT[it] ?? it}: ${rate}%`}>{rate ? rate + "%" : ""}</span>;
                        })}
                      </Fragment>
                    ))}
                  </div>
                )}
              </div>
              <div>
                <h2>触达集中在谁身上</h2>
                {!reach ? <QuietEmpty /> : (
                  <div style={{ marginTop: 8 }}>
                    {[{ l: "前 1% 内容", v: reach.top1_share }, { l: "前 5% 内容", v: reach.top5_share }, { l: `${reach.hit_note_pct}% 爆款`, v: reach.hit_reach_share }].map((r, i) => (
                      <div key={r.l} className={`crow${i === 2 ? " top" : ""}`}><span>{r.l}</span><span className="ctrack"><i style={{ width: `${Math.min(100, r.v)}%` }} /></span><b>{r.v}%</b></div>
                    ))}
                  </div>
                )}
              </div>
              <div>
                <h2>意图</h2>
                {intent.length === 0 ? <QuietEmpty /> : (
                  <table className="ctab">
                    <thead><tr><th scope="col"><span className="sr-only">意图</span></th><th scope="col" style={{ width: "50%", textAlign: "left" }}>命中率</th><th scope="col">篇数</th></tr></thead>
                    <tbody>
                      {intent.map((it) => (
                        <tr key={it.intent} className={it.hit_rate === intentMax ? "top" : undefined}>
                          <td>{it.intent === "traffic" ? "种草" : it.intent === "conversion" ? "转化" : it.intent}</td>
                          <td><span style={{ display: "grid", gridTemplateColumns: "minmax(0,1fr) 52px", gap: 12, alignItems: "center" }}><span className="ctrack"><i style={{ width: `${Math.max(2, (it.hit_rate / intentMax) * 100)}%` }} /></span><b>{it.hit_rate}%</b></span></td>
                          <td>{comma(it.n)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
              <div>
                <h2>爆款分档</h2>
                {funnel.length === 0 ? <QuietEmpty /> : (
                  <table className="ctab">
                    <thead><tr><th scope="col"><span className="sr-only">档</span></th><th scope="col">篇均曝光</th><th scope="col">读完率</th><th scope="col">互动率</th></tr></thead>
                    <tbody>
                      {funnel.map((f) => <tr key={f.tier}><td>{f.tier}</td><td style={{ fontWeight: 700, color: "var(--t1)" }}>{cnNum(f.avg_imp)}</td><td>{f.read_rate}%</td><td>{f.inter_rate}%</td></tr>)}
                    </tbody>
                  </table>
                )}
              </div>
            </section>

            {/* ── 战线: 实心 = 人工确认, 斜纹 = 数值推断 ── */}
            <section id="战线" className="canchor">
              <h2 className="sr-only">战线</h2>
              {projectPerf.length === 0 ? <QuietEmpty /> : (
                <table className="cf">
                  <thead><tr><th scope="col">战线</th><th scope="col">爆款{split ? <><span className="ckey csure" />人工确认<span className="ckey cguess" />数值推断</> : <span className="cwarn">没读到哪些是人工确认</span>}</th><th scope="col">命中率</th><th scope="col">内容</th><th scope="col">曝光</th></tr></thead>
                  <tbody>
                    {projectPerf.map((p) => {
                      const verified = verifiedOf.get(p.project_id) ?? 0;
                      const inferred = Math.max(0, p.hits - verified);
                      return (
                        <tr key={p.project_id}>
                          <td>{flabel(p.project_id)}{p.category && <span>{p.category}</span>}</td>
                          <td><div className="cfb">
                            {!split && <><i className="call" style={{ "--r": (p.hits / frontMax).toFixed(4) } as React.CSSProperties} /><b>{comma(p.hits)}</b></>}
                            {verified > 0 && <i className="csure" style={{ "--r": (verified / frontMax).toFixed(4) } as React.CSSProperties} />}
                            {split && inferred > 0 && <i className="cguess" style={{ "--r": (inferred / frontMax).toFixed(4) } as React.CSSProperties} />}
                            {split && <b>{comma(verified)}{inferred > 0 && <span title="数值推断,没经人工确认"> +{comma(inferred)}</span>}</b>}
                          </div></td>
                          <td>{p.hit_rate}%</td>
                          <td>{comma(p.notes)}</td>
                          <td>{p.total_imp > 0 ? cnNum(p.total_imp) : "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </section>
          </>
        )}
        {/* 收回公开钥匙的读权限之前, 先在这里看到「只读角色」(L-21) */}
        <footer className="cend">
          <button type="button" className="btn sec" popoverTarget="caliber">口径</button>
          <span>读库身份 · {usesConsoleRole() ? "只读角色" : "公开钥匙"}</span>
        </footer>
      </div>
      {/* 全页的口径只在这一处 (TV D-277); 同一份也写在 dashboard/README.md「座舱口径」 */}
      <div id="caliber" popover="auto" className="draw" role="dialog" aria-label="口径">
        <div>
          <h2>口径</h2>
          <button type="button" className="btn sec" popoverTarget="caliber" popoverTargetAction="hide">关上</button>
        </div>
        <dl>
          <dt>爆</dt><dd>最终评论过线,含我方铺评。命中率高只说明更容易过评论线 (W-64)。</dd>
          <dt>人工确认(验证级爆款)</dt><dd>运营在飞书人工标「爆贴/大爆」(状态字段,已剔伪爆贴)。</dd>
          <dt>数值推断</dt><dd>运营没标状态、评论数到 50 条推出来的爆 (D-062),没经人工确认,不进飞轮、不对外。</dd>
          <dt>命中率</dt><dd>最上面那个只算人工确认的;下面各榜和战线表把数值推断也算进去。都是跨项目合计,没分稿件角色 (W-64)。</dd>
          <dt>四个榜列谁</dt><dd>情绪杠杆、人性原型满 5 篇才列,受众、内容形态满 10 篇才列,各列前 7。最上面那句比的是用得最多的和满 20 篇里命中率最高的。</dd>
          <dt>端口在线</dt><dd>只判写作台、飞书投放表、指标快照三个每晚都写的:36 小时内在线,36–72 小时陈旧,更久掉线。essence 解析、ssll 资产库有新帖才动,不判。</dd>
          <dt>—</dt><dd>库里没有这个数,不是 0。</dd>
        </dl>
      </div>
      <HoverTip />
    </main>
  );
}
