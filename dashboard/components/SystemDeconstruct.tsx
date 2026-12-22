"use client";

import { useEffect, useState } from "react";
import type { CSSProperties } from "react";
import { comma } from "@/config/showcase";

/**
 * 系统解构(视觉解构,看板版 —— 偏"真实运行")。
 * 关键:不写任何会累积的数据(否则每次进来都从原始值重刷,很怪)。
 * 全部"活"的都是【触发式文字事件 + 视觉活动】,纯循环、无状态累积:
 *  ① 解构层结构件实时流转(受控词表真值轮换)  ② 大书库偶发"入库"触发
 *  ③ AI 管理员实时触发 判级/借阅/修正拟合      ④ 全国真人网络触发 写稿/改稿/发稿 · IP 城市 + 点阵扫掠
 * 顺序靠线和箭头讲, 不编号; 经验卡、杠杆、受众的总数直接标在图上它们自己的位置, 页面别处不再写 (TV D-277)。
 * 手机宽度(≤560px)下 1200 宽的图会缩到 1/4、字只剩 4px: 那时藏掉 SVG, 换成 5 个阶段的文字列表(字和图里的一样)。
 */

const LIME = "#C6F24E", LAV = "#BFB9E6", CORAL = "#F2542D", MUTE = "#8A8F98";
const sans = "var(--font-geist-sans)";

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
  return Array.from({ length: 20 }, (_, i) => ({ h: 30 + Math.round(r() * 108), lime: i % 6 === 3 }));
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
  const store = counts ? `${comma(counts.cards)} 张策略经验卡` : "策略经验卡";
  // 窄屏文字版: 5 个阶段, 标题 / 副行都取图里原有的字
  const stages = [
    { c: CORAL, t: "解构", s: EK.map((e, i) => (kinds[i] ? `${e} ${kinds[i]} 种` : e)).join(" / ") },
    { c: LIME, t: "大书库 · 经验卡库", s: store },
    { c: LAV, t: "AI 管理员", s: mgr },
    { c: CORAL, t: "去中心化 · 全国真人网络", s: `${net} · ${city}` },
    { c: LIME, t: "新爆款 · 复利回流", s: "" },
  ];
  const head = { fontSize: 20, fontWeight: 800, fill: "#fff", fontFamily: sans, letterSpacing: "-0.01em" };
  const note = { fontSize: 15, fontFamily: sans };

  return (
    <>
      <style dangerouslySetInnerHTML={{ __html: `.sd-svg{display:block}.sd-list{display:none}@media(max-width:560px){.sd-svg{display:none}.sd-list{display:grid}}.sd-list li{position:relative;padding:0 0 20px 26px}.sd-list li::before{content:"";position:absolute;left:0;top:7px;width:12px;height:12px;border-radius:99px;background:var(--c)}.sd-list li:not(:last-child)::after{content:"";position:absolute;left:5px;top:22px;bottom:-4px;width:2px;background:rgba(255,255,255,.16)}` }} />
      <ol className="sd-list" style={{ listStyle: "none", margin: 0, padding: 0 }}>
        {stages.map((st) => (
          <li key={st.t} style={{ "--c": st.c } as CSSProperties}>
            <span style={{ display: "block", fontSize: 18, fontWeight: 800 }}>{st.t}</span>
            {st.s && <span style={{ display: "block", fontSize: 15, color: "#aeb4bd", marginTop: 2 }} suppressHydrationWarning>{st.s}</span>}
          </li>
        ))}
      </ol>
      <svg className="sd-svg" viewBox="0 0 1200 420" width="100%" role="img" aria-label="系统解构:爆款解构成经验卡进入大书库, AI 管理员判级修正, 调度去中心化全国真人网络, 新爆款复利回流">
        <defs>
          <radialGradient id="sx-admin"><stop offset="0%" stopColor={LAV} stopOpacity="0.85" /><stop offset="100%" stopColor={LAV} stopOpacity="0" /></radialGradient>
          <filter id="sx-glow" x="-300%" y="-300%" width="700%" height="700%"><feGaussianBlur stdDeviation="2.2" /></filter>
          <marker id="sx-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="9" markerHeight="9" orient="auto"><path d="M1 1 L9 5 L1 9" fill="none" stroke={CORAL} strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></marker>
        </defs>

        {/* 解构:一条爆款拆成四个结构件(实时流转) */}
        <text x="4" y="24" style={head}>解构</text>
        {EK.map((label, i) => { const y = 62 + i * 62; return (
          <g key={`es${i}`}>
            <text x="4" y={y + 25} style={{ ...note, fill: "#cfd3da" }}>{label}{kinds[i] ? <tspan dx="6" style={{ fill: MUTE }}>{kinds[i]} 种</tspan> : null}</text>
            <rect x="138" y={y} width="122" height="38" rx="19" fill="rgba(198,242,78,0.12)" />
            <text x="199" y={y + 25} textAnchor="middle" style={{ ...note, fontWeight: 600, fill: LIME }} suppressHydrationWarning>{chips[i]}</text>
            <path d={`M264 ${y + 19} C 300 ${y + 19}, 300 310, 334 310`} fill="none" stroke={MUTE} strokeWidth="1" opacity="0.4" />
          </g>
        ); })}

        {/* 大书库(偶发入库触发) */}
        <text x="340" y="24" style={head}>大书库 · 经验卡库</text>
        {counts && <text x="340" y="96" style={{ fontSize: 56, fontWeight: 800, letterSpacing: "-0.04em", fill: LIME, fontFamily: sans }}>{comma(counts.cards)}</text>}
        <text x="340" y={counts ? 124 : 62} style={{ ...note, fill: flash ? LIME : MUTE }} suppressHydrationWarning>{flash ? "经验卡入库 ✓" : "策略经验卡"}</text>
        {LIB.map((b, i) => { const x = 340 + i * 9.4; return <rect key={`lb${i}`} x={x} y={326 - b.h * 1.25} width="7.6" height={b.h * 1.25} rx="1.5" fill={b.lime ? LIME : "rgba(255,255,255,0.14)"} opacity={b.lime ? 0.9 : 0.7} />; })}

        {/* 借阅:库 → 管理员 */}
        <path id="sx-borrow" d="M536 212 L600 212" fill="none" stroke={LIME} strokeWidth="1.2" opacity="0.6" />
        <circle r="3" fill={LIME}><animateMotion dur="2.8s" repeatCount="indefinite"><mpath href="#sx-borrow" /></animateMotion></circle>
        <text x="568" y="200" textAnchor="middle" style={{ ...note, fill: LIME }}>借阅</text>

        {/* AI 管理员(大脑,实时触发判级/借阅/修正) */}
        <text x="664" y="24" textAnchor="middle" style={head}>AI 管理员</text>
        <circle cx="664" cy="212" r="62" fill="none" stroke={LAV} strokeWidth="1" opacity="0.16" />
        <circle cx="664" cy="212" r="46" fill="none" stroke={LAV} strokeWidth="1" opacity="0.3" />
        <circle cx="664" cy="212" r="30" fill="url(#sx-admin)" opacity="0.5" />
        <circle cx="664" cy="212" r="30" fill="none" stroke={LAV} strokeWidth="1.3" opacity="0.7" />
        <circle cx="664" cy="212" r="30" fill="none" stroke={LAV} strokeWidth="1"><animate attributeName="r" values="30;64" dur="3.6s" repeatCount="indefinite" /><animate attributeName="opacity" values="0.55;0" dur="3.6s" repeatCount="indefinite" /></circle>
        <rect x="654" y="202" width="20" height="20" rx="3" transform="rotate(45 664 212)" fill="#141416" stroke="#fff" strokeWidth="1.3" />
        <circle cx="664" cy="212" r="3.2" fill="#fff" />
        <text x="664" y="304" textAnchor="middle" style={{ ...note, fontWeight: 600, fill: LAV }} suppressHydrationWarning>{mgr}</text>

        {/* 调度 ⇄ 判级:管理员 ↔ 网络 */}
        <path id="sx-disp" d="M728 204 L836 204" fill="none" stroke={LAV} strokeWidth="1.2" opacity="0.6" />
        <circle r="3" fill={LAV}><animateMotion dur="3s" repeatCount="indefinite"><mpath href="#sx-disp" /></animateMotion></circle>
        <text x="782" y="192" textAnchor="middle" style={{ ...note, fill: LAV }}>调度</text>
        <path id="sx-chk" d="M836 220 L728 220" fill="none" stroke="rgba(255,255,255,0.3)" strokeWidth="1.2" strokeDasharray="3 4" />
        <circle r="3" fill={CORAL}><animateMotion dur="3.4s" repeatCount="indefinite"><mpath href="#sx-chk" /></animateMotion></circle>
        <text x="782" y="244" textAnchor="middle" style={{ ...note, fill: "#aeb4bd" }}>检查效果</text>

        {/* 去中心化 · 全国真人网络(触发 写稿/改稿/发稿 · IP 城市 + 活动扫掠) */}
        <text x="850" y="24" style={head}>去中心化 · 全国真人网络</text>
        <text x="850" y="56" style={{ ...note, fontWeight: 600, fill: LIME }} suppressHydrationWarning>{net} · {city}</text>
        {LAT.filter((n) => n.x < 914).slice(0, 7).map((n, i) => <line key={`df${i}`} x1="838" y1="212" x2={n.x} y2={n.y} stroke={LAV} strokeWidth="0.6" opacity="0.16" />)}
        {LAT.map((n, i) => {
          const lit = (i * 3 + sweep) % 19 < 2;
          const fill = n.kind === 2 ? CORAL : lit || n.kind === 1 ? LIME : "#565b66";
          return <circle key={`ln${i}`} cx={n.x} cy={n.y} r={lit ? n.r + 0.5 : n.r} fill={fill} opacity={n.kind === 0 && !lit ? 0.5 : 1} filter={n.kind || lit ? "url(#sx-glow)" : undefined} style={{ transition: "fill .5s var(--ease-out), r .5s var(--ease-out)" }} />;
        })}
        {LAT.filter((n) => n.kind === 2).map((n, i) => <circle key={`lc${i}`} cx={n.x} cy={n.y} r={n.r * 0.58} fill={CORAL} />)}

        {/* 复利回流: 从网络绕回书库 */}
        <path id="sx-loop" d="M 1158 344 C 1120 420, 560 424, 436 342" fill="none" stroke={CORAL} strokeWidth="1.6" strokeDasharray="4 6" opacity="0.7" markerEnd="url(#sx-arrow)" />
        <circle r="4" fill={CORAL}><animateMotion dur="6s" repeatCount="indefinite"><mpath href="#sx-loop" /></animateMotion></circle>
        <text x="790" y="380" textAnchor="middle" style={{ ...note, fontSize: 17, fontWeight: 700, fill: "#fff" }}>新爆款 · 复利回流</text>
      </svg>
    </>
  );
}
