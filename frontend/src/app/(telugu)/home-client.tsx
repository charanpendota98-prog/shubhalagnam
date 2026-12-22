"use client";

import "./home-workspace.css";

import { useEffect, useMemo, useState } from "react";
import Link from "@/components/LocaleLink";
import Reveal from "@/components/Reveal";
import { Badge, Button, Card, CardBody } from "@/components/ui";
import ProfilesOfTheDay from "@/components/ProfilesOfTheDay";
import HomeStories from "@/components/HomeStories";
import HomeVendorsShowcase from "@/components/HomeVendorsShowcase";
import CinematicHero from "@/components/WeddingPhotoHero";
import WeddingEditorialNote from "@/components/WeddingEditorialNote";
import { SITE_CONFIG } from "@/lib/site-config";
import { serializeJsonLd } from "@/lib/safe-json-ld";
import { apiGet } from "@/lib/api";
import { useHomeStats } from "@/lib/live-stats";
import { useLang, type Lang } from "@/lib/lang";
import { ArrowRight, Clock, EyeOff, MapPin, MessageCircle, PenLine, Phone, Search, Send, ShieldCheck, UserRound } from "lucide-react";
import WeddingStorySection from "@/components/WeddingStorySection";
import ScrollReveal from "@/components/ScrollReveal";
import Tilt3D from "@/components/Tilt3D";
import DailyStrip from "@/components/DailyStrip";
import ShowcaseStrip from "@/components/ShowcaseStrip";
import AdSlot from "@/components/AdSlot";
import { TeaserStrip, ReligionsStrip } from "@/components/HomeGrowth";
import PublicProfilesWindow from "@/components/PublicProfilesWindow";

type PlanStat = { code: string; price: number; profiles: number };
type HomeStats = { free_first: number; plans: PlanStat[] };

const FALLBACK: HomeStats = {
  free_first: 3,
  plans: [
    { code: "S_99", price: 99, profiles: 5 },
    { code: "S_199", price: 199, profiles: 12 },
    { code: "S_299", price: 299, profiles: 25 },
    { code: "S_499", price: 499, profiles: 50 },
  ],
};

const PLAN_CODES = ["S_99", "S_199", "S_299", "S_499"] as const;

function planOf(stats: HomeStats, code: string): PlanStat {
  return stats.plans.find((plan) => plan.code === code) ?? FALLBACK.plans.find((plan) => plan.code === code)!;
}

const TEXT = {
  te: {
    howEyebrow: "ఎలా పనిచేస్తుంది",
    howTitle: "పరిచయం ప్రారంభించడానికి 3 దశలు",
    howSub: "సభ్యులు అందించిన వివరాలను పరిశీలించి ఆసక్తి రిక్వెస్ట్ పంపండి. ప్రొఫైల్ యజమాని అంగీకరించాక ఖాతా పేజీలో సంప్రదింపు వివరాలు కనిపిస్తాయి; WhatsApp సందేశం చేరిందని నిర్ధారణ కాదు.",
    howSteps: () => [
      { n: "01", t: "ప్రొఫైల్ నమోదు", d: "మీ ప్రాథమిక వివరాలు, ఫోటో గోప్యతా ఎంపికను నమోదు చేయండి.", icon: <PenLine size={18} aria-hidden="true" /> },
      { n: "02", t: "వివరాలు పరిశీలించండి", d: "సభ్యులు అందించిన ప్రొఫైల్ సమాచారం, చూపించిన రివ్యూ స్థితులను స్వతంత్రంగా పరిశీలించండి.", icon: <Search size={18} aria-hidden="true" /> },
      { n: "03", t: "ఆసక్తి తెలియజేయండి", d: "ప్రొఫైల్ యజమాని అంగీకరించాక అంగీకరించిన రిక్వెస్ట్‌ల పేజీలో సంప్రదింపు వివరాలు కనిపిస్తాయి; WhatsApp సందేశం చేరుతుందని హామీ లేదు.", icon: <Send size={18} aria-hidden="true" /> },
    ],
    pricingEyebrow: "ప్లాన్‌లు",
    pricingTitle: () => "పారదర్శక ధరలు",
    planNames: ["సంబంధం", "ఫ్యామిలీ", "ప్రీమియం", "విఐపి"],
    planCredits: (p99: PlanStat, p199: PlanStat, p299: PlanStat, p499: PlanStat) => [
      `${p99.profiles} ఆసక్తి రిక్వెస్ట్‌లు`,
      `${p199.profiles} ఆసక్తి రిక్వెస్ట్‌లు`,
      `${p299.profiles} ఆసక్తి రిక్వెస్ట్‌లు`,
      `${p499.profiles} ఆసక్తి రిక్వెస్ట్‌లు`,
    ],
    pricingFree: (free: number) => `నమోదు ఉచితం. మొదటి ${free} ఆసక్తి రిక్వెస్ట్‌లు కూడా ఉచితం.`,
    pricingLink: "పూర్తి ధరలు, add-ons మరియు నిబంధనలు చూడండి",
    pricingClosed: "ఇప్పుడు చెల్లింపు తెరవలేదు — ఈ ధరలు సమాచారం కోసం మాత్రమే.",
    faqEyebrow: "సహాయం",
    faqTitle: "తరచుగా అడిగే ప్రశ్నలు",
    faq: (free: number, p99: PlanStat, p199: PlanStat, p299: PlanStat, p499: PlanStat) => [
      { q: "నమోదుకు ఎంత ఖర్చు?", a: `నమోదు ఉచితం; మొదటి ${free} ఆసక్తి రిక్వెస్ట్‌లు కూడా ఉచితం. పెయిడ్ ప్లాన్లు, అవి ఇచ్చే ఆసక్తి రిక్వెస్ట్‌లు "ధరలు, ప్లాన్లు" పేజీలో ఉన్నాయి. ఇప్పుడు చెల్లింపు తెరవలేదు — ఏ ప్లాన్ కొనలేరు.` },
      { q: "సంప్రదింపు వివరాలు ఎప్పుడు లభిస్తాయి?", a: "ప్రొఫైల్ యజమాని అంగీకరించాక అంగీకరించిన రిక్వెస్ట్‌ల పేజీలో సంప్రదింపు వివరాలు కనిపిస్తాయి; సెట్ చేసిన WhatsApp సందేశం లో ఉండవచ్చు, కానీ సందేశం చేరిందా, చదివారా అనేది నిర్ధారణ కాదు." },
      { q: "Phone OTP లేదా రివ్యూ badge ఏమి నిర్ధారిస్తుంది?", a: "Phone OTP ఆ నంబర్‌కు accessను మాత్రమే సూచిస్తుంది. Photo రివ్యూ, ID రివ్యూ వేర్వేరు checks; ఏదీ వ్యక్తి గుర్తింపుకు హామీ కాదు. వివరాలను స్వతంత్రంగా నిర్ధారించండి." },
      { q: "నా ఫోటోను ఎవరు చూడగలరు?", a: "ఫోటో కనిపించడం మీ profile privacy settingపై ఆధారపడి ఉంటుంది. ఫోటోను జోడించే ముందు ఆ settingను పరిశీలించండి; onlineలో పంచిన చిత్రాల కాపీలను పూర్తిగా నియంత్రించడం సాధ్యం కాదు." },
    ],
    safety: "Phone OTP ఫోన్ నంబర్‌కు accessను మాత్రమే సూచిస్తుంది; వ్యక్తి గుర్తింపును కాదు. ప్రొఫైల్ యజమాని అంగీకరించాక ఖాతా పేజీలో సంప్రదింపు వివరాలు కనిపిస్తాయి; సందేశం చేరిందా, చదివారా అనేది నిర్ధారణ కాదు.",
    safetyLink: "భద్రతా మార్గదర్శిని",
    ctaTitle: "మీ వివాహ పరిచయం ఇక్కడ ప్రారంభించండి",
    ctaSub: "ఉచితంగా రిజిస్టర్ చేసి, సభ్యులు అందించిన ప్రొఫైల్ వివరాలను మీరే పరిశీలించండి.",
    register: "ఉచితంగా రిజిస్టర్",
    browse: "సంబంధాలు చూడండి",
    trustLead: "ఫోటో గోప్యత — మీ గోప్యతా సెట్టింగ్ ప్రకారం",
    trustRules: [
      "ప్రొఫైల్ యజమాని అంగీకరించిన తర్వాతే సంప్రదింపు వివరాలు",
      "ఫోన్ OTP అంటే ఆ నంబర్‌కు ప్రాప్యత మాత్రమే; గుర్తింపుకు హామీ కాదు",
    ],
    trustSteps: ["ప్రొఫైల్ నమోదు", "వివరాలు పరిశీలించండి", "ఆసక్తి తెలియజేయండి"],
    trustSample: "నమూనా ప్రొఫైల్",
    trustSampleNote: "ఇది ఉదాహరణ మాత్రమే — ఏ సభ్యుని వివరాలు కాదు.",
    trustOperator: "మన వివాహ — హైదరాబాద్ నుండి నిర్వహించబడుతోంది",
    trustCall: "కాల్ చేయండి",
    trustWhatsapp: "వాట్సప్",
    trustHours: "సమయం",
  },
  en: {
    howEyebrow: "How it works",
    howTitle: "Three steps to make an introduction",
    howSub: "Review member-submitted details and send an interest. After owner acceptance, account views show contact details; the WhatsApp message may not arrive.",
    howSteps: () => [
      { n: "01", t: "Create a profile", d: "Add your basic details and choose your photo-privacy setting.", icon: "📝" },
      { n: "02", t: "Review the details", d: "Review member-submitted profile information and any separately recorded checks.", icon: "🔎" },
      { n: "03", t: "Send an interest", d: "After owner acceptance, contact details appear in the request you sent; the WhatsApp message may not arrive.", icon: "💌" },
    ],
    pricingEyebrow: "Plans",
    pricingTitle: () => "Clear pricing",
    planNames: ["Sambandham", "Family", "Premium", "VIP"],
    planCredits: (p99: PlanStat, p199: PlanStat, p299: PlanStat, p499: PlanStat) => [
      `${p99.profiles} interest requests`,
      `${p199.profiles} interest requests`,
      `${p299.profiles} interest requests`,
      `${p499.profiles} interest requests`,
    ],
    pricingFree: (free: number) => `Registration is free and includes the first ${free} interest requests.`,
    pricingLink: "View full pricing, add-ons and terms",
    pricingClosed: "Payment is not open yet; these prices are shown for information only.",
    faqEyebrow: "Help",
    faqTitle: "Frequently asked questions",
    faq: (free: number, p99: PlanStat, p199: PlanStat, p299: PlanStat, p499: PlanStat) => [
      { q: "How much does registration cost?", a: `Registration is free and includes the first ${free} interest requests. The paid plans and how many interest requests each includes are on the pricing page. Payment is not open yet, so no plan can be bought today.` },
      { q: "When do I get contact access?", a: "After owner acceptance, contact details appear in the request you sent. A configured WhatsApp notification may include them; queue/send status does not confirm delivery or reading." },
      { q: "What does phone OTP or a review badge confirm?", a: "Phone OTP indicates access to that number only. Photo review and ID review are separate checks; none guarantees a person’s identity. Verify details independently." },
      { q: "Who can see my photo?", a: "Photo visibility depends on your profile privacy setting. Review that setting before adding a photo; copies shared online cannot be fully controlled." },
    ],
    safety: "Phone OTP indicates access to a phone number, not identity. Owner acceptance grants contact access in account views; notification delivery or reading is not confirmed.",
    safetyLink: "Safety guide",
    ctaTitle: "Start your matrimony introduction",
    ctaSub: "Register for free and review member-submitted profile details at your own pace.",
    register: "Register free",
    browse: "Browse profiles",
    trustLead: "Photo privacy — follows your privacy setting",
    trustRules: [
      "Contact details only after the profile owner accepts",
      "Phone OTP shows access to a number, not proof of identity",
    ],
    trustSteps: ["Create a profile", "Review the details", "Send an interest"],
    trustSample: "Sample profile",
    trustSampleNote: "Sample layout only — not any member's details.",
    trustOperator: "Mana Vivaha, run from Hyderabad",
    trustCall: "Call",
    trustWhatsapp: "WhatsApp",
    trustHours: "Hours",
  },
};

export default function Home({ initialVendorsEmpty = true }: { initialVendorsEmpty?: boolean | null } = {}) {
  const { lang } = useLang();
  const L = TEXT[lang as Lang];
  const te = lang === "te";
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  /* One fetch of /api/meta/home-stats for the whole page: useHomeStats owns it,
     and this component only validates what came back. A plan whose code, price
     or credit count is unusable falls back to the listed price rather than
     rendering a number the backend did not send. */
  const { freeFirst: freeFirstRaw, plans: plansRaw } = useHomeStats();
  const stats = useMemo<HomeStats>(() => {
    const incoming = new Map<string, PlanStat>();
    for (const raw of plansRaw) {
      if (!raw || typeof raw !== "object") continue;
      const candidate = raw as Record<string, unknown>;
      const code = String(candidate.code ?? "");
      const price = Number(candidate.price);
      const profiles = Number(candidate.profiles ?? candidate.credits);
      if (PLAN_CODES.includes(code as (typeof PLAN_CODES)[number])
        && Number.isFinite(price) && price >= 0
        && Number.isFinite(profiles) && profiles >= 0) {
        incoming.set(code, { code, price, profiles });
      }
    }
    const plans = FALLBACK.plans.map((fallback) => incoming.get(fallback.code) ?? fallback);
    const freeFirstNumber = Number(freeFirstRaw);
    const free_first = Number.isInteger(freeFirstNumber) && freeFirstNumber >= 0 && freeFirstNumber <= 50
      ? freeFirstNumber
      : FALLBACK.free_first;
    return { free_first, plans };
  }, [freeFirstRaw, plansRaw]);

  const p99 = planOf(stats, "S_99");
  const p199 = planOf(stats, "S_199");
  const p299 = planOf(stats, "S_299");
  const p499 = planOf(stats, "S_499");
  const planCredits = L.planCredits(p99, p199, p299, p499);
  const paidPlans = [p99, p199, p299, p499].map((plan, index) => ({
    ...plan,
    name: L.planNames[index],
    credits: planCredits[index],
  }));
  const FAQs = L.faq(stats.free_first, p99, p199, p299, p499);

  // Site-wide Organization + WebSite nodes live in the root layout so every
  // page carries them; the homepage adds only its own FAQ markup.
  const jsonLd = {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "FAQPage",
        mainEntity: FAQs.map((item) => ({
          "@type": "Question",
          name: item.q,
          acceptedAnswer: { "@type": "Answer", text: item.a },
        })),
      },
    ],
  };

  const tg = te ? "telugu" : "";

  return (
    <div className="home-page mv-home-workspace bg-cream">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: serializeJsonLd(jsonLd) }} />

      {/* 🎬 Search-first cinematic hero. The profile search card is the brightest
          element on the page; the staged artwork behind it is pure CSS/SVG. */}
      <CinematicHero />

      {/* Consent-gated window: renders nothing unless the server flag is on and at
          least one member has consented, so the live page is unchanged until then. */}
      <PublicProfilesWindow />

      {/* One compact trust band: photo privacy first, the three steps, the free
          allowance, a reachable human (rendered only when configured), a clearly
          labelled sample, and who runs the site. No new numbers, no new promises. */}
      <section className="hp-shell" aria-label={te ? "ముఖ్య నిబంధనలు" : "Key terms at a glance"}>
        <div className="hp-trust hp-trust-band">
          <div className="hp-trust-band__lead">
            <span className="hp-trust__icon" aria-hidden="true"><EyeOff strokeWidth={2} /></span>
            <div>
              <p className={`hp-trust-band__lead-text ${tg}`}>{L.trustLead}</p>
              <p className={`hp-trust-band__rules ${tg}`}>{L.trustRules.join(" · ")}</p>
            </div>
          </div>
          <ol className="hp-trust-band__steps">
            {L.trustSteps.map((step, index) => (
              <li key={step} className={tg}>
                <span aria-hidden="true">{index + 1}</span>
                {step}
              </li>
            ))}
          </ol>
          <p className={`hp-trust-band__free ${tg}`}>
            {L.pricingFree(stats.free_first)}
          </p>
          {(SITE_CONFIG.supportPhone || SITE_CONFIG.supportWhatsapp) && (
            <p className="hp-trust-band__contact">
              {SITE_CONFIG.supportPhone && (
                <a href={`tel:${SITE_CONFIG.supportPhone}`}>
                  <Phone size={15} aria-hidden="true" />
                  <span>{L.trustCall} {SITE_CONFIG.supportPhone}</span>
                </a>
              )}
              {SITE_CONFIG.supportWhatsapp && (
                <a href={`https://wa.me/${SITE_CONFIG.supportWhatsapp}`}>
                  <MessageCircle size={15} aria-hidden="true" />
                  <span>{L.trustWhatsapp}</span>
                </a>
              )}
              {SITE_CONFIG.supportHours && (
                <span className="hp-trust-band__hours">
                  <Clock size={15} aria-hidden="true" />
                  <span className={tg}>{L.trustHours}: {SITE_CONFIG.supportHours}</span>
                </span>
              )}
            </p>
          )}
          <figure className="hp-trust-band__sample">
            <div className="hp-trust-band__sample-card">
              <span className="hp-trust-band__sample-avatar" aria-hidden="true"><UserRound strokeWidth={1.6} /></span>
              <span className="hp-trust-band__sample-line" aria-hidden="true" />
              <span className="hp-trust-band__sample-line hp-trust-band__sample-line--short" aria-hidden="true" />
              <span className={`hp-trust-band__sample-field ${tg}`}>{te ? "కులం / సమాజం" : "Community"}</span>
            </div>
            <figcaption className={tg}>{L.trustSample}</figcaption>
            <p className={`hp-trust-band__sample-note ${tg}`}>{L.trustSampleNote}</p>
          </figure>
          <p className={`hp-trust-band__operator ${tg}`}>
            <MapPin size={14} aria-hidden="true" />
            {L.trustOperator}
          </p>
        </div>
      </section>

      <ProfilesOfTheDay />

      {/* Both strips render nothing when there is no approved data to show. */}
      <DailyStrip />
      <ShowcaseStrip />

      {/* 💍 A content-first wedding guide in place of the old promotional-photo film:
          hand-drawn SVG art, the real ritual sequence, and links into the
          pages that already cover each step. No video bytes, no stock photos. */}
      <WeddingEditorialNote />
      <WeddingStorySection />
      <ScrollReveal />
      <Tilt3D />

      {/* Approved member stories only — hides itself when there are none. */}
      <HomeStories />

      {/* 🔒 Blurred previews with a register CTA — a peek that keeps full details
          (and photos) behind the free-registration path. */}
      <TeaserStrip />

      <section className="hp-shell hp-section hp-dark" aria-label={L.howTitle}>
        <Reveal>
          <Badge>{L.howEyebrow}</Badge>
          <h2 className={`hp-title ${tg}`}>{L.howTitle}</h2>
          <p className={`hp-sub ${tg}`}>{L.howSub}</p>
        </Reveal>
        <div className="hp-steps">
          {L.howSteps().map((step, index) => (
            <Reveal key={step.n} index={index}>
              <Card as="article" tone="brand" interactive className="hp-stretch">
                <CardBody>
                  <div className="hp-step__top">
                    <span className="hp-step__icon" aria-hidden="true">{step.icon}</span>
                    <span className="hp-step__num">{te ? "దశ" : "STEP"} {step.n}</span>
                  </div>
                  <h3 className={`hp-step__title ${tg}`}>{step.t}</h3>
                  <p className={`hp-step__text ${tg}`}>{step.d}</p>
                </CardBody>
              </Card>
            </Reveal>
          ))}
        </div>
      </section>

      {SITE_CONFIG.features.showPricing && (
        <section className="hp-shell hp-section hp-dark" aria-label={te ? "ధరల సారాంశం" : "Pricing summary"}>
          <Reveal>
            <div className="hp-center">
              <Badge>{L.pricingEyebrow}</Badge>
              <h2 className={`hp-title ${tg}`}>{L.pricingTitle()}</h2>
              <p className={`hp-sub ${tg}`}>{L.pricingFree(stats.free_first)}</p>
              <p className={`hp-sub ${tg}`}>{L.pricingClosed}</p>
            </div>
          </Reveal>
          <div className="hp-price-grid">
            {paidPlans.map((plan, index) => {
              return (
                <Reveal key={plan.code} index={index}>
                  <Card as="article" tone="brand" interactive className="hp-stretch hp-price">
                    <CardBody>
                      <h3 className={`hp-price__name ${tg}`}>{plan.name}</h3>
                      <p className="hp-price__amount">₹{plan.price}</p>
                      <p className="hp-price__credits">{plan.credits}</p>
                    </CardBody>
                  </Card>
                </Reveal>
              );
            })}
          </div>
          <div className="mt-6 flex justify-center">
            <Button href="/pricing" variant="outline" iconRight={<ArrowRight size={15} aria-hidden="true" />}>
              {L.pricingLink}
            </Button>
          </div>
        </section>
      )}

      {SITE_CONFIG.features.showFaq && (
        <section className="hp-shell hp-section hp-dark" aria-label={L.faqTitle}>
          <Reveal>
            <div className="hp-center">
              <Badge>{L.faqEyebrow}</Badge>
              <h2 className={`hp-title ${tg}`}>{L.faqTitle}</h2>
            </div>
          </Reveal>
          <div className="hp-faq">
            {FAQs.map((item, index) => (
              <Reveal key={item.q} index={index}>
                <article className="hp-faq__item" data-open={openFaq === index}>
                  <h3>
                    <button
                      type="button"
                      onClick={() => setOpenFaq(openFaq === index ? null : index)}
                      aria-expanded={openFaq === index}
                      aria-controls={`home-faq-answer-${index}`}
                      className="hp-faq__q"
                    >
                      <span>{item.q}</span>
                      <span className="hp-faq__icon" aria-hidden="true">+</span>
                    </button>
                  </h3>
                  {openFaq === index && (
                    <p id={`home-faq-answer-${index}`} className="hp-faq__a">{item.a}</p>
                  )}
                </article>
              </Reveal>
            ))}
          </div>
        </section>
      )}

      <section className="hp-shell hp-section--tight" aria-label={te ? "భద్రత మరియు గోప్యత" : "Safety and privacy"}>
        <div className="hp-safety">
          <div className="hp-safety__lead">
            <span className="hp-safety__icon" aria-hidden="true">
              <ShieldCheck strokeWidth={2} />
            </span>
            <p className={`hp-safety__text ${tg}`}>{L.safety}</p>
          </div>
          <Button href="/safety" variant="outline" className="shrink-0" iconRight={<ArrowRight size={15} aria-hidden="true" />}>
            {L.safetyLink}
          </Button>
        </div>
      </section>

      {/* Community hubs for every faith — self-description stays available
          during registration for anything not listed. */}
      <ReligionsStrip />

      {/* The optional vendor marketplace follows the member trust/pricing journey rather than interrupting it. */}
      <HomeVendorsShowcase initialEmpty={initialVendorsEmpty} />

      {/* 📢 Paid placement slot — falls back to a compact house promo when no campaign
          is running. Paid promotions never appear inside matching or profile flows. */}
      <div className="hp-shell hp-section--tight">
        <AdSlot slot="home_hero" />
      </div>

      <section className="hp-shell hp-section--tight pb-4">
        <Reveal>
          <div className="hp-cta">
            <div className="hp-cta__dots" aria-hidden="true" />
            <div className="hp-cta__glow" aria-hidden="true" />
            <div className="hp-cta__inner">
              <div className="min-w-0">
                <h2 className={`hp-cta__title ${tg}`}>{L.ctaTitle}</h2>
                <p className={`hp-cta__sub ${tg}`}>{L.ctaSub}</p>
              </div>
              <div className="hp-cta__actions">
                <Button
                  href="/register"
                  variant="primary"
                  size="lg"
                  iconRight={<ArrowRight size={16} aria-hidden="true" />}
                >
                  {L.register}
                </Button>
                <Button href="/matches" variant="light" size="lg">
                  {L.browse}
                </Button>
              </div>
            </div>
          </div>
        </Reveal>
      </section>
    </div>
  );
}
