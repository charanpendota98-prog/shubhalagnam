"use client";

/**
 * The step between "registered" and "submitted for review".
 *
 * Registration creates a draft (review_state draft) and the gate names exactly which of
 * its eight core fields are still empty. Nothing else brings the member back: OTP is not
 * configured, so once this session ends they cannot sign in again. The completion step
 * therefore lives inside registration, in the same page, with their answers intact - it
 * asks only for the fields the response says are missing, and it is the only place that
 * can turn a draft into a submission for the twenty members already in this state.
 *
 * It does not decide whether a profile is good enough: it asks the gate. Saving stores
 * what was typed; submitting calls the gate's own route, and if the gate still refuses,
 * its missing list is what comes back on screen.
 */
import { useState } from "react";
import { apiFetch, apiPost } from "@/lib/api";
import { FAMILY_TYPES, HEIGHTS, MARITAL_STATUS_FILTER_OPTIONS, heightLabel } from "@/lib/telugu-data";

type CoreField = { key: string; en: string; te: string };
type Review = { state?: string; missing?: CoreField[]; missing_count?: number; core_total?: number };

const LONG_FIELDS = new Set(["about_myself", "expectations"]);

// The option sets come from the site's own lists, not from guesses: free text on a
// matching field produces "joint", "Joint" and "joint family", which the matching engine
// cannot compare. FAMILY_TYPES and MARITAL_STATUS_FILTER_OPTIONS are the same values the
// account page and the match filters already use.
const FAMILY_TYPE_LABELS: Record<string, { en: string; te: string }> = {
  Nuclear: { en: "Nuclear family", te: "చిన్న కుటుంబం" },
  Joint: { en: "Joint family", te: "ఉమ్మడి కుటుంబం" },
};

export default function CompletionStep({
  te, tsapId, review, initial, onDone,
}: {
  te: boolean;
  tsapId: string;
  review: Review;
  initial: Record<string, string>;
  onDone: (review: Review) => void;
}) {
  const [missing, setMissing] = useState<CoreField[]>(review.missing || []);
  const [values, setValues] = useState<Record<string, string>>(() => {
    const seed: Record<string, string> = {};
    for (const field of review.missing || []) seed[field.key] = initial[field.key] || "";
    return seed;
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const set = (key: string, value: string) => setValues((current) => ({ ...current, [key]: value }));

  const save = async () => {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const update = await apiPost<{ success?: boolean; detail_en?: string; detail_te?: string }>(
        "/api/profile/update",
        { tsap_id: tsapId, ...values },
      );
      if (!update.ok) {
        setError(update.errorTelugu || (te
          ? "వివరాలు సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి."
          : "Your details could not be saved. Please try again."));
        return;
      }
      const submitted = await apiFetch<{ success?: boolean; review?: Review; review_state?: string }>(
        `/api/profile/${encodeURIComponent(tsapId)}/submit-for-review`,
        { method: "POST" },
      );
      const block = submitted.data?.review;
      if (submitted.ok && (block?.state === "submitted" || submitted.data?.review_state === "submitted")) {
        onDone(block || { state: "submitted", missing: [] });
        return;
      }
      // The gate refused: show the fields it still names rather than a generic failure.
      if (block?.missing?.length) setMissing(block.missing);
      setError(te
        ? "ఇంకా కొన్ని వివరాలు మిగిలి ఉన్నాయి. పైన చూపినవి నింపి మళ్లీ ప్రయత్నించండి."
        : "A few details are still missing. Fill the ones shown above and try again.");
    } catch {
      setError(te
        ? "నెట్‌వర్క్ సమస్య. మీ వివరాలు ఇక్కడే ఉన్నాయి; మళ్లీ ప్రయత్నించండి."
        : "A network error occurred. Your answers are kept here; please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="mx-auto max-w-2xl space-y-4 rounded-3xl border border-gold/40 bg-white p-5 shadow-2xl sm:p-7"
      aria-labelledby="completion-title">
      <h1 id="completion-title" className="text-lg font-black text-maroon sm:text-xl">
        {te ? "మీ ప్రొఫైల్ సేవ్ అయింది. ఇంకా కొన్ని వివరాలు కావాలి." : "Your profile is saved. A few details are still needed."}
      </h1>
      <p className="text-sm text-slate-700">
        {te
          ? "ఈ వివరాలు లేకుండా మీ ప్రొఫైల్‌ను రివ్యూకి పంపలేము. నింపిన తర్వాత పంపండి — ఆమోదం వచ్చే వరకు అది ప్రచురించబడదు."
          : "Your profile cannot be sent for review without these. Fill them and send it - it will not be published until it is approved."}
      </p>
      <p className="font-mono text-[11px] text-slate-500">{tsapId}</p>

      <div className="space-y-3">
        {missing.map((field) => {
          const label = te ? field.te : field.en;
          const id = `complete-${field.key}`;
          return (
            <div key={field.key}>
              <label htmlFor={id} className="mb-1 block text-xs font-bold text-slate-800">{label}</label>
              {LONG_FIELDS.has(field.key) ? (
                <textarea id={id} value={values[field.key] || ""} onChange={(event) => set(field.key, event.target.value)}
                  rows={3} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
              ) : field.key === "marital_status" ? (
                <select id={id} value={values[field.key] || ""} onChange={(event) => set(field.key, event.target.value)}
                  className="min-h-11 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm">
                  <option value="">{te ? "ఎంచుకోండి" : "Select"}</option>
                  {MARITAL_STATUS_FILTER_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>{te ? option.te : option.en}</option>
                  ))}
                </select>
              ) : field.key === "family_type" ? (
                <select id={id} value={values[field.key] || ""} onChange={(event) => set(field.key, event.target.value)}
                  className="min-h-11 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm">
                  <option value="">{te ? "ఎంచుకోండి" : "Select"}</option>
                  {FAMILY_TYPES.map((value) => (
                    <option key={value} value={value}>{te ? (FAMILY_TYPE_LABELS[value]?.te || value) : (FAMILY_TYPE_LABELS[value]?.en || value)}</option>
                  ))}
                </select>
              ) : field.key === "height" ? (
                <select id={id} value={values[field.key] || ""} onChange={(event) => set(field.key, event.target.value)}
                  className="min-h-11 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm">
                  <option value="">{te ? "ఎంచుకోండి" : "Select"}</option>
                  {HEIGHTS.map((value) => <option key={value} value={value}>{heightLabel(value, te)}</option>)}
                </select>
              ) : (
                <input id={id} value={values[field.key] || ""} onChange={(event) => set(field.key, event.target.value)}
                  className="min-h-11 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
              )}
            </div>
          );
        })}
      </div>

      {error ? <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-900">{error}</p> : null}

      <button type="button" onClick={() => void save()} disabled={busy}
        className="min-h-11 w-full rounded-xl bg-maroon px-4 py-2 font-bold text-white disabled:opacity-50">
        {busy
          ? (te ? "పంపుతోంది…" : "Sending…")
          : (te ? "వివరాలు సేవ్ చేసి రివ్యూకి పంపండి" : "Save these details and send for review")}
      </button>
    </section>
  );
}
