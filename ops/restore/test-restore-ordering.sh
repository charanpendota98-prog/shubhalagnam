#!/usr/bin/env bash
# test-restore-ordering.sh - proves the order a restore needs when a backend is already running.
#
# The backend keeps the store in memory and writes that memory back on shutdown
# (_shutdown_flush_db -> DBSTORE.save(force=True), unconditional). So a restore into the data
# root while the old process is alive is undone by that process's own shutdown, seconds later,
# with no error anywhere: the files were correct, then they were not.
#
# Right order:  stop the old backend (it flushes), then restore, then start the new backend.
# Wrong order:  restore, start the new backend, then stop the old one - the new backend reads
#               the restored store and serves it, then the old flush puts the pre-restore store
#               back underneath it.
#
# This test fails if the wrong order also keeps the restore, because then it is not testing the
# ordering at all.
set -u
T=$(mktemp -d) || exit 1
trap 'rm -rf "$T"' EXIT

OLD="$T/old_backend.py"; NEW="$T/new_backend.py"
cat > "$OLD" <<'PY'
import json, signal, sys, time
store, marker = sys.argv[1], sys.argv[2]
mem = json.load(open(store))
open(marker, "w").write("up")
def flush(*_):
    json.dump(mem, open(store, "w"), ensure_ascii=False)   # unconditional, like force=True
    open(marker, "w").write("flushed")
    sys.exit(0)
signal.signal(signal.SIGTERM, flush)
while True:
    time.sleep(0.05)
PY
cat > "$NEW" <<'PY'
import json, sys
print(json.load(open(sys.argv[1]))["users"][0]["full_name"])
PY

mkstore() {
  python3 -c 'import json,sys; json.dump({"users":[{"tsap_id":"TSAP1","full_name":sys.argv[2]}]}, open(sys.argv[1],"w"))' "$1" "$2"
}
waitmark() {
  for _ in $(seq 1 60); do [ "$(cat "$1" 2>/dev/null)" = "$2" ] && return 0; sleep 0.05; done; return 1
}

case_run() {   # $1 = right|wrong ; prints the name a fresh reader sees AFTER everything settled
  local order="$1" store="$T/$1.json" mark="$T/$1.mark" pid
  mkstore "$store" "Before Restore"
  python3 "$OLD" "$store" "$mark" & pid=$!
  waitmark "$mark" up || { echo "old backend never started" >&2; return 2; }
  if [ "$order" = wrong ]; then
    mkstore "$store" "Restored Member"
    python3 "$NEW" "$store" > "$T/$1.before"     # the new backend reads the restored store
    kill -TERM "$pid"; wait "$pid" 2>/dev/null
  else
    kill -TERM "$pid"; wait "$pid" 2>/dev/null
    mkstore "$store" "Restored Member"
    python3 "$NEW" "$store" > "$T/$1.before"
  fi
  python3 "$NEW" "$store"
}

right=$(case_run right)
wrong=$(case_run wrong)
rc=0
echo "right order - a reader after the flush sees: $right"
echo "wrong order - a reader after the flush sees: $wrong"
[ "$right" = "Restored Member" ] || { echo "FAIL: the documented order did not keep the restore"; rc=1; }
if [ "$wrong" = "Restored Member" ]; then
  echo "FAIL: the wrong order kept the restore as well, so this test does not test the ordering"
  rc=1
fi
[ "$rc" -eq 0 ] && echo "PASS: the ordering decides whether the restore survives"
exit "$rc"
