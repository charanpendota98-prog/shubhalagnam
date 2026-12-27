import NewPublicTicket from "@/app/(telugu)/support/new/page-client";
import type { Metadata } from "next";

/**
 * The English face of the same no-session form. It carries its own noindex rather than
 * inheriting it: each page file owns its metadata, so a mirror that only re-exported the
 * component would be indexable at /en/support/new while the Telugu one is not.
 */
export const metadata: Metadata = {
  title: { absolute: "Need a person? · Mana Vivaha" },
  robots: { index: false, follow: false },
};

export default NewPublicTicket;
