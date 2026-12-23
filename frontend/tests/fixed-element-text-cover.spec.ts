import { localeHref } from "./locale-href";
import { test, expect } from "@playwright/test";

/**
 * Fixed elements may not paint over text.
 *
 * Two fixed elements were found covering page content in a single day: a help
 * pill over /about, then the install bar over every route at roughly five times
 * its size. Each was caught by a person looking at a screenshot of something
 * else, which is not a way to run a site. This spec is the standing check.
 *
 * It enumerates every position-fixed element the page is actually painting and,
 * for each one, the text ranges that fall underneath it, in both languages at a
 * phone width and a desktop width. A failure names the element and quotes the
 * covered text, because "3 overlaps" tells the next reader nothing about where
 * to look.
 *
 * Two disciplines, both learned from the earlier sweeps:
 *
 *  1. MEASURE AT THE END OF THE DOCUMENT. Content that is merely scrolled under
 *     a fixed bar is not a defect — the reader scrolls it out. Content that is
 *     still underneath at the very end cannot be reached at all.
 *  2. LET THE PAGE FINISH. The install bar arms on a scroll gesture, the tab
 *     bar publishes its height after hydration, and the page reserves space from
 *     that measurement. Measuring before those settle reports a layout nobody
 *     ever sees.
 *
 * A fixed element is exempt only when it is not painted at all (hidden, fully
 * transparent, pointer-events:none, or inside aria-hidden). Everything a visitor
 * can see and touch is in scope; there is no allowlist, because an allowlist is
 * how the second one gets in.
 */

const WIDTHS = [
  { w: 390, h: 844 },
  { w: 1280, h: 800 },
];

/** A route with the install bar (home) and one long list it used to sit on. */
const ROUTES = ["/", "/channels"];

/* THE DESKTOP BAND, added when the two `hidden lg:*` controls were measured for
   the first time. The widths above are the phone and the laptop; neither is the
   width a control that appears at lg is painted at for the first time, so a whole
   band between the mobile breakpoint and the laptop one had never been measured
   by anything. The widths here are chosen by the BREAKPOINT AN ELEMENT APPEARS
   AT, not by the device we happen to test on: 1024 is the first width where
   back-to-top (lg:flex) and the desktop support pill (lg:block) are painted at
   all. Do not trim them as redundant.

   The routes are the ones where a fixed control was measured covering content:
   the home page, the match list, a community page, /channels, and the three
   legal pages, which carry the longest body text on the site and share one
   component rather than being assumed to behave alike. */
const DESKTOP_WIDTHS = [
  { w: 1024, h: 768 },
  { w: 1440, h: 900 },
];
const DESKTOP_ROUTES = [
  "/",
  "/matches",
  "/castes/reddy-bride-hyderabad",
  "/channels",
  "/refund",
  "/privacy",
  "/terms",
];

/** Planted-overlay self-check: a fixed layer the size a third-party banner
 *  would be, so the guard is proven to catch the class and not just the two
 *  instances that have already been fixed. */
const PLANT_OVERLAY = process.env.PLANT_FIXED_OVERLAY === "1";

type Cover = { element: string; rect: string; areaPx2: number; text: string[] };

const PROBE = () => {
  const vw = innerWidth;
  const vh = innerHeight;

  const describe = (el: Element) => {
    const tag = el.tagName.toLowerCase();
    const id = (el as HTMLElement).id ? `#${(el as HTMLElement).id}` : "";
    const testid = el.getAttribute("data-testid");
    const role = el.getAttribute("role");
    const aria = el.getAttribute("aria-label");
    return [
      `${tag}${id}`,
      testid ? `[data-testid="${testid}"]` : "",
      role ? `[role="${role}"]` : "",
      aria ? `"${aria}"` : "",
    ].join("");
  };

  const painted = (el: Element) => {
    const cs = getComputedStyle(el);
    if (cs.position !== "fixed") return false;
    if (cs.pointerEvents === "none") return false;
    if (cs.visibility === "hidden" || cs.display === "none") return false;
    if (parseFloat(cs.opacity || "1") < 0.05) return false;
    if (el.closest("[aria-hidden='true']")) return false;
    const r = el.getBoundingClientRect();
    return r.width > 2 && r.height > 2 && r.bottom > 0 && r.top < vh && r.right > 0 && r.left < vw;
  };

  const fixed = Array.from(document.querySelectorAll("body *")).filter(painted);

  /* Every non-blank text node in the page, once. Ranges give the painted boxes
     of the text itself rather than of its block, so a short line inside a wide
     paragraph does not read as covered just because the paragraph is. */
  /* A text node counts only if it is actually painted. Range rects report
     geometry for text inside a closed drawer, a collapsed panel or a hidden
     tab just as readily as for visible text, so without this the guard reads
     the closed mobile menu - which sits in the DOM on every page - as text
     underneath the tab bar. That false positive was the first thing this spec
     produced, and it would have blocked a green run for a defect that does not
     exist. Two tests, the same ones the browser uses to decide what to paint:
     the ancestor chain must be visible, and the rect must survive every
     clipping ancestor (a drawer with max-height 0 and overflow hidden clips
     its own content away). */
  const paintedText = (node: Text, box: DOMRect) => {
    for (let a = node.parentElement; a && a !== document.body; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.display === "none" || cs.visibility === "hidden" || cs.visibility === "collapse") return false;
      if (parseFloat(cs.opacity || "1") < 0.05) return false;
      if (!/(auto|scroll|hidden|clip)/.test(cs.overflowY + cs.overflowX)) continue;
      const ar = a.getBoundingClientRect();
      if (!(box.bottom > ar.top && box.top < ar.bottom && box.right > ar.left && box.left < ar.right)) return false;
    }
    return true;
  };

  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
    acceptNode: (n: Node) =>
      n.nodeValue && n.nodeValue.trim() ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT,
  });
  const texts: Text[] = [];
  for (let n = walker.nextNode(); n; n = walker.nextNode()) texts.push(n as Text);

  const covers: Cover[] = [];
  for (const el of fixed) {
    const r = el.getBoundingClientRect();
    let area = 0;
    const quoted: string[] = [];
    const range = document.createRange();
    for (const node of texts) {
      if (el.contains(node)) continue; // the element's own label is not "text behind it"
      const parent = node.parentElement;
      if (!parent) continue;
      range.selectNodeContents(node);
      const boxes = Array.from(range.getClientRects());
      let hitArea = 0;
      for (const b of boxes) {
        const iw = Math.min(r.right, b.right) - Math.max(r.left, b.left);
        const ih = Math.min(r.bottom, b.bottom) - Math.max(r.top, b.top);
        // 2px of height, 1px of width: below that it is sub-pixel rounding on an
        // adjacent edge, not a reader losing a line.
        if (iw > 1 && ih > 2 && paintedText(node, b)) hitArea += iw * ih;
      }
      if (hitArea <= 0) continue;
      area += hitArea;
      const snippet = (node.nodeValue || "").trim().replace(/\s+/g, " ").slice(0, 80);
      if (snippet && !quoted.includes(snippet)) quoted.push(snippet);
    }
    if (area > 0) {
      covers.push({
        element: describe(el),
        rect: `${Math.round(r.left)},${Math.round(r.top)} ${Math.round(r.width)}x${Math.round(r.height)}`,
        areaPx2: Math.round(area),
        text: quoted.slice(0, 8),
      });
    }
  }

  return {
    viewport: `${vw}x${vh}`,
    fixedCount: fixed.length,
    fixed: fixed.map(describe),
    covers,
    atBottom: Math.abs(scrollY + vh - document.documentElement.scrollHeight) < 2,
  };
};

/** One failure message that reads like a bug report, not a count. */
function explain(where: string, covers: Cover[]): string {
  return [
    `${where}: text is painted underneath a fixed element at the end of the page`,
    ...covers.map(
      (c) => `  ${c.element} at ${c.rect} covers ${c.areaPx2} px² of text: ${c.text.map((t) => `"${t}"`).join(" | ")}`,
    ),
  ].join("\n");
}

/** Hydrate, arm the install bar the way a visitor does, then sit at the end. */
async function settleAtEnd(page: import("@playwright/test").Page) {
  await page.evaluate(() => (document as any).fonts?.ready);
  const deadline = Date.now() + 15_000;
  for (;;) {
    await page.evaluate(() => {
      window.dispatchEvent(new Event("beforeinstallprompt"));
      window.scrollTo(0, document.documentElement.scrollHeight);
    });
    await page.waitForTimeout(400);
    const ready = await page.evaluate(() => {
      const bar = document.querySelector("[data-testid='pwa-install-bar']");
      const reserve = getComputedStyle(document.documentElement).getPropertyValue("--bottom-nav-h").trim();
      return { bar: !!bar, nav: reserve !== "" };
    });
    if (ready.bar || ready.nav || Date.now() > deadline) break;
    await page.waitForTimeout(600);
  }
  // Twice: the first scroll lands where the page was long, the second where the
  // reserved padding has been applied since.
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  await page.waitForTimeout(400);
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  await page.waitForTimeout(400);
}

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.route("**/api/**", (route: any) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/auth/verify") return route.fulfill({ json: { valid: true, tsap_id: "LONGMEMBER1234567890123" } });
    return route.fulfill({ json: { success: true, rows: [], profiles: [], total: 0, searches: [], saved: [], messages: [], items: [] } });
  });
});

for (const lang of ["te", "en"] as const) {
  for (const { w, h } of WIDTHS) {
    for (const route of ROUTES) {
      test(`no fixed element covers text: ${route} ${lang} @${w}`, async ({ page }) => {
        await page.setViewportSize({ width: w, height: h });
        await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
        await page.goto(localeHref(route, lang), { waitUntil: "domcontentloaded" });
        await page.waitForTimeout(600);
        await settleAtEnd(page);

        if (PLANT_OVERLAY) {
          await page.evaluate(() => {
            const d = document.createElement("div");
            d.setAttribute("data-testid", "planted-fixed-overlay");
            d.setAttribute("role", "dialog");
            d.setAttribute("aria-label", "planted overlay");
            d.style.cssText = "position:fixed;left:0;right:0;bottom:0;height:45vh;background:#eee;z-index:70";
            d.textContent = "Planted overlay";
            document.body.appendChild(d);
          });
          await page.waitForTimeout(150);
        }

        const probe = await page.evaluate(PROBE);
        expect(probe.atBottom, `${route} ${lang} @${w}: could not reach the end of the document`).toBe(true);
        expect(probe.covers, explain(`${route} ${lang} @${w}`, probe.covers)).toEqual([]);
      });
    }
  }
}

/** The guard's own teeth: a planted fixed layer over real body text must be
 *  reported with its element name and the words it covers. Without this, a
 *  probe that quietly stopped seeing anything would still be green. */
for (const lang of ["te", "en"] as const) {
  for (const { w, h } of DESKTOP_WIDTHS) {
    for (const route of DESKTOP_ROUTES) {
      test(`no fixed element covers text at a desktop width: ${route} ${lang} @${w}`, async ({ page }) => {
        await page.setViewportSize({ width: w, height: h });
        await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
        await page.goto(localeHref(route, lang), { waitUntil: "domcontentloaded" });
        await page.waitForTimeout(600);
        await settleAtEnd(page);
        const probe = await page.evaluate(PROBE);
        expect(probe.atBottom, `${route} ${lang} @${w}: could not reach the end of the document`).toBe(true);
        expect(probe.covers, explain(`${route} ${lang} @${w}`, probe.covers)).toEqual([]);
      });
    }
  }
}

/* THE ICON-ONLY PILL. Below 1440 the desktop support pill drops its visible
   label because the labelled pill (236px) is wider than the gutter the reading
   column leaves at 1024 (144px), where it ate 112px of the policy text. The
   label is the only thing allowed to go: the control must still announce itself,
   so this pins the accessible name at a width where nothing is written on it. An
   icon-only control that loses its name is an accessibility regression traded for
   a layout fix, and it is invisible to every coverage check in this file. */
test("the icon-only support pill still has an accessible name at 1024", async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 768 });
  await page.goto(localeHref("/privacy", "en"), { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1200);
  const pill = page.locator('aside[aria-label] a').first();
  if ((await pill.count()) === 0) test.skip(true, "no WhatsApp destination configured in this build");
  const name = (await pill.getAttribute("aria-label")) || "";
  expect(name.length, "the icon-only pill has no accessible name").toBeGreaterThan(10);
  expect(name.toLowerCase()).toContain("whatsapp");
  const box = await pill.boundingBox();
  expect(box!.width, "the pill is wide enough to need the labelled layout").toBeLessThan(90);
});

test("self-check: a planted fixed overlay is reported with the text it covers", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.addInitScript(() => localStorage.setItem("tsap_lang", "en"));
  await page.goto(localeHref("/", "en"), { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(600);
  await settleAtEnd(page);
  await page.evaluate(() => {
    const d = document.createElement("div");
    d.setAttribute("data-testid", "planted-fixed-overlay");
    d.setAttribute("role", "dialog");
    d.setAttribute("aria-label", "planted overlay");
    d.style.cssText = "position:fixed;left:0;right:0;bottom:0;height:45vh;background:#eee;z-index:70";
    d.textContent = "Planted overlay";
    document.body.appendChild(d);
  });
  await page.waitForTimeout(150);

  const probe = await page.evaluate(PROBE);
  const planted = probe.covers.find((c) => c.element.includes("planted-fixed-overlay"));
  expect(planted, `the probe did not see the planted overlay; it saw ${JSON.stringify(probe.covers)}`).toBeTruthy();
  expect(planted!.text.length, "the planted overlay covered no text, so the check proves nothing").toBeGreaterThan(0);
  console.log(`self-check covered text: ${planted!.text.map((t) => `"${t}"`).join(" | ")}`);
});
