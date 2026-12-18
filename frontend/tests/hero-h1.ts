import type { Page } from "@playwright/test";

/**
 * What the home h1 is, rather than what it says.
 *
 * The headline is the most-read line on the site and it has been rewritten
 * twice. A spec that pins its words fails on every improvement, so these are
 * the properties that must hold whichever words are chosen: exactly one
 * headline, not empty, the largest text in the hero, and no more than two
 * rendered lines at the widths the hero was measured at. Two lines is the
 * decision, not a detail: a third line moves the button down the first screen
 * and turns a words change into a layout change.
 */
export type HeroH1 = {
  text: string;
  fontSize: number;
  largest: number;
  lines: number;
  lineHeight: number;
};

export async function heroH1(page: Page): Promise<HeroH1 | null> {
  return page.evaluate(() => {
    const el = document.querySelector(".wedding-editorial h1") as HTMLElement | null;
    if (!el) return null;
    const style = getComputedStyle(el);
    const fontSize = parseFloat(style.fontSize);
    const lineHeight = parseFloat(style.lineHeight) || fontSize * 1.2;
    const sizes = Array.from(document.querySelectorAll(".wedding-editorial *"))
      .filter((node) => (node as HTMLElement).offsetParent !== null)
      .map((node) => parseFloat(getComputedStyle(node).fontSize))
      .filter((size) => Number.isFinite(size));
    return {
      text: (el.innerText || "").trim(),
      fontSize,
      largest: Math.max(...sizes, 0),
      lines: Math.round(el.clientHeight / lineHeight),
      lineHeight,
    };
  });
}
