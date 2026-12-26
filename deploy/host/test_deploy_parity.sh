#!/usr/bin/env bash
# test_deploy_parity.sh - fail when a repo copy of a deploy script and the copy the box runs diverge.
#
# WHY THIS EXISTS
# On 2026-12-23 the repo held a 482-line deploy/oci/mv-backup.sh while the box ran 759 lines, and a
# 122-line deploy/host/mv-flip.sh while the box ran 992. Both drifts were silent until someone read
# both files, and both matter: a wrong backup loses history, a wrong flip takes the site down. The
# pair is checked together because mv-flip.sh sources mv-flip-refusals.sh from its own directory, so
# a repo holding one without the other is the same hole one level down.
#
# WHERE IT RUNS
# The box copies exist only on the box, so this cannot run in a merge gate; it is registered in
# frontend/scripts/gate-parity.json with that reason. It runs in two places:
#   - on the box, after any change to either copy:      ./test_deploy_parity.sh
#   - anywhere, against an archive the box produced:    ./test_deploy_parity.sh --box-root /tmp/arc/host/bin
# Every archive carries host/bin/, so the second form needs no box access at all.
#
# The same check covers the backup units and their drop-ins against the box's /etc/systemd/system, or
# against an archive's host/systemd directory, because a unit that differs from the box's is a rebuild
# that behaves differently from the box.
#
# Exit 0 = every pair identical. Exit 1 = at least one pair differs (both sides printed).
# Exit 2 = a box copy could not be read, which is not the same as agreeing.
set -u

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BOX_ROOT="/home/ubuntu/bin"

# repo path | box file name. Add a line here when another script is brought over from the box.
# A box name beginning with / is an absolute path on the box, for scripts that do not live in bin:
# build-release.sh is one, and it is the script that decides which tree a flip gets.
PAIRS="
deploy/oci/mv-backup.sh|mv-backup.sh
deploy/host/mv-flip.sh|mv-flip.sh
deploy/host/mv-flip-refusals.sh|mv-flip-refusals.sh
deploy/host/mv-capture-routes.sh|mv-capture-routes.sh
deploy/host/mv-pm2.sh|mv-pm2.sh
deploy/host/mv-postflip-checks.sh|mv-postflip-checks.sh
deploy/host/mv-postflip-pages.py|mv-postflip-pages.py
deploy/host/mv-release-drift.sh|mv-release-drift.sh
deploy/host/mv-store-count.py|mv-store-count.py
deploy/host/mv-verify-tree.sh|mv-verify-tree.sh
deploy/host/store_subset.py|store_subset.py
deploy/host/mv-flip-finish.sh|mv-flip-finish.sh
deploy/host/mv-migrate-apply.py|mv-migrate-apply.py
deploy/host/mv-migration-gate.py|mv-migration-gate.py
deploy/host/migrations.manifest.json|migrations.manifest.json
deploy/host/mv-unit-alert.sh|mv-unit-alert.sh
deploy/build/build-release.sh|/home/ubuntu/build-release.sh
"

while [ $# -gt 0 ]; do
  case "$1" in
    --box-root) BOX_ROOT="$2"; SYSTEMD_ROOT="${2%/bin}/systemd"; shift 2 ;;
    --repo-root) REPO_ROOT="$2"; shift 2 ;;
    --selftest) SELFTEST=1; shift ;;
    *) echo "usage: $0 [--box-root DIR] [--repo-root DIR] [--selftest]" >&2; exit 2 ;;
  esac
done

report_and_compare() {
  local repo="$1" box="$2" bl rl bs rs
  if [ ! -r "$box" ]; then
    echo "UNREADABLE: cannot read the box copy at $box"
    echo "This is exit 2 on purpose: an unreadable box copy is not a passing comparison."
    return 2
  fi
  if [ ! -r "$repo" ]; then
    echo "UNREADABLE: cannot read the repo copy at $repo"
    return 2
  fi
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
  printf 'a\nb\n' > "$tmp/same-a"; printf 'a\nb\n' > "$tmp/same-b"
  printf 'a\nc\n' > "$tmp/diff"
  t() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; fails=$((fails+1)); fi; }
  t "identical copies pass" 'report_and_compare "$tmp/same-a" "$tmp/same-b" >/dev/null; [ $? -eq 0 ]'
  t "different copies fail" 'report_and_compare "$tmp/same-a" "$tmp/diff" >/dev/null; [ $? -eq 1 ]'
  t "a missing box copy is exit 2, not a pass" 'report_and_compare "$tmp/nope" "$tmp/same-a" >/dev/null; [ $? -eq 2 ]'
  t "a missing repo copy is exit 2" 'report_and_compare "$tmp/same-a" "$tmp/nope" >/dev/null; [ $? -eq 2 ]'
  t "it prints both line counts and both hashes" 'report_and_compare "$tmp/same-a" "$tmp/diff" | grep -q "^repo:" && report_and_compare "$tmp/same-a" "$tmp/diff" | grep -q "^box :"'
  t "the failure names the direction" 'report_and_compare "$tmp/same-a" "$tmp/diff" | grep -q "box to repo"'
  # The table itself: a pair whose repo file is missing must fail loudly rather than be skipped,
  # because a skipped pair is how a drift becomes invisible again.
  mkdir -p "$tmp/r/deploy/host" "$tmp/b"
  printf 'x\n' > "$tmp/b/mv-flip.sh"; printf 'x\n' > "$tmp/r/deploy/host/mv-flip.sh"
  t "an absent repo file in the table fails" 'report_and_compare "$tmp/r/deploy/host/mv-flip.sh" "$tmp/b/mv-flip.sh" >/dev/null; [ $? -eq 0 ] && report_and_compare "$tmp/r/deploy/host/mv-flip-refusals.sh" "$tmp/b/mv-flip-refusals.sh" >/dev/null; [ $? -eq 2 ]'
  rm -rf "$tmp"
  if [ "$fails" -eq 0 ]; then echo "SELFTEST PASSED"; return 0; else echo "SELFTEST FAILED ($fails)"; return 1; fi
}

if [ "${SELFTEST:-0}" = "1" ]; then selftest; exit $?; fi

# The units, checked the same way and for the same reason: on 2026-12-26 the repo held the backup
# SCRIPT but not the units that run it, and the units it did hold belonged to a deployment this site
# does not run. A unit that differs from the box's is a rebuild that behaves differently from the box,
# and without 50-onfailure a rebuilt box fails its backup silently.
# The systemd root follows the box root: an archive carries host/bin and host/systemd side by side, so
# ../systemd from host/bin is the directory /etc/systemd/system is on a live box.
SYSTEMD_ROOT="${SYSTEMD_ROOT:-${BOX_ROOT%/bin}/systemd}"
[ -d "$SYSTEMD_ROOT" ] || SYSTEMD_ROOT=/etc/systemd/system
UNITS="
deploy/oci/mv-backup.service|mv-backup.service
deploy/oci/mv-backup.timer|mv-backup.timer
deploy/oci/mv-unit-alert@.service|mv-unit-alert@.service
deploy/oci/mv-backup.service.d/50-onfailure.conf|mv-backup.service.d/50-onfailure.conf
deploy/oci/mv-backup.service.d/60-yield-to-live.conf|mv-backup.service.d/60-yield-to-live.conf
deploy/oci/mv-backup.service.d/70-retention-override.conf|mv-backup.service.d/70-retention-override.conf
"

rc=0
while IFS='|' read -r repo_rel box_name; do
  case "$repo_rel" in ''|'#'*) continue ;; esac
  echo "--- $repo_rel"
  # A box name that begins with / is an absolute path on the box, for scripts that do not live in
  # bin - build-release.sh is one. Anything else is a file name under BOX_ROOT.
  case "$box_name" in
    /*) box_path="$box_name" ;;
    *)  box_path="$BOX_ROOT/$box_name" ;;
  esac
  report_and_compare "$REPO_ROOT/$repo_rel" "$box_path"
  r=$?
  [ "$r" -gt "$rc" ] && rc=$r
done <<EOF
$PAIRS
EOF

while IFS='|' read -r repo_rel box_name; do
  case "$repo_rel" in ''|'#'*) continue ;; esac
  echo "--- $repo_rel"
  report_and_compare "$REPO_ROOT/$repo_rel" "$SYSTEMD_ROOT/$box_name"
  r=$?
  [ "$r" -gt "$rc" ] && rc=$r
done <<EOF
$UNITS
EOF

if [ "$rc" -eq 0 ]; then echo "ALL PAIRS AND UNITS IN PARITY"; else echo "PARITY CHECK FAILED (exit $rc)"; fi
exit "$rc"
