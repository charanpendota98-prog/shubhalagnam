/**
 * What a profile read actually said, decided once from the response status and body.
 *
 * Kept separate from the fetch for two reasons:
 *  - the fetch is shared per request (see page.tsx), and a shared Response body can only
 *    be read once, so the outcome has to be computed at the point of the read;
 *  - the three states are a member-facing statement about a real person, so they are
 *    testable without a running Next server.
 *
 * The states are not interchangeable. "missing" is a claim that the member does not
 * exist; only a 404 whose body says a profile was not found earns it. Any other non-ok
 * answer — an outage, a wrong BACKEND_URL, a proxy answering for a path it does not
 * serve — is "unknown", which must never turn into a 404 or into a page that says a real
 * member is gone.
 */

export const PROFILE_NOT_FOUND = /profile[^.]*not found/i;

/**
 * @param {number} status
 * @param {string} text body, already read
 * @returns {{state: "found" | "missing" | "unknown", profile: Record<string, any> | null}}
 */
export function profileOutcome(status, text) {
  const body = typeof text === "string" ? text : "";
  if (status === 404) {
    let detail = "";
    try {
      const parsed = JSON.parse(body);
      detail = typeof parsed?.detail === "string" ? parsed.detail : "";
    } catch {
      /* not JSON: not a profile answer */
    }
    return { state: PROFILE_NOT_FOUND.test(detail) ? "missing" : "unknown", profile: null };
  }
  if (status >= 200 && status < 300) {
    let payload = null;
    try {
      payload = JSON.parse(body);
    } catch {
      payload = null;
    }
    const profile = (payload && (payload.profile || payload)) || null;
    // A 2xx is "found" even when the body does not parse, which is what the page said
    // before this refactor: the id exists, and only "missing" changes what renders.
    return { state: "found", profile: profile && typeof profile === "object" ? profile : null };
  }
  return { state: "unknown", profile: null };
}
