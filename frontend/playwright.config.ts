import { defineConfig, devices } from "@playwright/test";
import {
  PROBE_APP_PORT,
  PROBE_BACKEND_URL,
  PROBE_BASE_URL,
  TOKEN_APP_PORT,
  TOKEN_BACKEND_PORT,
  TOKEN_BACKEND_URL,
  TOKEN_BASE_URL,
  INTERNAL_PROBE_TOKEN,
} from "./tests/probe-endpoints.mjs";

/**
 * Playwright configuration — responsive and accessibility QA.
 *
 * Running it requires a browser binary:
 *
 *   npx playwright install chromium
 *   npm run test:visual     # 8 viewports × key routes: overflow + screenshots
 *   npm run test:axe        # axe (WCAG 2.0/2.1 A + AA) + keyboard focus ring
 *
 * `npm run test:visual` / `npm run test:axe` skip with a clear message when no
 * browser is installed, so a checkout without binaries still passes locally;
 * set REQUIRE_VISUAL_TESTS=1 to make a missing browser a hard failure in CI.
 *
 * These runs cover this environment's rendering only. They are not evidence of
 * real-device behaviour — see DESIGN-SYSTEM.md for the manual QA matrix.
 */

const PORT = Number(process.env.VISUAL_PORT || 3100);
const baseURL = process.env.VISUAL_BASE_URL || `http://127.0.0.1:${PORT}`;
const startServer = process.env.VISUAL_NO_SERVER !== "1";
const productionServer = process.env.VISUAL_PRODUCTION === "1";

/**
 * Isolated test-only control-session verifier (see tests/fixtures/control-verifier.mjs).
 *
 * The dashboards check a control session server-side against `${BACKEND_URL}/api/control/me`.
 * CI has no backend and browser interception cannot answer a server-side check, so this
 * loopback verifier answers that single call for one synthetic, non-secret test token.
 * The app is pointed at it for this run only; nothing in src/ or the build knows it exists.
 */
// Deliberately not 8000: locale-not-found.spec.ts starts its own fake backend on
// 127.0.0.1:8000, which is the origin the
// production build bakes into its /api rewrites. The verifier answers a
// server-side fetch instead (BACKEND_URL at runtime), so it needs its own port.
const CONTROL_VERIFIER_PORT = Number(process.env.CONTROL_TEST_VERIFIER_PORT || 8077);
const controlVerifierOrigin = `http://127.0.0.1:${CONTROL_VERIFIER_PORT}`;
const controlVerifier = {
  command: `CONTROL_TEST_VERIFIER=1 CONTROL_TEST_VERIFIER_PORT=${CONTROL_VERIFIER_PORT} node tests/fixtures/control-verifier.mjs`,
  url: `${controlVerifierOrigin}/__control-test-verifier`,
  // Never reuse whatever happens to be listening: a stale server from an earlier
  // run would make a green result describe code that is not in this worktree.
  // Set VISUAL_REUSE_SERVER=1 deliberately when you know what is on the port.
  reuseExistingServer: process.env.VISUAL_REUSE_SERVER === "1",
  timeout: 30_000,
  stdout: "pipe" as const,
  stderr: "pipe" as const,
};

export default defineConfig({
  testDir: "./tests",
  timeout: 90_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["line"]],
  outputDir: "./artifacts/playwright-out",
  // Prove which server answered before any spec runs: a proof taken on the wrong
  // server is not a proof. See tests/global-setup.ts.
  globalSetup: "./tests/global-setup.ts",
  use: {
    baseURL,
    trace: "off",
    video: "off",
  },
  projects: [
    {
      name: "chromium",
      // The read-count probe runs in its own project, against its own app instance.
      testIgnore: /(profile-read-count|entity-404-token)\.spec\.ts$/,
      use: {
        ...devices["Desktop Chrome"],
        // Allow a pre-installed Chromium (CI image, sandbox) to be used instead
        // of Playwright's bundled build: PLAYWRIGHT_CHROMIUM_PATH=/path/to/chrome
        ...(process.env.PLAYWRIGHT_CHROMIUM_PATH
          ? { launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_PATH } }
          : {}),
      },
    },
    {
      // The read-count probe gets its own app instance, pointed at the stub backend the
      // spec starts, on ports shared through tests/probe-endpoints.mjs.
      //
      // Why a project and not a skip: a spec that skips when its environment is missing
      // is a check that cannot fail. Here the project starts both ends, so if the app
      // does not come up the spec FAILS, and the number it reports was measured on an
      // app that was pointed at the stub and nowhere else.
      name: "profile-read-count",
      testMatch: /profile-read-count\.spec\.ts$/,
      use: { ...devices["Desktop Chrome"], baseURL: PROBE_BASE_URL },
    },
    {
      // The same 404 contract, on an app instance whose INTERNAL_SNAPSHOT_TOKEN IS SET and
      // a fixture that demands the header. Without this project the header is a branch of
      // code nothing executes: the tokenless run would stay green whether or not the proxy
      // ever sent it, which is the failure mode that reaches production silently.
      name: "entity-404-token",
      testMatch: /entity-404-token\.spec\.ts$/,
      use: { ...devices["Desktop Chrome"], baseURL: TOKEN_BASE_URL },
    },
  ],
  ...(startServer
    ? {
        webServer: [
          controlVerifier,
          {
            // Bind to the same loopback host as baseURL so Next.js accepts dev assets.
            // The gate must start the server production starts. This build sets
            // output: "standalone", and Next 16 says plainly that `next start` does not
            // work in that configuration (dist/server/next.js: it warns and calls
            // createServer anyway, which is why the shards ran at all). Production runs
            // .next/standalone/server.js under pm2, so the gate runs the same file.
            //
            // The copy is the half that makes this a change rather than a one-liner: a
            // standalone tree has no public/ and no .next/static/, so without them every
            // visual spec would fail for the wrong reason. It is done here, in the same
            // shell that starts the server, so the two cannot drift.
            //
            // What was measured before this landed, and what was not:
            //   compared - 16 routes served from both modes (status, content-type,
            //   length, sha256): 14 byte-identical; /p/<id> and /org/<id> differ only
            //   in RSC flight module numbering, stable within a mode across three
            //   fetches each. That is the same renumbering that made the route
            //   capture/compare in #621 fail every flip, so a byte-comparison guard
            //   over an RSC page is unreliable and this is not one.
            //   compared - 4 of the 28 server-asserting specs (entity-404,
            //   profile-not-found-status, metadata-head-placement,
            //   robots-single-directive) in both modes: 22 expected, 9 unexpected,
            //   identical failed sets each; the 9 are harness-environmental, not
            //   mode-related.
            //   NOT measured - the other 24 server-asserting specs and the ~173
            //   client-interaction specs. Accepted risk: if the standalone server
            //   breaks one, CI goes red visibly on the change, which is cheaper than
            //   pre-empting it, and a red here is fixable rather than silent.
            command: productionServer
              ? `sh -c 'rm -rf .next/standalone/public .next/standalone/.next/static && cp -r public .next/standalone/ && mkdir -p .next/standalone/.next && cp -r .next/static .next/standalone/.next/ && PORT=${PORT} HOSTNAME=127.0.0.1 node .next/standalone/server.js'`
              : `npm run dev -- --hostname 127.0.0.1 --port ${PORT}`,
            url: baseURL,
            reuseExistingServer: process.env.VISUAL_REUSE_SERVER === "1",
            timeout: 180_000,
            // The page gate reads BACKEND_URL at request time. Point it at the
            // loopback verifier for this run; every other backend read still fails
            // the way it does in CI with no backend, because the verifier kills
            // those sockets.
            env: { BACKEND_URL: controlVerifierOrigin },
          },
          {
            // The read-count probe's own app instance, pointed at the stub backend its
            // spec starts, on ports shared through tests/probe-endpoints.mjs.
            //
            // This lives in the config-level array because playwright 1.63 wires up only
            // that one: a webServer declared on a project is accepted by the types and
            // never started (measured - the probe project ran against nothing and got
            // ECONNREFUSED). The project still owns testMatch and baseURL, so the spec
            // runs only here and against this instance.
            //
            // This entry is NOT unused: it starts on every gate run, including runs that
            // filter the probe project out, because a config-level webServer has no way to
            // be conditional on the selection. That is the price of the probe failing
            // rather than skipping when its app is missing, and it was accepted knowingly.
            command: productionServer
              ? `sh -c 'rm -rf .next/standalone/public .next/standalone/.next/static && cp -r public .next/standalone/ && mkdir -p .next/standalone/.next && cp -r .next/static .next/standalone/.next/ && PORT=${PROBE_APP_PORT} HOSTNAME=127.0.0.1 node .next/standalone/server.js'`
              : `npm run dev -- --hostname 127.0.0.1 --port ${PROBE_APP_PORT}`,
            url: PROBE_BASE_URL,
            reuseExistingServer: false,
            // 60s, not the 180s the main app entry allows: a standalone server that starts
            // in one to two seconds does not need three minutes, and 180s was read as a
            // timeout against the combined gate's 90s budget. The main app entry is
            // deliberately left at 180_000 - its budget was never the problem.
            timeout: 60_000,
            env: { BACKEND_URL: PROBE_BACKEND_URL },
          },
          {
            // The token-protected fixture: same script, INTERNAL_SNAPSHOT_TOKEN set, so its
            // internal probe route refuses a caller that does not present it.
            command: `CONTROL_TEST_VERIFIER=1 CONTROL_TEST_VERIFIER_PORT=${TOKEN_BACKEND_PORT} INTERNAL_SNAPSHOT_TOKEN=${INTERNAL_PROBE_TOKEN} node tests/fixtures/control-verifier.mjs`,
            url: `${TOKEN_BACKEND_URL}/__control-test-verifier`,
            reuseExistingServer: false,
            timeout: 30_000,
            stdout: "pipe" as const,
            stderr: "pipe" as const,
          },
          {
            // The app instance for that run: pointed at the token-protected fixture and given
            // the same token, so the proxy has something to send and the fixture demands it.
            command: productionServer
              ? `sh -c 'rm -rf .next/standalone/public .next/standalone/.next/static && cp -r public .next/standalone/ && mkdir -p .next/standalone/.next && cp -r .next/static .next/standalone/.next/ && PORT=${TOKEN_APP_PORT} HOSTNAME=127.0.0.1 INTERNAL_SNAPSHOT_TOKEN=${INTERNAL_PROBE_TOKEN} node .next/standalone/server.js'`
              : `INTERNAL_SNAPSHOT_TOKEN=${INTERNAL_PROBE_TOKEN} npm run dev -- --hostname 127.0.0.1 --port ${TOKEN_APP_PORT}`,
            url: TOKEN_BASE_URL,
            reuseExistingServer: false,
            timeout: 60_000,
            env: { BACKEND_URL: TOKEN_BACKEND_URL, INTERNAL_SNAPSHOT_TOKEN: INTERNAL_PROBE_TOKEN },
          },
        ],
      }
    : {}),
});
