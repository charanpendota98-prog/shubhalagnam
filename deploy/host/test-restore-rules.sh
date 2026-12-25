#!/usr/bin/env bash
#
# THE RESTORE MUST REFUSE THREE THINGS THE TREE'S COPY ACCEPTED.
#
# Each of these was in the box's copy of mv-restore.sh and in no tree, so the tree's copy is the
# one that would have shipped on the next install:
#
#   1. A DESTINATION THAT ALREADY EXISTS. The failure path deletes the destination, so an existing
#      directory there is not ours to delete - a pre-existing file in it was destroyed by a failed
#      restore before this rule existed.
#   2. A SIDECAR THAT NAMES A DIFFERENT FILE. `sha256sum -c` hashes the filename INSIDE the
#      sidecar, so a directory holding an older intact archive let a truncated file pass: the check
#      answered about a different file than the one being restored.
#   3. A MANIFEST THAT DECLARES COUNTS THE ARCHIVE CANNOT SUPPLY. With data_db.json missing, six
#      collection counts went unchecked and the run printed RESTORE PASSED - a guard that cannot
#      see its own subject reporting a pass.
#
# RED FIRST: all three pass on the tree's copy of mv-restore.sh, which is why the test exists.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESTORE="$HERE/mv-restore.sh"
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
cd "$work"

key="$work/key"; printf 'not-a-real-key' > "$key"

# A minimal archive that satisfies every assertion the happy path makes.
mkdir -p tree/data/state tree/data/media/photos tree/data/stores
python3 - <<'PY'
import json, sqlite3
con = sqlite3.connect('tree/data/state/identity_phase2.sqlite3')
con.execute('create table identity_members (id integer primary key)')
con.execute('insert into identity_members default values')
con.commit(); con.close()
json.dump({'payments': [1, 2, 3], 'orders': [1, 2], 'interests': [1], 'views': [1, 2, 3, 4],
           'vendors': [1], 'registrations': [1]}, open('tree/data/state/data_db.json', 'w'))
json.dump({'ok': True}, open('tree/data/stores/saved.json', 'w'))
open('tree/data/media/photos/one.jpg', 'wb').write(b'\xff\xd8\xff\xd9')
open('tree/MANIFEST.txt', 'w').write(
    'count.users=1\nmedia_files=1\nmedia_bytes=4\ncount.payments=3\ncount.orders=2\n'
    'count.interests=1\ncount.views=4\ncount.vendors=1\ncount.registrations=1\n')
PY
media_bytes=$(stat -c %s tree/data/media/photos/one.jpg)
sed -i "s/^media_bytes=.*/media_bytes=$media_bytes/" tree/MANIFEST.txt
tar czf data.tar.gz -C tree .
openssl enc -aes-256-cbc -pbkdf2 -salt -pass file:"$key" -in data.tar.gz -out good.tar.gz.enc
sha256sum good.tar.gz.enc | awk '{print $1"  good.tar.gz.enc"}' > good.tar.gz.enc.sha256

fail=0
run() { # <name> <expect: pass|refuse> <needle> <args...>
  local name="$1" expect="$2" needle="$3"; shift 3
  local out rc
  out=$(bash "$RESTORE" "$@" 2>&1); rc=$?
  if [ "$expect" = refuse ]; then
    if [ "$rc" -eq 0 ]; then printf 'FAIL %s: exited 0, expected a refusal\n--- output ---\n%s\n' "$name" "$out"; fail=1; return; fi
  else
    if [ "$rc" -ne 0 ]; then printf 'FAIL %s: refused (%s)\n--- output ---\n%s\n' "$name" "$rc" "$out"; fail=1; return; fi
  fi
  case "$out" in
    *"$needle"*) printf 'ok   %s\n' "$name" ;;
    *) printf 'FAIL %s: did not say "%s"\n--- output ---\n%s\n' "$name" "$needle" "$out"; fail=1 ;;
  esac
}

# 0. The happy path, so a refusal below is about the rule and not about the fixture.
run "an intact archive restores" pass "RESTORE PASSED" --archive good.tar.gz.enc --key "$key" --dest "$work/out-happy"

# 1. A destination that already exists.
mkdir -p "$work/out-exists"; printf 'somebody elses file\n' > "$work/out-exists/keep.txt"
run "an existing destination is refused" refuse "destination already exists" --archive good.tar.gz.enc --key "$key" --dest "$work/out-exists"
[ -f "$work/out-exists/keep.txt" ] && echo "ok   the pre-existing file survived" || { echo "FAIL the refusal destroyed the pre-existing file"; fail=1; }

# 2. A sidecar naming a different file: good is intact, bad is the archive we ask for.
cp good.tar.gz.enc bad.tar.gz.enc
printf 'truncated' >> bad.tar.gz.enc
cp good.tar.gz.enc.sha256 bad.tar.gz.enc.sha256    # names good.tar.gz.enc, hashes good
run "a sidecar that names another file is refused" refuse "sidecar mismatch" --archive bad.tar.gz.enc --key "$key" --dest "$work/out-sidecar"

# 3. A manifest declaring counts the archive cannot supply.
mkdir -p tree2/data/state tree2/data/media/photos tree2/data/stores
cp -r tree/data/stores/. tree2/data/stores/
cp tree/data/media/photos/one.jpg tree2/data/media/photos/
cp tree/data/state/identity_phase2.sqlite3 tree2/data/state/
cp tree/MANIFEST.txt tree2/MANIFEST.txt                            # still declares count.payments=3
tar czf data2.tar.gz -C tree2 .
openssl enc -aes-256-cbc -pbkdf2 -salt -pass file:"$key" -in data2.tar.gz -out nocounts.tar.gz.enc
sha256sum nocounts.tar.gz.enc | awk '{print $1"  nocounts.tar.gz.enc"}' > nocounts.tar.gz.enc.sha256
run "a manifest with counts and no store JSON is refused" refuse "data_db.json is missing from the archive but MANIFEST.txt declares" --archive nocounts.tar.gz.enc --key "$key" --dest "$work/out-nocounts"

if [ "$fail" != 0 ]; then echo "restore rules: FAILED" >&2; exit 1; fi
echo "restore rules: 5 cases pass"
