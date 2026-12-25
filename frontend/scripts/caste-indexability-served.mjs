#!/usr/bin/env node
/**
 * A community page with nobody in it must not ask to be indexed, and a page with somebody
 * in it must. A page whose backend could not answer must not ask to be indexed either: an
 * unread count is not evidence of a listing (reversed 2026-12-25, see the fixture).
 *
 * The defect this covers was live: 461 caste hub pages were indexable with no listings, so
 * a searcher's first impression of the site was a page announcing that nobody is here.
 *
 * WHY SERVED BYTES. The decision is metadata, but the two things that must agree - the
 * state the page is in and the robots directive it carries - only exist together in the
 * response. A source-level assertion cannot see them disagree.
 *
 * WHY IT DOES NOT READ THE PAGE'S PROSE ANY MORE. It used to: it matched the sentence the
 * empty page printed. When that sentence was rewritten with a call to action, no page
 * matched, the empty sample silently fell to zero, and this check failed - correctly, since
 * it had lost its control case, but for a reason that had nothing to do with robots
 * directives. A guard coupled to copy it does not own breaks every time someone improves
 * the copy. The expected state now comes from the fixture that produces the data
 * (scripts/fixtures/caste-indexability-fixture.mjs), so the empty and listed directions
 * always have a sample and prose can change freely.
 *
 * BOTH DIRECTIONS, AND ALL THREE STATES, MUST HAVE SAMPLES. A check that only proves
 * "empty pages are noindex" would stay green if the flip stopped working the other way, and
 * a check whose sample happens to contain no page with listings proves nothing about the
 * case that matters most. Each state reports how many pages it examined and the run fails
 * if any had none.
 *
 *   BASE_URL=http://127.0.0.1:3101 node scripts/caste-indexability-served.mjs
 *   node scripts/caste-indexability-served.mjs           # against production
 */

import { expectedForSlug, decide, LISTED_PATH, UNKNOWN_PATH } from "./fixtures/caste-indexability-fixture.mjs";

const BASE = (process.env.BASE_URL || "https://manavivaha.in").replace(/\/+$/, "");
const SAMPLE = Number(process.env.SAMPLE || 8);

const noindex = (html) => /<meta[^>]+name="robots"[^>]*content="[^"]*noindex/i.test(html);

async function get(url) {
  const response = await fetch(url, { redirect: "manual" });
  return { status: response.status, html: await response.text() };
}

const sitemap = await get(`${BASE}/sitemap.xml`);
const inSitemap = new Set(
  [...sitemap.html.matchAll(/<loc>([^<]+)<\/loc>/g)]
    .map((m) => m[1].replace(/^https?:\/\/[^/]+/, ""))
    .filter((path) => /^\/(en\/)?castes\/[^/]+$/.test(path)),
);

/* The sitemap lists the pages that have something on them; the hub links every community
   page, including the ones the sitemap leaves out. Reading both is what gives each state
   something to check, and the fixture says which state each path is meant to be in. */
const hub = await get(`${BASE}/castes`);
const linked = new Set(
  [...hub.html.matchAll(/href="((?:\/en)?\/castes\/[^"#?]+)"/g)].map((m) => m[1]).filter((p) => !/\/castes\/p\//.test(p)),
);

/* The control cases are probed whether or not discovery finds them: a page that the hub
   stops linking, or that the sitemap drops, must not take the listed or unknown direction
   with it. */
const candidates = [...new Set([...inSitemap, ...linked, LISTED_PATH, UNKNOWN_PATH])];
const byState = { listed: [], empty: [], unknown: [] };
for (const path of candidates) byState[expectedForSlug(path)].push(path);

/* The listed page must be in the sitemap by definition, so it is probed even when the
   sitemap has not caught up. Every other state is sampled from the pages we found. */
const toCheck = [];
for (const [state, paths] of Object.entries(byState)) {
  const wanted = state === "listed" ? Math.max(1, SAMPLE) : SAMPLE;
  for (const path of paths.slice(0, wanted)) toCheck.push({ state, path });
}

const failures = [];
const checked = { empty: 0, listed: 0, unknown: 0 };

for (const { state, path } of toCheck) {
  const { status, html } = await get(`${BASE}${path}`);
  const facts = {
    status,
    noindex: noindex(html),
    follow: /content="[^"]*follow/i.test(html),
    canonical: /rel="canonical"/i.test(html),
    inSitemap: inSitemap.has(path),
  };
  const verdict = decide(state, facts);
  if (!verdict.ok) {
    failures.push(`${path} (expected ${state}): ${verdict.failure}`);
    continue;
  }
  checked[state] += 1;
  console.log(`ok   ${path} - ${state}, robots directive agrees`);
}

if (!checked.empty) failures.push("no empty community page was found to check: the empty->noindex direction proved nothing");
if (!checked.listed) failures.push("no community page with listings was found to check: the listed->indexed direction proved nothing");
if (!checked.unknown) failures.push("no community page with an unavailable count was found to check: the unknown->noindex direction proved nothing");

for (const line of failures) console.error(`FAIL ${line}`);
console.log(`\nchecked ${checked.empty} empty, ${checked.listed} with listings, ${checked.unknown} unknown page(s) (${BASE})`);
if (failures.length) {
  console.error(`${failures.length} problem(s): a community page and its robots directive disagree.`);
  process.exit(1);
}
console.log("every community page carries the robots directive its own state calls for.");
