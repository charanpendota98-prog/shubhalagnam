import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { checkPair, scanSource, englishRatio, extractTeluguSlots, isNonCopy, csvCell, summarize, auditMetadata, runAudit } from "./i18n-audit.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SCRIPT = path.join(HERE, "i18n-audit.mjs");
// The audit script imports ALLOWED_ENGLISH from its own module since the cycle fix,
// so a fixture checkout has to carry both files or the copy cannot resolve its import.
const ALLOWED_MODULE = path.join(HERE, "i18n-allowed-english.mjs");

const kinds = (te, en) => checkPair(te, en).map((f) => f[0]);

test("extractTeluguSlots returns the Telugu literal from each supported pair order", () => {
  const src = [
    'const a = t("తెలుగు", "English");',
    'const b = te ? "మూడోది" : "Third";',
    'const c = lang === "en" ? "Fourth" : "నాల్గవది";',
    'const d = { en: "Fifth", te: "ఐదవది" };',
  ].join("\n");
  const slots = extractTeluguSlots(src);
  assert.deepEqual(slots.map((slot) => slot.text), ["తెలుగు", "మూడోది", "నాల్గవది", "ఐదవది"]);
  assert.deepEqual(slots.map((slot) => slot.index), [src.indexOf('t("'), src.indexOf('te ?'), src.indexOf('lang === "en"'), src.indexOf('en: "Fifth"')]);
});

test("te slot without Telugu is reported, identical slots are te_equals_en", () => {
  assert.deepEqual(kinds("Reconcile your ledger entries", "Reconcile your ledger"), ["te_no_telugu"]);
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
  for (const v of ["te-IN", "te_IN", "/request", "OC", "123", "#top"]) assert.equal(isNonCopy(v), true, v);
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

test("te_equals_en respects the allowed everyday-word list", () => {
  for (const v of ["Profile", "Login now", "Contact QR", "WhatsApp support"]) assert.deepEqual(kinds(v, v), [], v);
  assert.deepEqual(kinds("Private operations", "Private operations"), ["te_equals_en"]);
});

test("locale codes with a hyphen or an underscore are exempt, plain words are not", () => {
  assert.deepEqual(kinds("te_IN", "en_IN"), []);
  assert.deepEqual(kinds("te-IN", "en-IN"), []);
  assert.deepEqual(kinds("reminder", "reminder"), ["te_equals_en"]);
  assert.deepEqual(kinds("telugu", ""), []);
});

test("bare and parenthesised brand name is allowed in the English slot", () => {
  assert.deepEqual(kinds("మన వివాహ లో చేరండి", "Join మన వివాహ"), []);
});

test("{en,te} order is honoured: the English slot is the first value", () => {
  const rows = scanSource('const d = { en: "Add ఫోటో", te: "ఫోటో జోడించండి" };', "x.tsx", { ratio: 0.6, minWords: 4 });
  assert.deepEqual(rows.map((r) => r.check), ["telugu_in_en"]);
  const swapped = scanSource('const d = { en: "Save the file", te: "Save the file" };', "x.tsx", { ratio: 0.6, minWords: 4 });
  assert.equal(swapped[0].en, "Save the file");
  const mixed = scanSource('const d = { en: "Save your profile now", te: "ఇప్పుడు మీ ప్రొఫైల్ సేవ్ చేయండి" };', "x.tsx", { ratio: 0.6, minWords: 4 });
  assert.deepEqual(mixed, []);
});

test("metadata_i18n flags a missing route and a te copy without Telugu", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "i18n-meta-"));
  fs.mkdirSync(path.join(root, "lib"));
  fs.writeFileSync(path.join(root, "lib", "locale-routes.json"), JSON.stringify(["/a", "/b", "/c", "/d/[slug]"]));
  fs.writeFileSync(path.join(root, "lib", "metadata-i18n.ts"), `const ROUTE_COPY = {
  "/a": {
    te: { title: "తెలుగు", description: "వివరణ" },
    en: { title: "Telugu", description: "Description" },
  },
  "/b": {
    te: { title: "English only", description: "వివరణ" },
    en: { title: "English only", description: "Description" },
  },
};
`);
  const rows = auditMetadata(root);
  assert.ok(rows.some((r) => r.en === "/c" && r.detail === "route has no localized metadata entry"));
  assert.ok(rows.some((r) => r.detail === "/b te title has no Telugu" || r.detail === "/b te title equals en"));
  assert.ok(!rows.some((r) => r.en === "/a" || r.detail.startsWith("/a ")));
  assert.ok(!rows.some((r) => r.en === "/d/[slug]"));
});

function tree(dir, acc = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) tree(p, acc);
    else acc.push(p);
  }
  return acc.sort();
}

test("the default run writes only under artifacts and never touches src", () => {
  const src = path.join(HERE, "..", "src");
  const before = tree(src).map((p) => `${p}:${fs.statSync(p).mtimeMs}`);
  const r = spawnSync(process.execPath, [SCRIPT], { encoding: "utf8" });
  assert.equal(r.status, 0, r.stderr);
  assert.ok(fs.existsSync(path.join(HERE, "..", "artifacts", "i18n-audit", "report.csv")));
  assert.deepEqual(tree(src).map((p) => `${p}:${fs.statSync(p).mtimeMs}`), before);
});

test("--out outside artifacts and the temp dir is refused and nothing is written", () => {
  const target = path.join(HERE, "..", "src", "i18n-audit-should-not-exist.csv");
  const r = spawnSync(process.execPath, [SCRIPT, "--out", target], { encoding: "utf8" });
  assert.equal(r.status, 2);
  assert.equal(fs.existsSync(target), false);
});

test("--out inside a checkout that lives under the system temp dir is still refused", () => {
  // Regression: the guard used to allow any target under os.tmpdir(), so a
  // checkout cloned into the temp dir could be written to anywhere, including
  // src/. The target below is inside this checkout AND inside os.tmpdir().
  const frontend = fs.mkdtempSync(path.join(os.tmpdir(), "i18n-checkout-"));
  const scripts = path.join(frontend, "scripts");
  fs.mkdirSync(scripts, { recursive: true });
  fs.copyFileSync(SCRIPT, path.join(scripts, "i18n-audit.mjs"));
  fs.copyFileSync(ALLOWED_MODULE, path.join(scripts, "i18n-allowed-english.mjs"));
  fs.mkdirSync(path.join(frontend, "src"), { recursive: true });
  const target = path.join(frontend, "src", "i18n-audit-should-not-exist.csv");
  assert.ok(target.startsWith(os.tmpdir()), "the fixture must live under the temp dir");
  const r = spawnSync(process.execPath, [path.join(scripts, "i18n-audit.mjs"), "--out", target], { encoding: "utf8" });
  assert.equal(r.status, 2, r.stdout + r.stderr);
  assert.equal(fs.existsSync(target), false);
});

test("runAudit includes the metadata check and the source scan together", () => {
  const frontend = fs.mkdtempSync(path.join(os.tmpdir(), "i18n-run-"));
  const root = path.join(frontend, "src");
  fs.mkdirSync(path.join(root, "lib"), { recursive: true });
  fs.writeFileSync(path.join(root, "lib", "locale-routes.json"), JSON.stringify(["/missing"]));
  fs.writeFileSync(path.join(root, "lib", "metadata-i18n.ts"), "const ROUTE_COPY = {\n};\n");
  fs.writeFileSync(path.join(root, "a.tsx"), 'const x = te ? "Reconcile your ledger entries" : "Reconcile your ledger";\n');
  const { rows, files } = runAudit({ root });
  assert.equal(files, 2);
  assert.deepEqual(rows.map((r) => r.check).sort(), ["metadata_i18n", "te_no_telugu"]);
  assert.equal(rows.find((r) => r.check === "te_no_telugu").file, "src/a.tsx");
});

test("bare te/en locale selectors are exempt, empty slots still catch Telugu in the English slot", () => {
  assert.deepEqual(kinds("te", "en"), []);
  const rows = scanSource('const l = te ? "te" : "en"; const m = lang === "te" ? "te" : "en";', "x.tsx", { ratio: 0.6, minWords: 4 });
  assert.deepEqual(rows, []);
  assert.deepEqual(kinds("", "ఫోటో"), ["telugu_in_en"]);
  assert.deepEqual(kinds("telugu", ""), []);
});

test("short identical slots are medium, long identical slots are high", () => {
  assert.equal(checkPair("Pending", "Pending")[0][1], "medium");
  assert.equal(checkPair("Private operations", "Private operations")[0][1], "medium");
  assert.equal(checkPair("Private operations console", "Private operations console")[0][1], "high");
});

test("plain short lowercase words are still copy; the brand is allowed on the empty-slot path", () => {
  assert.deepEqual(kinds("go", "go"), ["te_equals_en"]);
  assert.deepEqual(kinds("", "మన వివాహ"), []);
  assert.deepEqual(kinds("", "Join మన వివాహ today"), []);
});
