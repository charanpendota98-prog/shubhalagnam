/**
 * The 404 panel, rendered on the server.
 *
 * This used to live inside not-found.tsx as a client component: it read the language
 * from useLang() and set the document title in a useEffect. A 404 boundary that only
 * exists in the browser is not in the served body, so Next answered every 404 with its
 * HTTP-error shell - the right status, the nearest layout's title, and no <h1> at all -
 * and the page corrected itself only after hydration. Crawlers, link previews and any
 * reader of the served bytes saw a document that never said the address was missing.
 *
 * The language is a prop now, so each locale group's not-found.tsx can be a server
 * component and the title line and the <h1> are in the first byte of HTML.
 */
import "@/components/private-fallback.css";
import Link from "@/components/LocaleLink";
import { FileQuestion, Heart, Home, Megaphone, UserPlus } from "lucide-react";

export default function NotFoundPanel({ lang }: { lang: "te" | "en" }) {
  /* Both languages are in the served bytes and CSS shows the one html[data-lang]
     names. The panel is a server component on purpose (see the note above), so an
     in-place language switch cannot re-render it; before this, tapping English on
     a 404 changed the chrome and left the message in the language it arrived in. */
  return (
    <div className="mv-private-fallback mv-missing-page mx-auto max-w-xl px-4 py-16 pb-24 text-center">
      <FileQuestion aria-hidden="true" className="mx-auto h-12 w-12 text-maroon" />
      <h1 className="mt-3 text-2xl font-extrabold text-[#7A0C2E]">
        <span className="mv-i18n-te">ఈ పేజీ దొరకలేదు (404)</span><span className="mv-i18n-en">This page was not found (404)</span>
      </h1>
      <p className="mt-2 text-slate-600">
        <span className="mv-i18n-te">ఈ చిరునామాలో పేజీ అందుబాటులో లేదు. లింక్‌ను చెక్ చేయండి లేదా కింది ఎంపికలను ఉపయోగించండి.</span><span className="mv-i18n-en">No page is available at this address. Check the link or use the options below.</span>
      </p>
      <div className="mt-6 flex flex-wrap justify-center gap-2">
        <Link href="/" className="rounded-xl bg-[#7A0C2E] px-4 py-2 font-semibold text-white">
          <Home aria-hidden="true" className="mr-2 h-4 w-4 shrink-0" /><span className="mv-i18n-te">హోమ్</span><span className="mv-i18n-en">Home</span>
        </Link>
        <Link href="/matches" className="rounded-xl border border-[#7A0C2E] px-4 py-2 font-semibold text-[#7A0C2E]">
          <Heart aria-hidden="true" className="mr-2 h-4 w-4 shrink-0" /><span className="mv-i18n-te">సంబంధాలు</span><span className="mv-i18n-en">Matches</span>
        </Link>
        <Link href="/register" className="rounded-xl border border-[#7A0C2E] px-4 py-2 font-semibold text-[#7A0C2E]">
          <UserPlus aria-hidden="true" className="mr-2 h-4 w-4 shrink-0" /><span className="mv-i18n-te">ఉచితంగా ఎంటర్ చేయండి</span><span className="mv-i18n-en">Register FREE</span>
        </Link>
        <Link href="/channels" className="rounded-xl border border-slate-300 px-4 py-2 font-semibold text-slate-700">
          <Megaphone aria-hidden="true" className="mr-2 h-4 w-4 shrink-0" /><span className="mv-i18n-te">ఛానళ్లు</span><span className="mv-i18n-en">Channels</span>
        </Link>
      </div>
    </div>
  );
}
