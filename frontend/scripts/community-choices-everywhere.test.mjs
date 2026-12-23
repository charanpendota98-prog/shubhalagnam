/**
 * No frontend list that offers a community may read the Hindu detailed catalogue.
 *
 * The Hindu catalogue (CASTES_DETAILED via CASTES in telugu-data) holds 61 names.
 * Registration offers 88 across Hindu, Muslim and Christian. Five choice sites read
 * the Hindu list: the matches checklist, the profile picker and own-community select,
 * the second-marriage page, the home page search, and the control panel's filter.
 *
 * This is the class guard: it fails on any file that imports CASTES from telugu-data
 * at all, so a sixth site cannot appear quietly, and it names the communities a wrong
 * list hides.
 */
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join, relative } from "node:path";
import { CASTES, REGISTRATION_COMMUNITIES } from "../src/lib/telugu-data.ts";
import { casteChoices } from "../src/lib/match-caste-choices.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const src = join(here, "..", "src");

const files = [];
(function walk(dir) {
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) walk(full);
    else if (/\.(ts|tsx)$/.test(entry)) files.push(full);
  }
})(src);

const lost = [...new Set(REGISTRATION_COMMUNITIES.map((c) => c.en).filter((name) => !CASTES.includes(name)))];
const where = lost.length ? ` (a Hindu-catalogue list hides: ${lost.join(", ")})` : "";

test("no frontend file imports the Hindu catalogue as a community list", () => {
  const offenders = files.filter((file) => {
    const text = readFileSync(file, "utf8");
    // Only the import statement that names telugu-data as its source counts: seo-pages
    // exports its own CASTES (the 88 hub keys) and that one is not a community list.
    for (const match of text.matchAll(/import\s+([^;]*?)\s+from\s+"([^"]+)";/g)) {
      if (match[2] !== "@/lib/telugu-data") continue;
      if (/(^|[\s,{])CASTES\s*(,|})/.test(match[1])) return true;
    }
    return false;
  }).map((file) => relative(src, file));
  assert.deepEqual(offenders, [], `these files offer the 61-name Hindu catalogue instead of the 88-name registration catalogue${where}: ${offenders.join(", ")}`);
});

test("every community a member can register as is offered by the shared helper", () => {
  const offered = casteChoices(REGISTRATION_COMMUNITIES, "");
  const missing = REGISTRATION_COMMUNITIES.map((c) => c.en).filter((name) => !offered.includes(name));
  assert.deepEqual(missing, [], `cannot be selected anywhere: ${missing.join(", ")}`);
});

test("the three fixed sites compute from the registration catalogue", () => {
  for (const file of [
    "app/(telugu)/second-marriage/page-client.tsx",
    "components/HomeMatchSearch.tsx",
    "components/control/Dashboard.tsx",
  ]) {
    const text = readFileSync(join(src, file), "utf8");
    assert.ok(text.includes("casteChoices(REGISTRATION_COMMUNITIES"), `${file} no longer reads REGISTRATION_COMMUNITIES${where}`);
  }
});
