import {test,expect} from '@playwright/test';
import {waitForRegisterReady} from './helpers/register-ready';

/**
 * A member who submits /register with nothing filled must be told what failed.
 *
 * The defect this pins: twelve validation messages rendered in a rose panel with
 * no role="alert", no aria-live, no aria-invalid on any field, and focus left on
 * the submit button at the bottom of a ~5,000px form. A screen-reader user pressed
 * "Create my profile" and was told nothing.
 *
 * The assertions are about the live state after a real click, not about the
 * presence of an attribute in the source.
 */
// The summary is located by STRUCTURE, not by copy: it is the alert that carries the
// per-field links. Its heading states a count and is expected to be reworded; when that
// happens exactly one test must fail - the wording test in register-summary-links.spec.ts -
// not every behavioural assertion that mentions the summary.
const summaryAlert = (page: import('@playwright/test').Page) =>
  page.getByRole('alert').filter({has: page.locator('[data-summary-field]')});

async function submitEmpty(page: import('@playwright/test').Page) {
  await page.goto('/register', {waitUntil: 'load'});
  await waitForRegisterReady(page);
  await page.getByRole('button', {name: /నా ప్రొఫైల్ సృష్టించండి|Create my profile/}).first().click();
}

test('an empty submit is announced, focused, and every invalid field carries its own message', async ({page}) => {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await submitEmpty(page);

  const alert = summaryAlert(page);
  await expect(alert).toBeVisible();

  // Focus lands on the announcement, not on the button that was pressed.
  await expect.poll(async () => page.evaluate(() => {
    const active = document.activeElement as HTMLElement | null;
    return active?.getAttribute('role') === 'alert';
  })).toBe(true);

  const wiring = await page.evaluate(() => {
    const invalid = Array.from(document.querySelectorAll<HTMLElement>('[aria-invalid="true"]'));
    const rows = invalid.map((el) => {
      const describedBy = (el.getAttribute('aria-describedby') || '').trim();
      const target = describedBy ? document.getElementById(describedBy) : null;
      const controlId = el.id || null;
      // The message must come after its control in reading order, not merely exist.
      const after = target && el.compareDocumentPosition(target) & Node.DOCUMENT_POSITION_FOLLOWING ? true : false;
      return {
        controlId,
        describedBy,
        resolves: Boolean(target),
        text: (target?.textContent || '').trim(),
        after,
      };
    });
    return {count: rows.length, rows};
  });

  // Ten validated fields or more, all wired. The photo consent is required only once a
  // photo is attached, so an empty submit does not make it invalid; the case below proves
  // that it becomes invalid - and wired - the moment a photo exists.
  expect(wiring.count).toBeGreaterThanOrEqual(10);

  const unresolved = wiring.rows.filter((row) => !row.describedBy || !row.resolves || row.text.length === 0);
  expect(unresolved, `unresolved aria-describedby: ${JSON.stringify(unresolved, null, 2)}`).toEqual([]);

  const outOfOrder = wiring.rows.filter((row) => !row.after);
  expect(outOfOrder, `messages not after their control: ${JSON.stringify(outOfOrder, null, 2)}`).toEqual([]);

  // Each wired field points at a distinct message: one message shared by many
  // fields would technically resolve and still tell a member nothing specific.
  const ids = wiring.rows.map((row) => row.describedBy);
  expect(new Set(ids).size).toBe(ids.length);
});

test('the fields carry their own message text, not the whole summary', async ({page}) => {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await submitEmpty(page);
  await summaryAlert(page).waitFor();

  const pairs = await page.evaluate(() => {
    return Array.from(document.querySelectorAll<HTMLElement>('[aria-invalid="true"]')).map((el) => {
      const id = el.getAttribute('aria-describedby') || '';
      return {
        field: el.getAttribute('aria-label') || el.id || el.tagName,
        message: (id ? document.getElementById(id)?.textContent || '' : '').trim(),
      };
    });
  });

  for (const pair of pairs) {
    expect(pair.message.length, `field ${pair.field} has an empty message`).toBeGreaterThan(3);
    expect(pair.message.startsWith('•')).toBe(false);
  }
  // A phone field that says nothing about the phone number is the defect again.
  const phone = pairs.find((pair) => /phone|ఫోన్/i.test(pair.field));
  if (phone) expect(phone.message).toMatch(/\d/);
});

/**
 * The photo consent is required for a photo that exists, not for one that does not.
 *
 * It used to be required unconditionally, so a member with no photo was asked to confirm
 * permission to upload something they had not chosen, and got a second error stacked on
 * the one that mattered. It is now required exactly when a photo is attached. This case
 * is the only place that rule is exercised in a browser: the consent must become invalid,
 * announce itself, and resolve its own message in reading order the moment a photo exists.
 */
test('with a photo attached, the photo consent becomes invalid and announces itself', async ({page}) => {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto('/register', {waitUntil: 'load'});
  await page.getByLabel(/గ్యాలరీ నుంచి ఫోటో ఎంచుకోండి|Choose a photo from your gallery/).setInputFiles('tests/fixtures/synthetic-profile.jpg');

  const consent = page.locator('input[name="photo-consent"]');
  // Photo preparation is client-side and asynchronous; wait for the consent to become
  // required rather than assuming it is instant.
  await expect.poll(async () => consent.getAttribute('aria-required')).toBe('true');

  await page.getByRole('button', {name: /నా ప్రొఫైల్ సృష్టించండి|Create my profile/}).first().click();

  const wiring = await page.evaluate(() => {
    const el = document.querySelector<HTMLElement>('input[name="photo-consent"]');
    if (!el) return null;
    const describedBy = (el.getAttribute('aria-describedby') || '').trim();
    const target = describedBy ? document.getElementById(describedBy) : null;
    const after = target && el.compareDocumentPosition(target) & Node.DOCUMENT_POSITION_FOLLOWING ? true : false;
    return {
      invalid: el.getAttribute('aria-invalid') === 'true',
      describedBy,
      resolves: Boolean(target),
      text: (target?.textContent || '').trim(),
      after,
    };
  });

  expect(wiring, 'the photo consent control is missing from the page').not.toBeNull();
  expect(wiring!.invalid, 'a photo is attached, so the consent must be refused until it is ticked').toBe(true);
  expect(wiring!.describedBy, 'the refusal must describe itself').not.toBe('');
  expect(wiring!.resolves, 'the description must resolve to an element').toBe(true);
  expect(wiring!.text.length, 'the description must say something').toBeGreaterThan(0);
  expect(wiring!.after, 'the message must come after its control in reading order').toBe(true);
});
