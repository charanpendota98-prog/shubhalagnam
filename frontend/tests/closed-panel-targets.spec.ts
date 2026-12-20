import {test,expect} from '@playwright/test';

/**
 * A closed panel must not hold a hit target.
 * ==========================================
 * Written after the mobile menu shipped with exactly that bug: it closed by
 * animating max-height and delayed `visibility` to the end of the collapse, so
 * for 240ms a closed menu still held layout boxes and the account link inside it
 * was 26px wide and tappable while invisible. A measurement-only assertion saw
 * the box; a person on a 320 phone would have felt the tap.
 *
 * The check walks every closed panel on the page - every <details> without
 * `open`, and the controlled panel of every element whose aria-expanded is
 * "false" - and asks the browser, for every interactive control inside it,
 * whether that control is the thing you would hit at its own centre. If it is,
 * the panel is not really closed.
 *
 * It also proves it can fail: a control is injected into a closed panel, the
 * detector must find it, and then it is removed.
 */

const ROUTES = ['/', '/pricing', '/matches', '/help'];
const WIDTHS = [320, 390, 1280];

const DETECTOR = () => {
  const panels: Element[] = [...document.querySelectorAll('details:not([open])')];
  for (const trigger of document.querySelectorAll('[aria-expanded="false"][aria-controls]')) {
    const id = trigger.getAttribute('aria-controls');
    const panel = id ? document.getElementById(id) : null;
    if (panel) panels.push(panel);
  }
  const hits: string[] = [];
  for (const panel of panels) {
    for (const el of panel.querySelectorAll('a,button,input,select,textarea,summary')) {
      const r = el.getBoundingClientRect();
      if (!(r.width > 0 && r.height > 0)) continue;
      const cs = getComputedStyle(el);
      if (cs.visibility === 'hidden' || cs.display === 'none') continue;
      const x = r.x + r.width / 2;
      const y = r.y + r.height / 2;
      if (y < 0 || y > innerHeight || x < 0 || x > innerWidth) continue;
      const at = document.elementFromPoint(x, y);
      if (at && (at === el || el.contains(at))) {
        const name = (el.textContent || '').trim().slice(0, 24) || el.tagName;
        hits.push(`${name} (${Math.round(r.width)}x${Math.round(r.height)})`);
      }
    }
  }
  return hits;
};

for (const width of WIDTHS) {
  for (const route of ROUTES) {
    test(`closed panels hold no hit target ${route} ${width}`, async ({page}) => {
      await page.setViewportSize({width, height: 900});
      await page.goto(route, {waitUntil: 'load'});
      const hits = await page.evaluate(DETECTOR);
      expect(hits, `hit-testable controls inside a closed panel on ${route} at ${width}`).toEqual([]);
    });
  }
}

test('the detector finds a control that is left hit-testable inside a closed panel', async ({page}) => {
  await page.setViewportSize({width: 390, height: 900});
  await page.goto('/', {waitUntil: 'load'});
  const found = await page.evaluate(() => {
    const panel = document.querySelector('details:not([open])');
    if (!panel) return 'no closed details on this page';
    const a = document.createElement('a');
    a.href = '#injected';
    a.textContent = 'injected control';
    a.style.cssText = 'display:block;position:fixed;left:8px;top:8px;width:120px;height:44px;z-index:99999';
    panel.appendChild(a);
    const before = (window as unknown as {__detect: () => string[]}).__detect?.() ?? [];
    return {before, box: a.getBoundingClientRect().width};
  });
  // The injected control is positioned where it can be hit, so a detector run
  // now must report it; that is what makes the green above meaningful.
  const hits = await page.evaluate(DETECTOR);
  expect(typeof found === 'object' && found !== null, 'a closed <details> exists to test against').toBe(true);
  expect(hits.length, 'the detector must see the injected control').toBeGreaterThan(0);
  expect(hits.join(' ')).toContain('injected control');
});
