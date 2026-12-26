import { test, expect, type Page } from "@playwright/test";
import { localeHref } from "./locale-href";

/**
 * The saved-draft action row is never narrower than its own content.
 *
 * The defect this exists for: at 1280 and 1024 the Resume button rendered
 * 72.28 against a natural 86.67 and its label broke mid-word - "Resum" then
 * "e" - while the amber bar holding it was 1120 wide and used 165.67 of that.
 * The row was a shrinkable flex item whose buttons carry min-width:0 and
 * overflow-wrap:anywhere, so the word broke instead of the row widening. The
 * fix is one property on the row (shrink-0); this guard makes a regression of
 * it visible.
 *
 * THE LINE-BOX COUNT IS THE ASSERTION, not the height. A two-line label and a
 * one-line label can both sit inside a 44px button, which is why a height check
 * would have passed on the broken build: 58.19 tall at 1280 read as a taller
 * button rather than a broken word. range.getClientRects() returns one rect per
 * rendered line, so "exactly one" is the claim.
 *
 * THE DRAFT IS SEEDED, not created. addInitScript writes the app's own key
 * (shubhalagnam_reg_draft_v6 - two h's, as the app spells it) before any page
 * script runs, so the bar renders with no account, no form fill and no
 * submission, on production or on a build under test.
 */

const DRAFT_KEY = "shubhalagnam_reg_draft_v6";
const DRAFT = JSON.stringify({
  data: { full_name: "Draft Probe", phone: "9000000000" },
  savedAt: "2026-12-26T02:00:00.000Z",
});
const WIDTHS = [
  { w: 1280, h: 900 },
  { w: 1024, h: 800 },
  { w: 390, h: 844 },
] as const;

async function openWithDraft(page: Page, lang: string, w: number, h: number) {
  await page.setViewportSize({ width: w, height: h });
  await page.route("**/api/**", (r) =>
    r.fulfill({ json: { success: true, rows: [], items: [], results: [], total: 0 } }),
  );
  await page.addInitScript(
    ([k, v]) => {
      try {
        localStorage.setItem(k, v);
      } catch {
        /* storage may be unavailable; the assertion then reports the bar missing */
      }
    },
    [DRAFT_KEY, DRAFT] as const,
  );
  await page.goto(localeHref("/register", lang));
  await page.waitForTimeout(1500);
}

for (const lang of ["te", "en"] as const) {
  test(`the draft action row is never narrower than its content ${lang}`, async ({ page }) => {
    for (const { w, h } of WIDTHS) {
      await openWithDraft(page, lang, w, h);
      const m = await page.evaluate(() => {
        const resume = [...document.querySelectorAll("button, a")].find((e) =>
          /^(Resume|కొనసాగించండి)/.test((e.textContent || "").trim()),
        ) as HTMLElement | undefined;
        if (!resume) return null;
        const natural = (el: Element) => {
          const cs = getComputedStyle(el);
          const probe = document.createElement("span");
          probe.textContent = el.textContent || "";
          probe.style.cssText =
            "position:absolute;visibility:hidden;white-space:nowrap;font:" +
            cs.font +
            ";letter-spacing:" +
            cs.letterSpacing +
            ";padding-left:" +
            cs.paddingLeft +
            ";padding-right:" +
            cs.paddingRight;
          document.body.appendChild(probe);
          const width = probe.getBoundingClientRect().width;
          probe.remove();
          return width;
        };
        const lineBoxes = (el: Element) => {
          const range = document.createRange();
          range.selectNodeContents(el);
          return [...range.getClientRects()].filter((r) => r.width > 1).length;
        };
        const row = resume.parentElement as HTMLElement;
        const rowRect = row.getBoundingClientRect();
        const children = [...row.children];
        const gap = parseFloat(getComputedStyle(row).columnGap || "0") || 0;
        const naturalSum =
          children.reduce((sum, c) => sum + natural(c), 0) + gap * Math.max(0, children.length - 1);
        return {
          rowWidth: rowRect.width,
          naturalSum,
          children: children.map((c) => ({
            label: (c.textContent || "").trim().slice(0, 20),
            width: c.getBoundingClientRect().width,
            natural: natural(c),
            lineBoxes: lineBoxes(c),
          })),
        };
      });
      const where = `${lang} ${w}x${h}`;
      expect(m, `the saved-draft bar renders at ${where}`).not.toBeNull();
      for (const child of m!.children) {
        expect(
          child.lineBoxes,
          `"${child.label}" at ${where} renders on ${child.lineBoxes} line boxes, expected 1 (${child.width.toFixed(2)} rendered, ${child.natural.toFixed(2)} natural)`,
        ).toBe(1);
        expect(
          child.width + 0.5,
          `"${child.label}" at ${where} is narrower than its own content`,
        ).toBeGreaterThanOrEqual(child.natural);
      }
      expect(
        m!.rowWidth + 0.5,
        `the action row at ${where} renders ${m!.rowWidth.toFixed(2)} against a natural ${m!.naturalSum.toFixed(2)}`,
      ).toBeGreaterThanOrEqual(m!.naturalSum);
      console.log(
        `MEASURED ${where}: row ${m!.rowWidth.toFixed(2)} vs natural ${m!.naturalSum.toFixed(2)}; ` +
          m!.children.map((c) => `"${c.label}" ${c.width.toFixed(2)}/${c.natural.toFixed(2)} on ${c.lineBoxes} line(s)`).join("; "),
      );
    }
  });
}
