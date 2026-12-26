#!/usr/bin/env bash
# test-box-scripts-present.sh - prove the box's operational scripts are in the repository.
#
# WHY THIS EXISTS
# On 2026-12-26 /home/ubuntu/bin held 77 files. Eighteen of them had content that also exists in
# the repository. The rest did not, and the ones that mattered were not conveniences: mv-eco.py
# writes the eco that the port guard and the flip both read, mv-flip-abort.sh is the ONLY rollback,
# mv-unit-alert-pending.sh is the consumer side of the alerting, and mv-offbox-*.sh are the last
# mile of the backup chain. A rebuild from GitHub and the vault would have failed on a host that
# could not make its own eco.
#
# WHAT THIS ASSERTS, for each script in BOX-SCRIPTS.sha256:
#   1. the file is in deploy/host/,
#   2. its bytes are the bytes the manifest recorded,
#   3. it is executable in the checkout, because a script that arrives mode 644 is a script the
#      box cannot run, and git is the only thing that decides that on a fresh clone.
#
# WHY A MANIFEST AND NOT JUST A FILE LIST. The point is drift, not existence. The box copy and the
# repo copy are two files that will diverge the moment either is edited, and the hash is the only
# thing that notices. A file list passes forever; this fails the day someone changes one side.
#
# WHAT THIS DOES NOT PROVE, said plainly: that the copy here is NEWER than the box's. A hash match
# says the two are the same file, and nothing more. Eight further scripts on the box have the same
# NAME as a repo file with different bytes (mv-flip-abort.sh among them), and those are recorded in
# BOX-ONLY-SCRIPTS.md as open divergences rather than imported here, because importing one side of
# a divergence silently is how the wrong copy becomes the record.
#
# USAGE
#   ./test-box-scripts-present.sh
# Exit 0 = every script present, matching and executable. Exit 1 = at least one was not.

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="$HERE/BOX-SCRIPTS.sha256"

PASS=0
FAIL=0
FAILED=""

fail() { FAIL=$((FAIL+1)); FAILED="$FAILED $1"; echo "FAIL [$1] $2"; }
pass() { PASS=$((PASS+1)); echo "ok   [$1] $2"; }

if [ ! -f "$MANIFEST" ]; then
  echo "FAIL [manifest] no BOX-SCRIPTS.sha256 beside this test"
  exit 1
fi

checked=0
while read -r want name; do
  [ -n "${name:-}" ] || continue
  checked=$((checked+1))
  f="$HERE/$name"
  if [ ! -f "$f" ]; then
    fail "$name" "listed in the manifest but not in deploy/host/"
    continue
  fi
  got=$(sha256sum "$f" | cut -d' ' -f1)
  if [ "$got" != "$want" ]; then
    fail "$name" "bytes differ from the manifest (want ${want:0:12}, got ${got:0:12}). If the box's copy changed, the box's copy is the one that is live: re-import it and update the manifest in the same commit."
    continue
  fi
  if [ ! -x "$f" ]; then
    fail "$name" "is not executable in the checkout. A script that arrives mode 644 is one the box cannot run, and the mode lives in git rather than in the working tree."
    continue
  fi
  pass "$name" "present, matching and executable"
done < "$MANIFEST"

if [ "$checked" -eq 0 ]; then
  echo "FAIL [manifest] BOX-SCRIPTS.sha256 has no entries"
  exit 1
fi

# The manifest must not name a file that is not a script the box runs. A stale entry is how a list
# of guards stops describing anything, and it is invisible unless something checks the other way.
while read -r _ name; do
  [ -n "${name:-}" ] || continue
  case "$name" in
    *.sh|*.py) ;;
    *) fail "$name" "is in the manifest but is not a shell or python script" ;;
  esac
done < "$MANIFEST"

echo
echo "scripts checked: $checked   passed: $PASS   failed: $FAIL"
[ "$FAIL" -eq 0 ] || { echo "failed:$FAILED"; exit 1; }
exit 0
