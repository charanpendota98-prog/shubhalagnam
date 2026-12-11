import type { Metadata } from "next";
import { requireControlPage } from "@/lib/control-page";
import MissingPage from "@/app/(telugu)/not-found";
import GrowthClient from "./growth-client";

/** Internal ops dashboard — excluded from search indexing. */
export const metadata: Metadata = {
  robots: { index: false, follow: false },
};

export default async function GrowthPage() {
  if (!(await requireControlPage())) return <MissingPage />;
  return <GrowthClient />;
}
