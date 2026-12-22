/**
 * The home page's vendor section: the empty state is the SHELL DEFAULT, not a fallback.
 *
 * WHAT THIS FILE USED TO ASSERT, AND WHY IT CHANGED. It required both home pages to
 * `await loadVendorsEmpty()` and pass the answer into the client, so the server decided
 * whether the first paint was the empty state or a skeleton. That made the served bytes
 * depend on a backend read at build time: an empty directory, a populated one and a failed
 * read produced three different documents, measured at 186210, 187073 and 187098 bytes on
 * /en for one commit. Two builds of one commit could therefore differ, and did. The contract
 * is now inverted: the shell ALWAYS renders the empty state and its copy, and the browser
 * replaces it with real listings when a read succeeds. These assertions are that new
 * contract - the empty state in the bytes, and no store read in the build path - not a
 * loosened version of the old ones.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const PAGES = ['src/app/(telugu)/page.tsx', 'src/app/(english)/en/page.tsx'];

test('neither home page reads the store at build time', () => {
  for (const rel of PAGES) {
    const page = read(rel);
    assert.doesNotMatch(page, /loadVendorsEmpty/, `${rel} must not resolve the directory on the server`);
    assert.doesNotMatch(page, /await serverRead\(/, `${rel} must not await a store read`);
    assert.doesNotMatch(page, /initialVendorsEmpty=/, `${rel} must not pass a server answer down`);
  }
});

test('the empty state is what the shell renders when nothing is known', () => {
  const home = read('src/app/(telugu)/home-client.tsx');
  assert.match(home, /initialVendorsEmpty = true/, 'the home client default must be the empty state');
  const showcase = read('src/components/HomeVendorsShowcase.tsx');
  assert.match(showcase, /initialEmpty = true/, 'the section default must be the empty state');
});

test('the honest empty copy is in the component that renders the shell', () => {
  const showcase = read('src/components/HomeVendorsShowcase.tsx');
  assert.match(showcase, /No vendor listings yet/, 'the English empty state must be in the component');
  assert.match(showcase, /ఇంకా ఎలాంటి జాబితా లేదు/, 'the Telugu empty state must be in the component');
});

test('the browser is what replaces it', () => {
  const showcase = read('src/components/HomeVendorsShowcase.tsx');
  assert.match(showcase, /fetch\("\/api\/vendors\?limit=12"/, 'the section must resolve listings in the browser');
  assert.match(showcase, /setVendors\(data\.vendors\)/, 'a successful read must replace the empty state');
});
