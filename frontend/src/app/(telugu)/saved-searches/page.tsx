import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import SavedSearchWorkspace from "@/components/SavedSearchWorkspace";
import { readMemberSession } from "@/lib/member-session";

export const metadata: Metadata = translateMetadata({
  title: "Saved searches & alerts",
  description:
    "Manage the searches you saved, see what is new for each, and control WhatsApp alerts. Alerts are optional and can be turned off at any time.",
  alternates: { canonical: "https://manavivaha.in/saved-searches" },
  // Account-private surface: nothing here should be indexed or cached publicly.
  robots: { index: false, follow: false },
},"/saved-searches","te");

// The band's frame depends on the signed-in member's own community, so there is no
// build-time copy of this account-private page.
export const dynamic = "force-dynamic";

export default async function SavedSearchesPage() {
  const session = await readMemberSession({ timeoutMs: 400 });
  return <SavedSearchWorkspace faith={session.state === "signed-in" ? session.faith : ""} />;
}
