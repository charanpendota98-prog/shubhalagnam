import { test, expect } from './fixtures/api-stub-guard';

/**
 * The home hero's editorial copy follows the reader's text-size setting.
 *
 * Measured on main f2c6c45e at 1280: the root font-size doubles from 16px to 32px and the
 * hero block does not move. The MANA VIVAHA caption span stays 9px, its Telugu line 16px,
 * the eyebrow 10px, the lead 14px, the terms 11px and the principles 10px - every one a flat
 * px value in globals.css. Of the 169 visible text runs on / that appear at both settings,
 * 68 were unchanged, so 40 percent of the copy ignored a setting the other 60 percent obeyed.
 *
 * Each test loads the page twice, at the default size and with the browser's font size
 * doubled, and asserts the copy grew. Ratios rather than absolute sizes: the hero has
 * different sizes at 390 and 1280, and the point is that each one follows the setting.
 *
 * The default rendering is pinned at the same time - the caption's 9px and 16px - because a
 * text-size fix that changes what everyone else sees is a redesign, not a fix.
 *
 * The text size is set through CDP: Playwright has no API for the browser's own font size
 * setting, which is the setting this defect was found under.
 */

const COPY: Record<string, string> = {
  "caption span": ".wedding-editorial__caption > span",
  "caption line": ".wedding-editorial__caption em",
  eyebrow: ".wedding-editorial .wedding-eyebrow",
  lead: ".wedding-editorial__lead",
  terms: ".wedding-editorial__terms",
  "brand eyebrow": ".wedding-editorial__brand-eyebrow",
};

async function sizesAt(page: import("@playwright/test").Page, standard: number | null) {
  if (standard !== null) {
    const session = await page.context().newCDPSession(page);
    await session.send("Page.setFontSizes", { fontSizes: { standard, fixed: 26 } });
  }
  await page.goto("/", { waitUntil: "load" });
  await page.waitForTimeout(600);
  return page.evaluate((selectors) => {
    const out: Record<string, number | null> = {};
    for (const [name, selector] of Object.entries(selectors as Record<string, string>)) {
      const element = document.querySelector(selector);
      if (!element) {
        out[name] = null;
        continue;
      }
      // "Renders" means it has a box. A child of a display:none ancestor still reports its
      // own computed display and font size, which is how this test first read a hidden
      // caption as a rendered 16px one at 390.
      const box = element.getBoundingClientRect();
      out[name] = box.width < 1 || box.height < 1 ? null : parseFloat(getComputedStyle(element).fontSize);
    }
    out.root = parseFloat(getComputedStyle(document.documentElement).fontSize);
    out.overflow = document.documentElement.scrollWidth - document.documentElement.clientWidth;
    return out;
  }, COPY);
}

test.describe("the home hero at the browser's 200% text setting", () => {
  test.skip(({ browserName }) => browserName !== "chromium", "the browser font size is set over CDP, which is Chromium only");

  test("1280: the caption and the hero copy grow, and nothing overflows", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    const base = await sizesAt(page, null);
    const doubled = await sizesAt(page, 32);

    // The default rendering must not move: these are the values main ships.
    expect(base["caption span"], `caption span at the default size: ${JSON.stringify(base)}`).toBe(9);
    expect(base["caption line"], `caption line at the default size: ${JSON.stringify(base)}`).toBe(16);

    const detail = JSON.stringify({ base, doubled });
    for (const name of ["caption span", "caption line", "eyebrow", "lead", "terms"]) {
      expect(base[name], `${name} is missing at 1280: ${detail}`).not.toBeNull();
      expect(
        doubled[name]! / base[name]!,
        `${name} did not follow the text-size setting at 1280: ${detail}`,
      ).toBeGreaterThanOrEqual(1.8);
    }
    expect(doubled.overflow, `the hero overflows horizontally at 1280 / 200% text: ${detail}`).toBeLessThanOrEqual(0);
  });

  test("390: the hero copy grows and nothing overflows", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    const base = await sizesAt(page, null);
    const doubled = await sizesAt(page, 32);

    const detail = JSON.stringify({ base, doubled });
    // At 390 the phone composition renders the name and the headline, and keeps the caption,
    // the eyebrow, the lead and the terms out of the box. The name is the copy that has to
    // follow the setting there; the h1 stays on its vw clamp by design.
    expect(base["brand eyebrow"], `the brand eyebrow is not rendered at 390: ${detail}`).not.toBeNull();
    expect(
      doubled["brand eyebrow"]! / base["brand eyebrow"]!,
      `the brand eyebrow did not follow the text-size setting at 390: ${detail}`,
    ).toBeGreaterThanOrEqual(1.8);
    expect(base["caption span"], `the caption renders at 390, which the layout says it should not: ${detail}`).toBeNull();
    expect(doubled.overflow, `the hero overflows horizontally at 390 / 200% text: ${detail}`).toBeLessThanOrEqual(0);
  });
});
