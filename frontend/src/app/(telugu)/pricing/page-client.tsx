"use client";
import "@/components/trust-workspace.css";

import { apiDisplayMessage } from "@/lib/api";
/**
 * 💰 PRICING — మన వివాహ (R13: BA-level minimal — sodi teesi, clean & premium)
 * ------------------------------------------------------------------
 * Plan cards + కొన్ని essentials matrame. Okka line lo clarity:
 *   FREE start → paid credits start at ₹99; contact sharing follows acceptance.
 * Data: GET /api/plans (backend interest.py PLANS — single source of truth)
 */
import Link from "@/components/LocaleLink";
import { AlertTriangle, BadgeHelp, Check, CreditCard, FileText, Gift, Handshake, LockKeyhole, RefreshCw, ScrollText, ShieldCheck, Sparkles, Undo2 } from "lucide-react";
import { SITE_CONFIG } from "@/lib/site-config";
import PayBox from "@/components/PayBox";
import OffersBanner from "@/components/OffersBanner";
import BannerSlot from "@/components/BannerSlot";
import { useLang } from "@/lib/lang";
import Tilt3D from "@/components/Tilt3D";
import SceneStage from "@/components/SceneStage";

const withoutLeadingEmoji = (text: string) => text.replace(/^[\p{Extended_Pictographic}\uFE0F\u200D\s]+/u, "").trim();

export type Plan = {
  code: string; price: number; profiles: number; label: string; telugu: string;
  badge?: string; per_profile?: number; perks?: string[]; perksTe?: string[]; validity_days?: number;
};
export type Addon = { code: string; price: number; label: string; telugu: string };

/** Every paid card carries the same plain link to the published Refund &
 *  Cancellation Policy. No summary: the policy's eligibility, 7-day request
 *  deadline and exclusions are not something one card line can state without
 *  changing what the policy says. */
const REFUND_POLICY_LINK = { te: "రీఫండ్ విధానం", en: "Refund policy" };
const REFUND_PERK_RE = /refund policy|వాపసు/i;
/** The free plan has the same contact rule as a paid one: a paid credit buys
 *  requests, not consent. The line belongs on the free card as well, or the
 *  page reads as if contact access is something only paying unlocks. */
const CONTACT_ON_ACCEPT = {
  te: "ఎదుటి వ్యక్తి అంగీకరించిన తర్వాతే, మీరు పంపిన ఆసక్తి రిక్వెస్ట్‌లో సంప్రదింపు వివరాలు మీ ఖాతాలో కనిపిస్తాయి.",
  en: "After the other person accepts, contact details appear in your account on the interest request you sent.",
};
const CONTACT_PERK_RE = /contact/i;

const PLAN_NAMES_TE: Record<string, string> = { FREE: "ఉచిత ప్రారంభం", S_99: "సంబంధం", S_199: "ఫ్యామిలీ", S_299: "ప్రీమియం", S_499: "వీఐపీ", BUREAU_999: "బ్యూరో స్టార్టర్", BUREAU_2999: "బ్యూరో ప్రో" };

const FAQ: { qTe: string; qEn: string; aTe: string; aEn: string }[] = [
  { qTe: "ఉచిత సభ్యత్వంలో ఏయే సేవలు అందుతాయి?", qEn: "What is included in the free plan?", aTe: "ఆసక్తి తెలిపేందుకు 3 ఉచిత రిక్వెస్ట్‌లు, ఒక ప్రొఫైల్ కార్డు లభిస్తాయి. సందేశాలు రావడం అందుబాటులో ఉన్న సేవలపై ఆధారపడుతుంది; అవి తప్పక చేరుతాయని హామీ లేదు. చెల్లింపు వివరాలు ఇవ్వాల్సిన అవసరం లేదు.", aEn: "The free plan includes 3 interest requests and a profile card. Notification availability depends on configured services; delivery is not guaranteed. No payment details are required." },
  { qTe: "సంప్రదింపు వివరాలు ఎప్పుడు లభిస్తాయి?", qEn: "When are contact details shared?", aTe: "ఎదుటి వ్యక్తి అంగీకరించిన తర్వాతే, మీరు పంపిన ఆసక్తి రిక్వెస్ట్‌లో సంప్రదింపు వివరాలు మీ ఖాతాలో కనిపిస్తాయి. WhatsApp సందేశం పంపే సేవ ఉంటే ఆ సందేశంలోనూ ఉండవచ్చు; సందేశం చేరిందని లేదా చదివారని నిర్ధారించలేం. క్రెడిట్లు ఉన్నా ఆ వ్యక్తి అంగీకారం తప్పనిసరి.", aEn: "After the other person accepts, contact details appear in your account on the interest request you sent, and may be included in a configured WhatsApp notification; delivery/read status is not confirmed. Credits do not bypass consent." },
  { qTe: "తిరస్కరిస్తే లేదా స్పందించకపోతే క్రెడిట్ ఏమవుతుంది?", qEn: "What happens to a credit after a decline or no response?", aTe: "రిక్వెస్ట్‌ను తిరస్కరిస్తే, దానికి ఖర్చయిన 1 క్రెడిట్ ఒక్కసారి తిరిగి వస్తుంది. 7 రోజుల్లో స్పందన రాక రిక్వెస్ట్ గడువు ముగిసినా, దానికి ఖర్చయిన 1 క్రెడిట్ ఒక్కసారి తిరిగి వస్తుంది. ఇది డబ్బు వాపసు కాదు.", aEn: "A declined request returns the spent request credit once. If a request expires after 7 days without a response, one request credit is returned once. Neither is a cash refund." },
  { qTe: "ప్లాన్ క్రెడిట్ల గడువు ఎంత?", qEn: "How long are plan credits valid?", aTe: "₹99 ప్లాన్ → 30 రోజులు · ₹199 → 45 రోజులు · ₹299 → 60 రోజులు · ₹499 వీఐపీ → 90 రోజులు.", aEn: "₹99 plan: 30 days · ₹199: 45 days · ₹299: 60 days · ₹499 VIP: 90 days." },
  { qTe: "ప్లాన్ ఆటో-రెన్యూ అవుతుందా?", qEn: "Does a plan auto-renew?", aTe: "లేదు. మేము ఎప్పుడూ ఆటోమేటిక్‌గా డబ్బు వసూలు చేయము. ప్లాన్ కొనాలా వద్దా అనేది మీ నిర్ణయం. అదనుపు సేవల ధరలను చెల్లింపుకు ముందు విడిగా చూపిస్తాం. పెయిడ్ చెల్లింపు ఇంకా తెరవలేదు; తెరిచాక ధరలు చెల్లింపుకు ముందే కనిపిస్తాయి.", aEn: "No. We never charge you automatically, and buying a plan is your own choice. Add-ons have separate prices, shown before any payment. Paid checkout has not opened yet; when it does, prices are shown before you pay." },
];

export type PricingSnapshot = {
  paymentMode?: "unconfigured" | "manual_upi" | "razorpay" | "unknown";
  /** Cheapest published spotlight tier, or null when the tiers could not be read. */
  spotlightFromPrice: number | null;
  plans: Plan[] | null;
  addons: Addon[];
  offers: import("@/components/OffersBanner").Offer[];
  banners: import("@/components/BannerSlot").Banner[];
  noticesUnavailable: boolean;
};

export default function PricingPage({ snapshot }: { snapshot: PricingSnapshot }) {
  const { lang } = useLang();
  const te = lang === "te";
  const plans = snapshot.plans || [];
  const addons = snapshot.addons;
  const paid = plans.filter((p) => p.price > 0);
  const free = plans.find((p) => p.price === 0);

  return (
    <div className="mv-trust-workspace max-w-6xl mx-auto px-4 py-8 pb-36">
      <Tilt3D />
      {/* HERO — okka line (R13 minimal) */}
      <SceneStage
        base="hindu-1"
        align="center"
        eyebrow={te ? "మన వివాహ · ప్రణాళికలు" : "MANA VIVAHA · PLANS"}
        title={te ? "ప్లాన్లు, ధరలు" : "Plans & Pricing"}
        lead={te ? <span className="telugu">ఈరోజే ఉచితంగా మొదలుపెట్టండి — <b>3 ఆసక్తి రిక్వెస్ట్‌లు</b>, ప్రొఫైల్ కార్డు. డబ్బు అవసరం లేదు.</span> : <>Start free today — <b>3 interest requests</b> and a profile card. No payment needed.</>}
      />

      <div className="mt-4"><OffersBanner initialOffers={snapshot.offers} /></div>
      <div className="mt-3"><BannerSlot page="pricing" initialBanners={snapshot.banners} /></div>

      {!snapshot.plans && <div role="alert" className="mt-8 rounded-xl border border-amber-200 bg-amber-50 p-4"><p>{te ? "ప్రస్తుత ప్లాన్ కార్డులు అందుబాటులో లేవు. మళ్లీ ప్రయత్నించండి." : "Current plan cards are unavailable. Please try again."}</p><button type="button" className="mt-3 rounded-xl border px-4 py-2" onClick={() => window.location.reload()}>{te ? "మళ్లీ ప్రయత్నించండి" : "Retry"}</button></div>}
      {/* PLAN CARDS — core */}
      <section className="mt-8">
        {/* Read before choosing: the checkout state first, then what a credit is, when
            contact appears and what a decline returns. Both sat far from the cards before. */}
        <p id="pricing-payment-notice" data-testid="pricing-payment-notice" role="status" className="rounded-2xl border border-gold/30 bg-[#FFF8E1] p-4 text-sm text-[#4A0518]">
          {te
            ? <>ప్లాన్లు క్రింద చూపించాం. చెల్లింపు ఇంకా తెరవలేదు — ఇప్పుడు ఏ ప్లాన్ కొనలేరు. ఇవి ఇప్పుడు వర్తించే ధరలు కావు; చెల్లింపు తెరిచాక ఇవి వర్తిస్తాయి. ఉచిత నమోదుతో మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు పంపవచ్చు.</>
            : <>Plans are listed below. Payment is not open yet, so no plan can be bought today; these prices do not apply yet and will apply once payment opens. Start with free registration and your 3 interest requests.</>}
        </p>
        <div className="mt-3 flex items-start justify-center gap-1.5 text-center text-xs text-gray-600 telugu">
          <LockKeyhole aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" /><span>
          {te ? "1 ఆసక్తి రిక్వెస్ట్ = 1 క్రెడిట్. అవతలి వ్యక్తి అక్సెప్ట్ చేసాకే మీ ఖాతా‌లో ఆ రిక్వెస్ట్ వద్ద సంప్రదింపు వివరాలు కనిపిస్తాయి. డిక్లైన్ చేస్తే ఖర్చు అయిన 1 క్రెడిట్ ఒక్కసారి తిరిగి వస్తుంది. మెసేజ్ ఖచ్చితంగా చేరుతుందని హామీ లేదు." : "One interest request = one credit. Owner acceptance grants contact access in accepted-request account views; notification delivery is not guaranteed; a decline returns one request credit once."}</span>
        </div>
        {/* data-testid is a rendering contract, not a styling hook: the browser
            harness waits on this and on each card's data-plan-code instead of on
            copy, so a copy edit cannot look like an infrastructure failure. */}
        <div data-testid="pricing-catalogue" className="mt-5 grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[...(free ? [free] : []), ...paid].map((p) => (
              <div key={p.code} data-plan-code={p.code} data-plan-price={p.price} className="rounded-2xl border border-gray-200 p-5 bg-white shadow-sm">
                <div className="flex items-baseline justify-between">
                  <div className="font-bold text-[#7A0C2E] text-lg">{te ? (PLAN_NAMES_TE[p.code] || p.label) : apiDisplayMessage({ message_en: p.label }, false, "Plan")}</div>
                  <div className="text-2xl font-extrabold text-[#7A0C2E]">{p.price === 0 ? (te ? "ఉచితం" : "FREE") : `₹${p.price}`}</div>
                </div>
                <div className={`mt-1 text-sm text-gray-700 ${te ? "telugu" : ""}`} lang={te ? "te-IN" : "en-IN"}>
                  {p.price === 0
                    ? te
                      ? p.telugu || `${p.profiles} రిక్వెస్ట్‌లు`
                      : `First ${p.profiles} interest requests are free`
                    : te
                      ? `${p.profiles} ఆసక్తి రిక్వెస్ట్‌లు`
                      : `${p.profiles} interest request${p.profiles === 1 ? "" : "s"}`}
                </div>
                {p.validity_days && p.price > 0 && (
                  <div className="mt-1 text-[11px] text-gray-600">{te ? `${p.validity_days} రోజులపాటు చెల్లుబాటు` : `${p.validity_days}-day validity`}</div>
                )}
                <ul className="mt-3 space-y-1.5 text-xs text-gray-700">
                  {(te ? p.perksTe || [] : (p.perks || []).map((perk) => apiDisplayMessage({ message_en: perk }, false, "")).filter(Boolean))
                    .map((perk) => withoutLeadingEmoji(perk)).filter(Boolean)
                    .filter((perk) => !REFUND_PERK_RE.test(perk))
                    .filter((perk) => !CONTACT_PERK_RE.test(perk))
                    .slice(0, 4).map((perk) => <li key={perk} className={`flex items-start gap-1.5 ${te ? "telugu" : ""}`}><Check aria-hidden="true" className="mt-0.5 h-3.5 w-3.5 shrink-0" /><span>{perk}</span></li>)}
                  {te && !p.perksTe?.length ? <li className="text-gray-500">ప్లాన్ వివరాలు అందుబాటులో లేవు</li> : null}
                </ul>
                <div className="mt-3 flex items-start gap-1.5 text-[11px] text-gray-700" data-testid="plan-contact-note">
                  <LockKeyhole aria-hidden="true" className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span className={te ? "telugu" : ""} lang={te ? "te-IN" : "en-IN"}>{te ? CONTACT_ON_ACCEPT.te : CONTACT_ON_ACCEPT.en}</span>
                </div>
                {p.price > 0 ? (
                  <div className="mt-3 text-[11px]" data-testid="plan-refund-link">
                    <Undo2 aria-hidden="true" className="mr-1 inline-block h-3.5 w-3.5 shrink-0 align-middle" />
                    <Link href="/refund" className={`font-semibold text-[#7A0C2E] underline ${te ? "telugu" : ""}`} lang={te ? "te-IN" : "en-IN"}>{te ? REFUND_POLICY_LINK.te : REFUND_POLICY_LINK.en}</Link>
                  </div>
                ) : null}
                {p.price === 0 ? (
                  <Link href="/register" className="mt-4 block text-center rounded-xl py-2.5 font-bold text-sm bg-[#7A0C2E] text-white hover:bg-[#5f0923]">
                    {te ? "ఉచితంగా మొదలుపెట్టండి" : "Start free"}
                  </Link>
                ) : (
                  <div className="mt-4"><PayBox planCode={p.code} price={p.price} label={te ? (PLAN_NAMES_TE[p.code] || p.label) : p.label} /></div>
                )}
              </div>
          ))}
        </div>
      </section>

      {/* ADD-ONS + RENEWAL + REFERRAL + SPOTLIGHT — compact row */}
      <section className="mt-10 grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-2xl border border-gray-200 bg-white p-5">
          <div className="font-bold text-[#7A0C2E] telugu"><Gift aria-hidden="true" className="inline-block h-4 w-4 shrink-0 align-middle" /> {te ? "ఎక్స్‌ట్రా సేవలు" : "Add-ons"}</div>
          <ul className="mt-3 space-y-2 text-xs">
            {addons.map((a) => (
              <li key={a.code} className="flex items-start justify-between gap-2">
                <span className={te ? "telugu" : ""} lang={te ? "te-IN" : "en-IN"}>{withoutLeadingEmoji(te ? a.telugu || a.label : apiDisplayMessage({ message_en: a.label }, false, "Add-on"))}</span>
                <span className="font-bold text-[#7A0C2E] whitespace-nowrap">₹{a.price}</span>
              </li>
            ))}
          </ul>
        </div>
        <div className="rounded-2xl border border-[#B8860B]/40 bg-[#FFF8E1] p-5">
          <div className="font-bold text-[#7A0C2E] telugu"><RefreshCw aria-hidden="true" className="inline-block h-4 w-4 shrink-0 align-middle" /> {te ? "పునరుద్ధరణ (పాత సభ్యులకు)" : "Renewal"}</div>
          <div className="mt-3 text-sm font-bold text-[#7A0C2E]">₹{SITE_CONFIG.pricing.renewal.price}</div>
          <div className={`mt-1 text-sm text-gray-700 ${te ? "telugu" : ""}`} lang={te ? "te-IN" : "en-IN"}>
            {te ? `${SITE_CONFIG.pricing.renewal.profiles} ఆసక్తి రిక్వెస్ట్‌లు` : `${SITE_CONFIG.pricing.renewal.profiles} interest requests`}
          </div>
          <Link href="/refund" className="mt-3 inline-block text-xs font-bold text-[#7A0C2E] underline">{te ? "పునరుద్ధరణ నిబంధనలు →" : "Renewal terms →"}</Link>
        </div>
        <div className="rounded-2xl border border-gold/40 bg-white p-5">
          <div className="font-bold text-[#7A0C2E] telugu"><Sparkles aria-hidden="true" className="inline-block h-4 w-4 shrink-0 align-middle" /> {te ? "స్పాన్సర్డ్ స్పాట్‌లైట్" : "Sponsored Spotlight"}</div>
          <div className="mt-3 text-xs telugu text-gray-700">
            {te
              ? <>హోమ్ పేజీలో ఫోటో, వీడియోతో స్పాన్సర్డ్ కార్డ్‌గా కనిపిస్తుంది.{snapshot.spotlightFromPrice ? <> <b>₹{snapshot.spotlightFromPrice} నుంచి</b>.</> : null} ఎక్స్‌ట్రా సేవల్లో ఉన్న ఒకరోజు ప్రొఫైల్ Boost వేరు — అది మ్యాచ్ లిస్ట్‌లలో మీ ప్రొఫైల్‌ను ముందు చూపిస్తుంది.</>
              : <>A sponsored card on the home page with your photo and video.{snapshot.spotlightFromPrice ? <> <b>From ₹{snapshot.spotlightFromPrice}</b>.</> : null} The one-day profile Boost in Add-ons is a different thing: it moves your profile up the match lists.</>}
          </div>
          <Link href="/spotlight" className="mt-3 inline-block text-xs font-bold text-[#7A0C2E] underline">{te ? "స్పాట్‌లైట్ వివరాలు →" : "Spotlight details →"}</Link>
        </div>
        <div className="rounded-2xl border border-gray-200 bg-white p-5">
          <div className="font-bold text-[#7A0C2E] telugu"><Handshake aria-hidden="true" className="inline-block h-4 w-4 shrink-0 align-middle" /> {te ? "స్నేహితులను పరిచయం చేయండి" : "Referral"} · ₹{SITE_CONFIG.pricing.referralPerPay}</div>
          <div className="mt-3 text-xs telugu leading-relaxed text-gray-700">
            {te
              ? <>మీరు పరిచయం చేసిన వ్యక్తి మొదటిసారి అర్హత ఉన్న వ్యక్తిగత ప్లాన్ కోసం కనీసం ₹99 చెల్లించినప్పుడే, మీకు ఒక్కసారి ₹{SITE_CONFIG.pricing.referralPerPay} బహుమతికి అర్హత ఉండవచ్చు. అదనపు సేవలు, మళ్లీ కొనుగోళ్లు, వ్యాపార ప్లాన్లు, ఇతర మినహాయింపులు వర్తిస్తాయి. రివ్యూ తర్వాతే బహుమతి చెల్లింపును నిర్ణయిస్తారు.</>
              : <>A referrer may qualify once for ₹{SITE_CONFIG.pricing.referralPerPay} only after the referred user&apos;s first qualifying paid consumer-plan payment of at least ₹99. Add-ons, renewals, B2B plans and other exclusions apply; payout is manually reviewed.</>}
          </div>
          <Link href="/referral" className="mt-3 inline-block text-xs font-bold text-[#7A0C2E] underline">{te ? "అర్హత రూల్స్ చూడండి →" : "See eligibility rules →"}</Link>
        </div>
      </section>

      {/* PAYMENT + POLICIES — compact */}
      <section className="mt-10 grid md:grid-cols-2 gap-4">
        <div className="rounded-2xl bg-[#7A0C2E] text-white p-5">
          <div className="font-bold text-sm"><CreditCard aria-hidden="true" className="inline-block h-4 w-4 shrink-0 align-middle" /> {te ? "చెల్లింపు" : "Payments"}</div>
          <div className="mt-2 text-xs opacity-90">{te ? "చెల్లింపు సమయంలో అందుబాటులో ఉన్న మార్గాలను చూపిస్తాం. ఏ మార్గాలు పనిచేస్తాయనేది అప్పటి చెల్లింపు సదుపాయంపై ఆధారపడుతుంది." : "Available payment methods are shown at checkout; options depend on current payment configuration."}</div>
          <div className="mt-2 text-[11px] opacity-75">{te ? "మేము ఎప్పుడూ ఆటోమేటిక్‌గా డబ్బు వసూలు చేయము." : "We never charge you automatically."}</div>
          {SITE_CONFIG.supportConfigured ? (
            <div className="mt-3 flex flex-wrap gap-x-2 text-[11px] opacity-75">
              <span>{te ? "హెల్ప్:" : "Support:"}</span>
              {SITE_CONFIG.supportLink ? <LocaleAnchor href={SITE_CONFIG.supportLink} target="_blank" rel="noopener noreferrer" className="underline">{te ? "హెల్ప్ కోసం WhatsApp" : "Configured WhatsApp"}</LocaleAnchor> : null}
              {SITE_CONFIG.supportPhoneDisplay ? <LocaleAnchor href={`tel:${SITE_CONFIG.supportPhoneDisplay.replace(/[^\d+]/g, "")}`} className="underline">{SITE_CONFIG.supportPhoneDisplay}</LocaleAnchor> : null}
              {SITE_CONFIG.supportEmail ? <LocaleAnchor href={`mailto:${SITE_CONFIG.supportEmail}`} className="underline">{SITE_CONFIG.supportEmail}</LocaleAnchor> : null}
            </div>
          ) : null}
        </div>
        <div className="rounded-2xl border border-gray-200 bg-white p-5">
          <div className="font-bold text-[#7A0C2E] text-sm"><ScrollText aria-hidden="true" className="inline-block h-4 w-4 shrink-0 align-middle" /> {te ? "పాలసీలు" : "Policies"}</div>
          <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
            <Link href="/refund" className="rounded-xl border border-gray-200 p-2.5 hover:border-[#7A0C2E]"><Undo2 aria-hidden="true" className="inline-block h-4 w-4 shrink-0 align-middle" /> {te ? "రీఫండ్" : "Refund"}</Link>
            <Link href="/terms" className="rounded-xl border border-gray-200 p-2.5 hover:border-[#7A0C2E]"><FileText aria-hidden="true" className="inline-block h-4 w-4 shrink-0 align-middle" /> {te ? "నిబంధనలు" : "Terms"}</Link>
            <Link href="/privacy" className="rounded-xl border border-gray-200 p-2.5 hover:border-[#7A0C2E]"><LockKeyhole aria-hidden="true" className="inline-block h-4 w-4 shrink-0 align-middle" /> {te ? "గోప్యత" : "Privacy"}</Link>
            <Link href="/safety" className="rounded-xl border border-gray-200 p-2.5 hover:border-[#7A0C2E]"><ShieldCheck aria-hidden="true" className="inline-block h-4 w-4 shrink-0 align-middle" /> {te ? "సెక్యూరిటీ" : "Safety"}</Link>
          </div>
          <div className="mt-3 text-[11px] text-gray-500 telugu">
            <AlertTriangle aria-hidden="true" className="inline-block h-4 w-4 shrink-0 align-middle" /> {te ? <>ముందుగా డబ్బు అడిగితే జాగ్రత్త. వివరాలను స్వతంత్రంగా కన్ఫర్మ్ చేయండి. అనుమానంగా ఉంటే <Link href="/safety" className="font-semibold text-[#7A0C2E] underline">ఫిర్యాదు చేయండి</Link>.</> : <>Be cautious about requests for advance money. Verify details independently and <Link href="/safety" className="font-semibold text-[#7A0C2E] underline">report anything suspicious</Link>.</>}
          </div>
        </div>
      </section>

      {/* FAQ — 5 short */}
      <section className="mt-10">
        <h2 className="text-xl font-bold text-[#7A0C2E] telugu"><BadgeHelp aria-hidden="true" className="inline-block h-5 w-5 shrink-0 align-middle" /> {te ? "ప్రశ్నలు" : "FAQ"}</h2>
        <div className="mt-3 space-y-2">
          {FAQ.map((f) => (
            <details key={f.qEn} className="rounded-xl border border-gray-200 bg-white p-4 open:shadow-sm">
              <summary className="cursor-pointer font-semibold text-sm text-[#7A0C2E] telugu">{te ? f.qTe : f.qEn}</summary>
              <p className="mt-2 text-xs text-gray-700 telugu leading-relaxed">{te ? f.aTe : f.aEn}</p>
            </details>
          ))}
        </div>
      </section>

      {/* CTA — clean */}
      <section className="mt-10 rounded-3xl gold-gradient p-6 text-center">
        <div className="text-lg font-extrabold text-[#7A0C2E] telugu">
          {te ? "మొదటి 3 రిక్వెస్ట్‌లు ఉచితం. ఇప్పుడే మొదలుపెట్టండి" : "First 3 requests FREE — start now"}
        </div>
        <div className="mt-4 flex flex-wrap gap-3 justify-center">
          <Link href="/register" className="rounded-xl bg-[#7A0C2E] text-white px-5 py-2.5 font-bold text-sm">{te ? "ఉచితంగా రిజిస్టర్ చేసుకోండి →" : "Register FREE →"}</Link>
          {SITE_CONFIG.supportLink ? (
            <LocaleAnchor href={SITE_CONFIG.supportLink} target="_blank" rel="noopener noreferrer" className="rounded-xl bg-white/70 text-[#7A0C2E] px-5 py-2.5 font-bold text-sm border border-[#7A0C2E]/20">{te ? "WhatsApp లో అడగండి" : "Ask on WhatsApp"}</LocaleAnchor>
          ) : null}
        </div>
      </section>
    </div>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
