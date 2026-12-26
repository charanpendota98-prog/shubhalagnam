# Local validation vs production deployment

This document is a safety-focused replacement for the previous deployment walkthrough. That walkthrough contained stale repository details, seeded member examples, unverified channel claims, and payment values that must not be used against a live service.

## What local checks establish

- Python compilation and automated tests can catch code regressions in the isolated test fixtures.
- `frontend/npm run lint` and `frontend/npm run build` check the frontend; lint may report existing warnings even when it exits successfully.
- `backend/verify_live_flow.py` is a read-only GET smoke check against local or explicitly configured staging URLs.
- `backend/test_channels.py` is a dry run by default. Its explicitly enabled path performs only `getMe`, `getChat`, and `getChatMember` read-only lookups for two exact destinations; it never posts or edits channels.

None of these checks proves production availability, identity verification, payment settlement, SMS/WhatsApp delivery, or that an external link is live. Do not use a fake UTR, an invented provider webhook, a fabricated member account, or a real member's data as a test fixture.

## Running the backend suites outside CI, on the gate's own versions

The gate's backend job (`.github/workflows/ci.yml`, job `backend`) runs Python 3.11, installs
`backend/requirements-test.txt`, and sets two environment variables. A local run is the gate's
run only when its environment is the same in three ways. A lane proved the recipe on 2026-12-23: its changes
went onto main through #783 with no test fallout.

```bash
# 1. the gate's interpreter minor
python3.11 -m venv /tmp/mv-tests

# 2. the gate's pinned dependency file (it starts with -r requirements.txt)
/tmp/mv-tests/bin/pip install -r backend/requirements-test.txt

# 3. the gate's two variables, for the life of the shell
export APP_ENV=test MEMBER_COOKIE_SESSIONS=0

# 4. the suites, from backend/, each pytest file in its own process
cd backend
for f in tests/test_*.py; do /tmp/mv-tests/bin/python -m pytest "$f" -q || echo "FAILED $f"; done
bash ../scripts/run-backend-scripts.sh .   # the test_*.py scripts, every failure reported
```

Why the two variables, and not just the venv:

- `APP_ENV=test` tells the boot gate what kind of deployment it is, which it refuses to guess.
  `test` and not `ci`: the isolated payment-fixture path (`_test_payment_fixtures_enabled`,
  `backend/main.py:211`) accepts only an empty value or `test`, and the backend suite buys
  credits through it. With `ci` the buy returns a provider order instead of a fixture, and
  `test_interest_antiban` dies on a KeyError before it asserts anything.
- `MEMBER_COOKIE_SESSIONS=0` keeps the legacy header mode the suite was written against. Cookie
  sessions are on in every environment since `backend/hardening.py:120`
  (`PRODUCTION or not MEMBER_COOKIE_SESSIONS_OPT_OUT`). Nineteen harnesses state their mode
  explicitly; the rest inherit it, and a script that logs in and then performs a member write
  carries `mv_member_session` and is refused `403 csrf_required` unless it also sends the
  double-submit header. The gate pins the legacy mode for one cycle (`ci.yml:67`), so a local run
  without the variable fails tests the gate passes.

The proof that the environment is the gate's, in one line: `python -V` prints 3.11.x, and
`pip install -r backend/requirements-test.txt --dry-run` reports nothing to install. The
interpreter minor and every pinned version are then the gate's own.

What this does not cover, and what a green run therefore does not mean:

- **ffmpeg.** The job installs it (`Install bounded voice-validation runtime`) because
  `backend/test_voice_content_validation.py` shells out to `ffmpeg` and `backend/voice_media.py`
  probes for `ffmpeg` and `ffprobe`. A venv does not provide it, and without it that script
  fails for a reason that has nothing to do with the change under test.
- **The script matrix is not pytest.** The `test_*.py` scripts are executed by
  `scripts/run-backend-scripts.sh`, one process each, reporting every failure and failing a file
  that prints nothing or reports zero tests; pytest covers the `backend/tests/test_*.py` suites.
  `pytest backend` does neither job: it runs no script, and one interpreter for every suite hides
  the ordering and leftover-state defects the gate's per-file loop catches.
- **Nothing frontend.** lint, `tsc --noEmit`, `npm run build`, the pure-logic suites and the
  Playwright specs are separate jobs with their own node install and browsers.
- **No service, database or provider.** The system of record is a JSON store under a temporary
  path, so the four suites and the member-endpoint guard suite the lane ran need no database, no
  object store and no payment or SMS provider. Anything that reaches a provider is a staging
  check, not this recipe.

The command block below predates the pinned venv and names a `.venv` the tree does not create.
For the backend suites, the four steps above are what a lane should run.

## Local verification commands

From the repository root:

```bash
cd backend
../.venv/bin/python -m compileall -q .
../.venv/bin/python -m unittest -v test_catalog_ordering.py test_copy_truth.py
../.venv/bin/python test_vendors_ads.py
../.venv/bin/python test_channels.py
../.venv/bin/python verify_live_flow.py  # requires the local app to be running
cd ../frontend
npm run lint
npm run build
```

The channel smoke command above remains a dry run. To inspect the exact two-channel opt-in procedure and its safeguards, see [`TEST-2-CHANNELS-NORMAL.md`](TEST-2-CHANNELS-NORMAL.md).

## Production readiness checklist

Before any deployment or external send, the service operator should verify all of the following in a staging environment:

1. **Configuration and secrets:** use deployment secret storage; rotate any previously exposed credentials; keep admin, bot, payment, database, and signing secrets out of source control and browser code.
2. **Authentication and access:** provision real operations accounts explicitly; confirm role restrictions, CSRF checks, rate limits, and owner-consent rules using non-production accounts.
3. **Data:** use the configured persistent database and tested backups; do not enable demo seeding or import synthetic people into public-facing data.
4. **Payments:** use the provider's official sandbox and signed test events. Manually reconcile real production payments against provider records before approving anything; payment is not identity verification.
5. **Messaging:** confirm each destination is operator-owned and correctly configured. The repository smoke script only performs explicit read-only Telegram lookups; it does not test message delivery. Use a controlled staging integration for any separately authorized send test. A local test does not guarantee Telegram or WhatsApp availability.
6. **Privacy and moderation:** verify member-submitted details are described as such. Phone OTP, photo review, ID review, profile approval, and payment review are distinct checks; none alone guarantees a person's identity or the truth of every profile field.
7. **Operations:** review TLS, firewall/network exposure, logging without unnecessary personal data, monitoring, retention, incident response, and rollback before opening public traffic.
8. **External destinations:** inspect WhatsApp, Telegram, and payment links from the actual production configuration on a trusted device. Repository tests cannot guarantee external uptime or link validity.

## Deployment decision

A green local build is a code check, not a launch approval. Deploy only after staging checks pass, production configuration is reviewed by the operator, and actual payment and messaging integrations have been independently validated. No cloud provider, domain, account, bot, channel, or payment recipient is assumed by this runbook.
