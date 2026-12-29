import { test, expect } from "@playwright/test";

/**
 * The help launcher must be in the bytes, not assembled after hydration.
 *
 * Until 2026-12-24 the launcher was gated twice: the slot was server-rendered and the button
 * inside it waited for `/api/support-bot/config`, whose fetch was itself issued from an effect
 * that only runs once React has hydrated. Measured on live 7c789abd at 390x844 DPR2 on
 * 1.6 Mbps / 150 ms / 4x CPU, cold: the config request was issued at 3,035-3,790 ms on /help,
 * 4,816-5,138 on /matches and 6,200-6,375 on the home page, and the button appeared 500-900 ms
 * after that. Holding every script back 1,500 ms moved the request a second later, which is what
 * showed the fetch is hydration-gated rather than slow: the endpoint answered in 227-310 ms in
 * eight consecutive runs and in 3 ms of server time on ten direct requests.
 *
 * So the property this spec protects is not "the button arrives soon" but "the button never had to
 * wait": its markup is in the served HTML of every route, in both locales, before any JavaScript
 * runs. The browser checks below only confirm that the thing in the bytes is the thing that opens.
 *
 * The one case where absence is correct is kept as its own test: when the config explicitly says
 * the bot is off, the launcher must not render.
 */

const CONFIG_ON = JSON.stringify({
  success: true,
  enabled: true,
  support_email: "",
  chips: ["register", "plans", "referral", "safety", "human"],
});

const CONFIG_OFF = JSON.stringify({ success: true, enabled: false, support_email: "", chips: [] });

/** The launcher, as the served HTML must carry it: a real button inside the site header.
 *  It used to be read out of the reserved slot below the footer, which the fix empties; a
 *  locator aimed there matched nothing and made the "off" test pass vacuously. */
const LAUNCHER = 'header button[aria-label="హెల్ప్ chat తెరవండి"], header button[aria-label="Open help chat"]';

/** Its label in either locale. The site serves Telugu at / and English at /en. */
const LAUNCHER_LABEL = /(Open help chat|హెల్ప్ chat తెరవండి)/;

/** The panel, located by the thing that only exists when it is open.
 *
 * `div[data-support-bot]` is on BOTH states: SupportBot.tsx renders the closed state's
 * in-flow slot div with `data-support-bot-slot` AND `data-support-bot`, visible, and the
 * open state's overlay carries the same attribute. So asserting that attribute is visible
 * is satisfied whether the panel opened or not, and it was green on a property it never
 * tested. The dialog inside the overlay is the part that only exists when it opened, so
 * the panel is located by role and accessible name, the pattern the /help spec uses. */
const PANEL_NAME = /^(Help chat|హెల్ప్ chat)$/;

/** A home route and a help route, in both locales. */
const ROUTES = ["/", "/help", "/en", "/en/help"] as const;

test.describe("the launcher is in the served HTML", () => {
  for (const path of ROUTES) {
    test(`${path} carries the launcher button in its bytes`, async ({ request }) => {
      const response = await request.get(path, { headers: { "cache-control": "no-cache" } });
      expect(response.ok(), `${path} did not answer 200`).toBeTruthy();
      const html = await response.text();

      expect(html, `${path} has no support-bot slot`).toContain("data-support-bot-slot");

      // Placement, not just presence: the launcher is a descendant of <header>, and the slot
      // that sits after </footer> carries no button. Presence alone passes just as well if the
      // launcher renders past the end of the page again, which is where it was before the fix.
      const headerAt = html.indexOf("<header");
      const headerEnd = headerAt === -1 ? -1 : html.indexOf("</header>", headerAt);
      const headerHtml = headerAt !== -1 && headerEnd > headerAt ? html.slice(headerAt, headerEnd) : "";
      expect(headerHtml, `${path} served no <header> element`).not.toBe("");
      const inHeader = (headerHtml.match(/<button[^>]*aria-label="[^"]*"[^>]*>/g) ?? []).filter((tag) =>
        LAUNCHER_LABEL.test(tag),
      );
      expect(
        inHeader.length,
        `${path} served ${inHeader.length} launcher buttons inside <header>, expected exactly 1`,
      ).toBe(1);

      const slotAt = html.indexOf("data-support-bot-slot");
      const slotEnd = slotAt === -1 ? -1 : html.indexOf("</div>", slotAt);
      const slotHtml = slotAt !== -1 && slotEnd > slotAt ? html.slice(slotAt, slotEnd) : "";
      expect(slotHtml, `${path}: the post-footer slot must not carry a launcher`).not.toMatch(/<button/);

      const buttons = html.match(/<button[^>]*aria-label="[^"]*"[^>]*>/g) ?? [];
      const launchers = buttons.filter((tag) => LAUNCHER_LABEL.test(tag));
      expect(
        launchers.length,
        `${path} served ${launchers.length} launcher buttons, expected exactly 1`,
      ).toBe(1);
      expect(launchers[0]).toMatch(LAUNCHER_LABEL);
    });
  }

  test("with JavaScript disabled the launcher is still on the page", async ({ browser }) => {
    const context = await browser.newContext({ javaScriptEnabled: false });
    const page = await context.newPage();
    await page.goto("/help");
    const launcher = page.locator(LAUNCHER).first();
    await expect(launcher, "the launcher is not visible without JavaScript").toBeVisible();
    await context.close();
  });
});

test.describe("what the browser does with it", () => {
  test("after hydration the launcher opens the help panel", async ({ page }) => {
    await page.route("**/api/support-bot/config", (route) =>
      route.fulfill({ status: 200, contentType: "application/json", body: CONFIG_ON }),
    );
    await page.goto("/help");

    const launcher = page.locator(LAUNCHER).first();
    await expect(launcher).toBeVisible({ timeout: 10_000 });

    // Absence before the click is half the check: it is what makes this test unable to
    // pass on the closed state's slot, which is on the page from first paint.
    const panel = page.getByRole("dialog", { name: PANEL_NAME });
    await expect(panel, "the help panel was already open before the launcher was clicked").toHaveCount(0);

    await launcher.click();
    await expect(panel, "the panel did not open").toBeVisible({ timeout: 10_000 });
  });

  test("when the config says the bot is off, no launcher renders", async ({ page }) => {
    await page.route("**/api/support-bot/config", (route) =>
      route.fulfill({ status: 200, contentType: "application/json", body: CONFIG_OFF }),
    );
    await page.goto("/help");

    await page.waitForResponse((response) => /\/api\/support-bot\/config/.test(response.url()), {
      timeout: 15_000,
    });
    await expect(page.locator(LAUNCHER), "the launcher stayed after the config said off").toHaveCount(0);
  });
});
