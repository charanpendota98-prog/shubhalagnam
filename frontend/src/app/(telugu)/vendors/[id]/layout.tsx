import type { Metadata } from "next";
import { VENDOR_NOT_FOUND } from "@/lib/entity-miss.mjs";
import { serverRead } from "@/lib/server-read.mjs";
import NotFoundPanel from "@/components/NotFoundPanel";
import "@/components/private-fallback.css";
import "@/app/(telugu)/resilience.css";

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
    const res = await serverRead(`${BACKEND}/api/vendors/${safeId}`);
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
 * exist" would be a worse lie than the one being fixed. A backend that never answers is the
 * same "unknown" on a deadline (lib/server-read.mjs), so the page renders instead of waiting.
 */
export async function vendorState(id: string): Promise<"exists" | "missing" | "unknown"> {
  try {
    const res = await serverRead(`${BACKEND}/api/vendors/${encodeURIComponent(id)}`);
    if (res.status === 404) {
      /* The same rule the proxy and the search route use: only a 404 that names a missing
         vendor counts. The live API says {"detail":"Active vendor listing not found"}; a 404
         that says something else - a proxy page, a CDN error, a backend that does not serve
         the path - is unknown and the page renders, because telling a member a real vendor
         does not exist is worse than one extra lookup. */
      const body = await res.text();
      return VENDOR_NOT_FOUND.test(body) ? "missing" : "unknown";
    }
    if (!res.ok) return "unknown";
    const data = await res.json();
    return data?.vendor ? "exists" : "missing";
  } catch {
    return "unknown";
  }
}

export default async function VendorDetailLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ id: string }>;
}) {
  /* The 404 STATUS is decided in src/proxy.ts, not thrown here. Measured on a production
     build: a notFound() thrown from this layout serves Next's bare framework error document
     - no lang attribute, no header, no nav - because this app has two root layouts and no
     shared one. The proxy answers 404 and the page renders the app's own document, so this
     layout only names the page in the tab. Two mechanisms setting one status was the bug.
     The body is the app's own not-found panel, rendered here on the server, so a visitor and
     a crawler get the same 404 document the catch-all serves - not the vendor page's empty
     shell with its "Vendor details" heading over nothing. */
  const p = await params;
  if ((await vendorState(String(p.id || ""))) === "missing") return <NotFoundPanel lang="te" />;
  return <>{children}</>;
}

import {translateMetadata} from "@/lib/locale-metadata";
export async function generateMetadata({params}:{params:Promise<{id:string}>}){
  const p=await params;
  // A vendor id that does not exist renders the not-found boundary (see vendorState above);
  // name that page for what it is instead of leaving the directory listing's own title on it.
  if ((await vendorState(String(p.id||""))) === "missing") {
    /* The title says what happened; the description still describes the directory, because a
       404 on a vendor address should not downgrade the route to the site-wide description -
       the landing copy is what this route is for, and the fallback below is the layout's own
       vendor-flavoured text rather than an invented one. */
    const fallback = await originalMetadata({params:Promise.resolve(p)});
    return translateMetadata({...fallback, title:"పేజీ కనబడలేదు", alternates:{canonical:null}}, "/vendors/"+encodeURIComponent(p.id), "te");
  }
  return translateMetadata(await originalMetadata({params:Promise.resolve(p)}),"/vendors/"+encodeURIComponent(p.id),"te");}
