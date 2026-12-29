#!/usr/bin/env python3
"""Run a backend test script against an app that REFUSES every member write.

WHY THIS EXISTS
---------------
A check can pass on a refusal body and then cannot fail when the thing it checks
regresses. Three checks in backend/test_contact_reveal.py did exactly that: they
were green on the 403 csrf_required body while the route they named was never
reached. Reading the assertions did not find them; the fact that they were green
on a refusal did.

So this script makes the refusal the environment. It wraps the ASGI app so that
every member write answers with the real csrf_required body, runs one test script
against it, and asks a single question: did the script notice?

  RED    the script failed. It depends on at least one member write succeeding, so
         its green means something.
  GREEN  the script passed with every member write refused. Every assertion in it
         held on a refusal. That is a file that has not been shown to test anything,
         and it is the finding this tool exists to produce.
  NO WRITES OBSERVED
         the run refused nothing, so this tool has nothing to say about it. It is
         not evidence either way.

WHAT IT DOES NOT DO
-------------------
It does not change the product. The refusal lives in a wrapper around the app
object inside this process only; main.py and the middleware are untouched.
It does not touch real data: every suite isolates its stores through
test_storage.isolate_test_stores, and this script refuses to run unless
APP_ENV=test.

It is NOT wired into scripts/run-backend-scripts.sh. It runs a named list.

USAGE
-----
  cd backend
  APP_ENV=test python3 ../scripts/negative-pass.py test_contact_reveal.py
  APP_ENV=test python3 ../scripts/negative-pass.py --list privacy.txt
  APP_ENV=test python3 ../scripts/negative-pass.py --strict test_x.py   # also refuse
                                                                        # register/login

HOW TO USE IT: AS A REVIEW STEP, NOT AS A GATE
----------------------------------------------
When you tighten a check on a privacy-surfaced file, run this at the BASE commit and at
your HEAD, and report three columns:

  LEFT the candidate set     checks that stopped passing on a refusal, i.e. the ones you
                             made load-bearing. This is the evidence that the tightening
                             was real.
  JOINED the candidate set   checks that now pass in both runs. Either a new check that
                             does not depend on a write (fine, say why), or a check you
                             weakened.
  DID NOT MOVE               everything else, listed so nobody has to take your word.

A COUNT IS NOT A SIGNAL. Measured, on the file this tool was built for: the
pre-tightening version yields 28 candidates and the tightened version 25. Both numbers
read as "the whole file", because most of a suite is unit-level checks and GET
assertions that never reach a member write. Two lanes read those two runs and reached
opposite conclusions, neither carelessly: one read the count, one read the membership.
The only thing that distinguished the broken file from the fixed one was WHICH names
appeared - set-differenced, exactly 12b, 13c and 14a left the set and nothing joined it.

WHY THIS IS NOT IN THE GATE, so nobody re-opens it by wiring it in:
  - the FILE VERDICT would red legitimate files. Two of the ten in the first sweep are
    pure unit suites that make no member writes at all; "every file must depend on a
    member write" is false.
  - the DELTA needs two revisions. A merge gate sees one commit, so it would have to
    fetch the base, run twice and compare, to produce a number a person still has to
    read. That is real machinery for a judgment, and the first person to make it
    mechanical will write "the delta must be strictly smaller", which fails any change
    that legitimately adds a check.
The lane tightening a privacy check already has both revisions in front of it. That is
the right place for this, and it costs the gate nothing.

The default exempts session-establishing routes. Without that exemption every file
dies at its own registration step and the run says nothing about its assertions:
the question is whether a check survives a refusal, not whether setup survives one.
--strict refuses those too, for a file whose setup you know needs no write.
"""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import traceback

# The real body the CSRF middleware returns (main.py, the csrf_required branch).
# Kept byte-faithful because the checks that fooled themselves were fooled by this
# exact shape: message_en and message_telugu are present, and there is no token.
def _refusal_body() -> bytes:
    """One refusal, with a fresh request_id per request, exactly as the middleware writes it.

    The request_id is not decoration. A body that is byte-identical on every request lets
    a check that compares two responses byte for byte pass on a refusal - 13e in
    test_contact_reveal.py did exactly that when this body had no request_id, and it
    dropped out of the candidate list once the body was faithful.
    """
    return json.dumps({
        "success": False,
        "error": "csrf_required",
        "request_id": "req_" + secrets.token_urlsafe(8),
        "message_en": "A CSRF token is required for this browser session.",
        "message_telugu": "ఈ browser session కోసం CSRF భద్రతా token అవసరం.",
    }, ensure_ascii=False).encode("utf-8")

# Session-establishing routes. Exempt by default; --strict removes the exemption.
SETUP_PREFIXES = ("/api/register", "/api/login", "/api/logout", "/api/auth/", "/api/otp")

MEMBER_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class RefusingApp:
    """ASGI wrapper: every member write is refused, everything else passes through."""

    def __init__(self, app, strict=False, counter=None):
        self.app = app
        self.strict = strict
        self.counter = counter if counter is not None else {"refused": 0, "by_path": {}}

    def _is_exempt(self, path: str) -> bool:
        return (not self.strict) and any(path.startswith(p) for p in SETUP_PREFIXES)

    async def __call__(self, scope, receive, send):
        if (scope.get("type") == "http"
                and scope.get("method") in MEMBER_METHODS
                and str(scope.get("path", "")).startswith("/api/")
                and not self._is_exempt(str(scope.get("path", "")))):
            self.counter["refused"] += 1
            self.counter["by_path"][scope["path"]] = self.counter["by_path"].get(scope["path"], 0) + 1
            body = _refusal_body()
            await send({
                "type": "http.response.start",
                "status": 403,
                "headers": [(b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode())],
            })
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(scope, receive, send)


def run_child(path: str, strict: bool, wrap: bool = True) -> int:
    """Child process: wrap the app at the seam where the suite builds its client.

    The seam is TestClient's constructor, NOT an early `import main`. Importing main
    here would run it before the suite has set the environment it needs: two files in
    the first list (test_contact_configuration.py, test_interest_identifiers.py) failed
    with zero refusals for exactly that reason - the suite sets TSAP_AUTH_MODE before
    importing main, and an early import fixes the app in the wrong mode. Wrapping at
    the client means main is imported by the suite, at the moment the suite chose.
    """
    sys.path.insert(0, os.getcwd())
    import runpy

    import fastapi.testclient as ftc

    counter = {"refused": 0, "by_path": {}}
    original = ftc.TestClient

    class RefusingTestClient(original):  # type: ignore[misc, valid-type]
        def __init__(self, app=None, *args, **kwargs):
            if app is not None:
                app = RefusingApp(app, strict=strict, counter=counter)
            super().__init__(app, *args, **kwargs)

    if wrap:
        ftc.TestClient = RefusingTestClient
    # The suite owns sys.argv: several files end in unittest.main(), which parses it and
    # dies on this script's own --child/--strict flags before running a single test. That
    # is what made two files in the first list "fail" with zero refusals.
    sys.argv = [path]
    _install_unittest_naming()
    code = 0
    try:
        if _is_pytest_style(path):
            import pytest

            # -v is what makes pytest name each test; without it the run is dots.
            code = int(pytest.main([path, "-v", "--no-header", "-p", "no:cacheprovider"]))
        else:
            # exec rather than runpy: a suite that ends in sys.exit() (every unittest.main
            # and every collector that prints a summary then exits) raises before runpy can
            # hand back the globals, so the collector style emitted nothing at all. With an
            # explicit namespace the exit code is caught and the names are still there.
            # A real module registered as __main__, not a bare dict: unittest.main()
            # discovers its tests by importing __main__, so a plain namespace makes it
            # report "Ran 0 tests" - which is a silent green of exactly the kind this
            # tool exists to catch, produced by the tool itself.
            import types

            module = types.ModuleType("__main__")
            module.__file__ = path
            module.__builtins__ = __builtins__
            sys.modules["__main__"] = module
            namespace = module.__dict__
            with open(path, "r", encoding="utf-8") as fh:
                compiled = compile(fh.read(), path, "exec")
            try:
                exec(compiled, namespace)  # noqa: S102 - the suite under test, by design
            except SystemExit as exc:
                code = int(exc.code or 0)
            except BaseException:
                # A suite that dies at its first refused write still has the checks it
                # collected before dying, and those are exactly the ones worth reading:
                # the collector style aborted here and emitted nothing until this caught.
                code = 1
                traceback.print_exc()
            _emit_from_namespace(namespace)
    except SystemExit as exc:
        code = int(exc.code or 0)
    finally:
        # The count travels back on a side channel so the parent can tell GREEN from
        # "nothing was ever refused", which are different findings.
        with open(os.environ["NEGATIVE_PASS_COUNT"], "w") as fh:
            json.dump(counter, fh)
    return code


def _install_unittest_naming() -> None:
    """Make a unittest-style suite print one ✅/❌ line per test, without editing it.

    The suites that already yield check names do it themselves, with their own check()
    helper. The unittest ones print "Ran 8 tests / OK", which says nothing about WHICH
    checks passed, so the candidate view cannot see them - three of ten files in the
    first list. This is the whole fix: unittest.main() is replaced here, in the runner,
    with one that uses a result class printing a line per test. No test file changes and
    nothing an assertion says changes.
    """
    import unittest

    if getattr(unittest, "_negative_pass_naming", False):
        return

    class NamingResult(unittest.TextTestResult):
        def addSuccess(self, test):
            super().addSuccess(test)
            print(f"✅ {test.id()}", flush=True)

        def addFailure(self, test, err):
            super().addFailure(test, err)
            print(f"❌ {test.id()}", flush=True)

        def addError(self, test, err):
            super().addError(test, err)
            print(f"❌ {test.id()}", flush=True)

        def addSkip(self, test, reason):
            super().addSkip(test, reason)
            print(f"⏭ {test.id()}", flush=True)

    original = unittest.main

    def naming_main(*args, **kwargs):
        kwargs.setdefault("testRunner",
                          unittest.TextTestRunner(resultclass=NamingResult, verbosity=0))
        return original(*args, **kwargs)

    unittest.main = naming_main
    unittest._negative_pass_naming = True


def _emit_from_namespace(ns: dict) -> None:
    """Recover per-check names from a suite that only prints a summary.

    A third style collects results and prints {"checks": N, "passed": N, "failures": []}
    at the end: counts, plus names for the FAILURES only. Passing names never reach the
    output at all, so no parser can recover them. But runpy.run_path hands back the
    module's globals, and the collector is usually still there - a list of
    (label, ok, ...) tuples or of {"case": ..., "pass": ...} dicts. Reading it emits the
    same ✅/❌ lines the first style prints for itself, without editing the file.
    """
    for value in ns.values():
        if not isinstance(value, list) or not value:
            continue
        sample = value[:50]
        if all(isinstance(r, tuple) and len(r) >= 2 and isinstance(r[0], str)
               and isinstance(r[1], bool) for r in sample):
            for row in value:
                print(("✅ " if row[1] else "❌ ") + row[0], flush=True)
            return
        if all(isinstance(r, dict) and isinstance(r.get("pass", r.get("ok")), bool)
               and isinstance(r.get("case", r.get("name")), str) for r in sample):
            for row in value:
                ok = row.get("pass", row.get("ok"))
                print(("✅ " if ok else "❌ ") + row.get("case", row.get("name")), flush=True)
            return


def _is_pytest_style(path: str) -> bool:
    """A suite under tests/ is driven by pytest; everything at backend/ root is a script."""
    parts = os.path.abspath(path).split(os.sep)
    return "tests" in parts[:-1]


def _passing(text: str) -> list[str]:
    """Check names a suite reported as passing, in either style.

    ✅ lines come from the suites' own check() helper and from the unittest shim above.
    PASSED lines come from pytest -v, which the child asks for so a pytest suite yields
    names the same way.
    """
    names = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("✅"):
            names.append(line.lstrip("✅").strip())
        elif " PASSED" in line and "::" in line:
            # pytest -v writes "path::test PASSED   [ 12%]", so the percentage trails
            # the word and an endswith() check finds nothing. That produced an empty
            # intersection on a pytest suite that had plainly named 103 passing tests.
            names.append(line.split(" PASSED")[0].strip())
    return names


def main(argv) -> int:
    if "--child" in argv:
        i = argv.index("--child")
        return run_child(argv[i + 1], "--strict" in argv, wrap="--plain" not in argv)

    strict = "--strict" in argv
    args = [a for a in argv if a not in ("--strict", "--child")]
    files: list[str] = []
    for i, a in enumerate(args):
        if a == "--list" and i + 1 < len(args):
            with open(args[i + 1]) as fh:
                files += [ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")]
        elif a.endswith(".py"):
            files.append(a)
    if not files:
        print(__doc__)
        return 2
    if os.environ.get("APP_ENV") != "test":
        print("refusing to run: APP_ENV must be test", file=sys.stderr)
        return 2

    print(f"negative pass over {len(files)} file(s)"
          f"{' (STRICT: setup refused too)' if strict else ''}\n")
    green, no_writes, red = [], [], []
    overlap: dict[str, list[str]] = {}
    for path in files:
        count_file = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"negpass-{os.getpid()}-{abs(hash(path))}.json")
        env = dict(os.environ)
        env["NEGATIVE_PASS_COUNT"] = count_file
        env.setdefault("APP_ENV", "test")
        proc = subprocess.run([sys.executable, os.path.abspath(__file__), "--child", path]
                              + (["--strict"] if strict else []),
                              env=env, capture_output=True, text=True, timeout=600)
        refused = 0
        by_path = {}
        try:
            with open(count_file) as fh:
                data = json.load(fh)
            refused, by_path = data["refused"], data["by_path"]
            os.unlink(count_file)
        except OSError:
            pass

        # The same file, same environment, WITHOUT the refusal. A check that passes in
        # both runs, in a file where writes really were refused, is a check that does
        # not depend on the write succeeding - which is the 12b/13c/14a shape. File
        # granularity alone cannot see it: the pre-tightening contact-reveal file went
        # RED here because eight other checks legitimately needed a write, while the
        # three hollow greens passed inside it. This intersection is what finds those.
        plain = subprocess.run([sys.executable, os.path.abspath(__file__), "--child", path, "--plain"]
                               + (["--strict"] if strict else []),
                               env={**env, "NEGATIVE_PASS_COUNT": count_file + ".plain"},
                               capture_output=True, text=True, timeout=600)
        passed_negative = _passing(proc.stdout + proc.stderr)
        passed_plain = _passing(plain.stdout + plain.stderr)
        both = [n for n in passed_negative if n in passed_plain]
        if refused and both:
            overlap[path] = both
        # Classification order matters: a file that failed without a single refusal
        # being exercised has NOT been shown to depend on a member write. It failed for
        # some other reason, and this tool has nothing to say about it either way.
        if refused == 0:
            if proc.returncode != 0:
                no_writes.append(path)
                verdict = "NONE!"
            else:
                no_writes.append(path)
                verdict = "NONE "
        elif proc.returncode != 0:
            red.append(path)
            verdict = "RED  "
        else:
            green.append(path)
            verdict = "GREEN"
        tail = (proc.stdout or proc.stderr or "").strip().splitlines()
        last = next((ln for ln in reversed(tail) if "RESULT" in ln or "passed" in ln.lower()), "")
        print(f"  {verdict}  {path}  refused={refused}  {last[:110]}")

    print("\n--- summary")
    print(f"  RED   ({len(red)}): the script depends on a member write succeeding")
    for p in red:
        print(f"          {p}")
    print(f"  GREEN ({len(green)}): passed with every member write refused - not shown to test anything")
    for p in green:
        print(f"          {p}")
    print("\n--- checks that passed in BOTH runs (candidates, not verdicts)")
    print("  A check here passed with the write refused AND with it allowed. If its name is")
    print("  about the answer to a write, it is the 12b/13c/14a shape. Checks that do not")
    print("  depend on a write at all (pure unit assertions) land here too, which is why this")
    print("  is a list to read and not a list of failures.")
    if not overlap:
        print("  (none)")
    for path, names in overlap.items():
        print(f"  {path}: {len(names)}")
        for n in names:
            print(f"        {n}")
    print(f"  NO WRITES OBSERVED ({len(no_writes)}): nothing refused, so nothing to conclude"
          f" (NONE! = it also failed, but not on a refusal)")
    for p in no_writes:
        print(f"          {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
