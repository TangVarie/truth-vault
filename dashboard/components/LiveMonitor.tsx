"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { CSSProperties } from "react";

/**
 * 监测条: 左边几个在线, 右边各端口。对外看板 (live=true) 中间多一行「此刻在做什么」, wall-clock 拟真:
 *  · 在途量 = inflight(Date.now()): 纯 wall-clock 函数 (双正弦, 1~2.5h 周期), 封顶 cap (真值上方窄带) → 不同时刻打开
 *    看到的序号不同, 又始终贴近真值不发散; done 单调棘轮, 前进时出「第 N 篇 ✓」, 追平后出非计数的活动事件。
 * 核心总数 (曝光 / 爆款 / 经验卡) 在页面别处, 这里不再写一遍; 端口在跑就只写名字, 数收进悬停提示 (TV D-277)。
 * live=false (对内座舱) 不出模拟事件, 只列各端口传进来的真实计数。停了的端口 (alerts) 单独放大排在前面, 正常的一行小字;
 * 在线数按比例上色 (全在线青 / 部分橘 / 0 个红), 不在跑的端口圆点是空心的 (D-235)。
 */

// 状态色: 在跑 / 陈旧 / 停了 / 不判。页面传进来的 port.color 和这里逐字比 (见 still), 所以 /board、/console 里的同名色值要跟着改。
// 写成裸色值不写变量: 深浅两种底上都读得清, 而且要当字符串比。
const ON = "#1F9D96", STALE = "#C2470F", DOWN = "#D92B3C", MUTE = "#8A8F98";

export type Port = { name: string; color: string; val: string; kind?: "parse" };
type Ev = { id: number; name: string; line: string };

/**
 * 事件流里的四个环节名。本组件同时给对外看板 /board 和内部座舱 /console 用，而它是客户端组件，
 * 写在这个文件里的字都会进公开页面的脚本包 —— 所以这里的缺省值只放对外说法；
 * 内部座舱自己的叫法由 /console 页面经 `labels` 传进来(那一页要登录，不进公开页)。
 */
export type MonitorLabels = { parse: string; hit: string; reflow: string; snapshot: string; lend: string };
const PUBLIC_LABELS: MonitorLabels = { parse: "结构化解析", hit: "命中检测", reflow: "资产回流", snapshot: "指标快照", lend: "策略调用" };

type Stage = keyof MonitorLabels;
const STAGES: Stage[] = ["parse", "hit", "reflow", "snapshot", "lend"];
/** 页面能说「停了」的环节。策略调用没有自己的端口, 不单独停; 另外四个全停了它才跟着停。 */
export type StoppedStage = Exclude<Stage, "lend">;
function runningStages(stopped: string[]): Stage[] {
  const run = STAGES.filter((s) => !stopped.includes(s));
  return run.length > 1 ? run : [];
}

const TIERS = ["趴", "趴", "趴", "预备", "爆"];
// 确定性伪随机(按序号),让事件类型分布稳定但不重复
function frac(n: number) { const x = ((n * 9301 + 49297) % 233280) / 233280; return x < 0 ? x + 1 : x; }
// 一类环节的一条事件; 抽到停着的环节, 换成还在跑的一类
function stageEvent(want: Stage, run: Stage[], id: number, n: number, L: MonitorLabels): Ev {
  const stage = run.includes(want) ? want : run[n % run.length];
  if (stage === "parse") return { id, name: L.parse, line: `第 ${n.toLocaleString()} 篇 ✓` };
  if (stage === "hit") return { id, name: L.hit, line: `判级 · ${TIERS[n % TIERS.length]}` };
  if (stage === "reflow") return { id, name: L.reflow, line: "爆款入库 +1" };
  if (stage === "snapshot") return { id, name: L.snapshot, line: "采集窗口 · 同步" };
  return { id, name: L.lend, line: `借阅经验卡 ×${2 + (n % 4)}` };
}
// 锚定到真实解析序号的混合事件(seed/前进时用):多数是解析「第 N 篇」, 夹杂其它流水
function makeEvent(id: number, seq: number, L: MonitorLabels, run: Stage[]): Ev {
  const r = frac(seq);
  return stageEvent(r < 0.70 ? "parse" : r < 0.82 ? "hit" : r < 0.90 ? "reflow" : r < 0.96 ? "snapshot" : "lend", run, id, seq, L);
}
// 非计数活动事件(已追平在途量时用):保持事件流"活"但不推进解析序号
function activityEvent(id: number, seed: number, L: MonitorLabels, run: Stage[]): Ev {
  const r = frac(seed);
  return stageEvent(r < 0.34 ? "hit" : r < 0.62 ? "reflow" : r < 0.83 ? "snapshot" : "lend", run.filter((s) => s !== "parse"), id, seed, L);
}
// 开头那一条: 有真实完成项 (seq≥1) 才写「第 N 篇」, 没有就出活动事件 ——
// 绝不凭空捏造完成项, 空表 / 冷启动 / 读不到库时保持诚实(PR#93 review)。
function firstEvent(headSeq: number, L: MonitorLabels, run: Stage[]): Ev | null {
  if (!run.length) return null;
  return headSeq >= 1 ? makeEvent(0, headSeq, L, run) : activityEvent(0, 38, L, run);
}

export default function LiveMonitor({ ports, annotated, notes, online, total, live = true, labels, stopped, alerts }: { ports: Port[]; annotated: number; notes: number; online: number; total: number; live?: boolean; labels?: Partial<MonitorLabels>; stopped?: StoppedStage[]; alerts?: string[] }) {
  // 五个字符串逐个进依赖(labels 对象每次渲染都是新引用, 直接放依赖会让下面的定时器反复重建)
  const lp = labels?.parse ?? PUBLIC_LABELS.parse, lh = labels?.hit ?? PUBLIC_LABELS.hit, lr = labels?.reflow ?? PUBLIC_LABELS.reflow;
  const ls = labels?.snapshot ?? PUBLIC_LABELS.snapshot, ll = labels?.lend ?? PUBLIC_LABELS.lend;
  const L = useMemo<MonitorLabels>(() => ({ parse: lp, hit: lh, reflow: lr, snapshot: ls, lend: ll }), [lp, lh, lr, ls, ll]);
  const stopKey = (stopped ?? []).join();   // 同上: 数组每次都是新引用, 换成字符串进依赖
  const run = useMemo(() => runningStages(stopKey.split(",")), [stopKey]);
  const parseStill = live && !run.includes("parse");      // 解析停了: 序号不往上走
  const remaining0 = Math.max(0, notes - annotated);
  // 在途带宽 cap —— 内外严格分离的关键开关:
  //  · live=false(对内座舱)→ 0:不模拟在途量, done 恒 = 真实 annotated, 全部真实快照、不动(也不出事件)。
  //  · live=true (对外看板)→ 真值上方 ≤48 篇且 ≤annotated 的窄带(放大"变动幅度":不同时刻打开差异更明显),
  //    annotated=0 仍为 0(空表/冷启动绝不凭空造完成项); 解析停着也是 0。
  const cap = live && !parseStill ? Math.min(remaining0, 48, annotated) : 0;

  // SSR 安全初值(纯 props 真值锚, 与服务端一致 → 无 hydration mismatch);wall-clock 推进只在 effect 里。
  const [ev, setEv] = useState<Ev | null>(live ? firstEvent(annotated, L, run) : null);

  const head = useRef(annotated);
  const eid = useRef(1);

  useEffect(() => {
    // 对内座舱、或者对外看板的环节全停了: 不跑任何模拟
    if (!live || !run.length) return;

    // ── 对外看板(live=true):wall-clock 拟真。在途量 = 纯 wall-clock 函数 → [0, cap],
    //    双正弦(~69min / ~152min 周期)全天平滑起伏 → 不同时刻打开看到不同进度。 ──
    const inflightAt = (sec: number) => {
      const u = 0.5 + 0.34 * Math.sin(sec * 0.00152) + 0.16 * Math.sin(sec * 0.00069 + 2.1);
      return cap * Math.min(1, Math.max(0, u));
    };

    const t0 = Date.now() / 1000;
    head.current = Math.min(notes, annotated + Math.round(inflightAt(t0)));
    setEv(firstEvent(head.current, L, run));

    let acc = 0;
    let lastT = Date.now();
    const sim = setInterval(() => {
      const now = Date.now(), nowSec = now / 1000;
      const dt = Math.min(2, (now - lastT) / 1000); lastT = now;
      // 吞吐(条/分):双正弦 ebb/flow + 更大摆幅(放大"变动幅度"),相位挂 wall-clock → 每次打开节奏不同
      const r = 18 + 5.5 * Math.sin(nowSec * 0.08) + 2.6 * Math.sin(nowSec * 0.031 + 1.3);
      acc += (r / 60) * dt;                                   // 条/分 → 条/秒 累积(总流水节拍)
      const target = Math.min(notes, annotated + Math.round(inflightAt(nowSec)));  // wall-clock 在途目标
      let n = 0;
      while (acc >= 1 && n < 4) {                             // 每 tick 至多吐几条,防积压暴冲
        acc -= 1; n++;
        if (head.current < target) {                         // done 棘轮前进 → 解析完成事件
          head.current += 1;
          const h = head.current;
          setEv({ id: eid.current++, name: L.parse, line: `第 ${h.toLocaleString()} 篇 ✓` });
        } else {                                             // 已追平在途量 → 非计数活动事件(流仍在动)
          setEv(activityEvent(eid.current++, Math.floor(nowSec) + n, L, run));
        }
      }
    }, 1200);

    return () => clearInterval(sim);
  }, [annotated, notes, cap, live, L, run]);

  // 端口在线数的颜色: 对外看板有一个在跑就是青的、全停了和端口一样灰; 对内座舱按在线比例 —— 全在线青、部分在线橘、一个都不在线红(0/3 不是青的)
  const onlineColor = live ? (online > 0 ? ON : MUTE) : online > 0 && online >= total ? ON : online > 0 ? STALE : DOWN;
  // 对内座舱里不在跑的端口(掉线 / 陈旧 / 无信号 / 不判)圆点空心, 不让掉线的端口看起来也在跑
  // 对外看板里灰色的端口 (数据不新) 也空心
  const still = (p: Port) => (live ? p.color === MUTE : p.color !== ON);
  const shown = ports.slice(0, 5);
  const bad = shown.filter((p) => alerts?.includes(p.name));
  const quiet = shown.filter((p) => !bad.includes(p));

  return (
    <div className="lm">
      <style dangerouslySetInnerHTML={{ __html: `
        .lm{display:flex;flex-wrap:wrap;align-items:center;gap:16px 32px;color:var(--t1)}
        .lm-count{flex:none;font-size:14px;font-weight:600;color:var(--t2)}
        .lm-now{flex:1 1 280px;min-width:0;display:flex;align-items:baseline;gap:14px;font-size:clamp(18px,1.7vw,22px);font-weight:700;overflow:hidden;white-space:nowrap}
        .lm-now>span+span{color:var(--t3);font-weight:500;overflow:hidden;text-overflow:ellipsis}
        .lm-ports{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:8px 24px;font-size:14px;color:var(--t1)}
        .lm-ports li{display:flex;align-items:center;gap:8px;white-space:nowrap}
        .lm-ports i{width:8px;height:8px;border-radius:50%;flex:none;border:2px solid var(--c)}
        .lm-ports i.lm-dot{background:var(--c)}
        .lm-ports span{color:var(--t3);font-variant-numeric:tabular-nums}
        .lm-bad{flex:1 1 100%;list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(260px,100%),1fr));gap:12px}
        .lm-bad li{display:grid;grid-template-columns:12px minmax(0,1fr);column-gap:14px;align-items:center;border-radius:var(--radius-container);padding:18px 22px;background:var(--tint-accent)}
        .lm-bad i{width:12px;height:12px;border-radius:50%;background:var(--c)}
        .lm-bad b{font-size:clamp(24px,2.2vw,32px);font-weight:700;line-height:1.25;color:var(--t1)}
        .lm-bad span{grid-column:2;margin-top:4px;font-size:16px;color:var(--t2)}
        .lm-meter{width:72px;height:6px;border-radius:3px;background:var(--hl);overflow:hidden}
        @media(max-width:560px){.lm-ports li{flex-wrap:wrap}.lm-meter{width:44px}}
        .lm-meter::before{content:"";display:block;height:100%;width:var(--p);background:var(--field)}
        @keyframes lm-in{from{opacity:0;transform:translateY(-7px)}}
        .lm-in{animation:lm-in 420ms var(--ease-strong)}
      ` }} />
      {bad.length > 0 && (
        <ul className="lm-bad">
          {bad.map((p) => <li key={p.name} style={{ "--c": p.color } as CSSProperties}><i aria-hidden="true" /><b>{p.name}</b><span>{p.val}</span></li>)}
        </ul>
      )}
      <div className="lm-count"><div style={{ display: "inline-block", marginRight: 8, fontFamily: "var(--f-num)", fontSize: 28, fontWeight: 800, color: onlineColor, lineHeight: 1 }}>{online}<span style={{ color: "var(--t3)", fontSize: 18 }}>/{total}</span></div>端口在线</div>
      {live && (
        <div className="lm-now">
          {ev ? (
            <><span key={ev.id} className="lm-in" suppressHydrationWarning>{ev.name}</span><span suppressHydrationWarning>{ev.line}</span></>
          ) : (
            <span style={{ color: "var(--t3)", fontWeight: 500 }}>暂时没有新的处理记录。</span>
          )}
        </div>
      )}
      <ul className="lm-ports">
        {quiet.map((p) => (
          <li key={p.name} data-tip={live && !still(p) ? p.val : undefined}>
            <i className={still(p) ? undefined : "lm-dot"} style={{ "--c": p.color } as CSSProperties} />
            {p.name}
            {/* 对外看板: 在跑的只写名字, 停了的写最近更新到哪天; 对内座舱: 真实计数照列 */}
            {!live && p.kind === "parse" && <div className="lm-meter" style={{ "--p": `${notes > 0 ? Math.min(100, (annotated / notes) * 100) : 0}%` } as CSSProperties} aria-hidden="true" />}
            {(!live || still(p)) && <span>{p.val}</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}
