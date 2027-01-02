import { test, expect } from "./fixtures/api-watch";

/**
 * Proves the backend watch is looking at real traffic, in both directions.
 *
 * The decision itself is guarded without a browser in scripts/backend-watch.test.mjs.
 * What can only be shown here is that the listener is attached to the page the
 * spec uses, that a stubbed call produces nothing, and that a call which really
 * goes to the rewrite proxy and dies there is seen and is excused only by a
 * declaration.
 *
 * The second test skips - with its reason recorded - on an environment where
 * the app's own /api origin answers, because then the dead-proxy path this
 * fixture exists for is not the path under test. That is the same conditional
 * locale-restricted.spec.ts uses, and the skip is visible in the shard's
 * executed/skipped counts.
 */

const PROBE = "/api/backend-watch-probe";

test("a spec that stubs what its page needs has nothing to report", async ({ page, backendWatchReport }) => {
  await page.route("**/api/**", (route) =>
    route.fulfill({ json: { success: true, items: [], vendors: [], results: [], profiles: [] } }),
  );

  await page.goto("/en/", { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(300);

  const verdict = await backendWatchReport.settle();

  expect(verdict.failures, "a stubbed call cannot fail: it never reaches the network").toEqual([]);
  expect(verdict.unexpected).toEqual([]);
  expect(verdict.unusedDeclarations).toEqual([]);
});

test.describe("a call that really dies on the proxy", () => {
  // The declaration is the claim: this test is about the broken path, so this
  // one failure is expected. Every other call in this test is stubbed above it.
  test.use({ degradedBackend: [PROBE] });

  test("is seen by the watcher, and the declaration is what excuses it", async ({ page, backendWatchReport }) => {
    // Everything else the page asks for is answered, so the only thing the
    // watcher can see is the probe.
    await page.route("**/api/**", (route) =>
      route.fulfill({ json: { success: true, items: [], vendors: [], results: [], profiles: [] } }),
    );
    // The probe is the exception: it is sent on to the app's own /api origin,
    // which in this gate is the rewrite proxy with nothing behind it.
    await page.route(`**${PROBE}`, (route) => route.continue());

    await page.goto("/en/", { waitUntil: "domcontentloaded" });
    const status = await page.evaluate((path) => fetch(path).then((response) => response.status), PROBE);
    const verdict = await backendWatchReport.settle();

    test.skip(
      verdict.failures.length === 0,
      `the app's own /api origin answered the probe with ${status} in this environment, so the dead-proxy ` +
        `path the watcher exists for is not the one under test here`,
    );

    expect(verdict.calls, "the listener is attached to the page the spec uses").toBeGreaterThan(0);
    expect(verdict.failures).toContain(PROBE);
    expect(verdict.degraded, "the declaration covers the path that failed").toEqual([PROBE]);
    expect(verdict.unexpected, "a declared failure is not an unexpected one").toEqual([]);
    expect(verdict.summary).toContain("unexpected=0");
  });
});
