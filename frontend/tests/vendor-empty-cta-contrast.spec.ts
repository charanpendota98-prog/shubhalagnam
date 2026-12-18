import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';

/** The empty vendor card on the home page offers "Add your business" as its call to action.
 *  It shipped as `variant="light"`, which sets white text for a dark surface; the card is
 *  near-white, so the link was live, clickable and about 1.02:1 against its own button fill -
 *  invisible to a sighted visitor and invisible to any check that only asks whether it exists.
 *
 *  These tests ask what a person can SEE: the contrast of a button's text against the surface
 *  it is actually painted on, with translucent fills composited over their ancestors. A light
 *  variant on a light surface fails here wherever it appears, not just on this card.
 */

const CONTRAST = `
  const parse = (s) => {
    const m = String(s).match(/rgba?\\(([^)]+)\\)/);
    if (!m) return null;
    const p = m[1].split(',').map((x) => parseFloat(x.trim()));
    return {r:p[0], g:p[1], b:p[2], a:p.length > 3 ? p[3] : 1};
  };
  const over = (top, bottom) => ({
    r: top.r * top.a + bottom.r * (1 - top.a),
    g: top.g * top.a + bottom.g * (1 - top.a),
    b: top.b * top.a + bottom.b * (1 - top.a),
    a: 1,
  });
  const lum = (c) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  };
  // A gradient or image is a surface this cannot read. White text on the navy footer
  // gradient is perfectly readable and would score about 1.0 against the page fill, so an
  // unresolved surface is reported as unresolved and skipped rather than failed - the
  // alternative is a test that cries wolf on every dark gradient on the site.
  const surfaceBehind = (el) => {
    let acc = null;
    let node = el;
    while (node) {
      const cs = getComputedStyle(node);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') return {color: null, unresolved: true};
      const bg = parse(cs.backgroundColor);
      if (bg && bg.a > 0) acc = acc ? over(acc, bg) : bg;
      if (acc && acc.a >= 0.999) return {color: acc, unresolved: false};
      node = node.parentElement;
    }
    return {color: acc || {r:255, g:255, b:255, a:1}, unresolved: false};
  };
  // Every skip says WHY. A silent skip is how a real defect on a gradient surface survives
  // for a year, so a null without a reason is itself a failure in the test below.
  const ratioOf = (el) => {
    const cs = getComputedStyle(el);
    const fg = parse(cs.color);
    if (!fg) return {ratio: null, skipped: 'unparseable colour ' + cs.color};
    // The element's OWN gradient is a surface too. The header's register pill is white on a
    // maroon linear-gradient and is perfectly readable; walking from the parent found the
    // light header behind it and called it 1.04:1. Skip what cannot be read - but say so.
    if (cs.backgroundImage && cs.backgroundImage !== 'none') return {ratio: null, skipped: 'own gradient/image'};
    const own = parse(cs.backgroundColor);
    const behind = surfaceBehind(el.parentElement || el);
    if (behind.unresolved) return {ratio: null, skipped: 'gradient or image behind'};
    const bg = own && own.a > 0 ? over(own, behind.color) : behind.color;
    const L1 = lum(fg), L2 = lum(bg);
    return {ratio: Math.round(((Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05)) * 100) / 100, skipped: null};
  };
`;

const EMPTY_API = {success: true, items: [], rows: [], vendors: [], listings: [], free_first: 3};

for (const lang of ['en', 'te'] as const) {
  for (const width of [390, 1280]) {
    test(`empty vendor card call to action is readable ${lang} ${width}`, async ({page}) => {
      await page.setViewportSize({width, height: width === 390 ? 844 : 900});
      await page.addInitScript((l) => localStorage.setItem('tsap_lang', l), lang);
      await page.route('**/api/**', (r) => r.fulfill({json: EMPTY_API}));
      await page.goto(localeHref('/', lang));
      const cta = page.locator(`a[href="${localeHref('/vendors/register', lang)}"]`).last();
      await expect(cta).toHaveCount(1);
      await expect(cta).toBeVisible();
      expect(await cta.getAttribute('aria-disabled')).toBeNull();
      const measured = await cta.evaluate((el, src) => {
        const run = new Function('el', `${src}; return ratioOf(el);`);
        return run(el) as {ratio: number | null; skipped: string | null};
      }, CONTRAST);
      // This card has a solid fill, so a skip here is a failure, not a pass: the one surface
      // this test exists for must actually be judged.
      expect(measured.skipped, `the empty card CTA was skipped (${measured.skipped})`).toBeNull();
      expect(measured.ratio, `contrast of the empty-card CTA (${lang} ${width})`).toBeGreaterThanOrEqual(4.5);
    });
  }
}

test('every ds-btn on the home page meets AA for its own text', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.route('**/api/**', (r) => r.fulfill({json: EMPTY_API}));
  await page.goto(localeHref('/', 'en'));
  const results = await page.evaluate((src) => {
    const run = new Function('src', `${src}; return [...document.querySelectorAll('.ds-btn')].map((el) => { const m = ratioOf(el); return {text: (el.textContent || '').trim().slice(0, 40), cls: String(el.className), ratio: m.ratio, skipped: m.skipped}; });`);
    return run(src) as {text: string; cls: string; ratio: number | null; skipped: string | null}[];
  }, CONTRAST);
  expect(results.length).toBeGreaterThan(0);
  const failing = results.filter((r) => r.ratio !== null && r.ratio < 4.5);
  expect(failing, `buttons under 4.5:1: ${JSON.stringify(failing)}`).toEqual([]);
  // Nothing may vanish: a button is either judged or skipped WITH A REASON.
  const unexplained = results.filter((r) => r.ratio === null && !r.skipped);
  expect(unexplained, `buttons neither judged nor explained: ${JSON.stringify(unexplained)}`).toEqual([]);
  // And the skips are named, so a green run states what it looked away from. White on the
  // navy footer gradient (1.06 to a naive walk) and white on the maroon header pill (1.04)
  // are both readable and both the reason this rule exists.
  const skipped = results.filter((r) => r.ratio === null);
  test.info().annotations.push({type: 'not judged', description: skipped.length ? skipped.map((r) => `${r.text || '(no text)'} [${r.cls}] - ${r.skipped}`).join(' | ') : 'every .ds-btn on the page was measured; nothing was skipped'});
});
