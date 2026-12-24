"use client";

import { useRef, useState } from "react";
import type { CSSProperties, KeyboardEvent } from "react";
import { comma } from "@/config/showcase";

/**
 * 座舱的「策略 × 受众」矩阵, 只在 /console 用。圆的面积 = 这一格写了多少篇, 虚线圈 = 一篇都没有。
 * 点一格 (或用方向键走过去), 旁边的青色面板换成它: 篇数, 加上这种说法、这群人各自的整体命中率 (就是下面「命中率」两张榜里的数, 不另算)。
 * 一开始停在篇数最多的那格。选中记的是名字不是第几行第几列: 「重读」之后行列按篇数重排、也可能变少, 选的还是同一对; 没了就回到篇数最多的那格。
 * 整张表只占一个 Tab 位, 进去以后用方向键。
 */
type Rates = Record<string, number>;

export default function ConsoleMatrix({ levers, audiences, counts, leverRate, audienceRate }: {
  levers: string[]; audiences: string[]; counts: number[][]; leverRate: Rates; audienceRate: Rates;
}) {
  const max = Math.max(1, ...counts.flat());
  const top = counts.flatMap((row, i) => row.map((n, j) => ({ n, i, j }))).reduce((m, x) => (x.n > m.n ? x : m));
  const [at, setAt] = useState<[string, string] | null>(null);
  const cells = useRef<Array<HTMLButtonElement | null>>([]);
  const pr = at ? levers.indexOf(at[0]) : -1, pc = at ? audiences.indexOf(at[1]) : -1;
  const [r, c] = pr >= 0 && pc >= 0 ? [pr, pc] : [top.i, top.j];
  const n = counts[r][c], w = audiences.length;

  const go = (i: number, j: number) => {
    const y = Math.min(levers.length - 1, Math.max(0, i)), x = Math.min(w - 1, Math.max(0, j));
    setAt([levers[y], audiences[x]]);
    cells.current[y * w + x]?.focus();
  };
  const onKey = (ev: KeyboardEvent) => {
    const to = { ArrowUp: [r - 1, c], ArrowDown: [r + 1, c], ArrowLeft: [r, c - 1], ArrowRight: [r, c + 1], Home: [r, 0], End: [r, w - 1] }[ev.key];
    if (!to) return;
    ev.preventDefault();
    go(to[0], to[1]);
  };

  return (
    <div className="mx">
      <div className="mx-pick" aria-live="polite">
        <p className="mx-who">{levers[r]} × {audiences[c]}</p>
        <p className="mx-n" key={`${r}-${c}`}>{n > 0 ? <><b>{comma(n)}</b>篇</> : <span>一篇都没有</span>}</p>
        <dl>
          {[[levers[r], leverRate[levers[r]]], [audiences[c], audienceRate[audiences[c]]]].map(([name, rate], k) => (
            <div key={k}><dt>{name} · 命中率</dt><dd>{rate === undefined ? "—" : `${rate}%`}</dd></div>
          ))}
        </dl>
      </div>
      <div className="mx-scroll">
        <div className="mx-grid" role="grid" aria-label="策略 × 受众的篇数, 用方向键换格" onKeyDown={onKey} style={{ "--cols": w } as CSSProperties}>
          <div role="row">
            <span role="columnheader" className="mx-r" aria-label="策略" />
            {audiences.map((a, j) => <span key={a} role="columnheader" className={`mx-c${j === c ? " on" : ""}`} title={a}>{a}</span>)}
          </div>
          {levers.map((lev, i) => (
            <div key={lev} role="row">
              <span role="rowheader" className={`mx-r${i === r ? " on" : ""}`} title={lev}>{lev}</span>
              {audiences.map((a, j) => {
                const v = counts[i][j], d = Math.round(Math.sqrt(v / max) * 60), on = i === r && j === c;
                return (
                  <button key={a} type="button" role="gridcell" ref={(el) => { cells.current[i * w + j] = el; }} className="mx-cell" aria-selected={on} tabIndex={on ? 0 : -1}
                    aria-label={`${lev} × ${a}: ${v > 0 ? `${v} 篇` : "一篇都没有"}`} onClick={() => setAt([lev, a])}>
                    {v === 0 ? <i className="none" /> : d >= 30 ? <i style={{ width: d, height: d }}>{v}</i> : <><i style={{ width: Math.max(6, d), height: Math.max(6, d) }} />{v}</>}
                  </button>
                );
              })}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
