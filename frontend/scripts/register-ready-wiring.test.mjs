/**
 * Every goto in the register census waits for the form to be live.
 *
 * THE DEFECT THIS GUARDS. A click that lands before hydration is a silent no-op: the handler is not
 * attached, so nothing happens and nothing errors. A spec that clicks first and asserts second has
 * two failure modes and only one of them is loud - on 2027-01-01 the census failed with the panel
 * never rendering, which is the loud one, but the same no-op inside a spec asserting something
 * already true on load reports that the page works when the click never happened.
 *
 * `tests/helpers/register-ready.ts` waits for the page's own signal rather than a timer, and the
 * census calls it after each of its three gotos. That is a property of the FILE, not of a run, so
 * it is checked here instead of being trusted: a fourth goto added without the wait is exactly the
 * regression this file exists to catch, and it would otherwise be invisible until a red on a busy
 * runner was blamed on the code.
 *
 * WHY A WIRING TEST RATHER THAN A RED-FIRST RUN. Removing the wait produces a red on a runner only
 * when the machine is slow enough to lose the race, so the "break it and watch it fail" proof is a
 * coin toss on a fast box. The assertion below fails every time, on the tree, without a browser.
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = fileURLToPath(new URL(".", import.meta.url));
const SPEC = path.join(HERE, "..", "tests", "register-summary-census.spec.ts");
const WAIT = "waitForRegisterReady(page)";

/** Line numbers (1-based) of every `page.goto(` in the spec, with the lines that follow. */
function gotos(source) {
  const lines = source.split("\n");
  const out = [];
  lines.forEach((line, index) => {
    if (/page\.goto\(/.test(line)) out.push({ line: index + 1, following: lines.slice(index + 1, index + 4) });
  });
  return out;
}

test("the census imports the wait helper", () => {
  const source = fs.readFileSync(SPEC, "utf8");
  assert.match(source, /from '\.\/helpers\/register-ready'|from "\.\/helpers\/register-ready"/, "the census no longer imports the readiness helper");
});

test("every goto in the census is followed by the readiness wait", () => {
  const source = fs.readFileSync(SPEC, "utf8");
  const sites = gotos(source);
  assert.ok(sites.length > 0, "found no page.goto in the census, which means this check is blind");
  const missing = sites.filter((site) => !site.following.some((line) => line.includes(WAIT))).map((site) => site.line);
  assert.deepEqual(
    missing,
    [],
    `these gotos do not wait for the form to be live, so a click after them can land before hydration and be a silent no-op: ${missing.join(", ")}`,
  );
});

test("the helper waits on the page's own flag, not on a timer", () => {
  const helper = fs.readFileSync(path.join(HERE, "..", "tests", "helpers", "register-ready.ts"), "utf8");
  assert.match(helper, /__mvRegisterFormReady/, "the helper no longer reads the page's own readiness flag");
  assert.doesNotMatch(helper, /waitForTimeout/, "the helper waits on a timer, which is a guess about a different thing");
});
