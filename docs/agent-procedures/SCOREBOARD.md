# Scoreboard

Every number below was computed by `node scripts/scoreboard.mjs` from the tree or from a
check that ran. Nothing here is typed by hand, and nothing here is an estimate.

```bash
node scripts/scoreboard.mjs           # print today's row
node scripts/scoreboard.mjs --write   # write metrics/<date>.json and refresh the table
node scripts/scoreboard.mjs --runs runs.json   # first-try success, from workflow runs
```

`.github/workflows/daily-retro.yml` runs `--write` at 02:15 IST and opens one pull request
with the result. That workflow does not run an agent; it recomputes numbers and hands them
to a person.

## The numbers

<!-- scoreboard:begin -->
| Date | Escaped bugs | First-try success | Chatbot eval accuracy | Chatbot hallucinations | Guards executed | Procedures | Commits (24h) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-21 | UNKNOWN | UNKNOWN | 100.0% | 0 | 14/54 | 37 entries, 8 with a check | 108 |
<!-- scoreboard:end -->

## What each column is

- **Escaped bugs**: defects found by the owner or a member after a task was reported done.
  **UNKNOWN**, and it will stay unknown until something records it: an issue labelled
  `escaped-bug` would make it countable.
- **First-try success**: tasks accepted by review without a rework round. **UNKNOWN** for
  the same reason: reopened or amended pull requests would make it countable.
- **Chatbot eval accuracy**: `chatbot/evals/run_evals.py`, the share of scored cases where
  `backend/support_bot.answer()` returns the expected answer shape and card. It measures
  card selection, not whether a card is true.
- **Chatbot hallucinations**: refusal-shaped questions answered with a product card. This
  is the failure that costs trust, so the eval fails the run on any occurrence.
- **Guards executed**: guard scripts a merge gate actually runs, out of every guard script
  in the tree (`frontend/scripts/gate-parity.mjs`). The rest are listed with a reason.
- **Procedures**: entries in `docs/agent-procedures/027-verifying-what-the-site-does.md`,
  and how many of them name a check rather than resting on attention.
- **Commits (24h)**: `git log --since="24 hours ago"`. A count of activity, not of progress.

## Where each number comes from

A cell is a claim with a source, and the source is a file, a command or a run id a reader can
re-run. These are the sources, in the order the row prints them.

- **Escaped bugs** and **repeat mistakes**: nothing records them yet. The row prints UNKNOWN
  with the reason rather than a zero, because zero is a measurement and this is an absence.
- **First-try success**: `--runs <file>`, a JSON array of workflow runs (or an object with
  `workflow_runs`). Runs are grouped by head sha, the earliest run per head is the one that
  counts, and a cancelled or still-running first run leaves the denominator instead of
  counting as a failure. Without `--runs` the cell is UNKNOWN with the reason.
- **Chatbot eval accuracy**: `metrics/support_bot_eval.json` when the eval has written one,
  and `chatbot/evals/run_evals.py --json` when it has not. The file wins, because running
  the eval again would measure a different run and quietly replace what the file says.
- **Chatbot hallucinations**: the same source as accuracy, and UNKNOWN whenever that source
  is unreadable, so a broken eval cannot look like a clean one.
- **Guards executed**: `frontend/scripts/gate-parity.mjs`, which fails rather than reports
  when a guard it cannot see is not wired.
- **Procedures**: the `## N.` headings and `**Enforced by:**` lines in
  `docs/agent-procedures/027-verifying-what-the-site-does.md`.
- **Commits (24h)**: `git log --since="24 hours ago"`. A count of activity, not of progress.

## The bar: floor, target, and "not ratcheted"

When the eval result carries `gate.floor` and `gate.target`, the accuracy cell prints the
number and the bar in the same cell and says which of the two the number meets. The floor is
the enforced bar; the target is what the team is aiming at; a number between them passes the
floor and misses the target. A number printed alone invites a comparison the reader cannot
make.

A metric file written with `ratcheted: false` is a coverage set: it was measured with the
answers in view, so it is named beneath the row and is never the measure. When a ratcheted
file and a coverage file both exist, the ratcheted one is the number and the other is named
in the line beneath it.

## Tying a number to the question set it was measured on

An eval score is a score against a question set, and the set changes.
`metrics/support_bot_eval.json` names the set it ran (`set.file`, `set.sha256`), and the
scoreboard hashes the set in the tree and compares the two. A mismatch, a missing set, or a
set that is not in the tree makes the cell UNKNOWN with both hashes named, because a score
from a different set of questions is not a score for this one. Re-running the eval is the fix.

## What a row that stays UNKNOWN means

It means the record the number needs does not exist yet, and the reason names the record that
would make it exist. A row that stays UNKNOWN for three days is itself the finding: the number
is not missing because nobody looked, but because nothing records it. That is a decision about
what to build, not a reason to type a number in.

## What this scoreboard will not do

It will not compare two days and call the difference improvement. A commit count, a guard
count and an eval accuracy are not a rate of getting better; they are three things that
would go the wrong way if the team were getting worse. The reading is a person's job, and
the file says so because a table with a trend column invites exactly that mistake.
