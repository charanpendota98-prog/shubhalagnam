import { test, expect } from './fixtures/api-stub-guard';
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

/**
 * The phone first screen ends at the tab bar, not under it.
 *
 * At 390x844 the search card's age selects sat at y784-828 under a bar at 779-844, and at
 * 375x667 the bride/groom toggle sat at y605-649 under a bar at 602-667: elementFromPoint at
 * each control centre returned the bar. The card is 914px tall at 390, so it cannot share a
 * first screen with a hero at all - the intro now fills the screen above the bar and the card
 * starts at the fold.
 *
 * The one number that makes that work is the faith band's height, and it is measured by the
 * component rather than written into the CSS, because a hardcoded band height is right until
 * the band changes and then puts the card back under the bar. These assertions hold the two
 * halves together: the published value is the band's own height, the band ends above the bar,
 * and no control centre in the first screen resolves to the bar.
 */
for (const lang of ["te", "en"]) {
  test(`the phone first screen ends at the tab bar ${lang}`, async ({ page }) => {
    for (const [width, height] of [[390, 844], [375, 667]] as const) {
      await page.setViewportSize({ width, height });
      await page.route("**/api/**", (r) => r.fulfill({ json: { success: true } }));
      await page.goto(localeHref("/", lang));
      await page.waitForTimeout(1500);
      const m = await page.evaluate(() => {
        const nav = [...document.querySelectorAll("nav")].filter(
          (e) => getComputedStyle(e).position === "fixed",
        )[0] as HTMLElement | undefined;
        // The band is a direct child of the hero, or a child of the first-screen box the
        // phone layout wraps it in. Both are the same band; a direct-child-only selector
        // returns null on the wrapped one and used to read as "the band is 0px tall".
        const band = document.querySelector(
          ".wedding-editorial--cinema > .faith-band--phones, .wedding-editorial--cinema > .wedding-first-screen > .faith-band--phones",
        ) as HTMLElement | null;
        const covered: string[] = [];
        for (const el of document.querySelectorAll("main select, main button, main a")) {
          const r = el.getBoundingClientRect();
          if (r.width < 2 || r.height < 2) continue;
          const cy = Math.round(r.top + r.height / 2);
          const cx = Math.round(r.left + r.width / 2);
          if (cy < 0 || cy > innerHeight || cx < 0 || cx > innerWidth) continue;
          const at = document.elementFromPoint(cx, cy);
          if (at && at.closest("nav") && !el.contains(at)) {
            covered.push((el.getAttribute("aria-label") || el.textContent || "").trim().slice(0, 24));
          }
        }
        const br = band?.getBoundingClientRect();
        return {
          navTop: nav ? Math.round(nav.getBoundingClientRect().top) : null,
          bandBottom: br ? Math.round(br.bottom) : null,
          bandHeight: br ? Math.round(br.height) : null,
          published: getComputedStyle(document.documentElement)
            .getPropertyValue("--hero-photo-h")
            .trim(),
          covered,
        };
      });
      expect(m.navTop, `the tab bar is painted at ${width}x${height}`).not.toBeNull();
      expect(m.published, `the band publishes its height at ${width}x${height}`).toMatch(/^\d+px$/);
      // A missing element is named as missing. Coercing it to 0 made a stale selector read
      // as a layout regression, which sent the next reader to the CSS instead of the query.
      expect(m.bandHeight, `the band was found at ${width}x${height}`).not.toBeNull();
      expect(
        Math.abs(parseFloat(m.published) - (m.bandHeight as number)),
        `the published height is the band's own height at ${width}x${height}`,
      ).toBeLessThanOrEqual(1);
      expect(m.bandBottom, `the band has a box at ${width}x${height}`).not.toBeNull();
      expect(
        m.bandBottom,
        `the band ends above the bar at ${width}x${height}`,
      ).toBeLessThanOrEqual(m.navTop as number);
      expect(m.covered, `no control centre hits the bar at ${width}x${height}`).toEqual([]);
      console.log(
        `MEASURED ${lang} ${width}x${height}: bar top ${m.navTop}, band bottom ${m.bandBottom}, band ${m.published}`,
      );
    }
  });
}
