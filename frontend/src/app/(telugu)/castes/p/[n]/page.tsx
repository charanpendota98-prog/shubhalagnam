import type { Metadata } from "next";
import { notFound } from "next/navigation";
import DirectoryPage from "../../directory";
import { castesPageCount, castesPageDescription, castesPageTitle } from "../../page";

export const generateStaticParams = () =>
  Array.from({ length: Math.max(0, castesPageCount() - 1) }, (_, i) => ({ n: String(i + 2) }));

export async function generateMetadata({ params }: { params: Promise<{ n: string }> }): Promise<Metadata> {
  const { n } = await params;
  const page = Number(n);
  if (!Number.isInteger(page) || page < 2 || page > castesPageCount()) return {};
  const path = `/castes/p/${page}`;
  return {
    title: castesPageTitle(page, "te"),
    description: castesPageDescription(page, "te"),
    alternates: { canonical: path, languages: { "te-IN": path, "en-IN": `/en${path}`, "x-default": path } },
  };
}

export default async function CastesPageNumbered({ params }: { params: Promise<{ n: string }> }) {
  const { n } = await params;
  const page = Number(n);
  if (!Number.isInteger(page) || page < 2 || page > castesPageCount()) notFound();
  return <DirectoryPage lang="te" page={page} />;
}
