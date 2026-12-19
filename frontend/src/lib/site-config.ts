/**
 * MANA VIVAHA — SITE CONFIG (single place to customize everything)
 * ================================================================
 * Brand name, taglines, bot link, support numbers, prices, toggles —
 * anni ikkade marchandi. Header/Footer/CTA/Home anni ikkada nunchi chaduvutayi.
 *
 * Colors marchali ante: tailwind.config.ts (brand tokens) + src/app/globals.css (gradients).
 */

// Public contact details are owner-supplied deployment configuration only.
// Empty defaults deliberately hide unverified or unavailable support channels.
function normalizePublicEmail(raw: string): string {
  const email = String(raw || "").trim();
  return /^[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+$/.test(email) ? email : "";
}
function normalizeContactPhone(raw: string): string {
  const phone = String(raw || "").trim();
  const digits = phone.replace(/\D/g, "");
  return /^[+]?[-().\s\d]+$/.test(phone) && digits.length >= 8 && digits.length <= 15 ? phone : "";
}

const SUPPORT_EMAIL = normalizePublicEmail(process.env.NEXT_PUBLIC_SUPPORT_EMAIL || "");
const BUSINESS_CONTACT_NAME = (process.env.NEXT_PUBLIC_BUSINESS_CONTACT_NAME || "").trim();
const BUSINESS_LOCATION = (process.env.NEXT_PUBLIC_BUSINESS_LOCATION || "").trim();
const GRIEVANCE_OFFICER = (process.env.NEXT_PUBLIC_GRIEVANCE_OFFICER || "").trim();
const LEGAL_NAME = (process.env.NEXT_PUBLIC_LEGAL_NAME || "").trim();
// Owner-supplied legal identity, required on the platform by rule 4(2) of the
// Consumer Protection (E-Commerce) Rules, 2020 as substituted by G.S.R. 789(E)
// (in force 1 January 2027). Blank by default: a page must never print a
// plausible-looking placeholder in place of a real registered detail.
const LEGAL_ADDRESS = (process.env.NEXT_PUBLIC_LEGAL_ADDRESS || "").trim();
const SUPPORT_LANDLINE = normalizeContactPhone(process.env.NEXT_PUBLIC_SUPPORT_LANDLINE || "");
const GRIEVANCE_OFFICER_DESIGNATION = (process.env.NEXT_PUBLIC_GRIEVANCE_OFFICER_DESIGNATION || "").trim();
const GRIEVANCE_OFFICER_CONTACT = (process.env.NEXT_PUBLIC_GRIEVANCE_OFFICER_CONTACT || "").trim();
// Set only after the National Consumer Helpline convergence registration is
// actually completed; the partner sentence renders only when this has a value.
const NCH_PARTNER_SINCE = (process.env.NEXT_PUBLIC_NCH_PARTNER_SINCE || "").trim();
const DARK_PATTERN_AUDIT_DATE = (process.env.NEXT_PUBLIC_DARK_PATTERN_AUDIT_DATE || "").trim();
function normalizeWhatsAppNumber(raw: string): string {
  let digits = String(raw || "").replace(/\D/g, "");
  if (digits.length === 10) digits = `91${digits}`;
  return /^[1-9]\d{7,14}$/.test(digits) ? digits : "";
}

const SUPPORT_WHATSAPP = normalizeWhatsAppNumber(process.env.NEXT_PUBLIC_SUPPORT_WHATSAPP || "");
const SUPPORT_PHONE = normalizeContactPhone(process.env.NEXT_PUBLIC_SUPPORT_PHONE || "");
// Owner-supplied support hours (for example "10:00-19:00 IST, Mon-Sat").
// Blank by default: the home trust band shows the row only when this is set.
const SUPPORT_HOURS = (process.env.NEXT_PUBLIC_SUPPORT_HOURS || "").trim();
const SUPPORT_CONTACT_NUMBER = SUPPORT_PHONE || (SUPPORT_WHATSAPP ? `+${SUPPORT_WHATSAPP}` : "");

export const SITE_CONFIG = {
  // ---------- Brand ----------
  brandName: "మన వివాహ",
  brandNameTe: "మన వివాహ",           // 💍 R13: brand peru neat ga Telugu lo
  legalName: LEGAL_NAME,
  logoText: "MV",
  logoImage: "/logo.png",             // 💍 R13: kotha marriage logo (rings + lotus) — MV text kaadu
  tagline: "Telugu Matrimony",
  taglineTelugu: "మొదటి 3 ఆసక్తి రిక్వెస్ట్లు ఉచితం",
  domain: "manavivaha.in",
  siteUrl: process.env.SITE_URL || "https://manavivaha.in",
  established: 2025,
  officialChannel: "@TSAP_MATRIMONY",

  // ---------- Contact / channels ----------
  supportWhatsapp: SUPPORT_WHATSAPP,
  supportPhone: SUPPORT_PHONE,
  supportHours: SUPPORT_HOURS,
  supportEmail: SUPPORT_EMAIL,
  supportConfigured: Boolean(SUPPORT_WHATSAPP || SUPPORT_PHONE || SUPPORT_EMAIL),
  get supportPhoneDisplay() { return this.supportPhone; },
  get supportLink() { return this.supportWhatsapp ? `https://wa.me/${this.supportWhatsapp}` : ""; },

  // ---------- Optional, owner-supplied public contact ----------
  owner: {
    name: BUSINESS_CONTACT_NAME,
    contactNumber: SUPPORT_CONTACT_NUMBER,
    email: SUPPORT_EMAIL,
    location: BUSINESS_LOCATION,
  },

  // ---------- Social (optional, empty = hide) ----------
  social: {
    youtube: "",
    instagram: "",
    facebook: "",
  },

  // ---------- Pricing (home page lo chupisthundi) ----------
  pricing: {                       // 1 credit = 1 interest request
    currency: "₹",
    trial: 99,                     // Sambandham plan, 5 interest requests
    family: 199,                   // Family plan, 12 interest requests
    premium: 299,                  // Premium plan, 25 interest requests
    vip: 499,                      // VIP plan, 50 interest requests
    bureauMonthly: 999,
    freeCredits: 3,                // modati 3 interest requests FREE
    referralPerPay: 50,            // referrer ki ₹50
    bundles: [
      { price: 99, profiles: 5, label: "Sambandham" },
      { price: 199, profiles: 12, label: "Family" },
      { price: 299, profiles: 25, label: "Premium" },
      { price: 499, profiles: 50, label: "VIP" },
    ],
    addons: [
      { price: 49, label: "Profile Boost (1 day)" },
      { price: 49, label: "Who viewed me (30 days)" },
      { price: 199, label: "Manual photo review request" },
    ],
    renewal: { price: 99, profiles: 8, label: "Renewal bonus" },
  },
  model: {
    chatting: false,               // 🚫 chatting ledu — consent-based requests
    interestCreditCost: 1,
    refundOnDecline: true,
  },

  // ---------- Feature toggles ----------
  features: {
    showTestimonials: false,    // show only after real, consented member testimonials are available
    showFaq: true,
    showPricing: true,
    showReferral: true,
    showBureau: true,
    showTicker: true,
    showStickyCta: true,        // mobile bottom bar
    showIdSearch: true,         // hero lo ID search box
    photoPrivateDefault: false,
    autoPostOnRegister: true,
  },

  // ---------- Trust points (home hero lo) ----------
  trustPoints: [
    "Phone OTP status shown; DOB is member-provided",
    "Photo privacy controls",
    "Contact details only after profile-owner acceptance",
    "Watermark + report tools",
  ],

  // ---------- Legal / compliance copy ----------
  legal: {
    refundPolicy: "Unused-plan cash refunds follow the Refund & Cancellation policy. Decline or seven-day no-response expiry returns one request credit once; credits are not cash refunds.",
    privacyNote: "Data location depends on the hosting deployment and configured service providers; see the Privacy Policy.",
    grievanceOfficer: GRIEVANCE_OFFICER,
    grievanceOfficerDesignation: GRIEVANCE_OFFICER_DESIGNATION,
    grievanceOfficerContact: GRIEVANCE_OFFICER_CONTACT,
    address: LEGAL_ADDRESS,
    landline: SUPPORT_LANDLINE,
    contactNumber: SUPPORT_CONTACT_NUMBER,
    email: SUPPORT_EMAIL,
    nchPartnerSince: NCH_PARTNER_SINCE,
    darkPatternAuditDate: DARK_PATTERN_AUDIT_DATE,
  },
} as const;

export type SiteConfig = typeof SITE_CONFIG;
