import type { ReactNode } from "react";
import { comma } from "@/config/showcase";

/**
 * 工作台自己的小组件 (docs/35 第 3.2、5 节)。全是服务端组件：没有 "use client"，行数据不进任何客户端脚本。
 * 折叠用原生 <details>/<summary>，不靠浏览器脚本。颜色和断点照 /console (app/console/page.tsx)。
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
.wb-today{border:1px solid ${BORD};border-radius:14px;padding:10px 14px;margin-top:10px}
.wb-today h3{font-size:14px}
.wb-today .n{font-weight:500;font-size:12px;color:${MUTE}}
.wb-today ul{list-style:none;margin-top:4px}
.wb-today li{padding:6px 0;border-top:1px solid rgba(255,255,255,0.05);font-size:13px}
.wb-today li:first-child{border-top:0}
.wb-today .say{font-size:12.5px;color:#cfd3da;margin-top:2px;line-height:1.6}
.wb .code-dim{font-family:${mono};font-size:11px;color:${MUTE};margin-left:6px}
.wb h2{font-size:22px;font-weight:800;letter-spacing:-0.02em}
.wb h3{font-size:16px;font-weight:800}
.wb h4{font-size:13.5px;font-weight:700;margin-top:12px}
.wb-sub{font-size:12.5px;color:#cfd3da;margin-top:4px;line-height:1.6}
.wb-mute{font-size:12px;color:${MUTE};margin-top:6px;line-height:1.6}
.wb-tw{overflow-x:auto;margin-top:10px;-webkit-overflow-scrolling:touch}
.wb table{border-collapse:collapse;font-size:12.5px;min-width:100%}
.wb th{font-weight:600;color:${MUTE};text-align:left;padding:6px 10px;border-bottom:1px solid ${BORD};white-space:nowrap}
.wb td{padding:6px 10px;border-bottom:1px solid rgba(255,255,255,0.04);vertical-align:top;white-space:nowrap}
.wb td.wrap{white-space:normal;min-width:160px}
.wb .num{font-family:${mono};text-align:right}
.wb .code{font-family:${mono};font-size:12px;color:#e8e6e3}
.wb-empty{font-size:12.5px;color:${MUTE};border:1px dashed ${BORD};border-radius:12px;padding:10px 12px;margin-top:10px}
.wb-tag{display:inline-block;border:1px solid rgba(255,255,255,0.18);border-radius:999px;padding:1px 8px;font-size:11.5px;margin:0 4px 2px 0}
.wb-curves{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px;margin-top:10px}
.wb-curve{border:1px solid ${BORD};border-radius:14px;padding:10px 12px}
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

/** 账号格：有名字提示 (首字加 **) 就先写提示，码跟在后面是灰色小字；没有提示只写码。没有账号写「没有账号」。 */
export function Who({ code, hint }: { code: string | null; hint?: string | null }) {
  if (!code) return <>没有账号</>;
  if (!hint) return <span className="code">{code}</span>;
  return <span>{hint}<span className="code-dim">{code}</span></span>;
}

/** 帖子格：「MM-DD 发的帖」，码跟在后面是灰色小字。 */
export function Post({ code, day }: { code: string; day: string | null }) {
  return <span>{day ? `${day.slice(5)} 发的帖` : "不知道哪天发的帖"}<span className="code-dim">{code}</span></span>;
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
