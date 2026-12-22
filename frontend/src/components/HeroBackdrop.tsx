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
  // AVIF siblings are declared per scene rather than derived: a <source> whose URL 404s does not
  // fall through to the <img>, so a missing file would break the hero rather than degrade it.
  // Measured on the four posters that carry one, at the same 1600x900 pixels: 540,806 B of WebP
  // to 311,647 B of AVIF, 42.4% smaller. Against the WebP at 100%: PSNR 36.3 to 40.1 dB, SSIM
  // 0.979 to 0.986. Full size rather than a smaller frame on purpose - the hero box is 465 CSS px,
  // so a DPR3 phone wants 1,395 device px and any smaller file is an upscale on the screen this
  // page is judged on.
  const posterAvif = scene.avif;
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
    const start = () => setClip(chosen);
    if (document.readyState === "complete") start();
    else {
      window.addEventListener("load", start, { once: true });
      return () => window.removeEventListener("load", start);
    }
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
        {posterAvif ? <source type="image/avif" srcSet={posterAvif} /> : null}
        <source media="(max-width: 767px)" srcSet={posterPhone} />
        {/* This image is the LCP element on every route measured, and it carried no priority hint:
            on /matches it started at 1,091ms and finished at 4,733ms behind the JS chunks. */}
        <img className="hero-bd__media" src={poster} alt="" fetchPriority="high" />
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
