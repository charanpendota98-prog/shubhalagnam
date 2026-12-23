import { localeHref } from "./locale-href";
import { grantControlSession } from "./fixtures/control-session";
import { test, expect, type Page } from "@playwright/test";

/**
 * A gender-held row can be seen, cannot be approved, and can be settled.
 *
 * The console used to render a held row exactly like an open one: same name, same id,
 * no badge, no reason, and an Approve button that looked live and refused with a 409
 * whose detail is an object. A held row could not be settled by anyone either, because
 * the route that records what the member said was guarded by the admin key, which a
 * control session does not satisfy.
 *
 * Three assertions, one per part, and each is red on the console before the patch:
 *   1. the row says it is held, in words, from the row's own reason;
 *   2. Approve is not available - disabled and aria-disabled, not merely refusing;
 *   3. recording what the member said clears the row, and only then is Approve enabled.
 *
 * Backend answers are fixtures and the session is the repository's synthetic
 * control-session fixture. Nothing here talks to production.
 */

const HELD_ID = "GENDER-HELD-1";
const HELD_NAME = "Synthetic Held Row";
const OPEN_ID = "GENDER-OPEN-1";
const OPEN_NAME = "Synthetic Open Row";

type Posted = { gender?: string; channel?: string; said_on?: string; note?: string; url?: string };

async function fixture(page: Page) {
  let settled = false;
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
          totals: { profiles: 2, pending: 2, approved: 0, rejected: 0, with_photo: 0, recorded_checks: 0, males: 0, females: 2, open_reports: 0, photos_pending: 0, interests: 0, posts: 0 },
          signups: { today: 0, last_7d: 0, series: [] },
          top_castes: [], top_states: [], top_districts: [],
        },
      });
    }
    if (url.pathname === "/api/control/profile-queue") {
      const status = url.searchParams.get("status") || "pending";
      const rows = [
        { tsap_id: HELD_ID, full_name: HELD_NAME, status: "pending", gender: "Bride", district: "Hyderabad", photo_status: "none", created_at: "2026-12-20T10:00:00", gender_review: settled ? "" : "held" },
        { tsap_id: OPEN_ID, full_name: OPEN_NAME, status: "pending", gender: "Groom", district: "Warangal", photo_status: "none", created_at: "2026-12-20T10:00:00" },
      ].filter(() => status === "pending");
      return route.fulfill({ json: { success: true, items: rows, page: 1, pages: 1, matched: rows.length } });
    }
    if (url.pathname === `/api/control/profile/${HELD_ID}/gender-confirmation`) {
      const body = route.request().postDataJSON() as Posted | null;
      posted.push({ ...(body || {}), url: route.request().url() });
      settled = true;
      return route.fulfill({ json: { success: true, tsap_id: HELD_ID, blocked: "", recorded_gender: body?.gender || "", channel: body?.channel || "", said_on: body?.said_on || "" } });
    }
    return route.fulfill({ json: { success: true, items: [], stories: [], reports: [], queue: [], profiles: [], series: [] } });
  });
  return { posted, settled: () => settled };
}

async function openQueue(page: Page) {
  const queueTab = page.getByRole("button", { name: /Profile Queue/ }).first();
  await page.goto(localeHref("/control", "en"));
  await expect(async () => {
    await queueTab.click();
    await expect(page.getByRole("button", { name: "pending", exact: true })).toBeVisible({ timeout: 2000 });
  }).toPass({ timeout: 30_000 });
}

test("a held row says it is held, cannot be approved, and can be settled", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  const f = await fixture(page);
  await openQueue(page);
  await expect(page.getByText(HELD_NAME, { exact: true })).toBeVisible();
  await expect(page.getByText(OPEN_NAME, { exact: true })).toBeVisible();

  // 1. The row says it is held, in words, from its own reason.
  const badge = page.getByTestId("gender-review-badge");
  await expect(badge).toHaveCount(1);
  await expect(badge).toContainText("Gender held");

  // 2. Approve is not available on it, and is still available on the open row.
  const heldApprove = page.getByRole("button", { name: `Approve ${HELD_NAME}` });
  await expect(heldApprove).toBeDisabled();
  await expect(heldApprove).toHaveAttribute("aria-disabled", "true");
  await expect(page.getByRole("button", { name: `Approve ${OPEN_NAME}` })).toBeEnabled();

  // 3. Record what the member said; the row clears and Approve becomes available.
  await page.getByLabel(`Gender the member said ${HELD_NAME}`).selectOption("Bride");
  await page.getByLabel(`How it reached us ${HELD_NAME}`).selectOption("phone");
  await page.getByLabel(`The day they said it ${HELD_NAME}`).fill("2026-12-22");
  await page.getByRole("button", { name: `Record the member's answer ${HELD_NAME}` }).click();

  await expect(page.getByTestId("gender-review-badge")).toHaveCount(0);
  await expect(page.getByRole("button", { name: `Approve ${HELD_NAME}` })).toBeEnabled();

  expect(f.posted).toHaveLength(1);
  expect(f.posted[0]).toMatchObject({ gender: "Bride", channel: "phone", said_on: "2026-12-22" });
  expect(f.posted[0].url).toContain(`/api/control/profile/${HELD_ID}/gender-confirmation`);
  expect(f.settled()).toBe(true);
});
