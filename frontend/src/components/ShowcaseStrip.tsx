"use client";

import { apiDisplayMessage, readApiJson } from "@/lib/api";
/**
 * 🎊 WEEKLY SHOWCASE STRIP (WAVE 41) — వారానికి ఒక కులం
 * Public homepage strip: ఈ వారం caste + ఆ caste best profiles. Empty → render avvadu.
 *
 * Rows come from /api/showcase, which answers an anonymous caller with teaser
 * fields only: no name, no community per profile, no contact.
 */
import { useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import PublicProfileTeaser, { type PublicTeaser } from "@/components/PublicProfileTeaser";

type Row = PublicTeaser;

export default function ShowcaseStrip() {
  const { lang } = useLang();
  const te = lang === "te";
  const [caste, setCaste] = useState("");
  const [rows, setRows] = useState<Row[]>([]);

  useEffect(() => {
    fetch("/api/showcase").then((r) => readApiJson(r)).then((d) => {
      if (d?.success && d.count > 0) { setCaste(d.caste || ""); setRows(d.matches || []); }
    }).catch(() => { });
  }, []);

  const displayCaste = te ? caste : apiDisplayMessage({ message_en: caste }, false, "");
  if (!rows.length || (!te && !displayCaste)) return null;

  return (
    <section className="max-w-7xl mx-auto px-4 pt-6">
      <div className="rounded-[1.75rem] border border-[#7A0C2E]/15 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className={`text-lg font-extrabold text-[#7A0C2E] ${te ? "telugu" : ""}`} lang={te ? "te-IN" : "en-IN"}>
            🎊 {te ? `ఈ వారం ${caste} కులస్తుల showcase` : `This week: ${displayCaste} showcase`}
          </h2>
          <span className={`${te ? "telugu" : ""} rounded-full bg-[#7A0C2E]/8 px-3 py-1 text-[11px] font-bold text-[#7A0C2E]`} lang={te ? "te-IN" : "en-IN"}>
            {te ? "వారానికి ఒక కులం — రోజూ కొత్త profiles" : "One caste a week"}
          </span>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-6">
          {rows.slice(0, 6).map((row, index) => (
            <PublicProfileTeaser
              key={`${row.district || "p"}-${index}`}
              row={row}
              te={te}
              footer={(
                <Link href="/register" className="mt-auto inline-flex min-h-9 items-center justify-center rounded-full bg-[#7A0C2E] px-3 py-1 text-[11px] font-bold text-white">
                  {te ? "పూర్తి వివరాలు" : "See full profile"}
                </Link>
              )}
            />
          ))}
        </div>
      </div>
    </section>
  );
}
