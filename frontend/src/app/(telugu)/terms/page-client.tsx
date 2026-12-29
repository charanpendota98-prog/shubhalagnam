"use client";
import { termsPromotionPhrase, termsServicePhrase } from "@/lib/channel-status";
import "@/components/trust-workspace.css";

/** TERMS OF USE — neat Telugu / clean English via toggle. */
import Link from "@/components/LocaleLink";
import { SITE_CONFIG } from "@/lib/site-config";
import { SUPPORT_ROUTE } from "@/lib/policy-facts";
// Legal copy avoids a hard-coded channel count: CHANNEL_STATS.total is auto-generated
// with external_status_checked=false (live links unverified), so no number is stated
// until the channel directory is verified live.
import { useLang } from "@/lib/lang";
import LegalSectionIndex, { legalIndexItems, legalSectionId } from "@/components/LegalSectionIndex";

const LAST_UPDATED = "19 Dec 2026";

/** Section titles in page order, [Telugu, English]. The contents index is rendered from
 *  this list during the server render, so it is in the first HTML byte: a nav that only
 *  appeared after hydration used to push every section down by its own height.
 *  The spec legal-index-ssr.spec.ts pins these against the headings that actually render. */
const SECTION_TITLES: Array<[string, string]> = [
  ["1. ఈ సేవ ఏంటి", "1. What this service is"],
  ["2. ఎవరు join అవ్వచ్చు (Eligibility)", "2. Eligibility (who can join)"],
  ["3. మీ బాధ్యత (profile & content)", "3. Your responsibility (profile & content)"],
  ["4. అధికారిక సంప్రదింపుల పాలసీ (Consent-Driven Requests Policy)", "4. Official Consent-Driven Requests Policy"],
  ["5. వీటిని చేస్తే ban అవుతారు (Prohibited conduct)", "5. Prohibited conduct (these get you banned)"],
  ["6. ఫీజులు & చెల్లింపులు", "6. Fees & payments"],
  ["7. మా పరిమితులు (liability)", "7. Our limits (liability)"],
  ["8. ఖాతా నిలిపివేత / రద్దు", "8. Account suspend / terminate"],
  ["9. వర్తించే చట్టం & మార్పులు", "9. Governing law & changes"],
  ["10. రెఫరల్ ప్రోగ్రామ్ (Referral programme)", "10. Referral programme"],
  ["11. ఫిర్యాదులు (Grievances)", "11. Grievances"],
];

export default function TermsPage() {
  const { lang } = useLang();
  const te = lang === "te";
  return (
    <div className="mv-trust-workspace max-w-3xl mx-auto px-4 py-8 pb-36">
      <h1 className="text-2xl md:text-3xl font-extrabold text-[#7A0C2E] telugu">
        {te ? "నిబంధనలు & షరతులు (Terms of Use)" : "Terms of Use"}
      </h1>
      <div className="text-xs text-gray-500 mt-1">
        {te ? "చివరిగా అప్‌డేట్ చేసినది" : "Last updated"}: {LAST_UPDATED} • {SITE_CONFIG.legalName} ({SITE_CONFIG.domain})
      </div>

      <p data-testid="policy-payment-fact" className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm">{te ? "పెయిడ్ చెల్లింపు (checkout) ఇంకా తెరవలేదు — ఈరోజు ఇక్కడ ఏదీ కొనలేరు, అది తెరిచే వరకు మన వివాహ క్రెడిట్‌ల కోసం ఎవరికీ డబ్బు పంపవద్దు. ప్లాన్లు, ధరలు సమాచారం కోసం మాత్రమే చూపిస్తున్నాం. మీరు ఇప్పటికే క్రెడిట్‌లకు డబ్బు చెల్లించి ఉంటే, మీ రీఫండ్ మరియు క్రెడిట్ హక్కులకు ఏ మార్పూ లేదు." : "Paid checkout has not opened yet, so there is nothing to buy today, and you should not send money to anyone for Mana Vivaha credits until it does. Plans and prices are shown for information only. If you have already paid for credits, your refund and credit rights are unchanged."}</p>

      <LegalSectionIndex te={te} items={legalIndexItems(SECTION_TITLES, te)} />

      <Section title={te ? "1. ఈ సేవ ఏంటి" : "1. What this service is"}>
        <ul>
          {te ? (
            <>
              <li>మన వివాహ (Manavivaha) ఒక <b>Telugu matrimony platform</b> — Telangana, Andhra Pradesh &amp;
                other-state/NRI Telugu families కి <b>{termsServicePhrase(te)}</b>.</li>
              <li>మేము <b>broker కాదు, marriage guarantee ఇవ్వము</b> — మా పని: correct profiles ని correct families కి చేర్చడం,
                safe &amp; respect తో.</li>
              <li>Website: {SITE_CONFIG.domain} • Telegram channel directory • WhatsApp sharing • Telegram: {SITE_CONFIG.officialChannel}</li>
            </>
          ) : (
            <>
              {/* The space is explicit: JSX drops a newline next to a closing tag, which welded
                  "service" to "for" in the served HTML. */}
              <li>మన వివాహ (Manavivaha) is a <b>Telugu matrimony platform</b> — a <b>{termsServicePhrase(te)}</b>{" "}
                for Telangana, Andhra Pradesh &amp; other-state/NRI Telugu families.</li>
              <li>We are <b>not brokers and give no marriage guarantee</b> — our job: bringing the right profiles to the right families,
                safely &amp; respectfully.</li>
              <li>Website: {SITE_CONFIG.domain} • Telegram channel directory • WhatsApp sharing • Telegram: {SITE_CONFIG.officialChannel}</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "2. ఎవరు join అవ్వచ్చు (Eligibility)" : "2. Eligibility (who can join)"}>
        <ul>
          {te ? (
            <>
              <li>Bride: <b>18+</b> మరియు Groom: <b>21+</b> (Indian marriage law ప్రకారం).</li>
              <li>ఇది <b>వివాహ సంబంధాల కోసం</b> మాత్రమే — dating సేవ కాదు.</li>
              <li>Profile ని <b>స్వ-ఇచ్ఛతో</b> (own will) సృష్టించాలి — కుటుంబం సహాయం చేయవచ్చు, కానీ <b>ఆ profile యజమాని సమ్మతితో</b> మాత్రమే. వేరొకరి పేరుతో, వాళ్ల అనుమతి లేకుండా profile సృష్టించకూడదు.</li>
              <li>మీరు <b>చట్టబద్ధంగా వివాహం చేసుకోవడానికి అర్హులు</b> అయి ఉండాలి — ఇప్పుడు వివాహ బంధంలో ఉండకూడదు.</li>
              <li>ఒక్క వ్యక్తికి — ఒక్క <b>active profile మాత్రమే</b> (duplicate profiles ban అవుతాయి).</li>
              <li>మా టీమ్ రివ్యూ కోసం ఫోటో అడగొచ్చు. రివ్యూ ఇవ్వకపోతే ఆ బ్యాడ్జ్ రాదు; మిగతా ఏదీ మారదు.</li>
            </>
          ) : (
            <>
              <li>Bride: <b>18+</b> and Groom: <b>21+</b> (as per Indian marriage law).</li>
              <li>This service is for <b>marriage introductions only</b> — it is not a dating service.</li>
              <li>Profiles must be created of your <b>own free will</b> — family can help, but only <b>with the consent of the person the profile belongs to</b>. Do not create a profile in someone else&apos;s name without their permission.</li>
              <li>You must be <b>legally free to marry</b> — not currently married.</li>
              <li>One person — one <b>active profile only</b> (duplicates get banned).</li>
              <li>We may ask for a photo so our team can review it. Without a review the profile does not get the reviewed badge; nothing else changes.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "3. మీ బాధ్యత (profile & content)" : "3. Your responsibility (profile & content)"}>
        <ul>
          {te ? (
            <>
              <li>ఇచ్చే details <b>నిజం</b> గా ఉండాలి — age, marital status, job, income, caste, photo.</li>
              <li>Fake ఫోటోలు, ఇతరుల ఫోటోలు, edit చేసిన ఫోటోలు → <b>వెంటనే ban</b> + legal action.</li>
              <li>మీ profile కి copyright మీదే. Profile post ని {termsPromotionPhrase(te)} promote చెయ్యడానికి <b>permission ఇస్తున్నారు</b> (name, photo, details తో — మీ privacy settings బట్టి).</li>
              <li>Photo private mode / watermark — ఈ options ఉన్నాయి, మీ ఇష్టం.</li>
            </>
          ) : (
            <>
              <li>Details you give must be <b>true</b> — age, marital status, job, income, caste, photo.</li>
              <li>Fake photos, other people&apos;s photos, morphed images → <b>immediate ban</b> + legal action.</li>
              <li>Your profile&apos;s copyright stays yours. You give <b>permission</b> to promote your profile post on {termsPromotionPhrase(false)} (name, photo, details — per your privacy settings).</li>
              <li>Photo private mode / watermark — these options exist, your choice.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "4. అధికారిక సంప్రదింపుల పాలసీ (Consent-Driven Requests Policy)" : "4. Official Consent-Driven Requests Policy"}>
        <ul>
          {te ? (
            <>
              <li><b>అనవసర చాటింగ్ / DM ఫీచర్ ఉండదు</b> — స్పామ్ మరియు మోసాలను అరికట్టడానికి ఇరు కుటుంబాల సమ్మతి ఆధారిత విధానం మాత్రమే అమలులో ఉంటుంది.</li>
              <li>మీ <b>Interest Request</b> మీ ఖాతాలో నమోదు అవుతుంది. మేము మా సందేశ సేవ ద్వారా తెలియజేయవచ్చు; సందేశం చేరిందని లేదా చదివారని మాత్రం నిర్ధారించలేము.</li>
              <li>Profile owner accept చేసిన తర్వాత అంగీకరించిన రిక్వెస్ట్‌ల పేజీలో contact వివరాలు కనిపిస్తాయి. తిరస్కరించిన requests contact వివరాలు బహిర్గతం కావు.</li>
              <li>ఒక రిక్వెస్ట్ = ఒక క్రెడిట్. ఒకవేళ తిరస్కరించబడినా లేదా 7 రోజుల్లో స్పందన లేకపోయినా క్రెడిట్ 100% రీఫండ్ చేయబడుతుంది.</li>
              <li>రోజువారీ పరిమితులు మరియు డూప్లికేట్ ప్రొటెక్షన్ నిబంధనలు ఖచ్చితంగా అమలు చేయబడతాయి.</li>
            </>
          ) : (
            <>
              <li><b>No casual chatting / DM feature</b> — to eliminate spam and protect privacy, communication is strictly consent-driven between families.</li>
              <li>Your <b>Interest Request</b> is recorded in your account. We may notify you through our messaging service, but we cannot confirm the message arrived or was read.</li>
              <li>Contact details appear in the request you sent after the profile owner accepts. Contact details of declined requests are not disclosed.</li>
              <li>One request = one credit. On decline or no-response within 7 days, your credit is 100% refunded to your balance.</li>
              <li>Daily limits and anti-spam duplicate request guards are strictly enforced.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "5. వీటిని చేస్తే ban అవుతారు (Prohibited conduct)" : "5. Prohibited conduct (these get you banned)"}>
        <ul>
          {te ? (
            <>
              <li><b>ముందుగా డబ్బు (advance), నమోదు రుసుము (registration fee), వీసా (visa) లేదా ఆసుపత్రి (hospital) పేరుతో డబ్బు అడగడం</b> — ఇది fraud. Report అయితే ban + police complaint.</li>
              <li>వేధింపులు, కులం/మతం పేరుతో దూషణలు, వెంటపడటం, పదేపదే అయిష్టమైన requests.</li>
              <li>Business promotions, ads, other websites links channel/WhatsApp లో పెట్టడం.</li>
              <li>Other profiles data (photos/numbers) ని బయట share చెయ్యడం.</li>
              <li>ఆటోమేటిక్ scraping, bots, ఒకేసారి చాలా fake registrations.</li>
            </>
          ) : (
            <>
              <li><b>Asking for advance / registration / visa / hospital money</b> — this is fraud. On report: ban + police complaint.</li>
              <li>Harassment, caste/religion abuse, stalking, repeated unwanted requests.</li>
              <li>Posting business promotions, ads, or other websites&apos; links in {termsPromotionPhrase(te)}.</li>
              <li>Sharing other profiles&apos; data (photos/numbers) outside.</li>
              <li>Automated scraping, bots, bulk fake registrations.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "6. ఫీజులు & చెల్లింపులు" : "6. Fees & payments"}>
        <ul>
          {te ? (
            <>
              <li>Plans, add-ons, renewal prices — <Link href="/pricing" className="underline font-bold">/pricing</Link> page లో clear గా ఉన్నాయి.</li>
              <li>Free tier: మొదటి 3 requests FREE (card details అవసరం లేదు).</li>
              <li><b>Auto-renewal లేదు</b>. Paid checkout ప్రస్తుతం అందుబాటులో లేదు. Verified checkout destination కనిపించే వరకు డబ్బు పంపవద్దు. Paid checkout ప్రారంభించే ముందు payment handling వివరాలను update చేస్తాం.</li>
              <li>Refund rules → <Link href="/refund" className="underline font-bold">/refund</Link> policy లో.</li>
              <li>Prices ఎప్పుడైనా మార్చొచ్చు — కానీ మీరు pay చేసిన plan features ఇవ్వకుండా ఉండం.</li>
            </>
          ) : (
            <>
              <li>Plans, add-ons, renewal prices — clearly listed on the <Link href="/pricing" className="underline font-bold">/pricing</Link> page.</li>
              <li>Free tier: first 3 requests FREE (no card details needed).</li>
              <li><b>No auto-renewal</b>. Paid checkout is currently unavailable. Do not send money until a verified checkout destination is shown. Payment handling details will be updated before paid checkout is enabled.</li>
              <li>Refund rules → in the <Link href="/refund" className="underline font-bold">/refund</Link> policy.</li>
              <li>Prices may change anytime — but we never withhold features of a plan you paid for.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "7. మా పరిమితులు (liability)" : "7. Our limits (liability)"}>
        <ul>
          {te ? (
            <>
              <li>Profiles ని verify చెయ్యడానికి మేము best efforts పెడతాం (photo review, ID review) — కానీ <b>100% guarantee ఇవ్వలేము</b>.
                మీరే కూడా verify చెయ్యాలి (meeting, documents, family background).</li>
              <li>వ్యక్తి వేరే వ్యక్తి మధ్య జరిగే matter, meetings, money dealings కి మేము <b>party కాదు, responsible కాదు</b>.</li>
              <li>మేము ఇచ్చే service maximum liability = <b>మీ last 3 months లో pay చేసిన amount</b> వరకే.</li>
              <li>Fraud జరిగిన వెంటనే <Link href="/safety" className="underline font-bold">{te ? "భద్రతా కేంద్రం" : "Safety Center"}</Link> లో report చెయ్యండి — మేము 24 గంటల్లో చర్య తీసుకుంటాం (hide/ban + help).</li>
            </>
          ) : (
            <>
              <li>We put best efforts into verifying profiles (photo review, ID review) — but <b>cannot give 100% guarantee</b>.
                You must verify too (meeting, documents, family background).</li>
              <li>For matters, meetings, or money dealings between individuals, we are <b>not a party and not responsible</b>.</li>
              <li>Our maximum liability = <b>the amount you paid in the last 3 months</b>, at most.</li>
              <li>Report fraud immediately in <Link href="/safety" className="underline font-bold">{te ? "భద్రతా కేంద్రం" : "Safety Center"}</Link> — we act within 24h (hide/ban + help).</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "8. ఖాతా నిలిపివేత / రద్దు" : "8. Account suspend / terminate"}>
        <ul>
          {te ? (
            <>
              <li>నిబంధనలు ఉల్లంఘించడం, fake వివరాలు, మోసం ఫిర్యాదులు, పదేపదే complaints → warning → <b>hide</b> → <b>ban</b>.</li>
              <li>Banned accounts&apos; remaining credits refund అవ్వవు (fraud cases లో).</li>
              <li>Ban తప్పు అని అనిపిస్తే — <Link href="/safety" className="underline font-bold">{te ? "భద్రతా కేంద్రం" : "Safety Center"}</Link> లోని Safety Center నుంచి appeal చేయవచ్చు, లేదా <Link href={SUPPORT_ROUTE} className="underline font-bold">సహాయ కేంద్రంలో ticket</Link> పెట్టవచ్చు. మేము మళ్లీ review చేస్తాం (స్పందన సమయాలు §11 లో ఉన్నాయి).</li>
              <li>మీ ఖాతా పేజీలో రెండు వేరే పనులు ఉన్నాయి: <b>Hide profile</b> (ప్రొఫైల్ దాచు — రికార్డ్ ఉంటుంది, మళ్లీ చూపించుకోవచ్చు) మరియు <b>Delete my account</b> (డేటా శాశ్వతంగా తొలగింపు — 14 రోజుల తర్వాత, ఆ తేది ముందే చెబుతాం). Delete చేసినప్పుడు credits డబ్బుగా ఇవ్వబడవు; Hide లో బ్యాలెన్స్ ఖాతాతోనే ఉంటుంది, తిరిగి వచ్చినప్పుడు అలాగే ఉంటుంది. వివరాలు /data-deletion లో.</li>
            </>
          ) : (
            <>
              <li>Terms violations, fake details, fraud reports, repeated complaints → warning → <b>hide</b> → <b>ban</b>.</li>
              <li>Banned accounts&apos; remaining credits are not refunded (in fraud cases).</li>
              <li>If you think a ban was a mistake, you can appeal from the Safety Center at <Link href="/safety" className="underline font-bold">{te ? "భద్రతా కేంద్రం" : "Safety Center"}</Link>, or <Link href={SUPPORT_ROUTE} className="underline font-bold">raise a ticket in the Help centre</Link>. We review it again (response times are in section 11).</li>
              <li>Your account page has two different actions: <b>Hide profile</b> (the record stays and you can show the profile again) and <b>Delete my account</b> (your data is erased, 14 days after you confirm, and we state that date before you confirm). Deleting does not pay out credits in cash; after a hide the balance stays on the account and is there when you come back. Details are on /data-deletion.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "9. వర్తించే చట్టం & మార్పులు" : "9. Governing law & changes"}>
        <ul>
          {te ? (
            <>
              <li>ఈ terms <b>Indian law</b> బట్టి, disputes కి <b>Hyderabad, Telangana</b> courts jurisdiction.</li>
              <li>Terms update అయితే ఈ page లో date మారుస్తాం — కొత్త features కి చిన్న additions జరుగుతాయి.</li>
              <li>Dispute ఉంటే — ముందు <Link href={SUPPORT_ROUTE} className="underline font-bold">సహాయ కేంద్రంలో</Link> ticket పెట్టండి (48 గంటల్లో అందిందని చెబుతాం, 30 రోజుల్లో పరిష్కరించడానికి ప్రయత్నిస్తాం).</li>
            </>
          ) : (
            <>
              <li>These terms follow <b>Indian law</b>; disputes fall under <b>Hyderabad, Telangana</b> courts&apos; jurisdiction.</li>
              <li>When terms update, we change the date on this page — small additions come with new features.</li>
              <li>If you have a dispute — first <Link href={SUPPORT_ROUTE} className="underline font-bold">raise a ticket in the Help centre</Link> (we acknowledge within 48 hours and try to resolve within 30 days).</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "10. రెఫరల్ ప్రోగ్రామ్ (Referral programme)" : "10. Referral programme"}>
        <ul data-testid="terms-referral-section">
          {te ? (
            <>
              <li><b>ప్రస్తుత స్థితి:</b> Paid checkout అందుబాటులోకి వచ్చే వరకు referrals ని <b>track మాత్రమే</b> చేస్తాం. ఏదీ wallet లో credit కాదు, ఏ payout జరగదు. Payouts ప్రారంభించే ముందు ఈ page లో తెలియజేస్తాం.</li>
              <li><b>ఎవరు పాల్గొనవచ్చు:</b> phone verify అయిన, 18+ వయస్సు ఉన్న సభ్యులు. ప్రతి వ్యక్తికి ఒక్క referral account మాత్రమే. మీరు invite చేసిన friend మొదటి qualifying paid plan కి ఒక్కసారి మాత్రమే commission వస్తుంది; అదే member మళ్ళీ కొన్నా రెండోసారి రాదు.</li>
              <li><b>ఎప్పుడు లెక్కలోకి వస్తుంది:</b> payment gateway లో capture అయ్యి, refund/dispute కాని, verification మరియు fraud checks దాటిన sale మాత్రమే. Refund లేదా chargeback అయితే ఆ commission (మరియు దాని వల్ల వచ్చిన bonus) రద్దు అవుతుంది.</li>
              <li><b>Wallet:</b> commission మొదట <b>Pending</b> లో ఉంటుంది, waiting period తర్వాత Available అవుతుంది. కొంత భాగం holdback గా ఉంచవచ్చు. ప్రస్తుత amounts, bonus thresholds, తేదీలు మీ referral page లో చూపిస్తాం; పరిమితులను తగ్గించవచ్చు, కానీ ఎప్పటికీ పెంచము; ఇప్పటికే నమోదైన entries మార్చము.</li>
              <li><b>Withdrawal (ప్రారంభమైనప్పుడు):</b> minimum మొత్తం, user భరించే fee, KYC/PAN, మరియు మొదటి withdrawal కి ముందు కనీసం కొన్ని cleared sales వంటి షరతులు వర్తిస్తాయి. Payment gateway, tax (TDS/GST) నియమాలు మరియు చట్టపరమైన ఆమోదాలు పూర్తయ్యే వరకు payouts ఉండవు.</li>
              <li><b>Fraud నియంత్రణ:</b> ఒకే phone, device, email లేదా payment instrument తో ఉన్న self-referrals, duplicate accounts, test accounts కి commission రాదు. అనుమానాస్పద cluster ని review లో పెట్టవచ్చు; మీరు appeal చేయవచ్చు (క్రింది Grievance చూడండి). కుటుంబ సభ్యులు ఒకే device వాడితే వెంటనే రద్దు చేయకుండా review చేస్తాం.</li>
              <li><b>ఆదాయ హామీ లేదు:</b> ఇది ఉద్యోగం లేదా ఆదాయ మార్గం కాదు. Friends కి earnings గురించి వాగ్దానాలు చెయ్యకండి. Spam, తప్పుడు ప్రకటనలు, కొనుగోలు చేయించడానికి ఒత్తిడి చేయడం నిషేధం; అలా చేస్తే referral ఖాతా నిలిపివేయవచ్చు.</li>
              <li><b>మార్పులు:</b> ఈ ప్రోగ్రామ్ ని ఎప్పుడైనా నిలిపివేయవచ్చు లేదా మార్చవచ్చు; అప్పటికే చట్టబద్ధంగా నమోదైన entries గౌరవిస్తాం. వివరాల కోసం <Link href="/referral" className="underline">Referral page</Link> చూడండి.</li>
            </>
          ) : (
            <>
              <li><b>Current status:</b> until paid checkout is live, referrals are <b>tracked only</b>. Nothing is credited to a wallet and no payout happens. We will announce on this page before payouts start.</li>
              <li><b>Who can take part:</b> phone-verified members aged 18 or over, one referral account per person. A friend you invite earns a commission once, on their first qualifying paid plan. A repeat purchase by the same member does not earn a second one.</li>
              <li><b>What counts:</b> only a sale that the payment gateway has captured, that is not refunded or disputed, and that passes verification and fraud checks. If a sale is refunded or charged back, its commission (and any bonus that depended on it) is reversed.</li>
              <li><b>Wallet:</b> a commission starts as <b>Pending</b> and becomes Available after a waiting period. Part of it may be held back. Current amounts, bonus thresholds and dates are shown on your referral page. Limits can be lowered but never raised, and entries already recorded are never rewritten.</li>
              <li><b>Withdrawal (when it starts):</b> conditions apply, such as a minimum amount, a fee paid by the member, KYC/PAN, and a minimum number of cleared sales before the first withdrawal. No payouts happen until the payment gateway, tax (TDS/GST) and legal approvals are in place.</li>
              <li><b>Fraud controls:</b> no commission for self-referrals, duplicate or test accounts, or accounts that share a phone, device, email or payment instrument with the referrer. A suspicious cluster may be held for review, and you can appeal (see Grievances below). Family members sharing one device are reviewed, not cancelled automatically.</li>
              <li><b>No income promise:</b> this is not a job or a way to earn a living. Do not promise earnings to friends. Spam, false claims and pressuring people to buy are prohibited and can lead to the referral account being suspended.</li>
              <li><b>Changes:</b> we may pause or change the programme at any time; entries already recorded under the rules are honoured. See the <Link href="/referral" className="underline">Referral page</Link> for details.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "11. ఫిర్యాదులు (Grievances)" : "11. Grievances"}>
        <ul data-testid="terms-grievance-section">
          {te ? (
            <>
              <li>Referral, wallet, account లేదా ఈ terms గురించి ఫిర్యాదు ఉంటే, <Link href={SUPPORT_ROUTE} className="underline font-bold">సహాయ కేంద్రంలో ticket పెట్టండి</Link>. అన్ని ఫిర్యాదులు ఈ మార్గం ద్వారానే వస్తాయి.</li>
              <li>ఫిర్యాదు అందినట్టు 24 గంటల్లో తెలియజేస్తాం, 7 రోజుల్లో పరిష్కరిస్తాం. Referral commission నిలిపివేత లేదా reversal పై appeal చేస్తే, మీ account వివరాలతో మళ్ళీ review చేస్తాం.</li>
              <li>చెల్లింపు లేదా ప్లాన్ వివాదం అయితే §9 లో చెప్పిన గడువు వర్తిస్తుంది: 48 గంటల్లో అందిందని చెబుతాం, 30 రోజుల్లో పరిష్కరించడానికి ప్రయత్నిస్తాం.</li>
            </>
          ) : (
            <>
              <li>For a complaint about referrals, your wallet, your account or these terms, <Link href={SUPPORT_ROUTE} className="underline font-bold">raise a ticket in the Help centre</Link>. All grievances go through this route.</li>
              <li>We acknowledge a complaint within 24 hours and resolve it within 7 days. If a referral commission is held or reversed you can appeal, and we will review it again with your account details.</li>
              <li>A dispute about a payment or a plan follows section 9: acknowledged within 48 hours, and we try to resolve it within 30 days.</li>
            </>
          )}
        </ul>
      </Section>

      <section aria-labelledby="business-contact-heading" className="mt-8 rounded-2xl border border-gray-200 bg-white p-5 text-sm text-gray-700">
        <h2 id="business-contact-heading" className="font-bold text-[#7A0C2E]">{te ? "Business contact వివరాలు" : "Business contact details"}</h2>
        <p className="mt-3">{te ? "సంప్రదింపు" : "Contact"}: <LocaleAnchor className="underline" href={SUPPORT_ROUTE}>{te ? "సహాయ కేంద్రం" : "Help centre"}</LocaleAnchor></p>
        {SITE_CONFIG.owner.name ? <p className="mt-2">{te ? "వ్యాపార సంప్రదింపు" : "Business contact"}: {SITE_CONFIG.owner.name}</p> : null}
        {SITE_CONFIG.owner.contactNumber ? <p className="mt-2"><LocaleAnchor className="underline" href={`tel:${SITE_CONFIG.owner.contactNumber}`}>{SITE_CONFIG.owner.contactNumber}</LocaleAnchor></p> : null}
        <p className="mt-3">{te ? "ఇవి సంప్రదింపు వివరాలు మాత్రమే. ఈ పేజీ డిజిటల్ సంతకం లేదా సేవా ఒప్పందం అంగీకారానికి రుజువు కాదు." : "These are contact details only. This page is not proof of a digital signature or acceptance of a service agreement."}</p>
      </section>

      <div className="mt-6 flex flex-wrap gap-3 text-xs">
        <Link href="/pricing" className="underline text-[#7A0C2E] font-bold">{te ? "ధరలు" : "Pricing"}</Link>
        <Link href="/refund" className="underline text-[#7A0C2E] font-bold">{te ? "రీఫండ్ పాలసీ" : "Refund Policy"}</Link>
        <Link href="/privacy" className="underline text-[#7A0C2E] font-bold">{te ? "గోప్యత" : "Privacy"}</Link>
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
