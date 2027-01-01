#!/usr/bin/env bash
# test-mv-flip-abort.sh - exercise the rollback command in a temporary tree, with stubs.
#
# WHY THIS EXISTS
# mv-flip-abort.sh is the only rollback command on this box and it lived only on the box, so the
# one path nobody wants to discover by using it was also the one with no test. This runs it
# against a synthetic root with stub sudo/systemctl/caddy/curl/sleep on PATH and a stub pm2
# wrapper, so the LOGIC is exercised: the refusals, the dry run, the order of the real path, the
# two hard stops before anything destructive, and the record it writes.
#
# THE SUDO STUB MUST NEVER RUN A ROOT COMMAND. It handles only the two shapes the script uses,
# puts the copy in the sandbox, and refuses anything else with exit 90. An earlier version of
# this file used `exec "$@"` and the test attempted a real write to /etc/caddy/Caddyfile - it
# failed because the test user cannot write there, and that is luck, not design. If you extend
# this harness, do not reach for exec.
#
# WHAT IT DOES NOT PROVE, and this is stated rather than implied: that the real `sudo cp` onto
# /etc/caddy/Caddyfile succeeds on the box, that `systemctl reload caddy` actually picks the
# restored config up, and that the public endpoint then serves the old build id. Those three are
# the real-path half and no test outside the box can prove them.
#
# THE TWO HARD STOPS ARE THE POINT, and each has a case that would have failed against the
# command as it was until 2026-12-25:
#   - a failed reload (both paths) must stop BEFORE anything is deleted
#   - a public build id that is not the old release must stop BEFORE anything is deleted
# Both used to carry on and delete the new colour, leaving the site down while reporting success.
#
# Usage: test-mv-flip-abort.sh
set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
ABORT="$HERE/mv-flip-abort.sh"
PASS=0
FAIL=0
FAILED_NAMES=()

pass() { PASS=$((PASS + 1)); printf '  ok   %s\n' "$1"; }
fail() { FAIL=$((FAIL + 1)); FAILED_NAMES+=("$1"); printf '  FAIL %s\n' "$1"; }

SHA=0123456789abcdef0123456789abcdef01234567
S8=01234567
OLD_SHA=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
OLD_S8=bbbbbbbb

# ---------------------------------------------------------------- fixtures ---
make_root() {
  local root="$1"
  rm -rf "$root"; mkdir -p "$root/bin" "$root/stub" "$root/manavivaha-front-$OLD_S8"
  printf '%s\n' "$OLD_SHA" > "$root/manavivaha-front-$OLD_S8/BUILD_ID"
  # the pm2 wrapper: answers jlist from a fixture so the script can identify the old release
  cat > "$root/bin/mv-pm2.sh" <<'STUB'
#!/usr/bin/env bash
echo "pm2 $*" >> "$STUB_LOG"
if [ "${1:-}" = "jlist" ]; then
  if [ "${PM2_JLIST_MODE:-two}" = "single" ]; then
    cat <<JSON
[{"name":"manavivaha-frontend-$STUB_S8","pid":11,"pm2_env":{"name":"manavivaha-frontend-$STUB_S8","status":"online","pm_cwd":"$STUB_ROOT/manavivaha-front-$STUB_S8"}}]
JSON
  else
    cat <<JSON
[{"name":"manavivaha-frontend-$STUB_S8","pid":11,"pm2_env":{"name":"manavivaha-frontend-$STUB_S8","status":"online","pm_cwd":"$STUB_ROOT/manavivaha-front-$STUB_S8"}},
 {"name":"manavivaha-frontend-$STUB_OLD_S8","pid":22,"pm2_env":{"name":"manavivaha-frontend-$STUB_OLD_S8","status":"online","pm_cwd":"$STUB_ROOT/manavivaha-front-$STUB_OLD_S8"}}]
JSON
  fi
  exit 0
fi
exit 0
STUB
  chmod +x "$root/bin/mv-pm2.sh"
  printf 'live config\n' > "$root/Caddyfile"
  printf 'old config\n'  > "$root/Caddyfile.bak-old"
  printf '%s\n' "$root/Caddyfile.bak-old" > "$root/flip-caddy-backup-$SHA.path"
  printf '{"apps":[{"name":"manavivaha-frontend-%s"}]}\n' "$S8" > "$root/eco-front-$S8.json"
  printf '{"apps":[{"name":"manavivaha-backend-%s"}]}\n'  "$S8" > "$root/eco-back-$S8.json"
  cat > "$root/stub/sudo" <<'STUB'
#!/usr/bin/env bash
echo "sudo $*" >> "$STUB_LOG"
case "$1" in
  cp)  shift; cp "$1" "$STUB_CADDY_TARGET" && exit 0 || exit 1 ;;
  systemctl|caddy) exit "${STUB_RELOAD_RC:-0}" ;;
  *) echo "stub sudo: refusing to execute '$*' - this test never runs a real privileged command" >&2; exit 90 ;;
esac
STUB
  cat > "$root/stub/sleep" <<'STUB'
#!/usr/bin/env bash
echo "sleep $*" >> "$STUB_LOG"
exit 0
STUB
  cat > "$root/stub/curl" <<'STUB'
#!/usr/bin/env bash
echo "curl $*" >> "$STUB_LOG"
printf '{"status":"ok","buildId":"%s"}\n' "${STUB_BUILDID:-$STUB_OLD_SHA}"
STUB
  chmod +x "$root/stub/"*
  : > "$root/stub.log"
}

run_abort() { # run_abort --script <path> --root <dir> [args...]
  # The script under test is a NAMED argument, not the first positional one. This helper is called
  # with the repo's script and with a mutant copy of it, so a positional script made "which file
  # ran" a question of argument order - something a reader has to trace and a scan cannot see.
  # Named, it cannot be confused with the fixture root, and the call that fixes which script runs
  # is visible where it is made.
  local script="" root=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --script) script="${2:?--script needs a path}"; shift 2 ;;
      --root)   root="${2:?--root needs a directory}"; shift 2 ;;
      *) break ;;
    esac
  done
  [ -n "$script" ] || { echo "run_abort: --script is required" >&2; return 90; }
  [ -n "$root" ] || { echo "run_abort: --root is required" >&2; return 90; }
  MV_ABORT_ROOT="$root" STUB_LOG="$root/stub.log" STUB_CADDY_TARGET="$root/Caddyfile.restored" \
  STUB_ROOT="$root" STUB_S8="$S8" STUB_OLD_S8="$OLD_S8" STUB_OLD_SHA="$OLD_SHA" \
  STUB_BUILDID="${STUB_BUILDID:-$OLD_SHA}" STUB_RELOAD_RC="${STUB_RELOAD_RC:-0}" \
  PM2_JLIST_MODE="${PM2_JLIST_MODE:-two}" \
  PATH="$root/stub:$PATH" bash "$script" "$@" 2>&1
}

deleted_anything() { grep -qE "pm2 delete" "$1/stub.log"; }

# ------------------------------------------------------------------ cases ---
case_refuses_without_arguments() {
  local root; root="$(mktemp -d)"; make_root "$root"
  local out; out="$(run_abort --script "$1" --root "$root")"; local rc=$?
  [ "$rc" -ne 0 ] || { echo "exited 0 with no arguments"; rm -rf "$root"; return 1; }
  case "$out" in *usage:*) ;; *) echo "no usage line: $out"; rm -rf "$root"; return 1 ;; esac
  [ ! -s "$root/stub.log" ] || { echo "executed something: $(cat "$root/stub.log")"; rm -rf "$root"; return 1; }
  rm -rf "$root"; return 0
}

case_refuses_without_a_recorded_backup() {
  local root; root="$(mktemp -d)"; make_root "$root"
  rm -f "$root/flip-caddy-backup-$SHA.path"
  local out; out="$(run_abort --script "$1" --root "$root" "$SHA" "$root/eco-front-$S8.json" "$root/eco-back-$S8.json")"; local rc=$?
  [ "$rc" -ne 0 ] || { echo "aborted with no recorded backup"; rm -rf "$root"; return 1; }
  case "$out" in *"refusing to guess"*) ;; *) echo "did not say it refused to guess: $out"; rm -rf "$root"; return 1 ;; esac
  [ ! -s "$root/stub.log" ] || { echo "executed something: $(cat "$root/stub.log")"; rm -rf "$root"; return 1; }
  [ ! -f "$root/flip-abort-$SHA.json" ] || { echo "wrote an outcome record for an abort it refused"; rm -rf "$root"; return 1; }
  rm -rf "$root"; return 0
}

case_refuses_when_the_recorded_backup_is_gone() {
  local root; root="$(mktemp -d)"; make_root "$root"
  rm -f "$root/Caddyfile.bak-old"
  local out; out="$(run_abort --script "$1" --root "$root" "$SHA" "$root/eco-front-$S8.json" "$root/eco-back-$S8.json")"; local rc=$?
  [ "$rc" -ne 0 ] || { echo "aborted with a missing backup file"; rm -rf "$root"; return 1; }
  case "$out" in *"does not exist - refusing"*) ;; *) echo "did not name the missing backup: $out"; rm -rf "$root"; return 1 ;; esac
  [ ! -s "$root/stub.log" ] || { echo "executed something: $(cat "$root/stub.log")"; rm -rf "$root"; return 1; }
  rm -rf "$root"; return 0
}

case_refuses_an_unreadable_eco() {
  local root; root="$(mktemp -d)"; make_root "$root"
  printf 'not json\n' > "$root/eco-front-$S8.json"
  local out; out="$(run_abort --script "$1" --root "$root" "$SHA" "$root/eco-front-$S8.json" "$root/eco-back-$S8.json")"; local rc=$?
  [ "$rc" -ne 0 ] || { echo "accepted an eco that is not JSON"; rm -rf "$root"; return 1; }
  case "$out" in *"cannot read app name"*) ;; *) echo "did not name the unreadable eco: $out"; rm -rf "$root"; return 1 ;; esac
  rm -rf "$root"; return 0
}

case_dry_run_executes_nothing() {
  local root; root="$(mktemp -d)"; make_root "$root"
  local out rc
  out="$(run_abort --script "$1" --root "$root" "$SHA" "$root/eco-front-$S8.json" "$root/eco-back-$S8.json" --dry-run)"; rc=$?
  local ok=0
  [ "$rc" -eq 0 ] || { echo "dry run exited $rc"; ok=1; }
  # a dry run may READ (pm2 jlist, to identify the old release) but must not change anything
  if grep -qE "^(sudo|curl)|pm2 (delete|save)" "$root/stub.log"; then
    echo "a dry run changed something: $(cat "$root/stub.log")"; ok=1
  fi
  [ ! -f "$root/flip-abort-$SHA.json" ] || { echo "a dry run wrote an outcome record"; ok=1; }
  case "$out" in *"DRY RUN"*) ;; *) echo "no DRY RUN banner: $out"; ok=1 ;; esac
  case "$out" in *"manavivaha-frontend-$S8"*) ;; *) echo "the dry run did not name the app it would stop: $out"; ok=1 ;; esac
  case "$out" in *"$OLD_SHA"*) ;; *) echo "the dry run did not name the old sha it would check: $out"; ok=1 ;; esac
  case "$out" in *"STOP: nothing is deleted"*) ;; *) echo "the dry run does not say the reload can stop it: $out"; ok=1 ;; esac
  rm -rf "$root"; return $ok
}

case_real_path_restores_then_stops_the_new_colour() {
  local root; root="$(mktemp -d)"; make_root "$root"
  STUB_BUILDID=$OLD_SHA run_abort --script "$1" --root "$root" "$SHA" "$root/eco-front-$S8.json" "$root/eco-back-$S8.json" >/dev/null 2>&1
  local rc=$?
  local ok=0
  [ "$rc" -eq 0 ] || { echo "real path exited $rc"; ok=1; }
  grep -q "cp $root/Caddyfile.bak-old" "$root/stub.log" || { echo "the backup was never copied into place: $(cat "$root/stub.log")"; ok=1; }
  cmp -s "$root/Caddyfile.bak-old" "$root/Caddyfile.restored" || { echo "the restored config is not the backup's bytes"; ok=1; }
  grep -q "systemctl reload caddy" "$root/stub.log" || { echo "caddy was never reloaded"; ok=1; }
  grep -q "pm2 delete manavivaha-frontend-$S8" "$root/stub.log" || { echo "the new front was never stopped"; ok=1; }
  grep -q "pm2 delete manavivaha-backend-$S8"  "$root/stub.log" || { echo "the new backend was never stopped"; ok=1; }
  grep -q "pm2 save" "$root/stub.log" || { echo "pm2 was never saved"; ok=1; }
  python3 - "$root/flip-abort-$SHA.json" "$OLD_SHA" <<'PY' || ok=1
import json, sys
d = json.load(open(sys.argv[1]))
assert d["outcome"] == "aborted", d
assert d["buildId_seen"] == sys.argv[2], d
assert d["old_sha"] == sys.argv[2], d
assert d["finished_utc"], "no finished_utc recorded"
PY
  rm -rf "$root"; return $ok
}

case_failed_reload_stops_before_deleting() {
  local root; root="$(mktemp -d)"; make_root "$root"
  local out rc
  out="$(STUB_RELOAD_RC=1 STUB_BUILDID=$OLD_SHA run_abort --script "$1" --root "$root" "$SHA" "$root/eco-front-$S8.json" "$root/eco-back-$S8.json")"; rc=$?
  local ok=0
  [ "$rc" -ne 0 ] || { echo "exited 0 after both reload paths failed"; ok=1; }
  if deleted_anything "$root"; then echo "deleted an app after a failed reload: $(cat "$root/stub.log")"; ok=1; fi
  python3 - "$root/flip-abort-$SHA.json" <<'PY' || ok=1
import json, sys
d = json.load(open(sys.argv[1]))
assert d["outcome"] == "abort_failed_reload", d
assert "nothing stopped" in d["detail"], d
PY
  rm -rf "$root"; return $ok
}

case_buildid_mismatch_stops_before_deleting() {
  local root; root="$(mktemp -d)"; make_root "$root"
  local out rc
  out="$(STUB_BUILDID=$SHA run_abort --script "$1" --root "$root" "$SHA" "$root/eco-front-$S8.json" "$root/eco-back-$S8.json")"; rc=$?
  local ok=0
  [ "$rc" -ne 0 ] || { echo "exited 0 while the site still served the new release"; ok=1; }
  if deleted_anything "$root"; then echo "deleted an app while the buildId was wrong: $(cat "$root/stub.log")"; ok=1; fi
  python3 - "$root/flip-abort-$SHA.json" "$SHA" <<'PY' || ok=1
import json, sys
d = json.load(open(sys.argv[1]))
assert d["outcome"] == "abort_failed_buildid", d
assert d["buildId_seen"] == sys.argv[2], d
PY
  rm -rf "$root"; return $ok
}

case_unknown_old_release_refuses_to_claim_success() {
  local root; root="$(mktemp -d)"; make_root "$root"
  local out rc
  out="$(PM2_JLIST_MODE=single STUB_BUILDID=$OLD_SHA run_abort --script "$1" --root "$root" "$SHA" "$root/eco-front-$S8.json" "$root/eco-back-$S8.json")"; rc=$?
  local ok=0
  [ "$rc" -ne 0 ] || { echo "exited 0 without being able to identify the old release"; ok=1; }
  if deleted_anything "$root"; then echo "deleted an app while the old release was unknown"; ok=1; fi
  # the refusal is written to the log, because the script exec-redirects into it before this point
  grep -q -- "--old-sha" "$root/flip-abort-$SHA.log" 2>/dev/null \
    || { echo "did not say which argument settles it: $(cat "$root/flip-abort-$SHA.log" 2>/dev/null)"; ok=1; }
  python3 - "$root/flip-abort-$SHA.json" <<'PY' || ok=1
import json, sys
d = json.load(open(sys.argv[1]))
assert d["outcome"] == "abort_failed_old_unknown", d
PY
  rm -rf "$root"; return $ok
}

case_explicit_old_sha_is_honoured() {
  local root; root="$(mktemp -d)"; make_root "$root"
  local out rc
  out="$(PM2_JLIST_MODE=single STUB_BUILDID=$OLD_SHA run_abort --script "$1" --root "$root" "$SHA" "$root/eco-front-$S8.json" "$root/eco-back-$S8.json" --old-sha "$OLD_SHA")"; rc=$?
  local ok=0
  [ "$rc" -eq 0 ] || { echo "exited $rc with an explicit --old-sha that matched: $out"; ok=1; }
  grep -q "pm2 delete manavivaha-frontend-$S8" "$root/stub.log" || { echo "did not stop the new front on the happy path"; ok=1; }
  rm -rf "$root"; return $ok
}

case_refuses_a_malformed_old_sha() {
  local root; root="$(mktemp -d)"; make_root "$root"
  local out rc
  out="$(run_abort --script "$1" --root "$root" "$SHA" "$root/eco-front-$S8.json" "$root/eco-back-$S8.json" --old-sha notasha)"; rc=$?
  [ "$rc" -ne 0 ] || { echo "accepted --old-sha notasha"; rm -rf "$root"; return 1; }
  case "$out" in *"40 lowercase hex"*) ;; *) echo "did not name the sha rule: $out"; rm -rf "$root"; return 1 ;; esac
  [ ! -s "$root/stub.log" ] || { echo "executed something: $(cat "$root/stub.log")"; rm -rf "$root"; return 1; }
  rm -rf "$root"; return 0
}

# ------------------------------------------------------------------- run ----
echo "== the script must be present"
if [ -f "$ABORT" ]; then pass "mv-flip-abort.sh is in the tree at deploy/host/mv-flip-abort.sh"; else fail "mv-flip-abort.sh is MISSING from the tree"; echo; echo "mv-flip-abort self-test: $PASS passed, $FAIL failed"; exit 1; fi

echo "== refusals, the dry run, and the real path"
# Each case is called by name, so the script it runs is written at the call rather than arriving as
# a value from a list. Same cases, same order, same arguments.
if reason="$(case_refuses_without_arguments "$ABORT")"; then pass case_refuses_without_arguments; else fail "case_refuses_without_arguments${reason:+ - $reason}"; fi
if reason="$(case_refuses_without_a_recorded_backup "$ABORT")"; then pass case_refuses_without_a_recorded_backup; else fail "case_refuses_without_a_recorded_backup${reason:+ - $reason}"; fi
if reason="$(case_refuses_when_the_recorded_backup_is_gone "$ABORT")"; then pass case_refuses_when_the_recorded_backup_is_gone; else fail "case_refuses_when_the_recorded_backup_is_gone${reason:+ - $reason}"; fi
if reason="$(case_refuses_an_unreadable_eco "$ABORT")"; then pass case_refuses_an_unreadable_eco; else fail "case_refuses_an_unreadable_eco${reason:+ - $reason}"; fi
if reason="$(case_refuses_a_malformed_old_sha "$ABORT")"; then pass case_refuses_a_malformed_old_sha; else fail "case_refuses_a_malformed_old_sha${reason:+ - $reason}"; fi
if reason="$(case_dry_run_executes_nothing "$ABORT")"; then pass case_dry_run_executes_nothing; else fail "case_dry_run_executes_nothing${reason:+ - $reason}"; fi
if reason="$(case_real_path_restores_then_stops_the_new_colour "$ABORT")"; then pass case_real_path_restores_then_stops_the_new_colour; else fail "case_real_path_restores_then_stops_the_new_colour${reason:+ - $reason}"; fi
if reason="$(case_explicit_old_sha_is_honoured "$ABORT")"; then pass case_explicit_old_sha_is_honoured; else fail "case_explicit_old_sha_is_honoured${reason:+ - $reason}"; fi

echo "== the two hard stops that used to be gaps"
# The two hard stops, also called by name for the same reason.
if reason="$(case_failed_reload_stops_before_deleting "$ABORT")"; then pass case_failed_reload_stops_before_deleting; else fail "case_failed_reload_stops_before_deleting${reason:+ - $reason}"; fi
if reason="$(case_buildid_mismatch_stops_before_deleting "$ABORT")"; then pass case_buildid_mismatch_stops_before_deleting; else fail "case_buildid_mismatch_stops_before_deleting${reason:+ - $reason}"; fi
if reason="$(case_unknown_old_release_refuses_to_claim_success "$ABORT")"; then pass case_unknown_old_release_refuses_to_claim_success; else fail "case_unknown_old_release_refuses_to_claim_success${reason:+ - $reason}"; fi

# --------------------------------------------------------------- mutants ----
MUTANT_DIR="$(mktemp -d)"
make_mutant() { # make_mutant <name> <old>=>> <new>
  local name="$1" patch="$2"
  cp "$ABORT" "$MUTANT_DIR/$name"; chmod +x "$MUTANT_DIR/$name"
  python3 - "$MUTANT_DIR/$name" "$patch" <<'PY'
import sys
path, patch = sys.argv[1], sys.argv[2]
old, new = patch.split("=>>")
src = open(path).read()
assert old in src, "mutant target not found: %r" % old
open(path, "w").write(src.replace(old, new, 1))
PY
}

echo "== mutant 1: carries on after both reload paths fail"
if make_mutant reload-not-fatal '    write_outcome abort_failed_reload "both reload paths failed; nothing stopped, new colour left running" "$(pub)"
    exit 1=>>    :'; then
  if reason="$(case_failed_reload_stops_before_deleting "$MUTANT_DIR/reload-not-fatal")"; then
    fail "mutant 1 survived - the failed-reload case does not test the hard stop"
  else
    pass "mutant 1 caught by case_failed_reload_stops_before_deleting"
  fi
else
  fail "could not build mutant 1"
fi

echo "== mutant 2: carries on when the public build id is wrong"
if make_mutant buildid-not-checked 'if [ "$p" != "$OLD_SHA" ]; then=>>if false; then'; then
  if reason="$(case_buildid_mismatch_stops_before_deleting "$MUTANT_DIR/buildid-not-checked")"; then
    fail "mutant 2 survived - the build-id case does not test the hard stop"
  else
    pass "mutant 2 caught by case_buildid_mismatch_stops_before_deleting"
  fi
else
  fail "could not build mutant 2"
fi

echo "== mutant 3: no longer refuses when there is no recorded backup"
if make_mutant no-record-refusal '[ -f "$BAK_REC" ] || { echo "no Caddy backup recorded at $BAK_REC - refusing to guess a rollback target" >&2; exit 2; }=>>true'; then
  if reason="$(case_refuses_without_a_recorded_backup "$MUTANT_DIR/no-record-refusal")"; then
    fail "mutant 3 survived - the refusal case does not test the refusal"
  else
    pass "mutant 3 caught by case_refuses_without_a_recorded_backup"
  fi
else
  fail "could not build mutant 3"
fi
rm -rf "$MUTANT_DIR"

echo
echo "mv-flip-abort self-test: $PASS passed, $FAIL failed"
echo "not proven here, and cannot be: the real /etc/caddy copy, the real reload, and the public build id after it."
if [ "$FAIL" -gt 0 ]; then printf 'failed: %s\n' "${FAILED_NAMES[*]}"; exit 1; fi
exit 0
