import { localeHref } from "./locale-href";
import { test, expect, type Page } from "@playwright/test";

/**
 * /me, the activity panel: the one site in the account family that needed a
 * render-path change. It returned two different trees, so a live region placed
 * in either was destroyed by the loading-to-ready transition - and a replaced
 * live region announces nothing however correct its text is.
 *
 * Two properties are proved: that both ends are announced, and that they are
 * announced from the SAME node (data-probe survives the transition).
 */

const OWNER = "TEST-ANNOUNCE-ME";
type Lang = "en" | "te";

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

/* ------------------------------------------- /me: activity (single-return) */

const activityPayload = {
  tsap_id: OWNER,
  sent: { total: 4, pending: 2, accepted: 1, declined: 1, expired: 0 },
  received: { total: 2, pending: 1, accepted: 1 },
  responded: 2,
  response_rate_percent: 50,
  median_response_hours: 5,
  oldest_pending_hours: 3,
  sample_size: 4,
  small_sample: true,
  note_en: "Fictional note.",
  note_te: "ఫిక్షనల్ గమనిక.",
};

for (const lang of ["en", "te"] as Lang[]) {
  test(`activity announces loading and what loaded, in the same node ${lang}`, async ({ page }) => {
    await openMe(page, lang);
    const hold = gate();
    let released = false;
    await page.route("**/api/**", async (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: OWNER } });
      if (path === `/api/me/${OWNER}/activity`) {
        if (!released) await hold.opened;
        return route.fulfill({ json: activityPayload });
      }
      return route.fulfill({ json: { success: true, items: [], rows: [], packs: [], entries: [], tickets: [] } });
    });

    await page.goto(localeHref("/me", lang));
    await page.locator(".account-activity summary").click();
    const region = page.getByTestId("status-member-activity");
    await expect(region).toHaveText(lang === "en" ? "Loading your activity…" : "మీ కార్యకలాపాల వివరాలు తెస్తున్నాం…");
    // Tag the node: the loaded message must arrive in THIS element. A region
    // that is replaced announces nothing, however correct its text is.
    await region.evaluate((element) => element.setAttribute("data-probe", "same-node"));

    released = true;
    hold.release();
    await expect(region).toHaveText(lang === "en" ? `Activity loaded: ${2} responses.` : `కార్యకలాపాలు లోడ్ అయ్యాయి: ${2} సమాధానాలు.`);
    expect(await region.getAttribute("data-probe"), "the region must not remount across the transition").toBe("same-node");
    await expect(region).toHaveAttribute("data-state", "ready");
  });
}
