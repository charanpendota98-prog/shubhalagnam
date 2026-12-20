# CLAUDE.md

This file is a pointer. The rules are not here; a second rulebook is how two sources of
truth start disagreeing.

| What you need | Where it is |
| --- | --- |
| The rules, each with the incident that produced it and the check that catches it | `docs/agent-procedures/027-verifying-what-the-site-does.md` (34 entries) and `docs/agent-procedures/README.md` |
| Short lessons in one form: symptom, cause, rule | `LESSONS.md` |
| The numbers, and what they do and do not mean | `docs/agent-procedures/SCOREBOARD.md`, produced by `node scripts/scoreboard.mjs` |
| The fifteen role definitions and which of them a gate enforces | `.claude/agents/README.md` |
| Repeatable procedures | `.claude/skills/*/SKILL.md` |
| The pre-push hook | `bash scripts/install-git-hooks.sh`, then `bash scripts/hooks/pre-push --help` |
| What actually blocks a merge | `.github/workflows/ci.yml`: seven legs, rolled up by `gate-completeness` |

## The four things that are true here

1. The gate is the authority. A rule the gate enforces is a rule; a rule in a markdown
   file is a rule someone is hoping will be followed.
2. Proof or it did not happen: no "fixed", "done" or "set" without the command and its
   output.
3. Never guess. Read the code, the workflow, or the test that owns the fact.
4. One change at a time, with the checks after each. The same mistake twice means stop,
   find the root cause, write the regression test.

When this file and any other file disagree, the gate wins, then `docs/agent-procedures/`.
