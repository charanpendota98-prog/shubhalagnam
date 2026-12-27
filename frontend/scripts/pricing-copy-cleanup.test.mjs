/* Pins the closed-checkout copy rules on the pricing page:
   - the free card states no validity period (the catalogue's 365 days are not
     enforced anywhere, so the page must not promise them);
   - every paid card carries the same plain link to the published refund policy,
     with no summary that could promise eligibility the policy does not give;
   - nothing that cannot be bought today is labelled as a purchase action;
   - the FAQ says plainly that no one is charged automatically. */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const src = fs.readFileSync(new URL('../src/app/(telugu)/pricing/page-client.tsx', import.meta.url), 'utf8');

test('free card renders no validity sentence', () => {
  assert.match(src, /p\.validity_days && p\.price > 0/, 'the validity line must be gated to paid cards');
  assert.equal(/free requests stay usable/.test(src), false, 'no free-request validity promise');
  assert.equal(/365 రోజుల వరకు/.test(src), false, 'no Telugu free-request validity promise');
});

test('one identical refund-policy link on every paid tier', () => {
  assert.match(src, /const REFUND_POLICY_LINK = \{ te: "రీఫండ్ విధానం", en: "Refund policy" \}/);
  assert.match(src, /data-testid="plan-refund-link"/);
  assert.match(src, /href="\/refund"/);
  assert.match(src, /REFUND_PERK_RE/, 'the deferred refund perk string must not repeat beside the link');
});

test('closed-checkout copy is not labelled as a purchase action', () => {
  for (const bad of ['Get renewal', 'మళ్లీ కొనుగోలు చేయండి', 'Promote profile', 'ప్రచారం చేయండి']) {
    assert.equal(src.includes(bad), false, `purchase-action label still present: ${bad}`);
  }
});

test('the free card states the contact rule too', () => {
  assert.match(src, /const CONTACT_ON_ACCEPT = \{/);
  assert.match(src, /data-testid="plan-contact-note"/);
  const contact = src.indexOf('data-testid="plan-contact-note"');
  const gate = src.indexOf('{p.price > 0 ? (');
  assert.ok(contact > 0 && gate > contact, 'the contact note must render before the paid-only refund gate');
});

test('the closed-checkout notice avoids "paid payment (checkout)"', () => {
  assert.equal(src.includes('పెయిడ్ చెల్లింపు (checkout)'), false);
  assert.match(src, /చెల్లింపు ఇంకా తెరవలేదు/);
  assert.match(src, /Payment is not open yet/);
  assert.match(src, /3 interest requests/);
  // The notice is read by a member, not by a release log: it states what is true today
  // (nothing can be bought) and never says the listed prices are not the real ones.
  assert.match(src, /No plan can be bought today/);
  assert.equal(src.includes('do not apply yet'), false);
});

test('the complaint sentence links to the site\'s own report route', () => {
  assert.match(src, /<Link href="\/safety"[^>]*>ఫిర్యాదు చేయండి<\/Link>/);
  assert.match(src, /<Link href="\/safety"[^>]*>report anything suspicious<\/Link>/);
});

test('no one is charged automatically, and checkout is described as closed', () => {
  assert.equal(src.includes('Auto-renewal is not enabled.'), false);
  assert.equal(src.includes('స్వయంచాలక పునరుద్ధరణ ప్రారంభించలేదు.'), false);
  assert.match(src, /we never charge you automatically/i);
  assert.match(src, /Paid checkout has not opened yet/);
  assert.match(src, /పెయిడ్ చెల్లింపు ఇంకా తెరవలేదు/);
});
