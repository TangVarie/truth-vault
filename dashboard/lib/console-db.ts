import "server-only";
import postgres from "postgres";

/**
 * 内部座舱 /console 的只读连接 (L-21)。照工作台 lib/workbench-data.ts 的做法, 只在服务端跑。
 *
 * - 身份: CONSOLE_DATABASE_URL 里的 tv_console_ro (schemas/security_console_readonly_role.sql),
 *   只能读 /console 用的 13 个 public.v_dash_* 聚合视图。不用 anon key、不用 service_role (D-101)。
 * - 没配这个变量 → getConsoleDb() 回 null, /console 照旧用 anon。
 * - 配了但连不上 / 密码不对 / 连接串读不了 → 页面照「取数失败」显示, **不退回 anon**: 退回去页面看着是好的,
 *   owner 会以为新身份能用了, 接着收掉 anon 的权限, 座舱才变空。
 * - 视图照 PostgREST 的样子取 (json_agg): 数字、时间的写法和原来一样, 上层不用改。
 * - 日志只记视图名和错误码 (dashboard-data.ts 的 viewRows)。连接串解析失败时错误对象里带着整条连接串, 所以一个字都不记。
 */

type Sql = ReturnType<typeof postgres>;
type ViewResult = { data: unknown; error: { code: string } | null };
let client: { url: string; sql: Sql } | null = null;

function errCode(e: unknown): string {
  const c = (e as { code?: unknown } | null)?.code;
  return typeof c === "string" && c ? c.slice(0, 32) : "conn";
}

function connect(url: string): Sql | null {
  if (client?.url === url) return client.sql;
  try {
    const sql = postgres(url, {
      prepare: false,   // 连接池事务模式不支持预编译
      max: 2,           // 13 个视图分两条连接取, 角色的连接上限是 10
      ...{ max_pipeline: 0 },   // 一条连接上一次只发一句: 事务模式的连接池每句之后可能换后端 (它的类型声明里漏了这一项, 所以这样写)
      idle_timeout: 20,
      connect_timeout: 10,
      ssl: /[?&]sslmode=disable(&|$)/.test(url) ? false : "require",
      onnotice: () => {},
      connection: { application_name: "tv-console" },
    });
    client = { url, sql };
    return sql;
  } catch {
    return null;         // 不绑定、不记错误对象
  }
}

/** /console 读库用哪个身份: 配了 CONSOLE_DATABASE_URL 就是只读角色。页面底部照这个写一行。 */
export function usesConsoleRole(): boolean {
  return Boolean(process.env.CONSOLE_DATABASE_URL);
}

/** 只实现看板用到的那一点点写法: from(视图).select("*") 和 .single()。没配连接串回 null。 */
export function getConsoleDb() {
  const url = process.env.CONSOLE_DATABASE_URL;
  if (!url) return null;
  const sql = connect(url);
  // 先问一句通不通: 连不上时 13 个视图不用挨个等超时
  const gate: Promise<string | null> = sql ? sql.unsafe("select 1").then(() => null, errCode) : Promise.resolve("bad_url");
  const read = async (view: string, single: boolean): Promise<ViewResult> => {
    const down = await gate;
    if (!sql || down) return { data: null, error: { code: down ?? "bad_url" } };
    if (!/^v_dash_[a-z_]+$/.test(view)) return { data: null, error: { code: "bad_view" } };   // 视图名都是代码里写死的, 这里再挡一道
    try {
      const [row] = await sql.unsafe(`select coalesce(json_agg(dash_row), '[]'::json) as data from public.${view} dash_row`);
      return { data: single ? row.data[0] ?? null : row.data, error: null };
    } catch (e) {
      return { data: null, error: { code: errCode(e) } };
    }
  };
  return {
    from: (view: string) => ({
      select: (_cols: "*") => {
        const run = (single: boolean) => read(view, single);
        return {
          single: () => run(true),
          then: <A, B>(ok: (r: ViewResult) => A, bad?: (e: unknown) => B) => run(false).then(ok, bad),
        };
      },
    }),
  };
}
