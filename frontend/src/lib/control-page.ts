import { cookies, headers } from "next/headers";
import { controlCookieName, readControlSession } from "./control-session.mjs";

/**
 * Server-side gate for the internal dashboards (/growth, /admin, /owner).
 *
 * The APIs behind these pages already refuse an unauthenticated caller, but the
 * page itself used to render its own chrome to anyone: a key form, the sentence
 * that leads contain customer phone numbers, and an invitation to paste a key.
 * Nothing leaked, but a stranger learned what sits behind the route and where to
 * aim. Now a visitor without a verified control session gets the ordinary 404,
 * and the dashboard only renders once the session has been checked server-side.
 *
 * The session cookie is HttpOnly and is verified against the control portal, not
 * merely read: a forged cookie value must not buy the chrome either.
 */
/** The header src/proxy.ts uses to hand its verdict to the page. */
const FORWARDED_VERDICT = "x-control-verdict";
const VERDICTS = new Set(["verified", "rejected", "unknown"] as const);
export type ControlVerdict = "verified" | "rejected" | "unknown";

/**
 * The three-state answer, from the gate when it already asked.
 *
 * The proxy verifies on every restricted path (matcher "/((?!_next).*)") and forwards the verdict
 * in a request header it sets itself, so the page does not ask the backend a second time for an
 * answer the same request already has. The fallback matters: if the header is absent the page
 * verifies for itself, which is what happens if this ever renders outside the proxy.
 */
export async function controlVerdict(): Promise<ControlVerdict> {
  const forwarded = (await headers()).get(FORWARDED_VERDICT);
  if (forwarded && (VERDICTS as Set<string>).has(forwarded)) return forwarded as ControlVerdict;
  const session = (await cookies()).get(controlCookieName())?.value;
  return (await readControlSession(session)).state;
}

export async function hasControlSession(): Promise<boolean> {
  return (await controlVerdict()) === "verified";
}

/**
 * Internal dashboard: nobody without a session should even see its chrome.
 *
 * Returns true when the visitor holds a verified session. When it returns false
 * the caller renders the localized not-found document itself, and `proxy.ts`
 * sets the real 404 status.
 *
 * Why not notFound(): this app has two root layouts, one per locale route group,
 * and Next cannot place a thrown notFound() inside either of them. It emits the
 * bare framework error shell instead - html id="__next_error__", no lang
 * attribute, no localized copy - which is what a restricted route used to answer
 * with. Rendering the same component the catch-all route uses keeps the document
 * and its lang attribute, and the status still comes out 404.
 */
export async function requireControlPage(): Promise<boolean> {
  return hasControlSession();
}
