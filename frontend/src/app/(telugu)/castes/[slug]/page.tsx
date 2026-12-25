import { buildCasteMetadata } from "@/lib/caste-metadata";
import { casteIndexable, communityListingTotal } from "@/lib/caste-indexability";
/**
 * SEO landing page — /castes/reddy-bride-hyderabad
 * =================================================
 * Shell stays server (generateMetadata SSR — fast + crawlable); body is client with te/en toggle.
 */
import type { Metadata } from "next";
import { buildSlug, channelForCaste, parseSlug } from "@/lib/seo-pages";
import { SITE_CONFIG } from "@/lib/site-config";
import { serializeJsonLd } from "@/lib/safe-json-ld";
import { communityBreadcrumb, communityFaq, communityFaqSchema } from "@/lib/community-faq.mjs";
import Breadcrumbs, { type Crumb } from "@/components/Breadcrumbs";
import CasteClient, { type CommunitySnapshot } from "./caste-client";
import NotFoundPanel from "@/components/NotFoundPanel";
import { loadCommunitySnapshot as loadSnapshot } from "@/lib/community-snapshot";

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
async function loadCommunitySnapshot(casteName: string, role: "bride" | "groom", districtName?: string) {
  // Retry-on-429 and the timeout both live in the shared helper, with the measurements that
  // justify them. A null still renders the page without a count and never invents one.
  return loadSnapshot(casteName, role, districtName, { backend: BACKEND });
}

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { slug } = await params;
  // The same loader the body renders from, so the robots directive and the sentence a
  // visitor reads can never disagree. Cached per community, so this is not a second call.
  // Indexable only when the count is known and positive: an unread count fails closed.
  return buildCasteMetadata(slug, "te", casteIndexable(await communityListingTotal(slug)));
}

export default async function CasteLandingPage({ params }: Params) {
  const { slug } = await params;
  const parsed = parseSlug(slug);
  // A slug this route does not understand renders the not-found panel here, and the proxy
  // sets its 404 status: throwing notFound() would replace the document with Next's bare
  // error shell, which has no <h1> and no language.
  if (!parsed) return <NotFoundPanel lang="te" />;
  const { caste, role, district } = parsed;
  const chan = channelForCaste(caste.key, role);
  const otherRole = role === "bride" ? "groom" : "bride";
  const otherChan = channelForCaste(caste.key, otherRole);
  const path = `/castes/${buildSlug(caste.key, role, district?.slug)}`;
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
