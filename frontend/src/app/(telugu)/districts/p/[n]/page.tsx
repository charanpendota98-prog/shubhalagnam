import type { Metadata } from "next";
import { notFound } from "next/navigation";
import DistrictsPageClient from "../../page-client";
import { districtPageCount, districtsPageDescription, districtsPageTitle } from "../../page";

export const generateStaticParams = () =>
  Array.from({ length: Math.max(0, districtPageCount() - 1) }, (_, i) => ({ n: String(i + 2) }));

export async function generateMetadata({ params }: { params: Promise<{ n: string }> }): Promise<Metadata> {
  const { n } = await params;
  const page = Number(n);
  if (!Number.isInteger(page) || page < 2 || page > districtPageCount()) return {};
  const path = `/districts/p/${page}`;
  return {
    title: districtsPageTitle(page, "te"),
    description: districtsPageDescription(page, "te"),
    alternates: { canonical: path, languages: { "te-IN": path, "en-IN": `/en${path}`, "x-default": path } },
  };
}

export default async function DistrictsPageNumbered({ params }: { params: Promise<{ n: string }> }) {
  const { n } = await params;
  const page = Number(n);
  if (!Number.isInteger(page) || page < 2 || page > districtPageCount()) notFound();
  return <DistrictsPageClient page={page} />;
}
