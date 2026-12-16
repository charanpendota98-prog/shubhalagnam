// Guard: a spec that opens the matches page and measures a member's view has to
// answer the session probe.
//
// The matches page renders results only after /api/auth/verify has answered that a
// member is signed in (src/lib/auth.ts probeSession -> useSession, then
// page-client.tsx: the search effect returns early on `!sessionReady` and sets
// signinRequired for a visitor). A spec that stubs /api/search but not the probe
// gets the gate instead of results, issues zero /api/search requests, and then
// measures the gate while claiming to measure the page. Three times in one night:
// a11y/match-card-actions/wedding-preview (patch 29), then match-range-controls and
// matches-toolbar-fit, which failed on "Expected: > 0, Received: 0" against an empty
// queries array while the stand-in backend was answering /api/match-count 200.
//
// The rule this enforces: if a spec navigates to /matches, it either stubs the
// probe or is listed below as signed out on purpose with a reason. Two things are
// deliberately not covered:
//
//   - A file that reaches /matches only by submitting the home form (home-search-telugu,
//     wedding-preview) is not a navigation here; those assert the destination URL, not
//     the page, and would measure nothing different with a session.
//   - Granularity is per file. a11y.spec.ts stubs the probe in its card test and leaves
//     its ROUTES axe loop signed out, which is right for an axe scan of the served page,
//     and a file-level check cannot say so. The check is here to catch the next spec
//     that never meets the probe, not to police a file that already has.
//
// It reads the specs as source because a rendered check cannot tell "the page showed
// the gate" from "the page showed the gate because the fixture never signed in",
// which is exactly the failure this exists to prevent.

import test from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const specsDir = join(here, "..", "tests");

// A matches route, but not an API path that happens to contain the word.
const MATCHES_ROUTE = /(?<!api)\/matches(?![A-Za-z0-9_-])/;
// The probe answer, in either shape this repo uses: an explicit route for
// **/api/auth/verify, or a "verify" endpoint check inside a **/api/** catch-all.
const PROBE_STUB = /auth\/verify|["'`]verify["'`]|includes\(\s*["'`]\/?verify["'`]\)/;
// Markup only a member's results view produces. A signed-out test may still assert
// that no search was issued, so /api/search is not on this list.
const MEMBER_ONLY_MARKUP = /matches-profile-card|match-results-controls/;

// Signed out on purpose: these assert the gate, the page's chrome, or the offline
// presentation, and must NOT be handed a member session, or they would measure the
// member's page while claiming to measure the visitor's.
const SIGNED_OUT_BY_DESIGN = {
  "visual.spec.ts":
    "viewport sweep of the served page: overflow and a screenshot of the visitor's first paint. Member rendering is covered by match-card-actions.spec.ts and match-range-controls.spec.ts",
  "motion.spec.ts":
    "reduced-motion sweep of the served page; it asserts animation and layout, never results",
  "workspace-heading-ownership.spec.ts":
    "asserts one visible h1 per workspace route for a visitor; the gate's own heading is what it checks",
};

// Every argument passed to a goto(...) in the file, with quotes and nesting intact.
// Reading the argument rather than the whole line is what keeps a link assertion
// such as a[href="/matches"] from counting as a visit.
function gotoArguments(src) {
  const args = [];
  for (const m of src.matchAll(/\.goto\s*\(/g)) {
    let depth = 0;
    let quote = "";
    let start = m.index + m[0].length;
    for (let i = start; i < src.length; i += 1) {
      const ch = src[i];
      if (quote) {
        if (ch === "\\") i += 1;
        else if (ch === quote) quote = "";
        continue;
      }
      if (ch === '"' || ch === "'" || ch === "`") {
        quote = ch;
        continue;
      }
      if (ch === "(" || ch === "[" || ch === "{") depth += 1;
      else if (ch === ")" || ch === "]" || ch === "}") {
        if (depth === 0) {
          args.push(src.slice(start, i));
          break;
        }
        depth -= 1;
      }
    }
  }
  return args;
}

// Variable names bound to an array literal that names /matches, either as
// `const ROUTES = [...]` or as the loop head `for (const route of [...])`.
function matchesRouteVars(src) {
  const names = new Set();
  for (const m of src.matchAll(/(?:const|let|var)\s+(\w+)\s*=\s*\[([^\]]*)\]/g)) {
    if (/["'`]\/matches/.test(m[2])) names.add(m[1]);
  }
  for (const m of src.matchAll(/for\s*\(\s*(?:const|let|var)\s+(\w+)\s+of\s*\[([^\]]*)\]/g)) {
    if (/["'`]\/matches/.test(m[2])) names.add(m[1]);
  }
  // `for (const route of ROUTES)` where ROUTES is the list above.
  for (let pass = 0; pass < 3; pass += 1) {
    for (const m of src.matchAll(/for\s*\(\s*(?:const|let|var)\s+(\w+)\s+of\s+(\w+)\s*\)/g)) {
      if (names.has(m[2])) names.add(m[1]);
    }
  }
  return names;
}

function opensMatches(src) {
  const vars = matchesRouteVars(src);
  return gotoArguments(src).some((arg) => {
    if (MATCHES_ROUTE.test(arg)) return true;
    return [...vars].some((name) => new RegExp(`\\b${name}\\b`).test(arg));
  });
}

const specFiles = readdirSync(specsDir).filter((f) => f.endsWith(".spec.ts")).sort();

test("every spec that opens /matches answers the session probe or is signed out on purpose", () => {
  const offenders = [];
  const stale = [];
  let checked = 0;
  for (const file of specFiles) {
    const src = readFileSync(join(specsDir, file), "utf8");
    if (!opensMatches(src)) {
      if (SIGNED_OUT_BY_DESIGN[file]) {
        stale.push(`${file} is listed as signed out but no longer opens /matches`);
      }
      continue;
    }
    checked += 1;
    const stubs = PROBE_STUB.test(src);
    const listed = SIGNED_OUT_BY_DESIGN[file];
    if (!stubs && !listed) offenders.push(file);
    if (stubs && listed) stale.push(`${file} is listed as signed out but stubs the probe`);
    if (listed && MEMBER_ONLY_MARKUP.test(src)) {
      stale.push(`${file} is listed as signed out but asserts member-only markup`);
    }
  }
  assert.ok(checked > 20, `the scan found only ${checked} specs opening /matches; the detector is broken, not the specs`);
  assert.deepEqual(
    offenders,
    [],
    "these specs open /matches without stubbing /api/auth/verify, so they measure the gate " +
      "instead of the page:\n  " +
      offenders.join("\n  ") +
      "\nAdd the probe stub (the shape tests/a11y.spec.ts uses), or list the spec as signed " +
      "out on purpose with its reason.",
  );
  assert.deepEqual(stale, [], `the signed-out list is out of date:\n  ${stale.join("\n  ")}`);
});

test("every signed-out entry has a written reason", () => {
  const thin = Object.entries(SIGNED_OUT_BY_DESIGN)
    .filter(([, reason]) => !reason || reason.length < 40)
    .map(([file]) => file);
  assert.deepEqual(thin, [], "a signed-out entry without a reason is an allowlist entry that hides the next regression");
});
