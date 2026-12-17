import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (p) => fs.readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');

/**
 * /search is a lookup form and a results page; /search/[id] is the member
 * profile a shared link points at. They are separate files with separate
 * metadata, so the results page can be kept out of the index without touching
 * the profile page's per-profile title, description and preview image.
 */
test('the search results page is noindex but still followed', () => {
  const s = read('app/(telugu)/search/page.tsx');
  assert.match(s, /robots:\s*\{\s*index:\s*false,\s*follow:\s*true\s*\}/);
});

test('the profile page keeps its own per-profile metadata and its own robots policy', () => {
  const s = read('app/(telugu)/search/[id]/page.tsx');
  assert.match(s, /export async function generateMetadata/);
  assert.match(s, /openGraph/, 'the shared link still needs its preview card');
  assert.match(s, /robots:\s*\{/, 'the profile page decides its own robots, not the results page');
  assert.match(s, /\/api\/og\/profile\//, 'the per-profile preview image must stay');
});

test('the policy reaches both locales without merging the two routes', () => {
  // The English results page reuses the Telugu metadata object, so the noindex
  // applies to /en/search too; the profile page keeps its own separate policy.
  const en = read('app/(english)/en/search/page.tsx');
  assert.match(en, /translateMetadata\(originalMetadata,"\/search","en"\)/);
  const index = read('app/(telugu)/search/page.tsx');
  const detail = read('app/(telugu)/search/[id]/page.tsx');
  assert.match(index, /robots:\s*\{\s*index:\s*false,\s*follow:\s*true\s*\}/);
  assert.match(detail, /robots:\s*\{\s*index:\s*false,\s*follow:\s*false\s*\}/);
  assert.doesNotMatch(en, /robots/, 'the English results route must not carry its own conflicting policy');
});
