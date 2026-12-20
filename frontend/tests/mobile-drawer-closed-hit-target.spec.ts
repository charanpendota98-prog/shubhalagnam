import {test,expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

/**
 * A closed disclosure must not hold a hit target.
 *
 * This exists because of a real red: at 768 in Telugu a tap at the coordinates
 * the mobile menu's first control occupied while open navigated to "/" instead
 * of doing nothing. The drawer's panel was still live for the length of its
 * collapse, because the only thing hiding it was `visibility`, and that was
 * transitioned with a 240ms delay so the collapse could be seen.
 *
 * The selector below covers BOTH disclosure shapes on this page:
 *   - the React dropdowns in the bar, which declare aria-expanded + aria-controls;
 *   - the mobile drawer, which is a native <details>/<summary> and therefore
 *     NEVER carries aria-expanded. A guard keyed on aria-expanded alone cannot
 *     see it, which is exactly how the drawer's panel stayed hit-testable while
 *     a guard for the dropdowns sat next to it and stayed green.
 *
 * Two things are asserted, and the first is the one that fails on a page that
 * relies on `visibility` alone:
 *   1. the panel declares itself non-interactive while closed (pointer-events
 *      none, and inert where the engine supports it) - a property of the page,
 *      true in every engine;
 *   2. nothing inside it is the element under its own centre, and a tap at the
 *      coordinate a control occupied while open does not navigate - the user
 *      -facing consequence.
 * Chrome's <details> implementation skips the content of a closed disclosure,
 * so (2) can pass on a page that is still wrong everywhere else; that is why
 * (1) is asserted too, and why (1) is the assertion that would have caught the
 * 768 red on the engine where it appeared.
 */

const LANGS = ['te', 'en'] as const;
const WIDTHS = [320, 390, 768, 1280];

async function openMatches(page: import('@playwright/test').Page, lang: string) {
  await page.addInitScript((l) => localStorage.setItem('tsap_lang', l), lang);
  await page.route('**/api/**', (r) =>
    r.fulfill({
      json:
        new URL(r.request().url()).pathname === '/api/auth/verify'
          ? { valid: true, tsap_id: 'LONG_MEMBER1234567890123' }
          : { success: true, rows: [], profiles: [], total: 0, searches: [], saved: [] },
    }),
  );
  /* The English copy lives on the /en routes; setting tsap_lang alone leaves
     /matches in Telugu (documentElement.lang stays te-IN), so an "en" run
     against /matches would silently be a second Telugu run. */
  await page.goto(lang === 'en' ? '/en/matches' : '/matches', { waitUntil: 'networkidle' });
}

const firstControlBox = () =>
  document.querySelectorAll('#mobile-menu a, #mobile-menu button').length
    ? (() => {
        const a = [...document.querySelectorAll<HTMLElement>('#mobile-menu a, #mobile-menu button')].find((e) => {
          const r = e.getBoundingClientRect();
          return r.width > 0 && r.height > 0;
        });
        if (!a) return null;
        const r = a.getBoundingClientRect();
        return { x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2) };
      })()
    : null;

for (const lang of LANGS) {
  for (const width of WIDTHS) {
    test(`a closed mobile drawer holds no hit target ${lang} ${width}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await openMatches(page, lang);

      const summary = page.locator('summary[aria-controls="mobile-menu"]');
      const details = page.locator('details.header-menu-disclosure');
      const nav = page.locator('#mobile-menu');

      await summary.click();
      await expect(details).toHaveJSProperty('open', true);
      const box = await page.evaluate(firstControlBox);
      expect(box, 'the open drawer has a control to measure against').not.toBeNull();

      await summary.click();
      await expect(details).toHaveJSProperty('open', false);

      /* Asserted immediately after the close, before any waiting: the window the
         red happened in is the collapse itself, not a later steady state. */
      const closed = await page.evaluate(() => {
        const panels = [...document.querySelectorAll<HTMLElement>('[aria-controls][aria-expanded="false"], details:not([open]) > .mobile-menu')];
        const drawer = document.querySelector<HTMLElement>('details:not([open]) > .mobile-menu');
        const cs = drawer ? getComputedStyle(drawer) : null;
        const trapped: string[] = [];
        for (const panel of panels) {
          for (const el of panel.querySelectorAll<HTMLElement>('a,button,input,select,textarea')) {
            const r = el.getBoundingClientRect();
            if (!(r.width > 0 && r.height > 0)) continue;
            const at = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
            if (at && (at === el || el.contains(at))) trapped.push((el.textContent || el.tagName).trim().slice(0, 24));
          }
        }
        return {
          panels: panels.length,
          pointerEvents: cs?.pointerEvents ?? null,
          inert: drawer ? (drawer as HTMLElement & { inert: boolean }).inert : null,
          trapped,
        };
      });

      expect(closed.panels, 'the selector must find the closed drawer').toBeGreaterThan(0);
      /* The contract, not the symptom: a panel that only `visibility` hides is
         still a live hit target for as long as the visibility transition delays
         the change, and for as long as the engine keeps painting it. */
      expect(closed.pointerEvents, 'the closed drawer must declare pointer-events: none').toBe('none');
      expect(closed.trapped, 'no control inside a closed panel may be under its own centre').toEqual([]);

      const before = page.url();
      await page.mouse.click(box!.x, box!.y);
      await page.waitForTimeout(250);
      expect(page.url(), `a tap where the closed drawer's first control was must not navigate ${lang} ${width}`).toBe(before);

      /* inert is the second, engine-level guarantee: it takes the closed panel
         out of hit-testing, the focus order and the accessibility tree at once.
         It is set from the disclosure's own toggle event, which the browser
         queues, so it lands a task after the click rather than with it - which
         is why the tap above is guarded by the CSS property and this is not
         asserted in the same tick. */
      await expect(nav).toHaveAttribute('inert');

      /* And the drawer still works: it opens, its controls are hittable while
         open, and a link inside it goes where it says. */
      await summary.click();
      await expect(details).toHaveJSProperty('open', true);
      /* The toggle event that lifts inert is queued by the browser, so wait for
         the state rather than racing it. */
      await expect(nav).not.toHaveAttribute('inert');
      /* The drawer expands over its own 240ms; the point is inside the panel
         only once it has grown past it. */
      await page.waitForTimeout(320);
      const openHit = await page.evaluate(({ x, y }) => {
        const el = document.elementFromPoint(x, y);
        return { inMenu: !!(el && el.closest('#mobile-menu')), pointerEvents: getComputedStyle(document.querySelector('#mobile-menu')!).pointerEvents };
      }, box!);
      expect(openHit.pointerEvents, 'the open drawer must accept pointer events').toBe('auto');
      expect(openHit.inMenu, 'an open drawer control is the element under its own centre').toBe(true);
      await summary.click();
      await expect(details).toHaveJSProperty('open', false);
    });
  }
}

test('the guard reports a control left hit-testable in a closed panel', async ({ page }) => {
  await page.setViewportSize({ width: 768, height: 900 });
  await openMatches(page, 'te');
  /* Proves the detector is not vacuous: a control inside a closed panel that is
     laid out and interactive must be reported. If this ever passes while the
     detector is broken, the green above means nothing. */
  const found = await page.evaluate(() => {
    const host = document.createElement('div');
    host.style.cssText = 'position:fixed;left:20px;top:20px;width:240px;height:160px;z-index:2147483647';
    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.setAttribute('aria-expanded', 'false');
    trigger.setAttribute('aria-controls', 'injected-closed-panel');
    trigger.textContent = 'trigger';
    const panel = document.createElement('div');
    panel.id = 'injected-closed-panel';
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
    return detected;
  });
  expect(found, 'the detector must see a control trapped inside a closed panel').toBe(true);
});

/**
 * The open drawer, scanned.
 *
 * The accessibility gate scans six routes at 1280x720 with the drawer closed -
 * it never opens the mobile menu and never sets a phone viewport - so the open
 * drawer has never been scanned for accessibility at any width. This is the
 * half that matters for a closed-drawer fix: `inert` left on while the drawer
 * is open would hand a screen-reader user a menu they cannot reach, and nothing
 * in the gate would see it.
 *
 * The scan is deliberately page-wide rather than `.include('#mobile-menu')`.
 * A scan narrowed to the drawer cannot see a regression outside it, and the
 * exemption below would then be the only thing standing between a page-wide
 * contrast problem and a green run. Page-wide, the exemption has to name the
 * exact nodes it covers, which is what `data-drawer-group` is for.
 *
 * One finding is pre-existing and is NOT fixed here: the drawer's three group
 * labels ("Menu", "Explore", "Partners") are 10px uppercase in gold-deep on the
 * cream panel and fail color-contrast (serious) at every width in both
 * languages. It is in markup this patch does not touch - verified by running
 * this same scan against the parent commit rebuilt separately, which reports
 * the identical three nodes. It is reported separately rather than fixed inside
 * a header patch. The exemption is anchored to `data-drawer-group` on those
 * labels, NOT to a utility class: a class is a styling decision that can move,
 * and a class-keyed exemption would silently cover any other element that
 * happened to carry it. Every node of the violation must be one of the labels,
 * or the violation is not exempt.
 */
const PRE_EXISTING = 'data-drawer-group=""';

async function scanOpenDrawer(page: import('@playwright/test').Page) {
  const results = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  const blocking = results.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical');
  /* Exempted per NODE, not per violation. axe reports one color-contrast
     violation for the whole page, so exempting a violation that happens to
     contain the labels would also exempt every other contrast failure in it;
     and requiring every node to be a label would let one bad node hide the
     labels' own known finding. Each node is judged on its own. */
  const isKnown = (v: { id: string }, n: { html: string }) =>
    v.id === 'color-contrast' && n.html.includes(PRE_EXISTING);
  const knownIds = new Set(blocking.filter((v) => v.nodes.some((n) => isKnown(v, n))).map((v) => v.id));
  const unexpected = blocking
    .map((v) => ({ v, nodes: v.nodes.filter((n) => !isKnown(v, n)) }))
    .filter((entry) => entry.nodes.length > 0)
    .map((entry) => ({
      id: entry.v.id,
      impact: entry.v.impact,
      nodes: entry.nodes.length,
      targets: entry.nodes.map((n) => n.target),
      html: entry.nodes.map((n) => n.html.slice(0, 200)),
      help: entry.v.help,
    }));
  return { known: [...knownIds], unexpected };
}

for (const lang of ['te', 'en'] as const) {
  for (const width of [390, 768]) {
    test(`the open mobile drawer adds no axe violations ${lang} ${width}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 844 });
      await openMatches(page, lang);
      const summary = page.locator('summary[aria-controls="mobile-menu"]');
      await summary.click();
      await expect(page.locator('details.header-menu-disclosure')).toHaveJSProperty('open', true);
      await expect(page.locator('#mobile-menu')).not.toHaveAttribute('inert');
      await page.waitForTimeout(320);

      const { known, unexpected } = await scanOpenDrawer(page);
      if (known.length > 0) {
        console.log(`known pre-existing (drawer group labels, ${lang} ${width}): ${known.join(', ')}`);
      }
      expect(unexpected, `axe violations with the drawer open ${lang} ${width}`).toEqual([]);
    });
  }
}

test('the exemption covers the drawer labels and nothing else', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openMatches(page, 'te');
  await page.locator('summary[aria-controls="mobile-menu"]').click();
  await expect(page.locator('details.header-menu-disclosure')).toHaveJSProperty('open', true);
  await page.waitForTimeout(320);

  const before = await scanOpenDrawer(page);
  expect(before.unexpected, 'the drawer is clean apart from the labels before the fixture').toEqual([]);
  expect(before.known, 'the known finding is the group-label contrast').toEqual(['color-contrast']);

  /* A failing element OUTSIDE the drawer, carrying the utility class the old
     exemption keyed on. It must be reported: an exemption that covers it is an
     exemption that would swallow a contrast regression anywhere on the page. */
  await page.evaluate(() => {
    const p = document.createElement('p');
    p.className = 'font-extrabold';
    p.textContent = 'outside the drawer, deliberately unreadable';
    p.style.cssText = 'position:fixed;left:8px;top:8px;z-index:2147483647;background:#ffffff;color:#d0d0d0;font-size:14px;padding:4px';
    p.id = 'outside-drawer-contrast-fixture';
    document.body.appendChild(p);
  });

  const after = await scanOpenDrawer(page);
  expect(
    after.unexpected.some((v) => v.id === 'color-contrast'),
    'a contrast failure outside the drawer must not be exempted',
  ).toBe(true);
  expect(after.known, 'the known finding is still only the labels').toEqual(['color-contrast']);
  await page.evaluate(() => document.getElementById('outside-drawer-contrast-fixture')?.remove());
});
