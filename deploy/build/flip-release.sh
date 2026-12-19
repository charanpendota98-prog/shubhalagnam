#!/usr/bin/env bash
# flip-release.sh - move the live site onto an already-running release pair, or refuse.
#   flip-release.sh <sha> <new-front-port> <new-back-port> [--dry-run]
#
# The rule this script exists to enforce, in one sentence: Caddy does not move until
# the NEW pair has answered, on its own port, with the build id of the release being
# flipped to - and that id is read from the artefact on disk, not passed in by hand.
#
# Why it is written this way. On 2026-12-19 the flip was done by hand: an assemble
# script, a pm2 start, and a Caddy edit. The identity check that made it safe was a
# person reading a cache-busted /healthz and comparing two build ids. A protection
# that lives in a person is not a protection: the next flip, done from a script at
# 3am, would have moved Caddy on a memory reading alone. So the check lives here now.
#
# The check cannot be satisfied by a stale pair. It compares three ids:
#   NEW_ID    - .next/BUILD_ID inside the release directory being flipped to
#   OLD_ID    - the id the CURRENTLY LIVE pair answers with
#   SERVED_ID - the id the new port answers with, cache-busted, read now
# and it requires SERVED_ID == NEW_ID and NEW_ID != OLD_ID. A pair left over from an
# earlier release answers with its own id and is refused; a new port that is still
# coming up answers with nothing and is refused; a "flip" to the release already live
# proves nothing and is refused.
#
# Exit codes:
#   64 usage        65 no artefact        66 an id could not be read
#   67 identity gate refused             68 Caddy moved but the site does not serve the new id (rolled back)
set -uo pipefail

SHA=${1:-}; NF=${2:-}; NB=${3:-}; DRY=${4:-}
[ -n "$SHA" ] && [ -n "$NF" ] && [ -n "$NB" ] || {
  echo "usage: $0 <sha> <new-front-port> <new-back-port> [--dry-run]" >&2; exit 64; }
case "$NF$NB" in *[!0-9]*) echo "REFUSING: ports must be numbers" >&2; exit 64 ;; esac

# Box-specific paths live in an env file that is NOT committed. A value passed in by
# the caller wins over the env file: otherwise a drill could silently read the live
# Caddyfile while its caller believed it was pointed somewhere else.
DEPLOY_ENV=${DEPLOY_ENV:-/home/ubuntu/deploy.env}
_CALLER_DEPLOY_ROOT=${DEPLOY_ROOT:-}
_CALLER_CADDYFILE=${CADDYFILE:-}
[ -f "$DEPLOY_ENV" ] && . "$DEPLOY_ENV"
[ -n "$_CALLER_DEPLOY_ROOT" ] && DEPLOY_ROOT=$_CALLER_DEPLOY_ROOT
[ -n "$_CALLER_CADDYFILE" ] && CADDYFILE=$_CALLER_CADDYFILE
DEPLOY_ROOT=${DEPLOY_ROOT:-/home/ubuntu}
CADDYFILE=${CADDYFILE:-/etc/caddy/Caddyfile}

S8=${SHA:0:8}
FRONT_DIR="$DEPLOY_ROOT/manavivaha-front-$S8"
say(){ echo "[$(date -u +%H:%M:%SZ)] $*"; }
refuse(){ echo "REFUSING: $*" >&2; exit 67; }

# One build id out of a healthz answer. No jq dependency: this runs on the box.
build_id_on(){
  curl -sf -m 5 "http://127.0.0.1:$1/healthz?cb=$(date +%s%N)" 2>/dev/null \
    | sed -n 's/.*"buildId":"\([^"]*\)".*/\1/p'
}

# ---- the artefact has to exist, and has to carry its own id --------------------
[ -d "$FRONT_DIR" ] || { echo "REFUSING: no release directory at $FRONT_DIR" >&2; exit 65; }
[ -f "$FRONT_DIR/.next/BUILD_ID" ] || { echo "REFUSING: $FRONT_DIR/.next/BUILD_ID is missing" >&2; exit 65; }
NEW_ID=$(tr -d '[:space:]' < "$FRONT_DIR/.next/BUILD_ID")
[ -n "$NEW_ID" ] || { echo "REFUSING: $FRONT_DIR/.next/BUILD_ID is empty" >&2; exit 65; }

# ---- what is live right now, from Caddy itself ---------------------------------
OLD_FRONT=$(grep -oE 'reverse_proxy localhost:30[0-9][0-9]' "$CADDYFILE" 2>/dev/null | head -1 | cut -d: -f2)
OLD_BACK=$(grep -oE 'reverse_proxy localhost:80[0-9][0-9]' "$CADDYFILE" 2>/dev/null | head -1 | cut -d: -f2)
[ -n "$OLD_FRONT" ] || { echo "REFUSING: cannot read the live front port from $CADDYFILE" >&2; exit 66; }
OLD_ID=$(build_id_on "$OLD_FRONT")
[ -n "$OLD_ID" ] || { echo "REFUSING: the live pair on $OLD_FRONT does not answer /healthz with a build id" >&2; exit 66; }

say "release $S8: artefact id $NEW_ID, live pair $OLD_FRONT/$OLD_BACK serving $OLD_ID"

# ---- THE GATE ------------------------------------------------------------------
SERVED_ID=$(build_id_on "$NF")
if [ -z "$SERVED_ID" ]; then
  refuse "the new front port $NF does not answer /healthz with a build id - the pair is not up, so Caddy does not move"
fi
if [ "$SERVED_ID" != "$NEW_ID" ]; then
  refuse "the new front port $NF answers with build id $SERVED_ID, but this release's artefact is $NEW_ID - either the pair is stale or the wrong release is running on that port"
fi
if [ "$NEW_ID" = "$OLD_ID" ]; then
  refuse "the new build id equals the one already live ($OLD_ID) - there is nothing to flip to and nothing this check could prove"
fi
curl -sf -m 5 "http://127.0.0.1:$NB/api/safety/tips" >/dev/null 2>&1 \
  || refuse "the new backend port $NB does not answer /api/safety/tips - a frontend that cannot reach its backend is not a release"
say "GATE PASSED: $NF serves $NEW_ID (not the live $OLD_ID), backend $NB answers"

# ---- memory, with the stop order fixed in advance ------------------------------
# Thresholds and order set by main 2026-12-19 15:19/15:21. 22ceb063 carries a
# standing do-not and is NOT in this list; the live pair is never stopped.
A=$(awk '/^MemAvailable:/{printf "%d", $2/1024}' /proc/meminfo)
SU=$(awk '/^SwapTotal:/{t=$2}/^SwapFree:/{f=$2}END{printf "%d", (t-f)/1024}' /proc/meminfo)
say "MemAvailable ${A}MB, swap ${SU}MB used"
if [ "$A" -lt 150 ] || [ "$SU" -gt 3500 ]; then
  say "TIGHT - stop order applies: manavivaha-frontend-46c819a2 manavivaha-backend-46c819a2 manavivaha-frontend-3ae71bc7 manavivaha-backend-3ae71bc7"
else
  say "OK - stop nothing"
fi

if [ "$DRY" = "--dry-run" ]; then
  say "DRY RUN: would point Caddy at front $NF and /api at $NB, then require the site to answer $NEW_ID"
  exit 0
fi

# ---- move Caddy, and prove it landed -------------------------------------------
BAK="$CADDYFILE.bak-$(date -u +%Y%m%dT%H%M%SZ)"
cp -a "$CADDYFILE" "$BAK" || { echo "REFUSING: cannot back up $CADDYFILE" >&2; exit 68; }
sed -i "s/reverse_proxy localhost:$OLD_FRONT$/reverse_proxy localhost:$NF/" "$CADDYFILE"
sed -i "s/reverse_proxy localhost:$OLD_BACK {/reverse_proxy localhost:$NB {/" "$CADDYFILE"
if ! caddy validate --config "$CADDYFILE" >/dev/null 2>&1; then
  cp -a "$BAK" "$CADDYFILE"; echo "REFUSING: the edited Caddyfile does not validate; restored $BAK" >&2; exit 68
fi
say "Caddyfile edited (backup $BAK), reloading"
if ! systemctl reload caddy; then
  cp -a "$BAK" "$CADDYFILE"; systemctl reload caddy; echo "REFUSING: reload failed; restored $BAK" >&2; exit 68
fi

# Read it back the way a stranger would, not the way the script wrote it.
FINAL_ID=$(curl -sf -m 10 "https://manavivaha.in/healthz?cb=$(date +%s%N)" 2>/dev/null \
  | sed -n 's/.*"buildId":"\([^"]*\)".*/\1/p')
if [ "$FINAL_ID" != "$NEW_ID" ]; then
  cp -a "$BAK" "$CADDYFILE"; systemctl reload caddy
  echo "REFUSING: after the reload the site answers ${FINAL_ID:-nothing}, not $NEW_ID; Caddy restored from $BAK" >&2
  exit 68
fi
say "LIVE: manavivaha.in serves $NEW_ID on front $NF / api $NB"
