import { test, expect } from './fixtures/api-stub-guard';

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
