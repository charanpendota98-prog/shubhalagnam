import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

import { baselinePath, findingKey, rejectedFormHits, scanMoneyCopy } from "./i18n-money-copy.mjs";

/**
 * Guard: mixed-language phrases on the money surfaces.
 *
 * scripts/i18n-audit.mjs --fail-on money is the same check with a CLI face;
 * this test is how it runs inside `npm run test:static`, so the rule enforces
 * itself from the day it lands instead of depending on someone remembering to
 * run it. The ratio check in the same audit cannot see this defect: it fires
 * above 60% English and at least four words, so a long Telugu sentence carrying
 * six English words scores about 0.2 and is invisible. A threshold that
 * measures density cannot see a phrase, because the defect is a phrase, not a
 * proportion.
 *
 * A new finding fails. A baselined finding that has been fixed also fails,
 * until its line is deleted from scripts/fixtures/i18n-money-copy-baseline.json,
 * so the list can only shrink. Regenerate deliberately, never casually:
 *   node scripts/i18n-money-copy.test.mjs --update
 */

const file = baselinePath();
const update = process.argv.includes("--update");

function load() {
  return fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, "utf8")) : { findings: [] };
}

test("no new mixed-language phrase on a money surface", () => {
  const findings = scanMoneyCopy();
  if (update) {
    // One entry per key, so the number of lines in this file is exactly the
    // number the guard enforces. A file with one line per occurrence would let
    // the enforced count and the visible count drift apart, which is the sort of
    // discrepancy that makes people stop trusting a baseline.
    const byKey = new Map();
    for (const f of findings) {
      const key = findingKey(f);
      if (!byKey.has(key)) byKey.set(key, { key, file: f.file, phrase: f.phrase, text: f.text });
    }
    const findingsOut = [...byKey.values()].sort((a, b) => a.key.localeCompare(b.key));
    fs.writeFileSync(file, `${JSON.stringify({ findings: findingsOut }, null, 2)}\n`);
    return;
  }
  const known = new Set(load().findings.map((f) => f.key));
  const seen = new Set(findings.map(findingKey));
  const added = findings.filter((f) => !known.has(findingKey(f)));
  const fixed = [...known].filter((k) => !seen.has(k));
  assert.deepEqual(
    added.map((f) => `${f.file}:${f.line} "${f.phrase}"`),
    [],
    "new mixed-language phrase on a money surface: write the phrase in Telugu, or add it to the baseline only if the English is the product (a plan name, a field name, a brand)",
  );
  assert.deepEqual(
    fixed,
    [],
    "baselined finding no longer occurs: delete its line from scripts/fixtures/i18n-money-copy-baseline.json so the list can only shrink",
  );
});

test("no rejected vocabulary form on a money surface", () => {
  const { hits, formCount } = rejectedFormHits();
  assert.deepEqual(
    hits.map((h) => `${h.file}:${h.line} ${h.form} (chosen: ${h.chosen ?? "spec-only"})`),
    [],
    `rejected vocabulary forms on a money surface, checked against ${formCount} forms from docs/telugu-vocabulary.json plus the spec-only list`,
  );
});
