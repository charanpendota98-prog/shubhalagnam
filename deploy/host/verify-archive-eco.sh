#!/usr/bin/env bash
# Does every ecosystem file an archive ships point at a release whose artifact still exists?
#
# THE LIMITATION, FIRST, BECAUSE A GREEN HERE MUST NOT BE READ AS A SELF-CONTAINED ARCHIVE:
# the archive carries no code. An ecosystem file names apps[0].cwd as
# /home/ubuntu/manavivaha-back-<sha8>, and that tree is not in the archive and never will be - it
# comes from the release artifact tagged for the same sha. So this check asserts that the archive
# and the artifact AGREE: the eco parses, it names a release, and that release's tag is still on
# the remote at the moment the check runs. A rebuild needs both halves.
#
# Why the tag and not just the string: "the tree comes from the artifact" is a claim about a
# convention until something checks the artifact exists. A rebuild six months from now is exactly
# when the difference shows up, and it should show up here rather than at 3am.
#
# Read-only against the remote: ls-remote fetches refs and nothing else. No clone, no push.
#
# usage: verify-archive-eco.sh --manifest MANIFEST.txt [--remote URL] [--ls-remote "CMD"]
# exit 0 = every shipped eco names a release whose tag exists
# exit 1 = at least one does not, or an eco could not be parsed
# exit 2 = bad input
set -uo pipefail

REMOTE="${REMOTE:-https://github.com/charanpendota98-prog/shubhalagnam}"
LS_REMOTE="${LS_REMOTE:-}"      # overridable so the self-test can run without a network
MANIFEST=""

usage() {
  cat >&2 <<'USAGE'
usage: verify-archive-eco.sh --manifest MANIFEST.txt [--remote URL] [--ls-remote CMD]
  --manifest   MANIFEST.txt extracted from an archive
  --remote     git remote to ask (default: the project's GitHub URL)
  --ls-remote  command used instead of `git ls-remote`, for offline testing
  --self-test  prove the check with fixtures, no network
USAGE
}

# --- the check itself -------------------------------------------------------
run_check() {
  local manifest="$1" remote="$2" lsr="$3"
  [ -f "$manifest" ] || { echo "BAD INPUT: no such manifest: $manifest" >&2; return 2; }
  local rows
  rows=$(grep -E '^env\.eco\.' "$manifest" || true)
  if [ -z "$rows" ]; then
    # No eco shipped is not a pass: it means a restore has nothing to flip with, and the manifest
    # should already carry env.ecosystem_warning saying why. Report it rather than exiting 0.
    echo "FAIL: the manifest carries no env.eco.* lines, so the archive ships no ecosystem for any colour"
    grep -E '^env\.ecosystem_warning=' "$manifest" | sed 's/^/  why: /'
    return 1
  fi
  local rc=0 name rest role sha cwd refs shas=""
  while IFS= read -r line; do
    name=${line#env.eco.}; name=${name%%=*}
    rest=${line#*=}
    role=$(printf '%s\n' "$rest" | sed -n 's/.*role=\([^ ]*\).*/\1/p')
    sha=$(printf '%s\n' "$rest" | sed -n 's/.*sha=\([^ ]*\).*/\1/p')
    cwd=$(printf '%s\n' "$rest" | sed -n 's/.*cwd=\(.*\)$/\1/p')
    if [ -z "$sha" ] || [ "$sha" = "unknown" ] || [ -z "$cwd" ] || [ "$cwd" = "unknown" ]; then
      echo "FAIL: $name does not name a sha and a cwd (role=${role:-?} sha=${sha:-?} cwd=${cwd:-?})"
      rc=1; continue
    fi
    case " $shas " in *" $sha "*) continue ;; esac
    shas="$shas $sha"
    if [ -n "$lsr" ]; then
      refs=$($lsr "$remote" 2>/dev/null)
    else
      refs=$(git ls-remote "$remote" 2>/dev/null)
    fi
    if [ -z "$refs" ]; then
      echo "FAIL: could not read refs from $remote, so the artifact for $sha cannot be shown to exist"
      rc=1; continue
    fi
    if printf '%s\n' "$refs" | grep -q "refs/tags/release-$sha$"; then
      echo "OK: $name names release $sha, and refs/tags/release-$sha exists on the remote"
    elif printf '%s\n' "$refs" | grep -q "refs/tags/artifact-${sha}$"; then
      echo "OK: $name names release $sha, and refs/tags/artifact-$sha exists on the remote"
    else
      echo "FAIL: $name names release $sha, but no release-$sha or artifact-$sha tag exists on $remote"
      rc=1
    fi
    # The cwd must be the release tree for that sha, or the eco points at a tree the artifact
    # will not produce and a rebuild would place the code somewhere the flip does not look.
    case "$cwd" in
      *"manavivaha-back-$sha"|*"manavivaha-front-$sha") : ;;
      *) echo "FAIL: $name has cwd $cwd, which is not the release tree for $sha"
         rc=1 ;;
    esac
  done <<< "$rows"
  return $rc
}

# --- self-test: the same check, with a stub instead of a network ------------
if [ "${1:-}" = "--self-test" ]; then
  set +e
  root=$(mktemp -d /tmp/eco-artifact-XXXXXX)
  trap 'rm -rf "$root"' EXIT
  pass=0; failn=0
  check() { if [ "$2" = 1 ]; then echo "  PASS $1"; pass=$((pass+1)); else echo "  FAIL $1"; failn=$((failn+1)); fi; }

  printf 'stub ls-remote\n' > "$root/lsr-ok"
  cat > "$root/lsr-ok" <<'STUB'
#!/bin/sh
cat <<'REFS'
aaa	refs/tags/release-deadbeef00000000000000000000000000000000
bbb	refs/tags/release-feedface00000000000000000000000000000000
REFS
STUB
  chmod +x "$root/lsr-ok"
  cat > "$root/lsr-partial" <<'STUB'
#!/bin/sh
cat <<'REFS'
aaa	refs/tags/release-deadbeef00000000000000000000000000000000
REFS
STUB
  chmod +x "$root/lsr-partial"

  cat > "$root/good.txt" <<'MF'
created_utc=2026-12-24T00:00:00Z
env.ecosystem_files=2
env.eco.eco-back-deadbeef00000000000000000000000000000000.json=role=back sha=deadbeef00000000000000000000000000000000 cwd=/home/ubuntu/manavivaha-back-deadbeef00000000000000000000000000000000
env.eco.eco-front-feedface00000000000000000000000000000000.json=role=front sha=feedface00000000000000000000000000000000 cwd=/home/ubuntu/manavivaha-front-feedface00000000000000000000000000000000
MF
  out=$(run_check "$root/good.txt" "stub" "$root/lsr-ok"); rc=$?
  [ $rc -eq 0 ] && r=1 || r=0
  check "both ecos whose release tags exist pass" $r
  echo "$out" | grep -q "OK: eco-back-deadbeef" && r=1 || r=0
  check "and each is reported by name" $r

  out=$(run_check "$root/good.txt" "stub" "$root/lsr-partial"); rc=$?
  [ $rc -eq 1 ] && r=1 || r=0
  check "one missing tag fails the whole check" $r
  echo "$out" | grep -q "FAIL: eco-front-feedface" && r=1 || r=0
  check "and the failure names the file whose artifact is missing" $r

  cat > "$root/badcwd.txt" <<'MF'
env.eco.eco-back-deadbeef00000000000000000000000000000000.json=role=back sha=deadbeef00000000000000000000000000000000 cwd=/home/ubuntu/somewhere-else
MF
  out=$(run_check "$root/badcwd.txt" "stub" "$root/lsr-ok"); rc=$?
  [ $rc -eq 1 ] && echo "$out" | grep -q "not the release tree for" && r=1 || r=0
  check "a cwd that is not that release's tree fails even when the tag exists" $r

  cat > "$root/empty.txt" <<'MF'
env.ecosystem_files=0
env.ecosystem_warning=no ecosystem file matched either pattern
MF
  out=$(run_check "$root/empty.txt" "stub" "$root/lsr-ok"); rc=$?
  [ $rc -eq 1 ] && echo "$out" | grep -q "ships no ecosystem" && r=1 || r=0
  check "an archive with no eco fails rather than passing quietly" $r
  echo "$out" | grep -q "no ecosystem file matched either pattern" && r=1 || r=0
  check "and repeats the manifest's own reason" $r

  printf '#!/bin/sh\nexit 128\n' > "$root/lsr-dead"; chmod +x "$root/lsr-dead"
  out=$(run_check "$root/good.txt" "stub" "$root/lsr-dead"); rc=$?
  [ $rc -eq 1 ] && echo "$out" | grep -q "could not read refs" && r=1 || r=0
  check "an unreachable remote fails rather than being read as 'no tags'" $r

  set -e
  echo "self-test: $pass passed, $failn failed"
  [ "$failn" -eq 0 ]
  exit $?
fi

while [ $# -gt 0 ]; do
  case "$1" in
    --manifest) MANIFEST="${2:?}"; shift 2 ;;
    --remote) REMOTE="${2:?}"; shift 2 ;;
    --ls-remote) LS_REMOTE="${2:?}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) usage; exit 2 ;;
  esac
done
[ -n "$MANIFEST" ] || { usage; exit 2; }
run_check "$MANIFEST" "$REMOTE" "$LS_REMOTE"
