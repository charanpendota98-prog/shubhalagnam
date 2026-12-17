"use client";

import { useEffect, useRef } from "react";

/**
 * Full-bleed backdrop for hero strips: one documented first-party still, slow scroll parallax and a
 * dark wine veil so text stays readable. Decorative only, no video.
 *
 * The per-page scene clips that used to load from the scenes directory were generated on a hosted
 * service whose terms do not cover public commercial hosting, so they are retired. `base` is accepted
 * for compatibility with existing call sites and ignored.
 */
export default function HeroBackdrop({ base: _base }: { base?: string }) {
  // One still, two art-directed frames: the upright re-composition on phones, the wide one above.
  // Both are the same photograph, re-composed rather than cropped into the box.
  const poster = "/editorial/mana-neutral-still-wide.webp";
  const posterPhone = "/editorial/mana-neutral-still-tall.webp";
  const root = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = root.current;
    if (!el) return;
    // Sibling layers (e.g. home scene cards) opt into float/tilt via this class.
    const host = el.parentElement;
    host?.classList.add("hero-motion-on");
    let raf = 0;
    const onScroll = () => {
      if (raf) return;
      raf = requestAnimationFrame(() => {
        raf = 0;
        const y = Math.min(window.scrollY, 900);
        el.style.setProperty("--hy", `${(y * 0.22).toFixed(1)}px`);
        el.style.setProperty("--hs", (1 + y / 6000).toFixed(4));
      });
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    // Desktop pointer parallax: layers shift slightly against the pointer for depth.
    let praf = 0;
    const fine = window.matchMedia?.("(pointer: fine)").matches;
    const onMove = (ev: PointerEvent) => {
      if (praf) return;
      praf = requestAnimationFrame(() => {
        praf = 0;
        const nx = ev.clientX / window.innerWidth - 0.5;
        const ny = ev.clientY / window.innerHeight - 0.5;
        el.style.setProperty("--mx", `${(nx * -26).toFixed(1)}px`);
        el.style.setProperty("--my", `${(ny * -8).toFixed(1)}px`);
        el.style.setProperty("--bx", `${(nx * 40).toFixed(1)}px`);
        host?.style.setProperty("--tx", nx.toFixed(3));
        host?.style.setProperty("--ty", ny.toFixed(3));
        el.style.setProperty("--by", `${(ny * 22).toFixed(1)}px`);
      });
    };
    if (fine) window.addEventListener("pointermove", onMove, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("pointermove", onMove);
      host?.classList.remove("hero-motion-on");
      if (praf) cancelAnimationFrame(praf);
      if (raf) cancelAnimationFrame(raf);
    };
  }, []);

  return (
    <div className="hero-bd" ref={root} aria-hidden="true">
      <picture>
        <source media="(max-width: 767px)" srcSet={posterPhone} />
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img className="hero-bd__media" src={poster} alt="" />
      </picture>
      <div className="hero-bd__veil" />
      <div className="hero-bd__glow" />
    </div>
  );
}
