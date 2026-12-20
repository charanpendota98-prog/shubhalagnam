#!/usr/bin/env bash
# Build one release on the production box.
#   build-release.sh <sha> <front-port> <back-port>
#
# The type-check is skipped ONLY when this script can prove the commit it is about
# to build is the current main head AND that the gate for that exact sha passed.
# The proof is two things: `git rev-parse origin/main` equal to the sha, and a
# gate-ok-<sha>.json written by the deploy agent after it read the gate results
# from the GitHub API. If either is missing or does not match, the build runs with
# the type-check ON - a broken proof costs a slow build, never an unproven artifact.
set -u
SHA=$1; NF=${2:-}; NB=${3:-}

# Box-specific paths live in an env file that is NOT committed, so this script can be
# in version control without carrying one machine's layout. With no env file the
# defaults below are this box's current values, so behaviour is unchanged.
DEPLOY_ENV=${DEPLOY_ENV:-/home/ubuntu/deploy.env}
[ -f "$DEPLOY_ENV" ] && . "$DEPLOY_ENV"
DEPLOY_ROOT=${DEPLOY_ROOT:-/home/ubuntu}
REPO=${REPO:-$DEPLOY_ROOT/shubhalagnam}
CADDYFILE=${CADDYFILE:-/etc/caddy/Caddyfile}

LOG=$DEPLOY_ROOT/build-$SHA.log
exec >>"$LOG" 2>&1
say(){ echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
WT=$DEPLOY_ROOT/deploy-$SHA
say "START build-release $SHA front=$NF back=$NB (nice 19, ionice best-effort 7: the live site wins ties)"

cd "$REPO" || { say "no repo"; exit 1; }
git fetch origin main --quiet || { say "fetch failed"; exit 1; }
MAIN=$(git rev-parse origin/main)
say "origin/main=$MAIN wanted=$SHA"

PROOF=""
[ "$MAIN" = "$SHA" ] || PROOF="origin/main is $MAIN, not $SHA"
GATE=$DEPLOY_ROOT/gate-ok-$SHA.json
if [ -z "$PROOF" ]; then
  [ -f "$GATE" ] || PROOF="no gate proof at $GATE"
fi
if [ -z "$PROOF" ]; then
  OUT=$(python3 - "$GATE" "$SHA" <<'PY'
import json,sys
path,sha=sys.argv[1],sys.argv[2]
d=json.load(open(path))
if d.get("sha")!=sha: print("proof sha %r != %r" % (d.get("sha"),sha)); sys.exit(1)
runs=d.get("runs") or []
if not runs: print("proof lists no runs"); sys.exit(1)
bad=[r for r in runs if r.get("conclusion")!="success"]
if bad: print("a gate run did not succeed: %r" % (bad,)); sys.exit(1)
if not any(r.get("workflow")=="quality-gates" for r in runs):
    print("proof has no quality-gates run"); sys.exit(1)
print("ok %d runs" % len(runs))
PY
) || PROOF="$OUT"
fi
# The build always runs the type check: next.config.mjs sets ignoreBuildErrors false
# and build-config-guard pins that literal. There is no switch to skip it, and this
# script must not pretend there is one.
if [ -z "$PROOF" ]; then
  say "PROOF OK ($OUT): building the gated commit"
else
  say "PROOF FAILED: $PROOF -> building anyway; the proof is not a build input"
fi

git worktree remove --force "$WT" 2>/dev/null || true
git worktree add --detach "$WT" "$SHA" || { say "worktree failed"; exit 1; }
say "worktree at $(git -C "$WT" rev-parse HEAD)"
cd "$WT/frontend" || exit 1
nice -n 19 ionice -c2 -n7 npm ci --no-audit --no-fund 2>&1 | tail -3
CI_RC=${PIPESTATUS[0]}
if [ "$CI_RC" -ne 0 ]; then
  say "BUILD_FAILED: npm ci exited $CI_RC - no artifact was produced, nothing downstream ran"
  exit 1
fi
say "NPM_CI_DONE"
# The build must talk to a backend that is actually running. NB is the port the
# NEW release will use, which by definition does not exist yet, so a prerender
# that fetches during the build failed, the page's catch returned an empty list,
# and the empty result was baked into the static HTML. On 2026-12-19 that shipped
# /safety and /en/safety with the "Load అవుతుంది…" placeholder in the first HTML,
# visible until the 300-second ISR revalidation refilled it at runtime.
# So: build against the backend that is SERVING right now - the /api/* target in
# the live Caddyfile - and fall back to NB only if that one does not answer.
LIVE_BACK=$(grep -oE 'reverse_proxy localhost:80[0-9][0-9]' "$CADDYFILE" 2>/dev/null | head -1 | cut -d: -f2)
BUILD_BACK=""
if [ -n "${LIVE_BACK:-}" ] && curl -sf -m 5 "http://127.0.0.1:$LIVE_BACK/api/safety/tips" >/dev/null 2>&1; then
  BUILD_BACK="$LIVE_BACK"
fi
[ -n "$BUILD_BACK" ] || BUILD_BACK="${NB:-8018}"
say "BACKEND_URL=http://127.0.0.1:$BUILD_BACK (live serving backend ${LIVE_BACK:-none}, new backend $NB) - the prerender fetches against this"
RELEASE_ID="$SHA" BACKEND_URL="http://127.0.0.1:$BUILD_BACK" NODE_OPTIONS=--max-old-space-size=640 nice -n 19 ionice -c2 -n7 npm run build 2>&1
BUILD_RC=$?
if [ "$BUILD_RC" -ne 0 ]; then
  say "BUILD_FAILED: npm run build exited $BUILD_RC - the tree at $SHA did not build; BUILD_EXIT_OK is deliberately not written"
  exit 1
fi
say "BUILD_EXIT_OK"
