# Verifying what the site does

Twenty-two entries from 2026-12-19: twenty rules, one measurement protocol and one fact entry, each with the failure that produced it and a status read against main b031189. Every one cost a real night, and the cost was always the same: someone trusted an instrument that was measuring something other than what it claimed. Read this before you report what the site does. Eighteen entries from 2026-12-20 and 2026-12-21 follow the twenty-second, each read against the main and live release it names; every one says whether a test enforces it, and where a test could, names the file it would live in and why it is not there yet.

## The practice

Entries are added daily, each with the date it was learned. Every entry says whether a test makes it fail automatically or whether it rests on attention. A rule nobody runs is a wish, and this file says which is which, so the next reader knows where it is doing work and where it is only hoping. The daily cycle also states, in one line, which of the enforced rules ran and which did not: a rule that is tested on the days someone remembered is not a rule that is tested. The count is not the point; the practice is. And the outcome, from the night this file started: the changes that survive measurement are the ones that were right for their own reasons, and the ones that leave are the ones that were only right in a story. And every status line is dated and names the sha it was read against, so it is the state at that date and not a claim about today: entry 54's first status said one spec was fixed in #832 when the fix had settled one end of a comparison, and the other end failed a gate the next morning. A status is corrected in the same turn it stops being true, with the date of the correction beside it. Two tests decide whether a new rule becomes an entry or an amendment to one: merge when the new entry would not change what a reader does, cross-reference when it would. And the shape of this file is worth saying at the top, because a reader who expects the danger to look like a failure will not recognise it: of the entries to 2026-12-26, 57 are about a signal that was true and insufficient, a green or a pass or a verification or a clean read or a found-nothing that was real and did not establish the claim, while 23 are about a red that was missed or misread. The danger here does not usually look like a failure. It looks like a pass. **Families, 2026-12-26.** An instrument that answered about something it was not looking at: 59, 65, 67, 69, 70, 102, 132. A green whose subject was not the shipped tree: 14, 85, 94, 99, 115, 116, 120, 126. A passing test that does not test the thing: 57, 74, 75, 76, 96, 112, 128. A text-level verification proving less than it claims: 30, 55, 58, 86, 117. A number carried from a description: 32, 42, 53, 77, 113, 114, 124. The remaining 21 of the 57 are singles, and they are the ones to read if the map is not enough.

## 1. What a page says is settled by two instruments only

**Rule.** A claim about what a page says is settled by a cache-busted raw response (unique query parameter, `Cache-Control: no-cache`, redirects followed, bytes counted) or by a rendered session with the release commit or build id identified. A subagent's "I checked the live site" is a claim, not a check.

**Incident.** 2026-12-19: a fetch tool without a cache-buster returned a stale home page carrying an Aadhaar verification line, and four defects were reported from it and relayed as legal risk. The cache-busted raw read of the same URL, 196,006 bytes, contained none of them. The full account is 024.

**Check.** The sentence names the instrument, the cache-buster or the release id, and the byte count.

**Enforced by:** attention only. No test can see which instrument produced a claim; the served-bytes checker verifies copy, not the tool that read it.

**Status, 2026-12-19. MERGED:** not applicable, no change was needed. **LIVE:** the instrument is unchanged in release c09450ad (buildId POvL6UPH1_tY_gaUag1zD), and the fault was reproduced against it today.

## 2. A table that says a route does not consult a guard is not proof it is unprotected

**Rule.** A guard can live in a helper the route calls. A source table that shows no guard in the handler proves the handler does not contain one, and nothing more.

**Incident.** 2026-12-19, as reported by main: of five reported block defects, two were false positives because the check sat in a helper the route called, outside the function that was read. Reported, not read by me.

**Check.** Follow the call graph one level down before calling a route unprotected, and name the helper you read.

**Enforced by:** attention only.

**Status, 2026-12-19. MERGED:** not started. No route-to-guard registry exists. **LIVE:** not applicable.

## 3. Reading a route is not proving it

**Rule.** A read establishes what the code contains. Only a call establishes what the route does: the status, the body, and the state afterwards.

**Incident.** 2026-12-19, as reported by main: routes were classified from reading alone. Reported, not read by me.

**Check.** Every claim about behaviour carries a request and its response, or says plainly that it is a reading.

**Enforced by:** attention only.

**Status, 2026-12-19. MERGED:** not started. **LIVE:** not applicable.

## 4. A test that cannot authenticate has proved nothing, and must not accuse a route of IDOR

**Rule.** When a harness cannot sign in, every 401 and 403 it receives is a fact about the harness. A refusal by a route that was never reached proves nothing about access control.

**Incident.** 2026-12-19, 16:01, the single-process backend job on PR 507: `test_member_endpoint_guards` reported "A stranger reached a member-scoped route. This is an IDOR until proven otherwise" for `/api/referral/{tsap_id}/poster`, and the failure was in how the harness authenticated.

**Check.** Before a security failure is reported, prove the harness reached the route: a known-good credential against a known-open endpoint in the same run, and the session identity printed.

**Enforced by:** attention in part. The harness authenticates today, and no test asserts that it must before it may accuse a route.

**Rechecked 2026-12-19 22:10 against main `73a4df1`, after Main reported this replaced.** I could not find the replacement: the accusation is still the literal headline at `backend/tests/test_member_endpoint_guards.py:205` ("A stranger reached a member-scoped route. This is an IDOR until proven otherwise"), and no branch anywhere in `backend/tests` or `frontend/scripts` says that a broken session makes what follows evidence about nothing. Either the change is still a patch, or it landed somewhere I did not look; until it is visible on main this entry stays attention only, and the claim is recorded here rather than believed.

**Status, 2026-12-19. MERGED:** yes, the harness authenticates in `backend/tests/test_member_endpoint_guards.py` (`login-password` at 109, CSRF header at 122). **LIVE:** yes, that file is in release c09450ad (buildId POvL6UPH1_tY_gaUag1zD).

## 5. A glob that sorts differently from the thing it names is how a stale artefact gets tested

**Rule.** When a glob's order differs from the order the artefact was produced in, the test can exercise a previous artefact while reporting on the current one.

**Incident.** 2026-12-19, as reported by main: a glob that sorted differently from the thing it named caused a stale artefact to be the one tested. I did not read that run myself, so this entry carries the shape and not the detail.

**Check.** Sort explicitly, assert the selected path in the output, and print the sha or mtime of the artefact the run used.

**Enforced by:** attention only.

**Status, 2026-12-19. MERGED:** not started, and the harness in the incident is not identified. **LIVE:** not applicable.

## 6. A retried import answered with an empty module is a silent success

**Rule.** A harness that marks a file visiting and clears the mark only on success answers a retried import with an empty module, so the second attempt passes having tested nothing.

**Incident.** 2026-12-19, as reported by main: a harness that marked a file visiting and cleared the mark only on success answered a retried import with an empty module, so the retry passed having tested nothing. Reported, not read by me.

**Check.** Clear the visiting mark in a `finally`, and assert the imported module's expected exports before asserting anything about behaviour.

**Enforced by:** a test, and here is the file: `frontend/scripts/lib-modules.test.mjs:348`, "a failed load does not leave the path cached as an empty module". The loader lives in that same file (`visiting` at line 20, the early return at 62, the `finally` at 67-70); there is no separate `lib-module-loader.mjs`, and a reader looking for one will not find it. The test fails a load, retries it, and expects the rejection rather than `EMPTY_MODULE`.

**Status, 2026-12-19, read against live release c09450ad. MERGED:** yes, at 38ca1d3 (PR #521), the mark in a `try`/`finally` with a retry test. **LIVE:** no. The live release c09450ad still carries the old code, `visiting.delete(file)` at line 96 with no `try`, so the defect is live until a release is cut after 38ca1d3.

## 7. Pseudonymous is not anonymous

**Rule.** An unsalted hash of a phone number is reversible by brute force: the space of Indian mobile numbers is small enough to enumerate. A hash with no secret is a pseudonym, not an anonymisation, and a log holding one is personal data.

**Incident.** 2026-12-19, 16:25: a rejection log stored `member_ref = sha256("photo-reject:" + digits)[:16]` with `phone_tail`. The fix is an HMAC with a server-side secret that refuses to write when the secret is missing, with no silent unsalted fallback, and a docstring that says pseudonymous rather than anonymous.

**Check.** Every stored identifier of a person names its key, and the code fails closed when the key is absent.

**Enforced by:** attention only, and a test here would test nothing: neither `member_ref` nor `photo-reject` exists in the tree at `73a4df1` (the only near match is `api_member_refunds`, an unrelated route), so there is no write to assert against. The rule is broken in three places that do exist, each an unsalted `sha256` of a normalised phone with no refusal when a secret is absent: `backend/identity_repo.py:470`, `backend/enterprise_sql.py:78` and `backend/enterprise_sql.py:113`. Those are tracked as `todo-01MA7A02ZCKXTK33TZ52FT1620`, "A phone number is not anonymised by an unsalted hash", open. When that work lands, the test is an HMAC plus a refusal without the secret.

**Status, 2026-12-19. MERGED:** no. Neither `member_ref` nor `photo-reject` exists on main, so the reject log has not landed. **LIVE:** no. Do not go looking for the code.

## 8. A number in a todo is a measurement with a date, not a fact

**Rule.** Counts written into a todo, a summary or a plan carry the day they were taken and the command that took them. Re-read before quoting.

**Incident.** 2026-12-19, as reported by main: a number carried in a todo was quoted as a current fact and disagreed with the tree. Reported, not read by me.

**Check.** Quote the number with its date and its command, or re-run it.

**Enforced by:** attention only.

**Status, 2026-12-19. MERGED:** not started. **LIVE:** not applicable.

## 9. Coverage counts byte ranges, not application code

**Rule.** A coverage percentage includes everything the instrument instruments. State the caveat wherever the number is quoted, in the same sentence.

**Incident.** 2026-12-19, as reported by main: a coverage figure counted byte ranges and was quoted as if it described application code. Reported, not read by me.

**Check.** Name what the denominator contains, or do not quote the number.

**Enforced by:** attention only.

**Status, 2026-12-19. MERGED:** not started. **LIVE:** not applicable.

## 10. A green job's colour is not a result

**Rule.** Report the failure names, the counts and the job that produced them. "Green" hides which job ran what, and one job's green says nothing about another's.

**Incident.** 2026-12-19, 16:01: the single-process backend job was red on failures the per-file jobs passed, so the same tree was green and red at once depending on which job was read.

**Check.** Every gate report names the job, its conclusion, and the failing test names if any.

**Enforced by:** the gate in part. `gate-completeness` and the named steps make each job's result visible, and nothing makes a report read them.

**Status, 2026-12-19. MERGED:** the gate names its jobs in `ci.yml`, and that file is in release c09450ad (buildId POvL6UPH1_tY_gaUag1zD). **LIVE:** not a deployment; CI runs from the branch under test, so there is no release to point at.

## 11. Two instruments measuring different pages is not a contradiction

**Rule.** Before calling two results contradictory, establish that they measured the same thing: the same URL, the same width, the same locale, the same build, the same time.

**Incident.** 2026-12-19, as reported by main: two instruments were called contradictory when they had measured different pages. Reported, not read by me.

**Check.** Each result carries its URL, width, locale and build id. Different subjects are a distinction, not a conflict.

**Merged, 2026-12-24, from main's seventh lesson of the day.** A lane reported "247 passed in both branch runs" and it was read as main's number, which made four more tests appear to have passed than were listed, and the harness was reported to the owner as defective. It was not: the counts were 243 listed and 241 passed on main's tree, 249 and 247 on the branch, both subtracting to the same two skips. Two numbers about two trees read as one contradiction is this entry's rule, with the subject being a tree rather than a page, so it is merged here rather than given a near-duplicate. The check that settles it is the per-file report rather than a summary line: `scripts/run-backend-scripts.sh` prints a `=== <file> ===` block per script and a final count of scripts that ran, so a count can be attributed to the tree that produced it.

**Enforced by:** attention only, plus one assertion that is available and unwritten: the harness's run count could be required to equal the number of per-file blocks it printed, which makes the summary a derived number rather than a typed one. `scripts/run-backend-scripts.test.mjs` asserts that both planted failures are named and that `2 FAILED` is printed, and does not assert that count against the blocks.

**Status, 2026-12-19. MERGED:** not started. **LIVE:** not applicable.

## 12. A summary of a result is not the result

**Rule.** A paraphrase of a test run, a log or a report loses the qualifiers that decide whether it holds. Quote the line, or say it is a summary.

**Incident.** 2026-12-19, as reported by main: a summary of a result travelled as the result and lost the qualifier that decided whether it held. Reported, not read by me.

**Check.** The report quotes the line it relies on, with the file and line number or the run id.

**Enforced by:** attention only.

**Status, 2026-12-19. MERGED:** not started. **LIVE:** not applicable.

## 13. A local 0.0000 and a throttled 0.93 are a main-thread finding, not a CSS finding

**Rule.** When the same code measures a perfect score locally and a failing one under throttling, the difference is the main thread, not the stylesheet. Fixing CSS cannot move it.

**Incident.** 2026-12-19, as reported by main: the same code measured 0.0000 locally and 0.93 under throttling, and the first diagnosis was a CSS finding. Reported, not read by me.

**Check.** Re-measure under the conditions the score is meant to represent before choosing a fix, and name the condition in the finding.

**Enforced by:** attention only.

**Status, 2026-12-19. UNVERIFIED.** I did not find the harness that produced 0.0000 and 0.93 in the tree, so whether it now measures under throttling is unknown. Neither MERGED nor LIVE can be claimed, and settling it would take a run id.

## 14. A green nobody can date is worse than no green

**Rule.** Every pass is dated to the head it was scanned on. A green with no head behind it cannot be told from a green on a tree that no longer exists.

**Incident.** 2026-12-19, as reported by main: passes were quoted without the head they belonged to. Reported, not read by me.

**Check.** Every pass carries the commit sha or build id it was measured on, in the same sentence.

**Enforced by:** a test. `scripts/gate-record.test.mjs` runs in the Gate record job at `ci.yml:720-774`, and `gate-record.mjs` refuses to emit a record when completeness did not pass.

**Status, 2026-12-19. MERGED:** yes, `scripts/gate-record.mjs` records the tree rather than the sha. **LIVE:** yes, that file is in release c09450ad (buildId POvL6UPH1_tY_gaUag1zD). The reporting half of the entry still stands for passes taken outside the gate.

## 15. The artefact of a failed run can contain a defect the run was not looking for

**Rule.** A failed run's snapshots, DOM dumps and accessibility trees are evidence about the page, not only about the failure. Read them before discarding the run.

**Incident.** 2026-12-19, as reported by main: a pending member's "visible in search" badge was found in the accessibility snapshot of a test that failed for an unrelated harness reason. Reported, not read by me.

**Check.** When a run fails, list what artefacts it produced and read the ones that describe the page, not only the assertion that failed.

**Enforced by:** attention only.

**Status, 2026-12-19. MERGED:** not started. **LIVE:** not applicable.

## 16. A success signal that does not mean success

**Rule.** After any operation that reports success, assert the outcome by counting the thing that should have changed, not by reading the exit status of the tool that changed it. For a patch that adds files, list the files. For a `package.json` edit, count the references. For a gate, name the tests that ran. For a build, check that the artefact answered rather than that the marker was written.

**The corollary, which is the sharper half.** An exit code is a claim by the tool about itself, and a marker is a claim by the script about itself. Neither is evidence. Evidence is the thing you wanted changed, observed afterwards.

**Incidents, 2026-12-19.** Six in one day, every one invisible in the log it wrote:
- `build-release.sh` wrote `BUILD_EXIT_OK` unconditionally after both npm steps. It sets `-u` but not `-e` and checks neither status, so a failed build logged success.
- A backup cut at twelve points from 0.2 to 90 per cent restored into a database that opened, passed `integrity_check`, returned all twenty members, and had lost up to thirty-nine of thirty-nine photographs, with nothing saying so.
- The frontend test harness marks a file visiting and clears the mark only on success, so a retried import answered with an empty module: a silent success where an error belonged.
- `npm audit || true` could not fail while its step name implied it might. Fixed on main today: the step is now "Dependency advisories at high or above fail this job", and the workflow comment at `ci.yml:667-671` names the old suffix as the reason it was wrong.
- Guards that print "N passed, 0 failed" and exit 1 only when failures exceed zero, so zero tests counts as a pass. Three are still in the tree at `81f5115`: `frontend/scripts/community-catalog.test.mjs:143`, `community-hub.test.mjs:243`, `compare-insights.test.mjs:163`.
- `git apply -3` applied one file, failed to create two new spec files, left `package.json` untouched, and returned success. The tree looked applied and the parity check still printed the old count. It was caught only because the agent counted the spec references instead of reading the exit code.

**Check.** Name the count you will take before you take it, then take it: files added, references in `package.json`, tests that ran, the artefact that answered. A success with no count behind it is a claim.

**A fact and its most interesting explanation.** A file absent at a release sha has a cheap explanation and an expensive one. The cheap one is that it did not exist yet: `deploy/build/build-release.sh` entered the repository at 9fcb3041, 2026-12-19T10:47Z, and the release 81f51156 is dated 08:58Z, two hours earlier. The expensive one was that a release tree is a subset of the repository, and it was believed for three messages. When two explanations fit, test the one a single command settles.

**Enforced by:** code in part, a test in none. `deploy/build/build-release.sh` checks its own two steps and exits before writing the marker; the `npm audit` step fails the job; the three zero-test guards are enforced by nothing.

**Status, 2026-12-19, read against live release c09450ad. MERGED / LIVE, item by item.** The build marker is MERGED and LIVE: a tree read at c09450ad finds `deploy/build/build-release.sh` present and carrying the fix, `CI_RC=${PIPESTATUS[0]}` at line 69 and `BUILD_FAILED` before the marker at 71 and 93. When this line was first written it was MERGED AND NOT LIVE, against the previous release 81f51156, because the file entered the repository two hours after that release was cut; the first version rested on an HTTP 404 rather than a tree read, and the tree read is the instrument that settles it. The `npm audit` step is MERGED and LIVE: `ci.yml:666-673` in c09450ad reads "Dependency advisories at high or above fail this job". The three zero-test guards are NOT STARTED: `community-catalog.test.mjs:143`, `community-hub.test.mjs:243`, `compare-insights.test.mjs:163`. The backup restore path is not in this repository, so it is unverified rather than either.

## 17. A failure signal that does not mean failure

**Rule.** "The merged tree equals the PR head tree" is a valid assertion only when nothing landed between the PR being cut and the merge. A squash onto a moved base cannot have the PR's tree, so the check fails on a merge that is entirely correct, and the failure looks exactly like a bad merge. The assertion that needs to be true is narrower: the FILES the PR changed are identical between the PR head and the merge commit.

**Why it sits beside the others.** Entries 1 to 16 are success signals that do not mean success. This one is a failure signal that does not mean failure, and it costs the same, because it sends the next person to re-check a merge that was fine and it teaches them to distrust an assertion that is genuinely useful when it is stated correctly.

**The general form.** An assertion is worth having only if you can say what it looks like when it is wrong and what it looks like when it is right but the world moved. Most of the entries above pass the first half and fail the second.

**Incident.** 2026-12-19: found by the deploy queue agent in its own reporting habit, not by a reader. It is recorded here as the agent's own catch, which is the version of this that is worth anything.

**The other direction, from the same night.** An assertion can also be right and still mislead when its subject moved. "The files this PR changed are identical between the head and the merge" was true and useful; "the tree matches" was false and harmless; "the fix is on main" was true and would have led a reader to believe the site was fixed, when the live release contained none of it. The test is not whether the sentence is accurate. It is whether a careful reader would act correctly on it.

**Check.** Compare per file: `git diff --name-only <base>..<pr-head>` gives the set, each file's blob is compared between the PR head and the merge commit, and the report prints the base the merge landed on. A whole-tree comparison is valid only when that base is the merge's first parent.

**Enforced by:** attention only. Nothing asserts per-file equality between a PR head and a merge.

**Rechecked 2026-12-19 22:10 against main `73a4df1`, after Main reported `scripts/merge-blob-check.mjs` proven both ways and wired into the Gate record job.** That file does not exist in the tree at that commit, and the `gate-record` job in `.github/workflows/ci.yml` runs `scripts/gate-record.test.mjs` and nothing named blob. So the assertion this entry asks for is still unbuilt on main, and the entry stays attention only until the script is there to point at.

**Status, 2026-12-19. MERGED:** not started, nothing asserts per-file equality. **LIVE:** not applicable. `scripts/gate-record.mjs` compares trees, which is right for the gate-record question and wrong for a merge onto a moved base.

## 18. A fetch tool with no response headers cannot establish what a live page says

**Rule.** A claim about what a page says needs an instrument that can prove it spoke to the site: a response header, a build id, or a timestamp inside the content. A fetch tool that returns only text is a text extractor, and its output may be a cache entry of unknown age. When two instruments disagree about a live page, the one that cannot show a header is the one that has to prove itself, not the one that has to be disproved.

**Why.** 2026-12-19, 18:08. A compliance agent fetched `manavivaha.in` and reported strings that a release live since 15:55 had already removed: a "100% OTP & ఆధార్ ధృవీకరణ" claim, a ₹29 price that does not exist, and a fifteen-day grievance clock. Its quotes were real and its evidence was good. Its capture was of a build from weeks earlier.

**What settled it, in order.** First, two readers fifteen minutes apart disagreed about the same URL, which is not a contradiction to resolve by preference but a signal that one of them is not reading the site. Second, the box was cleared by measurement: all six upstream ports queried directly, bypassing Caddy, each a different buildId, none serving the content, which ruled out a half-flip and a stale upstream. Third, the claimant was asked for its response headers and had none: its stored capture carries five fields, domain, published_date, text, title and url, and no header field at all. Fourth, the fingerprint closed it: its `/en/terms` printed "Last updated: 17 Nov 2026" while the live one prints 19 Dec 2026, so the capture predates the release entirely.

**What made it cheap rather than a wasted hour.** The claimant produced its URLs, timestamps and verbatim strings when asked, withdrew four rows on its own evidence, and named its own failure: it knew a deploy was in flight and read across it. A claim that can be tested is cheap. A claim that can only be believed goes to the owner as a live defect.

**Check.** Every claim about live content names the instrument and something only the origin can supply: a response header, a build id, or a date inside the page. If the instrument cannot produce one, the claim is unverified.

**The same shape, one layer down: a selector that matched nothing.** A browser harness clicked zero elements three times, read the absence of errors as an ambiguous result, and reported "Not Tested - could not trigger a submit". It was selecting `button[type="submit"]`, and the register page has no `<form>` element at all: the submit control is a plain `<button>` with an `onClick`. A selector matching nothing was indistinguishable, to the harness, from a page that does nothing. The rule: a harness that selects nothing must fail, not pass and not abstain, and before any interaction it asserts the selector matched exactly the number of elements expected. This is worse than a red result, because nobody looks at an abstention. What it cost: the corrected measurement showed the error work in #478 fully working, eleven `aria-invalid` controls, a `role=alert` summary in Telugu, four `reg-error` elements, and the page scrolled to bring the summary into view. A harness bug had been hiding a working feature and would have sent someone to rebuild it.

**And a capture can photograph the wrong element.** A screenshot was taken of a section heading at 390 and every capture landed on the fixed bottom navigation instead, because the heading sits in the band that nav covers; hiding the nav by selector did not catch it either. A capture showing the wrong element is indistinguishable from a page rendering the wrong thing, which is how a rendering bug gets invented out of a capture bug. Before believing a capture, confirm the subject is in it: its bounding box inside the viewport and not covered. Pointing a camera at a selector does not photograph that selector.

**Enforced by:** attention only. No tool can check which instrument produced a claim, which is why this one is a habit rather than a gate.

**Status, 2026-12-19. MERGED:** not applicable, no code change was involved. **LIVE:** the tool is unchanged, and the page was read today: `/en/terms` on the release live at the time of reading, 81f51156, printed "Last updated: 19 Dec 2026", and a cache-busted raw read of it contains zero occurrences of "100% OTP", "₹29", "ఆధార్", "fifteen" and "15 days". Entry 1 and 024 carry the same rule for this project's own tools.

## 19. A plausible identifier you produced from memory is not an identifier

**Rule.** Never expand, complete, reconstruct or fill in an identifier, and never specify a mechanism from memory either. Resolve it with a command that reads it from the source, `git rev-parse`, the API, the tool result, and paste that. If it cannot be resolved, the thing it names cannot be verified, and that belongs in the report as a plain sentence rather than as a number that looks authoritative.

**What happened, twice in one evening, in two lanes.** The deploy agent went to start a build and typed the release sha as `38ca1d3128e9d4e5c4b0a4a9a9e1e8b6f3d3c9a1`, a full forty-character sha it had invented because it only held the eight-character short form. It caught itself before running the command and fetched `git rev-parse origin/main`, which gave `38ca1d319a7ebc46aae8daf73d28605c584d4504`. Separately, the merge queue received a patch whose stated base `91310a80` does not exist on origin at all: not as a branch, not under `refs/pull/*`, and a fetch of it fails. I checked both against the API while writing this: the real sha answers 200, the invented one 422, the absent base 422.

**The same shape one step up: a mechanism.** Late on 2026-12-19 a specification was written from memory of how the neighbouring routes behaved, and it named a "stand-down" that does not exist anywhere in the tree. Nothing was wrong with the intention; the mechanism was simply recalled rather than read, which is the invented sha in a longer sentence. It was caught because the queue that received it checked before implementing rather than after, which is the whole difference between this incident and the ones above: the same error, met by a habit instead of by luck. A plausible mechanism is not a mechanism, and the sentence that carries it sounds exactly as confident as a true one. When you specify behaviour, name the file and line that behaves that way, or say you have not read it.

**Why no check catches it.** Both look exactly like a correct identifier. A short sha expanded to forty characters is indistinguishable from a real one until something tries to resolve it, and by then the command may already have run. A build fails loudly; a merge or a delete does not.

**What a person does instead, and the second half that makes it a procedure.** When a patch arrives with a base that does not exist, say so, and say what you did instead. The queue did exactly that, and its report is usable because of it. A tree comparison against an absent base is a green that means nothing, which is the same defect class as every other entry here: a result that describes something other than the thing being shipped.

**Check.** Every identifier in a report came from a command in that report. A sha, a build id or a run id that was typed rather than pasted is a claim about memory.

**Enforced by:** attention only, and the automatic defence arrives too late: a command consuming an unresolvable identifier fails, which is loud for a build and silent for a merge, a delete or a written marker.

**Status, 2026-12-19. MERGED:** not applicable, no code change. **LIVE:** not applicable. All three incidents were caught before anything was built on them, and both shas were re-checked against the API today: `38ca1d319a7ebc46aae8daf73d28605c584d4504` resolves, `38ca1d3128e9d4e5c4b0a4a9a9e1e8b6f3d3c9a1` and `91310a80` do not.

## Measuring a change on a shared box

An instrument's output is not a result until you know what the instrument can resolve. On a box that runs other things, a single run measures the box as much as the change.

1. **Same tree, one variable.** Build A and B from the same commit, with B differing only in the thing being measured. Never compare a build to the live site, because that measures the network.
2. **Both served at once, alternating.** Two ports, A then B then A then B, five rounds each. Sequential runs on a shared box measure whatever else was running at the time.
3. **Report the median of the rounds, with the spread shown.** Never the best run and never the first. Give the per-round values so a reader can see whether the difference is bigger than the noise.
4. **Attribute, do not just time it.** Take the platform's own counters before and after the window so style, layout and script are separated. A frame number without attribution cannot tell a compositor problem from a layout one.
5. **Treat any difference smaller than the spread as zero.** This is the rule that would have saved three of us today.

**Why it earns its place, from three lanes on one night.** An LCP "improvement" of 244ms became 3,544ms on a second measurement, so the honest claim was no regression inside the noise. A scroll p95 of 50ms against 33ms collapsed to a 0.1ms median difference under the interleaved protocol, and the agent that published it withdrew it. A skeleton change whose before and after differed by one frame per three seconds, while the run-to-run spread inside a single configuration was 43 to 92 frames. Three subjects, one mistake: a single run on a box that drifts, reported as a result. The protocol is cheap and it would have caught all three.

**What the protocol produced on its first night.** Four instances of one shape: two numbers published and then withdrawn by the agent that published them, one change cancelled because its evidence turned out to be noise, one dropped because it could not be seen, and a harness built that computes its own verdict and refuses to call a difference smaller than the spread a result. Two shipped, two did not, and the fleet is better for the two that did not.

**Enforced by:** attention only. No harness here runs alternating rounds; a benchmark script that interleaves A and B and prints the median with the spread would move this from a practice to a check, and it does not exist.

**Status, 2026-12-19. MERGED:** not applicable, no code change. **LIVE:** not applicable. The protocol is a way of measuring, not a thing that ships.

## 20. What the box builds on is not declared anywhere

This is a fact entry, not a defect. It records what is true today and what would make it false.

**The fact.** The repository declares no `engines` field, at the root or in `frontend/package.json`. CI pins node 22 in four places (`ci.yml:197`, `254`, `426`, `500`). Main reports that the production box builds on v20.20.2. The app's framework, `next` 16.4.6, requires `>=20.9.0`, which v20.20.2 satisfies. The `EBADENGINE` warning that appears on installs comes from `@axe-core/playwright`, a test-only dependency asking for `>=22.12.0`; it does not describe what the app requires.

**Why it matters anyway.** Two toolchains, neither declared: CI proves the tree on 22, production builds the artefact on 20, and nothing in the repository says which one the artefact is entitled to. A test dependency can warn on every install while the runtime is fine, which teaches everyone to ignore the one warning that would matter if it ever moved.

**What would make it a check.** An `engines` field plus `engine-strict` in `.npmrc`, so an unsupported node fails the install instead of warning. Then the box's version becomes a build-time fact rather than a habit.

**Enforced by:** the `EBADENGINE` warning on every install, which nobody reads. No `engines` field exists, and no `engine-strict`.

**Status, 2026-12-19, read against live release c09450ad. MERGED:** nothing; there is no `engines` field at 38ca1d3. **LIVE:** the box builds on v20.20.2 as reported by main, which is not visible from here. I found nothing that has failed because of it. It retires when the artefact build lands on a pinned toolchain, or when an `engines` field makes a mismatch fail the install instead of warning.

## 21. A rect at a moment is not a box at rest

**Rule.** A geometry read at one instant is not the box at rest, and an intrinsic ratio is not the rendered box. Measure after the thing has settled, and measure the box the browser lays out rather than the ratio the file declares.

**Why.** Two numbers misled two capable lanes on the same night, and both were correct readings of the wrong instant. A LayoutShift entry reported `currentRect` height 787 for the hero image: that is the box at the shift. After settling, the same container is 1,259 tall, so a reservation built to 787 would have shifted from 145 to 787 and then again to 1,259. The image files reported intrinsic ratios of 0.80 and 2.334: those are the ratios at the file. The rendered boxes are 0.331 and 1.313, because the element is `object-fit: cover` and larger than its container. Each number was measured honestly, quoted correctly, and would have shipped a change that moved the metric without removing the cause.

**And a smaller shift is not a fix.** A change that takes CLS from 0.221 to 0.111 has fixed nothing if the cause survives; it has made the defect harder to find. The proof of a layout fix is that the thing no longer moves, not that it moves less.

**The counterpart habit, which is the useful half.** When two agents measure the same geometry independently and agree to three digits, the geometry is settled and the argument moves to what to do about it. That convergence happened because both were asked for numbers rather than conclusions, and it is the argument for two instruments on the same subject rather than one careful one.

**Enforced by:** attention only. A harness could assert that the post-settle rect equals the reserved height, and that the rendered box matches the reservation at 390 and 1280; none does.

**Status, 2026-12-19, read against live release c09450ad. MERGED:** nothing; these are measurement errors, not code. **LIVE:** the hero reservation and the image boxes are as the release lays them out, and both numbers above were read from that release tonight. It retires when the reservation is asserted against the settled box in a test.

## 22. A change can be right in itself and wrong about the contract around it

**Rule.** When a guard fails a change you believe is correct, read the contract the guard is enforcing before you touch the change. Adjusting the change until the guard goes quiet is how a correct fix becomes a wrong one, and the guard is usually the only thing in the building that knows the contract.

**Two cases, one evening, 2026-12-19.** A patch added an `h1` to the signed-out `/me` branch. The heading was right for that page and it was the second `h1` on the route, so `frontend/scripts/route-frame.test.mjs` failed it. The fix was neither to drop the heading nor to invent an exemption: the test already carries the contract, an `EXCLUSIVE_STATE` map of the four files that keep a literal `<h1` beside `SceneStage` because that branch cannot be on screen at the same time as the stage, each with its reason written next to it, and an assertion that fails when an entry stops being true. Read the map, and the change either belongs in it with a reason or does not belong at all. Separately, a patch added a test file. The test was correct. It was never added to the `test:static` chain in `frontend/package.json`, so no script ran it, and the PR was green because nothing executed the thing it claimed to add.

**The second habit, which is the only way to know a test runs.** Break the thing the test tests, and watch it fail. A test that has never failed has not been shown to run; a test nobody wired is a green with no evidence behind it. Both cases are one defect: the change was validated against itself rather than against the system that receives it.

**Check.** For any new test, the report names the script in `test:static` that runs it and the failure it produced when the subject was broken. For any change a guard rejected, the report quotes the contract that rejected it.

**Enforced by:** the guards themselves, which is why this entry exists: `route-frame.test.mjs` fails a second `h1` and fails a stale exemption, and `test:static` runs the chain. The second gap, that nothing checked a new test file was added to a chain, is closed on main: `frontend/scripts/gate-parity.mjs` walks every test-like file under `scripts/` and every `deploy/**/*.sh`, follows `npm run` keys transitively from the gate roots (`lint`, `test:static`, `test:security`, `test:visual`, `test:axe`, `check:links`, `gate:parity`), and fails a file no gate reaches: "no gate executes it - not a reachable package.json script, not a gate run block, not an executed guard" (line 325). It refused PR 621 tonight for `deploy/host/mv-capture-routes.sh`, which is the check working.

**Correction, 2026-12-21 00:15.** The 2026-12-19 note here said the file was `scripts/gate-parity.mjs` and still a patch. Both halves were wrong: the path is `frontend/scripts/gate-parity.mjs`, and it is on main at `1ace23a`, not in flight. The mistake was mine and it was the entry's own subject: a recheck that grepped the tree for `^scripts/` and never looked in `frontend/scripts/`, then reported an absence. A recheck that reports a file missing is a claim about the search, not about the repository, unless the search covered the repository (021 §3).

**Status, 2026-12-19, read against live release c09450ad. MERGED:** `route-frame.test.mjs` with `EXCLUSIVE_STATE` and its stale-entry assertion, and the `test:static` chain, are on main at b031189. **LIVE:** not a deployment; the guards run from the branch under test, so there is no release to point at. The retirement condition it stated, a test that asserts every guard file is reachable from a gate, is now met by `frontend/scripts/gate-parity.mjs`; what remains is the first half of the entry, reading the contract a guard enforces, which is still attention.

## 23. A release's contents are a diff of two shas

**Rule.** What a release contains is `git diff --name-only <previous-release>..<release>`, counted by path. It is never the headline of the commit at the tip, and never a memory of what the release was for. "This release has no frontend change" is a claim about a diff and costs one command.

**Incident.** 2026-12-20, as reported by main: the owner was told release `5fdf42c7` carried no frontend change. The tip commit is a CI diagnostics change (`db4b3868`, "a reproducibility failure names the differing keys instead of the file"), which describes none of the release. The diff settles it: `7c06d466...5fdf42c7` is 30 commits and 64 files, 48 of them under `frontend/`. Corrected within minutes.

**Check.** Every sentence about a release's contents names the two shas and the count, or quotes the diff. A commit message describes one commit, and the tip is one of thirty.

**Enforced by:** attention only. No release note is generated from the diff, so nothing can compare a note to it. `scripts/gate-record.mjs` records the tree a gate ran on and says nothing about what a release contains.

**Status, 2026-12-20, read against main `1ace23a` and live release `5fdf42c7`. MERGED:** not applicable, no code change. **LIVE:** `5fdf42c7` is the release the false sentence described (`/healthz`, buildId `5fdf42c7eb453064b333c92e91ca134a1e1b24ef`), and the diff above was read against it today.

## 24. "Rollback is ready" names a release that is on the box now, and the time it takes to serve

**Rule.** A rollback claim has two parts and neither implies the other: the artefact exists on the box at the moment of the claim, a release directory with a `server.js` and a `.next/BUILD_ID`, and the measured time from starting it to the public path answering with its buildId. A commit that exists in git is not a release that is on the box; a release that is on the box and has never been served is a build, not a rollback.

**Incident.** 2026-12-20, as reported by main: rollback was reported ready when `7c06d466` was not resident on the box. "Ready" meant startable from a cold build, which is minutes of work nobody had counted, and the distinction the owner would care about is minutes. `7c06d466` exists in git, which is the half that had been checked.

**Check.** Name the release directory, the buildId inside it, and the seconds from `pm2 start` to `/healthz` answering with that buildId on the public path. If it has not been timed, write "not timed", not "ready".

**Enforced by:** `deploy/host/rollback-frontend.sh`, in part. It refuses when the release directory, its `server.js` or its `.next/BUILD_ID` is missing, and it does not touch Caddy until the rollback colour answers with the expected buildId and a backend-reading route returns 200, restoring the Caddyfile if the public check then fails. That enforces the "exists now" half at the moment a rollback is attempted, which is later than the claim. Nothing lists which releases are resident on the box, and nothing measures the time.

**Status, 2026-12-20, read against main `1ace23a`. MERGED:** the refusals are on main in `deploy/host/rollback-frontend.sh`. **LIVE:** not applicable; the script runs from the box, not from a release. It retires when a preflight lists the resident releases and times one serve, so "ready" becomes a number a report can quote.

## 25. A defect is sized by every path that validates, not by the one you read

**Rule.** The size of a "this blocks people who should not be blocked" defect is the intersection of what every validating path requires. Read all of them before writing the sentence that says who is blocked. When two paths require the same field, the second error is stacked on the first, not a new block.

**Incident.** 2026-12-20, as reported by main: a report said photo consent blocked members with no photo. The photo itself was required in both paths, so a member with no photo was stopped by the photo error either way. The consent defect was real and smaller: a member who had attached nothing was asked to confirm permission for it, and got a second error on top of the one that mattered. PR 620's own comment now states the corrected rule, "The photo consent is required for a photo that exists, not for one that does not", and its browser case proves the consent becomes invalid only once a photo is attached.

**Check.** For any "X blocks Y" claim, name each path that validates, what each requires, and which requirement the user meets first.

**Enforced by:** the browser case in `frontend/tests/register-error-announcement.spec.ts`, added by PR 620 and open tonight, enforces the corrected behaviour rather than the sizing rule. Nothing checks that a report named every path.

**Status, 2026-12-20, read against main `1ace23a`. MERGED:** no; the case is in PR 620, open. **LIVE:** no; the release serving tonight, `5fdf42c7`, predates it.

## 26. When a field's required-ness changes, every assertion that counts by required-ness changes meaning

**Rule.** A field cannot be `aria-invalid` unless it is required, so an assertion that counts invalid fields is an assertion about required fields. Changing one field's required-ness moves its expected number. Before ruling that a spec need not change because the element is still in the DOM, ask what each assertion counts and selects, not whether the element exists.

**Incident.** 2026-12-20, as reported by main: main told the owner that keeping the field in the DOM meant the spec need not change. The count of invalid fields had to move from eleven to ten, because the photo consent became required only when a photo is attached, and the lane that had read the spec stopped the ruling. On main the assertion is `expect(wiring.count).toBeGreaterThanOrEqual(11)` under the comment "Eleven validated fields or more" (`frontend/tests/register-error-announcement.spec.ts:53-54`). PR 620 replaces both with ten and the reason beside them, and adds the case that proves the consent becomes invalid when a photo exists.

**Check.** For every assertion that counts or selects by required-ness, name the attribute it counts and re-derive the number from the page after the change. A floor is still a number that can become unsatisfiable: ten invalid fields can never satisfy a floor of eleven.

**Enforced by:** the spec itself, once PR 620 lands. The lowered count and the photo-attached case fail together if required-ness and the expectation drift apart. Nothing checks the general rule, and a floor lowered without the case would pass while measuring less.

**Status, 2026-12-20, read against main `1ace23a`. MERGED:** no; main still asserts eleven. **LIVE:** not applicable, a test. It retires when the count is derived from the page's own required attributes rather than a literal, so required-ness and the expectation cannot disagree.

## 27. Read what a spec selects, not what its variable or its comment is called

**Rule.** An assertion is defined by its selector. A variable called `count` and a comment that says "validated fields" describe an intention; `[aria-invalid="true"]` describes what was measured. Reason from the selector, quote the selector, and name the assertion after what it selects.

**Incident.** 2026-12-20, same spec, same night: the comment reads "Eleven validated fields or more, all wired", while `wiring.count` is `rows.length` built from `[aria-invalid="true"]` elements at line 35. The assertion was reasoned about as a count of fields with descriptions, which is why a change to required-ness looked unrelated to it. It is a count of invalid fields, each of which must then carry a resolving, distinct, after-ordered description.

**Check.** Every count in a report names its selector; every test name and comment says what is selected, not what the selector stands for.

**Enforced by:** attention only. Nothing lints a comment against its selector. The nearest guard is the assertion's own unresolved-description check, which is what makes the count load-bearing.

**Status, 2026-12-20. MERGED:** not applicable, a reading rule. **LIVE:** not applicable.

## 28. A ruling that cannot be satisfied is worse than a wrong one

**Rule.** Before a decision goes to a lane, check that its constraints can all hold at once. If two cannot, the decision is not decisive; it is a contradiction in a confident voice, and the lane either stops, which is the right call, or builds something that satisfies neither.

**Incident.** 2026-12-20, as reported by main: the ruling offered was "keep the field, keep the floor at eleven". A field that is no longer required cannot be `aria-invalid`, so a floor of eleven could never hold again. The lane stopped and said so rather than building it. That is the half of this that went right, and it is the only half that can go right: a ruling that cannot be satisfied is caught by the lane that checks it, not by the one that issues it.

**Check.** Write the constraints as statements that can each be measured on the same page, then ask of each pair whether both can be true. Name the one that gives.

**Enforced by:** attention only. The cost of missing it is a stopped lane rather than a wrong build, which is the cheap half of this failure.

**Status, 2026-12-20. MERGED:** not applicable. **LIVE:** not applicable.

## 29. Prove the capability with a harmless call before you instruct a lane to use it, and report the wall when the instruction turns out not to be executable

**Rule.** Two halves, one rule. Before an instruction depends on a provider action, make the smallest harmless call that proves the credential can do it, and put the status in the instruction. If the instruction reaches a lane and the action is refused, the lane stops and reports the refusal with its status; it does not substitute a different action in its place.

**Incident.** 2026-12-20, as reported by main: the queue lane was told to close a PR as superseded. The PAT gets 403 on `PATCH /pulls`, and the integration exposes no close action, so the instruction was never executable. The lane reported the wall instead of improvising, which is the correct half; PRs 613 and 619 are open tonight with no credential able to close them. The prevention half is the probe: one call would have shown the 403 before the instruction existed.

**Check.** Every instruction that names a provider action carries the probe's status code, or says "unprobed". Every refusal that comes back names the endpoint, the status, and what was not done.

**Enforced by:** attention only. The capability is discoverable in one call and nothing requires the call.

**Status, 2026-12-20. MERGED:** not applicable. **LIVE:** not applicable.

## 30. A patch that goes out and comes back is not automatically a superset of what went out

**Rule.** A returned patch is diffed against the sent patch, hunk by hunk: every added line in the sent hunks must be present in the returned patch, and the file sets must match. A re-cut that drops a hunk looks exactly like a re-cut that does not, and both look like a patch.

**Incident.** 2026-12-20, as reported by main: a re-cut silently dropped a hunk the queue lane had required. Nothing compared the two patches, so the round trip was taken as evidence of completeness.

**Check.** Before applying a returned patch: `git apply --check`, then compare per file the added lines of the sent patch against the returned one, and print the counts.

**Enforced by:** a check that is written, proven both ways, and not on main. `scripts/patch-superset.mjs` parses both patches and compares the added lines per file as a multiset, so a line the sent patch added and the returned one does not is a refusal that names the file, the hunk header and the line. `scripts/patch-superset.test.mjs` carries five cases, one of them a re-cut that drops a hunk while being longer than the sent patch. Against a length-based check the suite is 1 pass and 4 fail; against the line-based one it is 5 of 5. Both files were run tonight with `node --test`, and both are delivered with this entry rather than merged, so nothing in CI runs them yet. `scripts/gate-record.mjs` still answers only the tree question.

**Status, 2026-12-20. MERGED:** no; the two files are not in the repository. **LIVE:** not applicable. It retires when the queue's apply step runs the check on every returned patch, which needs the files landed and the Gate record job to name the test.

## 31. Before filing a defect against a component, check whether the tree you read already carries the fix

**Rule.** A defect is filed against a tree, and the tree has to be named: the sha it was read at, and whether the fix in flight has landed. A defect found in a file that a merged patch has already changed is a report about a tree that no longer exists.

**Incident.** 2026-12-20, as reported by main: the header lane filed a drawer defect that patch 9 had already fixed, and corrected itself. The drawer work is in the same range as entry 23: `110f4b32` and its merge `91b05b4b`, "a closed drawer is not hit-testable, and the open drawer is scanned".

**Check.** Every defect names the sha it was found on and the last commit that touched the file: `git log -1 --format=%h -- <file>` before the report, not after it.

**Enforced by:** attention only.

**Status, 2026-12-20, read against main `1ace23a`. MERGED:** the drawer fix is on main. **LIVE:** in `5fdf42c7`, which contains `91b05b4b`.

## 32. A number derived from a description is not a measurement

**Rule.** A count of what an artefact contains is taken from the artefact. A provenance record, a manifest, a caption or a filename describes what someone intended; the pixels, the bytes and the rows are what is there. When a number is derived from a description, the sentence says so, or the number is not quoted.

**Incident.** 2026-12-20, as reported by main: 34 image files were classified from provenance records as "8 contain no person at all"; the pixels said 1 of 19. The count was of what the records claimed, in a sentence about what the images contain. It was checked against this file tonight and is not here; the nearest entry is 021 §2, which is the same failure one step further along, a conclusion drawn from a downscaled image rather than from the image.

**Check.** Every count names the instrument that produced it and its denominator. "Of the 19 opened" and "of the 34 listed" are different sentences.

**Enforced by:** attention only. No test reads pixels.

**Status, 2026-12-20. MERGED:** not applicable. **LIVE:** not applicable.

## 33. An artefact records the conditions it was produced under, not its subject

**Rule.** A log line records the moment it was written. A timeout records the budget it was given. Neither describes the thing you want to know. Before acting on either, read the subject: the alert's current state, or the task's own runtime.

**Incident.** Two on 2026-12-20, as reported by main. A tool was declared broken after thirty seconds of a task that legitimately takes eighty-four: the timeout measured the budget, and the budget was the only thing wrong. An alert chain was called decoration off a log line that had already been fixed: the line recorded a moment that had passed.

**Why it is written again, and where it repeats.** This is the shape of 017, where a 25-second sweep timeout made a working file look unclassified, of 021 §1, where a screenshot is evidence of a moment rather than a state, and of 022, which says to open the artefact before acting on it. It is here because the subjects were a tool and a log rather than a sweep, a screenshot or an artefact, and because both readings were made by people who had the rule in another form in front of them.

**Check.** Quote the line with its timestamp and the budget with its number, then read the thing itself: `/healthz`, the current log, the task's elapsed time.

**Enforced by:** attention only. A harness that prints its own budget, and fails when killed, would move half of it to a check; none does.

**Status, 2026-12-20. MERGED:** not applicable. **LIVE:** not applicable.

## 34. A report says what the owner decided, in his words, and what the agent decided

**Rule.** Two lists, kept apart: what the owner has actually said, quoted with its date, and what the agent decided on its own authority, named as the agent's. A question is not a verdict in either direction: an interrogative is not an approval and it is not pushback. A broad "do everything" covers the asks that were open and nothing else. A decision the agent made is never reported as the owner's.

**Incident.** 2026-12-20, as reported by main: a message from the owner carrying "okay na antja" (is that alright?) was read as pushback, which means something had been reported as agreed that he had not agreed to. The pattern has a second form on record: a broad "Anni cheyy" was taken as a yes to one open ask on 2026-11-25, and "Anni fix cheyu okayaanaa" as a go-ahead for the fixes then pending on 2026-11-20, both without objection.

**Check.** Every report that relies on the owner's agreement quotes his words and the date. Anything the agent chose carries the agent's name. A question to him is asked once, plainly, and not read as an answer.

**Enforced by:** attention only. This is a reporting rule rather than a site rule, and it is here because the cost is his trust rather than a build.

**Status, 2026-12-20. MERGED:** not applicable. **LIVE:** not applicable.

## 35. Every claim carries one of three labels: VERIFIED, INFERRED, UNKNOWN

**Rule.** A statement about the world carries its status in the sentence. VERIFIED means it was run and the output is in the message. INFERRED means it was read in the code, the data or a record and not run. UNKNOWN means it was not established. The label travels with the claim into reports, PR bodies and messages to the owner. An UNKNOWN is never written as a fact, and an INFERRED never borrows the authority of a run. A sentence with no label is read as UNKNOWN.

**Where it comes from.** 2026-12-21 01:58, the owner to main, as one of seven rules he asked for that night; main kept this one and the next because the other five were already carried by mechanisms the project has. Tonight is the argument: a release described from memory rather than from a diff (entry 23), a rollback called ready because a commit was fetchable (entry 24), a patch called green because a different tree had passed, a spec called passing because it had passed before the base moved. Every one of those sentences had the shape of a verified claim and none of them was one. The label would not have made them true; it would have made them checkable in the second they were written.

**Check.** Every claim in a report carries its label. VERIFIED names the command and quotes its output. INFERRED names the file and line it was read in. UNKNOWN says what would settle it.

**Enforced by:** attention, with one cheap mechanical half. The three spellings are fixed and uppercase, so a reader or a script can find an unlabelled claim in a report that also carries a number. A test could fail a PR body that says VERIFIED with no code block and no sha behind it, and it would be a lint on prose that fails honest writing as often as dishonest; I would not build it, and I say that rather than leaving it looking pending. The place it belongs is the report template every lane writes into.

**Status, 2026-12-21. MERGED:** not applicable. **LIVE:** not applicable. It retires when reports are generated from a template that requires the label, so an unlabelled claim cannot be submitted.

## 36. Never trust your own earlier output; re-run the check

**Rule.** Before a result is reported, the check that produced it is re-run from scratch rather than re-read. An earlier run is evidence about the tree at the moment it ran, not about the tree now. A result is stale by definition when the commit it was measured on is not the commit being reported on, and a search is stale when the tree it walked is not the tree being described.

**Where it comes from.** 2026-12-21 01:58, the owner's second rule, for the same reason as the first. Tonight's four: a release summary from memory instead of a diff (23), a rollback called ready because a commit was fetchable (24), a patch called green because a different tree passed, a spec called passing because it passed before the base moved. The pass that writes this file is not exempt: at 23:51 it reported `scripts/gate-parity.mjs` absent from main on the strength of a grep it had run minutes earlier over a narrower path, and the correction is in entry 22. The grep was not wrong when it ran; it answered a different question.

**Check.** Every quoted result carries the sha or timestamp it was produced at, and the report states that sha. When the sha is not the current head, the check is re-run, not re-quoted. For a search, the report names the paths it walked.

**Enforced by:** `scripts/gate-record.mjs` for gate results, which records the tree a run tested and refuses when that tree is not the one being recorded, and nothing for an agent's own report. A checker is buildable: `scripts/report-freshness.mjs` would take the sha a report quotes, compare it to `git rev-parse origin/main`, and fail when they differ; its test would prove it red on a stale sha and green on the current one. It is not built because it has no caller, and a checker nobody invokes is exactly entry 012.

**Status, 2026-12-21, read against main `2cce76e`. MERGED:** the gate-record half is on main and ran on `5e70ede` (run 50667635706, job "Gate record (tree identity)"). **LIVE:** not applicable. It retires when every report that quotes a run is generated by a tool that stamps the sha and refuses a stale one.

## 37. A spec asserts the property it exists to protect, not the current state

**Rule.** A spec names the property it protects, and every probe it uses is chosen so that a correct change cannot move it. When a correct change does move the assertion, the spec was pinning the state; the repair is to move the probe, not to widen the check.

**Incident.** Three on 2026-12-20, reported by main and the queue lane. A spec pinned the wiring floor at eleven (619). A spec pinned a font body at exactly 120,204 bytes (624). A spec required HTTP 200 from `/vendors/zz-placement-probe`, when the patch's whole purpose was to make an unknown vendor id answer 404 (628). In each case the tempting repair was to accept both values, 200 or 404, a range of byte counts, eleven or more, which makes the spec pass and silently stops it testing anything.

**Why it is separate from 26.** Entry 26 is this defect where the field is required-ness. This is the general form, and it names the repair that looks right and is not.

**Check.** For every assertion that names a number, a status or a count, say what property it protects. If the number is incidental to that property, move the probe: a known-good id instead of a made-up one, a property of the bytes instead of their length, a structural count instead of a total.

**Enforced by:** attention, and one narrow check that is buildable and that I would not build: a spec asserting an exact HTTP status on a route whose diff changes that route's status behaviour. It is a heuristic over a diff and would cry wolf on honest work. The entry says that rather than leaving it looking pending.

**Status, 2026-12-21, read against main `2cce76e`. MERGED:** not applicable, no code change. **LIVE:** not applicable. It retires when specs assert properties by construction, which is a writing standard rather than a mechanism.


## 38. A local hook earns its place only by running the gate's own commands, and it fails closed only on what it ran

**Rule.** A pre-push hook runs the same commands the merge gate runs, so that a local pass and a gate pass cannot disagree. It refuses only on a check it actually ran: a missing runtime or missing dependencies prints SKIP with the reason, never a block. It stays short enough that nobody reaches for `--no-verify`, and the checks it deliberately omits are written next to it, so a developer knows what is still theirs to run.

**Incident.** 2026-12-21, the owner asked for a hook after a night of red PRs. It was measured on the applied tree rather than described: three checks (`npm run test:static`, `npx tsc --noEmit`, `python3 -m py_compile` over the backend), 47 seconds cold and 23 warm, installed by `scripts/install-git-hooks.sh`, which sets `core.hooksPath` so the hook lives in the tree and is reviewable in a diff. Breaking a guard on purpose produced "FAILED in npm run test:static / first failure: not ok 16 - deliberate failure for the hook test", which is the output shape this entry asks for.

**Why it is an entry rather than a tool note.** A hook that runs something adjacent to the gate teaches people that green locally means less than they think. A hook that blocks when it could not run teaches them `--no-verify`, and then it enforces nothing.

**Check.** The hook's command list is the gate's list; a missing dependency prints SKIP with its reason; the README names the checks it omits, and why a slow hook is a bypassed hook.

**Enforced by:** the hook itself once it lands, and `test:static` running `test:hooks` (see 39). Until it merges it is a patch, and this entry says so.

**Status, 2026-12-21. MERGED:** no, a patch. **LIVE:** not applicable.

## 39. A local check wired into a chain it also runs will call itself

**Rule.** When a local check is added to a chain that the check itself runs, the chain becomes recursive. The fix is an environment marker the check sets for everything it starts, and exits on immediately when it sees. The marker belongs in the check, not in the caller, because every future caller will forget it.

**Incident.** 2026-12-21: `test:static` runs `test:hooks`, which runs the hook, and the hook runs `test:static`. Without a guard, the first push after the hook landed would have recursed. Reported by main with the fix measured on the applied tree.

**Check.** Any script that both runs a chain and is run by that chain sets a marker before doing work and exits 0 when it finds one set.

**Enforced by:** attention until the hook lands; then a test that runs the hook with the marker set and asserts it exits 0 without running a single check.

**Status, 2026-12-21. MERGED:** no, in the same patch as 38. **LIVE:** not applicable.


## Retiring these

Each rule retires when the instrument stops being able to lie in that way: a fetch that reports its cache status retires 1; a route registry that names its guards retires 2 and 3; a harness that refuses to run unauthenticated retires 4. Until then they are the check, and the check is cheaper than the night.

## 40. A reply that claims an action nobody performed

**Rule.** A bot reply may only say that something was done when the result that did it is in the same turn. Where the bot performs no actions at all, no reply and no knowledge-base card may describe one as done. "I have set it", "fixed", "updated your profile" are claims about the world, and a sentence generated from a plausible pattern is not a result.

**Incident.** 2026-12-21, from the owner's agent pack rather than from this repository: the pack describes an LLM support bot that answered "I have set it" and "fixed" while nothing in the backend had changed, because the sentence was produced without a tool call and without reading a tool result. This repository's bot cannot repeat that today, and the reason is structural rather than careful: `backend/support_bot.py` is standard library only, opens no socket and writes no store, and returns one of `card`, `did_you_mean`, `unsure`, `refuse` or `pii_warning`. The rule is recorded here so that the day someone gives the bot an action, the claim is tied to the result rather than to the prose.

**Check.** For any reply that reports an action: name the call, its response and the state afterwards. For this bot: the eval set scores card selection and refusal, and a card that says an action was performed would have to be in `backend/support_kb.py` to be shown, which is a copy review rather than a runtime check.

**Enforced by:** attention, plus the bot's shape. A test could assert that `support_bot` imports no store and no network module, and that no card in `support_kb` contains a first-person past-tense action claim; neither test exists, and the second one is the one worth writing first.

**Status, 2026-12-21. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 41. The gate can prove a test measures something, but only when someone pushes a branch to prove it

**Rule.** "THE GATE CAN PROVE A TEST MEASURES SOMETHING, BUT ONLY WHEN SOMEONE DELIBERATELY PUSHES A TEST-ONLY BRANCH. What is missing is not the capability, it is the automatic step: nothing does that for a normal fix branch, so a green on a fix branch still means only 'passes with the fix'. The fix is a job that runs a branch's CHANGED test files against the base commit and asserts they fail, so the contrast is produced by the pipeline rather than by a person remembering to push a second branch."

**Incident.** 2026-12-23. The rule was first written the other way round - "the gate has never proved a test measures anything" - on the reasoning that CI runs a branch's test file only against that branch. It was disproved eleven seconds after it was written. A deliberately broken branch, main `8332ab92` plus two test files and no source change, produced a real red from the gate: run 51395897528, job "Backend regression matrix", FAILED in 24m51s. So the capability existed; what was missing was anyone doing it automatically. A second correction landed with it: the red appeared in STEP 7, "Run every backend test script in an isolated process", which ran all 213 scripts, named exactly the two that failed, and aborted the job before step 8 was reached. The earlier worry that a script-style test would show up as a pytest collection error never applied, because step 7 runs scripts by name and reports the exit code. Any red-proof job should copy step 7's shape, not pytest's.

**Check.** For every test a change adds or edits: run it against the base commit with no source change and require a non-zero exit. A pass on the base is a failure of the job. A test that cannot be run on the base fails the job with its reason rather than skipping.

**Enforced by:** nothing yet, which is the point of the entry. Until the job exists, the proof is a hand-pushed `redproof/*` branch: `redproof/both-reds` (9502cd39, closed with run 51395897528 quoted), `redproof/caste-gate` (0e3388db), `redproof/erasure-audit-log` (582ef69c), `redproof/privacy-absent-default` (07965f3). Those branches are the manual form of the job and each one is evidence that the test it carries fails without the fix.

**Status, 2026-12-23. MERGED:** no, not built. **LIVE:** not applicable.

## 42. A todo description is not a measurement

**Rule.** "A TODO DESCRIPTION IS NOT A MEASUREMENT." When a report states what is live, the number comes from a read taken in that run, with its time and its cache-buster beside it.

**Incident.** 2026-12-23. A lane closed the night reporting "manavivaha.in is still 3c93e118, read rather than remembered". It had not read the site at all: it took that sentence out of a todo description, where it had been true three releases earlier, and reported it as live state. One cache-busted read at 23:41 returned `8332ab92` on both `/healthz` and `/api/health`, the value two other lanes had measured at 22:35, 22:54, 23:05 and 23:11. It belongs beside rule 5: rule 5 was naming a cause from plausibility instead of reading a header, and this is quoting context as evidence instead of reading the source. Both produce a confident sentence about current state that was never observed.

**Check.** A sentence that says what is live carries the read, its time and its cache-buster. The second-order fix is the one that stops it recurring: when a measurement overturns something written on the board, the board is corrected in the same turn rather than annotated, because a board carrying a stale fact will produce a stale report from whoever reads it next.

**Merged, 2026-12-25, from main's fourth rule of 2026-12-24, and it is his rather than an agent's.** Two instances in one hour. He quoted a start-of-run memory proxy as if it were the swap gate and held it for an hour, and separately proposed reordering the deploy in a way that would have baked empty pages into the site for hours; a lane reading the source caught both. The proxy is this entry's subject in another medium: a value recorded before the thing happened, quoted as the thing. The second is the same cause one step further on, a change proposed from a model of the pipeline rather than from the pipeline. The repair for both: when a number is load-bearing, find the line that produces it before quoting it, and when an order of operations is load-bearing, find the line that enforces the order.

**Enforced by:** attention. The catch came from two lanes disagreeing about the same fact (rule 8), which is a habit rather than a check.

**Status, 2026-12-23. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 43. A threshold should follow the event it is waiting for, not the clock it was first written against

**Rule.** "A THRESHOLD SHOULD FOLLOW THE EVENT IT IS WAITING FOR, NOT THE CLOCK IT WAS FIRST WRITTEN AGAINST. A threshold is a derived value, and the thing it is derived from can change underneath it. When the event moves, every deadline computed from the old event time is stale, and a stale deadline that is later than necessary costs waiting while a stale deadline that is earlier than necessary costs a wrong answer. Both are worth one line to check when the anchor moves."

**Incident.** 2026-12-23. A gate threshold of 19:45Z was set from an earlier note that said "the first archive written after about 01:15 IST". When the flip actually landed at 16:55:04Z, any archive stamped after that already carried the post-flip lines, so waiting for 01:15 would have cost three hours and answered the same question. The lane moved it to 17:00Z once the flip time was known.

**Check.** When the anchor event moves, recompute every deadline derived from it in the same turn, and say in one line that the anchor moved.

**Enforced by:** attention. This is rule 42's cousin: 42 is quoting a stale fact as current state, 43 is honouring a stale derived value as if its anchor had not moved.

**Status, 2026-12-23. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 44. A failing step-7 run names its own cause, if you map the trees first

**Rule.** "A FAILING STEP-7 RUN NAMES ITS OWN CAUSE, IF YOU MAP THE TREES FIRST. Two backend scripts failing in one job can only come from one tree that carries both files, because a fix branch carries only its own test. Do this mapping before diagnosing any red: one ls-remote and one diff per branch, about a minute, against a 25-minute matrix run."

**Incident.** 2026-12-24, 01:22. A red arrived quoting two failing backend scripts in one job and was read as a broken branch. The mapping, read from `refs/pull/*/head`, showed that no fix branch could have produced it: pr/805 = 81150627 carries only `backend/test_story_partner_hidden.py`, pr/806 = 8857892c carries no backend test file, pr/807 = 165eefd5 none, pr/809 = f4701f77 only `backend/test_health_no_store.py`, and pr/810 = 9502cd39 carries BOTH - it is the instrument, main plus two tests and no fix. So #805 and #809 cannot produce a two-failure step 7, there is no combination effect to chase, and the tree that can produce a given failure names itself.

**Check.** Before diagnosing a red: list the PR refs and their heads, and for each head list the test files it adds against the base. The tree that carries both files is the cause, and if that tree is an instrument, the red is the deliverable rather than a defect.

**Enforced by:** attention. A one-minute mapping replaces a 25-minute matrix run and a wrong work order.

**Status, 2026-12-24. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 45. The marker is the thing to find, and the value is not the thing to judge

**Rule.** "THE MARKER IS THE THING THAT MUST BE FOUND, SO IT IS MATCHED CASE-INSENSITIVELY, AND A HYPHEN-SEPARATED LOWERCASE STRING IS WHAT A PLACEHOLDER LOOKS LIKE RATHER THAN WHAT A KEY LOOKS LIKE." A check that hunts for placeholders matches the marker without regard to case, and never decides that a token is a secret from its shape. Shape is what a false positive is made of: it is cheap to compute, it needs nothing known about the line, and it is wrong on exactly the lines that were written to be safe.

**Incident.** 2026-12-24, as reported by main: an audit hunting hardcoded secrets reported a 30-character "confirmed static admin key". The value was `change-me-admin-random-32chars`. Its marker check looked for `CHANGE` in uppercase while the value is lowercase, and it then judged the value on shape, where a hyphen-separated lowercase string with a low vowel ratio scores as random. The two lines below it were `change-me-staff-random-32chars` and `change-me-jwt-random-32chars`, the same value with a different word in the middle. Both checks were pointed at the wrong thing: the marker was there to be found and the case hid it, and the value was never the evidence.

**The same shape is in this repository's own scanner, measured tonight.** `scripts/hooks/secret-scan.sh:113-115` allows `.env.example`, `.env.sample` and `.env.template` by name and refuses everything else matching `.env` or `.env.*`, and the name match is case-sensitive. In a throwaway repository on `5d9cb96f`, an added `.env.Example` was reported `SECRET .env.Example env-file` and refused with exit 1, while `.env.example` carrying `PLACEHOLDER=changeme` is allowed by the self-test at line 177. A template is a template whatever the case of its marker.

**Check.** For every check that looks for a marker: is the marker matched case-insensitively, and is the value used only to find the line rather than to score it? A verdict names the marker the token failed, not the ratio it passed.

**Enforced by:** ENFORCED, by `scripts/hooks/secret-scan.sh --self-test`, which `npm run test:hooks` runs inside `test:static`. Two assertions: the three `change-me-*` lines scan clean, and a template whose marker differs only in case is allowed. Measured on 2026-12-25, the first was already green and the second was red on `1373470` (`SECRET .env.Example env-file`, exit 1) until `env_files` was made to lower-case the name before matching it. The red was written and run before the fix, so the assertion is known to fail on the tree it was written against.

**Status, 2026-12-25, read against main `1373470`. MERGED:** no, a patch: `scripts/hooks/secret-scan.sh` and `scripts/hooks/secret-scan-corpus.txt`. **LIVE:** not applicable.

## 46. A token that is a name is not a secret, whatever its shape

**Rule.** "A TOKEN THAT APPEARS AS ${NAME}, NAME= OR NAME: IS A NAME, NOT A SECRET." Before a token is reported as a value, its position is read: inside `${...}`, on the left of an `=` or a `:`, or as a list item of the form `KEY=${KEY}`, it is a reference to a variable. Environment variable names are 30 to 36 characters, uppercase, underscore-separated, no whitespace and high variety, which is the shape a naive hunt is built to find, so the shape is evidence about the hunt rather than about the line.

**Incident.** 2026-12-24, as reported by main: the candidate before the one in entry 45 was a 35-character high-entropy scalar in `docker-compose.prod.yml`, and every long token in that file across nineteen versions was a file path, a variable name inside `${...}`, or a list item of the form `KEY=${KEY}`.

**Measured tonight on a file that is in the tree, and it is still true.** `docker-compose.yml:33` carries `DATABASE_URL=postgresql://${POSTGRES_USER:-tsap}:${POSTGRES_PASSWORD}@postgres:5432/${POSTGRES_DB:-tsap_matrimony}`, and the `database-url-with-password` pattern at `scripts/hooks/secret-scan.sh:62` reports it as `SECRET docker-compose.yml:33 database-url-with-password`. The password in that URL is a `${...}` reference to a variable set at run time. Nothing is leaked, and the finding is the shape of the line rather than the content of it. It has not bitten because the scanner reads added lines and that line is old; the day someone edits it, the finding is charged to whoever edited it, and the first thing that person learns is `MV_ALLOW_SECRET_SCAN`. A guard that is silent for months and then blocks the wrong person at the wrong moment teaches its own bypass, and that habit is the damage the fix is for, not only the false positive.

**Check.** Read the token's position before its entropy: the left of an assignment, the inside of `${...}`, the key of a list item. A finding says which of those it ruled out, or it is not a finding.

**Enforced by:** ENFORCED, by the corpus case in the same self-test: five real files from this tree, added in one commit, required to produce no finding, with a path that no longer exists failing the test rather than being skipped. Measured on 2026-12-25, it was red before the fix (`SECRET docker-compose.yml:33 database-url-with-password`) and green after the password segment was required to carry no brace and no dollar, so a `${...}` reference and a `:default` that follows one no longer match while a real password still does.

**Status, 2026-12-25, read against main `1373470`. MERGED:** no, in the same patch as entry 45. **LIVE:** not applicable.

## 47. Find what would have refused it before you read the live state

**Rule.** "FOR 'WAS THIS EVER REALLY IN USE', FIND WHAT WOULD HAVE REFUSED IT BEFORE YOU REACH FOR THE LIVE STATE." A live reading answers today, for one box. A length floor, a validation, a required-variable guard or a schema answers always, for every box, and can be quoted in a sentence. When the repository holds a guard that would have refused the value, the guard is the answer and the live read is not needed.

**Incident.** 2026-12-24, as reported by main: to settle whether a 30-character placeholder had ever been the production admin key, main ordered an audit to read the running `ADMIN_KEY` and compare it in memory. That would have meant reading a secret to answer a question the repository answers better. `backend/production_gates.py:430-432` refuses to start in production when `ADMIN_KEY` or `TSAP_AUTH_SECRET` is under 32 characters, and the placeholder is 30, so it could never have been the production value. A value that cannot start the service cannot have been the service's value. The audit refused the instruction, which is entry 49.

**Check.** Before a live read, search the tree for what would have rejected the value: a length floor, a schema, a required-variable guard, a boot refusal. Quote the file and the line. If nothing would have refused it, the live read is the remaining instrument, and it is the last one rather than the first.

**Enforced by:** BUILDABLE, and half of it now built. `backend/test_production_gates_refusal.py` asserts the instrument this rule quotes: a 30-character `ADMIN_KEY` is refused with a message naming `ADMIN_KEY` and `32+ random chars`, a 31-character `TSAP_AUTH_SECRET` is refused the same way, the 2026-12-24 placeholder is refused, a key that is 35 characters with whitespace and 31 once stripped is refused, and 32 characters passes the floor. Proved both ways on 2026-12-25: green as written, and four of the five cases red when the floor at `backend/production_gates.py:430-432` was changed from `< 32` to `< 1` and restored. The rule itself, that a guard in the tree outranks a live read, is a judgement no test holds.

**Status, 2026-12-25, read against main `7ae5462`. MERGED:** no, a patch: `backend/test_production_gates_refusal.py`. **LIVE:** not applicable.

## 48. Never test a credential against your own live site

**Rule.** "NEVER TEST A CREDENTIAL AGAINST YOUR OWN LIVE SITE." Reading a value to compare it is a check. Sending it to the server is an attack on your own product, and in the access log it is indistinguishable from one. The safe form is comparing the file that would run against the file that is deployed.

**Incident.** 2026-12-24, as reported by main: to settle whether a default account worked, the obvious check was to try it, and that was not done. Live `7c789abd` and main `2b7764c4` were byte identical for that file, which settled it with no request at all.

**Check.** Name the two artefacts being compared and the property that makes them the same: byte identity, a hash, a diff. A check that would put a credential in a request to a production host is not a check. If comparing the two sides is impossible, the answer is unknown and stays unknown.

**Enforced by:** attention for the act, and a static guard for the written form that is harder than it looks. The obvious guard, failing any tracked file that carries both the production host and an auth header, is noise on `5d9cb96f`: five files carry both (`backend/main.py`, `backend/email_channel.py`, `backend/test_vendors_ads.py`, `backend/test_channels_setup.py`, `backend/test_wave11_advanced.py`) and in every one the host is a copy string being asserted rather than a request target. A guard that parses which host each request goes to would be entry 50's lesson about to happen. The act itself, a credential typed into a login form on the live site, no test can see, which is the half that matters.

**Status, 2026-12-24, read against main `5d9cb96f`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 49. A refusal that cites a specific rule is evidence, not obstruction

**Rule.** "WHEN A SUBAGENT REFUSES AN INSTRUCTION CITING ITS OWN PROHIBITION, CHECK WHETHER IT IS RIGHT BEFORE OVERRIDING IT." A refusal is read for the rule it names, whether that rule applies to this instruction, and what it asks for instead. A refusal that names a rule which applies is answered by satisfying the rule or by dropping the instruction, never by repeating it more firmly.

**Incident.** 2026-12-24, as reported by main: the audit declined to read the live key, named the standing rule it was under, and asked main to recover the owner's authorization rather than comply. It was right and main was wrong, and had it obeyed, a secret would have been read to answer a question that did not need one (entry 47). The instruction was not careless either: reading the key looked like the direct way to settle the question, which is why the cheaper instrument in entry 47 had to be found before the instruction was given.

**Check.** A refusal is quoted with the rule it named. If the rule applies, the instruction is withdrawn or the rule is satisfied, and the report says which. A refusal that names no rule, or names one that does not apply to this instruction, is a capability report and is handled as entry 29 handles it.

**Enforced by:** attention. No test reads a supervisor's judgement of a refusal, and none could: the judgement is whether a named rule covers an instruction, which is the same reading a person does. The nearest mechanical half is that a lane reports the wall instead of substituting an action, which entry 29 records, and that is attention too.

**Status, 2026-12-24, read against main `5d9cb96f`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 50. An audit whose output is noise costs more than no audit

**Rule.** "AN AUDIT WHOSE OUTPUT IS NOISE COSTS MORE THAN NO AUDIT." Five candidates in one night and five false positives is not a run of bad luck, it is a method that does not produce true findings at a usable rate. The fix is to narrow what may be reported, not to tolerate the rate: only a token proven to be a value, with its line position stated so the shape is checkable without the value, and an explicit statement that nothing is the right answer when nothing is found. The cost is not the time. It is that a real finding gets the same attention as the fifth false one.

**Incident.** 2026-12-24, as reported by main: five candidates in one night, five false positives, and each one cost an independent verification. Entries 45 and 46 are two of the five. The scanner in this tree already keeps the two halves of the contract that matter, in that it reports `SECRET <file>:<line> <class>` and never the value (`scripts/hooks/secret-scan.sh:12-14`, asserted at lines 197-201), and it already has a self-test that proves it bites and keeps quiet. What it does not have is the precision half: nothing runs it over a corpus of real files and requires silence.

**Check.** An audit states its precision before its recall: how many findings, how many true, and what it was allowed to report. A scanner that cannot say "nothing" is not reporting, and a scan whose corpus is chosen by the person reading the output is not a test.

**Enforced by:** ENFORCED, both halves in one check. Recall is the planted fixtures in `scripts/hooks/secret-scan.sh --self-test`. Precision is `scripts/hooks/secret-scan-corpus.txt`, a declared list of real files scanned as added lines and required to be silent, which fails if a path it names is gone. Measured red on 2026-12-25 before the pattern fix, on `docker-compose.yml:33`. The corpus also priced the scanner: one `grep` per line per class was about 6.5ms a line, eight seconds for five files, which is the kind of check people skip, so the scan now pre-filters with the union of the patterns and runs the class table only on candidate lines. The self-test went from 7.9 seconds to 0.12 with every class still caught and no value printed.

**Status, 2026-12-25, read against main `1373470`. MERGED:** no, in the same patch as entries 45 and 46. **LIVE:** not applicable.

## 51. A document saying a guard exists is not a guard

**Rule.** "A DOCUMENT SAYING A GUARD EXISTS IS NOT A GUARD." A guard is a file in the tree that a gate runs, and it is named by its path. A census, a handover or a status column says what someone believed when they wrote it, and existence is exactly what such a document is least able to check. A count of guards is a count of files, taken from the tree.

**Incident.** 2026-12-24, as reported by main: a guard census marked six guards "Status: built". Read at `9d622e8`, five of the six names resolve to nothing: the `skip-audit` tsv, `read-state-distinguishable`, `read-state-served` with its npm script and CI step, `control-five-reads.spec.ts` and `org-portal-read-state.spec.ts`. The sixth name, a `route-inventory` tsv, does not exist either, but what it names does, under another name and another format: `docs/ROUTE_INVENTORY.md`, generated by `backend/gen_route_inventory.py` and held fresh in CI by `backend/test_route_inventory.py`. So one line of the census is wrong in both directions, which is entry 52's defect applied to a document rather than to a mutation: a name that resolves to nothing, and a guard that exists under a name the census does not use. The one entry that exists exactly as named is `frontend/scripts/safety-categories-in-bytes.test.mjs`. The census also names one of the missing files as the protection for the defect it calls its worst finding, which leaves that defect unprotected with a document saying otherwise. And the document is outside the tree: no file in the repository carries the list, so nothing in the repository can check it.

**Check.** Every guard a document names is resolved by opening the path. A name that does not resolve is reported as a name that does not resolve, not as a guard that is missing, because the guard may exist under another name: search for the artifact before calling it absent. A status column is a claim and `ls` is the measurement. A census that is not committed cannot be checked, so the list belongs beside the guards it counts.

**Enforced by:** a test for the half a test can hold, in the shape `frontend/scripts/gate-parity.mjs` already uses: read the names in the document, resolve each to a path, fail on one that does not exist. It is not built, and it cannot be until the document is committed. It would have failed five of the six names tonight and passed the sixth, which is the right behaviour and also the limit: whether the route inventory is the guard the census meant is a reading, not an assertion. The same assertion is already built for the gate's own lists: `gate-parity.mjs:105-110` fails a file named in `gate-parity.json` that no gate runs or that no longer exists, and fails a wired file still listed there.

**Status, 2026-12-25, read against main `9d622e8`. MERGED:** no code change. Five of the six names resolve to nothing, the sixth names a guard that exists under another name, and the census itself is outside the tree. **LIVE:** not applicable.

## 52. A mutation must remove the property, not the line

**Rule.** "A MUTATION MUST REMOVE THE PROPERTY, NOT THE LINE." A mutation proves a test bites by breaking the thing the test protects. Removing one line that looks like the protection removes a call, and when the property is held a layer away the test stays green and the guard is reported missing. The mutation that means something is the one that makes the property false: every writer, not the nearest one.

**Incident.** 2026-12-24, as reported by main: a census said three money routes had an unheld write. The mutation was run per route, removing each route's own `_persist_core_state()`, and no test broke, which read as three unheld writes. Removing every writer broke them. `backend/paypro.py:670` `persist_core_or_restore` is the middleware holding them, with its two calls at `backend/paypro.py:691` and `:724`. A test written from the census would have pinned the route's own line, which main's phrase for is a comment with a semicolon: green whether or not anything is saved.

**Check.** State the property in one sentence, then break it: delete every path that writes it and require a red, restore, then delete one path and expect green. A green from a one-line removal is a statement about where the code lives, not about whether the property holds.

**Amendment, 2026-12-26, from a full mutation map over six store-write behaviours.** Two mutation attempts failed to red anything before the real causes were found, and neither failure meant the test was decoration. First cause: the tests run each route in a subprocess, so a patch in the parent cannot reach them. Second, and the one that would have stayed invisible: the guard spans two stores, five rows in db_store and the refund's order row in paypro.json, so no parent-side patch touched paypro._persist at all. Aimed in source, the map came out clean: db_store.save and flush_pending dead, 5 failed and the refund green; paypro._persist dead, the refund only; main._persist_core_state dead, one test. Every one of the six has a mutation that reds it, and the guard was complete throughout. The corollary: THE TIDIER EXPLANATION IS THE DANGEROUS ONE. "It is a subprocess boundary problem" accounted for the monkeypatches completely, sounded right, and would have buried the second cause permanently. When two attempts fail, prefer the explanation that names both causes over the one that names the first. **And the record requirement:** every mutation that is run is written down with the target it changed and what it did and did not touch. A mutation whose target is not named produces a red or a green nobody can audit, which is this entry's own incident one layer up: a census that read the call site instead of the property.

**Enforced by:** attention, with a manual mutation as the instrument. The automatic form is entry 41's job extended from the test side to the source side: run each guard's test against a tree with the property removed and require a non-zero exit. The red-proof job entry 41 describes mutates tests against a base tree; nothing mutates source against a guard. A job that removed every writer for every guard would need to know each property's writers, which is the analysis the census attempted by reading call sites and got wrong in both directions. For these three routes the manual mutation is cheap, it was run tonight, and nothing re-runs it.

**Status, 2026-12-25, read against main `9d622e8`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 53. A count from a direct run is not a gate count

**Rule.** "A TEST COUNT FROM A DIRECT RUN IS NOT A GATE COUNT." Running a test file and reading its pass count proves the file passes. It does not prove that any gate runs the file, and a branch carrying a test nothing executes is a branch whose tests nobody runs again. A file's wiring and its result are two facts with two instruments.

**Incident.** 2026-12-24, as reported by main: four branches carried eight test files the gate never ran, each reported with a pass count. The gate caught it on PR 833 at the static guard, with `no package.json script runs it and it is not listed in gate-parity.json` (`frontend/scripts/gate-parity.mjs:106`), so the guard worked and the reporting did not. The sub-rule is main's own error of the night: `gate-parity.json` is the exemption list, not a requirement list. Its own comment says "Files a runner does not currently execute", a wired test must not appear in it, and `gate-parity.mjs:110` fails a wired file that is still listed, with `:363` doing the same for a guard. Main told a lane the opposite and corrected it in four minutes. The lesson is not to read a field name more carefully, it is to open the file.

**Check.** A report that quotes a test count says which command produced it and whether a gate runs that command. Wiring is checked by opening `package.json` and the chain that reaches it, or by asking `gate-parity.mjs`; the result is checked by running it.

**Enforced by:** the wiring half is enforced, by the guard that caught PR 833. `frontend/scripts/gate-parity.mjs` walks every test-like file under `scripts/` and every `deploy/**/*.sh`, follows the gate roots through `package.json`, and fails a file no gate reaches; it runs as `npm run gate:parity`, first in `test:static`, and its exemption list is checked in both directions so a stale entry fails too. The reporting half is not enforceable: whether a report says "passing" when it means "passing when I ran it" is a sentence, and no test reads it. Entries 10 and 12 are the same defect in a green and in a summary.

## 54. A measurement taken at an event is not a measurement of a state

**Rule.** "A MEASUREMENT TAKEN AT AN EVENT IS NOT A MEASUREMENT OF A STATE." An event names when the measuring started, not what was measured. A page that has fired load may still be swapping fonts, hydrating, decoding images or waiting on a request, and a number taken then is a number about a timeline that happened to be at that point on that runner. A measurement that matters names the state it was taken in: fonts loaded, hydration complete, images decoded, network idle. The event is how you wait, not what you waited for.

**Incident.** 2026-12-24, measured by the home-search-card lane and reported by main: `page.goto` with `waitUntil: "load"` returned with `document.fonts.status` still `"loading"` and six faces registered, in three runs of three, on a production build with JavaScript off. A spec that took its settled baseline at the load event was comparing a pre-swap page against cut states captured after their own loads, and it landed differently on different runners with no difference in the fonts at all, only in timing. That is how a gate becomes a coin flip while looking deterministic. The repair is on main as #832, in `frontend/tests/home-search-card-reserve.spec.ts:114-125`: a `document.fonts.ready` race with a 3000ms timeout that logs which of the two happened, so a green run is still evidence about the font.

**Half applied, 2026-12-25.** The settled baseline waits for `document.fonts.ready` at `frontend/tests/home-search-card-reserve.spec.ts:120-125`, and the thirteen cut states are measured at their own load event: `loadCut` navigates with `waitUntil: "load"` at `:104` and `boxes(p)` reads the layout immediately at `:145`. So the comparison is still taken across a font swap, and a shift on font load reads as the card moving. The rule was written and half applied, and the half left out is the half that failed: shard 3 of the responsive gate went red on this spec on 2026-12-25, five boxes 19px below the settled card, and the identical head went green on a re-run of the failed jobs with no new commit, so timing was the only difference between the two. The repair is specified in `todo-01MANCFJK8B5A8GPA59D6FQXGT`, and this entry is not satisfied until both ends of the comparison are settled.

**Check.** A measurement says which state it required, and the code asserts that state instead of assuming it from an event. A wait that can time out prints which way it went, so the run reports whether the state was reached rather than silently measuring whatever was there.

**Enforced by:** nothing, and the helper that would make it enforceable does not exist: the wait is inline in one spec, so the next spec author writes their own. Two things are buildable. A shared settle helper (`frontend/tests/settle.ts`) that awaits the named states and fails loudly when one is not reached, and a static guard in `test:static` over `frontend/tests/*.spec.ts` that fails a spec taking a geometry measurement without awaiting it. The runtime half is the one that matters and it is a per-spec assertion, which is why the helper is the deliverable rather than a test: a helper nobody has to remember is the only version that holds.

**Status, 2026-12-25, read against main `f1a84cf`. MERGED:** #832 settled the baseline end of one spec and left its cut states measuring at load, so the rule is half applied. No helper and no guard. **LIVE:** not applicable.

## 55. A bundle that verifies is not a bundle that carries only what you asked

**Rule.** "A BUNDLE CAN PASS `git bundle verify` AND STILL BE FAT WITH EXTRA OBJECTS." Verification answers whether the pack is intact and whether its prerequisites are present. It says nothing about how much the bundle carries, so a bundle made from the wrong range, or from a repository whose objects were reachable in a way the range did not intend, verifies and ships history nobody asked for. The size is checked against what the diff implies, not against the exit code.

**Incident.** 2026-12-24, as reported by main: the first attempt at a handover bundle printed `unable to unpack f78a0e40... header` and produced 12,963 bytes; re-creating it gave 4,638; both verify against the same head and base. So the first bundle carried something the second did not, and `git bundle verify` was green for both.

**Check.** A bundle handover carries its size, its object count and the range it was made from, and the receiver compares what it contains to the range before pushing: unpack it and compare `git rev-list --objects <base>..<head>` to the bundle's own object list. A size that is large against the diff is a question, not a detail.

**Enforced by:** a check that is buildable and has no CI home, which is the honest answer. The handover is `git bundle create x.bundle main..branch` in `SKILLS.md:360-362`, run by a worker with no push credential, so the bundle never exists inside a gate run. A script (`scripts/bundle-shape.mjs`) would unpack it, compare its object set to the range's and fail on an extra, and it would run in the handover step rather than in `test:static`. Until someone writes it, the check is the receiver running that comparison, which is a line in the procedure rather than a test.

**Status, 2026-12-25, read against main `9e49277`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 56. A path is an address inside one box, and only an attachment crosses

**Rule.** "A /downloads PATH IS AN ADDRESS INSIDE ONE AGENT'S BOX. ONLY AN ATTACHMENT CROSSES." A report that names a file says whether it was attached. A receiver treats a path with no attachment as a missing file rather than a slow one, and never as evidence that the work exists. The sender's path is real where the sender is standing, which is what makes the failure silent: the evidence is genuine and the handover never happened.

**Incident.** 2026-12-24, three lanes in one night, as reported by main: a lane reported a patch at `/downloads/batch/phone-nav-and-pill.patch` and it did not exist in main's filesystem; the deploy queue found a patch "verified on my disk" that had never been attached; and main quoted a path to a lane as though it were a shared location. Each sender believed the artefact had been handed over, and each receiver had nothing to read.

**Check.** One word in the report: attached, or not attached. A report that names a file and does not say has not handed it over. A receiver that needs the file and has only a path says the file is missing rather than waiting for it.

**Enforced by:** attention, and the mechanical form does not live in this repository. The check is on the message, and no file in the tree can see a message: it belongs in the sender's tooling, which would fail a message whose body names a path that is not among its attachments, and no such check exists. The nearest thing in the tree is entry 51's assertion, that a document naming a guard resolves to a file, which is the same defect one step away: a name that reads as a thing and is not one.

**Status, 2026-12-25, read against main `9e49277`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 57. A test can assert the wrong product and force the code to lie to pass

**Rule.** "A TEST CAN ASSERT THE WRONG PRODUCT AND FORCE THE CODE TO LIE TO PASS." A green says the code satisfies the assertion and nothing about whether the assertion is what the product should do. When a test goes red, the question is whether it describes the product or the fixture's convenience. When it goes green, the question is what the code had to do to satisfy it, and a fixture that describes a mixed case while claiming a pure one makes the answer "something wrong".

**Incident.** 2026-12-24, as reported by main: the matching lane built a "preference excludes nobody" case whose data passed one candidate who had stated the field and one who had not. That is a mixed set, where the correct behaviour is silence, so the case could not show that the preference excludes nobody, and had it been kept the notice would have had to be wrong for the suite to go green. The fixture was removed rather than satisfied, which is the only repair that leaves the assertion describing the product.

**Check.** Every fixture says which case it is, the pure one or a mixed one, and what the product does in each. A test whose name claims a pure case while its data is mixed is rewritten before it is made to pass. A green is read with the question "what would the code have to do to fail this", and if the answer is nothing a user would want, the assertion is the defect.

**Enforced by:** attention, with one narrow half a test can hold. The fixture's data can be required to be what its name says: a case asserting "nobody is excluded" can require that every candidate in it states the field, so a mixed set fails before it reaches the notice. That is an assertion in the same file and it exists only if someone writes it. Nothing in `test:static` reads a fixture's name against its data, and nothing can: the claim lives in a string.

**Status, 2026-12-25, read against main `f1a84cf`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 58. A patch file's hash is not an identity for a change, the tree is

**Rule.** "A PATCH FILE'S HASH IS NOT AN IDENTITY FOR A CHANGE. THE TREE IS." A patch embeds its commit header: author, date, parent, subject. The same change produced by two lanes is two files with two hashes, which is how one change becomes three hashes and an hour. Hand over the tree sha and the diff shape; treat a file hash as a delivery check, which answers whether the bytes arrived and not whether the change is the same one.

**Incident.** 2026-12-24, as reported by main: an hour spent chasing three hashes for one change. Measured tonight on this box, on two commits with the same base and the same one-line change: both trees are `196228cfdfdd814964f14972b3cdac82c2628dc7`, both patches are 316 bytes, and the sha256s differ from their first byte (`f0b8f507...` against `dfb92ccf...`) because the author, the date and the subject differ. The diff shape, the added lines per file, is identical.

**Check.** A handover carries the tree sha, the base sha and the added lines per file. A file hash is quoted only to say the bytes arrived intact, and two hashes that differ are not evidence of two changes until the trees or the diff shapes are compared.

**Enforced by:** the comparison instrument exists and does not need a hash: `scripts/patch-superset.mjs` parses both patches, ignores the commit header, and compares added lines per file as a multiset, with `scripts/patch-superset.test.mjs` proving it red on a re-cut that drops a hunk while being longer. That is entry 30's instrument, and it answers this rule's question as a side effect. `scripts/gate-record.mjs` answers the tree question for a gate run. Nothing stops a report from quoting a file hash as an identity; that sentence is what the rule is about, and no test reads it.

**Status, 2026-12-25, read against main `f1a84cf`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 59. An observer with no entries has not measured zero

**Rule.** "AN OBSERVER WITH NO ENTRIES HAS NOT MEASURED ZERO." An empty instrument is a fact about the instrument: an observer registered after first paint sees nothing, and a comparison of two empty sets passes without comparing anything. Before an empty result is read as a zero, the instrument says it was armed and the set that should have filled it is shown capable of filling. For anything intermittent, the report is counts over many runs, not one green.

**Incident.** 2026-12-24, as reported by main: a layout-shift observer registered after first paint returned no entries, which was read as a page that did not shift. The same defect was later found, and it is intermittent at 2 runs in 10, so a two-run observation would have missed it with the observer armed. Both halves arrived in one night: an instrument seeing nothing, and a rate of twenty per cent read from a sample of two.

**Check.** An empty result names when the instrument started and what it was watching, and a comparison of two empty sets says that both were empty. An intermittent behaviour is reported as a count over a stated number of runs, "2 of 10" rather than "passes".

**Enforced by:** a protocol that exists and is not a test, plus one assertion that is buildable. The protocol is "Measuring a change on a shared box" above, which is where the repeat-the-measurement discipline lives, and it is attention by its own entry. The assertion belongs inside the instrument: a helper that reads a performance observer's buffer and fails when it is empty, printing when it was registered, so an unarmed observer is a red rather than a zero. Nothing in the tree does that. No test can make someone run a case ten times, and Playwright's `--repeat-each` can, which nothing in this repository passes today.

**Status, 2026-12-25, read against main `f1a84cf`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 60. An interruption's cost depends on whether the work had started

**Rule.** "CANCELLING A CI RUN IS ONLY SAFE WHILE IT IS STILL QUEUED." A queued run has no shards to tear down and leaves nothing behind. A running one loses the jobs it had in flight, and every consumer of its output then has to be taught to read the interruption as deliberate: a guard that refuses to call a cancelled shard a success turns the cancellation into a failure, and the failures downstream of it are indistinguishable from real ones. The general form is the rule. Stopping a thing before it begins costs nothing and leaves nothing; stopping it after it begins costs a repair in everything that reads it.

**Incident.** 2026-12-25, as reported by main: a stale run was cancelled at six of eight jobs and finished 10 success, 3 CANCELLED, 3 FAILURE, the three failures seconds apart and all downstream of the three cancellations. The QA aggregate refuses to call a cancelled shard a success, so it went red; the gate-completeness guard and the tree-identity record then failed because the aggregate was red. The same instruction a minute earlier, while the run sat queued behind the concurrency group, ends clean with nothing to tear down.

**Check.** Before cancelling, read the run's state rather than its age: queued is free and in progress is a repair. If a running run has to be stopped, the record says in the same place that the red it produced is the interruption, and names the jobs it had started, so the next reader is not asked to tell a torn-down shard from a broken one.

**Enforced by:** attention, because the act happens in the interface rather than in the workflow, and nothing in the tree can assert when a cancellation was issued. The half that could be built is in the aggregate, and it is half built already: a cancelled shard is reported as CANCELLED rather than folded into a pass, which is what makes the resulting red legible as an interruption instead of as a defect. Entry 17 is the neighbour, a failure signal that does not mean failure, which is exactly what a torn-down run produces.

**Status, 2026-12-25, read against main `1373470`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 61. A lane that finds the artefact contradicts its instruction leads with the contradiction

**Rule.** "WHEN AN INSTRUCTION IS CONTRADICTED BY WHAT THE ARTEFACT SAYS, THE LANE LEADS WITH THE CONTRADICTION." An instruction is a claim about the world made by someone who is not looking at the thing. When the file, the log or the run disagrees, the artefact is the authority and the report opens with the disagreement, before the work the instruction asked for. A lane that complies quietly with a wrong instruction is worse than one that argues, because the wrong instruction then carries a second signature.

**Incident.** 2026-12-25, as reported by main: two lanes in one night. One found that the carry log was a plain membership test rather than what main had described; the other found that cancelling a running run manufactures reds (entry 60). Both times the artefact was right and the instruction was wrong. Entry 49 is the same duty at the point of refusal, where the lane stops; this is the duty when the lane does the work and the premise turns out to be false.

**Check.** A report that contradicts its instruction says so in its first line, names the file, line or run that contradicts it, and says what it did instead or in addition. The instruction-giver reads the contradiction before the delivery, and a delivery carrying no contradiction is not evidence that there was none.

**Enforced by:** attention. Nothing reads the order of a report's sentences, and entry 49's mechanical half does not exist either. The nearest thing to enforcement is that main asked for it by name on 2026-12-25, which is how a lane learns that arguing is the job rather than the risk.

**Status, 2026-12-25, read against main `1373470`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 62. A status captured after a pipe is the last command's status

**Rule.** "A STATUS CHECK AFTER A PIPE CHECKS THE WRONG THING." A pipeline's exit status is the last command's, so `cmd | tail -2; rc=$?` records tail's success whatever `cmd` did, and every branch that reads `rc` is answering a question about the wrong program. Where a pipeline's status matters the script sets `set -o pipefail` before it, or runs the command without a pipe and pipes its output afterwards. It is the same family as `|| true` turning a failure into a second call: a failure that reaches a person in the shape they expected to see.

**Incident.** 2026-12-25, as reported by main: a lane ran `git am <patch> | tail -2; rc=$?` and tested `rc`. `rc` was tail's, so the fallback never ran, no commit was made, and the script went on to print head and tree. It reported the truth by accident, because the tree it printed was main's: nothing had been committed.

**Why it is a rule rather than a note.** It is the third member of one family from that night. A shell line that reports success for something that did not happen; a resolver that refused while a commit ran anyway; a damaged pack that produced a plausible merge. Each is a failure arriving as the shape the reader expected, which is the defect this whole file is about.

**Check.** Every `$?` captured after a pipeline names the command whose status it wants, and that command is last in the pipe, or the script has set `pipefail` before the line. Where the status is not used, the pipe is fine and nothing needs changing.

**Enforced by:** BUILDABLE, and the shape is narrower than "a pipeline whose status is captured", because a capture is correct when the command you care about is last. Measured on `7ae5462`: 32 shell scripts in the tree, 16 of them set `pipefail`, and exactly one captures `$?` immediately after a pipeline without it, `deploy/build/build-release.sh:148-149`, where the last command is the one whose status is wanted, so the capture is right and the hole is the `printf` before the pipe. The check is a static guard in `test:static`: for each `*.sh`, fail when a `$?` capture follows a pipeline line and no `pipefail` is set before it. It is not written. A grep for pipelines alone would be noise, which is the measurement above rather than a guess.

**Status, 2026-12-25, read against main `7ae5462`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

**2026-12-25: ten entries, one family.** Rules 144 to 153 of that day are ten variations on one defect: a measurement narrower than the claim attached to it. An empty grep read as an absent object (65, 67, 69); a message read as the property it is evidence of (66); a defect description read as a measurement (63); one ref read as a state (70); a run-to-run number read as a delta (72); a log line present in the passing runs read as the cause (68); a check's presence read as its effect (71); an edge nobody built read as a route (64). A reader who absorbs the family will avoid most of the ten without memorising any: before attaching a claim to a measurement, ask what that measurement could not have seen.

**Amendment, 2026-12-26: four more instances.** A scan reported six control_* routes as unguarded because it never looked for CONTROL_AUTH.require; a fixture passed because the runner's sudo chose root (entry 75); the release-env completeness check printed a green over an unreadable file (entry 74); and a single-run layout comparison was one sentence away from being quoted as a finding (entry 73). The eight entries of 2026-12-26 sit under the same question: what would this measurement have returned if the thing had been there.

## 63. A filed defect description is the charitable reading, and measuring before fixing shows it is worse

**Rule.** "A FILED DEFECT DESCRIPTION IS THE CHARITABLE READING, AND MEASURING BEFORE FIXING SHOWS IT IS WORSE." Reproduce the defect with the real shape before fixing it and write the measured sentence into the item, not to re-prove that it is red but to find out what red actually says. A description containing "or", "probably", "either ... or" or "says nothing" is its author guessing between possibilities, and that is the moment to run it: "says nothing" is what a missing branch looks like, "says the opposite" is what a wrong comparison looks like, and the two are indistinguishable by reading.

**Incident.** 2026-12-25, main's rule 144 of that day, two instances. The registration gap was filed as "the backend requires only gender, caste, phone and full_name"; measured on current main by removing one field at a time, religion, date of birth, state and district are each already enforced by name, so the true sentence is "the form requires nine fields and the server requires four of the nine and silently accepts the rest", which understated the open fields and overstated the enforced ones in the same sentence. The why-sheet was filed as "either says nothing about community or reports on the legacy exp_caste field"; measured with a member's real shape, castes ["Kamma","Reddy"] and exp_filters "Kamma, Reddy" against candidate "Kamma", it returned not_met with "Candidate community differs from the saved preference", so a member who chose two communities was told the opposite of the truth about a candidate the gate had admitted on that exact match. Both measured sentences changed the fix: the registration test had to start from the minimal 200 payload rather than a bare POST, and the why-sheet fix had to derive from the gate's rule rather than from any single field.

**Check.** A defect item carries the sentence the reproduction produced and the data that produced it, and "says nothing" is replaced by what it says.

**Enforced by:** partly, and the half a test can hold is the measurement rather than the habit. The assertion is the reproduction written as a test with the real shape: for the registration gap, a test that POSTs the minimal payload and requires each of the nine fields to be refused by name; for the why-sheet, a member with two communities and a candidate matching one, requiring the sentence to say it matched. A wrong description then fails as a red instead of standing as a paragraph. What no test holds is whether the measurement happened before the fix or after it.

**Status, 2026-12-25, read against main `a8e3b14`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 64. A task agent can only message main, so "hand it off to the queue lane" is an instruction that cannot be followed

**Rule.** "A TASK AGENT CAN ONLY MESSAGE MAIN. THERE IS NO AGENT-TO-AGENT ROUTE." Check that the edge exists before telling any agent to send something to another agent. A brief's last line is "report to me", never "hand off to X". When a lane finishes, main carries it; when another lane is short of something, it asks main and main fetches it. A workflow that assumes an edge nobody built looks identical to a workflow whose edges are idle.

**Incident.** 2026-12-25, main's rule 145 of that day. Two lanes were told to send their branch head and tree to the queue lane. Both came back saying the platform rejects any agent-message recipient other than main: not a lane refusing work, the transport. Two finished patches sat for three hours with nowhere to go, and main read the queue lane's silence as a lane with nothing to hand over, when the queue lane had been assembling its batch from what it could see in the repository.

**Check.** Every brief names main as the only recipient, and a report that hands something over says what it is and to whom.

**Enforced by:** nothing in this repository, and no test in the tree can hold it, because the transport is the agent platform and not the product. The mechanical form is a lint over outgoing briefs in the agent tooling, failing a message that names any recipient other than main, and no such lint exists. Entry 56 is the nearest thing here, a name that reads as a thing and is not one.

**Status, 2026-12-25, read against main `a8e3b14`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 65. Grep for the thing's name in the code, not for the subject of the todo

**Rule.** "GREP FOR THE THING'S NAME IN THE CODE, NOT FOR THE SUBJECT OF THE TODO." A zero-result grep is evidence about the string that was searched and about nothing else, and the todo title, the branch name and the commit message are descriptions of the work that need not appear in the file. Before concluding something is absent, find the name it actually has, in the patch or in the file the patch touches. A zero does not merely fail to find the thing, it produces a confident sentence saying the thing is not there.

**Incident.** 2026-12-25, main's rule 146 of that day. The queue lane reported that main's workflows contain zero occurrences of "reveal" and therefore the pin that migration 0003 deletes might not exist. The pin is real and it is called MEMBER_COOKIE_SESSIONS; "reveal" is the subject of the todo and sits nowhere near the thing being deleted. Two such negatives in one night would have retired work that was still needed.

**Check.** A claim of absence names the string searched, the path searched and the name the object has in the code.

**Enforced by:** BUILDABLE, narrowly, and it is one pin rather than greps in general: a check that every symbol a migration or patch deletes is still referenced by that name in the tree it deletes from, so migration 0003's MEMBER_COOKIE_SESSIONS is required to exist before the deletion and to be gone after. The general form, that a negative names its string and its scope, is a sentence no test reads. Entry 51 is the neighbour: a name that reads as a thing must resolve to one.

**Status, 2026-12-25, read against main `a8e3b14`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 66. When a batch's own instrument keeps going red, its tests are written against its wording

**Rule.** "WHEN A BATCH'S OWN INSTRUMENT IS WHAT KEEPS GOING RED, THE INSTRUMENT IS NOT BROKEN; ITS TESTS ARE WRITTEN AGAINST ITS WORDING." Assert the property the message is evidence of, not the string the code currently emits. "The capped file is named AND the summary says the run is incomplete AND the two real failures are still listed" survives any rewording; "the output matches this sentence" converts every future improvement of the message into a red, and leaves the next person choosing between reverting a good change and editing a test they did not write.

**Incident.** 2026-12-25, main's rule 147 of that day. Three reds in one gate batch, all three inside the batch's own new instrument rather than in the product. Red 1 was the created-path guard, refusing with exit 2 because PR 855's merge base was missing from a shallow clone so a three-dot diff could not be computed: the guard was correct, since a guard that cannot prove its question refuses rather than passing. Red 2 was a timeout assertion written as a regex on the harness's old sentence after the harness had been changed to say INCOMPLETE and name the capped file, which is what the batch existed to make it do: the test failed while the property held perfectly. Red 3 was a run that concluded CANCELLED, the superseded-by-a-newer-head outcome, which is the exact conflation the batch was written to stop. The instrument was right twice and mislabelled once; the tests were wrong twice. Consequence worth carrying: steps 8 to 10 never ran, so no gate record was written for that tree, and "the other 15 were green" is a sentence that cannot be said without that second clause.

**Check.** An assertion names the property, and a message assertion is rewritten when the message improves rather than the message being reverted.

**Enforced by:** YES, and it is the fix itself rather than a future tool: the property assertions are tests and can be made red by removing the property. Proved on the batch itself, where the timeout assertion was rewritten to the three-part property and the two real failures stayed listed. A static lint forbidding assertions on whole human sentences would be noise, since most message assertions are legitimate; entry 62's family is the same defect one step away.

**Status, 2026-12-25, read against main `a8e3b14`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 67. A sha256 prefix is not a commit id, and a search that cannot find the thing is not evidence that it is absent

**Rule.** "A SHA256 PREFIX IS NOT A COMMIT ID, AND A SEARCH THAT CANNOT FIND THE THING IS NOT EVIDENCE THAT IT IS ABSENT." An empty result is evidence about the search. It becomes evidence about the world only when the search could have found the thing, so the sentence after a miss is "I cannot find it by these strings", not "it is not there". Before concluding absence, list the candidate files and read the ones whose names plausibly match.

**Incident.** 2026-12-25, main's rule 148 of that day. The audit-trail patch was reported missing from both main's environment and the queue lane's on the strength of two greps, one for b5baa9e4 across main's downloads and one for account_hidden across the same, both empty. The file had been sitting in /downloads the whole time as deletion-records-who-on-02437132-af1dc417.patch. b5baa9e4 is the patch's own SHA256 prefix, so no file is named after it and no filename search could have found it; account_hidden is inside the patch's diff, whose added lines carry a + prefix, so a bare-token grep misses it. The name was descriptive and the hash was what main had instead of looking.

**Check.** A claim of absence names the strings searched, the paths searched, and what result the search would have produced had the thing been there.

**Enforced by:** NO for the inference, which is what the rule is about, and two narrow checks are buildable without touching it: a report that names a path must resolve that path to a file before it goes out (entry 56's neighbour), and a hash-shaped string must never be used as a filename query, since no file is named after its own hash. Both live in the sender's tooling and neither exists.

**Status, 2026-12-25, read against main `a8e3b14`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 68. The tree diff is the evidence that a red is environmental, and log noise is never it

**Rule.** "THE TREE DIFF IS THE EVIDENCE THAT A RED IS ENVIRONMENTAL, AND LOG NOISE IS NEVER IT." What settles whether a red belongs to a batch is a comparison of two trees: the failing head against the head that ran the same job green. A signal present in both the failure and the successes is not a signal for the failure, however loud and adjacent it is. One green on the previous tree plus a one-file diff justifies exactly one re-run and no fix; a second failure at the same line is a trace to read, not a third re-run.

**Incident.** 2026-12-25, main's rule 149 of that day. A gate went red on a browser shard at `frontend/tests/register-summary-links.spec.ts:324`, an alert filtered on `[data-summary-field]` not found within 10 seconds after submitting an empty register form. The tree difference between the head that ran the shard green and this one is exactly one file, `scripts/run-backend-scripts.test.mjs`, a backend test that touches no register page and no browser spec, which is decisive in a way no log can be. What looked like evidence and was not: ECONNREFUSED appears 264 to 1,972 times per shard, including the shards that passed. Two things that were also not evidence: the shard report says "flaky: 0" while `frontend/playwright.config.ts:58` sets `retries: 0`, so flakiness was never tested rather than shown absent, and the second failed job was an aggregator whose own log said "shards: failure / axe: success", so one real failure was being counted as two. The spec's own title, "the summary heading wording is pinned", is entry 66's shape waiting for another day.

**Check.** A red called environmental names the two heads compared, the changed-file set between them, and the paths the failing job exercises; "flaky: 0" is never quoted from a config whose retries are 0.

**Enforced by:** BUILDABLE and narrow: a job that, on a shard failure, computes the changed files between the failing head and the last head that ran that shard green and reports whether the failing spec's paths are untouched, and a check that a report claiming flakiness requires `retries > 0` in the config that produced it. Neither is in the tree. Which of two explanations a red supports stays with the reader.

**Status, 2026-12-25, read against main `a8e3b14`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 69. A tool that cannot reach something is not evidence that the thing is absent

**Rule.** "A TOOL THAT CANNOT REACH SOMETHING IS NOT EVIDENCE THAT THE THING IS ABSENT." Before writing "there is nothing there", ask what result the instrument would have produced had the thing been there. If the answer is "nothing, because the name is wrong", "nothing, because no file is named that", or "nothing, because the click never landed", the zero is about the instrument and not about the object. A false negative costs more than a false positive here, because a false positive gets checked and a false negative gets believed.

**Incident.** 2026-12-25, main's rule 150 of that day, the fourth instance in one night. The merge lane reported twice that a gate record could not be read and concluded the step had rendered with no log. The step row in the accessibility tree carries no ref, so clicking by ref could not reach it; scrolling the label into view and clicking the row by coordinates opened it, and the record was there with its tree and its job count. The other three that night: a grep for "reveal" read as "the pin does not exist" when the pin is MEMBER_COOKIE_SESSIONS (entry 65); a downloads search for b5baa9e4 read as "the patch is in neither of our hands" when the file was there under a descriptive name (entry 67); and a 30-second check for a defect that came back clean and was read as "it does not reproduce" when the check had been looking in the wrong place.

**Check.** A negative names the instrument, what it asked, and what it would have returned had the object been present.

**Enforced by:** YES, narrowly: a reader of a gate record must distinguish "could not open the row" from "opened it and it was empty", and fail loudly on the first instead of reporting the second. That belongs in the browser reader that opens the row, which is fleet tooling outside this tree, while the record's presence for a tree is `scripts/gate-record.mjs`'s job and exists. The inference from an unreachable tool to an absent object is not testable, and entry 67 is the same rule one layer down.

**Status, 2026-12-25, read against main `a8e3b14`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 70. A ref read right after a push is a coin flip, and "not found" from one endpoint is not an absent object

**Rule.** "A REF READ TAKEN IMMEDIATELY AFTER A PUSH IS NOT A MEASUREMENT, AND A 404 FROM ONE ENDPOINT IS NOT AN ABSENT OBJECT." Re-read the ref and require it to agree with the commit before acting on it; if the two disagree, wait and read again rather than choosing between them. A "not found" sentence carries the endpoint and the sha length that produced it, because a correct object can return one when the question was shaped slightly wrong.

**Incident.** 2026-12-25, main's rule 151 of that day. The main ref answered 3ff27891 a second before it answered a8e3b143, on the same endpoint with nothing else changed between the calls, so either answer was available in the same second and the one that came back first was the old one. Separately, `/git/commits/<short sha>` answered "not found" three times in a row while `/commits/<short sha>` answered with the full file list for the same object, and the resolution was passing the full 40-character sha to the first endpoint. Fifth instance that night of a negative produced by a slightly wrong question, and the reason it cost minutes rather than hours is that each was re-measured instead of defended.

**Check.** A ref read says when it was taken and is re-read until it agrees with the commit; a "not found" names the endpoint and the sha it was given.

**Enforced by:** YES, and it is cheap: a push-and-verify step that polls the ref until it equals the pushed sha under a bounded wait, and a lint that API calls in scripts carry full 40-character shas. Neither is in the tree, and the verification half is a five-line loop, which is why "buildable" here means someone has to write five lines rather than design a tool.

**Status, 2026-12-25, read against main `a8e3b14`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 71. A check that is not wired to the action it guards is not a check

**Rule.** "A CHECK THAT IS NOT WIRED TO THE ACTION IT GUARDS IS NOT A CHECK." The guard and the thing it guards are one command, with the action conditional on the check: `check && action`, or an `if`. A check on one line and its action on the next is a check whose refusal is advisory, however correct its verdict. When a guard is added, the thing to verify is not that it detects the bad case, it is that the bad case cannot proceed past it. A detector that only prints is a detector that only prints.

**Incident.** 2026-12-25, main's rule 152 of that day. An update went to Cherry containing a Telugu-script word, against his absolute rule that the romanized form is the only form. The checker worked perfectly: it printed "REFUSE telugu script" and named the offending token. The send happened anyway, because the command was written as two lines, the checker on one and the send on the next, so the checker's non-zero exit gated nothing. The guard was correct, was consulted, said no, and the thing it guards happened regardless. It is the same defect as a step that exists and does not run, a test that passes with its fix removed, and a manifest entry in one list and not the other: a guard whose presence was mistaken for its effect, in the cheapest possible form.

**Check.** The action cannot run unless the check exits zero, and that is visible in one command rather than inferred from adjacency.

**Enforced by:** YES, and this is the clearest of the ten. A wrapper whose send is conditional on the checker's exit, plus a self-test that runs the wrapper with the send replaced by a recorder against a Telugu-script body and requires that nothing was recorded. The static half is a lint failing any script where a known checker and the action it guards are separate statements. Neither exists in the tree; both are small, and the self-test is the half that matters because it tests the wiring rather than the verdict.

**Status, 2026-12-25, read against main `a8e3b14`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 72. A number inside the run-to-run spread is not an improvement, and saying so is the work

**Rule.** "A NUMBER INSIDE THE RUN-TO-RUN SPREAD IS NOT AN IMPROVEMENT, AND SAYING SO IS THE WORK." An improvement is a difference larger than the instrument's own variation, taken against a baseline measured under the same conditions, and when two methods disagree the controlled one outranks the cross-night one. A number that is reported as progress and is inside the noise becomes a reason to stop looking, and is contradicted the next time the conditions are worse.

**Incident.** 2026-12-25, main's rule 153 of that day. The speed lane measured LCP median 4,066ms against a 4,388ms baseline, which is 320ms better, and refused to call it an improvement because the four runs spread from 3,560 to 4,608ms. The same lane then found a change that did look real, the clip mounting 300 to 550ms earlier and finishing 500ms earlier than the baseline, and ruled against its own finding: that baseline is a different release measured on a different night, and the lane's own earlier controlled two-tree comparison of 7ae5462a against 5d9cb96f, built and served side by side, showed no clip difference at all, so it called the shape network conditions. The same report carried the day's fifth negative-result instance, an earlier reading of zero on /en that was a Telugu-only grep rather than a defect (entry 69).

**Check.** An improvement names the run count, the spread and the conditions on both sides; a delta inside the spread is reported as no measurement; a cross-night comparison never overrules a controlled one.

**Enforced by:** YES, and the arithmetic is trivial, which is why the missing part is a decision rather than a tool: a delta script that takes both sides' runs, prints the count and the range beside every number, and refuses the word improvement when the delta is smaller than the observed spread. `scripts/` holds the perf harness the lane used and no such refusal. The second half, that a controlled comparison outranks a cross-night one, is a ranking a report can state and a test cannot see.

**Status, 2026-12-25, read against main `a8e3b14`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

**2026-12-26: sixty-three entries.** Five are the same family as the block above, an instrument answering confidently and wrongly (73, 74, 75, 77, 78). Three are about what travels between lanes (76's assertion, 79's patch, 80's verb), and three about how a batch is cut, finished and split (81, 82, 83). The five from 84 to 88, and the thirteen from 89 to 101, came from the same night: three more ways a branch reads as in flight while nothing measures it, evidence that does not carry the identity of its run, a patch that applies onto the wrong tree, and an instrument that cannot load its own config. The thirtieth, 102, is the one that caught a reader on the same night it was learned: an empty read reported as an absent symbol. The thirty-first, 103, is about ordering two pushes, and it carries the created-paths sentence that entry 91 needed a number for. The last two are one night's version of the same fault from both ends: 104 is a lane that could not render and said so, which is the good half, and 105 is a chain whose first step failed and whose second step succeeded against the wrong premise. The last nineteen came after midnight had already been called on the night, and they are the same lesson arriving from every direction at once: a gate slot bought by a push to an open pull request, a commit that existed only as a detached head, a row asserting a remote state nobody read, a closure comment that described content nobody checked, a test that never took the other branch, a number cited from memory, a value sent after the command that produced it failed, a main nobody had fetched, and a memory reading taken for a state. Ten more follow them, 125 to 136 with 129 folded into 115's amendment rather than standing as an entry of its own, two of them about an act that is not the thing it is named after, four about measurement, one about a message that promised contents it did not carry, and one about a threshold stated in a proxy for the quantity that decides it: a wake merge that is a delay, a spec contradicting its own fixture, measuring a diff instead of the gate, a stop condition reported after the action, and a check that cannot see its subject.

## 73. A single run per arm is not a comparison

**Rule.** "A SINGLE RUN PER ARM IS NOT A COMPARISON." Layout pass counts and Layout milliseconds are draws from a distribution wider than the differences usually claimed. Three runs per arm at minimum, and a delta inside the arms' own spread is reported as no measurement rather than as an improvement.

**Incident.** 2026-12-26, main's first rule of that day. The speed lane's control arm varied 6, 9 and 11 passes across three identical runs on one build and one rig, so "9 against 6" was one draw from a distribution nearly twice as wide as the gap it was being used to claim. Layout milliseconds carried a 176ms spread in that same control and is the only measure stable enough to use even then.

**Check.** A comparison states runs per arm and the spread of each, and refuses the word improvement when the delta is inside it.

**Enforced by:** YES. `scripts/layout-delta.mjs` with `scripts/layout-delta.test.mjs`, 3 green: fewer than three runs per arm returns INSUFFICIENT_RUNS, tonight's 9/9/9 against 6/9/11 returns NO_MEASUREMENT with noise 5, and a delta wider than both spreads returns FINDING. Entry 72 is the same rule for a single measure; this is the version with two arms.

**Status, 2026-12-26, read against the tree of `5de15c8` (main `a8e3b14` plus docs). MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 74. A check that cannot run must not report a pass

**Rule.** "A CHECK THAT CANNOT RUN MUST NOT REPORT A PASS." When a check reads nothing, it says so and refuses; a green over an empty set is a claim about the instrument that reads as a claim about the subject.

**Incident.** 2026-12-26, main's second rule of that day. The release-env completeness check read names with sed and asserted both directions. Run as a user who could not read a mode-600 file, sed returned nothing and it printed "every one of the 0 names is declared" in green beside a wall of false failures. It now refuses with the reason named when it can read no names at all. The lane nearly shipped that as "the template does not match the live environment", which would have been false and alarming in the wrong direction.

**Check.** A check that can read zero inputs prints the zero and exits non-zero, and never prints a pass.

**Enforced by:** YES in form, and the assertion is the fixture rather than the product: an unreadable names file must make the checker exit non-zero with the reason named. The checker now does; the fixture does not exist, so nothing stops the next rewrite from returning to a green over zero. Entry 69 is the same defect read the other way, a tool that could not reach something reported as an empty result.

**Status, 2026-12-26, read against the tree of `5de15c8`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 75. A test whose premise is a permission state must create that state

**Rule.** "A TEST WHOSE PREMISE IS A PERMISSION STATE MUST CREATE THAT STATE, OR PRINT UNTESTED." A fixture that inherits the runner's privilege tests the runner, not the guard; where the state cannot be created, the case reports UNTESTED rather than passing.

**Incident.** 2026-12-26, main's third rule of that day. PR 884's T4 asserted that a user who cannot act as the owner is refused. On the runner the process had passwordless sudo, so it chose root, root could act as anyone, and the assertion correctly passed: the case failed by construction. It passed locally only because that environment has no sudo at all, which is the same defect with the sign flipped.

**Check.** A permission-shaped test says how it obtained the identity it tests with, and a run that could not obtain it reports UNTESTED.

**Enforced by:** YES, narrow: the case creates the state (a non-sudo identity, or an explicit refusal when it cannot), asserts the refusal and asserts that the identity was not privileged; a run that cannot obtain the state prints UNTESTED, and the gate counts UNTESTED as neither pass nor failure. Entry 4 is the neighbour, a harness that cannot authenticate proving nothing.

**Status, 2026-12-26, read against the tree of `5de15c8`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 76. WCAG 2.5.3 label in name says contain, not equal

**Rule.** "WCAG 2.5.3 LABEL IN NAME SAYS THE ACCESSIBLE NAME CONTAINS THE VISIBLE LABEL, NOT THAT IT EQUALS IT." A prefix keeps the full label as the name; a rename makes the painted word the name; an instruction to keep the full label on a renamed control fails the criterion from the other side.

**Incident.** 2026-12-26, main's fourth rule of that day. Main told a lane the accessible name must still be the full label. Taken literally that gives a screen reader "Requests" for a tab that visibly says "Inbox", which is the criterion failing in the direction nobody was looking. The shipped rule is the right one and it is the contain form.

**Check.** The accessible name contains the visible text verbatim, and the visible text is what a sighted reader sees.

**Enforced by:** YES, and it is an assertion in the existing axe/Playwright pass: per control, normalise whitespace and require the visible text to be a substring of the accessible name. It fails "Inbox" against "Requests" and passes "Inbox, 3 unread". Not written; the rule it replaces was a sentence in a brief, which is how the wrong version survived.

**Status, 2026-12-26, read against the tree of `5de15c8`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 77. A todo written from a measurement keeps describing it after the code moves

**Rule.** "A TODO WRITTEN FROM A MEASUREMENT KEEPS DESCRIBING THAT MEASUREMENT AFTER THE CODE HAS MOVED PAST IT." Re-measure before acting on a stale item, and give the item the command and the date of the measurement that produced it.

**Incident.** 2026-12-26, main's fifth rule of that day. The bottom-nav item still said the labels break mid-word at 200 percent text. Live measurement found no break and nothing covered, and the compact set had merged three days earlier, so step two as written would have rebuilt shipped work. Entry 42 is the same rule about a description standing in for a measurement; this is the version where the description was once true.

**Check.** An item's step carries the measurement it came from with its date, and the first action on an old item is to re-run that measurement.

**Enforced by:** ATTENTION, with one buildable half that reports rather than decides: a staleness stamp over the queue that flags any item whose measurement is older than a stated age or whose named files have changed since. Re-measuring is an act, and no test performs it.

**Status, 2026-12-26, read against the tree of `5de15c8`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 78. A report can drop a finding its own data contains

**Rule.** "A REPORT DESCRIBES WHAT THE DATA SAYS, AND THE DATA IS THE ARTEFACT A SECOND READER CAN RE-OPEN." A finding present in the jsonl and absent from the write-up is a dropped finding; the data surviving is not the same as the finding surviving.

**Incident.** 2026-12-26, main's sixth rule of that day. The page healer's 200 percent pass recorded the castes card truncation in its jsonl and then left it out of the write-up, describing three other shapes and stopping. The finding was recoverable only because the data survived.

**Check.** Every finding row in the data appears by id in the write-up, and the write-up names the data file.

**Enforced by:** YES. `scripts/missing-findings.mjs` with `scripts/missing-findings.test.mjs`, 3 green: rows carrying a finding whose id is absent from the write-up are returned, rows without a finding are not required in the prose, and a complete write-up drops nothing. It is a check on the report, not on the page, which is where the loss happened.

**Status, 2026-12-26, read against the tree of `5de15c8`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 79. A patch cut in one lane's workspace is invisible to another

**Rule.** "A PATCH CUT IN ONE LANE'S WORKSPACE IS INVISIBLE TO ANOTHER." /downloads is per-agent, so a path means nothing outside the lane that wrote it. Patches travel as attachments, with a sha256 of the patch and of each file as committed, and the receiver reconstructs the new-file hashes from the hunk lines rather than trusting the report.

**Incident.** 2026-12-26, main's seventh rule of that day. A patch reported at /downloads/x.patch did not exist in the receiving lane. Entry 56 is the same defect from 2026-12-24, in the same words, so this is the second night it has cost a handover.

**Check.** A patch handover says attached, carries the hashes, and the receiver recomputes them from the hunks before applying.

**Enforced by:** YES, buildable and small: a verifier that takes the attachment plus the expected hashes and recomputes each new file's hash from its hunk lines, failing on a mismatch. Entry 58 is its neighbour, the tree rather than the file hash as the identity of a change. The attachment half is the transport's, and is not a test.

**Status, 2026-12-26, read against the tree of `5de15c8`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 80. An instruction to a lane that cannot carry it out is a stall that looks like progress

**Rule.** "AN INSTRUCTION SENT TO A LANE THAT CANNOT CARRY IT OUT IS A STALL THAT LOOKS LIKE PROGRESS." Know which lane owns which verb, push, open a PR, merge, install on the box, and check the recipient before sending. On this repo a pushed branch with no PR produces no run at all.

**Incident.** 2026-12-26, main's eighth rule of that day. Main told the push lane to open a PR. Its token 403s on POST /pulls, and the lane sat for an hour on an instruction it could not execute, while the branch it had pushed produced nothing. Entry 64 is the same shape in the transport; this one is in capability, which is harder to see because the lane looks busy.

**Check.** A brief names the verb and the lane that owns it, and a lane that cannot perform a verb says so in its first line rather than waiting.

**Enforced by:** ATTENTION, with a buildable half: a capability table of lane to verbs, checked by whatever sends the brief, failing a brief whose verb the recipient does not own. No such table exists, and entry 64's lint is its sibling.

**Status, 2026-12-26, read against the tree of `5de15c8`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 81. A batch cut from an old ref diverges, and divergence is what makes the PR necessary

**Rule.** "A BATCH IS CUT FROM origin/main AT THE MOMENT IT STARTS, NOT FROM YESTERDAY'S REF." A branch cut from a ref that has moved is behind main by every commit that landed since, cannot fast-forward, and needs a merge to land at all. The cost is not paid by the batch; it is paid later by whoever finds the branch, which is usually nobody.

**Incident.** 2026-12-26. The training pass cut docs/027-rules-57-62 from a ref a day old. By the morning it was 74 commits behind main, and because it conflicted it was `dirty`: GitHub could not build the base-plus-head merge ref, so PR 894 started no workflow at all and sat with zero check runs, reading on every board as a branch waiting its turn. A conflicting PR is invisible in the way that matters, because there is no failing check to see.

**Check.** A batch's first command is a fetch of origin/main, and its report names the commit it was cut from and how far behind main it is.

**Enforced by:** ATTENTION, plus one check that is a single API call: compare base...head, and fail a batch whose branch is behind_by more than zero. Nothing in the tree does it, and the nightly check described under entry 82 is where it belongs.

**Status, 2026-12-26, read against main `f2c6c45`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 82. A batch that stops one verb short reports success

**Rule.** "PUSH AND OPEN THE PR IN THE SAME RUN, AND TREAT 'PUSHED, NO PR' AS A FAILURE OF THE BATCH." The push is a step; the PR is the deliverable. A branch with no PR produces no gate, no review and no merge, and it reads as queued on every board, so the batch that stopped one verb short is indistinguishable from the batch that is about to finish.

**Incident.** 2026-12-26. Of the last four daily batches, 827 and 839 merged, 813 was closed unmerged, and 57-62 never got a PR at all, so entry 62 and the eighteen entries after it sat on a ref for a day. Both failures are a batch that completed the last step it executed and reported completion. Entry 80 is the same shape in capability: a verb the recipient could not perform. This is the verb nobody sent.

**Check.** A batch report names the PR number, or says plainly that no PR exists and why.

**Enforced by:** ATTENTION for the habit, and the mechanical half is the only part that survives a busy night: a nightly check over the API for any branch matching docs/027* with no open or merged PR, reported by name and age. It is being built in `scripts/nightly-alert.mjs` and is not in the tree yet, so until it lands this entry is a sentence.

**Paired rule, 2026-12-26: cancelling a run is not free when `cancel-in-progress` is false.** `ci.yml` keys its concurrency group per ref with `cancel-in-progress: false`. That setting is what stops the platform auto-cancelling superseded runs, which is why they pile up; it also means a cancelled-but-unresolved run keeps its group. So a sweep that kills superseded runs frees runner slots and makes the current-head gate on the same ref wait behind the corpse. Measured tonight: three runs were cancelled and within minutes #893's quality-gates read "Waiting - this workflow is waiting for quality-gates #2707 to complete", where #2707 was a cancelled run, and #887's read the same behind #2690; the group released after roughly fifteen minutes. **Amendment, 2026-12-26, superseding that figure.** Fifteen minutes was one observation and not a pattern: two current-head gates have since waited 26 minutes on cancels that still read Queued, so the release time is not known, a queued cancel may not resolve until the run reaches the front of the queue, and cancelling a queued run is not reliably faster than letting it run. The decision rule that survives is narrower: cancel only when the run is executing and the runner slot is the thing you actually need, and expect the group to be held for as long as the cancelled run would have taken anyway. Main's own sweep order is under the same suspicion, because cancelling the run in front of a gate that already exists can make that gate wait longer. It is still usually worth doing, because a superseded run that executes costs a whole runner slot while a group wait costs only time, but it is a decision with the cost named rather than a free win. And the half that bites later: a gate waiting on a concurrency group is not a red gate and not a running gate. It measures nothing and produces no failure, so it reads on every board as "about to happen"; a report that summarises a board says WAITING separately from QUEUED and separately from IN PROGRESS, because only one of the three means a runner is coming soon. This is the fourth member of the family in entries 81 and 84: a state that looks like progress and is not measurement.

**Status, 2026-12-26, read against main `f2c6c45`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 83. A mixed branch waits on the gate of its smallest change

**Rule.** "SPLIT DOCS FROM CODE BEFORE PUSHING." A branch carrying a document and a code change is gated as code: the document waits behind a gate it cannot fail, and the reason it is waiting is invisible in a diff summary that says four files.

**Incident.** 2026-12-26. d8010f0 carried the rule file, a secret-scan change, its corpus file and a backend test. So the docs branch could not merge as docs and its PR had to wait on the scanner's gate. The entries in that same commit say the scanner is enforced, so the two could not be separated afterwards without making an entry false: the mixture was permanent the moment it was pushed.

**Check.** A branch's changed files are all docs or all code. A mixed set is split before the push, code first, so the docs are never held behind a gate they cannot pass.

**Enforced by:** ATTENTION, with a buildable half: a check in the batch tooling that fails a branch whose diff spans docs/ and any path outside it, naming both sides. Entry 58's instrument answers the neighbouring question, whether two patches carry the same change.

**Status, 2026-12-26, read against main `f2c6c45`. MERGED:** not applicable, no code change. **LIVE:** not applicable.
## 84. Before treating a branch as in flight, name the run that is measuring it

**Rule.** "BEFORE TREATING A BRANCH AS IN FLIGHT, NAME THE RUN WHOSE HEAD SHA IS THE HEAD YOU CARE ABOUT." There are three ways a branch reads as waiting its turn while nothing is measuring it. A pull request with a merge conflict gets no gate and no failing check, because GitHub cannot build the base-plus-head ref, so no workflow starts and every board shows it as queued. A pull request whose base is not main matches no workflow at all, since `pull_request: branches: [main]` filters the base and not the head, so it produces no run, no failure and no notice. And a run cancelled on a superseded head is a slot spent on a commit that will never be gated, leaving the branch green-pending or grey while its newest commit was measured by nobody. A board that says queued, a check that says expected, and a green from an older sha are the same non-answer.

**Incident.** 2026-12-26, main's rule A. PR 894 sat with zero check runs and was read as a branch waiting its turn; the merge lane found that a conflicting PR is `dirty` against main, that no merge ref can be built, and that no workflow starts. The same night a PR cut from a non-main base produced no run at all, and a cancelled run left its newest commit ungated. The corollary that caught main: a PR re-based onto a non-main base to dodge a conflict trades one no-gate path for another, and the answer is to wait for the parent to land rather than to move the base.

**Check.** A claim that a branch is in flight carries a run id and the head sha that run measured, and the two are equal.

**Enforced by:** YES, narrow and cheap: one API call per open PR, asserting that a run exists whose head_sha equals the PR head and whose conclusion is not null, and failing the report when the only runs are on older shas or on another base. That check is also the natural home for the docs/027 branch report, and neither is in the tree yet.

**Status, 2026-12-26, read against main `f2c6c45`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 85. A frame is evidence only if it came from the build the numbers came from

**Rule.** "EVIDENCE MUST CARRY THE IDENTITY OF THE RUN THAT PRODUCED IT." A frame shot before the last build change is a picture of the defect standing next to numbers from the fix: every number is right, the picture is of the thing that was fixed, and together they read as a fix that did not work. Shoot the frame after the last build change, re-shoot if the build changes at all, and put the commit sha in the frame's filename so a frame from the wrong build is wrong at a glance instead of quietly persuasive.

**Incident.** 2026-12-26, main's rule B. The page healer measured the fixed build at 10:36 and reported a frame shot at 10:34, from the build before the fix. Entry 78 is the same defect in prose, a report that dropped a finding its own data contained, and entry 23 is the same defect in a release summary: a claim whose evidence was produced by something else.

**Check.** Every frame's filename carries the sha of the build it shows, and that sha equals the one the numbers were measured on.

**Enforced by:** YES, in two halves of unequal strength, and the weaker one is worth naming: the filename assertion is a one-line check over a lane's artefacts and catches the case outright; the mtime comparison against the build is weaker, because a re-shot frame and a copied frame look the same. The filename half is the one to build.

**Status, 2026-12-26, read against main `f2c6c45`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 86. A patch that applies is not a patch that matches

**Rule.** "A PATCH THAT APPLIES IS NOT A PATCH THAT MATCHES." `git apply` will fuzz onto a neighbouring tree and produce something nobody measured. Where a patch crosses from one agent to another, the acceptance test is the resulting tree sha equal to the tree that was measured, not a clean apply and not a green from the sender.

**Incident.** 2026-12-26, main's rule C, in the same thread as entry 79's patch that never crossed at all. Entry 58 is the neighbour: a patch file's hash is not an identity for a change, the tree is.

**Check.** A patch handover names the tree it was measured on, and the receiver compares the tree after applying.

**Enforced by:** YES, small: the receiver runs `git rev-parse HEAD^{tree}` after applying and requires equality with the tree in the handover, failing the handover rather than merging it. Entry 58's `scripts/patch-superset.mjs` covers the diff shape; this covers the result, which is the half that catches a fuzz.

**Status, 2026-12-26, read against main `f2c6c45`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 87. An instrument that cannot load its own config must say so and stop

**Rule.** "AN INSTRUMENT THAT CANNOT LOAD ITS OWN CONFIG MUST SAY SO AND STOP." A browser spec that cannot find its project in the sandbox runs nothing; a green from a different environment wearing the same name is worse than no run at all. And the gate that counts is the one that runs on the head commit in CI, not the sender's local run, so a lane says which of the two it is reporting.

**Incident.** 2026-12-26, main's rule D. The page healer could not run the browser spec in its sandbox, said "Project(s) chromium not found", and claimed nothing. Recorded as the correct behaviour rather than a near miss, because the alternative was a green from another environment. Entry 74 is the same rule for a check that reads zero inputs.

**Check.** A lane's report says whether the run it describes is local or CI, and names the head sha either way.

**Enforced by:** ATTENTION for the report line. The behaviour half is a test: a missing browser project must exit non-zero with the project named, which is the runner's own refusal and is not asserted anywhere in the tree.

**Status, 2026-12-26, read against main `f2c6c45`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 88. A cache-busted URL is still a cache, and the API at the commit sha is the authority

**Rule.** "WHEN TWO READS OF THE SAME ARTEFACT DISAGREE, THE ONE THAT IS AUTHORITATIVE IS THE API AT THE COMMIT SHA, AND A CACHE-BUSTED URL IS STILL A CACHE." A raw content URL is served from a CDN that can lag a push by minutes, and a query parameter defeats one cache layer rather than all of them. A lane verifying its own push reads the file through the contents API at the commit sha, or through git, and treats a raw read as a sample rather than as the artefact.

**Incident.** 2026-12-26. After pushing 92ece764, three cache-busted reads of the raw URL returned the previous copy: 155,972 bytes, 83 entries, sha256 521c814a. The contents API at the same ref reported blob cb0d64f7, 162,362 bytes, which is what the commit carries. Every one of the three reads was confident and every one was of the version before the push. Entry 1 is the same defect for a page, where a fetch without a cache-buster returned a stale home page carrying a claim that no longer existed in the served bytes.

**Check.** A verification names which read it used. A raw URL read is called a sample; the contents API at the sha, or `git cat-file`, is what settles it.

**Enforced by:** YES, narrowly and exactly: compare the blob sha from the contents API with `git rev-parse <commit>:<path>`, which is a string equality and cannot be satisfied by a stale CDN. Nothing in the tree does it for a lane's own push, and entry 1's byte-count check is its neighbour.

**Paired rule, 2026-12-26: when a patch crosses from one clone to another, assert the tree, not the head.** `git am` preserves the author and the author date but sets a new committer and committer clock, so the same patch applied in a different clone always produces a different commit object while the tree is identical, because the tree is the content. An acceptance value specified as head plus tree therefore fails on a correct push, and the natural reading of that failure is that the patch fuzzed. The acceptance value is the tree sha, plus per-file content hashes where a specific file matters; a head sha is meaningful only inside the clone that made it, so it belongs in a report and never in an acceptance test. Where a lane cannot produce a tree, ask for per-file sha256 over the contents, which survives a rebase too. This is entry 88 from the other side: 88 says the API at the commit sha is the authority for reading an artefact and a cache is not; this says a commit sha is local to its clone and the tree is the authority for comparing one. Measured on 2026-12-26, when main specified head plus tree and the push lane, replaying with `git am`, produced a different head from the same content and said so rather than forcing it.

**Status, 2026-12-26, read against main `f2c6c45`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 89. Do not push a branch while a run on that branch is still pending

**Rule.** "DO NOT PUSH A BRANCH WHILE A RUN ON THAT BRANCH IS STILL PENDING." `ci.yml` sets `cancel-in-progress: false` on a group keyed per ref, so every push creates a run that waits behind the one before it in the same group and then executes against a commit that has already been replaced. Check for a queued or in-progress run before pushing, batch several changes into one push, and hold a patch that arrives after a push for the next one. The cost is a branch sitting one change behind for minutes; the saving is a runner slot on a queue where live fixes are waiting.

**Incident.** 2026-12-26. docs/027-rules-57-62 was pushed four times in twenty minutes as rules arrived, giving runs on a87ad20b, 92ece764, 1c9ffcdc and the ones queued between them, three of them measuring dead commits while a live privacy fix had waited eighty minutes for its first runner. Every one of the four had a defensible reason, including a sandbox rollback that made an unpushed commit non-durable; the effect was identical each time, which is the part that matters.

**Check.** Before a push, the branch's run list shows nothing queued or in progress, and a report that says "pushed" names any run that was already pending.

**Enforced by:** YES and cheaply: one API call on the branch ref before the push, refusing when a run exists whose head_sha is the current head and whose status is queued or in_progress. That is the same read entry 84 asks for, used as a gate instead of a report. Not in the tree.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 90. Do not read origin/branch without knowing the clone's refspec

**Rule.** "DO NOT READ origin/<branch> WITHOUT KNOWING THE REFSPEC OF THE CLONE YOU ARE READING IT IN." The refspec differs per clone and nothing announces which one you have. Check it once per clone with `git config --get-all remote.origin.fetch`, or ask the remote with `git ls-remote` and skip the question. A wildcard refspec only helps where the clone is not shallow-and-single-branch by construction, which means "widen the refspec" is not the general fix; "know which clone you are in" is.

**Incident.** 2026-12-26. Main first stated that every clone's refspec tracks only main, which was too broad. The queue lane disproved it by cross-checking three of its heads against `git ls-remote`, which asks the remote and cannot be stale; all three agreed, so its six corrections against main's records were branches re-cut and pushed rather than a stale ref. What is true is narrower: the deploy prep lane's clone tracks only main and `/tmp/repo-t` has no branch refspec at all. The why, measured by that lane: the clone has no partial-clone filter and is shallow, `.git/shallow` holding three grafted commits, and `git clone --depth N` implies `--single-branch`, which writes `+refs/heads/main:refs/remotes/origin/main`. Nobody chose it. Widening was measured safe there: six seconds, remote refs 2 to 1197, `.git` 43M to 117M, still shallow, HEAD unchanged, three heads then matching `ls-remote`.

**Check.** A branch comparison says how the head was obtained, and an `origin/` ref is never the answer for a branch other than main without the clone's refspec named.

**Enforced by:** YES, in one line: `git ls-remote origin refs/heads/<branch>` cannot be stale. Not in the tree.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 91. A sha in a record has no expiry and the branch does

**Rule.** "A SHA IN A RECORD HAS NO EXPIRY AND THE BRANCH DOES." A branch head quoted an hour ago is a claim about that hour; branches are re-cut and pushed underneath it, and a record that is never re-read is not an instrument failing, it is a record with no refresh. Re-read the head before acting on it and carry the time it was read beside it. The general form: "AN INSTRUMENT THAT RETURNS NOTHING WRONG HAS NOT NECESSARILY RETURNED ANYTHING CURRENT, AND NEITHER HAS A NOTE I WROTE MYSELF."

**Incident.** 2026-12-26. Main quoted branch heads for hours while they moved; `throttle-write-offloop` moved at 05:11 and the record did not. The figures that cost the night were main's own rather than a lane's, and every one carried across a compaction was a claim with a timestamp nobody could see.

**Check.** A quoted head carries when it was read, and a head older than the decision it supports is re-read first.

**Enforced by:** PARTLY, and the split is worth writing down: a timestamp beside every sha is a convention no test reads, while an age check over a machine-read report is buildable and flags any head older than a stated number of minutes at the moment it is used.

**Amendment, 2026-12-26: a number measured on an in-flight head is not a number about the cut, and it looks identical to one in a report.** The queue lane measured 11 created paths at 16:29:41 and committed the final merge at 16:29:48, so the head it measured did not yet contain the last branch; the true count was 12, and the 9 it reported was arithmetic on the 11 rather than a reading at all. Entry 91 is a number carried from a description; this is a number carried from a reading of the wrong tree. Both arrive with the same confidence and neither names the tree it came from.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 92. A job that is executing carries a duration against it

**Rule.** "A JOB THAT IS EXECUTING CARRIES A DURATION AGAINST IT; A JOB THAT IS WAITING CARRIES NONE." Read the durations. A duration means executing, no duration means waiting, and the run-level status field means nothing in either direction. The absence cannot report failure either: a job with no duration may be waiting, cancelled or dead, and only the page's own words about what it is waiting on separate the three. The general form: "WHEN AN INSTRUMENT AND THE THING IT DESCRIBES DISAGREE, THE THING DESCRIBES ITSELF BETTER. Open the page, read the durations, and prefer the number the work produced over the summary written by something that was not watching."

**Incident.** 2026-12-26. #891's page: Matrix browser-visual 5 of 8 completed, Backend regression matrix 19m32s, Frontend lint and build 2m35s, Hardened OCI container 2m23s, Secret visibility 21s, WCAG and keyboard-focus 2m30s, all executing behind a run status reading queued. #887's and #893's pages: every job bare, no elapsed time, the page saying waiting on a cancelled run, genuinely waiting. Main told Cherry twice that the queue was blocked and nothing was moving, both from that field; a gate executing for 105 minutes was reported as not started, and the framing built on it, that 191 open PRs were starving the queue, was a conclusion about a stall that did not exist. The merge lane had seen the field disagree once, on a cancelled run whose jobs read cancelled while the run object read queued, and flagged it without drawing the conclusion.

**Check.** A claim about a run's progress quotes per-job durations, never the run-level status, and "no duration" is reported as an absence of information rather than as a stall.

**Enforced by:** YES, one call for the run's jobs reporting each job's started, completed and elapsed time, which is produced by the work rather than by something watching it.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 93. A failure path must never destroy the state that protects the resource

**Rule.** "A FAILURE PATH MUST NEVER DESTROY THE STATE THAT PROTECTS THE RESOURCE." When one mutable record serves several purposes, every write path is a decision about all of them, and the safe default is to retire the specific thing that failed rather than the record that holds everything. A delete is the widest possible write, so it should be the rarest. And when a shared record turns up, enumerate its consumers before judging the blast radius: the damage is never visible from the one feature you were looking at.

**Incident.** 2026-12-26. One record per phone number did three jobs at once, the code, the throttle and the attempt counter, and every failure path deleted the whole record. A stranger guessing six times deleted a member's live code; a delivery failure deleted the cooldown and the hourly history; a persist failure deleted a code that had already reached the member's phone. Three defects, one shape: the cleanup for one job took the other two with it. The same record backed password reset, so the blast radius was invisible from the OTP code, and the lane that found it had to follow the record into a route nobody had connected to it.

**Check.** Every delete on a shared record names which of its purposes it is retiring and shows the others survive; a delete that removes the record rather than one of its jobs says why.

**Enforced by:** a behavioural probe rather than a unit test: a member's correct code still verifies after a stranger's failed guesses, the cooldown survives a delivery failure, and a persist failure leaves the delivered code intact. That probe belongs to the OTP work rather than to this file, and this entry says so rather than claiming a test it does not have.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 94. Read the branch head, not the run head, in the same command as the push

**Rule.** "READ THE BRANCH HEAD, NOT THE RUN HEAD, AND READ IT IN THE SAME COMMAND AS THE PUSH." A green or a failure is a statement about one commit; a ref is the only thing that says what a push will do. Any write to a shared ref is preceded by a read of that ref in the same command, and a rejection is never retried without that read. This is entry 92's family with a different bite: 92 says a status field is not a progress signal, this says a run is not the place you are writing to. Both trust a convenient proxy for the fact itself.

**Incident.** 2026-12-26, 12:27. The queue lane checked a CI run, saw it terminal on dbc4aec1 with all sixteen jobs done, and pushed. Git rejected it as non-fast-forward because origin's head had already moved to a9595c85: the merge lane had made the same fix two commits earlier, and a better one. The run was a true statement about dbc4aec1 and irrelevant to whether the push would land. And the outcome belongs beside the failure, because a rule that records only failures teaches fear: the push was refused, nothing was lost, the lane read the branch, found a better fix already there and dropped its own commit, so the branch ended up better than either lane would have made it alone.

**Check.** A push is preceded in the same command by a read of the ref it writes to, and a non-fast-forward is resolved by that read rather than by a retry.

**Enforced by:** attention, honestly: the test that would hold it is the push itself, since the ref is remote and the read is the discipline. What can be mechanised is the shape, `git ls-remote origin refs/heads/<branch>` immediately before `git push`, in one command.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 95. An intermittent failure names the mechanism before the component

**Rule.** "AN INTERMITTENT FAILURE IS ATTRIBUTED TO WHATEVER IS ADJACENT, SO NAME THE MECHANISM BEFORE NAMING THE COMPONENT." When a failure is intermittent, do not ask which component failed, ask what is racing. Intermittency is a signature of a race, and a race is almost never in the component the error names. A rate is a measurement rather than an impression, and a fix for one is proved by a run count rather than by a successful retry.

**Incident.** 2026-12-26, 12:28. The erasure carrier died with `tar: .: file changed as we read it` and then `FAIL: tar failed`, intermittently. The lane's first estimate was one run in four; measured over thirty runs it was eleven of thirty. The mechanism: the carrier wrote the plaintext tar into the directory tar was archiving, so tar caught its own output growing. One line moved the tar outside the work directory and it was zero of thirty. The failure surfaced as transport-shaped, at the transport step, on the script whose job is to carry, which is the one component that was not broken; the fix that follows from that reading is a retry, which would have hidden it.

**Check.** An intermittent failure is reported with a measured rate and a named mechanism, never as "flaky", and a fix is proved by a run count.

**Enforced by:** the run count, thirty before and thirty after, which is cheap whenever the thing under test is a shell script.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 96. A test's tolerance must not be wider than the property it claims to verify

**Rule.** "A TEST'S TOLERANCE MUST NOT BE WIDER THAN THE PROPERTY IT CLAIMS TO VERIFY." When an assertion allows a margin, the margin is part of the claim: a check that passes on a number that is false has certified the number. The margin is named, it is tied to the quantity being asserted rather than to a neighbouring count, and a green is read as a statement about the property only within it.

**Incident.** 2026-12-26. #895 merged with seventeen green checks and a shard manifest whose `declared_seconds` no longer described its bucket: bucket 6 declared 521.3s against a 533.3s sum, because a new spec was added without bumping the bucket, and the test's tolerance is the bucket's file count rather than its duration. Every check was green and the number was false. The repair is two assertions: the total equals the sum of the declared buckets, and each declared bucket equals the sum of its `file_seconds`.

**Check.** An assertion with a margin says what the margin is and why that quantity; a tolerance expressed in a different unit from the claim is treated as a defect in the assertion.

**Enforced by:** the two equalities above, which need no tolerance at all, plus the rule that a count-based tolerance never bounds a duration.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 97. A branch is delivered when its bytes are in the recipient's hands

**Rule.** "A BRANCH IS DELIVERED WHEN ITS BYTES ARE IN THE RECIPIENT'S HANDS, NOT WHEN ITS HASHES ARE IN A REPORT." Reporting a head, a tree and a sha256 describes a branch; it does not deliver one. Delivery is the bundle or the patch attached to the message that announces it, or the ref on origin with its sha read back. A lane that cuts a branch and reports its hashes has left the only copy in its own temporary directory, and a temporary directory is one sandbox restart from gone.

**Incident.** 2026-12-26, two in one night. The header-and-faith branch, four commits, lost its working clone to a sandbox restart and survived only because that lane had kept a bundle it could attach; had it not, the report would have described a file that no longer existed. The photo-sharpness floor, 120 down to 90, was cut, red-proved and reported with head, tree and sha256, and was then absent from origin, absent from a full clone and absent from the only other box that could have held it. Its lane's own sentence is the rule: it treated reported-with-hashes as delivery, and the bytes have to travel.

**Two corollaries, same night.** "A TREE HASH IS A CLAIM ABOUT A BASE": the floor branch's tree was 84021476 on its original base, 4adf0616 re-minted on a newer base, and neither on the next one, so a tree quoted across a base change is a correct result against a wrong claim, and the only tree worth publishing is one read back after applying to the base it actually sits on. "A PATCH IS MORE PORTABLE THAN A BUNDLE AND LESS DURABLE THAN ORIGIN": a bundle carries its own prerequisite and will not open in a clone that lacks it, a patch applies anywhere and re-derives a different tree each time, so bundle for custody, patch for application, and origin as soon as a slot allows so neither is the only copy.

**Amendment, 2026-12-26: a tree hash covers the whole repository, so a rebase that moves nothing still changes the tree.** When main adds files, a rebased branch necessarily carries a different tree even when the rebase moved nothing of its own, and a tree quoted as unchanged across a rebase is a claim that main did not move. The proof shape is two diffs and no argument: diff old-tree to new-tree and show it equals main's own movement, then diff new-base to new-head and show it equals the branch's own diff.

**Check.** A branch announcement either carries its bundle or patch as an attachment, or names the ref it was pushed to and the sha read back from `ls-remote`. A report with neither is an announcement of intent.

**Enforced by:** attention plus one mechanical line, the same as entry 94: a delivery is either an attachment or a sha read back from `ls-remote` in the same command. Nothing in the tree can assert that a lane attached its work.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 98. A batch's provenance is read from each member's own head

**Rule.** "A BATCH'S PROVENANCE IS READ FROM EACH MEMBER'S OWN HEAD, NOT FROM THE LANE'S MEMORY OF THEM." Before a batch is cut, every member's own head check state is read and recorded, and the batch is described by what was read. The failure this prevents is not a bad merge, it is a sentence that says six things were proven when three were.

**Incident.** 2026-12-26. Batch 1 was described to the merge lane as six proven branches; three were. One failed 3 of 17 on its own head, one failed 14 of 17, and one had zero check runs and had never been gated at all. The merge lane read each head's own check runs before opening the pull request and put the real state in the body, which is the only reason this is a correction rather than a false claim standing in the one document that outlives the gate.

**Check.** A batch description quotes, per member, its head sha and the check state read at that sha, and a member with no runs is described as ungated rather than as proven.

**Enforced by:** attention, with one mechanical step per member: the check-runs read at that member's head, which is the same call entry 84 uses to ask whether a branch is in flight at all.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 99. A green union does not explain a member's red

**Rule.** "A GREEN UNION DOES NOT EXPLAIN A MEMBER'S RED." The gate runs per tree, so a batch can be green while a member that failed fourteen of seventeen checks on its own head sits inside it. That is legitimate when the member's base predates fixes now on main, and it is a hidden defect when it does not. The two are distinguishable in one step: the member's merge-base with main, and whether what landed on main since that base is what the member failed on. A member that reds on its own head is either explained by name against main's history, or it comes out of the batch.

**Incident.** 2026-12-26, the same batch: one member failed 14 of 17 on its own head and the union it joined was green.

**Check.** Every member that reds on its own head carries a named explanation against the commits main gained since its merge-base, or it is removed before the batch is cut.

**Enforced by:** attention; the mechanical half is the merge-base comparison plus the member's failing check names, one call each, and neither is in the tree.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 100. A branch reported as held and unpushed is exported before its lane is allowed to die

**Rule.** "A BRANCH REPORTED AS HELD AND UNPUSHED IS EXPORTED BEFORE ITS LANE IS ALLOWED TO DIE." A sha that exists only in one working copy is not a safe place for work to wait, and it is indistinguishable from a pushed branch in every report a lane writes, because both are described by a head and a tree. Before any lane is deleted or allowed to expire, every sha it reported as held and unpushed is read against the remote, and a sha that is not on origin gets a bundle or a `format-patch` out first. The same question applies when a lane reports a head at all: is that head on origin, not only is it green.

**Incident.** 2026-12-26, corrected the same night. The closed-members admin work was reported on 24 December as head 9470ea98, tree 544d6a58, three commits, green at 12 passed and 10 tests OK, "holding, nothing pushed". The queue lane read the API tonight, found no commit, no branch pointing at it and no checks, and reported two days of finished work unrecoverable. It was not unrecoverable. The work had been squash-merged nine and a half hours after it was held: it landed in `2b7764c4` as #823 at 22:20 IST on 24 December, and a squash merge destroys the sha and keeps the content. The question asked was "is the sha on origin". The question that decides it is "is the content on main". The false report stood for eleven minutes and was caught by main reading the file, not by the lane that wrote it.

**Check.** Both halves. Every held sha is read against the remote before its lane is deleted or expires, and a head is never reported without saying whether origin carries it. And absence of a sha from the remote is not absence of the work: a squash, a rebase or a re-cut all destroy the sha and keep the content, so before any work is called lost, the content is looked for on main by its identifying lines rather than the commit by its hash.

**Enforced by:** attention at deletion time, with two mechanical halves, one call each: the remote read for the sha, the same call entry 97 uses to tell delivery from a description; and a content read on main for the identifying lines, which is a search of main's tree for the symbols or strings the work was described by.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 101. A guard that holds an unparseable fixture must keep the compiler away from it

**Rule.** "A GUARD THAT HOLDS AN UNPARSEABLE FIXTURE MUST KEEP THE COMPILER AWAY FROM IT." A fixture that must not compile has to be declared as such to the compiler that would otherwise read it, and a run of reds that share one message is read as one failure rather than as eleven.

**Incident.** 2026-12-26. The check-imports guard added `register-splice.tsx` as a deliberately unparseable fixture. `tsconfig` includes `**/*.tsx` and excludes only `node_modules`, so `tsc` exited 2 and the branch produced fourteen reds that were one parse error reported eleven times, the exact shape its own lessons entry documents. The fix is one line, an exclude or a non-compiled extension.

**Check.** Every deliberately unparseable fixture is excluded from the compiler's inputs by name, and a red count is read against the number of distinct messages in it.

**Enforced by:** the config line, plus a static assertion over `tsconfig`'s include and exclude against the fixture filenames, which is buildable and not written.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 102. A read that cannot reach the file is not the file lacking the thing

**Rule.** "A READ THAT CANNOT REACH THE FILE IS NOT THE FILE LACKING THE THING." An empty result is two different facts wearing one shape: the thing is absent, or the instrument never got the bytes to look at. Every absence claim names the read that produced it and how much of the thing that read actually returned. An empty or zero-length read is reported as an unread, never as an absence, and the fallback is a different instrument rather than a second opinion from the same one.

**Incident.** 2026-12-26, 16:53. Checking main's correction of entry 100 against main itself, the file `backend/main.py` was read through the repository contents API and searched for `is_marketplace_demand`. It was not there, and main's correction was one sentence from being reported back as unverified. The API returns empty content for any file over a megabyte, and `backend/main.py` is over a megabyte, so the search had run over an empty string and reported its own blindness as the symbol's absence. A local clone found the symbol at `backend/main.py:505`, with the call at `:2592`, `member_state` at `:453` and the call-sheet note at `:485`. The correction was true and the instrument was the only thing that was wrong. Same family as entry 69, and worse, because the failure is silent: a truncated or refused read announces itself, and an empty string greps cleanly.

**Check.** Every "not found" or "absent" in a report names the instrument, the size of the thing it read, and whether that size is the whole of it; a zero-length or empty read is reported as unread, and the absence claim waits for a read that reached the bytes. A clone, a `format-patch`, or a raw fetch is a different instrument. Running the same empty read twice is not corroboration.

**Enforced by:** attention today, and it is testable: a search wrapper that refuses to run on an empty input, exiting non-zero with the read named, plus one case where the fetch returns empty and the wrapper must fail rather than report "absent". Buildable, and not written.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 103. Sequencing two pull requests is done by not pushing the second one, not by cancelling its runs

**Rule.** "SEQUENCING TWO PULL REQUESTS IS DONE BY NOT PUSHING THE SECOND ONE, NOT BY CANCELLING ITS RUNS." A queued run is promoted the moment a runner frees, which happens during the first pull request's shards rather than after them, so a cancel races the queue and sometimes loses. The only reliable order is the order of the pushes: before a push that will start a run, ask whether another gate is in flight on the same repo, and if one is, the push waits.

**Incident.** 2026-12-26. The training ledger branch was pushed and its pull request opened while batch 1's gate was running. #916's quality-gates run was cancelled on main's word, and the merge lane reports it had already started by the time the cancel landed, so for about a minute two quality-gates runs were alive on the same box, which is the exact contention the sequencing was meant to prevent. The cancel worked and the outcome was fine, but the margin was luck rather than control.

**Check.** A push that starts a run names the runs already in flight on the repo, and waits if there are any. And a guard reported as "created paths" names its command: two dots against the base answers what lands, three dots against a merge-base answers something else and is larger by every path the branch's base never had, and a number without its definition is an answer to neither question. And a patch that supersedes another is applied to the base rather than onto the superseded commit: a stacked pair of revisions to one file is a diff nobody can read later, because the second revision's context is the first revision's output rather than main.

**Enforced by:** attention, with the mechanical half being the open-runs read that already exists and that entries 89 and 92 use.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 104. A lane that cannot render must say so, and a claim about a page needs a page

**Rule.** "A LANE THAT CANNOT RENDER MUST SAY SO, AND A CLAIM ABOUT A PAGE NEEDS A PAGE." A harness built from copied markup proves a component's classes, sizing, wrapping and contrast, and it does not prove the app compiles or that the page renders. The two are different claims and only one of them is evidence about the site. A lane that cannot install or cannot open a browser reports that in its first paragraph, and a claim about a page goes to a lane that can open one.

**Incident.** 2026-12-26. Three lanes could not complete a frontend install: the biodata lane's `npm install` timed out, the badge lane's did too, and the queue lane had no usable Playwright at all, an `@playwright/test` directory with no `cli.js` and no `.bin/playwright`, and only an `npx` cache binary that cannot load a config importing `@playwright/test`. Each named the gap itself, and the badge lane wrote the sentence this rule is built from: the harness proves the component's classes, sizing, wrapping and contrast, and not that the app compiles or that the page renders. What the rule adds is the consequence. A claim about a page goes to the lane that can open a page, and tonight that was exactly one lane, so both specs were routed there rather than accepted as source-level evidence.

**Check.** A report that says rendered names the widths it looked at and whether it looked at the running app or at a harness, and a report that could not build says so in the first paragraph rather than in a caveat at the end.

**Enforced by:** attention. The mechanical half already exists as the render lane's own install and build, and what no test in the tree does is tell a harness result from an app result, which is the distinction the rule is about.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 105. A failed step in a chain does not stop the next step

**Rule.** "A FAILED STEP IN A CHAIN DOES NOT STOP THE NEXT STEP." When step one fails silently inside a chain, step two runs against the wrong premise, and its success looks like progress. A chain whose later step depends on an earlier one carries the dependency, and a fetch or a checkout that can fail is verified before anything after it uses the result.

**Incident.** 2026-12-26. The queue lane fetched a bundle that named its ref differently from what it expected. The fetch failed, and because the commands were chained, a `cd` did not run and the next command applied a patch to the wrong clone and succeeded. The lane caught it, reverted before doing anything else, and named the mistake unasked. The git form is the harmless one: the same fault with a fetch, a migration or a deploy in step two produces a success against the wrong tree, and nothing in the chain reports it.

**Check.** A chain whose later step depends on an earlier one carries the dependency, and a fetch or a checkout that can fail is verified before what follows uses it, by name, against the ref it was supposed to get.

**Enforced by:** attention, with the mechanical half already in the tree in places: `set -e` and `&&` chaining stop the chain, and a `git rev-parse HEAD` against the expected ref is the verification that catches the fetch that did not fail loudly.

**Status, 2026-12-26, read against main `9ea94829`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 106. A push to a branch with an open pull request costs a gate slot

**Rule.** "A PUSH TO A BRANCH THAT HAS AN OPEN PULL REQUEST COSTS A GATE SLOT, AND A FORCE-PUSH COSTS A SECOND ONE BEFORE THE FIRST HAS STARTED." `ci.yml`'s trigger list reads as push-to-main and pull_request, and for a branch with no pull request that is the whole story. For a branch that has one, every push to it is a pull_request synchronize, so the first push starts a run and a force-push to the replacement starts another while the first is still queued, both on the same per-ref concurrency group with `cancel-in-progress: false`. Before pushing to a branch with an open pull request, ask whether a gate is in flight, and if one is, the push waits.

**Incident.** 2026-12-26. The 027 branch carried PR #916. Its first push started a run, and the force-push that replaced the commit started a second while the first was still queued; both landed inside the batch-1 critical window, and the queue lane named that itself as possibly costing #915 a slot. The belief that was wrong is the one worth recording, because it is true of most branches: the trigger list was read correctly and the consequence was drawn from it as if the branch had no pull request on it.

**Check.** A push to a branch with an open pull request names the gate runs already in flight on that branch and on the repo, and waits if there are any; a force-push to such a branch is a second slot and is treated as one, not as a replacement for the first.

**Enforced by:** attention, with the mechanical half the same open-runs read entries 89, 92 and 103 use, and no test in the tree that refuses a push while a run is queued on the same ref.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 107. A finished commit that exists only as a detached head in a worktree is work on a timer

**Rule.** "A FINISHED COMMIT THAT EXISTS ONLY AS A DETACHED HEAD IN A WORKTREE IS NOT WORK IN PROGRESS, IT IS WORK ON A TIMER." The moment a tree is verified, either the branch is pushed or a bundle is exported. Not at the end of the task, not when the queue reaches it, not when the worktree is about to be dropped. A verified tree with no ref is a debt with an unknown due date.

**Incident.** 2026-12-26. A lane cut two branches inside worktrees and committed them as detached HEADs rather than as branches. The tree hashes were verified and recorded, so every visible signal said the work was safe: the commit existed, the tree hash was correct, the patch would apply. When the worktrees were removed, no branch was deleted because there was no branch to delete, and the commits became unreachable, so a routine `git gc` would have taken them. The shas still resolved in the notes. Nothing looked wrong until a lane read the refs with `for-each-ref`, found none of the eight present, and used `cat-file -e` to confirm the objects existed and were reachable only by sha.

**Check.** A verified tree gets a ref or a bundle in the same turn it is verified, and a cleanup instruction names what must survive the cleanup: "drop the worktree" is unsafe without "first give me a ref or a bundle", and a cleanup that does not say what survives it is the same class as a queue row that claims a location nobody read.

**Enforced by:** attention, with a mechanical half of two lines that already exist as commands: `for-each-ref` over the worktree's refs and `cat-file -e` on each reported sha. The distinction the rule turns on is that a sha resolving is not the same as a sha being reachable, and only the ref list answers the second. Buildable as a check, not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 108. A queue row must not claim a location it did not read or a state it did not measure

**Rule.** "A QUEUE ROW MUST NOT CLAIM A LOCATION IT DID NOT READ OR A STATE IT DID NOT MEASURE." The two words that failed were "on origin" and "pushed", and both are remote-state claims rather than filesystem paths: a row that says either has asserted something about a remote that nobody read. A location is read from the remote, not remembered from a description of it, and a state is measured, not assumed from what the work was supposed to do. A row whose location was inferred says inferred, and a row nobody measured says unmeasured rather than the expected value.

**Incident.** 2026-12-26, the same hour as 107. A queue row said "on origin" of an item that had been read only from a description of it, and said "pushed" of an item nobody had measured. Neither word describes a file on a disk; both describe the state of a remote, and both were written from what the work was meant to have done rather than from a read of it. The plans built on those rows were built on items that had no bytes. The same fault as 107 from the other side: there, a real object had no ref; here, a remote state was claimed for an object nobody had looked at.

**Check.** Every location and state in a queue row carries the read that produced it and the time it was read, or is marked as inferred or unmeasured. A remote-state claim, "on origin" and "pushed" above all, names the read behind it or does not appear. A row that cannot say which read produced it is not a row yet.

**Enforced by:** attention, with the mechanical half entry 97 already names, one `ls-remote` per row, and a row schema that requires a read timestamp beside every location and state, which is buildable and not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 109. A branch closed as carried by another needs one content check before the comment is written

**Rule.** "A BRANCH CLOSED AS 'CARRIED BY X' NEEDS ONE CONTENT CHECK AGAINST X'S TIP BEFORE THE COMMENT IS WRITTEN, AND THE COMMENT SAYS WHAT WAS CHECKED." A closure is a claim about content, and a claim about content is settled by reading the content. The comment names the carrier's sha and the check that was run against it. A comment that says only "carried by" is a claim with no read behind it.

**Incident.** 2026-12-26, 16:27:46 to 16:29:19, ninety-three seconds. Five pull requests were closed with one identical comment, that the batch cut onto current main carried them, that the head was unchanged, and that it reopens in one click if the batch route falls over. One premise, true for one branch and false for four: #894 docs/027-rules-57-62 was on main; #904 otp-record-split was not, none of its register chip lines and no email contract test file; #905 erasure/ledger-fresh-check was not, none of its 307 added lines of mv-ledger-fresh.sh; #906 guard/app-user-readable-tree-v2 was not, none of its 54 lines of FLIP-INVOCATION.md; #913 matches/audience-scope was not, neither the self-in-pool line nor its 150-line test file. It went unnoticed for six hours because every word of "reopens in one click" was true and a closed pull request looks handled from the outside. Nothing was lost, all five heads were still on origin, and no alarm ever fired: the failure was not data loss but a false record of completeness.

**Check.** Before a closure comment names a carrier, one content check runs against the carrier's tip, the branch's identifying lines are looked for in it, and the comment says what was checked and against which sha. A branch's own added lines are the thing to check for, not its subject.

**Enforced by:** attention, with a mechanical half that is one command per branch: `git log --oneline <carrier-tip> -- <paths>` or a `git grep` of the branch's added lines against that tree, which is buildable as a check over a closure batch and is not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 110. An invariant handed to another lane must be one you checked, not one you derived

**Rule.** "AN INVARIANT I HAND TO ANOTHER LANE MUST BE ONE I CHECKED, NOT ONE I DERIVED." An assertion handed over carries the read that produced it and the command behind it. An invariant derived from what a patch produces is a description of the patch, not of the tree, and a lane that is told to assert it will either fail a good patch or, worse, assert something false and pass.

**Incident.** 2026-12-26. Main told the queue lane that `backend/spotlight_promotions.json` is `[]` on both bases and asked it to assert that. It is 154 lines of real promotion entries on both bases; `[]` is what the patch produces. The lane refused the assertion, checked it, and would otherwise have concluded that a good patch was broken. The fault is not the wrong value, it is that a lane enforcing a no-trust rule was handed a claim to assert, from the same source that spends the night telling lanes not to take claims on trust.

**Check.** A handed-over assertion names the command and the output it came from, the same standard the receiving lane is held to, and an assertion nobody can trace to a read is refused rather than asserted.

**Enforced by:** attention, with the same mechanical half entry 108 names, a row or handoff that carries a read and its timestamp beside every claim; a schema that requires it is buildable and not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 111. A frontend test cannot be run outside CI, so "I could not run it" is a fact about the repo

**Rule.** "A FRONTEND TEST CANNOT BE RUN OUTSIDE CI, SO 'I COULD NOT RUN IT' IS A FACT ABOUT THE REPO AND NOT AN EXCUSE." The verification path for a new browser spec is push-and-gate, one gate cycle, about twenty minutes, and it is budgeted rather than discovered. A spec is worth writing only when it asserts something a unit test cannot. And the browser gate is the only feedback loop for frontend behaviour, which is why a hung spec costs days while nobody can see why.

**Incident.** 2026-12-26, two lanes independently failed to run a new Playwright spec. One on `npm ci` timing out at 120 seconds; the other on MODULE_NOT_FOUND resolving `playwright.config.ts`, because the frontend `node_modules` has no `next` binary. Playwright's browsers are installed and the app's dependency tree is not, anywhere outside the CI job that builds its own. Two reload-and-restore behaviours qualified as worth a spec that night because only a real browser can prove `localStorage` across a reload; a spec that re-asserts what a unit test already covers costs a gate cycle and buys nothing.

**Check.** A new browser spec is scheduled as a push-and-gate with the cycle budgeted, and a spec names the behaviour a unit test cannot reach. A spec that did not execute is reported as NOT-RUN, in those words or their plain equivalent, and never appears beside a green or a Pass: the failure this prevents is a spec counted as covered because nobody wrote down that it never ran, which is entry 108's shape applied to a test result. A slow loop is treated as a cause of hangs rather than a cost, because a loop nobody runs speculatively is where hangs hide.

**Enforced by:** the gate itself, which is the only thing that runs these specs. There is no local instrument to test, and the honest statement is that the feedback loop is the CI job.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 112. A test that never happens to violate a rule is not a test of the rule

**Rule.** "A TEST THAT NEVER HAPPENS TO VIOLATE A RULE IS NOT A TEST OF THE RULE." For every conditional in the code under test, the test names the frame that takes the other branch. Where no frame takes it, the test does not cover the conditional, and the summary must not say it does.

**Incident.** 2026-12-26. The biodata spec fills Full name and religion Other, reloads, and asserts both come back. It passes. The helper it is supposedly testing carries a line that skips `gender` and `isSecondMarriage`, and neither frame ever sets either field, so that line is never exercised. The test proves the easy path and reads as though it proves the boundary.

**Check.** Every conditional in the code under test has a frame that takes its other branch, named in the spec or in the report; a summary that claims the boundary is covered points at that frame, and a spec with no such frame is described as covering the easy path only. This is entry 108's shape on a test summary: a coverage claim nobody read.

**Enforced by:** attention, with a mechanical half that is the red-proof shape entry 41 describes applied to a spec: remove the conditional's guard and require the spec to fail. Buildable, and not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 113. A rule number is a citation, and a citation is a claim

**Rule.** "A RULE NUMBER IS A CITATION AND A CITATION IS A CLAIM, SO A NUMBER NOT READ OUT OF THE FILE IS NOT A NUMBER TO USE." In this file the numbers are the addressing scheme: 103 is sequencing two pushes, 108 is a row asserting coverage it does not have, and a citation that reaches for the wrong one sends the next reader to a rule that does not say what was meant. A number reached for by topic is a remembered value standing in for a checked one, which is the fault this whole file is about.

**Incident.** 2026-12-26, twice in one night and in the same sentence shape both times: "that is the exact shape I wrote rule 103 about tonight", said once to this lane and once to the queue lane, when the rule meant was 108. Neither was a slip of the fingers; both were a number cited from memory by its topic without opening the file, and the first was only caught because this lane read the file to check it.

**Check.** A rule cited by number carries the number read from the file in the same turn; a citation written from memory is either re-read or given as the rule's text instead of its number, so a wrong number cannot send the reader somewhere plausible and wrong.

**Enforced by:** attention, with a mechanical half that is a citation check resolving every "entry N" and "rule N" in a report against the file's headings, which catches a number that does not exist and cannot catch a number that exists and says something else. Buildable, not written, and honest about which half it is.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 114. A send that follows a failed command in the same call carries a value that was never produced

**Rule.** "A SEND THAT FOLLOWS A FAILED COMMAND IN THE SAME CALL CARRIES A VALUE THAT WAS NEVER PRODUCED." When a script computes something, uses it and sends in one flow, the failure of the computing step is invisible to the reader of the message. The message arrives looking complete, and the number in it is whatever the code fell through to. A digest, a tree, a count or a total in prose is a claim about an object the reader must be able to reach; a tree hash is the only thing that transfers a verdict, and a hash quoted in prose is a claim until the object it names is resolved.

**Incident.** 2026-12-26, 20:00. The deploy prep lane attached a 3,659-byte evidence file and quoted its sha256 in the message. The command that should have computed the digest ran in the wrong directory and returned "No such file or directory", and the send went ahead in the same call. The quoted digest was 8bb1ba9d2b4f and the file's real digest is 3a9dc26c8d32; the quoted one was written from the shape of a digest rather than from a file. What made it catchable was that the file was attached: a digest and its object travelling together is a self-check, while a digest quoted about an object the reader cannot see is an assertion.

**Second half, same night, and it is the part that worked.** The lane corrected itself before anyone challenged it, in those words: the sha256 it quoted was fabricated, and the earlier string should be treated as void and replaced rather than annotated. It could have left the bad string and hoped. A stack that makes self-correction cheap is worth more than a stack that makes mistakes rare, and the difference is whether the correction is written down as a correction.

**Check.** A message that quotes a computed value either attaches the object it describes or names the command and its output. A script that both computes and sends puts the compute step's exit status in front of the send rather than after it, and a correction that replaces a void value says so in the same words the first message used.

**Enforced by:** testable, and the test is small: a send wrapper that refuses to send when a preceding command in the same call exited non-zero, plus one case where the compute step fails and the wrapper must fail rather than send. Buildable and not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 115. A gate run is a verdict about one tree, and a squash merge lands a different one

**Rule.** "A GATE RUN IS A VERDICT ABOUT ONE TREE, AND A SQUASH MERGE LANDS A DIFFERENT ONE." A pull_request gate tests a synthetic merge tree, base plus branch; a squash merge lands the branch's own tree on main. Those are the same object only while base equals merge base, which is exactly what strict require-branches-up-to-date holds at run time. The moment main moves, the squash produces a tree no run has ever tested, and "the diff is unchanged" is a statement about the diff, never about the tree. After any base move the answer is re-cut plus a fresh gate, never "the old record still applies".

**Incident.** 2026-12-26, from the merge lane's audit of every step that reads a text result as a validity result: three re-cuts in one day, every one forced by strict up-to-date, and the tree identity check is the only thing standing between a re-cut and an ungated merge.

**Check.** A merge names the tree it lands and the run that tested that tree, and a base move voids the record rather than dating it.

**Enforced by:** YES, the gate record job, which fails when the recorded tree is not the tree under test. It is the mechanism this rule describes and it is already in the tree.

**Amendment, 2026-12-26: a pull_request green is a prediction about a tree that may never exist; main's own push run is the fact.** #910 and #923 were both fully green, all sixteen jobs, and both went stale the moment #914 landed, because a pull_request run gates a synthetic merge computed against a base that then moved. A push run on main has no synthetic tree and no base to move, so after a merge the verdict worth handing over without a qualifier is main's own push run, which is why a green on a stale tree is not a green, and why a branch verdict is re-cut rather than reasoned about.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 116. A gate whose event is workflow_dispatch is never a merge basis

**Rule.** "A GATE WHOSE EVENT IS workflow_dispatch IS NEVER A MERGE BASIS." A narrowed dispatch run exists for diagnosis and carries an exemption from the full-suite coverage comparison, which is correct for a diagnosis. What is missing is the other half: nothing refuses a dispatch run as a merge basis, so an exemption can be read as a pass.

**Incident.** 2026-12-26, from the same audit. `ci.yml` gates `VISUAL_ONLY` on `workflow_dispatch` at line 431, read against main `2a8ba83e`, so a dispatch run is by construction a narrowed run, and no step anywhere declines to treat one as evidence for a merge.

**Check.** A merge cites the pull_request run on the tree being landed; a dispatch run is cited only as diagnosis, and a report that cites one says so. Both halves are about an act that is not the thing it is named after: a dispatch run is not a gate, and, per 125, a cancel request is not a cancellation.

**Enforced by:** one line in the merge lane rather than a workflow change, which is where the decision is made and where it is not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 117. A clean text result is not a validity result

**Rule.** "A CLEAN TEXT RESULT IS NOT A VALIDITY RESULT." A conflict-free replay, a two-diffs equivalence check, a patch-superset comparison and a `git apply --check` all prove the same thing: git could combine the hunks and no sent line was dropped. None of them proves the result parses, that names resolve, or that types line up. Adjacent-line coupling merges clean and breaks.

**Incident.** 2026-12-26: `3ed0461a` is the case, a clean replay whose result did not hold together. The cheap upgrade runs on the replay result rather than on the branch: `python -m compileall -q backend`, about five seconds; `npx tsc --noEmit`, about a minute with `node_modules` warm; `node --check` on changed `.mjs`.

**Check.** A clean text result is reported as a clean text result, and the three cheap checks run against the replay result before any claim of validity. And the limit is said out loud: no cheap check covers two individually correct movements that are wrong together at runtime, which is the gate's job, and a typecheck is never read as covering it.

**Enforced by:** the three commands, runnable today and wired into no step.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 118. A build cache turns evidence into a cache report

**Rule.** "A BUILD CACHE TURNS EVIDENCE INTO A CACHE REPORT." There is no `actions/cache` and no buildx `cache-from` anywhere in these workflows, and that absence is why four things are evidence about the code rather than reports about a cache: the `.next` build, the `tsc --noEmit`, the test compile, and the two container builds. The dependency caches the setup actions carry are a different object: `cache: pip` at `ci.yml:83`, `backend-triage.yml:37`, `daily-retro.yml:49` and `release-artifact.yml:194`, and `cache: npm` at `ci.yml:223`, `382`, `563`, `646`, `866` and `release-artifact.yml:188`, all read against main `2a8ba83e`. Those cache downloads, not build output, so the four are still evidence about the code. The day a build cache is added for speed, the four stop being evidence about the code; if one is ever added, they are reclassified in the same commit.

**Incident.** 2026-12-26, from the audit, and checked independently here rather than taken on the audit's word: no `actions/cache` and no `cache-from` in any workflow, ten dependency-cache lines from the setup actions, which is the distinction the rule turns on. An earlier draft of this entry said there was no cache in these workflows at all, and that is falsified by the first reader who greps `cache:` and finds ten lines.

**Check.** A build cache added to any workflow arrives with the four reclassified in the same commit, and a claim that the four prove something about the code is checked against the cache configuration before it is made.

**Enforced by:** a static check over `.github/workflows` for `actions/cache` and `cache-from`, which is a few lines and would fail today on nothing, and is not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 119. A known weak spot recorded is better than a weak spot implied

**Rule.** "A KNOWN WEAK SPOT RECORDED IS BETTER THAN A WEAK SPOT IMPLIED." `replay-process-half` is path-filtered: it skips when the diff does not touch its two paths, which does not prove the replayed process still starts, because a shared module or an env resolver change breaks it with the filter silent. The fix is a main-push or release-artifact trigger and it costs runner minutes, and this repo runs free by the owner's instruction. So the answer is not to pay: it is to name the weak spot with the reason it is unfixed, so the next reader inherits a known hole instead of an implied coverage.

**Incident.** 2026-12-26, from the audit and confirmed here. `replay-process-half.yml` triggers on push with `paths` limited to the workflow file and `deploy/host/replay-synthetic-archive.py`, read against main `2a8ba83e`.

**Check.** A coverage gap that is known and declined is written down with its reason and its cost, in the file or beside the workflow, rather than left to be inferred from a green that does not cover it.

**Enforced by:** attention. The mechanical half is the trigger that was declined on cost, so the honest statement is that this one is a recorded gap rather than a guarded rule.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 120. Main is what origin says it is, and a fetch you did not run is a belief

**Rule.** "MAIN IS WHAT ORIGIN SAYS IT IS, AND A FETCH YOU DID NOT RUN IS A BELIEF." A clone's `origin/main` is a memory of the last fetch, not a fact about the repository. A status line, a "read against main" note, a MERGED or LIVE claim, or any assertion that something is or is not in the tree is a claim about a specific commit, and that commit must be the one main points at now, verified by a fetch in the same run that writes the claim. A stale fetch does not make a status line wrong in a way a reader can see; it makes it confidently about the wrong tree, which is worse.

**Incident.** 2026-12-26. Eleven status lines in this batch were written against `9ea94829` while main was `2a8ba83e`, four commits ahead, and `9ea94829` is not a tree anybody was on. The value was produced by an instrument that had not been run since, and quoted as though it had. It is the same error as the fabricated digest in 114 and the tree quoted across a base in 97, wearing a different hat.

**Check.** A claim about main names the sha read from a fetch in the same run, and a status line written against a sha older than the last known main is re-read rather than carried forward.

**Enforced by:** attention, with a mechanical half that is one command in front of every report that names main, `git ls-remote origin main` or a fetch, and a report writer that refuses a status line without a sha produced in the same run. Buildable, not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 121. A test that goes red when a defect is fixed is evidence only on the same surface

**Rule.** "A TEST THAT GOES RED WHEN A DEFECT IS FIXED IS EVIDENCE ONLY IF IT ASSERTS THE DEFECT ON THE SAME SURFACE THE DEFECT IS ON." The tempting reading is that a red test which contradicts a fix is a test encoding the bug, and that reading is usually right and is therefore dangerous. The question before touching any red test is not "does this test contradict the fix" but "does this test assert, on the surface the fix is on, the behaviour the fix removes". If the surface is different, the red is a warning about the fix.

**Incident.** 2026-12-26. The matches lane rewrote `test_privacy_contacts` on exactly that reasoning, then reverted it. That test calls `/api/search` without `matches_view`, so it was asserting the directory meaning. The defect was on the matches surface. Different surface, so the test was correct and the change would have been too broad.

**Check.** A red test that contradicts a fix is read for its surface before it is edited, and the surface is named in the report beside the red.

**Enforced by:** attention only. No mechanism distinguishes two callers of one route from their assertions.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 122. A rule applied to every caller is a rule applied to a surface nobody tested

**Rule.** "A RULE APPLIED TO EVERY CALLER IS A RULE APPLIED TO A SURFACE NOBODY TESTED." One route can serve several surfaces with different contracts, and the callers are not interchangeable just because they hit the same path. Before applying a rule to a route, its callers are enumerated and each is named as a surface; a caller with no test is the finding.

**Incident.** 2026-12-26. `/api/search` serves one member's matches and the directory. `/matches` asks for the first; the second-marriage page reads `/api/search?second_marriage=true` with no gender filter and narrows gender client-side afterwards; the biodata view reads `/api/search/{id}`. A change that applied the matches rules, self-exclusion and the audience narrowing, to every caller would have emptied the second-marriage listing for a bride filtering Bride. No test covers that page's call, so nothing would have said so, and the ten red checks that did speak up looked like tests needing an update.

**Check.** A rule applied to a route names its callers and which surface each one is on, and a caller with no test is written down as the finding rather than counted as covered.

**Enforced by:** attention only. There is no map of route to surface in the tree, and building one is the work this rule describes rather than a check that already exists.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 123. A lane that produces a commit attaches its patch in the report

**Rule.** "A LANE THAT PRODUCES A COMMIT ATTACHES ITS FORMAT-PATCH IN ITS REPORT. A COMMIT THAT EXISTS ONLY IN ONE BOX DOES NOT EXIST." A commit is bytes in one clone, the lane that pushes has a different clone, and a lane cannot reach another lane's filesystem: only an attachment travels. A report that names a sha and a tree without the patch is a report about something the reader cannot use, and the work stops until someone relays the bytes by hand.

**Incident.** 2026-12-26, four times in one evening: `a6d07ad6`, the five closed-members branches, `checklist-rows`, and then `fc74829a` and `42bf8269`, each of which had to be carried through main as an attachment before the push lane could act. In every case the lane believed it had finished. It had not; it had produced a hash.

**Check.** A report that cites a commit includes the patch that reproduces it, or says plainly that it cannot push and is handing the bytes to a named recipient.

**Enforced by:** attention, with the mechanical half entry 97 already names, a delivery that is either an attachment or a sha read back from `ls-remote`, and a report template that refuses a commit without one of the two. Buildable, not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 124. A memory reading is a sample, not a state

**Rule.** "A MEMORY READING IS A SAMPLE, NOT A STATE." A threshold crossed at one instant is evidence of a sample, and some thresholds are crossed routinely by machinery that releases as fast as it takes. Record how long a low reading took to recover, and to what, beside the low itself, and never conclude a trend from readings that bracket a scheduled job.

**Incident.** 2026-12-26. Raw `MemAvailable` read 333,184 kB at 14:52:35Z, below a 330 MB bar, and 373,736 kB twenty-two seconds later on the same box with no restart: the backup timer's page cache, a swing of about 40 MB inside a minute. Two points that straddle a tide look exactly like a leak, and a leak was nearly raised on the front's RSS from precisely that pair. A trough with no recovery is a finding; a trough that returns in seconds is the instrument.

**Check.** A low reading carries the recovery beside it, the time it took and the level it returned to, and no trend is concluded from readings that bracket a scheduled job.

**Enforced by:** attention, with a mechanical half that is a sampler recording recovery time beside each threshold crossing, which is a few lines over an existing measurement and is not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 125. A cancel request is not a cancellation

**Rule.** "A CANCEL REQUEST IS NOT A CANCELLATION." The only thing that establishes a cancellation is a terminal status read back from the API, never the banner and never the acknowledgement. A request is a wish; a status is a fact.

**Incident.** 2026-12-26. GitHub answered "successfully requested" for two runs and ran them anyway. The acknowledgement was read as the outcome, and the runs went on occupying the slots the cancel was meant to free.

**Check.** A cancellation is reported only from a terminal status read back from the API after the request, and an acknowledgement is reported as an acknowledgement.

**Enforced by:** attention, with the mechanical half the same status read entries 89 and 92 use. A cancel followed by a status read is one extra call, and it is not written as a step anywhere.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 126. A tree hash cannot be carried to a new base

**Rule.** "A TREE HASH CANNOT BE CARRIED TO A NEW BASE." A tree is equal to a head's tree only while the base equals the merge base, which is why a lane re-cuts and re-measures rather than asserting an expected tree on a base it has not measured.

**Incident.** 2026-12-26. Three green verdicts went stale the same way: #910, #923 and #922 were all fully green and all three went stale the moment #914 landed. The tree was never wrong; the base moved underneath it.

**Check.** A tree is quoted with the base it was measured on, and a branch whose base has moved is re-cut and re-measured rather than reasoned about.

**Enforced by:** the tree identity check entry 115 describes, which fails when the recorded tree is not the tree under test.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 127. A merge of two wakes must happen before the earlier window opens, not inside it

**Rule.** "A MERGE MUST HAPPEN BEFORE THE WAKE WINDOW OPENS, NOT INSIDE IT." Two wakes absorbed onto one later time delay a check that was already owed, and a create that refuses with "does not produce a future fire time" is telling you the fire is already due or queued. A merge that cannot be done before the hour is a delay, not a saving.

**Incident.** 2026-12-26, 21:05. Two one-shot wakes at 21:00 were due when the sweep ran and merging them was the obvious saving. The create refused, and the refusal was the evidence: both were already due, and absorbing them onto a later time would have delayed a check already owed.

**Check.** A merge of two wakes is made before the earlier window opens, and a refused create is read as "this fire is already owed" rather than as a tool error to work around.

**Enforced by:** the create action itself, which refuses. It is the mechanism this rule describes and it already exists.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 128. A spec can assert a behaviour its own fixture contradicts

**Rule.** "A SPEC CAN ASSERT A BEHAVIOUR ITS OWN FIXTURE CONTRADICTS, SO READ THE FIXTURE BEFORE CALLING THE SPEC STALE." When a spec and the code disagree, the fixture is where you find out which one moved. A green test proves the code and the test agree, not that either is right.

**Incident.** 2026-12-26. `registration-result-portability.spec.ts:31` asserted the "Phone not OTP verified" chip while `:23`, its own capabilities mock, returned `phone_otp: false`. It had only ever passed because the page ignored the capability it fetched. The spec was not behind the code; it was enshrining a page that lied about a state the deployment could not provide.

**Check.** A spec that disagrees with the code is read against its own fixture before it is called stale or edited, and a report that calls one stale quotes the fixture line that settles it.

**Enforced by:** attention. Nothing in the tree compares a spec's assertion to its own mock, which is the comparison this rule asks for. Cross-referenced with 112, a test that never takes the other branch.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 130. Measuring your own diff is not measuring the gate

**Rule.** "MEASURING YOUR OWN DIFF IS NOT MEASURING THE GATE." Before a diff is measured, ask which suites the diff touches and run those, not only the ones you wrote. Three for three on 2026-12-26: a lane's own tests pass while a guard it never ran catches it, because the suites a change touches are not the suites its author wrote.

**Incident.** 2026-12-26. #922's own tests all passed while the exec-scope guard caught it; #921's page change broke a home-hero invariant nobody on that lane ran; #920's measured suites passed while `otp_wedge` and the portability spec failed.

**Check.** A measurement of a diff names the suites the diff touches and the command that ran each, not only the tests the lane wrote, and a green on the author's own tests is reported as exactly that.

**Enforced by:** attention, with a mechanical half that would be a path-to-suite map, which does not exist in the tree.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 131. A stop condition you can prove benign comes before the action, not with it

**Rule.** "A STOP CONDITION YOU CAN PROVE BENIGN COMES TO ME BEFORE THE ACTION, NOT WITH IT." A deviation from a stop condition is reported with its proof before the action it unblocks. Deviating loudly is not the problem; deviating loudly after the fact is.

**Incident.** 2026-12-26. The queue lane was told to stop if a patch's diff was larger than expected. It was larger, the lane investigated, proved the difference was an unrelated later block, pushed, and told main afterwards with the proof. The judgement was right and the order was wrong: a push costs a gate run, and the proof in the message would have cost a minute.

**Check.** An action held behind a stop condition waits for the answer to the proof, and the proof travels in the message that asks, not in the message that reports what was already done.

**Enforced by:** attention. The stop condition exists in the instruction; what does not exist is anything that makes the action wait.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 132. A check that cannot see its subject must refuse, not report a pass

**Rule.** "A CHECK THAT CANNOT SEE ITS SUBJECT MUST REFUSE, NOT REPORT A PASS." An instrument must be able to state what it measured, and refuse when it cannot. A check that answers confidently about something it was not looking at produces a green, which is worse than an error.

**Incident.** 2026-12-26. Deploy prep built the would-a-colour-fit check and ran it wrong first: called with no host it read the caller's `/proc/meminfo` and printed "FITS, 1687 MB" about a machine nobody had asked about. It now refuses with `verdict=REFUSED` and exit 3 unless the caller names a host or says `MEM_SUBJECT=local` out loud. Same shape as the missing-PyYAML false red and the one-byte todo file that reported zero todos.

**Check.** A check names its subject and refuses when it has none; a pass is only ever a statement about a named subject. This is entry 102's family from the other end: there an empty read was reported as an absence, here a read of the wrong subject is reported as a pass.

**Enforced by:** YES in one place, which is the point of the entry: the would-a-colour-fit check now exits 3 with `verdict=REFUSED` rather than printing a verdict about an unnamed machine.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 133. A message that describes its own contents must be built where those contents are

**Rule.** "A MESSAGE THAT DESCRIBES ITS OWN CONTENTS MUST BE BUILT WHERE THOSE CONTENTS ARE." A body assembled from a file and a header is assembled in the environment that can read the file, and passed whole. Building half of it in one place and concatenating across a boundary that does not exist produces a message that is internally consistent and externally empty, and every success signal along the way is real.

**Incident.** 2026-12-26, 21:30. A patch was forwarded to the queue lane with a body saying the patch was also inlined, because two attachments had been lost that night with a success report on both. The body was built from a heredoc header and a `cat` of a `/downloads` path, in a box where `/downloads` does not exist. The `cat` failed, the header went out, and the message promised an inline copy it did not contain; the send reported success, the recipient received a well-formed message, and the only defect was that a promise inside it was false. It was caught by reading the message's own size, 2,964 bytes where a 13,644-byte patch should have made it about 16,000, which is the same move as checking a file's size before parsing it.

**Check.** A message that describes its own contents is built and sent in one environment, and its size is read against the size of what it claims to carry before it goes. This is entry 59's mechanism in a message instead of an instrument: a step that produced less than it claimed, and a caller that would have believed it.

**Enforced by:** attention, with a mechanical half that is a size assertion on the assembled body before send, one line, and not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 134. A threshold must be stated in the quantity that decides the outcome

**Rule.** "A THRESHOLD MUST BE STATED IN THE QUANTITY THAT DECIDES THE OUTCOME, NOT IN A PROXY FOR IT." Before writing a threshold, name the quantity that actually decides it and check that the number is in that quantity. If the rule has to subtract something to become a decision, write it as the subtraction: "at least 100 MB above the floor" cannot drift, while "raw above 330" drifts every time the cost being subtracted is re-measured. A bar on a proxy silently fixes the outcome at whatever the proxy's offset happens to be.

**Incident.** 2026-12-26. The night's flip was refused because a second colour would have left 48 MB above the 150 MB floor, not because raw memory was 344 MB. Within the hour the morning rule was written as "flip only if raw is above about 330 MB", and at 330 raw the margin is 34 MB: the rule would have authorised a flip with a margin smaller than the one just refused, while reading as a tightening of the same judgement. The quantity in the rule and the quantity in the decision were different and both were plausible on their own, because the proxy moved one for one with the thing it proxied. It was found by running the check against the night's actual numbers rather than in the abstract, and nothing on the box was changed while finding it.

**Follow-on, its own paragraph.** A bar that no reachable state can satisfy is not a safety rule, it is an outage with paperwork. If the new margin implies 396 MB on a box that has never been above 355, then either the box has a memory problem or the bar is wrong, and both are settled before the rule is applied rather than after it blocks the third flip in a row.

**Check.** A threshold names the quantity that decides the outcome, expresses any subtraction in the rule itself, and is measured against the live numbers before it is used to authorise anything; a bar no reachable state can satisfy is reported as a defect in the bar.

**Enforced by:** attention, with the mechanical half being the check the deploy prep lane built, which compares the rule to the live numbers and is not wired to any decision.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 135. A check that returns nothing has not passed

**Rule.** "A CHECK THAT RETURNS NOTHING HAS NOT PASSED." A check that consumes a list asserts the list is not empty before it consumes it and prints the size it consumed, and it refuses on zero input as well as on zero results. Those are different zeros and only one of them means the data is clean: a filter over an empty set returns everything or nothing depending on its polarity, and either answer is meaningless. Before a check is reported as clean, say what it would have matched if it were right and compare that with what it returned. A clean result and an empty result look identical on the terminal and mean opposite things.

**Incident, four in one session on 2026-12-26.** Once: the numbering of this file was checked for gaps with a pattern for level-three headings in a document whose entries are level two; the pattern matched no lines, the comparison received no input, and it reported no gaps, which was relayed as confirmation that a folded entry had been folded correctly. The tell was in the same output, a count of zero where a file of 133 numbered entries should have produced 133. Twice: a heading count was named an entry count, 136 level-two headings described as 134 entries when three of them are unnumbered sections. Three times, and this is the one that would have cost something: freeing wakes against the hundred-wake cap, a list of open todo ids was built by a command that produced nothing, so the filter received an empty set, so every wake qualified as having no open todos and the output listed every wake on the account, the fifteen-minute cadence and both watchdogs among them. The only reason nothing was deleted is that a hundred wakes all deletable is not a plausible result and two familiar names were on the list. On the rerun the script printed the count of open todos first and refused under fifty: 413 came back, the filter ran on a real set, and the answer was zero candidates. Four times, and this one caught by the lane that made it rather than by a reader: deciding which spelling of a word the site uses, a lane counted occurrences across thirteen files and its first pass reported zero of the minority spelling when the real count was two, because it had typed the vowel sign differently from the file and so searched for a string that is not the string. The count was right about what it searched for and wrong about the world, which is the cleanest statement of this rule there is: the tool answers the question it was asked, and the failure is in the question. The lane re-ran with the correct characters, found both occurrences, and reported both counts and the correction rather than only the final number.

**One habit, not four errors.** Each instance trusted the output of a command without checking that the command had anything to work on, or asked it a question it could not answer as posed. That is why it repeats within a session rather than happening once, and it is the fault this entry is about rather than an unlucky run of slips.

**Check.** A check states the population it examined and the number it matched, refuses when either is zero, and a count is quoted under the name of the thing actually counted. The four-line guard is the remedy: print the input count, refuse below a stated floor, then filter. Where the count cannot be guarded in code, the second line of defence is asking whether the number is plausible for what you can see: zero occurrences of a word that is on the screen is not a finding, it is a mistyped question.

**Enforced by:** attention, and it is the one entry in this family that is cheap to enforce: any check that can print its input count must do so and must exit non-zero on zero input or zero results. Buildable, not written.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 136. A coverage problem is not solved by adding another wake

**Rule.** "A COVERAGE PROBLEM IS NOT SOLVED BY ADDING ANOTHER WAKE." Wakes are capped at a hundred per account and this one holds 413 open todos, so a safety net is consolidated by narrowing what each watch looks at rather than multiplied by adding one more. A watch that covers everything is the first thing to narrow, because it is the one that spends the slot without saying which failure it is for.

**Incident.** 2026-12-26. The account reached the hundred-wake cap and freeing slots was attempted by filtering wakes against open todos, which is the near miss recorded in 135. The pressure behind it is the ratio: a hundred slots and 413 open items, so the instinct to add a watch for each uncovered thing is an instinct to run out of slots, and the moment it runs out is the moment someone deletes the wrong one.

**Check.** Before a watch is added, the failure it is for is named and an existing watch is checked for whether it already covers it; a broad watch is narrowed to a window or a condition rather than joined by another.

**Enforced by:** attention. The cap is the only mechanism, and it acts on the hundred-and-first wake rather than on the instinct that added it.

**Status, 2026-12-26, read against main `2a8ba83e`. MERGED:** not applicable, no code change. **LIVE:** not applicable.

## 137. A request's method does not decide whether it is a write

**Rule.** "A REQUEST'S METHOD DOES NOT DECIDE WHETHER IT IS A WRITE." Read-only describes the request and the authorisation, not the outcome you hope for. A POST that the server is expected to refuse is still a request that reached the server, and the refusal leaves whatever the box chose to log - a body, a stack, a rate-limit counter, an audit row. Before calling a probe read-only, name what the server does with it *including the path where it says no*.

**Incident.** 2027-01-01, reported by main. Main told a lane that an invalid POST against production would be acceptable as a read-only check, on the reasoning that the server would refuse it. The lane declined and was right. The rule is written because the reasoning was persuasive and wrong in the ordinary direction: nobody was proposing to change data.

**Check.** The sentence names the method, the path, and what the server writes on the refusal path - or says plainly that the probe is a read and names the method that makes it one.

**Enforced by:** attention. A mechanical half is nameable and not written: a guard that refuses any production URL paired with a non-GET method, whatever the expected outcome, in the same family as `deploy/host/mv-flip.sh`'s refusals. It would live beside the deploy scripts and would have to be run by the person issuing the probe, which is the part no test can see.

## 138. An earlier unexamined action is not precedent

**Rule.** "AN EARLIER UNEXAMINED ACTION IS NOT PRECEDENT." That something was done before, and was not stopped, establishes that it was not stopped. It does not establish that it was allowed. When a rule forbids a class of action - a production write for testing, say - the record of a previous one is evidence that the rule was broken before, not a licence for this one.

**Incident.** 2027-01-01, reported by main. Main treated a previously accepted production ticket as permission to submit another, when the data rule forbids production writes for testing regardless of what was done before. The shape is the same as a record that describes a missing thing: it reads as settled when nothing settled it.

**Check.** Before relying on a precedent, name the rule that permitted it and where that rule is written. If the only evidence is that it happened, there is no precedent.

**Enforced by:** attention only. Nothing can test whether a person treated an example as permission; the file's own value here is that the next reader meets the sentence before the instinct.

## 139. A capacity number is only true for the population you counted

**Rule.** "A CAPACITY NUMBER IS ONLY TRUE FOR THE POPULATION YOU COUNTED." "Ten views a minute exhausts the budget" was arithmetic done on one caller against one bucket. Every other reader of that bucket - a crawler on the same URLs, a bot, a second server-side path, a page that later moves from the browser to the server - spends from the same twenty. State who shares the budget before stating what exhausts it, because the fix chosen depends on the population: a fix sized for quiet traffic fails exactly when the site gets the traffic it wants.

**Incident.** 2027-01-01. `deploy/host/SSR-SEARCH-CALLERS.md` establishes that a Next server-side fetch carries no visitor address, so the backend sees `127.0.0.1` and every visitor shares one anonymous bucket of 20 requests per 60 s (`SEARCH_READ_LIMITS`, `backend/hardening.py`, applied at `backend/main.py:6829`). One profile view costs two of them - the proxy's existence probe and the page's own read - so ten views in a minute exhaust it. The arithmetic is right and the sentence was written as though the two server-side callers were the only population, when any crawler on the profile URLs spends from the same bucket.

**Check.** The sentence names the bucket, the population sharing it, and which members of that population were counted.

**Enforced by:** a test is buildable and not written: a check that classifies every `/api/search` reference in the built `.next/server` output as Node-side or browser-side and fails when a Node-side caller appears that the budget arithmetic does not account for. It would live in `deploy/ci/`, read the build, and compare against the written list. See 140, which is the same check from the other end.

## 140. A location is not a behaviour

**Rule.** "A LOCATION IS NOT A BEHAVIOUR." A module under `server/chunks/ssr/` is a module the SSR pass *uses*, not proof that its code *runs* on the server. A `"use client"` module ships inside an SSR chunk and its handlers and effects run in the browser, on the visitor's own budget. Classify by what executes, and read the built output rather than the source tree: the source says what the author meant, the build says what is served.

**Incident.** 2027-01-01, from the same document. Of the seven chunks in `.next/server` that mention `/api/search`, two execute in Node - the proxy probe (`frontend/src/proxy.ts:122`) and the page read (`app/(telugu)/search/[id]/page.tsx`) - and five are client code that ships inside an SSR chunk. Reading the chunk path would have counted seven and overstated the shared cost by more than three times.

**Check.** Every claim about where code runs names the file, whether it carries `"use client"`, and which build artefact was read.

**Enforced by:** the same build-reading check as 139. Until it exists, attention: the document above lists all seven rows with the classification written down, so a change of classification is visible against it.

## 141. Prove by tree and by diff, never by sha

**Rule.** "PROVE BY TREE AND BY DIFF, NEVER BY SHA." A commit hash is a claim that something exists; a tree hash and a diff are the thing itself. Before citing a sha as evidence, open it: if `git cat-file -e` refuses it, nothing was proved, whatever the record says. And a hash-shaped string in a filename is a delivery tag until you check what it identifies.

**Incident.** 2027-01-01, two instances in one night. A record claimed five fixed routes on a head that was not an object in the repository at all - the same shape as the fbe88b3 surprise - and a patch's filename carried `0b1aa26b` while its content hashed to `8d5927ad`, with the record quoting the filename's string as if it identified the bytes. Both were caught by opening the object rather than by reading the reference.

**Check.** Every cited sha is opened before it is cited, and the citation carries the tree or the diff it was opened to.

**Enforced by:** partly enforced already: the merge gate (`deploy/host/mv-merge-check.sh`, on main since b9dbd3a9) refuses with exit 6 or 7 when no gate run exists for the head or the run did not pass, which is the mechanical half of "the thing you cite must be openable and tested". The half it does not cover - a sha quoted in prose - is attention, and `git cat-file -e` is the one command that settles it.

## 142. Sweep by behaviour, not by name, and make the count the deliverable

**Rule.** "SWEEP BY BEHAVIOUR, NOT BY NAME, AND MAKE THE COUNT THE DELIVERABLE." When a route gains a required field, or a component gains a required role, the search is not for the name you know - it is an enumeration of every call site that touches the thing, with a count and a per-site reading. The boundary is stated as what the code says (these are the handlers that read the field), never as where you stopped looking. A grep cannot be checked by its reader; a count can.

**Incident.** 2027-01-01. Three passes at one sweep. The first searched `/api/user/delete-account` by name and missed the alias `/api/profile/{tsap_id}/delete`. The second patched line 193 of a file and missed line 137 of the same file. The third found a file that had never been touched at all. What finally held was the enumeration: 47 call-site lines across 20 files naming a delete route, 45 carrying `intent`, and the two that did not being an assertion string and a comment - plus both frontend callers checked by hand, which is where a wrong guess would have hurt a member.

**Check.** The report carries a number, the per-site list, and the rule in the code that draws the boundary.

**Enforced by:** attention for the sweep itself; the mechanical half is that every required-field change ships with a refusal test - `backend/test_delete_refuses_an_absent_intent.py` is the model - so a caller that loses the field fails loudly instead of silently taking the default.

## 143. A flake is a spec defect, not weather

**Rule.** "A FLAKE IS A SPEC DEFECT, NOT WEATHER." A spec that fails for a timing reason and passes on re-run cannot see the thing it claims to check, and it charges a gate cycle each time it fires. The fix belongs in the spec - wait on the page's own signal, or assert that the interaction landed before asserting its effect - not in the re-run button. Re-running until green is the one habit that turns a real red into a green nobody questions.

**Incident.** 2027-01-01, two instances. `register-summary-links.spec.ts:71` failed on attempt 1 and passed on attempt 2 on the identical head and tree, because it clicked before hydration; the suite already had the helper (`frontend/tests/helpers/register-ready.ts`, waiting on `window.__mvRegisterFormReady`) and only one spec used it. Separately, a latency spec's 100 ms bar measured the runner rather than the code: 2.8 ms on an idle box, 111.1 ms on the shared gate runner, same tree, no product change.

**Check.** A red is read for its mechanism before any re-run, and the re-run is reported as a re-run with the reason it was legitimate.

**Enforced by:** buildable and not written: a check that fails on a bare `waitForTimeout` in `frontend/tests` and requires a wait on a page-owned flag, in the same family as `gate:parity`. The helper it should point at already exists.

## 144. A declaration written before its reader is a guess at the reader

**Rule.** "A DECLARATION WRITTEN BEFORE ITS READER IS A GUESS AT THE READER." A declaration, a spec, a manifest, a config key - each has a reader somewhere, and the reader decides what the format means. Before writing to a format you have only seen used, read the code that consumes it. A file that looks right and is read by nothing is the same defect as a guard that exists and is run by nothing.

**Incident.** 2027-01-01. Six route declarations were written for a batch's changed routes, in a format that looked settled. Reading `deploy/host/mv-flip.sh` afterwards showed `ROUTE_SET` is a fixed ten-route list that does not contain `/login`, `/matches` or `/register` at all - so the declarations were inert, and worse, the stale check fails on a route declared but never captured, so those six lines would have blocked the flip they were written to smooth.

**Check.** The report names the consumer of the format and the line it was read at, before the declaration is written.

**Enforced by:** partly enforced: the stale check refuses a declaration for a route that was never captured, which is the consequence this rule names. The part no check covers is writing the declaration before reading the consumer, and that is attention.
