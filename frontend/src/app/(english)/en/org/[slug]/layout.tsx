import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { serverRead } from "@/lib/server-read.mjs";

const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000";

/**
 * The English portal route needs its own 404 metadata, because it has no segment layout
 * of its own: the Telugu layout's not-found title never reaches this tree, so an English
 * dead portal fell back to the root layout's site title.
 *
 * Only the API's explicit 404 counts as missing: an unreachable backend must never turn
 * a live portal into a 404.
 */
async function portalMissing(slug: string): Promise<boolean> {
  try {
    const res = await serverRead(`${BACKEND}/api/orgs/${encodeURIComponent(slug)}`, { revalidate: 60 });
    return res.status === 404;
  } catch {
    return false;
  }
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const clean = String(slug || "").trim().toLowerCase();
  if (clean && (await portalMissing(clean))) return { title: "Page not found", alternates: { canonical: null } };
  return {};
}

export default async function EnOrgSlugLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const clean = String(slug || "").trim().toLowerCase();
  if (clean && (await portalMissing(clean))) notFound();
  return <>{children}</>;
}
