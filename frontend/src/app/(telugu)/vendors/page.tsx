import {translateMetadata} from "@/lib/locale-metadata";
import {getLocalizedPageMetadata} from "@/lib/metadata-i18n";
import {vendorListingCount} from "@/lib/vendor-count";
import type { RouteLocale } from "@/lib/locale-path";
import type { Metadata } from "next";
import VendorDirectory from "./vendor-directory";

/* The head follows the same live count as the page body. While the directory has no
   listings the title and description say what the page is - a place for wedding
   businesses to be listed - instead of how many categories it covers, and the
   eighteen-category framing returns on its own the day one listing is live.
   Fail-closed: an unreadable count is zero, the same rule as the sitemap entry. */
export async function vendorsMetadata(lang: RouteLocale): Promise<Metadata> {
  const count = await vendorListingCount();
  const copy = getLocalizedPageMetadata(count > 0 ? "/vendors" : "/vendors/empty", lang) ?? undefined;
  return translateMetadata({ alternates: { canonical: "https://manavivaha.in/vendors" } }, "/vendors", lang, copy);
}

export const generateMetadata = () => vendorsMetadata("te");

export const dynamic = "force-dynamic";

export default function VendorsPage() {
  return <VendorDirectory lang="te" />;
}
