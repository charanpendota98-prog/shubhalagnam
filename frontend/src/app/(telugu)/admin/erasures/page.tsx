import type { Metadata } from "next";
import { controlVerdict } from "@/lib/control-page";
import SessionUnchecked from "@/components/SessionUnchecked";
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
  const verdict = await controlVerdict();
  /* "Could not check" is not "does not exist": an owner whose backend hiccuped gets a sentence
     about the hiccup and a retry, not the 404 document. */
  if (verdict === "unknown") return <SessionUnchecked />;
  if (verdict !== "verified") return <MissingPage />;
  return <AdminErasuresClient />;
}
