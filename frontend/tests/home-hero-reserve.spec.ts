import { test, expect } from "@playwright/test";

/**
 * The home hero reserves its settled height, in both locales.
 *
 * The reserve exists because the section is content-sized and grows while the parser is
 * still adding children: at 1280 it is 36, 596 or 655px tall at the first painted frame
 * and 1190px once the search card and the intro column exist. The static guard
 * (scripts/home-hero-reserve.test.mjs) pins the number in the stylesheet; this spec
 * measures it in a browser, because a copy edit that makes the page taller than the
 * reserve would put the shift back without touching the rule.
 *
 * Both locales are asserted on purpose: the English copy is taller than the Telugu copy
 * at every measured width, so a guard that only checked the locale someone happened to
 * measure first would pass while English shifted.
 */
const ROUTES = [
  { path: "/", label: "telugu" },
  { path: "/en", label: "english" },
];

const RESERVED = 1220;

for (const route of ROUTES) {
  for (const width of [1280, 1440]) {
    test(`home section keeps its reserved height at ${width} (${route.label})`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(route.path, { waitUntil: "load" });
      // The card and the intro column are the last content in; wait for the card.
      await page.waitForSelector('[class*="home-search-card"]', { timeout: 15000 });
      const height = await page.evaluate(() => {
        const section = document.querySelector("section.wedding-editorial");
        return section ? Math.round(section.getBoundingClientRect().height) : null;
      });
      expect(height, "the section is present").not.toBeNull();
      // Never shorter than the reserve: shorter means content outgrew it and the page
      // will shift on a cold load. Taller is allowed only within a few pixels of the
      // reserve, which is how a copy edit announces itself.
      expect(height as number).toBeGreaterThanOrEqual(RESERVED);
      expect(height as number).toBeLessThanOrEqual(RESERVED + 24);
    });
  }
}
