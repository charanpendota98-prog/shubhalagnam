/**
 * The compare page's sign-in alert, held by the component's own code.
 *
 * Mechanism, so a later reader knows what was actually compared: this test does not
 * re-implement the component. It slices the real `if (!result.ok) { ... }` block and the
 * real SIGN_IN_TO_COMPARE const out of ProfileCompareStudio.tsx at the tree under test,
 * and executes that block against fake results. If someone rewrites the block, this test
 * runs the rewrite, so it cannot pass by describing a version of the file that no longer
 * exists.
 *
 * What it holds: a 401 shows the page's own sign-in sentence in the reader's language,
 * not the API client's generic fallback (which told a visitor who had never signed in to
 * "sign in again", and which arrived in English inside the Telugu page because the server
 * answered in English). The 500 case is the control: a non-auth failure must still show
 * the server's message, so a blanket rewrite that replaces every error cannot satisfy it.
 *
 * Does NOT do: it asserts no wording of its own beyond the const the page already shows, so a
 * copy edit to SIGN_IN_TO_COMPARE passes; it does not render the component, so it holds the
 * decision that picks the sentence rather than the painted alert; and it says nothing about the
 * API client's own 401 fallback in src/lib/api.ts, which is a separate change on
 * fix/telugu-error-payloads-f1a84cf7.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SOURCE = fs.readFileSync(path.join(ROOT, "src/components/ProfileCompareStudio.tsx"), "utf8");
const TELUGU = /[\u0c00-\u0c7f]/;

function sliceBlock(source) {
  const start = source.indexOf("if (!result.ok) {");
  assert.notEqual(start, -1, "ProfileCompareStudio.tsx no longer has an `if (!result.ok) {` block; this test has lost its subject");
  let depth = 0;
  for (let i = start; i < source.length; i += 1) {
    if (source[i] === "{") depth += 1;
    else if (source[i] === "}") {
      depth -= 1;
      if (depth === 0) return source.slice(start, i + 1);
    }
  }
  throw new Error("unbalanced braces after `if (!result.ok) {`");
}

function sliceConst(source) {
  const start = source.indexOf("const SIGN_IN_TO_COMPARE");
  assert.notEqual(start, -1, "the sign-in sentence is no longer a single shared const; the alert and the paragraph have drifted apart");
  const end = source.indexOf("} as const;", start);
  assert.notEqual(end, -1, "SIGN_IN_TO_COMPARE is no longer declared `as const`");
  return source.slice(start, end + "} as const;".length).replace(" as const;", ";");
}

const BLOCK = sliceBlock(SOURCE);
const SIGN_IN = new Function(`${sliceConst(SOURCE)} return SIGN_IN_TO_COMPARE;`)();

function run({ status, lang, error, errorTelugu }) {
  const captured = {};
  const runner = new Function(
    "te", "result", "setError", "setNeedsLogin", "SIGN_IN_TO_COMPARE",
    `${BLOCK}`,
  );
  runner(
    lang === "te",
    { ok: false, status, error, errorTelugu, needsLogin: false },
    (value) => { captured.error = value; },
    (value) => { captured.needsLogin = value; },
    SIGN_IN,
  );
  return captured;
}

test("the sign-in sentence exists in both languages and only one of them is Telugu", () => {
  assert.ok(SIGN_IN.te.trim(), "SIGN_IN_TO_COMPARE.te is empty");
  assert.ok(SIGN_IN.en.trim(), "SIGN_IN_TO_COMPARE.en is empty");
  assert.match(SIGN_IN.te, TELUGU, "the Telugu sentence contains no Telugu script");
  assert.doesNotMatch(SIGN_IN.en, TELUGU, "the English sentence contains Telugu script");
});

test("a 401 in Telugu shows the page's Telugu sentence, not the server's English fallback", () => {
  const shown = run({
    status: 401,
    lang: "te",
    error: "Your session has expired or sign-in is required.",
    errorTelugu: "",
  });
  assert.equal(shown.error, SIGN_IN.te);
  assert.equal(shown.needsLogin, true);
  assert.doesNotMatch(shown.error, /[A-Za-z]{4,}/, "the Telugu reader is still shown English copy");
});

test("a 401 in English shows the page's sentence, not 'sign in again'", () => {
  const shown = run({
    status: 401,
    lang: "en",
    error: "Your session has expired or sign-in is required.",
    errorTelugu: "మీ ఖాతాలోకి మళ్లీ ప్రవేశించండి.",
  });
  assert.equal(shown.error, SIGN_IN.en);
  assert.equal(shown.needsLogin, true);
  assert.doesNotMatch(shown.error, /sign in again/i);
});

test("a 500 still shows the server's message, in both languages", () => {
  const te = run({ status: 500, lang: "te", error: "A server problem occurred.", errorTelugu: "" });
  assert.equal(te.error, "A server problem occurred.");
  assert.equal(te.needsLogin, false);
  const en = run({ status: 500, lang: "en", error: "A server problem occurred.", errorTelugu: "" });
  assert.equal(en.error, "A server problem occurred.");
  assert.equal(en.needsLogin, false);
});

test("the paragraph above the button reads from the same sentence the alert does", () => {
  const paragraph = SOURCE.slice(SOURCE.indexOf("Enter profile IDs"), SOURCE.indexOf("Enter profile IDs") + 900);
  assert.match(paragraph, /\{te \? SIGN_IN_TO_COMPARE\.te : SIGN_IN_TO_COMPARE\.en\}/, "the page's own paragraph no longer reads SIGN_IN_TO_COMPARE, so the alert and the page can disagree");
});
