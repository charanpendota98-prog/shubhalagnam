import {localeHref} from "./locale-href";
import {test,expect,type Page} from '@playwright/test';
import {fillGateFields,fillRecoveryEmail} from "./helpers/register-fields";

/**
 * The success screen in the SUBMITTED state must not tell a member to do what they have
 * just done.
 *
 * Three strings rendered there because one outer guard covered the whole completeness
 * card and only some of its children were guarded: "Add the rest here; once it is
 * complete you can send it for review", the "Finish your profile" button, and a
 * "Complete your profile" CTA. A member who had just submitted was told to go and submit.
 *
 * WHY THE SELECTORS BELOW ARE PER LOCALE, AND MUST STAY THAT WAY.
 * The English registration pass was reported as "English registration does not complete".
 * It completed. The harness doing the checking searched the page for the Telugu caste
 * picker, found nothing on the English page, left the district picker disabled behind it,
 * and never reached the success screen at all. A measurement that could not see an
 * English form was read as an English form that did not work. So the form's own words are
 * taken per locale here, from the rendered page, and simplifying these back into one
 * selector is a regression of exactly that bug.
 *
 * TWO SELECTOR TRAPS, both found by hitting them:
 *  - getByLabel(/Password/i) resolves to the "Show password" button, not the field. The
 *    field is input[name="new-password"].
 *  - The mobile field's name differs by locale: "mobile-number-10-digits" in English,
 *    "10" in Telugu. Selecting by label avoids the split; selecting by name needs it,
 *    which is why COPY carries the selector.
 * Fields with stable names (dob-day, dob-month, dob-year, state-quick, quick-religion,
 * photo-file, photo-consent, registration-consent) are addressed by name in both locales.
 */

const COPY = {
  en: {
    bride: /Bride/,
    name: /Full name/i,
    mobile: 'input[name="mobile-number-10-digits"]',
    caste: /Select a (community|caste)/,
    district: /Select a district/,
    submit: 'Create my profile',
    heading: 'Registration Successful!',
    eightOfEight: '8 of 8 complete',
    submitted: 'Submitted for review',
    visibility: 'nothing of yours is visible yet',
    edit: 'Edit my profile',
    absent: ['Add the rest here', 'Finish your profile', 'Complete your profile'],
  },
  te: {
    bride: /వధువు/,
    name: /పూర్తి పేరు/,
    mobile: 'input[name="10"]',
    caste: /కులం|సమాజం/,
    district: /జిల్లా/,
    submit: 'నా ప్రొఫైల్ సృష్టించండి',
    heading: 'నమోదు విజయవంతంగా పూర్తయింది!',
    eightOfEight: '8 వివరాల్లో 8 పూర్తయ్యాయి',
    submitted: 'రివ్యూ కోసం సమర్పించబడింది',
    visibility: 'ఎవరికీ కనిపించదు',
    edit: 'నా ప్రొఫైల్ సవరించండి',
    absent: ['మిగిలిన వివరాలు ఇక్కడ నింపండి', 'ప్రొఫైల్ పూర్తి చేయండి', 'ప్రొఫైల్ వివరాలను పూర్తి చేయండి'],
  },
} as const;

/** The gate says submitted and nothing is missing: exactly the state a real member lands in. */
const submitted = {
  tsap_id: 'MV1001', card_url: '', credits: 4, phone_verified: false, is_approved: false,
  email_verify: {required: false},
  review: {state: 'submitted', core_total: 8, missing_count: 0, missing: []},
};

async function fill(page: Page, lang: 'en'|'te') {
  const c = COPY[lang];
  await page.goto(localeHref('/register', lang));
  await page.getByRole('button', {name: c.bride}).click();
  await page.getByLabel(c.name).first().fill('Synthetic Submitted Check');
  await page.locator('select[name="dob-day"]').selectOption({index: 1});
  await page.locator('select[name="dob-month"]').selectOption({index: 1});
  await page.locator('select[name="dob-year"]').selectOption('1998');
  await page.locator('#quick-religion').selectOption('Hindu');
  // Take the first option the panel offers rather than an option's name: the option list is
  // community data, and its wording is not what this test is about.
  await page.getByRole('button', {name: c.caste}).click();
  await page.locator('[id$="-options"] button, [role="option"]').first().click();
  await page.locator('select[name="state-quick"]').selectOption('TS');
  await page.getByRole('button', {name: c.district}).click();
  await page.locator('[id$="-options"] button, [role="option"]').first().click();
  await page.locator(c.mobile).fill('9000000001');
  await page.locator('input[name="new-password"]').fill('synthetic-test-only');
  await fillGateFields(page, lang);
  await fillRecoveryEmail(page);
  await page.locator('input[name="photo-file"]').setInputFiles('tests/fixtures/synthetic-profile.jpg');
  // No force. force:true skips the actionability checks, and the one it skips that matters
  // here is stability: this control sits under the photo upload, whose preview re-renders the
  // card. A forced click can land on a node that is being replaced, which Playwright reports
  // as "clicking the checkbox did not change its state" - the gate's te/390 failure on PR 650.
  // Clicking the way a member does waits for the node to settle, and the assertion below says
  // out loud that the consent actually took, rather than trusting the click.
  const photoConsent = page.locator('input[name="photo-consent"]');
  await photoConsent.scrollIntoViewIfNeeded();
  await photoConsent.check();
  await expect(photoConsent).toBeChecked();
  await page.locator('input[name="registration-consent"]').check();
}

for (const lang of ['en','te'] as const) for (const width of [390,1280]) {
  test(`submitted success screen names no unfinished work ${lang} ${width}`, async ({page}) => {
    await page.setViewportSize({width, height: 1000});
    await page.addInitScript((l) => localStorage.setItem('tsap_lang', l), lang);
    await page.route('**/api/**', async r => {
      const p = new URL(r.request().url()).pathname;
      if (p === '/api/register') return r.fulfill({status: 201, json: submitted});
      if (p === '/api/auth/capabilities') return r.fulfill({json: {password_login: true, login_identifier: 'phone', phone_otp: false, email_recovery_configured: false, passkeys_configured: false, email_optional_at_registration: true}});
      return r.fulfill({json: {success: true, castes: ['Kapu'], districts: ['Hyderabad'], items: []}});
    });
    await fill(page, lang);
    await page.getByRole('button', {name: COPY[lang].submit, exact: false}).click();
    await expect(page.getByRole('heading', {name: COPY[lang].heading, exact: true})).toBeVisible();

    const panel = page.locator('.mv-register-workspace');
    // ABSENCE: none of the three may appear in the submitted state, in this locale.
    for (const gone of COPY[lang].absent) await expect(panel).not.toContainText(gone);
    // PRESENCE: the screen must still say where the member stands.
    await expect(panel).toContainText(COPY[lang].eightOfEight);
    await expect(panel).toContainText(COPY[lang].submitted);
    await expect(panel).toContainText(COPY[lang].visibility);
    // And the edit action keeps its capability under a label that is true.
    await expect(panel).toContainText(COPY[lang].edit);
    await expect(page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).resolves.toBe(true);
  });
}
