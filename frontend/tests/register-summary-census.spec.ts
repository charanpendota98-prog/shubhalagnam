import {test,expect} from '@playwright/test';
import {SUMMARY_FIELD_IDS} from '../src/lib/summary-field-ids.mjs';

/**
 * The summary and the page must agree in BOTH directions, in both modes, in both locales.
 *
 * Forward: every line the summary renders names an element that exists exactly once and is
 * what focus lands on. This caught six ids in the map that named elements no component
 * rendered (dob, state and password in quick mode; children, work type and salary in the
 * wizard) and a wizard full name rendering a React-generated id instead of the map's.
 *
 * Reverse: every control the page marks aria-invalid has a line. This is the direction that
 * was missing, and the defect it caught was live: the registration consent and the
 * photo-permission checkbox shared one field key, so an empty submit marked two controls
 * invalid and rendered one line for them - 17 against 16. A map that is complete by its own
 * definition and incomplete by the page's is the same defect one level up.
 *
 * The map is imported from the page's own module: a spec with a private copy of the map
 * agrees with itself and proves nothing.
 */
const summaryLines = (page: import('@playwright/test').Page) =>
  page.locator('[data-summary-field]');

const norm = (s: string) => s.replace(/^•\s*/, '').replace(/\s+/g, ' ').trim();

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

async function forwardCensus(page: import('@playwright/test').Page) {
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

/** Every invalid control has exactly one line, and every line has at least one control. */
async function reverseCensus(page: import('@playwright/test').Page) {
  return page.evaluate(() => {
    const clean = (s: string) => s.replace(/^•\s*/, '').replace(/\s+/g, ' ').trim();
    const lines = Array.from(document.querySelectorAll('[role="alert"] a[data-summary-field]'))
      .map((a) => ({field: (a as HTMLElement).dataset.summaryField || '', text: clean(a.textContent || '')}));
    const invalid = Array.from(document.querySelectorAll<HTMLElement>('[aria-invalid="true"]')).map((el) => {
      const describedBy = (el.getAttribute('aria-describedby') || '').trim();
      const errorEl = describedBy ? document.getElementById(describedBy) : null;
      return {
        tag: el.tagName,
        id: el.id || null,
        name: el.getAttribute('name'),
        text: errorEl ? clean(errorEl.textContent || '') : '',
      };
    });
    const orphanControls = invalid.filter((c) => !c.text || !lines.some((l) => l.text === c.text));
    const orphanLines = lines.filter((l) => !invalid.some((c) => c.text === l.text));
    return {lineCount: lines.length, invalidCount: invalid.length, orphanControls, orphanLines,
      lines: lines.map((l) => `${l.field}:${l.text.slice(0, 40)}`)};
  });
}

test.describe('quick mode', () => {
  for (const path of ['/register', '/en/register']) {
    test(`${path}: every line reaches its element, and every invalid control has a line`, async ({page}) => {
      await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
      await page.goto(path, {waitUntil: 'load'});
      await page.getByRole('button', {name: /నా ప్రొఫైల్ సృష్టించండి|Create my profile/}).first().click();
      await expect(summaryLines(page).first()).toBeVisible();

      const {fields, rows} = await forwardCensus(page);
      expect(fields.length).toBeGreaterThanOrEqual(15);
      const missing = rows.filter((r) => r.count !== 1);
      expect(missing, `summary targets not present exactly once: ${JSON.stringify(missing)}`).toEqual([]);
      const dead = rows.filter((r) => !r.ok);
      expect(dead, `summary lines that did not reach their element: ${JSON.stringify(dead)}`).toEqual([]);

      const reverse = await reverseCensus(page);
      expect(reverse.orphanControls, `invalid controls with no summary line: ${JSON.stringify(reverse.orphanControls)}`).toEqual([]);
      expect(reverse.orphanLines, `summary lines with no invalid control: ${JSON.stringify(reverse.orphanLines)}`).toEqual([]);
      expect(reverse.invalidCount, 'one line per invalid control').toBe(reverse.lineCount);
    });
  }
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

  const {fields, rows} = await forwardCensus(page);
  expect(fields).toContain('children');
  const missing = rows.filter((r) => r.count !== 1);
  expect(missing, `summary targets not present exactly once: ${JSON.stringify(missing)}`).toEqual([]);
  const dead = rows.filter((r) => !r.ok);
  expect(dead, `summary lines that did not reach their element: ${JSON.stringify(dead)}`).toEqual([]);

  const reverse = await reverseCensus(page);
  expect(reverse.orphanControls, `invalid controls with no summary line: ${JSON.stringify(reverse.orphanControls)}`).toEqual([]);
  expect(reverse.orphanLines, `summary lines with no invalid control: ${JSON.stringify(reverse.orphanLines)}`).toEqual([]);
});
