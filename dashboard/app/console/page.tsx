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
import ConsoleNav from "@/components/ConsoleNav";

/** /console = 内部座舱(登录后)· BOLD BLOCKS · 含策略机理。数据全来自真库聚合视图。 */
export const metadata: Metadata = { robots: { index: false, follow: false }, title: "内部座舱 · BYWOOD" };
export const dynamic = "force-dynamic";

const BG = "#0A0A0B", PANEL = "#141416", BORD = "rgba(255,255,255,0.08)";
const SAGE = "#DDE6D6", OLIVE = "#B0A41C", LAV = "#BFB9E6", CORAL = "#F2542D", LIME = "#C6F24E", INKC = "#0E0E0E", MUTE = "#8A8F98", AMBER = "#E8A83C";
const sans = "var(--font-geist-sans), ui-sans-serif, system-ui, sans-serif";
const VAL: Record<string, string> = { negative: "负向", positive: "正向", neutral: "中性", mixed: "复合" };
const INT: Record<string, string> = { high: "强", medium: "中", mid: "中", low: "弱" };

const MATRIX_HOVER_CSS =
  Array.from({ length: 7 }, (_, i) => `.mgrid:has(.mcell[data-col="${i}"]:hover) .mcol[data-col="${i}"]{color:#fff}`).join("") +
  Array.from({ length: 8 }, (_, i) => `.mgrid:has(.mcell[data-row="${i}"]:hover) .mrow-l[data-row="${i}"]{color:#fff}`).join("");

const css = `
.cw{max-width:1280px;margin:0 auto;padding:0 20px 64px}
.cg{display:grid;grid-template-columns:repeat(12,1fr);gap:16px;align-items:stretch}
.cg>*{min-width:0}
.s12{grid-column:span 12}.s8{grid-column:span 8}.s6{grid-column:span 6}.s4{grid-column:span 4}
.cc{border-radius:24px;padding:26px 28px}
.ct{background:${PANEL};border:1px solid ${BORD};border-radius:20px;padding:20px 24px}
.ct h2,.ct h3{margin:0;font-weight:800;letter-spacing:-.01em}
.ct h2{font-size:22px}.ct h3{font-size:16px}
.canchor{scroll-margin-top:84px}
.cbar{position:sticky;top:0;z-index:40;background:rgba(10,10,11,.88);backdrop-filter:blur(8px);border-bottom:1px solid ${BORD};margin-bottom:16px}
.cbar>div{max-width:1280px;margin:0 auto;padding:8px 20px;display:flex;align-items:center;justify-content:space-between;gap:0 16px;flex-wrap:wrap}
.cbar .g{display:flex;align-items:center;gap:4px 18px;flex-wrap:wrap}
.cnav{display:inline-flex;align-items:center;gap:7px;min-height:44px;border:0;background:none;padding:0;color:#cfd3da;font:600 14px ${sans};text-decoration:none;white-space:nowrap;cursor:pointer}
.cnav:hover{color:#fff}
.cv{display:flex;flex-wrap:wrap;align-items:flex-end;gap:22px clamp(28px,5vw,72px);margin:0}
.cv>div{display:flex;flex-direction:column-reverse}
.cv dt{margin-top:6px;font-size:14px;font-weight:600;opacity:.66}
.cv dd{margin:0;font-size:clamp(28px,3vw,42px);font-weight:800;letter-spacing:-.03em;line-height:1;font-variant-numeric:tabular-nums}
.cv>div:first-child{margin-right:auto}
.cv>div:first-child dd{font-size:clamp(56px,8vw,112px);letter-spacing:-.05em;line-height:.9}
.csay{margin:0;font-size:clamp(20px,2.7vw,36px);font-weight:700;letter-spacing:-.015em;line-height:1.35}
.csay span{display:inline-block}
.clists{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:26px clamp(20px,2.6vw,36px);margin-top:18px}
.clists h3 span{margin-left:6px;font-weight:600;color:${MUTE}}
.crow{display:grid;grid-template-columns:84px minmax(0,1fr) 46px;gap:10px;align-items:center;min-height:32px;font-size:14px}
.crow>span:first-child{color:#cfd3da;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.crow b{text-align:right;font-variant-numeric:tabular-nums}
.ctrack{height:8px;border-radius:99px;background:rgba(255,255,255,.06);overflow:hidden}
.ctrack i{display:block;height:100%;border-radius:99px}
@keyframes c-grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
.c-bar{transform-origin:left;animation:c-grow .9s var(--ease-out-strong) both}
.ctab{width:100%;margin-top:10px;border-collapse:collapse;font-size:15px;font-variant-numeric:tabular-nums}
.ctab th{padding:6px 0;font-size:14px;font-weight:600;color:${MUTE};text-align:right}
.ctab td{padding:9px 0;border-top:1px solid ${BORD};text-align:right}
.ctab :is(th,td):first-child{text-align:left}
.ctab td:first-child{font-weight:700}
.cf{width:100%;margin-top:6px;font-size:15px;font-variant-numeric:tabular-nums}
.cf tr{display:grid;grid-template-columns:minmax(120px,1.1fr) minmax(0,4fr) 72px 72px 84px;grid-template-areas:"n b r c e";gap:0 18px;align-items:center;min-height:52px;border-top:1px solid ${BORD}}
.cf thead tr{border-top:0;min-height:40px}
.cf th{font-size:14px;font-weight:600;color:${MUTE};text-align:right}
.cf :is(th,td){padding:0}
.cf td{text-align:right}
.cf :is(th,td):nth-child(1){grid-area:n;text-align:left}.cf :is(th,td):nth-child(2){grid-area:b;text-align:left}.cf :is(th,td):nth-child(3){grid-area:r}.cf :is(th,td):nth-child(4){grid-area:c}.cf :is(th,td):nth-child(5){grid-area:e}
.cf td:first-child{font-weight:700;overflow-wrap:anywhere}
.cf td:first-child span{margin-left:8px;font-weight:500;color:${MUTE}}
.cfb{display:flex;align-items:center;gap:3px}
.cfb i{height:20px;border-radius:5px;flex:none;width:calc((100% - 96px)*var(--r))}
.cfb b{margin-left:8px;font-weight:800;white-space:nowrap}
.cfb b span{font-weight:600;color:#aeb4bd}
.csure{background:${CORAL}}
.cguess{border:1px solid ${CORAL};background:repeating-linear-gradient(135deg,rgba(242,84,45,.55) 0 3px,transparent 3px 7px)}
.ckey{display:inline-block;width:14px;height:14px;border-radius:4px;vertical-align:-2px;margin:0 6px 0 16px}
.cend{display:flex;flex-wrap:wrap;align-items:center;gap:6px 20px;margin-top:14px;font-size:14px;color:${MUTE}}
.ccal{min-height:44px;padding:0 20px;border:1px solid rgba(255,255,255,.24);border-radius:999px;background:none;color:#fff;font:600 15px ${sans};cursor:pointer}
.cdraw{position:fixed;inset:0 0 0 auto;width:min(460px,100vw);height:100dvh;max-height:none;margin:0;padding:20px 28px 40px;overflow:auto;border:0;border-left:1px solid ${BORD};background:#17171A;color:#e5e7eb;font-size:15px;line-height:1.65}
.cdraw::backdrop{background:rgba(0,0,0,.6)}
.cdraw h2{margin:0;font-size:22px;font-weight:800}
.cdraw dt{margin-top:18px;font-weight:700;color:#fff}
.cdraw dd{margin:2px 0 0;color:#cfd3da}
.cprint{display:none}
@media print{.cprint{display:block;position:fixed;top:0;right:0;font-size:12px;color:#000}.cbar{position:static}}
@media(max-width:1100px){.clists{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:920px){.s8,.s6,.s4{grid-column:span 12}}
@media(max-width:560px){.cbar{top:-52px}.cbar .g{display:contents}.cbar .cn-seg{order:1}.cbar .g:last-child>:not(:first-child){order:2}.cbar>div{gap:0 10px}.cbar .cn-sec{padding:0 9px}.canchor{scroll-margin-top:68px}.cg{gap:12px}.ct{padding:18px}.cc{padding:22px}.clists{grid-template-columns:minmax(0,1fr)}.cv>div:first-child{flex-basis:100%}.cv>div:not(:first-child){flex:1 1 40%}.cf td:first-child span{display:block;margin:0}.cf tr{grid-template-columns:minmax(0,1fr) 52px 48px 62px;grid-template-areas:"n r c e" "b b b b";gap:6px 8px;padding:10px 0}}
@media(max-width:380px){.cbar>div{gap:0 7px;padding:8px 14px}.cbar .cn-seg{gap:2px}.cbar .cn-sec{padding:0 7px}}
.cn-seg{position:relative;display:flex;gap:6px;align-items:center}
.cn-pill{position:absolute;left:0;top:0;border-radius:999px;background:rgba(255,255,255,0.10);border:1px solid rgba(255,255,255,0.16);box-sizing:border-box;pointer-events:none;transition:transform 260ms var(--ease-out-strong),opacity 120ms var(--ease-out);will-change:transform}
.cn-sec{position:relative;z-index:1;display:inline-flex;align-items:center;min-height:40px;font-size:14px;font-weight:600;color:${MUTE};text-decoration:none;padding:0 14px;white-space:nowrap;transition:color 160ms var(--ease-out)}
.cn-sec.on{color:#fff}
.cwide:focus-visible{outline:2px solid rgba(255,255,255,.6);outline-offset:4px;border-radius:8px}
.cn-sec:focus-visible{outline:2px solid rgba(255,255,255,0.6);outline-offset:2px;border-radius:999px}
@keyframes cn-busy-pulse{0%,100%{opacity:.72}50%{opacity:.45}}
.cn-busy{animation:cn-busy-pulse 1s var(--ease-in-out) infinite;pointer-events:none}
@media(prefers-reduced-motion:reduce){.cn-pill{transition:none}.cn-busy{animation:none;opacity:.72}}
.mgrid{display:grid;gap:4px;margin-top:12px;font-size:14px;font-variant-numeric:tabular-nums}
.mrow{display:contents}
.mcol{color:${MUTE};text-align:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;transition:color 140ms var(--ease-out)}
.mrow-l{position:sticky;left:0;z-index:1;background:${PANEL};color:#cfd3da;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;display:flex;align-items:center;transition:color 140ms var(--ease-out)}
.mcell{display:flex;align-items:center;justify-content:center;min-height:42px;border-radius:8px;font-weight:700}
.mcell:hover{outline:1px solid rgba(255,255,255,0.55);outline-offset:-1px}
${MATRIX_HOVER_CSS}
.cw-empty{margin:14px 0 4px;color:${MUTE};font-size:15px}
.cw-fail{display:flex;flex-wrap:wrap;align-items:center;gap:16px 24px;background:${CORAL};color:${INKC};padding:28px}
.cw-fail b{font-size:clamp(26px,3.4vw,44px);font-weight:800;letter-spacing:-.02em;line-height:1.1}
.cw-fail a{display:inline-flex;align-items:center;min-height:48px;margin-left:auto;padding:0 24px;border-radius:999px;background:${INKC};color:#fff;font-size:16px;font-weight:700;text-decoration:none}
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
function HitList({ title, kinds, items, color }: { title: string; kinds?: number; items: Row[]; color: string }) {
  const max = Math.max(...items.map((i) => i.rate), 1);
  return (
    <div>
      <h3>{title}{kinds ? <span>{kinds} 种</span> : null}</h3>
      {items.length === 0 ? <QuietEmpty /> : (
        <div style={{ marginTop: 8 }}>
          {items.slice(0, 7).map((it, i) => (
            <div key={it.label} className="crow">
              <span title={it.label}>{it.label}</span>
              <span className="ctrack"><i className="c-bar" style={{ width: `${Math.max(3, (it.rate / max) * 100)}%`, background: color, animationDelay: `${i * 0.05}s` }} /></span>
              <b>{it.rate}%</b>
            </div>
          ))}
        </div>
      )}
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
  const mMax = Math.max(...matrix.map((m) => m.n), 1);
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
  // 顶栏的读数时刻 = 库里最近一次更新; 今天的只写几点, 超过 48 小时变琥珀色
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
    <section id={trouble ? undefined : "态势"} className="s12 cc canchor" style={{ background: SAGE, color: INKC }}>
      <dl className="cv">
        {vitals.map((v) => <div key={v.k}><dt>{v.k}</dt><dd>{v.v}</dd></div>)}
      </dl>
    </section>
  );
  const frontMax = Math.max(...projectPerf.map((p) => Math.max(p.hits, verifiedOf.get(p.project_id) ?? 0)), 1);

  return (
    <main style={{ minHeight: "100vh", background: BG, color: "#fff", fontFamily: sans }}>
      <style dangerouslySetInnerHTML={{ __html: css }} />
      <p className="cprint">内部,勿外发</p>
      <h1 className="sr-only">ROC 座舱</h1>
      {/* sticky nav + 分区锚点 */}
      <header className="cbar">
        <div>
          <div className="g">
            <Link href="/" aria-label="BYWOOD · ROC 座舱,回公开首页" style={{ display: "inline-flex", alignItems: "center", gap: 6, minHeight: 44, fontWeight: 800, fontSize: 18, color: "#fff", textDecoration: "none" }}>BYWOOD <span style={{ color: MUTE }}>· ROC 座舱</span></Link>
            {o.ok && <ConsoleNav sections={[{ id: "态势", label: "态势" }, { id: "挖掘", label: "挖掘" }, { id: "战线", label: "战线" }]} />}
          </div>
          <div className="g">
            <Link href="/console" data-console-navlink className="cnav" aria-label={`库里最近一次更新 ${lastRead},点一下重读`} title={`库里最近一次更新 ${lastRead},点一下重读`} style={readAge === null || readAge > 48 ? { color: AMBER } : undefined}>{readAt}<RefreshIcon /></Link>
            {showWorkbench && <Link href="/console/workbench" data-console-navlink className="cnav">工作台</Link>}
            <Link href="/board" data-console-navlink className="cnav">数据看板</Link>
            <form action="/api/auth/logout" method="POST"><button type="submit" className="cnav">登出</button></form>
          </div>
        </div>
      </header>

      <div className="cw">
        <div className="cg">
          {/* 整页没读到: 只说这一件事, 不摆一屏 0 */}
          {!o.ok ? (
            <section className="s12 cc cw-fail" role="alert">
              <b>没读到库,数都不显示。</b>
              <a href="/console">再读一次</a>
            </section>
          ) : (
            <>
              {/* ── 态势: 有心跳停了 (或者没读到) 先看它; 都在跑就先看总量, 端口那条放后面 ── */}
              {!trouble && totals}
              <section id={trouble ? "态势" : undefined} className="s12 ct canchor" aria-label="端口在不在线">{!pulse ? <p className="cw-empty" role="status" style={{ margin: 0, color: AMBER, fontWeight: 600 }}>端口在不在线没读到</p> : <LiveMonitor ports={livePorts} annotated={pulse?.annotated_n ?? o.essence} notes={o.notes} online={onlinePorts} total={portsTotal} live={false} labels={MONITOR_LABELS} alerts={alerts} />}</section>
              {trouble && totals}

              {/* ── 挖掘 ── */}
              {say && (
                <section id="挖掘" className="s12 cc canchor" style={{ background: CORAL, color: INKC }}>
                  <p className="csay">{say.map((x) => <span key={x}>{x}</span>)}</p>
                </section>
              )}
              <section id={say ? undefined : "挖掘"} className="s12 ct canchor">
                <h2>命中率</h2>
                <div className="clists">
                  <HitList title="情绪杠杆" kinds={o.levers} color={CORAL} items={leverPerf.map((l) => ({ label: l.lever, n: l.n, rate: l.hit_rate }))} />
                  <HitList title="人性原型" color={LAV} items={archetypes.map((a) => ({ label: a.archetype, n: a.n, rate: a.hit_rate }))} />
                  <HitList title="受众" kinds={o.audiences} color={OLIVE} items={audience.map((a) => ({ label: a.audience, n: a.n, rate: a.hit_rate }))} />
                  <HitList title="内容形态" color={LIME} items={formats.map((f) => ({ label: f.fmt, n: f.n, rate: f.hit_rate }))} />
                </div>
              </section>
              <section className="s8 ct">
                <h2>策略 × 受众的篇数</h2>
                {levOrder.length === 0 || audOrder.length === 0 ? <QuietEmpty /> : (
                  <div className="cwide" style={{ overflowX: "auto" }} tabIndex={0} role="group" aria-label="策略 × 受众的篇数,可以左右滑">
                    <div className="mgrid" style={{ minWidth: 520, gridTemplateColumns: `80px repeat(${audOrder.length},1fr)` }}>
                      <div className="mrow">
                        <span className="mrow-l" />
                        {audOrder.map((a, j) => <span key={a} className="mcol" data-col={j} title={a}>{a}</span>)}
                      </div>
                      {levOrder.map((lev, i) => (
                        <Cells key={lev} lev={lev} idx={i} audOrder={audOrder} mIdx={mIdx} mMax={mMax} />
                      ))}
                    </div>
                  </div>
                )}
              </section>
              <div className="s4" style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                <section className="ct" style={{ flex: 1 }}>
                  <h2>效价 × 强度的命中率</h2>
                  {valOrder.length === 0 || intOrder.length === 0 ? <QuietEmpty /> : (
                    <div className="mgrid" style={{ gridTemplateColumns: `44px repeat(${intOrder.length},1fr)` }}>
                      <span />
                      {intOrder.map((it) => <span key={it} className="mcol">{INT[it] ?? it}</span>)}
                      {valOrder.map((va) => (
                        <Fragmentish key={va} va={va} intOrder={intOrder} vIdx={vIdx} vMax={vMax} />
                      ))}
                    </div>
                  )}
                </section>
                <section className="ct">
                  <h2>触达集中在谁身上</h2>
                  {!reach ? <QuietEmpty /> : (
                    <div style={{ marginTop: 8 }}>
                      {[{ l: "前 1% 内容", v: reach.top1_share }, { l: "前 5% 内容", v: reach.top5_share }, { l: `${reach.hit_note_pct}% 爆款`, v: reach.hit_reach_share }].map((r) => (
                        <div key={r.l} className="crow"><span>{r.l}</span><span className="ctrack"><i style={{ width: `${Math.min(100, r.v)}%`, background: CORAL }} /></span><b>{r.v}%</b></div>
                      ))}
                    </div>
                  )}
                </section>
              </div>
              <section className="s6 ct">
                <h2>意图</h2>
                {intent.length === 0 ? <QuietEmpty /> : (
                  <table className="ctab">
                    <thead><tr><th scope="col"><span className="sr-only">意图</span></th><th scope="col" style={{ width: "50%", textAlign: "left" }}>命中率</th><th scope="col">篇数</th></tr></thead>
                    <tbody>
                      {intent.map((it) => (
                        <tr key={it.intent}>
                          <td>{it.intent === "traffic" ? "种草" : it.intent === "conversion" ? "转化" : it.intent}</td>
                          <td><span style={{ display: "grid", gridTemplateColumns: "minmax(0,1fr) 52px", gap: 10, alignItems: "center" }}><span className="ctrack"><i style={{ width: `${Math.max(2, (it.hit_rate / intentMax) * 100)}%`, background: LIME }} /></span><b>{it.hit_rate}%</b></span></td>
                          <td>{comma(it.n)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </section>
              <section className="s6 ct">
                <h2>爆款分档</h2>
                {funnel.length === 0 ? <QuietEmpty /> : (
                  <table className="ctab">
                    <thead><tr><th scope="col"><span className="sr-only">档</span></th><th scope="col">篇均曝光</th><th scope="col">读完率</th><th scope="col">互动率</th></tr></thead>
                    <tbody>
                      {funnel.map((f) => <tr key={f.tier}><td>{f.tier}</td><td style={{ fontWeight: 700 }}>{cnNum(f.avg_imp)}</td><td>{f.read_rate}%</td><td>{f.inter_rate}%</td></tr>)}
                    </tbody>
                  </table>
                )}
              </section>

              {/* ── 战线: 实心 = 人工确认, 斜纹 = 数值推断 ── */}
              <section id="战线" className="s12 ct canchor">
                <h2 className="sr-only">战线</h2>
                {projectPerf.length === 0 ? <QuietEmpty /> : (
                  <table className="cf">
                    <thead><tr><th scope="col" style={{ color: "#fff", fontSize: 22, fontWeight: 800 }}>战线</th><th scope="col">爆款{split ? <><span className="ckey csure" />人工确认<span className="ckey cguess" />数值推断</> : <span style={{ marginLeft: 16, color: AMBER }}>没读到哪些是人工确认</span>}</th><th scope="col">命中率</th><th scope="col">内容</th><th scope="col">曝光</th></tr></thead>
                    <tbody>
                      {projectPerf.map((p) => {
                        const verified = verifiedOf.get(p.project_id) ?? 0;
                        const inferred = Math.max(0, p.hits - verified);
                        return (
                          <tr key={p.project_id}>
                            <td>{flabel(p.project_id)}{p.category && <span>{p.category}</span>}</td>
                            <td><div className="cfb">
                              {!split && <><i style={{ "--r": (p.hits / frontMax).toFixed(4), background: MUTE } as React.CSSProperties} /><b>{comma(p.hits)}</b></>}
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
        </div>
        {/* 收回公开钥匙的读权限之前, 先在这里看到「只读角色」(L-21) */}
        <footer className="cend">
          <button type="button" className="ccal" popoverTarget="caliber">口径</button>
          <span>读库身份 · {usesConsoleRole() ? "只读角色" : "公开钥匙"}</span>
        </footer>
      </div>
      {/* 全页的口径只在这一处 (TV D-277); 同一份也写在 dashboard/README.md「座舱口径」 */}
      <div id="caliber" popover="auto" className="cdraw" role="dialog" aria-label="口径">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h2>口径</h2>
          <button type="button" className="ccal" popoverTarget="caliber" popoverTargetAction="hide">关上</button>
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

function Cells({ lev, idx, audOrder, mIdx, mMax }: { lev: string; idx: number; audOrder: string[]; mIdx: Map<string, number>; mMax: number }) {
  return (
    <div className="mrow">
      <span className="mrow-l" data-row={idx} title={lev}>{lev}</span>
      {audOrder.map((a, j) => {
        const n = mIdx.get(`${lev}|${a}`) ?? 0;
        const r = n / mMax;
        return <span key={a} className="mcell" data-row={idx} data-col={j} title={`${lev} × ${a}: ${n}`} style={{ background: n === 0 ? "rgba(255,255,255,0.03)" : `rgba(242,84,45,${(0.12 + r * 0.8).toFixed(2)})`, color: r > 0.9 ? INKC : "#fff" }}>{n || ""}</span>;
      })}
    </div>
  );
}
function Fragmentish({ va, intOrder, vIdx, vMax }: { va: string; intOrder: string[]; vIdx: Map<string, { hit_rate: number; n: number }>; vMax: number }) {
  return (
    <>
      <span className="mrow-l">{VAL[va] ?? va}</span>
      {intOrder.map((it) => {
        const cell = vIdx.get(`${va}|${it}`);
        const rate = cell?.hit_rate ?? 0;
        const r = rate / vMax;
        return <span key={it} title={`${VAL[va] ?? va} · ${INT[it] ?? it}: ${rate}%`} className="mcell" style={{ background: rate === 0 ? "rgba(255,255,255,0.03)" : `rgba(242,84,45,${(0.12 + r * 0.8).toFixed(2)})`, color: r > 0.9 ? INKC : "#fff" }}>{rate ? rate + "%" : ""}</span>;
      })}
    </>
  );
}
