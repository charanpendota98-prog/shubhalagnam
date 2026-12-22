import { test, expect } from "@playwright/test";
import fixture from "./fixtures/legal-sections.json";

/**
 * The legal pages' section index, guarded by a golden fixture.
 *
 * tests/fixtures/legal-sections.json was captured from the build of f2683b59
 * BEFORE the index was moved from a DOM query in an effect to a render-time
 * list, so it records what the pages actually rendered then: every section id,
 * every heading, and every index link in order, in both locales. This spec
 * asserts the rendered pages still match it exactly, which is the only way a
 * positional slip in the title arrays gets caught - an assertion that compares
 * the index to the headings would compare the array to itself and stay green
 * over a page with the wrong heading above a clause.
 *
 * It also checks what a zero-layout-shift fix could quietly break: the index
 * has to be in the served HTML (not inserted after paint), and every link has
 * to point at a section that exists.
 */

const ROUTES = ["/terms", "/privacy", "/refund"] as const;

for (const route of ROUTES) {
  for (const [loc, path] of [["te", route], ["en", `/en${route}`]] as const) {
    test(`${path} renders the section list and index from the golden fixture`, async ({ page, request }) => {
      await page.goto(path);

      const rendered = await page.evaluate(() => {
        const sections = Array.from(document.querySelectorAll("[data-legal-section]")).map((node) => ({
          id: node.id,
          h2: (node.querySelector("h2")?.textContent || "").trim(),
        }));
        const nav = document.querySelector(
          'nav[aria-label="ఈ పేజీలోని విభాగాలు"], nav[aria-label="Sections on this page"]'
        );
        const indexLinks = nav
          ? Array.from(nav.querySelectorAll("a")).map((a) => ({
              href: a.getAttribute("href"),
              number: (a.querySelector('span[aria-hidden="true"]')?.textContent || "").trim(),
              label: (a.querySelectorAll("span")[1]?.textContent || "").trim(),
            }))
          : null;
        return { sections, indexLinks };
      });

      const expected = fixture.pages[route as keyof typeof fixture.pages][loc as "te" | "en"];
      expect(rendered.sections).toEqual(expected.sections);
      expect(rendered.indexLinks).toEqual(expected.indexLinks);

      // Every link resolves to a section in the same document.
      const ids = new Set(rendered.sections.map((s) => s.id));
      for (const link of rendered.indexLinks ?? []) {
        expect(ids.has((link.href || "").replace(/^#/, ""))).toBe(true);
      }

      // The index is server-rendered: it is in the response bytes, not inserted by an
      // effect. The link count is the assertion that cannot pass on the pre-fix build,
      // where the served HTML carries zero href="#sec-" links and the index arrives
      // only after hydration. Asserting presence alone would not be enough: a page
      // that shipped one link and scripted the rest would still "contain" the nav.
      const html = await (await request.get(path)).text();
      const navLabel = loc === "te" ? "ఈ పేజీలోని విభాగాలు" : "Sections on this page";
      expect(html).toContain(`aria-label="${navLabel}"`);
      const servedLinks = (html.match(/href="#sec-/g) ?? []).length;
      expect(servedLinks).toBe((expected.indexLinks ?? []).length);
      for (const section of expected.sections) {
        expect(html).toContain(`id="${section.id}"`);
      }
    });
  }
}

test("/terms index links jump to their section", async ({ page }) => {
  await page.goto("/terms");
  const nav = page.locator('nav[aria-label="ఈ పేజీలోని విభాగాలు"]');
  const third = nav.locator("a").nth(2);
  const target = (await third.getAttribute("href")) || "";
  await third.click();
  await page.waitForTimeout(400);
  const top = await page.evaluate((id) => {
    const el = document.querySelector(id);
    return el ? Math.round(el.getBoundingClientRect().top) : null;
  }, target);
  expect(top).not.toBeNull();
  // The section lands in the upper part of the viewport, below the sticky header
  // (measured 165px at 1280 on the build this was written against), never off-screen
  // and never scrolled past.
  expect(top as number).toBeGreaterThanOrEqual(60);
  expect(top as number).toBeLessThan(240);
});

/**
 * The two sections the terms page is required to carry, asserted in the SERVED
 * BYTES rather than in the source: the index in the response has to link to them
 * by name. This is the same instrument as the count check above, aimed at the
 * copy rather than at the mechanism.
 */
for (const [loc, path, label] of [
  ["te", "/terms", "ఈ పేజీలోని విభాగాలు"],
  ["en", "/en/terms", "Sections on this page"],
] as const) {
  test(`${path} serves index links to the referral and grievance sections`, async ({ request }) => {
    const html = await (await request.get(path)).text();
    const start = html.indexOf(`aria-label="${label}"`);
    expect(start).toBeGreaterThan(-1);
    const nav = html.slice(start, html.indexOf("</nav>", start));
    expect(nav).toContain('href="#sec-10"');
    expect(nav).toContain('href="#sec-11"');
    expect(nav).toContain("Referral programme");
    expect(nav).toContain("Grievances");
  });
}
