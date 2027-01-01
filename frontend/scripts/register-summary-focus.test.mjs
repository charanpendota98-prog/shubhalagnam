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
// The map moved to its own module so the census spec in tests/ walks the same list the page
// renders from. This file reads both: the page for what it renders, the module for the ids.
const MAP_SRC = readFileSync(new URL("../src/lib/summary-field-ids.mjs", import.meta.url), "utf8");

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
    getElementById(id) {
      return errorEls.find((e) => e.id === id) || controlEls.find((c) => c.id === id) || null;
    },
    querySelectorAll(sel) { return errorEls.filter((e) => matchesIdSelector(e.id, sel)); },
    querySelector(sel) {
      const m = /^\[aria-describedby~="(.+)"\]$/.exec(sel);
      if (!m) return null;
      return controlEls.find((c) => c.matches(sel)) || null;
    },
  };
}

// THE PREVIOUS RESOLVER, kept verbatim so the fixtures below can prove they fail it.
// It found a control by querying an id convention and matching the error text, which is
// exactly what this change removes.
function oldFocusFieldFromSummary(doc, entry, fallback) {
  const wanted = String(entry.message || "").trim();
  const ERROR_IDS = '[id$="-error"],[id^="reg-error-"]';
  const all = Array.from(doc.querySelectorAll(ERROR_IDS));
  const errorEl = all.find((el) => String(el.textContent || "").trim() === wanted) || null;
  let target = null;
  if (errorEl && errorEl.id) target = doc.querySelector(`[aria-describedby~="${errorEl.id}"]`);
  target = target || errorEl;
  if (!target) { if (typeof fallback === "function") fallback(); return null; }
  return target;
}

// 1. Activating a summary line moves focus to the control the entry names.
{
  const doc = fakeDoc({
    errors: [{ id: "r7-error", text: "Select Bride / Groom" }],
    controls: [{ id: "r7", describedBy: "r7-error" }],
  });
  const target = focusFieldFromSummary(doc, { field: "gender", message: "Select Bride / Groom", targetId: "r7" }, () => {});
  assert.ok(target, "the control the entry names must be found");
  assert.equal(doc.state.activeElement, target, "focus must land on the control, not the error text");
  assert.equal(doc.state.lastFocusOpts?.preventScroll, true, "focus must not fight the scroll that follows");
  assert.equal(doc.state.scrolled.length, 1, "the control is scrolled into view once");
}

// 2. An entry naming an element that is not on the page does not focus something arbitrary.
{
  const doc = fakeDoc({
    errors: [{ id: "r9-error", text: "Enter a valid 10-digit phone number" }],
    controls: [{ id: "r9", describedBy: "r9-error" }],
  });
  assert.equal(focusFieldFromSummary(doc, { field: "phone", message: "Phone is invalid", targetId: "absent" }, () => {}), null);
  assert.equal(doc.state.activeElement, null);
}

// 3. Nothing to land on still moves the member somewhere: the fallback runs.
{
  const doc = fakeDoc({});
  let fellBack = 0;
  focusFieldFromSummary(doc, { field: "photo", message: "Add a photo", targetId: "nowhere-at-all" }, () => { fellBack += 1; });
  assert.equal(fellBack, 1, "with no matching control the form top must be reached");
}

// 4. The first convention: an error element named <field>-error, and a control named r7.
{
  const doc = fakeDoc({
    errors: [{ id: "r7-error", text: "Select Bride / Groom" }],
    controls: [{ id: "r7", describedBy: "r7-error" }],
  });
  const target = focusFieldFromSummary(doc, { field: "gender", message: "Select Bride / Groom", targetId: "r7" }, () => {});
  assert.equal(doc.state.activeElement, target);
}

// 4b. The second convention, which the page actually uses: reg-error-<field> for the error
//     and reg-field-<field> for the field's box.
{
  const doc = fakeDoc({
    errors: [{ id: "reg-error-gender", text: "Select Bride / Groom" }],
    controls: [{ id: "reg-field-gender", describedBy: "reg-error-gender" }],
  });
  const target = focusFieldFromSummary(doc, { field: "gender", message: "Select Bride / Groom", targetId: "reg-field-gender" }, () => {});
  assert.ok(target, "an element named reg-field-<field> must be found by its id");
  assert.equal(doc.state.activeElement, target);
}

// 4c. THE WRAPPER CASE: the id sits on a div around the buttons, and a div cannot take focus.
{
  const doc = fakeDoc({
    errors: [{ id: "reg-error-gender", text: "Select Bride / Groom" }],
    controls: [{ id: "reg-field-gender", describedBy: "reg-error-gender", buttonsInside: 2 }],
  });
  const target = focusFieldFromSummary(doc, { field: "gender", message: "Select Bride / Groom", targetId: "reg-field-gender" }, () => {});
  assert.equal(target?.id, "reg-field-gender-button-0", "focus must land on the first focusable control inside the wrapper");
  assert.equal(doc.state.attributeSet, undefined, "a wrapper with focusable children must not be given a tabindex");
}

// 4d. THE FIXTURE THAT MATTERS MORE THAN THE CODE: an element whose id follows NEITHER
//     convention - not <field>-error, not reg-error-<field>, not reg-field-<field>. The old
//     resolver cannot see it at all; the new one focuses it because the entry names it.
{
  const doc = fakeDoc({
    errors: [{ id: "a7q-zone-9-msg", text: "Select Bride / Groom" }],
    controls: [{ id: "a7q-zone-9", describedBy: "" }],
  });
  const entry = { field: "gender", message: "Select Bride / Groom", targetId: "a7q-zone-9" };
  let fellBack = 0;
  const target = focusFieldFromSummary(doc, entry, () => { fellBack += 1; });
  assert.ok(target, "a target id that follows no convention must still be found");
  assert.equal(doc.state.activeElement, target, "focus must land on it");
  assert.equal(fellBack, 0, "the fallback must not run when the entry names a real element");
  // RED ON THE OLD RESOLVER, proved rather than asserted: it queries a naming convention, so
  // this element is invisible to it and it falls back.
  let oldFellBack = 0;
  const oldTarget = oldFocusFieldFromSummary(doc, entry, () => { oldFellBack += 1; });
  assert.equal(oldTarget, null, "the previous resolver must NOT find this element - if it does, the fixture proves nothing");
  assert.equal(oldFellBack, 1, "the previous resolver must fall back here");
}

// 5. The summary renders an anchor per line, pointing at the id the entry carries.
{
  assert.match(SRC, /data-summary-field=\{entry\.field\}/, "each summary line must carry its field");
  assert.match(SRC, /href=\{`#\$\{entry\.targetId\}`\}/, "each summary line must link to the id its entry carries, not to a derived name");
  assert.match(MAP_SRC, /export const SUMMARY_FIELD_IDS = \{/, "the id map must exist");
  assert.match(SRC, /import \{ SUMMARY_FIELD_IDS \} from "@\/lib\/summary-field-ids\.mjs";/, "the page must render from the shared map, not a private copy");
  assert.match(SRC, /const summaryEntry = \(field: string, message: string\)/, "entries must be built by the one constructor that attaches the id");
  assert.ok(!/\.push\(\{field:"/.test(SRC), "no producer may build an entry without its target id");
  assert.match(SRC, /onClick=\{\(e\) => \{ e\.preventDefault\(\); focusFieldFromSummary\(entry\); \}\}/,
    "activating a line must move focus, not only follow the hash");
  assert.ok(!/\u2022 \{entry\.message\}\s*<\/div>/.test(SRC), "a bare text bullet must not come back");
  assert.match(SRC, /data-error-list=""/, "the list needs its own scroll region");
  assert.match(SRC, /max-h-\[34vh\] overflow-y-auto/, "the list must be capped to the viewport and scroll");
  assert.match(SRC, /tabIndex=\{0\}/, "the scroll region must be keyboard reachable");
  assert.match(SRC, /\$\{errs\.length\} \u0c35\u0c3f\u0c35\u0c30\u0c3e\u0c32\u0c41 \u0c38\u0c30\u0c3f\u0c1a\u0c42\u0c21\u0c3e\u0c32\u0c3f:/, "the heading must state the count");
  assert.match(SRC, /errListScrolls \? \(/, "the bottom fade must be conditional on real overflow");
  assert.match(SRC, /el\.scrollHeight > el\.clientHeight \+ 1/, "overflow must be measured, not assumed");
}

// 6. Every field that can reach the summary declares an id, and the page renders it.
{
  const map = MAP_SRC.slice(MAP_SRC.indexOf("export const SUMMARY_FIELD_IDS"), MAP_SRC.indexOf("};", MAP_SRC.indexOf("export const SUMMARY_FIELD_IDS")));
  const fields = [...map.matchAll(/^\s*([a-z_]+): "([^"]+)",/gm)].map((m) => [m[1], m[2]]);
  assert.ok(fields.length >= 20, `the map must cover every field the validators push, found ${fields.length}`);
  const pushed = new Set([...SRC.matchAll(/summaryEntry\("([a-z_]+)"/g)].map((m) => m[1]));
  const unmapped = [...pushed].filter((f) => !fields.some(([k]) => k === f));
  assert.deepEqual(unmapped, [], "every field a validator pushes must have an id in the map: " + unmapped.join(", "));
  // No exceptions: every id in the map must be rendered somewhere in the page. salary,
  // work_type and children used to be excused here because they had no element to point at,
  // and that excuse is exactly what the census caught on the rendered page.
  const missing = fields.filter(([, id]) => !SRC.includes(`"${id}"`)).map(([f]) => f);
  assert.deepEqual(missing, [], "these fields' ids are declared but never rendered, so their summary line would fall back: " + missing.join(", "));
}

console.log("register summary focus: ok");
