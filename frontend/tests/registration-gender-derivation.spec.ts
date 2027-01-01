import {test,expect} from './fixtures/api-stub-guard';
import {localeHref} from "./locale-href";

/**
 * A relationship answer sets the profile's gender and hides the Bride/Groom
 * control while it does. The value it set must not survive the member changing
 * their answer to one that implies nothing: the control comes back, and it has to
 * come back empty rather than already pressed with a gender the member never chose.
 */
test('a derived gender is cleared when the answer stops implying one 390', async ({page}) => {
  await page.setViewportSize({width: 390, height: 900});
  await page.addInitScript(() => localStorage.setItem('tsap_lang', 'en'));
  await page.route('**/api/**', (r: any) => r.fulfill({json: {success: true, items: [], castes: ['Kapu'], districts: ['Hyderabad'], password_login: true, phone_otp: false, passkeys_configured: false}}));
  await page.goto(localeHref('/register', 'en'));

  const bride = page.getByRole('button', {name: 'Bride', exact: true});
  const groom = page.getByRole('button', {name: 'Groom', exact: true});

  // Nothing chosen yet, and both are offered.
  await expect(bride).toHaveAttribute('aria-pressed', 'false');

  // A daughter implies a bride, and the answer says so on screen.
  await page.getByRole('button', {name: 'My daughter', exact: true}).click();
  await expect(page.getByText(/set from your answer above/)).toBeVisible();

  // Correcting the answer to Myself must not leave the derived value pressed.
  await page.getByRole('button', {name: 'Myself', exact: true}).click();
  await expect(bride).toHaveAttribute('aria-pressed', 'false');
  await expect(groom).toHaveAttribute('aria-pressed', 'false');

  // A member's own pick still sticks.
  await bride.click();
  await expect(bride).toHaveAttribute('aria-pressed', 'true');
  await groom.click();
  await expect(groom).toHaveAttribute('aria-pressed', 'true');
  await expect(bride).toHaveAttribute('aria-pressed', 'false');
});

test('a chosen gender is not wiped by an unrelated answer change 390', async ({page}) => {
  await page.setViewportSize({width: 390, height: 900});
  await page.addInitScript(() => localStorage.setItem('tsap_lang', 'en'));
  await page.route('**/api/**', (r: any) => r.fulfill({json: {success: true, items: [], castes: ['Kapu'], districts: ['Hyderabad'], password_login: true, phone_otp: false, passkeys_configured: false}}));
  await page.goto(localeHref('/register', 'en'));

  await page.getByRole('button', {name: 'Myself', exact: true}).click();
  await page.getByRole('button', {name: 'Groom', exact: true}).click();
  // Switching between two answers that imply nothing keeps the member's own choice.
  await page.getByRole('button', {name: 'My relative', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Groom', exact: true})).toHaveAttribute('aria-pressed', 'true');
});
