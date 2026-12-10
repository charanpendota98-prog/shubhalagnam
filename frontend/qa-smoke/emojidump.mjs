// Emoji text-node dump for the live site. One line per hit, so a run can be diffed.
//
// WHAT COUNTS AS AN EMOJI HERE (this is the rule the inventory quotes; do not
// widen it without saying so):
//   emoji = U+1F000-U+1FAFF (the Emoji_Presentation blocks: faces, hands,
//           objects, food, travel, flags, symbols that render as colour glyphs)
//           plus U+FE0F (variation selector-16, which forces emoji presentation
//           on an otherwise text-default codepoint).
//   excluded on purpose: U+2726 (the brand spark on span.brand-spark, present on
//           every page, part of the logo not the copy).
//   NOT counted as emoji, because they are typographic symbols rather than
//   pictographs: arrows and bullets (U+2190-U+21FF), geometric shapes and
//   dingbats that do not carry Emoji_Presentation (U+25A0-U+27BF), check marks
//   (U+2713, U+2714), and U+2315. Counting those is how an earlier pass of mine
//   over-reported by a wide margin.
//
// RUN:  node frontend/qa-smoke/emojidump.mjs [routesFile]
//   Needs only a normal checkout with dev dependencies installed (playwright).
//   No local state, no fixtures, no login: signed out, 390 wide, sequential,
//   one page at a time. With no argument it walks the 82 routes the inventory
//   covers (41 Telugu + 41 English, home included, plus the MVSMK00001 fixture
//   route at both languages); pass a file with one route per line to walk a
//   different set.
//   Env: QA_BASE (default https://manavivaha.in).
// EXIT: 0 when the run found no emoji, 1 when it found any, 2 when a route
//   failed to load (a failed route is not a pass).
import { chromium } from '@playwright/test';
import fs from 'node:fs';

const TE = [
  '/', '/biodata', '/blog', '/bureau', '/castes', '/channels', '/compare',
  '/contact/resolve', '/districts', '/events', '/growth', '/lagna-patrika',
  '/login', '/matches', '/me', '/muhurtham', '/offline', '/pelli-choopulu',
  '/porutham', '/pricing', '/privacy', '/referral', '/referral/register',
  '/refund', '/register', '/requests', '/safety', '/saved-searches', '/search',
  '/second-marriage', '/shortlist', '/spotlight', '/status', '/stories',
  '/terms', '/vendors', '/vendors/campaign', '/vendors/kit',
  '/vendors/register', '/verify',
  // The fixture profile id the defect pass used. It 404s, but the 404 page still
  // renders site chrome and carries one emoji, so the inventory counted it and
  // this list keeps the totals comparable.
  '/search/MVSMK00001',
];
const DEFAULT_ROUTES = [...TE, ...TE.map(r => (r === '/' ? '/en' : '/en' + r))];

const BASE = process.env.QA_BASE || 'https://manavivaha.in';
const routesFile = process.argv[2];
const routes = routesFile
  ? fs.readFileSync(routesFile, 'utf8').split('\n').map(s => s.trim()).filter(Boolean)
  : DEFAULT_ROUTES;

if (!routes.length) {
  console.error('no routes to walk');
  process.exit(2);
}
console.log(`# ${routes.length} routes, base ${BASE}, 390 wide, signed out, sequential`);

const browser = await chromium.launch({ args: ['--no-sandbox'] });
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();

let hits = 0;
let failed = 0;
for (const route of routes) {
  let status = 0;
  try {
    status = await page.goto(BASE + route, { waitUntil: 'domcontentloaded', timeout: 30000 }).then(r => (r ? r.status() : 0));
    await page.waitForTimeout(300);
  } catch (e) {
    failed++;
    console.log(`${route}\tLOAD-FAILED\t${String(e).slice(0, 60)}`);
    continue;
  }
  const found = await page.evaluate(() => {
    const EMOJI = /[\u{1F000}-\u{1FAFF}\u{FE0F}]/u;
    const out = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      const text = node.textContent || '';
      if (!EMOJI.test(text)) continue;
      const el = node.parentElement;
      const cls = String((el && el.className) || '');
      if (/brand-spark/.test(cls)) continue;
      const cps = [...new Set([...text].filter(c => EMOJI.test(c)))]
        .map(c => 'U+' + c.codePointAt(0).toString(16).toUpperCase().padStart(4, '0'));
      if (!cps.length) continue;
      out.push({
        cps,
        node: el ? el.tagName.toLowerCase() + (cls ? '.' + cls.trim().split(/\s+/).slice(0, 2).join('.') : '') : '?',
        text: text.trim().replace(/\s+/g, ' ').slice(0, 90),
      });
    }
    return out;
  });
  if (status !== 200) console.log(`${route}\tSTATUS-${status}`);
  for (const h of found) {
    hits++;
    const chars = [...h.text].filter(c => /[\u{1F000}-\u{1FAFF}\u{FE0F}]/u.test(c)).join('');
    console.log(`${route}\t${h.cps.join(',')}\t${chars}\t${h.node}\t${h.text}`);
  }
  await page.waitForTimeout(100);
}

await browser.close();
console.log(`# routes=${routes.length} hits=${hits} load_failures=${failed}`);
process.exit(failed ? 2 : hits ? 1 : 0);
