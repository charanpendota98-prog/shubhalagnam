import {test,expect} from '@playwright/test';
import {SUMMARY_FIELD_IDS} from '../src/lib/summary-field-ids.mjs';
import {waitForRegisterReady} from './helpers/register-ready';

/**
 * The summary and the page must agree in BOTH directions, in every step of both modes.
 *
 * Forward: every line the summary renders names an element that exists exactly once and is
 * what focus lands on. This caught six ids in the map that named elements no component
 * rendered (dob, state and password in quick mode; children, work type and salary in the
 * wizard), a wizard full name rendering a React-generated id instead of the map's, and the
 * wizard's own caste, state, district, education, job, phone and password controls.
 *
 * Reverse: every control the page marks aria-invalid has a line, and every line has a
 * control. This is the direction that was missing, and the defect it caught was live: the
 * registration consent and the photo-permission checkbox shared one field key, so an empty
 * submit marked two controls invalid and rendered one line for them - 17 against 16. A map
 * that is complete by its own definition and incomplete by the page's is the same defect one
 * level up.
 *
 * The map is imported from the page's own module: a spec with a private copy of the map
 * agrees with itself and proves nothing.
 */
const summaryLines = (page: import('@playwright/test').Page) =>
  page.locator('[data-summary-field]');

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

/**
 * Every invalid control has exactly one line, and every line has at least one control.
 *
 * THE COUNT IS NOT REDUNDANT WITH THE NAMES. On the build where the registration consent and
 * the photo-permission checkbox shared a field key, orphanControls and orphanLines both came
 * back EMPTY - the permission checkbox's error text equals the registration consent's line
 * text, so the two sets matched by name - and only the count (17 invalid controls against 16
 * lines) exposed the duplicate. Do not simplify this to a set comparison.
 */
async function reverseCensus(page: import('@playwright/test').Page) {
  return page.evaluate(() => {
    const clean = (s: string) => s.replace(/^•\s*/, '').replace(/\s+/g, ' ').trim();
    const lines = Array.from(document.querySelectorAll('[role="alert"] a[data-summary-field]'))
      .map((a) => ({field: (a as HTMLElement).dataset.summaryField || '', text: clean(a.textContent || '')}));
    const invalid = Array.from(document.querySelectorAll<HTMLElement>('[aria-invalid="true"]')).map((el) => {
      // A control can name more than one description, and a gated one does: the prerequisite
      // ("choose the field above first") and then its error. Resolving the whole string as one
      // id silently finds nothing, which is how a control that DOES announce its error came out
      // here as one that announces nothing. Resolve every id and read all of them.
      const describedBy = (el.getAttribute('aria-describedby') || '').trim();
      const text = describedBy
        ? describedBy
            .split(/\s+/)
            .map((id) => document.getElementById(id))
            .filter((node): node is HTMLElement => Boolean(node))
            .map((node) => clean(node.textContent || ''))
            .join(' ')
        : '';
      return {
        tag: el.tagName,
        id: el.id || null,
        name: el.getAttribute('name'),
        text,
      };
    });
    const orphanControls = invalid.filter((c) => !c.text || !lines.some((l) => c.text.includes(l.text)));
    const orphanLines = lines.filter((l) => !invalid.some((c) => c.text.includes(l.text)));
    return {lineCount: lines.length, invalidCount: invalid.length, orphanControls, orphanLines,
      fields: lines.map((l) => l.field)};
  });
}

async function censusStep(page: import('@playwright/test').Page, step: string) {
  const {fields, rows} = await forwardCensus(page);
  const missing = rows.filter((r) => r.count !== 1);
  expect(missing, `${step}: summary targets not present exactly once: ${JSON.stringify(missing)}`).toEqual([]);
  const dead = rows.filter((r) => !r.ok);
  expect(dead, `${step}: summary lines that did not reach their element: ${JSON.stringify(dead)}`).toEqual([]);
  const reverse = await reverseCensus(page);
  expect(reverse.orphanControls, `${step}: invalid controls with no summary line: ${JSON.stringify(reverse.orphanControls)}`).toEqual([]);
  expect(reverse.orphanLines, `${step}: summary lines with no invalid control: ${JSON.stringify(reverse.orphanLines)}`).toEqual([]);
  expect(reverse.invalidCount, `${step}: one line per invalid control`).toBe(reverse.lineCount);
  return {fields, reverse};
}

test.describe('quick mode', () => {
  for (const path of ['/register', '/en/register']) {
    test(`${path}: every line reaches its element, and every invalid control has a line`, async ({page}) => {
      await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
      await page.goto(path, {waitUntil: 'load'});
      await waitForRegisterReady(page);
      await page.getByRole('button', {name: /నా ప్రొఫైల్ సృష్టించండి|Create my profile/}).first().click();
      await expect(summaryLines(page).first()).toBeVisible();
      const {fields} = await censusStep(page, `quick ${path}`);
      expect(fields.length).toBeGreaterThanOrEqual(15);
    });
  }
});

test('wizard step 1: the conditional fields are reachable too', async ({page}) => {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto('/register', {waitUntil: 'load'});
  await waitForRegisterReady(page);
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
  const {fields} = await censusStep(page, 'wizard step 1');
  expect(fields).toContain('children');
});

/**
 * The rest of the wizard, one step at a time, because "it is the same shape as the one that
 * works" produced three defects on this page in one night: the naming convention, the hidden
 * file input, and the shared photo_consent key. Steps 3 and 5 are the ones nobody had opened:
 * work type, education, job title and salary live in 3, the photo and the consent in 5.
 */
test('wizard steps 2 to 5: each step is one line per invalid control', async ({page}) => {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto('/register', {waitUntil: 'load'});
  await waitForRegisterReady(page);
  await page.getByRole('button', {name: /5-దశల పూర్తి నమోదు|5-step detailed/}).first().click();
  const next = () => page.getByRole('button', {name: /ముందుకు|Next/}).first();

  // step 1
  await page.getByRole('button', {name: 'నా కోసం', exact: true}).click();
  await page.getByRole('button', {name: 'వరుడు', exact: true}).click();
  await page.locator('form#register-form input[type="text"]').first().fill('పరీక్ష పేరు');
  await page.locator('select[name="dob-day"]').selectOption('1');
  await page.locator('select[name="dob-month"]').selectOption('6');
  await page.locator('select[name="dob-year"]').selectOption('1995');
  await page.locator('select[name="height"]').selectOption({index: 1});
  await page.locator('select[name="marital-status"]').selectOption({index: 1});
  await page.locator('#full-religion').selectOption({index: 1});
  await next().click();

  // step 2 empty
  await next().click();
  await expect(summaryLines(page).first()).toBeVisible();
  const step2 = await censusStep(page, 'wizard step 2');
  expect(step2.fields).toContain('caste');
  // The popup is a listbox with role="option" rows (#1019); a button query waits forever.
  // Drive it the way register-picker-listbox.spec.ts does, and assert the list really opened so
  // a missing popup fails here rather than timing out somewhere downstream.
  await page.locator('#reg-field-caste').click();
  await expect(page.getByRole('listbox')).toHaveCount(1);
  await page.getByRole('option').first().click();
  await expect(page.getByRole('listbox')).toHaveCount(0);
  await next().click();

  // step 3 empty: the four fields that had no element and no invalid state at all
  await next().click();
  await expect(summaryLines(page).first()).toBeVisible();
  const step3 = await censusStep(page, 'wizard step 3');
  expect(step3.fields).toEqual(expect.arrayContaining(['work_type', 'education', 'job', 'salary']));
  await page.locator('select[name="work-sector"]').selectOption({index: 1});
  await page.locator('select[name="education-full"]').selectOption({index: 1});
  await page.locator('#reg-field-job').fill('ఇంజనీర్');
  await page.locator('select[name="income"]').selectOption({index: 1});
  await next().click();

  // step 4 empty
  await next().click();
  await expect(summaryLines(page).first()).toBeVisible();
  const step4 = await censusStep(page, 'wizard step 4');
  expect(step4.fields).toEqual(expect.arrayContaining(['state', 'district', 'phone', 'password']));
  await page.locator('select[name="state-full"]').selectOption('TS');
  await page.locator('#reg-field-district').click();
  await expect(page.getByRole('listbox')).toHaveCount(1);
  await page.getByRole('option').first().click();
  await expect(page.getByRole('listbox')).toHaveCount(0);
  await page.locator('#reg-field-phone').fill('9876543210');
  await page.locator('#new-password').fill('TestPass1234');
  await next().click();

  // step 5: submit empty. No photo attached, so the photo-permission checkbox is not asked.
  await page.getByRole('button', {name: /నమోదు పూర్తి చేయండి|Complete registration/}).first().click();
  await expect(summaryLines(page).first()).toBeVisible();
  const step5 = await censusStep(page, 'wizard step 5');
  expect(step5.fields).toEqual(expect.arrayContaining(['photo', 'consent']));
});
