import { defineConfig, devices } from "@playwright/test";
import { existsSync } from "node:fs";
import { join } from "node:path";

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
/**
 * Which server the gate starts, and why the production one is the default.
 *
 * Until 22 December 2026 this defaulted to `next dev` unless VISUAL_PRODUCTION=1,
 * and no sweep script set it. The frames from that night were real and described a
 * build that does not ship - a dev server is a different renderer, a different
 * bundle and a different set of runtime errors from the thing members load. So the
 * production build is the default path and a dev server is an explicit opt-in,
 * VISUAL_DEV_SERVER=1, which announces itself on every run: a dev frame must never
 * be mistaken for production evidence.
 *
 * It fails closed. A value that is neither true nor false throws here, at config
 * load, instead of silently choosing a server - the silent choice is the bug this
 * fixes, and a typo in a variable is exactly how it would come back.
 */
const asBool = (name: string, value: string | undefined): boolean | undefined => {
  if (value === undefined) return undefined;
  if (/^(1|true)$/i.test(value)) return true;
  if (/^(0|false)$/i.test(value)) return false;
  throw new Error(
    `${name}=${JSON.stringify(value)} is not a boolean. Use 1/0 or true/false. ` +
      "The visual gate will not guess which server you meant.",
  );
};
const devServerRequested =
  asBool("VISUAL_DEV_SERVER", process.env.VISUAL_DEV_SERVER) === true ||
  // Kept so an existing VISUAL_PRODUCTION=0 keeps working, loudly.
  asBool("VISUAL_PRODUCTION", process.env.VISUAL_PRODUCTION) === false;
const productionServer = !devServerRequested;
if (devServerRequested) {
  console.warn(
    "\n*** VISUAL_DEV_SERVER: this run starts `next dev`, NOT the production build.\n" +
      "*** Frames and numbers from it are NOT production evidence; say which server\n" +
      "*** produced them in the report.\n",
  );
}
if (productionServer && startServer && !existsSync(join(process.cwd(), ".next", "standalone", "server.js"))) {
  throw new Error(
    "The visual gate starts the production build by default and .next/standalone/server.js is missing.\n" +
      "Run `npm run build` first. If you deliberately want the dev server, set VISUAL_DEV_SERVER=1 -\n" +
      "that run is not production evidence.",
  );
}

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
        ],
      }
    : {}),
});
