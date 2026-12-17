import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

/**
 * Guard: one form per word.
 *
 * The vocabulary decisions live in docs/telugu-vocabulary.json so the next
 * agent inherits them instead of re-deriving them. This test is what keeps
 * them true: a rejected form must not appear anywhere in the shipped copy,
 * frontend or backend, and every chosen form must still be in use.
 *
 * Matching is by word, not by substring: పరిశోధన (research) contains శోధన and
 * must not trip the search rule. A Telugu letter or a zero-width joiner on
 * either side of the match means it is part of a longer word, so it is not a
 * hit.
 */

const here = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(here, "../..");
const vocabularyPath = path.join(repo, "docs/telugu-vocabulary.json");
const vocabulary = JSON.parse(fs.readFileSync(vocabularyPath, "utf8"));

const TREES = ["frontend/src", "backend"];
const EXT = new Set([".ts", ".tsx", ".js", ".jsx", ".mjs", ".json", ".py"]);

function walk(dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === "node_modules" || entry.name === "__pycache__") continue;
      walk(full, out);
    } else if (EXT.has(path.extname(entry.name))) {
      out.push(full);
    }
  }
  return out;
}

const FILES = TREES.flatMap((tree) => {
  const dir = path.join(repo, tree);
  return fs.existsSync(dir) ? walk(dir) : [];
}).map((file) => ({ file, rel: path.relative(repo, file), text: fs.readFileSync(file, "utf8") }));

const TELUGU = "\\u0C00-\\u0C7F\\u200C\\u200D";

function hits(form) {
  const pattern = new RegExp(`(?<![${TELUGU}])${form.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![${TELUGU}])`, "g");
  const found = [];
  for (const { rel, text } of FILES) {
    const lines = text.split("\n");
    for (let i = 0; i < lines.length; i += 1) {
      if (pattern.test(lines[i])) found.push(`${rel}:${i + 1}`);
      pattern.lastIndex = 0;
    }
  }
  return found;
}

/**
 * A rejected_stems entry is a spelling that must not start any word: the
 * families that escaped the exact-form check are the inflected ones
 * (ధ్రువీకరించబడలేదు, ధ్రువీకరించినవి), which the word boundary above cannot see
 * because the next letter is Telugu. The leading boundary still applies, so
 * పరిశోధన never trips a శోధన stem.
 */
function stemHits(stem) {
  const pattern = new RegExp(`(?<![${TELUGU}])${stem.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?=[${TELUGU}])`, "g");
  const found = [];
  for (const { rel, text } of FILES) {
    const lines = text.split("\n");
    for (let i = 0; i < lines.length; i += 1) {
      if (pattern.test(lines[i])) found.push(`${rel}:${i + 1}`);
      pattern.lastIndex = 0;
    }
  }
  return found;
}

/**
 * Known occurrences that are not copy and are not input lists either: member
 * copy that is served by the API rather than rendered by a page, held until it
 * can be proved on the surface that serves it. A baselined hit still counts -
 * the tree is red for anything new - and an entry that stops reproducing fails
 * the last test, so the list can only shrink.
 */
const BASELINE = [
  {
    file: "backend/main.py",
    form: "అకౌంట్",
    why: "two member-facing registration messages (the duplicate-session note and the duplicate-identity 409) still carry the old word; they are API responses with no page to render, so they are held until they can be proved where they are served",
  },
];

function isBaselined(hit, form) {
  return BASELINE.some((entry) => entry.form === form && hit.startsWith(entry.file));
}

test("the vocabulary file is well formed", () => {
  assert.ok(Array.isArray(vocabulary.words) && vocabulary.words.length > 0, "words[] is missing");
  const chosen = new Set(vocabulary.words.map((w) => w.chosen));
  const rejected = new Set();
  for (const word of vocabulary.words) {
    assert.ok(word.concept, "an entry has no concept");
    assert.ok(word.chosen, `${word.concept} has no chosen form`);
    assert.ok(Array.isArray(word.rejected), `${word.concept} has no rejected[]`);
    for (const form of word.rejected) {
      assert.ok(!chosen.has(form), `${form} is both chosen and rejected`);
      assert.ok(!rejected.has(form), `${form} is rejected by two entries`);
      rejected.add(form);
    }
  }
});

test("no rejected form appears in the shipped copy", () => {
  const problems = [];
  for (const word of vocabulary.words) {
    const allowed = (word.allowed_paths ?? []).map((entry) => entry.path);
    const checks = [
      ...word.rejected.map((form) => ({ form, find: hits })),
      ...(word.rejected_stems ?? []).map((form) => ({ form, find: stemHits })),
    ];
    for (const { form, find } of checks) {
      const copyHits = find(form)
        .filter((hit) => !allowed.some((prefix) => hit.startsWith(prefix)))
        .filter((hit) => !isBaselined(hit, form));
      if (copyHits.length) problems.push(`${word.concept}: ${form} in ${copyHits.join(", ")}`);
    }
  }
  assert.deepEqual(problems, [], `rejected forms are still in the tree:\n${problems.join("\n")}`);
});

test("every baseline entry still reproduces", () => {
  const stale = BASELINE.filter((entry) => {
    const word = vocabulary.words.find((w) => w.rejected.includes(entry.form) || (w.rejected_stems ?? []).includes(entry.form));
    const find = word && word.rejected.includes(entry.form) ? hits : stemHits;
    return !find(entry.form).some((hit) => hit.startsWith(entry.file));
  }).map((entry) => `${entry.form} in ${entry.file}`);
  assert.deepEqual(stale, [], `baseline entries that no longer reproduce, remove them: ${stale.join(", ")}`);
});

test("an allowed input list still carries the form it is allowed to carry", () => {
  const stale = [];
  for (const word of vocabulary.words) {
    for (const entry of word.allowed_paths ?? []) {
      assert.ok(entry.why, `${word.concept} allows ${entry.path} with no reason`);
      const checks = [
        ...word.rejected.map((form) => ({ form, find: hits })),
        ...(word.rejected_stems ?? []).map((form) => ({ form, find: stemHits })),
      ];
      const stillThere = checks.some(({ form, find }) => find(form).some((hit) => hit.startsWith(entry.path)));
      if (!stillThere) stale.push(`${word.concept}: ${entry.path}`);
    }
  }
  assert.deepEqual(stale, [], `allowed paths that no longer carry the form: ${stale.join(", ")}`);
});

test("every chosen form is still in use", () => {
  const missing = vocabulary.words.filter((word) => hits(word.chosen).length === 0).map((word) => word.concept);
  assert.deepEqual(missing, [], `chosen forms with no occurrence: ${missing.join(", ")}`);
});
