#!/usr/bin/env bash
# mv-grants-drill.sh - prove that a member's per-viewer privacy settings SURVIVE a backup and a restore,
# rather than that a file is present.
#
# Why this exists: data/state/profile_grants.json holds every member's birth-visibility mode and every
# per-member grant. The default mode is public, so a restore that comes back without that file turns
# every withheld horoscope public, with no error and no warning. A test that a file exists proves the
# file; it does not prove the settings inside it came back, so this drill creates a grant, backs it up,
# restores into a scratch directory, and reads the grant back - then breaks the archive three ways and
# insists the restore refuses each time.
#
# Hermetic: every path is under a temp dir. Nothing here reads or writes live data.
#
# Usage: mv-grants-drill.sh [--keep]
#   Without --keep the temp tree is always deleted, including on failure (only the logs are kept).
#   MV_BACKUP / MV_BACKUP_SHA256      path to mv-backup.sh and the sha256 of the bytes to run
#   MV_RESTORE / MV_RESTORE_SHA256    path to mv-restore.sh and the sha256 of the bytes to run
#   Both hashes are REQUIRED. The drill refuses a script whose bytes the caller did not name, which
#   is how the drifted deploy/host copy of mv-restore.sh is caught instead of exercised: the caller
#   names the canonical file's hash, and the fallback path cannot satisfy it.
# exit 0 = every case behaved, 1 = at least one did not, 2 = a script it must run is missing,
# not executable, or not the bytes the caller named.
set -uo pipefail

SELF_DIR=$(cd "$(dirname "$0")" && pwd)
MV_BACKUP="${MV_BACKUP:-$SELF_DIR/../oci/mv-backup.sh}"
# Prefer the canonical copy in ops/restore; deploy/host holds an older copy that has drifted.
if [ -z "${MV_RESTORE:-}" ]; then
  if [ -f "$SELF_DIR/../../ops/restore/mv-restore.sh" ]; then MV_RESTORE="$SELF_DIR/../../ops/restore/mv-restore.sh"
  else MV_RESTORE="$SELF_DIR/mv-restore.sh"; fi
fi
KEEP=0
[ "${1:-}" = "--keep" ] && KEEP=1

pass=0; failn=0
check() { if [ "$2" = 1 ]; then echo "  PASS $1"; pass=$((pass+1)); else echo "  FAIL $1"; failn=$((failn+1)); fi; }
note() { echo "  $*"; }

# The two scripts this drill runs come from the environment, so each one's identity is an argument:
# the caller names the sha256 it expects beside the path, and the drill refuses anything else before
# the first case runs. A hash that the drill computed for itself and then compared with itself would
# say nothing; naming it is what makes "the bytes I ran are the bytes I meant" a claim the caller
# makes and the drill checks. This is also what catches the drifted copy: naming ops/restore's hash
# means the deploy/host fallback below cannot be exercised by accident.
for f in "$MV_BACKUP" "$MV_RESTORE"; do
  [ -f "$f" ] || { echo "missing: $f" >&2; exit 2; }
done
[ -x "$MV_BACKUP" ] || { echo "not executable: $MV_BACKUP" >&2; exit 2; }
[ -n "${MV_BACKUP_SHA256:-}" ] || { echo "MV_BACKUP_SHA256 is required: name the sha256 of the backup script to run" >&2; exit 2; }
BACKUP_SHA=$(sha256sum "$MV_BACKUP" | cut -d' ' -f1)
[ "$BACKUP_SHA" = "$MV_BACKUP_SHA256" ] || { echo "refusing $MV_BACKUP: it is $BACKUP_SHA, not the $MV_BACKUP_SHA256 the caller named" >&2; exit 2; }
echo "  backup script $MV_BACKUP sha256 $BACKUP_SHA"
[ -x "$MV_RESTORE" ] || { echo "not executable: $MV_RESTORE" >&2; exit 2; }
[ -n "${MV_RESTORE_SHA256:-}" ] || { echo "MV_RESTORE_SHA256 is required: name the sha256 of the restore script to run" >&2; exit 2; }
RESTORE_SHA=$(sha256sum "$MV_RESTORE" | cut -d' ' -f1)
[ "$RESTORE_SHA" = "$MV_RESTORE_SHA256" ] || { echo "refusing $MV_RESTORE: it is $RESTORE_SHA, not the $MV_RESTORE_SHA256 the caller named" >&2; exit 2; }
echo "  restore script $MV_RESTORE sha256 $RESTORE_SHA"

R=$(mktemp -d /tmp/mv-grants-drill-XXXXXX)
# The drill restores real archives, so its temp tree holds plaintext member-shaped data: a restored
# state dir, a decrypted tar, an unpacked archive. Leaving that behind on failure is how the hourly
# plaintext sweep came to report a drill's own working directory on 2026-12-25. So the tree is ALWAYS
# removed, and what survives a failure is the logs only - enough to diagnose, nothing to leak.
cleanup() {
  local rc=$?
  if [ "$rc" -ne 0 ] && [ "$KEEP" = 0 ]; then
    mkdir -p "$R-logs" 2>/dev/null
    cp "$R"/*.log "$R-logs"/ 2>/dev/null
    echo "logs kept in $R-logs (the restored and decrypted trees are deleted)" >&2
  fi
  [ "$KEEP" = 1 ] || rm -rf "$R"
  return $rc
}
trap cleanup EXIT

# ---- fixture: a store with one member, one photo, one store file, a grant that must survive
mkdir -p "$R/data/state" "$R/data/media/photos" "$R/data/stores" "$R/hostbin" "$R/live"
printf '{"users":[{"id":1,"tsap_id":"m1"}],"interests":[],"payments":[],"views":[],"saves":[]}\n' > "$R/data/state/data_db.json"
printf '{"mode":"MODE_PRIVATE","grants":{"m1":{"birth":false,"photo":true,"note":"must survive"}}}\n' > "$R/data/state/profile_grants.json"
printf '{"event":"grant_set","member":"m1"}\n' > "$R/data/state/profile_grants_log.jsonl"
echo photo > "$R/data/media/photos/p.jpg"
printf '{"store":"one"}\n' > "$R/data/stores/s.json"
printf '#!/bin/sh\n' > "$R/hostbin/mv-x.sh"
printf 'export EXAMPLE=1\n' > "$R/live/run-api.env"
printf 'KEY' > "$R/key.outside"
python3 - "$R/data/state/identity_phase2.sqlite3" <<'PY'
import sqlite3, sys
con = sqlite3.connect(sys.argv[1])
con.execute("create table identity_members(id integer primary key, tsap_id text)")
con.execute("insert into identity_members(id, tsap_id) values (1,'m1')")
con.commit(); con.close()
PY

backup() { # backup <dest>
  DATA="$R/data" DEST="$1" WORKROOT="$R" ENC_KEY_FILE="$R/key.outside" \
  HOST_BIN="$R/hostbin" HOST_LOCALBIN="$R/none" HOST_UNITS="$R/none" \
  LIVE_ROOT="$R/live" LIVE_ENV_FILE="$R/live/run-api.env" \
  bash "$MV_BACKUP" > "$R/backup.log" 2>&1
}

echo "case 1: a grant is created, backed up, restored, and read back"
backup "$R/backups"
rc=$?
enc=$(find "$R/backups" -name 'data-*.tar.gz.enc' | head -1)
[ $rc -eq 0 ] && [ -n "$enc" ] && r=1 || r=0
check "the backup produces an archive" $r
if [ -z "$enc" ]; then note "backup output:"; tail -5 "$R/backup.log"; fi

man=$(openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$R/key.outside" -in "$enc" 2>/dev/null | tar -xzO MANIFEST.txt 2>/dev/null)
echo "$man" | grep -qx "state.profile_grants=present" && r=1 || r=0
check "the manifest records that the grants store was present" $r
echo "$man" | grep -q "^state.profile_grants_sha256=" && r=1 || r=0
check "the manifest records the hash of the settings" $r

bash "$MV_RESTORE" --archive "$enc" --key "$R/key.outside" --dest "$R/restored" > "$R/restore.log" 2>&1
rc=$?
[ $rc -eq 0 ] && r=1 || r=0
check "the restore passes" $r
if [ $rc -ne 0 ]; then note "restore output:"; tail -6 "$R/restore.log"; fi

python3 - "$R/data/state/profile_grants.json" "$R/restored/data/state/profile_grants.json" <<'PY'
import json, sys
want = json.load(open(sys.argv[1]))
got = json.load(open(sys.argv[2]))
g = got.get("grants", {}).get("m1", {})
ok = (got.get("mode") == want["mode"]
      and g.get("birth") is want["grants"]["m1"]["birth"]
      and g.get("photo") is want["grants"]["m1"]["photo"]
      and g.get("note") == want["grants"]["m1"]["note"])
sys.exit(0 if ok else 1)
PY
[ $? -eq 0 ] && r=1 || r=0
check "the restored grant has the values that were backed up, not just a file that exists" $r

grep -q "profile_grants: present" "$R/restore.log" && r=1 || r=0
check "the restore says it read the settings rather than assuming them" $r

# ---- helpers for the three refusals: repack an archive with a modification
repack() { # repack <src.enc> <dest.enc> <python-or-shell mutator run inside the tree>
  local src="$1" dst="$2" mut="$3" w="$R/repack"
  rm -rf "$w"; mkdir -p "$w"
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$R/key.outside" -in "$src" -out "$w/data.tar.gz" 2>/dev/null || return 1
  tar xzf "$w/data.tar.gz" -C "$w" || return 1
  ( cd "$w" && eval "$mut" ) || return 1
  rm -f "$w/data.tar.gz"
  tar -C "$w" -czf "$w/data.tar.gz" data env host MANIFEST.txt MANIFEST.sha256 2>/dev/null || tar -C "$w" -czf "$w/data.tar.gz" . || return 1
  mkdir -p "$(dirname "$dst")"
  openssl enc -aes-256-cbc -pbkdf2 -pass file:"$R/key.outside" -in "$w/data.tar.gz" -out "$dst" 2>/dev/null || return 1
  ( cd "$(dirname "$dst")" && sha256sum "$(basename "$dst")" > "$(basename "$dst").sha256" )
}

echo "case 2: the manifest says present, the file is missing -> the restore refuses"
repack "$enc" "$R/broken/missing.enc" 'rm -f data/state/profile_grants.json'
bash "$MV_RESTORE" --archive "$R/broken/missing.enc" --key "$R/key.outside" --dest "$R/r-missing" > "$R/r-missing.log" 2>&1
rc=$?
[ $rc -ne 0 ] && r=1 || r=0
check "a restore missing the settings fails instead of defaulting them public" $r
grep -q "profile_grants.json was present when this archive was made" "$R/r-missing.log" && r=1 || r=0
check "and says which claim it is checking" $r
[ ! -d "$R/r-missing" ] && r=1 || r=0
check "and leaves no half-restored tree behind" $r

echo "case 3: the settings came back with a different value -> the restore refuses"
repack "$enc" "$R/broken/altered.enc" 'python3 - <<PY
import json
p="data/state/profile_grants.json"
d=json.load(open(p))
d["grants"]["m1"]["birth"]=True
json.dump(d, open(p,"w"))
PY'
bash "$MV_RESTORE" --archive "$R/broken/altered.enc" --key "$R/key.outside" --dest "$R/r-altered" > "$R/r-altered.log" 2>&1
rc=$?
[ $rc -ne 0 ] && r=1 || r=0
check "settings that are not the settings that were backed up fail the restore" $r
grep -q "does not match the manifest" "$R/r-altered.log" && r=1 || r=0
check "and the failure names the hash, not just a parse error" $r

echo "case 4: an archive that does not say whether the settings were there -> the restore refuses"
repack "$enc" "$R/broken/noclaim.enc" 'grep -v "^state.profile_grants" MANIFEST.txt > MANIFEST.txt.new && mv MANIFEST.txt.new MANIFEST.txt'
bash "$MV_RESTORE" --archive "$R/broken/noclaim.enc" --key "$R/key.outside" --dest "$R/r-noclaim" > "$R/r-noclaim.log" 2>&1
rc=$?
[ $rc -ne 0 ] && r=1 || r=0
check "an archive from before the fix is refused rather than silently defaulted" $r
grep -q "does not say whether profile_grants.json" "$R/r-noclaim.log" && r=1 || r=0
check "and the refusal says exactly what is unknown" $r

echo "case 5: the same archive with the check explicitly waived still restores"
bash "$MV_RESTORE" --archive "$R/broken/noclaim.enc" --key "$R/key.outside" --dest "$R/r-waived" --allow-unverified-grants > "$R/r-waived.log" 2>&1
rc=$?
[ $rc -eq 0 ] && r=1 || r=0
check "the waiver restores when a person has taken the decision" $r
grep -q "UNVERIFIED, allowed by --allow-unverified-grants" "$R/r-waived.log" && r=1 || r=0
check "and the output says the settings were not verified" $r

echo
echo "grants drill: $pass passed, $failn failed"
if [ "$KEEP" = 1 ]; then
  echo "NOTE: --keep was passed, so $R is still on disk and it contains restored plaintext data. Delete it when you are done." >&2
fi
[ "$failn" -eq 0 ]
