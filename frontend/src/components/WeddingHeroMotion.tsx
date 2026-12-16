"use client";

import Image from "next/image";
import { useLang } from "@/lib/lang";

/**
 * Home hero photograph: one frame, the whole frame.
 *
 * It used to be a collage of two frames, and both were crops of the same documented still
 * (editorial/mana-jasmine-silk-20261120.webp): the large one from the lamp-free window, the small
 * tilted one from inside it. At 390 and at 1280 the eye read the second frame as the same garland
 * twice, which looks like an image left in by mistake rather than a detail. The site owns one
 * still-life subject and no approved member photographs, so there is no second subject to put in
 * that frame; the frame goes and the photograph gets the space instead.
 *
 * The crop stays inside the lamp-free window (x 170-746 of the original), so nothing here carries
 * religious iconography and the hero can serve every community.
 *
 * Stills only: there is no clip for this set, so there is nothing to play and nothing to pause.
 */
const scene = {
  src: "/editorial/mana-neutral-still.webp",
  width: 576,
  height: 720,
  alt: "Jasmine garlands resting on gold-zari wedding silk",
};

export default function WeddingHeroMotion() {
  const te = useLang().lang === "te";
  return <aside className="wedding-motion" aria-label={te ? "వివాహ దృశ్యం" : "Wedding scene"}>
    <div className="wedding-motion__halo" aria-hidden="true" />
    <div className="wedding-motion__scene wedding-motion__scene--1">
      <Image unoptimized src={scene.src} width={scene.width} height={scene.height} alt={scene.alt} loading="eager" fetchPriority="high" />
    </div>
    <div className="wedding-motion__caption"><span>MANA VIVAHA</span><p>{te ? "కలిసి, ఒక అందమైన ఆరంభం." : "A little moment. A beautiful beginning."}</p></div>
  </aside>;
}
