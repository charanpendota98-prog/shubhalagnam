import {localeHref} from "./locale-href";
import {test, expect, type Page} from '@playwright/test';

/**
 * THE LONG PATH ON A FACE-CHECK OUTAGE.
 *
 * The quick form's panel was measured and fixed: on a 503 FACE_CHECK_UNAVAILABLE the
 * member is told the check could not run, keeps their form, and now has a retry control
 * where the message is. The five-step form has its own copy of that panel, one screen
 * deeper, and nobody had looked at it.
 *
 * This seeds a complete draft at step 5 (the same way tests/register-religion-fields
 * does), resumes it, switches to the five-step form, attaches a photo, ticks both
 * consents and submits into a 503. It then asks the two questions that matter: are the
 * answers from steps 1-4 still there, and is there a way forward on the screen.
 */
const FACE_503 = {detail: {
  reason: "FACE_CHECK_UNAVAILABLE",
  en: "Our photo check could not run just now - that is a fault on our side, not a problem with your photo. Your form is still here. Please try again in a few minutes. Your photo has not been approved.",
  te: "మా ఫోటో తనిఖీ ఇప్పుడు పూర్తి కాలేదు - ఇది మా వైపు సమస్య, మీ ఫోటోలో తప్పు లేదు. మీ వివరాలు ఇక్కడే ఉన్నాయి. కొద్దిసేపటి తర్వాత మళ్లీ ప్రయత్నించండి. మీ ఫోటో ఇంకా ఆమోదించబడలేదు.",
}};

const SUBMITTED_201 = {
  tsap_id: 'MV1002', card_url: '', credits: 4, phone_verified: false, is_approved: false,
  email_verify: {required: false},
  review: {state: 'submitted', core_total: 8, missing_count: 0, missing: []},
};

const DRAFT = {
  full_name: 'Synthetic Full Path', gender: 'Bride', dob: '1998-01-01',
  height: '5 ft 6 in (168 cm)', marital_status: 'Pelli Kaledu', religion: 'Hindu', caste: 'Kapu',
  work_type: 'Software / IT / Tech', education: 'B.Tech / B.E.', job: 'Software Engineer',
  salary: 'Not applicable', state: 'TS', district: 'Hyderabad', phone: '9000000001',
  password: 'synthetic-test-only', family_type: 'Nuclear',
  about_myself: 'Synthetic about text for the five step path, written only for this test and long enough to pass.',
  expectations: 'Synthetic expectation text for the five step path, written only for this test.',
};

const COPY = {
  en: {resume: 'Resume', full: /5-step full registration/, step: /Step 5 of 5/, submit: 'Complete registration',
       message: FACE_503.detail.en, retry: 'Try again now', back: '← Back', name: /^Full name/},
  te: {resume: 'కొనసాగించండి', full: /5-దశల పూర్తి నమోదు/, step: /దశ 5 \/ 5/, submit: 'నమోదు పూర్తి చేయండి',
       message: FACE_503.detail.te, retry: 'ఇప్పుడే మళ్లీ ప్రయత్నించండి', back: '← వెనుకకు', name: /^పూర్తి పేరు/},
};

async function openAtStepFive(page: Page, lang: 'en' | 'te', onRegister: () => {status: number; json: unknown}) {
  const c = COPY[lang];
  await page.addInitScript(({l, data}) => {
    localStorage.setItem('tsap_lang', l);
    localStorage.setItem('shubhalagnam_reg_draft_v6', JSON.stringify({step: 5, data}));
  }, {l: lang, data: DRAFT});
  await page.route('**/api/**', (r) => {
    const p = new URL(r.request().url()).pathname;
    if (p === '/api/register') return r.fulfill(onRegister());
    if (r.request().method() !== 'GET') return r.abort();
    return r.fulfill({json: p === '/api/auth/capabilities'
      ? {password_login: true, login_identifier: 'phone', phone_otp: false, email_recovery_configured: false, passkeys_configured: false, email_optional_at_registration: true}
      : {success: true, castes: ['Kapu'], districts: ['Hyderabad'], items: []}});
  });
  await page.goto(localeHref('/register', lang));
  await page.getByRole('button', {name: c.resume, exact: true}).click();
  await page.getByRole('button', {name: c.full}).click();
  await expect(page.getByText(c.step).first()).toBeVisible();
}

/**
 * A resumed draft deliberately carries no password, so the member retypes it on step 4.
 * This does what they would do: back to Location & Family, type it, forward again.
 */
async function setPassword(page: Page, lang: 'en' | 'te') {
  await page.getByRole('button', {name: lang === 'en' ? '← Back' : '← వెనుకకు', exact: true}).click();
  await page.locator('input[type="password"]').first().fill('synthetic-test-only');
  await page.getByRole('button', {name: lang === 'en' ? 'Next →' : 'ముందుకు →', exact: true}).click();
}

async function attachPhotoAndConsent(page: Page, lang: 'en' | 'te') {
  await page.getByLabel(lang === 'en' ? 'Choose a photo from your gallery' : 'గ్యాలరీ నుంచి ఫోటో ఎంచుకోండి', {exact: true})
    .setInputFiles('tests/fixtures/synthetic-profile.jpg');
  await page.getByRole('checkbox', {name: /I have permission to upload this photo|ఈ ఫోటోను అప్‌లోడ్ చేయడానికి నాకు అనుమతి ఉంది/}).check();
  await page.locator('#registration-consent').check();
}

for (const lang of ['en', 'te'] as const) {
  for (const width of [390, 1280]) {
    test(`five-step form on a face-check outage keeps the answers and offers a way forward, ${lang} ${width}`, async ({page}) => {
      test.setTimeout(120_000);
      await page.setViewportSize({width, height: 900});
      await openAtStepFive(page, lang, () => ({status: 503, json: FACE_503}));
      await setPassword(page, lang);
      await attachPhotoAndConsent(page, lang);

      await page.getByTestId('register-submit').click();
      await expect(page.getByText(COPY[lang].message, {exact: false})).toBeVisible();

      // The way forward is on this screen, and it is the first control under the message.
      const retry = page.getByTestId('register-face-retry');
      await expect(retry).toBeVisible();
      const firstButton = await page.locator('#profile-photo-card [role="alert"] ~ button').first().innerText();
      expect(firstButton).toContain(COPY[lang].retry);
      // Still on step 5, not thrown back to step 1.
      await expect(page.getByText(COPY[lang].step).first()).toBeVisible();

      // The answers from the earlier steps are still in the form: walk back and read them.
      await page.getByRole('button', {name: COPY[lang].back, exact: true}).click();
      await expect(page.locator('select[name="state-quick"], #full-state, select[name="state-full"]').first()).toHaveValue('TS');
      await page.screenshot({path: `artifacts/face-503-full/${lang}-${width}-step4.png`});
    });
  }
}

test('the retry on the five-step form finishes the registration when the check recovers', async ({page}) => {
  test.setTimeout(120_000);
  await page.setViewportSize({width: 390, height: 900});
  let calls = 0;
  await openAtStepFive(page, 'en', () => {
    calls += 1;
    return calls === 1 ? {status: 503, json: FACE_503} : {status: 201, json: SUBMITTED_201};
  });
  await setPassword(page, 'en');
  await attachPhotoAndConsent(page, 'en');
  await page.getByTestId('register-submit').click();
  await expect(page.getByText(FACE_503.detail.en, {exact: false})).toBeVisible();
  await page.getByTestId('register-face-retry').scrollIntoViewIfNeeded();
  await page.waitForTimeout(500);
  await page.screenshot({path: 'artifacts/face-503-full/en-390-panel.png'});
  await page.getByTestId('register-face-retry').click();
  await expect(page.getByRole('heading', {name: 'Registration Successful!', exact: true})).toBeVisible();
  expect(calls).toBe(2);
});
