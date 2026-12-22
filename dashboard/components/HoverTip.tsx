"use client";

import { useEffect } from "react";

/**
 * 共享单实例悬停提示（D-226 第一批）：渐进增强页面上已有的 [title] / [data-tip]。
 * 不改服务端 HTML；只在指针停驻时接管，纯文本截断项仅当真的溢出才显示。
 * /console 与 /board 挂载，工作台（零客户端脚本）不引用。
 */

const OPEN_DELAY = 500;
const CLOSE_DELAY = 60;
const GROUP_WINDOW = 400;
const SPEED_LIMIT = 0.1;
const SPEED_WINDOW = 90;
const SAFE_EDGE = 16;
const HYSTERESIS = 24;
const GAP = 8;

type Sample = { x: number; y: number; t: number };

function isElement(value: unknown): value is Element {
  return typeof Element !== "undefined" && value instanceof Element;
}

function normalize(value: string | null | undefined): string {
  return (value ?? "").replace(/\s+/g, " ").trim();
}

export default function HoverTip() {
  useEffect(() => {
    if (typeof document === "undefined") return;
    const tip = document.createElement("div");
    tip.id = "bv-hover-tip";
    tip.setAttribute("role", "tooltip");
    tip.setAttribute("aria-hidden", "true");
    tip.style.cssText = [
      "position:fixed",
      "left:0",
      "top:0",
      "z-index:90",
      "pointer-events:none",
      "display:none",
      "max-width:min(320px,calc(100vw - 32px))",
      "padding:6px 10px",
      "border:1px solid rgba(255,255,255,0.18)",
      "border-radius:8px",
      "background:#1c1c22",
      "color:#f3f4f6",
      "font-family:var(--font-geist-sans),ui-sans-serif,system-ui,sans-serif",
      "font-size:12px",
      "line-height:1.5",
      "white-space:normal",
      "overflow-wrap:anywhere",
      "opacity:0",
      "transform:translateY(4px)",
      "will-change:transform,opacity",
    ].join(";");
    document.body.appendChild(tip);

    const savedTitle = new WeakMap<Element, string>();
    const samples: Sample[] = [];
    let active: Element | null = null;
    let pending: Element | null = null;
    let openTimer = 0;
    let closeTimer = 0;
    let hideTimer = 0;
    let lastHideAt = -Infinity;
    let visible = false;
    let side: "top" | "bottom" = "top";

    function textOf(el: Element): string {
      const explicit = normalize(el.getAttribute("data-tip"));
      if (explicit) return explicit;
      return normalize(el.getAttribute("data-bw-title") ?? el.getAttribute("title"));
    }

    function isTruncatedOnly(el: Element, text: string): boolean {
      if (el.hasAttribute("data-tip")) return false;
      const content = normalize(el.textContent);
      return Boolean(content) && content === normalize(text);
    }

    function canShow(el: Element, text: string): boolean {
      if (!text) return false;
      if (!isTruncatedOnly(el, text)) return true;
      return el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1;
    }

    function triggerOf(target: EventTarget | null): Element | null {
      if (!isElement(target)) return null;
      const found = target.closest("[data-tip], [title]");
      if (!found) return null;
      const tag = found.tagName.toLowerCase();
      if (tag === "title" || tag === "script" || tag === "style") return null;
      return found;
    }

    function rememberTitle(el: Element): void {
      if (savedTitle.has(el)) return;
      const original = el.getAttribute("title");
      if (original !== null) {
        savedTitle.set(el, original);
        el.setAttribute("data-bw-title", original);
        el.removeAttribute("title");
      }
    }

    function restoreTitle(el: Element): void {
      const original = savedTitle.get(el);
      if (original === undefined) return;
      savedTitle.delete(el);
      if (!el.isConnected) return;
      if (!el.hasAttribute("title")) el.setAttribute("title", original);
      el.removeAttribute("data-bw-title");
    }

    function pointerSpeed(): number {
      const now = performance.now();
      const cutoff = now - SPEED_WINDOW;
      while (samples.length && samples[0].t < cutoff) samples.shift();
      if (samples.length < 2) return 0;
      const first = samples[0];
      const last = samples[samples.length - 1];
      const dt = last.t - first.t;
      if (dt <= 0) return 0;
      return Math.hypot(last.x - first.x, last.y - first.y) / dt;
    }

    function clearOpen(): void {
      if (openTimer) {
        clearTimeout(openTimer);
        openTimer = 0;
      }
    }

    function clearClose(): void {
      if (closeTimer) {
        clearTimeout(closeTimer);
        closeTimer = 0;
      }
    }

    function clearHide(): void {
      if (hideTimer) {
        clearTimeout(hideTimer);
        hideTimer = 0;
      }
    }

    function position(el: Element, initial = false): void {
      const rect = el.getBoundingClientRect();
      const width = tip.offsetWidth;
      const height = tip.offsetHeight;
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const aboveTop = rect.top - height - GAP;
      const belowTop = rect.bottom + GAP;
      const fitsAbove = aboveTop >= SAFE_EDGE;
      const fitsBelow = belowTop + height <= vh - SAFE_EDGE;
      let nextSide: "top" | "bottom";
      if (initial) {
        nextSide = fitsAbove ? "top" : fitsBelow ? "bottom" : belowTop > vh - rect.top ? "top" : "bottom";
      } else if (side === "top") {
        nextSide = fitsAbove ? "top" : fitsBelow ? "bottom" : "top";
      } else if (!fitsBelow) {
        nextSide = fitsAbove ? "top" : "bottom";
      } else {
        nextSide = fitsAbove && aboveTop >= SAFE_EDGE + HYSTERESIS ? "top" : "bottom";
      }
      side = nextSide;
      let top = side === "top" ? aboveTop : belowTop;
      top = Math.max(SAFE_EDGE, Math.min(top, vh - SAFE_EDGE - height));
      let left = rect.left + rect.width / 2 - width / 2;
      left = Math.max(SAFE_EDGE, Math.min(left, vw - SAFE_EDGE - width));
      tip.style.transform = `translate3d(${Math.round(left)}px, ${Math.round(top)}px, 0)`;
    }

    function show(el: Element): void {
      const text = textOf(el);
      if (!canShow(el, text)) {
        hideNow();
        return;
      }
      clearClose();
      clearHide();
      if (active && active !== el) restoreTitle(active);
      rememberTitle(el);
      active = el;
      pending = null;
      tip.textContent = text;
      tip.setAttribute("aria-hidden", "false");
      if (!visible) {
        visible = true;
        side = "top";
        tip.style.display = "block";
        tip.style.transition =
          "opacity 140ms cubic-bezier(0,0,0.58,1), transform 140ms cubic-bezier(0,0,0.58,1)";
        position(el, true);
        tip.style.opacity = "0";
        void tip.offsetWidth;
        tip.style.opacity = "1";
      } else {
        position(el);
      }
    }

    function hideNow(): void {
      clearOpen();
      clearHide();
      pending = null;
      if (!visible) {
        if (active) restoreTitle(active);
        active = null;
        return;
      }
      visible = false;
      lastHideAt = performance.now();
      tip.setAttribute("aria-hidden", "true");
      tip.style.transition =
        "opacity 60ms cubic-bezier(0.42,0,1,1), transform 60ms cubic-bezier(0.42,0,1,1)";
      tip.style.opacity = "0";
      const leaving = active;
      active = null;
      if (leaving) restoreTitle(leaving);
      clearHide();
      hideTimer = window.setTimeout(() => {
        hideTimer = 0;
        if (!visible) tip.style.display = "none";
      }, 80);
    }

    function scheduleHide(): void {
      if (!visible && !pending) return;
      clearOpen();
      if (!visible) {
        pending = null;
        return;
      }
      clearClose();
      closeTimer = window.setTimeout(() => {
        closeTimer = 0;
        if (visible) hideNow();
      }, CLOSE_DELAY);
    }

    function scheduleOpen(el: Element, delay: number): void {
      clearOpen();
      clearClose();
      pending = el;
      openTimer = window.setTimeout(() => {
        openTimer = 0;
        if (pending !== el) return;
        if (delay > 0 && pointerSpeed() >= SPEED_LIMIT) {
          scheduleOpen(el, OPEN_DELAY);
          return;
        }
        show(el);
      }, delay);
    }

    function onPointerOver(event: PointerEvent): void {
      const target = triggerOf(event.target);
      if (!target) return;
      if (target === active && (visible || pending === target)) return;
      const text = textOf(target);
      if (!canShow(target, text)) {
        if (pending || visible) {
          clearOpen();
          pending = null;
          if (visible) scheduleHide();
        }
        return;
      }
      const now = performance.now();
      const remembered = now - lastHideAt < GROUP_WINDOW;
      if (visible || remembered) {
        show(target);
        return;
      }
      scheduleOpen(target, OPEN_DELAY);
    }

    function onPointerOut(event: PointerEvent): void {
      const related = event.relatedTarget;
      const current = active ?? pending;
      if (!current) return;
      if (related === current) return;
      if (isElement(related) && current.contains(related)) return;
      scheduleHide();
    }

    function onPointerMove(event: PointerEvent): void {
      const now = performance.now();
      samples.push({ x: event.clientX, y: event.clientY, t: now });
      const cutoff = now - SPEED_WINDOW;
      while (samples.length && samples[0].t < cutoff) samples.shift();
      if (pending && pointerSpeed() >= SPEED_LIMIT) {
        scheduleOpen(pending, OPEN_DELAY);
      }
      if (visible && active) position(active);
    }

    function onFocusIn(event: FocusEvent): void {
      const target = triggerOf(event.target);
      if (!target) return;
      clearClose();
      show(target);
    }

    function onFocusOut(event: FocusEvent): void {
      const related = event.relatedTarget;
      if (active && isElement(related) && active.contains(related)) return;
      const target = triggerOf(event.target);
      if (target && active === target) scheduleHide();
    }

    function onKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape" && (visible || pending)) {
        event.stopPropagation();
        hideNow();
      } else if (event.key === "Enter" || event.key === " ") {
        onPointerDown();   // 键盘按下去和鼠标点一样收起来, 不然下一次 Esc 先被它吃掉
      }
    }

    function onPointerDown(): void {
      if (visible || pending) hideNow();
    }

    function onViewportChange(): void {
      if (visible && active) position(active);
    }

    document.addEventListener("pointerover", onPointerOver, true);
    document.addEventListener("pointerout", onPointerOut, true);
    document.addEventListener("pointermove", onPointerMove, true);
    document.addEventListener("pointerdown", onPointerDown, true);
    document.addEventListener("focusin", onFocusIn, true);
    document.addEventListener("focusout", onFocusOut, true);
    document.addEventListener("keydown", onKeyDown, true);
    window.addEventListener("scroll", onViewportChange, true);
    window.addEventListener("resize", onViewportChange);

    return () => {
      document.removeEventListener("pointerover", onPointerOver, true);
      document.removeEventListener("pointerout", onPointerOut, true);
      document.removeEventListener("pointermove", onPointerMove, true);
      document.removeEventListener("pointerdown", onPointerDown, true);
      document.removeEventListener("focusin", onFocusIn, true);
      document.removeEventListener("focusout", onFocusOut, true);
      document.removeEventListener("keydown", onKeyDown, true);
      window.removeEventListener("scroll", onViewportChange, true);
      window.removeEventListener("resize", onViewportChange);
      clearOpen();
      clearClose();
      clearHide();
      if (active) restoreTitle(active);
      tip.remove();
    };
  }, []);

  return null;
}
