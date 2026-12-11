import type { Metadata } from "next";
import { requireControlPage } from "@/lib/control-page";
import MissingPage from "@/app/(telugu)/not-found";
import OwnerPageClient from "./page-client";

export const metadata: Metadata = {
  robots: { index: false, follow: false },
};

export default async function OwnerPage() {
  if (!(await requireControlPage())) return <MissingPage />;
  return <OwnerPageClient />;
}
