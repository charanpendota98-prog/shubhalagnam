import { localeHref } from "./locale-href";
import { grantControlSession } from "./fixtures/control-session";
import { test, expect, type Page } from "@playwright/test";
import fs from "node:fs";

/**
 * Approving one member leaves the operator in the queue.
 *
 * THIS IS THE ASSERTION THAT IS RED ON MAIN TODAY. profileAction ends with loadCore(),
 * and loadCore calls setTab("overview") before it fetches anything, so approving one
 * member of nineteen throws the operator out of the list and the queue unmounts. The
 * operator navigates back for the next one, which is why clearing a backlog costs a
 * navigation per member.
 *
 * A test that asserts "the approval succeeded" passes on today's main and is worth
 * nothing: the approval does succeed. The failure is that the screen you were working
 * in disappears. So this asserts the thing we want, not the thing that happened:
 *   1. the queue is still on screen after the decision (its status chips are rendered,
 *      and they render only under tab === "queue");
 *   2. the approved row is gone from the list;
 *   3. the other member is still there, so the list did not simply empty itself.
 *
 * Backend answers are fixtures and the session is the repository's synthetic
 * control-session fixture. Nothing here talks to production.
 */

const out = "artifacts/console-approve-keeps-queue";
fs.mkdirSync(out, { recursive: true });

const A_ID = "APPROVE-KEEP-1";
const B_ID = "APPROVE-KEEP-2";
const A_NAME = "Synthetic Pending One";
const B_NAME = "Synthetic Pending Two";
const APPROVED_MESSAGE = "Approved; the profile is live.";

type Posted = { action?: string; csrf?: string | null; url?: string };

async function fixture(page: Page) {
  let approved = false;
  const posted: Posted[] = [];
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
          totals: { profiles: 3, pending: approved ? 1 : 2, approved: 1, rejected: 0, with_photo: 1, recorded_checks: 0, males: 1, females: 2, open_reports: 0, photos_pending: 0, interests: 0, posts: 0 },
          signups: { today: 0, last_7d: 0, series: [] },
          top_castes: [],
          top_states: [],
          top_districts: [],
        },
      });
    }
    if (url.pathname === "/api/control/profile-queue") {
      // Stateful on purpose: once the approval lands, the pending queue no longer holds
      // that member. A static fixture would let a stale list pass the "row is gone"
      // assertion for the wrong reason.
      const status = url.searchParams.get("status") || "pending";
      const rows = [
        { tsap_id: A_ID, full_name: A_NAME, status: "pending", gender: "Bride", district: "Hyderabad", photo_status: "approved" },
        { tsap_id: B_ID, full_name: B_NAME, status: "pending", gender: "Groom", district: "Warangal", photo_status: "approved" },
      ].filter((row) => (status === "pending" ? !(approved && row.tsap_id === A_ID) : false));
      return route.fulfill({ json: { success: true, items: rows, page: 1, pages: 1, matched: rows.length } });
    }
    if (url.pathname === `/api/control/profile/${A_ID}/action`) {
      const body = route.request().postDataJSON() as { action?: string } | null;
      posted.push({ action: body?.action, csrf: route.request().headers()["x-control-csrf"], url: route.request().url() });
      approved = true;
      return route.fulfill({ json: { success: true, tsap_id: A_ID, status: "approved", message: APPROVED_MESSAGE } });
    }
    return route.fulfill({ json: { success: true, items: [], stories: [], reports: [], queue: [], profiles: [], series: [] } });
  });
  return { posted, approved: () => approved };
}

// The first tap after mount can be lost while the dashboard's own /api/control/me and
// analytics land (the same class this repository measured for the language pill,
// src/lib/lang.tsx:20-40), so assert the RESULT of the tap and repeat it only while the
// result is absent. No fixed sleep.
async function openQueue(page: Page) {
  const queueTab = page.getByRole("button", { name: /Profile Queue/ }).first();
  await expect(async () => {
    await queueTab.click();
    await expect(page.getByRole("button", { name: "pending", exact: true })).toBeVisible({ timeout: 2000 });
  }).toPass({ timeout: 30_000 });
}

for (const width of [390, 1280] as const) {
  test(`approving one member leaves the queue open at ${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const f = await fixture(page);
    await page.goto(localeHref("/control", "en"));
    await openQueue(page);

    await expect(page.getByText(A_NAME, { exact: true })).toBeVisible();
    await expect(page.getByText(B_NAME, { exact: true })).toBeVisible();

    // The decision refreshes the dashboard counts, so the analytics request that follows
    // the approval is the console telling us it has finished reacting. Waiting for it is
    // what makes the assertions below deterministic: on today's main that reaction is
    // loadCore(), which switches the tab to Overview, and by the time the response lands
    // the queue is already gone. Asserting before it lands would pass on the frame where
    // the queue is still painted and prove nothing.
    const countsRefreshed = page.waitForResponse(
      (r) => r.url().includes("/api/control/analytics") && r.request().method() === "GET",
      { timeout: 15_000 },
    );
    await page.getByRole("button", { name: `Approve ${A_NAME}` }).click();
    await countsRefreshed;
    await expect(page.getByText(APPROVED_MESSAGE, { exact: true })).toBeVisible();

    // 1. Still in the queue, judged by the tab strip rather than by a transient paint:
    //    the active tab is the one carrying the selected style. On main the console has
    //    already switched to Overview by now and this is the assertion that goes red.
    await expect(page.getByRole("button", { name: /Profile Queue/ }).first()).toHaveClass(/maroon-gradient/);
    await expect(page.getByText("Name, ID or district", { exact: true })).toBeVisible();
    // 2. The approved member is gone from the list.
    await expect(page.getByText(A_NAME, { exact: true })).toHaveCount(0);
    // 3. And the other one is still listed, so the queue was not simply emptied.
    await expect(page.getByText(B_NAME, { exact: true })).toBeVisible();
    await page.screenshot({ path: `${out}/kept-${width}.png` });

    expect(f.posted).toHaveLength(1);
    expect(f.posted[0].action).toBe("approve");
    expect(f.posted[0].csrf).toBe("synthetic-csrf");
    expect(f.posted[0].url).toContain(`/api/control/profile/${A_ID}/action`);
    expect(f.approved()).toBe(true);
  });
}
