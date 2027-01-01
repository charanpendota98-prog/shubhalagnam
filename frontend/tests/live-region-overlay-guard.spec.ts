import { localeHref } from "./locale-href";
import { test, expect } from './fixtures/api-stub-guard';

/**
 * Live-region / toast guard.
 *
 * Finding: in this app every toast is an inline element in the page flow — a
 * role="status" or role="alert" paragraph inside the member workspace, the
 * bureau console, daily matches, the login card — not a fixed layer. So the
 * fixed tab bar cannot paint over a toast today, and no test needs to prove a
 * case that does not exist.
 *
 * This pins the finding so it cannot quietly stop being true. Two assertions:
 *  1. No fixed or sticky element may cover the centre of a visible live region.
 *  2. A live region that is itself fixed (a floating toast, if someone builds
 *     one later) may not overlap the fixed tab bar.
 * The second test injects a fixed toast over the tab bar and requires the
 * detector to flag it, so a passing run means the guard can still fail.
 */

const WIDTHS = [
  { w: 320, h: 568 },
  { w: 390, h: 844 },
  { w: 768, h: 1024 },
  { w: 1280, h: 800 },
];

const ROUTES = ["/", "/login", "/safety", "/matches"];

const SCAN = () => {
  const navEl = document.querySelector(".mobile-bottom-nav") as HTMLElement | null;
  const navRect = navEl && navEl.getBoundingClientRect().height > 2 ? navEl.getBoundingClientRect() : null;
  const fixed = (Array.from(document.querySelectorAll("body *")) as HTMLElement[]).filter(el => {
    const cs = getComputedStyle(el);
    if (cs.position !== "fixed" && cs.position !== "sticky") return false;
    if (cs.pointerEvents === "none") return false;
    if (el.closest("[aria-hidden='true']")) return false;
    const r = el.getBoundingClientRect();
    return r.width > 2 && r.height > 2;
  });
  const live = (Array.from(document.querySelectorAll('[role="status"], [role="alert"], [aria-live]')) as HTMLElement[]).filter(el => {
    const r = el.getBoundingClientRect();
    return r.width > 2 && r.height > 2 && (el.textContent || "").trim().length > 0;
  });
  return live.map(el => {
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const inView = cx >= 0 && cx <= innerWidth && cy >= 0 && cy <= innerHeight;
    const hit = inView ? document.elementFromPoint(cx, cy) : null;
    const covering = hit ? fixed.find(f => f === hit || f.contains(hit)) : null;
    return {
      text: (el.textContent || "").trim().replace(/\s+/g, " ").slice(0, 40),
      position: cs.position,
      coveredByFixed: !!covering && covering !== el && !el.contains(covering),
      covering: covering ? covering.tagName.toLowerCase() + "." + String(covering.className || "").slice(0, 28) : null,
      fixedLiveOverlapsNav: cs.position === "fixed" && navRect
        ? Math.round(Math.max(0, Math.min(r.bottom, navRect.bottom) - Math.max(r.top, navRect.top)))
        : 0,
    };
  });
};

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.route("**/api/**", (r: any) => {
    const p = new URL(r.request().url()).pathname;
    if (p === "/api/auth/verify") return r.fulfill({ json: { valid: true, tsap_id: "LONGMEMBER1234567890123" } });
    return r.fulfill({ json: { success: true, rows: [], profiles: [], total: 0, searches: [], saved: [], messages: [], items: [] } });
  });
});

for (const route of ROUTES) {
  test(`live regions stay clear of fixed furniture: ${route}`, async ({ page }) => {
    for (const { w, h } of WIDTHS) {
      await page.setViewportSize({ width: w, height: h });
      await page.goto(localeHref(route, "en"), { waitUntil: "domcontentloaded" });
      await page.waitForTimeout(600);
      await page.evaluate(() => window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "instant" as ScrollBehavior }));
      await page.waitForTimeout(400);
      const regions = await page.evaluate(SCAN);
      if (regions.length) console.log(`LIVE ${route}@${w} ` + JSON.stringify(regions));
      for (const region of regions) {
        expect(region.coveredByFixed, `${route} @${w}: a fixed element covers the live region "${region.text}"`).toBe(false);
        expect(region.fixedLiveOverlapsNav, `${route} @${w}: a fixed live region overlaps the tab bar`).toBe(0);
      }
    }
  });
}

test("the guard still detects a fixed toast over the tab bar", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(localeHref("/safety", "en"), { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(800);

  // A toast built the wrong way: fixed to the bottom edge, which is where the
  // tab bar lives. The detector must call this out.
  await page.evaluate(() => {
    const toast = document.createElement("div");
    toast.setAttribute("role", "status");
    toast.textContent = "Saved";
    toast.style.cssText = "position:fixed;left:0;right:0;bottom:0;height:48px;z-index:70;background:#0f766e;color:#fff;display:flex;align-items:center;justify-content:center";
    document.body.appendChild(toast);
  });
  await page.waitForTimeout(200);
  const regions = await page.evaluate(SCAN);
  const flagged = regions.filter(r => r.fixedLiveOverlapsNav > 0);
  console.log("GUARD_SELFTEST " + JSON.stringify(regions.filter(r => r.text === "Saved")));
  expect(flagged.length, "the guard failed to notice a fixed toast sitting on the tab bar").toBeGreaterThan(0);
});
