"use client";

import { SITE_CONFIG } from "@/lib/site-config";
import { PendingValue } from "@/components/LegalIdentityBlock";

/**
 * National Consumer Helpline.
 *
 * Rule 4(7) of the Consumer Protection (E-Commerce) Rules, 2020, as substituted
 * by G.S.R. 789(E) (in force 1 January 2027): "Every e-commerce entity shall
 * become a partner in the convergence process of the National Consumer Helpline
 * of the Central Government."
 *
 * The escalation sentence is always true and always shown. The partner sentence
 * renders ONLY when NEXT_PUBLIC_NCH_PARTNER_SINCE is set, which must happen only
 * after the convergence registration is actually completed. Until then the page
 * must not read as if a registration exists.
 *
 * TELUGU: draft copy, needs Cherry's native check. Marked data-copy-review="te".
 */

export default function NchConvergenceNote({ te }: { te: boolean }) {
  const since = SITE_CONFIG.legal.nchPartnerSince;
  return (
    <section
      aria-labelledby="nch-heading"
      data-testid="nch-convergence-note"
      className="mt-6 rounded-2xl border border-gray-200 bg-white p-5 text-sm text-gray-700"
    >
      <h2 id="nch-heading" className="font-bold text-[#7A0C2E]">
        {te ? "జాతీయ వినియోగదారుల హెల్ప్‌లైన్" : "National Consumer Helpline"}
      </h2>
      {since ? (
        <p className="mt-3" data-copy-review={te ? "te" : undefined}>
          {te
            ? `మన వివాహ, భారత ప్రభుత్వ వినియోగదారుల వ్యవహారాల విభాగం నిర్వహించే జాతీయ వినియోగదారుల హెల్ప్‌లైన్ కన్వర్జెన్స్ ప్రక్రియలో భాగస్వామి (${since} నుంచి).`
            : `Mana Vivaha is a partner in the convergence process of the National Consumer Helpline of the Department of Consumer Affairs, Government of India, since ${since}.`}
        </p>
      ) : null}
      <p className="mt-3" data-copy-review={te ? "te" : undefined}>
        {te
          ? "మీ ఫిర్యాదు ఇక్కడ పరిష్కారం కాకపోతే, భారత ప్రభుత్వ వినియోగదారుల వ్యవహారాల విభాగం జాతీయ వినియోగదారుల హెల్ప్‌లైన్‌కు కూడా ఫిర్యాదు చేయవచ్చు — 1915 లేదా consumerhelpline.gov.in."
          : "If a complaint is not resolved here, you can also raise it with the National Consumer Helpline of the Department of Consumer Affairs, Government of India — 1915 or consumerhelpline.gov.in."}
      </p>
      {!since ? (
        <p className="mt-2 text-xs text-gray-500">
          <PendingValue te={te} label={te ? "కన్వర్జెన్స్ భాగస్వామ్యం" : "convergence partnership"} />
        </p>
      ) : null}
    </section>
  );
}
