/**
 * Server-side verification of the HttpOnly control session cookie.
 *
 * Shared by the page gate (`control-page.ts`) and by `proxy.ts`, which needs the
 * same answer before it can set the response status. The cookie is verified
 * against the control portal, not merely read: a forged value must not buy the
 * chrome either.
 */
const CONTROL_COOKIE = process.env.CONTROL_COOKIE_NAME || "mv_control_session";

export function controlCookieName(): string {
  return CONTROL_COOKIE;
}

export async function verifyControlCookie(session: string | undefined): Promise<boolean> {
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
