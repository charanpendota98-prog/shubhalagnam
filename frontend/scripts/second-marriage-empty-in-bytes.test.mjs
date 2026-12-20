/**
 * The remarriage page's trust statement must be in the served bytes.
 *
 * On live ba9a4b5e the page fetched profiles in the browser, so its empty state - and the
 * sentence inside it, "నమూనా లేదా కల్పిత ప్రొఫైళ్లు చూపించం. తర్వాత మళ్లీ చూడండి." / "We do not
 * substitute sample profiles. Please check again later." - never reached the HTML. A crawler and
 * a no-JS visitor saw a page that said nothing about it, and that sentence is the claim that
 * separates this site from one that fakes profiles.
 *
 * The loader is tested for real against a stubbed fetch. The wiring is tested at source, because
 * the wiring decides whether the state reaches the bytes.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { loadSecondMarriageEmpty } from '../src/lib/second-marriage-empty.mjs';

const ROOT = path.resolve(import.meta.dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const stub = (payload, ok = true) => {
  const real = globalThis.fetch;
  globalThis.fetch = async () => ({ ok, json: async () => payload });
  return () => { globalThis.fetch = real; };
};

test('an empty catalogue is reported as empty', async () => {
  const restore = stub({ results: [], total: 0 });
  try {
    assert.equal(await loadSecondMarriageEmpty('http://synthetic'), true);
  } finally { restore(); }
});

test('a populated catalogue is not reported as empty', async () => {
  const restore = stub({ results: [{ tsap_id: 'X' }], total: 1 });
  try {
    assert.equal(await loadSecondMarriageEmpty('http://synthetic'), false);
  } finally { restore(); }
});

test('a failed or unreadable response is unknown, never "there are none"', async () => {
  for (const [payload, ok] of [[null, false], [{}, true], [{ results: null }, true]]) {
    const restore = stub(payload, ok);
    try {
      assert.equal(await loadSecondMarriageEmpty('http://synthetic'), null);
    } finally { restore(); }
  }
  const real = globalThis.fetch;
  globalThis.fetch = async () => { throw new Error('synthetic network'); };
  try {
    assert.equal(await loadSecondMarriageEmpty('http://synthetic'), null);
  } finally { globalThis.fetch = real; }
});

test('the page resolves the empty state on the server and passes it down', () => {
  const page = read('src/app/(telugu)/second-marriage/page.tsx');
  assert.match(page, /await loadSecondMarriageEmpty\(\)/, 'the page must resolve it on the server');
  assert.match(page, /initialEmpty=\{initialEmpty\}/, 'the page must pass it to the client');
  assert.match(page, /export default async function SecondMarriagePage/, 'the page must be an async server component');
  const client = read('src/app/(telugu)/second-marriage/page-client.tsx');
  assert.match(client, /initialEmpty\?: boolean \| null/, 'the client must accept the server answer');
  assert.match(client, /useState<boolean>\(initialEmpty !== true\)/, 'a known-empty answer must skip the loading skeleton so the empty state is the first paint');
});
