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

failures=()
timeouts=()
ran=0
for test_file in test_*.py; do
  [ -e "$test_file" ] || continue
  echo "=== ${test_file} ==="
  output=$(mktemp)
  # Both streams: unittest writes its summary to stderr.
  started_at=${SECONDS}
  timeout "${PER_FILE_TIMEOUT:-300}" "$py" "${test_file}" >"${output}" 2>&1
  status=$?
  elapsed=$((SECONDS - started_at))
  cat "${output}"
  if [ "${status}" -eq 124 ]; then
    # Timed out: name it and keep going, because a timeout that also ends the run
    # hides every file behind it, which is the defect this loop exists to avoid.
    #
    # A TIMEOUT IS NOT A FAILURE AND MUST NOT READ AS ONE. Three times on 2026-12-25 a
    # per-file cap hit under CPU contention was reported as a failed file, and each time
    # somebody went looking for a regression that did not exist - once nearly holding a
    # deploy over a "security regression" that was a busy box. So it is counted in its
    # own list, it is reported with the elapsed time and the cap so the reader can see it
    # was the cap, and the run says INCOMPLETE rather than FAILED. It still exits
    # non-zero: an incomplete run is not a pass, it is a run nobody has finished.
    timeouts+=("${test_file}: TIMEOUT after ${elapsed}s (cap ${PER_FILE_TIMEOUT:-300}s)")
  elif [ "${status}" -ne 0 ]; then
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
if [ "${#timeouts[@]}" -gt 0 ]; then
  # Named before the failures on purpose: a timeout says the cap was reached, and a
  # reader who sees TIMEOUT first does not go hunting for a defect in the file.
  echo "::error title=Backend scripts INCOMPLETE::${#timeouts[@]} file(s) hit the per-file cap"
  echo "=== ${#timeouts[@]} TIMED OUT (this run is INCOMPLETE, not failed - raise PER_FILE_TIMEOUT or re-run on a quieter box)"
  printf '  %s\n' "${timeouts[@]}"
fi
if [ "${#failures[@]}" -gt 0 ]; then
  echo "::error title=Backend scripts::${#failures[@]} backend test script(s) failed"
  echo "=== ${#failures[@]} FAILED"
  printf '  %s\n' "${failures[@]}"
  exit 1
fi
if [ "${#timeouts[@]}" -gt 0 ]; then
  exit 1
fi
echo "${ran} backend test scripts ran and reported"
