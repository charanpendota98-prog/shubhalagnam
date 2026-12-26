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
# THE CLASS IS THE WHOLE POLICY, AND IT IS ONE RULE: a file the flip EXECUTES refuses a flip when it
# differs, and a file it does not execute is compared, printed and reported without refusing. An
# `exec` pair is code the flip is about to run, so a difference means the flip would be driven by
# bytes the release does not carry - that is worth stopping for. Everything else (a script systemd
# runs, a command an operator runs after the flip, a build script) is worth SEEING and not worth
# blocking a release over, and refusing there would make the gate something people learn to route
# around. Without the split, installing a newer build-release.sh would block the emergency rollback
# to an older release, which is the worst possible moment to block.
PAIRS="
deploy/host/mv-flip.sh|mv-flip.sh|exec
deploy/host/mv-flip-refusals.sh|mv-flip-refusals.sh|exec
deploy/host/mv-capture-routes.sh|mv-capture-routes.sh|exec
deploy/host/mv-pm2.sh|mv-pm2.sh|exec
deploy/host/mv-postflip-checks.sh|mv-postflip-checks.sh|exec
deploy/host/mv-postflip-pages.py|mv-postflip-pages.py|exec
deploy/host/mv-release-drift.sh|mv-release-drift.sh|exec
deploy/host/mv-store-count.py|mv-store-count.py|exec
deploy/host/mv-verify-tree.sh|mv-verify-tree.sh|exec
deploy/host/store_subset.py|store_subset.py|exec
deploy/host/mv-migrate-apply.py|mv-migrate-apply.py|exec
deploy/host/mv-migration-gate.py|mv-migration-gate.py|exec
deploy/host/migrations.manifest.json|migrations.manifest.json|exec
# The checker itself is paired, because a checker the box does not carry cannot refuse anything and
# a checker whose box copy has drifted is a check of the wrong rules. The flip runs it, so it is exec.
deploy/host/test_deploy_parity.sh|test_deploy_parity.sh|exec
# WARN CLASS. These are compared and printed, and a difference is reported, but it does not refuse a
# flip, because the flip does not run them: mv-backup.sh is run by systemd, mv-flip-finish.sh is a
# command an operator runs AFTER the flip, and build-release.sh is run by a build. Refusing a release
# over a file the release does not execute would make the gate something people learn to bypass, and
# a newer build script would block the emergency rollback to an older release.
deploy/oci/mv-backup.sh|mv-backup.sh|warn
deploy/host/mv-flip-finish.sh|mv-flip-finish.sh|warn
deploy/build/build-release.sh|/home/ubuntu/build-release.sh|warn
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

# THE RULE, IN ONE PLACE. Only a file the flip EXECUTES can refuse a flip; everything else is
# compared, printed and reported. The default is warn on purpose: a pair added without a class is
# more likely to be a file nobody thought about than one the flip runs, and a gate that refuses on a
# guess is the gate people route around.
severity_of() { # severity_of <class> -> "exec" or "warn"
  case "${1:-}" in
    exec) echo "exec" ;;
    *)    echo "warn" ;;
  esac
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
  # THE SEVERITY RULE ITSELF. Only `exec` is fatal, and the default is warn, so a pair added without
  # a class cannot silently start refusing a release.
  t "an exec pair is fatal" 'severity_of exec | grep -qx exec'
  t "a warn pair is not" 'severity_of warn | grep -qx warn'
  t "an unclassified pair defaults to warn" 'severity_of "" | grep -qx warn'
  t "an unknown class is not silently fatal" 'severity_of flip | grep -qx warn'
  # And the end-to-end shape: a diverged exec pair exits 1 while a diverged warn pair exits 0 with a
  # NOTE, both through the real table. The box fixture carries every name in the table, all identical
  # to the repo except the two under test.
  mkdir -p "$tmp/rt/deploy/host" "$tmp/rt/deploy/oci" "$tmp/rt/deploy/build" "$tmp/rb"
  sed -n '/^PAIRS="/,/^"$/p' "${BASH_SOURCE[0]}" | sed '1d;$d' | grep -v '^#' > "$tmp/table"
  while IFS='|' read -r rel bname cls; do
    [ -n "$rel" ] || continue
    mkdir -p "$tmp/rt/$(dirname "$rel")"
    printf 'same\n' > "$tmp/rt/$rel"
    case "$bname" in
      /*) mkdir -p "$tmp/abs$(dirname "$bname")"; printf 'same\n' > "$tmp/abs$bname" ;;
      *)  printf 'same\n' > "$tmp/rb/$(basename "$bname")" ;;
    esac
  done < "$tmp/table"
  printf 'drift\n' > "$tmp/rt/deploy/host/mv-store-count.py"
  t "a diverged exec pair refuses (exit 1)" 'MV_PARITY_ABS_ROOT="$tmp/abs" bash "${BASH_SOURCE[0]}" --repo-root "$tmp/rt" --box-root "$tmp/rb" >/dev/null 2>&1; [ $? -eq 1 ]'
  printf 'same\n' > "$tmp/rt/deploy/host/mv-store-count.py"
  printf 'drift\n' > "$tmp/rt/deploy/oci/mv-backup.sh"
  t "a diverged warn pair does NOT refuse (exit 0)" 'MV_PARITY_ABS_ROOT="$tmp/abs" bash "${BASH_SOURCE[0]}" --repo-root "$tmp/rt" --box-root "$tmp/rb" >/dev/null 2>&1; [ $? -eq 0 ]'
  t "and it still says so out loud" 'MV_PARITY_ABS_ROOT="$tmp/abs" bash "${BASH_SOURCE[0]}" --repo-root "$tmp/rt" --box-root "$tmp/rb" 2>&1 | grep -q "does not refuse the flip"'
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
  # MV_PARITY_ABS_ROOT is a TEST HOOK, the same kind as API_HEALTH_URL in mv-flip.sh: it prefixes an
  # absolute box path so the selftest can exercise the one row that names a real path outside
  # BOX_ROOT (/home/ubuntu/build-release.sh) without writing to /home/ubuntu. Unset everywhere else,
  # and with it unset the absolute path is used exactly as written.
  case "$box_name" in
    /*) box_path="${MV_PARITY_ABS_ROOT:-}$box_name" ;;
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
  # An unreadable copy (2) always refuses, in either class: "cannot tell" is not "the same", and a
  # file this box cannot read is a fact worth stopping for. Only a DIFFERENCE in a warn-class file is
  # downgraded, and it is never downgraded to silence - the DIVERGED lines above and this NOTE stay.
  if [ "$r" -eq 1 ] && [ "$(severity_of "${pair_class:-}")" = "warn" ]; then
    echo "NOTE: $repo_rel is not a file this flip runs, so its difference is reported and does not refuse the flip."
    r=0
  fi
  [ "$r" -gt "$rc" ] && rc=$r
done <<EOF
$PAIRS
EOF

if [ "$rc" -eq 0 ]; then echo "ALL PAIRS IN PARITY"; else echo "PARITY CHECK FAILED (exit $rc)"; fi
exit "$rc"
