import { test, expect } from './fixtures/api-stub-guard';
import fs from "node:fs";
import path from "node:path";
import { localeHref } from "./locale-href";
import {
  CONTROL_SESSION_COOKIE,
  SYNTHETIC_CONTROL_SESSION,
  grantControlSession,
} from "./fixtures/control-session";

/**
 * Proof that the server-side control gate still works, next to the isolated
 * fixture that lets the dashboard specs reach their pages.
 *
 * The positive case is the control for the fixture: if it ever passes without
 * grantControlSession(), the fixture has become a way to bypass the gate and
 * these tests are the alarm. The negative cases are the reason the fixture is
 * allowed to exist at all: a signed-out visitor and a forged cookie must still
 * be refused, in both languages.
 */

const GATED = ["/control", "/owner", "/growth", "/admin/photos"] as const;

for (const lang of ["en", "te"] as const) {
  test(`signed out ${lang}: /control still redirects to the login form`, async ({ page }) => {
    await page.goto(localeHref("/control", lang));
    await expect(page).toHaveURL(new RegExp(`${lang === "en" ? "/en" : ""}/control/login$`));
    // The gate redirects to the unprefixed /control/login, so the form may be in
    // either language; what matters is that it is the login form and not a console.
    await expect(page.getByLabel(/^(Username|యూజర్‌నేమ్)$/)).toBeVisible();
    await expect(page.getByRole("heading", { name: "Private operations" })).toHaveCount(0);
  });

  for (const route of GATED.filter((r) => r !== "/control")) {
    test(`signed out ${lang}: ${route} still redirects to the login form, not the dashboard`, async ({ page }) => {
      // The gate redirects a visitor with no credential at all to the sign-in
      // form (lib/control-page.ts and src/proxy.ts say why: a visitor who has
      // never signed in is being asked to sign in, not told the page does not
      // exist). The 404 is reserved for a credential the verifier rejects, and
      // the forged-cookie test below covers that path.
      await page.goto(localeHref(route, lang));
      await expect(page).toHaveURL(/\/control\/login$/);
      await expect(page.getByRole("heading", { name: "Private operations" })).toHaveCount(0);
    });
  }

  test(`forged ${lang}: a session value the verifier rejects is not a session`, async ({ page }) => {
    await page.context().addCookies([
      { name: CONTROL_SESSION_COOKIE, value: "forged-session-not-accepted", domain: "127.0.0.1", path: "/" },
    ]);
    await page.goto(localeHref("/control", lang));
    await expect(page).toHaveURL(new RegExp(`${lang === "en" ? "/en" : ""}/control/login$`));
    const owner = await page.goto(localeHref("/owner", lang));
    expect(owner?.status(), "a rejected session must not open /owner").toBe(404);
  });

  test(`synthetic ${lang}: the fixture session opens the dashboard for the right reason`, async ({ page }) => {
    await grantControlSession(page);
    await page.goto(localeHref("/control", lang));
    await expect(page).toHaveURL(/\/control$/);
    await expect(page.getByRole("heading", { name: "Private operations" })).toBeVisible();
    await expect(page.getByLabel(lang === "te" ? "యూజర్‌నేమ్" : "Username", { exact: true })).toHaveCount(0);
  });
}

test("the production build contains no trace of the test fixture", async () => {
  // Runs in the browser job, where `npm run build` always precedes the suite.
  const buildId = path.join(process.cwd(), ".next", "BUILD_ID");
  test.skip(!fs.existsSync(buildId), "no production build in this checkout; CI builds before this suite");

  const offenders: string[] = [];
  const walk = (dir: string) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.isFile() && fs.statSync(full).size < 8_000_000) {
        const text = fs.readFileSync(full, "latin1");
        if (text.includes(SYNTHETIC_CONTROL_SESSION) || text.includes("control-test-verifier")) offenders.push(full);
      }
    }
  };
  walk(path.join(process.cwd(), ".next"));
  expect(offenders, "the test-only session fixture must never reach a production build").toEqual([]);
});
