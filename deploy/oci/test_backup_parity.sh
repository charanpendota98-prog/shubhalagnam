#!/usr/bin/env bash
# test_backup_parity.sh - fail when the repo's backup script and the box's backup script diverge.
#
# WHY THIS EXISTS
# On 2026-12-23 the repo held a 482-line deploy/oci/mv-backup.sh while the box ran a 759-line
# /home/ubuntu/bin/mv-backup.sh that ships the running release's runtime config, treats retention
# as a period, has the pw_fails.json / *.tmp exclusions and refuses to ship a backup with no
# operating machinery. Anyone rebuilding a dead box from the repo would have got a backup that
# cannot restore the thing that makes the release run. The drift was silent for a day.
#
# A guard that runs nowhere is a file, so this one is registered in frontend/scripts/gate-parity.json
# with its reason: the box copy exists only on the box. It is still runnable in two places:
#   - on the box, after any change to either copy:      ./test_backup_parity.sh
#   - anywhere, against an archive the box produced:    ./test_backup_parity.sh --box /tmp/arc/host/bin/mv-backup.sh
# Every archive carries host/bin/mv-backup.sh, so the second form needs no box access at all.
#
# Exit 0 = identical. Exit 1 = they differ (it prints both line counts and both sha256).
# Exit 2 = the box copy could not be read, which is not the same as agreeing.
set -u

BOX="${BOX_BACKUP:-/home/ubuntu/bin/mv-backup.sh}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/deploy/oci/mv-backup.sh"

while [ $# -gt 0 ]; do
  case "$1" in
    --box) BOX="$2"; shift 2 ;;
    --repo) REPO="$2"; shift 2 ;;
    --selftest) SELFTEST=1; shift ;;
    *) echo "usage: $0 [--box PATH] [--repo PATH] [--selftest]" >&2; exit 2 ;;
  esac
done

report_and_compare() {
  local box="$1" repo="$2"
  if [ ! -r "$box" ]; then
    echo "UNREADABLE: cannot read the box copy at $box"
    echo "This is exit 2 on purpose: an unreadable box copy is not a passing comparison."
    return 2
  fi
  if [ ! -r "$repo" ]; then
    echo "UNREADABLE: cannot read the repo copy at $repo"
    return 2
  fi
  local bl rl bs rs
  bl=$(wc -l < "$box"); rl=$(wc -l < "$repo")
  bs=$(sha256sum "$box" | awk '{print $1}'); rs=$(sha256sum "$repo" | awk '{print $1}')
  echo "box : $bl lines  $bs  $box"
  echo "repo: $rl lines  $rs  $repo"
  if [ "$bs" = "$rs" ]; then
    echo "PARITY: the repo holds the bytes the box runs."
    return 0
  fi
  echo "DIVERGED: the repo copy is not the copy the box runs."
  echo "Direction is box to repo. Do not install the repo copy on the box to make this pass."
  diff -u "$repo" "$box" | head -40
  return 1
}

selftest() {
  local fails=0 tmp
  tmp=$(mktemp -d /tmp/mv-parity-selftest-XXXXXX)
  # No EXIT trap here: the trap would fire after this function returns, when $tmp is already out
  # of scope under set -u, and print an unbound-variable error over a passing selftest.
  printf 'a\nb\n' > "$tmp/same-a"; printf 'a\nb\n' > "$tmp/same-b"
  printf 'a\nc\n' > "$tmp/diff"
  t() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; fails=$((fails+1)); fi; }
  t "identical copies pass" 'report_and_compare "$tmp/same-a" "$tmp/same-b" >/dev/null; [ $? -eq 0 ]'
  t "different copies fail" 'report_and_compare "$tmp/same-a" "$tmp/diff" >/dev/null; [ $? -eq 1 ]'
  t "a missing box copy is exit 2, not a pass" 'report_and_compare "$tmp/nope" "$tmp/same-a" >/dev/null; [ $? -eq 2 ]'
  t "a missing repo copy is exit 2" 'report_and_compare "$tmp/same-a" "$tmp/nope" >/dev/null; [ $? -eq 2 ]'
  t "it prints both line counts and both hashes" 'report_and_compare "$tmp/same-a" "$tmp/diff" | grep -q "^repo:" && report_and_compare "$tmp/same-a" "$tmp/diff" | grep -q "^box :"'
  t "the failure names the direction" 'report_and_compare "$tmp/same-a" "$tmp/diff" | grep -q "box to repo"'
  rm -rf "$tmp"
  if [ "$fails" -eq 0 ]; then echo "SELFTEST PASSED"; return 0; else echo "SELFTEST FAILED ($fails)"; return 1; fi
}

if [ "${SELFTEST:-0}" = "1" ]; then selftest; exit $?; fi

report_and_compare "$BOX" "$REPO"
exit $?
