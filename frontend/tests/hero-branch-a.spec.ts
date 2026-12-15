import { localeHref } from "./locale-href";
import { test, expect } from "@playwright/test";
import fs from "node:fs";

const out = process.env.MV_QA_OUTPUT_DIR || "artifacts/hero-branch-a";
fs.mkdirSync(out, { recursive: true });

for (const lang of ["te", "en"]) {
  for (const width of [390, 1280]) {
    test(`hero branch A ${lang} ${width}`, async ({ page }) => {
      await page.setViewportSize({ width, height: width < 768 ? 844 : 900 });
      await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
      await page.route("**/api/**", (r) =>
        r.fulfill({ json: { success: true, items: [], rows: [], profiles: [], stories: [], banners: [], ads: [], free_first: 3 } }),
      );
      await page.goto(localeHref("/", lang), { waitUntil: "networkidle" });
      await page.evaluate(() => document.fonts.ready);
      const hero = page.locator(".wedding-editorial");
      await expect(hero).toHaveCount(1);

      // 1. no background-clip:text on the gold line
      const spanStyle = await hero.locator("h1 > span").evaluate((el) => {
        const c = getComputedStyle(el);
        return { fill: c.webkitTextFillColor, color: c.color, bg: c.backgroundImage };
      });
      expect(spanStyle.fill).not.toBe("rgba(0, 0, 0, 0)");
      expect(spanStyle.bg).toBe("none");

      // 2. the CTA arrow is an svg, not the emoji-fallback character
      const cta = hero.locator("a.wedding-primary");
      await expect(cta.locator("svg")).toHaveCount(1);
      expect(await cta.innerText()).not.toContain("↗");
      // One arrow style: the secondary link uses the vector set too, not a text arrow.
      const secondary = hero.locator("a.wedding-text-link");
      await expect(secondary.locator("svg")).toHaveCount(1);
      expect(await secondary.innerText()).not.toMatch(/[→↗]/);

      // 3. phone keeps the sentence that says what the site is + trust lines
      const lead = hero.locator(".wedding-editorial__lead");
      await expect(lead).toBeVisible();
      const leadBox = await lead.boundingBox();
      expect(leadBox!.height).toBeGreaterThan(20);
      await expect(hero.locator(".wedding-editorial__terms")).toBeVisible();
      await expect(hero.locator(".wedding-editorial__principles")).toBeVisible();
      await expect(hero.locator(".wedding-text-link")).toBeVisible();

      // 4. the brand name is on screen on a phone
      const brand = page.locator("header.brand-header .brand-name");
      await expect(brand).toBeVisible();
      expect((await brand.innerText()).toLowerCase()).toContain("mana");

      // no horizontal overflow
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBeTruthy();

      await page.evaluate(() => scrollTo(0, 0));
      await page.screenshot({ path: `${out}/${lang}-${width}-hero.png`, animations: "disabled" });
      await hero.screenshot({ path: `${out}/${lang}-${width}-hero-only.png`, animations: "disabled" });
      await page.locator("header.brand-header").screenshot({ path: `${out}/${lang}-${width}-header.png`, animations: "disabled" });
    });
  }
}
