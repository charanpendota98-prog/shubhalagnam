"use client";

/**
 * The member's own control over the logged-out profile window.
 *
 * This page is the only place a member turns public preview on or off. The words
 * here are the words they read before strangers can see them, so they name every
 * field that becomes visible and every field that does not, and they say plainly
 * that contact still needs the profile owner's acceptance.
 */
import { useCallback, useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import { authHeaders } from "@/lib/api";
import { useSession } from "@/lib/auth";
import { useLang } from "@/lib/lang";
import { ArrowLeft, CheckCircle2, Eye, EyeOff, LoaderCircle, Lock, ShieldCheck } from "lucide-react";

type ConsentState = {
  consent: boolean;
  approved: boolean;
  visible_now: boolean;
};

const SHOWN = {
  te: ["వయస్సు", "వైవాహిక స్థితి", "జిల్లా, రాష్ట్రం", "రివ్యూ బ్యాడ్జ్ (ఉంటే)", "ఫోటో ఉందా లేదా"],
  en: ["Age", "Marital status", "District and state", "Review badges, when present", "Whether a photo exists"],
};
const HIDDEN = {
  te: ["పేరు", "కులం, సమాజం", "చదువు", "ఉద్యోగం, ఆదాయం", "ఫోటో", "ఫోన్ నంబర్, ఈమెయిల్", "సందేశాలు, ఆసక్తి"],
  en: ["Name", "Community", "Education", "Occupation and income", "Photo", "Phone number and email", "Messages and interest"],
};

export default function PublicPreviewConsentPage() {
  const { lang } = useLang();
  const te = lang === "te";
  const { tsapId, authenticated, ready } = useSession();
  const [state, setState] = useState<ConsentState | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!tsapId) return;
    try {
      const response = await fetch(`/api/me/${encodeURIComponent(tsapId)}/public-preview-consent`, {
        headers: authHeaders(),
        cache: "no-store",
      });
      if (!response.ok) throw new Error(String(response.status));
      const data = await response.json();
      setState({ consent: data.consent === true, approved: data.approved === true, visible_now: data.visible_now === true });
    } catch {
      setError(te ? "మీ ఎంపికను లోడ్ చేయలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "We could not load your choice. Please try again.");
    }
  }, [tsapId, te]);

  useEffect(() => { void load(); }, [load]);

  const setConsent = async (next: boolean) => {
    if (!tsapId || busy) return;
    setBusy(true);
    setError("");
    try {
      const response = await fetch(`/api/me/${encodeURIComponent(tsapId)}/public-preview-consent`, {
        method: "POST",
        headers: { ...authHeaders(), "Content-Type": "application/json" },
        body: JSON.stringify({ consent: next }),
      });
      if (!response.ok) throw new Error(String(response.status));
      const data = await response.json();
      setState({ consent: data.consent === true, approved: data.approved === true, visible_now: data.visible_now === true });
    } catch {
      setError(te ? "మీ ఎంపిక సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Your choice was not saved. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const shell = (children: React.ReactNode) => (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <Link href="/me" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-bold text-[#7A0C2E]">
        <ArrowLeft aria-hidden="true" className="h-4 w-4" />
        {te ? "ఖాతాకు తిరిగి" : "Back to account"}
      </Link>
      <h1 className={`mt-3 text-2xl font-black text-[#7A0C2E] ${te ? "telugu" : ""}`}>
        {te ? "పబ్లిక్ ప్రివ్యూ" : "Public preview"}
      </h1>
      {children}
    </main>
  );

  if (!ready) return shell(<p className="mt-4 text-sm text-slate-600">{te ? "లోడ్ అవుతోంది…" : "Loading…"}</p>);

  if (!authenticated) {
    return shell(
      <div className="mt-4 rounded-2xl border border-[#7A0C2E]/15 bg-white p-5">
        <p className={`text-sm text-slate-700 ${te ? "telugu" : ""}`}>
          {te ? "ఈ ఎంపిక మీ ఖాతాలో ఉంటుంది. ముందు లాగిన్ అవ్వండి." : "This choice belongs to your account. Please sign in first."}
        </p>
        <Link href="/login" className="mt-3 inline-flex min-h-11 items-center rounded-xl bg-[#7A0C2E] px-5 py-2.5 text-sm font-bold text-white">
          {te ? "లాగిన్" : "Sign in"}
        </Link>
      </div>,
    );
  }

  return shell(
    <div className="mt-4 space-y-4">

      <section className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/60 p-4">
          <h2 className={`flex items-center gap-1.5 text-sm font-black text-emerald-900 ${te ? "telugu" : ""}`}>
            <Eye aria-hidden="true" className="h-4 w-4" />
            {te ? "ఇవి కనిపిస్తాయి" : "These appear"}
          </h2>
          <ul className="mt-2 space-y-1 text-[13px] text-emerald-950">
            {SHOWN[te ? "te" : "en"].map((item) => <li key={item}>• {item}</li>)}
          </ul>
        </div>
        <div className="rounded-2xl border border-[#7A0C2E]/15 bg-white p-4">
          <h2 className={`flex items-center gap-1.5 text-sm font-black text-[#7A0C2E] ${te ? "telugu" : ""}`}>
            <Lock aria-hidden="true" className="h-4 w-4" />
            {te ? "ఇవి కనిపించవు" : "These never appear"}
          </h2>
          <ul className="mt-2 space-y-1 text-[13px] text-slate-700">
            {HIDDEN[te ? "te" : "en"].map((item) => <li key={item}>• {item}</li>)}
          </ul>
        </div>
      </section>

      <section className="rounded-2xl border border-[#7A0C2E]/15 bg-white p-5">
        <p className={`text-sm leading-relaxed text-slate-700 ${te ? "telugu" : ""}`}>
          {te
            ? "ఈ ఎంపిక ఆన్ చేస్తే, లాగిన్ కాని సందర్శకులు మీ ప్రొఫైల్‌ను మన వివాహ హోమ్ పేజీలో చూడగలరు. కింద ఉన్న వివరాలే కనిపిస్తాయి; మిగతావి కనిపించవు. ఎప్పుడైనా ఆఫ్ చేయవచ్చు, ఆఫ్ చేసిన వెంటనే మీ ప్రొఫైల్ ఆ విండోలో కనిపించదు."
            : "When this is on, visitors who are not signed in can see your profile in the Manavivaha home window. Only the details listed below appear; the rest do not. You can turn it off at any time, and it leaves the window as soon as you do."}
        </p>
      </section>

      <section className="rounded-2xl border border-[#7A0C2E]/15 bg-white p-5">
        <p className={`flex items-start gap-2 text-[13px] leading-relaxed text-slate-700 ${te ? "telugu" : ""}`}>
          <ShieldCheck aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-[#7A0C2E]" />
          {te
            ? "సంప్రదింపు వివరాలు, ఫోన్ నంబర్ ఇక్కడ ఎప్పుడూ కనిపించవు. ప్రొఫైల్ యజమాని అంగీకరించినప్పుడే అవి అందుతాయి; నమోదు చేసుకున్నంత మాత్రాన కాదు."
            : "Contact details and your phone number never appear here. They are shared only when the profile owner accepts, not merely because someone registered."}
        </p>
      </section>

      <section className="rounded-2xl border border-[#B8860B]/40 bg-[#FFF8E7] p-5">
        {state === null ? (
          <p className="flex items-center gap-2 text-sm text-slate-700">
            <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
            {te ? "మీ ఎంపిక లోడ్ అవుతోంది…" : "Loading your choice…"}
          </p>
        ) : (
          <>
            <p className={`text-sm font-bold text-[#7A0C2E] ${te ? "telugu" : ""}`}>
              {!state.consent
                ? (te ? "పబ్లిక్ ప్రివ్యూ ఆఫ్‌లో ఉంది" : "Public preview is off")
                : state.approved
                  ? (te ? "పబ్లిక్ ప్రివ్యూ ఆన్‌లో ఉంది" : "Public preview is on")
                  // Consent on, profile not approved yet. The switch is on but nothing is
                  // visible, so the headline says what is true of the member's choice
                  // rather than claiming a preview that is not running.
                  : (te ? "మీ ఎంపిక సేవ్ అయింది" : "Your choice is saved")}
            </p>
            {state.consent && !state.approved && (
              <p className={`mt-1 text-[12px] leading-relaxed text-amber-900 ${te ? "telugu" : ""}`}>
                {te
                  ? "మీ ప్రొఫైల్ ఇంకా ఆమోదం పొందలేదు, అందుకే ఇప్పుడు ఎక్కడా కనిపించదు. మా రివ్యూ టీమ్ ఆమోదించాక ఇది పనిచేస్తుంది."
                  : "Your profile is not approved yet, so it does not appear anywhere. This takes effect after our review team approves it."}
              </p>
            )}
            {state.visible_now && (
              <p className="mt-1 flex items-center gap-1.5 text-[12px] font-bold text-emerald-800">
                <CheckCircle2 aria-hidden="true" className="h-3.5 w-3.5" />
                {te ? "మీ ప్రొఫైల్ ఇప్పుడు లాగిన్ కాని సందర్శకులకు కనిపిస్తోంది." : "Your profile is visible to visitors right now."}
              </p>
            )}
            <button
              type="button"
              onClick={() => void setConsent(!state.consent)}
              disabled={busy}
              aria-busy={busy}
              className={`mt-3 inline-flex min-h-12 items-center gap-2 rounded-xl px-5 py-3 text-sm font-black text-white disabled:opacity-60 ${state.consent ? "bg-slate-700" : "bg-[#7A0C2E]"}`}
            >
              {busy ? <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" /> : state.consent ? <EyeOff aria-hidden="true" className="h-4 w-4" /> : <Eye aria-hidden="true" className="h-4 w-4" />}
              {state.consent
                ? (te ? "ఆఫ్ చేయండి, నా ప్రొఫైల్ కనిపించకూడదు" : "Turn off: do not show my profile")
                : (te ? "ఆన్ చేయండి, నా ప్రొఫైల్ కనిపించనివ్వండి" : "Turn on: show my profile")}
            </button>
            {error && <p role="alert" className="mt-2 text-[12px] font-bold text-rose-700">{error}</p>}
          </>
        )}
      </section>
    </div>,
  );
}
