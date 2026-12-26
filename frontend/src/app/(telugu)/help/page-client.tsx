"use client";

import Link from "@/components/LocaleLink";
import { useSupportBot } from "@/components/SupportBotProvider";
import { useLang } from "@/lib/lang";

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
        <p className="mt-2">
          {te
            ? "ఇక్కడ హెల్ప్ chat తెరవండి. ఇది అఫీషియల్ help సమాచారం నుంచి మాత్రమే సమాధానం ఇస్తుంది. మీకు ఒక వ్యక్తి కావాలంటే, chat లో మీ ప్రశ్నను మా team కి టికెట్ గా పంపుతాం."
            : "Open the help chat here. It answers from approved help information. If you need a person, the chat passes your question to our team as a ticket."}{" "}
          {/* This sentence promises a ticket "right here", and until now the only control in it
              was a link to /help - the page the visitor is already on, so following it reloaded
              the same page and no ticket could be raised. The panel behind the header launcher
              is where a ticket is actually raised, so the control opens that instead.

              The sentence now describes what the tap does and stops promising a ticket on it.
              The old sentence promised a reply within 24 hours; nothing on the ticket path
              honours a 24-hour commitment - the only one in the product is in ecosystem3.py
              for complaints - so it is gone rather than carried over.

              Both strings are the launcher's own, so the sentence and the button say the same
              thing: "Open help chat" / "హెల్ప్ chat తెరవండి" from SiteHeader.tsx:532. The
              second sentence reuses the panel's own disclosure wording for what answers -
              "అఫీషియల్ help సమాచారం నుంచి మాత్రమే" from SupportBot.tsx:222 - because that is the
              sentence a member already reads inside the chat. */}
          <button
            type="button"
            onClick={() => support?.setOpen(true)}
            className="focus-brand min-h-11 font-bold text-emerald-700 underline"
          >
            {te ? "హెల్ప్ chat తెరవండి" : "Open help chat"}
          </button>
        </p>
        <p className="mt-2">
          {te ? "ఫోన్ సహాయం కోసం సంప్రదింపు పేజీ చూడండి." : "For phone support see the contact page."}{" "}
          <Link href="/contact" className="font-bold underline">
            {te ? "సంప్రదింపు" : "Contact"}
          </Link>
          {/* No "Help centre" link here. It pointed at SUPPORT_ROUTE, which is "/help" - the
              page this box is already on - so the one control in the content that promised
              somewhere to go took the visitor in a circle. That is the defect this branch
              exists to remove, and it survived the first pass because the button above it
              was the one being fixed. Contact stays: it is a different page and a real one. */}
        </p>
      </section>
    </div>
  );
}
