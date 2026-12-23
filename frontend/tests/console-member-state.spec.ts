import { localeHref } from "./locale-href";
import { grantControlSession } from "./fixtures/control-session";
import { test, expect, type Page } from "@playwright/test";

/**
 * A departed member and a banned one must not look the same.
 *
 * The console printed the raw status word for any row that was not pending, so "Deleted"
 * and "Banned" sat there as two grey words with no meaning attached: one is an account the
 * member closed and nobody can act on, the other is a decision that can be appealed and
 * lifted. This spec puts one of each on the same screen and asserts they read as different
 * things, in words, and that neither offers an action.
 *
 * It reads the server's derived member_state (active / pending / banned / departed), not
 * the raw status, because the raw status has eight-plus values and cannot say whether an
 * erasure is pending or finished.
 *
 * Backend answers are fixtures and the session is the repository's synthetic
 * control-session fixture. Nothing here talks to production.
 */

const DEPARTED_NAME = "Synthetic Departed Row";
const BANNED_NAME = "Synthetic Banned Row";
const ACTIVE_NAME = "Synthetic Active Row";

async function fixture(page: Page) {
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
          totals: { profiles: 3, pending: 0, approved: 1, rejected: 0, with_photo: 0, recorded_checks: 0, males: 1, females: 2, open_reports: 0, photos_pending: 0, interests: 0, posts: 0 },
          signups: { today: 0, last_7d: 0, series: [] },
          top_castes: [], top_states: [], top_districts: [],
        },
      });
    }
    if (url.pathname === "/api/control/profile-queue") {
      const status = url.searchParams.get("status") || "pending";
      const all = [
        { tsap_id: "STATE-1", full_name: DEPARTED_NAME, status: "deleted", member_state: "departed", gender: "Bride", district: "Hyderabad", photo_status: "none", created_at: "2026-12-01T10:00:00" },
        { tsap_id: "STATE-2", full_name: BANNED_NAME, status: "banned", member_state: "banned", gender: "Groom", district: "Warangal", photo_status: "none", created_at: "2026-12-02T10:00:00" },
        { tsap_id: "STATE-3", full_name: ACTIVE_NAME, status: "approved", member_state: "active", gender: "Bride", district: "Guntur", photo_status: "approved", created_at: "2026-12-03T10:00:00" },
      ];
      const rows = status === "all" ? all : all.filter((r) => r.status === status);
      return route.fulfill({ json: { success: true, items: rows, page: 1, pages: 1, matched: rows.length } });
    }
    return route.fulfill({ json: { success: true, items: [], stories: [], reports: [], queue: [], profiles: [], series: [] } });
  });
}

async function openQueue(page: Page) {
  const queueTab = page.getByRole("button", { name: /Profile Queue/ }).first();
  await page.goto(localeHref("/control", "en"));
  await expect(async () => {
    await queueTab.click();
    await expect(page.getByRole("button", { name: "pending", exact: true })).toBeVisible({ timeout: 2000 });
  }).toPass({ timeout: 30_000 });
}

test("a departed row and a banned row read as different things, and neither is actionable", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await fixture(page);
  await openQueue(page);
  await page.getByRole("button", { name: "all", exact: true }).click();

  await expect(page.getByText(DEPARTED_NAME, { exact: true })).toBeVisible();
  await expect(page.getByText(BANNED_NAME, { exact: true })).toBeVisible();
  await expect(page.getByText(ACTIVE_NAME, { exact: true })).toBeVisible();

  // The two states read as different things, in words a person acts on.
  await expect(page.getByText("Departed — account closed", { exact: true })).toBeVisible();
  await expect(page.getByText("Banned — can be appealed", { exact: true })).toBeVisible();
  await expect(page.getByText("Active", { exact: true })).toBeVisible();

  // The raw status word is no longer what the screen says.
  await expect(page.getByText("deleted", { exact: true })).toHaveCount(0);
  await expect(page.getByText("banned", { exact: true })).toHaveCount(0);

  // Neither a departed nor a banned member offers an action.
  await expect(page.getByRole("button", { name: `Approve ${DEPARTED_NAME}` })).toHaveCount(0);
  await expect(page.getByRole("button", { name: `Approve ${BANNED_NAME}` })).toHaveCount(0);
  await expect(page.getByRole("button", { name: `Reject ${DEPARTED_NAME}` })).toHaveCount(0);

  await page.screenshot({ path: "artifacts/console-member-state/queue-1280.png" });
});
