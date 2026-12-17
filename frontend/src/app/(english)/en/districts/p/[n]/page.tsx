import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { translateMetadata } from "@/lib/locale-metadata";
import DistrictsPageClient from "@/app/(telugu)/districts/page-client";
import { districtPageCount, districtsPageDescription, districtsPageTitle } from "@/app/(telugu)/districts/page";

export const generateStaticParams = () =>
  Array.from({ length: Math.max(0, districtPageCount() - 1) }, (_, i) => ({ n: String(i + 2) }));

export async function generateMetadata({ params }: { params: Promise<{ n: string }> }): Promise<Metadata> {
  const { n } = await params;
  const page = Number(n);
  if (!Number.isInteger(page) || page < 2 || page > districtPageCount()) return {};
  const path = `/districts/p/${page}`;
  return translateMetadata(
    { title: districtsPageTitle(page, "en"), description: districtsPageDescription(page, "en"), alternates: { canonical: path } },
    path,
    "en",
  );
}

export default async function EnDistrictsPageNumbered({ params }: { params: Promise<{ n: string }> }) {
  const { n } = await params;
  const page = Number(n);
  if (!Number.isInteger(page) || page < 2 || page > districtPageCount()) notFound();
  return <DistrictsPageClient page={page} />;
}
