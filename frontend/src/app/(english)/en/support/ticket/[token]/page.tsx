import Page from "@/app/(telugu)/support/ticket/[token]/page";
import type { Metadata } from "next";

/**
 * The token page in English. Both halves are refused here as well: noindex, and no caching of
 * a page whose address is the only credential it has.
 */
export const metadata: Metadata = {
  title: { absolute: "Your ticket · Mana Vivaha" },
  robots: { index: false, follow: false, nocache: true },
};

export default Page;
