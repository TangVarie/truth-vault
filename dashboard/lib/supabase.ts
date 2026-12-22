import { createClient } from "@supabase/supabase-js";

/**
 * 服务端 Supabase 客户端(只在 Server Components / Route Handlers 里用)。
 *
 * 看板**只读** public.v_dash_* 安全聚合视图(只吐大数 / 类别 + rate、不吐明细),按路由裁剪读哪几个
 * (清单见 lib/dashboard-data.ts 的 HOME / BOARD / CONSOLE_QUERY_VIEWS),
 * 所以用**最小权限 anon key** 即可 —— anon 读不到 truth_vault / autowriter 的原始行
 * (那些表 RLS-on 无策略),只能 select 我们 GRANT 给它的聚合视图。详见 docs/24 §3 / §5。
 *
 * ⚠️ key 只在服务端用,绝不进浏览器、绝不提交进 git;看板只在服务端拿它读聚合视图,不把 key 发给前端。
 */
export type SupabaseKeyRole = "anon" | "service_role_fallback" | "unconfigured";

export function resolveSupabaseKeyRole(
  env: Record<string, string | undefined> = process.env,
): SupabaseKeyRole {
  if (!env.SUPABASE_URL) return "unconfigured";
  if (env.SUPABASE_ANON_KEY) return "anon";
  if (env.SUPABASE_SERVICE_ROLE_KEY) return "service_role_fallback";
  return "unconfigured";
}

function connect(key: string | undefined) {
  const url = process.env.SUPABASE_URL;
  if (!url || !key) return null;
  return createClient(url, key, {
    auth: { persistSession: false, autoRefreshToken: false },
    global: {
      // 看板是实时面板:强制每次请求都重新查库。
      // 否则 Next/Vercel 会把 v_dash_* 的 GET 响应进 Data Cache,且该缓存【跨部署持久】——
      // 哪怕页面是 force-dynamic、哪怕改了库/换了 env,前端也会一直吐被冻住的旧快照。
      // no-store = 既不读也不写缓存 → 永远拿 kduysqedr 当前真值(配合实时视图,前端零运维自动跟新)。
      // 另加 8 秒超时(调用方自己带了 signal 就用它的):库慢时页面不再一直挂到函数超时,超时的视图按「读不到」走兜底并记日志(D-235)。
      fetch: (input, init) => fetch(input, { ...init, cache: "no-store", signal: init?.signal ?? AbortSignal.timeout(8000) }),
    },
  });
}

/** 公开路由(`/` 与 `/board`)专用只读入口:只认 anon key。只配了 service_role 时返回 null(页面走「同步中」兜底),日志记一行,不带钥匙。 */
export function getPublicSupabase() {
  if (resolveSupabaseKeyRole() === "service_role_fallback") {
    console.error("[dash] 没配 SUPABASE_ANON_KEY, 公开页不用 service_role 读库");
  }
  return connect(process.env.SUPABASE_ANON_KEY);
}

/** 团队登录后的 `/console` 没配 CONSOLE_DATABASE_URL(只读角色,见 lib/console-db.ts)时用:anon 优先;历史上只配过 service_role 的环境照旧能读(不新增必填环境变量)。 */
export function getConsoleSupabase() {
  return connect(process.env.SUPABASE_ANON_KEY ?? process.env.SUPABASE_SERVICE_ROLE_KEY);
}
