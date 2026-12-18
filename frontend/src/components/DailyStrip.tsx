"use client";

import { readApiJson } from "@/lib/api";
/** Public strip for admin-curated featured profiles, not compatibility matches. */
import { useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import PublicProfileTeaser, { type PublicTeaser } from "@/components/PublicProfileTeaser";

type Row = PublicTeaser & { boosted?: boolean; placement_label?: string };

export default function DailyStrip() {
  const { lang } = useLang();
  const te = lang === "te";
  const [rows, setRows] = useState<Row[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/daily-matches", { signal: controller.signal, cache: "no-store" })
      .then((response) => response.ok ? readApiJson(response) : null)
      .then((data) => {
        if (data?.success && Array.isArray(data.featured_profiles)) setRows(data.featured_profiles);
      })
      .catch(() => {});
    return () => controller.abort();
  }, []);

  if (!rows.length) return null;

  return (
    <section className="mx-auto max-w-7xl px-4 pt-6" aria-labelledby="daily-featured-public-title">
      <div className="rounded-[1.75rem] border border-[#B8860B]/30 bg-gradient-to-br from-[#FFF8E7] to-white p-4 shadow-sm sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <h2 id="daily-featured-public-title" className="telugu text-lg font-extrabold text-[#7A0C2E]">
              {te ? "ఈ రోజు featured profiles" : "Today’s featured profiles"}
            </h2>
            <p className="mt-1 max-w-3xl text-xs leading-relaxed text-gray-600">
              {te
                ? "ఇవి అడ్మిన్ ఎంచుకున్న నిజమైన ప్రొఫైళ్లు; సరిపోతాయా అనే తీర్పు కాదు, గుర్తింపు హామీ కాదు. పేరు, కులం, సంప్రదింపు వివరాలు సభ్యులకే కనిపిస్తాయి. Active paid boost ఉన్న profile కి sponsored ప్రకటన చోటు అని స్పష్టంగా చూపిస్తాం."
                : "Admin-selected real profiles—not compatibility matches or identity checks. Names, communities and contact details are shown to signed-in members only. An active paid boost is disclosed as sponsored placement."}
            </p>
          </div>
          <Link href="/register" className="inline-flex min-h-11 shrink-0 items-center rounded-full border border-[#7A0C2E]/25 bg-white px-4 py-2 text-xs font-bold text-[#7A0C2E]">
            {te ? "ఉచిత రిజిస్టర్" : "Register free"}
          </Link>
        </div>
        <div className="mt-4 flex gap-3 overflow-x-auto pb-2" role="list" aria-label={te ? "ఫీచర్డ్ ప్రొఫైల్స్" : "Featured profiles"}>
          {rows.map((row, index) => (
            <div key={`${row.district || "p"}-${index}`} role="listitem" className="w-[168px] flex-shrink-0">
              <PublicProfileTeaser
                row={row}
                te={te}
                footer={(
                  <span className={`mt-auto inline-flex max-w-full rounded-full px-2 py-1 text-[10px] font-semibold ${row.boosted ? "bg-amber-100 text-amber-900" : "bg-rose-50 text-rose-800"}`}>
                    {row.boosted
                      ? (te ? "స్పాన్సర్డ్ ప్లేస్‌మెంట్" : "Sponsored placement")
                      : (te ? "ఫీచర్డ్" : "Featured")}
                  </span>
                )}
              />
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
