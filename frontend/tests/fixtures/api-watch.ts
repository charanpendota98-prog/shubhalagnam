/**
 * Watches the app's own API calls and fails the test when one of them hit the
 * dead proxy instead of an answer.
 *
 * WHY
 * This gate runs an app with no backend on purpose: the build bakes its `/api`
 * rewrite to http://127.0.0.1:8000, nothing listens there, and the control
 * verifier on 8077 answers six shapes and 404s the rest deliberately. A spec
 * that needs data stubs it at the browser; a spec that needs nothing gets a page
 * built from the failure state. Until now nothing said which of the two a green
 * was. shard 5 of run 53020971376 is the measurement: 313 passed while
 * /api/vendors?limit=12, /api/meta/home-stats, /api/ads and /api/auth/verify
 * were refused for the whole run, and the home page those specs measured was
 * telling visitors there were no vendor listings.
 *
 * So: every test now reports what its app's API calls did. A call that came back
 * 500 (what Next's rewrite proxy answers when its target refuses) fails the test
 * unless the test declared that path as deliberately broken, and every test
 * records one annotation - `app-api calls=N proxy-failures=M declared=D
 * unexpected=0` - so a shard can print "313 ran, 0 unexpected backend failures"
 * from the JSON report instead of "313 green".
 *
 * A TEST THAT CAN ONLY FAIL WHEN THE TEMPLATE CHANGES IS NOT A TEST OF THE PAGE.
 * This fixture cannot see that shape: a server-rendered page that swallows a
 * failed read and prints a sentence in place of the data is a 200 with no
 * browser request at all. tests/caste-hub-snapshot-fallback.spec.ts is the
 * content check for that case, and it exists because every string
 * caste-hub-copy-language asserts is template copy that renders in all four
 * snapshot states, which is why it passed on 152 pages whose community count
 * said it was unavailable.
 *
 * HOW TO USE IT
 * Nothing to do for a spec that stubs what it needs - a stubbed call never
 * reaches the network, so the watcher has nothing to see. A spec that is about
 * the broken path declares it, once, with a reason in its own words:
 *
 *   test.use({ degradedBackend: ["/api/owner/summary"] });
 *
 * A declaration that covers nothing fails the test too, because a stale
 * exemption is not a pass.
 */
import { test as base } from "@playwright/test";
import { summarise } from "./backend-watch.mjs";

export * from "@playwright/test";

/** One response the page received. Only the two fields the decision needs. */
export type BackendWatchRecord = { url: string; status: number };

type BackendWatchState = { origin: string; records: BackendWatchRecord[] };

export type BackendWatchReport = {
  /** Wait for in-flight requests to settle, then judge what was recorded so far. */
  settle: () => Promise<ReturnType<typeof summarise>>;
};

type Fixtures = {
  /** Paths this test expects to fail because the test is about the broken path. */
  degradedBackend: string[];
  backendWatch: void;
  backendWatchReport: BackendWatchReport;
  backendWatchState: BackendWatchState;
};

export const test = base.extend<Fixtures>({
  degradedBackend: [[], { option: true }],

  backendWatchState: async ({ page, baseURL }, use) => {
    // The app's own origin, per project: the probe project runs on its own port.
    const origin = new URL(baseURL || "http://127.0.0.1:3100").origin;
    const records: BackendWatchRecord[] = [];
    page.on("response", (response) => {
      records.push({ url: response.url(), status: response.status() });
    });
    await use({ origin, records });
  },

  backendWatch: [
    async ({ backendWatchState, degradedBackend }, use, testInfo) => {
      await use();

      // A test that skipped itself part-way has nothing to report about the page.
      if (testInfo.expectedStatus === "skipped") return;

      const verdict = summarise(backendWatchState.records, {
        appOrigin: backendWatchState.origin,
        declared: degradedBackend,
      });

      // Recorded even when clean: this is the line a shard counts.
      testInfo.annotations.push({ type: "backend-watch", description: verdict.summary });

      if (verdict.message) {
        throw new Error(`[backend-watch] ${testInfo.title}\n${verdict.message}`);
      }
    },
    { auto: true },
  ],

  backendWatchReport: async ({ page, backendWatchState, degradedBackend }, use) => {
    const judge = () =>
      summarise(backendWatchState.records, {
        appOrigin: backendWatchState.origin,
        declared: degradedBackend,
      });
    await use({
      settle: async () => {
        // Give a request the page just fired a chance to come back. The watcher
        // fails on what it saw, so waiting is only about not missing the answer.
        await page.waitForLoadState("networkidle", { timeout: 5_000 }).catch(() => {});
        await page.waitForTimeout(100);
        return judge();
      },
    });
  },
});
