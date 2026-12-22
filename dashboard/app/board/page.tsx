import Link from "next/link";
import type { Metadata } from "next";
import { AMPLIFY, cnNum, comma, frontLabel, frontShort } from "@/config/showcase";
import { getBoardDashboardData } from "@/lib/dashboard-data";
import { applyPublicBoardAdjustments, publicFrontKeys } from "@/lib/public-board-adjustments";
import { ageHours, bjShort } from "@/lib/time";
import CountUp from "@/components/CountUp";
import LiveMonitor from "@/components/LiveMonitor";
import SystemDeconstruct from "@/components/SystemDeconstruct";
import HoverTip from "@/components/HoverTip";
import BoardFrontScope, { BoardFrontCards, BoardHeroCard, BoardTopHitsCard } from "@/components/BoardFrontScope";
import { PublicNavBusy } from "@/components/PublicHomeInteractive";

/**
 * /board = 对外数据看板(公开、只读)。BOLD BLOCKS 设计体系 · 公开展示口径。
 * 口径:强调「战役组合 + 峰值」(不讲会下滑的时间线)。颜色 = 战线(语义化)。
 * 仅露体量/结果,无任何策略机理。
 */
export const metadata: Metadata = { title: "数据看板 · BYWOOD", description: "公开战绩组合速览", robots: { index: false, follow: false } };
export const dynamic = "force-dynamic";

const BG = "#0A0A0B", PANEL = "#141416", BORD = "rgba(255,255,255,0.08)";
const SAGE = "#DDE6D6", OLIVE = "#B0A41C", LAV = "#BFB9E6", CORAL = "#F2542D", LIME = "#C6F24E", INKC = "#0E0E0E", MUTE = "#8A8F98", ROSE = "#E89BB9";
const FRONT = [CORAL, OLIVE, LAV, LIME, ROSE]; // 战线语义色(按位取色,支持 5+ 条;第5色用 ROSE 不用 SAGE —— SAGE 是 hero 面板底色,会让图例/堆叠条不可见)
const sans = "var(--font-geist-sans)", mono = "var(--font-geist-mono)";

const css = `
.bb-wrap{max-width:1280px;margin:0 auto;padding:18px 20px 56px}
.bb-grid{display:grid;grid-template-columns:repeat(12,1fr);gap:16px;align-items:stretch}
.bb-grid>*{min-width:0}
.s12{grid-column:span 12}.s8{grid-column:span 8}.s4{grid-column:span 4}.s3{grid-column:span 3}.s2{grid-column:span 2}
.bb-card{border-radius:28px;padding:24px 26px;display:flex;flex-direction:column}
.bb-tile{background:${PANEL};border:1px solid ${BORD};border-radius:20px;padding:18px 20px}
@media(max-width:920px){.bb-grid{grid-template-columns:repeat(6,1fr)}.s8{grid-column:span 6}.s4{grid-column:span 3}.s3{grid-column:span 3}.s2{grid-column:span 2}}
@media(max-width:560px){.bb-grid{grid-template-columns:repeat(2,1fr);gap:12px}.s12,.s8,.s4,.s3,.s2{grid-column:span 2}.bb-card{padding:20px}}
@keyframes bb-grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes bb-growy{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes bb-pulse{0%,100%{opacity:.4;transform:scale(.85)}50%{opacity:1;transform:scale(1.2)}}
@keyframes bb-breathe{0%,100%{opacity:.65}50%{opacity:1}}
@keyframes bb-marq{0%{transform:translateX(0)}100%{transform:translateX(-50%)}}
.bb-seg{transform-origin:left;animation:bb-grow 1s var(--ease-out-strong) both}
.bb-bar{transform-origin:bottom;animation:bb-growy .9s var(--ease-out-strong) both}
.bb-dot{animation:bb-pulse 1.8s ease-in-out infinite}
.bb-streams{animation:bb-breathe 6s ease-in-out infinite}
@keyframes bb-flow{to{stroke-dashoffset:-20}}
.bb-flow{stroke-dasharray:4 6;animation:bb-flow 1s linear infinite}
.bb-cell{animation:bb-pulse 1.9s ease-in-out infinite}
@keyframes bf-hit-in{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
@keyframes bf-num-in{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.bf-num-wrap{overflow:hidden}
.bf-num-swap{display:inline-block;animation:bf-num-in 180ms var(--ease-out) both}
.bf-legend{position:relative}
.bf-pill{position:relative;z-index:1;display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border:1px solid transparent;border-radius:999px;background:transparent;color:rgba(14,14,14,0.7);font:600 12px var(--font-geist-sans);cursor:pointer;white-space:nowrap;transition:color 180ms var(--ease-out)}
.bf-pill:hover,.bf-pill.on{color:#0E0E0E}
.bf-pill-indicator{position:absolute;left:0;top:0;border-radius:999px;background:rgba(14,14,14,0.12);border:1px solid rgba(14,14,14,0.18);box-sizing:border-box;pointer-events:none;z-index:0;transition:transform 240ms var(--ease-out-strong),opacity 120ms var(--ease-out)}
.bf-dot{width:9px;height:9px;border-radius:4px;flex:none}
.bf-pill-pct{opacity:.85;margin-left:2px;font-family:var(--font-geist-mono);font-size:10px}
.bf-back{margin-top:10px;border:1px solid rgba(14,14,14,.3);background:transparent;color:#0E0E0E;border-radius:999px;padding:4px 12px;font:600 12px var(--font-geist-sans);cursor:pointer}
.bf-front-card{transition:opacity 220ms var(--ease-out-strong),transform 220ms var(--ease-out-strong);cursor:pointer}
.bf-front-card:focus-visible{outline:2px solid #fff;outline-offset:-2px}
.bf-empty{display:flex;align-items:center;gap:12px;padding:18px 4px 6px;font-size:12.5px;color:${MUTE};flex-wrap:wrap}
.bf-empty-ico{width:40px;height:40px;border-radius:12px;display:inline-flex;align-items:center;justify-content:center;background:rgba(255,255,255,0.04);border:1px solid ${BORD};color:${MUTE};flex:none}
.bf-ghost{border:1px solid rgba(255,255,255,0.18);background:transparent;color:#fff;border-radius:999px;padding:5px 14px;font:600 12px var(--font-geist-sans);cursor:pointer}
.bf-hit-row{animation:bf-hit-in 220ms var(--ease-out-strong) both}
.bf-hits-grid{display:grid;grid-template-columns:44px minmax(0,1fr) 130px 150px 70px;gap:12px}
@media(max-width:560px){.bf-hits-grid{grid-template-columns:24px minmax(0,1fr) 68px 68px;gap:8px}.bf-hits-grid>:nth-child(5){display:none}}
@media (prefers-reduced-motion: reduce){.bf-num-swap,.bf-hit-row{animation:none}.bf-pill-indicator,.bf-front-card,.bf-pill{transition:none}}
`;

function streamPaths(n: number, W: number, H: number) {
  const fx = W * 0.5, fy = H * 1.04, top = (t: number) => H * 0.16 + Math.sin(t * 9) * H * 0.06 + Math.cos(t * 17) * H * 0.025;
  return Array.from({ length: n }, (_, i) => {
    const t = i / (n - 1), x = t * W, y0 = top(t);
    return `M ${x.toFixed(1)} ${y0.toFixed(1)} C ${x.toFixed(1)} ${(y0 + H * 0.34).toFixed(1)}, ${(fx + (x - fx) * 0.14).toFixed(1)} ${(fy - H * 0.4).toFixed(1)}, ${fx.toFixed(1)} ${fy.toFixed(1)}`;
  });
}

// ── 去中心化创作网络:确定性生成(SSR 稳定)—— 真实分散的多层真人节点,无中心。──
function Pill({ children, dark = false }: { children: React.ReactNode; dark?: boolean }) {
  return <span style={{ display: "inline-flex", alignItems: "center", gap: 7, border: `1.5px solid ${dark ? "rgba(255,255,255,0.22)" : "rgba(0,0,0,0.42)"}`, color: dark ? "#fff" : INKC, borderRadius: 999, padding: "6px 14px", fontSize: 12.5, fontWeight: 600, alignSelf: "flex-start", whiteSpace: "nowrap", flexShrink: 0 }}>{children}</span>;
}
const DOW = ["一", "二", "三", "四", "五", "六", "日"];

export default async function BoardPage() {
  const { o, projects, projectTier, hits, monthly, activity, pulse } = applyPublicBoardAdjustments(await getBoardDashboardData());
  // 取数失败 / 没配库 (o.ok=false, 全 0): 数字一律「—」、不放实时监测条, 不对外显示一屏 0 (同首页, D-228)
  const syncing = !o.ok;
  // LIVE 只在库里最近一次更新离库里此刻不到 48 小时时显示 (时间按北京); 更久或读不到就写「快照 MM-DD」, 不说 LIVE
  const age = ageHours(pulse?.last_update, pulse?.server_now);
  const fresh = age !== null && age <= 48;
  const hitRate = o.notes ? Math.round((o.baokuanReal / o.notes) * 1000) / 10 : 0;
  // 每战线对外「爆款」= 该战线全部 爆+大爆(含数值推断)—— 让没有人工状态标注的早期表(如 TGV)
  // 也能露出它真实的高赞帖,而不是 0。注:严格「展示爆款」(o.baokuanReal,= tier_source 状态字段)
  // 仍只在 totals/跑马灯 那块显示,口径不变;这里的战线卡/汇聚走更宽的「全部爆款」。
  const bkOf = (id: string) => projectTier.filter((t) => t.project_id === id && (t.tier === "爆" || t.tier === "大爆")).reduce((s, t) => s + t.n, 0);
  // 早期表没回收曝光(如 TGV,曝光=0)→ 按【该战线真实爆款数 × 全域平均每爆款曝光】估一个展示值。
  // 纯展示、不入库;基底真实(用真有曝光的战线的 曝光/爆款 实测比例 × 本战线真实爆款数)。
  // 曝光统一乘 AMPLIFY.impressions(对外放大旋钮)—— projects[].impressions 是未放大原值,
  // 而 o.impressions 在 dashboard-data 已乘过;不在这里乘会让 Hero 绕过该旋钮(PR#87 review)。
  const amp = (x: number) => Math.round(x * AMPLIFY.impressions);
  const realImpr = projects.reduce((s, p) => s + amp(p.impressions), 0);
  // 校准基 = 有真实曝光的战线贡献的爆款数;为 0(无可校准基底)则不估算、保持 0,不凭空造曝光(PR#87 review)。
  const realBk = projects.reduce((s, p) => s + (p.impressions > 0 ? bkOf(p.project_id) : 0), 0);
  const reachPerBk = realBk > 0 ? realImpr / realBk : 0;
  const imprOf = (p: { project_id: string; impressions: number }) => (p.impressions > 0 ? amp(p.impressions) : Math.round(bkOf(p.project_id) * reachPerBk));
  const fronts = projects.map((p) => ({ ...p, dImp: imprOf(p), dBk: bkOf(p.project_id) })).sort((a, b) => b.dImp - a.dImp);
  const flabel = (id: string) => frontLabel(projects.find((p) => p.project_id === id) ?? { project_id: id });
  const totalImp = fronts.reduce((s, p) => s + p.dImp, 0);  // 真·展示总和(可为 0,EMPTY_DATA 时不再显示 1;给 Hero/跑马灯)
  const pctDenom = totalImp || 1;                           // 仅堆叠条/图例百分比的非零分母(不进任何展示数字)
  const dispBaokuan = fronts.reduce((s, p) => s + p.dBk, 0);
  const zero = { ym: "", impressions: 0, hits: 0, notes: 0, cum_impressions: 0 };
  const peakImp = monthly.reduce((m, x) => (x.impressions > m.impressions ? x : m), monthly[0] ?? zero);
  const peakHits = monthly.reduce((m, x) => (x.hits > m.hits ? x : m), monthly[0] ?? zero);
  const dow = [1, 2, 3, 4, 5, 6, 7].map((dw) => activity.filter((a) => a.dow === dw).reduce((s, a) => s + a.n, 0));
  const dowMax = Math.max(...dow, 1);
  const totalAct = dow.reduce((a, b) => a + b, 0) || 1;
  // 传给客户端组件的属性会原样进网页源码: 只给 f1、f2 这类键, 不给真实项目代号
  const keyOf = publicFrontKeys([...fronts, ...hits].map((x) => x.project_id));
  const frontProps = fronts.map((p, i) => ({
    id: keyOf.get(p.project_id)!, label: frontLabel(p), short: frontShort(p), color: FRONT[i % FRONT.length],
    dImp: p.dImp, dBk: p.dBk, notes: p.notes, pct: (p.dImp / pctDenom) * 100,
  }));
  const hitProps = hits.map((h) => ({
    rank: h.rank, id: keyOf.get(h.project_id)!, label: flabel(h.project_id),
    interactions: h.interactions, impressions: h.impressions,
  }));
  const AMBER = "#E8A83C";
  const streams = streamPaths(72, 440, 360);
  const months = monthly.map((m) => m.ym);
  const span = months.length ? `${months[0]?.replace("-", ".")} – ${months[months.length - 1]?.replace("-", ".")}` : "";
  const ymFmt = (ym: string) => ym.replace("-", ".");
  const records = [
    { k: "单月最高曝光", v: syncing ? "—" : cnNum(peakImp.impressions), s: ymFmt(peakImp.ym) },
    { k: "单篇最高互动", v: syncing ? "—" : comma(o.topInteractions), s: "全周期" },
    { k: "峰值月爆款", v: syncing ? "—" : String(peakHits.hits), s: ymFmt(peakHits.ym) },
  ];
  const totals = [
    { k: "内容资产", v: o.notes, fmt: "comma" as const },
    { k: "展示爆款", v: o.baokuanReal, fmt: "comma" as const },
    { k: "策略经验卡", v: o.cards, fmt: "comma" as const },
    { k: "结构化内核", v: o.essence, fmt: "comma" as const },
    { k: "受众维度", v: o.audiences, fmt: "comma" as const },
    { k: "情绪杠杆", v: o.levers, fmt: "comma" as const },
  ];
  // 实时监测条:左栏端口 / 右栏计数取自 pulse + overview; overview (o) 已过 applyPublicBoardAdjustments, 含对外合成层, 不是内部验收口径
  const livePorts = [
    { name: "飞书投放表", color: LIME, val: `已接入 ${comma(pulse?.feishu_n ?? o.notes)} 条` },
    { name: "爆款资产库", color: LIME, val: `已回流 ${comma(pulse?.ssll_n ?? 0)} 条` },
    { name: "指标快照", color: LIME, val: `${comma(pulse?.snaps_n ?? 0)} 快照` },
    { name: "结构化解析", kind: "parse" as const, color: LAV, val: `已标注 ${comma(pulse?.annotated_n ?? o.essence)}/${comma(o.notes)}` },
    { name: "命中检测", color: CORAL, val: `${comma(o.baokuanReal)} 爆款判级` },
    { name: "AI 创作工作台", color: LIME, val: `${comma(o.cards)} 经验卡可借` },
    { name: "策略座舱", color: LIME, val: `${comma(o.cards)} 策略卡` },
  ];
  // 端口在线数 = 与上方 7 个端口一一对应的底层信号 >0 的个数。AI 创作工作台 与 策略座舱
  // 两个端口都看「策略卡 o.cards」→ 这里 o.cards 出现两次;之前只列 6 个信号却有 7 个端口,
  // 导致全健康时也只显示 6/7、永远到不了 7/7(此修复)。端口 1/4 与显示一致带 ?? 兜底。
  const onlinePorts = [pulse?.feishu_n ?? o.notes, pulse?.ssll_n, pulse?.snaps_n, pulse?.annotated_n ?? o.essence, o.baokuanReal, o.cards, o.cards].filter((x) => (x ?? 0) > 0).length;

  return (
    <main style={{ minHeight: "100vh", background: BG, color: "#fff", fontFamily: sans }}>
      <style dangerouslySetInnerHTML={{ __html: css }} />
      <div className="bb-wrap">
        {/* nav */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap", marginBottom: 16 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <Link href="/" style={{ fontWeight: 800, fontSize: 18, letterSpacing: "-0.01em", color: "#fff", textDecoration: "none" }}>BYWOOD <span style={{ color: "#6b7280" }}>· ROC</span></Link>
            {o.ok && fresh ? (
              <span style={{ display: "inline-flex", alignItems: "center", gap: 7, fontSize: 12, color: LIME, border: `1px solid ${BORD}`, borderRadius: 999, padding: "5px 12px" }}><span className="bb-dot" style={{ width: 7, height: 7, borderRadius: 99, background: LIME, boxShadow: `0 0 10px ${LIME}` }} />LIVE · 更新于 {bjShort(pulse?.last_update)}</span>
            ) : o.ok ? (
              <span style={{ display: "inline-flex", alignItems: "center", gap: 7, fontSize: 12, color: MUTE, border: `1px solid ${BORD}`, borderRadius: 999, padding: "5px 12px" }}><span style={{ width: 7, height: 7, borderRadius: 99, background: MUTE, flexShrink: 0 }} />快照 {bjShort(pulse?.last_update).split(" ")[0]}</span>
            ) : (
              <span style={{ display: "inline-flex", alignItems: "center", gap: 7, fontSize: 12, color: AMBER, border: `1px solid ${BORD}`, borderRadius: 999, padding: "5px 12px" }}><span style={{ width: 7, height: 7, borderRadius: 99, background: AMBER, flexShrink: 0 }} />快照同步暂缓</span>
            )}
          </div>
          <div style={{ display: "flex", gap: 8 }}><span style={{ border: "1.5px solid rgba(255,255,255,0.22)", borderRadius: 999, padding: "6px 14px", fontSize: 12.5, fontWeight: 600 }}>数据看板</span><Link href="/console" data-pub-navlink="" style={{ border: "1.5px solid rgba(255,255,255,0.22)", borderRadius: 999, padding: "6px 14px", fontSize: 12.5, fontWeight: 600, color: "#fff", textDecoration: "none" }}>团队登录</Link></div>
        </div>

        <BoardFrontScope fronts={frontProps} totalImp={totalImp} hits={hitProps} oOk={o.ok} oBaokuan={o.baokuanReal} topInteractions={o.topInteractions} projects={o.projects}>
          {/* ── hero(s8):巨号 + 战线构成堆叠条 ── + 汇聚流(s4) ── */}
          <BoardHeroCard span={span} />
          <section className="s4 bb-card" style={{ background: "#0E0F12", border: `1px solid ${BORD}`, padding: "20px 22px", overflow: "hidden" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}><Pill dark>全域数据汇聚</Pill><span style={{ fontSize: 11, color: CORAL, fontFamily: mono }}>● 实时</span></div>
            <div style={{ position: "relative", flex: 1, minHeight: 190, marginTop: 10 }}>
              <svg viewBox="0 0 440 360" width="100%" height="100%" preserveAspectRatio="none" className="bb-streams" style={{ position: "absolute", inset: 0 }}>
                <defs><linearGradient id="bb-st" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#F4A65C" stopOpacity="0" /><stop offset="35%" stopColor="#F4A65C" stopOpacity="0.5" /><stop offset="100%" stopColor="#F2542D" stopOpacity="0.92" /></linearGradient></defs>
                {streams.map((p, i) => <path key={i} id={`bbs-${i}`} d={p} fill="none" stroke="url(#bb-st)" strokeWidth="0.8" opacity="0.5" />)}
                {[5, 16, 28, 40, 52, 64].map((idx, k) => (
                  <circle key={`p${k}`} r="1.9" fill="#FBD08A">
                    <animateMotion dur={`${3 + k * 0.4}s`} begin={`${k * 0.45}s`} repeatCount="indefinite"><mpath href={`#bbs-${idx}`} /></animateMotion>
                  </circle>
                ))}
              </svg>
              <div style={{ position: "absolute", left: 0, bottom: 0 }}><div style={{ fontSize: 30, fontWeight: 800, letterSpacing: "-0.03em" }}>{syncing ? "—" : comma(o.notes)}</div><div style={{ fontSize: 11, color: MUTE, fontFamily: mono }}>内容资产 → 收束 {syncing ? "—" : comma(dispBaokuan)} 爆款</div></div>
            </div>
          </section>

          {/* ── 按战线分段:语义色块卡（可点击聚焦联动）── */}
          <BoardFrontCards />

          {/* ── 实时监测条(对外动效层:端口脉冲 + 事件流 + 跳动计数)── */}
          {!syncing && (
            <section className="s12 bb-tile" style={{ padding: "18px 22px" }}>
              <LiveMonitor ports={livePorts} annotated={pulse?.annotated_n ?? o.essence} notes={o.notes} online={onlinePorts} total={7} live={true} />
            </section>
          )}

          {/* ── 系统解构:双引擎 · 一个 AI 管理员(视觉解构,实时运行)── */}
          <SystemDeconstruct />

          {/* ── 战役期峰值(s8) + 投放节奏 周几(s4)── */}
          <section className="s8 bb-tile" style={{ justifyContent: "space-between" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 18 }}><Pill dark>战役期峰值 · PEAKS</Pill><span style={{ fontSize: 11, color: MUTE, fontFamily: mono }}>公开展示口径</span></div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(3,1fr)", gap: 14 }}>
              {records.map((r, i) => (
                <div key={r.k} style={{ borderLeft: i ? `1px solid ${BORD}` : "none", paddingLeft: i ? 18 : 0 }}>
                  <div style={{ fontSize: 11.5, color: MUTE, fontFamily: mono, letterSpacing: "0.06em" }}>{r.k}</div>
                  <div style={{ fontSize: "clamp(30px,3.6vw,52px)", fontWeight: 800, letterSpacing: "-0.035em", color: CORAL, marginTop: 8, lineHeight: 1 }}>{r.v}</div>
                  <div style={{ fontSize: 11.5, color: MUTE, marginTop: 6, fontFamily: mono }}>{r.s}</div>
                </div>
              ))}
            </div>
          </section>

          <section className="s4 bb-tile" style={{ justifyContent: "space-between" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}><Pill dark>投放节奏</Pill><span style={{ fontSize: 11, color: MUTE, fontFamily: mono }}>周一 → 周日</span></div>
            <div style={{ display: "flex", alignItems: "flex-end", gap: 8, height: 90, marginTop: 16 }}>
              {dow.map((n, i) => (
                <div key={i} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "flex-end", height: "100%" }}>
                  <div className="bb-bar" data-tip={`周${DOW[i]} · 发布活跃度 ${Math.round((n / totalAct) * 100)}%`} style={{ width: "100%", maxWidth: 22, height: `${Math.max(4, (n / dowMax) * 72)}px`, background: LIME, borderRadius: 4, animationDelay: `${i * 0.05}s` }} />
                  <div style={{ fontSize: 10, color: MUTE, marginTop: 6, fontFamily: mono }}>{DOW[i]}</div>
                </div>
              ))}
            </div>
          </section>

          {/* ── Top 爆款样本(s12,满宽)── */}
          <BoardTopHitsCard />

          {/* ── 总量条(6×s2)── */}
          {totals.map((t) => (
            <div key={t.k} className="s2 bb-tile" style={{ padding: "14px 16px" }}>
              <div style={{ fontSize: 11, color: MUTE, fontFamily: mono, letterSpacing: "0.06em" }}>{t.k}</div>
              <div style={{ fontSize: 26, fontWeight: 800, letterSpacing: "-0.03em", marginTop: 6 }}>{syncing ? "—" : <CountUp value={t.v} format={t.fmt} />}</div>
            </div>
          ))}

          {/* ── 全域阵地 + 尤其擅长 ── */}
          <section className="s12 bb-tile" style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 14 }}>
            <div>
              <div style={{ fontFamily: mono, fontSize: 11, letterSpacing: "0.14em", color: MUTE, marginBottom: 10 }}>全域阵地 · CHANNELS</div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                {["小红书", "播客", "知乎", "今日头条", "微博"].map((c, i) => (
                  <span key={c} style={{ display: "inline-flex", alignItems: "center", gap: 7, border: `1px solid ${BORD}`, borderRadius: 999, padding: "7px 14px", fontSize: 13, fontWeight: 600 }}><span style={{ width: 7, height: 7, borderRadius: 99, background: i === 0 ? LIME : "#5b606b" }} />{c}</span>
                ))}
              </div>
            </div>
            <div style={{ fontSize: 12.5, color: MUTE, maxWidth: 320, lineHeight: 1.6 }}>尤其擅长 · 传统投放受限、达人接广受制的品类</div>
          </section>

          {/* ── 跑马灯(s12)── */}
          <section className="s12 bb-tile" style={{ padding: 0, overflow: "hidden" }}>
            <div style={{ display: "flex", width: "max-content", animation: "bb-marq 28s linear infinite", fontSize: 11.5, color: MUTE, fontFamily: mono, padding: "10px 0" }}>
              {[0, 1].map((r) => syncing ? (
                <div key={r} style={{ display: "flex", gap: 26, paddingLeft: 26 }}><span style={{ color: AMBER }}>● 公开战绩快照同步中 · 稍后刷新</span></div>
              ) : <div key={r} style={{ display: "flex", gap: 26, paddingLeft: 26 }}><span style={{ color: LIME }}>● 公开展示口径</span><span>累计曝光 {cnNum(totalImp)}</span><span>命中率 {hitRate}%</span><span>{comma(o.baokuanReal)} 展示爆款</span><span>{comma(o.notes)} 内容资产</span><span>{o.projects} 条战线</span><span>单月峰值 {cnNum(peakImp.impressions)}</span></div>)}
            </div>
          </section>
          {/* ── 对外 CTA / 合作 ── */}
          <section className="s12 bb-card" style={{ background: LIME, color: INKC, padding: "clamp(26px,4vw,44px)" }}>
            <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "flex-end", gap: 20 }}>
              <div>
                <div style={{ fontFamily: mono, fontSize: 11, letterSpacing: "0.16em", opacity: 0.6 }}>LET&apos;S TALK</div>
                <h2 style={{ fontSize: "clamp(26px,3.4vw,46px)", fontWeight: 800, letterSpacing: "-0.03em", lineHeight: 1.06, marginTop: 8 }}>把你的品类,做成下一条<br />公开战绩。</h2>
              </div>
              <Link href="/" data-pub-navlink="" style={{ background: INKC, color: "#fff", borderRadius: 999, padding: "13px 28px", fontSize: 15, fontWeight: 700, textDecoration: "none" }}>预约策略咨询 →</Link>
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "8px 12px", marginTop: 22, fontSize: 13, fontWeight: 600 }}>
              {["策略定制", "内容生产", "分发执行", "效果复盘"].map((s, i) => (
                <span key={s} style={{ display: "inline-flex", alignItems: "center", gap: 12 }}>{i > 0 ? <span style={{ opacity: 0.4 }}>→</span> : null}<span style={{ background: "rgba(14,14,14,0.1)", borderRadius: 999, padding: "6px 14px" }}>{s}</span></span>
              ))}
              <span style={{ fontFamily: mono, fontSize: 12, opacity: 0.6, marginLeft: 4 }}>全链路交付 · 每轮独立验收</span>
            </div>
          </section>
        </BoardFrontScope>

        <footer style={{ marginTop: 26, display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8, fontSize: 11, color: MUTE }}>
          <span>BYWOOD · ROC 增长智能中台 · 公开数据看板</span><span>公开展示口径 · 内部真实验收</span>
        </footer>
      </div>
      <PublicNavBusy />
      <HoverTip />
    </main>
  );
}
