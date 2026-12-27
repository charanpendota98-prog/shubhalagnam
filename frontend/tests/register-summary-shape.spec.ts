import {test,expect,type Page} from '@playwright/test';
import {registerNameField} from './helpers/register-fields';

/**
 * The summary must follow the FIELDS, not the moment it was first drawn.
 *
 * On live d0dce131, in a clean profile: submit the blank Quick form (sixteen lines), switch to
 * full registration, click Resume on the draft that was just created. The page lands on Step 5
 * with the preview populated and the same sixteen lines are still above it, while a fresh
 * validation on that page finds six. The summary is what tells a member what is left; sixteen
 * when six are missing is the difference between finishable and hopeless.
 *
 * WHY THIS ASSERTS A RELATION AND NOT A NUMBER: a spec that pinned "16" would have passed on
 * the broken build and would keep passing after the next field is added. What must hold is
 * that the summary agrees with the page after the form changes shape, and that filling a
 * field moves it - so every number here is read from the page or derived from one.
 */
const summaryAlert = (page: Page) => page.getByRole('alert').filter({has: page.locator('[data-summary-field]')});

const namedFields = (page: Page) =>
  page.evaluate(() =>
    Array.from(document.querySelectorAll('[role="alert"] a[data-summary-field]')).map((a) =>
      a.getAttribute('data-summary-field'),
    ),
  );

const invalidCount = (page: Page) =>
  page.evaluate(() => document.querySelectorAll('[aria-invalid="true"]').length);

async function openWithAlert(page: Page) {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.setViewportSize({width: 1280, height: 960});
  await page.goto('/en/register', {waitUntil: 'load'});
  await page.getByRole('button', {name: /Create my profile/}).first().click();
  const alert = summaryAlert(page);
  await expect(alert).toBeVisible();
  return alert;
}

test('the summary follows the fields when the form changes shape', async ({page}) => {
  const alert = await openWithAlert(page);
  const before = await namedFields(page);
  expect(before.length, 'precondition: the blank quick form names something').toBeGreaterThan(0);

  // The sequence the verifier walked: switch to full registration, then resume the draft.
  await page.getByRole('button', {name: /5-step full registration/}).first().click();
  const resume = page.getByRole('button', {name: /^Resume$/}).first();
  await expect(resume).toBeVisible();
  await resume.click();

  // 1. THE RELATION: whatever the summary now says must be what the page now says.
  const afterShape = await namedFields(page);
  const invalid = await invalidCount(page);
  await expect(alert.locator('a[data-summary-field]')).toHaveCount(invalid);
  expect(afterShape.length, 'the summary must agree with the fields present after the mode switch').toBe(invalid);

  // 2. IT MOVES WITH THE FIELDS, which a fixture-pinned count can never show: fill one named
  //    field, change the shape again, and exactly that line must be gone.
  const target = afterShape[0];
  expect(target, 'precondition: the summary names a field to fix').toBeTruthy();
  if (target === 'full_name') {
    await page.getByLabel(registerNameField('en')).fill('Synthetic Shape Test');
  } else if (target === 'phone') {
    await page.getByLabel(/Phone|Mobile number/).first().fill('9000000001');
  } else {
    // No generic filler for this field: skip the decrement rather than assert something the
    // test did not create. The relation above still holds, and the named field is reported.
    test.info().annotations.push({type: 'skipped-decrement', description: String(target)});
    return;
  }
  await page.getByRole('button', {name: /5-step full registration/}).first().click();
  const afterFill = await namedFields(page);
  expect(afterFill, `the summary still names ${target} after it was filled`).not.toContain(target);
  expect(afterFill.length, 'filling one named field must remove exactly one line').toBe(afterShape.length - 1);
});
