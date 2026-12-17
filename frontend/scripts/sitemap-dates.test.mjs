import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (p) => fs.readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
const sitemap = read('app/sitemap.ts');
const generated = JSON.parse(read('lib/sitemap-dates.json'));

/** Static route paths declared in the sitemap table. */
const declared = [...sitemap.matchAll(/\{\s*path:\s*"([^"]+)"/g)].map((m) => m[1]);

test('every sitemap route carries its own generated revision date', () => {
  assert.ok(declared.length >= 25, `expected the full route table, saw ${declared.length}`);
  const missing = declared.filter((p) => !generated.dates[p]);
  assert.deepEqual(missing, [], 'routes with no generated date: ' + missing.join(', '));
  const orphaned = Object.keys(generated.dates).filter((p) => !declared.includes(p));
  assert.deepEqual(orphaned, [], 'stale dates for routes no longer in the table: ' + orphaned.join(', '));
  for (const [route, date] of Object.entries(generated.dates)) {
    assert.match(date, /^\d{4}-\d{2}-\d{2}$/, `${route} has a malformed date: ${date}`);
  }
});

test('the dates are per route, not one shared constant', () => {
  const values = new Set(Object.values(generated.dates));
  assert.ok(values.size > 1, 'every route carries the same date again, which is the defect this replaces');
  assert.ok(!values.has('2026-11-13'), 'the old hard-coded timestamp is back');
  assert.match(generated.$comment, /scripts\/sitemap-dates\.mjs/, 'the file must say how it is generated');
});

test('the sitemap reads the generated dates instead of a literal', () => {
  assert.match(sitemap, /from "@\/lib\/sitemap-dates\.json"/);
  assert.doesNotMatch(sitemap, /new Date\("2026-11-13/);
  assert.doesNotMatch(sitemap, /lastModified:\s*now\b/);
});

test('public pages that are not dashboards are listed', () => {
  for (const path of ['/events', '/status']) {
    assert.ok(declared.includes(path), `${path} is public and indexable, so the sitemap must list it`);
  }
});

test('noindex routes stay out of the sitemap', () => {
  // These three answer `noindex, nofollow`; a sitemap entry for them would be
  // submitted and then rejected. They become sitemap material only if and when
  // their robots policy changes.
  for (const path of ['/contact/resolve', '/vendors/campaign', '/vendors/kit']) {
    assert.ok(!declared.includes(path), `${path} is noindex and must not be submitted`);
  }
});
