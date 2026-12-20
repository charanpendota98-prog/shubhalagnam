import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { articleBySlug } from "@/lib/blog";

const LEGACY_CHECKLIST_SLUG = "telugu-pelli-guide-checklist";
const CANONICAL_CHECKLIST_SLUG = "telugu-pelli-sambandham-checklist";
const canonicalSlug = (slug: string) => slug === LEGACY_CHECKLIST_SLUG ? CANONICAL_CHECKLIST_SLUG : slug;

/* The status is right and Next already emits noindex for a 404, but an empty metadata
   object left the tab reading the site's home title ("Telugu Matrimony & Matchmaking"),
   which looks like a working page to anyone who does not read the body. Measured on live
   ba9a4b5e, this route answered 404 with the home title. A page's own generateMetadata is
   discarded when the page throws notFound(), so the check lives here in the layout: this
   segment's metadata is the one the not-found boundary keeps. */
export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const p = await params;
  if (!articleBySlug(canonicalSlug(String(p.slug || "")))) return { title: "Page not found" };
  return {};
}

export default async function NotFindable({ children, params }: { children: React.ReactNode; params: Promise<{ slug: string }> }) {
  const p = await params;
  if (!articleBySlug(canonicalSlug(String(p.slug || "")))) notFound();
  return <>{children}</>;
}
