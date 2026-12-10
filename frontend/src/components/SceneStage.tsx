"use client";

import type { ReactNode } from "react";
import HeroBackdrop from "@/components/HeroBackdrop";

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
 * slow connection. The sweep is CSS and is switched off under prefers-reduced-motion.
 */
export default function SceneStage({
  base = "hindu-4",
  eyebrow,
  title,
  lead,
  step,
  actions,
  tone = "wine",
  compact = false,
  className,
}: {
  base?: string;
  eyebrow?: string;
  title: string;
  lead?: string;
  /** Decorative stage number, e.g. "01". Hidden from assistive tech. */
  step?: string;
  actions?: ReactNode;
  tone?: "wine" | "emerald" | "violet";
  compact?: boolean;
  className?: string;
}) {
  return (
    <header className={`mv-stage mv-stage--${tone}${compact ? " mv-stage--compact" : ""}${className ? ` ${className}` : ""}`}>
      <HeroBackdrop base={base} />
      <span className="mv-stage__frame" aria-hidden="true" />
      <span className="mv-stage__sweep" aria-hidden="true" />
      {step ? (
        <span className="mv-stage__step" aria-hidden="true">
          {step}
        </span>
      ) : null}
      <div className="mv-stage__panel">
        {eyebrow ? <p className="mv-stage__eyebrow">{eyebrow}</p> : null}
        <h1 className="mv-stage__title">{title}</h1>
        {lead ? <p className="mv-stage__lead">{lead}</p> : null}
        {actions ? <div className="mv-stage__actions">{actions}</div> : null}
      </div>
    </header>
  );
}
