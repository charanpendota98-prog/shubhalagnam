
/**
 * 🎛️ CONTROL PORTAL HOME — advanced operations dashboard.
 * Owner + worker (RBAC), real backend analytics + actions via session cookie.
 */
import { redirect } from "next/navigation";
import Dashboard from "@/components/control/Dashboard";
import { controlVerdict } from "@/lib/control-page";
import SessionUnchecked from "@/components/SessionUnchecked";

export default async function ControlHome() {
  const verdict = await controlVerdict();
  /* A backend that could not answer must not send a signed-in owner to the login form: that is
     the same false sentence in a different shape. */
  if (verdict === "unknown") return <SessionUnchecked lang="te" />;
  if (verdict !== "verified") redirect("/control/login");
  return <Dashboard />;
}
