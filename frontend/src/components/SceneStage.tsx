"use client";

import { useEffect, useState, type ReactNode } from "react";
import HeroBackdrop from "@/components/HeroBackdrop";
import type { WeddingSceneKey } from "@/lib/wedding-scenes";

/**
 * Cinematic page stage.
 *
 * The site-wide version of the home section "ప్రతి కుటుంబం ప్లాన్ చేసే నాలుగు దశలు": a
 * full-bleed Mana Vivaha scene band with depth layers, a gold hairline frame and a
 * glass panel that carries the page title. The dark scrim sits under the words only,
 * so the rest of the band keeps the scene bright instead of turning into a dark box.
 *
 * Motion (clip, parallax, light sweep) comes from HeroBackdrop, which mounts the clip
 * only when motion is allowed and stays poster-only on reduced motion, Save-Data or a
 * slow connection. The sweep is CSS, so Save-Data and reduced motion switch it off too.
 */
export default function SceneStage({
  base: _base,
  scene,
  kicker,
  eyebrow,
  title,
  titleId,
  lead,
  step,
  actions,
  tone = "wine",
  compact = false,
  align = "start",
  aside,
  footer,
  photo,
  facts,
  className,
}: {
  /** @deprecated Retired scene ids. Accepted, ignored: pages name a `scene` instead. */
  base?: string;
  /** The wedding scene this page shows. Omitted means the neutral default. */
  scene?: WeddingSceneKey | "none";
  /** Optional row above the eyebrow, e.g. the brand link on sign-in. */
  kicker?: ReactNode;
  eyebrow?: string;
  title: ReactNode;
  /** Id for the band's <h1>, so a region below can point at it with aria-labelledby. */
  titleId?: string;
  lead?: ReactNode;
  /** Decorative stage number, e.g. "01". Hidden from assistive tech. */
  step?: string;
  actions?: ReactNode;
  tone?: "wine" | "emerald" | "violet";
  compact?: boolean;
  align?: "start" | "center";
  /** Card that sits beside the panel inside the band, e.g. a sign-up card on a hero. */
  aside?: ReactNode;
  /** Row under the band's body, on the same grid, e.g. a lookup form. */
  footer?: ReactNode;
  /**
   * The band's own subject instead of a scene, e.g. a member's photo on a profile.
   * Callers only pass this when the owner has allowed the photo; nothing renders
   * a protected photo here.
   */
  photo?: { src: string; alt?: string } | null;
  /**
   * Two or three facts a reader actually decides on, as <li> items. Kept separate
   * from `actions` so the stage stays identity-first: status chips and nudges
   * belong further down the page, not on the hero.
   */
  facts?: ReactNode;
  className?: string;
}) {
  // The light sweep is CSS motion, so Save-Data and reduced motion switch it off
  // alongside the clip that HeroBackdrop already keeps as a poster.
  const [still, setStill] = useState(false);
  // A member photo that fails to load must not leave the band as a blank dark box:
  // fall back to the scene, which is what the band looks like with no photo at all.
  const [photoFailed, setPhotoFailed] = useState(false);
  useEffect(() => { setPhotoFailed(false); }, [photo?.src]);
  const showPhoto = Boolean(photo?.src) && !photoFailed;
  // A card beside the panel only makes sense when there is room for two columns.
  // On a phone it goes under the band instead, so the band does not eat the screen.
  const [wide, setWide] = useState(true);
  useEffect(() => {
    const nav = navigator as Navigator & { connection?: { saveData?: boolean } };
    if (nav.connection?.saveData || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) setStill(true);
    const mq = window.matchMedia("(min-width: 1024px)");
    const on = () => setWide(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);

  return (
    <>
    <header
      className={`mv-stage mv-stage--${tone}${showPhoto ? " mv-stage--photo" : ""}${scene === "none" ? " mv-stage--no-scene" : ""}${compact ? " mv-stage--compact" : ""}${align === "center" ? " mv-stage--center" : ""}${
        className ? ` ${className}` : ""
      }`}
      data-still={still ? "1" : undefined}
    >
      {showPhoto ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img className="mv-stage__photo" src={photo!.src} alt={photo!.alt || ""} onError={() => setPhotoFailed(true)} />
      ) : (
        <HeroBackdrop scene={scene} />
      )}
      {showPhoto ? <span className="mv-stage__scrim" aria-hidden="true" /> : null}
      <span className="mv-stage__frame" aria-hidden="true" />
      <span className="mv-stage__sweep" aria-hidden="true" />
      {step ? (
        <span className="mv-stage__step" aria-hidden="true">
          {step}
        </span>
      ) : null}
      <div className={`mv-stage__body${aside ? " mv-stage__body--split" : ""}`}>
      <div className="mv-stage__panel">
        {kicker ? <div className="mv-stage__kicker">{kicker}</div> : null}
        {eyebrow ? <p className="mv-stage__eyebrow">{eyebrow}</p> : null}
        <h1 id={titleId} className="mv-stage__title">{title}</h1>
        {lead ? <p className="mv-stage__lead">{lead}</p> : null}
        {facts ? <ul className="mv-stage__facts">{facts}</ul> : null}
        {actions ? <div className="mv-stage__actions">{actions}</div> : null}
      </div>
      {aside && wide ? <div className="mv-stage__aside">{aside}</div> : null}
      </div>
      {footer ? <div className="mv-stage__foot">{footer}</div> : null}
    </header>
    {aside && !wide ? <div className="mv-stage__aside mv-stage__aside--below">{aside}</div> : null}
    </>
  );
}
