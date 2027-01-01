/**
 * Move focus to the field a validation-summary line names.
 *
 * The register summary is a role="alert" that takes focus on submit. Before this it was
 * plain text: 15 lines, 698px tall in an 844px viewport at 390, with no anchors and no
 * controls inside it, so a keyboard user who landed on the alert had no way forward
 * except tabbing the whole form.
 *
 * The control is named by the entry itself: the summary is built from the same map that
 * decides what each field's element id is, so a line cannot point at a field by guessing at
 * a naming convention.
 *
 * Kept as a plain function over a document-like object so it can be tested without a
 * browser, and so the React component holds no DOM logic of its own.
 */
export function focusFieldFromSummary(doc, entry, fallback) {
  if (!doc || !entry) return null;
  /* THE ENTRY NAMES ITS TARGET. It used to be inferred: this function queried
     [id$="-error"],[id^="reg-error-"] - a naming convention two fields happened to follow -
     matched the error element by its text, and followed its aria-describedby. A field whose
     id followed neither convention could not be reached at all, and nothing failed, because
     the fallback looks the same as a field that is simply not there. Now the summary entry
     carries the id of the element it must focus, built from the same map the summary links
     with, and this function looks that id up and nothing else. */
  const targetId = String(entry.targetId || "").trim();
  let target = null;
  if (targetId) {
    if (typeof doc.getElementById === "function") target = doc.getElementById(targetId);
    if (!target && typeof doc.querySelector === "function") target = doc.querySelector(`[id="${targetId}"]`);
  }
  if (!target) {
    if (typeof fallback === "function") fallback();
    return null;
  }
  // The element the entry names is not always focusable: a field rendered by a component
  // that draws its own control puts the id on a wrapper, and calling focus() on a div does
  // nothing. So focus the first focusable thing inside it, or make the wrapper itself
  // focusable.
  const FOCUSABLE = 'a[href],button,input,select,textarea,[tabindex]:not([tabindex="-1"])';
  let focusTarget = target;
  const focusable = typeof target.matches === "function" && target.matches(FOCUSABLE);
  if (!focusable) {
    const inner = typeof target.querySelector === "function" ? target.querySelector(FOCUSABLE) : null;
    if (inner) focusTarget = inner;
    else if (typeof target.setAttribute === "function") target.setAttribute("tabindex", "-1");
  }
  // The id is the entry's, never a name invented from the field key: an id derived here
  // would be the naming convention coming back in through the other door.
  if (!focusTarget.id && targetId) focusTarget.id = targetId;
  if (typeof focusTarget.scrollIntoView === "function") focusTarget.scrollIntoView({ behavior: "smooth", block: "center" });
  if (typeof focusTarget.focus === "function") focusTarget.focus({ preventScroll: true });
  return focusTarget;
}
