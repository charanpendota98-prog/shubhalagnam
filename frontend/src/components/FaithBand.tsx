"use client";

import { useEffect, useRef, useState } from "react";
import { useLang } from "@/lib/lang";
import {
  HINDU_CYCLE_SCENES,
  HOME_BAND_SIDE_SCENES,
  WEDDING_SCENES,
  sceneAlt,
  type WeddingSceneKey,
} from "@/lib/wedding-scenes";

/**
 * The three communities on the home page, with Hindu leading.
 *
 * The large frame cycles through three Hindu wedding scenes so the page keeps changing instead of
 * sitting on one still; the Christian and Muslim cards sit beside it, smaller but with their faith
 * written under them, so every community still sees itself on the first screen. Hindu leading is a
 * hierarchy of scale and repetition, never the removal of the other two.
 *
 * Decoration never delays a button: the first frame is the only image the band asks for up front,
 * the other two are requested only after the page has loaded, and the whole cycle is skipped
 * entirely under reduced motion, Save-Data, or a 2G/3G connection, where the band is the first
 * frame and nothing else.
 */
const FAITH_LABEL: Record<string, { en: string; te: string }> = {
  Hindu: { en: "Hindu wedding", te: "హిందూ పెళ్లి" },
  Christian: { en: "Christian wedding", te: "క్రిస్టియన్ పెళ్లి" },
  Muslim: { en: "Muslim wedding", te: "ముస్లిం పెళ్లి" },
};

const HOLD_MS = 6200;
const FIRST_DELAY_MS = 2600;

function ScenePicture({ name, te }: { name: WeddingSceneKey; te: boolean }) {
  const scene = WEDDING_SCENES[name];
  return (
    <picture>
      {scene.srcPhone ? <source media="(max-width: 767px)" srcSet={scene.srcPhone} /> : null}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={scene.src} width={scene.width} height={scene.height} alt={sceneAlt(name, te)} loading="lazy" decoding="async" />
    </picture>
  );
}

function HinduFrame({ te }: { te: boolean }) {
  const [shown, setShown] = useState(0);
  // How many frames have been asked for. Frame 0 only, until the page has loaded.
  const [asked, setAsked] = useState(1);
  const host = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const nav = navigator as Navigator & { connection?: { saveData?: boolean; effectiveType?: string } };
    if (nav.connection?.saveData) return;
    if (nav.connection?.effectiveType && ["slow-2g", "2g", "3g"].includes(nav.connection.effectiveType)) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;

    let timer = 0;
    let index = 0;
    let visible = true;
    const advance = () => {
      index = (index + 1) % HINDU_CYCLE_SCENES.length;
      setAsked((n) => Math.max(n, index + 1));
      setShown(index);
      if (visible) timer = window.setTimeout(advance, HOLD_MS);
    };
    const start = () => {
      timer = window.setTimeout(advance, FIRST_DELAY_MS);
    };
    let io: IntersectionObserver | undefined;
    if (host.current && "IntersectionObserver" in window) {
      io = new IntersectionObserver(([entry]) => {
        visible = entry.isIntersecting;
        if (!visible) {
          window.clearTimeout(timer);
          timer = 0;
        } else if (!timer) {
          timer = window.setTimeout(advance, FIRST_DELAY_MS);
        }
      }, { threshold: 0.2 });
      io.observe(host.current);
    }
    const onLoad = () => start();
    if (document.readyState === "complete") start();
    else window.addEventListener("load", onLoad, { once: true });
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("load", onLoad);
      io?.disconnect();
    };
  }, []);

  const scene = WEDDING_SCENES[HINDU_CYCLE_SCENES[shown]];
  const label = FAITH_LABEL[scene.faith] ?? { en: "Wedding", te: "పెళ్లి" };
  return (
    <figure className="faith-band__card faith-band__card--lead">
      <div className="faith-band__frames" ref={host}>
        {HINDU_CYCLE_SCENES.slice(0, asked).map((name, index) => (
          <span className="faith-band__frame" data-on={index === shown ? "1" : "0"} key={name} aria-hidden={index === shown ? undefined : "true"}>
            <ScenePicture name={name} te={te} />
          </span>
        ))}
      </div>
      <figcaption>{te ? label.te : label.en}</figcaption>
    </figure>
  );
}

export default function FaithBand({ className = "" }: { className?: string }) {
  const te = useLang().lang === "te";
  return (
    <section className={`faith-band ${className}`.trim()} aria-label={te ? "మూడు విశ్వాసాల పెళ్లిళ్లు" : "Weddings across three communities"}>
      <HinduFrame te={te} />
      {HOME_BAND_SIDE_SCENES.map((key) => {
        const scene = WEDDING_SCENES[key];
        const label = FAITH_LABEL[scene.faith] ?? { en: "Wedding", te: "పెళ్లి" };
        return (
          <figure className="faith-band__card faith-band__card--side" key={key}>
            <ScenePicture name={key} te={te} />
            <figcaption>{te ? label.te : label.en}</figcaption>
          </figure>
        );
      })}
    </section>
  );
}
