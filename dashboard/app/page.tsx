import Link from "next/link";
import { getHomeDashboardData } from "@/lib/dashboard-data";
import { applyPublicOverviewAdjustments } from "@/lib/public-board-adjustments";
import { cnNum, comma } from "@/config/showcase";
import GrowthLoop, { PublicNavBusy } from "@/components/PublicHomeInteractive";

/**
 * `/` = 公开首页。一句主张 + 公开战绩四个数 + 一张绕回来的增长回路 + 一处验收承诺 (TV D-277)。
 * 看板入口、团队登录各只有一个: 看板的挨着战绩数字, 登录在右上角。
 */
export const dynamic = "force-dynamic";

// 这一屏最大的是那句主张, 因为第一次来的客户来就是为了知道芭梧做什么。重心在左下, 数字在它底下陪着。
// 三段三种底: 青 (主张 + 数字) → 白 (回路) → 墨 (收尾那句)。整页只有一处墨底白字的按钮。
const css = `
.hm-w{max-width:1312px;margin:0 auto;padding-inline:clamp(20px,4.4vw,64px)}
.hm-hero{background:var(--field);color:var(--ink);--fill:rgba(20,20,20,.08);--focus:var(--ink)}
.hm-hero>.hm-w{display:flex;flex-direction:column;min-height:min(100svh,900px);padding-block:12px clamp(32px,4.4vw,56px)}
.hm-nav{display:flex;align-items:center;justify-content:space-between;min-height:56px}
.hm-nav .navk{margin-right:-12px}
.hm-hero h1{margin:auto 0;padding:clamp(56px,7vw,96px) 0;font-family:var(--f-dsp);font-size:clamp(28px,8.9vw,122px);font-weight:900;letter-spacing:-.01em;line-height:1.16;word-break:keep-all;white-space:nowrap}
.hm-disclose{font-size:14px;font-weight:600;line-height:1.4}
.hm-proof{display:flex;align-items:flex-end;justify-content:space-between;gap:28px 48px;margin-top:12px;padding-top:20px;border-top:2px solid var(--ink)}
.hm-proof dl{display:flex;flex-wrap:wrap;align-items:flex-end;gap:24px clamp(28px,4vw,64px);margin:0}
.hm-proof dl>div{display:flex;flex-direction:column-reverse;gap:8px}
.hm-proof dt{font-size:14px;line-height:1.4;color:rgba(20,20,20,.76)}
.hm-proof dd{margin:0;font-family:var(--f-big);font-size:32px;font-weight:700;font-stretch:108%;letter-spacing:-.01em;line-height:1;font-variant-numeric:tabular-nums lining-nums;white-space:nowrap}
.hm-proof dl>div:first-child dd{font-size:clamp(56px,4.8vw,68px);font-weight:800;font-stretch:112%;letter-spacing:-.03em;line-height:.9}
.hm-loop{background:var(--surface);padding-block:clamp(56px,7vw,104px)}
.hm-end{background:var(--deep);color:#fff;--focus:var(--field);padding-block:clamp(72px,10vw,152px)}
.hm-end h2{font-family:var(--f-dsp);font-size:clamp(34px,6.4vw,88px);font-weight:900;line-height:1.2;word-break:keep-all}
.hm-end h2 span+span{color:var(--field)}
.hm-end span{display:inline-block}
.hm-end p{margin-top:24px;font-size:clamp(16px,1.5vw,20px);line-height:1.7;color:rgba(255,255,255,.76)}
@media(max-width:860px){.hm-hero>.hm-w{min-height:0}.hm-proof{flex-direction:column;align-items:stretch}.hm-proof dl>div:first-child{flex-basis:100%}.hm-proof dl{justify-content:space-between}}
`;

export default async function Page() {
  // 首页是公开页 → 与 /board 同口径(对外展示层 = 真实底座 + 合成展示战线, 独立 3 组汇总投影)。
  // 内部真实数只在 /console 显示(/console 直接用 getConsoleDashboardData(), 不套此层)。
  const o = applyPublicOverviewAdjustments(await getHomeDashboardData());
  const syncing = !o.ok;
  const hitRate = o.notes ? Math.round((o.baokuanReal / o.notes) * 1000) / 10 : 0;
  const proof = [
    { k: "累计内容曝光", v: syncing ? "—" : cnNum(o.impressions) },
    { k: "内容资产", v: syncing ? "—" : comma(o.notes) },
    { k: "展示爆款", v: syncing ? "—" : comma(o.baokuanReal) },
    { k: "命中率", v: syncing ? "—" : hitRate + "%" },
  ];

  return (
    <main>
      <style dangerouslySetInnerHTML={{ __html: css }} />
      <section className="hm-hero">
        <div className="hm-w">
          <header className="hm-nav">
            <span className="logo"><img src="/brand/bywood-horizontal-black.svg" alt="BYWOOD 芭梧" width={163} height={20} /></span>
            <Link href="/console" data-pub-navlink="" className="navk">团队登录</Link>
          </header>

          <h1>从策略到执行到效果,<br />一站式<span>增长服务</span>。</h1>

          {/* 下面四个数含合成展示战线, 和 /board 一样要说, 只说一次 */}
          <p className="hm-disclose">公开展示口径</p>
          <div className="hm-proof">
            <dl>
              {proof.map((p) => (
                <div key={p.k}>
                  <dt>{p.k}{p.k === "累计内容曝光" && <span data-platforms=""> · {o.platforms.join(" / ")}</span>}</dt>
                  <dd>{p.v}</dd>
                </div>
              ))}
            </dl>
            <Link href="/board" data-pub-navlink="" className="btn">看公开战绩 →</Link>
          </div>
          {syncing && <p role="status" style={{ marginTop: 20, fontWeight: 600 }}>公开战绩快照同步中</p>}
        </div>
      </section>

      <section className="hm-loop">
        <div className="hm-w"><GrowthLoop /></div>
      </section>

      <section className="hm-end">
        <div className="hm-w">
          <h2><span>不是堆人头,</span><span>是结构性复利。</span></h2>
          <p><span>每轮独立交付验收,</span><span>效果指标 + 资产指标双口径,</span><span>写进合同。</span></p>
        </div>
      </section>
      <PublicNavBusy />
    </main>
  );
}
