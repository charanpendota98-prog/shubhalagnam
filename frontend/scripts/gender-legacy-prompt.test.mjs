/**
 * A member whose gender has no recorded provenance must be asked, once, without being accused.
 *
 * Eight rows were written before the register form stopped inventing a gender. They carry no
 * gender_source, so the approval gate that keys on "mismatch" could not see them: nobody was
 * asked and the wrong value stayed wrong. The backend now treats a missing provenance as
 * unconfirmed (backend/tests/test_gender_legacy_confirmation.py), and this holds the half a
 * member meets: a prompt on /me that asks them to confirm, in their own language, and records
 * the answer through the confirm route rather than through the profile update route.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, '..', 'src', 'app', '(telugu)', 'me', 'page-client.tsx'), 'utf8');

test('the prompt asks about a row with no provenance, and only that row', () => {
  assert.match(src, /!profile\.gender_source/, 'the prompt must key on the missing provenance');
  assert.match(src, /api\/profile\/gender-confirm/, 'the answer must go through the confirm route');
});

test('the prompt asks rather than accuses, in both languages', () => {
  const at = src.indexOf('!profile.gender_source');
  assert.ok(at > 0, 'precondition: the prompt exists');
  const block = src.slice(at, at + 2600);
  assert.match(block, /We do not have a record of how this was set/, 'the English sentence must ask, not accuse');
  assert.match(block, /ఇది ఎలా నమోదు అయిందో మా దగ్గర రికార్డ్ లేదు/, 'the Telugu sentence must say the same thing');
  assert.match(block, /Yes, this is right/, 'the member must be able to confirm the stored value');
  assert.match(block, /No, change it/, 'and to say it is wrong');
  assert.doesNotMatch(block, /is wrong/i, 'the prompt must not tell the member their gender is wrong');
});

test('the confirmation records its own provenance, not "chosen"', () => {
  assert.match(src, /confirmed-legacy/, 'the answer must be recorded as confirmed-legacy');
});
