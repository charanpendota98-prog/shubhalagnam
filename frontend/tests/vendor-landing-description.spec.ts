import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';

/**
 * One description per vendor route.
 *
 * The route's own layout supplies a description. The language provider used to add a
 * second one after hydration for any /vendors/<id>, which is the duplicate the caste
 * routes had: two nodes, identical intent, one of them written by the wrong writer.
 * This counts them once after the page settles, in both locales, so the duplicate
 * cannot come back unnoticed. A retrying count would pass on its first poll, before
 * the hydration write lands, so the count is deliberately a single read after 2 s.
 */
for (const lang of ['en', 'te']) {
  test(`vendor landing has exactly one description meta ${lang}`, async ({page}) => {
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.route('**/api/**', (r) => r.fulfill({json: {success: true, items: [], links: []}}));
    await page.goto(localeHref('/vendors/zz-description-probe', lang));
    await expect(page.locator('h1')).toBeVisible();
    await page.waitForTimeout(2000);
    const descriptions = await page.locator('meta[name="description"]').evaluateAll(
      (ns) => ns.map((n) => n.getAttribute('content') || ''),
    );
    expect(descriptions.length, 'exactly one description meta after the page settles').toBe(1);
    expect(descriptions[0]).toMatch(/vendor|విక్రేత|వివాహ సేవ/i);
    expect(errors).toEqual([]);
  });
}
