import { test, expect, type Page } from './fixtures/api-stub-guard';

/**
 * The home search card's two pickers at 200% text.
 *
 * WHAT THE DEFECT IS, measured on live 7c789abd at 160 CSS px with deviceScaleFactor 2
 * (WCAG 1.4.4 text resize, not a root font-size bump): the community and district
 * pickers are 96px wide and their value is a span carrying
 * `white-space:nowrap; overflow:hidden; text-overflow:ellipsis` (globals.css:3953).
 * "All communities" loses 82px of itself, "All districts" 40px, Telugu
 * "అన్ని సమాజాలు" (all communities) 45px and "అన్ని జిల్లాలు" (all districts) 22px.
 * So at that size a reader cannot see which community or district the search is set to.
 *
 * WHAT IS NOT THE DEFECT, because a first pass of mine named the wrong element: the
 * quick-filter chips in the same card ("Housewife", "Second Marriage", "Munnuru Kapu").
 * All fifteen per locale report scrollWidth === clientWidth at that size; they wrap and
 * grow as they should. The chips are asserted here too, so a future change that breaks
 * them fails this file rather than going unnoticed while the pickers stay fixed.
 *
 * THE FIX THIS PINS: in the single-column layout the picker's value wraps
 * (white-space:normal, overflow-wrap:anywhere) instead of being truncated. Nothing is
 * enlarged, shrunk or restyled; the box grows because the text needs two lines. Desktop
 * keeps the ellipsis, which is why the 390 normal-text case below also asserts the
 * picker still fits on one line at its normal size.
 *
 * TELUGU FIRST, because its words are longer and English passing proves the weaker case.
 *
 * WHY THIS IS ASSERTABLE AT ALL: the four losses came back identical when the same
 * measurement was repeated on a different build and again with no cache-buster - 82 and
 * 40 in English, 45 and 22 in Telugu, to the pixel. A defect that reproduces to the pixel
 * is the only kind worth a test; one that varies run to run needs a different instrument,
 * not a tighter threshold.
 */

const HOME = ["/", "/en/"] as const;

async function pickers(page: Page) {
  return page.evaluate(() => {
    const norm = (s: string | null) => (s || "").replace(/\s+/g, " ").trim();
    return [...document.querySelectorAll(".home-search-card__picker")].map((el) => {
      const span = el.querySelector("span") as HTMLElement | null;
      const r = el.getBoundingClientRect();
      return {
        value: norm(span ? span.textContent : el.textContent),
        boxW: Math.round(r.width),
        boxH: Math.round(r.height),
        lost: span ? span.scrollWidth - span.clientWidth : -1,
        lines: span ? Math.round(span.getBoundingClientRect().height / parseFloat(getComputedStyle(span).lineHeight || "18")) : 0,
      };
    });
  });
}

test.describe("home search pickers survive 200% text", () => {
  for (const route of HOME) {
    test(`the picker value is fully readable at 200% text: ${route}`, async ({ browser }) => {
      const ctx = await browser.newContext({ viewport: { width: 160, height: 844 }, deviceScaleFactor: 2 });
      const page = await ctx.newPage();
      await page.goto(route, { waitUntil: "load" });
      const card = page.locator(".home-search-card__picker").first();
      await expect(card).toBeVisible({ timeout: 20000 });

      const rows = await pickers(page);
      expect(rows.length, "the card carries both pickers").toBeGreaterThanOrEqual(2);

      for (const row of rows) {
        /* scrollWidth > clientWidth on a hidden-overflow span is exactly "the label is
           cut off". At most 2px of slack for sub-pixel rounding. */
        expect(row.lost, `${route}: "${row.value}" is not truncated (lost ${row.lost}px in a ${row.boxW}px box)`).toBeLessThanOrEqual(2);
        expect(row.boxH, `${route}: "${row.value}" keeps a 44px touch target`).toBeGreaterThanOrEqual(44);
      }

      /* The chips in the same card were never the defect; keep them that way. */
      const chips = await page.evaluate(() => {
        const norm = (s: string | null) => (s || "").replace(/\s+/g, " ").trim();
        return [...document.querySelectorAll(".home-search-card__chips button")].map((el) => ({
          t: norm(el.textContent),
          lost: el.scrollWidth - el.clientWidth,
        }));
      });
      expect(chips.length, "the chips render").toBeGreaterThan(0);
      for (const chip of chips) expect(chip.lost, `${route}: chip "${chip.t}" is not clipped`).toBeLessThanOrEqual(2);

      await ctx.close();
    });

    test(`the picker still fits on one line at normal text: ${route}`, async ({ page }) => {
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(route, { waitUntil: "load" });
      await expect(page.locator(".home-search-card__picker").first()).toBeVisible({ timeout: 20000 });

      const rows = await pickers(page);
      for (const row of rows) {
        expect(row.lost, `${route}: "${row.value}" fits at normal text`).toBeLessThanOrEqual(2);
        /* One line: a two-line value here would mean the wrap escaped the narrow layout. */
        expect(row.boxH, `${route}: "${row.value}" stays a single-line 44px control`).toBeLessThanOrEqual(56);
      }
    });
  }
});
