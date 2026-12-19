# Verifying what the site does

Twenty-two entries from 2026-12-19: twenty rules, one measurement protocol and one fact entry, each with the failure that produced it and a status read against main b031189. Every one cost a real night, and the cost was always the same: someone trusted an instrument that was measuring something other than what it claimed. Read this before you report what the site does.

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

**Enforced by:** the guards themselves, which is why this entry exists: `route-frame.test.mjs` fails a second `h1` and fails a stale exemption, and `test:static` runs the chain. Nothing checks that a new test file was added to that chain, which is the gap case two fell through. That one is attention only until something walks `scripts/` and asserts every test file is reachable from a gate. **In flight, 2026-12-19:** a patch extends `scripts/gate-parity.mjs` so a test wired only into a script no gate runs also fails, which is the exact shape that got through; it is a patch, not a merge, so this entry stays attention only until it lands.

**Status, 2026-12-19, read against live release c09450ad. MERGED:** `route-frame.test.mjs` with `EXCLUSIVE_STATE` and its stale-entry assertion, and the `test:static` chain, are on main at b031189. **LIVE:** not a deployment; the guards run from the branch under test, so there is no release to point at. It retires when a test asserts that every file in `frontend/scripts/` is named in a `test:static` script.

## Retiring these

Each rule retires when the instrument stops being able to lie in that way: a fetch that reports its cache status retires 1; a route registry that names its guards retires 2 and 3; a harness that refuses to run unauthenticated retires 4. Until then they are the check, and the check is cheaper than the night.
