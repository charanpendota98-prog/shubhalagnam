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
  // BOTH CONVENTIONS, because the page and this helper disagreed and nothing noticed: the
  // register page renders id="reg-error-<field>" and this query asked for ids ENDING in
  // "-error", so it returned nothing, the text match never ran, and focus never moved - for
  // every entry. Only the consent error, whose id does end in -error, ever matched.
  const ERROR_IDS = '[id$="-error"],[id^="reg-error-"]';
  const all = typeof doc.querySelectorAll === "function" ? Array.from(doc.querySelectorAll(ERROR_IDS)) : [];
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
  // The element that carries aria-describedby is not always focusable: the Bride/Groom pair
  // puts it on the div that wraps the two buttons, and calling focus() on a div does nothing.
  // So focus the first focusable thing inside it, or make the wrapper itself focusable.
  const FOCUSABLE = 'a[href],button,input,select,textarea,[tabindex]:not([tabindex="-1"])';
  let focusTarget = target;
  const focusable = typeof target.matches === "function" && target.matches(FOCUSABLE);
  if (!focusable) {
    const inner = typeof target.querySelector === "function" ? target.querySelector(FOCUSABLE) : null;
    if (inner) focusTarget = inner;
    else if (typeof target.setAttribute === "function") target.setAttribute("tabindex", "-1");
  }
  if (!focusTarget.id) focusTarget.id = `reg-field-${entry.field}`;
  if (typeof focusTarget.scrollIntoView === "function") focusTarget.scrollIntoView({ behavior: "smooth", block: "center" });
  if (typeof focusTarget.focus === "function") focusTarget.focus({ preventScroll: true });
  return focusTarget;
}
