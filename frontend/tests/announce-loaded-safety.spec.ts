import { localeHref } from "./locale-href";
import { test, expect, type Page } from './fixtures/api-stub-guard';

/**
 * /safety: the block list and "your reports" announce loading, and now what loaded.
 * --------------------------------------------------------------------------------
 * Both announced a load from a role="status" rendered inside the branch that
 * unmounts when the read finishes, so a screen reader user heard the start and
 * never the end. Each now owns ONE persistent region mounted with its panel:
 *
 *   status-safety-blocks   "Loading your block list." then a count, or nobody blocked
 *   status-safety-reports  "Loading your reports."   then a count, or none sent yet
 *
 * Asserted, because each is a way this fix can be wrong while looking right:
 *   • the region starts EMPTY, so its first message is a change, not born text
 *   • the loaded message arrives in the SAME node (data-probe survives)
 *   • polite, a status in the accessibility tree, clipped not display:none
 *   • exactly one region carries each loading message (no double announce)
 *
 * NOT proved: that a screen reader speaks either message.
 */

const OWNER = "TEST-ANNOUNCE-SAFETY";
type Lang = "en" | "te";

function gate() {
  let release!: () => void;
  const opened = new Promise<void>((resolve) => { release = resolve; });
  return { opened, release: () => release() };
}

async function record(page: Page, ids: string[]) {
  await page.addInitScript((list: string[]) => {
    const w = window as unknown as { __seen?: Record<string, string[]> };
    w.__seen = {};
    for (const id of list) w.__seen[id] = [];
    const start = () => {
      const observer = new MutationObserver(() => {
        for (const id of list) {
          const element = document.querySelector(`[data-testid="${id}"]`);
          if (!element) continue;
          const text = (element.textContent || "").trim();
          const seen = w.__seen![id];
          if (seen[seen.length - 1] !== text) seen.push(text);
        }
      });
      observer.observe(document.documentElement, { childList: true, subtree: true, characterData: true });
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
    else start();
  }, ids);
}

async function signIn(page: Page, lang: Lang) {
  await page.setViewportSize({ width: 390, height: 940 });
  await page.addInitScript(({ owner, l }: { owner: string; l: string }) => {
    localStorage.setItem("tsap_id", owner);
    localStorage.setItem("tsap_lang", l);
  }, { owner: OWNER, l: lang });
}

async function expectShape(region: ReturnType<Page["getByTestId"]>) {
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
  expect(shape.role).toBe("status");
  expect(shape.live, "loading is not an emergency: polite").toBe("polite");
  expect(shape.display).not.toBe("none");
  expect(shape.visibility).not.toBe("hidden");
  expect(shape.hiddenAncestor).toBe(false);
  expect(shape.width, "clipped, not removed from the accessibility tree").toBeLessThanOrEqual(2);
  expect(await region.ariaSnapshot()).toContain("status");
}

for (const lang of ["en", "te"] as Lang[]) {
  for (const empty of [false, true]) {
    test(`safety block list and reports announce loading and what loaded ${lang}${empty ? " (empty)" : ""}`, async ({ page }) => {
      await signIn(page, lang);
      await record(page, ["status-safety-blocks", "status-safety-reports"]);
      const hold = gate();
      let released = false;
      await page.route("**/api/**", async (route) => {
        const url = new URL(route.request().url());
        if (url.pathname === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: OWNER } });
        if (url.pathname === `/api/blocks/${OWNER}`) {
          if (!released) await hold.opened;
          return route.fulfill({ json: { items: empty ? [] : [{ blocked: "CHECK-MEMBER-A", at: "2026-12-01" }] } });
        }
        if (url.pathname === "/api/reports/mine") {
          if (!released) await hold.opened;
          return route.fulfill({ json: { items: empty ? [] : [{ id: "REPORT-A", target_id: "CHECK-MEMBER-B", category_en: "Harassment", status: "open" }] } });
        }
        return route.fulfill({ json: { success: true } });
      });

      const n = empty ? 0 : 1;
      const blocksLoading = lang === "en" ? "Loading your block list." : "మీ బ్లాక్ జాబితా లోడ్ అవుతోంది.";
      const blocksLoaded = empty
        ? lang === "en" ? "Block list loaded. Nobody is blocked." : "బ్లాక్ జాబితా లోడ్ అయింది. ఎవరూ బ్లాక్ చేయలేదు."
        : lang === "en" ? `Block list loaded: ${n}.` : `బ్లాక్ జాబితా లోడ్ అయింది: ${n}.`;
      const reportsLoading = lang === "en" ? "Loading your reports." : "మీ ఫిర్యాదులు లోడ్ అవుతున్నాయి.";
      const reportsLoaded = empty
        ? lang === "en" ? "Your reports loaded. You have not sent any yet." : "ఫిర్యాదులు లోడ్ అయ్యాయి. ఇంకా ఫిర్యాదులు లేవు."
        : lang === "en" ? `Your reports loaded: ${n}.` : `ఫిర్యాదులు లోడ్ అయ్యాయి: ${n}.`;

      await page.goto(localeHref("/safety", lang));
      const blocks = page.getByTestId("status-safety-blocks");
      const reports = page.getByTestId("status-safety-reports");

      await expect(blocks).toHaveText(blocksLoading);
      await expect(blocks).toHaveAttribute("data-state", "loading");
      await expect(reports).toHaveText(reportsLoading);
      await expect(reports).toHaveAttribute("data-state", "loading");
      await expectShape(blocks);
      await expectShape(reports);
      await expect(page.locator('[role="status"]').filter({ hasText: blocksLoading })).toHaveCount(1);
      await expect(page.locator('[role="status"]').filter({ hasText: reportsLoading })).toHaveCount(1);
      await blocks.evaluate((element) => element.setAttribute("data-probe", "same-node"));
      await reports.evaluate((element) => element.setAttribute("data-probe", "same-node"));

      released = true;
      hold.release();
      await expect(blocks).toHaveText(blocksLoaded);
      await expect(reports).toHaveText(reportsLoaded);
      await expect(blocks).toHaveAttribute("data-state", "ready");
      await expect(reports).toHaveAttribute("data-state", "ready");
      expect(await blocks.getAttribute("data-probe"), "the block list region must not be remounted").toBe("same-node");
      expect(await reports.getAttribute("data-probe"), "the reports region must not be remounted").toBe("same-node");

      const seen = await page.evaluate(() => (window as unknown as { __seen?: Record<string, string[]> }).__seen || {});
      expect(seen["status-safety-blocks"][0], "the region starts empty, so its first message is a change").toBe("");
      expect(seen["status-safety-reports"][0]).toBe("");
      expect(seen["status-safety-blocks"]).toContain(blocksLoading);
      expect(seen["status-safety-reports"]).toContain(reportsLoading);
      expect(seen["status-safety-blocks"][seen["status-safety-blocks"].length - 1]).toBe(blocksLoaded);
      expect(seen["status-safety-reports"][seen["status-safety-reports"].length - 1]).toBe(reportsLoaded);
      // The count in each message is the payload's count.
      await expect(page.getByText(`(${n})`).first()).toBeVisible();
    });
  }
}
