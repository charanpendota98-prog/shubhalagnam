#!/usr/bin/env bash
# mv-merge-check-selftest.sh - proves the merge gate refuses, not just prints.
#
# mv-merge-check.sh is only worth having if its non-zero exits actually happen. So this
# builds throwaway repositories in a temp directory and asserts each verdict by exit
# code: clean, behind, deletions, both, and the three ways an override can be misused.
# It needs no network, no box and no credentials - only git - which is why it can run in
# the merge gate itself.
#
# The case that matters most is the last one: an override that is taken without a reason
# has to fail, or the override is the defect wearing a new name.
set -u -o pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
CHECK="$HERE/mv-merge-check.sh"
PASS=0
FAIL=0

check() {
  local name="$1" want="$2" got="$3" detail="${4:-}"
  if [ "$want" = "$got" ]; then
    PASS=$((PASS + 1)); echo "  ok: $name"
  else
    FAIL=$((FAIL + 1)); echo "  FAIL: $name (wanted exit $want, got $got) $detail"
  fi
}

T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT

git init -q --bare "$T/origin.git"
git clone -q "$T/origin.git" "$T/w" 2>/dev/null
cd "$T/w"
git config user.email selftest@example.invalid
git config user.name selftest
git config commit.gpgsign false

printf 'a\n' > a.txt; printf 'b\n' > b.txt
git add -A; git commit -qm one
printf 'c\n' > c.txt; git add -A; git commit -qm two
git branch -M main; git push -q origin main

# Cut at main's tip: level with the base and deleting nothing.
git checkout -qb clean
git push -q origin clean

# Cut at the same tip, deleting a file main has: behind 0, deletions 1.
git checkout -q main; git checkout -qb del
git rm -q c.txt; git commit -qm del
git push -q origin del

# Main moves on by editing a file it already had, so nothing new appears that a branch
# could "delete" just by not having it. `clean` is now behind with no deletions, and `del`
# is behind and deleting.
git checkout -q main; printf 'b2\n' >> b.txt; git add -A; git commit -qm three
git push -q origin main; git fetch -q origin

# Cut at the moved tip, deleting a file main has: the pure-deletion case again, at the
# new base, so the override cases are not also behind.
git checkout -qb del2
git rm -q a.txt; git commit -qm del2
git push -q origin del2
git checkout -q main; git fetch -q origin

run() { ( bash "$CHECK" "$@" ) >"$T/out.txt" 2>"$T/err.txt"; echo $?; }

echo "== clean: nothing to refuse =="
check "a head level with main and deleting nothing passes" 0 "$(run clean --no-fetch --base origin/main~1)"
check "a head level with the tip passes" 0 "$(run main --no-fetch)"
grep -q "verdict clean" "$T/out.txt" && check "the clean verdict says so" 0 0 || check "the clean verdict says so" 0 1

echo "== behind =="
rc=$(run clean); check "a head one behind main is refused" 1 "$rc"
grep -q "behind  1" "$T/out.txt" && check "the refusal prints the behind count" 0 0 || check "the refusal prints the behind count" 0 1
grep -q "deletes 0" "$T/out.txt" && check "a behind head deletes nothing here, so the count is 0" 0 0 || check "a behind head deletes nothing here, so the count is 0" 0 1

echo "== deletions =="
rc=$(run del2 --no-fetch --base origin/main~1 2>/dev/null); check "a head that deletes a file main has is refused" 2 "$rc"
grep -q "  - a.txt" "$T/out.txt" && check "the refusal names the deleted file" 0 0 || check "the refusal names the deleted file" 0 1

echo "== both =="
check "a head behind and deleting is refused" 3 "$(run del)"

echo "== override misuse =="
rm -f deploy/host/merge-overrides.log
rc=$(run del2); check "no reason is a refusal" 2 "$rc"
[ -f deploy/host/merge-overrides.log ] && check "a refused override writes no ledger" 0 1 || check "a refused override writes no ledger" 0 0
check "a reason too short to be one is refused" 4 "$(run del2 --reason 'ok')"
check "a reason of spaces is refused" 4 "$(run del2 --reason '                    ')"
[ -f deploy/host/merge-overrides.log ] && check "a short reason writes no ledger" 0 1 || check "a short reason writes no ledger" 0 0
check "an unwritable ledger is refused" 4 "$(run del2 --reason 'this is a long enough reason' --ledger /proc/nope/ledger.log)"

echo "== override recorded =="
rc=$(run del2 --reason 'the deletion is this branch re-cutting the file, verified by diff')
check "a written reason passes" 0 "$rc"
grep -q "OVERRIDE behind=0 deletes=1" deploy/host/merge-overrides.log \
  && check "the ledger records what was overridden" 0 0 || check "the ledger records what was overridden" 0 1
grep -q "deleted: a.txt" deploy/host/merge-overrides.log \
  && check "the ledger names the deleted file" 0 0 || check "the ledger names the deleted file" 0 1
grep -q "re-cutting the file" deploy/host/merge-overrides.log \
  && check "the ledger carries the reason" 0 0 || check "the ledger carries the reason" 0 1
grep -q "head: del2" deploy/host/merge-overrides.log \
  && check "the ledger names the head it overrode" 0 0 || check "the ledger names the head it overrode" 0 1
rc=$(run clean --reason 'behind because the base moved after the last gate, tree identical')
check "an override also covers a behind head" 0 "$rc"

echo "== the run check: a head nothing has tested is not clean =="
# The temp repositories here have no GitHub remote, so the run check cannot be made. It must
# FAIL CLOSED with its own code rather than falling through to "verdict clean" - a check that
# cannot run must never read as a check that passed.
rc=$(run main --no-fetch --require-runs); check "an unverifiable run check refuses" 8 "$rc"
grep -q "verdict clean" "$T/out.txt" && check "an unverifiable run check never says clean" 0 1 || check "an unverifiable run check never says clean" 0 0
grep -q "cannot verify that a gate ran" "$T/out.txt" && check "the refusal says what could not be checked" 0 0 || check "the refusal says what could not be checked" 0 1
rc=$(run main --no-fetch); check "without the flag the clean verdict still passes, and says the runs were not checked" 0 "$rc"
grep -q "gate runs NOT CHECKED" "$T/out.txt" && check "the omission is printed rather than silent" 0 0 || check "the omission is printed rather than silent" 0 1

echo "== every run-check exit code, against fixtures =="
# These three are the ones a live test can only catch by luck: no run at all, a run that is not
# successful, and a run that passed. GITHUB_REPOSITORY and GITHUB_RUNS_URL let the same script read
# a fixture, so each refusal is proved here rather than assumed from reading the branch.
printf '%s' '{"workflow_runs":[{"name":"backend-triage","status":"completed","conclusion":"success","created_at":"2027-01-01T10:00:00Z"}]}' > "$T/runs-none.json"
printf '%s' '{"workflow_runs":[{"name":"quality-gates","id":77,"status":"in_progress","conclusion":null,"created_at":"2027-01-01T10:00:00Z"}]}' > "$T/runs-running.json"
printf '%s' '{"workflow_runs":[{"name":"quality-gates","id":88,"status":"completed","conclusion":"success","created_at":"2027-01-01T10:00:00Z"}]}' > "$T/runs-passed.json"

rc=$(GITHUB_REPOSITORY=o/r GITHUB_TOKEN=x GITHUB_RUNS_URL="file://$T/runs-none.json" bash "$CHECK" main --no-fetch --require-runs >"$T/o1.txt" 2>&1; echo $?)
check "no gate run at all is exit 6" 6 "$rc"
grep -q "no quality-gates run exists" "$T/o1.txt" && check "the refusal says nothing has tested the head" 0 0 || check "the refusal says nothing has tested the head" 0 1

rc=$(GITHUB_REPOSITORY=o/r GITHUB_TOKEN=x GITHUB_RUNS_URL="file://$T/runs-running.json" bash "$CHECK" main --no-fetch --require-runs >"$T/o2.txt" 2>&1; echo $?)
check "a gate that has not concluded is exit 7" 7 "$rc"
grep -q "is in_progress/None" "$T/o2.txt" && check "the refusal names the run and its state" 0 0 || check "the refusal names the run and its state" 0 1

rc=$(GITHUB_REPOSITORY=o/r GITHUB_TOKEN=x GITHUB_RUNS_URL="file://$T/runs-passed.json" bash "$CHECK" main --no-fetch --require-runs >"$T/o3.txt" 2>&1; echo $?)
check "a gate that passed is exit 0" 0 "$rc"
grep -q "gate    run 88 completed/success" "$T/o3.txt" && check "the passing run is named" 0 0 || check "the passing run is named" 0 1

echo
echo "$PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ] || exit 1
