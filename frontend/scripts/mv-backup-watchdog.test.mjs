/**
 * The backup watchdog carries its own proof, and this gate runs it.
 *
 * deploy/oci/mv-backup-watchdog.sh has fifteen self-test checks across seven cases,
 * including the one that matters most: a newer PLAINTEXT archive must not stand in as
 * "the newest backup" and hide a stale encrypted one. Until this file existed, nothing
 * executed that self-test, so its checks proved the functions worked and nothing proved
 * the script ran - which gate parity reports as "no gate executes it".
 */
import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import path from "node:path";

const REPO = path.resolve(import.meta.dirname, "..", "..");
const SCRIPT = path.join(REPO, "deploy", "oci", "mv-backup-watchdog.sh");

test("the backup watchdog's own self-test passes", () => {
  const run = spawnSync("bash", [SCRIPT, "--self-test"], { encoding: "utf8", timeout: 120_000 });
  const out = `${run.stdout || ""}${run.stderr || ""}`;
  assert.equal(run.status, 0, `mv-backup-watchdog.sh --self-test exited ${run.status}\n${out}`);
  assert.match(out, /self-test: 15 passed, 0 failed/, `unexpected self-test tally:\n${out}`);
});
