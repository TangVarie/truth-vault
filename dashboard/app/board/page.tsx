import type { CSSProperties } from "react";
import Link from "next/link";
import type { Metadata } from "next";
import { AMPLIFY, cnNum, comma, frontLabel } from "@/config/showcase";
import { getBoardDashboardData } from "@/lib/dashboard-data";
import { applyPublicBoardAdjustments, publicFrontKeys } from "@/lib/public-board-adjustments";
import { ageHours, bjShort } from "@/lib/time";
import { contactLink } from "@/lib/contact";
import LiveMonitor from "@/components/LiveMonitor";
import SystemDeconstruct from "@/components/SystemDeconstruct";
import HoverTip from "@/components/HoverTip";
import BoardFrontScope, { BoardFrontMap, BoardHeroCard, BoardHitRateCard, BoardTopHitsCard } from "@/components/BoardFrontScope";
import { PublicNavBusy } from "@/components/PublicHomeInteractive";

/**
 * /board = 对外数据看板(公开、只读) · 公开展示口径。
 * 这一屏最大的是累计内容曝光那个数, 因为客户来就是为了看投出了多大的量; 横贯在最上面, 底下紧跟着它拆成一条条战线的面积图。
 * 口径:强调「战役组合 + 峰值」(不讲会下滑的时间线)。青的面积 = 曝光; 点一条战线, 只剩它还是青的。战线和爆款榜靠名字对上, 不靠颜色。
 * 五段四种底: 墨 (大数 + 面积图) → 白 (爆款榜 + 命中) → 浅青 (峰值 + 一周) → 白 (系统怎么转) → 青 (收尾)。
 * 同一个数只出现一次, 标在它自己的图上; 「公开展示口径」只在大数上面说一次 (TV D-277)。
 * 仅露体量/结果,无任何策略机理。
 */
export const metadata: Metadata = { title: "数据看板 · BYWOOD", description: "公开战绩组合速览", robots: { index: false, follow: false } };
export const dynamic = "force-dynamic";

// 监测条端口的颜色只有两种, 只说状态: 在跑、停了。色值和 components/LiveMonitor.tsx 里的一样 (那边拿它判断圆点实心还是空心)
const ON = "#1F9D96", MUTE = "#8A8F98";

const css = `
.bb-w{max-width:1312px;margin:0 auto;padding-inline:clamp(20px,4.4vw,64px)}
.bb-top{background:var(--deep);color:#fff;--t1:#fff;--fill:rgba(255,255,255,.1);--border:rgba(255,255,255,.18);--focus:var(--field);padding-bottom:clamp(28px,4vw,56px)}
.bb-nav{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:56px;padding-top:12px}
.bb-nav>div{display:flex;align-items:center;flex-wrap:wrap;gap:0 24px}
.bb-nav .logo{gap:10px;color:#fff;text-decoration:none;font:700 16px/1 var(--f-num)}
.bb-nav .navk{margin-right:-12px}
.bb-live{display:inline-flex;align-items:center;gap:8px;font-size:14px;font-weight:600;color:rgba(255,255,255,.76);font-variant-numeric:tabular-nums;white-space:nowrap}
.bb-live i{width:8px;height:8px;border-radius:50%;background:rgba(255,255,255,.5)}
.bb-live.ok i{background:var(--field)}.bb-live.late i{background:var(--accent-mark)}
.bb-sec{padding-block:clamp(56px,6.4vw,96px)}
.bb-sec h2{font-size:clamp(28px,2.6vw,36px);line-height:1.3}
.bb-two{display:grid;grid-template-columns:minmax(0,8fr) minmax(0,4fr);gap:clamp(40px,6vw,96px)}
.bf-hero{display:grid;grid-template-columns:auto minmax(0,1fr);column-gap:clamp(24px,3vw,48px);padding-top:clamp(20px,2.6vw,36px)}
.bf-disclose{grid-column:1/-1;font-size:14px;font-weight:600;color:rgba(255,255,255,.76)}
.bf-num{display:flex;align-items:flex-end;height:clamp(96px,17vw,224px);margin-left:-.02em;font-family:var(--f-big);font-size:clamp(88px,18vw,248px);font-weight:800;font-stretch:112%;letter-spacing:-.045em;line-height:.86;white-space:nowrap;font-variant-numeric:lining-nums}
.bf-say{align-self:end;padding-bottom:6px}
.bf-sub{font-size:clamp(18px,1.7vw,24px);font-weight:700;line-height:1.4}
.bf-sub span{display:block;font:500 14px/1.6 var(--f-num);color:rgba(255,255,255,.68)}
.bf-back{margin-top:12px}
.bf-map-wrap{display:flex;flex-direction:column;gap:4px;margin-top:clamp(24px,2.6vw,36px)}
.bf-map{position:relative;height:clamp(320px,31vw,440px);margin:-2px}
.bf-block{position:absolute;left:var(--x);top:var(--y);width:var(--w);height:var(--h);padding:2px;border:0;background:none;color:var(--ink);font-family:inherit;text-align:left;cursor:pointer;-webkit-tap-highlight-color:transparent;transition:transform 100ms var(--ease-out)}
.bf-block:active{transform:scale(.985)}
.bf-in{display:flex;flex-direction:column;width:100%;height:100%;border-radius:var(--radius-container);background:var(--field);padding:16px 18px;overflow:hidden;container-type:size;transition:background-color 200ms var(--ease-out),color 200ms var(--ease-out)}
.bf-name{font-size:clamp(14px,5.4cqmin,18px);font-weight:600;line-height:1.3;white-space:nowrap}
.bf-val{margin-top:auto;font-family:var(--f-num);font-size:clamp(20px,min(20cqw,36cqh),104px);font-weight:800;font-stretch:108%;letter-spacing:-.03em;line-height:.95;white-space:nowrap}
.bf-facts{display:none;margin-top:10px;font-size:14px;line-height:1.4;white-space:nowrap}
.bf-none{font:600 14px/1.4 var(--f-sans);letter-spacing:0}
@container (min-width:180px) and (min-height:130px){.bf-facts{display:block}.bf-val{font-family:var(--f-big)}}
@container (max-height:44px){.bf-block:not(.bf-small) :is(.bf-name,.bf-val){position:absolute;top:50%;transform:translateY(-50%);line-height:1.3}.bf-block:not(.bf-small) .bf-val{right:12px;font-size:14px}}
/* 点了一条: 别的退成深灰, 还要点得到、看得清是哪条 */
.bf-block.dim .bf-in,.bf-small .bf-in{background:#2A2F2F;color:rgba(255,255,255,.82)}
.bf-small.on .bf-in{background:var(--field);color:var(--ink)}
@media(hover:hover){.bf-block:hover .bf-in{background:#A9E0DD}.bf-block.dim:hover .bf-in,.bf-small:not(.on):hover .bf-in{background:#3A4141}}
.bf-block:focus-visible{z-index:1;outline:3px solid #fff;outline-offset:-1px;border-radius:14px}
/* 占比太小、或者曝光没回收的: 面积画不准, 排成一样大的小格, 不用青色, 青的面积就只说曝光 */
.bf-rest{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:4px}
.bf-small{position:static;width:auto;height:84px;padding:0}
.bf-small .bf-in{padding:12px 14px}
.bf-hits-grid{display:grid;grid-template-columns:minmax(96px,1fr) minmax(0,4fr) 84px;gap:16px}
.bf-hits-head{padding:12px 0;border-bottom:2px solid var(--rule);font-size:14px;color:var(--t3)}
.bf-hits-head span:last-child,.bf-hit-imp{text-align:right}
.bf-hit-row{align-items:center;min-height:52px;border-bottom:1px solid var(--hl);font-size:16px;color:var(--t1);animation:bf-hit-in 220ms var(--ease-strong) both}
.bf-hit-name{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bf-hit-bar{display:flex;align-items:center;gap:12px;min-width:0}
.bf-hit-bar i{height:24px;border-radius:4px;flex:none;width:calc((100% - 76px)*var(--r));background:var(--field)}
.bf-hit-bar b{flex:none;font-family:var(--f-num);font-weight:700;font-variant-numeric:tabular-nums}
.bf-hits-head+.bf-hit-row b{font-size:22px}
.bf-hit-imp{font-family:var(--f-num);font-variant-numeric:tabular-nums;color:var(--t2)}
@keyframes bf-hit-in{from{opacity:0;transform:translateY(6px)}}
@keyframes bf-num-in{from{opacity:0;transform:translateY(8px)}}
.bf-num-swap{display:inline-block;animation:bf-num-in 220ms var(--ease-strong) both}
.bf-num-swap.na{font-size:.3em;opacity:.7} /* 没读到、曝光没回收: 「—」按大数的字号画会成一块白条; 行高还是大数的, 换来换去不跳 */
.bf-empty{display:flex;align-items:center;gap:16px;padding:24px 0 8px;font-size:16px;color:var(--t2);flex-wrap:wrap}
/* 命中: 大方块是全部内容, 小方块是爆款, 两块按真实比例画 */
.bf-sq{max-width:400px}
.bf-sq p{font-size:16px;line-height:1.4;color:var(--t2)}
.bf-sq b{display:block;font-family:var(--f-num);font-size:clamp(34px,3vw,42px);font-weight:700;font-stretch:108%;letter-spacing:-.02em;line-height:1.1;color:var(--t1);font-variant-numeric:tabular-nums lining-nums}
.bf-sq>div{position:relative;aspect-ratio:1;margin-top:16px;border-radius:var(--radius-container);background:var(--tint);overflow:hidden}
.bf-sq i{position:absolute;inset:0;background:var(--field);transform-origin:0 100%;transform:scale(var(--r));transition:transform 480ms var(--ease-strong)}
.bf-sq>div p{position:absolute;left:20px;bottom:min(calc(var(--r)*100% + 14px),calc(100% - 104px));color:var(--ink);transition:none}
.bf-sq>div b{font-size:clamp(52px,4.6vw,68px);font-weight:800;font-stretch:112%;letter-spacing:-.03em;line-height:1}
.bf-sq .bf-rate{display:block;font-weight:600}
.bb-tint{background:var(--tint)}.bb-paper{background:var(--surface)}
.bb-rec{display:grid;grid-template-columns:minmax(0,4fr) minmax(0,3fr) minmax(0,5fr);gap:40px clamp(32px,4vw,64px);align-items:end}
.bb-peak{font-size:16px;line-height:1.4;color:var(--t2)}
.bb-peak b{display:block;margin-bottom:12px;font-family:var(--f-big);font-size:clamp(56px,6.4vw,92px);font-weight:800;font-stretch:112%;letter-spacing:-.04em;line-height:.9;color:var(--t1);font-variant-numeric:lining-nums;white-space:nowrap}
.bb-rec h2{font-size:16px;font-weight:600;color:var(--t2)}
.bb-dow{display:flex;align-items:flex-end;gap:8px;height:188px;margin-top:16px}
.bb-dow>div{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:8px;height:100%;font-size:14px;color:var(--t2)}
.bb-dow i{width:100%;height:calc((100% - 32px)*var(--r));min-height:4px;background:rgba(20,20,20,.14);border-radius:4px;transform-origin:bottom;animation:bb-growy 480ms var(--ease-strong) both}
.bb-dow .top{color:var(--t1);font-weight:700}.bb-dow .top i{background:var(--field)}
@keyframes bb-growy{from{transform:scaleY(0)}}
.bb-mon{margin-top:clamp(32px,4vw,56px);padding-top:20px;border-top:2px solid var(--rule)}
.bb-cta{background:var(--field);color:var(--ink);--focus:var(--ink);padding-block:clamp(64px,8vw,120px)}
.bb-cta>div{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:32px}
.bb-cta h2{font-size:clamp(34px,6.2vw,84px);line-height:1.2;color:var(--ink)}
.bb-cta p{margin-top:20px;font-size:16px}
@media(max-width:1100px){.bf-map{height:480px}.bf-block:not(.bf-small){left:var(--mx);top:var(--my);width:var(--mw);height:var(--mh)}}
@media(max-width:920px){.bb-two,.bb-rec{grid-template-columns:minmax(0,1fr)}.bf-hero{position:relative;grid-template-columns:minmax(0,1fr)}.bf-back{position:absolute;top:8px;right:0;margin:0}.bf-say{padding-top:12px;padding-bottom:0}.bf-sub span{display:inline;margin-left:12px}}
@media(max-width:560px){.bf-num{font-size:100px;height:100px}.bf-num.long{font-size:84px}.bf-map{height:auto;aspect-ratio:350/500}.bf-in,.bf-small .bf-in{padding:10px 12px}.bf-val{font-size:clamp(14px,min(24cqw,38cqh),84px)}.bf-small .bf-val{font-size:18px}.bf-none{display:block}.bf-hits-grid{grid-template-columns:76px minmax(0,1fr) 64px;gap:10px}.bf-hit-row{font-size:14px}.bf-hit-bar{gap:8px}.bf-hits-head+.bf-hit-row b{font-size:18px}.bb-cta .btn{width:100%}}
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
  const frontProps = fronts.map((p) => ({
    id: keyOf.get(p.project_id)!, label: frontLabel(p),
    dImp: p.dImp, dBk: p.dBk, notes: p.notes, pct: (p.dImp / pctDenom) * 100,
  }));
  const hitProps = hits.map((h) => ({
    rank: h.rank, id: keyOf.get(h.project_id)!, label: flabel(h.project_id),
    interactions: h.interactions, impressions: h.impressions,
  }));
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
  // 颜色只表示状态: 在跑青、停了灰。stage = 这个端口管事件流里的哪一类: 端口灰了, 右边也不再滚它的事件 (飞书投放表没有对应的事件)。
  const portSignals = [
    { name: "飞书投放表", color: ON, n: pulse?.feishu_n, last: pulse?.last_ingest, val: `已接入 ${comma(pulse?.feishu_n ?? o.notes)} 条` },
    { name: "爆款资产库", stage: "reflow" as const, color: ON, n: pulse?.ssll_n, last: pulse?.ssll_last, val: `已回流 ${comma(pulse?.ssll_n ?? 0)} 条` },
    { name: "指标快照", stage: "snapshot" as const, color: ON, n: pulse?.snaps_n, last: pulse?.snaps_last, val: `${comma(pulse?.snaps_n ?? 0)} 快照` },
    { name: "结构化解析", stage: "parse" as const, kind: "parse" as const, color: ON, n: pulse?.annotated_n, last: pulse?.annotated_last, val: `已标注 ${comma(pulse?.annotated_n ?? o.essence)}/${comma(o.notes)}` },
    { name: "命中检测", stage: "hit" as const, color: ON, n: o.baokuanReal, last: pulse?.last_update, val: `${comma(o.baokuanReal)} 爆款判级` },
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
    <main>
      <style dangerouslySetInnerHTML={{ __html: css }} />
      <BoardFrontScope fronts={frontProps} totalImp={totalImp} hits={hitProps} oOk={o.ok} oBaokuan={o.baokuanReal} oNotes={o.notes}>
        <div className="bb-top">
          <div className="bb-w">
            <header className="bb-nav">
              <h1 className="sr-only">BYWOOD 数据看板</h1>
              <div>
                <Link href="/" aria-label="BYWOOD · ROC,回首页" className="logo"><img src="/brand/bywood-horizontal-white.svg" alt="" width={163} height={20} />ROC</Link>
                {o.ok && fresh ? (
                  <span className="bb-live ok"><i />LIVE {bjShort(pulse?.last_update)}</span>
                ) : o.ok ? (
                  <span className="bb-live"><i />快照 {bjShort(pulse?.last_update).split(" ")[0]}</span>
                ) : (
                  <span className="bb-live late"><i />快照同步暂缓</span>
                )}
              </div>
              <Link href="/console" data-pub-navlink="" className="navk">团队登录</Link>
            </header>
            <BoardHeroCard span={span} />
            {/* 没读到库: 只剩上面那个「同步中」、系统图和收尾, 不摆一屏空格子 */}
            {!syncing && <BoardFrontMap />}
          </div>
        </div>

        {!syncing && (
          <>
            <div className="bb-sec bb-paper">
              <div className="bb-w bb-two">
                <BoardTopHitsCard />
                <BoardHitRateCard />
              </div>
            </div>

            {/* 峰值 + 一周里哪天发得多 */}
            <div className="bb-sec bb-tint">
              <div className="bb-w bb-rec">
                {records.map((r) => <p key={r.k} className="bb-peak"><b>{r.v}</b>{r.k} · {r.s}</p>)}
                <section>
                  <h2>一周投放节奏</h2>
                  {activity.length === 0 ? <p className="bf-empty">同步中</p> : <div className="bb-dow">
                    {dow.map((n, i) => (
                      <div key={i} className={n === dowMax ? "top" : undefined} data-tip={`周${DOW[i]} · 发布活跃度 ${Math.round((n / totalAct) * 100)}%`}>
                        <i style={{ "--r": (n / dowMax).toFixed(3), animationDelay: `${i * 40}ms` } as CSSProperties} />
                        {DOW[i]}
                      </div>
                    ))}
                  </div>}
                </section>
              </div>
            </div>
          </>
        )}

        {/* 系统解构 + 它此刻在做什么 */}
        <section className="bb-sec bb-paper" aria-label="系统解构">
          <div className="bb-w">
            <SystemDeconstruct counts={syncing ? null : { cards: o.cards, levers: o.levers, audiences: o.audiences }} />
            {!syncing && (
              <div className="bb-mon">
                <LiveMonitor ports={livePorts} annotated={pulse?.annotated_n ?? o.essence} notes={o.notes} online={onlinePorts} total={livePorts.length} live={true} stopped={stoppedStages} />
              </div>
            )}
          </div>
        </section>

        <section className="bb-cta">
          <div className="bb-w">
            <div>
              <h2 className="dsp">把你的品类,做成<br />下一条公开战绩。</h2>
              <p>尤其擅长传统投放受限、达人接广受制的品类 · <span data-platforms="">{o.platforms.join(" / ")}</span></p>
            </div>
            {contact ? (
              <a href={contact} {...(contact.startsWith("https:") ? { target: "_blank", rel: "noopener noreferrer" } : {})} className="btn">预约策略咨询 →</a>
            ) : (
              <Link href="/" data-pub-navlink="" className="btn">返回首页 →</Link>
            )}
          </div>
        </section>
      </BoardFrontScope>
      <PublicNavBusy />
      <HoverTip />
    </main>
  );
}
