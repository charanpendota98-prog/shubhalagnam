import { test, expect } from "@playwright/test";

// The page runs a service worker; a route registered on the page does not see a fetch
// the worker answers, so the config request must be intercepted at the context level.
test.use({ serviceWorkers: "block" });

/**
 * The help launcher must not depend on a network round trip.
 *
 * It used to be rendered only after /api/support-bot/config answered enabled:true,
 * with an invisible placeholder holding its place until then. On live dd05420d with
 * that request aborted, and separately returning 500, the button never appeared at
 * 3s, 5s or 7s: a member with a failing config fetch had no way to reach help at all.
 *
 * These two tests are the halves of the rule: the launcher is there when the config
 * fails, and the failure is reported INSIDE the panel rather than by removing the
 * affordance; and when the config answers, the panel still works.
 */

const CONFIG = /\/api\/support-bot\/config/;

/**
 * REACHABILITY, NOT PRESENCE IN THE VIEWPORT (changed 2026-12-22).
 *
 * These cases used to assert `toBeInViewport()` and `position: fixed`, because the
 * launcher was a fixed pill pinned to the bottom of the screen. That design is what
 * produced the defect this spec exists for: a fixed pill covers the page it is
 * helping with, and at 390 on /about it sat over 2,715 CSS px2 of a Telugu
 * paragraph. The launcher now renders in the page flow above the footer, where
 * SupportBot's own comment says it belongs, so it is reached by scrolling rather
 * than by being always on screen.
 *
 * What is asserted now is that a member CAN reach it: it is in the document, it is
 * not hidden, scrolling it into view puts it in the viewport, and it is not fixed.
 * What is deliberately no longer asserted is that it is visible without scrolling -
 * that was the old design's property, and asserting it here would forbid the fix.
 * The bottom-nav clearance case at the end covers the other half: when the member
 * reaches the bottom of the page, nothing covers the button.
 */

for (const [w, h] of [[390, 844], [1280, 800]] as const) {
  test(`the launcher is present and usable when the config fetch fails (${w})`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    await page.route(CONFIG, (route) => route.abort());
    await page.goto("/help");

    const launcher = page.getByTestId("support-launcher");
    await expect(launcher).toBeVisible();
    await launcher.scrollIntoViewIfNeeded();
    await expect(launcher).toBeInViewport();
    await expect(launcher).not.toHaveCSS("position", "fixed");

    await launcher.click();
    const panel = page.getByTestId("support-panel");
    await expect(panel).toBeVisible();
    // The failure is stated where the member is looking, not by an empty panel.
    const status = panel.getByTestId("support-bot-status");
    await expect(status).toBeVisible();
    // No address is promised here: the site has no logged-out route that accepts a
    // message and the one address it prints is unproven, so the panel offers a retry.
    await expect(status).not.toContainText("@");
    await expect(panel.getByTestId("support-retry")).toBeVisible();
  });

  test(`the panel still works when the config answers (${w})`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    await page.route(CONFIG, (route) =>
      route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ success: true, enabled: true, support_email: "x@example.invalid", chips: [] }) })
    );
    await page.goto("/help");

    const launcher = page.getByTestId("support-launcher");
    await expect(launcher).toBeVisible();
    await launcher.scrollIntoViewIfNeeded();
    await expect(launcher).toBeInViewport();
    await launcher.click();

    const panel = page.getByTestId("support-panel");
    await expect(panel).toBeVisible();
    await expect(panel.getByTestId("support-bot-status")).toHaveCount(0);
    // The starter chips are buttons inside the panel, so more than just the close button.
    expect(await panel.locator("button").count()).toBeGreaterThan(2);
  });
}

// The retry path: a member whose config read failed gets a control that re-reads it,
// rather than being handed off to an address nobody has proved receives mail.
for (const [w, h] of [[390, 844], [1280, 800]] as const) {
  test(`retry re-reads the config and opens the chat when it succeeds (${w})`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    let calls = 0;
    await page.route(CONFIG, (route) => {
      calls += 1;
      if (calls === 1) return route.abort();
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ success: true, enabled: true, support_email: "x@example.invalid", chips: [] }),
      });
    });
    await page.goto("/help");

    await page.getByTestId("support-launcher").click();
    await expect(page.getByTestId("support-bot-status")).toBeVisible();

    await page.getByTestId("support-retry").click();
    await expect(page.getByTestId("support-bot-status")).toHaveCount(0);
    expect(await page.getByTestId("support-panel").locator("button").count()).toBeGreaterThan(2);
    expect(calls).toBe(2);
  });
}

/**
 * The launcher's box must be clear of the fixed bottom navigation.
 *
 * The bottom nav sits at the bottom of the VIEWPORT, so a launcher anywhere in the
 * page can end up under it depending on scroll. The first measurements of this
 * change checked the launcher against TEXT and missed that entirely - a control can
 * be present, in the viewport, and covered. This asserts the box itself, at the
 * bottom of the page, in both languages.
 */
for (const [lang, route] of [["te", "/channels"], ["en", "/en/channels"]] as const) {
  test(`the launcher is clear of the fixed bottom nav ${lang}`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
    await page.goto(route);
    const launcher = page.getByTestId("support-launcher");
    await expect(launcher).toBeVisible();
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await page.waitForTimeout(300);
    const boxes = await page.evaluate(() => {
      const btn = document.querySelector('[data-testid="support-launcher"]')!;
      const nav = document.querySelector("nav.mobile-bottom-nav");
      const b = btn.getBoundingClientRect();
      if (!nav) return { launcher: { top: b.top, bottom: b.bottom, left: b.left, right: b.right }, nav: null };
      const n = nav.getBoundingClientRect();
      return {
        launcher: { top: b.top, bottom: b.bottom, left: b.left, right: b.right },
        nav: { top: n.top, bottom: n.bottom, left: n.left, right: n.right },
      };
    });
    if (!boxes.nav) return;
    const ox = Math.min(boxes.launcher.right, boxes.nav.right) - Math.max(boxes.launcher.left, boxes.nav.left);
    const oy = Math.min(boxes.launcher.bottom, boxes.nav.bottom) - Math.max(boxes.launcher.top, boxes.nav.top);
    const overlap = ox > 0 && oy > 0 ? ox * oy : 0;
    expect(overlap, `launcher box overlaps the fixed bottom nav by ${overlap} CSS px2`).toBe(0);
  });
}
