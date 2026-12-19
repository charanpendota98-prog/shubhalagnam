"use client";

import type { ReactNode } from "react";
import { SITE_CONFIG } from "@/lib/site-config";
import { POLICY_SUPPORT_EMAIL } from "@/lib/policy-facts";

/**
 * Legal identity and grievance block.
 *
 * Rule 4(2) and rule 4(4) of the Consumer Protection (E-Commerce) Rules, 2020,
 * as substituted by G.S.R. 789(E) (in force 1 January 2027): the legal name,
 * the principal geographic address of the headquarters and all branches, the
 * name and details of the website, and the e-mail, landline and mobile numbers
 * of customer care as well as of the grievance officer, all displayed
 * prominently; and the grievance officer's name, contact details and
 * designation.
 *
 * Every value is deployment configuration. When a value is missing the block
 * prints a visibly incomplete marker rather than hiding the row or inventing a
 * value: a blank that reads as a real address or a real number is worse than a
 * blank that reads as a blank.
 *
 * The grievance-officer rows render only when the caller asks for them
 * (includeOfficer). The Terms page deliberately does not: Cherry's decision of
 * 3 December 2026 that no officer is named on the legal pages is still the
 * recorded position, and frontend/scripts/terms-referral.test.mjs encodes it.
 * /contact carries the officer rows, because that is the complaint route and
 * rule 4(4) requires the name, contact and designation to be displayed.
 *
 * TELUGU: the labels and the pending marker are drafts and need Cherry's native
 * check before this branch is merged. They carry data-copy-review="te".
 */

export function PendingValue({ te, label }: { te: boolean; label: string }) {
  return (
    <span
      data-legal-pending="1"
      data-copy-review={te ? "te" : undefined}
      className="inline-block rounded border border-dashed border-amber-500 bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold text-amber-800"
    >
      {/* TELUGU (needs native check): "ఇంకా ఇవ్వలేదు" = "not yet supplied" */}
      {te ? `[ ${label} — ఇంకా ఇవ్వలేదు ]` : `[ ${label} — not yet supplied ]`}
    </span>
  );
}

export default function LegalIdentityBlock({
  te,
  includeOfficer = false,
}: {
  te: boolean;
  includeOfficer?: boolean;
}) {
  const careEmail = SITE_CONFIG.legal.email || POLICY_SUPPORT_EMAIL;
  const careMobile = SITE_CONFIG.legal.contactNumber || SITE_CONFIG.supportPhone;

  const allRows: { key: string; label: string; value: ReactNode }[] = [
    {
      key: "legal-name",
      label: te ? "చట్టపరమైన పేరు" : "Legal name",
      value: SITE_CONFIG.legalName ? (
        <b>{SITE_CONFIG.legalName}</b>
      ) : (
        <PendingValue te={te} label={te ? "చట్టపరమైన పేరు" : "legal name"} />
      ),
    },
    {
      key: "address",
      label: te ? "నమోదైన చిరునామా (ప్రధాన కార్యాలయం మరియు శాఖలు)" : "Registered address (head office and branches)",
      value: SITE_CONFIG.legal.address ? (
        <span className="whitespace-pre-line">{SITE_CONFIG.legal.address}</span>
      ) : (
        <PendingValue te={te} label={te ? "చిరునామా" : "registered address"} />
      ),
    },
    {
      key: "website",
      label: te ? "సైట్" : "Website",
      value: <a className="underline" href={SITE_CONFIG.siteUrl}>{SITE_CONFIG.domain}</a>,
    },
    {
      key: "care-email",
      label: te ? "కస్టమర్ కేర్ ఇమెయిల్" : "Customer care e-mail",
      value: <a className="underline break-all" href={`mailto:${careEmail}`}>{careEmail}</a>,
    },
    {
      key: "care-landline",
      label: te ? "కస్టమర్ కేర్ ల్యాండ్‌లైన్" : "Customer care landline",
      value: SITE_CONFIG.legal.landline ? (
        <a className="underline" href={`tel:${SITE_CONFIG.legal.landline}`}>{SITE_CONFIG.legal.landline}</a>
      ) : (
        <PendingValue te={te} label={te ? "ల్యాండ్‌లైన్" : "landline"} />
      ),
    },
    {
      key: "care-mobile",
      label: te ? "కస్టమర్ కేర్ మొబైల్" : "Customer care mobile",
      value: careMobile ? (
        <a className="underline" href={`tel:${careMobile}`}>{careMobile}</a>
      ) : (
        <PendingValue te={te} label={te ? "మొబైల్ నంబర్" : "mobile number"} />
      ),
    },
    {
      key: "officer-name",
      label: te ? "ఫిర్యాదు అధికారి పేరు" : "Grievance officer name",
      value: SITE_CONFIG.legal.grievanceOfficer ? (
        <b>{SITE_CONFIG.legal.grievanceOfficer}</b>
      ) : (
        <PendingValue te={te} label={te ? "అధికారి పేరు" : "officer name"} />
      ),
    },
    {
      key: "officer-designation",
      label: te ? "అధికారి హోదా" : "Grievance officer designation",
      value: SITE_CONFIG.legal.grievanceOfficerDesignation ? (
        <span>{SITE_CONFIG.legal.grievanceOfficerDesignation}</span>
      ) : (
        <PendingValue te={te} label={te ? "హోదా" : "designation"} />
      ),
    },
    {
      key: "officer-contact",
      label: te ? "అధికారి సంప్రదింపు" : "Grievance officer contact",
      value: SITE_CONFIG.legal.grievanceOfficerContact ? (
        <span>{SITE_CONFIG.legal.grievanceOfficerContact}</span>
      ) : (
        <PendingValue te={te} label={te ? "అధికారి సంప్రదింపు వివరాలు" : "officer contact details"} />
      ),
    },
  ];

  const rows = includeOfficer ? allRows : allRows.filter((row) => !row.key.startsWith("officer-"));

  return (
    <section
      aria-labelledby="legal-identity-heading"
      data-testid="legal-identity-block"
      className="mt-6 rounded-2xl border border-gray-200 bg-white p-5 text-sm text-gray-700"
    >
      <h2 id="legal-identity-heading" className="font-bold text-[#7A0C2E]">
        {te ? "వ్యాపార మరియు ఫిర్యాదు వివరాలు" : "Business and grievance details"}
      </h2>
      <dl className="mt-3 grid gap-x-4 gap-y-2 sm:grid-cols-[minmax(0,14rem)_minmax(0,1fr)]">
        {rows.map((row) => (
          <div key={row.key} className="contents">
            <dt className="font-semibold text-gray-600">{row.label}</dt>
            <dd>{row.value}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 text-xs text-gray-500">
        {te
          ? "ఏదైనా వివరం ఇంకా ఇవ్వలేదు అని చూపితే, అది ఉద్దేశపూర్వకంగా ఖాళీగా ఉంచినది — ఊహించిన విలువ కాదు."
          : "Where a detail is shown as not yet supplied, it is deliberately left blank rather than guessed."}
      </p>
    </section>
  );
}
