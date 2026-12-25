"use client";

import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";

/**
 * /data-deletion — what hiding does, and what deleting erases.
 *
 * The wording follows the endpoints, not the wish:
 *   HIDE PROFILE closes the listing, revokes contact grants and open requests,
 *   and keeps the record — the member can sign in again and show it again.
 *   DELETE MY ACCOUNT erases the person after a stated 14-day window: name,
 *   phone, email, password, profile details, photographs, the registration
 *   draft, verification documents and the note text on interest rows. The
 *   opaque account id, the interest rows (note blanked, member shown as
 *   "Removed member"), the payment rows tax law requires, and one audit line
 *   stay. The exact erasure date is shown before the member confirms.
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
          {te ? "దాచడం, తొలగించడం — రెండు వేరే పనులు" : "Hiding and deleting are two different acts"}
        </h1>
        <p className="telugu mt-2 max-w-2xl text-sm text-amber-100/90">
          {te
            ? "మీ ఖాతా పేజీలో రెండూ ఉన్నాయి. ఏది ఏమి చేస్తుందో ఇక్కడ విడివిడిగా చెప్పాం."
            : "Both are on your account page. This page separates them, so you know what each one does before you choose."}
        </p>
      </header>

      <section aria-labelledby="del-hide" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 id="del-hide" className="text-lg font-bold text-[#7A0C2E]">
          {te ? "Hide profile — ప్రొఫైల్ దాచడం" : "Hide profile"}
        </h2>
        <p className="mt-3 text-sm text-stone-700">
          {te
            ? "మీ ప్రొఫైల్ వెంటనే సైట్ నుంచి, search నుంచి తీసేయబడుతుంది; మీరు పంపిన లేదా అందుకున్న requests వెనక్కి తీసుకోబడతాయి, ఇచ్చిపుచ్చుకున్న సంప్రదింపులు ముగుస్తాయి. మీ రికార్డ్, మీరు అప్‌లోడ్ చేసిన ఫోటో ఫైళ్లు, చెల్లింపు మరియు audit రికార్డులు ఉంచబడతాయి — మళ్లీ sign in చేసి, ప్రొఫైల్‌ను తిరిగి చూపించుకోవచ్చు. ముగిసిన సంప్రదింపులు మాత్రం తిరిగి రావు."
            : "Your profile comes off the site and out of search immediately; requests you sent or received are withdrawn and contacts you had accepted end. Your record, your photo files and your payment and audit records are kept, and you can sign in again and show the profile again. Contacts that were ended do not come back."}
        </p>
      </section>

      <section aria-labelledby="del-delete" className="rounded-2xl border border-rose-200 bg-white p-5 shadow-sm">
        <h2 id="del-delete" className="text-lg font-bold text-[#7A0C2E]">
          {te ? "Delete my account — ఖాతా తొలగింపు" : "Delete my account"}
        </h2>
        <p className="mt-3 text-sm text-stone-700">
          {te
            ? "ఇది మీ డేటాను శాశ్వతంగా తొలగిస్తుంది. మీరు ఒప్పుకున్న రోజు నుంచి 14 రోజుల తర్వాత తొలగింపు తనంతట తానే జరుగుతుంది, మరియు ఆ ఖచ్చితమైన తేదిని మీరు ఒప్పుకునే ముందే చూపిస్తాం. ఆ తేది వరకు మీరు sign in చేసి ఖాతాను తిరిగి పొందవచ్చు."
            : "This erases your data for good. The erasure runs by itself 14 days after you confirm, and we show you that exact date before you confirm. Until that date you can sign in and take the account back."}
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-rose-200 bg-rose-50/60 p-3">
            <p className="text-xs font-bold uppercase tracking-wide text-rose-800">
              {te ? "తొలగించబడుతుంది" : "Erased"}
            </p>
            <ul className="mt-2 space-y-1 text-sm text-stone-800">
              <li>{te ? "పేరు, ఫోన్, ఇమెయిల్" : "Name, phone, email"}</li>
              <li>{te ? "పాస్‌వర్డ్" : "Password"}</li>
              <li>{te ? "ప్రొఫైల్ వివరాలన్నీ" : "Every profile detail"}</li>
              <li>{te ? "ఫోటోలు, voice intro, జాతకం పత్రం" : "Photographs, voice intro, horoscope document"}</li>
              <li>{te ? "registration draft, verification పత్రాలు" : "Registration draft, verification documents"}</li>
              <li>{te ? "interest requests లోని note పాఠ్యం" : "The note text on interest requests"}</li>
            </ul>
          </div>
          <div className="rounded-xl border border-stone-200 bg-stone-50 p-3">
            <p className="text-xs font-bold uppercase tracking-wide text-stone-700">
              {te ? "ఉంటుంది" : "Kept"}
            </p>
            <ul className="mt-2 space-y-1 text-sm text-stone-800">
              <li>{te ? "వ్యక్తిగత వివరాలు లేని ఖాతా id" : "An account id that holds no personal data"}</li>
              <li>
                {te
                  ? "interest requests రికార్డులు — note తొలగించి, మీరు \"Removed member\" గా"
                  : "The interest requests themselves — note blanked, you shown as \"Removed member\""}
              </li>
              <li>
                {te
                  ? "పన్ను చట్టం కోసం ఉంచే payment రికార్డులు (పేరు, ఫోన్ తో)"
                  : "Payment records with name and phone, kept for the period tax law requires"}
              </li>
              <li>{te ? "ఒక ఖాతా ఉండింది, ఎప్పుడు తొలగించబడింది అనే audit లైన్" : "One audit line that an account existed and was erased, and when"}</li>
            </ul>
          </div>
        </div>
        <p className="mt-3 text-sm text-stone-700">
          {te
            ? "క్రెడిట్లు: తొలగింపు డబ్బు రూపంలో ఇవ్వదు. Hide చేస్తే బ్యాలెన్స్ ఖాతాతోనే ఉంటుంది, తిరిగి వచ్చినప్పుడు వాడవచ్చు. Delete తర్వాత ఖాతా లేనందున ఆ బ్యాలెన్స్ వాడలేరు."
            : "Credits: deleting does not pay them out in cash. After a hide the balance stays on the account and can be used when you come back; after a delete the account itself is gone, so the balance cannot be used."}
        </p>
      </section>

      <section aria-labelledby="del-backups" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 id="del-backups" className="text-lg font-bold text-[#7A0C2E]">{te ? "బ్యాకప్‌లు" : "Backups"}</h2>
        <p className="mt-3 text-sm text-stone-700">
          {te
            ? "మీరు తొలగించడానికి ముందు తీసుకున్న బ్యాకప్‌లో మీ డేటా, ఆ బ్యాకప్ మా రిటెన్షన్ నుంచి తొలగించబడే వరకు ఉండవచ్చు. తొలగించిన ఖాతాను మళ్లీ సభ్యుడిగా తీసుకురావడానికి బ్యాకప్‌ను ఎప్పుడూ ఉపయోగించము: బ్యాకప్ నుంచి రీస్టోర్ జరిగితే, తొలగింపు స్వయంచాలకంగా మళ్లీ వర్తించబడుతుంది."
            : "A backup taken before you delete can still contain your data until that backup rotates out of our retention. A backup is never used to bring an erased account back as a member: if a restore from a backup happens, the deletion is applied again automatically."}
        </p>
      </section>

      <section aria-labelledby="del-how" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 id="del-how" className="text-lg font-bold text-[#7A0C2E]">{te ? "ఎలా చెయ్యాలి" : "How to do it"}</h2>
        <ul className="mt-3 space-y-1.5 text-sm text-stone-700">
          <li>
            {te
              ? "మీ ఖాతా పేజీలో \"Hide profile\" లేదా \"Delete my account\" ఎంచుకోండి. Delete ఎంచుకుంటే, ఏమి తొలగించబడుతుంది, ఏమి ఉంటుంది, ఏ తేది నాడు తొలగింపు జరుగుతుంది అనేది చూపించి, తర్వాతే ఒప్పుకోమంటాం."
              : "On your account page choose \"Hide profile\" or \"Delete my account\". Delete shows you what is erased, what is kept and the exact date the erasure runs, and only then asks you to confirm."}
          </li>
          {/* అభ్యర్థన is a data request to us, not an interest request between members; the
              note at the top of the data-rights page says why it stays. */}
          <li>
            {te ? "లాగిన్ అవ్వలేకపోతే ఇక్కడ ticket పెట్టండి: " : "If you cannot sign in, raise a ticket here: "}
            <Link href="/help" className="font-bold text-[#7A0C2E] underline">{te ? "సహాయ కేంద్రం" : "Help centre"}</Link>
          </li>
        </ul>
      </section>

      <section aria-labelledby="del-not" className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm text-stone-800">
        <h2 id="del-not" className="text-lg font-bold text-[#7A0C2E]">{te ? "ఏమి చేయలేము" : "What we cannot do"}</h2>
        <ul className="mt-3 space-y-1.5">
          <li>
            {te
              ? "మీరు బయట save చేసుకున్న లేదా పంచుకున్న కాపీలను తిరిగి తీసుకోలేము."
              : "Copies you saved or shared outside the service cannot be recalled."}
          </li>
          <li>
            {te
              ? "చట్టపరమైన లేదా వివాదపు hold ఉన్న ప్రొఫైల్‌పై తొలగింపు విచారణ ముగిసే వరకు ఆగుతుంది."
              : "Erasure pauses on a profile with an active legal or dispute hold until that investigation concludes."}
          </li>
          <li>
            {te
              ? "పన్ను చట్టం కోసం ఉంచాల్సిన payment రికార్డులు ఆ కాలం వరకు ఉంటాయి."
              : "Payment records that tax law requires us to keep stay for that period."}
          </li>
        </ul>
      </section>

      <section aria-labelledby="del-proof" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 id="del-proof" className="text-lg font-bold text-[#7A0C2E]">{te ? "తర్వాత మీరు ఏమి చూడగలరు" : "What you can check afterwards"}</h2>
        <ul className="mt-3 space-y-1.5 text-sm text-stone-700">
          <li>
            {te
              ? "Hide చేసిన వెంటనే మీ ప్రొఫైల్ ID తో search చేస్తే ఇక కనిపించదు; తిరిగి చూపించుకున్నాక మళ్లీ కనిపిస్తుంది."
              : "After a hide, searching your profile ID no longer finds the profile; after you show it again, it does."}
          </li>
          <li>
            {te
              ? "Delete చేసిన తర్వాత మీ ఫోన్ నంబర్‌తో sign in అవ్వడం జరగదు, మరియు ఖాతా తిరిగి రాదు — తొలగింపు జరిగాక ఆ డేటాను తిరిగి పొందడం సాధ్యం కాదు. ఏమి తొలగించబడింది అనే audit లైన్ మా దగ్గర ఉంటుంది; మీరు అడిగితే చెబుతాం."
              : "After a delete, signing in with your phone number no longer works and the account does not come back: once the erasure has run it cannot be undone. The audit line recording that the account was erased stays with us, and we will confirm it if you ask."}
          </li>
        </ul>
        <p className="mt-3 text-sm text-stone-700">
          {te
            ? "సహాయం కావాలంటే ఇక్కడ ticket పెట్టండి: "
            : "If you need help, raise a ticket here: "}
          <Link href="/help" className="font-bold text-[#7A0C2E] underline">{te ? "సహాయ కేంద్రం" : "Help centre"}</Link>
          {" · "}
          <Link href="/data-rights" className="font-bold text-[#7A0C2E] underline">{te ? "మీ డేటా హక్కులు" : "Your data rights"}</Link>
          {" · "}
          <Link href="/contact" className="font-bold text-[#7A0C2E] underline">{te ? "సంప్రదింపు" : "Contact"}</Link>
        </p>
      </section>
    </div>
  );
}
