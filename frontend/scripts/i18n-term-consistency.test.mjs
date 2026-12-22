import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { checkDeclaredTerms, extractLocalizedStrings } from "./i18n-term-consistency.mjs";

const row = (text, line = 1) => ({ file: "src/test-copy.tsx", line, text });
const term = (overrides = {}) => ({
  term: "login",
  forms: ["లాగిన్", "login"],
  canonical_form: "లాగిన్",
  decision: { decided_by: "Assistant recommendation", decided_at: "2026-12-22", basis: "Test decision." },
  counts_at_snapshot: [{ form: "లాగిన్", count: 3 }, { form: "login", count: 1 }],
  evidence_scopes: [],
  counted_at: "2026-12-22",
  ...overrides,
});

function cliFixture(source) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "term-check-cli-"));
  const sourceDir = path.join(root, "src");
  const sourceFile = path.join(sourceDir, "sample.tsx");
  const tableFile = path.join(root, "terms.json");
  fs.mkdirSync(sourceDir);
  fs.writeFileSync(sourceFile, source);
  fs.writeFileSync(tableFile, JSON.stringify({
    terms: [term({ counts_at_snapshot: [{ form: "లాగిన్", count: 1 }, { form: "login", count: 0 }] })],
  }));
  const script = fileURLToPath(new URL("./i18n-term-consistency.mjs", import.meta.url));
  return { args: [script, "--root", sourceDir, "--table", tableFile] };
}

test("a declared canonical form drives findings while current counts stay evidence", () => {
  const report = checkDeclaredTerms([
    row("మీరు లాగిన్ చేయండి", 4),
    row("మీరు లాగిన్ చేయండి", 8),
    row("మీరు login చేయండి", 12),
    row("మీరు login చేయండి", 16),
    row("మీరు login చేయండి", 20),
  ], { terms: [term()] });
  assert.equal(report.findings.length, 3);
  assert.deepEqual(report.findings.map((f) => [f.line, f.minorityForm, f.minorityCount, f.canonicalForm, f.canonicalCount]), [
    [12, "login", 3, "లాగిన్", 2],
    [16, "login", 3, "లాగిన్", 2],
    [20, "login", 3, "లాగిన్", 2],
  ]);
  assert.equal(report.summaries[0].counts.find((f) => f.form === "login").count, 3);
});

test("an undecided row reports counts but does not invent a canonical form", () => {
  const report = checkDeclaredTerms([
    row("మీరు లాగిన్ చేయండి"),
    row("మీరు login చేయండి"),
  ], { terms: [term({ canonical_form: null, decision: null })] });
  assert.equal(report.findings.length, 0);
  assert.equal(report.summaries[0].canonicalForm, null);
  assert.deepEqual(report.summaries[0].counts, [
    { form: "లాగిన్", count: 1 },
    { form: "login", count: 1 },
  ]);
});

test("only declared forms are checked, and token matching is case-insensitive for Latin", () => {
  const report = checkDeclaredTerms([
    row("LOGIN చేయండి"),
    row("ప్రొఫైల్ సేవ్ చేయండి"),
  ], { terms: [term()] });
  assert.equal(report.findings.length, 1);
  assert.equal(report.findings[0].minorityForm, "login");
  assert.equal(report.findings[0].string, "LOGIN చేయండి");
  assert.deepEqual(report.summaries[0].counts, [
    { form: "లాగిన్", count: 0 },
    { form: "login", count: 1 },
  ]);
});

test("all localized Te slots are extracted, including English-only slots and Telugu metadata", () => {
  const source = [
    'const a = te ? "లాగిన్ చేయండి" : "Sign in";',
    'const b = { en: "Save profile", te: "ప్రొఫైల్ సేవ్ చేయండి" };',
    'const c = te ? "Plain English" : "English";',
    'const d = te ? `Login ${user}` : `Sign in ${user}`;',
    'const ROUTE_COPY = { "/login": { te: { title: "సభ్యుల లాగిన్", description: "ఖాతాలోకి వెళ్ళండి" }, en: { title: "Member Login", description: "Sign in" } } };',
  ].join("\n");
  const rows = extractLocalizedStrings(source, "src/sample.tsx");
  assert.deepEqual(rows.map((r) => [r.line, r.text]), [
    [1, "లాగిన్ చేయండి"],
    [2, "ప్రొఫైల్ సేవ్ చేయండి"],
    [3, "Plain English"],
    [4, "Login"],
    [5, "సభ్యుల లాగిన్"],
    [5, "ఖాతాలోకి వెళ్ళండి"],
  ]);
});

test("scoped count evidence is recomputed for the declared source file", () => {
  const report = checkDeclaredTerms([
    { file: "src/matches.tsx", line: 1, text: "లాగిన్" },
    { file: "src/matches.tsx", line: 2, text: "login" },
    { file: "src/other.tsx", line: 3, text: "login" },
  ], { terms: [term({ evidence_scopes: [{ label: "/matches", file: "src/matches.tsx", counts_at_snapshot: [{ form: "లాగిన్", count: 4 }, { form: "login", count: 4 }] }] })] });
  assert.deepEqual(report.summaries[0].scopedCounts, [{
    label: "/matches",
    file: "src/matches.tsx",
    counts: [{ form: "లాగిన్", count: 1 }, { form: "login", count: 1 }],
    snapshot: [{ form: "లాగిన్", count: 4 }, { form: "login", count: 4 }],
    beforeFix: null,
  }]);
});


test("a declared majority is never re-derived from later corpus counts", () => {
  const report = checkDeclaredTerms([
    row("మీరు లాగిన్ చేయండి"),
    row("మీరు login చేయండి"),
    row("మీరు login చేయండి"),
  ], { terms: [term()] });
  assert.equal(report.summaries[0].counts.find((f) => f.form === "login").count, 2);
  assert.equal(report.summaries[0].counts.find((f) => f.form === "లాగిన్").count, 1);
  assert.equal(report.findings.length, 2);
  assert.ok(report.findings.every((f) => f.canonicalForm === "లాగిన్"));
});

test("the real source tree passes the declared term check after canonicalization", () => {
  const script = fileURLToPath(new URL("./i18n-term-consistency.mjs", import.meta.url));
  const result = spawnSync(process.execPath, [script], { encoding: "utf8" });
  assert.equal(result.status, 0, result.stdout + result.stderr);
  assert.match(result.stdout, /0 strings disagree with declared terms/);
});

test("slash-prefixed route segments such as /login and /control/login are ignored", () => {
  const fixture = cliFixture('<a href="/login">{te ? "Open /control/login" : "Open sign-in"}</a>');
  const result = spawnSync(process.execPath, fixture.args, { encoding: "utf8" });
  assert.equal(result.status, 0, result.stdout + result.stderr);
  assert.match(result.stdout, /current counts లాగిన్=0, login=0/);
});

test("prose login is still a failing alternate form", () => {
  const fixture = cliFixture('const label = te ? "మీరు login చేయండి" : "Please sign in";');
  const result = spawnSync(process.execPath, fixture.args, { encoding: "utf8" });
  assert.equal(result.status, 1, result.stdout + result.stderr);
  assert.match(result.stdout, /TERM login: canonical లాగిన్/);
  assert.match(result.stdout, /uses login; canonical లాగిన్ \(0\), alternate login \(1\)/);
});

test("a clean fixture exits 0 rather than passing through an empty run", () => {
  const fixture = cliFixture('const label = te ? "మీరు లాగిన్ చేయండి" : "Please sign in";');
  const result = spawnSync(process.execPath, fixture.args, { encoding: "utf8" });
  assert.equal(result.status, 0, result.stdout + result.stderr);
  assert.match(result.stdout, /scanned 1 localized Te slots; 0 strings disagree/);
});

test("the table rejects missing evidence dates, unknown canonical forms, and missing decision attribution", () => {
  assert.throws(() => checkDeclaredTerms([], { terms: [term({ counted_at: null })] }), /dated counts/);
  assert.throws(() => checkDeclaredTerms([], { terms: [term({ canonical_form: "signin" })] }), /one of forms/);
  assert.throws(() => checkDeclaredTerms([], { terms: [term({ decision: { decided_at: "2026-12-22" } })] }), /decided_by/);
});
