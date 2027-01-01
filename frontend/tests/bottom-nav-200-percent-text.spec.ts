import { test, expect } from './fixtures/api-stub-guard';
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
 *
 * TELUGU PAINTS ONE WORD PER TAB AT BOTH SIZES. Its labels are not a large-text
 * set: a tab that renames itself when the reader enlarges their text splits one
 * destination into two words, so the Telugu strings are the tab's word and both
 * fields carry it (asserted below on the data, and asserted at 100% and at 200%
 * as the painted label). With జోడీలు for the matches tab the five painted words
 * at 200% are 290.60px (50.20 + 59.60 + 74.50 + 64.80 + 48.20), so a 390 phone
 * holds them on ONE row (366px of room, 15px between words) and a 320 phone does
 * not (296px of room, which would leave the words touching), and the bar splits
 * into two rows there instead. Both sides of that line are asserted.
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

/** The tap target a thumb actually gets: probed outward from the item's centre
 *  with elementFromPoint, because a bounding box can be wider than the area that
 *  answers a touch. 44px is about the thumb, so it is measured, not read off the
 *  box. */
async function tapTargets(page: import("@playwright/test").Page, nav: import("@playwright/test").Locator) {
  return nav.evaluate((el) => {
    const out: { w: number; h: number }[] = [];
    for (const item of [...el.querySelectorAll(".mv-bnav-item")] as HTMLElement[]) {
      const r = item.getBoundingClientRect();
      const cx = (r.left + r.right) / 2;
      const cy = (r.top + r.bottom) / 2;
      const inside = (x: number, y: number) => {
        const hit = document.elementFromPoint(x, y);
        return !!hit && item.contains(hit);
      };
      let a = cx;
      let b = cx;
      while (a > r.left && inside(a - 1, cy)) a -= 1;
      while (b < r.right && inside(b + 1, cy)) b += 1;
      let t = cy;
      let u = cy;
      while (t > r.top && inside(cx, t - 1)) t -= 1;
      while (u < r.bottom && inside(cx, u + 1)) u += 1;
      out.push({ w: Math.round(b - a), h: Math.round(u - t) });
    }
    return out;
  });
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

        /* 44px, the size of a thumb, at the size the reader asked for. English
           needed a floor for it: at 200% the compact "Pay" and "You" items
           measured 38.5 and 39.1 wide before this change. */
        const targets = await tapTargets(page, nav);
        expect(
          targets.map((t, i) => ({ word: m.labels[i].shown, ...t })).filter((t) => t.w < 43 || t.h < 43),
          "every item is at least 44px in both directions at 200% text",
        ).toEqual([]);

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
  /* One word per tab at both sizes, and the layout follows the width rather than
     the language: 390 holds the five words on one row (290.60px in 366px, 15px
     between them), 320 does not (290.60px in 296px would put the words against
     each other), so the narrow phone takes a second row. English fits one row at
     both widths and is asserted to stay there above, so the split is Telugu's. */
  test("the bar holds five whole Telugu words on one row at 390", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.addInitScript(rootFont200);
    const nav = await openBar(page, "te", "/");
    const m = await nav.evaluate(measure);

    expect(m.labels.map((l) => l.shown)).toEqual(BOTTOM_NAV.map((item) => item.teCompact));
    expect(wordsThatDoNotFit(m.labels), "no Telugu word may break mid-glyph").toEqual([]);
    expect(m.labels.filter((l) => l.lines > 1.1).map((l) => l.shown), "every word on its own single line").toEqual([]);
    expect(overlaps(m.labels), "no two labels may overlap").toEqual([]);
    expect(m.labels.filter((l) => l.clipped).map((l) => l.shown), "no label may be clipped").toEqual([]);

    const firstRow = m.labels.filter((l) => Math.abs(l.top - m.labels[0].top) < 1);
    expect(firstRow.length, "all five items on one row").toBe(5);
    expect(Math.round(m.barHeight), "the one-row bar is 66px, not the 127px of the two-row bar").toBe(66);

    /* The words must not be touching. Measured between painted words, not between
       item boxes: at this width the gaps are 15-16px. */
    const gaps: number[] = [];
    for (let i = 1; i < m.labels.length; i += 1) gaps.push(Math.round(m.labels[i].left - m.labels[i - 1].right));
    expect(gaps.every((g) => g >= 10), `the words are separated (gaps ${gaps.join("/")}px)`).toBe(true);

    const targets = await tapTargets(page, nav);
    expect(
      targets.map((t, i) => ({ word: m.labels[i].shown, ...t })).filter((t) => t.w < 43 || t.h < 43),
      "every Telugu item is at least 44px in both directions",
    ).toEqual([]);

    /* Descender room: the labels sit near the bar's bottom edge and Telugu's
       క/ఖ/గ hooks hang below the baseline. The box clearance is asserted here and
       the painted pixels were measured by hand on the built branch: the lowest
       ink in the bar is 8px above the bar's bottom edge on one row at 390, the
       same 8px the two-row bar has at 320, against 11px at default text. */
    expect(
      m.labels.map((l) => Math.round(m.barHeight - (l.bottom - m.labels[0].top))).filter((x) => x < 0),
      "no label hangs below the bar",
    ).toEqual([]);
    expect(
      Math.round(await page.evaluate(() => {
        const nav = document.querySelector(".mobile-bottom-nav")!;
        const label = nav.querySelector(".mv-bnav-label")!;
        return nav.getBoundingClientRect().bottom - label.getBoundingClientRect().bottom;
      })),
      "the label box keeps at least 6px of the bar below it for descenders",
    ).toBeGreaterThanOrEqual(6);
  });

  test("the bar takes a second row at 320 rather than a dense band", async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 844 });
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

    const targets = await tapTargets(page, nav);
    expect(
      targets.map((t, i) => ({ word: m.labels[i].shown, ...t })).filter((t) => t.w < 43 || t.h < 43),
      "every Telugu item is at least 44px in both directions at 320 too",
    ).toEqual([]);
  });

  /* The blast radius of the threshold, pinned: a reader at 125% on a 390 phone
     keeps one row, because there the five words are 210px in 375. */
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

    /* The 44px floor holds at every size above 100%, not only at 200%: at 125%
       హోమ్ and ఖాతా measured 36px wide before the floor and were the reason it
       moved out of the 200%-only band. */
    const targets = await tapTargets(page, nav);
    expect(
      targets.map((t, i) => ({ word: m.labels[i].shown, ...t })).filter((t) => t.w < 43 || t.h < 43),
      "every item is at least 44px in both directions at 125% too",
    ).toEqual([]);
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
      expect(m.labels.map((l) => l.shown)).toEqual(BOTTOM_NAV.map((item) => (lang === "te" ? item.te : item.en)));
      if (lang === "te") {
        /* One word per tab at every size: the Telugu label painted at 100% is the
           same string painted at 200%, so a member at either size names the tab
           the same way. The matches tab is the one this rule was written for. */
        const matches = BOTTOM_NAV.find((item) => item.href === "/matches")!;
        expect(matches.te, "the Telugu matches tab carries one word at both sizes").toBe(matches.teCompact);
      }
      /* At the size a member reads by default, the name is the label they see. */
      const links = nav.locator("a");
      for (let i = 0; i < BOTTOM_NAV.length; i += 1) {
        await expect(links.nth(i)).toHaveAccessibleName(lang === "te" ? BOTTOM_NAV[i].te : BOTTOM_NAV[i].en);
      }
    });
  }
});
