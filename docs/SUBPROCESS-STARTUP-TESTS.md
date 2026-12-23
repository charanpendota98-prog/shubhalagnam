# Testing a startup decision in a child process

A guard whose whole purpose is what happens when a process starts cannot be tested
by importing the application into pytest. This is the pattern that does test it,
written down because it has now been built three times for three different guards
and each rebuild cost the same hour.

## Why in-process cannot test a boot decision

`main` is imported once per pytest process, and the modules it imports read their
configuration once, at import:

- `hardening.py:81-140` reads `TSAP_AUTH_SECRET`, `ADMIN_KEY`, `STAFF_KEY`,
  `TSAP_API_KEY` and `APP_ENV` at import and derives values from them;
- `db_store.py:18` and a dozen other stores resolve their file paths at import;
- `production_gates.classify_environment()` deliberately reads `APP_ENV` at call
  time, but by then `hardening` has already answered the same question.

So a test that imports `main` and then changes the environment is testing a
process that has already made up its mind. It can prove the gate function; it
cannot prove the gate. The 18 December incident was a process starting with no
`APP_ENV` at all, which is a state an in-process test can never be in.

## The pattern

Run the real startup path in a child process and assert on its exit code and
output.

```python
BOOT_SCRIPT = """
import asyncio, sys
sys.path.insert(0, %r)
import main

async def go():
    async with main.app.router.lifespan_context(main.app):
        print("BOOT_OK", flush=True)

asyncio.run(go())
"""

def _boot(env):
    script = Path(tempfile.mkdtemp()) / "boot.py"
    script.write_text(BOOT_SCRIPT % str(BACKEND))
    done = subprocess.run([sys.executable, str(script)], cwd=str(BACKEND),
                          env=env, capture_output=True, text=True, timeout=120)
    return done.returncode, done.stdout + done.stderr
```

Then three assertions, and no more:

- the refusing case exits non-zero and its output names the variable to set;
- the correct case exits zero and prints `BOOT_OK`;
- the misconfigured-but-starts case is refused for the right reason.

`lifespan_context` is the startup path a server executes. Running it directly is
what makes this work without an ASGI server in the test environment; the child
stops after startup rather than serving traffic, and that is the honest limit of
what the test proves.

## The two fixture details that make it work

1. **The store root goes outside `/tmp`.** Production storage validation refuses
   an ephemeral root (`production_gates.py:64-65`), and it is right to. A fixture
   under `tmp_path` fails for a reason that has nothing to do with the guard.
   Use `tempfile.mkdtemp(dir="/var/tmp")` and clean it up.

2. **The bootstrapped core database carries `storage_format`.** An empty store
   without the initialization marker is refused at startup
   (`production_gates.py:167-171`), because a brand-new install is meant to come
   through `bootstrap_core_db.py` rather than be inferred from an empty file. A
   fixture that skips the marker proves the gate by accident.

## Pitfalls

- **Do not import the app's dependencies at module scope in the test file.** If
  the file sorts early, its import fixes the app's secret, cookie mode or store
  path before the other modules set theirs, and unrelated tests fail. Import
  `control_auth` and `db_store` inside the helper that needs them.
- **Strip the parent's environment before building the child's.** Copy `os.environ`
  minus the prefixes the app owns (`MANA_`, `TSAP_`, `APP_ENV`, `CORS_`, ...), then
  set exactly what the case needs. A leaked variable makes the test pass for the
  wrong reason.
- **Do not set environment variables at module scope in a test file, either.** The
  child inherits the parent's environment, so a key set at import in one test file
  reaches every other suite's children in the same run. A test that set
  `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` at import made three unrelated
  subprocess tests attempt a provider call and go red; the same run was green with
  those two lines moved into the fixture. Set them with `monkeypatch.setenv`
  inside the fixture, so they exist for the case that needs them and are gone when
  it ends.
- **Assert on the message, not only the exit code.** A refusal that does not say
  what to set sends the next person to the logs at 3am.

## What it has proven so far

| guard | failing-first evidence on unmodified `main` |
|---|---|
| boot gate: `APP_ENV` absent, empty or unrecognised refuses to start | 4 of 5 in-process tests failed; the app booted clean without `APP_ENV` |
| production config: localhost CORS origin refused in production | 2 of 3 subprocess cases failed; a production deploy with a localhost origin started |
| code-directory refusal: a production store inside the code it runs | the subprocess case started clean with its database in the backend directory |

The three together take about four seconds.

## When to write one

When the thing you are testing is a decision made at process start: a boot gate, a
configuration refusal, a startup validation, a privilege check that depends on the
process's own environment. If the answer can be changed after import, an
in-process test is fine. If the answer is frozen at import, only a child process
tests the thing that matters.
