import {localeHref} from "./locale-href";
import { test, expect } from "./fixtures/api-watch";
import AxeBuilder from "@axe-core/playwright";

/**
 * Accessibility checks that need a real browser.
 *
 * Static checks (missing alt, button type, tab order hazards) live in
 * scripts/a11y-static.test.mjs and run without a browser. This file covers what
 * only a rendered page can answer: axe's WCAG 2.0/2.1 A + AA rule set and
 * whether keyboard focus is actually visible.
 *
 * Only `serious` and `critical` violations fail the run; moderate/minor
 * findings are printed so they can be triaged without blocking the gate.
 */

/**
 * THE API IS STUBBED, NOT DECLARED DEGRADED.
 *
 * An accessibility test's subject is the page a member is served. This gate runs with no
 * backend, so before this every one of these pages was built from refused /api calls - the
 * axe result described the failure state, and the fixture's own report said so: "/ answered
 * 12 of its own /api calls with a 500". Testing that page is a real thing to do, but it is a
 * different thing, and leaving it as the default would mean nobody ever noticed when the
 * page a member actually gets broke.
 *
 * So each route gets fixed data. `degradedBackend` is deliberately NOT used here: it is for
 * a test that INTENDS to exercise degraded behaviour, not a way to quiet a spec that is
 * running without a backend. The degraded page, if it is worth covering, gets its own test
 * that declares the paths it wants broken and asserts on what the page does about them.
 */
const vendorRow = (id: string) => ({
  id,
  business_name: `Fictional vendor ${id}`,
  category: "photography",
  category_te: "ఫోటోగ్రఫీ",
  category_en: "Photography",
  icon: "camera",
  city: "Hyderabad",
  district: "Hyderabad",
  service_areas: "Hyderabad",
  price_range: "₹10,000+",
  about: "Fictional vendor.",
  experience_years: "5",
  listing_details_reviewed: true,
  package: "standard",
  whatsapp_link: "",
  call_link: "",
});

/** Fixed answers for the endpoints these six routes call. Nothing here is a live read. */
function stubFor(path: string): unknown {
  if (path === "/api/vendors") return { success: true, vendors: [vendorRow("A"), vendorRow("B")] };
  if (path === "/api/vendors/packages") return { success: true, packages: [] };
  if (path === "/api/search") return { success: true, results: [], total: 0, count: 0, offset: 0, limit: 24 };
  if (path === "/api/auth/verify") return { success: true, authenticated: false };
  if (path === "/api/auth/capabilities") return { success: true, capabilities: {} };
  if (path === "/api/support-bot/config") return { success: true, enabled: false };
  if (path === "/api/pay/config") return { success: true, enabled: false };
  if (path === "/api/ads") return { success: true, ads: [] };
  if (path === "/api/spotlight/active") return { success: true, profiles: [] };
  if (path === "/api/daily-matches") return { success: true, matches: [] };
  if (path === "/api/showcase") return { success: true, rows: [] };
  if (path.startsWith("/api/stories")) return { success: true, stories: [], total: 0 };
  if (path === "/api/home/teasers") return { success: true, teasers: [], total_approved: 0 };
  if (path === "/api/public/window") return { success: true, profiles: [] };
  if (path === "/api/safety/tips") return { success: true, tips: [] };
  if (path === "/api/meta/home-stats") return { success: true, stats: {}, total: 0 };
  // An endpoint nobody listed above still answers rather than refusing: an empty, well-formed
  // body is the zero state a member can be shown, a 500 is not.
  return { success: true, vendors: [], packages: [], profiles: [], rows: [], results: [], items: [], total: 0 };
}

test.beforeEach(async ({ page }) => {
  await page.route("**/api/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(stubFor(path)) });
  });
});

const ROUTES = ["/", "/pricing", "/safety", "/register", "/login", "/matches"];

for (const route of ROUTES) {
  test(`${route} has no serious or critical axe violations`, async ({ page }) => {
    await page.goto(route, { waitUntil: "load" });
    await page.waitForTimeout(600);

    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();

    const blocking = results.violations.filter(
      (violation) => violation.impact === "serious" || violation.impact === "critical",
    );
    const summary = blocking.map((violation) => ({
      id: violation.id,
      impact: violation.impact,
      nodes: violation.nodes.length,
      targets: violation.nodes.map((node) => node.target),
      html: violation.nodes.map((node) => node.html.slice(0, 600)),
      help: violation.help,
    }));
    expect(summary, `axe violations on ${route}: ${JSON.stringify(summary, null, 2)}`).toEqual([]);

    const advisory = results.violations.filter(
      (violation) => violation.impact !== "serious" && violation.impact !== "critical",
    );
    if (advisory.length > 0) {
      console.log(
        `advisory (${route}): ${advisory
          .map((violation) => `${violation.id}[${violation.impact ?? "unknown"}]`)
          .join(", ")}`,
      );
    }
  });
}

test("keyboard focus is visible on the homepage", async ({ page }) => {
  await page.goto("/", { waitUntil: "load" });
  await page.waitForTimeout(400);

  let checked = 0;
  for (let step = 0; step < 12; step += 1) {
    await page.keyboard.press("Tab");
    const state = await page.evaluate(() => {
      const active = document.activeElement as HTMLElement | null;
      if (!active || active === document.body) return null;
      const style = getComputedStyle(active);
      const rect = active.getBoundingClientRect();
      return {
        tag: active.tagName,
        outlineWidth: parseFloat(style.outlineWidth) || 0,
        outlineStyle: style.outlineStyle,
        boxShadow: style.boxShadow,
        width: rect.width,
        height: rect.height,
      };
    });
    if (!state || state.width === 0 || state.height === 0) continue;
    checked += 1;
    const hasOutline = state.outlineWidth > 0 && state.outlineStyle !== "none";
    const hasRing = state.boxShadow !== "none";
    expect(
      hasOutline || hasRing,
      `Focused <${state.tag}> has no visible focus indicator (outline ${state.outlineWidth}px/${state.outlineStyle}, shadow ${state.boxShadow})`,
    ).toBeTruthy();
  }

  expect(checked, "Expected to inspect at least a few focusable elements").toBeGreaterThan(2);
});

for (const lang of ["en", "te"]) {
  test(`mobile match share name contains its visible label ${lang}`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.addInitScript((language) => localStorage.setItem("tsap_lang", language), lang);
    await page.route("**/api/search?*", (route) => route.fulfill({ json: {
      success: true, total: 1, next_offset: null,
      results: [{ tsap_id: "SYN-A11Y", full_name: "Fictional accessibility profile", gender: "Bride", age: 28, caste: "Kapu", district: "Hyderabad", state: "TS", photo_private: true, photo_url: "" }],
    } }));
    await page.goto(localeHref("/matches",lang));
    const share = page.getByRole("button", { name: lang === "te" ? "వాట్సాప్‌లో పంచుకోండి, సంబంధం వివరాలు" : "Share on WhatsApp, profile details", exact: true });
    await expect(share).toBeVisible();
    const visible = (await share.innerText()).replace("💬", "").trim();
    expect(await share.getAttribute("aria-label")).toContain(visible);
    const results = await new AxeBuilder({ page }).withRules(["label-content-name-mismatch"]).analyze();
    expect(results.violations).toEqual([]);
  });
}
