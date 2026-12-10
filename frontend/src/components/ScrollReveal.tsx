"use client";

import { useEffect } from "react";

/**
 * Motion kit: progressive scroll reveal. After mount, sections that start below the fold
 * get a short rise + fade the first time they enter view. Content is fully visible with no
 * JS, and with reduced motion nothing is hidden or animated.
 */
export default function ScrollReveal({ selector = ".hp-section" }: { selector?: string }) {
  useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) return;
    const vh = window.innerHeight;
    const nodes = Array.from(document.querySelectorAll<HTMLElement>(selector)).filter(
      (n) => !n.classList.contains("cs") && n.getBoundingClientRect().top > vh * 0.9,
    );
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) {
            (e.target as HTMLElement).classList.add("rv-in");
            io.unobserve(e.target);
          }
        }
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.06 },
    );
    nodes.forEach((n) => {
      n.classList.add("rv-pre");
      io.observe(n);
    });
    return () => {
      io.disconnect();
      nodes.forEach((n) => n.classList.remove("rv-pre", "rv-in"));
    };
  }, [selector]);
  return null;
}
