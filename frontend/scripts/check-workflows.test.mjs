import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { PIN, ensureActionlint, lintWorkflows } from "./check-workflows.mjs";

const HERE = fileURLToPath(new URL(".", import.meta.url));
const FIXTURES = path.join(HERE, "fixtures", "check-workflows");
const REPO_WORKFLOWS = path.resolve(HERE, "..", "..", ".github", "workflows");

/* The linter is fetched once per machine and its hash checked before it runs, so this
 * file has no dependency to install. A failed fetch is a failure here rather than a skip:
 * a lint that quietly did not run is the defect this guard exists to end. */
test("the pin names a version, an https release URL and a full sha256", () => {
  assert.match(PIN.version, /^\d+\.\d+\.\d+$/);
  assert.match(PIN.url, /^https:\/\/github\.com\/rhysd\/actionlint\/releases\/download\/v\d+\.\d+\.\d+\//);
  assert.match(PIN.url, new RegExp(`/v${PIN.version.replace(/\./g, "\\.")}/`));
  assert.match(PIN.sha256, /^[0-9a-f]{64}$/);
});

test("a branch name interpolated into a script is a finding, the same value through env is not", async () => {
  await ensureActionlint();
  const bad = lintWorkflows(path.join(FIXTURES, "bad"));
  assert.equal(bad.status, 1, "the interpolated shape must be reported");
  assert.match(bad.stdout, /github\.head_ref/);
  assert.match(bad.stdout, /environment variable/);
  const good = lintWorkflows(path.join(FIXTURES, "good"));
  assert.equal(good.status, 0, `the env form must be clean:\n${good.stdout}${good.stderr}`);
});

test("this repo's own workflows lint clean", async () => {
  await ensureActionlint();
  const result = lintWorkflows(REPO_WORKFLOWS);
  assert.equal(result.status, 0, `actionlint reported findings on the repo's workflows:\n${result.stdout}`);
});
