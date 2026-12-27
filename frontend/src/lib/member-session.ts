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
 *
 * `options.timeoutMs` shortens the deadline for a caller that only needs the community to
 * pick a decorative frame (see FRAME_ONLY_TIMEOUT_MS). A caller that uses the verdict to
 * decide what the page says keeps the default.
 *
 * A signed-in answer also carries the member's own declared community (`faith`), read
 * from the same verify response. It is there so a signed-in page can serve the frame
 * for that member's community on the first paint instead of a Hindu frame that the
 * member then has to look at until hydration swaps it. Anything the backend does not
 * recognise as one of the three communities comes back as "", and the page falls back
 * to its neutral frame.
 */
import { cookies } from "next/headers";

const MEMBER_COOKIE = process.env.MEMBER_COOKIE_NAME || "mv_member_session";
/** A stuck backend must fail to "unknown" fast, not hold the document open. */
const VERIFY_TIMEOUT_MS = 2000;
/**
 * TWO DEADLINES, ON PURPOSE. Neither is a mistake, and neither should be "tidied" into the
 * other.
 *
 *  - VERIFY_TIMEOUT_MS (2s) belongs to a caller that uses the verdict for what the page
 *    SAYS: /requests renders a signed-in or a signed-out shell from it, and a slow backend
 *    is worth waiting on rather than telling a signed-in member they are signed out.
 *  - FRAME_ONLY_TIMEOUT_MS (400ms) belongs to a caller that uses the verdict only to pick a
 *    decorative frame. A picture is never worth a render deadline.
 *
 * Measured on a production build against a backend that accepts the connection and never
 * answers: /matches took 2017, 2010, 2012, 2011 ms to first byte at the 2s deadline, against
 * 3-5 ms for the same route on main today, and 422-518 ms with this one. That is the failure
 * mode a stalled FastAPI process produces, and nothing else in the suite catches it because
 * every other test runs against a backend that answers.
 *
 * A page that shows a neutral frame because it could not confirm a member's community in
 * 400ms is doing the correct thing. A page that shows the right frame after two seconds
 * failed its visitor to be pretty.
 *
 * A page that reads the session only to pick a decorative frame cannot spend 2s on it.
 *
 * Measured on a production build with a backend that accepts the connection and never
 * answers: /matches took 2028 ms to first byte with the default deadline and 13 ms on the
 * same build with no backend call at all. That is the worst case, and it is the one that
 * matters - a refused connection fails in a millisecond, a hung one waits for the deadline.
 * With this deadline the page gives up and renders its neutral frame, which is what a page
 * that does not know the member's community should show anyway.
 */
const FRAME_ONLY_TIMEOUT_MS = 400;

export type MemberSession =
  | { state: "signed-in"; tsapId: string; faith: string }
  | { state: "signed-out" }
  | { state: "unknown" };

export async function readMemberSession(
  options: { timeoutMs?: number } = {},
): Promise<MemberSession> {
  const timeoutMs = options.timeoutMs && options.timeoutMs > 0 ? options.timeoutMs : VERIFY_TIMEOUT_MS;
  const token = (await cookies()).get(MEMBER_COOKIE)?.value;
  // No cookie is a fact about the request, not a guess: nothing presented a credential.
  if (!token) return { state: "signed-out" };
  const backend = process.env.BACKEND_URL || "http://localhost:8000";
  try {
    const res = await fetch(`${backend}/api/auth/verify`, {
      headers: { cookie: `${MEMBER_COOKIE}=${token}` },
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutMs),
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
    // Only the three communities the site serves. An imported "Other", a blank or an
    // unexpected string is not a community this set has a frame for.
    const declared = typeof record.religion === "string" ? record.religion.trim() : "";
    const faith = declared === "Hindu" || declared === "Muslim" || declared === "Christian" ? declared : "";
    if (record.valid && id) return { state: "signed-in", tsapId: id, faith };
    if (!record.valid) return { state: "signed-out" };
    // valid:true with no id names no account this page could render.
    return { state: "unknown" };
  } catch {
    return { state: "unknown" };
  }
}
