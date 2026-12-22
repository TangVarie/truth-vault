"use client";

import { useEffect, useState } from "react";

const BG = "#0A0A0B", OLIVE = "#B0A41C", LAV = "#BFB9E6", CORAL = "#F2542D", LIME = "#C6F24E", INKC = "#0E0E0E";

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

/**
 * 增长回路: 心智 → 决策 → 复利绕回来, 每一圈比上一圈大。这张图替掉了原来的增长链路三格、问题四格、ROC 三张卡、为什么越久越值钱三格 (TV D-277)。
 * 一圈四段 = 四个客户问题各自的解法, 同一个颜色、同一个字母; 点一条问题, 图上只亮它那一段。
 */
type Step = { k: string; c: string; mind: number; ask: string; by: string; how: [string, string] };
const STEPS: Step[] = [
  { k: "R", c: CORAL, mind: 0, ask: "新品类没人懂", by: "关键词工程", how: ["高频生活痛点切入", "搜索词矩阵占位"] },
  { k: "O", c: OLIVE, mind: 0, ask: "敏感品类没法投", by: "场景化引爆", how: ["去中心化素人表达", "规避硬广排斥"] },
  { k: "C", c: LIME, mind: 1, ask: "被种草不下单", by: "承接转化", how: ["多维口碑交叉印证", "消除临门顾虑"] },
  { k: "", c: LAV, mind: 2, ask: "投完留不住", by: "数据飞轮", how: ["长尾搜索持续承接", "轮次递进加固"] },
];
const MINDS = [
  { t: "心智", x: 0, y: -226, a: "middle" as const },
  { t: "决策", x: 196, y: 262, a: "start" as const },
  { t: "复利", x: -210, y: 292, a: "end" as const },
];

// 对数螺旋: 每转一圈放大 GROW 倍。turn 从 0 数起, 9 点钟方向出发、顺时针; 外沿到前一圈外沿之间就是这一圈的色带。
const LAPS = 3, GROW = 1.7, R_END = 300;
const edge = (turn: number) => R_END * GROW ** (turn - LAPS);
const at = (turn: number, r: number) => {
  const a = Math.PI + turn * Math.PI * 2;
  return `${(Math.cos(a) * r).toFixed(1)} ${(Math.sin(a) * r).toFixed(1)}`;
};
function band(from: number): string {
  const N = 28, turns = Array.from({ length: N + 1 }, (_, i) => from + (i / N) * 0.25);
  return `M${turns.map((t) => at(t, edge(t))).join("L")}L${turns.reverse().map((t) => at(t, edge(t - 1))).join("L")}Z`;
}
const BANDS = Array.from({ length: LAPS * 4 }, (_, i) => ({ step: i % 4, lap: Math.floor(i / 4), d: band(i / 4) }));
// 最外一圈每段正中放字母, 字跟着色带一起变大
const LETTER = [58, 66, 76, 66];
const letterAt = (step: number) => {
  const t = LAPS - 1 + step / 4 + 0.125;
  return at(t, (edge(t) + edge(t - 1)) / 2 + 2).split(" ").map(Number);
};

/** 第四段没有字母 (它不是 ROC 里的一步), 画一个绕回来的箭头 */
function LoopMark({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M20 12a8 8 0 1 1-2.6-5.9" /><path d="M20.5 2.5v5h-5" />
    </svg>
  );
}

function Spiral({ on }: { on: number | null }) {
  const lit = (step: number) => on === null || on === step;
  return (
    <svg className="gl-svg" viewBox="-345 -290 690 600" role="img" aria-label="增长回路: 关键词工程、场景化引爆建立心智, 承接转化完成决策, 数据飞轮带来复利, 再回到心智, 一圈比一圈大">
      {BANDS.map((b, i) => (
        <path key={i} className="gl-band" d={b.d} fill={STEPS[b.step].c} stroke={BG} strokeWidth="5" strokeLinejoin="round"
          style={{ opacity: (lit(b.step) ? 1 : 0.16) * [0.42, 0.7, 1][b.lap], animationDelay: `${i * 55}ms` }} />
      ))}
      {/* 复利那一段的尽头是箭头, 指回心智 */}
      <path className="gl-band" d="M-326 4 L-190 4 L-262 -104 Z" fill={LAV} stroke={LAV} strokeWidth="10" strokeLinejoin="round" style={{ opacity: lit(3) ? 1 : 0.16, animationDelay: "660ms" }} />
      {STEPS.map((s, i) => {
        const [x, y] = letterAt(i);
        const style = { opacity: lit(i) ? 1 : 0.25, fontSize: LETTER[i] };
        return s.k ? (
          <text key={i} className="gl-letter" x={x} y={y} textAnchor="middle" dominantBaseline="central" style={style}>{s.k}</text>
        ) : (
          <g key={i} color={INKC} transform={`translate(${x - LETTER[i] / 2} ${y - LETTER[i] / 2})`} style={style}><LoopMark size={LETTER[i]} /></g>
        );
      })}
      {MINDS.map((m, i) => (
        <text key={m.t} className="gl-mind" x={m.x} y={m.y} textAnchor={m.a} style={{ opacity: on === null || STEPS[on].mind === i ? 1 : 0.25 }}>{m.t}</text>
      ))}
    </svg>
  );
}

export default function GrowthLoop() {
  const [open, setOpen] = useState<number | null>(null);
  const [hover, setHover] = useState<number | null>(null);

  useEffect(() => {
    if (open === null) return;
    const onDown = (ev: PointerEvent) => {
      if (ev.target instanceof Element && !ev.target.closest(".gl-row")) setOpen(null);
    };
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") setOpen(null);
    };
    document.addEventListener("pointerdown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <section className="gl">
      <h2 className="gl-title">扶摇 <span style={{ color: LIME }}>ROC</span></h2>
      <Spiral on={open ?? hover} />
      <div className="gl-list">
        {STEPS.map((s, i) => (
          <div key={s.ask} className="gl-row">
            <h3>
              <button
                type="button"
                aria-expanded={open === i}
                aria-controls={`gl-how-${i}`}
                onClick={() => setOpen((cur) => (cur === i ? null : i))}
                onPointerEnter={(ev) => { if (ev.pointerType === "mouse") setHover(i); }}
                onPointerLeave={() => setHover(null)}
              >
                <span className="gl-tile" style={{ background: s.c }}>{s.k || <LoopMark size={22} />}</span>
                <span className="gl-ask">{s.ask}</span>
                <span className="gl-by" style={{ color: s.c }}>{s.by}</span>
              </button>
            </h3>
            <ul id={`gl-how-${i}`} hidden={open !== i}>
              {s.how.map((h) => <li key={h}>{h}</li>)}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}
