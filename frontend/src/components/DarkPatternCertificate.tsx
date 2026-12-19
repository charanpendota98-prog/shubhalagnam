"use client";

import { SITE_CONFIG } from "@/lib/site-config";
import { PendingValue } from "@/components/LegalIdentityBlock";

/**
 * Dark-pattern self-audit certificate.
 *
 * Rule 4(15) of the Consumer Protection (E-Commerce) Rules, 2020, as substituted
 * by G.S.R. 789(E) (in force 1 January 2027): comply with the Guidelines for
 * Prevention and Regulation of Dark Patterns, 2023, conduct a yearly self-audit,
 * and display a certificate to that effect prominently.
 *
 * This section carries the scope and the re-audit triggers so the certificate
 * cannot be read as wider than the audit behind it, and it renders the signature
 * as pending until the owner supplies a name, designation and date. It must not
 * be presented as a signed certificate before then.
 *
 * TELUGU: draft copy, needs Cherry's native check. Marked data-copy-review="te".
 */

const AUDIT_INVALIDATED_BY_EN = [
  "Paid checkout opens. Sponsored placements, prior-price disclosure and invoice wording become live questions that day.",
  "The first sponsored or boosted placement renders.",
  "The first price-reduction announcement or offer campaign runs.",
  "Registration, pricing, or the interest and decline flow is redesigned.",
  "Twelve months pass, since the audit is yearly.",
];

const AUDIT_INVALIDATED_BY_TE = [
  "పెయిడ్ చెక్అవుట్ తెరిచిన రోజు. స్పాన్సర్డ్ ప్లేస్‌మెంట్లు, మునుపటి ధర ప్రకటన, ఇన్‌వాయిస్ పదాలు ఆ రోజే ప్రశ్నలు అవుతాయి.",
  "మొదటి స్పాన్సర్డ్ లేదా బూస్ట్ ప్లేస్‌మెంట్ కనిపించినప్పుడు.",
  "మొదటి ధర తగ్గింపు ప్రకటన లేదా ఆఫర్ ప్రచారం జరిగినప్పుడు.",
  "నమోదు, ధరలు, లేదా ఆసక్తి/తిరస్కరణ ప్రక్రియ రూపు మారినప్పుడు.",
  "పన్నెండు నెలలు గడిచినప్పుడు, ఎందుకంటే ఆడిట్ ఏటా చేయాలి.",
];

export default function DarkPatternCertificate({ te }: { te: boolean }) {
  const auditDate = SITE_CONFIG.legal.darkPatternAuditDate;
  const triggers = te ? AUDIT_INVALIDATED_BY_TE : AUDIT_INVALIDATED_BY_EN;

  return (
    <section
      aria-labelledby="dark-pattern-heading"
      data-testid="dark-pattern-certificate"
      data-copy-review={te ? "te" : undefined}
      className="mt-6 rounded-2xl border border-gray-200 bg-white p-5 text-sm text-gray-700"
    >
      <h2 id="dark-pattern-heading" className="font-bold text-[#7A0C2E]">
        {te ? "డార్క్ ప్యాటర్న్ స్వీయ-ఆడిట్ ధృవపత్రం" : "Dark-pattern self-audit certificate"}
      </h2>
      <p className="mt-3">
        {te
          ? "ఈ వేదికను కేంద్ర వినియోగదారుల రక్షణ ప్రాధికార సంస్థ 30 నవంబర్ 2023న జారీ చేసిన డార్క్ ప్యాటర్న్ల నివారణ మరియు నియంత్రణ మార్గదర్శకాలు, 2023 — అనుబంధం 1 లోని పదమూడు ప్యాటర్న్ల ఆధారంగా స్వయంగా ఆడిట్ చేశాం."
          : "We audited this platform ourselves against the thirteen dark patterns in Annexure 1 of the Guidelines for Prevention and Regulation of Dark Patterns, 2023, issued by the Central Consumer Protection Authority on 30 November 2023."}
      </p>
      <p className="mt-2">
        {te ? "ఆడిట్ తేదీ: " : "Audit date: "}
        {auditDate ? <b>{auditDate}</b> : <PendingValue te={te} label={te ? "ఆడిట్ తేదీ" : "audit date"} />}
      </p>
      <p className="mt-3">
        <b>{te ? "ఆడిట్ పరిధి: " : "Scope of the audit: "}</b>
        {te
          ? "తెలుగు మరియు ఇంగ్లీష్ రెండు భాషల్లోనూ బహిరంగంగా చూడగలిగే పేజీలు, మరియు వాటిపై బ్రౌజర్‌లో పనిచేసే నియంత్రణలు. పరిధి బయట: లాగిన్ అయిన సభ్యుడి ఖాతా అవసరమయ్యే ప్రక్రియలు (ఉదా. ఆసక్తి అభ్యర్థనను తిరస్కరించడం), మరియు చెల్లింపుపై ఆధారపడే ప్రతి ప్రక్రియ — పెయిడ్ చెక్అవుట్ మూసి ఉన్నంతవరకు అవి వర్తించవు."
          : "the publicly reachable pages in both the Telugu and English locales, and the interactive controls on those pages as rendered in a browser. Outside the scope: flows that require a signed-in member account (for example declining an interest request), and every payment-dependent flow, none of which applies while paid checkout is closed."}
      </p>
      <p className="mt-3">
        <b>{te ? "ఈ ఆడిట్ ఎప్పుడు చెల్లదు: " : "This audit stops being current when: "}</b>
      </p>
      <ul className="mt-1 list-disc pl-5">
        {triggers.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
      <div className="mt-4 rounded-xl border border-dashed border-amber-500 bg-amber-50 p-4">
        <p className="font-semibold text-amber-900">
          {te ? "సంతకం ఇంకా పెండింగ్‌లో ఉంది" : "Signature pending"}
        </p>
        <p className="mt-2 text-xs text-amber-900">
          {te
            ? "ఈ ధృవపత్రం సంతకం చేసి, తేదీ వేసే వరకు పూర్తయిన ధృవపత్రంగా చూపబడదు."
            : "This certificate is not presented as a completed certificate until it is signed and dated."}
        </p>
        <dl className="mt-3 grid gap-x-4 gap-y-2 sm:grid-cols-[minmax(0,12rem)_minmax(0,1fr)]">
          <dt className="font-semibold text-gray-600">{te ? "సంస్థ చట్టపరమైన పేరు" : "Entity legal name"}</dt>
          <dd><PendingValue te={te} label={te ? "సంస్థ పేరు" : "entity legal name"} /></dd>
          <dt className="font-semibold text-gray-600">{te ? "సంతకం చేసే వ్యక్తి" : "Signatory name"}</dt>
          <dd><PendingValue te={te} label={te ? "సంతకం చేసే వ్యక్తి" : "signatory name"} /></dd>
          <dt className="font-semibold text-gray-600">{te ? "హోదా" : "Designation"}</dt>
          <dd><PendingValue te={te} label={te ? "హోదా" : "designation"} /></dd>
          <dt className="font-semibold text-gray-600">{te ? "సంతకం తేదీ" : "Date signed"}</dt>
          <dd><PendingValue te={te} label={te ? "తేదీ" : "date signed"} /></dd>
        </dl>
      </div>
    </section>
  );
}
