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

for (const [w, h] of [[390, 844], [1280, 800]] as const) {
  test(`the launcher is present and usable when the config fetch fails (${w})`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    await page.route(CONFIG, (route) => route.abort());
    await page.goto("/help");

    const launcher = page.getByTestId("support-launcher");
    await expect(launcher).toBeVisible();
    await expect(launcher).toBeInViewport();
    await expect(launcher).toHaveCSS("position", "fixed");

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
