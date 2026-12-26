#!/usr/bin/env bash
# test-env-permission-guard.sh - prove the app-user readability guard bites.
#
# WHY THIS EXISTS
# The guard in deploy/build/env-permission-guard.sh refuses a release tree the app user cannot
# read. A guard nobody has seen fail is not known to be a guard, so every case below constructs
# a real tree on disk and asks the same function the build calls.
#
# THE FIXTURE IS ONE TREE, CHANGED ONE PERMISSION AT A TIME. T1 is the good tree; T2, T3, T4, T5
# and T8 are that same tree with one permission altered and then restored, so the only variable
# between the pass and the refusal is the permission. That is the property the red proof has to
# have: not "a bad tree fails somewhere" but "this tree passes, and the same tree fails when this
# one bit is wrong".
#
# THE USER UNDER TEST IS THE CALLER, because a test cannot chown to another account without
# root. T6 supplies the owner mismatch a different way: PM2_USER=root against a tree owned by
# the caller, which exercises the same branch the box hits when a build runs without PM2_USER.
#
# USAGE
#   ./test-env-permission-guard.sh                  # tests ../build/env-permission-guard.sh
#   GUARD=/tmp/old/env-permission-guard.sh ./test-env-permission-guard.sh
# Exit 0 = every case behaved. Exit 1 = at least one did not (each failure printed).

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# The guard is sourced by a literal path, not through a variable: gate-parity asks whether a guard
# is RUN by something the gate executes, and `source deploy/build/env-permission-guard.sh` is the
# shape it can see. The variable and $HERE forms still work, so the test runs from anywhere.
if [ -n "${GUARD:-}" ]; then
  # shellcheck source=/dev/null
  . "$GUARD"
elif [ -f deploy/build/env-permission-guard.sh ]; then
  # shellcheck source=/dev/null
  source deploy/build/env-permission-guard.sh
else
  # shellcheck source=/dev/null
  . "$HERE/env-permission-guard.sh"
fi

PASS=0
FAIL=0
FAILED_NAMES=""
fail() { FAIL=$((FAIL+1)); FAILED_NAMES="$FAILED_NAMES $1"; echo "FAIL [$1] $2"; }
pass() { PASS=$((PASS+1)); echo "ok   [$1] $2"; }

ME=$(id -un)
TREE=$(mktemp -d /tmp/env-guard-test.XXXXXX) || exit 2
trap 'chmod -R u+rwX "$TREE" 2>/dev/null; rm -rf "$TREE"' EXIT

# the fixture: a release tree shaped like the one build-release.sh writes
make_tree(){
  rm -rf "$TREE/tree"
  # The fixture's parent is 755 on purpose. mktemp makes it 700, and with a 700 parent T6 would
  # refuse on traversal rather than on the owner mismatch it is there to test - a test that passes
  # for the wrong reason is the defect it is meant to catch.
  chmod 755 "$TREE"
  mkdir -p "$TREE/tree"
  printf 'export PORT=8038\nexport APP_ENV=production\nexport ADMIN_KEY=x\n' > "$TREE/tree/run-api.env"
  printf '#!/bin/bash\nset -a\n. %s/run-api.env\nset +a\n' "$TREE/tree" > "$TREE/tree/run-api.sh"
  chmod 600 "$TREE/tree/run-api.env"
  chmod 755 "$TREE/tree/run-api.sh"
  chmod 755 "$TREE/tree"
}

# expect_pass <name> <description>
expect_pass(){
  if assert_app_user_can_read "$TREE/tree" "$ME"; then
    pass "$1" "$2"
  else
    fail "$1" "expected a pass, got a refusal: $guard_reason"
  fi
}

# expect_refuse <name> <description> <substring the reason must carry>
expect_refuse(){
  if assert_app_user_can_read "$TREE/tree" "$ME"; then
    fail "$1" "expected a refusal, got a pass ($2)"
  elif printf '%s' "$guard_reason" | grep -q -- "$3"; then
    pass "$1" "$2 -- refused: $guard_reason"
  else
    fail "$1" "refused for the wrong reason: '$guard_reason' does not mention '$3'"
  fi
}

make_tree

# T1 - the good tree. Everything below is this tree with one thing changed.
expect_pass T1 "a correct tree (owner $ME, run-api.env 600, run-api.sh 755, dir 755) passes"

# T2 - the environment unreadable by its own owner. Same tree, one chmod.
chmod 000 "$TREE/tree/run-api.env"
expect_refuse T2 "run-api.env mode 000, same tree" "cannot read"
chmod 600 "$TREE/tree/run-api.env"
expect_pass T2b "mode restored to 600, same tree, passes again"

# T3 - secrets exposed. The direction nobody checks: a build that leaves the env world-readable.
chmod 644 "$TREE/tree/run-api.env"
expect_refuse T3 "run-api.env mode 644, same tree" "every account on the box can read"
chmod 640 "$TREE/tree/run-api.env"
expect_refuse T3b "run-api.env mode 640, same tree" "its group can read"
chmod 600 "$TREE/tree/run-api.env"

# T4 - the directory cannot be traversed, so the file inside is unreachable however it is
# permissioned. This is the case that names the directory rather than the file.
chmod 000 "$TREE/tree"
expect_refuse T4 "tree directory mode 000, same tree" "cannot traverse"
chmod 755 "$TREE/tree"

# T5 - the launcher is not executable, which pm2 needs because it execs the file.
chmod 644 "$TREE/tree/run-api.sh"
expect_refuse T5 "run-api.sh mode 644, same tree" "not executable"
chmod 755 "$TREE/tree/run-api.sh"

# T6 - the owner mismatch, the case a build without PM2_USER produces. root owns nothing here
# and is not the caller, so the owner check refuses before any read test.
if assert_app_user_can_read "$TREE/tree" "root"; then
  fail T6 "PM2_USER=root against a tree owned by $ME passed; the owner check did not bite"
elif printf '%s' "$guard_reason" | grep -q "not 'root'"; then
  pass T6 "PM2_USER=root against a tree owned by $ME -- refused: $guard_reason"
else
  fail T6 "refused for the wrong reason: $guard_reason"
fi

# T7 - PM2_USER unset, which is the original defect: the chown was skipped and nothing said so.
if assert_app_user_can_read "$TREE/tree" ""; then
  fail T7 "PM2_USER unset passed; this is exactly the hole the guard exists to close"
elif printf '%s' "$guard_reason" | grep -q "PM2_USER is not set"; then
  pass T7 "PM2_USER unset -- refused: $guard_reason"
else
  fail T7 "refused for the wrong reason: $guard_reason"
fi

# T8 - a user that does not exist. Named rather than assumed away.
if assert_app_user_can_read "$TREE/tree" "no-such-user-xyzzy"; then
  fail T8 "a non-existent user passed"
elif printf '%s' "$guard_reason" | grep -q "not a user on this host"; then
  pass T8 "a non-existent PM2_USER -- refused: $guard_reason"
else
  fail T8 "refused for the wrong reason: $guard_reason"
fi

# T10 - the named user is not the user the serving release belongs to. Every permission check on
# the new tree passes; the build must still refuse, because pm2 runs the backend as someone else.
PREV="$TREE/prev"
rm -rf "$PREV"; mkdir -p "$PREV"
printf 'export PORT=8036\n' > "$PREV/run-api.env"
printf '#!/bin/bash\n' > "$PREV/run-api.sh"
chmod 600 "$PREV/run-api.env"; chmod 755 "$PREV/run-api.sh"
if assert_prev_release_owned_by "$PREV" "root"; then
  fail T10 "a serving release owned by $ME was accepted for PM2_USER=root"
elif printf '%s' "$guard_reason" | grep -q "owns run-api.env as"; then
  pass T10 "PM2_USER=root against a serving release owned by $ME -- refused: $guard_reason"
else
  fail T10 "refused for the wrong reason: $guard_reason"
fi
if assert_prev_release_owned_by "$PREV" "$ME"; then
  pass T10b "the same serving release against its own owner -- passes"
else
  fail T10b "expected a pass, got: $guard_reason"
fi

# T9 - the good tree one last time, so the run cannot end with the fixture left broken.
make_tree
expect_pass T9 "the good tree again after every case -- passes"

echo
echo "cases: $((PASS+FAIL))  passed: $PASS  failed: $FAIL"
[ "$FAIL" -eq 0 ] || { echo "FAILED:$FAILED_NAMES"; exit 1; }
exit 0
