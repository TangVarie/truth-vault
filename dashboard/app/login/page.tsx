import type { Metadata } from "next";
import { isAuthConfigured } from "@/lib/auth";
import { sanitizeNext } from "@/lib/safe-next";

export const metadata: Metadata = { robots: { index: false, follow: false }, title: "登录 · 内部座舱" };
export const dynamic = "force-dynamic";

export default async function LoginPage(props: { searchParams: Promise<{ next?: string | string[]; error?: string | string[] }> }) {
  const searchParams = await props.searchParams;
  const next = sanitizeNext(searchParams?.next);
  const configured = isAuthConfigured();

  const error = searchParams?.error
    ? searchParams.error === "wait" ? "连错太多次,5 分钟后再试(同一个网络的人一起算)。" : "口令不正确,请重试。"
    : null;

  // 只有标志、口令框、按钮和出错那句 (TV D-277); 标志点回公开首页
  return (
    <main className="flex min-h-screen items-center justify-center px-5" style={{ background: "#0A0A0B", color: "#fff" }}>
      <div className="w-full" style={{ maxWidth: 360 }}>
        <h1 className="sr-only">团队登录</h1>
        <a href="/" aria-label="BYWOOD 芭梧,回公开首页" style={{ display: "inline-block", padding: "8px 0", fontSize: 40, fontWeight: 800, letterSpacing: "-0.03em", lineHeight: 1.1 }}>
          BYWOOD <span style={{ color: "#8A8F98" }}>芭梧</span>
        </a>

        <form method="POST" action="/api/auth/login" className="mt-8 space-y-3">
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
            className="login-ctrl w-full rounded-2xl border bg-white/5 px-5 text-white outline-none transition-colors duration-150 ease-out placeholder:text-slate-500 focus:border-white"
            style={{ height: 56, fontSize: 17, borderColor: error ? "#F2542D" : "rgba(255,255,255,0.18)" }}
          />
          <div aria-live="polite">
            {error ? <p id="login-error" style={{ color: "#FF8A6B", fontSize: 15, fontWeight: 600 }}>{error}</p> : null}
          </div>
          <button type="submit" className="login-ctrl w-full rounded-2xl" style={{ height: 56, fontSize: 17, fontWeight: 700, background: "#C6F24E", color: "#0E0E0E" }}>
            进入
          </button>
        </form>

        {!configured ? (
          <p className="mt-5" style={{ fontSize: 15, lineHeight: 1.6, color: "#E8A83C" }}>还没配访问口令:在 Vercel 项目的环境变量里设 <span className="num">DASHBOARD_PASSWORD</span>(Production)。</p>
        ) : null}
      </div>
    </main>
  );
}
