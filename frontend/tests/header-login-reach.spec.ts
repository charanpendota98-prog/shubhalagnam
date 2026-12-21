import {test,expect} from '@playwright/test';
import {localeHref} from "./locale-href";

/**
 * The front door, measured at both ends of the header contract.
 *
 * A returning member gets the login pill in the bar from 1024 up. Below that the
 * one-row bar has no room for it beside Register, so the menu carries it - which
 * is where a phone user looks for it, and what header-fit.spec.ts has asserted
 * since the pill was hidden there.
 *
 * Both halves are asserted here because each one has been broken on its own: the
 * pill was hidden at every width below 1365 once, and the first attempt to fix
 * that showed it at every width instead, which is what put the 320 row 23px past
 * the viewport. What a member gets is a pill at laptop width and one tap into the
 * drawer at phone width, not a pill crushed into a phone bar.
 */
const stub = (page: any) => page.route('**/api/**', (r: any) => {
  const path = new URL(r.request().url()).pathname;
  if (path === '/api/auth/verify') return r.fulfill({json: {valid: false}});
  if (path === '/api/auth/capabilities') return r.fulfill({json: {password_login: true, login_identifier: 'phone', phone_otp: false}});
  return r.fulfill({json: {success: true, items: [], total: 0}});
});

for (const lang of ['en', 'te'] as const) {
  for (const width of [1024, 1280]) {
    test(`login pill is in the bar and one tap from the form ${lang} ${width}`, async ({page}) => {
      await page.setViewportSize({width, height: 900});
      await page.addInitScript((l: string) => localStorage.setItem('tsap_lang', l), lang);
      await stub(page);
      await page.goto(localeHref('/', lang), {waitUntil: 'networkidle'});

      const pill = page.locator('header.brand-header .header-login-pill');
      await expect(pill, `login pill visible at ${width}`).toBeVisible();
      const box = await pill.boundingBox();
      expect(box).not.toBeNull();
      expect(box!.x, `pill left edge at ${width}`).toBeGreaterThanOrEqual(0);
      expect(box!.x + box!.width, `pill right edge at ${width}`).toBeLessThanOrEqual(width);

      await pill.click();
      await expect(page).toHaveURL(/\/login/);
      // The field's id, not its label: the label is "Mobile Number (10 digits)" in
      // English and carries no Latin word at all in Telugu, so /phone/i matches
      // neither and the assertion failed on a correct page.
      await expect(page.locator('#login-phone')).toBeVisible();
    });
  }

  for (const width of [320, 390]) {
    test(`no pill below 1024 and the menu carries login ${lang} ${width}`, async ({page}) => {
      await page.setViewportSize({width, height: 900});
      await page.addInitScript((l: string) => localStorage.setItem('tsap_lang', l), lang);
      await stub(page);
      await page.goto(localeHref('/', lang), {waitUntil: 'networkidle'});

      const header = page.locator('header.brand-header');
      await expect(header.locator('.header-login-pill'), `login pill hidden at ${width}`).toBeHidden();

      const menu = header.locator('details.header-menu-disclosure summary[aria-controls="mobile-menu"]');
      await expect(menu).toBeVisible();
      await menu.click();
      const drawer = page.locator('#mobile-menu');
      await expect(drawer).toBeVisible();

      const login = drawer.getByRole('link', {name: lang === 'te' ? 'లాగిన్' : 'Login', exact: true});
      await expect(login, `drawer login link at ${width}`).toBeVisible();
      await login.click();
      await expect(page).toHaveURL(/\/login/);
      // The field's id, not its label: the label is "Mobile Number (10 digits)" in
      // English and carries no Latin word at all in Telugu, so /phone/i matches
      // neither and the assertion failed on a correct page.
      await expect(page.locator('#login-phone')).toBeVisible();
    });
  }
}
