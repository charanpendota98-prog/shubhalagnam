import type { Metadata } from "next";
import { controlVerdict } from "@/lib/control-page";
import SessionUnchecked from "@/components/SessionUnchecked";
import MissingPage from "@/app/(telugu)/not-found";
import GrowthClient from "./growth-client";

/** Internal ops dashboard — excluded from search indexing. */
export const metadata: Metadata = {
  robots: { index: false, follow: false },
};

export default async function GrowthPage() {
  const verdict = await controlVerdict();
  /* "Could not check" is not "does not exist": an owner whose backend hiccuped gets a sentence
     about the hiccup and a retry, not the 404 document. */
  if (verdict === "unknown") return <SessionUnchecked />;
  if (verdict !== "verified") return <MissingPage />;
  return <GrowthClient />;
}
