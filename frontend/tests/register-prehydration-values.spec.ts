import {test, expect} from './fixtures/api-stub-guard';

/**
 * What a member types before the page is interactive must still be there afterwards.
 *
 * Measured on f1a84cf7 at 390: "Test Person" typed into the first field was present at a
 * pre-hydration tap and EMPTY once hydration landed, with no navigation and no alert. The
 * inline guard in page.tsx answers the early tap ("did not count, wait a moment, tap
 * again") but it cannot keep the answers, and by the time the member taps again they are
 * gone. So the guard also records what was typed and the client's mount effect puts it
 * back through React's own handlers.
 *
 * The chunks are DELAYED rather than aborted, because this spec is about what survives
 * hydration and an aborted chunk means hydration never happens. The delay keeps the
 * pre-hydration window deterministic the way register-first-tap.spec.ts keeps it with an
 * abort.
 */
async function openSlow(page: import('@playwright/test').Page) {
  await page.route('**/_next/static/**/*.js', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    await route.continue().catch(() => {});
  });
  await page.route('**/api/**', (route) =>
    route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}),
  );
  await page.goto('/register', {waitUntil: 'commit'});
  await page.locator('form[aria-labelledby="register-heading"]').waitFor({state: 'visible'});
  // Prove the page really is un-hydrated, or this test measures the live form and passes
  // for the wrong reason.
  expect(await page.evaluate(() => (window as any).__mvRegisterFormReady)).toBe(false);
}

test('text typed before hydration survives it', async ({page}) => {
  await openSlow(page);
  const name = page.locator('form[aria-labelledby="register-heading"] input[type="text"]').first();
  await name.fill('Test Person');
  await expect.poll(async () => page.evaluate(() => (window as any).__mvRegisterFormReady), {timeout: 20000}).toBe(true);
  await expect(name).toHaveValue('Test Person');
});

test('a select and a textarea chosen before hydration survive it', async ({page}) => {
  await openSlow(page);
  const form = page.locator('form[aria-labelledby="register-heading"]');
  const religion = form.locator('select[name="quick-religion"]');
  const about = form.locator('textarea[name="quick-about"]');
  const option = await religion.locator('option').nth(1).getAttribute('value');
  await religion.selectOption(option!);
  await about.fill('typed before the page was ready');
  await expect.poll(async () => page.evaluate(() => (window as any).__mvRegisterFormReady), {timeout: 20000}).toBe(true);
  await expect(religion).toHaveValue(option!);
  await expect(about).toHaveValue('typed before the page was ready');
});
