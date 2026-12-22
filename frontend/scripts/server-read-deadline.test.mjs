/**
 * A backend that accepts the connection and never answers must cost a page its entry,
 * not its render.
 *
 * fetch has no default timeout. Before lib/server-read.mjs, these reads waited on the
 * socket until the platform gave up: the two root-layout loaders, the second-marriage
 * empty state, the CMS page layout, the vendor layout and both /safety pages. Three of
 * them sit in layouts, so a hung backend stalled every page under that layout.
 *
 * The server below is the shape that was measured by hand: it accepts the connection
 * and writes nothing, ever. Each loader is called against it for real and must answer
 * "could not read" inside the deadline. A deadline that has never been seen to fire is
 * an option nobody has tested.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { serverRead, serverReadNoStore, SERVER_READ_DEADLINE_MS } from '../src/lib/server-read.mjs';
import { loadVendorsEmpty } from '../src/lib/vendors-empty.mjs';
import { loadShareKitPrice } from '../src/lib/share-kit-price.mjs';
import { loadSecondMarriageEmpty } from '../src/lib/second-marriage-empty.mjs';

const ROOT = path.resolve(import.meta.dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

/** Accepts every connection and never answers. Sockets are kept so they cannot close
 *  on their own and turn a hang into a reset, which would be a different failure. */
function startHangingBackend() {
  const sockets = new Set();
  const server = http.createServer(() => { /* never respond */ });
  server.on('connection', (socket) => { sockets.add(socket); socket.on('close', () => sockets.delete(socket)); });
  return new Promise((resolve) => {
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      resolve({
        base: `http://127.0.0.1:${port}`,
        close: () => new Promise((done) => { for (const s of sockets) s.destroy(); server.close(() => done()); }),
      });
    });
  });
}

const elapsed = async (fn) => { const t = Date.now(); const value = await fn(); return { value, ms: Date.now() - t }; };

// The deadline is 800ms; allow a loaded machine some slack above it, and demand enough
// below to prove the call actually waited on a live socket instead of failing instantly
// (a refused connection returns in single-digit milliseconds and would prove nothing).
const FLOOR_MS = 600;
const CEILING_MS = 3000;

test('the read gives up at the deadline instead of waiting on the socket', async () => {
  const backend = await startHangingBackend();
  try {
    const { ms, value } = await elapsed(async () => {
      let rejected = null;
      try { await serverRead(`${backend.base}/api/anything`); } catch (error) { rejected = error; }
      return rejected;
    });
    assert.ok(value, 'a backend that never answers must reject, not resolve');
    assert.equal(value.name, 'TimeoutError', `expected the abort to surface as a timeout, saw ${value.name}`);
    assert.ok(ms >= FLOOR_MS, `returned in ${ms}ms, which is faster than the socket could have been waited on`);
    assert.ok(ms < CEILING_MS, `took ${ms}ms against a ${SERVER_READ_DEADLINE_MS}ms deadline`);
  } finally { await backend.close(); }
});

test('the no-store read gives up at the same deadline', async () => {
  const backend = await startHangingBackend();
  try {
    const { ms, value } = await elapsed(async () => {
      let rejected = null;
      try { await serverReadNoStore(`${backend.base}/api/search/TESTID`); } catch (error) { rejected = error; }
      return rejected;
    });
    assert.ok(value, 'a backend that never answers must reject, not resolve');
    assert.equal(value.name, 'TimeoutError');
    assert.ok(ms >= FLOOR_MS, `returned in ${ms}ms, which is faster than the socket could have been waited on`);
    assert.ok(ms < CEILING_MS, `took ${ms}ms against a ${SERVER_READ_DEADLINE_MS}ms deadline`);
  } finally { await backend.close(); }
});

test('each public loader reports "could not read" inside the deadline', async () => {
  const backend = await startHangingBackend();
  try {
    for (const [name, load] of [['vendors-empty', loadVendorsEmpty], ['share-kit-price', loadShareKitPrice], ['second-marriage-empty', loadSecondMarriageEmpty]]) {
      const { ms, value } = await elapsed(() => load(backend.base));
      assert.equal(value, null, `${name} must answer "unknown" on a hung backend, not a guess`);
      assert.ok(ms >= FLOOR_MS, `${name} returned in ${ms}ms without waiting on the socket`);
      assert.ok(ms < CEILING_MS, `${name} took ${ms}ms against a ${SERVER_READ_DEADLINE_MS}ms deadline`);
    }
  } finally { await backend.close(); }
});

test('the deadline cannot be left off by a caller', async () => {
  const real = globalThis.fetch;
  const seen = [];
  globalThis.fetch = async (url, init) => { seen.push(init); return { ok: true, json: async () => ({}) }; };
  try {
    await serverRead('http://synthetic/api');
    await serverRead('http://synthetic/api', { headers: { accept: 'application/json' } });
    await serverRead('http://synthetic/api', { revalidate: 60 });
    await serverReadNoStore('http://synthetic/api');
  } finally { globalThis.fetch = real; }
  for (const init of seen.slice(0, 2)) {
    assert.ok(init.signal instanceof AbortSignal, 'every call must carry an abort signal');
    assert.equal(init.next?.revalidate, 300, 'the default cache dial is the site five-minute one');
  }
  assert.ok(seen[2].signal instanceof AbortSignal, 'a caller that moves the cache dial still gets the deadline');
  assert.equal(seen[2].next.revalidate, 60, 'a caller may move the cache dial');
  assert.ok(seen[3].signal instanceof AbortSignal, 'the no-store shape carries the deadline too');
  assert.equal(seen[3].cache, 'no-store', 'the no-store shape caches nothing');
  assert.equal(seen[3].next, undefined, 'the no-store shape carries no revalidate dial');
  assert.equal(seen[1].headers.accept, 'application/json', 'a caller may pass headers');
});

test('every public render-time read goes through the helper', () => {
  const files = [
    'src/lib/vendors-empty.mjs',
    'src/lib/share-kit-price.mjs',
    'src/lib/second-marriage-empty.mjs',
    'src/app/(telugu)/p/[slug]/layout.tsx',
    'src/app/(telugu)/vendors/[id]/layout.tsx',
    'src/app/(telugu)/safety/page.tsx',
    'src/app/(english)/en/safety/page.tsx',
  ];
  for (const rel of files) {
    const source = read(rel);
    assert.match(source, /serverRead\(/, `${rel} must read through the deadline helper`);
    assert.doesNotMatch(source, /next:\s*\{\s*revalidate:\s*300/, `${rel} still carries a bare revalidate fetch`);
    assert.doesNotMatch(source, /await fetch\(`\$\{BACKEND\}/, `${rel} still fetches the backend without a deadline`);
  }
  // The share kit price is awaited in both root layouts, so it is in every page's render
  // path; the vendor empty state is awaited by the two home pages.
  for (const rel of ['src/app/(telugu)/layout.tsx', 'src/app/(english)/layout.tsx']) {
    assert.match(read(rel), /await loadShareKitPrice\(\)/, `${rel} must await the share kit price`);
  }
  for (const rel of ['src/app/(telugu)/page.tsx', 'src/app/(english)/en/page.tsx']) {
    assert.match(read(rel), /await loadVendorsEmpty\(\)/, `${rel} must await the vendor empty state`);
  }
});

test('the profile route reads uncached, and the portals keep their 60s, both on the deadline', () => {
  // A share link's title, description and OG image come from these two reads, and a profile
  // can be deleted between renders, so they stay uncached - with the same deadline.
  const profile = read('src/app/(telugu)/search/[id]/page.tsx');
  assert.equal((profile.match(/serverReadNoStore\(/g) || []).length, 2, 'both profile reads must be the no-store shape');
  assert.doesNotMatch(profile, /await fetch\(`\$\{BACKEND\}/, 'no profile read may fetch the backend without a deadline');
  assert.doesNotMatch(profile, /cache: "no-store"/, 'the no-store cache mode now lives in the helper');

  // The portal routes keep the 60s dial they had; only the deadline is added.
  for (const rel of ['src/app/(telugu)/org/[slug]/layout.tsx', 'src/app/(english)/en/org/[slug]/layout.tsx', 'src/app/(telugu)/org/[slug]/page.tsx']) {
    const source = read(rel);
    assert.match(source, /serverRead\([\s\S]*?\{ revalidate: 60 \}\)/, `${rel} must read through the helper at its own 60s`);
    assert.doesNotMatch(source, /await fetch\(`\$\{BACKEND\}/, `${rel} still fetches the backend without a deadline`);
  }
});
