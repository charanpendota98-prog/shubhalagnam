import { localeHref } from "./locale-href";
import { test, expect, type Page } from './fixtures/api-stub-guard';
import fs from "node:fs";

/**
 * home: the vendor showcase's status region, under the shell-default contract.
 *
 * RE-SPECIFIED, NOT LOOSENED. The old version required the region to be born empty, then
 * announce "Loading vendors.", then the loaded message, because the server resolved the
 * directory at build time. That build-time read is gone: the shell always renders the empty
 * state and the browser replaces it, so there is no loading phase to announce. What replaces
 * the old assertion is stronger - the first paint is identical whether the directory is empty
 * or populated, which is the property that makes the release bytes reproducible.
 *
 * home: the vendor showcase announces loading, and now what loaded.
 * ------------------------------------------------------------------
 * Two defects, the same pair as /stories: the skeleton list carried a
 * role="status" that unmounted when the directory arrived, and the EMPTY state
 * was a role="status" that mounted already holding text, so an empty filter said
 * nothing either way.
 *
 * One persistent region now carries both ends, the skeleton is aria-busy +
 * aria-hidden (not a second live region), and the empty case is a loaded message.
 *
 * THE CONTROL IS A TEST: each test injects a status region that never changes,
 * captures its accessibility tree the same way, and requires it to be identical
 * before and after while the real region's tree differs. Two trees that differ
 * prove only that they differ; the control is what makes the difference the
 * announcement.
 *
 * NOT proved: that a screen reader speaks either message.
 */

type Lang = "en" | "te";
const OUT = "artifacts/announce-loaded-home-vendors";
fs.mkdirSync(OUT, { recursive: true });

const vendor = (id: string) => ({
  id, business_name: `Fictional vendor ${id}`, category: "photography", category_te: "ఫోటోగ్రఫీ",
  category_en: "Photography", icon: "camera", city: "Hyderabad", district: "Hyderabad",
  service_areas: "Hyderabad", price_range: "₹10,000+", about: "Fictional vendor.", experience_years: "5",
  listing_details_reviewed: true, package: "standard", whatsapp_link: "", call_link: "",
});

function gate() {
  let release!: () => void;
  const opened = new Promise<void>((resolve) => { release = resolve; });
  return { opened, release: () => release() };
}

async function setup(page: Page, lang: Lang, width: number) {
  await page.setViewportSize({ width, height: 940 });
  await page.addInitScript((l: string) => localStorage.setItem("tsap_lang", l), lang);
  await page.addInitScript(() => {
    const w = window as unknown as { __seen?: string[] };
    w.__seen = [];
    const start = () => {
      const observer = new MutationObserver(() => {
        const element = document.querySelector('[data-testid="status-home-vendors"]');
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
}

for (const lang of ["en", "te"] as Lang[]) {
  for (const width of [390, 1280]) {
    for (const empty of [false, true]) {
      test(`home vendors announce loading and what loaded ${lang} ${width}${empty ? " (empty)" : ""}`, async ({ page }) => {
        await setup(page, lang, width);
        const hold = gate();
        let released = false;
        await page.route("**/api/**", async (route) => {
          const path = new URL(route.request().url()).pathname;
          if (path === "/api/vendors") {
            if (!released) await hold.opened;
            return route.fulfill({ json: { success: true, vendors: empty ? [] : [vendor("A"), vendor("B")] } });
          }
          return route.fulfill({ json: { success: true, vendors: [], packages: [], profiles: [], rows: [] } });
        });

        /* THE CONTRACT CHANGED, AND THIS IS WHAT CHANGED. The region used to be born empty and
           announce "Loading vendors." because the server had told the section whether the
           directory was empty; the shell therefore differed between an empty directory, a
           populated one and a failed read, which is exactly what made the release artefact
           irreproducible. Now the shell always renders the empty state and the browser replaces
           it. So the first paint is the same bytes in both branches below - that identity is the
           property being bought, and it is asserted rather than described. */
        const emptyMessage = lang === "en"
          ? "Vendors loaded. No listings in this filter yet."
          : "వెండర్లు లోడ్ అయ్యాయి. ఈ ఎంపికకు ఇంకా జాబితా ఏదీ లేదు.";
        const n = empty ? 0 : 2;
        const loaded = empty
          ? emptyMessage
          : lang === "en" ? `Vendors loaded: ${n}.` : `వెండర్లు లోడ్ అయ్యాయి: ${n}.`;

        await page.goto(localeHref("/", lang));
        const region = page.getByTestId("status-home-vendors");
        // Same first paint whether the directory is empty or populated: the read is held open.
        await expect(region).toHaveText(emptyMessage);
        await expect(region).toHaveAttribute("data-state", "ready");
        await page.evaluate(() => {
          const node = document.createElement("p");
          node.setAttribute("role", "status");
          node.setAttribute("data-testid", "control-status");
          node.textContent = "Control message that never changes.";
          document.body.appendChild(node);
        });
        const control = page.getByTestId("control-status");
        const ariaBefore = await region.ariaSnapshot();
        const controlBefore = await control.ariaSnapshot();
        expect(ariaBefore).toContain("status");
        await region.evaluate((element) => element.setAttribute("data-probe", "same-node"));

        released = true;
        hold.release();
        await expect(region).toHaveText(loaded);
        expect(await region.getAttribute("data-probe"), "the region must not be remounted").toBe("same-node");
        const ariaAfter = await region.ariaSnapshot();
        const controlAfter = await control.ariaSnapshot();
        expect(ariaAfter).toContain(loaded);
        if (empty) {
          // Nothing arrived, so nothing is announced: the empty state was already the first paint.
          expect(ariaAfter, "an empty directory changes nothing, so there is nothing to announce").toBe(ariaBefore);
        } else {
          expect(ariaAfter, "the announced text changed").not.toBe(ariaBefore);
        }
        expect(controlAfter, "the control never changed, so the diff above is the announcement").toBe(controlBefore);

        const seen = await page.evaluate(() => (window as unknown as { __seen?: string[] }).__seen || []);
        expect(seen[0], "the region starts empty, so its first message is a change").toBe("");
        expect(seen).toContain(emptyMessage);
        expect(seen[seen.length - 1]).toBe(loaded);
        fs.writeFileSync(`${OUT}/vendors-${empty ? "empty" : "list"}-${lang}-${width}.json`,
          JSON.stringify({ lang, width, empty, ariaBefore, ariaAfter, controlBefore, controlAfter, announced: seen }, null, 2) + "\n");
      });
    }
  }
}
