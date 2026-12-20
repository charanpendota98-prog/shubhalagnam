"use client";

import { useEffect, useRef, useState } from "react";
import { DEFAULT_HERO_SCENE, WEDDING_SCENES, type WeddingSceneKey } from "@/lib/wedding-scenes";

/**
 * Full-bleed backdrop for hero strips: one documented first-party wedding scene, a slow camera
 * move over it where the scene has one, scroll parallax and a dark wine veil so text stays
 * readable.
 *
 * The still paints first and stays: it is the poster, it is what a reduced-motion visitor, a
 * Save-Data visitor and a visitor whose clip never arrives all see, and the clip only fades in
 * once it can actually play. Nothing flashes, and nothing is missing when the clip fails.
 *
 * `base` is accepted for compatibility with older call sites and ignored; `scene` is the
 * single source of truth for which photograph a page shows (see lib/wedding-scenes).
 */
export default function HeroBackdrop({
  scene: sceneKey,
  base: _base,
  from,
}: {
  scene?: WeddingSceneKey | "none";
  /** @deprecated Retired scene ids. Accepted, ignored: pages name a `scene` instead. */
  base?: string;
  /**
   * Render no backdrop below this viewport width, so the image is never requested rather than
   * requested and then hidden by CSS. For a wide landscape band that has nothing to say on a phone.
   */
  from?: number;
}) {
  // "none" is a real choice, not a missing one: a screen that should carry no artwork at all
  // (the sign-in door) renders the band's shape and veil with no photograph behind it.
  const scene = sceneKey === "none" ? null : WEDDING_SCENES[sceneKey ?? DEFAULT_HERO_SCENE];
  const poster = scene?.src ?? "";
  const [shown, setShown] = useState(from === undefined);
  useEffect(() => {
    if (from === undefined) return;
    const mq = window.matchMedia(`(min-width: ${from}px)`);
    const on = () => setShown(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, [from]);
  const posterPhone = scene?.srcPhone ?? poster;
  const root = useRef<HTMLDivElement | null>(null);
  // Chosen after mount, so exactly one clip is ever requested and only when motion is allowed.
  const [clip, setClip] = useState<string | null>(null);
  // The clip never competes with the first paint. It is not even in the DOM until the page has
  // loaded and the main thread has gone idle: a hero that downloads 97-175 KB of video while the
  // poster is still arriving pays for motion with the largest paint. The still is the LCP either
  // way, and a visitor who leaves before idle never downloads the clip at all.
  const [armed, setArmed] = useState(false);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    const motion = scene?.motion;
    if (!motion) return;
    const nav = navigator as Navigator & { connection?: { saveData?: boolean; effectiveType?: string } };
    if (nav.connection?.saveData) return;
    // A slow link gets the still: the clip is 97 KB (phones) to 175 KB (desktop), and the poster
    // already shows the same frame. Save-Data and reduced motion take the same path.
    if (nav.connection?.effectiveType && ["slow-2g", "2g", "3g"].includes(nav.connection.effectiveType)) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    const phone = window.matchMedia?.("(max-width: 767px)").matches;
    setClip(phone ? motion.tall : motion.wide);
  }, [scene]);

  useEffect(() => {
    if (!clip || armed) return;
    let idle = 0;
    const arm = () => {
      const ric = (window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number }).requestIdleCallback;
      if (ric) idle = ric(() => setArmed(true), { timeout: 2000 });
      else idle = window.setTimeout(() => setArmed(true), 900);
    };
    if (document.readyState === "complete") arm();
    else window.addEventListener("load", arm, { once: true });
    return () => {
      window.removeEventListener("load", arm);
      const cic = (window as Window & { cancelIdleCallback?: (h: number) => void }).cancelIdleCallback;
      if (idle) { cic ? cic(idle) : clearTimeout(idle); }
    };
  }, [clip, armed]);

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
      {scene && shown ? (
        <picture>
          <source media="(max-width: 767px)" srcSet={posterPhone} />
          <img className="hero-bd__media" src={poster} alt="" />
        </picture>
      ) : null}
      {clip && armed ? (
        <video
          className="hero-bd__clip"
          data-ready={playing ? "1" : "0"}
          src={clip}
          autoPlay
          muted
          loop
          playsInline
          preload="none"
          onPlaying={() => setPlaying(true)}
          onCanPlay={() => setPlaying(true)}
        />
      ) : null}
      <div className="hero-bd__veil" />
      <div className="hero-bd__glow" />
    </div>
  );
}
