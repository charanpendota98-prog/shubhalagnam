/**
 * The footer's share kit price belongs in the served HTML.
 *
 * Measured on live ba9a4b5e at 390 and 1280, on /, /contact, /en and /en/contact: the served
 * bytes carried "వ్యాపారులకు ప్రచార కిట్" / "Vendor promo kits", and the rendered page carried
 * "వ్యాపారులకు ఒకరోజు ప్రచార కిట్ — ₹149" / "Vendor one-day promo kit — ₹149". Two labels for one
 * product, and a price a no-JS visitor and a crawler never saw.
 *
 * The loader is tested for real - it is called with a stubbed fetch - and the wiring is tested at
 * the source level, because the wiring is what decides whether the number reaches the bytes.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { loadShareKitPrice } from '../src/lib/share-kit-price.mjs';

const ROOT = path.resolve(import.meta.dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const stub = (payload, ok = true) => {
  const real = globalThis.fetch;
  globalThis.fetch = async () => ({ ok, json: async () => payload });
  return () => { globalThis.fetch = real; };
};

test('the price is read from the packages payload, not typed in', async () => {
  const restore = stub({ packages: [{ code: 'V_SINGLE_POST', price: 149 }, { code: 'V_BASIC', price: 499 }] });
  try {
    assert.equal(await loadShareKitPrice('http://synthetic'), 149);
  } finally { restore(); }
});

test('the price follows the catalogue when it moves', async () => {
  const restore = stub({ packages: [{ code: 'V_SINGLE_POST', price: 199 }] });
  try {
    assert.equal(await loadShareKitPrice('http://synthetic'), 199);
  } finally { restore(); }
});

test('no price rather than a guess when the read fails or the kit is absent', async () => {
  for (const [payload, ok] of [[null, false], [{ packages: [] }, true], [{ packages: [{ code: 'V_BASIC', price: 499 }] }, true], [{ packages: [{ code: 'V_SINGLE_POST', price: 'free' }] }, true], [{ packages: [{ code: 'V_SINGLE_POST', price: 0 }] }, true]]) {
    const restore = stub(payload, ok);
    try {
      assert.equal(await loadShareKitPrice('http://synthetic'), null);
    } finally { restore(); }
  }
  const real = globalThis.fetch;
  globalThis.fetch = async () => { throw new Error('synthetic network'); };
  try {
    assert.equal(await loadShareKitPrice('http://synthetic'), null);
  } finally { globalThis.fetch = real; }
});

test('the footer takes the price as a prop and does not fetch it in the browser', () => {
  const footer = read('src/components/SiteFooter.tsx');
  assert.match(footer, /shareKitPrice/, 'the footer must accept the resolved price');
  assert.doesNotMatch(footer, /fetch\(\s*["']\/api\/vendors\/packages/, 'the footer must not fetch the price in the browser');
  assert.doesNotMatch(footer, /useEffect/, 'the price must not arrive in an effect after hydration');
});

test('both layouts resolve the price on the server and pass it down', () => {
  for (const rel of ['src/app/(telugu)/layout.tsx', 'src/app/(english)/layout.tsx']) {
    const src = read(rel);
    assert.match(src, /loadShareKitPrice/, `${rel} must resolve the price on the server`);
    assert.match(src, /await loadShareKitPrice\(\)/, `${rel} must await it before rendering`);
    assert.match(src, /shareKitPrice=\{shareKitPrice\}/, `${rel} must pass it to the shell`);
    assert.match(src, /export default async function Layout/, `${rel} must be an async server component`);
  }
  const shell = read('src/components/StaticLocaleShell.tsx');
  assert.match(shell, /shareKitPrice=\{shareKitPrice\}/, 'the shell must pass the price to the footer');
});
