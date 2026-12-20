---
name: daily-retro
description: Close a day of work: recompute the scoreboard, read the day's mistakes, and turn each into a check. Use at the end of a day, or after an incident.
---

# daily-retro

## 1. Compute, do not remember

```bash
node scripts/scoreboard.mjs --write
python3 chatbot/evals/run_evals.py --json
cd frontend && node scripts/gate-parity.mjs
git log --since="24 hours ago" --stat
```

The scoreboard writes `metrics/scoreboard-<date>.json` and refreshes the table inside
`docs/agent-procedures/SCOREBOARD.md`. Escaped bugs, first-try success and repeat mistakes
are `UNKNOWN` on purpose: nothing records them, and a guessed number is worse than a blank.

## 2. Read the day

Look at the diffs, the red runs, and the nightly issue `scripts/nightly-alert.mjs` opens.
For each mistake, find the cause. Then decide which of these it becomes:

- a guard in `test:static` (a `scripts/*.test.mjs` file, wired into `package.json`),
- a browser spec in `frontend/tests/` (discovered automatically),
- a backend test in `backend/tests/`,
- an entry in `docs/agent-procedures/027-verifying-what-the-site-does.md`,
- nothing, with the reason written down.

## 3. Write the entry the way 027 requires

Rule, the incident that produced it with date and evidence, and the check that catches it.
No incident, no entry. Say whether a test enforces it or it rests on attention.

## 4. What this skill may not do

- Delete a rule without Cherry's approval. An obsolete rule is a question to him, with the
  entry quoted.
- Report a number it did not compute.
- Change product code. Tests, docs, guards, evals and rules only.
- Push to main. Open a branch and a pull request.

## Report

```
Day / Computed row (verbatim) / Mistakes found /
| mistake | root cause | check added | or "no check possible, why" |
027: <entries added, or "none: covered by N">
Needs Cherry: <obsolete rules, quoted, or "none">
```
