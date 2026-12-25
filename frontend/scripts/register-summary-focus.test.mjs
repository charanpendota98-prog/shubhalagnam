/**
 * The validation summary must be a way in, not a wall.
 *
 * Measured on live 5d9cb96f at 390: submitting the register form empty marks 15 fields
 * aria-invalid and renders a role="alert" summary 698px tall in an 844px viewport. The
 * items were plain text - no anchors, no buttons, nothing to activate - so a keyboard
 * user who lands on the alert (which is what the page does on submit) could only tab
 * through the entire form.
 *
 * These tests pin the two things that make a difference: each line is an anchor to its
 * field, and activating it moves focus to that control rather than only scrolling.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { focusFieldFromSummary } from "../src/lib/summary-focus.mjs";

const SRC = readFileSync(new URL("../src/app/(telugu)/register/page-client.tsx", import.meta.url), "utf8");

const FOCUSABLE = 'a[href],button,input,select,textarea,[tabindex]:not([tabindex="-1"])';

// The fake document reads the ID SELECTOR the way a browser would - by matching each id
// against the selector's parts - rather than by comparing the selector string. The first
// version of this file did the latter, which is why it agreed with a helper that queried
// [id$="-error"] while the page rendered id="reg-error-<field>": a fake that only recognises
// the selector the code happens to use can never disagree with the code.
function matchesIdSelector(id, sel) {
  return sel.split(",").some((part) => {
    const s = part.trim();
    if (s === '[id$="-error"]') return id.endsWith("-error");
    if (s === '[id^="reg-error-"]') return id.startsWith("reg-error-");
    return false;
  });
}

function fakeDoc({ errors = [], controls = [] } = {}) {
  const state = { activeElement: null, scrolled: [] };
  const errorEls = errors.map(({ id, text }) => ({ id, textContent: text, focus() {}, scrollIntoView() {} }));
  const controlEls = controls.map(({ id, describedBy, buttonsInside = 0 }) => {
    const el = {
      id,
      focused: false,
      focus(opts) { this.focused = true; state.activeElement = this; state.lastFocusOpts = opts; },
      scrollIntoView(arg) { state.scrolled.push({ id, arg }); },
      // A plain control is focusable; a wrapper that holds buttons is not, which is exactly
      // the Bride/Groom case: aria-describedby sits on the div, not on the buttons.
      matches(sel) {
        if (sel === `[aria-describedby~="${describedBy}"]`) return true;
        return buttonsInside === 0 && sel === FOCUSABLE;
      },
    };
    if (buttonsInside > 0) {
      const buttons = Array.from({ length: buttonsInside }, (_, i) => ({
        id: `${id || "wrapper"}-button-${i}`,
        focus(opts) { state.activeElement = this; state.lastFocusOpts = opts; },
        scrollIntoView(arg) { state.scrolled.push({ id: this.id, arg }); },
        matches(sel) { return sel === FOCUSABLE; },
      }));
      el.querySelector = (sel) => (sel === FOCUSABLE ? buttons[0] : null);
      el.setAttribute = (name, value) => { state.attributeSet = { name, value }; };
    }
    return el;
  });
  return {
    state,
    querySelectorAll(sel) { return errorEls.filter((e) => matchesIdSelector(e.id, sel)); },
    querySelector(sel) {
      const m = /^\[aria-describedby~="(.+)"\]$/.exec(sel);
      if (!m) return null;
      return controlEls.find((c) => c.matches(sel)) || null;
    },
  };
}

// 1. Activating a summary line moves focus to the field it names.
{
  const doc = fakeDoc({
    errors: [{ id: "r7-error", text: "Select Bride / Groom" }],
    controls: [{ id: "r7", describedBy: "r7-error" }],
  });
  const target = focusFieldFromSummary(doc, { field: "gender", message: "Select Bride / Groom" }, () => {});
  assert.ok(target, "a control must be found for the message");
  assert.equal(doc.state.activeElement, target, "focus must land on the control, not the error text");
  assert.equal(doc.state.lastFocusOpts?.preventScroll, true, "focus must not fight the scroll that follows");
  assert.equal(doc.state.scrolled.length, 1, "the control is scrolled into view once");
}

// 2. The line and the field cannot drift: the message is matched against the field's own
//    error element, so a rewording on one side without the other stops matching.
{
  const doc = fakeDoc({
    errors: [{ id: "r9-error", text: "Enter a valid 10-digit phone number" }],
    controls: [{ id: "r9", describedBy: "r9-error" }],
  });
  assert.equal(focusFieldFromSummary(doc, { field: "phone", message: "Phone is invalid" }, () => {}), null);
  assert.equal(doc.state.activeElement, null, "a message that matches no field must not focus something arbitrary");
}

// 3. Nothing to land on still moves the member somewhere: the fallback runs.
{
  const doc = fakeDoc({});
  let fellBack = 0;
  focusFieldFromSummary(doc, { field: "photo", message: "Add a photo" }, () => { fellBack += 1; });
  assert.equal(fellBack, 1, "with no matching control the form top must be reached");
}

// 4. A control with no id gets the id the anchor points at, so the href is real.
{
  const doc = fakeDoc({
    errors: [{ id: "r11-error", text: "Select district / city" }],
    controls: [{ id: "", describedBy: "r11-error" }],
  });
  const target = focusFieldFromSummary(doc, { field: "district", message: "Select district / city" }, () => {});
  assert.equal(target.id, "reg-field-district");
}

// 4b. THE PAGE'S OWN CONVENTION, which is the case that would have caught the defect: the
//     register page renders id="reg-error-<field>", not "<field>-error". A helper that only
//     queried [id$="-error"] found nothing here and left focus on the summary link.
{
  const doc = fakeDoc({
    errors: [{ id: "reg-error-gender", text: "Select Bride / Groom" }],
    controls: [{ id: "", describedBy: "reg-error-gender" }],
  });
  const target = focusFieldFromSummary(doc, { field: "gender", message: "Select Bride / Groom" }, () => {});
  assert.ok(target, "an error element named reg-error-<field> must be found");
  assert.equal(doc.state.activeElement, target, "focus must land on the control that describes it");
}

// 4c. AND THE WRAPPER CASE: the Bride/Groom pair puts aria-describedby on the div around the
//     buttons, and a div cannot take focus. Focus must land on the first button inside it.
{
  const doc = fakeDoc({
    errors: [{ id: "reg-error-gender", text: "Select Bride / Groom" }],
    controls: [{ id: "", describedBy: "reg-error-gender", buttonsInside: 2 }],
  });
  const target = focusFieldFromSummary(doc, { field: "gender", message: "Select Bride / Groom" }, () => {});
  assert.equal(target?.id, "wrapper-button-0", "focus must land on the first focusable control inside the wrapper");
  assert.equal(doc.state.activeElement, target, "the wrapper itself cannot hold focus, so it must not be the target");
  assert.equal(doc.state.attributeSet, undefined, "a wrapper with focusable children must not be given a tabindex");
}

// 5. The summary renders an anchor per line, not text: this is the structural half of
//    "anchors in the alert equals aria-invalid fields", which the DOM itself can only
//    confirm on a build.
{
  const summary = SRC.slice(SRC.indexOf('role="alert"'), SRC.indexOf('role="alert"') + 2000);
  assert.match(SRC, /data-summary-field=\{entry\.field\}/, "each summary line must carry its field");
  assert.match(SRC, /href=\{`#\$\{SUMMARY_FIELD_IDS\[entry\.field\] \|\| `reg-field-\$\{entry\.field\}`\}`\}/,
    "each summary line must link to the field id the DOM already carries, falling back to reg-field-<field>");
  assert.match(SRC, /const SUMMARY_FIELD_IDS: Record<string, string> = \{/, "the id map must exist");
  assert.match(SRC, /religion: "quick-religion"/, "the map must use the ids the fields already have");
  assert.match(SRC, /onClick=\{\(e\) => \{ e\.preventDefault\(\); focusFieldFromSummary\(entry\); \}\}/,
    "activating a line must move focus, not only follow the hash");
  assert.ok(!/• \{entry\.message\}\s*<\/div>/.test(SRC), "a bare text bullet must not come back");
  // The list must stay complete and fit: a capped, keyboard-scrollable region, never a
  // shortened message or a hidden line.
  assert.match(SRC, /data-error-list=""/, "the list needs its own scroll region");
  assert.match(SRC, /max-h-\[34vh\] overflow-y-auto/, "the list must be capped to the viewport and scroll");
  assert.match(SRC, /tabIndex=\{0\}/, "the scroll region must be keyboard reachable");
  assert.match(SRC, /\$\{errs\.length\} వివరాలు సరిచూడాలి:/, "the heading must state the count");
  // A cap that ends on a line boundary reads as a complete list, so the overflow has to be
  // visible: a fade at the bottom edge, drawn only when the list really overflows.
  assert.match(SRC, /errListScrolls \? \(/, "the bottom fade must be conditional on real overflow");
  assert.match(SRC, /bg-gradient-to-t from-rose-50 to-transparent/, "the fade must be a visible gradient");
  assert.match(SRC, /aria-hidden="true" className="pointer-events-none absolute inset-x-0 bottom-0/, "the fade must be aria-hidden and must not eat clicks");
  assert.match(SRC, /el\.scrollHeight > el\.clientHeight \+ 1/, "overflow must be measured, not assumed");
  assert.ok(summary.length > 0);
}

console.log("register summary focus: ok");
