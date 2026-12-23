import {test, expect} from '@playwright/test';

/**
 * The pre-hydration guard has one job that can break: cancel the native GET, so a submit
 * before the form is interactive does not navigate away over everything typed.
 *
 * These assertions are the ones that can go red. An earlier version of this file asserted
 * that a sentence appears after a tap; once the sentence shipped visible from first paint
 * that could not fail, which is worse than no test. So the two things pinned here are the
 * two things that would actually regress: no POST and no navigation before ready, and a
 * submit that does reach the handler once ready.
 *
 * Blocking the client chunks keeps the pre-hydration window deterministic.
 */
const NOT_READY = /not ready yet|సిద్ధం కాలేదు/;

async function openUnhydrated(page: import('@playwright/test').Page) {
  await page.route('**/_next/static/**', (route) => route.abort());
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto('/register', {waitUntil: 'load'});
  // Prove the page really is un-hydrated, or this would be measuring the live form.
  expect(await page.evaluate(() => (window as any).__mvRegisterFormReady)).toBe(false);
}

test('a submit before ready is cancelled: no POST, no navigation', async ({page}) => {
  const posts: string[] = [];
  page.on('request', (r) => { if (r.method() === 'POST') posts.push(r.url()); });
  await openUnhydrated(page);

  // The line is in the served HTML and says the form is not ready - true whether or not
  // anyone tapped, so it needs no handler to reveal it.
  const hint = page.locator('[data-mv-not-ready]');
  await expect(hint).toBeAttached();
  await expect(hint).toContainText(NOT_READY);

  await page.locator('form button[type="submit"]').first().click();

  await expect(page).toHaveURL(/\/register$/);
  expect(posts.filter((u) => u.includes('/api/register'))).toHaveLength(0);
});

test('the same submit after ready does reach the handler', async ({page}) => {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto('/register', {waitUntil: 'load'});
  await expect.poll(async () => page.evaluate(() => (window as any).__mvRegisterFormReady)).toBe(true);

  await page.locator('form button[type="submit"]').first().click();

  // The real handler runs and validates: an empty form marks its required fields invalid.
  await expect.poll(async () => page.locator('[aria-invalid="true"]').count()).toBeGreaterThan(0);
});

test('a ready page shows no hint at all', async ({page}) => {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto('/register', {waitUntil: 'load'});
  await expect.poll(async () => page.evaluate(() => (window as any).__mvRegisterFormReady)).toBe(true);
  await expect(page.locator('[data-mv-not-ready]')).toBeHidden();
});
