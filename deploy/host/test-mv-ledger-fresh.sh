#!/usr/bin/env bash
# PROVES THE STALENESS CHECK REFUSES WHEN IT SHOULD AND PASSES WHEN IT SHOULD.
#
# The failure this guards against is a check that always refuses: it looks strict, it goes red in
# every drill, and it protects nothing because the operator learns to route around it. So every
# refusal case below has a pass case beside it on the same code, and the last two blocks run the
# matrix against a checker that always passes and a checker that always refuses. Both stubs must
# be CAUGHT by the cases written for them, or this file proves nothing about the real one.
#
# Fixtures are synthetic: a fake archive name, a throwaway key, ledger lines with made-up ids.

set -uo pipefail
SELF_DIR=$(cd "$(dirname "$0")" && pwd)
SCRIPT=${1:-$SELF_DIR/mv-ledger-fresh.sh}
[ -f "$SCRIPT" ] || { echo "no such script: $SCRIPT" >&2; exit 1; }

ROOT=$(mktemp -d) || exit 1
trap 'rm -rf "$ROOT"' EXIT
KEY=$ROOT/key; printf 'synthetic-key-for-this-test-only\n' > "$KEY"
ARC=20261226T051744Z
mkdir -p "$ROOT/arc"; : > "$ROOT/arc/data-$ARC.tar.gz.enc"
ARCHIVE=$ROOT/arc/data-$ARC.tar.gz.enc

pass=0; fail=0
check() { # name wanted got
  if [ "$2" = "$3" ]; then pass=$((pass+1)); printf 'ok   %s\n' "$1"
  else fail=$((fail+1)); printf 'FAIL %s (wanted %s, got %s)\n' "$1" "$2" "$3"; fi
}
checkgrep() { # name needle haystack
  if printf '%s' "$3" | grep -qF -- "$2"; then pass=$((pass+1)); printf 'ok   %s\n' "$1"
  else fail=$((fail+1)); printf 'FAIL %s (no match in output)\n' "$1"; fi
}

mk_contract() { # dir stamp lines
  local d="$1" s="$2" n="$3" i=0
  mkdir -p "$d/erasure"
  : > "$d/erasure/ledger.jsonl"
  while [ "$i" -lt "$n" ]; do
    printf '{"id":"acct-%d","at":"2026-12-26T05:00:00Z","source":"sweep"}\n' "$i" >> "$d/erasure/ledger.jsonl"
    i=$((i+1))
  done
  ( cd "$d" && tar -czf "$d/obj.tar.gz" erasure )
  openssl enc -aes-256-cbc -pbkdf2 -pass file:"$KEY" -in "$d/obj.tar.gz" -out "$d/erasure-$s.tar.gz.enc" 2>/dev/null
  rm -rf "$d/erasure" "$d/obj.tar.gz"
  ( cd "$d" && sha256sum "erasure-$s.tar.gz.enc" > "erasure-$s.tar.gz.enc.sha256" )
}
mk_transitional() { # dir stamp lines
  local d="$1" s="$2" n="$3" i=0
  mkdir -p "$d"; : > "$d/ledger-$s.jsonl"
  while [ "$i" -lt "$n" ]; do
    printf '{"id":"acct-%d","at":"2026-12-26T05:00:00Z","source":"sweep"}\n' "$i" >> "$d/ledger-$s.jsonl"
    i=$((i+1))
  done
}
mk_archive_with_ledger() { # dir-path stamp lines  -> a real encrypted archive carrying state/erasure/ledger.jsonl
  local out="$1" st="$2" n="$3" i=0 d
  d=$(mktemp -d "$ROOT/mkarch-XXXXXX")
  mkdir -p "$d/state/erasure"
  : > "$d/state/erasure/ledger.jsonl"
  while [ "$i" -lt "$n" ]; do
    printf '{"tsap_id":"MV%06d","erased_at":"2026-12-26T05:00:00","source":"sweep"}\n' "$i" >> "$d/state/erasure/ledger.jsonl"
    i=$((i+1))
  done
  printf '{"users":[]}\n' > "$d/state/data_db.json"
  ( cd "$d" && tar -czf "$d/a.tar.gz" state )
  openssl enc -aes-256-cbc -pbkdf2 -pass file:"$KEY" -in "$d/a.tar.gz" -out "$out" 2>/dev/null
  rm -rf "$d"
}
mk_marker() { # dir stamp  -> an object holding only the carrier's EMPTY-LEDGER marker
  local d="$1" st="$2"
  mkdir -p "$d"
  printf '{"note":"no ledger file at carry time","stamp":"%s"}\n' "$st" > "$d/EMPTY-LEDGER.jsonl"
  ( cd "$d" && tar -czf "$d/m.tar.gz" EMPTY-LEDGER.jsonl )
  openssl enc -aes-256-cbc -pbkdf2 -pass file:"$KEY" -in "$d/m.tar.gz" -out "$d/erasure-$st.tar.gz.enc" 2>/dev/null
  rm -f "$d/m.tar.gz" "$d/EMPTY-LEDGER.jsonl"
  ( cd "$d" && sha256sum "erasure-$st.tar.gz.enc" > "erasure-$st.tar.gz.enc.sha256" )
}
run() { # script args... ; sets RC and OUT
  OUT=$("$1" "${@:2}" 2>&1); RC=$?
}

# ---- pass cases -----------------------------------------------------------------------------
D=$ROOT/same; mk_contract "$D" "$ARC" 3
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "same stamp, 3 lines: passes" 0 "$RC"
checkgrep "same stamp: counts the 3 lines" "ledger lines   : 3" "$OUT"
checkgrep "same stamp: names the object it chose" "use=object:$D/erasure-$ARC.tar.gz.enc" "$OUT"

D=$ROOT/newer; mk_contract "$D" 20261226T061744Z 5
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "a newer object passes" 0 "$RC"
checkgrep "a newer object says which way it is newer" "NEWER than the archive" "$OUT"

D=$ROOT/empty; mk_contract "$D" "$ARC" 0
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "an empty ledger object at the archive's stamp passes" 0 "$RC"
checkgrep "an empty ledger is counted as zero, not as unchecked" "ledger lines   : 0" "$OUT"

D=$ROOT/nokey; mk_contract "$D" "$ARC" 2
run "$SCRIPT" --archive-stamp "$ARC" --objects "$D"
check "no --key still passes on a verified sidecar (stamp mode)" 0 "$RC"
checkgrep "no --key says the contents were not checked" "unchecked (no --key given)" "$OUT"

D=$ROOT/stamp; mk_contract "$D" "$ARC" 1
run "$SCRIPT" --archive-stamp "$ARC" --objects "$D" --key "$KEY"
check "--archive-stamp is accepted without the archive" 0 "$RC"

D=$ROOT/both; mk_contract "$D" "$ARC" 1; mk_transitional "$D" "$ARC" 9
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "equal stamps with both names present passes" 0 "$RC"
checkgrep "on an equal stamp the contract name wins over the transitional one" "use=object:$D/erasure-$ARC.tar.gz.enc" "$OUT"

D=$ROOT/trans; mk_transitional "$D" "$ARC" 4
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "the transitional name is still read" 0 "$RC"
checkgrep "the transitional name is announced as transitional" "TRANSITIONAL name" "$OUT"

# ---- refusal cases, on the same code --------------------------------------------------------
D=$ROOT/stale40; mk_contract "$D" 20261226T043744Z 3
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "an object 40 minutes older REFUSES" 66 "$RC"
checkgrep "the refusal states the window in minutes" "40m" "$OUT"
checkgrep "the refusal says the member comes back live" "comes back live" "$OUT"
checkgrep "the refusal says what remains" "WHAT REMAINS" "$OUT"

D=$ROOT/stale3h; mk_contract "$D" 20261226T021744Z 7
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "an object 3 hours older REFUSES" 66 "$RC"
checkgrep "the window is stated in hours and minutes" "3h 0m" "$OUT"
checkgrep "the stale object's line count is printed" "ledger lines in that object: 7" "$OUT"

D=$ROOT/staletrans; mk_transitional "$D" 20261226T043744Z 2
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "a stale transitional object REFUSES too" 66 "$RC"

D=$ROOT/none; mkdir -p "$D"
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "no object at all REFUSES" 70 "$RC"
checkgrep "no object says why that is not a pass" "cannot be shown to honour a single erasure" "$OUT"

D=$ROOT/nodir
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "a missing objects directory REFUSES" 65 "$RC"

D=$ROOT/nosidecar; mk_contract "$D" "$ARC" 1; rm -f "$D/erasure-$ARC.tar.gz.enc.sha256"
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "an object with no sidecar REFUSES" 70 "$RC"

D=$ROOT/mismatch; mk_contract "$D" "$ARC" 1; printf 'x' >> "$D/erasure-$ARC.tar.gz.enc"
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "an object that does not match its sidecar REFUSES" 70 "$RC"

D=$ROOT/wrongkey; mk_contract "$D" "$ARC" 1; printf 'a-different-key\n' > "$ROOT/otherkey"
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$ROOT/otherkey"
check "an object that will not open REFUSES" 70 "$RC"

D=$ROOT/badname; mk_contract "$D" "$ARC" 1
: > "$ROOT/arc/data-nonsense.tar.gz.enc"
run "$SCRIPT" --archive "$ROOT/arc/data-nonsense.tar.gz.enc" --objects "$D" --key "$KEY"
check "an archive name with no stamp is a usage error" 64 "$RC"

run "$SCRIPT" --archive "$ROOT/arc/data-20261226T051744Z.tar.gz.enc.missing" --objects "$D" --key "$KEY"
check "a missing archive is refused as a missing input" 65 "$RC"

run "$SCRIPT" --objects "$D"
check "no archive and no stamp is a usage error" 64 "$RC"

D=$ROOT/marker; mk_marker "$D" "$ARC"
run "$SCRIPT" --archive "$ARCHIVE" --objects "$D" --key "$KEY"
check "the carrier's empty-ledger marker counts as zero lines, not a broken object" 0 "$RC"
checkgrep "and it is reported as zero" "ledger lines   : 0" "$OUT"

# ---- shape A: the archive carries its own ledger (the interim state) ------------------------
AARCH=$ROOT/arc/data-$ARC.tar.gz.enc
mk_archive_with_ledger "$AARCH" "$ARC" 2

D=$ROOT/a_newer; mk_contract "$D" 20261226T061744Z 4
run "$SCRIPT" --archive "$AARCH" --objects "$D" --key "$KEY"
check "archive with a ledger + a newer object: passes" 0 "$RC"
checkgrep "a newer object is installed over the archive's ledger" "use=object:$D/erasure-20261226T061744Z.tar.gz.enc" "$OUT"

D=$ROOT/a_older; mk_contract "$D" 20261226T043744Z 3
run "$SCRIPT" --archive "$AARCH" --objects "$D" --key "$KEY"
check "archive with a ledger + an OLDER object: passes" 0 "$RC"
checkgrep "an older object is NOT installed, and the archive's ledger is used" "use=archive window_minutes=" "$OUT"
checkgrep "and the reason is said out loud" "DO NOT INSTALL IT" "$OUT"
checkgrep "and the harm is named" "un-record every erasure in between" "$OUT"

D=$ROOT/a_none; mkdir -p "$D"
AREC=$ROOT/a.env; : > "$AREC"
run "$SCRIPT" --archive "$AARCH" --objects "$D" --key "$KEY" --record-to "$AREC"
checkgrep "shape A records the archive as the source" "ERASURE_LEDGER_SOURCE=archive" "$(cat "$AREC")"
checkgrep "shape A records the window it leaves" "window_minutes=" "$(cat "$AREC")"
check "archive with a ledger and no object: passes" 0 "$RC"
checkgrep "and the window it leaves is stated with a fixed prefix" "LEDGER-WINDOW:" "$OUT"
checkgrep "and the window is in the machine-readable line too" "use=archive window_minutes=" "$OUT"
checkgrep "the older-object case states its window as well" "LEDGER-WINDOW:" "$OUT"

run "$SCRIPT" --archive "$AARCH" --objects "$D"
check "without --key the archive cannot be inspected, so it is a usage error" 64 "$RC"

# ---- the env record: written by the check, only on a pass -----------------------------------
mkdir -p "$ROOT/arc2"; : > "$ROOT/arc2/data-$ARC.tar.gz.enc"; RARC=$ROOT/arc2/data-$ARC.tar.gz.enc
D=$ROOT/rec; mk_contract "$D" "$ARC" 2
REC=$ROOT/rec.env; : > "$REC"
run "$SCRIPT" --archive "$RARC" --objects "$D" --key "$KEY" --record-to "$REC"
check "--record-to does not change the verdict" 0 "$RC"
checkgrep "the record names the object as the source when the archive has no ledger" "ERASURE_LEDGER_SOURCE=object" "$(cat "$REC")"
checkgrep "the record carries the archive stamp" "archive_stamp=$ARC" "$(cat "$REC")"

D=$ROOT/rec_stale; mk_contract "$D" 20261226T043744Z 1
REC2=$ROOT/rec2.env; : > "$REC2"
run "$SCRIPT" --archive "$RARC" --objects "$D" --key "$KEY" --record-to "$REC2"
check "a refusal still refuses with --record-to" 66 "$RC"
check "and a refusal writes NOTHING to the record" 0 "$(wc -c < "$REC2" | tr -d ' ')"

# ---- the two stubs, which is what makes the matrix mean something ---------------------------
STUB=$ROOT/stub
mkdir -p "$STUB"
printf '#!/bin/sh\nprintf "object=/stub\\n"\nexit 0\n' > "$STUB/always-pass.sh"
printf '#!/bin/sh\necho "REFUSING: stub" >&2\nexit 66\n' > "$STUB/always-refuse.sh"
chmod +x "$STUB/always-pass.sh" "$STUB/always-refuse.sh"

echo
echo "mutation: a checker that always passes must be caught by the refusal cases"
caught=0; tried=0
for d in stale40 stale3h staletrans none nosidecar mismatch wrongkey; do
  tried=$((tried+1))
  run "$STUB/always-pass.sh" --archive "$ARCHIVE" --objects "$ROOT/$d" --key "$KEY"
  if [ "$RC" = 0 ]; then caught=$((caught+1)); else printf '  not caught on %s (rc=%s)\n' "$d" "$RC"; fi
done
check "the always-pass stub is caught on all 7 refusal cases" "$tried" "$caught"

echo "mutation: a checker that always refuses must be caught by the pass cases"
caught=0; tried=0
for d in same newer empty nokey both trans; do
  tried=$((tried+1))
  run "$STUB/always-refuse.sh" --archive "$ARCHIVE" --objects "$ROOT/$d" --key "$KEY"
  if [ "$RC" = 66 ]; then caught=$((caught+1)); else printf '  not caught on %s (rc=%s)\n' "$d" "$RC"; fi
done
check "the always-refuse stub is caught on all 6 pass cases" "$tried" "$caught"

run "$STUB/always-refuse.sh" --archive "$AARCH" --objects "$ROOT/a_older" --key "$KEY"
check "an always-refuse checker is caught on shape A too" 66 "$RC"

echo
printf '%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ] || exit 1
