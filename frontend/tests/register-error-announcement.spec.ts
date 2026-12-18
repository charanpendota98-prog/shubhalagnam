import {test,expect} from '@playwright/test';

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
const SUMMARY_HEADING = /దయచేసి క్రింది వివరాలు సరిచూసుకోండి|Please review the following details/;

async function submitEmpty(page: import('@playwright/test').Page) {
  await page.goto('/register', {waitUntil: 'load'});
  await page.getByRole('button', {name: /నా ప్రొఫైల్ సృష్టించండి|Create my profile/}).first().click();
}

test('an empty submit is announced, focused, and every invalid field carries its own message', async ({page}) => {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await submitEmpty(page);

  const alert = page.getByRole('alert').filter({hasText: SUMMARY_HEADING});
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

  // Eleven validated fields or more, all wired.
  expect(wiring.count).toBeGreaterThanOrEqual(11);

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
  await page.getByRole('alert').filter({hasText: SUMMARY_HEADING}).waitFor();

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
