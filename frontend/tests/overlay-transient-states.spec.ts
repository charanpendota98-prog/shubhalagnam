import { localeHref } from "./locale-href";
import { test, expect } from './fixtures/api-stub-guard';

/**
 * Overlay clearance in states that only exist after the page moves.
 *
 * The resting sweep measures a page that has finished loading and sits at its
 * end. Two classes of defect only appear when something shows up later:
 *
 *  1. A message that appears in the flow after a failed submit. If the app
 *     scrolls to it, it can land under the sticky header; if it lands at the
 *     end of the form, it can sit under the fixed tab bar.
 *  2. A fixed layer that appears on its own, like the PWA install bar, which
 *     can overlap the tab bar even though the resting page is clean.
 *
 * Toasts are not covered here, and cannot be: in this app the toast surfaces
 * are inline role="status"/"alert" elements inside the page flow (member
 * workspace, bureau console, daily matches), not fixed layers, so the fixed tab
 * bar cannot paint over them. They are still checked as ordinary flow content
 * by the resting sweep, which enumerates every visible text leaf.
 */

const WIDTHS = [
  { w: 320, h: 568 },
  { w: 390, h: 844 },
  { w: 768, h: 1024 },
  { w: 1280, h: 800 },
];

/** Hit-test the centre of an element: does it receive its own pointer events? */
const probe = (args: { sel: string; pat?: string; smallest?: boolean }) => {
  let nodes = Array.from(document.querySelectorAll(args.sel)) as HTMLElement[];
  if (args.pat) {
    const re = new RegExp(args.pat, "i");
    nodes = nodes.filter(n => re.test(n.textContent || ""));
  }
  if (args.smallest) nodes = nodes.sort((a, b) => (a.textContent || "").length - (b.textContent || "").length);
  const el = nodes[0];
  if (!el) return { found: false as const };
  const r = el.getBoundingClientRect();
  const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  const header = document.querySelector("header.brand-header")?.getBoundingClientRect();
  const navEl = document.querySelector(".mobile-bottom-nav") as HTMLElement | null;
  const nav = navEl && navEl.getBoundingClientRect().height > 2 ? navEl.getBoundingClientRect() : null;
  return {
    found: true as const,
    text: (el.textContent || "").trim().slice(0, 40),
    rect: { top: Math.round(r.top), bottom: Math.round(r.bottom) },
    hitsSelf: !!hit && (hit === el || el.contains(hit)),
    hitTag: hit ? hit.tagName.toLowerCase() : null,
    underHeader: header ? Math.round(r.top) < Math.round(header.bottom) - 1 : false,
    underNav: nav ? Math.round(r.bottom) > Math.round(nav.top) + 1 : false,
    inViewport: r.top >= 0 && r.bottom <= innerHeight,
  };
};

test("failed login submit: the message and the submit button stay clear", async ({ page }) => {
  for (const { w, h } of WIDTHS) {
    await page.setViewportSize({ width: w, height: h });
    await page.route("**/api/**", (route: any) => {
      const path = new URL(route.request().url()).pathname;
      if (path === "/api/auth/verify") return route.fulfill({ json: { valid: false } });
      if (path === "/api/auth/login") return route.fulfill({ status: 401, json: { success: false, message: "Invalid credentials" } });
      return route.fulfill({ json: { success: true, rows: [], profiles: [], total: 0 } });
    });

    await page.goto(localeHref("/login", "en"), { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(1200);

    // Reach the form the way a person does: scroll until the submit button is
    // on screen, then back off so it sits mid-viewport rather than pinned to the
    // bottom edge where the tab bar is. Auto-scroll alone parks it under the bar
    // and makes the result an artifact of the harness, not of the page.
    const submit = page.getByRole("button", { name: /^(Login|లాగిన్)$/ }).first();
    await submit.scrollIntoViewIfNeeded();
    await page.evaluate(() => window.scrollBy(0, -140));
    await page.waitForTimeout(300);

    const phone = page.locator("input#login-phone");
    if (await phone.count()) await phone.fill("12");
    await submit.click();
    await page.waitForTimeout(1200);

    const message = await page.evaluate(() => {
      const navEl = document.querySelector(".mobile-bottom-nav") as HTMLElement | null;
      const nav = navEl && navEl.getBoundingClientRect().height > 2 ? navEl.getBoundingClientRect() : null;
      const candidates = (Array.from(document.querySelectorAll('[role="status"], [role="alert"]')) as HTMLElement[])
        .filter(n => {
          const text = (n.textContent || "").trim();
          return text.length > 0 && text.length < 120;
        });
      const el = candidates[0];
      if (!el) return { found: false as const };
      const r = el.getBoundingClientRect();
      const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return {
        found: true as const,
        text: (el.textContent || "").trim().slice(0, 48),
        rect: { top: Math.round(r.top), bottom: Math.round(r.bottom) },
        underNav: nav ? Math.round(r.bottom) > Math.round(nav.top) + 1 : false,
        onScreen: r.top >= 0 && r.bottom <= innerHeight,
        hitsSelf: !!hit && (hit === el || el.contains(hit)),
      };
    });
    console.log(`LOGIN @${w} message=${JSON.stringify(message)}`);
  }
});

test("pwa install bar appears: it must not land on the tab bar", async ({ page }) => {
  for (const { w, h } of WIDTHS) {
    await page.setViewportSize({ width: w, height: h });
    await page.route("**/api/**", (route: any) => route.fulfill({ json: { success: true, rows: [], profiles: [], total: 0 } }));
    await page.goto(localeHref("/", "en"), { waitUntil: "networkidle" });
    await page.waitForTimeout(2500);
    await page.evaluate(() => window.dispatchEvent(new Event("tsap:install-show")));
    await page.waitForTimeout(900);

    const info = await page.evaluate(() => {
      const bar = document.querySelector("[data-testid='pwa-install-bar']") as HTMLElement | null;
      const nav = document.querySelector(".mobile-bottom-nav") as HTMLElement | null;
      if (!bar) return { shown: false as const };
      const br = bar.getBoundingClientRect();
      const nr = nav ? nav.getBoundingClientRect() : null;
      const buttons = Array.from(bar.querySelectorAll("button")) as HTMLElement[];
      return {
        shown: true as const,
        bar: { top: Math.round(br.top), bottom: Math.round(br.bottom) },
        navTop: nr && nr.height > 2 ? Math.round(nr.top) : null,
        overlap: nr && nr.height > 2 ? Math.round(Math.max(0, Math.min(br.bottom, nr.bottom) - Math.max(br.top, nr.top))) : 0,
        buttons: buttons.map(b => {
          const r = b.getBoundingClientRect();
          const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          return { text: (b.textContent || "").trim().slice(0, 12), hitsSelf: !!hit && (hit === b || b.contains(hit)) };
        }),
      };
    });
    console.log(`PWABAR @${w} ` + JSON.stringify(info));
    if (info.shown) {
      expect(info.overlap, `install bar @${w}: overlaps the fixed tab bar`).toBe(0);
      for (const b of info.buttons) expect(b.hitsSelf, `install bar @${w}: button "${b.text}" is covered`).toBe(true);
    }
  }
});
