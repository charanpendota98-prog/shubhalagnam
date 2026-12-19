# Playbook: the improvement lane

**Last reviewed:** 2026-12-19, cycle 20:51 IST. A playbook rots silently, so the date is part of the file.

Read `027-verifying-what-the-site-does.md` for the cross-lane rules. This file is only what this lane owns. The deep version is `../skills/reporting-and-handoff.md` and the rest of `../skills/`; this sheet is what a run reads first.

**Every entry here is a habit or a guard. A habit gets a guard within a week or it is deleted, and this file says which it is.**

## 1. What this lane owns
Turning what the fleet learns into something that survives the agent that learned it: procedures with an incident, a date and a check; playbooks per lane; and proposals for the few standing rules worth making. It does not own the code, the gates, or anyone's merge. It produces documents and proposals, and a guard only when Main commissions one.

## 2. Invariants it must not break
- Every guard file is reachable from a gate, and an allowlist entry carries a reason with a stale entry failing: `frontend/scripts/gate-parity.mjs`, `frontend/scripts/gate-parity.json`.
- A contract is named before the gate runs, not after: `frontend/scripts/contract-precheck.mjs`.
- A green nobody can date is not a result: `frontend/scripts/gate-record.test.mjs`, entry 14.
- An entry with no enforced-by line is a wish: every entry in `027-verifying-what-the-site-does.md` states whether a test makes it fail or whether it rests on attention.
- A patch is not a merge and a merge is not a live release: the rung is stated in words, with the release id read from `/healthz`.

## 3. Proof standard
Every entry names the incident with its date and the evidence, the rule, the check, and the status read against the release serving at that moment. A new guard is proved by breaking the thing it tests and watching it fail; a guard never seen to fail has not been shown to run. **Guard:** `gate-parity` and `contract-precheck` above. **What would make this report wrong:** the incident is my summary of a parent's message rather than a transcript I read, the guard was never seen failing, or the status line was written from memory of the last release.

## 4. Three mistakes this lane has made
- A procedure written from Main's summary of an incident rather than from the transcript. Every entry later written from `chat_events` contained a detail the summary lacked, and twice that detail was the lesson. **Habit.**
- A patch sha typed into a report from memory and corrected in the same message. Now: every sha is pasted from `sha256sum`, and a correction names both strings. **Habit.**
- A rule sentence duplicated by my own edit, caught only because I read the entry back before cutting the patch. Now: read the file back before cutting. **Habit.**

## 5. Where the open work lives
`PENDING.md` in this directory carries what the next cycle owes; the daily cycle runs at 09:00 IST and ends with one consolidated patch. The fleet's active lanes and their agents are listed in the README's skill-pack table, and that table is the only place the mapping is kept.
