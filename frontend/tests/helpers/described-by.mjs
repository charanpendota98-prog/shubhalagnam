/**
 * One resolver for a control's accessible description, because two specs had the same
 * single-id assumption and neither knew about the other.
 *
 * WHAT WENT WRONG. A gated picker names TWO descriptions: its own error, then the reason it
 * cannot be opened yet ("choose the field above first"). Two specs resolved the whole
 * aria-describedby string as one id - document.getElementById("a b") - which returns null, so
 * a control that announced its error perfectly well read as a control announcing nothing.
 * Both specs then reported a defect that was not there, in the opposite direction from the
 * real one. The product bug was real (the error had dropped out of the description); the
 * second bug was two harnesses that could not see a two-id description at all.
 *
 * WHY A SHARED FUNCTION AND NOT A COMMENT IN TWO FILES: a rule repeated in two files is two
 * chances to forget it, and the third spec would have re-implemented it wrongly too. This is
 * one place that is either right or red.
 *
 * It runs inside page.evaluate, so it is self-contained on purpose: no imports, no closures,
 * nothing from module scope. described-by.test.mjs exercises it against a stubbed document
 * with one id, two ids, an empty attribute and a malformed one.
 */
export function describedByTexts(attribute) {
  // The ATTRIBUTE, not an element id: the date-of-birth control carries aria-describedby and
  // has no id at all, so a resolver keyed on the control's own id silently skips it and reports
  // a field that does announce its error as one that does not.
  if (!attribute) return [];
  const value = String(attribute).trim();
  if (!value) return [];
  return value
    .split(/\s+/)
    .filter(Boolean)
    .map((id) => document.getElementById(id))
    .filter((node) => Boolean(node))
    // Trim before stripping the bullet: the summary panel's own lines are written "• text",
    // and a text node padded with spaces put the bullet out of reach of an anchored match.
    .map((node) => (node.textContent || "").trim().replace(/^•\s*/, "").replace(/\s+/g, " ").trim())
    .filter(Boolean);
}

/** True when any of the control's descriptions is exactly `line`. */
export function describedByMatches(attribute, line) {
  const wanted = String(line || "").trim().replace(/^•\s*/, "").replace(/\s+/g, " ").trim();
  if (!wanted) return false;
  return describedByTexts(attribute).some((text) => text === wanted);
}
