import { test, expect, type Page } from "@playwright/test";

/**
 * The install card is an in-flow block at the end of the page, and it never
 * covers a control.
 *
 * RENDERED IN THE HARNESS, NOT BY SCROLLING. This spec measures the card as it
 * is mounted in the app shell, so it does not depend on the old scroll gate and
 * does not depend on a beforeinstallprompt event: the card renders on mount when
 * the member is not in cooldown. The earlier defect could not be reproduced that
 * way - a local build of 7c789abd never rendered the fixed bar at any scroll
 * position while live did - so the scroll path is deliberately not part of this
 * test.
 *
 * THE CONTRACT: the card's rect intersects no focusable's rect, at the top,
 * middle and bottom of each page. It is checked on two routes with dense
 * footers (home and /pricing) at a phone width and a laptop width, because the
 * fixed bar covered a different control at each width.
 */

const ROUTES = ["/", "/pricing"] as const;
const WIDTHS = [
  { w: 390, h: 844 },
  { w: 1280, h: 900 },
] as const;
const SAMPLES = ["top", "middle", "bottom"] as const;

async function openInstallCard(page: Page, route: string, w: number, h: number) {
  await page.setViewportSize({ width: w, height: h });
  await page.route("**/api/**", (r: any) =>
    r.fulfill({ json: { success: true, rows: [], profiles: [], total: 0, results: [], items: [] } }),
  );
  await page.goto(route, { waitUntil: "networkidle" });
  const card = page.getByTestId("pwa-install-bar");
  await expect(card, `install card should be mounted on ${route} @${w}`).toBeVisible({ timeout: 15_000 });
  return card;
}

/** Rect of the card, and every focusable on the page with its rect. */
async function geometry(page: Page) {
  return page.evaluate(() => {
    const card = document.querySelector("[data-testid='pwa-install-bar']") as HTMLElement | null;
    if (!card) return null;
    const r = card.getBoundingClientRect();
    const cs = getComputedStyle(card);
    const focusables = Array.from(
      document.querySelectorAll<HTMLElement>(
        "a[href], button, input, select, textarea, [tabindex]:not([tabindex='-1'])",
      ),
    ).filter((el) => {
      if (card.contains(el)) return false;              // the card's own controls
      const q = el.getBoundingClientRect();
      if (q.width < 2 || q.height < 2) return false;     // not rendered
      if (getComputedStyle(el).visibility === "hidden") return false;
      return true;
    });
    const hits = focusables
      .map((el) => {
        const q = el.getBoundingClientRect();
        const overlapX = Math.min(r.right, q.right) - Math.max(r.left, q.left);
        const overlapY = Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top);
        return overlapX > 0 && overlapY > 0
          ? {
              text: (el.textContent || el.getAttribute("aria-label") || el.tagName).trim().slice(0, 40),
              tag: el.tagName,
              overlapX: Math.round(overlapX),
              overlapY: Math.round(overlapY),
              rect: [Math.round(q.left), Math.round(q.top), Math.round(q.width), Math.round(q.height)],
            }
          : null;
      })
      .filter(Boolean);
    return {
      position: cs.position,
      zIndex: cs.zIndex,
      rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
      focusableCount: focusables.length,
      hits,
      role: card.getAttribute("role"),
      labelledBy: card.getAttribute("aria-labelledby"),
      heading: (() => {
        const id = card.getAttribute("aria-labelledby");
        const el = id ? document.getElementById(id) : null;
        return el ? { tag: el.tagName, text: (el.textContent || "").trim().slice(0, 60) } : null;
      })(),
    };
  });
}

for (const route of ROUTES) {
  test(`install card covers no control: ${route}`, async ({ page }) => {
    for (const { w, h } of WIDTHS) {
      const card = await openInstallCard(page, route, w, h);

      for (const sample of SAMPLES) {
        await page.evaluate((where) => {
          const max = document.documentElement.scrollHeight - window.innerHeight;
          window.scrollTo(0, where === "top" ? 0 : where === "middle" ? Math.round(max / 2) : max);
        }, sample);
        await page.waitForTimeout(350);

        const g = await geometry(page);
        expect(g, `card should still be mounted at the ${sample} of ${route} @${w}`).not.toBeNull();
        console.log(
          `INSTALL-CARD ${route} @${w} ${sample} position=${g!.position} z=${g!.zIndex} rect=${JSON.stringify(g!.rect)} focusables=${g!.focusableCount} hits=${JSON.stringify(g!.hits)}`,
        );

        // It is flow, not an overlay.
        expect(["static", "relative"].includes(g!.position), `card @${route} @${w} ${sample}: position is ${g!.position}, expected an in-flow element`).toBe(true);
        expect(g!.zIndex === "auto" || g!.zIndex === "0", `card @${route} @${w} ${sample}: z-index is ${g!.zIndex}`).toBe(true);
        // The contract: nothing under it.
        expect(g!.hits, `install card @${route} @${w} ${sample}: covers ${g!.hits.length} control(s)`).toEqual([]);
        // It announces itself as a suggestion, not a dialog.
        expect(g!.role, `card @${route} @${w}: role`).toBe("region");
        expect(g!.heading?.tag, `card @${route} @${w}: aria-labelledby should resolve to a heading`).toBe("H2");
        expect(g!.heading?.text.length).toBeGreaterThan(0);
      }
      await expect(card).toBeVisible();
    }
  });
}
