import { test, expect } from './fixtures/api-stub-guard';

/**
 * The community hub card stays a card at the browser's 200% text setting.
 *
 * What this catches, measured on the built app at build 0933261c and at main f2c6c45e:
 * the card holds a community name, the count of registration options and two hub links in
 * one row. When the reader doubles the browser's text size the two links grow with it, the
 * text column was squeezed to zero width, and the card stopped being a card - at 390 the
 * name rendered one character per line, the count was invisible, the card was 768px tall
 * and "Grooms" sat past the right edge; at 1280 the count was clipped mid-word to
 * "8 sub-commun..." by a two-line clamp.
 *
 * A clamp that shows more lines would not have fixed this: a column of zero width collapses
 * at any line count. So the guard asserts the three things that have to hold at once:
 *   - the text column has width,
 *   - the count is not cut (no line clamp, scrollHeight fits clientHeight),
 *   - both hub links stay inside the card.
 *
 * The text size is set through CDP because Playwright has no API for the browser's own font
 * size setting, which is the setting this defect appeared under. Chromium only, so the test
 * skips elsewhere rather than passing without doing anything.
 */

const LABEL = /^\d+ (sub-community options|ఉపసమాజ ఎంపికలు)$|^(Self-described name supported|స్వయంగా పేరు చెప్పుకోవచ్చు)$/;

type CardMeasure = {
  label: string;
  columnWidth: number;
  lineClamp: string;
  lineBoxes: number;
  scrollHeight: number;
  clientHeight: number;
  cardRight: number;
  furthestLinkRight: number;
  cardHeight: number;
};

async function measureCard(page: import("@playwright/test").Page): Promise<CardMeasure> {
  return page.evaluate((pattern) => {
    const re = new RegExp(pattern);
    const labels = [...document.querySelectorAll("body *")].filter(
      (element) => element.children.length === 0 && re.test((element.textContent ?? "").trim()),
    );
    const label = labels[0];
    if (!label) throw new Error("no hub card count label on this page");
    const card = label.closest("article");
    if (!card) throw new Error("the count label is not inside a card");
    const column = label.parentElement;
    if (!column) throw new Error("the count label has no column");
    const range = document.createRange();
    range.selectNodeContents(label);
    const cardBox = card.getBoundingClientRect();
    const links = [...card.querySelectorAll("a")].map((link) => link.getBoundingClientRect().right);
    return {
      label: (label.textContent ?? "").trim(),
      columnWidth: Math.round(column.getBoundingClientRect().width),
      lineClamp: getComputedStyle(label).getPropertyValue("-webkit-line-clamp").trim(),
      lineBoxes: range.getClientRects().length,
      scrollHeight: label.scrollHeight,
      clientHeight: label.clientHeight,
      cardRight: Math.round(cardBox.right),
      furthestLinkRight: Math.round(Math.max(...links)),
      cardHeight: Math.round(cardBox.height),
    };
  }, LABEL.source);
}

async function setBrowserTextSize(page: import("@playwright/test").Page, standard: number) {
  const session = await page.context().newCDPSession(page);
  await session.send("Page.setFontSizes", { fontSizes: { standard, fixed: 26 } });
}

const ROUTES = ["/en/castes", "/castes"];
const WIDTHS = [390, 1280];

for (const route of ROUTES) {
  for (const width of WIDTHS) {
    test(`${route} at ${width}px keeps the count readable at 200% text`, async ({ page, browserName }) => {
      test.skip(browserName !== "chromium", "the browser font size is set over CDP, which is Chromium only");
      await page.setViewportSize({ width, height: 900 });
      await setBrowserTextSize(page, 32);
      await page.goto(route, { waitUntil: "load" });
      await page.waitForTimeout(600);

      const card = await measureCard(page);
      const detail = JSON.stringify(card);

      expect(card.columnWidth, `the text column collapsed at ${width}px / 200% text: ${detail}`).toBeGreaterThan(0);
      expect(card.lineClamp, `the count is clamped at ${width}px / 200% text: ${detail}`).toBe("none");
      expect(
        card.scrollHeight,
        `the count is cut off at ${width}px / 200% text: ${detail}`,
      ).toBeLessThanOrEqual(card.clientHeight + 1);
      expect(
        card.furthestLinkRight,
        `a hub link sits outside the card at ${width}px / 200% text: ${detail}`,
      ).toBeLessThanOrEqual(card.cardRight + 1);
    });

    test(`${route} at ${width}px keeps one row at the default text size`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(route, { waitUntil: "load" });
      await page.waitForTimeout(600);

      const card = await measureCard(page);
      const detail = JSON.stringify(card);

      // The reflow above must not turn the card into a stack at the size everybody reads it:
      // the row is 96px tall in English and 72px in Telugu, and a stacked card is 128px or more.
      expect(card.cardHeight, `the card stacks at the default text size at ${width}px: ${detail}`).toBeLessThanOrEqual(110);
      expect(card.lineBoxes, `the count wrapped further than the row it lives in at ${width}px: ${detail}`).toBeLessThanOrEqual(2);
      expect(
        card.furthestLinkRight,
        `a hub link sits outside the card at the default text size at ${width}px: ${detail}`,
      ).toBeLessThanOrEqual(card.cardRight + 1);
    });
  }
}
