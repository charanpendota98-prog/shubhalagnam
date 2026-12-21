/**
 * "Why this match" - the view model for one row's score block (score-v1).
 *
 * Pure copy and mapping, no React, so the wording can be tested without a browser.
 * Telugu strings are DRAFTS: NEEDS_TELUGU_REVIEW.
 *
 * Copy rules this file exists to enforce (Cherry's own history on this site, and the
 * rulebook's section 4):
 *   * The word "verified" never appears, and nothing implies the site checked a
 *     claim. Every line describes a fact one of the two members entered.
 *   * No percentage. The parts are shown as facts: which of the viewer's own choices
 *     matched, what the other member listed, how many koota points the tradition
 *     gives this pair, and what the two of them have actually done on the site.
 *   * The other member's partner preferences never appear here as values. The
 *     reverse direction travels as one band ("your profile meets what they are
 *     looking for", or not), because their preferences are not the viewer's data.
 *   * A part that did not apply says so once, generically. It never says why: a
 *     reason like "not Hindu" would disclose a religion the public profile does not
 *     show, and "hidden by them" would disclose a privacy setting.
 */
export const NEEDS_TELUGU_REVIEW = true;

export const SCORE_COPY = {
  te: {
    title: "ఇది ఎందుకు చూపిస్తున్నాం",
    preferences: "మీరు ఎంచుకున్నవి",
    reciprocalYes: "మీ ప్రొఫైల్ వారు ఎంచుకున్న వాటికి సరిపోతుంది",
    reciprocalNo: "వారు ఎంచుకున్న వాటిలో కొన్ని మీ ప్రొఫైల్‌కు సరిపోవు",
    jathakam: "జాతకం (సూచన మాత్రమే)",
    jathakamPoints: (p, m) => `${m} లో ${p} పాయింట్లు`,
    jathakamNotComputed: "వశ్యం మరియు గ్రహ మైత్రి లెక్కించలేదు",
    rajju: "రజ్జు ఒకటే",
    vedha: "వేధ ఉంది",
    jathakamFlagNote: "ఇవి పాయింట్లుగా కలపము, ఏదీ తీసివేయము",
    jathakamAbsent: "ఈ ప్రొఫైల్‌కు జాతకం వాడలేదు",
    behaviour: "మీరు ఇదివరకు చేసినవి",
    viewed: (n) => (n === 1 ? "మీరు ఈ ప్రొఫైల్ చూసారు" : `మీరు ఈ ప్రొఫైల్ ${n} సార్లు చూసారు`),
    sent: "మీరు రిక్వెస్ట్ పంపారు",
    received: "వారు మీకు రిక్వెస్ట్ పంపారు",
    accepted: "మీ ఇద్దరి మధ్య రిక్వెస్ట్ అంగీకరించబడింది",
    declined: "రిక్వెస్ట్ అంగీకరించబడలేదు",
    mustMissed: (n) => `${n} ముఖ్యమైన ఎంపిక సరిపోలేదు`,
    note: "ఇక్కడ ఉన్నవన్నీ మీరు లేదా వారు ఇచ్చిన వివరాలే. సైట్ ఏదీ నిర్ధారించలేదు.",
    notConsidered: "ఫోటోలు, కుటుంబ వివరాలు, ఆదాయం, లేదా మీరు ఇద్దరూ ఇవ్వని వివరాలను ఇది చూడదు. ఇది జాబితా క్రమం కోసం మాత్రమే, అంచనా కాదు.",
    statusMet: "సరిపోయింది",
    statusDiffers: "తేడా ఉంది",
    statusUnknown: "ఇవ్వలేదు",
  },
  en: {
    title: "Why this match",
    preferences: "What you chose",
    reciprocalYes: "Your profile meets what they are looking for",
    reciprocalNo: "Your profile does not meet some of what they are looking for",
    jathakam: "Jathakam (reference only)",
    jathakamPoints: (p, m) => `${p} of ${m} points`,
    jathakamNotComputed: "Vashya and Graha Maitri are not calculated",
    rajju: "Same Rajju",
    vedha: "Vedha present",
    jathakamFlagNote: "These are not added to the points and never subtract",
    jathakamAbsent: "Jathakam is not used for this profile",
    behaviour: "What you have already done",
    viewed: (n) => (n === 1 ? "You viewed this profile" : `You viewed this profile ${n} times`),
    sent: "You sent a request",
    received: "They sent you a request",
    accepted: "A request between you was accepted",
    declined: "A request was not accepted",
    mustMissed: (n) => `${n} of your must-haves is not met`,
    note: "Every line here is what you or they entered. The site has not checked it.",
    notConsidered: "It does not look at photos, family details, income, or anything either of you has not filled in. It orders this list; it is not a prediction.",
    statusMet: "Matches",
    statusDiffers: "Differs",
    statusUnknown: "Not listed",
  },
};

const hasOwn = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const isObj = (v) => v && typeof v === "object" && !Array.isArray(v);
const int = (v) => (Number.isFinite(Number(v)) && Number(v) >= 0 ? Math.floor(Number(v)) : 0);
const copyFor = (lang) => (typeof lang === "string" && hasOwn(SCORE_COPY, lang) ? SCORE_COPY[lang] : SCORE_COPY.te);

/** Labels for the six preference groups, in the order the engine reports them. */
const GROUP_LABELS = {
  te: Object.assign(Object.create(null), {
    age: "వయస్సు", community: "కులం", education: "చదువు", location: "జిల్లా", height: "ఎత్తు", marital_status: "వైవాహిక స్టేటస్",
  }),
  en: Object.assign(Object.create(null), {
    age: "Age", community: "Community", education: "Education", location: "District", height: "Height", marital_status: "Marital status",
  }),
};

const KOOTA_LABELS = {
  te: Object.assign(Object.create(null), {
    varna: "వర్ణం", tara: "తార", yoni: "యోని", gana: "గణ", bhakoot: "భకూట", nadi: "నాడి",
  }),
  en: Object.assign(Object.create(null), {
    varna: "Varna", tara: "Tara", yoni: "Yoni", gana: "Gana", bhakoot: "Bhakoot", nadi: "Nadi",
  }),
};

const SIGNAL_ORDER = ["viewed", "sent", "received", "accepted", "declined"];

export function groupLabel(group, lang = "te") {
  const table = hasOwn(GROUP_LABELS, lang) ? GROUP_LABELS[lang] : GROUP_LABELS.te;
  return typeof group === "string" && hasOwn(table, group) ? table[group] : (lang === "en" ? "Other" : "ఇతర");
}

export function kootaLabel(key, lang = "te") {
  const table = hasOwn(KOOTA_LABELS, lang) ? KOOTA_LABELS[lang] : KOOTA_LABELS.te;
  return typeof key === "string" && hasOwn(table, key) ? table[key] : (lang === "en" ? "Other" : "ఇతర");
}

function statusLabel(status, c) {
  if (status === "met") return c.statusMet;
  if (status === "differs") return c.statusDiffers;
  return c.statusUnknown;
}

function valueText(v) {
  if (Array.isArray(v)) return v.filter((x) => String(x).trim() !== "").join(", ");
  return String(v ?? "").trim();
}

/**
 * The sheet for one row. Returns {title, groups[], lines[], note} - plain data the
 * component renders, so no wording lives in a component and no percentage exists to
 * be shown by accident.
 */
export function scoreSheetView(matchScore, lang = "te") {
  const c = copyFor(lang);
  const empty = { title: c.title, groups: [], lines: [], note: "", notConsidered: c.notConsidered };
  if (!isObj(matchScore) || !Array.isArray(matchScore.components)) return empty;
  const parts = Object.create(null);
  for (const part of matchScore.components) {
    if (isObj(part) && typeof part.name === "string") parts[part.name] = part;
  }
  const groups = [];
  const lines = [];

  // 1. The viewer's own confirmed choices, one line per choice, with both values.
  const prefs = parts.preferences;
  if (isObj(prefs)) {
    const facts = Array.isArray(prefs.facts) ? prefs.facts : [];
    for (const fact of facts) {
      if (!isObj(fact)) continue;
      const chose = valueText(fact.chose);
      const listed = valueText(fact.listed);
      const label = groupLabel(fact.group, lang);
      groups.push({
        key: String(fact.key || fact.group || "choice"),
        label,
        status: statusLabel(fact.status, c),
        text: fact.status === "unknown"
          ? `${label}: ${c.statusUnknown}`
          : `${label}: ${listed || c.statusUnknown} (${chose})`,
      });
    }
    if (prefs.reciprocal === true) lines.push(c.reciprocalYes);
    else if (prefs.reciprocal === false) lines.push(c.reciprocalNo);
    const missed = int(matchScore.must_missed);
    if (missed > 0) lines.push(c.mustMissed(missed));
  }

  // 2. Jathakam, only when it applied. Flags are named and never scored.
  const jath = parts.jathakam;
  if (isObj(jath)) {
    if (jath.status === "applicable") {
      const points = int(jath.points);
      const max = int(jath.points_max);
      const kootas = (Array.isArray(jath.kootas) ? jath.kootas : [])
        .filter((k) => isObj(k) && typeof k.key === "string")
        .map((k) => `${kootaLabel(k.key, lang)} ${int(k.points)}/${int(k.max)}`);
      lines.push(`${c.jathakam}: ${c.jathakamPoints(points, max)}${kootas.length ? " (" + kootas.join(", ") + ")" : ""}`);
      lines.push(c.jathakamNotComputed);
      const flags = isObj(jath.flags) ? jath.flags : {};
      if (flags.rajju_same === true) lines.push(`${c.rajju} - ${c.jathakamFlagNote}`);
      if (flags.vedha === true) lines.push(`${c.vedha} - ${c.jathakamFlagNote}`);
    } else {
      lines.push(c.jathakamAbsent);
    }
  }

  // 3. What the two of them have actually done, from the pair's own history.
  const behaviour = parts.behaviour;
  if (isObj(behaviour)) {
    const facts = Array.isArray(behaviour.facts) ? behaviour.facts : [];
    const byKind = Object.create(null);
    for (const fact of facts) {
      if (isObj(fact) && typeof fact.kind === "string") byKind[fact.kind] = int(fact.count);
    }
    const said = [];
    for (const kind of SIGNAL_ORDER) {
      if (!hasOwn(byKind, kind) || byKind[kind] <= 0) continue;
      if (kind === "viewed") said.push(c.viewed(byKind[kind]));
      else if (kind === "sent") said.push(c.sent);
      else if (kind === "received") said.push(c.received);
      else if (kind === "accepted") said.push(c.accepted);
      else if (kind === "declined") said.push(c.declined);
    }
    if (said.length) lines.push(`${c.behaviour}: ${said.join(", ")}`);
  }

  return { title: c.title, groups, lines, note: c.note, notConsidered: c.notConsidered };
}

/**
 * The plausibility band as the page shows it.
 *
 * The server decides the band and both languages; the page only picks one. When
 * the server sent no band (score off, or an anonymous teaser) this returns null and
 * the page renders nothing - never an invented default.
 */
export function readBand(response, lang = "te") {
  const b = isObj(response) ? response.plausibility_band : null;
  if (!isObj(b)) return null;
  const english = String(lang).toLowerCase().startsWith("en");
  const label = english ? b.label_en : (b.label_te || b.label_en);
  if (!label) return null;
  return {
    label: String(label),
    labelShort: String((english ? b.label_en : (b.label_te_short || b.label_te)) || label),
    widened: b.widened === true,
    autoWidened: typeof b.auto_widened === "string" ? b.auto_widened : "",
    failOpen: int(b.fail_open),
    ageMin: b.age_min == null ? null : int(b.age_min),
    ageMax: b.age_max == null ? null : int(b.age_max),
    geo: typeof b.geo === "string" ? b.geo : "",
    widenParam: typeof b.widen_param === "string" && b.widen_param ? b.widen_param : "band=wide",
  };
}

/**
 * Which eligibility rule produced this list, and what the member can do about it.
 *
 * The server decides; the page only says it. "stated_preferences" means the member's
 * own saved choices filtered the list (so the link goes to where those are edited);
 * "plausibility_band" means the band did (the band line owns that wording).
 */
export function readEligibility(response, lang = "te") {
  const r = isObj(response) ? response : null;
  if (!r) return null;
  const basis = typeof r.eligibility_basis === "string" ? r.eligibility_basis : "none";
  const english = String(lang).toLowerCase().startsWith("en");
  if (r.stated_filter_ignored === true) {
    const ignored = english
      ? r.stated_filter_ignored_label_en
      : (r.stated_filter_ignored_label_te || r.stated_filter_ignored_label_en);
    return { basis, label: String(ignored || ""), action: "preferences", ignored: true,
             summary: "", summaryTe: "" };
  }
  if (basis === "stated_preferences") {
    const label = english
      ? r.stated_filter_label_en
      : (r.stated_filter_label_te || r.stated_filter_label_en);
    const f = isObj(r.stated_filter) ? r.stated_filter : {};
    return {
      basis,
      label: String(label || ""),
      action: "preferences",
      ignored: false,
      summary: String((english ? f.summary_en : (f.summary_te || f.summary_en)) || ""),
      fields: isObj(f.fields) ? f.fields : {},
    };
  }
  return { basis, label: "", action: basis === "plausibility_band" ? "widen" : null, ignored: false };
}

/**
 * Should the "choices you saved" line render above the list?
 *
 * Not when the list is empty and the empty block is rendering: that block already
 * names the saved choices and offers both controls, and a line above it claiming the
 * list shows matches would contradict the sentence directly below it. The member read
 * top to bottom gets "showing people who match the choices you saved" and then "the
 * choices you saved found nobody" - two opposite claims about the same screen.
 */
export function shouldShowStatedLine(eligibility, rowCount) {
  if (!isObj(eligibility)) return false;
  if (eligibility.ignored) return false;
  if (eligibility.basis !== "stated_preferences") return false;
  if (!eligibility.label) return false;
  return Number(rowCount) > 0;
}

/**
 * The result count above the list, agreeing with itself in both languages.
 *
 * English needs three forms (none / one / many); Telugu needs the same three ideas,
 * and its plural is not the English one plus an s. The count is a fact the page states
 * about the member's own screen, so it has to be right at 0, at 1 and at many.
 */
export function resultsCountLabel(count, lang = "te") {
  const n = Number(count) || 0;
  if (String(lang).toLowerCase().startsWith("en")) {
    if (n === 0) return "No matching profiles found";
    if (n === 1) return "1 matching profile found";
    return `${n} matching profiles found`;
  }
  if (n === 0) return "సరిపోలే ప్రొఫైల్స్ ఏవీ లభించలేదు";
  if (n === 1) return "1 సరిపోలే ప్రొఫైల్ లభించింది";
  return `${n} సరిపోలే ప్రొఫైల్స్ లభించాయి`;
}

/** The heading over the two-profile comparison card. Everyday Telugu, no English noun. */
export const COMPARISON_HEADING = {
  en: "Details both profiles entered (verify independently)",
  te: "ఇద్దరూ ఇచ్చిన వివరాలు (స్వతంత్రంగా నిర్ధారించుకోండి)",
};

/** Does this row carry a score block at all? The page renders the control from this. */
export function hasScore(row) {
  return Boolean(isObj(row) && isObj(row.match_score) && Array.isArray(row.match_score.components));
}

/** Best fit / Newest, decided by the SERVER's answer, never by a second build flag. */
export function scoreAvailable(response) {
  return Boolean(isObj(response) && response.compatibility_score_calculated === true);
}

/** The sort value to ask for. "new" is the site's existing default and stays so. */
export function scoreSortParam(choice) {
  return choice === "best_fit" ? "score" : "new";
}
