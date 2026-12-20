/**
 * The home page's vendor empty state must be in the served bytes.
 *
 * On live ba9a4b5e the vendor section fetched listings in the browser, so a visitor with
 * JavaScript off - and a crawler - saw a section that said nothing: not a listing, and not the
 * honest statement that there are none yet ("ఇంకా ఎలాంటి జాబితా లేదు" / "No vendor listings yet").
 * The live directory returns 0 vendors today, so that is the state being served.
 *
 * The loader is tested for real against a stubbed fetch; the wiring is tested at source.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { loadVendorsEmpty } from '../src/lib/vendors-empty.mjs';

const ROOT = path.resolve(import.meta.dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const stub = (payload, ok = true) => {
  const real = globalThis.fetch;
  globalThis.fetch = async () => ({ ok, json: async () => payload });
  return () => { globalThis.fetch = real; };
};

test('an empty directory is reported as empty', async () => {
  const restore = stub({ success: true, vendors: [], total: 0 });
  try {
    assert.equal(await loadVendorsEmpty('http://synthetic'), true);
  } finally { restore(); }
});

test('a populated directory is not reported as empty', async () => {
  const restore = stub({ success: true, vendors: [{ id: 'V1' }], total: 1 });
  try {
    assert.equal(await loadVendorsEmpty('http://synthetic'), false);
  } finally { restore(); }
});

test('a failed or unreadable response is unknown, never "there are none"', async () => {
  for (const [payload, ok] of [[null, false], [{}, true], [{ vendors: null }, true]]) {
    const restore = stub(payload, ok);
    try {
      assert.equal(await loadVendorsEmpty('http://synthetic'), null);
    } finally { restore(); }
  }
  const real = globalThis.fetch;
  globalThis.fetch = async () => { throw new Error('synthetic network'); };
  try {
    assert.equal(await loadVendorsEmpty('http://synthetic'), null);
  } finally { globalThis.fetch = real; }
});

test('the home page resolves it on the server and the section starts from that answer', () => {
  for (const rel of ['src/app/(telugu)/page.tsx', 'src/app/(english)/en/page.tsx']) {
    const page = read(rel);
    assert.match(page, /await loadVendorsEmpty\(\)/, `${rel} must resolve it on the server`);
    assert.match(page, /initialVendorsEmpty=\{initialVendorsEmpty\}/, `${rel} must pass it to the client`);
  }
  const home = read('src/app/(telugu)/home-client.tsx');
  assert.match(home, /<HomeVendorsShowcase initialEmpty=\{initialVendorsEmpty\}/, 'the home client must forward it');
  const showcase = read('src/components/HomeVendorsShowcase.tsx');
  assert.match(showcase, /initialEmpty\?: boolean \| null/, 'the section must accept the server answer');
  assert.match(showcase, /useState\(initialEmpty !== true\)/, 'a known-empty answer must skip the skeleton so the empty state is the first paint');
});
