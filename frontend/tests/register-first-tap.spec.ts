import {test, expect} from './fixtures/api-stub-guard';

/**
 * A tap on "create my profile" that lands before the page is interactive must be
 * ANSWERED, not swallowed.
 *
 * The defect this pins, measured at 4x CPU on a 390x844 profile: from first paint until
 * hydration the gold CTA did nothing at all. No POST, no navigation, no validation, page
 * text identical at 7,616 characters - the inline guard in page.tsx cancelled the submit
 * (it has to: the form is a real <form> with no action, so without it the browser does a
 * native GET and throws away everything typed) and said nothing. A member who taps into
 * silence taps again, and the second tap lands in the same hole.
 *
 * What is asserted here is only the answer, not its timing: the timing is CSS (a delayed
 * fade-in so a fast load never sees it) and is measured separately with CPU throttling.
 * Blocking the client chunks keeps the pre-hydration window deterministic, the same way
 * the Enter spec does.
 */
const TAPPED = /did not count|నమోదు కాలేదు/;

async function openUnhydrated(page: import('@playwright/test').Page) {
  await page.route('**/_next/static/**', (route) => route.abort());
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto('/register', {waitUntil: 'load'});
  // Prove the page really is un-hydrated, or this test would be measuring the live form.
  expect(await page.evaluate(() => (window as any).__mvRegisterFormReady)).toBe(false);
}

test('a tap the guard has to cancel is answered instead of swallowed', async ({page}) => {
  await openUnhydrated(page);
  const hint = page.locator('#mv-register-not-ready');
  await expect(hint).toBeAttached();

  const cta = page.locator('form button[type="submit"]').first();
  await cta.click();

  await expect(hint).toBeVisible();
  await expect(hint).toContainText(TAPPED);
  // Still no navigation: the guard's job is unchanged, it just answers now.
  await expect(page).toHaveURL(/\/register$/);
});

test('the answer does not claim the profile was created, and the form is still there', async ({page}) => {
  await openUnhydrated(page);
  const before = (await page.locator('body').innerText()).length;
  await page.locator('form button[type="submit"]').first().click();
  const hint = page.locator('#mv-register-not-ready');
  await expect(hint).toContainText(TAPPED);
  const after = (await page.locator('body').innerText()).length;
  // The only text that appeared is the hint: nothing was posted, nothing succeeded.
  expect(after - before).toBeLessThan(200);
});

test('a ready page shows no hint at all', async ({page}) => {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto('/register', {waitUntil: 'load'});
  await expect.poll(async () => page.evaluate(() => (window as any).__mvRegisterFormReady)).toBe(true);
  await expect(page.locator('#mv-register-not-ready')).toBeHidden();
});
