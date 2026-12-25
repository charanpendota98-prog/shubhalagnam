import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { routeFingerprints } from './sitemap-dates.mjs';

/**
 * The dates themselves can only be checked where git history exists (the
 * nightly, on a full clone). This checks the half that needs no history: whether
 * the files and copy a date was computed from have changed since the JSON was
 * generated. A copy edit that skips the regeneration therefore fails here, in
 * the pull request, naming the routes that went stale.
 */
const generated = JSON.parse(
  fs.readFileSync(new URL('../src/lib/sitemap-dates.json', import.meta.url), 'utf8'),
);
const live = routeFingerprints();

test('every generated date is backed by a fingerprint of the files behind it', () => {
  const dated = Object.keys(generated.dates);
  const missing = dated.filter((route) => !generated.sources?.[route]);
  assert.deepEqual(missing, [], 'routes with a date but no fingerprint: ' + missing.join(', '));
  const orphaned = Object.keys(generated.sources ?? {}).filter((route) => !dated.includes(route));
  assert.deepEqual(orphaned, [], 'fingerprints for routes that carry no date: ' + orphaned.join(', '));
  for (const [route, fingerprint] of Object.entries(generated.sources ?? {})) {
    assert.match(fingerprint, /^sha256:[0-9a-f]{64}$/, `${route} has a malformed fingerprint`);
  }
  assert.ok(generated.groupSources?.seo, 'the shared community group needs a fingerprint too');
});

test('the fingerprints still match the files on disk, so no date is stale', () => {
  const stale = [];
  for (const [route, fingerprint] of Object.entries(generated.sources ?? {})) {
    if (live.routes[route] !== fingerprint) stale.push(route);
  }
  for (const [group, fingerprint] of Object.entries(generated.groupSources ?? {})) {
    if (live.groups[group] !== fingerprint) stale.push(`group:${group}`);
  }
  assert.deepEqual(
    stale,
    [],
    'these routes changed since src/lib/sitemap-dates.json was generated, so their sitemap lastmod '
      + 'now claims less than the truth. Run: node scripts/sitemap-dates.mjs — stale: ' + stale.join(', '),
  );
});
