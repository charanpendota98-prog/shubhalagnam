import { defineConfig, devices } from "@playwright/test";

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
  reporter: [["list"]],
  outputDir: "./artifacts/playwright-out",
  use: {
    baseURL,
    trace: "off",
    video: "off",
  },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        // Allow a pre-installed Chromium (CI image, sandbox) to be used instead
        // of Playwright's bundled build: PLAYWRIGHT_CHROMIUM_PATH=/path/to/chrome
        ...(process.env.PLAYWRIGHT_CHROMIUM_PATH
          ? { launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_PATH } }
          : {}),
      },
    },
  ],
  ...(startServer
    ? {
        webServer: [
          controlVerifier,
          {
            // Bind to the same loopback host as baseURL so Next.js accepts dev assets.
            command: productionServer
              ? `npm run start -- --hostname 127.0.0.1 --port ${PORT}`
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
        ],
      }
    : {}),
});
