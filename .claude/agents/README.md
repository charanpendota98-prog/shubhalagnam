# Agent team

Fifteen role definitions for Claude Code, one file each. A file is a briefing for a
subagent, not a gate: it changes nothing about what CI runs. What makes it worth having is
that each one names the lane that does that role today, the check that actually enforces it,
and whether that enforcement is real or only described.

## The honest answer to "do we have fifteen agents or fifteen documents"

**Ten roles have a gate behind at least part of the work. Five are documentation only.**

| Role | Lane that does it today | Gate that enforces it | Gated or Described |
| --- | --- | --- | --- |
| orchestrator | `release-and-gate` (`01M9JC62PHNHG4C699YCCS80GP`) | `gate-completeness` + `gate-record`, on the verdict only | Described |
| architect | `page-planning` (`01MA20Q7BVJ7X3PWT70V5BWBM0`) | `backend/test_route_inventory.py`, `dynamic-route-metadata`, `locale-path`, `caste-slug-proxy-agreement` | Gated (route register only) |
| backend-dev | none dedicated; `release-and-gate` ships it | `Backend regression matrix` | Gated |
| frontend-dev | none dedicated; `release-and-gate` ships it | `Frontend lint, static gates, and production build` + `Responsive viewport checks` | Gated |
| ai-chatbot-engineer | none | `test:supportbot` (the bot UI) | Gated (UI); answer quality described |
| payments-dev | none; Cherry decides the provider | `test_gateway_webhooks`, `test_capture_provider_binding`, pricing snapshot | Gated (code paths); provider choice described |
| qa-tester | `served-bytes-and-guards` (`01M9VYVNQ23TJPNVRRANWXTN9K`) | 8 responsive shards + `test:axe` + `browser-qa` + `gate:parity` | Gated |
| bug-fixer | `release-and-gate` | the suite the fix touches | Described (no gate proves a root cause) |
| security-auditor | `served-bytes-and-guards` | `supply-chain` + `test_member_endpoint_guards` + CSRF coverage | Gated (a slice); XSS and file boundaries described |
| code-reviewer | `contract-precheck` (advisory) + Arena (review-only) | none | Described |
| devops | `release-and-gate` | `containers`, `release-artifact` self-check, `gate-record`, `nightly-live` | Gated (build and artifact); the deploy itself described |
| seo-content | `page-planning` + `served-bytes-and-guards` | `sitemap-dates --check` (nightly), `robots-*`, `directory-schema`, `cms-title`, `dynamic-route-metadata` | Gated |
| i18n-telugu | `served-bytes-and-guards` | `telugu-vocabulary`, `locale-path`, `i18n-assertion-guard`, `i18n-money-copy`, font guards | Gated (vocabulary and routing); `i18n-audit` is report-only |
| docs-writer | none | none | Described |
| retro-agent | the daily cycle behind 027 entries 23 to 39 (a person, no agent id) | none; its output is reviewed in the daily metrics PR | Described |

The five with nothing behind them: orchestrator, bug-fixer, code-reviewer, docs-writer,
retro-agent. A file that claimed a gate for those would be worse than no file, because the next
reader would trust it.

## What the merge gate actually is

`.github/workflows/ci.yml` has seven verdict legs - `backend`, `frontend`, `browser-visual`
(eight shards), `browser-axe`, `browser-qa` (the aggregator), `containers`, `supply-chain` -
rolled up by `gate-completeness (no silent skips)`, which fails on any leg that is not
`success`, including a skipped one. `gate-record (tree identity)` is additive and outside the
verdict: it records the tree a passing run tested, and cannot take a passing suite down.

That is 15 check names on a pull request today, not 17. Nothing in the tree counts them as 17,
so these files name the check rather than a number. `.github/workflows/nightly-live.yml` adds
three more that need a deployed site or full history: served legal clocks, served copy, and
sitemap dates.

## Read-only roles

`qa-tester`, `security-auditor` and `code-reviewer` have no `Write` and no `Edit`. The rules
in each file also bar using Bash to change tracked files: running a gate writes its own
artifacts under `frontend/artifacts/`, and that is the only writing they do. Findings go to
`bug-fixer`; the fix is a normal reviewed change.

## The pre-push hook

The one thing in this directory that runs by itself is `scripts/hooks/pre-push`, installed
with:

```bash
bash scripts/install-git-hooks.sh          # sets core.hooksPath=scripts/hooks
bash scripts/install-git-hooks.sh --check  # reports whether it is installed
```

It is installed per clone, not by the repository, so it protects the people who ran that
command and nobody else. A hook that lives in one person's `.git/hooks` is not enforced for
anyone.

What it runs on every push, and stops at the first failure:

- `scripts/hooks/secret-scan.sh` - the added lines of the push only, for the shapes this
  repository uses (`rzp_live_`, `rzp_test_`, Cashfree and CCAvenue credentials,
  `AKIA[0-9A-Z]{16}`, `sk-...`, `ghp_...`, a private-key block, a database URL carrying a
  password) and a new `.env`. It prints file, line and class and never the value, because a
  guard that echoes the secret has published it. This is the one check that fails closed on
  a match: a pushed key is already published. Override deliberately with
  `MV_ALLOW_SECRET_SCAN=1 git push`. It is not a history scan; history is its own lane.
- `npm run test:static` - the gate's own static chain: `gate:parity` first (a guard or
  spec that nothing runs fails there), this hook's own self-test, and about sixty guards
  over source, copy, routes, locales and the bot. It reads the tree, needs no build.
- `npx tsc --noEmit`.
- `python3 -m py_compile backend/main.py backend/*.py`.

Measured on a cold clone with `npm ci` done: secret scan under a second, test:static 17s,
tsc 25s, py_compile 2s - about 45 seconds for the whole hook. Without `node_modules` it is
under a second. `bash scripts/hooks/pre-push --help` lists all four checks and what each
one skips.

What it deliberately does **not** run, and why:

- `npm run lint`: it runs `test:static` and `test:security` inside itself, so the hook
  would do the same work twice. CI runs the whole chain in the `frontend` job.
- `npm run check:copy-pins`: it diffs against `HEAD^` or a merge base, and a shallow
  local clone has neither. In CI the job checks out with `fetch-depth: 2` for exactly
  this reason.
- `npm run build`, the Playwright shards and `test:axe`: a production build plus 198
  specs is the 20-minute job the gate shards eight ways. A pre-push hook that takes that
  long is bypassed on the first busy night.
- The backend suites: 154 `test_*.py` scripts and 105 `tests/test_*.py` suites, each in
  its own process, is the 30-minute `backend` job. The hook compiles only.

If `frontend/node_modules` is missing, the frontend steps are skipped with a printed note
instead of failing: a hook that refuses a push because it cannot run a check teaches
`--no-verify`. It fails closed only on checks it actually ran.

`test:static` runs `npm run test:hooks`, which runs this hook in a throwaway repository
to prove its skip path. The hook sets `MV_PREPUSH_DEPTH` for everything it starts and
exits immediately when it sees it, so the hook cannot call the gate that calls the hook.

## Skills

Twenty-nine procedures under `.claude/skills/`, one directory each, written against this
repository so that every command in them runs here. This table is the only index of them:
the eight role workflows first, then the twenty-one `mv-` task procedures in the order
they are usually needed. The `mv-` prefix keeps a task procedure distinguishable from a
role workflow at a glance.

| Skill | When |
| --- | --- |
| `fix-bug` | a defect whose cause is not yet known |
| `add-feature` | a route, a page, a flow, end to end |
| `chatbot-eval` | the support bot, its cards, or a policy a card states |
| `release-check` | merged to live-verified, without skipping a rung |
| `red-team` | an attack pass on the deployed site and the member surface |
| `security-review` | a change to routes, auth, uploads or dependencies |
| `full-audit` | "is it actually fine", before a launch |
| `daily-retro` | closing a day: scoreboard, mistakes, checks |
| `mv-patch-cut` | handing a change over as a patch or bundle, or receiving one back |
| `mv-vision-qa` | before merging or reporting anything a member can see, including emails |
| `mv-deploy-verify` | deploying, or saying whether something is live |
| `mv-registration-flow` | registration, the completion step, or a "submitted" claim |
| `mv-photo-review` | the photo queue, uploads, or copy about a photo's state |
| `mv-telugu-copy` | any string a member reads, in either language |
| `mv-privacy-payload` | a response, score, log line or explanation carrying member data |
| `mv-gate-and-merge` | opening, updating or merging a pull request |
| `mv-support-bot-eval` | the support bot, its knowledge base, or a policy a card states |
| `mv-search-and-filters` | the matches list, a filter, the best-fit order, a saved search |
| `mv-interest-lifecycle` | interest send/accept/decline, credits, or the contact reveal |
| `mv-verification` | badges, the review queue, or copy that claims a check happened |
| `mv-abuse-and-reports` | the report form, block, the safety route, or the moderation queue |
| `mv-billing-and-plans` | plans, credits, refunds, receipts, or pricing copy |
| `mv-seo-and-discovery` | a public route, metadata, structured data, or the sitemap |
| `mv-notifications` | email, push, alerts, or a sentence that says a member was contacted |
| `mv-analytics-and-funnel` | a question about counts, drop-off or a funnel |
| `mv-family-and-guardian` | family collaboration, or a request for a guardian account |
| `mv-admin-console` | anything under `/control`, or a dashboard that disagrees with a record |
| `mv-accessibility` | an interactive control, a form, a modal, focus, or a status message |
| `mv-client-handoff` | a handover, an acceptance card, or a "how finished is it" report |

Two of them describe work that has no lane: `red-team` says what a pass may touch and where
findings go, and `daily-retro` runs the scoreboard and adds to 027. Neither pretends a
scheduled agent exists.

## The Claude Code wiring

`.claude/settings.json` is Claude Code's own configuration, not an enforcement surface. It
wires one `PostToolUse` hook, `.claude/hooks/post-edit-check.sh`, which runs
`frontend/scripts/gate-parity.mjs` after an edit that can affect it (0.09s, and only for
edits under `frontend/scripts`, `frontend/tests`, `frontend/package.json` or `scripts/`).
That catches the defect that let three guards and thirty-three specs sit unrun, at the
moment of the edit.

It deliberately does not run lint, tsc or the build after every edit: a hook that costs
more than the edit gets turned off, and a guard that is turned off protects nothing. Those
belong to the pre-push hook and to CI. The merge gate and `scripts/hooks/pre-push` are the
enforcement; this file is wiring.

## Where the rules live

`CLAUDE.md` at the repository root is a pointer, not a rulebook: it names the four places
that hold the rules (`docs/agent-procedures/027`, `LESSONS.md`, this directory, the gate)
and restates none of them. A second rulebook is how two sources of truth start disagreeing.

## What a developer still runs by hand

The hook is a floor, not the gate. Before asking for a merge:

```bash
cd frontend && npm run lint && npx tsc --noEmit && npm run build   # BACKEND_URL set
cd frontend && npm run test:visual -- --shard=1/8                  # plus axe, or let CI
cd backend  && python -m pytest tests/test_member_endpoint_guards.py -q
```

The rest is CI, and CI is the thing whose verdict a merge is allowed to depend on.
