#!/usr/bin/env bash
# test-front-tree-writable.sh - prove the front-tree writability guard bites.
#
# WHY THIS EXISTS
# The guard in deploy/build/front-tree-writable.sh refuses a frontend tree in which the app user
# cannot write the directories Next writes at runtime. A guard nobody has seen fail is not known
# to be a guard, so every case below builds a real tree on disk and asks the same functions the
# build calls.
#
# THE FIXTURE IS ONE TREE, CHANGED ONE BIT AT A TIME. T1 is the good tree; T2 is that same tree
# with one directory's write bit removed and then restored, so the only variable between the pass
# and the refusal is that bit. That is the property a red proof has to have: not "a bad tree fails
# somewhere" but "this tree passes, and the same tree fails when this one permission is wrong".
#
# THE USER UNDER TEST IS THE CALLER for T1, T2, T3, T5, T6 and T7, because a test cannot chown to
# another account without privilege. T4 supplies the case that matters for a real deploy - a DIFFERENT
# user that cannot write the tree - by dropping privilege, and says so plainly when the environment
# will not let it, rather than passing on a case it never ran.
#
# WHAT THIS CANNOT PROVE, said plainly: that Next 16.4.6 writes to exactly these four paths. That
# was established by reading the installed version (the paths and their source lines are cited in
# front-tree-writable.sh) and by two production failures, not by this test. This test proves the
# guard refuses what it says it refuses.
#
# USAGE
#   ./test-front-tree-writable.sh          # tests the sibling guard files
# Exit 0 = every case behaved. Exit 1 = at least one did not (each failure printed).

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Sourced by literal path where possible: gate-parity asks whether a guard is RUN by something the
# gate executes, and `source deploy/build/front-tree-writable.sh` is the shape it can see.
if [ -f deploy/build/env-permission-guard.sh ]; then
  # shellcheck source=/dev/null
  source deploy/build/env-permission-guard.sh
  # shellcheck source=/dev/null
  source deploy/build/front-tree-writable.sh
else
  # shellcheck source=/dev/null
  . "$HERE/env-permission-guard.sh"
  # shellcheck source=/dev/null
  . "$HERE/front-tree-writable.sh"
fi

PASS=0
FAIL=0
SKIPPED=""
FAILED_NAMES=""
fail() { FAIL=$((FAIL+1)); FAILED_NAMES="$FAILED_NAMES $1"; echo "FAIL [$1] $2"; }
pass() { PASS=$((PASS+1)); echo "ok   [$1] $2"; }

ME=$(id -un)
TREE=$(mktemp -d /tmp/front-writable-test.XXXXXX) || exit 2
trap 'chmod -R u+rwX "$TREE" 2>/dev/null; rm -rf "$TREE"' EXIT

# the fixture: a frontend tree shaped like the one build-release.sh unpacks, with none of the
# runtime directories present - which is the state the artefact is in.
make_tree(){
  chmod 755 "$TREE"
  rm -rf "$TREE/front"
  mkdir -p "$TREE/front/.next/server/app"
  printf '%s\n' '{"version":3}' > "$TREE/front/.next/BUILD_ID"
  printf 'console.log("bundle")\n' > "$TREE/front/.next/server/app/page.js"
  chmod -R 755 "$TREE/front"
}

# ---------------------------------------------------------------------------------------------
# T1 - the good tree: ensure places the whole set, assert proves the app user can write it.
make_tree
if ensure_front_tree_writable "$TREE/front" "$ME"; then
  missing=""
  for rel in $(front_writable_dirs); do
    [ -d "$TREE/front/$rel" ] || missing="$missing $rel"
  done
  if [ -n "$missing" ]; then
    fail T1 "ensure returned 0 but did not create:$missing"
  elif ! assert_front_tree_writable "$TREE/front" "$ME"; then
    fail T1 "assert refused the tree ensure just prepared: $front_reason"
  else
    owner_bad=""
    for rel in $(front_writable_dirs); do
      [ "$(guard_owner "$TREE/front/$rel")" = "$ME" ] || owner_bad="$owner_bad $rel"
      [ "$(guard_mode_bits "$TREE/front/$rel")" = "755" ] || owner_bad="$owner_bad $rel(mode)"
    done
    if [ -n "$owner_bad" ]; then
      fail T1 "wrong owner or mode on:$owner_bad"
    else
      pass T1 "ensure placed $(front_writable_dirs | wc -l) directories, all owned by $ME at mode 755, and assert proved a write in each"
    fi
  fi
else
  fail T1 "ensure refused the good tree: $front_reason"
fi

# ---------------------------------------------------------------------------------------------
# T2 - THE RED PROOF. The same tree with one write bit removed: the assert must refuse and must
# name the directory. Then restore the bit and the same call must pass.
VICTIM=".next/server/route-cache"
chmod 555 "$TREE/front/$VICTIM"
if assert_front_tree_writable "$TREE/front" "$ME"; then
  fail T2 "assert passed a tree where $VICTIM is mode 555 and the app user cannot write it"
else
  case "$front_reason" in
    *"$VICTIM"*) refusal="$front_reason" ;;
    *) refusal="" ;;
  esac
  if [ -z "$refusal" ]; then
    fail T2 "assert refused for the right reason but did not name $VICTIM: $front_reason"
  else
    chmod 755 "$TREE/front/$VICTIM"
    if assert_front_tree_writable "$TREE/front" "$ME"; then
      pass T2 "the same tree refused on a mode-555 $VICTIM and passed once the bit was restored"
    else
      fail T2 "the same tree still refused after the bit was restored: $front_reason"
    fi
  fi
fi

# ---------------------------------------------------------------------------------------------
# T3 - a tree that cannot be prepared: .next itself is not writable, so the first mkdir fails and
# the refusal must name the parent's owner and mode rather than a bare "could not create".
make_tree
chmod 555 "$TREE/front/.next"
if ensure_front_tree_writable "$TREE/front" "$ME"; then
  fail T3 "ensure returned 0 with .next at mode 555"
else
  case "$front_reason" in
    *".next/cache"*|*".next/server/route-cache"*) pass T3 "ensure refused and named the path it could not create: ${front_reason:0:120}" ;;
    *) fail T3 "ensure refused without naming a path from the set: $front_reason" ;;
  esac
fi
chmod 755 "$TREE/front/.next"

# ---------------------------------------------------------------------------------------------
# T4 - THE WRITE REFUSAL EXERCISED AS A DIFFERENT USER, which is the case T2 cannot reach. T2 changes
# a mode and asks the same user; T4 asks a user that owns nothing in the tree at all, which is what
# the build does when PM2_USER is the app account and the build runs as someone else.
#
# WHY THIS IS NOT THE ORIGINAL T4. The first version used a user the build "cannot become" and
# expected the refusal that branch produces. On the GitHub runner the process is `runner` with
# passwordless sudo, so sudo CAN become root, root can write anything, and the assert correctly
# passed - the case failed for the right reason and proved nothing about writing. It was proved
# locally as a user without sudo, which is why it never met this. Dropping privilege asks the
# question that actually matters instead of a question the runner cannot ask.
DROP=""
if [ "$(id -u)" = "0" ] && command -v setpriv >/dev/null 2>&1; then
  DROP="setpriv --reuid=65534 --regid=65534 --clear-groups"
elif command -v setpriv >/dev/null 2>&1 && command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
  DROP="sudo -n setpriv --reuid=65534 --regid=65534 --clear-groups"
elif [ "$(id -u)" = "0" ] && command -v runuser >/dev/null 2>&1; then
  DROP="runuser -u nobody --"
elif command -v runuser >/dev/null 2>&1 && command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
  DROP="sudo -n runuser -u nobody --"
fi
if [ -z "$DROP" ]; then
  # NOT a quiet skip. The property is named as untested, in the run and in the summary line, so a
  # green suite cannot be read as proof of something it never exercised.
  echo "SKIP [T4] no way to drop privilege here (not root, no passwordless sudo, or no setpriv)."
  echo "     UNTESTED IN THIS ENVIRONMENT: that assert_front_tree_writable refuses a tree when the"
  echo "     app user is a DIFFERENT user that cannot write it. T2 still proves the same refusal for"
  echo "     the caller's own tree, so the guard is not unproven - this one property is."
  SKIPPED="$SKIPPED T4"
else
  make_tree
  ensure_front_tree_writable "$TREE/front" "$ME" >/dev/null 2>&1
  # traversable by others, writable by nobody: the tree the app user must be refused on
  chmod 755 "$TREE" "$TREE/front"
  # the guard files are copied in, so the case does not depend on the checkout being readable by
  # the dropped user - a permission on the workspace is not the property under test
  cp "$HERE/env-permission-guard.sh" "$HERE/front-tree-writable.sh" "$TREE/" 2>/dev/null
  chmod 644 "$TREE"/*.sh 2>/dev/null
  out=$($DROP bash -c '. "$1/env-permission-guard.sh"; . "$1/front-tree-writable.sh"; assert_front_tree_writable "$2" nobody; echo "rc=$?"; echo "reason=$front_reason"' _ "$TREE" "$TREE/front" 2>&1)
  rc=$(printf '%s\n' "$out" | sed -n 's/^rc=//p' | tail -1)
  reason=$(printf '%s\n' "$out" | sed -n 's/^reason=//p' | tail -1)
  if [ "$rc" != "1" ]; then
    fail T4 "as nobody the assert returned rc=${rc:-none} instead of refusing; output: $(printf '%s' "$out" | head -3 | tr '\n' ' ')"
  else
    case "$reason" in
      *"cannot write"*) pass T4 "as nobody, the assert refused a tree it cannot write: ${reason:0:110}" ;;
      *) fail T4 "as nobody, the assert refused for an unexpected reason: $reason" ;;
    esac
  fi
fi

# ---------------------------------------------------------------------------------------------
# T5 - not a frontend tree at all: no .next. The refusal must say so rather than creating a tree.
make_tree
rm -rf "$TREE/front/.next"
if ensure_front_tree_writable "$TREE/front" "$ME"; then
  fail T5 "ensure accepted a tree with no .next"
else
  case "$front_reason" in
    *".next"*) pass T5 "ensure refused a tree with no .next: ${front_reason:0:100}" ;;
    *) fail T5 "ensure refused for an unexpected reason: $front_reason" ;;
  esac
fi

# ---------------------------------------------------------------------------------------------
# T6 - a rebuild over a tree left behind by an earlier build: the directories exist but one was
# left at mode 555. ensure must REPAIR it, not merely leave it, and assert must then pass. This is
# the case that separates "created" from "usable".
make_tree
ensure_front_tree_writable "$TREE/front" "$ME" >/dev/null 2>&1
chmod 555 "$TREE/front/.next/cache/images"
if ! ensure_front_tree_writable "$TREE/front" "$ME"; then
  fail T6 "ensure refused to repair a directory left at mode 555: $front_reason"
elif assert_front_tree_writable "$TREE/front" "$ME"; then
  pass T6 "ensure repaired a directory left at mode 555 by an earlier build and assert then passed"
else
  fail T6 "ensure returned 0 but the repaired tree still fails the assert: $front_reason"
fi

# ---------------------------------------------------------------------------------------------
# T7 - THE SET ITSELF. Every case above reads its list from front_writable_dirs(), so a path
# dropped from that function shrinks the test with it: the fixture would check four directories
# when the function offers four, three when it offers three, and pass either way. That is the
# failure that matters most, because an incomplete set is exactly the defect this branch exists to
# close, and it would ship green. So the expected set is written here INDEPENDENTLY, and a change
# to the list has to be made twice, deliberately, in the same commit.
EXPECTED_DIRS=".next/cache
.next/cache/fetch-cache
.next/cache/images
.next/server/route-cache"
ACTUAL_DIRS=$(front_writable_dirs | sort)
if [ "$ACTUAL_DIRS" = "$(printf '%s\n' "$EXPECTED_DIRS" | sort)" ]; then
  pass T7 "the guarded set is exactly the four enumerated directories"
else
  fail T7 "the guarded set has changed. Expected: $(printf '%s\n' "$EXPECTED_DIRS" | tr '\n' ' ') Got: $(printf '%s\n' "$ACTUAL_DIRS" | tr '\n' ' '). If Next now writes somewhere else, add it to front-tree-writable.sh AND here, with the source line that names it."
fi

echo
echo "passed: $PASS   failed: $FAIL   skipped:${SKIPPED:- none}"
[ "$FAIL" -eq 0 ] || { echo "failed cases:$FAILED_NAMES"; exit 1; }
exit 0
