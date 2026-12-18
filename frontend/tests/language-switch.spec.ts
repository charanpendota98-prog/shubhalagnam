import { test, expect, type Page } from "@playwright/test";

/**
 * The language toggle must change the address, not only the text.
 *
 * Mana Vivaha serves two locales as separate, crawlable routes. A toggle that
 * swaps strings in place while the URL stays on the Telugu path defeats that:
 * the reader cannot bookmark or share the English page, a reload drops them back
 * into Telugu, and a crawler only ever sees one locale. This was live on /, /about,
 * /register, /pricing and /castes until 2026-12-18, because those paths sat in an
 * in-place allowlist in lib/lang.tsx. The fix makes a route with an /en twin
 * navigate; this spec is what stops the allowlist from coming back.
 *
 * The assertion that matters is the reload. A test that only checks the text
 * changed would have passed on the broken build.
 */

/**
 * Every route with an /en twin. Two groups, both asserted:
 * - the ones that were failing on the live build (repaint in place, lose it on reload);
 * - the ones that already navigated (recently rebuilt), kept as regression cover,
 *   because a fix that makes the first seven navigate by breaking these four would
 *   otherwise pass.
 * A route added to the site with a twin and not added here is a route this spec
 * stops watching.
 */
const PAGES_REPAINTED = ["/", "/about", "/castes", "/pricing", "/register", "/matches", "/safety"];
const PAGES_NAVIGATING = ["/blog", "/help", "/contact", "/terms"];
const PAGES = [...PAGES_REPAINTED, ...PAGES_NAVIGATING];
const API_STUB = { success: true, valid: false, items: [], packages: [] };

async function stubApi(page: Page) {
  await page.route("**/api/**", (r) => r.fulfill({ json: API_STUB }));
}

/**
 * The toggle is client state: a click before hydration does nothing.
 *
 * This used to be a fixed 900ms sleep, and it flaked once in 66 runs at 1280 on
 * /blog - the click landed before hydration, the URL never moved, and the test
 * timed out looking exactly like a product failure. A sleep is a guess about
 * hydration; the condition below is a fact about the control.
 *
 * If the first click still produces no navigation, that is printed before a single
 * retry, because a retry that hides the flake would make this spec prove nothing.
 * The retry is skipped entirely if the address already moved.
 */
const isEnglishUrl = (url: URL) => url.pathname === "/en" || url.pathname.startsWith("/en/");

async function clickEnglish(page: Page) {
  const toggle = page.getByRole("button", { name: "English" }).first();
  await expect(toggle).toBeVisible();
  await expect(toggle).toBeEnabled();
  await toggle.click();
  try {
    await page.waitForURL(isEnglishUrl, { timeout: 5_000 });
  } catch {
    if (isEnglishUrl(new URL(page.url()))) return;
    console.log(
      `[language-switch] first click produced no navigation within 5s; address is still ${page.url()}. ` +
      `Clicking once more so the failure is visible rather than swallowed.`
    );
    await page.getByRole("button", { name: "English" }).first().click();
  }
}

for (const width of [390, 1280]) {
  test.describe(`language switch at ${width}`, () => {
    test.use({ viewport: { width, height: 900 } });

    for (const path of PAGES) {
      test(`${path} switches to its English route and survives a reload`, async ({ page }) => {
        await stubApi(page);
        await page.goto(path, { waitUntil: "domcontentloaded" });

        await clickEnglish(page);
        await page.waitForURL((u) => u.pathname === "/en" || u.pathname.startsWith("/en/"), { timeout: 15_000 });

        // The path is preserved: /castes goes to /en/castes, not to /en.
        const expected = path === "/" ? "/en" : `/en${path}`;
        expect(new URL(page.url()).pathname).toBe(expected);

        await page.reload({ waitUntil: "domcontentloaded" });
        await page.waitForTimeout(900);

        // The language survived because it is in the address, not in the tab.
        expect(new URL(page.url()).pathname).toBe(expected);
        expect(await page.evaluate(() => document.documentElement.lang)).toBe("en-IN");
      });
    }
  });
}
