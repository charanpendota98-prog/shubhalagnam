import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import DistrictsPageClient from "./page-client";
import Breadcrumbs, { type Crumb } from "@/components/Breadcrumbs";
import FaqBlock from "@/components/FaqBlock";
import { buildPageSeo } from "@/lib/page-seo";
import { AP_DISTRICTS, TS_DISTRICTS } from "@/lib/telugu-data";
import { getLocalizedPageMetadata } from "@/lib/metadata-i18n";
import { DIRECTORY_PAGE_SIZE, paginate } from "@/lib/pagination";
import { OTHER_LOCATIONS, TS_DISTRICTS_DETAILED, AP_DISTRICTS_DETAILED } from "@/lib/telugu-data";

export const metadata: Metadata = translateMetadata({
  title: "District-wise Matrimony Directory",
  description: "Browse member-submitted matrimony profiles by district across Telangana and Andhra Pradesh.",
  alternates: { canonical: "https://manavivaha.in/districts" },
},"/districts","te");

const TRAIL: Crumb[] = [
  { en: "Home", te: "హోమ్", href: "/" },
  { en: "Districts", te: "జిల్లాలు", href: "/districts"  },
];

const SEO = buildPageSeo({ key: "districts", path: "/districts", trail: TRAIL, vars: { districtCount: TS_DISTRICTS.length + AP_DISTRICTS.length } });

const ALL_DISTRICTS = [...TS_DISTRICTS_DETAILED, ...AP_DISTRICTS_DETAILED, ...OTHER_LOCATIONS];
export const districtPageCount = () => paginate(ALL_DISTRICTS, 1, DIRECTORY_PAGE_SIZE).totalPages;

/** Derived from the one hub title, so a change there reaches every page. */
export function districtsPageTitle(page: number, lang: "te" | "en"): string {
  const full = getLocalizedPageMetadata("/districts", lang)?.title
    || (lang === "te" ? "జిల్లాల వారీగా మ్యాట్రిమోనీ" : "District-wise Matrimony Directory");
  const hub = full.split(" | ")[0];
  return page <= 1 ? full : `${hub} — ${lang === "te" ? `పేజీ ${page}` : `Page ${page}`}`;
}

export function districtsPageDescription(page: number, lang: "te" | "en"): string {
  const slice = paginate(ALL_DISTRICTS, page, DIRECTORY_PAGE_SIZE);
  const from = (slice.page - 1) * slice.perPage + 1;
  const to = from + slice.items.length - 1;
  return lang === "te"
    ? `తెలంగాణ, ఆంధ్రప్రదేశ్ జిల్లాల వారీగా ${slice.total} ప్రాంతాల్లో ${from}–${to} వరకు.`
    : `Districts across Telangana and Andhra Pradesh: ${from}–${to} of ${slice.total}.`;
}

export default function DistrictsPage() {
  return (
    <>
      {/* Structured data mirrors the questions rendered below. */}
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: SEO.faqJsonLd }} />
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: SEO.crumbJsonLd }} />
      <Breadcrumbs trail={TRAIL} />
      <DistrictsPageClient />
      <FaqBlock itemsEn={SEO.faqEn} itemsTe={SEO.faqTe} />
    </>
  );
}
