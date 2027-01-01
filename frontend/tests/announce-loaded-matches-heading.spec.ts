import { localeHref } from "./locale-href";
import { test, expect } from './fixtures/api-stub-guard';

/**
 * The /matches results heading: an announcement that had nothing to announce.
 * ---------------------------------------------------------------------------
 * The heading carries aria-live="polite" and is server-rendered holding
 * "Searching…". A live region that arrives already holding its text is not a
 * change, so most screen readers say nothing: the member heard nothing when the
 * search started, and only heard the count when it finished.
 *
 * The fix is not to replace the region. It is to render it EMPTY on the server
 * and set the text from an effect after mount, so "Searching…" arrives as a
 * change to a region that already existed - the same mechanism that makes the
 * loaded message work.
 *
 * The first test reads the SERVED HTML, before any JavaScript runs, because that
 * is where the defect lives: a heading that ships with its text cannot be
 * announced, and no assertion made after hydration can see that.
 *
 * NOT proved: that a screen reader speaks either message. This reads the
 * accessibility tree and the served bytes; it does not prove speech.
 */

type Lang = "en" | "te";
const OWNER = "TEST-HEADING-LIVE";

const row = { tsap_id: "CHECK-MEMBER-A", full_name: "Fictional heading member", age: 28, caste: "Reddy", district: "Hyderabad" };
const valid = { results: [row], total: 1, count: 1, offset: 0, limit: 24, gothram_exclusion: { requested: false, applied: false, reason: "" } };

for (const lang of ["en", "te"] as Lang[]) {
  test(`matches results heading is served empty so its first text is a change ${lang}`, async ({ request }) => {
    const response = await request.get(localeHref("/matches", lang));
    expect(response.ok()).toBe(true);
    const html = await response.text();
    const heading = html.match(/<h2[^>]*aria-live="polite"[^>]*>[\s\S]*?<\/h2>/)?.[0] ?? "";
    expect(heading, "the results heading must still be in the served HTML with its live region").not.toBe("");
    expect(heading, "a live region served already holding its text has nothing to announce").not.toContain(lang === "en" ? "Searching" : "వెతుకుతున్నాము");
    expect(heading.replace(/<[^>]*>/g, "").trim(), "the served heading carries no announcement text").toBe("");
  });

  test(`matches results heading announces searching then the count ${lang}`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 940 });
    await page.addInitScript((l: string) => localStorage.setItem("tsap_lang", l), lang);
    await page.addInitScript(() => {
      const w = window as unknown as { __headingSeen?: string[] };
      w.__headingSeen = [];
      const start = () => {
        const observer = new MutationObserver(() => {
          const element = document.querySelector('h2[aria-live="polite"]');
          if (!element) return;
          const text = (element.textContent || "").trim();
          const seen = w.__headingSeen!;
          if (seen[seen.length - 1] !== text) seen.push(text);
        });
        observer.observe(document.documentElement, { childList: true, subtree: true, characterData: true });
      };
      if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
      else start();
    });
    let release!: () => void;
    const gate = new Promise<void>((resolve) => { release = resolve; });
    let released = false;
    await page.route("**/api/**", async (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: OWNER } });
      if (path === "/api/search") {
        if (!released) await gate;
        return route.fulfill({ json: valid });
      }
      return route.fulfill({ json: { success: true, categories: {}, saved: [], saved_ids: [], searches: [] } });
    });

    const heading = page.locator('h2[aria-live="polite"]');
    await page.goto(localeHref("/matches", lang));
    await expect(heading).toHaveText(lang === "en" ? /Searching/ : /వెతుకుతున్నాము/);
    await heading.evaluate((element) => element.setAttribute("data-probe", "same-node"));

    released = true;
    release();
    // The count is interpolated in the source too, so the Telugu literal splits
    // at the same boundary: a baked-in "1" is a value, not copy.
    const countText = lang === "en" ? "1 matching profiles found" : `${1} సరిపోలే ప్రొఫైల్స్ లభించాయి`;
    await expect(heading).toContainText(countText);
    expect(await heading.getAttribute("data-probe"), "the announcement must arrive in the same node").toBe("same-node");

    const seen = await page.evaluate(() => (window as unknown as { __headingSeen?: string[] }).__headingSeen || []);
    expect(seen[0], "the region starts empty, so the loading text is announced as a change").toBe("");
    expect(seen[seen.length - 1]).toContain(countText);
  });
}
