
/**
 * 👷 WORKER WORKSPACE — same advanced dashboard, RBAC hides owner-only tabs
 * (revenue + audit). Workers see overview, profile queue and moderation reports.
 */
import Dashboard from "@/components/control/Dashboard";
import { requireControlPage } from "@/lib/control-page";

export default async function Workspace() {
  await requireControlPage();
  return <Dashboard />;
}
