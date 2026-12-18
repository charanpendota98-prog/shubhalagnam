"use client";

import Image from "next/image";
import { useLang } from "@/lib/lang";

/**
 * Home hero collage, stage 1 of the per-community plan: every visitor, signed out or not, sees the
 * non-ritual set. Both scenes are crops of the one documented still
 * (editorial/mana-jasmine-silk-20261120.webp) with the brass lamp and the brass bowl excluded, so
 * nothing here carries religious iconography. The mehndi-hands and brass-lamp stills stay in the
 * repo, unwired, until there is a community signal to select them by.
 *
 * Stills only: there is no clip for this set, so there is nothing to play and nothing to pause.
 */
const scenes = [
  { src: "/editorial/mana-neutral-still.webp", width: 576, height: 720, alt: "Jasmine garlands resting on gold-zari wedding silk" },
  { src: "/editorial/mana-neutral-detail.webp", width: 384, height: 480, alt: "Jasmine blooms on wine-red wedding silk" },
];

export default function WeddingHeroMotion() {
  const te = useLang().lang === "te";
  return <aside className="wedding-motion" aria-label={te ? "వివాహ దృశ్యాలు" : "Wedding scenes"}>
    <div className="wedding-motion__halo" aria-hidden="true" />
    {scenes.map((scene, index) => <div className={`wedding-motion__scene wedding-motion__scene--${index + 1}`} key={scene.src}>
      <Image unoptimized src={scene.src} width={scene.width} height={scene.height} alt={scene.alt} loading={index === 0 ? "eager" : "lazy"} fetchPriority={index === 0 ? "high" : "auto"} />
    </div>)}
    <div className="wedding-motion__caption"><span>MANA VIVAHA</span><p>{te ? "పెళ్లి రోజు నుంచి ఒక నెమ్మది క్షణం." : "A quiet moment from a wedding day."}</p></div>
  </aside>;
}
