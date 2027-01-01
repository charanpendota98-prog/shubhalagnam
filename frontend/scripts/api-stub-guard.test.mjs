/**
 * Every browser spec runs on the guarded `test`, and the specs that cannot are named.
 *
 * WHY THIS EXISTS
 * tests/fixtures/api-stub-guard.ts fails a spec when an API call it claimed to stub
 * reaches the proxy instead. It only works in a spec that imports it, and nothing
 * about a new spec file makes that happen: `import { test } from "@playwright/test"`
 * is the default every author copies. This check makes the guarded import the only
 * form the suite accepts, so a new spec inherits the guard without anyone remembering
 * to add it.
 *
 * THE SECOND RULE, AND WHAT IT CANNOT SEE
 * The guard is silent in a spec that stubs nothing, which is right for the geometry
 * and copy specs but leaves a population the guard does not cover: specs that load a
 * page the server renders from the API. Those are listed in EXEMPTIONS with the reason
 * each one does not need browser-side stubs. The list is checked for staleness (an
 * entry whose file is gone, or which has since grown a catch-all, fails), but the
 * detector behind it reads path literals, so a route built at runtime is not seen by
 * it. That limit is stated here rather than hidden: the list is a record of a reviewed
 * population, not a proof that no other spec loads a data page.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const testsDir = path.join(root, "tests");

const GUARD = "./fixtures/api-stub-guard";
const CATCH_ALL = /route\(\s*['"`]\*\*\/api\/\*\*['"`]/;
/** A route the server renders from the API, written as a literal in the spec. */
const SERVER_RENDERED = /['"`]\/(?:en\/)?(?:castes|p|org|search|vendors|pricing)(?:[/'"`?$]|$)/;

/**
 * Specs that load a server-rendered data page and do not claim full API isolation.
 * Each reason says why the guard is not the instrument for that spec. They stay on
 * the guarded `test` (rule 1 applies to them too); they simply never arm it.
 */
const EXEMPTIONS = {
  "a11y.spec.ts":
    "measures: axe violations and focus rings, including /pricing, whose plan cards come from the loopback verifier; no assertion reads API content.",
  "caste-hub-chip-claims.spec.ts":
    "measures: that a Telugu chip and its English twin make the same claim on a caste hub; the copy is template-level and the hub's snapshot is not asserted.",
  "caste-hub-copy-language.spec.ts":
    "measures: template copy in the served HTML of every caste hub; the hub's snapshot is a server-side read the browser cannot stub and no assertion reads it.",
  "caste-hub-heading-language.spec.ts":
    "measures: that every hub heading on /castes is in Telugu script; the directory is static and no API content is asserted.",
  "castes-hub-card-reflow.spec.ts":
    "measures: the hub card's layout at 200% text on /castes; the directory is static and no API content is asserted.",
  "entity-404.spec.ts":
    "needs: the verifier's PRESENT/MISSING/BOOM/HANG/REFUSE entity probes, which are server-side; the spec asserts the status the app answers, not browser-side data.",
  "metadata-head-placement.spec.ts":
    "measures: where the vendor description lands in the document; the vendor read is a server-side one, and the assertion is about placement rather than content.",
  "motion.spec.ts":
    "measures: transition and reduced-motion behaviour on /pricing and /vendors; no API content is asserted.",
  "profile-not-found-status.spec.ts":
    "needs: the verifier's /api/search/MISSING-* probe; the 404 status is decided server-side before the page renders.",
  "profile-read-count.spec.ts":
    "needs: its own stub backend and app instance (tests/probe-endpoints.mjs); it counts backend reads, so stubbing them in the browser would defeat the measurement.",
  "request-credit-policy.spec.ts":
    "measures: the credit-policy copy on /pricing; the plan cards come from the loopback verifier.",
  "robots-single-directive.spec.ts":
    "needs: served 404 responses from the app; it asserts the robots directive in the bytes, which no browser stub can change.",
  "vendor-cta-price.spec.ts":
    "needs: a fixture for the three vendor endpoints it prices; it stubs those paths individually and asserts nothing about the calls it leaves alone.",
  "visual.spec.ts":
    "measures: overflow and screenshots across viewports, including /pricing; no API content is asserted.",
};

const specFiles = fs
  .readdirSync(testsDir)
  .filter((name) => name.endsWith(".spec.ts"))
  .sort();

test("every browser spec imports the guarded test", () => {
  const offenders = [];
  for (const name of specFiles) {
    const source = fs.readFileSync(path.join(testsDir, name), "utf8");
    // A type-only inline import (import("@playwright/test").Page) is fine: it imports
    // a type, not the test object, and it cannot start a test.
    if (/from\s*['"]@playwright\/test['"]/.test(source)) offenders.push(name);
    else if (!source.includes(`from "${GUARD}"`) && !source.includes(`from '${GUARD}'`))
      offenders.push(`${name} (does not import ${GUARD})`);
  }
  assert.deepEqual(
    offenders,
    [],
    `these specs do not run on the guarded test, so an API call they do not stub reaches the proxy unseen: ${offenders.join(", ")}`
  );
});

test("every exemption names a spec that exists, states why, and still has no catch-all", () => {
  const problems = [];
  for (const [name, reason] of Object.entries(EXEMPTIONS)) {
    const file = path.join(testsDir, name);
    if (!fs.existsSync(file)) {
      problems.push(`${name}: exempted, but no such spec exists`);
      continue;
    }
    if (!/^(measures|needs): /.test(reason)) problems.push(`${name}: reason must start with "measures: " or "needs: "`);
    if (reason.length < 40) problems.push(`${name}: reason is too short to say anything`);
    const source = fs.readFileSync(file, "utf8");
    if (CATCH_ALL.test(source))
      problems.push(`${name}: has a catch-all stub now, so it no longer needs an exemption`);
  }
  assert.deepEqual(problems, [], problems.join("; "));
});

test("every spec that loads a server-rendered data page is exempted or stubs the API", () => {
  const unlisted = [];
  for (const name of specFiles) {
    const source = fs.readFileSync(path.join(testsDir, name), "utf8");
    if (CATCH_ALL.test(source)) continue;
    if (!SERVER_RENDERED.test(source)) continue;
    if (name in EXEMPTIONS) continue;
    unlisted.push(name);
  }
  assert.deepEqual(
    unlisted,
    [],
    `these specs load a page the server renders from the API and claim no isolation: ${unlisted.join(", ")}. ` +
      "Stub the API in the spec, or add it to EXEMPTIONS with the reason the data is not what it asserts."
  );
});
