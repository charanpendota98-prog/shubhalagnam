import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import { readMemberSession } from "@/lib/member-session";
import MatchesPageClient from "./page-client";

export const metadata: Metadata = translateMetadata({
  title: "Matrimony Matches & Profile Search",
  description: "Search member-submitted profiles using available community, district, education, work, and traditional-reference filters. Profile details are not independently verified.",
  alternates: { canonical: "https://manavivaha.in/matches" },
  // Filter state and member results are dynamic; keep this utility page out of the index.
  robots: { index: false, follow: false },
},"/matches","te");

// The scene depends on the signed-in member's own community, so this route has no
// build-time copy that would serve one member's frame to everybody.
export const dynamic = "force-dynamic";

export default async function MatchesPage() {
  // The member's own declared community is read before the shell is rendered, so a Christian or
  // Muslim member's first paint carries their community's frame rather than a Hindu one that
  // hydration would have to replace (a second large image, a visible swap). A signed-out visitor,
  // a member with no declared community and a backend that cannot answer all get the page's own
  // neutral frame, which is the same first byte they had before.
  const session = await readMemberSession({ timeoutMs: 400 });
  return <MatchesPageClient faith={session.state === "signed-in" ? session.faith : ""} />;
}
