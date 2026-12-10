import type { Metadata } from "next";
import { requireControlPage } from "@/lib/control-page";
import OwnerPageClient from "./page-client";

export const metadata: Metadata = {
  robots: { index: false, follow: false },
};

export default async function OwnerPage() {
  await requireControlPage();
  return <OwnerPageClient />;
}
