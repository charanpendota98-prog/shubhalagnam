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

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { slug } = await params;
  const parsed = parseSlug(slug);
  if (!parsed) return { title: "Caste Matrimony Channels" };
  const { caste, role, district } = parsed;
  const chan = channelForCaste(caste.key, role);
  const where = district ? `${district.name} (${district.state})` : "Telangana & Andhra Pradesh";
  const title = `${caste.name} ${role === "bride" ? "Bride" : "Groom"} ${district ? district.name : "TS/AP"} Matrimony`;
  return {
    title,
    description: `${caste.name} ${role} profiles ${where} — మన వివాహ (Manavivaha). Member-submitted జాబితాలు, consent-based contact options, free registration with the first 3 interest requests; plan prices are on the pricing page. Profile details are not independently verified.`,
    keywords: [
      `${caste.name.toLowerCase()} matrimony`, `${caste.name.toLowerCase()} bride ${district?.name || "hyderabad"}`,
      `${caste.name.toLowerCase()} groom`, `${caste.name.toLowerCase()} sambandham`,
      `telugu matrimony ${district?.name || "telangana"}`, "Telugu matrimony", "manavivaha",
    ],
    alternates: { canonical: `${SITE_CONFIG.siteUrl}/castes/${slug}`,languages:{"te-IN":`/castes/${slug}`,"en-IN":`/en/castes/${slug}`,"x-default":`/castes/${slug}`} },
    openGraph: {
      type: "website",
      url: `${SITE_CONFIG.siteUrl}/castes/${slug}`,
      siteName: "Mana Vivaha (మన వివాహ)",
      title,
      description: `${caste.name} ${role} profiles ${where} — member-submitted listings, consent-based contact options, first 3 interest requests free. Profile details are not independently verified.`,
    },
    twitter: {
      card: "summary_large_image",
      title,
      description: `${caste.name} ${role} profiles ${where} — member-submitted listings on Mana Vivaha. Details are not independently verified.`,
    },
  };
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
