import { localeHref } from "./locale-href";
import { test, expect, type Page } from './fixtures/api-stub-guard';

/**
 * /matches: the page announces loading, and now also what loaded.
 * -----------------------------------------------------------------
 * Two reads on this page announced a load from a role="status" that unmounted
 * with the spinner, so a screen reader user heard the start and then silence on
 * a page that had already loaded:
 *
 *   • the saved-searches panel (matches/page-client), status-matches-saved-searches
 *   • FitMatchesPanel (flag-gated), status-fit-matches
 *
 * Each now owns ONE persistent region that is mounted before the read starts and
 * stays after it ends, and the loaded message says what arrived - a count from
 * the payload, or an explicit "there are none".
 *
 * The results list on the same page is NOT touched here: its h2 already carries
 * aria-live=polite and match-read-integrity.spec.ts already asserts both ends of
 * it ("Searching…" then "N matching profiles found").
 *
 * The properties asserted, because each one is a way this fix can be wrong while
 * looking right:
 *   • the region starts EMPTY, so the loading message is a change, not born text
 *   • the region is the SAME node before and after (data-probe survives)
 *   • it is polite, a status in the accessibility tree, and clipped - never
 *     display:none / visibility:hidden / aria-hidden
 *   • exactly one region carries the loading message (no double announce)
 *
 * NOT proved here: that a real screen reader (VoiceOver, TalkBack, NVDA) speaks
 * either message. That needs a device and a person listening.
 */

const OWNER = "TEST-ANNOUNCE-MATCHES";
type Lang = "en" | "te";

function gate() {
  let release!: () => void;
  const opened = new Promise<void>((resolve) => { release = resolve; });
  return { opened, release: () => release() };
}

/** Record every distinct text the region carries, from first paint. */
async function recordAnnouncements(page: Page, testId: string) {
  await page.addInitScript((id: string) => {
    const w = window as unknown as { __statusSeen?: string[] };
    w.__statusSeen = [];
    const start = () => {
      const observer = new MutationObserver(() => {
        const element = document.querySelector(`[data-testid="${id}"]`);
        if (!element) return;
        const text = (element.textContent || "").trim();
        const seen = w.__statusSeen!;
        if (seen[seen.length - 1] !== text) seen.push(text);
      });
      observer.observe(document.documentElement, { childList: true, subtree: true, characterData: true });
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
    else start();
  }, testId);
}

async function signIn(page: Page, lang: Lang, width = 390) {
  await page.setViewportSize({ width, height: 940 });
  await page.addInitScript(({ owner, l }: { owner: string; l: string }) => {
    localStorage.setItem("tsap_id", owner);
    localStorage.setItem("tsap_lang", l);
  }, { owner: OWNER, l: lang });
}

const savedSearch = (id: string, name: string) => ({
  tsap_id: OWNER, search_id: id, name, filters: { district: "Hyderabad" },
  new_matches: 0, sample: [], alert: false, created_at: "2026-12-01",
});

const savedSearchRows = {
  tsap_id: OWNER,
  count: 2,
  searches: [savedSearch("SEARCH-A", "Fictional search A"), savedSearch("SEARCH-B", "Fictional search B")],
};

async function expectLiveRegionShape(region: ReturnType<Page["getByTestId"]>) {
  await expect(region).toHaveCount(1);
  const shape = await region.evaluate((element) => {
    const style = getComputedStyle(element);
    return {
      role: element.getAttribute("role"),
      live: element.getAttribute("aria-live"),
      display: style.display,
      visibility: style.visibility,
      hiddenAncestor: element.closest('[aria-hidden="true"]') !== null,
      width: element.getBoundingClientRect().width,
    };
  });
  expect(shape.role, "the region must be a status region").toBe("status");
  expect(shape.live, "loading is not an emergency: polite, never assertive").toBe("polite");
  expect(shape.display, "display:none silences a live region completely").not.toBe("none");
  expect(shape.visibility, "visibility:hidden silences a live region completely").not.toBe("hidden");
  expect(shape.hiddenAncestor, "an aria-hidden ancestor silences a live region").toBe(false);
  expect(shape.width, "visually hidden by clipping keeps it in the accessibility tree").toBeLessThanOrEqual(2);
  expect(await region.ariaSnapshot()).toContain("status");
}

/* ------------------------------------------------ saved searches, /matches */

for (const lang of ["en", "te"] as Lang[]) {
  for (const empty of [false, true]) {
    test(`matches saved searches announce loading and what loaded ${lang}${empty ? " (empty)" : ""}`, async ({ page }) => {
      await signIn(page, lang);
      await recordAnnouncements(page, "status-matches-saved-searches");
      const hold = gate();
      let released = false;
      await page.route("**/api/**", async (route) => {
        const path = new URL(route.request().url()).pathname;
        if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: OWNER } });
        if (path === `/api/saved-searches/${OWNER}`) {
          if (!released) await hold.opened;
          return route.fulfill({ json: empty ? { tsap_id: OWNER, count: 0, searches: [] } : savedSearchRows });
        }
        return route.fulfill({ json: { success: true, categories: {}, saved: [], saved_ids: [] } });
      });

      const loading = lang === "en" ? "Loading your saved searches." : "మీ దాచుకున్న వెతుకుడులు లోడ్ అవుతున్నాయి.";
      const n = empty ? 0 : 2;
      const loaded = empty
        ? lang === "en" ? "Saved searches loaded. There are none yet." : "వెతుకుడులు లోడ్ అయ్యాయి. దాచుకున్న వెతుకుడులు ఇంకా లేవు."
        : lang === "en" ? `Saved searches loaded: ${n}.` : `వెతుకుడులు లోడ్ అయ్యాయి: ${n}.`;

      await page.goto(localeHref("/matches", lang));
      const region = page.getByTestId("status-matches-saved-searches");
      await expect(region).toHaveText(loading);
      await expect(region).toHaveAttribute("data-state", "loading");
      await expectLiveRegionShape(region);
      // One region, not two: the panel's old role="status" line must not repeat it.
      await expect(page.locator('[role="status"]').filter({ hasText: loading })).toHaveCount(1);
      // The loaded message must arrive in this same element.
      await region.evaluate((element) => element.setAttribute("data-probe", "same-node"));

      released = true;
      hold.release();
      await expect(region).toHaveText(loaded);
      await expect(region).not.toHaveText(loading);
      await expect(region).toHaveAttribute("data-state", "ready");
      expect(await region.getAttribute("data-probe"), "the region must not be remounted between the two messages").toBe("same-node");
      const seen = await page.evaluate(() => (window as unknown as { __statusSeen?: string[] }).__statusSeen || []);
      expect(seen[0], "the region starts empty, so its first message is announced as a change").toBe("");
      expect(seen, "the loading message must arrive as a change to a region that already existed").toContain(loading);
      expect(seen[seen.length - 1]).toBe(loaded);
      // And the count in the message is the count that actually arrived.
      await expect(page.getByRole("button", { name: new RegExp(`\\(${n}/20\\)`) })).toBeVisible();
    });
  }
}

/* ------------------------------------------- FitMatchesPanel, flag-gated */

/**
 * FitMatchesPanel renders only when the build sets
 * NEXT_PUBLIC_MATCH_FIT_UI_ENABLED=1, and nothing in the repo or the deploy sets
 * it. So this test SKIPS with that reason when the panel is absent instead of
 * pretending the fix is exercised: a green run here does not mean CI covers it.
 * Run it deliberately with the flag on to see the red/green.
 */
for (const lang of ["en", "te"] as Lang[]) {
  test(`fit matches panel announces loading and what loaded ${lang}`, async ({ page }) => {
    await signIn(page, lang);
    await recordAnnouncements(page, "status-fit-matches");
    const hold = gate();
    let released = false;
    await page.route("**/api/**", async (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: OWNER } });
      if (path.startsWith("/api/matches/partner-preferred")) {
        if (!released) await hold.opened;
        return route.fulfill({ json: { success: true, matches: [{ tsap_id: "CHECK-MEMBER-A", full_name: "Fictional fit A", age: 28 }] } });
      }
      return route.fulfill({ json: { success: true, categories: {}, saved: [], saved_ids: [], searches: [] } });
    });

    await page.goto(localeHref("/matches", lang));
    // Skip only when the PANEL is absent (flag off), never when the region is:
    // a panel that renders without its region is the defect this test exists for.
    const panel = page.getByRole("heading", { name: lang === "en" ? "By your preferences" : "మీ ప్రాధాన్యతల ప్రకారం" });
    await expect(panel).toHaveCount(1, { timeout: 8000 }).catch(() => {});
    if (await panel.count() === 0) {
      test.skip(true, "FitMatchesPanel is behind NEXT_PUBLIC_MATCH_FIT_UI_ENABLED=1 and the build has it off; run with the flag on to exercise this");
    }
    const region = page.getByTestId("status-fit-matches");

    const loading = lang === "en" ? "Loading your preference matches." : "మీ ప్రాధాన్యతల జాబితా లోడ్ అవుతోంది.";
    const loaded = lang === "en" ? "Preference matches loaded: 1." : `జాబితా లోడ్ అయింది: ${1}.`;

    await expect(region).toHaveText(loading);
    await expect(region).toHaveAttribute("data-state", "loading");
    await expectLiveRegionShape(region);
    await expect(page.locator('[role="status"]').filter({ hasText: loading })).toHaveCount(1);
    await region.evaluate((element) => element.setAttribute("data-probe", "same-node"));

    released = true;
    hold.release();
    await expect(region).toHaveText(loaded);
    await expect(region).toHaveAttribute("data-state", "ready");
    expect(await region.getAttribute("data-probe"), "the region must not be remounted between the two messages").toBe("same-node");
    const seen = await page.evaluate(() => (window as unknown as { __statusSeen?: string[] }).__statusSeen || []);
    expect(seen[0]).toBe("");
    expect(seen[seen.length - 1]).toBe(loaded);
    // The count in the message is the payload's count, not a constant: the
    // loaded text above is built from rows.length, and one row was served.
  });
}
