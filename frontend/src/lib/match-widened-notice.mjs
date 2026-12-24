/**
 * The sentence a member reads when the search widened their preferences.
 *
 * The route sends each step in both languages - detail and detail_te, the same way a
 * preference check carries note and note_te - plus the band as numbers. This module
 * joins them and never translates.
 *
 * The rule that matters: a step with no detail_te is named by its label alone rather
 * than having an English clause dropped into a Telugu sentence. That only works while
 * "no Telugu available" is a state the response can actually produce, which is why the
 * backend's copy table can leave a key out.
 */
/**
 * There is deliberately no label table here. The route sends each step's own label and
 * label_te, because a second list of the same nine keys drifts: this file knew three of
 * them, so a step for education, income, profession, diet or sub-community rendered an
 * empty banner in both languages while the backend had the Telugu all along.
 */

/**
 * One step in the member's language: the full detail when it exists, otherwise just the
 * criterion's name. "" when the criterion is unknown, so nothing is shown in a language
 * the member may not read.
 * @param {{key?: string, detail?: string, detail_te?: string}} step
 * @param {boolean} te
 */
export function widenedStepText(step, te = false) {
  const full = te ? step?.detail_te : step?.detail;
  if (typeof full === "string" && full.trim()) return full.trim();
  const label = te ? step?.label_te : step?.label;
  return typeof label === "string" ? label.trim() : "";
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
