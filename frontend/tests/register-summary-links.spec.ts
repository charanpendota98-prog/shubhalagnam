import {test,expect} from '@playwright/test';

/**
 * The validation summary must be a way in, not a wall.
 *
 * Measured on live 5d9cb96f at 390: an empty submit marks fifteen fields aria-invalid and
 * renders a role="alert" summary 698px tall in an 844px viewport (837px at 320, 956px at
 * 200% text), with the first field needing attention at y=1062 after the scroll. The alert
 * took focus on submit, which is right, and then offered nothing: its items were bullet
 * characters in one run of text, with zero anchors, buttons, list items or fragments. A
 * keyboard user who landed on the alert could only tab the whole form.
 *
 * The fix makes every line an anchor to its field's id whose activation moves focus to the
 * control. This spec is the rendered proof: a fake document proves the helper, and only a
 * real page proves the page.
 */
const SUMMARY_HEADING = /దయచేసి క్రింది వివరాలు సరిచూసుకోండి|Please review the following details/;
const EXPECTED_INVALID = 15;

async function submitEmpty(page: import('@playwright/test').Page, path: string) {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto(path, {waitUntil: 'load'});
  await page.getByRole('button', {name: /నా ప్రొఫైల్ సృష్టించండి|Create my profile/}).first().click();
  const alert = page.getByRole('alert').filter({hasText: SUMMARY_HEADING});
  await expect(alert).toBeVisible();
  return alert;
}

for (const [path, locale] of [['/register', 'te'], ['/en/register', 'en']] as const) {
  test(`${locale}: every invalid field has a summary link, and the counts are the same`, async ({page}) => {
    const alert = await submitEmpty(page, path);

    const counts = await page.evaluate(() => ({
      invalid: document.querySelectorAll('[aria-invalid="true"]').length,
      links: Array.from(document.querySelectorAll('[role="alert"] a[data-summary-field]')).length,
    }));
    // Fifteen is the measured number for an empty submit, not "more than zero": a summary
    // that silently drops lines would otherwise pass.
    expect(counts.invalid).toBe(EXPECTED_INVALID);
    expect(counts.links).toBe(EXPECTED_INVALID);
    expect(counts.links).toBe(counts.invalid);
    await expect(alert.locator('a[data-summary-field]')).toHaveCount(EXPECTED_INVALID);
  });

  test(`${locale}: activating a summary link moves focus to that field's control`, async ({page}) => {
    const alert = await submitEmpty(page, path);
    const first = alert.locator('a[data-summary-field]').first();
    const field = await first.getAttribute('data-summary-field');
    expect(field).toBeTruthy();

    await first.click();

    // Identity, not position: the focused element must be the control that this line's
    // own error text describes, i.e. the field the line names.
    const moved = await page.evaluate((wanted) => {
      const active = document.activeElement as HTMLElement | null;
      if (!active) return {ok: false, why: 'nothing focused'};
      const describedBy = (active.getAttribute('aria-describedby') || '').trim();
      const errorEl = describedBy ? document.getElementById(describedBy) : null;
      const summaryLink = document.querySelector(`[role="alert"] a[data-summary-field="${wanted}"]`);
      return {
        ok: Boolean(errorEl) && Boolean(summaryLink) && (summaryLink!.textContent || '').includes((errorEl!.textContent || '').trim()),
        focusedId: active.id || null,
        describedBy,
        activeTag: active.tagName,
      };
    }, field);
    expect(moved.ok, JSON.stringify(moved)).toBe(true);
    expect(moved.focusedId).not.toBeNull();
  });

  test(`${locale}: one Tab from the focused alert reaches the first summary link`, async ({page}) => {
    await submitEmpty(page, path);
    // The page focuses the alert on submit; that is the position a keyboard user is in.
    await expect.poll(async () => page.evaluate(() => (document.activeElement as HTMLElement | null)?.getAttribute('role'))).toBe('alert');
    await page.keyboard.press('Tab');
    const landed = await page.evaluate(() => {
      const active = document.activeElement as HTMLElement | null;
      if (!active) return {inAlert: false};
      const alert = active.closest('[role="alert"]');
      const links = Array.from(document.querySelectorAll('[role="alert"] a[data-summary-field]'));
      return {inAlert: Boolean(alert), isFirstLink: active === links[0], text: (active.textContent || '').trim().slice(0, 40)};
    });
    expect(landed.inAlert, JSON.stringify(landed)).toBe(true);
    expect(landed.isFirstLink, JSON.stringify(landed)).toBe(true);
  });

  test(`${locale}: the summary line and the field's own error are the same string`, async ({page}) => {
    const alert = await submitEmpty(page, path);
    const pairs = await page.evaluate(() => {
      return Array.from(document.querySelectorAll<HTMLAnchorElement>('[role="alert"] a[data-summary-field]')).map((link) => {
        const field = link.getAttribute('data-summary-field') || '';
        const line = (link.textContent || '').replace(/^•\s*/, '').trim();
        const invalid = Array.from(document.querySelectorAll<HTMLElement>('[aria-invalid="true"]'));
        const control = invalid.find((el) => {
          const id = (el.getAttribute('aria-describedby') || '').trim();
          const errorEl = id ? document.getElementById(id) : null;
          return errorEl ? (errorEl.textContent || '').trim() === line : false;
        });
        return {field, line, matched: Boolean(control)};
      });
    });
    expect(pairs.length).toBe(EXPECTED_INVALID);
    const unmatched = pairs.filter((p) => !p.matched);
    // Drift is impossible only if the line IS the field's own error text; a second wording
    // that happens to read the same would pass today and fail the first time one is edited.
    expect(unmatched, `summary lines with no matching field error: ${JSON.stringify(unmatched, null, 2)}`).toEqual([]);
  });
}
