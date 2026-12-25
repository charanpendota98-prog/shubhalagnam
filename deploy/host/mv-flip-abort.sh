#!/usr/bin/env bash
# Abort a flip that is holding: put Caddy back on the old colour, stop the NEW colour, leave the
# old colour running. This is the reverse of the flip and it is a command, not a description.
#
# usage: mv-flip-abort.sh <sha> <new_front_eco> <new_back_eco> [--dry-run] [--old-sha <40-char>]
#   <sha> must be the sha the flip ran with: it locates <root>/flip-caddy-backup-<sha>.path
#   --old-sha is optional. When it is not given, the old release is identified from pm2: the
#   online front app that is not the one being aborted, and the BUILD_ID in its release tree.
#
# NOTHING DESTRUCTIVE RUNS UNTIL THE RESTORE IS PROVEN TO HAVE TAKEN EFFECT.
# Two refusals stand between the restore and the deletion, in this order, and each one leaves
# BOTH colours running:
#
#   1. THE RELOAD. If `systemctl reload caddy` fails and the direct `caddy reload` also fails,
#      the command stops. It used to carry on and delete the new colour, which left Caddy
#      pointing at a config that was never loaded and a colour that no longer existed - the site
#      down, and the abort reporting success. Nothing is deleted after a failed reload.
#   2. THE PUBLIC BUILD ID. After the restore the public /healthz must serve the OLD release.
#      It used to record whatever it saw and exit 0, so an abort whose restore did not take
#      effect reported "aborted" while the site still served the new colour, and the person
#      running it stopped looking. A mismatch is a failure with the served id named, not a
#      success. When the old sha cannot be determined the command refuses to claim success and
#      says which argument settles it.
#
# Both refusals write an outcome record with a failure outcome, so the next reader sees what
# happened rather than a stale or missing file.
set -u
SHA="${1:-}"; NF_ECO="${2:-}"; NB_ECO="${3:-}"
[ -n "$SHA" ] && [ -n "$NF_ECO" ] && [ -n "$NB_ECO" ] || { echo "usage: mv-flip-abort.sh <sha> <new_front_eco> <new_back_eco> [--dry-run] [--old-sha <40-char>]" >&2; exit 2; }
DRY=""; OLD_SHA_ARG=""
shift 3
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY="--dry-run"; shift ;;
    --old-sha) OLD_SHA_ARG="${2:-}"; shift 2 ;;
    *) echo "usage: mv-flip-abort.sh <sha> <new_front_eco> <new_back_eco> [--dry-run] [--old-sha <40-char>]" >&2; exit 2 ;;
  esac
done
if [ -n "$OLD_SHA_ARG" ] && ! printf '%s' "$OLD_SHA_ARG" | grep -qE '^[0-9a-f]{40}$'; then
  echo "--old-sha must be the full 40 lowercase hex characters, got '$OLD_SHA_ARG'" >&2; exit 2
fi
# ROOT is overridable so this can be exercised in a temporary tree, the way every other tool
# here is tested. The default is the live box's and its behaviour there is unchanged.
ROOT="${MV_ABORT_ROOT:-/home/ubuntu}"
CADDYFILE="${MV_CADDYFILE:-/etc/caddy/Caddyfile}"
PM2="$ROOT/bin/mv-pm2.sh"
BAK_REC="$ROOT/flip-caddy-backup-${SHA}.path"
OUT="$ROOT/flip-abort-${SHA}.json"; LOG="$ROOT/flip-abort-${SHA}.log"
appname(){ python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$1"; }
NF_APP=$(appname "$NF_ECO") || { echo "cannot read app name from $NF_ECO" >&2; exit 2; }
NB_APP=$(appname "$NB_ECO") || { echo "cannot read app name from $NB_ECO" >&2; exit 2; }
[ -f "$BAK_REC" ] || { echo "no Caddy backup recorded at $BAK_REC - refusing to guess a rollback target" >&2; exit 2; }
BAK=$(cat "$BAK_REC")
[ -f "$BAK" ] || { echo "recorded Caddy backup $BAK does not exist - refusing" >&2; exit 2; }

# The old release's sha: the explicit argument, or the one online front app that is not the
# colour being aborted. Prints the sha, or nothing and a reason on stderr.
resolve_old_sha(){
  if [ -n "$OLD_SHA_ARG" ]; then printf '%s\n' "$OLD_SHA_ARG"; return 0; fi
  local jlist
  jlist=$($PM2 jlist 2>/dev/null) || { echo "pm2 jlist failed, so the old release cannot be identified" >&2; return 1; }
  python3 - "$NF_APP" "$jlist" <<'PY'
import json, os, sys
nf_app, raw = sys.argv[1], sys.argv[2]
start = raw.find("[")
if start < 0:
    print("pm2 jlist returned no JSON array", file=sys.stderr); sys.exit(1)
apps = json.loads(raw[start:])
cands = []
for a in apps:
    env = a.get("pm2_env") or {}
    name = a.get("name") or env.get("name") or ""
    if env.get("status") != "online" or name == nf_app:
        continue
    if not name.startswith("manavivaha-frontend-"):
        continue
    cwd = env.get("pm_cwd") or os.path.dirname(env.get("pm_exec_path") or "")
    cands.append((name, cwd))
if len(cands) != 1:
    print("expected exactly one online front app that is not %s, found %d" % (nf_app, len(cands)), file=sys.stderr)
    sys.exit(1)
name, cwd = cands[0]
bid_path = os.path.join(cwd, "BUILD_ID")
try:
    sha = open(bid_path).read().strip()
except OSError as exc:
    print("cannot read %s for %s: %s" % (bid_path, name, exc), file=sys.stderr); sys.exit(1)
print(sha)
PY
}

OLD_SHA=""
if ! OLD_SHA=$(resolve_old_sha); then
  OLD_SHA=""
fi

if [ "$DRY" = "--dry-run" ]; then
  echo "DRY RUN - nothing executed. Steps, in order:"
  echo "  1  sudo cp '$BAK' $CADDYFILE"
  echo "  2  sudo systemctl reload caddy   (fallback: sudo caddy reload --config $CADDYFILE)"
  echo "     -> if BOTH fail, STOP: nothing is deleted, both colours keep running"
  echo "  3  curl https://manavivaha.in/healthz -> must show the OLD buildId (${OLD_SHA:-UNKNOWN - pass --old-sha})"
  echo "     -> if it does not, STOP: nothing is deleted, both colours keep running"
  echo "  4  $PM2 delete $NF_APP"
  echo "  5  $PM2 delete $NB_APP"
  echo "  6  $PM2 save"
  echo "  7  write $OUT with outcome=aborted"
  echo "backup that would be restored: $BAK ($(wc -c < "$BAK") bytes, sha $(sha256sum "$BAK" | cut -c1-16))"
  [ -n "$OLD_SHA" ] || echo "WARNING: the old release could not be identified, so step 3 cannot check for a specific sha. Pass --old-sha."
  exit 0
fi
exec >>"$LOG" 2>&1
say(){ echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
pub(){ curl -s -m 8 https://manavivaha.in/healthz 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4; }
write_outcome(){ # write_outcome <outcome> <detail> <served>
  printf '{"outcome":"%s","detail":"%s","buildId_seen":"%s","old_sha":"%s","finished_utc":"%s"}\n' \
    "$1" "$2" "$3" "${OLD_SHA:-}" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$OUT"
}
say "abort start sha=$SHA restore=$BAK new_apps=$NF_APP,$NB_APP old_sha=${OLD_SHA:-UNKNOWN}"
say "public buildId before restore = '$(pub)'"

# 1. the restore itself
sudo cp "$BAK" "$CADDYFILE" || { say "cp failed - nothing changed, no colour stopped"; exit 1; }

# 2. the reload. A failed reload is a HARD STOP: nothing destructive runs after it.
if sudo systemctl reload caddy; then
  say "caddy reloaded (systemctl)"
else
  say "systemctl reload caddy failed; trying the direct reload"
  if sudo caddy reload --config "$CADDYFILE"; then
    say "caddy reloaded (caddy reload --config)"
  else
    say "STOP: BOTH reload paths failed. NOTHING has been stopped - the new colour is still running, so the site is still served. Caddy is NOT serving the restored config; fix the reload before doing anything else."
    write_outcome abort_failed_reload "both reload paths failed; nothing stopped, new colour left running" "$(pub)"
    exit 1
  fi
fi

# 3. the public build id. The restore is only real when the site serves the old release.
sleep 3
p=$(pub); say "public buildId after restore = '$p'"
if [ -z "$OLD_SHA" ]; then
  say "STOP: the old release could not be identified, so this abort cannot prove the restore took effect. NOTHING has been stopped - both colours are still running. Pass --old-sha <40-char> and run it again."
  write_outcome abort_failed_old_unknown "old release could not be identified; nothing stopped; pass --old-sha" "$p"
  exit 1
fi
if [ "$p" != "$OLD_SHA" ]; then
  say "STOP: the public buildId is '$p', not the old release '$OLD_SHA'. NOTHING has been stopped - the new colour is still running, so the site is still served. The restore did not take effect; check the Caddyfile and the reload before doing anything else."
  write_outcome abort_failed_buildid "public buildId is $p, expected the old release $OLD_SHA; nothing stopped" "$p"
  exit 1
fi

# 4. only now is it safe to stop the new colour
$PM2 delete "$NF_APP" >/dev/null 2>&1; $PM2 delete "$NB_APP" >/dev/null 2>&1; $PM2 save >/dev/null 2>&1
write_outcome aborted "caddy restored from $BAK; new colour $NF_APP/$NB_APP stopped; old colour left running" "$p"
say "abort done"; exit 0
