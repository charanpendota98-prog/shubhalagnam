/**
 * A member with no stored name must not be shown a dash where the page has a fallback.
 *
 * The defect: `interest.safe_user` fills full_name with an em dash when the record has
 * no such key, so a legacy record with no stored name arrives as a name of "—". That is
 * a non-empty string, so the page's `full_name || fallback` kept the dash and threw the
 * fallback away: the printed biodata printed "—" where the Profile ID belongs, and the
 * tab title printed "—" where "Member profile" belongs.
 *
 * The two fallback assertions fail on the version of the rule that read the marker as a
 * name. The other two hold either way and are here so a fix cannot start trimming or
 * rewriting names that are real.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { profileName } from '../src/app/(telugu)/search/[id]/profile-name.mjs';

const nameless = { full_name: '—', tsap_id: 'TSAP-1042' };

test('a nameless record falls back to the Profile ID in the printed biodata', () => {
  assert.equal(profileName(nameless) || nameless.tsap_id, 'TSAP-1042');
});

test('a nameless record falls back to the generic title in the tab', () => {
  assert.equal(String(profileName(nameless) || nameless.name || 'Member profile').trim(), 'Member profile');
});

test('a real name is untouched', () => {
  assert.equal(profileName({ full_name: 'Ravi Kumar' }), 'Ravi Kumar');
  assert.equal(profileName({ full_name: '  Ravi  ' }), 'Ravi');
});

test('an absent, empty or missing profile is empty rather than a marker', () => {
  assert.equal(profileName({}), '');
  assert.equal(profileName({ full_name: '' }), '');
  assert.equal(profileName(null), '');
});
