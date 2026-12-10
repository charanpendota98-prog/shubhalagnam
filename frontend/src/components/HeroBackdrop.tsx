"use client";

import { useEffect, useRef, useState } from "react";

/**
 * Full-bleed cinematic backdrop for the home hero: a short local loop (public/scenes),
 * slow scroll parallax and a dark wine veil so text stays readable. Decorative only.
 * Poster-only on Save-Data, slow networks or reduced motion; pauses off-screen.
 */
export default function HeroBackdrop({ base = "hindu-4" }: { base?: string }) {
  const root = useRef<HTMLDivElement | null>(null);
  const video = useRef<HTMLVideoElement | null>(null);
  // Poster-only until the effect confirms motion is allowed, so reduced-motion / Save-Data / slow-network
  // visitors never mount the <video> or request the clip. Server and first client render are identical (poster).
  const [still, setStill] = useState(true);

  useEffect(() => {
    const nav = navigator as Navigator & { connection?: { saveData?: boolean; effectiveType?: string } };
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (reduce || nav.connection?.saveData || ["slow-2g", "2g", "3g"].includes(nav.connection?.effectiveType || "")) return;
    setStill(false);
  }, []);

  useEffect(() => {
    if (still) return;
    const el = root.current;
    const v = video.current;
    if (!el) return;
    // Motion is allowed: let sibling layers (e.g. home scene cards) opt into float/tilt via this class.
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
    // Desktop pointer parallax: layers shift slightly against the pointer for depth. Only while visible.
    let visible = true;
    let praf = 0;
    const fine = window.matchMedia?.("(pointer: fine)").matches;
    const onMove = (ev: PointerEvent) => {
      if (!visible || praf) return;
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
    let io: IntersectionObserver | undefined;
    if ("IntersectionObserver" in window) {
      io = new IntersectionObserver(([e]) => {
        visible = !!e?.isIntersecting;
        el.classList.toggle("hero-bd--paused", !visible);
        if (!v) return;
        if (e?.isIntersecting && !document.hidden) void v.play().catch(() => undefined);
        else v.pause();
      }, { threshold: 0.05 });
      io.observe(el);
    }
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("pointermove", onMove);
      host?.classList.remove("hero-motion-on");
      if (praf) cancelAnimationFrame(praf);
      io?.disconnect();
      if (raf) cancelAnimationFrame(raf);
    };
  }, [still]);

  return (
    <div className="hero-bd" ref={root} aria-hidden="true">
      {still ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img className="hero-bd__media" src={`/scenes/${base}.webp`} alt="" />
      ) : (
        <video ref={video} className="hero-bd__media" muted loop playsInline autoPlay disableRemotePlayback preload="metadata" poster={`/scenes/${base}.webp`}>
          <source src={`/scenes/${base}.webm`} type="video/webm" />
        </video>
      )}
      {still ? null : (
        <>
          <div className="hero-bd__bokeh hero-bd__bokeh--far" />
          <div className="hero-bd__bokeh hero-bd__bokeh--near" />
        </>
      )}
      <div className="hero-bd__veil" />
      <div className="hero-bd__glow" />
    </div>
  );
}
