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
              ? "మీ ఖాతా పేజీలో ప్రొఫైల్ మూసివేయవచ్చు; మళ్లీ sign in చేసి, ప్రొఫైల్‌ను తిరిగి చూపించుకోవచ్చు."
              : "From your account page you can close your profile; you can sign in again and show it again."}
          </li>
          <li>
            {te
              ? "డేటాను పూర్తిగా తొలగించడం ఖాతా పేజీలో లేదు — Support తెరిచి \"మా team తో మాట్లాడండి\" ఎంచుకుని erasure request పెట్టండి; మా team చేతితో చేస్తుంది, తర్వాత వెనక్కి తీసుకోలేరు."
              : "Erasing the data itself is not on the account page: open Support, choose Talk to a person, and raise an erasure request. Our team does it by hand, and it cannot be undone."}
          </li>
          <li>
            {te
              ? "లాగిన్ అవ్వలేకపోతే Support లో \"మా team తో మాట్లాడండి\" ద్వారా మీ ప్రొఫైల్ ID తో ticket పెట్టండి — అభ్యర్థన నమోదు చేస్తాం."
              : "If you cannot sign in, raise a ticket from Support (Talk to a person) with your profile ID and we record the request."}
          </li>
        </ul>
      </section>

      <section aria-labelledby="del-does" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 id="del-does" className="text-lg font-bold text-[#7A0C2E]">{te ? "తొలగింపు ఏమి చేస్తుంది" : "What deletion does"}</h2>
        <p className="mt-3 text-sm text-stone-700">{te ? 'మూసివేత మీ ప్రొఫైల్‌ను సైట్ నుంచి, search నుంచి వెంటనే తీస్తుంది, మీరు పంపిన లేదా అందుకున్న requests వెనక్కి తీసుకోబడతాయి, ఇచ్చిపుచ్చుకున్న సంప్రదింపులు ముగుస్తాయి. మీ రికార్డ్, మీరు అప్‌లోడ్ చేసిన ఫోటో ఫైళ్లు, చెల్లింపు మరియు audit రికార్డులు ఉంచబడతాయి; మళ్లీ sign in చేసి, ప్రొఫైల్‌ను తిరిగి చూపించుకోవచ్చు, కానీ ముగిసిన సంప్రదింపులు తిరిగి రావు. డేటాను పూర్తిగా తొలగించడం వేరే పని — అది erasure request ద్వారా మా support చేతితో జరుగుతుంది, మరియు తర్వాత వెనక్కి తీసుకోలేరు.' : 'Closing takes your profile off the site and out of search immediately, withdraws requests you had open, and ends contacts you had accepted. Your record, the photo files you uploaded, and your payment and audit records are kept; you can sign in again and show your profile again, but contacts that were ended do not come back. Erasing the data itself is a different act: our support does it by hand through an erasure request, and it cannot be undone.'}</p>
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
              ? "పూర్తి erasure కోసం Support లో \"మా team తో మాట్లాడండి\" ద్వారా అభ్యర్థన పంపండి. మేము గుర్తింపు నిర్ధారించి, చట్టం ప్రకారం ప్రాసెస్ చేస్తాం. ఖచ్చితమైన పూర్తి తేదీ హామీ ఇవ్వము."
              : "Full erasure has to be asked for: open Support, choose Talk to a person, and send the request. We verify identity and process it under the law; no exact completion date is promised."}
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
              ? "పూర్తి erasure అడిగితే, ticket లో మేము స్పందిస్తాం; పూర్తయ్యాక మీరు అడిగితే నిర్ధారణ పంపిస్తాం."
              : "For a full erasure request we reply in the ticket, and send a confirmation when it is done if you ask for one."}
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
