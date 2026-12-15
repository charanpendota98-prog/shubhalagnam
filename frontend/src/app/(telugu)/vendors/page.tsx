import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import VendorsPageClient from "./page-client";
import { directorySchema } from "@/lib/directory-schema";

const SCHEMA = directorySchema({
  path: "/vendors",
  name: "Wedding Services Directory",
  description: "Listed wedding businesses on Mana Vivaha: catering, photography, venues, decor and more across Telangana and Andhra Pradesh.",
  trail: [
    { name: "Home", item: "https://manavivaha.in/" },
    { name: "Wedding vendors", item: "https://manavivaha.in/vendors" },
  ],
});

export const metadata: Metadata = translateMetadata({
  title: "Wedding Vendor Directory",
  description: "Browse listed businesses offering wedding-related services, including catering, photography, venues, decor, and more.",
  alternates: { canonical: "https://manavivaha.in/vendors" },
},"/vendors","te");

const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000";

/** Read one directory endpoint on the server. Any failure returns null, which
 *  leaves the page in its previous client-fetch behaviour rather than blocking.
 *  The deadline is deliberately short: the directory normally answers in under a
 *  second, so a slow backend must cost a bounded delay and then hand over to the
 *  client fetch instead of holding the page. */
async function readDirectory(path: string): Promise<any | null> {
  try {
    const res = await fetch(`${BACKEND}${path}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(1500),
    });
    if (!res.ok) return null;
    const payload = await res.json();
    return payload && payload.success ? payload : null;
  } catch {
    return null;
  }
}

// The directory is rendered on the server. Without this the first paint is an
// empty shell — a spinner under "All vendors", empty package/add-on cards — until
// the browser has fetched three separate APIs. Listings change when staff
// approve them, so the page is rendered per request instead of being cached.
export const dynamic = "force-dynamic";

export default async function VendorsPage() {
  const [directory, packages, categories] = await Promise.all([
    readDirectory("/api/vendors"),
    readDirectory("/api/vendors/packages"),
    readDirectory("/api/vendors/categories"),
  ]);
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: SCHEMA }} />
      <VendorsPageClient
        initial={{
          directory,
          packages,
          categories: Array.isArray(categories?.categories) ? categories.categories : null,
        }}
      />
    </>
  );
}
