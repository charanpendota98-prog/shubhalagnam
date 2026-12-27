/**
 * What a restricted route does about the control session, as a pure decision.
 *
 * The rule used to be written twice: once in src/proxy.ts (which sets the status and the
 * Location) and once in the page (which decides what to render). With a boolean verdict the two
 * could not disagree about anything except by accident, because there was only one failure. With
 * three verdicts they would drift, so the decision lives here and both call it.
 *
 * THE CONTRACT, per policy (lib/restricted-routes.ts):
 *
 *   retired  always a redirect to the login. It never verifies and never hides.
 *   portal   verified -> render. rejected -> redirect to the login (a visitor who never signed in
 *            is being asked to, which is the truth). unknown -> UNAVAILABLE, because telling a
 *            signed-in owner to sign in because the backend hiccuped is the defect.
 *   hidden   no cookie at all -> redirect to the login (unchanged: nothing was presented).
 *            verified -> render. rejected -> 404 (unchanged: a bad credential learns nothing).
 *            unknown -> UNAVAILABLE, never 404: the page exists, we just could not check.
 *
 * UNAVAILABLE is a 503 with no-store, and the page it renders says the session could not be
 * checked and offers a retry. It is deliberately not a 404: a 404 is the sentence this whole
 * change exists to stop saying.
 */
export const GATE_NEXT = "next";
export const GATE_REDIRECT = "redirect";
export const GATE_NOT_FOUND = "404";
export const GATE_UNAVAILABLE = "503";

/**
 * @param {"hidden" | "portal" | "retired" | null} policy
 * @param {{ sessionPresent: boolean, verdict: "verified" | "rejected" | "unknown" }} answer
 * @returns {"next" | "redirect" | "404" | "503"}
 */
export function controlGateDecision(policy, { sessionPresent, verdict }) {
  if (!policy) return GATE_NEXT;
  if (policy === "retired") return GATE_REDIRECT;
  if (verdict === "verified") return GATE_NEXT;
  if (verdict === "unknown") return GATE_UNAVAILABLE;
  /* Everything below is a rejection. */
  if (policy === "portal") return GATE_REDIRECT;
  if (!sessionPresent) return GATE_REDIRECT;
  return GATE_NOT_FOUND;
}

/**
 * The status the proxy sets for a decision. `next` keeps the response the page produces.
 * @param {"next" | "redirect" | "404" | "503"} decision
 */
export function controlGateStatus(decision) {
  if (decision === GATE_NOT_FOUND) return 404;
  if (decision === GATE_UNAVAILABLE) return 503;
  return null;
}
