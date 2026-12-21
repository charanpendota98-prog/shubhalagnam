import {test,expect} from '@playwright/test';
import {localeHref} from "./locale-href";

/**
 * The front door, measured on a phone.
 *
 * A returning member on a 390 phone must reach a login form in one tap, from the
 * header, without opening a menu. The login pill used to be hidden below 1024 and
 * the only way in was inside the hamburger, which is two taps for the one control a
 * member who registered on a phone needs most.
 */
const stub = (page: any) => page.route('**/api/**', (r: any) => {
  const path = new URL(r.request().url()).pathname;
  if (path === '/api/auth/verify') return r.fulfill({json: {valid: false}});
  if (path === '/api/auth/capabilities') return r.fulfill({json: {password_login: true, login_identifier: 'phone', phone_otp: false}});
  return r.fulfill({json: {success: true, items: [], total: 0}});
});

test('a signed-out phone reaches a login form in one tap 390', async ({page}) => {
  await page.setViewportSize({width: 390, height: 900});
  await page.addInitScript(() => localStorage.setItem('tsap_lang', 'en'));
  await stub(page);
  await page.goto(localeHref('/', 'en'));

  const login = page.getByRole('link', {name: 'Login', exact: true});
  await expect(login).toBeVisible();
  // Inside the viewport, not merely present in the DOM.
  const box = await login.boundingBox();
  expect(box).not.toBeNull();
  expect(box!.x).toBeGreaterThanOrEqual(0);
  expect(box!.x + box!.width).toBeLessThanOrEqual(390);

  await login.click();
  await expect(page).toHaveURL(/\/login/);
  await expect(page.getByLabel(/phone/i).first()).toBeVisible();
});

test('the login pill stays on screen in Telugu too 390', async ({page}) => {
  await page.setViewportSize({width: 390, height: 900});
  await page.addInitScript(() => localStorage.setItem('tsap_lang', 'te'));
  await stub(page);
  await page.goto(localeHref('/', 'te'));

  const login = page.getByRole('link', {name: 'లాగిన్', exact: true});
  await expect(login).toBeVisible();
  const box = await login.boundingBox();
  expect(box).not.toBeNull();
  expect(box!.x + box!.width).toBeLessThanOrEqual(390);
});
