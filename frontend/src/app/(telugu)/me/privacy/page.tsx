// The grants screen shows one member's own grants and log, so it must never be
// prerendered: a build-time copy would be served from the shared cache to every
// visitor and would carry no member state at all. Same rule as /me.
export const dynamic = "force-dynamic";

import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import GrantsPageClient from "./page-client";

export const metadata: Metadata = translateMetadata({
  title: "Who can see my birth details and photo",
  description: "Choose, one person at a time, who may see your birth details and your photo, and see who was granted and who looked.",
  alternates: { canonical: "https://manavivaha.in/me/privacy" },
  robots: { index: false, follow: false },
}, "/me/privacy", "te");

export default function GrantsPage() {
  return <GrantsPageClient />;
}
