import type { Metadata } from "next";

const SITE = process.env.SITE_URL || "https://manavivaha.in";
const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000";

async function originalMetadata({
  params,
}: {
  params: Promise<{ id: string }>;
}): Promise<Metadata> {
  const { id } = await params;
  const safeId = encodeURIComponent(id || "");
  const canonical = `${SITE}/vendors/${safeId}`;
  try {
    const res = await fetch(`${BACKEND}/api/vendors/${safeId}`, { next: { revalidate: 300 } });
    if (res.ok) {
      const data = await res.json();
      const v = data?.vendor;
      if (v?.business_name) {
        const title = `${v.business_name} — ${v.category_en || v.category || "Wedding Vendor"}`;
        const description =
          (v.about || "").slice(0, 155) ||
          `${v.business_name} (${v.city || v.district || "Telangana & AP"}) — wedding vendor directory listing on Mana Vivaha.`;
        return {
          title,
          description,
          alternates: { canonical },
          openGraph: { title, description, url: canonical, type: "website" },
        };
      }
    }
  } catch {
    /* backend offline during static build — fall back to clean canonical */
  }
  return {
    title: "Wedding Vendor Directory Listing",
    description: "Explore Telugu wedding service vendors across Telangana and Andhra Pradesh on Mana Vivaha.",
    alternates: { canonical },
  };
}

/**
 * A vendor id that does not exist answered 200 with the directory's own title ("Wedding Vendor
 * Directory Listing") - measured on live ba9a4b5e: /vendors/does-not-exist returned 200 while
 * /p/999999999, /blog/nope, /castes/nope-bride, /stories/nope and /events/nope all returned 404.
 * A crawler indexes that page and a member following a stale link is told the directory is the
 * listing.
 *
 * Only a definitive 404 from the API becomes a 404 here. A backend that is down or answers 500
 * returns null and the page renders as before: turning an outage into "this vendor does not
 * exist" would be a worse lie than the one being fixed.
 */
export async function vendorState(id: string): Promise<"exists" | "missing" | "unknown"> {
  try {
    const res = await fetch(`${BACKEND}/api/vendors/${encodeURIComponent(id)}`, { next: { revalidate: 300 } });
    if (res.status === 404) return "missing";
    if (!res.ok) return "unknown";
    const data = await res.json();
    return data?.vendor ? "exists" : "missing";
  } catch {
    return "unknown";
  }
}

export default async function VendorDetailLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  /* The 404 STATUS is decided in src/proxy.ts, not thrown here. Measured on a production
     build: a notFound() thrown from this layout serves Next's bare framework error document
     - no lang attribute, no header, no nav - because this app has two root layouts and no
     shared one. The proxy answers 404 and the page renders the app's own document, so this
     layout only names the page in the tab. Two mechanisms setting one status was the bug. */
  return <>{children}</>;
}

import {translateMetadata} from "@/lib/locale-metadata";
export async function generateMetadata({params}:{params:Promise<{id:string}>}){
  const p=await params;
  // A vendor id that does not exist renders the not-found boundary (see vendorState above);
  // name that page for what it is instead of leaving the directory listing's own title on it.
  if ((await vendorState(String(p.id||""))) === "missing") return translateMetadata({title:"పేజీ కనబడలేదు", alternates:{canonical:null}},"/vendors/"+encodeURIComponent(p.id),"te");
  return translateMetadata(await originalMetadata({params:Promise.resolve(p)}),"/vendors/"+encodeURIComponent(p.id),"te");}
