/**
 * The panel tells the member "your profile is saved and nothing you typed is
 * lost". That sentence is only true if pressing "Save and check" actually
 * persists the form before the block line appears. These tests prove it by
 * reloading, not by reading code.
 *
 * Run against a seeded stack (Caddy topology or the local one-origin instance):
 *   ME_BASE_URL=http://127.0.0.1:8080 ME_PHONE=... ME_PASSWORD=... npx playwright test tests/me-save-and-check.spec.ts
 */
import { test, expect, type Page } from "@playwright/test";

const BASE = process.env.ME_BASE_URL || "";
const PHONE = process.env.ME_PHONE || "";
const PASSWORD = process.env.ME_PASSWORD || "";
const ABOUT = "me-about_myself";

test.skip(!BASE || !PHONE || !PASSWORD, "needs ME_BASE_URL, ME_PHONE and ME_PASSWORD for a seeded member");

async function login(page: Page) {
  const res = await page.request.post(`${BASE}/api/auth/login-password`, {
    data: { phone: PHONE, password: PASSWORD },
  });
  expect(res.ok()).toBeTruthy();
}

test("a below-the-bar save survives a cold reload", async ({ page }) => {
  await login(page);
  await page.goto(`${BASE}/me`);
  const about = page.locator(`#${ABOUT}`);
  await about.fill("I am a simple family oriented person from Hyderabad looking for a life partner.");
  await page.getByRole("button", { name: /Save and check|సేవ్ చేసి చూడండి/ }).click();
  await expect(page.getByText(/Saved\. What you typed is stored|సేవ్ అయింది/)).toBeVisible();

  await page.reload();
  await expect(page.locator(`#${ABOUT}`)).toHaveValue(/simple family oriented person/);
});

test("the last keystroke survives when the field never lost focus", async ({ page }) => {
  await login(page);
  await page.goto(`${BASE}/me`);
  const about = page.locator(`#${ABOUT}`);
  await about.click();
  await about.type(" and a final keystroke");
  // no blur, no tab: click the panel button while the field is still focused
  await page.getByRole("button", { name: /Save and check|సేవ్ చేసి చూడండి/ }).click();
  await expect(page.getByText(/Saved\. What you typed is stored|సేవ్ అయింది/)).toBeVisible();

  await page.reload();
  await expect(page.locator(`#${ABOUT}`)).toHaveValue(/final keystroke/);
});

test("a failed save never claims the profile is saved", async ({ page }) => {
  await login(page);
  await page.route("**/api/profile/update", (route) => route.fulfill({ status: 500, body: "{}" }));
  await page.goto(`${BASE}/me`);
  await page.locator(`#${ABOUT}`).fill("I am a simple family oriented person from Hyderabad looking for a life partner.");
  await page.getByRole("button", { name: /Save and check|సేవ్ చేసి చూడండి/ }).click();
  await expect(page.getByText(/The save did not go through|సేవ్ కాలేదు/)).toBeVisible();
  await expect(page.getByText(/Saved\. What you typed is stored|సేవ్ అయింది/)).toHaveCount(0);
});
