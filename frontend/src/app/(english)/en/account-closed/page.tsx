export const dynamic = "force-dynamic";

import Page from "@/app/(telugu)/account-closed/page";

/* The English address renders the same screen, told which language it is on. The screen
 * used to hardcode its own language, so /en/account-closed served a Telugu heading on an
 * English URL - the one page a member is sent to when their account closes. */
export default function EnglishAccountClosed() {
  return <Page lang="en" />;
}
