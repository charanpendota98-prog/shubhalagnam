import Page from "@/app/(telugu)/castes/[slug]/page";
import NotFoundPanel from "@/components/NotFoundPanel";
import { buildCasteMetadata } from "@/lib/caste-metadata";
import { parseSlug } from "@/lib/seo-pages";
import { casteIndexable, communityListingTotal } from "@/lib/caste-indexability";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return buildCasteMetadata(slug, "en", casteIndexable(await communityListingTotal(slug)));
}

/**
 * The English route renders its own not-found panel: the Telugu page re-exported below
 * would answer a missing slug in Telugu, which is how every English unmatched 404 on
 * this site reads today.
 */
export default async function EnCasteLandingPage(props: { params: Promise<{ slug: string }> }) {
  const { slug } = await props.params;
  if (!parseSlug(slug)) return <NotFoundPanel lang="en" />;
  return <Page {...props} />;
}
