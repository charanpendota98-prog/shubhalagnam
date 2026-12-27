import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';

/**
 * The home page's first heading has to clear the sticky header.
 *
 * The header is sticky and its height is not a constant: 65px at default text on a
 * phone, 129px at 200% text on a 320 phone. The page reserves that height correctly
 * - the intro box starts exactly at the header's bottom, measured 129.0 against
 * 129.0 - and then the heading escapes it: the intro is a centred flex column whose
 * box is 50px tall at 320 with 200% text (26px + 24px of padding and no content
 * height), so a heading that is 81px tall in Telugu and 312.8px in English
 * overflows equally in both directions. Measured on c55a3ade: the Telugu h1 starts
 * 22.5px above the header's bottom and the English h1 starts 137.4px above it,
 * which puts the first line of the Telugu heading and most of the English one
 * behind the header.
 *
 * That is why the assertion is on the heading and not on the container: the
 * container is already below the header, so asserting the container passes on every
 * build including the broken one. A guard has to name the element a reader reads.
 *
 * 320 and 390, default and 200%, both locales: the defect is invisible at default
 * text on a phone, which is why it survived.
 */

/** The reader's text size, emulated the way the browser setting does it.
 *
 * This is CDP Page.setFontSizes - the default font size a reader changes in their
 * browser or their phone - and NOT an inline html { font-size: 32px }. Both double
 * rem and they do not produce the same page: measured on c55a3ade at 320, the
 * inline-root method keeps the intro's content height so the heading sits inside it
 * and this guard passes on the broken build, while the browser-font method
 * collapses the intro's box to 50px (26px top padding, 24px bottom padding, zero
 * content) and the heading overflows it. A spec that can be run two ways will
 * eventually be run the convenient way, so this one has a single method: the
 * faithful one. */
const setBrowserFont = async (page: import("@playwright/test").Page, px: number, width: number) => {
  const session = await page.context().newCDPSession(page);
  /* Both halves are needed. Page.setFontSizes alone leaves the layout viewport a
     desktop one and the intro keeps its content height; a phone's layout viewport
     with the reader's font size is what collapses it. Measured: font size alone at
     320 gave 4 passed on the broken build; font size plus mobile device metrics
     gives the -8.4px the frame shows. */
  await session.send("Emulation.setDeviceMetricsOverride", { width, height: 844, deviceScaleFactor: 2, mobile: true, screenWidth: width, screenHeight: 844 });
  await session.send("Page.setFontSizes", { fontSizes: { standard: px, fixed: px } });
};

for (const lang of ["te", "en"] as const) {
  for (const big of [false, true] as const) {
    test(`home heading clears the header ${lang} ${big ? "200%" : "100%"}`, async ({ page }) => {
      /* per width, inside the loop, because the device metrics carry the width */
      await page.route("**/api/**", (r) =>
        r.fulfill({
          json:
            new URL(r.request().url()).pathname === "/api/auth/verify"
              ? { valid: false, tsap_id: "" }
              : { success: true, rows: [], profiles: [], total: 0, searches: [], saved: [] },
        }),
      );
      for (const width of [320, 390] as const) {
        const where = `${localeHref("/", lang)} at ${width}, ${big ? "200" : "100"}%`;
        await page.setViewportSize({ width, height: 844 });
        await setBrowserFont(page, big ? 32 : 16, width);
        await page.goto(localeHref("/", lang), { waitUntil: "networkidle" });
        const m = await page.evaluate(() => {
          const round = (n: number) => Math.round(n * 10) / 10;
          const header = document.querySelector("header.brand-header");
          const h1 = document.querySelector("h1");
          const intro = document.querySelector(".wedding-editorial__intro");
          const hb = header ? header.getBoundingClientRect() : null;
          const rb = h1 ? h1.getBoundingClientRect() : null;
          const ib = intro ? intro.getBoundingClientRect() : null;
          return {
            rootFont: getComputedStyle(document.documentElement).fontSize,
            headerBottom: hb ? round(hb.bottom) : null,
            headerHeight: hb ? round(hb.height) : null,
            headingTop: rb ? round(rb.top) : null,
            headingHeight: rb ? round(rb.height) : null,
            introTop: ib ? round(ib.top) : null,
            introHeight: ib ? round(ib.height) : null,
            heading: h1 ? (h1.textContent || "").trim().slice(0, 24) : null,
          };
        });
        if (big) expect(m.rootFont, `root font is 200% before measuring, ${where}`).toBe("32px");
        expect(m.headingTop, `a heading exists, ${where}`).not.toBeNull();
        expect(m.headingTop!, `the heading "${m.heading}" starts at or below the header's bottom (${m.headerBottom}), ${where}`).toBeGreaterThanOrEqual(m.headerBottom! - 0.5);
      }
    });
  }
}
