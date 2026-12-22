/**
 * The remarriage page's trust statement: in the bytes as the shell default.
 *
 * WHAT THIS FILE USED TO ASSERT, AND WHY IT CHANGED. It required the page to
 * `await loadSecondMarriageEmpty()` so the server decided whether the empty state - and the
 * sentence "We do not substitute sample profiles. Please check again later." - was in the
 * served bytes. That put a read of /api/search in the build path, so the bytes depended on
 * how many profiles existed at build time and two builds of one commit could differ. The
 * sentence is now the DEFAULT the shell always renders and the browser replaces it when
 * profiles exist. The sentence stays in the bytes; only the read leaves.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

test('the page does not read the store at build time', () => {
  const page = read('src/app/(telugu)/second-marriage/page.tsx');
  assert.doesNotMatch(page, /loadSecondMarriageEmpty/, 'the page must not resolve the count on the server');
  assert.doesNotMatch(page, /await serverRead\(/, 'the page must not await a store read');
  assert.doesNotMatch(page, /initialEmpty=/, 'the page must not pass a server answer down');
});

test('the empty state is the default the shell renders', () => {
  const client = read('src/app/(telugu)/second-marriage/page-client.tsx');
  assert.match(client, /initialEmpty = true/, 'the client default must be the empty state');
});

test('the trust sentence is in the client that renders the shell', () => {
  const client = read('src/app/(telugu)/second-marriage/page-client.tsx');
  assert.match(client, /We do not substitute sample profiles/, 'the English trust sentence must be in the component');
  assert.match(client, /నమూనా లేదా కల్పిత ప్రొఫైళ్లు చూపించం/, 'the Telugu trust sentence must be in the component');
});
