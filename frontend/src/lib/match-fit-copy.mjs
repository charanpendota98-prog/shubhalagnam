/**
 * Matching v3 PR4a: pure copy + formatting for the opt-in "Best fit" view.
 * Not wired into any screen yet. Telugu strings are DRAFTS: NEEDS_TELUGU_REVIEW.
 * Rules (spec v3): card line is "N matched of M checked, K not listed" with no
 * percentage ring; the percentage appears only in the "Why this match" sheet;
 * never say perfect / best match / compatibility / guaranteed.
 */
export const NEEDS_TELUGU_REVIEW = true;

export const FIT_COPY = {
  te: {
    cardLine: (n, m, k) => `చూసిన ${m} లో ${n} సరిపోయాయి` + (k > 0 ? `, ${k} ఇవ్వలేదు` : ""),
    sortNewest: "కొత్తవి ముందు",
    sortBestFit: "ఎక్కువ సరిపోయేవి ముందు",
    whyTitle: "ఇది ఎందుకు చూపిస్తున్నాం",
    percentLine: (p) => `చూసిన ఎంపికల్లో ${p}% సరిపోయాయి`,
    hidden: (n) => `${n} ప్రొఫైల్స్ దాచబడ్డాయి`,
    includeSwitch: "ఇవి కూడా చూపించు",
    statusMet: "సరిపోయింది",
    statusDiffers: "తేడా ఉంది",
    statusUnknown: "ఇవ్వలేదు",
    needThree: "కనీసం 3 ఎంపికలు నిర్ధారించండి, అప్పుడు లెక్క కనిపిస్తుంది",
  },
  en: {
    cardLine: (n, m, k) => `${n} matched of ${m} checked` + (k > 0 ? `, ${k} not listed` : ""),
    sortNewest: "Newest first",
    sortBestFit: "Most matched first",
    whyTitle: "Why this match",
    percentLine: (p) => `${p}% of checked choices`,
    hidden: (n) => `${n} hidden`,
    includeSwitch: "Include these",
    statusMet: "Matches",
    statusDiffers: "Differs",
    statusUnknown: "Not listed",
    needThree: "Confirm at least 3 choices to see the count",
  },
};

const int = (v) => (Number.isFinite(Number(v)) && Number(v) >= 0 ? Math.floor(Number(v)) : 0);
const isCount = (v) => typeof v === "number" && Number.isInteger(v) && v >= 0;
// Own-property lookup only: inherited keys ("constructor", "__proto__") must fall back.
const copyFor = (lang) => (typeof lang === "string" && Object.hasOwn(FIT_COPY, lang) ? FIT_COPY[lang] : FIT_COPY.te);

/** Card line for a best-fit row, or "" when no count should show (under 3 confirmed). */
export function fitCardLine(fit, lang = "te") {
  if (!fit || fit.show_count !== true) return "";
  const c = copyFor(lang);
  const checked = int(fit.checked);
  if (checked <= 0) return "";
  return c.cardLine(Math.min(int(fit.matched), checked), checked, Math.min(int(fit.unknown), checked));
}

/** "Why this match" sheet model: percentage lives here only. */
export function fitWhySheet(fit, lang = "te") {
  const c = copyFor(lang);
  if (!fit || fit.show_count !== true) return { title: c.whyTitle, percentLine: "", rows: [], note: c.needThree };
  const label = Object.assign(Object.create(null), { met: c.statusMet, differs: c.statusDiffers, unknown: c.statusUnknown });
  const rows = (Array.isArray(fit.checks) ? fit.checks : [])
    .filter((x) => x && typeof x.key === "string")
    .map((x) => ({ key: x.key, status: label[x.status] ? x.status : "unknown", label: label[x.status] || c.statusUnknown }));
  const p = fit.percent;
  const ok = typeof p === "number" && Number.isFinite(p) && p >= 0 && p <= 100;
  return { title: c.whyTitle, percentLine: ok ? c.percentLine(Math.round(p)) : "", rows, note: "" };
}

/** Counter for profiles hidden by an empty must-have field; "" when none. */
export function hiddenCounterLine(hidden, lang = "te") {
  const c = copyFor(lang);
  if (!hidden || typeof hidden !== "object" || Array.isArray(hidden)) return "";
  const vals = Object.values(hidden);
  if (!vals.every(isCount)) return "";
  const total = vals.reduce((a, v) => a + v, 0);
  return total > 0 ? c.hidden(total) : "";
}

/** Best fit is opt-in; Newest stays the default. */
export function sortParam(choice) {
  return choice === "best_fit" ? "best_fit" : "";
}

/** Build-time UI flag. Anything but the exact string "1" keeps the panel off. */
export function fitPanelEnabled(value) {
  return value === "1";
}
