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
}: {
  scene?: WeddingSceneKey;
  /** @deprecated Retired scene ids. Accepted, ignored: pages name a `scene` instead. */
  base?: string;
}) {
  const scene = WEDDING_SCENES[sceneKey ?? DEFAULT_HERO_SCENE];
  const poster = scene.src;
  const posterPhone = scene.srcPhone ?? scene.src;
  const root = useRef<HTMLDivElement | null>(null);
  // Chosen after mount, so exactly one clip is ever requested and only when motion is allowed.
  const [clip, setClip] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    const motion = scene.motion;
    if (!motion) return;
    const nav = navigator as Navigator & { connection?: { saveData?: boolean; effectiveType?: string } };
    if (nav.connection?.saveData) return;
    // A slow link gets the still: the clip is 97 KB (phones) to 175 KB (desktop), and the poster
    // already shows the same frame. Save-Data and reduced motion take the same path.
    //
    // 3g is NOT slow enough to lose the clip, and it used to bail here. The effect was that a
    // visitor whose browser rates its connection 3g - which is a large share of the audience this
    // site is for - saw a photograph and had no sign a clip existed. The gate was written when
    // the clip was the heaviest thing on the page; it is now 175 KB desktop / 97 KB phone behind
    // a poster that has already painted and is eager, so the condition no longer describes this
    // file. The measured "5 seconds to play" figure was taken on a Slow 3G throttle, which is a
    // worse condition than Chrome's 3g bucket.
    if (nav.connection?.effectiveType && ["slow-2g", "2g"].includes(nav.connection.effectiveType)) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    const phone = window.matchMedia?.("(max-width: 767px)").matches;
    const chosen = phone ? motion.tall : motion.wide;
    // Ask for the clip only once the page has finished loading. The poster is the LCP element and
    // it is still arriving on a slow connection; the clip is 97-175 KB and, requested earlier, it
    // competed with that poster for the same bandwidth. Measured on a 400 kbps / 400 ms throttle:
    // requesting at mount put LCP 452 ms later than requesting after load, on the same page and
    // the same poster. Nothing is lost by waiting - the poster is what the visitor sees either way.
    // Ask for the clip when the browser is idle after load, not at load. The clip is 97-175 KB
    // and it is the second-largest thing on the page after the poster; at load it still competes
    // with the poster's tail for the same bandwidth, and once the poster was made smaller it
    // stopped being merely late - it BECAME the largest contentful paint element. Measured on
    // 390x844 DPR2, 1.6 Mbps/150ms, 4x CPU: with the smaller poster and the clip still requested
    // at load, one run's LCP moved to VIDEO.hero-bd__clip at 9,904ms, against 4,480ms for the
    // poster it replaced. Idle keeps the motion - it still arrives, a moment after the page
    // settles - and keeps the poster as the thing the visitor's first paint is measured on.
    // The timeout is the fallback: a browser without requestIdleCallback, or an idle queue that
    // never drains, still starts the clip rather than leaving the hero without its motion.
    // Ask for the clip on the first sign of engagement, not on load and not on idle.
    //
    // On load: the clip is 97-175 KB and still competes with the poster's tail. On idle: it is
    // requested within a moment of load, and it then BECOMES the largest contentful paint element
    // - measured 11,680ms on 390x844 DPR2, 1.6 Mbps/150ms, 4x CPU, against 2,568ms for the poster
    // it replaced, because a video that paints a frame is a contentful paint and this one is
    // full-bleed. A scroll, a tap or a keypress starts it just as reliably for anyone who is
    // actually using the page, and the still they see until then is the same frame of the same
    // clip, so nothing is lost by waiting for a sign that someone is there.
    const start = () => setClip(chosen);
    const events: Array<keyof WindowEventMap> = ["scroll", "pointerdown", "keydown", "touchstart"];
    const onEngage = () => { cleanup(); start(); };
    const cleanup = () => { for (const e of events) window.removeEventListener(e, onEngage); };
    for (const e of events) window.addEventListener(e, onEngage, { once: true, passive: true });
    // No timer fallback, on purpose. A 12s fallback was measured twice on 390x844 DPR2,
    // 1.6 Mbps/150ms, 4x CPU with no interaction of any kind: the clip is requested at
    // 8,825-10,384ms and, in one of the two runs, became the largest contentful paint element at
    // 9,964ms - the same trap as idle, arriving through the fallback. A visitor who never
    // touches the page keeps the still, which is the same frame of the same clip and is a good
    // hero; a ten-second largest paint is the thing that makes a phone feel broken.
    return cleanup;
  }, [scene]);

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
        <img className="hero-bd__media" src={poster} alt="" />
      </picture>
      {clip ? (
        <video
          className="hero-bd__clip"
          data-ready={playing ? "1" : "0"}
          src={clip}
          autoPlay
          muted
          loop
          playsInline
          preload="auto"
          onPlaying={() => setPlaying(true)}
          onCanPlay={() => setPlaying(true)}
        />
      ) : null}
      <div className="hero-bd__veil" />
      <div className="hero-bd__glow" />
    </div>
  );
}
