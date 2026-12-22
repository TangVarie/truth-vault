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

const BG = "#0A0A0B", SAGE = "#DDE6D6", CORAL = "#F2542D", INKC = "#0E0E0E";

const css = `
.hm{max-width:1180px;margin:0 auto;padding:18px 20px 72px}
.hm-nav{display:flex;align-items:center;justify-content:space-between;min-height:44px;margin-bottom:12px}
.hm-login{display:inline-flex;align-items:center;min-height:44px;padding:0 4px;font-size:15px;font-weight:600;color:#cfd3da;text-decoration:none}
.hm-login:hover{color:#fff}
.hm-hero{background:${SAGE};color:${INKC};border-radius:32px;padding:clamp(28px,4.4vw,56px)}
.hm-hero h1{margin:0;font-size:clamp(28px,8.4vw,106px);font-weight:800;letter-spacing:-.05em;line-height:1.06}
.hm-disclose{display:inline-block;margin-top:clamp(32px,5.4vw,76px);border:1.5px solid rgba(14,14,14,.45);border-radius:999px;padding:7px 16px;font-size:15px;font-weight:700}
.hm-proof{display:flex;flex-wrap:wrap;align-items:flex-end;gap:28px clamp(28px,4vw,56px);margin:20px 0 0}
.hm-proof dl{display:flex;flex-wrap:wrap;align-items:flex-end;gap:20px clamp(24px,3.6vw,52px);margin:0}
.hm-proof dl>div{display:flex;flex-direction:column-reverse}
.hm-proof dt{font-size:14px;font-weight:600;opacity:.62;margin-top:8px}
.hm-proof dd{margin:0;font-size:clamp(28px,3.2vw,42px);font-weight:800;letter-spacing:-.035em;line-height:1;font-variant-numeric:tabular-nums}
.hm-proof dl>div:first-child dd{font-size:clamp(56px,6.6vw,88px);line-height:.86}
.hm-go{margin-left:auto;display:inline-flex;align-items:center;min-height:52px;padding:0 28px;border-radius:999px;background:${INKC};color:#fff;font-size:16px;font-weight:700;text-decoration:none;white-space:nowrap}
.hm-end{margin-top:clamp(48px,7vw,96px)}
.hm-end h2{margin:0;font-size:clamp(34px,6.8vw,90px);font-weight:800;letter-spacing:-.04em;line-height:1.04}
.hm-end span{display:inline-block}
.hm-end p{margin:20px 0 0;font-size:clamp(17px,1.8vw,24px);font-weight:600;color:#cfd3da}
@media(max-width:560px){.hm-hero{border-radius:26px;padding:26px 22px}.hm-proof dl>div:first-child{flex-basis:100%}.hm-go{margin-left:0;width:100%;justify-content:center}}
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
    <main style={{ minHeight: "100vh", background: BG, color: "#fff", fontFamily: "var(--font-geist-sans), ui-sans-serif, system-ui, sans-serif" }}>
      <style dangerouslySetInnerHTML={{ __html: css }} />
      <div className="hm">
        <header className="hm-nav">
          <span style={{ fontWeight: 800, fontSize: 20, letterSpacing: "-0.01em" }}>BYWOOD <span style={{ color: "#8A8F98" }}>芭梧</span></span>
          <Link href="/console" data-pub-navlink="" className="hm-login">团队登录</Link>
        </header>

        <section className="hm-hero">
          <h1>从策略到执行到效果,<br />一站式<span style={{ color: CORAL }}>增长服务</span>。</h1>
          {/* 下面四个数含合成展示战线, 和 /board 一样要说, 只说一次 */}
          <span className="hm-disclose">公开展示口径</span>
          <div className="hm-proof">
            <dl>
              {proof.map((p) => (
                <div key={p.k}>
                  <dt>{p.k}{p.k === "累计内容曝光" && <span data-platforms=""> · {o.platforms.join(" / ")}</span>}</dt>
                  <dd>{p.v}</dd>
                </div>
              ))}
            </dl>
            <Link href="/board" data-pub-navlink="" className="hm-go">看公开战绩 →</Link>
          </div>
          {syncing && <p role="status" style={{ margin: "18px 0 0", fontSize: 15, fontWeight: 600 }}>公开战绩快照同步中</p>}
        </section>

        <GrowthLoop />

        <section className="hm-end">
          <h2><span>不是堆人头,</span><span style={{ color: CORAL }}>是结构性复利。</span></h2>
          <p><span>每轮独立交付验收,</span><span>效果指标 + 资产指标双口径,</span><span>写进合同。</span></p>
        </section>
      </div>
      <PublicNavBusy />
    </main>
  );
}
