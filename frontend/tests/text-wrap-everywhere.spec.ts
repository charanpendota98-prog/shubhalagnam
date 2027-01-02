import { test, expect } from "@playwright/test";

/**
 * No word on any page is wider than the box that holds it.
 *
 * Measured on main f2c6c45e: the wrap rule was scoped to .mv-community-workspace, so every
 * page outside that workspace had nothing. At the browser's 200% text setting, 19 leaf
 * elements drew text outside their own box with nothing clipping it - the H2 "Start your
 * matrimony int..." at 334px in 271 on /en, "University/degree summar..." at 249 in 194 on
 * /en/verify, the price line "₹199" at 200 in 195 on the home page, "Engagement" at 163 in
 * 110, "Mani Vivaha" at 86 in 72 in the footer of four pages.
 *
 * The fix is one inherited declaration on body, not a second class named after a second
 * container. This spec guards that it holds on the pages that had nothing.
 */

const CASES = [
  { route: "/en/", width: 1280, text: 200 },
  { route: "/", width: 1280, text: 200 },
  { route: "/en/verify", width: 390, text: 200 },
  { route: "/en/help", width: 1280, text: 200 },
];

type Overflow = { text: string; tag: string; wrap: string; scrollWidth: number; clientWidth: number };

async function overflowingLeaves(page: import("@playwright/test").Page): Promise<Overflow[]> {
  return page.evaluate(() => {
    const out: Overflow[] = [];
    for (const element of document.querySelectorAll("body *")) {
      if (element.children.length !== 0) continue;
      const box = element.getBoundingClientRect();
      if (box.width < 4 || box.height < 4) continue;
      if (box.right <= 0 || box.left >= window.innerWidth) continue;
      if (element.closest('[aria-hidden="true"]')) continue;
      const style = getComputedStyle(element);
      if (style.overflowX !== "visible") continue;
      if (element.scrollWidth <= element.clientWidth + 1) continue;
      const range = document.createRange();
      range.selectNodeContents(element);
      const rects = [...range.getClientRects()];
      if (!rects.length) continue;
      const inkRight = Math.max(...rects.map((rect) => rect.right));
      const inkLeft = Math.min(...rects.map((rect) => rect.left));
      let clipper: Element | null = null;
      for (let node = element.parentElement; node && node !== document.body; node = node.parentElement) {
        if (getComputedStyle(node).overflowX !== "visible") {
          clipper = node;
          break;
        }
      }
      if (clipper) {
        const clipperBox = clipper.getBoundingClientRect();
        if (inkRight <= clipperBox.right + 1 && inkLeft >= clipperBox.left - 1) clipper = null;
      }
      if (clipper) continue;
      out.push({
        text: (element.textContent ?? "").trim().slice(0, 28),
        tag: element.tagName,
        wrap: style.overflowWrap,
        scrollWidth: element.scrollWidth,
        clientWidth: element.clientWidth,
      });
    }
    return out;
  });
}

for (const { route, width, text } of CASES) {
  test(`${route} at ${width} with ${text}% text draws no text outside its box`, async ({ page, browserName }) => {
    test.skip(browserName !== "chromium", "the browser font size is set over CDP, which is Chromium only");
    await page.setViewportSize({ width, height: 900 });
    const session = await page.context().newCDPSession(page);
    await session.send("Page.setFontSizes", { fontSizes: { standard: 32, fixed: 26 } });
    await page.goto(route, { waitUntil: "load" });
    await page.waitForTimeout(600);

    const all = await overflowingLeaves(page);
    const unreached = all.filter((hit) => hit.wrap === "normal");
    const stillOpen = all.filter((hit) => hit.wrap !== "normal");

    expect(
      unreached,
      `${unreached.length} elements on ${route} draw text outside their box because the wrap ` +
        `rule does not reach them: ${JSON.stringify(unreached)}. ` +
        `Separately, ${stillOpen.length} more overflow while already wrapping - those need a ` +
        `reflow and this spec does not cover them: ${JSON.stringify(stillOpen)}`,
    ).toEqual([]);
  });
}

/**
 * THE MUHURTHAM TEASER'S CARD FOOTER KEEPS A BOX WIDE ENOUGH FOR ITS WORD.
 *
 * Measured on b7323cd2 (the tree before 5d59bf67), /muhurtham and /en/muhurtham at 390 with the
 * browser's 200% text setting: the footer row had a 96px content box around a 103px Telugu word
 * (110px for "Confirm locally" on the English route), so the label broke mid-word. The cause was
 * four nested rem paddings doubling at once - section 326, panel 262, grid 162, card content 96 -
 * leaving 96px for a label that needs 103.
 *
 * The fix is a container query on the teaser: the panel hands padding back and the card content
 * goes to 176px. This spec measures the property, not the mechanism - a text box must be at least
 * as wide as its longest unbreakable run, whatever produces the width. It is scoped to the footer
 * row and to text that is not inside a control, because that is the row the fix repaired: at this
 * setting the card's own date and nakshatra lines, and the share button's label, still have boxes
 * narrower than their longest word, and this spec does not claim otherwise.
 *
 * Proved red on b7323cd2 (96 against 103 Telugu, 96 against 110 English, both routes) and green on
 * the fix.
 */
const MUHURTHAM_CASES = ["/muhurtham", "/en/muhurtham"];

type Squeezed = { text: string; contentW: number; longestRun: string; longestRunW: number };

for (const route of MUHURTHAM_CASES) {
  test(`${route} at 390 with 200% text keeps a box wide enough for the teaser footer's longest word`, async ({
    page,
    browserName,
  }) => {
    test.skip(browserName !== "chromium", "the browser font size is set over CDP, which is Chromium only");
    // The page's own chrome calls (auth state, vendor packages, the support launcher) are not what
    // this measures. Stub them so the run does not depend on whether anything answers on the
    // rewrite target, and so no unrelated 500 can be the reason this test fails.
    await page.route("**/api/**", (route) =>
      route.fulfill({ status: 200, contentType: "application/json", body: "{}" }),
    );
    await page.setViewportSize({ width: 390, height: 900 });
    const session = await page.context().newCDPSession(page);
    await session.send("Page.setFontSizes", { fontSizes: { standard: 32, fixed: 26 } });
    await page.goto(route, { waitUntil: "load" });
    await page.waitForTimeout(800);

    const measured = await page.evaluate(() => {
      const section = [...document.querySelectorAll("section[aria-label]")].find((candidate) =>
        /ముహూర్త|Muhurtham/i.test(candidate.getAttribute("aria-label") ?? ""),
      );
      if (!section) return { found: false, footers: 0, boxes: [] as Squeezed[] };

      // Measure a word in the leaf's own font, as real layout does, rather than guessing a width.
      const probe = document.createElement("span");
      probe.style.cssText = "position:absolute;left:-9999px;top:0;visibility:hidden;white-space:nowrap;";
      document.body.appendChild(probe);
      const runWidth = (element: Element, text: string) => {
        const style = getComputedStyle(element);
        probe.style.fontFamily = style.fontFamily;
        probe.style.fontSize = style.fontSize;
        probe.style.fontWeight = style.fontWeight;
        probe.style.fontStyle = style.fontStyle;
        probe.style.fontStretch = style.fontStretch;
        probe.style.letterSpacing = style.letterSpacing;
        probe.style.wordSpacing = style.wordSpacing;
        probe.style.textTransform = style.textTransform;
        probe.textContent = text;
        return probe.getBoundingClientRect().width;
      };

      const boxes: Squeezed[] = [];
      const footers = new Set<Element>();
      for (const button of section.querySelectorAll("button")) {
        if (button.parentElement) footers.add(button.parentElement);
      }
      for (const footer of footers) {
        for (const element of footer.querySelectorAll("*")) {
          if (element.children.length !== 0) continue;
          if (element.closest("button, a")) continue;
          const text = (element.textContent ?? "").trim();
          // A leaf without three letters is a glyph or a separator, not a word to hold.
          if ((text.match(/[\p{L}\p{N}]/gu) ?? []).length < 3) continue;
          const style = getComputedStyle(element);
          const contentW =
            element.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
          let longestRun = "";
          let longestRunW = 0;
          for (const word of text.split(/\s+/).filter(Boolean)) {
            const width = runWidth(element, word);
            if (width > longestRunW) {
              longestRunW = width;
              longestRun = word;
            }
          }
          boxes.push({
            text,
            contentW: Math.round(contentW),
            longestRun,
            longestRunW: Math.round(longestRunW),
          });
        }
      }
      probe.remove();
      return { found: true, footers: footers.size, boxes };
    });

    expect(measured.found, `the muhurtham teaser was not on ${route}`).toBe(true);
    expect(measured.footers, `the teaser on ${route} rendered no card footer, so nothing was measured`)
      .toBeGreaterThan(0);
    expect(measured.boxes.length, `no text leaf in a teaser card footer on ${route}`).toBeGreaterThan(0);

    const squeezed = measured.boxes.filter((box) => box.longestRunW > box.contentW + 1);
    expect(
      squeezed,
      `${squeezed.length} of ${measured.boxes.length} footer labels on ${route} have a content box ` +
        `narrower than their longest word: ${JSON.stringify(squeezed)}`,
    ).toEqual([]);
  });
}
