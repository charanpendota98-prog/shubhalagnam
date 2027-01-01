import { test, expect } from './fixtures/api-stub-guard';
import { localeHref } from "./locale-href";

/**
 * The legal contents index must be in the SERVED HTML, not added by the client.
 *
 * It used to build itself from `[data-legal-section]` in an effect, so the nav was absent
 * from the first byte and appeared about 1.5 seconds after the page was readable. When it
 * arrived it pushed every section below it down by its own height: measured on the live
 * site 22 December 2026 at 390, NAV.mt-5 was inserted at 3,322ms and #sec-1 moved from
 * y=682 to y=1,086 - a 404px displacement, one layout-shift entry of 0.084 on /privacy and
 * 0.30 on /terms, three times Google's good threshold, in both locales.
 *
 * These assertions read the response body without running any JavaScript, so a client-only
 * nav fails here by construction. The label check is what stops the server list drifting
 * from the headings that actually render: the index is only trustworthy if it points at the
 * copy on the page.
 */
const routes = ["/terms", "/privacy", "/refund"];
const locales = ["te", "en"];

for (const lang of locales) {
  for (const route of routes) {
    test(`legal contents index is server-rendered ${lang} ${route}`, async ({ request }) => {
      const response = await request.get(localeHref(route, lang));
      expect(response.status()).toBe(200);
      const html = await response.text();

      const nav = html.match(/<details[^>]*data-legal-index[^>]*>([\s\S]*?)<\/details>/);
      expect(nav, "the contents index is in the served HTML, not added after hydration").not.toBeNull();
      // The disclosure is open in the markup so desktop gets the full index, and a script
      // inside it closes it before first paint on a phone. Both halves are pinned here,
      // because either one missing is a different bug.
      // React renders a bare boolean attribute as open="", so the pattern has to accept the
      // ="" form as well as a bare open. Written against the served bytes, not against how
      // the JSX reads.
      expect(nav![0], "the index ships open for desktop").toMatch(/^<details[^>]*\sopen(?:\s*=\s*"[^"]*")?[\s>]/);
      expect(nav![0], "the pre-paint collapse for phones is in the markup").toContain("max-width:639px");

      const navIds = [...nav![1].matchAll(/href="#(sec-[^"]+)"/g)].map((m) => m[1]);
      const sectionIds = [...html.matchAll(/id="(sec-[^"]+)" data-legal-section/g)].map((m) => m[1]);
      expect(sectionIds.length, "the page has its legal sections").toBeGreaterThanOrEqual(2);
      expect(navIds, "every section is in the index, in page order").toEqual(sectionIds);

      for (const id of navIds) {
        const heading = html.match(
          new RegExp(`id="${id}" data-legal-section[^>]*>\\s*<h2[^>]*>([^<]+)</h2>`),
        );
        expect(heading, `section ${id} has a heading in the served HTML`).not.toBeNull();
        const label = nav![1].match(new RegExp(`href="#${id}"[\\s\\S]*?<span>([^<]*)</span>`));
        expect(label, `the index has a label for ${id}`).not.toBeNull();
        // The heading carries its own "1." prefix; the index strips it for the label.
        const headingText = heading![1].replace(/^\d+[.)]\s*/, "").trim();
        expect(label![1].trim(), `the index label for ${id} matches its heading`).toBe(headingText);
      }
    });
  }
}

/**
 * The default state is part of the fix, so it is asserted rather than left to the stylesheet:
 * a phone must land on the terms, not on a 482px table of contents, and a laptop must still
 * see the whole index without opening anything.
 */
for (const lang of locales) {
  test(`legal contents index default state ${lang}`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.route("**/api/**", (r) => r.fulfill({ json: { success: true } }));
    await page.goto(localeHref("/terms", lang));
    const index = page.locator("details[data-legal-index]").first();
    await expect(index).toHaveCount(1);
    await expect(index, "the index is collapsed on a phone").not.toHaveAttribute("open", /.*/);
    const height = await index.evaluate((el) => el.getBoundingClientRect().height);
    expect(height, "a collapsed index is one row, not half the screen").toBeLessThan(120);
    // The links are still in the DOM, just not shown: find-in-page and crawlers keep them.
    await expect(page.locator("details[data-legal-index] a").first()).toHaveCount(1);

    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto(localeHref("/terms", lang));
    const wide = page.locator("details[data-legal-index]").first();
    await expect(wide, "the index is open on a laptop").toHaveAttribute("open", /.*/);
    const wideHeight = await wide.evaluate((el) => el.getBoundingClientRect().height);
    expect(wideHeight, "the open index is the full list again").toBeGreaterThan(200);
    console.log(`MEASURED index ${lang}: phone ${Math.round(height)}px collapsed, laptop ${Math.round(wideHeight)}px open`);
  });
}
