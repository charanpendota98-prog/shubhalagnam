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
          openGraph: {
            title,
            description,
            url: canonical,
            type: "website",
            // A vendor shares their own listing into the groups where bookings are made,
            // so the card names the business. The route answers with the site card for a
            // listing that has gone inactive or expired, which is why this is declared
            // only for a vendor that was actually found.
            images: [{ url: `${SITE}/api/og/vendor/${safeId}.png`, width: 1200, height: 630, alt: title }],
          },
          twitter: { card: "summary_large_image", title, description, images: [`${SITE}/api/og/vendor/${safeId}.png`] },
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

export default function VendorDetailLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}

import {translateMetadata} from "@/lib/locale-metadata";
export async function generateMetadata({params}:{params:Promise<{id:string}>}){const p=await params;return translateMetadata(await originalMetadata({params:Promise.resolve(p)}),"/vendors/"+encodeURIComponent(p.id),"te");}
