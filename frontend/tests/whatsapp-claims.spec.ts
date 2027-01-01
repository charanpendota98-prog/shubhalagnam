import { localeHref } from "./locale-href";
import { test, expect } from './fixtures/api-stub-guard';

/**
 * No page promises WhatsApp delivery while there is no WhatsApp to deliver with.
 *
 * The bridge has never been paired, so every WhatsApp sentence on the site was a
 * promise about a channel that does not exist. The copy is now gated on
 * SITE_CONFIG.supportWhatsapp, which is empty in this deployment, and this asserts
 * the absence over the routes that carried the claims.
 *
 * The gate itself is a function with a `configured` argument, so the other
 * direction is covered by scripts/channel-claims.test.mjs rather than by a second
 * build: NEXT_PUBLIC_* is baked at build time and cannot be flipped at runtime.
 */
const PROMISES = [
  "Alerts are sent over WhatsApp",
  "configured WhatsApp",
  "WhatsApp sharing service",
  "channels/WhatsApp",
  "సజెషన్‌లు WhatsApp ద్వారా పంపుతాము",
  "అమల్లో ఉన్న WhatsApp",
  "WhatsApp sharing service",
];

const ROUTES = ["/saved-searches", "/terms"];

for (const lang of ["en", "te"] as const) {
  test(`no WhatsApp delivery promise renders ${lang}`, async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 1000 });
    await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
    await page.route("**/api/**", (r) => r.fulfill({ json: { success: true, items: [], results: [], profiles: [] } }));
    let checked = 0;
    for (const route of ROUTES) {
      await page.goto(localeHref(route, lang));
      await page.waitForLoadState("domcontentloaded");
      const text = await page.locator("body").innerText();
      for (const promise of PROMISES) {
        expect(text, `${route} (${lang}) still promises: ${promise}`).not.toContain(promise);
      }
      checked += 1;
    }
    expect(checked).toBe(ROUTES.length);
  });
}
