"use client";

import { useLang } from "@/lib/lang";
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

export default function FaithBand({ className = "" }: { className?: string }) {
  const te = useLang().lang === "te";
  return (
    <section className={`faith-band ${className}`.trim()} aria-label={te ? "మూడు విశ్వాసాల పెళ్లిళ్లు" : "Weddings across three communities"}>
      {HOME_HERO_SCENES.map((key) => {
        const scene = WEDDING_SCENES[key];
        const label = FAITH_LABEL[scene.faith] ?? { en: "Wedding", te: "పెళ్లి" };
        return (
          <figure className="faith-band__card" key={key}>
            <picture>
              {scene.srcPhone ? <source media="(max-width: 767px)" srcSet={scene.srcPhone} /> : null}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={scene.src} width={scene.width} height={scene.height} alt={sceneAlt(key, te)} loading="lazy" decoding="async" />
            </picture>
            <figcaption>{te ? label.te : label.en}</figcaption>
          </figure>
        );
      })}
    </section>
  );
}
