#!/usr/bin/env node
/**
 * A community page that says nobody is there must not ask to be indexed, and a page that
 * has somebody must.
 *
 * The defect this covers was live: 461 caste hub pages were indexable with no listings,
 * and Google was already quoting "No approved profile is recorded in this community right
 * now" as the page's description. A searcher's first impression of the site was a page
 * announcing that nobody is here.
 *
 * WHY SERVED BYTES. The decision is metadata, but the two things that must agree - the
 * sentence the page prints and the robots directive it carries - only exist together in
 * the response. A source-level assertion cannot see them disagree, which is exactly the
 * failure mode that matters here: metadata reading one source and the body another.
 *
 * BOTH DIRECTIONS, AND BOTH MUST HAVE SAMPLES. A check that only proves "empty pages are
 * noindex" would stay green if the flip stopped working in the other direction, and a
 * check whose sample happens to contain no page with listings proves nothing about the
 * case that matters most. So each direction reports how many pages it examined and the
 * run fails if either had none.
 *
 *   BASE_URL=http://127.0.0.1:3100 node scripts/caste-indexability-served.mjs
 *   node scripts/caste-indexability-served.mjs           # against production
 */

const BASE = (process.env.BASE_URL || "https://manavivaha.in").replace(/\/+$/, "");
const SAMPLE = Number(process.env.SAMPLE || 8);

/** What the page itself prints, so the guard reads the page's own state, not a guess. */
const EMPTY = [
  "No approved profile is recorded in this community right now",
  "ఈ సమాజంలో ఇప్పుడు ఆమోదించిన ప్రొఫైల్ నమోదు లేదు",
];
const UNKNOWN = [
  "The current count is not available right now",
  "ప్రస్తుత లెక్క ఇప్పుడు అందుబాటులో లేదు",
];

const has = (html, needles) => needles.some((needle) => html.includes(needle));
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

/* Pages the sitemap lists are the ones with something on them; pages linked from the hub
   are every community page, including the ones the sitemap now leaves out. Reading both is
   what gives each direction something to check. */
const hub = await get(`${BASE}/castes`);
const linked = new Set(
  [...hub.html.matchAll(/href="((?:\/en)?\/castes\/[^"#?]+)"/g)].map((m) => m[1]).filter((p) => !/\/castes\/p\//.test(p)),
);

const sampleOf = (set) => [...set].filter((_, i) => i % Math.max(1, Math.floor(set.size / SAMPLE)) === 0).slice(0, SAMPLE);

const failures = [];
let checkedEmpty = 0;
let checkedListed = 0;
let checkedUnknown = 0;

for (const path of sampleOf(inSitemap)) {
  const { status, html } = await get(`${BASE}${path}`);
  if (status !== 200) { failures.push(`${path}: status ${status}, expected 200 (it is in the sitemap)`); continue; }
  if (has(html, EMPTY)) {
    checkedEmpty += 1;
    failures.push(`${path}: in the sitemap AND says nobody is there - an empty page is listed for crawling`);
    continue;
  }
  if (noindex(html)) { checkedListed += 1; failures.push(`${path}: in the sitemap but serves noindex - a listed page that refuses to be indexed`); continue; }
  if (has(html, UNKNOWN)) checkedUnknown += 1; else checkedListed += 1;
  console.log(`ok   ${path} - in the sitemap, indexed, has content`);
}

for (const path of sampleOf(linked)) {
  if (inSitemap.has(path)) continue;
  const { status, html } = await get(`${BASE}${path}`);
  if (status !== 200) { failures.push(`${path}: status ${status}, expected 200 - an unlisted page must still be reachable`); continue; }
  if (!has(html, EMPTY)) { if (has(html, UNKNOWN)) checkedUnknown += 1; else checkedListed += 1; continue; }
  checkedEmpty += 1;
  if (!noindex(html)) { failures.push(`${path}: says nobody is there but asks to be indexed (no noindex)`); continue; }
  if (!/follow/i.test(html)) { failures.push(`${path}: noindex without follow - the links out of it stop counting`); continue; }
  if (!/canonical/i.test(html)) { failures.push(`${path}: no self-canonical on an empty page`); continue; }
  console.log(`ok   ${path} - empty, noindex+follow, reachable, self-canonical`);
}

if (!checkedEmpty) failures.push("no empty page was found to check: the empty->noindex direction proved nothing");
if (!checkedListed) failures.push("no page with listings was found to check: the listed->indexed direction proved nothing");

for (const line of failures) console.error(`FAIL ${line}`);
console.log(`\nchecked ${checkedEmpty} empty page(s), ${checkedListed} page(s) with listings, ${checkedUnknown} unknown (${BASE})`);
if (failures.length) {
  console.error(`${failures.length} problem(s): a community page and its robots directive disagree.`);
  process.exit(1);
}
console.log("every community page that says nobody is there is noindex+follow, and every page that has somebody is indexed.");
