import { test, expect } from "@playwright/test";

/**
 * The bottom bar, measured at the reader's text size.
 *
 * 200% text on a 320px phone is a 160 CSS-px viewport at device scale 2, because
 * the browser zooms the layout rather than only the font. Bumping the root
 * font-size does NOT reproduce this: the labels are set in px, so that method
 * reports a clean bar on a page that is not clean. That mistake was made once;
 * this file exists so nobody has to make it again.
 *
 * The defect, measured on live 8332ab92 at 200%: the bar stayed 65px, the five
 * labels overlapped their neighbours four times, and English "Account" ran past
 * the bar's right edge (161px against a 160px bar). Telugu is checked first
 * because its labels are longer, so it fails first.
 *
 * The assertions are geometry, not pixels: no two label boxes intersect, and no
 * label box extends past the bar. A screenshot diff would fail on any pixel and
 * prove nothing about this defect.
 */

const LANGS = [
  { lang: "te", path: "/" },
  { lang: "en", path: "/en/" },
] as const;

async function openBar(page: import("@playwright/test").Page, lang: string, path: string) {
  await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
  await page.goto(path, { waitUntil: "load" });
  const nav = page.locator(".mobile-bottom-nav");
  await expect(nav).toBeVisible();
  return nav;
}

const measure = (el: Element) => {
  const bar = el.getBoundingClientRect();
  const labels = [...el.querySelectorAll("span")]
    .filter((s) => s.textContent && s.textContent.trim() && !s.children.length)
    .map((s) => {
      const r = s.getBoundingClientRect();
      return {
        text: (s.textContent || "").trim(),
        left: r.left,
        right: r.right,
        top: r.top,
        bottom: r.bottom,
        clipped: s.scrollWidth > s.clientWidth + 1 || s.scrollHeight > s.clientHeight + 1,
      };
    });
  return { barLeft: bar.left, barRight: bar.right, barHeight: bar.height, labels };
};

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

test.describe("at 200% text", () => {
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
         sees: same 65px bar, same single line, nothing moved. */
      expect(Math.round(m.barHeight), "the bar is 65px at normal text").toBe(65);
      expect(overlaps(m.labels), "no two labels may overlap at normal text").toEqual([]);
      expect(
        m.labels.filter((l) => l.clipped).map((l) => l.text),
        "no label may be clipped at normal text",
      ).toEqual([]);
    });
  }
});
