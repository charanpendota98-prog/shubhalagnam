import { test, expect } from "@playwright/test";
import { localeHref } from "./locale-href";

/**
 * The absent-cookie case, which the gate suite cannot see.
 *
 * control-session-gate.spec.ts proves a forged session is refused and a valid
 * session opens the console. It does not prove that a request carrying NO
 * control cookie is refused: with `if (!session) return false;` changed to
 * `return true` (a fail-open gate, i.e. a full bypass), all twelve of its tests
 * still pass, because the console's own client code redirects to the login form
 * once its API call is refused. The page ends up on the login form either way.
 *
 * The observable that separates the two is the STATUS the server answers with
 * before any client code runs. A closed gate answers a redirect; a fail-open
 * gate answers 200 and lets the console render first.
 */
for (const route of ["/control", "/owner", "/growth"]) {
  test(`no control cookie: the server refuses ${route} itself, before any client code runs`, async ({ page }) => {
    const response = await page.request.get(localeHref(route, "en"), { maxRedirects: 0 });
    const status = response.status();
    expect(status, `${route} answered ${status}; a request with no credential must be redirected by the server, not served`).toBeGreaterThanOrEqual(300);
    expect(status, `${route} answered ${status}; a request with no credential must not be served`).toBeLessThan(400);
  });
}

test("no control cookie: the login form is what the visitor lands on", async ({ page }) => {
  await page.goto(localeHref("/control", "en"));
  await expect(page.getByLabel(/^(Username|యూజర్‌నేమ్)$/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "Private operations" })).toHaveCount(0);
});
