"use client";

import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { complaintClock } from "@/lib/complaint-clocks";
import { POLICY_SUPPORT_EMAIL } from "@/lib/policy-facts";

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
  { href: "/complaint", te: "ఫిర్యాదు", en: "Raise a complaint", teNote: "Login లేకుండా ఫిర్యాదు పెట్టి reference number పొందండి.", enNote: "Raise a complaint without signing in and get a reference number." },
  { href: "/contact", te: "సంప్రదింపు", en: "Contact", teNote: "మమ్మల్ని ఎలా సంప్రదించాలి.", enNote: "How to reach us." },
];

export default function HelpPageClient() {
  const { lang } = useLang();
  const te = lang === "te";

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
            ? `ఫిర్యాదు ఫారంలో మీ ప్రొఫైల్ ID తో రాయండి. ${complaintClock(true)}`
            : `Write it in the complaint form with your profile ID. ${complaintClock(false)}`}{" "}
          <Link href="/complaint" className="font-bold underline">
            {te ? "ఫిర్యాదు ఫారం" : "Complaint form"}
          </Link>
        </p>
        {/* The owner-selected public address, not the deployment-configured one:
            this page's job is to leave a visitor a route, and the configured
            address is empty on a deployment that never set it. The refund policy
            already prints this same address. */}
        <p className="mt-2">
          {te ? "ఇమెయిల్ కూడా వాడవచ్చు:" : "You can also email:"}{" "}
          <Link href={`mailto:${POLICY_SUPPORT_EMAIL}`} className="break-all font-bold text-emerald-700 underline">
            {POLICY_SUPPORT_EMAIL}
          </Link>
        </p>
        {/* No phone sentence here. It used to send people to the contact page for
            phone support, but a phone number is only printed when the deployment
            configures one, and this one does not - the refund policy says so in
            its own words. The complaint form and the address above are the two
            routes this page can actually hand someone. */}
        <p className="mt-2">
          {te
            ? "Login చేయలేకపోతున్నారా? ఫిర్యాదు ఫారం login లేకుండా పనిచేస్తుంది."
            : "Cannot sign in? The complaint form works without a login."}
        </p>
      </section>
    </div>
  );
}
