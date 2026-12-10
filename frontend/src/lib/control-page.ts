import { cookies } from "next/headers";
import { notFound } from "next/navigation";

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
const CONTROL_COOKIE = process.env.CONTROL_COOKIE_NAME || "mv_control_session";

export async function hasControlSession(): Promise<boolean> {
  const session = (await cookies()).get(CONTROL_COOKIE)?.value;
  if (!session) return false;
  const backend = process.env.BACKEND_URL || "http://localhost:8000";
  try {
    const res = await fetch(`${backend}/api/control/me`, {
      headers: { cookie: `${CONTROL_COOKIE}=${session}` },
      cache: "no-store",
      // A stuck backend must fail closed and fast, not hold the page open.
      signal: AbortSignal.timeout(3000),
    });
    return res.ok;
  } catch {
    return false;
  }
}

/**
 * Internal dashboard: nobody without a session should even see its chrome.
 *
 * The 404 is thrown here, deliberately outside the try in hasControlSession(),
 * so a later tidy-up of that catch cannot quietly turn it into a rendered page.
 */
export async function requireControlPage(): Promise<void> {
  if (!(await hasControlSession())) notFound();
}
