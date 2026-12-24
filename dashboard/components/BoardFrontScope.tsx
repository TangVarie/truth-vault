"use client";

import { createContext, useContext, useEffect, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import { cnNum, comma } from "@/config/showcase";

type Front = {
  id: string;
  label: string;
  dImp: number;
  dBk: number;
  notes: number;
  pct: number;
};
type Hit = {
  rank: number;
  id: string;
  label: string;
  interactions: number;
  impressions: number;
};
type Scope = {
  fronts: Front[];
  totalImp: number;
  hits: Hit[];
  active: string | null;
  setActive: (id: string | null) => void;
  oOk: boolean;
  oBaokuan: number;
  oNotes: number;
};

const Ctx = createContext<Scope | null>(null);
const NO_IMP = "曝光未回收"; // 库里这条战线的曝光是 0: 不估, 直说没有

function useScope(): Scope {
  const value = useContext(Ctx);
  if (!value) throw new Error("BoardFrontScope context missing");
  return value;
}

/** 块上只写「ζ · 美妆」: 一张图里全是战线, 「战线」两个字不用每块写一遍 (读屏那份照写全称) */
const nameOf = (label: string) => label.replace(/^战线\s*(·\s*)?/, "");

export default function BoardFrontScope({
  fronts,
  totalImp,
  hits,
  oOk,
  oBaokuan,
  oNotes,
  children,
}: {
  fronts: Front[];
  totalImp: number;
  hits: Hit[];
  oOk: boolean;
  oBaokuan: number;
  oNotes: number;
  children: ReactNode;
}) {
  const [active, setActive] = useState<string | null>(null);

  useEffect(() => {
    if (active === null) return;
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") setActive(null);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [active]);

  return (
    <Ctx.Provider value={{ fronts, totalImp, hits, active, setActive, oOk, oBaokuan, oNotes }}>
      {children}
    </Ctx.Provider>
  );
}

export function BoardHeroCard({ span }: { span: string }) {
  const { fronts, totalImp, active, setActive, oOk } = useScope();
  const current = fronts.find((f) => f.id === active) ?? null;

  // 取数失败 (oOk=false, 全 0) 时数字显示「—」, 不对外显示「0 曝光」
  const big = current ? (current.dImp > 0 ? cnNum(current.dImp) : "—") : oOk ? cnNum(totalImp) : "—";
  return (
    <section className="bf-hero">
      {/* 全页只在这里说一次: 对外的数是展示口径 */}
      <p className="bf-disclose">公开展示口径</p>
      <div className={big.length > 5 ? "bf-num long" : "bf-num"}><span key={active ?? "all"} className={big === "—" ? "bf-num-swap na" : "bf-num-swap"}>{big}</span></div>
      <div className="bf-say">
        <p className="bf-sub" aria-live="polite">
          {current
            ? <>{current.label}{current.dImp > 0 ? ` · 占 ${Math.round(current.pct)}%` : ` · ${NO_IMP}`}</>
            : oOk ? <>累计内容曝光<span>{span}</span></> : "公开战绩快照同步中 · 稍后刷新"}
        </p>
        {current && (
          <button type="button" className="btn sec bf-back" onClick={() => setActive(null)}>返回全部战线</button>
        )}
      </div>
    </section>
  );
}

type Box = { x: number; y: number; w: number; h: number };
/** 面积 = 曝光占比 (squarified treemap)。W、H 只管长宽比, 回的是百分比。 */
export function treemap(values: number[], W: number, H: number): Box[] {
  const total = values.reduce((s, v) => s + v, 0) || 1;
  const areas = values.map((v) => (v / total) * W * H);
  const out: Box[] = [];
  let x = 0, y = 0, w = W, h = H, i = 0;
  while (i < areas.length) {
    const side = Math.min(w, h);
    const worst = (row: number[]) => {
      const sum = row.reduce((s, a) => s + a, 0);
      return Math.max(...row.map((a) => Math.max((side * side * a) / (sum * sum), (sum * sum) / (side * side * a))));
    };
    let n = 1;
    while (i + n < areas.length && worst(areas.slice(i, i + n + 1)) <= worst(areas.slice(i, i + n))) n++;
    const row = areas.slice(i, i + n), thick = row.reduce((s, a) => s + a, 0) / side;
    let off = 0;
    for (const a of row) {
      const len = a / thick;
      out.push(w >= h ? { x, y: y + off, w: thick, h: len } : { x: x + off, y, w: len, h: thick });
      off += len;
    }
    if (w >= h) { x += thick; w -= thick; } else { y += thick; h -= thick; }
    i += n;
  }
  return out.map((b) => ({ x: (b.x / W) * 100, y: (b.y / H) * 100, w: (b.w / W) * 100, h: (b.h / H) * 100 }));
}

// 占比到这个数才进大图; 再小的块放不下字, 排到图下面一排一样大的小格里
const MAP_MIN_PCT = 4;
// 占比到这个数, 块上放得下「N 资产 · N 爆款」, 悬停就不再重复一遍; 选中的那块也不出 (数已经在大数和下面的命中方块里)
const FACTS_SHOWN_PCT = 20;

export function BoardFrontMap() {
  const { fronts, active, setActive } = useScope();
  if (!fronts.length) return null;
  const big = fronts.filter((f) => f.pct >= MAP_MIN_PCT);
  const rest = fronts.filter((f) => f.pct < MAP_MIN_PCT);
  const wide = treemap(big.map((f) => f.dImp), 1184, 400), tall = treemap(big.map((f) => f.dImp), 350, 500);
  const pc = (n: number) => `${n.toFixed(3)}%`;

  const block = (p: Front, style?: CSSProperties) => {
    const on = active === p.id;
    const facts = `${comma(p.notes)} 资产 · ${comma(p.dBk)} 爆款`;
    return (
      <button
        type="button"
        key={p.id}
        className={`bf-block${style ? "" : " bf-small"}${on ? " on" : active ? " dim" : ""}`}
        aria-pressed={on}
        aria-label={`${p.label}, ${p.dImp > 0 ? `曝光 ${cnNum(p.dImp)}, 占 ${Math.round(p.pct)}%` : NO_IMP}, ${facts}`}
        data-tip={on || p.pct >= FACTS_SHOWN_PCT ? undefined : facts}
        onClick={() => setActive(on ? null : p.id)}
        style={style}
      >
        <span className="bf-in">
          <span className="bf-name">{nameOf(p.label)}</span>
          <span className="bf-val">{p.dImp > 0 ? cnNum(p.dImp) : <span className="bf-none">{NO_IMP}</span>}</span>
          {p.dImp > 0 && <span className="bf-facts">{facts}</span>}
        </span>
      </button>
    );
  };

  return (
    <section className="bf-map-wrap" aria-label="各战线的曝光">
      <div className="bf-map">
        {big.map((p, i) => block(p, {
          "--x": pc(wide[i].x), "--y": pc(wide[i].y), "--w": pc(wide[i].w), "--h": pc(wide[i].h),
          "--mx": pc(tall[i].x), "--my": pc(tall[i].y), "--mw": pc(tall[i].w), "--mh": pc(tall[i].h),
        } as CSSProperties))}
      </div>
      {rest.length > 0 && <div className="bf-rest">{rest.map((p) => block(p))}</div>}
    </section>
  );
}

/** 大方块是全部内容, 里面那块是爆款, 面积比就是命中率。点了一条战线就换成它的。 */
export function BoardHitRateCard() {
  const { fronts, active, oNotes, oBaokuan } = useScope();
  const current = fronts.find((f) => f.id === active) ?? null;
  const notes = current ? current.notes : oNotes, bk = current ? current.dBk : oBaokuan;
  const rate = notes > 0 ? bk / notes : 0;
  return (
    <section className="bf-sq" style={{ "--r": Math.sqrt(Math.min(1, rate)).toFixed(4) } as CSSProperties}>
      <p><b>{comma(notes)}</b>内容资产</p>
      <div>
        <i aria-hidden="true" />
        <p><b>{comma(bk)}</b>展示爆款{notes > 0 && <span className="bf-rate">命中率 {Math.round(rate * 1000) / 10}%</span>}</p>
      </div>
    </section>
  );
}

export function BoardTopHitsCard() {
  const { hits, active, setActive } = useScope();
  const shown = (active ? hits.filter((h) => h.id === active) : hits).slice(0, 8);
  const max = Math.max(1, ...hits.map((h) => h.interactions));

  return (
    <section>
      <h2 className="dsp">Top 爆款</h2>
      {/* 列宽走 board 页的 .bf-hits-grid (手机宽度下收窄); 这里不写 inline 列宽, 不然压过 class 的断点 */}
      {shown.length > 0 && <div className="bf-hits-grid bf-hits-head"><span /><span>互动</span><span>曝光</span></div>}
      {shown.length === 0 ? (
        <div className="bf-empty" role="status" aria-live="polite">
          <span>{hits.length > 0 ? "这条战线没有进榜的爆款" : "公开样本同步中 · 稍后刷新"}</span>
          {hits.length > 0 && (
            <button type="button" className="btn sec" onClick={() => setActive(null)}>看全部战线</button>
          )}
        </div>
      ) : (
        shown.map((h, i) => (
          <div key={`${active ?? "all"}-${h.rank}-${h.id}-${i}`} className="bf-hits-grid bf-hit-row" style={{ animationDelay: `${i * 25}ms` }}>
            <span className="bf-hit-name">{nameOf(h.label)}</span>
            {/* 条长 = 互动 */}
            <span className="bf-hit-bar"><i style={{ "--r": (h.interactions / max).toFixed(3) } as CSSProperties} /><b>{comma(h.interactions)}</b></span>
            <span className="bf-hit-imp">{cnNum(h.impressions)}</span>
          </div>
        ))
      )}
    </section>
  );
}
