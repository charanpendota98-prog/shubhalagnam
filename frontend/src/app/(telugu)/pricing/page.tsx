import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import { loadPricingSnapshot } from "@/lib/pricing-snapshot.mjs";
import PricingPageClient, { type PricingSnapshot } from "./page-client";

export const dynamic = "force-dynamic";

export const metadata: Metadata = translateMetadata({
  // No price in the title or description: the page's own cards carry the
  // numbers, and a tab title that quotes a price goes stale the moment a price
  // moves or a plan stops being sold.
  title: "Pricing & plans",
  description: "What each plan includes. Free registration includes the first 3 interest requests; add-ons and sponsored services are separate. Contact access follows profile-owner acceptance.",
  alternates: { canonical: "https://manavivaha.in/pricing" },
},"/pricing","te");

export default async function PricingPage() {
  const snapshot: PricingSnapshot = await loadPricingSnapshot(process.env.BACKEND_URL || "http://localhost:8000");
  return <PricingPageClient snapshot={snapshot} />;
}
