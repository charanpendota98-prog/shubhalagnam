
/**
 * 👷 WORKER WORKSPACE — same advanced dashboard, RBAC hides owner-only tabs
 * (revenue + audit). Workers see overview, profile queue and moderation reports.
 */
import Dashboard from "@/components/control/Dashboard";
import { controlVerdict } from "@/lib/control-page";
import SessionUnchecked from "@/components/SessionUnchecked";
import MissingPage from "@/app/(telugu)/not-found";

export default async function Workspace() {
  const verdict = await controlVerdict();
  /* "Could not check" is not "does not exist": an owner whose backend hiccuped gets a sentence
     about the hiccup and a retry, not the 404 document. */
  if (verdict === "unknown") return <SessionUnchecked />;
  if (verdict !== "verified") return <MissingPage />;
  return <Dashboard />;
}
