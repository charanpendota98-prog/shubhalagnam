import { localeHref } from "./locale-href";
import { grantControlSession } from "./fixtures/control-session";
import { test, expect, type Page } from "@playwright/test";

/**
 * Acting on a member leaves the operator where they were.
 *
 * profileAction ended with loadCore(), and loadCore sets the tab to Overview before it
 * fetches anything, so approving or rejecting one member unmounted the queue and dropped
 * the operator on a different screen. Clearing 19 members cost 19 navigations back. This
 * drives both actions and asserts the screen they were taken from is still the screen
 * afterwards: the queue tab is still selected, the status filter is still the one that was
 * chosen, and the scroll position has not jumped to the top.
 *
 * Backend answers are fixtures and the session is the repository's synthetic
 * control-session fixture. Nothing here talks to production.
 */

const ROWS = Array.from({ length: 12 }, (_, i) => ({
  tsap_id: `STAY-${String(i + 1).padStart(2, "0")}`,
  full_name: `Synthetic Row ${String(i + 1).padStart(2, "0")}`,
  status: "pending", gender: "Bride", district: "Hyderabad", photo_status: "none",
  created_at: "2026-12-20T10:00:00",
}));

async function fixture(page: Page) {
  const acted = new Set<string>();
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
          totals: { profiles: 12, pending: 12 - acted.size, approved: acted.size, rejected: 0, with_photo: 0, recorded_checks: 0, males: 0, females: 12, open_reports: 0, photos_pending: 0, interests: 0, posts: 0 },
          signups: { today: 0, last_7d: 0, series: [] },
          top_castes: [], top_states: [], top_districts: [],
        },
      });
    }
    if (url.pathname === "/api/control/profile-queue") {
      const status = url.searchParams.get("status") || "pending";
      const items = status === "pending" ? ROWS.filter((r) => !acted.has(r.tsap_id)) : [];
      return route.fulfill({ json: { success: true, items, page: 1, pages: 1, matched: items.length } });
    }
    if (url.pathname.startsWith("/api/control/profile/") && url.pathname.endsWith("/action")) {
      const id = decodeURIComponent(url.pathname.split("/")[4] || "");
      acted.add(id);
      return route.fulfill({ json: { success: true, tsap_id: id, message: "Done." } });
    }
    return route.fulfill({ json: { success: true, items: [], stories: [], reports: [], queue: [], profiles: [], series: [] } });
  });
  return { acted };
}

async function openQueue(page: Page) {
  const queueTab = page.getByRole("button", { name: /Profile Queue/ }).first();
  await page.goto(localeHref("/control", "en"));
  await expect(async () => {
    await queueTab.click();
    await expect(page.getByRole("button", { name: "pending", exact: true })).toBeVisible({ timeout: 2000 });
  }).toPass({ timeout: 30_000 });
}

async function stillInTheQueue(page: Page, expectedScrollFloor: number) {
  await expect(page.getByRole("button", { name: /Profile Queue/ }).first()).toHaveClass(/maroon-gradient/);
  await expect(page.getByRole("button", { name: "pending", exact: true })).toHaveClass(/maroon-gradient/);
  await expect(page.getByText("Name, ID or district", { exact: true })).toBeVisible();
  expect(await page.evaluate(() => Math.round(window.scrollY))).toBeGreaterThanOrEqual(expectedScrollFloor);
}

test("approve keeps the queue, the filter and the scroll position", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 700 });
  const f = await fixture(page);
  await openQueue(page);
  await expect(page.getByText("Synthetic Row 12", { exact: true })).toBeVisible();

  // Work from the bottom of the list, the way an operator clearing a backlog would.
  await page.getByText("Synthetic Row 11", { exact: true }).scrollIntoViewIfNeeded();
  const scrolledTo = await page.evaluate(() => Math.round(window.scrollY));
  expect(scrolledTo).toBeGreaterThan(200);

  await page.getByRole("button", { name: "Approve Synthetic Row 11" }).click();
  await expect(page.getByText("Synthetic Row 11", { exact: true })).toHaveCount(0);
  await stillInTheQueue(page, scrolledTo - 40);
  await expect(page.getByText("Synthetic Row 10", { exact: true })).toBeVisible();
  expect([...f.acted]).toEqual(["STAY-11"]);
  await page.screenshot({ path: "artifacts/console-queue-stays/after-approve.png" });
});

test("reject keeps the queue, the filter and the scroll position", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 700 });
  const f = await fixture(page);
  await openQueue(page);
  await page.getByText("Synthetic Row 09", { exact: true }).scrollIntoViewIfNeeded();
  const scrolledTo = await page.evaluate(() => Math.round(window.scrollY));

  page.once("dialog", (dialog) => dialog.accept("The photo is not of this person."));
  await page.getByRole("button", { name: "Reject Synthetic Row 09" }).click();
  await expect(page.getByText("Synthetic Row 09", { exact: true })).toHaveCount(0);
  await stillInTheQueue(page, scrolledTo - 40);
  expect([...f.acted]).toEqual(["STAY-09"]);
});
