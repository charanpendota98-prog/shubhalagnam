import { test, expect } from "@playwright/test";
import { localeHref } from "./locale-href";

/**
 * The home hero section holds its settled height from 1280 up.
 *
 * It is a content-sized grid, so on a cold load it grows as its children parse: measured on
 * live 22 December 2026 at 1280, SECTION.wedding-editorial sat at 655 and settled at 1190,
 * a 535px growth that scored as CLS. Pinning min-height removes the hero from every
 * layout-shift entry (median 0.0733 -> 0.0479 over 8 cold runs at 1.6 Mbps / 4x CPU, and
 * IMG.hero-bd__media and DIV.hero-bd__glow gone from all eight).
 *
 * The reserve is 1200 and both locales settle below it - Telugu 1190, English 1197 - so a
 * guard that pinned one locale would pass while the other was off by seven pixels. Both are
 * asserted here, and the section must be exactly the reserve, because a taller section means
 * the content outgrew it and the reserve has stopped doing its job.
 *
 * Below 1280 nothing changes: at 1024 the section settles at 1138 and a reserve there would
 * leave a visible gap. That is asserted too, so a later edit cannot quietly make it global.
 */
for (const lang of ["te", "en"]) {
  test(`home hero holds its settled height at 1280 ${lang}`, async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.route("**/api/**", (r) => r.fulfill({ json: { success: true } }));
    await page.goto(localeHref("/", lang));
    const hero = page.locator("section.wedding-editorial").first();
    await expect(hero).toHaveCount(1);
    await page.waitForTimeout(1500);
    const height = await hero.evaluate((el) => el.getBoundingClientRect().height);
    expect(height, "the hero is at least the reserve").toBeGreaterThanOrEqual(1200 - 0.5);
    expect(height, "the hero is exactly the reserve, not taller than it").toBeLessThanOrEqual(1201.5);
    console.log(`MEASURED hero height ${lang} 1280: ${Math.round(height * 10) / 10}`);
  });

  test(`home hero is not reserved at 1024 ${lang}`, async ({ page }) => {
    await page.setViewportSize({ width: 1024, height: 800 });
    await page.route("**/api/**", (r) => r.fulfill({ json: { success: true } }));
    await page.goto(localeHref("/", lang));
    const hero = page.locator("section.wedding-editorial").first();
    await expect(hero).toHaveCount(1);
    await page.waitForTimeout(1500);
    const height = await hero.evaluate((el) => el.getBoundingClientRect().height);
    expect(height, "the reserve does not apply below 1280").toBeLessThan(1200);
    console.log(`MEASURED hero height ${lang} 1024: ${Math.round(height * 10) / 10}`);
  });
}
