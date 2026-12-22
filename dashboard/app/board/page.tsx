import Link from "next/link";
import type { Metadata } from "next";
import { AMPLIFY, cnNum, comma, frontLabel, frontShort } from "@/config/showcase";
import { getBoardDashboardData } from "@/lib/dashboard-data";
import { applyPublicBoardAdjustments, publicFrontKeys } from "@/lib/public-board-adjustments";
import { ageHours, bjShort } from "@/lib/time";
import { contactLink } from "@/lib/contact";
import LiveMonitor from "@/components/LiveMonitor";
import SystemDeconstruct from "@/components/SystemDeconstruct";
import HoverTip from "@/components/HoverTip";
import BoardFrontScope, { BoardFrontMap, BoardFunnelCard, BoardHeroCard, BoardTopHitsCard } from "@/components/BoardFrontScope";
import { PublicNavBusy } from "@/components/PublicHomeInteractive";

/**
 * /board = 对外数据看板(公开、只读)。BOLD BLOCKS 设计体系 · 公开展示口径。
 * 口径:强调「战役组合 + 峰值」(不讲会下滑的时间线)。颜色 = 战线(语义化), 面积 = 曝光。
 * 同一个数只出现一次, 标在它自己的图上; 「公开展示口径」只在大数上面说一次 (TV D-277)。
 * 仅露体量/结果,无任何策略机理。
 */
export const metadata: Metadata = { title: "数据看板 · BYWOOD", description: "公开战绩组合速览", robots: { index: false, follow: false } };
export const dynamic = "force-dynamic";

const BG = "#0A0A0B", PANEL = "#141416", BORD = "rgba(255,255,255,0.08)";
const SAGE = "#DDE6D6", OLIVE = "#B0A41C", LAV = "#BFB9E6", CORAL = "#F2542D", LIME = "#C6F24E", INKC = "#0E0E0E", MUTE = "#8A8F98", ROSE = "#E89BB9";
// 战线语义色 (按位取色)。一条一个颜色, 面积图和爆款榜靠它对上, 所以给到 8 个; 不用 SAGE, 它是 hero 面板底色
const FRONT = [CORAL, OLIVE, LAV, LIME, ROSE, "#5E94F2", "#2FC08C", "#F5CFA0"];
const sans = "var(--font-geist-sans), ui-sans-serif, system-ui, sans-serif";

const css = `
.bb-wrap{max-width:1280px;margin:0 auto;padding:18px 20px 56px}
.bb-grid{display:grid;grid-template-columns:repeat(12,1fr);gap:16px;align-items:stretch}
.bb-grid>*{min-width:0}
.s12{grid-column:span 12}.s8{grid-column:span 8}.s4{grid-column:span 4}
.bb-card{border-radius:28px;padding:26px 28px;display:flex;flex-direction:column}
.bb-tile{background:${PANEL};border:1px solid ${BORD};border-radius:24px;padding:22px 26px}
.bb-live{display:inline-flex;align-items:center;gap:8px;font-size:14px;font-weight:600}
.bb-live i{width:8px;height:8px;border-radius:99px;background:currentColor}
.bb-login{display:inline-flex;align-items:center;min-height:44px;padding:0 4px;font-size:15px;font-weight:600;color:#cfd3da;text-decoration:none;white-space:nowrap}
.bb-login:hover{color:#fff}
.bb-peak{display:flex;flex-direction:column;justify-content:flex-end;margin:0;font-size:15px;font-weight:600;color:#aeb4bd}
.bb-peak b{font-size:clamp(48px,5.4vw,78px);font-weight:800;letter-spacing:-.04em;line-height:1.05;color:${CORAL};font-variant-numeric:tabular-nums;white-space:nowrap}
.bb-dow{display:flex;align-items:flex-end;gap:10px;height:128px;margin-top:14px}
.bb-dow>div{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:8px;height:100%;font-size:14px;color:#aeb4bd}
.bb-dow i{width:100%;background:${LIME};border-radius:6px}
.bb-tile h2{margin:0;font-size:20px;font-weight:800;letter-spacing:-.01em}
.bb-cta{display:flex;flex-direction:row;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:24px;background:${LIME};color:${INKC};padding:clamp(26px,4vw,44px)}
.bb-cta h2{margin:0;font-size:clamp(30px,5vw,68px);font-weight:800;letter-spacing:-.035em;line-height:1.04}
.bb-cta p{margin:16px 0 0;font-size:16px;font-weight:600}
.bb-go{display:inline-flex;align-items:center;min-height:52px;padding:0 28px;border-radius:999px;background:${INKC};color:#fff;font-size:16px;font-weight:700;text-decoration:none;white-space:nowrap}
.bf-hero{grid-column:span 5;overflow:hidden;background:${SAGE};color:${INKC};min-height:500px}
.bf-hero.s12{grid-column:span 12;min-height:320px}
.bf-disclose{align-self:flex-start;margin-bottom:16px;border:1.5px solid rgba(14,14,14,.45);border-radius:999px;padding:7px 16px;font-size:15px;font-weight:700}
.bf-num{font-size:clamp(76px,9.6vw,134px);font-weight:800;letter-spacing:-.055em;line-height:1;white-space:nowrap}
.bf-num.long{font-size:clamp(64px,7.6vw,106px)}
.bf-sub{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 18px;margin:12px 0 0;font-size:16px;font-weight:600;color:rgba(14,14,14,.72)}
.bf-back{margin-top:14px;min-height:44px;border:1.5px solid rgba(14,14,14,.35);background:transparent;color:${INKC};border-radius:999px;padding:0 20px;font-size:15px;font-weight:600;font-family:inherit;cursor:pointer}
.bf-map-wrap{grid-column:span 7;display:flex;flex-direction:column;gap:8px}
.bf-map{position:relative;flex:1;min-height:400px;margin:-4px}
.bf-block{position:absolute;left:var(--x);top:var(--y);width:var(--w);height:var(--h);padding:4px;border:0;background:none;color:${INKC};font-family:inherit;text-align:left;cursor:pointer;-webkit-tap-highlight-color:transparent}
.bf-in{display:flex;flex-direction:column;width:100%;height:100%;border-radius:20px;background:var(--c);padding:18px 20px;overflow:hidden;container-type:size;transition:box-shadow 160ms var(--ease-out),color 160ms var(--ease-out)}
.bf-name{font-size:clamp(13.5px,5.4cqmin,17px);font-weight:700;white-space:nowrap}
.bf-val{margin-top:auto;font-size:clamp(20px,min(27cqw,40cqh),84px);font-weight:800;letter-spacing:-.045em;line-height:1;white-space:nowrap}
.bf-facts{display:none;margin-top:8px;font-size:14.5px;font-weight:600;opacity:.88;white-space:nowrap}
.bf-none{margin-left:8px;font-size:14px;font-weight:600;letter-spacing:0;opacity:.75}
@container (min-width:180px) and (min-height:130px){.bf-facts{display:block}}
/* 没选中的压暗底色, 字换成白的: 还要点得到、看得清是哪条 */
.bf-block.dim .bf-in{box-shadow:inset 0 0 0 999px rgba(10,10,11,.72);color:#fff}
@media(hover:hover){.bf-block:hover .bf-in{box-shadow:inset 0 0 0 999px rgba(255,255,255,.16)}.bf-block.dim:hover .bf-in{box-shadow:inset 0 0 0 999px rgba(10,10,11,.5)}}
.bf-block.on .bf-in{outline:3px solid #fff;outline-offset:-3px}
.bf-block:focus-visible{outline:none}.bf-block:focus-visible .bf-in{outline:3px solid #fff;outline-offset:2px}
.bf-rest{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:8px}
.bf-small{position:static;width:auto;height:88px;padding:0}
.bf-small .bf-in{padding:14px 18px}
@keyframes bb-growy{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes bb-pulse{0%,100%{opacity:.4;transform:scale(.85)}50%{opacity:1;transform:scale(1.2)}}
@keyframes bb-breathe{0%,100%{opacity:.75}50%{opacity:1}}
.bb-bar{transform-origin:bottom;animation:bb-growy .9s var(--ease-out-strong) both}
.bb-dot{animation:bb-pulse 1.8s ease-in-out infinite}
.bb-streams{animation:bb-breathe 6s ease-in-out infinite}
.bf-funnel{display:flex;flex-direction:column;text-align:center;overflow:hidden}
.bf-funnel p{margin:0;font-size:15px;font-weight:600;color:#aeb4bd}
.bf-funnel b{display:block;font-size:clamp(34px,3.6vw,48px);font-weight:800;letter-spacing:-.035em;line-height:1.05;color:#fff;font-variant-numeric:tabular-nums}
.bf-funnel svg{flex:1;width:100%;min-height:170px;margin:12px 0 4px}
.bf-funnel .bf-funnel-out b{font-size:clamp(52px,5.4vw,76px);color:${CORAL}}
.bf-funnel .bf-funnel-rate{margin-top:10px;color:#fff}
@keyframes bf-hit-in{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
@keyframes bf-num-in{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.bf-num-swap{display:inline-block;animation:bf-num-in 180ms var(--ease-out) both}
.bf-empty{display:flex;align-items:center;gap:14px;padding:26px 0 8px;font-size:16px;color:#aeb4bd;flex-wrap:wrap}
.bf-ghost{min-height:44px;border:1px solid rgba(255,255,255,0.28);background:transparent;color:#fff;border-radius:999px;padding:0 20px;font-size:15px;font-weight:600;font-family:inherit;cursor:pointer}
.bf-hit-row{align-items:center;min-height:50px;border-top:1px solid ${BORD};font-size:16px;animation:bf-hit-in 220ms var(--ease-out-strong) both}
.bf-hits-head{align-items:baseline;padding-bottom:12px;font-size:14px;color:#aeb4bd}
.bf-hits-head span:last-child,.bf-hit-imp{text-align:right}
.bf-hits-head h2{color:#fff;white-space:nowrap}
.bf-hit-name{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bf-hit-bar{display:flex;align-items:center;gap:10px;min-width:0}
.bf-hit-bar i{height:20px;border-radius:6px;flex:none;width:calc((100% - 70px)*var(--r))}
.bf-hit-bar b{flex:none;font-weight:800;font-variant-numeric:tabular-nums}
.bf-hit-imp{font-variant-numeric:tabular-nums;color:#aeb4bd}
.bf-hits-grid{display:grid;grid-template-columns:minmax(96px,1fr) minmax(0,4fr) 84px;gap:16px}
@media(max-width:920px){.bf-hero,.bf-map-wrap,.s8,.s4{grid-column:span 12}.bb-peak{grid-column:span 6}.bf-hero{min-height:340px}.bf-num{font-size:clamp(72px,22vw,170px)}.bf-num.long{font-size:clamp(60px,18vw,140px)}}
@media(max-width:560px){.bb-peak{grid-column:span 12}.bb-card{padding:22px}.bb-tile{padding:20px}.bf-hero,.bf-hero.s12{min-height:260px}.bf-map{min-height:0;aspect-ratio:350/500;flex:none}.bf-block:not(.bf-small){left:var(--mx);top:var(--my);width:var(--mw);height:var(--mh)}.bf-in,.bf-small .bf-in{border-radius:16px;padding:10px 11px}.bf-val{font-size:clamp(14px,min(27cqw,40cqh),84px)}.bf-small .bf-val{font-size:19px}.bf-none{display:block;margin:5px 0 0}.bf-hits-head h2{font-size:18px}.bf-hits-grid{grid-template-columns:76px minmax(0,1fr) 64px;gap:10px}.bf-hit-row{font-size:15px}.bb-go{width:100%;justify-content:center}}
@media (prefers-reduced-motion: reduce){.bf-num-swap,.bf-hit-row{animation:none}.bf-in{transition:none}}
`;

const DOW = ["一", "二", "三", "四", "五", "六", "日"];

export default async function BoardPage() {
  const { o, projects, hits, monthly, activity, pulse } = applyPublicBoardAdjustments(await getBoardDashboardData());
  // 取数失败 / 没配库 / 战线或分档那份没读到、展示层算不出总量 (都是 o.ok=false, 全 0): 数字一律「—」、不放实时监测条,
  // 不对外显示一屏 0 (同首页, D-228)
  const syncing = !o.ok;
  const contact = contactLink();   // 收尾按钮指到哪; null = 没填
  // LIVE 只在库里最近一次更新离库里此刻不到 48 小时时显示 (时间按北京); 更久或读不到就写「快照 MM-DD」, 不说 LIVE
  const isFresh = (last?: string | null) => { const h = ageHours(last, pulse?.server_now); return h !== null && h <= 48; };
  const fresh = isFresh(pulse?.last_update);
  // 整页的「爆款」只有一个说法: 有人工状态的那些 (战线卡 = v_dash_projects.baokuan, 总数 = o.baokuanReal, 首页也是它)。
  // 按数值推断出来的爆不算进来, 所以没有人工状态的早期战线会显示 0。

  // 曝光没回收的战线(曝光=0)不估, 页面写「曝光未回收」; 累计曝光直接用 o.impressions, 和首页是同一个数。
  // 曝光统一乘 AMPLIFY.impressions(对外放大旋钮)—— projects[].impressions 是未放大原值,
  // 而 o.impressions 在 dashboard-data 已乘过;不在这里乘会让 Hero 绕过该旋钮(PR#87 review)。
  const amp = (x: number) => Math.round(x * AMPLIFY.impressions);
  const imprOf = (p: { impressions: number }) => amp(p.impressions);

  const fronts = projects.map((p) => ({ ...p, dImp: imprOf(p), dBk: p.baokuan })).sort((a, b) => b.dImp - a.dImp);
  const flabel = (id: string) => frontLabel(projects.find((p) => p.project_id === id) ?? { project_id: id });
  const totalImp = o.impressions;                                 // 给 Hero, 首页也是它
  const pctDenom = fronts.reduce((s, p) => s + p.dImp, 0) || 1;   // 仅占比(面积图、百分比)的非零分母(不进任何展示数字)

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
  const months = monthly.map((m) => m.ym);
  const span = months.length ? `${months[0]?.replace("-", ".")} – ${months[months.length - 1]?.replace("-", ".")}` : "";
  const ymFmt = (ym: string) => ym.replace("-", ".");
  // 单篇最高互动不单列: 就是爆款榜第一行
  const records = [
    { k: "单月最高曝光", v: cnNum(peakImp.impressions), s: ymFmt(peakImp.ym) },
    { k: "单月最多爆款", v: comma(peakHits.hits), s: ymFmt(peakHits.ym) },
  ].map((r) => (months.length ? r : { ...r, v: "—", s: "同步中" }));   // 按月那份没读到: 不对外写 0
  // 监测条的端口取自 pulse + overview; overview (o) 已过 applyPublicBoardAdjustments, 含对外合成层, 不是内部验收口径
  // 页面上列几个端口, 总数就写几个 (LiveMonitor 最多列 5 个)。
  // 在线 = 有数, 而且它自己最近一次更新离库里此刻不到 48 小时 (和上面 LIVE 一个标准); 过了就灰掉, 写最近更新到哪天。
  // 颜色只表示状态: 在跑绿、停了灰。stage = 这个端口管事件流里的哪一类: 端口灰了, 右边也不再滚它的事件 (飞书投放表没有对应的事件)。
  const portSignals = [
    { name: "飞书投放表", color: LIME, n: pulse?.feishu_n, last: pulse?.last_ingest, val: `已接入 ${comma(pulse?.feishu_n ?? o.notes)} 条` },
    { name: "爆款资产库", stage: "reflow" as const, color: LIME, n: pulse?.ssll_n, last: pulse?.ssll_last, val: `已回流 ${comma(pulse?.ssll_n ?? 0)} 条` },
    { name: "指标快照", stage: "snapshot" as const, color: LIME, n: pulse?.snaps_n, last: pulse?.snaps_last, val: `${comma(pulse?.snaps_n ?? 0)} 快照` },
    { name: "结构化解析", stage: "parse" as const, kind: "parse" as const, color: LIME, n: pulse?.annotated_n, last: pulse?.annotated_last, val: `已标注 ${comma(pulse?.annotated_n ?? o.essence)}/${comma(o.notes)}` },
    { name: "命中检测", stage: "hit" as const, color: LIME, n: o.baokuanReal, last: pulse?.last_update, val: `${comma(o.baokuanReal)} 爆款判级` },
  ];
  const isOnline = (p: (typeof portSignals)[number]) => (p.n ?? 0) > 0 && isFresh(p.last);
  const onlinePorts = portSignals.filter(isOnline).length;
  const stoppedStages = portSignals.flatMap((p) => (p.stage && !isOnline(p) ? [p.stage] : []));
  const livePorts = portSignals.map((p) => {
    const { n: _n, last, stage: _s, ...port } = p;
    if (isOnline(p)) return port;
    // 过期的不带 kind: 带着 kind="parse", LiveMonitor 会照写「已标注 N/M」还往上跳
    return { name: port.name, color: MUTE, val: last ? `最近更新 ${bjShort(last).split(" ")[0]}` : "暂无更新时间" };
  });

  return (
    <main style={{ minHeight: "100vh", background: BG, color: "#fff", fontFamily: sans }}>
      <style dangerouslySetInnerHTML={{ __html: css }} />
      <div className="bb-wrap">
        <header style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, minHeight: 44, marginBottom: 12 }}>
          <h1 className="sr-only">BYWOOD 数据看板</h1>
          <div style={{ display: "flex", alignItems: "center", gap: "4px 18px", flexWrap: "wrap" }}>
            <Link href="/" aria-label="BYWOOD · ROC,回首页" style={{ display: "inline-flex", alignItems: "center", gap: 6, minHeight: 44, fontWeight: 800, fontSize: 20, letterSpacing: "-0.01em", color: "#fff", textDecoration: "none" }}>BYWOOD <span style={{ color: MUTE }}>· ROC</span></Link>
            {o.ok && fresh ? (
              <span className="bb-live" style={{ color: LIME }}><i className="bb-dot" />LIVE {bjShort(pulse?.last_update)}</span>
            ) : o.ok ? (
              <span className="bb-live" style={{ color: MUTE }}><i />快照 {bjShort(pulse?.last_update).split(" ")[0]}</span>
            ) : (
              <span className="bb-live" style={{ color: AMBER }}><i />快照同步暂缓</span>
            )}
          </div>
          <Link href="/console" data-pub-navlink="" className="bb-login">团队登录</Link>
        </header>

        <BoardFrontScope fronts={frontProps} totalImp={totalImp} hits={hitProps} oOk={o.ok} oBaokuan={o.baokuanReal} oNotes={o.notes}>
          <BoardHeroCard span={span} />
          {/* 没读到库: 只剩上面那张「同步中」、系统图和收尾, 不摆一屏空格子 */}
          {!syncing && (
            <>
              <BoardFrontMap />
              <BoardTopHitsCard />
              <BoardFunnelCard />

              {/* 峰值 + 一周里哪天发得多 */}
              {records.map((r) => <p key={r.k} className="s4 bb-tile bb-peak"><b>{r.v}</b>{r.k} · {r.s}</p>)}
              <section className="s4 bb-tile">
                <h2>一周投放节奏</h2>
                {activity.length === 0 ? <p className="bf-empty" style={{ margin: 0 }}>同步中</p> : <div className="bb-dow">
                  {dow.map((n, i) => (
                    <div key={i} data-tip={`周${DOW[i]} · 发布活跃度 ${Math.round((n / totalAct) * 100)}%`}>
                      <i className="bb-bar" style={{ height: `${Math.max(4, (n / dowMax) * 84)}px`, animationDelay: `${i * 0.05}s` }} />
                      {DOW[i]}
                    </div>
                  ))}
                </div>}
              </section>
            </>
          )}

          {/* 系统解构 + 它此刻在做什么 */}
          <section className="s12 bb-tile" aria-label="系统解构">
            <SystemDeconstruct counts={syncing ? null : { cards: o.cards, levers: o.levers, audiences: o.audiences }} />
            {!syncing && (
              <div style={{ marginTop: 20, paddingTop: 18, borderTop: `1px solid ${BORD}` }}>
                <LiveMonitor ports={livePorts} annotated={pulse?.annotated_n ?? o.essence} notes={o.notes} online={onlinePorts} total={livePorts.length} live={true} stopped={stoppedStages} />
              </div>
            )}
          </section>

          <section className="s12 bb-card bb-cta">
            <div>
              <h2>把你的品类,做成<br />下一条公开战绩。</h2>
              <p>尤其擅长传统投放受限、达人接广受制的品类 · <span data-platforms="">{o.platforms.join(" / ")}</span></p>
            </div>
            {contact ? (
              <a href={contact} {...(contact.startsWith("https:") ? { target: "_blank", rel: "noopener noreferrer" } : {})} className="bb-go">预约策略咨询 →</a>
            ) : (
              <Link href="/" data-pub-navlink="" className="bb-go">返回首页 →</Link>
            )}
          </section>
        </BoardFrontScope>
      </div>
      <PublicNavBusy />
      <HoverTip />
    </main>
  );
}
