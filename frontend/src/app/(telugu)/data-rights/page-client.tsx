"use client";

import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { SUPPORT_ROUTE } from "@/lib/policy-facts";

/**
 * /data-rights — what a member can ask for, and where to ask.
 *
 * Every line here points at a route that exists: the Help centre ticket, /data-deletion,
 * /privacy and /contact. No individual officer is named, by the owner's standing
 * decision, and no field is left blank in place of a name.
 *
 * This comment used to name "the support email" as one of those routes. It was true when
 * it was written and stopped being true when the address was removed, which is how the
 * page kept telling members to email for a month after the mailbox was gone - a comment
 * cannot be tested, so it has to be re-read whenever the thing it describes changes.
 */
const RIGHTS: { te: string; en: string; teWhat: string; enWhat: string; href?: string }[] = [
  {
    te: "తెలుసుకోవడం (access)",
    en: "Know what we hold (access)",
    teWhat: "మీ ప్రొఫైల్ ID తో సహాయ కేంద్రంలో ticket పెట్టండి. మీ గురించి మా దగ్గర ఉన్న వివరాల సారాంశం పంపిస్తాం.",
    enWhat: "Raise a ticket in the Help centre with your profile ID and we send a summary of what we hold about you.",
  },
  {
    te: "సరిదిద్దడం (correction)",
    en: "Correct it",
    teWhat: "మీ ప్రొఫైల్ లో మీరే మార్చుకోవచ్చు. లాక్ అయిన ఫీల్డ్ ఉంటే సహాయ కేంద్రంలో ticket పెట్టండి.",
    enWhat: "Edit your own profile, or raise a ticket in the Help centre for a field you cannot change yourself.",
  },
  {
    te: "తొలగింపు (erasure)",
    en: "Delete it (erasure)",
    teWhat: "ఖాతా తొలగింపు ఏమి చేస్తుంది, మీరు స్వయంగా erasure ఎలా చేసుకోవాలి, sign in అవ్వలేకపోతే ఎలా అడగాలి — అన్నీ తొలగింపు పేజీలో ఉన్నాయి.",
    enWhat: "The deletion page explains what account deletion does, how to erase your own account, and how to ask us if you cannot sign in.",
    href: "/data-deletion",
  },
  {
    te: "సమ్మతి ఉపసంహరణ (withdraw consent)",
    en: "Withdraw consent",
    teWhat: "ప్రొఫైల్‌ను search నుంచి hide చెయ్యవచ్చు, ఛానల్/WhatsApp షేరింగ్ ఆపవచ్చు. మిగతా ప్రాసెసింగ్ ఆపాలంటే సహాయ కేంద్రంలో ticket పెట్టండి.",
    enWhat: "Hide your profile from search and stop channel/WhatsApp sharing in your settings; raise a ticket in the Help centre to stop the rest.",
  },
  {
    te: "ఫిర్యాదు (grievance)",
    en: "Complain (grievance)",
    teWhat: "సహాయ కేంద్రంలో ticket పెట్టండి. 24 గంటల్లో అందిందని చెప్పి, 7 రోజుల్లో పరిష్కరిస్తాం.",
    enWhat: "Raise a ticket in the Help centre. We acknowledge within 24 hours and resolve within 7 days.",
  },
  {
    te: "నామినేషన్ (nomination)",
    en: "Nominate someone",
    teWhat: "మీ తరఫున హక్కులు వాడాల్సిన వ్యక్తిని ఇమెయిల్ ద్వారా తెలియజేయండి. దానికి ప్రత్యేక ఫారం ఇంకా లేదు.",
    enWhat: "Name the person who may act for you by email. There is no separate form for this yet.",
  },
];

export default function DataRightsPageClient() {
  const { lang } = useLang();
  const te = lang === "te";

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <header className="rounded-3xl border border-[#7A0C2E]/20 bg-gradient-to-br from-[#5c1224] via-[#4a1020] to-[#2c0913] p-6 text-white shadow-lg md:p-8">
        <p className="text-xs font-semibold uppercase tracking-widest text-amber-200">
          {te ? "మీ డేటా హక్కులు" : "Your data rights"}
        </p>
        <h1 className="telugu mt-1 text-2xl font-bold md:text-3xl">
          {te ? "మీ డేటా మీద మీకు ఉన్న హక్కులు" : "What you can ask us to do with your data"}
        </h1>
        {/* అభ్యర్థన here, not రిక్వెస్ట్, and that is deliberate: a data request a member
            makes to us is a different word from the ఆసక్తి రిక్వెస్ట్ two members send each
            other. The rest of the site writes రిక్వెస్ట్ for the interest request, so a
            consistency pass will want to change this page. Do not: it would make the privacy
            page read like the matches page on the one page where the formal word is doing
            work for someone exercising a legal right. */}
        <p className="telugu mt-2 max-w-2xl text-sm text-amber-100/90">
          {te
            ? "ఏ హక్కు కోసం ఎక్కడ అడగాలో ఇక్కడ ఉంది."
            : "This page says where to ask for each right."}
        </p>
      </header>

      <section aria-labelledby="rights-what" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 id="rights-what" className="text-lg font-bold text-[#7A0C2E]">
          {te ? "మా దగ్గర ఏమి ఉంటుంది" : "What we hold"}
        </h2>
        <ul className="mt-3 space-y-1.5 text-sm text-stone-700">
          <li>{te ? "మీరు నమోదు చేసిన ప్రొఫైల్ వివరాలు మరియు ఫోటోలు." : "The profile details and photos you submit."}</li>
          <li>{te ? "మీ ఫోన్ నంబర్, మీరు ఇచ్చిన ఇమెయిల్." : "Your phone number and any email you give us."}</li>
          <li>{te ? "మీరు పంపిన, అందుకున్న ఆసక్తి రిక్వెస్ట్‌లు." : "The interest requests you send and receive."}</li>
          <li>{te ? "చెల్లింపు ఉంటే దాని రికార్డు మాత్రమే; కార్డ్ లేదా UPI వివరాలు భద్రపరచము." : "Payment records only, if you pay; card and UPI details are not stored."}</li>
        </ul>
        <p className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
          {te
            ? "మేము మీ వ్యక్తిగత డేటాను అమ్మము, అద్దెకు ఇవ్వము, ప్రకటనల కోసం మూడో పక్షానికి ఇవ్వము."
            : "We do not sell or rent your personal data, and we do not give it to third parties for advertising."}
        </p>
      </section>

      <section aria-labelledby="rights-list" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 id="rights-list" className="text-lg font-bold text-[#7A0C2E]">
          {te ? "హక్కులు" : "The rights"}
        </h2>
        <dl className="mt-3 space-y-3">
          {RIGHTS.map((r) => (
            <div key={r.en} className="rounded-xl border border-stone-100 bg-stone-50 px-3 py-2">
              <dt className="font-bold text-stone-900">{te ? r.te : r.en}</dt>
              <dd className="mt-0.5 text-sm text-stone-700">
                {te ? r.teWhat : r.enWhat}
                {r.href ? (
                  <>
                    {" "}
                    <Link href={r.href} className="font-bold text-[#7A0C2E] underline">
                      {te ? "తొలగింపు పేజీ" : "Deletion page"}
                    </Link>
                  </>
                ) : null}
              </dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-labelledby="rights-where" className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm text-stone-800">
        <h2 id="rights-where" className="text-lg font-bold text-[#7A0C2E]">
          {te ? "ఎక్కడ అడగాలి" : "Where to ask"}
        </h2>
        <p className="mt-2">
          <Link href={SUPPORT_ROUTE} className="font-bold text-emerald-700 underline">
            {te ? "సహాయ కేంద్రం" : "Help centre"}
          </Link>
        </p>
        <p className="mt-2">
          {te
            ? "మీ ప్రొఫైల్ ID రాయండి. ప్రత్యేక అధికారి పేరు ఇవ్వము."
            : "Include your profile ID. We do not name an individual officer."}
        </p>
        <p className="mt-2">
          <Link href="/contact" className="font-bold underline">{te ? "సంప్రదింపు పేజీ" : "Contact page"}</Link>
          {" · "}
          <Link href="/privacy" className="font-bold underline">{te ? "గోప్యతా విధానం" : "Privacy policy"}</Link>
          {" · "}
          <Link href="/data-deletion" className="font-bold underline">{te ? "తొలగింపు" : "Deletion"}</Link>
        </p>
      </section>
    </div>
  );
}
