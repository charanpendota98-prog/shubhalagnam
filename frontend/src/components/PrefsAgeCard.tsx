"use client";

/**
 * The one preference question asked on the registration success page: the age band.
 *
 * Why it exists: the preferences card used to be a link out to /me. Nothing
 * required it and nothing brought the member back, so 20 of 21 members confirmed
 * nothing and every one of them saw a list nobody chose.
 *
 * Why only age: the matcher has exactly two hard filters, age and community. Age
 * is a number the member consciously picks. Community is a category, and asking
 * for it at registration would reproduce the site's own caste default - that is
 * the member's decision to make on /me, deliberately, not a card they land on
 * after signing up.
 *
 * Why a partial body: save_partner_preferences merges, so posting only the band
 * keeps everything else the member set. Before that merge this card would have
 * wiped it on the first tap.
 */
import Link from "@/components/LocaleLink";
import { useEffect, useState } from "react";
import { Check, Save, Target } from "lucide-react";
import { useLang } from "@/lib/lang";
import { apiDisplayMessage, getCsrfToken, readApiJson } from "@/lib/api";

const AGE_CHOICES = Array.from({ length: 53 }, (_, i) => i + 18);

export default function PrefsAgeCard({ tsap }: { tsap: string }) {

  const { lang } = useLang();
  const te = lang === "te";
  const T = (teText: string, enText: string): string => (te ? teText : enText);
  const [min, setMin] = useState(22);
  const [max, setMax] = useState(32);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  // True until we learn the member set this band themselves. Defaulting to true
  // is the honest side: a fallback band, or a band the generator wrote, is never
  // presented as the member's own answer.
  const [generated, setGenerated] = useState(true);
  const [error, setError] = useState("");

  // Start from the band the server would use for this member (its own age-based
  // default) rather than from a number invented here, so the two cannot drift.
  useEffect(() => {
    let live = true;
    if (!tsap) return;
    (async () => {
      try {
        const r = await fetch(`/api/profile/preferences?tsap_id=${encodeURIComponent(tsap)}`, {
          headers: { Accept: "application/json" },
          credentials: "same-origin",
        });
        if (!r.ok) return;
        const d: any = await readApiJson(r);
        const p = (d && (d.preferences || d)) || {};
        const lo = Number(p.age_min);
        const hi = Number(p.age_max);
        if (live && Number.isFinite(lo) && Number.isFinite(hi) && lo >= 18 && hi >= lo) {
          setMin(lo);
          setMax(hi);
        }
        if (live) setGenerated(p.age_confirmed !== true);
      } catch {
        // The visible starting band is still a usable answer; the member can change it.
      }
    })();
    return () => {
      live = false;
    };
  }, [tsap]);

  const save = async () => {
    if (busy || saved) return;
    setBusy(true);
    setError("");
    try {
      const csrf = getCsrfToken();
      const r = await fetch("/api/profile/preferences", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
          ...(csrf ? { "X-CSRF-Token": csrf } : {}),
        },
        body: JSON.stringify({ tsap_id: tsap, age_min: min, age_max: max, age_confirmed: true }),
      });
      if (!r.ok) {
        const d = await readApiJson(r).catch(() => null);
        throw new Error(
          apiDisplayMessage(d, te) || T("సేవ్ కాలేదు — మళ్లీ ప్రయత్నించండి", "Could not save. Please try again."),
        );
      }
      setSaved(true);
      setGenerated(false);
    } catch (e: any) {
      setError(e?.message || T("సేవ్ కాలేదు — మళ్లీ ప్రయత్నించండి", "Could not save. Please try again."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="bg-gradient-to-r from-[#7A0C2E] to-[#be123c] rounded-2xl p-4 text-white space-y-2 shadow-md">
      <div className="flex items-center gap-2">
        <Target aria-hidden="true" className="mv-registration-result-icon" />
        <span className="font-black text-sm">{T("మీకు ఎలాంటి సంబంధం కావాలి?", "Set your partner preferences")}</span>
      </div>
      <p className="text-[11px] text-amber-100">
        {T(
          "ఈ సమాధానం మీకు ఎవరు కనిపిస్తారో నిర్ణయిస్తుంది — తర్వాత మిగతా వివరాలు కూడా చేర్చుకోవచ్చు.",
          "This answer decides who appears in your matches. You can add the rest later.",
        )}
      </p>
      {generated && !saved && (
        <p className="text-[11px] font-bold text-white">
          {T("ఈ వయస్సు మేము మీ వయస్సు ఆధారంగా పెట్టాము. తప్పు అనిపిస్తే మార్చుకోండి.", "We set this from your age. Change it if it is wrong.")}
        </p>
      )}
      {saved ? (
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-xl bg-white/15 px-3 py-2 text-xs font-bold">
            <Check aria-hidden="true" className="mv-registration-result-icon" />
            {T(`${min}–${max} సంవత్సరాలు సేవ్ అయ్యాయి`, `Saved: ${min}–${max} years`)}
          </span>
          <Link href="/me" className="inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-white px-4 py-2 text-xs font-black text-[#7A0C2E] shadow hover:bg-amber-100">
            <span>{T("మిగతా ప్రాధాన్యతలు →", "More preferences →")}</span>
          </Link>
        </div>
      ) : (
        <div className="space-y-2">
          <div className="flex flex-wrap items-end gap-2">
            <label className="flex flex-col gap-1 text-[11px] font-bold">
              {T("వయస్సు నుండి", "Age from")}
              <select
                value={min}
                onChange={(e) => {
                  const next = Number(e.target.value);
                  setMin(next);
                  if (next > max) setMax(next);
                }}
                className="min-h-11 rounded-xl border border-white/40 bg-white px-3 py-2 text-sm font-bold text-slate-900"
              >
                {AGE_CHOICES.map((age) => (
                  <option key={age} value={age}>{age}</option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-[11px] font-bold">
              {T("వరకు", "to")}
              <select
                value={max}
                onChange={(e) => {
                  const next = Number(e.target.value);
                  setMax(next);
                  if (next < min) setMin(next);
                }}
                className="min-h-11 rounded-xl border border-white/40 bg-white px-3 py-2 text-sm font-bold text-slate-900"
              >
                {AGE_CHOICES.map((age) => (
                  <option key={age} value={age}>{age}</option>
                ))}
              </select>
            </label>
            <button
              type="button"
              onClick={save}
              disabled={busy}
              className="inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-white px-4 py-2 text-xs font-black text-[#7A0C2E] shadow transition hover:bg-amber-100 disabled:opacity-60"
            >
              <Save aria-hidden="true" className="mv-registration-result-icon" />
              <span>{busy ? T("సేవ్ అవుతోంది…", "Saving…") : T("సేవ్ చేయండి", "Save")}</span>
            </button>
          </div>
          {error && (
            <p role="alert" className="text-[11px] font-bold text-white">
              {error}
            </p>
          )}
          <p className="text-[11px] text-amber-100">
            {T("సమాజం, విద్య, జిల్లాలు కావాలంటే ", "Communities, education and districts: ")}
            <Link href="/me" className="font-black underline">
              {T("ఇక్కడ ఎంచుకోండి", "choose them here")}
            </Link>
          </p>
        </div>
      )}
    </div>
  );
}
