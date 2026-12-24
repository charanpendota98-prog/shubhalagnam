/**
 * The community snapshot a caste hub shows: a live count of approved profiles and up to
 * three anonymised summaries, read from the same public search /matches uses.
 *
 * What the measurements showed:
 *
 * 1. This used to read /api/search, the public anonymous surface, which carries a per-IP
 *    burst budget (20 requests a minute, backend/hardening.py SEARCH_READ_LIMITS). A crawler
 *    walking the hub set spent that budget in seconds, and every page after it fell straight
 *    to "count not available" even though the endpoint was answering in about a second. That
 *    budget protects members from enumeration and it is unchanged; our own render simply
 *    stops travelling over it. The count now comes from /internal/community-snapshot, which
 *    the public edge cannot reach (see that route's docstring). The 429 retry stays as a
 *    safety net for anyone who points this back at the public path.
 * 2. The timeout is 4 seconds per attempt. Measured under 16 concurrent requests the
 *    endpoint answered in 1.0s at p50 and 1.1s at worst, so the timeout was never what
 *    fired; it stays as the guard against a genuinely hung backend.
 *
 * 2. The retry alone cannot carry a crawl. Measured on the live endpoint: 26 requests in a
 *    burst answer 20 x 200 then 6 x 429, and the limiter's own retry_after in that state is
 *    ~44 seconds - far longer than a page render may wait. So the answer is not to retry
 *    harder, it is to stop spending one budget unit per render: the count for a community is
 *    shared by every visitor looking at that community, so it is fetched once and reused for
 *    CACHE_TTL_MS, with single-flight so renders that arrive together share one request.
 *
 * A failed or slow backend is still not a blocker: the page renders without a count and
 * says so, and never invents one. The fallback is the last resort, not the first answer.
 */

export type CommunitySnapshot = {
  total: number;
  /**
   * True when the community has members but the site does not publish counts for it.
   * `total` stays 0 in that case, deliberately: the page is server-rendered, so a real
   * number passed here would travel to the browser inside the payload and leak the
   * count the policy withholds. The page needs to know which sentence to print, not
   * the number behind it.
   */
  countsClosed?: boolean;
  preview: Array<{
    age: number | null;
    maritalStatus: string;
    district: string;
    state: string;
    hasPhoto: boolean;
    selfieRecorded: boolean;
    idRecorded: boolean;
  }>;
};

export type SnapshotOptions = {
  backend: string;
  timeoutMs?: number;
  retryDelayMs?: number;
  fetchImpl?: typeof fetch;
  sleep?: (ms: number) => Promise<void>;
};

const defaultSleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

/** How long a community's count is reused before the endpoint is asked again. */
export const CACHE_TTL_MS = 5 * 60 * 1000;

type CacheEntry = { at: number; value: CommunitySnapshot | null };

const cache = new Map<string, CacheEntry>();
const inFlight = new Map<string, Promise<CommunitySnapshot | null>>();

/** Test seam: drop every cached count. */
export function clearCommunitySnapshotCache() {
  cache.clear();
  inFlight.clear();
}

/**
 * One request per community per TTL, no matter how many renders ask for it.
 * A null (the endpoint failed) is cached too, briefly, so a broken backend is not
 * hammered by every render - but only for FAILURE_TTL_MS, so recovery is quick.
 */
const FAILURE_TTL_MS = 30 * 1000;

async function shared(
  key: string,
  load: () => Promise<CommunitySnapshot | null>
): Promise<CommunitySnapshot | null> {
  const now = Date.now();
  const hit = cache.get(key);
  if (hit && now - hit.at < (hit.value ? CACHE_TTL_MS : FAILURE_TTL_MS)) return hit.value;
  const pending = inFlight.get(key);
  if (pending) return pending;
  const promise = load()
    .then((value) => {
      cache.set(key, { at: Date.now(), value });
      return value;
    })
    .catch(() => {
      cache.set(key, { at: Date.now(), value: null });
      return null;
    })
    .finally(() => {
      inFlight.delete(key);
    });
  inFlight.set(key, promise);
  return promise;
}

function retryAfterMs(payload: unknown, cap: number): number {
  const raw = Number((payload as { retry_after?: unknown } | null)?.retry_after);
  if (!Number.isFinite(raw) || raw <= 0) return cap;
  return Math.min(cap, Math.max(50, raw * 1000));
}

export async function loadCommunitySnapshot(
  casteName: string,
  role: "bride" | "groom",
  districtName: string | undefined,
  options: SnapshotOptions
): Promise<CommunitySnapshot | null> {
  // One cache key per community, not per URL: every visitor looking at this community
  // shares one fetch per TTL, which is what keeps a crawl inside the endpoint's budget.
  const key = `${options.backend}|${casteName}|${role}|${districtName || ""}`;
  return shared(key, () => fetchSnapshot(casteName, role, districtName, options));
}

async function fetchSnapshot(
  casteName: string,
  role: "bride" | "groom",
  districtName: string | undefined,
  options: SnapshotOptions
): Promise<CommunitySnapshot | null> {
  const { backend, timeoutMs = 4000, retryDelayMs = 1200, fetchImpl = fetch, sleep = defaultSleep } = options;
  const params = new URLSearchParams({
    caste: casteName,
    gender: role === "bride" ? "Bride" : "Groom",
    age_min: "18",
    age_max: "70",
    limit: "3",
  });
  if (districtName) params.set("district", districtName);
  const url = `${backend}/internal/community-snapshot?${params.toString()}`;

  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const headers: Record<string, string> = {};
      // Optional defence in depth: only ever set on the server, never sent to a browser.
      const token = typeof process !== "undefined" ? process.env.INTERNAL_SNAPSHOT_TOKEN : undefined;
      if (token) headers["x-internal-snapshot"] = token;
      const response = await fetchImpl(url, { headers, next: { revalidate: 300 }, signal: AbortSignal.timeout(timeoutMs) } as RequestInit);
      if (response.status === 429 && attempt === 0) {
        const payload = await response.json().catch(() => null);
        await sleep(retryAfterMs(payload, retryDelayMs));
        continue;
      }
      if (!response.ok) return null;
      const payload = await response.json();
      const total = Number(payload?.total);
      if (!Number.isFinite(total) || total < 0) return null;
      const countsPublished = payload?.counts_published === true;
      // Three cases, decided here because this is where the copy lives:
      //   zero               -> the zero sentence. "No approved profile is recorded here"
      //                         describes nobody, so it is safe to publish under a policy
      //                         that withholds totals, and it must never become the fallback.
      //   above zero, closed -> the fallback, and the number is never printed.
      //   above zero, open   -> the count.
      if (total === 0) return { total: 0, preview: [] };
      // Members exist but counts are closed: say so, and never carry the number.
      // A withheld count is the FALLBACK, not a zero and not a closed flag carrying a zero:
      // "0 members" is a statement about the site, and an object with countsClosed true and
      // total 0 is one render away from printing it. The page already has a sentence for
      // "the count is not available", and null is what reaches it.
      if (!countsPublished) return null;
      const rows = Array.isArray(payload?.preview) ? payload.preview : [];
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
  return null;
}
