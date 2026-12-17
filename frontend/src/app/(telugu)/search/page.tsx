import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import SearchIndexPageClient from "./page-client";

export const metadata: Metadata = translateMetadata({
  title: "Search by Profile ID",
  description: "Look up an existing member profile by its ID. Availability depends on profile privacy and account settings.",
  alternates: { canonical: "https://manavivaha.in/search" },
  // A results page, not a destination: it must not compete in the index, but the
  // profiles it links to are followed. The profile page itself (/search/[id])
  // keeps its own metadata and its own robots setting in its own file.
  robots: { index: false, follow: true },
},"/search","te");

export default function SearchIndexPage() {
  return <SearchIndexPageClient />;
}
