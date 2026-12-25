#!/usr/bin/env bash
# mv-migrate-verify.sh - move a Manavivaha data root to another box and prove it arrived.
#
# Why this exists: a migration either keeps the members or quietly loses the tail, and the
# difference is never visible in "rsync finished". This script copies the data root and then
# compares named numbers on both sides, using the SAME definitions the flip uses
# (/home/ubuntu/bin/mv-store-count.py): doc_hash is sha256 of the store document with "saved_at"
# removed and keys sorted, so two stores taken at different moments compare equal when nothing
# but the timestamp changed.
#
# It refuses in three situations where a silent pass would be worse than a failure:
#   - the source still has a uvicorn backend running (it holds the store in memory and rewrites
#     it on shutdown, so a copy taken now is a copy of a store that is about to be replaced),
#     unless --source-stopped is passed after you have actually stopped it;
#   - the destination has a uvicorn backend running (it would hold and rewrite what we just put
#     there);
#   - a side cannot be read at all. Unreadable is never treated as absent, and absent is never
#     treated as empty.
#
# Usage:
#   mv-migrate-verify.sh SRC DST [--source-stopped] [--no-rsync] [--json]
#     SRC, DST   a local path, or user@host:/path
#     --no-rsync copy nothing, only compare what is already there
#     --json     machine-readable result on stdout
#
# Run it as root, or as the user that owns the data root: a 0700 data root is unreadable to
# anyone else, and the script tells you that rather than reporting an empty store.
#
# Env:
#   MV_SSH     ssh command prefix, e.g. "ssh -i /path/key -o StrictHostKeyChecking=yes"
#              (default: "ssh"). Used for any user@host side and for the remote inspector.
#
# Exit: 0 every compared number matches; 1 a number differs; 2 refused (unsafe or unreadable);
#       3 usage.
set -uo pipefail

SRC=""
DST=""
SOURCE_STOPPED=0
DO_RSYNC=1
JSON=0
MV_SSH="${MV_SSH:-ssh}"

while [ $# -gt 0 ]; do
  case "$1" in
    --source-stopped) SOURCE_STOPPED=1 ;;
    --no-rsync)       DO_RSYNC=0 ;;
    --json)           JSON=1 ;;
    -h|--help)        sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*)               echo "unknown option: $1" >&2; exit 3 ;;
    *)                if [ -z "$SRC" ]; then SRC="$1"; elif [ -z "$DST" ]; then DST="$1"; else
                        echo "too many arguments: $1" >&2; exit 3; fi ;;
  esac
  shift
done

if [ -z "$SRC" ] || [ -z "$DST" ]; then
  echo "usage: $0 SRC DST [--source-stopped] [--no-rsync] [--json]" >&2
  exit 3
fi

say() { printf '%s\n' "$*" >&2; }

# --- split a side spec into (host, path). host empty means local.
split_side() {
  case "$1" in
    *:*) SIDE_HOST="${1%%:*}"; SIDE_PATH="${1#*:}" ;;
    *)   SIDE_HOST="";         SIDE_PATH="$1" ;;
  esac
}

run_on() { # run_on <host|""> <command...>
  local host="$1"; shift
  if [ -z "$host" ]; then
    bash -lc "$*"
  else
    # shellcheck disable=SC2086
    $MV_SSH "$host" "$*"
  fi
}

# --- the inspector. Runs on each side, prints one JSON object, never guesses.
read -r -d '' INSPECTOR <<'PY'
import hashlib, json, os, sys

root = sys.argv[1]
out = {"root": root}

def tree_stats(path):
    n = 0
    b = 0
    if not os.path.isdir(path):
        return {"exists": False, "files": 0, "bytes": 0}
    for dirpath, dirnames, filenames in os.walk(path):
        for f in filenames:
            fp = os.path.join(dirpath, f)
            try:
                st = os.lstat(fp)
            except OSError:
                continue
            n += 1
            b += st.st_size
    return {"exists": True, "files": n, "bytes": b}

out["media"]   = tree_stats(os.path.join(root, "media"))
out["posters"] = tree_stats(os.path.join(root, "posters"))
out["previews"]= tree_stats(os.path.join(root, "previews"))
out["stores"]  = tree_stats(os.path.join(root, "stores"))
out["tree"]    = tree_stats(root)

# is a backend running against this root right now?
# Skip ourselves and our parent: this program's own source contains the string it searches for,
# so a naive scan finds the check and calls it the thing being checked.
self_pids = {os.getpid(), os.getppid()}
store_dir = os.path.join(os.path.abspath(root), "state")
running = []
for pid in os.listdir("/proc"):
    if not pid.isdigit() or int(pid) in self_pids:
        continue
    try:
        with open("/proc/%s/cmdline" % pid, "rb") as fh:
            cmd = fh.read().replace(b"\0", b" ").decode("utf-8", "ignore")
    except OSError:
        continue
    if "uvicorn backend.main:app" not in cmd:
        continue
    if "mv-migrate-verify" in cmd or "mv-inspect" in cmd:
        continue
    # which root does it serve? True, False, or None when we are not allowed to know.
    # None is not "no": a check that cannot see must not read as a clean bill.
    match = None
    try:
        with open("/proc/%s/environ" % pid, "rb") as fh:
            env = dict(item.split(b"=", 1) for item in fh.read().split(b"\0") if b"=" in item)
        db = env.get(b"TSAP_DB_FILE", b"").decode("utf-8", "ignore")
        if db:
            match = os.path.dirname(os.path.abspath(db)) == store_dir
    except OSError:
        if os.path.abspath(root) in cmd:
            match = True
    running.append({"pid": int(pid), "cmd": cmd.strip()[:200], "root_match": match})
out["uvicorn_running"] = running

store = os.path.join(root, "state", "data_db.json")
if not os.path.exists(store):
    # absent and unreadable look identical through os.path.exists, and they are not the same fact.
    # Say which one this is, the way the flip's admin-key guard does.
    reason = "no such file"
    try:
        os.listdir(os.path.join(root, "state"))
    except FileNotFoundError:
        reason = "no such file"
    except PermissionError as exc:
        reason = "permission denied: %s" % exc
    except OSError as exc:
        reason = "unreadable: %s" % exc
    out["store"] = {"exists": False, "reason": reason}
else:
    with open(store, "rb") as fh:
        raw = fh.read()
    doc = json.loads(raw.decode("utf-8"))
    users = doc.get("users")
    if not isinstance(users, list):
        out["store"] = {"exists": True, "error": "no top-level users list"}
    else:
        ids = [m.get("tsap_id") for m in users]
        stripped = {k: v for k, v in doc.items() if k != "saved_at"}
        out["store"] = {
            "exists": True,
            "records": len(users),
            "pending": sum(1 for m in users
                           if m.get("is_approved") is False
                           and str(m.get("status") or "").strip().lower() != "deleted"),
            "approved": sum(1 for m in users if m.get("is_approved") is True),
            "deleted": sum(1 for m in users
                           if str(m.get("status") or "").strip().lower() == "deleted"),
            "unique_ids": len(set(ids)),
            "doc_hash": hashlib.sha256(json.dumps(stripped, sort_keys=True).encode()).hexdigest(),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
            "mtime": os.path.getmtime(store),
        }

# the erasure ledger lives outside the store files on purpose; report presence and size
led = os.path.join(root, "state", "erasure", "ledger.jsonl")
out["erasure_ledger"] = ({"exists": False} if not os.path.exists(led)
                         else {"exists": True, "bytes": os.path.getsize(led)})

print(json.dumps(out, sort_keys=True))
PY

inspect_side() { # inspect_side <spec> -> json on stdout
  local spec="$1" host path tmp
  split_side "$spec"; host="$SIDE_HOST"; path="$SIDE_PATH"
  tmp="/tmp/mv-inspect-$$.py"
  if [ -z "$host" ]; then
    printf '%s' "$INSPECTOR" > "$tmp"
    python3 "$tmp" "$path"
    local rc=$?
    rm -f "$tmp"
    return $rc
  else
    # the file goes over stdin, so the remote command line carries the path and the root only
    # shellcheck disable=SC2086
    printf '%s' "$INSPECTOR" | $MV_SSH "$host" "cat > $tmp && python3 $tmp $(printf '%q' "$path"); rc=\$?; rm -f $tmp; exit \$rc"
  fi
}

# --- 1. look before copying
SRC_JSON=$(inspect_side "$SRC") || { say "REFUSED: cannot inspect source $SRC"; exit 2; }
[ -n "$SRC_JSON" ] || { say "REFUSED: source inspection produced nothing (unreadable is not empty)"; exit 2; }

SRC_ROOT=$(printf '%s' "$SRC_JSON" | python3 -c 'import json,sys;print(json.load(sys.stdin)["root"])')
SRC_UV=$(printf '%s' "$SRC_JSON" | python3 -c '
import json,sys
rs=json.load(sys.stdin)["uvicorn_running"]
print(sum(1 for r in rs if r.get("root_match") is not False))')
SRC_STORE_EXISTS=$(printf '%s' "$SRC_JSON" | python3 -c 'import json,sys;print(json.load(sys.stdin)["store"].get("exists"))')

if [ "$SRC_STORE_EXISTS" != "True" ]; then
  SRC_WHY=$(printf '%s' "$SRC_JSON" | python3 -c 'import json,sys;print(json.load(sys.stdin)["store"].get("reason",""))')
  case "$SRC_WHY" in
    permission*)
      say "REFUSED: the source store exists but this user cannot read it ($SRC_WHY)."
      say "         Run this as root, or as the app user that owns the data root. An unreadable"
      say "         store is not an empty one and must never be copied over as if it were." ;;
    *)
      say "REFUSED: no store at $SRC_ROOT/state/data_db.json ($SRC_WHY) - absent is not empty, and"
      say "         copying an empty tree over a live one is how members disappear. Stop." ;;
  esac
  exit 2
fi

if [ "$SRC_UV" != "0" ] && [ "$SOURCE_STOPPED" != "1" ]; then
  say "REFUSED: a backend is running against the source (uvicorn backend.main:app, $SRC_UV process(es))."
  say "         It holds the store in memory and rewrites it on shutdown, so any copy taken now is"
  say "         stale the moment it stops. Stop the backend, wait for the process to exit, then"
  say "         re-run with --source-stopped."
  printf '%s' "$SRC_JSON" | python3 -c '
import json,sys
for p in json.load(sys.stdin)["uvicorn_running"]:
    if p.get("root_match") is False:
        continue
    which = "serves THIS root" if p.get("root_match") else "root unknown (environ unreadable to this user)"
    print("         pid %s %s: %s" % (p["pid"], which, p["cmd"]))' 
  exit 2
fi

# --- 2. copy
if [ "$DO_RSYNC" = "1" ]; then
  say "copying $SRC/ -> $DST/ (rsync -a --delete --numeric-ids)"
  # --numeric-ids: keep uids as they are rather than mapping by name, so a missing app user on the
  # destination shows up as a wrong owner to be fixed, not as a silent re-owning to root.
  # shellcheck disable=SC2086
  if ! rsync -a --delete --numeric-ids -e "$MV_SSH" "$SRC/" "$DST/"; then
    say "REFUSED: rsync failed; nothing below is a verdict on the data"
    exit 2
  fi
fi

# --- 3. compare
DST_JSON=$(inspect_side "$DST") || { say "REFUSED: cannot inspect destination $DST"; exit 2; }
[ -n "$DST_JSON" ] || { say "REFUSED: destination inspection produced nothing"; exit 2; }

DST_UV=$(printf '%s' "$DST_JSON" | python3 -c '
import json,sys
rs=json.load(sys.stdin)["uvicorn_running"]
print(sum(1 for r in rs if r.get("root_match") is not False))')
if [ "$DST_UV" != "0" ]; then
  say "REFUSED: a backend is running against the destination, or on it in a way this user cannot"
  say "         identify. It would hold the store and rewrite it. Stop it, copy again, then start it."
  exit 2
fi

printf '%s\n' "$SRC_JSON" > /tmp/mv-migrate-src.json
printf '%s\n' "$DST_JSON" > /tmp/mv-migrate-dst.json

python3 - "$JSON" <<'PY'
import json, sys

as_json = sys.argv[1] == "1"
a = json.load(open("/tmp/mv-migrate-src.json"))
b = json.load(open("/tmp/mv-migrate-dst.json"))

rows = []          # (name, source value, destination value, verdict)
fatal = []

def add(name, av, bv, kind="eq"):
    if kind == "eq":
        ok = av == bv
    elif kind == "ge":                     # destination must have at least as much
        ok = (bv or 0) >= (av or 0)
    else:
        ok = True
    rows.append((name, av, bv, ok))
    if not ok:
        fatal.append(name)

sa, sb = a.get("store", {}), b.get("store", {})
if not sb.get("exists"):
    fatal.append("store present at destination")
    rows.append(("store present at destination", True, False, False))
else:
    for k in ("records", "approved", "pending", "deleted", "unique_ids", "doc_hash", "sha256", "bytes"):
        add(k, sa.get(k), sb.get(k))

for part in ("media", "posters", "previews", "stores", "tree"):
    pa, pb = a.get(part, {}), b.get(part, {})
    add(part + ".files", pa.get("files", 0), pb.get("files", 0))
    add(part + ".bytes", pa.get("bytes", 0), pb.get("bytes", 0))

add("erasure_ledger.exists", a["erasure_ledger"].get("exists"), b["erasure_ledger"].get("exists"))
add("erasure_ledger.bytes",  a["erasure_ledger"].get("bytes", 0), b["erasure_ledger"].get("bytes", 0))

ok = not fatal
if as_json:
    print(json.dumps({
        "ok": ok,
        "source": a["root"],
        "destination": b["root"],
        "failed": fatal,
        "checks": [{"name": n, "source": x, "destination": y, "ok": o} for n, x, y, o in rows],
    }, indent=2, sort_keys=True))
else:
    print("SOURCE      %s" % a["root"])
    print("DESTINATION %s" % b["root"])
    print()
    print("%-26s %-22s %-22s %s" % ("check", "source", "destination", "verdict"))
    print("%-26s %-22s %-22s %s" % ("-" * 26, "-" * 22, "-" * 22, "-" * 7))
    for n, x, y, o in rows:
        sx = str(x)
        sy = str(y)
        if len(sx) > 22:
            sx = sx[:8] + ".." + sx[-11:]
        if len(sy) > 22:
            sy = sy[:8] + ".." + sy[-11:]
        print("%-26s %-22s %-22s %s" % (n, sx, sy, "ok" if o else "MISMATCH"))
    print()
    if ok:
        print("MIGRATE-VERIFY PASSED: every compared number matches.")
    else:
        print("MIGRATE-VERIFY FAILED: %s" % ", ".join(fatal))
        print("Do not cut over. The destination does not hold what the source held.")

sys.exit(0 if ok else 1)
PY
