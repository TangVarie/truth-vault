import type { Metadata } from "next";
import { isAuthConfigured } from "@/lib/auth";
import { sanitizeNext } from "@/lib/safe-next";
import Hill from "@/components/Hill";

export const metadata: Metadata = { robots: { index: false, follow: false }, title: "登录 · 内部座舱" };
export const dynamic = "force-dynamic";

const css = `
.lg{position:relative;isolation:isolate;display:flex;flex-direction:column;min-height:100svh;padding:12px clamp(20px,4.4vw,64px) 0;overflow:hidden;background:var(--field);color:var(--ink);--focus:var(--ink)}
.lg>.logo{align-self:flex-start;min-height:56px}
.lg form{position:relative;z-index:1;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;width:min(720px,100%);margin:clamp(48px,19svh,200px) auto auto}
.lg-in{width:100%;height:80px;padding:0 24px;border:2px solid var(--ink);border-radius:var(--radius-container);background:#fff;color:var(--ink);font:700 32px/1 var(--f-sans);outline-offset:4px}
.lg-in::placeholder{color:rgba(20,20,20,.55);opacity:1}
.lg-in[aria-invalid=true]{border-color:var(--danger-deep);animation:lg-no 320ms var(--ease-out)}
@keyframes lg-no{20%{transform:translateX(-8px)}45%{transform:translateX(6px)}70%{transform:translateX(-3px)}}
.lg .btn{height:80px;padding:0 40px;border-radius:var(--radius-container);font-size:20px}
.lg-msg{grid-column:1/-1;min-height:52px;font-size:16px;font-weight:600;line-height:1.6}
.lg-msg #login-error{color:#8E1220}
.lg .hill{position:absolute;inset-inline:0;bottom:min(0px,calc(100svh - 30.77vw - 420px));width:100%;height:auto;transition:transform 150ms var(--ease-out)}
.lg .hill path{opacity:.16;transition:opacity 320ms var(--ease-out) calc(var(--k)*70ms)}
.lg form:has(.lg-in:not(:placeholder-shown))~.hill path{opacity:1}
.lg form:has(.btn:active)~.hill{transform:translateY(6px)}
@media(max-width:640px){.lg form{grid-template-columns:minmax(0,1fr)}.lg-in{height:72px;font-size:26px}.lg .btn{height:60px;font-size:18px}}
`;

export default async function LoginPage(props: { searchParams: Promise<{ next?: string | string[]; error?: string | string[] }> }) {
  const searchParams = await props.searchParams;
  const next = sanitizeNext(searchParams?.next);
  const configured = isAuthConfigured();

  const error = searchParams?.error
    ? searchParams.error === "wait" ? "连错太多次,5 分钟后再试(同一个网络的人一起算)。" : "口令不正确,请重试。"
    : null;

  // 这一屏最大的是口令框, 因为来就是为了进去。只有标志、口令框、按钮和出错那句 (TV D-277); 标志点回公开首页。
  // 底下是标志里的四条山形: 开始输口令, 一条一条亮起来; 点了「进入」跟着压一下。只用 CSS, 不读框里的字。
  return (
    <main className="lg">
      <style dangerouslySetInnerHTML={{ __html: css }} />
      <a href="/" aria-label="BYWOOD 芭梧,回公开首页" className="logo"><img src="/brand/bywood-horizontal-black.svg" alt="" width={163} height={20} /></a>

      <form method="POST" action="/api/auth/login">
        <h1 className="sr-only">团队登录</h1>
        <input type="hidden" name="next" value={next} />
        <input
          type="password"
          name="password"
          aria-label="团队口令"
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? "login-error" : undefined}
          autoFocus
          required
          placeholder="团队口令"
          autoComplete="current-password"
          className="lg-in"
        />
        <button type="submit" className="btn">进入</button>
        <div aria-live="polite" className="lg-msg">
          {error ? <p id="login-error">{error}</p> : null}
          {!configured ? (
            <p>还没配访问口令:在 Vercel 项目的环境变量里设 <span className="num">DASHBOARD_PASSWORD</span>(Production)。</p>
          ) : null}
        </div>
      </form>

      <Hill />
    </main>
  );
}
