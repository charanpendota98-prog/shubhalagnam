import { test, expect, type Page } from "@playwright/test";

/**
 * PWA install bar placement.
 *
 * Regression: on a 390px phone the auto-show install banner overlapped the
 * phone/password fields on /login until dismissed. The banner now stays off
 * the auth screens entirely, while the install path keeps working elsewhere.
 *
 * NOTE: run against a production standalone server (VISUAL_BASE_URL=...);
 * in `next dev` the PWA client component does not reliably mount, which
 * suppresses the banner everywhere and makes the positive cases fail.
 */

const MOBILE = { width: 390, height: 844 };
// PWA.tsx no longer auto-shows on a timer: the bar arms once the visitor has
// scrolled past the hero. These helpers fire beforeinstallprompt and then
// scroll, so this wait covers hydration and the re-render, not a six-second delay.
const AUTO_SHOW_WAIT_MS = 2_000;

async function dispatchAutoInstallPromptOnce(page: Page) {
  await page.evaluate(() => {
    window.dispatchEvent(new Event("beforeinstallprompt")); window.scrollTo(0, Math.max(0, document.documentElement.scrollHeight - window.innerHeight)); // the bar arms past the hero now
  });
  await page.waitForTimeout(AUTO_SHOW_WAIT_MS);
}

async function dispatchAutoInstallPrompt(page: Page) {
  // Dev-mode hydration can outlast a fixed wait: keep re-arming the prompt and
  // the scroll until the bar appears, or the budget ends.
  const deadline = Date.now() + 30_000;
  for (;;) {
    await page.evaluate(() => {
      window.dispatchEvent(new Event("beforeinstallprompt")); window.scrollTo(0, Math.max(0, document.documentElement.scrollHeight - window.innerHeight)); // the bar arms past the hero now
    });
    const shown = await page
      .getByTestId("pwa-install-bar")
      .isVisible()
      .catch(() => false);
    if (shown) return;
    if (Date.now() > deadline) {
      await page.waitForTimeout(AUTO_SHOW_WAIT_MS);
      return;
    }
    await page.waitForTimeout(1_000);
  }
}

test.describe("PWA install bar placement", () => {
  test.use({ viewport: MOBILE });

  for (const route of ["/login", "/register", "/verify"]) {
    test(`${route} keeps the auth screen clear of the auto install bar`, async ({ page }) => {
      const response = await page.goto(route, { waitUntil: "networkidle" });
      expect(response, `${route} must respond`).not.toBeNull();
      await page.waitForTimeout(1200); // hydration: PWA listener must be attached before dispatch
      await dispatchAutoInstallPromptOnce(page);
      await expect(page.getByTestId("pwa-install-bar")).toHaveCount(0);
    });
  }

  test("home still auto-shows the install bar", async ({ page }) => {
    const response = await page.goto("/", { waitUntil: "domcontentloaded" });
    expect(response, "home must respond").not.toBeNull();
    await page.waitForTimeout(600);
    await dispatchAutoInstallPrompt(page);
    await expect(page.getByTestId("pwa-install-bar")).toBeVisible();
  });

  test("a non-home route never shows the install bar", async ({ page }) => {
    const response = await page.goto("/channels", { waitUntil: "domcontentloaded" });
    expect(response, "/channels must respond").not.toBeNull();
    await page.waitForTimeout(800);
    // Same arms a visitor gives it: the browser's prompt event, a scroll past the
    // hero, and the explicit control's event. Home only means all three stay quiet.
    await page.evaluate(() => {
      window.dispatchEvent(new Event("beforeinstallprompt"));
      window.dispatchEvent(new Event("tsap:install-show"));
      window.scrollTo(0, document.documentElement.scrollHeight);
    });
    await page.waitForTimeout(2_000);
    await expect(page.getByTestId("pwa-install-bar")).toHaveCount(0);
  });

  test("a visible bar hides when navigating to login", async ({ page }) => {
    /* This test navigates through the header's menu drawer, and that opener is
       the mobile one - it is not rendered at Playwright's default Desktop Chrome
       width. Without a viewport set, the click waited out the whole 90s budget
       and the test died before reaching the assertion it exists for, which is
       that the bar goes away on an SPA navigation to login. It was never
       running that assertion. A phone width is the state it was written for. */
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/", { waitUntil: "networkidle" });
    await page.waitForTimeout(1200);
    await dispatchAutoInstallPrompt(page);
    await expect(page.getByTestId("pwa-install-bar")).toBeVisible();
    // Client-side (SPA) navigation keeps the PWA component mounted, so this
    // exercises the hide-on-auth-route effect rather than a fresh page load.
    // The header's menu opener is a <summary aria-label="Menu"> inside
    // details.header-menu-disclosure, not a <button>. Playwright does not expose
    // a summary as role=button, so getByRole("button", {name:/Menu/}) matched
    // nothing at any width and this click waited out the whole test budget. The
    // control was in the DOM and clickable the entire time.
    await page.locator('summary[aria-label="Menu"], summary[aria-label="మెనూ"]').first().click();
    await page.getByRole("link", { name: /లాగిన్|Log in|Login/ }).first().click();
    await page.waitForURL("**/login**");
    await expect(page.getByTestId("pwa-install-bar")).toHaveCount(0);
  });

  test("manual install event still opens the bar", async ({ page }) => {
    await page.goto("/", { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(1500);
    await page.evaluate(() => {
      window.dispatchEvent(new Event("tsap:install-show"));
    });
    await expect(page.getByTestId("pwa-install-bar")).toBeVisible();
  });
});
