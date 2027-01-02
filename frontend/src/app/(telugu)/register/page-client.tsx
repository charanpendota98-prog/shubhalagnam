"use client";
import { registrationNameError, registrationFailureMessage } from "@/lib/registration-validation";
import { MOTHER_TONGUE_OPTIONS } from "@/lib/mother-tongue";

/**
 * MANA VIVAHA — MATRIMONY REGISTRATION & PROFILE ONBOARDING
 * =========================================================================
 * • Quick Registration Mode and Detailed Registration Mode
 * • Auto-Locked Referral Links + Explicit Interest-Request Credits
 * • 100% Progressive Profile Completion Loop with Seamless Handoff to /me
 * • Responsive Dual-Column Desktop Layout + Live Matrimony Card Preview
 * • Strict Photo Validation: Client-side HD compression, clarity check, privacy toggle
 * • No prefilled profile data; users enter and select their own details
 * • Real-time Draft Auto-Save & server-confirmed registration status
 */
import "./workspace.css";
import { Suspense, useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import Link from "@/components/LocaleLink";
import { Zap, Sparkles, Save, TriangleAlert, Camera, UserRound, Heart, BriefcaseBusiness, MapPin, GraduationCap, Wallet, Lightbulb, Rocket, Check, CircleCheck, KeyRound, Mail, Gift, Target, Users, Radio, ChartNoAxesCombined, Image as ImageIcon, Pencil, Search, Store, IdCard } from "lucide-react";
import Image from "next/image";
import { useSearchParams } from "next/navigation";
import Reveal from "@/components/Reveal";
import { CASTES as SEO_COMMUNITY_HUBS } from "@/lib/seo-pages";
import { communityHubPath } from "@/lib/community-hub.mjs";
import { useLang } from "@/lib/lang";
import SceneStage from "@/components/SceneStage";
import CompletionStep from "./CompletionStep";
import PrefsAgeCard from "@/components/PrefsAgeCard";
import HeroBackdrop from "@/components/HeroBackdrop";
import { REGISTER_STEP_SCENES } from "@/lib/wedding-scenes";
import { apiDisplayMessage, getCsrfToken, readApiJson } from "@/lib/api";
import { registerPasskey } from "@/lib/webauthn-client";
import { fetchAuthCapabilities } from "@/lib/auth";
import { registrationReferralCheck, type RegistrationReferral } from "@/lib/registration-referral-confirmation";
import { registrationReligionPayload } from "@/lib/registration-religion";
import { registrationConfirmation } from "@/lib/registration-response";
import { confirmedEmailResend, confirmedEmailVerification } from "@/lib/email-verification-confirmation";

import { ProfilePhotoError, prepareProfilePhoto, profilePhotoErrorMessage } from "@/lib/photo-upload";
import { stateFullName, isGroomGender, isHomemakerOccupation, workTypesForGender } from "@/lib/telugu-data";
import PhotoFlow from "@/components/PhotoFlow";
import ProtectedImage from "@/components/ProtectedImage";
import { TelegramIcon, WhatsAppIcon } from "@/components/BrandIcons";
import { focusFieldFromSummary as focusSummaryLine } from "@/lib/summary-focus.mjs";
import { SUMMARY_FIELD_IDS } from "@/lib/summary-field-ids.mjs";

/* Typed view of the shared map, so a lookup by field key stays a string. */
const FIELD_ID: Record<string, string> = SUMMARY_FIELD_IDS;
import {
  BLOOD_GROUPS,
  BODY_TYPES,
  CASTE_SUBCASTES,
  DENOMINATION_TELUGU,
  CASTE_TELUGU,
  CHILDREN_OPTIONS,
  COMMUNITIES_BY_RELIGION,
  COMPLEXIONS,
  DISTRICTS_BY_STATE,
  DISTRICT_TELUGU,
  EDUCATIONS,
  EDUCATION_CATEGORIES,
  EDUCATION_TELUGU,
  FAMILY_STATUSES,
  FAMILY_TYPES,
  FAMILY_VALUES,
  HEIGHTS,
  JOBS,
  MARITAL_STATUS_FILTER_OPTIONS,
  MOTHER_TONGUES,
  NAKSHATRAS,
  NAK_TO_RASI,
  NRI_COUNTRIES,
  OCCUPATIONS,
  OTHER_COMMUNITY_OPTION,
  OTHER_INDIAN_STATES,
  OTHER_LOCATIONS,
  PHYSICAL_STATUS,
  RASIS,
  SALARIES,
  SALARIES_DETAILED,
  SALARY_TELUGU,
  TS_DISTRICTS_DETAILED,
  AP_DISTRICTS_DETAILED,
  WORK_TYPES,
  WORK_TYPES_DETAILED,
  WORK_TYPE_TELUGU,
  ageFromDob,
  heightLabel,
  isNeverMarriedStatus,
  maxDobForAge,
  RELIGIONS,
  sortUniqueOptions,
} from "@/lib/telugu-data";

const DRAFT_KEY = "shubhalagnam_reg_draft_v6";

// Remove decorations only from bundled option labels, never stored form values.
function registrationOptionLabel(value: string) {
  return value.replace(/[\p{Extended_Pictographic}\uFE0F\u200D\u{1F1E6}-\u{1F1FF}]/gu, "").trim();
}

const REGISTRATION_ENGLISH_COPY: Record<string, string> = {
  "(ఐచ్ఛికం)": "(Optional)",
  "టైప్ చేసి వెతకండి / Type to search…": "Type to search…",
  "వెతకండి / Type to filter…": "Type to filter…",
  "ఎలాంటి ఫలితాలు లేవు": "No options found",
  "ఎంచుకోండి (Select)…": "Select…",
  "మీ పూర్తి పేరు నమోదు చేయండి": "Enter your full name",
  "వయసు పుట్టిన తేదీ నుంచి ఆటోమేటిక్‌గా లెక్కిస్తాం": "Age is calculated from the date of birth.",
  "పుట్టిన తేదీ ఎంచుకున్న తర్వాత లెక్కిస్తాం": "Calculated after you enter your date of birth",
  "మతం ఎంచుకోండి (Select religion)": "Select a religion",
  "కులం / సమాజం ఎంచుకోండి…": "Select a community…",
  "సమాజాల జాబితా లోడ్ అవుతోంది…": "Loading communities…",
  "ఆఫ్‌లైన్ జాబితా ఉపయోగిస్తున్నాం; జాబితా పూర్తి కాకపోతే ‘ఇతర / మీరే రాసుకున్నది’ ఎంచుకోండి.": "Using the local list. Choose ‘Other / self-described’ if your community is not listed.",
  "మతాన్ని బట్టి జాబితా మారుతుంది. జాబితాలో లేకపోతే ‘ఇతర / మీరే రాసుకున్నది’ ఎంచుకోండి.": "Options depend on religion. Choose ‘Other / self-described’ if your community is not listed.",
  "మీరు ఉపయోగించే పేరు నమోదు చేయండి": "Enter the name you use",
  "ఉపకులం ఎంచుకోండి…": "Select a subgroup…",
  "ఉపకులాల జాబితా లోడ్ అవుతోంది…": "Loading subgroups…",
  "ఆఫ్‌లైన్ జాబితా ఉపయోగిస్తున్నాం; సరైనది లేకపోతే ఇతర / మీరే రాసుకున్నది ఎంచుకోండి.": "Using the local list. Choose ‘Other / self-described’ if the right option is not listed.",
  "జాబితాలో సరైన పేరు లేకపోతే ఇతర / మీరే రాసుకున్నది ఎంచుకోండి.": "Choose ‘Other / self-described’ if the right option is not listed.",
  "వర్తిస్తే మీ స్వంత వివరణ నమోదు చేయండి": "Enter your own description, if applicable",
  "ఈ వివరానికి సిద్ధంగా ఉన్న జాబితా లేదు; మీరు స్వయంగా నమోదు చేయవచ్చు.": "No list is available for this detail. You can enter your own description.",
  "జిల్లా ఎంచుకోండి…": "Select a district…",
  "వెరిఫికేషన్ & సంబంధాల అప్‌డేట్స్ కోసం": "For verification and match updates",
  "10 అంకెల ఫోన్ నంబర్": "10-digit mobile number",
  "10 అంకెల ఫోన్ (WhatsApp Number)": "Mobile number (10 digits)",
  "10 అంకెల ఫోన్ (WhatsApp No)": "Mobile number (10 digits)",
  "పాస్‌వర్డ్ (Password - Minimum 8 characters)": "Password (minimum 8 characters)",
  "పాస్‌వర్డ్ (Password)": "Password",
  "జిల్లా / నగరం (District / City)": "District / city",
  "జిల్లా (District)": "District",
  "కులం / సమాజం (Caste / Community)": "Community",
  "ఉపకులం (Sub-caste - Optional)": "Sub-community (optional)",
  "ఉపకులం / ఉపసమాజం (Optional)": "Sub-community (optional)",
  "కనీసం 8 అక్షరాలు (min 8 chars)": "At least 8 characters",
  "కనీసం 8 అక్షరాలు": "At least 8 characters",
  "రాష్ట్రం ఎంచుకోండి (Select state)": "Select a state",
  "ఉద్యోగం ఎంచుకోండి (Optional)": "Select an occupation (optional)",
  "కులం / సమాజం": "Community",
  "ఉపకులం": "Sub-community",
  "గోత్రం": "Gothram",
  "జిల్లా": "District",
  "ఫోన్ నంబర్": "Phone number",
};

function translatedRegistrationCopy(lang: "en" | "te", value: React.ReactNode, fallback = ""): React.ReactNode {
  if (lang !== "en" || typeof value !== "string") return value;
  const text = value.trim();
  if (!text) return text;
  if (REGISTRATION_ENGLISH_COPY[text]) return REGISTRATION_ENGLISH_COPY[text];
  if (!/[\u0c00-\u0c7f]/.test(text)) return value;
  const parenthetical = [...text.matchAll(/\(([^()]*)\)/g)]
    .map((match) => match[1].trim())
    .reverse()
    .find((candidate) => /[A-Za-z]/.test(candidate) && !/[\u0c00-\u0c7f]/.test(candidate));
  if (parenthetical) return parenthetical;
  if (!/[\u0c00-\u0c7f]/.test(text)) return value;
  return fallback;
}
const RELIGION_LABELS: Record<string, string> = {
  Hindu: "హిందూ (Hindu)",
  Muslim: "ముస్లిం (Muslim)",
  Christian: "క్రైస్తవ (Christian)",
};

// The homemaker option is the one label a validation message quotes back to the
// member. The select and the sentence both read this pair, so the warning can
// never describe an option that reads differently from the one on screen. The
// stored value below the select is untouched: it is the canonical English string
// the backend matches on.
const HOMEMAKER_LABEL = { te: "గృహిణి", en: "Housewife / homemaker" } as const;

const STEPS = [
  { n: 1, label: "Basic Details", labelTe: "ప్రాథమిక వివరాలు", icon: UserRound, hint: "వధువు/వరుడు, పేరు, వయస్సు & ఎత్తు", hintEn: "Bride/Groom, name, age & height" },
  { n: 2, label: "Caste & Astrology", labelTe: "కులం & జ్యోతిషం", icon: Heart, hint: "కులం, నక్షత్రం, రాశి & గోత్రం", hintEn: "Caste, Nakshatram, Rasi & Gothram" },
  { n: 3, label: "Career & Education", labelTe: "ఉద్యోగం & విద్య", icon: BriefcaseBusiness, hint: "వృత్తి రంగం, చదువు & వార్షిక వేతనం", hintEn: "Work sector, Education & Salary" },
  { n: 4, label: "Location & Family", labelTe: "ప్రాంతం & కుటుంబం", icon: MapPin, hint: "జిల్లా/దేశం, కుటుంబ వివరాలు & ఫోన్", hintEn: "District/Country, Family & Phone" },
  { n: 5, label: "Photo & Finish", labelTe: "ఫోటో & పూర్తి", icon: Camera, hint: "ఫోటో అప్‌లోడ్, బయోడేటా & నమోదు", hintEn: "Photo upload, Bio & Registration" },
];

// Who is filling the form in. The answer drives the name label and, where the
// relationship implies it, the profile's gender. It is never sent as a new
// profile fact, so the stored payload keeps its existing shape.
const REGISTRANT_OPTIONS = [
  { v: "self", te: "నా కోసం", en: "Myself", gender: "" },
  { v: "son", te: "నా కుమారుడి కోసం", en: "My son", gender: "Groom" },
  { v: "daughter", te: "నా కుమార్తె కోసం", en: "My daughter", gender: "Bride" },
  // "My brother" reads as whose profile this is, the same way "My son" does. A bare
  // "Brother" also reads as "I am the brother filling this in", and the answer sets
  // the profile's gender - so the wrong reading produced a bride with a man's name.
  { v: "brother", te: "నా సోదరుడి కోసం", en: "My brother", gender: "Groom" },
  { v: "sister", te: "నా సోదరి కోసం", en: "My sister", gender: "Bride" },
  { v: "relative", te: "నా బంధువు కోసం", en: "My relative", gender: "" },
] as const;

// Brother, sister and బంధువు imply no gender, so the answer that the public
// profile shows ("listed by") cannot be derived for them and stays a choice.
const LISTED_BY_ASKED = ["brother", "sister", "relative"];

function ListedByField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const { lang } = useLang();
  const te = lang === "te";
  return (
    <div className="space-y-1.5">
      <label htmlFor="profile-listed-by" className="text-xs font-bold text-slate-800">{te ? "ఈ ప్రొఫైల్ ఎవరు చేర్చారు (ఐచ్ఛికం)" : "This profile is listed by (optional)"}</label>
      <select
        name="profile-listed-by"
        id="profile-listed-by"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
      >
        <option value="">{te ? "ఎంచుకోండి / తెలియజేయలేదు" : "Select / not specified"}</option>
        <option value="Self">{te ? "నా కోసం నేనే" : "Myself"}</option>
        <option value="Parents">{te ? "తల్లిదండ్రులు" : "Parents"}</option>
      </select>
      <p className="text-[11px] text-slate-500">{te ? "ఎంచుకుంటే ఇది మీ పబ్లిక్ ప్రొఫైల్‌లో కనిపిస్తుంది." : "If selected, this is shown on your public profile."}</p>
    </div>
  );
}

function derivedGenderFor(registrant: string) {
  const option = REGISTRANT_OPTIONS.find((item) => item.v === registrant);
  return option && option.gender ? option.gender : "";
}

// The name is asked for from the registrant's point of view, so a father is
// never told to type "your full name" for his daughter.
function profileNameCopy(registrant: string, te: boolean) {
  switch (registrant) {
    case "son":
      return { label: te ? "కుమారుడి పూర్తి పేరు" : "Son's full name", placeholder: te ? "కుమారుడి పేరు రాయండి" : "Enter your son's name" };
    case "daughter":
      return { label: te ? "కుమార్తె పూర్తి పేరు" : "Daughter's full name", placeholder: te ? "కుమార్తె పేరు నమోదు చేయండి" : "Enter your daughter's name" };
    case "brother":
      return { label: te ? "సోదరుడి పూర్తి పేరు" : "Brother's full name", placeholder: te ? "సోదరుడి పేరు నమోదు చేయండి" : "Enter your brother's name" };
    case "sister":
      return { label: te ? "సోదరి పూర్తి పేరు" : "Sister's full name", placeholder: te ? "సోదరి పేరు నమోదు చేయండి" : "Enter your sister's name" };
    case "relative":
      return { label: te ? "బంధువు పూర్తి పేరు" : "Relative's full name", placeholder: te ? "బంధువు పేరు నమోదు చేయండి" : "Enter your relative's name" };
    case "self":
      return { label: te ? "మీ పూర్తి పేరు" : "Your full name", placeholder: te ? "మీ పూర్తి పేరు నమోదు చేయండి" : "Enter your full name" };
    default:
      return { label: te ? "పూర్తి పేరు" : "Full name", placeholder: te ? "పూర్తి పేరు నమోదు చేయండి" : "Enter the full name" };
  }
}

// కులం is the Hindu term and సమాజం the Muslim/Christian one; while religion is
// still unchosen the combined label stands. The home search card shows the same
// combined label because it has no religion selected, so the two pages agree.
function communityCopy(religion: string, te: boolean) {
  const hindu = religion === "Hindu";
  const christian = religion === "Christian";
  const other = religion === "Muslim" || christian;
  const noun = hindu ? (te ? "కులం" : "caste") : other ? (te ? "సమాజం" : "community") : (te ? "కులం / సమాజం" : "caste or community");
  // A Telugu Christian family answers two different questions: caste background
  // (Mala, Madiga, Reddy, Kamma, Converted) and denomination (CSI, AELC,
  // Pentecost, Catholic). The second field is the denomination, not a sub-caste.
  const sub = christian ? (te ? "డినామినేషన్" : "denomination")
    : hindu ? (te ? "ఉపకులం" : "sub-caste")
      : other ? (te ? "ఉపసమాజం" : "sub-community")
        : (te ? "ఉపకులం / ఉపసమాజం" : "sub-caste or sub-community");
  return {
    noun,
    field: te ? `${noun} (${hindu ? "Caste" : other ? "Community" : "Caste / Community"})` : hindu ? "Caste" : "Community",
    placeholder: te ? `${noun} ఎంచుకోండి…` : hindu ? "Select a caste…" : "Select a community…",
    custom: te ? `మీ ${noun} పేరు (Enter ${hindu ? "caste" : "community"} name)` : hindu ? "Enter caste name" : "Enter community name",
    fallback: te ? noun : hindu ? "Caste" : "Community",
    // The field renders its own optional marker, so the gloss never repeats one.
    subField: te ? `${sub} (${christian ? "Denomination" : hindu ? "Sub-caste" : other ? "Sub-community" : "Sub-caste or sub-community"})` : christian ? "Denomination" : hindu ? "Sub-caste" : other ? "Sub-community" : "Sub-caste or sub-community",
    subPlaceholder: te ? `${sub} ఎంచుకోండి…` : "Select a sub-community…",
    subCustom: te ? `${sub} పేరు (Enter subgroup name)` : "Enter subgroup name",
  };
}

const DEFAULT_FORM: Record<string, any> = {
  gender: "",
  // "derived" while a relationship answer sets the gender, "chosen" once the member
  // picks it themselves. Kept so a stale derived value can be cleared instead of
  // silently becoming the member's own answer.
  gender_source: "",
  full_name: "",
  profile_for: "",
  registrant: "",
  dob: "",
  birth_time: "",
  age: "",
  height: "",
  marital_status: "",
  children: "",
  religion: "",
  mother_tongue: "",
  caste: "",
  caste_custom: "",
  sub_caste: "",
  sub_caste_custom: "",
  gothram: "",
  star: "",
  rasi: "",
  moola_nakshatram: "",
  dosham: "",
  work_type: "",
  education: "",
  education_detail: "",
  job: "",
  company: "",
  salary: "",
  experience: "",
  work_location: "",
  father_name: "",
  father_occupation: "",
  mother_name: "",
  mother_occupation: "",
  brothers: "",
  brothers_married: "",
  sisters: "",
  sisters_married: "",
  family_type: "",
  family_status: "",
  family_values: "",
  native_place: "",
  state: "",
  district: "",
  nri_country: "",
  mandal: "",
  current_city: "",
  country: "",
  pincode: "",
  phone: "",
  email: "",
  password: "",
  photo_private: false,
  photo_consent_confirmed: false,
  about_myself: "",
  expectations: "",
  exp_age_min: "",
  exp_age_max: "",
  exp_job: "",
  exp_location: "",
  exp_caste: "",
  physical_status: "",
  diet: "",
  body_type: "",
  complexion: "",
  blood_group: "",
  referral_code: "",
  consent_confirmed: false,
};

/* ---------------- UI Helpers ---------------- */
function Chip({ on, gold, children, onClick }: { on?: boolean; gold?: boolean; children: React.ReactNode; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={!!on}
      className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition-all border ${
        on
          ? gold
            ? "bg-[#D4AF37] text-[#5C0822] border-[#D4AF37] shadow-sm scale-[1.02]"
            : "bg-[#7A0C2E] text-white border-[#7A0C2E] shadow-sm scale-[1.02]"
          : "bg-white text-slate-700 border-slate-200 hover:border-maroon/40 hover:bg-slate-50"
      }`}
    >
      {children}
    </button>
  );
}

function ChipGroup({
  label,
  options,
  value,
  onChange,
  required,
  searchable,
  te,
  hint,
  cols,
}: {
  label: React.ReactNode;
  options: { v: string; te?: string }[];
  value: string;
  onChange: (v: string) => void;
  required?: boolean;
  searchable?: boolean;
  te?: boolean;
  hint?: string;
  cols?: number;
}) {
  const { lang } = useLang();
  const registrationCopy = (value: React.ReactNode, fallback = "") => translatedRegistrationCopy(lang, value, fallback);
  const [q, setQ] = useState("");
  const groupId = useId();
  const list = useMemo(() => {
    const needle = q.trim().toLowerCase();
    if (!needle) return options;
    return options.filter((o) => o.v.toLowerCase().includes(needle) || (o.te || "").includes(q.trim()));
  }, [q, options]);

  return (
    <fieldset aria-required={required} className="min-w-0 space-y-1.5 border-0 p-0">
      <legend id={groupId} className="text-[13px] font-bold text-slate-800">
        {registrationCopy(label, "Details")} {required ? <span className="text-rose-600 font-black">*</span> : <span className="text-[11px] text-gray-400 font-normal">{registrationCopy("(ఐచ్ఛికం)")}</span>}
      </legend>
      {hint && <div className="text-[11px] text-slate-500">{registrationCopy(hint, "")}</div>}
      {searchable && (
        <input
          name="field-search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={registrationCopy("టైప్ చేసి వెతకండి / Type to search…") as string}
          aria-label={lang === "te" ? `${String(label)} — ఎంపికలను వెతకండి` : `${String(registrationCopy(label, "Options"))} — search options`}
          className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-maroon/20 focus:border-maroon"
          inputMode="search"
        />
      )}
      <div role="group" aria-labelledby={groupId} className={`flex flex-wrap gap-2 ${cols === 1 ? "flex-col" : ""}`}>
        {list.slice(0, searchable ? 60 : 40).map((o) => (
          <Chip key={o.v} on={value === o.v} gold={te} onClick={() => onChange(value === o.v ? "" : o.v)}>
            {te && o.te ? <span className="telugu font-semibold">{o.te}</span> : null}
            <span>{o.v}</span>
          </Chip>
        ))}
      </div>
    </fieldset>
  );
}

function ConsentNotice({ checked, onChange, error }: { checked: boolean; onChange: (checked: boolean) => void; error?: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  return (
    <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700 space-y-1.5">
      <p className="font-bold text-[#7A0C2E]">{te ? "మీ డేటా: ఏమి తీసుకుంటాం, ఎందుకు" : "Your data: what we take and why"}</p>
      <ul className="list-disc space-y-1 pl-5">
        <li>{te ? "మీరు టైప్ చేసే ప్రొఫైల్ వివరాలు, ఫోటోలు, ఫోన్ నంబర్ — ప్రొఫైల్‌ను సభ్యులకు చూపించడానికి, మీరు ఎంచుకున్న ఛానల్/WhatsApp షేరింగ్‌కు." : "The profile details you type, your photos and phone number — to show your profile to members and for the channel/WhatsApp sharing you choose."}</li>
        <li>{te ? "సంప్రదింపు నంబర్ ఇరువైపులా ఒప్పుకున్న తర్వాతే షేర్ అవుతుంది." : "Contact numbers are shared only after both sides accept."}</li>
        <li>{te ? "చెల్లింపు ఉంటే దాని రికార్డు మాత్రమే; కార్డ్ లేదా UPI వివరాలు భద్రపరచము." : "Payment records only, if you pay; card and UPI details are not stored."}</li>
        <li>{te ? "మేము మీ డేటాను అమ్మము, అద్దెకు ఇవ్వము." : "We do not sell or rent your data."}</li>
      </ul>
      <label htmlFor="registration-consent" className="flex items-start gap-2.5 cursor-pointer border-t border-slate-200 pt-2">
        <input
          name="registration-consent"
          id="registration-consent"
          type="checkbox"
          aria-required="true"
          checked={checked}
          onChange={(event) => onChange(event.target.checked)}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? "registration-consent-error" : undefined}
          className="mt-0.5 h-4 w-4 shrink-0 accent-[#7A0C2E]"
        />
        <span>{te
          ? "ఈ ప్రొఫైల్ నాది లేదా దాని వివరాలను సమర్పించడానికి నాకు అనుమతి ఉంది. పైన చెప్పిన ప్రయోజనాల కోసం వివరాలను ప్రాసెస్ చేయడానికి నేను అంగీకరిస్తున్నాను."
          : "I confirm that this profile is mine or that I have permission to submit it. I consent to processing for the purposes listed above."}</span>
      </label>
      {error && <p id="registration-consent-error" className="text-[11px] font-bold text-rose-700">{error}</p>}
      <div className="pl-6 text-[11px]">
        {te ? "చదవండి: " : "Read: "}<Link href="/terms" className="font-bold text-[#7A0C2E] underline">{te ? "నిబంధనలు & షరతులు" : "Terms of Service"}</Link> · <Link href="/privacy" className="font-bold text-[#7A0C2E] underline">{te ? "గోప్యతా విధానం" : "Privacy Policy"}</Link> · <Link href="/data-rights" className="font-bold text-[#7A0C2E] underline">{te ? "మీ డేటా హక్కులు" : "Your data rights"}</Link> · <Link href="/data-deletion" className="font-bold text-[#7A0C2E] underline">{te ? "తొలగింపు" : "Deletion"}</Link>
      </div>
    </div>
  );
}

function SearchSelect({
  id,
  label,
  options,
  value,
  onChange,
  required,
  hint,
  placeholder,
  teMap,
  disabled,
  error,
}: {
  id?: string;
  label: React.ReactNode;
  options: string[];
  value: string;
  onChange: (v: string) => void;
  required?: boolean;
  hint?: string;
  placeholder?: string;
  teMap?: Record<string, string>;
  disabled?: boolean;
  error?: string;
}) {
  const { lang } = useLang();
  const registrationCopy = (value: React.ReactNode, fallback = "") => translatedRegistrationCopy(lang, value, fallback);
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const generatedId = useId();
  const fieldId = id || generatedId;
  const optionsId = `${fieldId}-options`;
  const reasonId = `${fieldId}-why`;
  const errorId = `${fieldId}-error`;
  const boxRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  // The active option is what a screen reader announces while the list is open, and what Enter
  // selects. Without it the list is a pile of buttons only a mouse can operate.
  const [active, setActive] = useState(0);

  // Declared above the effects that read it: the active index is clamped against the list's
  // length, so the list has to exist first. It is a plain filter rather than a useMemo because
  // the React Compiler refused to preserve the memoization ("Existing memoization could not be
  // preserved"), and a filter over at most a few hundred caste names does not need one.
  const listNeedle = q.trim().toLowerCase();
  const list = listNeedle
    ? options.filter((o) => o.toLowerCase().includes(listNeedle) || (teMap && teMap[o]?.toLowerCase().includes(listNeedle)))
    : options;

  useEffect(() => {
    const onDoc = (e: PointerEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", onDoc);
    return () => document.removeEventListener("pointerdown", onDoc);
  }, []);

  useEffect(() => {
    if (disabled) setOpen(false);
  }, [disabled]);

  useEffect(() => {
    setActive((current) => Math.min(current, Math.max(0, list.length - 1)));
  }, [list.length]);

  const activeOptionId = list.length ? `${optionsId}-opt-${active}` : undefined;

  const choose = (option: string) => {
    onChange(option);
    setOpen(false);
    setQ("");
    triggerRef.current?.focus();
  };

  return (
    <div className="space-y-1.5 relative" ref={boxRef}>
      <label htmlFor={fieldId} id={`${fieldId}-label`} className="text-[13px] font-bold text-slate-800 flex items-center justify-between">
        <span>
          {registrationCopy(label, "Details")} {required ? <><span aria-hidden="true" className="text-rose-600 font-black">*</span><span className="sr-only">{lang === "te" ? "తప్పనిసరి" : "Required"}</span></> : <span className="text-[11px] text-gray-400 font-normal">{registrationCopy("(ఐచ్ఛికం)")}</span>}
        </span>
      </label>
      {hint && <div className="text-[11px] text-slate-500">{registrationCopy(hint, "")}</div>}

      {/* The trigger is a real <button>, so it keeps the button role. A combobox role would promise
          the member can type into it, and they cannot: typing happens in the search field inside the
          popup, and that field is the combobox. A button carrying aria-haspopup="listbox",
          aria-expanded and aria-controls is the disclosure pattern, and it is what the register
          specs query. Decided 2027-01-01: the missing listbox/option roles on the popup were the
          defect; the trigger's role was not. Do not put role="combobox" back here without moving the
          specs and the popup's search field at the same time. */}
      <button
        ref={triggerRef}
        id={fieldId}
        type="button"
        aria-labelledby={`${fieldId}-label ${fieldId}-value`}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={optionsId}
        aria-invalid={error ? true : undefined}
        /* BOTH when both are true. A gated picker is routinely invalid AND disabled: the member
            submitted an empty caste, and the district list cannot open until the caste is chosen.
            Naming only the prerequisite dropped the error text out of the control's description
            entirely, so the summary line pointed at a control that announced something else and
            the error was never read out. The ERROR first, then the prerequisite: the summary the
            member just came from named the field, so what is wrong has to be announced before why
            the fix is not available yet. */
        aria-describedby={[error ? errorId : null, disabled ? reasonId : null].filter(Boolean).join(" ") || undefined}
        aria-disabled={disabled || undefined}
        disabled={disabled}
        onClick={() => setOpen(!open)}
        className={`w-full text-left bg-white border rounded-xl px-3.5 py-2.5 text-xs font-medium flex items-center justify-between transition ${
          disabled ? "cursor-not-allowed bg-slate-50 text-slate-400" : open ? "border-maroon ring-2 ring-maroon/20" : "border-slate-200 hover:border-slate-300"
        }`}
      >
        <span id={`${fieldId}-value`} className={value ? "text-slate-900 font-bold" : "text-slate-400"}>
          {value ? (lang === "te" && teMap && teMap[value] ? `${teMap[value]} (${value})` : value) : registrationCopy(placeholder || "ఎంచుకోండి (Select)…", "Select…")}
        </span>
        <span className="text-slate-400 text-[10px]">▼</span>
      </button>
      {error && <p id={errorId} className="text-[11px] font-bold text-rose-700">{error}</p>}
      {disabled && (
        <span id={reasonId} className="sr-only">
          {registrationCopy("ముందుగా పైన ఉన్న ఎంపికను ఎంచుకోండి, తర్వాత ఇది అందుబాటులోకి వస్తుంది.", "Choose the field above first; this list becomes available after that.") as string}
        </span>
      )}

      {open && (
        <div className="absolute top-full left-0 right-0 z-50 mt-1 bg-white border border-slate-200 rounded-2xl shadow-xl p-2 max-h-60 overflow-y-auto space-y-1">
          <input
            ref={searchRef}
            name="option-search"
            autoFocus
            type="search"
            role="combobox"
            aria-expanded
            aria-controls={optionsId}
            aria-activedescendant={activeOptionId}
            aria-autocomplete="list"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                event.preventDefault();
                setOpen(false);
                triggerRef.current?.focus();
                return;
              }
              if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                event.preventDefault();
                if (!list.length) return;
                setActive((current) => {
                  const next = event.key === "ArrowDown" ? current + 1 : current - 1;
                  return (next + list.length) % list.length;
                });
                return;
              }
              if (event.key === "Home" || event.key === "End") {
                event.preventDefault();
                if (!list.length) return;
                setActive(event.key === "Home" ? 0 : list.length - 1);
                return;
              }
              if (event.key === "Enter") {
                event.preventDefault();
                if (list[active]) choose(list[active]);
              }
            }}
            aria-label={lang === "te" ? "అందుబాటులో ఉన్న ఎంపికలను వెతకండి" : "Search available options"}
            placeholder={registrationCopy("వెతకండి / Type to filter…") as string}
            className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-xs focus:outline-none focus:border-maroon mb-1"
          />
          {list.length === 0 ? (
            <div className="p-3 text-center text-xs text-slate-400">{registrationCopy("ఎలాంటి ఫలితాలు లేవు")}</div>
          ) : (
            <div role="listbox" id={optionsId} aria-label={registrationCopy(label, "Options") as string} className="space-y-1">
            {list.map((o, index) => (
              <button
                key={o}
                id={`${optionsId}-opt-${index}`}
                type="button"
                role="option"
                aria-selected={value === o}
                tabIndex={-1}
                onMouseEnter={() => setActive(index)}
                onClick={() => choose(o)}
                className={`w-full text-left px-3 py-2 rounded-lg text-xs transition flex items-center justify-between ${
                  value === o ? "bg-maroon-soft text-maroon font-bold" : index === active ? "bg-slate-100 text-slate-900" : "hover:bg-slate-50 text-slate-700"
                }`}
              >
                <span>{lang === "te" && teMap && teMap[o] ? `${teMap[o]} (${o})` : o}</span>
                {value === o && <span className="text-maroon"><Check aria-hidden="true" className="h-4 w-4" /></span>}
              </button>
            ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function PillGroup({
  label,
  options,
  value,
  onChange,
  required,
}: {
  label: React.ReactNode;
  options: { v: string; te?: string; sub?: string }[];
  value: string;
  onChange: (v: string) => void;
  required?: boolean;
}) {
  const groupId = useId();
  const { lang } = useLang();
  return (
    <fieldset aria-required={required} className="min-w-0 space-y-1.5 border-0 p-0">
      <legend id={groupId} className="text-[13px] font-bold text-slate-800">
        {label} {required && <><span className="text-rose-600 font-black" aria-hidden="true">*</span><span className="sr-only">{lang === "te" ? " తప్పనిసరి" : " Required"}</span></>}
      </legend>
      <div role="group" aria-labelledby={groupId} className="flex flex-wrap gap-2">
        {options.map((o) => (
          <button
            key={o.v}
            type="button"
            onClick={() => onChange(o.v)}
            aria-pressed={value === o.v}
            className={`px-3 py-1.5 rounded-xl text-xs font-bold transition border ${
              value === o.v ? "bg-maroon text-white border-maroon shadow-xs" : "bg-white text-slate-700 border-slate-200"
            }`}
          >
            {lang === "te" ? (o.te || o.v) : o.v}
          </button>
        ))}
      </div>
    </fieldset>
  );
}

function SelectField({
  id,
  label,
  name,
  value,
  onChange,
  options,
  placeholder,
  required,
  error,
}: {
  id?: string;
  label: React.ReactNode;
  name?: string;
  value: string;
  onChange: (v: string) => void;
  options: { v: string; l?: string }[];
  placeholder?: string;
  required?: boolean;
  error?: string;
}) {
  const { lang } = useLang();
  const registrationCopy = (value: React.ReactNode, fallback = "") => translatedRegistrationCopy(lang, value, fallback);
  const generatedId = useId();
  const fieldId = id || generatedId;
  const errorId = `${fieldId}-error`;
  // Every control carries a name so autofill and password managers can fill it.
  // The visible label is unchanged; this is the machine-readable name of the field.
  const controlName =
    name ||
    String(typeof label === "string" ? label : "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "") ||
    fieldId;
  return (
    <div className="space-y-1.5">
      <label htmlFor={fieldId} className="text-[13px] font-bold text-slate-800">
        {registrationCopy(label, "Details")} {required && <span className="text-rose-600 font-black">*</span>}
      </label>
      <select
        id={fieldId}
        name={controlName}
        aria-required={required}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
      >
        {placeholder && <option value="">{registrationCopy(placeholder, "Select…")}</option>}
        {options.map((o) => (
          <option key={o.v} value={o.v}>
            {registrationCopy(o.l || o.v, "Option")}
          </option>
        ))}
      </select>
      {error && <p id={errorId} className="text-[11px] font-bold text-rose-700">{error}</p>}
    </div>
  );
}

function TextField({
  id,
  label,
  name,
  value,
  onChange,
  type = "text",
  required,
  placeholder,
  hint,
  disabled,
  maxLength,
  max,
  error,
  inputMode,
}: {
  id?: string;
  label: React.ReactNode;
  name?: string;
  value: any;
  onChange: (v: string) => void;
  type?: string;
  required?: boolean;
  placeholder?: string;
  hint?: string;
  disabled?: boolean;
  maxLength?: number;
  max?: string;
  error?: string;
  /** The keyboard a phone asks for. A ten-digit number should open the dial pad. */
  inputMode?: "text" | "tel" | "numeric" | "email";
}) {
  const { lang } = useLang();
  const registrationCopy = (value: React.ReactNode, fallback = "") => translatedRegistrationCopy(lang, value, fallback);
  const generatedId = useId();
  const fieldId = id || generatedId;
  const errorId = `${fieldId}-error`;
  // Every control carries a name so autofill and password managers can fill it.
  // The visible label is unchanged; this is the machine-readable name of the field.
  const controlName =
    name ||
    String(typeof label === "string" ? label : "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "") ||
    fieldId;
  return (
    <div className="space-y-1.5">
      <label htmlFor={fieldId} className="text-[13px] font-bold text-slate-800 flex items-center justify-between">
        <span>
          {registrationCopy(label, "Details")} {required ? <span className="text-rose-600 font-black">*</span> : <span className="text-[11px] text-gray-400 font-normal">{registrationCopy("(ఐచ్ఛికం)")}</span>}
        </span>
      </label>
      {hint && <div className="text-[11px] text-slate-500">{registrationCopy(hint, "")}</div>}
      <input
        id={fieldId}
        name={controlName}
        aria-required={required}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        type={type}
        disabled={disabled}
        maxLength={maxLength}
        inputMode={inputMode}
        max={max}
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value)}
        placeholder={registrationCopy(placeholder, "Enter a value") as string}
        className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 font-medium focus:outline-none focus:ring-2 focus:ring-maroon/20 focus:border-maroon disabled:bg-slate-100 disabled:text-slate-400"
      />
      {error && <p id={errorId} className="text-[11px] font-bold text-rose-700">{error}</p>}
    </div>
  );
}

const TELUGU_MONTHS = ["జనవరి", "ఫిబ్రవరి", "మార్చి", "ఏప్రిల్", "మే", "జూన్", "జూలై", "ఆగస్టు", "సెప్టెంబర్", "అక్టోబర్", "నవంబర్", "డిసెంబర్"];
const ENGLISH_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

/**
 * Date of birth as three selects, so nobody scrolls a native picker back to
 * 1975, and the chosen date is echoed back as text with the age it produces.
 * The value stays one ISO string (YYYY-MM-DD) in the form state.
 */
function DobFields({ id, value, onChange, minAge, error }: { id?: string; value: string; onChange: (v: string) => void; minAge: number; error?: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const generatedId = useId();
  const fieldId = id || generatedId;
  const parsed = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value || ""));
  const [day, setDay] = useState(parsed ? String(Number(parsed[3])) : "");
  const [month, setMonth] = useState(parsed ? String(Number(parsed[2])) : "");
  const [year, setYear] = useState(parsed ? parsed[1] : "");
  const lastPushed = useRef(String(value || ""));

  useEffect(() => {
    const incoming = String(value || "");
    if (incoming === lastPushed.current) return;
    lastPushed.current = incoming;
    const next = /^(\d{4})-(\d{2})-(\d{2})$/.exec(incoming);
    setDay(next ? String(Number(next[3])) : "");
    setMonth(next ? String(Number(next[2])) : "");
    setYear(next ? next[1] : "");
  }, [value]);

  const newestYear = Number(maxDobForAge(minAge).slice(0, 4));
  const oldestYear = newestYear - 60;
  const years: number[] = [];
  for (let y = newestYear; y >= oldestYear; y -= 1) years.push(y);
  const daysIn = (monthValue: string, yearValue: string) => (monthValue ? new Date(Number(yearValue || newestYear), Number(monthValue), 0).getDate() : 31);
  const dayLimit = daysIn(month, year);

  const push = (nextDay: string, nextMonth: string, nextYear: string) => {
    const safeDay = nextDay && Number(nextDay) > daysIn(nextMonth, nextYear) ? "" : nextDay;
    setDay(safeDay);
    setMonth(nextMonth);
    setYear(nextYear);
    const composed = safeDay && nextMonth && nextYear ? `${nextYear}-${nextMonth.padStart(2, "0")}-${safeDay.padStart(2, "0")}` : "";
    lastPushed.current = composed;
    onChange(composed);
  };

  const age = ageFromDob(String(value || ""));
  const echo = parsed && age !== null
    ? `${Number(parsed[3])} ${(te ? TELUGU_MONTHS : ENGLISH_MONTHS)[Number(parsed[2]) - 1]} ${parsed[1]} — ${te ? "వయస్సు" : "age"} ${age}`
    : "";
  const selectClass = "w-full bg-white border border-slate-200 rounded-xl px-2.5 py-2.5 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-maroon/20 focus:border-maroon";

  return (
    <div className="space-y-1.5" id={fieldId}>
      <div className="text-[13px] font-bold text-slate-800" id={`${fieldId}-label`}>
        {te ? "పుట్టిన తేదీ (Date of Birth)" : "Date of birth"} <span className="text-rose-600 font-black" aria-hidden="true">*</span>
        <span className="sr-only">{te ? " తప్పనిసరి" : " Required"}</span>
      </div>
      <div
        className="grid grid-cols-3 gap-2"
        role="group"
        aria-labelledby={`${fieldId}-label`}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${fieldId}-error` : undefined}
      >
        <select name="dob-day" aria-label={te ? "రోజు" : "Day"} value={day} onChange={(e) => push(e.target.value, month, year)} className={selectClass}>
          <option value="">{te ? "రోజు" : "Day"}</option>
          {Array.from({ length: dayLimit }, (_, i) => String(i + 1)).map((d) => <option key={d} value={d}>{d}</option>)}
        </select>
        <select name="dob-month" aria-label={te ? "నెల" : "Month"} value={month} onChange={(e) => push(day, e.target.value, year)} className={selectClass}>
          <option value="">{te ? "నెల" : "Month"}</option>
          {(te ? TELUGU_MONTHS : ENGLISH_MONTHS).map((m, i) => <option key={m} value={String(i + 1)}>{m}</option>)}
        </select>
        <select name="dob-year" aria-label={te ? "సంవత్సరం" : "Year"} value={year} onChange={(e) => push(day, month, e.target.value)} className={selectClass}>
          <option value="">{te ? "సంవత్సరం" : "Year"}</option>
          {years.map((y) => <option key={y} value={String(y)}>{y}</option>)}
        </select>
      </div>
      <div className="text-[11px] font-semibold text-slate-600" data-testid="dob-echo">
        {echo || (te ? "రోజు, నెల, సంవత్సరం ఎంచుకోండి; వయస్సు ఆటోమేటిక్‌గా లెక్కిస్తాం." : "Choose day, month and year; the age is calculated for you.")}
      </div>
      {error && <p id={`${fieldId}-error`} className="text-[11px] font-bold text-rose-700">{error}</p>}
    </div>
  );
}

/**
 * Reason codes the registration endpoint returns when it rejects the photo itself
 * (photo_validate.py, photo_text.py, photo_face.py, plus PHOTO_REQUIRED). These are
 * shown on the photo card, where the photo is, rather than only in the page banner.
 */
/**
 * The ids the register fields already carry, so a summary line links to the field rather
 * than to a name invented for it. Fields rendered with a generated id (date of birth,
 * district, caste, full name, mobile) are deliberately absent: the click handler resolves
 * those through the field's own aria-describedby error element and uses the control's
 * existing id when it has one.
 */
/* The map itself lives in src/lib/summary-field-ids.mjs so the census spec in
   tests/ walks the same list this page renders from. */

/**
 * One summary entry, with the id of the element it must focus.
 *
 * The id is carried, not derived: the resolver used to find a control by querying a naming
 * convention and matching the error text, which meant a field whose id followed neither
 * convention could not be reached at all. An entry now names its own target, and the map
 * above is the single place that decides what that target is.
 */
type SummaryEntry = { field: string; message: string; targetId: string };

const summaryEntry = (field: string, message: string): SummaryEntry => ({
  field,
  message,
  targetId: FIELD_ID[field],
});


const PHOTO_REJECTION_REASONS = new Set([
  "PHOTO_REQUIRED", "PHOTO_CONSENT_REQUIRED", "PHOTO_REUSED",
  "BAD_FORMAT", "TOO_BIG", "TOO_SMALL_FILE", "LOW_RES", "IMAGE_DIMENSIONS", "ANIMATED",
  "TOO_DARK", "TOO_BRIGHT", "FLAT", "BLURRY", "COMPRESSED", "GLARE", "PHOTO_OF_PHOTO",
  "TEXT_WATERMARK", "NO_FACE", "MULTIPLE_FACES", "FACE_CHECK_UNAVAILABLE",
  // PHOTO_QUALITY_V2 and PHOTO_DUP_GATE are off today, so FACE_BLURRY,
  // FACE_TOO_SMALL and PHOTO_REUSED cannot fire yet. They are listed anyway: a gate
  // switched on later must not turn a photo rejection into a banner at the top of
  // the page, and nothing else here would remind anyone that this list was curated.
  "FACE_BLURRY", "FACE_TOO_SMALL",
]);

function RequiredProfilePhoto({
  file,
  preview,
  info,
  error,
  preparing,
  submitting,
  photoPrivate,
  photoConsent,
  consentError,
  requiredError,
  onChoose,
  onRetake,
  onRetry,
  retryBusy,
  canRetry,
  onPrivacyChange,
  onPhotoConsentChange,
}: {
  file: File | null;
  preview: string;
  info: string;
  error: string;
  preparing: boolean;
  submitting: boolean;
  photoPrivate: boolean;
  photoConsent: boolean;
  consentError?: string;
  /**
   * The validation message for a missing photo. Until this existed the summary named a
   * "photo" field that no control on the page ever marked invalid: the card's two file
   * inputs are hidden and carry no aria-invalid, and the visible buttons carried none
   * either, so the summary promised a link per invalid field and delivered sixteen to
   * fifteen. A member who submitted with no photo got a line that jumped to a hidden input
   * with no invalid state and no description.
   */
  requiredError?: string;
  onChoose: (file?: File) => void;
  /** Called before the picker opens from a server rejection, so the reason clears. */
  onRetake: () => void;
  /**
   * Send the same form again. Offered only when the refusal was the check itself failing
   * rather than the photo: then another photo is the one thing that cannot help, and the
   * action the message asks for is a retry that did not exist anywhere in the panel.
   */
  onRetry: () => void;
  retryBusy: boolean;
  canRetry: boolean;
  onPrivacyChange: (isPrivate: boolean) => void;
  onPhotoConsentChange: (confirmed: boolean) => void;
}) {
  const { lang } = useLang();
  const te = lang === "te";
  const cameraRef = useRef<HTMLInputElement>(null);
  const galleryRef = useRef<HTMLInputElement>(null);
  const privacyId = useId();
  /* Stable, because the summary line for the photo-permission question points at it. */
  const consentId = "reg-field-photo-consent";

  return (
    <section id="profile-photo-card" aria-labelledby={`${privacyId}-title`} className="overflow-hidden rounded-3xl border border-[#D4AF37]/50 bg-gradient-to-br from-white via-amber-50/70 to-rose-50/60 shadow-sm">
      <div className="flex flex-col gap-4 p-4 sm:p-5 md:flex-row md:items-start">
        <div className="flex min-w-0 flex-1 gap-3">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-[#7A0C2E] text-2xl text-white shadow-md" aria-hidden="true"><Camera className="h-6 w-6" /></div>
          <div className="min-w-0">
            <h3 id={`${privacyId}-title`} className={`text-sm font-black text-slate-900 ${te ? "telugu" : ""}`}>
              {te ? "ప్రొఫైల్ ఫోటో తప్పనిసరి" : "Profile photo required"} <span className="text-rose-700" aria-hidden="true">*</span>
            </h3>
            <p className={`mt-1 text-xs leading-relaxed text-slate-600 ${te ? "telugu" : ""}`}>
              {te
                ? "ఈ ప్రొఫైల్‌లో ఉన్న వ్యక్తి ఇటీవల తీసిన స్పష్టమైన ఫోటో ఎంచుకోండి. ముఖం స్పష్టంగా, సహజ కాంతిలో ఉండాలి. గుంపు ఫోటో, స్క్రీన్‌షాట్, ఎక్కువ ఫిల్టర్, మీద రాసిన పాఠ్యం లేదా వాటర్‌మార్క్ వద్దు."
                : "Choose a recent, clear portrait of the person represented by this profile. Keep the face unobstructed and use natural light. No group photos, screenshots, heavy filters, text, or watermarks."}
            </p>
          </div>
        </div>

        <div className="flex w-full shrink-0 flex-col gap-2 sm:flex-row md:w-auto md:flex-col lg:flex-row">
          <input
            name="photo-camera"
            ref={cameraRef}
            type="file"
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
            capture="user"
            className="hidden"
            aria-label={te ? "కెమెరాతో ప్రొఫైల్ ఫోటో తీయండి" : "Take a profile photo with your camera"}
            onChange={(event) => {
              onChoose(event.currentTarget.files?.[0]);
              event.currentTarget.value = "";
            }}
          />
          <input
            name="photo-file"
            ref={galleryRef}
            type="file"
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
            className="hidden"
            aria-label={te ? "గ్యాలరీ నుంచి ఫోటో ఎంచుకోండి" : "Choose a photo from your gallery"}
            onChange={(event) => {
              onChoose(event.currentTarget.files?.[0]);
              event.currentTarget.value = "";
            }}
          />
          {/* The picker is a hidden file input: it can be neither focused nor announced, so an
              invalid state on it would be invisible to everyone. Both the state and the
              description go on the button that opens it, which is what the summary's photo
              line resolves to and what a screen reader can actually read. */}
          <button
            id="reg-field-photo"
            type="button"
            onClick={() => cameraRef.current?.click()}
            disabled={preparing || submitting}
            aria-invalid={requiredError ? true : undefined}
            aria-describedby={requiredError ? "reg-error-photo" : undefined}
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-[#7A0C2E] px-4 py-2.5 text-xs font-black text-white shadow-sm transition hover:bg-[#5E0824] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7A0C2E] focus-visible:ring-offset-2 disabled:cursor-wait disabled:opacity-60"
          >
            <Camera aria-hidden="true" className="mv-registration-result-icon" />{te ? "కెమెరా" : "Use camera"}
          </button>
          <button
            type="button"
            onClick={() => galleryRef.current?.click()}
            disabled={preparing || submitting}
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-[#7A0C2E]/25 bg-white px-4 py-2.5 text-xs font-black text-[#7A0C2E] transition hover:bg-rose-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7A0C2E] focus-visible:ring-offset-2 disabled:cursor-wait disabled:opacity-60"
          >
            <ImageIcon aria-hidden="true" className="mv-registration-result-icon" />{te ? "గ్యాలరీ" : "Choose photo"}
          </button>
        </div>
      </div>

      {requiredError && (
        <p id="reg-error-photo" className={`px-4 pb-2 text-[11px] font-bold text-rose-700 sm:px-5 ${te ? "telugu" : ""}`}>{requiredError}</p>
      )}

      {preparing || file ? (
        <div className="mx-4 mb-4 flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white/90 p-3 sm:mx-5 sm:flex-row sm:items-center">
          <div className="h-24 w-20 shrink-0 overflow-hidden rounded-xl border border-slate-200 bg-slate-100">
            {preview ? <Image src={preview} alt={te ? "ఫోటో ముందస్తు చూపు" : "Profile photo preview"} width={80} height={96} unoptimized data-testid="profile-photo-preview" className="h-full w-full object-cover" /> : <div className="flex h-full items-center justify-center text-2xl" aria-hidden="true"><Camera className="h-6 w-6" /></div>}
          </div>
          <div className="min-w-0 flex-1">
            <div className={`text-xs font-extrabold text-slate-800 ${te ? "telugu" : ""}`} aria-live="polite">
              {preparing
                ? (te ? "ఫోటో సిద్ధం చేస్తున్నాం…" : "Preparing your photo…")
                : (te ? "ఫోటో ఎంపికైంది" : "Photo selected")}
            </div>
            {file ? <div className="mt-0.5 truncate text-[11px] text-slate-500">{file.name} · {(file.size / (1024 * 1024)).toFixed(1)} MB</div> : null}
            {info && !preparing ? <p className={`mt-1 text-[11px] leading-relaxed text-emerald-800 ${te ? "telugu" : ""}`} role="status">{info}</p> : null}
          </div>
          {file ? (
            <button type="button" onClick={() => galleryRef.current?.click()} disabled={preparing || submitting} className="min-h-10 shrink-0 rounded-xl border border-slate-200 px-3 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7A0C2E] disabled:opacity-60">
              {te ? "ఫోటో మార్చండి" : "Change photo"}
            </button>
          ) : null}
        </div>
      ) : null}

      {error ? (
        <div className="mx-4 mb-3 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 sm:mx-5">
          <p className={`text-xs font-semibold leading-relaxed text-rose-800 ${te ? "telugu" : ""}`} role="alert">{error}</p>
          {/* When the check itself could not run, the retry comes first: it is what the
              sentence above asks for, and it is the only control that can succeed. The
              photo picker stays underneath for the member whose photo really is the
              problem - demoted, not deleted. */}
          {canRetry ? (
            <button type="button" onClick={onRetry} disabled={preparing || retryBusy}
              data-testid="register-face-retry"
              className="mt-2 inline-flex min-h-11 w-full items-center justify-center gap-1.5 rounded-xl bg-[#7A0C2E] px-4 py-2 text-xs font-black text-white shadow-sm transition hover:bg-[#5E0824] disabled:cursor-wait disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7A0C2E] focus-visible:ring-offset-2 sm:w-auto">
              <Rocket aria-hidden="true" className="h-4 w-4" />
              {retryBusy
                ? (te ? "మళ్లీ ప్రయత్నిస్తోంది…" : "Trying again…")
                : (te ? "ఇప్పుడే మళ్లీ ప్రయత్నించండి" : "Try again now")}
            </button>
          ) : null}
          <button type="button" onClick={() => { onRetake(); galleryRef.current?.click(); }} disabled={preparing || submitting}
            className="mt-2 inline-flex min-h-9 items-center justify-center gap-1.5 rounded-lg border border-[#7A0C2E]/30 bg-white px-3 py-1.5 text-[11px] font-black text-[#7A0C2E] hover:bg-rose-50 disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7A0C2E]">
            <Camera aria-hidden="true" className="h-3.5 w-3.5" />{te ? "మరో ఫోటో ఎంచుకోండి" : "Choose another photo"}
          </button>
        </div>
      ) : null}

      <div className="mx-4 mb-4 rounded-2xl border border-slate-200/80 bg-white/75 p-3 sm:mx-5">
        <label htmlFor={privacyId} className="flex cursor-pointer items-start gap-2.5">
          <input
            name="photo-private"
            id={privacyId}
            type="checkbox"
            checked={photoPrivate}
            onChange={(event) => onPrivacyChange(event.target.checked)}
            className="mt-0.5 h-4 w-4 shrink-0 accent-[#7A0C2E] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7A0C2E] focus-visible:ring-offset-2"
          />
          <span className="min-w-0">
            <span className={`block text-xs font-extrabold text-slate-800 ${te ? "telugu" : ""}`}>{te ? "నా ఫోటోను ప్రైవేట్‌గా ఉంచండి" : "Keep my photo private"}</span>
            <span className={`mt-0.5 block text-[11px] leading-relaxed text-slate-600 ${te ? "telugu" : ""}`}>
              {te
                ? "ఫోటో, ప్రొఫైల్ రివ్యూ ఆమోదం తర్వాత మీ ఫోటో పబ్లిక్ ప్రొఫైల్, వెతుకుడు పేజీల్లో కనిపించవచ్చు; ఆ పేజీ చూడగల ఎవరైనా చూడగలరు. ఫోటో పరిశీలన గుర్తింపు వెరిఫై కాదు. ఫోటోను ప్రైవేట్‌గా ఉంచాలంటే ఈ బాక్స్ టిక్ చేయండి: అది పబ్లిక్ పేజీల్లో, వెతుకుడులో కనిపించదు; మీరు అంగీకరించిన సభ్యులకే, మరియు రివ్యూ, సహాయం కోసం సైట్ సిబ్బందికి మాత్రమే కనిపిస్తుంది."
                : "Your photo may appear on public profile and search pages after photo and profile review; anyone who can access the page may view it. Photo review is not identity verification. Tick this box to keep your photo private: it stays off public pages and search, and is shown only to members whose photo request you approve, and to site staff for review and support."}
            </span>
          </span>
        </label>
        <label htmlFor={consentId} className="mt-3 flex cursor-pointer items-start gap-2.5 border-t border-slate-100 pt-3">
          <input
            name="photo-consent"
            id={consentId}
            type="checkbox"
            aria-required={file ? true : undefined}
            aria-invalid={consentError ? true : undefined}
            aria-describedby={consentError ? `${consentId}-error` : undefined}
            checked={photoConsent}
            onChange={(event) => onPhotoConsentChange(event.target.checked)}
            className="mt-0.5 h-4 w-4 shrink-0 accent-[#7A0C2E] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7A0C2E] focus-visible:ring-offset-2"
          />
          <span className="min-w-0">
            <span className={`block text-xs font-extrabold text-slate-800 ${te ? "telugu" : ""}`}>
              {te ? "ఈ ఫోటోను అప్‌లోడ్ చేయడానికి నాకు అనుమతి ఉంది" : "I have permission to upload this photo"}{file ? <span className="text-rose-700" aria-hidden="true"> *</span> : null}
            </span>
            <span className={`mt-0.5 block text-[11px] leading-relaxed text-slate-600 ${te ? "telugu" : ""}`}>
              {te
                ? "ఈ ప్రొఫైల్‌లో ఉన్న వ్యక్తి అనుమతితో ఫోటోను సమర్పిస్తున్నానని నిర్ధారిస్తున్నాను. వేరొకరి కోసం నమోదు చేస్తే, ముందుగా వారి అనుమతి పొందండి."
                : "I confirm that the person represented by this profile has given permission for this photo to be submitted. If registering for someone else, obtain their consent first."}
            </span>
          </span>
        </label>
        {consentError && <p id={`${consentId}-error`} className="px-4 text-[11px] font-bold text-rose-700">{consentError}</p>}
      </div>

      <p className={`px-4 pb-4 text-[11px] leading-relaxed text-slate-500 sm:px-5 ${te ? "telugu" : ""}`}>
        {te
          ? "JPEG, PNG లేదా WebP · బ్రౌజర్ HEIC చదవగలిగితే దాన్ని కూడా ఉపయోగించవచ్చు · గరిష్ఠం 25 MB అసలు ఫైల్ · అప్‌లోడ్‌కు ముందు కుదించబడుతుంది. సర్వర్ ఫైల్ సరైనదో కాదో, కొలతలు, వెలుతురు, స్పష్టత, ఒక ముఖం కనిపిస్తోందా అని చూస్తుంది. ఇది గుర్తింపు తనిఖీ కాదు, లైవ్‌నెస్ తనిఖీ కాదు; డిటెక్షన్ తప్పు కావచ్చు. తగినదో కాదో సిబ్బంది రివ్యూ చేస్తారు."
          : "JPEG, PNG, or WebP; HEIC works only if your browser can read it · up to 25 MB original · compressed before upload. The server checks file integrity, dimensions, brightness, sharpness and one detectable face. This is not identity or liveness verification. Detection can be wrong; staff still review suitability."}
      </p>
    </section>
  );
}

/**
 * WHAT THE PAGE SAYS WHILE IT IS NOT READY.
 *
 * The register form's controls are React handlers, so between first paint and hydration
 * a tap on the gold CTA reaches the inline guard in page.tsx and is cancelled - it has to
 * be, or the browser does a native GET and throws away everything typed. Cancelled with
 * no answer, that tap is indistinguishable from a broken site: measured at 4x CPU on a
 * 390x844 phone profile, a tap 100ms after first paint produced no POST, no navigation,
 * no message and an identical page, and a second tap fell into the same hole.
 *
 * So the first response carries both sentences. This one is visible from the first paint
 * and says the form is still being prepared; the guard swaps to the second the moment it
 * has to cancel a tap, and says to tap again in a moment. Neither needs React, a timer or
 * a second request - they are in the server HTML, which is the only thing that exists in
 * the window they describe.
 *
 * The element is hidden the moment the page is ready, so on a fast connection it is a
 * quiet line under the button for a few hundred milliseconds, not a permanent caveat.
 *
 * It carries a class, not an id, because the page renders one of these beside the quick
 * CTA and one beside the full-registration CTA: as an id both mounted with the same value
 * and getElementById answered with whichever came first. The guard and the style below
 * reach every instance by class, so neither can pick the wrong one.
 */
function NotReadyHint({ ready, held, te }: { ready: boolean; held: boolean; te: boolean }) {
  return (
    <p
      role="status"
      hidden={ready && !held}
      className="mv-register-hint text-center text-[11px] font-medium text-slate-500 leading-snug"
    >
      <span data-hint="waiting">{te ? "ఫారమ్ ఇంకా సిద్ధమవుతోంది… కొద్దిసేపు ఆగండి." : "Preparing the form… one moment."}</span>
      <span data-hint="tapped" hidden>{te ? "మీరు నొక్కినది నమోదు కాలేదు. ఫారమ్ ఇంకా సిద్ధం కాలేదు — కొద్దిసేపు ఆగి మళ్లీ నొక్కండి." : "That tap did not count — the form is not ready yet. Wait a moment, then tap again."}</span>
    </p>
  );
}

/* ---------------- Main Wizard Component ---------------- */
type RegistrationSearchParams = ReturnType<typeof useSearchParams>;

function RegistrationQuery({ onChange }: { onChange: (params: RegistrationSearchParams) => void }) {
  const params = useSearchParams();
  useEffect(() => onChange(params), [onChange, params]);
  return null;
}

function Wizard({ params }: { params: RegistrationSearchParams | undefined }) {
  const { lang } = useLang();
  const te = lang === "te";
  const T = <V,>(a: V, b: V): V => (te ? a : b);
  // Quick Registration vs Detailed Registration mode
  const [regMode, setRegMode] = useState<"quick" | "full">("quick");
  const [step, setStep] = useState(1);
  const [f, setF] = useState<Record<string, any>>(DEFAULT_FORM);
  const [mtOther, setMtOther] = useState(false);
  const [errs, setErrs] = useState<SummaryEntry[]>([]);
  const errSummaryRef = useRef<HTMLDivElement | null>(null);
  const errListRef = useRef<HTMLDivElement | null>(null);
  const [errListScrolls, setErrListScrolls] = useState(false);

  /**
   * Move the member to the field a summary line names.
   *
   * The summary used to be a wall of plain text: an alert of 15 lines, taller than the
   * viewport at 390, with nothing to click and nothing to tab to except the whole form.
   * Each line is now an anchor whose href is the field's id, and activating it moves
   * focus to the control itself rather than only scrolling to it.
   *
   * The control is found through the wiring the form already has: every field with an
   * error points its aria-describedby at its own error element, and that element carries
   * the same string the summary shows. So the line and the field cannot drift apart, and
   * no second wording is introduced.
   */
  const focusFieldFromSummary = (entry: SummaryEntry) => {
    focusSummaryLine(document, entry, scrollTop);
  };
  const errFor = (field: string) => errs.find((entry) => entry.field === field)?.message;
  // Does the capped list actually overflow? The bottom fade is drawn only when it does, so a
  // short list never pretends there is more below it.
  useEffect(() => {
    const el = errListRef.current;
    if (!el) return;
    setErrListScrolls(el.scrollHeight > el.clientHeight + 1);
  }, [errs.length]);
  useEffect(() => {
    if (!errs.length) return;
    // Land on the problem. A member who submits from the bottom of a ~5,000px form
    // must not be left there while the messages appear off-screen, and a screen
    // reader user must hear that the submit failed at all.
    errSummaryRef.current?.focus();
  }, [errs]);
  const [shake, setShake] = useState(false);
  const [busy, setBusy] = useState(false);
  const [submitProgress, setSubmitProgress] = useState(0);
  const submitLockRef = useRef(false);
  /**
   * Whether this page's handlers are attached yet. Server HTML renders it false, so the
   * first paint can say so (see NotReadyHint) instead of showing a gold CTA that answers
   * nothing; the effect below flips it in the same breath as the guard flag.
   */
  const [formReady, setFormReady] = useState(false);
  /**
   * A tap the guard had to cancel gets its answer read at human speed, not at hydration
   * speed. Without this the sentence vanished the instant the page became interactive -
   * which, on the phone this happens on, can be a second after the tap. Held for six
   * seconds and cleared the moment the member does anything with the live form.
   */
  const [hintHeld, setHintHeld] = useState(false);

  /**
   * The server HTML carries a guard that swallows submit until this runs (page.tsx):
   * before hydration Enter must do nothing, or the browser does a native GET of
   * /register and throws away everything the member typed. This effect is what makes
   * the form live, so it must not move behind a condition, a timer or a transition.
   */
  useEffect(() => {
    if ((window as any).__mvRegisterTapped) {
      setHintHeld(true);
      window.setTimeout(() => setHintHeld(false), 6000);
    }
    setFormReady(true);
    (window as any).__mvRegisterFormReady = true;
    return () => { setFormReady(false); (window as any).__mvRegisterFormReady = false; };
  }, []);

  /**
   * Adopt what was typed before the page was interactive.
   *
   * Hydration alone does not touch a controlled field, which is why the value is still in
   * the DOM when the effect above runs. The value disappears on the NEXT commit - the one
   * that flips formReady and re-renders every controlled input from React's empty state.
   * So this effect keys on formReady: it runs after that commit, when the field really is
   * empty, and its dispatch is a genuine change React can see. Attempted the other way
   * round - restoring inside the mount effect, before the flip - the DOM still held the
   * typed value, React's change tracker saw no change, onChange never fired, and the flip
   * then wiped it: measured, the value came back empty and nothing was logged as restored.
   *
   * The recorder is the same server-HTML script that guards the submit, so it exists
   * before any client code does. Values are put back through React's own handlers - the
   * native value setter, then input and change - so state and the DOM agree afterwards.
   * A checkbox or radio is restored by clicking it, the only path that both flips the
   * control and reaches React. A file input cannot be restored and is skipped.
   */
  useEffect(() => {
    if (!formReady) return;
    const snapshot = (window as any).__mvPreHydrationInputs as Record<string, { v: string; c: boolean }> | undefined;
    // Order matters, and reversing these two lines reintroduces the bug this fixes: the
    // recorder listens on input and change at document level, so if the global is deleted
    // first, any keystroke landing in between calls record(), which assigns into undefined
    // and throws "Cannot set properties of undefined (setting 'quick-religion')" - once per
    // field name, on every field, in both languages, at every width. Stop the listeners
    // first, then delete the snapshot.
    const stopRecorder = (window as any).__mvPreHydrationStop;
    if (typeof stopRecorder === "function") stopRecorder();
    delete (window as any).__mvPreHydrationInputs;
    const formEl = document.querySelector<HTMLFormElement>('form[aria-labelledby="register-heading"]');
    if (!snapshot || !formEl) return;
    Object.keys(snapshot).forEach((key) => {
      const saved = snapshot[key];
      const found = formEl.elements.namedItem(key);
      const el = (found instanceof HTMLElement ? found : null) as
        | HTMLInputElement
        | HTMLSelectElement
        | HTMLTextAreaElement
        | null;
      if (!el || typeof el.value !== "string") return;
      if (el instanceof HTMLInputElement && el.type === "file") return;
      if (el instanceof HTMLInputElement && (el.type === "checkbox" || el.type === "radio")) {
        if (el.checked !== saved.c) el.click();
        return;
      }
      if (el.value === saved.v) return;
      const proto = el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto, "value")?.set?.call(el, saved.v);
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
    });
  }, [formReady]);
  const registrationKeyRef = useRef("");
  const [draftFound, setDraftFound] = useState(false);
  // The save effect decides whether to run when it is scheduled, but the write happens 700ms
  // later with the values captured then. On a slow renderer that delay is long enough for the
  // draft read to land in between, so a scheduled write can fire with draftFound still false
  // and store the empty form over the member's saved answers before they even answer the
  // banner. The decision therefore has to be repeated when the write actually fires: these
  // refs are the live values, and the timer checks them again.
  const draftFoundRef = useRef(false);
  // Held closed while a resumed draft is being applied, so autosave cannot write the
  // pre-resume form and step over the answers the member just resumed.
  const resumeGuardRef = useRef(false);
  const [savedAt, setSavedAt] = useState<string>("");
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [photoPreview, setPhotoPreview] = useState("");
  const [photoSelected, setPhotoSelected] = useState(false);
  const [photoErrorCode, setPhotoErrorCode] = useState<ProfilePhotoError["code"] | null>(null);
  const photoInfo = photoSelected ? T(
    "ఫోటో ఎంపికైంది; ఇంకా ఆమోదించబడలేదు. పంపినప్పుడు నాణ్యతతో పాటు ఒక ముఖం కనిపిస్తుందో తనిఖీ చేస్తాం. సరైన ముఖాన్ని కూడా గుర్తించకపోవచ్చు; సిబ్బంది రివ్యూ ఇంకా అవసరం.",
    "Selected, not approved. On submission, the server checks image quality and requires one detectable face. Detection can miss a valid portrait; staff review is still required.",
  ) : "";
  const photoError = photoErrorCode ? profilePhotoErrorMessage(photoErrorCode, te) : "";
  const [photoPreparing, setPhotoPreparing] = useState(false);
  // A photo the server rejected, shown on the photo card rather than only in the
  // page banner. Cleared the moment a new photo is chosen.
  const [photoServerError, setPhotoServerError] = useState("");
  /**
   * Why the server refused the photo, not only what it said.
   *
   * A photo the member can fix (blurry, two faces, a screenshot) and a check that could
   * not run at all look the same in the message, and they need opposite controls: the
   * first wants another photo, the second wants the same form sent again. Measured on a
   * 503 FACE_CHECK_UNAVAILABLE, the panel offered only "choose another photo" under a
   * sentence saying the photo was not the problem - a member doing the obvious thing
   * replaced a photo that was fine and got the same failure.
   */
  const [photoServerReason, setPhotoServerReason] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [refLocked, setRefLocked] = useState("");
  const [passkeyPw, setPasskeyPw] = useState("");
  const [passkeyBusy, setPasskeyBusy] = useState(false);
  const [passkeyFeedback, setPasskeyFeedback] = useState<"" | "unconfirmed" | "confirmed">("");
  const passkeyLock = useRef(false);
  const passkeyActive = useRef(true);
  const passkeyController = useRef<AbortController | null>(null);
  useEffect(() => { passkeyActive.current = true; return () => { passkeyActive.current = false; passkeyController.current?.abort(); }; }, []);
  const [passkeyStatus, setPasskeyStatus] = useState<"checking" | "available" | "unavailable" | "error">("checking");
  useEffect(() => {
    let active = true;
    fetchAuthCapabilities().then(response => {
      if (!active) return;
      const supported = response.ok ? response.data?.passkeys_configured : undefined;
      setPasskeyStatus(supported === true ? "available" : supported === false ? "unavailable" : "error");
    }).catch(() => { if (active) setPasskeyStatus("error"); });
    return () => { active = false; };
  }, []);
  const [refInvite, setRefInvite] = useState("");
  const [refInfo, setRefInfo] = useState<RegistrationReferral | null>(null);
  const [referralState, setReferralState] = useState<"checking" | "valid" | "invalid" | "unconfirmed">("checking");
  const referralController = useRef<AbortController | null>(null);
  const referralEpoch = useRef(0);
  const referralActive = useRef(true);
  useEffect(() => {
    referralActive.current = true;
    return () => { referralActive.current = false; referralEpoch.current += 1; referralController.current?.abort(); };
  }, []);
  const checkRegistrationReferral = useCallback(async (code: string, kind: "click" | "validate", invite = "") => {
    const epoch = ++referralEpoch.current;
    referralController.current?.abort();
    setRefInfo(null);
    if (!/^[A-Z0-9_-]{1,80}$/.test(code)) { setReferralState("unconfirmed"); return; }
    setReferralState("checking");
    const controller = new AbortController();
    referralController.current = controller;
    const timeout = window.setTimeout(() => {
      controller.abort();
      if (referralActive.current && epoch === referralEpoch.current) setReferralState("unconfirmed");
    }, 20_000);
    try {
      const path = kind === "click"
        ? `/api/referral/click/${encodeURIComponent(code)}?source=register_direct${invite ? `&inv=${encodeURIComponent(invite)}` : ""}`
        : `/api/referral/validate/${encodeURIComponent(code)}`;
      const response = await fetch(path, { method: kind === "click" ? "POST" : "GET", signal: controller.signal });
      const data: unknown = await readApiJson(response);
      if (!referralActive.current || epoch !== referralEpoch.current || controller.signal.aborted) return;
      const checked = registrationReferralCheck(response.status, data, code, kind);
      setRefInfo(checked.state === "valid" ? checked.info : null);
      setReferralState(checked.state);
    } catch {
      if (referralActive.current && epoch === referralEpoch.current) setReferralState("unconfirmed");
    } finally {
      window.clearTimeout(timeout);
      if (referralController.current === controller) referralController.current = null;
    }
  }, []);
  const [result, setResult] = useState<any>(null);
  const [emailCode, setEmailCode] = useState("");
  const [emailVerifyBusy, setEmailVerifyBusy] = useState(false);
  const [emailVerifyFeedback, setEmailVerifyFeedback] = useState<"" | "invalid" | "unconfirmed" | "verified">("");
  const [emailVerified, setEmailVerified] = useState(false);
  const emailVerifyLock = useRef(false);
  const emailVerifyEpoch = useRef(0);
  const emailVerifyActive = useRef(true);
  const emailVerifyController = useRef<AbortController | null>(null);
  useEffect(() => {
    emailVerifyActive.current = true;
    return () => { emailVerifyActive.current = false; emailVerifyEpoch.current += 1; emailVerifyController.current?.abort(); };
  }, []);
  const verifyRegistrationEmail = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (emailVerifyLock.current || emailResendLock.current || emailVerified || !result) return;
    const code = emailCode.trim();
    if (!/^\d{8}$/.test(code)) { setEmailVerifyFeedback("invalid"); return; }
    const epoch = ++emailVerifyEpoch.current;
    emailVerifyLock.current = true;
    setEmailVerifyBusy(true);
    setEmailVerifyFeedback("");
    const controller = new AbortController();
    emailVerifyController.current = controller;
    const timeout = window.setTimeout(() => controller.abort(), 20_000);
    try {
      const response = await fetch("/api/auth/verify-email", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tsap_id: result.tsap_id || result.user_id, code }), signal: controller.signal,
      });
      const reply = await readApiJson(response);
      if (emailVerifyEpoch.current !== epoch) return;
      if (!confirmedEmailVerification(response.status, reply)) {
        setEmailVerifyFeedback("unconfirmed"); return;
      }
      setEmailVerified(true);
      setEmailCode("");
      setEmailVerifyFeedback("verified");
    } catch {
      if (emailVerifyEpoch.current === epoch) setEmailVerifyFeedback("unconfirmed");
    } finally {
      window.clearTimeout(timeout);
      if (emailVerifyController.current === controller) emailVerifyController.current = null;
      emailVerifyLock.current = false;
      if (emailVerifyActive.current) setEmailVerifyBusy(false);
    }
  };
  const [emailResendPassword, setEmailResendPassword] = useState("");
  const [emailResendBusy, setEmailResendBusy] = useState(false);
  const [emailResendFeedback, setEmailResendFeedback] = useState<"" | "password" | "unconfirmed" | "sent">("");
  const emailResendLock = useRef(false);
  const emailResendActive = useRef(true);
  const emailResendController = useRef<AbortController | null>(null);
  useEffect(() => {
    emailResendActive.current = true;
    return () => { emailResendActive.current = false; emailResendController.current?.abort(); };
  }, []);
  const resendRegistrationEmail = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (emailResendLock.current || emailVerifyLock.current || emailVerified || !result) return;
    if (!emailResendPassword) { setEmailResendFeedback("password"); return; }
    emailResendLock.current = true;
    setEmailResendBusy(true);
    setEmailResendFeedback("");
    const controller = new AbortController();
    emailResendController.current = controller;
    const timeout = window.setTimeout(() => controller.abort(), 20_000);
    try {
      const response = await fetch("/api/auth/send-verify-email", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tsap_id: result.tsap_id || result.user_id, password: emailResendPassword }), signal: controller.signal,
      });
      const reply = await readApiJson(response);
      if (!emailResendActive.current || controller.signal.aborted) return;
      const confirmed = confirmedEmailResend(response.status, reply);
      if (!confirmed) { setEmailResendFeedback("unconfirmed"); return; }
      emailVerifyEpoch.current += 1;
      setEmailCode("");
      setEmailVerifyFeedback(confirmed === "verified" ? "verified" : "");
      if (confirmed === "verified") setEmailVerified(true);
      else setEmailResendFeedback("sent");
    } catch {
      if (emailResendActive.current) setEmailResendFeedback("unconfirmed");
    } finally {
      window.clearTimeout(timeout);
      if (emailResendController.current === controller) emailResendController.current = null;
      emailResendLock.current = false;
      if (emailResendActive.current) { setEmailResendBusy(false); setEmailResendPassword(""); }
    }
  };
  const registrationCompleteRef = useRef(false);
  const topRef = useRef<HTMLDivElement>(null);

  const [casteOpts, setCasteOpts] = useState<string[]>([]);
  const [casteLoading, setCasteLoading] = useState(false);
  const [casteListOffline, setCasteListOffline] = useState(false);
  const [subcasteOpts, setSubcasteOpts] = useState<string[]>([]);
  const [subcasteLoading, setSubcasteLoading] = useState(false);
  const [subcasteListOffline, setSubcasteListOffline] = useState(false);

  const community = communityCopy(String(f.religion || ""), te);
  const derivedGender = derivedGenderFor(String(f.registrant || ""));

  const set = (k: string, v: any) => {
    setF((prev) => ({ ...prev, [k]: v }));
    setErrs([]);
  };

  /**
   * Switching to Groom clears any "Housewife / గృహిణి" career entry, because
   * that label describes a woman's work and can never belong to a groom profile.
   */
  const setGender = (value: string) => {
    setF((prev) => {
      const next: Record<string, unknown> = { ...prev, gender: value, gender_source: "chosen" };
      if (isGroomGender(value)) {
        if (isHomemakerOccupation(prev.job)) next.job = "";
        if (isHomemakerOccupation(prev.work_type)) next.work_type = "";
      }
      return next;
    });
    setErrs([]);
  };

  /**
   * The registrant answer only drives labels and, where the relationship
   * implies it, the profile gender. It never reaches the submitted payload.
   */
  const setRegistrant = (value: string) => {
    const option = REGISTRANT_OPTIONS.find((item) => item.v === value);
    setF((prev) => {
      const next: Record<string, any> = { ...prev, registrant: value };
      // Only the answers the backend can express are stored: Self, and Parents
      // for a son or daughter. Brother, sister and relative stay unset rather
      // than being forced into a value that means something else.
      next.profile_for = value === "self" ? "Self" : value === "son" || value === "daughter" ? "Parents" : "";
      if (option?.gender) {
        next.gender = option.gender;
        next.gender_source = "derived";
        if (isGroomGender(option.gender)) {
          if (isHomemakerOccupation(prev.job)) next.job = "";
          if (isHomemakerOccupation(prev.work_type)) next.work_type = "";
        }
      } else if (prev.gender_source === "derived") {
        // The answer no longer implies a gender, so the value it derived must go.
        // Leaving it behind pressed the Bride/Groom control the member never chose.
        next.gender = "";
        next.gender_source = "";
      }
      return next;
    });
    setErrs([]);
  };

  useEffect(() => {
    if (!photoFile) {
      setPhotoPreview("");
      return;
    }
    const previewUrl = URL.createObjectURL(photoFile);
    setPhotoPreview(previewUrl);
    return () => URL.revokeObjectURL(previewUrl);
  }, [photoFile]);

  const selectProfilePhoto = async (file?: File) => {
    if (!file) return;
    setPhotoPreparing(true);
    setPhotoServerError("");
    setPhotoServerReason("");
    setPhotoErrorCode(null);
    setPhotoSelected(false);
    setPhotoFile(null);
    try {
      const prepared = await prepareProfilePhoto(file);
      setPhotoFile(prepared);
      setPhotoSelected(true);
      setErrs((current) => current.filter((entry) => !/(add a clear profile photo|profile photo is required|photo is still being prepared|ప్రొఫైల్ ఫోటోను జోడించండి|ఫోటో సిద్ధమవుతోంది)/i.test(entry.message)));
    } catch (error) {
      const code = error instanceof ProfilePhotoError ? error.code : "encode";
      setPhotoErrorCode(code);
    } finally {
      setPhotoPreparing(false);
    }
  };

  const setReligion = (religion: string) => {
    setF((prev) => ({
      ...prev,
      religion,
      caste: "",
      caste_custom: "",
      sub_caste: "",
      sub_caste_custom: "",
    }));
    setErrs([]);
  };

  const setCaste = (caste: string) => {
    setF((prev) => ({
      ...prev,
      caste,
      caste_custom: caste === "Other / self-described" ? prev.caste_custom : "",
      sub_caste: "",
      sub_caste_custom: "",
    }));
    setErrs([]);
  };

  const setSubcaste = (sub_caste: string) => {
    setF((prev) => ({
      ...prev,
      sub_caste,
      sub_caste_custom: sub_caste === "Other / self-described" ? prev.sub_caste_custom : "",
    }));
    setErrs([]);
  };

  useEffect(() => {
    const religion = String(f.religion || "");
    let live = true;
    if (!religion) {
      setCasteOpts([]);
      setCasteLoading(false);
      setCasteListOffline(false);
      return () => { live = false; };
    }

    const local = COMMUNITIES_BY_RELIGION[religion] || [];
    setCasteOpts(sortUniqueOptions([...local, OTHER_COMMUNITY_OPTION]));
    setCasteLoading(true);
    setCasteListOffline(false);
    fetch(`/api/meta/castes?religion=${encodeURIComponent(religion)}`)
      .then((r) => {
        if (!r.ok) throw new Error("Community list request failed");
        return readApiJson(r);
      })
      .then((d) => {
        if (!live) return;
        if (!d?.success || !Array.isArray(d.castes)) throw new Error("Invalid community list response");
        const apiOptions = (d.castes as unknown[])
          .map((value) => String(value || "").trim())
          .filter(Boolean);
        setCasteOpts(sortUniqueOptions([...apiOptions, ...local, OTHER_COMMUNITY_OPTION]));
        setCasteLoading(false);
      })
      .catch(() => {
        if (!live) return;
        setCasteOpts(sortUniqueOptions([...local, OTHER_COMMUNITY_OPTION]));
        setCasteListOffline(true);
        setCasteLoading(false);
      });

    return () => { live = false; };
  }, [f.religion]);

  useEffect(() => {
    const religion = String(f.religion || "");
    const caste = String(f.caste || "");
    let live = true;
    if (!religion || !caste || caste === "Other / self-described") {
      setSubcasteOpts([]);
      setSubcasteLoading(false);
      setSubcasteListOffline(false);
      return () => { live = false; };
    }

    const local = religion === "Hindu" ? (CASTE_SUBCASTES[caste] || []) : [];
    const withSelfDescription = (values: string[]) =>
      sortUniqueOptions([...values, OTHER_COMMUNITY_OPTION]);
    setSubcasteOpts(withSelfDescription(local));
    setSubcasteLoading(true);
    setSubcasteListOffline(false);

    fetch(`/api/meta/subcastes?religion=${encodeURIComponent(religion)}&caste=${encodeURIComponent(caste)}`)
      .then((response) => {
        if (!response.ok) throw new Error("Sub-community request failed");
        return readApiJson(response);
      })
      .then((data) => {
        if (!live) return;
        if (!data?.success || !Array.isArray(data.subcastes)) throw new Error("Invalid sub-community list response");
        setSubcasteOpts(withSelfDescription([...data.subcastes, ...local]));
        setSubcasteLoading(false);
      })
      .catch(() => {
        if (!live) return;
        setSubcasteOpts(withSelfDescription(local));
        setSubcasteListOffline(true);
        setSubcasteLoading(false);
      });

    return () => { live = false; };
  }, [f.religion, f.caste]);

  // Referral param sync & locking
  useEffect(() => {
    if (params === undefined) return; // Wait for the URL before consulting stored attribution.
    let ref = (params?.get("ref") || "").trim().toUpperCase();
    try {
      if (!ref) ref = (localStorage.getItem("tsap_ref_from_link") || localStorage.getItem("shubhalagnam_ref_from_link") || "").trim().toUpperCase();
      else {
        localStorage.setItem("tsap_ref_from_link", ref);
        localStorage.setItem("shubhalagnam_ref_from_link", ref);
      }
    } catch {
      /* ignore */
    }
    // Per-person invite token from /r/<code>?inv=TOKEN — kept with the code so
    // the referrer can see which of their people actually joined.
    let inv = (params?.get("inv") || "").trim().toUpperCase();
    try {
      if (inv) sessionStorage.setItem("tsap_ref_invite", inv);
      else inv = sessionStorage.getItem("tsap_ref_invite") || "";
    } catch {
      /* ignore */
    }
    if (inv) setRefInvite(inv);
    if (!ref) return;
    setRefLocked(ref);
    setF((prev) => ({ ...prev, referral_code: ref }));
    let recordClick = false;
    try {
      recordClick = !sessionStorage.getItem("tsap_click_fired");
      if (recordClick) sessionStorage.setItem("tsap_click_fired", "1");
    } catch { /* Storage is optional. Read-only validation avoids duplicate analytics. */ }
    void checkRegistrationReferral(ref, recordClick ? "click" : "validate", inv);
  }, [params, checkRegistrationReferral]);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(DRAFT_KEY);
      if (!raw) return;
      const d = JSON.parse(raw);
      if (d?.data && (d.data.full_name || d.data.phone)) {
        draftFoundRef.current = true;
        setDraftFound(true);
        setSavedAt(d.savedAt || "");
      }
    } catch {
      /* ignore */
    }
  }, []);

  const resumeDraft = () => {
    try {
      const d = JSON.parse(localStorage.getItem(DRAFT_KEY) || "{}");
      const draftData = d.data && typeof d.data === "object" ? d.data : {};
      const draftNeverMarried = isNeverMarriedStatus(draftData.marital_status);
      resumeGuardRef.current = true;
      draftFoundRef.current = false;
      setF({
        ...DEFAULT_FORM,
        ...draftData,
        religion: RELIGIONS.includes(draftData.religion) ? draftData.religion : "",
        marital_status: draftNeverMarried ? "Pelli Kaledu" : draftData.marital_status || "",
        children: draftNeverMarried ? "" : draftData.children || "",
        password: "",
        consent_confirmed: false,
        photo_consent_confirmed: false,
      });
      setStep(Math.min(5, Math.max(1, d.step || 1)));
      setDraftFound(false);
    } catch {
      /* ignore */
    }
  };

  const clearDraft = () => {
    localStorage.removeItem(DRAFT_KEY);
    try { sessionStorage.removeItem("shubhalagnam_registration_request_v1"); } catch { /* ignore */ }
    registrationKeyRef.current = "";
    draftFoundRef.current = false;
    setDraftFound(false);
    setF({ ...DEFAULT_FORM, referral_code: refLocked });
    setPhotoFile(null);
    setPhotoSelected(false);
    setPhotoErrorCode(null);
  };

  /**
   * The one place a draft is serialised, so the debounce and the teardown flush below
   * cannot drift. Password and both consent flags are stripped here and nowhere else:
   * the flush must not widen what is stored, only when it is stored.
   */
  const draftRecord = useCallback((data: Record<string, any>, stepNumber: number, now: string) => ({
    data: { ...data, password: "", consent_confirmed: false, photo_consent_confirmed: false },
    step: stepNumber,
    savedAt: now,
  }), []);

  useEffect(() => {
    // Do not overwrite an existing draft while its owner decides whether to resume it,
    // and not while the resumed form and step are still on their way into state.
    if (result || draftFound || resumeGuardRef.current) return;
    const t = setTimeout(() => {
      // Re-check at fire time: the guard above was evaluated when this was scheduled, and
      // that is exactly the window a slow renderer stretches.
      if (registrationCompleteRef.current || draftFoundRef.current || resumeGuardRef.current) return;
      try {
        const now = new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
        localStorage.setItem(DRAFT_KEY, JSON.stringify(draftRecord(f, step, now)));
        setSavedAt(now);
      } catch {
        /* ignore */
      }
    }, 700);
    return () => clearTimeout(t);
  }, [f, step, result, draftFound, draftRecord]);

  /**
   * THE LAST 700MS OF TYPING USED TO DIE WITH THE PAGE.
   *
   * The debounce above is the right shape while the member is typing and the wrong shape
   * when the page is torn down: close the tab, take a call, let the phone reclaim a
   * backgrounded browser, and the quiet period never elapses - so the last edit never
   * reaches storage. The same window bites the other way: clear a field and reload inside
   * it and the OLD value is what Resume offers back, because the clear was never written.
   *
   * So the same record is written once more when the document is going away: pagehide for
   * a close, reload or navigation, and visibilitychange when the page is hidden, which is
   * the only teardown signal a phone reliably gives before it reclaims a background tab.
   *
   * Deliberately not beforeunload: that is the one of these that can raise a dialog, and a
   * confirm() on a registration form is worse than the draft it would save.
   *
   * The guards are the debounce's guards, evaluated at flush time: nothing is written over
   * a draft its owner is still deciding about, over a resumed form still landing, or after
   * the registration has already succeeded. The payload is the debounce's payload - same
   * keys, same stripped password and consent - so this changes when a draft is written,
   * never what is written.
   */
  useEffect(() => {
    const flush = () => {
      if (registrationCompleteRef.current || draftFoundRef.current || resumeGuardRef.current || result) return;
      try {
        const now = new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
        localStorage.setItem(DRAFT_KEY, JSON.stringify(draftRecord(f, step, now)));
      } catch {
        /* a browser with storage closed is already handled by the debounce's fallback */
      }
    };
    const onHidden = () => { if (document.visibilityState === "hidden") flush(); };
    window.addEventListener("pagehide", flush);
    document.addEventListener("visibilitychange", onHidden);
    return () => {
      window.removeEventListener("pagehide", flush);
      document.removeEventListener("visibilitychange", onHidden);
    };
  }, [f, step, result, draftRecord]);

  useEffect(() => {
    // Runs after the commit that carries the resumed draft, so autosave may take over again
    // from here with the resumed form and step. It is declared after the autosave effect on
    // purpose: in that commit autosave has already returned early, and the stored draft is
    // left exactly as the member saved it.
    if (resumeGuardRef.current && !draftFound) resumeGuardRef.current = false;
  }, [f, step, draftFound]);

  useEffect(() => {
    const age = ageFromDob(f.dob);
    const nextAge = age === null ? "" : String(age);
    setF((prev) => prev.age === nextAge ? prev : ({ ...prev, age: nextAge }));
  }, [f.dob]);

  useEffect(() => {
    if (f.religion === "Hindu" && f.star && !f.rasi && NAK_TO_RASI[f.star]) setF((prev) => ({ ...prev, rasi: NAK_TO_RASI[f.star] }));
  }, [f.religion, f.star, f.rasi]);

  const scrollTop = () => topRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });

  const validateQuick = (): SummaryEntry[] => {
    const e: SummaryEntry[] = [];
    if (!f.gender) e.push(summaryEntry("gender", T("వధువు / వరుడు ఎంచుకోండి", "Select Bride / Groom")));
    const nameError = registrationNameError(f.full_name, te);
    if (nameError) e.push(summaryEntry("full_name", nameError));
    if (!f.dob) e.push(summaryEntry("dob", T("పుట్టిన తేదీ ఎంచుకోండి", "Select date of birth")));
    else if ((ageFromDob(f.dob) ?? 0) < (f.gender === "Groom" ? 21 : 18)) e.push(summaryEntry("dob", T("చట్టబద్ధమైన కనీస వయస్సు నెరవేరే సరైన పుట్టిన తేదీ ఇవ్వండి", "Enter a DOB meeting the minimum legal age (21 for Groom, 18 for Bride)")));
    if (!f.religion) e.push(summaryEntry("religion", T("మతం ఎంచుకోండి", "Select religion")));
    if (!f.caste) e.push(summaryEntry("caste", T(`${community.noun} ఎంచుకోండి`, "Select caste / community")));
    if (f.caste === "Other / self-described" && !String(f.caste_custom || "").trim()) e.push(summaryEntry("caste_custom", T(`మీ ${community.noun} పేరు నమోదు చేయండి`, "Enter your community name")));
    if (f.sub_caste === "Other / self-described" && !String(f.sub_caste_custom || "").trim()) e.push(summaryEntry("sub_caste_custom", T("మీ ఉపకులం / ఉపసమాజం పేరు నమోదు చేయండి", "Enter your subgroup name")));
    // The review gate requires these five, so the quick form asks for them here rather
    // than letting the member discover the wall after the account exists.
    if (!f.height) e.push(summaryEntry("height", T("ఎత్తు ఎంచుకోండి", "Select your height")));
    if (!f.marital_status) e.push(summaryEntry("marital_status", T("వైవాహిక స్థితి ఎంచుకోండి", "Select marital status")));
    if (!String(f.family_type || "").trim()) e.push(summaryEntry("family_type", T("కుటుంబ రకం ఎంచుకోండి", "Select family type")));
    if (!String(f.about_myself || "").trim()) e.push(summaryEntry("about_myself", T("మీ గురించి 2-3 వాక్యాలు రాయండి", "Write two or three lines about you")));
    if (!String(f.expectations || "").trim()) e.push(summaryEntry("expectations", T("మీరు ఏం కోరుకుంటున్నారో రాయండి", "Say what you are looking for")));
    if (!f.state) e.push(summaryEntry("state", T("రాష్ట్రం / ప్రాంతం ఎంచుకోండి", "Select state / region")));
    if (!f.district) e.push(summaryEntry("district", T("జిల్లా / నగరం ఎంచుకోండి", "Select district / city")));
    if (!/^\d{10}$/.test(String(f.phone))) e.push(summaryEntry("phone", T("10 అంకెల ఫోన్ నంబర్ ఇవ్వండి", "Enter a 10-digit mobile number")));
    if (String(f.password || "").length < 8) e.push(summaryEntry("password", T("పాస్‌వర్డ్ కనీసం 8 అక్షరాలు ఉండాలి", "Password must contain at least 8 characters")));
    if (!photoFile) e.push(summaryEntry("photo", T("కొనసాగించే ముందు స్పష్టమైన ప్రొఫైల్ ఫోటోను జోడించండి", "Add a clear profile photo before continuing")));
    // Permission is needed for a photo that exists. Asking a member who has not attached
    // one yet to confirm permission to upload it is a question about nothing, and it is a
    // second error stacked on the one that matters (no photo).
    if (photoFile && !f.photo_consent_confirmed) e.push(summaryEntry("photo_consent", T("ఈ ఫోటోను అప్‌లోడ్ చేయడానికి అనుమతి ఉన్నట్లు నిర్ధారించండి", "Confirm you have permission to upload this photo")));
    if (photoPreparing) e.push(summaryEntry("photo", T("ఫోటో సిద్ధమవుతోంది — పూర్తయ్యే వరకు వేచి ఉండండి", "Your photo is still being prepared; please wait")));
    return e;
  };

  const validateStep = (s: number): SummaryEntry[] => {
    const e: SummaryEntry[] = [];
    if (s === 1) {
      if (!f.gender) e.push(summaryEntry("gender", T("వధువు / వరుడు ఎంచుకోండి", "Select Bride / Groom")));
      const nameError = registrationNameError(f.full_name, te);
    if (nameError) e.push(summaryEntry("full_name", nameError));
      if (!f.dob) e.push(summaryEntry("dob", T("పుట్టిన తేదీ ఎంచుకోండి", "Select date of birth")));
      else if ((ageFromDob(f.dob) ?? 0) < (f.gender === "Groom" ? 21 : 18)) e.push(summaryEntry("dob", T("చట్టబద్ధమైన కనీస వయస్సు నెరవేరే సరైన పుట్టిన తేదీ ఇవ్వండి", "Enter a DOB meeting the minimum legal age (21 for Groom, 18 for Bride)")));
      if (!f.height) e.push(summaryEntry("height", T("ఎత్తు ఎంచుకోండి", "Select your height")));
      if (!f.marital_status) e.push(summaryEntry("marital_status", T("వైవాహిక స్టేటస్ ఎంచుకోండి", "Select marital status")));
      if (!f.religion) e.push(summaryEntry("religion", T("మతం ఎంచుకోండి", "Select religion")));
      if (f.marital_status && !isNeverMarriedStatus(f.marital_status) && !f.children) {
        e.push(summaryEntry("children", T("పిల్లల సంఖ్య ఎంచుకోండి", "Select the number of children")));
      }
    }
    if (s === 2) {
      if (!f.religion) e.push(summaryEntry("religion", T("మతం ఎంచుకోండి", "Select religion")));
      if (!f.caste) e.push(summaryEntry("caste", T(`${community.noun} ఎంచుకోండి`, "Select caste / community")));
      if (f.caste === "Other / self-described" && !String(f.caste_custom || "").trim()) e.push(summaryEntry("caste_custom", T(`మీ ${community.noun} పేరు నమోదు చేయండి`, "Enter your community name")));
      if (f.sub_caste === "Other / self-described" && !String(f.sub_caste_custom || "").trim()) e.push(summaryEntry("sub_caste_custom", T("మీ ఉపకులం / ఉపసమాజం పేరు నమోదు చేయండి", "Enter your subgroup name")));
    }
    if (s === 3) {
      if (!f.work_type) e.push(summaryEntry("work_type", T("వృత్తి / ఉద్యోగ రంగం ఎంచుకోండి", "Select Work Sector")));
      if (!f.education) e.push(summaryEntry("education", T("విద్యార్హత ఎంచుకోండి", "Select education")));
      if (!f.job) e.push(summaryEntry("job", T("ఉద్యోగం / హోదా ఎంచుకోండి", "Select occupation")));
      if (!f.salary) e.push(summaryEntry("salary", T("వార్షిక వేతనం ఎంచుకోండి", "Select annual salary range")));
      // "Housewife / గృహిణి" describes a woman's work — never valid on a Groom.
      if (isGroomGender(f.gender) && (isHomemakerOccupation(f.job) || isHomemakerOccupation(f.work_type))) {
        e.push(summaryEntry("job", T(`వరుడి ప్రొఫైల్‌కు ‘${HOMEMAKER_LABEL.te}’ ఎంపిక వర్తించదు; ఈ వ్యక్తికి సరిపోయే ఉద్యోగం ఎంచుకోండి.`, `‘${HOMEMAKER_LABEL.en}’ does not apply to a Groom profile — choose the work that describes this person.`)));
      }
    }
    if (s === 4) {
      if (!f.state) e.push(summaryEntry("state", T("రాష్ట్రం / ప్రాంతం ఎంచుకోండి", "Select state")));
      if (!f.district) e.push(summaryEntry("district", T("జిల్లా / దేశం ఎంచుకోండి", "Select district / location")));
      if (!/^\d{10}$/.test(String(f.phone))) e.push(summaryEntry("phone", T("10 అంకెల ఫోన్ నంబర్ ఇవ్వండి", "Enter a 10-digit mobile number")));
      if (String(f.password || "").length < 8) e.push(summaryEntry("password", T("పాస్‌వర్డ్ కనీసం 8 అక్షరాలు ఉండాలి", "Password must contain at least 8 characters")));
    }
    if (s === 5) {
      if (!photoFile) e.push(summaryEntry("photo", T("నమోదుకు ముందు తప్పనిసరిగా స్పష్టమైన ప్రొఫైల్ ఫోటోను జోడించండి", "A clear profile photo is required before registration")));
      // Permission is needed for a photo that exists. Asking a member who has not attached
    // one yet to confirm permission to upload it is a question about nothing, and it is a
    // second error stacked on the one that matters (no photo).
    if (photoFile && !f.photo_consent_confirmed) e.push(summaryEntry("photo_consent", T("ఈ ఫోటోను అప్‌లోడ్ చేయడానికి అనుమతి ఉన్నట్లు నిర్ధారించండి", "Confirm you have permission to upload this photo")));
      if (photoPreparing) e.push(summaryEntry("photo", T("ఫోటో సిద్ధమవుతోంది — పూర్తయ్యే వరకు వేచి ఉండండి", "Your photo is still being prepared; please wait")));
      const about = String(f.about_myself || "").trim();
      if (about && about.length < 50) e.push(summaryEntry("about_myself", T("నా గురించి కనీసం 50 అక్షరాలు రాయండి", "If you add an About section, enter at least 50 characters")));
      if (about && (/(?:\+?91[\s-]?)?[6-9]\d{9}/.test(about) || /[^\s@]+@[^\s@]+\.[^\s@]+/.test(about))) {
        e.push(summaryEntry("about_myself", T("నా గురించి విభాగంలో ఫోన్ / ఈమెయిల్ ఇవ్వకండి", "Do not include a phone number or email in About")));
      }
    }
    return e;
  };

  /**
   * Multipart registration uses XHR rather than fetch so mobile users can see
   * upload progress and retry the same durable request after a network drop.
   * The server remains the source of truth; progress is never treated as
   * registration success until the JSON response arrives.
   */
  const sendRegistration = (formData: FormData, onProgress: (value: number) => void) =>
    new Promise<{ status: number; data: any }>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", "/api/register", true);
      xhr.timeout = 120000;
      xhr.withCredentials = true;
      xhr.setRequestHeader("Accept", "application/json");
      const csrf = getCsrfToken();
      if (csrf) xhr.setRequestHeader("X-CSRF-Token", csrf);
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) onProgress(Math.max(1, Math.min(95, Math.round((event.loaded / event.total) * 95))));
      };
      xhr.onload = () => {
        onProgress(xhr.status >= 200 && xhr.status < 300 ? 100 : 95);
        let data: any = {};
        try { data = xhr.responseText ? JSON.parse(xhr.responseText) : {}; } catch {
          data = { detail: xhr.status ? `Request failed (HTTP ${xhr.status}).` : "The server returned an unreadable response." };
        }
        resolve({ status: xhr.status, data });
      };
      xhr.onerror = () => reject(new Error(T("ఇంటర్నెట్/సర్వర్ కనెక్షన్ లేదు — మళ్లీ ప్రయత్నించండి", "A network connection could not be established. Check your connection and try again.")));
      xhr.ontimeout = () => reject(new Error(T("⏱అప్‌లోడ్‌కు ఎక్కువ సమయం పడుతోంది — మళ్లీ ప్రయత్నించండి", "The upload timed out. Your saved form is still here; please try again.")));
      try {
        xhr.send(formData);
      } catch {
        reject(new Error(T("అప్‌లోడ్ ప్రారంభం కాలేదు — మళ్లీ ప్రయత్నించండి", "The upload could not start. Please try again.")));
      }
    });

  const executeSubmit = async (isQuick = false) => {
    if (submitLockRef.current || busy || result) return;
    submitLockRef.current = true;
    setSubmitProgress(0);
    try {
      const errsList = isQuick
        ? validateQuick()
        : step === 5
          ? [1, 2, 3, 4, 5].flatMap((stepNumber) => validateStep(stepNumber))
          : validateStep(step);
      /* Its own field key. Sharing photo_consent with the photo-permission checkbox marked
         TWO controls invalid for one summary line: the registration consent and the
         permission box, which is not even asked when no photo is attached. */
      if (!f.consent_confirmed) errsList.push(summaryEntry("consent", T("దయచేసి సమ్మతి ఇచ్చినట్లు నిర్ధారించండి", "Please confirm consent before creating the profile")));
      if (errsList.length) {
        if (!isQuick && registrationNameError(f.full_name, te)) setStep(1);
        setErrs(errsList);
        setShake(true);
        setTimeout(() => setShake(false), 400);
        scrollTop();
        return;
      }

      setBusy(true);
      setErrs([]);
      const fd = new FormData();
      const strings = [
        "gender", "full_name", "profile_for", "registrant", "dob", "birth_time", "height", "marital_status", "children",
        "religion", "mother_tongue", "caste", "sub_caste", "gothram", "star", "rasi", "moola_nakshatram",
        "dosham", "work_type", "education", "education_detail", "job", "company", "salary", "experience",
        "work_location", "father_name", "father_occupation", "mother_name", "mother_occupation", "brothers",
        "brothers_married", "sisters", "sisters_married", "family_type", "family_status", "family_values",
        "native_place", "state", "district", "nri_country", "mandal", "current_city", "country", "pincode",
        "phone", "email", "password", "about_myself", "expectations", "exp_age_min", "exp_age_max", "exp_job",
        "exp_location", "exp_caste", "physical_status", "diet", "body_type", "complexion", "blood_group", "referral_code",
      ];
      const payload = registrationReligionPayload(f);
      strings.forEach((k) => fd.append(k, String(payload[k] ?? "")));
      fd.append("caste_custom", String(payload.caste_custom ?? ""));
      fd.append("sub_caste_custom", String(payload.sub_caste_custom ?? ""));
      fd.append("age", String(ageFromDob(String(payload.dob ?? "")) ?? ""));
      fd.append("photo_private", String(!!payload.photo_private));
      fd.append("photo_consent_confirmed", String(!!payload.photo_consent_confirmed));
      fd.append("consent_confirmed", String(!!payload.consent_confirmed));
      if (!photoFile) throw new Error(T("నమోదుకు ముందు స్పష్టమైన ప్రొఫైల్ ఫోటోను జోడించండి", "A clear profile photo is required before registration"));
      fd.append("photo_file", photoFile, photoFile.name);
      if (refLocked) fd.set("referral_code", refLocked);
      if (refLocked && refInvite) fd.append("referral_invite", refInvite);
      // Campaign tags never set or replace the referral owner. Server validates
      // this token against the referral that successfully attaches.
      const campaign = (params?.get("campaign") || "").trim();
      if (refLocked && /^[A-Za-z0-9_-]{24}$/.test(campaign)) fd.append("referral_campaign", campaign);

      // Keep one opaque key in session storage while the response is pending.
      // If the radio/network drops after the server commits, the next click
      // recovers the same account instead of creating a duplicate.
      let registrationKey = registrationKeyRef.current;
      try {
        registrationKey = registrationKey || sessionStorage.getItem("shubhalagnam_registration_request_v1") || "";
      } catch { /* private browsing: use memory only */ }
      if (!registrationKey) {
        registrationKey = typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
          ? crypto.randomUUID()
          : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}-${Math.random().toString(36).slice(2)}`;
        try { sessionStorage.setItem("shubhalagnam_registration_request_v1", registrationKey); } catch { /* memory fallback */ }
      }
      registrationKeyRef.current = registrationKey;
      fd.append("registration_key", registrationKey);

      const { status, data: d } = await sendRegistration(fd, setSubmitProgress);
      if (status < 200 || status >= 300) {
        // A rejection of the photo itself belongs next to the photo, not in a banner
        // at the top of a long page: the member has to know which part to change.
        const detail = d && typeof d === "object" ? (d as any).detail : null;
        const reason = detail && typeof detail === "object" ? String(detail.reason || "") : "";
        if (reason && PHOTO_REJECTION_REASONS.has(reason)) {
          const photoMessage = te
            ? String(detail.message_telugu || detail.te || detail.message_en || "")
            : String(detail.message_en || detail.en || detail.message_telugu || "");
          setPhotoServerError(photoMessage || registrationFailureMessage(d, te));
          setPhotoServerReason(reason);
          setErrs([]);
          setStep(5);
          window.requestAnimationFrame(() => {
            document.getElementById("profile-photo-card")?.scrollIntoView({ behavior: "smooth", block: "center" });
          });
          return;
        }
        const msg = registrationFailureMessage(d, te);
        throw new Error(msg);
      }

      const confirmation = (status === 200 || status === 201) ? registrationConfirmation(d) : null;
      if (!confirmation) {
        throw new Error(T(
          "నమోదు పూర్తయిందని నిర్ధారించలేకపోయాం. మీ వివరాలు ఇక్కడే ఉన్నాయి. అదే ఫారమ్‌తో మళ్లీ ప్రయత్నించండి; నమోదు ఇప్పటికే భద్రపడి ఉంటే అదే ప్రొఫైల్‌ను తెరుస్తాం.",
          "We could not confirm registration. Your form is still here. Retry the same form; if registration was already saved, the same profile will be recovered.",
        ));
      }

      registrationCompleteRef.current = true;
      /* A submitted registration is state the member cannot re-obtain: the details are
         sent, and the next thing they do is wait for an emailed code. A language change
         that navigated here would reload the page, drop this result, and take the code
         field, the resend control and the fact that they are mid-verification with it.
         So the page pins the switch in place, the same way the contact-resolve page does
         when it holds a single-use token. */
      try { document.documentElement.dataset.langKeep = "1"; } catch { /* ignore */ }
      setResult(confirmation);
      try {
        localStorage.removeItem(DRAFT_KEY);
        sessionStorage.removeItem("shubhalagnam_registration_request_v1");
        if (d?.tsap_id) {
          // The server issues an HttpOnly session cookie. Keep only an
          // optional short-lived tab fallback token; never persist a bearer
          // credential. Production responses intentionally omit auth_token.
          if (d?.auth_token) sessionStorage.setItem("tsap_token", String(d.auth_token));
          else sessionStorage.removeItem("tsap_token");
          localStorage.removeItem("tsap_token");
          localStorage.setItem("tsap_id", String(d.tsap_id || ""));
          localStorage.setItem("tsap_last_id", String(d.tsap_id || ""));
          const parsed = JSON.parse(localStorage.getItem("tsap_profiles") || "[]");
          const existing = Array.isArray(parsed) ? parsed : [];
          localStorage.setItem("tsap_profiles", JSON.stringify([
            { id: d.tsap_id, name: payload.full_name },
            ...existing.filter((profile: any) => profile?.id !== d.tsap_id),
          ].slice(0, 10)));
        }
      } catch {
        // A storage-restricted browser must still see the success response and
        // can use the displayed TSAP ID/password to sign in again.
      }
      registrationKeyRef.current = "";
      scrollTop();
    } catch (e: any) {
      setErrs([{ field: "form", message: e?.message || T("నమోదులో సమస్య ఏర్పడింది — దయచేసి మళ్లీ ప్రయత్నించండి", "Problem during registration — please retry"), targetId: FIELD_ID.form }]);
      scrollTop();
    } finally {
      setBusy(false);
      setSubmitProgress(0);
      submitLockRef.current = false;
    }
  };

  /**
   * The form's default action, which is what pressing Enter in any field runs.
   *
   * It calls executeSubmit(), the same function the buttons call - there is no second
   * submit path. It only picks which one the screen is showing: quick registration
   * finishes from its single screen, the wizard finishes on step 5, and on steps 1-4
   * Enter does nothing, exactly as it did before there was a form element.
   */
  const onFormSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setHintHeld(false);
    if (busy || photoPreparing) return;
    if (regMode === "quick") { void executeSubmit(true); return; }
    if (step === 5) void executeSubmit(false);
  };

  const next = () => {
    const e = validateStep(step);
    if (e.length) {
      setErrs(e);
      setShake(true);
      setTimeout(() => setShake(false), 400);
      scrollTop();
      return;
    }
    setErrs([]);
    setStep((s) => Math.min(5, s + 1));
    scrollTop();
  };

  const back = () => {
    setErrs([]);
    setStep((s) => Math.max(1, s - 1));
    scrollTop();
  };



  /* ================= SUCCESS SCREEN ================= */
  if (result) {
    const tsap = result.tsap_id || result.user_id || "";
    // Only render a server-confirmed card URL.  Constructing a guessed path
    // would show a broken/fake artifact after a card-generation failure.
    const cardUrl = tsap ? String(result.card_url || "") : "";
    // The community the member just registered under, resolved to its own
    // hub page when one exists — registration and groups stay connected.
    const communityName = String(
      (f.caste === "Other / self-described" ? f.caste_custom : f.caste) || "",
    ).trim();
    const hub = communityHubPath({
      community: communityName,
      gender: f.gender,
      hubs: SEO_COMMUNITY_HUBS,
      fallback: "/castes",
    });
    const hubRoleLabel = hub.role === "bride"
      ? (te ? "వధువుల" : "brides")
      : hub.role === "groom"
        ? (te ? "వరుల" : "grooms")
        : "";
    const phoneVerified = result.phone_verified === true;
    const profileApproved = result.is_approved === true;
    // Registration does not submit the profile for review: it writes review_state
    // draft, and the only caller of submit-for-review is the account page, which
    // also refuses until eight core fields are filled - fields the quick form does
    // not collect. So "Submitted for review" here was a claim about something that
    // had not happened, on the screen every member reads right after registering.
    const reviewSubmitted = String((result.review as { state?: string } | undefined)?.state || "").toLowerCase() === "submitted";
    // The API nests this under referral; refLocked is only an input hint, not
    // proof that the code was valid or that a credit was attached.
    const joined_with = result.referral?.joined_with;
    // A draft is not a submission. Registration leaves review_state at draft, and once
    // this session ends the member cannot sign in again to finish (OTP is not configured),
    // so the fields the gate names are asked for here - on this page, with their answers
    // intact - before anything is allowed to say "submitted for review".
    const gateReview = result?.review;
    if (gateReview && gateReview.state !== "submitted" && Array.isArray(gateReview.missing) && gateReview.missing.length > 0) {
      return (
        <div className="mv-register-workspace min-h-dvh py-8 px-4 bg-[#FAF7F2]">
          <CompletionStep
            te={te}
            tsapId={String(result.tsap_id || result.user_id || "")}
            review={gateReview}
            initial={f as Record<string, string>}
            onDone={(review) => setResult((current: any) => ({ ...current, review }))}
          />
        </div>
      );
    }
    return (
      <div className="mv-register-workspace min-h-dvh py-8 px-4 bg-[#FAF7F2]">
        <div className="max-w-2xl mx-auto bg-white rounded-3xl border border-gold/40 shadow-2xl overflow-hidden animate-fade">
          {/* Header Banner */}
          <div className="maroon-gradient p-6 text-white text-center space-y-2">
            <CircleCheck aria-hidden="true" className="mx-auto h-10 w-10" />
            <h1 className="text-xl sm:text-2xl font-black">
              {T("నమోదు విజయవంతంగా పూర్తయింది!", "Registration Successful!")}
            </h1>
            <p className="text-xs sm:text-sm text-gold-light font-medium" lang={te ? "te-IN" : "en-IN"}>
              {T(
                `మీ ప్రొఫైల్ ఐడీ: ${tsap} • ${profileApproved ? "ఆమోదించబడింది" : reviewSubmitted ? "రివ్యూ కోసం సమర్పించబడింది" : "సేవ్ అయింది — ఇంకా రివ్యూకి పంపలేదు"}`,
                `Profile ID: ${tsap} • ${profileApproved ? "Approved" : reviewSubmitted ? "Submitted for review" : "Saved — not submitted for review yet"}`,
              )}
            </p>
          </div>

          <div className="p-5 sm:p-6 space-y-5">

            {/* Only offer setup when the server explicitly supports it. */}
            {passkeyStatus === "available" ? <div className="bg-slate-50 border border-slate-200 rounded-2xl p-4 my-4">
              <h3 className="text-sm font-bold text-slate-800 mb-2"><KeyRound aria-hidden="true" className="mv-registration-result-icon" /> {T("పాస్‌కీ సెటప్", "Passkey Setup")}</h3>
              <p className="text-xs text-slate-600 mb-3">{T("పాస్‌వర్డ్ లేకుండా సురక్షితంగా మీ ఫోన్ వేలిముద్ర/ఫేస్ లాక్ తో లాగిన్ అవ్వడానికి పాస్‌కీ సెటప్ చేయండి.", "Set up a passkey to sign in securely with your fingerprint or face without a password.")}</p>
              <div className="flex flex-col sm:flex-row gap-2 max-w-sm">
                <input
                  name="current-password"
                  type="password"
                  aria-label={T("మీ పాస్‌వర్డ్", "Your password")}
                  autoComplete="current-password"
                  aria-describedby="registration-passkey-feedback"
                  value={passkeyPw}
                  onChange={(e) => { setPasskeyPw(e.target.value); setPasskeyFeedback(""); }}
                  placeholder={T("మీ పాస్‌వర్డ్", "Your Password")}
                  className="flex-1 bg-white border border-slate-200 rounded-xl px-3.5 py-2 text-sm focus:border-slate-800 outline-none"
                  disabled={passkeyBusy}
                />
                <button
                  type="button"
                  onClick={async () => {
                    if (passkeyStatus !== "available" || passkeyLock.current || !passkeyPw || passkeyFeedback === "confirmed") return;
                    // A confirmed registration may use a same-origin HttpOnly
                    // session with no bearer token. The server checks ownership.
                    let token = "";
                    try { token = sessionStorage.getItem("tsap_token") || ""; } catch { /* Cookie sessions do not need storage. */ }
                    passkeyLock.current = true;
                    setPasskeyBusy(true);
                    setPasskeyFeedback("");
                    const controller = new AbortController();
                    passkeyController.current = controller;
                    try {
                      const res = await registerPasskey(tsap, token, passkeyPw, controller.signal);
                      if (!passkeyActive.current) return;
                      setPasskeyFeedback(res.success === true ? "confirmed" : "unconfirmed");
                      if (res.success === true) setPasskeyPw("");
                    } finally {
                      if (passkeyController.current === controller) passkeyController.current = null;
                      passkeyLock.current = false;
                      if (passkeyActive.current) setPasskeyBusy(false);
                    }
                  }}
                  disabled={passkeyBusy || !passkeyPw || passkeyFeedback === "confirmed"}
                  className="bg-slate-800 text-white px-4 py-2 rounded-xl text-xs font-bold whitespace-nowrap disabled:opacity-50"
                >
                  {passkeyBusy ? T("సెటప్ అవుతోంది...", "Setting up...") : T("పాస్‌కీ సెటప్ చేయండి", "Register Passkey")}
                </button>
              </div>
              <p id="registration-passkey-feedback" role={passkeyFeedback === "unconfirmed" ? "alert" : "status"} aria-live="polite" className="mt-3 text-xs leading-relaxed text-slate-700">
                {passkeyFeedback === "confirmed" ? T("పాస్‌కీ సెటప్ పూర్తయింది. దీన్ని ఉపయోగించి లాగిన్ అవ్వవచ్చు.", "Passkey setup is confirmed. You can use it to sign in.")
                  : passkeyFeedback === "unconfirmed" ? T("పాస్‌కీ సెటప్ పూర్తయిందని నిర్ధారించలేకపోయాం. మళ్లీ ప్రయత్నించండి.", "We could not confirm passkey setup. Try again.") : ""}
              </p>
            </div> : <p role="status" data-testid="registration-passkey-unavailable" className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600">
              {passkeyStatus === "checking"
                ? T("పాస్‌కీ అందుబాటు తనిఖీ చేస్తున్నాం...", "Checking passkey availability...")
                : passkeyStatus === "error"
                  ? T("పాస్‌కీ అందుబాటు తనిఖీ కాలేదు. మీ పాస్‌వర్డ్‌తో లాగిన్ అవ్వండి.", "Passkey availability could not be checked. Sign in with your password.")
                  : T("పాస్‌కీ సెటప్ ప్రస్తుతం అందుబాటులో లేదు. మీ పాస్‌వర్డ్‌తో లాగిన్ అవ్వండి.", "Passkey setup is not available right now. Sign in with your password.")}
            </p>}

            {result.email_verify?.required && !result.email_verify?.verified && (
              <div className="bg-blue-50 border border-blue-200 rounded-2xl p-4 my-4">
                <h3 className="text-sm font-bold text-blue-900 mb-2"><Mail aria-hidden="true" className="mv-registration-result-icon" /> {te ? "ఈమెయిల్ వెరిఫికేషన్" : "Email Verification"}</h3>
                <p className="text-xs text-blue-800 mb-3">{emailVerified ? T("ఈ ఈమెయిల్ పాస్‌వర్డ్ రికవరీకి సిద్ధంగా ఉంది.", "This email is ready for password recovery.") : emailResendFeedback === "sent" ? T("కొత్త కోడ్ పంపే రిక్వెస్ట్ అంగీకరించాం. మీ ఈమెయిల్ చూడండి; ఇంకా వెరిఫికేషన్ అవసరం.", "A new code request was accepted. Check your email; verification is still required.") : result.email_verify?.sent
                  ? (te ? "రికవరీ కోసం మీ ఈమెయిల్‌కు 8 అంకెల కోడ్ పంపాం." : "An 8-digit code has been sent to your email.")
                  : (te ? "కోడ్ పంపలేకపోయాం. మీ ఈమెయిల్ ఇంకా వెరిఫై కాలేదు; పాస్‌వర్డ్‌ను భద్రంగా ఉంచండి." : "The code could not be sent. Your email is not verified yet; keep your password safe.")}</p>
                {!emailVerified && <form onSubmit={verifyRegistrationEmail} className="space-y-2">
                  <label htmlFor="email-verify-code" className="block text-xs font-semibold text-blue-900">{T("ఈమెయిల్‌లో వచ్చిన 8 అంకెల కోడ్", "Eight-digit email code")}</label>
                  <div className="flex flex-wrap gap-2">
                    <input type="text" id="email-verify-code" inputMode="numeric" autoComplete="one-time-code" maxLength={8}
                      name="email-verify-code"
                      value={emailCode} disabled={emailResendBusy} onChange={event => { emailVerifyEpoch.current += 1; setEmailCode(event.target.value); setEmailVerifyFeedback(""); }}
                      aria-describedby="email-verification-feedback" aria-invalid={emailVerifyFeedback === "invalid" || undefined}
                      className="min-w-0 flex-1 basis-40 bg-white border border-blue-200 rounded-xl px-3 py-2 text-sm focus:border-blue-500 outline-none" />
                    <button type="submit" disabled={emailVerifyBusy || emailResendBusy} className="bg-blue-600 text-white px-4 py-2 rounded-xl text-xs font-bold whitespace-nowrap disabled:opacity-50">
                      {emailVerifyBusy ? T("తనిఖీ చేస్తున్నాం…", "Checking…") : T("వెరిఫై చేయండి", "Verify")}
                    </button>
                  </div>
                </form>}
                {!emailVerified && <form onSubmit={resendRegistrationEmail} className="mt-4 border-t border-blue-200 pt-3 space-y-2">
                  <p className="text-xs text-blue-900">{T("కోడ్ రాలేదా లేదా గడువు ముగిసిందా? కొత్త కోడ్ కోరడానికి మీ ఖాతా పాస్‌వర్డ్ నమోదు చేయండి.", "Code missing or expired? Enter your account password to request a new code.")}</p>
                  <label htmlFor="email-resend-password" className="block text-xs font-semibold text-blue-900">{T("కొత్త ఈమెయిల్ కోడ్ కోసం పాస్‌వర్డ్", "Password for a new email code")}</label>
                  <input id="email-resend-password" type="password" autoComplete="current-password" value={emailResendPassword}
                    name="email-resend-password"
                    onChange={event => { setEmailResendPassword(event.target.value); setEmailResendFeedback(""); }} disabled={emailResendBusy}
                    aria-describedby="email-resend-feedback" className="w-full min-w-0 bg-white border border-blue-200 rounded-xl px-3 py-2 text-sm focus:border-blue-500 outline-none" />
                  <button type="submit" disabled={emailResendBusy || emailVerifyBusy} className="min-h-11 bg-white border border-blue-300 text-blue-900 px-4 py-2 rounded-xl text-xs font-bold disabled:opacity-50">
                    {emailResendBusy ? T("కోడ్ కోరుతున్నాం…", "Requesting code…") : T("కొత్త ఈమెయిల్ కోడ్ కోరండి", "Request a new email code")}
                  </button>
                  <p id="email-resend-feedback" role={emailResendFeedback === "password" || emailResendFeedback === "unconfirmed" ? "alert" : "status"} aria-live="polite" className="text-xs leading-relaxed text-blue-900">
                    {emailResendFeedback === "password" ? T("మీ ఖాతా పాస్‌వర్డ్ నమోదు చేయండి.", "Enter your account password.")
                      : emailResendFeedback === "sent" ? T("కొత్త కోడ్ పంపే రిక్వెస్ట్ అంగీకరించాం. మీ ఈమెయిల్, స్పామ్ ఫోల్డర్ చూడండి. మళ్లీ కోరడానికి కనీసం ఒక నిమిషం ఆగండి. ఈమెయిల్ ఇంకా వెరిఫై కాలేదు.", "A new code request was accepted. Check your email and spam folder. Wait at least one minute before requesting again. Your email is not verified yet.")
                      : emailResendFeedback === "unconfirmed" ? T("కొత్త కోడ్ రిక్వెస్ట్ను నిర్ధారించలేకపోయాం. పాస్‌వర్డ్ తనిఖీ చేసి, కొద్దిసేపటి తర్వాత మళ్లీ ప్రయత్నించండి. పాత కోడ్ మారలేదు; ఈమెయిల్ ఇంకా వెరిఫై కాలేదు.", "We could not confirm a new code request. Check your password and try again later. Your entered code is unchanged; your email is not verified yet.") : ""}
                  </p>
                </form>}
                <p id="email-verification-feedback" role={emailVerifyFeedback === "invalid" || emailVerifyFeedback === "unconfirmed" ? "alert" : "status"} aria-live="polite" className="mt-2 text-xs leading-relaxed text-blue-900">
                  {emailVerifyFeedback === "verified" ? T("మీ ఈమెయిల్ వెరిఫై అయింది. పాస్‌వర్డ్ రికవరీకి దీన్ని ఉపయోగించవచ్చు.", "Your email is verified. You can use it for password recovery.")
                    : emailVerifyFeedback === "invalid" ? T("ఈమెయిల్‌లో వచ్చిన 8 అంకెల కోడ్ నమోదు చేయండి.", "Enter the eight-digit code from your email.")
                      : emailVerifyFeedback === "unconfirmed" ? T("ఈమెయిల్ వెరిఫికేషన్ పూర్తయిందని నిర్ధారించలేకపోయాం. కోడ్‌ను తనిఖీ చేసి మళ్లీ ప్రయత్నించండి.", "We could not confirm email verification. Check the code and try again.") : ""}
                </p>
              </div>
            )}

            {/* Profile ID plus the actual approval and phone-verification state. */}
            <div className="bg-amber-50/80 border border-gold/50 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
              <div className="min-w-0">
                <span className="text-xs text-slate-500 font-bold block">{T("మీ TSAP మ్యాట్రిమోనీ ఐడీ", "Your TSAP profile ID")}</span>
                <span className="break-all text-lg sm:text-2xl font-black text-maroon font-mono">{tsap}</span>
              </div>
              <div className="flex flex-col items-start sm:items-end gap-1.5">
                <span className={`px-3 py-1.5 text-xs font-black rounded-full border ${profileApproved ? "bg-emerald-100 text-emerald-800 border-emerald-300" : "bg-amber-100 text-amber-900 border-amber-300"}`}>
                  {profileApproved
                    ? T("ప్రొఫైల్ ఆమోదించబడింది", "Profile approved")
                    : reviewSubmitted
                      ? T("రివ్యూ కోసం వేచి ఉంది", "Review pending")
                      : T("ఇంకా రివ్యూకి పంపలేదు", "Not submitted yet")}
                </span>
                <span className={`px-3 py-1.5 text-xs font-bold rounded-full border ${phoneVerified ? "bg-emerald-50 text-emerald-800 border-emerald-200" : "bg-slate-100 text-slate-700 border-slate-200"}`}>
                  {phoneVerified ? T("ఫోన్ OTP వెరిఫై అయింది", "Phone OTP verified") : T("ఫోన్ OTP వెరిఫై కాలేదు", "Phone not OTP verified")}
                </span>
              </div>
            </div>

            {/* AFT-02: "Review pending" said nothing about what it is waiting for.
                No duration is stated on purpose - review is done by hand, and a
                published number we cannot hit is worse than no number. The sentence
                names the process and stops there, so a promised window can be added
                later as a clause rather than as a correction. */}
            {!profileApproved && (
              <p className="text-xs leading-relaxed text-slate-700" data-testid="review-process-note">
                {T("రివ్యూ మనిషి చేస్తారు, ఆటోమేటిక్ కాదు. ఆమోదించే వరకు మీ ప్రొఫైల్ ఎవరికీ కనిపించదు; స్థితిని మీ ఖాతా పేజీలో చూడవచ్చు.",
                   "A person reviews this, not an automatic check. Nothing of yours is public until it is approved, and you can see the status on your account page.")}
              </p>
            )}

            {/* The moment the member has just invested: what is still missing. */}
            {result.review && Number.isSafeInteger(result.review.core_total) && (
              <div className="bg-white border-2 border-gold/50 rounded-2xl p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-black text-maroon">
                    {T(`మీ ప్రొఫైల్‌లో ${result.review.core_total} వివరాల్లో ${result.review.core_total - result.review.missing_count} పూర్తయ్యాయి`,
                       `Your profile is ${result.review.core_total - result.review.missing_count} of ${result.review.core_total} complete`)}
                  </h3>
                  <span className="px-2.5 py-1 rounded-full border text-xs font-bold bg-amber-50 border-amber-200 text-amber-900">
                    {result.review.core_total - result.review.missing_count}/{result.review.core_total}
                  </span>
                </div>
                {!profileApproved && !reviewSubmitted && (
                  <p className="text-xs leading-relaxed text-slate-800 font-semibold">
                    {T(
                      `మీ ప్రొఫైల్ సేవ్ అయింది, ఇంకా రివ్యూకి పంపలేదు. ${result.review.missing_count} వివరాలు నింపాకే పంపవచ్చు: ${(result.review.missing || []).map((f: { en?: string; te?: string }) => te ? f.te || f.en : f.en).join(", ")}.`,
                      `Your profile is saved, and it is not submitted for review yet. ${result.review.missing_count} details are needed first: ${(result.review.missing || []).map((f: { en?: string }) => f.en).join(", ")}.`,
                    )}
                  </p>
                )}
                {!profileApproved && !reviewSubmitted && (result.review.missing || []).some((f: { key?: string }) => String(f.key) === "marital_status") && (
                  <p className="text-xs leading-relaxed text-slate-700">
                    {T(
                      "వైవాహిక స్థితి వాటిలో ఒకటి: దాన్ని బట్టి వెతికే సభ్యులకు మీ ప్రొఫైల్ కనిపించదు, కాబట్టి ఇది రివ్యూ కంటే ముందు ముఖ్యం.",
                      "Marital status is one of them. Members who filter by it cannot see your profile, so it decides more than whether this can be reviewed.",
                    )}
                  </p>
                )}
                {/* Two different facts were welded into one sentence: who can see the profile
                    (true for everyone) and what to do next (true only while the draft is still
                    being filled). In the submitted state the second half told a member who had
                    just sent their profile for review to go and send it. */}
                <p className="text-xs leading-relaxed text-slate-700">
                  {T("ప్రొఫైల్‌లు మా రివ్యూ, ఆమోదం తర్వాతే సభ్యులకు కనిపిస్తాయి — ఇప్పుడు మీ ప్రొఫైల్ ఎవరికీ కనిపించదు.",
                     "Profiles appear to members only after we review and approve them, so nothing of yours is visible yet.")}
                  {!profileApproved && !reviewSubmitted && T(" మిగిలిన వివరాలు ఇక్కడ నింపండి; పూర్తయ్యాక రివ్యూకి పంపవచ్చు.",
                     " Add the rest here; once it is complete you can send it for review.")}
                </p>
                {Array.isArray(result.review.missing) && result.review.missing.length > 0 && (
                  <div>
                    <div className="text-xs font-bold text-slate-800">{T("ఇవి ఇంకా నింపాలి", "Still to add")}</div>
                    <ul className="mt-1 flex flex-wrap gap-1.5">
                      {result.review.missing.map((field: { key?: string; en?: string; te?: string }) => (
                        <li key={String(field.key || field.en)} className="px-2 py-0.5 rounded-full bg-slate-100 border border-slate-200 text-xs text-slate-700">
                          {te ? field.te || field.en : field.en}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {/* Nothing to finish once it is submitted or approved; the edit path is still
                    offered by the CTA grid below, under a label that is true in that state. */}
                {!profileApproved && !reviewSubmitted && (
                  <Link href="/me?panel=edit" className="inline-flex min-h-11 items-center justify-center rounded-xl bg-maroon px-4 py-2 text-sm font-bold text-white">
                  {T("ప్రొఫైల్ పూర్తి చేయండి", "Finish your profile")}
                  </Link>
                )}
              </div>
            )}

            {/* What you got card */}
            <div className="bg-amber-50/60 border border-gold/30 rounded-2xl p-3.5 text-xs text-slate-700 space-y-1">
              <div className="font-bold text-maroon"><Gift aria-hidden="true" className="mv-registration-result-icon" /> {T("మీ ఖాతా, సంప్రదింపు వివరాల స్టేటస్:", "Your account and contact status:")}</div>
              <div>{T(<><b>{result.credits} పరిచయ రిక్వెస్ట్‌లు</b> అందుబాటులో ఉన్నాయి • గోప్యత కోసం ఫోన్ నంబర్లు <b>లాక్‌లో ఉంటాయి</b>.</>, <><b>{result.credits} interest requests</b> are available • phone numbers are <b>locked</b> for privacy.</>)}</div>
            </div>

            {/* Referral confirmation if attached */}
            {joined_with?.ok === true && Number.isSafeInteger(joined_with.bonus_credits) && (
              <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-3.5 flex items-center gap-3 text-xs text-emerald-900">
                <Gift aria-hidden="true" className="mv-registration-result-icon" />
                <div>
                  <span className="font-bold">{T("రిఫరల్ బోనస్ యాక్టివేట్ అయ్యింది! ", "Referral bonus activated! ")}</span>
                  <span>{T(
                    `మీకు +${joined_with.bonus_credits} పరిచయ రిక్వెస్ట్ క్రెడిట్ జోడించాం. ఇది నగదు కాదు; ఫోన్ నంబర్లు చూసే అనుమతి కూడా కాదు. మిమ్మల్ని పరిచయం చేసిన వారికి వచ్చే ₹50 బహుమతికి వేరు షరతులు వర్తిస్తాయి.`,
                    `You received +${joined_with.bonus_credits} interest-request credit. It is not cash or a contact unlock; the referrer's separate ₹50 reward is conditional.`,
                  )}</span>
                </div>
              </div>
            )}

            {/* Referral Dashboard & Poster Card */}
            {(result.referral?.my_code || result.my_referral_code) && (
              <div className="bg-amber-50 border border-gold/40 rounded-2xl p-3.5 text-xs space-y-1">
                <div className="font-bold text-maroon"><Gift aria-hidden="true" className="mv-registration-result-icon" /> {T("మీ రిఫరల్ కోడ్:", "Your referral code:")} {result.referral?.my_code || result.my_referral_code}</div>
                <div className="text-slate-600">{T(
                  "చెల్లుబాటయ్యే రిఫరల్‌తో చేరితే పరిచయం చేసిన వారికి +2, కొత్త సభ్యునికి +1 పరిచయ రిక్వెస్ట్ క్రెడిట్లు వస్తాయి. ఇవి నగదు కావు. కొత్త సభ్యుడు మొదటిసారి అర్హత ఉన్న వ్యక్తిగత ప్లాన్‌కు కనీసం ₹99 చెల్లిస్తే మాత్రమే, పరిచయం చేసిన వారికి ఒక్కసారి ₹50 బహుమతి వచ్చే అర్హత ఉండవచ్చు. మినహాయింపులు వర్తిస్తాయి; చెల్లింపును సిబ్బంది రివ్యూ చేసి నిర్ణయిస్తారు.",
                  "A valid referral adds +2 interest-request credits for the referrer and +1 for the new member; credits are not cash. The referrer may qualify for a one-time ₹50 reward only if the new member's first eligible consumer-plan payment is at least ₹99. Exclusions and manual payout review apply.",
                )}</div>
                <Link href={`/referral?id=${tsap}`} className="text-maroon font-bold underline inline-block pt-1">
                  {T("రిఫరల్ వివరాలకు వెళ్లండి →", "Open referral dashboard →")}
                </Link>
                <LocaleAnchor href={result.referral?.poster_url || `/api/referral/${tsap}/poster.png`} target="_blank" rel="noreferrer"
                  className="ml-3 text-maroon font-bold underline inline-block pt-1">{T("రిఫరల్ QR పోస్టర్ →", "Referral QR poster →")}</LocaleAnchor>
              </div>
            )}

            {/* Set Partner Preferences Now Card. The card owns its own heading,
                so the locale-correct title travels with the component. */}
            <PrefsAgeCard tsap={tsap} />

            {/* Community hub: the groups belong to the community they just joined. */}
            <div className="rounded-2xl border border-gold/40 bg-gradient-to-r from-rose-50 via-amber-50 to-rose-50 p-4 space-y-2">
              <div className="flex items-center gap-2">
                <Users aria-hidden="true" className="mv-registration-result-icon" />
                <span className="font-black text-sm text-maroon">
                  {hub.matched && communityName
                    ? T(`${communityName} సమాజం గ్రూపులు`, `${communityName} community groups`)
                    : T("మీ సమాజం గ్రూపులు", "Community groups")}
                </span>
              </div>
              <p className="text-[11px] leading-relaxed text-slate-600">
                {hub.matched && communityName
                  ? T(
                      `ఈ సమాజం ${hubRoleLabel ? hubRoleLabel + " " : ""}గ్రూపులు Telegram / WhatsApp లో ఉన్నాయి — చేరడం ఐచ్ఛికం. చేరినంత మాత్రాన మీ ప్రొఫైల్ లేదా సంప్రదింపు వివరాలు బయటకు వెళ్ళవు; గ్రూపు లభ్యత మరియు నిర్వహణకు మేము హామీ ఇవ్వము.`,
                      `This community runs optional Telegram / WhatsApp groups${hubRoleLabel ? " for " + hubRoleLabel : ""}. Joining does not publish your profile or contact details, and we do not guarantee a group is available or how it is run.`,
                    )
                  : T(
                      "సమాజం గ్రూపులు Telegram / WhatsApp లో ఐచ్ఛికంగా ఉంటాయి. మీ సమాజంకి గ్రూపు ఉంటే ఇక్కడ దొరుకుతుంది; లభ్యత మరియు నిర్వహణకు మేము హామీ ఇవ్వము.",
                      "Community groups on Telegram / WhatsApp are optional. If your community has one, you will find it here; we do not guarantee availability or how a group is run.",
                    )}
              </p>
              <div className="flex flex-wrap gap-2 pt-0.5">
                <Link
                  href={hub.href}
                  className="inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-[#7A0C2E] px-4 py-2 text-xs font-black text-white shadow-sm"
                >
                  <Users aria-hidden="true" className="mv-registration-result-icon" />
                  <span>{hub.matched
                    ? T("నా సమాజం గ్రూపుకు వెళ్లండి →", "Open my community group →")
                    : T("సమాజం గ్రూపులు చూడండి →", "Browse community groups →")}</span>
                </Link>
                <Link
                  href="/channels"
                  className="inline-flex min-h-11 items-center gap-1.5 rounded-xl border border-maroon/30 bg-white px-4 py-2 text-xs font-bold text-maroon"
                >
                  <Radio aria-hidden="true" className="mv-registration-result-icon" />
                  <span>{T("అన్ని ఛానళ్లు", "All channels")}</span>
                </Link>
              </div>
            </div>

            {/* Photo Flow upload */}
            <div className="border border-gold/30 rounded-2xl p-4 bg-white space-y-2">
              <PhotoFlow tsapId={tsap} />
            </div>

            {/* Profile details can be completed later; no sample progress or response promise. */}
            <div className="rounded-2xl border border-gold/40 bg-gradient-to-r from-amber-50 via-rose-50 to-amber-50 p-4">
              <div className="font-bold text-slate-900"><ChartNoAxesCombined aria-hidden="true" className="mv-registration-result-icon" /> {T("ప్రొఫైల్ వివరాలు తర్వాత కూడా పూర్తి చేయవచ్చు", "You can complete profile details later")}</div>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-600">
                {T("నమోదు తర్వాత మీ ప్రొఫైల్‌లో వివరాలను ఎప్పుడైనా సవరించవచ్చు. ఎక్కువ వివరాలు ఇచ్చినంత మాత్రాన వెతుకుడులో స్థానం లేదా స్పందనలు వస్తాయని హామీ లేదు.", "After registration, update your details any time in My Profile. Adding details does not guarantee search placement or responses.")}
              </p>
            </div>

            {cardUrl && (
              <div className="space-y-1.5">
                <span className="text-xs font-bold text-slate-700 block"><ImageIcon aria-hidden="true" className="mv-registration-result-icon" /> {T("మీ వాట్సాప్ స్టేటస్ బయోడేటా కార్డ్:", "Your WhatsApp status biodata card:")}</span>
                <ProtectedImage src={cardUrl} alt={te ? "వివాహ కార్డ్ ప్రివ్యూ అందుబాటులో లేదు" : "Matrimony card preview unavailable"} className="w-full rounded-2xl border border-gold/30 shadow-sm" />
              </div>
            )}

            {/* Action CTA Buttons */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
              <Link
                href="/me?panel=edit"
                className="py-3.5 px-4 rounded-xl gold-gradient text-maroon font-black text-xs sm:text-sm flex items-center justify-center gap-2 shadow-gold hover:brightness-105 transition"
              >
                <Pencil aria-hidden="true" className="mv-registration-result-icon" />
                <span>{profileApproved || reviewSubmitted
                  ? T("నా ప్రొఫైల్ సవరించండి", "Edit my profile")
                  : T("ప్రొఫైల్ వివరాలను పూర్తి చేయండి", "Complete your profile")}</span>
              </Link>

              <Link
                href="/matches"
                className="py-3.5 px-4 rounded-xl maroon-gradient text-white font-bold text-xs sm:text-sm flex items-center justify-center gap-2 shadow-md hover:brightness-105 transition"
              >
                <Search aria-hidden="true" className="mv-registration-result-icon" />
                <span>{T("అందుబాటులో ఉన్న ప్రొఫైళ్లను చూడండి", "Browse available profiles")}</span>
              </Link>

              <Link
                href="/referral"
                className="py-3 px-4 rounded-xl bg-white border-2 border-gold/60 text-maroon font-bold text-xs flex items-center justify-center gap-1.5 hover:bg-amber-50 transition"
              >
                <Store aria-hidden="true" className="mv-registration-result-icon" />
                <span>{T("నా షాప్ QR & పోస్టర్ పొందండి", "Get Referral Shop QR")}</span>
              </Link>

              <Link
                href="/biodata"
                className="py-3 px-4 rounded-xl bg-white border-2 border-slate-200 text-slate-800 font-bold text-xs flex items-center justify-center gap-1.5 hover:bg-slate-50 transition"
              >
                <IdCard aria-hidden="true" className="mv-registration-result-icon" />
                <span>{T("ఉచిత బయోడేటా HD JPG స్టూడియో", "Biodata JPG Studio")}</span>
              </Link>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const registrationSteps = STEPS.map((item) => item.n === 2 && f.religion !== "Hindu"
    ? { ...item, label: "Community", labelTe: "సమాజం", hint: "మీరు ఎంచుకున్న మతానికి సంబంధించిన సమాజం వివరాలు", hintEn: "Community details for your selected religion" }
    : item);
  const stepMeta = registrationSteps[step - 1];

  return (
    <div className="mv-register-workspace min-h-dvh pb-28 sm:pb-36 bg-[#FAF7F2]" ref={topRef}>
      <div className="max-w-6xl mx-auto px-4 pt-5 pb-4">
        {/* Page heading (the single h1 of the form view) */}
        <SceneStage
          /* No scene: the neutral default (a still life, no ritual object) is what this
             heading shows, and it must stay the only page that uses it. */
          titleId="register-heading"
          compact
          eyebrow={T("మన వివాహ · నమోదు", "MANA VIVAHA · REGISTER")}
          title={T("మీ ఉచిత ప్రొఫైల్ సృష్టించండి", "Create your free profile")}
          lead={T("మీ వివరాలు మీ నియంత్రణలోనే ఉంటాయి; రివ్యూ చేసే వరకు ఏదీ బయటకు కనిపించదు. మొదటి 3 ఆసక్తి రిక్వెస్ట్లు ఉచితం.", "Your details stay in your hands; nothing is published until you review it. The first 3 interest requests are free.")}
        />

      </div>
      {/* ---------- No JavaScript ----------
          Registration cannot run with scripting off: the chosen photo is decoded and
          re-encoded on a canvas, the consent and the idempotency key are built in the
          browser, and the POST is sent by this page's own handler. The <form> has no
          action, so a submit with no script was a native GET of /register that reloaded
          the page and threw away everything typed.

          Offering fields whose submit cannot register anyone is the worse answer, so the
          form and its step controls are hidden and this says what is needed instead. The
          markup ships in the server response, so it needs no React, no timer and no second
          request - the same shape the biodata page uses for its preview. A browser that
          runs the script never sees it. */}
      <noscript>
        <style>{`#register-form,.mv-register-navigation{display:none}`}</style>
        <div className="max-w-6xl mx-auto px-4 py-4">
          <div className="rounded-3xl border border-gold/40 bg-white p-5 sm:p-6 shadow-sm space-y-3">
            <h2 className="text-base sm:text-lg font-black text-maroon">{T("నమోదుకు JavaScript అవసరం", "Registration needs JavaScript")}</h2>
            <p className="text-sm leading-relaxed text-slate-700">
              {T(
                "ఈ పేజీ మీ ప్రొఫైల్‌ను మీ బ్రౌజర్‌లోనే తయారు చేస్తుంది: మీరు ఎంచుకున్న ఫోటోను సరిచూసి, మీ అంగీకారాన్ని నమోదు చేసి, నమోదును పంపుతుంది. JavaScript ఆఫ్‌లో ఉన్నప్పుడు ఇక్కడ నమోదు పూర్తి చేయలేము, అందుకే ఫారమ్ చూపించడం లేదు.",
                "This page builds your profile in your browser: it checks the photo you choose, records your consent and sends the registration. With JavaScript off, registration cannot be completed here, so the form is not shown.",
              )}
            </p>
            <p className="text-sm leading-relaxed text-slate-700">
              {T(
                "మీ బ్రౌజర్ సెట్టింగ్స్‌లో JavaScript ఆన్ చేసి, ఈ పేజీని మళ్లీ లోడ్ చేయండి. Chrome: menu → Settings → Site settings → JavaScript. Safari: Settings → Safari → Advanced → JavaScript.",
                "Turn JavaScript on in your browser settings, then reload this page. Chrome: menu → Settings → Site settings → JavaScript. Safari: Settings → Safari → Advanced → JavaScript.",
              )}
            </p>
          </div>
        </div>
      </noscript>
      {/* ---------- Top Header Bar ----------
          The page heading comes first; mode and step controls stay in normal
          document flow so they do not cover fields while scrolling. */}
      <div className="mv-register-navigation bg-white border-y border-gold/25">
        {/* Mode Selector Tabs (Quick vs Detailed) */}
        <div className="max-w-6xl mx-auto px-4 pb-2 pt-1">
          <div className="grid grid-cols-2 gap-2 bg-slate-100 p-1 rounded-2xl border border-slate-200">
            <button
              type="button"
              onClick={() => setRegMode("quick")}
              className={`py-2 px-3 rounded-xl text-xs font-black transition flex items-center justify-center gap-1.5 ${
                regMode === "quick"
                  ? "maroon-gradient text-white shadow-sm scale-[1.01]"
                  : "text-slate-700 hover:text-maroon hover:bg-white/60"
              }`}
            >
              <Zap aria-hidden="true" className="mv-registration-result-icon" />
              <span>{T("త్వరిత నమోదు", "Quick registration")}</span>
            </button>
            <button
              type="button"
              onClick={() => setRegMode("full")}
              className={`py-2 px-3 rounded-xl text-xs font-black transition flex items-center justify-center gap-1.5 ${
                regMode === "full"
                  ? "maroon-gradient text-white shadow-sm scale-[1.01]"
                  : "text-slate-700 hover:text-maroon hover:bg-white/60"
              }`}
            >
              <Sparkles aria-hidden="true" className="mv-registration-result-icon" />
              <span>{T("5-దశల పూర్తి నమోదు", "5-step full registration")}</span>
            </button>
          </div>
        </div>

        {/* Stepper Progress Bar (Only in Full Mode) */}
        {regMode === "full" && (
          <div className="max-w-6xl mx-auto px-4 pb-2 pt-1">
            <div className="mv-stepper flex items-center justify-between gap-1 sm:gap-2">
              {registrationSteps.map((s) => {
                const active = s.n === step;
                const done = s.n < step;
                return (
                  <button
                    key={s.n}
                    aria-current={active ? "step" : undefined}
                    type="button"
                    onClick={() => {
                      if (s.n < step) setStep(s.n);
                    }}
                    className={`flex-1 flex flex-col items-center gap-1 text-center py-1 rounded-xl transition ${
                      active ? "bg-maroon-soft/60" : done ? "opacity-90 cursor-pointer" : "opacity-40"
                    }`}
                  >
                    <div className="flex items-center gap-1.5 w-full">
                      <span
                        className={`w-6 h-6 sm:w-7 sm:h-7 rounded-full text-xs font-black flex items-center justify-center shrink-0 transition ${
                          done
                            ? "bg-emerald-600 text-white"
                            : active
                            ? "maroon-gradient text-white ring-2 ring-gold shadow-sm"
                            : "bg-slate-200 text-slate-600"
                        }`}
                      >
                        {done ? <Check aria-hidden="true" className="h-4 w-4" /> : s.n}
                      </span>
                      <div className="hidden sm:block text-left min-w-0 flex-1">
                        <div className={`text-xs font-bold truncate ${active ? "text-maroon" : "text-slate-700"}`}>
                          {te ? s.labelTe : s.label}
                        </div>
                      </div>
                    </div>
                    <span className="sr-only sm:hidden">{te ? s.labelTe : s.label}</span>
                    <div className={`w-full h-1 rounded-full ${done ? "bg-emerald-600" : active ? "bg-maroon" : "bg-slate-200"}`} />
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {/* ---------- Main Layout ----------
          A real <form>, for three things the page did not have: Enter finishes the
          profile instead of doing nothing, password managers find the structure they
          look for (with the autoComplete values already on the fields), and assistive
          technology gets a form landmark named by the page heading.

          noValidate is load-bearing. This page has never used the browser's constraint
          validation: the script (validateQuick/validateStep) is the contract and it
          reports through the role="alert" summary below. Without noValidate the browser
          blocks submit on the first empty `required` control and shows its own bubble,
          so the script never runs. Submit is handled in onSubmit with preventDefault -
          no action, no method, no navigation.

          Enter therefore reaches executeSubmit(), whose submitLockRef (cleared in the
          `finally` at the end of it) is what stops a double press registering twice.
          If that `finally` ever stops clearing the lock on a validation failure, Enter
          will look dead on the second press - a form element added here would be the
          reason, and nothing in the code near the lock would say so. */}
      <form
        noValidate
        aria-labelledby="register-heading"
        onSubmit={onFormSubmit}
        className="max-w-6xl mx-auto px-4 py-4 sm:py-6 space-y-4"
      
        id="register-form">

        {/* Referral Welcome Banner */}
        {refLocked && (
          <div data-testid="registration-referral-banner" className="bg-gradient-to-r from-amber-400 via-yellow-300 to-amber-400 text-[#5C0822] rounded-2xl p-3.5 sm:p-4 shadow-md border-2 border-white flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex min-w-0 items-center gap-3">
              <Gift aria-hidden="true" className="h-7 w-7 shrink-0 sm:h-8 sm:w-8" />
              <div className="min-w-0 break-words">
                <div className="font-black text-xs sm:text-sm uppercase tracking-wide">
                  {te ? (refInfo?.ok && refInfo?.referrer_name ? `${refInfo.referrer_name} గారి సిఫార్సు` : "సిఫార్సు కోడ్ అందింది") : (refInfo?.ok && refInfo?.referrer_name ? `Referred by ${refInfo.referrer_name}` : "Referral code received")}
                </div>
                <div role="status" aria-live="polite" className="text-[11px] sm:text-xs font-bold mt-0.5 opacity-90">
                  {refInfo?.ok
                    ? te
                      ? refInfo.bonus_credits === 0
                        ? "సిఫార్సు కోడ్ నిర్ధారణ అయింది. అదనపు పరిచయ రిక్వెస్ట్‌లు: 0. ఈ కోడ్‌కు అదనపు ప్రయోజనం లేదు."
                        : `సిఫార్సు కోడ్ నిర్ధారణ అయింది. నమోదు సమయంలో ఈ కోడ్ చెల్లుబాటుగా జతైతే +${refInfo.bonus_credits} అదనపు పరిచయ రిక్వెస్ట్‌లు పొందవచ్చు. ఇవి నగదు కావు; సంప్రదింపు వివరాలను చూపించవు.`
                      : refInfo.bonus_credits === 0
                        ? "The server verified this referral code. Bonus request credits: 0. This code has no bonus benefit."
                        : `The server verified this referral code. You are eligible for +${refInfo.bonus_credits} bonus interest-request credits when a valid referral is attached during registration. Credits are not cash and do not unlock contact details.`
                    : referralState === "checking"
                      ? T("సిఫార్సు కోడ్‌ను తనిఖీ చేస్తున్నాం.", "Checking the referral code.")
                      : referralState === "invalid"
                        ? T("ఈ సిఫార్సు కోడ్‌ను నిర్ధారించలేదు. సిఫార్సు లేకుండానే రిజిస్టర్ చేసుకోవచ్చు.", "This referral code was not validated. You can register without a referral.")
                        : T("సిఫార్సు కోడ్‌ను తనిఖీ చేయలేకపోయాం. అదనపు పరిచయాల అర్హత ఇంకా నిర్ధారణ కాలేదు.", "We could not check the referral code. Bonus request-credit eligibility is not confirmed.")}
                </div>
              </div>
            </div>
            <span className="px-3 py-1 bg-[#5C0822] text-white text-[11px] font-black rounded-full self-start sm:self-auto max-w-full break-words shadow-xs">
              {refInfo?.ok ? (te
                ? refInfo.bonus_credits === 0 ? "అదనపు పరిచయ రిక్వెస్ట్‌లు: 0" : `+${refInfo.bonus_credits} అదనపు పరిచయ రిక్వెస్ట్‌లకు అర్హత`
                : refInfo.bonus_credits === 0 ? "Bonus request credits: 0" : `Eligible for +${refInfo.bonus_credits} bonus request credits`) : referralState === "checking" ? T("తనిఖీ చేస్తున్నాం", "Checking") : T("నిర్ధారణ కాలేదు", "Not confirmed")}
            </span>
            {!refInfo && referralState !== "checking" && <button type="button" className="min-h-11 rounded-xl border border-[#5C0822]/30 px-3 py-2 text-xs font-bold" onClick={() => { void checkRegistrationReferral(refLocked, "validate"); }}>{T("కోడ్‌ను మళ్లీ తనిఖీ చేయండి", "Check the code again")}</button>}
          </div>
        )}

        {/* Draft Restore Alert */}
        {draftFound && (
          <div className="bg-amber-50 border border-gold/40 rounded-2xl p-3 sm:p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2 shadow-xs">
            <div className="text-xs text-amber-950 font-bold flex items-center gap-2">
              <Save aria-hidden="true" className="mv-registration-result-icon" />
              <span>
                <span>{T(`మీరు మునుపు పూరించిన వివరాలు అందుబాటులో ఉన్నాయి (${savedAt}).`, `A saved draft is available (${savedAt}).`)}</span>
                <span className="block mt-0.5 text-[10px] font-medium">{T("వివరాలు ఈ పరికరంలో మాత్రమే సేవ్ అవుతాయి. ఫోటో ఫైల్, పాస్‌వర్డ్, సమ్మతి సేవ్ కావు; కొనసాగించేటప్పుడు ఫోటోను మళ్లీ ఎంచుకుని అనుమతిని నిర్ధారించండి.", "Details are saved on this device only. Photo files, passwords, and consent are not saved; reselect your photo and confirm permission when you resume.")}</span>
              </span>
            </div>
            {/* The row claims its max-content width: the amber bar is 1120px wide at 1280 and
                used 165.67 of them, so the space was there and the row was the thing giving it
                up. Without shrink-0 the row is a shrinkable flex item whose buttons carry
                min-width:0 and overflow-wrap:anywhere, so a label broke mid-word instead of the
                row widening. One cause, one rule - the buttons keep their own sizing. */}
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={resumeDraft}
                className="px-3 py-1.5 rounded-xl maroon-gradient text-white text-xs font-bold hover:brightness-105 transition min-h-11"
              >
                {T("కొనసాగించండి", "Resume")}
              </button>
              <button
                type="button"
                onClick={clearDraft}
                className="px-3 py-1.5 rounded-xl bg-white border border-slate-200 text-slate-700 text-xs font-bold hover:bg-slate-50 transition min-h-11"
              >
                {T("కొత్తగా ప్రారంభించండి", "Start new")}
              </button>
            </div>
          </div>
        )}
        <p className="text-[10px] text-slate-500">{T("ఆటో-సేవ్ వివరాలు ఈ పరికరంలోని బ్రౌజర్‌లో మాత్రమే ఉంటాయి. ఫోటో ఫైల్, పాస్‌వర్డ్, సమ్మతి నిల్వ చేయబడవు; మళ్లీ తెరిచినప్పుడు ఫోటోను ఎంచుకుని అనుమతిని నిర్ధారించండి.", "Draft details stay in this browser on this device. Photo files, passwords, and consent choices are not saved; reselect your photo and confirm permission when you resume.")}</p>

        {/* Validation Errors Box */}
        {busy && (
          <div className="rounded-2xl border border-maroon/20 bg-maroon/[0.03] p-3" role="status" aria-live="polite" aria-busy="true">
            <div className="flex items-center justify-between gap-3 text-xs font-bold text-maroon">
              <span>{T("ఫోటో మరియు ప్రొఫైల్ సురక్షితంగా అప్‌లోడ్ చేస్తున్నాం…", "Uploading your photo and profile securely…")}</span>
              <span>{submitProgress}%</span>
            </div>
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-200" aria-hidden="true">
              <div className="h-full rounded-full bg-maroon transition-[width] duration-200" style={{ width: `${Math.max(4, submitProgress)}%` }} />
            </div>
            <p className="mt-1 text-[11px] text-slate-600">
              {T("విండో మూసేయకండి. విఫలమైతే మీ వివరాలు మరియు ఫోటో ఇక్కడే ఉంటాయి; మళ్లీ ప్రయత్నించవచ్చు.", "Keep this window open. If the upload fails, your details and photo remain here so you can retry safely.")}
            </p>
          </div>
        )}

        {errs.length > 0 && (
          <div
            ref={errSummaryRef}
            tabIndex={-1}
            role="alert"
            aria-live="assertive"
            aria-atomic="true"
            className="bg-rose-50 border border-rose-300 rounded-2xl p-4 space-y-1 shadow-xs animate-shake focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-400"
          >
            <div className="text-xs font-black text-rose-800 flex items-center gap-1.5">
              <TriangleAlert aria-hidden="true" className="mv-registration-result-icon" />
              {/* The heading states the count, so the list can be compact without the member
                  losing how much is wrong. No line is hidden, shortened or collapsed. */}
              <span>{T(`${errs.length} వివరాలు సరిచూడాలి:`, `${errs.length} ${errs.length === 1 ? "detail needs" : "details need"} attention:`)}</span>
            </div>
            {/* Capped to a share of the viewport and scrolled inside itself, with tabIndex so
                a keyboard user can scroll it. At 390 an empty submit used to make the alert
                698px tall in an 844px viewport (956px at 200% text), pushing every field off
                the screen; the cap keeps the fields in view while every line stays reachable.
                THE COST, STATED RATHER THAN GLOSSED: the region is one Tab stop and each of
                the sixteen links inside it is another, so traversing the alert takes
                seventeen presses and leaving it takes eighteen. A member who already knows
                which field is wrong pays all of them to get past a summary that exists to
                help them. That is the price of sixteen links being sixteen ways in, and the
                one-stop alternative - a single stop with arrow-key movement inside it - is
                recorded as a design question, not decided here. */}
            <div className="relative">
            <div
              ref={errListRef}
              tabIndex={0}
              role="group"
              aria-label={T("తప్పుల జాబితా", "List of problems")}
              data-error-list=""
              className="max-h-[34vh] overflow-y-auto pr-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-400 focus-visible:ring-offset-1 rounded-lg"
            >
              {errs.map((entry, idx) => (
                <div key={`${entry.field}-${idx}`} className="text-[11.5px] leading-snug text-rose-900 telugu font-medium pl-4">
                  <a
                    href={`#${entry.targetId}`}
                    data-summary-field={entry.field}
                    onClick={(e) => { e.preventDefault(); focusFieldFromSummary(entry); }}
                    className="underline decoration-rose-300 decoration-1 underline-offset-2 hover:decoration-rose-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-400 focus-visible:ring-offset-1 rounded"
                  >
                    • {entry.message}
                  </a>
                </div>
              ))}
            </div>
            {/* A cap that ends on a line boundary reads as a complete list. The fade only
                appears when the list really is longer than the box, so it never implies more
                when there is no more - and it is aria-hidden, because it carries no meaning
                a screen reader needs. */}
            {errListScrolls ? (
              <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 bottom-0 h-6 rounded-b-lg bg-gradient-to-t from-rose-50 to-transparent" />
            ) : null}
            </div>
          </div>
        )}

        {/* ============================================================== */}
        {/* MODE 1: QUICK REGISTRATION                                  */}
        {/* ============================================================== */}
        {regMode === "quick" ? (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-8 bg-white rounded-3xl border-2 border-gold/40 shadow-xl p-5 sm:p-7 space-y-6">
              {/* Header */}
              <div className="border-b border-slate-100 pb-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h2 className="text-lg font-black text-maroon flex items-center gap-2">
                    <Zap aria-hidden="true" className="mv-registration-result-icon" />
                    <span>{T("ఉచిత త్వరిత నమోదు", "Free quick registration")}</span>
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {T("ఇవి మాత్రమే: ఎవరి కోసం, పేరు, పుట్టిన తేదీ, ఎత్తు, వైవాహిక స్థితి, కుటుంబ రకం, మతం & సమాజం, ప్రాంతం, మీ గురించి, మీరు ఏం కోరుకుంటున్నారు, ఫోన్, పాస్‌వర్డ్, ఫోటో. ఇవి లేకుండా ప్రొఫైల్ రివ్యూకి పంపలేము; మిగతా వివరాలు తర్వాత జోడించవచ్చు.", "Just these: who it is for, name, date of birth, height, marital status, family type, religion and community, location, about you, what you are looking for, phone, password and photo. The profile cannot go for review without them; everything else can be added later.")}
                  </p>
                </div>

              </div>

              <div className="space-y-1.5">
                  <label htmlFor="quick-religion" className="text-xs font-bold text-slate-800">{T("మతం", "Religion")} *</label>
                  <select
                    name="quick-religion"
                    id="quick-religion"
                    aria-required="true"
                    aria-invalid={errFor("religion") ? true : undefined}
                    aria-describedby={errFor("religion") ? "reg-error-religion" : undefined}
                    value={f.religion}
                    onChange={(e) => setReligion(e.target.value)}
                    className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                  >
                    <option value="">{T("మతం ఎంచుకోండి", "Select a religion")}</option>
                    {RELIGIONS.map((religion) => <option key={religion} value={religion}>{te ? RELIGION_LABELS[religion] : religion}</option>)}
                  </select>
                  {errFor("religion") && <p id="reg-error-religion" className="text-[11px] font-bold text-rose-700">{errFor("religion")}</p>}
                </div>

              {/* Who is registering — asked before the name so the labels can speak to them. */}
              <div className="space-y-1.5">
                <label className="text-xs font-bold text-slate-800">{T("ఎవరి కోసం ప్రొఫైల్ రిజిస్టర్ చేస్తున్నారు?", "Who are you registering?")}</label>
                {/* ONE ELEMENT CARRIES BOTH THE INVALID STATE AND THE SENTENCE THAT EXPLAINS IT,
                    and that is a contract two specs enforce rather than a preference. Each of
                    them enumerates [aria-invalid="true"] and reads THAT element's
                    aria-describedby: register-error-announcement asserts every invalid element's
                    description resolves and has text, and register-summary-links asserts each
                    summary line matches the error text reached through an invalid element's
                    description. Split them - invalid on this group, description on the buttons -
                    and both go red, one in each shard. So the group carries aria-invalid,
                    aria-describedby, an id and tabindex="0"; the buttons carry aria-pressed only.
                    role="group" and not "radiogroup": the buttons are toggles with aria-pressed,
                    and a radiogroup containing toggles would misdescribe its children. tabindex
                    is 0 rather than -1 because summary-focus.mjs excludes [tabindex="-1"] from
                    its focusable selector, so a -1 group is skipped and the helper falls through
                    to the first button again, which is the defect this replaced. */}
                <div
                  className="grid grid-cols-2 sm:grid-cols-3 gap-2"
                  role="group"
                  id="reg-field-gender"
                  tabIndex={0}
                  aria-invalid={errFor("gender") ? true : undefined}
                  aria-describedby={errFor("gender") ? "reg-error-gender" : undefined}
                >
                  {REGISTRANT_OPTIONS.map((option) => (
                    <button
                      key={option.v}
                      type="button"
                      onClick={() => setRegistrant(option.v)}
                      aria-pressed={f.registrant === option.v}
                      className={`rounded-xl border-2 px-2 py-2 text-xs font-bold transition-all ${f.registrant === option.v ? "border-maroon bg-maroon-soft text-maroon ring-2 ring-maroon/20" : "border-slate-200 bg-white text-slate-700 hover:border-maroon/40"}`}
                    >
                      {T(option.te, option.en)}
                    </button>
                  ))}
                </div>
                {errFor("gender") && <p id="reg-error-gender" className="text-[11px] font-bold text-rose-700">{errFor("gender")}</p>}
              </div>

              {/* 1. Profile type. When the registrant answer already says it, show it
                  once as a read-only line instead of asking the same question twice. */}
              {derivedGender ? (
                <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-700">
                  {te ? `ప్రొఫైల్: ${derivedGender === "Groom" ? "వరుడు" : "వధువు"} — పైన ఎంచుకున్నదాని నుంచి తీసుకోబడింది.` : `Profile: ${derivedGender === "Groom" ? "Groom" : "Bride"} — set from your answer above.`}
                </div>
              ) : (
              <div className="space-y-1.5">
                <label className="text-xs font-bold text-slate-800">
                  {T("ప్రొఫైల్ ఎవరిది?", "Whose profile is this?")} <span className="text-rose-600 font-black">*</span>
                </label>
                <div className="grid grid-cols-2 gap-3">
                  {[
                    { v: "Bride", l: te ? "వధువు" : "Bride" },
                    { v: "Groom", l: te ? "వరుడు" : "Groom" },
                  ].map((g) => (
                    <button
                      key={g.v}
                      type="button"
                      onClick={() => setGender(g.v)}
                      aria-pressed={f.gender === g.v}
                      className={`rounded-2xl border-2 p-3 text-center transition-all ${
                        f.gender === g.v
                          ? "border-maroon bg-maroon-soft shadow-sm ring-2 ring-maroon/20"
                          : "border-slate-200 bg-white hover:border-maroon/40"
                      }`}
                    >
                      <div className="text-2xl"><UserRound aria-hidden="true" className="mx-auto h-7 w-7" /></div>
                      <div className="font-black text-xs text-maroon mt-1">{g.l}</div>
                    </button>
                  ))}
                </div>
              </div>
              )}

              {LISTED_BY_ASKED.includes(String(f.registrant || "")) && (
                <ListedByField value={String(f.profile_for || "")} onChange={(v) => set("profile_for", v)} />
              )}

              {/* 2. Full Name */}
              <TextField
                id="reg-field-full-name"
                label={profileNameCopy(String(f.registrant || ""), te).label}
                value={f.full_name}
                onChange={(v) => set("full_name", v)}
                error={errFor("full_name")}
                hint={T("2 నుంచి 60 అక్షరాలు. ఆంగ్లం లేదా తెలుగు అక్షరాలు, ఖాళీలు, చుక్క, అపోస్ట్రఫీ లేదా హైఫన్ మాత్రమే.", "2–60 characters. English or Telugu letters, spaces, periods, apostrophes or hyphens only.")}
                required
                placeholder={profileNameCopy(String(f.registrant || ""), te).placeholder}
              />

              {/* 3. DOB — day/month/year selects, with the age echoed back as text. */}
              <DobFields
                id="reg-field-dob"
                error={errFor("dob")}
                value={f.dob}
                onChange={(v) => set("dob", v)}
                minAge={f.gender === "Groom" ? 21 : 18}
              />

              {/* The five fields the review gate requires that the quick form used to
                  skip. Leaving them out did not make registration shorter in the end: it
                  produced a draft the gate refuses, and the member met the wall later
                  instead of here. Marital status is the one that matters most - a blank
                  one matches no marital filter, so the member is invisible in search. */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <label htmlFor="quick-height" className="text-xs font-bold text-slate-800">{T("ఎత్తు", "Height")} <span className="text-rose-600 font-black">*</span></label>
                  <select
                    name="quick-height"
                    id="quick-height"
                    aria-required="true"
                    aria-invalid={errFor("height") ? true : undefined}
                    aria-describedby={errFor("height") ? "reg-error-height" : undefined}
                    value={f.height}
                    onChange={(e) => set("height", e.target.value)}
                    className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                  >
                    <option value="">{T("ఎత్తు ఎంచుకోండి", "Select your height")}</option>
                    {HEIGHTS.map((h) => <option key={h} value={h}>{heightLabel(h, te)}</option>)}
                  </select>
                  {errFor("height") && <p id="reg-error-height" className="text-[11px] font-bold text-rose-700">{errFor("height")}</p>}
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="quick-marital" className="text-xs font-bold text-slate-800">{T("వైవాహిక స్థితి", "Marital status")} <span className="text-rose-600 font-black">*</span></label>
                  <select
                    name="quick-marital"
                    id="quick-marital"
                    aria-required="true"
                    aria-invalid={errFor("marital_status") ? true : undefined}
                    aria-describedby={errFor("marital_status") ? "reg-error-marital" : undefined}
                    value={f.marital_status}
                    onChange={(e) => set("marital_status", e.target.value)}
                    className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                  >
                    <option value="">{T("వైవాహిక స్థితి ఎంచుకోండి", "Select marital status")}</option>
                    {MARITAL_STATUS_FILTER_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>{te ? option.te : option.en}</option>
                    ))}
                  </select>
                  {errFor("marital_status") && <p id="reg-error-marital" className="text-[11px] font-bold text-rose-700">{errFor("marital_status")}</p>}
                </div>
              </div>

              {/* Optional on purpose: a required select of seven languages plus Other is the
                  one field on this form that could stop a real member registering, and a blank
                  is not a wrong answer while a guessed Telugu is. Not gated on religion either -
                  language is not a rite, so every member is asked, Hindu, Muslim or Christian. */}
              <div className="space-y-1.5">
                <label htmlFor="quick-mother-tongue" className="text-xs font-bold text-slate-800">{T("మాతృభాష", "Mother tongue")}</label>
                <select
                  name="quick-mother-tongue"
                  id="quick-mother-tongue"
                  value={mtOther ? "Other" : String(f.mother_tongue || "")}
                  onChange={(e) => {
                    const value = e.target.value;
                    if (value === "Other") { setMtOther(true); set("mother_tongue", ""); return; }
                    setMtOther(false); set("mother_tongue", value);
                  }}
                  className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                >
                  <option value="">{T("మాతృభాష ఎంచుకోండి (తప్పనిసరి కాదు)", "Select mother tongue (optional)")}</option>
                  {MOTHER_TONGUE_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>{te ? `${option.te} (${option.value})` : option.value}</option>
                  ))}
                  <option value="Other">{T("ఇతర", "Other")}</option>
                </select>
                {mtOther && (
                  <input
                    name="quick-mother-tongue-other"
                    aria-label={T("మాతృభాష పేరు రాయండి", "Type your mother tongue")}
                    value={String(f.mother_tongue || "")}
                    onChange={(e) => set("mother_tongue", e.target.value.slice(0, 60))}
                    maxLength={60}
                    placeholder={T("ఉదా: లంబాడీ, కొంకణి", "e.g. Lambadi, Konkani")}
                    className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                  />
                )}
                <p className="text-[11px] text-slate-500">{T("తప్పనిసరి కాదు — తర్వాత మీ ప్రొఫైల్‌లో మార్చుకోవచ్చు.", "Optional - you can change it later on your profile.")}</p>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="quick-family-type" className="text-xs font-bold text-slate-800">{T("కుటుంబ రకం", "Family type")} <span className="text-rose-600 font-black">*</span></label>
                <select
                  name="quick-family-type"
                  id="quick-family-type"
                  aria-required="true"
                  aria-invalid={errFor("family_type") ? true : undefined}
                  aria-describedby={errFor("family_type") ? "reg-error-family-type" : undefined}
                  value={f.family_type}
                  onChange={(e) => set("family_type", e.target.value)}
                  className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                >
                  <option value="">{T("కుటుంబ రకం ఎంచుకోండి", "Select family type")}</option>
                  {FAMILY_TYPES.map((value) => <option key={value} value={value}>{value === "Joint" ? T("ఉమ్మడి కుటుంబం", "Joint family") : T("చిన్న కుటుంబం", "Nuclear family")}</option>)}
                </select>
                {errFor("family_type") && <p id="reg-error-family-type" className="text-[11px] font-bold text-rose-700">{errFor("family_type")}</p>}
              </div>

              <div className="space-y-1.5">
                <label htmlFor="quick-about" className="text-xs font-bold text-slate-800">{T("మీ గురించి", "About you")} <span className="text-rose-600 font-black">*</span></label>
                <textarea
                  name="quick-about"
                  id="quick-about"
                  rows={3}
                  maxLength={1200}
                  aria-required="true"
                  aria-invalid={errFor("about_myself") ? true : undefined}
                  aria-describedby={errFor("about_myself") ? "reg-error-about" : undefined}
                  value={f.about_myself}
                  onChange={(e) => set("about_myself", e.target.value)}
                  placeholder={T("2-3 వాక్యాలు: మీరు ఏం చేస్తారు, కుటుంబం, మీకు నచ్చినవి.", "Two or three lines: what you do, your family, what you enjoy.")}
                  className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                />
                {errFor("about_myself") && <p id="reg-error-about" className="text-[11px] font-bold text-rose-700">{errFor("about_myself")}</p>}
              </div>

              <div className="space-y-1.5">
                <label htmlFor="quick-expectations" className="text-xs font-bold text-slate-800">{T("మీరు ఏం కోరుకుంటున్నారు", "What you are looking for")} <span className="text-rose-600 font-black">*</span></label>
                <textarea
                  name="quick-expectations"
                  id="quick-expectations"
                  rows={3}
                  maxLength={1200}
                  aria-required="true"
                  aria-invalid={errFor("expectations") ? true : undefined}
                  aria-describedby={errFor("expectations") ? "reg-error-expectations" : undefined}
                  value={f.expectations}
                  onChange={(e) => set("expectations", e.target.value)}
                  placeholder={T("మీరు ఎలాంటి జీవిత భాగస్వామిని కోరుకుంటున్నారు.", "The kind of partner you are looking for.")}
                  className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                />
                {errFor("expectations") && <p id="reg-error-expectations" className="text-[11px] font-bold text-rose-700">{errFor("expectations")}</p>}
              </div>

              {/* Community & sub-community follow the selected religion. */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">

                <SearchSelect
                  id="reg-field-caste"
                  label={community.field}
                  options={casteOpts}
                  value={f.caste}
                error={errFor("caste")}
                  onChange={setCaste}
                  required
                  disabled={!f.religion}
                  teMap={CASTE_TELUGU}
                  placeholder={community.placeholder}
                  hint={casteLoading ? "సమాజాల జాబితా లోడ్ అవుతోంది…" : casteListOffline ? "ఆఫ్‌లైన్ జాబితా ఉపయోగిస్తున్నాం; జాబితా పూర్తి కాకపోతే ‘ఇతర / మీరే రాసుకున్నది’ ఎంచుకోండి." : "మతాన్ని బట్టి జాబితా మారుతుంది. జాబితాలో లేకపోతే ‘ఇతర / మీరే రాసుకున్నది’ ఎంచుకోండి."}
                />
              </div>
              {f.caste === "Other / self-described" && (
                <TextField
                  id="reg-field-caste-custom"
                  label={community.custom}
                  value={f.caste_custom}
                error={errFor("caste_custom")}
                  onChange={(v) => set("caste_custom", v)}
                  required
                  maxLength={100}
                  placeholder={T("మీరు ఉపయోగించే పేరు నమోదు చేయండి", "Enter the name you use")}
                />
              )}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {subcasteOpts.length ? (
                  <SearchSelect
                    label={community.subField}
                    options={subcasteOpts}
                    value={f.sub_caste}
                    onChange={setSubcaste}
                    teMap={String(f.religion || "") === "Christian" ? DENOMINATION_TELUGU : undefined}
                    placeholder={community.subPlaceholder}
                    hint={subcasteLoading ? "ఉపకులాల జాబితా లోడ్ అవుతోంది…" : subcasteListOffline ? "ఆఫ్‌లైన్ జాబితా ఉపయోగిస్తున్నాం; సరైనది లేకపోతే ఇతర / మీరే రాసుకున్నది ఎంచుకోండి." : "జాబితాలో సరైన పేరు లేకపోతే ఇతర / మీరే రాసుకున్నది ఎంచుకోండి."}
                  />
                ) : (
                  <TextField
                    label={community.subField}
                    value={f.sub_caste}
                    onChange={(v) => set("sub_caste", v)}
                    maxLength={100}
                    placeholder={T("వర్తిస్తే మీ స్వంత వివరణ నమోదు చేయండి", "Enter your own description if it applies")}
                    hint="ఈ వివరానికి సిద్ధంగా ఉన్న జాబితా లేదు; మీరు స్వయంగా నమోదు చేయవచ్చు."
                  />
                )}
                {f.sub_caste === "Other / self-described" && (
                  <TextField
                    id="reg-field-sub-caste-custom"
                    label={community.subCustom}
                    value={f.sub_caste_custom}
                error={errFor("sub_caste_custom")}
                    onChange={(v) => set("sub_caste_custom", v)}
                    required
                    maxLength={100}
                    placeholder={T("మీరు ఉపయోగించే పేరు నమోదు చేయండి", "Enter the name you use")}
                  />
                )}
              </div>

              {/* 4.5. Education & Profession */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 bg-slate-50/70 p-3 rounded-2xl border border-slate-200">
                <div className="space-y-1.5">
                  {/* The form requires education (validateStep refuses without it, and the
                      full form labels it required). This label said optional, so a member
                      read "optional", skipped it, and was stopped at submit. */}
                  <label className="text-xs font-bold text-slate-800">{T("విద్యార్హత", "Education")} *</label>
                  <select aria-label={te ? "విద్యార్హత" : "Education"}
                    name="education-quick"
                        aria-required="true"
                    aria-invalid={errFor("education") ? true : undefined}
                    id="reg-field-education"
                    aria-describedby={errFor("education") ? "reg-error-education" : undefined}
                    value={f.education}
                    onChange={(e) => set("education", e.target.value)}
                    className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                  >
                    <option value="">{T("విద్యార్హత ఎంచుకోండి", "Select education")}</option>
                    {EDUCATIONS.map((e) => (
                      <option key={e} value={e}>
                        {te ? (EDUCATION_TELUGU[e] || e) : e}
                      </option>
                    ))}
                  </select>
                  {errFor("education") && <p id="reg-error-education" className="text-[11px] font-bold text-rose-700">{errFor("education")}</p>}
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-slate-800">{T("ఉద్యోగం / హోదా (ఐచ్ఛికం)", "Job title (optional)")}</label>
                  <select aria-label={te ? "ఉద్యోగం" : "Occupation"}
                    name="occupation-quick"
                    aria-invalid={errFor("job") ? true : undefined}
                    id="reg-field-job"
                    aria-describedby={errFor("job") ? "reg-error-job" : undefined}
                    value={f.job}
                    onChange={(e) => set("job", e.target.value)}
                    className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                  >
                    <option value="">{T("ఉద్యోగం ఎంచుకోండి (ఐచ్ఛికం)", "Select occupation (optional)")}</option>
                    {/* Homemaker describes a woman's work — never offered for a Groom. */}
                    {!isGroomGender(f.gender) && (
                      <option value="Housewife / Homemaker (గృహిణి)">{te ? HOMEMAKER_LABEL.te : HOMEMAKER_LABEL.en}</option>
                    )}
                    <option value="Software Engineer">{T("సాఫ్ట్వేర్ ఇంజనీర్", "Software Engineer / IT")}</option>
                    <option value="Govt Employee (Central / State)">{T("ప్రభుత్వ ఉద్యోగం", "Govt Employee / PSU")}</option>
                    <option value="Bank Officer / PO / Manager">{T("బ్యాంక్ ఉద్యోగం", "Bank Officer / Finance")}</option>
                    <option value="Doctor / Physician">{T("డాక్టర్", "Doctor / Healthcare")}</option>
                    <option value="Teacher / School Faculty">{T("టీచర్", "Teacher / Professor")}</option>
                    <option value="Business Owner / Entrepreneur">{T("వ్యాపారం / సొంత ఉద్యోగం", "Business / Self Employed")}</option>
                    <option value="Farmer / Farm Owner">{T("రైతు", "Farmer / Agriculture")}</option>
                    <option value="Private Sector">{T("ప్రైవేట్ ఉద్యోగం", "Private Sector Professional")}</option>
                    <option value="Not Working / Student">{T("విద్యార్థి / ఉద్యోగం వెతుకుతున్నారు", "Student / Looking for Job")}</option>
                  </select>
                  {errFor("job") && <p id="reg-error-job" className="text-[11px] font-bold text-rose-700">{errFor("job")}</p>}
                </div>
              </div>

              {/* 5. State & District */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-slate-800">{T("రాష్ట్రం", "State")} *</label>
                  <select aria-label={te ? "రాష్ట్రం" : "State"}
                    id="reg-field-state"
                    name="state-quick"
                        aria-required="true"
                    aria-invalid={errFor("state") ? true : undefined}
                    aria-describedby={errFor("state") ? "reg-error-state" : undefined}
                    value={f.state}
                    onChange={(e) => {
                      set("state", e.target.value);
                      set("district", "");
                    }}
                    className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-bold"
                  >
                    <option value="">{T("రాష్ట్రం ఎంచుకోండి", "Select state")}</option>
                    <option value="TS">{T("తెలంగాణ", "Telangana")}</option>
                    <option value="AP">{T("ఆంధ్రప్రదేశ్", "Andhra Pradesh")}</option>
                    <option value="Other">{T("ఇతర రాష్ట్రం / NRI", "Other state or NRI location")}</option>
                  </select>
                  {errFor("state") && <p id="reg-error-state" className="text-[11px] font-bold text-rose-700">{errFor("state")}</p>}
                </div>

                <SearchSelect
                  id="reg-field-district"
                  label="జిల్లా / నగరం (District / City)"
                  options={DISTRICTS_BY_STATE[f.state] || []}
                  value={f.district}
                error={errFor("district")}
                  onChange={(v) => set("district", v)}
                  required
                  disabled={!f.state}
                  teMap={DISTRICT_TELUGU}
                  placeholder={T("జిల్లా ఎంచుకోండి…", "Select a district…")}
                />
              </div>

              {/* 6. Phone & Password */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">

                <TextField
                  label={te ? "ఈమెయిల్" : "Email"}
                  value={f.email || ""}
                  onChange={(v) => set("email", v.trim().toLowerCase())}
                  type="email"
                  placeholder="your.email@example.com"
                  hint={te ? "ఇది ఐచ్ఛికం. వెరిఫై చేస్తేనే పాస్‌వర్డ్ రికవరీ పనిచేస్తుంది. ఈమెయిల్ ఇవ్వకపోతే, పాస్‌వర్డ్ మర్చిపోతే ఆటోమేటిక్ రికవరీ ఉండదు." : "Optional. Verify it for recovery. Without verified email, a forgotten password has no automatic recovery while phone OTP is unavailable."}
                />
                <TextField
                  id="reg-field-phone"
                  label={te ? "ఫోన్ నంబర్ (10 అంకెలు)" : "Mobile number (10 digits)"}
                  inputMode="tel"
                  value={f.phone}
                error={errFor("phone")}
                  onChange={(v) => set("phone", v.replace(/\D/g, "").slice(0, 10))}
                  required
                  maxLength={10}
                  placeholder={te ? "10 అంకెల ఫోన్ నంబర్" : "10-digit mobile number"}
                  hint={te ? "ఈ నంబర్ మీ ప్రొఫైల్‌లో లేదా వెతుకుడులో ఎవరికీ కనిపించదు. సంప్రదింపు వివరాలు పరస్పర సమ్మతి తర్వాతే పంచబడతాయి." : "This number is not shown on your profile or in search. Contact details are shared only after both sides agree."}
                />
                <div className="space-y-1.5 relative">
                  <label className="text-xs font-bold text-slate-800 flex items-center justify-between">
                    <span>{T("పాస్‌వర్డ్ (కనీసం 8 అక్షరాలు)", "Password (minimum 8 characters)")} <span className="text-rose-600 font-black">*</span></span>
                    <button
                      type="button"
                      onClick={() => setShowPw(!showPw)}
                      aria-label={showPw ? T("పాస్‌వర్డ్ దాచు", "Hide password") : T("పాస్‌వర్డ్ చూపించు", "Show password")}
                      style={{ minWidth: 64, flexShrink: 0 }}
                      className="min-h-11 whitespace-nowrap rounded-lg px-2 text-[11px] text-maroon font-bold"
                    >
                      {showPw ? T("దాచు", "Hide") : T("చూపించు", "Show")}
                    </button>
                  </label>
                  <input aria-label={T("పాస్‌వర్డ్ (కనీసం 8 అక్షరాలు)", "Password (minimum 8 characters)")}
                    id="new-password"
                    name="new-password"
                    aria-required="true"
                    aria-invalid={errFor("password") ? true : undefined}
                    aria-describedby={errFor("password") ? "reg-error-password" : undefined}
                    type={showPw ? "text" : "password"}
                    value={f.password || ""}
                    onChange={(e) => set("password", e.target.value)}
                    placeholder={T("కనీసం 8 అక్షరాలు", "At least 8 characters")}
                    className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs text-slate-900 font-medium focus:outline-none focus:border-maroon"
                  />
                  {errFor("password") && <p id="reg-error-password" className="text-[11px] font-bold text-rose-700">{errFor("password")}</p>}
                </div>
              </div>

              {/* Free-start nudge: registration and the first 3 requests are free */}
              <div className="text-xs text-slate-600 bg-amber-50/50 border border-gold/20 rounded-xl p-2.5 flex items-center justify-between">
                <span>{T(<><b>నమోదు ఉచితం</b> — మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం</>, <><b>Registration is free</b> — the first 3 interest requests are free</>)}</span>
                <Link href="/pricing" className="text-maroon font-bold underline text-xs shrink-0">
                  {T("ప్లాన్లు →", "Plans →")}
                </Link>
              </div>

              {/* Referral Code (Locked or Input) */}
              <div className="bg-amber-50/70 border border-gold/30 rounded-2xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
                <div>
                  <label className="font-bold text-maroon block">{T("సిఫార్సు కోడ్", "Referral code")}:</label>
                  <span className="text-slate-500 text-[11px]">{T("చెల్లుబాటు అయ్యే రెఫరల్ ద్వారా కొత్త సభ్యుడికి +1 ఆసక్తి రిక్వెస్ట్ క్రెడిట్ వస్తుంది; ఇది నగదు కాదు.", "A valid referral gives the new member +1 interest-request credit; it is not cash.")}</span>
                </div>
                <input
                  name="referral-code"
                  aria-label={te ? "రెఫరల్ కోడ్" : "Referral code"}
                  type="text"
                  value={f.referral_code || ""}
                  onChange={(e) => {
                    const code = e.target.value.toUpperCase();
                    set("referral_code", code);
                    void checkRegistrationReferral(code, "validate");
                  }}
                  placeholder={T("రిఫరల్ కోడ్ (ఐచ్ఛికం)", "Referral code (optional)")}
                  disabled={!!refLocked}
                  className="w-full sm:w-48 px-3 py-1.5 bg-white border border-gold/40 rounded-xl uppercase font-mono font-bold text-xs"
                />
              </div>

            {/* Free vs Paid Clarity Box */}
            <div className="bg-slate-50 p-4 rounded-2xl border border-slate-200 text-xs text-slate-700 space-y-1.5 clarity">
              <div className="font-black text-navy">
                <span>{T("ఉచిత రిజిస్ట్రేషన్ & గోప్యత", "Free registration and privacy")}</span>
              </div>
              <div className="text-slate-600 space-y-1">
                <div><b>{T("ఉచితంగా లభించేది:", "Included with FREE:")}</b> {T("ఉచిత రిజిస్ట్రేషన్, సభ్యులు అందించిన ప్రొఫైల్‌ల వెతుకుడు, 3 ఉచిత ఆసక్తి రిక్వెస్ట్లు.", "Free registration, search across member-submitted profiles, and 3 free interest requests.")}</div>
                <div><b>{T("ఉచితంగా లభించనిది:", "Not included:")}</b> {T("బహిరంగ ప్రొఫైల్/వెతుకుడు పేజీల్లో ఫోన్ నంబర్లు చూపించము. ప్రొఫైల్ యజమాని అంగీకరించాక అంగీకరించిన రిక్వెస్ట్ల పేజీలో సంప్రదింపు వివరాలు అందుబాటులోకి వస్తాయి; WhatsApp సందేశం చేరుతుందని హామీ లేదు. చెల్లింపు ప్లాన్ అంగీకారాన్ని దాటవేయదు.", "Phone numbers are not shown in public profile/search. After the profile owner accepts, contact details appear in the request you sent; the WhatsApp message may not arrive. A paid plan does not bypass consent.")}</div>
              </div>
            </div>

            {/* Reassurance Banner */}
            <div className="bg-slate-50 p-4 rounded-2xl border border-slate-200 text-xs text-slate-700 space-y-1">
              <div className="font-black text-navy flex items-center gap-1.5">
                <Lightbulb aria-hidden="true" className="mv-registration-result-icon" />
                <span>{T("ప్రొఫైల్ వివరాలు ఎప్పుడు పూర్తి చేయాలి?", "When can I complete my profile details?")}</span>
              </div>
              <p className="text-slate-600 leading-relaxed">
                {T(<>ఇప్పుడే ప్రాథమిక నమోదు పూర్తి చేయండి. తర్వాత మీ ఖాతాలో <strong className="text-maroon">&ldquo;My Profile&rdquo;</strong> ద్వారా చదువు, ఉద్యోగం, కుటుంబ వివరాలు పూర్తి చేయవచ్చు. మీ ఫోటో ఇప్పుడు సమర్పిస్తున్నాం; చూపించే ముందు రివ్యూ చేస్తారు.</>, <>Complete the basic registration now. Later, use <strong className="text-maroon">&ldquo;My Profile&rdquo;</strong> to add education, work, and family details. Your photo is submitted now and reviewed before it may be shown.</>)}
              </p>
            </div>

              <RequiredProfilePhoto
                file={photoFile}
                preview={photoPreview}
                info={photoInfo}
                error={photoError || photoServerError}
                preparing={photoPreparing}
                submitting={busy}
                photoPrivate={!!f.photo_private}
                photoConsent={!!f.photo_consent_confirmed}
                consentError={errFor("photo_consent")}
                requiredError={errFor("photo")}
                onChoose={selectProfilePhoto}
                onRetake={() => { setPhotoServerError(""); setPhotoServerReason(""); }}
                onRetry={() => { void executeSubmit(regMode === "quick"); }}
                retryBusy={busy}
                canRetry={photoServerReason === "FACE_CHECK_UNAVAILABLE"}
                onPrivacyChange={(isPrivate) => set("photo_private", isPrivate)}
                onPhotoConsentChange={(confirmed) => set("photo_consent_confirmed", confirmed)}
              />

              <ConsentNotice checked={!!f.consent_confirmed} onChange={(checked) => set("consent_confirmed", checked)} error={errFor("consent") || errFor("photo_consent")} />

              {/* Submit CTA */}
              {/* The form's default button: Enter in any field of quick registration
                  lands on the same call as this click. */}
              <NotReadyHint ready={formReady} held={hintHeld} te={te} />
              <button
                type="submit"
                disabled={busy || photoPreparing}
                aria-busy={!formReady || busy}
                className="w-full py-4 rounded-2xl gold-gradient text-maroon font-black text-sm sm:text-base shadow-gold hover:brightness-105 active:scale-98 transition flex items-center justify-center gap-2 disabled:opacity-50"
              >
                {busy || photoPreparing ? (
                  <>
                    <div className="w-5 h-5 border-3 border-maroon border-t-transparent rounded-full animate-spin" />
                    <span>{photoPreparing ? T("ఫోటో సిద్ధం చేస్తోంది…", "Preparing photo…") : T("ఫోటోతో నమోదు జరుగుతోంది…", "Submitting photo and creating your profile…")}</span>
                  </>
                ) : (
                  <>
                    <Rocket aria-hidden="true" className="mv-registration-result-icon" />
                    <span>{T("నా ప్రొఫైల్ సృష్టించండి", "Create my profile")}</span>
                  </>
                )}
              </button>
            </div>

            {/* Desktop Preview Column */}
            <div className="hidden lg:block lg:col-span-4 sticky top-28 space-y-4">
              <div className="bg-white rounded-3xl border border-gold/40 shadow-lg p-5 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                  <span className="text-xs font-black text-maroon flex items-center gap-1.5">
                    <Sparkles aria-hidden="true" className="mv-registration-result-icon" />
                    <span>{T("లైవ్ కార్డ్ నమూనా", "Live preview")}</span>
                  </span>
                  <span className="text-[10px] bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full font-bold">
                    Preview
                  </span>
                </div>

                <div className="space-y-3">
                  <div className="flex items-center gap-3">
                    <div className="w-16 h-20 rounded-2xl bg-amber-50 border border-gold/30 flex items-center justify-center text-3xl shadow-xs overflow-hidden shrink-0">
                      {photoPreview ? (
                        <Image src={photoPreview} alt={te ? "ఫోటో ముందస్తు చూపు" : "Profile photo preview"} width={64} height={80} unoptimized data-testid="profile-photo-preview" className="w-full h-full object-cover" />
                      ) : (
                        <span><UserRound aria-hidden="true" className="mv-registration-result-icon" /></span>
                      )}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="font-extrabold text-sm text-navy truncate">{f.full_name || T("మీ పేరు", "Your name")}</div>
                      <div className="text-xs font-bold text-maroon mt-0.5">
                        {f.gender === "Bride" ? (te ? "వధువు" : "Bride") : f.gender === "Groom" ? (te ? "వరుడు" : "Groom") : T("ప్రొఫైల్", "Profile")} • {f.age ? (te ? `${f.age} సం.` : `${f.age} years`) : T("పుట్టిన తేదీ తర్వాత వయస్సు", "Age after date of birth")}
                      </div>
                      <div className="text-[11px] text-slate-500 font-medium truncate mt-0.5">
                        {f.caste || community.fallback} {f.sub_caste ? `(${f.sub_caste})` : ""}
                      </div>
                    </div>
                  </div>

                  <div className="bg-slate-50 rounded-2xl p-3 space-y-1.5 text-xs text-slate-700 border border-slate-100">
                    <div className="flex items-center gap-1.5">
                      <MapPin aria-hidden="true" className="mv-registration-result-icon" />
                      <span className="font-medium truncate">{f.district || T("ప్రాంతం", "Location")}{f.state ? `, ${stateFullName(f.state, te)}` : ""}</span>
                    </div>
                  </div>
                </div>

                <div className="space-y-2 border-t border-slate-100 pt-3 text-xs text-slate-600">
                  <div className="flex items-center gap-2">
                    <span className="text-emerald-600 font-bold"><Check aria-hidden="true" className="h-4 w-4" /></span>
                    <span>{T("ఉచిత రిజిస్ట్రేషన్ & ప్రొఫైల్ ఐడీ", "Free registration and profile ID")}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-emerald-600 font-bold"><Check aria-hidden="true" className="h-4 w-4" /></span>
                    <span>{T("సంబంధాల వెతుకుడు అందుబాటులో ఉంది", "Search member-submitted profiles")}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-emerald-600 font-bold"><Check aria-hidden="true" className="h-4 w-4" /></span>
                    <span>{T("సంప్రదింపు వివరాలు పరస్పర సమ్మతి తర్వాతే పంచబడతాయి.", "Contact details are shared only after mutual consent.")}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        ) : (
          /* ============================================================== */
          /* MODE 2: 5-STEP COMPREHENSIVE REGISTRATION                   */
          /* ============================================================== */
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-8 space-y-5">
              <div className="bg-white rounded-3xl border border-gold/30 shadow-md p-4 sm:p-6 space-y-5">
                {/* Step Header */}
                <div className="mv-register-step-header border-b border-slate-100 pb-3 flex items-center justify-between gap-3">
                  <HeroBackdrop scene={REGISTER_STEP_SCENES[(step - 1) % REGISTER_STEP_SCENES.length]} />
                  <div>
                    <h2 className="text-base sm:text-lg font-black text-slate-900 flex items-center gap-2">
                      <stepMeta.icon aria-hidden="true" className="mv-registration-result-icon" />
                      <span>
                        {T(`దశ ${step} / 5: ${stepMeta.labelTe}`, `Step ${step} of 5: ${stepMeta.label}`)}
                      </span>
                    </h2>
                    <p className="text-xs text-slate-500 telugu mt-0.5">{te ? stepMeta.hint : stepMeta.hintEn}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => executeSubmit(true)}
                    disabled={busy || photoPreparing}
                    className="text-xs font-bold text-maroon bg-amber-50 px-3 py-1 rounded-full border border-gold/30 hover:bg-gold/20 min-h-11 disabled:cursor-wait disabled:opacity-60"
                  >
                    {T("ఇప్పుడే సబ్మిట్ చేయండి", "Submit now")}
                  </button>
                </div>

                {/* ---------------- STEP 1: BASIC DETAILS ---------------- */}
                {step === 1 && (
                  <div className="space-y-4">
                    <div className="space-y-1.5">
                      <label htmlFor="full-religion" className="text-xs font-bold text-slate-800">{T("మతం", "Religion")} *</label>
                      <select
                        name="full-religion"
                        id="full-religion"
                        aria-required="true"
                        value={f.religion}
                        onChange={(e) => setReligion(e.target.value)}
                        className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                      >
                        <option value="">{T("మతం ఎంచుకోండి", "Select a religion")}</option>
                        {RELIGIONS.map((religion) => <option key={religion} value={religion}>{te ? RELIGION_LABELS[religion] : religion}</option>)}
                      </select>
                    </div>

                    <div className="space-y-1.5">
                      <label className="text-[13px] font-bold text-slate-800">{T("ఎవరి కోసం ప్రొఫైల్ రిజిస్టర్ చేస్తున్నారు?", "Who are you registering?")}</label>
                      {/* Same wiring as the quick path: one element carries the invalid state and
                          the description, role="group", tabindex 0 so the summary helper can focus
                          it. See the comment on the quick path for why the split fails. */}
                      <div
                        className="grid grid-cols-2 sm:grid-cols-3 gap-2"
                        role="group"
                        id="reg-field-gender"
                        tabIndex={0}
                        aria-invalid={errFor("gender") ? true : undefined}
                        aria-describedby={errFor("gender") ? "reg-error-gender" : undefined}
                      >
                        {REGISTRANT_OPTIONS.map((option) => (
                          <button
                            key={option.v}
                            type="button"
                            onClick={() => setRegistrant(option.v)}
                            aria-pressed={f.registrant === option.v}
                            className={`rounded-xl border-2 px-2 py-2 text-xs font-bold transition-all ${f.registrant === option.v ? "border-maroon bg-maroon-soft text-maroon ring-2 ring-maroon/20" : "border-slate-200 bg-white text-slate-700 hover:border-maroon/40"}`}
                          >
                            {T(option.te, option.en)}
                          </button>
                        ))}
                      </div>
                      {errFor("gender") && <p id="reg-error-gender" className="text-[11px] font-bold text-rose-700">{errFor("gender")}</p>}
                    </div>

                    {derivedGender ? (
                      <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-700">
                        {te ? `ప్రొఫైల్: ${derivedGender === "Groom" ? "వరుడు" : "వధువు"} — పైన ఎంచుకున్నదాని నుంచి తీసుకోబడింది.` : `Profile: ${derivedGender === "Groom" ? "Groom" : "Bride"} — set from your answer above.`}
                      </div>
                    ) : (
                    <div className="space-y-1.5">
                      <label className="text-[13px] font-bold text-slate-800">
                        {T("ప్రొఫైల్ ఎవరిది?", "Whose profile is this?")} <span className="text-rose-600 font-black">*</span>
                      </label>
                      <div className="grid grid-cols-2 gap-3">
                        {[
                          { v: "Bride", l: te ? "వధువు" : "Bride" },
                          { v: "Groom", l: te ? "వరుడు" : "Groom" },
                        ].map((g) => (
                          <button
                            key={g.v}
                            type="button"
                            onClick={() => setGender(g.v)}
                            aria-pressed={f.gender === g.v}
                            className={`rounded-2xl border-2 p-3.5 text-center transition-all ${
                              f.gender === g.v
                                ? "border-maroon bg-maroon-soft shadow-sm ring-2 ring-maroon/20"
                                : "border-slate-200 bg-white hover:border-maroon/40"
                            }`}
                          >
                            <div className="text-3xl"><UserRound aria-hidden="true" className="mx-auto h-7 w-7" /></div>
                            <div className="font-black text-sm text-maroon mt-1 telugu">{g.l}</div>
                          </button>
                        ))}
                      </div>
                    </div>
                    )}

                    <TextField
                      id="reg-field-full-name"
                      label={profileNameCopy(String(f.registrant || ""), te).label}
                      value={f.full_name}
                      onChange={(v) => set("full_name", v)}
                error={errFor("full_name")}
                hint={T("2 నుంచి 60 అక్షరాలు. ఆంగ్లం లేదా తెలుగు అక్షరాలు, ఖాళీలు, చుక్క, అపోస్ట్రఫీ లేదా హైఫన్ మాత్రమే.", "2–60 characters. English or Telugu letters, spaces, periods, apostrophes or hyphens only.")}
                      required
                      placeholder={profileNameCopy(String(f.registrant || ""), te).placeholder}
                    />

                    <DobFields
                id="reg-field-dob"
                error={errFor("dob")}
                      value={f.dob}
                      onChange={(v) => set("dob", v)}
                      minAge={f.gender === "Groom" ? 21 : 18}
                    />

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div className="space-y-1.5">
                        <label className="text-xs font-bold text-slate-800">{T("ఎత్తు", "Height")} *</label>
                        <select aria-label={te ? "ఎత్తు" : "Height"}
                          name="height"
                        aria-required="true"
                          value={f.height}
                          onChange={(e) => set("height", e.target.value)}
                          className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                        >
                          <option value="">{T("ఎత్తు ఎంచుకోండి", "Select height")}</option>
                          {HEIGHTS.map((h) => (
                            <option key={h} value={h}>
                              {heightLabel(h, te)}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="space-y-1.5">
                        <label className="text-xs font-bold text-slate-800">{T("వైవాహిక స్టేటస్", "Marital status")} *</label>
                        <select aria-label={te ? "వైవాహిక స్టేటస్" : "Marital status"}
                          name="marital-status"
                        aria-required="true"
                          value={f.marital_status}
                          onChange={(e) => {
                            setF((prev) => ({ ...prev, marital_status: e.target.value, children: "" }));
                            setErrs([]);
                          }}
                          className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                        >
                          <option value="">{T("వైవాహిక స్టేటస్ ఎంచుకోండి", "Select marital status")}</option>
                          <option value="Pelli Kaledu">{T("పెళ్లి కాలేదు", "Never married")}</option>
                          <option value="Divorced">{T("విడాకులు", "Divorced")}</option>
                          <option value={f.gender === "Groom" ? "Widower" : "Widow"}>
                            {f.gender === "Groom" ? T("భార్య మరణించారు", "Widower") : T("భర్త మరణించారు", "Widow")}
                          </option>
                          <option value="Awaiting Divorce">{T("విడాకుల కోసం ఎదురుచూస్తున్నారు", "Awaiting divorce")}</option>
                          <option value="Separated">{T("విడిగా ఉంటున్నారు", "Separated")}</option>
                        </select>
                      </div>
                    </div>

                    {f.marital_status && !isNeverMarriedStatus(f.marital_status) && (
                      <div className="space-y-1.5">
                        <label className="text-xs font-bold text-slate-800">{T("పిల్లలు", "Children")} *</label>
                        <select aria-label={te ? "పిల్లలు" : "Children"}
                          id="reg-field-children"
                          name="children"
                          aria-invalid={errFor("children") ? true : undefined}
                          aria-describedby={errFor("children") ? "reg-field-children-error" : undefined}
                          aria-required={f.marital_status && !isNeverMarriedStatus(f.marital_status) ? true : undefined}
                          value={f.children}
                          onChange={(e) => set("children", e.target.value)}
                          className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                        >
                          <option value="">{T("పిల్లల సంఖ్య ఎంచుకోండి", "Select number of children")}</option>
                          {CHILDREN_OPTIONS.map((co) => (
                            <option key={co} value={co}>
                              {co === "None" ? T("పిల్లలు లేరు", "No children") : T(`${co} పిల్లలు`, `${co} ${Number(co) === 1 ? "child" : "children"}`)}
                            </option>
                          ))}
                        </select>
                        {errFor("children") && <p id="reg-field-children-error" className="text-[11px] font-bold text-rose-700">{errFor("children")}</p>}
                      </div>
                    )}



                    <div className="space-y-1.5">
                      <label className="text-xs font-bold text-slate-800">{T("శారీరక స్టేటస్", "Physical status")}</label>
                      <div className="flex flex-wrap gap-2">
                        {[
                          { v: "Normal", l: te ? "సాధారణం" : "Normal" },
                          { v: "Physically Challenged", l: te ? "దివ్యాంగులు" : "Physically challenged" },
                        ].map((p) => (
                          <button
                            key={p.v}
                            type="button"
                            onClick={() => set("physical_status", p.v)}
                            className={`px-3 py-1.5 rounded-xl text-xs font-bold transition border ${
                              f.physical_status === p.v ? "bg-maroon text-white border-maroon" : "bg-white text-slate-700 border-slate-200"
                            }`}
                          >
                            {p.l}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      {LISTED_BY_ASKED.includes(String(f.registrant || "")) && (
                        <ListedByField value={String(f.profile_for || "")} onChange={(v) => set("profile_for", v)} />
                      )}
                      <div className="space-y-1.5">
                        <label htmlFor="full-diet" className="text-xs font-bold text-slate-800">{T("ఆహారపు అలవాటు (ఐచ్ఛికం)", "Diet (optional)")}</label>
                        <select
                          name="full-diet"
                          id="full-diet"
                          value={f.diet}
                          onChange={(e) => set("diet", e.target.value)}
                          className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                        >
                          <option value="">{T("ఎంచుకోండి / తెలియజేయలేదు", "Select / not specified")}</option>
                          <option value="Vegetarian">{T("శాఖాహారం", "Vegetarian")}</option>
                          <option value="Non-Vegetarian">{T("మాంసాహారం", "Non-vegetarian")}</option>
                        </select>
                        <p className="text-[11px] text-slate-500">{T("ఎంచుకుంటే ఇది మీ పబ్లిక్ ప్రొఫైల్‌లో కనిపిస్తుంది.", "If selected, this is shown on your public profile.")}</p>
                      </div>
                    </div>
                  </div>
                )}

                {/* ---------------- STEP 2: CASTE & ASTROLOGY ---------------- */}
                {step === 2 && (
                  <div className="space-y-4">
                    {f.religion === "Hindu" && (<p className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] leading-5 text-amber-950">
                      {T("ఇక్కడి నక్షత్రం, రాశి, గోత్రం మరియు దోషం వివరాలు మీరు నమోదు చేసే ఐచ్ఛిక ప్రొఫైల్ వివరాలు మాత్రమే; ఇవి వెరిఫై చేసిన జాతకం లేదా పొందిక ఫలితం కాదు. అసలైన జాతక పత్రం కోసం నా ప్రొఫైల్‌లో పత్ర పరిశీలన ఉపయోగించండి.", "Nakshatram, rasi, gothram, and dosham here are optional member-entered profile references only; they are not a verified horoscope or compatibility result. Use document review from My Profile for a real horoscope document.")}
                    </p>)}
                    <SearchSelect
                      id="reg-field-caste"
                      label={community.field}
                      options={casteOpts}
                      value={f.caste}
                error={errFor("caste")}
                      onChange={setCaste}
                      required
                      disabled={!f.religion}
                      teMap={CASTE_TELUGU}
                      placeholder={community.placeholder}
                      hint={casteLoading ? "సమాజాల జాబితా లోడ్ అవుతోంది…" : casteListOffline ? "ఆఫ్‌లైన్ జాబితా ఉపయోగిస్తున్నాం; జాబితా పూర్తి కాకపోతే ‘ఇతర / మీరే రాసుకున్నది’ ఎంచుకోండి." : "మతాన్ని బట్టి జాబితా మారుతుంది. జాబితాలో లేకపోతే ‘ఇతర / మీరే రాసుకున్నది’ ఎంచుకోండి."}
                    />
                    {f.caste === "Other / self-described" && (
                      <TextField
                        label={community.custom}
                        value={f.caste_custom}
                error={errFor("caste_custom")}
                        onChange={(v) => set("caste_custom", v)}
                        required
                        maxLength={100}
                        placeholder={T("మీరు ఉపయోగించే పేరు నమోదు చేయండి", "Enter the name you use")}
                      />
                    )}
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      {subcasteOpts.length ? (
                        <SearchSelect
                          label={community.subField}
                          options={subcasteOpts}
                          value={f.sub_caste}
                          onChange={setSubcaste}
                          teMap={String(f.religion || "") === "Christian" ? DENOMINATION_TELUGU : undefined}
                          placeholder={community.subPlaceholder}
                          hint={subcasteLoading ? "ఉపకులాల జాబితా లోడ్ అవుతోంది…" : subcasteListOffline ? "ఆఫ్‌లైన్ జాబితా ఉపయోగిస్తున్నాం; సరైనది లేకపోతే ఇతర / మీరే రాసుకున్నది ఎంచుకోండి." : "జాబితాలో సరైన పేరు లేకపోతే ఇతర / మీరే రాసుకున్నది ఎంచుకోండి."}
                        />
                      ) : (
                        <TextField
                          label={community.subField}
                          value={f.sub_caste}
                          onChange={(v) => set("sub_caste", v)}
                          maxLength={100}
                          placeholder={T("వర్తిస్తే మీ స్వంత వివరణ నమోదు చేయండి", "Enter your own description if it applies")}
                          hint="ఈ వివరానికి సిద్ధంగా ఉన్న జాబితా లేదు; మీరు స్వయంగా నమోదు చేయవచ్చు."
                        />
                      )}
                      {f.sub_caste === "Other / self-described" && (
                        <TextField
                          label={community.subCustom}
                          value={f.sub_caste_custom}
                error={errFor("sub_caste_custom")}
                          onChange={(v) => set("sub_caste_custom", v)}
                          required
                          maxLength={100}
                          placeholder={T("మీరు ఉపయోగించే పేరు నమోదు చేయండి", "Enter the name you use")}
                        />
                      )}
                      {f.religion === "Hindu" && (<TextField
                        label="గోత్రం (Gothram)"
                        value={f.gothram}
                        onChange={(v) => set("gothram", v)}
                        placeholder="గోత్రం"
                      />)}
                    </div>
                    {f.religion === "Hindu" && (<div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div className="space-y-1.5">
                        <label className="text-xs font-bold text-slate-800">{T("నక్షత్రం", "Nakshatram")}</label>
                        <select aria-label={T("నక్షత్రం", "Nakshatram")}
                          name="nakshatram"
                          value={f.star || ""}
                          onChange={(e) => set("star", e.target.value)}
                          className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                        >
                          <option value="">{T("నక్షత్రం ఎంచుకోండి", "Select nakshatram")}</option>
                          {NAKSHATRAS.map((st) => (
                            <option key={st.en} value={st.en}>
                              {te ? `${st.te} (${st.en})` : `${st.en}`}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="space-y-1.5">
                        <label className="text-xs font-bold text-slate-800">{T("రాశి", "Rasi")}</label>
                        <select aria-label={T("రాశి", "Rasi")}
                          name="rasi"
                          value={f.rasi || ""}
                          onChange={(e) => set("rasi", e.target.value)}
                          className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                        >
                          <option value="">{T("రాశి ఎంచుకోండి", "Select rasi")}</option>
                          {RASIS.map((r) => (
                            <option key={r.en} value={r.en}>
                              {te ? `${r.te} (${r.en})` : r.en}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>)}
                  </div>
                )}

                {/* ---------------- STEP 3: CAREER & EDUCATION ---------------- */}
                {step === 3 && (
                  <div className="space-y-4">
                    {/* వృత్తి రంగం — this field is validated and stored, so it must be
                        selectable here. The list is gender-aware: a Groom never sees
                        the "Homemaker / గృహిణి" sector. */}
                    <div className="space-y-1.5">
                      <label className="text-xs font-bold text-slate-800">{T("వృత్తి / ఉద్యోగ రంగం", "Work sector")} *</label>
                      <select aria-label={te ? "వృత్తి రంగం" : "Work sector"}
                        id="reg-field-work-type"
                        name="work-sector"
                        aria-invalid={errFor("work_type") ? true : undefined}
                        aria-describedby={errFor("work_type") ? "reg-field-work-type-error" : undefined}
                        aria-required="true"
                        value={f.work_type}
                        onChange={(e) => set("work_type", e.target.value)}
                        className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                      >
                        <option value="">{T("వృత్తి రంగం ఎంచుకోండి", "Select work sector")}</option>
                        {workTypesForGender(f.gender).map((wt) => (
                          <option key={wt.id} value={wt.en}>
                            {te ? registrationOptionLabel(wt.display) : wt.en}
                          </option>
                        ))}
                      </select>
                      {errFor("work_type") && <p id="reg-field-work-type-error" className="text-[11px] font-bold text-rose-700">{errFor("work_type")}</p>}
                      <p className="text-[11px] text-slate-500">
                        {T("ఇది ప్రొఫైల్‌లో చూపే వృత్తి విభాగం; ఉద్యోగ హోదాను తర్వాత నమోదు చేయండి.", "This is the sector shown on the profile; enter the exact job title below.")}
                      </p>
                    </div>

                    <div className="space-y-1.5">
                      <label className="text-xs font-bold text-slate-800">{T("విద్యార్హత", "Education")} *</label>
                      <select aria-label={te ? "విద్యార్హత" : "Education"}
                        id="reg-field-education"
                        name="education-full"
                        aria-invalid={errFor("education") ? true : undefined}
                        aria-describedby={errFor("education") ? "reg-field-education-error" : undefined}
                        value={f.education}
                        onChange={(e) => set("education", e.target.value)}
                        className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                      >
                        <option value="">{T("విద్యార్హత ఎంచుకోండి", "Select education")}</option>
                        {EDUCATIONS.map((e) => (
                          <option key={e} value={e}>
                            {te ? (EDUCATION_TELUGU[e] || e) : e}
                          </option>
                        ))}
                      </select>
                      {errFor("education") && <p id="reg-field-education-error" className="text-[11px] font-bold text-rose-700">{errFor("education")}</p>}
                    </div>

                    <div className="space-y-2">
                      <label className="text-xs font-bold text-slate-800">
                        {T("త్వరిత ఎంపిక", "Quick job picks")}:
                      </label>
                      <div className="flex flex-wrap gap-1.5">
                        {[
                          ...(isGroomGender(f.gender)
                            ? []
                            : [{ l: te ? "గృహిణి" : "Housewife / homemaker", v: "Housewife / Homemaker (గృహిణి)" }]),
                          { l: te ? "సాఫ్ట్వేర్ ఇంజనీర్" : "Software Engineer", v: "Software Engineer" },
                          { l: te ? "ప్రభుత్వ ఉద్యోగం" : "Govt Employee", v: "Govt Employee (Central / State)" },
                          { l: te ? "డాక్టర్" : "Doctor", v: "Doctor / Physician" },
                          { l: te ? "టీచర్" : "Teacher / Faculty", v: "Teacher / School Faculty" },
                          { l: te ? "వ్యాపారం" : "Business Owner", v: "Business Owner / Entrepreneur" },
                          { l: te ? "రైతు" : "Farmer / Agri", v: "Farmer / Farm Owner" },
                          { l: te ? "ప్రైవేట్ ఉద్యోగం" : "Private Job", v: "Private Sector Professional" },
                        ].map((qj) => (
                          <button
                            key={qj.v}
                            type="button"
                            onClick={() => set("job", qj.v)}
                            className={`px-2.5 py-1 rounded-full text-xs font-bold transition border ${
                              f.job === qj.v
                                ? "bg-[#7A0C2E] text-white border-[#7A0C2E] shadow-xs"
                                : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
                            }`}
                          >
                            {qj.l}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <TextField
                        id="reg-field-job"
                        label={T("ఉద్యోగం / హోదా", "Occupation / job title")}
                        value={f.job}
                        error={errFor("job")}
                        onChange={(v) => set("job", v)}
                        required
                        placeholder={T("మీ వృత్తి లేదా ఉద్యోగ హోదా నమోదు చేయండి", "Enter your occupation or job title")}
                      />
                      <TextField
                        label={T("కంపెనీ / కార్యాలయం", "Company / employer")}
                        value={f.company}
                        onChange={(v) => set("company", v)}
                        placeholder={T("కంపెనీ లేదా యజమాని పేరు నమోదు చేయండి", "Enter a company or employer name")}
                      />
                    </div>

                    <div className="space-y-1.5">
                      <label className="text-xs font-bold text-slate-800">{T("వార్షిక వేతనం", "Annual salary")} *</label>
                      <select aria-label={te ? "ఆదాయం" : "Income"}
                        id="reg-field-salary"
                        name="income"
                        aria-invalid={errFor("salary") ? true : undefined}
                        aria-describedby={errFor("salary") ? "reg-field-salary-error" : undefined}
                        aria-required="true"
                        value={f.salary}
                        onChange={(e) => set("salary", e.target.value)}
                        className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                      >
                        <option value="">{T("వార్షిక వేతనం ఎంచుకోండి", "Select salary range")}</option>
                        <option value="None / Not Applicable">{T("వర్తించదు", "Not applicable")}</option>
                        {SALARIES.map((s) => (
                          <option key={s} value={s}>
                            {te ? (SALARY_TELUGU[s] || s) : s}
                          </option>
                        ))}
                      </select>
                      {errFor("salary") && <p id="reg-field-salary-error" className="text-[11px] font-bold text-rose-700">{errFor("salary")}</p>}
                    </div>
                  </div>
                )}

                {/* ---------------- STEP 4: LOCATION & FAMILY ---------------- */}
                {step === 4 && (
                  <div className="space-y-4">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div className="space-y-1.5">
                        <label className="text-xs font-bold text-slate-800">{T("రాష్ట్రం", "State")} *</label>
                        <select aria-label={te ? "రాష్ట్రం" : "State"}
                          id="reg-field-state"
                          name="state-full"
                          aria-invalid={errFor("state") ? true : undefined}
                          aria-describedby={errFor("state") ? "reg-error-state" : undefined}
                        aria-required="true"
                          value={f.state}
                          onChange={(e) => {
                            set("state", e.target.value);
                            set("district", "");
                          }}
                          className="w-full bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                        >
                          <option value="">{T("రాష్ట్రం ఎంచుకోండి", "Select state")}</option>
                          <option value="TS">{T("తెలంగాణ", "Telangana")}</option>
                          <option value="AP">{T("ఆంధ్రప్రదేశ్", "Andhra Pradesh")}</option>
                          <option value="Other">{T("ఇతర రాష్ట్రం / NRI", "Other state or NRI location")}</option>
                        </select>
                        {errFor("state") && <p id="reg-error-state" className="text-[11px] font-bold text-rose-700">{errFor("state")}</p>}
                      </div>

                      <SearchSelect
                        id="reg-field-district"
                        label="జిల్లా (District)"
                        options={DISTRICTS_BY_STATE[f.state] || []}
                        value={f.district}
                error={errFor("district")}
                        onChange={(v) => set("district", v)}
                        required
                        disabled={!f.state}
                        teMap={DISTRICT_TELUGU}
                        placeholder={T("జిల్లా ఎంచుకోండి…", "Select a district…")}
                      />
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">

                      <TextField
                        label={te ? "ఈమెయిల్" : "Email"}
                        value={f.email || ""}
                        onChange={(v) => set("email", v.trim().toLowerCase())}
                        type="email"
                        placeholder="your.email@example.com"
                        hint={te ? "వెరిఫై చేసిన ఈమెయిల్ మాత్రమే పాస్‌వర్డ్ రికవరీకి ఉపయోగపడుతుంది." : "Only a verified email can be used for password recovery. Keep your password safe if you skip email."}
                      />
                      <TextField
                        id="reg-field-phone"
                        label={te ? "ఫోన్ నంబర్ (10 అంకెలు)" : "Mobile number (10 digits)"}
                        value={f.phone}
                error={errFor("phone")}
                        onChange={(v) => set("phone", v.replace(/\D/g, "").slice(0, 10))}
                        required
                        maxLength={10}
                        placeholder={te ? "10 అంకెల ఫోన్ నంబర్" : "10-digit mobile number"}
                        hint={te ? "ఈ నంబర్ మీ ప్రొఫైల్‌లో లేదా వెతుకుడులో ఎవరికీ కనిపించదు. సంప్రదింపు వివరాలు పరస్పర సమ్మతి తర్వాతే పంచబడతాయి." : "This number is not shown on your profile or in search. Contact details are shared only after both sides agree."}
                      />
                      <TextField
                        id="new-password"
                        label="పాస్‌వర్డ్ (Password)"
                        error={errFor("password")}
                        value={f.password}
                        onChange={(v) => set("password", v)}
                        required
                        type="password"
                        placeholder="కనీసం 8 అక్షరాలు"
                      />
                    </div>
                  </div>
                )}

                {/* ---------------- STEP 5: PHOTO & FINISH ---------------- */}
                {step === 5 && (
                  <div className="space-y-4">
                    <RequiredProfilePhoto
                      file={photoFile}
                      preview={photoPreview}
                      info={photoInfo}
                      error={photoError || photoServerError}
                      preparing={photoPreparing}
                      submitting={busy}
                      photoPrivate={!!f.photo_private}
                      photoConsent={!!f.photo_consent_confirmed}
                      consentError={errFor("photo_consent")}
                      requiredError={errFor("photo")}
                      onChoose={selectProfilePhoto}
                      onRetake={() => { setPhotoServerError(""); setPhotoServerReason(""); }}
                      onRetry={() => { void executeSubmit(false); }}
                      retryBusy={busy}
                      canRetry={photoServerReason === "FACE_CHECK_UNAVAILABLE"}
                      onPrivacyChange={(isPrivate) => set("photo_private", isPrivate)}
                      onPhotoConsentChange={(confirmed) => set("photo_consent_confirmed", confirmed)}
                    />

                    <div className="space-y-1.5">
                      <label className="text-xs font-bold text-slate-800">{T("కుటుంబ ఆర్థిక స్టేటస్", "Family financial status")}</label>
                      <div className="flex flex-wrap gap-2">
                        {[
                          { v: "Middle Class", te: "మిడిల్ క్లాస్ (Middle Class)" },
                          { v: "Upper Middle Class", te: "అప్పర్ మిడిల్ క్లాస్ (Upper Middle Class)" },
                          { v: "Rich / Affluent (Elite)", te: "ధనిక / ఎలైట్ (Rich / Affluent (Elite))" },
                        ].map((fs) => (
                          <button
                            key={fs.v}
                            type="button"
                            onClick={() => set("family_status", fs.v)}
                            className={`px-3 py-1.5 rounded-xl text-xs font-bold border transition ${
                              f.family_status === fs.v ? "bg-maroon text-white border-maroon" : "bg-white text-slate-700 border-slate-200"
                            }`}
                          >
                            {te ? fs.te : fs.v}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="space-y-1.5">
                      <label className="text-xs font-bold text-slate-800 flex items-center justify-between">
                        <span>{T("నా గురించి", "About myself")}</span>
                        <span className="text-[11px] text-slate-500 font-normal">
                          {T("ఐచ్ఛికం; రాస్తే కనీసం 50 అక్షరాలు", "Optional. Minimum 50 characters if added")}
                        </span>
                      </label>
                      <textarea aria-label={te ? "మీ కుటుంబం, వ్యక్తిత్వం మరియు అంచనాల గురించి రాయండి… (ఫోన్ నంబర్లు లేదా ఈమెయిల్ ఇవ్వకండి)" : "Describe your family, personality, and expectations. Do not include phone numbers or email addresses."}
                        name="about-myself"
                        rows={3}
                        value={f.about_myself || ""}
                        onChange={(e) => set("about_myself", e.target.value)}
                        placeholder={te ? "మీ కుటుంబం, వ్యక్తిత్వం మరియు అంచనాల గురించి రాయండి… (ఫోన్ నంబర్లు లేదా ఈమెయిల్ ఇవ్వకండి)" : "Describe your family, personality, and expectations. Do not include phone numbers or email addresses."}
                        className="w-full bg-white border border-slate-200 rounded-xl p-3 text-xs text-slate-900 font-medium focus:outline-none focus:border-maroon telugu"
                      />
                      <div className="text-[11px] text-slate-500">
                        {te ? `${String(f.about_myself || "").length} అక్షరాలు (ఐచ్ఛికం; రాస్తే కనీసం 50; ఫోన్ నంబర్లు ఇవ్వకండి; ఈమెయిల్ కూడా వద్దు)` : `${String(f.about_myself || "").length} characters (minimum 50 if added; optional; do not include phone numbers or email)`}
                      </div>
                    </div>
                  </div>
                )}

                <ConsentNotice checked={!!f.consent_confirmed} onChange={(checked) => set("consent_confirmed", checked)} error={errFor("consent") || errFor("photo_consent")} />

                {/* Wizard Bottom Buttons */}
                <div className="border-t border-slate-100 pt-4 flex flex-col items-stretch justify-between gap-3 sm:flex-row sm:items-center">
                  {step > 1 ? (
                    <button
                      type="button"
                      onClick={back}
                      className="px-5 py-2.5 rounded-xl border border-slate-200 text-slate-700 text-xs font-bold hover:bg-slate-50 transition"
                    >
                      {T("← వెనుకకు", "← Back")}
                    </button>
                  ) : <div />}

                  <NotReadyHint ready={formReady} held={hintHeld} te={te} />
                  <div className="flex w-full flex-col items-stretch gap-2 sm:w-auto sm:flex-row sm:items-center">
                    <button
                      type="button"
                      onClick={() => executeSubmit(true)}
                      disabled={busy || photoPreparing}
                      className="px-4 py-2.5 rounded-xl bg-amber-50 border border-gold/40 text-maroon text-xs font-bold hover:bg-gold/20 transition disabled:cursor-wait disabled:opacity-60"
                    >
                      {T("ఇప్పుడే సబ్మిట్ చేయండి", "Submit now")}
                    </button>

                    {step < 5 ? (
                      <button
                        type="button"
                        onClick={next}
                        className="px-6 py-2.5 rounded-xl maroon-gradient text-white text-xs font-black shadow-md hover:brightness-105 transition"
                      >
                        {T("ముందుకు →", "Next →")}
                      </button>
                    ) : (
                      <button
                        type="submit"
                        data-testid="register-submit"
                        disabled={busy || photoPreparing}
                        aria-busy={!formReady || busy}
                        className="px-6 py-2.5 rounded-xl gold-gradient text-maroon text-xs font-black shadow-gold hover:brightness-105 transition disabled:cursor-wait disabled:opacity-50"
                      >
                        {busy ? T("ఫోటోతో నమోదు జరుగుతోంది…", "Submitting photo and profile…") : photoPreparing ? T("ఫోటో సిద్ధమవుతోంది…", "Preparing photo…") : T("నమోదు పూర్తి చేయండి", "Complete registration")}
                      </button>
                    )}
                  </div>
                </div>

              </div>
            </div>

            {/* Desktop Preview Column */}
            <div className="hidden lg:block lg:col-span-4 sticky top-28 space-y-4">
              <div className="bg-white rounded-3xl border border-gold/40 shadow-lg p-5 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                  <span className="text-xs font-black text-maroon flex items-center gap-1.5">
                    <Sparkles aria-hidden="true" className="mv-registration-result-icon" />
                    <span>{T("లైవ్ కార్డ్ నమూనా", "Live preview")}</span>
                  </span>
                  <span className="text-[10px] bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full font-bold">
                    Preview
                  </span>
                </div>

                <div className="space-y-3">
                  <div className="flex items-center gap-3">
                    <div className="w-16 h-20 rounded-2xl bg-amber-50 border border-gold/30 flex items-center justify-center text-3xl shadow-xs overflow-hidden shrink-0">
                      {photoPreview ? (
                        <Image src={photoPreview} alt={te ? "ప్రివ్యూ" : "Preview"} width={64} height={80} unoptimized className="w-full h-full object-cover" />
                      ) : (
                        <span><UserRound aria-hidden="true" className="mv-registration-result-icon" /></span>
                      )}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="font-extrabold text-sm text-navy truncate">{f.full_name || T("మీ పేరు", "Your name")}</div>
                      <div className="text-xs font-bold text-maroon mt-0.5">
                        {f.gender === "Bride" ? (te ? "వధువు" : "Bride") : f.gender === "Groom" ? (te ? "వరుడు" : "Groom") : T("ప్రొఫైల్", "Profile")} • {f.age ? (te ? `${f.age} సం.` : `${f.age} years`) : T("పుట్టిన తేదీ తర్వాత వయస్సు", "Age after date of birth")} • {f.height || T("ఎత్తు", "Height")}
                      </div>
                      <div className="text-[11px] text-slate-500 font-medium truncate mt-0.5">
                        {f.caste === "Other / self-described" ? (f.caste_custom || T("కులం", "Community")) : (f.caste || T("కులం", "Community"))} {f.sub_caste ? `(${f.sub_caste === "Other / self-described" ? f.sub_caste_custom : f.sub_caste})` : ""}
                      </div>
                    </div>
                  </div>

                  <div className="bg-slate-50 rounded-2xl p-3 space-y-1.5 text-xs text-slate-700 border border-slate-100">
                    <div className="flex items-center gap-1.5">
                      <GraduationCap aria-hidden="true" className="mv-registration-result-icon" />
                      <span className="font-medium truncate">{f.education || T("విద్యార్హత", "Education")}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <BriefcaseBusiness aria-hidden="true" className="mv-registration-result-icon" />
                      <span className="font-medium truncate">{f.job || T("ఉద్యోగం / హోదా", "Occupation")}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Wallet aria-hidden="true" className="mv-registration-result-icon" />
                      <span className="font-bold text-emerald-700 truncate">{f.salary || T("వార్షిక వేతనం", "Annual salary")}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <MapPin aria-hidden="true" className="mv-registration-result-icon" />
                      <span className="font-medium truncate">
                        {f.district || T("ప్రాంతం", "Location")}{f.state ? `, ${stateFullName(f.state, te)}` : ""}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="space-y-2 border-t border-slate-100 pt-3 text-xs text-slate-600">
                  <div className="flex items-center gap-2">
                    <span className="text-emerald-600 font-bold"><Check aria-hidden="true" className="h-4 w-4" /></span>
                    <span>{T("ఉచిత రిజిస్ట్రేషన్ & ప్రొఫైల్‌ల వీక్షణ", "Free registration and profile browsing")}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-emerald-600 font-bold"><Check aria-hidden="true" className="h-4 w-4" /></span>
                    <span>{T("సంప్రదింపు వివరాలు పరస్పర సమ్మతి తర్వాతే పంచబడతాయి.", "Contact details are shared only after mutual consent.")}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

      </form>
    </div>
  );
}

export default function RegisterPage() {
  const [params, setParams] = useState<RegistrationSearchParams | undefined>(undefined);
  // Only the URL reader can suspend on this static route. Keep the real wizard
  // in the initial HTML so hydration cannot replace the whole first screen.
  return (
    <>
      <Suspense fallback={null}>
        <RegistrationQuery onChange={setParams} />
      </Suspense>
      <Wizard params={params} />
    </>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
