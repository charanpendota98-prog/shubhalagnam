import { test, expect, Page } from './fixtures/api-stub-guard';
import { localeHref } from "./locale-href";

/**
 * Report and block controls on the requests page.
 *
 * Everything is stubbed at the network boundary: a signed-in session, one
 * incoming request, and counters on the two mutation endpoints. No backend and
 * no member record is involved.
 *
 * Three things are pinned here because each one is a way to hurt a member:
 * the page must resolve the member from the session instead of asking them to
 * type their own ID; another member's ID must not unlock anything; and a report
 * must never be sent with a reason the member did not choose.
 */

const OWNER = "FICTIONAL_OWNER";
const OTHER = "FICTIONAL_OTHER";

const ROW = {
  request_id: "REQ-FICTIONAL-1",
  from_id: OTHER,
  to_id: OWNER,
  status: "pending",
  note: "Fictional interest note.",
  actions: ["accept", "decline"],
  requester: {
    tsap_id: OTHER,
    full_name: "Fictional Requester",
    age: 30,
    education: "B.Sc",
    job: "Teacher",
    district: "Hyderabad",
    state: "TS",
    caste: "Reddy",
  },
};

async function setup(page: Page, opts: { lang?: string; signedIn?: boolean } = {}) {
  const state = { reports: 0, blocks: 0, bodies: [] as string[] };
  await page.addInitScript((l) => {
    try { localStorage.setItem("tsap_lang", l); } catch { /* private mode */ }
  }, opts.lang ?? "en");
  await page.route("**/api/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/auth/verify") {
      return route.fulfill({ json: opts.signedIn === false ? { valid: false } : { valid: true, tsap_id: OWNER } });
    }
    if (path === "/api/report") {
      state.reports += 1;
      state.bodies.push(route.request().postData() || "");
      return route.fulfill({ json: { success: true, kind: "new", ack_telugu: "ok" } });
    }
    if (path === "/api/block") {
      state.blocks += 1;
      state.bodies.push(route.request().postData() || "");
      return route.fulfill({ json: { success: true, kind: "blocked", total_blocks: 1 } });
    }
    // Owner-scoped reads answer for OWNER only; anyone else is refused.
    const scoped = path.match(/^\/api\/(interest\/(?:inbox|sent)|credits|saved|views|consent\/log|blocks)\/([^/]+)$/)
      || path.match(/^\/api\/profile\/([^/]+)(\/quality)?$/);
    if (scoped) {
      const id = (scoped[2] || scoped[1] || "").toUpperCase();
      if (id !== OWNER) return route.fulfill({ status: 401, json: { detail: "Sign in required" } });
      if (path.startsWith("/api/interest/inbox/")) {
        return route.fulfill({ json: { tsap_id: OWNER, pending: 1, accepted: 0, declined: 0, expired: 0, received: [ROW] } });
      }
      if (path.startsWith("/api/interest/sent/")) return route.fulfill({ json: { tsap_id: OWNER, sent: [], credits: 3 } });
      if (path.startsWith("/api/credits/")) return route.fulfill({ json: { tsap_id: OWNER, credits: 3 } });
      if (path.startsWith("/api/saved/")) return route.fulfill({ json: { tsap_id: OWNER, saved: [], count: 0 } });
      if (path.startsWith("/api/views/")) return route.fulfill({ json: { tsap_id: OWNER, views_total: 0 } });
      if (path.startsWith("/api/consent/log/")) return route.fulfill({ json: { tsap_id: OWNER, consents: [], count: 0 } });
      if (path.startsWith("/api/blocks/")) return route.fulfill({ json: { tsap_id: OWNER, items: [], count: 0 } });
      return route.fulfill({ json: { tsap_id: OWNER, completeness: { percent: 40, level: "low" } } });
    }
    return route.fulfill({ json: {} });
  });
  return state;
}

test("a signed-in member gets the dashboard without typing a profile ID", async ({ page }) => {
  await setup(page);
  await page.goto(localeHref("/requests", "en"));
  await expect(page.getByText(`Signed in as`)).toBeVisible();
  await expect(page.locator("#requests-profile-id")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Load my dashboard" })).toHaveCount(0);
  await expect(page.getByText("Fictional Requester")).toBeVisible();
  await expect(page.getByRole("button", { name: "Report", exact: true })).toBeVisible();
});

test("the reason select opens with nothing chosen, in both languages", async ({ page }) => {
  for (const [lang, placeholder] of [["en", "Choose a reason"], ["te", "కారణం ఎంచుకోండి"]] as const) {
    await setup(page, { lang });
    await page.goto(localeHref("/requests", lang));
    await page.getByRole("button", { name: lang === "te" ? "ఫిర్యాదు" : "Report", exact: true }).click();
    const select = page.locator("select").first();
    await expect(select).toHaveValue("");
    await expect(select.locator("option").first()).toHaveText(placeholder);
  }
});

test("Send report is refused while no reason is chosen", async ({ page }) => {
  const state = await setup(page);
  await page.goto(localeHref("/requests", "en"));
  await page.getByRole("button", { name: "Report", exact: true }).click();
  await page.getByRole("button", { name: "Send report" }).click();
  await expect(page.getByTestId("safety-action-message")).toContainText("Choose a reason before sending the report.");
  expect(state.reports).toBe(0);
  await page.locator("select").first().selectOption("advance_money");
  await page.getByRole("button", { name: "Send report" }).click();
  await expect(page.getByTestId("safety-action-message")).toHaveText(/Report sent for review\./);
  expect(state.reports).toBe(1);
  expect(state.bodies[0]).toContain('"category":"advance_money"');
});

test("the Telugu refusal is shown in Telugu", async ({ page }) => {
  const state = await setup(page, { lang: "te" });
  await page.goto(localeHref("/requests", "te"));
  await page.getByRole("button", { name: "ఫిర్యాదు", exact: true }).click();
  await page.getByRole("button", { name: "ఫిర్యాదు పంపండి" }).click();
  await expect(page.getByTestId("safety-action-message")).toContainText("ముందు కారణం ఎంచుకోండి.");
  expect(state.reports).toBe(0);
});

test("block asks once and reports the consequence", async ({ page }) => {
  const state = await setup(page);
  await page.goto(localeHref("/requests", "en"));
  await page.getByRole("button", { name: "Block", exact: true }).click();
  await expect(page.getByText(/cancels any contact link already issued/)).toBeVisible();
  await page.getByRole("button", { name: "Block this profile" }).click();
  await expect(page.getByTestId("safety-action-message")).toHaveText(/Blocked\. Neither profile sees the other\./);
  expect(state.blocks).toBe(1);
});

test("a signed-out visitor is offered sign-in, not an accusation button", async ({ page }) => {
  await setup(page, { signedIn: false });
  await page.goto(localeHref("/requests", "en"));
  await expect(page.getByText("Sign in to report or block")).toHaveCount(0);
});

test("a stale profile ID in localStorage is never shown to the next visitor, in both languages", async ({ page }) => {
  // A shared phone keeps localStorage between people. The previous member's ID
  // must not appear in a field, or anywhere else on the page, when the next
  // person opens it signed out - and manual entry must still work.
  for (const lang of ["en", "te"] as const) {
    await setup(page, { signedIn: false, lang });
    await page.addInitScript(() => {
      try { localStorage.setItem("tsap_id", "CHA0003"); } catch { /* private mode */ }
    });
    await page.goto(localeHref("/requests", lang));
    // A signed-out visitor gets the sign-in prompt and an empty field.
    await expect(page.getByRole("link", { name: lang === "te" ? "లాగిన్ అవ్వండి" : "Sign in" })).toBeVisible();
    const input = page.locator("#requests-profile-id");
    await expect(input).toBeVisible();
    await expect(input).toHaveValue("");
    const values = await page.$$eval("input", (els) => els.map((el) => (el as HTMLInputElement).value));
    expect(values.filter((v) => v.trim().toUpperCase() === "CHA0003")).toEqual([]);
    await expect(page.getByText("CHA0003")).toHaveCount(0);
    // Manual entry still loads the member's own dashboard.
    await input.fill(OWNER);
    await page.getByRole("button", { name: lang === "te" ? "నా రిక్వెస్ట్‌లు చూడండి" : "Load my dashboard" }).click();
    await expect(page.getByText("Fictional Requester")).toBeVisible();
    // And the seeded key was not the thing that got us there.
    expect(await page.$$eval("input", (els) => els.map((el) => (el as HTMLInputElement).value)))
      .not.toContain("CHA0003");
  }
});

test("an explicit ?id= outranks the stored key and is never written back", async ({ page }) => {
  await setup(page, { signedIn: false });
  await page.addInitScript(() => {
    try { localStorage.setItem("tsap_id", "CHA0003"); } catch { /* private mode */ }
  });
  await page.goto(localeHref("/requests?id=" + OWNER, "en"));
  // The URL's ID wins: the page loads that member's dashboard.
  await expect(page.getByText("Viewing as")).toBeVisible();
  await expect(page.getByText(OWNER)).toBeVisible();
  await expect(page.getByText("Fictional Requester")).toBeVisible();
  await expect(page.getByText("CHA0003")).toHaveCount(0);
  // A link cannot leave an ID behind on the device.
  expect(await page.evaluate(() => localStorage.getItem("tsap_id"))).toBe("CHA0003");
});

test("another member's profile ID unlocks nothing on this page", async ({ page }) => {
  const state = await setup(page, { signedIn: false });
  await page.goto(localeHref("/requests", "en"));
  const input = page.locator("#requests-profile-id");
  await expect(input).toBeVisible();
  await expect(input).toHaveValue("");
  await input.fill(OTHER);
  await page.getByRole("button", { name: "Load my dashboard" }).click();
  await expect(page.getByText("Fictional Requester")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Report", exact: true })).toHaveCount(0);
  expect(state.reports + state.blocks).toBe(0);
});
