#!/usr/bin/env bash
# Run every backend test script in its own process, and report EVERY failure.
#
# WHY THIS IS A FILE AND NOT AN INLINE BLOCK
# The loop used to `exit 1` at the first failing file, so one red hid every red behind
# it: a single failure in backend/tests left eighteen more files that failed the same
# way invisible, and they were found by hand. A gate that stops at the first problem
# reports the first problem, not the state of the code.
#
# WHAT IT CHECKS PER FILE
#   - it exits 0
#   - it prints something (a file that prints nothing has proved nothing)
#   - it does not report zero tests (a runner that collected nothing)
# Files declared in gate-helper-modules.txt are exempt from the output requirement,
# because they are modules other suites import rather than tests.
#
# USAGE
#   bash scripts/run-backend-scripts.sh [directory]      (default: current directory)
#   PYTHON=python3 bash scripts/run-backend-scripts.sh   (interpreter override)
#   PER_FILE_TIMEOUT=300 bash scripts/run-backend-scripts.sh  (seconds per file)
#
# THE TIMEOUT IS A GUESS. 300 seconds per file bites only on a true hang: no current
# file is near it as far as anyone has measured, and nobody has measured the slowest
# one. It exists because a script that never returns stalls the job until the job
# timeout and every file after it is never reached - so a hang used to look like a
# truncated run rather than a failure. Deriving the number from the slowest real file
# needs a measurement that has not been taken; until then this is a stated guess.
#
# `set -e` is deliberately absent: a failing file must not end the run.
set -uo pipefail

dir="${1:-.}"
cd "$dir" || { echo "run-backend-scripts: no such directory: $dir" >&2; exit 2; }

py="${PYTHON:-python}"
helpers=""
if [ -f gate-helper-modules.txt ]; then
  helpers=$(grep -vE '^[[:space:]]*(#|$)' gate-helper-modules.txt | awk '{print $1}')
fi

# THE TEST NAMES, FROM THE OUTPUT THIS SCRIPT ALREADY HAS. They were being printed and then
# deleted, so the summary named a file and nothing else: on 2026-12-25 one filename carried an
# AssertionError in one test and a KeyError in another, two lines apart, and the annotation said
# only "test_profile_for_diet_repair.py: exited 1". Two lanes nearly wrote one story for two
# breaks. Both formats are read, because both are in use here.
failing_tests(){ # $1 = the file's captured output
  {
    grep -E '^(FAIL|ERROR): [A-Za-z0-9_]' "$1" 2>/dev/null | sed -E 's/^(FAIL|ERROR): ([A-Za-z0-9_.]+).*/\1: \2/'
    # pytest's short summary: the target has to look like a node id, so unittest's own
    # "FAILED (failures=1, errors=1)" line is not mistaken for a test name.
    grep -E '^(FAILED|ERROR) [^ ]+::[^ ]+' "$1" 2>/dev/null | sed -E 's/^(FAILED|ERROR) ([^ ]+).*/\1: \2/'
  } | awk '!seen[$0]++'
}

failures=()
annotations=()
ran=0
for test_file in test_*.py; do
  [ -e "$test_file" ] || continue
  echo "=== ${test_file} ==="
  output=$(mktemp)
  # Both streams: unittest writes its summary to stderr.
  timeout "${PER_FILE_TIMEOUT:-300}" "$py" "${test_file}" >"${output}" 2>&1
  status=$?
  cat "${output}"
  if [ "${status}" -eq 124 ]; then
    # Timed out: name it and keep going, because a timeout that also ends the run
    # hides every file behind it, which is the defect this loop exists to avoid.
    named=$(failing_tests "${output}" | paste -sd'; ' -)
    failures+=("${test_file}: timed out after ${PER_FILE_TIMEOUT:-300}s${named:+ - ${named}}")
    annotations+=("${test_file}|timed out after ${PER_FILE_TIMEOUT:-300}s|${named}")
  elif [ "${status}" -ne 0 ]; then
    named=$(failing_tests "${output}" | paste -sd'; ' -)
    failures+=("${test_file}: exited ${status}${named:+ - ${named}}")
    annotations+=("${test_file}|exited ${status}|${named}")
  elif grep -Eq '^[[:space:]_=]*(Ran 0 tests?([[:space:]]|$)|no tests ran([[:space:]]|$)|collected 0 items?([[:space:]]|$))' "${output}"; then
    failures+=("${test_file}: reported zero tests")
    annotations+=("${test_file}|reported zero tests|")
  elif [ ! -s "${output}" ]; then
    if printf '%s\n' "${helpers}" | grep -qx "${test_file}"; then
      echo "declared helper module, no output expected: ${test_file}"
    else
      failures+=("${test_file}: produced no output on stdout or stderr; this script did not report its result")
      annotations+=("${test_file}|produced no output|")
    fi
  fi
  rm -f "${output}"
  ran=$((ran + 1))
done

echo "--- ${ran} backend test script(s) ran"
if [ "${#failures[@]}" -gt 0 ]; then
  echo "::error title=Backend scripts::${#failures[@]} backend test script(s) failed"
  # ONE ANNOTATION PER FAILING FILE, NAMING THE TESTS. The step log is not readable to every
  # lane (the jobs logs API answers 403 without an authenticated browser session), so the
  # annotation is the only thing some readers get, and a filename alone cannot tell two breaks
  # in one file apart.
  for a in "${annotations[@]}"; do
    f="${a%%|*}"; rest="${a#*|}"; why="${rest%%|*}"; named="${rest#*|}"
    echo "::error file=backend/${f}::${f} ${why}: ${named:-no test name in its output - read the block for that file in the log}"
  done
  echo "=== ${#failures[@]} FAILED"
  printf '  %s\n' "${failures[@]}"
  if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
    {
      echo "### Backend scripts: ${#failures[@]} failed"
      echo
      printf -- '- %s\n' "${failures[@]}"
    } >> "${GITHUB_STEP_SUMMARY}"
  fi
  exit 1
fi
echo "${ran} backend test scripts ran and reported"
