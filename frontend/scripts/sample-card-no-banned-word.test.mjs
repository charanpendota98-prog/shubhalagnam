/**
 * The home page's sample card must not use the banned word.
 *
 * Live /en on ba9a4b5e served, byte for byte:
 *   <figcaption class="">Sample profile</figcaption>
 *   <p class="hp-trust-band__sample-note ">Illustration only — not any member's details.</p>
 * The owner's instruction is that nothing on the site may be labelled AI or Illustrative. The
 * card itself is legitimate - it shows a visitor what a profile looks like - so the fix is to say
 * the same true thing without the banned vocabulary, not to remove the note and leave a card that
 * reads like a real member.
 *
 * Scope, stated so this is not mistaken for a site-wide guard: it covers the home page's copy
 * table, which is where the finding was. The inventory of the word elsewhere is in the report
 * that came with this patch, not in this test.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const PAGE = path.resolve(import.meta.dirname, '..', 'src', 'app', '(telugu)', 'home-client.tsx');
const src = fs.readFileSync(PAGE, 'utf8');

test('the home copy carries no "illustrat" wording', () => {
  const hits = src.split('\n')
    .map((line, i) => ({ line, n: i + 1 }))
    .filter(({ line }) => /illustrat/i.test(line));
  assert.deepEqual(hits.map((h) => `${h.n}: ${h.line.trim().slice(0, 80)}`), []);
});

test('the sample card still says what it is, in both locales', () => {
  assert.match(src, /trustSampleNote: "Sample layout only — not any member's details\.",/);
  assert.match(src, /trustSampleNote: "ఇది ఉదాహరణ మాత్రమే — ఏ సభ్యుని వివరాలు కాదు\.",/);
  assert.match(src, /trustSample: "Sample profile"/);
  assert.match(src, /trustSample: "నమూనా ప్రొఫైల్"/);
});
