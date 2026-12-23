import { localeHref } from "./locale-href";
import { grantControlSession } from "./fixtures/control-session";
import { test, expect, type Page } from "@playwright/test";
import fs from "node:fs";

/**
 * The console's holds screen, as staff actually see it.
 *
 * The hold series (queue/staff-hold-and-console, aed55ad4) proves the backend across four
 * roles and a static test; nothing in it renders the screen. This spec does: the hidden
 * tab lists a held member with the category and the note the release decision was made
 * from, Clear hold sends the release, and a role that may not release is told so instead
 * of being shown a button that will refuse.
 *
 * It also pins the invariant the screen exists for: a release that the server refuses
 * never leaves the screen saying the member was cleared.
 *
 * Backend answers are fixtures (the dashboard is client-fetched) and the session is the
 * repository's synthetic control-session fixture. Nothing here talks to production.
 */

const out = "artifacts/console-hidden-hold";
fs.mkdirSync(out, { recursive: true });

const REPORT_ID = "HOLD-REPORT-1";
const STAFF_ID = "HOLD-STAFF-1";
const REPORT_NAME = "Synthetic Report Hold";
const STAFF_NAME = "Synthetic Staff Hold";
const REPORT_REASON = "admin: harassment report upheld";
const STAFF_REASON = "admin: duplicate account";

type Posted = { action?: string; csrf?: string | null; url?: string };

type FixtureOptions = {
  role?: "owner" | "worker" | "moderator" | "support";
  refuse?: boolean;
};

async function fixture(page: Page, options: FixtureOptions = {}) {
  const role = options.role ?? "owner";
  let cleared = false;
  const posted: Posted[] = [];
  await page.addInitScript(() => localStorage.setItem("tsap_lang", "en"));
  await grantControlSession(page);
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname === "/api/control/me") {
      return route.fulfill({ json: { role, username: `synthetic-${role}`, csrf: "synthetic-csrf" } });
    }
    if (url.pathname === "/api/control/analytics") {
      return route.fulfill({
        json: {
          role,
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
        {
          tsap_id: REPORT_ID,
          full_name: REPORT_NAME,
          status: "hidden",
          gender: "Bride",
          district: "Hyderabad",
          photo_status: "approved",
          hidden_by: "report_review",
          hidden_reason: REPORT_REASON,
          hidden_at: "2026-12-22T10:00:00",
        },
        {
          tsap_id: STAFF_ID,
          full_name: STAFF_NAME,
          status: "hidden",
          gender: "Groom",
          district: "Warangal",
          photo_status: "approved",
          hidden_by: "staff",
          hidden_reason: STAFF_REASON,
          hidden_at: "2026-12-22T11:00:00",
        },
      ].filter((row) => (status === "hidden" ? !(cleared && row.tsap_id === REPORT_ID) : false));
      return route.fulfill({ json: { success: true, items: rows, page: 1, pages: 1, matched: rows.length } });
    }
    if (url.pathname === `/api/control/profile/${REPORT_ID}/action`) {
      const body = route.request().postDataJSON() as { action?: string } | null;
      posted.push({ action: body?.action, csrf: route.request().headers()["x-control-csrf"], url: route.request().url() });
      if (options.refuse) {
        return route.fulfill({
          status: 409,
          json: {
            detail: {
              reason: "NOT_ON_HOLD",
              message_en: "This profile is not on a site-team hold, so there is nothing to clear.",
              message_te: "ఈ ప్రొఫైల్‌పై సైట్ టీమ్ హోల్డ్ లేదు, తీసేయడానికి ఏమీ లేదు.",
            },
          },
        });
      }
      cleared = true;
      return route.fulfill({
        json: { success: true, tsap_id: REPORT_ID, status: "approved", listed: true, message: "Hold cleared; the profile is listed again." },
      });
    }
    return route.fulfill({ json: { success: true, items: [], stories: [], reports: [], queue: [], profiles: [], series: [] } });
  });
  return { posted, cleared: () => cleared };
}

// THE FIRST TAP AFTER MOUNT CAN BE LOST. The tab strip re-renders when the dashboard's
// own /api/control/me and /api/control/analytics land, and a click that straddles that
// re-render never reaches React's handler: the console stays on Overview and the status
// chips this spec clicks never appear. This repository measured the same class for the
// language pill (src/lib/lang.tsx:20-40: 3 of 4 first taps dead at 390 with no settle,
// 0 of 4 with one). It is what made this spec fail at 1280 on a commit where it passed
// at 390, with the same selector finding the same button one run earlier. So assert the
// RESULT of the tap, not the fact of it, and tap again only while the result is absent.
// No fixed sleep: a sleep passes on one machine and fails on the next.
//
// The section tabs are the same for every control role, unlike the owner command
// center, so this works for the owner case and the worker case alike.
async function openQueue(page: Page) {
  const queueTab = page.getByRole("button", { name: /Profile Queue/ }).first();
  await expect(async () => {
    await queueTab.click();
    // "pending" is the chip every control role sees; its presence is the proof that the
    // queue tab actually opened.
    await expect(page.getByRole("button", { name: "pending", exact: true })).toBeVisible({ timeout: 2000 });
  }).toPass({ timeout: 30_000 });
}

async function openHiddenTab(page: Page) {
  await page.goto(localeHref("/control", "en"));
  // One retryable step from the tab click to the hidden rows: if a late re-render steals
  // any of those clicks, the whole sequence runs again instead of hanging on a chip that
  // is not on screen.
  await expect(async () => {
    await openQueue(page);
    // The queue opens on pending, and the fixture answers pending with NO held rows at
    // all - only status=hidden returns them. Asserting that is what makes the hidden tab
    // mean something: without it, a console that ignored the status filter and rendered
    // every row in every tab would pass this spec.
    await page.getByRole("button", { name: "pending", exact: true }).click();
    await expect(page.getByText(STAFF_NAME, { exact: true })).toHaveCount(0);
    await expect(page.getByText(REPORT_NAME, { exact: true })).toHaveCount(0);
    await page.getByRole("button", { name: "hidden", exact: true }).click();
    await expect(page.getByText(STAFF_NAME, { exact: true })).toBeVisible({ timeout: 2000 });
  }).toPass({ timeout: 30_000 });
}

for (const width of [390, 1280] as const) {
  test(`holds list their category and note, and clear at ${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const f = await fixture(page);
    await openHiddenTab(page);

    await expect(page.getByText(REPORT_NAME, { exact: true })).toBeVisible();
    await expect(page.getByText(STAFF_NAME, { exact: true })).toBeVisible();
    await expect(page.getByText(`Report-review hold · ${REPORT_REASON}`, { exact: true })).toBeVisible();
    await expect(page.getByText(`Site-team hold · ${STAFF_REASON}`, { exact: true })).toBeVisible();
    await page.screenshot({ path: `${out}/holds-${width}.png` });

    page.once("dialog", (dialog) => dialog.accept());
    await page.getByRole("button", { name: `Clear hold ${REPORT_NAME}` }).click();

    // A release on the base series runs loadCore(), which resets the console to Overview
    // and unmounts the holds list; the patch under test keeps the tab. Tolerate both:
    // reopen the queue and re-click the chip until the surviving member's row is on
    // screen, so a reset that lands mid-click costs a retry rather than the run. Nothing
    // here asserts which behaviour the build has - that is the patch's own test.
    await expect(page.getByText("Hold cleared; the profile is listed again.", { exact: true })).toBeVisible();
    expect(f.posted).toHaveLength(1);
    expect(f.posted[0].action).toBe("release_hold");
    expect(f.posted[0].csrf).toBe("synthetic-csrf");
    expect(f.posted[0].url).toContain(`/api/control/profile/${REPORT_ID}/action`);
    expect(f.cleared()).toBe(true);

    await expect(async () => {
      await openQueue(page);
      await page.getByRole("button", { name: "hidden", exact: true }).click();
      await expect(page.getByText(STAFF_NAME, { exact: true })).toBeVisible({ timeout: 2000 });
    }).toPass({ timeout: 30_000 });
    await expect(page.getByText(REPORT_NAME, { exact: true })).toHaveCount(0);
    await expect(page.getByText(STAFF_NAME, { exact: true })).toBeVisible();
    await expect(page.getByText(`Site-team hold · ${STAFF_REASON}`, { exact: true })).toBeVisible();
    await page.screenshot({ path: `${out}/cleared-${width}.png` });

    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBeTruthy();
  });
}

test("a role that may hide but not release is told who can, and gets no button", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 900 });
  await fixture(page, { role: "worker" });
  await openHiddenTab(page);

  await expect(page.getByText(REPORT_NAME, { exact: true })).toBeVisible();
  await expect(page.getByText(`Report-review hold · ${REPORT_REASON}`, { exact: true })).toBeVisible();
  await expect(page.getByText("A moderator can clear this", { exact: true })).toHaveCount(2);
  await expect(page.getByRole("button", { name: `Clear hold ${REPORT_NAME}` })).toHaveCount(0);
  await page.screenshot({ path: `${out}/worker-390.png` });
});

test("a refused release never leaves the member looking cleared", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 900 });
  const f = await fixture(page, { refuse: true });
  await openHiddenTab(page);

  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: `Clear hold ${REPORT_NAME}` }).click();

  await expect(page.getByText(REPORT_NAME, { exact: true })).toBeVisible();
  await expect(page.getByText("Hold cleared", { exact: false })).toHaveCount(0);
  expect(f.posted).toHaveLength(1);
  expect(f.posted[0].action).toBe("release_hold");
  expect(f.cleared()).toBe(false);
  await page.screenshot({ path: `${out}/refused-390.png` });
});
