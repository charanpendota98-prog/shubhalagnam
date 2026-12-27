export const dynamic = "force-dynamic";

import Page from "@/app/(telugu)/account-closed/page";
import { translateMetadata } from "@/lib/locale-metadata";
import type { Metadata } from "next";

/* The English address renders the same screen, told which language it is on. The screen
 * used to hardcode its own language, so /en/account-closed served a Telugu heading on an
 * English URL - the one page a member is sent to when their account closes.
 *
 * It carries its own metadata for the same reason: inheriting the root layout left this
 * address with the layout's Telugu title and no canonical of its own. */
export const metadata: Metadata = translateMetadata({
  robots: { index: false, follow: false },
}, "/account-closed", "en");

export default function EnglishAccountClosed() {
  return <Page lang="en" />;
}
