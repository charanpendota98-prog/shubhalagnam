/**
 * The panel tells the member "your profile is saved and nothing you typed is
 * lost". That sentence is only true if pressing "Save and check" actually
 * persists the form before the block line appears. These tests prove it by
 * reloading, not by reading code.
 *
 * Run against a seeded stack (Caddy topology or the local one-origin instance):
 *   ME_BASE_URL=http://127.0.0.1:8080 ME_PHONE=... ME_PASSWORD=... npx playwright test tests/me-save-and-check.spec.ts
 */
import { test, expect, type Page } from './fixtures/api-stub-guard';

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
  await expect(about).toBeVisible({ timeout: 30000 });
  await about.fill("I am a simple family oriented person from Hyderabad looking for a life partner.");
  const save = page.getByRole("button", { name: /Save and check|సేవ్ చేసి చూడండి/ });
  await expect(save).toBeEnabled({ timeout: 30000 });
  await save.click();
  // the confirmation only exists after the POST answers, which can take seconds
  await expect(page.getByText(/Saved\. What you typed is stored|సేవ్ అయింది/)).toBeVisible({ timeout: 60000 });

  await page.reload();
  await expect(page.locator(`#${ABOUT}`)).toHaveValue(/simple family oriented person/, { timeout: 30000 });
});

test("the last keystroke survives when the field never lost focus", async ({ page }) => {
  await login(page);
  await page.goto(`${BASE}/me`);
  const about = page.locator(`#${ABOUT}`);
  await expect(about).toBeVisible({ timeout: 30000 });
  await about.click();
  await about.type(" and a final keystroke");
  // no blur, no tab: click the panel button while the field is still focused
  const save = page.getByRole("button", { name: /Save and check|సేవ్ చేసి చూడండి/ });
  await expect(save).toBeEnabled({ timeout: 30000 });
  await save.click();
  await expect(page.getByText(/Saved\. What you typed is stored|సేవ్ అయింది/)).toBeVisible({ timeout: 60000 });

  await page.reload();
  await expect(page.locator(`#${ABOUT}`)).toHaveValue(/final keystroke/);
});

test("a failed save never claims the profile is saved", async ({ page }) => {
  await login(page);
  await page.route("**/api/profile/update", (route) => route.fulfill({ status: 500, body: "{}" }));
  await page.goto(`${BASE}/me`);
  await expect(page.locator(`#${ABOUT}`)).toBeVisible({ timeout: 30000 });
  await page.locator(`#${ABOUT}`).fill("I am a simple family oriented person from Hyderabad looking for a life partner.");
  const save = page.getByRole("button", { name: /Save and check|సేవ్ చేసి చూడండి/ });
  await expect(save).toBeEnabled({ timeout: 30000 });
  await save.click();
  await expect(page.getByText(/The save did not go through|సేవ్ కాలేదు/)).toBeVisible({ timeout: 60000 });
  await expect(page.getByText(/Saved\. What you typed is stored|సేవ్ అయింది/)).toHaveCount(0);
});
