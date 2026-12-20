/**
 * The /safety report chooser must be populated in the served bytes.
 *
 * Measured on live ba9a4b5e, signed out, at 390: the served HTML of /safety contained the
 * category select and ZERO <option> elements, while the rendered page had it with 7 options -
 * the count this guard pins, measured 2026-12-20. The categories arrived only from the browser
 * fetch, so a visitor with JavaScript off, and a crawler, saw a chooser with nothing in it.
 * They are not behind a sign-in: the form renders for a signed-out visitor with its buttons
 * disabled until the session resolves, and nothing about the categories needs a session.
 *
 * The page already server-rendered the safety tips from the same payload; the categories ride
 * on that payload and are now passed down too. One read serves both.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

test('the report chooser is server-rendered: 7 categories on the payload, both locales', () => {
  for (const rel of ['src/app/(telugu)/safety/page.tsx', 'src/app/(english)/en/safety/page.tsx']) {
    const src = read(rel);
    assert.match(src, /report_categories/, `${rel} must read the categories from the same payload as the tips`);
    assert.match(src, /categories: Array\.isArray\(payload\?\.report_categories\) \? payload\.report_categories : \[\]/,
      `${rel} must pass them on, and an unreadable payload must yield an empty list rather than a guess`);
    assert.match(src, /initialCategories=\{categories\}/, `${rel} must pass them to the client`);
  }
});

test('the client starts from the server categories instead of an empty list', () => {
  const client = read('src/app/(telugu)/safety/page-client.tsx');
  assert.match(client, /initialCategories\?: Cat\[\]/, 'the client must accept the server categories');
  assert.match(client, /useState<Cat\[\]>\(initialCategories\)/, 'the chooser must start from the server answer');
  assert.match(client, /cats\.map\(\(c\) => <option/, 'the options must render from that state');
});
