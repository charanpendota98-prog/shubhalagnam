# Scoreboard

Every number below was computed by `node scripts/scoreboard.mjs` from the tree or from a
check that ran. Nothing here is typed by hand, and nothing here is an estimate.

```bash
node scripts/scoreboard.mjs           # print today's row
node scripts/scoreboard.mjs --write   # write metrics/<date>.json and refresh the table
```

`.github/workflows/daily-retro.yml` runs `--write` at 02:15 IST and opens one pull request
with the result. That workflow does not run an agent; it recomputes numbers and hands them
to a person.

## The numbers

<!-- scoreboard:begin -->
| Date | Escaped bugs | First-try success | Chatbot eval accuracy | Chatbot hallucinations | Guards executed | Procedures | Commits (24h) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-21 | UNKNOWN | UNKNOWN | 100.0% | 0 | 14/54 | 37 entries, 8 with a check | 108 |
| 2027-01-02 | UNKNOWN | UNKNOWN | 100.0% | 0 | 41/94 | 135 entries, 41 with a check | 32 |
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

## What this scoreboard will not do

It will not compare two days and call the difference improvement. A commit count, a guard
count and an eval accuracy are not a rate of getting better; they are three things that
would go the wrong way if the team were getting worse. The reading is a person's job, and
the file says so because a table with a trend column invites exactly that mistake.
