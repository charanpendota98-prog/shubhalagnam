"use client";
/**
 * Review status, self-preview and honest verification facts, on the account page.
 *
 * Three things a member could not see before this panel:
 *  - whether their profile is a draft or actually sent for review, and what is
 *    still missing before it can be sent (the bar is the backend's core set,
 *    never a percentage computed here);
 *  - what another member sees, rendered from the same public profile the card
 *    uses, so there is no second source of truth for "how do I look";
 *  - what is verified and what is not. Phone verification is not offered in this
 *    deployment, so it is shown as unavailable rather than as a rung to climb.
 */
import Link from "@/components/LocaleLink";
import { useCallback, useEffect, useState } from "react";
import { useSession } from "@/lib/auth";
import { runSave } from "@/lib/save-outcome.mjs";

type Missing = { key: string; en: string; te: string };
type Review = {
  state: "draft" | "submitted";
  can_submit: boolean;
  missing: Missing[];
  missing_count: number;
  core_total: number;
  core?: Missing[];
  note_en: string;
  note_te: string;
};
type Preview = Record<string, unknown>;

// Twenty seconds of an unchanging disabled button is a silence the member
// cannot read. Past this point the label says it is still working.
const SAVE_SLOW_AFTER_MS = 5000;

export default function ProfileReviewPanel({ tsapId, te, gender, onSave, verifySaved }: { tsapId: string; te: boolean; gender?: string; onSave?: () => Promise<boolean>; verifySaved?: () => Promise<boolean> }) {
  const T = (telugu: string, english: string) => (te ? telugu : english);
  const { token } = useSession();
  const [review, setReview] = useState<Review | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [consent, setConsent] = useState<"granted" | "declined" | "never asked" | "">("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved" | "failed" | "unconfirmed">("idle");
  const [slowSave, setSlowSave] = useState(false);
  const [announce, setAnnounce] = useState("");

  const headers = useCallback(() => {
    const h: Record<string, string> = {};
    if (token) { h.Authorization = `Bearer ${token}`; h["X-Tsap-Token"] = token; }
    return h;
  }, [token]);

  const load = useCallback(async () => {
    if (!tsapId) return;
    setError("");
    try {
      const q = await fetch(`/api/profile/${encodeURIComponent(tsapId)}/quality`, { headers: headers(), credentials: "include" });
      if (q.ok) {
        const d = await q.json();
        if (d?.review) setReview(d.review as Review);
      }
      const p = await fetch(`/api/profile/${encodeURIComponent(tsapId)}`, { headers: headers(), credentials: "include" });
      if (p.ok) {
        const d = await p.json();
        if (d?.profile) setPreview(d.profile as Preview);
      }
      const c = await fetch(`/api/me/${encodeURIComponent(tsapId)}/public-preview-consent`, { headers: headers(), credentials: "include" });
      if (c.ok) {
        const d = await c.json();
        setConsent(d?.consent === true ? "granted" : d?.consent === false ? "declined" : "never asked");
      }
    } catch {
      setError(T("స్థితి చదవలేకపోయాం. మళ్లీ ప్రయత్నించండి.", "We could not read your status. Try again."));
    }
  }, [tsapId, headers, te]);

  useEffect(() => { void load(); }, [load]);

  const primaryAction = async () => {
    if (!review) return;
    if (review.can_submit) { await submit(); return; }
    // Below the bar: save the member's work first, and only claim it is saved
    // when the save actually succeeded. A failed save shows the failure and the
    // block line is withheld - "your profile is saved" after a failed save is
    // the same lie in a new place.
    setSaveState("saving"); setError("");
    setSlowSave(false);
    const slow = setTimeout(() => setSlowSave(true), SAVE_SLOW_AFTER_MS);
    // The state machine lives in src/lib/save-outcome.mjs so it can be tested
    // without a browser: a rejection is "failed", a wait that expires asks the
    // server what it holds, and a read-back that cannot answer is "unconfirmed".
    const outcome = await runSave({ onSave, verifySaved });
    clearTimeout(slow);
    setSlowSave(false);
    setSaveState(outcome as "saved" | "failed" | "unconfirmed");
    if (outcome === "saved") {
      try { await load(); } catch { /* the confirmation must survive a failed refresh */ }
    }
  };

  const submit = async () => {
    setBusy(true); setError(""); setSaved(false);
    try {
      const r = await fetch(`/api/profile/${encodeURIComponent(tsapId)}/submit-for-review`, {
        method: "POST", headers: headers(), credentials: "include",
      });
      const d = await r.json().catch(() => ({}));
      if (r.ok && d?.review) { setReview(d.review as Review); setSaved(true); }
      else if (d?.detail?.review) { setReview(d.detail.review as Review); }
      else setError(T("పంపడం సాధ్యం కాలేదు. మళ్లీ ప్రయత్నించండి.", "Could not send it. Try again."));
    } catch {
      setError(T("పంపడం సాధ్యం కాలేదు. మళ్లీ ప్రయత్నించండి.", "Could not send it. Try again."));
    } finally { setBusy(false); }
  };

  const submitted = review?.state === "submitted";
  // Preview rows come from the gate's own core list, so the panel cannot demand a
  // field it does not show, and cannot show one the gate does not require.
  const previewFields = (review?.core ?? []).map((f) => [f.key, f.te, f.en] as [string, string, string]);

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {/* review status + verified facts */}
      <section className="bg-white border-2 border-gold/40 rounded-3xl p-5 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-base font-black text-slate-900">
            {T("రివ్యూ స్థితి", "Review status")}
          </h2>
          <span className={`px-3 py-1 rounded-full text-xs font-black border ${submitted ? "bg-emerald-100 text-emerald-800 border-emerald-300" : "bg-amber-100 text-amber-900 border-amber-300"}`}>
            {submitted ? T("రివ్యూకి పంపారు", "Sent for review") : T("డ్రాఫ్ట్", "Draft")}
          </span>
        </div>

        {review && (
          <p className="text-xs text-slate-600 telugu">
            {review.can_submit
              ? T("మీ ప్రొఫైల్ రివ్యూకి పంపడానికి సిద్ధంగా ఉంది.", "Your profile is ready to send for review.")
              : review.missing_count === 1
                ? T("కింద ఉన్నది నింపి, సేవ్ చేసి చూడండి.", "Fill the one below, then save and check.")
                : T(`కింద చూపిన ${review.missing_count} వివరాలు నింపి, సేవ్ చేసి చూడండి.`, `Fill the ${review.missing_count} below, then save and check.`)}
          </p>
        )}

        {/* The member's own record, asked as a question. Registration renders a
            two-card choice; a wrong tap there is not something we can detect from
            the data, so the member is the only one who can correct it. */}
        {(gender === "Bride" || gender === "Groom") && (
          <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 space-y-1.5">
            <p className="text-xs leading-relaxed text-slate-800">
              {gender === "Bride"
                ? T("మీరు వధువుగా ఉన్నారు. సరైనదేనా?", "You are listed as a bride. Is that right?")
                : T("మీరు వరుడుగా ఉన్నారు. సరైనదేనా?", "You are listed as a groom. Is that right?")}
            </p>
            <button
              type="button"
              onClick={() => {
                const control = document.getElementById("me-gender");
                if (!control) return;
                control.scrollIntoView({ behavior: "smooth", block: "center" });
                (control as HTMLElement).focus({ preventScroll: true });
                setAnnounce(te ? "లింగం - ఫీల్డ్ తెరిచింది" : "Gender - field opened");
              }}
              className="min-h-9 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-1 text-[11px] font-bold text-amber-900 hover:bg-amber-100"
            >
              {T("కాదు, మార్చండి", "No, change it")}
            </button>
          </div>
        )}

        {review && review.missing_count > 0 && (
          <ul className="flex flex-wrap gap-1.5">
            {review.missing.map((m) => (
              <li key={m.key}>
                {/* A named field the member cannot reach is a closed door with no key:
                    the chip jumps to the form control below and focuses it. */}
                <button
                  type="button"
                  onClick={() => {
                    const control = document.getElementById(`me-${m.key}`);
                    if (!control) return;
                    control.scrollIntoView({ behavior: "smooth", block: "center" });
                    (control as HTMLElement).focus({ preventScroll: true });
                    // The control carries a <label htmlFor>, so focus announces it; the
                    // live region covers the case where the browser does not read on
                    // focus, so a screen-reader user still hears which field opened.
                    setAnnounce(te ? `${m.te} - ఫీల్డ్ తెరిచింది` : `${m.en} - field opened`);
                  }}
                  className="min-h-9 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-1 text-[11px] font-bold text-amber-900 hover:bg-amber-100"
                >
                  {te ? m.te : m.en}
                </button>
              </li>
            ))}
          </ul>
        )}

        {!submitted && (
          <button
            type="button"
            onClick={primaryAction}
            disabled={busy || saveState === "saving" || !review}
            className="w-full rounded-2xl bg-maroon text-white font-black py-2.5 text-sm disabled:opacity-50"
          >
            {busy || saveState === "saving"
              ? slowSave
                ? T("ఇంకా సేవ్ అవుతోంది…", "Still saving…")
                : T("సేవ్ అవుతోంది…", "Saving…")
              : review?.can_submit
                ? T("రివ్యూకి పంపండి", "Send for review")
                : T("సేవ్ చేసి చూడండి", "Save and check")}
          </button>
        )}
        {saveState === "saved" && (
          <p className="text-xs font-bold text-emerald-700" role="status">
            {T("✅ సేవ్ అయింది. మీరు టైప్ చేసినవి భద్రంగా ఉన్నాయి.", "✅ Saved. What you typed is stored.")}
          </p>
        )}
        <p aria-live="polite" className="sr-only">{announce}</p>
        {saveState === "failed" && (
          <p className="text-xs font-bold text-rose-700" role="alert">
            {T("సేవ్ కాలేదు - మీ వివరాలు ఇంకా ఇక్కడే ఉన్నాయి. మళ్లీ ప్రయత్నించండి.", "The save did not go through. Your details are still here; try again.")}
          </p>
        )}
        {saveState === "unconfirmed" && (
          <p className="text-xs font-bold text-rose-700" role="alert">
            {T("అది సేవ్ అయిందో లేదో మేము సరిచూసుకోలేకపోయాం. మీరు టైప్ చేసినవి ఇక్కడే ఉన్నాయి. కొద్దిసేపటి తర్వాత మళ్లీ చూసుకోండి.", "We could not tell whether that saved. What you typed is still here. Look again in a moment.")}
          </p>
        )}
        {saved && <p className="text-xs font-bold text-emerald-700">{T("పంపబడింది. సిబ్బంది రివ్యూ చేస్తారు.", "Sent. Staff will review it.")}</p>}
        {error && <p className="text-xs font-bold text-rose-700">{error}</p>}

        <div className="border-t border-slate-100 pt-3 space-y-1.5">
          <p className="text-xs font-black text-slate-700">{T("ఏం నిర్ధారించబడింది", "What is verified")}</p>
          <p className="text-[11px] text-slate-600">
            {T("Email", "Email")}: <b>{Boolean(preview?.email_verified) ? T("నిర్ధారించబడింది", "verified") : T("నిర్ధారించబడలేదు", "not verified")}</b>
          </p>
          <p className="text-[11px] text-slate-600">
            {T("ఫోటో", "Photo")}: <b>{String(preview?.photo_status || "none") === "approved" ? T("తనిఖీ చేయబడింది", "checked") : T("ఇంకా తనిఖీ కాలేదు", "not checked yet")}</b>
          </p>
          <p className="text-[11px] text-slate-500">
            {T("ఫోన్ వెరిఫై ఈ సేవలో అందుబాటులో లేదు.", "Phone verification is not available in this service.")}
          </p>
        </div>

        <div className="border-t border-slate-100 pt-3 space-y-1">
          <p className="text-xs font-black text-slate-700">{T("సందర్శకులకు చూపించడం", "Showing your profile to visitors")}</p>
          <p className="text-[11px] text-slate-600">
            {consent === "granted" ? T("మీరు అనుమతించారు.", "You allowed it.")
              : consent === "declined" ? T("మీరు అనుమతించలేదు.", "You have not allowed it.")
                : T("మిమ్మల్ని ఇంకా అడగలేదు.", "You have not been asked yet.")}
            {" "}
            <Link href="/public-preview" className="font-bold text-maroon underline">
              {T("మార్చండి", "Change")}
            </Link>
          </p>
        </div>
      </section>

      {/* self-preview: the same public profile another member reads */}
      <section className="bg-gradient-to-b from-amber-50 to-rose-50 border-2 border-gold/40 rounded-3xl p-5 space-y-3">
        <h2 className="text-base font-black text-slate-900">{T("ఇతరులకు ఇలా కనిపిస్తుంది", "How another member sees you")}</h2>
        <div className="bg-white rounded-2xl border border-gold/30 p-4 space-y-2">
          {preview ? (
            <>
              <p className="text-sm font-black text-maroon">{String(preview.full_name || "—")}</p>
              <p className="text-[11px] text-slate-600">
                {[preview.age ? `${String(preview.age)}` : "", String(preview.gender || ""), String(preview.marital_status || "")]
                  .filter(Boolean).join(" · ")}
              </p>
              <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-[11px]">
                {previewFields.map(([key, telugu, english]) => (
                  <div key={key} className="flex flex-col">
                    <dt className="text-slate-500">{te ? telugu : english}</dt>
                    <dd className="font-bold text-slate-800 break-words">{String(preview[key] || "—")}</dd>
                  </div>
                ))}
              </dl>
              <p className="text-[10px] text-slate-500">
                {T("ఫోటో కనిపించడం మీ గోప్యతా సెట్టింగ్స్‌పై ఆధారపడి ఉంటుంది.", "Whether your photo shows depends on your privacy settings.")}
              </p>
            </>
          ) : (
            <p className="text-xs text-slate-500">{T("ప్రివ్యూ లోడ్ అవుతోంది…", "Loading preview…")}</p>
          )}
        </div>
      </section>
    </div>
  );
}
