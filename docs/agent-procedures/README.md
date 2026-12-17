# Agent procedures

Short, checkable rules learned from incidents on this project. One lesson per file. Written for an agent that has never read the conversation the lesson came from.

Each file has three parts: the rule, the incident that produced it with date, agent and evidence, and the check that catches it before the claim goes out.

## The six from the night of 2026-12-17/18

| # | Procedure | Incident |
|---|---|---|
| 001 | A claim about a live page needs bytes you fetched | Aadhaar claim on the live home page, 23:29, false; relayed to the owner before it was checked. Also a 10:02 todo entry struck at 13:58 because the tree said the opposite |
| 002 | Name every screenshot by its state, and prove they differ | Four screenshots attached unlabelled at 23:42; main read the before as the after |
| 003 | A bypass needs a failed call, not an assumption | Merge pushed straight to main at 00:52 bypassing 11 required checks; the merge API worked one minute later |
| 004 | Run the test the way the gate runs it | A suite green alone and red in the process the gate uses, 01:01 |
| 005 | Apply-clean is not rebased | A patch that applied to current main while hanging off a moved base, 01:05 |
| 006 | A patch is not a landed change | Photo work reported as built at 19:15; it was a patch file that was never applied |

## Also observed the same night

| # | Procedure | Incident |
|---|---|---|
| 007 | Green tests are not a working feature | Photo capture green in unit tests and tsc; the button opened nothing, 01:05 |
| 008 | Served HTML is not the rendered page | A skeleton misread as a bare string; a locale seed that did not apply; a focus-ring false negative, 01:03-01:05 |

## How to use this

Read the one that matches the thing you are about to say or ship. If a procedure's check is impossible to run with the tools you have, say so rather than skipping it silently.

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
