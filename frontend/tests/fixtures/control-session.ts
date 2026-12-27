/**
 * ISOLATED TEST FIXTURE — browser QA only. Not application code.
 *
 * Gives one spec the synthetic control session that tests/fixtures/control-verifier.mjs
 * accepts, so the real server-side gate in src/lib/control-page.ts passes for the
 * right reason. Nothing here changes the gate, the cookie name, the session format
 * or a secret: the browser sends the same HttpOnly cookie production sends, and the
 * verifier decides whether the value is the synthetic one.
 *
 * Opt-in per spec on purpose. A spec that never calls grantControlSession() is
 * still signed out, which is how the gate's negative cases keep proving the gate
 * still blocks.
 */
import type { Page } from "@playwright/test";

export const SYNTHETIC_CONTROL_SESSION = "synthetic-control-session-not-a-credential";

/**
 * The second named token, for a backend that FAILS to answer rather than refusing: the verifier
 * answers 500 for it, so the gate's third state ("unknown") is what the browser sees. Same
 * non-secret value as control-verifier.mjs; scripts/control-session-fixture.test.mjs asserts the
 * two files agree.
 */
export const SYNTHETIC_CONTROL_SESSION_UNAVAILABLE = "synthetic-control-session-backend-down";

/** Same resolution the page gate uses, so the fixture cannot drift from it. */
export const CONTROL_SESSION_COOKIE = process.env.CONTROL_COOKIE_NAME || "mv_control_session";

const VERIFIER_ORIGIN = `http://127.0.0.1:${Number(process.env.CONTROL_TEST_VERIFIER_PORT || 8077)}`;

let probed: Promise<void> | null = null;

async function probeVerifier(): Promise<void> {
  let status = 0;
  try {
    const res = await fetch(`${VERIFIER_ORIGIN}/api/control/me`, {
      headers: { cookie: `${CONTROL_SESSION_COOKIE}=${SYNTHETIC_CONTROL_SESSION}` },
    });
    status = res.status;
  } catch (error) {
    throw new Error(
      `The control test verifier is not answering on ${VERIFIER_ORIGIN}. ` +
        `The browser suite starts it automatically (tests/fixtures/control-verifier.mjs); ` +
        `if something else already holds port ${VERIFIER_ORIGIN.split(":").pop()}, stop it or set ` +
        `CONTROL_TEST_VERIFIER_PORT and BACKEND_URL to a free port. Cause: ${(error as Error).message}`
    );
  }
  if (status !== 200) {
    throw new Error(
      `The control test verifier on ${VERIFIER_ORIGIN} answered ${status} for the synthetic session. ` +
        `Something else is probably listening there; the browser suite's verifier never refuses this token.`
    );
  }
}

/** Fail fast, once per worker, with an actionable message instead of 68 mystery failures. */
export function assertControlVerifierReady(): Promise<void> {
  probed ??= probeVerifier();
  return probed;
}

/**
 * Establishes the synthetic session for this page's browser context. Call it
 * before the first navigation to a server-gated dashboard route.
 */
export async function grantControlSession(page: Page): Promise<void> {
  await assertControlVerifierReady();
  await page.context().addCookies([
    {
      name: CONTROL_SESSION_COOKIE,
      value: SYNTHETIC_CONTROL_SESSION,
      domain: "127.0.0.1",
      path: "/",
      httpOnly: true,
      sameSite: "Lax",
    },
  ]);
}
