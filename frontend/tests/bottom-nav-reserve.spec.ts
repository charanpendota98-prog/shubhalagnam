import { test, expect, type Page } from "@playwright/test";

/**
 * The page reserves the height of the bottom bar it actually renders.
 * ------------------------------------------------------------------------
 * globals.css carries `body:has(.mobile-bottom-nav) { padding-bottom: var(--bottom-nav-h, …) }`
 * so the last row of every page clears the fixed bar. The rule works, and a rule with no test is
 * one stylesheet edit away from going away, and what it protects is the last row of every page.
 *
 * WHAT THIS MEASURES: the bar's own rendered height against the body's computed padding-bottom,
 * on the same page load. Not the 65px constant - --bottom-nav-h is published from the measured
 * height, so a test that pinned 65 would be a test of the constant rather than of the reservation.
 *
 * BOTH SIDES, because a test that only covers the routes with the bar would let a future change
 * add 65px of dead space to a focused registration flow and call it a pass: /register, /login and
 * their English arms are asserted to reserve NOTHING.
 *
 * AT 1280 the bar is `lg:hidden`, so it renders with zero height and the reservation must be zero
 * too - the media query in globals.css stops at 1023px and this asserts it still does.
 */

const ROUTES_WITH_BAR = ["/", "/en", "/matches", "/en/matches", "/help", "/en/help", "/vendors", "/en/vendors"];
const ROUTES_WITHOUT_BAR = ["/register", "/en/register", "/login", "/en/login"];
const NO_RESERVE = 8; // px; a route with no bar may carry small body padding, not a bar's worth

type Reading = { navHeight: number; padding: number };

async function readReservation(page: Page): Promise<Reading> {
  return page.evaluate(() => {
    const nav = document.querySelector(".mobile-bottom-nav");
    const rect = nav ? nav.getBoundingClientRect() : null;
    const style = nav ? getComputedStyle(nav) : null;
    const rendered = !!nav && !!style && style.display !== "none" && (rect?.height ?? 0) > 0;
    const padding = parseFloat(getComputedStyle(document.body).paddingBottom) || 0;
    return {
      navHeight: rendered ? Math.round((rect as DOMRect).height * 100) / 100 : 0,
      padding: Math.round(padding * 100) / 100,
    };
  });
}

for (const width of [390, 1280] as const) {
  test.describe(`bottom bar reservation at ${width}px`, () => {
    test.use({ viewport: { width, height: width === 390 ? 844 : 900 } });

    for (const route of ROUTES_WITH_BAR) {
      test(`${route} reserves the bar it renders`, async ({ page }) => {
        await page.goto(route, { waitUntil: "load" });
        const { navHeight, padding } = await readReservation(page);

        if (width === 390) {
          expect(navHeight, `${route} @${width}: expected the bottom bar to render and it did not, so this route proves nothing`).toBeGreaterThan(0);
          expect(
            padding,
            `${route} @${width}: body padding-bottom is ${padding}px and the bar it must clear is ${navHeight}px`,
          ).toBeGreaterThanOrEqual(navHeight - 0.5);
        } else {
          expect(
            padding,
            `${route} @${width}: the bar is hidden at this width but the body still reserves ${padding}px for it`,
          ).toBeLessThan(NO_RESERVE);
        }
      });
    }

    for (const route of ROUTES_WITHOUT_BAR) {
      test(`${route} reserves nothing`, async ({ page }) => {
        await page.goto(route, { waitUntil: "load" });
        const { navHeight, padding } = await readReservation(page);
        expect(navHeight, `${route} @${width}: this route is expected to hide the bar and it rendered one`).toBe(0);
        expect(
          padding,
          `${route} @${width}: no bar renders here, so the body must not reserve space for one - it reserves ${padding}px`,
        ).toBeLessThan(NO_RESERVE);
      });
    }
  });
}
