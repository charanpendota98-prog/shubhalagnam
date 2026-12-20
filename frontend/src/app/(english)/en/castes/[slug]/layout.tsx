import type { Metadata } from "next";
import { parseSlug } from "@/lib/seo-pages";

/**
 * The English 404 states its own title.
 *
 * translateMetadata hands back the Telugu original when the concrete path is not a key
 * in the copy map, which is how the English 404 served a Telugu title over an English
 * document. The English route says its own words instead of translating a sentence that
 * has no key.
 */
export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  if (!parseSlug(slug)) return { title: "Page not found", alternates: { canonical: null } };
  return {};
}

export default function EnCastesSlugLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
