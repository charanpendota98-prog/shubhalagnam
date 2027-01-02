"use client";

import { useLang } from "@/lib/lang";
import { useEffect, useRef } from "react";
import { HOME_HERO_SCENES, WEDDING_SCENES, sceneAlt } from "@/lib/wedding-scenes";

/**
 * The three communities, one card each, on the home page.
 *
 * Every card is a detail frame from a real wedding scene: no face, and the faith is written under
 * the frame as page text, never drawn on the picture. Phones get a second copy inside the hero so
 * the first screen says all three faiths before it asks for a search; the desktop copy sits below
 * the hero. `className` selects which of the two is shown, and CSS shows exactly one at a time.
 */
const FAITH_LABEL: Record<string, { en: string; te: string }> = {
  Hindu: { en: "Hindu wedding", te: "హిందూ పెళ్లి" },
  Christian: { en: "Christian wedding", te: "క్రిస్టియన్ పెళ్లి" },
  Muslim: { en: "Muslim wedding", te: "ముస్లిం పెళ్లి" },
};

/** A 1x1 transparent GIF. What the phones copy resolves to where CSS hides it. */
const BLANK_PIXEL =
  "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";

export default function FaithBand({
  className = "",
  priority = false,
}: {
  className?: string;
  /** True only for the copy inside the hero, which is in the first screen on a phone. */
  priority?: boolean;
}) {
  const te = useLang().lang === "te";

  /* The hero's first phone screen has to end at the tab bar, and the search card is taller than
     any phone viewport, so the intro fills whatever is left above the band and the card starts
     at the fold. That leaves the band's own height as the one number the layout needs, and it
     is measured here rather than written into the CSS: a hardcoded value is right until the
     band changes - a different crop, a wrapped label - and then it silently puts the card back
     under the bar. Same contract the tab bar keeps with --bottom-nav-h, and the CSS keeps
     var(--hero-photo-h, 190px) so the rule still does something sensible before this runs. */
  const sectionRef = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (!priority) return;
    const el = sectionRef.current;
    const root = document.documentElement;
    if (!el) return;
    const apply = () => {
      const h = el.getBoundingClientRect().height;
      if (h > 0) root.style.setProperty("--hero-photo-h", `${Math.ceil(h)}px`);
      else root.style.removeProperty("--hero-photo-h");
    };
    apply();
    const observer = typeof ResizeObserver === "function" ? new ResizeObserver(apply) : null;
    observer?.observe(el);
    window.addEventListener("resize", apply);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", apply);
      root.style.removeProperty("--hero-photo-h");
    };
  }, [priority]);
  return (
    <section ref={sectionRef} className={`faith-band ${className}`.trim()} aria-label={te ? "మూడు విశ్వాసాల పెళ్లిళ్లు" : "Weddings across three communities"}>
      {HOME_HERO_SCENES.map((key) => {
        const scene = WEDDING_SCENES[key];
        const label = FAITH_LABEL[scene.faith] ?? { en: "Wedding", te: "పెళ్లి" };
        // This copy is in the first screen on a phone, so its image is fetched with the page rather
        // than when the lazy queue gets to it. Above 767px CSS hides this copy, and an eager image
        // in a hidden subtree would still be downloaded, so here the no-match resolution is a blank
        // pixel: the phone variant is the only thing this copy ever asks the network for.
        const phoneOnly = priority && scene.srcPhone;
        // The desktop card is about 388px wide at 1280 and 440px at the widest, so a
        // 1100px file is 8x the pixels it needs on a 1x screen. Offering both widths lets
        // the browser take the 480 file there and still take the full one on a 2x screen.
        // The phones copy keeps a single fixed source: it is eager inside a hidden
        // subtree above 767px, and a srcset there would be fetched for nothing.
        const desktopSrcSet = !priority && scene.srcPhone
          ? `${scene.srcPhone} 480w, ${scene.src} 1100w`
          : undefined;
        return (
          <figure className="faith-band__card" key={key}>
            <picture>
              {scene.srcPhone ? <source media="(max-width: 767px)" srcSet={scene.srcPhone} /> : null}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={phoneOnly ? BLANK_PIXEL : scene.src}
                srcSet={desktopSrcSet}
                sizes={desktopSrcSet ? "(min-width: 768px) 32vw, 480px" : undefined}
                width={scene.width}
                height={scene.height}
                alt={sceneAlt(key, te)}
                loading={priority ? "eager" : "lazy"}
                fetchPriority="low"
                decoding="async"
              />
            </picture>
            <figcaption>{te ? label.te : label.en}</figcaption>
          </figure>
        );
      })}
    </section>
  );
}
