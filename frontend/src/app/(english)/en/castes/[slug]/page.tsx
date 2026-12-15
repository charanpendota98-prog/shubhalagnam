import Page, { buildCasteMetadata } from "@/app/(telugu)/castes/[slug]/page";
import { translateMetadata } from "@/lib/locale-metadata";

/**
 * The English route builds its own English copy instead of copying the Telugu
 * route's title and description. Canonical, hreflang and the OG card come from
 * translateMetadata, the same helper every other translated route uses.
 */
export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const base = await buildCasteMetadata(String(slug || ""), "en");
  return translateMetadata(base, `/castes/${encodeURIComponent(String(slug || ""))}`, "en");
}

export default Page;
