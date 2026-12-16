// /healthz must fingerprint the build that is serving, not the process that started it.
//
// On 16 December the endpoint reported release 18a5d61e while the build serving traffic
// was LaJAAY-rhDqOY8A6TY_uG, because the field read RELEASE_ID from the environment at
// start time. A verifier who trusted that field would have fingerprinted the wrong
// release. These checks keep the value coming from the build itself.
import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const config = readFileSync(path.join(root, "next.config.mjs"), "utf8");
const route = readFileSync(path.join(root, "src/app/healthz/route.ts"), "utf8");

test("the release id is derived at build time from the commit being built", () => {
  assert.match(config, /function buildReleaseId\(\)/, "next.config should derive the release id itself");
  assert.match(config, /rev-parse/, "the derived release should come from the commit, not a constant");
  assert.match(config, /env:\s*\{\s*NEXT_RELEASE_ID:\s*releaseId\s*\}/, "the derived value must be inlined into the bundle");
});

test("an explicit RELEASE_ID still wins, so a build can name its release deliberately", () => {
  assert.match(config, /process\.env\.RELEASE_ID/, "an explicit RELEASE_ID should be honoured when the build sets one");
});

test("healthz reports the baked value and not a start-time variable", () => {
  assert.match(route, /release:\s*process\.env\.NEXT_RELEASE_ID/, "healthz should report the build-time value");
  assert.doesNotMatch(
    route,
    /release:\s*process\.env\.RELEASE_ID\b/,
    "healthz must not read RELEASE_ID directly: that is the start-time value that drifted",
  );
});

test("a build with no git still produces a usable answer", () => {
  assert.match(config, /catch\s*\{[\s\S]{0,80}return "";/, "a missing git should fall back quietly rather than fail the build");
  assert.match(route, /\|\|\s*null/, "healthz should report null rather than a made-up release");
});
