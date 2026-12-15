"use client";

import { useEffect, useRef, useState } from "react";
import type { CSSProperties } from "react";

type SolveItem = { t: string; d: string; c: string };
type RocItem = { k: string; t: string; h: string; d: string; c: string };

const MUTE = "#8A8F98";
const mono = "var(--font-geist-mono)";
const sans = "var(--font-geist-sans)";

const BOOK_INNER = [
  { title: "破局 · 认知入口定义", steps: ["高频生活痛点切入", "搜索词矩阵占位"] },
  { title: "破局 · 真人场景分发", steps: ["去中心化素人表达", "规避硬广排斥"] },
  { title: "破局 · 复利资产沉淀", steps: ["长尾搜索持续承接", "轮次递进加固"] },
  { title: "破局 · 验证闭环承接", steps: ["多维口碑交叉印证", "消除临门顾虑"] },
];

export function PublicNavBusy() {
  useEffect(() => {
    const links = Array.from(document.querySelectorAll<HTMLAnchorElement>("a[data-pub-navlink]"));
    const timers = new Map<HTMLAnchorElement, number>();
    const restores = new Map<HTMLAnchorElement, number>();

    const clear = (el: HTMLAnchorElement) => {
      const t = timers.get(el);
      if (t != null) {
        window.clearTimeout(t);
        timers.delete(el);
      }
      const r = restores.get(el);
      if (r != null) {
        window.clearTimeout(r);
        restores.delete(el);
      }
      el.classList.remove("pub-nav-busy");
      el.style.removeProperty("min-width");
    };

    const onClick = (ev: MouseEvent) => {
      if (
        ev.defaultPrevented ||
        ev.button !== 0 ||
        ev.metaKey ||
        ev.ctrlKey ||
        ev.shiftKey ||
        ev.altKey
      ) {
        return;
      }
      const el = ev.currentTarget as HTMLAnchorElement;
      if (el.target === "_blank" || timers.has(el)) return;
      const width = Math.round(el.getBoundingClientRect().width);
      const timer = window.setTimeout(() => {
        timers.delete(el);
        if (!document.body.contains(el)) return;
        if (width > 0) el.style.minWidth = `${width}px`;
        el.classList.add("pub-nav-busy");
        const restore = window.setTimeout(() => clear(el), 4000);
        restores.set(el, restore);
      }, 300);
      timers.set(el, timer);
    };

    const onPageShow = () => {
      for (const el of [...timers.keys(), ...restores.keys()]) clear(el);
    };

    for (const link of links) link.addEventListener("click", onClick);
    window.addEventListener("pageshow", onPageShow);
    return () => {
      for (const link of links) link.removeEventListener("click", onClick);
      window.removeEventListener("pageshow", onPageShow);
      for (const el of [...timers.keys(), ...restores.keys()]) clear(el);
    };
  }, []);
  return null;
}

export function BookSolveGrid({ items }: { items: SolveItem[] }) {
  const [active, setActive] = useState<number | null>(null);

  useEffect(() => {
    if (active === null) return;
    const onDown = (ev: PointerEvent) => {
      const target = ev.target;
      if (target instanceof Element && !target.closest(".pub-book")) setActive(null);
    };
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") {
        setActive(null);
        (document.activeElement as HTMLElement | null)?.blur();
      }
    };
    document.addEventListener("pointerdown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [active]);

  return (
    <section style={{ marginTop: 40 }}>
      <div style={{ fontFamily: mono, fontSize: 11, letterSpacing: "0.18em", textTransform: "uppercase", color: MUTE }}>
        WE SOLVE · 我们解决的典型问题
      </div>
      <div className="pub-book-grid">
        {items.map((s, i) => {
          const inner = BOOK_INNER[i] ?? BOOK_INNER[0];
          const open = active === i;
          return (
            <div
              key={s.t}
              className="pub-book"
              role="button"
              tabIndex={0}
              aria-label={`${s.t}，查看破局动作`}
              aria-expanded={open}
              data-open={open ? "true" : "false"}
              onClick={() => setActive((cur) => (cur === i ? null : i))}
              onKeyDown={(ev) => {
                if (ev.key === "Enter" || ev.key === " ") {
                  ev.preventDefault();
                  setActive((cur) => (cur === i ? null : i));
                }
              }}
            >
              <span className="pub-book-sh pub-book-sh-rest" aria-hidden="true" />
              <span className="pub-book-sh pub-book-sh-open" aria-hidden="true" />
              <span className="pub-book-back" aria-hidden="true" />
              {[3, 2, 1].map((n) => (
                <span key={n} className="pub-book-page" data-n={n} aria-hidden="true">
                  {n === 1 ? (
                    <span className="pub-book-inner">
                      <span className="pub-book-ck" style={{ background: s.c }} />
                      <span className="pub-book-it">{inner.title}</span>
                      {inner.steps.map((step) => (
                        <span key={step} className="pub-book-step">{step}</span>
                      ))}
                    </span>
                  ) : null}
                </span>
              ))}
              <div className="pub-book-cover">
                <div className="pub-book-head">
                  <span className="pub-book-dot" style={{ background: s.c }} />
                  <span className="pub-book-title">{s.t}</span>
                </div>
                <p className="pub-book-desc">{s.d}</p>
              </div>
            </div>
          );
        })}
      </div>
      <div style={{ fontFamily: mono, fontSize: 12, color: MUTE, marginTop: 16 }}>
        尤其擅长 · 传统投放受限 / 达人接广受制的品类
      </div>
    </section>
  );
}

function RocDiagram({ kind, color }: { kind: string; color: string }) {
  if (kind === "R") {
    return (
      <svg viewBox="0 0 260 220" width="100%" aria-hidden="true" className="pub-roc-svg">
        {[0, 1, 2, 3].map((row) =>
          [0, 1, 2, 3].map((col) => {
            const hot = row === 1 && col >= 1 && col <= 2;
            const x = 42 + col * 44;
            const y = 40 + row * 40;
            return (
              <g key={`${row}-${col}`}>
                <rect x={x} y={y} width="32" height="24" rx="5" fill={hot ? "rgba(198,242,78,0.14)" : "rgba(255,255,255,0.04)"} stroke={hot ? color : "rgba(255,255,255,0.12)"} strokeWidth={hot ? 1.5 : 1} />
                {hot ? <rect x={x + 7} y={y + 10} width="18" height="3" rx="1.5" fill={color} /> : null}
              </g>
            );
          })
        )}
        <path d="M 38 180 H 222" stroke="rgba(255,255,255,0.14)" strokeDasharray="3 5" />
        <circle cx="196" cy="180" r="5" fill={color} opacity="0.85" />
        <circle cx="196" cy="180" r="13" fill="none" stroke={color} opacity="0.35" />
      </svg>
    );
  }
  if (kind === "O") {
    return (
      <svg viewBox="0 0 260 220" width="100%" aria-hidden="true" className="pub-roc-svg">
        <circle cx="130" cy="110" r="24" fill="rgba(198,242,78,0.08)" stroke={color} strokeWidth="1.4" />
        <circle cx="130" cy="110" r="48" fill="none" stroke={color} strokeWidth="1" opacity="0.55" />
        <circle cx="130" cy="110" r="72" fill="none" stroke={color} strokeWidth="1" opacity="0.3" strokeDasharray="4 6" />
        {[0, 1, 2, 3, 4, 5].map((n) => {
          const a = (Math.PI * 2 * n) / 6;
          return (
            <g key={n}>
              <line x1={130 + Math.cos(a) * 26} y1={110 + Math.sin(a) * 26} x2={130 + Math.cos(a) * 66} y2={110 + Math.sin(a) * 66} stroke={color} strokeWidth="0.8" opacity="0.4" />
              <circle cx={130 + Math.cos(a) * 66} cy={110 + Math.sin(a) * 66} r="3.4" fill={n % 2 ? color : "rgba(255,255,255,0.35)"} />
            </g>
          );
        })}
        <circle cx="130" cy="110" r="7" fill={color} opacity="0.85" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 260 220" width="100%" aria-hidden="true" className="pub-roc-svg">
      <path d="M 28 50 C 94 50, 94 110, 136 110 C 94 110, 94 170, 28 170" fill="none" stroke={color} strokeWidth="1.5" opacity="0.7" />
      <path d="M 42 78 C 98 78, 104 110, 136 110 C 104 110, 98 142, 42 142" fill="none" stroke={color} strokeWidth="1" opacity="0.4" />
      <circle cx="136" cy="110" r="20" fill="rgba(198,242,78,0.10)" stroke={color} strokeWidth="1.5" />
      <circle cx="136" cy="110" r="5" fill={color} />
      <path d="M 158 110 H 222" stroke={color} strokeWidth="1.6" />
      <circle cx="222" cy="110" r="17" fill="none" stroke={color} strokeWidth="1.2" opacity="0.65" />
      <path d="M 207 95 A 21 21 0 0 1 237 95" fill="none" stroke={color} strokeWidth="1.4" opacity="0.7" />
      <path d="M 216 82 L 237 95 L 214 104" fill="none" stroke={color} strokeWidth="1.4" opacity="0.7" />
      <circle cx="176" cy="96" r="2.5" fill="rgba(255,255,255,0.4)" />
    </svg>
  );
}

export function RocScrollStack({ items }: { items: RocItem[] }) {
  const rootRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const cards = Array.from(root.querySelectorAll<HTMLElement>(".pub-roc-card"));
    const reduce = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
    let raf = 0;
    let active = false;
    let docTops: number[] = [];
    let rootTop = 0;
    let lastW = 0;
    let lastH = 0;

    const clearVars = () => {
      root.style.removeProperty("--roc-p");
      cards.forEach((card) => card.style.removeProperty("--roc-k"));
    };

    const measure = () => {
      if (!active) return;
      const sy = window.scrollY || window.pageYOffset || 0;
      rootTop = root.getBoundingClientRect().top + sy;
      docTops = cards.map((card) => {
        let rel = 0;
        let node: HTMLElement | null = card;
        while (node && node !== root) {
          rel += node.offsetTop || 0;
          node = node.offsetParent as HTMLElement | null;
        }
        return rootTop + rel;
      });
    };

    const paint = () => {
      raf = 0;
      if (!active) return;
      const sy = window.scrollY || window.pageYOffset || 0;
      const vh = window.innerHeight || 896;
      const total = Math.max(1, root.offsetHeight - vh);
      const p = Math.max(0, Math.min(1, (sy - rootTop) / total));
      root.style.setProperty("--roc-p", p.toFixed(4));
      const step = 520 * Math.min(1.2, Math.max(0.7, vh / 896));
      cards.forEach((card, i) => {
        const inset = 28 + i * 18;
        const stickStart = docTops[i] - inset;
        const k = Math.max(0, Math.min(2 - i, (sy - stickStart) / step));
        card.style.setProperty("--roc-k", k.toFixed(3));
      });
    };

    const schedule = () => {
      if (!active || raf) return;
      raf = window.requestAnimationFrame(paint);
    };

    const setMode = () => {
      const ok = !(reduce?.matches ?? false) && window.innerHeight >= 560;
      if (!ok) {
        active = false;
        if (raf) {
          window.cancelAnimationFrame(raf);
          raf = 0;
        }
        clearVars();
        return;
      }
      active = true;
      measure();
      schedule();
    };

    const onResize = () => {
      const w = window.innerWidth;
      const h = window.innerHeight;
      if (w !== lastW || Math.abs(h - lastH) >= 120) {
        lastW = w;
        lastH = h;
        setMode();
      }
    };

    lastW = window.innerWidth;
    lastH = window.innerHeight;
    setMode();
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", onResize);
    window.addEventListener("orientationchange", onResize);
    if (reduce) {
      if (reduce.addEventListener) reduce.addEventListener("change", setMode);
      else if (reduce.addListener) reduce.addListener(setMode);
    }
    return () => {
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", onResize);
      window.removeEventListener("orientationchange", onResize);
      if (reduce) {
        if (reduce.removeEventListener) reduce.removeEventListener("change", setMode);
        else if (reduce.removeListener) reduce.removeListener(setMode);
      }
      if (raf) window.cancelAnimationFrame(raf);
      clearVars();
    };
  }, []);

  return (
    <section style={{ marginTop: 40 }} ref={rootRef} className="pub-roc">
      <div className="pub-roc-head">
        <div>
          <div style={{ fontFamily: mono, fontSize: 11, letterSpacing: "0.18em", textTransform: "uppercase", color: MUTE }}>核心方法论 · OUR METHOD</div>
          <h2 style={{ fontSize: "clamp(40px,6vw,80px)", fontWeight: 800, letterSpacing: "-0.03em", lineHeight: 1, marginTop: 10 }}>
            扶摇 <span style={{ color: "#C6F24E" }}>ROC</span>
          </h2>
        </div>
        <p style={{ fontSize: 14, lineHeight: 1.6, color: "#aeb4bd", maxWidth: 360 }}>
          自研体系化执行框架 —— 围绕品牌目标设计策略、滚动执行,<b style={{ color: "#fff" }}>三步为一轮、每轮递进</b>。
        </p>
      </div>
      <div className="pub-roc-rule" aria-hidden="true"><span /></div>
      <div className="pub-roc-stack">
        {items.map((r, i) => (
          <article key={r.k} className="pub-roc-card" style={{ "--tone": r.c } as CSSProperties}>
            <div className="pub-roc-top">0{i + 1} / STAGE {r.k} · {r.t}</div>
            <div className="pub-roc-body">
              <div className="pub-roc-left">
                <div className="pub-roc-key" style={{ color: r.c }}>{r.k}</div>
                <div className="pub-roc-title">{r.t}</div>
                <div className="pub-roc-h">{r.h} →</div>
                <p className="pub-roc-desc">{r.d}</p>
              </div>
              <div className="pub-roc-right">
                <RocDiagram kind={r.k} color={r.c} />
              </div>
            </div>
            <div className="pub-roc-shade" aria-hidden="true" />
          </article>
        ))}
      </div>
    </section>
  );
}

export default function PublicHomeInteractive({ solve, roc }: { solve: SolveItem[]; roc: RocItem[] }) {
  return (
    <div style={{ fontFamily: sans }}>
      <BookSolveGrid items={solve} />
      <RocScrollStack items={roc} />
    </div>
  );
}
