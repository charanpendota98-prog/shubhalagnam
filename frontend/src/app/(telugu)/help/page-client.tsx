"use client";

import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { useSupportBot } from "@/components/SupportBotProvider";
import { SUPPORT_TICKET_ROUTE } from "@/lib/policy-facts";

/**
 * /help — one place that points at the answers the site already has.
 *
 * This page owns no new rules: every line links to the page that owns the fact,
 * so a change to a policy does not leave a second copy of it here.
 */
const TOPICS: { href: string; te: string; en: string; teNote: string; enNote: string }[] = [
  { href: "/biodata", te: "వివాహ బయోడేటా", en: "Marriage biodata", teNote: "బయోడేటా PDF తయారు చేసి డౌన్‌లోడ్ చేసుకోండి.", enNote: "Build a biodata PDF and download it." },
  { href: "/safety", te: "భద్రత మరియు మోసాల నివారణ", en: "Safety and fraud prevention", teNote: "ముందుగా డబ్బు అడిగితే ఏం చేయాలి, ప్రొఫైల్‌ను ఎలా నివేదించాలి.", enNote: "What to do about advance-money demands, and how to report a profile." },
  { href: "/requests", te: "రిక్వెస్ట్‌లు", en: "Interest requests", teNote: "మీరు పంపిన, అందుకున్న ఆసక్తి రిక్వెస్ట్‌లు.", enNote: "The interest requests you sent and received." },
  { href: "/refund", te: "రీఫండ్ మరియు రద్దు విధానం", en: "Refund and cancellation", teNote: "చెల్లింపు, రద్దు, రీఫండ్ రిక్వెస్ట్ నిబంధనలు.", enNote: "Payment, cancellation and refund-request terms." },
  { href: "/terms", te: "ఉపయోగ నిబంధనలు", en: "Terms of use", teNote: "ఖాతా, ప్రొఫైల్, చెల్లింపు నిబంధనలు.", enNote: "Account, profile and payment terms." },
  { href: "/privacy", te: "గోప్యతా విధానం", en: "Privacy policy", teNote: "మీ వివరాలు ఎలా వాడుతాం, ఏం పబ్లిక్‌గా కనిపిస్తుంది.", enNote: "How your details are used and what stays public." },
  { href: "/channels", te: "ఛానల్ డైరెక్టరీ", en: "Channel directory", teNote: "ప్రొఫైల్ ఏ ఛానల్‌లలో పోస్ట్ అవుతుంది.", enNote: "Which channels a profile can be posted in." },
  { href: "/status", te: "సైట్ స్టేటస్", en: "Site status", teNote: "ఇప్పుడు ఏమి పని చేస్తోంది అనే లైవ్ చెక్.", enNote: "A live check of what is working right now." },
  { href: "/contact", te: "సంప్రదింపు", en: "Contact", teNote: "ఫిర్యాదు మార్గం.", enNote: "The complaints route." },
];

export default function HelpPageClient() {
  const { lang } = useLang();
  const te = lang === "te";
  const support = useSupportBot();

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 space-y-6">
      <header className="rounded-3xl border border-[#7A0C2E]/20 bg-gradient-to-br from-[#5c1224] via-[#4a1020] to-[#2c0913] p-6 text-white shadow-lg md:p-8">
        <p className="text-xs font-semibold uppercase tracking-widest text-amber-200">
          {te ? "సహాయం" : "Help"}
        </p>
        <h1 className="telugu mt-1 text-2xl font-bold md:text-3xl">
          {te ? "మీకు ఏది కావాలో ఇక్కడ ఎంచుకోండి" : "Find the page that answers it"}
        </h1>
        <p className="telugu mt-2 max-w-2xl text-sm text-amber-100/90">
          {te
            ? "ప్రతి లింక్ ఆ విషయాన్ని నిర్వహించే పేజీకి వెళ్తుంది. నిబంధనలు, రీఫండ్ వివరాలు ఇక్కడ కాపీ చేయము."
            : "Each link opens the page that owns that subject. Terms and refund details are not copied here."}
        </p>
      </header>

      <ul className="space-y-3">
        {TOPICS.map((t) => (
          <li key={t.href} className="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
            <Link href={t.href} className="font-bold text-[#7A0C2E] underline">
              {te ? t.te : t.en}
            </Link>
            <p className="mt-1 text-sm text-stone-700">{te ? t.teNote : t.enNote}</p>
          </li>
        ))}
      </ul>

      <section aria-labelledby="help-unanswered" className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm text-stone-800">
        <h2 id="help-unanswered" className="text-lg font-bold text-[#7A0C2E]">
          {te ? "జవాబు దొరకలేదా?" : "Still stuck?"}
        </h2>
        {/* Every sentence in this box now names something that exists. The ticket form is a
            real page at /support/new that works signed out and shows the reference on screen,
            so it is an anchor in the served HTML rather than a sentence pointing at a label
            ("Support -> Talk to a person") that no page carries. The chat is offered beside it,
            never instead of it, and the label says what it opens in both locales.
            The phone line came off with it: /contact prints a phone only when the deployment
            configures one, and today it configures none. */}
        <p className="mt-2">
          <Link href={SUPPORT_TICKET_ROUTE} className="font-bold text-emerald-700 underline">
            {te ? "ticket ఫారంలో మా team కి రాయండి." : "Write to our team in the ticket form."}
          </Link>{" "}
          {te ? "మీరు రాసినది మా team చదుస్తుంది." : "Our team reads every message."}
        </p>
        {support?.available ? (
          <p className="mt-2">
            {te ? "అఫీషియల్ help సమాచారం నుంచి సమాధానం ఇచ్చే హెల్ప్ chat ఇక్కడే ఉంది. " : "The help chat answers from approved help information on this page. "}
            <button type="button" onClick={() => support.setOpen(true)} className="font-bold text-emerald-700 underline">
              {te ? "సహాయ చాట్ తెరవండి" : "Open the help chat"}
            </button>
          </p>
        ) : null}
        <p className="mt-2">
          {te ? "మమ్మల్ని సంప్రదించే మార్గాలన్నీ సంప్రదింపు పేజీలో ఉన్నాయి." : "The contact page lists every way to reach us."}{" "}
          <Link href="/contact" className="font-bold underline">
            {te ? "సంప్రదింపు" : "Contact"}
          </Link>
        </p>
      </section>
    </div>
  );
}
