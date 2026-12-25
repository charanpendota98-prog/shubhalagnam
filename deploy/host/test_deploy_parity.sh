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
# frontend/scripts/gate-parity.json with that reason. It runs in three places:
#   - THE FLIP, as a refusal:                           ./test_deploy_parity.sh --rev <sha>
#   - on the box, after any change to either copy:      ./test_deploy_parity.sh
#   - anywhere, against an archive the box produced:    ./test_deploy_parity.sh --box-root /tmp/arc/host/bin
# Every archive carries host/bin/, so the third form needs no box access at all.
#
# THE --rev FORM IS THE ONE THAT MATTERS, because a document telling a person to run a check is
# what let a day pass with the two copies diverged: on 2026-12-25 the box ran a 329-line
# build-release.sh while the repo held 426, and nothing refused. mv-flip.sh now calls this with the
# sha it is flipping to, BEFORE anything is started and before Caddy is touched, and refuses the
# flip on any difference. It compares the box's copies against the files AT THAT SHA in a git
# repository (--repo-root), not against a working tree, because a checkout on the box can sit at
# any commit and comparing against it would answer a question nobody asked.
#
# Exit 0 = every pair identical. Exit 1 = at least one pair differs (both sides printed).
# Exit 2 = a box copy or a repo copy at that sha could not be read, which is not the same as
# agreeing. The flip treats 1 and 2 alike: both refuse.
set -u

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BOX_ROOT="/home/ubuntu/bin"

# repo path | box file name | class. Add a line here when another script is brought over from the box.
# A box name beginning with / is an absolute path on the box, for scripts that do not live in bin:
# build-release.sh is one, and it is the script that decides which tree a flip gets.
#
# THE CLASS IS WHY A ROLLBACK STILL WORKS. A flip-class pair is a script the flip itself runs, so a
# difference means the flip would be driven by code the release does not carry, and the flip
# refuses. A build-class pair is a script a BUILD runs and a flip never touches: it is compared and
# printed, but it does not refuse a flip. Without that split, installing a newer build-release.sh
# ahead of a release would block the emergency rollback to the older one, which is the worst moment
# to block.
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
deploy/build/build-release.sh|/home/ubuntu/build-release.sh|build
# The checker itself is paired, because a checker the box does not carry cannot refuse anything and
# a checker whose box copy has drifted is a check of the wrong rules. The flip's --rev call fails
# closed when this file is missing from the box.
deploy/host/test_deploy_parity.sh|test_deploy_parity.sh
"

while [ $# -gt 0 ]; do
  case "$1" in
    --box-root) BOX_ROOT="$2"; shift 2 ;;
    --repo-root) REPO_ROOT="$2"; shift 2 ;;
    --rev) REV="$2"; shift 2 ;;
    --selftest) SELFTEST=1; shift ;;
    *) echo "usage: $0 [--box-root DIR] [--repo-root DIR] [--rev SHA] [--selftest]" >&2; exit 2 ;;
  esac
done

# Materialise the repo copy of one file as it exists at $REV, so the comparison is against the
# bytes the release carries rather than against whatever a checkout happens to hold. Echoes the
# path of the materialised copy; returns 2 when the repository cannot produce it, which is a
# refusal and never a pass.
repo_copy_at_rev() {
  local rel="$1" dest
  dest="$REV_TMP/$rel"
  mkdir -p "$(dirname "$dest")" 2>/dev/null || return 2
  if ! git -C "$REPO_ROOT" show "$REV:$rel" > "$dest" 2>/dev/null; then
    echo "UNREADABLE: $rel does not exist at $REV in $REPO_ROOT"
    return 2
  fi
  echo "$dest"
}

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
  # --rev: the comparison must be against the bytes at that sha, not against a working tree, and a
  # sha or a path the repository cannot produce must refuse rather than skip.
  mkdir -p "$tmp/g"
  git -C "$tmp/g" init -q 2>/dev/null
  printf 'one\n' > "$tmp/g/f"
  git -C "$tmp/g" add f 2>/dev/null
  git -C "$tmp/g" -c user.email=selftest@example.invalid -c user.name=selftest commit -qm one 2>/dev/null
  S1=$(git -C "$tmp/g" rev-parse HEAD 2>/dev/null)
  printf 'two\n' > "$tmp/g/f"
  git -C "$tmp/g" -c user.email=selftest@example.invalid -c user.name=selftest commit -qam two 2>/dev/null
  t "--rev reads the file as it was at that sha" 'p=$(REPO_ROOT="$tmp/g" REV="$S1" REV_TMP="$tmp/rev" repo_copy_at_rev f) && [ "$(cat "$p")" = one ]'
  t "--rev refuses a path that does not exist at that sha" 'REPO_ROOT="$tmp/g" REV="$S1" REV_TMP="$tmp/rev" repo_copy_at_rev absent >/dev/null 2>&1; [ $? -eq 2 ]'
  t "--rev refuses a sha the repository does not hold" 'bash "${BASH_SOURCE[0]}" --rev 0000000000000000000000000000000000000000 --repo-root "$tmp/g" --box-root "$tmp/b" >/dev/null 2>&1; [ $? -eq 2 ]'
  rm -rf "$tmp"
  if [ "$fails" -eq 0 ]; then echo "SELFTEST PASSED"; return 0; else echo "SELFTEST FAILED ($fails)"; return 1; fi
}

if [ "${SELFTEST:-0}" = "1" ]; then selftest; exit $?; fi

if [ -n "${REV:-}" ]; then
  if ! git -C "$REPO_ROOT" rev-parse --verify "$REV^{commit}" >/dev/null 2>&1; then
    echo "UNREADABLE: $REPO_ROOT does not hold $REV, so the release's own copies cannot be read"
    echo "This is exit 2 on purpose: a sha the repository cannot produce is not a passing comparison."
    exit 2
  fi
  REV_TMP=$(mktemp -d /tmp/mv-parity-rev-XXXXXX) || exit 2
  trap 'rm -rf "$REV_TMP"' EXIT
fi

rc=0
while IFS='|' read -r repo_rel box_name pair_class; do
  case "$repo_rel" in ''|'#'*) continue ;; esac
  echo "--- $repo_rel"
  # A box name that begins with / is an absolute path on the box, for scripts that do not live in
  # bin - build-release.sh is one. Anything else is a file name under BOX_ROOT.
  case "$box_name" in
    /*) box_path="$box_name" ;;
    *)  box_path="$BOX_ROOT/$box_name" ;;
  esac
  if [ -n "${REV:-}" ]; then
    repo_path=$(repo_copy_at_rev "$repo_rel")
    if [ $? -ne 0 ] || [ -z "$repo_path" ]; then
      echo "PARITY: cannot compare - the repository does not hold $repo_rel at $REV"
      [ "$rc" -lt 2 ] && rc=2
      continue
    fi
  else
    repo_path="$REPO_ROOT/$repo_rel"
  fi
  report_and_compare "$repo_path" "$box_path"
  r=$?
  if [ "${pair_class:-}" = "build" ] && [ -n "${REV:-}" ]; then
    if [ "$r" -ne 0 ]; then
      echo "NOTE: $repo_rel is a build script, not one this flip runs, so its difference does not refuse the flip."
    fi
    r=0
  fi
  [ "$r" -gt "$rc" ] && rc=$r
done <<EOF
$PAIRS
EOF

if [ "$rc" -eq 0 ]; then echo "ALL PAIRS IN PARITY"; else echo "PARITY CHECK FAILED (exit $rc)"; fi
exit "$rc"
