// The home hero once claimed "10,000+ verified profiles" against a real
// inventory of a few dozen. The honest replacement was written and then never
// wired, so for a while the page simply claimed nothing. This test is the guard
// the original lie needed: no shipped copy may contain a hardcoded population
// number, and the one component allowed to show a count must take it from the
// fetch.
//
// Comments are stripped before the scan, because the history of the lie is
// written down in one and history is not a claim.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const frontend = path.resolve(here, "..");
const src = path.join(frontend, "src");

function walk(dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full, out);
    else if (/\.(tsx?|jsx?|mjs)$/.test(entry.name)) out.push(full);
  }
  return out;
}

const strip = (text) =>
  text
    .replace(/\/\*[\s\S]*?\*\//g, " ")
    .replace(/(^|[^:])\/\/[^\n]*/g, "$1 ");

// Two digits or more, optionally "+", then a population noun. A single digit is
// left alone on purpose: "First 3 interest requests free" and "2 Families talk"
// are a product promise and a step label, not a population claim.
const CLAIM = /\b\d{2,}[\d,]*\s*\+?\s*(?:verified\s+)?(?:profiles?|members?|families|brides?|grooms?)\b/gi;

/* A plan row reads `price: 99, profiles: 4`, which the pattern above would call
   "99 profiles". A property value is code, not copy, so a match whose number is
   the value of a key is skipped. JSX text is never preceded by a colon. */
const isPropertyValue = (text, index) => /[:=]\s*$/.test(text.slice(Math.max(0, index - 12), index));

test("no shipped copy hardcodes a population count", () => {
  const hits = [];
  for (const file of walk(src)) {
    const text = strip(fs.readFileSync(file, "utf8"));
    CLAIM.lastIndex = 0;
    let match;
    while ((match = CLAIM.exec(text))) {
      if (isPropertyValue(text, match.index)) continue;
      hits.push(`${path.relative(frontend, file)}: ${match[0].trim()}`);
    }
  }
  assert.deepEqual(
    hits,
    [],
    `a hardcoded population number is back:\n  ${hits.join("\n  ")}\n` +
      "A count must come from /api/meta/home-stats through src/lib/live-stats.ts.",
  );
});

test("the hero takes its count from the fetch, not from a literal", () => {
  const hero = fs.readFileSync(path.join(src, "components/WeddingPhotoHero.tsx"), "utf8");
  assert.match(hero, /populationLabel\(/, "the hero no longer renders populationLabel()");
  assert.match(hero, /useLiveStats\(\)/, "the hero no longer reads the live stats hook");
  assert.match(
    hero,
    /from "@\/lib\/live-stats"/,
    "the hero's count does not come from src/lib/live-stats.ts",
  );
});

test("the threshold is one constant, and it hides the count below it", () => {
  const lib = fs.readFileSync(path.join(src, "lib/live-stats.ts"), "utf8");
  assert.match(lib, /export const COUNT_VISIBLE_FROM = \d+;/, "COUNT_VISIBLE_FROM is gone");
  assert.match(
    lib,
    /profiles_count < COUNT_VISIBLE_FROM\) return ""/,
    "populationLabel no longer returns nothing below the threshold",
  );
});
