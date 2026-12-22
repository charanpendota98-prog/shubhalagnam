import {test, expect} from '@playwright/test';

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
 *
 * WHAT THIS SPEC DOES NOT MEASURE, and what a future reader must not assume from it: the
 * rig behind the numbers above clicks the button programmatically from a script injected
 * before first paint, so it measures what happens to a tap that LANDS. It does not measure
 * whether a member can reach the control inside that window - on the live page the button
 * sits at document y=5,539px at 390 and y=4,074px at 1280, so a thumb cannot get there
 * without scrolling and filling the form first. The silent window is real and, by hand,
 * almost unreachable: "fixed" here means a tap that lands is answered, not that the
 * control is within reach at first paint.
 *
 * The case that survives that objection, and the reason this fix earns its place: under 4x
 * CPU a tap requested 100ms after first paint can fire at 750ms or later, because the main
 * thread is busy. That is a blocked thread rather than a scrolled-away button, and it does
 * not depend on where the control sits on the page.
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
