import NewPublicTicket from "./page-client";
import { translateMetadata } from "@/lib/locale-metadata";
import type { Metadata } from "next";

/**
 * A ticket form for people who are not signed in, so it must never be indexed: the page is a way
 * into a support thread, not a destination. The title and description come from the localized
 * table so the server's title is the one the language effect would set anyway.
 */
export const metadata: Metadata = translateMetadata({
  robots: { index: false, follow: false },
}, "/support/new", "te");

export default NewPublicTicket;
