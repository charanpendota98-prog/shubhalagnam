#!/usr/bin/env bash
# Exercise the migration gate against isolated release fixtures. No production paths,
# accounts, databases, or sudo privileges are needed.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
GATE="$ROOT/deploy/host/mv-migration-gate.py"
TMP="$(mktemp -d)"
chmod 755 "$TMP"
trap 'rm -rf "$TMP"' EXIT

prepare_case() {
  local name="$1" filename="$2" additive="$3" reason="$4"
  local dir="$TMP/$name"
  mkdir -p "$dir/migrations" "$dir/store"
  : > "$dir/migrations/$filename"
  printf '{"users":{}}\n' > "$dir/store/members.json"
  FILENAME="$filename" ADDITIVE="$additive" REASON="$reason" python3 - "$dir/manifest.json" <<'PY'
import json
import os
import sys

with open(sys.argv[1], "w", encoding="utf-8") as f:
    json.dump({"migrations": [{
        "file": "backend/migrations/" + os.environ["FILENAME"],
        "store": "member_store_json",
        "additive_safe": os.environ["ADDITIVE"] == "true",
        "reason": os.environ["REASON"],
    }]}, f)
PY
  printf '%s' "$dir"
}

run_gate() {
  local dir="$1"
  python3 "$GATE" \
    --migrations-dir "$dir/migrations" \
    --manifest "$dir/manifest.json" \
    --store "$dir/store/members.json"
}

expect_exit() {
  local expected="$1" name="$2" dir="$3" output rc
  shift 3
  set +e
  output="$("$@" 2>&1)"
  rc=$?
  set -e
  if [ "$rc" -ne "$expected" ]; then
    printf 'FAIL %s: expected exit %s, got %s\n%s\n' "$name" "$expected" "$rc" "$output" >&2
    return 1
  fi
  printf 'PASS %s (exit %s)\n' "$name" "$rc"
}

# Recorded migration: the ledger is beside the JSON store, as production expects.
d="$(prepare_case recorded 003_public_preview_consent.py false '')"
printf '{"applied":["003_public_preview_consent"]}\n' > "$d/store/member_store_migrations.json"
expect_exit 0 'recorded migration passes' "$d" run_gate "$d"

# An unrecorded migration without the explicit additive exemption must refuse.
d="$(prepare_case unrecorded 004_member_change.py false '')"
expect_exit 3 'unrecorded non-exempt migration refuses' "$d" run_gate "$d"

# A file in the release but absent from the manifest is an unknown store and must refuse.
d="$(prepare_case missing-manifest 005_unknown.py false '')"
python3 - "$d/manifest.json" <<'PY'
import json
import sys
with open(sys.argv[1], encoding="utf-8") as f:
    data = json.load(f)
data["migrations"] = []
with open(sys.argv[1], "w", encoding="utf-8") as f:
    json.dump(data, f)
PY
expect_exit 3 'migration missing from manifest refuses' "$d" run_gate "$d"

# A present but unreadable ledger cannot be mistaken for empty, even when additive would exempt it.
d="$(prepare_case unreadable-ledger 006_member_change.py true 'test exemption only passes with a readable ledger')"
printf '{"applied":[]}\n' > "$d/store/member_store_migrations.json"
chmod 000 "$d/store/member_store_migrations.json"
if [ "$(id -u)" -eq 0 ] && command -v runuser >/dev/null 2>&1; then
  expect_exit 3 'present unreadable ledger refuses' "$d" runuser -u nobody -- python3 "$GATE" \
    --migrations-dir "$d/migrations" --manifest "$d/manifest.json" --store "$d/store/members.json"
elif [ "$(id -u)" -eq 0 ]; then
  # Root can bypass mode bits, so make the ledger unparsable as the portable fallback.
  printf '{not-json\n' > "$d/store/member_store_migrations.json"
  expect_exit 3 'present unreadable ledger refuses' "$d" run_gate "$d"
else
  expect_exit 3 'present unreadable ledger refuses' "$d" run_gate "$d"
fi

echo 'MIGRATION GATE SELFTEST PASSED'
