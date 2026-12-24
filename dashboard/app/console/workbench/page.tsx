import type { Metadata } from "next";
import type { ReactNode } from "react";
import Link from "next/link";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { SESSION_COOKIE, verifySessionToken } from "@/lib/auth";
import { WB_COOKIE, isWorkbenchConfigured, verifyWorkbenchToken } from "@/lib/workbench-auth";
import {
  getWorkbenchData,
  isNotBuilt,
  type AccountRow,
  type BoostRow,
  type ContentCountRow,
  type ContentNoteRow,
  type ExposureRow,
  type Got,
  type PostStatusRow,
  type ShadowRow,
  type StatusRow,
  type Watch24Row,
  type Watch72Row,
  type WorkbenchData,
} from "@/lib/workbench-data";
import { consoleLabel } from "@/config/showcase";
import {
  Block, BoostChart, Empty, Facts, Fold, Post, Table, Who, css, fmt, labKey, labelsOf, pct,
  type Labels,
} from "./_components/ui";

/**
 * /console/workbench = 工作台 (W-63, D-169, docs/35)。影子期只给 owner 看：团队闸 + owner 闸，第二道口令没配就是 404。
 * 只读：不写库、不存标记、不调模型；没有按钮、没有输入框 (除了 owner 口令)。数据是每天一份的快照, 读 workbench.v_* 十一个视图 (十个只出码 + v_labels)。
 * 账号名和帖子标题 (W-63 第 2 步, docs/35 第 3.3 节) 读 v_labels: 在服务端建一个 Map (键 kind:项目:码), 画进账号格和帖子格;
 * 读不到 (没建 / 收回了) 就照第 1 步只画码, 页头多一行灰字 (两种写法不一样: 收回了不叫人重跑 SQL, 重跑会再授上)。
 * 名字只画成格子里的字和链接: 不进 title=、data-*、localStorage,
 * 不交给浏览器端组件 (Next 内联在页面里的那份页面数据和 HTML 是同一份字, 码也一直在里面)。
 * 样子 (docs/35 第 5 节, TV D-277)：这一屏最大的是今天要看的那几篇现在的评论数, 因为 owner 每天来就是为了看今天该看哪几篇。
 * 最上面一条按项目切开 (宽窄 = 有几件事), 点了跳到那一段。有事的项目一项目一段：先是「今天看」(只从块 3a 已经进清单的行里挑, 不是新规则; 前 5 行直接列, 多的折起来),
 * 条的长度是现在的评论数, 虚线是 45 条那条线; 再是「帖子状态」(块 6), 一样事一栏、数就是栏头; 五块收成一排数, 点开才是表。
 * 今天没有要看的项目和一周以上没发帖的收成一行一个放后面。口径全在页尾一个抽屉里。这些只管显示, 不碰规则。
 */
export const metadata: Metadata = { robots: { index: false, follow: false }, title: "工作台 · 内部座舱" };
export const dynamic = "force-dynamic";

const LINE = 45;
const MIN_N = 20;
const TODAY_MAX = 5; // 「今天看」直接列几行, 多的折起来 (只是显示条数, 不是门槛)
const IDLE_DAYS = 7; // 这么多天没发帖的项目收到最后 (只管显示, 不进规则)

type Obj = Record<string, unknown> | null;
const n0 = (o: Obj, k: string): number => {
  const v = o?.[k];
  return typeof v === "number" ? v : Number(v ?? 0) || 0;
};
const word = (o: Obj): string => String(o?.status ?? "");
/** v_status 的状态词当「为什么空」：状态词是「有」或没有时用 dflt。 */
const why = (o: Obj, dflt: string): string => (word(o) && word(o) !== "有" ? word(o) : dflt);

/** 北京日期 YYYY-MM-DD */
function bjDay(d: Date): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Shanghai" }).format(d);
}
function bjToday(): string {
  return bjDay(new Date());
}
/** 北京时间 MM-DD HH:mm (和页面上别的日期一个写法) */
function bjTime(iso: string | null): string {
  if (!iso) return "—";
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Shanghai", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).formatToParts(new Date(iso));
  const v = (k: string) => parts.find((x) => x.type === k)?.value ?? "";
  return `${v("month")}-${v("day")} ${v("hour")}:${v("minute")}`;
}
function daysBetween(a: string, b: string): number {
  return Math.round((Date.parse(b) - Date.parse(a)) / 86400000);
}
/** 第一次配的时候最可能碰到的几种失败，各给一句人话 (docs/35 第 4 节)。别的只给代码。 */
const FAIL_HINT: Record<string, string> = {
  bad_url: "连接串读不了，多半是密码里有 / # ? @ % 这类字符。密码只用字母和数字，重设后改 Vercel 上的 WORKBENCH_DATABASE_URL",
  "28P01": "密码不对：tv_workbench_ro 还没设密码，或和 WORKBENCH_DATABASE_URL 里的不一样",
  "28000": "这个用户登录不了：看 tv_workbench_ro 建好没有、连接串里的用户名对不对",
  XX000: "连接池不认这个用户，多半是连接串里的用户名没写成 tv_workbench_ro.<项目 ref>（连接池事务模式，端口 6543）",
  CONNECT_TIMEOUT: "连不上数据库（超时）：看连接串的主机和端口（6543），和 Supabase 有没有开网络限制",
  ETIMEDOUT: "连不上数据库（超时）：看连接串的主机和端口（6543），和 Supabase 有没有开网络限制",
  ECONNREFUSED: "连不上数据库（被拒）：看连接串的主机和端口（6543）",
  ENOTFOUND: "连不上数据库（主机名找不到）：看连接串的主机",
  "3D000": "连接串里的库名不对，应该是 postgres",
  "42501": "没有读权限：SQL 可能只跑了一半，在 SQL editor 把 schemas/workbench_v1.sql 整份再跑一遍",
  "53300": "连接数满了（tv_workbench_ro 最多 5 个），过一会儿再刷新",
  "57014": "取数超时（超过 8 秒），过一会儿再刷新",
};
function failText(g: Got<unknown>): string {
  if (g.ok) return "";
  if (g.code === "no_url") return "取数没配：Vercel 上还没有 WORKBENCH_DATABASE_URL。";
  if (isNotBuilt(g.code)) return "还没建：owner 还没在 Supabase SQL editor 跑 schemas/workbench_v1.sql。";
  const hint = FAIL_HINT[g.code];
  return hint ? `取数失败：${hint}（代码 ${g.code}）。` : `取数失败（代码 ${g.code}）。`;
}
function rowsOf<T extends { project_id: string | null }>(g: Got<T>, pid: string): T[] {
  return g.ok ? g.rows.filter((r) => r.project_id === pid) : [];
}
const listedOf = (g: Got<Watch24Row>, pid: string) => rowsOf(g, pid).filter((r) => r.status === "进清单");
const hitOf = (g: Got<ExposureRow>, pid: string) => rowsOf(g, pid).filter((r) => r.evening || r.weekend || r.same_acct_3d);
const shownOf = (g: Got<ContentCountRow>, pid: string) => rowsOf(g, pid).filter((r) => r.n_flag > 0);
/** mid_rank → 「前 X%」 */
const topPct = (mid: number | null): string => (mid == null ? "—" : `前 ${Math.max(1, Math.round((1 - mid) * 100))}%`);
const md = (d: string | null): string => (d ? d.slice(5) : "—");
/**
 * 块名后面跟的那一句：都没取到写失败、收起；两份里只有一份失败时写哪一份，照样展开、画取到的那一半；
 * 空的写为什么空，默认收起；有的什么都不用写 (表就在下面)，默认展开。
 */
function fold(gs: [Got<unknown>, string][], empty: boolean, reason: string): { note: string; open: boolean } {
  const bad = gs.filter(([g]) => !g.ok);
  if (bad.length === gs.length) return { note: failText(bad[0][0]), open: false };
  if (bad.length > 0) return { note: bad.map(([g, name]) => `${name}${failShort(g)}`).join("；"), open: true };
  return empty ? { note: reason, open: false } : { note: "", open: true };
}
/** 一块两份取数里失败的那一半。 */
const failShort = (g: Got<unknown>): string => (g.ok ? "" : isNotBuilt(g.code) ? "还没建" : `取数失败（代码 ${g.code}）`);
/** 这个项目的数据截至不知道、或比快照那天早时，段头写一句 (只管显示)。 */
function staleAsOf(p: StatusRow, snapDay: string): string {
  if (!p.data_as_of) return "数据截至 不知道";
  const d = bjDay(new Date(p.data_as_of));
  return d < snapDay ? `数据截至 ${md(d)}` : "";
}
/** 块 1 列出来的号：账号码 → 名字提示 (首字加 **)。别的块只有码，这个号在本项目块 1 里列着就一起写上提示。码撞了的不用。 */
type Hints = Map<string, string>;
function hintsOf(rows: AccountRow[]): Hints {
  const m: Hints = new Map();
  for (const r of rows) if (!r.code_clash) m.set(r.account_code, r.name_hint);
  return m;
}
const hintOf = (h: Hints, code: string | null) => (code ? h.get(code) : undefined);
/** 一个项目里认名字用的：v_labels 的原值 (读不到是 null，退回只画码) 和块 1 的名字提示。 */
type Names = { pid: string; labels: Labels | null; hints: Hints };
const acctLabs = (nm: Names, code: string | null) => (code && nm.labels ? nm.labels.get(labKey("a", nm.pid, code)) : undefined);
const noteLabs = (nm: Names, code: string) => (nm.labels ? nm.labels.get(labKey("n", nm.pid, code)) : undefined);
const titled = (nm: Names, code: string) => (noteLabs(nm, code) ?? []).some((x) => x.label);
function WhoIn({ nm, code, hint, bare }: { nm: Names; code: string | null; hint?: string | null; bare?: boolean }) {
  return <Who code={code} hint={hint ?? hintOf(nm.hints, code)} names={acctLabs(nm, code)} bare={bare} />;
}
function PostIn({ nm, code, day, bare }: { nm: Names; code: string; day: string | null; bare?: boolean }) {
  return <Post code={code} day={day} names={noteLabs(nm, code)} bare={bare} />;
}
/**
 * v_labels 读不到时页头那一行灰字：没建 (42P01 / 3F000) 写「还没接上」、叫人重跑 SQL；收回了 (42501, owner 跑了 REVOKE) 写「已收回」——
 * 重跑 SQL 会再授上，所以只说怎么恢复，不叫人去跑；别的写取数失败和代码。
 */
const LABELS_MISSING = "账号名和标题还没接上（要重跑一次 schemas/workbench_v1.sql）";
const LABELS_REVOKED = "账号名和标题已收回（只显示码）；要恢复再重跑 schemas/workbench_v1.sql";
function labelsNote(d: WorkbenchData): string {
  if (!d.status.ok || d.labels.ok) return "";
  if (isNotBuilt(d.labels.code)) return LABELS_MISSING;
  if (d.labels.code === "42501") return LABELS_REVOKED;
  return `账号名和标题${failText(d.labels)}`;
}
/** 块 6 读不到时页头那一行：没建 / 没授权 (SQL 还没重跑) 叫人重跑；重跑了、快照还是旧的写「下一份快照才有」。各项目里就不画这一块。 */
const POST_MISSING = "帖子状态还没建（要重跑一次 schemas/workbench_v1.sql）";
function postNote(d: WorkbenchData, projects: StatusRow[]): string {
  if (!d.status.ok) return "";
  if (!d.postStatus.ok) {
    return isNotBuilt(d.postStatus.code) || d.postStatus.code === "42501" ? POST_MISSING : `帖子状态${failText(d.postStatus)}`;
  }
  return projects.length > 0 && projects.every((p) => !p.b6) ? "帖子状态下一份快照才有" : "";
}

function Shell({ right, children }: { right?: ReactNode; children: ReactNode }) {
  return (
    <main data-theme="auto">
      <style dangerouslySetInnerHTML={{ __html: css }} />
      <p className="wb-print">内部,勿外发</p>
      <header className="wb-bar">
        <div>
          <div className="g">
            <span className="logo"><picture><source media="(prefers-color-scheme: dark)" srcSet="/brand/bywood-horizontal-white.svg" /><img src="/brand/bywood-horizontal-teal-on-light.svg" alt="BYWOOD 芭梧" width={163} height={20} /></picture></span>
            <h1>工作台</h1>
          </div>
          <div className="g">
            <Link href="/console" className="navk">座舱</Link>
            {right}
            <form action="/api/auth/logout" method="POST"><button type="submit" className="navk">登出</button></form>
          </div>
        </div>
      </header>
      <div className="wb">{children}</div>
    </main>
  );
}

function Unlock({ msg }: { msg: string | null }) {
  return (
    <Shell>
      <form method="POST" action="/console/workbench/unlock" className="wb-lock">
        <input type="password" name="password" aria-label="owner 口令" required autoFocus autoComplete="current-password" placeholder="owner 口令"
          aria-invalid={msg ? true : undefined} aria-describedby={msg ? "wb-lock-err" : undefined} />
        {msg && <p id="wb-lock-err" role="alert">{msg}</p>}
        <button type="submit" className="btn">进入</button>
      </form>
    </Shell>
  );
}

// ── 今天看 (块 3a) ───────────────────────────────────────────────────
/** 只从块 3a 已经进清单的行里挑 (不是新规则)，按 24h 评论数从多到少。大数 = 现在的评论数，条是同一个数、过了评论线变青，虚线 = 评论线。 */
function TodayTable({ rows, max, nm }: { rows: Watch24Row[]; max: number; nm: Names }) {
  const line = { "--l": (LINE / max).toFixed(4) } as React.CSSProperties;
  return (
    <table className="wt">
      <thead>
        <tr>
          <th scope="col"><span className="sr-only">帖子</span></th>
          <th scope="col"><span className="wt-v">评论</span><div className="wt-b" style={line}><span className="sr-only">（现在的），线是</span><span className="wt-l">{LINE}</span></div></th>
          <th scope="col">24h</th><th scope="col">本项目</th><th scope="col">铺评</th><th scope="col">发布</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.note_code}>
            <td><PostIn nm={nm} code={r.note_code} day={r.publish_day} bare /><span className="who"><WhoIn nm={nm} code={r.account_code} bare /></span></td>
            <td>
              <b className={fmt(r.comments_now).length > 3 ? "wt-v long" : "wt-v"}>{fmt(r.comments_now)}</b>
              <span className="sr-only">{r.over_line_now == null ? `过没过 ${LINE} 条不知道` : r.over_line_now ? `过了 ${LINE} 条` : `还没过 ${LINE} 条`}</span>
              <div className="wt-b" style={line}>
                {r.comments_now != null && <i className={r.over_line_now ? "over" : undefined} style={{ "--r": Math.min(1, r.comments_now / max).toFixed(4) } as React.CSSProperties} />}
              </div>
            </td>
            <td>{fmt(r.comments_24h)}</td>
            <td>{topPct(r.mid_rank)}</td>
            <td>{fmt(r.seeded_known)}</td>
            <td>{md(r.publish_day)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
function Today({ st, got, nm }: { st: StatusRow; got: Got<Watch24Row>; nm: Names }) {
  const listed = [...listedOf(got, st.project_id as string)].sort((x, y) => (y.comments_24h ?? -1) - (x.comments_24h ?? -1));
  if (!got.ok) return <><h3>今天看</h3><Empty>{failText(got)}</Empty></>;
  if (listed.length === 0) return <h3>今天看<span>{why(st.b3a, "近 5 天没有帖进清单")}</span></h3>;
  const max = Math.max(LINE * 1.25, ...listed.map((r) => r.comments_now ?? 0));
  const rest = listed.slice(TODAY_MAX);
  return (
    <>
      <h3>今天看</h3>
      <TodayTable rows={listed.slice(0, TODAY_MAX)} max={max} nm={nm} />
      {rest.length > 0 && <Fold className="wb-row" summary={`另 ${rest.length} 篇`}><TodayTable rows={rest} max={max} nm={nm} /></Fold>}
    </>
  );
}

// ── 块 6 帖子状态 ────────────────────────────────────────────────────
/** 块 6 的计数是 NULL = 这张表的巡查行没有那一列的值：写「待核实」，不写 0。 */
const nv = (o: Obj, k: string): number | null => {
  const v = o?.[k];
  if (v == null) return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
};
const q = (v: number | null): number | string => (v == null ? "待核实" : v);
/** 四样要管的事，先后和 SQL 里排的一样；数在 b6 的哪一格。 */
const POST_GROUPS: [string, string][] = [["置顶掉了", "pin_lost"], ["爆了没上置顶", "hot_pin_none"], ["失效", "link_dead"], ["风控中", "risk"]];
/**
 * 口径和监控面板一样：只数勾了「是否巡查」的行、按行数、选项一字不差。数是 TV 夜里同步的，面板现读飞书。
 * 一样事一栏，数就是栏头，下面是 SQL 里排好先后的那几篇 (只存前 5 行)；数是 0 的那一栏不画，不知道的写「待核实」。
 */
function PostStatus({ st, d, nm }: { st: StatusRow; d: WorkbenchData; nm: Names }) {
  const b = st.b6 ?? null;
  if (!d.postStatus.ok || !b) return null;
  const rows: PostStatusRow[] = rowsOf(d.postStatus, st.project_id as string);
  if ((nv(b, "patrolled") ?? 0) === 0) return <h3>帖子状态<span>{why(b, "没有勾「是否巡查」的行")}</span></h3>;
  const more = (nv(b, "listed") ?? rows.length) - rows.length;
  const known = POST_GROUPS.map(([g]) => g);
  const cols = [
    ...POST_GROUPS.map(([g, k]) => ({ g, n: nv(b, k), rows: rows.filter((r) => r.grp === g) })),
    // 认不出的组照样列, 不丢帖
    ...[...new Set(rows.map((r) => r.grp))].filter((g) => !known.includes(g)).map((g) => ({ g, n: null as number | null, rows: rows.filter((r) => r.grp === g) })),
  ].filter((c) => c.n !== 0 || c.rows.length > 0);
  return (
    <>
      <h3>帖子状态{cols.length === 0 && <span>四样都没有</span>}</h3>
      {cols.length > 0 && (
        <div className="wb-ps">
          {cols.map((c) => (
            <div key={c.g}>
              <b className={c.n == null ? "na" : undefined}>{q(c.n)}</b><span>{c.g}</span>
              {c.rows.length > 0 && (
                <ul>
                  {c.rows.map((r) => {
                    // 栏头已经说了的那一样不再写, 只写这篇另外还有哪几样
                    const also = (Array.isArray(r.states) ? r.states : []).filter((x) => x !== c.g && !(c.g === "爆了没上置顶" && x === "没上置顶"));
                    return <li key={r.note_code}><PostIn nm={nm} code={r.note_code} day={r.publish_day} bare /><span>{[...also, titled(nm, r.note_code) ? md(r.publish_day) : ""].filter(Boolean).join(" · ")}</span></li>;
                  })}
                </ul>
              )}
            </div>
          ))}
        </div>
      )}
      <Facts items={[
        ["巡查", nv(b, "patrolled"), "keep"], ["爆贴", q(nv(b, "hot"))], ["大爆", q(nv(b, "super_hot"))],
        ...(nv(b, "hot_rows") ? [["其中置顶成功", q(nv(b, "hot_pin_ok")), "keep"], ["其中置顶掉了", q(nv(b, "hot_pin_lost"))], ["其中没记置顶", nv(b, "hot_pin_unknown") ?? 0]] as [string, number | string, "keep"?][] : []),
        ["没列出来的", Math.max(0, more)],
      ]} />
    </>
  );
}

// ── 块 1 ─────────────────────────────────────────────────────────────
function Accounts({ st, got, nm }: { st: StatusRow; got: Got<AccountRow>; nm: Names }) {
  const b = st.b1;
  const rows = rowsOf(got, st.project_id as string);
  // 二档里本项目还没发过帖的号另收一层：二档是按账号的字面和别的项目对上的 (D-170)
  const away = rows.filter((r) => r.tier === "二档" && r.posts_here === 0);
  const here = rows.filter((r) => !(r.tier === "二档" && r.posts_here === 0));
  const f = fold([[got, ""]], rows.length === 0, why(b, "本项目没有一档、二档的号"));
  const cells = (list: AccountRow[]) => list.map((r) => [
    <WhoIn key="a" nm={nm} code={r.account_code} hint={r.name_hint} />,
    r.posts_here, r.graded_here, r.hits_here, md(r.last_post_here),
    <span key="n" className="off">{[r.other_hit ? "别的项目也爆过" : "", r.downgrade ? "本项目发过，没爆过" : "", r.code_clash ? "码撞了" : ""].filter(Boolean).join("；")}</span>,
  ]);
  return (
    <Block title="账号底子" note={f.note} open={f.open}>
      {rows.length > 0 && (
        <>
          {here.length > 0 && (
            <Table head={["账号", ["发", "r"], ["定级", "r"], ["爆", "r"], ["最近发帖", "r"], ""]}
              groups={[...new Set(here.map((r) => r.tier))].map((name) => ({ name, rows: cells(here.filter((r) => r.tier === name)) }))} />
          )}
          {away.length > 0 && (
            <Fold className="wb-row" summary={`二档里本项目没发过帖的 ${away.length} 个`}>
              <Table head={["账号", ""]} groups={[{ rows: cells(away).map((c) => [c[0], c[5]]) }]} />
            </Fold>
          )}
        </>
      )}
      {got.ok && <Facts items={[
        ["一档", n0(b, "tier1")], ["二档", n0(b, "tier2")], ["其中近 90 天发过帖", n0(b, "tier2_recent")], ["二档没列的", Math.max(0, n0(b, "tier2_recent") - n0(b, "tier2_listed"))],
        ["降档", n0(b, "downgrade")], ["近 30 天新号发的", n0(b, "new_acct_posts_30d")], ["没有账号的", n0(b, "no_acct_posts_30d")],
      ]} />}
    </Block>
  );
}

// ── 块 2 ─────────────────────────────────────────────────────────────
function Content({ st, counts, notes, nm }: { st: StatusRow; counts: Got<ContentCountRow>; notes: Got<ContentNoteRow>; nm: Names }) {
  const b = st.b2;
  const pid = st.project_id as string;
  const all = rowsOf(counts, pid);
  const shown = shownOf(counts, pid);
  // 已标的帖里一篇都没有的写法不进表；一篇都没标的写法另说「都没标」，不说成「没有」
  const none = all.filter((r) => r.n_flag === 0 && r.n_noflag > 0);
  const allUnl = all.filter((r) => r.n_flag === 0 && r.n_noflag === 0);
  const list = rowsOf(notes, pid);
  const of = (k: number, n: number) => (n > 0 ? `${k}/${n}` : "—");
  const cells = (r: ContentCountRow) => {
    const hit = (h: number, g: number) => (r.scope === "只看曝光" ? "" : of(h, g));
    return [
      r.hint,
      r.n_flag, hit(r.hits_flag, r.graded_flag), of(r.expo_hi_flag, r.expo_known_flag),
      r.n_noflag, hit(r.hits_noflag, r.graded_noflag), of(r.expo_hi_noflag, r.expo_known_noflag),
      r.n_unlabeled,
    ];
  };
  const f = fold([[counts, "计数表"], [notes, "近 14 天每篇"]], shown.length === 0 && list.length === 0, `${why(b, "近 14 天没帖")}；八种写法一篇都没有（或都没标）`);
  return (
    <Block title="写法提示" note={f.note || (word(b) === "多数帖没标" ? "多数帖没标" : "")} open={f.open}>
      {shown.length > 0 && (
        <Table
          over={<tr className="over"><td /><th scope="colgroup" colSpan={3}>有这写法</th><th scope="colgroup" colSpan={3}>没有</th><td /></tr>}
          head={["", ["篇", "r"], ["爆", "r"], ["曝光过中位数", "r"], ["篇", "r"], ["爆", "r"], ["曝光过中位数", "r"], ["没标", "r"]]}
          groups={[...new Set(shown.map((r) => r.side))].map((name) => ({ name, rows: shown.filter((r) => r.side === name).map(cells) }))}
        />
      )}
      {none.length > 0 && <p className="wb-say">一篇都没有：{none.map((r) => `${r.hint}（没标 ${r.n_unlabeled}）`).join("、")}</p>}
      {allUnl.length > 0 && <p className="wb-say">都没标，看不出有没有：{allUnl.map((r) => r.hint).join("、")}</p>}
      {list.length > 0 && (
        <Fold className="wb-row" summary={`近 14 天 ${list.length} 篇`}>
          <Table
            head={["帖子", "账号", ["发布", "r"], "写法", "没标"]}
            groups={[{ rows: list.map((r) => [
              <PostIn key="n" nm={nm} code={r.note_code} day={r.publish_day} />,
              <WhoIn key="a" nm={nm} code={r.account_code} />,
              md(r.publish_day),
              <span key="h">{r.plus_hints.map((h) => <span key={h} className="wb-tag">+ {h}</span>)}{r.minus_hints.map((h) => <span key={h} className="wb-tag minus">− {h}</span>)}</span>,
              <span key="u" className="off">{r.unlabeled.length ? `${r.body_empty ? "抽特征时正文是空的：" : ""}${r.unlabeled.join("、")}` : ""}</span>,
            ]) }]}
          />
        </Fold>
      )}
      {(counts.ok || notes.ok) && <Facts items={[
        ["已定级", n0(b, "graded_7d")], ["爆", n0(b, "hits_7d"), "keep"], ["近 14 天六维全没标", word(b) === "多数帖没标" ? `${n0(b, "notes_14d_all_unlabeled")}/${n0(b, "notes_14d")}` : 0],
        ["抽特征时正文是空的", n0(b, "body_empty")], ["其中近 14 天", n0(b, "body_empty_14d")],
      ]} />}
    </Block>
  );
}

// ── 块 3 ─────────────────────────────────────────────────────────────
/** 3a 的帖就在最上面「今天看」里，这里只写它的线和个数；表是 3b。 */
function Watch({ st, w24, w72, nm }: { st: StatusRow; w24: Got<Watch24Row>; w72: Got<Watch72Row>; nm: Names }) {
  const a = st.b3a, b = st.b3b;
  const ranked = rowsOf(w72, st.project_id as string);
  const p90 = a?.p90_now == null ? null : Number(a.p90_now);
  const line = a?.line_now == null ? null : Number(a.line_now);
  const f = fold([[w72, ""]], ranked.length === 0, why(b, "近 8 天没帖"));
  const max = Math.max(1, ...ranked.map((r) => r.impressions_72h ?? 0));
  return (
    <Block title="值得盯的帖" note={f.note} open={f.open || w24.ok}>
      {ranked.length > 0 && (
        <>
          <h4>第 4–5 天的曝光<span>本项目中位数 {fmt(st.median_impressions)}</span></h4>
          <Table
            head={["帖子", "账号", ["发布", "r"], "曝光", ["阅读", "r"], ["点击率", "r"], ["现在曝光", "r"], ["第几小时拍的", "r"]]}
            groups={[{ rows: ranked.map((r) => [
              <PostIn key="n" nm={nm} code={r.note_code} day={r.publish_day} />,
              <WhoIn key="a" nm={nm} code={r.account_code} />,
              md(r.publish_day),
              <span key="i" className="wt-m"><i style={{ width: `${(((r.impressions_72h ?? 0) / max) * 110).toFixed(0)}px` }} /><b>{fmt(r.impressions_72h)}</b></span>,
              fmt(r.reads_72h), r.ctr_72h == null ? "—" : `${(r.ctr_72h * 100).toFixed(1)}%`, fmt(r.impressions_now), r.hours_72h ?? "—",
            ]) }]}
          />
        </>
      )}
      {w72.ok && <Facts items={[
        ["近 8 天", n0(b, "recent_notes")], ["有 72h 快照", n0(b, "with_72h")], ["不到 96 小时拍、丢掉的", n0(b, "too_early")], ["没有曝光的", n0(b, "no_impressions")], ["已过中位数、不排的", n0(b, "above_median")],
      ]} />}
      {w24.ok && (
        <>
          <h4>24 小时评论数{line == null && <span>本项目更早的帖不到 {MIN_N} 篇，没有线</span>}</h4>
          <Facts items={[
            ["今天至少几条才进清单", line ?? 0], ["W-64 原写的线约", p90 != null && line != null ? Math.round(p90) : 0], ["本项目更早的帖", n0(a, "prior_now"), "keep"],
            ["近 5 天", n0(a, "recent_notes")], ["有 24h 快照", n0(a, "candidates")], ["没有快照", n0(a, "no_24h")], ["没记评论数", n0(a, "cc_null")], ["进清单", n0(a, "listed"), "keep"],
          ]} />
        </>
      )}
    </Block>
  );
}

// ── 块 4 ─────────────────────────────────────────────────────────────
function Exposure({ st, got, nm }: { st: StatusRow; got: Got<ExposureRow>; nm: Names }) {
  const b = st.b4;
  const hit = hitOf(got, st.project_id as string);
  const f = fold([[got, ""]], hit.length === 0, why(b, "近 14 天三条都没触发"));
  const dot = (on: boolean | null, word: string) => (on ? <span className="wb-yes" role="img" aria-label={word} /> : "");
  return (
    <Block title="曝光提示" note={f.note} open={f.open}>
      {hit.length > 0 && (
        <>
          <h4>中了的帖<span>本项目曝光中位数 {fmt(st.median_impressions)}</span></h4>
          <Table
            head={["帖子", "账号", ["发布", "r"], ["晚上发", "r"], ["周末发", "r"], ["同号 3 天内连发", "r"], ["现在曝光", "r"]]}
            groups={[{ rows: hit.map((r) => [
              <PostIn key="n" nm={nm} code={r.note_code} day={r.publish_day} />,
              <WhoIn key="a" nm={nm} code={r.account_code} />,
              md(r.publish_day),
              r.hour_bj == null ? <span key="h" className="off">{r.hour_status === "日期对不上" ? "日期对不上" : "不知道几点"}</span> : <span key="h">{r.evening && <>{dot(true, "晚上发")} </>}{r.hour_bj} 点</span>,
              dot(r.weekend, "周末发"), dot(r.same_acct_3d, "同号 3 天内连发"),
              fmt(r.impressions_now),
            ]) }]}
          />
        </>
      )}
      {got.ok && <Facts items={[
        ["近 14 天", n0(b, "notes_14d")], ["晚上发", n0(b, "evening")], ["周末发", n0(b, "weekend")], ["连发", n0(b, "same_acct_3d")],
        ["不知道几点发", n0(b, "hour_unknown")], ["其中日期对不上", n0(b, "date_mismatch")], ["没有账号", n0(b, "no_account")],
      ]} />}
    </Block>
  );
}

// ── 块 5 ─────────────────────────────────────────────────────────────
/** v_paid_boost_evidence 的状态词 (v1.22) → 人话。认不出的写「缺」。 */
const BOOST_MISS: Record<string, string> = {
  "missing:not_due": "还没到那天",
  "missing:before_history": "那时库里还没开始记这篇",
  "missing:no_reading_before_boost": "投流前没有读数",
  "missing:no_full_sync_that_day": "那天没跑完整同步",
  "missing:value_null": "那天快照里没有这个数",
  "missing:value_not_numeric": "那天记的不是数字",
  "missing:no_rescreenshot": "投流后没换过截图，这个数没更新",
};
const missWhy = (s: string | null): string => (s && BOOST_MISS[s]) || "缺";
function Boost({ st, got, nm }: { st: StatusRow; got: Got<BoostRow>; nm: Names }) {
  const rows = rowsOf(got, st.project_id as string);
  const f = fold([[got, ""]], rows.length === 0, why(st.b5, "近 30 天没有投流记录"));
  return (
    <Block title="投流前后" note={f.note} open={f.open}>
      {rows.length > 0 && (
        <div className="wb-curves">
          {rows.map((r) => {
            const points = [
              { label: "基线", at: -1, v: r.comments_base, s: r.comments_base_status }, { label: "当天", at: 0, v: r.comments_d0, s: r.comments_d0_status },
              { label: "第 1 天", at: 1, v: r.comments_d1, s: r.comments_d1_status }, { label: "第 3 天", at: 3, v: r.comments_d3, s: r.comments_d3_status },
              { label: "第 7 天", at: 7, v: r.comments_d7, s: r.comments_d7_status },
            ];
            const missing = [
              ...points, { label: "投流前曝光", v: r.impressions_base, s: r.impressions_base_status }, { label: "第 7 天曝光", v: r.impressions_d7, s: r.impressions_d7_status },
              { label: "投流前阅读", v: r.reads_base, s: r.reads_base_status }, { label: "第 7 天阅读", v: r.reads_d7, s: r.reads_d7_status },
            ].filter((x) => x.v == null);
            // 同一个原因只说一遍
            const by = new Map<string, string[]>();
            for (const x of missing) by.set(missWhy(x.s), [...(by.get(missWhy(x.s)) ?? []), x.label]);
            return (
              <div key={r.event_code}>
                <PostIn nm={nm} code={r.note_code} day={r.publish_day} />
                <BoostChart points={points} />
                <Facts items={[
                  ["投流日", md(r.boost_date)], ["发布后第几天", r.days_after_publish, "keep"], ["维护时铺评", r.seeded_on_maintain, "keep"],
                  ["曝光", `${fmt(r.impressions_base)} → ${fmt(r.impressions_d7)}`], ["阅读", `${fmt(r.reads_base)} → ${fmt(r.reads_d7)}`], ["事件码", r.event_code],
                ]} />
                {by.size > 0 && <p className="wb-say">{[...by].map(([w, ls]) => `${ls.join("、")}：${w}`).join("；")}</p>}
              </div>
            );
          })}
        </div>
      )}
    </Block>
  );
}

// ── 影子核对 ─────────────────────────────────────────────────────────
const MEASURE_ORDER = ["满 7 天过评论线", "已定级为爆", "满 14 天曝光过中位数", "其中有投流记录", "其中有投流或新铺评", "满 8 天这个点有数"];
const SHADOW_TITLES: [string, string][] = [
  ["1", "账号底子"], ["2", "写法提示"], ["3a", "24 小时评论数"], ["3b", "第 4–5 天的曝光"], ["4", "曝光提示"], ["5", "投流前后的数全不全"],
];
/** 一块一张表：一行一组、一列一样结果，格子里是「是 / 篇数」。不到 MIN_N 篇的格子灰着、不写占比 (数不够，不下结论)。 */
function Shadow({ got, st }: { got: Got<ShadowRow>; st: StatusRow | undefined }) {
  const rows = got.ok ? got.rows : [];
  const mo = (m: string) => {
    const i = MEASURE_ORDER.findIndex((x) => m.startsWith(x));
    return (i < 0 ? 99 : i) + (m.includes("晚记") ? 0.5 : 0);
  };
  const short = rows.filter((r) => r.n < MIN_N).length;
  const brief = !got.ok ? failText(got) : [
    st ? `${md(st.first_day)} 起 ${st.n_days} 份快照` : "",
    rows.length === 0 ? "还没有能核的结果（帖要发布满 7 天）" : short * 2 > rows.length ? `多数组不到 ${MIN_N} 篇，不下结论` : "",
  ].filter(Boolean).join("；");
  const title = <>影子核对<span>{brief}</span></>;
  if (rows.length === 0) return <section id="shadow" className="wb-sec wb-anchor"><h3 style={{ margin: 0 }}>{title}</h3></section>;
  return (
    <section id="shadow" className="wb-sec wb-anchor" style={{ paddingTop: 8, paddingBottom: 8 }}>
      <Fold className="wb-row wb-blk wb-shadow" summary={title}>
        {SHADOW_TITLES.map(([b, name]) => {
          const part = rows.filter((r) => r.block === b);
          if (part.length === 0) return <h4 key={b}>{name}<span>还没有</span></h4>;
          const measures = [...new Set(part.map((r) => r.measure))].sort((x, y) => mo(x) - mo(y));
          const key = (r: ShadowRow) => (r.rule_version === "wb-v1" ? r.grp : `${r.grp}（规则 ${r.rule_version}）`);
          return (
            <div key={b}>
              <h4>{name}</h4>
              <Table
                head={["", ...measures.map((m): [string, "r"] => [m, "r"])]}
                groups={[{ rows: [...new Set(part.map(key))].map((g) => [g, ...measures.map((m) => {
                  const r = part.find((x) => key(x) === g && x.measure === m);
                  if (!r) return "";
                  return (
                    <span key={m} className={r.n < MIN_N ? "off" : undefined}>
                      {r.n_yes}/{r.n}{r.n >= MIN_N && <b style={{ marginLeft: 10 }}>{pct(r.n_yes, r.n)}</b>}
                      {r.value != null && <> · 排序能力 {r.value}</>}
                      {r.n < MIN_N && <span className="sr-only">数不够，不下结论</span>}
                    </span>
                  );
                })]) }]}
              />
            </div>
          );
        })}
      </Fold>
    </section>
  );
}

/** 一个项目的内容：「今天看」、「帖子状态」，再是收成一排数的五块。 */
function ProjectBody({ p, d, labels }: { p: StatusRow; d: WorkbenchData; labels: Labels | null }) {
  const pid = p.project_id as string;
  const nm: Names = { pid, labels, hints: hintsOf(rowsOf(d.accounts, pid)) };
  const five: [string, number, Got<unknown>[]][] = [
    ["一档号", n0(p.b1, "tier1"), [d.accounts]], ["二档号", n0(p.b1, "tier2_listed"), [d.accounts]], ["14 天写法", n0(p.b2, "notes_14d"), [d.contentCounts, d.contentNotes]],
    ["曝光在盯", n0(p.b3b, "candidates"), [d.watch72]], ["曝光提示", n0(p.b4, "any_hint"), [d.exposure]], ["投流", n0(p.b5, "events"), [d.boost]],
  ];
  return (
    <>
      <Today st={p} got={d.watch24} nm={nm} />
      <PostStatus st={p} d={d} nm={nm} />
      <Fold className="wb-five" summary={
        <span className="wb-cells">
          {five.map(([k, v, gs]) => {
            const bad = gs.some((g) => !g.ok);
            return <span key={k}><b className={bad ? "bad" : v === 0 ? "zero" : undefined}>{bad ? "失败" : v}</b>{k}</span>;
          })}
        </span>
      }>
        <Accounts st={p} got={d.accounts} nm={nm} />
        <Content st={p} counts={d.contentCounts} notes={d.contentNotes} nm={nm} />
        <Watch st={p} w24={d.watch24} w72={d.watch72} nm={nm} />
        <Exposure st={p} got={d.exposure} nm={nm} />
        <Boost st={p} got={d.boost} nm={nm} />
      </Fold>
    </>
  );
}

/** 全页的口径，只在这一处；依据和来历在 docs/35 第 2 节。W-64 的原话从库里来 (八种写法各一句)。 */
function Caliber({ run, counts }: { run: StatusRow | undefined; counts: Got<ContentCountRow> }) {
  const w64 = counts.ok ? [...new Map(counts.rows.map((r) => [r.hint, r])).values()].sort((a, b) => a.seq - b.seq) : [];
  return (
    <div id="wb-caliber" popover="auto" className="draw" role="dialog" aria-label="口径">
      <div>
        <h2>口径</h2>
        <button type="button" className="btn sec" popoverTarget="wb-caliber" popoverTargetAction="hide">关上</button>
      </div>
      <dl>
        <dt>爆</dt>
        <dd>「爆」实际上是一条评论数线：最终评论 ≥{LINE} 条，里面有我们自己铺的评论。「过评论线」都这样读。</dd>
        <dt>今天看</dt>
        <dd>观察清单，不是加热建议。近 5 天发的帖，24 小时评论数在本项目更早的帖里排进前 10%（一样多的算一半）就进；本项目更早的帖要有 {MIN_N} 篇以上。每篇是和它自己发布日之前的帖比，和「今天至少几条」会差一点。</dd>
        <dd>清单里的高评论有一部分是我们自己铺的，进清单只说明这篇在往评论线走，不说明真实读者在涨。约两成过评论线，约五篇里四篇不会过（W-64：20–26%）。「24h」快照约在日期戳后 16 小时拍。铺评是库里已知的条数，发出时间不明。</dd>
        <dd>W-64 原写的线是第 90 百分位；这里改成按排名划，见 docs/35 第 2.3 节，要 owner 定。</dd>
        <dt>帖子状态</dt>
        <dd>只数勾了「是否巡查」的行，口径和监控面板一样。爆贴、大爆是飞书「流量状态」的选项；失效是「流量状态」里的「待确认」（12-09 以前叫「链接失效」）。每个项目最多列 5 篇。数截至 TV 夜里那次同步，监控面板上的可能更新。「待核实」是这些行没有那一格。</dd>
        <dt>账号底子</dt>
        <dd>账号底子的信号，不保证这个号发什么都会爆。一档：这个号在本项目有一篇 ≥7 天前发、定级为爆或大爆的帖，全列；二档：在同平台的其他项目有，列近 90 天发过帖的；降档：本项目发过、定级过、一篇没爆过，只给个数。新号没有底子可看。</dd>
        <dd>二档的编号是按字面和别的项目对上的，同一个编号不一定是同一个人。</dd>
        <dd>依据（W-64）：一档的号再发，过评论线 19.3% 对 8.5%，但只有 3 个项目撑着；二档 9.3% 对 6.7%，16 个项目里 13 个同向。比例是一群号的，不是哪一个号自己的。</dd>
        <dt>写法提示</dt>
        <dd>提示，不是门槛。没标的帖写「没标」，不当成「没有这种写法」。内容只能说明有没有资格，不说明会不会爆。减分写法只看曝光。</dd>
        <dd>表里的「爆」数的是定级为爆或大爆，分母是 ≥7 天前发、已定级的帖，和影子核对里的「过评论线」不是一个数；「曝光过中位数」只数 ≥14 天前发、知道曝光的帖。项目里的爆太少，只给计数，不算倍数。抽特征那一次正文是空的，品牌位置、产品角色、求助式、功效承诺都按没标算。</dd>
        {w64.map((r) => <dd key={r.hint}><b>{r.hint}</b>：{r.w64}</dd>)}
        <dt>第 4–5 天的曝光</dt>
        <dd>快照标着 72h，实际在第 4–5 天拍。近 8 天发、还没过本项目曝光中位数的按曝光排，不到 96 小时拍的丢掉。只说曝光，不说爆：W-64 里按这个排，之后曝光过中位数的排序能力约 0.81（0.5 是瞎猜）。</dd>
        <dt>曝光提示</dt>
        <dd>现在没有检验过的流量异常规则。这里只有三条发布前就知道的提示，只说曝光，不说爆。「日期对不上」是笔记 ID 的日期和记录的日期不一样，也不算周末。新帖的曝光还在涨。</dd>
        <dd>W-64（曝光过本项目中位数的机会）：晚上（18 点以后）发约 0.63 倍，周末发约 0.69 倍（同周内比约 0.79 倍），同号 3 天内连发约 0.74 倍。三条对爆都没有显著作用。</dd>
        <dt>投流前后</dt>
        <dd>近 30 天的投流。只画投流前后的数，不给效果结论。评论数里有铺评。缺的点断开，不补 0。曝光、阅读写的是投流前 → 第 7 天。</dd>
        <dt>影子核对</dt>
        <dd>全部项目合在一起，只有计数。每篇帖在同一块只算第一次出现那天，结果还不知道的不算进篇数。「过评论线」= 发布满 7 天那天评论数 ≥{LINE} 条（含铺评）；「曝光过中位数」= 满 14 天那天曝光高于本项目当天的中位数；「已定级为爆」只数定级为爆、大爆、趴的帖。灰的是不到 {MIN_N} 篇：数不够，不下结论。</dd>
        <dd>账号那张按发帖号在发布前一份快照里的档分。有投流记录或新铺评的帖另数一列：照清单去推的那篇，是被我们自己推过线的。「晚记」是满了之后晚 2 天以上才记的（多是第一份快照那天补记的）。投流那张只核数据，不核效果。</dd>
        <dt>这一页</dt>
        <dd>只读：每天一份快照，不写库、不调模型。页面上不写「建议这样做」。「—」是没有这个数，不是 0。影子期只给 owner 看{run ? `，规则 ${run.rule_version}` : ""}。</dd>
      </dl>
    </div>
  );
}

function RefreshIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M20 12a8 8 0 1 1-2.6-5.9" /><path d="M20.5 2.5v5h-5" />
    </svg>
  );
}

export default async function WorkbenchPage(props: { searchParams: Promise<{ wb?: string | string[] }> }) {
  // 第一道：团队会话 (proxy.ts 拦过一次，这里再验)。第二道：owner 会话。都过了才取数。
  const jar = await cookies();
  if (!(await verifySessionToken(jar.get(SESSION_COOKIE)?.value))) redirect("/login?next=%2Fconsole%2Fworkbench");
  if (!isWorkbenchConfigured()) notFound();
  if (!(await verifyWorkbenchToken(jar.get(WB_COOKIE)?.value))) {
    const sp = await props.searchParams;
    return <Unlock msg={sp?.wb === "bad" ? "口令不对。" : sp?.wb === "wait" ? "连错太多次，5 分钟后再试（同一个网络的人一起算）。" : null} />;
  }

  const d = await getWorkbenchData();
  const today = bjToday();
  const run = d.status.ok ? d.status.rows[0] : undefined;
  const projects = d.status.ok ? d.status.rows.filter((r) => r.project_id) : [];
  const age = run ? daysBetween(run.day, today) : 0;
  // 名字只在服务端用：v_labels 的行建成 Map，画进格子里的字和链接 (读不到是 null，照第 1 步只画码)
  const labels = d.labels.ok ? labelsOf(d.labels.rows) : null;
  const notes = [labelsNote(d), postNote(d, projects)].filter(Boolean);

  // 一周以上没发帖的项目收到最后 (按最近一篇的北京日期到今天算；只管显示, 不进规则)
  const idleOf = (p: StatusRow) => (p.last_post_day ? daysBetween(p.last_post_day, today) : null);
  const isIdle = (p: StatusRow) => (idleOf(p) ?? 0) >= IDLE_DAYS;
  const listedN = (p: StatusRow) => listedOf(d.watch24, p.project_id as string).length;
  const postsN = (p: StatusRow) => (d.postStatus.ok ? nv(p.b6 ?? null, "listed") ?? 0 : 0);
  // 有事 = 有进清单的帖，或帖子状态列得出行；清单没取到时不敢说没事，照样展开 (那里写着失败)
  const busy = (p: StatusRow) => !isIdle(p) && (!d.watch24.ok || listedN(p) > 0 || postsN(p) > 0);
  const big = projects.filter(busy);
  const quiet = [...projects.filter((p) => !isIdle(p) && !busy(p)), ...projects.filter(isIdle)];
  const label = (p: StatusRow) => {
    const s = consoleLabel({ project_id: p.project_id as string });
    return s === p.project_id ? "" : s;
  };

  const shot = run ? bjTime(run.taken_at) : "—";
  const right = (
    <Link href="/console/workbench" className={`navk${!run || age > 0 ? " late" : ""}`} aria-label={`快照 ${shot}（北京），点一下重读`} title={`快照 ${shot}（北京），点一下重读`}>
      {run && age === 0 ? shot.split(" ")[1] : shot}<RefreshIcon />
    </Link>
  );
  return (
    <Shell right={right}>
      {age > 0 && <p className="wb-warn" role="status">快照是 {age} 天前的，下面都是那天的数。</p>}
      {notes.map((x) => <p key={x} className="wb-note">{x}</p>)}

      {!d.status.ok ? (
        <p className="wb-warn bad" role="alert">{failText(d.status)}</p>
      ) : !run ? (
        <section className="wb-sec"><Empty>还没有快照：SQL 已经跑了，但还没拍过一次 (select truth_vault.workbench_take_snapshot();)。</Empty></section>
      ) : projects.length === 0 ? (
        <section className="wb-sec"><Empty>快照里没有活跃项目（近 30 天没有一个项目有帖）。</Empty></section>
      ) : (
        <>
          {big.length > 1 && d.watch24.ok && (
            <nav className="wb-cut" aria-label="今天有事的项目">
              {big.map((p) => {
                const n = listedN(p) + postsN(p);
                return <Link key={p.project_id} href={`#p-${p.project_id}`} style={{ "--n": n } as React.CSSProperties}><span>{p.project_id}</span><b>{n}</b></Link>;
              })}
            </nav>
          )}
          {big.map((p) => {
            const pid = p.project_id as string;
            const n = idleOf(p);
            const asOf = staleAsOf(p, run.day);
            return (
              <section key={pid} id={`p-${pid}`} className="wb-sec wb-anchor">
                <div className="wb-head">
                  <h2>{pid}{label(p) && <span>{label(p)}</span>}</h2>
                  <p className="wb-when" title={`数据截至 ${bjTime(p.data_as_of)}`}>
                    30 天 {p.posts_30d ?? 0} 篇 · 最近 {md(p.last_post_day)}{n != null && n >= 3 ? `（${n} 天没发帖）` : ""}{asOf && <> · <b className="wb-nw">{asOf}</b></>}
                  </p>
                </div>
                <ProjectBody p={p} d={d} labels={labels} />
              </section>
            );
          })}
          {quiet.length > 0 && (
            <section className="wb-sec wb-quiet" style={{ paddingTop: 8, paddingBottom: 8 }}>
              <h2 className="sr-only">今天没有要看的项目</h2>
              {quiet.map((p) => {
                const pid = p.project_id as string;
                const n = idleOf(p), k = listedN(p), ps = postsN(p), asOf = staleAsOf(p, run.day);
                return (
                  <Fold key={pid} className="wb-row" summary={<>
                    <span><b>{pid}</b> {label(p)}</span>
                    <span>
                      {isIdle(p) ? `${n} 天没发帖` : `最近 ${md(p.last_post_day)}，${why(p.b3a, "近 5 天没有帖进清单")}`}
                      {asOf && <> · <span className="wb-nw wb-late">{asOf}</span></>}
                    </span>
                    <span>{(k > 0 || ps > 0) && <em>{[k > 0 ? `今天看 ${k} 篇` : "", ps > 0 ? `帖子状态 ${ps} 篇` : ""].filter(Boolean).join(" · ")}</em>}</span>
                  </>}>
                    <ProjectBody p={p} d={d} labels={labels} />
                  </Fold>
                );
              })}
            </section>
          )}
          <Shadow got={d.shadow} st={run} />
        </>
      )}
      <footer className="wb-end"><button type="button" className="btn sec" popoverTarget="wb-caliber">口径</button></footer>
      <Caliber run={run} counts={d.contentCounts} />
    </Shell>
  );
}
