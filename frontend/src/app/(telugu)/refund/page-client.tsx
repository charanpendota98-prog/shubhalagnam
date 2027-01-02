"use client";
import "@/components/trust-workspace.css";

/** REFUND & CANCELLATION POLICY — neat Telugu / clean English via toggle. */
import Link from "@/components/LocaleLink";
import { SITE_CONFIG } from "@/lib/site-config";
import { SUPPORT_ROUTE } from "@/lib/policy-facts";
import { useLang } from "@/lib/lang";
import LegalSectionIndex, { legalIndexItems, legalSectionId } from "@/components/LegalSectionIndex";

const LAST_UPDATED = "17 Nov 2026";

/** Section titles in page order, [Telugu, English]. The contents index is rendered from
 *  this list during the server render, so it is in the first HTML byte: a nav that only
 *  appeared after hydration used to push every section down by its own height.
 *  The spec legal-index-ssr.spec.ts pins these against the headings that actually render. */
const SECTION_TITLES: Array<[string, string]> = [
  ["1. ఏమి refund అవుతుంది", "1. What gets refunded"],
  ["2. ఏమి refund అవ్వదు", "2. What is NOT refunded"],
  ["3. Refund ఎలా అడగాలి", "3. How to ask for a refund (process)"],
  ["4. రద్దు (Cancellation)", "4. Cancellation"],
  ["5. GST, ఇన్వాయిస్‌లు & రసీదులు", "5. GST, invoices & receipts"],
  ["6. చార్జ్‌బ్యాక్‌లు / వివాదాలు", "6. Chargebacks / disputes"],
];

export default function RefundPage() {
  const { lang } = useLang();
  const te = lang === "te";
  return (
    <div className="mv-trust-workspace max-w-3xl mx-auto px-4 pt-3 pb-36 sm:pt-8">
      <h1 className="text-2xl md:text-3xl font-extrabold text-[#7A0C2E] telugu">
        {te ? "రీఫండ్ & రద్దు విధానం (Refund & Cancellation Policy)" : "Refund & Cancellation Policy"}
      </h1>
      <div className="text-xs text-gray-500 mt-0.5">{te ? "చివరిగా అప్‌డేట్ చేసినది" : "Last updated"}: {LAST_UPDATED} • {SITE_CONFIG.legalName} ({SITE_CONFIG.domain})</div>

      <div className="mt-3 rounded-2xl bg-[#FFF8E1] border border-[#B8860B]/30 px-4 py-3 text-sm telugu text-[#7A0C2E]">
        {te ? (
          <><b>Short గా:</b> మీరు pay చేసిన amount కి <b>profile credits</b> వస్తాయి. ఈ credits
            వాడలేదు అంటే — 7 రోజుల్లో full refund అడగొచ్చు. వాడిన తర్వాత మిగిలిన credits కి refund ఇవ్వము
            (కానీ decline అయితే ఆ request credit మళ్లీ వస్తుంది). Auto-renewal లేదు, hidden charges లేవు.</>
        ) : (
          <><b>In short:</b> your payment buys <b>profile credits</b>. If you haven&apos;t used them —
            full refund within 7 days. No refund on leftover credits after use
            (but a declined request&apos;s credit comes back). No auto-renewal, no hidden charges.</>
        )}
      </div>

      <p data-testid="policy-payment-fact" className="mt-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm">{te ? "పెయిడ్ చెల్లింపు (checkout) ఇంకా తెరవలేదు — ఈరోజు ఇక్కడ ఏదీ కొనలేరు, అది తెరిచే వరకు మన వివాహ క్రెడిట్‌ల కోసం ఎవరికీ డబ్బు పంపవద్దు. ప్లాన్లు, ధరలు సమాచారం కోసం మాత్రమే చూపిస్తున్నాం. మీరు ఇప్పటికే క్రెడిట్‌లకు డబ్బు చెల్లించి ఉంటే, మీ రీఫండ్ మరియు క్రెడిట్ హక్కులకు ఏ మార్పూ లేదు." : "Paid checkout has not opened yet, so there is nothing to buy today, and you should not send money to anyone for Mana Vivaha credits until it does. Plans and prices are shown for information only. If you have already paid for credits, your refund and credit rights are unchanged."}</p>

      <LegalSectionIndex te={te} items={legalIndexItems(SECTION_TITLES, te)} />

      <Section title={te ? "1. ఏమి refund అవుతుంది" : "1. What gets refunded"}>
        <ul>
          {te ? (
            <>
              <li><b>Zero usage (7 days):</b> Register అయి ₹99 లేదా అంతకంటే ఎక్కువ pay చేసి, <b>ఒక్క request కూడా</b> పంపకపోతే —
                payment date నుంచి <b>7 రోజుల</b> లోపు అడిగితే <b>100% refund</b> (అదే చెల్లింపు మార్గానికి).</li>
              <li><b>Decline / no response:</b> మీ request ని target వాళ్లు decline చేస్తే లేదా{" "}
                <b>7 రోజుల</b> లో respond అవ్వకపోతే — ఆ <b>1 credit మళ్లీ మీ account కి</b> refund అవుతుంది{" "}
                (మీరు ఏమీ చేయక్కర్లేదు — ఇది ఆటోమేటిక్‌గా జరుగుతుంది).</li>
              <li><b>రెండుసార్లు చెల్లింపు / తప్పు చెల్లింపు:</b> ఒకే ఆర్డర్ రెండు సార్లు చెల్లిస్తే, పరిశీలించి 3–5 పని దినాల్లో రీఫండ్ ఇస్తాం.</li>
              <li><b>సాంకేతిక లోపం:</b> మీ చెల్లింపు విజయవంతమైంది కానీ క్రెడిట్లు చేరకపోతే — స్క్రీన్‌షాట్ పంపండి, 24 గంటల్లో సరిచేయడం లేదా రీఫండ్ చేయడం లక్ష్యం. 24 గంటల లక్ష్యం ఉన్న ఒకే ఒక సందర్భం ఇది; మిగిలిన అన్ని రీఫండ్ రిక్వెస్ట్‌లకు §3 లో చెప్పిన 2 పని దినాల నిర్ణయ సమయం వర్తిస్తుంది.</li>
            </>
          ) : (
            <>
              <li><b>Zero usage (7 days):</b> registered and paid ₹99 or more but sent <b>not even one request</b> —
                ask within <b>7 days</b> of payment date for <b>100% refund</b> (to the same payment method).</li>
              <li><b>Decline / no response:</b> if the target declines your request or doesn&apos;t
                respond within <b>7 days</b> — that <b>1 credit is refunded to your account</b>{" "}
                (this happens automatically, with nothing for you to do).</li>
              <li><b>Duplicate / wrong payment:</b> if one order gets paid twice, we verify and refund in 3–5 working days.</li>
              <li><b>Technical failure:</b> payment succeeded but credits weren&apos;t added — send a screenshot; we target a fix or refund within 24 hours. This is the one case with a 24-hour target; every other refund request follows the 2-working-day decision in section 3.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "2. ఏమి refund అవ్వదు" : "2. What is NOT refunded"}>
        <ul>
          {te ? (
            <>
              <li>Credits <b>వాడిన తర్వాత</b> (రిక్వెస్ట్ పంపిన తర్వాత) — సేవ అందింది కాబట్టి.</li>
              <li>ఫోన్ నంబర్లు ఇచ్చాక లేదా సంబంధం ఖరారైన తర్వాత.</li>
              <li>తప్పుడు వివరాలు ఇచ్చి ఖాతా బ్లాక్ అయిన సందర్భాలు.</li>
              <li>నిబంధనలు ఉల్లంఘించి నిషేధానికి గురైన ఖాతాలు (మోసం, ముందు డబ్బు అడగడం, వేధింపు).</li>
              <li><b>Bureau / B2B ప్లాన్లు</b> — నెలవారీ సేవ కాబట్టి చక్రం మొదలైన తర్వాత రీఫండ్ లేదు (చక్రం మొదలవకపోతే 7 రోజుల లోపు సర్దుబాటు లేదా రీఫండ్).</li>
              <li>యాడ్-ఆన్ సేవలు (బూస్ట్ / ఎవరు చూసారు / వేద గుణమేళనం నివేదిక) — యాక్టివేట్ అయ్యాక రీఫండ్ లేదు.</li>
            </>
          ) : (
            <>
              <li>Credits <b>after use</b> (after sending a request) — the service was delivered.</li>
              <li>After numbers are shared or a match is finalized.</li>
              <li>Cases where the account was blocked for fake / wrong details.</li>
              <li>Accounts banned for violating terms (fraud, asking advance money, harassment).</li>
              <li><b>Bureau / B2B plans</b> — a monthly service, so no refund after the cycle starts (adjust/refund within 7 days if the cycle hasn&apos;t started).</li>
              <li>Add-on services — no refund after activation.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "3. Refund ఎలా అడగాలి" : "3. How to ask for a refund (process)"}>
        <ol>
          {te ? (
            <>
              <li>{te ? "సహాయ కేంద్రంలో ticket" : "Ticket in the Help centre"}: <Link href={SUPPORT_ROUTE} className="font-bold underline">{te ? "సహాయ కేంద్రం" : "Help centre"}</Link>{SITE_CONFIG.supportPhoneDisplay ? <> • WhatsApp/Phone: <b>{SITE_CONFIG.supportPhoneDisplay}</b></> : null}</li>
              <li>పంపాల్సినవి: ప్రొఫైల్ ID • చెల్లింపు తేదీ • మొత్తం • చెల్లింపు రిఫరెన్స్ / ట్రాన్సాక్షన్ ID • కారణం (ఒక వరుస)</li>
              <li>పరిశీలించి <b>2 పని దినాల్లో</b> అనుమతి లేదా తిరస్కారం తెలియజేస్తాం.</li>
              <li>మీ email అందిన <b>24 గంటల్లో</b> మేము స్పందించి, request అందిందని, ఏమైనా వివరాలు మిస్ అయ్యాయా అని చెబుతాం. Approve లేదా decline నిర్ణయం మాత్రం <b>2 working days</b> లోపు తెలియజేస్తాం.</li>
              <li>అనుమతి అయితే <b>5–7 పని దినాల్లో</b> మీ బ్యాంకు/UPI ఖాతాలో జమ అవుతుంది (బ్యాంకు సమయాన్ని బట్టి).</li>
              <li>రీఫండ్ నిర్ధారణను ఇమెయిల్‌లో పంపిస్తాం.</li>
            </>
          ) : (
            <>
              <li>{te ? "సహాయ కేంద్రంలో ticket" : "Ticket in the Help centre"}: <Link href={SUPPORT_ROUTE} className="font-bold underline">{te ? "సహాయ కేంద్రం" : "Help centre"}</Link>{SITE_CONFIG.supportPhoneDisplay ? <> • WhatsApp/Phone: <b>{SITE_CONFIG.supportPhoneDisplay}</b></> : null}</li>
              <li>Send: Profile ID • payment date • amount • payment reference / transaction ID • reason (1 line)</li>
              <li>We verify and inform approve/decline within <b>2 working days</b>.</li>
              <li>Within <b>24 hours</b> of your email we reply to confirm the request arrived and to say if anything is missing; the approve or decline decision itself comes within <b>2 working days</b>.</li>
              <li>On approval, credited to your bank/UPI in <b>5–7 working days</b> (depends on bank timing).</li>
              <li>Refund confirmation email is sent to you.</li>
            </>
          )}
        </ol>
      </Section>

      <Section title={te ? "4. రద్దు (Cancellation)" : "4. Cancellation"}>
        <ul>
          {te ? (
            <>
              <li>Plan cancel చెయ్యాలంటే — support కి చెప్పండి. మిగిలిన credits <b>validity వరకు</b> వాడుకోవచ్చు.</li>
              <li><b>ఆటో-రిన్యూవల్ లేదు</b> — మీ ప్లాన్ దానంతట అదే రిన్యూ అవ్వదు, గుర్తుచేసే సందేశాలు మాత్రమే వస్తాయి.</li>
              <li>ఖాతా మూసేయాలంటే — మీ ఖాతా పేజీలో <b>ప్రొఫైల్ దాచు</b> లేదా <b>నా ఖాతాను తొలగించండి</b> వాడండి. తొలగిస్తే credits డబ్బుగా ఇవ్వబడవు; దాచితే బ్యాలెన్స్ ఖాతాతోనే ఉంటుంది, తిరిగి వచ్చినప్పుడు వాడవచ్చు.</li>
            </>
          ) : (
            <>
              <li>To cancel a plan — tell support. Remaining credits can be used till <b>validity</b>.</li>
              <li><b>No auto-renewal</b> — your plan never renews automatically; only reminder messages come.</li>
              <li>To close your account — use Hide profile or Delete my account on your account page. Deleting does not pay out credits in cash; after a hide the balance stays on the account and can be used when you come back.</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "5. GST, ఇన్వాయిస్‌లు & రసీదులు" : "5. GST, invoices & receipts"}>
        <ul>
          {te ? (
            <>
              <li>ప్రతి చెల్లింపుకీ రసీదు ఇమెయిల్ లో వస్తుంది.</li>
              <li><b>GST invoice</b> కావాలంటే payment తర్వాత 24 గంటల్లో అడగండి (GSTIN ఉంటే పంపండి) — మా team పంపిస్తుంది.</li>
              <li>ధరలన్నీ INR లో, పన్నులతో సహా (చూపించిన ధరే చివరి ధర).</li>
            </>
          ) : (
            <>
              <li>Receipt for every payment comes on email.</li>
              <li>Need a <b>GST invoice</b>? Ask within 24 hours of payment (send GSTIN if you have one) — our team sends it.</li>
              <li>All prices in INR, inclusive of taxes (shown price is final).</li>
            </>
          )}
        </ul>
      </Section>

      <Section title={te ? "6. చార్జ్‌బ్యాక్‌లు / వివాదాలు" : "6. Chargebacks / disputes"}>
        <ul>
          {te ? (
            <>
              <li>ముందు మా support కి చెప్పండి. మీ complaint కి వర్తించే response మరియు refund సమయాలు ఈ policy లో ఉన్నాయి.</li>
              <li>బ్యాంకు ఛార్జ్‌బ్యాక్ చేస్తే, మా రికార్డులు (చెల్లింపు ID + సేవ వాడకం) పంపిస్తాం.</li>
              <li>మోసపూరిత ఛార్జ్‌బ్యాక్‌లు ఉంటే ఖాతా తాత్కాలికంగా నిలిపివేయబడవచ్చు.</li>
            </>
          ) : (
            <>
              <li>Contact our support first. The response and refund timelines in this policy apply to your complaint.</li>
              <li>If you initiate a bank chargeback, we submit our records (payment ID + service usage).</li>
              <li>Fraudulent chargebacks may lead to temporary account suspension.</li>
            </>
          )}
        </ul>
      </Section>

      <div className="mt-8 rounded-2xl border border-gray-200 bg-white p-5 text-xs text-gray-700">
        <div className="font-bold text-[#7A0C2E]">{te ? "సంప్రదింపు (రీఫండ్‌లు & చెల్లింపులు)" : "Contact (refunds & payments)"}</div>
        <div className="mt-2 space-y-1">
          {SITE_CONFIG.owner.contactNumber ? <div>WhatsApp / Phone: <LocaleAnchor href={`tel:${SITE_CONFIG.owner.contactNumber}`} className="font-bold text-emerald-700 hover:underline">{SITE_CONFIG.owner.contactNumber}</LocaleAnchor></div> : <div>{te ? "ఫోన్ వివరాలు అందుబాటులో లేవు" : "Phone contact is not configured"}</div>}
          <div>{te ? "సంప్రదింపు" : "Contact"}: <LocaleAnchor href={SUPPORT_ROUTE} className="font-bold text-emerald-700 hover:underline">{te ? "సహాయ కేంద్రం" : "Help centre"}</LocaleAnchor></div>
          <div>Website: <b>https://{SITE_CONFIG.domain}</b> • Telegram: {SITE_CONFIG.officialChannel}</div>
          {SITE_CONFIG.owner.location ? <div>Business: {SITE_CONFIG.legalName}, {SITE_CONFIG.owner.location}</div> : null}
          <div>{te ? "పని సమయాలు: సోమ–శని, ఉదయం 9 నుండి రాత్రి 8 వరకు (రీఫండ్ రిక్వెస్ట్‌లకు 24 గంటల్లో సమాధానం)" : "Working hours: Mon–Sat, 9 AM – 8 PM IST (we reply to refund requests within 24 hours)"}</div>
          <div role="status">{te ? "ఈ డిప్లాయ్‌మెంట్‌లో ఇమెయిల్ చిరునామా సెట్ కాలేదు; సున్నితమైన చెల్లింపు వివరాలను ఊహించిన చిరునామాకు పంపకండి. సహాయ కేంద్రంలో ticket పెట్టండి." : "No email address is configured for this deployment; do not send sensitive payment details to guessed addresses. Raise a ticket in the Help centre."}</div>
        </div>
      </div>

      <div className="mt-6 flex flex-wrap gap-3 text-xs">
        <Link href="/pricing" className="underline text-[#7A0C2E] font-bold">{te ? "ధరలు" : "Pricing"}</Link>
        <Link href="/terms" className="underline text-[#7A0C2E] font-bold">{te ? "నిబంధనలు" : "Terms"}</Link>
        <Link href="/privacy" className="underline text-[#7A0C2E] font-bold">{te ? "గోప్యత" : "Privacy"}</Link>
        <Link href="/safety" className="underline text-[#7A0C2E] font-bold">{te ? "భద్రత" : "Safety"}</Link>
      </div>
    </div>
  );
}


function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section id={legalSectionId(title)} data-legal-section className="mt-3 scroll-mt-24 sm:mt-6">
      <h2 className="font-bold text-[#7A0C2E] telugu">{title}</h2>
      <div className="mt-1.5 text-sm text-gray-700 telugu leading-relaxed [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:space-y-1.5 [&_ol]:list-decimal [&_ol]:pl-5 [&_ol]:space-y-1.5">
        {children}
      </div>
    </section>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
