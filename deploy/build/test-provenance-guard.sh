#!/usr/bin/env bash
#
# THE LAUNCHER MUST REFUSE AN ARTEFACT WHOSE ORIGIN IT CANNOT CHECK.
#
# build-release.sh downloads a tarball and verifies its sha256 and every file inside it against
# MANIFEST.sha256. Every one of those checks passes for a tarball somebody built by hand and
# published, because they are all about the bytes agreeing with themselves. The only thing that
# separates a CI-published artefact from a hand-built one is the RELEASE: a release exists for
# the tag, the tag points at the commit being shipped, and a successful release-artifact run has
# that commit as its head. This test pins the three refusals and the one acceptance.
#
# IT RUNS THE REAL SCRIPT against a local HTTP server standing in for api.github.com, through a
# GITHUB_API_URL hook, so what is tested is the code that ships.
#
# RED FIRST: on the tree this was written against there is no --provenance-only, so every case
# below fails at the usage line. That is the point - the guard existed only on the box and the
# next install deleted it without anything noticing.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$HERE/build-release.sh"
SHA=7ae5462a42748896eabe3c6be35ba2df70df48a2
S8=${SHA:0:8}
TAG="artifact-$S8"
SLUG=charanpendota98-prog/shubhalagnam

work=$(mktemp -d)
root="$work/www"
mkdir -p "$root/repos/$SLUG/releases/tags" "$root/repos/$SLUG/git/ref/tags" \
         "$root/repos/$SLUG/git/tags" "$root/repos/$SLUG/actions"
port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$root" >/dev/null 2>&1 &
server=$!
trap 'kill $server 2>/dev/null; rm -rf "$work"' EXIT
mkdir -p "$work/deploy"
sleep 0.7

write_release() { printf '{"tag_name":"%s","target_commitish":"main"}' "$TAG" > "$root/repos/$SLUG/releases/tags/$TAG"; }
write_ref()     { printf '{"object":{"type":"commit","sha":"%s"}}' "$1" > "$root/repos/$SLUG/git/ref/tags/$TAG"; }
# The real endpoint returns head_sha on every run, and the guard filters on it: a fixture without
# it would pass a check that only counted runs by name.
write_runs()    { printf '{"workflow_runs":[%s]}' "$1" > "$root/repos/$SLUG/actions/runs"; }
clear_all()     { rm -f "$root/repos/$SLUG/releases/tags/$TAG" "$root/repos/$SLUG/git/ref/tags/$TAG" "$root/repos/$SLUG/actions/runs"; }

fail=0
run_case() { # <name> <refuse|accept> <needle>
  local name="$1" expect="$2" needle="$3" out rc
  # The launcher re-execs its own stdout into $DEPLOY_ROOT/build-<sha>.log, so the refusal is
  # read from there. A test that only captured the terminal would see an empty string and pass a
  # guard that said nothing.
  local logf="$work/deploy/build-$SHA.log"
  : > "$logf"
  out=$(GITHUB_API_URL="http://127.0.0.1:$port" DEPLOY_ROOT="$work/deploy" bash "$SCRIPT" "$SHA" --provenance-only 2>&1); rc=$?
  out="$out$(cat "$logf" 2>/dev/null)"
  if [ "$expect" = refuse ]; then
    if [ "$rc" -eq 0 ]; then printf 'FAIL %s: exited 0, expected a refusal\n' "$name"; fail=1; return; fi
  else
    if [ "$rc" -ne 0 ]; then printf 'FAIL %s: refused a good artefact (rc=%s)\n--- output ---\n%s\n' "$name" "$rc" "$out"; fail=1; return; fi
  fi
  case "$out" in
    *"$needle"*) printf 'ok   %s\n' "$name" ;;
    *) printf 'FAIL %s: did not say "%s"\n--- output ---\n%s\n' "$name" "$needle" "$out"; fail=1 ;;
  esac
}

clear_all
run_case "no release for the tag" refuse "PROVENANCE REFUSED: cannot read release"

write_release; write_ref 0000000000000000000000000000000000000000; write_runs ''
run_case "tag points at another commit" refuse "PROVENANCE REFUSED: tag $TAG points at commit"

write_release; write_ref "$SHA"; write_runs ''
run_case "no successful release-artifact run" refuse "PROVENANCE REFUSED: release $TAG exists for commit $SHA, but NO successful release-artifact workflow run"

write_runs "{\"name\":\"release-artifact\",\"status\":\"completed\",\"conclusion\":\"failure\",\"head_sha\":\"$SHA\"}"
run_case "a failed run is not a run" refuse "NO successful release-artifact workflow run"

write_runs "{\"name\":\"release-artifact\",\"status\":\"completed\",\"conclusion\":\"success\",\"head_sha\":\"$SHA\"}"
run_case "bound and backed" accept "provenance OK"

if [ "$fail" != 0 ]; then echo "provenance guard: FAILED" >&2; exit 1; fi
echo "provenance guard: 5 cases pass"
