import { localeHref } from "./locale-href";
import { test, expect } from "@playwright/test";

/**
 * Fixed-overlay clearance gate.
 *
 * Cherry's report ("every bottom must not override") turned out to be five real
 * defects, and all five shared two root causes, so this spec asserts exactly
 * those two things instead of eyeballing screenshots:
 *
 *  1. RESERVED SPACE. A fixed element must reserve at least its own measured
 *     height. The tab bar was 65px (64px row + 1px border) while the page
 *     reserved a guessed 64px, and the mobile drawer sized itself against a
 *     guessed 64px header that is really 94px on a 320px phone.
 *
 *  2. HIT TEST. The centre of every interactive target must hit-test to itself,
 *     not to a fixed element painted over it. This is the check a screenshot
 *     cannot make: a full-page capture paints fixed elements at a viewport
 *     position that is an artifact, and a real viewport capture still needs a
 *     human to notice the overlap.
 *
 * Plus the two sticky-header cases those two rules do not express: a fragment
 * landing that hides under the sticky header, and a sticky interactive rail
 * that sticks above the header's real bottom edge.
 *
 * The scroll-position discipline matters: every coverage check runs at the real
 * end of the document, because content that is merely scrolled under a fixed
 * bar is not a defect — content that cannot be scrolled out from under it is.
 */

const WIDTHS = [
  { w: 320, h: 568 },
  { w: 390, h: 844 },
  { w: 768, h: 1024 },
  { w: 1280, h: 800 },
];

/** Routes that between them render every shell, form and long-content layout. */
const ROUTES = ["/", "/matches", "/register", "/biodata", "/safety", "/vendors"];

const PROBE = () => {
  const vw = innerWidth, vh = innerHeight;
  const visible = (el: Element) => {
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "none" || parseFloat(cs.opacity || "1") < 0.05) return false;
    const r = el.getBoundingClientRect();
    if (!(r.width > 2 && r.height > 2)) return false;
    // A rect survives ancestor clipping: a checkbox scrolled out of its own list
    // still reports a position where it is not painted, and elementFromPoint then
    // returns whatever IS painted there, which reads as an overlay covering it.
    // Require the rect to intersect the client box of the nearest clipping
    // ancestor, the same test the browser uses to decide what to paint. Nearest
    // rather than only: a list inside a scrollable panel clips twice, and the
    // nearest is enough because anything it clips is already out of sight.
    // A fixed element is not clipped by its ancestors, so it is left alone.
    if (cs.position === "fixed") return true;
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const acs = getComputedStyle(a);
      if (!/(auto|scroll|hidden|clip)/.test(acs.overflowY + acs.overflowX)) continue;
      const ar = a.getBoundingClientRect();
      if (!(r.bottom > ar.top && r.top < ar.bottom && r.right > ar.left && r.left < ar.right)) return false;
      break;
    }
    return true;
  };
  const name = (el: Element) => {
    const tag = el.tagName.toLowerCase();
    const id = (el as HTMLElement).id ? "#" + (el as HTMLElement).id : "";
    const cls = typeof el.className === "string" && el.className.trim() ? "." + el.className.trim().split(/\s+/)[0] : "";
    const text = (el.textContent || "").trim().replace(/\s+/g, " ").slice(0, 40);
    return `${tag}${id}${cls}${text ? ` "${text}"` : ""}`;
  };

  const overlays: Array<{ el: Element; rect: DOMRect; anchor: "top" | "bottom" | "floating"; desc: string }> = [];
  for (const el of Array.from(document.querySelectorAll("body *"))) {
    const cs = getComputedStyle(el);
    if (cs.position !== "fixed" && cs.position !== "sticky") continue;
    if (cs.pointerEvents === "none") continue;
    if (el.closest("[aria-hidden='true']")) continue;
    if (!visible(el)) continue;
    const rect = el.getBoundingClientRect();
    if (rect.bottom <= 0 || rect.top >= vh || rect.right <= 0 || rect.left >= vw) continue;
    const anchor = rect.top <= 2 ? "top" : rect.bottom >= vh - 2 ? "bottom" : "floating";
    overlays.push({ el, rect, anchor, desc: name(el) });
  }

  /* 2. Any interactive target whose centre is painted over by a bottom-anchored
     overlay. Top-anchored sticky headers are excluded here: content scrolling
     beneath them is the point of a sticky header, and they are covered by the
     fragment and rail checks instead. */
  const covered: Array<{ target: string; overlay: string; overlapPx: number }> = [];
  const SELECTOR = 'a[href],button,input,select,textarea,label,summary,[role="button"],[role="link"],[role="tab"],[role="checkbox"],[role="radio"],[role="switch"]';
  for (const el of Array.from(document.querySelectorAll(SELECTOR))) {
    if (!visible(el)) continue;
    if (overlays.some(o => o.el === el || o.el.contains(el))) continue;
    if (el.closest("[aria-hidden='true']")) continue;
    const r = el.getBoundingClientRect();
    if (r.bottom <= 0 || r.top >= vh) continue;
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    if (cx < 0 || cx > vw || cy < 0 || cy > vh) continue;
    const top = document.elementFromPoint(cx, cy);
    if (!top) continue;
    const covering = overlays.find(o => o.anchor !== "top" && (top === o.el || o.el.contains(top)));
    if (!covering) continue;
    const overlap = Math.min(r.bottom, covering.rect.bottom) - Math.max(r.top, covering.rect.top);
    covered.push({ target: name(el), overlay: covering.desc, overlapPx: Math.round(overlap) });
  }

  /* 1. Reserved space against the tab bar's measured height. */
  const nav = document.querySelector(".mobile-bottom-nav") as HTMLElement | null;
  const navVisible = !!nav && visible(nav);
  const navHeight = navVisible ? nav!.getBoundingClientRect().height : 0;
  const reserved = parseFloat(getComputedStyle(document.body).paddingBottom) || 0;

  const header = document.querySelector("header.brand-header") as HTMLElement | null;
  const headerHeight = header ? header.getBoundingClientRect().height : 0;

  /* Sticky elements a user has to click may not stick under the header's real
     bottom edge. Decorative scroll scenes legitimately stick at top: 0. */
  const stuckUnderHeader: Array<{ target: string; top: number; headerBottom: number }> = [];
  for (const o of overlays) {
    if (getComputedStyle(o.el).position !== "sticky") continue;
    if (!o.el.querySelector('a[href],button,[role="button"]')) continue;
    const top = Math.round(o.rect.top);
    if (top < Math.round(headerHeight) && top > 0) {
      stuckUnderHeader.push({ target: o.desc, top, headerBottom: Math.round(headerHeight) });
    }
  }

  return {
    navVisible,
    navHeight: Math.round(navHeight),
    reserved: Math.round(reserved),
    headerHeight: Math.round(headerHeight),
    covered,
    stuckUnderHeader,
    atBottom: Math.abs(scrollY + vh - document.documentElement.scrollHeight) < 2,
  };
};

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.route("**/api/**", (route: any) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: "LONGMEMBER1234567890123" } });
    return route.fulfill({ json: { success: true, rows: [], profiles: [], total: 0, searches: [], saved: [], messages: [], items: [] } });
  });
});

for (const route of ROUTES) {
  test(`fixed overlays never cover content: ${route}`, async ({ page }) => {
    for (const { w, h } of WIDTHS) {
      await page.setViewportSize({ width: w, height: h });

      // Fragment landing: the target must clear the sticky header's real height.
      await page.goto(localeHref(route, "en") + "#main-content", { waitUntil: "domcontentloaded" });
      // The landing is only meaningful once the app has published the header's
      // measured height: before that, scroll-padding-top is still the CSS
      // fallback, and the header corrects the landing on hydration (see
      // SiteHeader). Waiting here measures the state a visitor actually keeps.
      await page.waitForFunction(
        () => getComputedStyle(document.documentElement).getPropertyValue("--header-h").trim() !== "",
        undefined,
        { timeout: 15000 },
      );
      await page.waitForTimeout(500);
      const stickyHeader = await page.evaluate(async () => {
        const header = document.querySelector("header.brand-header") as HTMLElement | null;
        if (!header) return null;
        document.documentElement.style.scrollBehavior = "auto";
        const beforePosition = getComputedStyle(header).position;
        const maxScroll = Math.max(0, document.documentElement.scrollHeight - innerHeight);
        const targetScroll = Math.min(500, maxScroll);
        window.scrollTo({ top: targetScroll, behavior: "instant" as ScrollBehavior });
        await new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
        const result = {
          beforePosition,
          afterPosition: getComputedStyle(header).position,
          scrollY: Math.round(scrollY),
          top: Math.round(header.getBoundingClientRect().top),
        };
        window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
        return result;
      });
      expect(stickyHeader, `${route} @${w}: header is present`).not.toBeNull();
      expect(stickyHeader!.beforePosition, `${route} @${w}: header starts sticky`).toBe("sticky");
      expect(stickyHeader!.scrollY, `${route} @${w}: page scrolled for sticky-header check`).toBeGreaterThan(0);
      expect(stickyHeader!.afterPosition, `${route} @${w}: header remains position:sticky after scroll`).toBe("sticky");
      expect(stickyHeader!.top, `${route} @${w}: sticky header stays at its top edge after scroll`).toBeLessThanOrEqual(2);
      expect(stickyHeader!.top, `${route} @${w}: sticky header stays at its top edge after scroll`).toBeGreaterThanOrEqual(-2);
      await page.waitForTimeout(300);
      const landing = await page.evaluate(() => {
        const target = document.getElementById("main-content");
        const header = document.querySelector("header.brand-header");
        if (!target || !header) return null;
        return {
          headerBottom: Math.round(header.getBoundingClientRect().bottom),
          targetTop: Math.round(target.getBoundingClientRect().top),
          scrollY: Math.round(scrollY),
        };
      });
      // A target that already sits at the very top of the document cannot be
      // scrolled clear of the header: there is nothing above it to scroll. Only
      // a landing that had room to clear the header is a real assertion.
      if (landing && landing.scrollY > 0) {
        expect(landing.targetTop, `${route} @${w}: #main-content landed under the sticky header`).toBeGreaterThanOrEqual(landing.headerBottom - 1);
      }

      // Coverage and reserved space, at the real end of the document.
      await page.goto(localeHref(route, "en"), { waitUntil: "domcontentloaded" });
      await page.evaluate(() => (document as any).fonts?.ready);
      await page.waitForTimeout(300);
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
      await page.waitForTimeout(300);
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
      await page.waitForTimeout(300);
      const probe = await page.evaluate(PROBE);

      expect(probe.atBottom, `${route} @${w}: could not scroll to the end of the document`).toBe(true);
      if (probe.navVisible) {
        expect(
          probe.reserved,
          `${route} @${w}: the page reserves ${probe.reserved}px but the tab bar measures ${probe.navHeight}px`,
        ).toBeGreaterThanOrEqual(probe.navHeight - 1);
      }
      expect(
        probe.covered,
        `${route} @${w}: a fixed element covers an interactive target at the end of the page`,
      ).toEqual([]);
      expect(
        probe.stuckUnderHeader,
        `${route} @${w}: a sticky interactive rail sticks above the sticky header's bottom edge`,
      ).toEqual([]);

      // The mobile drawer: its last entry must sit above the tab bar, and the
      // panel may not run past the viewport it is scrolling inside.
      const disclosure = page.locator("header details.header-menu-disclosure");
      const menu = disclosure.locator('summary[aria-controls="mobile-menu"]');
      if (await menu.isVisible()) {
        await menu.click();
        await expect(disclosure).toHaveJSProperty("open", true);
        await page.waitForTimeout(350);
        const drawer = await page.evaluate(() => {
          const panel = document.querySelector(".mobile-menu__panel") as HTMLElement | null;
          if (!panel) return null;
          panel.scrollTop = panel.scrollHeight;
          const nav = document.querySelector(".mobile-bottom-nav") as HTMLElement | null;
          const navRect = nav ? nav.getBoundingClientRect() : null;
          // A hidden bar has no meaningful top edge (display:none reports 0), so
          // the drawer's floor is the viewport bottom on those widths.
          const navTop = navRect && navRect.height > 2 ? Math.round(navRect.top) : innerHeight;
          const panelRect = panel.getBoundingClientRect();
          const entries = Array.from(panel.querySelectorAll("a,button")) as HTMLElement[];
          const last = entries.filter(el => el.getBoundingClientRect().height > 2).pop();
          return {
            panelBottom: Math.round(panelRect.bottom),
            viewportBottom: innerHeight,
            navTop,
            lastEntryBottom: last ? Math.round(last.getBoundingClientRect().bottom) : null,
          };
        });
        if (drawer) {
          expect(drawer.panelBottom, `${route} @${w}: the drawer runs past the viewport bottom`).toBeLessThanOrEqual(drawer.viewportBottom + 1);
          expect(drawer.panelBottom, `${route} @${w}: the drawer runs under the fixed tab bar`).toBeLessThanOrEqual(drawer.navTop + 1);
          if (drawer.lastEntryBottom !== null) {
            expect(drawer.lastEntryBottom, `${route} @${w}: the drawer's last entry sits under the fixed tab bar`).toBeLessThanOrEqual(drawer.navTop + 1);
          }
        }
        await menu.click();
      }
    }
  });
}
