"use client";
/**
 * 🦴 Skeleton loaders — text "Loading..." badulu professional shimmer cards.
 * Top matrimony sites lo ide standard — instant perceived speed.
 */
import { useEffect, useRef, useState } from "react";

/**
 * Live registry and catalogue counts use their current source-of-truth values.
 *
 * Counts are read from the current registry/catalogue rather than demo totals.
 * ఇప్పటికే target గా వచ్చినా కూడా ఒక్క ఫ్రేమ్ పాటు "0" ఫ్లాష్ అయ్యేది (SSR/initial paint లో
 * తప్పుడు "0 Channels, 0 community options" కనిపించేది). ఇప్పుడు initial state నే నేరుగా `target`
 * గా పెట్టేసాం — కరెక్ట్ విలువ మొదటి పెయింట్ నుంచే కనిపిస్తుంది (0 ఫ్లాష్ ఉండదు).
 * Animation ఇక మీదట target నిజంగా మారినప్పుడు మాత్రమే (ఉదా: API నుంచి fresh live
 * numbers వచ్చినప్పుడు fallback నుంచి కొత్త విలువకి) పాత విలువ నుంచి కొత్త విలువకి smooth గా run అవుతుంది.
 */
export function useCountUp(target: number, duration = 900): number {
  const [v, setV] = useState(target); // బేక్డ్-ఇన్ కరెక్ట్ డిఫాల్ట్ — 0 ఫ్లాష్ లేదు
  const prevTarget = useRef(target);
  const initialized = useRef(false);

  useEffect(() => {
    // మొదటి mount లో ఇప్పటికే సరైన విలువ కనిపిస్తుంది కాబట్టి యానిమేట్ చెయ్యనవసరం లేదు.
    if (!initialized.current) {
      initialized.current = true;
      prevTarget.current = target;
      return;
    }
    if (target === prevTarget.current) return;
    const from = prevTarget.current;
    prevTarget.current = target;

    // prefers-reduced-motion → instant
    try {
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setV(target); return; }
    } catch { /* SSR */ }
    const t0 = performance.now();
    let raf = 0;
    const tick = (t: number) => {
      const p = Math.min(1, (t - t0) / duration);
      const eased = 1 - Math.pow(1 - p, 3); // ease-out cubic
      setV(Math.round(from + (target - from) * eased));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, duration]);
  return v;
}

/** shimmer bar — skeleton block */
function Bar({ className = "" }: { className?: string }) {
  return <div className={`skeleton-bar ${className}`} />;
}

/** Matches page lo profile card skeleton */
export function CardSkeleton() {
  return (
    <div className="bg-white rounded-2xl p-4 card-shadow border border-gold/20 flex gap-3">
      <div className="w-20 h-24 rounded-xl shrink-0" aria-hidden>
        <Bar className="w-full h-full rounded-xl" />
      </div>
      <div className="flex-1 min-w-0 space-y-2">
        <Bar className="h-4 w-2/3" />
        <Bar className="h-3 w-1/3" />
        <Bar className="h-3 w-full" />
        <Bar className="h-3 w-5/6" />
        <div className="flex gap-1.5 pt-1">
          <Bar className="h-5 w-14 rounded-full" />
          <Bar className="h-5 w-16 rounded-full" />
          <Bar className="h-5 w-12 rounded-full" />
        </div>
      </div>
    </div>
  );
}

/**
 * List of card skeletons.
 *
 * role="status" keeps the loading state announced. Before this the requests page
 * used an explicit `<p role="status">`, so swapping in the skeleton without the
 * role would have silently stopped announcing it to a screen reader.
 *
 * `announce={false}` is for pages that own a persistent live region across the
 * whole read (see ListStatusAnnouncer): that region says "loading" and then says
 * what arrived, so a second live region on the skeleton would announce the same
 * loading state twice. The bars are decorative either way.
 */
export function CardSkeletonList({ n = 4, label = "Loading profiles", announce = true }: { n?: number; label?: string; announce?: boolean }) {
  const cards = Array.from({ length: n }).map((_, i) => <CardSkeleton key={i} />);
  if (!announce) {
    return <div className="space-y-3" aria-busy="true" aria-hidden="true">{cards}</div>;
  }
  return (
    <div className="space-y-3" role="status" aria-busy="true">
      <span className="sr-only">{label}</span>
      {cards}
    </div>
  );
}

/** Profile page (search/[id]) lo full skeleton */
export function ProfileSkeleton() {
  return (
    <div className="mt-4 rounded-3xl border border-rose-200 bg-white p-5 space-y-3" aria-busy="true">
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-2 flex-1">
          <Bar className="h-6 w-1/2" />
          <Bar className="h-4 w-1/3" />
        </div>
        <Bar className="h-14 w-14 rounded-full" />
      </div>
      <Bar className="h-3 w-full" />
      <Bar className="h-3 w-11/12" />
      <Bar className="h-3 w-4/5" />
      <div className="flex gap-2 pt-2">
        <Bar className="h-9 w-24 rounded-xl" />
        <Bar className="h-9 w-24 rounded-xl" />
      </div>
    </div>
  );
}
