import {localeHref} from "./locale-href";
import {registerNameField, registerPhoneField, fillGateFields} from "./helpers/register-fields";
import {test, expect, type Page} from './fixtures/api-watch';

/**
 * THE MEMBER'S SIDE OF A FACE-CHECK OUTAGE.
 *
 * backend/main.py raises HTTP 503 with reason FACE_CHECK_UNAVAILABLE when the local face
 * worker cannot run, and the member is not saved. This measures what the person in front
 * of the phone actually gets, with the PRODUCTION copy from backend/photo_face.py:24 -
 * not the fixture's shorter test string - because the question is what a member reads at
 * the worst moment of a long form.
 *
 * Nothing here changes the app. It stubs the response and reads the page.
 */
const COPY = {
  en: "Our photo check could not run just now - that is a fault on our side, not a problem with your photo. Your form is still here. Please try again in a few minutes. Your photo has not been approved.",
  te: "మా ఫోటో తనిఖీ ఇప్పుడు పూర్తి కాలేదు - ఇది మా వైపు సమస్య, మీ ఫోటోలో తప్పు లేదు. మీ వివరాలు ఇక్కడే ఉన్నాయి. కొద్దిసేపటి తర్వాత మళ్లీ ప్రయత్నించండి. మీ ఫోటో ఇంకా ఆమోదించబడలేదు.",
};

const FACE_503 = {detail: {
  reason: "FACE_CHECK_UNAVAILABLE",
  en: COPY.en, te: COPY.te, message_en: COPY.en, message_telugu: COPY.te,
}};

async function fill(page: Page, lang: string) {
  await page.goto(localeHref('/register', lang));
  await page.getByRole('button', {name: /Bride|వధువు/}).click();
  await page.getByLabel(registerNameField(lang)).fill('Synthetic Capability Test');
  await page.getByLabel(lang === 'en' ? 'Day' : 'రోజు', {exact: true}).selectOption('1');
  await page.getByLabel(lang === 'en' ? 'Month' : 'నెల', {exact: true}).selectOption('1');
  await page.getByLabel(lang === 'en' ? 'Year' : 'సంవత్సరం', {exact: true}).selectOption('1998');
  await page.locator('#quick-religion').selectOption('Hindu');
  // The picker is a listbox (#1019): the trigger opens a popup and the rows are role=option,
  // not buttons, so a button query waits forever. Scoped to the popup because the religion
  // <select> also contributes role=option entries, which are hidden.
  await page.locator('#reg-field-caste').click();
  await page.getByRole('listbox').getByRole('option', {name: /Kapu/}).first().click();
  await page.getByLabel(lang === 'en' ? 'State' : 'రాష్ట్రం', {exact: true}).selectOption('TS');
  await page.locator('#reg-field-district').click();
  await page.getByRole('listbox').getByRole('option', {name: /Hyderabad|హైదరాబాద్/}).first().click();
  await page.getByLabel(registerPhoneField(lang)).fill('9000000001');
  await page.getByLabel(lang === 'en' ? 'Password (minimum 8 characters)' : 'పాస్‌వర్డ్ (కనీసం 8 అక్షరాలు)', {exact: true}).fill('synthetic-test-only');
  await fillGateFields(page, lang);
  await page.getByLabel(lang === 'en' ? 'Choose a photo from your gallery' : 'గ్యాలరీ నుంచి ఫోటో ఎంచుకోండి', {exact: true}).setInputFiles('tests/fixtures/synthetic-profile.jpg');
  await page.getByRole('checkbox', {name: /I have permission to upload this photo|ఈ ఫోటోను అప్‌లోడ్ చేయడానికి నాకు అనుమతి ఉంది/}).check();
  await page.locator('#registration-consent').check();
}

/** Everything the member typed, read straight off the controls. */
async function typed(page: Page, lang: string) {
  return {
    name: await page.getByLabel(registerNameField(lang)).inputValue(),
    phone: await page.getByLabel(registerPhoneField(lang)).inputValue(),
    height: await page.locator('#quick-height').inputValue(),
    marital: await page.locator('#quick-marital').inputValue(),
    familyType: await page.locator('#quick-family-type').inputValue(),
    about: await page.locator('#quick-about').inputValue(),
    expectations: await page.locator('#quick-expectations').inputValue(),
    religion: await page.locator('#quick-religion').inputValue(),
    photoPreview: (await page.locator('[data-testid="profile-photo-preview"]').count()) > 0,
    consent: await page.locator('#registration-consent').isChecked(),
  };
}

for (const lang of ['en', 'te'] as const) {
  for (const width of [390, 1280]) {
    test(`FACE_CHECK_UNAVAILABLE keeps the form, ${lang} ${width}`, async ({page}) => {
      test.setTimeout(90_000);
      await page.setViewportSize({width, height: 900});
      await page.addInitScript((l) => localStorage.setItem('tsap_lang', l), lang);
      await page.route('**/api/**', (r) => {
        const p = new URL(r.request().url()).pathname;
        if (p === '/api/register') return r.fulfill({status: 503, json: FACE_503});
        if (r.request().method() !== 'GET') return r.abort();
        return r.fulfill({json: p === '/api/auth/capabilities'
          ? {password_login: true, phone_otp: false, passkeys_configured: false}
          : {success: true, castes: ['Kapu'], districts: ['Hyderabad'], items: []}});
      });

      await fill(page, lang);
      const before = await typed(page, lang);
      expect(before.name).toBe('Synthetic Capability Test');

      await page.getByRole('button', {name: lang === 'en' ? 'Create my profile' : 'నా ప్రొఫైల్ సృష్టించండి', exact: false}).first().click();

      // 1. What the member is told, in their language, in the production wording.
      const warning = page.getByText(COPY[lang], {exact: false});
      await expect(warning).toBeVisible();
      // 2. Nothing claims success.
      await expect(page.getByRole('heading', {name: lang === 'en' ? 'Registration Successful!' : 'నమోదు విజయవంతంగా పూర్తయింది!', exact: true})).toHaveCount(0);
      // 3. Every field they typed is still there.
      const after = await typed(page, lang);
      expect(after).toMatchObject({
        name: before.name, phone: before.phone, height: before.height, marital: before.marital,
        familyType: before.familyType, about: before.about, expectations: before.expectations,
        religion: before.religion, photoPreview: true, consent: true,
      });
      // 4. Where they land: the photo card is what is put in front of them.
      // The scroll into view is smooth and starts in a rAF, so poll rather than sample once.
      await expect.poll(async () => page.evaluate(() => {
        const el = document.getElementById('profile-photo-card');
        if (!el) return false;
        const r = el.getBoundingClientRect();
        return r.top < window.innerHeight && r.bottom > 0;
      }), {timeout: 4000}).toBe(true);
      // 5. The draft is written, so a teardown now does not lose the form.
      // Poll, do not sample: a 503 sets the step back to 5, which re-runs the autosave
      // effect and restarts its 700ms debounce, so the write lands about 700ms AFTER the
      // failure. A single read here is a race against that timer - it passed locally and
      // failed in CI, which is exactly what a race does. What is asserted is that the
      // draft is written, not that it is written within N milliseconds; the case where a
      // member leaves before the debounce is covered by the pagehide flush and by
      // register-draft-flush.spec.ts, not by this line.
      await expect.poll(
        async () => page.evaluate(() => !!localStorage.getItem('shubhalagnam_reg_draft_v6')),
        {timeout: 5000, message: 'the draft is written after a face-check failure'},
      ).toBe(true);

      await warning.scrollIntoViewIfNeeded();
      await page.waitForTimeout(400);
      await page.screenshot({path: `artifacts/face-503/${lang}-${width}.png`});
    });
  }
}

test('after the 503, a reload still offers the draft back', async ({page}) => {
  test.setTimeout(90_000);
  await page.setViewportSize({width: 390, height: 900});
  await page.addInitScript(() => localStorage.setItem('tsap_lang', 'en'));
  await page.route('**/api/**', (r) => {
    const p = new URL(r.request().url()).pathname;
    if (p === '/api/register') return r.fulfill({status: 503, json: FACE_503});
    if (r.request().method() !== 'GET') return r.abort();
    return r.fulfill({json: p === '/api/auth/capabilities'
      ? {password_login: true, phone_otp: false, passkeys_configured: false}
      : {success: true, castes: ['Kapu'], districts: ['Hyderabad'], items: []}});
  });
  await fill(page, 'en');
  await page.getByRole('button', {name: 'Create my profile', exact: false}).first().click();
  await expect(page.getByText(COPY.en, {exact: false})).toBeVisible();

  await page.reload({waitUntil: 'load'});
  const banner = page.getByText(/A saved draft is available|మీరు మునుపు పూరించిన వివరాలు/).first();
  await expect(banner).toBeVisible();
  // The rendered label, taken from the page's own copy (page-client.tsx:2612). A stem
  // like "కొనసాగించు" is not what the app renders, and a locator that pins Telugu the app
  // does not render is its own gate failure.
  const resume = page.getByRole('button', {name: /Resume|కొనసాగించండి/}).first();
  if (await resume.count()) await resume.click();
  await expect(page.getByLabel(registerNameField('en'))).toHaveValue('Synthetic Capability Test');
  await expect(page.locator('#quick-about')).toHaveValue(/Synthetic about text/);
});

const SUBMITTED_201 = {
  tsap_id: 'MV1001', card_url: '', credits: 4, phone_verified: false, is_approved: false,
  email_verify: {required: false},
  review: {state: 'submitted', core_total: 8, missing_count: 0, missing: []},
};

/**
 * THE EXIT HAS TO BE A CONTROL, NOT A SENTENCE.
 *
 * The panel said "please try again in a few minutes" and offered only "choose another
 * photo" - under a message saying the photo was not the problem. So: the retry is the
 * first control in the panel, it resends the same form, and when the check recovers the
 * registration actually completes from it.
 */
test('the retry control is first in the panel and finishes the registration when the check recovers', async ({page}) => {
  test.setTimeout(90_000);
  await page.setViewportSize({width: 390, height: 900});
  await page.addInitScript(() => localStorage.setItem('tsap_lang', 'en'));
  let calls = 0;
  await page.route('**/api/**', (r) => {
    const p = new URL(r.request().url()).pathname;
    if (p === '/api/register') {
      calls += 1;
      return r.fulfill(calls === 1 ? {status: 503, json: FACE_503} : {status: 201, json: SUBMITTED_201});
    }
    if (r.request().method() !== 'GET') return r.abort();
    return r.fulfill({json: p === '/api/auth/capabilities'
      ? {password_login: true, login_identifier: 'phone', phone_otp: false, email_recovery_configured: false, passkeys_configured: false, email_optional_at_registration: true}
      : {success: true, castes: ['Kapu'], districts: ['Hyderabad'], items: []}});
  });

  await fill(page, 'en');
  await page.getByRole('button', {name: 'Create my profile', exact: false}).first().click();
  await expect(page.getByText(COPY.en, {exact: false})).toBeVisible();

  const retry = page.getByTestId('register-face-retry');
  await expect(retry).toBeVisible();
  // First control offered in the panel: the message's own instruction, not a photo change.
  const firstButtonText = await page.locator('#profile-photo-card [role="alert"] ~ button').first().innerText();
  expect(firstButtonText).toMatch(/Try again now/);

  await retry.click();
  await expect(page.getByRole('heading', {name: 'Registration Successful!', exact: true})).toBeVisible();
  expect(calls).toBe(2);
});

test('a photo the member can fix still offers the photo picker and no retry', async ({page}) => {
  test.setTimeout(90_000);
  await page.setViewportSize({width: 390, height: 900});
  await page.addInitScript(() => localStorage.setItem('tsap_lang', 'en'));
  await page.route('**/api/**', (r) => {
    const p = new URL(r.request().url()).pathname;
    if (p === '/api/register') return r.fulfill({status: 422, json: {detail: {
      reason: 'NO_FACE',
      en: 'No clear face was found in this photo.', te: 'ఈ ఫోటోలో స్పష్టమైన ముఖం కనిపించలేదు.',
      message_en: 'No clear face was found in this photo.', message_telugu: 'ఈ ఫోటోలో స్పష్టమైన ముఖం కనిపించలేదు.',
    }}});
    if (r.request().method() !== 'GET') return r.abort();
    return r.fulfill({json: p === '/api/auth/capabilities'
      ? {password_login: true, login_identifier: 'phone', phone_otp: false, email_recovery_configured: false, passkeys_configured: false, email_optional_at_registration: true}
      : {success: true, castes: ['Kapu'], districts: ['Hyderabad'], items: []}});
  });
  await fill(page, 'en');
  await page.getByRole('button', {name: 'Create my profile', exact: false}).first().click();
  await expect(page.getByText('No clear face was found in this photo.', {exact: false})).toBeVisible();
  await expect(page.getByTestId('register-face-retry')).toHaveCount(0);
  await expect(page.getByRole('button', {name: 'Choose another photo'})).toBeVisible();
});
