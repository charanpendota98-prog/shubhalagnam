import test from "node:test";
import assert from "node:assert/strict";
import { checkPair, scanSource, englishRatio, isNonCopy, csvCell, summarize } from "./i18n-audit.mjs";

const kinds = (te, en) => checkPair(te, en).map((f) => f[0]);

test("te slot without Telugu is reported, identical slots are te_equals_en", () => {
  assert.deepEqual(kinds("Save your profile now", "Save your photo now"), ["te_no_telugu"]);
  assert.deepEqual(kinds("Push alerts disabled.", "Push alerts disabled."), ["te_equals_en"]);
});

test("Telugu copy that matches its English meaning is clean", () => {
  assert.deepEqual(kinds("మీ ప్రొఫైల్ సేవ్ చేయండి", "Save your profile"), []);
});

test("Telugu script in the English slot is reported, the brand name is allowed", () => {
  assert.deepEqual(kinds("ఫోటో జోడించండి", "Add ఫోటో"), ["telugu_in_en"]);
  assert.deepEqual(kinds("మన వివాహ (Mana Vivaha)", "Mana Vivaha (మన వివాహ)"), []);
});

test("everyday English words stay English inside Telugu, jargon sentences are flagged", () => {
  assert.deepEqual(kinds("మీ login account profile OTP badge ను చూడండి", "See your login"), []);
  const found = kinds("మొదటి qualifying consumer plan payment ledger settlement reconciliation అయితే", "x");
  assert.deepEqual(found, ["te_english_ratio"]);
  assert.ok(englishRatio("login account profile").ratio === 0);
});

test("locale codes, slugs, paths and acronyms are not copy", () => {
  for (const v of ["te-IN", "telugu", "/request", "OC", "123", "#top"]) assert.equal(isNonCopy(v), true, v);
  assert.equal(isNonCopy("Search"), false);
  assert.deepEqual(kinds("te-IN", "en-IN"), []);
});

test("all four pair shapes are extracted with the right slot order", () => {
  const src = [
    'const a = t("ఒకటి", "One");',
    'const b = te ? "Two words here" : "Two words here";',
    'const c = lang === "en" ? "Three" : "మూడు";',
    'const d = { en: "Four", te: "Four" };',
  ].join("\n");
  const rows = scanSource(src, "x.tsx", { ratio: 0.6, minWords: 4 });
  const checks = rows.map((r) => `${r.check}@${r.line}`);
  assert.deepEqual(checks, ["te_equals_en@2", "te_equals_en@4"]);
  assert.ok(!rows.some((r) => r.line === 1 || r.line === 3));
});

test("aria-label literals and JSX text are reported, localised ones are not", () => {
  const src = '<input aria-label="Admin key" /><button aria-label={te ? "తొలగించు" : "Remove"} /><p>Load profile details to add its QR code</p>';
  const rows = scanSource(src, "x.tsx", { ratio: 0.6, minWords: 4 });
  assert.deepEqual(rows.map((r) => r.check).sort(), ["aria_literal", "jsx_literal"]);
});

test("csv escaping and summary", () => {
  assert.equal(csvCell('a,"b"'), '"a,""b"""');
  const s = summarize([{ check: "te_no_telugu", severity: "high", file: "a" }, { check: "te_no_telugu", severity: "low", file: "a" }]);
  assert.equal(s.byCheck.te_no_telugu.total, 2);
  assert.deepEqual(s.topFiles, [["a", 2]]);
});
