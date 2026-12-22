/**
 * The server read deadline, and the rule that keeps it out of the build.
 *
 * WHAT THIS FILE USED TO ASSERT, AND WHY IT CHANGED. It imported the three build-time loaders
 * (vendors-empty, share-kit-price, second-marriage-empty) and required both layouts to
 * `await loadShareKitPrice()` and both home pages to `await loadVendorsEmpty()`. Those reads
 * no longer happen at build time at all - the loaders are gone - so that half of the test no
 * longer has a subject. Keeping it would be a guard looking at nothing. What still exists, and
 * is asserted here, is the deadline on every request-time read, and the rule that a route
 * which does read the store must be rendered on demand rather than baked.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

test('the deadline is not a parameter and cannot be switched off', () => {
  const lib = read('src/lib/server-read.mjs');
  assert.match(lib, /export const SERVER_READ_DEADLINE_MS = \d+/, 'the deadline must be a named constant');
  assert.match(lib, /AbortSignal\.timeout\(SERVER_READ_DEADLINE_MS\)/, 'every read must carry it');
  assert.doesNotMatch(lib, /signal\s*[:=]\s*(opts|options|undefined)/, 'a caller must not be able to pass its own signal');
});

test('the build-time loaders are gone, so no build-path read can time out', () => {
  for (const rel of ['src/lib/vendors-empty.mjs', 'src/lib/share-kit-price.mjs', 'src/lib/second-marriage-empty.mjs']) {
    assert.equal(fs.existsSync(path.join(ROOT, rel)), false, `${rel} must not exist: nothing in the build path reads the store`);
  }
});

test('a route that reads the store is rendered on demand, not prerendered', () => {
  const walk = (dir, out = []) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full, out);
      else if (entry.name === 'page.tsx' || entry.name === 'layout.tsx') out.push(full);
    }
    return out;
  };
  const offenders = [];
  for (const file of walk(path.join(ROOT, 'src/app'))) {
    const src = fs.readFileSync(file, 'utf8');
    const reads = /await (serverRead|serverReadNoStore)\(/.test(src);
    const onDemand = /export const dynamic = "force-dynamic"/.test(src);
    /* A route with a dynamic segment and no generateStaticParams is rendered on demand by
       definition - it has no entry in the prerender manifest, so nothing it reads is baked.
       A route with generateStaticParams IS prerendered, so it gets no such pass. */
    const dynamicParams = path.relative(ROOT, file).includes('[') && !/export (const |async function )?generateStaticParams/.test(src);
    if (reads && !onDemand && !dynamicParams) offenders.push(path.relative(ROOT, file));
  }
  assert.deepEqual(offenders, [], 'these routes read the store and are prerendered, so the release bytes depend on the backend: mark them force-dynamic or move the read to the browser');
});
