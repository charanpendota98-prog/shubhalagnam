import {test, expect} from './fixtures/api-stub-guard';

/**
 * The registration draft must survive the way a phone actually ends a page.
 *
 * The defect this pins: autosave writes 700ms after the last keystroke and nothing
 * flushed on teardown, so the last edit died with the tab - and in the other direction,
 * clearing a field and leaving inside that window restored the OLD value on Resume,
 * because the clear was never written.
 *
 * Both halves are asserted here, plus the ordinary path, because "the draft saves" is
 * exactly the claim that turns out to be half true.
 */
const DRAFT_KEY = "shubhalagnam_reg_draft_v6";
const API = {json: {success: true, items: [], plans: [], banners: [], offers: []}};

async function open(page: import('@playwright/test').Page) {
  await page.route('**/api/**', (route) => route.fulfill(API));
  await page.goto('/register', {waitUntil: 'load'});
  return page.getByRole('form').getByRole('textbox').first();
}

async function storedName(page: import('@playwright/test').Page) {
  const raw = await page.evaluate((key) => localStorage.getItem(key), DRAFT_KEY);
  if (!raw) return null;
  const parsed = JSON.parse(raw);
  return parsed?.data?.full_name ?? null;
}

test('the last edit survives a teardown inside the debounce', async ({page}) => {
  const name = await open(page);
  await name.fill('Sita Reddy');
  // No wait: the 700ms debounce has not elapsed, so only a teardown flush can save this.
  await page.reload({waitUntil: 'load'});
  expect(await storedName(page)).toBe('Sita Reddy');
});

test('a cleared field is persisted, not the value it replaced', async ({page}) => {
  const name = await open(page);
  await name.fill('Sita Reddy');
  // Let the ordinary debounce write the filled value first.
  await page.waitForTimeout(1200);
  expect(await storedName(page)).toBe('Sita Reddy');
  await name.fill('');
  // Clear and leave inside the debounce: without a flush, Resume offers the old name back.
  await page.reload({waitUntil: 'load'});
  expect(await storedName(page)).toBe('');
});

test('the ordinary path is unchanged: type, wait, reload, restore', async ({page}) => {
  const name = await open(page);
  await name.fill('Sita Reddy');
  await page.waitForTimeout(1200);
  await page.reload({waitUntil: 'load'});
  expect(await storedName(page)).toBe('Sita Reddy');
  // And the member is offered it back rather than it being silently applied.
  await expect(page.getByText(/A saved draft is available|మీరు మునుపు పూరించిన వివరాలు/).first()).toBeVisible();
});

test('a teardown writes the same payload the debounce writes - no password, no consent', async ({page}) => {
  const name = await open(page);
  await name.fill('Sita Reddy');
  await page.reload({waitUntil: 'load'});
  const raw = await page.evaluate((key) => localStorage.getItem(key), DRAFT_KEY);
  const data = JSON.parse(raw!).data;
  expect(data.password).toBe('');
  expect(data.consent_confirmed).toBe(false);
  expect(data.photo_consent_confirmed).toBe(false);
});
