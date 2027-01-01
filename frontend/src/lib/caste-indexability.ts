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
 * THREE ANSWERS, AND ONLY ONE OF THEM IS EMPTY:
 *   total === 0            -> empty. Noindex, follow, and out of the sitemap.
 *   total > 0              -> has listings. Indexed.
 *   null (backend failed)  -> UNKNOWN, and unknown is NOT empty. A backend that is down
 *                             must never noindex the whole community set; the page renders
 *                             "the current count is not available" and stays indexed.
 *
 * The loader is cached per community for five minutes with single-flight, so the metadata
 * and the body share one backend call per render.
 */
export async function communityListingTotal(slug: string): Promise<number | null> {
  const parsed = parseSlug(slug);
  if (!parsed) return null;
  const snapshot = await loadCommunitySnapshot(parsed.caste.name, parsed.role, parsed.district?.name, { backend: BACKEND });
  // "ok" is the only state that carries a number. "closed" (policy) and "unavailable"
  // (a refused read) both mean unknown here, so an outage never deindexes a hub.
  return snapshot.state === "ok" ? snapshot.total : null;
}

/** True only when the page itself has nothing to show. Unknown is false. */
export async function communityPageIsEmpty(slug: string): Promise<boolean> {
  return (await communityListingTotal(slug)) === 0;
}
