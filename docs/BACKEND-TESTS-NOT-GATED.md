# Backend files that look like tests and are not gated

Two files at the root of `backend/` read like test suites and are run by neither
loop in `.github/workflows/ci.yml`. They are listed here so the next person who
greps for test-shaped files that nothing runs finds the answer instead of
re-deriving it, and so neither gets "fixed" by renaming it into a pattern.

The two loops, for reference:

- `ci.yml` "Run every backend test script in an isolated process" runs
  `for test_file in test_*.py` with `working-directory: backend`. That is every
  script at the backend root whose name starts with `test_`.
- `ci.yml` "Run pytest suites in isolated processes" runs
  `for test_file in tests/test_*.py`. That is the `backend/tests/` suites.

A file is gated by matching one of those two names. These two match neither.

## `backend/advanced11.py` — an application module, not a suite

30 functions, imported by `main.py:397`, `interest.py:237`, `paypro.py:463` and
`paypro.py:721`, and imported by `test_contact_configuration.py:24`. Run
directly it exits 0 and prints one line (the hardening banner); it asserts
nothing.

It is deliberately not renamed to `test_advanced11.py`. Renaming would put a
module into the gate that checks nothing, and the gate would count it as a
passing script — see the note at the end. Its own coverage comes from the suites
that import it, chiefly `test_contact_configuration.py`.

## `backend/assault28_live.py` — a live storm script

One function. It drives real HTTP at `localhost:8000` and `localhost:3000`,
counts cases and failures, prints a report, and exits 1 if any case failed.

It cannot run in CI as written: it needs a booted app and a seeded database on
two ports. It is deliberately not declared in `backend/gate-helper-modules.txt`,
because that file is only read for files the loop already runs — an entry there
would look like a decision and change nothing.

Gateable would mean pointing it at `TestClient` and the isolated store fixtures
the other suites use instead of a live server. That is a rewrite of the script,
not a wiring change, and nobody has needed it enough to do that.

## The part worth remembering

A file that runs and asserts nothing is worse than a file that does not run,
because the second is visibly absent and the first counts as coverage.

The loop's zero-test guard only catches a script that says "Ran 0 tests",
"no tests ran" or "collected 0 items", or prints nothing at all. It cannot tell
a module that imports cleanly and prints a banner from a suite that passed. So
`gate-helper-modules.txt` is not a place to park things quietly: an entry there
says "this one really is a helper", and it is read only for files that already
run.
