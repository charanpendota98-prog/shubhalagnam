# Scoreboard

Four numbers the owner asked for on 2026-12-21 01:59, which rules and gates cannot answer: is the team getting better. Thirty-six rules and a full gate tell you what was decided and what was checked. They do not tell you whether a rule took.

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

**Definition.** The support bot's answers against the eval set, as two numbers: strict, where the answer contains the required fact and no contradiction, and shown, where the required fact appears anywhere in the reply. The set's size travels with the numbers.

**Source.** `qa/chatbot-eval/latest.json`, written by the eval run itself: `{ "questions": 117, "strict": 0.735, "shown": 0.915, "at": "<ISO>" }`.

**Today.** UNKNOWN. The numbers 0.735 strict and 0.915 shown over 117 questions were reported to me by main on 2026-12-21, and no file in the tree at `2cce76e` contains them. A number quoted from a message is what this row exists to refuse.

## 4. First-try success rate

**Definition.** Of the PRs that ran the gate, the share whose first gate run concluded green. A PR whose first run failed and whose second passed counts against us. Cancelled and still-running first runs are excluded from the denominator and named in the note.

**Source.** the workflow runs, grouped by head sha, earliest run per head.

**Command, as run on 2026-12-21:**

```
curl -s "https://api.github.com/repos/charanpendota98-prog/shubhalagnam/actions/workflows/388690553/runs?per_page=100&event=pull_request" > runs.json
node scripts/scoreboard.mjs --runs runs.json
```

## Today, 2026-12-21 02:03 IST

| Metric | Value | Source |
| --- | --- | --- |
| escaped-bugs | UNKNOWN | UNKNOWN: no register at docs/agent-procedures/escaped-bugs.json: a row needs the PR that shipped it, the date it was found, who found it and the verification that caught it |
| test-coverage | UNKNOWN | UNKNOWN: no coverage artifact is produced by any gate: frontend/package.json has no coverage script and the backend runs no --cov, so there is nothing to read |
| chatbot-accuracy | UNKNOWN | UNKNOWN: no eval output at qa/chatbot-eval/latest.json: the eval must write its own strict and shown counts there, and this row reads them rather than accepting a number from a message |
| first-try | 51/83 = 61.4% (13 cancelled and 4 still running, excluded from the denominator) | workflow runs, earliest run per head sha (100 heads, 2026-12-20T03:15:25Z to 2026-12-20T20:30:55Z) |

## What would turn each UNKNOWN into a number

- **Escaped bugs:** the first row in the register, written when the defect is found rather than reconstructed later.
- **Coverage:** one coverage step in one gate that writes an artifact. The cost is a dependency and a slower job on a small box.
- **Chatbot accuracy:** the eval writing `qa/chatbot-eval/latest.json` as its last step, so the number has a file behind it.
- **First-try:** nothing to build. It needs the runs export, or a token, at the moment the scoreboard is read.

## How it is read

Not daily. One day's first-try is noise: 61.4% over 100 heads is a baseline, not a verdict. Read it weekly against the previous week, and read an UNKNOWN row as a question for whoever owns that number, not as a zero.
