import { redirect } from "next/navigation";
import Dashboard from "@/components/control/Dashboard";
import { controlVerdict } from "@/lib/control-page";
import SessionUnchecked from "@/components/SessionUnchecked";
import { translateMetadata } from "@/lib/locale-metadata";

/**
 * English control portal home.
 *
 * The Telugu page at /control sends a signed-out visitor to /control/login. This
 * page used to re-export it, so an English visitor was redirected to the Telugu
 * login route and lost their language. Same gate, same session check, correct
 * destination.
 */
export const metadata = translateMetadata({ robots: { index: false, follow: false } }, "/control", "en");

export default async function EnControlHome() {
  const verdict = await controlVerdict();
  /* A backend that could not answer must not send a signed-in owner to the login form: that is
     the same false sentence in a different shape. */
  if (verdict === "unknown") return <SessionUnchecked lang="en" />;
  if (verdict !== "verified") redirect("/en/control/login");
  return <Dashboard />;
}
