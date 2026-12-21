import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const source = fs.readFileSync(new URL('../src/app/(telugu)/terms/page-client.tsx', import.meta.url), 'utf8');

// The terms state the payment/plan dispute clock twice: once in section 9 and once in
// the closing paragraph that points at section 9. They said 30 days and "one month" -
// two numbers for one promise, and the only reason to prefer either is that one of them
// is stricter. 30 days is at or below the one month the E-Commerce Rules allow, so it is
// the promise a member can hold us to; "one month" would loosen it by up to a day for
// nothing but tidiness. Both sentences must state the same, stricter number.
test('the payment-dispute clock is stated once, as 30 days, in both languages', () => {
  assert.match(source, /resolve it within 30 days/, 'the English closing sentence does not state 30 days');
  assert.match(source, /30 రోజుల్లో పరిష్కరించడానికి/, 'the Telugu closing sentence does not state 30 days');
  assert.doesNotMatch(source, /within one month/i, 'the page still promises "one month" somewhere');
  assert.doesNotMatch(source, /ఒక నెలలో పరిష్కరించ/, 'the Telugu page still promises ఒక నెల');
});

test('the grievance clock keeps the tighter 24 hours and 7 days', () => {
  assert.match(source, /acknowledge a complaint within 24 hours and resolve it within 7 days/);
  assert.match(source, /ఫిర్యాదు అందినట్టు 24 గంటల్లో తెలియజేస్తాం, 7 రోజుల్లో పరిష్కరిస్తాం/);
});

test('the 48-hour acknowledgement survives in both languages', () => {
  assert.match(source, /acknowledge within 48 hours/);
  assert.match(source, /48 గంటల్లో అందిందని చెబుతాం/);
});
