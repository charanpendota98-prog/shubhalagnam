import { test, expect } from './fixtures/api-stub-guard';
import { localeHref } from "./locale-href";

/** Two controls measured below AA on the live site on 19 December 2026, in a 32-page-load sweep:
 *
 *  - /channels, the Telegram listing pills. Ten per locale, white text on the pill's own fill
 *    #229ED9, 11px/700. #229ED9 against white is 3.02:1 and no gradient or shadow can rescue it,
 *    so the fill moved to a darker blue (#156F94, 5.63:1 resting, 4.83:1 under hover:brightness-110).
 *    The pill stays blue so it still reads as Telegram.
 *  - /matches, the "Apply saved preferences" pill. White text on from-amber-500 to-rose-600;
 *    the amber end was 2.15:1 and the rose end 4.70:1, and hover:brightness-105 lightens both,
 *    so both stops moved one step darker: from-amber-700 to-rose-700.
 *
 *  The instrument is the one the sweep used, with the fault that produced three false positives
 *  fixed: an element is judged on its own fill first, a gradient fill is judged against every one
 *  of its stops, a translucent fill composites its ancestors, and an ancestor gradient is a
 *  named skip rather than a pass or a failure. Colours are resolved by painting them in a canvas
 *  over black and over white, because Tailwind v4 emits lab() colours that a regex over rgb()
 *  reads as null - that null was how a readable green button was once called 1.06:1.
 */

const CONTRAST = `
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 1;
  const ctx = canvas.getContext('2d', {willReadFrequently: true});
  const paint = (colour, under) => {
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = under;
    ctx.fillRect(0, 0, 1, 1);
    ctx.fillStyle = colour;
    ctx.fillRect(0, 0, 1, 1);
    return ctx.getImageData(0, 0, 1, 1).data;
  };
  const parse = (s) => {
    if (!s || s === 'none') return null;
    const black = paint(s, '#000');
    const white = paint(s, '#fff');
    const a = 1 - (white[0] - black[0]) / 255;
    if (!isFinite(a) || a <= 0.001) return {r: 0, g: 0, b: 0, a: 0};
    return {r: black[0] / a, g: black[1] / a, b: black[2] / a, a};
  };
  const over = (t, b) => ({r: t.r * t.a + b.r * (1 - t.a), g: t.g * t.a + b.g * (1 - t.a), b: t.b * t.a + b.b * (1 - t.a), a: 1});
  const lum = (c) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  };
  const ratioOf = (a, b) => {
    const L1 = lum(a), L2 = lum(b);
    return Math.round(((Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05)) * 100) / 100;
  };
  const surfaceBehind = (el) => {
    let acc = null, node = el;
    while (node) {
      const cs = getComputedStyle(node);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') return {color: null, unresolved: true};
      const bg = parse(cs.backgroundColor);
      if (bg && bg.a > 0) acc = acc ? over(acc, bg) : bg;
      if (acc && acc.a >= 0.999) return {color: acc, unresolved: false};
      node = node.parentElement;
    }
    return {color: acc || {r: 255, g: 255, b: 255, a: 1}, unresolved: false};
  };
  const stopsOf = (image) =>
    [...image.matchAll(/rgba?\\([^)]+\\)|lab\\([^)]+\\)|oklch\\([^)]+\\)|color\\([^)]+\\)/g)]
      .map((m) => parse(m[0]))
      .filter(Boolean);
  // hover:brightness-* is a CSS filter, which paints the fill lighter without changing the
  // computed colour. Reading the colour alone would report the resting number and call the
  // hovered state checked, so the filter factor is applied to the surface before measuring.
  const brightnessOf = (cs) => {
    const m = String(cs.filter).match(/brightness\\(([\\d.]+)\\)/);
    return m ? parseFloat(m[1]) : 1;
  };
  const scaled = (c, f) => ({r: Math.min(255, c.r * f), g: Math.min(255, c.g * f), b: Math.min(255, c.b * f), a: c.a});
  const measure = (el) => {
    const cs = getComputedStyle(el);
    const f = brightnessOf(cs);
    const fg = parse(cs.color);
    if (!fg) return {ratio: null, skipped: 'unparseable colour ' + cs.color};
    if (cs.backgroundImage && cs.backgroundImage !== 'none') {
      const stops = stopsOf(cs.backgroundImage);
      if (!stops.length) return {ratio: null, skipped: 'own image with no readable stops'};
      const ratios = stops.map((s) => ratioOf(fg, scaled(s, f)));
      return {ratio: Math.min(...ratios), stops: ratios, on: 'own gradient'};
    }
    const own = parse(cs.backgroundColor);
    if (own && own.a >= 0.999) return {ratio: ratioOf(fg, scaled(own, f)), on: 'own fill'};
    const behind = surfaceBehind(el.parentElement || el);
    if (behind.unresolved) return {ratio: null, skipped: 'gradient or image behind'};
    const bg = own && own.a > 0 ? over(own, behind.color) : behind.color;
    return {ratio: ratioOf(fg, scaled(bg, f)), on: 'ancestor fill'};
  };
`;

type Measured = {
  ratio: number | null;
  skipped?: string;
  on?: string;
  stops?: number[];
};

async function measureOne(
  locator: import("@playwright/test").Locator,
): Promise<Measured> {
  return locator.evaluate((el, src) => {
    const run = new Function("el", `${src}; return measure(el);`);
    return run(el) as Measured;
  }, CONTRAST);
}

// Ten Telegram pills per locale today. Pinned so a pill that disappears (or an eleventh that
// arrives) is a visible change rather than a silent reduction in what this test covers.
const TELEGRAM_PILLS = 10;

for (const lang of ["te", "en"] as const) {
  for (const width of [390, 1280]) {
    test(`Telegram listing pills are readable ${lang} ${width}`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
      await page.goto(localeHref("/channels", lang));
      // By destination, not by copy. The pill's aria-label carries the English word
      // "Telegram" in both locales, so the Telugu alternative was dead weight that looked
      // locale-aware and the i18n guard was right to name it. Every Telegram listing link
      // points at t.me, which no copy change can break.
      const pills = page.locator('a[href*="t.me/"]');
      await expect(pills).toHaveCount(TELEGRAM_PILLS);
      for (let i = 0; i < TELEGRAM_PILLS; i++) {
        const pill = pills.nth(i);
        const label = (await pill.getAttribute("aria-label")) || `pill ${i}`;
        const rest = await measureOne(pill);
        expect(
          rest.skipped,
          `pill ${i} (${label}) was skipped: ${rest.skipped}`,
        ).toBeUndefined();
        expect(
          rest.ratio,
          `pill ${i} (${label}) resting contrast`,
        ).toBeGreaterThanOrEqual(4.5);
        // hover:brightness-110 lightens the fill, so the hovered state is measured too rather
        // than assumed to be the same number.
        await pill.hover();
        // The pill transitions on hover; measuring mid-transition would report the resting
        // number and quietly claim the hovered state was checked.
        await page.waitForTimeout(300);
        const hovered = await measureOne(pill);
        expect(
          hovered.ratio,
          `pill ${i} (${label}) hovered contrast`,
        ).toBeGreaterThanOrEqual(4.5);
        console.log(
          `MEASURED telegram pill ${i} ${lang} ${width}: rest ${rest.ratio}:1 hover ${hovered.ratio}:1 (${label})`,
        );
      }
    });

    test(`apply-saved-preferences pill is readable ${lang} ${width}`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
      // The gate has no backend, so the search envelope is supplied here: an empty but valid
      // page keeps the filter bar rendered instead of the sign-in teaser or an error state.
      await page.route("**/api/search**", (r) =>
        r.fulfill({
          json: {
            success: true,
            rows: [],
            total: 0,
            next_offset: 0,
            personal_filter_note: "",
          },
        }),
      );
      await page.route("**/api/**", (r) =>
        r.fulfill({ json: { success: true } }),
      );
      await page.goto(localeHref("/matches", lang));
      // The pill lives inside the "Quick filters" disclosure; open it the way a visitor does.
      const quick = page.locator("details.matches-quick-tools").first();
      await expect(quick).toHaveCount(1);
      if (!(await quick.evaluate((d) => d.hasAttribute("open")))) {
        await page
          .locator("details.matches-quick-tools summary")
          .first()
          .click();
      }
      const pill = page.getByRole("button", {
        name: lang === "te" ? /నా సేవ్ చేసిన ప్రిఫరెన్సెస్/ : /Apply saved preferences/,
      });
      await expect(pill).toHaveCount(1);
      const rest = await measureOne(pill);
      expect(
        rest.skipped,
        `the apply pill was skipped: ${rest.skipped}`,
      ).toBeUndefined();
      expect(
        rest.on,
        "the apply pill is expected to carry its own gradient",
      ).toBe("own gradient");
      // Both ends of the gradient, not only the one that used to pass.
      expect(
        rest.stops?.length,
        "the gradient should have two colour stops",
      ).toBe(2);
      expect(
        rest.ratio,
        `worst gradient stop (stops ${JSON.stringify(rest.stops)})`,
      ).toBeGreaterThanOrEqual(4.5);
      await pill.hover();
      await page.waitForTimeout(300);
      const hovered = await measureOne(pill);
      expect(
        hovered.ratio,
        `worst gradient stop while hovered (stops ${JSON.stringify(hovered.stops)})`,
      ).toBeGreaterThanOrEqual(4.5);
      console.log(
        `MEASURED apply pill ${lang} ${width}: rest stops ${JSON.stringify(rest.stops)} hover stops ${JSON.stringify(hovered.stops)}`,
      );
    });
  }
}
