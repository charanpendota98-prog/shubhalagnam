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
const FOCUSABLE = 'a[href],button,input,select,textarea,[tabindex]:not([tabindex="-1"])';
/* Form controls only: a link inside the form (the summary's own lines are anchors) is not
   the start of the form. */
const FORM_CONTROL = 'input:not([type="hidden"]),select,textarea,button';

/* A visible one. The photo card's first control in the DOM is a hidden file input that the
   gallery button opens; focusing it does nothing, which looks identical to a dead line. */
function firstVisible(scope, selector) {
  if (!scope) return null;
  if (typeof scope.querySelectorAll !== "function") {
    return typeof scope.querySelector === "function" ? scope.querySelector(selector) : null;
  }
  for (const el of scope.querySelectorAll(selector)) {
    const rects = typeof el.getClientRects === "function" ? el.getClientRects() : null;
    if (!rects || rects.length > 0) return el;
  }
  return null;
}

function firstControl(scope) {
  return firstVisible(scope, FORM_CONTROL);
}

function moveFocus(el) {
  if (!el) return null;
  if (typeof el.scrollIntoView === "function") el.scrollIntoView({ behavior: "smooth", block: "center" });
  if (typeof el.focus === "function") el.focus({ preventScroll: true });
  return el;
}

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
  /* No element carries the id. Leaving focus on the summary link is the one outcome that
     helps nobody: the page scrolls, nothing is announced, and the next Tab starts from the
     summary again. Land on the first control of the form instead - the same place a
     form-level failure points - and only call the caller's fallback when there is no form. */
  if (!target) {
    const form = typeof doc.querySelector === "function" ? doc.querySelector("form") : null;
    const first = firstControl(form);
    if (first) return moveFocus(first);
    if (typeof fallback === "function") fallback();
    return null;
  }
  /* A form is not focusable and its first focusable descendant is not the field: the error
     summary sits inside the form, so the old "first focusable thing inside" rule focused the
     list the member was already on. A form target means "start of the form", which is its
     first control. */
  const isForm = String(target.tagName || "").toUpperCase() === "FORM";
  let focusTarget = target;
  if (isForm) {
    focusTarget = firstControl(target) || target;
  } else if (!(typeof target.matches === "function" && target.matches(FOCUSABLE))) {
    // The element the entry names is not always focusable: a field rendered by a component
    // that draws its own control puts the id on a wrapper, and calling focus() on a div does
    // nothing. So focus the first focusable thing inside it, or make the wrapper focusable.
    const inner = firstVisible(target, FOCUSABLE);
    if (inner) focusTarget = inner;
    else if (typeof target.setAttribute === "function") target.setAttribute("tabindex", "-1");
  }
  /* A disabled control cannot take focus, and a summary line that silently does nothing is
     the defect this whole function exists to remove. The field's own wrapper is the honest
     target then: it is on screen, it carries the id, and it is where the control will be
     once the field it depends on is answered. */
  if (focusTarget && focusTarget.disabled === true) {
    /* The wrapper when the control itself is the target (a disabled select trigger), the
       wrapper's parent when the target is the wrapper and the control inside it is off. */
    const wrapper = focusTarget === target ? target.parentElement : target;
    if (wrapper && typeof wrapper.setAttribute === "function") {
      wrapper.setAttribute("tabindex", "-1");
      focusTarget = wrapper;
    }
  }
  /* THE ID IS NEVER REWRITTEN HERE. This function used to copy the entry's id onto whatever
     it focused, which is how the form-level line turned the error list into a second
     #register-form while the <form> still carried it. The entry names an element that its
     owner rendered with that id; if that element does not exist, the branch above says so. */
  return moveFocus(focusTarget);
}
