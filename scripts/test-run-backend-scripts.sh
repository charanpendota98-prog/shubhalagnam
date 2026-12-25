#!/usr/bin/env bash
#
# THE GATE MUST NAME THE TESTS, NOT ONLY THE FILE.
#
# On 2026-12-25 one filename carried two unrelated failures on two trees: an AssertionError in
# test_saved_preference_reaches_exp_filters and a KeyError in
# test_diet_preference_produces_factual_checks, two lines apart in one file, one a FAILURE and
# one an ERROR. The annotation said "test_profile_for_diet_repair.py: exited 1", the file name
# was the same in both, and two lanes nearly wrote one story for two breaks. The failing test
# names were already in the per-file output - they were printed and then discarded.
#
# This test drives the REAL runner over a fixture directory holding one file with two failing
# tests and one file that passes, and asserts the output names both tests and the file.
#
# RED FIRST: on the tree this was written against, the runner names the file only, so the
# assertions on the test names fail.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNNER="$HERE/run-backend-scripts.sh"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"

cat > test_two_breaks.py <<'PY'
import unittest

class TwoBreaks(unittest.TestCase):
    def test_saved_preference_reaches_exp_filters(self):
        self.assertEqual('Any', 'Vegetarian')

    def test_diet_preference_produces_factual_checks(self):
        raise KeyError('MVPFDT0022')

if __name__ == '__main__':
    unittest.main()
PY

cat > test_all_green.py <<'PY'
import unittest

class Green(unittest.TestCase):
    def test_nothing_is_wrong(self):
        self.assertTrue(True)

if __name__ == '__main__':
    unittest.main()
PY

fail=0
out=$(PYTHON=python3 bash "$RUNNER" . 2>&1); rc=$?
printf '%s\n' "$out"

expect_has() { # <needle> <why>
  case "$out" in
    *"$1"*) printf 'ok   %s\n' "$2" ;;
    *) printf 'FAIL %s: output does not contain "%s"\n' "$2" "$1"; fail=1 ;;
  esac
}

if [ "$rc" -eq 0 ]; then printf 'FAIL the runner exited 0 with a failing file present\n'; fail=1; fi
# THE ACCEPTANCE IS ABOUT THE SUMMARY LINES, NOT THE LOG BODY. The file's own output already
# contains the test names - that is how they were printed and then thrown away. What a lane
# reading annotations could not see was which tests failed, so the assertions below look only at
# the failure block and at the annotations.
block=$(printf '%s\n' "$out" | grep -E "^[[:space:]]+test_two_breaks\.py:" || true)
if [ -z "$block" ]; then
  printf 'FAIL no failure line for test_two_breaks.py in the summary block\n'; fail=1
else
  printf 'ok   the summary block names the file\n'
  case "$block" in
    *test_saved_preference_reaches_exp_filters*) printf 'ok   the summary block names the FAILURE test\n' ;;
    *) printf 'FAIL the summary line does not name test_saved_preference_reaches_exp_filters: %s\n' "$block"; fail=1 ;;
  esac
  case "$block" in
    *test_diet_preference_produces_factual_checks*) printf 'ok   the summary block names the ERROR test\n' ;;
    *) printf 'FAIL the summary line does not name test_diet_preference_produces_factual_checks: %s\n' "$block"; fail=1 ;;
  esac
fi

# The annotation is the only thing a lane without the log API can read, so the two breaks must
# be distinguishable from it alone.
annline=$(printf '%s\n' "$out" | grep '^::error' | grep 'test_two_breaks\.py' || true)
if [ -z "$annline" ]; then
  printf 'FAIL no annotation naming test_two_breaks.py\n'; fail=1
else
  case "$annline" in
    *test_saved_preference_reaches_exp_filters*test_diet_preference_produces_factual_checks*|*test_diet_preference_produces_factual_checks*test_saved_preference_reaches_exp_filters*)
      printf 'ok   one annotation names both breaks\n' ;;
    *) printf 'FAIL the annotation does not name both tests: %s\n' "$annline"; fail=1 ;;
  esac
fi

# And a clean run must stay clean.
rm test_two_breaks.py
out=$(PYTHON=python3 bash "$RUNNER" . 2>&1); rc=$?
if [ "$rc" -ne 0 ]; then printf 'FAIL a clean run exited %s\n--- output ---\n%s\n' "$rc" "$out"; fail=1
else printf 'ok   a clean run exits 0\n'; fi

if [ "$fail" != 0 ]; then echo "backend-scripts reporter: FAILED" >&2; exit 1; fi
echo "backend-scripts reporter: 6 cases pass"
