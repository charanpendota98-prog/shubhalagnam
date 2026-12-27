#!/usr/bin/env bash
# Restore drill for Manavivaha. Extracts an archive into a scratch dir, verifies it,
# serves it from a throwaway backend on a spare port, and times every step.
# Live data is only read. Nothing in /home/ubuntu/manavivaha-data is written.
# The drill directory ($ROOT/<UTC stamp>) is removed at the end of every run, on success
# and on failure, so no plaintext member data is left on disk. Logs and JSON reports
# are copied to /home/ubuntu/restore-drill-logs/<UTC stamp>/ first.
#
# RUN AS ROOT (or with sudo -E). The backup key is installed root:root 0400 at
# /etc/manavivaha/backup-enc.key, so a drill run as ubuntu fails at the key with a permission
# error - which reads like a restore failure and is not one. If ENC_KEY_FILE cannot be read,
# the drill says so before it extracts anything; treat that message as an access problem, not
# as a damaged archive.
#
# usage: mv-restore-drill.sh <archive.tar.gz|archive.tar.gz.enc> [--serve]
# env:   LIVE=/home/ubuntu/manavivaha-data  ROOT=/srv/drills  PORT=8099
#        RELEASE=/home/ubuntu/releases/manavivaha-back-<sha8>   (needed with --serve)
#        ENC_KEY_FILE=/path/to/key                            (needed for .enc)
set -Eeuo pipefail
umask 077

ARCHIVE="${1:?usage: mv-restore-drill.sh <archive> [--serve]}"
SERVE="${2:-}"
LIVE="${LIVE:-/home/ubuntu/manavivaha-data}"
ROOT="${ROOT:-/srv/drills}"
PORT="${PORT:-8099}"
RELEASE="${RELEASE:-}"
ENC_KEY_FILE="${ENC_KEY_FILE:-}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DRILL="$ROOT/$STAMP"
PM2_NAME="mv-drill-${STAMP,,}"
LOG_KEEP="${LOG_KEEP:-/home/ubuntu/restore-drill-logs}"
cleanup_drill() {
  rc=$?
  set +e
  pm2 delete "$PM2_NAME" >/dev/null 2>&1 || true
  if [ -d "$DRILL" ]; then
    mkdir -p "$LOG_KEEP/$STAMP" || true
    find "$DRILL" -maxdepth 1 -type f \( -name '*.log' -o -name '*.json' -o -name '*.txt' \) \
      -exec cp -a {} "$LOG_KEEP/$STAMP/" \; 2>/dev/null || true
    rm -rf "$DRILL"
    if [ -d "$DRILL" ]; then
      printf 'cleanup: FAILED to remove %s\n' "$DRILL"
    else
      printf 'cleanup: removed %s (exit %s); logs kept in %s/%s\n' "$DRILL" "$rc" "$LOG_KEEP" "$STAMP"
    fi
  fi
  exit "$rc"
}
trap cleanup_drill EXIT
mkdir -p "$DRILL"
T_ALL=$(date +%s)
log() { printf '%s\n' "$*"; }

log "=== restore drill $STAMP ==="
log "archive: $ARCHIVE ($(stat -c%s "$ARCHIVE") bytes)"
log "live (read-only): $LIVE"

T=$(date +%s)
if [[ "$ARCHIVE" == *.enc ]]; then
  [[ -n "$ENC_KEY_FILE" ]] || { log "FAIL: ENC_KEY_FILE required for an encrypted archive"; exit 1; }
  [[ -f "$ENC_KEY_FILE" ]] || { log "FAIL: ENC_KEY_FILE=$ENC_KEY_FILE does not exist"; exit 1; }
  [[ -r "$ENC_KEY_FILE" ]] || { log "FAIL(access, not a damaged archive): ENC_KEY_FILE=$ENC_KEY_FILE exists but is not readable by $(id -un). The key is installed root:root 0400, so run this drill as root (or with sudo -E)."; exit 1; }
  openssl enc -d -aes-256-cbc -pbkdf2 -in "$ARCHIVE" -out "$DRILL/restore.tar.gz" -pass "file:$ENC_KEY_FILE"
  ARCHIVE="$DRILL/restore.tar.gz"
fi
tar -xzf "$ARCHIVE" -C "$DRILL"
log "step.extract_seconds=$(( $(date +%s) - T ))"

T=$(date +%s)
if [ -f "$DRILL/MANIFEST.sha256" ]; then
  ( cd "$DRILL" && sha256sum -c --quiet MANIFEST.sha256 ) && log "checksum: every file matches MANIFEST.sha256"
else
  log "checksum: no MANIFEST.sha256 in archive"
fi
log "step.checksum_seconds=$(( $(date +%s) - T ))"

T=$(date +%s)
python3 - "$DRILL" "$LIVE" <<'PY'
import hashlib, json, os, sqlite3, sys
drill, live = sys.argv[1], sys.argv[2]
problems, notes = [], []

def load_db(path):
    try:
        with open(path) as fh:
            return json.load(fh), None
    except Exception as exc:
        return None, str(exc)

def collection_counts(db):
    return {k: len(v) for k, v in db.items() if isinstance(v, (list, dict))}

restored, err = load_db(os.path.join(drill, "data", "state", "data_db.json"))
if restored is None:
    problems.append("restored core DB unreadable: %s" % err)
    restored = {}

capture = {}
mf = os.path.join(drill, "MANIFEST.txt")
if os.path.exists(mf):
    for line in open(mf):
        line = line.strip()
        if line.startswith("count.") and "=" in line:
            k, v = line.split("=", 1)
            try:
                capture[k[6:]] = int(v)
            except ValueError:
                pass
        elif line.startswith(("media_files=", "media_bytes=")):
            k, v = line.split("=", 1)
            capture[k] = int(v)

live_db, live_err = load_db(os.path.join(live, "state", "data_db.json"))
rc = collection_counts(restored)
lc = collection_counts(live_db) if live_db else {}

for key in ("users", "payments", "interests", "views", "saves"):
    if key not in rc:
        continue
    line = "%s: restored=%d" % (key, rc[key])
    if key in capture:
        line += " at_capture=%d" % capture[key]
    if key in lc:
        line += " live_now=%d" % lc[key]
    notes.append(line)

users = restored.get("users") or []
if users:
    approved = sum(1 for u in users if u.get("is_approved") in (True, "true", "True", "1"))
    with_phone = sum(1 for u in users if str(u.get("phone") or "").strip())
    with_tsap = sum(1 for u in users if str(u.get("tsap_id") or "").strip())
    created = sorted(str(u.get("created_at") or "") for u in users if u.get("created_at"))
    notes.append("users query: %d approved, %d with a phone, %d with a tsap_id" % (approved, with_phone, with_tsap))
    if created:
        notes.append("users query: earliest=%s latest=%s" % (created[0][:19], created[-1][:19]))
    if users and not (with_phone == len(users) and with_tsap == len(users)):
        problems.append("some user rows are missing phone or tsap_id, which the startup gate rejects")

payments = restored.get("payments") or []
if payments:
    by_status = {}
    total = 0
    for p in payments:
        st = str(p.get("status") or "unknown")
        by_status[st] = by_status.get(st, 0) + 1
        try:
            total += int(p.get("amount") or 0)
        except (TypeError, ValueError):
            pass
    notes.append("payments query: %d rows, by status %s, amount total %d" % (len(payments), by_status, total))

media_root = os.path.join(drill, "data", "media")
suffixes = (".jpg", ".jpeg", ".png", ".webp", ".webm", ".mp3", ".m4a", ".pdf")
referenced, missing_refs = 0, []
for u in users:
    for v in u.values():
        if isinstance(v, str) and v.lower().endswith(suffixes):
            referenced += 1
            base = os.path.basename(v.split("?")[0])
            hits = [p for p in (os.path.join(media_root, base), os.path.join(media_root, "photos", base),
                                os.path.join(media_root, "voice", base), os.path.join(media_root, "cards", base),
                                os.path.join(media_root, "jathakam", base)) if os.path.exists(p)]
            if not hits:
                missing_refs.append(base)
notes.append("member records reference %d media files; %d not found after restore" % (referenced, len(missing_refs)))
if missing_refs:
    problems.append("media referenced by records but absent after restore: %s" % missing_refs[:5])

for name in sorted(os.listdir(os.path.join(drill, "data", "state"))):
    if not name.endswith((".sqlite3", ".db")):
        continue
    p = os.path.join(drill, "data", "state", name)
    try:
        con = sqlite3.connect(p)
        ok = con.execute("PRAGMA integrity_check").fetchone()[0]
        if ok != "ok":
            problems.append("sqlite %s integrity_check=%s" % (name, ok))
            con.close()
            continue
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        counts = {t: con.execute('SELECT count(*) FROM "%s"' % t).fetchone()[0] for t in tables}
        con.close()
        notes.append("sqlite %s: integrity ok, table rows %s" % (name, counts))
    except Exception as exc:
        problems.append("sqlite %s: %s" % (name, exc))

def walk(root):
    out = {}
    for r, _d, files in os.walk(root):
        for f in files:
            p = os.path.join(r, f)
            out[os.path.relpath(p, root)] = os.path.getsize(p)
    return out

rm = walk(media_root)
lm = walk(os.path.join(live, "media"))
line = "media: restored %d files / %d bytes" % (len(rm), sum(rm.values()))
if "media_files" in capture:
    line += ", at_capture %d files / %s bytes" % (capture["media_files"], capture.get("media_bytes", "?"))
line += ", live_now %d files / %d bytes" % (len(lm), sum(lm.values()))
notes.append(line)

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()

same = diff = 0
for rel in list(rm)[:25]:
    lp = os.path.join(live, "media", rel)
    if not os.path.exists(lp):
        continue
    if sha(os.path.join(media_root, rel)) == sha(lp):
        same += 1
    else:
        diff += 1
notes.append("media spot-check by sha256: %d identical, %d different (first 25 shared files)" % (same, diff))

for n in notes:
    print("note:", n)
for p in problems:
    print("PROBLEM:", p)
if problems:
    sys.exit(1)
PY
log "step.verify_seconds=$(( $(date +%s) - T ))"

if [ "$SERVE" = "--serve" ]; then
  [[ -n "$RELEASE" && -d "$RELEASE/backend" ]] || { log "FAIL: RELEASE must point at a backend release dir for --serve"; exit 1; }
  T=$(date +%s)
  pm2 jlist > "$DRILL/jlist.json"
  ECO_PY="${ECO_PY:-$(cd "$(dirname "$0")" && pwd)/mv-drill-eco.py}"
  [ -f "$ECO_PY" ] || { log "FAIL: mv-drill-eco.py not found next to this script ($ECO_PY)"; exit 1; }
  python3 "$ECO_PY" --self-test > "$DRILL/eco-self-test.log" 2>&1 || {
    log "FAIL: drill ecosystem self-test failed, see $DRILL/eco-self-test.log"; exit 1; }
  log "eco self-test: $(tail -1 "$DRILL/eco-self-test.log")"
  python3 "$ECO_PY" "$DRILL/jlist.json" "$RELEASE" "$DRILL" "$PORT" "$PM2_NAME" "$LIVE" > "$DRILL/eco.json"
  pm2 start "$DRILL/eco.json" --update-env >/dev/null
  ok=0
  for i in $(seq 1 60); do
    code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/api/health" || true)
    if [ "$code" = "200" ]; then ok=$i; break; fi
    sleep 1
  done
  if [ "$ok" = 0 ]; then
    log "FAIL: throwaway backend did not become healthy on $PORT; log:"
    pm2 logs "$PM2_NAME" --lines 30 --nostream || true
    pm2 delete "$PM2_NAME" >/dev/null 2>&1 || true
    exit 1
  fi
  log "served on 127.0.0.1:$PORT after ${ok}s; health 200"
  for p in /api/stats /api/channels; do
    log "probe $p -> $(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT$p")"
  done
  curl -s "http://127.0.0.1:$PORT/api/stats" | head -c 400; echo
  pm2 delete "$PM2_NAME" >/dev/null 2>&1 || true
  log "throwaway process removed"
  log "step.serve_seconds=$(( $(date +%s) - T ))"
fi

log "DRILL_DIR=$DRILL"
log "total_seconds=$(( $(date +%s) - T_ALL ))"
