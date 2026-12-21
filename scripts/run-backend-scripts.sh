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

failures=()
ran=0
for test_file in test_*.py; do
  [ -e "$test_file" ] || continue
  echo "=== ${test_file} ==="
  output=$(mktemp)
  # Both streams: unittest writes its summary to stderr.
  "$py" "${test_file}" >"${output}" 2>&1
  status=$?
  cat "${output}"
  if [ "${status}" -ne 0 ]; then
    failures+=("${test_file}: exited ${status}")
  elif grep -Eq '^[[:space:]_=]*(Ran 0 tests?([[:space:]]|$)|no tests ran([[:space:]]|$)|collected 0 items?([[:space:]]|$))' "${output}"; then
    failures+=("${test_file}: reported zero tests")
  elif [ ! -s "${output}" ]; then
    if printf '%s\n' "${helpers}" | grep -qx "${test_file}"; then
      echo "declared helper module, no output expected: ${test_file}"
    else
      failures+=("${test_file}: produced no output on stdout or stderr; this script did not report its result")
    fi
  fi
  rm -f "${output}"
  ran=$((ran + 1))
done

echo "--- ${ran} backend test script(s) ran"
if [ "${#failures[@]}" -gt 0 ]; then
  echo "::error title=Backend scripts::${#failures[@]} backend test script(s) failed"
  echo "=== ${#failures[@]} FAILED"
  printf '  %s\n' "${failures[@]}"
  exit 1
fi
echo "${ran} backend test scripts ran and reported"
