import type { ReactNode } from "react";
import { comma } from "@/config/showcase";

/**
 * 工作台自己的小组件 (docs/35 第 3.2、3.3、5 节)。全是服务端组件：没有 "use client"，行数据不进任何客户端脚本。
 * 折叠用原生 <details>/<summary>，「口径」抽屉用原生 popover，都不靠浏览器脚本。颜色照 /console (app/console/page.tsx)。
 * owner 看的名字 (v_labels) 只画成格子里的字，标题本身就是原帖的链接：不放进 title=、data-*，也不进 localStorage。
 */

export const BG = "#0A0A0B";
export const PANEL = "#141416";
export const BORD = "rgba(255,255,255,0.08)";
export const MUTE = "#8A8F98";
export const CORAL = "#F2542D";
export const LIME = "#C6F24E";
export const LAV = "#BFB9E6";
export const SAGE = "#DDE6D6";
export const INKC = "#0E0E0E";
export const AMBER = "#E8A83C";
export const mono = "var(--font-geist-mono)";
export const sans = "var(--font-geist-sans), ui-sans-serif, system-ui, sans-serif";

export const css = `
.wb{max-width:1280px;margin:0 auto;padding:0 20px 64px}
.wb-bar{position:sticky;top:0;z-index:40;background:rgba(10,10,11,.88);backdrop-filter:blur(8px);border-bottom:1px solid ${BORD}}
.wb-bar>div{max-width:1280px;margin:0 auto;padding:8px 20px;display:flex;align-items:center;justify-content:space-between;gap:0 16px}
.wb-bar h1{margin:0;font-size:18px;font-weight:800}
.wb-bar .g{display:flex;align-items:center;gap:16px}
.wb-nav{display:inline-flex;align-items:center;gap:7px;min-height:44px;border:0;background:none;padding:0;color:#cfd3da;font:600 14px ${sans};text-decoration:none;white-space:nowrap;cursor:pointer}
.wb-nav:hover{color:#fff}
.wb-warn{margin:16px 0 0;border-radius:16px;padding:14px 20px;font-size:16px;font-weight:700;color:${INKC};background:${AMBER}}
.wb-warn.bad{background:${CORAL};border-radius:24px;padding:26px 28px;font-size:clamp(18px,2vw,24px);line-height:1.5}
.wb-note{margin:14px 0 0;font-size:14px;color:${AMBER}}
.wb-sec{background:${PANEL};border:1px solid ${BORD};border-radius:24px;padding:24px 28px;margin-top:16px}
.wb-head{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:4px 20px}
.wb-head h2{margin:0;font-size:clamp(26px,3vw,38px);font-weight:800;letter-spacing:-.03em;line-height:1.1}
.wb-head h2 span{margin-left:10px;font-size:16px;font-weight:600;letter-spacing:0;color:${MUTE}}
.wb-when{margin:0;font-size:14px;color:${MUTE}}
.wb-when b{color:${AMBER};font-weight:600}
.wb h3{margin:26px 0 0;font-size:18px;font-weight:800;letter-spacing:-.01em}
.wb h3 span,.wb h4 span{margin-left:10px;font-size:14px;font-weight:500;letter-spacing:0;color:${MUTE}}
.wb h4{margin:18px 0 0;font-size:15px;font-weight:700}
.wt{width:100%;margin-top:6px;font-size:15px;font-variant-numeric:tabular-nums}
.wt tr{display:grid;grid-template-columns:minmax(200px,1.5fr) minmax(0,3fr) 56px 64px 56px 56px;grid-template-areas:"n b c p s d";gap:0 18px;align-items:center;min-height:56px;border-top:1px solid ${BORD}}
.wt thead tr{min-height:34px;border-top:0}
.wt th{font-size:14px;font-weight:600;color:${MUTE};text-align:right}
.wt :is(th,td){padding:0}
.wt td{text-align:right}
.wt :is(th,td):nth-child(1){grid-area:n;text-align:left}.wt :is(th,td):nth-child(2){grid-area:b;text-align:left;align-self:stretch}.wt :is(th,td):nth-child(3){grid-area:c}.wt :is(th,td):nth-child(4){grid-area:p}.wt :is(th,td):nth-child(5){grid-area:s}.wt :is(th,td):nth-child(6){grid-area:d}
.wt .who{display:block;margin-top:2px;font-size:14px;color:${MUTE}}
.wt-b{position:relative;display:flex;align-items:center;height:100%;min-height:34px}
.wt-b i{height:20px;border-radius:6px;flex:none;width:calc((100% - 52px)*var(--r))}
.wt-b b{margin-left:9px;font-weight:800}
.wt-b::after{content:"";position:absolute;top:0;bottom:0;left:calc((100% - 52px)*var(--l));border-left:2px dashed rgba(255,255,255,.42)}
.wt-l{position:absolute;bottom:4px;left:calc((100% - 52px)*var(--l));transform:translateX(-50%);color:#fff;font-weight:700}
.wt thead .wt-b::after{display:none}
.wt thead .wt-b{align-items:flex-end;padding-bottom:4px}
.wb-ps{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:18px 28px;margin-top:12px}
.wb-ps>div>b{display:block;font-size:34px;font-weight:800;letter-spacing:-.03em;line-height:1.1;color:${CORAL};font-variant-numeric:tabular-nums}
.wb-ps>div>b.na{color:${MUTE}}
.wb-ps>div>span{font-size:15px;font-weight:600}
.wb-ps ul{list-style:none;margin:8px 0 0;padding:0}
.wb-ps li{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-top:1px solid ${BORD};font-size:15px}
.wb-ps li>span:last-child{flex:none;color:${MUTE};font-size:14px}
.wb a.ext{display:inline-block;padding:11px 0;margin:-11px 0;color:inherit;font-weight:600;text-decoration:underline;text-decoration-color:rgba(255,255,255,.28);text-underline-offset:4px;overflow-wrap:anywhere}
.wb a.ext:hover{text-decoration-color:#fff}
.wb-fold>summary{cursor:pointer;list-style:none}
.wb-fold>summary::-webkit-details-marker{display:none}
.wb-row>summary{display:flex;align-items:center;gap:10px;min-height:44px;font-size:15px}
.wb-row>summary::after,.wb-five>summary::after{content:"";flex:none;width:8px;height:8px;border-right:2px solid ${MUTE};border-bottom:2px solid ${MUTE};transform:rotate(45deg);margin:-4px 4px 0 auto}
.wb-row[open]>summary::after,.wb-five[open]>summary::after{transform:rotate(-135deg);margin-top:4px}
.wb-fold>summary:focus-visible{outline:2px solid rgba(255,255,255,.6);outline-offset:3px;border-radius:8px}
.wb-five{margin-top:22px;border-top:1px solid ${BORD}}
.wb-five>summary{display:flex;align-items:center;gap:20px;padding:16px 0 0}
.wb-cells{flex:1;display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px 20px}
.wb-cells span{display:block;font-size:14px;color:${MUTE}}
.wb-cells b{display:block;font-size:24px;font-weight:800;letter-spacing:-.02em;line-height:1.2;color:#fff;font-variant-numeric:tabular-nums}
.wb-cells b.zero{color:#6f7480}
.wb-cells b.bad{color:${CORAL}}
.wb-blk{border-top:1px solid ${BORD};margin-top:18px}
.wb-blk>summary{font-size:17px;font-weight:800;min-height:52px}
.wb-blk>summary span{font-size:14px;font-weight:500;color:${MUTE}}
.wb-shadow{margin:0;border:0}
.wb-quiet>details{border-top:1px solid ${BORD}}
.wb-quiet>details:first-of-type{border-top:0}
.wb-quiet>details>summary{display:grid;grid-template-columns:minmax(160px,1.2fr) minmax(0,1.6fr) minmax(0,1fr) 24px;min-height:52px}
.wb-quiet>details>summary>span{color:${MUTE};font-size:14px}
.wb-quiet>details>summary>span:first-child{color:#fff;font-size:15px}
.wb-quiet>details>summary em{font-style:normal;font-weight:700;color:${CORAL}}
.wb-facts{display:flex;flex-wrap:wrap;gap:6px 22px;margin:12px 0 0;padding:0;font-size:14px;color:${MUTE}}
.wb-facts div{display:flex;gap:6px}
.wb-facts dd{margin:0;color:#e5e7eb;font-weight:700;font-variant-numeric:tabular-nums}
.wb-facts dt{order:0}
.wb .code-dim{font-family:${mono};font-size:12px;color:${MUTE};margin-left:8px}
.wb .code{font-family:${mono};font-size:14px;color:#e8e6e3}
.wb-nw{white-space:nowrap}
.wb-say{margin:8px 0 0;font-size:15px;line-height:1.6;color:#aeb4bd}
.wb-tw{overflow-x:auto;margin-top:8px;-webkit-overflow-scrolling:touch;background:linear-gradient(to right,${PANEL} 30%,rgba(20,20,22,0)) left center/24px 100% no-repeat local,linear-gradient(to left,${PANEL} 30%,rgba(20,20,22,0)) right center/24px 100% no-repeat local,radial-gradient(farthest-side at 0 50%,rgba(0,0,0,0.32),transparent) left center/12px 100% no-repeat scroll,radial-gradient(farthest-side at 100% 50%,rgba(0,0,0,0.32),transparent) right center/12px 100% no-repeat scroll}
.wb-tw table{border-collapse:collapse;font-size:14.5px;min-width:100%;font-variant-numeric:tabular-nums}
.wb-tw th{font-size:14px;font-weight:600;color:${MUTE};text-align:left;padding:8px 14px 8px 0;white-space:nowrap}
.wb-tw td{padding:10px 14px 10px 0;border-top:1px solid ${BORD};vertical-align:top;white-space:nowrap}
.wb-tw .r{text-align:right}
.wb-tw .grp th{color:#fff;font-weight:700;padding-top:16px}
.wb-tw .over td{border:0}
.wb-tw .over th{text-align:center;color:#fff}
.wb-tw .off{color:${MUTE}}
.wb-tag{display:inline-block;border-radius:999px;padding:3px 11px;font-size:14px;font-weight:600;color:${INKC};background:${LIME};margin:0 6px 4px 0}
.wb-tag.minus{background:#E89BB9}
.wb-tag.clash{background:${CORAL};margin:0 0 0 8px}
.wb-yes{display:inline-block;width:11px;height:11px;border-radius:99px;background:${CORAL}}
.wb-curves{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:28px;margin-top:14px}
.wb-anchor{scroll-margin-top:74px}
.wb-end{display:flex;flex-wrap:wrap;margin-top:16px}
.wb-cal{min-height:44px;padding:0 20px;border:1px solid rgba(255,255,255,.24);border-radius:999px;background:none;color:#fff;font:600 15px ${sans};cursor:pointer}
.wb-draw{position:fixed;inset:0 0 0 auto;width:min(520px,100vw);height:100dvh;max-height:none;margin:0;padding:20px 28px 40px;overflow:auto;border:0;border-left:1px solid ${BORD};background:#17171A;color:#e5e7eb;font-size:15px;line-height:1.65}
.wb-draw::backdrop{background:rgba(0,0,0,.6)}
.wb-draw h2{margin:0;font-size:22px;font-weight:800}
.wb-draw dt{margin-top:20px;font-weight:700;color:#fff}
.wb-draw dd{margin:3px 0 0;color:#cfd3da}
.wb-lock{max-width:360px;margin:18vh auto 0;display:flex;flex-direction:column;gap:12px}
.wb-lock input{min-height:56px;border-radius:14px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.05);color:#fff;padding:0 18px;font-size:17px}
.wb-lock input[aria-invalid]{border-color:${CORAL}}
.wb-lock p{margin:0;font-size:15px;font-weight:600;color:#FF8A6B}
.wb-lock button{min-height:52px;border:0;border-radius:14px;background:${CORAL};color:${INKC};font-size:16px;font-weight:800;cursor:pointer}
.wb-print{display:none}
@media print{.wb-print{display:block;position:fixed;top:0;right:0;font-size:12px;color:#000}.wb-bar{position:static}}
@media(max-width:760px){
.wb{padding:0 16px 48px}.wb-bar>div{padding:8px 16px}.wb-sec{padding:20px 18px;border-radius:20px}
.wt tr{grid-template-columns:repeat(4,minmax(0,1fr));grid-template-areas:"n n n n" "b b b b" "c p s d";gap:4px 8px;padding:12px 0}
.wt :is(th,td):nth-child(n+3){text-align:left}
.wt thead tr{padding:0}.wt thead th:first-child{display:none}
.wb-cells{grid-template-columns:repeat(3,minmax(0,1fr))}
.wb-quiet>details>summary{grid-template-columns:minmax(0,1fr) 24px;gap:0 10px;padding:10px 0}
.wb-quiet>details>summary>span:nth-child(2),.wb-quiet>details>summary>span:nth-child(3){grid-column:1}
.wb-quiet>details>summary>span:empty{display:none}
.wb-quiet>details>summary::after{grid-column:2;grid-row:1}
}
`;

export function fmt(n: number | null | undefined): string {
  return n == null ? "—" : comma(n);
}

export function pct(a: number, b: number): string {
  return b > 0 ? `${Math.round((a / b) * 100)}%` : "—";
}

/** 折叠：原生 <details>/<summary>。收起时只露 summary 那一行。 */
export function Fold({ summary, open, className, children }: { summary: ReactNode; open?: boolean; className?: string; children: ReactNode }) {
  return (
    <details className={className ? `wb-fold ${className}` : "wb-fold"} open={open}>
      <summary>{summary}</summary>
      {children}
    </details>
  );
}

/** 一块：收起时那一行是块名，空的跟一句为什么空、没取到的跟一句失败 (note)。有内容的默认展开。 */
export function Block({ title, note, open, children }: { title: string; note: string; open: boolean; children: ReactNode }) {
  return (
    <Fold className="wb-row wb-blk" open={open} summary={<>{title}{note && <span>{note}</span>}</>}>
      {children}
    </Fold>
  );
}

/** 一排小数：名字在前、数在后。数是 0 的不列 (keep 里的照列)，没记的 (null) 写「—」。 */
export function Facts({ items }: { items: [string, number | string | null, "keep"?][] }) {
  const show = items.filter(([, v, keep]) => keep || v !== 0);
  if (show.length === 0) return null;
  return <dl className="wb-facts">{show.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{typeof v === "string" ? v : fmt(v)}</dd></div>)}</dl>;
}

/** 小红书链接白名单：和 v_labels 里的正则一字不差 (scripts/check_workbench.py §4 钉着)。页面上再过一遍，过不了只写字、不画链接。 */
const XHS_LINK = /^https?:\/\/(xhslink\.(cn|com)|www\.xiaohongshu\.com)\/[A-Za-z0-9/_.-]+$/;

/** v_labels 的一行原值。服务端建 Map，键是「kind:项目:码」；同一个键对上两个名字就是码撞了，两个都写。 */
export type Lab = { label: string | null; link: string | null };
export type Labels = Map<string, Lab[]>;
export const labKey = (kind: "a" | "n", pid: string, code: string): string => `${kind}:${pid}:${code}`;
export function labelsOf(rows: { kind: "a" | "n"; project_id: string; code: string; label: string | null; link: string | null }[]): Labels {
  const m: Labels = new Map();
  for (const r of rows) {
    const k = labKey(r.kind, r.project_id, r.code);
    m.set(k, [...(m.get(k) ?? []), { label: r.label, link: r.link }]);
  }
  return m;
}
/** 纯数字的账号写「编号 N」：写成「N 号」读起来像日期。前导 0 照留。「编号 N」整个不断行 (窄屏不拆到两行)。 */
const acctName = (s: string): ReactNode => (/^\d+$/.test(s) ? <span className="wb-nw">编号 {s}</span> : s);

/**
 * 账号格：有名字 (v_labels) 就写飞书「账号」那一列的原样；没有名字时，有名字提示 (首字加 **) 写提示，都没有只写码。
 * 五块的表里码跟在后面是灰色小字 (跟工程说哪个号时报码)；bare = 最上面那两块，有名字就不写码。没有账号写「没有账号」。
 */
export function Who({ code, hint, names, bare }: { code: string | null; hint?: string | null; names?: Lab[]; bare?: boolean }) {
  if (!code) return <>没有账号</>;
  const known = (names ?? []).flatMap((x) => (x.label ? [x.label] : []));
  if (known.length > 0) {
    return (
      <span>
        {known.map((s, i) => <span key={i}>{i > 0 ? " / " : ""}{acctName(s)}</span>)}
        {(names ?? []).length > 1 && <span className="wb-tag clash">码撞了</span>}
        {!bare && <span className="code-dim">{code}</span>}
      </span>
    );
  }
  if (!hint) return <span className="code">{code}</span>;
  return <span>{hint}{!bare && <span className="code-dim">{code}</span>}</span>;
}

/**
 * 帖子格：有【标题】写标题，没有写「MM-DD 发的帖」；链接过了白名单，这几个字就是原帖的链接 (新窗口打开，不带来源)，
 * 没有链接只写字。五块的表里码跟在后面是灰色小字；bare = 最上面那两块，有标题就不写码 (同一篇在「写法」那张表里有码)。
 */
export function Post({ code, day, names, bare }: { code: string; day: string | null; names?: Lab[]; bare?: boolean }) {
  const dated = day ? `${day.slice(5)} 发的帖` : "不知道哪天发的帖";
  const list: Lab[] = names && names.length > 0 ? names : [{ label: null, link: null }];
  return (
    <span>
      {list.map((x, i) => {
        const href = x.link && XHS_LINK.test(x.link) ? x.link : null;
        return (
          <span key={i}>
            {i > 0 ? " / " : ""}
            {href ? <a className="ext" href={href} target="_blank" rel="noreferrer noopener nofollow">{x.label ?? dated}</a> : (x.label ?? dated)}
          </span>
        );
      })}
      {list.length > 1 && <span className="wb-tag clash">码撞了</span>}
      {!(bare && list.some((x) => x.label)) && <span className="code-dim">{code}</span>}
    </span>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="wb-say">{children}</p>;
}

/** 表头：字串照左对齐；写成 [字, "r"] 的是数，靠右对齐。groups 有名字时，名字单独占一行，不在每行里重复。 */
export type Th = string | [string, "r"];
export function Table({ head, over, groups }: { head: Th[]; over?: ReactNode; groups: { name?: string; rows: ReactNode[][] }[] }) {
  const right = head.map((h) => Array.isArray(h));
  return (
    <div className="wb-tw">
      <table>
        <thead>
          {over}
          <tr>{head.map((h, i) => <th key={i} scope="col" className={right[i] ? "r" : undefined}>{Array.isArray(h) ? h[0] : h}</th>)}</tr>
        </thead>
        {groups.filter((g) => g.rows.length > 0).map((g, k) => (
          <tbody key={k}>
            {g.name && <tr className="grp"><th scope="rowgroup" colSpan={head.length}>{g.name}</th></tr>}
            {g.rows.map((r, i) => (
              <tr key={i}>{r.map((c, j) => <td key={j} className={right[j] ? "r" : undefined}>{c}</td>)}</tr>
            ))}
          </tbody>
        ))}
      </table>
    </div>
  );
}

/** 投流前后的评论数：基线 / 当天 / 第 1、3、7 天。缺的点断开、不画，不补 0。 */
export function BoostChart({ points }: { points: { label: string; at: number; v: number | null }[] }) {
  const W = 300, H = 128, PL = 18, PR = 20, PT = 24, PB = 28;
  const known = points.filter((p) => p.v != null).map((p) => p.v as number);
  const lo = known.length ? Math.min(...known) : 0;
  const hi = known.length ? Math.max(...known) : 1;
  const span = hi - lo || 1;
  const minAt = Math.min(...points.map((p) => p.at));
  const maxAt = Math.max(...points.map((p) => p.at));
  const x = (at: number) => PL + ((at - minAt) / (maxAt - minAt || 1)) * (W - PL - PR);
  const y = (v: number) => PT + (1 - (v - lo) / span) * (H - PT - PB);
  const segs: string[] = [];
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1], b = points[i];
    if (a.v != null && b.v != null) segs.push(`M${x(a.at).toFixed(1)},${y(a.v).toFixed(1)}L${x(b.at).toFixed(1)},${y(b.v).toFixed(1)}`);
  }
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="投流前后的评论数">
      <line x1={PL} x2={W - PR} y1={H - PB} y2={H - PB} stroke={BORD} />
      {segs.length > 0 && <path d={segs.join("")} fill="none" stroke={LIME} strokeWidth={2.5} />}
      {points.map((p) => (
        <g key={p.label}>
          {p.v != null ? (
            <>
              <circle cx={x(p.at)} cy={y(p.v)} r={4} fill={LIME} />
              <text x={x(p.at)} y={y(p.v) - 9} fontSize={14} fontWeight={700} fill="#fff" textAnchor="middle">{comma(p.v)}</text>
            </>
          ) : (
            <text x={x(p.at)} y={H - PB - 6} fontSize={14} fill={MUTE} textAnchor="middle">—</text>
          )}
          <text x={x(p.at)} y={H - 7} fontSize={13.5} fill={MUTE} textAnchor="middle">{p.label}</text>
        </g>
      ))}
    </svg>
  );
}
