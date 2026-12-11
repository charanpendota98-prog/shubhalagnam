
/**
 * 👷 WORKER WORKSPACE — same advanced dashboard, RBAC hides owner-only tabs
 * (revenue + audit). Workers see overview, profile queue and moderation reports.
 */
import Dashboard from "@/components/control/Dashboard";
import { requireControlPage } from "@/lib/control-page";
import MissingPage from "@/app/(telugu)/not-found";

export default async function Workspace() {
  if (!(await requireControlPage())) return <MissingPage />;
  return <Dashboard />;
}
