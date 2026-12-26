/**
 * /me must not ask a Hindu member for a sect or a church.
 *
 * Cherry's registration rule: religion is asked first, and a Muslim member never
 * sees Hindu-only fields. The mirror of that is the defect this guards: /me
 * rendered శాఖ (సున్నీ, షియా), జమాత్, నమాజ్, క్రైస్తవ తెగ and చర్చి పేరు for every
 * member, so a Hindu member was asked for a church and a sect. The biodata page
 * already gates them (biodata-client.tsx religion === "Muslim" / "Christian");
 * /me had no reference to profile.religion at all.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { religionFieldsVisible, MUSLIM_FIELDS, CHRISTIAN_FIELDS } from '../src/app/(telugu)/me/me-religion-fields.mjs';

test('a Hindu member is shown neither the Muslim nor the Christian fields', () => {
  const visible = religionFieldsVisible('Hindu', {});
  assert.equal(visible.muslim, false);
  assert.equal(visible.christian, false);
});

test('a Muslim member is shown the Muslim fields and not the Christian ones', () => {
  const visible = religionFieldsVisible('Muslim', {});
  assert.equal(visible.muslim, true);
  assert.equal(visible.christian, false);
});

test('a Christian member is shown the Christian fields and not the Muslim ones', () => {
  const visible = religionFieldsVisible('Christian', {});
  assert.equal(visible.christian, true);
  assert.equal(visible.muslim, false);
});

test('an unknown or missing religion with nothing saved shows neither', () => {
  for (const religion of [undefined, null, '', '   ', 'Other']) {
    const visible = religionFieldsVisible(religion, {});
    assert.equal(visible.muslim, false, `muslim fields shown for religion ${JSON.stringify(religion)}`);
    assert.equal(visible.christian, false, `christian fields shown for religion ${JSON.stringify(religion)}`);
  }
});

test('a value already saved stays reachable even if the religion changed', () => {
  const visible = religionFieldsVisible('Hindu', { church_name: 'St. Pauls Lutheran Church' });
  assert.equal(visible.christian, true, 'a saved church name must remain editable, not hidden');
  assert.equal(visible.muslim, false);
  const other = religionFieldsVisible('Christian', { islamic_sect: 'Sunni' });
  assert.equal(other.muslim, true, 'a saved sect must remain editable, not hidden');
});

test('whitespace does not hide a saved value and does not reveal an empty one', () => {
  assert.equal(religionFieldsVisible('Hindu', { namaz_status: '   ' }).muslim, false);
  assert.equal(religionFieldsVisible('Hindu', { namaz_status: ' five times ' }).muslim, true);
});

test('the religion match ignores case and surrounding space', () => {
  assert.equal(religionFieldsVisible(' muslim ', {}).muslim, true);
  assert.equal(religionFieldsVisible('CHRISTIAN', {}).christian, true);
});

test('/me renders the religion fields only inside their gates', () => {
  const source = readFileSync(new URL('../src/app/(telugu)/me/page-client.tsx', import.meta.url), 'utf8');
  assert.ok(source.includes('religionFieldsVisible'), '/me must use the shared religion gate');
  const muslimAt = source.indexOf('religionVisible.muslim &&');
  const christianAt = source.indexOf('religionVisible.christian &&');
  assert.ok(muslimAt > 0, 'the Muslim block must be gated by religionVisible.muslim');
  assert.ok(christianAt > muslimAt, 'the Christian block must be gated by religionVisible.christian and follow the Muslim one');
  const muslimBlock = source.slice(muslimAt, christianAt);
  const christianBlock = source.slice(christianAt, christianAt + 4000);
  for (const key of MUSLIM_FIELDS) {
    assert.ok(muslimBlock.includes(`me-${key}`), `${key} must sit inside the Muslim gate`);
    assert.ok(!christianBlock.includes(`me-${key}`), `${key} must not appear in the Christian block`);
  }
  for (const key of CHRISTIAN_FIELDS) {
    assert.ok(christianBlock.includes(`me-${key}`), `${key} must sit inside the Christian gate`);
    assert.ok(!muslimBlock.includes(`me-${key}`), `${key} must not appear in the Muslim block`);
  }
});
