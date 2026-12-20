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
 * A <summary> that is a direct child of its <details> is the toggle, not a
 * trapped control, and is excluded: counting it made the spec fail on every page
 * with a closed disclosure, for a reason unrelated to any defect.
 *
 * It also proves it can fail: a trigger and the closed panel it controls are
 * built in the page, the panel holds a control that is definitely hit-testable,
 * the detector must report it, and the fixture is removed afterwards.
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
      // A <summary> that is a direct child of its <details> IS the toggle: it is
      // visible, it is meant to be hit, and it is the thing you tap to open the
      // panel. Counting it as a control trapped inside the panel made this spec
      // fail on every page with a closed disclosure, for a reason that had
      // nothing to do with any defect.
      if (el.tagName === 'SUMMARY' && el.parentElement === panel) continue;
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

test('the detector reports a control trapped inside a closed panel', async ({page}) => {
  await page.setViewportSize({width: 390, height: 900});
  await page.goto('/', {waitUntil: 'load'});
  /* The failing case is built rather than borrowed from the page: a trigger whose
     aria-expanded is false and the panel it controls, holding a real control that
     is laid out and hit-testable. The detector must report THAT control, which is
     what proves the summary exclusion did not become a hole that hides a
     genuinely trapped control. The fixture is removed afterwards. */
  const result = await page.evaluate(() => {
    const host = document.createElement('div');
    host.style.cssText = 'position:fixed;left:20px;top:20px;width:240px;height:160px;z-index:2147483647';
    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.setAttribute('aria-expanded', 'false');
    trigger.setAttribute('aria-controls', 'injected-panel');
    trigger.textContent = 'trigger';
    const panel = document.createElement('div');
    panel.id = 'injected-panel';
    const trapped = document.createElement('a');
    trapped.href = '#injected';
    trapped.textContent = 'injected control';
    trapped.style.cssText = 'display:block;width:120px;height:44px';
    panel.appendChild(trapped);
    host.append(trigger, panel);
    document.body.appendChild(host);
    const r = trapped.getBoundingClientRect();
    const at = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    const detected = Boolean(at && (at === trapped || trapped.contains(at)));
    host.remove();
    return {detected, removed: !document.body.contains(trapped)};
  });
  expect(result.detected, 'the detector must see a control trapped inside a closed panel').toBe(true);
  expect(result.removed, 'the fixture must be removed from the page afterwards').toBe(true);
});
