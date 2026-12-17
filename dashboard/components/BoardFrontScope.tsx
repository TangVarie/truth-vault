"use client";

import { createContext, useContext, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import CountUp from "@/components/CountUp";
import { cnNum, comma } from "@/config/showcase";

type Front = {
  project_id: string;
  label: string;
  short: string;
  color: string;
  dImp: number;
  dBk: number;
  notes: number;
  pct: number;
};
type Hit = {
  rank: number;
  project_id: string;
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
  topInteractions: number;
  projects: number;
};

const Ctx = createContext<Scope | null>(null);
const INKC = "#0E0E0E";
const SAGE = "#DDE6D6";
const MUTE = "#8A8F98";
const CORAL = "#F2542D";
const LIME = "#C6F24E";
const mono = "var(--font-geist-mono)";

function useScope(): Scope {
  const value = useContext(Ctx);
  if (!value) throw new Error("BoardFrontScope context missing");
  return value;
}

export default function BoardFrontScope({
  fronts,
  totalImp,
  hits,
  oOk,
  oBaokuan,
  topInteractions,
  projects,
  children,
}: {
  fronts: Front[];
  totalImp: number;
  hits: Hit[];
  oOk: boolean;
  oBaokuan: number;
  topInteractions: number;
  projects: number;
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
    <Ctx.Provider value={{ fronts, totalImp, hits, active, setActive, oOk, oBaokuan, topInteractions, projects }}>
      <div className="bb-grid">{children}</div>
    </Ctx.Provider>
  );
}

function Pill({ children }: { children: ReactNode }) {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 7, border: "1.5px solid rgba(0,0,0,0.42)", color: INKC, borderRadius: 999, padding: "6px 14px", fontSize: 12.5, fontWeight: 600, alignSelf: "flex-start", whiteSpace: "nowrap", flexShrink: 0 }}>
      {children}
    </span>
  );
}

export function BoardHeroCard({ span }: { span: string }) {
  const { fronts, totalImp, active, setActive, projects, oOk } = useScope();
  const current = fronts.find((f) => f.project_id === active) ?? null;
  const activeIndex = active === null ? 0 : Math.max(0, fronts.findIndex((f) => f.project_id === active) + 1);
  const legendRef = useRef<HTMLDivElement | null>(null);
  const pillRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const [ind, setInd] = useState({ x: 0, y: 0, w: 0, h: 0 });

  useEffect(() => {
    const measure = () => {
      const el = pillRefs.current[activeIndex];
      const wrap = legendRef.current;
      if (!el || !wrap) return;
      const rect = el.getBoundingClientRect();
      const wr = wrap.getBoundingClientRect();
      if (!rect.width) return;
      // 胶囊直接设成选中按钮的位置和宽高 (图例换行时也跟到第二行), 只给 transform 过渡; 不对带边框的盒子做 scaleX
      setInd((prev) => {
        const next = { x: rect.left - wr.left + wrap.scrollLeft, y: rect.top - wr.top + wrap.scrollTop, w: rect.width, h: rect.height };
        return prev.x === next.x && prev.y === next.y && prev.w === next.w && prev.h === next.h ? prev : next;
      });
    };
    measure();
    window.addEventListener("resize", measure);
    const timer = window.setTimeout(measure, 80);
    return () => {
      window.removeEventListener("resize", measure);
      window.clearTimeout(timer);
    };
  }, [activeIndex, fronts]);

  // 取数失败 (oOk=false, 全 0) 时数字显示「—」, 不对外显示「0 曝光 · 0 条战线」
  const sub = current
    ? `${current.label} · 累计曝光（占全域 ${Math.round(current.pct)}% · ${comma(current.notes)} 资产 / ${comma(current.dBk)} 爆款）`
    : oOk ? `累计内容曝光 · 由 ${projects} 条战线共同构成` : "公开战绩快照同步中 · 稍后刷新";

  return (
    <section className="s8 bb-card" style={{ background: SAGE, color: INKC, justifyContent: "space-between" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
        <Pill>{oOk ? `公开战绩组合 · ${projects} 条战线` : "公开战绩组合"}</Pill>
        <span style={{ fontSize: 12, fontWeight: 600, opacity: 0.55 }}>{span}</span>
      </div>
      <div style={{ marginTop: 18 }}>
        <div className="bf-num-wrap" style={{ fontWeight: 800, letterSpacing: "-0.045em", lineHeight: 0.84, fontSize: "clamp(50px,8vw,120px)" }}>
          <span key={active ?? "all"} className="bf-num-swap">
            {current ? cnNum(current.dImp) : oOk ? <CountUp value={totalImp} format="cn" duration={2200} /> : "—"}
          </span>
        </div>
        <div style={{ fontSize: 13, fontWeight: 600, opacity: 0.62, marginTop: 6 }}>{sub}</div>
        {current && (
          <button type="button" className="bf-back" onClick={() => setActive(null)}>
            返回全部战线
          </button>
        )}
      </div>
      <div style={{ marginTop: 20 }}>
        <div className="bf-stack" style={{ display: "flex", height: 16, borderRadius: 999, overflow: "hidden", gap: 2 }}>
          {fronts.map((p, i) => (
            <button
              type="button"
              key={p.project_id}
              className="bb-seg bf-seg"
              aria-label={`${p.label} 曝光占比 ${Math.round(p.pct)}%`}
              aria-pressed={active === p.project_id}
              data-tip={`${p.label} · 曝光 ${cnNum(p.dImp)}（${Math.round(p.pct)}%）· 点击聚焦`}
              onClick={() => setActive(active === p.project_id ? null : p.project_id)}
              style={{
                width: `${Math.max(2, p.pct)}%`,
                background: p.color,
                animationDelay: `${i * 0.12}s`,
                opacity: active && active !== p.project_id ? 0.25 : 1,
                border: 0,
                padding: 0,
                height: "100%",
                cursor: "pointer",
                transition: "opacity 220ms var(--ease-out-strong)",
              }}
            />
          ))}
        </div>
        <div className="bf-legend" ref={legendRef} style={{ display: "flex", flexWrap: "wrap", gap: "6px 18px", marginTop: 12, alignItems: "center" }}>
          <span
            className="bf-pill-indicator"
            aria-hidden="true"
            style={{
              opacity: ind.w > 0 ? 1 : 0,
              width: ind.w,
              height: ind.h,
              transform: `translate3d(${ind.x}px, ${ind.y}px, 0)`,
            }}
          />
          <button
            type="button"
            ref={(el) => { pillRefs.current[0] = el; }}
            className={`bf-pill${active === null ? " on" : ""}`}
            aria-pressed={active === null}
            onClick={() => setActive(null)}
          >
            全部<span className="bf-pill-pct">100%</span>
          </button>
          {fronts.map((p, i) => (
            <button
              type="button"
              key={p.project_id}
              ref={(el) => { pillRefs.current[i + 1] = el; }}
              className={`bf-pill${active === p.project_id ? " on" : ""}`}
              aria-pressed={active === p.project_id}
              onClick={() => setActive(active === p.project_id ? null : p.project_id)}
            >
              <span className="bf-dot" style={{ background: p.color }} />
              {p.label}<span className="bf-pill-pct">{Math.round(p.pct)}%</span>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}

export function BoardFrontCards() {
  const { fronts, active, setActive } = useScope();
  return (
    <>
      {fronts.map((p) => {
        const on = active === p.project_id;
        const dim = !!active && !on;
        return (
          <section
            key={p.project_id}
            className={`s3 bb-card bf-front-card${on ? " on" : ""}`}
            role="button"
            tabIndex={0}
            aria-pressed={on}
            aria-label={`聚焦战线 ${p.label}`}
            onClick={() => setActive(on ? null : p.project_id)}
            onKeyDown={(ev) => {
              if (ev.key === "Enter" || ev.key === " ") {
                ev.preventDefault();
                setActive(on ? null : p.project_id);
              }
            }}
            style={{
              background: p.color,
              color: INKC,
              justifyContent: "space-between",
              minHeight: 168,
              opacity: dim ? 0.52 : 1,
              transform: on ? "translateY(-3px)" : "none",
              outline: on ? "2px solid #fff" : "none",
              outlineOffset: -2,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
              <Pill>{p.label}</Pill>
              <span style={{ fontSize: 11, fontWeight: 700, opacity: 0.6 }}>{p.short}</span>
            </div>
            <div style={{ marginTop: 14 }}>
              <div style={{ fontWeight: 800, letterSpacing: "-0.04em", lineHeight: 0.9, fontSize: "clamp(32px,3.4vw,48px)" }}>{cnNum(p.dImp)}</div>
              <div style={{ fontSize: 12, fontWeight: 600, opacity: 0.6, marginTop: 4 }}>累计曝光</div>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12.5, fontWeight: 600, marginTop: 14 }}>
              <span>{comma(p.notes)} 资产</span><span>{comma(p.dBk)} 爆款</span>
            </div>
          </section>
        );
      })}
    </>
  );
}

function ScopeEmptyIcon() {
  return (
    <span className="bf-empty-ico" aria-hidden="true">
      <svg width="22" height="22" viewBox="0 0 16 16" fill="none">
        <path d="M7 1.8a5.2 5.2 0 1 1 0 10.4A5.2 5.2 0 0 1 7 1.8Z" fill="rgba(255,255,255,0.12)" />
        <path d="M7 4.3a2.7 2.7 0 0 1 2.7 2.7" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
        <path d="m10.8 10.8 3 3" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      </svg>
    </span>
  );
}

export function BoardTopHitsCard() {
  const { fronts, hits, active, setActive, oOk, oBaokuan, topInteractions } = useScope();
  const current = fronts.find((f) => f.project_id === active) ?? null;
  const filtered = active ? hits.filter((h) => h.project_id === active) : hits;
  const shown = filtered.slice(0, 8);
  const emptyFront = !!current && filtered.length === 0 && hits.length > 0;
  const emptyGlobal = hits.length === 0;

  const summary = !oOk
    ? "—"
    : current
    ? `该战线命中样本 ${filtered.length} 条 · 共 ${comma(oBaokuan)} 条`
    : `共 ${comma(oBaokuan)} 条 · 单篇最高 ${comma(topInteractions)} 互动`;

  return (
    <section className="s12 bb-tile">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
        <span style={{ display: "inline-flex", alignItems: "center", gap: 7, border: "1.5px solid rgba(255,255,255,0.22)", color: "#fff", borderRadius: 999, padding: "6px 14px", fontSize: 12.5, fontWeight: 600, whiteSpace: "nowrap", flexShrink: 0 }}>Top 爆款 · 样本</span>
        <span style={{ fontSize: 11, color: MUTE, fontFamily: mono }}>{summary}</span>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "44px 1fr 130px 150px 70px", gap: 12, fontSize: 10.5, color: MUTE, fontFamily: mono, letterSpacing: "0.08em", paddingBottom: 8, borderBottom: "1px solid rgba(255,255,255,0.08)" }}>
        <span>#</span><span>战线</span><span style={{ textAlign: "right" }}>互动</span><span style={{ textAlign: "right" }}>曝光</span><span style={{ textAlign: "right" }}>态</span>
      </div>
      {emptyFront || emptyGlobal ? (
        <div className="bf-empty" role="status" aria-live="polite">
          <ScopeEmptyIcon />
          <span>{emptyFront ? "当前战线暂无进入全域前列的公开样本" : "公开样本同步中 · 稍后刷新查看"}</span>
          {emptyFront && (
            <button type="button" className="bf-ghost" onClick={() => setActive(null)}>查看全部战线</button>
          )}
        </div>
      ) : (
        shown.map((h, i) => (
          <div
            key={`${active ?? "all"}-${h.rank}-${h.project_id}-${i}`}
            className="bf-hit-row"
            style={{
              display: "grid",
              gridTemplateColumns: "44px 1fr 130px 150px 70px",
              gap: 12,
              alignItems: "center",
              padding: "11px 0",
              borderBottom: "1px solid rgba(255,255,255,0.08)",
              fontSize: 14.5,
              animationDelay: `${i * 25}ms`,
            }}
          >
            <span style={{ fontWeight: 800, color: h.rank === 1 ? CORAL : "#fff" }}>{h.rank}</span>
            <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{h.label}</span>
            <span style={{ textAlign: "right", fontFamily: mono }}>{comma(h.interactions)}</span>
            <span style={{ textAlign: "right", fontFamily: mono, color: CORAL }}>{cnNum(h.impressions)}</span>
            <span style={{ textAlign: "right" }}>
              <span style={{ fontSize: 11, fontWeight: 700, color: oOk ? LIME : MUTE, border: `1px solid ${oOk ? `${LIME}66` : "rgba(255,255,255,0.16)"}`, borderRadius: 999, padding: "2px 9px" }}>{oOk ? "爆" : "暂缓"}</span>
            </span>
          </div>
        ))
      )}
    </section>
  );
}
