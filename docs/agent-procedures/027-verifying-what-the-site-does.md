# Verifying what the site does

Twenty-two entries from 2026-12-19: twenty rules, one measurement protocol and one fact entry, each with the failure that produced it and a status read against main b031189. Every one cost a real night, and the cost was always the same: someone trusted an instrument that was measuring something other than what it claimed. Read this before you report what the site does. Eighteen entries from 2026-12-20 and 2026-12-21 follow the twenty-second, each read against the main and live release it names; every one says whether a test enforces it, and where a test could, names the file it would live in and why it is not there yet.

## The practice

Entries are added daily, each with the date it was learned. Every entry says whether a test makes it fail automatically or whether it rests on attention. A rule nobody runs is a wish, and this file says which is which, so the next reader knows where it is doing work and where it is only hoping. The daily cycle also states, in one line, which of the enforced rules ran and which did not: a rule that is tested on the days someone remembered is not a rule that is tested. The count is not the point; the practice is. And the outcome, from the night this file started: the changes that survive measurement are the ones that were right for their own reasons, and the ones that leave are the ones that were only right in a story.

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

**Enforced by:** attention only.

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

## 41. An unreadable legal-hold store must stay unreadable to every writer

**Rule.** Distinguish a valid empty list from missing, unreadable or invalid data. Pause destructive work when hold state is unknown. An unrelated enterprise-settings write must also reject unknown hold state without replacing it. Never initialise a missing production store to get a sweep moving. Review every writer and the worker topology before release.

**Evidence, 2026-12-22.** The strict retention branch stopped its sweep on bad or missing state but left other enterprise writers on the permissive loader. A separate local write-guard candidate then rejected unrelated settings writes and hold changes against bad state without creating or modifying store bytes. A valid-state case kept the hold active through a settings change and released it afterwards.

**Enforcement.** Existing automatic coverage: eight focused cases passed on the staged sweep branch; 13 focused hold/retention cases passed on the local write-guard candidate, including same-process coordination. Full CI and coordination across the deployed worker topology remain unverified. These results do not establish production coverage.

## 42. Preview coverage does not prove deletion or preservation

**Rule.** Count preview, destructive execution and retry as separate test paths. In an isolated store, give the real sweep an eligible record it should remove and a held record it should keep. Assert persisted records and media outcomes, not the preview count. Keep the media test separate from the legal-hold tests so either failure can be attributed correctly.

**Evidence, 2026-12-22.** The hold and media changes were tested in separate patches. The earlier media patch is frozen because safety and retry coverage remain incomplete; it was kept out of the strict hold branch.

**Enforcement.** Existing automatic coverage: the strict hold tests cover hold and sweep behaviour; the frozen media patch's `test_retention_removes_media.py` covered a narrow delete-and-preserve case only. The latter is historical evidence, not a release candidate or proof of safe retry. Require separate safety and retry regressions before reconsidering media cleanup.

## 43. Prove a fixture reaches the filter before interpreting the result

**Rule.** Assert the fixture meets current eligibility and can be found before changing the field under test. Feed the evaluator the actual field names and types it reads. For each filter credited in a report, show both a qualifying control and an otherwise comparable excluded control with that filter active. An absent result from an ineligible fixture says nothing about the target behaviour.

**Evidence, 2026-12-22.** The shortlist test in [PR #748](https://github.com/charanpendota98-prog/shubhalagnam/pull/748) used a fixture that never qualified. In a separate matching report the fixture export supplied a date of birth but omitted the stored numeric age read by the evaluator, so the count did not measure age filtering.

**Enforcement.** Existing branch coverage: the corrected shortlist suite reported nine passes. Matching report input-shape and filter-activation checks need an automatic preflight; do not count the corrected shortlist fixture as coverage for that report.

## 44. Check the current refs before waiting, and prove the tree before merging

**Rule.** Before calling a failure a `main` failure, compare the checked-out SHA with fetched remote `main` and reproduce under the workflow's environment and process model; a claim about live additionally needs the deployed build ID. Before waiting for required checks, read the current remote PR head, base, mergeability and run for that head. Refresh a pending mergeability calculation; a conflicting head without a run needs conflict resolution, not more waiting. Before merging, compute the prospective merge tree from the current refs and compare it to the tree the required jobs tested. If it differs, gate the new tree before merging. Check the resulting tree again after the merge.

**Evidence, 2026-12-22.** A matching typecheck failure was withdrawn after the revision turned out to exist only locally. The photo harness's apparent `main` failures did not reproduce with the workflow's environment and per-file isolation. [PR #748](https://github.com/charanpendota98-prog/shubhalagnam/pull/748) had a conflicting head with no matching run. [PR #765](https://github.com/charanpendota98-prog/shubhalagnam/pull/765) recorded a prospective tree equal to the 16-job gated tree, then confirmed the same tree after merge.

**Enforcement.** Existing automatic evidence: `scripts/gate-record.mjs` binds the gate record to a tested tree. Checking current refs, mergeability, live identity and equality with the actual merge candidate is a release review step; the record alone does not do it. This is the merge-side check missing from rule 36.

## 45. A guard earns a green by failing for the intended reason

**Rule.** Make a guard exercise a known-good case and a negative case that reaches the exact condition the guard is meant to catch. Assert the intended failure reason or offending item. When the guard iterates over a collection, prove that it collected the intended subjects; unspecified empty input must not pass. If an input is deliberately blocked or altered to prove the negative, verify the alteration took effect.

**Evidence, 2026-12-22.** Two release-wrapper negative cases appeared to pass because the fixture was missing a prerequisite, not because the intended port check worked. A font comparison likewise measured the same font twice when its block did not take effect. [PR #753](https://github.com/charanpendota98-prog/shubhalagnam/pull/753) updated the comparator's self-test to exercise and name the difference the old test never checked.

**Enforcement.** Existing case-specific automation: the release-wrapper and comparator self-tests were reported run on their candidate trees. Review new guards for this pattern; those tests do not enforce it across the suite. This adds non-vacuity and failure-reason checks to rule 37.

## 46. Assert deployment properties on the built output

**Rule.** Label build inputs, isolated diagnostics and deployed runtime config separately. A runner-local backend can be intentional at build time; its address must not survive as an unintended runtime rewrite. Check the built routing manifest and served artifact. Where reproducibility matters, compare outputs with the backend unavailable and with successful reads returning different data. A build that merely starts without the backend is insufficient proof.

**Evidence, 2026-12-22.** The release investigation found build-time fetches and a distinct wrong rewrite in shipped output. [PR #749](https://github.com/charanpendota98-prog/shubhalagnam/pull/749) reported identical prerender output across three isolated builds with the backend down and two different data states. Its dynamic routes were outside that byte comparison.

**Enforcement.** Existing automatic checks: `release-artifact.yml` checks for loading placeholders in the HTML, and PR #715 reported a postbuild rewrite-manifest check that failed against the affected artifact and passed on the corrected build. The rewrite check was not found in the current `main` frontend build wiring. The three-build comparison in PR #749 is separate branch evidence for reproducible output.

## 47. Replace the installed watchdog, not a script with the same name

**Rule.** Before preparing a replacement, verify the effective service command, exact installed file and its content identity. Compare checks one by one against that version, including backup, freshness and alert coverage. Ship no replacement that drops checks unintentionally. Verify installer wiring separately; adding a script to the repo does not install it.

**Evidence, 2026-12-22.** The 88-line watchdog candidate was held because it was not the installed watchdog and would drop checks. [PR #756](https://github.com/charanpendota98-prog/shubhalagnam/pull/756) also records divergence among installed, repo and candidate backup scripts.

**Enforcement.** Manual installation and coverage comparison. The staged shell-pattern test is neither an installed-script identity check nor proof that all existing checks survive; it also reported failures in other scripts.

## 48. A screenshot is evidence for review, not an automatic visual gate

**Rule.** Name the property being checked and whether the job compares it or merely captures an artifact. For layout or load claims, record the build IDs, environment, routes, viewport, locale, capture state and sample counts. Report the observed change separately from its cause. A whole-page height change or total byte change cannot attribute a saving to one component without comparable component or network evidence.

**Evidence, 2026-12-22.** `frontend/tests/visual.spec.ts` captures images at eight widths and asserts narrower properties; it does not compare those screenshots. First-paint reports corrected both a measured byte total and attribution of a 44px page-height difference. The before/after screenshots also differed in support-widget state, limiting the comparison.

**Enforcement.** Existing automatic checks for the properties the spec actually asserts, such as overflow and touch target size. Review captured images manually. An automatic visual or performance claim needs its own stable, scoped assertion and tolerance. This does not replace the existing measurement protocol.

## 49. Generate derived files from the prospective merge content

**Rule.** After resolving changes against current `main`, regenerate or verify generated docs against the staged prospective merge tree before pushing it for CI. Record which tree the generator read. `git write-tree` reads the index; unstaged changes are not in that tree. Never reuse a prior gate after regeneration changes the tree.

**Evidence, 2026-12-22.** PR #681's route inventory became stale when `main`'s registrations entered the merge. The inventory had to be regenerated after the push. A separate patch check initially read the pre-apply tree because the changes had not been staged.

**Enforcement.** Existing automatic stale-inventory check: `test_route_inventory.py` reported a stale document on a later branch. Checking the prospective tree before starting CI is an operational step.

## 50. Restore success means every declared invariant was checked

**Rule.** Keep restore comments and success messages aligned with the properties the code actually verifies. Verify declared inventory from the restored data; distinguish a missing required input from a legitimate legacy manifest that declares no such count. A note is not a passed assertion.

**Evidence, 2026-12-22.** The morning restore review found that the collection-count claim was broader than the checks. Current `ops/restore/mv-restore.sh` now compares collection counts it can read and refuses when the required store is missing for declared counts. Read the actual assertions when assessing remaining cases; the comment is not coverage by itself.

**Enforcement.** Existing runtime assertions for the conditions above. Keep focused, offline restore cases for missing required data and declared-count disagreements; this documentation patch does not certify a full restore regression suite or a live restore.

## 51. A patch is handed off only when the receiver can identify and apply it

**Rule.** Deliver the patch file and record its checksum and base. The receiver confirms possession, matches by checksum if the name differs, checks against fresh `main`, and marks it ready, in need of rebase, already present or still unresolved. An apply failure alone does not distinguish an already-present change from a conflict; inspect the destination content.

**Evidence, 2026-12-22.** The morning queue audit found nearly fifty unattributed files. One reported restore change had no verified receipt; an OTP series reached the queue under a different filename and was not picked up. This is the receipt step that must precede rule 30's comparison.

**Enforcement.** Manual receipt and disposition with existing checksum and Git apply checks. Those checks do not prove that someone received or queued the patch.

## 52. A stale CI timestamp does not mean a step hung

**Rule.** Read the job and active step, its start time and configured timeout, then compare with the same workflow step on comparable runs. Distinguish a queued job, a slow running step, a timed-out step and a cancelled run. Check step logs before naming a cause; timings without logs show duration, not attribution.

**Evidence, 2026-12-22.** Shard 2 of run `51094758787` passed after 32m39s, despite its stale run timestamp. The step logs examined for [PR #768](https://github.com/charanpendota98-prog/shubhalagnam/pull/768) attributed most of the shard gap to dependency installation rather than browser test execution.

**Enforcement.** Manual CI triage. Job and step timeouts supply automatic bounds, not a diagnosis of a specific slow run. This extends rule 10 from completed jobs to running steps.
