// The account shell must not be prerendered. A prerendered /me or /requests is one
// build-time copy of a per-member page: it is served from the shared cache to every
// visitor, signed in or not, and it is the copy that carries no member state at all.
export const dynamic = "force-dynamic";

import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import MePageClient from "./page-client";

export const metadata: Metadata = translateMetadata({
  title: "My Account & Profile",
  description: "Manage your profile, privacy settings, account requests, and available member tools.",
  alternates: { canonical: "https://manavivaha.in/me" },
  robots: { index: false, follow: false },
},"/me","te");

export default function MePage() {
  return <MePageClient />;
}
