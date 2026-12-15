import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { ALLOWED_ENGLISH } from "./i18n-audit.mjs";

/**
 * Guard: a test that pins an English word against Telugu copy.
 *
 * The vocabulary sweeps move Telugu copy to settled words, and a spec that
 * asserts the English phrase the copy used to carry fails only at gate time -
 * four times in one night, one gate run each. This scan finds that shape in the
 * suites themselves, so it is caught at review time instead.
 *
 * Two shapes are scanned:
 *   backend  `"<keyword>" in <expr>` on a line that mentions telugu
 *   frontend `toContainText`/`getByRole(...,{name})`/`getByLabel` arguments
 *            that contain Telugu script
 *
 * A Latin word inside such a keyword or argument is a hit unless
 * scripts/i18n-audit.mjs lists it as everyday English. Hits are compared with
 * scripts/fixtures/i18n-assertion-baseline.json: new hits fail, and a baseline
 * entry that has disappeared also fails, so the list can only shrink.
 *
 * Regenerate deliberately with: node scripts/i18n-assertion-guard.test.mjs --update
 */

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const REPO = path.resolve(ROOT, "..");
const BASELINE = path.join(ROOT, "scripts/fixtures/i18n-assertion-baseline.json");

const TELUGU = /[\u0C00-\u0C7F]/;
const LATIN = /[A-Za-z][A-Za-z'-]*/g;

const read = (p) => fs.readFileSync(p, "utf8");

function walk(dir, match) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === "node_modules" || entry.name.startsWith(".")) continue;
      out.push(...walk(full, match));
    } else if (match(entry.name)) {
      out.push(full);
    }
  }
  return out;
}

function outsideAllowList(text) {
  return (text.match(LATIN) || []).filter((w) => !ALLOWED_ENGLISH.has(w.toLowerCase()));
}

/** Backend: `"keyword" in <expr mentioning telugu>` on one line. */
function scanBackend() {
  const hits = [];
  const files = [
    ...walk(path.join(REPO, "backend"), (n) => n.startsWith("test_") && n.endsWith(".py")),
    ...walk(path.join(REPO, "backend", "tests"), (n) => n.endsWith(".py")),
  ];
  for (const file of files) {
    read(file).split("\n").forEach((line, i) => {
      if (!/telugu/i.test(line)) return;
      const re = /"([^"]{2,80})"\s+(?:not\s+)?in\s+/g;
      let m;
      while ((m = re.exec(line))) {
        const keyword = m[1];
        if (TELUGU.test(keyword)) continue; // a Telugu phrase is the sturdy shape
        for (const word of outsideAllowList(keyword)) {
          hits.push({ file: path.relative(REPO, file), line: i + 1, word, keyword });
        }
      }
    });
  }
  return hits;
}

/** Frontend: a Telugu-bearing argument to a copy assertion or a role name. */
function scanFrontend() {
  const hits = [];
  const files = [
    ...walk(path.join(ROOT, "tests"), (n) => n.endsWith(".spec.ts")),
    ...walk(path.join(ROOT, "scripts"), (n) => n.endsWith(".test.mjs")),
  ];
  const call = /\b(?:toContainText|getByLabel|getByRole)\(([\s\S]{0,240}?)\)/g;
  for (const file of files) {
    const source = read(file);
    let m;
    while ((m = call.exec(source))) {
      const args = m[1];
      const literals = args.match(/'[^']*'|"[^"]*"|`[^`]*`/g) || [];
      for (const literal of literals) {
        const text = literal.slice(1, -1);
        if (!TELUGU.test(text)) continue;
        for (const word of outsideAllowList(text)) {
          const line = source.slice(0, m.index).split("\n").length;
          hits.push({ file: path.relative(REPO, file), line, word, keyword: text.slice(0, 80) });
        }
      }
    }
  }
  return hits;
}

const key = (h) => `${h.file}|${h.word}`;

function scan() {
  const all = [...scanBackend(), ...scanFrontend()];
  const seen = new Map();
  for (const hit of all) if (!seen.has(key(hit))) seen.set(key(hit), hit);
  return [...seen.values()].sort((a, b) => key(a).localeCompare(key(b)));
}

if (process.argv.includes("--update")) {
  fs.mkdirSync(path.dirname(BASELINE), { recursive: true });
  fs.writeFileSync(BASELINE, JSON.stringify(scan().map(({ file, word, keyword }) => ({ file, word, keyword })), null, 2) + "\n");
  console.log(`baseline written: ${scan().length} entries -> ${path.relative(ROOT, BASELINE)}`);
  process.exit(0);
}

test("no new test pins an English word against Telugu copy", () => {
  const baseline = new Map(
    JSON.parse(read(BASELINE)).map((entry) => [`${entry.file}|${entry.word}`, entry]),
  );
  const hits = scan();
  const added = hits.filter((h) => !baseline.has(key(h)));
  const fixed = [...baseline.keys()].filter((k) => !hits.some((h) => key(h) === k));

  assert.deepEqual(
    added.map((h) => `${h.file}:${h.line} "${h.word}" in "${h.keyword}"`),
    [],
    "a test asserts English against Telugu copy; assert the settled Telugu word or the meaning instead",
  );
  assert.deepEqual(
    fixed,
    [],
    "these baseline entries no longer reproduce: remove them with --update so the list stays honest",
  );
});
