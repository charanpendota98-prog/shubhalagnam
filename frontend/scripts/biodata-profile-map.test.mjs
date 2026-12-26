/**
 * A printed biodata must carry what the profile actually holds.
 *
 * The defect this guards: the auto-fill named nineteen fields and the profile
 * had more, so father, mother and siblings printed as empty markers for every
 * member, and the member's own native place was overwritten with district and
 * state. Each assertion below fails on that version of the mapper.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { biodataProfileFields } from '../src/app/(telugu)/biodata/biodata-map.mjs';

const profile = {
  full_name: 'Ravi Kumar',
  gender: 'Groom',
  dob: '1994-03-02',
  height: "5' 9\"",
  caste: 'Kapu',
  education: 'B.Tech',
  education_detail: 'B.Tech, JNTU Kakinada, 2016',
  job: 'Software Engineer',
  company: 'Infosys',
  salary: '12 LPA',
  father_name: 'Suryanarayana',
  father_occupation: 'Farmer',
  mother_name: 'Lakshmi',
  mother_occupation: 'Homemaker',
  brothers: '2',
  sisters: '1',
  native_place: 'Rajahmundry',
  properties: '3 acres wet land',
  contact_person: 'Uncle Rama Rao',
  address: 'Door 4-12, Gandhipuram',
  house_name: 'Pendota',
  diet: 'Vegetarian',
  islamic_sect: 'Sunni',
  islamic_jamath: 'Jamaat-e-Islami',
  namaz_status: 'Five times daily',
  christian_denomination: 'Lutheran',
  church_name: 'St. Pauls Lutheran Church',
  district: 'East Godavari',
  state: 'AP',
};

const mapped = biodataProfileFields(profile, 'Andhra Pradesh');

test('siblings reach the document', () => {
  assert.match(mapped.siblings, /2/);
  assert.match(mapped.siblings, /1/);
});

test('father and mother reach the document', () => {
  assert.equal(mapped.fatherName, 'Suryanarayana');
  assert.equal(mapped.fatherOccupation, 'Farmer');
  assert.equal(mapped.motherName, 'Lakshmi');
  assert.equal(mapped.motherOccupation, 'Homemaker');
});

test("the member's own native place wins over district and state", () => {
  assert.equal(mapped.nativePlace, 'Rajahmundry');
});

test('district and state are the fallback only when native place is empty', () => {
  const fallback = biodataProfileFields({ ...profile, native_place: '' }, 'Andhra Pradesh');
  assert.equal(fallback.nativePlace, 'East Godavari, Andhra Pradesh');
});

test('a profile with no siblings prints nothing rather than a stray separator', () => {
  const none = biodataProfileFields({ ...profile, brothers: '', sisters: '' }, 'Andhra Pradesh');
  assert.equal(none.siblings, '');
});

test('the four biodata fields the store could not hold reach the document', () => {
  assert.equal(mapped.properties, '3 acres wet land');
  assert.equal(mapped.contactPerson, 'Uncle Rama Rao');
  assert.equal(mapped.address, 'Door 4-12, Gandhipuram');
  assert.equal(mapped.houseName, 'Pendota');
});

test('the religion-specific answers reach the document instead of being dropped', () => {
  assert.equal(mapped.islamicSect, 'Sunni');
  assert.equal(mapped.islamicJamath, 'Jamaat-e-Islami');
  assert.equal(mapped.namazStatus, 'Five times daily');
  assert.equal(mapped.christianDenomination, 'Lutheran');
  assert.equal(mapped.churchName, 'St. Pauls Lutheran Church');
});

test('diet reaches the document instead of being collected and dropped', () => {
  assert.equal(mapped.diet, 'Vegetarian');
});

test("a loaded profile supplies age without inventing another member's DOB", () => {
  const loaded = biodataProfileFields({ full_name: 'Fictional member', age: 29 }, '');
  assert.equal(loaded.age, '29');
  assert.equal(loaded.dob, '');
});

test('a literal API em dash is treated as an empty biodata value', () => {
  const loaded = biodataProfileFields({
    full_name: '—', age: '—', dob: '—', height: '—', caste: '—', district: '—',
  }, '');
  assert.equal(loaded.fullName, '');
  assert.equal(loaded.age, '');
  assert.equal(loaded.dob, '');
  assert.equal(loaded.height, '');
  assert.equal(loaded.caste, '');
});
