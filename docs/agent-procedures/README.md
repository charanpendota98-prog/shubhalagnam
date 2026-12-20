# Agent procedures

Short, checkable rules learned from incidents on this project. One lesson per file. Written for an agent that has never read the conversation the lesson came from.

Each file has three parts: the rule, the incident that produced it with date, agent and evidence, and the check that catches it before the claim goes out.

## The six from the night of 2026-12-17/18

| # | Procedure | Incident |
|---|---|---|
| 001 | A claim about a live page needs a check you ran, on the right instrument | Aadhaar claim on the live home page, 23:29, false; relayed to the owner before it was checked. Also a 10:02 todo entry struck at 13:58 because the tree said the opposite |
| 002 | Name every screenshot by its state, and prove they differ | Four screenshots attached unlabelled at 23:42; main read the before as the after |
| 003 | A bypass needs a failed call, not an assumption | Merge pushed straight to main at 00:52 bypassing 11 required checks; the merge API worked one minute later |
| 004 | Run the test the way the gate runs it | A suite green alone and red in the process the gate uses, 01:01 |
| 005 | Apply-clean is not rebased | A patch that applied to current main while hanging off a moved base, 01:05 |
| 006 | A patch is not a landed change | Photo work reported as built at 19:15; it was a patch file that was never applied |

## Also observed the same night

| # | Procedure | Incident |
|---|---|---|
| 007 | Green tests are not a working feature | Photo capture green in unit tests and tsc; the button opened nothing, 01:05 |
| 008 | Served HTML is not the rendered page | Three instruments, three answers on one unchanged build, 23:35 to 01:18; and a skeleton string served and never seen, 01:03 |
| 009 | Corroboration is not evidence | A stale reader copy made an old claim look current; two agents agreed because they shared one instrument; the owner was told a correction was wrong, 01:16-01:19 |
| 010 | Assert the effect, not the call | 141 passed while the writes it exercised were refused at the CSRF gate, and five cases accepted [200, 403] as a pass |
| 011 | A refusal is not a null | An audit printed "Plan: None, Credits: None" from the fields of a 400 refusal, and read as a product state |
| 012 | A script nobody runs is not a test | Three scripts with no runner, two of which printed their failures and exited 0; 107 failures nobody had seen |
| 013 | A limit that lives only in a docstring | One face check at a time per box, written only in a docstring; nine of ten concurrent registrations refused |
| 014 | Call it the way the route calls it | A unit test passed an unfiltered pool while the route passed a filtered one, and the empty state blamed the wrong thing |
| 015 | A guard that matches a name | TopPicks.tsx imported, never rendered for two months, counted as covered by two guards that read source |
| 016 | A gate that stops at the first failure | Four pytest suites and most backend scripts had never run at all |
| 017 | Unclassified is not absent | A 25-second sweep timeout was the only reason a 100-registration file had no classification |
| 018 | A launch killed by its own probe | The first deploy flip exited silently at its first poll, before the health check it existed to feed |
| 019 | A pipe reports its last stage | A pipeline inside an if took its status from tail, so a failing command reported success |
| 020 | A length is not a change | A label swapped for one of the same length, and the no-response test saw nothing |
| 021 | Measurement and evidence | Six rules about the evidence itself: a moment is not a state, a thumbnail is not a finding, a scan reports its coverage, a query string does not defeat a cache, a test is not repaired to agree, a backup is not opened by a hash |

## Added by the daily cycle

| # | Procedure | Incident |
|---|---|---|
| 022 | Open the artifact before you alarm on it or delete it | Plaintext member data reported in `/tmp` from a directory name, 02:33; the directory held only the encrypted archive and its sidecar, and it had already been deleted |
| 023 | A missing path is usually the wrong directory | A `wc` failed in the environment without the clone and a 27KB file was nearly reported lost, 17:59; a `sha256sum` failed the same way at 18:23 and the chain stopped while the report read as though it had run |
| 024 | The instrument you can reach is not the authoritative one | A fetch tool without a cache-buster returned a stale home page with an Aadhaar claim, four false defects and a legal-risk paragraph, 2026-12-19; the cache-busted raw read is 196,006 bytes with zero occurrences |
| 025 | A three-way apply that exits 0 has not told you what it did | `git apply --3way` re-added a card gate main already had, exit 0 and no conflict, so `guarded_profile_card` held the same predicate and the same 404 twice, 2026-12-19 14:42 |
| 026 | A spec is not delivered until parity prints 0 | Three specs from three authors in one day passed in their own environments and were run by nothing; parity caught each one after the patch was sent, 2026-12-19 |
| 027 | Verifying what the site does | Forty entries. Twenty rules, a protocol for measuring on a shared box and one fact entry from the 2026-12-19 verification failures, each with a status read against main: instrument authority, guard-in-a-helper, the unauthenticated IDOR accusation, the unsalted hash, the undated green, the success signal that does not mean success, and the failure signal that does not mean failure. Twelve added 2026-12-20, read against main `1ace23a`: a release's contents are a diff of two shas, a rollback claim needs a resident release and a measured serve, and a ruling that cannot be satisfied is worse than a wrong one. Two more from 2026-12-21, both the owner's: every claim carries one of three labels (VERIFIED, INFERRED, UNKNOWN), and an earlier result is re-run rather than re-read. One more, also 2026-12-21: a spec asserts the property it exists to protect, not the current state. Two more, same night: a local hook runs the gate's own commands and fails closed only on what it ran, and a local check wired into a chain it runs needs a recursion marker. One more from 2026-12-21, from the owner's agent pack rather than a night here: a reply that claims an action nobody performed |

## How to use this

Read the one that matches the thing you are about to say or ship. If a procedure's check is impossible to run with the tools you have, say so rather than skipping it silently.

Before you measure anything or add a guard, read `../procedures/MEASURING-AND-GUARDING.md`: six ways an instrument lies, the three-scans rule, and the rule about predicting the number before you measure.

## Keeping it current

Retire a procedure when the condition at the bottom of its file becomes true (usually: the tooling now does the check for you). Add one when a new incident teaches something the list does not already cover. Do not add a procedure without an incident, a date and a check.

## Skill packs

One pack per live lane, at `skills/<lane>.md`, each with the lane and its edges, the standard, the steps, the traps from that lane's own incidents, the evidence a report must carry, the handoff, what the agent has never done, and who checks it.

| Lane | Agent | What it owns |
|---|---|---|
| release-and-gate | 01M9JC62PHNHG4C699YCCS80GP | applying, gating, merging, deploying, and the rung it can prove |
| page-planning | 01MA20Q7BVJ7X3PWT70V5BWBM0 | the route register, the stage board, and the next page's plan |
| served-bytes-and-guards | 01M9VYVNQ23TJPNVRRANWXTN9K | what the served bytes say, and the guards that keep copy true |
| grants-and-privacy | 01MA1XR81QN92WCG1PB0KZMCD9 | per-viewer grants for birth details and photos, and their log |
| trust-and-safety | 01M9VYVMRZZWYV5HWRD3CK535E | fake profiles, duplicate photos, scam wording, report and block |
| member-data-rights | 01MA1ZNNHSW7BG6P4Z0GHTM5Y6 | closure, deletion, export, erasure, and proof the path matches the copy |
| registration-and-capability | 01M91ADY36JYPH9AS77AYPAT03 | the wizard, photo capture, and the capability check |
| community-consent-and-posting | 01MA2JB15C38M9755SFRPHYTQP | the consent record, the channel map, the queue and the dry run |
| verification-and-live-proof | 01M9YAH5FBWD9TX1CQMRK7HXW2 | proving or disproving the live site, page by page |
| performance-and-speed | 01M9VYVKXV2VQKBNA91RKAZT01 | how fast it is on a phone, measured |
| premium-ui-and-interaction | 01M98T8BC6D95NYMDKGC7TK78P | the interaction layer and whether it looks made |
| backup-and-uploads | 01M9Y4SC79SKQKSXV17Q37QKY7, 01M9WTNSNZCZH1M086HKA6D8V0 | getting archives off the box and proving they arrived |
| matching-engine | 01M9Z489YQ2Q6Q22K12FN7EDDZ | the preference model, the scoring, the order |
| reporting-and-handoff | every lane | the message a person can act on in ten seconds |
| telugu-copy | 01MA2R35W6W4G4HBFAYDDDCGEB | every word a member reads, in both locales |
| community-names | 01MA14VBK5AK2X0RPZR7DXY9C9 | sourced community names for the directory |
| gate-integrity | 01MA1NKVK40TBVA96BCDA9XFZB, 01MA1H3ZJENMNMC2JGPTFEPYX8 | whether a check can pass without doing its work |
| staging-and-sessions | 01MA1CB4C6JWJC27ESMPY95NFP | the difference between what staging tests and what production does |
| visual-upgrade | 01MA2J3FQA2NJP27VD921ZB3BN | the scenes, the motion, the band, and the crop at 390 |

## Playbooks

The front sheet a lane reads at the start of a run: `playbooks/<lane>.md`, twenty to forty lines, carrying what the lane owns and does not, the invariants it must not break with the file and line that enforce them, its own proof standard, the three mistakes it has already made and what catches them, and where its open work lives. The deep version stays in `skills/<lane>.md`; a playbook points at it rather than repeating it.

**The rule that makes this improvement rather than documentation:** an entry that is only a habit gets promoted to a guard within a week or it is deleted. Nothing sits in a playbook for two weeks without a check behind it or a stated reason it cannot be checked.

## Lanes not written, and why

Nineteen lanes are grounded in a transcript read tonight. Six are named here rather than written, because a pack written from a lane's name is worse than none:

- **Request tracking and the master list.** No agent owns it; Main holds it.
- **The improvement loop.** This directory's own agent. A pack for yourself is a mirror, not a tool.
- **Deep feature analysis.** The agent was deleted on 2026-12-18, so the lane does not exist.
- **Per-page builder lanes** (home, register, matches, profile). One pipeline agent plans all four and builds none; no builder agent exists per page.
- **Payments and the 200 rupee tier.** In the chats table and blocked on a gateway decision; its transcripts were not read, so it is named, not written.
- **Biodata and PDF export.** In the chats table; not read, so named rather than guessed.

## Status

All eight were observed on 2026-12-17/18 in this project's agent fleet. The five standing rules in `STANDING-RULES.md` are in force from 2026-12-18; each procedure names the rule that enforces it.

Every procedure also states the condition under which it retires. A directory that only grows becomes noise, so a rule whose incident no longer exists should be deleted rather than kept for comfort.
