import {test,expect} from './fixtures/api-stub-guard';

/**
 * The language pill must act on the FIRST tap.
 *
 * Measured on the live build before this fix, at 390 with no settle: /about 3 of 4
 * first taps dead, /castes 2 of 4, /terms 2 of 4; 0 dead with an 800ms settle, and 0
 * dead at 1280. The dead tap reached the button (it took focus, activeElement was the
 * button afterwards), produced no console error and started no navigation, and the
 * second tap always worked.
 *
 * That is a control that is visible and focusable before anything listens to it: the
 * pill is server-rendered markup whose only handler is a React onClick, so until the
 * client tree hydrates the DOM delivers the click to nobody.
 *
 * The first test removes the race instead of hoping for it. With the client chunks
 * blocked, hydration never happens, so the tap is exactly the tap that used to be
 * lost - and it fails against the build that shipped the defect. A settle-then-click
 * test cannot see this, which is why every green run looked fine.
 */

const DEAD_TAP = 'the pill ignored the first tap';

/** The language the document reports, tolerating the instant a navigation replaces
 *  the document: a poll that reads through a reload sees no documentElement at all. */
async function documentLang(page: import('@playwright/test').Page): Promise<string | null> {
  try {
    return await page.evaluate(() => document.documentElement?.lang ?? null);
  } catch {
    return 'navigating';
  }
}

test('the first tap works before any JavaScript has run', async ({page}) => {
  await page.route('**/_next/static/chunks/**', (route) => route.abort());
  await page.goto('/about', {waitUntil: 'domcontentloaded'});

  const english = page.locator('.lang-toggle button[aria-label="Show in English"]').first();
  await expect(english).toBeVisible();

  // Hydration will never arrive. This is the pre-JavaScript state that used to
  // swallow the tap.
  await english.click();

  await page.waitForURL(/\/en\/about\/?$/, {timeout: 5000}).catch(() => {
    throw new Error(DEAD_TAP);
  });
  await expect(page.locator('html')).toHaveAttribute('lang', 'en-IN');
});

test('a single tap as soon as the pill is clickable changes the language', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/about', {waitUntil: 'domcontentloaded'});

  const english = page.locator('.lang-toggle button[aria-label="Show in English"]').first();
  await expect(english).toBeVisible();
  await english.click();

  await expect
    .poll(() => documentLang(page), {timeout: 5000, message: DEAD_TAP})
    .toBe('en-IN');
});

test('a hydrated tap on a pristine page still navigates to the English address', async ({page}) => {
  await page.goto('/about', {waitUntil: 'domcontentloaded'});
  await page.waitForTimeout(1500);
  await expect
    .poll(async () => page.evaluate(() => Boolean((window as unknown as {__mvLangEarly?: unknown}).__mvLangEarly)))
    .toBe(false);

  await page.locator('.lang-toggle button[aria-label="Show in English"]').first().click();
  await page.waitForURL(/\/en\/about\/?$/, {timeout: 5000});
  await expect(page.locator('html')).toHaveAttribute('lang', 'en-IN');
});

test('a hydrated tap on a page holding typed work repaints instead of navigating', async ({page}) => {
  // Named page, named field. The earlier version filled "the first text input on
  // whatever page it landed on", which was a test of the default route rather than of
  // the app, and it timed out on the shard when that route had no such field.
  await page.goto('/safety', {waitUntil: 'domcontentloaded'});
  await page.waitForTimeout(1500);

  const field = page.locator('#safety-target-id');
  await expect(field, 'the report form field this case depends on is missing from /safety').toBeVisible({timeout: 8000});
  await field.fill('RED001');

  await page.locator('.lang-toggle button[aria-label="Show in English"]').first().click();
  await expect.poll(() => documentLang(page), {timeout: 5000}).toBe('en-IN');
  // Still the same document - the typed value is below - and its address now says
  // English, so the address and the text cannot disagree.
  expect(new URL(page.url()).pathname, 'typed work must not be thrown away by a navigation').toBe('/en/safety');
  await expect(field).toHaveValue('RED001');
});
