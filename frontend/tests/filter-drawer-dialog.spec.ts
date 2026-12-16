/**
 * The phone filter drawer is a modal dialog, and it behaves like one.
 *
 * It used to be a div that covered the screen: focus stayed on the Filters button,
 * Tab walked into the Sort select behind the drawer, and Escape did nothing. A
 * keyboard user opened the filters and then operated the page hidden underneath,
 * and a screen reader was never told a dialog had opened. Screenshots cannot see
 * any of that, so it is asserted here instead: role, name, focus on open, every
 * tab stop inside, Escape, and focus back on the trigger.
 */
import { test, expect } from "@playwright/test";
import { localeHref } from "./locale-href";

for (const lang of ["en", "te"] as const) {
  test(`filter drawer traps focus and closes on Escape ${lang}`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.addInitScript((language) => localStorage.setItem("tsap_lang", language), lang);
    await page.route("**/api/**", (route) => {
      const url = route.request().url();
      if (url.includes("/api/auth/verify")) return route.fulfill({ json: { valid: false } });
      if (url.includes("/api/search?")) {
        return route.fulfill({ json: { success: true, results: [], total: 0, count: 0, offset: 0, limit: 24 } });
      }
      return route.fulfill({ json: { success: true } });
    });
    await page.goto(localeHref("/matches", lang));
    const trigger = page.getByRole("button", { name: lang === "te" ? /^ఫిల్టర్లు( \d+)?$/ : /^Filters( \d+)?$/ });
    await expect(trigger).toBeVisible();
    await expect(trigger).toHaveAttribute("aria-haspopup", "dialog");

    // Keyboard alone: focus the trigger, press Enter.
    await trigger.focus();
    await page.keyboard.press("Enter");
    const dialog = page.getByRole("dialog", { name: lang === "te" ? "అధునాతన ఫిల్టర్లు" : "Advanced filters" });
    await expect(dialog).toBeVisible();
    await expect(dialog).toHaveAttribute("aria-modal", "true");
    await expect(trigger).toHaveAttribute("aria-expanded", "true");

    // Focus moved into the dialog, not left on the trigger.
    const firstStop = await page.evaluate(() => {
      const active = document.activeElement as HTMLElement | null;
      return { inside: !!active?.closest('[role="dialog"]'), tag: active?.tagName || "" };
    });
    expect(firstStop.inside, `focus stayed outside the dialog on ${firstStop.tag}`).toBeTruthy();

    // Every tab stop stays inside, all the way round.
    const stops: string[] = [];
    for (let index = 0; index < 24; index += 1) {
      await page.keyboard.press("Tab");
      const stop = await page.evaluate(() => {
        const active = document.activeElement as HTMLElement | null;
        return {
          inside: !!active?.closest('[role="dialog"]'),
          label: (active?.getAttribute("aria-label") || active?.textContent || "").trim().replace(/\s+/g, " ").slice(0, 28),
        };
      });
      stops.push(stop.label);
      expect(stop.inside, `tab stop ${index + 1} left the dialog: ${stop.label}`).toBeTruthy();
    }
    // A trace of every stop, so a person can read what the keyboard actually visited.
    console.log(`[drawer ${lang}] tab stops: ${stops.join(" | ")}`);

    // Escape closes it and focus returns to the button that opened it.
    await page.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);
    await expect(trigger).toBeFocused();
    await expect(trigger).toHaveAttribute("aria-expanded", "false");
  });
}
