import { localeHref } from "./locale-href";
import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

/**
 * Overlap audit v2 (temporary, task-scoped).
 *
 * Bottom-anchored fixed overlays (the mobile tab bar, the PWA install bar) are
 * the ones that can permanently hide content, so they get the strict test:
 * scroll to the real end of the document and check every interactive control
 * and text leaf that the overlay actually paints over (elementFromPoint at the
 * intersection centre confirms paint order).
 *
 * Top-anchored sticky headers are expected to have content scroll beneath them;
 * they are measured separately (header height, anchor/focus landings) rather
 * than counted as coverage failures.
 */

const WIDTHS = [
  { w: 320, h: 568 },
  { w: 390, h: 844 },
  { w: 768, h: 1024 },
  { w: 1280, h: 800 },
];

const ROUTES = [
  "/", "/matches", "/requests", "/pricing", "/me", "/register", "/login", "/biodata",
  "/vendors", "/safety", "/terms", "/privacy", "/refund", "/about", "/blog", "/events",
  "/porutham", "/compare", "/shortlist", "/saved-searches", "/second-marriage",
  "/pelli-choopulu", "/muhurtham", "/spotlight", "/castes", "/districts", "/channels",
  "/referral", "/referral/register", "/status", "/verify", "/growth", "/lagna-patrika",
  "/stories", "/offline", "/search", "/admin", "/control", "/control/login", "/owner",
  "/bureau", "/vendors/kit", "/vendors/register", "/vendors/campaign",
];

const TE_ROUTES = process.env.NO_TE === "1" ? new Set<string>() : new Set(["/", "/matches", "/register", "/pricing", "/me", "/requests", "/biodata", "/porutham", "/terms", "/vendors", "/safety", "/privacy"]);

/* LIVE=1 runs the same protocol against the deployed site instead of a local
   build: no API mocking, real content, real heights, and its own output
   directory so a live run can never inherit rows measured on a branch. */
const LIVE = process.env.LIVE === "1";

const OUT = path.resolve(process.cwd(), "artifacts", LIVE ? "overlap-live" : "overlap");
fs.mkdirSync(OUT, { recursive: true });

const MEASURE = () => {
  const vw = innerWidth, vh = innerHeight;
  const vis = (el: Element) => {
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "none" || parseFloat(cs.opacity || "1") < 0.05) return false;
    const r = el.getBoundingClientRect();
    return r.width > 2 && r.height > 2;
  };
  const describe = (el: Element) => {
    const tag = el.tagName.toLowerCase();
    const id = (el as HTMLElement).id ? "#" + (el as HTMLElement).id : "";
    const cn = typeof el.className === "string" && el.className.trim()
      ? "." + el.className.trim().split(/\s+/).slice(0, 3).join(".") : "";
    const t = (el.textContent || "").trim().replace(/\s+/g, " ").slice(0, 44);
    return `${tag}${id}${cn}${t ? ` "${t}"` : ""}`;
  };
  const rectOf = (el: Element) => {
    const r = el.getBoundingClientRect();
    return { top: r.top, left: r.left, right: r.right, bottom: r.bottom, w: r.width, h: r.height };
  };

  type Ov = { el: Element; r: ReturnType<typeof rectOf>; desc: string; pos: string; z: string; anchor: string };
  const overlays: Ov[] = [];
  for (const el of Array.from(document.querySelectorAll("body *"))) {
    const cs = getComputedStyle(el);
    if (cs.position !== "fixed" && cs.position !== "sticky") continue;
    if (cs.pointerEvents === "none") continue;
    if (el.getAttribute("aria-hidden") === "true") continue;
    if (el.closest("[aria-hidden='true']")) continue;
    if (!vis(el)) continue;
    const r = rectOf(el);
    if (r.bottom <= 0 || r.top >= vh || r.right <= 0 || r.left >= vw) continue;
    const anchor = r.top <= 2 ? "top" : r.bottom >= vh - 2 ? "bottom" : "floating";
    overlays.push({ el, r, desc: describe(el), pos: cs.position, z: cs.zIndex, anchor });
  }
  const inOverlay = (el: Element) => overlays.some(o => o.el === el || o.el.contains(el));

  type Tgt = { el: Element; r: ReturnType<typeof rectOf>; desc: string; kind: string };
  const targets: Tgt[] = [];
  const addTarget = (el: Element, kind: string) => {
    if (inOverlay(el) || !vis(el)) return;
    if (el.closest("[aria-hidden='true']")) return;
    const r = rectOf(el);
    if (r.bottom <= 0 || r.top >= vh || r.right <= 0 || r.left >= vw) return;
    targets.push({ el, r, desc: describe(el), kind });
  };
  const SEL = 'a[href],button,input,select,textarea,label,summary,img[alt],[role="button"],[role="link"],[role="tab"],[role="checkbox"],[role="radio"],[role="switch"],[role="textbox"]';
  for (const el of Array.from(document.querySelectorAll(SEL))) addTarget(el, "interactive");
  for (const el of Array.from(document.querySelectorAll("p,li,h1,h2,h3,h4,h5,h6,span,small,strong,em,div,td,th,dt,dd,figcaption,blockquote"))) {
    let own = false;
    for (const n of Array.from(el.childNodes)) if (n.nodeType === 3 && (n.textContent || "").trim().length > 1) own = true;
    if (!own) continue;
    if (parseFloat(getComputedStyle(el).fontSize) < 9) continue;
    addTarget(el, "text");
  }

  const hits: any[] = [];
  for (const t of targets) {
    for (const o of overlays) {
      if (o.anchor === "top") continue; // sticky header: content scrolls beneath it by design
      const ix = Math.min(t.r.right, o.r.right) - Math.max(t.r.left, o.r.left);
      const iy = Math.min(t.r.bottom, o.r.bottom) - Math.max(t.r.top, o.r.top);
      if (ix < 2 || iy < 2) continue;
      const area = Math.max(1, (t.r.right - t.r.left) * (t.r.bottom - t.r.top));
      const frac = (ix * iy) / area;
      if (frac < 0.02) continue;
      /* Hit-test the target's own centre, not the intersection's centre: a
         control whose middle is painted over is unusable, and that is the rule
         the gate in fixed-overlay-clearance.spec.ts asserts. The intersection
         centre is more forgiving and missed the back-to-top button covering the
         last district checkbox on /matches. */
      const cx = t.r.left + (t.r.right - t.r.left) / 2;
      const cy = t.r.top + (t.r.bottom - t.r.top) / 2;
      const top = document.elementFromPoint(cx, cy);
      const covered = !!top && (top === o.el || o.el.contains(top));
      if (!covered) continue;
      hits.push({
        overlay: o.desc, overlayAnchor: o.anchor, overlayZ: o.z,
        target: t.desc, kind: t.kind,
        coveredFraction: +frac.toFixed(3), overlapPx: +iy.toFixed(1),
        point: [Math.round(cx), Math.round(cy)],
      });
    }
  }
  const seen = new Set<string>();
  const uniq = hits.filter(h => { const k = h.overlay + "|" + h.target; if (seen.has(k)) return false; seen.add(k); return true; });

  const bottomOverlays = overlays.filter(o => o.anchor === "bottom");
  const lowestOverlayTop = bottomOverlays.length ? Math.min(...bottomOverlays.map(o => o.r.top)) : null;
  let contentBottom = 0, contentBottomDesc = "";
  for (const t of targets) if (t.r.bottom > contentBottom) { contentBottom = t.r.bottom; contentBottomDesc = t.desc; }
  const nav = document.querySelector(".mobile-bottom-nav") as HTMLElement | null;
  const header = document.querySelector("header.brand-header") as HTMLElement | null;
  return {
    innerWidth: vw, innerHeight: vh,
    scrollY: Math.round(scrollY),
    docScrollHeight: Math.round(document.documentElement.scrollHeight),
    atBottom: Math.abs(scrollY + vh - document.documentElement.scrollHeight) < 2,
    overlays: overlays.map(o => ({ desc: o.desc, pos: o.pos, z: o.z, anchor: o.anchor, rect: { top: Math.round(o.r.top), bottom: Math.round(o.r.bottom), h: Math.round(o.r.h) } })),
    hits: uniq,
    lowestOverlayTop: lowestOverlayTop === null ? null : Math.round(lowestOverlayTop),
    contentBottom: Math.round(contentBottom),
    contentBottomDesc,
    clearance: lowestOverlayTop === null ? null : Math.round(lowestOverlayTop - contentBottom),
    bodyPadBottom: getComputedStyle(document.body).paddingBottom,
    navHeight: nav ? Math.round(nav.getBoundingClientRect().height) : null,
    navTapBottoms: nav ? Array.from(nav.querySelectorAll("a")).map(a => Math.round(a.getBoundingClientRect().bottom)) : [],
    headerHeight: header ? Math.round(header.getBoundingClientRect().height) : null,
    headerVar: getComputedStyle(document.documentElement).getPropertyValue("--header-h").trim(),
    scrollPaddingTop: getComputedStyle(document.documentElement).scrollPaddingTop,
  };
};

async function settle(page: any) {
  await page.waitForLoadState("domcontentloaded");
  await page.evaluate(() => (document as any).fonts?.ready);
  await page.waitForTimeout(250);
  await page.evaluate(() => { window.scrollTo(0, document.documentElement.scrollHeight); });
  await page.waitForTimeout(250);
  await page.evaluate(() => { window.scrollTo(0, document.documentElement.scrollHeight); });
  await page.waitForTimeout(250);
}

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  if (LIVE) return;
  await page.route("**/api/**", (r: any) => {
    const p = new URL(r.request().url()).pathname;
    if (p === "/api/auth/verify") return r.fulfill({ json: { valid: true, tsap_id: "LONGMEMBER1234567890123" } });
    return r.fulfill({ json: { success: true, rows: [], profiles: [], total: 0, searches: [], saved: [], messages: [], items: [] } });
  });
});

test("overlap sweep", async ({ page }) => {
  test.setTimeout(45 * 60 * 1000);
  const prior = !LIVE && fs.existsSync(path.join(OUT, "audit.json")) ? JSON.parse(fs.readFileSync(path.join(OUT, "audit.json"), "utf8")) : [];
  const results: any[] = prior;
  const allFailures: any[] = [];
  const done = new Set<string>(prior.map((r: any) => `${r.lang}|${r.route}|${r.width}`));
  const jobs: Array<{ route: string; lang: string }> = [];
  for (const route of ROUTES) {
    jobs.push({ route, lang: "en" });
    if (TE_ROUTES.has(route)) jobs.push({ route, lang: "te" });
  }
  for (const { route, lang } of jobs) {
    for (const { w, h } of WIDTHS) {
      if (done.has(`${lang}|${route}|${w}`)) continue;
      await page.setViewportSize({ width: w, height: h });
      let status: number | null = null;
      try {
        const resp = await page.goto(localeHref(route, lang), { waitUntil: "domcontentloaded", timeout: 60000 });
        status = resp ? resp.status() : null;
      } catch { status = -1; }
      await settle(page);
      const m: any = await page.evaluate(MEASURE);
      const fails = m.hits;
      results.push({ route, lang, width: w, status, failCount: fails.length, ...m });
      fs.writeFileSync(path.join(OUT, "audit.json"), JSON.stringify(results, null, 1));
      const line = `${lang} ${route} @${w} status=${status} navH=${m.navHeight} bodyPad=${m.bodyPadBottom} clearance=${m.clearance} fails=${fails.length}`;
      console.log(line);
      if (fails.length) {
        console.log(`  FAIL ` + JSON.stringify(fails.slice(0, 3)));
        allFailures.push({ route, lang, width: w, hits: fails });
        await page.screenshot({ path: path.join(OUT, `FAIL-${lang}-${route.replace(/\W+/g, "_")}-${w}.png`) });
      }
    }
  }
  fs.writeFileSync(
    path.join(OUT, "summary.json"),
    JSON.stringify({ ran_at: new Date().toISOString(), rows: results.length, routes: [...new Set(results.map((r: any) => r.route))].length, failures: allFailures }, null, 1),
  );
  console.log(`SWEEP DONE rows=${results.length} routes=${new Set(results.map((r: any) => r.route)).size} failures=${allFailures.length}`);
  // Exit non-zero on any covered content so a post-cutover script can act on it.
  expect(allFailures, "fixed or sticky elements covered content").toEqual([]);
});
