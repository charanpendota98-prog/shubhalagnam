import { test, expect } from "@playwright/test";
import { BOTTOM_NAV } from "../src/lib/bottom-nav";

/**
 * The bottom bar, measured at the reader's text size.
 *
 * TWO WAYS A READER ENLARGES TEXT, and they are not the same layout:
 *
 *   1. Browser zoom (200% text on a 320px phone is a 160 CSS-px viewport at
 *      device scale 2), because the browser zooms the layout rather than only
 *      the font. The "zoom" block below.
 *   2. A larger root font size — the text-only setting, and what this site's
 *      rem-based labels follow. The labels are set in rem on purpose, so the
 *      root font doubling is a real layout the bar has to hold. The "200% of the
 *      root font" block below, which is the one that failed: at 20px labels the
 *      five full English labels are 488.00px (70.89 + 99.03 + 108.45 + 114.16 +
 *      95.47) against 366px of room at 390, so they wrapped mid-word —
 *      "Matc/hes", "Paym/ents".
 *
 * Bumping the root font-size does NOT reproduce the zoom case, and a zoomed
 * viewport does not reproduce the root-font case. Both are checked, separately,
 * for that reason.
 *
 * The assertions are geometry, not pixels: no two label boxes intersect, no
 * label box extends past the bar, no label is clipped, and (English, at 200%)
 * every label is on one line. A screenshot diff would fail on any pixel and
 * prove nothing about this defect.
 *
 * The last assertion in each block is the one that keeps the fix honest: the
 * accessible name is still the FULL label, because a shortened visible label
 * with a shortened accessible name is the same defect as a truncated one.
 */

const LANGS = [
  { lang: "te", path: "/" },
  { lang: "en", path: "/en/" },
] as const;

/** Root font at 200%, applied before the app boots so the bar's first paint is
 *  already at the reader's size — the same thing a text-only setting does. */
const rootFont200 = () => {
  const apply = () => {
    if (document.documentElement) document.documentElement.style.setProperty("font-size", "32px", "important");
  };
  apply();
  document.addEventListener("DOMContentLoaded", apply);
  setTimeout(apply, 0);
  setTimeout(apply, 200);
};

async function openBar(page: import("@playwright/test").Page, lang: string, path: string) {
  await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
  await page.goto(path, { waitUntil: "load" });
  const nav = page.locator(".mobile-bottom-nav");
  await expect(nav).toBeVisible();
  return nav;
}

const measure = (el: Element) => {
  const bar = el.getBoundingClientRect();
  const labels = [...el.querySelectorAll(".mv-bnav-label")].map((s) => {
    const r = s.getBoundingClientRect();
    /* The tap target is the link the label sits in, not the label itself: a
       label that fits says nothing about whether a thumb can hit it. */
    const ir = s.parentElement!.getBoundingClientRect();
    const cs = getComputedStyle(s);
    const lineHeight = parseFloat(cs.lineHeight) || 0;
    const shortEl = s.querySelector(".mv-bnav-label__short");
    const fullEl = s.querySelector(".mv-bnav-label__full");
    /* The painted word's own width, measured on a nowrap clone of this label: if
       it is wider than the box that holds it, the word is breaking mid-glyph,
       whatever the line count says. That is the assertion this whole change is
       built to satisfy, so it is measured directly rather than inferred. */
    const probe = s.cloneNode(true) as HTMLElement;
    probe.style.cssText = "position:absolute;left:0;top:0;visibility:hidden;white-space:nowrap;width:auto;max-width:none;display:inline-block;padding:0;";
    s.parentElement!.appendChild(probe);
    const wordWidth = probe.getBoundingClientRect().width;
    probe.remove();
    return {
      wordWidth,
      boxWidth: r.width,
      text: (s.textContent || "").trim(),
      shown: shortEl && getComputedStyle(shortEl).display !== "none" ? (shortEl.textContent || "").trim() : (fullEl?.textContent || "").trim(),
      left: r.left,
      right: r.right,
      top: r.top,
      bottom: r.bottom,
      itemWidth: ir.width,
      itemHeight: ir.height,
      lines: lineHeight ? Math.round((r.height / lineHeight) * 10) / 10 : 0,
      clipped: s.scrollWidth > s.clientWidth + 1 || s.scrollHeight > s.clientHeight + 1,
    };
  });
  return { barLeft: bar.left, barRight: bar.right, barHeight: bar.height, labels };
};

/** No painted word may be wider than the box that holds it: a word that is
 *  breaks inside itself, which is the defect this work exists to remove. */
function wordsThatDoNotFit(labels: ReturnType<typeof measure>["labels"]) {
  return labels.filter((l) => l.wordWidth > l.boxWidth + 0.5).map((l) => `${l.shown} (${l.wordWidth.toFixed(1)} in ${l.boxWidth.toFixed(1)})`);
}

/** The tap target, not the word. In compact mode the item is sized by its own
 *  word, so "Pay" and "You" were 38.55px and 39.13px wide at 200% text against
 *  75.59px at normal text - two of five targets under 44px in the one bar that
 *  exists for readers who enlarge text. WCAG 2.5.8's 24px is the floor for a
 *  mouse; 44px is the floor for a thumb. */
function targetsUnder44(labels: ReturnType<typeof measure>["labels"]) {
  return labels
    .filter((l) => l.itemWidth < 44 - 0.01 || l.itemHeight < 44 - 0.01)
    .map((l) => `${l.shown} (${l.itemWidth.toFixed(2)}x${l.itemHeight.toFixed(2)})`);
}

function overlaps(labels: ReturnType<typeof measure>["labels"]) {
  const found: string[] = [];
  for (let i = 1; i < labels.length; i += 1) {
    const a = labels[i - 1];
    const b = labels[i];
    const sharesLine = b.top < a.bottom - 0.5 && b.bottom > a.top + 0.5;
    if (sharesLine && b.left < a.right - 1) found.push(`${a.text} / ${b.text}`);
  }
  return found;
}

test.describe("at 200% of the root font", () => {
  for (const width of [390, 320]) {
    for (const { lang, path } of LANGS) {
      test(`the bar holds its five labels at ${width} ${lang}`, async ({ page }) => {
        await page.setViewportSize({ width, height: 844 });
        await page.addInitScript(rootFont200);
        const nav = await openBar(page, lang, path);
        const m = await nav.evaluate(measure);

        expect(m.labels.length, "the bar has its five labels").toBe(5);
        expect(await page.evaluate(() => getComputedStyle(document.documentElement).fontSize), "the root font really is 200%").toBe("32px");

        const outside = m.labels
          .filter((l) => l.left < m.barLeft - 0.5 || l.right > m.barRight + 0.5)
          .map((l) => `${l.text} (${Math.round(l.left)}-${Math.round(l.right)} outside ${Math.round(m.barLeft)}-${Math.round(m.barRight)})`);
        expect(outside, "no label may run past the bar's edge").toEqual([]);
        expect(m.labels.filter((l) => l.clipped).map((l) => l.text), "no label may be clipped inside its own box").toEqual([]);
        expect(overlaps(m.labels), "no two labels may overlap").toEqual([]);
        expect(wordsThatDoNotFit(m.labels), "every painted word fits the box that holds it - a word wider than its box is a word broken mid-glyph").toEqual([]);

        if (lang === "en") {
          /* The compact set is the fix: every English label on one line at the
             size the reader asked for, and the visible word is the compact one
             from bottom-nav.ts rather than a truncation of the full one. */
          expect(m.labels.filter((l) => l.lines > 1.1).map((l) => l.text), "no English label may wrap at 200% text").toEqual([]);
          expect(m.labels.map((l) => l.shown)).toEqual(BOTTOM_NAV.map((item) => item.enCompact));
        } else {
          /* Telugu paints the naming lane's trims at this size and keeps its
             wrap, because సంబంధాలు has no shorter form; what must hold is that
             it is still legible, inside the bar, and unclipped. */
          expect(m.labels.map((l) => l.shown)).toEqual(BOTTOM_NAV.map((item) => item.teCompact));
        }

        /* THE NAME CONTAINS THE PAINTED WORD. That is the rule, and it resolves
           both kinds of short label without a special case: where the short word
           is a prefix of the full label the name is the full label, which
           contains what is on screen and says more; where it replaces the label
           the painted word is the name, because the full label does not contain
           it. A name shorter than the painted word is the failure - a
           voice-control user could not reach the link by the word they see. */
        const links = nav.locator("a");
        for (let i = 0; i < BOTTOM_NAV.length; i += 1) {
          const item = BOTTOM_NAV[i];
          const painted = m.labels[i].shown;
          const full = lang === "te" ? item.te : item.en;
          const short = lang === "te" ? item.teCompact : item.enCompact;
          const expected = full.includes(short) ? full : short;
          expect(expected.includes(painted), `the name "${expected}" contains the painted word "${painted}"`).toBe(true);
          await expect(links.nth(i), `accessible name of the ${painted} tab`).toHaveAccessibleName(expected);
        }

        /* And the thing the word fitting does not tell you: whether a thumb can
           hit it. The floor and the row's trimmed padding are the same fix, so
           both are asserted here - 44px boxes, and neighbours far enough apart
           that a 44px target is actually selectable at 320 (3.69px apart with
           the old padding, 6.87px with it). */
        expect(targetsUnder44(m.labels), "every tab is a 44px target at 200% text").toEqual([]);
      });
    }
  }

  test("the page does not gain horizontal scroll at 390 en", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.addInitScript(rootFont200);
    await openBar(page, "en", "/en/");
    expect(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)).toBe(false);
  });
});

test.describe("Telugu with 200% text", () => {
  /* Five whole Telugu words fit 390 (336.26px in 366px) but the slack divides into
     11.88px between items - enough to separate words in a sentence, not
     destinations in a bar - and a gap wide enough to separate them is 80px where
     there are 29.7. So both widths take a second row: three items above, two
     below, each word whole, the bar taller. English fits one row at both widths
     and is asserted to stay there above, so this path is Telugu only. */
  for (const width of [390, 320]) {
    test(`the bar takes a second row rather than a dense band at ${width}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 844 });
      await page.addInitScript(rootFont200);
      const nav = await openBar(page, "te", "/");
      const m = await nav.evaluate(measure);

      expect(m.labels.map((l) => l.shown)).toEqual(BOTTOM_NAV.map((item) => item.teCompact));
      expect(wordsThatDoNotFit(m.labels), "no Telugu word may break mid-glyph").toEqual([]);
      expect(m.labels.filter((l) => l.lines > 1.1).map((l) => l.shown), "every word on its own single line").toEqual([]);
      expect(overlaps(m.labels), "no two labels may overlap").toEqual([]);
      expect(Math.round(m.barHeight), "the bar grew to hold the second row").toBeGreaterThan(65);

      /* Three above, two below, in that order: the three heaviest words on the
         first row, so the second row does not read as an afterthought. */
      const firstRow = m.labels.filter((l) => Math.abs(l.top - m.labels[0].top) < 1);
      expect(firstRow.length, "three items on the first row").toBe(3);
      const secondRow = m.labels.filter((l) => l.top > m.labels[0].bottom - 1);
      expect(secondRow.length, "two items on the second row").toBe(2);

      /* The icons stay above their own words across the split: the second row is
         two items where the first is three, and it must not read as a different
         component. Each item's icon is horizontally centred over its own label. */
      const centred = await nav.evaluate(() => {
        const out: string[] = [];
        for (const a of [...document.querySelectorAll(".mobile-bottom-nav a")]) {
          const icon = a.querySelector("svg")!.getBoundingClientRect();
          const label = a.querySelector(".mv-bnav-label")!.getBoundingClientRect();
          if (Math.abs((icon.left + icon.right) / 2 - (label.left + label.right) / 2) > 1) out.push((a.textContent || "").trim());
        }
        return out;
      });
      expect(centred, "every icon is centred over its own label").toEqual([]);
    });
  }

  /* The blast radius of the 13em threshold, pinned: a reader at 125% on a 390
     phone keeps one row, because there the five words are 210px in 375. */
  test("at 125% on a 390 phone the Telugu bar stays on one row", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.addInitScript(() => {
      const apply = () => { if (document.documentElement) document.documentElement.style.setProperty("font-size", "20px", "important"); };
      apply(); document.addEventListener("DOMContentLoaded", apply); setTimeout(apply, 0); setTimeout(apply, 200);
    });
    const nav = await openBar(page, "te", "/");
    const m = await nav.evaluate(measure);
    const firstRow = m.labels.filter((l) => Math.abs(l.top - m.labels[0].top) < 1);
    expect(firstRow.length, "all five on one row at 125%").toBe(5);
    expect(wordsThatDoNotFit(m.labels), "no word broken at 125%").toEqual([]);
  });
});

test.describe("at 200% zoom", () => {
  test.use({ viewport: { width: 160, height: 350 }, deviceScaleFactor: 2 });

  for (const { lang, path } of LANGS) {
    test(`every bottom-bar label stays inside the bar ${lang}`, async ({ page }) => {
      const nav = await openBar(page, lang, path);
      const m = await nav.evaluate(measure);

      expect(m.labels.length, "the bar has its five labels").toBe(5);

      const outside = m.labels
        .filter((l) => l.left < m.barLeft - 0.5 || l.right > m.barRight + 0.5)
        .map((l) => `${l.text} (${Math.round(l.left)}-${Math.round(l.right)} outside ${Math.round(m.barLeft)}-${Math.round(m.barRight)})`);
      expect(outside, "no label may run past the bar's edge").toEqual([]);

      expect(
        m.labels.filter((l) => l.clipped).map((l) => l.text),
        "no label may be clipped inside its own box",
      ).toEqual([]);

      expect(overlaps(m.labels), "no two labels may overlap").toEqual([]);
      expect(wordsThatDoNotFit(m.labels), "every painted word fits the box that holds it").toEqual([]);

      /* The 44px floor is deliberately gated off at this width - five of them
         are 220px of a 156px row - so what has to hold instead is that no item
         runs past the bar's edge. That is the trade the min-content floor makes,
         and it is the reason the floor could not be unconditional. */
      const itemsOutside = await nav.evaluate(() => {
        const bar = document.querySelector(".mobile-bottom-nav")!.getBoundingClientRect();
        return [...document.querySelectorAll(".mobile-bottom-nav .mv-bnav-item")].filter((a) => {
          const r = a.getBoundingClientRect();
          return r.left < bar.left - 0.5 || r.right > bar.right + 0.5;
        }).length;
      });
      expect(itemsOutside, "no tab may run past the bar's edge at 200% zoom").toBe(0);
    });
  }
});

test.describe("at the reader's normal text size", () => {
  test.use({ viewport: { width: 390, height: 844 } });

  for (const { lang, path } of LANGS) {
    test(`the bar is unchanged at normal size ${lang}`, async ({ page }) => {
      const nav = await openBar(page, lang, path);
      const m = await nav.evaluate(measure);

      /* The fix must not buy 200% legibility by changing the bar a normal reader
         sees: same 65px bar, same single line, nothing moved — and the same five
         full labels, not the compact set. */
      expect(Math.round(m.barHeight), "the bar is 65px at normal text").toBe(65);
      expect(overlaps(m.labels), "no two labels may overlap at normal text").toEqual([]);
      expect(
        m.labels.filter((l) => l.clipped).map((l) => l.text),
        "no label may be clipped at normal text",
      ).toEqual([]);
      expect(wordsThatDoNotFit(m.labels), "every painted word fits the box that holds it").toEqual([]);
      /* The floor is inside a container query that only matches at large text,
         so the default bar is still five even fifths of the row. */
      expect(m.labels.map((l) => Math.round(l.itemWidth)), "each tab is an even fifth of the row").toEqual([76, 76, 76, 76, 76]);
      expect(m.labels.map((l) => l.shown)).toEqual(BOTTOM_NAV.map((item) => (lang === "te" ? item.te : item.en)));
      /* At the size a member reads by default, the name is the label they see. */
      const links = nav.locator("a");
      for (let i = 0; i < BOTTOM_NAV.length; i += 1) {
        await expect(links.nth(i)).toHaveAccessibleName(lang === "te" ? BOTTOM_NAV[i].te : BOTTOM_NAV[i].en);
      }
    });
  }
});
