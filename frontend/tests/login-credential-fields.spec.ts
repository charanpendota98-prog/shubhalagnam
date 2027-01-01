import {test, expect} from './fixtures/api-stub-guard';

/**
 * The sign-in form must not be able to put a credential in a URL.
 *
 * The form has no action and no method, so any submit the browser handles natively is a GET
 * of /login. The query comes back empty only because none of the three controls carries a
 * name attribute - measured on f1a84cf7 with the client chunks held, at 390, 1280 and
 * /en/login: href became /login?, two document requests, both fields empty afterwards.
 *
 * That makes the missing names load-bearing rather than an oversight. Naming these fields -
 * the shape that fixed the home search card, where a search term in a URL is fine - would
 * put a phone number and a password into the URL, the browser history and every proxy log
 * on the way, and it would look like an improvement in the diff. So this asserts their
 * absence, in both locales, and the guard that keeps the submit from happening at all.
 */
test('no credential field can be serialised into a URL, in either locale', async ({page}) => {
  for (const route of ['/login', '/en/login']) {
    await page.goto(route, {waitUntil: 'load'});
    const form = page.locator('form').first();
    await expect(form).toBeVisible();
    expect(await form.getAttribute('action')).toBeNull();
    expect(await form.getAttribute('method')).toBeNull();
    const named = await form.evaluate((el) =>
      [...(el as HTMLFormElement).elements]
        .filter((control) => control.tagName !== 'BUTTON')
        .map((control) => control.getAttribute('name'))
        .filter((name): name is string => !!name),
    );
    expect(named, `${route} serves a form control with a name attribute`).toEqual([]);
    // And the credential fields themselves, named explicitly so a future edit to the
    // filter above cannot quietly stop covering them.
    expect(await form.locator('input[type="password"]').first().getAttribute('name')).toBeNull();
    // The phone field carries no type attribute at all - type=text is the default and
    // React does not write it - so it is selected by position, not by [type="text"].
    expect(await form.locator('input').first().getAttribute('name')).toBeNull();
    expect(await form.locator('input').first().getAttribute('type')).toBeNull();
  }
});

test('a tap before hydration is answered, and submits nothing', async ({page}) => {
  // Delayed rather than aborted: an aborted chunk takes the stylesheet with it, which is
  // how an earlier run of mine mistook a click that never landed for a page that did not
  // respond. The delay keeps the pre-hydration window and keeps the page usable.
  await page.route('**/_next/static/**/*.js', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 2000));
    await route.continue().catch(() => {});
  });
  await page.goto('/login', {waitUntil: 'commit'});
  const form = page.locator('form').first();
  await form.waitFor({state: 'visible'});
  expect(await page.evaluate(() => (window as any).__mvLoginFormReady)).toBe(false);
  const phone = form.locator('input').nth(0);
  await phone.fill('9876543210');
  await form.locator('button[type="submit"]').first().click();
  const hint = page.locator('#mv-login-not-ready');
  await expect(hint).toBeVisible();
  await expect(hint).toContainText(/did not count|నమోదు కాలేదు/);
  // No native GET: the URL stays /login with no query, and the typed value stays put.
  await expect(page).toHaveURL(/\/login$/);
  await expect(phone).toHaveValue('9876543210');
});
