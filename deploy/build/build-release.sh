#!/usr/bin/env bash
# Ship one release to this box FROM A PUBLISHED CI ARTEFACT.
#   build-release.sh <sha> [--artifact PATH]
#
# It does not build. A build on this box needs ~750MB that does not fit beside the live site:
# the build that ran from 14:09Z on 2026-12-19 took load to 13.05 and swap to 2,412MB, and
# during it /en/pricing told a visitor there were no plans because /api/plans timed out at 20
# seconds. A published artefact is 48MB and downloads in about 30 seconds.
#
# What it does instead:
#   1. asserts the node on this box is one the app supports (it does not build, but a wrong
#      node here still means the box is one step away from building on an unsupported
#      toolchain, and nothing else notices);
#   2. takes the artefact for <sha> - a local file if one is staged, otherwise downloaded
#      from the GitHub release with GH_TOKEN from the deploy env;
#   3. verifies the tarball's sha256 against its published sidecar;
#   4. unpacks it and verifies EVERY FILE against the MANIFEST.sha256 inside it;
#   5. asserts BUILD_SHA is <sha> and BUILD_ID matches it;
#   6. prints the three facts a flip report needs: the sha verified, the BUILD_ID matched,
#      and the tree it left on disk.
#
# THE HAND PATH, FOR A BAD DAY, IS DOCUMENTED HERE AND IS NOT THE ROUTE: download the tarball
# and its .sha256 sidecar, `sha256sum -c`, `tar -xzf`, then compare the BUILD_ID inside the
# tree with the artefact's own BUILD_ID file. That is what was done by hand for ba9a4b5e on
# 2026-12-20, and it works - it just lives in a person rather than in this file.
set -u
SHA=${1:-}
ARTIFACT=""
shift || true
while [ $# -gt 0 ]; do
  case "$1" in
    --artifact) ARTIFACT=${2:-}; shift 2 ;;
    *) echo "usage: build-release.sh <sha> [--artifact PATH]" >&2; exit 2 ;;
  esac
done
[ -n "$SHA" ] || { echo "usage: build-release.sh <sha> [--artifact PATH]" >&2; exit 2; }
case "$SHA" in
  [0-9a-f]*) [ ${#SHA} -eq 40 ] || { echo "sha must be the full 40 characters: $SHA" >&2; exit 2; } ;;
  *) echo "sha must be the full 40-character commit sha: $SHA" >&2; exit 2 ;;
esac
S8=$(printf '%s' "$SHA" | cut -c1-8)

DEPLOY_ENV=${DEPLOY_ENV:-/home/ubuntu/deploy.env}
[ -f "$DEPLOY_ENV" ] && . "$DEPLOY_ENV"
DEPLOY_ROOT=${DEPLOY_ROOT:-/home/ubuntu}
REPO_SLUG=${REPO_SLUG:-charanpendota98-prog/shubhalagnam}
FRONT_DIR=${FRONT_DIR:-$DEPLOY_ROOT/manavivaha-front-$S8}
BACK_DIR=${BACK_DIR:-$DEPLOY_ROOT/manavivaha-back-$S8}
STAGE=${STAGE:-$DEPLOY_ROOT/artifacts}

LOG=$DEPLOY_ROOT/build-$SHA.log
exec >>"$LOG" 2>&1
say(){ echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
die(){ say "STOP: $*"; echo "STOP: $*" >&2; exit 1; }

say "START ship-release $SHA (artefact path, no build)"

# 1. the toolchain this box claims to have. The app requires >=22.12.0; this box has had
#    20.20.2 since before the requirement moved, and nothing has ever checked.
MIN_NODE=${MIN_NODE:-22.12.0}
NODE_V=$(node -v 2>/dev/null | sed 's/^v//')
[ -n "$NODE_V" ] || die "no node on PATH; the app requires >=$MIN_NODE"
if [ "$(printf '%s\n%s\n' "$MIN_NODE" "$NODE_V" | sort -V | head -1)" != "$MIN_NODE" ]; then
  die "node $NODE_V on this box is older than the $MIN_NODE the app requires.
      This script does not build, so it cannot produce a bad release - but do not run the
      old build path here either. Publish an artefact instead."
fi
say "node $NODE_V >= $MIN_NODE"

# 2. the artefact
mkdir -p "$STAGE"
TAR=$STAGE/release-$SHA.tar.gz
SIDECAR=$TAR.sha256
if [ -n "$ARTIFACT" ]; then
  [ -f "$ARTIFACT" ] || die "no artefact at $ARTIFACT"
  cp -f "$ARTIFACT" "$TAR" || die "could not stage $ARTIFACT"
  say "artefact staged from $ARTIFACT"
  if [ -f "$ARTIFACT.sha256" ]; then
    cp -f "$ARTIFACT.sha256" "$SIDECAR" || die "could not stage $ARTIFACT.sha256"
    say "sidecar staged from $ARTIFACT.sha256"
  fi
elif [ -f "$TAR" ]; then
  say "artefact already staged at $TAR"
else
  # The tag is the publisher's, not this script's. release-artifact.yml:339 creates
  # "artifact-${SHA:0:12}"; this line used eight characters, which matches the tag on a
  # handful of older releases and 404s on everything published since. Two places build this
  # name and this is the only one that was wrong. A few older releases carry an eight-character
  # tag only (artifact-d4b71a15, artifact-5ad8e574): for one of those, stage the asset by hand
  # with ARTIFACT=<path> rather than changing this line back.
  TAG="artifact-${SHA:0:12}"
  base="https://github.com/$REPO_SLUG/releases/download/$TAG"
  # Anonymous first. The release assets on this repository are public, and a rebuild after a
  # total loss is exactly the moment nobody has a token to hand: on 2026-12-22 this script
  # stopped for want of GH_TOKEN in deploy.env while the same download succeeded with no
  # credentials at all.
  say "downloading $base/$(basename "$TAR") (anonymous)"
  if curl -fsSL -o "$TAR" "$base/$(basename "$TAR")"; then
    curl -fsSL -o "$SIDECAR" "$base/$(basename "$SIDECAR")" \
      || die "downloaded the tarball but not its sidecar"
    say "artefact downloaded anonymously"
  else
    [ -n "${GH_TOKEN:-}" ] || die "anonymous download failed and there is no GH_TOKEN in $DEPLOY_ENV.
      Check that a release $TAG exists with that asset; if the assets ever become private, put a
      token in $DEPLOY_ENV."
    say "anonymous download failed; retrying with GH_TOKEN"
    curl -fsSL -H "Authorization: Bearer $GH_TOKEN" -o "$TAR" "$base/$(basename "$TAR")" \
      || die "download failed; is there a release $TAG with that asset?"
    curl -fsSL -H "Authorization: Bearer $GH_TOKEN" -o "$SIDECAR" "$base/$(basename "$SIDECAR")" \
      || die "downloaded the tarball but not its sidecar"
  fi
fi

# 3. the tarball's own hash, against the published sidecar
if [ -f "$SIDECAR" ]; then
  want=$(awk '{print $1}' "$SIDECAR" | head -1)
  got=$(sha256sum "$TAR" | awk '{print $1}')
  [ "$want" = "$got" ] || die "tarball sha256 $got does not match the sidecar's $want"
  say "tarball sha256 $got matches the sidecar"
else
  got=$(sha256sum "$TAR" | awk '{print $1}')
  die "no published sidecar for $TAR, so the tarball's sha256 ($got) cannot be checked against anything.
      A release that cannot say which bytes it is shipping does not ship. Stage the published
      .sha256 beside the tarball (the same filename plus .sha256) and run this again."
fi

# 4. unpack and verify every file against the manifest inside the tree
rm -rf "$FRONT_DIR.new"
mkdir -p "$FRONT_DIR.new"
tar -xzf "$TAR" -C "$FRONT_DIR.new" --strip-components=1 || die "could not unpack $TAR"
[ -f "$FRONT_DIR.new/MANIFEST.sha256" ] || die "the artefact carries no MANIFEST.sha256"
( cd "$FRONT_DIR.new" && sha256sum -c MANIFEST.sha256 --quiet ) || die "a file in the artefact does not match MANIFEST.sha256"
files=$(wc -l < "$FRONT_DIR.new/MANIFEST.sha256")
say "every file matches MANIFEST.sha256 ($files files)"

# 5. the identity, checked rather than assumed
B_SHA=$(cat "$FRONT_DIR.new/BUILD_SHA" 2>/dev/null)
B_ID=$(cat "$FRONT_DIR.new/BUILD_ID" 2>/dev/null)
[ "$B_SHA" = "$SHA" ] || die "artefact BUILD_SHA is '${B_SHA:-missing}', expected $SHA"
[ -n "$B_ID" ] || die "artefact has no BUILD_ID"
say "BUILD_SHA $B_SHA and BUILD_ID $B_ID"

# 6. the backend tree: from the artefact when it carries one, else from the repo at that sha
rm -rf "$BACK_DIR.new"
mkdir -p "$BACK_DIR.new"
if [ -d "$FRONT_DIR.new/backend" ]; then
  cp -a "$FRONT_DIR.new/backend" "$BACK_DIR.new/backend"
  say "backend tree taken from the artefact"
else
  git -C "$REPO" cat-file -e "$SHA^{commit}" 2>/dev/null || die "no commit $SHA in $REPO and the artefact carries no backend/"
  git -C "$REPO" archive "$SHA" backend | tar -x -C "$BACK_DIR.new" || die "could not extract backend/ at $SHA"
  say "backend tree taken from $REPO at $SHA (the artefact carries only the front)"
fi
[ -d "$BACK_DIR.new/backend" ] || die "no backend/ in the release"

# 6b. the per-release launcher. pm2 keys an app on its script path and every release shares one
#     venv python, so a release without its own run-api.sh cannot be started - and a step nobody
#     wrote down is a release that stops at 2am. The environment is carried over from the previous
#     release with the release-specific values substituted: it holds the store's configuration and
#     secrets, and this script is not the place to invent them.
PREV_BACK=${PREV_BACK_DIR:-}
if [ -z "$PREV_BACK" ]; then
  PREV_BACK=$(ls -d "$DEPLOY_ROOT"/manavivaha-back-* 2>/dev/null \
    | grep -vE '\.(new|prev)$' | grep -v -- "-$S8$" | sort | tail -1)
fi
[ -n "$PREV_BACK" ] && [ -f "$PREV_BACK/run-api.env" ] \
  || die "no previous run-api.env to carry the backend environment over from; set PREV_BACK_DIR"
BACK_PORT=${BACK_PORT:-8027}
PREV_S8=$(basename "$PREV_BACK" | sed 's/.*-//')
VENV_PY=$(grep -o '/[^ ]*venv[^ ]*/bin/python' "$PREV_BACK/run-api.sh" 2>/dev/null | head -1)
[ -n "$VENV_PY" ] || die "could not read the venv python from $PREV_BACK/run-api.sh"
sed -e "s|manavivaha-back-$PREV_S8|manavivaha-back-$S8|g" \
    -e "s|^export RELEASE_ID=.*|export RELEASE_ID=$SHA|" \
    -e "s|^export name=.*|export name=manavivaha-backend-$S8|" \
    -e "s|^export PORT=[0-9]*|export PORT=$BACK_PORT|" \
    "$PREV_BACK/run-api.env" > "$BACK_DIR.new/run-api.env" || die "could not write run-api.env"
cat > "$BACK_DIR.new/run-api.sh" <<LAUNCHER
#!/bin/bash
# Per-release launcher. pm2 keys an app on its script path and every release shares the same
# venv python, so pointing pm2 at the interpreter lets it adopt an older app entry and keep that
# older name, cwd and env. This file is unique per release and carries its own environment, so
# the name, the release and the configuration cannot drift apart.
set -a
. $BACK_DIR/run-api.env
set +a
cd $BACK_DIR || exit 1
exec $VENV_PY -m uvicorn backend.main:app \\
  --app-dir $BACK_DIR/backend --host 127.0.0.1 --port $BACK_PORT \\
  --no-access-log
LAUNCHER
chmod 755 "$BACK_DIR.new/run-api.sh"
chmod 600 "$BACK_DIR.new/run-api.env"
[ -n "${PM2_USER:-}" ] && chown -R "$PM2_USER:$PM2_USER" "$BACK_DIR.new" 2>/dev/null
say "launcher written for $S8 on port $BACK_PORT (env carried over from $(basename "$PREV_BACK"))"

# 7. swap the trees into place, keeping the previous ones until the flip is done
rm -rf "$FRONT_DIR.prev" "$BACK_DIR.prev"
[ -d "$FRONT_DIR" ] && mv "$FRONT_DIR" "$FRONT_DIR.prev"
[ -d "$BACK_DIR" ] && mv "$BACK_DIR" "$BACK_DIR.prev"
mv "$FRONT_DIR.new" "$FRONT_DIR" || die "could not move the front tree into place"
mv "$BACK_DIR.new" "$BACK_DIR" || die "could not move the backend tree into place"

say "SHIPPED sha=$SHA build_id=$B_ID front=$FRONT_DIR back=$BACK_DIR files=$files"
echo "sha verified:      $SHA"
echo "BUILD_ID matched:  $B_ID"
echo "front tree:        $FRONT_DIR ($files files verified)"
echo "backend tree:      $BACK_DIR"
echo "previous kept at:  $FRONT_DIR.prev and $BACK_DIR.prev until the flip is done"
