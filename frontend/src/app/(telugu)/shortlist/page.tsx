import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import ShortlistWorkspace from "@/components/ShortlistWorkspace";
import { readMemberSession } from "@/lib/member-session";

export const metadata: Metadata = translateMetadata({
  title: "My shortlist",
  description:
    "Review the profiles you saved and keep a private note on each. Shortlists and notes are visible only to your account; nothing is shared with the profile owner.",
  alternates: { canonical: "https://manavivaha.in/shortlist" },
  // Account-private surface: nothing here should be indexed or cached publicly.
  robots: { index: false, follow: false },
},"/shortlist","te");

// The band's frame depends on the signed-in member's own community, so there is no
// build-time copy of this account-private page.
export const dynamic = "force-dynamic";

export default async function ShortlistPage() {
  const session = await readMemberSession({ timeoutMs: 400 });
  return <ShortlistWorkspace faith={session.state === "signed-in" ? session.faith : ""} />;
}
