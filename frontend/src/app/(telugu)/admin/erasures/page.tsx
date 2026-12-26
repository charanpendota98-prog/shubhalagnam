import type { Metadata } from "next";
import { requireControlPage } from "@/lib/control-page";
import MissingPage from "@/app/(telugu)/not-found";
import AdminErasuresClient from "./erasures-client";

/**
 * Private erasure queue. Owner-only at the API, so a staff session that reaches this
 * route sees the route's refusal rather than a page of nothing.
 *
 * RENDER DEBT, stated so it is not discovered: this page was written and type-checked
 * but has never been rendered, because the box it was built in has no frontend build.
 * The screenshot at 390 and 1280, in both states - a completed erase and a partial one -
 * is owed after the flip.
 */
export const metadata: Metadata = {
  robots: { index: false, follow: false },
};

export default async function AdminErasuresPage() {
  if (!(await requireControlPage())) return <MissingPage />;
  return <AdminErasuresClient />;
}
