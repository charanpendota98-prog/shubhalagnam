import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { translateMetadata } from "@/lib/locale-metadata";
import DirectoryPage from "@/app/(telugu)/castes/directory";
import { castesPageCount, castesPageDescription, castesPageTitle } from "@/app/(telugu)/castes/page";

export const generateStaticParams = () =>
  Array.from({ length: Math.max(0, castesPageCount() - 1) }, (_, i) => ({ n: String(i + 2) }));

export async function generateMetadata({ params }: { params: Promise<{ n: string }> }): Promise<Metadata> {
  const { n } = await params;
  const page = Number(n);
  if (!Number.isInteger(page) || page < 2 || page > castesPageCount()) return {};
  const path = `/castes/p/${page}`;
  return translateMetadata(
    { title: castesPageTitle(page, "en"), description: castesPageDescription(page, "en"), alternates: { canonical: path } },
    path,
    "en",
  );
}

export default async function EnCastesPageNumbered({ params }: { params: Promise<{ n: string }> }) {
  const { n } = await params;
  const page = Number(n);
  if (!Number.isInteger(page) || page < 2 || page > castesPageCount()) notFound();
  return <DirectoryPage lang="en" page={page} />;
}
