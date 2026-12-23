#!/usr/bin/env bash
# test_install.sh - install.sh puts the tracked scripts where the box runs them, and refuses when
# what it would install is not all there.
#
# install.sh is the step that makes the file the box runs a checked artifact of a commit rather
# than a hand-edited file. A test that only ran --check would prove the comparison works and
# nothing about the install; a test that only installed would prove nothing about the refusal.
# So: install into a throwaway DEST, require --check to agree with what was just installed, then
# take a file out of the tree it installs from and require the install to refuse.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE" || exit 1
PASS=0; FAIL=0
check(){ if [ "$2" = "0" ]; then PASS=$((PASS+1)); printf '  PASS  %s\n' "$1"; else FAIL=$((FAIL+1)); printf '  FAIL  %s\n' "$1"; fi; }

D=$(mktemp -d); trap 'rm -rf "$D"' EXIT

DEST="$D" bash ./install.sh >/dev/null 2>&1
check "install.sh installs into an empty destination" $?

DEST="$D" bash ./install.sh --check >/dev/null 2>&1
check "the check agrees with what the install just wrote" $?

# The negative control: install from a copy of this directory that is missing one of the files
# it is meant to install. A partial install on the box is a flip that fails halfway.
T=$(mktemp -d)
cp -a . "$T/host"
rm -f "$T/host/mv-flip-refusals.sh"
D2=$(mktemp -d)
if DEST="$D2" bash "$T/host/install.sh" >/dev/null 2>&1; then
  check "a file missing from the tree is refused" 1
else
  check "a file missing from the tree is refused" 0
fi
rm -rf "$T" "$D2"

echo
if [ "$FAIL" = "0" ]; then echo "ALL CHECKS PASSED ($PASS)"; exit 0; fi
echo "$FAIL CHECK(S) FAILED"; exit 1
