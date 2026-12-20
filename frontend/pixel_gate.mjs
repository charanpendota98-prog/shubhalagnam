/**
 * The validity gate for every browser measurement in this folder.
 *
 * A page whose client chunks do not match its HTML cannot hydrate, so no
 * handler runs and every click silently does nothing. That produced two
 * confident wrong answers in one morning. Nothing may be measured on a page
 * until all four checks pass:
 *   1. .next was rebuilt from empty before the server started (checked by the
 *      runner, recorded in the returned reasons),
 *   2. no websocket to _next/hmr - a production page that opens an HMR socket
 *      is not a production page,
 *   3. the page's own hydration marker is true (where the page has one),
 *   4. every /_next/static response is 200.
 * A failed gate returns ok:false with the reasons; the caller must report the
 * run as invalid rather than as a finding about the site.
 */
export async function openValidatedPage(browser, url, opts = {}) {
  const { viewport = { width: 390, height: 844 }, locale = "en-IN", readyMarker = null, timeout = 45000 } = opts;
  const ctx = await browser.newContext({ viewport, locale });
  const page = await ctx.newPage();
  const reasons = [];
  const consoleLines = [];
  let hmr = 0;
  let badChunks = 0;
  page.on("console", (m) => {
    const text = m.text();
    consoleLines.push(`${m.type()}: ${text.slice(0, 200)}`);
    if (/ws:\/\/[^\s]*_next\/hmr/.test(text)) hmr += 1;
  });
  page.on("websocket", (ws) => {
    if (/_next\/hmr/.test(ws.url())) hmr += 1;
  });
  page.on("response", (r) => {
    if (r.url().includes("/_next/static/") && r.status() >= 400) badChunks += 1;
  });
  await page.goto(url, { waitUntil: "networkidle", timeout }).catch((e) => reasons.push("navigation: " + e.message.slice(0, 120)));
  await page.waitForTimeout(1500);
  if (hmr > 0) reasons.push(`hmr websocket seen (${hmr}) - this is a dev bundle, not a production page`);
  if (badChunks > 0) reasons.push(`${badChunks} /_next/static responses failed`);
  if (readyMarker) {
    const ready = await page.evaluate((m) => window[m] === true, readyMarker).catch(() => false);
    if (!ready) reasons.push(`hydration marker ${readyMarker} is not true`);
  }
  const ok = reasons.length === 0;
  return { ctx, page, ok, reasons, consoleLines };
}

/**
 * Refuse to start a measurement run on a port something else already holds.
 *
 * An orphaned dev server on 3010 answered every request of a "production" run
 * this morning: next start printed EADDRINUSE, the old dev bundle served the
 * page, and every click silently did nothing. The first EADDRINUSE was the
 * whole answer and it went unnoticed. Now it stops the run before the build.
 */
export async function assertPortFree(port, host = "127.0.0.1") {
  const net = await import("node:net");
  return new Promise((resolve) => {
    const socket = net.connect({ port, host }, () => { socket.destroy(); resolve({ free: false, reason: `port ${port} is already in use - something is listening that this run did not start` }); });
    socket.on("error", () => { socket.destroy(); resolve({ free: true }); });
    socket.setTimeout(1500, () => { socket.destroy(); resolve({ free: true }); });
  });
}
