import { parseSlug } from "./seo-pages";
import { loadCommunitySnapshot } from "./community-snapshot";

const BACKEND = process.env.BACKEND_URL || "http://localhost:8000";

/**
 * Whether one community page has anything on it, from the same loader the page renders.
 *
 * WHY THIS IS ONE FUNCTION AND NOT TWO QUESTIONS. The page prints a count it reads from
 * /internal/community-snapshot, and the metadata that decides indexability has to answer
 * from that same number. If the metadata asked a different source, a page could be
 * noindexed while showing a listing, or indexed while announcing that nobody is there -
 * and the second is the defect this exists to fix: Google was already quoting
 * "No approved profile is recorded in this community right now" as the page's description.
 *
 * THREE ANSWERS, AND ONLY ONE OF THEM IS INDEXABLE:
 *   total > 0              -> has listings. Indexed.
 *   total === 0            -> empty. Noindex, follow, and out of the sitemap.
 *   null (backend failed)  -> UNKNOWN. Noindex, follow, the same as empty - see casteIndexable.
 *
 * UNKNOWN FAILS CLOSED, AND THAT REVERSED ON 2026-12-25. The old rule kept an unknown
 * indexed, on the argument that a backend outage must not hide the whole set. Measured on
 * the live site, the effect was the opposite of what it was protecting: the only community
 * page Google was allowed to index was /castes/vysya-bride, and it was indexable because
 * its count read UNKNOWN, not because it had a listing. The page served to Google said
 * "the current count is not available right now". A page that cannot say what is on it is
 * the least reason to invite a crawler in.
 *
 * The cost is real and is written down rather than hidden: a backend that is down while
 * Googlebot fetches serves noindex for pages that do have listings, and a repeated noindex
 * is how a page leaves the index. It is accepted because the alternative indexed pages
 * whose only claim was a template, and because this count is one loopback read with an
 * 800ms deadline (lib/server-read.mjs), not a dependency that is usually unavailable.
 *
 * The loader is cached per community for five minutes with single-flight, so the metadata
 * and the body share one backend call per render.
 */
export async function communityListingTotal(slug: string): Promise<number | null> {
  const parsed = parseSlug(slug);
  if (!parsed) return null;
  const snapshot = await loadCommunitySnapshot(parsed.caste.name, parsed.role, parsed.district?.name, { backend: BACKEND });
  return snapshot ? snapshot.total : null;
}

/** True only when the page itself has nothing to show. Unknown is false. */
export async function communityPageIsEmpty(slug: string): Promise<boolean> {
  return (await communityListingTotal(slug)) === 0;
}

/**
 * Whether a community page may be indexed, from the count the page renders.
 *
 * ONLY A KNOWN, POSITIVE COUNT IS INDEXABLE. Zero is a page with nothing behind it. Null is
 * a count that could not be read, and an unread count is not evidence of anything, so it
 * fails closed. This decides the robots directive and nothing else: the page still answers
 * 200, still renders, and still keeps its self-canonical either way.
 *
 * It is a pure function on purpose. The rule is the thing that must not drift, so it can be
 * asserted without a backend, a build or a served page, and the served-bytes guard
 * (scripts/caste-indexability-served.mjs) asserts the same rule against real responses.
 */
export function casteIndexable(total: number | null): boolean {
  return typeof total === "number" && Number.isFinite(total) && total > 0;
}
