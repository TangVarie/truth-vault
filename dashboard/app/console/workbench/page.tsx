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
  BG, BORD, CORAL, INKC, MUTE, SAGE, Block, BoostChart, Empty, Fold, Post, Table, Who, css, fmt, labKey, labelsOf, pct, sans,
  type Labels,
} from "./_components/ui";

/**
 * /console/workbench = 工作台 (W-63, D-169, docs/35)。影子期只给 owner 看：团队闸 + owner 闸，第二道口令没配就是 404。
 * 只读：不写库、不存标记、不调模型；没有按钮、没有输入框 (除了 owner 口令)。数据是每天一份的快照, 读 workbench.v_* 十一个视图 (十个只出码 + v_labels)。
 * 账号名和帖子标题 (W-63 第 2 步, docs/35 第 3.3 节) 读 v_labels: 在服务端建一个 Map (键 kind:项目:码), 画进账号格和帖子格;
 * 读不到 (没建 / 收回了) 就照第 1 步只画码, 页头多一行灰字 (两种写法不一样: 收回了不叫人重跑 SQL, 重跑会再授上)。
 * 名字只画成格子里的字和链接: 不进 title=、data-*、localStorage,
 * 不交给浏览器端组件 (Next 内联在页面里的那份页面数据和 HTML 是同一份字, 码也一直在里面)。
 * 样子 (docs/35 第 5 节)：每个项目先一张「今天看这几条」短卡 (只从块 3a 已经进清单的行里挑, 最多 5 行, 不是新规则),
 * 再一张「帖子状态」短卡 (块 6: 一行计数 + 最多 5 行, 口径和监控面板一样; 读不到就不画, 页头写一句), 五块收在「展开五块」里, 每块收起时那一行写几行或为什么空。一周以上没发帖的项目收成一行放最后。这些只管显示, 不碰规则。
 */
export const metadata: Metadata = { robots: { index: false, follow: false }, title: "工作台 · 内部座舱" };
export const dynamic = "force-dynamic";

const LINE = 45;
const MIN_N = 20;
const TODAY_MAX = 5; // 「今天看这几条」最多几行 (只是显示条数, 不是门槛)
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
  if (!iso) return "不知道";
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
 * 块收起时那一行：都取数失败写失败、收起；两份里一份失败时 count 里已经写了哪一半失败 (failShort)，照样展开、画取到的那一半；
 * 空的写「空：为什么」，默认收起；有的写计数，默认展开。
 */
function fold(gs: Got<unknown>[], empty: boolean, reason: string, count: string): { note: string; open: boolean } {
  const bad = gs.find((g) => !g.ok);
  if (bad && gs.every((g) => !g.ok)) return { note: failText(bad), open: false };
  if (bad) return { note: count, open: true };
  return empty ? { note: `空：${reason}`, open: false } : { note: count, open: true };
}
/** 一块两份取数里失败的那一半，在收起那一行的写法。 */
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
function WhoIn({ nm, code, hint }: { nm: Names; code: string | null; hint?: string | null }) {
  return <Who code={code} hint={hint ?? hintOf(nm.hints, code)} names={acctLabs(nm, code)} />;
}
function PostIn({ nm, code, day }: { nm: Names; code: string; day: string | null }) {
  return <Post code={code} day={day} names={noteLabs(nm, code)} />;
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

function navPill(): React.CSSProperties {
  return { border: "1.5px solid rgba(255,255,255,0.18)", borderRadius: 999, padding: "5px 14px", fontSize: 12.5, fontWeight: 600, color: "#fff", textDecoration: "none", background: "transparent", cursor: "pointer" };
}

function Shell({ children }: { children: ReactNode }) {
  return (
    <main style={{ minHeight: "100vh", background: BG, color: "#fff", fontFamily: sans }}>
      <style dangerouslySetInnerHTML={{ __html: css }} />
      <div style={{ position: "sticky", top: 0, zIndex: 40, background: "rgba(10,10,11,0.85)", backdropFilter: "blur(8px)", borderBottom: `1px solid ${BORD}`, marginBottom: 8 }}>
        <div style={{ maxWidth: 1280, margin: "0 auto", padding: "12px 20px", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
          <Link href="/console" style={{ fontWeight: 800, fontSize: 17, color: "#fff", textDecoration: "none" }}>BYWOOD <span style={{ color: "#6b7280" }}>· 工作台</span></Link>
          <div style={{ display: "flex", gap: 8 }}>
            <Link href="/console" style={navPill()}>回座舱</Link>
            <form action="/api/auth/logout" method="POST"><button type="submit" style={navPill()}>登出</button></form>
          </div>
        </div>
      </div>
      <div className="wb">{children}</div>
    </main>
  );
}

function Unlock({ msg }: { msg: string | null }) {
  return (
    <Shell>
      <section className="wb-sec" style={{ maxWidth: 420 }}>
        <h2>工作台</h2>
        <p className="wb-sub">影子期只给 owner 看。请输入 owner 口令。</p>
        <form method="POST" action="/console/workbench/unlock" style={{ marginTop: 14, display: "flex", flexDirection: "column", gap: 10 }}>
          <input type="password" name="password" aria-label="owner 口令" required autoComplete="current-password" placeholder="owner 口令"
            style={{ borderRadius: 12, border: `1px solid ${BORD}`, background: "rgba(0,0,0,0.3)", color: "#fff", padding: "10px 12px", fontSize: 14 }} />
          <button type="submit" style={{ borderRadius: 12, border: 0, background: CORAL, color: INKC, padding: "10px 12px", fontWeight: 700, fontSize: 14, cursor: "pointer" }}>进入</button>
        </form>
        {msg && <p className="wb-mute" style={{ color: CORAL }}>{msg}</p>}
      </section>
    </Shell>
  );
}

// ── 块 1 ─────────────────────────────────────────────────────────────
function Accounts({ st, got, nm }: { st: StatusRow; got: Got<AccountRow>; nm: Names }) {
  const b = st.b1;
  const rows = rowsOf(got, st.project_id as string);
  const left = n0(b, "tier2_recent") - n0(b, "tier2_listed");
  // 二档里本项目还没发过帖的号另收一层：二档是按账号的字面和别的项目对上的 (D-170)
  const away = rows.filter((r) => r.tier === "二档" && r.posts_here === 0);
  const here = rows.filter((r) => !(r.tier === "二档" && r.posts_here === 0));
  const reason = why(b, "本项目没有一档、二档的号");
  const f = fold([got], rows.length === 0, reason,
    `一档 ${n0(b, "tier1")} 个；二档列了 ${n0(b, "tier2_listed")} 个，其中本项目发过帖的 ${rows.filter((r) => r.tier === "二档" && r.posts_here > 0).length} 个`);
  const table = (list: AccountRow[]) => (
    <Table
      head={["档", "账号", "本项目 发 / 定级 / 爆", "本项目最近一次发帖", "备注"]}
      rows={list.map((r) => [
        r.tier,
        <WhoIn key="a" nm={nm} code={r.account_code} hint={r.name_hint} />,
        <span key="n" className="code">{`${r.posts_here} / ${r.graded_here} / ${r.hits_here}`}</span>,
        r.last_post_here ?? "本项目还没发过",
        [r.other_hit ? "别的项目也爆过" : "", r.downgrade ? "本项目发过，没爆过" : "", r.code_clash ? "码撞了" : ""].filter(Boolean).join("；") || "—",
      ])}
    />
  );
  return (
    <Block title="1 · 账号底子" note={f.note} open={f.open} lead="账号底子的信号，不保证这个号发什么都会爆。一档：这个号在本项目有一篇 ≥7 天前发、定级为爆或大爆的帖；二档：在同平台的其他项目有。">
      {!got.ok ? <Empty>{failText(got)}</Empty> : rows.length === 0 ? <Empty>{reason}</Empty> : (
        <>
          {here.length > 0 && table(here)}
          {away.length > 0 && (
            <Fold className="sub" summary={`二档里本项目还没发过帖的 ${away.length} 个（编号是按字面和别的项目对上的，同一个编号不一定是同一个人）`}>
              {table(away)}
            </Fold>
          )}
        </>
      )}
      <Fold className="sub" summary="口径和依据（个数、降档、新号、W-64 的比例）">
        <p className="wb-mute">
          一档 {n0(b, "tier1")} 个（全列）；二档 {n0(b, "tier2")} 个，其中近 90 天发过帖的 {n0(b, "tier2_recent")} 个，列了 {n0(b, "tier2_listed")} 个
          {left > 0 ? `，还有 ${left} 个没列` : ""}；降档 {n0(b, "downgrade")} 个（本项目发过、定级过、一篇没爆过，只给个数）。
          近 30 天本项目有 {n0(b, "new_acct_posts_30d")} 篇是新号发的，新号没有底子可看；{n0(b, "no_acct_posts_30d")} 篇没有账号。
        </p>
        <p className="wb-mute">依据（W-64）：一档的号再发，过评论线 19.3% 对 8.5%，但只有 3 个项目撑着；二档 9.3% 对 6.7%，16 个项目里 13 个同向。比例是一群号的，不是哪一个号自己的。</p>
      </Fold>
    </Block>
  );
}

// ── 块 2 ─────────────────────────────────────────────────────────────
function Content({ st, counts, notes, nm }: { st: StatusRow; counts: Got<ContentCountRow>; notes: Got<ContentNoteRow>; nm: Names }) {
  const b = st.b2;
  const pid = st.project_id as string;
  const all = rowsOf(counts, pid);
  const shown = shownOf(counts, pid);
  // 已标的帖里一篇都没有的写法不列；一篇都没标的写法另说「都没标」，不说成「没有」
  const none = all.filter((r) => r.n_flag === 0 && r.n_noflag > 0);
  const allUnl = all.filter((r) => r.n_flag === 0 && r.n_noflag === 0);
  const list = rowsOf(notes, pid);
  const both = (r: ContentCountRow, yes: boolean) => {
    const n = yes ? r.n_flag : r.n_noflag;
    const g = yes ? r.graded_flag : r.graded_noflag, h = yes ? r.hits_flag : r.hits_noflag;
    const k = yes ? r.expo_known_flag : r.expo_known_noflag, e = yes ? r.expo_hi_flag : r.expo_hi_noflag;
    const expo = `曝光知道的 ${k} 篇里过中位数 ${e} 篇`;
    return r.scope === "只看曝光" ? `${n} 篇；${expo}` : `${n} 篇；已定级 ${g} 篇里爆 ${h} 篇；${expo}`;
  };
  const f = fold([counts, notes], shown.length === 0 && list.length === 0,
    `${why(b, "近 14 天没帖")}；本项目没有一篇带这八种写法（或都没标）`,
    [
      notes.ok ? `近 14 天 ${list.length} 篇` : `近 14 天每篇${failShort(notes)}`,
      counts.ok ? `${shown.length} 种写法有计数` : `计数表${failShort(counts)}`,
      word(b) === "多数帖没标" ? "多数帖没标" : "",
    ].filter(Boolean).join("；"));
  return (
    <Block title="2 · 写法提示" note={f.note} open={f.open} lead="提示，不是门槛。没标的帖写「没标」，不当成「没有这种写法」。内容只能说明有没有资格，不说明会不会爆。">
      {!counts.ok ? <Empty>{failText(counts)}</Empty> : shown.length === 0 ? <Empty>本项目没有一篇带这八种写法（或都没标）。</Empty> : (
        <Table
          head={["写法", "加分 / 减分", "有这写法", "没有", "没标"]}
          rows={shown.map((r) => [r.hint, r.side, both(r, true), both(r, false), `${r.n_unlabeled} 篇`])}
        />
      )}
      {none.length > 0 && (
        <p className="wb-mute">本项目已标的帖里一篇都没有的写法不列：{none.map((r) => `${r.hint}（没标 ${r.n_unlabeled} 篇）`).join("、")}。</p>
      )}
      {allUnl.length > 0 && <p className="wb-mute">本项目的帖都没标、看不出有没有的写法：{allUnl.map((r) => r.hint).join("、")}。</p>}
      <Fold className="sub" summary={`近 14 天每篇（${notes.ok ? `${list.length} 篇` : "取数失败"}）`}>
        {word(b) === "多数帖没标" && (
          <p className="wb-mute">多数帖没标：近 14 天 {n0(b, "notes_14d")} 篇里 {n0(b, "notes_14d_all_unlabeled")} 篇六维全没标。</p>
        )}
        {!notes.ok ? <Empty>{failText(notes)}</Empty> : list.length === 0 ? <Empty>近 14 天没帖。</Empty> : (
          <Table
            head={["帖子", "账号", "发布日期", "加分写法", "减分写法（只看曝光）", "没标"]}
            rows={list.map((r) => [
              <PostIn key="n" nm={nm} code={r.note_code} day={r.publish_day} />,
              <WhoIn key="a" nm={nm} code={r.account_code} />,
              r.publish_day,
              r.plus_hints.length ? r.plus_hints.map((h) => <span key={h} className="wb-tag">{h}</span>) : "—",
              r.minus_hints.length ? r.minus_hints.map((h) => <span key={h} className="wb-tag">{h}</span>) : "—",
              r.unlabeled.length ? `${r.body_empty ? "抽特征时正文是空的：" : ""}${r.unlabeled.join("、")}` : "—",
            ])}
          />
        )}
      </Fold>
      <Fold className="sub" summary="口径和依据（「爆」怎么数、W-64 跨项目的倍数）">
        <p className="wb-mute">
          本项目 ≥7 天前发、已定级的帖 {n0(b, "graded_7d")} 篇，其中爆 {n0(b, "hits_7d")} 个。
          {n0(b, "hits_7d") < 10 ? "项目内的爆太少，计数表只看计数，不算倍数。" : "计数表只给计数，倍数看下面 W-64 那一列。"}
          计数表的「爆」数的是定级为爆或大爆（≥7 天前发、已定级的帖），和影子核对里的「过评论线」（满 7 天那天评论数 ≥{LINE} 条）不是一个数；
          「曝光过中位数」只数 ≥14 天前发的帖。
        </p>
        {n0(b, "body_empty") > 0 && (
          <p className="wb-mute">
            本项目有 {n0(b, "body_empty")} 篇抽特征那一次正文是空的（正文后来才补、还没重抽；近 14 天 {n0(b, "body_empty_14d")} 篇）。
            这几篇的品牌位置、产品角色、求助式、功效承诺都按没标算，不算「不提品牌」。
          </p>
        )}
        {shown.length > 0 && (
          <Table
            head={["写法", "W-64（跨项目）"]}
            rows={shown.map((r) => [r.hint, <span key="w" style={{ whiteSpace: "normal" }}>{r.w64}</span>])}
          />
        )}
      </Fold>
    </Block>
  );
}

// ── 块 3 ─────────────────────────────────────────────────────────────
function Watch({ st, w24, w72, nm }: { st: StatusRow; w24: Got<Watch24Row>; w72: Got<Watch72Row>; nm: Names }) {
  const a = st.b3a, b = st.b3b;
  const pid = st.project_id as string;
  const listed = listedOf(w24, pid);
  const ranked = rowsOf(w72, pid);
  const p90 = a?.p90_now == null ? null : Number(a.p90_now);
  const line = a?.line_now == null ? null : Number(a.line_now);
  const why3a = why(a, "近 5 天没有帖进清单"), why3b = why(b, "近 8 天没帖");
  const f = fold([w24, w72], listed.length === 0 && ranked.length === 0, `3a ${why3a}；3b ${why3b}`,
    `${w24.ok ? `3a 进清单 ${listed.length} 篇` : `3a ${failShort(w24)}`}；${w72.ok ? `3b 排了 ${ranked.length} 篇` : `3b ${failShort(w72)}`}`);
  return (
    <Block title="3 · 值得盯的帖" note={f.note} open={f.open} lead="观察清单，不是加热建议。清单里的高评论有一部分是我们自己铺的，进清单只说明这篇在往评论线走，不说明真实读者在涨。">
      <h4>3a · 24 小时评论数</h4>
      {!w24.ok ? <Empty>{failText(w24)}</Empty> : listed.length === 0 ? <Empty>{why3a}</Empty> : (
        <Table
          head={["帖子", "账号", "发布日期", "24h 评论数", "在本项目的位置", "现在评论数", `现在过没过 ${LINE} 条`, "已知铺评条数（发出时间不明）"]}
          rows={listed.map((r) => [
            <PostIn key="n" nm={nm} code={r.note_code} day={r.publish_day} />,
            <WhoIn key="a" nm={nm} code={r.account_code} />,
            r.publish_day,
            <span key="c" className="num">{fmt(r.comments_24h)}</span>,
            topPct(r.mid_rank),
            <span key="m" className="num">{fmt(r.comments_now)}</span>,
            r.over_line_now == null ? "不知道" : r.over_line_now ? "过了" : "没过",
            <span key="s" className="num">{r.seeded_known}</span>,
          ])}
        />
      )}
      <h4>3b · 第 4–5 天的曝光（快照标着 72h）</h4>
      {!w72.ok ? <Empty>{failText(w72)}</Empty> : ranked.length === 0 ? <Empty>{why3b}</Empty> : (
        <Table
          head={["排名", "帖子", "账号", "发布日期", "第 4–5 天的曝光（快照标着 72h）", "阅读", "点击率", "快照在第几小时", "现在曝光（新帖还在涨）", "本项目曝光中位数"]}
          rows={ranked.map((r) => [
            r.rank_in_project,
            <PostIn key="n" nm={nm} code={r.note_code} day={r.publish_day} />,
            <WhoIn key="a" nm={nm} code={r.account_code} />,
            r.publish_day,
            <span key="i" className="num">{fmt(r.impressions_72h)}</span>,
            <span key="r" className="num">{fmt(r.reads_72h)}</span>,
            r.ctr_72h == null ? "缺" : `${(r.ctr_72h * 100).toFixed(1)}%`,
            r.hours_72h ?? "缺",
            <span key="w" className="num">{fmt(r.impressions_now)}</span>,
            <span key="m" className="num">{fmt(r.median_impressions)}</span>,
          ])}
        />
      )}
      <Fold className="sub" summary="口径和依据（线怎么划、W-64 的 20–26%、排序能力）">
        <p className="wb-mute">
          3a：近 5 天 {n0(a, "recent_notes")} 篇，有 24h 快照 {n0(a, "candidates")} 篇（没有 24h 快照 {n0(a, "no_24h")} 篇
          {n0(a, "cc_null") ? `，24h 没记评论数 ${n0(a, "cc_null")} 篇` : ""}），进清单 {n0(a, "listed")} 篇。
          规则：24h 评论数在本项目更早的帖里排进前 10%（一样多的算一半），本项目更早的帖要有 {MIN_N} 篇以上。
          {line == null
            ? `本项目更早的帖只有 ${n0(a, "prior_now")} 篇有 24h 评论数，不到 ${MIN_N} 篇，没有线。`
            : `按今天本项目更早的 ${n0(a, "prior_now")} 篇算，24h 至少 ${line} 条评论才进清单；每篇是和它自己发布日之前的帖比，线会差一点。`}
          {p90 != null && line != null
            ? `W-64 原写的线是第 90 百分位，今天约 ${Math.round(p90)} 条；这里改成按排名划，见 docs/35 第 2.3 节，要 owner 定。`
            : ""}
        </p>
        <p className="wb-mute">进清单的帖里约两成过评论线，约五篇里四篇不会过（W-64：20–26%）。「24h」快照约在日期戳后 16 小时拍。</p>
        <p className="wb-mute">
          3b：近 8 天 {n0(b, "recent_notes")} 篇，有「72h」快照 {n0(b, "with_72h")} 篇；不到 96 小时拍的丢掉 {n0(b, "too_early")} 个，没有曝光的 {n0(b, "no_impressions")} 个，
          已经过了本项目曝光中位数的 {n0(b, "above_median")} 个不排。只说曝光，不说爆：W-64 里按这个排，之后曝光过中位数的排序能力约 0.81（0.5 是瞎猜）。
        </p>
      </Fold>
    </Block>
  );
}

// ── 块 4 ─────────────────────────────────────────────────────────────
function Exposure({ st, got, nm }: { st: StatusRow; got: Got<ExposureRow>; nm: Names }) {
  const b = st.b4;
  const hit = hitOf(got, st.project_id as string);
  const which = (r: ExposureRow) => [r.evening ? "晚上发" : "", r.weekend ? "周末发" : "", r.same_acct_3d ? "同号 3 天内连发" : ""].filter(Boolean);
  const reason = why(b, "近 14 天三条都没触发");
  const f = fold([got], hit.length === 0, reason, `近 14 天 ${n0(b, "notes_14d")} 篇里中了提示的 ${hit.length} 篇`);
  return (
    <Block title="4 · 曝光提示" note={f.note} open={f.open} lead="现在没有检验过的流量异常规则。这里只有三条发布前就知道的提示，只说曝光，不说爆。">
      {!got.ok ? <Empty>{failText(got)}</Empty> : hit.length === 0 ? <Empty>{reason}</Empty> : (
        <Table
          head={["帖子", "账号", "发布日期", "中了哪条", "几点发（北京）", "现在曝光 / 本项目中位数（新帖还在涨）"]}
          rows={hit.map((r) => [
            <PostIn key="n" nm={nm} code={r.note_code} day={r.publish_day} />,
            <WhoIn key="a" nm={nm} code={r.account_code} />,
            r.publish_day,
            which(r).map((h) => <span key={h} className="wb-tag">{h}</span>),
            r.hour_bj == null ? (r.hour_status === "日期对不上" ? "日期对不上" : "不知道几点发") : `${r.hour_bj} 点`,
            <span key="i" className="num">{`${fmt(r.impressions_now)} / ${fmt(r.median_impressions)}`}</span>,
          ])}
        />
      )}
      <Fold className="sub" summary="口径和依据（几篇不知道几点发、W-64 的倍数）">
        <p className="wb-mute">
          近 14 天 {n0(b, "notes_14d")} 篇：北京时间 18 点以后发 {n0(b, "evening")} 篇，周末发 {n0(b, "weekend")} 篇，同号 3 天内连发 {n0(b, "same_acct_3d")} 篇。
          不知道几点发 {n0(b, "hour_unknown")} 篇（其中笔记 ID 的日期和记录的日期对不上 {n0(b, "date_mismatch")} 篇，这些也不算周末）；没有账号 {n0(b, "no_account")} 篇。
        </p>
        <p className="wb-mute">W-64（曝光过本项目中位数的机会）：晚上发约 0.63 倍，周末发约 0.69 倍（同周内比约 0.79 倍），同号 3 天内连发约 0.74 倍。三条对爆都没有显著作用。</p>
      </Fold>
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
  const miss = (label: string, v: number | null, s: string | null) => (v == null ? `${label}（${missWhy(s)}）` : "");
  const val = (v: number | null, s: string | null) => (v == null ? `缺（${missWhy(s)}）` : fmt(v));
  const reason = why(st.b5, "近 30 天没有投流记录");
  const f = fold([got], rows.length === 0, reason, `近 30 天 ${rows.length} 个投流事件`);
  return (
    <Block title="5 · 投流前后" note={f.note} open={f.open} lead="只画投流前后的数，不给效果结论。评论数里有铺评，图下写明维护时铺了几条。缺的点断开，不补 0。">
      {!got.ok ? <Empty>{failText(got)}</Empty> : rows.length === 0 ? <Empty>{reason}</Empty> : (
        <div className="wb-curves">
          {rows.map((r) => {
            const missing = [
              miss("基线", r.comments_base, r.comments_base_status), miss("当天", r.comments_d0, r.comments_d0_status),
              miss("第 1 天", r.comments_d1, r.comments_d1_status), miss("第 3 天", r.comments_d3, r.comments_d3_status),
              miss("第 7 天", r.comments_d7, r.comments_d7_status),
            ].filter(Boolean);
            return (
              <div key={r.event_code} className="wb-curve">
                <div className="wb-mute" style={{ marginTop: 0 }}><PostIn nm={nm} code={r.note_code} day={r.publish_day} /> · 事件码<span className="code-dim">{r.event_code}</span> · 评论数</div>
                <BoostChart points={[
                  { label: "基线", at: -1, v: r.comments_base }, { label: "当天", at: 0, v: r.comments_d0 },
                  { label: "第 1 天", at: 1, v: r.comments_d1 }, { label: "第 3 天", at: 3, v: r.comments_d3 },
                  { label: "第 7 天", at: 7, v: r.comments_d7 },
                ]} />
                <p className="wb-mute">
                  投流日 {r.boost_date}；发布日 {r.publish_day ?? "不知道"}；发布后第 {r.days_after_publish ?? "?"} 天投。
                  {r.seeded_on_maintain == null ? "维护时铺了几条评论：不知道。" : `维护时铺了 ${r.seeded_on_maintain} 条评论。`}
                </p>
                <p className="wb-mute">
                  曝光：投流前 {val(r.impressions_base, r.impressions_base_status)}，第 7 天 {val(r.impressions_d7, r.impressions_d7_status)}；
                  阅读：投流前 {val(r.reads_base, r.reads_base_status)}，第 7 天 {val(r.reads_d7, r.reads_d7_status)}。
                </p>
                {missing.length > 0 && <p className="wb-mute">评论数缺的点：{missing.join("，")}</p>}
              </div>
            );
          })}
        </div>
      )}
    </Block>
  );
}

// ── 影子核对 ─────────────────────────────────────────────────────────
const SHADOW_ORDER = ["1", "2", "3a", "3b", "4", "5"];
const MEASURE_ORDER = ["满 7 天过评论线", "已定级为爆", "满 14 天曝光过中位数", "其中有投流记录", "其中有投流或新铺评", "满 8 天这个点有数"];
const SHADOW_TITLES: Record<string, string> = {
  "1": "块 1 · 发帖号在发布前一份快照里的档",
  "2": "块 2 · 每种写法 有 / 没有 / 没标",
  "3a": "块 3a · 24 小时评论数（W-64：进清单的过线比例约 20–26%）",
  "3b": "块 3b · 第 4–5 天的曝光（说明那一列的排序能力：0.5 是瞎猜，W-64 约 0.81）",
  "4": "块 4 · 三条发布前提示",
  "5": "块 5 · 投流前后的数据全不全（只核数据，不核效果）",
};
function Shadow({ got, st }: { got: Got<ShadowRow>; st: StatusRow | undefined }) {
  const rows = got.ok ? got.rows : [];
  const blocks = SHADOW_ORDER;
  const mo = (m: string) => {
    const i = MEASURE_ORDER.findIndex((x) => m.startsWith(x));
    return (i < 0 ? 99 : i) + (m.includes("晚记") ? 0.5 : 0);
  };
  // 收起时那一行：几份快照、哪几块有数、多数组够不够 20 篇 (只是计数, 不下结论)
  const has = blocks.filter((b) => rows.some((r) => r.block === b));
  const not = blocks.filter((b) => !has.includes(b));
  const short = rows.filter((r) => r.n < MIN_N).length;
  const brief = !got.ok ? failText(got) : [
    st ? `${md(st.first_day)} 起 ${st.n_days} 份快照` : "",
    rows.length === 0 ? "还没有能核的结果" : `块 ${has.join("、")} 有数${not.length ? `，块 ${not.join("、")} 还没有` : ""}`,
    rows.length === 0 ? "" : short * 2 > rows.length ? `多数组不到 ${MIN_N} 篇，不下结论` : short > 0 ? `${short} 组不到 ${MIN_N} 篇` : "",
  ].filter(Boolean).join("；");
  return (
    <section id="shadow" className="wb-sec wb-anchor">
      <Fold className="shadow" summary={<>影子核对 <span className="n">（{brief}）</span></>}>
        <p className="wb-sub">
          全部项目合在一起，只有计数。每篇帖在同一块只算第一次出现那天。「过评论线」= 发布满 7 天那天评论数 ≥{LINE} 条（含铺评）；
          「曝光过中位数」= 满 14 天那天曝光高于本项目当天的中位数。结果还不知道的不算进篇数。篇数不到 {MIN_N} 写「数不够，不下结论」。
          影子期有投流记录或新铺评的帖另数一行：照清单去推的那篇，是被我们自己推过线的。
          满了之后晚 2 天以上才记的（多是第一份快照那天补记的），数是晚几天的，「看什么」带「晚记」单独一行。
          「已定级为爆」只数定级为爆、大爆、趴的帖，没定级的不算进篇数。
        </p>
        {st && <p className="wb-mute">影子期从 {st.first_day} 起，共 {st.n_days} 份快照。</p>}
        {!got.ok ? <Empty>{failText(got)}</Empty> : rows.length === 0 ? <Empty>还没有能核的结果（帖要发布满 7 天）。</Empty> : blocks.map((b) => {
          const inBlock = rows.filter((r) => r.block === b);
          const gi = (g: string) => inBlock.findIndex((r) => r.grp === g);
          const part = [...inBlock].sort((x, y) => gi(x.grp) - gi(y.grp) || mo(x.measure) - mo(y.measure));
          if (part.length === 0) return <div key={b}><h4>{SHADOW_TITLES[b]}</h4><Empty>还没有。</Empty></div>;
          return (
            <div key={b}>
              <h4>{SHADOW_TITLES[b]}</h4>
              <Table
                head={["组", "看什么", "篇数", "是", "占比", "说明"]}
                rows={part.map((r) => [
                  r.grp, r.measure, <span key="n" className="num">{r.n}</span>, <span key="y" className="num">{r.n_yes}</span>, pct(r.n_yes, r.n),
                  [r.n < MIN_N ? "数不够，不下结论" : "", r.value != null ? `排序能力 ${r.value}` : "", r.rule_version !== "wb-v1" ? `规则 ${r.rule_version}` : ""].filter(Boolean).join("；") || "—",
                ])}
              />
            </div>
          );
        })}
      </Fold>
    </section>
  );
}

// ── 今天看这几条 ─────────────────────────────────────────────────────
/** 只从块 3a 已经进清单的行里挑 (不是新规则)，按 24h 评论数从多到少，最多 TODAY_MAX 行。别的块只写个数。 */
function Today({ st, d, nm }: { st: StatusRow; d: WorkbenchData; nm: Names }) {
  const pid = st.project_id as string;
  const listed = [...listedOf(d.watch24, pid)].sort((x, y) => (y.comments_24h ?? -1) - (x.comments_24h ?? -1));
  const hit = hitOf(d.exposure, pid).length;
  const more = [
    listed.length > TODAY_MAX ? `进清单的另 ${listed.length - TODAY_MAX} 篇在块 3` : "",
    d.watch72.ok ? `曝光排了名的 ${rowsOf(d.watch72, pid).length} 篇` : "曝光排名取数失败",
    d.boost.ok ? `投流曲线 ${rowsOf(d.boost, pid).length} 个` : "投流曲线取数失败",
    !d.exposure.ok ? "曝光提示取数失败" : hit > 0 ? `曝光提示中了 ${hit} 篇` : "曝光提示没触发",
  ].filter(Boolean);
  const say = (r: Watch24Row) => {
    const now = r.comments_now == null ? "现在评论数不知道" : `现在 ${fmt(r.comments_now)} 条`;
    const over = r.over_line_now == null ? `过没过 ${LINE} 条不知道` : r.over_line_now ? `已经过了 ${LINE} 条` : `还没过 ${LINE} 条`;
    return `24 小时 ${fmt(r.comments_24h)} 条评论，排本项目${topPct(r.mid_rank)}；${now}，${over}；已知铺评 ${r.seeded_known} 条`;
  };
  return (
    <div className="wb-today">
      <h3>今天看这几条 <span className="n">（观察清单，不是加热建议；评论数里有我们铺的评论）</span></h3>
      {!d.watch24.ok ? <p className="say">{failText(d.watch24)}</p> : listed.length === 0 ? (
        <p className="say">今天没有要看的帖（{why(st.b3a, "近 5 天没有帖进清单")}）。</p>
      ) : (
        <ul>
          {listed.slice(0, TODAY_MAX).map((r) => (
            <li key={r.note_code}>
              <div>
                <PostIn nm={nm} code={r.note_code} day={r.publish_day} />{" ·\u00a0"}<WhoIn nm={nm} code={r.account_code} />
                {titled(nm, r.note_code) ? ` ·\u00a0${md(r.publish_day)} 发` : ""}
              </div>
              <div className="say">{say(r)}</div>
            </li>
          ))}
        </ul>
      )}
      <p className="wb-mute">还有：{more.join(" · ")}</p>
    </div>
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
const q = (v: number | null): string => (v == null ? "待核实" : String(v));
/**
 * 口径和监控面板一样：只数勾了「是否巡查」的行、按行数、选项一字不差。数是 TV 夜里同步的，面板现读飞书，所以写「截至 TV 同步」。
 * 列出来的行 SQL 里排好了先后、只存前 5 行，其余只写「还有 N 条」。
 */
function PostStatus({ st, d, nm }: { st: StatusRow; d: WorkbenchData; nm: Names }) {
  const b = st.b6 ?? null;
  if (!d.postStatus.ok || !b) return null;
  const rows: PostStatusRow[] = rowsOf(d.postStatus, st.project_id as string);
  const patrolled = nv(b, "patrolled") ?? 0;
  const hotRows = nv(b, "hot_rows");
  const odd = nv(b, "hot_pin_unknown") ?? 0;
  const pin = !hotRows ? "" : nv(b, "hot_pin_ok") == null ? "，置顶待核实（这些行没有置顶状态）"
    : `，爆贴或大爆的 ${hotRows} 行里置顶成功 ${q(nv(b, "hot_pin_ok"))}、没上 ${q(nv(b, "hot_pin_none"))}、掉了 ${q(nv(b, "hot_pin_lost"))}${odd > 0 ? `、没记 ${odd}` : ""}`;
  const more = (nv(b, "listed") ?? rows.length) - rows.length;
  return (
    <div className="wb-today">
      <h3>帖子状态 <span className="n">（勾了「是否巡查」的行；爆贴、大爆是飞书「流量状态」的选项，失效是「流量状态」里的「待确认」（12-09 以前叫「链接失效」），口径和监控面板一样）</span></h3>
      {patrolled === 0 ? <p className="say">{why(b, "没有勾「是否巡查」的行")}。</p> : (
        <>
          <p className="say">
            巡查 {patrolled} 行：爆贴 {q(nv(b, "hot"))}、大爆 {q(nv(b, "super_hot"))}{pin}；
            置顶掉了 {q(nv(b, "pin_lost"))}、失效 {q(nv(b, "link_dead"))}、风控中 {q(nv(b, "risk"))}。
          </p>
          {rows.length === 0 ? (word(b) && word(b) !== "有" ? <p className="say">{word(b)}。</p> : null) : (
            <ul>
              {rows.map((r) => (
                <li key={r.note_code}>
                  <PostIn nm={nm} code={r.note_code} day={r.publish_day} />
                  {titled(nm, r.note_code) ? ` ·\u00a0${r.publish_day ? `${md(r.publish_day)} 发` : "不知道哪天发"}` : ""}
                  {" "}{(Array.isArray(r.states) ? r.states : []).map((x) => <span key={x} className="wb-tag">{x}</span>)}
                </li>
              ))}
            </ul>
          )}
          {more > 0 && <p className="wb-mute">还有 {more} 条。</p>}
        </>
      )}
      <p className="wb-mute">{st.data_as_of ? `截至 TV 同步 ${bjTime(st.data_as_of)}` : "TV 同步时间不知道"}，监控面板上的数可能更新。</p>
    </div>
  );
}

/** 一个项目的内容：先「今天看这几条」和「帖子状态」，再收起来的「展开五块」。 */
function ProjectBody({ p, d, labels }: { p: StatusRow; d: WorkbenchData; labels: Labels | null }) {
  const pid = p.project_id as string;
  const nm: Names = { pid, labels, hints: hintsOf(rowsOf(d.accounts, pid)) };
  const five = [
    `一档 ${n0(p.b1, "tier1")} 个`, `二档列了 ${n0(p.b1, "tier2_listed")} 个`, `近 14 天 ${n0(p.b2, "notes_14d")} 篇`,
    `值得盯 ${n0(p.b3a, "listed")}+${n0(p.b3b, "candidates")}`, `曝光提示 ${n0(p.b4, "any_hint")}`, `投流 ${n0(p.b5, "events")}`,
  ].join(" · ");
  return (
    <>
      <Today st={p} d={d} nm={nm} />
      <PostStatus st={p} d={d} nm={nm} />
      <Fold className="five" summary={<>展开五块 <span className="n">（{five}）</span></>}>
        <p className="wb-mute">
          数据截至 {p.data_as_of ? `${bjTime(p.data_as_of)}（最近一次跑完的同步）` : "不知道（没有跑完的同步记录）"}；本项目曝光中位数 {fmt(p.median_impressions)}。
        </p>
        <Accounts st={p} got={d.accounts} nm={nm} />
        <Content st={p} counts={d.contentCounts} notes={d.contentNotes} nm={nm} />
        <Watch st={p} w24={d.watch24} w72={d.watch72} nm={nm} />
        <Exposure st={p} got={d.exposure} nm={nm} />
        <Boost st={p} got={d.boost} nm={nm} />
      </Fold>
    </>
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
  const lnote = labelsNote(d);
  const pnote = postNote(d, projects);

  // 一周以上没发帖的项目收到最后 (按最近一篇的北京日期到今天算；只管显示, 不进规则)
  const idleOf = (p: StatusRow) => (p.last_post_day ? daysBetween(p.last_post_day, today) : null);
  const isIdle = (p: StatusRow) => (idleOf(p) ?? 0) >= IDLE_DAYS;
  const active = projects.filter((p) => !isIdle(p));
  const idle = projects.filter(isIdle);

  return (
    <Shell>
      <section className="wb-sec" style={{ background: SAGE, color: INKC, border: 0, padding: "12px 20px" }}>
        <h2 style={{ fontSize: 17 }}>
          工作台（影子期，只给 owner 看）
          <span style={{ fontSize: 13, fontWeight: 600 }}>
            {" ·\u00a0"}<span className="wb-nw">今天 {md(today)}</span>
            {run ? <>{" ·\u00a0"}<span className="wb-nw">快照 {bjTime(run.taken_at)}（北京）</span>{" ·\u00a0"}<span className="wb-nw">规则 {run.rule_version}</span></> : null}
          </span>
        </h2>
        {age > 0 && <p style={{ fontSize: 13, fontWeight: 700, marginTop: 4 }}>快照是 {age} 天前的。</p>}
        {lnote && <p style={{ fontSize: 12.5, color: "#565c66", marginTop: 4 }}>{lnote}</p>}
        {pnote && <p style={{ fontSize: 12.5, color: "#565c66", marginTop: 4 }}>{pnote}</p>}
        <p style={{ fontSize: 13.5, fontWeight: 700, marginTop: 4, lineHeight: 1.6 }}>
          「爆」实际上是一条评论数线：最终评论 ≥{LINE} 条，里面有我们自己铺的评论。下面说的「过评论线」都这样读。
        </p>
      </section>

      {!d.status.ok ? (
        <section className="wb-sec"><Empty>{failText(d.status)}</Empty></section>
      ) : !run ? (
        <section className="wb-sec"><Empty>还没有快照：SQL 已经跑了，但还没拍过一次 (select truth_vault.workbench_take_snapshot();)。</Empty></section>
      ) : projects.length === 0 ? (
        <section className="wb-sec"><Empty>快照里没有活跃项目（近 30 天没有一个项目有帖）。</Empty></section>
      ) : (
        <>
          {active.map((p) => {
            const pid = p.project_id as string;
            const n = idleOf(p);
            const asOf = staleAsOf(p, run.day);
            return (
              <section key={pid} id={`p-${pid}`} className="wb-sec wb-anchor">
                <h2>
                  {pid} <span style={{ color: MUTE, fontSize: 15, fontWeight: 600 }}>{consoleLabel({ project_id: pid })}</span>
                  <span style={{ color: MUTE, fontSize: 13, fontWeight: 500 }}>
                    {" "}· 近 30 天 {p.posts_30d ?? 0} 篇 · 最近一篇 {md(p.last_post_day)}{n != null && n >= 3 ? `（${n} 天没发帖）` : ""}
                    {asOf ? <>{" ·\u00a0"}<span className="wb-nw">{asOf}</span></> : null}
                  </span>
                </h2>
                <ProjectBody p={p} d={d} labels={labels} />
              </section>
            );
          })}
          {idle.length > 0 && (
            <section className="wb-sec">
              <h3 style={{ color: MUTE, fontSize: 13 }}>一周以上没发帖</h3>
              {idle.map((p) => {
                const pid = p.project_id as string;
                const k = listedOf(d.watch24, pid).length;
                const ps = d.postStatus.ok ? nv(p.b6 ?? null, "listed") ?? 0 : 0; // 块 6 列得出的行：收起时也写个数 (置顶掉了、失效多在老帖上)
                const asOf = staleAsOf(p, run.day);
                return (
                  <Fold key={pid} className="idle" summary={<>
                    <b>{pid}</b> {consoleLabel({ project_id: pid })}
                    <span className="n"> · {idleOf(p)} 天没发帖（最近 {md(p.last_post_day)}）· {k > 0 ? `今天看 ${Math.min(k, TODAY_MAX)} 条` : "今天没有要看的帖"}{ps > 0 ? ` · 帖子状态 ${ps} 条` : ""}
                      {asOf ? <>{" ·\u00a0"}<span className="wb-nw">{asOf}</span></> : null}</span>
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
      <p className="wb-mute" style={{ marginTop: 16 }}>这一页只读：每天一份快照，不写库、不调模型。页面上不写「建议这样做」。</p>
    </Shell>
  );
}
