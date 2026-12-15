import type { ReactNode } from "react";
import { comma } from "@/config/showcase";

/**
 * 工作台自己的小组件 (docs/35 第 3.2、3.3、5 节)。全是服务端组件：没有 "use client"，行数据不进任何客户端脚本。
 * 折叠用原生 <details>/<summary>，不靠浏览器脚本。颜色和断点照 /console (app/console/page.tsx)。
 * owner 看的名字 (v_labels) 只画成格子里的字和「原帖↗」链接：不放进 title=、data-*，也不进 localStorage。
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
export const mono = "var(--font-geist-mono)";
export const sans = "var(--font-geist-sans)";

export const css = `
.wb{max-width:1280px;margin:0 auto;padding:0 20px 64px}
.wb-sec{background:${PANEL};border:1px solid ${BORD};border-radius:20px;padding:18px 20px;margin-top:16px}
.wb-blk{border-top:1px solid ${BORD};padding-top:8px;margin-top:8px}
.wb-blk:first-of-type{border-top:0;margin-top:2px}
.wb-blk>summary{font-size:15px;font-weight:800}
.wb-fold{margin-top:8px}
.wb-fold>summary{cursor:pointer;list-style:none;padding:3px 0;line-height:1.55}
.wb-fold>summary::-webkit-details-marker{display:none}
.wb-fold>summary::before{content:"▸";display:inline-block;width:1.2em;color:${MUTE}}
.wb-fold[open]>summary::before{content:"▾"}
.wb-fold-in{padding-left:1.2em}
.wb-fold.sub>summary{font-size:12px;color:${MUTE}}
.wb-fold.five>summary{font-size:13px;font-weight:700}
.wb-fold.idle>summary{font-size:13.5px}
.wb-fold.shadow{margin-top:0}
.wb-fold.shadow>summary{font-size:15px;font-weight:800}
.wb-nw{white-space:nowrap}
.wb-fold .n{font-weight:500;font-size:12.5px;color:${MUTE}}
.wb-today{border:1px solid ${BORD};border-radius:12px;padding:10px 14px;margin-top:10px}
.wb-today h3{font-size:14px}
.wb-today .n{font-weight:500;font-size:12px;color:${MUTE}}
.wb-today ul{list-style:none;margin-top:4px}
.wb-today li{padding:6px 0;border-top:1px solid rgba(255,255,255,0.05);font-size:13px}
.wb-today li:first-child{border-top:0}
.wb-today .say{font-size:12.5px;color:#cfd3da;margin-top:2px;line-height:1.6}
.wb .code-dim{font-family:${mono};font-size:11px;color:${MUTE};margin-left:6px}
.wb .ext{color:${LAV};text-decoration:none;margin-left:6px;font-size:12px;white-space:nowrap}
.wb .ext:hover{text-decoration:underline}
.wb .wb-tag.clash{color:${CORAL};border-color:${CORAL};margin:0 0 0 6px}
.wb h2{font-size:22px;font-weight:800;letter-spacing:-0.02em}
.wb h3{font-size:16px;font-weight:800}
.wb h4{font-size:13.5px;font-weight:700;margin-top:12px}
.wb-sub{font-size:12.5px;color:#cfd3da;margin-top:4px;line-height:1.6}
.wb-mute{font-size:12px;color:${MUTE};margin-top:6px;line-height:1.6}
.wb-tw{overflow-x:auto;margin-top:10px;-webkit-overflow-scrolling:touch;background:linear-gradient(to right,${PANEL} 30%,rgba(20,20,22,0)) left center/24px 100% no-repeat local,linear-gradient(to left,${PANEL} 30%,rgba(20,20,22,0)) right center/24px 100% no-repeat local,radial-gradient(farthest-side at 0 50%,rgba(0,0,0,0.32),transparent) left center/12px 100% no-repeat scroll,radial-gradient(farthest-side at 100% 50%,rgba(0,0,0,0.32),transparent) right center/12px 100% no-repeat scroll}
.wb table{border-collapse:collapse;font-size:12.5px;min-width:100%}
.wb th{font-weight:600;color:${MUTE};text-align:left;padding:6px 10px;border-bottom:1px solid ${BORD};white-space:nowrap}
.wb td{padding:6px 10px;border-bottom:1px solid rgba(255,255,255,0.04);vertical-align:top;white-space:nowrap}
.wb td.wrap{white-space:normal;min-width:160px}
.wb .num{font-family:${mono};text-align:right;font-variant-numeric:tabular-nums}
.wb .code{font-family:${mono};font-size:12px;color:#e8e6e3}
.wb-empty{font-size:12.5px;color:${MUTE};border:1px dashed ${BORD};border-radius:8px;padding:10px 12px;margin-top:10px}
.wb-tag{display:inline-block;border:1px solid rgba(255,255,255,0.18);border-radius:999px;padding:1px 8px;font-size:11.5px;margin:0 4px 2px 0}
.wb-curves{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px;margin-top:10px}
.wb-curve{border:1px solid ${BORD};border-radius:12px;padding:10px 12px}
.wb-anchor{scroll-margin-top:74px}
@media(max-width:560px){.wb{padding:0 16px 48px}.wb-sec{padding:14px 14px}.wb h2{font-size:19px}}
`;

export function fmt(n: number | null | undefined): string {
  return n == null ? "缺" : comma(n);
}

export function pct(a: number, b: number): string {
  return b > 0 ? `${Math.round((a / b) * 100)}%` : "—";
}

/** 折叠：原生 <details>/<summary>。收起时只露 summary 那一行。 */
export function Fold({ summary, open, className, children }: { summary: ReactNode; open?: boolean; className?: string; children: ReactNode }) {
  return (
    <details className={className ? `wb-fold ${className}` : "wb-fold"} open={open}>
      <summary>{summary}</summary>
      <div className="wb-fold-in">{children}</div>
    </details>
  );
}

/**
 * 一块：收起时那一行是「N · 块名 — 计数」或「N · 块名 — 空：为什么」(note)。有内容的默认展开，空的默认收起。
 * 展开先是标题下那一句 (lead，原话不改)，再是表；说明段收在块里的「口径和依据」。
 */
export function Block({ title, note, open, lead, children }: { title: string; note: string; open: boolean; lead: ReactNode; children: ReactNode }) {
  return (
    <Fold className="wb-blk" open={open} summary={<>{title} <span className="n">— {note}</span></>}>
      <p className="wb-sub">{lead}</p>
      {children}
    </Fold>
  );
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
 * 码跟在后面是灰色小字 (跟工程说哪个号时报码)。没有账号写「没有账号」。
 */
export function Who({ code, hint, names }: { code: string | null; hint?: string | null; names?: Lab[] }) {
  if (!code) return <>没有账号</>;
  const known = (names ?? []).flatMap((x) => (x.label ? [x.label] : []));
  if (known.length > 0) {
    return (
      <span>
        {known.map((s, i) => <span key={i}>{i > 0 ? " / " : ""}{acctName(s)}</span>)}
        {(names ?? []).length > 1 && <span className="wb-tag clash">码撞了</span>}
        <span className="code-dim">{code}</span>
      </span>
    );
  }
  if (!hint) return <span className="code">{code}</span>;
  return <span>{hint}<span className="code-dim">{code}</span></span>;
}

/**
 * 帖子格：有【标题】写「「标题」」，没有写「MM-DD 发的帖」；链接过了白名单再跟一个「原帖↗」(新窗口打开，不带来源)，
 * 没有链接只写字。码跟在后面是灰色小字。
 */
export function Post({ code, day, names }: { code: string; day: string | null; names?: Lab[] }) {
  const dated = day ? `${day.slice(5)} 发的帖` : "不知道哪天发的帖";
  const list: Lab[] = names && names.length > 0 ? names : [{ label: null, link: null }];
  return (
    <span>
      {list.map((x, i) => {
        const href = x.link && XHS_LINK.test(x.link) ? x.link : null;
        return (
          <span key={i}>
            {i > 0 ? " / " : ""}
            {x.label ? `「${x.label}」` : dated}
            {href && <a className="ext" href={href} target="_blank" rel="noreferrer noopener nofollow">原帖↗</a>}
          </span>
        );
      })}
      {list.length > 1 && <span className="wb-tag clash">码撞了</span>}
      <span className="code-dim">{code}</span>
    </span>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="wb-empty">{children}</div>;
}

export function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="wb-tw">
      <table>
        <thead>
          <tr>{head.map((h) => <th key={h}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** 投流前后的评论数：基线 / 当天 / 第 1、3、7 天。缺的点断开、不画，不补 0。 */
export function BoostChart({ points }: { points: { label: string; at: number; v: number | null }[] }) {
  const W = 260, H = 92, PL = 8, PR = 8, PT = 10, PB = 26;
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
      {segs.length > 0 && <path d={segs.join("")} fill="none" stroke={LIME} strokeWidth={2} />}
      {points.map((p) => (
        <g key={p.label}>
          {p.v != null ? (
            <>
              <circle cx={x(p.at)} cy={y(p.v)} r={3} fill={LIME} />
              <text x={x(p.at)} y={y(p.v) - 5} fontSize={9} fill="#e8e6e3" textAnchor="middle" fontFamily={mono}>{comma(p.v)}</text>
            </>
          ) : (
            <text x={x(p.at)} y={H - PB - 4} fontSize={9} fill={MUTE} textAnchor="middle">缺</text>
          )}
          <text x={x(p.at)} y={H - 8} fontSize={9} fill={MUTE} textAnchor="middle">{p.label}</text>
        </g>
      ))}
    </svg>
  );
}
