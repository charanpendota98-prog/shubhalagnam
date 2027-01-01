import { localeHref } from "./locale-href";
import { test, expect } from './fixtures/api-stub-guard';
import fs from "node:fs";

/**
 * /compare: the comparison read announces loading, and now what loaded.
 * --------------------------------------------------------------------
 * ProfileCompareStudio carried an sr-only aria-live region that was set to ""
 * when the read ended. Clearing a live region announces nothing: the member was
 * told "Loading" and never told what arrived.
 *
 * status-compare is persistent and carries both ends, with the number of
 * profiles that actually came back. Errors stay silent on purpose - the form
 * already renders its failure in a role="alert" and a second region would
 * announce the same failure twice.
 *
 * EVIDENCE: every run writes the accessibility tree of the region and the
 * sequence of strings it carried to artifacts/announce-loaded-compare/, at 390
 * and 1280, in both languages. A live region is invisible; a page that looks the
 * same proves nothing.
 *
 * NOT proved: that a screen reader speaks either message.
 */

type Lang = "en" | "te";
const OUT = "artifacts/announce-loaded-compare";
fs.mkdirSync(OUT, { recursive: true });

const compared = {
  success: true,
  count: 2,
  profiles: [
    { tsap_id: "CHECK-COMPARE-A", full_name: "Fictional compare A", age: 28 },
    { tsap_id: "CHECK-COMPARE-B", full_name: "Fictional compare B", age: 31 },
  ],
  comparisons: {},
  has_saved_expectations: false,
};

for (const lang of ["en", "te"] as Lang[]) {
  for (const width of [390, 1280]) {
    test(`compare announces loading and what loaded ${lang} ${width}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 940 });
      await page.addInitScript((l: string) => localStorage.setItem("tsap_lang", l), lang);
      await page.addInitScript(() => {
        const w = window as unknown as { __seen?: string[] };
        w.__seen = [];
        const start = () => {
          const observer = new MutationObserver(() => {
            const element = document.querySelector('[data-testid="status-compare"]');
            if (!element) return;
            const text = (element.textContent || "").trim();
            const seen = w.__seen!;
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
        if (path === "/api/matches/compare-profiles") {
          if (!released) await gate;
          return route.fulfill({ json: compared });
        }
        return route.fulfill({ json: { success: true } });
      });

      const loading = lang === "en" ? "Comparing the profiles." : "ప్రొఫైల్స్ పోలుస్తున్నాం.";
      const loaded = lang === "en" ? `Comparison loaded: ${2} profiles.` : `పోలిక లోడ్ అయింది: ${2} ప్రొఫైల్స్.`;

      await page.goto(localeHref("/compare", lang));
      const region = page.getByTestId("status-compare");
      await expect(region).toHaveAttribute("data-state", "idle");
      await expect(region).toHaveText("");

      const ids = page.locator('input[id^="compare-id-"]');
      await ids.nth(0).fill("CHECK-COMPARE-A");
      await ids.nth(1).fill("CHECK-COMPARE-B");
      await page.getByRole("button", { name: lang === "en" ? "Compare profiles" : "పోల్చండి", exact: true }).click();

      await expect(region).toHaveText(loading);
      await expect(region).toHaveAttribute("data-state", "loading");
      await expect(page.locator('[role="status"]').filter({ hasText: loading })).toHaveCount(1);
      const aria = await region.ariaSnapshot();
      fs.writeFileSync(`${OUT}/compare-${lang}-${width}.json`, JSON.stringify({ lang, width, state: "loading", aria, text: loading }, null, 2) + "\n");
      expect(aria).toContain("status");
      await region.evaluate((element) => element.setAttribute("data-probe", "same-node"));

      released = true;
      release();
      await expect(region).toHaveText(loaded);
      await expect(region).toHaveAttribute("data-state", "ready");
      expect(await region.getAttribute("data-probe"), "the region must not be remounted").toBe("same-node");
      const after = await region.ariaSnapshot();
      fs.writeFileSync(`${OUT}/compare-${lang}-${width}-loaded.json`, JSON.stringify({ lang, width, state: "ready", aria: after, text: loaded }, null, 2) + "\n");
      expect(after).toContain(loaded);

      const seen = await page.evaluate(() => (window as unknown as { __seen?: string[] }).__seen || []);
      expect(seen[0], "the region starts empty, so the loading text is a change").toBe("");
      expect(seen).toContain(loading);
      expect(seen[seen.length - 1]).toBe(loaded);
      fs.writeFileSync(`${OUT}/compare-${lang}-${width}-announced.json`, JSON.stringify({ announced: seen }, null, 2) + "\n");
      await expect(page.getByText("Fictional compare A", { exact: false }).first()).toBeVisible();
    });
  }
}
