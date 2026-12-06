/**
 * Matching v3 PR6: pure helpers for the member "confirm a choice" rows
 * (mother tongue, family type). No React, no network.
 * The save route rebuilds the WHOLE preferences dict from the payload with
 * defaults, so a save must re-send everything already stored. Otherwise a
 * choice edit would silently reset age, salary, districts, and so on.
 * Telugu strings are drafts: NEEDS_TELUGU_REVIEW (labels were reviewed in PR5b).
 */
export const CHOICE_KEYS = Object.freeze(["mother_tongues", "family_types"]);

export const CHOICE_COPY = {
  te: {
    title: "మీ ఎంపికలు నిర్ధారించండి",
    help: "నిర్ధారించిన ఎంపికలు మాత్రమే లెక్కలోకి వస్తాయి. ఏదైనా అంటే ఖాళీగా ఉంచండి.",
    count: "ఈ ఎంపికను లెక్కించు",
    any: "ఏదైనా",
    save: "సేవ్ చేయండి",
    saving: "సేవ్ అవుతోంది…",
    saved: "సేవ్ అయింది",
    failed: "సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి.",
    loadFailed: "ఎంపికలు లోడ్ కాలేదు.",
  },
  en: {
    title: "Confirm your choices",
    help: "Only choices you confirm are counted. Leave a row empty for any.",
    count: "Count this choice",
    any: "Any",
    save: "Save",
    saving: "Saving…",
    saved: "Saved",
    failed: "Could not save. Please retry.",
    loadFailed: "Could not load your choices.",
  },
};

function strList(v) {
  return Array.isArray(v) ? v.filter((x) => typeof x === "string" && x.trim()).map((x) => x.trim()) : [];
}

/** Editor state from stored preferences. Unknown or malformed values read as empty. */
export function choiceStateFrom(prefs) {
  const p = prefs && typeof prefs === "object" ? prefs : {};
  const confirmed = new Set(strList(p.confirmed));
  const out = {};
  for (const key of CHOICE_KEYS) out[key] = { values: strList(p[key]), counted: confirmed.has(key) };
  return out;
}

/** Toggle one option. Picking nothing is "Any" and always stores [] and un-counts the row. */
export function toggleOption(state, key, option) {
  if (!CHOICE_KEYS.includes(key)) return state;
  const row = state[key] || { values: [], counted: false };
  const has = row.values.includes(option);
  const values = has ? row.values.filter((v) => v !== option) : [...row.values, option];
  return { ...state, [key]: { values, counted: values.length ? row.counted : false } };
}

export function setAny(state, key) {
  if (!CHOICE_KEYS.includes(key)) return state;
  return { ...state, [key]: { values: [], counted: false } };
}

export function setCounted(state, key, counted) {
  if (!CHOICE_KEYS.includes(key)) return state;
  const row = state[key] || { values: [], counted: false };
  return { ...state, [key]: { values: row.values, counted: !!counted && row.values.length > 0 } };
}

// Stored keys the save route reads, copied through untouched.
const PASS_THROUGH = ["age_min", "age_max", "height_min", "height_max", "castes", "sub_castes", "caste_no_bar",
  "educations", "jobs", "min_salary", "districts", "marital_statuses", "diet", "notes", "must_have"];

/**
 * Full payload for POST /api/profile/preferences: everything stored, plus the
 * edited rows. `confirmed` keeps every key the member already confirmed and
 * only adds or removes the two keys this panel owns. `states` is re-sent only
 * when the member chose it (states_explicit), so a default never turns into a choice.
 */
export function buildSavePayload(tsapId, stored, state) {
  const p = stored && typeof stored === "object" ? stored : {};
  const payload = { tsap_id: tsapId };
  for (const k of PASS_THROUGH) if (p[k] !== undefined && p[k] !== null) payload[k] = p[k];
  if (p.states_explicit === true && Array.isArray(p.states)) payload.states = p.states;
  const confirmed = strList(p.confirmed).filter((k) => !CHOICE_KEYS.includes(k));
  for (const key of CHOICE_KEYS) {
    const row = state[key] || { values: [], counted: false };
    payload[key] = row.values.slice(0, 10);
    if (row.counted && row.values.length) confirmed.push(key);
  }
  payload.confirmed = confirmed;
  return payload;
}
