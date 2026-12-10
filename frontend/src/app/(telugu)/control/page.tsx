
/**
 * 🎛️ CONTROL PORTAL HOME — advanced operations dashboard.
 * Owner + worker (RBAC), real backend analytics + actions via session cookie.
 */
import { redirect } from "next/navigation";
import Dashboard from "@/components/control/Dashboard";
import { hasControlSession } from "@/lib/control-page";

export default async function ControlHome() {
  if (!(await hasControlSession())) redirect("/control/login");
  return <Dashboard />;
}
