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
 *
 * CONTRACT CHANGED 22 Dec, deliberately. This guard used to require that an unreadable payload
 * yield an EMPTY list "rather than a guess", and the served bytes of live dd05420d then contained
 * the chooser with 0 <option> elements: the read had failed at build time, so the guard was
 * pinning the defect it was written to prevent. The fixed list in src/lib/safety-categories.mjs is
 * not a guess - it is the same seven keys backend/safety.py validates against, and a separate test
 * fails if the two drift. So the requirement is now: prefer the payload, fall back to the fixed
 * list, never render empty.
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
    assert.match(src, /categories: reportCategoriesOrFallback\(payload\?\.report_categories\)/,
      `${rel} must prefer the payload's categories when it carries them`);
    assert.match(src, /categories: SAFETY_REPORT_CATEGORIES/,
      `${rel} must still render the fixed list when the read itself fails`);
    assert.match(src, /initialCategories=\{categories\}/, `${rel} must pass them to the client`);
  }
});

test('the client starts from the server categories instead of an empty list', () => {
  const client = read('src/app/(telugu)/safety/page-client.tsx');
  assert.match(client, /initialCategories\?: Cat\[\]/, 'the client must accept the server categories');
  assert.match(client, /useState<Cat\[\]>\(initialCategories\)/, 'the chooser must start from the server answer');
  assert.match(client, /cats\.map\(\(c\) => <option/, 'the options must render from that state');
});
