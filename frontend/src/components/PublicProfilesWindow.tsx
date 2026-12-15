"use client";

/**
 * The logged-out profile window.
 *
 * Shows a visitor who has not signed in a small set of real member profiles — but
 * only ones the server says are BOTH approved and consented to public preview
 * (`/api/public/window`, gated by PUBLIC_WINDOW_ENABLED). The component never
 * decides who is visible: it renders what the server returns and nothing else.
 *
 * Three states:
 *   • server flag off  -> renders nothing at all, so the live page is unchanged
 *   • flag on, no rows -> an honest empty state that still tells a visitor what
 *                         the site is, with the locked-contact treatment and a
 *                         sign-up prompt. Never a sample profile, never a count.
 *   • flag on, rows    -> the cards, each with one action: register free.
 */
import { useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import Reveal from "@/components/Reveal";
import SectionHeading from "@/components/SectionHeading";
import { apiGet } from "@/lib/api";
import { useDuo } from "@/lib/duo";
import { useLang } from "@/lib/lang";
import { Lock, LogIn, UserPlus } from "lucide-react";
import PublicProfileTeaser, { type PublicTeaser } from "@/components/PublicProfileTeaser";

type WindowResponse = {
  enabled?: boolean;
  profiles?: PublicTeaser[];
};

const WINDOW_LIMIT = 8;

export default function PublicProfilesWindow() {
  const duo = useDuo();
  const { lang } = useLang();
  const te = lang === "te";
  const [rows, setRows] = useState<PublicTeaser[]>([]);
  const [enabled, setEnabled] = useState(false);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");

  useEffect(() => {
    let mounted = true;
    void apiGet<WindowResponse>(`/api/public/window?limit=${WINDOW_LIMIT}`)
      .then(({ ok, data }) => {
        if (!mounted) return;
        if (!ok || !data) {
          setState("error");
          return;
        }
        setEnabled(data.enabled === true);
        setRows(Array.isArray(data.profiles) ? data.profiles : []);
        setState("ready");
      })
      .catch(() => { if (mounted) setState("error"); });
    return () => { mounted = false; };
  }, []);

  // Off means off: no section, no heading, no placeholder.
  if (state === "loading" || state === "error" || !enabled) return null;

  const cta = (
    <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
      <Link
        href="/register"
        className="inline-flex min-h-12 items-center gap-2 rounded-full gold-gradient px-6 py-3 text-sm font-black text-maroon shadow-gold transition hover:brightness-105"
      >
        <UserPlus aria-hidden="true" className="h-4 w-4" />
        {duo("Register free", "ఉచితంగా రిజిస్టర్")}
      </Link>
      <Link
        href="/login"
        className="inline-flex min-h-12 items-center gap-2 rounded-full border border-[#7A0C2E]/25 bg-white px-6 py-3 text-sm font-bold text-[#7A0C2E]"
      >
        <LogIn aria-hidden="true" className="h-4 w-4" />
        {duo("Member login", "సభ్యుల లాగిన్")}
      </Link>
    </div>
  );

  return (
    <section
      className="mx-auto max-w-7xl px-4 py-8"
      aria-label={duo("Approved member profiles", "ఆమోదించిన సభ్యుల ప్రొఫైళ్లు")}
      data-testid="public-profiles-window"
    >
      <Reveal>
        <SectionHeading
          eyebrow={duo("Real profiles, reviewed", "రివ్యూ చేసిన నిజమైన ప్రొఫైల్స్")}
          title={duo("Who is on Manavivaha right now", "ఇప్పుడు మన వివాహలో ఎవరు ఉన్నారు")}
          subtitle={duo(
            "Every profile here belongs to a member who chose to appear, and was approved after our review. Only age, marital status and district are public. Name, community, education and photo are locked until free registration. Contact details are different: they appear only when the profile owner accepts your interest request, never because you registered. Nothing can be sent or shown without an account. Every profile is reviewed before it appears, and we never fill this space with sample or invented profiles.",
            "ఇక్కడ కనిపించే ప్రొఫైల్స్ అన్నీ సభ్యులు తామే ఒప్పుకున్నవి, మా రివ్యూ తర్వాత ఆమోదించినవి. వయస్సు, వైవాహిక స్థితి, జిల్లా మాత్రమే అందరికీ కనిపిస్తాయి. పేరు, కులం, చదువు, ఫోటో ఉచిత నమోదు తర్వాతే. సంప్రదింపు వివరాలు వేరు: మీరు పంపిన ఆసక్తి రిక్వెస్ట్‌ను ప్రొఫైల్ యజమాని అంగీకరించినప్పుడే అవి కనిపిస్తాయి, నమోదు చేసుకున్నంత మాత్రాన కాదు. ఫోన్ నంబర్ అంతకు ముందు ఎవరికీ కనిపించదు. ఖాతా లేకుండా ఏదీ పంపలేరు, చూపించబడదు. ప్రతి ప్రొఫైల్ రివ్యూ తర్వాతే కనిపిస్తుంది. ఈ చోటు నింపడానికి నమూనా లేదా కల్పిత ప్రొఫైల్స్ చూపించము.",
          )}
          telugu
        />
      </Reveal>

      {rows.length > 0 ? (
        <>
          <ul className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
            {rows.map((row, index) => (
              <li key={`${row.gender || "p"}-${row.district || ""}-${index}`} className="min-w-0">
                <PublicProfileTeaser
                  row={row}
                  te={te}
                  footer={(
                    <Link
                      href="/register"
                      className="mt-auto inline-flex min-h-9 items-center justify-center rounded-full bg-[#7A0C2E] px-3 py-1 text-[11px] font-bold text-white"
                    >
                      {duo("See full profile", "పూర్తి ప్రొఫైల్")}
                    </Link>
                  )}
                />
              </li>
            ))}
          </ul>
          {cta}
        </>
      ) : (
        <div className="mt-6 overflow-hidden rounded-3xl border border-[#B8860B]/30 bg-gradient-to-br from-[#FFF8E7] to-white shadow-sm">
          <div className="grid gap-6 p-6 sm:p-8 md:grid-cols-[1.4fr_1fr] md:items-center">
            <div className="min-w-0">
              <h3 className={`text-lg font-extrabold text-[#7A0C2E] ${te ? "telugu" : ""}`}>
                {duo("No public profiles yet", "ఇంకా పబ్లిక్ ప్రొఫైళ్లు లేవు")}
              </h3>
              <p className={`mt-2 max-w-2xl text-sm leading-relaxed text-slate-700 ${te ? "telugu" : ""}`}>
                {duo(
                  "Manavivaha is a Telugu matrimony service for Hindu, Muslim and Christian families in Telangana and Andhra Pradesh. Registration is free, and a profile appears here only after the member consents and our review is complete. We do not fill this space with sample or invented profiles.",
                  "మన వివాహ హిందూ, ముస్లిం, క్రిస్టియన్ తెలుగు కుటుంబాల కోసం తెలంగాణ, ఆంధ్రప్రదేశ‌లో నడిచే మ్యాట్రిమోనీ సేవ. నమోదు ఉచితం; సభ్యుడు ఒప్పుకుని, మా రివ్యూ పూర్తయిన తర్వాతే ప్రొఫైల్ ఇక్కడ కనిపిస్తుంది. ఈ చోటు నింపడానికి నమూనా లేదా కల్పిత ప్రొఫైల్స్ చూపించము.",
                )}
              </p>
              {cta}
            </div>
            <div className="rounded-2xl border border-[#7A0C2E]/12 bg-white p-4" aria-hidden="true">
              <div className="flex items-center gap-2 text-[11px] font-bold uppercase tracking-[0.12em] text-[#8a5a1e]">
                <Lock className="h-3.5 w-3.5" />
                {duo("Contact details stay protected", "సంప్రదింపు వివరాలు సురక్షితం")}
              </div>
              <ul className="mt-3 space-y-2 text-[12px] leading-relaxed text-slate-600">
                <li className="flex gap-2"><span aria-hidden="true">•</span>{duo("No phone number is shown to anyone before the profile owner accepts.", "ప్రొఫైల్ యజమాని అంగీకరించే వరకు ఫోన్ నంబర్ ఎవరికీ కనిపించదు.")}</li>
                <li className="flex gap-2"><span aria-hidden="true">•</span>{duo("Messaging and interest open only after you create an account.", "ఖాతా పెట్టాకే సందేశం పంపొచ్చు, ఆసక్తి తెలపొచ్చు.")}</li>
                <li className="flex gap-2"><span aria-hidden="true">•</span>{duo("Every profile is reviewed before it can appear.", "ప్రతి ప్రొఫైల్ రివ్యూ తర్వాతే కనిపిస్తుంది.")}</li>
              </ul>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
