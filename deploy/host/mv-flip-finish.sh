#!/usr/bin/env bash
# Finish a flip that is holding, after the external gates (og guard + pin-to-pin) have passed:
# stop the old colour and write the completed result. Until this runs, both colours are up.
#
# usage: mv-flip-finish.sh <sha> <old_front_app> <old_back_app> <buildid> [--dry-run]
set -u
SHA="${1:-}"; OLD_F="${2:-}"; OLD_B="${3:-}"; BID="${4:-}"; DRY="${5:-}"
[ -n "$SHA" ] && [ -n "$OLD_F" ] && [ -n "$OLD_B" ] && [ -n "$BID" ] || { echo "usage: mv-flip-finish.sh <sha> <old_front_app> <old_back_app> <buildid> [--dry-run]" >&2; exit 2; }
PM2="/home/ubuntu/bin/mv-pm2.sh"
OUT="/home/ubuntu/flip-result-${SHA}.json"; LOG="/home/ubuntu/flip-${SHA}.log"
if [ "$DRY" = "--dry-run" ]; then
  echo "DRY RUN - nothing executed. Steps, in order:"
  echo "  1  confirm https://manavivaha.in/healthz still shows $BID"
  echo "  2  $PM2 delete $OLD_F"
  echo "  3  $PM2 delete $OLD_B"
  echo "  4  $PM2 save"
  echo "  5  write $OUT with outcome=completed, buildId_seen=$BID"
  exit 0
fi
exec >>"$LOG" 2>&1
say(){ echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
pub(){ curl -s -m 8 https://manavivaha.in/healthz 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4; }
p=$(pub)
if [ "$p" != "$BID" ]; then
  say "REFUSING to stop the old colour: public buildId is '$p', expected '$BID'"
  printf '{"outcome":"not_finished","detail":"public buildId %s != expected %s; old colour left running","buildId_seen":"%s","finished_utc":"%s"}\n' "$p" "$BID" "$p" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "/home/ubuntu/flip-finish-${SHA}.json"
  exit 1
fi
say "gates passed, public buildId=$p -> stopping old colour $OLD_F $OLD_B"
$PM2 delete "$OLD_F" >/dev/null 2>&1; $PM2 delete "$OLD_B" >/dev/null 2>&1; $PM2 save >/dev/null 2>&1
# THE OLD COLOUR FLUSHES ITS IN-MEMORY STORE ON SHUTDOWN (backend/main.py lifespan hook).
# Anything the new colour wrote during the hold can be overwritten by the older process at
# exactly this moment. Store read 2 in mv-flip.sh happens BEFORE this, so until now nothing
# noticed. Two checks after the stop, and a failure means the flip is NOT done.
S8=$(printf "%s" "$SHA" | cut -c1-8)
STORE_FILE="${STORE_FILE:-/home/ubuntu/manavivaha-data/state/data_db.json}"
STORE_PRE="/var/lib/manavivaha/flip-${S8}-store-pre.json"
POST_OK=1
bash /home/ubuntu/bin/mv-postflip-checks.sh store-owner "$STORE_FILE" || POST_OK=0
# The snapshot lives in /var/lib/manavivaha (drwx------ root:root). A plain test -f as the deploy
# user reports a file that is right there as absent, which would fail this check for the wrong
# reason and report "the store did not survive" when nothing was wrong with the store. Same defect
# as the one fixed in mv-postflip-checks.sh: ask as root.
if sudo test -f "$STORE_PRE"; then
  bash /home/ubuntu/bin/mv-postflip-checks.sh store-compare "$STORE_PRE" "$STORE_FILE" || POST_OK=0
else
  say "POST-FLIP CHECK: no pre-flip store snapshot at $STORE_PRE, so the store cannot be compared"
  POST_OK=0
fi
if [ "$POST_OK" != "1" ]; then
  say "POST-FLIP CHECK FAILED: the store did not survive the old colour being stopped"
  printf '{"outcome":"completed_store_check_failed","detail":"old colour %s/%s stopped but the post-stop store check failed; see %s. Restore from the newest archive proved restorable before this flip.","buildId_seen":"%s","finished_utc":"%s"}\n' \
    "$OLD_F" "$OLD_B" "$LOG" "$p" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "/home/ubuntu/flip-postcheck-${SHA}.json"
  exit 1
fi
say "post-stop store check passed: owned by the pm2 user, and the store is a superset of the pre-flip snapshot"
# THE PRE-FLIP SNAPSHOT IS A FULL COPY OF MEMBER DATA. Keep it only while it is evidence.
# Checks passed: delete it, the flip is recorded and nothing needs the copy.
# Checks failed: the block above exits before this line, so the snapshot is kept - that is the
# file somebody reconciles against. Never keep more than the current flip's snapshot plus a
# failed one, and prune a failed one after seven days, saying so in the log.
sudo rm -f "$STORE_PRE" && say "pre-flip store snapshot deleted (checks passed): $STORE_PRE"
for old in $(sudo find /var/lib/manavivaha -maxdepth 1 -name "flip-*-store-pre.json" -mtime +7 2>/dev/null); do
  sudo rm -f "$old" && say "pruned a failed flip store snapshot older than 7 days: $old"
done
printf '{"outcome":"completed","detail":"og guard and pin-to-pin passed; old colour %s/%s stopped; new colour live","buildId_seen":"%s","finished_utc":"%s"}\n' "$OLD_F" "$OLD_B" "$p" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$OUT"
say "flip completed"; exit 0
