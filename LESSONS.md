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

The same defect, found a second time in a different place: a security fix stopped
sending profile completeness to non-owners, and it broke a test that encoded the
old contract *and* a route guard whose declared field whitelist did not have
`quality` on that route. The guard failed well - it named the route and the two
fields nobody had approved, and said not to silence it by adding them to
`FORBIDDEN_KEYS`. When a payload shape changes, the consumers are the UI, the tests
and the guards, and a green test in one of them proves nothing about the other two.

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
Three of the last twenty merged PRs were in this state; two of them touched
frontend routes.
**Cause.** `ci.yml` gated the three browser jobs on the `qa-final` label for
`pull_request` events. When the label was absent all three jobs were skipped,
including the aggregate `browser-qa`, and GitHub counts a skipped required check as
satisfied. Nothing could apply the label from this environment, so the browser half
could not run on a PR at all.
**Rule.** A skipped gate is a failed gate. The label condition is gone: the browser
jobs run on every pull request and every push, and a label change alone does not
re-run them. `gate-completeness` still runs with no condition of its own and fails
when a covered file changed and the browser half did not run, so an absence stays
visible even if a future change reintroduces a way to skip.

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

### 8. A test that can hang is worse than a test that fails

**Symptom.** Shard 2 of 4 ran 25 minutes, went silent for 15.5, and was cancelled by
the 40-minute job ceiling. The JSON artifact that would have named the running spec
never uploaded, because a cancelled job does not upload.
**Cause.** The last traffic was a request through the Next proxy to a backend that
was not listening (ECONNREFUSED on 127.0.0.1:8000). A request with no timeout
waits, and Playwright's per-test timeout cannot interrupt a wait inside a socket
call that never returns, so nothing failed and nothing named itself. Both specs
pass in 32s and 49s when the backend is up.
**Rule.** Every outbound request in a test carries a short timeout, so a dead
backend fails in seconds and names the spec. A failure names itself; a hang burns
the whole job and names nothing.

### 9. A harness that behaves unlike a person produces defects that do not exist

**Symptom.** A layout harness reported a submit button overlapping the fixed tab
bar: the validation message rendered 51px behind the bar.
**Cause.** Playwright's auto-scroll parked the button at the bottom edge of the
viewport, exactly where the fixed bar sits, so the page was measured in a state a
person never sees. Driven the way a person does it - scroll until the button is on
screen, then back off so it sits mid-viewport - the message landed where the button
was and hit-tested to itself. Two more artifacts of the same kind: a smooth scroll
measured before it settled, and a selector that matched a different button.
**Rule.** Rendering beats assertions, but a render produced by a robot behaving
unlike a person is its own kind of lie. Drive the page the way a person would
before believing a defect it shows you. This is the mirror of entry 8: a check that
cannot fail is not evidence, and a check that fails may be evidence of the harness.

### 10. Aim a break-proof at the function, not at the pattern

**Symptom.** A deliberate break meant to redden one test left it green.
**Cause.** The pattern being broken (`candidates.sort(...)`, five occurrences) was
edited at its first occurrence in the file, which belonged to a different route.
**Rule.** Break the code inside the function the test exercises. A pattern that
appears more than once is not a target; the function name is.

### 11. A negative from a paginated endpoint is not evidence

**Symptom.** A branch that had existed for twenty minutes was reported as missing,
because the branches API was called with `per_page=100`, the repo has more than a
hundred branches, and the filter ran over page one.
**Cause.** The endpoint answered a smaller question than the one asked, and the
empty list looked like an answer. Same shape as a gate that counts files instead of
tests, and a timeout that cannot fire.
**Rule.** A negative from a paginated endpoint is not evidence. Ask for the object
directly, or check that the page you read was the last one.

### 12. A change written against a job that no longer exists

**Symptom.** An open PR added `timeout-minutes: 80` to the browser QA step. It
cannot fire: the job it lives in is capped at 40 minutes, and the job was sharded
into four after that PR's base commit, when the cap was 90.
**Cause.** The patch was written against a workflow that has since been replaced.
It applies, it parses, and it reads as a fix, so nobody sees that it does nothing.
**Rule.** Before believing a workflow change, check it against the current job's
limits, not the limits in the diff's context. A step timeout longer than its job
timeout is dead code with a comment that lies.

### 13. A generated artifact produced from a partial tree

**Symptom.** The route-inventory generator ran on a scratch tree that had `backend/`
and `docs/` but not `frontend/`. It produced a document that said "Frontend: 0 page
routes", was internally consistent, passed its own `--check`, and would have
deleted 115 real route lines.
**Cause.** The artifact was generated from a tree, and the tree was not the repo.
Consistency with the wrong input reads exactly like correctness.
**Rule.** A generated artifact is valid only for the tree it was generated from.
Put the tree identity in the command and in the report, and treat a diff that
removes lines nobody expected to remove as a stop, not a review item.

### 14. A tool answers the question you actually asked it

**Symptom.** Three separate failures in one day: a branch reported missing from a
truncated list, a timeout that cannot fire inside a shorter job, and a route
inventory that counted zero frontend routes because it was handed a tree with no
frontend.
**Cause.** Each tool answered a smaller question than the one the asker had in
mind, and each answer was confident.
**Rule.** Before believing an answer, ask what question the tool was actually
given. A truncated list, a setting inside a shorter deadline, and a count over a
partial tree are the same shape: the answer is true of something smaller than what
you asked about. Entries 11, 12 and 13 are this one three times.

### 15. A fix whose defect can return unnoticed

**Symptom.** #400 removed a duplicate `<meta name="description">` node from the
caste routes and its guard went green. Putting the duplicate back left the guard
green too: it asserted the route's own description was present, and that stayed
true with a second node beside it. The regression was invisible to the whole
suite until a negative proof tried to produce a red leg and could not.
**Cause.** The guard was written against the symptom the fix removed (a wrong
description was being read) and not against the fix itself (there is exactly one
description). A guard that stays green when the defect returns is a guard for a
different defect.
**Rule.** Every fix lands with the assertion that fails when the defect comes back,
and the proof is a red run with the defect restored, not a green run without it.
If you cannot make the guard go red, you have not finished the fix.

### 16. An ETag that is not a fingerprint

**Symptom.** A verifier saw the served chunk set change while the ETag stayed the same
on three no-cache fetches, and raised it as an unauthorised deploy. Nothing had
deployed: the comparison crossed a real cutover, and the ETag is identical across two
different builds.
**Cause.** The ETag was treated as proof of which build was live. It is not derived
from the build, so it cannot answer that question, and an unchanged ETag reads as
"nothing changed" when everything did.
**Rule.** Fingerprint a deploy by something the build owns: `/healthz` returns the
BUILD_ID and the release id. Chunk names, ETags and cache headers are not build
identity, and a probe that uses them will one day report a deploy that never happened.

### 17. The verdict, proven on a real red leg

**Symptom.** For a day the gate could pass while its browser half never ran, and a red
browser aggregate could sit next to a green verdict. Two rules fixed it: the verdict now
requires all seven legs and treats an absent result as missing (#401), and each fix
carries an assertion that fails when its defect returns (#403).
**Cause.** A required check that GitHub counts as satisfied when it is skipped, plus a
diff-based exemption that could excuse a failing leg. Neither is visible in a green run.
**Rule.** The proof of a verdict is a red run, produced by a real defect, with the
verdict naming the leg. Recorded here from the two negative proofs on 15 December:
`##[error]these gate jobs did not pass: browser-visual=failure browser-qa=failure`
for both the reinstated duplicate (shard 1 failing on "exactly one description meta after
the page settles") and the dropped claim (shard 1 failing on the retrying
`toHaveAttribute`). A rule with only local shell cases behind it is not proven.

### 18. An artefact lives where its reader can reach it

**Status: Convention (not CI-enforced).**

**Symptom.** A 91-word worklist was written to /downloads. A sandbox restart cleared it, the todo that pointed at it could not report status, and the work was rebuilt by a fresh scan. The same day, two commits on a pushed branch were missing from origin because the push took the branch at an earlier tip.
**Cause.** /downloads is temporary by design and private to the agent that wrote it, so a path in a handoff is not a pointer the recipient can follow at all. A bundle or a patch there has an expiry date. Only the repo, memory, or a file attached to the message outlives the sender.
**Rule.** Anything another agent or a later session must read goes in the repo, or in memory if it is context rather than code. Send a file as an attachment, which transfers it into the recipient's filesystem, never as a path. For a commit the only durable home is a pushed branch.

### 19. A rule that names a file must be true of that file

**Status: Convention (not CI-enforced).**

**Symptom.** Two rules landed citing files that contradict them: per-test start lines, while the reporter prints only on completion; a tree identity in the generator's report, while the generator has no precondition and reports neither. Each read as done because the entry existed.
**Cause.** The rule was written from the incident, and the file it names was left as it was. A standard that describes the fix is easier to write than the fix.
**Rule.** When a rule names a file, the file changes in the same commit, or the rule is written without the filename. Before citing a file in a standard, open it and quote the line that satisfies the rule. A guard has two messages: one for the defect it exists to catch and one for when it cannot run at all. Each must name its own condition. If the cannot-run message is what appears when the defect fires, the diagnostic has not identified the defect.

### 20. A comment is not evidence of the code beneath it

**Status: Convention (not CI-enforced).**

**Symptom.** A metadata patch's helper carried a comment saying status-only. The code under it did a 404 check and then a payload-shape inference that also called notFound() on a successful but unexpected payload, so a live portal whose payload changed would have been answered 404. Its guard asserted that notFound() was called and never asserted under what condition.
**Cause.** The comment described the author's intent and the guard tested the call rather than its condition. Both read as coverage, one in prose and one in a green test.
**Rule.** Read the lines under a comment before trusting it, and make a guard assert the condition it names, not only the call it makes. A test that pins "notFound was called" says nothing about when.

### 21. Identify a patch by its bytes, not its name

**Status: Convention (not CI-enforced).**

**Symptom.** An applier was handed a patch and held a local copy with the same filename, size and file stats. It compared the local file's sha256 against the hash in the handoff, the two differed, and it refused to open a PR on bytes it could not identify. The refusal was correct, and it was what forced the review that found the real defect in the patch - but the two hashes were different kinds, so the mismatch proved nothing about the file.
**Cause.** The handoff carried the transport's blob hash for the attachment, while the local comparison used a content sha256. Nothing had been regenerated. No human-readable attribute would have shown the difference either way.
**Rule.** Compare like with like - a content sha256 against a content sha256, never against a transport hash or a filename. When a patch is regenerated, put its content hash in the filename. If the bytes cannot be identified, do not apply them and do not open a PR on them. The sender states the content hash in the message; the receiver computes sha256sum on the file it received and compares that. The transport's blob hash identifies the delivery, not the file.

### 22. A clock baseline that still moves

**Status: Convention (not CI-enforced).**

**Symptom.** A download filename test expected `.000` milliseconds but observed `.085` after the click.
**Cause.** `page.clock.install({ time })` sets the clock's starting point but still lets time advance during the test.
**Rule.** Use `setFixedTime` for exact timestamp assertions, or assert only the date/time precision the test needs.

### 23. A red on both sides is an environment claim

**Status: Convention (not CI-enforced).**

**Symptom.** Five test files were reported as "base-red, unchanged" because they failed identically on main and on the branch under review. Four of them pass on both trees. The fifth was a real regression, and the identical failure was hiding it.

**Cause.** The photo face check runs in a subprocess worker that imports opencv. The measuring environment did not have `opencv-python-headless`, so every face-check test returned 503 `FACE_CHECK_UNAVAILABLE` and failed before it reached anything the branch had changed. A failure that repeats on both sides of a comparison reads exactly like a pre-existing one and is not one.

**Rule.** A red that appears on both sides is a statement about the environment until proven otherwise. Before calling a failure pre-existing, ask why a test that passes on main is failing here, and run the file as a script (`python <file>`) as well as under pytest, because the two do not collect the same thing. If the environment cannot be fixed, report the file as NOT MEASURED rather than as red on both sides: not measured is a legitimate answer and it does not mislead, while "red on both sides" does. The mirror is the queue's rule from the same day: a green that appears on both sides is a coverage claim until proven otherwise. Two rules pointing in opposite directions, each catching what the other misses.

### 25. A refusal is the finding

**Status: Convention (not CI-enforced).**

**Symptom.** Every catch that mattered on 2026-12-23 came from a tool refusing, and every one of them was invisible in a green run: a `package.json` hash that would not reproduce, a patch that would not apply, a gate that went red on its own guard, a probe that would not finish, a bundle whose blob did not match the one that had already been sent, a squash whose tree did not equal the gated head's tree.

**Cause.** A refusal looks like an obstacle. The cheap move is always to make it go away - re-derive the hash until it matches, hand-apply the hunk, loosen the assertion, drop the probe, treat the failing file as pre-existing. Each of those produces a green that is about something other than the work.

**What each refusal actually was.** The `package.json` hash that would not reproduce exposed a `test:static` line naming a script that does not exist on either side - a gate that would have failed every future PR. The patch that would not apply exposed two lanes having created `frontend/tests/fixed-element-text-cover.spec.ts` with different contents, where whichever merge won would have deleted the other lane's coverage silently. The gate that reddened on its own guard was the rule doing its job on a branch that had listed every box script but one.

**Rule.** When a tool refuses, treat the refusal as the finding before you treat it as an obstacle: read what it says, check the premise it contradicts, and report the disagreement rather than reconciling it. Its mirror, and the third form of the same rule on the same day: a GREEN that will not reproduce is also a finding, because a green nobody can reproduce is a green about something else.

### 26. A test runner that runs nothing reports success

**Status: Convention (not CI-enforced).**

**Symptom.** `Ran 0 tests ... OK` is a green that is true about the runner and false about the code. A new backend test defined four module-level `test_*` functions and called `unittest.main()`, which collects none of them; run as a script it reported zero tests and exit 0, and the four assertions it contained were never invoked.

**Cause.** The same shape as a guard whose allow-list grew, a checker that read the file the merge had replaced, and a probe that counted its own label as covered text: the instrument was working and the thing it measured was not the thing anyone thought.

**Rule.** Run the suite the way the gate runs it as well as the way you run it, and assert the COUNT, not only that the tests passed. A suite that can report OK while running nothing can also lose a test without anyone noticing - so the file now carries a test that counts the suite's own test methods and fails when one disappears, proved by deleting one: `Ran 4 tests ... FAILED (failures=1)`.

### 27. A created path is a claim on a name

**Status: Convention (not CI-enforced).**

**Symptom.** Two branches created the same path with different content, twice in one day: `docs/telugu-term-decisions.json` (one term on one branch, seven terms and three rules on the other) and `frontend/tests/fixed-element-text-cover.spec.ts` (257 lines from a squash, 571 lines on an unmerged branch). In both cases the loser would have been deleted silently while every check passed, because the surviving checker reads the file it just replaced - a decisions checker that reads the decisions file, a spec that is read by whichever merge won.

**Cause.** A merge orders two claims on one name by landing order, not by content, and nothing in a green run can see what was lost.

**Rule.** Before a branch merges, check every path it CREATES against main and against every other unmerged branch. A created path is a claim on a name, and two claims on one name are a silent deletion waiting for a merge order. The same logic applies to a file two patches both want to EDIT: if two of our own patches must land in a particular order to be correct, say so before applying either, and fold them into one patch rather than leaving a merge-order dependency between them.
