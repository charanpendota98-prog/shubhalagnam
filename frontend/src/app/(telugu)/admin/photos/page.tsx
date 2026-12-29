import type { Metadata } from "next";
import { controlVerdict } from "@/lib/control-page";
import SessionUnchecked from "@/components/SessionUnchecked";
import MissingPage from "@/app/(telugu)/not-found";
import AdminPhotosClient from "./photos-client";

/**
 * Private moderation queue. The route itself stays reachable for the session
 * holder, but it must never appear in search results, so it is marked noindex
 * rather than left to inherit the site default.
 */
export const metadata: Metadata = {
  robots: { index: false, follow: false },
};

export default async function AdminPhotosPage() {
  const verdict = await controlVerdict();
  /* "Could not check" is not "does not exist": an owner whose backend hiccuped gets a sentence
     about the hiccup and a retry, not the 404 document. */
  if (verdict === "unknown") return <SessionUnchecked />;
  if (verdict !== "verified") return <MissingPage />;
  return <AdminPhotosClient />;
}
