import {test,expect} from './fixtures/api-stub-guard';

/**
 * Enter in a field on /register must finish the profile the same way the primary
 * button does, and the browser must not get a veto over it.
 *
 * The defect this pins: the register page had no <form> element at all. Pressing Enter
 * in any of its controls did nothing - the most common way a person finishes a form
 * was silently dead - and assistive technology got no form landmark. The structure a
 * password manager looks for is here now too; whether a manager offers to save the
 * credential is NOT asserted, because no manager runs in a headless browser and this
 * file cannot prove detection.
 *
 * Every test below fails on the page as it was, because there was no form to press
 * Enter in. The second keeps `noValidate` honest: without it the browser blocks the
 * submit on the first empty `required` control and the script never runs, which would
 * leave the page looking like it worked. The fourth keeps the pre-hydration guard
 * honest: a form in the server HTML without it turns Enter into a page reload that
 * throws away everything typed, which is worse than the nothing it replaced.
 */
// The summary is located by STRUCTURE, not by copy: it is the alert that carries the
// per-field links. Its heading states a count and is expected to be reworded; when that
// happens exactly one test must fail - the wording test in register-summary-links.spec.ts -
// not every behavioural assertion that mentions the summary.
const summaryAlert = (page: import('@playwright/test').Page) =>
  page.getByRole('alert').filter({has: page.locator('[data-summary-field]')});
const FORM_NAME = /Create your free profile|మీ ఉచిత ప్రొఫైల్ సృష్టించండి/;

async function openRegister(page: import('@playwright/test').Page) {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto('/register', {waitUntil: 'load'});
  // Prove the page is interactive before pressing keys: switching mode is a React
  // state change, so if the stepper appears the handlers are attached and an Enter
  // press below cannot be a pre-hydration native submit that proves nothing.
  await page.getByRole('button', {name: /5-దశల పూర్తి నమోదు|5-step full registration/}).click();
  await expect(page.getByText(/దశ 1 \/ 5|Step 1 of 5/).first()).toBeVisible();
  await page.getByRole('button', {name: /త్వరిత నమోదు|Quick registration/}).click();
}

test('Enter in a field runs the same submit path as the primary button', async ({page}) => {
  await openRegister(page);
  const form = page.getByRole('form', {name: FORM_NAME});
  await form.evaluate((el) => {
    (window as any).__submits = 0;
    el.addEventListener('submit', () => { (window as any).__submits += 1; }, true);
  });

  const name = form.getByRole('textbox').first();
  await name.fill('Sita Reddy');
  await name.press('Enter');

  // The script ran: its role="alert" summary is what a submit with empty fields shows.
  await expect(summaryAlert(page)).toBeVisible();
  // One press, one submit: the form does not add a second path beside the buttons'.
  expect(await page.evaluate(() => (window as any).__submits)).toBe(1);
  // The page handled it rather than navigating: no action, no method, preventDefault.
  await expect(page).toHaveURL(/\/register$/);
});

test('nothing in the form can veto the script', async ({page}) => {
  await openRegister(page);
  const form = page.getByRole('form', {name: FORM_NAME});
  const state = await form.evaluate((el) => {
    const f = el as HTMLFormElement;
    return {
      noValidate: f.noValidate,
      nativeRequired: f.querySelectorAll('[required]').length,
      ariaRequired: f.querySelectorAll('[aria-required="true"]').length,
    };
  });
  // The browser cannot block this submit, whatever any control says.
  expect(state.noValidate, 'form.noValidate must be true, or the browser vetoes the script').toBe(true);
  // And today there is nothing for it to block on: required state is declared to
  // assistive technology, not to the browser. If a future control re-adds `required`,
  // this fails and the next person decides deliberately - noValidate still protects it.
  expect(state.nativeRequired, 'a control carries the native required attribute again').toBe(0);
  expect(state.ariaRequired, 'no control declares its required state to assistive technology').toBeGreaterThan(0);

  // The behaviour: with every script-required field empty, Enter still reaches the script.
  const name = form.getByRole('textbox').first();
  await name.fill('Sita Reddy');
  await name.press('Enter');
  await expect(summaryAlert(page)).toBeVisible();
});

test('the form is a landmark named by the page heading', async ({page}) => {
  await openRegister(page);
  await expect(page.getByRole('form', {name: FORM_NAME})).toHaveCount(1);
});

test('before hydration Enter does nothing and nothing typed is lost', async ({page}) => {
  test.setTimeout(30000);
  // Refuse the client chunks, so the page never hydrates while Enter is pressed. That
  // window is not a fast-machine footnote: on the phones this site is built for,
  // hydration lands seconds after first paint, and that is when a member types.
  // Blocking rather than delaying keeps the assertion deterministic: a delayed chunk
  // can land mid-test and make the result depend on timing.
  await page.route('**/_next/static/**', (route) => route.abort());
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto('/register', {waitUntil: 'load'});

  const form = page.getByRole('form', {name: FORM_NAME});
  const name = form.getByRole('textbox').first();
  await name.fill('Sita Reddy');
  await name.press('Enter');

  // Still un-hydrated, so this is the pre-hydration path being tested.
  expect(await page.evaluate(() => (window as any).__mvRegisterFormReady)).toBe(false);
  // No native GET of /register: same URL, and the typed answer survived it.
  await expect(page).toHaveURL(/\/register$/);
  await expect(name).toHaveValue('Sita Reddy');
});
