import { localeHref } from "./locale-href";
import { test, expect } from './fixtures/api-stub-guard';

const DOB_FIXTURE = "1998-03-14";

async function loadSyntheticProfile(page: import("@playwright/test").Page, profile: Record<string, unknown>) {
  await page.setViewportSize({ width: 390, height: 900 });
  await page.addInitScript(() => localStorage.setItem("tsap_lang", "en"));
  const writes: string[] = [];
  await page.route("**/api/**", (route) => {
    const request = route.request();
    if (!["GET", "HEAD", "OPTIONS"].includes(request.method())) {
      writes.push(new URL(request.url()).pathname);
      return route.abort();
    }
    const path = new URL(request.url()).pathname;
    if (path === "/api/search/SYNTHETIC") {
      return route.fulfill({ json: { profile, quality: {} } });
    }
    return route.fulfill({ json: { success: true, valid: false, items: [] } });
  });
  await page.goto(localeHref("/biodata", "en"));
  await page.locator("#biodata-religion").selectOption("Hindu");
  await page.locator("#biodata-profile-id").fill("SYNTHETIC");
  await page.getByRole("button", { name: "Load details", exact: true }).click();
  return writes;
}

test("loaded biodata shows age, not the member's full date of birth", async ({ page }) => {
  const writes = await loadSyntheticProfile(page, {
    tsap_id: "SYNTHETIC",
    full_name: "SYNTHETIC PROFILE ONLY",
    gender: "Groom",
    religion: "Hindu",
    age: 28,
    dob: DOB_FIXTURE,
  });
  const canvas = page.locator("#biodata-canvas");
  await expect(canvas).toContainText("Age: 28");
  await expect(canvas).not.toContainText(DOB_FIXTURE);
  await page.screenshot({ path: test.info().outputPath("loaded-age-only.png"), fullPage: true });
  expect(writes).toEqual([]);
});

test("a marker-only loaded name is rejected before a JPG downloads", async ({ page }) => {
  const writes = await loadSyntheticProfile(page, {
    tsap_id: "SYNTHETIC",
    full_name: "—",
    gender: "Groom",
    religion: "Hindu",
  });
  const downloads: string[] = [];
  page.on("download", (download) => downloads.push(download.suggestedFilename()));
  await page.getByRole("button", { name: "Download HD JPG", exact: true }).click();
  // The id, not the role: Next mounts a route announcer with role="alert" on every page, so a
  // role locator is ambiguous (strict mode refuses it) and `.first()` would keep passing if the
  // product's own alert disappeared and only the announcer remained.
  await expect(page.locator("#biodata-name-error")).toContainText("Add the full name");
  expect(downloads).toEqual([]);
  expect(writes).toEqual([]);
  await page.screenshot({ path: test.info().outputPath("name-required-no-download.png"), fullPage: true });
});
