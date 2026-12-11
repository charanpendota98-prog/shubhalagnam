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
    // Number agreement: a Telugu speaker hears "1 కలిశాయి" as wrong at once, so
    // one takes the singular verb and the singular వివరం.
    cardLine: (n, m, k) => {
      const met = n === 1 ? `మీ ${m} ఎంపికల్లో ఒకటి కలిసింది` : `మీ ${m} ఎంపికల్లో ${n} కలిశాయి`;
      if (k <= 0) return n === m ? `మీ ${m} ఎంపికలు అన్నీ కలిశాయి` : met;
      return `${met} · ఈ ప్రొఫైల్ ${k === 1 ? "1 వివరం ఇవ్వలేదు" : `${k} వివరాలు ఇవ్వలేదు`}`;
    },
    sortNewest: "కొత్తవి ముందు",
    sortBestFit: "ఎక్కువ సరిపోయేవి ముందు",
    whyTitle: "ఇది ఎందుకు చూపిస్తున్నాం",
    percentLine: (p) => `చూసిన ఎంపికల్లో ${p}% సరిపోయాయి`,
    hidden: (n) => (n === 0 ? "దాచిన ప్రొఫైల్స్ లేవు" : n === 1 ? "1 ప్రొఫైల్ దాచబడింది" : `${n} ప్రొఫైల్స్ దాచబడ్డాయి`),
    includeSwitch: "ఇవి కూడా చూపించు",
    statusMet: "సరిపోయింది",
    statusDiffers: "తేడా ఉంది",
    statusUnknown: "ఇవ్వలేదు",
    unavailable: "ఈ క్రమం ఇప్పుడు అందుబాటులో లేదు",
    needThree: "కనీసం 3 ఎంపికలు నిర్ధారించండి, అప్పుడు లెక్క కనిపిస్తుంది",
    unlistedNote: (labels) => `ఇవి ఇవ్వలేదు: ${labels}`,
    includeHelp: "ఇవి తప్పనిసరి వివరం ఇవ్వని ప్రొఫైల్స్. లెక్కలోకి రావు.",
  },
  en: {
    // The number means one thing everywhere: choices met, of choices confirmed,
    // and - only when something is blank - how many this profile left empty,
    // always attached to "this profile" so it cannot read as hidden profiles.
    cardLine: (n, m, k) => {
      const met = `${n} of your ${m} choices ${n === 1 ? "matches" : "match"}`;
      if (k <= 0) return n === m ? `All ${m} of your choices match` : met;
      return `${met} · this profile left ${k} blank`;
    },
    sortNewest: "Newest first",
    sortBestFit: "Most matched first",
    whyTitle: "Why this match",
    percentLine: (p) => `${p}% of checked choices`,
    hidden: (n) => (n === 0 ? "No hidden profiles" : `${n} hidden`),
    includeSwitch: "Include these",
    statusMet: "Matches",
    statusDiffers: "Differs",
    statusUnknown: "Not listed",
    unavailable: "This ordering is not available right now",
    needThree: "Confirm at least 3 choices to see the count",
    unlistedNote: (labels) => `Left blank: ${labels}`,
    includeHelp: "These left a must-have field blank, so they are not counted.",
  },
};

const hasOwn = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const int = (v) => (Number.isFinite(Number(v)) && Number(v) >= 0 ? Math.floor(Number(v)) : 0);
const isCount = (v) => typeof v === "number" && Number.isInteger(v) && v >= 0;
// Own-property lookup only: inherited keys ("constructor", "__proto__") must fall back.
const copyFor = (lang) => (typeof lang === "string" && hasOwn(FIT_COPY, lang) ? FIT_COPY[lang] : FIT_COPY.te);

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

/** The "include these" switch only means anything under Best fit. */
export function includeParam(choice, include) {
  return choice === "best_fit" && include === true ? "1" : "";
}

/** Build-time UI flag. Anything but the exact string "1" keeps the panel off. */
export function fitPanelEnabled(value) {
  return value === "1";
}

const KEY_LABELS = Object.assign(Object.create(null), {
  te: Object.assign(Object.create(null), {
    age: "వయసు", castes: "కులం", marital_statuses: "వైవాహిక స్థితి", sub_castes: "ఉపకులం", educations: "చదువు",
    jobs: "ఉద్యోగం", districts: "జిల్లా", states: "రాష్ట్రం", diet: "ఆహారం", height: "ఎత్తు",
    min_salary: "జీతం", stars: "నక్షత్రం", rasis: "రాశి", gothram_exclude: "గోత్రం", dosham: "దోషం",
    mother_tongues: "మాతృభాష", family_types: "కుటుంబ రకం",
  }),
  en: Object.assign(Object.create(null), {
    age: "Age", castes: "Community", marital_statuses: "Marital status", sub_castes: "Sub-community", educations: "Education",
    jobs: "Job", districts: "District", states: "State", diet: "Diet", height: "Height",
    min_salary: "Income", stars: "Star", rasis: "Rasi", gothram_exclude: "Gothram", dosham: "Dosham",
    mother_tongues: "Mother tongue", family_types: "Family type",
  }),
});

/** Human label for a check key; unknown keys get a neutral word, never the raw key. */
export function fitKeyLabel(key, lang = "te") {
  const table = typeof lang === "string" && hasOwn(KEY_LABELS, lang) ? KEY_LABELS[lang] : KEY_LABELS.te;
  return typeof key === "string" && hasOwn(table, key) ? table[key] : (lang === "en" ? "Other" : "ఇతర");
}

/** Keep only plain objects that carry a string tsap_id. */
export function cleanFitRows(rows) {
  if (!Array.isArray(rows)) return [];
  return rows.filter((r) => r && typeof r === "object" && !Array.isArray(r) && typeof r.tsap_id === "string" && r.tsap_id.trim() !== "");
}

export const FIT_INITIAL = Object.freeze({ seq: 0, choice: "newest", include: false, status: "idle", rows: [], hidden: null, fitAvailable: true });

/**
 * Panel state machine. Responses are accepted only for the latest request AND the
 * currently selected choice; rows are cleared when a load starts so one ordering is
 * never shown under the other toggle.
 * best_fit with no hidden_not_listed key in the response means the server did not run
 * the Best fit path (flag off there): fitAvailable false, shown as "ordering unavailable".
 */
export function fitPanelReducer(state, action) {
  switch (action && action.type) {
    case "start":
      return { ...state, seq: action.seq, choice: action.choice === "best_fit" ? "best_fit" : "newest",
               include: action.include === true, status: "loading", rows: [], hidden: null, fitAvailable: true };
    case "done": {
      if (action.seq !== state.seq || action.choice !== state.choice) return state;
      if ((action.include === true) !== (state.include === true)) return state;
      const d = action.data;
      if (!d || typeof d !== "object" || !Array.isArray(d.matches)) {
        return { ...state, status: "error", rows: [], hidden: null };
      }
      const available = state.choice !== "best_fit" || hasOwn(d, "hidden_not_listed");
      return { ...state, status: "idle", rows: cleanFitRows(d.matches), hidden: available ? (d.hidden_not_listed ?? null) : null, fitAvailable: available };
    }
    case "error":
      if (action.seq !== state.seq || action.choice !== state.choice) return state;
      if ((action.include === true) !== (state.include === true)) return state;
      return { ...state, status: "error", rows: [], hidden: null };
    default:
      return state;
  }
}

const isObj = (v) => v && typeof v === "object" && !Array.isArray(v);

/**
 * Everything one list row shows, as plain data. The panel renders only these fields,
 * so the card line can only ever come from fitCardLine and the percentage only from
 * the why-sheet; the "confirm 3 choices" note needs a row that carries a fit object.
 */
export function fitRowView(row, choice, fitAvailable, lang = "te") {
  const id = String(row && row.tsap_id);
  const best = choice === "best_fit" && fitAvailable !== false && isObj(row) && isObj(row.fit);
  // A row shown through "include these": it passed every hard gate but left a
  // must-have field blank, so it carries no count and says what is missing.
  const unlisted = best && Array.isArray(row.fit.unlisted)
    ? row.fit.unlisted.filter((k) => typeof k === "string" && k)
    : [];
  if (unlisted.length) {
    const c = copyFor(lang);
    return {
      id,
      href: "/search/" + encodeURIComponent(id),
      line: "",
      why: null,
      note: c.unlistedNote(unlisted.map((key) => fitKeyLabel(key, lang)).join(", ")),
    };
  }
  const why = best ? fitWhySheet(row.fit, lang) : null;
  const line = best ? fitCardLine(row.fit, lang) : "";
  return {
    id,
    href: "/search/" + encodeURIComponent(id),
    line,
    why: why && why.rows.length > 0 ? { title: why.title, percentLine: why.percentLine, rows: why.rows.map((x) => ({ key: x.key, text: fitKeyLabel(x.key, lang) + ": " + x.label })) } : null,
    note: best && !line && why ? why.note : "",
  };
}
