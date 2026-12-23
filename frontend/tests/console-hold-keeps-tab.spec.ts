import { localeHref } from "./locale-href";
import { grantControlSession } from "./fixtures/control-session";
import { test, expect, type Page } from "@playwright/test";
import fs from "node:fs";

/**
 * The operator stays in the queue after a decision.
 *
 * The holds spec proves the invariant that one release removes one member. This one
 * proves the thing that made clearing a backlog painful: every decision used to call
 * loadCore(), which resets the console to Overview, so the list you were working
 * through unmounted after each member and you had to navigate back to clear the next.
 * With 19 pending members and 20 pending photos that is 59 trips back to the queue.
 *
 * The assertion is deliberately the absence of navigation: after Clear hold, the
 * status chips are still on screen WITHOUT anything reopening the queue. If a future
 * change routes the decision back through loadCore(), this test fails and the holds
 * spec still passes, because that one tolerates both behaviours by design.
 *
 * Backend answers are fixtures (the dashboard is client-fetched) and the session is the
 * repository's synthetic control-session fixture. Nothing here talks to production.
 */

const out = "artifacts/console-hold-keeps-tab";
fs.mkdirSync(out, { recursive: true });

const HELD_ID = "HOLD-KEEP-1";
const OTHER_ID = "HOLD-KEEP-2";
const HELD_NAME = "Synthetic Released Hold";
const OTHER_NAME = "Synthetic Remaining Hold";

async function fixture(page: Page) {
  let cleared = false;
  const posted: { action?: string; url?: string }[] = [];
  await page.addInitScript(() => localStorage.setItem("tsap_lang", "en"));
  await grantControlSession(page);
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname === "/api/control/me") {
      return route.fulfill({ json: { role: "owner", username: "synthetic-owner", csrf: "synthetic-csrf" } });
    }
    if (url.pathname === "/api/control/analytics") {
      return route.fulfill({
        json: {
          role: "owner",
          totals: { profiles: 3, pending: 1, approved: 1, rejected: 0, with_photo: 1, recorded_checks: 0, males: 1, females: 2, open_reports: 0, photos_pending: 0, interests: 0, posts: 0 },
          signups: { today: 0, last_7d: 0, series: [] },
          top_castes: [],
          top_states: [],
          top_districts: [],
        },
      });
    }
    if (url.pathname === "/api/control/profile-queue") {
      const status = url.searchParams.get("status") || "pending";
      const rows = [
        { tsap_id: HELD_ID, full_name: HELD_NAME, status: "hidden", gender: "Bride", district: "Hyderabad", photo_status: "approved", hidden_by: "staff", hidden_reason: "admin: duplicate account", hidden_at: "2026-12-22T11:00:00" },
        { tsap_id: OTHER_ID, full_name: OTHER_NAME, status: "hidden", gender: "Groom", district: "Warangal", photo_status: "approved", hidden_by: "staff", hidden_reason: "admin: duplicate account", hidden_at: "2026-12-22T11:30:00" },
      ].filter((row) => (status === "hidden" ? !(cleared && row.tsap_id === HELD_ID) : false));
      return route.fulfill({ json: { success: true, items: rows, page: 1, pages: 1, matched: rows.length } });
    }
    if (url.pathname === `/api/control/profile/${HELD_ID}/action`) {
      const body = route.request().postDataJSON() as { action?: string } | null;
      posted.push({ action: body?.action, url: route.request().url() });
      cleared = true;
      return route.fulfill({
        json: { success: true, tsap_id: HELD_ID, status: "approved", listed: true, message: "Hold cleared; the profile is listed again." },
      });
    }
    return route.fulfill({ json: { success: true, items: [], stories: [], reports: [], queue: [], profiles: [], series: [] } });
  });
  return { posted, cleared: () => cleared };
}

// The first tap after mount can be lost while the dashboard's own /api/control/me and
// analytics land (this repo measured the same class for the language pill, src/lib/lang.tsx:20-40),
// so assert the result of the tap and repeat it only while the result is absent.
async function openHidden(page: Page) {
  const queueTab = page.getByRole("button", { name: /Profile Queue/ }).first();
  await page.goto(localeHref("/control", "en"));
  await expect(async () => {
    await queueTab.click();
    await page.getByRole("button", { name: "hidden", exact: true }).click();
    await expect(page.getByText(OTHER_NAME, { exact: true })).toBeVisible({ timeout: 2000 });
  }).toPass({ timeout: 30_000 });
}

for (const width of [390, 1280] as const) {
  test(`a release leaves the operator in the queue at ${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const f = await fixture(page);
    await openHidden(page);

    page.once("dialog", (dialog) => dialog.accept());
    await page.getByRole("button", { name: `Clear hold ${HELD_NAME}` }).click();

    await expect(page.getByText("Hold cleared; the profile is listed again.", { exact: true })).toBeVisible();

    // The whole point: no navigation, no reopening. The chips are still there.
    await expect(page.getByRole("button", { name: "hidden", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "pending", exact: true })).toBeVisible();
    await expect(page.getByText(HELD_NAME, { exact: true })).toHaveCount(0);
    await expect(page.getByText(OTHER_NAME, { exact: true })).toBeVisible();
    await page.screenshot({ path: `${out}/kept-${width}.png` });

    expect(f.posted).toHaveLength(1);
    expect(f.posted[0].action).toBe("release_hold");
    expect(f.cleared()).toBe(true);
  });
}
