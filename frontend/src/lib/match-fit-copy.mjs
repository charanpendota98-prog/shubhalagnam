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
    percentLine: (p) => `సరిపోలిక ${p}%`,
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

/** Card line for a best-fit row, or "" when no count should show (under 3 confirmed). */
export function fitCardLine(fit, lang = "te") {
  if (!fit || fit.show_count !== true) return "";
  const c = FIT_COPY[lang] || FIT_COPY.te;
  const checked = int(fit.checked);
  if (checked <= 0) return "";
  return c.cardLine(Math.min(int(fit.matched), checked), checked, int(fit.unknown));
}

/** "Why this match" sheet model: percentage lives here only. */
export function fitWhySheet(fit, lang = "te") {
  const c = FIT_COPY[lang] || FIT_COPY.te;
  if (!fit || fit.show_count !== true) return { title: c.whyTitle, percentLine: "", rows: [], note: c.needThree };
  const label = { met: c.statusMet, differs: c.statusDiffers, unknown: c.statusUnknown };
  const rows = (Array.isArray(fit.checks) ? fit.checks : [])
    .filter((x) => x && typeof x.key === "string")
    .map((x) => ({ key: x.key, status: label[x.status] ? x.status : "unknown", label: label[x.status] || c.statusUnknown }));
  const p = Number(fit.percent);
  return { title: c.whyTitle, percentLine: Number.isFinite(p) ? c.percentLine(Math.round(p)) : "", rows, note: "" };
}

/** Counter for profiles hidden by an empty must-have field; "" when none. */
export function hiddenCounterLine(hidden, lang = "te") {
  const c = FIT_COPY[lang] || FIT_COPY.te;
  const total = hidden && typeof hidden === "object"
    ? Object.values(hidden).reduce((a, v) => a + int(v), 0) : int(hidden);
  return total > 0 ? c.hidden(total) : "";
}

/** Best fit is opt-in; Newest stays the default. */
export function sortParam(choice) {
  return choice === "best_fit" ? "best_fit" : "";
}
