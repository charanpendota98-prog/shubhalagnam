// The account shell must not be prerendered. A prerendered /me or /requests is one
// build-time copy of a per-member page: it is served from the shared cache to every
// visitor, signed in or not, and it is the copy that carries no member state at all.
export const dynamic = "force-dynamic";

import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import { readMemberSession } from "@/lib/member-session";
import RequestsPageClient from "./page-client";

export const metadata: Metadata = translateMetadata({
  title: "Interest Requests Dashboard",
  description: "Review and manage the interest requests you have sent and received.",
  alternates: { canonical: "https://manavivaha.in/requests" },
  robots: { index: false, follow: false },
},"/requests","te");

/**
 * The session is read HERE, before the shell is rendered.
 *
 * The page is already dynamic, and the member session is an HttpOnly cookie that
 * arrives with this request, so the server can answer "signed in, signed out, or
 * can't tell" before it writes a byte. Without that, a signed-in member's first
 * paint was the signed-out prompt ("Enter your Profile ID") and stayed that way
 * until hydration's probe answered — ten seconds on a 400 kbps connection.
 *
 * The verdict is handed to the client so its first render agrees with the server's.
 * The client still runs its own probe afterwards; that probe is what notices a
 * session that ended between this render and hydration.
 */
export default async function RequestsPage() {
  const session = await readMemberSession();
  return <RequestsPageClient initialSession={session} />;
}
