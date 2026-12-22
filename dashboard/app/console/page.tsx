import type { Metadata } from "next";
import Link from "next/link";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { SESSION_COOKIE, verifySessionToken } from "@/lib/auth";
import { WB_COOKIE, isWorkbenchConfigured, verifyWorkbenchToken } from "@/lib/workbench-auth";
import { getConsoleDashboardData } from "@/lib/dashboard-data";
import { usesConsoleRole } from "@/lib/console-db";
import { cnNum, comma, consoleLabel } from "@/config/showcase";
import CountUp from "@/components/CountUp";
import LiveMonitor from "@/components/LiveMonitor";
import type { PortState } from "@/lib/dashboard-data";
import { bjShort } from "@/lib/time";
import HoverTip from "@/components/HoverTip";
import ConsoleNav from "@/components/ConsoleNav";

/** /console = 内部座舱(登录后)· BOLD BLOCKS · 含策略机理。数据全来自真库聚合视图。 */
export const metadata: Metadata = { robots: { index: false, follow: false }, title: "内部座舱 · BYWOOD" };
export const dynamic = "force-dynamic";

const BG = "#0A0A0B", PANEL = "#141416", BORD = "rgba(255,255,255,0.08)";
const SAGE = "#DDE6D6", OLIVE = "#B0A41C", LAV = "#BFB9E6", CORAL = "#F2542D", LIME = "#C6F24E", INKC = "#0E0E0E", MUTE = "#8A8F98", ROSE = "#E89BB9";
const FRONT = [CORAL, OLIVE, LAV, LIME, ROSE];
const sans = "var(--font-geist-sans)", mono = "var(--font-geist-mono)";
const VAL: Record<string, string> = { negative: "负向", positive: "正向", neutral: "中性", mixed: "复合" };
const INT: Record<string, string> = { high: "高强度", medium: "中强度", mid: "中强度", low: "低强度" };

const MATRIX_HOVER_CSS =
  Array.from({ length: 7 }, (_, i) => `.mgrid:has(.mcell[data-col="${i}"]:hover) .mcol[data-col="${i}"]{color:#fff}`).join("") +
  Array.from({ length: 8 }, (_, i) => `.mgrid:has(.mcell[data-row="${i}"]:hover) .mrow-l[data-row="${i}"]{color:#fff}`).join("");

const css = `
.cw{max-width:1280px;margin:0 auto;padding:0 20px 56px}
.cg{display:grid;grid-template-columns:repeat(12,1fr);gap:16px;align-items:stretch}
.cg>*{min-width:0}
.s12{grid-column:span 12}.s8{grid-column:span 8}.s6{grid-column:span 6}.s4{grid-column:span 4}.s3{grid-column:span 3}
.cc{border-radius:24px;padding:22px 24px;display:flex;flex-direction:column}
.ct{background:${PANEL};border:1px solid ${BORD};border-radius:20px;padding:18px 20px}
.canchor{scroll-margin-top:74px}
@media(max-width:920px){.cg{grid-template-columns:repeat(6,1fr)}.s12,.s8{grid-column:span 6}.s6{grid-column:span 6}.s4,.s3{grid-column:span 3}}
@media(max-width:560px){.cg{grid-template-columns:repeat(2,1fr);gap:12px}.s12,.s8,.s6,.s4,.s3{grid-column:span 2}}
@keyframes c-grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
.c-bar{transform-origin:left;animation:c-grow .9s var(--ease-out-strong) both}
.cn-seg{position:relative;display:flex;gap:6px;align-items:center}
.cn-pill{position:absolute;left:0;top:0;border-radius:999px;background:rgba(255,255,255,0.10);border:1px solid rgba(255,255,255,0.16);box-sizing:border-box;pointer-events:none;transition:transform 260ms var(--ease-out-strong),opacity 120ms var(--ease-out);will-change:transform}
.cn-sec{position:relative;z-index:1;font-size:12.5px;font-weight:600;color:${MUTE};text-decoration:none;padding:4px 9px;white-space:nowrap;transition:color 160ms var(--ease-out)}
.cn-sec.on{color:#fff}
.cn-sec:focus-visible{outline:2px solid rgba(255,255,255,0.6);outline-offset:2px;border-radius:999px}
@keyframes cn-busy-pulse{0%,100%{opacity:.72}50%{opacity:.45}}
.cn-busy{animation:cn-busy-pulse 1s var(--ease-in-out) infinite;pointer-events:none}
@media(prefers-reduced-motion:reduce){.cn-pill{transition:none}.cn-busy{animation:none;opacity:.72}}
.mgrid{display:grid;gap:4px}
.mrow{display:contents}
.mcol{font-size:9.5px;color:${MUTE};text-align:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;transition:color 140ms var(--ease-out)}
.mrow-l{font-size:11px;color:#cfd3da;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;display:flex;align-items:center;transition:color 140ms var(--ease-out)}
.mcell:hover{outline:1px solid rgba(255,255,255,0.55);outline-offset:-1px}
${MATRIX_HOVER_CSS}
.cw-empty{display:flex;align-items:center;gap:10px;min-height:96px;margin-top:14px;color:${MUTE};font-size:12px;line-height:1.5}
.cw-empty-ico{width:40px;height:40px;border-radius:12px;display:inline-flex;align-items:center;justify-content:center;flex:none;background:rgba(255,255,255,0.04);border:1px solid ${BORD};color:${MUTE}}
.cw-fail{display:flex;align-items:center;gap:12px;background:rgba(242,84,45,0.12);border:1px solid rgba(242,84,45,0.42);color:#fff;font-size:13px;line-height:1.5;padding:14px 18px}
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
function QuietEmpty() {
  return (
    <div className="cw-empty">
      <span className="cw-empty-ico" aria-hidden="true">
        <svg width="20" height="20" viewBox="0 0 16 16" fill="none">
          <rect x="2.5" y="2.5" width="11" height="11" rx="3" fill="rgba(255,255,255,0.10)" />
          <circle cx="5.2" cy="5.8" r="1" fill="currentColor" />
          <path d="M5 8.6h6M5 10.7h3.6" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
        </svg>
      </span>
      <span>当前窗口暂无足够标注样本</span>
    </div>
  );
}
function FailIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 16 16" aria-hidden="true" fill="none">
      <path d="M8 1.8 14.4 13.2H1.6L8 1.8Z" fill="rgba(255,255,255,0.14)" stroke="currentColor" strokeWidth="1.2" strokeLinejoin="round" />
      <path d="M8 5.4v4.2" stroke={CORAL} strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="8" cy="11.4" r="0.9" fill={CORAL} />
    </svg>
  );
}
function HitList({ title, sub, items, color, className }: { title: string; sub: string; items: Row[]; color: string; className: string }) {
  const max = Math.max(...items.map((i) => i.rate), 1);
  return (
    <section className={`${className} ct`}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}><h3 style={{ fontSize: 16, fontWeight: 800 }}>{title}</h3><span style={{ fontSize: 10.5, color: MUTE, fontFamily: mono }}>命中率</span></div>
      <p style={{ fontSize: 11.5, color: MUTE, marginTop: 4, marginBottom: 14 }}>{sub}</p>
      {items.length === 0 ? (
        <QuietEmpty />
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 9 }}>
          {items.slice(0, 7).map((it, i) => (
            <div key={it.label} style={{ display: "grid", gridTemplateColumns: "78px 1fr 42px", gap: 10, alignItems: "center" }}>
              <span style={{ fontSize: 12, color: "#cfd3da", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }} title={it.label}>{it.label}</span>
              <span style={{ height: 8, background: "rgba(255,255,255,0.06)", borderRadius: 999, overflow: "hidden" }}><span className="c-bar" style={{ display: "block", height: "100%", width: `${Math.max(3, (it.rate / max) * 100)}%`, background: color, borderRadius: 999, animationDelay: `${i * 0.05}s` }} /></span>
              <span style={{ fontFamily: mono, fontSize: 12, fontWeight: 700, textAlign: "right" }}>{it.rate}%</span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
function navPill(): React.CSSProperties { return { border: "1.5px solid rgba(255,255,255,0.18)", borderRadius: 999, padding: "5px 14px", fontSize: 12.5, fontWeight: 600, color: "#fff", textDecoration: "none" }; }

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
  // 数值推断=互动量过阈值推断、未经人工确认(= project_perf.hits − 验证级, perf.hits 本就剔了 synthetic)。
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
    { k: "命中率", v: hitRate + "%" }, { k: "内容资产", v: comma(o.notes) }, { k: "验证级爆款", v: comma(o.baokuanReal) },
    { k: "情绪杠杆", v: comma(o.levers) }, { k: "受众维度", v: comma(o.audiences) },
    ...(v7 ? [{ k: "经验卡", v: comma(o.cards) }] : []),
  ];

  return (
    <main style={{ minHeight: "100vh", background: BG, color: "#fff", fontFamily: sans }}>
      <style dangerouslySetInnerHTML={{ __html: css }} />
      {/* sticky nav + 分区锚点 */}
      <div style={{ position: "sticky", top: 0, zIndex: 40, background: "rgba(10,10,11,0.85)", backdropFilter: "blur(8px)", borderBottom: `1px solid ${BORD}`, marginBottom: 16 }}>
        <div style={{ maxWidth: 1280, margin: "0 auto", padding: "12px 20px", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            <Link href="/" style={{ fontWeight: 800, fontSize: 17, color: "#fff", textDecoration: "none" }}>BYWOOD <span style={{ color: "#6b7280" }}>· ROC 座舱</span></Link>
            <ConsoleNav sections={[{ id: "态势", label: "态势" }, { id: "挖掘", label: "挖掘" }, { id: "战线", label: "战线" }]} />
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            {showWorkbench && <Link href="/console/workbench" data-console-navlink style={navPill()}>工作台</Link>}
            <Link href="/board" data-console-navlink style={navPill()}>数据看板</Link>
            <form action="/api/auth/logout" method="POST"><button type="submit" style={{ ...navPill(), background: "transparent", cursor: "pointer" }}>登出</button></form>
          </div>
        </div>
      </div>

      <div className="cw">
        <div className="cg">
          {!o.ok && (
            <section className="s12 ct cw-fail" role="status">
              <FailIcon />
              <span>聚合数据视图暂未响应，当前展示为安全零值占位；请稍后刷新页面核对。</span>
            </section>
          )}
          {/* ── 态势 ── */}
          <section id="态势" className="s12 cc canchor" style={{ background: SAGE, color: INKC }}>
            <div style={{ display: "flex", flexWrap: "wrap", alignItems: "flex-end", justifyContent: "space-between", gap: 24 }}>
              <div>
                <span style={{ display: "inline-flex", border: "1.5px solid rgba(0,0,0,0.4)", borderRadius: 999, padding: "6px 14px", fontSize: 12.5, fontWeight: 600 }}>态势 · 飞轮总览 · RESTRICTED</span>
                <div style={{ fontWeight: 800, letterSpacing: "-0.045em", lineHeight: 0.86, fontSize: "clamp(46px,7vw,104px)", marginTop: 16 }}><CountUp value={o.impressions} format="cn" /></div>
                <div style={{ fontSize: 13, fontWeight: 600, opacity: 0.6, marginTop: 6 }}>累计内容曝光 · {o.projects} 条战线</div>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(96px,1fr))", gap: "16px 22px", maxWidth: 520 }}>
                {vitals.map((v) => <div key={v.k}><div style={{ fontSize: "clamp(22px,2.2vw,32px)", fontWeight: 800, letterSpacing: "-0.02em" }}>{v.v}</div><div style={{ fontFamily: mono, fontSize: 10.5, opacity: 0.55, marginTop: 4 }}>{v.k}</div></div>)}
              </div>
            </div>
          </section>
          <section className="s12 ct" style={{ padding: "18px 22px" }}><LiveMonitor ports={livePorts} annotated={pulse?.annotated_n ?? o.essence} notes={o.notes} online={onlinePorts} total={portsTotal} live={false} labels={MONITOR_LABELS} /></section>

          {/* ── 挖掘 ── */}
          <div id="挖掘" className="s12 canchor" style={{ height: 0 }} />
          {byUse && byEff && byUse.lever !== byEff.lever && (
            <section className="s12 cc" style={{ background: CORAL, color: INKC }}>
              <span style={{ display: "inline-flex", border: "1.5px solid rgba(0,0,0,0.4)", borderRadius: 999, padding: "6px 14px", fontSize: 12.5, fontWeight: 600, alignSelf: "flex-start" }}>核心洞察 · WHY IT HITS</span>
              <p style={{ fontSize: "clamp(18px,2.2vw,28px)", fontWeight: 700, lineHeight: 1.4, marginTop: 16, maxWidth: 980 }}>最常用的「{byUse.lever}」用了 <b>{comma(byUse.n)}</b> 篇,命中仅 <b>{byUse.hit_rate}%</b>;而「{byEff.lever}」命中 <b>{byEff.hit_rate}%</b> —— 你投得最多的,往往不是最有效的。</p>
            </section>
          )}
          {/* 副标题只说排序和口径, 不写死结论 (W-64: 爆是含我方铺评的评论线, 跨项目合计会混进稿件角色的差异) */}
          <HitList className="s6" title="情绪杠杆 · 命中率" sub="按命中率排序 · n≥5 · 跨项目合计" color={CORAL} items={leverPerf.map((l) => ({ label: l.lever, n: l.n, rate: l.hit_rate }))} />
          <HitList className="s6" title="人性原型 · 命中率" sub="按命中率排序 · n≥5 · 跨项目合计" color={LAV} items={archetypes.map((a) => ({ label: a.archetype, n: a.n, rate: a.hit_rate }))} />
          <HitList className="s4" title="受众 · 命中率" sub="按命中率排序 · n≥10 · 跨项目合计" color={OLIVE} items={audience.map((a) => ({ label: a.audience, n: a.n, rate: a.hit_rate }))} />
          <HitList className="s4" title="内容形态 · 命中率" sub="按命中率排序 · n≥10 · 跨项目合计" color={LIME} items={formats.map((f) => ({ label: f.fmt, n: f.n, rate: f.hit_rate }))} />
          {reach && (
            <section className="s4 ct">
              <h3 style={{ fontSize: 16, fontWeight: 800 }}>触达集中度</h3><p style={{ fontSize: 11.5, color: MUTE, marginTop: 4 }}>爆款即一切 · 二八之上</p>
              <div style={{ display: "flex", alignItems: "baseline", gap: 8, marginTop: 14 }}><span style={{ fontSize: "clamp(34px,4vw,52px)", fontWeight: 800, color: CORAL, letterSpacing: "-0.03em" }}>{reach.hit_reach_share}%</span><span style={{ fontSize: 12, color: MUTE }}>的触达<br />来自 {reach.hit_note_pct}% 爆款</span></div>
              <div style={{ marginTop: 14, display: "flex", flexDirection: "column", gap: 8 }}>
                {[{ l: "Top 1% 内容", v: reach.top1_share }, { l: "Top 5% 内容", v: reach.top5_share }, { l: `爆+大爆 ${reach.hit_note_pct}%`, v: reach.hit_reach_share }].map((r) => (
                  <div key={r.l} style={{ display: "grid", gridTemplateColumns: "92px 1fr 42px", gap: 8, alignItems: "center" }}><span style={{ fontSize: 11, color: "#cfd3da" }}>{r.l}</span><span style={{ height: 8, background: "rgba(255,255,255,0.06)", borderRadius: 999 }}><span style={{ display: "block", height: "100%", width: `${Math.min(100, r.v)}%`, background: CORAL, borderRadius: 999 }} /></span><span style={{ fontFamily: mono, fontSize: 12, fontWeight: 700, textAlign: "right" }}>{r.v}%</span></div>
                ))}
              </div>
            </section>
          )}
          <p className="s12" style={{ fontSize: 11, color: MUTE, fontFamily: mono, margin: "-4px 2px 0" }}>口径:爆 = 最终评论过线,含我方铺评;跨项目合计,未分稿件角色 (W-64)。命中率高只说明更容易过评论线。</p>
          {/* 共振矩阵 */}
          <section className="s8 ct">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}><h3 style={{ fontSize: 16, fontWeight: 800 }}>策略 × 受众 · 共振矩阵</h3><span style={{ fontSize: 10.5, color: MUTE, fontFamily: mono }}>深 = 该组合内容多</span></div>
            {levOrder.length === 0 || audOrder.length === 0 ? (
              <QuietEmpty />
            ) : (
              <div style={{ overflowX: "auto", marginTop: 14 }}>
                <div className="mgrid" style={{ minWidth: 460, gridTemplateColumns: `92px repeat(${audOrder.length},1fr)` }}>
                  <div className="mrow">
                    <span />
                    {audOrder.map((a, j) => <span key={a} className="mcol" data-col={j} title={a}>{a}</span>)}
                  </div>
                  {levOrder.map((lev, i) => (
                    <Cells key={lev} lev={lev} idx={i} audOrder={audOrder} mIdx={mIdx} mMax={mMax} />
                  ))}
                </div>
              </div>
            )}
          </section>
          {/* 效价 × 强度 */}
          <section className="s4 ct">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}><h3 style={{ fontSize: 16, fontWeight: 800 }}>效价 × 强度</h3><span style={{ fontSize: 10.5, color: MUTE, fontFamily: mono }}>命中率</span></div>
            {valOrder.length === 0 || intOrder.length === 0 ? (
              <QuietEmpty />
            ) : (
              <div style={{ display: "grid", gridTemplateColumns: `64px repeat(${intOrder.length},1fr)`, gap: 5, marginTop: 14 }}>
                <span />
                {intOrder.map((it) => <span key={it} style={{ fontSize: 10, color: MUTE, textAlign: "center" }}>{INT[it] ?? it}</span>)}
                {valOrder.map((va) => (
                  <Fragmentish key={va} va={va} intOrder={intOrder} vIdx={vIdx} vMax={vMax} />
                ))}
              </div>
            )}
          </section>
          {/* 意图 + tier 漏斗 */}
          <section className="s6 ct">
            <h3 style={{ fontSize: 16, fontWeight: 800 }}>意图分野</h3><p style={{ fontSize: 11.5, color: MUTE, marginTop: 4, marginBottom: 14 }}>按篇数排序 · 跨项目合计 · 未分稿件角色 (W-64)</p>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {intent.map((it) => (
                <div key={it.intent} style={{ display: "grid", gridTemplateColumns: "84px 1fr 74px", gap: 10, alignItems: "center" }}><span style={{ fontSize: 13, color: "#cfd3da" }}>{it.intent === "traffic" ? "种草 traffic" : it.intent === "conversion" ? "转化 conversion" : it.intent}</span><span style={{ height: 10, background: "rgba(255,255,255,0.06)", borderRadius: 999 }}><span style={{ display: "block", height: "100%", width: `${Math.max(2, Math.min(100, it.hit_rate * 8))}%`, background: LIME, borderRadius: 999 }} /></span><span style={{ fontFamily: mono, fontSize: 11.5, textAlign: "right" }}>{it.hit_rate}% · {comma(it.n)}</span></div>
              ))}
            </div>
          </section>
          <section className="s6 ct">
            <h3 style={{ fontSize: 16, fontWeight: 800 }}>爆款漏斗 · tier</h3><p style={{ fontSize: 11.5, color: MUTE, marginTop: 4, marginBottom: 14 }}>层级越高,读完率/互动率/篇均曝光越高</p>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {funnel.map((f) => (
                <div key={f.tier} style={{ display: "grid", gridTemplateColumns: "60px 1fr 90px", gap: 10, alignItems: "center" }}><span style={{ fontSize: 13, color: "#cfd3da" }}>{f.tier}</span><span style={{ fontFamily: mono, fontSize: 11, color: MUTE }}>读完 {f.read_rate}% · 互动 {f.inter_rate}%</span><span style={{ fontFamily: mono, fontSize: 12, color: CORAL, textAlign: "right" }}>{cnNum(f.avg_imp)}</span></div>
              ))}
            </div>
          </section>

          {/* ── 战线 ── */}
          <div id="战线" className="s12 canchor" style={{ height: 0 }} />
          <div className="s12" style={{ fontSize: 11.5, color: MUTE, fontFamily: mono, lineHeight: 1.5 }}>
            战线 · 真实项目代号(对内明示)。<b style={{ color: "#cfd3da" }}>验证级爆款</b> = 运营在飞书人工标「爆贴/大爆」(状态字段,已剔伪爆贴);
            <b style={{ color: "#cfd3da" }}>数值推断</b> = 互动量过阈值的推断,<b style={{ color: "#cfd3da" }}>未经人工确认</b>,不进飞轮、不对外。
          </div>
          {projectPerf.map((p, i) => {
            const verified = verifiedOf.get(p.project_id) ?? 0;
            const inferred = Math.max(0, p.hits - verified);
            return (
              <section key={p.project_id} className="s3 cc" style={{ background: FRONT[i % FRONT.length], color: INKC, justifyContent: "space-between", minHeight: 150 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}><span style={{ fontSize: 13, fontWeight: 700 }}>{flabel(p.project_id)}</span><span style={{ fontSize: 11, opacity: 0.6, whiteSpace: "nowrap" }}>{p.category}</span></div>
                <div style={{ marginTop: 12 }}>
                  <div style={{ fontSize: "clamp(30px,3vw,44px)", fontWeight: 800, letterSpacing: "-0.03em", lineHeight: 0.9 }}>{comma(verified)}</div>
                  <div style={{ fontSize: 12, fontWeight: 600, opacity: 0.6, marginTop: 3 }}>验证级爆款 · 人工确认</div>
                  <div style={{ fontSize: 11, fontWeight: 600, opacity: 0.55, marginTop: 5 }}>{inferred > 0 ? `+${comma(inferred)} 数值推断` : "无数值推断"} · 命中 {p.hit_rate}%</div>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, fontWeight: 600, marginTop: 12 }}><span>{comma(p.notes)} 资产</span><span>{cnNum(p.total_imp)} 曝光</span></div>
              </section>
            );
          })}
        </div>
        {/* 收回公开钥匙的读权限之前, 先在这里看到「只读角色」(L-21) */}
        <div style={{ marginTop: 18, fontSize: 11, color: MUTE, fontFamily: mono }}>读库身份 · {usesConsoleRole() ? "只读角色" : "公开钥匙"}</div>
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
        return <span key={a} className="mcell" data-row={idx} data-col={j} title={`${lev} × ${a}: ${n}`} style={{ aspectRatio: "1", borderRadius: 8, background: n === 0 ? "rgba(255,255,255,0.03)" : `rgba(242,84,45,${(0.12 + r * 0.8).toFixed(2)})`, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 9.5, fontWeight: 700, color: r > 0.5 ? "#0E0E0E" : "#cfd3da" }}>{n || ""}</span>;
      })}
    </div>
  );
}
function Fragmentish({ va, intOrder, vIdx, vMax }: { va: string; intOrder: string[]; vIdx: Map<string, { hit_rate: number; n: number }>; vMax: number }) {
  return (
    <>
      <span style={{ fontSize: 11, color: "#cfd3da", display: "flex", alignItems: "center" }}>{VAL[va] ?? va}</span>
      {intOrder.map((it) => {
        const cell = vIdx.get(`${va}|${it}`);
        const rate = cell?.hit_rate ?? 0;
        const r = rate / vMax;
        return <span key={it} title={`${VAL[va] ?? va} · ${INT[it] ?? it}: ${rate}%`} style={{ aspectRatio: "1.4", borderRadius: 8, background: rate === 0 ? "rgba(255,255,255,0.03)" : `rgba(242,84,45,${(0.12 + r * 0.8).toFixed(2)})`, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 11, fontWeight: 700, color: r > 0.5 ? "#0E0E0E" : "#cfd3da" }}>{rate ? rate + "%" : ""}</span>;
      })}
    </>
  );
}
