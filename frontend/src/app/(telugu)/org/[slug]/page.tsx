import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import {notFound} from "next/navigation";
import OrgPortalClient from "./page-client";
import { serverRead } from "@/lib/server-read.mjs";

const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000";

const originalMetadata: Metadata = translateMetadata({
  title: "సమాజ పోర్టల్",
  description:
    "Curated community organization portal displaying approved public profile summaries while keeping contact details strictly owner-controlled.",
},"/org/[slug]","te");

/**
 * A portal that does not exist has to answer 404. Deciding it in the client after
 * hydration sends 200 with a "not found" panel, which search engines keep.
 * Only an explicit 404 from the API is treated as missing: an unreachable backend
 * must never turn a live portal into a 404.
 */
async function portalMissing(slug: string): Promise<boolean> {
  try {
    const res = await serverRead(`${BACKEND}/api/orgs/${encodeURIComponent(slug)}`, { revalidate: 60 });
    // Never infer absence from a malformed or unexpected successful response.
    // Only the API's explicit not-found status is safe to turn into a page 404.
    return res.status === 404;
  } catch {
    return false;
  }
}

export default async function OrgPortalPage({params}:{params:Promise<{slug:string}>}) {
  const {slug} = await params;
  const clean = String(slug || "").trim().toLowerCase();
  if (clean && (await portalMissing(clean))) notFound();
  return <OrgPortalClient />;
}

export async function generateMetadata({params}:{params:Promise<{slug:string}>}){
  const {slug}=await params;
  // The decision and the not-found metadata live in ./layout.tsx: a page that
  // throws notFound() has its own metadata discarded, so this file cannot make
  // the 404 document agree with itself.
  return translateMetadata(originalMetadata,"/org/"+encodeURIComponent(slug),"te");
}
