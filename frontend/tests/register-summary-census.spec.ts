import {test,expect} from '@playwright/test';
import {SUMMARY_FIELD_IDS} from '../src/lib/summary-field-ids.mjs';

/**
 * Every summary line must reach the element it names - in both registration modes.
 *
 * The defect this pins: the summary carried a map of field -> element id, the page linked
 * with it, and the resolver focused whatever that id resolved to. Six ids in the map named
 * elements no component rendered (dob, state and password in quick mode; children, work type
 * and salary in the wizard) and the wizard's full name rendered a React-generated id instead
 * of the map's. Activating those lines scrolled the page and left focus on the summary link,
 * which looks exactly like a line that works until someone tries it with a keyboard.
 *
 * Why a census and not three fixtures: a fixture names the ids it was written for and agrees
 * with itself. This walks the same map the page renders from, so a field added to the summary
 * without an element to reach fails here without anyone remembering to write a case for it.
 *
 * The assertions are about the live state after a real activation, at 390.
 */
const summaryLines = (page: import('@playwright/test').Page) =>
  page.locator('[data-summary-field]');

/** Focus is right if it landed on the target, inside it, or on the wrapper its owner made
 *  focusable because the control itself is disabled. A form target means the form's first
 *  control - the top of the form, which is where a form-level failure points. */
async function focusLandsOnTarget(page: import('@playwright/test').Page, id: string) {
  return page.evaluate((targetId) => {
    const target = document.getElementById(targetId);
    const active = document.activeElement as HTMLElement | null;
    if (!target || !active) return {ok: false, why: 'missing target or focus'};
    const inside = target === active || target.contains(active);
    const wrapper = active === target.parentElement;
    const formFirst = target.tagName === 'FORM'
      && active === target.querySelector('input:not([type="hidden"]),select,textarea,button');
    return {ok: Boolean(inside || wrapper || formFirst), why: `${active.tagName}#${active.id || ''}`};
  }, id);
}

async function censusOfOpenSummary(page: import('@playwright/test').Page) {
  const fields = await summaryLines(page).evaluateAll((nodes) =>
    nodes.map((n) => (n as HTMLElement).dataset.summaryField || '').filter(Boolean));
  const rows: Array<{field: string; id: string; count: number; ok: boolean; why: string}> = [];
  for (const field of fields) {
    const id = (SUMMARY_FIELD_IDS as Record<string, string>)[field];
    const count = await page.locator(`[id="${id}"]`).count();
    let ok = false;
    let why = 'not activated';
    if (count === 1) {
      await page.locator(`[data-summary-field="${field}"]`).first().click();
      await page.waitForTimeout(120);
      const landed = await focusLandsOnTarget(page, id);
      ok = landed.ok;
      why = landed.why;
    }
    rows.push({field, id, count, ok, why});
  }
  return {fields, rows};
}

test('quick mode: every summary line names an element that exists once and takes focus', async ({page}) => {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto('/register', {waitUntil: 'load'});
  await page.getByRole('button', {name: /నా ప్రొఫైల్ సృష్టించండి|Create my profile/}).first().click();
  await expect(summaryLines(page).first()).toBeVisible();

  const {fields, rows} = await censusOfOpenSummary(page);
  // The empty quick form validates these; a summary that lost one of them is a different
  // defect, caught here rather than hiding a missing line behind a smaller census.
  expect(fields.length).toBeGreaterThanOrEqual(15);
  const missing = rows.filter((r) => r.count !== 1);
  expect(missing, `summary targets not present exactly once: ${JSON.stringify(missing)}`).toEqual([]);
  const dead = rows.filter((r) => !r.ok);
  expect(dead, `summary lines that did not reach their element: ${JSON.stringify(dead)}`).toEqual([]);
});

test('wizard mode: the conditional fields are reachable too', async ({page}) => {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto('/register', {waitUntil: 'load'});
  await page.getByRole('button', {name: /5-దశల పూర్తి నమోదు|5-step detailed/}).first().click();
  await page.getByRole('button', {name: 'నా కోసం', exact: true}).click();
  await page.getByRole('button', {name: 'వరుడు', exact: true}).click();
  await page.locator('form#register-form input[type="text"]').first().fill('పరీక్ష పేరు');
  await page.locator('select[name="dob-day"]').selectOption('1');
  await page.locator('select[name="dob-month"]').selectOption('6');
  await page.locator('select[name="dob-year"]').selectOption('1995');
  await page.locator('select[name="height"]').selectOption({index: 1});
  const marital = page.locator('select[name="marital-status"]');
  const options = await marital.locator('option').count();
  await marital.selectOption({index: options - 1});
  await page.locator('#full-religion').selectOption({index: 1});
  await page.getByRole('button', {name: /ముందుకు|Next/}).first().click();
  await expect(summaryLines(page).first()).toBeVisible();

  const {fields, rows} = await censusOfOpenSummary(page);
  expect(fields).toContain('children');
  const missing = rows.filter((r) => r.count !== 1);
  expect(missing, `summary targets not present exactly once: ${JSON.stringify(missing)}`).toEqual([]);
  const dead = rows.filter((r) => !r.ok);
  expect(dead, `summary lines that did not reach their element: ${JSON.stringify(dead)}`).toEqual([]);
});
