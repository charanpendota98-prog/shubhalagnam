/**
 * The footer's share-kit price: the label is in the bytes, the number is not.
 *
 * WHAT THIS FILE USED TO ASSERT, AND WHY IT CHANGED. It imported loadShareKitPrice and
 * required it to return 149 from a synthetic payload, because both layouts awaited it and the
 * number was baked into the footer of every prerendered page. That made one timed-out read
 * change the footer of every route in the locale at once, and made two builds of one commit
 * differ by the price. The label is static and true whatever the catalogue says, so it stays
 * in the bytes; the mutable number is resolved in the browser. This asserts the split, and
 * that no layout reads the store any more.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

test('no layout resolves the price on the server', () => {
  for (const rel of ['src/app/(telugu)/layout.tsx', 'src/app/(english)/layout.tsx']) {
    const layout = read(rel);
    assert.doesNotMatch(layout, /loadShareKitPrice/, `${rel} must not read the catalogue`);
    assert.doesNotMatch(layout, /shareKitPrice=/, `${rel} must not pass a price down`);
    assert.doesNotMatch(layout, /await /, `${rel} must await nothing: it is prerendered for every route in the locale`);
  }
});

test('the footer carries the static label in the shell', () => {
  const footer = read('src/components/SiteFooter.tsx');
  assert.match(footer, /"Vendor promo kits"/, 'the label without a price must be the fallback the shell renders');
  assert.match(footer, /"వ్యాపారులకు ప్రచార కిట్"/, 'the Telugu label must be there too');
});

test('the number arrives in the browser and a failure leaves the label alone', () => {
  const footer = read('src/components/SiteFooter.tsx');
  assert.match(footer, /fetch\("\/api\/vendors\/packages"\)/, 'the price must be resolved in the browser');
  assert.match(footer, /V_SINGLE_POST/, 'it must come from the catalogue, not a typed-in figure');
  assert.match(footer, /catch\(/, 'a failed read must not throw away the label');
  assert.doesNotMatch(footer, /shareKitPrice/, 'no server-resolved price prop may survive');
});
