/**
 * Move focus to the field a validation-summary line names.
 *
 * The register summary is a role="alert" that takes focus on submit. Before this it was
 * plain text: 15 lines, 698px tall in an 844px viewport at 390, with no anchors and no
 * controls inside it, so a keyboard user who landed on the alert had no way forward
 * except tabbing the whole form.
 *
 * The control is found through wiring the form already has: every field with an error
 * points aria-describedby at its own error element, and that element carries the same
 * string the summary shows. So the line and the field cannot drift apart, and no second
 * wording is introduced.
 *
 * Kept as a plain function over a document-like object so it can be tested without a
 * browser, and so the React component holds no DOM logic of its own.
 */
export function focusFieldFromSummary(doc, entry, fallback) {
  if (!doc || !entry) return null;
  const wanted = String(entry.message || "").trim();
  const all = typeof doc.querySelectorAll === "function" ? Array.from(doc.querySelectorAll('[id$="-error"]')) : [];
  const errorEl = all.find((el) => String(el.textContent || "").trim() === wanted) || null;
  let target = null;
  if (errorEl && errorEl.id && typeof doc.querySelector === "function") {
    target = doc.querySelector(`[aria-describedby~="${errorEl.id}"]`);
  }
  target = target || errorEl;
  if (!target) {
    if (typeof fallback === "function") fallback();
    return null;
  }
  if (!target.id) target.id = `reg-field-${entry.field}`;
  if (typeof target.scrollIntoView === "function") target.scrollIntoView({ behavior: "smooth", block: "center" });
  if (typeof target.focus === "function") target.focus({ preventScroll: true });
  return target;
}
