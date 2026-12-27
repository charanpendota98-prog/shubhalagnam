import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';

/**
 * The faith band at the reader's text size.
 *
 * The band is three photos with a caption under each, laid out three across. That
 * works at the browser's default text size and fails at 200 percent: measured on
 * live d0dce131 at 390 with root font 32px, the caption is 18px with .12em
 * tracking, CHRISTIAN needs 129.2px, and a third of the band is 103.3px, so every
 * English caption broke mid-word (CHRISTI/AN at 390, WEDDIN/G at 320) and the
 * overflow ran past the third card. Telugu was never affected: its widest word is
 * 62.3px, which fits a third of the band at both widths.
 *
 * The assertions are the numbers measured on live, not a screenshot, because a
 * screenshot cannot be compared across builds:
 *
 *  1. every word of a caption fits the caption's own content box, measured by
 *     laying the word out on its own. This is the defect itself: at 390 the
 *     caption box is 99.3px and CHRISTIAN needs 129.2px, so the word was cut
 *     (CHRISTI/AN, WEDDIN/G) instead of wrapping at the space;
 *  2. a caption's widest rendered line is inside that box, which catches the
 *     other failure mode: with the word allowed to overflow instead of breaking,
 *     `repeat(auto-fit, minmax(min-content, 1fr))` left the tracks at a third and
 *     let the cards grow past them, the third card ending 14.3px past the band at
 *     390 and at 325.7 in a 320 viewport;
 *  3. a card's edges are inside the band;
 *  4. the page does not scroll sideways.
 *
 * Both locales get the same shape at 200%: two cards at 390, one at 320, because
 * the column floor is a property of the band and not of a language. Telugu was
 * never broken on its own - its widest word is 62.3px against a 103.3px column -
 * but a rule scoped to English would leave the first long Telugu caption to break
 * mid-word because the rule says this is an English problem. Measured cost of the
 * floor on Telugu at 200%: two across at 390 (band 525.2 against 184.4) and one at
 * 320 (1179.8 against 183.8); at default text Telugu is unchanged at three tracks
 * of 103.328px and 90.656px.
 *
 * Both locales at both widths, because a fix that holds in one locale and one
 * width is not the fix that was measured. This block is meant to FAIL on live
 * d0dce131 and pass on the fix; if it passes on both, it describes something the
 * app already does.
 */

/** Root font at 200%, applied before the app boots: the same thing a text-only
 *  browser setting does, and the same helper the header and bottom-nav specs use. */
const rootFont200 = () => {
  const apply = () => {
    if (document.documentElement) document.documentElement.style.setProperty("font-size", "32px", "important");
  };
  apply();
  document.addEventListener("DOMContentLoaded", apply);
  setTimeout(apply, 0);
  setTimeout(apply, 200);
};

for (const lang of ["te", "en"] as const) {
  test(`faith band fits at 200 percent text ${lang}`, async ({ page }) => {
    await page.addInitScript(rootFont200);
    await page.route("**/api/**", (r) =>
      r.fulfill({
        json:
          new URL(r.request().url()).pathname === "/api/auth/verify"
            ? { valid: false, tsap_id: "" }
            : { success: true, rows: [], profiles: [], total: 0, searches: [], saved: [] },
      }),
    );
    for (const width of [390, 320] as const) {
      const where = `${localeHref("/", lang)} at ${width}`;
      await page.setViewportSize({ width, height: 844 });
      await page.goto(localeHref("/", lang), { waitUntil: "networkidle" });
      const m = await page.evaluate(() => {
        const round = (n: number) => Math.round(n * 10) / 10;
        const band = document.querySelector(".faith-band--phones");
        const bandBox = band ? band.getBoundingClientRect() : null;
        const cards = Array.from(document.querySelectorAll(".faith-band--phones .faith-band__card")).map((card) => {
          const box = card.getBoundingClientRect();
          const cap = card.querySelector("figcaption");
          let maxLine = 0;
          let lines = 0;
          let contentWidth = 0;
          let widestWord = 0;
          let widestWordText = "";
          if (cap) {
            const cs = getComputedStyle(cap);
            contentWidth = cap.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
            const range = document.createRange();
            range.selectNodeContents(cap);
            const widths = Array.from(range.getClientRects()).map((r) => r.width);
            lines = widths.length;
            maxLine = widths.length ? Math.max(...widths) : 0;
            /* Each word laid out on its own in the caption's own type, so the
               number is the width the word needs, not the width it was given. */
            const probe = cap.cloneNode(false) as HTMLElement;
            probe.style.cssText = `position:absolute;visibility:hidden;white-space:nowrap;width:max-content;padding:0;letter-spacing:${cs.letterSpacing};font:${cs.font};text-transform:${cs.textTransform}`;
            cap.parentElement!.appendChild(probe);
            for (const word of (cap.textContent || "").trim().split(/\s+/)) {
              probe.textContent = word;
              const w = probe.getBoundingClientRect().width;
              if (w > widestWord) {
                widestWord = w;
                widestWordText = word;
              }
            }
            probe.remove();
          }
          return {
            label: (card.textContent || "").trim().replace(/\s+/g, " ").slice(0, 20),
            left: round(box.left),
            right: round(box.right),
            contentWidth: round(contentWidth),
            maxLine: round(maxLine),
            widestWord: round(widestWord),
            widestWordText,
            lines,
          };
        });
        return {
          rootFont: getComputedStyle(document.documentElement).fontSize,
          innerWidth: window.innerWidth,
          scrollWidth: document.documentElement.scrollWidth,
          bandLeft: bandBox ? round(bandBox.left) : null,
          bandRight: bandBox ? round(bandBox.right) : null,
          cardTops: Array.from(document.querySelectorAll(".faith-band--phones .faith-band__card")).map((c) => Math.round(c.getBoundingClientRect().top)),
          cards,
        };
      });
      expect(m.rootFont, `root font is 200% before measuring, ${where}`).toBe("32px");
      expect(m.cards.length, `faith band has three cards, ${where}`).toBe(3);
      for (const c of m.cards) {
        expect(c.widestWord, `caption "${c.label}": the word "${c.widestWordText}" fits its ${c.contentWidth}px caption box at 200% text, ${where}`).toBeLessThanOrEqual(c.contentWidth + 0.5);
        expect(c.maxLine, `caption "${c.label}" (${c.lines} lines) is inside its own card at 200% text, ${where}`).toBeLessThanOrEqual(c.contentWidth + 0.5);
        expect(c.left, `card "${c.label}" left edge is inside the band at 200% text, ${where}`).toBeGreaterThanOrEqual(m.bandLeft! - 0.5);
        expect(c.right, `card "${c.label}" right edge is inside the band at 200% text, ${where}`).toBeLessThanOrEqual(m.bandRight! + 0.5);
      }
      expect(m.scrollWidth, `no horizontal page scroll at 200% text, ${where}`).toBeLessThanOrEqual(m.innerWidth);
      const rows = new Set(m.cardTops).size;
      expect(rows, `${lang === "te" ? "Telugu" : "English"} is ${width === 390 ? "two" : "one"} across at 200% text, ${where}`).toBe(width === 390 ? 2 : 3);
    }
  });
}
