import type { Metadata } from "next";
import { requireControlPage } from "@/lib/control-page";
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
  if (!(await requireControlPage())) return <MissingPage />;
  return <AdminPhotosClient />;
}
