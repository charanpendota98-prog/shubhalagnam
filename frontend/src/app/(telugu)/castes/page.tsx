import DirectoryPage from "./directory";
import {translateMetadata} from "@/lib/locale-metadata";
/**
 * /castes — selected community hubs with links to available channels and matches.
 * The directory is not an exhaustive or official community classification.
 */
import type { Metadata } from "next";
/* The hub list the directory renders lives in seo-pages; telugu-data exports a
   different, longer CASTES (registration names), and counting that minted pages
   with nothing on them. */
import { CASTES } from "@/lib/seo-pages";
import { CASTES_PAGE_SIZE, paginate } from "@/lib/pagination";
import { getLocalizedPageMetadata } from "@/lib/metadata-i18n";



export const metadata: Metadata = translateMetadata({
  title: "Telugu Community Matrimony Directory | Mana Vivaha",
  description:
    "Browse selected Telugu community matrimony hubs, available profiles and listed channels. Community labels are not exhaustive; మీరే రాసుకున్న names are supported during registration. Mana Vivaha (మన వివాహ).",
  keywords: ["caste wise matrimony", "telugu caste matrimony", "reddy matrimony", "kamma matrimony",
             "mala matrimony", "madiga matrimony", "lambada matrimony", "tsap matrimony"],
  alternates: { canonical: "https://manavivaha.in/castes" },
},"/castes","te");

/* The URL pages the hub directory (the indexed default view). The registration
   options list pages in place, so it does not mint addresses. */
export const castesPageCount = () => paginate(CASTES, 1, CASTES_PAGE_SIZE).totalPages;

/** Derived from the one hub title, so a change there reaches every page. */
export function castesPageTitle(page: number, lang: "te" | "en"): string {
  const full = getLocalizedPageMetadata("/castes", lang)?.title
    || (lang === "te" ? "తెలుగు సమాజాల మ్యాట్రిమోనీ డైరెక్టరీ" : "Telugu Community Matrimony Directory");
  const hub = full.split(" | ")[0];
  return page <= 1 ? full : `${hub} — ${lang === "te" ? `పేజీ ${page}` : `Page ${page}`}`;
}

export function castesPageDescription(page: number, lang: "te" | "en"): string {
  const slice = paginate(CASTES, page, CASTES_PAGE_SIZE);
  const from = (slice.page - 1) * slice.perPage + 1;
  const to = from + slice.items.length - 1;
  return lang === "te"
    ? `తెలుగు సమాజాల డైరెక్టరీలో ${slice.total} సమాజాల్లో ${from}–${to} వరకు, వధువు / వరుడు హబ్ లింకులతో.`
    : `Communities in the Telugu matrimony directory: ${from}–${to} of ${slice.total}, with bride and groom hub links.`;
}

export default function CastesHubPage() {
  return <DirectoryPage lang="te" />;
}
