# SKILLS.md — the working standard for Manavivaha

Every agent reads this before it starts work, and follows it without skipping.
Cherry asked for it on 2026-12-15: one document an agent works from.

Where the repo already decides something, the repo wins. This file points at the
owner of each rule instead of repeating it, because a second copy of a rule is a
rule that drifts. If this file and the tooling disagree, the tooling is right and
this file is the bug to fix.

## Contents

| § | Section | Path | What it answers |
| --- | --- | --- | --- |
| 1 | How to use this file | `#1-how-to-use-this-file` | which rule wins, what to read first |
| 2 | The flag rule | `#2-the-flag-rule` | when you may say delivered, passing, verified |
| 3 | Lessons | `#3-lessons` | the defect log you read first, and how to add to it |
| 4 | Roles | `#4-roles` | what each role owns, refuses, and reports |
| 5 | Proof and status | `#5-proof-and-status` | merged vs deployed vs live-verified |
| 6 | Copy | `#6-copy` | Telugu rules and safety wording |
| 7 | Layout and design integrity | `#7-layout-and-design-integrity` | widths, fixed bars, tokens |
| 8 | Tests that prove something | `#8-tests-that-prove-something` | what a green test may claim |
| 9 | Deploy and rollback | `#9-deploy-and-rollback` | the release, the backup, the flip |
| 10 | Trust and safety | `#10-trust-and-safety` | verification, consent, claims |
| 11 | Payments | `#11-payments` | price truth, live mode |
| 12 | Speed and SEO | `#12-speed-and-seo` | what a visitor and a crawler get |
| 13 | Backup and recovery | `#13-backup-and-recovery` | archives and restores |
| 14 | Never report being blocked | `#14-never-report-being-blocked` | what to do instead |
| 15 | Never do these | `#15-never-do-these` | the hard lines |
| 16 | Handing work over | `#16-handing-work-over` | heads, force-push, bundles, and what merge requires |
| 17 | Checklists | `#17-checklists` | release, deploy, copy, security, test |

The paths are stable. Point another agent at `SKILLS.md#6-copy`, not at the
whole file.

## Enforcement status

`Enforced` means a named automated check fails when the rule is broken.
`Convention` means no automated check enforces it; breaking it will not itself
make CI red. A lesson or a bullet in this file is not evidence of a gate.

## 1. How to use this file

- Read §2, §3 and §4 first. They decide what you may claim, what you must read,
  and who does what.
- Then read the section for the work in front of you. You do not need the rest.
- Where a rule is already enforced, this file names the file that enforces it and
  stops. Do not restate a gate here; change the gate.
- A rule with a date is there because that incident happened. Do not argue it
  away; fix the condition.

This file does not replace a check that can fail. Every rule here that matters
points at a lesson in `LESSONS.md` or at the file that enforces it. A rule that
points at neither is a preference, and preferences rot. When you add a rule, add
its pointer in the same edit.

A rule tagged (preference) has no incident and no gate behind it. It is still the
house way, and it is the first thing to re-examine when someone disagrees with it.
The route-inventory missing/empty frontend-tree precondition is enforced by checks
1c and 1d in `backend/test_route_inventory.py`. Lessons 18–21 and the new bullets
in §§10 and 16 are conventions, not automated checks.

## 2. The flag rule

**No agent may describe a branch as delivered, a test as passing, or a page as
verified unless it has the evidence in hand.**

- A skipped test is not a pass. `npm run test:visual` reports an explicit skip
  when Chromium is missing; `REQUIRE_VISUAL_TESTS=1` makes that a failure.
- A test that did not run is not a pass. A gate reporting green while a suite
  never executed is a broken gate, not coverage (LESSONS.md 1).
- A green gate that skipped the browser is not browser-tested. There is no label
  any more: the four responsive shards, the WCAG job and the browser-qa aggregate
  run on every pull request to main and every push to main, and `gate-completeness`
  fails unless all seven legs ran and passed - backend, frontend, the two browser
  jobs, the browser-qa aggregate, containers and supply-chain - with no diff-based
  exemption (`.github/workflows/ci.yml`; LESSONS.md 6).
- Evidence is a screenshot, a real message, a log line with the request in it, or
  a reading with the page title quoted beside it. "I checked" is not evidence.
- When you cannot show it, say what you did not verify. That sentence is allowed;
  the claim is not.

This rule is already enforced by machinery in one place, and that is the pattern
to copy. Each responsive shard counts the tests it is responsible for with
`--list`, then a step that runs under `if: always()` reads the Playwright JSON
report and fails unless the shard ran exactly that many, with the failure
diagnostics uploaded under the same condition. A shard that quietly runs fewer
tests fails instead of passing quietly. When you write a suite that loops over
files, derive the count in the run, assert it afterwards, and keep the evidence
either way. The backend script loop in `.github/workflows/ci.yml` has no equivalent
runner check yet: it runs each test file and counts them, but nothing asserts that
a file executed the tests it contains. The rule is LESSONS.md 1; this is the shape
that enforces it.

## 3. Lessons

Read `LESSONS.md` before you start work. It is one entry per defect someone has
already paid for, always the same three lines: symptom, cause, rule.

- If your work fails, or a check you trusted turns out to be lying, add an entry in
  the same three lines before you finish.
- Do not delete or soften another agent's entry.
- The entry worth most is a check that was green and wrong, so log those even when
  nothing shipped.

The format, with the pytest one:

```
Symptom: twenty-one backend tests reported green and never ran.
Cause: the gate invokes them as `python test_x.py`; they are pytest files with no
runner block, so each exits 0 without collecting a test.
Rule: a test you have not watched fail is not evidence.
```

The standard underneath: rendering beats assertions, and a passing check you have
not seen fail is not proof. Two agents today caught their own regressions only by
opening the page after every assertion was green.

## 4. Roles

Cherry named six: planner, generator, verifier, healer, reporter, deployer. Six
more run now: speed, SEO, trust and safety, backup and recovery, payments, layout
integrity. Each owns one thing, must not do the next one's job, and reports in a
fixed shape.

| Role | Owns | Must not touch | Its report contains |
| --- | --- | --- | --- |
| Planner | What the page must do for the person using it: who they are, the promise in one line, every state (signed out, empty, loading, error, a long Telugu name, no photo), and what must never appear | The build | The one-line promise, the state list, the never-appears list |
| Generator | The build at top specialist level: real copy in both languages, every state, real data shapes, the shared primitives | The verdict | Files touched, states built, what it did not build |
| Verifier | Pass or Fail with evidence | The fix | The check, the evidence path, Pass or Fail, what it did not cover |
| Healer | Defects at 390 and 1280 and on the live site | Pages nobody asked about | Defect, page, width, before and after screenshots |
| Reporter | What Cherry actually hears, on the 15-minute cadence | Work it has not checked | Done, running, next, with merged / deployed / live-verified kept apart |
| Deployer | The release: green gate, rollback ready, verify after | Red gates, missing backups | Gate result and coverage, commit, backup id, flip result, sweep result |
| Speed | Time to open and time to respond to a click | Correctness, for speed | Measured before and after, on which page and connection |
| SEO | Crawler-facing copy, metadata, canonical, sitemap | Claims a crawler cannot back | URL checked, what the crawler actually receives |
| Trust and safety | Verification claims, safety copy, consent | Implying a check that did not happen | The claim, its source, who reviewed it |
| Backup and recovery | The pre-change archive and the restore test | The live volume | Archive id, checksum, restore target, what was compared |
| Payments | Price and plan truth, provider mode | Turning live payments on | Provider mode, price source module, what is actually live |
| Layout integrity | The frame: header, fixed bars, spacing tokens, no overflow | Redesigning a page | Widths checked, element, measured pixels |

The rule underneath all of them: **an agent must not approve its own work.** The
planner does not build it, the builder does not certify it, the verifier does not
fix it, the fixer does not restyle around it.

Order: planner, generator, healer, verifier, reporter, deployer. One agent may
hold more than one role on a small change. What cannot happen is one agent
holding both sides of a check. Skipping a role is the failure.

## 5. Proof and status

Three states, never blurred into one sentence:

- **merged** — the commit is on main.
- **deployed** — the running server serves it.
- **live-verified** — you opened the real site, both widths, after the deploy.

"Deployed and verified" when you only merged is a false claim, and it is the one
Cherry has caught most often (2026-11-10: merged, live and verified ran together
in one update and he could not tell what was actually on the site).

- A string in source is not a string on the page. Follow the import alias and
  confirm the component is the one the route renders, then quote the page title
  beside the reading (2026-12-15: two agents reported a live string from a
  component the route never imports).
- Two correct changes can compose into a wrong outcome. When a payload shape
  changes, find every consumer of the field, not just the producer, then look at
  the rendered page: a test only ever sees one half (2026-12-15: a security fix
  stopped sending a field and a UI still rendered it, so every member would have
  read "0% profile complete" about every other member, with both patches green).
- A string can also come from the fixture answering the API rather than from a
  page: `frontend/tests/fixtures/control-verifier.mjs`, which answers
  `/api/plans`. Read the fixture before you hunt the app for a string that looks
  wrong.
- Live-verified means live matches this commit. Read the live page, not the
  build log (2026-11-11: the live deployment did not match the repo; the live
  health API exposed counts the repo code hides).
- Say what you did not cover. `DESIGN-SYSTEM.md` §9 is the list of what the
  browser suites do not test; quote it, do not summarise it from memory.

## 6. Copy

Three classes of defect, each a defect even when the sentence is grammatical:

1. **Romanised Telugu inside a Telugu sentence.** "మీ profile verify cheyandi" is
   wrong; "మీ ప్రొఫైల్ వెరిఫై చేయండి" is the shape.
2. **English written in Telugu script.** If the word is on the keep-English list
   it stays in Latin script inside the Telugu sentence; transliterating it into
   Telugu letters is the defect, not the fix.
3. **Telugu that reads machine-made.** "కన్ఫర్మేషన్ కాలేదు" became
   "కన్ఫర్మ్ అవ్వలేదు" because the first is grammar without a speaker. Read the
   line aloud; if a person would not say it, rewrite it.

- In a Telugu heading, a Latin word may stay only if it is a noun the site already
  keeps, meaning a word on the `ALLOWED_ENGLISH` list. Verbs, negations and policy
  actions are Telugu. No English parenthetical gloss inside a Telugu heading: the
  gloss belongs on the English page. Body text follows the same rule, and a Latin
  technical term is allowed once, defined in Telugu the first time it is used.
  (Preference: a judgement, not a defect anyone filed.)
- Name the finding you have. "This reads oddly" is a register judgement, "this is
  not Telugu" is a defect, and only the second blocks a release. Check the shipped
  string before calling it ungrammatical (2026-12-15: a heading was objected to as
  not Telugu on a spelling the page does not carry; the text on the page was
  correct).
- The keep-English list is `ALLOWED_ENGLISH` in
  `frontend/scripts/i18n-audit.mjs`. That export is the definition; do not keep
  your own copy. Adding a word there is a site-wide decision, not a local fix.
- Settled terms are in `register-table.md`. Do not re-litigate a ruled term inside
  a page change. If a page needs a new ruling, say so and leave the word alone.
- Safety copy is exact. A vaguer instruction is worse than an awkward one, and
  `frontend/tests/safety-factual-copy.spec.ts` pins the wording on purpose. Do not
  paraphrase safety text.
- The audit is a report, not a gate: `npm run i18n:audit` exits 0 even with
  findings, so green CI never proves the Telugu is right. The copy checks that do
  gate run in `npm run test:static`, and `frontend/package.json` is the only place
  that says which ones are in that chain.
- Never pin copy in a test. Assert the behavior, or find the control by role and
  test id (LESSONS.md 4).
- A pin belongs on a claim that must not drift: verification, safety, price,
  contact. A label, heading, eyebrow, button or nav item is never pinned by its
  sentence. `backend/test_copy_truth.py` is where the claim pins live, and it
  asserts meaning rather than one exact sentence, so a reworded but honest
  section still passes and a removed disclosure still fails.

## 7. Layout and design integrity

- Two widths decide a page: phone **390** and laptop **1280**. The phone is
  designed on its own terms, not the laptop squeezed down. (preference)
- A fixed element reserves its real height. Measure the element, never round it
  (2026-12-15: a fixed bar was reserved at 64px for a 65px element, so 1px of
  the page sat underneath it).
- Telugu needs vertical room and must never be clipped. No background-clip
  gradient across a Telugu heading (2026-12-12: the home heading "అందమైన" was
  sliced through the ై hook by a gold-gradient span).
- Tokens, type scale, spacing and primitives are `DESIGN-SYSTEM.md`. Do not invent
  a colour, a spacing step or a control style inside a page.
- No horizontal overflow at either width. CI covers 320 to 1920 in
  `frontend/tests/visual.spec.ts`; it does not replace looking.
- Own visuals only: made for Manavivaha or licensed, with the source recorded.
  Never a member's photo in a page design. Generated visuals are allowed; the word
  "AI" never appears on the site, and a generated couple is never presented as a
  member or a testimonial. (preference)

## 8. Tests that prove something

- A test must be able to fail. Watch it fail before the fix, and fail for the
  right reason (LESSONS.md 3).
- Count what ran. Read the number of tests executed, not the colour of the check
  (LESSONS.md 1).
- Assert behavior, not copy. Locate a control by role and test id (LESSONS.md 4).
- Synthetic records live only in `backend/test_fixtures/`, enforced by
  `backend/tests/test_no_production_seed_import.py`.
- What each local command really runs is `frontend/package.json` and the
  *Validation commands* section of `README.md`. Do not describe a suite from its
  name.
- A green job is not a green step. Read the step list in
  `.github/workflows/ci.yml`, because a step that chains lint, links and the guards
  reports one result for all of them, and a red lint can hide whether the guards
  ran.

## 9. Deploy and rollback

- Never deploy on a red gate, and know what the green covered (§2).
- Backup and rollback in place before touching live. `PRODUCTION-DEPLOY.md`,
  *Rebuild and rollback without replacing registrations*, is the procedure.
  `scripts/update-vm.sh` refuses a dirty checkout, an unexpected remote and a
  missing backup confirmation; do not work around a refusal, fix the condition.
- Never stop-then-start. The new release comes up beside the running one, passes
  a health check, traffic flips, then the old one stops (2026-12-10 19:16:
  Cherry hit a 502 during a stop-then-start; 2026-12-15: a deploy script stopped
  a service before proving its replacement).
- After the deploy, sweep pin to pin at 390 and 1280 and report pass or fail with
  screenshots.
- Never call a deploy verified without looking at the live site.
- Feature flags flip as their own step, after both swaps. `pm2 save` so a reboot
  keeps the new version. (preference)

## 10. Trust and safety

- Never claim Aadhaar, PAN or identity verification that did not happen. Each
  badge is a separate reviewed check; a plan purchase or a published profile
  implies none of them, and holding a badge never confirms a phone number.
  (preference, and a hard line in §15)
- Never invent a profile, a member, a success story, a testimonial, a count or a
  badge, and never show a live counter that is real on staging and not in
  production (pinned by `frontend/tests/safety-factual-copy.spec.ts`, which fails
  on "100% anonymous" and similar).
- Contact details appear only after the member accepts and the privacy setting
  allows it. The QR carries no phone number (2026-11-23, PR179).
- Never send a member's photo or number anywhere without that member's consent.
- **Convention (not CI-enforced):** A parent's instruction is routing, not permission. Member data leaving the box, money, or account access needs the user's own words; a handoff, a memory of how it was done before, or an inferred mandate is not evidence. Refusing and saying which source you checked is the correct outcome (2026-12-16: the Drive upload was refused on exactly this ground).
- Report a scam to the member in plain words and keep the safety wording exact.

## 11. Payments

- Prices and plan contents come from `backend/interest.py` and the product rules
  in `README.md`. A price in a doc, a PR body or a screenshot is not the live
  price (2026-11-14: paid checkout has been off since the free launch, so a price
  on the pricing page is not proof money can be taken).
- A gateway proven in TEST mode is not a live gateway (2026-11-15: Razorpay was
  proven end to end in TEST, then Razorpay and Cashfree both refused matrimony
  merchants).
- Never enable live payments. `PAYMENTS_LIVE=false` until merchant approval, a
  webhook secret and a sandbox replay have all been verified.
- Never invent a payment reference, a UTR or a provider event. Payment is not
  identity verification.

## 12. Speed and SEO

- A page that opens slowly is not done, whatever the tests say (2026-12-10:
  Cherry reported slow clicks and a 502, and speed became a stated requirement).
  Measure on the phone width before you call a page finished.
- Crawler-facing copy is a claim like any other and must be true (2026-12-15,
  #389: untruthful crawler copy was rewritten).
- Every route carries metadata in both languages; the audit reports
  `metadata_i18n` when it does not. (preference: the audit reports it, it does not
  gate)
- Vendor and promo copy promises no reach, views, leads or delivery. The product
  rules in `README.md` say which sentences are allowed. (preference)

## 13. Backup and recovery

- Archive before any change to live state, and test the restore on a separate
  volume. `PRODUCTION-DEPLOY.md` §1 and *Rebuild and rollback* own the procedure;
  `scripts/backup-volume.sh` and `scripts/restore-volume.sh` refuse without their
  approval variables.
- Never restore over the live volume, never `docker compose down -v`, never
  rename the volume, never `chmod 777` (2026-11-10: a restart's startup cleanup
  deleted records, and there was no archive to put them back from).
- A restore is proven by comparing records and media, not by an exit code.

## 14. Never report being blocked

Find another route. Ask only for what genuinely needs a human: a decision only
Cherry can make, a secret only he can enter, an account only he owns. "Blocked" is
not a status you send, and neither is "waiting" (2026-12-09: workers sat idle
while the reporter sent "waiting on you" pings; the work should have continued).

## 15. Never do these

- Claim a verification that did not happen, or approve your own work.
- Invent a profile, member, story, testimonial or count.
- Send a member's photo or number anywhere without consent.
- Put synthetic records outside `backend/test_fixtures/`.
- Deploy on a red gate, or deploy without a tested rollback.
- Declare the site production ready: `PRODUCTION-DEPLOY.md` opens at NO-GO, and
  only recorded operator evidence changes that.
- Work around a refusal in `scripts/update-vm.sh`, `scripts/backup-volume.sh` or
  `scripts/restore-volume.sh`.

## 16. Handing work over

- Open the pull request on the head you verified, not on the branch name. Read the
  head from the API immediately before creating the PR and again before merging,
  and stop if it moved (#385 was opened on 61a0134d after the branch had moved to
  3d8a3c7d, and needed a force-push and a relabel).
- Force-push only when the person you report to says so, and only to correct a PR
  head. Never rebase onto a sibling commit: a second commit cut from the same
  parent as a pushed one is correctly rejected, and is rebuilt on the pushed head
  instead (2026-12-15: that happened to this file).
- A worker with no push credential hands over a thin bundle from the current main
  (`git bundle create x.bundle main..branch`) with its sha256 and the head it
  carries, and the pusher re-reads the remote ref before pushing.
- Full browser results are required before merge. If the browser jobs did not run,
  or did not fully pass, do not merge: report the skip and wait, because reporting
  it is not a substitute for it. The browser jobs run on every pull request to
  main and every push to main; a label change starts nothing, and a manual dispatch
  is diagnosis only, never a merge gate. `gate-completeness` fails unless every leg
  passed, so no diff can excuse a red or absent browser result, but a check only
  blocks a merge when a ruleset requires it, and no ruleset is active yet. The gate
  reports; the rule is yours to keep.
- **Convention (not CI-enforced):** A file another agent must read travels as an attachment or lives on a pushed branch. A /downloads path is private to its writer and temporary, so a path in a handoff is not a pointer the reader can follow (LESSONS 18).

### A shared `node_modules`, and the one thing you must not do to it

A lane can run a real `next build` and `tsc --noEmit`. The blocker was never that a build is
impossible on a lane's box; it was that nobody had put `node_modules` where a lane could reach
it. Measured on 2026-12-23 on the nine-commit search tree: a cold production build is 74 seconds
wall (the "Compiled successfully" line is 22 of them; typecheck and 141 static pages are the
rest), and a second build with `.next` present is 17.

- **One complete install lives at a stable path that survives a rebuild, and every lane
  hardlinks from it:** `cp -al <shared>/frontend/node_modules <worktree>/frontend/node_modules`.
  A second, no network, about a second. Do not put the shared copy under `/tmp`: scratch
  vanishes, and a shared tree that disappears is worse than none because lanes assume it is
  there.
- **The shared tree is READ ONLY.** `tsc`, `next build`, `npm run lint` and `npx` resolving a
  binary that is already installed are all fine. `npm install <anything>`, `npm ci`, and any
  postinstall script are not: hardlinks share inodes, so a dependency experiment inside the
  shared tree silently changes every other lane's tree at the same time.
- **A lane that needs a new dependency installs in its own tree**, from a copy rather than a
  hardlink (`cp -r`, or `npm ci` in that worktree), and says so in its handover.

Why this is in the working standard rather than in a message: on 2026-12-23 a branch reached CI
with four type errors that a build would have caught in seconds, because the lane that cut it
had no `node_modules` and said so. The gate is the backstop. A lane that can build does not push
an unbuilt branch in the first place.

### A backend test that is a script, and the exit code that lies in both directions

A backend test file that defines tests but calls none of them passes under pytest and proves
nothing. The matrix runs `backend/test_*.py` as a script, so a file with its own `check()` harness
and its own `__main__` is executed correctly by CI - but `pytest` on the same file collects nothing
and exits 5 with "no tests ran". Treat exit 5 as a false red, and check whether the file is a
script before believing either result. The shape to look for: no `def test_` functions, a
module-level harness, and an `if __name__ == '__main__'` block.

It cuts both ways, which is why it is written down: `backend/test_astro_guna_oracle.py` has 37
assertions and prints `{"pass": 37, "fail": []}` when run as a script, and collects as ZERO tests
under pytest - so the same file reads as a broken suite or as a silent pass depending on how it is
invoked. `ci.yml` runs them as scripts and `scripts/backend-scripts-run-something.test.mjs` checks
the shape, so the mechanism exists; this paragraph is for the human reading a log.

## 17. Checklists

**A release, branch to main.** 1. `git fetch origin` and rebase onto current
`origin/main`; a branch that is a sibling of main is not a release. 2. Run what
CI runs, from `README.md` *Validation commands*. 3. Read `git diff --stat
origin/main...HEAD` and confirm it is the change you meant. 4. Fast-forward only;
no force-push. 5. Report the head SHA and what is still unverified.

**A deploy.** 1. Gate green, and know that all seven legs ran and passed
(`gate-completeness`), the browser legs included.
2. Archive and checksum taken; restore tested on a separate volume. 3. Previous
release kept as the rollback point. 4. New release up beside the old one, health
checked. 5. Traffic flipped, then the old one stopped. 6. Sweep 390 and 1280 with
screenshots. 7. Report merged, deployed and live-verified separately.

**A copy change.** 1. Follow the string to the component the route renders, and
quote the page title. 2. Check every Latin word against `ALLOWED_ENGLISH`.
3. Read it aloud as a sentence. 4. Change both languages, and update the pin's
behavior rather than its phrase. 5. Run `npm run i18n:audit` (report) and the copy
checks in `npm run test:static` (gate). 6. Screenshot both widths.

**A security change.** 1. State what it protects and who it affects. 2. Try to
break it the way an attacker would, before shipping. 3. Check the diff for
secrets and the logs for member data. 4. Confirm the guard is on the server, not
only in the UI. 5. Report what is still open.

**A test that is supposed to prove something.** 1. Name the behavior in the test
title. 2. Watch it fail first, for the right reason. 3. Confirm it executed, by
counting it in the output. 4. Assert behavior; locate by role or test id, never by
copy. 5. Re-run the whole file, not just the one test.
