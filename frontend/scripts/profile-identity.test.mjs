/**
 * A nameless profile is identified by its Profile ID wherever it needs a name.
 *
 * The decision, in one line: the hero title and the WhatsApp share line print the Profile
 * ID for a member with no stored name, because a dash identifies nobody and the printed
 * biodata already falls back to the ID. The browser tab is the one exception, kept on
 * purpose - a short generic label beats an identifier the reader cannot place in a tab -
 * and the source assertion at the end of this file keeps it that way.
 *
 * Two ways a profile can be nameless, and both are asserted: the API's em dash (a legacy
 * record with no full_name key, which interest.safe_user fills with "—") and a genuinely
 * empty name. The dash is not caused by the marker alone: firstName() returns one for any
 * nameless record, which is why this is a decision about how a nameless profile presents
 * itself rather than about what the payload hands over.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { profileDisplayName, profileIdentifiedBy } from '../src/lib/profile-identity.mjs';

test('a nameless profile is identified by its Profile ID', () => {
  assert.equal(profileIdentifiedBy({ full_name: '—', tsap_id: 'TSAP-1042' }), 'TSAP-1042');
  assert.equal(profileIdentifiedBy({ full_name: '', tsap_id: 'TSAP-1042' }), 'TSAP-1042');
  assert.equal(profileIdentifiedBy({ tsap_id: 'TSAP-1042' }), 'TSAP-1042');
  assert.equal(profileIdentifiedBy({ full_name: '   ', tsap_id: 'TSAP-1042' }), 'TSAP-1042');
});

test('a named profile keeps its name, trimmed', () => {
  assert.equal(profileIdentifiedBy({ full_name: 'Ravi Kumar', tsap_id: 'TSAP-1042' }), 'Ravi Kumar');
  assert.equal(profileDisplayName({ full_name: '  Ravi  ' }), 'Ravi');
});

test('a payload with neither a name nor an ID is empty, not a marker', () => {
  assert.equal(profileIdentifiedBy({ full_name: '—' }), '');
  assert.equal(profileIdentifiedBy(null), '');
});

test('the hero and the share line ask this rule, and the tab keeps its own label', () => {
  const src = fs.readFileSync(
    new URL('../src/app/(telugu)/search/[id]/ProfileView.tsx', import.meta.url), 'utf8');
  const uses = (src.match(/profileIdentifiedBy\(profile\)/g) || []).length;
  assert.equal(uses, 2, 'the hero title and the WhatsApp share line must both ask profileIdentifiedBy');
  assert.match(src, /"Member profile"/, 'the browser tab must keep its generic label');
});
