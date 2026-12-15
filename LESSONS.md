# LESSONS

Every agent reads this before starting work, and adds an entry when a check fails
to catch what it was built to catch. One form only: **symptom, cause, rule**.
Short enough that an agent actually reads it.

---

### 1. Twenty-one tests that never ran

**Symptom.** Five files in `backend/` defined pytest-style `test_*` functions. The
gate ran them as `python test_x.py`. They exited 0 and printed nothing. Nobody
noticed for months.
**Cause.** A file with no `if __name__ == "__main__"` runner executes its imports
and its function definitions and nothing else. `python file.py` is not a test
runner; it is a program, and that program did nothing.
**Rule.** A test file must fail loudly when it runs zero tests. Every file the gate
executes asserts its own test count, and the gate fails on a file that reports 0.

### 2. `set(x) <= KEYS` can only fail one way

**Symptom.** A serializer that got stricter (dropped a key) went unnoticed for four
gate runs.
**Cause.** A subset check fails on an extra key and passes on a missing one, so it
proves "no leaks" and says nothing about "nothing lost".
**Rule.** Pin the key set both ways: `assert set(row) == EXPECTED_KEYS`. If a test
means "no extra keys", say so in the assertion and add the reverse check for the
keys the caller depends on.

### 3. An assertion that reads a key the payload no longer has

**Symptom.** wave18 C3 read `tsap_id` from a payload that stopped carrying it. Every
value was `None`, and `None == None` passes.
**Cause.** `.get()` returns `None` for a missing key, so the assertion compares two
absences and is green forever.
**Rule.** Assert the key is present before asserting its value. A test that passes
when its input is missing is worse than one that fails: it reports on nothing.

### 4. A copy pin is a tripwire, not a contract

**Symptom.** Four gate failures in one day were stale pins (HomeGrowth eyebrow,
wave18 C1 and C4, wave40 `tsap_id`, wave9 `TEASER_KEYS`), not regressions. Each one
held a finished release.
**Cause.** Tests that pin exact user-facing strings break whenever the copy is
deliberately improved, so the gate reports the change as a defect.
**Rule.** Pin behaviour, or pin the copy in exactly one place per string. When copy
changes on purpose, the pin changes in the same commit as the copy, and the
reviewer sees both in the diff.

### 5. A shard that stalls with retries 0 and workers 1

**Symptom.** Shard 2 of 4 sat in one step for 22 minutes against a 13.8-minute
budget. The job ceiling killed it at 40 minutes, and GitHub will not serve a
running job's log, so the reason was invisible from outside.
**Cause.** `playwright.config.ts` sets `timeout: 90_000` per test with `retries: 0`
and `workers: 1` (not 30s: 30s is the control-verifier webServer). Fourteen
hung tests at the ceiling is 21 minutes. A single hung test cannot hold the step
that long, so the stall is either many timeouts in a row or a test blocking where
the timeout cannot interrupt it.
**Rule.** A shard reports progress as it goes, so a stall is visible from outside.
Any step that can exceed its budget must emit per-test start and finish lines.

### 6. A missing label skips half the gate and still reads green

**Symptom.** PR #391 merged with the responsive shards, the WCAG job and the
aggregate all skipped, on a branch that changed canonical, metadata and JSON-LD.
Three of the last twenty merged PRs were in this state.
**Cause.** `ci.yml` gates the three browser jobs on the `qa-final` label for
`pull_request` events. When the label is absent all three jobs are skipped,
including the aggregate `browser-qa`, and GitHub counts a skipped required check
as satisfied.
**Rule.** A skipped gate is a failed gate. Any job that can be skipped reports a
visible non-pass, and a required check that did not run must never read as green.
Until the label can be applied in this environment, the browser half runs on a
main push only: a PR can therefore merge red on anything a browser would catch.

### 7. The assertion that could not fail was in a file that never ran

**Symptom.** `backend/test_search_surface_privacy.py` held two `set(row) <= KEYS`
assertions, the exact pattern from entry 2, that could not have caught a missing
key. It was also one of the five files with no runner, so nothing in it had ever
executed. Two failures, each of which hid the other, and the file looked green.
**Cause.** A test is believed because it exists, and a file is believed because it
is in the list. Neither belief was ever checked against an execution count.
**Rule.** Ask both questions of every test at once: does it run, and can it fail.
A file that runs nothing reports nothing, and an assertion that cannot fail
reports nothing either; the first hides the second.
