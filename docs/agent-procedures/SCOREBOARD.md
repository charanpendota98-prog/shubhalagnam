# Scoreboard

Four numbers the owner asked for on 2026-12-21 01:59, which rules and gates cannot answer: is the team getting better. Thirty-nine rules and a full gate tell you what was decided and what was checked. They do not tell you whether a rule took.

**The rule that makes it worth having.** No number here is typed. `scripts/scoreboard.mjs` computes each row from a named source, and prints UNKNOWN with the reason when it cannot compute one. A scoreboard someone can type into is worse than none, because it will look like progress. A row that stays UNKNOWN for three days is itself the finding.

## 1. Escaped bugs

**Definition.** A defect that a merged, green PR shipped, and that a later verification found: found by the verifier lane, by an independent check, or by the owner, and not by a gate at the time the PR merged. A defect found before merge is not escaped. A defect a later gate catches is not escaped either; that is a gate that ran late.

**Source.** `docs/agent-procedures/escaped-bugs.json`, one row per defect:

```json
{ "pr": 610, "shipped": "<sha>", "found_at": "<ISO>", "found_by": "verifier|owner", "caught_by": "<what found it>", "summary": "<one line>" }
```

**Today.** UNKNOWN, because the register does not exist. The definition is written before the first row so that the first row cannot redefine it.

## 2. Test coverage

**Definition.** The share of executable lines that the gates' own test runs execute, as reported by a coverage tool a gate runs. Not the share of files named in a test.

**Source.** a coverage artifact on disk: `frontend/coverage/coverage-summary.json` or `backend/coverage.xml`.

**Today.** UNKNOWN. `frontend/package.json` has no coverage script and the backend runs no `--cov`, so nothing produces the artifact. Adding a tool is a decision with a cost on a 1 GB box, not something to install inside a scoreboard.

## 3. Chatbot accuracy

**Definition.** The support bot's answers against its question set, as strict (the required fact is present and nothing contradicts it) and shown (the fact appears anywhere in the reply), each with its counts, plus the gate's target, so the number is read against its bar rather than on its own.

**Source.** `metrics/support_bot_eval.json`, written by the eval on every run, including in CI:

```json
{ "metric": "support_bot_eval", "generated_at": "<ISO>",
  "set": { "name": "...", "version": 1, "file": "qa/chatbot-eval/questions.json", "sha256": "...", "questions": 117 },
  "strict": { "correct": 86, "of": 117, "rate": 0.735 },
  "shown": { "correct": 107, "of": 117, "rate": 0.9145 },
  "by_language": { "en": {}, "te": {}, "tenglish": {} },
  "gate": { "target": 0.95, "enforced": false, "passes": false } }
```

**One measure, one file.** `metrics/` may hold more than one `support_bot_eval*` file. The row reads the ratcheted one, and a file marked `ratcheted: false` is named in a line beneath the row rather than listed beside it, because two numbers side by side invite a comparison that means nothing: the golden+holdout set measures quality, and a coverage set written with the answers in view measures whether the cards cover the questions.

**The headline number is accuracy when the file carries it.** The floor and the target apply to accuracy; strict and shown are printed beside it as sub-measures. A file without accuracy is read on strict, as before.

**Why the set hash is in the file.** A score without its question set cannot be compared to anything. The row re-hashes `set.file` and prints UNKNOWN when the two disagree, so a changed set reads as "re-run the eval" rather than as a drop in accuracy. That is the "different measurement" problem solved in the data instead of in a sentence.

**Today.** The bot lane's committed result is strict 86/117 = 0.735 and shown 107/117 = 0.9145 against a 0.95 target that is not enforced and does not pass. The scoreboard prints those numbers only when `metrics/support_bot_eval.json` is in the tree and its set hash matches the fixture; until that file lands, the row says UNKNOWN with that reason.

## 4. First-try success rate

**Definition.** Of the PRs that ran the gate, the share whose first gate run concluded green. A PR whose first run failed and whose second passed counts against us. Cancelled and still-running first runs are excluded from the denominator and named in the note.

**Source.** the workflow runs, grouped by head sha, earliest run per head.

**Command, as run on 2026-12-21:**

```
curl -s "https://api.github.com/repos/charanpendota98-prog/shubhalagnam/actions/workflows/388690553/runs?per_page=100&event=pull_request" > runs.json
node scripts/scoreboard.mjs --runs runs.json
```

## Today, 2026-12-21 02:08 IST

| Metric | Value | Source |
| --- | --- | --- |
| escaped-bugs | UNKNOWN | UNKNOWN: no register at docs/agent-procedures/escaped-bugs.json: a row needs the PR that shipped it, the date it was found, who found it and the verification that caught it |
| test-coverage | UNKNOWN | UNKNOWN: no coverage artifact is produced by any gate: frontend/package.json has no coverage script and the backend runs no --cov, so there is nothing to read |
| chatbot-accuracy | UNKNOWN | UNKNOWN: no eval result at metrics/support_bot_eval.json: the eval writes it on every run, and this row reads it rather than accepting a number from a message |
| first-try | 51/83 = 61.4% (13 cancelled and 4 still running, excluded from the denominator) | workflow runs, earliest run per head sha (100 heads, 2026-12-20T03:15:25Z to 2026-12-20T20:30:55Z) |

## What would turn each UNKNOWN into a number

- **Escaped bugs:** the first row in the register, written when the defect is found rather than reconstructed later.
- **Coverage:** one coverage step in one gate that writes an artifact. The cost is a dependency and a slower job on a small box.
- **Chatbot accuracy:** the eval writing `qa/chatbot-eval/latest.json` as its last step, so the number has a file behind it.
- **First-try:** nothing to build. It needs the runs export, or a token, at the moment the scoreboard is read.

## How it is read

Not daily. One day's first-try is noise: 61.4% over 100 heads is a baseline, not a verdict. Read it weekly against the previous week, and read an UNKNOWN row as a question for whoever owns that number, not as a zero.
