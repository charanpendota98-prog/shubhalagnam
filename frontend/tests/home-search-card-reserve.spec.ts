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

/**
 * Everything ABOVE the card, in document order, with the y and height it paints at.
 *
 * The five tracked boxes say the card moved, but not what moved it: a parent that grows moves the
 * card and its four tracked children by the same delta, which reads as five mismatches and names
 * nothing. This walks the elements that precede the card in the document so a red run can compare
 * the same list in both states, topmost first - the first line is the element that actually moved.
 */
async function aboveCard(page: Page) {
  return page.evaluate(() => {
    const card = document.querySelector(".home-search-card");
    const nodes: { tag: string; cls: string; y: number; h: number }[] = [];
    if (!card) return { scrollHeight: document.documentElement.scrollHeight, nodes };
    for (const el of Array.from(document.querySelectorAll("*"))) {
      if (el === card) break;
      if (!(el.compareDocumentPosition(card) & Node.DOCUMENT_POSITION_FOLLOWING)) continue;
      const r = el.getBoundingClientRect();
      if (r.height < 1 || r.width < 1) continue;
      nodes.push({
        tag: el.tagName.toLowerCase(),
        // getAttribute, not .className: on an SVG element className is an SVGAnimatedString and
        // would print as "[object SVGAnimatedString]".
        cls: String(el.getAttribute("class") || "").replace(/\s+/g, " ").trim().slice(0, 48),
        y: Math.round(r.y + window.scrollY),
        h: Math.round(r.height),
      });
    }
    return { scrollHeight: document.documentElement.scrollHeight, nodes };
  });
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
  // The baseline in the test body is taken after document.fonts.ready, so a cut state has to be
  // taken in that same state or the comparison measures the font swap rather than the card. A font
  // is the one subresource `load` does not wait for: it is requested by layout, not by the parser,
  // so at the load event document.fonts.status can still be "loading" and the text above the card
  // can still be the fallback. That is what failed PR 839: a docs-only tree, five boxes 19px low,
  // and the byte-identical spec green on the previous tree, because the cut side lost a race the
  // baseline cannot lose. Same race, same 3000ms cap, and it says which happened, so a green here
  // is still evidence about the font.
  //
  // If the wait times out, this THROWS instead of comparing. A cut state still pre-swap against a
  // post-swap baseline is the comparison this wait exists to prevent, and reporting it as "five
  // boxes moved" is what cost an hour across three lanes on a docs-only tree: the number was real,
  // the cause was a measurement moment, and the message named neither. Measured in the wrong state
  // is not measured, so the failure says so at the assertion, with the cut named.
  //
  // WHAT THIS SPEC DOES NOT CLAIM, and must not be read as claiming: it is not a CLS or
  // layout-shift guard, and with both ends measured post-swap it no longer reports a shift that
  // happens on font load. A green here says the card's geometry is independent of where the markup
  // is truncated, not that fonts cannot move the page. The font's own behaviour (which face is
  // used, font-display: swap) is held by tests/telugu-font.spec.ts, and the home page's
  // layout-shift work is held by tests/home-hero-section-reserve.spec.ts, which is where a shift on
  // font load would have to be asserted deliberately, with a threshold. If a later tidy-up reads
  // this wait as redundant and deletes it, the two ends stop being comparable again.
  const fontWait = await page.evaluate(async () => {
    const timeout = new Promise<string>((resolve) => setTimeout(() => resolve("timeout after 3000ms"), 3000));
    const ready = document.fonts.ready.then(() => "loaded");
    return Promise.race([ready, timeout]);
  });
  const fontStatus = await page.evaluate(() => document.fonts.status);
  const cutName = `${at.marker}${at.then ?? ""}`;
  console.log(`cut ${cutName}: fonts ${fontWait}, status ${fontStatus}`);
  if (fontWait !== "loaded") {
    throw new Error(
      `cut ${cutName}: the cut state could not be settled within 3000ms (document.fonts.status "${fontStatus}"), ` +
        "so it and the settled baseline are in different font states and any geometry comparison here would " +
        "measure the font swap rather than the card. Nothing was compared for this state.",
    );
  }
}

test.describe("home search card holds its shape while the markup is still arriving", () => {
  test.use({ javaScriptEnabled: false, viewport: { width: 1280, height: 900 } });

  test("every partial state measures the settled card", async ({ page }) => {
    await page.goto("/", { waitUntil: "load" });
    // The baseline must be the POST-swap layout, because that is what a visitor sees and what the cut
    // states are measured against. document.fonts.status is still "loading" at the load event
    // (measured on a production build at 1280x900: 6 faces registered, "loaded" about a second
    // later), so measuring immediately compared a pre-swap page with cut states captured after their
    // own loads - a comparison that lands differently depending on how fast the font arrives.
    // Guarded by a timeout so a font that never resolves cannot hang a shard, and it says which
    // happened so a green run is still evidence about the font.
    const fontWait = await page.evaluate(async () => {
      const timeout = new Promise<string>((resolve) => setTimeout(() => resolve("timeout after 3000ms"), 3000));
      const ready = document.fonts.ready.then(() => "loaded");
      return Promise.race([ready, timeout]);
    });
    console.log(`settled baseline: fonts ${fontWait}, status ${await page.evaluate(() => document.fonts.status)}`);

    const settled = await boxes(page);
    for (const b of BOXES) expect(settled[b], `settled ${b}`).not.toBeNull();
    const settledAbove = await aboveCard(page);

    const states: { name: string; at: { marker: string; then?: string; plus?: number } }[] = [
      ...CUTS.map((marker) => ({ name: marker, at: { marker } })),
      ...INSIDE.flatMap((marker) => [
        { name: `${marker} inside legend`, at: { marker, then: "<legend>", plus: 8 } },
        { name: `${marker} before label grid`, at: { marker, then: "<div>" } },
      ]),
    ];

    const moved: string[] = [];
    let dump: string[] = [];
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
        const [gy, gh] = got[b]!;
        const [sy, sh] = settled[b]!;
        if (gy === sy && gh === sh) continue;
        // Name the box, both y values and the delta in pixels, because "53 mismatches" told three
        // people three different things: a count cannot say whether the card moved, grew, or both,
        // and it cannot say by how much. One line per moved box, delta first.
        const dy = gy - sy;
        const dh = gh - sh;
        moved.push(
          `cut ${state.name}: ${b} is ${dy === 0 ? "at the same y as" : `${Math.abs(dy)}px ${dy > 0 ? "BELOW" : "ABOVE"}`}` +
          ` (cut y ${gy}, settled y ${sy})` +
          (dh === 0 ? ", height unchanged" : `, height ${dh > 0 ? "+" : ""}${dh}px (cut ${gh}, settled ${sh})`),
        );
      }
      // One dump, on the first state that moved anything: every element above the card, in document
      // order, so the topmost thing that changed is the first line of the output.
      if (moved.length > 0 && dump.length === 0) {
        const cutAbove = await aboveCard(p);
        const lines: string[] = [];
        let rest = 0;
        const push = (line: string) => {
          if (lines.length < 20) lines.push(line);
          else rest += 1;
        };
        // Keyed by tag + class + ordinal, not by index: an element that exists in one state and not
        // the other would otherwise shift every index after it and turn one absence into a page of
        // noise. Keyed, an absence is reported as an absence.
        const keyed = (list: { tag: string; cls: string; y: number; h: number }[]) => {
          const seen = new Map<string, number>();
          const map = new Map<string, { tag: string; cls: string; y: number; h: number }>();
          for (const n of list) {
            const base = `${n.tag}|${n.cls}`;
            const i = (seen.get(base) ?? 0) + 1;
            seen.set(base, i);
            map.set(`${base}|${i}`, n);
          }
          return map;
        };
        const settledMap = keyed(settledAbove.nodes);
        const cutMap = keyed(cutAbove.nodes);
        const name = (n: { tag: string; cls: string }) =>
          `${n.tag}${n.cls ? "." + n.cls.split(" ").slice(0, 3).join(".") : ""}`;
        for (const [k, a] of settledMap) {
          const b = cutMap.get(k);
          if (!b) { push(`${name(a)} y ${a.y} settled, ABSENT at this cut (height ${a.h})`); continue; }
          if (a.y === b.y && a.h === b.h) continue;
          const dy = b.y - a.y;
          const dh = b.h - a.h;
          push(
            `${name(a)} y ${b.y} vs settled ${a.y} (${dy > 0 ? "+" : ""}${dy}px)` +
              `, height ${b.h} vs ${a.h}${dh === 0 ? "" : ` (${dh > 0 ? "+" : ""}${dh}px)`}`,
          );
        }
        for (const [k, b] of cutMap) {
          if (settledMap.has(k)) continue;
          push(`${name(b)} ABSENT in the settled page, present at this cut at y ${b.y} (height ${b.h})`);
        }
        dump = [
          `above the card at cut ${state.name}: document scrollHeight ${cutAbove.scrollHeight} vs settled ${settledAbove.scrollHeight}`,
          `  ${settledAbove.nodes.length} elements above the card settled, ${cutAbove.nodes.length} at this cut`,
          ...lines.map((l) => "  " + l),
          ...(rest ? [`  ...and ${rest} more elements above the card differ`] : []),
        ];
        console.log(dump.join("\n"));
      }
      await ctx.close();
    }
    // Every state that moved is named with both numbers, so a red run reads as a list of cuts rather
    // than one "not equal" that hides the rest.
    expect(
      moved,
      `${moved.length} box measurements moved against the settled card - read the first line for which box and how far` +
        (dump.length ? `\n\n${dump.join("\n")}` : ""),
    ).toEqual([]);
  });
});
