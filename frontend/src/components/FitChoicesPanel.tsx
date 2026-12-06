"use client";
/**
 * Matching v3 PR6: owner-only rows to set and confirm "mother tongue" and
 * "family type". Mounted inside FitMatchesPanel, so it exists only behind
 * NEXT_PUBLIC_MATCH_FIT_UI_ENABLED=1. Neither row is Hindu-only. Telugu
 * strings are drafts: NEEDS_TELUGU_REVIEW.
 */
import { useEffect, useState } from "react";
import { apiGet, apiPost } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { FAMILY_TYPES, MOTHER_TONGUES } from "@/lib/telugu-data";
import { fitKeyLabel } from "@/lib/match-fit-copy.mjs";
import { CHOICE_COPY, CHOICE_KEYS, buildSavePayload, choiceStateFrom, setAny, setCounted, toggleOption } from "@/lib/match-fit-choices.mjs";

type Row = Record<string, any>;
type ChoiceState = Record<string, { values: string[]; counted: boolean }>;
const OPTIONS: Record<string, readonly string[]> = { mother_tongues: MOTHER_TONGUES, family_types: FAMILY_TYPES };

export default function FitChoicesPanel({ myId, onSaved }: { myId: string; onSaved?: () => void }) {
  const { lang } = useLang();
  const te = lang === "te";
  const l = te ? "te" : "en";
  const copy = te ? CHOICE_COPY.te : CHOICE_COPY.en;
  const [stored, setStored] = useState<Row | null>(null);
  const [state, setState] = useState<ChoiceState>(() => choiceStateFrom(null) as ChoiceState);
  const [status, setStatus] = useState<"idle" | "loadFailed" | "saving" | "saved" | "failed">("idle");

  useEffect(() => {
    let alive = true;
    void (async () => {
      try {
        const { ok, data } = await apiGet<Row>(`/api/profile/preferences?tsap_id=${encodeURIComponent(myId)}`);
        if (!alive) return;
        if (ok && data?.preferences) {
          setStored(data.preferences);
          setState(choiceStateFrom(data.preferences) as ChoiceState);
        } else {
          setStatus("loadFailed");
        }
      } catch {
        if (alive) setStatus("loadFailed");
      }
    })();
    return () => { alive = false; };
  }, [myId]);

  // Without the stored preferences a save would reset them, so never save blind.
  const canSave = stored !== null && status !== "saving";

  async function save() {
    if (!stored) return;
    setStatus("saving");
    try {
      const { ok } = await apiPost<Row>("/api/profile/preferences", buildSavePayload(myId, stored, state));
      setStatus(ok ? "saved" : "failed");
      if (ok) onSaved?.();
    } catch {
      setStatus("failed");
    }
  }

  return (
    <section aria-label={copy.title} className="mt-3 rounded-xl border border-gold/25 p-3">
      <h3 className="text-[13px] font-bold text-maroon">{copy.title}</h3>
      <p className="mt-1 text-[11px] text-slate-600">{copy.help}</p>
      {CHOICE_KEYS.map((key: string) => {
        const row = state[key];
        const label = fitKeyLabel(key, l);
        return (
          <fieldset key={key} className="mt-2">
            <legend className="text-[12px] font-bold text-slate-800">{label}</legend>
            <div className="mt-1 flex flex-wrap gap-1.5">
              <button type="button" aria-pressed={row.values.length === 0} onClick={() => setState((s) => setAny(s, key) as ChoiceState)}
                className={`rounded-full border px-3 py-1.5 text-[12px] font-bold ${row.values.length === 0 ? "bg-maroon text-white" : "bg-white text-slate-800"}`}>
                {copy.any}
              </button>
              {OPTIONS[key].map((opt) => (
                <button key={opt} type="button" aria-pressed={row.values.includes(opt)} onClick={() => setState((s) => toggleOption(s, key, opt) as ChoiceState)}
                  className={`rounded-full border px-3 py-1.5 text-[12px] font-bold ${row.values.includes(opt) ? "bg-maroon text-white" : "bg-white text-slate-800"}`}>
                  {opt}
                </button>
              ))}
            </div>
            <label className="mt-1.5 flex items-center gap-2 text-[12px]">
              <input type="checkbox" checked={row.counted} disabled={row.values.length === 0}
                onChange={(e) => setState((s) => setCounted(s, key, e.target.checked) as ChoiceState)} />
              {copy.count}
            </label>
          </fieldset>
        );
      })}
      <div className="mt-3 flex items-center gap-3">
        <button type="button" disabled={!canSave} onClick={() => void save()}
          className="rounded-full bg-maroon px-4 py-1.5 text-[12px] font-bold text-white disabled:opacity-50">
          {status === "saving" ? copy.saving : copy.save}
        </button>
        <p role="status" className="text-[12px] text-slate-700">
          {status === "saved" ? copy.saved : status === "failed" ? copy.failed : status === "loadFailed" ? copy.loadFailed : ""}
        </p>
      </div>
    </section>
  );
}
