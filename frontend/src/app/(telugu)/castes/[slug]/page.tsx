/**
 * SEO landing page — /castes/reddy-bride-hyderabad
 * =================================================
 * Shell stays server (generateMetadata SSR — fast + crawlable); body is client with te/en toggle.
 */
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { buildSlug, channelForCaste, parseSlug } from "@/lib/seo-pages";
import { SITE_CONFIG } from "@/lib/site-config";
import { serializeJsonLd } from "@/lib/safe-json-ld";
import { communityBreadcrumb, communityFaq, communityFaqSchema } from "@/lib/community-faq.mjs";
import Breadcrumbs, { type Crumb } from "@/components/Breadcrumbs";
import CasteClient, { type CommunitySnapshot } from "./caste-client";

type Params = { params: Promise<{ slug: string }> };

const BACKEND = process.env.BACKEND_URL || "http://localhost:8000";

/**
 * What this community actually has right now: a live count of approved profiles
 * and up to three anonymised summaries.
 *
 * The page used to show only steps, chips and prices, so a search visitor who
 * wanted to know whether there is anyone here learned nothing. This reads the
 * same public search the /matches page uses, as a signed-out caller, so the rows
 * carry no name, photo or contact detail. A failed or slow backend is not a
 * blocker: the page renders without the count and says so, and never invents one.
 * Cached for five minutes so a crawler hitting many community pages cannot turn
 * into a search flood.
 */
async function loadCommunitySnapshot(casteName: string, role: "bride" | "groom", districtName?: string): Promise<CommunitySnapshot | null> {
  const params = new URLSearchParams({
    caste: casteName,
    gender: role === "bride" ? "Bride" : "Groom",
    age_min: "18",
    age_max: "70",
    limit: "3",
  });
  if (districtName) params.set("district", districtName);
  try {
    const response = await fetch(`${BACKEND}/api/search?${params.toString()}`, {
      next: { revalidate: 300 },
      signal: AbortSignal.timeout(4000),
    });
    if (!response.ok) return null;
    const payload = await response.json();
    const total = Number(payload?.total);
    if (!Number.isFinite(total) || total < 0) return null;
    const rows = Array.isArray(payload?.results) ? payload.results : [];
    return {
      total,
      preview: rows.slice(0, 3).map((row: Record<string, unknown>) => ({
        age: typeof row.age === "number" ? row.age : null,
        maritalStatus: String(row.marital_status || ""),
        district: String(row.district || ""),
        state: String(row.state || ""),
        hasPhoto: row.has_photo === true,
        selfieRecorded: row.selfie_verified === true,
        idRecorded: row.id_verified === true,
      })),
    };
  } catch {
    return null;
  }
}

type MetadataLang = "te" | "en";

/**
 * Copy for one community landing page in one language.
 *
 * Both routes call this. Before, the English route copied the Telugu route's
 * title and description verbatim, so all 460 landing pages shipped a duplicate
 * title pair, and the description ran past 200 characters — Google cut it at
 * "…consent-based contact options". The Telugu route now carries Telugu copy
 * and the description stays under 160 characters in both languages.
 */
export async function buildCasteMetadata(slug: string, lang: MetadataLang): Promise<Metadata> {
  const parsed = parseSlug(slug);
  if (!parsed) return { title: "Caste Matrimony Channels" };
  const { caste, role, district } = parsed;
  const placeEn = district
    ? `${district.name}, ${district.state === "TS" ? "Telangana" : "Andhra Pradesh"}`
    : "Telangana & Andhra Pradesh";
  const placeTe = district ? district.name : "తెలంగాణ & ఆంధ్రప్రదేశ్";
  const roleEn = role === "bride" ? "Bride" : "Groom";
  const roleTe = role === "bride" ? "వధువు" : "వరుడు";
  const title = lang === "te"
    ? `${caste.name} ${roleTe} మ్యాట్రిమోనీ — ${placeTe}`
    : `${caste.name} ${roleEn} Matrimony — ${placeEn}`;
  const description = lang === "te"
    ? `${caste.name} ${roleTe} ప్రొఫైల్స్ — ${placeTe}. సభ్యులే సమర్పించిన జాబితాలు, మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం.`
    : `${caste.name} ${role} profiles in ${placeEn}. Member-submitted listings, first 3 interest requests free. Details are not independently verified.`;
  return {
    title,
    description,
    keywords: [
      `${caste.name.toLowerCase()} matrimony`, `${caste.name.toLowerCase()} ${role} ${district?.name || "hyderabad"}`,
      `${caste.name.toLowerCase()} sambandham`,
      `telugu matrimony ${district?.name || "telangana"}`, "Telugu matrimony", "manavivaha",
    ],
    alternates: { canonical: `${SITE_CONFIG.siteUrl}/castes/${slug}`,languages:{"te-IN":`/castes/${slug}`,"en-IN":`/en/castes/${slug}`,"x-default":`/castes/${slug}`} },
    openGraph: {
      type: "website",
      url: `${SITE_CONFIG.siteUrl}/castes/${slug}`,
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

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { slug } = await params;
  return buildCasteMetadata(slug, "te");
}

export default async function CasteLandingPage({ params }: Params) {
  const { slug } = await params;
  const parsed = parseSlug(slug);
  if (!parsed) notFound();
  const { caste, role, district } = parsed;
  const chan = channelForCaste(caste.key, role);
  const otherRole = role === "bride" ? "groom" : "bride";
  const otherChan = channelForCaste(caste.key, otherRole);
  const path = `/castes/${slug}`;
  const communityHref = `/castes/${buildSlug(caste.key, role)}`;
  const roleLabel = role === "bride" ? "Brides" : "Grooms";
  const TRAIL: Crumb[] = [
    { en: "Home", te: "హోమ్", href: "/" },
    { en: "Communities", te: "సమాజాలు", href: "/castes" },
    { en: `${caste.name} ${roleLabel}`, te: `${caste.name} ${role === "bride" ? "వధువులు" : "వరులు"}`, href: communityHref },
  ];
  if (district) {
    TRAIL.push({ en: district.name, te: district.name, href: path });
  }
  const snapshot = await loadCommunitySnapshot(caste.name, role, district?.name);
  const faqEn = communityFaq({ community: caste.name, role, district: district?.name });
  const faqTe = communityFaq({ community: caste.name, role, district: district?.name, te: true });
  return (
    <>
      {/* Structured data mirrors exactly what the page renders — no hidden FAQ. */}
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: serializeJsonLd(communityFaqSchema(faqEn)) }}
      />
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: serializeJsonLd(communityBreadcrumb({
            siteUrl: SITE_CONFIG.siteUrl, path,
            community: caste.name, role, district: district?.name,
          })),
        }}
      />
      <Breadcrumbs trail={TRAIL} />
      <CasteClient
      caste={caste}
      role={role}
      district={district ? { slug: district.slug, name: district.name, state: district.state } : null}
      chan={chan ? {
        key: chan.key, name: chan.name,
        desc: chan.desc, routingEligible: chan.routingEligible, wave: chan.wave, hashtags: chan.hashtags,
      } : null}
      otherChan={otherChan ? {
        key: otherChan.key, name: otherChan.name,
      } : null}
      snapshot={snapshot}
      faqEn={faqEn}
      faqTe={faqTe}
      />
    </>
  );
}
