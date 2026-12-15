/**
 * Matching v1: pure helpers for the member "confirm your choices" panel.
 * No React, no network.
 *
 * A choice counts toward "N matched of M" only when the member confirms it, and
 * the engine needs three confirmed choices before it shows any count. The panel
 * therefore lists every choice the member has already set (in /me preferences)
 * and lets them confirm each one; it never re-edits the values themselves.
 *
 * Religion first: the Hindu-only choices are offered only to a Hindu member.
 * Telugu strings are drafts: NEEDS_TELUGU_REVIEW.
 */

/** Choices the engine can count (match_fit.NICE_KEYS), minus the Hindu-only ones. */
export const CHOICE_KEYS = Object.freeze([
  "sub_castes", "educations", "jobs", "districts", "states",
  "diet", "mother_tongues", "family_types", "height", "min_salary",
]);

/** Hindu-only choices: never read, shown or counted for another religion. */
export const HINDU_ONLY_KEYS = Object.freeze(["stars", "rasis", "gothram_exclude", "dosham"]);

/** The three fields the member can also mark "must have" (match_fit.MUST_HAVE_ALLOWED). */
export const MUST_HAVE_KEYS = Object.freeze(["age", "castes", "marital_statuses"]);

/** How many confirmed choices the engine needs before it shows a count. */
export const MIN_CONFIRMED_FOR_COUNT = 3;

/** "list" = many values, "single" = one value, "range" = min/max, "bool" = on/off. */
export const CHOICE_KIND = Object.freeze({
  sub_castes: "list", educations: "list", jobs: "list", districts: "list", states: "list",
  diet: "single", mother_tongues: "list", family_types: "list", height: "range",
  min_salary: "single", stars: "list", rasis: "list", gothram_exclude: "bool", dosham: "single",
});

/**
 * A must-have that no profile can satisfy is refused by the save route, because
 * the member would otherwise save it, reload, and find every match gone. The
 * panel keeps the switch off and says why, in the same words as the row.
 * Telugu is a draft: NEEDS_TELUGU_REVIEW, and it uses the row's own word for the
 * field so the message reads as being about that switch.
 */
export const MUST_BLOCKED_COPY = {
  te: {
    title: "ఇది ఇప్పుడు సాధ్యం కాదు",
    castes: "ఇంకా ఏ ప్రొఫైల్‌లోనూ కులం ఇవ్వలేదు. కులాన్ని తప్పనిసరి చేస్తే ఏ ప్రొఫైల్ కనిపించదు.",
    age: "ఇంకా ఏ ప్రొఫైల్‌లోనూ వయస్సు ఇవ్వలేదు. వయస్సును తప్పనిసరి చేస్తే ఏ ప్రొఫైల్ కనిపించదు.",
    marital_statuses: "ఇంకా ఏ ప్రొఫైల్‌లోనూ వైవాహిక స్టేటస్ ఇవ్వలేదు. దాన్ని తప్పనిసరి చేస్తే ఏ ప్రొఫైల్ కనిపించదు.",
    hint: "ఇప్పుడు ఆఫ్‌లో ఉంచండి. ప్రొఫైల్‌లో ఆ వివరం ఉంటే అది మీ జతల లెక్కలోకి వస్తుంది.",
    other: "ఈ వివరం ఇంకా ఏ ప్రొఫైల్‌లోనూ లేదు. దాన్ని తప్పనిసరి చేస్తే ఏ ప్రొఫైల్ కనిపించదు.",
  },
  en: {
    title: "This cannot be a must-have yet",
    castes: "No profile has listed a community yet, so making community a must-have would hide every match.",
    age: "No profile has listed an age yet, so making age a must-have would hide every match.",
    marital_statuses: "No profile has listed a marital status yet, so making it a must-have would hide every match.",
    hint: "Leave it off for now. It still counts toward your matches when a profile lists it.",
    other: "No profile has listed this yet, so making it a must-have would hide every match.",
  },
};

/** The sentence to show under the switch, for the field the server refused. */
export function mustHaveBlockedMessage(field, lang = "te") {
  const copy = MUST_BLOCKED_COPY[lang === "en" ? "en" : "te"];
  const key = typeof field === "string" && Object.prototype.hasOwnProperty.call(copy, field) ? field : "other";
  return `${copy[key]} ${copy.hint}`;
}

/** The heading above that sentence. */
export function mustHaveBlockedTitle(lang = "te") {
  return MUST_BLOCKED_COPY[lang === "en" ? "en" : "te"].title;
}

export const CHOICE_COPY = {
  te: {
    title: "మీ ఎంపికలు నిర్ధారించండి",
    help: "మీరు ఇప్పటికే పెట్టిన ఎంపికలు ఇక్కడ కనిపిస్తాయి. నిర్ధారించిన ఎంపికలు మాత్రమే లెక్కలోకి వస్తాయి.",
    count: "ఈ ఎంపికను లెక్కించు",
    clear: "తీసివేయండి",
    mustTitle: "తప్పనిసరి అని గుర్తించండి",
    mustHelp: "గుర్తించిన వివరం ఇవ్వని ప్రొఫైల్స్ జాబితాలో కనిపించవు.",
    mustAge: "వయస్సు తప్పనిసరి",
    mustCaste: "కులం తప్పనిసరి",
    mustMarital: "వైవాహిక స్టేటస్ తప్పనిసరి",
    needMore: (need) => `ఇంకా ${need} ఎంపికలు నిర్ధారిస్తే లెక్క కనిపిస్తుంది.`,
    enough: (n) => `${n} ఎంపికలు నిర్ధారించారు.`,
    empty: "మీ ప్రాధాన్యతలు ఇంకా సెట్ చేయలేదు.",
    editLink: "ప్రాధాన్యతలు మార్చండి",
    save: "సేవ్ చేయండి",
    saving: "సేవ్ అవుతోంది…",
    saved: "సేవ్ అయింది",
    failed: "సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి.",
    loadFailed: "ఎంపికలు లోడ్ కాలేదు.",
  },
  en: {
    title: "Confirm your choices",
    help: "These are the choices you already set. Only the ones you confirm are counted.",
    count: "Count this choice",
    clear: "Remove",
    mustTitle: "Mark as must have",
    mustHelp: "Profiles that leave these blank will not be listed.",
    mustAge: "Age is a must",
    mustCaste: "Community is a must",
    mustMarital: "Marital status is a must",
    needMore: (need) => `Confirm ${need} more to see the count.`,
    enough: (n) => `${n} choices confirmed.`,
    empty: "You have not set partner preferences yet.",
    editLink: "Change preferences",
    save: "Save",
    saving: "Saving…",
    saved: "Saved",
    failed: "Could not save. Please retry.",
    loadFailed: "Could not load your choices.",
  },
};

const ANY = new Set(["any", "all", "no preference", "ఏదైనా", "అన్నీ"]);
const OFF = new Set(["false", "no", "0", "off"]);

function strList(v) {
  return Array.isArray(v) ? v.filter((x) => typeof x === "string" && x.trim()).map((x) => x.trim()) : [];
}

function str(v) {
  return typeof v === "string" ? v.trim() : "";
}

/** True when the viewer's religion allows the Hindu-only choices. */
export function hinduChoicesAllowed(religion) {
  return str(religion).toLowerCase() === "hindu";
}

/** Every key this member may see: the common choices plus, for a Hindu, the Hindu-only ones. */
export function allowedChoiceKeys(religion) {
  return hinduChoicesAllowed(religion) ? [...CHOICE_KEYS, ...HINDU_ONLY_KEYS] : [...CHOICE_KEYS];
}

/** The member's stored choice for one key, as display values. Never invents a value. */
export function storedValues(prefs, key) {
  const p = prefs && typeof prefs === "object" ? prefs : {};
  const kind = CHOICE_KIND[key];
  if (kind === "list") {
    // The stored TS/AP default is not a choice the member made, so it is never offered.
    if (key === "states" && p.states_explicit !== true) return [];
    return strList(p[key]);
  }
  if (kind === "single") {
    const value = str(p[key]);
    return value && !ANY.has(value.toLowerCase()) ? [value] : [];
  }
  if (kind === "range") {
    if (key === "height") return [str(p.height_min), str(p.height_max)].filter(Boolean);
    return [];
  }
  if (kind === "bool") {
    const value = p[key];
    if (typeof value === "string") {
      const text = value.trim().toLowerCase();
      return text && !ANY.has(text) && !OFF.has(text) ? ["on"] : [];
    }
    return value ? ["on"] : [];
  }
  return [];
}

/**
 * Editor state from stored preferences. Hindu-only rows exist only for a Hindu
 * member, so a Muslim or Christian member can never confirm one.
 */
export function choiceStateFrom(prefs, religion) {
  const confirmed = new Set(strList(prefs && prefs.confirmed));
  const out = {};
  for (const key of allowedChoiceKeys(religion)) {
    const values = storedValues(prefs, key);
    out[key] = { kind: CHOICE_KIND[key], values, counted: confirmed.has(key) && values.length > 0 };
  }
  return out;
}

/** True when this row still carries a choice (so it can be counted or removed). */
export function hasChoice(state, key) {
  const row = state && state[key];
  return !!(row && Array.isArray(row.values) && row.values.length > 0);
}

/** Rows with a choice, in a stable order, for rendering. */
export function choiceRows(state, religion) {
  return allowedChoiceKeys(religion).filter((key) => hasChoice(state, key));
}

/** Count or un-count one choice. An empty row can never be counted. */
export function setCounted(state, key, counted) {
  if (!CHOICE_KIND[key]) return state;
  const row = state[key] || { kind: CHOICE_KIND[key], values: [], counted: false };
  return { ...state, [key]: { ...row, counted: !!counted && row.values.length > 0 } };
}

/** How many choices the member has confirmed (the number the engine compares). */
export function confirmedCount(state) {
  if (!state || typeof state !== "object") return 0;
  return Object.keys(CHOICE_KIND).filter((key) => hasChoice(state, key) && state[key].counted).length;
}

/** The line that tells the member where they stand against the three-choice rule. */
export function progressLine(state, lang = "te") {
  const copy = lang === "en" ? CHOICE_COPY.en : CHOICE_COPY.te;
  const n = confirmedCount(state);
  return n >= MIN_CONFIRMED_FOR_COUNT ? copy.enough(n) : copy.needMore(MIN_CONFIRMED_FOR_COUNT - n);
}

/** Must-have editor state from stored preferences. */
export function mustHaveStateFrom(prefs) {
  const stored = new Set(strList(prefs && prefs.must_have));
  return { age: stored.has("age"), castes: stored.has("castes"), marital_statuses: stored.has("marital_statuses") };
}

/** Only a field the member actually chose can be a must-have. */
export function mustHaveAllowed(prefs, key) {
  const p = prefs && typeof prefs === "object" ? prefs : {};
  if (key === "age") return true;
  if (key === "castes") return strList(p.castes).length > 0 && p.caste_no_bar !== true;
  if (key === "marital_statuses") return strList(p.marital_statuses).length > 0;
  return false;
}

export function toggleMustHave(state, key, on) {
  if (!MUST_HAVE_KEYS.includes(key)) return state;
  return { ...state, [key]: !!on };
}

// Stored keys this panel does not edit, copied through untouched.
const PASS_THROUGH = ["age_min", "age_max", "castes", "caste_no_bar", "marital_statuses", "notes"];

/**
 * Full payload for POST /api/profile/preferences: everything stored, plus this
 * panel's edits. The save route rebuilds the whole preferences dict from the
 * payload, so a partial payload would reset age, salary, districts and the rest.
 * `states` is re-sent only when the member chose it (states_explicit), so the
 * stored TS/AP default never turns into a choice they did not make.
 */
export function buildSavePayload(tsapId, stored, state, mustHave) {
  const p = stored && typeof stored === "object" ? stored : {};
  const payload = { tsap_id: tsapId };
  for (const key of PASS_THROUGH) if (p[key] !== undefined && p[key] !== null) payload[key] = p[key];
  if (p.states_explicit === true && Array.isArray(p.states)) payload.states = p.states;

  const confirmed = [];
  for (const key of Object.keys(CHOICE_KIND)) {
    const row = state && state[key];
    if (!row) continue;
    // States are sent only when the member chose them (handled above).
    if (key === "states" && p.states_explicit !== true) continue;
    const values = Array.isArray(row.values) ? row.values.filter((v) => typeof v === "string" && v.trim()) : [];
    if (CHOICE_KIND[key] === "range" && key === "height") {
      payload.height_min = values[0] || "";
      payload.height_max = values[1] || "";
      if (row.counted && values.length) confirmed.push(key);
      continue;
    }
    if (CHOICE_KIND[key] === "bool") {
      payload[key] = row.counted || values.length ? true : false;
      if (row.counted && values.length) confirmed.push(key);
      continue;
    }
    if (CHOICE_KIND[key] === "single") {
      payload[key] = values[0] || "Any";
      if (row.counted && values.length) confirmed.push(key);
      continue;
    }
    payload[key] = values.slice(0, 10);
    if (row.counted && values.length) confirmed.push(key);
  }
  payload.confirmed = confirmed;

  const must = MUST_HAVE_KEYS.filter((key) => mustHave && mustHave[key] === true);
  payload.must_have = must;
  return payload;
}
