"use client";

import { useEffect } from "react";

/**
 * Motion kit: pointer-driven 3D tilt with a gold sheen for card-like elements.
 * Mouse/pen only (hover + fine pointer), off with reduced motion. Touch is untouched,
 * and only transform is set, so clicks, focus and layout are unaffected.
 */
export default function Tilt3D({ selector = ".card-shadow, .mv-card, .mv-surface" }: { selector?: string }) {
  useEffect(() => {
    const mq = window.matchMedia?.("(hover: hover) and (pointer: fine)");
    const rm = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    if (!mq?.matches || rm?.matches) return;
    let cur: HTMLElement | null = null;
    let raf = 0;
    const reset = (el: HTMLElement | null) => {
      if (!el) return;
      el.style.removeProperty("--tx");
      el.style.removeProperty("--ty");
      el.classList.remove("tilt-on");
    };
    const onMove = (e: PointerEvent) => {
      if (e.pointerType !== "mouse") return;
      const el = (e.target as Element | null)?.closest?.(selector) as HTMLElement | null;
      if (el !== cur) {
        reset(cur);
        cur = el;
      }
      if (!el || raf) return;
      const x = e.clientX, y = e.clientY;
      raf = requestAnimationFrame(() => {
        raf = 0;
        if (!cur) return;
        const r = cur.getBoundingClientRect();
        if (r.width > 700 || r.height > 520) return; // big panels stay flat
        const px = (x - r.left) / r.width - 0.5;
        const py = (y - r.top) / r.height - 0.5;
        cur.classList.add("tilt-on");
        cur.style.setProperty("--tx", `${(py * -6).toFixed(2)}deg`);
        cur.style.setProperty("--ty", `${(px * 6).toFixed(2)}deg`);
        cur.style.setProperty("--sx", `${((px + 0.5) * 100).toFixed(0)}%`);
        cur.style.setProperty("--sy", `${((py + 0.5) * 100).toFixed(0)}%`);
      });
    };
    const onLeave = () => { reset(cur); cur = null; };
    document.addEventListener("pointermove", onMove, { passive: true });
    document.addEventListener("pointerleave", onLeave);
    return () => {
      document.removeEventListener("pointermove", onMove);
      document.removeEventListener("pointerleave", onLeave);
      reset(cur);
      if (raf) cancelAnimationFrame(raf);
    };
  }, [selector]);
  return null;
}
