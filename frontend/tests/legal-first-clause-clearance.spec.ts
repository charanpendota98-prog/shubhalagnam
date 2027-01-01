import { test, expect } from './fixtures/api-stub-guard';
import { localeHref } from "./locale-href";

/**
 * Clause one of every legal page clears the phone's tab bar, in both languages.
 *
 * Measured on live f390e39e at 390x844, default text, scrollY 0: the tab bar's top edge sat
 * at 779 on all six routes, and clause one's first policy line began at 768.5 on /privacy,
 * 789.3 on /en/privacy and 817.9 on /en/refund - so on three of six the first line a reader
 * came for was under the bar, the worst of them wholly behind it. The remaining three passed
 * by 79.5, 196.75 and 284.7. A payment-gateway reviewer reads exactly these pages first, and
 * the same build reported the contents index open on two routes and collapsed on four, which
 * is what moved the tallest of them down.
 *
 * What this asserts, per route and language, all in one measurement so the clearance is
 * arithmetic rather than a verdict:
 *   - the tab bar's top edge,
 *   - clause one's heading box,
 *   - the first painted line of clause one's first item,
 *   - the contents index's default state and height.
 * The clearance is the gap between that line's bottom and the bar's top edge, and it has to
 * be a real gap (MIN_CLEARANCE), not the hairline a 4px pass leaves.
 *
 * The index default is asserted as ONE state shared by all six routes at a given width,
 * because "same page type, same build, three different states" is the defect: a route that
 * differs has to differ for a reason written down in LegalSectionIndex, and today the only
 * such reason is width (collapsed below 640, open from 640 up).
 */
const ROUTES = ["/terms", "/privacy", "/refund"] as const;
const LANGS = ["te", "en"] as const;

/** Pixels of daylight required between the first line and the bar. A 1px pass is not a pass. */
const MIN_CLEARANCE = 12;

/** The bar's own height is ~65px; a collapsed index is one summary row, not half a screen. */
const COLLAPSED_INDEX_MAX = 120;

type Frame = {
  route: string;
  lang: string;
  barTop: number | null;
  headingTop: number | null;
  headingBottom: number | null;
  lineTop: number | null;
  lineBottom: number | null;
  clearance: number | null;
  indexOpen: boolean | null;
  indexHeight: number | null;
};

async function measure(page: import("@playwright/test").Page, route: string, lang: string) {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/api/**", (r) => r.fulfill({ json: { success: true } }));
  await page.goto(localeHref(route, lang));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(400);
  return page.evaluate(({ route, lang }): Frame => {
    // The tab bar is the fixed nav nearest the bottom edge; a fixed header would also
    // match "position: fixed", so pick by bottom edge rather than by document order.
    const fixedNavs = [...document.querySelectorAll("nav")].filter(
      (e) => getComputedStyle(e).position === "fixed",
    ) as HTMLElement[];
    const bar = fixedNavs.sort(
      (a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom,
    )[0];
    const index = document.querySelector("details[data-legal-index]") as HTMLDetailsElement | null;
    const section = document.querySelector("[data-legal-section]") as HTMLElement | null;
    const heading = section?.querySelector("h2") as HTMLElement | null;
    const firstItem = section?.querySelector("li") as HTMLElement | null;

    // The first PAINTED line of the first item: a Range over its first non-blank text
    // node gives the glyph box of line one, which is what a reader sees or does not.
    let line: DOMRect | null = null;
    if (firstItem) {
      const walker = document.createTreeWalker(firstItem, NodeFilter.SHOW_TEXT);
      let node = walker.nextNode();
      while (node && !(node.textContent || "").trim()) node = walker.nextNode();
      if (node) {
        const range = document.createRange();
        range.selectNodeContents(node);
        const rects = [...range.getClientRects()].filter((r) => r.width > 0 && r.height > 0);
        line = rects[0] ?? null;
      }
    }

    const barRect = bar?.getBoundingClientRect();
    const headingRect = heading?.getBoundingClientRect();
    return {
      route,
      lang,
      barTop: barRect ? Math.round(barRect.top * 100) / 100 : null,
      headingTop: headingRect ? Math.round(headingRect.top * 100) / 100 : null,
      headingBottom: headingRect ? Math.round(headingRect.bottom * 100) / 100 : null,
      lineTop: line ? Math.round(line.top * 100) / 100 : null,
      lineBottom: line ? Math.round(line.bottom * 100) / 100 : null,
      clearance:
        line && barRect ? Math.round((barRect.top - line.bottom) * 100) / 100 : null,
      indexOpen: index ? index.open : null,
      indexHeight: index ? Math.round(index.getBoundingClientRect().height) : null,
    };
  }, { route, lang });
}

for (const lang of LANGS) {
  for (const route of ROUTES) {
    test(`clause one clears the tab bar at 390 ${lang} ${route}`, async ({ page }) => {
      const f = await measure(page, route, lang);
      console.log(
        `MEASURED ${lang} ${route}: bar top ${f.barTop}, heading ${f.headingTop}-${f.headingBottom}, ` +
          `first line ${f.lineTop}-${f.lineBottom}, clearance ${f.clearance}, ` +
          `index ${f.indexOpen ? "open" : "collapsed"} ${f.indexHeight}px`,
      );

      expect(f.barTop, `the tab bar is painted at 390 on ${lang} ${route}`).not.toBeNull();
      expect(f.headingBottom, `clause one has a heading on ${lang} ${route}`).not.toBeNull();
      expect(f.lineBottom, `clause one has a first line on ${lang} ${route}`).not.toBeNull();

      // The heading itself has to be whole, not just the line under it.
      expect(
        f.headingBottom as number,
        `${lang} ${route}: clause one's heading runs under the bar`,
      ).toBeLessThanOrEqual(f.barTop as number);
      // And the first line has to clear it by real daylight, not a hairline.
      expect(
        f.clearance as number,
        `${lang} ${route}: clause one's first line clears the bar by ${f.clearance}px, needs ${MIN_CLEARANCE}px`,
      ).toBeGreaterThanOrEqual(MIN_CLEARANCE);
    });
  }
}

/**
 * One default state per width, shared by all six routes.
 *
 * Asserted as a comparison rather than six literals: the point is that the six agree, and
 * that the agreement is the documented width rule (collapsed on a phone, open on a laptop).
 */
test("the contents index has one default state on all six legal routes at 390", async ({ page }) => {
  const states: Array<{ route: string; lang: string; open: boolean | null; height: number | null }> = [];
  for (const lang of LANGS) {
    for (const route of ROUTES) {
      const f = await measure(page, route, lang);
      states.push({ route, lang, open: f.indexOpen, height: f.indexHeight });
    }
  }
  console.log(`MEASURED index states at 390: ${JSON.stringify(states)}`);
  for (const s of states) {
    expect(s.open, `${s.lang} ${s.route}: the index is present`).not.toBeNull();
    expect(s.open, `${s.lang} ${s.route}: the index is collapsed on a phone`).toBe(false);
    expect(
      s.height as number,
      `${s.lang} ${s.route}: a collapsed index is one row, not half the screen`,
    ).toBeLessThan(COLLAPSED_INDEX_MAX);
  }
  const heights = new Set(states.map((s) => s.height));
  expect(heights.size, "every route collapses to the same one-row index").toBe(1);
});

test("the contents index has one default state on all six legal routes at 1280", async ({ page }) => {
  const states: Array<{ route: string; lang: string; open: boolean | null }> = [];
  for (const lang of LANGS) {
    for (const route of ROUTES) {
      await page.setViewportSize({ width: 1280, height: 900 });
      await page.route("**/api/**", (r) => r.fulfill({ json: { success: true } }));
      await page.goto(localeHref(route, lang));
      await page.evaluate(() => document.fonts.ready);
      const open = await page.evaluate(() => {
        const d = document.querySelector("details[data-legal-index]") as HTMLDetailsElement | null;
        return d ? d.open : null;
      });
      states.push({ route, lang, open });
    }
  }
  console.log(`MEASURED index states at 1280: ${JSON.stringify(states)}`);
  for (const s of states) {
    expect(s.open, `${s.lang} ${s.route}: the index is open on a laptop`).toBe(true);
  }
});
