"use client";
import "@/components/trust-workspace.css";

/** PRIVACY POLICY — neat Telugu / clean English via toggle. DPDP Act 2023 (India). */
import Link from "@/components/LocaleLink";
import { SITE_CONFIG } from "@/lib/site-config";
import { SUPPORT_ROUTE } from "@/lib/policy-facts";
import { useLang } from "@/lib/lang";
import LegalSectionIndex, { legalIndexItems, legalSectionId } from "@/components/LegalSectionIndex";
import { useErasureSelfService } from "@/lib/erasure-availability";

const LAST_UPDATED = "19 Dec 2026";

/** Section titles in page order, [Telugu, English]. The contents index is rendered from
 *  this list during the server render, so it is in the first HTML byte: a nav that only
 *  appeared after hydration used to push every section down by its own height.
 *  The spec legal-index-ssr.spec.ts pins these against the headings that actually render. */
const SECTION_TITLES: Array<[string, string]> = [
  ["1. ఏమి డేటా సేకరిస్తాం", "1. What data we collect"],
  ["2. ఎందుకు వాడుతాం", "2. Why we use it (purpose)"],
  ["3. ఎవరితో పంచుకుంటాం", "3. Who we share with"],
  ["4. ఫోటో & నంబర్ గోప్యత (వివాహ సేవకు ప్రత్యేకం)", "4. Photo & number privacy (matrimony special)"],
  ["5. కుకీలు & అనలిటిక్స్", "5. Cookies & analytics"],
  ["6. డేటా భద్రత", "6. Data security"],
  ["7. ఎంత కాలం store చేస్తాం", "7. How long we store (retention)"],
  ["8. మీ హక్కులు", "8. Your rights"],
  ["9. పిల్లలు & ఇతర సంస్థల (3rd party) లింకులు", "9. Children & 3rd party links"],
];

export default function PrivacyPage() {
  const { lang } = useLang();
  const te = lang === "te";
  // The erasure paragraph is a claim about a control on another page. It reads the
  // same answer that control reads, so this page cannot describe a door the
  // product would refuse; until the answer arrives it keeps the request route,
  // which is true in both states.
  const erasureSelfService = useErasureSelfService();
  return (
    <div className="mv-trust-workspace max-w-3xl mx-auto px-4 py-8 pb-36">
      <h1 className="text-2xl md:text-3xl font-extrabold text-[#7A0C2E] telugu">
        {te ? "గోప్యతా విధానం (Privacy Policy)" : "Privacy Policy"}
      </h1>
      <div className="text-xs text-gray-500 mt-1">{te ? "చివరిగా అప్‌డేట్ చేసినది" : "Last updated"}: {LAST_UPDATED} • {SITE_CONFIG.legalName} ({SITE_CONFIG.domain})</div>

      {/* The resolved sentence is longer than the one the server renders, so this block
        used to grow 60px in Telugu and 40px in English when the capability answered,
        and carried clause one's heading from 732 to 792 - behind the fixed bar at
        779. The height is reserved instead of rendered twice: a hidden copy of the
        resolved sentence would put the promise in the served bytes, which is the
        thing the guards exist to prevent. The numbers are the measured height of the
        resolved block at the two widths we ship: 294 at 390, 154 from 768 up, where
        the content column reaches its 768px maximum. Between those widths the
        reservation is an upper bound rather than an exact one; the test pins both
        ends and fails if the copy grows past them. */}
      <div className="mt-5 min-h-[294px] min-[768px]:min-h-[154px] rounded-2xl bg-[#FFF8E1] border border-[#B8860B]/30 p-4 text-sm telugu text-[#7A0C2E]">
        {te ? (
          <><b>Short గా:</b> మీ data ని <b>అమ్మము, rent కి ఇవ్వము</b>. Photos private mode తో చూపిస్తాం; numbers <b>రెండు వైపులా ఒప్పుక తర్వాతే</b> share అవుతాయి. ప్రొఫైల్‌ను ఎప్పుడైనా మూసివేయవచ్చు — అది public search, directories నుంచి తీస్తుంది; మళ్లీ sign in చేస్తే తిరిగి కనిపిస్తుంది. మీ రికార్డ్, అప్‌లోడ్ చేసిన ఫోటోలు, చెల్లింపు మరియు audit రికార్డులు ఉంచబడతాయి. {erasureSelfService !== true ? "డేటాను తొలగించాలంటే క్రింది privacy సంప్రదింపుకు erasure request పంపండి — support గుర్తింపు నిర్ధారించి, చట్టం ప్రకారం ప్రాసెస్ చేస్తుంది; తర్వాత వెనక్కి తీసుకోలేరు." : "డేటాను తొలగించాలంటే మీ ఖాతా పేజీలో Delete my account వాడండి — 14 రోజుల తర్వాత తొలగింపు జరుగుతుంది, మీరు confirm చేసే ముందే ఆ తేదీ చెబుతాం; తర్వాత వెనక్కి తీసుకోలేరు. Sign in అవ్వలేకపోతే సహాయ కేంద్రంలో (/help) ticket పెట్టండి — గుర్తింపు నిర్ధారించి, చట్టం ప్రకారం ప్రాసెస్ చేస్తాం."}</>
        ) : (
          <><b>In short:</b> we <b>never sell or rent</b> your data. Photos show per your private mode; numbers only <b>after mutual accept</b>. Close your profile any time: it leaves public search and the directories, and signing in again shows it again. We keep your record, uploaded photos, and payment and audit records. {erasureSelfService !== true ? "To erase the data, send an erasure request to the privacy contact below: support verifies your identity, processes it under the law, and it cannot be undone." : "To erase the data, use Delete my account on your account page: it runs 14 days after you confirm, we state that date before you confirm, and it cannot be undone. If you cannot sign in, raise a Help centre (/help) ticket: we verify your identity and process it under the law."}</>
        )}
      </div>

      <p data-testid="policy-payment-fact" className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm">{te ? "పెయిడ్ చెల్లింపు (checkout) ఇంకా తెరవలేదు — ఈరోజు ఏదీ కొనలేరు; తెరిచే వరకు మన వివాహ క్రెడిట్‌ల కోసం ఎవరికీ డబ్బు పంపవద్దు. ప్లాన్లు, ధరలు సమాచారం మాత్రమే. ఇప్పటికే చెల్లించి ఉంటే, మీ రీఫండ్, క్రెడిట్ హక్కులకు మార్పు లేదు." : "Paid checkout has not opened: nothing is for sale today, and do not send money to anyone for Mana Vivaha credits until it opens. Plans and prices are information only. If you already paid for credits, your refund and credit rights are unchanged."}</p>

      <LegalSectionIndex te={te} items={legalIndexItems(SECTION_TITLES, te)} />

      <Section title={te ? "1. ఏమి డేటా సేకరిస్తాం" : "1. What data we collect"}>
        <ul>
          {te ? (
            <>
              <li><b>ప్రొఫైల్:</b> పేరు, gender, పుట్టిన తేదీ/వయస్సు, ఎత్తు, వైవాహిక స్థితి, కులం, మతం, జిల్లా/రాష్ట్రం, చదువు, ఉద్యోగం, జీతం పరిధి, గోత్రం, నక్షత్రం/రాశి (మీ అనుమతితో), about, ఫోటో(లు).</li>
              <li><b>సంప్రదింపు:</b> mobile number, WhatsApp number (అవసరమైతే), guardian contact (అవసరమైతే). Login మీరు పెట్టుకున్న phone number మరియు password తోనే; phone OTP వాడము.</li>
              <li><b>యాక్టివిటీ:</b> profile views, requests, saves, channel posts, login times, device/browser (basic), IP (security కోసం).</li>
              <li><b>చెల్లింపులు:</b> payment ID, amount, plan వంటి records. Card/UPI payment credentials మా దగ్గర store చేయము. Paid checkout ప్రస్తుతం అందుబాటులో లేదు. Verified checkout destination కనిపించే వరకు డబ్బు పంపవద్దు. Payment handling వివరాలను paid checkout ప్రారంభించే ముందు update చేస్తాం.</li>
              <li><b>సపోర్ట్:</b> మీరు పంపిన messages/screenshots (complaints resolve చెయ్యడానికి). Support request లో మీరు ఇష్టపూర్వకంగా ఇచ్చే phone లేదా email ఉండవచ్చు; దాన్ని ఆ request కి reply ఇవ్వడానికి మాత్రమే వాడతాం.</li>
            </>
          ) : (
            <>
              <li><b>Profile:</b> name, gender, DOB/age, height, marital status, caste, religion, district/state, education, job, salary range, gothram, nakshatram/rasi (with your consent), about, photo(s).</li>
              <li><b>Contact:</b> mobile number, optional WhatsApp number, guardian contact (optional). Login is by phone number plus your password; phone OTP is not used.</li>
              <li><b>Activity:</b> profile views, requests, saves, channel posts, login times, device/browser (basic), IP (for security).</li>
              <li><b>Payments:</b> records such as payment ID, amount and plan. We do not store card/UPI payment credentials. Paid checkout is currently unavailable. Do not send money until a verified checkout destination is shown. Payment handling details will be updated before paid checkout is enabled.</li>
              <li><b>Support:</b> messages/screenshots you send (to resolve complaints). A support request may include contact details you choose to give; we use them only to reply to that request.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "2. ఎందుకు వాడుతాం" : "2. Why we use it (purpose)"}>
        <ul>
          {te ? (
            <>
              <li>మీకు matching profiles చూపించడం. ఇప్పుడు ఛానల్ లేదా WhatsApp లో మీ ప్రొఫైల్ పోస్ట్ అవ్వదు; పోస్టింగ్ ఆన్ అయినప్పుడు మీరు ఎంచుకుంటే మీ కులం community channel లో మాత్రమే కనిపిస్తుంది.</li>
              <li>Requests ను account views లో నమోదు చేసి చూపించడం; external notification delivery నిర్ధారించబడదు.</li>
              <li>మోసం గుర్తించడం, moderation, block/report పరిష్కారం, safety alerts.</li>
              <li>చెల్లింపులు, receipts, GST invoices మరియు referral payouts నిర్వహించడం.</li>
              <li>Service updates (plan expiry reminder, కొత్త matches) — marketing messages ఆపేయడానికి <b>ఆప్షన్</b> ఉంది.</li>
            </>
          ) : (
            <>
              <li>Showing matching profiles to you. Nothing is posted to a channel or WhatsApp today; when that publishing is switched on, it lists your profile only in the community channel for your caste, and only if you opted in.</li>
              <li>Recording and showing requests in account views; external notification delivery is not confirmed.</li>
              <li>Fraud detection, moderation, block/report handling, safety alerts.</li>
              <li>Payments, receipts, GST invoices, referral payouts.</li>
              <li>Service updates (plan expiry reminders, new matches) — marketing messages have an <b>opt-out</b> option.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "3. ఎవరితో పంచుకుంటాం" : "3. Who we share with"}>
        <ul>
          {te ? (
            <>
              <li><b>ఇతర సభ్యులు:</b> మీరు request accept చేసిన తర్వాతే — number/WhatsApp share.</li>
              <li><b>ఛానళ్లు (పబ్లిక్):</b> ఇప్పుడు ఛానల్ లో ఏ పోస్ట్ లేదు. ఛానల్ పోస్టింగ్ ఆన్ అయినప్పుడు, మీ కులం community channel లో profile card లో పేరు, age, caste, job, district కనిపిస్తుంది, <b>phone number ఎప్పుడూ public గా పెట్టము</b>. Photo మీ privacy setting బట్టి (private mode అయితే channels లో కూడా చూపించము లేదా blur చేసి పెడతాం).</li>
              <li><b>పేమెంట్ గేట్‌వే:</b> ప్రస్తుతం live payment gateway అందుబాటులో లేదు. Paid checkout ప్రారంభించే ముందు provider మరియు data sharing వివరాలను ఇక్కడ update చేస్తాం.</li>
              <li><b>వాట్సాప్:</b> configured service ద్వారా notification queue కావచ్చు. Queue స్థితి delivery లేదా message చదివారనే నిర్ధారణ కాదు.</li>
              <li><b>లీగల్:</b> court/police order ఉంటేనే — required minimum data.</li>
              <li>మేము మీ data ని <b>third-party advertisers కి అమ్మము లేదా rent కి ఇవ్వము</b>.</li>
            </>
          ) : (
            <>
              <li><b>Other members:</b> only after you accept a request — number/WhatsApp share.</li>
              <li><b>Channels (public):</b> no channel post is live today. When channel publishing is switched on, a profile card in your caste community channel shows name, age, caste, job and district, and <b>phone numbers are never posted publicly</b>. Photos follow your privacy setting (in private mode we don&apos;t show them in channels either, or blur them).</li>
              <li><b>Payment gateway:</b> no live payment gateway is currently available. Provider and data-sharing details will be updated here before paid checkout is enabled.</li>
              <li><b>WhatsApp:</b> a notification may be queued through a configured service. Queue status does not confirm delivery or reading.</li>
              <li><b>Legal:</b> only on court/police order — minimum required data.</li>
              <li>We <b>never sell or rent</b> your data to <b>third-party advertisers</b>.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "4. ఫోటో & నంబర్ గోప్యత (వివాహ సేవకు ప్రత్యేకం)" : "4. Photo & number privacy (matrimony special)"}>
        <ul>
          {te ? (
            <>
              <li><b>ఫోటో ప్రైవేట్ మోడ్:</b> channel/WhatsApp posts లో photo చూపించం (మీ request బట్టి) — profile లోనే కనిపిస్తుంది.</li>
              <li><b>వాటర్‌మార్క్:</b> photo మీద watermark ఉండవచ్చు; watermark ఉన్నా copying లేదా misuse జరగవచ్చు.</li>
              <li><b>ఫోన్ నంబర్లు:</b> profile owner accept చేసిన తర్వాత అంగీకరించిన రిక్వెస్ట్‌ల పేజీలో contact వివరాలు కనిపిస్తాయి. Configured external notification queue కావచ్చు; delivery లేదా reading నిర్ధారించబడదు. Declined profiles numbers ఇవ్వము.</li>
              <li>Screenshot/share చెయ్యడం బయట వాళ్లకి — <b>నిబంధనల ఉల్లంఘన</b> (report చేసిన వాళ్ల account ban అవుతుంది).</li>
            </>
          ) : (
            <>
              <li><b>Photo private mode:</b> photos don&apos;t show in channel/WhatsApp posts (per your request) — visible in profile only.</li>
              <li><b>Watermark:</b> a watermark may be applied; it cannot prevent copying or misuse.</li>
              <li><b>Numbers:</b> contact details appear in the request you sent after the profile owner accepts. A configured external notification may be queued; delivery or reading is not confirmed. Contact details of declined profiles are not disclosed.</li>
              <li>Screenshotting/sharing outside — a <b>term violation</b> (reported accounts get banned).</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "5. కుకీలు & అనలిటిక్స్" : "5. Cookies & analytics"}>
        <ul>
          {te ? (
            <>
              <li>Login session, language preference, saved filters కి <b>cookies</b> వాడుతాం.</li>
              <li><b>Tracking? వద్దు</b> — మీ data ని ad-tech companies కి ఇవ్వము.</li>
              <li>Basic analytics కోసం request path, referrer origin, approved campaign labels మరియు device category నమోదు కావచ్చు — service improve చెయ్యడానికి మాత్రమే. Request IP + browser user-agent నుంచి ఒక process-local HMAC identifier తయారవుతుంది; ఇది pseudonymous, anonymous కాదు. Raw IP మరియు full user-agent analytics events లో store చేయము. ఈ events memory-only — గరిష్ఠంగా 30 రోజులు ఉంటాయి, 10,000 cap ఉంటుంది, process restart తో clear అవుతాయి.</li>
              <li>Browser లో cookies disable చెయ్యొచ్చు (కానీ login/saved features పని చెయ్యవు).</li>
            </>
          ) : (
            <>
              <li>We use <b>cookies</b> for login session, language preference, and saved filters.</li>
              <li><b>Tracking? No</b> — we don&apos;t give your data to ad-tech companies.</li>
              <li>Basic analytics (pages viewed) may record request paths, referrer origins, approved campaign labels, and a coarse device category — only to improve the service. A <b>process-local HMAC identifier</b> derived from request IP and user-agent may link visits while the process runs; it is pseudonymous, not anonymous. Raw IP and full user-agent are not stored in analytics events. These events are memory-only, expire after 30 days, are capped at 10,000, and are cleared on process restart.</li>
              <li>You can disable cookies in the browser (but login/saved features won&apos;t work).</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "6. డేటా భద్రత" : "6. Data security"}>
        <ul>
          {te ? (
            <>
              <li>Password ఉన్న accounts, encrypted transport (HTTPS), access మా అధికారం ఉన్న team members కి మాత్రమే.</li>
              <li>Support team members కి కూడా <b>అవసరమైన వాళ్లకే</b> యాక్సెస్ — logs audit చేస్తాం.</li>
              <li>Security incident జరిగితే — assessment తర్వాత applicable law ప్రకారం అవసరమైన notification/action తీసుకుంటాం; fixed deadline హామీ ఇవ్వము.</li>
            </>
          ) : (
            <>
              <li>Password-protected accounts, encrypted transport (HTTPS), access limited to authorized team members.</li>
              <li>Support team members get <b>need-to-know</b> access only — we audit logs.</li>
              <li>On a security incident — we assess and take any notification/action required by applicable law; this policy does not promise a fixed deadline.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "7. ఎంత కాలం store చేస్తాం" : "7. How long we store (retention)"}>
        <ul>
          {te ? (
            <>
              <li><b>యాక్టివ్ ప్రొఫైల్:</b> మీరు account ఉన్న వరకు.</li>
              <li><b>ఆటోమేటిక్ క్లీనప్ జాబ్:</b> configured retention threshold దాటిన profiles ను archive చేసి active records నుంచి తొలగిస్తుంది. Default threshold 3 సంవత్సరాలు profile create చేసిన తేదీ నుంచి (last login నుంచి కాదు); balance/pending payout/active plan ఉన్న కొన్ని profiles skip అవుతాయి. Archive copy కి ప్రస్తుతం నిర్దిష్ట purge కాలం లేదు.</li>
              <li><b>విజిటర్ అనలిటిక్స్:</b> memory-only events 30 రోజుల తర్వాత expire అవుతాయి; 10,000 cap దాటితే oldest entries తొలగిస్తాం; process restart తో clear అవుతాయి.</li>
              <li><b>చెల్లింపు, సమ్మతి, సపోర్ట్, సేఫ్టీ రికార్డులు:</b> service, dispute handling, security లేదా applicable legal/accounting అవసరాల కోసం అవసరమైనంతకాలం ఉంచవచ్చు; ఇక్కడ fixed year-based deadline హామీ ఇవ్వము.</li>
            </>
          ) : (
            <>
              <li><b>Active profile:</b> as long as you hold an account.</li>
              <li><b>Automated cleanup job:</b> profiles beyond the configured retention threshold are archived and removed from active records. The default threshold is 3 years <b>from profile creation</b>, not from last login; some profiles with balances, pending payouts, or active plans are skipped. The archive copy currently has no defined purge period.</li>
              <li><b>Visitor analytics:</b> memory-only events expire after 30 days, drop the oldest entries beyond the 10,000 cap, and are cleared on process restart.</li>
              <li><b>Payment, consent, support, and safety records:</b> may be retained as needed for service operation, dispute handling, security, or applicable legal/accounting duties; this policy does not promise fixed year-based deadlines.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "8. మీ హక్కులు" : "8. Your rights"}>
        <ul>
          {te ? (
            <>
              <li><b>చూడటం / సరిచేయడం:</b> మీ profile ఎప్పుడైనా edit చెయ్యొచ్చు (support తో లేదా admin తో).</li>
              <li><b>మూసివేత:</b> ప్రొఫైల్ మూసివేస్తే అది వెంటనే public search నుంచి, directories నుంచి తొలగిపోతుంది, మీరు పంపిన లేదా అందుకున్న requests వెనక్కి తీసుకోబడతాయి, ఇచ్చిపుచ్చుకున్న సంప్రదింపులు ముగుస్తాయి; మీ రికార్డ్, మీరు అప్‌లోడ్ చేసిన ఫోటో ఫైళ్లు, చెల్లింపు మరియు audit రికార్డులు ఉంచబడతాయి. మళ్లీ sign in చేసి, ప్రొఫైల్‌ను తిరిగి చూపించుకోవచ్చు; ముగిసిన సంప్రదింపులు తిరిగి రావు.</li>
              {erasureSelfService !== true ? (
                <li><b>Erasure:</b> డేటాను పూర్తిగా తొలగించాలంటే క్రింది privacy సంప్రదింపుకు <b>erasure request</b> పంపండి — మా support గుర్తింపు నిర్ధారించి, చట్టం ప్రకారం ప్రాసెస్ చేస్తుంది. erasure తర్వాత వెనక్కి తీసుకోలేరు.</li>
              ) : (
                <li><b>Delete (erasure):</b> మీ ఖాతా పేజీలో <b>Delete my account</b> ఉంది. ఇది డేటాను తొలగిస్తుంది — మూసివేత (Close) లాగా రికార్డ్ ఉంచదు; మూసివేత కంటే ఇది వేరే, శాశ్వతమైన పని. ఏమి తొలగించబడుతుంది, ఏమి ఉంటుంది, మరియు ఏ ఖచ్చితమైన తేది నాడు తొలగింపు జరుగుతుంది (మీరు ఒప్పుకున్న 14 రోజుల తర్వాత) అనేది ఒప్పుకునే ముందే చూపిస్తాం. ఆ తేది వరకు sign in చేసి ఖాతాను తిరిగి పొందవచ్చు; ఆ తర్వాత తొలగింపు జరిగాక ఆ డేటాను తిరిగి పొందడం సాధ్యం కాదు. Sign in అవ్వలేకపోతే క్రింది privacy contact కి <b>erasure request</b> పంపండి — మా support identity verify చేసి, చట్టం ప్రకారం process చేస్తుంది.</li>
              )}
              <li><b>బ్యాకప్‌లు:</b> మీరు తొలగించడానికి ముందు తీసుకున్న బ్యాకప్‌లో మీ డేటా, ఆ బ్యాకప్ మా రిటెన్షన్ నుంచి తొలగించబడే వరకు ఉండవచ్చు. తొలగించిన ఖాతాను మళ్లీ సభ్యుడిగా తీసుకురావడానికి బ్యాకప్‌ను ఎప్పుడూ ఉపయోగించము: బ్యాకప్ నుంచి రీస్టోర్ జరిగితే, తొలగింపు స్వయంచాలకంగా మళ్లీ వర్తించబడుతుంది.</li>
              <li><b>సమ్మతి వెనక్కి తీసుకోవడం:</b> channels/WhatsApp sharing ఆపించొచ్చు (కానీ అప్పుడు service reach తక్కువ అవుతుంది).</li>
              <li><b>మార్కెటింగ్ మెసేజ్‌లు ఆపేయడం:</b> support కి చెప్పండి — ఆపేస్తాం. ఇప్పుడు automatic keyword ఆప్షన్ లేదు.</li>
            </>
          ) : (
            <>
              <li><b>View / correct:</b> you can edit your profile anytime (with support or admin help).</li>
              <li><b>Close:</b> closing your profile takes it out of public search and the directories immediately, withdraws requests you had open, and ends contacts you had accepted; your record, the photo files you uploaded, and your payment and audit records are kept. You can sign in again and show your profile again; contacts that were ended do not come back.</li>
              {erasureSelfService !== true ? (
                <li><b>Erase:</b> to have the data itself erased, send an <b>erasure request</b> to the privacy contact below. Our support verifies your identity and processes it under applicable law, and erasure cannot be undone.</li>
              ) : (
                <>
                {/* THE 14-DAY WINDOW IS A PROMISE ONLY TO A MEMBER WHO CAN SIGN IN.
                  The sentence below says "until that date you can sign in and take the
                  account back", and that assumes the sign-in works. Three cases, and the
                  copy must keep answering all three:
                    1. can sign in, changes their mind - they cancel it themselves, and the
                       window is real;
                    2. cannot sign in (forgotten password with no verified email, lost the
                       phone, a closed account they are trying to reopen) - the erasure
                       still runs on schedule. Nothing in the product lets them stop it
                       without a session, so support is the only route: it is named in the
                       same sentence, and it must stay named;
                    3. cannot sign in and wants it erased sooner - support, by request.
                  Do not delete the support clause while shortening this paragraph. If a
                  cancel-without-sign-in path is ever built, it has to appear in all three
                  places at once: the route, this sentence, and the reasoning above, or the
                  page will promise a way back that only some members have. */}
              <li><b>Delete (erasure):</b> your account page has <b>Delete my account</b>. It erases the data itself; it is not a stronger Close, which keeps the record. Before you confirm, we show you what is erased, what is kept, and the exact date the erasure runs (14 days after you confirm). Until that date you can sign in and take the account back; once the erasure has run it cannot be undone. If you cannot sign in, send an <b>erasure request</b> to the privacy contact below and our support will verify your identity and process it under applicable law.</li>
                </>
              )}
              <li><b>Backups:</b> A backup taken before you delete can still contain your data until that backup rotates out of our retention. A backup is never used to bring an erased account back as a member: if a restore from a backup happens, the deletion is applied again automatically.</li>
              <li><b>Consent withdraw:</b> you can stop channels/WhatsApp sharing (but service reach drops then).</li>
              <li><b>Marketing opt-out:</b> tell support and we stop the messages. There is no automatic keyword opt-out today.</li>
            </>
          )}
        </ul>
        <p className="mt-3 text-sm">
          {te ? "ఏ హక్కు కోసం ఎక్కడ అడగాలి, తొలగింపు ఏమి చేస్తుంది — రెండూ విడిగా ఇక్కడ ఉన్నాయి: " : "Where to ask for each right, and what deletion does and does not do, are set out separately here: "}
          <Link href="/data-rights" className="font-bold text-[#7A0C2E] underline">{te ? "మీ డేటా హక్కులు" : "Your data rights"}</Link>
          {" · "}
          <Link href="/data-deletion" className="font-bold text-[#7A0C2E] underline">{te ? "ఖాతా తొలగింపు" : "Account deletion"}</Link>
        </p>
      </Section>

      <Section title={te ? "9. పిల్లలు & ఇతర సంస్థల (3rd party) లింకులు" : "9. Children & 3rd party links"}>
        <ul>
          {te ? (
            <>
              <li>ఈ service <b>18+</b> కి మాత్రమే (bride 18+, groom 21+).</li>
              <li>Third-party links (payment gateway, vendor offers) కి వాళ్లకి స్వ-privacy policies ఉంటాయి — మేము responsible కాదు.</li>
            </>
          ) : (
            <>
              <li>This service is <b>18+</b> only (bride 18+, groom 21+).</li>
              <li>Third-party links (payment gateway, vendor offers) have their own privacy policies — we are not responsible.</li>
            </>
          )}
        </ul>
      </Section>

      <div className="mt-8 rounded-2xl border border-gray-200 bg-white p-5 text-xs text-gray-700">
        <div className="font-bold text-[#7A0C2E]">{te ? "గోప్యత / ఫిర్యాదుల సంప్రదింపు" : "Privacy / grievance contact"}</div>
        <div className="mt-2 space-y-1">
          <div>{te ? "సంప్రదింపు" : "Contact"}: <LocaleAnchor className="underline" href={SUPPORT_ROUTE}>{te ? "సహాయ కేంద్రం" : "Help centre"}</LocaleAnchor></div>
          {SITE_CONFIG.owner.contactNumber ? <div>WhatsApp/Phone: {SITE_CONFIG.owner.contactNumber}</div> : null}
          {SITE_CONFIG.owner.location ? <div>Address: {SITE_CONFIG.owner.location}</div> : null}
          <div>{te ? "ఫిర్యాదు: అందినట్టు 24 గంటల్లో తెలియజేస్తాం, 7 రోజుల్లో పరిష్కరిస్తాం" : "Complaint: acknowledged within 24h, resolved within 7 days"}</div>
          <div role="status">{te ? "ఈ deployment లో ఇమెయిల్ సంప్రదింపు చిరునామా సెట్ కాలేదు. సహాయ కేంద్రంలో ticket పెట్టండి; public launch కు ముందు operator నిజమైన contact configure చేసి చెక్ చేయాలి." : "No email contact is configured for this deployment. Raise a ticket in the Help centre; the operator must configure and verify a real contact before public launch."}</div>
        </div>
      </div>

      <div className="mt-6 flex flex-wrap gap-3 text-xs">
        <Link href="/pricing" className="underline text-[#7A0C2E] font-bold">{te ? "ధరలు" : "Pricing"}</Link>
        <Link href="/terms" className="underline text-[#7A0C2E] font-bold">{te ? "నిబంధనలు" : "Terms"}</Link>
        <Link href="/refund" className="underline text-[#7A0C2E] font-bold">{te ? "రీఫండ్" : "Refund"}</Link>
        <Link href="/safety" className="underline text-[#7A0C2E] font-bold">{te ? "భద్రత" : "Safety"}</Link>
      </div>
    </div>
  );
}


function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section id={legalSectionId(title)} data-legal-section className="mt-6 scroll-mt-24">
      <h2 className="font-bold text-[#7A0C2E] telugu">{title}</h2>
      <div className="mt-2 text-sm text-gray-700 telugu leading-relaxed [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:space-y-1.5">
        {children}
      </div>
    </section>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
