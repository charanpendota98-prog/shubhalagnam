#!/usr/bin/env bash
# test-build-release-prev.sh - which release does build-release.sh carry the env from?
#
# WHY THIS EXISTS
# Until 2026-12-25 build-release.sh chose the previous release with a lexicographic sort of
# manavivaha-back-* directory names. On 2026-12-24 that chose manavivaha-back-dd05420d, a Dec 22
# hand-built tree, because "d" sorts after "8", while the tree actually running was
# manavivaha-back-8332ab92. A directory name is not evidence about what is running, and the cost
# of getting it wrong is a launcher carrying another release's environment.
#
# WHAT IT ASSERTS
#   T1  live tree sorts LOW, stale tree sorts HIGH, pm2 reports the live one  -> picks the live one
#   T2  pm2 reports no online backend                                        -> non-zero, names why
#   T3  pm2 itself fails                                                     -> non-zero, names why
#   T4  two online backends                                                  -> non-zero, names why
#   T5  PREV_BACK_DIR given explicitly                                       -> that path wins
#   T6  PREV_BACK_DIR points at nothing                                      -> non-zero, names why
#   T7  no pm2 on PATH at all                                                -> non-zero, names why
#
# T1 is the regression: a sort-based script picks the stale tree and fails this test.
# T2/T3/T4/T6/T7 are the hard-stop rule: no fallback, no best guess, and the message says what
# it could not determine.
#
# USAGE
#   ./test-build-release-prev.sh                          # tests ../build-release.sh
#   BUILD_RELEASE=/tmp/old-build-release.sh ./test-build-release-prev.sh
# Exit 0 = every case behaved. Exit 1 = at least one did not (each failure printed).
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD_RELEASE="${BUILD_RELEASE:-$HERE/build-release.sh}"
[ -f "$BUILD_RELEASE" ] || { echo "no script at $BUILD_RELEASE" >&2; exit 2; }
# The script under test can be replaced from the environment, so its identity is an argument: the
# caller names the sha256 it expects beside the path, and this refuses anything else before the
# first case runs. A test that will happily run whatever BUILD_RELEASE points at cannot say which
# build-release.sh its green is about - and the whole point of this file is to prove what the
# running release was resolved FROM, so "which script ran" is the one thing it must not guess.
[ -x "$BUILD_RELEASE" ] || { echo "not executable: $BUILD_RELEASE" >&2; exit 2; }
[ -n "${BUILD_RELEASE_SHA256:-}" ] || { echo "BUILD_RELEASE_SHA256 is required: name the sha256 of the build-release.sh to test" >&2; exit 2; }
BUILD_RELEASE_ACTUAL=$(sha256sum "$BUILD_RELEASE" | cut -d' ' -f1)
[ "$BUILD_RELEASE_ACTUAL" = "$BUILD_RELEASE_SHA256" ] || { echo "refusing $BUILD_RELEASE: it is $BUILD_RELEASE_ACTUAL, not the $BUILD_RELEASE_SHA256 the caller named" >&2; exit 2; }
echo "testing: $BUILD_RELEASE sha256 $BUILD_RELEASE_ACTUAL"

SHA=9d622e8854ea8268bbc004da71fb0003955baf29
PASS=0
FAIL=0
FAILED_NAMES=""

fail() { FAIL=$((FAIL+1)); FAILED_NAMES="$FAILED_NAMES $1"; echo "FAIL [$1] $2"; }
pass() { PASS=$((PASS+1)); echo "ok   [$1] $2"; }

# --- fixture: a deploy root with a live tree that sorts LOW and a stale tree that sorts HIGH
mk_fixture() {
  ROOT=$(mktemp -d)
  LIVE=$ROOT/manavivaha-back-aaa11111          # sorts BEFORE the stale one
  STALE=$ROOT/manavivaha-back-zzz99999         # sorts AFTER it - this is what the old sort picked
  for d in "$LIVE" "$STALE"; do
    mkdir -p "$d"
    printf 'export TSAP_DB_FILE=%s/state/data_db.json\nexport PORT=8038\n' "$d" > "$d/run-api.env"
    chmod 600 "$d/run-api.env"
    printf '#!/bin/bash\nexec /usr/bin/python3 -m uvicorn backend.main:app\n' > "$d/run-api.sh"
    chmod 755 "$d/run-api.sh"
  done
  # a fake pm2 that answers `pm2 jlist` with whatever the case wants
  BIN=$(mktemp -d)
  cat > "$BIN/pm2" <<'FAKE'
#!/usr/bin/env bash
case "${FAKE_PM2_MODE:-live}" in
  live)
    printf '[{"name":"manavivaha-backend-aaa11111","pm2_env":{"status":"online","pm_exec_path":"%s/run-api.sh"}},{"name":"manavivaha-frontend-aaa11111","pm2_env":{"status":"online","pm_exec_path":"%s/server.js"}}]' "$FAKE_LIVE" "$FAKE_LIVE"
    ;;
  none)
    printf '[{"name":"manavivaha-frontend-aaa11111","pm2_env":{"status":"online","pm_exec_path":"%s/server.js"}}]' "$FAKE_LIVE"
    ;;
  two)
    printf '[{"name":"a","pm2_env":{"status":"online","pm_exec_path":"%s/run-api.sh"}},{"name":"b","pm2_env":{"status":"online","pm_exec_path":"%s/run-api.sh"}}]' "$FAKE_LIVE" "$FAKE_STALE"
    ;;
  broken)
    echo "pm2: connection refused" >&2
    exit 1
    ;;
esac
FAKE
  chmod 755 "$BIN/pm2"
}

run_case() { # run_case <name> <env assignments...> -- <expected>
  local name="$1"; shift
  OUT=$(env -i PATH="$BIN:/usr/local/bin:/usr/bin:/bin" HOME="$HOME" \
        DEPLOY_ENV=/nonexistent DEPLOY_ROOT="$ROOT" \
        FAKE_LIVE="$LIVE" FAKE_STALE="$STALE" "$@" \
        bash "$BUILD_RELEASE" "$SHA" --resolve-prev 2>"$ROOT/err")
  RC=$?
  ERR=$(cat "$ROOT/err")
}

echo "cases below run against the script whose sha256 is printed above"
echo "fixture: manavivaha-back-aaa11111 is the live tree (sorts LOW), manavivaha-back-zzz99999 is"
echo "         a stale tree (sorts HIGH). A name sort picks the stale one; that is the regression."
echo

# --- T0: the fixture is discriminating. The OLD rule, run against it, picks the stale tree.
# Without this, T1 could pass on a fixture where the two answers happen to be the same and prove
# nothing. This is the bug, reproduced, so the test can be trusted to catch it coming back.
mk_fixture
OLD_PICK=$(ls -d "$ROOT"/manavivaha-back-* 2>/dev/null | grep -vE '\.(new|prev)$' | sort | tail -1)
if [ "$OLD_PICK" = "$STALE" ]; then
  pass T0 "the old name-sort rule picks the stale tree ($(basename "$STALE")) - fixture discriminates"
else
  fail T0 "the fixture does not discriminate: old rule picked '$OLD_PICK'"
fi
rm -rf "$ROOT" "$BIN"

# --- T1: the regression. pm2 says the live (low-sorting) tree is running.
mk_fixture
run_case T1 FAKE_PM2_MODE=live
if [ "$RC" -eq 0 ] && [ "$OUT" = "$LIVE" ]; then
  pass T1 "picked the running tree $LIVE"
elif [ "$OUT" = "$STALE" ]; then
  fail T1 "picked the STALE tree $STALE - this is the sort bug (exit $RC)"
else
  fail T1 "expected $LIVE, got '$OUT' (exit $RC, stderr: ${ERR:0:120})"
fi
rm -rf "$ROOT" "$BIN"

# --- T2: pm2 reports no online backend
mk_fixture
run_case T2 FAKE_PM2_MODE=none
if [ "$RC" -ne 0 ] && printf '%s' "$ERR" | grep -qi "no online pm2 app"; then
  pass T2 "refused and named the reason: $(printf '%s' "$ERR" | head -1 | cut -c1-80)"
elif [ "$RC" -ne 0 ]; then
  fail T2 "refused (exit $RC) but the message does not say what it could not determine: ${ERR:0:120}"
else
  fail T2 "exit 0 with '$OUT' - a missing backend is a hard stop, not a guess"
fi
rm -rf "$ROOT" "$BIN"

# --- T3: pm2 itself fails
mk_fixture
run_case T3 FAKE_PM2_MODE=broken
if [ "$RC" -ne 0 ] && printf '%s' "$ERR" | grep -qi "pm2 jlist failed"; then
  pass T3 "refused and named the pm2 failure"
elif [ "$RC" -ne 0 ]; then
  fail T3 "refused (exit $RC) without naming the pm2 failure: ${ERR:0:120}"
else
  fail T3 "exit 0 with '$OUT' - a broken pm2 must not produce an answer"
fi
rm -rf "$ROOT" "$BIN"

# --- T4: two online backends
mk_fixture
run_case T4 FAKE_PM2_MODE=two
if [ "$RC" -ne 0 ] && printf '%s' "$ERR" | grep -qi "more than one"; then
  pass T4 "refused and named both"
else
  fail T4 "expected a refusal naming both online backends, got exit $RC out='$OUT' err=${ERR:0:120}"
fi
rm -rf "$ROOT" "$BIN"

# --- T5: an explicit PREV_BACK_DIR wins (this is the documented route on the box)
mk_fixture
run_case T5 FAKE_PM2_MODE=none PREV_BACK_DIR="$STALE"
if [ "$RC" -eq 0 ] && [ "$OUT" = "$STALE" ]; then
  pass T5 "explicit PREV_BACK_DIR used even though pm2 knows nothing"
else
  fail T5 "expected $STALE, got '$OUT' (exit $RC)"
fi
rm -rf "$ROOT" "$BIN"

# --- T6: PREV_BACK_DIR points at nothing
mk_fixture
run_case T6 FAKE_PM2_MODE=live PREV_BACK_DIR="$ROOT/manavivaha-back-nope"
if [ "$RC" -ne 0 ] && printf '%s' "$ERR" | grep -qi "not a release directory"; then
  pass T6 "refused and named the bad PREV_BACK_DIR"
else
  fail T6 "expected a refusal naming the bad path, got exit $RC out='$OUT' err=${ERR:0:120}"
fi
rm -rf "$ROOT" "$BIN"

# --- T7: no pm2 on PATH at all
mk_fixture
rm -f "$BIN/pm2"
run_case T7 FAKE_PM2_MODE=live
if [ "$RC" -ne 0 ] && printf '%s' "$ERR" | grep -qi "pm2"; then
  pass T7 "refused when pm2 is not there"
else
  fail T7 "expected a refusal naming pm2, got exit $RC out='$OUT' err=${ERR:0:120}"
fi
rm -rf "$ROOT" "$BIN"

echo
echo "passed: $PASS   failed: $FAIL"
[ "$FAIL" -eq 0 ] || { echo "FAILED CASES:$FAILED_NAMES"; exit 1; }
exit 0
