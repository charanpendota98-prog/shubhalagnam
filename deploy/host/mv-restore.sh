#!/usr/bin/env bash
# mv-restore.sh - restore a Manavivaha archive into a scratch directory, or refuse.
#
# Repo path: ops/restore/mv-restore.sh   (see MORNING/RESTORE notes; commit is a deploy-agent action)
#
# Design rules, each learned from a proven failure:
#   1. The sidecar sha256 is verified BEFORE decrypting. A truncated or interrupted archive never
#      reaches openssl, because AES-256-CBC without an HMAC only reveals truncation as a padding
#      error at the end, after most of the plaintext has been written.
#   2. Any non-zero exit from openssl or tar is fatal, and the partial extraction is removed by a
#      trap. A half-extracted tree must never be left for someone to open.
#   3. The restore asserts media and store counts as well as the member count, so a database that
#      opens but is missing photos fails instead of passing.
#
# Usage:
#   mv-restore.sh --archive data-<stamp>.tar.gz.enc --key /path/to/key --dest /srv/drills/<stamp>
set -uo pipefail

ARCHIVE=""; KEY=""; DEST=""
while [ $# -gt 0 ]; do
  case "$1" in
    --archive) ARCHIVE="$2"; shift 2 ;;
    --key)     KEY="$2"; shift 2 ;;
    --dest)    DEST="$2"; shift 2 ;;
    *) echo "unknown argument: $1" >&2; exit 64 ;;
  esac
done
[ -n "$ARCHIVE" ] && [ -n "$KEY" ] && [ -n "$DEST" ] || { echo "usage: $0 --archive <file> --key <file> --dest <dir>" >&2; exit 64; }
[ -f "$ARCHIVE" ] || { echo "REFUSING: archive not found: $ARCHIVE" >&2; exit 65; }
[ -f "$KEY" ]     || { echo "REFUSING: key file not found: $KEY" >&2; exit 65; }
case "$DEST" in */manavivaha-data|*/manavivaha-data/*) echo "REFUSING: destination looks like the live data root: $DEST" >&2; exit 65 ;; esac
SIDE="$ARCHIVE.sha256"
[ -f "$SIDE" ] || { echo "REFUSING: no sidecar at $SIDE; a hash is the only truncation check this format has" >&2; exit 66; }

CREATED=0
cleanup_on_failure() {
  rc=$?
  if [ $rc -ne 0 ] && [ "$CREATED" = 1 ] && [ -d "$DEST" ]; then
    rm -rf "$DEST"
    echo "cleaned: removed the partial extraction at $DEST (exit $rc)" >&2
  fi
  exit $rc
}
trap cleanup_on_failure EXIT INT TERM

# 1. Hash first. Nothing is decrypted until the bytes are proven to be the archive that was written.
( cd "$(dirname "$ARCHIVE")" && sha256sum -c "$(basename "$SIDE")" >/dev/null 2>&1 )
if [ $? -ne 0 ]; then
  echo "REFUSING: sidecar mismatch for $(basename "$ARCHIVE"); nothing was decrypted and nothing was extracted" >&2
  exit 66
fi
echo "ok: sidecar verified before decrypt"

mkdir -p "$DEST" || { echo "REFUSING: cannot create $DEST" >&2; exit 65; }
CREATED=1
chmod 700 "$DEST"

# 2a. Decrypt. Non-zero is fatal.
openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$KEY" -in "$ARCHIVE" -out "$DEST/data.tar.gz" 2>"$DEST/.openssl.err"
rc=$?
if [ $rc -ne 0 ]; then
  echo "FAILED: openssl exited $rc: $(head -1 "$DEST/.openssl.err")" >&2
  exit 67
fi
rm -f "$DEST/.openssl.err"

# 2b. Extract. Non-zero is fatal; the trap removes whatever was written.
tar xzf "$DEST/data.tar.gz" -C "$DEST" 2>"$DEST/.tar.err"
rc=$?
if [ $rc -ne 0 ]; then
  echo "FAILED: tar exited $rc: $(head -1 "$DEST/.tar.err")" >&2
  exit 68
fi
rm -f "$DEST/data.tar.gz" "$DEST/.tar.err"
[ -f "$DEST/MANIFEST.txt" ] || { echo "FAILED: no MANIFEST.txt in the archive" >&2; exit 69; }

# 3. Assert against the manifest, not against "it opened".
python3 - "$DEST" <<'PY'
import json, os, sqlite3, sys, glob
D = sys.argv[1]
man = {}
for line in open(os.path.join(D, 'MANIFEST.txt')):
    if '=' in line:
        k, v = line.strip().split('=', 1)
        man[k] = v
problems, notes = [], []
def expect(label, got, want):
    notes.append(f"{label}: restored {got}, manifest {want}")
    if want is not None and got != want:
        problems.append(f"{label} {got} != manifest {want}")
db = os.path.join(D, 'data', 'state', 'identity_phase2.sqlite3')
if not os.path.exists(db):
    problems.append('no identity_phase2.sqlite3 in the archive')
else:
    con = sqlite3.connect('file:' + db + '?mode=ro', uri=True)
    ic = con.execute('pragma integrity_check').fetchone()[0]
    if ic != 'ok':
        problems.append(f'sqlite integrity_check returned {ic}')
    members = con.execute('select count(*) from identity_members').fetchone()[0]
    expect('members', members, int(man.get('count.users')) if man.get('count.users') else None)
media = []
for root, _, files in os.walk(os.path.join(D, 'data', 'media')):
    media += [os.path.join(root, f) for f in files]
expect('media_files', len(media), int(man.get('media_files')) if man.get('media_files') else None)
expect('media_bytes', sum(os.path.getsize(m) for m in media), int(man.get('media_bytes')) if man.get('media_bytes') else None)
photos = [m for m in media if os.sep + 'photos' + os.sep in m]
notes.append(f"photos: {len(photos)}")
if man.get('count.users') and int(man['count.users']) > 0 and len(photos) == 0:
    problems.append('no member photos in the archive')
stores = glob.glob(os.path.join(D, 'data', 'stores', '*.json'))
notes.append(f"store files: {len(stores)}")
if not stores:
    problems.append('no store JSON files in the archive')
for s in stores:
    try:
        json.load(open(s))
    except Exception as e:
        problems.append(f'store {os.path.basename(s)} does not parse: {e}')
for n in notes:
    print('  ' + n)
if problems:
    print('RESTORE FAILED')
    for p in problems:
        print('  - ' + p)
    sys.exit(1)
print('RESTORE PASSED')
PY
rc=$?
[ $rc -eq 0 ] || exit 70
CREATED=0
echo "restored to $DEST"
