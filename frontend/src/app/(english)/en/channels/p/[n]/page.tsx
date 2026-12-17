import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { translateMetadata } from "@/lib/locale-metadata";
import { ALL_CHANNELS } from "@/lib/channels";
import { DIRECTORY_PAGE_SIZE, paginate } from "@/lib/pagination";
import ChannelsPageClient from "@/app/(telugu)/channels/page-client";
import { channelsPageDescription, channelsPageTitle } from "@/app/(telugu)/channels/page";

const totalPages = () => paginate(ALL_CHANNELS, 1, DIRECTORY_PAGE_SIZE).totalPages;

export const generateStaticParams = () =>
  Array.from({ length: Math.max(0, totalPages() - 1) }, (_, i) => ({ n: String(i + 2) }));

export async function generateMetadata({ params }: { params: Promise<{ n: string }> }): Promise<Metadata> {
  const { n } = await params;
  const page = Number(n);
  if (!Number.isInteger(page) || page < 2 || page > totalPages()) return {};
  const path = `/channels/p/${page}`;
  return translateMetadata(
    {
      title: channelsPageTitle(page, "en"),
      description: channelsPageDescription(page, "en"),
      alternates: { canonical: path },
    },
    path,
    "en",
  );
}

export default async function EnChannelsPageNumbered({ params }: { params: Promise<{ n: string }> }) {
  const { n } = await params;
  const page = Number(n);
  if (!Number.isInteger(page) || page < 2 || page > totalPages()) notFound();
  return <ChannelsPageClient page={page} />;
}
