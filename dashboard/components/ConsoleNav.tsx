"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type Section = { id: string; label: string };

const BUSY_DELAY_MS = 300;
const BUSY_RESTORE_MS = 4000;

/**
 * /console 顶栏分区导航（态势 · 挖掘 · 战线）：
 * - 滚动时按视口 120px 基准线判定当前章节，共享胶囊底衬用 transform 平滑滑移；
 *   底衬的宽高直接设成目标按钮的像素尺寸(瞬变)，只给 transform 过渡 —— 不对带边框的盒子做 scaleX(那样边框和圆角会被放大几十倍)；
 * - 顶栏右侧带 data-console-navlink 的跨页链接点击后满 300ms 仍未离开，才加柔和呼吸忙碌态并锁宽，4s 兜底复原。
 * 只在 /console 使用，不挂 /console/workbench，也不新建 app/console/loading.tsx。
 */
export default function ConsoleNav({ sections }: { sections: Section[] }) {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const itemRefs = useRef<Array<HTMLAnchorElement | null>>([]);
  const rafRef = useRef<number | null>(null);
  const [active, setActive] = useState(0);
  const [box, setBox] = useState({ x: 0, y: 0, w: 0, h: 0 });

  const measure = useCallback(() => {
    const idx = Math.max(0, Math.min(active, Math.max(0, sections.length - 1)));
    const el = itemRefs.current[idx];
    if (!el) return;
    const next = { x: el.offsetLeft, y: el.offsetTop, w: el.offsetWidth, h: el.offsetHeight };
    setBox((prev) => (prev.x === next.x && prev.y === next.y && prev.w === next.w && prev.h === next.h ? prev : next));
  }, [active, sections.length]);

  useEffect(() => {
    measure();
  }, [measure]);

  useEffect(() => {
    const onResize = () => measure();
    window.addEventListener("resize", onResize);
    const timer = window.setTimeout(measure, 80);
    return () => {
      window.removeEventListener("resize", onResize);
      window.clearTimeout(timer);
    };
  }, [measure]);

  useEffect(() => {
    const pick = () => {
      const line = 120;
      let next = 0;
      for (let i = 0; i < sections.length; i += 1) {
        const el = document.getElementById(sections[i].id);
        if (!el) continue;
        if (el.getBoundingClientRect().top <= line) next = i;
      }
      if (
        window.innerHeight + window.scrollY >=
        document.documentElement.scrollHeight - 2
      ) {
        next = sections.length - 1;
      }
      setActive((prev) => (prev === next ? prev : next));
    };
    const onScroll = () => {
      if (rafRef.current != null) return;
      rafRef.current = window.requestAnimationFrame(() => {
        rafRef.current = null;
        pick();
      });
    };
    pick();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (rafRef.current != null) {
        window.cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
    };
  }, [sections]);

  useEffect(() => {
    const links = Array.from(
      document.querySelectorAll<HTMLAnchorElement>("a[data-console-navlink]"),
    );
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
      el.classList.remove("cn-busy");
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
        el.classList.add("cn-busy");
        const restore = window.setTimeout(() => clear(el), BUSY_RESTORE_MS);
        restores.set(el, restore);
      }, BUSY_DELAY_MS);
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

  return (
    <div ref={wrapRef} className="cn-seg" role="navigation" aria-label="座舱分区">
      <span
        className="cn-pill"
        aria-hidden="true"
        style={{
          opacity: box.w > 0 ? 1 : 0,
          width: box.w,
          height: box.h,
          transform: `translate3d(${box.x}px, ${box.y}px, 0)`,
        }}
      />
      {sections.map((s, i) => (
        <a
          key={s.id}
          ref={(el) => {
            itemRefs.current[i] = el;
          }}
          href={`#${s.id}`}
          className={`cn-sec${i === active ? " on" : ""}`}
          aria-current={i === active ? "location" : undefined}
          onClick={() => setActive(i)}
        >
          {s.label}
        </a>
      ))}
    </div>
  );
}
