/**
 * The member session, read on the server, for the first paint of an account page.
 *
 * A member session is the HttpOnly `mv_member_session` cookie. It is sent with the
 * document request, so the server CAN see it — JavaScript cannot read it, but the
 * server component can — and the token is verified against the backend, exactly the
 * way the control dashboards verify `mv_control_session` (see control-session.ts).
 * Reading the cookie and trusting its bytes would be wrong in the other direction:
 * the token carries an expiry and a revocation version, so an expired or revoked
 * cookie looks signed in until something verifies it.
 *
 * Three answers, because two would force a lie:
 *   signed-in   a cookie is present and the backend says it is valid; tsapId is the
 *               account it names.
 *   signed-out  no cookie at all, or the backend rejected the cookie it was given
 *               (401 = presented and wrong/expired). Nothing is being asserted about
 *               a member who never presented a credential.
 *   unknown     a cookie is present and the backend could not answer (down, slow,
 *               5xx). The server must not guess: a page may then render a neutral
 *               shell, never a signed-in or a signed-out one.
 */
import { cookies } from "next/headers";

const MEMBER_COOKIE = process.env.MEMBER_COOKIE_NAME || "mv_member_session";
/** A stuck backend must fail to "unknown" fast, not hold the document open. */
const VERIFY_TIMEOUT_MS = 2000;

export type MemberSession =
  | { state: "signed-in"; tsapId: string }
  | { state: "signed-out" }
  | { state: "unknown" };

export async function readMemberSession(): Promise<MemberSession> {
  const token = (await cookies()).get(MEMBER_COOKIE)?.value;
  // No cookie is a fact about the request, not a guess: nothing presented a credential.
  if (!token) return { state: "signed-out" };
  const backend = process.env.BACKEND_URL || "http://localhost:8000";
  try {
    const res = await fetch(`${backend}/api/auth/verify`, {
      headers: { cookie: `${MEMBER_COOKIE}=${token}` },
      cache: "no-store",
      signal: AbortSignal.timeout(VERIFY_TIMEOUT_MS),
    });
    // A credential that was presented and rejected is a signed-out visitor.
    if (res.status === 401) return { state: "signed-out" };
    if (!res.ok) return { state: "unknown" };
    const body: unknown = await res.json().catch(() => null);
    const record = body && typeof body === "object" ? (body as Record<string, unknown>) : null;
    // A 200 this code cannot recognise (a proxy answering with HTML, a changed
    // shape) is not evidence about the member either way.
    if (typeof record?.valid !== "boolean") return { state: "unknown" };
    const id = typeof record.tsap_id === "string" ? record.tsap_id.trim().toUpperCase() : "";
    if (record.valid && id) return { state: "signed-in", tsapId: id };
    if (!record.valid) return { state: "signed-out" };
    // valid:true with no id names no account this page could render.
    return { state: "unknown" };
  } catch {
    return { state: "unknown" };
  }
}
