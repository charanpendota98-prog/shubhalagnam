import {test, expect} from './fixtures/api-stub-guard';

/**
 * What a member types must not be erased by a render they cannot see coming.
 *
 * The phone and password fields used to be controlled by state that only learns the typed
 * value through React's onChange, which does not exist before hydration. The next render
 * after hydration therefore wrote the empty state back over the field. On a production
 * build of 37571b60 that was measured at /login 390 and 1280 and /en/login 390 and 1280:
 * present before hydration, present at the hydration commit, EMPTY about 100ms later.
 *
 * The render that does it is the auth-capabilities fetch resolving - holding that response
 * for six seconds held the value for six seconds. So the defect is not hydration and not a
 * fixed moment: it is whichever render comes next. On a slow phone that is seconds after
 * someone has typed their number and started their password, and nothing tells them.
 *
 * This test HOLDS that response rather than racing it: the value is typed while the
 * capabilities call is still in flight, the response is released afterwards, and the field
 * must still hold what was typed. That makes it deterministic instead of timing-dependent,
 * and it keeps failing for the right reason if someone makes these fields controlled again
 * or adds another fetch whose result re-renders the form.
 */
test('a value typed while capabilities are in flight survives the response', async ({page}) => {
  let release: () => void = () => {};
  const held = new Promise<void>((resolve) => { release = resolve; });
  await page.route('**/api/auth/capabilities', async (route) => {
    await held;
    await route.fulfill({json: {success: true, phone_otp: false, email_recovery_configured: true}}).catch(() => {});
  });
  // Delay the client chunks so the typing happens before hydration, which is the window
  // the defect lived in. Delayed, not aborted: an aborted chunk takes the stylesheet with
  // it and the click/typing never lands, which is a harness failure, not a page behaviour.
  await page.route('**/_next/static/**/*.js', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1800));
    await route.continue().catch(() => {});
  });
  await page.goto('/login', {waitUntil: 'commit'});
  const form = page.locator('form').first();
  await form.waitFor({state: 'visible'});
  expect(await page.evaluate(() => {
    const f = document.querySelector('form');
    return f ? !!Object.keys(f).find((key) => key.startsWith('__react')) : true;
  })).toBe(false);

  const phone = form.locator('input').nth(0);
  const password = form.locator('input').nth(1);
  await phone.fill('9876543210');
  await password.fill('Secret123!');

  const responded = page.waitForResponse((response) => response.url().includes('/api/auth/capabilities'));
  release();
  await responded;
  // Give the response's render time to land, then read the fields.
  await page.waitForTimeout(1200);
  await expect(phone).toHaveValue('9876543210');
  await expect(password).toHaveValue('Secret123!');
});

test('the same holds on the English route', async ({page}) => {
  let release: () => void = () => {};
  const held = new Promise<void>((resolve) => { release = resolve; });
  await page.route('**/api/auth/capabilities', async (route) => {
    await held;
    await route.fulfill({json: {success: true, phone_otp: false, email_recovery_configured: true}}).catch(() => {});
  });
  await page.route('**/_next/static/**/*.js', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1800));
    await route.continue().catch(() => {});
  });
  await page.goto('/en/login', {waitUntil: 'commit'});
  const form = page.locator('form').first();
  await form.waitFor({state: 'visible'});
  expect(await page.evaluate(() => {
    const f = document.querySelector('form');
    return f ? !!Object.keys(f).find((key) => key.startsWith('__react')) : true;
  })).toBe(false);
  const phone = form.locator('input').nth(0);
  const password = form.locator('input').nth(1);
  await phone.fill('9876543210');
  await password.fill('Secret123!');
  const responded = page.waitForResponse((response) => response.url().includes('/api/auth/capabilities'));
  release();
  await responded;
  await page.waitForTimeout(1200);
  await expect(phone).toHaveValue('9876543210');
  await expect(password).toHaveValue('Secret123!');
});
