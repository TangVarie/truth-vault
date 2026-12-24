"use client";

import { useEffect, useState } from "react";
import { comma } from "@/config/showcase";

/**
 * 系统解构(视觉解构,看板版 —— 偏"真实运行")。
 * 关键:不写任何会累积的数据(否则每次进来都从原始值重刷,很怪)。
 * 白底、平涂: 青 = 库里和正在动的, 墨 = 字和爆款, 灰 = 其余。没有发光、渐变和一直跑的粒子; 系统开了「减少动态」就停在第一拍。
 * 全部"活"的都是【触发式文字事件 + 视觉活动】,纯循环、无状态累积:
 *  ① 解构层结构件实时流转(受控词表真值轮换)  ② 大书库偶发"入库"触发
 *  ③ AI 管理员实时触发 判级/借阅/修正拟合      ④ 全国真人网络触发 写稿/改稿/发稿 · IP 城市 + 点阵扫掠
 * 顺序靠线和箭头讲, 不编号; 经验卡、杠杆、受众的总数直接标在图上它们自己的位置, 页面别处不再写 (TV D-277)。
 * 平板和手机 (≤920px) 下 1200 宽的图缩下去字不到 13px, 手机上只剩 4px: 那时藏掉 SVG, 换成 5 个阶段的文字列表(字和图里的一样)。
 */

const FIELD = "var(--field)", INK = "var(--ink)", T2 = "var(--t2)", T3 = "var(--t3)", REST = "var(--border-strong)";

// 受控词表(真实取值)—— 解构层结构件实时流转
const VEMO = ["焦虑撬动", "认同感建立", "好奇驱动", "虚荣撬动", "共鸣释放", "恐惧撬动"];
const VARCH = ["同辈比较", "自我形象维护", "时间流逝感", "身份认同", "健康焦虑", "经济焦虑"];
const VAUD = ["中年女性", "年轻女性", "宝妈", "学生党", "银发女性", "通用"];
const VFMT = ["情感叙事", "场景植入", "直给推荐", "横评对比", "教程攻略", "认知重构"];
const EK = ["情绪杠杆", "人性原型", "目标受众", "内容形态"];
// 触发式事件素材
const CITIES = ["杭州", "成都", "广州", "西安", "武汉", "长沙", "重庆", "郑州", "南京", "青岛", "合肥", "佛山", "东莞", "沈阳", "昆明", "厦门"];
const NET = ["真人写稿", "真人改稿", "真人发稿", "流转解析", "真人互动"];
const MGR = ["判级 · 爆", "判级 · 趴", "判级 · 预备", "借阅经验卡", "修正拟合 ✓", "判级 · 参考"];

function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) >>> 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
type LatNode = { x: number; y: number; r: number; kind: 0 | 1 | 2 };
function libraryBars() {
  const r = mulberry32(7);
  return Array.from({ length: 20 }, (_, i) => ({ h: 30 + Math.round(r() * 108), lit: i % 6 === 3 }));
}
function latticeNodes(): LatNode[] {
  const r = mulberry32(99);
  const X0 = 842, X1 = 1180, Y0 = 108, Y1 = 336, step = 25;
  const cx = (X0 + X1) / 2, cy = (Y0 + Y1) / 2, maxd = Math.hypot(X1 - cx, Y1 - cy);
  const out: LatNode[] = [];
  for (let y = Y0; y <= Y1; y += step) {
    for (let x = X0; x <= X1; x += step) {
      const jx = x + (r() - 0.5) * 9, jy = y + (r() - 0.5) * 9;
      const dens = 1 - Math.hypot(jx - cx, jy - cy) / maxd;
      if (r() > 0.24 + dens * 0.58) continue;
      const k = r();
      const kind: 0 | 1 | 2 = jx > X1 - 54 && k > 0.6 ? 2 : k > 0.92 ? 1 : 0;
      out.push({ x: jx, y: jy, r: kind === 2 ? 3 : kind === 1 ? 2.4 : 1.5, kind });
    }
  }
  return out;
}
const LIB = libraryBars();
const LAT = latticeNodes();

type Counts = { cards: number; levers: number; audiences: number };

/** counts = null: 这次没读到库, 图照画, 数不写 */
export default function SystemDeconstruct({ counts }: { counts: Counts | null }) {
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const id = setInterval(() => setTick((t) => t + 1), 1300);
    return () => clearInterval(id);
  }, []);

  // 全部由 tick 纯函数派生(无累积):每次进来都一样的循环,不"从原始值重刷"
  const k = Math.floor(tick / 4);
  const chips = [VEMO[k % VEMO.length], VARCH[(k * 2 + 1) % VARCH.length], VAUD[(k * 3) % VAUD.length], VFMT[(k * 5 + 2) % VFMT.length]];
  const net = NET[tick % NET.length];
  const city = CITIES[(tick * 3) % CITIES.length];
  const mgr = MGR[Math.floor(tick / 2) % MGR.length];
  const flash = tick % 7 === 3;
  const sweep = tick;
  const kinds = [counts?.levers, undefined, counts?.audiences, undefined];
  const store = counts ? `${comma(counts.cards)} 张` : "";
  // 窄屏文字版: 5 个阶段, 标题 / 副行都取图里原有的字
  const stages = [
    { t: "解构", s: EK.map((e, i) => (kinds[i] ? `${e} ${kinds[i]} 种` : e)).join(" / ") },
    { t: "大书库 · 经验卡库", s: store },
    { t: "AI 管理员", s: mgr },
    { t: "去中心化 · 全国真人网络", s: `${net} · ${city}` },
    { t: "新爆款 · 复利回流", s: "" },
  ];
  const head = { fontSize: 22, fontWeight: 900, fill: "var(--t1)", fontFamily: "var(--f-dsp)" };
  const note = { fontSize: 15, fontFamily: "var(--f-sans)", fill: T2 };
  const line = { fill: "none", stroke: INK, strokeWidth: 1.5 };

  return (
    <>
      <style dangerouslySetInnerHTML={{ __html: `.sd-svg{display:block}.sd-list{display:none;list-style:none}@media(max-width:920px){.sd-svg{display:none}.sd-list{display:grid}}.sd-list li{position:relative;padding:0 0 24px 28px}.sd-list li::before{content:"";position:absolute;left:0;top:9px;width:12px;height:12px;border-radius:50%;background:var(--field)}.sd-list li:last-child::before{background:var(--ink)}.sd-list li:not(:last-child)::after{content:"";position:absolute;left:5px;top:25px;bottom:-5px;width:2px;background:var(--border-strong)}.sd-list b{display:block;font:900 20px/1.5 var(--f-dsp);color:var(--t1)}.sd-list span{display:block;margin-top:2px;font-size:14px;color:var(--t2)}` }} />
      <ol className="sd-list">
        {stages.map((st) => (
          <li key={st.t}>
            <b>{st.t}</b>
            {st.s && <span suppressHydrationWarning>{st.s}</span>}
          </li>
        ))}
      </ol>
      <svg className="sd-svg" viewBox="0 0 1200 420" width="100%" role="img" aria-label="系统解构:爆款解构成经验卡进入大书库, AI 管理员判级修正, 调度去中心化全国真人网络, 新爆款复利回流">
        <defs>
          <marker id="sx-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M1 1 L9 5 L1 9" fill="none" stroke={INK} strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></marker>
        </defs>

        {/* 解构:一条爆款拆成四个结构件(实时流转) */}
        <text x="4" y="24" style={head}>解构</text>
        {EK.map((label, i) => { const y = 62 + i * 62; return (
          <g key={`es${i}`}>
            <text x="4" y={y + 25} style={note}>{label}{kinds[i] ? <tspan dx="6" style={{ fill: T3 }}>{kinds[i]} 种</tspan> : null}</text>
            <rect x="138" y={y} width="122" height="38" rx="8" fill="var(--tint)" />
            <text x="199" y={y + 25} textAnchor="middle" style={{ ...note, fontWeight: 600, fill: INK }} suppressHydrationWarning>{chips[i]}</text>
            <path d={`M264 ${y + 19} C 300 ${y + 19}, 300 310, 334 310`} fill="none" stroke={REST} strokeWidth="1.5" />
          </g>
        ); })}

        {/* 大书库(偶发入库触发) */}
        <text x="340" y="24" style={head}>大书库 · 经验卡库</text>
        {counts && <text x="337" y="104" style={{ fontSize: 72, fontWeight: 800, fontStretch: "112%", letterSpacing: "-0.04em", fill: "var(--t1)", fontFamily: "var(--f-num)" }}>{comma(counts.cards)}</text>}
        {counts && flash && <text x="340" y="134" style={{ ...note, fontWeight: 600, fill: INK }}>经验卡入库 ✓</text>}
        {LIB.map((b, i) => { const x = 340 + i * 9.4; return <rect key={`lb${i}`} x={x} y={326 - b.h * 1.25} width="7" height={b.h * 1.25} rx="1.5" fill={b.lit ? FIELD : REST} />; })}

        {/* 借阅:库 → 管理员 */}
        <path d="M540 212 L604 212" {...line} markerEnd="url(#sx-arrow)" />
        <text x="572" y="198" textAnchor="middle" style={note}>借阅</text>

        {/* AI 管理员(大脑,实时触发判级/借阅/修正) */}
        <text x="664" y="24" textAnchor="middle" style={head}>AI 管理员</text>
        <circle cx="664" cy="212" r="50" fill={FIELD} />
        <rect x="652" y="200" width="24" height="24" rx="3" transform="rotate(45 664 212)" fill={INK} />
        <text x="664" y="298" textAnchor="middle" style={{ ...note, fontWeight: 600, fill: INK }} suppressHydrationWarning>{mgr}</text>

        {/* 调度 ⇄ 判级:管理员 ↔ 网络 */}
        <path d="M724 204 L832 204" {...line} markerEnd="url(#sx-arrow)" />
        <text x="780" y="190" textAnchor="middle" style={note}>调度</text>
        <path d="M838 222 L728 222" {...line} strokeDasharray="4 5" markerEnd="url(#sx-arrow)" />
        <text x="782" y="248" textAnchor="middle" style={note}>检查效果</text>

        {/* 去中心化 · 全国真人网络(触发 写稿/改稿/发稿 · IP 城市 + 活动扫掠) */}
        <text x="850" y="24" style={head}>去中心化 · 全国真人网络</text>
        <text x="850" y="56" style={{ ...note, fontWeight: 600, fill: INK }} suppressHydrationWarning>{net} · {city}</text>
        {LAT.map((n, i) => {
          const lit = (i * 3 + sweep) % 19 < 2;
          return <circle key={`ln${i}`} cx={n.x} cy={n.y} r={n.r * 2} fill={n.kind === 2 ? INK : lit || n.kind === 1 ? FIELD : REST} style={{ transition: "fill 480ms var(--ease-out)" }} />;
        })}

        {/* 复利回流: 从网络绕回书库 */}
        <path d="M 1158 350 C 1120 420, 560 424, 436 342" {...line} strokeWidth={2} markerEnd="url(#sx-arrow)" />
        <text x="790" y="374" textAnchor="middle" style={{ ...head, fontSize: 18 }}>新爆款 · 复利回流</text>
      </svg>
    </>
  );
}
