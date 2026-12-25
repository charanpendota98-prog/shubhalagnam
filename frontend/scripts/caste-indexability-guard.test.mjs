/**
 * Indexability of the community pages: one rule, asserted where it can drift.
 *
 * THE RULE, as of 2026-12-25: a community page asks to be indexed only when its count is
 * KNOWN and POSITIVE. Zero has nothing behind it. An unread count is not evidence of
 * anything, so it fails closed. Before this, unknown stayed indexed so that a backend
 * outage could not hide the set, and the measured result was the opposite of the intent:
 * /castes/vysya-bride was the only community page Google could index, it was indexable
 * because its count read UNKNOWN, and the page Google received said "the current count is
 * not available right now".
 *
 * WHY A UNIT GUARD ALONGSIDE THE SERVED ONE. scripts/caste-indexability-served.mjs proves
 * the rule against real responses, but it needs a running build with a stub backend, so it
 * is not in the merge gate and it samples. This file costs milliseconds, covers all 3,800
 * generated pages, and reads the two route files, because that is where the regression
 * would happen: the helper can be right while a route passes it the wrong thing, and a
 * test of the helper alone would stay green. Same lesson as the district-hub wiring guard.
 *
 * EVERY ASSERTION HERE IS PROVED IN THE FAILING DIRECTION before it is handed over: see the
 * red proofs in the commit body.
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

/** src/lib modules import each other without extensions; resolve them the way the build does. */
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
  const indexability = await import(pathToFileURL(path.join(frontendRoot, "src/lib/caste-indexability.ts")).href);
  const meta = await import(pathToFileURL(path.join(frontendRoot, "src/lib/caste-metadata.ts")).href);
  const pages = await import(pathToFileURL(path.join(frontendRoot, "src/lib/seo-pages.ts")).href);
  return { ...indexability, ...meta, ...pages };
}

const modules = await loadModules();
const skip = modules ? false : "node without module.registerHooks cannot load the TypeScript module";

const TE_ROUTE = path.join(frontendRoot, "src/app/(telugu)/castes/[slug]/page.tsx");
const EN_ROUTE = path.join(frontendRoot, "src/app/(english)/en/castes/[slug]/page.tsx");
const SITEMAP = path.join(frontendRoot, "src/app/sitemap.ts");

/** Every community slug the site can generate, hub and district, for both locales. */
function allSlugs() {
  const { CASTES, DISTRICTS, buildSlug } = modules;
  const out = [];
  for (const caste of CASTES) {
    for (const role of ["bride", "groom"]) {
      out.push({ slug: buildSlug(caste.key, role), district: null });
      for (const district of DISTRICTS) {
        out.push({ slug: buildSlug(caste.key, role, district.slug), district: district.slug });
      }
    }
  }
  return out;
}

test("only a known positive count is indexable", { skip }, () => {
  const { casteIndexable } = modules;
  const cases = [
    [1, true, "one listing"],
    [5, true, "several listings"],
    [0, false, "a known zero"],
    [null, false, "an unread count"],
    [undefined, false, "no count at all"],
    [-1, false, "a negative, which is not a count"],
    [Number.NaN, false, "a NaN"],
    ["3", false, "a string, which the loader never returns"],
  ];
  for (const [value, expected, label] of cases) {
    assert.equal(casteIndexable(value), expected, `${label} (${String(value)}) should be indexable=${expected}`);
  }
});

test("every generated community page carries noindex and follow when it is not indexable", { skip }, () => {
  const { buildCasteMetadata, casteIndexable } = modules;
  const slugs = allSlugs();
  assert.equal(slugs.length, 1900, `expected 1,900 slugs per locale (76 hubs + 1,824 district variants), got ${slugs.length}`);
  const districts = slugs.filter((s) => s.district).length;
  assert.equal(districts, 1824, `expected 1,824 district variants, got ${districts}`);

  const wrong = [];
  for (const { slug } of slugs) {
    for (const lang of ["te", "en"]) {
      for (const [total, label] of [[null, "unknown"], [0, "empty"]]) {
        const metadata = buildCasteMetadata(slug, lang, casteIndexable(total));
        const robots = metadata.robots ?? {};
        if (robots.index !== false || robots.follow !== true) {
          wrong.push(`${slug} ${lang} ${label}: robots=${JSON.stringify(metadata.robots)}`);
        }
        const canonical = String(metadata.alternates?.canonical ?? "");
        if (!canonical.endsWith(`/castes/${slug}`)) {
          wrong.push(`${slug} ${lang} ${label}: canonical=${canonical || "(none)"}`);
        }
      }
    }
  }
  assert.deepEqual(wrong.slice(0, 5), [], `${wrong.length} of ${slugs.length * 4} page/locale/state combinations do not ask not to be indexed, or lost their self-canonical`);
});

test("a page with listings is indexable and carries no robots directive at all", { skip }, () => {
  const { buildCasteMetadata, casteIndexable } = modules;
  const slugs = allSlugs();
  const wrong = [];
  for (const { slug } of slugs) {
    for (const lang of ["te", "en"]) {
      const metadata = buildCasteMetadata(slug, lang, casteIndexable(3));
      if (metadata.robots !== undefined) wrong.push(`${slug} ${lang}: robots=${JSON.stringify(metadata.robots)}`);
    }
  }
  assert.deepEqual(wrong.slice(0, 5), [], `${wrong.length} pages with listings still carry a robots directive`);
});

test("the default is noindex, so a caller that forgets fails closed", { skip }, () => {
  const { buildCasteMetadata } = modules;
  const metadata = buildCasteMetadata("reddy-bride", "en");
  assert.equal(metadata.robots?.index, false, "a two-argument call must not ask to be indexed");
  assert.equal(metadata.robots?.follow, true, "a two-argument call must still allow follow");
});

test("both routes take the decision from the count and nothing else", { skip }, () => {
  for (const file of [TE_ROUTE, EN_ROUTE]) {
    const source = fs.readFileSync(file, "utf8");
    const name = path.relative(frontendRoot, file);
    assert.match(
      source,
      /casteIndexable\(\s*await communityListingTotal\(/,
      `${name} must derive indexability from casteIndexable(await communityListingTotal(...))`,
    );
    assert.doesNotMatch(
      source,
      /communityPageIsEmpty/,
      `${name} still uses communityPageIsEmpty, which answers "is it empty" rather than "may it be indexed": an unread count would read as indexable again`,
    );
    assert.doesNotMatch(
      source,
      /buildCasteMetadata\([^)]*\b(true|false)\b/,
      `${name} passes a literal to buildCasteMetadata instead of the count`,
    );
  }
});

test("the sitemap lists a community page on the same predicate the page uses", { skip }, () => {
  const source = fs.readFileSync(SITEMAP, "utf8");
  assert.match(
    source,
    /casteIndexable\(\s*hubTotals\.get\(/,
    "sitemap.ts must decide the hub entries with casteIndexable over the counts it read",
  );
  assert.match(
    source,
    /return casteIndexable\(\s*await communityListingTotal\(/,
    "sitemap.ts must decide the district entries with casteIndexable too",
  );
  /* A sitemap entry whose page answers noindex is the contradiction this change removes, so
     the old `!== 0` comparison - which kept an unknown count listed - must not come back. */
  assert.doesNotMatch(
    source,
    /!==\s*0\b/,
    "sitemap.ts compares a count to 0 again: unknown would be listed while the page serves noindex",
  );
  /* And an outage must not look like a site with no communities. */
  assert.match(
    source,
    /\[sitemap\] caste section short/,
    "sitemap.ts must say so in the log when the caste section comes back short, rather than serving a silently empty section",
  );
});
