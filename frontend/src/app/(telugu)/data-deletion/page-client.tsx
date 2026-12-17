"use client";

import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { POLICY_SUPPORT_EMAIL } from "@/lib/policy-facts";

/**
 * /data-deletion — what deleting an account actually does.
 *
 * The wording follows the endpoint, not the wish: /api/user/delete-account hides the
 * profile, revokes contact grants and open interest requests, ends sessions on the
 * destructive path, and deliberately keeps payment, audit and archive records.
 * Nothing here promises a fixed erasure date, because the backend does not give one.
 */
export default function DataDeletionPageClient() {
  const { lang } = useLang();
  const te = lang === "te";

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <header className="rounded-3xl border border-[#7A0C2E]/20 bg-gradient-to-br from-[#5c1224] via-[#4a1020] to-[#2c0913] p-6 text-white shadow-lg md:p-8">
        <p className="text-xs font-semibold uppercase tracking-widest text-amber-200">
          {te ? "ఖాతా తొలగింపు" : "Account deletion"}
        </p>
        <h1 className="telugu mt-1 text-2xl font-bold md:text-3xl">
          {te ? "తొలగింపు ఏమి చేస్తుంది, ఏమి చేయదు" : "What deletion does, and what it does not"}
        </h1>
        <p className="telugu mt-2 max-w-2xl text-sm text-amber-100/90">
          {te
            ? "మీ ఖాతా పేజీలో hide మరియు delete వేర్వేరు. రెండూ ఇక్కడ విడివిడిగా వివరించాం."
            : "Hide and delete are different actions on your account page. This page separates them."}
        </p>
      </header>

      <section aria-labelledby="del-how" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 id="del-how" className="text-lg font-bold text-[#7A0C2E]">{te ? "ఎలా చెయ్యాలి" : "How to do it"}</h2>
        <ul className="mt-3 space-y-1.5 text-sm text-stone-700">
          <li>
            {te
              ? "మీ ఖాతా పేజీలో ప్రొఫైల్ hide చెయ్యవచ్చు; తిరిగి చూపించుకోవచ్చు."
              : "From your account page you can hide your profile, and show it again later."}
          </li>
          <li>
            {te
              ? "ఖాతా పేజీలోని Delete account ఎంపిక శాశ్వతం; తర్వాత మీ సెషన్ ముగుస్తుంది, ఆ ఖాతాలోకి మళ్లీ లాగిన్ అవ్వలేరు."
              : "The Delete account option on the account page is the destructive one; your session ends after it and you cannot sign in to that account again."}
          </li>
          <li>
            {te
              ? "లాగిన్ అవ్వలేకపోతే ఇమెయిల్ చెయ్యండి — మీ ప్రొఫైల్ ID తో అభ్యర్థన నమోదు చేస్తాం."
              : "If you cannot sign in, email us with your profile ID and we record the request."}
          </li>
        </ul>
      </section>

      <section aria-labelledby="del-does" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 id="del-does" className="text-lg font-bold text-[#7A0C2E]">{te ? "తొలగింపు ఏమి చేస్తుంది" : "What deletion does"}</h2>
        <ul className="mt-3 space-y-1.5 text-sm text-stone-700">
          <li>{te ? "ప్రొఫైల్ public search మరియు డైరెక్టరీల నుంచి తొలగిపోతుంది." : "The profile comes out of public search and the directories."}</li>
          <li>{te ? "ఇచ్చిన సంప్రదింపు అనుమతులు, తెరిచి ఉన్న ఆసక్తి రిక్వెస్ట్‌లు రద్దు అవుతాయి." : "Contact grants you gave and open interest requests are revoked."}</li>
          <li>{te ? "delete ఎంపిక అయితే మీ సెషన్లు ముగుస్తాయి, ఆ ఖాతాలోకి మళ్లీ లాగిన్ అవ్వలేరు." : "On the destructive path your sessions end and that account can no longer be signed into."}</li>
        </ul>
      </section>

      <section aria-labelledby="del-not" className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm text-stone-800">
        <h2 id="del-not" className="text-lg font-bold text-[#7A0C2E]">{te ? "ఏమి చేయదు" : "What it does not do"}</h2>
        <ul className="mt-3 space-y-1.5">
          <li>
            {te
              ? "ఇది అన్ని రికార్డులను తుడిచివేయదు. చెల్లింపు, audit మరియు archive రికార్డులు ఉంటాయి."
              : "It does not erase every record. Payment, audit and archive records remain."}
          </li>
          <li>
            {te
              ? "పూర్తి erasure కోసం ఇమెయిల్ ద్వారా అడగాలి. మేము గుర్తింపు నిర్ధారించి, చట్టం ప్రకారం ప్రాసెస్ చేస్తాం. ఖచ్చితమైన పూర్తి తేదీ హామీ ఇవ్వము."
              : "Full erasure has to be asked for by email. We verify identity and process it under the law; no exact completion date is promised."}
          </li>
          <li>
            {te
              ? "చట్టపరమైన లేదా వివాదపు hold ఉన్న ప్రొఫైల్‌పై తొలగింపు విచారణ ముగిసే వరకు ఆగుతుంది."
              : "Deletion pauses on a profile with an active legal or dispute hold until that investigation concludes."}
          </li>
        </ul>
      </section>

      <section aria-labelledby="del-proof" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 id="del-proof" className="text-lg font-bold text-[#7A0C2E]">{te ? "తర్వాత మీరు ఏమి చూడగలరు" : "What you can check afterwards"}</h2>
        <ul className="mt-3 space-y-1.5 text-sm text-stone-700">
          <li>
            {te
              ? "మీ ప్రొఫైల్ ID తో search చేస్తే ఇక కనిపించదు. అదే తొలగింపుకు మీకు కనిపించే రుజువు."
              : "Searching your profile ID no longer finds the profile. That is the proof you can see for yourself."}
          </li>
          <li>
            {te
              ? "పూర్తి erasure అడిగితే, ఇమెయిల్‌కు మేము స్పందిస్తాం; పూర్తయ్యాక మీరు అడిగితే నిర్ధారణ పంపిస్తాం."
              : "For a full erasure request we reply to your email, and send a confirmation when it is done if you ask for one."}
          </li>
        </ul>
        <p className="mt-3 text-sm">
          <Link href={`mailto:${POLICY_SUPPORT_EMAIL}`} className="break-all font-bold text-emerald-700 underline">
            {POLICY_SUPPORT_EMAIL}
          </Link>
          {" · "}
          <Link href="/data-rights" className="font-bold text-[#7A0C2E] underline">{te ? "మీ డేటా హక్కులు" : "Your data rights"}</Link>
          {" · "}
          <Link href="/contact" className="font-bold text-[#7A0C2E] underline">{te ? "సంప్రదింపు" : "Contact"}</Link>
        </p>
      </section>
    </div>
  );
}
