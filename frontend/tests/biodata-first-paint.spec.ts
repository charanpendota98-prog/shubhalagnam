import { localeHref } from "./locale-href";
import { test, expect } from './fixtures/api-stub-guard';

/**
 * First-paint regression check for the biodata preview at phone width.
 *
 * The preview canvas is authored at 800px because that is the export target, and
 * it is scaled down to the host by an effect. The server HTML cannot know the
 * host width, so whatever it carries is what the browser paints before
 * hydration. It used to carry scale(1): on a 390px phone that painted the top
 * 46% of the document at full size inside a 366px box for the whole hydration
 * window (measured 272ms to 1629ms on an ordinary load, and still wrong at the
 * first sample under 4x CPU and a slow network) and then snapped to fit.
 *
 * Two assertions, one for each way of seeing it:
 *  1. With JavaScript off, the preview must not paint an oversized card — that
 *     is exactly the pre-hydration paint, with nothing to blur the result.
 *  2. With JavaScript on, no painted frame may show the wrapper wider than its
 *     host, sampled every animation frame from the first one after load.
 */

const W = 390, H = 844;

/** Samples every animation frame: wrapper width vs host width, and whether the
 *  canvas is actually painted at that moment (hit-tested at a point inside the
 *  host, which is false for a hidden element). */
const SAMPLE = () => {
  const out: Array<{ t: number; hostW: number; scaledW: number; painted: boolean }> = [];
  (window as any).__frames = out;
  const t0 = performance.now();
  const tick = () => {
    const host = document.querySelector(".biodata-preview-host") as HTMLElement | null;
    const scaled = document.querySelector(".biodata-preview-scaled") as HTMLElement | null;
    const canvas = scaled?.querySelector("[data-biodata-canvas]") as HTMLElement | null;
    if (host && scaled) {
      // Put the preview on screen as soon as it exists, the way a visitor who
      // scrolled to it has it, so "painted" means something.
      if (!(window as any).__scrolled) {
        (window as any).__scrolled = true;
        host.scrollIntoView({ block: "start", behavior: "instant" as ScrollBehavior });
      }
      let painted = false;
      if (canvas) {
        const hr = host.getBoundingClientRect();
        const cx = hr.left + Math.min(60, hr.width / 2);
        const cy = hr.top + Math.min(60, hr.height / 2);
        if (cx >= 0 && cy >= 0 && cx <= innerWidth && cy <= innerHeight) {
          const hit = document.elementFromPoint(cx, cy);
          painted = !!hit && (hit === canvas || canvas.contains(hit));
        }
      }
      out.push({
        t: Math.round(performance.now() - t0),
        hostW: Math.round(host.clientWidth),
        scaledW: Math.round(scaled.getBoundingClientRect().width),
        painted,
      });
    }
    if (performance.now() - t0 < 4000) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
};

test("biodata preview paints nothing oversized before the fit is measured", async ({ browser }) => {
  // 1. The server HTML, with no hydration at all.
  const noJs = await browser.newContext({ viewport: { width: W, height: H }, javaScriptEnabled: false });
  const page = await noJs.newPage();
  await page.goto(localeHref("/biodata", "en"), { waitUntil: "load" });
  await page.waitForTimeout(400);
  const server = await page.evaluate(() => {
    const host = document.querySelector(".biodata-preview-host") as HTMLElement | null;
    const scaled = document.querySelector(".biodata-preview-scaled") as HTMLElement | null;
    const canvas = scaled?.querySelector("[data-biodata-canvas]") as HTMLElement | null;
    const hr = host?.getBoundingClientRect();
    const hit = hr && canvas ? document.elementFromPoint(hr.left + 40, hr.top + 8) : null;
    return {
      hostHeight: hr ? Math.round(hr.height) : null,
      scaledWidth: scaled ? Math.round(scaled.getBoundingClientRect().width) : null,
      canvasPainted: !!hit && !!canvas && (hit === canvas || canvas.contains(hit)),
      visibility: scaled ? getComputedStyle(scaled).visibility : null,
      readyFlag: scaled ? scaled.getAttribute("data-preview-ready") : null,
    };
  });
  await noJs.close();
  console.log("SERVER_HTML " + JSON.stringify(server));
  // Viewport-independent: the server HTML must mark the un-fitted preview as
  // not paintable, so no scroll position or hydration timing can show the 800px
  // canvas at the wrong size.
  expect(server.readyFlag, "the server HTML does not mark the preview as not yet fitted").toBe("false");
  expect(server.visibility, "the un-fitted preview is painted (visibility is not hidden)").toBe("hidden");
  expect(server.canvasPainted, "the un-hydrated page paints the 800px canvas").toBe(false);

  // 2. A real load, sampled every frame.
  const context = await browser.newContext({ viewport: { width: W, height: H } });
  const live = await context.newPage();
  await live.addInitScript(SAMPLE);
  await live.goto(localeHref("/biodata", "en"), { waitUntil: "commit" });
  await live.waitForTimeout(2500);
  const frames: Array<{ t: number; hostW: number; scaledW: number; painted: boolean }> =
    await live.evaluate(() => (window as any).__frames || []);
  await context.close();

  const paintedOversized = frames.filter(f => f.painted && f.scaledW > f.hostW + 1);
  const fitted = frames.filter(f => f.scaledW <= f.hostW + 1 && f.scaledW > 0);
  console.log(
    `FRAMES total=${frames.length} paintedOversized=${paintedOversized.length} fitted=${fitted.length} ` +
    `firstPaintedOversized=${paintedOversized.length ? JSON.stringify(paintedOversized[0]) : "none"}`,
  );
  expect(frames.length, "no frames were sampled").toBeGreaterThan(5);
  expect(paintedOversized, "a painted frame showed the preview wider than its host").toEqual([]);
  expect(fitted.length, "the preview never reached its fitted width").toBeGreaterThan(0);
});
