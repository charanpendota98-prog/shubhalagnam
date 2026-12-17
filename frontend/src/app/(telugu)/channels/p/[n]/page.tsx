import type { Metadata } from "next";
import { notFound } from "next/navigation";
import ChannelsPageClient from "../../page-client";
import { ALL_CHANNELS } from "@/lib/channels";
import { DIRECTORY_PAGE_SIZE, paginate } from "@/lib/pagination";
import { channelsPageDescription, channelsPageTitle } from "../../page";

/**
 * /channels/page/2 onward: its own URL, its own slice of entries in the HTML,
 * self-canonical, and linked from its neighbours by plain anchors. Page one
 * stays at /channels, so this route starts at two and /channels/page/1 is not a
 * duplicate of it.
 */
const totalPages = () => paginate(ALL_CHANNELS, 1, DIRECTORY_PAGE_SIZE).totalPages;

export const generateStaticParams = () =>
  Array.from({ length: Math.max(0, totalPages() - 1) }, (_, i) => ({ n: String(i + 2) }));

export async function generateMetadata({ params }: { params: Promise<{ n: string }> }): Promise<Metadata> {
  const { n } = await params;
  const page = Number(n);
  if (!Number.isInteger(page) || page < 2 || page > totalPages()) return {};
  const path = `/channels/p/${page}`;
  return {
    title: channelsPageTitle(page, "te"),
    description: channelsPageDescription(page, "te"),
    alternates: {
      canonical: path,
      languages: { "te-IN": path, "en-IN": `/en${path}`, "x-default": path },
    },
  };
}

export default async function ChannelsPageNumbered({ params }: { params: Promise<{ n: string }> }) {
  const { n } = await params;
  const page = Number(n);
  if (!Number.isInteger(page) || page < 2 || page > totalPages()) notFound();
  return <ChannelsPageClient page={page} />;
}
