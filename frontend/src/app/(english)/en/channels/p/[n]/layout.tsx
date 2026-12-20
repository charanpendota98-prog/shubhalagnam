import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ALL_CHANNELS } from "@/lib/channels";
import { DIRECTORY_PAGE_SIZE, paginate } from "@/lib/pagination";

const totalPages = () => paginate(ALL_CHANNELS, 1, DIRECTORY_PAGE_SIZE).totalPages;

/* The status is right and Next already emits noindex for a 404, but an empty metadata
   object left the tab reading the site's home title ("Telugu Matrimony & Matchmaking"),
   which looks like a working page to anyone who does not read the body. Measured on live
   ba9a4b5e, this route answered 404 with the home title. A page's own generateMetadata is
   discarded when the page throws notFound(), so the check lives here in the layout: this
   segment's metadata is the one the not-found boundary keeps. */
export async function generateMetadata({ params }: { params: Promise<{ n: string }> }): Promise<Metadata> {
  const p = await params;
  if (!Number.isInteger(Number(p.n)) || Number(p.n) < 2 || Number(p.n) > totalPages()) return { title: "Page not found" };
  return {};
}

export default async function NotFindable({ children, params }: { children: React.ReactNode; params: Promise<{ n: string }> }) {
  const p = await params;
  if (!Number.isInteger(Number(p.n)) || Number(p.n) < 2 || Number(p.n) > totalPages()) notFound();
  return <>{children}</>;
}
