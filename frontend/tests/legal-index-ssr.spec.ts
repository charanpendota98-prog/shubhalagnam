import { test, expect } from "@playwright/test";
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

      const nav = html.match(/<nav[^>]*class="mt-5[^"]*"[^>]*>([\s\S]*?)<\/nav>/);
      expect(nav, "the contents index is in the served HTML, not added after hydration").not.toBeNull();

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
