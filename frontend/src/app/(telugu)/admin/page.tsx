import type { Metadata } from "next";
import { requireControlPage } from "@/lib/control-page";
import Dashboard from "@/components/control/Dashboard";

/** Compatibility route for the session-authenticated control dashboard. */
export const metadata: Metadata = {
  robots: { index: false, follow: false },
};

export default async function AdminPage() {
  await requireControlPage();
  return <Dashboard />;
}
