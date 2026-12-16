import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (p) => fs.readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');

/**
 * The vendor directory is conditionally discoverable.
 *
 * The rule has to hold without anyone remembering it: while no listing is
 * published, both hubs stay reachable but out of the index, out of navigation
 * and out of the sitemap; the first published listing brings all three back;
 * unpublishing the last one takes them away again. Business onboarding is the
 * only surface that can end the empty state, so it never hides. Individual
 * detail pages stay noindex unless their own vendor is published and active.
 */

test('the discovery predicate is fail-closed and needs a positive active count', () => {
  const s = read('lib/vendor-discovery.ts');
  assert.match(s, /success\s*===\s*true/, 'a payload without success:true must not count as published');
  assert.match(s, /active\s*>\s*0/, 'only a positive active count means the directory has listings');
  assert.match(s, /Number\.isSafeInteger/, 'a non-integer count must not be read as published');
  assert.match(s, /cache:\s*"no-store"/, 'a cached answer would delay the switch in either direction');
  assert.match(s, /catch\s*\{[\s\S]*?return false;/, 'an unreachable backend must leave the directory hidden');
});

test('the sitemap drops both hubs while empty and keeps onboarding', () => {
  const s = read('app/sitemap.ts');
  assert.match(s, /readVendorDiscovery\(/, 'the sitemap must read the live listing state');
  assert.match(s, /path\s*!==\s*"\/vendors"\s*\|\|\s*showVendorDirectory/, 'the hub entry is conditional on published listings');
  assert.match(s, /\{\s*path:\s*"\/vendors",[^}]*\}/, 'the hub entry stays in the table so the rule can re-add it');
  assert.match(s, /\{\s*path:\s*"\/vendors\/register",[^}]*\}/, 'onboarding stays in the sitemap unconditionally');
  assert.doesNotMatch(s, /path\s*!==\s*"\/vendors\/register"/, 'onboarding must never be filtered out');
  assert.match(s, /export const dynamic\s*=\s*"force-dynamic"/, 'a cached sitemap would keep a stale answer');
});

test('both hubs decide robots from the same published-listing read', () => {
  const te = read('app/(telugu)/vendors/page.tsx');
  assert.match(te, /export async function generateMetadata\(\): Promise<Metadata>/);
  assert.match(te, /readVendorDiscovery\(BACKEND\)/);
  assert.match(te, /robots:\s*\{index,\s*follow:\s*true\}/);
  const en = read('app/(english)/en/vendors/page.tsx');
  assert.match(en, /generateMetadata as originalMetadata/, 'the English hub must reuse the same decision');
  assert.match(en, /export const dynamic\s*=\s*"force-dynamic"/, 'the English hub cannot be baked with a build-time answer');
});

test('a vendor detail page is indexable only when that vendor is published and active', () => {
  const s = read('app/(telugu)/vendors/[id]/layout.tsx');
  const published = s.indexOf('data?.success === true');
  const indexable = s.indexOf('robots: { index: true');
  const hidden = s.indexOf('robots: { index: false');
  assert.ok(published > -1, 'the detail layout must confirm the public detail response succeeded');
  assert.ok(indexable > published, 'index:true must sit inside the published-and-active branch');
  assert.ok(hidden > indexable, 'the fallback branch must be noindex');
  assert.match(s, /cache:\s*"no-store"/, 'a revalidated window would keep an unpublished listing indexable');
});

test('navigation hides the directory and never the onboarding route', () => {
  for (const file of ['components/SiteHeader.tsx', 'components/SiteFooter.tsx']) {
    const s = read(file);
    assert.match(s, /item\.href\s*!==\s*"\/vendors"\s*\|\|\s*showVendorDirectory/, `${file} must gate the hub link`);
    assert.doesNotMatch(s, /"\/vendors\/register"\s*\|\|\s*showVendorDirectory/, `${file} must not gate onboarding`);
  }
  const reg = read('app/(telugu)/vendors/register/page.tsx');
  assert.match(reg, /robots:\s*\{\s*index:\s*true,\s*follow:\s*true\s*\}/, 'onboarding stays indexable in the empty state');
});

test('the home story cards stop pointing at an empty directory', () => {
  const s = read('components/WeddingStorySection.tsx');
  assert.match(s, /showVendorDirectory \|\| HREFS\[index\] !== "\/vendors"/, 'the wedding-stage CTA must wait for a published listing');
});

test('the home showcase disappears with the directory instead of showing an empty shelf', () => {
  const s = read('components/HomeVendorsShowcase.tsx');
  assert.match(s, /if \(!showVendorDirectory \|\| vendors\.length === 0\) return null;/);
  assert.match(s, /if \(!showVendorDirectory\) return;/, 'no directory request is spent while the directory is hidden');
});
