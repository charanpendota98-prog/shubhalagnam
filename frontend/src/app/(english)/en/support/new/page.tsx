import NewPublicTicket from "@/app/(telugu)/support/new/page-client";
import { translateMetadata } from "@/lib/locale-metadata";
import type { Metadata } from "next";

/**
 * The English face of the same no-session form. It carries its own noindex rather than
 * inheriting it: each page file owns its metadata, so a mirror that only re-exported the
 * component would be indexable at /en/support/new while the Telugu one is not.
 */
export const metadata: Metadata = translateMetadata({
  robots: { index: false, follow: false },
}, "/support/new", "en");

export default NewPublicTicket;
