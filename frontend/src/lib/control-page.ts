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

export async function requireControlPage(): Promise<void> {
  const session = (await cookies()).get(CONTROL_COOKIE)?.value;
  if (!session) notFound();
  const backend = process.env.BACKEND_URL || "http://localhost:8000";
  try {
    const res = await fetch(`${backend}/api/control/me`, {
      headers: { cookie: `${CONTROL_COOKIE}=${session}` },
      cache: "no-store",
    });
    if (!res.ok) notFound();
  } catch {
    notFound();
  }
}
