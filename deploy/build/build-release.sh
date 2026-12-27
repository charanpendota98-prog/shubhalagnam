#!/usr/bin/env bash
# Ship one release to this box FROM A PUBLISHED CI ARTEFACT.
#   build-release.sh <sha> [--artifact PATH]
#   build-release.sh <sha> --resolve-prev     print the release it would carry the env from, and stop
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
#   6. gives the tree to the app user and PROVES that user can read its run-api.env and execute
#      its launcher, refusing the build when it cannot (deploy/build/env-permission-guard.sh);
#   7. prints the three facts a flip report needs: the sha verified, the BUILD_ID matched,
#      and the tree it left on disk.
#
# THE HAND PATH, FOR A BAD DAY, IS DOCUMENTED HERE AND IS NOT THE ROUTE: download the tarball
# and its .sha256 sidecar, `sha256sum -c`, `tar -xzf`, then compare the BUILD_ID inside the
# tree with the artefact's own BUILD_ID file. That is what was done by hand for ba9a4b5e on
# 2026-12-20, and it works - it just lives in a person rather than in this file.
set -u
# The app-user readability guard. Its own file because it is tested on its own, the way
# mv-flip-refusals.sh is: one implementation, called by this script and by
# deploy/build/test-env-permission-guard.sh.
#
# The backend port has the same shape of defect and the same fix: it used to default to 8027
# while the box runs 8036/8038, so an unset variable produced a healthy backend the flip could
# never find. It is now carried forward from the running release's run-api.env and refused when
# that cannot be read (deploy/build/release-port-guard.sh, test-release-port-guard.sh).
# shellcheck source=/dev/null
. "$(dirname "$0")/env-permission-guard.sh"
. "$(dirname "$0")/release-port-guard.sh"
. "$(dirname "$0")/release-identity-guard.sh"
# The front tree's runtime directories. Same shape as the two above and for the same reason: one
# implementation, called by this script and by deploy/build/test-front-tree-writable.sh.
# shellcheck source=/dev/null
. "$(dirname "$0")/front-tree-writable.sh"
# A missing sibling file would otherwise surface as "command not found" halfway through step 6d,
# with the tree already unpacked and the refusal naming the wrong thing. Named here instead.
if ! declare -F ensure_front_tree_writable >/dev/null 2>&1; then
  echo "STOP: $(dirname "$0")/front-tree-writable.sh is missing or does not define ensure_front_tree_writable, so the front tree's runtime directories cannot be prepared. Copy it beside this script and re-run. Nothing was done." >&2
  exit 1
fi
write_launcher(){
  # $1 release dir, $2 venv python, $3 port. Prints the launcher to stdout.
  #
  # THE ENVIRONMENT IS REQUIRED, NOT OPTIONAL. This used to be `set -a` / `. run-api.env` /
  # `set +a` with nothing in between, so a failed source printed "Permission denied", carried on,
  # and exec'd uvicorn with whatever the parent environment held. That is why the live backend log
  # shows fifteen "run-api.env: Permission denied" lines next to nine "Application startup
  # complete": the service failed to read its environment and started anyway. A half-configured
  # backend does not crash, it degrades - without MANA_VIVAHA_STATE_DIR the photo gate falls back
  # to a uid-keyed lock in /tmp (backend/photo_gate.py:43) and without TSAP_DB_FILE the store falls
  # back to a file inside the release directory (backend/backup39.py:60), which the next flip moves
  # to .prev. So a start with no environment can write member data into a directory that is about
  # to be replaced, and nothing announces it.
  # 78 is the configuration-error convention: a person looking at a restart loop sees a number that
  # means "fix the environment", not "the code is broken".
  cat <<LAUNCHER
#!/bin/bash
# Per-release launcher. pm2 keys an app on its script path and every release shares the same
# venv python, so pointing pm2 at the interpreter lets it adopt an older app entry and keep that
# older name, cwd and env. This file is unique per release and carries its own environment, so
# the name, the release and the configuration cannot drift apart.
#
# THE ENVIRONMENT IS REQUIRED. A start that cannot read it must not run half-configured: the
# fallbacks are real (a uid-keyed photo lock in /tmp, a store inside the release directory), and
# they look like a working service. Exit 78 means the environment, not the code.
set -a
if [ ! -e "$1/run-api.env" ]; then
  echo "STOP: $1/run-api.env is missing; this release cannot start without its environment" >&2
  exit 78
fi
if [ ! -s "$1/run-api.env" ]; then
  echo "STOP: $1/run-api.env is empty; this release cannot start with no environment" >&2
  exit 78
fi
if ! . "$1/run-api.env"; then
  echo "STOP: $1/run-api.env could not be sourced (permissions, or a syntax error in it); refusing to start with whatever environment the caller held" >&2
  exit 78
fi
set +a
cd $1 || exit 1
exec $2 -m uvicorn backend.main:app \\
  --app-dir $1/backend --host 127.0.0.1 --port $3 \\
  --no-access-log
LAUNCHER
}

# TEST HOOK, like --resolve-prev: print the launcher this script would write, and stop. It exists
# so deploy/build/test-launcher-env-guard.sh runs the REAL launcher rather than a copy of it, the
# way the flip's refusals are tested against the real functions.
if [ "${1:-}" = "--print-launcher" ]; then
  [ $# -ge 4 ] || { echo "usage: build-release.sh --print-launcher <release dir> <venv python> <port>" >&2; exit 2; }
  write_launcher "$2" "$3" "$4"
  exit 0
fi
SHA=${1:-}
ARTIFACT=""
RESOLVE_ONLY=0
shift || true
while [ $# -gt 0 ]; do
  case "$1" in
    --artifact) ARTIFACT=${2:-}; shift 2 ;;
    --resolve-prev) RESOLVE_ONLY=1; shift ;;
    --provenance-only) PROVENANCE_ONLY=1; shift ;;
    *) echo "usage: build-release.sh <sha> [--artifact PATH] [--resolve-prev] [--provenance-only]" >&2; exit 2 ;;
  esac
done
[ -n "$SHA" ] || { echo "usage: build-release.sh <sha> [--artifact PATH] [--resolve-prev] [--provenance-only]" >&2; exit 2; }
case "$SHA" in
  [0-9a-f]*) [ ${#SHA} -eq 40 ] || { echo "sha must be the full 40 characters: $SHA" >&2; exit 2; } ;;
  *) echo "sha must be the full 40-character commit sha: $SHA" >&2; exit 2 ;;
esac
S8=$(printf '%s' "$SHA" | cut -c1-8)

DEPLOY_ENV=${DEPLOY_ENV:-/home/ubuntu/deploy.env}
[ -f "$DEPLOY_ENV" ] && . "$DEPLOY_ENV"
DEPLOY_ROOT=${DEPLOY_ROOT:-/home/ubuntu}
REPO_SLUG=${REPO_SLUG:-charanpendota98-prog/shubhalagnam}

# -- PROVENANCE ---------------------------------------------------------------------
# An artefact must have a release-artifact workflow run behind it.
#
# Why the hashes below are not enough: every check this script makes - the sidecar, the
# MANIFEST inside the tarball, BUILD_SHA - is satisfied by construction by anything that built
# the tarball, including a person with a checkout and a personal token. On 2026-12-22 this box
# deployed exactly such a tarball: release artifact-dd05420d existed, its digest matched byte for
# byte, BUILD_SHA read dd05420d, and NO release-artifact run had that head. The run is the only
# fact a hand build cannot manufacture.
#
# IT FAILS CLOSED: GitHub unreadable, tag bound to another commit, or no successful run on the
# head - each is a refusal that names which fact failed.
#
# THIS LIVED ONLY ON THE BOX UNTIL 2026-12-25, IN THE PATCHED LAUNCHER, and installing the merged
# launcher over it deleted it without anything announcing the loss. It is in the tree now, with
# deploy/build/test-provenance-guard.sh proving the three refusals and the acceptance.
#
# GITHUB_API_URL is the test hook: the guard's test points it at a local server, so the bytes
# under test are the bytes that ship. It is never set on the box.
GITHUB_API_URL=${GITHUB_API_URL:-https://api.github.com}

api_get(){ # $1 = path or full url
  local url="$1"
  case "$url" in http*) ;; *) url="$GITHUB_API_URL$url" ;; esac
  if [ -n "${GH_TOKEN:-}" ]; then
    curl -fsS --max-time 25 -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" "$url"
  else
    curl -fsS --max-time 25 -H "Accept: application/vnd.github+json" "$url"
  fi
}

runs_for(){ # $1 = full sha -> the count of successful release-artifact runs on that head
  local sha="$1" json
  json=$(api_get "/repos/$REPO_SLUG/actions/runs?head_sha=$sha&per_page=100") || return 1
  printf '%s' "$json" | python3 -c '
import json,sys
sha=sys.argv[1]
d=json.load(sys.stdin)
n=sum(1 for r in d.get("workflow_runs",[])
      if r.get("name")=="release-artifact" and r.get("status")=="completed"
      and r.get("conclusion")=="success" and r.get("head_sha")==sha)
print(n)' "$sha"
}

provenance_check(){ # $1 = tag, $2 = full sha
  local tag="$1" sha="$2" rel ref tag_type tag_commit commit n
  rel=$(api_get "/repos/$REPO_SLUG/releases/tags/$tag") || \
    die "PROVENANCE REFUSED: cannot read release $tag from GitHub, so the origin of this artefact cannot be checked. Refusing to deploy rather than trusting the bytes alone."
  # The release's target_commitish is a BRANCH NAME on workflow-published releases (it reads
  # "main"), so it binds nothing. The tag ref does: it names the commit the release hangs on.
  commit=$(printf '%s' "$rel" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("target_commitish","") or "")')
  ref=$(api_get "/repos/$REPO_SLUG/git/ref/tags/$tag") || \
    die "PROVENANCE REFUSED: release $tag exists but its tag ref cannot be read, so it cannot be tied to a commit."
  tag_type=$(printf '%s' "$ref" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("object",{}).get("type",""))')
  tag_commit=$(printf '%s' "$ref" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("object",{}).get("sha",""))')
  if [ "$tag_type" != "commit" ]; then
    tag_commit=$(api_get "/repos/$REPO_SLUG/git/tags/$tag_commit" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("object",{}).get("sha",""))')
  fi
  [ "$tag_commit" = "$sha" ] || \
    die "PROVENANCE REFUSED: tag $tag points at commit '${tag_commit:-nothing}', not at $sha (target_commitish reads '${commit:-nothing}', which is a branch name and binds nothing). Refusing: the tag name alone is not evidence of the commit."
  n=$(runs_for "$sha") || \
    die "PROVENANCE REFUSED: cannot read release-artifact runs for $sha (GitHub unreachable or rate-limited). Refusing rather than deploying an artefact whose run cannot be seen."
  [ "${n:-0}" -ge 1 ] || \
    die "PROVENANCE REFUSED: release $tag exists for commit $sha, but NO successful release-artifact workflow run has that head. A hand-built tarball passes every hash check below; the run is the only thing that tells it apart. Refusing to deploy $sha."
  say "provenance OK: release $tag is bound to $sha and backed by $n successful release-artifact run(s)"
}

# A staged tarball has no tag, so its provenance is resolved by digest: find the published asset
# whose sha256 equals these bytes, then run the same check on that release.
provenance_check_staged(){ # $1 = full sha, $2 = tarball path
  local sha="$1" tar="$2" want tag
  want=$(sha256sum "$tar" | awk '{print $1}')
  tag=$(api_get "/repos/$REPO_SLUG/releases?per_page=40" | python3 -c '
import json,sys
want=sys.argv[1]
d=json.load(sys.stdin)
for rel in d:
    for a in rel.get("assets",[]):
        if (a.get("digest") or "")=="sha256:"+want:
            print(rel.get("tag_name","")); raise SystemExit
print("")' "$want") || die "PROVENANCE REFUSED: cannot list releases to match a staged artefact by digest."
  [ -n "$tag" ] || \
    die "PROVENANCE REFUSED: no published release asset has the digest of this staged tarball (sha256 $want). A staged file that was never published has no run behind it, and this script will not ship it."
  provenance_check "$tag" "$sha"
}
FRONT_DIR=${FRONT_DIR:-$DEPLOY_ROOT/manavivaha-front-$S8}
BACK_DIR=${BACK_DIR:-$DEPLOY_ROOT/manavivaha-back-$S8}
STAGE=${STAGE:-$DEPLOY_ROOT/artifacts}

# >>> previous-release identity: the release that is RUNNING, not the one whose name sorts last
#
# WHY THIS EXISTS. Until 2026-12-25 this script picked the previous release with
#   ls -d manavivaha-back-* | grep -v .new/.prev | sort | tail -1
# which is a lexicographic sort of directory names. On 2026-12-24 it chose
# manavivaha-back-dd05420d - a Dec 22 hand-built tree - because "d" sorts after "8", while the
# tree actually running was manavivaha-back-8332ab92. The launcher it wrote therefore carried
# that tree's run-api.env, and only the 0600 on run-api.env stopped a pre-rotation env reaching a
# new release. A name is not evidence about what is running.
#
# The running release is now identified from pm2's own app list - the backend app's exec path is
# <release>/run-api.sh, which is the launcher this script writes - or from an explicit
# PREV_BACK_DIR. When neither yields exactly one answer the script stops and says what it could
# not determine. There is no fallback and no best guess: a wrong answer here carries the wrong
# environment into a release, and an empty one writes a launcher that cannot start.
PM2_HOME_DIR=${PM2_HOME_DIR:-/home/manavivaha/.pm2}

pm2_jlist(){
  # The reason goes to stderr, not to a variable: this runs inside a command substitution, so a
  # variable it set would be lost in the subshell and the caller would report an empty reason.
  local out
  if [ -n "${PM2_USER:-}" ]; then
    out=$(sudo -n -u "$PM2_USER" env PM2_HOME="$PM2_HOME_DIR" pm2 jlist 2>&1) \
      || { echo "pm2 jlist failed as ${PM2_USER} with PM2_HOME=${PM2_HOME_DIR}: $(printf '%s' "$out" | head -1)" >&2; return 1; }
  else
    out=$(env PM2_HOME="$PM2_HOME_DIR" pm2 jlist 2>&1) \
      || { echo "pm2 jlist failed with PM2_HOME=${PM2_HOME_DIR}: $(printf '%s' "$out" | head -1)" >&2; return 1; }
  fi
  printf '%s' "$out"
}

# prints the release directory, or a named reason and exit 2/3
parse_jlist(){
  python3 -c '
import json, os, sys
raw = sys.stdin.read()
start = raw.find("[")
if start < 0:
    print("pm2 jlist returned no JSON array (first 120 characters: %r)" % raw[:120], file=sys.stderr)
    sys.exit(2)
try:
    apps = json.loads(raw[start:])
except Exception as exc:
    print("pm2 jlist is not valid JSON: %s" % exc, file=sys.stderr)
    sys.exit(2)
online, seen = [], []
for a in apps:
    env = a.get("pm2_env") or {}
    name = a.get("name") or env.get("name") or "?"
    if env.get("status") != "online":
        continue
    exec_path = env.get("pm_exec_path") or ""
    args = env.get("args") or []
    if isinstance(args, str):
        args = [args]
    release = None
    if exec_path.endswith("/run-api.sh"):
        release = os.path.dirname(exec_path)
    elif "uvicorn" in exec_path or any("backend.main:app" in str(x) for x in args):
        argv = [exec_path] + [str(x) for x in args]
        for i, tok in enumerate(argv):
            if tok == "--app-dir" and i + 1 < len(argv):
                release = os.path.dirname(argv[i + 1])
    if release and os.path.basename(release).startswith("manavivaha-back-"):
        online.append((name, release))
    else:
        seen.append(name)
if len(online) == 1:
    print(online[0][1])
    sys.exit(0)
if not online:
    print("no online pm2 app is a manavivaha backend (online apps seen: %s)" %
          (", ".join(seen) if seen else "none"), file=sys.stderr)
    sys.exit(2)
print("more than one online backend: %s" % ", ".join("%s -> %s" % p for p in online), file=sys.stderr)
sys.exit(3)
'
}

resolve_prev_back(){
  # 1. an explicit answer wins, but it has to be a release directory that can be carried from
  if [ -n "${PREV_BACK_DIR:-}" ]; then
    if [ -d "$PREV_BACK_DIR" ] && [ -f "$PREV_BACK_DIR/run-api.env" ]; then
      printf '%s\n' "$PREV_BACK_DIR"
      return 0
    fi
    echo "PREV_BACK_DIR=${PREV_BACK_DIR} is not a release directory containing run-api.env" >&2
    return 4
  fi
  # 2. otherwise ask what is actually running
  local jlist why
  if ! jlist=$(pm2_jlist); then
    return 5   # pm2_jlist already said why, on stderr
  fi
  why=$(printf '%s' "$jlist" | parse_jlist 2>&1 >/tmp/.mv-prev.$$)
  local rc=$?
  local ans
  ans=$(cat /tmp/.mv-prev.$$ 2>/dev/null)
  rm -f /tmp/.mv-prev.$$
  if [ "$rc" -ne 0 ] || [ -z "$ans" ]; then
    [ -n "$why" ] && echo "$why" >&2
    [ -z "$why" ] && echo "pm2 jlist produced no release directory" >&2
    return "$([ "$rc" -ne 0 ] && echo "$rc" || echo 6)"
  fi
  if [ ! -f "$ans/run-api.env" ]; then
    echo "the running release $ans has no run-api.env to carry over" >&2
    return 7
  fi
  printf '%s\n' "$ans"
  return 0
}
# <<< previous-release identity

if [ "$RESOLVE_ONLY" = "1" ]; then
  if resolved=$(resolve_prev_back); then
    printf '%s\n' "$resolved"
    exit 0
  fi
  echo "STOP: cannot determine which release is running, so there is no environment to carry over." >&2
  echo "      Pass PREV_BACK_DIR=<release dir> explicitly, read from the live backend's cwd." >&2
  exit 1
fi

LOG=$DEPLOY_ROOT/build-$SHA.log
exec >>"$LOG" 2>&1
say(){ echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
die(){ say "STOP: $*"; echo "STOP: $*" >&2; exit 1; }

say "START ship-release $SHA (artefact path, no build)"

if [ "${PROVENANCE_ONLY:-0}" = 1 ]; then
  if [ -n "$ARTIFACT" ]; then
    provenance_check_staged "$SHA" "$ARTIFACT"
  else
    provenance_check "artifact-$S8" "$SHA"
  fi
  say "PROVENANCE-ONLY: check finished, nothing staged, nothing unpacked, nothing started"
  exit 0
fi

# Before a byte is fetched or trusted: the release, the tag and the run behind this sha.
if [ -n "$ARTIFACT" ]; then
  provenance_check_staged "$SHA" "$ARTIFACT"
else
  provenance_check "artifact-$S8" "$SHA"
fi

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
  TAG="artifact-$S8"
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
if ! PREV_BACK=$(resolve_prev_back); then
  say "STOP: cannot determine which release is running, so there is no environment to carry over"
  { echo "STOP: cannot determine which release is running, so there is no environment to carry over." >/dev/tty; } 2>/dev/null \
    || echo "STOP: cannot determine which release is running, so there is no environment to carry over." >&2
  { echo "      Pass PREV_BACK_DIR=<release dir>, read from the live backend's cwd: ls -l /proc/<pid>/cwd" >/dev/tty; } 2>/dev/null || true
  exit 1
fi
[ -f "$PREV_BACK/run-api.env" ] || die "the release $PREV_BACK has no run-api.env to carry over"
# 6b-1. THE BACKEND PORT IS A PROPERTY OF THE ECO, NOT OF THIS SCRIPT.
# This line used to read `BACK_PORT=${BACK_PORT:-8027}`. The backends here run on 8036 and 8038,
# so an unset variable wrote a launcher for 8027: the backend booted, logged "Application startup
# complete" and "Uvicorn running on http://127.0.0.1:8027", and the flip then waited 60 seconds
# for a 200 on 8036 and refused. No outage, because the refusal path worked, but the release did
# not ship and it cost a cycle - and every health signal said it had worked.
# So there is no default. The port comes from the NEW colour's eco, which is the same place the
# flip reads it; BACK_PORT is accepted only when it agrees with that. NOT from the previous
# release's run-api.env: that holds the SERVING colour's port, and a blue/green flip puts the new
# colour on the other one.
MV_ECO_BACK="${MV_ECO_BACK:-$DEPLOY_ROOT/eco-back-$S8.json}"
if ! resolve_back_port "${BACK_PORT:-}" "$MV_ECO_BACK"; then
  die "port: $port_reason Nothing was moved into place."
fi
BACK_PORT=$resolved_port
say "backend port $BACK_PORT ($port_note)"
PREV_S8=$(basename "$PREV_BACK" | sed 's/.*-//')
VENV_PY=$(grep -o '/[^ ]*venv[^ ]*/bin/python' "$PREV_BACK/run-api.sh" 2>/dev/null | head -1)
[ -n "$VENV_PY" ] || die "could not read the venv python from $PREV_BACK/run-api.sh"
sed -e "s|manavivaha-back-$PREV_S8|manavivaha-back-$S8|g" \
    -e "s|^export RELEASE_ID=.*|export RELEASE_ID=$SHA|" \
    -e "s|^export name=.*|export name=manavivaha-backend-$S8|" \
    -e "s|^export PORT=[0-9]*|export PORT=$BACK_PORT|" \
    "$PREV_BACK/run-api.env" > "$BACK_DIR.new/run-api.env" || die "could not write run-api.env"
# 6b-2. THE APP PM2 STARTS IS THE APP THIS RELEASE WRITES.
# Two files name the new backend and two steps write them: this one writes `name=` into run-api.env,
# and mv-flip.sh:539 reads the name pm2 will start out of the eco. If they disagree, pm2 runs an app
# the flip is not managing - healthy, serving, and invisible to every check the flip makes, because
# the health probe goes to a port and the buildId comes from the release. Same class as the port
# default; same fix: read the eco, compare, refuse rather than override.
if ! resolve_app_name "$BACK_DIR.new/run-api.env" "$MV_ECO_BACK" "manavivaha-backend-$S8"; then
  die "app name: $name_reason Nothing was moved into place."
fi
say "app name $resolved_name ($name_note)"
write_launcher "$BACK_DIR" "$VENV_PY" "$BACK_PORT" > "$BACK_DIR.new/run-api.sh"
chmod 755 "$BACK_DIR.new/run-api.sh"
chmod 600 "$BACK_DIR.new/run-api.env"

# 6c. THE TREE THE APP USER MUST BE ABLE TO READ, PROVED RATHER THAN ATTEMPTED.
# WHY THIS EXISTS. This used to be one line:
#   [ -n "${PM2_USER:-}" ] && chown -R "$PM2_USER:$PM2_USER" "$BACK_DIR.new" 2>/dev/null
# Three ways for that to be wrong and say nothing: PM2_USER unset skipped the chown entirely;
# the chown's failure was discarded by 2>/dev/null; and nothing then asked whether the app user
# could read a mode-600 run-api.env, so a check that only asserted "600" would have passed on the
# broken tree. The live backend log carries fifteen "run-api.sh: line 7: run-api.env: Permission
# denied" lines against nine "Application startup complete": the launcher has no set -e, so a
# failed source prints, continues with whatever the caller's environment held, and starts
# uvicorn with that PORT, those secrets and that state dir. A process that can start
# half-configured is worse than one that refuses to start, because nothing announces it.
# So this refuses the build, for the reason it found. There is no escape hatch: an opt-out here
# would be used on exactly the night it should not be, which is how the stderr got discarded.
if [ -z "${PM2_USER:-}" ]; then
  die "PM2_USER is not set. The tree would stay owned by $(id -un) and the app user could not read its mode-600 run-api.env, so the launcher would start with whatever environment the caller held. Set PM2_USER (e.g. PM2_USER=manavivaha) and re-run. Nothing was moved into place."
fi
# The chown is attempted as this user and then through sudo -n, because a deploy build may run as
# a user that cannot chown but can sudo. Both failing is the refusal, not a warning.
chown -R "$PM2_USER:$PM2_USER" "$BACK_DIR.new" 2>/dev/null \
  || sudo -n chown -R "$PM2_USER:$PM2_USER" "$BACK_DIR.new" 2>/dev/null \
  || die "could not give $BACK_DIR.new to $PM2_USER (chown refused directly and through sudo -n). Refusing to ship a tree whose backend cannot read its own environment. Nothing was moved into place."
if ! assert_prev_release_owned_by "$PREV_BACK" "$PM2_USER"; then
  die "$guard_reason Nothing was moved into place."
fi
if ! assert_app_user_can_read "$BACK_DIR.new" "$PM2_USER"; then
  die "$guard_reason Nothing was moved into place."
fi
say "app-user guard: $PM2_USER can read run-api.env (owner $(stat -c '%U:%G' "$BACK_DIR.new/run-api.env"), mode $(stat -c '%a' "$BACK_DIR.new/run-api.env")) and execute run-api.sh"
say "launcher written for $S8 on port $BACK_PORT (port and env carried over from $(basename "$PREV_BACK"))"

# 6d. THE FRONT TREE'S RUNTIME DIRECTORIES, WHICH THIS BUILD USED TO LEAVE UNWRITABLE.
# WHY THIS EXISTS. The backend above is given to the app user and the build refuses if that user
# cannot read it. The frontend tree was never given anything: it stayed root:root 755, and Next
# creates the directories it writes at runtime lazily, at the first write, and reports the failure
# only into the error log. So the live frontend spent six hours on 2026-12-26 failing every cache
# write with EACCES while serving normally:
#   Failed to update prerender cache for b996e6aa... Error: EACCES: permission denied,
#     mkdir '/home/ubuntu/manavivaha-front-0933261c/.next/cache'
# and, once that directory existed by hand, a second one behind it in .next/server/route-cache.
# The set is enumerated in deploy/build/front-tree-writable.sh from the Next version actually
# installed, not from the two paths that happened to fail first, because a third hole found after
# a release ships costs another cycle. Both functions are used: ensure says what the build placed,
# assert says what the app user can actually write, and they disagree exactly when a chown
# succeeds on a path the app user still cannot use.
if ! ensure_front_tree_writable "$FRONT_DIR.new" "$PM2_USER"; then
  die "$front_reason Nothing was moved into place."
fi
if ! assert_front_tree_writable "$FRONT_DIR.new" "$PM2_USER"; then
  die "$front_reason Nothing was moved into place."
fi
say "front-tree guard: $PM2_USER can write $(front_writable_dirs | tr '\n' ' ')in $FRONT_DIR.new"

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
