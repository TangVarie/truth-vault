import type { ReactNode } from "react";
import { comma } from "@/config/showcase";

/**
 * 工作台自己的小组件 (docs/35 第 3.2、3.3、5 节)。全是服务端组件：没有 "use client"，行数据不进任何客户端脚本。
 * 折叠用原生 <details>/<summary>，「口径」抽屉用原生 popover，都不靠浏览器脚本。颜色只读 app/globals.css 的变量, 深浅跟系统走。
 * owner 看的名字 (v_labels) 只画成格子里的字，标题本身就是原帖的链接：不放进 title=、data-*，也不进 localStorage。
 */

export const css = `
.wb{max-width:1312px;margin:0 auto;padding:0 clamp(16px,2.8vw,40px) 64px}
.wb-bar{position:sticky;top:0;z-index:40;background:var(--bg);border-bottom:1px solid var(--border)}
.wb-bar>div{max-width:1312px;margin:0 auto;padding:6px clamp(16px,2.8vw,40px);display:flex;align-items:center;justify-content:space-between;gap:0 16px}
.wb-bar h1{font-size:16px;font-weight:700;color:var(--t1);white-space:nowrap}
.wb-bar .g{display:flex;align-items:center;gap:16px}
.wb-bar .g:last-child{gap:0;margin-right:-12px}
.wb-bar .navk{color:var(--t2);font-variant-numeric:tabular-nums}
.wb-bar .navk:hover{color:var(--t1)}
.wb-bar .navk.late{color:var(--accent)}
.wb-warn{display:flex;align-items:center;gap:12px;margin:24px 0 0;border-radius:var(--radius-container);padding:16px 20px;font-size:16px;font-weight:700;color:var(--t1);background:var(--tint-accent)}
.wb-warn::before{content:"";flex:none;width:10px;height:10px;border-radius:50%;background:var(--accent-mark)}
.wb-warn.bad{padding:28px;font-size:clamp(18px,2vw,24px);line-height:1.5}
.wb-note{margin:16px 0 0;font-size:14px;color:var(--t2)}
.wb-cut{display:flex;flex-wrap:wrap;gap:4px;margin-top:24px}
.wb-cut a{flex:var(--n) 1 120px;display:flex;align-items:baseline;justify-content:space-between;gap:12px;min-width:0;min-height:64px;padding:14px 18px;border-radius:var(--radius-container);background:var(--field);color:var(--ink);font-weight:600;font-size:14px;text-decoration:none;transition:transform 100ms var(--ease-out)}
.wb-cut a:active{transform:scale(.985)}
.wb-cut a:hover{text-decoration:underline;text-underline-offset:4px}
.wb-cut span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.wb-cut b{font:800 30px/1 var(--f-num);font-variant-numeric:lining-nums}
.wb-sec{background:var(--surface);border-radius:var(--radius-container);padding:clamp(20px,2.4vw,32px);margin-top:16px}
.wb-cut+.wb-sec{margin-top:24px}
.wb-head{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:4px 20px}
.wb-head h2{font-size:24px;font-weight:700;line-height:1.3;color:var(--t1)}
.wb-head h2 span{margin-left:12px;font-size:16px;font-weight:400;color:var(--t3)}
.wb-when{font-size:14px;color:var(--t3);font-variant-numeric:tabular-nums}
.wb-when b,.wb-late{color:var(--accent);font-weight:600}
.wb h3{margin:28px 0 0;font-size:18px;font-weight:700;color:var(--t1)}
.wb h3 span,.wb h4 span{margin-left:12px;font-size:14px;font-weight:400;color:var(--t3)}
.wb h4{margin:20px 0 0;font-size:16px;font-weight:600;color:var(--t1)}
/* 今天看: 一行一篇, 现在的评论数是整页最大的字; 后面的条和虚线说离评论线还有多远 */
.wt{width:100%;margin-top:4px;font-size:14px;font-variant-numeric:tabular-nums}
.wt tr{display:grid;grid-template-columns:minmax(104px,auto) minmax(200px,1.5fr) minmax(0,2fr) 48px 60px 44px 52px;grid-template-areas:"v n b c p s d";gap:0 20px;align-items:center;min-height:84px;border-top:1px solid var(--border)}
.wt thead tr{min-height:36px;border-top:0;border-bottom:1px solid var(--rule)}
.wt tbody tr:first-child{border-top:0}
.wt th{font-size:14px;font-weight:400;color:var(--t3);text-align:right}
.wt :is(th,td){padding:0}
.wt td{text-align:right}
.wt :is(th,td):nth-child(1){grid-area:n;text-align:left;color:var(--t1);font-size:16px}.wt :is(th,td):nth-child(2){display:contents;text-align:left}.wt :is(th,td):nth-child(3){grid-area:c}.wt :is(th,td):nth-child(4){grid-area:p}.wt :is(th,td):nth-child(5){grid-area:s}.wt :is(th,td):nth-child(6){grid-area:d}
.wt .who{display:block;margin-top:4px;font-size:14px;color:var(--t3)}
.wt-v{grid-area:v;font-family:var(--f-num);font-size:52px;font-weight:800;font-stretch:112%;letter-spacing:-.04em;line-height:1;color:var(--t1);font-variant-numeric:lining-nums}
.wt-v.long{font-size:38px}
.wt th .wt-v{font:400 14px/1.4 var(--f-sans);letter-spacing:0;color:var(--t3)}
.wt-b{grid-area:b;position:relative;align-self:stretch;display:flex;align-items:center}
.wt-b i{height:28px;border-radius:4px;flex:none;width:calc(100%*var(--r));background:var(--border-strong)}
.wt-b i.over{background:var(--field)}
.wt-b::after{content:"";position:absolute;top:0;bottom:0;left:calc(100%*var(--l));border-left:2px dashed var(--t3)}
.wt-l{position:absolute;bottom:6px;left:calc(100%*var(--l));transform:translateX(-50%);color:var(--t1);font-weight:700}
.wt thead .wt-b::after{display:none}
/* 帖子状态: 一样事一栏。亮橘点 = 要去管的 */
.wb-ps{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:24px 40px;margin-top:12px}
.wb-ps>div>b{font-family:var(--f-num);font-size:32px;font-weight:700;font-stretch:108%;line-height:1.2;color:var(--t1);font-variant-numeric:tabular-nums lining-nums}
.wb-ps>div>b::before{content:"";display:inline-block;width:10px;height:10px;margin-right:10px;border-radius:50%;background:var(--accent-mark);vertical-align:.2em}
.wb-ps>div>b.na{font-size:20px;font-weight:600;color:var(--t3)}
.wb-ps>div>b.na::before{background:none;border:2px solid var(--t3)}
.wb-ps>div>span{margin-left:10px;font-size:16px;font-weight:600;color:var(--t1)}
.wb-ps ul{list-style:none;margin:8px 0 0;padding:0}
.wb-ps li{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:10px 0;border-top:1px solid var(--border);font-size:14px;color:var(--t1)}
.wb-ps li>span:last-child{flex:none;color:var(--t3);font-size:14px}
.wb a.ext{display:inline-block;padding:12px 0;margin:-12px 0;color:inherit;font-weight:600;text-decoration:underline;text-decoration-thickness:1px;text-decoration-color:var(--t4);text-underline-offset:5px;overflow-wrap:anywhere;transition:text-decoration-color 150ms var(--ease-out)}
.wb a.ext:hover{text-decoration-color:currentColor}
.wb-fold>summary{cursor:pointer;list-style:none;border-radius:var(--radius-control);-webkit-tap-highlight-color:transparent}
.wb-fold>summary::-webkit-details-marker{display:none}
.wb-row>summary{display:flex;align-items:center;gap:12px;min-height:48px;font-size:14px}
.wb-row>summary::after,.wb-five>summary::after{content:"";flex:none;width:8px;height:8px;border-right:2px solid var(--t2);border-bottom:2px solid var(--t2);transform:rotate(45deg);margin:-4px 4px 0 auto;transition:transform 200ms var(--ease-out)}
.wb-row[open]>summary::after,.wb-five[open]>summary::after{transform:translateY(4px) rotate(-135deg)}
.wb-fold>summary:hover::after{border-color:var(--t1)}
.wb-five{margin-top:28px;border-top:1px solid var(--rule)}
.wb-five>summary{display:flex;align-items:center;gap:20px;padding:16px 0 0}
.wb-cells{flex:1;display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px 20px}
.wb-cells span{display:block;font-size:14px;color:var(--t3)}
.wb-cells b{display:block;font-family:var(--f-num);font-size:24px;font-weight:700;line-height:1.3;color:var(--t1);font-variant-numeric:tabular-nums lining-nums}
.wb-cells b.zero{color:var(--t3);font-weight:500}
.wb-cells b.bad{color:var(--danger);font-family:var(--f-sans)}
.wb-blk{border-top:1px solid var(--border);margin-top:20px}
.wb-blk>summary{font-size:18px;font-weight:700;min-height:56px;color:var(--t1)}
.wb-blk>summary span{font-size:14px;font-weight:400;color:var(--t3)}
.wb-shadow{margin:0;border:0}
.wb-quiet>details{border-top:1px solid var(--border)}
.wb-quiet>details:first-of-type{border-top:0}
.wb-quiet>details[open]{padding-bottom:24px}
.wb-quiet>details>summary{display:grid;grid-template-columns:minmax(160px,1.2fr) minmax(0,1.6fr) minmax(0,1fr) 24px;min-height:56px}
.wb-quiet>details>summary>span{color:var(--t2);font-size:14px}
.wb-quiet>details>summary>span:first-child{color:var(--t1);font-size:14px}
.wb-quiet>details>summary em{font-style:normal;font-weight:600;color:var(--t1)}
.wb-quiet>details>summary em::before{content:"";display:inline-block;width:8px;height:8px;margin-right:8px;border-radius:50%;background:var(--accent-mark)}
.wb-facts{display:flex;flex-wrap:wrap;gap:6px 24px;margin:14px 0 0;padding:0;font-size:14px;color:var(--t3)}
.wb-facts div{display:flex;gap:6px}
.wb-facts dd{margin:0;color:var(--t1);font-weight:600;font-variant-numeric:tabular-nums}
.wb .code-dim{font:500 12px/1.6 var(--f-num);color:var(--t3);margin-left:8px}
.wb .code{font:500 14px/1.6 var(--f-num);color:var(--t1)}
.wb-nw{white-space:nowrap}
.wb-say{margin:12px 0 0;font-size:14px;line-height:1.65;color:var(--t2)}
.wb-tw{overflow-x:auto;margin-top:8px;scrollbar-width:thin}
.wb-tw table{border-collapse:collapse;font-size:14px;min-width:100%;font-variant-numeric:tabular-nums}
.wb-tw th{font-size:14px;font-weight:400;color:var(--t3);text-align:left;padding:8px 16px 8px 0;white-space:nowrap}
.wb-tw td{padding:10px 16px 10px 0;border-top:1px solid var(--border);vertical-align:top;white-space:nowrap;color:var(--t1)}
.wb-tw .r{text-align:right}
.wb-tw .grp th{color:var(--t1);font-weight:700;padding-top:18px}
.wb-tw .over td{border:0}
.wb-tw .over th{text-align:center;color:var(--t1)}
.wb-tw .off{color:var(--t3)}
.wt-m{display:flex;align-items:center;gap:10px;min-width:180px}
.wt-m i{height:14px;border-radius:3px;background:var(--field)}
.wb-tag{display:inline-block;border-radius:4px;padding:2px 8px;font-size:14px;color:var(--t1);background:var(--tint);margin:0 6px 4px 0}
.wb-tag.minus{background:var(--fill)}
.wb-tag.clash{background:var(--tint-accent);color:var(--accent);font-weight:600;margin:0 0 0 8px}
.wb-yes{display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--t1)}
.wb-curves{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(300px,100%),1fr));gap:32px;margin-top:16px;color:var(--t1)}
.wb-anchor{scroll-margin-top:76px}
.wb-end{display:flex;flex-wrap:wrap;margin-top:24px}
.wb-lock{width:min(720px,100%);margin:19svh auto 0;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px}
.wb-lock input{height:80px;min-width:0;border-radius:var(--radius-container);border:2px solid var(--rule);background:var(--surface);color:var(--t1);padding:0 24px;font:700 28px/1 var(--f-sans)}
.wb-lock input::placeholder{color:var(--t3);opacity:1}
.wb-lock input[aria-invalid]{border-color:var(--danger)}
.wb-lock p{grid-column:1/-1;order:3;font-size:16px;font-weight:600;color:var(--danger)}
.wb-lock .btn{height:80px;padding:0 40px;border-radius:var(--radius-container);font-size:20px}
.wb-print{display:none}
@media print{.wb-print{display:block;position:fixed;top:0;right:0;font-size:12px;color:#000}.wb-bar{position:static}}
@media(max-width:920px){
.wt tr{grid-template-columns:repeat(12,minmax(0,1fr));grid-template-areas:"v v v v n n n n n n n n" "b b b b b b b b b b b b" "c c c p p p s s s d d d";gap:8px;padding:16px 0}
.wt :is(th,td):nth-child(n+3){text-align:left}
.wt thead tr{padding:0;min-height:32px}.wt thead th:first-child,.wt thead .wt-v{display:none}
.wt-v{font-size:42px}.wt-v.long{font-size:30px}
.wt-b{min-height:28px}
.wb-cells{grid-template-columns:repeat(3,minmax(0,1fr))}
.wb-quiet>details>summary{grid-template-columns:minmax(0,1fr) 24px;gap:2px 10px;padding:12px 0}
.wb-quiet>details>summary>span:nth-child(2),.wb-quiet>details>summary>span:nth-child(3){grid-column:1}
.wb-quiet>details>summary>span:empty{display:none}
.wb-quiet>details>summary::after{grid-column:2;grid-row:1}
}
@media(max-width:640px){.wb-tw td:first-child{white-space:normal;min-width:132px;max-width:190px}.wb-cut a{flex-basis:148px;gap:8px;padding:14px}.wb-lock{grid-template-columns:minmax(0,1fr)}.wb-lock input{height:72px;font-size:24px}.wb-lock .btn{height:60px;font-size:18px}.wb-bar .g{gap:12px}.wb-bar .navk{padding:0 8px}.wb-bar .logo img{height:16px}}
@media(max-width:480px){.wb-bar .logo{display:none}}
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
      <line x1={PL} x2={W - PR} y1={H - PB} y2={H - PB} stroke="var(--border-strong)" />
      {segs.length > 0 && <path d={segs.join("")} fill="none" stroke="var(--t2)" strokeWidth={2} />}
      {points.map((p) => (
        <g key={p.label}>
          {p.v != null ? (
            <>
              <circle cx={x(p.at)} cy={y(p.v)} r={6} fill="var(--field)" stroke="var(--surface)" strokeWidth={2} />
              <text x={x(p.at)} y={y(p.v) - 11} fontSize={14} fontWeight={700} fill="var(--t1)" textAnchor="middle">{comma(p.v)}</text>
            </>
          ) : (
            <text x={x(p.at)} y={H - PB - 6} fontSize={14} fill="var(--t3)" textAnchor="middle">—</text>
          )}
          <text x={x(p.at)} y={H - 7} fontSize={14} fill="var(--t3)" textAnchor="middle">{p.label}</text>
        </g>
      ))}
    </svg>
  );
}
