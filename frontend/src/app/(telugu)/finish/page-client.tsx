"use client";

/**
 * The way back for a member who never finished.
 *
 * Registration's default form does not ask for height, marital status, about you,
 * expectations or family type, and the review gate requires all five - so a quick
 * registration lands in a state it cannot leave from the register page, because the
 * completion step there lives inside the session that has already ended. This page
 * is the same step, reachable any time a signed-in member wants it.
 *
 * It asks the gate for its own missing list rather than deciding what is missing,
 * and it does not approve anything: submitting puts the profile in front of staff.
 */
import { useEffect, useState } from "react";
import Link from "next/link";
import CompletionStep from "../register/CompletionStep";
import { apiFetch, getToken } from "@/lib/api";
import { useLang } from "@/lib/lang";

type Review = { state?: string; missing?: { key: string; en: string; te: string }[]; missing_count?: number };
type ProfilePayload = { success?: boolean; profile?: Record<string, string> };

export default function FinishProfileClient() {
  const { lang } = useLang();
  const te = lang === "te";
  const [tsapId, setTsapId] = useState("");
  const [review, setReview] = useState<Review | null>(null);
  const [initial, setInitial] = useState<Record<string, string>>({});
  const [state, setState] = useState<"loading" | "ready" | "submitted" | "signed_out" | "error">("loading");

  useEffect(() => {
    let alive = true;
    (async () => {
      const id = String(getToken() || "").trim();
      if (!id) {
        if (alive) setState("signed_out");
        return;
      }
      const profile = await apiFetch<ProfilePayload>(`/api/profile/${encodeURIComponent(id)}`);
      const reviewResult = await apiFetch<{ review?: Review }>(`/api/profile/${encodeURIComponent(id)}/review`);
      if (!alive) return;
      if (!reviewResult.ok || !reviewResult.data?.review) {
        setState("error");
        return;
      }
      setTsapId(id);
      setInitial((profile.data?.profile || {}) as Record<string, string>);
      setReview(reviewResult.data.review);
      setState(reviewResult.data.review.state === "submitted" ? "submitted" : "ready");
    })();
    return () => { alive = false; };
  }, []);

  if (state === "loading") {
    return <p className="p-6 text-sm text-slate-600">{te ? "లోడ్ అవుతోంది…" : "Loading…"}</p>;
  }
  if (state === "signed_out") {
    return (
      <div className="mx-auto max-w-xl space-y-3 p-6">
        <h1 className="text-lg font-black text-maroon">{te ? "ముందు లాగిన్ అవ్వండి" : "Sign in first"}</h1>
        <p className="text-sm text-slate-700">
          {te ? "మీ ప్రొఫైల్ పూర్తి చేయడానికి లాగిన్ అవ్వండి." : "Sign in to finish your profile."}
        </p>
        <Link href="/login" className="inline-flex min-h-11 items-center rounded-xl bg-maroon px-4 py-2 font-bold text-white">
          {te ? "లాగిన్" : "Login"}
        </Link>
      </div>
    );
  }
  if (state === "error") {
    return (
      <p role="alert" className="p-6 text-sm text-red-900">
        {te ? "వివరాలు తెలుసుకోలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "We could not load your profile. Please try again."}
      </p>
    );
  }
  if (state === "submitted") {
    return (
      <div className="mx-auto max-w-xl space-y-3 p-6">
        <h1 className="text-lg font-black text-maroon">{te ? "రివ్యూ కోసం పంపబడింది" : "Sent for review"}</h1>
        <p className="text-sm text-slate-700">
          {te ? "ఆమోదం వచ్చే వరకు మీ ప్రొఫైల్ ప్రచురించబడదు." : "Your profile will not be published until it is approved."}
        </p>
        <Link href="/me" className="inline-flex min-h-11 items-center rounded-xl border border-maroon/30 px-4 py-2 font-bold text-maroon">
          {te ? "నా ఖాతా" : "My account"}
        </Link>
      </div>
    );
  }

  return (
    <div className="mv-register-workspace min-h-dvh bg-[#FAF7F2] px-4 py-8">
      <CompletionStep
        te={te}
        tsapId={tsapId}
        review={review || {}}
        initial={initial}
        onDone={(next) => {
          setReview(next as Review);
          setState("submitted");
        }}
      />
    </div>
  );
}
