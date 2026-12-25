#!/usr/bin/env bash
# test_offbox_carry.sh - red-first self-test for mv-offbox-carry.py.
#
# Runs against a LOCAL STUB DESTINATION. No credential, no network, no Drive: the
# carrier talks to a destination command, and this script supplies a stub one that
# writes into a temporary directory. That is the whole point of the split - the
# last mile can be proven before anybody is asked for a credential.
#
# Every case is proven RED before it is trusted: after the cases pass against the
# real carrier, two MUTANTS are built and the case that should catch each one is
# required to FAIL against it. A case that passes against a broken carrier is not
# a test, it is decoration.
#
# Usage: test_offbox_carry.sh [--selftest]   (--selftest is accepted and ignored;
#        the mutants are always run)
set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
CARRIER="$HERE/mv-offbox-carry.py"
PASS=0
FAIL=0
FAILED_NAMES=()

pass() { PASS=$((PASS + 1)); printf '  ok   %s\n' "$1"; }
fail() { FAIL=$((FAIL + 1)); FAILED_NAMES+=("$1"); printf '  FAIL %s\n' "$1"; }

# ---------------------------------------------------------------- sandbox ---
# One sandbox per case: backups dir with an archive and sidecar, a stub
# destination, a stub verifier, and a carry log/stamp that do not exist yet.
make_sandbox() {
  local root="$1"
  rm -rf "$root"; mkdir -p "$root/backups/2026-12-25" "$root/dest"
  local a="$root/backups/2026-12-25/data-20261225T120000Z.tar.gz.enc"
  printf 'archive-bytes-%s' "$(basename "$root")" > "$a"
  ( cd "$root/backups/2026-12-25" && sha256sum "$(basename "$a")" > "$(basename "$a").sha256" )
  mkdir -p "$root/bin"
  cat > "$root/bin/dest" <<'STUB'
#!/usr/bin/env bash
# stub destination: `dest put <local-file> <remote-name>`
set -u
[ "${1:-}" = "put" ] || { echo "stub: expected put" >&2; exit 9; }
local_file="$2"; name="$3"
if [ -n "${STUB_FAIL_UPLOAD:-}" ] && [ "$name" = "$STUB_FAIL_UPLOAD" ]; then
  echo "stub: refusing $name on purpose" >&2; exit 1
fi
cp -- "$local_file" "$STUB_DEST/$name" || exit 1
printf '%s %s\n' "$name" "$(stat -c %s "$local_file")" >> "$STUB_DEST/upload.log"
printf 'stubid-%s\n' "$name"
STUB
  cat > "$root/bin/verify" <<'STUB'
#!/usr/bin/env bash
# stub verifier: `verify get <remote-name> <expected-bytes>`
set -u
[ "${1:-}" = "get" ] || { echo "stub: expected get" >&2; exit 9; }
name="$2"; want="$3"
if [ -n "${STUB_FAIL_VERIFY:-}" ] && [ "$name" = "$STUB_FAIL_VERIFY" ]; then
  echo "stub: pretending $name did not land" >&2; exit 1
fi
[ -f "$STUB_DEST/$name" ] || { echo "stub: $name is not at the destination" >&2; exit 1; }
have="$(stat -c %s "$STUB_DEST/$name")"
[ "$have" = "$want" ] || { echo "stub: $name is $have bytes, expected $want" >&2; exit 1; }
STUB
  chmod +x "$root/bin/dest" "$root/bin/verify"
}

run_carrier() { # run_carrier <carrier> <root> [extra args...]
  local carrier="$1" root="$2"; shift 2
  STUB_DEST="$root/dest" "$carrier" --backups-dir "$root/backups" "$@" 2>&1
}

upload_count() { # how many objects the stub destination received
  local root="$1"
  [ -f "$root/dest/upload.log" ] && wc -l < "$root/dest/upload.log" || echo 0
}

# ------------------------------------------------------------------ cases ---
# Each case function returns 0 for "behaved correctly" and prints a reason on
# failure, so the same function can be used against the real carrier (expect 0)
# and against a mutant (expect non-zero).
case_no_credentials() {
  local root; root="$(mktemp -d)"; make_sandbox "$root"
  local out rc
  out="$(STUB_DEST="$root/dest" "$1" --backups-dir "$root/backups" 2>&1)"; rc=$?
  local n; n="$(upload_count "$root")"
  local ok=0
  [ "$rc" = "2" ] || { echo "expected exit 2, got $rc"; ok=1; }
  [ "$n" = "0" ] || { echo "uploaded $n object(s) with no destination command"; ok=1; }
  [ ! -f "$root/backups/.last-offbox-upload.json" ] || { echo "stamped with no destination command"; ok=1; }
  case "$out" in *REFUSED*) ;; *) echo "no refusal was printed"; ok=1 ;; esac
  rm -rf "$root"; return $ok
}

case_sidecar_mismatch() {
  local root; root="$(mktemp -d)"; make_sandbox "$root"
  local side; side="$(ls "$root"/backups/2026-12-25/*.sha256)"
  # rewrite the sidecar to name a different hash: the archive no longer matches it
  printf '%064d  %s\n' 0 "$(basename "${side%.sha256}")" > "$side"
  local out rc
  out="$(run_carrier "$1" "$root" --dest-cmd "$root/bin/dest" --verify-cmd "$root/bin/verify")"; rc=$?
  local n; n="$(upload_count "$root")"
  local ok=0
  [ "$rc" = "3" ] || { echo "expected exit 3, got $rc"; ok=1; }
  [ "$n" = "0" ] || { echo "uploaded $n object(s) despite a sidecar mismatch"; ok=1; }
  [ ! -f "$root/backups/.last-offbox-upload.json" ] || { echo "stamped despite a sidecar mismatch"; ok=1; }
  [ ! -f "$root/backups/.offbox-carry.log" ] || { echo "logged a carry despite a sidecar mismatch"; ok=1; }
  case "$out" in *"sidecar mismatch"*) ;; *) echo "the refusal did not name the sidecar: $out"; ok=1 ;; esac
  rm -rf "$root"; return $ok
}

case_no_double_upload() {
  local root; root="$(mktemp -d)"; make_sandbox "$root"
  local first rc
  first="$(run_carrier "$1" "$root" --dest-cmd "$root/bin/dest" --verify-cmd "$root/bin/verify")"; rc=$?
  [ "$rc" = "0" ] || { echo "the first pass failed, exit $rc: $first"; rm -rf "$root"; return 1; }
  local n1; n1="$(upload_count "$root")"
  # second pass over the same box: nothing new, so nothing may be uploaded
  local second rc2
  second="$(run_carrier "$1" "$root" --dest-cmd "$root/bin/dest" --verify-cmd "$root/bin/verify")"; rc2=$?
  local n2; n2="$(upload_count "$root")"
  local ok=0
  [ "$rc2" = "0" ] || { echo "the second pass exited $rc2"; ok=1; }
  [ "$n1" = "2" ] || { echo "first pass uploaded $n1 object(s), expected 2 (archive + sidecar)"; ok=1; }
  [ "$n2" = "$n1" ] || { echo "double upload: $n1 objects after pass one, $n2 after pass two"; ok=1; }
  case "$second" in *"nothing to carry"*) ;; *) echo "the second pass did not say nothing to carry: $second"; ok=1 ;; esac
  rm -rf "$root"; return $ok
}

case_happy_path() {
  local root; root="$(mktemp -d)"; make_sandbox "$root"
  local out rc
  out="$(run_carrier "$1" "$root" --dest-cmd "$root/bin/dest" --verify-cmd "$root/bin/verify")"; rc=$?
  local ok=0
  [ "$rc" = "0" ] || { echo "expected exit 0, got $rc: $out"; ok=1; }
  [ "$(upload_count "$root")" = "2" ] || { echo "expected 2 objects at the destination, got $(upload_count "$root")"; ok=1; }
  [ -f "$root/dest/data-20261225T120000Z.tar.gz.enc" ] || { echo "the archive is not at the destination"; ok=1; }
  [ -f "$root/dest/data-20261225T120000Z.tar.gz.enc.sha256" ] || { echo "the sidecar is not at the destination"; ok=1; }
  local stamp="$root/backups/.last-offbox-upload.json"
  [ -f "$stamp" ] || { echo "no stamp was written"; ok=1; }
  if [ -f "$stamp" ]; then
    python3 - "$stamp" <<'PY' || ok=1
import json,sys
d=json.load(open(sys.argv[1]))
for k in ("archive","uploaded_utc","sha256","drive_file_id","drive_sidecar_id"):
    assert d.get(k), "stamp field %s is empty" % k
assert d.get("sidecar_verified") is True, "stamp does not record sidecar_verified true"
assert d["archive"]=="data-20261225T120000Z.tar.gz.enc", d["archive"]
PY
  fi
  local log="$root/backups/.offbox-carry.log"
  [ -f "$log" ] || { echo "no carry log was written"; ok=1; }
  if [ -f "$log" ]; then
    [ "$(grep -c 'data-20261225T120000Z' "$log")" = "1" ] || { echo "the carry log does not hold exactly one line for the archive"; ok=1; }
  fi
  rm -rf "$root"; return $ok
}

case_upload_failure() {
  local root; root="$(mktemp -d)"; make_sandbox "$root"
  local out rc
  out="$(STUB_FAIL_UPLOAD="data-20261225T120000Z.tar.gz.enc" run_carrier "$1" "$root" --dest-cmd "$root/bin/dest" --verify-cmd "$root/bin/verify")"; rc=$?
  local ok=0
  [ "$rc" = "4" ] || { echo "expected exit 4, got $rc"; ok=1; }
  [ ! -f "$root/backups/.last-offbox-upload.json" ] || { echo "stamped although the upload failed"; ok=1; }
  [ ! -f "$root/backups/.offbox-carry.log" ] || { echo "logged a carry although the upload failed"; ok=1; }
  case "$out" in *FAILED*) ;; *) echo "the failure was not reported: $out"; ok=1 ;; esac
  rm -rf "$root"; return $ok
}

case_verify_failure() {
  local root; root="$(mktemp -d)"; make_sandbox "$root"
  local out rc
  out="$(STUB_FAIL_VERIFY="data-20261225T120000Z.tar.gz.enc" run_carrier "$1" "$root" --dest-cmd "$root/bin/dest" --verify-cmd "$root/bin/verify")"; rc=$?
  local ok=0
  [ "$rc" = "4" ] || { echo "expected exit 4, got $rc"; ok=1; }
  [ ! -f "$root/backups/.last-offbox-upload.json" ] || { echo "stamped although verification failed"; ok=1; }
  [ ! -f "$root/backups/.offbox-carry.log" ] || { echo "logged a carry although verification failed"; ok=1; }
  rm -rf "$root"; return $ok
}

case_missing_sidecar() {
  local root; root="$(mktemp -d)"; make_sandbox "$root"
  rm -f "$root"/backups/2026-12-25/*.sha256
  local out rc
  out="$(run_carrier "$1" "$root" --dest-cmd "$root/bin/dest" --verify-cmd "$root/bin/verify")"; rc=$?
  local ok=0
  [ "$rc" = "3" ] || { echo "expected exit 3, got $rc"; ok=1; }
  [ "$(upload_count "$root")" = "0" ] || { echo "uploaded an archive with no sidecar"; ok=1; }
  rm -rf "$root"; return $ok
}

case_dry_run() {
  local root; root="$(mktemp -d)"; make_sandbox "$root"
  local out rc
  out="$(run_carrier "$1" "$root" --dest-cmd "$root/bin/dest" --verify-cmd "$root/bin/verify" --dry-run)"; rc=$?
  local ok=0
  [ "$rc" = "0" ] || { echo "expected exit 0, got $rc"; ok=1; }
  [ "$(upload_count "$root")" = "0" ] || { echo "a dry run uploaded $(upload_count "$root") object(s)"; ok=1; }
  [ ! -f "$root/backups/.last-offbox-upload.json" ] || { echo "a dry run stamped"; ok=1; }
  case "$out" in *"would carry"*) ;; *) echo "a dry run did not say what it would carry: $out"; ok=1 ;; esac
  rm -rf "$root"; return $ok
}

case_unreadable_dir_refuses() {
  # The live failure this case exists for: the real archives sit in root-owned
  # mode-700 directories, so a caller that cannot read them sees zero archives.
  # "Nothing to carry" would then be a false green on the one thing that must
  # never be falsely green.
  local root; root="$(mktemp -d)"; make_sandbox "$root"
  chmod 000 "$root/backups/2026-12-25"
  local out rc
  out="$(run_carrier "$1" "$root" --dest-cmd "$root/bin/dest" --verify-cmd "$root/bin/verify" --dry-run)"; rc=$?
  chmod 755 "$root/backups/2026-12-25"
  local ok=0
  [ "$rc" = "2" ] || { echo "expected exit 2 (refuse), got $rc: $out"; ok=1; }
  case "$out" in *REFUSED*) ;; *) echo "an unreadable backups tree did not refuse: $out"; ok=1 ;; esac
  case "$out" in *"nothing to carry"*) echo "an unreadable backups tree reported nothing to carry"; ok=1 ;; esac
  rm -rf "$root"; return $ok
}

case_cap_bounds_a_pass() {
  local root; root="$(mktemp -d)"; make_sandbox "$root"
  # two more archives, so there is a backlog of three
  for stamp in 20261225T130000Z 20261225T140000Z; do
    local a="$root/backups/2026-12-25/data-$stamp.tar.gz.enc"
    printf 'archive-bytes-%s' "$stamp" > "$a"
    ( cd "$root/backups/2026-12-25" && sha256sum "$(basename "$a")" > "$(basename "$a").sha256" )
  done
  local out rc
  out="$(run_carrier "$1" "$root" --dest-cmd "$root/bin/dest" --verify-cmd "$root/bin/verify" --max-per-pass 1)"; rc=$?
  local ok=0
  [ "$rc" = "0" ] || { echo "expected exit 0, got $rc: $out"; ok=1; }
  [ "$(upload_count "$root")" = "2" ] || { echo "a capped pass uploaded $(upload_count "$root") object(s), expected 2 (one archive + its sidecar)"; ok=1; }
  [ "$(grep -c . "$root/backups/.offbox-carry.log" 2>/dev/null || echo 0)" = "1" ] || { echo "a capped pass logged more than one archive"; ok=1; }
  case "$out" in *"still on the box"*) ;; *) echo "a capped pass did not say what is left: $out"; ok=1 ;; esac
  # the second pass must take the next one, and must not re-upload the first
  run_carrier "$1" "$root" --dest-cmd "$root/bin/dest" --verify-cmd "$root/bin/verify" --max-per-pass 1 >/dev/null 2>&1
  [ "$(upload_count "$root")" = "4" ] || { echo "the second capped pass left $(upload_count "$root") object(s), expected 4"; ok=1; }
  rm -rf "$root"; return $ok
}

case_order_newest_first() {
  local root; root="$(mktemp -d)"; make_sandbox "$root"
  local a="$root/backups/2026-12-25/data-20261225T140000Z.tar.gz.enc"
  printf 'archive-bytes-newer' > "$a"
  ( cd "$root/backups/2026-12-25" && sha256sum "$(basename "$a")" > "$(basename "$a").sha256" )
  local out rc
  out="$(run_carrier "$1" "$root" --dest-cmd "$root/bin/dest" --verify-cmd "$root/bin/verify" --max-per-pass 1)"; rc=$?
  local ok=0
  [ "$rc" = "0" ] || { echo "expected exit 0, got $rc: $out"; ok=1; }
  [ -f "$root/dest/data-20261225T140000Z.tar.gz.enc" ] || { echo "the newest archive was not the one carried: $out"; ok=1; }
  [ ! -f "$root/dest/data-20261225T120000Z.tar.gz.enc" ] || { echo "the older archive was carried instead of the newest"; ok=1; }
  rm -rf "$root"; return $ok
}

# ------------------------------------------------------------------- run ----
CASES=(case_no_credentials case_sidecar_mismatch case_no_double_upload case_happy_path
       case_upload_failure case_verify_failure case_missing_sidecar case_dry_run
       case_unreadable_dir_refuses case_cap_bounds_a_pass case_order_newest_first)

echo "== against the real carrier: $CARRIER"
for c in "${CASES[@]}"; do
  if reason="$($c "$CARRIER")"; then pass "$c"; else fail "$c${reason:+ - $reason}"; fi
done

# --------------------------------------------------------------- mutants ----
# Two deliberate breakages, each of which one case must catch. If a mutant
# survives its case, the case is not testing what it claims.
MUTANT_DIR="$(mktemp -d)"
make_mutant() { # make_mutant <name> <python patch expression>
  local name="$1" patch="$2"
  local path="$MUTANT_DIR/$name"
  cp "$CARRIER" "$path"; chmod +x "$path"
  python3 - "$path" "$patch" <<'PY'
import sys
path, patch = sys.argv[1], sys.argv[2]
src = open(path).read()
old, new = patch.split("=>>")
assert old in src, "mutant patch target not found: %r" % old
open(path, "w").write(src.replace(old, new, 1))
PY
}

echo "== mutant 1: trusts the sidecar without hashing the archive"
if make_mutant trust-sidecar '    actual = sha256_of(archive)=>>    actual = expected'; then
  if reason="$(case_sidecar_mismatch "$MUTANT_DIR/trust-sidecar")"; then
    fail "mutant 1 survived case_sidecar_mismatch - the case does not test the hash"
  else
    pass "mutant 1 caught by case_sidecar_mismatch${reason:+ ($reason)}"
  fi
else
  fail "could not build mutant 1"
fi

echo "== mutant 2: stamps before it uploads"
if make_mutant stamp-first '    uploaded_utc = now_utc()
    done = []=>>    uploaded_utc = now_utc()
    write_stamp(stamp_path, pending[-1].name, "0" * 64, {}, uploaded_utc)
    done = []'; then
  if reason="$(case_upload_failure "$MUTANT_DIR/stamp-first")"; then
    fail "mutant 2 survived case_upload_failure - the case does not test stamp order"
  else
    pass "mutant 2 caught by case_upload_failure${reason:+ ($reason)}"
  fi
else
  fail "could not build mutant 2"
fi
rm -rf "$MUTANT_DIR"

echo
echo "offbox carry self-test: $PASS passed, $FAIL failed"
if [ "$FAIL" -gt 0 ]; then
  printf 'failed: %s\n' "${FAILED_NAMES[*]}"
  exit 1
fi
exit 0
