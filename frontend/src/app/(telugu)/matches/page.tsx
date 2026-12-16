import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import { Suspense } from "react";
import MatchesPageClient from "./page-client";
import SignedOutMatchCount from "./SignedOutMatchCount";

export const metadata: Metadata = translateMetadata({
  title: "Matrimony Matches & Profile Search",
  description: "Search member-submitted profiles using available community, district, education, work, and traditional-reference filters. Profile details are not independently verified.",
  alternates: { canonical: "https://manavivaha.in/matches" },
  // Filter state and member results are dynamic; keep this utility page out of the index.
  robots: { index: false, follow: false },
},"/matches","te");

// First-paint hint, not a session check. The member session cookie is HttpOnly,
// so this page cannot know who is asking until the client probe answers; but the
// login response also sets mv_member_csrf, which is readable by design (the
// frontend sends it back as X-CSRF-Token) and expires with the session. Its
// presence is enough to keep the sign-in card off the first frame for a member,
// while a visitor with no session gets the sign-in card in the HTML they were
// served, without waiting for any request. The probe still decides the real
// answer: a stale hint only costs one more moment of the loading skeleton, and
// can never show results to a signed-out visitor.
const MEMBER_HINT_SCRIPT =
  "try{if(document.cookie.split(';').some(function(c){return c.trim().indexOf('mv_member_csrf=')===0;})){document.documentElement.classList.add('mv-member-hint');}}catch(e){}";

export default async function MatchesPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  // MT-08: the count is computed on the server, in this request, and streamed into
  // the results area. The fallback is empty, so a visitor whose count never arrives
  // sees the gate card and the search box without a count line, not a spinner.
  const countSlot = (
    <Suspense fallback={null}>
      <SignedOutMatchCount searchParams={await searchParams} />
    </Suspense>
  );
  return (
    <>
      <script id="mv-member-hint" dangerouslySetInnerHTML={{ __html: MEMBER_HINT_SCRIPT }} />
      <MatchesPageClient signedOutCountSlot={countSlot} />
    </>
  );
}
