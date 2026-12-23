#!/usr/bin/env bash
# Proves the migration gate bites, and proves it can pass. Fixtures only: a temporary migrations
# directory, a temporary identity sqlite with a schema_migrations table, a temporary member store.
# Nothing here touches a real store or a real database.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GATE="$HERE/mv-migration-gate.py"
MANIFEST="$HERE/../migrations.manifest.json"
FAILS=0
check(){ if [ "$2" -eq 0 ]; then echo "  PASS $1"; else echo "  FAIL $1 :: $3"; FAILS=$((FAILS+1)); fi; }

setup(){ # $1 = dir; builds fixtures with 001,002 recorded and 003 unrecorded-but-exempt
  local d="$1"; rm -rf "$d"; mkdir -p "$d/migrations" "$d/state" "$d/store"
  : > "$d/migrations/001_phase2_identity.sql"
  : > "$d/migrations/002_phase3_to_12_enterprise.sql"
  : > "$d/migrations/003_public_preview_consent.py"
  python3 - "$d" <<'PY'
import sqlite3, sys
d=sys.argv[1]
con=sqlite3.connect(d+"/state/identity_phase2.sqlite3")
con.execute("CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT)")
con.execute("INSERT INTO schema_migrations VALUES ('001_phase2_identity','2026-11-14T18:05:48+00:00')")
con.execute("INSERT INTO schema_migrations VALUES ('002_phase3_to_12_enterprise','2026-11-14T18:15:30+00:00')")
con.commit(); con.close()
open(d+"/store/data_db.json","w").write('{"users": []}')
PY
  cp "$MANIFEST" "$d/manifest.json"
}
run(){ python3 "$GATE" --migrations-dir "$1/migrations" --manifest "$1/manifest.json" --state-dir "$1/state" --store "$1/store/data_db.json"; }

D=/tmp/miggate-test
echo "=== A: the real shape - 001 and 002 recorded, 003 unrecorded but exempt with a reason ==="
setup $D; out=$(run $D); rc=$?
echo "$out" | sed 's/^/    /'
check "A passes" $([ $rc -eq 0 ]; echo $?) "exit was $rc"
echo "$out" | grep -q "003_public_preview_consent.py NOT recorded, exempt" ; check "A says why 003 is exempt" $? "the exemption line is missing"

echo "=== B: an unrecorded, non-exempt migration refuses the flip ==="
setup $D; : > $D/migrations/004_add_member_column.sql
python3 - "$D" <<'PY'
import json,sys
p=sys.argv[1]+"/manifest.json"; m=json.load(open(p))
m["migrations"].append({"file":"backend/migrations/004_add_member_column.sql","store":"identity_sqlite"})
json.dump(m,open(p,"w"),indent=2)
PY
out=$(run $D); rc=$?
echo "$out" | sed 's/^/    /'
check "B refuses" $([ $rc -eq 3 ]; echo $?) "exit was $rc, expected 3"
echo "$out" | grep -q "004_add_member_column.sql is not recorded in schema_migrations"; check "B names the migration" $? "the refusal does not name 004"

echo "=== C: the negative control - the same 004 PASSES once the ledger records it ==="
python3 - "$D" <<'PY'
import sqlite3,sys
con=sqlite3.connect(sys.argv[1]+"/state/identity_phase2.sqlite3")
con.execute("INSERT INTO schema_migrations VALUES ('004_add_member_column','2026-12-23T00:00:00+00:00')")
con.commit(); con.close()
PY
out=$(run $D); rc=$?
echo "$out" | sed 's/^/    /'
check "C passes when recorded" $([ $rc -eq 0 ]; echo $?) "exit was $rc, so the refusal in B proves nothing"

echo "=== D: additive_safe with no reason refuses ==="
setup $D
python3 - "$D" <<'PY'
import json,sys
p=sys.argv[1]+"/manifest.json"; m=json.load(open(p))
for e in m["migrations"]:
    if e["file"].endswith("003_public_preview_consent.py"): e.pop("reason", None)
json.dump(m,open(p,"w"),indent=2)
PY
out=$(run $D); rc=$?
echo "$out" | sed 's/^/    /'
check "D refuses a marker without a reason" $([ $rc -eq 3 ]; echo $?) "exit was $rc"

echo "=== E: a migration file the manifest does not name refuses ==="
setup $D; : > $D/migrations/009_undeclared.sql
out=$(run $D); rc=$?
echo "$out" | sed 's/^/    /'
check "E refuses an undeclared file" $([ $rc -eq 3 ]; echo $?) "exit was $rc"
echo "$out" | grep -q "009_undeclared.sql is in the release but not in the manifest"; check "E names the file" $? "the refusal does not name it"

echo "=== F: a missing identity database is a refusal, not a pass ==="
setup $D; rm -f $D/state/identity_phase2.sqlite3
out=$(run $D); rc=$?
echo "$out" | sed 's/^/    /'
check "F refuses when it cannot see the ledger" $([ $rc -eq 3 ]; echo $?) "exit was $rc"

echo "=== G: every run writes a record, pass and refuse ==="
setup $D
R=$(mktemp -d)
python3 "$GATE" --migrations-dir "$D/migrations" --manifest "$D/manifest.json" --state-dir "$D/state" --store "$D/store/data_db.json" --record-dir "$R" --release-sha 0123456789abcdef >/dev/null
rc=$?
[ -f "$R/migration-gate-latest.json" ]; check "G pass writes a record" $? "no latest record"
python3 - "$R" <<'PYREC'
import json, sys
d = json.load(open(sys.argv[1] + "/migration-gate-latest.json"))
assert d["verdict"] == "pass" and d["exit_code"] == 0 and d["release_sha"] == "0123456789abcdef", d
PYREC
check "G record says pass with the release sha" $? "the record does not describe the pass"
python3 - "$D" <<'PYREC'
import json, sys
p = sys.argv[1] + "/manifest.json"
m = json.load(open(p))
for e in m["migrations"]:
    if e["file"].endswith("003_public_preview_consent.py"):
        e.pop("additive_safe", None)
        e.pop("reason", None)
json.dump(m, open(p, "w"), indent=2)
PYREC
python3 "$GATE" --migrations-dir "$D/migrations" --manifest "$D/manifest.json" --state-dir "$D/state" --store "$D/store/data_db.json" --record-dir "$R" >/dev/null
rc=$?
[ $rc -eq 3 ]; check "G refusal exits 3" $? "exit was $rc"
python3 - "$R" <<'PYREC'
import json, sys
d = json.load(open(sys.argv[1] + "/migration-gate-latest.json"))
assert d["verdict"] == "refuse" and d["exit_code"] == 3 and d["refused"], d
PYREC
check "G record says refuse and carries the reason" $? "the record does not describe the refusal"
rm -rf "$R"

echo
if [ "$FAILS" -eq 0 ]; then echo "ALL CHECKS PASSED"; else echo "$FAILS CHECK(S) FAILED"; fi
rm -rf $D
exit $([ "$FAILS" -eq 0 ] && echo 0 || echo 1)
