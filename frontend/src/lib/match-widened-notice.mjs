/**
 * The sentence a member reads when the search widened their preferences.
 *
 * The route sends the steps as data - a key, and for the age step the band the member
 * stated and the band that was used - and never as a sentence, because a backend that
 * carries member-facing sentences in one language will eventually carry them in two,
 * badly. The words live here, next to the other Telugu copy on this page.
 *
 * An unknown step renders nothing rather than falling back to English: a Telugu member
 * getting the one clause that explains the widening in a language they may not read is
 * the failure this file exists to prevent.
 */
const COPY = {
  age: {
    en: (stated, widened) => `age ${stated[0]}-${stated[1]} widened to ${widened[0]}-${widened[1]}`,
    te: (stated, widened) => `వయస్సు ${stated[0]}-${stated[1]} నుంచి ${widened[0]}-${widened[1]} కి సడలించాం`,
  },
  caste: {
    en: () => "community choice not applied",
    te: () => "కులం ఎంపిక వర్తించలేదు",
  },
  marital_status: {
    en: () => "marital status not applied",
    te: () => "వైవాహిక స్థితి ఎంపిక వర్తించలేదు",
  },
};

/**
 * @param {{key?: string, stated?: number[], widened_to?: number[]}} step
 * @param {boolean} te
 * @returns {string} the step in the member's language, or "" when it cannot be said
 */
export function widenedStepText(step, te = false) {
  const key = String(step?.key || "");
  const copy = COPY[key];
  if (!copy) return "";
  const stated = Array.isArray(step?.stated) ? step.stated : [];
  const widened = Array.isArray(step?.widened_to) ? step.widened_to : [];
  if (key === "age" && (stated.length !== 2 || widened.length !== 2)) return "";
  return te ? copy.te(stated, widened) : copy.en(stated, widened);
}

/**
 * The whole notice, or "" when nothing was widened - an empty string is what keeps the
 * line off the page, so a list the gates did not empty never shows it.
 * @param {Array<object>} steps
 * @param {boolean} te
 */
export function widenedNotice(steps, te = false) {
  const parts = (Array.isArray(steps) ? steps : [])
    .map((step) => widenedStepText(step, te))
    .filter(Boolean);
  if (!parts.length) return "";
  const lead = te
    ? "మీ ప్రాధాన్యతలకు సరిపోయే ప్రొఫైల్స్ ఏవీ లేవు, కాబట్టి షరతులు సడలించాం:"
    : "No profiles matched your preferences, so we widened them:";
  return `${lead} ${parts.join("; ")}`;
}
