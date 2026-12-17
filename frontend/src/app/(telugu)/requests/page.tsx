// The account shell must not be prerendered. A prerendered /me or /requests is one
// build-time copy of a per-member page: it is served from the shared cache to every
// visitor, signed in or not, and it is the copy that carries no member state at all.
export const dynamic = "force-dynamic";

import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import RequestsPageClient from "./page-client";

export const metadata: Metadata = translateMetadata({
  title: "Interest Requests Dashboard",
  description: "Review and manage the interest requests you have sent and received.",
  alternates: { canonical: "https://manavivaha.in/requests" },
  robots: { index: false, follow: false },
},"/requests","te");

export default function RequestsPage() {
  return <RequestsPageClient />;
}
