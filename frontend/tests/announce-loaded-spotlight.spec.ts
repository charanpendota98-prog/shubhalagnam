import { localeHref } from "./locale-href";
import { test, expect, type Page } from './fixtures/api-stub-guard';
import fs from "node:fs";

/**
 * /spotlight: the plan-rates read announces loading, and now what loaded.
 * ---------------------------------------------------------------------
 * The page announced "Loading current plans…" from a role="status" rendered
 * inside the loading branch. When the rates arrived the branch unmounted and the
 * page went silent, so a screen reader user was told to wait and never told it
 * was ready.
 *
 * status-spotlight-plans is mounted with the form and carries both ends, with
 * the number of plans that actually came back.
 *
 * EVIDENCE, because a live region is invisible and a page that looks identical
 * proves nothing: every run writes the announced strings and the accessibility
 * tree of the region before and after to artifacts/announce-loaded-spotlight/,
 * at 390 and 1280, in both languages.
 *
 * NOT proved: that a screen reader speaks either message.
 */

type Lang = "en" | "te";
const OUT = "artifacts/announce-loaded-spotlight";
fs.mkdirSync(OUT, { recursive: true });

const tiers = {
  SPOT_7: { code: "SPOT_7", days: 7, price: 199, name_en: "7-day spotlight", name_te: "7 రోజుల స్పాట్‌లైట్", perks_en: ["Home placement"], perks_te: ["హోమ్‌లో చోటు"], badge: "7 days" },
  SPOT_30: { code: "SPOT_30", days: 30, price: 699, name_en: "30-day spotlight", name_te: "30 రోజుల స్పాట్‌లైట్", perks_en: ["Home placement"], perks_te: ["హోమ్‌లో చోటు"], badge: "30 days" },
};

async function capture(region: ReturnType<Page["getByTestId"]>, label: string, lang: Lang, width: number, extra: Record<string, unknown>) {
  const aria = await region.ariaSnapshot();
  const record = { label, lang, width, aria, ...extra };
  fs.writeFileSync(`${OUT}/${label}-${lang}-${width}.json`, JSON.stringify(record, null, 2) + "\n");
  return record;
}

for (const lang of ["en", "te"] as Lang[]) {
  for (const width of [390, 1280]) {
    for (const empty of [false, true]) {
      test(`spotlight plans announce loading and what loaded ${lang} ${width}${empty ? " (empty)" : ""}`, async ({ page }) => {
        await page.setViewportSize({ width, height: 940 });
        await page.addInitScript((l: string) => localStorage.setItem("tsap_lang", l), lang);
        await page.addInitScript(() => {
          const w = window as unknown as { __seen?: string[] };
          w.__seen = [];
          const start = () => {
            const observer = new MutationObserver(() => {
              const element = document.querySelector('[data-testid="status-spotlight-plans"]');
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
          if (path === "/api/spotlight/rates") {
            if (!released) await gate;
            return route.fulfill({ json: { success: true, tiers: empty ? {} : tiers } });
          }
          if (path === "/api/pay/config") return route.fulfill({ json: { success: true, mode: "unconfigured" } });
          return route.fulfill({ json: { success: true } });
        });

        const loading = lang === "en" ? "Loading current plans." : "ప్లాన్లు లోడ్ అవుతున్నాయి.";
        const n = empty ? 0 : 2;
        const loaded = empty
          ? lang === "en" ? "Plans loaded. None are available right now." : "ప్లాన్లు లోడ్ అయ్యాయి. ఇప్పుడు ప్లాన్లు అందుబాటులో లేవు."
          : lang === "en" ? `Plans loaded: ${n}.` : `ప్లాన్లు లోడ్ అయ్యాయి: ${n}.`;

        await page.goto(localeHref("/spotlight", lang));
        const region = page.getByTestId("status-spotlight-plans");
        await expect(region).toHaveText(loading);
        await expect(region).toHaveAttribute("data-state", "loading");
        await expect(page.locator('[role="status"]').filter({ hasText: loading })).toHaveCount(1);
        const before = await capture(region, empty ? "empty" : "plans", lang, width, { state: "loading", text: loading });
        expect(before.aria).toContain("status");
        expect(before.aria).toContain(loading);
        await region.evaluate((element) => element.setAttribute("data-probe", "same-node"));

        released = true;
        release();
        await expect(region).toHaveText(loaded);
        await expect(region).toHaveAttribute("data-state", "ready");
        expect(await region.getAttribute("data-probe"), "the region must not be remounted").toBe("same-node");
        const after = await capture(region, empty ? "empty" : "plans", lang, width, { state: "ready", text: loaded });
        expect(after.aria).toContain(loaded);

        const seen = await page.evaluate(() => (window as unknown as { __seen?: string[] }).__seen || []);
        expect(seen[0], "the region starts empty, so the loading text is a change").toBe("");
        expect(seen).toContain(loading);
        expect(seen[seen.length - 1]).toBe(loaded);
        fs.writeFileSync(`${OUT}/${empty ? "empty" : "plans"}-${lang}-${width}-announced.json`, JSON.stringify({ announced: seen }, null, 2) + "\n");
        // The count is the payload's count: the page rendered that many plans.
        if (!empty) await expect(page.getByText("₹199").first()).toBeVisible();
        else await expect(page.getByText("₹199")).toHaveCount(0);
      });
    }
  }
}
