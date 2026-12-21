import { localeHref } from "./locale-href";
import { test, expect, type Page } from "@playwright/test";

/**
 * /me, family one of the announce-loaded work: the account hub panels.
 * -------------------------------------------------------------------
 * Both of these announced a load inside the conditional that unmounted with the
 * spinner, so a screen reader user heard the start and never the end. Each now
 * owns a persistent region (data-testid status-*) that carries both ends, and
 * the loaded message says what arrived rather than the word "loaded".
 *
 * Measured in the browser: the region's text before and after the read, with
 * the read held open so the loading state is observable.
 */

const OWNER = "TEST-ANNOUNCE-ME";
type Lang = "en" | "te";

function briefing(n: number) {
  return {
    success: true,
    tsap_id: OWNER,
    summary_en: "Two profiles to look at.",
    summary_telugu: "చూడాల్సిన రెండు ప్రొఫైళ్లు.",
    matches: Array.from({ length: n }, (_, i) => ({
      tsap_id: `CHECK-MEMBER-${i}`,
      is_new: i === 0,
      observations: [],
      profile: { full_name: `Fictional member ${i}`, age: 28 },
    })),
    mutual: { interests_received: 0, profile_views: 0 },
    nudge: { percent: 40 },
    tips: [],
  };
}

async function openMe(page: Page, lang: Lang) {
  await page.setViewportSize({ width: 390, height: 940 });
  await page.addInitScript(({ owner, l }: { owner: string; l: string }) => {
    localStorage.setItem("tsap_id", owner);
    localStorage.setItem("tsap_lang", l);
  }, { owner: OWNER, l: lang });
}

function gate() {
  let release!: () => void;
  const opened = new Promise<void>((resolve) => { release = resolve; });
  return { opened, release: () => release() };
}

for (const lang of ["en", "te"] as Lang[]) {
  test(`match briefing announces loading and what loaded ${lang}`, async ({ page }) => {
    await openMe(page, lang);
    const hold = gate();
    let released = false;
    await page.route("**/api/**", async (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: OWNER } });
      if (path.startsWith("/api/assistant/briefing/")) {
        if (!released) await hold.opened;
        return route.fulfill({ json: briefing(2) });
      }
      return route.fulfill({ json: { success: true, items: [], rows: [], packs: [], entries: [] } });
    });

    await page.goto(localeHref("/me", lang));
    const region = page.getByTestId("status-match-briefing");
    await expect(region).toHaveText(lang === "en" ? "Loading match suggestions." : "సంబంధ సజెషన్‌లు లోడ్ అవుతున్నాయి.");
    await expect(region).toHaveAttribute("data-state", "loading");
    // The skeleton must not be a second live region saying the same thing.
    await expect(page.locator('[aria-busy="true"][role="status"]')).toHaveCount(0);

    released = true;
    hold.release();
    await expect(region).toHaveText(lang === "en" ? "Suggestions loaded: 2." : `సజెషన్‌లు లోడ్ అయ్యాయి: ${2}.`);
    await expect(region).toHaveAttribute("data-state", "ready");
  });

  test(`account email panel announces loading and what loaded ${lang}`, async ({ page }) => {
    await openMe(page, lang);
    const hold = gate();
    let released = false;
    await page.route("**/api/**", async (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: OWNER } });
      if (path === `/api/profile/${OWNER}`) {
        if (!released) await hold.opened;
        return route.fulfill({ json: { success: true, profile: { tsap_id: OWNER, email: "fictional@example.com", email_verified: true } } });
      }
      return route.fulfill({ json: { success: true, items: [], rows: [], packs: [], entries: [] } });
    });

    await page.goto(localeHref("/me", lang));
    await page.getByRole("button", { name: lang === "en" ? "Privacy & Export" : "గోప్యత & డేటా ఎక్స్‌పోర్ట్" }).click();
    const region = page.getByTestId("status-account-email");
    await expect(region).toHaveText(lang === "en" ? "Loading your email details…" : "ఈమెయిల్ వివరాలు లోడ్ అవుతున్నాయి…");
    await expect(region).toHaveAttribute("data-state", "loading");

    released = true;
    hold.release();
    await expect(region).toHaveText(lang === "en" ? "Email details loaded: verified." : "ఈమెయిల్ వివరాలు లోడ్ అయ్యాయి: ధృవీకరించబడింది.");
    await expect(region).toHaveAttribute("data-state", "ready");
  });
}

/* ------------------------------------------------ /me: support tickets tab */

const ticketPayload = {
  success: true,
  tickets: [
    { ticket_id: "TICKET-1", tsap_id: OWNER, subject: "Fictional ticket", status: "open", category: "account", messages: [] },
  ],
};

for (const lang of ["en", "te"] as Lang[]) {
  test(`support tickets announce loading and what loaded ${lang}`, async ({ page }) => {
    await openMe(page, lang);
    const hold = gate();
    let released = false;
    await page.route("**/api/**", async (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: OWNER } });
      if (path.startsWith("/api/support/tickets/")) {
        if (!released) await hold.opened;
        return route.fulfill({ json: ticketPayload });
      }
      return route.fulfill({ json: { success: true, items: [], rows: [], packs: [], entries: [], tickets: [] } });
    });

    await page.goto(localeHref("/me", lang));
    await page.locator(".account-secondary-nav summary").click();
    await page.getByRole("button", { name: lang === "en" ? "Support" : "సపోర్ట్ టికెట్లు" }).click();

    const region = page.getByTestId("status-support-tickets");
    await expect(region).toHaveText(lang === "en" ? "Loading your tickets…" : "మీ టికెట్లు లోడ్ అవుతున్నాయి…");
    await expect(region).toHaveAttribute("data-state", "loading");

    released = true;
    hold.release();
    await expect(region).toHaveText(lang === "en" ? "Tickets loaded: 1." : `టికెట్లు లోడ్ అయ్యాయి: ${1}.`);
    await expect(region).toHaveAttribute("data-state", "ready");
  });
}

/* ------------------------------------------------------- /me: boost packs */

for (const lang of ["en", "te"] as Lang[]) {
  test(`boost packs announce loading and what loaded ${lang}`, async ({ page }) => {
    await openMe(page, lang);
    const hold = gate();
    let released = false;
    await page.route("**/api/**", async (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: OWNER } });
      if (path === "/api/boost/packs") {
        if (!released) await hold.opened;
        return route.fulfill({ json: { packs: [{ code: "BOOST-7", label: "Fictional boost", days: 7, price: 99 }] } });
      }
      return route.fulfill({ json: { success: true, items: [], rows: [], entries: [], tickets: [] } });
    });

    await page.goto(localeHref("/me", lang));
    await page.locator(".account-secondary-nav summary").click();
    await page.getByRole("button", { name: lang === "en" ? "Boost" : "బూస్ట్" }).click();

    const region = page.getByTestId("status-boost-packs");
    await expect(region).toHaveText(lang === "en" ? "Loading packs…" : "ప్యాక్‌లను లోడ్ చేస్తున్నాం…");
    await expect(region).toHaveAttribute("data-state", "loading");

    released = true;
    hold.release();
    await expect(region).toHaveText(lang === "en" ? "Packs loaded: 1." : `ప్యాక్‌లు లోడ్ అయ్యాయి: ${1}.`);
    await expect(region).toHaveAttribute("data-state", "ready");
  });
}
