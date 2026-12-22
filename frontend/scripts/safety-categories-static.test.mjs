import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { SAFETY_REPORT_CATEGORIES, reportCategoriesOrFallback } from "../src/lib/safety-categories.mjs";

const read = (p) => readFileSync(new URL(p, import.meta.url), "utf8");

test("the frontend list has exactly the backend's keys, so a report cannot be rejected for a category we offered", () => {
  const backend = read("../../backend/safety.py");
  const block = backend.match(/REPORT_CATEGORIES = \{([\s\S]*?)\n\}/);
  assert.ok(block, "backend/safety.py must still define REPORT_CATEGORIES");
  const backendKeys = [...block[1].matchAll(/^\s{4}"([a-z_]+)":/gm)].map((m) => m[1]);
  assert.ok(backendKeys.length >= 5, `parsed ${backendKeys.length} backend categories`);
  assert.deepEqual(SAFETY_REPORT_CATEGORIES.map((c) => c.key), backendKeys);
});

test("every category carries both languages and a description", () => {
  for (const c of SAFETY_REPORT_CATEGORIES) {
    assert.ok(c.key && c.en && c.te && c.desc, `incomplete category ${c.key}`);
  }
});

test("a failed or empty read still renders the full chooser", () => {
  assert.equal(reportCategoriesOrFallback([]).length, SAFETY_REPORT_CATEGORIES.length);
  assert.equal(reportCategoriesOrFallback(undefined).length, SAFETY_REPORT_CATEGORIES.length);
  assert.equal(reportCategoriesOrFallback(null).length, SAFETY_REPORT_CATEGORIES.length);
  assert.equal(reportCategoriesOrFallback([{ nope: true }]).length, SAFETY_REPORT_CATEGORIES.length);
});

test("a read that does carry categories wins, so a backend addition needs no frontend deploy", () => {
  const fromApi = [{ key: "new_one", en: "New", te: "కొత్తది", severity: "low", desc: "x" }];
  assert.deepEqual(reportCategoriesOrFallback(fromApi), fromApi);
});

test("both safety pages fall back to the fixed list on every failure path", () => {
  for (const p of ["../src/app/(telugu)/safety/page.tsx", "../src/app/(english)/en/safety/page.tsx"]) {
    const src = read(p);
    assert.match(src, /categories: SAFETY_REPORT_CATEGORIES/, `${p} must fall back when the read fails`);
    assert.match(src, /categories: reportCategoriesOrFallback\(payload\?\.report_categories\)/, `${p} must prefer the payload`);
  }
});

test("the client never replaces a rendered chooser with an empty list", () => {
  const client = read("../src/app/(telugu)/safety/page-client.tsx");
  assert.match(client, /if \(Array\.isArray\(s\.report_categories\) && s\.report_categories\.length\) setCats\(s\.report_categories\)/);
  assert.doesNotMatch(client, /setCats\(s\.report_categories \|\| \[\]\)/);
});
