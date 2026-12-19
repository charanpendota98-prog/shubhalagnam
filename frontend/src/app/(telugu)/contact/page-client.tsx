"use client";

import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { POLICY_SUPPORT_EMAIL } from "@/lib/policy-facts";
import { SITE_CONFIG } from "@/lib/site-config";
import LegalIdentityBlock from "@/components/LegalIdentityBlock";
import NchConvergenceNote from "@/components/NchConvergenceNote";

/**
 * /contact — how to reach a person.
 *
 * Only channels that actually exist are printed: the support email always, phone
 * and WhatsApp only when the deployment supplies them. Nothing here promises a
 * channel the site cannot answer on.
 */
export default function ContactPageClient() {
  const { lang } = useLang();
  const te = lang === "te";
  const email = SITE_CONFIG.supportEmail || POLICY_SUPPORT_EMAIL;
  const phone = SITE_CONFIG.supportPhoneDisplay;
  const whatsapp = SITE_CONFIG.supportLink;

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 space-y-6">
      <header className="rounded-3xl border border-[#7A0C2E]/20 bg-gradient-to-br from-[#5c1224] via-[#4a1020] to-[#2c0913] p-6 text-white shadow-lg md:p-8">
        <p className="text-xs font-semibold uppercase tracking-widest text-amber-200">
          {te ? "సంప్రదింపు" : "Contact"}
        </p>
        <h1 className="telugu mt-1 text-2xl font-bold md:text-3xl">
          {te ? "మమ్మల్ని సంప్రదించండి" : "Contact us"}
        </h1>
        <p className="telugu mt-2 max-w-2xl text-sm text-amber-100/90">
          {te
            ? "సహాయం, ఫిర్యాదు, రీఫండ్ లేదా ఖాతా విషయంలో ఇమెయిల్ ద్వారానే మమ్మల్ని చేరుకోవచ్చు."
            : "For help, a complaint, a refund or an account question, email is how you reach us."}
        </p>
      </header>

      <section aria-labelledby="contact-email-heading" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 id="contact-email-heading" className="text-lg font-bold text-[#7A0C2E]">
          {te ? "ఇమెయిల్" : "Email"}
        </h2>
        <p className="mt-3 text-sm text-stone-700">
          <Link href={`mailto:${email}`} className="break-all font-bold text-emerald-700 underline">
            {email}
          </Link>
        </p>
        <ul className="mt-3 space-y-1.5 text-sm text-stone-700">
          <li>
            {te
              ? "మీ ప్రొఫైల్ ID, ఏం జరిగింది, ఉంటే స్క్రీన్‌షాట్ పంపండి. ఇవి ఉంటే వేగంగా చూడగలం."
              : "Send your profile ID, what happened, and a screenshot if you have one. Those let us look faster."}
          </li>
          <li>
            {te
              ? "ఇమెయిల్ అందిన 24 గంటల్లో స్పందిస్తాం; ఫిర్యాదు అయితే ఆ స్పందనతోనే అందినట్టు తెలుస్తుంది. ఫిర్యాదును 7 రోజుల్లో పరిష్కరిస్తాం."
              : "We reply within 24 hours of your email, and that reply acknowledges a complaint. A complaint is resolved within 7 days."}
          </li>
        </ul>
      </section>

      {phone || whatsapp ? (
        <section aria-labelledby="contact-phone-heading" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
          <h2 id="contact-phone-heading" className="text-lg font-bold text-[#7A0C2E]">
            {te ? "ఫోన్ / WhatsApp" : "Phone / WhatsApp"}
          </h2>
          {phone ? (
            <p className="mt-3 text-sm text-stone-700">
              <Link href={`tel:${phone}`} className="font-bold text-emerald-700 underline">
                {phone}
              </Link>
            </p>
          ) : null}
          {whatsapp ? (
            <p className="mt-2 text-sm text-stone-700">
              <a href={whatsapp} className="font-bold text-emerald-700 underline" rel="noopener noreferrer" target="_blank">
                WhatsApp
              </a>
            </p>
          ) : null}
        </section>
      ) : null}

      <section aria-labelledby="contact-channel-heading" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 id="contact-channel-heading" className="text-lg font-bold text-[#7A0C2E]">
          {te ? "సమాజ ఛానల్" : "Community channel"}
        </h2>
        <p className="mt-3 text-sm text-stone-700">
          Telegram: <b>{SITE_CONFIG.officialChannel}</b>{" "}
          <span className="text-stone-500">
            {te ? "(సమాజ ఛానల్, సహాయం కోసం కాదు)" : "(community channel, not for support)"}
          </span>
        </p>
      </section>

      <section aria-labelledby="contact-grievance-heading" className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm text-stone-800">
        <h2 id="contact-grievance-heading" className="text-lg font-bold text-[#7A0C2E]">
          {te ? "ఫిర్యాదులు" : "Complaints"}
        </h2>
        <ul className="mt-3 space-y-1.5">
          <li>
            {SITE_CONFIG.legal.grievanceOfficer
              ? te
                ? `అన్ని ఫిర్యాదులు ఈ ఇమెయిల్ ద్వారానే వస్తాయి; ఫిర్యాదు అధికారి ${SITE_CONFIG.legal.grievanceOfficer}${SITE_CONFIG.legal.grievanceOfficerDesignation ? ` (${SITE_CONFIG.legal.grievanceOfficerDesignation})` : ""}.`
                : `All complaints come through this email; the grievance officer is ${SITE_CONFIG.legal.grievanceOfficer}${SITE_CONFIG.legal.grievanceOfficerDesignation ? ` (${SITE_CONFIG.legal.grievanceOfficerDesignation})` : ""}.`
              : te
                ? "అన్ని ఫిర్యాదులు ఈ ఇమెయిల్ ద్వారానే వస్తాయి; ప్రత్యేకంగా పేరు పెట్టిన అధికారి లేరు."
                : "All complaints come through this email; no individual officer is named."}
          </li>
          <li>
            {te
              ? "ముందుగా డబ్బు అడిగితే ఆపండి. ఎలా నివేదించాలో భద్రతా కేంద్రంలో ఉంది."
              : "If someone asks for money up front, stop. The safety centre explains how to report it."}{" "}
            <Link href="/safety" className="font-bold underline">
              {te ? "భద్రతా కేంద్రం" : "Safety centre"}
            </Link>
          </li>
        </ul>
      </section>

      <LegalIdentityBlock te={te} includeOfficer />
      <NchConvergenceNote te={te} />

      <nav aria-label={te ? "సంబంధిత పేజీలు" : "Related pages"} className="flex flex-wrap gap-3 text-xs">
        <Link href="/help" className="font-bold text-[#7A0C2E] underline">{te ? "సహాయం" : "Help"}</Link>
        <Link href="/safety" className="font-bold text-[#7A0C2E] underline">{te ? "భద్రత" : "Safety"}</Link>
        <Link href="/refund" className="font-bold text-[#7A0C2E] underline">{te ? "రీఫండ్ పాలసీ" : "Refund policy"}</Link>
        <Link href="/terms" className="font-bold text-[#7A0C2E] underline">{te ? "నిబంధనలు" : "Terms"}</Link>
        <Link href="/privacy" className="font-bold text-[#7A0C2E] underline">{te ? "గోప్యత" : "Privacy"}</Link>
        <Link href="/status" className="font-bold text-[#7A0C2E] underline">{te ? "సైట్ స్టేటస్" : "Site status"}</Link>
      </nav>
    </div>
  );
}
