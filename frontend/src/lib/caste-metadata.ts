import type { Metadata } from "next";
import { buildSlug, parseSlug } from "./seo-pages";
import { SITE_CONFIG } from "./site-config";

type MetadataLang = "te" | "en";

/**
 * Copy for one community landing page in one language.
 *
 * Both routes call this. Before, the English route copied the Telugu route's
 * title and description verbatim. Give each route its own localized copy.
 */
export function buildCasteMetadata(slug: string, lang: MetadataLang, indexable = false): Metadata {
  const parsed = parseSlug(slug);
  if (!parsed) return { title: "Caste Matrimony Channels" };
  const { caste, role, district } = parsed;
  const placeEn = district
    ? district.name
    : "Telangana & Andhra Pradesh";
  const placeTe = district ? district.name : "తెలంగాణ & ఆంధ్రప్రదేశ్";
  const roleEn = role === "bride" ? "Bride" : "Groom";
  const roleTe = role === "bride" ? "వధువు" : "వరుడు";
  const title = lang === "te"
    ? `${caste.name} ${roleTe} మ్యాట్రిమోనీ | ${placeTe}`
    : `${caste.name} ${roleEn} Matrimony | ${placeEn}`;
  const description = lang === "te"
    ? `${caste.name} ${roleTe} ప్రొఫైల్స్ | ${placeTe}. మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం. ప్లాన్ ధరలు /pricing లో ఉన్నాయి.`
    : `${caste.name} ${role} profiles in ${placeEn}. The first 3 interest requests are free. Plan prices are on the pricing page.`;
  // Canonical and hreflang come from the catalogue, not from the address that was
  // requested. A renamed community answers under its new slug even if an old one
  // reaches the page, so no page declares itself canonical at a URL that redirects.
  const path = `/castes/${encodeURIComponent(buildSlug(caste.key, role, district?.slug))}`;
  const canonical = lang === "en" ? `/en${path}` : path;
  return {
    title,
    description,
    keywords: [
      `${caste.name.toLowerCase()} matrimony`, `${caste.name.toLowerCase()} ${role} ${district?.name || "hyderabad"}`,
      `${caste.name.toLowerCase()} sambandham`,
      `telugu matrimony ${district?.name || "telangana"}`, "Telugu matrimony", "manavivaha",
    ],
    alternates: { canonical: `${SITE_CONFIG.siteUrl}${canonical}`,languages:{"te-IN":path,"en-IN":`/en${path}`,"x-default":path} },
    // Indexability is decided by the caller from the count the page renders (casteIndexable in
    // lib/caste-indexability.ts), and the default is FALSE: a caller that forgets asks not to be
    // indexed rather than asking to be. An empty community page, and a page whose count could not
    // be read, both stay reachable and keep their self-canonical; follow stays on so the links
    // out of them still count.
    ...(indexable ? {} : { robots: { index: false, follow: true } }),
    openGraph: {
      type: "website",
      url: `${SITE_CONFIG.siteUrl}${canonical}`,
      siteName: "Mana Vivaha (మన వివాహ)",
      locale: lang === "te" ? "te_IN" : "en_IN",
      title,
      description,
      images: [{ url: "/og-image.png", width: 1200, height: 630, alt: title }],
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
      images: ["/og-image.png"],
    },
  };
}
