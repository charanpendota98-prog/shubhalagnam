import { test, expect } from "@playwright/test";
import { localeHref } from "./locale-href";

/**
 * The language toggle carries the 44px tap-target floor itself.
 *
 * The shipped defect was a 44px floor asserted on the menu button while a 23px
 * language toggle sat beside it. Today the toggle is 44px in the header only
 * because `.brand-header .lang-toggle button` overrides a base rule that still
 * says 23px, and no executed check measured the control. This one measures it.
 */
for (const width of [390, 1280]) {
  for (const lang of ["en", "te"] as const) {
    test(`the language toggle is a 44px target at ${width} ${lang}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
      await page.route("**/api/**", (r) => r.fulfill({ json: { success: true, items: [], rows: [], total: 0 } }));
      await page.goto(localeHref("/", lang));
      const buttons = page.locator("header .lang-toggle button");
      await expect(buttons.first()).toBeVisible();
      const count = await buttons.count();
      let measured = 0;
      for (let i = 0; i < count; i += 1) {
        // The header carries two toggles: the compact one in the bar and the one in
        // the drawer, which is collapsed at desktop widths. Only what is laid out
        // can be measured, and a hidden control is not a tap target.
        if (!(await buttons.nth(i).isVisible())) continue;
        const box = await buttons.nth(i).boundingBox();
        expect(box, `language toggle button ${i} has no box`).not.toBeNull();
        expect(Math.round(box!.height), `language toggle button ${i} is ${Math.round(box!.height)}px tall at ${width}`).toBeGreaterThanOrEqual(44);
        measured += 1;
      }
      expect(measured, "no visible language toggle button was measured; this check would be blind").toBeGreaterThan(0);
    });
  }
}
