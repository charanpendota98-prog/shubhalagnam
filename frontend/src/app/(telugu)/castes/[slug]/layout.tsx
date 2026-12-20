import type { Metadata } from "next";
import { parseSlug } from "@/lib/seo-pages";
import { translateMetadata } from "@/lib/locale-metadata";

/**
 * A slug that is not a community page has to answer 404 with a document that says so.
 *
 * The page already calls notFound() when parseSlug() returns null, but a page that
 * throws it has its metadata discarded: the served 404 fell back to the root layout's
 * site title, naming the whole site instead of the failure. A segment layout keeps its
 * metadata on that path, which is why /org/[slug] and /p/[slug] declare theirs here too.
 */
const notFoundMetadata: Metadata = {
  title: "పేజీ కనబడలేదు",
  alternates: { canonical: null },
};

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  if (!parseSlug(slug)) {
    return translateMetadata(notFoundMetadata, "/castes/" + encodeURIComponent(String(slug || "")), "te");
  }
  // A real community page keeps the page's own metadata; this returns nothing to merge.
  return {};
}

export default function CastesSlugLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
