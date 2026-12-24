import { test, expect, type Page } from "@playwright/test";

/**
 * The home search card's inside, held from the first frame.
 *
 * The card's BOX is reserved in globals.css (min-height 455 / 417 by width band). Its INSIDE was not:
 * the form is a four-column grid with align-items:end, so each cell's top is the row's bottom minus
 * that cell's own height. When the card's markup arrives in more than one chunk - which is what a
 * cold, throttled load does - the age fieldset (the tallest cell, 108) can land a frame after the
 * cells beside it. The row then grows from 82 to 108 with the others already painted, and bottom
 * aligned that moves who and caste DOWN 26 and pulls the age fieldset UP into place in the same
 * frame. Measured on 7059c995 at 1280: age 843 to 816, who 816 to 842, caste 822 to 848.
 *
 * A fieldset that paints before its own legend and labels have parsed has a second version of the
 * same problem inside itself: it is a few pixels tall and then grows upward in the bottom-aligned
 * row. That is why the cuts below include points INSIDE both fieldsets' legends and label blocks,
 * not only at element boundaries - a boundary-only test passes without the fieldset reserve and
 * misses the state that exposed it.
 *
 * The assertion is geometry, not a CLS number: every partially-parsed state must measure the same
 * five boxes as the fully-parsed card. Truncating the document is how the race is made
 * deterministic - the same build, the same stylesheet, only the markup boundary moved.
 */

const CUTS = [
  "home-search-card__who",
  "home-search-card__caste",
  "home-search-card__range--age",
  "home-search-card__range--height",
  "home-search-card__place",
  "home-search-card__district",
  "home-search-card__submit",
  "home-search-card__chips",
  "home-search-card__safety",
] as const;

// Inside the fieldsets: after `<legend>` opens, and where the label grid begins.
const INSIDE = ["home-search-card__range--age", "home-search-card__range--height"] as const;

const BOXES = [
  ".home-search-card",
  ".home-search-card__who",
  ".home-search-card__caste",
  ".home-search-card__range--age",
  ".home-search-card__range--height",
] as const;

async function boxes(page: Page) {
  return page.evaluate((sels) => {
    const out: Record<string, [number, number] | null> = {};
    for (const s of sels) {
      const el = document.querySelector(s);
      if (!el) { out[s] = null; continue; }
      const r = el.getBoundingClientRect();
      out[s] = [Math.round(r.y + window.scrollY), Math.round(r.height)];
    }
    return out;
  }, BOXES as unknown as string[]);
}

/** Load the home page with the document cut at `at` (a marker, or a marker plus an offset). */
async function loadCut(page: Page, at: { marker: string; then?: string; plus?: number }) {
  await page.route("**/*", async (route) => {
    const req = route.request();
    if (!req.isNavigationRequest() || req.frame() !== page.mainFrame()) return route.continue();
    const res = await route.fetch();
    const body = await res.text();
    const base = body.indexOf(at.marker);
    const i = at.then ? body.indexOf(at.then, base) : base;
    if (i < 0) return route.fulfill({ response: res, body });
    await route.fulfill({ response: res, body: body.slice(0, i + (at.plus || 0)) });
  });
  await page.goto("/", { waitUntil: "load" });
  await page.unroute("**/*");
}

test.describe("home search card holds its shape while the markup is still arriving", () => {
  test.use({ javaScriptEnabled: false, viewport: { width: 1280, height: 900 } });

  test("every partial state measures the settled card", async ({ page }) => {
    await page.goto("/", { waitUntil: "load" });
    const settled = await boxes(page);
    for (const b of BOXES) expect(settled[b], `settled ${b}`).not.toBeNull();

    const states: { name: string; at: { marker: string; then?: string; plus?: number } }[] = [
      ...CUTS.map((marker) => ({ name: marker, at: { marker } })),
      ...INSIDE.flatMap((marker) => [
        { name: `${marker} inside legend`, at: { marker, then: "<legend>", plus: 8 } },
        { name: `${marker} before label grid`, at: { marker, then: "<div>" } },
      ]),
    ];

    const moved: string[] = [];
    for (const state of states) {
      const ctx = await page.context().browser()!.newContext({ javaScriptEnabled: false, viewport: { width: 1280, height: 900 } });
      const p = await ctx.newPage();
      await loadCut(p, state.at);
      const got = await boxes(p);
      const seen = BOXES.filter((b) => got[b] !== null)
        .map((b) => `${b.replace(".home-search-card", "card")}=${got[b]![0]}/${got[b]![1]}`)
        .join(" ");
      // Printed for every state, so a red run names the cut and both numbers instead of "not equal".
      console.log(`cut ${state.name}: ${seen}`);
      for (const b of BOXES) {
        if (got[b] === null) continue; // not in the document yet at this cut
        if (got[b]![0] !== settled[b]![0] || got[b]![1] !== settled[b]![1]) {
          moved.push(`cut ${state.name}: ${b} = y/height ${got[b]![0]}/${got[b]![1]}, settled card has ${settled[b]![0]}/${settled[b]![1]}`);
        }
      }
      await ctx.close();
    }
    // Every state that moved is named with both numbers, so a red run reads as a list of cuts rather
    // than one "not equal" that hides the rest.
    expect(moved, `${moved.length} partial states do not match the settled card`).toEqual([]);
  });
});
