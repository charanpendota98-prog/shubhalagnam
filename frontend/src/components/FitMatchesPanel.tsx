"use client";
/**
 * Matching v3 PR4b: opt-in "Your preferences" list. Flag-gated (NEXT_PUBLIC_MATCH_FIT_UI_ENABLED=1),
 * owner-only. Newest is the default; Best fit is a choice the member makes.
 * No score is calculated. Telugu strings are drafts: NEEDS_TELUGU_REVIEW.
 */
import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import Link from "@/components/LocaleLink";
import FitChoicesPanel from "@/components/FitChoicesPanel";
import ListStatusAnnouncer from "@/components/ListStatusAnnouncer";
import { apiGet } from "@/lib/api";
import { firstName } from "@/lib/names";
import { useLang } from "@/lib/lang";
import { FIT_COPY, FIT_INITIAL, fitPanelReducer, fitRowView, hiddenCounterLine, sortParam } from "@/lib/match-fit-copy.mjs";

type Row = Record<string, any>;

export default function FitMatchesPanel() {
  const { lang } = useLang();
  const te = lang === "te";
  const copy = te ? FIT_COPY.te : FIT_COPY.en;
  const l = te ? "te" : "en";
  const [myId, setMyId] = useState("");
  const [st, dispatch] = useReducer(fitPanelReducer as (s: any, a: any) => any, FIT_INITIAL as any);
  const seqRef = useRef(0);
  const choice = st.choice as "newest" | "best_fit";
  const rows = st.rows as Row[];
  const hidden = st.hidden;
  const state = st.status as "idle" | "loading" | "error";

  useEffect(() => {
    try { setMyId(localStorage.getItem("tsap_id") || ""); } catch { /* ignore */ }
  }, []);

  const load = useCallback(async (id: string, pick: "newest" | "best_fit") => {
    const seq = ++seqRef.current;
    dispatch({ type: "start", seq, choice: pick });
    const sort = sortParam(pick);
    const q = `/api/matches/partner-preferred?tsap_id=${encodeURIComponent(id)}&limit=20${sort ? `&sort=${sort}` : ""}`;
    try {
      const { ok, data } = await apiGet<Row>(q);
      dispatch(ok ? { type: "done", seq, choice: pick, data } : { type: "error", seq, choice: pick });
    } catch {
      dispatch({ type: "error", seq, choice: pick });
    }
  }, []);

  useEffect(() => { if (myId) void load(myId, "newest"); }, [myId, load]);

  if (!myId) return null;
  const hiddenLine = choice === "best_fit" ? hiddenCounterLine(hidden, l) : "";
  return (
    <section aria-label={te ? "మీ ప్రాధాన్యతల లిస్ట్" : "Your preferences list"} className="mb-4 rounded-2xl border border-gold/30 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-[14px] font-bold text-maroon">{te ? "మీ ప్రాధాన్యతల ప్రకారం" : "By your preferences"}</h2>
        <div role="group" aria-label={te ? "క్రమం" : "Order"} className="flex gap-1.5 text-[12px] font-bold">
          {(["newest", "best_fit"] as const).map((k) => (
            <button key={k} type="button" aria-pressed={choice === k} onClick={() => { if (myId && k !== choice) void load(myId, k); }}
              className={`rounded-full border px-3 py-1.5 ${choice === k ? "bg-maroon text-white" : "bg-white text-slate-800"}`}>
              {k === "newest" ? copy.sortNewest : copy.sortBestFit}
            </button>
          ))}
        </div>
      </div>
      {/* One region for the list read, above the loading/error/rows branches so
          it survives the transition. The loading line below used to carry
          role="status" and unmount with the spinner, so a screen reader user
          heard "Loading…" and then nothing when the rows arrived. */}
      <ListStatusAnnouncer
        testId="status-fit-matches"
        state={st.seq === 0 ? "idle" : state === "loading" ? "loading" : state === "error" ? "error" : "ready"}
        loading={te ? "మీ ప్రాధాన్యతల జాబితా లోడ్ అవుతోంది." : "Loading your preference matches."}
        loaded={rows.length === 0
          ? (te ? "జాబితా లోడ్ అయింది. ఇప్పుడు సరిపోలే ప్రొఫైల్స్ లేవు." : "Preference matches loaded. There are none right now.")
          : (te ? `జాబితా లోడ్ అయింది: ${rows.length}.` : `Preference matches loaded: ${rows.length}.`)}
      />
      <FitChoicesPanel myId={myId} onSaved={() => void load(myId, choice)} />
      <p className="mt-1 text-[11px] text-slate-600">
        {te ? "ఇది మీరు నిర్ధారించిన ఎంపికలతో పోల్చిన లెక్క మాత్రమే, అంచనా కాదు." : "This only compares the choices you confirmed. It is not a prediction."}
      </p>
      {choice === "best_fit" && !st.fitAvailable ? <p className="mt-2 text-[12px] text-slate-700" role="status">{copy.unavailable}</p> : null}
      {hiddenLine ? <p className="mt-2 text-[12px] font-bold text-slate-800">{hiddenLine}</p> : null}
      {state === "loading" ? <p className="mt-3 text-[12px] text-slate-600">{te ? "లోడ్ అవుతోంది…" : "Loading…"}</p> : null}
      {state === "error" ? (
        <p className="mt-3 text-[12px] text-slate-700" role="alert">
          {te ? "లిస్ట్ లోడ్ కాలేదు." : "Could not load the list."}{" "}
          <button type="button" className="font-bold underline" onClick={() => void load(myId, choice)}>{te ? "మళ్లీ ప్రయత్నించండి" : "Try again"}</button>
        </p>
      ) : null}
      <ul className="mt-3 space-y-2">
        {rows.map((r, idx) => {
          const v = fitRowView(r, choice, st.fitAvailable, l);
          return (
            <li key={`${String(r.tsap_id)}-${idx}`} className="rounded-xl border border-gold/25 p-3">
              <Link href={v.href} className="block">
                <p className="truncate text-[13px] font-bold">{firstName(r.full_name) === "—" ? r.tsap_id : firstName(r.full_name)}{r.age ? ` • ${r.age}y` : ""}</p>
                <p className="truncate text-[11px] text-gray-600">{[r.caste, r.district].filter(Boolean).join(" • ")}</p>
              </Link>
              {v.line ? <p className="mt-1 text-[12px] font-bold text-maroon">{v.line}</p> : null}
              {v.why ? (
                <details className="mt-1 text-[12px]">
                  <summary className="cursor-pointer font-bold underline">{v.why.title}</summary>
                  {v.why.percentLine ? <p className="mt-1">{v.why.percentLine}</p> : null}
                  <ul className="mt-1 space-y-0.5">
                    {v.why.rows.map((x: { key: string; text: string }) => <li key={x.key}>{x.text}</li>)}
                  </ul>
                </details>
              ) : null}
              {v.note ? <p className="mt-1 text-[11px] text-slate-600">{v.note}</p> : null}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
