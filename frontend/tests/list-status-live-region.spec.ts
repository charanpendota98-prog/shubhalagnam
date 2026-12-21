import { localeHref } from "./locale-href";
import { test, expect, type Page } from "@playwright/test";

/**
 * A page that announces "loading" must also announce "loaded".
 * -------------------------------------------------------------
 * The skeleton announces that a list is loading, and it unmounts the moment the
 * data arrives. Removing a live region is not a change a screen reader reports,
 * so before this the member heard "loading" and then silence, on a page that had
 * already loaded.
 *
 * Each of the three list pages now owns one live region (data-testid
 * "list-status") that is mounted before the read starts and stays after it
 * ends, and it carries both messages. This spec asserts BOTH ends on every page
 * in both locales, so the half that exists today cannot pass as the whole: if
 * the loaded message disappears, the second half of each test fails.
 *
 * It also asserts the things that quietly break a live region:
 *   • the region exists once and does not repeat the skeleton's message,
 *   • it is visually hidden by clipping, not display:none / visibility:hidden
 *     (those take it out of the accessibility tree and silence it),
 *   • it is polite, not assertive,
 *   • it is the same element before and after (no remount),
 *   • it is a status in the accessibility tree, with the message as its text.
 *
 * What this does NOT prove: that a real screen reader (VoiceOver, TalkBack,
 * NVDA) actually speaks both messages. That needs a device and a person
 * listening; the ARIA snapshot below is the closest a browser can get.
 */

const OWNER = "TEST-LIST-STATUS";
type Lang = "en" | "te";

/** The page's own live region — one per list page. */
const liveRegion = (page: Page) => page.getByTestId("list-status");

/**
 * Record every distinct text the region carries, from the moment it appears.
 * This is how the spec proves "loading" was a change to a region that already
 * existed: a region born holding its text is usually not announced at all.
 */
async function recordAnnouncements(page: Page) {
  await page.addInitScript(() => {
    const w = window as unknown as { __listStatusSeen?: string[] };
    w.__listStatusSeen = [];
    const start = () => {
      const observer = new MutationObserver(() => {
        const element = document.querySelector('[data-testid="list-status"]');
        if (!element) return;
        const text = (element.textContent || "").trim();
        const seen = w.__listStatusSeen!;
        if (seen[seen.length - 1] !== text) seen.push(text);
      });
      observer.observe(document.documentElement, { childList: true, subtree: true, characterData: true });
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
    else start();
  });
}

async function signIn(page: Page, lang: Lang, width = 390) {
  await page.setViewportSize({ width, height: 940 });
  await page.addInitScript(({ owner, lang }: { owner: string; lang: string }) => {
    localStorage.setItem("tsap_id", owner);
    localStorage.setItem("tsap_lang", lang);
  }, { owner: OWNER, lang });
  await recordAnnouncements(page);
}

/** The region as a screen reader sees it, and the ways it can be silenced. */
async function expectAccessibleLiveRegion(page: Page, loading: string, loaded: string) {
  const region = liveRegion(page);
  await expect(region).toHaveCount(1);
  await expect(region).toHaveText(loading);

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

  // One region, not two: the skeleton must not repeat the same message.
  await expect(page.locator('[role="status"]').filter({ hasText: loading })).toHaveCount(1);
  await expect(page.locator('[aria-busy="true"][role="status"]')).toHaveCount(0);

  // The accessibility tree itself, not just the attribute.
  expect(await region.ariaSnapshot()).toContain("status");

  // Mark the node: the loaded message must arrive in this same element.
  await region.evaluate((element) => element.setAttribute("data-probe", "same-node"));

  return region;
}

async function expectLoadedInSameRegion(page: Page, region: ReturnType<typeof liveRegion>, loading: string, loaded: string) {
  await expect(region).toHaveText(loaded);
  await expect(region).not.toHaveText(loading);
  expect(await region.getAttribute("data-probe"), "the region must not be remounted between the two messages").toBe("same-node");
  const seen = await page.evaluate(() => (window as unknown as { __listStatusSeen?: string[] }).__listStatusSeen || []);
  expect(seen, "the loading message must arrive as a change to a region that already existed").toContain(loading);
  expect(seen[0], "the region starts empty, so its first message is announced as a change").toBe("");
  expect(seen[seen.length - 1]).toBe(loaded);
  expect(await liveRegion(page).ariaSnapshot()).toContain("status");
}

/** Hold the list read open until the test releases it, so loading is observable. */
function gate() {
  let release!: () => void;
  const opened = new Promise<void>((resolve) => { release = resolve; });
  return { opened, release: () => release() };
}

/* ---------------------------------------------------------------- shortlist */

const shortlistRows = {
  tsap_id: OWNER,
  count: 2,
  saved: [
    { saved_at: "2026-12-01", note: "", note_at: "", profile: { tsap_id: "CHECK-MEMBER-A", full_name: "Fictional member A", age: 28 } },
    { saved_at: "2026-12-02", note: "", note_at: "", profile: { tsap_id: "CHECK-MEMBER-B", full_name: "Fictional member B", age: 31 } },
  ],
};

for (const lang of ["en", "te"] as Lang[]) {
  for (const empty of [false, true]) {
    test(`shortlist announces loading and what loaded ${lang}${empty ? " (empty)" : ""}`, async ({ page }) => {
      await signIn(page, lang);
      const hold = gate();
      let released = false;
      await page.route("**/api/**", async (route) => {
        const path = new URL(route.request().url()).pathname;
        if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: OWNER } });
        if (path === `/api/saved/${OWNER}`) {
          if (!released) await hold.opened;
          return route.fulfill({ json: empty ? { tsap_id: OWNER, count: 0, saved: [] } : shortlistRows });
        }
        return route.fulfill({ json: { success: true } });
      });

      const loading = lang === "en" ? "Loading your shortlist." : "మీ షార్ట్‌లిస్ట్ లోడ్ అవుతోంది.";
      const n: number = empty ? 0 : 2;
      const loaded = empty
        ? lang === "en" ? "Shortlist loaded. It is empty." : "షార్ట్‌లిస్ట్ లోడ్ అయింది. ఇది ఖాళీగా ఉంది."
        : lang === "en"
          ? `Shortlist loaded. ${n} saved profile${n === 1 ? "" : "s"}.`
          : `షార్ట్‌లిస్ట్ లోడ్ అయింది. ${n} ప్రొఫైళ్లు ఉన్నాయి.`;

      await page.goto(localeHref("/shortlist", lang));
      const region = await expectAccessibleLiveRegion(page, loading, loaded);
      expect(await region.textContent()).not.toBe(loaded);

      released = true;
      hold.release();
      await expectLoadedInSameRegion(page, region, loading, loaded);
      // The loaded message is about what actually arrived.
      if (empty) {
        await expect(page.getByText(lang === "en" ? "Your shortlist is empty" : "షార్ట్‌లిస్ట్ ఖాళీగా ఉంది", { exact: true })).toBeVisible();
      } else {
        await expect(page.getByText("Fictional member A", { exact: true })).toBeVisible();
      }
    });
  }
}

/* ------------------------------------------------------------ saved searches */

const savedSearchRows = {
  tsap_id: OWNER,
  count: 2,
  searches: [
    { tsap_id: OWNER, search_id: "SEARCH-A", name: "Fictional search A", filters: { district: "Hyderabad" }, new_matches: 1, sample: [{ tsap_id: "CHECK-MEMBER-A", full_name: "Fictional member A" }], alert: false, created_at: "2026-12-01" },
    { tsap_id: OWNER, search_id: "SEARCH-B", name: "Fictional search B", filters: { district: "Guntur" }, new_matches: 0, sample: [], alert: false, created_at: "2026-12-02" },
  ],
};

for (const lang of ["en", "te"] as Lang[]) {
  for (const empty of [false, true]) {
    test(`saved searches announce loading and what loaded ${lang}${empty ? " (empty)" : ""}`, async ({ page }) => {
      await signIn(page, lang);
      const hold = gate();
      let released = false;
      await page.route("**/api/**", async (route) => {
        const path = new URL(route.request().url()).pathname;
        if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: OWNER } });
        if (path === `/api/saved-searches/${OWNER}`) {
          if (!released) await hold.opened;
          return route.fulfill({ json: empty ? { tsap_id: OWNER, count: 0, searches: [] } : savedSearchRows });
        }
        return route.fulfill({ json: { success: true } });
      });

      const loading = lang === "en" ? "Loading your saved searches." : "దాచుకున్న వెతుకుడులు లోడ్ అవుతున్నాయి.";
      const n: number = empty ? 0 : 2;
      const loaded = empty
        ? lang === "en" ? "Saved searches loaded. There are none yet." : "వెతుకుడులు లోడ్ అయ్యాయి. దాచుకున్న వెతుకుడులు ఇంకా లేవు."
        : lang === "en"
          ? `Saved searches loaded. ${n} saved search${n === 1 ? "" : "es"}.`
          : `వెతుకుడులు లోడ్ అయ్యాయి. ${n} దాచుకున్న వెతుకుడులు ఉన్నాయి.`;

      await page.goto(localeHref("/saved-searches", lang));
      const region = await expectAccessibleLiveRegion(page, loading, loaded);
      expect(await region.textContent()).not.toBe(loaded);

      released = true;
      hold.release();
      await expectLoadedInSameRegion(page, region, loading, loaded);
      if (empty) {
        await expect(page.getByText(lang === "en" ? "No saved searches yet" : "దాచుకున్న వెతుకుడులు ఇంకా లేవు", { exact: true })).toBeVisible();
      } else {
        await expect(page.getByText("Fictional search A", { exact: true })).toBeVisible();
      }
    });
  }
}

/* ----------------------------------------------------------------- requests */

function requestList(kind: "inbox" | "sent", empty: boolean) {
  const row = {
    request_id: `TEST-REQ-${kind}`,
    from_id: kind === "inbox" ? "CHECK-MEMBER-A" : OWNER,
    to_id: kind === "inbox" ? OWNER : "CHECK-MEMBER-A",
    status: "pending",
    ...(kind === "inbox"
      ? { requester: { tsap_id: "CHECK-MEMBER-A", full_name: "Fictional request", age: 28 }, actions: ["accept", "decline"] }
      : { profile: { tsap_id: "CHECK-MEMBER-A", full_name: "Fictional request", age: 28 } }),
  };
  return {
    tsap_id: OWNER,
    pending: empty ? 0 : 1,
    accepted: 0,
    declined: 0,
    expired: 0,
    [kind === "inbox" ? "received" : "sent"]: empty ? [] : [row],
  };
}

for (const lang of ["en", "te"] as Lang[]) {
  for (const empty of [false, true]) {
    test(`interest requests announce loading and what loaded ${lang}${empty ? " (empty)" : ""}`, async ({ page }) => {
      await signIn(page, lang);
      const hold = gate();
      let released = false;
      await page.route("**/api/**", async (route) => {
        const path = new URL(route.request().url()).pathname;
        if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: OWNER } });
        if (path === `/api/interest/inbox/${OWNER}` || path === `/api/interest/sent/${OWNER}`) {
          if (!released) await hold.opened;
          const kind = path.includes("/inbox/") ? "inbox" : "sent";
          return route.fulfill({ json: requestList(kind, empty) });
        }
        return route.fulfill({ json: { success: true, plans: [], addons: [], saved: [], templates: [] } });
      });

      const loading = lang === "en" ? "Loading your interest requests." : "మీ ఆసక్తి రిక్వెస్ట్‌లు లోడ్ అవుతున్నాయి.";
      const loaded = empty
        ? lang === "en" ? "Requests loaded. There are none yet." : "రిక్వెస్ట్‌లు లోడ్ అయ్యాయి. ఇంకా రిక్వెస్ట్‌లు లేవు."
        : lang === "en" ? "Requests loaded. 1 received, 1 sent." : "రిక్వెస్ట్‌లు లోడ్ అయ్యాయి. 1 వచ్చినవి, 1 పంపినవి.";

      await page.goto(localeHref("/requests", lang));
      const region = await expectAccessibleLiveRegion(page, loading, loaded);
      expect(await region.textContent()).not.toBe(loaded);

      released = true;
      hold.release();
      await expectLoadedInSameRegion(page, region, loading, loaded);
      const panel = page.locator("#requests-task-panel");
      if (empty) {
        await expect(panel.getByText(lang === "en" ? "No requests yet. Post your profile to 1 channel — reach grows." : "ఇంకా రిక్వెస్ట్‌లు రాలేదు.", { exact: true })).toBeVisible();
      } else {
        await expect(panel.getByText("Fictional request (28y)", { exact: true })).toBeVisible();
      }
    });
  }
}

/* ------------------------------------------- the panel flag, as served HTML */

/**
 * #requests-task-panel carries aria-busy while either request list is being
 * read, and the delay case in requests-read-integrity.spec.ts asserts it on the
 * hydrated DOM. That assertion would pass vacuously if the server ever stopped
 * emitting the attribute: the panel would simply never be busy, and the spec
 * would be checking a flag the page no longer ships.
 *
 * So this reads the SERVED HTML, before any JavaScript runs, and fails if the
 * first paint no longer carries the flag. It is a contract test on the response,
 * not on React.
 */
for (const lang of ["en", "te"] as Lang[]) {
  test(`requests panel is server-rendered busy before any list read ${lang}`, async ({ request }) => {
    const response = await request.get(localeHref("/requests", lang));
    expect(response.ok()).toBe(true);
    const html = await response.text();
    const panel = html.match(/<div id="requests-task-panel"[^>]*>/)?.[0] ?? "";
    expect(panel, "the requests task panel must be in the served HTML").not.toBe("");
    expect(panel, "the served first paint must carry aria-busy for the panel-level loading state").toContain('aria-busy="true"');
    // And the page-level region is server-rendered too, idle and empty: at
    // first paint no member id is known yet, so no read has started and there is
    // nothing true to announce. The loading message is a change that arrives
    // after the session resolves, which is exactly what makes it announced.
    const region = html.match(/<p[^>]*data-testid="list-status"[^>]*><\/p>/)?.[0] ?? "";
    expect(region, "the live region must be in the served HTML, empty").not.toBe("");
    expect(region).toContain('data-state="idle"');
    expect(region).toContain('aria-live="polite"');
    expect(region).toContain('role="status"');
  });
}

/* ------------------------------------------- the public CMS page, worst case */

/**
 * /p/[slug] is the page reached from a shared link. It used to say "Loading…"
 * in a role="status" that unmounted with the spinner, so a screen reader user
 * heard the start and then nothing - on a slow connection indistinguishable
 * from a page that failed.
 *
 * Proved here on the page itself, not only on the component: the component
 * passing does not prove the page uses it correctly.
 */
for (const lang of ["en", "te"] as Lang[]) {
  test(`public page announces loading and what loaded ${lang}`, async ({ page }) => {
    await page.addInitScript((l: string) => localStorage.setItem("tsap_lang", l), lang);
    let release!: () => void;
    const gate = new Promise<void>((resolve) => { release = resolve; });
    let released = false;
    await page.route("**/api/**", (route) => route.fulfill({ json: { success: true, pages: [] } }));
    await page.route("**/api/cms/pages/**", async (route) => {
      if (!released) await gate;
      return route.fulfill({
        json: {
          success: true,
          page: {
            slug: "fictional-page",
            title_en: "Fictional page",
            title_te: "ఫిక్షనల్ పేజీ",
            body_en: "Body text for the fictional page.",
            body_te: "ఫిక్షనల్ పేజీ విషయం.",
            photos: [],
            tags: [],
            updated_at: "2026-12-01",
          },
        },
      });
    });

    await page.goto(localeHref("/p/fictional-page", lang));
    const region = page.getByTestId("list-status");
    await expect(region).toHaveText(lang === "en" ? "Loading this page." : "ఈ పేజీ లోడ్ అవుతోంది.");
    await expect(region).toHaveAttribute("data-state", "loading");

    released = true;
    release();
    const title = lang === "en" ? "Fictional page" : "ఫిక్షనల్ పేజీ";
    await expect(region).toHaveText(lang === "en" ? `Page loaded: ${title}.` : `పేజీ లోడ్ అయింది: ${title}.`);
    await expect(region).toHaveAttribute("data-state", "ready");
    await expect(page.getByRole("heading", { level: 1 })).toContainText(title);
  });
}
