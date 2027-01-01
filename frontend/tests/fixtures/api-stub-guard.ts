/**
 * Fail a spec when an API call it claimed to stub reaches the proxy instead.
 *
 * WHY THIS EXISTS
 * The browser job has no backend (ci.yml: "CI has no backend, so state one"). Every
 * spec that needs data supplies it with a browser-level stub, usually a catch-all on
 * the API path. A request that no stub answers goes to the Next proxy, which forwards
 * it to 127.0.0.1:8000 and gets ECONNREFUSED; the app then renders its error or empty
 * state, and an assertion written as "the page rendered" passes on that state exactly
 * as it would on the real one. On 2026-12-31 shard 5 of run 53020971376 reported 313
 * passed while every API call was refused, and one of those greens was a caste hub
 * with no count, no preview and no members on it.
 *
 * WHAT IT DOES
 * Registers a catch-all handler on the API path before the spec's own, so Playwright,
 * which tries the most recently registered handler first, runs this one LAST. A
 * request reaches it only when nothing else answered it. From the moment the spec
 * claims full isolation by registering its own catch-all, every request that lands
 * here is recorded and the test fails at teardown with the method and URL of each one.
 *
 * WHY THE CLAIM MATTERS
 * A spec that stubs nothing is not this guard's question: the geometry and copy specs
 * load pages whose data they never assert on, and failing them would force a stub they
 * do not need. The claim is the signal that a spec has said "every API call I make is
 * answered here", and this guard checks that the claim is true. Requests made BEFORE
 * the claim are ignored for the same reason: a spec that navigates once to set state,
 * then stubs and navigates again, is not depending on the proxy for anything it asserts.
 *
 * HOW TO SATISFY IT
 *   - extend the spec's own catch-all so it answers the named path, or
 *   - drop the catch-all if the spec does not depend on API data, and record it in
 *     scripts/api-stub-guard.test.mjs, which lists the specs that assert on a
 *     server-rendered data page without claiming isolation.
 *
 * WHAT IT CANNOT SEE
 * A server-side read. The page's own fetch runs inside Next, not in the browser, so no
 * route handler can intercept it. Those are answered by the loopback verifier
 * (tests/fixtures/control-verifier.mjs) or they are not answered at all.
 */
import { test as base, expect, chromium, type Locator, type Page } from "@playwright/test";

export { expect, chromium };
export type { Locator, Page };

/** The pattern a spec uses to claim that it answers every API call itself. */
const API_CATCH_ALL = ["**", "/api/", "**"].join("");

function claimsFullIsolation(pattern: unknown): boolean {
  return typeof pattern === "string" && pattern.replace(/\s+/g, "") === API_CATCH_ALL;
}

type GuardState = { claimed: boolean; missed: string[] };

export const test = base.extend<{ apiStubGuard: GuardState }>({
  apiStubGuard: [
    async ({ page }, use) => {
      const state: GuardState = { claimed: false, missed: [] };

      /**
       * Arm the guard, and do it lazily - only when a spec makes the claim.
       *
       * DO NOT REGISTER THIS UP FRONT. Registering any route makes Playwright intercept
       * the page's requests, which disables the HTTP cache and blocks requests a service
       * worker originates; a spec that asserts a font came from cache (transferSize 0) or
       * that a worker's fetch succeeded then fails for a reason that has nothing to do
       * with API stubs. On 2027-01-01 that was tests/telugu-font.spec.ts (40324 bytes
       * instead of 0) and tests/service-worker-private-cache.spec.ts ("Failed to fetch"),
       * neither of which claims isolation and neither of which should be touched by this
       * fixture at all.
       *
       * So: intercept only the specs that claim, and intercept nothing else. It must never
       * become a general net again - if a future spec needs a non-API refusal, it registers
       * for it explicitly.
       */
      const arm = () =>
        page.route(API_CATCH_ALL, (route) => {
          const request = route.request();
          const url = new URL(request.url());
          if (state.claimed) state.missed.push(`${request.method()} ${url.pathname}${url.search}`);
          // Answer the way a missing backend does, so a spec that never looks at this
          // call sees exactly what CI shows it today.
          return route.abort("failed");
        });

      // Watch for the claim. `page.route` is the only way a spec makes it, and the
      // wrapper keeps the call itself untouched: same arguments, same promise.
      const register = page.route.bind(page) as (...args: unknown[]) => unknown;
      const patched = page as unknown as { route: Page["route"] };
      patched.route = ((pattern: unknown, handler: unknown, options?: unknown) => {
        if (!claimsFullIsolation(pattern)) return register(pattern, handler, options);
        if (state.claimed) return register(pattern, handler, options);
        state.claimed = true;
        // Ours first, theirs second: Playwright runs the most recently registered handler
        // first, so registering ours first is what makes it run LAST and see only the
        // requests nothing else answered.
        return arm().then(() => register(pattern, handler, options));
      }) as unknown as Page["route"];

      await use(state);

      if (state.missed.length) {
        const unique = [...new Set(state.missed)];
        throw new Error(
          [
            `This spec claims to answer every API call itself, and ${state.missed.length} ` +
              `call${state.missed.length === 1 ? "" : "s"} went to the proxy instead:`,
            ...unique.map((call) => `  ${call}`),
            "",
            "Nothing listens on the proxy's target in this job, so each of these returned a",
            "connection error and the app rendered its error or empty state. An assertion that",
            "passes on that state is not evidence the page works.",
            "",
            "Fix it by answering the path in the spec's catch-all, or by removing the catch-all",
            "if this spec does not depend on API data (then record it in",
            "scripts/api-stub-guard.test.mjs).",
          ].join("\n")
        );
      }
    },
    { auto: true },
  ],
});
