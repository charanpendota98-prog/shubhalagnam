"use client";
/**
 * Matching v1: "Confirm your choices".
 *
 * The engine counts a choice only when the member confirms it, and it needs
 * three confirmed choices before it shows "N matched of M". Before this panel
 * only mother tongue and family type could be confirmed, so the count could
 * never appear. This lists every choice the member has already set in
 * partner preferences and lets them confirm each one; the values themselves
 * are edited on the preferences page, not here.
 *
 * Religion first: the Hindu-only choices are rendered only for a Hindu member.
 * Telugu strings are drafts: NEEDS_TELUGU_REVIEW.
 */
import { useCallback, useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import { apiGet, apiPost } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { fitKeyLabel } from "@/lib/match-fit-copy.mjs";
import {
  CHOICE_COPY,
  buildSavePayload,
  choiceRows,
  choiceStateFrom,
  mustHaveAllowed,
  mustHaveStateFrom,
  progressLine,
  setCounted,
  toggleMustHave,
} from "@/lib/match-fit-choices.mjs";

type Row = Record<string, any>;
type ChoiceState = Record<string, { kind: string; values: string[]; counted: boolean }>;
type MustHave = Record<string, boolean>;

export default function FitChoicesPanel({ myId, onSaved }: { myId: string; onSaved?: () => void }) {
  const { lang } = useLang();
  const te = lang === "te";
  const l = te ? "te" : "en";
  const copy = te ? CHOICE_COPY.te : CHOICE_COPY.en;
  const [stored, setStored] = useState<Row | null>(null);
  const [religion, setReligion] = useState("");
  const [state, setState] = useState<ChoiceState>({});
  const [mustHave, setMustHave] = useState<MustHave>({});
  const [open, setOpen] = useState(false);
  const [status, setStatus] = useState<"idle" | "loadFailed" | "saving" | "saved" | "failed">("idle");

  useEffect(() => {
    let alive = true;
    void (async () => {
      try {
        const [prefs, profile] = await Promise.all([
          apiGet<Row>(`/api/profile/preferences?tsap_id=${encodeURIComponent(myId)}`),
          apiGet<Row>(`/api/profile/${encodeURIComponent(myId)}`),
        ]);
        if (!alive) return;
        if (!(prefs.ok && prefs.data?.preferences)) {
          setStatus("loadFailed");
          return;
        }
        const who = profile.ok ? String(profile.data?.profile?.religion ?? profile.data?.religion ?? "") : "";
        setReligion(who);
        setStored(prefs.data.preferences);
        setState(choiceStateFrom(prefs.data.preferences, who) as ChoiceState);
        setMustHave(mustHaveStateFrom(prefs.data.preferences));
      } catch {
        if (alive) setStatus("loadFailed");
      }
    })();
    return () => { alive = false; };
  }, [myId]);

  // Without the stored preferences a save would reset them, so never save blind.
  const canSave = stored !== null && status !== "saving";
  const rows = stored ? choiceRows(state, religion) : [];
  const mustOptions = stored
    ? (["age", "castes", "marital_statuses"] as const).filter((key) => mustHaveAllowed(stored, key))
    : [];

  const save = useCallback(async () => {
    if (!stored) return;
    setStatus("saving");
    try {
      const { ok } = await apiPost<Row>("/api/profile/preferences", buildSavePayload(myId, stored, state, mustHave));
      setStatus(ok ? "saved" : "failed");
      if (ok) onSaved?.();
    } catch {
      setStatus("failed");
    }
  }, [myId, stored, state, mustHave, onSaved]);

  const mustLabel: Record<string, string> = {
    age: copy.mustAge, castes: copy.mustCaste, marital_statuses: copy.mustMarital,
  };

  return (
    <section aria-label={copy.title} className="mt-3 rounded-xl border border-gold/25 p-3">
      <h3 className="text-[13px] font-bold text-maroon">{copy.title}</h3>
      <p className="mt-1 text-[11px] text-slate-600">{copy.help}</p>

      {status === "loadFailed" ? <p role="alert" className="mt-2 text-[12px] text-slate-700">{copy.loadFailed}</p> : null}

      {stored && rows.length === 0 ? (
        <p className="mt-2 text-[12px] text-slate-700">
          {copy.empty}{" "}
          <Link href="/me" className="font-bold underline">{copy.editLink}</Link>
        </p>
      ) : null}

      {rows.length > 0 ? (
        <>
          <button type="button" aria-expanded={open} aria-controls="fit-choice-rows"
            onClick={() => setOpen((v) => !v)}
            className="mt-2 flex w-full flex-col items-start gap-1 rounded-lg border border-slate-200 px-3 py-2 text-left text-[12px] font-bold text-slate-800 sm:flex-row sm:items-center sm:justify-between sm:gap-2">
            <span>{progressLine(state, l)}</span>
            <span className="shrink-0 underline underline-offset-[3px]">{open ? copy.hideChoices : copy.showChoices}</span>
          </button>
          <div id="fit-choice-rows" hidden={!open} className="mt-1 divide-y divide-slate-100">
            {rows.map((key) => {
              const row = state[key];
              const label = fitKeyLabel(key, l);
              return (
                <label key={key} className="flex items-start gap-2 py-1.5 text-[12px]">
                  <input type="checkbox" className="mt-0.5 shrink-0" checked={row.counted} aria-label={copy.countOne(label)}
                    onChange={(e) => setState((s) => setCounted(s, key, e.target.checked) as ChoiceState)} />
                  <span className="min-w-0 sm:flex sm:flex-wrap sm:items-baseline sm:gap-x-2">
                    <span className="block font-bold text-slate-800 sm:shrink-0">{label}</span>
                    <span className="block text-slate-700 sm:min-w-0">{row.values.join(" • ")}</span>
                  </span>
                </label>
              );
            })}
          </div>
        </>
      ) : null}

      {mustOptions.length > 0 ? (
        <fieldset className="mt-3 rounded-lg border border-slate-100 p-2">
          <legend className="px-1 text-[12px] font-bold text-slate-800">{copy.mustTitle}</legend>
          <p className="text-[11px] text-slate-600">{copy.mustHelp}</p>
          {mustOptions.map((key) => (
            <label key={key} className="mt-1.5 flex items-center gap-2 text-[12px]">
              <input type="checkbox" checked={!!mustHave[key]}
                onChange={(e) => setMustHave((m) => toggleMustHave(m, key, e.target.checked))} />
              {mustLabel[key]}
            </label>
          ))}
        </fieldset>
      ) : null}

      <div className="mt-3 flex items-center gap-3">
        <button type="button" disabled={!canSave} onClick={() => void save()}
          className="rounded-full bg-maroon px-4 py-1.5 text-[12px] font-bold text-white disabled:opacity-50">
          {status === "saving" ? copy.saving : copy.save}
        </button>
        <p role="status" className="text-[12px] text-slate-700">
          {status === "saved" ? copy.saved : status === "failed" ? copy.failed : ""}
        </p>
      </div>
    </section>
  );
}
