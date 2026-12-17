/**
 * Every generated caste description, measured rather than sampled.
 *
 * tests/community-landing-copy.spec.ts checks one community in a browser, and
 * backend/test_copy_truth.py pins one phrase in the file. Neither looks at the
 * 3,800 descriptions buildCasteMetadata actually generates across communities,
 * roles, places and locales. On 17 December forty of those were over 160
 * characters, so a search result would have truncated them, and a later rewrite
 * dropped the free-request offer the browser spec asserts. Both were found by
 * hand, after a gate cycle, on a single route.
 *
 * This reads the real module rather than a copy of its template, and runs the
 * same patterns the browser spec asserts over every combination, so a copy
 * change that breaks one of them fails here in about a fifth of a second.
 *
 * The patterns are not duplicated on trust: the last test proves they still
 * appear verbatim in the spec file, so changing one side alone fails loudly
 * instead of letting the two drift apart.
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { existsSync } from "node:fs";
import { pathToFileURL, fileURLToPath } from "node:url";
import * as nodeModule from "node:module";

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(scriptDir, "..");
const repoRoot = path.resolve(frontendRoot, "..");

const SPEC = path.join(frontendRoot, "tests", "community-landing-copy.spec.ts");
const PINS = path.join(repoRoot, "backend", "test_copy_truth.py");
const PINNED_FILE = "frontend/src/lib/caste-metadata.ts";

// The three claims the browser spec makes about the description meta.
const OFFER = /(first\s+(3|three)|\b3\b|\bthree\b|మొదటి\s*3)[^.;]*?(interest\s+requests?|ఆసక్తి\s*రిక్వెస్ట్)/i;
const PRICING = /pricing\s+page|\/pricing/i;
const PRICE_FIGURE = /₹\s?\d|\bRs\.?\s?\d/i;
const LIMIT = 160;

/**
 * src/lib modules import each other without file extensions, which node's ESM
 * resolver does not guess. Resolve them to the .ts file the build would use.
 * registerHooks exists from node 22.15; older runtimes skip rather than fail.
 */
async function loadModules() {
  if (typeof nodeModule.registerHooks !== "function") return null;
  nodeModule.registerHooks({
    resolve(specifier, context, nextResolve) {
      if ((specifier.startsWith("./") || specifier.startsWith("../")) && !path.extname(specifier)) {
        const base = fileURLToPath(new URL(specifier, context.parentURL));
        for (const ext of [".ts", ".tsx", ".mjs", ".js", ".json"]) {
          if (existsSync(base + ext)) return nextResolve(pathToFileURL(base + ext).href, context);
        }
      }
      return nextResolve(specifier, context);
    },
  });
  const meta = await import(pathToFileURL(path.join(frontendRoot, "src/lib/caste-metadata.ts")).href);
  const pages = await import(pathToFileURL(path.join(frontendRoot, "src/lib/seo-pages.ts")).href);
  return { buildCasteMetadata: meta.buildCasteMetadata, ...pages };
}

const modules = await loadModules();

/** Every description the site can generate, one entry per locale. */
function allDescriptions() {
  const { buildCasteMetadata, CASTES, DISTRICTS, buildSlug } = modules;
  const out = [];
  for (const caste of CASTES) {
    for (const role of ["bride", "groom"]) {
      for (const district of [null, ...DISTRICTS]) {
        const slug = buildSlug(caste.key, role, district ? district.slug : undefined);
        for (const lang of ["en", "te"]) {
          const metadata = buildCasteMetadata(slug, lang);
          out.push({ slug, lang, description: metadata.description ?? "" });
        }
      }
    }
  }
  return out;
}

const skip = modules ? false : "node without module.registerHooks cannot load the TypeScript module";

test("every generated caste description fits in a search result", { skip }, () => {
  const descriptions = allDescriptions();
  assert.ok(descriptions.length > 1000, `expected thousands of descriptions, generated ${descriptions.length}`);
  const over = descriptions.filter((d) => d.description.length > LIMIT);
  const longest = descriptions.reduce((a, b) => (b.description.length > a.description.length ? b : a));
  assert.deepEqual(
    over.slice(0, 5).map((d) => `${d.slug} ${d.lang} ${d.description.length}`),
    [],
    `${over.length} of ${descriptions.length} descriptions exceed ${LIMIT} characters; longest is ${longest.slug} ${longest.lang} at ${longest.description.length}`,
  );
});

test("every generated caste description states the offer and the pricing pointer", { skip }, () => {
  const descriptions = allDescriptions();
  const noOffer = descriptions.filter((d) => !OFFER.test(d.description));
  const noPointer = descriptions.filter((d) => !PRICING.test(d.description));
  const priceFigure = descriptions.filter((d) => PRICE_FIGURE.test(d.description));
  assert.deepEqual(noOffer.slice(0, 5).map((d) => `${d.slug} ${d.lang}`), [],
    `${noOffer.length} descriptions do not state the free-request offer`);
  assert.deepEqual(noPointer.slice(0, 5).map((d) => `${d.slug} ${d.lang}`), [],
    `${noPointer.length} descriptions do not point at the pricing page`);
  assert.deepEqual(priceFigure.slice(0, 5).map((d) => `${d.slug} ${d.lang}`), [],
    `${priceFigure.length} descriptions print a price figure; the price lives on the pricing page`);
});

test("the English description keeps every phrase test_copy_truth pins in it", { skip }, () => {
  const source = fs.readFileSync(PINS, "utf8");
  // The file appears in more than one list, and the offer scan lists it with an
  // empty tuple. Take every block for it and keep the phrases that are in any.
  const blocks = [...source.matchAll(new RegExp(`"${PINNED_FILE.replace(/[/.]/g, "\\$&")}":\\s*\\(([\\s\\S]*?)\\)`, "g"))];
  assert.ok(blocks.length > 0, `${PINNED_FILE} is not in backend/test_copy_truth.py; if the pin moved, move this check with it`);
  const pinned = blocks.flatMap((b) => [...b[1].matchAll(/"([^"]+)"/g)].map((m) => m[1]));
  assert.ok(pinned.length > 0, `${PINNED_FILE} has no pinned phrase left in backend/test_copy_truth.py`);
  const english = allDescriptions().filter((d) => d.lang === "en");
  for (const phrase of pinned) {
    const missing = english.filter((d) => !d.description.includes(phrase));
    assert.deepEqual(missing.slice(0, 5).map((d) => d.slug), [],
      `${missing.length} English descriptions dropped the pinned phrase ${JSON.stringify(phrase)}`);
  }
});

test("these patterns are still the ones the browser spec asserts", { skip }, () => {
  const spec = fs.readFileSync(SPEC, "utf8");
  for (const [name, pattern] of [["offer", OFFER], ["pricing", PRICING], ["price figure", PRICE_FIGURE]]) {
    assert.ok(spec.includes(pattern.source),
      `the ${name} pattern here is no longer the one in tests/community-landing-copy.spec.ts; update both together`);
  }
});
