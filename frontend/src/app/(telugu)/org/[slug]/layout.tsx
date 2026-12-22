import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { translateMetadata } from "@/lib/locale-metadata";
import { serverRead } from "@/lib/server-read.mjs";

const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000";

/**
 * A portal that does not exist has to answer 404 with a document that says so.
 *
 * The page already called notFound(), but a page that throws it has its own
 * metadata discarded: the served document fell back to the root layout's default
 * title and its "index, follow", next to the boundary's "noindex". Two directives
 * that disagree on a 404, and a title naming the whole site rather than the
 * failure. A segment layout keeps its metadata on that path, which is why /p does
 * this here too.
 *
 * Only the API's explicit 404 counts as missing: an unreachable backend must
 * never turn a live portal into a 404.
 */
async function portalMissing(slug: string): Promise<boolean> {
  try {
    const res = await serverRead(`${BACKEND}/api/orgs/${encodeURIComponent(slug)}`, { revalidate: 60 });
    return res.status === 404;
  } catch {
    return false;
  }
}

// This segment decides for a dead portal: it replaces the shell default rather
// than leaving the shell to speak for a page that does not exist. It sets the title
// and drops the canonical, and deliberately declares NO robots directive: the
// response is a 404, Next emits "noindex" for it, and a second declaration here
// emitted a duplicate tag that read as the page arguing with itself.
const notFoundMetadata: Metadata = {
  title: "పేజీ కనబడలేదు",
  alternates: { canonical: null },
};

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const clean = String(slug || "").trim().toLowerCase();
  const path = "/org/" + encodeURIComponent(slug);
  if (clean && (await portalMissing(clean))) return translateMetadata(notFoundMetadata, path, "te");
  return translateMetadata(
    {
      title: "సమాజ పోర్టల్",
      description:
        "Curated community organization portal displaying approved public profile summaries while keeping contact details strictly owner-controlled.",
    },
    path,
    "te",
  );
}

export default async function OrgSlugLayout({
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
