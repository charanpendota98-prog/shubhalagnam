import type { Metadata } from "next";
import { controlVerdict } from "@/lib/control-page";
import SessionUnchecked from "@/components/SessionUnchecked";
import MissingPage from "@/app/(telugu)/not-found";
import Dashboard from "@/components/control/Dashboard";

/** Compatibility route for the session-authenticated control dashboard. */
export const metadata: Metadata = {
  robots: { index: false, follow: false },
};

export default async function AdminPage() {
  const verdict = await controlVerdict();
  /* "Could not check" is not "does not exist": an owner whose backend hiccuped gets a sentence
     about the hiccup and a retry, not the 404 document. */
  if (verdict === "unknown") return <SessionUnchecked />;
  if (verdict !== "verified") return <MissingPage />;
  return <Dashboard />;
}
