import type { Metadata } from "next";
import { parseSlug } from "./seo-pages";
import { SITE_CONFIG } from "./site-config";

type MetadataLang = "te" | "en";

/**
 * Copy for one community landing page in one language.
 *
 * Both routes call this. Before, the English route copied the Telugu route's
 * title and description verbatim. Give each route its own localized copy.
 */
export function buildCasteMetadata(slug: string, lang: MetadataLang): Metadata {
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
  const path = `/castes/${encodeURIComponent(slug)}`;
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
    openGraph: {
      type: "website",
      url: `${SITE_CONFIG.siteUrl}${canonical}`,
      siteName: "Mana Vivaha (మన వివాహ)",
      locale: lang === "te" ? "te_IN" : "en_IN",
      title,
      description,
      // The community's own card: a community page is the link families paste into a
      // WhatsApp group, so the preview names the community instead of the site. The route
      // answers with the site card for a community this server cannot name, so a missing
      // card degrades rather than breaks.
      images: [{ url: `/api/og/caste/${encodeURIComponent(slug)}.png`, width: 1200, height: 630, alt: title }],
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
      images: [`/api/og/caste/${encodeURIComponent(slug)}.png`],
    },
  };
}
