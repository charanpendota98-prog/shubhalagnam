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
 *
 * THE STANDARD, so the next person does not re-file the same thing or "fix" it
 * by pushing the page down: a fixed control MAY cover content that scrolls clear,
 * and may NEVER cover content that cannot be scrolled clear. A tab bar over the
 * bottom of the viewport mid-page is how every mobile site with a tab bar works;
 * the control at the fold is one scroll away and is not a defect. What is a
 * defect is content still underneath at the end of the document, and that is
 * exactly what this spec measures. Do not pad a hero to lift content out from
 * under the tab bar: that hides a reachable control from every phone to satisfy
 * a check that is not about reachability.
 *
 * TAP IT, DO NOT ONLY MEASURE IT. Coverage in px2 is not reachability: the help
 * pill (z-65) sat on top of the install bar (z-40) at 1280 and swallowed the
 * bar's own "Later" and "Install" taps while covering almost nothing of the
 * page, and every coverage measurement taken on that bar would have passed it.
 * So this file's area check is the floor, not the whole job: when you add a
 * fixed control, or move one, assert that its own controls can be hit - a
 * click that lands on the element, not on whatever paints above it. The
 * self-check at the bottom of this file is about the probe's teeth; a tap check
 * is about the page. Neither replaces the other.
 *
 * TWO THINGS THE NEXT READER WILL GET WRONG WITHOUT THIS LINE. A menu control is
 * not always a button: the header's opener is a <summary aria-label="Menu">
 * inside details.header-menu-disclosure, Playwright does not expose a summary as
 * role=button, and a spec that queried getByRole("button") waited out a whole
 * test budget against a control that was in the DOM and clickable the entire
 * time. Query the element, not the role you assume it has.
 *
 * And a fixed control's reserve must follow the TEXT SCALE, not just the
 * viewport: the bottom nav is a fixed 65px while its labels are text, so at 200%
 * root font one of five labels overflows at 390 and all five are clipped at 320.
 * A reserve measured at the default font size is the reserve that breaks the
 * moment someone zooms. When you measure, measure at a doubled root font too.
 *
 * AND A SERVER THAT ANSWERS /healthz IS NOT A SERVER THAT IS SERVING THE BUILD.
 * Starting .next/standalone/server.js by hand without copying public/ and
 * .next/static into it makes every stylesheet and script 404, and the page then
 * renders unstyled: a <summary> measured as a full-width 1264x18 block near the
 * bottom of the document instead of the 44x44 header control it is, which read
 * as a second menu control and cost an afternoon of disagreement between two
 * lanes. The tell was a probe reporting "no pill" on a page that always has one.
 * If you measure by hand, copy the assets, and treat an unexpected element
 * shape as a broken server before you treat it as a finding.
 *
 * THE PAGE IS TESTED AS CONFIGURED. A component whose presence depends on a
 * remote answer - the help launcher only renders when /api/support-bot/config
 * says enabled - must be forced ON here. A blanket mock that answers every
 * endpoint with {success:true} left the launcher as an invisible placeholder,
 * and this spec then passed over a page whose real visitor sees a fixed button
 * in that spot. That was the second blind spot found in this file, after the
 * install bar's. Any future component gated on a config round trip belongs in
 * the mock below.
 */

const WIDTHS = [
  { w: 390, h: 844 },
  { w: 1280, h: 800 },
];

/* The widths are chosen by the BREAKPOINT AN ELEMENT APPEARS AT, not by the
   device we happen to own. Two fixed controls are `hidden lg:*`: back-to-top
   (lg:flex, bottom-left) and the desktop support pill (lg:block, bottom-right).
   1024 is the first width where either of them is painted at all, so 390 can
   never see them and 1280 only sees them by accident. A band between the mobile
   breakpoint and the laptop one was invisible to every sweep before this. */
const DESKTOP_WIDTHS = [
  { w: 1024, h: 768 },
  { w: 1440, h: 900 },
];

/** The routes where a fixed control was measured covering content: home (the tab
 *  bar and the install bar), the match list, and a community page. /channels is
 *  kept because the install bar used to sit over it on every route. */
const ROUTES = [
  "/",
  "/matches",
  "/castes/reddy-bride-hyderabad",
  "/channels",
  // The legal pages carry the longest body text and the launcher sat over it at
  // 390 on /refund. They share one component, so they are checked separately
  // rather than assumed to behave alike.
  "/refund",
  "/privacy",
  "/terms",
  // /contact is here because it is the one route this fix was KNOWN to leave non-zero:
  // measured on the live DOM with the fix's phone rule applied, /en/contact went from 12
  // to 306 px2 of the install bar's "Later" label under the launcher, and no guard
  // covered the route at all, so nothing would have said so. It is a two-line addition
  // with a reason rather than expanded coverage.
  "/contact",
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

/**
 * The tap half of the check, and the reason it exists: a fixed layer that covers
 * almost no text can still swallow every tap aimed at a control beneath it. The
 * help pill (z-65) sat on the install bar (z-40) at 1280, covered a few hundred
 * px2 and took the bar's own "Later" and "Install" taps. Every coverage
 * measurement passed it; the only thing that caught it was a spec trying to
 * click Later and being told another element would receive the click.
 *
 * So: every interactive target that a painted fixed element sits over is
 * hit-tested at its centre, and the check fails when the browser would deliver
 * the tap to a different fixed layer instead of the target. Run at the end of
 * the document, like the coverage check, so a control that is merely scrolled
 * under the tab bar mid-page - allowed, see THE STANDARD above - is not filed.
 */
const TAP_PROBE = () => {
  const vw = innerWidth;
  const vh = innerHeight;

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

  const name = (el: Element) => {
    const tag = el.tagName.toLowerCase();
    const id = (el as HTMLElement).id ? `#${(el as HTMLElement).id}` : "";
    const testid = el.getAttribute("data-testid");
    const aria = el.getAttribute("aria-label");
    const text = (el.textContent || "").trim().replace(/\s+/g, " ").slice(0, 30);
    return [
      `${tag}${id}`,
      testid ? `[data-testid="${testid}"]` : "",
      aria ? `"${aria}"` : "",
      text ? ` "${text}"` : "",
    ].join("");
  };

  const fixed = Array.from(document.querySelectorAll("body *")).filter(painted);
  const TARGETS = 'a[href],button,input,select,textarea,summary,[role="button"],[role="link"],[role="tab"],[role="checkbox"],[role="switch"],[role="radio"]';

  const swallowed: Array<{ target: string; covering: string; at: string }> = [];
  for (const el of Array.from(document.querySelectorAll(TARGETS))) {
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "none" || parseFloat(cs.opacity || "1") < 0.05) continue;
    if (el.closest("[aria-hidden='true']")) continue;
    const r = el.getBoundingClientRect();
    if (!(r.width > 2 && r.height > 2)) continue;
    /* Is it painted at all? A control scrolled out of its own list still reports
       a rect where it is not drawn - the /matches filter panel keeps its checkbox
       rows inside a max-h-40 scroller - and hit-testing that rect reads as a
       fixed layer stealing a tap from something nobody can see. Same rule the
       coverage probe uses: the rect must survive every clipping ancestor. */
    let clipped = false;
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const acs = getComputedStyle(a);
      if (!/(auto|scroll|hidden|clip)/.test(acs.overflowY + acs.overflowX)) continue;
      const ar = a.getBoundingClientRect();
      if (!(r.bottom > ar.top && r.top < ar.bottom && r.right > ar.left && r.left < ar.right)) clipped = true;
      break;
    }
    if (clipped) continue;
    const cx = r.left + r.width / 2;
    const cy = r.top + r.height / 2;
    if (cx < 0 || cx > vw || cy < 0 || cy > vh) continue;
    // The fixed layers this target's centre falls inside.
    const over = fixed.filter((f) => {
      if (f === el || f.contains(el) || el.contains(f)) return false;
      const fr = f.getBoundingClientRect();
      return cx >= fr.left && cx <= fr.right && cy >= fr.top && cy <= fr.bottom;
    });
    if (!over.length) continue;
    const top = document.elementFromPoint(cx, cy);
    if (!top) continue;
    if (top === el || el.contains(top)) continue;
    const covering = over.find((f) => top === f || f.contains(top)) || (top.closest("[data-testid],nav,button,[role='dialog']") as Element | null);
    if (!covering) continue;
    swallowed.push({
      target: name(el),
      covering: name(covering as Element),
      at: `${Math.round(cx)},${Math.round(cy)}`,
    });
  }
  return { swallowed, atBottom: Math.abs(scrollY + vh - document.documentElement.scrollHeight) < 2 };
};

/** The first-paint failure, naming the control, what it says and what covers it. */
function firstPaintExplain(
  where: string,
  swallowed: Array<{ target: string; covering: string; at: string }>,
): string {
  return [
    `${where}: a fixed layer is painted over a control before the visitor scrolls`,
    ...swallowed.map((s) => `  ${s.covering} covers ${s.target} at ${s.at}`),
  ].join("\n");
}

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
    // The help launcher is a fixed button, and it only renders when the backend
    // says the bot is on. Forcing it on is what makes this spec see the page a
    // real visitor gets; see THE PAGE IS TESTED AS CONFIGURED above.
    if (path === "/api/support-bot/config") return route.fulfill({ json: { enabled: true } });
    return route.fulfill({ json: { success: true, rows: [], profiles: [], total: 0, searches: [], saved: [], messages: [], items: [] } });
  });
});

/** The planted layer both checks must catch: the size a third-party banner
 *  would be, at a z-index above every control the page has. */
async function plantOverlay(page: import("@playwright/test").Page) {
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

/* Two states a visitor keeps, and they reserve differently: with the install bar
   armed the page holds the taller strip, and after "Later" the bar is gone and
   the band shrinks back to what the tab bar and the help launcher need. A guard
   that only measured the armed state would pass over a page whose footer is
   under a fixed control the moment someone dismisses the prompt. */
const BAR_STATES = ["armed", "dismissed"] as const;

for (const lang of ["te", "en"] as const) {
  for (const { w, h } of WIDTHS) {
    for (const route of ROUTES) {
      for (const barState of BAR_STATES) {
      test(`no fixed element covers text: ${route} ${lang} @${w} ${barState}`, async ({ page }) => {
        await page.setViewportSize({ width: w, height: h });
        await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
        await page.goto(localeHref(route, lang), { waitUntil: "domcontentloaded" });
        await page.waitForTimeout(600);
        await settleAtEnd(page);

        if (barState === "dismissed") {
          // The visitor's "Later": the bar unmounts and the strip it reserved is
          // released with it, so the page gets shorter under the fixed controls.
          // Escape is the bar's own dismissal path, the same one "Later" takes.
          // Clicking "Later" is not usable as the fixture: the help pill paints
          // above the bar's own buttons at 1280 and intercepts the click, which
          // is a separate defect and not one this spec can act through.
          await page.keyboard.press("Escape");
          if (await page.getByTestId("pwa-install-bar").count()) {
            throw new Error("the install bar did not dismiss, so the dismissed state was never measured");
          }
          {
            await page.waitForTimeout(400);
            for (let i = 0; i < 2; i += 1) {
              await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
              await page.waitForTimeout(400);
            }
          }
        }

        if (PLANT_OVERLAY) await plantOverlay(page);

        const probe = await page.evaluate(PROBE);
        expect(probe.atBottom, `${route} ${lang} @${w}: could not reach the end of the document`).toBe(true);
        expect(probe.covers, explain(`${route} ${lang} @${w} ${barState}`, probe.covers)).toEqual([]);
      });
      }
    }
  }
}

/* THE ICON-ONLY PILL. Below 1440 the desktop support pill drops its visible
   label because the labelled pill (236px) is wider than the gutter the reading
   column leaves at 1024 (144px) and it ate 112px of the policy text. The label
   is the only thing allowed to go: the control must still announce itself, so
   this pins the accessible name at a width where nothing is written on it. An
   icon-only control that loses its name is an accessibility regression traded
   for a layout fix, and it is invisible to every coverage check in this file. */
test("the icon-only support pill still has an accessible name at 1024", async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 768 });
  await page.goto(localeHref("/privacy", "en"), { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1200);
  const pill = page.locator('aside[aria-label] a').first();
  const count = await pill.count();
  if (count === 0) test.skip(true, "no WhatsApp destination configured in this build");
  const name = (await pill.getAttribute("aria-label")) || "";
  expect(name.length, "the icon-only pill has no accessible name").toBeGreaterThan(10);
  expect(name.toLowerCase()).toContain("whatsapp");
  const box = await pill.boundingBox();
  expect(box!.width, "the pill is still wide enough to need the labelled layout").toBeLessThan(90);
});

/* THE FIRST PAINT, which neither loop above can see. Both of them call
   settleAtEnd() before probing, so they measure the last screen of the document
   and nothing else. At 390 the home search form's Min Age and Max Age selects sat
   100% under the tab bar at scroll 0, in both languages, and every test in this
   file was green because the probe had already scrolled them out from under it.
   A strip reserved at the end of the page only helps content at the end of the
   page, and a guard that only looks there cannot see a defect on the first one.
   Same probes, no scroll.
   It asserts on CONTROLS rather than on text, deliberately: the standard at the
   top of this file makes text that scrolls clear legal, so a text probe at scroll
   0 would fail every route for the tab bar sitting over body text. A control
   under a fixed layer at first paint is the reachability question, and it is the
   shape of the defect that was missed. */
for (const lang of ["te", "en"] as const) {
  for (const { w, h } of WIDTHS) {
    for (const route of ROUTES) {
      test(`no fixed layer covers a control at first paint: ${route} ${lang} @${w}`, async ({ page }) => {
        await page.setViewportSize({ width: w, height: h });
        await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
        await page.goto(localeHref(route, lang), { waitUntil: "domcontentloaded" });
        await page.waitForTimeout(1200);
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.waitForTimeout(200);
        const probe = await page.evaluate(TAP_PROBE);
        expect(probe.swallowed, firstPaintExplain(`${route} ${lang} @${w}`, probe.swallowed)).toEqual([]);
      });
    }
  }
}

/* The desktop band, where the two `hidden lg:*` controls are the only fixed
   elements on the page. Armed bar only: the install bar is a home-page, phone
   prompt and is not painted at these widths. */
for (const lang of ["te", "en"] as const) {
  for (const { w, h } of DESKTOP_WIDTHS) {
    for (const route of ROUTES) {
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

/* The tap half, over the same routes and widths. Armed bar only: the bar is the
   control that was being swallowed, and the dismissed state has no bar to aim
   at. */
for (const lang of ["te", "en"] as const) {
  for (const { w, h } of WIDTHS) {
    for (const route of ROUTES) {
      test(`no fixed layer swallows a tap aimed at a control: ${route} ${lang} @${w}`, async ({ page }) => {
        await page.setViewportSize({ width: w, height: h });
        await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
        await page.goto(localeHref(route, lang), { waitUntil: "domcontentloaded" });
        await page.waitForTimeout(600);
        await settleAtEnd(page);
        if (PLANT_OVERLAY) await plantOverlay(page);

        const probe = await page.evaluate(TAP_PROBE);
        expect(probe.atBottom, `${route} ${lang} @${w}: could not reach the end of the document`).toBe(true);
        const explainTaps = [
          `${route} ${lang} @${w}: a tap aimed at a control would be delivered to a fixed layer instead`,
          ...probe.swallowed.map((s) => `  ${s.target} at ${s.at} would receive the tap, not the control under it (${s.covering})`),
        ].join("\n");
        expect(probe.swallowed, explainTaps).toEqual([]);
      });
    }
  }
}

/* The scale half. A width query cannot see enlarged text, and the launcher's
   floating box grows with the text it covers (44px at 100%, 88px at 200%), so
   the switch is made from the measured root font. Both directions are asserted:
   at 100% the launcher floats and the page reserves its measured height; at
   200% it is in the page flow and covers nothing. */
for (const lang of ["te", "en"] as const) {
  for (const fontPct of [100, 200]) {
    test(`launcher follows the text scale: ${lang} @1280 font ${fontPct}%`, async ({ page }) => {
      await page.setViewportSize({ width: 1280, height: 800 });
      await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
      await page.goto(localeHref("/castes/reddy-bride-hyderabad", lang), { waitUntil: "domcontentloaded" });
      await page.waitForTimeout(1200);
      await page.evaluate((pct) => {
        document.documentElement.style.fontSize = `${pct}%`;
      }, fontPct);
      await page.waitForTimeout(700);
      await settleAtEnd(page);

      const state = await page.evaluate(() => {
        const pill = document.querySelector(".help-launcher") as HTMLElement | null;
        if (!pill) return null;
        const cs = getComputedStyle(pill);
        return {
          position: cs.position,
          height: Math.round(pill.getBoundingClientRect().height),
          reserve: getComputedStyle(document.documentElement).getPropertyValue("--help-pill-reserve").trim(),
          inFlowAttr: pill.getAttribute("data-in-flow"),
        };
      });
      expect(state, "the launcher did not render").not.toBeNull();

      if (fontPct === 100) {
        expect(state!.position, "at 100% text the launcher should still float").toBe("fixed");
        const reserve = parseFloat(state!.reserve);
        expect(
          reserve,
          `the page reserves ${state!.reserve || "nothing"} for a launcher ${state!.height}px tall`,
        ).toBeGreaterThanOrEqual(state!.height);
      } else {
        expect(state!.position, "at 200% text the launcher must leave the fixed layer").toBe("static");
        expect(state!.reserve, "an in-flow launcher should reserve no strip").toBe("");
        const probe = await page.evaluate(PROBE);
        expect(probe.covers, explain(`/castes ${lang} @1280 font 200%`, probe.covers)).toEqual([]);
      }
    });
  }
}

/** The guard's own teeth: a planted fixed layer over real body text must be
 *  reported with its element name and the words it covers. Without this, a
 *  probe that quietly stopped seeing anything would still be green. */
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
