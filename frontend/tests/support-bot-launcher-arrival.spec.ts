import { test, expect } from "@playwright/test";

/**
 * The help launcher's arrival, measured in the browser rather than read out of the source.
 *
 * The launcher is gated on /api/support-bot/config: the slot div is in the server HTML and the
 * button only renders once the answer says `enabled`. Until 2026-12-24 that answer was asked for
 * behind a hardcoded 1,500 ms timer, so every page spent 1,500 ms plus a round trip with no
 * launcher on it. This spec hooks the page's own setTimeout and fetch before any app code runs
 * and measures the gap between the component going live and the question being asked.
 *
 * Budget: 1,000 ms. On the live release (7059c99, phone rig: 390x844 DPR2, 1.6 Mbps, 150 ms,
 * 4x CPU) that gap measured 1,500-1,900 ms; with the timer gone the effect asks as it runs,
 * tens of milliseconds locally and 278-375 ms on that rig between hydration and the effect
 * running. 1,000 ms sits between the two with room for a slower machine.
 */

const CONFIG = JSON.stringify({
  success: true,
  enabled: true,
  support_email: "",
  chips: ["register", "plans", "referral", "safety", "human"],
});

test("the launcher asks whether the bot is on as soon as it is live, not after a timer", async ({ page }) => {
  await page.route("**/api/support-bot/config", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: CONFIG }),
  );

  await page.addInitScript(() => {
    const probe: {
      timers: { delay: number; at: number }[];
      cfg: { start: number; end: number | null } | null;
      slot: number | null;
      live: number | null;
      btn: number | null;
    } = ((window as unknown as { __launcherProbe: unknown }).__launcherProbe = {
      timers: [],
      cfg: null,
      slot: null,
      live: null,
      btn: null,
    }) as never;

    const isConfig = (url: string) => /\/api\/support-bot\/config/.test(url);

    const realSetTimeout = window.setTimeout;
    window.setTimeout = function (handler: TimerHandler, delay?: number, ...rest: unknown[]) {
      if (typeof delay === "number" && delay >= 500) probe.timers.push({ delay, at: Math.round(performance.now()) });
      return realSetTimeout(handler, delay, ...(rest as []));
    } as typeof window.setTimeout;

    const realFetch = window.fetch;
    window.fetch = function (input: RequestInfo | URL, ...rest: unknown[]) {
      const url = input && typeof input === "object" && "url" in input ? String(input.url) : String(input);
      if (isConfig(url) && !probe.cfg) probe.cfg = { start: Math.round(performance.now()), end: null };
      return realFetch.call(window, input as RequestInfo, ...(rest as [])).then((response) => {
        if (isConfig(url) && probe.cfg && probe.cfg.end === null) probe.cfg.end = Math.round(performance.now());
        return response;
      });
    } as typeof window.fetch;

    const hasFiber = (el: Element | null) =>
      !!el && Object.keys(el).some((key) => key.startsWith("__reactFiber"));
    const tick = () => {
      const slot = document.querySelector("[data-support-bot-slot]");
      if (slot && probe.slot === null) probe.slot = Math.round(performance.now());
      if (slot && hasFiber(slot) && probe.live === null) probe.live = Math.round(performance.now());
      if (slot && slot.querySelector("button") && probe.btn === null) probe.btn = Math.round(performance.now());
      if (performance.now() < 30_000) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });

  await page.goto("/");
  await page.waitForFunction(
    () => (window as unknown as { __launcherProbe: { btn: number | null } }).__launcherProbe.btn !== null,
    undefined,
    { timeout: 30_000 },
  );
  await expect(page.locator("[data-support-bot-slot] button")).toBeVisible();
  const probe = await page.evaluate(() => (window as unknown as { __launcherProbe: unknown }).__launcherProbe as {
    timers: { delay: number; at: number }[];
    cfg: { start: number; end: number | null };
    slot: number | null;
    live: number | null;
    btn: number;
  });

  // Anchor on the component being live (its slot carries a React fiber); fall back to the slot
  // existing if a build ever stops attaching one.
  const anchor = probe.live ?? probe.slot;
  expect(anchor, "the support-bot slot never went live in the browser").not.toBeNull();
  expect(probe.cfg, "the launcher never asked for /api/support-bot/config").not.toBeNull();

  const askedAfterLive = probe.cfg.start - (anchor as number);
  const paintedAfterAnswer = probe.btn - (probe.cfg.end as number);
  const blocking = probe.timers.filter(
    (timer) => timer.delay >= 1000 && timer.delay <= 2000 && timer.at <= probe.cfg.start,
  );

  // The numbers first, so a failure states the gap it measured rather than only that it is over.
  expect(askedAfterLive, `config requested ${askedAfterLive} ms after the component went live`).toBeLessThan(1000);
  // Nothing in the 1-2 s band ran in front of the fetch. A timer of that length here is the
  // defect: it holds the question back and the button with it. Longer timers elsewhere on the
  // page are not this spec's business, and the 1-2 s band keeps it that way.
  expect(blocking, "a one-to-two second timer ran before the config was requested").toEqual([]);
  // And the answer is used without another wait once it lands.
  expect(paintedAfterAnswer, `button painted ${paintedAfterAnswer} ms after the config answered`).toBeLessThan(1000);
  console.log(
    `launcher arrival: asked ${askedAfterLive} ms after the component went live, ` +
      `painted ${paintedAfterAnswer} ms after the answer, blocking timers ${blocking.length}`,
  );
});
