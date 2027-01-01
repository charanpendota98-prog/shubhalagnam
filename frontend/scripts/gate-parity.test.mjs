/**
 * The interpreter-call scan, proved in both directions.
 *
 * gate-parity.mjs says a guard is executed by a gate when another executed guard runs it. It used to
 * decide that by looking for the guard's file name after an interpreter, so a call through a
 * variable was invisible and the guard under it was reported as executed by nothing. The fix is
 * scripts/parity-interpreter-sites.mjs, and a fix of this shape has one failure mode that matters:
 * it can be taught so many allowances that it stops saying no. A scan that only ever says "seen" or
 * "allowed" is not a scan.
 *
 * So these cases are deliberately one-sided. Two of them are red-first: a form the scan has never
 * been taught must be NOT PROVEN and must name the line, and a call that sits under a rule without
 * satisfying that rule's conditions must be NOT PROVEN too. The rule cases then prove the same call
 * is allowed once its conditions hold - which is only meaningful because the failing case comes
 * first.
 *
 * The last case is the fourth outcome: a target that cannot be a file in this repository (a temp
 * path, an interpreter flag, a box path) is counted and named rather than guessed at. It is here so
 * that the count printed on every gate run has a test saying what belongs in it.
 */
import test from "node:test";
import assert from "node:assert/strict";
import { analyseShell } from "./parity-interpreter-sites.mjs";

const exists = (known) => (candidate) => known.includes(candidate);
const analyse = (text, known = []) => analyseShell("deploy/host/fixture.sh", text, { exists: exists(known) });
const outcomes = (result) => result.sites.map((site) => site.outcome);

test("a call through a variable resolves to the file it runs", () => {
  const result = analyse(
    [
      'HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"',
      'SCRIPT="$HERE/mv-flip-sameport.sh"',
      'bash "$SCRIPT" --help',
    ].join("\n"),
  );
  assert.deepEqual(outcomes(result), ["seen"]);
  assert.equal(result.sites[0].path, "deploy/host/mv-flip-sameport.sh");
  assert.ok(result.ran.has("deploy/host/mv-flip-sameport.sh"));
});

test("a literal name after a variable resolves too, so the literal spelling is not needed", () => {
  const result = analyse(['HERE="$(cd "$(dirname "$0")" && pwd)"', 'bash "$HERE"/mv-flip-sameport.sh'].join("\n"));
  assert.deepEqual(outcomes(result), ["seen"]);
  assert.equal(result.sites[0].path, "deploy/host/mv-flip-sameport.sh");
});

test("a repository-relative path is not joined to the file's own directory", () => {
  const result = analyse("source deploy/build/release-port-guard.sh", ["deploy/build/release-port-guard.sh"]);
  assert.deepEqual(outcomes(result), ["seen"]);
  assert.equal(result.sites[0].path, "deploy/build/release-port-guard.sh");
});

test("RED FIRST: a form the scan has never been taught is NOT PROVEN and names its line", () => {
  const result = analyse(['echo start', 'bash "$MYSTERY" --check'].join("\n"));
  assert.deepEqual(outcomes(result), ["not-proven"]);
  assert.equal(result.sites[0].line, 2);
  assert.match(result.sites[0].why, /MYSTERY is never assigned in this file/);
  assert.equal(result.ran.size, 0);
});

test("RED FIRST: an env-supplied script with no executable-and-hash proof is NOT PROVEN", () => {
  const text = [
    'MV_RESTORE="${MV_RESTORE:-$SELF_DIR/mv-restore.sh}"',
    'bash "$MV_RESTORE" --archive a.enc',
  ].join("\n");
  const result = analyse(text);
  assert.deepEqual(outcomes(result), ["not-proven"]);
  assert.match(result.sites[0].why, /nothing above line 2 proves it executable/);
});

test("RED FIRST: the proof must include the hash, not only the executable bit", () => {
  const text = [
    'MV_RESTORE="${MV_RESTORE:-$SELF_DIR/mv-restore.sh}"',
    '[ -x "$MV_RESTORE" ] || exit 2',
    'bash "$MV_RESTORE" --archive a.enc',
  ].join("\n");
  const result = analyse(text);
  assert.deepEqual(outcomes(result), ["not-proven"]);
  assert.match(result.sites[0].why, /nothing above line 3 hashes it/);
});

test("the same call is allowed once the file proves the script executable and hashes it", () => {
  const text = [
    'MV_RESTORE="${MV_RESTORE:-$SELF_DIR/mv-restore.sh}"',
    '[ -x "$MV_RESTORE" ] || exit 2',
    'RESTORE_SHA=$(sha256sum "$MV_RESTORE" | cut -d\' \' -f1)',
    'bash "$MV_RESTORE" --archive a.enc',
  ].join("\n");
  const result = analyse(text);
  assert.deepEqual(outcomes(result), ["allowed"]);
  assert.equal(result.sites[0].rule.id, "env-script-proved-and-hashed");
  assert.match(result.sites[0].why, /line 2 proves it executable and line 3 hashes it/);
});

test("RED FIRST: a helper's parameter is NOT PROVEN when no call fixes which script runs", () => {
  const text = [
    'run_it() {',
    '  local script="${1:?}"',
    '  bash "$script"',
    '}',
    'run_it "$SOMETHING_UNSET"',
  ].join("\n");
  const result = analyse(text);
  assert.deepEqual(outcomes(result), ["not-proven"]);
  assert.match(result.sites[0].why, /no call to run_it passes a path this scan can resolve/);
});

test("a helper's named argument is allowed when a call resolves the path it fixes", () => {
  const text = [
    'HERE="$(cd "$(dirname "$0")" && pwd)"',
    'ABORT="$HERE/mv-flip-abort.sh"',
    'run_it() {',
    '  local script=""',
    '  while [ $# -gt 0 ]; do case "$1" in --script) script="${2:?}" ; shift 2 ;; *) break ;; esac; done',
    '  bash "$script"',
    '}',
    'case_one() { run_it --script "$1"; }',
    'case_one "$ABORT"',
  ].join("\n");
  const result = analyse(text);
  assert.deepEqual(outcomes(result), ["allowed"]);
  assert.equal(result.sites[0].rule.id, "helper-script-parameter");
  assert.match(result.sites[0].why, /--script argument resolves to deploy\/host\/mv-flip-abort.sh/);
});

test("a target that cannot be a file in this repository is counted, not guessed at", () => {
  const text = [
    'python3 -c "print(1)"',
    'bash -c "true"',
    'TMP=$(mktemp -d)',
    'bash "$TMP/thing.sh"',
  ].join("\n");
  const result = analyse(text);
  // The two -c forms are not sites at all: an interpreter flag runs a string, not a file, so
  // there is nothing to classify. The temp path is a site and is counted.
  assert.deepEqual(outcomes(result), ["out-of-scope"]);
  assert.match(result.sites[0].why, /temp path/);
  assert.equal(result.ran.size, 0);
});
