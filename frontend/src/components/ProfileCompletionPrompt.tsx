"use client";

/**
 * The once-per-session nudge for a member whose profile is still incomplete.
 *
 * Registration is deliberately quick, so most members arrive with 1 to 3 of the
 * 8 core review fields. The success screen names the gaps at the moment of
 * registering; this is the same fact on the page they land on next, once per
 * session, with a link. It is a banner they can dismiss, not a modal, and it
 * reads the same review block the submit gate uses.
 */

import Link from "@/components/LocaleLink";
import { useEffect, useState } from "react";
import { useLang } from "@/lib/lang";
import { useSession } from "@/lib/auth";

type Review = { missing_count: number; core_total: number };

export default function ProfileCompletionPrompt() {
  const { lang } = useLang();
  const te = lang === "te";
  const { tsapId, authenticated, ready } = useSession();
  const [review, setReview] = useState<Review | null>(null);
  const [dismissed, setDismissed] = useState(false);

  useEffect(() => {
    if (!ready || !authenticated || !tsapId) return;
    let storageKey = "";
    try {
      storageKey = `mv_completion_prompt_${tsapId}`;
      if (window.sessionStorage.getItem(storageKey)) return;
    } catch {
      // Private mode: no memory of having shown it, so it shows again next time.
    }
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch(`/api/profile/${encodeURIComponent(tsapId)}/quality`, { credentials: "include" });
        if (!res.ok) return;
        const data = await res.json();
        const block = data?.review;
        if (cancelled || !block) return;
        if (!Number.isSafeInteger(block.core_total) || !Number.isSafeInteger(block.missing_count)) return;
        if (block.missing_count <= 0) return;
        setReview({ missing_count: block.missing_count, core_total: block.core_total });
        try {
          window.sessionStorage.setItem(storageKey, "1");
        } catch {
          // ignore
        }
      } catch {
        // A prompt that cannot load is not something the member needs to hear about.
      }
    })();
    return () => { cancelled = true; };
  }, [ready, authenticated, tsapId]);

  if (!review || dismissed) return null;
  const done = review.core_total - review.missing_count;

  return (
    <section role="status" aria-live="polite" className="mt-3 rounded-2xl border border-amber-300 bg-amber-50/80 p-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-[13px] leading-relaxed text-amber-950">
          {te
            ? `మీ ప్రొఫైల్‌లో ${review.core_total} వివరాల్లో ${done} పూర్తయ్యాయి. మిగిలినవి నింపి రివ్యూకి పంపండి.`
            : `Your profile is ${done} of ${review.core_total} complete. Add the rest and send it for review.`}
        </p>
        <div className="flex items-center gap-2">
          <Link href="/me?panel=edit" className="inline-flex min-h-9 items-center rounded-xl bg-maroon px-3 py-1.5 text-xs font-bold text-white">
            {te ? "ప్రొఫైల్ తెరవండి" : "Open your profile"}
          </Link>
          <button type="button" onClick={() => setDismissed(true)} aria-label={te ? "మూసివేయండి" : "Dismiss"} className="min-h-9 rounded-xl border border-amber-300 bg-white px-3 py-1.5 text-xs font-bold text-amber-900">
            {te ? "వద్దు" : "Not now"}
          </button>
        </div>
      </div>
    </section>
  );
}
