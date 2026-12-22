import { test, expect } from "@playwright/test";
import { localeHref } from "./locale-href";

/**
 * The Quick filters rail keeps every pill at its natural width and scrolls sideways, so a
 * pill past the visible edge is meant to be swiped to and is reachable by arrow keys. What
 * it did not do was reveal the pill keyboard focus landed on: the browser only scrolls a
 * focused element that is entirely out of view, so a half-visible pill stayed half-visible.
 *
 * WHICH CASES ARE THE DEFECT AND WHICH ARE GUARDS, measured on the live site 22 December 2026
 * by tabbing the way a visitor tabs. English is the defect, at both widths:
 *
 *   390   apply pill 206..505 in a rail of 33..357    -> 148px clipped, label read "Apply sav"
 *   1280  apply pill 1032..1332 in a rail of 454..1237 -> 95px clipped, and at rest the rail
 *         is at scrollLeft 0, so a member arriving at desktop width sees the cut label without
 *         touching anything
 *
 * Telugu is a regression guard, not a defect. Its label is ~50px narrower (the pill is 249.7
 * against English 299.4), so at 1280 it already sat fully inside the rail at rest (884..1133)
 * and passes without the change; at 390 it passed only because at rest it is entirely out of
 * view and the browser's own reveal happens to land it fully visible. Both are kept so the
 * reveal cannot start over-scrolling a pill that already fits.
 *
 * The reveal lands the rail on the focused pill's own scroll-snap position, because the track
 * is `scroll-snap-type: x proximity` and any offset that is not a snap point is snapped back.
 * After it: 390 English 37..336, 1280 English 457..757, 390 Telugu 37..287, all fully inside.
 * The assertion is on the label's own box as well as the pill's, because a pill that fits while
 * its text is faded under the edge is the defect.
 */
const widths = [390, 1280];
const locales = ["en", "te"];

for (const lang of locales) {
  for (const width of widths) {
    test(`quick filters reveal the focused pill ${lang} ${width}`, async ({ page }) => {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
      // The gate has no backend, so the search envelope is supplied here: an empty but
      // valid page keeps the filter bar rendered instead of the sign-in teaser.
      await page.route("**/api/search**", (r) =>
        r.fulfill({
          json: { success: true, rows: [], total: 0, next_offset: 0, personal_filter_note: "" },
        }),
      );
      await page.route("**/api/**", (r) => r.fulfill({ json: { success: true } }));
      await page.goto(localeHref("/matches", lang));
      const quick = page.locator("details.matches-quick-tools").first();
      await expect(quick).toHaveCount(1);
      if (!(await quick.evaluate((d) => d.hasAttribute("open")))) {
        await page.locator("details.matches-quick-tools summary").first().click();
      }
      const rail = page.locator("details.matches-quick-tools .pill-track").first();
      const pill = page.getByRole("button", {
        name: lang === "te" ? /సేవ్ చేసిన ప్రిఫరెన్సెస్/ : /Apply saved preferences/,
      });
      await expect(pill).toHaveCount(1);
      // Arrive the way a keyboard visitor does: one Tab to the rail, then Tab through the
      // pills. The pill is the third one in the row, so this also covers the case that was
      // broken - a pill the browser considers partly visible and therefore already revealed.
      await rail.focus();
      for (let i = 0; i < 8; i++) {
        if (await pill.evaluate((el) => el === document.activeElement)) break;
        await page.keyboard.press("Tab");
      }
      await expect(pill).toBeFocused();

      const railBox = await rail.boundingBox();
      const pillBox = await pill.boundingBox();
      expect(railBox, "the rail has a box").not.toBeNull();
      expect(pillBox, "the focused pill has a box").not.toBeNull();
      // Half a pixel of tolerance for subpixel layout.
      expect(pillBox!.x, "the focused pill's left edge is inside the rail").toBeGreaterThanOrEqual(
        railBox!.x - 0.5,
      );
      expect(
        pillBox!.x + pillBox!.width,
        "the focused pill's right edge is inside the rail",
      ).toBeLessThanOrEqual(railBox!.x + railBox!.width + 0.5);

      const labelBox = await pill.evaluate((el) => {
        const span = el.querySelector("span:last-child") as HTMLElement | null;
        if (!span) return null;
        const box = span.getBoundingClientRect();
        return { left: box.left, right: box.right };
      });
      expect(labelBox, "the pill has a label span").not.toBeNull();
      expect(labelBox!.left, "the label starts inside the rail").toBeGreaterThanOrEqual(
        railBox!.x - 0.5,
      );
      expect(labelBox!.right, "the label ends inside the rail").toBeLessThanOrEqual(
        railBox!.x + railBox!.width + 0.5,
      );
      console.log(
        `MEASURED quick filter reveal ${lang} ${width}: rail ${Math.round(railBox!.x)}..${Math.round(
          railBox!.x + railBox!.width,
        )} pill ${Math.round(pillBox!.x)}..${Math.round(pillBox!.x + pillBox!.width)} label ${Math.round(
          labelBox!.left,
        )}..${Math.round(labelBox!.right)}`,
      );
    });
  }
}
